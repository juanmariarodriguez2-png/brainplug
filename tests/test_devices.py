"""Several computers, one brain: each writes its part into a shared folder and reads the others'."""

import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

from brainplug import devices, memory, sources
from brainplug.__main__ import main
from brainplug.agent import Brain
from brainplug.pipeline import Options
from brainplug.sync import fingerprint

ROOT = Path(__file__).resolve().parent.parent
OLD, NEW = 1_760_000_000, 1_770_000_000
PLAN = "The kelp forest survey starts in May with two divers, one boat and a borrowed camera"


def note(folder: Path, name: str, text: str, stamp: int = OLD) -> Path:
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    os.utime(path, (stamp, stamp))
    return path


def capture(folder: Path, *texts: str) -> Path:
    path = folder / "brainplug-capture.json"
    path.write_text(json.dumps({"format": "brainplug-capture", "items": [
        {"site": "claude", "conv": "c1", "title": "Tide pools", "ts": (OLD + 60 * n) * 1000, "text": t}
        for n, t in enumerate(texts)]}), encoding="utf-8")
    return path


@pytest.fixture
def two(tmp_path):
    """A desktop and a laptop with different disks, and a folder both see."""
    shared, desktop, laptop = (tmp_path / n for n in ("Shared", "desktop", "laptop"))
    for folder in (shared, desktop, laptop):
        folder.mkdir()
    memory.init(shared)
    note(desktop, "Plan.md", PLAN)
    note(laptop, "Plan.md", PLAN + ". The camera is now ours", NEW)  # the same note, edited later on the laptop
    note(desktop, "README.md", "How to solder the drone frame and mount its four motors")
    note(laptop, "README.md", "Recipe box: lentils, rice, roasted peppers and a lemon dressing")  # another note, same path
    note(desktop, "Old/Whales.md", "Humpback whales sing for hours and change their song every single year")
    note(laptop, "Biology/Whales.md", "Humpback whales sing for hours and change their song every single year")  # moved copy
    note(desktop, "Only desktop.md", "Quarterly invoices live in the grey cabinet by the window")
    note(laptop, "Only laptop.md", "Train tickets to Lisbon are booked for the second weekend")
    note(laptop, "Diary.md", "---\nprivate: true\n---\nNobody else should ever read this SECRETDIARY entry")
    capture(desktop, "What lives in tide pools?", "And in winter?")
    capture(laptop, "What lives in tide pools?", "Can I keep a crab?")
    return shared, desktop, laptop


def read(shared, folder, name):
    return devices.load(Options(inputs=[str(folder)]), shared, name, lambda text: None)


def test_each_computer_has_everything_once(two):
    shared, desktop, laptop = two
    read(shared, desktop, "desktop")
    on_laptop = read(shared, laptop, "laptop")
    on_desktop = read(shared, desktop, "desktop")

    ids = lambda items: sorted(i.id for i in items if not i.private)  # noqa: E731
    assert ids(on_laptop) == ids(on_desktop)  # the same items with the same ids, so the same codes, on both
    assert len(ids(on_desktop)) == 7
    by = {i.id: i for i in on_desktop}
    assert by["notes:Plan.md"].text.endswith("now ours")  # the newest version, once
    assert "drone" in by["notes:README.md"].text and "lentils" in by["notes:README.md@laptop"].text  # both kept
    assert sum("Humpback" in i.text for i in on_desktop) == 1
    chat = next(i for i in on_desktop if i.kind == "chat")
    assert sorted(chat.msgs) == ["And in winter?", "Can I keep a crab?", "What lives in tide pools?"]
    assert not any("SECRETDIARY" in i.text for i in on_desktop) and any(i.private for i in on_laptop)
    everything = "".join(p.read_text(encoding="utf-8") for p in shared.rglob("*") if p.is_file())
    assert "SECRETDIARY" not in everything and "Lisbon" in everything  # a private note never leaves its computer

    # what was deleted on a computer leaves the brain when that computer is read again
    (laptop / "Only laptop.md").unlink()
    read(shared, laptop, "laptop")
    assert not any("Lisbon" in i.text for i in read(shared, desktop, "desktop"))
    assert "Lisbon" not in "".join(p.read_text(encoding="utf-8") for p in shared.rglob("*") if p.is_file())


def test_an_unchanged_part_is_not_written_again(two):
    shared, desktop, laptop = two
    read(shared, desktop, "desktop")
    before = {p: p.stat().st_mtime_ns for p in shared.rglob("*") if p.is_file()}
    own = [devices.part_file(shared, "desktop"), devices.readable_dir(shared, "desktop")]
    seen = fingerprint([str(shared)], own)
    read(shared, desktop, "desktop")
    assert {p: p.stat().st_mtime_ns for p in shared.rglob("*") if p.is_file()} == before
    note(desktop, "New.md", "A fresh thought about octopus camouflage and texture")
    read(shared, desktop, "desktop")
    assert fingerprint([str(shared)], own) == seen  # its own file is not a change to react to
    read(shared, laptop, "laptop")
    assert fingerprint([str(shared)], own) != seen  # another computer's is


