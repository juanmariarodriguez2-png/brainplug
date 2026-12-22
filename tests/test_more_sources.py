"""The apps added in 0.6.0, read from each app's own export format: only your own words."""

import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from make_inputs import write_more  # noqa: E402

from brainplug import memory, sources  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")


@pytest.fixture(autouse=True, scope="module")
def madrid():
    """Messages are grouped by local day: read the samples in one zone wherever the tests run."""
    before = os.environ.get("TZ")
    os.environ["TZ"] = "Europe/Madrid"
    if hasattr(time, "tzset"):  # Windows runners are set to this zone by the workflow
        time.tzset()
    yield
    if before is None:
        os.environ.pop("TZ", None)
    else:
        os.environ["TZ"] = before
    if hasattr(time, "tzset"):
        time.tzset()


@pytest.fixture(scope="module")
def more(tmp_path_factory):
    out = tmp_path_factory.mktemp("more")
    write_more(out)
    return out


def load(*paths, **options):
    notes: list[str] = []
    return sources.load(list(paths), notes=notes, **options), notes


def of(items, source):
    return [i for i in items if i.source == source]


def utc(*parts):
    return datetime(*parts, tzinfo=timezone.utc)


def test_nothing_but_your_own_words(more):
    items, _ = load(*sorted(more.iterdir()), me=["me@example.com"])
    assert not [i.id for i in items if "OTHERWORD" in i.text or "OTHERWORD" in i.title]
    assert {"telegram", "discord", "slack", "evernote", "keep", "dayone", "kindle", "roam", "geminicli",
            "lmstudio", "obsidian", "notes"} <= {i.source for i in items}


def test_telegram_export_of_the_whole_account(more):
    items, notes = load(more / "telegram-export")
    chats = {i.id: i for i in items}
    assert set(chats) == {"telegram:777:2025-03-01", "telegram:555:2025-03-03", "telegram:4242:2025-03-04"}
    ana = chats["telegram:777:2025-03-01"]
    assert ana.title == "Ana" and ana.kind == "message" and ana.created == utc(2025, 3, 1, 9)
    assert "riego por goteo" in ana.text and "https" not in ana.text and "reenviado" not in ana.text
    assert len(ana.parts) == 2 and ana.size == 4  # the service line (a call) is not a message
    assert chats["telegram:4242:2025-03-04"].title == "Saved Messages"
    assert not notes  # the export says who you are


def _one_chat(tmp_path, chat):
    (tmp_path / "result.json").write_text(json.dumps(chat, ensure_ascii=False), encoding="utf-8")
    return tmp_path / "result.json"


def _msg(i, when, name, uid, text):
    return {"id": i, "type": "message", "date": when, "from": name, "from_id": uid, "text": text}


LONG = "Te paso el resumen de la reunión sobre el presupuesto del viaje de fin de curso a Lisboa"


def test_telegram_chat_export_tells_you_by_the_chat(tmp_path):
    path = _one_chat(tmp_path, {"name": "Marta", "type": "personal_chat", "id": 999, "messages": [
        _msg(1, "2025-03-05T12:00:00", "Juan", "user4242", LONG),
        _msg(2, "2025-03-05T12:03:00", "Marta", "user999", "OTHERWORD gracias"),
    ]})
    items, notes = load(path)
    assert [i.text for i in items] == [LONG]
    assert items[0].created == datetime(2025, 3, 5, 12, 0).astimezone()  # older exports: local time
    assert notes == ["Telegram: kept the messages written by Juan (detected from the chats; to change it, "
                     "give your name in “Who you are” or with --me)."]


def test_telegram_group_alone_needs_your_name(tmp_path):
    chat = {"name": "Equipo", "type": "private_group", "id": 5, "messages": [
        _msg(1, "2025-03-05T12:00:00", "Juan", "user4242", LONG),
        _msg(2, "2025-03-05T12:01:00", "Luis", "user888", LONG + " OTHERWORD"),
    ]}
    items, notes = load(_one_chat(tmp_path, chat))
    assert items == [] and "Telegram: unsure" in notes[0] and "seen: Juan, Luis" in notes[0]
    items, notes = load(_one_chat(tmp_path, chat), me=["juan"])
    assert [i.text for i in items] == [LONG] and not notes


