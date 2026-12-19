"""Autofill respects pillar balance, daily limits, and IST default slots."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from kural.calendar.service import IST, autofill_plan, default_slots

IST_ZONE = ZoneInfo("Asia/Kolkata")


def test_default_slots_are_ist() -> None:
    now = datetime(2026, 12, 21, 8, 0, tzinfo=IST_ZONE)  # Monday
    ig = default_slots("instagram", days=2, now=now)
    assert ig
    assert all(slot.tzinfo == IST or slot.tzinfo == IST_ZONE for slot in ig)
    hours = {(slot.hour, slot.minute) for slot in ig}
    assert (19, 0) in hours or (13, 0) in hours
    li = default_slots("linkedin", days=7, now=now)
    assert all(slot.weekday() in {1, 2, 3} for slot in li)
    assert all(slot.hour in {8, 12} for slot in li)


def test_autofill_pillar_and_daily_limits() -> None:
    week_start = datetime(2026, 12, 21, 0, 0, tzinfo=IST)
    assets = (
        [{"id": f"r{i}", "kind": "reel", "pillar": "backend"} for i in range(4)]
        + [{"id": f"x{i}", "kind": "thread", "pillar": "dsa"} for i in range(5)]
        + [
            {"id": "c1", "kind": "carousel", "pillar": "backend"},
            {"id": "c2", "kind": "carousel", "pillar": "backend"},
            {"id": "c3", "kind": "carousel", "pillar": "backend"},
        ]
    )
    slots = {
        "instagram": default_slots("instagram", 7, week_start),
        "x": default_slots("x", 7, week_start),
    }
    plan = autofill_plan(assets, [], week_start, slots)
    backend_ig = [
        item for item in plan if item["pillar"] == "backend" and item["platform"] == "instagram"
    ]
    assert len(backend_ig) <= 2
    reels_by_day: dict[str, int] = {}
    x_by_day: dict[str, int] = {}
    for item in plan:
        day = item["at"].date().isoformat()
        if item["format"] == "reel":
            reels_by_day[day] = reels_by_day.get(day, 0) + 1
        if item["platform"] == "x":
            x_by_day[day] = x_by_day.get(day, 0) + 1
    assert all(count <= 1 for count in reels_by_day.values())
    assert all(count <= 2 for count in x_by_day.values())
    assert all(item["at"].tzinfo is not None for item in plan)
