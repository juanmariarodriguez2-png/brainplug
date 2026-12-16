"""What the person keeps to themselves: private notes, rules to leave things out, dates, and the access log."""

import os
import stat
from zoneinfo import ZoneInfo

import pytest

from brainplug import access, analysis, demo, memory, sources
from brainplug.__main__ import main
from brainplug.agent import Brain, _full_code, day
from helpers import notes_folder

TZ = ZoneInfo("Europe/Madrid")


@pytest.fixture(autouse=True)
def cache(tmp_path, monkeypatch):
    monkeypatch.setenv("BRAINPLUG_CACHE", str(tmp_path / "cache"))  # the access log goes here, never in your real cache
    monkeypatch.delenv("BRAINPLUG_NO_LOG", raising=False)
    return tmp_path / "cache"


def write_vault(vault, n: int = 30):
    notes_folder(vault, n)
    health = vault / "Journal" / "Health"
    health.mkdir(parents=True)
    (health / "2024-03-02 Physio.md").write_text(
        "---\ncreated: 2024-03-02\n---\nPhysio appointment: the knee needs six more weeks of exercises before running.\n",
        encoding="utf-8")
    (health / "2024-05-10 Dentist.md").write_text(
        "---\ncreated: 2024-05-10\n---\nDentist appointment: one small filling, and floss every night from now on.\n",
        encoding="utf-8")
    (vault / "Diary.md").write_text(
        "---\nprivate: true\ncreated: 2024-04-01\n---\nThe zebra crossing argument with the landlord, written down to calm down.\n",
        encoding="utf-8")
    (vault / "Plans.md").write_text(
        "---\ncreated: 2024-04-02\n---\nWhat to say at the landlord meeting #private: bring the zebra contract and the photos.\n",
        encoding="utf-8")
    (vault / "Ideas.md").write_text(
        "---\ncreated: 2024-02-01\n---\nA bakery business with Margarita: numbers for the first year and who bakes when.\n",
        encoding="utf-8")
    return vault


def code_of(item_id: str) -> str:
    return "#" + _full_code(item_id)[:6]


# ------------------------------------------------------------------ private notes
def test_private_notes_never_reach_an_assistant(tmp_path):
    vault = write_vault(tmp_path / "Vault")
    memory.init(vault)
    memory.remember(vault, "My therapist is Dr Zebrowski, on Tuesdays", title="Therapist", tags=["Private"])
    memory.remember(vault, "I drink tea, not coffee, in the morning", title="Tea", kind="preference", pin=True)
    items = sources.load([vault])
    private = [i for i in items if i.private]
    assert sorted(i.title for i in private if i.source != "memory") == ["Diary", "Plans"]
    assert [i.title.endswith("Therapist") for i in private if i.source == "memory"] == [True]
    brain = Brain(items, tz=TZ, vault=vault)
    assert len(brain.items) == len(items) - 3  # still in their own map; never in what assistants read
    assert brain.search("zebra landlord") == 'Nothing found for "zebra landlord".'
    assert brain.search("Zebrowski therapist") == 'Nothing found for "Zebrowski therapist".'
    for item in private:
        assert brain.read(code_of(item.id)).startswith("There is no item")
    briefing = brain.context()
    assert "Zebrowski" not in briefing and "tea" in briefing
    assert [m["name"].endswith("Tea") for m in memory.memories(vault)] == [True]  # the private memory is left out

    # one an assistant saves as private stays in the vault and is not shown again
    said = brain.remember("The surgery is on 3 March", title="Surgery", tags=["privado"])
    assert said.startswith("Saved in Brainplug/Memory/") and "tagged private" in said and "no assistant will be shown it" in said
    assert list((vault / "Brainplug" / "Memory").glob("*Surgery.md"))
    assert brain.search("surgery March") == 'Nothing found for "surgery March".'


def test_a_private_about_me_is_not_given_to_assistants(tmp_path):
    vault = tmp_path / "Vault"
    memory.init(vault)
    about = vault / "Brainplug" / "About me.md"
    about.write_text("---\nbrainplug: private\n---\n# About me\n\n- Name: Ada\n- What I do: marine biology\n", encoding="utf-8")
    assert memory.profile(vault) == "" and memory.profile_private(vault)
    briefing = Brain([], vault=vault).context()
    assert "Ada" not in briefing and "still empty" not in briefing  # it is not empty: it is theirs
    about.write_text("---\ncreated: 2024-01-01\n---\n# About me\n\n- Name: Ada\n", encoding="utf-8")
    assert "Ada" in Brain([], vault=vault).context() and not memory.profile_private(vault)


