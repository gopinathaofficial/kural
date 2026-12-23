"""DeepSeek gateway: role-based chat models and Pydantic JSON parsing."""

from __future__ import annotations

import json
import re
import time
from collections.abc import Sequence
from contextvars import ContextVar
from typing import Any, Literal, TypeVar

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_deepseek import ChatDeepSeek
from pydantic import BaseModel, ValidationError
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from kural.config import get_settings
from kural.llm.budget import BudgetExceeded, current_budget
from kural.telemetry import annotate, span

Role = Literal["reasoner", "chat"]
T = TypeVar("T", bound=BaseModel)

_TIMEOUT_S = 120.0
_node: ContextVar[str] = ContextVar("kural_llm_node", default="default")

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


class StructuredOutputError(ValueError):
    """Raised when the model still fails validation after one retry."""


def current_node() -> str:
    return _node.get()


def get_llm(role: Role) -> ChatDeepSeek:
    """Return a DeepSeek chat model for ``reasoner`` or ``chat``.

    Retries are handled by tenacity in this module, so the client itself is
    created with ``max_retries=0``. Timeout is 120 seconds.
    """
    settings = get_settings()
    model = settings.model_reasoner if role == "reasoner" else settings.model_chat
    key = settings.deepseek_api_key.get_secret_value().strip()
    kwargs: dict[str, Any] = {
        "model": model,
        "base_url": settings.deepseek_base_url,
        "timeout": _TIMEOUT_S,
        "max_retries": 0,
    }
    if key:
        kwargs["api_key"] = key
    if role == "chat":
        kwargs["temperature"] = 0.2
    return ChatDeepSeek(**kwargs)


def structured[T: BaseModel](
    llm: Any,
    model: type[T],
    messages: Sequence[Any],
    *,
    node: str | None = None,
) -> T:
    """Call ``llm`` in JSON mode, parse into ``model``, retry once on parse errors.

    The retry appends the validation error so the model can correct itself.
    """
    token = _node.set(node) if node is not None else None
    try:
        return _structured(llm, model, messages)
    finally:
        if token is not None:
            _node.reset(token)


def _structured[T: BaseModel](llm: Any, model: type[T], messages: Sequence[Any]) -> T:
    bound = _bind_json(llm)
    prompt = _with_schema(model, _as_messages(messages))
    raw = _invoke(bound, prompt)
    try:
        return _parse(model, raw)
    except (json.JSONDecodeError, ValidationError, ValueError) as exc:
        retry_messages = [
            *prompt,
            AIMessage(content=_message_text(raw)),
            HumanMessage(
                content=(
                    "The previous JSON failed validation:\n"
                    f"{exc}\n"
                    "Return only corrected JSON that matches the schema."
                )
            ),
        ]
        raw_retry = _invoke(bound, retry_messages)
        try:
            return _parse(model, raw_retry)
        except (json.JSONDecodeError, ValidationError, ValueError) as retry_exc:
            raise StructuredOutputError(str(retry_exc)) from retry_exc


def _bind_json(llm: Any) -> Any:
    """Enable JSON mode when the model supports ``response_format``.

    ``deepseek-reasoner`` is asked for JSON in the prompt only; it has
    historically rejected ``response_format``.
    """
    name = str(getattr(llm, "model_name", "") or "")
    if "reasoner" in name:
        return llm
    bind = getattr(llm, "bind", None)
    if bind is None:
        return llm
    try:
        return bind(response_format={"type": "json_object"})
    except Exception:
        return llm


def _with_schema(model: type[BaseModel], messages: list[BaseMessage]) -> list[BaseMessage]:
    schema = json.dumps(model.model_json_schema(), separators=(",", ":"))
    instruction = SystemMessage(
        content=(
            "Return only a JSON object that validates against this schema. "
            "Do not wrap it in markdown.\n"
            f"{schema}"
        )
    )
    return [instruction, *messages]


