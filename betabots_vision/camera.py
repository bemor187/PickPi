"""Camera wrapper: Pi Camera (Picamera2) or USB webcam (OpenCV), or a still
image for testing on a PC. read() always returns a BGR numpy frame."""
from __future__ import annotations

import time

import cv2


class Camera:
    def __init__(self, cfg: dict, image: str | None = None):
        c = cfg.get("camera", {})
        self.source = c.get("source", "auto")
        self.usb_index = int(c.get("usb_index", 0))
        self.size = (int(c.get("width", 1280)), int(c.get("height", 720)))
        self.image_path = image
        self._still = None
        self._picam = None
        self._cap = None
        self.kind = None

    def open(self) -> "Camera":
        if self.image_path:
            self._still = cv2.imread(self.image_path)
            if self._still is None:
                raise RuntimeError(f"can't read image {self.image_path}")
            self.kind = "image"
            return self
        if self.source in ("auto", "picam"):
            try:
                from picamera2 import Picamera2  # apt: python3-picamera2
                cam = Picamera2()
                # "RGB888" in Picamera2 is BGR byte order = what OpenCV expects.
                cam.configure(cam.create_preview_configuration(
                    main={"size": self.size, "format": "RGB888"}))
                cam.start()
                time.sleep(1.0)  # let auto-exposure settle
                self._picam, self.kind = cam, "picam"
                return self
            except Exception as e:  # no module / no camera attached
                if self.source == "picam":
                    raise RuntimeError(f"Pi camera unavailable: {e}") from e
        cap = cv2.VideoCapture(self.usb_index, cv2.CAP_V4L2)
        if not cap.isOpened():
            cap = cv2.VideoCapture(self.usb_index)
        if not cap.isOpened():
            raise RuntimeError(f"no camera found (usb index {self.usb_index})")
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.size[0])
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.size[1])
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self._cap, self.kind = cap, "usb"
        return self

    def read(self):
        if self._still is not None:
            return self._still.copy()
        if self._picam is not None:
            return self._picam.capture_array()
        # Drop one stale buffered frame so detections match the arm's current scene.
        self._cap.grab()
        ok, frame = self._cap.read()
        if not ok:
            raise RuntimeError("camera read failed")
        return frame

    def close(self):
        if self._picam is not None:
            self._picam.stop()
        if self._cap is not None:
            self._cap.release()

    def __enter__(self):
        return self.open()

    def __exit__(self, *a):
        self.close()
