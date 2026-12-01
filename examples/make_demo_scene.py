"""Render a fake overhead camera frame (4 ArUco markers + colored blocks at known
arm-frame positions) so you can try the whole pipeline on a PC, no camera/arm:

  python examples/make_demo_scene.py demo.jpg
  python -m betabots_vision --image demo.jpg calibrate
  python -m betabots_vision --image demo.jpg detect --save out.jpg
  python -m betabots_vision --image demo.jpg sort
"""
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from test_all import camera_H, synth_table  # noqa: E402

BLOCKS = [  # label, BGR, x_mm, y_mm, yaw_deg (table frame)
    ("red", (0, 0, 220), 350, 120, 20),
    ("blue", (220, 60, 0), 420, -150, -35),
    ("green", (0, 190, 0), 280, -40, 60),
]

Hc = camera_H()
img = synth_table(Hc)
for _, bgr, x, y, yaw in BLOCKS:
    a = np.radians(yaw)
    rect = []
    for dx, dy in ((-25, -15), (25, -15), (25, 15), (-25, 15)):  # 50 x 30 mm block
        rect.append([x + dx * np.cos(a) - dy * np.sin(a), y + dx * np.sin(a) + dy * np.cos(a)])
    px = cv2.perspectiveTransform(np.float32(rect).reshape(-1, 1, 2), Hc).reshape(-1, 2)
    cv2.fillPoly(img, [px.astype(np.int32)], bgr)
out = sys.argv[1] if len(sys.argv) > 1 else "demo.jpg"
cv2.imwrite(out, img)
print("wrote", out, "- true positions:", [(b[0], b[2], b[3], b[4]) for b in BLOCKS])
