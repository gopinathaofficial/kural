"""Per-run budget counter shared by LLM calls and later by search/fetch tools.

The in-memory counter is the contract. A database write to ``llm_calls`` is
best-effort: unit tests and offline CLIs run with no session and no Postgres.
"""

from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Literal

from sqlalchemy.orm import Session

from kural.config import Settings, get_settings

BudgetKind = Literal["llm_calls", "tokens", "searches", "fetches"]

# DeepSeek list prices (USD per token), cache-miss input. Used only for estimates.
_CHAT_IN = 0.27 / 1_000_000
_CHAT_OUT = 1.10 / 1_000_000
_REASONER_IN = 0.55 / 1_000_000
_REASONER_OUT = 2.19 / 1_000_000


class BudgetExceeded(RuntimeError):
    """Raised when the next charge would pass a per-run limit."""

    def __init__(self, kind: BudgetKind) -> None:
        self.kind = kind
        super().__init__(f"budget exceeded: {kind}")


@dataclass
class Usage:
    llm_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    searches: int = 0
    fetches: int = 0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


@dataclass
class CallRecord:
    node: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    cost_usd: float
    latency_ms: int


def estimate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    """Estimate USD cost from token counts and the model name."""
    if "reasoner" in model:
        return prompt_tokens * _REASONER_IN + completion_tokens * _REASONER_OUT
    return prompt_tokens * _CHAT_IN + completion_tokens * _CHAT_OUT


@dataclass
class RunBudget:
    """Thread-safe per-run limits. ``session`` is optional."""

    max_llm_calls: int
    max_tokens: int
    max_searches: int
    max_fetches: int
    run_id: str | None = None
    session: Session | None = None
    used: Usage = field(default_factory=Usage)
    exhausted: bool = False
    last_call: CallRecord | None = None
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    @classmethod
    def from_settings(
        cls,
        settings: Settings | None = None,
        *,
        run_id: str | None = None,
        session: Session | None = None,
    ) -> RunBudget:
        s = settings or get_settings()
        return cls(
            max_llm_calls=s.budget_max_llm_calls,
            max_tokens=s.budget_max_tokens,
            max_searches=s.budget_max_searches,
            max_fetches=s.budget_max_fetches,
            run_id=run_id,
            session=session,
        )

    def can_llm(self) -> bool:
        with self._lock:
            return self._llm_available()

    def can_search(self) -> bool:
        with self._lock:
            return (not self.exhausted) and self.used.searches < self.max_searches

    def can_fetch(self) -> bool:
        with self._lock:
            return (not self.exhausted) and self.used.fetches < self.max_fetches

    def before_llm(self) -> None:
        """Refuse the next LLM call when a call or token limit is already hit."""
        with self._lock:
            if not self._llm_available():
                self.exhausted = True
                kind: BudgetKind = (
                    "llm_calls" if self.used.llm_calls >= self.max_llm_calls else "tokens"
                )
                raise BudgetExceeded(kind)

    def record_llm(
        self,
        *,
        node: str,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        latency_ms: int,
    ) -> CallRecord:
        """Count a completed call. The call that crosses a limit still returns."""
        cost = estimate_cost(model, prompt_tokens, completion_tokens)
        record = CallRecord(
            node=node,
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=cost,
            latency_ms=latency_ms,
        )
        with self._lock:
            self.used.llm_calls += 1
            self.used.prompt_tokens += prompt_tokens
            self.used.completion_tokens += completion_tokens
            self.last_call = record
            over_calls = self.used.llm_calls >= self.max_llm_calls
            over_tokens = self.used.total_tokens >= self.max_tokens
            if over_calls or over_tokens:
                self.exhausted = True
            # Fan-out research threads share one run session; nested flushes cannot overlap.
            self._persist(record)
        return record

    def charge_search(self) -> None:
        """Hook for the search tool. Raises ``BudgetExceeded`` at the cap."""
        with self._lock:
            if self.exhausted or self.used.searches >= self.max_searches:
                self.exhausted = True
                raise BudgetExceeded("searches")
            self.used.searches += 1

    def charge_fetch(self) -> None:
        """Hook for the fetch tool. Raises ``BudgetExceeded`` at the cap."""
        with self._lock:
            if self.exhausted or self.used.fetches >= self.max_fetches:
                self.exhausted = True
                raise BudgetExceeded("fetches")
            self.used.fetches += 1

    def snapshot(self) -> dict[str, int | bool]:
        with self._lock:
            return {
                "llm_calls": self.used.llm_calls,
                "prompt_tokens": self.used.prompt_tokens,
                "completion_tokens": self.used.completion_tokens,
                "total_tokens": self.used.total_tokens,
                "searches": self.used.searches,
                "fetches": self.used.fetches,
                "exhausted": self.exhausted,
            }

    def _llm_available(self) -> bool:
        if self.exhausted:
            return False
        if self.used.llm_calls >= self.max_llm_calls:
            return False
        return self.used.total_tokens < self.max_tokens

    def _persist(self, record: CallRecord) -> None:
        session = self.session
        if session is None:
            return
        try:
            from kural.db.models import LlmCall

            with session.begin_nested():
                session.add(
                    LlmCall(
                        run_id=self.run_id,
                        node=record.node,
                        model=record.model,
                        prompt_tokens=record.prompt_tokens,
                        completion_tokens=record.completion_tokens,
                        cost_usd=record.cost_usd,
                        latency_ms=record.latency_ms,
                    )
                )
        except Exception:
            # Table missing, session closed, or no active transaction: keep going.
            return


_budget: ContextVar[RunBudget | None] = ContextVar("kural_budget", default=None)


def current_budget() -> RunBudget | None:
    return _budget.get()


@contextmanager
def budget_scope(budget: RunBudget) -> Iterator[RunBudget]:
    token = _budget.set(budget)
    try:
        yield budget
    finally:
        _budget.reset(token)


def charge_search() -> None:
    """Charge one search against the active budget, if any."""
    budget = current_budget()
    if budget is not None:
        budget.charge_search()


def charge_fetch() -> None:
    """Charge one fetch against the active budget, if any."""
    budget = current_budget()
    if budget is not None:
        budget.charge_fetch()
