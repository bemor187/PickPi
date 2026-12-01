"""Forward/inverse kinematics for a 5-DOF arm: base yaw, shoulder, elbow,
wrist pitch, wrist roll. Angle conventions are documented in config/arm.yaml."""
from __future__ import annotations

import math
from dataclasses import dataclass

JOINTS = ("base", "shoulder", "elbow", "wrist_pitch", "wrist_roll")


class Unreachable(ValueError):
    pass


@dataclass
class Links:
    base_height: float
    upper_arm: float
    forearm: float
    tool: float

    @classmethod
    def from_cfg(cls, cfg: dict) -> "Links":
        l = cfg["links"]
        return cls(float(l["base_height"]), float(l["upper_arm"]),
                   float(l["forearm"]), float(l["tool"]))


def forward(links: Links, q: dict) -> tuple[float, float, float, float]:
    """Joint angles (deg) -> (x, y, z, tool_pitch_deg) of the grasp point."""
    yaw = math.radians(q["base"])
    a1 = math.radians(q["shoulder"])
    a12 = a1 + math.radians(q["elbow"])
    a123 = a12 + math.radians(q["wrist_pitch"])
    r = links.upper_arm * math.cos(a1) + links.forearm * math.cos(a12) + links.tool * math.cos(a123)
    z = links.base_height + links.upper_arm * math.sin(a1) + links.forearm * math.sin(a12) + links.tool * math.sin(a123)
    return r * math.cos(yaw), r * math.sin(yaw), z, math.degrees(a123)


def inverse(links: Links, x: float, y: float, z: float,
            pitch_deg: float = -90.0, roll_deg: float = 0.0,
            elbow_up: bool = True) -> dict:
    """Grasp point (mm) + tool pitch (deg from horizontal, -90 = straight down)
    -> joint angles (deg). roll_deg is the tool roll in the WORLD frame (object
    yaw on the table); it is converted to a wrist roll relative to the base."""
    yaw = math.atan2(y, x)
    r = math.hypot(x, y)
    phi = math.radians(pitch_deg)
    rw = r - links.tool * math.cos(phi)
    zw = z - links.base_height - links.tool * math.sin(phi)
    L2, L3 = links.upper_arm, links.forearm
    d = (rw * rw + zw * zw - L2 * L2 - L3 * L3) / (2 * L2 * L3)
    if d > 1 + 1e-9 or d < -1 - 1e-9:
        raise Unreachable(f"target ({x:.0f},{y:.0f},{z:.0f}) out of reach")
    d = max(-1.0, min(1.0, d))
    s = math.sqrt(1 - d * d) * (-1 if elbow_up else 1)
    a2 = math.atan2(s, d)
    a1 = math.atan2(zw, rw) - math.atan2(L3 * math.sin(a2), L2 + L3 * math.cos(a2))
    a3 = phi - a1 - a2
    # Top-down grasp: wrist roll = object yaw minus base yaw, wrapped to +-90
    # (a parallel/3-finger grip is symmetric every 180 deg).
    roll = roll_deg - math.degrees(yaw)
    roll = (roll + 90) % 180 - 90
    return {
        "base": math.degrees(yaw),
        "shoulder": math.degrees(a1),
        "elbow": math.degrees(a2),
        "wrist_pitch": _wrap(math.degrees(a3)),
        "wrist_roll": roll,
    }


def _wrap(a: float) -> float:
    return (a + 180) % 360 - 180


class JointMap:
    """IK degrees <-> motor step targets, with limits and optional differential wrist."""

    def __init__(self, cfg: dict):
        self.j = cfg["joints"]
        self.diff = bool(cfg.get("wrist_differential", False))

    def steps_per_deg(self, name: str) -> float:
        j = self.j[name]
        return j["motor_steps"] * j["microsteps"] * j["gear_ratio"] / 360.0

    def check_limits(self, q: dict) -> None:
        for n in JOINTS:
            lo, hi = self.j[n]["min_deg"], self.j[n]["max_deg"]
            if not lo - 1e-6 <= q[n] <= hi + 1e-6:
                raise Unreachable(f"{n}={q[n]:.1f} deg outside [{lo}, {hi}]")

    def to_steps(self, q: dict) -> list[int]:
        self.check_limits(q)
        motor = []
        for n in JOINTS:
            j = self.j[n]
            motor.append(j["direction"] * (q[n] - j["home_deg"]))
        if self.diff:
            p, r = motor[3], motor[4]
            motor[3], motor[4] = p + r, p - r
        return [round(m * self.steps_per_deg(n)) for m, n in zip(motor, JOINTS)]

    def from_steps(self, steps: list[int]) -> dict:
        motor = [s / self.steps_per_deg(n) for s, n in zip(steps, JOINTS)]
        if self.diff:
            a, b = motor[3], motor[4]
            motor[3], motor[4] = (a + b) / 2, (a - b) / 2
        return {n: motor[i] / self.j[n]["direction"] + self.j[n]["home_deg"]
                for i, n in enumerate(JOINTS)}

    def home(self) -> dict:
        return {n: self.j[n]["home_deg"] for n in JOINTS}
