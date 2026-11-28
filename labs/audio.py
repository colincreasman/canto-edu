"""Audio and terminal helpers shared by the labs (macOS `say` / `afplay`, both optional)."""

import os
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

VOICE = "Sinji"
LABS_DIR = Path(__file__).resolve().parent
DATA_DIR = LABS_DIR / "data"
STATE_DIR = Path(os.environ.get("CANTO_EDU_HOME", Path.home() / ".canto-edu"))


def state_dir():
    """Where your private progress and family log live; CANTO_EDU_HOME overrides ~/.canto-edu (read at call time)."""
    return Path(os.environ.get("CANTO_EDU_HOME", Path.home() / ".canto-edu"))


def have_say():
    return shutil.which("say") is not None


def have_afplay():
    return shutil.which("afplay") is not None


def say(text, wait=True):
    """Speak Cantonese text (characters) with the Sinji voice. Returns True if spoken."""
    if not have_say():
        print("(no `say` command here: audio needs macOS; skipping speech)")
        return False
    try:
        proc = subprocess.Popen(["say", "-v", VOICE, text])
        if wait:
            proc.wait()
        return True
    except OSError as err:
        print(f"(could not run say: {err})")
        return False


def play(path):
    """Play a WAV file with afplay. Returns True if played."""
    if not have_afplay():
        print(f"(no `afplay` command here: open {path} in any audio player)")
        return False
    subprocess.run(["afplay", str(path)], check=False)
    return True


def play_samples(write_wav, *args):
    """Write a temporary WAV via ``write_wav(path, *args)`` and play it."""
    if not have_afplay():
        print("(no `afplay` command here: use -o FILE.wav and open it in an audio player)")
        return False
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "lab.wav"
        write_wav(path, *args)
        return play(path)


def interactive(allow_stdin=False):
    """Interactive labs need a terminal (or an explicit --stdin) so they never hang."""
    if sys.stdin.isatty() or allow_stdin:
        return True
    print("This lab is interactive and needs a terminal. Run it directly in your shell "
          "(or pass --stdin to read answers from a pipe).")
    return False


def ask(prompt=""):
    """input() that returns None at end of input instead of raising."""
    try:
        return input(prompt)
    except (EOFError, KeyboardInterrupt):
        print()
        return None


def display_width(text):
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 0 if unicodedata.combining(ch) else 1
               for ch in text)


def pad(text, width):
    return text + " " * max(0, width - display_width(text))


def table(rows, header=None, gap="  "):
    """Format rows of strings as an aligned, width-aware text table."""
    all_rows = ([header] if header else []) + list(rows)
    widths = [max(display_width(str(r[i])) for r in all_rows) for i in range(len(all_rows[0]))]
    lines = []
    for index, row in enumerate(all_rows):
        lines.append(gap.join(pad(str(cell), widths[i]) for i, cell in enumerate(row)).rstrip())
        if header and index == 0:
            lines.append(gap.join("-" * w for w in widths))
    return "\n".join(lines)
