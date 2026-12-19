"""FakeLLM insights include at least 3 recommendations."""

from __future__ import annotations

from typing import Any

from kural.analytics.insights import generate_insights
from kural.llm.fake import FakeLLM


class FakeSession:
    def __init__(self) -> None:
        self.added: list[Any] = []

    def scalars(self, stmt: Any) -> FakeSession:
        return self

    def all(self) -> list[Any]:
        return []

    def get(self, model: Any, key: Any) -> None:
        return None

    def add(self, row: Any) -> None:
        self.added.append(row)

    def flush(self) -> None:
        return None

    def __iter__(self) -> Any:
        return iter([])


def test_fake_llm_insights_have_recommendations() -> None:
    llm = FakeLLM(
        {
            "analytics_insights": {
                "summary": "Backend carousels led reach this month.",
                "wins": ["Tuesday 19:00 IST"],
                "losses": ["Sunday reels"],
                "recommendations": [
                    {
                        "action": "Post carousels Tuesday evening",
                        "evidence": "Highest median reach",
                        "expected_effect": "More saves",
                    },
                    {
                        "action": "Keep backend pillar twice a week",
                        "evidence": "Pillar trend is up",
                        "expected_effect": "Stable follows",
                    },
                    {
                        "action": "Avoid Sunday reels",
                        "evidence": "Lowest views",
                        "expected_effect": "Less wasted slots",
                    },
                ],
            }
        }
    )
    report = generate_insights(FakeSession(), llm=llm)  # type: ignore[arg-type]
    assert len(report.recommendations) >= 3
