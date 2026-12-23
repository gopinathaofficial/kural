from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from kural.api import (
    routes_accounts,
    routes_analytics,
    routes_assets,
    routes_brand,
    routes_browser,
    routes_calendar,
    routes_connectors,
    routes_copilot,
    routes_edits,
    routes_films,
    routes_health,
    routes_ideas,
    routes_inbox,
    routes_jobs,
    routes_kb,
    routes_media,
    routes_notifications,
    routes_posts,
    routes_projects,
    routes_publish,
    routes_runs,
    routes_scripts,
    routes_settings,
    routes_studio,
    routes_traces,
    routes_visuals,
    routes_voice,
    sse,
)
from kural.auth import AuthMiddleware
from kural.auth import router as auth_router
from kural.log import configure_logging
from kural.telemetry import configure_tracing
from kural.telemetry.middleware import TraceMiddleware

API_PREFIX = "/api"


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    configure_tracing("api")
    try:
        from kural.seed import seed

        seed()
    except Exception:
        pass
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Kural Studio",
        version="0.2.0",
        docs_url=f"{API_PREFIX}/docs",
        openapi_url=f"{API_PREFIX}/openapi.json",
        lifespan=lifespan,
    )
    # The last one added runs first, so refused requests are traced too.
    app.add_middleware(AuthMiddleware)
    app.add_middleware(TraceMiddleware)
    app.include_router(auth_router, prefix=API_PREFIX)
    app.include_router(routes_traces.router, prefix=API_PREFIX)
    app.include_router(routes_films.router, prefix=API_PREFIX)
    app.include_router(routes_health.router, prefix=API_PREFIX)
    app.include_router(routes_runs.router, prefix=API_PREFIX)
    app.include_router(sse.router, prefix=API_PREFIX)
    app.include_router(routes_scripts.router, prefix=API_PREFIX)
    app.include_router(routes_publish.router, prefix=API_PREFIX)
    app.include_router(routes_settings.router, prefix=API_PREFIX)
    app.include_router(routes_jobs.router, prefix=API_PREFIX)
    app.include_router(routes_notifications.router, prefix=API_PREFIX)
    # --- ws:A ---
    app.include_router(routes_brand.router, prefix=API_PREFIX)
    # --- ws:B ---
    app.include_router(routes_ideas.router, prefix=API_PREFIX)
    app.include_router(routes_connectors.router, prefix=API_PREFIX)
    app.include_router(routes_browser.router, prefix=API_PREFIX)
    # --- ws:C ---
    app.include_router(routes_voice.router, prefix=API_PREFIX)
    # --- ws:D ---
    app.include_router(routes_media.router, prefix=API_PREFIX)
    app.include_router(routes_edits.router, prefix=API_PREFIX)
    # --- ws:E ---
    app.include_router(routes_projects.router, prefix=API_PREFIX)
    app.include_router(routes_assets.router, prefix=API_PREFIX)
    app.include_router(routes_posts.router, prefix=API_PREFIX)
    app.include_router(routes_kb.router, prefix=API_PREFIX)
    # --- ws:F ---
    app.include_router(routes_calendar.router, prefix=API_PREFIX)
    app.include_router(routes_accounts.router, prefix=API_PREFIX)
    app.include_router(routes_analytics.router, prefix=API_PREFIX)
    app.include_router(routes_inbox.router, prefix=API_PREFIX)
    app.include_router(routes_copilot.router, prefix=API_PREFIX)
    app.include_router(routes_studio.router, prefix=API_PREFIX)
    app.include_router(routes_visuals.router, prefix=API_PREFIX)
    return app


app = create_app()
