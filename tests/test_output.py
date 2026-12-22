"""Printing never fails: Windows gives pipes and files its old code page, which has no ✓ or →."""

import io
import os
import subprocess
import sys
from pathlib import Path

from brainplug import access
from brainplug.__main__ import safe_output

ROOT = Path(__file__).resolve().parents[1]


class Console(io.TextIOWrapper):
    def isatty(self):
        return True


def stream(encoding, errors="strict", kind=io.TextIOWrapper):
    return kind(io.BytesIO(), encoding=encoding, errors=errors)


def written(s, text):
    s.write(text)
    s.flush()
    return s.buffer.getvalue()


def test_a_pipe_on_windows_gets_utf8_and_elsewhere_what_cannot_be_shown_is_replaced():
    out, err = stream("cp1252"), stream("cp1252", "backslashreplace")
    safe_output([out, err], windows=True)
    assert (out.encoding, out.errors) == ("utf-8", "replace")
    assert (err.encoding, err.errors) == ("utf-8", "backslashreplace")  # stderr keeps its own way of replacing
    assert written(out, "✓ café → next").decode("utf-8") == "✓ café → next"

    console = stream("cp850", kind=Console)  # a Windows console in its legacy mode: UTF-8 would print gibberish
    safe_output([console], windows=True)
    assert (console.encoding, console.errors) == ("cp850", "replace")
    assert written(console, "✓ café") == "? café".encode("cp850")

    latin = stream("iso-8859-1")  # a terminal elsewhere that is not UTF-8
    safe_output([latin], windows=False)
    assert (latin.encoding, latin.errors) == ("iso-8859-1", "replace")
    assert written(latin, "✓ café") == "? café".encode("iso-8859-1")

    fine = stream("UTF-8")
    safe_output([fine, None], windows=True)  # left as it is; no stream at all is no problem either
    assert (fine.encoding, fine.errors) == ("UTF-8", "strict")


def test_brainplug_log_prints_through_a_pipe_with_an_old_code_page(tmp_path):
    cache = tmp_path / "cache"
    access.AccessLog(cache / access.FILE, client="Claude Desktop").record(
        "recall", {"query": "plans"}, [("abc123", "Viaje a Tokio ✓ 東京")])
    env = {**os.environ, "PYTHONPATH": str(ROOT), "BRAINPLUG_CACHE": str(cache), "PYTHONIOENCODING": "cp1252"}
    env.pop("PYTHONUTF8", None)
    done = subprocess.run([sys.executable, "-m", "brainplug", "log"], env=env, capture_output=True, timeout=60)
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    if os.name == "nt":  # what a program reading the pipe, like an assistant, expects
        assert 'recall "plans"  → 1 item: Viaje a Tokio ✓ 東京' in done.stdout.decode("utf-8")
    else:
        assert 'recall "plans"  ? 1 item: Viaje a Tokio ? ??' in done.stdout.decode("cp1252")


def test_the_app_starts_clean_while_a_copy_is_in_use(monkeypatch):
    from brainplug import app
    state = app.State()
    try:
        (state.uploads / "Old.md").write_text("still open in another program", encoding="utf-8")
        with monkeypatch.context() as m:
            m.setattr(app.shutil, "rmtree", lambda *a, **k: None)  # as on Windows, where it cannot be deleted
            state.reset()
        assert list(state.uploads.iterdir()) == []
    finally:
        state.close()
    assert not state.dir.exists()