def test_discord_data_package(more):
    items, _ = load(more / "package.zip")
    general, dm = items
    assert general.id == "discord:111:2025-03-06" and general.title == "general in Club de Robótica"
    assert general.text.split("\n")[0].startswith("Hoy montamos") and "<@" not in general.text and "<:" not in general.text
    assert general.parts == [utc(2025, 3, 6, 16), utc(2025, 3, 6, 16, 5)]
    assert dm.title == "Direct Message with marta" and '"heterocedasticidad"' in dm.text  # the older CSV
    assert dm.created == utc(2025, 3, 7, 20, 0, 0, 123000)


def test_slack_needs_to_know_who_you_are(more):
    items, notes = load(more / "slack-export.zip")
    assert items == [] and notes[0].startswith("Slack: an export holds everyone's messages")
    items, notes = load(more / "slack-export.zip", me=["me@example.com"])
    channel, dm = items
    assert channel.id == "slack:proyecto-app:2025-03-10" and channel.title == "#proyecto-app"
    assert "aquí está la demo" in channel.text and "los textos & los avisos" in channel.text and "<@" not in channel.text
    assert channel.size == 3  # the join and the bot are not messages
    assert dm.title == "Slack · direct message"
    named, _ = load(more / "slack-export.zip", me=["Juan R"])
    assert [i.id for i in named] == [i.id for i in items]


def test_evernote(more):
    items, _ = load(more / "notes.enex")
    plan, tfg = items
    assert plan.title == "Plan de estudio & repaso" and plan.tags == ["exámenes", "universidad"]
    assert plan.created == utc(2025, 3, 12, 9) and "Hacer los ejercicios del tema tres" in plan.text
    assert "<2015-2025>" in tfg.text  # entities decoded; the clipped web page was left out


def test_evernote_reads_large_files_in_pieces(tmp_path, monkeypatch):
    note = ("<note><title>N{i}</title><created>2025031{d}T090000Z</created><content><![CDATA[<en-note>"
            "palabra número {i} de una nota</en-note>]]></content><resource><data>{blob}</data></resource></note>")
    path = tmp_path / "big.enex"
    path.write_text("<en-export>" + "".join(note.format(i=i, d=i % 9, blob="QUJD" * 70_000) for i in range(12))
                    + "</en-export>", encoding="utf-8")
    assert len(sources.load_enex(path)) == 12


def test_google_keep(more):
    items, _ = load(more / "takeout-keep.zip")
    shopping, idea = items
    assert shopping.title == "Lista de la compra" and shopping.tags == ["Casa"]
    assert shopping.text == "harina integral para el pan levadura fresca" and shopping.created == utc(2025, 3, 17, 19)
    assert idea.title == "Montar un club de debate sobre tecnología y ética en la facultad" and "https" not in idea.text


def test_day_one(more):
    items, _ = load(more / "dayone-export.zip")
    (entry,) = items
    assert entry.id == "dayone:A1" and entry.title == "Un buen día" and entry.tags == ["diario", "escritura"]
    assert "caminables." in entry.text and "\\" not in entry.text and "dayone-moment" not in entry.text


def test_kindle(more):
    items, _ = load(more / "My Clippings.txt")
    sapiens, novel = items
    assert sapiens.title == "Sapiens (Yuval Noah Harari)" and sapiens.kind == "note"
    assert sapiens.text == ("The cognitive revolution changed how humans cooperate in large groups\n"
                            "Relacionarlo con la confianza en la clase de economía")  # the longer highlight, once
    assert sapiens.created == utc(2025, 3, 18, 22, 22) and len(sapiens.parts) == 2
    assert novel.created == utc(2025, 3, 19, 8, 15) and novel.text.startswith("Muchos años después")


def test_roam(more):
    items, _ = load(more / "Roam-Export-1742500000000.zip")
    garden, daily = items
    assert garden.id == "roam:p1" and garden.links == ["Tomates"] and garden.tags == ["albahaca"]
    assert garden.text == "Plantar Tomates y albahaca en primavera Riego por goteo cada dos días"
    assert daily.created == utc(2025, 3, 20) and daily.links == ["trabajo de fin de grado"]


