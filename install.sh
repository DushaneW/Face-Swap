#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip >/dev/null

if command -v nvidia-smi >/dev/null 2>&1; then
  echo "NVIDIA GPU detected: installing with CUDA runtime"
  pip install -e ".[cuda]"
else
  echo "No NVIDIA GPU: installing with the CPU/CoreML runtime"
  pip install -e ".[cpu]"
fi

command -v ffmpeg >/dev/null 2>&1 || echo "WARNING: ffmpeg not found, videos will have no audio"

faceswap models download required
faceswap doctor || true
echo "Done. Start with: source .venv/bin/activate && faceswap serve"