def _as_messages(messages: Sequence[Any]) -> list[BaseMessage]:
    out: list[BaseMessage] = []
    for item in messages:
        if isinstance(item, BaseMessage):
            out.append(item)
            continue
        if isinstance(item, tuple) and len(item) == 2:
            role, content = item
            text = str(content)
            if role == "system":
                out.append(SystemMessage(content=text))
            elif role in {"human", "user"}:
                out.append(HumanMessage(content=text))
            elif role in {"ai", "assistant"}:
                out.append(AIMessage(content=text))
            else:
                raise TypeError(f"unsupported message role: {role!r}")
            continue
        raise TypeError(f"unsupported message: {type(item)!r}")
    return out


def _retryable(exc: BaseException) -> bool:
    status = getattr(exc, "status_code", None)
    if status is None:
        response = getattr(exc, "response", None)
        status = getattr(response, "status_code", None)
    return isinstance(status, int) and (status == 429 or 500 <= status <= 599)


@retry(
    retry=retry_if_exception(_retryable),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=0.5, min=0.5, max=8),
    reraise=True,
)
def _invoke_once(llm: Any, messages: list[BaseMessage]) -> Any:
    return llm.invoke(messages)


def _invoke(llm: Any, messages: list[BaseMessage]) -> Any:
    budget = current_budget()
    if budget is not None:
        budget.before_llm()
    started = time.perf_counter()
    asked = [{"role": item.type, "text": item.content} for item in messages]
    run_id = budget.run_id if budget is not None else None
    with span("llm", current_node(), run_id=run_id, prompt=asked) as current:
        result = _invoke_once(llm, messages)
        used = _usage(result)
        annotate(current, model=_model_name(llm, result), reply=_message_text(result),
                 prompt_tokens=used[0], completion_tokens=used[1])
    latency_ms = int((time.perf_counter() - started) * 1000)
    if budget is not None:
        prompt_tokens, completion_tokens = _usage(result)
        model_name = _model_name(llm, result)
        budget.record_llm(
            node=current_node(),
            model=model_name,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=latency_ms,
        )
    return result


def _parse[T: BaseModel](model: type[T], raw: Any) -> T:
    payload = _extract_json(_message_text(raw))
    return model.model_validate(payload)


def _message_text(raw: Any) -> str:
    content = getattr(raw, "content", raw)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
        return "".join(parts)
    return str(content)


def _extract_json(text: str) -> Any:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = _FENCE.sub("", cleaned).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start_obj = cleaned.find("{")
        start_arr = cleaned.find("[")
        starts = [i for i in (start_obj, start_arr) if i >= 0]
        if not starts:
            raise
        start = min(starts)
        end = max(cleaned.rfind("}"), cleaned.rfind("]"))
        if end <= start:
            raise
        return json.loads(cleaned[start : end + 1])


def _usage(raw: Any) -> tuple[int, int]:
    usage = getattr(raw, "usage_metadata", None) or {}
    if usage:
        return int(usage.get("input_tokens") or 0), int(usage.get("output_tokens") or 0)
    meta = getattr(raw, "response_metadata", None) or {}
    token_usage = meta.get("token_usage") or meta.get("usage") or {}
    prompt = token_usage.get("prompt_tokens") or token_usage.get("input_tokens") or 0
    completion = token_usage.get("completion_tokens") or token_usage.get("output_tokens") or 0
    return int(prompt), int(completion)


def _model_name(llm: Any, raw: Any) -> str:
    meta = getattr(raw, "response_metadata", None) or {}
    for key in ("model_name", "model"):
        value = meta.get(key)
        if value:
            return str(value)
    name = getattr(llm, "model_name", None)
    if name:
        return str(name)
    return "unknown"


# Re-export so callers can catch budget failures next to structured().
__all__ = [
    "BudgetExceeded",
    "Role",
    "StructuredOutputError",
    "current_node",
    "get_llm",
    "structured",
]
