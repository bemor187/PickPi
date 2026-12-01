"""Object detectors. Both return a list of Detection in pixel space.

- ColorDetector: HSV thresholds. Zero extra deps, fast on a Pi 5, great for
  colored blocks / sorting demos.
- YoloDetector: YOLOv8 ONNX via OpenCV DNN (no PyTorch needed on the Pi).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np


@dataclass
class Detection:
    label: str
    center: tuple[float, float]          # px
    angle: float = 0.0                   # px-space orientation of long side, deg
    size: tuple[float, float] = (0, 0)   # px (w, h)
    score: float = 1.0
    box: tuple[int, int, int, int] = (0, 0, 0, 0)  # x, y, w, h
    world: tuple[float, float] | None = None       # mm, filled after calibration
    world_yaw: float = 0.0
    extra: dict = field(default_factory=dict)


class ColorDetector:
    def __init__(self, cfg: dict):
        c = cfg["color"]
        self.min_area = c.get("min_area", 600)
        self.max_area = c.get("max_area", 60000)
        self.blur = int(c.get("blur", 5)) | 1
        self.ranges = {k: [(np.array(lo), np.array(hi)) for lo, hi in v]
                       for k, v in c["ranges"].items()}
        self.kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))

    def mask(self, hsv, label: str):
        m = None
        for lo, hi in self.ranges[label]:
            part = cv2.inRange(hsv, lo, hi)
            m = part if m is None else m | part
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, self.kernel)
        return cv2.morphologyEx(m, cv2.MORPH_CLOSE, self.kernel)

    def __call__(self, frame) -> list[Detection]:
        hsv = cv2.cvtColor(cv2.GaussianBlur(frame, (self.blur, self.blur), 0),
                           cv2.COLOR_BGR2HSV)
        out = []
        for label in self.ranges:
            cnts, _ = cv2.findContours(self.mask(hsv, label), cv2.RETR_EXTERNAL,
                                       cv2.CHAIN_APPROX_SIMPLE)
            for c in cnts:
                area = cv2.contourArea(c)
                if not self.min_area <= area <= self.max_area:
                    continue
                (cx, cy), (w, h), ang = cv2.minAreaRect(c)
                if w < h:  # report the angle of the long side
                    w, h, ang = h, w, ang + 90
                out.append(Detection(label, (cx, cy), ang, (w, h),
                                     score=min(1.0, area / 5000),
                                     box=cv2.boundingRect(c)))
        return sorted(out, key=lambda d: -d.size[0] * d.size[1])


COCO = ("person bicycle car motorcycle airplane bus train truck boat traffic_light "
        "fire_hydrant stop_sign parking_meter bench bird cat dog horse sheep cow "
        "elephant bear zebra giraffe backpack umbrella handbag tie suitcase frisbee "
        "skis snowboard sports_ball kite baseball_bat baseball_glove skateboard "
        "surfboard tennis_racket bottle wine_glass cup fork knife spoon bowl banana "
        "apple sandwich orange broccoli carrot hot_dog pizza donut cake chair couch "
        "potted_plant bed dining_table toilet tv laptop mouse remote keyboard "
        "cell_phone microwave oven toaster sink refrigerator book clock vase "
        "scissors teddy_bear hair_drier toothbrush").split()
COCO = [c.replace("_", " ") for c in COCO]


class YoloDetector:
    """YOLOv8/YOLO11 detection ONNX export (output shape 1 x (4+classes) x N)."""

    def __init__(self, cfg: dict, base_dir=None):
        from pathlib import Path
        y = cfg["yolo"]
        path = Path(y["model"])
        if base_dir and not path.is_absolute():
            path = Path(base_dir) / path
        if not path.exists():
            raise FileNotFoundError(
                f"{path} missing. On a PC: pip install ultralytics && "
                f"yolo export model=yolov8n.pt format=onnx imgsz={y.get('imgsz', 320)}")
        self.net = cv2.dnn.readNetFromONNX(str(path))
        self.imgsz = int(y.get("imgsz", 320))
        self.conf = float(y.get("conf", 0.4))
        self.nms = float(y.get("nms", 0.45))
        self.keep = set(y.get("classes") or [])
        self.names = y.get("names") or COCO

    def __call__(self, frame) -> list[Detection]:
        h0, w0 = frame.shape[:2]
        s = self.imgsz / max(h0, w0)  # letterbox
        nw, nh = int(round(w0 * s)), int(round(h0 * s))
        canvas = np.full((self.imgsz, self.imgsz, 3), 114, np.uint8)
        canvas[:nh, :nw] = cv2.resize(frame, (nw, nh))
        blob = cv2.dnn.blobFromImage(canvas, 1 / 255.0, swapRB=True)
        self.net.setInput(blob)
        out = self.net.forward()
        pred = np.squeeze(out, 0).T  # N x (4+C)
        scores = pred[:, 4:]
        cls = scores.argmax(1)
        conf = scores[np.arange(len(cls)), cls]
        m = conf >= self.conf
        pred, cls, conf = pred[m], cls[m], conf[m]
        boxes = []
        for cx, cy, w, h in pred[:, :4]:
            boxes.append([int((cx - w / 2) / s), int((cy - h / 2) / s), int(w / s), int(h / s)])
        idx = cv2.dnn.NMSBoxes(boxes, conf.tolist(), self.conf, self.nms)
        dets = []
        for i in np.array(idx).flatten():
            name = self.names[cls[i]] if cls[i] < len(self.names) else str(cls[i])
            if self.keep and name not in self.keep:
                continue
            x, y, w, h = boxes[i]
            ang = 0.0 if w >= h else 90.0
            dets.append(Detection(name, (x + w / 2, y + h / 2), ang,
                                  (max(w, h), min(w, h)), float(conf[i]), (x, y, w, h)))
        return dets


def make_detector(cfg: dict, base_dir=None):
    kind = cfg.get("detector", "color")
    return YoloDetector(cfg, base_dir) if kind == "yolo" else ColorDetector(cfg)


def draw(frame, dets: list[Detection]):
    for d in dets:
        x, y, w, h = d.box
        cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 255), 2)
        txt = d.label
        if d.world is not None:
            txt += f" ({d.world[0]:.0f},{d.world[1]:.0f})mm {d.world_yaw:.0f}deg"
        cv2.putText(frame, txt, (x, max(15, y - 6)), cv2.FONT_HERSHEY_SIMPLEX,
                    0.5, (0, 255, 255), 2)
        cv2.circle(frame, (int(d.center[0]), int(d.center[1])), 4, (0, 0, 255), -1)
    return frame
