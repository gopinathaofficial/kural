"""Reddit connector using asyncpraw client-credentials, read-only."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from kural.config import Settings
from kural.connectors.base import SourceDoc
from kural.connectors.fixtures import load_fixture_docs
from kural.connectors.parse import as_int, clip, parse_datetime
from kural.connectors.pillars import subreddits_for


class RedditConnector:
    source_type = "reddit"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _ready(self) -> bool:
        secret = self.settings.reddit_client_secret.get_secret_value().strip()
        return bool(self.settings.reddit_client_id.strip() and secret)

    async def search(
        self, query: str, *, since: datetime | None = None, limit: int = 10
    ) -> list[SourceDoc]:
        del since
        if self.settings.fake_social:
            return load_fixture_docs("reddit", kind="search")[:limit]
        if not self._ready():
            return []
        return await self._search_live(query, limit=limit)

    async def fetch(self, external_id_or_url: str) -> SourceDoc:
        if self.settings.fake_social:
            return load_fixture_docs("reddit", kind="search")[0]
        docs = await self._search_live(external_id_or_url, limit=1)
        if not docs:
            raise LookupError(external_id_or_url)
        return docs[0]

    async def trending(self, *, pillar: str | None = None, limit: int = 20) -> list[SourceDoc]:
        if self.settings.fake_social:
            return load_fixture_docs("reddit", kind="trending")[:limit]
        if not self._ready():
            return []
        import asyncpraw

        docs: list[SourceDoc] = []
        async with asyncpraw.Reddit(
            client_id=self.settings.reddit_client_id,
            client_secret=self.settings.reddit_client_secret.get_secret_value(),
            user_agent=self.settings.reddit_user_agent,
        ) as reddit:
            reddit.read_only = True
            per = max(2, limit // max(1, len(subreddits_for(pillar)[:4])))
            for name in subreddits_for(pillar)[:4]:
                sub = await reddit.subreddit(name)
                async for post in sub.top(time_filter="week", limit=per):
                    docs.append(_post(post))
                    if len(docs) >= limit:
                        return docs
        return docs[:limit]

    async def _search_live(self, query: str, *, limit: int) -> list[SourceDoc]:
        import asyncpraw

        docs: list[SourceDoc] = []
        async with asyncpraw.Reddit(
            client_id=self.settings.reddit_client_id,
            client_secret=self.settings.reddit_client_secret.get_secret_value(),
            user_agent=self.settings.reddit_user_agent,
        ) as reddit:
            reddit.read_only = True
            sub = await reddit.subreddit("all")
            posts: list[Any] = []
            async for post in sub.search(query, sort="relevance", time_filter="month", limit=limit):
                posts.append(post)
            for index, post in enumerate(posts):
                doc = _post(post)
                if index < 3:
                    comments = await _top_comments(post)
                    if comments:
                        doc = doc.model_copy(
                            update={"text": clip((doc.text + "\n\n" + comments).strip())}
                        )
                docs.append(doc)
        return docs[:limit]


async def _top_comments(post: Any) -> str:
    try:
        await post.load()
        post.comment_sort = "top"
        await post.comments.replace_more(limit=0)
        lines: list[str] = []
        for comment in list(post.comments)[:20]:
            body = getattr(comment, "body", "") or ""
            if body:
                lines.append(body)
        return "\n".join(lines)
    except Exception:
        return ""


def _post(post: Any) -> SourceDoc:
    permalink = getattr(post, "permalink", "") or ""
    url = (
        f"https://www.reddit.com{permalink}"
        if permalink.startswith("/")
        else str(getattr(post, "url", "") or permalink)
    )
    created = getattr(post, "created_utc", None)
    author = getattr(getattr(post, "author", None), "name", None)
    return SourceDoc(
        source_type="reddit",
        external_id=str(getattr(post, "id", "") or ""),
        url=url or str(getattr(post, "url", "")),
        title=str(getattr(post, "title", "") or ""),
        text=clip(str(getattr(post, "selftext", "") or "")),
        author=str(author) if author else None,
        published_at=parse_datetime(created),
        engagement={
            "score": as_int(getattr(post, "score", 0)),
            "comments": as_int(getattr(post, "num_comments", 0)),
            "upvote_ratio": as_int(float(getattr(post, "upvote_ratio", 0) or 0) * 100),
        },
        raw={"subreddit": str(getattr(post, "subreddit", "") or "")},
    )


def post_from_mapping(row: dict[str, Any]) -> SourceDoc:
    """Parse a Reddit listing child used by fixtures and tests."""
    nested = row.get("data")
    data: dict[str, Any] = nested if isinstance(nested, dict) else row
    permalink = str(data.get("permalink") or "")
    url = str(data.get("url") or "")
    if permalink.startswith("/"):
        url = f"https://www.reddit.com{permalink}"
    return SourceDoc(
        source_type="reddit",
        external_id=str(data.get("id") or ""),
        url=url,
        title=str(data.get("title") or ""),
        text=clip(str(data.get("selftext") or "")),
        author=data.get("author"),
        published_at=parse_datetime(data.get("created_utc")),
        engagement={
            "score": as_int(data.get("score")),
            "comments": as_int(data.get("num_comments")),
            "upvote_ratio": as_int(float(data.get("upvote_ratio") or 0) * 100),
        },
        raw=data,
    )
