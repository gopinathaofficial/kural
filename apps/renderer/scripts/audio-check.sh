#!/usr/bin/env bash
# Prints stream info + mean/max volume for the generated audio assets.
cd "$(dirname "$0")/.." || exit 1
for f in public/audio/*/*.wav; do
  [ -e "$f" ] || continue
  echo "== $f"
  ffmpeg -hide_banner -i "$f" -af volumedetect -f null - 2>&1 | grep -E "mean_volume|max_volume|Stream #"
done
