#!/bin/bash
# One-time setup. macOS only (Apple Vision does the text and face detection).
# Makes .venv with the Python packages and builds bin/visionbatch from src/visionbatch.swift.
#   bash install.sh            core install
#   bash install.sh --asr      also install mlx-whisper for speech (Apple Silicon only, model ~1.6 GB on first use)
set -e
D="$(cd "$(dirname "$0")" && pwd)"
cd "$D"
[ "$(uname)" = "Darwin" ] || { echo "UNSUPPORTED hook-check needs macOS (Apple Vision)."; exit 2; }
command -v ffmpeg >/dev/null || { echo "MISSING ffmpeg: brew install ffmpeg"; exit 2; }
command -v swiftc >/dev/null || { echo "MISSING swiftc: xcode-select --install"; exit 2; }
PYBIN="${PYTHON:-python3}"
"$PYBIN" -c 'import sys; assert sys.version_info >= (3, 10), sys.version' || { echo "NEED Python 3.10 or newer (set PYTHON=/path/to/python3)"; exit 2; }
[ -x .venv/bin/python ] || "$PYBIN" -m venv .venv
.venv/bin/python -m pip install -q --upgrade pip
.venv/bin/python -m pip install -q -r requirements.txt
if [ "$1" = "--asr" ]; then
  [ "$(uname -m)" = "arm64" ] || { echo "SKIP_ASR mlx-whisper needs Apple Silicon"; exit 0; }
  .venv/bin/python -m pip install -q "mlx-whisper>=0.4"
fi
mkdir -p bin
swiftc -O -o bin/visionbatch src/visionbatch.swift
[ -f accounts.json ] || cp accounts.example.json accounts.json
[ -f calibration.csv ] || .venv/bin/python -c "import sys; sys.path.insert(0,'src'); import calib, csv; w=csv.writer(open('calibration.csv','w',newline='')); w.writerow(calib.COLS)"
echo "INSTALLED $(.venv/bin/python -c 'import cv2,numpy,PIL; print("opencv", cv2.__version__, "numpy", numpy.__version__, "Pillow", PIL.__version__)')"
