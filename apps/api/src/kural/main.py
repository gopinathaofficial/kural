from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from kural.api import (
    routes_health,
    routes_publish,
    routes_runs,
    routes_scripts,
    routes_settings,
    sse,
)
from kural.log import configure_logging

API_PREFIX = "/api"


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Kural",
        version="0.1.0",
        docs_url=f"{API_PREFIX}/docs",
        openapi_url=f"{API_PREFIX}/openapi.json",
        lifespan=lifespan,
    )
    app.include_router(routes_health.router, prefix=API_PREFIX)
    app.include_router(routes_runs.router, prefix=API_PREFIX)
    app.include_router(sse.router, prefix=API_PREFIX)
    app.include_router(routes_scripts.router, prefix=API_PREFIX)
    app.include_router(routes_publish.router, prefix=API_PREFIX)
    app.include_router(routes_settings.router, prefix=API_PREFIX)
    return app


app = create_app()
