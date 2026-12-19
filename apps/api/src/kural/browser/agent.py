"""browser-use task runner wrapped so 1.0 API changes stay isolated."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from kural.config import get_settings


class BrowserTaskResult(BaseModel):
    final_text: str = ""
    visited_urls: list[str] = Field(default_factory=list)
    extracted: list[dict[str, Any]] = Field(default_factory=list)


async def run_browser_task(
    goal: str, start_url: str | None = None, max_steps: int = 15
) -> BrowserTaskResult:
    settings = get_settings()
    if settings.fake_browser:
        return BrowserTaskResult(
            final_text=f"fake browser task: {goal}",
            visited_urls=[start_url] if start_url else [],
            extracted=[{"goal": goal}],
        )
    try:
        return await _run_browser_use(goal, start_url, max_steps)
    except Exception as exc:
        return BrowserTaskResult(
            final_text=f"browser task failed: {exc}", visited_urls=[], extracted=[]
        )


async def _run_browser_use(goal: str, start_url: str | None, max_steps: int) -> BrowserTaskResult:
    settings = get_settings()
    from browser_use import Agent, ChatOpenAI

    llm = ChatOpenAI(
        model=settings.model_chat,
        api_key=settings.deepseek_api_key.get_secret_value() or "missing",
        base_url=settings.deepseek_base_url,
    )
    task = goal if not start_url else f"Open {start_url}. {goal}"
    agent = _make_agent(Agent, task, llm, settings.browser_cdp_url, max_steps)
    history = await agent.run()
    final_text = ""
    visited: list[str] = []
    extracted: list[dict[str, Any]] = []
    if hasattr(history, "final_result"):
        final_text = str(history.final_result() or "")
    elif hasattr(history, "final_text"):
        final_text = str(history.final_text or "")
    else:
        final_text = str(history)
    urls = getattr(history, "urls", None) or getattr(history, "visited_urls", None) or []
    if callable(urls):
        urls = urls()
    visited = [str(item) for item in urls]
    extracted_attr = getattr(history, "extracted_content", None)
    if callable(extracted_attr):
        extracted_attr = extracted_attr()
    if isinstance(extracted_attr, list):
        extracted = [{"text": str(item)} for item in extracted_attr]
    return BrowserTaskResult(final_text=final_text, visited_urls=visited, extracted=extracted)


def _make_agent(agent_cls: Any, task: str, llm: Any, cdp_url: str, max_steps: int) -> Any:
    try:
        from browser_use import Browser

        browser = Browser(cdp_url=cdp_url)
        return agent_cls(task=task, llm=llm, browser=browser, max_steps=max_steps)
    except TypeError:
        try:
            return agent_cls(task=task, llm=llm, max_steps=max_steps)
        except TypeError:
            return agent_cls(task, llm=llm)
