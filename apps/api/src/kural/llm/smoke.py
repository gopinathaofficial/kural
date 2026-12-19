"""Live DeepSeek smoke check: ``python -m kural.llm.smoke``.

Skips cleanly when ``DEEPSEEK_API_KEY`` is empty so local and CI runs stay green.
"""

from __future__ import annotations

from langchain_core.messages import HumanMessage
from pydantic import BaseModel

from kural.config import get_settings
from kural.llm.budget import RunBudget, budget_scope
from kural.llm.client import get_llm, structured


class SmokeReply(BaseModel):
    ok: bool
    echo: str


def main() -> int:
    settings = get_settings()
    if not settings.deepseek_api_key.get_secret_value().strip():
        print("SKIP: DEEPSEEK_API_KEY is empty; no live DeepSeek call was made.")
        return 0

    budget = RunBudget.from_settings()
    with budget_scope(budget):
        llm = get_llm("chat")
        reply = structured(
            llm,
            SmokeReply,
            [HumanMessage(content='Reply with JSON: {"ok": true, "echo": "pong"}.')],
            node="smoke",
        )
    last = budget.last_call
    if last is None:
        print("ERROR: the call completed but no usage was recorded.")
        return 1
    print(
        f"model={last.model} prompt_tokens={last.prompt_tokens} "
        f"completion_tokens={last.completion_tokens} cost_usd={last.cost_usd:.8f}"
    )
    print(reply.model_dump_json())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
