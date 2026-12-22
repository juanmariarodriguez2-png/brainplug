"""Command line interface.

    python -m brainplug app                      # drag-and-drop in your browser
    python -m brainplug desktop                  # the same, in a window that keeps your brainplug
    python -m brainplug build export.zip ~/Vault Sent.mbox -o my_brain.html
    python -m brainplug sync --init export.zip ~/Vault && python -m brainplug sync --watch
    python -m brainplug brain ~/Vault            # a memory your AI can read and write
    python -m brainplug mcp --brain ~/Vault export.zip
    python -m brainplug connect ~/Vault          # add it to Claude, Cursor, Codex… on this computer
    python -m brainplug share ~/Shared ~/Vault   # several computers, one brain, through a folder they share
    python -m brainplug doctor ~/Vault           # check that everything works
    python -m brainplug log ~/Vault              # what your assistants read from your brain
    python -m brainplug demo --open
"""

from __future__ import annotations

import argparse
import codecs
import json
import os
import sys
import webbrowser
from pathlib import Path

from . import __version__, analysis, demo
from .pipeline import Options, describe, load, local_tz, run  # noqa: F401  (re-exported)
from .render import render

INPUT_HELP = ("any mix of: ChatGPT/Claude export (.zip or conversations.json), Gemini Takeout (.zip or "
              "MyActivity.json), Obsidian vault or notes folder (Bear and Ulysses TextBundles too), Notion export .zip, "
              "Gmail .mbox, WhatsApp chat (.txt or .zip), Telegram result.json, Discord or Slack export (.zip or "
              "folder), Evernote .enex, Google Keep Takeout, Day One .json, Kindle My Clippings.txt, Roam .json, "
              "Word and PDF files, a Brainplug capture .json")


SHARE_HELP = ("several computers, one brain: also write what is read on this computer into the vault, a folder your "
              "computers share, and read what the others wrote there")


def _renames(pairs: list[str] | None) -> dict[int, str]:
    out = {}
    for pair in pairs or []:
        key, _, value = pair.partition("=")
        if not key.strip().isdigit() or not value.strip():
            raise SystemExit(f"--rename expects N=Name (got {pair!r})")
        out[int(key) - 1] = value.strip()  # people count topics from 1
    return out


def _options(args) -> Options:
    return Options(
        inputs=list(args.inputs), out=args.out, me=list(args.me or []), pdf=args.pdf, notion=args.notion,
        sessions=args.sessions,
        topics=args.topics, private=args.private, rename=_renames(args.rename), title=args.title,
        lang=args.lang, tz=args.tz, vault=args.vault, json=args.json, dataset=args.dataset,
    )


def safe_output(streams=None, windows: bool = os.name == "nt") -> None:
    """Printing must never fail. Windows gives pipes and files its old code page (cp1252 and the like), which
    has no ✓ or →, so an assistant running `brainplug doctor` got a UnicodeEncodeError. There, write UTF-8, as
    Python itself will by default from 3.15 and as the programs reading the output expect. In a console that
    is not UTF-8, or elsewhere, keep the encoding and replace what it cannot show."""
    for stream in streams or (sys.stdout, sys.stderr):
        try:
            if codecs.lookup(stream.encoding).name == "utf-8":
                continue
            errors = stream.errors if stream.errors != "strict" else "replace"
            if windows and not stream.isatty():
                stream.reconfigure(encoding="utf-8", errors=errors)
            else:
                stream.reconfigure(errors=errors)
        except (AttributeError, LookupError, OSError, TypeError, ValueError):
            pass  # not an ordinary text stream (none at all, or a program's own): leave it as it is


