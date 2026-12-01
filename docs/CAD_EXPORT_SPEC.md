# CAD Export Spec: BetaBots V4 printable files

**For:** the SolidWorks agent (or anyone doing the CAD work).
**Goal:** a complete, correctly named set of printable STLs (plus per-part STEPs) for the BetaBots V4 "Green" arm, committed to the PickPi repo.
**Why this exists:** the BetaBots repo has **no STL files for the V4 arm**. We checked on 2026-12-01 (see `docs/PROJECT_STATUS.md`). Don't re-investigate that; start here.

## Source files (repo: https://github.com/bemor187/BetaBots-Robot-Arm-Project)

| What | Path | Notes |
|---|---|---|
| Full arm STEP | `Green/step/RobotV4.stp` | 145 named parts, 31 MB. Imports as an assembly. |
| Sub-assembly STEPs | `Green/step/{RotBase,Shoulder,Elbow,forearm,Wrist,WristRot,GripperMount}.stp` | Same parts, grouped by joint. Handy for the build-guide images. |
| Native Inventor parts | `Green/Inventor/Workspace/v4/_printed parts/*.ipt` (38 files) | **Has the print-split versions of the big parts.** |
| More Inventor parts | `Green/Inventor/Workspace/v4/_misc parts/` | `CoverBase.ipt`, `Drehkranz.ipt`, `Drehkranz_B.ipt` live here, not in `_printed parts`. |
| Bill of materials | `Green/RobotV4_BOM.xlsx` (German) | Printed parts = rows with material `ABS-Kunststoff`. |
| Gripper | `ThreeFingerGripper/stl/Finger{L,M,R}.stl`, `ThreeFingerGripper/step/3_finger_gripper.stp`, `ThreeFingerGripper/inventor/Gripper V1/` | Only the 3 fingers have STLs; the rest of the gripper needs exporting too. |

Empty, so ignore them: `Blue/`, `Orange/stl`, `Harmonic/`, `Green/stl` (each holds only a README).

## The big parts are split for printing, and only the .ipt files have the splits

The STEP files contain these parts **whole**, and they're too big to print in one piece. Use the `.ipt` split versions:

| BOM part | Whole (in STEP) | Print as (from `_printed parts/`) |
|---|---|---|
| Upper arm C | `OberArm_C` (1.0 kg) | `OberArm_C_print_1.ipt`, `_print_2.ipt`, `_print_3.ipt` |
| Shoulder base | `Shoulder_basis_N24` (0.89 kg) | `shoulder_basis_print_A.ipt`, `_B.ipt`, `_C.ipt` |
| Wrist A | `Wrist_A` (0.24 kg) | `Wrist_A_print.ipt`, `Wrist_B_print.ipt` |

If SolidWorks can't open those `.ipt` files, split the whole STEP part yourself, mirror the Inventor split lines as closely as you can, and **note it in the manifest**.

## Printed parts checklist (from the V4 BOM, 30 rows)

