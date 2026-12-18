#!/usr/bin/env bash
# Layout QA without eyes: renders checkpoint stills of the real composition and prints
# pixel-level content bounding boxes per vertical band (header, title, stage, waveform, caption).
# Usage: bash scripts/qa-layout.sh [frame ...]
cd "$(dirname "$0")/.." || exit 1
node scripts/stills.mjs "$@" || exit 1
bash scripts/inspect.sh out/stills/f-*.png
