"""LLM gateway: DeepSeek client, structured JSON, budget, and FakeLLM."""

from kural.llm.budget import BudgetExceeded, RunBudget, budget_scope, current_budget
from kural.llm.client import StructuredOutputError, get_llm, structured
from kural.llm.fake import FakeLLM

__all__ = [
    "BudgetExceeded",
    "FakeLLM",
    "RunBudget",
    "StructuredOutputError",
    "budget_scope",
    "current_budget",
    "get_llm",
    "structured",
]