# ------------------------------------------------------------------ dates
def test_recall_within_a_period(tmp_path):
    vault = write_vault(tmp_path / "Vault")
    brain = Brain(sources.load([vault]), tz=TZ, vault=vault)
    both = brain.search("appointment")
    assert "Physio" in both and "Dentist" in both
    after = brain.search("appointment", since="2024-04")
    assert "Dentist" in after and "Physio" not in after
    before = brain.search("appointment", until="2024-03")
    assert "Physio" in before and "Dentist" not in before
    assert "Physio" in brain.search("appointment", since="2024-03-02", until="2024/3/2")  # both days count
    assert brain.search("appointment", since="2023", until="2023") == 'Nothing found for "appointment" from 2023 to 2023.'
    assert brain.search("appointment", since="last week").startswith('"last week" is not a date')
    assert brain.search("appointment", until="2024-13").startswith('"2024-13" is not a date')
    listed = brain.search("", since="2024-05", until="2024-05")  # no query: what was written then
    assert listed.startswith("1 items from 2024-05 to 2024-05.") and "Dentist" in listed
    assert brain.search("").startswith("Say what to look for")
    assert "Physio" in brain.timeline("2024-03-02", "2024-03-02", source="notes")
    assert brain.timeline("2024-03-02", "2024-03-02", source="whatsapp") == "Nothing in that period."
    assert brain.timeline("March").startswith('"March" is not a date')
    assert [day("2024"), day("2024-3"), day("2024.03.09"), day("2024-02-31x"), day("24-03")] == \
        ["2024", "2024-03", "2024-03-09", None, None]


# ------------------------------------------------------------------ rules
def test_exclude_a_folder_or_a_word_keeps_new_items_out_too(tmp_path):
    vault = write_vault(tmp_path / "Vault", n=60)
    brain = Brain(sources.load([vault]), tz=TZ, vault=vault)
    said = brain.exclude(folder="Journal\\Health/", reason="health stays private", by="Test client")
    assert said.startswith("Left 2 items from the folder Journal/Health out of the brain, and anything new in it")
    assert "Physio" not in brain.search("appointment") and "Dentist" not in brain.search("appointment")
    assert memory.exclusion_rules(vault)["folders"] == {"Journal/Health"}
    (vault / "Journal" / "Health" / "2024-06-01 Eyes.md").write_text(
        "---\ncreated: 2024-06-01\n---\nOptician appointment: new glasses for reading, ready in a week.\n", encoding="utf-8")
    assert not any("Journal/Health" in i.id for i in sources.load([vault]))  # read again: still out, new notes too
    assert not any("Journal/Health" in i.id for i in sources.load([tmp_path]))  # the vault inside a folder you pass

    said = brain.exclude(word=" Margarita ")
    assert said.startswith('Left 1 item that mentions "Margarita" out of the brain, and anything new that mentions it')
    assert "Margarita" not in brain.search("bakery business")
    assert not any("Margarita" in i.text for i in sources.load([vault]))
    nothing = brain.exclude(word="Kilimanjaro")
    assert nothing.startswith('Nothing in the brain mentions "Kilimanjaro" now, and anything new')
    assert memory.exclusion_rules(vault)["words"] == {"Margarita", "Kilimanjaro"}

    lines = (vault / "Brainplug" / "Excluded.md").read_text(encoding="utf-8").count("\n")
    assert "at least 3 letters" in brain.exclude(word="ab")
    assert "inside their vault" in brain.exclude(folder="../Elsewhere") and "inside their vault" in brain.exclude(folder="/")
    assert (vault / "Brainplug" / "Excluded.md").read_text(encoding="utf-8").count("\n") == lines
    assert "read-only" in Brain(sources.load([vault]), tz=TZ).exclude(folder="Journal")

    busy = tmp_path / "Busy"  # an assistant cannot blind the whole brain with one word
    busy.mkdir()
    for k in range(30):
        (busy / f"Week {k}.md").write_text(
            f"---\ncreated: 2024-01-{k % 28 + 1:02d}\n---\nPlan for Monday number {k}: groceries, gym and reading.\n",
            encoding="utf-8")
    many = Brain(sources.load([busy]), tz=TZ, vault=busy)
    assert "30 of their 30 items mention \"monday\"" in many.exclude(word="monday")
    assert "would empty most of the brain, so nothing was changed" in many.exclude(word="Monday")
    assert not memory.exclusion_rules(busy)["words"] and len(many.search("groceries gym", limit=30).splitlines()) == 30


