#!/usr/bin/env bash
# Verifies the rendered MP4: container/stream info + loudness.
cd "$(dirname "$0")/.." || exit 1
echo "== ffprobe"
ffprobe -v error -show_entries format=duration,size,bit_rate:stream=index,codec_name,codec_type,width,height,r_frame_rate,pix_fmt,channels,sample_rate -of default=nw=1 out/reel.mp4
echo "== audio levels"
ffmpeg -hide_banner -i out/reel.mp4 -af volumedetect -f null - 2>&1 | grep -E "mean_volume|max_volume"
