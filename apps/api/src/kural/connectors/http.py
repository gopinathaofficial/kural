"""Shared httpx client with 15s timeout and retries on 429/5xx."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

TIMEOUT_S = 15.0
USER_AGENT = "kural/0.2 by gopinath"


class RetryableHTTPError(Exception):
    def __init__(self, response: httpx.Response) -> None:
        self.response = response
        super().__init__(f"HTTP {response.status_code} for {response.request.url}")


def _retryable(exc: BaseException) -> bool:
    if isinstance(exc, RetryableHTTPError):
        return True
    return isinstance(exc, (httpx.TimeoutException, httpx.TransportError))


def _wait_retry_after(retry_state: Any) -> float:
    exc = retry_state.outcome.exception() if retry_state.outcome else None
    if isinstance(exc, RetryableHTTPError):
        header = exc.response.headers.get("Retry-After")
        if header:
            try:
                return min(float(header), 30.0)
            except ValueError:
                pass
    return float(wait_exponential(multiplier=0.4, min=0.4, max=8)(retry_state))


@retry(
    retry=retry_if_exception(_retryable),
    stop=stop_after_attempt(3),
    wait=_wait_retry_after,
    reraise=True,
)
async def request(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    **kwargs: Any,
) -> httpx.Response:
    response = await client.request(method, url, **kwargs)
    if response.status_code == 429 or response.status_code >= 500:
        raise RetryableHTTPError(response)
    response.raise_for_status()
    return response


def new_client(*, headers: dict[str, str] | None = None) -> httpx.AsyncClient:
    merged = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        merged.update(headers)
    return httpx.AsyncClient(timeout=TIMEOUT_S, headers=merged, follow_redirects=True)


async def get_json(client: httpx.AsyncClient, url: str, **kwargs: Any) -> Any:
    response = await request(client, "GET", url, **kwargs)
    return response.json()


async def get_text(client: httpx.AsyncClient, url: str, **kwargs: Any) -> str:
    response = await request(client, "GET", url, **kwargs)
    return response.text


async def sleep_retry_after(response: httpx.Response) -> None:
    header = response.headers.get("Retry-After")
    delay = 1.0
    if header:
        try:
            delay = min(float(header), 30.0)
        except ValueError:
            delay = 1.0
    await asyncio.sleep(delay)