def test_a_round_trip_keeps_every_field(tmp_path):
    when = datetime(2026, 3, 1, 9, 30, tzinfo=timezone.utc)
    chat = sources.Item("claude:1", "Título · ñ", when, "claude", "chat", "uno\ndos", [when, when], 4, msgs=["uno", "dos"])
    doc = sources.Item("word:a.docx", "Doc", when, "word", "note", "some words here", links=["Plan"], tags=["x"],
                       dated=False, modified=when)
    path, changed = devices.write_part(tmp_path, "PC", [chat, doc])
    assert changed and path.name == "brainplug-pc.json"
    back = sources.parse_device(json.loads(path.read_text(encoding="utf-8")))
    for item in (chat, doc):
        item.device = "PC"
    assert back == [chat, doc]


def test_private_or_left_out_in_one_copy_is_so_in_all(two):
    shared, desktop, laptop = two
    read(shared, laptop, "laptop")
    note(desktop, "Plan.md", f"---\nprivate: true\n---\n{PLAN}")  # older than the laptop's version, but marked
    note(desktop, "Old/Whales.md", "---\nprivate: true\n---\n" + (laptop / "Biology/Whales.md").read_text(encoding="utf-8"))
    items = read(shared, desktop, "desktop")
    assert all(i.private for i in items if "kelp" in i.text or "Humpback" in i.text)
    memory.exclude(shared, word="Lisbon")
    assert not any("Lisbon" in i.text for i in read(shared, desktop, "desktop"))
    read(shared, laptop, "laptop")
    assert "Lisbon" not in devices.part_file(shared, "laptop").read_text(encoding="utf-8")


def test_damaged_and_conflicting_parts(two):
    shared, desktop, laptop = two
    read(shared, laptop, "laptop")
    part = devices.part_file(shared, "laptop")
    old = json.loads(part.read_text(encoding="utf-8"))
    old["saved"], old["items"] = "2020-01-01T00:00:00+00:00", [dict(old["items"][0], id="notes:Gone.md", text="an outdated copy of things")]
    part.with_name("brainplug-laptop (1).json").write_text(json.dumps(old), encoding="utf-8")  # a sync program's copy
    part.with_name("brainplug-half.json").write_text('{"format": "brainplug-device", "items": [', encoding="utf-8")
    items = read(shared, desktop, "desktop")
    assert any("Lisbon" in i.text for i in items) and not any("outdated" in i.text for i in items)
    assert [r["device"] for r in devices.listed(shared)] == ["desktop", "laptop"]


def test_readable_copy_for_a_phone(two):
    shared, desktop, _ = two
    note(desktop, "Long.md", "tidal " * 25_000)
    read(shared, desktop, "desktop")
    folder = devices.readable_dir(shared, "desktop")
    files = {p.name: p.read_text(encoding="utf-8") for p in folder.iterdir()}
    assert all(t.startswith(devices.MARK) and len(t) <= devices.MAX_READABLE for t in files.values())
    listed = files.pop(devices.START)
    assert files and all(name in listed for name in files)
    assert sum(t.count("tidal") for t in files.values()) == 25_000  # nothing cut
    mine = note(folder, "mine.txt", "My own file stays")
    (desktop / "Long.md").unlink()
    read(shared, desktop, "desktop")
    assert mine.exists() and len(list(folder.iterdir())) < len(files) + 2
    assert not any("My own file" in i.text or devices.MARK in i.text for i in sources.load([shared]))


def test_share_command_and_server(two, tmp_path, capsys):
    shared, desktop, laptop = two
    assert main(["share", str(shared), str(laptop), "--device", "laptop"]) == 0
    assert main(["share", str(shared), str(desktop), "--device", "desktop"]) == 0
    said = capsys.readouterr().out
    assert "desktop (this one): 5 items" in said and "laptop: 5 items" in said and "Together: 7 items" in said
    with pytest.raises(SystemExit):
        main(["share", str(shared), str(shared)])  # nothing of this computer to share
    options = Options(inputs=[str(shared), str(desktop)])
    brain = Brain(vault=shared, loader=lambda: devices.load(options, shared, "desktop", print)).start()
    assert "Lisbon" in brain.recall("train tickets Lisbon")
    assert "Computers: " in brain.overview() and "laptop" in brain.overview()


def test_connect_passes_share_on(two, monkeypatch):
    from brainplug import connect
    shared, desktop, _ = two
    said = []
    connect.connect(shared, [str(desktop)], dry=True, share=True, device="desk", say=said.append)
    text = "\n".join(said)
    assert "--share --device desk" in text and "it keeps a copy" in text
    assert "--share" not in " ".join(connect.server_command(shared)[1])


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")
def test_javascript_joins_computers_like_python(two, tmp_path):
    shared, desktop, laptop = two
    read(shared, desktop, "desktop")
    read(shared, laptop, "laptop")
    memory.exclude(shared, word="invoices")
    note(shared, "Plan.md", PLAN + " and a spare", OLD - 5)
    inputs = tmp_path / "inputs"
    shutil.copytree(shared, inputs / "Shared")
    py = sources.load([inputs / "Shared"])
    subprocess.run([shutil.which("node"), str(ROOT / "tests" / "js" / "run_engine.mjs"), str(inputs), str(tmp_path / "js.json"),
                    "--topics", "2"], check=True, env={**os.environ, "TZ": "Europe/Madrid"}, capture_output=True)
    js = json.loads((tmp_path / "js.json").read_text(encoding="utf-8"))
    assert sorted((i.title, i.words) for i in py) == sorted((i["t"], i["w"]) for i in js["items"])
    assert len(py) == 6 and not any("invoices" in i.text for i in py)
