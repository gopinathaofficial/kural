#!/bin/sh
# Throwaway Postgres and Redis for tests, in memory and reachable only from this PC.
# Usage: scripts/test-db.sh up | down
set -e
D=${KURAL_DOCKER:-$(command -v docker.exe || command -v docker)}
case "$1" in
up)
  "$D" start kural-test-pg kural-test-redis >/dev/null 2>&1 || {
    "$D" run -d --rm --name kural-test-pg --tmpfs /var/lib/postgresql/data -p 127.0.0.1:55432:5432 \
      -e POSTGRES_USER=kural -e POSTGRES_PASSWORD=kural -e POSTGRES_DB=kural_test pgvector/pgvector:pg16 >/dev/null
    "$D" run -d --rm --name kural-test-redis -p 127.0.0.1:56379:6379 redis:7 >/dev/null
  }
  for _ in $(seq 40); do
    "$D" exec kural-test-pg pg_isready -h localhost -U kural -d kural_test >/dev/null 2>&1 && break; sleep 0.5
  done
  echo 'export KURAL_TEST_DATABASE_URL=postgresql+psycopg://kural:kural@127.0.0.1:55432/kural_test'
  echo 'export KURAL_TEST_REDIS_URL=redis://127.0.0.1:56379/0' ;;
down) "$D" stop kural-test-pg kural-test-redis ;;
*) sed -n 2,3p "$0"; exit 2 ;;
esac
