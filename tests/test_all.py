import itertools
import math
from pathlib import Path

import cv2
import numpy as np
import pytest
import yaml

from betabots_vision import calibrate as cal
from betabots_vision.arm import ArmError, SerialArm, SimArm
from betabots_vision.detect import ColorDetector
from betabots_vision.kinematics import JOINTS, JointMap, Links, Unreachable, forward, inverse
from betabots_vision.llm import keyword_choose, parse_reply
from betabots_vision.planner import Robot

CFG = Path(__file__).resolve().parent.parent / "config"
ARM = yaml.safe_load((CFG / "arm.yaml").read_text())
VIS = yaml.safe_load((CFG / "vision.yaml").read_text())


# ---------- kinematics ----------
def test_ik_fk_roundtrip():
    L = Links.from_cfg(ARM)
    for x, y, z, pitch in itertools.product((150, 300, 450), (-250, 0, 250), (10, 100, 250), (-90, -60)):
        try:
            q = inverse(L, x, y, z, pitch)
        except Unreachable:
            continue
        fx, fy, fz, fp = forward(L, q)
        assert math.isclose(fx, x, abs_tol=1e-6) and math.isclose(fy, y, abs_tol=1e-6)
        assert math.isclose(fz, z, abs_tol=1e-6)
        assert math.isclose(((fp - pitch + 180) % 360) - 180, 0, abs_tol=1e-6)


def test_unreachable():
    with pytest.raises(Unreachable):
        inverse(Links.from_cfg(ARM), 5000, 0, 0)


def test_home_pose_fk():
    L = Links.from_cfg(ARM)
    x, y, z, p = forward(L, JointMap(ARM).home())
    assert math.isclose(x, L.forearm, abs_tol=1e-6)
    assert math.isclose(z, L.base_height + L.upper_arm - L.tool, abs_tol=1e-6)
    assert math.isclose(p, -90, abs_tol=1e-6)


def test_home_is_zero_steps():
    jm = JointMap(ARM)
    assert jm.to_steps(jm.home()) == [0] * 5


@pytest.mark.parametrize("diff", [False, True])
def test_steps_roundtrip(diff):
    cfg = dict(ARM, wrist_differential=diff)
    jm = JointMap(cfg)
    q = {"base": 30, "shoulder": 70, "elbow": -100, "wrist_pitch": -40, "wrist_roll": 25}
    back = jm.from_steps(jm.to_steps(q))
    for n in JOINTS:
        assert abs(back[n] - q[n]) < 0.05


def test_joint_limits_enforced():
    jm = JointMap(ARM)
    q = dict(jm.home(), base=999)
    with pytest.raises(Unreachable):
        jm.to_steps(q)


# ---------- calibration ----------
def synth_table(H_mm_to_px, size=(1280, 720)):
    """Render 4 ArUco markers at their configured table positions, seen through a
    perspective camera (H maps mm -> px)."""
    img = np.full((size[1], size[0]), 200, np.uint8)
    d = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    for mid, (x, y) in VIS["calibration"]["markers"].items():
        m = cv2.aruco.generateImageMarker(d, int(mid), 200)
        m = cv2.copyMakeBorder(m, 25, 25, 25, 25, cv2.BORDER_CONSTANT, value=255)
        half = 35  # marker+border is 70 mm wide on the table
        corners_mm = np.float32([[x - half, y - half], [x + half, y - half],
                                 [x + half, y + half], [x - half, y + half]])
        corners_px = cv2.perspectiveTransform(corners_mm.reshape(-1, 1, 2), H_mm_to_px).reshape(4, 2)
        src = np.float32([[0, 0], [m.shape[1], 0], [m.shape[1], m.shape[0]], [0, m.shape[0]]])
        W = cv2.getPerspectiveTransform(src, corners_px)
        e1, e2 = corners_px[1] - corners_px[0], corners_px[3] - corners_px[0]
        if e1[0] * e2[1] - e1[1] * e2[0] < 0:  # texture would render mirrored
            m = cv2.flip(m, 1)
        warped = cv2.warpPerspective(m, W, size, borderValue=0)
        mask = cv2.warpPerspective(np.full_like(m, 255), W, size)
        img[mask > 0] = warped[mask > 0]
    return cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)


