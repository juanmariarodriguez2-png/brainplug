"""Write the synthetic demo data in each app's real export format.

Used by the tests (Python and JavaScript engines must read the same files the
same way) and handy for trying things out::

    python tests/make_inputs.py some/folder 240
"""

from __future__ import annotations

import hashlib
import json
import sys
import zipfile
from email.utils import format_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from brainplug import demo  # noqa: E402
from helpers import tiny_docx, tiny_pdf  # noqa: E402

LOCAL = ZoneInfo("Europe/Madrid")


def write_inputs(out: Path, n: int = 240, pdf: bool = True) -> dict[str, int]:
    out.mkdir(parents=True, exist_ok=True)
    by: dict[str, list] = {}
    for it in demo.generate(n=n):
        by.setdefault(it.source, []).append(it)

    # ChatGPT: a mapping tree per conversation
    convs = []
    for i, it in enumerate(by.get("chatgpt", [])):
        mapping = {"root": {"message": None}}
        for j, (line, when) in enumerate(zip(it.text.split("\n"), it.parts)):
            mapping[f"u{j}"] = {"message": {"author": {"role": "user"}, "create_time": when.timestamp(),
                                            "content": {"content_type": "text", "parts": [line]}}}
            mapping[f"a{j}"] = {"message": {"author": {"role": "assistant"}, "create_time": when.timestamp() + 5,
                                            "content": {"content_type": "text", "parts": ["Sure ASSISTANTWORD."]}}}
        convs.append({"id": f"g{i}", "title": it.title, "create_time": it.created.timestamp(), "mapping": mapping})
    with zipfile.ZipFile(out / "chatgpt-export.zip", "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("conversations.json", json.dumps(convs))
        zf.writestr("chat.html", "<html></html>")
        zf.writestr("user.json", "{}")

    # Claude: a flat list of messages
    convs = [{"uuid": f"c{i}", "name": it.title, "created_at": it.created.isoformat(), "chat_messages": sum(([
        {"sender": "human", "text": line, "created_at": when.isoformat()},
        {"sender": "assistant", "text": "Of course ASSISTANTWORD.", "created_at": when.isoformat()},
    ] for line, when in zip(it.text.split("\n"), it.parts)), [])} for i, it in enumerate(by.get("claude", []))]
    with zipfile.ZipFile(out / "claude-export.zip", "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("conversations.json", json.dumps(convs))
        zf.writestr("users.json", "[]")

    # Gemini: Google Takeout lists one entry per prompt
    activity = [{"header": "Gemini Apps", "title": "Prompted " + line,
                 "time": when.strftime("%Y-%m-%dT%H:%M:%S.000Z"), "products": ["Gemini Apps"],
                 "safeHtmlItem": [{"html": "<p>ASSISTANTWORD</p>"}]}
                for it in by.get("gemini", []) for line, when in zip(it.text.split("\n"), it.parts)]
    activity.append({"header": "Gemini Apps", "title": "Gave feedback: Good response",
                     "time": "2026-01-01T00:00:00Z", "products": ["Gemini Apps"]})
    with zipfile.ZipFile(out / "takeout-gemini.zip", "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("Takeout/My Activity/Gemini Apps/MyActivity.json", json.dumps(activity))
        zf.writestr("Takeout/Chrome/History.json", '{"Browser History": []}')

    # Live capture: five chats that are also in the ChatGPT export, plus chats from another site
    rows = []
    for i, it in enumerate(by.get("chatgpt", [])[:5]):
        rows += [{"site": "chatgpt", "conv": f"g{i}", "title": it.title, "ts": int(when.timestamp() * 1000), "text": line}
                 for line, when in zip(it.text.split("\n"), it.parts)]
    for i, it in enumerate(by.get("claude", [])[:4]):
        rows += [{"site": "copilot", "conv": f"k{i}", "title": it.title, "ts": int(when.timestamp() * 1000) + 60000, "text": line}
                 for line, when in zip(it.text.split("\n"), it.parts)]
    (out / "brainplug-capture.json").write_text(
        json.dumps({"format": "brainplug-capture", "version": 1, "items": rows}), encoding="utf-8")

    # Obsidian vault
    vault = out / "MyVault"
    (vault / ".obsidian").mkdir(parents=True, exist_ok=True)
    (vault / ".obsidian" / "app.json").write_text("{}")
    seen: set[str] = set()
    for i, it in enumerate(by.get("obsidian", [])):
        name = it.title if it.title not in seen else f"{it.title} {i}"
        seen.add(it.title)
        links = " ".join(f"[[{l}]]" for l in it.links)
        (vault / f"{name}.md").write_text(
            f"---\ncreated: {it.created.isoformat()}\ntags: [{', '.join(it.tags)}]\n---\n# {it.title}\n\n"
            f"{it.text}\n\nSee also {links}\n", encoding="utf-8")
    (vault / "paper someone else wrote.pdf").write_bytes(tiny_pdf("OTHERWORD text that is not yours at all"))

    # The Brainplug folder inside the vault: memories saved by assistants are read; the notes
    # Brainplug exported itself (Items, Topics, the index) and the empty "About me" are not.
    brain = vault / "Brainplug"
    for sub in ("Memory", "Topics", "Items/ChatGPT"):
        (brain / sub).mkdir(parents=True, exist_ok=True)
    (brain / "Memory" / "2026-01-05 Answer style.md").write_text(
        "---\ncreated: 2026-01-05T10:00:00+00:00\nkind: preference\nsaved_by: Claude\npinned: true\n"
        "tags: [brainplug/memory, brainplug/preference]\n---\n\n# Answer style\n\n"
        "Prefers concise answers with one worked example and no preamble\n", encoding="utf-8")
    (brain / "Memory" / "2026-01-06 Old plan.md").write_text(
        "---\narchived: true\ncreated: 2026-01-06T10:00:00+00:00\n---\n\nOTHERWORD a memory that was archived and must be ignored\n",
        encoding="utf-8")
    (brain / "About me.md").write_text(
        "---\ncreated: 2026-01-01\n---\n# About me\n\n<!-- brainplug: fill this in. -->\n\n- Name:\n- What I do:\n", encoding="utf-8")
    (brain / "Brainplug.md").write_text("# Brainplug\n\nOTHERWORD an index written by the exporter\n", encoding="utf-8")
    (brain / "Topics" / "pandas.md").write_text("# pandas\n\nOTHERWORD a topic page written by the exporter\n", encoding="utf-8")
    (brain / "Items" / "ChatGPT" / "Read CSV.md").write_text("# Read CSV\n\nOTHERWORD a copy of a chat written by the exporter\n", encoding="utf-8")

    # Notion export ("Markdown & CSV"): every other page has no date property
    with zipfile.ZipFile(out / "notion-export.zip", "w", zipfile.ZIP_DEFLATED) as zf:
        for i, it in enumerate(by.get("notion", [])):
            hx = hashlib.md5(str(i).encode()).hexdigest()
            date = f"Created: {it.created.strftime('%B %d, %Y %I:%M %p')}\n" if i % 2 == 0 else ""
            zf.writestr(f"Workspace/{it.title} {hx}.md", f"# {it.title}\n\n{date}Tags: {', '.join(it.tags)}\n\n{it.text}\n")

    # Word documents (in a folder) and PDFs (passed one by one)
    docs = out / "Documents"
    docs.mkdir(exist_ok=True)
    for i, it in enumerate(by.get("word", [])):
        (docs / f"{it.title} {i}.docx").write_bytes(
            tiny_docx(it.text.split(". "), title=it.title, created=it.created.strftime("%Y-%m-%dT%H:%M:%SZ")))
    if pdf:
        for i, it in enumerate(by.get("pdf", [])):
            (out / f"paper {i}.pdf").write_bytes(tiny_pdf(it.text, title=it.title))

    # Gmail mbox: the mail you sent, plus replies from other people
    lines = []
    for i, it in enumerate(by.get("gmail", [])):
        sentences = it.text.split(". ")
        for j, when in enumerate(it.parts):
            body = sentences[j] if j < len(sentences) else it.text
            lines += [f"From {i}@x {when.strftime('%a %b %d %H:%M:%S +0000 %Y')}", f"X-GM-THRID: {1000 + i}",
                      "From: Me <me@example.com>", "To: someone@example.com",
                      f"Subject: {'Re: ' if j else ''}{it.title}", f"Date: {format_datetime(when)}",
                      'Content-Type: text/plain; charset="utf-8"', "", body, "",
                      "On Mon, 3 Mar 2025 at 12:00, Someone <someone@example.com> wrote:", "> earlier text OTHERWORD", ""]
            lines += [f"From r{i}@x {when.strftime('%a %b %d %H:%M:%S +0000 %Y')}", f"X-GM-THRID: {1000 + i}",
                      "Delivered-To: me@example.com", "From: Someone <someone@example.com>",
                      f"Subject: Re: {it.title}", f"Date: {format_datetime(when)}", "", "Reply from someone else OTHERWORD", ""]
    (out / "Sent.mbox").write_text("\n".join(lines), encoding="utf-8")

    # WhatsApp: one exported chat per person, local phone time, both sides
    chats: dict[str, list[str]] = {}
    for it in by.get("whatsapp", []):
        log = chats.setdefault(it.title, [f"1/1/24, 9:00 - Messages and calls are end-to-end encrypted."])
        sentences = it.text.split(". ")
        for j, when in enumerate(it.parts):
            local = when.astimezone(LOCAL)
            mine = (sentences[j] if j < len(sentences) else it.text) + " and I also wanted to tell you one more thing about it"
            log.append(f"{local.day}/{local.month}/{local:%y}, {local.hour}:{local:%M} - Juan: {mine}")
            log.append(f"{local.day}/{local.month}/{local:%y}, {local.hour}:{local:%M} - {it.title}: OTHERWORD sounds good")
            log.append(f"{local.day}/{local.month}/{local:%y}, {local.hour}:{local:%M} - {it.title}: <Media omitted>")
    wa = out / "WhatsApp"
    wa.mkdir(exist_ok=True)
    for person, log in chats.items():
        (wa / f"WhatsApp Chat with {person}.txt").write_text("\n".join(log) + "\n", encoding="utf-8")

    return {k: len(v) for k, v in by.items()}


if __name__ == "__main__":
    print(write_inputs(Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 240))


def write_overlap(out: Path) -> None:
    """One ChatGPT chat in an export and, with newer messages, in a later live capture;
    and two folders that each hold a different note under the same name."""
    out.mkdir(parents=True, exist_ok=True)
    export = [{"id": "c7", "title": "Thesis plan", "create_time": 1735732800.0, "mapping": {
        "a": {"message": {"author": {"role": "user"}, "create_time": 1735732801.0,
                          "content": {"parts": ["outline my thesis on minimum wages and employment"]}}},
        "b": {"message": {"author": {"role": "assistant"}, "create_time": 1735732802.0,
                          "content": {"parts": ["ASSISTANTWORD an outline"]}}},
        "c": {"message": {"author": {"role": "user"}, "create_time": 1735732900.0,
                          "content": {"parts": ["add a chapter on data sources for the thesis"]}}}}}]
    (out / "conversations.json").write_text(json.dumps(export), encoding="utf-8")
    capture = {"format": "brainplug-capture", "version": 1, "items": [
        {"site": "chatgpt", "conv": "c7", "title": "Thesis plan", "ts": 1735732900500,
         "text": "add a chapter on  data sources for the thesis"},
        {"site": "chatgpt", "conv": "c7", "title": "Thesis plan", "ts": 1736000000000,
         "text": "now write the abstract of the thesis"}]}
    (out / "brainplug-capture.json").write_text(json.dumps(capture), encoding="utf-8")
    for name, text in (("A", "notes about the bakery business plan and its costs"),
                       ("B", "notes about marathon training blocks and long runs")):
        (out / name).mkdir(exist_ok=True)
        (out / name / "2025-03-05.md").write_text(f"{text}\n", encoding="utf-8")


def write_sessions(out: Path) -> dict[str, Path]:
    """A Claude Code session and a Codex session, shaped like the real logs, with invented words."""
    claude = out / "claude" / "projects" / "-home-ana-tidepool"
    codex = out / "codex" / "sessions" / "2026" / "03" / "02"
    claude.mkdir(parents=True, exist_ok=True)
    codex.mkdir(parents=True, exist_ok=True)
    sid, cwd = "5f1c2a9e-0000-4000-8000-00000000c1a0", "/home/ana/tidepool"

    def cc(kind, when, **more):
        return {"type": kind, "sessionId": sid, "cwd": cwd, "timestamp": f"2026-03-01T{when}Z", **more}
    lines = [
        {"type": "summary", "summary": "Tide pool sensor dashboard", "leafUuid": "x"},
        cc("user", "10:00:00", message={"role": "user", "content": "build a dashboard for the tide pool salinity sensors"}),
        cc("assistant", "10:00:05", message={"role": "assistant", "content": [{"type": "text", "text": "ASSISTANTWORD sure"}]}),
        cc("user", "10:00:06", message={"role": "user", "content": [{"type": "tool_result", "content": "TOOLWORD output"}]}),
        cc("user", "10:00:07", isMeta=True, message={"role": "user", "content": "[Image: METAWORD]"}),
        cc("user", "10:00:08", message={"role": "user", "content": "<command-name>/clear</command-name> COMMANDWORD"}),
        cc("user", "10:00:09", isSidechain=True, message={"role": "user", "content": "SIDECHAINWORD a subagent prompt"}),
        cc("queue-operation", "10:01:00", operation="enqueue", content="also chart the water temperature per hour"),
        cc("user", "10:02:00", message={"role": "user", "content": "also chart the water temperature per hour"}),
        cc("queue-operation", "10:03:00", operation="enqueue", content="use the key sk-proj-abcdefghijklmnopqrstuvwx1234 for the API"),
        cc("attachment", "10:04:00", attachment={"type": "queued_command", "humanTurn": True, "commandMode": "prompt",
           "origin": {"kind": "human"}, "prompt": [{"type": "image", "source": {}},
                                                  {"type": "text", "text": "the chart in this screenshot is upside down"}]}),
        cc("queue-operation", "10:04:00", operation="enqueue", content="the chart in this screenshot is upside down"),
        cc("attachment", "10:05:00", attachment={"type": "queued_command", "commandMode": "task-notification",
           "origin": {"kind": "task-notification"}, "prompt": "NOTIFYWORD a background task finished"}),
    ]
    (claude / f"{sid}.jsonl").write_text("\n".join(json.dumps(x) for x in lines) + "\n", encoding="utf-8")

    rows = [
        {"timestamp": "2026-03-02T09:00:00Z", "type": "session_meta",
         "payload": {"id": "019c0000-aaaa-7bbb-8ccc-codex0000001", "timestamp": "2026-03-02T09:00:00Z", "cwd": "/home/ana/kelp"}},
        {"timestamp": "2026-03-02T09:00:01Z", "type": "response_item", "payload": {"type": "message", "role": "user",
         "content": [{"type": "input_text", "text": "<environment_context><cwd>/home/ana/kelp</cwd> ENVWORD</environment_context>"}]}},
        {"timestamp": "2026-03-02T09:00:02Z", "type": "response_item", "payload": {"type": "message", "role": "user",
         "content": [{"type": "input_text", "text": "write a script that counts sea urchins in the kelp survey photos"}]}},
        {"timestamp": "2026-03-02T09:00:03Z", "type": "event_msg", "payload": {"type": "user_message",
         "message": "write a script that counts sea urchins in the kelp survey photos"}},
        {"timestamp": "2026-03-02T09:00:09Z", "type": "response_item", "payload": {"type": "message", "role": "assistant",
         "content": [{"type": "output_text", "text": "ASSISTANTWORD done"}]}},
        {"timestamp": "2026-03-02T09:00:10Z", "type": "response_item", "payload": {"type": "reasoning", "summary": []}},
    ]
    path = codex / "rollout-2026-03-02T09-00-00-019c0000-aaaa-7bbb-8ccc-codex0000001.jsonl"
    path.write_text("\n".join(json.dumps(x) for x in rows) + "\n", encoding="utf-8")
    return {"claude": out / "claude", "codex": out / "codex"}


def write_more(out: Path) -> dict[str, Path]:
    """Exports from the apps added in 0.6.0, each in that app's own format. Other people's words, web
    clippings and the assistants' answers say OTHERWORD, so a test can check they were left out."""
    from datetime import datetime, timezone

    out.mkdir(parents=True, exist_ok=True)

    def at(day: int, hour: int = 10, minute: int = 0) -> datetime:
        return datetime(2025, 3, day, hour, minute, tzinfo=timezone.utc)

    # Telegram Desktop › Export Telegram data (JSON): the whole account, which says who you are
    def tg(i, when, name, uid, text, **more):
        return {"id": i, "type": "message", "date": when.astimezone(LOCAL).strftime("%Y-%m-%dT%H:%M:%S"),
                "date_unixtime": str(int(when.timestamp())), "from": name, "from_id": uid, "text": text, **more}
    personal = {"name": "Ana", "type": "personal_chat", "id": 777, "messages": [
        tg(1, at(1, 9), "Juan", "user4242", "Quiero empezar la huerta urbana este fin de semana con semillas de tomate y albahaca"),
        tg(2, at(1, 9, 5), "Ana", "user777", "OTHERWORD me parece genial"),
        tg(3, at(1, 9, 6), "Juan", "user4242", ["Mira esto ", {"type": "link", "text": "https://example.com/huerta"},
                                               " sobre riego por goteo para balcones pequeños"]),
        {"id": 4, "type": "service", "date": "2025-03-01T10:00:00", "date_unixtime": str(int(at(1, 9, 7).timestamp())),
         "actor": "Juan", "actor_id": "user4242", "action": "phone_call"},
        tg(5, at(1, 9, 8), "Juan", "user4242", "OTHERWORD un texto reenviado de otra persona", forwarded_from="Pedro"),
        tg(6, at(2, 11), "Juan", "user4242", "vale"),  # fewer than 12 words that day: no item
    ]}
    group = {"name": "Club de lectura", "type": "private_supergroup", "id": 555, "messages": [
        tg(1, at(3, 18), "Juan", "user4242", "Esta semana leemos el capítulo sobre la memoria y cómo olvidamos lo que no repasamos"),
        tg(2, at(3, 18, 2), "Luis", "user888", "OTHERWORD de acuerdo"),
    ]}
    saved = {"type": "saved_messages", "id": 4242, "messages": [
        tg(1, at(4, 8), "Juan", "user4242", "Idea para la tesis: medir cómo cambia el vocabulario de una persona cuando escribe con inteligencia artificial"),
    ]}
    folder = out / "telegram-export"
    folder.mkdir(exist_ok=True)
    (folder / "result.json").write_text(json.dumps({
        "about": "Here is the data you requested.",
        "personal_information": {"user_id": 4242, "first_name": "Juan", "last_name": "", "username": "@juan"},
        "chats": {"about": "", "list": [personal, group, saved]}, "left_chats": {"about": "", "list": []},
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    # Discord: the data package, which holds only the messages you sent (newer JSON, older CSV)
    with zipfile.ZipFile(out / "package.zip", "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("account/user.json", json.dumps({"id": "42", "username": "juan"}))
        zf.writestr("messages/index.json", json.dumps({"111": "general in Club de Robótica",
                                                       "222": "Direct Message with marta#0", "333": None}))
        zf.writestr("messages/c111/channel.json", json.dumps({"id": "111", "type": 0, "name": "general",
                                                              "guild": {"id": "9", "name": "Club de Robótica"}}))
        zf.writestr("messages/c111/messages.json", json.dumps([
            {"ID": 2, "Timestamp": "2025-03-06 16:05:00", "Contents": "<:party:998877> también probamos la batería de litio", "Attachments": ""},
            {"ID": 1, "Timestamp": "2025-03-06 16:00:00", "Contents": "Hoy montamos el brazo robótico con los servos nuevos <@123456> y calibramos el sensor", "Attachments": ""},
        ], ensure_ascii=False))
        zf.writestr("messages/222/messages.csv", "ID,Timestamp,Contents,Attachments\n"
                    '3,2025-03-07 20:00:00.123000+00:00,"Quedamos mañana para repasar econometría, sobre todo la '
                    'parte de ""heterocedasticidad"", y luego cenamos",\n')

    # Slack: a workspace export, with everyone's messages
    def ts(when):
        return f"{when.timestamp():.6f}"
    with zipfile.ZipFile(out / "slack-export.zip", "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("users.json", json.dumps([
            {"id": "U01", "name": "juan", "real_name": "Juan R", "profile": {"email": "me@example.com", "display_name": "juan"}},
            {"id": "U02", "name": "lucia", "real_name": "Lucía", "profile": {"email": "lucia@example.com"}},
        ], ensure_ascii=False))
        zf.writestr("channels.json", json.dumps([{"id": "C01", "name": "proyecto-app"}]))
        zf.writestr("proyecto-app/2025-03-10.json", json.dumps([
            {"type": "message", "subtype": "channel_join", "user": "U02", "text": "OTHERWORD joined", "ts": ts(at(10, 9))},
            {"type": "message", "user": "U01", "text": "He subido el prototipo de la app de reservas con el calendario "
             "semanal <https://example.com/demo|aquí está la demo>", "ts": ts(at(10, 10))},
            {"type": "message", "user": "U02", "text": "OTHERWORD lo miro", "ts": ts(at(10, 10, 5))},
            {"type": "message", "user": "U01", "text": "Falta revisar los textos &amp; los avisos de error para <@U02>",
             "ts": ts(at(10, 10, 9))},
            {"type": "message", "bot_id": "B1", "text": "OTHERWORD a bot", "ts": ts(at(10, 10, 10))},
        ], ensure_ascii=False))
        zf.writestr("D0ABCDEF1/2025-03-11.json", json.dumps([
            {"type": "message", "user": "U01", "text": "Te mando el presupuesto final del viaje de estudios a Lisboa "
             "con los vuelos y el hotel", "ts": ts(at(11, 12))},
        ], ensure_ascii=False))

    # Evernote (.enex): a clipped web page is someone else's words
    (out / "notes.enex").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE en-export SYSTEM "http://xml.evernote.com/pub/evernote-export4.dtd">\n'
        '<en-export export-date="20250320T120000Z" application="Evernote" version="10.0">\n'
        "<note><title>Plan de estudio &amp; repaso</title><created>20250312T090000Z</created><updated>20250313T090000Z</updated>"
        "<tag>universidad</tag><tag>exámenes</tag><note-attributes><author>Juan</author></note-attributes>"
        '<content><![CDATA[<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n'
        '<!DOCTYPE en-note SYSTEM "http://xml.evernote.com/pub/enml2.dtd">\n'
        "<en-note><div>Repasar microeconomía los lunes y estadística los miércoles.</div>"
        '<div><en-todo checked="true"/>Hacer los ejercicios del tema tres</div><br/></en-note>]]></content>'
        '<resource><data encoding="base64">T1RIRVJXT1JE</data><mime>image/png</mime></resource></note>\n'
        "<note><title>Artículo guardado</title><created>20250314T090000Z</created><note-attributes><source>web.clip7</source>"
        "<source-url>https://example.com/a</source-url></note-attributes><content><![CDATA[<en-note><div>OTHERWORD el texto "
        "de una página web que no escribí yo</div></en-note>]]></content></note>\n"
        "<note><title>Ideas para el TFG</title><created>20250315T200000Z</created><content><![CDATA[<en-note><p>Analizar "
        "cómo cambian los precios del alquiler cerca de las nuevas líneas de metro &lt;2015-2025&gt;</p></en-note>]]>"
        "</content></note>\n</en-export>\n", encoding="utf-8")

    # Google Keep, in Google Takeout: one JSON file per note
    with zipfile.ZipFile(out / "takeout-keep.zip", "w", zipfile.ZIP_DEFLATED) as zf:
        usec = lambda when: int(when.timestamp() * 1_000_000)  # noqa: E731
        zf.writestr("Takeout/Keep/Lista de la compra.json", json.dumps({
            "color": "DEFAULT", "isTrashed": False, "isPinned": False, "isArchived": False, "title": "Lista de la compra",
            "listContent": [{"text": "harina integral para el pan", "isChecked": False}, {"text": "levadura fresca", "isChecked": True}],
            "userEditedTimestampUsec": usec(at(18, 19)), "createdTimestampUsec": usec(at(17, 19)),
            "labels": [{"name": "Casa"}]}, ensure_ascii=False))
        zf.writestr("Takeout/Keep/Lista de la compra.html", "<html>OTHERWORD</html>")
        zf.writestr("Takeout/Keep/Idea.json", json.dumps({
            "color": "YELLOW", "isTrashed": False, "title": "", "textContent": "Montar un club de debate sobre "
            "tecnología y ética en la facultad https://example.com", "userEditedTimestampUsec": usec(at(19, 8))}, ensure_ascii=False))
        zf.writestr("Takeout/Keep/Borrada.json", json.dumps({
            "isTrashed": True, "title": "Borrada", "textContent": "OTHERWORD una nota que estaba en la papelera",
            "userEditedTimestampUsec": usec(at(19, 9))}))

    # Day One: the JSON export, which escapes Markdown characters
    with zipfile.ZipFile(out / "dayone-export.zip", "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("Diario.json", json.dumps({"metadata": {"version": "1.0"}, "entries": [
            {"uuid": "A1", "creationDate": "2025-03-16T21:00:00Z", "timeZone": "Europe/Madrid", "tags": ["diario"],
             "text": "# Un buen día\n\nHoy terminé el primer borrador del ensayo sobre ciudades caminables\\. "
                     "![](dayone-moment://XYZ)\n\n#escritura"},
            {"uuid": "A2", "creationDate": "2025-03-17T22:00:00Z", "text": "Corto", "tags": []},
        ]}, ensure_ascii=False))
        zf.writestr("photos/XYZ.jpeg", b"\xff\xd8")

    # Kindle: My Clippings.txt, with a highlight made longer, a bookmark and a Spanish entry
    clip = lambda book, meta, text: f"{book}\n- {meta}\n\n{text}\n==========\n"  # noqa: E731
    (out / "My Clippings.txt").write_text("\ufeff" + "".join([
        clip("Sapiens (Yuval Noah Harari)", "Your Highlight on page 45 | Location 680-682 | Added on Tuesday, March 18, 2025 10:22:11 PM",
             "The cognitive revolution"),
        clip("Sapiens (Yuval Noah Harari)", "Your Highlight on page 45 | Location 680-684 | Added on Tuesday, March 18, 2025 10:23:00 PM",
             "The cognitive revolution changed how humans cooperate in large groups"),
        clip("Sapiens (Yuval Noah Harari)", "Your Note on page 45 | Location 684 | Added on Tuesday, March 18, 2025 10:24:00 PM",
             "Relacionarlo con la confianza en la clase de economía"),
        clip("Sapiens (Yuval Noah Harari)", "Your Bookmark on page 50 | Location 700 | Added on Tuesday, March 18, 2025 10:30:00 PM", ""),
        clip("Cien años de soledad (Gabriel García Márquez)",
             "La subrayado en la página 12 | posición 150-152 | Añadido el miércoles, 19 de marzo de 2025 8:15:00",
             "Muchos años después, frente al pelotón de fusilamiento"),
    ]), encoding="utf-8")

    # Roam Research: the JSON export, a list of pages with nested blocks
    with zipfile.ZipFile(out / "Roam-Export-1742500000000.zip", "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("mi-grafo.json", json.dumps([
            {"title": "Proyecto huerta", "uid": "p1", "create-time": int(at(14, 11).timestamp() * 1000), "children": [
                {"string": "Plantar [[Tomates]] y #albahaca en primavera", "uid": "b1",
                 "create-time": int(at(14, 11).timestamp() * 1000), "children": [
                     {"string": "Riego por goteo ((b9xYz-1)) cada dos días", "uid": "b2"}]}]},
            {"title": "March 20th, 2025", "uid": "d1", "children": [
                {"string": "Reunión con el tutor sobre el #[[trabajo de fin de grado]] y la bibliografía", "uid": "b3"}]},
        ], ensure_ascii=False))

    # Bear and other apps: TextBundle folders, and a TextPack (a zipped TextBundle)
    bundle = out / "Bear" / "Ideas de negocio.textbundle"
    bundle.mkdir(parents=True, exist_ok=True)
    (bundle / "text.md").write_text("# Ideas de negocio\n\nUna app que reserve pistas de pádel en la universidad\n", encoding="utf-8")
    (bundle / "info.json").write_text('{"version": 2}', encoding="utf-8")
    with zipfile.ZipFile(out / "Bear" / "Viaje.textpack", "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("Viaje.textbundle/text.md", "Lista de cosas para el viaje a Lisboa en primavera con amigos\n")
        zf.writestr("Viaje.textbundle/info.json", '{"version": 2}')

    # Gemini CLI (~/.gemini/tmp/<project>/): logs.json lists what you typed; a saved chat has both sides
    project = out / "gemini-tmp" / "4f1c2a9b"
    (project / "chats").mkdir(parents=True, exist_ok=True)
    (project / "logs.json").write_text(json.dumps([
        {"sessionId": "s1", "messageId": 0, "type": "user", "timestamp": "2025-03-21T10:00:00.000Z",
         "message": "Explícame cómo funciona el descenso de gradiente con un ejemplo sencillo en Python"},
        {"sessionId": "s1", "messageId": 1, "type": "user", "timestamp": "2025-03-21T10:10:00.000Z", "message": "/quit"},
        {"sessionId": "s2", "messageId": 0, "type": "user", "timestamp": "2025-03-22T09:00:00.000Z",
         "message": "Revisa este script, falla al leer el CSV con acentos; la clave es sk-abcdefghijklmnopqrstuvwxyz123456"},
    ], ensure_ascii=False), encoding="utf-8")
    (project / "chats" / "session-2025-03-21T10-00-s1.json").write_text(json.dumps({
        "sessionId": "s1", "projectHash": "4f1c2a9b", "startTime": "2025-03-21T10:00:00.000Z",
        "lastUpdated": "2025-03-21T10:06:00.000Z", "messages": [
            {"id": "m1", "timestamp": "2025-03-21T10:00:00.000Z", "type": "user",
             "content": "Explícame cómo funciona el descenso de gradiente con un ejemplo sencillo en Python"},
            {"id": "m2", "timestamp": "2025-03-21T10:00:05.000Z", "type": "gemini", "content": "OTHERWORD respuesta"},
            {"id": "m3", "timestamp": "2025-03-21T10:05:00.000Z", "type": "user",
             "content": [{"text": "Ahora con momentum y una tasa de aprendizaje que vaya bajando"}]},
        ]}, ensure_ascii=False), encoding="utf-8")

    # LM Studio (~/.lmstudio/conversations/)
    lm = out / "lmstudio"
    lm.mkdir(exist_ok=True)
    (lm / "1742600000000.conversation.json").write_text(json.dumps({
        "name": "Receta de pan", "createdAt": 1742600000000, "messages": [
            {"versions": [{"type": "singleStep", "role": "user", "content": [
                {"type": "text", "text": "Dame una receta de pan integral con masa madre para principiantes"}]}],
             "currentlySelected": 0},
            {"versions": [{"type": "multiStep", "role": "assistant", "steps": [
                {"type": "contentBlock", "content": [{"type": "text", "text": "OTHERWORD claro"}]}]}], "currentlySelected": 0},
        ]}, ensure_ascii=False), encoding="utf-8")

    # A vault with notes marked private, and rules that leave a folder and a word out
    vault = out / "Vault"
    (vault / ".obsidian").mkdir(parents=True, exist_ok=True)
    (vault / ".obsidian" / "app.json").write_text("{}")  # a real vault has settings in it
    (vault / "Diario").mkdir(exist_ok=True)
    (vault / "Brainplug").mkdir(exist_ok=True)
    (vault / "Plan de verano.md").write_text("---\ncreated: 2025-03-23\n---\nViajar a Oporto y aprender a hacer surf en "
                                             "la costa\n", encoding="utf-8")
    (vault / "Salud.md").write_text("---\ncreated: 2025-03-24\nprivate: true\n---\nCita con el médico para revisar la "
                                    "rodilla después del partido\n", encoding="utf-8")
    (vault / "Cuentas.md").write_text("---\ncreated: 2025-03-25\n---\nLo que gasto cada mes en el piso compartido "
                                      "#privado\n", encoding="utf-8")
    (vault / "Diario" / "2025-03-26.md").write_text("OTHERWORD un día de diario que quiero dejar fuera\n", encoding="utf-8")
    (vault / "Regalo.md").write_text("---\ncreated: 2025-03-27\n---\nOTHERWORD comprar el regalo sorpresa para "
                                     "el cumpleaños de Ana\n", encoding="utf-8")
    (vault / "Claves.md").write_text("---\ncreated: 2025-03-28\n---\nEl token del bot es ghp_abcdefghijklmnopqrstuvwxyz0123456789 "
                                     "y no hay que compartirlo\n", encoding="utf-8")
    (vault / "Brainplug" / "Excluded.md").write_text("# Left out of Brainplug\n\n- folder: `Diario`\n- word: `sorpresa`\n",
                                                     encoding="utf-8")
    return {"telegram": folder, "vault": vault, "gemini": out / "gemini-tmp", "lmstudio": lm}
