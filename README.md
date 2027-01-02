# PickPi 🦾👁️

**Point a camera. Say a word. The arm grabs it.**

PickPi is AI vision pick-and-place for the
[BetaBots V4 3D-printable robot arm](https://github.com/bemor187/BetaBots-Robot-Arm-Project),
running on a **Raspberry Pi 5** with a **Pi Camera or any USB webcam**.

- 🎯 **Sees objects** — color blocks out of the box (pure OpenCV, fast on a Pi 5), or any of 80 COCO objects with YOLOv8 ONNX (no PyTorch on the Pi)
- 📐 **Knows where they are in mm** — 4 printed ArUco markers → homography, camera can sit at any angle
- 🦿 **Solves the arm** — closed-form 5-DOF inverse kinematics, joint limits, workspace safety box, differential-wrist option
- 🗣️ **Takes plain-English orders** — `say "put the blue block in the red bin"` via a local LLM (LM Studio / llama.cpp / Ollama), with an offline keyword fallback
- 🧪 **Runs with no hardware** — sim arm + still-image mode; try the whole pipeline on a laptop
- 🔌 **Firmware included** — Arduino Mega + RAMPS 1.4, 5 steppers + gripper (hobby servo or HerkuleX DRS-0101)

```
 camera ──► detect ──► pixel→mm ──► pick target ──► IK ──► steps ──► USB ──► Mega/RAMPS ──► arm
  (Pi 5)    color/YOLO  homography   sort or LLM    5-DOF   config    serial   AccelStepper
```

> **Status — honest version:** the software is complete and tested in simulation
> (16 unit tests + end-to-end runs on synthetic camera frames, positions recovered
> within ~1 mm). It has **not** run on a physical arm yet. The BetaBots repo has CAD
> only — no published link lengths, gear ratios or firmware — so `config/arm.yaml`
> ships with clearly marked **GUESS** values you must measure.

## Hardware

| Part | Notes |
|---|---|
| BetaBots V4 "Green" arm | 5 steppers: NEMA23 base, 2× NEMA24, 2× NEMA17 (per the V4 BOM) |
| Raspberry Pi 5 | 4 GB+ recommended |
| Camera | Pi Camera Module 3 / HQ, or any UVC USB webcam |
| Arduino Mega 2560 + RAMPS 1.4 | X=base, Y=shoulder, Z=elbow, E0=wrist pitch, E1=wrist roll |
| External stepper drivers | NEMA23/24 need TB6600/DM542-class drivers on the RAMPS STEP/DIR/EN pins — A4988/DRV8825 sticks can't supply the current |
| Gripper | Hobby servo on D11, **or** HerkuleX DRS-0101 on Serial1 (D18/D19) |

Mount the camera looking down at the workspace (overhead or angled, both work). Pick a
home pose where the arm is **out of the camera's view**.

## Install (Pi 5, Raspberry Pi OS Bookworm)

Recommended: the one-command installer.

```bash
git clone https://github.com/bemor187/PickPi && cd PickPi
bash scripts/install.sh
```

It installs the apt packages, creates `.venv` with `--system-site-packages` (so `picamera2` stays visible), checks `cv2.aruco` and installs `opencv-contrib-python-headless` into the venv if needed, adds you to `dialout` for the Arduino serial port, and runs `python -m betabots_vision --help` as a smoke test. Add `--dry-run` to print the commands without running them. It is safe to run twice.

Or do the steps by hand:

```bash
sudo apt install -y python3-picamera2 python3-opencv python3-yaml python3-serial
git clone https://github.com/bemor187/PickPi && cd PickPi
python3 -m venv --system-site-packages .venv
.venv/bin/python -c "import cv2; cv2.aruco"   # must not error; else: .venv/bin/python -m pip install opencv-contrib-python-headless
```

Flash `firmware/betabots_controller/betabots_controller.ino` from the Arduino IDE
(install **AccelStepper** from Library Manager; pick the gripper `#define` at the top).

## Try it with no hardware (any PC)

```bash
pip install numpy opencv-contrib-python-headless pyyaml pytest
python examples/make_demo_scene.py demo.jpg
python -m betabots_vision --image demo.jpg calibrate
python -m betabots_vision --image demo.jpg detect --save out.jpg
python -m betabots_vision --image demo.jpg sort
python -m betabots_vision --image demo.jpg say "put the blue block in the red bin"
pytest -q
```

## Bring-up on the real arm

1. **Measure** link lengths, gear ratios, directions, limits → `config/arm.yaml`.
2. **Markers:** `python -m betabots_vision markers` → print, tape flat, measure each
   marker *center* in the arm frame (origin = base center on table, +X forward, +Y left) →
   `config/vision.yaml`.
3. **Calibrate:** `python -m betabots_vision calibrate` (check `config/calibration_check.jpg`).
4. **Tune colors:** `python -m betabots_vision hsv <x> <y>` on your blocks, adjust ranges.
5. **Zero:** put the arm in the home pose, `python -m betabots_vision --port /dev/ttyACM0 zero`.
6. **Test moves slowly** (`motion.speed: 10`), hand on the power switch:
   `--port /dev/ttyACM0 goto 300 0 150`, then `grip 0`, `grip 100`, `home`.
7. **Go:** `python -m betabots_vision --port /dev/ttyACM0 --stream sort`
   and watch at `http://<pi-ip>:8080/`.

Without `--port` every command uses the simulated arm. Ctrl-C sends a stop to the firmware.

## Commands

| Command | What it does |
|---|---|
| `markers` | write printable ArUco marker PNGs |
| `calibrate` | compute pixel → mm mapping |
| `detect [--once] [--save f.jpg]` | live detection with mm coords + yaw |
| `hsv X Y` | print HSV around a pixel (color tuning) |
| `sort` | pick every visible object into its bin, repeat until clear |
| `say "<text>"` | natural-language pick via local LLM |
| `goto X Y Z [--yaw]`, `home`, `grip P`, `zero` | manual control |

Global flags: `--port`, `--image`, `--stream`, `--show`, `--config`, `-v`.

## YOLO mode

On a PC: `pip install ultralytics && yolo export model=yolov8n.pt format=onnx imgsz=320`,
copy `yolov8n.onnx` to `models/`, set `detector: yolo` in `config/vision.yaml`
(optionally limit `classes: ["cup", "bottle"]`). Untested on-device so far.

## Serial protocol (115200, one reply per line)

| Send | Reply |
|---|---|
| `M s0 s1 s2 s3 s4 F` | `ok` — absolute step targets, speed 1–100 |
| `G p` | `ok` — gripper 0 (closed) … 100 (open) |
| `?` | `IDLE\|MOVING s0 s1 s2 s3 s4 g` |
| `Z` / `E 0\|1` / `S` | `ok` — zero here / drivers off-on / stop |

Errors: `err <msg>`. Lines starting with `#` are firmware info.

## Layout

```
betabots_vision/   camera, detect, calibrate, kinematics, planner, arm, llm, stream, CLI
config/            arm.yaml (geometry, MEASURE ME), vision.yaml (camera, colors, markers)
firmware/          Arduino Mega + RAMPS controller
examples/          synthetic scene generator
tests/             pytest suite
```

## Known limits / roadmap

Full status, verified findings and roadmap: [`docs/PROJECT_STATUS.md`](docs/PROJECT_STATUS.md). CAD work order: [`docs/CAD_EXPORT_SPEC.md`](docs/CAD_EXPORT_SPEC.md).

- The BetaBots repo has **no STL files for the V4 arm** (STEP and Inventor files only); export is in progress.

- Not yet validated on hardware; all arm numbers are placeholders until measured.
- No homing switches/encoder feedback yet — the arm must start in the home pose (the V4 BOM has 5 magnetic encoders; reading them is the next step).
- Grasp height is per-label from config (no depth camera).
- Joint moves are synchronized-arrival, not true straight-line Cartesian paths (descents are waypointed).

## Credits

Arm design: [BetaBots / chaozlabs](https://hackaday.io/project/3800-3d-printable-robot-arm).
PickPi software: bemor187. MIT licensed.
