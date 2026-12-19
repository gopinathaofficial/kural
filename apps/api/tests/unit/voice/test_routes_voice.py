from __future__ import annotations

from collections.abc import Iterator
from typing import Any
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from kural.main import create_app


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as test_client:
        yield test_client


def test_create_profile_without_consent_returns_400(client: TestClient) -> None:
    response = client.post("/api/voice/profiles", json={"name": "Mine", "engine": "chatterbox"})
    assert response.status_code == 400


def test_sample_upload_stores_qa(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    stored: dict[str, Any] = {}

    class FakeProfile:
        id = "prof1"
        name = "Mine"
        engine = "chatterbox"
        base_voice = None
        default_emotion = "neutral"
        emotion_params: dict[str, object]
        lexicon: list[object]
        consent: dict[str, str]
        is_default = False

        def __init__(self) -> None:
            self.emotion_params = {}
            self.lexicon = []
            self.consent = {"name": "Gopinath"}

    class FakeSession:
        def get(self, _model: object, key: str) -> FakeProfile | None:
            return FakeProfile() if key == "prof1" else None

        def add(self, obj: Any) -> None:
            stored["sample"] = obj

        def flush(self) -> None:
            return None

        def scalars(self, _stmt: object) -> Any:
            result = MagicMock()
            result.all.return_value = []
            result.first.return_value = None
            return result

        def execute(self, _stmt: object) -> Any:
            result = MagicMock()
            result.all.return_value = []
            return result

    class Scope:
        def __enter__(self) -> FakeSession:
            return FakeSession()

        def __exit__(self, *_args: object) -> None:
            return None

    monkeypatch.setattr("kural.api.routes_voice.session_scope", lambda: Scope())
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("KURAL_FAKE_GPU", "1")
    from kural.config import get_settings

    get_settings.cache_clear()

    import math
    import wave

    import numpy as np

    wav = tmp_path / "clip.wav"
    rate = 24000
    t = np.arange(int(rate * 8.0)) / rate
    samples = (0.2 * np.sin(2 * math.pi * 180 * t) * 32767).astype(np.int16)
    with wave.open(str(wav), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(samples.tobytes())

    with wav.open("rb") as handle:
        response = client.post(
            "/api/voice/profiles/prof1/samples",
            data={"emotion": "neutral", "prompt_text": "hello"},
            files={"file": ("clip.wav", handle, "audio/wav")},
        )
    get_settings.cache_clear()
    assert response.status_code == 200, response.text
    body = response.json()
    assert "qa" in body
    assert body["qa"] is not None
    assert stored.get("sample") is not None
    assert stored["sample"].qa is not None
