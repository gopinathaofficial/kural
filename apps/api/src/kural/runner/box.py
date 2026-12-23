"""The box each agent works in: its own folder, the tools, and the public internet. Nothing else.

It can't see the creator's files, Windows drives, Docker, keys, or anything listening on this PC.
"""

from __future__ import annotations

import asyncio
import ipaddress
import logging
import re
import shutil
import socket
from contextlib import suppress
from pathlib import Path

log = logging.getLogger("kural.runner")
HOME = Path.home()
STATE = HOME / ".local/share/kural-runner"
GATE = Path(__file__).with_name("gate.py")
CURSOR_HOSTS = ("cursor.sh", "cursor.com")
# Anything an agent could plant here would run, or be obeyed, in the creator's own sessions.
CLAUDE_FOLDERS = ("skills", "plugins", "agents", "commands", "rules", "hooks", "output-styles",
                  "workflows")
CLAUDE_FILES = ("settings.json", "settings.local.json", "CLAUDE.md")


async def _pipe(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()
    except OSError:
        pass
    finally:
        writer.close()


async def allowed_address(host: str, port: int, hosts: tuple[str, ...]) -> str | None:
    """A public address for this host, or None. Checked after lookup, so names can't lie."""
    if port not in (443, 80):
        return None
    if hosts and not any(host == h or host.endswith(f".{h}") for h in hosts):
        return None
    try:
        found = await asyncio.get_running_loop().getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError:
        return None
    addresses = [str(item[4][0]) for item in found]
    if not addresses or not all(ipaddress.ip_address(a).is_global for a in addresses):
        return None
    return addresses[0]


class Proxy:
    """HTTPS tunnels only, to public addresses only. ``hosts`` narrows it further."""

    def __init__(self, folder: Path, hosts: tuple[str, ...] = ()) -> None:
        self.folder, self.hosts = folder, hosts
        self.server: asyncio.Server | None = None

    async def start(self) -> None:
        self.folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        path = self.folder / "proxy.sock"
        path.unlink(missing_ok=True)
        self.server = await asyncio.start_unix_server(self._serve, str(path))

    async def _serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            line = (await reader.readline()).decode("latin1").split()
            while (await reader.readline()).strip():
                pass
            host, _, port = (line[1] if len(line) > 1 else "").rpartition(":")
            address = None
            if line and line[0] == "CONNECT" and port.isdigit():
                address = await allowed_address(host.lower(), int(port), self.hosts)
            if address is None:
                writer.write(b"HTTP/1.1 403 Forbidden\r\ncontent-length: 0\r\n\r\n")
                await writer.drain()
                writer.close()
                return
            out_reader, out_writer = await asyncio.open_connection(address, int(port))
            writer.write(b"HTTP/1.1 200 OK\r\n\r\n")
            await writer.drain()
            await asyncio.gather(_pipe(reader, out_writer), _pipe(out_reader, writer))
        except (OSError, ValueError):
            with suppress(OSError):
                writer.close()


def _claude(film: Path) -> list[str]:
    home = HOME / ".claude"
    for name in CLAUDE_FOLDERS:
        (home / name).mkdir(exist_ok=True)
    for name in CLAUDE_FILES:
        target = home / name
        if not target.exists():
            target.write_text("{}\n" if name.endswith(".json") else "")
    # Only this film's own conversations, never the creator's.
    slug = re.sub(r"[^A-Za-z0-9]", "-", str(film))
    own = home / "projects" / slug
    own.mkdir(parents=True, exist_ok=True)
    copy = STATE / "claude" / f"{slug}.json"
    copy.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not copy.exists():
        shutil.copy2(HOME / ".claude.json", copy)
    args = ["--bind", str(home), str(home), "--tmpfs", str(home / "projects"),
            "--bind", str(own), str(own), "--bind", str(copy), str(HOME / ".claude.json")]
    for name in ("plans", "paste-cache", "file-history", "backups"):
        if (home / name).is_dir():
            args += ["--tmpfs", str(home / name)]
    if (home / "history.jsonl").exists():
        args += ["--bind", "/dev/null", str(home / "history.jsonl")]
    for name in (*CLAUDE_FOLDERS, *CLAUDE_FILES):
        args += ["--ro-bind", str(home / name), str(home / name)]
    return args


def _cursor(film: Path, piece: str) -> list[str]:
    own = STATE / "cursor" / f"{film.name}-{piece}"
    own.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not (own / "cli-config.json").exists():
        shutil.copy2(HOME / ".cursor/cli-config.json", own / "cli-config.json")
    login = HOME / ".config/cursor"
    return ["--bind", str(own), str(HOME / ".cursor"), "--bind", str(login), str(login),
            "--ro-bind", str(HOME / ".claude/skills"), str(HOME / ".claude/skills")]


def boxed(command: list[str], *, who: str, film: Path, folder: Path, sockets: Path,
          tools: list[Path], env: dict[str, str] | None = None) -> list[str]:
    """``command`` wrapped so that it can only change ``folder``."""
    args = ["bwrap", "--die-with-parent", "--unshare-net", "--unshare-pid", "--unshare-ipc",
            "--ro-bind", "/", "/", "--dev", "/dev", "--dev-bind-try", "/dev/dxg", "/dev/dxg",
            "--proc", "/proc", "--tmpfs", "/tmp", "--tmpfs", "/run", "--tmpfs", "/mnt",
            "--ro-bind", str(sockets), "/run/kural", "--ro-bind", str(GATE), "/run/gate.py",
            "--tmpfs", str(HOME), "--ro-bind", str(HOME / ".local/bin"), str(HOME / ".local/bin")]
    for path in (HOME / ".cache", HOME / ".local/share/uv", HOME / ".local/share/claude",
                 HOME / ".local/share/cursor-agent", *tools):
        args += ["--ro-bind-try", str(path), str(path)]
    args += _claude(film) if who == "claude" else _cursor(film, folder.name)
    args += ["--bind", str(folder), str(folder), "--clearenv"]
    proxy = "http://127.0.0.1:3128"
    values = {
        "HOME": str(HOME), "USER": HOME.name, "LANG": "C.UTF-8", "TERM": "xterm-256color",
        "COLORTERM": "truecolor", "PATH": f"{HOME}/.local/bin:/usr/local/bin:/usr/bin:/bin",
        "PYTHONDONTWRITEBYTECODE": "1", "NO_PROXY": "localhost,127.0.0.1",
        "no_proxy": "localhost,127.0.0.1", "DISABLE_AUTOUPDATER": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        **{name: proxy for name in ("HTTPS_PROXY", "HTTP_PROXY", "https_proxy", "http_proxy")},
        **(env or {}),
    }
    for name, value in values.items():
        args += ["--setenv", name, value]
    return [*args, "--chdir", str(folder), "/usr/bin/python3", "/run/gate.py", *command]
