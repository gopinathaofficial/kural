"""MCP server lists the 13 studio tools."""

from kural.copilot.tools import TOOL_NAMES
from kural.mcp.server import build_server, list_tool_names


def test_mcp_lists_thirteen_tools() -> None:
    names = list_tool_names()
    assert len(names) == 13
    assert names == TOOL_NAMES
    server = build_server()
    manager = getattr(server, "_tool_manager", None)
    if manager is not None:
        listed = list(getattr(manager, "_tools", {}) or {})
        if listed:
            assert len(listed) == 13
            assert set(listed) == set(TOOL_NAMES)
