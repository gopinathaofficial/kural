"""Single source of configuration. Every env var Kural reads is declared here."""

from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    # LLM (DeepSeek, OpenAI-compatible)
    deepseek_api_key: SecretStr = SecretStr("")
    deepseek_base_url: str = "https://api.deepseek.com"
    model_reasoner: str = "deepseek-reasoner"
    model_chat: str = "deepseek-chat"

    # Infrastructure
    database_url: str = "postgresql+psycopg://kural:kural@postgres:5432/kural"
    redis_url: str = "redis://redis:6379/0"
    searxng_url: str = "http://searxng:8080"
    renderer_url: str = "http://renderer:3100"
    data_dir: Path = Path("/data")

    # Access and tracing
    auth_enabled: bool = Field(
        default=True, validation_alias=AliasChoices("KURAL_AUTH", "auth_enabled")
    )
    tracing: bool = Field(default=True, validation_alias=AliasChoices("KURAL_TRACING", "tracing"))
    agent_token: SecretStr = Field(
        default=SecretStr(""), validation_alias=AliasChoices("KURAL_AGENT_TOKEN", "agent_token")
    )
    runner_token: SecretStr = Field(
        default=SecretStr(""), validation_alias=AliasChoices("KURAL_RUNNER_TOKEN", "runner_token")
    )
    films_dir: Path = Path("/films")
    allowed_hosts: list[str] = Field(
        default_factory=lambda: ["localhost", "127.0.0.1", "[::1]", "api"]
    )
    allowed_origins: list[str] = Field(
        default_factory=lambda: [
            f"http://{host}:{port}" for host in ("localhost", "127.0.0.1") for port in (5173, 8000)
        ]
    )

    # Behaviour
    auto_approve: bool = False
    publish_dry_run: bool = True
    health_timeout_s: float = 3.0
    fake_llm: bool = Field(
        default=False,
        validation_alias=AliasChoices("KURAL_FAKE_LLM", "FAKE_LLM", "fake_llm"),
    )
    fake_gpu: bool = Field(
        default=False,
        validation_alias=AliasChoices("KURAL_FAKE_GPU", "FAKE_GPU", "fake_gpu"),
    )
    fake_browser: bool = Field(
        default=False,
        validation_alias=AliasChoices("KURAL_FAKE_BROWSER", "FAKE_BROWSER", "fake_browser"),
    )
    fake_social: bool = Field(
        default=False,
        validation_alias=AliasChoices("KURAL_FAKE_SOCIAL", "FAKE_SOCIAL", "fake_social"),
    )

    # Studio services
    gpu_url: str = "http://gpu-worker:7000"
    browser_cdp_url: str = "http://browser:9223"
    browser_control_url: str = "http://browser:7100"
    browser_max_pages_per_min: int = 20
    browser_allow_posting: bool = False
    public_media_secret: SecretStr = SecretStr("")
    timezone: str = "Asia/Kolkata"
    embed_model: str = "BAAI/bge-small-en-v1.5"
    llm_route_default: str = "deepseek"
    ollama_url: str = "http://ollama:11434"
    ollama_model: str = "qwen3:8b"

    # Connector / publisher credentials (workstreams B and F)
    reddit_client_id: str = ""
    reddit_client_secret: SecretStr = SecretStr("")
    reddit_user_agent: str = "kural/0.2 by gopinath"
    github_token: SecretStr = SecretStr("")
    yt_api_key: SecretStr = SecretStr("")
    stackexchange_key: SecretStr = SecretStr("")
    x_client_id: str = ""
    x_client_secret: SecretStr = SecretStr("")
    x_redirect_uri: str = "http://localhost:8000/api/auth/x/callback"
    linkedin_client_id: str = ""
    linkedin_client_secret: SecretStr = SecretStr("")
    linkedin_redirect_uri: str = "http://localhost:8000/api/auth/linkedin/callback"
    linkedin_api_version: str = "202511"
    ig_app_id: str = ""
    ig_app_secret: SecretStr = SecretStr("")

    # Research / budget limits (per run)
    max_parallel_researchers: int = 4
    max_research_iters: int = 2
    budget_max_llm_calls: int = 60
    budget_max_tokens: int = 400_000
    budget_max_searches: int = 40
    budget_max_fetches: int = 40

    # Domain scoring for search results. A host matches a list entry or a subdomain of it.
    search_allow_domains: list[str] = Field(
        default_factory=lambda: [
            "developer.mozilla.org",
            "rfc-editor.org",
            "datatracker.ietf.org",
            "github.com",
            "arxiv.org",
            "docs.python.org",
            "docs.rs",
            "go.dev",
            "react.dev",
            "nodejs.org",
            "kubernetes.io",
            "postgresql.org",
        ]
    )
    search_deny_domains: list[str] = Field(
        default_factory=lambda: [
            "geeksforgeeks.org",
            "javatpoint.com",
            "tutorialspoint.com",
            "pinterest.com",
            "quora.com",
            "answers.com",
            "ezinearticles.com",
            "hubpages.com",
        ]
    )

    # Secrets / publishing
    fernet_key: SecretStr = SecretStr("")
    yt_client_id: str = ""
    yt_client_secret: SecretStr = SecretStr("")
    yt_privacy_status: str = "private"
    yt_redirect_uri: str = "http://localhost:8000/api/auth/youtube/callback"
    ig_user_id: str = ""

    # Branding
    brand: str = "Gopinath"
    handle: str = Field(default="@gopinath")
    voice: str = "am_michael"

    # --- ws:B ---
    rss_feeds: list[str] = Field(
        default_factory=lambda: [
            "https://netflixtechblog.com/feed",
            "https://www.uber.com/blog/engineering/rss/",
            "https://blog.cloudflare.com/rss/",
            "https://engineering.fb.com/feed/",
            "https://stripe.com/blog/feed.rss",
            "https://discord.com/blog/rss.xml",
            "https://github.blog/feed/",
            "https://vercel.com/atom",
            "https://react.dev/rss.xml",
            "https://www.postgresql.org/news.rss",
            "https://kubernetes.io/feed.xml",
        ]
    )
    release_watchlist: list[str] = Field(
        default_factory=lambda: [
            "facebook/react",
            "vercel/next.js",
            "postgres/postgres",
            "kubernetes/kubernetes",
            "pytorch/pytorch",
            "langchain-ai/langgraph",
            "ollama/ollama",
            "microsoft/TypeScript",
            "python/cpython",
            "redis/redis",
        ]
    )
    radar_enabled: bool = Field(
        default=True,
        validation_alias=AliasChoices("RADAR_ENABLED", "radar_enabled"),
    )
    release_watch_enabled: bool = Field(
        default=True,
        validation_alias=AliasChoices("RELEASE_WATCH_ENABLED", "release_watch_enabled"),
    )

    @property
    def psycopg_dsn(self) -> str:
        """Plain libpq DSN (no SQLAlchemy driver suffix) for psycopg / LangGraph checkpointer."""
        return self.database_url.replace("postgresql+psycopg://", "postgresql://", 1)


@lru_cache
def get_settings() -> Settings:
    return Settings()
