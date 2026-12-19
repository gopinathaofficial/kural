"""Browser control API. S0 exposes health only."""

from fastapi import FastAPI

app = FastAPI(title="Kural Browser Control", version="0.1.0")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
