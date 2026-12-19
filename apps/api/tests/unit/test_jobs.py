from unittest.mock import MagicMock

import pytest

from kural.db.models import Job
from kural.jobs import service


def test_create_update_and_publish_job_event(monkeypatch: pytest.MonkeyPatch) -> None:
    published: list[str] = []

    class FakeRedis:
        def publish(self, channel: str, payload: str) -> int:
            published.append(f"{channel}:{payload}")
            return 1

    monkeypatch.setattr(service, "redis_client", lambda: FakeRedis())

    session = MagicMock()
    stored: dict[str, Job] = {}

    def add(job: Job) -> None:
        stored[job.id] = job

    def get(_model: object, job_id: str) -> Job | None:
        return stored.get(job_id)

    session.add.side_effect = add
    session.get.side_effect = get
    session.flush.side_effect = lambda: None

    job = service.create_job(session, "gpu.tts", {"text": "hello"})
    assert job.kind == "gpu.tts"
    assert job.status == "queued"
    updated = service.update_job(session, job.id, status="running", progress=0.4)
    assert updated.status == "running"
    assert updated.progress == 0.4
    event = service.publish_job_event(updated)
    assert event["id"] == job.id
    assert any(item.startswith("jobs:") for item in published)
