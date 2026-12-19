import pytest
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field

from kural.llm.budget import BudgetExceeded, RunBudget, budget_scope
from kural.llm.client import StructuredOutputError, structured
from kural.llm.fake import FakeLLM


class Answer(BaseModel):
    value: int = Field(ge=0)


def test_structured_retries_once_after_parse_error() -> None:
    llm = FakeLLM({"default": ["not-json", '{"value": 7}']})
    result = structured(llm, Answer, [HumanMessage(content="Return JSON.")])
    assert result.value == 7
    assert llm.calls == 2


def test_structured_raises_when_retry_still_invalid() -> None:
    llm = FakeLLM({"default": ['{"value": "nope"}', '{"value": -1}']})
    with pytest.raises(StructuredOutputError):
        structured(llm, Answer, [HumanMessage(content="Return JSON.")])
    assert llm.calls == 2


def test_budget_exceeded_blocks_the_next_llm_call() -> None:
    llm = FakeLLM({"default": '{"value": 1}'})
    budget = RunBudget(max_llm_calls=1, max_tokens=10_000, max_searches=4, max_fetches=4)
    with budget_scope(budget):
        first = structured(llm, Answer, [HumanMessage(content="Return JSON.")])
        assert first.value == 1
        assert budget.used.llm_calls == 1
        assert budget.exhausted is True
        with pytest.raises(BudgetExceeded) as caught:
            structured(llm, Answer, [HumanMessage(content="Return JSON.")])
    assert caught.value.kind == "llm_calls"
    assert llm.calls == 1


def test_budget_exceeded_on_token_cap() -> None:
    budget = RunBudget(max_llm_calls=10, max_tokens=5, max_searches=4, max_fetches=4)
    budget.record_llm(
        node="planner",
        model="deepseek-chat",
        prompt_tokens=3,
        completion_tokens=3,
        latency_ms=1,
    )
    assert budget.exhausted is True
    with pytest.raises(BudgetExceeded) as caught:
        budget.before_llm()
    assert caught.value.kind == "tokens"


def test_budget_works_without_a_database_session() -> None:
    budget = RunBudget(max_llm_calls=2, max_tokens=100, max_searches=2, max_fetches=2)
    record = budget.record_llm(
        node="smoke",
        model="deepseek-chat",
        prompt_tokens=2,
        completion_tokens=2,
        latency_ms=5,
    )
    assert record.cost_usd > 0
    assert budget.session is None
    assert budget.snapshot()["llm_calls"] == 1
