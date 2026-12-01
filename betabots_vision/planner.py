"""Turns 'pick object at (x, y, yaw)' into a safe sequence of arm moves."""
from __future__ import annotations

import logging

from .kinematics import JointMap, Links, Unreachable, forward, inverse

log = logging.getLogger("planner")


class Robot:
    def __init__(self, arm, cfg: dict):
        self.arm = arm
        self.cfg = cfg
        self.links = Links.from_cfg(cfg)
        self.jmap = JointMap(cfg)
        self.speed = cfg["motion"]["speed"]
        self.ws = cfg["workspace"]

    # --- primitives -------------------------------------------------------
    def check_workspace(self, x, y, z):
        for v, k in ((x, "x"), (y, "y"), (z, "z")):
            lo, hi = self.ws[k]
            if not lo <= v <= hi:
                raise Unreachable(f"{k}={v:.0f} outside workspace [{lo}, {hi}]")

    def solve(self, x, y, z, yaw=0.0):
        """IK with straight-down tool; falls back to a tilted tool if needed."""
        self.check_workspace(x, y, z)
        last = None
        for pitch in (-90, -75, -60, -45):
            try:
                q = inverse(self.links, x, y, z, pitch, yaw)
                self.jmap.check_limits(q)
                return q
            except Unreachable as e:
                last = e
        raise last

    def go_joints(self, q: dict, speed=None):
        self.arm.move(self.jmap.to_steps(q), speed or self.speed)
        self.arm.wait()

    def go(self, x, y, z, yaw=0.0, speed=None):
        q = self.solve(x, y, z, yaw)
        log.info("go (%.0f, %.0f, %.0f) yaw %.0f -> %s", x, y, z, yaw,
                 {k: round(v, 1) for k, v in q.items()})
        self.go_joints(q, speed)
        return q

    def line(self, x, y, z0, z1, yaw, n):
        for i in range(1, n + 1):
            self.go(x, y, z0 + (z1 - z0) * i / n, yaw, speed=max(5, self.speed // 2))

    def home(self):
        self.go_joints(self.jmap.home())

    def grip(self, pct):
        self.arm.gripper(pct)
        self.arm.wait()

    def where(self):
        _, steps, _ = self.arm.status()
        return forward(self.links, self.jmap.from_steps(steps))

    # --- tasks ------------------------------------------------------------
    def pick_and_place(self, pick, place, grasp_z, yaw=0.0):
        m, g = self.cfg["motion"], self.cfg["gripper"]
        hov, n = m["hover_height"], m["descent_steps"]
        px, py = pick
        # Validate every pose BEFORE moving so we never stop half way.
        for pt in ((px, py, grasp_z + hov, yaw), (px, py, grasp_z, yaw),
                   (place["x"], place["y"], place["z"] + hov, 0),
                   (place["x"], place["y"], place["z"], 0)):
            self.solve(*pt)
        self.grip(g["open"])
        self.go(px, py, grasp_z + hov, yaw)
        self.line(px, py, grasp_z + hov, grasp_z, yaw, n)
        self.grip(g["closed"])
        self.line(px, py, grasp_z, grasp_z + hov, yaw, n)
        self.go(place["x"], place["y"], place["z"] + hov)
        self.line(place["x"], place["y"], place["z"] + hov, place["z"], 0, max(1, n // 2))
        self.grip(g["open"])
        self.go(place["x"], place["y"], place["z"] + hov)
        self.home()

    def bin_for(self, label: str) -> dict:
        b = self.cfg["bins"]
        return b.get(label, b["default"])

    def grasp_z(self, label: str) -> float:
        gz = self.cfg["grasp_z"]
        return float(gz.get(label, gz["default"]))
