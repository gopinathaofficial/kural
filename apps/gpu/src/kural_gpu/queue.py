"""Priority queue with a single GPU worker so CUDA jobs never overlap."""

from __future__ import annotations

import asyncio
import contextlib
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

JobFn = Callable[[], Awaitable[dict[str, Any]]]


@dataclass(order=True)
class _Queued:
    priority: int
    seq: int
    job_id: str = field(compare=False)
    kind: str = field(compare=False)
    fn: JobFn = field(compare=False)


class JobQueue:
    def __init__(self) -> None:
        self._queue: asyncio.PriorityQueue[_Queued] = asyncio.PriorityQueue()
        self._jobs: dict[str, dict[str, Any]] = {}
        self._seq = 0
        self._worker: asyncio.Task[None] | None = None
        self._lock = asyncio.Lock()

    def start(self) -> None:
        if self._worker is None or self._worker.done():
            self._worker = asyncio.create_task(self._run(), name="gpu-queue")

    async def stop(self) -> None:
        if self._worker is not None:
            self._worker.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._worker
            self._worker = None

    def snapshot(self) -> list[dict[str, Any]]:
        pending = [
            {"id": job["id"], "kind": job["kind"], "priority": job["priority"]}
            for job in self._jobs.values()
            if job["status"] in {"queued", "running"}
        ]
        pending.sort(key=lambda item: (int(item["priority"]), str(item["id"])))
        return pending

    def get(self, job_id: str) -> dict[str, Any] | None:
        job = self._jobs.get(job_id)
        return dict(job) if job is not None else None

    async def submit(self, kind: str, priority: int, fn: JobFn) -> dict[str, Any]:
        self.start()
        job_id = uuid.uuid4().hex[:12]
        self._seq += 1
        record = {
            "id": job_id,
            "kind": kind,
            "priority": int(priority),
            "status": "queued",
            "progress": 0.0,
            "result": None,
            "error": None,
        }
        self._jobs[job_id] = record
        loop = asyncio.get_running_loop()
        done: asyncio.Future[dict[str, Any]] = loop.create_future()
        record["_future"] = done
        await self._queue.put(_Queued(int(priority), self._seq, job_id, kind, fn))
        return await done

    async def _run(self) -> None:
        while True:
            item = await self._queue.get()
            record = self._jobs[item.job_id]
            future: asyncio.Future[dict[str, Any]] = record["_future"]
            record["status"] = "running"
            record["progress"] = 0.1
            try:
                async with self._lock:
                    result = await item.fn()
                record["status"] = "done"
                record["progress"] = 1.0
                record["result"] = result
                if not future.done():
                    future.set_result(result)
            except Exception as exc:
                record["status"] = "error"
                record["error"] = str(exc)
                if not future.done():
                    future.set_exception(exc)
            finally:
                record.pop("_future", None)
                self._queue.task_done()
