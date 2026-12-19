"""MCP stdio server exposing the same 13 copilot tools."""

# mypy: disable-error-code=untyped-decorator

from __future__ import annotations

import asyncio
import importlib
from typing import Any

from kural.copilot.tools import TOOL_NAMES, dispatch


def _load_mcp_server() -> Any:
    for module_name, attr in (
        ("mcp.server.mcpserver", "MCPServer"),
        ("mcp.server.fastmcp", "FastMCP"),
    ):
        try:
            module = importlib.import_module(module_name)
        except Exception:
            continue
        server = getattr(module, attr, None)
        if server is not None:
            return server
    return None


FastMCP: Any = _load_mcp_server()


def build_server() -> Any:
    if FastMCP is None:
        raise RuntimeError("mcp SDK is not installed")
    mcp = FastMCP("kural")

    @mcp.tool()
    def search_ideas(q: str) -> Any:
        return asyncio.run(dispatch("search_ideas", {"q": q}))

    @mcp.tool()
    def create_project(
        title: str, pillar: str = "", formats: list[str] | None = None, source: str = ""
    ) -> Any:
        return asyncio.run(
            dispatch(
                "create_project",
                {"title": title, "pillar": pillar, "formats": formats or [], "source": source},
            )
        )

    @mcp.tool()
    def run_research(topic: str) -> Any:
        return asyncio.run(dispatch("run_research", {"topic": topic}))

    @mcp.tool()
    def generate_pack(project_id: str, formats: list[str] | None = None) -> Any:
        return asyncio.run(
            dispatch("generate_pack", {"project_id": project_id, "formats": formats or []})
        )

    @mcp.tool()
    def list_assets(project_id: str) -> Any:
        return asyncio.run(dispatch("list_assets", {"project_id": project_id}))

    @mcp.tool()
    def render_asset(asset_id: str) -> Any:
        return asyncio.run(dispatch("render_asset", {"asset_id": asset_id}))

    @mcp.tool()
    def schedule_asset(asset_id: str, platform: str, format: str, at_iso: str) -> Any:
        return asyncio.run(
            dispatch(
                "schedule_asset",
                {
                    "asset_id": asset_id,
                    "platform": platform,
                    "format": format,
                    "at_iso": at_iso,
                },
            )
        )

    @mcp.tool()
    def suggest_slots(platform: str) -> Any:
        return asyncio.run(dispatch("suggest_slots", {"platform": platform}))

    @mcp.tool()
    def publish_dry_run(post_id: str) -> Any:
        return asyncio.run(dispatch("publish_dry_run", {"post_id": post_id}))

    @mcp.tool()
    def search_media(q: str) -> Any:
        return asyncio.run(dispatch("search_media", {"q": q}))

    @mcp.tool()
    def kb_search(q: str) -> Any:
        return asyncio.run(dispatch("kb_search", {"q": q}))

    @mcp.tool()
    def get_analytics_overview(range: str = "28d") -> Any:
        return asyncio.run(dispatch("get_analytics_overview", {"range": range}))

    @mcp.tool()
    def draft_reply(comment_id: str) -> Any:
        return asyncio.run(dispatch("draft_reply", {"comment_id": comment_id}))

    return mcp


def list_tool_names() -> list[str]:
    return list(TOOL_NAMES)


def main() -> None:
    server = build_server()
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
