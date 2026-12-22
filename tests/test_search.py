"""What the search of the map needs from the file: your text, and where each item came from."""

import json
import zipfile
from datetime import datetime, timezone

from brainplug import analysis, app, devices, sources
from brainplug.pipeline import Options
from brainplug.sources import Item

NOTE = "The greenhouse needs a second water tank before the summer. " * 8
CHAT = "0b9f6c1e-2f4a-4c55-9d3e-7a1b2c3d4e5f"


def _items(folder, **kw):
    payload = analysis.analyse(sources.load([folder], **kw), timezone.utc)
    return {i["t"]: i for i in payload["items"]}


def _vault(folder):
    (folder / "Garden").mkdir(parents=True)
    (folder / "Garden" / "Water tank.md").write_text(NOTE + "\n\nLast words: copper valve.", encoding="utf-8")
    (folder / "Diary.md").write_text("---\nprivate: true\n---\n" + NOTE + "secretword", encoding="utf-8")
    (folder / "Short.md").write_text("Buy seeds and soil for the garden today", encoding="utf-8")
    return folder


def test_the_file_carries_the_whole_text_and_the_path(tmp_path):
    items = _items(_vault(tmp_path / "vault"))
    tank = items["Water tank"]
    assert tank["f"] == "Garden/Water tank.md"
    assert tank["l"] == str((tmp_path / "vault" / "Garden" / "Water tank.md").resolve())
    assert tank["b"].endswith(" Last words: copper valve.")
    assert items["Short"]["b"] is None  # the excerpt already has it all
    assert items["Diary"]["b"] is None  # marked private: only the excerpt, as before


def test_nothing_points_into_a_temporary_copy(tmp_path):
    vault = _vault(tmp_path / "vault")
    packed = tmp_path / "vault.zip"
    with zipfile.ZipFile(packed, "w") as zf:
        for f in vault.rglob("*.md"):
            zf.write(f, f.relative_to(vault).as_posix())
    assert all(i["f"] and i["l"] is None for i in _items(packed).values())

    state = app.State()
    try:
        _vault(state.uploads / "vault")
        app.build(state, {})
        page = state.result if isinstance(state.result, str) else state.result.decode("utf-8")
        start = page.index('<script id="bp-data"')
        data = json.loads(page[page.index(">", start) + 1:page.index("</script>", start)])
        assert all(i["f"] and i["l"] is None for i in data["items"])
    finally:
        state.close()


def test_chats_open_where_they_were_written():
    def chat(key):
        return Item(key, "A chat", datetime(2026, 1, 1, tzinfo=timezone.utc), key.split(":")[0], "chat", "hello there")
    assert analysis.origin(chat(f"chatgpt:{CHAT}")) == (None, f"https://chatgpt.com/c/{CHAT}")
    assert analysis.origin(chat(f"claude:{CHAT}")) == (None, f"https://claude.ai/chat/{CHAT}")
    for key in ("chatgpt:12", "claude:../../logout", f"gemini:{CHAT}", "demo-3"):  # no address to be sure of
        assert analysis.origin(chat(key)) == (None, None)


def test_a_large_record_keeps_the_file_small():
    when = datetime(2026, 1, 1, tzinfo=timezone.utc)
    assert len(analysis.search_text(Item("a", "a", when, "notes", "note", "word " * 9000), 4000)) == 4000


def test_with_several_computers_only_this_ones_files_open(tmp_path):
    vaults = {name: _vault(tmp_path / name) for name in ("alpha", "beta")}
    (vaults["alpha"] / "Only alpha.md").write_text("Seeds that only the first computer knows about, in the shed", encoding="utf-8")
    shared = tmp_path / "shared"
    shared.mkdir()
    for name in ("alpha", "beta"):
        items = devices.load(Options(inputs=[str(vaults[name])]), shared, name, say=lambda _: None)
    part = devices.part_file(shared, "beta").read_text(encoding="utf-8")
    assert '"path"' not in part and str(tmp_path) not in part  # where your files are stays on each computer
    found = {i.title: analysis.origin(i) for i in items}
    assert found["Water tank"] == ("Garden/Water tank.md", str((vaults["beta"] / "Garden" / "Water tank.md").resolve()))
    assert found["Only alpha"] == ("Only alpha.md", None)
    twin = Item("notes:a.md#2@My PC", "a", datetime(2026, 1, 1, tzinfo=timezone.utc), "notes", "note", "x", device="My PC")
    assert analysis.origin(twin) == ("a.md", None)