| # | BOM name | Qty | Mass | Source |
|---|---|---|---|---|
| 1 | 60zGelenk | 1 | 141 g | `_printed parts/60zGelenk.ipt` |
| 2 | Cable_Cover | 1 | 9 g | `_printed parts/` |
| 3 | Cover_G2 | 1 | 12 g | `_printed parts/` |
| 4 | CoverBase | 1 | 707 g | `_misc parts/CoverBase.ipt` |
| 5 | Drehkranz (slewing ring) | 1 | 77 g | `_misc parts/Drehkranz.ipt` |
| 6 | Drehkranz_B | 1 | 91 g | `_misc parts/Drehkranz_B.ipt` |
| 7 | EncoderDistanz | 1 | 7 g | `_printed parts/` |
| 8 | GripperMount_b | 1 | 7 g | `_printed parts/` |
| 9 | GripperMountPlate | 1 | 3 g | `_printed parts/` |
| 10 | GripperMountPlatehock | 1 | 7 g | `_printed parts/` |
| 11 | LagerKlemme (bearing clamp) | 1 | 6 g | `_printed parts/` |
| 12 | magHexMount | **2** | 1 g | `_printed parts/` |
| 13 | MotorCoverN24_3 | 1 | 120 g | `_printed parts/` |
| 14 | OberArm_A (upper arm) | 1 | 438 g | `_printed parts/` |
| 15 | OberArm_B | 1 | 450 g | `_printed parts/` |
| 16 | OberArm_C | 1 → **3 pieces** | 1000 g | `OberArm_C_print_1..3.ipt` |
| 17 | OberArmMagnet | 1 | 29 g | `_printed parts/` |
| 18 | RotBase | 1 | 911 g | `_printed parts/` |
| 19 | rotBaseMagnetMount | 1 | 8 g | `_printed parts/` |
| 20 | rotNema23Mount | 1 | 63 g | `_printed parts/` |
| 21 | RotoatorGear Z60 | 1 | 46 g | `_printed parts/RotoatorGear.ipt` |
| 22 | Shoulder_basis_N24 | 1 → **3 pieces** | 888 g | `shoulder_basis_print_A..C.ipt` |
| 23 | Timing pulley T2.5 Z60 | 1 | 19 g | `_printed parts/Synchrone Riemenscheibe_60z_2.ipt` |
| 24 | unterArmSegment_A (forearm) | 1 | 288 g | `_printed parts/` |
| 25 | unterArmSegment_B | 1 | 284 g | `_printed parts/` |
| 26 | Wrist_A | 1 → **2 pieces** | 236 g | `Wrist_A_print.ipt`, `Wrist_B_print.ipt` |
| 27 | Wrist_Cover_2 | 1 | 5 g | `_printed parts/` |
| 28 | WristBearingHolder | 1 | 3 g | `_printed parts/` |
| 29 | WristCableHolder | 1 | 4 g | `_printed parts/` |
| 30 | encoder_kappe (encoder cap) | **3** | 4 g | `_printed parts/` |

Also export these, and flag their status in the manifest:
- `encoder_kappe_clear` ×3: the BOM says **clear polycarbonate**, not ABS. Print clear PETG/PC, or check whether it needs to be clear at all (LED encoders).
- `T25-06-44_2.ipt` in `_printed parts`: the BOM lists the Z44 pulley as aluminium. Figure out whether it's meant to be printed.
- Extra `.ipt` files in `_printed parts` that aren't BOM rows: `GripperMountProxxon`, `edingClamp`, `rotBaseMagnetMountQube`, `ShoulderBase`. Likely alternates or older versions. List them; don't print by default.
- The gripper body parts (everything in the gripper assembly except fingers, motor and gears that are bought).

Total printed mass is about **5.9 kg** of ABS before supports. Large parts (RotBase, CoverBase, OberArm A/B) need a big print bed; record each part's bounding box.

## Output (commit to github.com/bemor187/PickPi)

```
cad/
  stl/       <NN>_<BOMName>[_partX].stl   e.g. 16_OberArm_C_part1.stl, 12_magHexMount.stl
  step/      same names, .step (one part per file)
  renders/   one PNG per part (isometric, plain background); used in the build guide
  assembly/  exploded-view PNGs per sub-assembly (base, shoulder, elbow, forearm, wrist, gripper)
  manifest.csv
```

- **Units: mm.** STL: binary, fine resolution (deviation ≤ 0.01 mm, angle ≤ 5°).
- Export in the **recommended print orientation** (flat side on Z=0) and say so in the manifest.
- Names: `NN` = the row # above, then the BOM name with spaces as `_`, then `_part1/2/3` for split pieces.

`manifest.csv` columns:
`nn,bom_name,file,qty,material,mass_g,bbox_mm_xyz,orientation,supports(y/n),infill_pct,walls,source_file,notes`

Material: ABS per the BOM. If you recommend something else (PETG/ASA), say why in `notes`.

## Done means

- [ ] All 30 BOM rows exported, and the 3 split parts exported as pieces (35 STL files: 30 rows, plus the extra pieces from the 3 split parts)
- [ ] Every STL opens cleanly (manifold, no inverted normals) and its bbox matches the CAD
- [ ] `manifest.csv` complete
- [ ] Renders and exploded views done
- [ ] Open questions written into `docs/PROJECT_STATUS.md` under "Open questions"
- [ ] `HANDOFF.md` and `promotion.md` updated (standing rule)
