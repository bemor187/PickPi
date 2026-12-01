"""BetaBots Vision CLI.  python -m betabots_vision <command> [options]

Without --port everything runs against a simulated arm (safe default)."""
from __future__ import annotations

import argparse
import logging
import signal
import sys
import time
from pathlib import Path

import cv2
import yaml

from . import calibrate as cal
from .arm import SerialArm, SimArm
from .camera import Camera
from .detect import draw, make_detector
from .kinematics import Unreachable
from .planner import Robot

HERE = Path(__file__).resolve().parent.parent
log = logging.getLogger("bbv")


def load_cfg(d: Path) -> tuple[dict, dict]:
    return (yaml.safe_load((d / "arm.yaml").read_text()),
            yaml.safe_load((d / "vision.yaml").read_text()))


class App:
    def __init__(self, a):
        self.a = a
        self.cdir = Path(a.config)
        self.arm_cfg, self.vcfg = load_cfg(self.cdir)
        self.calib_path = self.cdir / self.vcfg["calibration"]["file"]
        self.H = cal.load(self.calib_path)
        self._robot = None
        self.stream = None
        if getattr(a, "stream", False):
            from .stream import Stream
            self.stream = Stream(self.vcfg["stream"]["port"])
            log.info("preview: http://<pi-ip>:%d/", self.vcfg["stream"]["port"])

    @property
    def robot(self) -> Robot:
        if self._robot is None:
            arm = SerialArm(self.a.port) if self.a.port else SimArm()
            if not self.a.port:
                log.warning("no --port given: using SIMULATED arm")
            self._robot = Robot(arm, self.arm_cfg)
            # Ctrl-C = stop the motors, then exit.
            def _stop(*_):
                arm.stop()
                sys.exit(130)
            signal.signal(signal.SIGINT, _stop)
        return self._robot

    def camera(self):
        return Camera(self.vcfg, image=self.a.image)

    def show(self, frame):
        if self.stream:
            self.stream.push(frame)
        if self.a.show:
            cv2.imshow("betabots", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                raise KeyboardInterrupt

    def locate(self, frame, detector):
        """Detect + convert to arm-frame mm. Drops detections outside the workspace."""
        dets = detector(frame)
        if self.H is None:
            return dets
        ws = self.arm_cfg["workspace"]
        keep = []
        for d in dets:
            x, y = cal.pixel_to_table(self.H, [d.center])[0]
            d.world = (float(x), float(y))
            d.world_yaw = cal.angle_to_table(self.H, d.center, d.angle)
            if ws["x"][0] <= x <= ws["x"][1] and ws["y"][0] <= y <= ws["y"][1]:
                keep.append(d)
        return keep

    def need_calib(self):
        if self.H is None:
            sys.exit(f"No calibration at {self.calib_path}. Run: python -m betabots_vision calibrate")


# --- commands ---------------------------------------------------------------
def cmd_markers(app, a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    cal.marker_sheet(out, dict_name=app.vcfg["calibration"]["aruco_dict"])
    print(f"wrote markers to {out}/ - print, tape flat, measure centers into vision.yaml")


def cmd_calibrate(app, a):
    with app.camera() as cam:
        frame = cam.read()
    H, err = cal.compute_homography(frame, app.vcfg)
    cal.save(H, app.calib_path)
    print(f"saved {app.calib_path}  (marker fit error {err:.2f} mm)")
    for i, c in cal.detect_markers(frame).items():
        cv2.circle(frame, tuple(int(v) for v in c), 8, (0, 255, 0), 2)
    cv2.imwrite(str(app.cdir / "calibration_check.jpg"), frame)


def cmd_detect(app, a):
    det = make_detector(app.vcfg, HERE)
    with app.camera() as cam:
        n = 0
        while True:
            frame = cam.read()
            t = time.time()
            dets = app.locate(frame, det)
            ms = (time.time() - t) * 1000
            draw(frame, dets)
            cv2.putText(frame, f"{len(dets)} obj  {ms:.0f} ms", (10, 25),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            for d in dets:
                w = f"({d.world[0]:.0f}, {d.world[1]:.0f}) mm yaw {d.world_yaw:.0f}" if d.world else "(uncalibrated)"
                print(f"{d.label:10s} px=({d.center[0]:.0f},{d.center[1]:.0f}) {w}")
            app.show(frame)
            n += 1
            if a.once or cam.kind == "image":
                if a.save:
                    cv2.imwrite(a.save, frame)
                    print(f"saved {a.save}")
                return
            time.sleep(0.05)


def cmd_hsv(app, a):
    with app.camera() as cam:
        frame = cam.read()
    cv2.imwrite(str(app.cdir / "snapshot.jpg"), frame)
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    patch = hsv[max(0, a.y - 5):a.y + 5, max(0, a.x - 5):a.x + 5].reshape(-1, 3)
    print(f"HSV at ({a.x},{a.y}): mean {patch.mean(0).round().astype(int).tolist()} "
          f"min {patch.min(0).tolist()} max {patch.max(0).tolist()}  (snapshot.jpg saved)")


def _pick(app, d):
    r = app.robot
    r.pick_and_place(d.world, r.bin_for(d.label), r.grasp_z(d.label), d.world_yaw)


def cmd_sort(app, a):
    """Autonomous loop: look, pick the biggest object, drop it in its bin, repeat."""
    app.need_calib()
    det = make_detector(app.vcfg, HERE)
    r = app.robot
    r.home()
    misses = 0
    with app.camera() as cam:
        for _ in range(a.max_picks):
            frame = cam.read()
            dets = app.locate(frame, det)
            app.show(draw(frame, dets))
            if not dets:
                misses += 1
                if misses > 3 or cam.kind == "image":
                    print("table clear")
                    return
                time.sleep(1)
                continue
            misses = 0
            for d in dets:
                try:
                    print(f"picking {d.label} at {d.world[0]:.0f},{d.world[1]:.0f}")
                    _pick(app, d)
                    break
                except Unreachable as e:
                    print(f"skip {d.label}: {e}")
            else:
                print("nothing reachable")
                return
            if cam.kind == "image":
                return


def cmd_say(app, a):
    from .llm import choose
    app.need_calib()
    det = make_detector(app.vcfg, HERE)
    with app.camera() as cam:
        frame = cam.read()
    dets = app.locate(frame, det)
    objs = [{"index": i, "label": d.label, "x_mm": round(d.world[0]),
             "y_mm": round(d.world[1])} for i, d in enumerate(dets)]
    bins = list(app.arm_cfg["bins"])
    res = choose(a.text, objs, bins, app.vcfg)
    print(res["say"])
    if res["pick"] is None:
        return
    d = dets[res["pick"]]
    r = app.robot
    place = r.bin_for(res["bin"] or d.label)
    r.pick_and_place(d.world, place, r.grasp_z(d.label), d.world_yaw)


def cmd_goto(app, a):
    r = app.robot
    q = r.go(a.x, a.y, a.z, a.yaw)
    print({k: round(v, 1) for k, v in q.items()})


def cmd_home(app, a):
    app.robot.home()


def cmd_zero(app, a):
    input("Put the arm in the HOME pose from arm.yaml, then press Enter...")
    app.robot.arm.zero()
    print("zeroed")


def cmd_grip(app, a):
    app.robot.grip(a.pct)


def main(argv=None):
    p = argparse.ArgumentParser(prog="betabots_vision", description=__doc__)
    p.add_argument("--config", default=str(HERE / "config"))
    p.add_argument("--port", help="serial port of the arm controller, e.g. /dev/ttyACM0 (omit = simulate)")
    p.add_argument("--image", help="use a still image instead of the camera")
    p.add_argument("--show", action="store_true", help="OpenCV window (needs a desktop)")
    p.add_argument("--stream", action="store_true", help="MJPEG preview on :8080")
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("markers", help="write printable ArUco markers")
    s.add_argument("--out", default="markers")
    sub.add_parser("calibrate", help="compute pixel->mm mapping from markers")
    s = sub.add_parser("detect", help="live detection with mm coordinates")
    s.add_argument("--once", action="store_true")
    s.add_argument("--save")
    s = sub.add_parser("hsv", help="print HSV around a pixel (for tuning colors)")
    s.add_argument("x", type=int)
    s.add_argument("y", type=int)
    s = sub.add_parser("sort", help="pick every object into its bin")
    s.add_argument("--max-picks", type=int, default=20)
    s = sub.add_parser("say", help='natural language, e.g. say "put the red block in the blue bin"')
    s.add_argument("text")
    s = sub.add_parser("goto", help="move grasp point to x y z (mm)")
    for k in ("x", "y", "z"):
        s.add_argument(k, type=float)
    s.add_argument("--yaw", type=float, default=0.0)
    sub.add_parser("home")
    sub.add_parser("zero", help="tell firmware the arm is in the home pose")
    s = sub.add_parser("grip")
    s.add_argument("pct", type=int)

    a = p.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if a.verbose else logging.INFO,
                        format="%(levelname)s %(name)s: %(message)s")
    app = App(a)
    try:
        globals()["cmd_" + a.cmd](app, a)
    except Unreachable as e:
        sys.exit(f"unreachable: {e}")
    except KeyboardInterrupt:
        if app._robot:
            app._robot.arm.stop()


if __name__ == "__main__":
    main()
