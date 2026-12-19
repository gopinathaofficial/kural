from pathlib import Path

import pytest
import respx
from httpx import Response

from kural.config import Settings
from kural.connectors.github import GithubConnector, parse_trending_html
from kural.connectors.scoring import engagement_score

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "connectors" / "github"


def _settings() -> Settings:
    return Settings(_env_file=None, fake_social=False)  # type: ignore[call-arg]


@pytest.mark.asyncio
@respx.mock
async def test_github_search() -> None:
    respx.get("https://api.github.com/search/repositories").mock(
        return_value=Response(200, text=(FIXTURE / "search_repos.json").read_text(encoding="utf-8"))
    )
    respx.get("https://api.github.com/search/issues").mock(
        return_value=Response(
            200, text=(FIXTURE / "search_issues.json").read_text(encoding="utf-8")
        )
    )
    docs = await GithubConnector(_settings()).search("pgvector", limit=10)
    assert docs[0].engagement["stars"] == 14000
    assert docs[0].source_type == "github"
    assert 0 <= engagement_score(docs[0]) <= 1


@pytest.mark.asyncio
@respx.mock
async def test_github_trending() -> None:
    html = (FIXTURE / "trending.html").read_text(encoding="utf-8")
    respx.get("https://github.com/trending").mock(return_value=Response(200, text=html))
    docs = await GithubConnector(_settings()).trending(limit=10)
    assert len(docs) >= 2
    parsed = parse_trending_html(html)
    assert parsed[0].engagement["stars"] == 14000
