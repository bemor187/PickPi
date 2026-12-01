# PickPi: Project Status and Findings

**The single source of truth.** Read this before doing any work. Update it when facts change.
Last updated: 2026-12-01.

## Goal

Someone with **zero experience** can build a working PickPi from the repo alone:
- step-by-step instructions with images
- every document needed (guide, wiring, BOM, troubleshooting)
- a parts list we have **proven works** by building it ourselves
- every file needed (STLs, firmware, Pi software, configs)

## Where things live

| Thing | Location |
|---|---|
| PickPi code | https://github.com/bemor187/PickPi |
| Arm CAD (upstream fork) | https://github.com/bemor187/BetaBots-Robot-Arm-Project |
| Original arm project | https://hackaday.io/project/3800-3d-printable-robot-arm |
| Roadmap whiteboard | https://claude.ai/artifact/Gm2zPSvwjvKoXQTtYYYXZT ("PickPi — Roadmap to Completion") |
| CAD work order | `docs/CAD_EXPORT_SPEC.md` |

## Verified facts (checked 2026-12-01; don't re-investigate)

### Software: done, sim only
- v0.1 on GitHub: camera (Pi Cam/USB), color + YOLO ONNX detection, ArUco calibration, 5-DOF IK, planner, simulated arm, local-LLM `say`, MJPEG preview, Mega/RAMPS firmware.
- 16 pytest tests pass, including on a fresh clone. In end-to-end runs on synthetic frames, positions came back within about 1 mm.
- The firmware compiles against stand-in Arduino libraries (both gripper options). **It has not been compiled with the real Arduino toolchain or run on hardware.**
- **Nothing has run on a physical arm.**

### The BetaBots repo (upstream, 2015–2016)
- **No STL files for the V4 arm.** `Green/stl`, `Blue/`, `Orange/stl` and `Harmonic/` hold only READMEs. The only STLs are the 3 gripper fingers.
- **STEP files exist and are usable:** `Green/step/` holds 8 files (the full arm, 145 named parts, plus 7 sub-assemblies).
- **Native Inventor `.ipt` files exist for all 38 printed parts**, including the print-split versions of the 3 oversized parts (upper arm C, shoulder base, wrist A). The STEP files only have those parts whole.
- **No firmware, no assembly instructions, no wiring diagram, no published link lengths or gear ratios.** All of that has to come from us.
- **BOM** (`Green/RobotV4_BOM.xlsx`, German): 30 printed-part rows (about 5.9 kg ABS); motors are 1× NEMA23 (5709X-01S), 2× NEMA24 L88 (24HS34-3504D, 3.5 A), 1× NEMA17 L48, 1× NEMA17 L60; plus 5 magnetic encoders, a HerkuleX DRS-0101, T2.5/T5 belts and pulleys, and bearings (608, 61807, 61818, 624, 626, F624ZZ).
- **Gripper mismatch:** the repo's three-finger gripper is driven by a **12 V DC motor with a worm gear**. PickPi firmware currently supports only a hobby servo or a HerkuleX. Fix by adding DC-motor support or by choosing a servo gripper.

### This environment's limits (so we don't retry dead ends)
- Cloud Claude sessions **cannot create GitHub repos** and **cannot change repo settings** (description, topics). They **can push** once a repo exists and push access is attached.
- Claude's shell on the user's PC is a Linux VM. It **can't use the Windows `gh` login**, and computer control **can't type in terminals**. For gh tasks, use Claude Code running on the PC.
- Cloud sessions have no CAD software. CAD work goes to the user's **SolidWorks agent**.

## Required gear (planned; NOT yet proven)

From the README plus the gaps found:
- Raspberry Pi 5 (4 GB+), official 27 W USB-C power supply, microSD 32 GB+, Active Cooler
- Pi Camera Module 3 **plus a 22-to-15-pin cable** (the Pi 5 uses the smaller connector), or a USB webcam
- Arduino Mega 2560 + RAMPS 1.4 and a USB A-to-B cable to the Pi
- External stepper drivers for the NEMA23/24s (TB6600/DM542 class); A4988/DRV8825 sticks for the NEMA17s
- 24 V stepper power supply (around 10 A+), a 12 V feed for the RAMPS, fuse, wiring, connectors
- E-stop switch that cuts stepper power
- Camera mount, Pi/electronics enclosure, printed ArUco markers, colored test blocks
- All BOM mechanical parts, plus about 6 kg of filament

This becomes the **verified BOM** only after the reference build (Phase 3).

## Roadmap to "zero-experience ready"

| Phase | Work | Owner | Status |
|---|---|---|---|
| 0 | Decide: V4 only, or V4 plus a cheaper beginner arm | User | **Open** |
| 1 | PickPi software v0.1 | Claude | ✅ Done (sim) |
| 2 | Export all STLs, STEPs, renders and exploded views per `CAD_EXPORT_SPEC.md` | SolidWorks agent | Ready to start |
| 2b | Design missing parts: camera mount, electronics enclosure, marker holders | SolidWorks agent | Not started |
| 3 | **Reference build**: order parts, print, assemble, wire, photograph every step, log fixes and real costs | User | Not started |
| 4 | Measure the real arm → `config/arm.yaml`; firmware bring-up; first real pick | User + Claude | Blocked on 3 |
| 5 | Software for beginners: encoder homing, one-command installer or SD image, web control panel with calibration wizard, gripper firmware matching the chosen gripper | Claude | Partly startable now |
| 6 | Docs: illustrated build guide (PDF), wiring diagram, verified BOM with links and prices, troubleshooting | Claude (uses Phase 3 photos) | Skeleton startable now |
| 7 | Release v1.0 "verified build", demo video, launch post | User + Claude | Blocked on 4 |

## Open questions

- Phase 0 decision (above).
- Gripper: keep the DC-motor three-finger gripper (add firmware), or switch to a servo gripper?
- Camera: Pi Camera Module 3 or USB webcam for the reference build?
- `encoder_kappe_clear` (clear polycarbonate) and `T25-06-44_2` (printed or aluminium Z44 pulley?): answered by the CAD pass.
- Which magnetic encoder chip the V4 used (needed for homing); check the Hackaday page or the encoder CAD.
