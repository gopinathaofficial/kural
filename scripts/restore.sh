#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
ARCHIVE="${1:-}"
if [[ -z "$ARCHIVE" ]]; then
  echo "usage: scripts/restore.sh backup/kural-<ts>.tgz" >&2
  exit 1
fi
if [[ ! -f "$ARCHIVE" ]]; then
  echo "missing archive: $ARCHIVE" >&2
  exit 1
fi

docker.exe compose stop api worker renderer gpu-worker public-media web browser || true
docker.exe run --rm \
  -v kural_pgdata:/p \
  -v kural_browser-profile:/b \
  -v kural_kural-data:/d \
  -v "$ROOT:/in" \
  alpine tar xzf "/in/${ARCHIVE}" -C /
SQL="${ARCHIVE%.tgz}.sql"
if [[ -f "$SQL" ]]; then
  docker.exe compose exec -T postgres psql -U kural -d kural < "$SQL" || true
fi
docker.exe compose start
echo "restored $ARCHIVE"
