#!/usr/bin/env bash
# Usage: bash scripts/inspect.sh out/qa-100.png [more pngs...]
# Converts each PNG to raw RGB24 via ffmpeg and prints the pixel-level layout report.
cd "$(dirname "$0")/.." || exit 1
for f in "$@"; do
  raw="${f%.png}.raw"
  ffmpeg -v error -y -i "$f" -f rawvideo -pix_fmt rgb24 "$raw"
  echo "===== $f ====="
  node scripts/inspect-frame.mjs "$raw"
  rm -f "$raw"
done