def test_textbundles_are_named_after_their_folder(more):
    items, _ = load(more / "Bear")
    assert sorted(i.title for i in items) == ["Ideas de negocio", "Viaje"]


def test_gemini_cli_and_lm_studio(more):
    items, _ = load(more / "gemini-tmp", more / "lmstudio")
    first, bread, second = items
    assert first.id == "geminicli:s1" and first.msgs == [
        "Explícame cómo funciona el descenso de gradiente con un ejemplo sencillo en Python",
        "Ahora con momentum y una tasa de aprendizaje que vaya bajando"]  # the log and the saved chat, merged
    assert first.size == 3 and "/quit" not in first.text
    assert second.text.endswith("la clave es [secret]")
    assert bread.source == "lmstudio" and bread.title == "Receta de pan" and bread.size == 2
    assert bread.text == "Dame una receta de pan integral con masa madre para principiantes"


def test_session_folders_include_gemini_cli_and_lm_studio(tmp_path, monkeypatch):
    for sub in (".gemini/tmp", ".lmstudio/conversations", ".claude/projects"):
        (tmp_path / sub).mkdir(parents=True)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.delenv("CODEX_HOME", raising=False)
    assert [p.relative_to(tmp_path).as_posix() for p in sources.session_folders()] == [
        ".claude/projects", ".gemini/tmp", ".lmstudio/conversations"]


def test_private_notes_rules_and_secrets(more):
    items, _ = load(more / "Vault")
    found = {i.title: i for i in items}
    assert set(found) == {"Plan de verano", "Salud", "Cuentas", "Claves"}  # Diario/ and "sorpresa" are left out
    assert found["Salud"].private and found["Cuentas"].private and not found["Plan de verano"].private
    assert "ghp" not in found["Claves"].text and "[secret]" in found["Claves"].text


def test_exclusion_rules_are_written_and_read(tmp_path):
    vault = tmp_path / "V"
    vault.mkdir()
    memory.exclude(vault, folder="Diario\\Salud", by="Claude", reason="private")
    memory.exclude(vault, word="  mi   ex ")
    memory.exclude(vault, source="WhatsApp")
    rules = memory.exclusion_rules(vault)
    assert rules["folders"] == {"Diario/Salud"} and rules["words"] == {"mi ex"} and rules["sources"] == {"whatsapp"}
    assert memory.exclusions(vault) == (set(), {"whatsapp"})
    with pytest.raises(ValueError):
        memory.exclude(vault, folder="../fuera")
    (vault / "Diario" / "Salud").mkdir(parents=True)
    (vault / "Diario" / "Salud" / "a.md").write_text("una nota sobre la consulta de hoy", encoding="utf-8")
    (vault / "b.md").write_text("hablé con mi ex sobre el piso", encoding="utf-8")
    (vault / "c.md").write_text("hablé con mi examinador sobre la nota", encoding="utf-8")  # a word, not a part of one
    assert [i.title for i in sources.load([vault])] == ["c"]


def test_only_export_json_is_read_inside_folders(tmp_path):
    (tmp_path / "project" / "data").mkdir(parents=True)
    (tmp_path / "project" / "data" / "settings.json").write_text(json.dumps([{"title": "x", "children": []}]))
    assert not sources._wanted_json("project/data/settings.json")
    assert sources._wanted_json("Journal.json") and sources._wanted_json("Takeout/Keep/a.json")
    assert sources._wanted_json("messages/c1/messages.json") and sources._wanted_json("general/2025-01-02.json")
    assert sources.load([tmp_path]) == []