def main(argv: list[str] | None = None) -> int:
    safe_output()
    ap = argparse.ArgumentParser(
        prog="brainplug",
        description="A second brain for you and your AI assistants: a 3D map of everything you write and a memory they plug into.",
    )
    ap.add_argument("--version", action="version", version=f"brainplug {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("-o", "--out", default="brainplug.html", help="output HTML file")
        p.add_argument("--topics", type=int, help="number of topics (default: automatic)")
        p.add_argument("--private", action="store_true",
                       help="leave titles and text out of the HTML (safe to share)")
        p.add_argument("--rename", action="append", metavar="N=NAME",
                       help="rename topic N as listed in the terminal, e.g. --rename 2=Python")
        p.add_argument("--title", default="My Brainplug", help="title shown on the page")
        p.add_argument("--lang", choices=["en", "es"], default="en", help="page language")
        p.add_argument("--tz", help="time zone, e.g. Europe/Madrid (default: this computer's)")
        p.add_argument("--open", action="store_true", help="open the result in your browser")

    def reading(p):
        p.add_argument("--me", action="append", metavar="EMAIL_OR_NAME",
                       help="who you are: your email (Gmail, Slack) or your name as shown in WhatsApp or "
                            "Telegram; repeatable")
        p.add_argument("--pdf", action="store_true",
                       help="also read PDFs found inside folders and ZIPs (PDFs you pass directly always count)")
        p.add_argument("--notion", action="store_true",
                       help="also read Notion through its API, with real creation dates (set NOTION_TOKEN)")
        p.add_argument("--sessions", action="store_true",
                       help="also read your Claude Code, Codex, Gemini CLI and LM Studio chats on this computer "
                            "(only what you typed)")

    def extras(p):
        p.add_argument("--vault", metavar="DIR",
                       help="also write Markdown notes (topics, chats, links) into this Obsidian vault")
        p.add_argument("--json", metavar="FILE", help="also save the analysis as JSON")
        p.add_argument("--dataset", metavar="FILE",
                       help="also save your words as a redacted JSON Lines dataset (read it before sharing)")

    b = sub.add_parser("build", help="build from your own files")
    b.add_argument("inputs", nargs="*", help=INPUT_HELP)
    reading(b), extras(b), common(b)

    d = sub.add_parser("demo", help="build from synthetic demo data")
    d.add_argument("-n", type=int, default=600, help="number of fake items")
    d.add_argument("--json", metavar="FILE", help="also save the analysis as JSON")
    common(d)

    a = sub.add_parser("app", help="open the drag-and-drop app in your browser")
    a.add_argument("--port", type=int, default=8765)
    a.add_argument("--no-browser", action="store_true", help="do not open the browser")

    sub.add_parser("desktop", help="open Brainplug in its own window, which keeps your brainplug (needs brainplug[desktop])")

    s = sub.add_parser("sync", help="rebuild from the inputs saved in brainplug.json; --watch keeps it up to date")
    s.add_argument("inputs", nargs="*", help="with --init: " + INPUT_HELP)
    s.add_argument("--init", action="store_true", help="save these inputs and options to brainplug.json")
    s.add_argument("--config", default="brainplug.json", help="settings file (default: ./brainplug.json)")
    s.add_argument("--watch", action="store_true", help="keep running and rebuild when something changes")
    s.add_argument("--every", type=float, default=30, metavar="SECONDS", help="how often --watch looks for changes")
    reading(s), extras(s), common(s)

    g = sub.add_parser("brain", help="set up a memory your AI assistants can read and write, inside your vault")
    g.add_argument("vault", help="your Obsidian vault, or any folder; a Brainplug/ folder is created inside")
    g.add_argument("inputs", nargs="*", help="with --context: exports to include as well")
    g.add_argument("--context", action="store_true", help="print the briefing, to paste into an assistant without MCP")
    g.add_argument("--remember", metavar="TEXT", help="save a memory yourself, from the terminal")
    g.add_argument("--kind", choices=["note", "fact", "preference", "decision", "project"], default="note")
    g.add_argument("--pin", action="store_true", help="with --remember: make it part of the briefing")
    g.add_argument("--review", action="store_true",
                   help="approve or archive the preferences assistants saved, which wait for your yes")
    g.add_argument("--draft-about", action="store_true",
                   help='write a draft of your "About me" note from your writing (only while it is empty)')
    g.add_argument("--lang", choices=["en", "es"], default="en", help='language of the "About me" template')
    g.add_argument("--tz", help="time zone, e.g. Europe/Madrid (default: this computer's)")
    reading(g)

    m = sub.add_parser("mcp", help="serve your brain to your AI assistants (Model Context Protocol)")
    m.add_argument("inputs", nargs="*", help=INPUT_HELP)
    m.add_argument("--brain", metavar="DIR",
                   help="your vault: it is read, and assistants can save memories in DIR/Brainplug/Memory")
    m.add_argument("--topics", type=int, help="number of topics (default: automatic)")
    m.add_argument("--tz", help="time zone, e.g. Europe/Madrid (default: this computer's)")
    m.add_argument("--share", action="store_true", help=SHARE_HELP)
    m.add_argument("--device", metavar="NAME", default="", help="with --share: this computer's name (default: its own)")
    m.add_argument("--no-cache", action="store_true",
                   help="do not keep the index in this computer's cache folder (slower starts)")
    m.add_argument("--client", metavar="NAME", default="",
                   help="the assistant that starts this server, as `brainplug log` names it (connect sets it)")
    m.add_argument("--no-log", action="store_true",
                   help="do not note what assistants read in the access log (also: BRAINPLUG_NO_LOG=1)")
    reading(m)

    c = sub.add_parser("connect", help="add your brain to the AI assistants on this computer (Claude, Cursor, Codex…)")
    c.add_argument("vault", nargs="?", help="your vault (default: the Obsidian vault opened most recently)")
    c.add_argument("inputs", nargs="*", help="exports to include as well, e.g. chatgpt-export.zip")
    c.add_argument("--only", help="comma-separated: claude-desktop, claude-code, cursor, codex, windsurf, gemini, vscode, lmstudio")
    c.add_argument("--sessions", action="store_true",
                   help="also read your Claude Code, Codex, Gemini CLI and LM Studio chats")
    c.add_argument("--pdf", action="store_true",
                   help="also read the PDFs inside your vault, which are often other people's writing")
    c.add_argument("--share", action="store_true", help=SHARE_HELP)
    c.add_argument("--device", metavar="NAME", default="", help="with --share: this computer's name (default: its own)")
    c.add_argument("--print", dest="dry", action="store_true", help="show what would change, and change nothing")

    sh = sub.add_parser("share", help="bring several computers together: write what this one has into a shared folder")
    sh.add_argument("vault", help="the folder your computers share (synced, or on a USB stick)")
    sh.add_argument("inputs", nargs="*", help="what to read on this computer: " + INPUT_HELP)
    sh.add_argument("--device", metavar="NAME", default="", help="this computer's name (default: its own)")
    reading(sh)

    dr = sub.add_parser("doctor", help="check that your brain answers and your assistants are connected")
    dr.add_argument("vault", nargs="?", help="your vault (default: the Obsidian vault opened most recently)")

    lg = sub.add_parser("log", help="what your assistants read from your brain, as noted on this computer")
    lg.add_argument("vault", nargs="?", help="only what was read from this vault (default: every brain)")
    lg.add_argument("--limit", type=int, default=40, metavar="N", help="how many of the latest calls to show")
    lg.add_argument("--clear", action="store_true", help="delete the whole log")

    args = ap.parse_args(argv)

    if args.cmd == "connect":
        from .connect import connect
        only = [s.strip() for s in (args.only or "").split(",") if s.strip()] or None
        return connect(args.vault, args.inputs, only=only, sessions=args.sessions, dry=args.dry, pdf=args.pdf,
                       share=args.share, device=args.device)
    if args.cmd == "doctor":
        from .connect import doctor
        return doctor(args.vault)
    if args.cmd == "log":
        from . import access
        return access.show(str(Path(args.vault).expanduser().resolve()) if args.vault else "", args.limit, args.clear)

    if args.cmd == "share":
        from . import devices
        shared = Path(args.vault).expanduser()
        if not shared.is_dir():
            ap.error(f"{args.vault} does not exist. Check the path, or create the folder first.")
        root = shared.resolve()
        if not args.sessions and not args.notion and all(
                Path(p).expanduser().resolve().is_relative_to(root) for p in args.inputs):
            ap.error("say what to read on this computer, e.g.: brainplug share <shared folder> <your notes> --sessions")
        name = devices.clean_name(args.device) or devices.default_name()
        try:
            items = devices.load(Options(inputs=list(args.inputs), me=list(args.me or []), pdf=args.pdf,
                                         notion=args.notion, sessions=args.sessions), root, name)
        except (FileNotFoundError, ValueError) as err:
            ap.error(str(err))
        print(f"Computers in {root}:")
        for row in devices.listed(root):
            print(f"  {row['device']}{' (this one)' if row['device'] == name else ''}: {row['items']} items, "
                  f"last change {row['saved'][:10]}")
        print(f"Together: {len(items)} items, each one once.")
        return 0

    if args.cmd == "app":
        from .app import serve
        return serve(args.port, open_browser=not args.no_browser)

    if args.cmd == "desktop":
        from .desktop import run as open_window
        return open_window()

    if args.cmd == "demo":
        items = demo.generate(n=args.n)
        print(describe(items))
        payload = analysis.analyse(items, tz=local_tz(args.tz), n_topics=args.topics or 9, private=args.private,
                                   rename=_renames(args.rename),
                                   title="Demo Brainplug" if args.title == "My Brainplug" else args.title)
        print(f"Found {len(payload['topics'])} topics: " + ", ".join(t["name"] for t in payload["topics"]))
        out = render(payload, args.out, lang=args.lang)
        if args.json:
            Path(args.json).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        print(f"Saved {out.resolve()}")
        if args.open:
            webbrowser.open(out.resolve().as_uri())
        return 0

    if args.cmd in ("mcp", "brain"):
        from . import memory
        from .agent import Brain, cache_file, make_server
        vault = getattr(args, "brain", None) or getattr(args, "vault", None)
        if args.cmd == "mcp" and not args.inputs and not args.notion and not vault and not args.sessions:
            ap.error("mcp needs your vault or your files, e.g.: brainplug mcp --brain ~/Vault export.zip")
        if vault and not Path(vault).expanduser().is_dir():
            if args.cmd == "mcp" or args.remember or args.review or args.context or args.draft_about:
                ap.error(f'{vault} does not exist. Check the path; to start a new, empty brain there, '
                         f'run: brainplug brain "{vault}"')
            print(f"Creating a new folder for your brain: {Path(vault).expanduser().resolve()}")
        if args.cmd == "brain" and args.remember:
            path = memory.remember(vault, args.remember, kind=args.kind, pin=args.pin, source="me")
            print(f"Saved {path.resolve()}")
            return 0
        if args.cmd == "brain" and args.review:
            return review(vault)
        log = lambda text: print(text, file=sys.stderr)  # noqa: E731  (stdout belongs to the protocol)
        inputs = list(args.inputs)
        if vault:
            base = memory.init(vault, getattr(args, "lang", "en"))
            vault = str(Path(vault).expanduser().resolve())
            if vault not in [str(Path(p).expanduser().resolve()) for p in inputs]:
                inputs.insert(0, vault)
        if args.sessions:  # watched like any other folder, so new sessions come in as you work
            from .sources import session_folders
            inputs += [str(p) for p in session_folders() if str(p) not in inputs]
        missing = next((p for p in inputs if not Path(p).expanduser().exists()), None)
        if missing:
            ap.error(f"Not found: {missing}")
        if args.cmd == "brain" and not args.context and not args.draft_about:
            from .connect import server_command
            command, server = server_command(vault)
            print(f"Your brain lives in {base}\n"
                  f"  About me.md   a few lines about you; assistants read them at the start of a conversation\n"
                  f"  Memory/       what assistants are asked to remember, one note each\n\n"
                  f"Connect your assistants (Claude Desktop, Claude Code, Cursor, Codex…) in one step:\n"
                  f"  brainplug connect \"{vault}\"\n\n"
                  f"Or by hand. Claude Code:\n"
                  f"  claude mcp add --scope user brainplug -- \"{command}\" {' '.join(server)}\n"
                  f"Claude Desktop (Settings > Developer > Edit Config):\n"
                  f"  {json.dumps({'mcpServers': {'brainplug': {'command': command, 'args': server}}})}\n\n"
                  f"Add your exports after the folder to make them part of the brain:\n"
                  f"  brainplug mcp --brain \"{vault}\" chatgpt-export.zip Sent.mbox\n\n"
                  f"For an assistant without MCP, print a briefing to paste:\n"
                  f"  brainplug brain \"{vault}\" --context")
            return 0
        o = Options(inputs=inputs, me=list(args.me or []), pdf=args.pdf, notion=args.notion)
        if args.cmd == "brain":  # --context or --draft-about: read everything now
            try:
                items = load(o, log)
            except (FileNotFoundError, ValueError) as err:
                ap.error(str(err))
            log(describe(items))
            brain = Brain(items, tz=local_tz(args.tz), vault=vault)
            if args.draft_about:
                if brain.payload is None:
                    print("There is not enough written yet to draft it: add your notes or exports after the vault.")
                    return 1
                path, draft, written = memory.draft_profile(vault, brain.payload)
                print((f"Wrote a draft into {path}. Check it, and fill in the rest:\n" if written else
                       f"{path} is already filled in, so it was left as it is. A draft to compare:\n") + draft)
            if args.context:
                print(brain.context())
            return 0
        quiet = lambda text: None  # noqa: E731
        device, own = "", None
        if args.share:
            if not vault:
                ap.error("--share needs the folder your computers share: --brain <folder>")
            from . import devices
            device = devices.clean_name(args.device) or devices.default_name()
            own = [devices.part_file(vault, device), devices.readable_dir(vault, device)]
        read = (lambda: devices.load(o, vault, device, quiet)) if device else (lambda: load(o, quiet))
        key = json.dumps({"inputs": [str(Path(p).expanduser().resolve()) for p in inputs], "me": o.me,
                          "pdf": o.pdf, "notion": o.notion, "topics": args.topics, "tz": args.tz,
                          **({"share": device} if device else {})}, sort_keys=True)
        from .access import AccessLog
        noted = None if args.no_log or os.environ.get("BRAINPLUG_NO_LOG") else AccessLog(client=args.client, brain=vault or "")
        brain = Brain(tz=local_tz(args.tz), n_topics=args.topics, vault=vault, loader=read,
                      watch=inputs, cache=None if args.no_cache else cache_file(key), log=log, access=noted,
                      ignore=own).start()
        log("Brainplug is answering; your files are read in the background"
            + (f", and memories go to {vault}" if vault else "") + ".")
        make_server(brain).run()
        return 0

    try:
        if args.cmd == "sync":
            from . import sync
            if args.init:
                if not args.inputs and not args.notion and not args.sessions:
                    ap.error("sync --init needs your files and folders")
                path = sync.write_config(_options(args), args.config)
                print(f"Saved {path.resolve()}. Now run: brainplug sync   (or: brainplug sync --watch)")
                return 0
            if args.inputs:
                ap.error("to change the inputs, run sync --init again (or edit brainplug.json)")
            if args.watch:
                print(f"Watching the inputs in {args.config} every {args.every:g} s. Press Ctrl+C to stop.")
                try:
                    sync.watch(args.config, every=args.every)
                except KeyboardInterrupt:
                    print("\nStopped.")
                return 0
            o = sync.read_config(args.config)
        else:
            if not args.inputs and not args.notion and not args.sessions:
                ap.error("build needs at least one file or folder (or --notion, --sessions)")
            o = _options(args)
        run(o)
    except (FileNotFoundError, ValueError) as err:
        ap.error(str(err))
    if args.open:
        webbrowser.open(Path(o.out).resolve().as_uri())
    return 0


def review(vault: str) -> int:
    """Go through the preferences assistants saved, which wait for your approval."""
    from . import memory
    waiting = memory.pending(vault)
    if not waiting:
        print("Nothing waits for your approval.")
        return 0
    print(f"{len(waiting)} preference(s) saved by assistants wait for your approval. "
          "Approved ones become part of every briefing.\n")
    for m in waiting:
        print(f"{m['created'][:10]} · saved by {m['by'] or 'an assistant'} · {m['kind']}\n  "
              + " ".join(m["text"].split())[:400])
        try:
            answer = input("Approve it? [y]es / [n]o, archive it / anything else: later  ").strip().lower()
        except EOFError:
            break
        if answer.startswith(("y", "s")):  # yes / sí
            memory.approve(vault, m["name"])
            print("  approved\n")
        elif answer.startswith("n"):
            memory.forget(vault, m["name"])
            print("  archived (the note stays in your vault)\n")
        else:
            print("  left for later\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
