"""What your assistants read from your brain: a private log on this computer.

Each time an assistant uses the memory server, one line is added to ``access.jsonl`` in this
computer's cache folder (never a synced one, and readable only by you): when, which assistant,
which tool, what it asked for, and the codes and titles of the items it was shown. The text of
your notes is never copied into it. ``brainplug log`` shows it, ``brainplug log --clear``
deletes it, and ``brainplug mcp --no-log`` (or ``BRAINPLUG_NO_LOG=1``) turns it off.
"""

from __future__ import annotations

import json
import os
import sys
import threading
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable

MAX_BYTES = 2_000_000  # past this, the older half of the log is dropped
FILE = "access.jsonl"


def cache_dir() -> Path:
    """Brainplug's folder in this computer's cache folder: never a synced one."""
    if os.environ.get("BRAINPLUG_CACHE"):
        return Path(os.environ["BRAINPLUG_CACHE"]).expanduser()
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Caches"
    elif os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return base / "brainplug"


def private_dir(folder: Path) -> Path:
    """Create the folder, readable only by you (on Windows your profile folder already is)."""
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    if os.name != "nt":
        try:
            os.chmod(folder, 0o700)
        except OSError:
            pass
    if sys.platform == "darwin":
        try:
            (folder / ".metadata_never_index").touch()  # keep it out of Spotlight
        except OSError:
            pass
    return folder


def log_path() -> Path:
    return cache_dir() / FILE


def _short(value, limit: int = 160) -> str | int | bool | list:
    if isinstance(value, (bool, int)):
        return value
    if isinstance(value, list):
        return [_short(v, 60) for v in value[:10]]
    text = " ".join(str(value).split())
    return text[:limit] + ("…" if len(text) > limit else "")


class AccessLog:
    """Appends one line per tool call. Never raises: a log must not stop an answer."""

    def __init__(self, path: Path | None = None, client: str = "", brain: str = ""):
        self.path = Path(path) if path else log_path()
        self.client = " ".join(str(client).split())[:60]
        self.brain = brain
        self.lock = threading.Lock()

    def record(self, tool: str, asked: dict, items: list[tuple[str, str]]) -> None:
        entry = {"at": datetime.now().astimezone().isoformat(timespec="seconds"), "client": self.client,
                 "brain": self.brain, "tool": tool,
                 "asked": {k: _short(v) for k, v in asked.items() if v not in ("", None, [], False)},
                 "items": [[code, _short(title, 80)] for code, title in items[:30]]}
        line = json.dumps(entry, ensure_ascii=False) + "\n"
        try:
            with self.lock:
                private_dir(self.path.parent)
                fd = os.open(self.path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
                with os.fdopen(fd, "a", encoding="utf-8") as fh:
                    fh.write(line)
                if self.path.stat().st_size > MAX_BYTES:
                    self._trim()
        except OSError:
            pass

    def _trim(self) -> None:
        lines = self.path.read_text(encoding="utf-8", errors="ignore").splitlines(keepends=True)
        tmp = self.path.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.writelines(lines[len(lines) // 2:])
        os.replace(tmp, self.path)


def entries(path: Path | None = None, brain: str = "") -> list[dict]:
    """Every line of the log, oldest first (only those for one brain, when it is given)."""
    path = Path(path) if path else log_path()
    out = []
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return []
    for line in text.splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and (not brain or entry.get("brain") == brain):
            out.append(entry)
    return out


def _when(entry: dict) -> datetime | None:
    try:
        when = datetime.fromisoformat(str(entry.get("at")))
    except ValueError:
        return None
    return when if when.tzinfo else when.astimezone()  # a line written by hand: this computer's time


def describe(entry: dict) -> str:
    """One line a person can read: when, who, what was asked, what was shown."""
    when = _when(entry)
    asked = entry.get("asked") or {}
    what = entry.get("tool", "?")
    main = asked.get("query") or asked.get("item") or asked.get("topic") or asked.get("text") or ""
    if main:
        what += f' "{main}"' if what != "read" else f" {main}"
    more = [f"{k} {v}" for k, v in asked.items() if k not in ("query", "item", "topic", "text") and k != "max_chars"]
    if more:
        what += f" ({', '.join(more)})"
    items = entry.get("items") or []
    shown = ""
    if items:
        names = [t or f"#{c}" for c, t in items[:3]]
        shown = f"  → {len(items)} item{'s' if len(items) != 1 else ''}: " + " · ".join(names) + (" …" if len(items) > 3 else "")
    stamp = when.strftime("%Y-%m-%d %H:%M") if when else "?"
    return f"{stamp}  {entry.get('client') or 'an assistant'}  {what}{shown}"


def summary(brain: str = "", days: int = 7, path: Path | None = None) -> str:
    """A sentence for `brainplug doctor`: how often assistants used this brain lately, and which."""
    since = datetime.now().astimezone() - timedelta(days=days)
    recent = [e for e in entries(path, brain) if (_when(e) or since) > since]
    if not recent:
        return f"No assistant has used your brain in the last {days} days."
    who = Counter(e.get("client") or "an assistant" for e in recent)
    return (f"Your assistants used your brain {len(recent)} time{'s' if len(recent) != 1 else ''} in the last {days} days ("
            + ", ".join(f"{k} {v}" for k, v in who.most_common()) + "). See what they read with: brainplug log")


def show(brain: str = "", limit: int = 40, clear: bool = False, say: Callable[[str], None] = print) -> int:
    """`brainplug log`: the latest calls, newest last."""
    path = log_path()
    if clear:
        try:
            path.unlink()
            say(f"Deleted {path}.")
        except FileNotFoundError:
            say("There was no log to delete.")
        return 0
    found = entries(path, brain)
    if not found:
        say("No assistant has read anything from your brain on this computer yet"
            + (" (or the log is off: brainplug mcp --no-log)." if not path.exists() else "."))
        return 0
    say(f"What your assistants read{' from ' + brain if brain else ''} (newest last; the log is {path}):")
    for entry in found[-max(1, limit):]:
        say("  " + describe(entry))
    if len(found) > limit:
        say(f"  ({len(found) - limit} earlier calls not shown: --limit {len(found)})")
    return 0
