#!/bin/sh
set -eu
mkdir -p /data/tunnel
cloudflared tunnel --no-autoupdate --url http://public-media:8090 2>&1 | while IFS= read -r line; do
  printf '%s\n' "$line"
  url=$(printf '%s\n' "$line" | grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' | head -n 1 || true)
  if [ -n "$url" ]; then
    printf '%s\n' "$url" > /data/tunnel/url
  fi
done
