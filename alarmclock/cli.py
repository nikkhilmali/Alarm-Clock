"""Command-line interface for the alarm clock."""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime

from . import sound
from .model import (
    Alarm,
    AlarmStore,
    parse_duration,
    parse_repeat,
    parse_time,
)


def _fire(alarm: Alarm, sound_file: str | None, interactive: bool, store: AlarmStore | None) -> None:
    """Handle an alarm firing: announce, play sound, optional snooze."""
    now = datetime.now()
    print(f"\n  ⏰  {now.strftime('%H:%M')}  —  {alarm.label}")
    sound.play(sound_file)

    if interactive and sys.stdin.isatty():
        try:
            ans = input("    [s]nooze 5m  /  [enter] dismiss: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            ans = ""
        if ans.startswith("s") and store is not None:
            snooze_min = 5
            target = (now.replace(second=0, microsecond=0))
            new_time = (target.hour * 60 + target.minute + snooze_min)
            hh, mm = divmod(new_time % (24 * 60), 60)
            snoozed = Alarm(time=f"{hh:02d}:{mm:02d}", label=f"{alarm.label} (snoozed)")
            store.add(snoozed)
            print(f"    Snoozed until {snoozed.time}.")


def cmd_add(args, store: AlarmStore) -> int:
    t = parse_time(args.time)
    repeat = parse_repeat(args.repeat)
    alarm = store.add(Alarm(time=t, label=args.label, repeat=repeat))
    print(f"Added {alarm.describe()}")
    return 0


def cmd_list(args, store: AlarmStore) -> int:
    if not store.alarms:
        print("No alarms set.")
        return 0
    for a in sorted(store.alarms, key=lambda x: x.time):
        print(a.describe())
    return 0


def cmd_remove(args, store: AlarmStore) -> int:
    if store.remove(args.id):
        print(f"Removed {args.id}.")
        return 0
    print(f"No alarm with id {args.id}.", file=sys.stderr)
    return 1


def cmd_enable(args, store: AlarmStore) -> int:
    ok = store.toggle(args.id, enabled=not args.disable)
    if ok:
        print(f"{'Disabled' if args.disable else 'Enabled'} {args.id}.")
        return 0
    print(f"No alarm with id {args.id}.", file=sys.stderr)
    return 1


def cmd_timer(args, store: AlarmStore) -> int:
    delta = parse_duration(args.duration)
    total = int(delta.total_seconds())
    if total <= 0:
        print("Duration must be positive.", file=sys.stderr)
        return 1
    label = args.label or f"Timer ({args.duration})"
    print(f"Timer set for {args.duration}. Ctrl-C to cancel.")
    try:
        remaining = total
        while remaining > 0:
            mm, ss = divmod(remaining, 60)
            hh, mm = divmod(mm, 60)
            sys.stdout.write(f"\r  {hh:02d}:{mm:02d}:{ss:02d} remaining ")
            sys.stdout.flush()
            time.sleep(1)
            remaining -= 1
        sys.stdout.write("\r" + " " * 40 + "\r")
    except KeyboardInterrupt:
        print("\nTimer cancelled.")
        return 130
    _fire(Alarm(time="", label=label), args.sound, interactive=False, store=None)
    return 0


def cmd_run(args, store: AlarmStore) -> int:
    print(f"Watching {len(store.alarms)} alarm(s). Polling every {args.interval}s. Ctrl-C to stop.")
    try:
        while True:
            store.load()  # pick up edits made by other invocations
            now = datetime.now()
            for alarm in store.alarms:
                if alarm.matches(now):
                    alarm.last_fired = now.strftime("%Y-%m-%d")
                    if alarm.is_oneshot():
                        alarm.enabled = False
                    store.save()
                    _fire(alarm, args.sound, interactive=not args.no_snooze, store=store)
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nStopped.")
        return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="alarm", description="A simple CLI alarm clock.")
    p.add_argument("--store", help="Path to alarms JSON file (overrides default).")
    sub = p.add_subparsers(dest="command", required=True)

    a = sub.add_parser("add", help="Add an alarm.")
    a.add_argument("time", help="Time in HH:MM (24-hour), e.g. 07:30.")
    a.add_argument("-l", "--label", default="Alarm", help="Alarm message.")
    a.add_argument("-r", "--repeat", help="daily | weekdays | weekends | mon,tue,...")
    a.set_defaults(func=cmd_add)

    l = sub.add_parser("list", help="List all alarms.")
    l.set_defaults(func=cmd_list)

    r = sub.add_parser("remove", help="Remove an alarm by id.")
    r.add_argument("id")
    r.set_defaults(func=cmd_remove)

    e = sub.add_parser("enable", help="Enable or disable an alarm.")
    e.add_argument("id")
    e.add_argument("--disable", action="store_true", help="Disable instead of enable.")
    e.set_defaults(func=cmd_enable)

    t = sub.add_parser("timer", help="Run a one-shot countdown timer in the foreground.")
    t.add_argument("duration", help="e.g. 10m, 1h30m, 90s.")
    t.add_argument("-l", "--label", help="Timer message.")
    t.add_argument("--sound", help="Path to a sound file to play.")
    t.set_defaults(func=cmd_timer)

    rn = sub.add_parser("run", help="Watch alarms and fire them (foreground daemon).")
    rn.add_argument("--interval", type=int, default=15, help="Poll interval seconds (default 15).")
    rn.add_argument("--sound", help="Path to a sound file to play when alarms fire.")
    rn.add_argument("--no-snooze", action="store_true", help="Do not prompt for snooze.")
    rn.set_defaults(func=cmd_run)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    from pathlib import Path

    store = AlarmStore(Path(args.store) if args.store else None)
    try:
        return args.func(args, store)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
