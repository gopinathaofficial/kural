"""Runs inside a box: gives the boxed program its only way out, the runner's checked proxy.

Plain Python on purpose: the box has no Kural packages.
"""

import asyncio
import signal
import sys


async def pipe(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()
    except OSError:
        pass
    finally:
        writer.close()


async def serve(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        out_reader, out_writer = await asyncio.open_unix_connection("/run/kural/proxy.sock")
    except OSError:
        writer.close()
        return
    await asyncio.gather(pipe(reader, out_writer), pipe(out_reader, writer))


async def main() -> int:
    server = await asyncio.start_server(serve, "127.0.0.1", 3128)
    # In a terminal, Ctrl+C is meant for the program, not for its way out.
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    program = await asyncio.create_subprocess_exec(
        *sys.argv[1:], preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL)
    )
    code = await program.wait()
    server.close()
    return code


sys.exit(asyncio.run(main()))
