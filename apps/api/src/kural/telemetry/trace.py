"""One trace ID from a click through the API, jobs, models, tools and rendering.

Spans use OpenTelemetry IDs and W3C ``traceparent``, and are stored in Postgres so agents and the
app can query them. Until ``configure_tracing`` runs, every helper here is a harmless no-op.
"""

from __future__ import annotations

import functools
import hashlib
import inspect
import json
import logging
import threading
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from opentelemetry import trace
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    SpanExporter,
    SpanExportResult,
)
from opentelemetry.trace import Span, Status, StatusCode
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

from kural.config import get_settings
from kural.telemetry.redact import redact, redact_text

log = logging.getLogger("kural.trace")
INLINE = 4000  # longer text goes to a file beside the media, with a short preview in the row
_actor: ContextVar[str] = ContextVar("kural_actor", default="system")
_run: ContextVar[str | None] = ContextVar("kural_run", default=None)
_propagator = TraceContextTextMapPropagator()
_lock = threading.Lock()
_provider: TracerProvider | None = None


def actor() -> str:
    return _actor.get()


def set_actor(name: str) -> None:
    _actor.set(name)


def set_run(run_id: str | None) -> None:
    _run.set(run_id)


def store_text(text: str) -> dict[str, Any]:
    """Keep long text as a file. The name is its hash, so repeats cost nothing."""
    digest = hashlib.sha256(text.encode()).hexdigest()
    day = datetime.now(UTC).strftime("%Y-%m-%d")
    relative = f"traces/{day}/{digest[:32]}.txt"
    target = Path(get_settings().data_dir) / relative
    out: dict[str, Any] = {"preview": text[:INLINE], "chars": len(text)}
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            target.write_text(text, encoding="utf-8")
        out["file"] = relative
    except OSError:
        log.warning("Trace text could not be written; kept the preview only")
    return out


def _attribute(value: Any) -> str | int | float | bool:
    clean = redact(value)
    if isinstance(clean, bool | int | float):
        return clean
    text = clean if isinstance(clean, str) else json.dumps(clean, default=str, ensure_ascii=False)
    if len(text) <= INLINE:
        return text
    return json.dumps({"$text": store_text(text)}, ensure_ascii=False)


def annotate(current: Span | None = None, **attrs: Any) -> None:
    current = current or trace.get_current_span()
    if not current.is_recording():
        return
    for key, value in attrs.items():
        if value is not None:
            current.set_attribute(key, _attribute(value))


@contextmanager
def span(
    kind: str, name: str, *, parent: str | None = None, run_id: str | None = None, **attrs: Any
) -> Iterator[Span]:
    """Record one step. ``kind`` is http, job, llm, tool, agent, render or publish."""
    context = _propagator.extract({"traceparent": parent}) if parent else None
    tracer = trace.get_tracer("kural") if _provider is None else _provider.get_tracer("kural")
    token = _run.set(run_id) if run_id else None
    try:
        with tracer.start_as_current_span(
            name, context=context, record_exception=False, set_status_on_exception=False
        ) as current:
            annotate(current, kind=kind, actor=actor(), run_id=_run.get(), **attrs)
            try:
                yield current
            except BaseException as exc:
                current.set_status(Status(StatusCode.ERROR, redact_text(str(exc))[:1000]))
                annotate(current, error_type=type(exc).__name__)
                raise
    finally:
        if token is not None:
            _run.reset(token)


def traceparent() -> str | None:
    carrier: dict[str, str] = {}
    _propagator.inject(carrier)
    return carrier.get("traceparent")


def trace_id() -> str | None:
    context = trace.get_current_span().get_span_context()
    return format(context.trace_id, "032x") if context.is_valid else None


def traced[F: Callable[..., Any]](
    kind: str, name: str, show: Callable[[Any], Any] | None = None
) -> Callable[[F], F]:
    """Wrap a tool so its inputs and result are recorded. ``show`` shortens the result."""

    def wrap(fn: F) -> F:
        signature = inspect.signature(fn)

        def inputs(args: tuple[Any, ...], kwargs: dict[str, Any]) -> dict[str, Any]:
            bound = signature.bind_partial(*args, **kwargs).arguments
            simple = (str, int, float, bool, dict, list)
            return {k: v for k, v in bound.items() if isinstance(v, simple)}

        if inspect.iscoroutinefunction(fn):

            @functools.wraps(fn)
            async def run_async(*args: Any, **kwargs: Any) -> Any:
                with span(kind, name, input=inputs(args, kwargs)) as current:
                    result = await fn(*args, **kwargs)
                    annotate(current, output=show(result) if show else None)
                    return result

            return cast(F, run_async)

        @functools.wraps(fn)
        def run(*args: Any, **kwargs: Any) -> Any:
            with span(kind, name, input=inputs(args, kwargs)) as current:
                result = fn(*args, **kwargs)
                annotate(current, output=show(result) if show else None)
                return result

        return cast(F, run)

    return wrap


def row_from(item: ReadableSpan, service: str) -> dict[str, Any]:
    attrs = dict(item.attributes or {})
    context = item.get_span_context()
    assert context is not None
    start, end = item.start_time or 0, item.end_time or item.start_time or 0
    return {
        "span_id": format(context.span_id, "016x"),
        "trace_id": format(context.trace_id, "032x"),
        "parent_id": format(item.parent.span_id, "016x") if item.parent else None,
        "service": service,
        "kind": str(attrs.pop("kind", "other")),
        "name": item.name[:200],
        "actor": str(attrs.pop("actor", "system"))[:64],
        "run_id": str(value)[:64] if (value := attrs.pop("run_id", None)) else None,
        "status": "error" if item.status.status_code is StatusCode.ERROR else "ok",
        "error": item.status.description,
        "started_at": datetime.fromtimestamp(start / 1e9, UTC),
        "ms": int((end - start) / 1e6),
        "attrs": attrs,
    }


class PostgresExporter(SpanExporter):
    def __init__(self, service: str) -> None:
        self.service = service

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        from sqlalchemy.dialects.postgresql import insert

        from kural.db.models import TraceSpan
        from kural.db.session import get_engine

        try:
            with get_engine().begin() as conn:
                conn.execute(
                    insert(TraceSpan).on_conflict_do_nothing(),
                    [row_from(item, self.service) for item in spans],
                )
            return SpanExportResult.SUCCESS
        except Exception as exc:
            log.warning("%d trace steps were not saved: %s", len(spans), type(exc).__name__)
            return SpanExportResult.FAILURE


def configure_tracing(service: str) -> None:
    global _provider
    with _lock:
        if _provider is None and get_settings().tracing:
            _provider = TracerProvider()
            _provider.add_span_processor(
                BatchSpanProcessor(PostgresExporter(service), schedule_delay_millis=1000)
            )


def flush() -> None:
    if _provider is not None:
        _provider.force_flush(5000)
