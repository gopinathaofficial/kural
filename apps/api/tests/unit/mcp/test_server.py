"""MCP server lists the studio tools."""

from kural.copilot.tools import TOOL_NAMES
from kural.mcp.server import build_server, list_tool_names


def test_mcp_lists_every_tool() -> None:
    names = list_tool_names()
    assert len(names) == 15
    assert names == TOOL_NAMES
    server = build_server()
    manager = getattr(server, "_tool_manager", None)
    if manager is not None:
        listed = list(getattr(manager, "_tools", {}) or {})
        if listed:
            assert len(listed) == 15
            assert set(listed) == set(TOOL_NAMES)
