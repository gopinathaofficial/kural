"""Scripted copilot turn creates a carousel project and schedules next Tuesday 19:00 IST."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from kural.copilot.agent import run_turn
from kural.copilot.timeparse import parse_when
from kural.copilot.tools import MemoryStudio

IST = ZoneInfo("Asia/Kolkata")


@pytest.mark.asyncio
async def test_copilot_carousel_schedule(monkeypatch: pytest.MonkeyPatch) -> None:
    frozen = datetime(2026, 12, 16, 10, 0, tzinfo=IST)  # Wednesday
    monkeypatch.setattr("kural.copilot.timeparse.datetime", datetime)
    expected = parse_when("next Tuesday 7pm IST", now=frozen)
    memory = MemoryStudio()
    events = []
    async for item in run_turn(
        "create a carousel about CAP theorem and schedule it for next Tuesday 7pm IST",
        memory=memory,
    ):
        events.append(item)
    names = [item["name"] for item in events if item.get("event") == "tool_call"]
    assert names == ["create_project", "generate_pack", "schedule_asset"]
    create_args = next(item["args"] for item in events if item.get("name") == "create_project")
    assert create_args["formats"] == ["carousel"]
    schedule_call = next(
        item
        for item in events
        if item.get("event") == "tool_call" and item.get("name") == "schedule_asset"
    )
    scheduled = datetime.fromisoformat(schedule_call["args"]["at_iso"])
    assert scheduled.tzinfo is not None
    local = scheduled.astimezone(IST)
    assert local.weekday() == 1
    assert local.hour == 19
    assert local.minute == 0
    del expected
    assert memory.calls[0][0] == "create_project"
