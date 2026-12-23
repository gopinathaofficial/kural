#!/bin/sh
# The runner lets Claude Code and Cursor work for Kural. It runs here in Ubuntu, not in Docker,
# because this is where both are signed in. Usage: scripts/runner.sh start|stop|restart|status|logs
set -eu
root=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
name=kural-runner
unit=$HOME/.config/systemd/user/$name.service
case "${1:-status}" in
start|restart)
  command -v bwrap >/dev/null || { echo "bubblewrap is missing: sudo apt install bubblewrap"; exit 1; }
  if ! grep -q '^KURAL_RUNNER_TOKEN=.\{24,\}' "$root/.env"; then
    sed -i '/^KURAL_RUNNER_TOKEN=/d' "$root/.env"
    printf '\nKURAL_RUNNER_TOKEN=%s\n' "$(python3 -c 'import secrets; print(secrets.token_urlsafe(40))')" >> "$root/.env"
    echo "Made a new key. Restart Kural once so it knows it: docker.exe compose -p kural up -d"
  fi
  [ -x "$root/apps/api/.venv/bin/python" ] || (cd "$root/apps/api" && uv sync --frozen)
  mkdir -p "$(dirname "$unit")"
  cat > "$unit" <<U
[Unit]
Description=Kural runner (Claude Code and Cursor)
[Service]
WorkingDirectory=$root
Environment=PATH=$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin
ExecStart=$root/apps/api/.venv/bin/python -m kural.runner
Restart=on-failure
RestartSec=5
# Open terminals live in tmux and outlast a restart.
KillMode=process
[Install]
WantedBy=default.target
U
  systemctl --user daemon-reload
  systemctl --user enable "$name" >/dev/null 2>&1
  systemctl --user restart "$name"
  sleep 1; systemctl --user is-active "$name" ;;
stop) systemctl --user disable --now "$name" ;;
status) systemctl --user status "$name" --no-pager | head -12 ;;
logs) journalctl --user -u "$name" -n "${2:-60}" --no-pager ;;
*) echo "Usage: $0 start|stop|restart|status|logs"; exit 2 ;;
esac
