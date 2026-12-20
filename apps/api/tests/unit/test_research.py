from pathlib import Path

import pytest

from kural.agents.research.graph import run_research
from kural.config import get_settings
from kural.llm.budget import RunBudget
from kural.llm.fake import FakeLLM
from kural.tools.fetch import FetchResult
from kural.tools.search import SearchResult

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "article.html"


class FakeSearch:
    def search(self, query: str, *, limit: int = 8) -> list[SearchResult]:
        rows = [
            SearchResult(
                url="https://docs.python.org/3/tutorial/datastructures.html",
                title="Python data structures",
                snippet="hash collisions",
                domain="docs.python.org",
                score=2.0,
            ),
            SearchResult(
                url="https://github.com/example/hashmap",
                title="hashmap notes",
                snippet="separate chaining",
                domain="github.com",
                score=1.4,
            ),
        ]
        return rows[:limit]


def _fetch(url: str) -> FetchResult:
    text = FIXTURE.read_text(encoding="utf-8")
    text += "\nTwo different keys can land in the same bucket.\n"
    return FetchResult(url=url, title="Hash map collisions", text=text)


def _fake_llm() -> FakeLLM:
    return FakeLLM(
        {
            "planner": {
                "sub_questions": [
                    {
                        "id": "q1",
                        "question": "How does a hash map handle collisions?",
                        "perspective": "beginner confusion",
                        "search_queries": ["hash map collisions", "separate chaining"],
                    },
                    {
                        "id": "q2",
                        "question": "What is the load factor?",
                        "perspective": "interviewer",
                        "search_queries": ["hash map load factor", "rehash"],
                    },
                    {
                        "id": "q3",
                        "question": "When does probing fail?",
                        "perspective": "common misconception",
                        "search_queries": ["open addressing clustering"],
                    },
                    {
                        "id": "q4",
                        "question": "Why do interviewers ask about collisions?",
                        "perspective": "real-world example",
                        "search_queries": ["hash map interview collision"],
                    },
                ]
            },
            "extract_notes": {
                "notes": [
                    {
                        "claim": "A collision happens when two keys land in the same bucket.",
                        "evidence_quote": "Two different keys can land in the same bucket.",
                        "source_id": "src_placeholder",
                        "confidence": 0.9,
                    }
                ]
            },
            "source_router": {"sources": ["web", "hn", "github"]},
            "reflect": {"answered": True, "follow_up_query": None},
            "synthesizer": {
                "summary": "Hash maps resolve collisions with chaining or probing.",
                "key_facts": [
                    {
                        "claim": "A collision happens when two keys land in the same bucket.",
                        "source_ids": ["src_placeholder"],
                    }
                ],
                "misconceptions": ["A hash map never has collisions."],
                "analogies": ["Buckets are mail slots."],
                "code_examples": [],
                "numbers_and_stats": [],
                "open_gaps": [],
            },
            "fact_checker": {
                "verdicts": [{"index": 0, "support": "supported", "reason": "quote matches"}]
            },
        }
    )


@pytest.fixture(autouse=True)
def _fake_social(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KURAL_FAKE_SOCIAL", "1")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_research_graph_reaches_fact_checker_with_sourced_facts() -> None:
    llm = _fake_llm()
    state = run_research(
        "hash map collisions",
        chat=llm,
        reasoner=llm,
        search_provider=FakeSearch(),
        fetch=_fetch,
    )
    assert "fact_checker" in state["visited"]
    facts = state["report"]["key_facts"]
    assert facts
    source_ids = {source["id"] for source in state["sources"]}
    for fact in facts:
        assert fact["source_ids"]
        assert set(fact["source_ids"]) <= source_ids


def test_budget_cap_still_returns_a_report() -> None:
    llm = _fake_llm()
    budget = RunBudget(max_llm_calls=1, max_tokens=400_000, max_searches=40, max_fetches=40)
    state = run_research(
        "hash map collisions",
        chat=llm,
        reasoner=llm,
        search_provider=FakeSearch(),
        fetch=_fetch,
        budget=budget,
    )
    report = state["report"]
    assert report["summary"]
    assert budget.used.llm_calls <= 1
    assert "synthesizer" in state["visited"]
