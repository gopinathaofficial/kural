"""Critic plus platform validator. At most 2 rewrite attempts per asset."""

from __future__ import annotations

from typing import Any

from langchain_core.messages import HumanMessage

from kural.agents.pack.prompts import render_prompt
from kural.agents.pack.state import PackState
from kural.assets.schema import PackCritique
from kural.assets.validate.platform import validate
from kural.llm.client import structured

MAX_REWRITES = 2


def make_critic(reasoner: Any) -> Any:
    def critic(state: PackState) -> dict[str, Any]:
        drafts = dict(state.get("drafts") or {})
        attempts = dict(state.get("attempts") or {})
        critiques: dict[str, Any] = dict(state.get("critiques") or {})
        rewrite: list[str] = []
        report = dict(state.get("report") or {})
        persona = dict(state.get("persona") or {})
        for kind, doc in drafts.items():
            payload = doc if isinstance(doc, dict) else {}
            prompt = render_prompt(
                "critic.j2",
                kind=kind,
                doc=payload,
                report=report,
                persona=persona,
            )
            score = structured(
                reasoner,
                PackCritique,
                [HumanMessage(content=prompt)],
                node="pack_critic",
            )
            violations = validate(kind, payload)
            failed = score.failed() or bool(violations)
            critiques[kind] = {
                **score.model_dump(),
                "average": score.average,
                "failed": failed,
                "violations": [item.model_dump() for item in violations],
            }
            used = int(attempts.get(kind) or 0)
            if failed and used <= MAX_REWRITES:
                rewrite.append(kind)
        return {"critiques": critiques, "rewrite": rewrite}

    return critic
