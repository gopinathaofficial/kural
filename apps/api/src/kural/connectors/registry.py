"""Build the connector map, skipping credentialed sources that are not configured."""

from __future__ import annotations

from kural.config import Settings, get_settings
from kural.connectors.arxiv import ArxivConnector
from kural.connectors.base import SourceConnector
from kural.connectors.devto import DevtoConnector
from kural.connectors.github import GithubConnector
from kural.connectors.hf_papers import HfPapersConnector
from kural.connectors.hn import HnConnector
from kural.connectors.linkedin import LinkedInConnector
from kural.connectors.lobsters import LobstersConnector
from kural.connectors.reddit import RedditConnector
from kural.connectors.rss import RssConnector
from kural.connectors.stackexchange import StackExchangeConnector
from kural.connectors.web import WebConnector
from kural.connectors.x import XConnector
from kural.connectors.youtube import YoutubeConnector

FREE = (
    "web",
    "github",
    "hn",
    "stackoverflow",
    "devto",
    "arxiv",
    "hf_papers",
    "lobsters",
    "rss",
    "x",
    "linkedin",
)


def get_connectors(settings: Settings | None = None) -> dict[str, SourceConnector]:
    cfg = settings or get_settings()
    connectors: dict[str, SourceConnector] = {
        "web": WebConnector(cfg),
        "github": GithubConnector(cfg),
        "hn": HnConnector(cfg),
        "stackoverflow": StackExchangeConnector(cfg),
        "devto": DevtoConnector(cfg),
        "arxiv": ArxivConnector(cfg),
        "hf_papers": HfPapersConnector(cfg),
        "lobsters": LobstersConnector(cfg),
        "rss": RssConnector(cfg),
        "x": XConnector(cfg),
        "linkedin": LinkedInConnector(cfg),
    }
    reddit_secret = cfg.reddit_client_secret.get_secret_value().strip()
    if cfg.fake_social or (cfg.reddit_client_id.strip() and reddit_secret):
        connectors["reddit"] = RedditConnector(cfg)
    if cfg.fake_social or cfg.yt_api_key.get_secret_value().strip():
        connectors["youtube"] = YoutubeConnector(cfg)
    return connectors


def available_source_types(settings: Settings | None = None) -> list[str]:
    return sorted(get_connectors(settings))