def camera_H():
    # mm (table) -> px: a tilted camera, not a pure scale, to test perspective.
    mm = np.float32([[150, 330], [560, 330], [560, -330], [150, -330]])
    px = np.float32([[200, 650], [450, 120], [880, 130], [1100, 660]])
    return cv2.getPerspectiveTransform(mm, px)


def test_homography_recovers_mapping():
    Hc = camera_H()
    frame = synth_table(Hc)
    H, err = cal.compute_homography(frame, VIS)
    assert err < 3.0
    test_mm = np.float32([[350, 0], [250, 150], [450, -200]])
    px = cv2.perspectiveTransform(test_mm.reshape(-1, 1, 2), Hc).reshape(-1, 2)
    got = cal.pixel_to_table(H, px)
    assert np.abs(got - test_mm).max() < 4.0  # mm


def test_missing_markers():
    with pytest.raises(RuntimeError):
        cal.compute_homography(np.full((480, 640, 3), 128, np.uint8), VIS)


def test_save_load(tmp_path):
    H = np.eye(3) * 2
    cal.save(H, tmp_path / "c.yaml")
    assert np.allclose(cal.load(tmp_path / "c.yaml"), H)


# ---------- detection ----------
def test_color_detector():
    img = np.full((480, 640, 3), 230, np.uint8)
    cv2.rectangle(img, (100, 100), (160, 140), (0, 0, 220), -1)      # red (BGR)
    cv2.circle(img, (400, 300), 30, (220, 60, 0), -1)                # blue
    box = cv2.boxPoints(((500, 120), (80, 30), 30)).astype(int)
    cv2.fillPoly(img, [box], (0, 200, 0))                            # green, rotated
    dets = {d.label: d for d in ColorDetector(VIS)(img)}
    assert set(dets) == {"red", "blue", "green"}
    assert abs(dets["red"].center[0] - 130) < 3 and abs(dets["red"].center[1] - 120) < 3
    assert abs(dets["blue"].center[0] - 400) < 3
    g = dets["green"].angle % 180
    assert min(abs(g - 30), abs(g - 210)) < 5


# ---------- serial protocol ----------
class FakePort:
    def __init__(self, replies):
        self.replies = list(replies)
        self.sent = []

    def write(self, b):
        self.sent.append(b.decode())

    def readline(self):
        return (self.replies.pop(0) + "\n").encode() if self.replies else b""

    def close(self):
        pass


def test_serial_protocol():
    p = FakePort(["# banner", "ok", "ok", "MOVING 1 2 3 4 5 50", "IDLE 10 20 30 40 50 15"])
    a = SerialArm("x", ser=p)
    a.move([10, 20, 30, 40, 50], 150)
    a.gripper(15)
    a.wait(timeout=5)
    assert p.sent[:2] == ["M 10 20 30 40 50 100\n", "G 15\n"]


def test_serial_error():
    with pytest.raises(ArmError):
        SerialArm("x", ser=FakePort(["err nope"])).move([0] * 5, 10)


# ---------- planner ----------
def test_pick_and_place_sim():
    arm = SimArm()
    r = Robot(arm, ARM)
    r.pick_and_place((350, 100), r.bin_for("red"), r.grasp_z("red"), yaw=20)
    grips = [h[1] for h in arm.history if h[0] == "G"]
    assert grips == [100, 15, 100]
    assert arm.history[-1][0] == "M" and arm.history[-1][1] == [0] * 5  # ended home


def test_pick_refuses_outside_workspace_without_moving():
    arm = SimArm()
    r = Robot(arm, ARM)
    with pytest.raises(Unreachable):
        r.pick_and_place((900, 0), r.bin_for("red"), 15)
    assert arm.history == []


# ---------- llm ----------
def test_llm_parse_and_fallback():
    objs = [{"index": 0, "label": "red"}, {"index": 1, "label": "blue"}]
    bins = ["red", "blue", "default"]
    assert parse_reply('sure! {"pick": 1, "bin": "red", "say": "ok"}', 2, bins) == \
        {"pick": 1, "bin": "red", "say": "ok"}
    assert parse_reply('{"pick": 7, "bin": "moon"}', 2, bins)["pick"] is None
    k = keyword_choose("put the blue block in the red bin", objs, bins)
    assert k["pick"] == 1 and k["bin"] == "red"
