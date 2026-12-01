"""Arm backends. SimArm logs moves (default, safe). SerialArm talks to the
firmware in firmware/betabots_controller over USB.

Protocol (115200 baud, newline-terminated, one reply line per command):
  M s0 s1 s2 s3 s4 F   absolute step targets for 5 motors, F = speed 1-100 -> ok
  G p                  gripper 0-100 (0 = closed, 100 = open)               -> ok
  ?                    status -> "<IDLE|MOVING> s0 s1 s2 s3 s4 g"
  Z                    set current position as zero (arm in home pose)      -> ok
  E 0|1                disable/enable motor drivers                         -> ok
  S                    stop now (decelerates to halt)                        -> ok
Errors come back as "err <message>".
"""
from __future__ import annotations

import logging
import time

log = logging.getLogger("arm")


class ArmError(RuntimeError):
    pass


class SimArm:
    def __init__(self, move_time: float = 0.0):
        self.steps = [0] * 5
        self.grip = 100
        self.history: list[tuple] = []
        self.move_time = move_time

    def move(self, steps: list[int], speed: int) -> None:
        log.info("SIM move steps=%s speed=%d", steps, speed)
        self.history.append(("M", list(steps), speed))
        self.steps = list(steps)
        if self.move_time:
            time.sleep(self.move_time)

    def gripper(self, pct: int) -> None:
        log.info("SIM gripper %d", pct)
        self.history.append(("G", pct))
        self.grip = pct

    def wait(self, timeout: float = 60) -> None:
        pass

    def zero(self) -> None:
        self.steps = [0] * 5

    def enable(self, on: bool) -> None:
        self.history.append(("E", int(on)))

    def stop(self) -> None:
        self.history.append(("S",))

    def status(self):
        return "IDLE", list(self.steps), self.grip

    def close(self) -> None:
        pass


class SerialArm:
    def __init__(self, port: str, baud: int = 115200, ser=None):
        if ser is None:
            import serial  # pip install pyserial
            ser = serial.Serial(port, baud, timeout=2)
            time.sleep(2.0)  # Mega resets when the port opens
            ser.reset_input_buffer()
        self.ser = ser

    def _cmd(self, line: str) -> str:
        self.ser.write((line + "\n").encode())
        deadline = time.time() + 3
        while time.time() < deadline:
            raw = self.ser.readline().decode(errors="replace").strip()
            if not raw or raw.startswith("#"):  # '#' = firmware debug/banner lines
                continue
            if raw.startswith("err"):
                raise ArmError(f"{line!r} -> {raw}")
            return raw
        raise ArmError(f"no reply to {line!r}")

    def move(self, steps: list[int], speed: int) -> None:
        speed = max(1, min(100, int(speed)))
        self._cmd("M " + " ".join(str(int(s)) for s in steps) + f" {speed}")

    def gripper(self, pct: int) -> None:
        self._cmd(f"G {max(0, min(100, int(pct)))}")

    def status(self):
        parts = self._cmd("?").split()
        if len(parts) != 7:
            raise ArmError(f"bad status {parts}")
        return parts[0], [int(p) for p in parts[1:6]], int(parts[6])

    def wait(self, timeout: float = 60) -> None:
        t0 = time.time()
        while time.time() - t0 < timeout:
            if self.status()[0] == "IDLE":
                return
            time.sleep(0.05)
        self.stop()
        raise ArmError("move timed out")

    def zero(self) -> None:
        self._cmd("Z")

    def enable(self, on: bool) -> None:
        self._cmd(f"E {int(on)}")

    def stop(self) -> None:
        try:
            self._cmd("S")
        except Exception:
            pass

    def close(self) -> None:
        self.ser.close()
