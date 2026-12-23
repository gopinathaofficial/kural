"""Real terminals. tmux keeps them alive when the page closes."""

from __future__ import annotations

import asyncio
import codecs
import fcntl
import os
import pty
import shlex
import signal
import struct
import termios
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path

TMUX = ["tmux", "-L", "kural"]
CONFIG = "set -g status off\nset -g mouse on\nset -g escape-time 10\nset -g history-limit 20000\n" \
         "set -g default-terminal tmux-256color\nset -ga terminal-overrides ',xterm*:Tc'\n"


async def close_session(name: str) -> None:
    program = await asyncio.create_subprocess_exec(
        *TMUX, "kill-session", "-t", f"={name}", stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL)
    await program.wait()


class Terminal:
    def __init__(self, name: str, command: list[str], folder: Path, config: Path,
                 size: tuple[int, int], show: Callable[[str], None],
                 ended: Callable[[], None]) -> None:
        self.show, self.ended = show, ended
        self.decoder = codecs.getincrementaldecoder("utf-8")("replace")
        config.write_text(CONFIG)
        argv = [*TMUX, "-f", str(config), "new-session", "-A", "-s", name, "-c", str(folder),
                shlex.join(command)]
        env = {**os.environ, "TERM": "xterm-256color", "LANG": "C.UTF-8"}
        self.pid, self.fd = pty.fork()
        if self.pid == 0:  # pragma: no cover - the child becomes tmux
            try:
                os.execvpe(argv[0], argv, env)
            finally:
                os._exit(127)
        self.resize(*size)
        os.set_blocking(self.fd, False)
        self.loop = asyncio.get_running_loop()
        self.loop.add_reader(self.fd, self._read)
        self.open = True

    def _read(self) -> None:
        try:
            data = os.read(self.fd, 65536)
        except BlockingIOError:
            return
        except OSError:
            data = b""
        if data:
            self.show(self.decoder.decode(data))
        else:
            self.close()
            self.ended()

    def type(self, text: str) -> None:
        if self.open:
            data = text.encode()
            while data:  # a big paste can fill the pipe; what doesn't fit waits for the next turn
                try:
                    data = data[os.write(self.fd, data):]
                except BlockingIOError:
                    self.loop.call_later(0.02, self.type, data.decode("utf-8", "ignore"))
                    return
                except OSError:
                    return

    def resize(self, cols: int, rows: int) -> None:
        size = struct.pack("HHHH", max(5, min(rows, 300)), max(20, min(cols, 500)), 0, 0)
        with suppress(OSError):
            fcntl.ioctl(self.fd, termios.TIOCSWINSZ, size)

    def close(self) -> None:
        """Leave the page's view. The session inside tmux carries on."""
        if not self.open:
            return
        self.open = False
        self.loop.remove_reader(self.fd)
        os.close(self.fd)
        with suppress(ProcessLookupError):
            os.kill(self.pid, signal.SIGHUP)
        self.loop.call_later(0.5, self._reap)

    def _reap(self) -> None:
        with suppress(ChildProcessError):
            os.waitpid(self.pid, os.WNOHANG)
