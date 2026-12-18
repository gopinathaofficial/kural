#!/usr/bin/env bash
# Verifies the rendered MP4: container/stream info, loudness, and spot-check frames.
cd "$(dirname "$0")/.." || exit 1
echo "== ffprobe"
ffprobe -v error -show_entries format=duration,size,bit_rate:stream=index,codec_name,codec_type,width,height,r_frame_rate,pix_fmt,channels,sample_rate -of default=nw=1 out/reel.mp4
echo "== audio levels"
ffmpeg -hide_banner -i out/reel.mp4 -af volumedetect -f null - 2>&1 | grep -E "mean_volume|max_volume"
echo "== spot-check frames (every ~5s)"
mkdir -p out/verify
for t in 0.2 3.0 5.5 9.0 12.5 17.0 21.0 25.0 28.0 32.0 35.0 36.9 38.5 41.5 43.9 46.6 48.5 50.0; do
  f="out/verify/t-${t}.png"
  ffmpeg -v error -y -ss "$t" -i out/reel.mp4 -frames:v 1 "$f"
  raw="${f%.png}.raw"
  ffmpeg -v error -y -i "$f" -f rawvideo -pix_fmt rgb24 "$raw"
  echo "----- t=${t}s"
  node scripts/inspect-frame.mjs "$raw" | grep -E "^(header|title-area|stage|waveform|caption|bottom-safe)"
  rm -f "$raw" "$f"
done
