"""Fake engine used by manager tests. Reports a configurable VRAM footprint."""

from __future__ import annotations

from fastapi import FastAPI

from kural_gpu.engines.base import serve

app = FastAPI()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "engine": "echo"}


@app.post("/echo")
def echo(body: dict[str, object]) -> dict[str, object]:
    return {"ok": True, "body": body}


def main() -> None:
    serve(app, 7199)


if __name__ == "__main__":
    main()
