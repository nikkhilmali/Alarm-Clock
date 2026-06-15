"""Cross-platform alarm sound with graceful fallback.

Strategy, in order:
  1. Platform audio player if a sound file is given (afplay/aplay/PowerShell).
  2. winsound beep on Windows.
  3. Repeated terminal bell (\\a) — always works, even headless.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import time


def _player_cmd(path: str) -> list[str] | None:
    if sys.platform == "darwin" and shutil.which("afplay"):
        return ["afplay", path]
    if sys.platform.startswith("linux"):
        if shutil.which("aplay"):
            return ["aplay", "-q", path]
        if shutil.which("paplay"):
            return ["paplay", path]
        if shutil.which("ffplay"):
            return ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", path]
    if sys.platform == "win32":
        return [
            "powershell",
            "-c",
            f"(New-Object Media.SoundPlayer '{path}').PlaySync();",
        ]
    return None


def play(sound_file: str | None = None, repeats: int = 8, gap: float = 0.4) -> None:
    """Play the alarm sound. Falls back to terminal bells."""
    if sound_file:
        cmd = _player_cmd(sound_file)
        if cmd:
            try:
                subprocess.run(cmd, check=False)
                return
            except Exception:
                pass  # fall through to bell

    if sys.platform == "win32":
        try:
            import winsound

            for _ in range(repeats):
                winsound.Beep(880, 250)
                time.sleep(gap)
            return
        except Exception:
            pass

    # Universal fallback: terminal bell.
    for _ in range(repeats):
        sys.stdout.write("\a")
        sys.stdout.flush()
        time.sleep(gap)
