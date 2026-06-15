"""Tests for the alarm clock core logic (no audio, no sleeping)."""

import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from alarmclock.model import (  # noqa: E402
    Alarm,
    AlarmStore,
    parse_duration,
    parse_repeat,
    parse_time,
)


def test_parse_time_ok():
    assert parse_time("7:30") == "07:30"
    assert parse_time(" 23:05 ") == "23:05"


def test_parse_time_bad():
    with pytest.raises(ValueError):
        parse_time("25:00")
    with pytest.raises(ValueError):
        parse_time("noon")


def test_parse_repeat_keywords():
    assert parse_repeat("daily") == ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
    assert parse_repeat("weekdays") == ["mon", "tue", "wed", "thu", "fri"]
    assert parse_repeat("weekends") == ["sat", "sun"]
    assert parse_repeat(None) == []


def test_parse_repeat_list_normalizes_order_and_dedupes():
    assert parse_repeat("wed,mon,mon") == ["mon", "wed"]


def test_parse_repeat_bad():
    with pytest.raises(ValueError):
        parse_repeat("funday")


def test_parse_duration():
    assert parse_duration("10m").total_seconds() == 600
    assert parse_duration("1h30m").total_seconds() == 5400
    assert parse_duration("90s").total_seconds() == 90
    assert parse_duration("5").total_seconds() == 300  # bare == minutes


def test_parse_duration_bad():
    with pytest.raises(ValueError):
        parse_duration("soon")


def test_oneshot_matches_at_exact_minute():
    a = Alarm(time="07:30")
    now = datetime(2026, 6, 13, 7, 30)
    assert a.matches(now)
    assert not a.matches(now.replace(minute=31))


def test_disabled_never_matches():
    a = Alarm(time="07:30", enabled=False)
    assert not a.matches(datetime(2026, 6, 13, 7, 30))


def test_last_fired_dedup():
    a = Alarm(time="07:30", last_fired="2026-06-13")
    assert not a.matches(datetime(2026, 6, 13, 7, 30))
    assert a.matches(datetime(2026, 6, 14, 7, 30))


def test_repeat_only_on_matching_weekday():
    # 2026-06-13 is a Saturday; 2026-06-15 is a Monday.
    a = Alarm(time="06:00", repeat=["mon"])
    assert not a.matches(datetime(2026, 6, 13, 6, 0))
    assert a.matches(datetime(2026, 6, 15, 6, 0))


def test_store_roundtrip(tmp_path):
    p = tmp_path / "alarms.json"
    s = AlarmStore(p)
    s.add(Alarm(time="07:30", label="Wake up"))
    s.add(Alarm(time="08:00", label="Standup", repeat=["mon", "tue"]))
    assert len(s.alarms) == 2

    s2 = AlarmStore(p)  # reload from disk
    assert len(s2.alarms) == 2
    assert {a.label for a in s2.alarms} == {"Wake up", "Standup"}


def test_store_remove_and_toggle(tmp_path):
    s = AlarmStore(tmp_path / "alarms.json")
    a = s.add(Alarm(time="09:00"))
    assert s.toggle(a.id, enabled=False)
    assert s.get(a.id).enabled is False
    assert s.remove(a.id)
    assert not s.remove(a.id)  # already gone
