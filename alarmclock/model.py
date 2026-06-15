"""Alarm data model and JSON-backed persistence."""

from __future__ import annotations

import json
import os
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from pathlib import Path

WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def default_store_path() -> Path:
    """Return the path to the alarms file, honoring $ALARMCLOCK_HOME."""
    base = os.environ.get("ALARMCLOCK_HOME")
    root = Path(base) if base else Path.home() / ".alarmclock"
    root.mkdir(parents=True, exist_ok=True)
    return root / "alarms.json"


@dataclass
class Alarm:
    """A single alarm.

    time:    "HH:MM" wall-clock time the alarm should fire at.
    label:   human-friendly message shown when it fires.
    repeat:  list of weekday abbreviations (e.g. ["mon","wed"]). Empty == one-shot.
    enabled: whether the alarm is active.
    id:      stable identifier.
    last_fired: ISO date string of the last day this alarm fired (dedup guard).
    """

    time: str
    label: str = "Alarm"
    repeat: list[str] = field(default_factory=list)
    enabled: bool = True
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    last_fired: str | None = None

    def is_oneshot(self) -> bool:
        return not self.repeat

    def matches(self, now: datetime) -> bool:
        """True if this alarm should fire at `now` (minute resolution)."""
        if not self.enabled:
            return False
        if self.time != now.strftime("%H:%M"):
            return False
        today = now.strftime("%Y-%m-%d")
        if self.last_fired == today:
            return False
        if self.is_oneshot():
            return True
        return WEEKDAYS[now.weekday()] in self.repeat

    def describe(self) -> str:
        state = "on " if self.enabled else "off"
        when = "once" if self.is_oneshot() else ",".join(self.repeat)
        return f"[{self.id}] {self.time}  {state}  ({when})  {self.label}"


class AlarmStore:
    """Loads/saves a list of alarms to a JSON file atomically."""

    def __init__(self, path: Path | None = None):
        self.path = path or default_store_path()
        self.alarms: list[Alarm] = []
        self.load()

    def load(self) -> None:
        if self.path.exists():
            raw = json.loads(self.path.read_text() or "[]")
            self.alarms = [Alarm(**a) for a in raw]
        else:
            self.alarms = []

    def save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps([asdict(a) for a in self.alarms], indent=2))
        tmp.replace(self.path)

    def add(self, alarm: Alarm) -> Alarm:
        self.alarms.append(alarm)
        self.save()
        return alarm

    def remove(self, alarm_id: str) -> bool:
        before = len(self.alarms)
        self.alarms = [a for a in self.alarms if a.id != alarm_id]
        changed = len(self.alarms) != before
        if changed:
            self.save()
        return changed

    def get(self, alarm_id: str) -> Alarm | None:
        return next((a for a in self.alarms if a.id == alarm_id), None)

    def toggle(self, alarm_id: str, enabled: bool) -> bool:
        a = self.get(alarm_id)
        if a is None:
            return False
        a.enabled = enabled
        self.save()
        return True


def parse_repeat(value: str | None) -> list[str]:
    """Parse a --repeat value into a normalized weekday list.

    Accepts: "mon,tue", "daily", "weekdays", "weekends".
    """
    if not value:
        return []
    value = value.strip().lower()
    if value == "daily":
        return list(WEEKDAYS)
    if value == "weekdays":
        return WEEKDAYS[:5]
    if value == "weekends":
        return WEEKDAYS[5:]
    days = [d.strip()[:3] for d in value.split(",") if d.strip()]
    bad = [d for d in days if d not in WEEKDAYS]
    if bad:
        raise ValueError(f"Unknown weekday(s): {', '.join(bad)}")
    # preserve canonical order, dedupe
    return [d for d in WEEKDAYS if d in days]


def parse_time(value: str) -> str:
    """Validate and normalize an HH:MM time string."""
    try:
        dt = datetime.strptime(value.strip(), "%H:%M")
    except ValueError:
        raise ValueError(f"Invalid time '{value}'. Use HH:MM (24-hour), e.g. 07:30.")
    return dt.strftime("%H:%M")


def parse_duration(value: str) -> timedelta:
    """Parse a compact duration like '10m', '1h30m', '90s', '2h'."""
    import re

    value = value.strip().lower()
    if not value:
        raise ValueError("Empty duration.")
    matches = re.findall(r"(\d+)\s*([hms])", value)
    if not matches:
        # bare number -> minutes
        if value.isdigit():
            return timedelta(minutes=int(value))
        raise ValueError(f"Invalid duration '{value}'. Use forms like 10m, 1h30m, 90s.")
    total = timedelta()
    for amount, unit in matches:
        n = int(amount)
        total += timedelta(hours=n) if unit == "h" else timedelta(minutes=n) if unit == "m" else timedelta(seconds=n)
    return total
