"""Pixel -> table (arm frame) mapping using 4+ ArUco markers at known spots.
The camera can be at any angle; a homography maps the table plane exactly."""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import yaml


def _dict(name: str):
    return cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, name))


def detect_markers(frame, dict_name: str = "DICT_4X4_50") -> dict[int, np.ndarray]:
    """Returns {marker_id: center_px (x, y)}."""
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if frame.ndim == 3 else frame
    det = cv2.aruco.ArucoDetector(_dict(dict_name), cv2.aruco.DetectorParameters())
    corners, ids, _ = det.detectMarkers(gray)
    out = {}
    if ids is not None:
        for c, i in zip(corners, ids.flatten()):
            out[int(i)] = c.reshape(4, 2).mean(axis=0)
    return out


def compute_homography(frame, cfg: dict) -> tuple[np.ndarray, float]:
    cal = cfg["calibration"]
    known = {int(k): v for k, v in cal["markers"].items()}
    found = detect_markers(frame, cal.get("aruco_dict", "DICT_4X4_50"))
    ids = [i for i in known if i in found]
    if len(ids) < 4:
        raise RuntimeError(f"need 4 calibration markers, saw {sorted(found)} "
                           f"(expected {sorted(known)})")
    px = np.array([found[i] for i in ids], dtype=np.float32)
    mm = np.array([known[i] for i in ids], dtype=np.float32)
    H, _ = cv2.findHomography(px, mm)
    if H is None:
        raise RuntimeError("homography failed (markers collinear?)")
    err = float(np.abs(pixel_to_table(H, px) - mm).max())
    return H, err


def pixel_to_table(H: np.ndarray, pts) -> np.ndarray:
    pts = np.asarray(pts, dtype=np.float32).reshape(-1, 1, 2)
    return cv2.perspectiveTransform(pts, H).reshape(-1, 2)


def table_to_pixel(H: np.ndarray, pts) -> np.ndarray:
    return pixel_to_table(np.linalg.inv(H), pts)


def angle_to_table(H: np.ndarray, center_px, angle_deg: float) -> float:
    """Convert an image-space orientation to a table-space yaw (deg)."""
    a = np.radians(angle_deg)
    p0 = np.asarray(center_px, dtype=np.float32)
    p1 = p0 + 20 * np.array([np.cos(a), np.sin(a)], dtype=np.float32)
    t0, t1 = pixel_to_table(H, [p0, p1])
    return float(np.degrees(np.arctan2(t1[1] - t0[1], t1[0] - t0[0])))


def save(H: np.ndarray, path: Path) -> None:
    path.write_text(yaml.safe_dump({"homography": H.tolist()}))


def load(path: Path) -> np.ndarray | None:
    if not path.exists():
        return None
    return np.array(yaml.safe_load(path.read_text())["homography"], dtype=np.float64)


def marker_sheet(out: Path, ids=(0, 1, 2, 3), dict_name="DICT_4X4_50", px=400) -> None:
    """Writes one PNG per marker plus a 2x2 sheet. Print at a size where the
    marker is ~50-80 mm wide; exact size doesn't matter (only centers are used)."""
    d = _dict(dict_name)
    tiles = []
    for i in ids:
        m = cv2.aruco.generateImageMarker(d, i, px)
        m = cv2.copyMakeBorder(m, 60, 100, 60, 60, cv2.BORDER_CONSTANT, value=255)
        cv2.putText(m, f"id {i}", (60, m.shape[0] - 35), cv2.FONT_HERSHEY_SIMPLEX,
                    1.4, 0, 3)
        cv2.imwrite(str(out / f"marker_{i}.png"), m)
        tiles.append(m)
    sheet = np.vstack([np.hstack(tiles[0:2]), np.hstack(tiles[2:4])])
    cv2.imwrite(str(out / "markers_sheet.png"), sheet)
