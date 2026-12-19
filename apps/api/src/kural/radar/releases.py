"""Watch GitHub releases and create kind=release ideas."""

from __future__ import annotations

from typing import Any

from kural.config import Settings, get_settings
from kural.connectors.github import GithubConnector
from kural.db.models import Idea
from kural.db.session import session_scope
from kural.radar.repo import new_id, notify, utcnow

PRETTY = {
    "facebook/react": "React",
    "vercel/next.js": "Next.js",
    "postgres/postgres": "Postgres",
    "kubernetes/kubernetes": "Kubernetes",
    "pytorch/pytorch": "PyTorch",
    "langchain-ai/langgraph": "LangGraph",
    "ollama/ollama": "Ollama",
    "microsoft/TypeScript": "TypeScript",
    "python/cpython": "CPython",
    "redis/redis": "Redis",
}


class MemoryReleaseStore:
    def __init__(self) -> None:
        self.seen: dict[str, str] = {}
        self.ideas: list[dict[str, Any]] = []
        self.notifications: list[str] = []


async def watch_releases(
    *,
    settings: Settings | None = None,
    store: MemoryReleaseStore | None = None,
    latest: dict[str, dict[str, Any]] | None = None,
) -> int:
    cfg = settings or get_settings()
    created = 0
    connector = GithubConnector(cfg)
    for repo in cfg.release_watchlist:
        payload = None
        if latest and repo in latest:
            payload = latest[repo]
        else:
            try:
                payload = await connector.latest_release(repo)
            except Exception:
                payload = None
        if not payload:
            continue
        tag = str(payload.get("tag_name") or payload.get("name") or "")
        if not tag:
            continue
        if store is not None:
            previous = store.seen.get(repo)
            if previous == tag:
                continue
            store.seen[repo] = tag
            title = _title(repo, tag, payload)
            store.ideas.append({"kind": "release", "title": title, "repo": repo, "tag": tag})
            store.notifications.append(f"Release: {title}, draft a reel?")
            created += 1
            continue
        created += _persist_release(repo, tag, payload)
    return created


def _title(repo: str, tag: str, payload: dict[str, Any]) -> str:
    name = PRETTY.get(repo, repo.split("/")[-1])
    version = tag.lstrip("v")
    pretty_name = str(payload.get("name") or "")
    if pretty_name and pretty_name != tag:
        return pretty_name if name.lower() in pretty_name.lower() else f"{name} {version}"
    return f"{name} {version}"


def _persist_release(repo: str, tag: str, payload: dict[str, Any]) -> int:
    key = f"radar:release:{repo}"
    previous = None
    try:
        from kural.events import redis_client

        previous = redis_client().get(key)
        redis_client().set(key, tag)
    except Exception:
        previous = None
    if previous == tag:
        return 0
    title = _title(repo, tag, payload)
    with session_scope() as session:
        session.add(
            Idea(
                id=new_id(),
                title=title,
                summary=str(payload.get("body") or payload.get("html_url") or title)[:500],
                pillar=None,
                status="new",
                score={"novelty": 8, "pillar_fit": 8, "hook": 8, "evergreen": 7, "total": 8},
                sources=[
                    {
                        "source_type": "github",
                        "url": payload.get("html_url") or f"https://github.com/{repo}",
                        "title": title,
                        "engagement": {},
                    }
                ],
                kind="release",
                detected_at=utcnow(),
                position=0,
            )
        )
        notify(session, f"Release: {title}, draft a reel?", link="/ideas")
    return 1