# ------------------------------------------------------------------ access log
def test_the_access_log_notes_what_was_read_never_the_text(tmp_path, cache, capsys, monkeypatch):
    vault = write_vault(tmp_path / "Vault")
    log = access.AccessLog(client="Claude Desktop", brain=str(vault.resolve()))
    brain = Brain(sources.load([vault]), tz=TZ, vault=vault, access=log)
    answer = brain.search("appointment", limit=3)
    assert brain.note_access("recall", {"query": "appointment", "since": "", "order": ""}, answer) == answer
    brain.note_access("context", {}, brain.context())
    [first, second] = access.entries()
    assert first["client"] == "Claude Desktop" and first["tool"] == "recall" and first["asked"] == {"query": "appointment"}
    shown = [line.split(" ")[0][1:] for line in answer.splitlines()]
    assert [code for code, _ in first["items"]] == shown and all(title for _, title in first["items"])
    assert second["tool"] == "context" and second["items"] == []
    path = cache / "access.jsonl"
    raw = path.read_text(encoding="utf-8")
    assert "six more weeks" not in raw and "floss" not in raw  # titles and codes, never what the notes say
    if os.name != "nt":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600 and stat.S_IMODE(cache.stat().st_mode) == 0o700

    assert main(["log", str(vault)]) == 0
    out = capsys.readouterr().out
    assert 'Claude Desktop  recall "appointment"  → ' in out and "Dentist" in out and "Claude Desktop  context" in out
    assert main(["log", str(tmp_path / "Other")]) == 0 and "No assistant has read anything" in capsys.readouterr().out
    assert access.summary(str(vault.resolve())).startswith(
        "Your assistants used your brain 2 times in the last 7 days (Claude Desktop 2).")

    monkeypatch.setattr(access, "MAX_BYTES", 3000)  # a long log keeps its newest half
    for k in range(60):
        log.record("read", {"item": f"#k{k:05d}", "max_chars": 6000}, [])
    assert path.stat().st_size < 3400 and access.entries()[-1]["asked"]["item"] == "#k00059"

    assert main(["log", "--clear"]) == 0 and not path.exists()
    assert main(["log"]) == 0 and "No assistant has read anything" in capsys.readouterr().out

    blocked = tmp_path / "not a folder"
    blocked.write_text("x", encoding="utf-8")
    access.AccessLog(blocked / "access.jsonl").record("read", {}, [])  # cannot be written: the answer still goes out
    assert access.describe({"at": "nonsense", "tool": "read", "asked": {"item": "#abc"}}) == "?  an assistant  read #abc"


def test_exports_leave_private_items_out(tmp_path):
    from dataclasses import replace

    from brainplug.export import export_dataset, export_vault
    items = demo.generate(40)
    hidden = {items[k].id for k in (3, 17)}
    items = [replace(it, tags=[*it.tags, "privado"], title=f"Secret plan {k}", text=it.text + " Kept-to-myself.")
             if it.id in hidden else it for k, it in enumerate(items)]
    payload = analysis.analyse(items, n_topics=4)
    export_vault(items, payload, tmp_path / "Vault")
    written = "\n".join(p.read_text(encoding="utf-8") for p in (tmp_path / "Vault").rglob("*.md"))
    assert "Kept-to-myself" not in written and "Secret plan" not in written
    assert export_dataset(items, payload, tmp_path / "data.jsonl") == 38
    lines = (tmp_path / "data.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 38 and "Kept-to-myself" not in "\n".join(lines) and json_numbers(lines) == list(range(1, 39))


def json_numbers(lines):
    import json
    return [json.loads(line)["n"] for line in lines]