# --------------------------------------------------------------------------- #
# the web app's engine (docs/app/engine/sources.js) reads them the same way
# --------------------------------------------------------------------------- #
def _parity_inputs(case: str, more: Path, tmp: Path) -> tuple[list[Path], list[str]]:
    if case == "everything":
        return sorted(more.iterdir()), ["me@example.com"]
    if case == "nobody given":
        return sorted(more.iterdir()), []
    if case == "vault inside a folder":  # the rules name folders of the vault; the ids carry the vault's name
        shutil.copytree(more / "Vault", tmp / "inputs" / "Vault")
        return [tmp / "inputs"], []
    chat = {"name": "Marta", "type": "personal_chat", "id": 999, "messages": [
        _msg(1, "2025-03-05T12:00:00", "Juan", "user4242", LONG),
        _msg(2, "2025-03-05T12:03:00", "Marta", "user999", "OTHERWORD gracias"),
    ]}
    if case != "telegram chat":
        chat = {"name": "Equipo", "type": "private_group", "id": 5, "messages": [
            _msg(1, "2025-03-05T23:30:00", "Juan", "user4242", LONG),
            _msg(2, "2025-03-06T00:10:00", "Luis", "user888", LONG + " OTHERWORD"),
        ]}
    return [_one_chat(tmp, chat)], ["Juan"] if case == "telegram name given" else []


def _row(item) -> dict:
    ms = lambda when: when.timestamp() * 1000  # noqa: E731
    return {"id": item.id, "title": item.title, "created": ms(item.created), "source": item.source, "kind": item.kind,
            "text": item.text, "parts": [ms(p) for p in item.parts], "size": item.size, "links": item.links,
            "tags": item.tags, "msgs": item.msgs, "dated": item.dated, "words": item.words}


@pytest.mark.skipif(NODE is None, reason="Node.js is not installed")
@pytest.mark.parametrize("case", ["everything", "nobody given", "vault inside a folder", "telegram chat",
                                  "telegram group", "telegram name given"])
def test_javascript_reads_them_like_python(more, tmp_path, case):
    inputs, me = _parity_inputs(case, more, tmp_path)
    # Python dates a file by its creation when that is earlier, and a browser only sees the last change:
    # on Windows the two differ by a moment in a file just written, so make the last change clearly older
    for path in [f for i in inputs for f in ([i] if i.is_file() else i.rglob("*")) if f.is_file()]:
        os.utime(path, (1_760_000_000, 1_760_000_000))
    notes: list[str] = []
    py = {i.id: _row(i) for i in sources.load(inputs, me=me, notes=notes)}
    done = subprocess.run([NODE, str(ROOT / "tests" / "js" / "load_items.mjs"), json.dumps(me), *map(str, inputs)],
                          check=True, env={**os.environ, "TZ": "Europe/Madrid"}, capture_output=True, encoding="utf-8",
                          timeout=60)
    js_out = json.loads(done.stdout)
    js = {i["id"]: i for i in js_out["items"]}
    assert js_out["notes"] == notes
    assert sorted(js) == sorted(py) and (py or "unsure" in notes[0])
    for key, want in py.items():
        got = js[key]
        assert abs(got.pop("created") - want.pop("created")) < 1, key  # times: Python keeps microseconds
        got_parts, want_parts = got.pop("parts"), want.pop("parts")
        assert len(got_parts) == len(want_parts) and all(abs(a - b) < 1 for a, b in zip(got_parts, want_parts)), key
        assert got == want


@pytest.mark.skipif(NODE is None, reason="Node.js is not installed")
def test_javascript_leaves_out_a_file_it_does_not_know_like_python(tmp_path):
    settings, broken, note = tmp_path / ".claude.json", tmp_path / "broken.json", tmp_path / "Note.md"
    settings.write_text('{"projects": {}}', encoding="utf-8")
    broken.write_text("{", encoding="utf-8")
    note.write_text("The vegetable garden needs water twice a week in summer.", encoding="utf-8")
    notes: list[str] = []
    assert len(sources.load([settings, broken, note], notes=notes)) == 1
    run = [NODE, str(ROOT / "tests" / "js" / "load_items.mjs"), "[]"]
    done = subprocess.run([*run, str(settings), str(broken), str(note)], check=True, capture_output=True,
                          encoding="utf-8", timeout=60)
    assert json.loads(done.stdout)["notes"] == notes and len(json.loads(done.stdout)["items"]) == 1
    assert subprocess.run([*run, str(settings)], capture_output=True, timeout=60).returncode != 0
