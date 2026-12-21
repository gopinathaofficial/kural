#!/usr/bin/env bash
# Benchmarks the cinema fixture (Three.js terrain) per GL backend: bash scripts/bench-gl.sh swangle angle-egl
set -euo pipefail
cd "$(dirname "$0")/.."
cp src/timeline.generated.json /tmp/timeline.generated.bak
trap 'cp /tmp/timeline.generated.bak src/timeline.generated.json' EXIT
REEL=cinema node tools/tts.mjs >/dev/null
REEL=cinema node tools/build-timeline.mjs >/dev/null
REEL=cinema node tools/music.mjs >/dev/null
for gl in "${@:-swangle}"; do
  s=$(date +%s.%N)
  ./node_modules/.bin/remotion render src/index.ts Reel "out/bench-$gl.mp4" --gl="$gl" --frames=0-89 --log=error >/dev/null 2>&1 && ok=ok || ok=FAILED
  e=$(date +%s.%N)
  printf '%-10s %-7s %.1fs for 90 frames\n' "$gl" "$ok" "$(echo "$e - $s" | bc)"
done
