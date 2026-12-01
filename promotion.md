# promotion.md — PickPi

Last reviewed: 2026-12-01 (America/New_York).

## What it is

PickPi is AI vision pick-and-place software for the open-source BetaBots V4 3D-printable robot arm, running on a Raspberry Pi 5 with a Pi Camera or USB webcam. The tagline is "Point a camera. Say a word. The arm grabs it." Repo: https://github.com/bemor187/PickPi

Arm design credit: BetaBots / chaozlabs (https://hackaday.io/project/3800-3d-printable-robot-arm). Brian wrote the PickPi software, with AI-agent help.

## Current status

v0.1 software is complete and tested in **simulation only**. It has **not** run on a physical arm yet.

## Real milestones

- 2026-12-01: v0.1 pushed to GitHub.
- Vision: color-block detection (OpenCV) plus YOLOv8 ONNX object detection (no PyTorch needed on the Pi).
- ArUco-marker calibration converts camera pixels to millimeters on the table, with the camera at any angle.
- Closed-form 5-DOF inverse kinematics with joint limits and a workspace safety box.
- Pick-and-place planner and a simulated arm, so the whole pipeline runs on a laptop with no hardware.
- `say "put the blue block in the red bin"`: natural-language commands through a local LLM (LM Studio), with an offline keyword fallback.
- Arduino Mega + RAMPS firmware for 5 steppers plus the gripper (hobby servo or HerkuleX).
- Live MJPEG preview in the browser for a headless Pi.
- 16 unit tests pass. In end-to-end runs on synthetic camera frames, object positions came back within about 1 mm.

## Next up

1. Export printable STLs from the BetaBots STEP/Inventor CAD (upstream never published V4 STLs).
2. Measure the real arm's link lengths, gear ratios and joint directions, and put them in `config/arm.yaml` (the shipped values are placeholders).
3. Wire the Mega and RAMPS with external NEMA23/24 drivers, then flash the firmware.
4. Do the first real pick-and-place at low speed.
5. Record the sort demo and the voice demo videos.

## Brag points (true today)

- Full camera-to-arm pipeline with an LLM command layer that runs 100% locally on a Pi 5 setup.
- The whole thing can be tried with zero hardware: generate a demo scene, then run `sort`.
- Open source (MIT), built for a free, open 3D-printable arm.

## Never claim

- That PickPi has picked up a real object or run on a physical arm (not yet).
- That the firmware has run on hardware (it has only been compiled against stand-in libraries).
- That YOLO mode has been tested on the Pi.
- That Brian designed the BetaBots arm itself.
- Any accuracy or speed numbers from real hardware.

## Promo status

Code-only teaser is OK ("building this, sim works"). **Hold the big launch post until there's real-arm video.**
