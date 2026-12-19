#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
mkdir -p backup
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DUMP="backup/kural-${STAMP}.sql"

docker.exe compose exec -T postgres pg_dump -U kural kural > "$DUMP"
docker.exe run --rm \
  -v kural_pgdata:/p \
  -v kural_browser-profile:/b \
  -v kural_kural-data:/d \
  -v "$ROOT/backup:/out" \
  alpine tar czf "/out/kural-${STAMP}.tgz" \
  --exclude=/d/backups --exclude=/d/cache \
  /d /p /b
echo "backup/kural-${STAMP}.tgz"
