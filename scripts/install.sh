#!/usr/bin/env bash
# PickPi one-command installer for Raspberry Pi OS Bookworm (Pi 5).
# Run from the repo root:  bash scripts/install.sh [--dry-run]
set -euo pipefail

DRY_RUN=0
for arg in "$@"; do
  case "$arg" in
    --dry-run)
      DRY_RUN=1
      ;;
    -h|--help)
      echo "Usage: bash scripts/install.sh [--dry-run]"
      echo "Installs the PickPi system packages and creates .venv (--system-site-packages)."
      echo "  --dry-run   print every command instead of running it"
      exit 0
      ;;
    *)
      echo "install.sh: unknown option: $arg (try --help)" >&2
      exit 2
      ;;
  esac
done

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

if [ "$(id -u)" -eq 0 ]; then
  echo "install.sh: do not run as root. Run as your normal user; the script uses sudo only for apt." >&2
  exit 1
fi

# Print a command in --dry-run mode, run it otherwise.
run() {
  if [ "$DRY_RUN" -eq 1 ]; then
    printf '+'
    printf ' %q' "$@"
    printf '\n'
  else
    "$@"
  fi
}

echo "== PickPi install (repo: $REPO_ROOT)"
if [ "$DRY_RUN" -eq 1 ]; then
  echo "== dry run: nothing will be changed"
fi

echo "== System packages (apt)"
run sudo apt-get install -y \
  python3-picamera2 python3-opencv python3-yaml python3-serial python3-numpy

echo "== Virtual environment (.venv)"
if [ -d .venv ]; then
  echo "== .venv already exists, reusing it"
else
  run python3 -m venv --system-site-packages .venv
fi

echo "== Camera/cv2 check (cv2.aruco)"
if [ "$DRY_RUN" -eq 1 ]; then
  echo '+ .venv/bin/python -c "import cv2; cv2.aruco"'
  echo '+ (if that fails) .venv/bin/python -m pip install opencv-contrib-python-headless'
  echo '+ .venv/bin/python -c "import cv2; cv2.aruco"'
else
  if ! .venv/bin/python -c "import cv2; cv2.aruco" >/dev/null 2>&1; then
    echo "== cv2.aruco is missing; installing opencv-contrib-python-headless into .venv"
    run .venv/bin/python -m pip install opencv-contrib-python-headless
    if ! .venv/bin/python -c "import cv2; cv2.aruco"; then
      echo "install.sh: cv2.aruco still does not import. Check the OpenCV install." >&2
      exit 1
    fi
  else
    echo "== cv2.aruco works"
  fi
fi

echo "== Serial port permission (dialout group)"
USER_NAME="${SUDO_USER:-${USER:-$(id -un)}}"
NEED_RELOGIN=0
USER_GROUPS="$(id -nG "$USER_NAME" 2>/dev/null || true)"
if [[ " $USER_GROUPS " == *" dialout "* ]]; then
  echo "== $USER_NAME is already in dialout"
else
  run sudo usermod -aG dialout "$USER_NAME"
  NEED_RELOGIN=1
fi

echo "== Smoke test: python -m betabots_vision --help"
run .venv/bin/python -m betabots_vision --help

echo
echo "== Install done."
if [ "$NEED_RELOGIN" -eq 1 ]; then
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "== Log out and back in (or reboot) before using /dev/ttyACM0."
  else
    echo "== Log out and back in (or reboot) so the dialout group takes effect."
  fi
fi
cat <<'EOF'

Next steps (details in README.md, "Bring-up on the real arm"):
1. Measure the arm and edit config/arm.yaml.
2. Print markers:  .venv/bin/python -m betabots_vision markers
3. Calibrate:      .venv/bin/python -m betabots_vision calibrate
4. Tune colours:   .venv/bin/python -m betabots_vision hsv <x> <y>
5. Zero the arm, test moves slowly, then run:  .venv/bin/python -m betabots_vision --port /dev/ttyACM0 --stream sort
Activate the venv first when you want plain `python`:  source .venv/bin/activate
EOF
