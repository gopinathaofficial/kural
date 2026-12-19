#!/bin/sh
set -eu
CHROME=$(find /ms-playwright -type f \( -name chrome -o -name chromium \) | head -n 1)
if [ -z "$CHROME" ]; then
  echo "Playwright Chromium binary not found" >&2
  exit 1
fi
exec "$CHROME" \
  --remote-debugging-port=9222 \
  --user-data-dir=/profile \
  --no-first-run \
  --start-maximized \
  --no-sandbox \
  --disable-dev-shm-usage \
  about:blank
