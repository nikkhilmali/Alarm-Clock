# ⏰ alarmclock

A small, dependency-free command-line alarm clock written in Python (3.8+).
Set alarms (one-shot or recurring), run countdown timers, and have them fire
with a sound — all from the terminal.

```
$ alarm add 07:30 -l "Wake up"
Added [69e0f944] 07:30  on   (once)  Wake up

$ alarm add 09:00 -l "Standup" -r weekdays
Added [80a3148e] 09:00  on   (mon,tue,wed,thu,fri)  Standup

$ alarm run
Watching 2 alarm(s). Polling every 15s. Ctrl-C to stop.

  ⏰  07:30  —  Wake up
    [s]nooze 5m  /  [enter] dismiss:
```

## Install

No third-party dependencies. Standard library only.

```bash
git clone <repo-url>
cd alarm-clock
pip install -e .        # installs the `alarm` command
# or just run it in place:
python -m alarmclock --help
```

## Usage

| Command | Description |
|---|---|
| `alarm add HH:MM [-l LABEL] [-r REPEAT]` | Add an alarm. `REPEAT` is `daily`, `weekdays`, `weekends`, or `mon,tue,...` |
| `alarm list` | List all alarms with their ids. |
| `alarm remove ID` | Delete an alarm. |
| `alarm enable ID [--disable]` | Enable or disable an alarm without deleting it. |
| `alarm timer DURATION [-l LABEL]` | Foreground countdown, e.g. `10m`, `1h30m`, `90s`. |
| `alarm run [--interval N] [--sound FILE] [--no-snooze]` | Watch alarms and fire them. |

### Why a separate `run` command?

A CLI process exits as soon as it prints. An alarm set in one invocation can't
fire on its own — *something* has to stay alive and watch the clock. Rather than
hiding a background daemon, this tool keeps the model explicit and simple:

- `add` / `list` / `remove` / `enable` just edit a JSON file and exit.
- `run` is the long-lived watcher. It polls the store every `--interval` seconds,
  reloading on each tick so alarms you add in another terminal are picked up live.

You typically leave `alarm run` going in a terminal tab, a `tmux` pane, or a
`systemd --user` / launchd service.

### Sound

When an alarm fires it tries, in order: a platform audio player for a given
`--sound` file (`afplay` on macOS, `aplay`/`paplay`/`ffplay` on Linux,
PowerShell on Windows), then `winsound` beeps on Windows, then a repeated
terminal bell (`\a`). The bell always works, even on a headless box, so the
tool never hard-fails for lack of audio.

## Data

Alarms live in a single JSON file at `~/.alarmclock/alarms.json`
(override the directory with `$ALARMCLOCK_HOME`, or the file with `--store`).
No database. Writes are atomic (temp file + rename).

## How this was built

The task was open-ended ("decide what to build"), so before coding I refined the
requirements and design:

1. **Core value:** fire a message + sound at a chosen time. Everything else is
   convenience around that.
2. **Process model** was the key design tension: a CLI exits immediately, so I
   split *editing* (instant, stateless commands over a JSON file) from *firing*
   (an explicit `run` watcher). This is honest about how it works and trivial to
   reason about and test.
3. **Scope chosen for the time:** one-shot + recurring (weekday) alarms, enable/
   disable, snooze, a foreground timer, and cross-platform sound with fallback.
4. **No dependencies / stdlib only** so it runs anywhere Python does and needs no
   setup to evaluate. `argparse` for the CLI, `dataclasses` for the model,
   `json` for storage.
5. **Tested the logic, not the clock:** parsing, matching, dedup, and persistence
   are unit-tested by injecting `datetime` values and temp paths, so tests are
   fast and deterministic (no sleeping, no audio).

## Tests

```bash
pip install pytest
pytest -q
```

## Project layout

```
alarmclock/
  model.py    # Alarm dataclass, AlarmStore (JSON), parsers (time/repeat/duration)
  sound.py    # cross-platform playback with terminal-bell fallback
  cli.py      # argparse subcommands + the run/timer loops
  __main__.py # python -m alarmclock
tests/
  test_model.py
```

## License

MIT
