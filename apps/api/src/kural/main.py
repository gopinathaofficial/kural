from fastapi import FastAPI

from kural.api import routes_health

API_PREFIX = "/api"


def create_app() -> FastAPI:
    app = FastAPI(
        title="Kural",
        version="0.1.0",
        docs_url=f"{API_PREFIX}/docs",
        openapi_url=f"{API_PREFIX}/openapi.json",
    )
    app.include_router(routes_health.router, prefix=API_PREFIX)
    return app


app = create_app()
