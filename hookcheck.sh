#!/bin/bash
# hook-check: audit the first 6 seconds of a vertical video before you post it. Runs on this Mac; the video never leaves it.
#   bash hookcheck.sh scan <video or public link> [--platforms tiktok,reels,shorts] [--asr auto|off]
#   bash hookcheck.sh render <output dir>
#   bash hookcheck.sh script <script.txt>
#   bash hookcheck.sh calib report
# Install first: bash install.sh
D="$(cd "$(dirname "$0")" && pwd)"
PY="${HOOKCHECK_PY:-$D/.venv/bin/python}"
if [ ! -x "$PY" ]; then echo "NOT_INSTALLED run: bash $D/install.sh"; exit 2; fi
if [ ! -x "$D/bin/visionbatch" ]; then echo "NOT_BUILT run: bash $D/install.sh"; exit 2; fi
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-4}"
exec nice -n 10 "$PY" "$D/src/hookcheck.py" "$@"
