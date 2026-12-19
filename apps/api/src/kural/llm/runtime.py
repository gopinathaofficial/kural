"""Choose FakeLLM or DeepSeek for a pipeline run."""

from __future__ import annotations

from typing import Any

from kural.config import Settings, get_settings
from kural.llm.client import get_llm
from kural.llm.defaults import default_fake_llm


class MissingDeepSeekKey(RuntimeError):
    """Raised when a live model is required and DEEPSEEK_API_KEY is empty."""


def llm_pair(settings: Settings | None = None) -> tuple[Any, Any]:
    cfg = settings or get_settings()
    if cfg.fake_llm:
        fake = default_fake_llm()
        return fake, fake
    key = cfg.deepseek_api_key.get_secret_value().strip()
    if not key:
        raise MissingDeepSeekKey(
            "DEEPSEEK_API_KEY is empty. Set the key, or set KURAL_FAKE_LLM=1 to run with FakeLLM."
        )
    return get_llm("chat"), get_llm("reasoner")
