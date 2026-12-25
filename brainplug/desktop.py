"""Brainplug as a desktop app: a window of its own that keeps your brainplug between one day and the next.

    brainplug desktop          # or the installed app: Start menu › Brainplug

It is the same engine as ``brainplug app``, in a native window (pywebview: WebView2 on Windows, WebKit on a
Mac, GTK or Qt on Linux) instead of a browser tab. It differs in three ways:

* it remembers which files and folders make up your brainplug, and reads them where they are, without copying;
* it opens on the brainplug you already have, and updates it with one button;
* it connects your AI assistants (what ``brainplug connect`` does) without a terminal.

Everything stays on this computer: the page is served on 127.0.0.1 to this window only, with a secret token.
"""

from __future__ import annotations

import json
import os
import secrets
import shutil
import socketserver
import sys
import threading
import urllib.request
from dataclasses import fields
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import __version__, access, analysis, memory, sources
from . import connect as assistants
from .app import make_handler
from .pipeline import Options, load, local_tz
from .render import render
from .sync import fingerprint

PAGE = Path(__file__).parent / "templates" / "desktop.html"
SETTINGS, MAP, RUNNING = "settings.json", "brainplug.html", "running.json"
# what the page may set; the rest of Options (output paths and so on) is not its business
CHOICES = ("inputs", "me", "pdf", "sessions", "topics", "private", "title", "lang")


def data_dir() -> Path:
    """Where the app keeps your brainplug: this user's own data folder, never a synced one."""
    if os.environ.get("BRAINPLUG_DATA"):
        return Path(os.environ["BRAINPLUG_DATA"]).expanduser()
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Brainplug"
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "Brainplug" / "app"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "brainplug"


def _write(path: Path, data: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    if os.name != "nt":
        os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def _read(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


class Desk:
    """The app's state: the brainplug on disk, and the window that shows it."""

    def __init__(self, folder: str | Path | None = None):
        self.folder = access.private_dir(Path(folder) if folder else data_dir())
        self.token = secrets.token_urlsafe(18)
        self.map_token = secrets.token_urlsafe(18)  # opens the map and nothing else: the map's own page sees it
        self.window = None  # set by run(); without one there are no native dialogs
        self.building = threading.Lock()

    # what `app.make_handler` needs besides the token
    result = None

    # -------------------------------------------------------- the brainplug
    def options(self, chosen: dict | None = None) -> Options:
        saved = _read(self.folder / SETTINGS).get("options") if chosen is None else chosen
        saved = saved if isinstance(saved, dict) else {}
        known = {f.name for f in fields(Options)} & set(CHOICES)
        o = Options(**{k: v for k, v in saved.items() if k in known and v is not None})
        o.inputs = list(dict.fromkeys(str(Path(p.strip().strip('"')).expanduser()) for p in o.inputs if p.strip()))
        return o

    def _watched(self, o: Options) -> list[str]:
        return o.inputs + ([str(p) for p in sources.session_folders()] if o.sessions else [])

    def state(self) -> dict:
        saved = _read(self.folder / SETTINGS)
        o = self.options()
        has_map = (self.folder / MAP).exists()
        known = [str(p) for p in assistants.obsidian_vaults()]
        return {
            "ok": True, "version": __version__, "built": saved.get("built") if has_map else None,
            # drawn by another version of Brainplug: the page draws it again, so that what is new shows
            "outdated": has_map and saved.get("version") != __version__,
            "items": saved.get("items", 0), "sources": saved.get("sources", []), "notes": saved.get("notes", []),
            "options": {k: getattr(o, k) for k in CHOICES},
            "suggested": [p for p in known if p not in o.inputs][:1],
        }

    def changed(self) -> bool:
        """Has any of the files changed since the brainplug was built?"""
        saved = _read(self.folder / SETTINGS)
        return bool(saved.get("built")) and fingerprint(self._watched(self.options())) != saved.get("fingerprint")

    def build(self, chosen: dict | None = None) -> dict:
        """Read the files and save the map. The one there was stays until the new one is complete."""
        if not self.building.acquire(blocking=False):
            raise ValueError("Your brainplug is already being built.")
        try:
            o = self.options(chosen)
            if not o.inputs and not o.sessions:
                raise ValueError("Add at least one file or folder first.")
            missing = [p for p in o.inputs if not Path(p).exists()]
            if missing:  # an unplugged disk must not quietly empty the map
                raise FileNotFoundError("Not found: " + ", ".join(missing))
            seen = fingerprint(self._watched(o))
            notes: list[str] = []
            items = load(o, notes.append)
            payload = analysis.analyse(items, tz=local_tz(o.tz), n_topics=o.topics, private=o.private,
                                       title=o.title, names=sources.topic_names_in(o.inputs))
            tmp = render(payload, self.folder / (MAP + ".tmp"), lang=o.lang)
            if os.name != "nt":
                os.chmod(tmp, 0o600)
            os.replace(tmp, self.folder / MAP)
            _write(self.folder / SETTINGS, {
                "options": {k: getattr(o, k) for k in CHOICES}, "fingerprint": seen, "items": len(items),
                "version": __version__,
                "built": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "sources": payload["numbers"]["sources"], "notes": notes,
            })
            return self.state()
        finally:
            self.building.release()

    # ------------------------------------------------------ the assistants
    def assistants(self) -> dict:
        """The assistants on this computer, whether each has Brainplug, and the folder they use as memory."""
        found: dict[str, bool] = {}
        vault = ""
        for client in assistants.clients():
            if not client.found():
                continue
            entry = _claude_code_entry() if client.key == "claude-code" else assistants._registered(client)
            found[client.name] = found.get(client.name, False) or entry is not None
            args = entry[1] if entry else []
            if not vault and "--brain" in args[:-1]:
                vault = args[args.index("--brain") + 1]
        if not vault:
            vault = next((str(p) for p in assistants.obsidian_vaults()), "")
        return {"ok": True, "vault": vault, "found": [{"name": n, "connected": c} for n, c in found.items()]}

    def connect(self, vault: str) -> dict:
        """Give every assistant on this computer this brain: the memory folder plus what the map is made of."""
        folder = Path(vault.strip()).expanduser() if vault.strip() else None
        if folder is None or not folder.is_dir():
            raise FileNotFoundError(f"Not found: {vault}" if vault else "Choose a folder for the memory first.")
        o = self.options()
        memory.init(folder, o.lang)
        extra = [p for p in o.inputs if Path(p).exists() and Path(p).resolve() != folder.resolve()]
        share, device = self._shared(folder)
        command, args = assistants.server_command(folder, extra, o.sessions, o.pdf, share, device)
        args += [a for me in o.me for a in ("--me", me)]
        done = []
        for client in assistants.clients():
            if client.found():
                state = assistants.connect_one(client, command, [*args, "--client", client.name])
                done.append({"name": client.name, "connected": state in ("added", "updated", "unchanged"), "state": state})
        # Claude Desktop may have several places: one that has no file yet does not matter if another took it
        ready = {d["name"] for d in done if d["connected"]}
        done = [d for d in done if d["state"] != assistants.NO_FILE or d["name"] not in ready]
        return {"ok": True, "vault": str(folder), "found": done}

    @staticmethod
    def _shared(folder: Path) -> tuple[bool, str]:
        """Whether an assistant here already shares this folder with other computers (`connect --share`),
        and under which name: connecting again must not switch that off."""
        for client in assistants.clients():
            if not client.found():
                continue
            entry = _claude_code_entry() if client.key == "claude-code" else assistants._registered(client)
            args = entry[1] if entry else []
            after = lambda flag: args[args.index(flag) + 1] if flag in args[:-1] else ""  # noqa: B023, E731
            if "--share" in args and after("--brain") and Path(after("--brain")).resolve() == folder.resolve():
                return True, after("--device")
        return False, ""

    # --------------------------------------------------------- the window
    def pick(self, kind: str) -> list[str]:
        import webview
        if kind == "folder":
            chosen = self.window.create_file_dialog(webview.FileDialog.FOLDER)
        else:
            chosen = self.window.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=True)
        return [str(p) for p in ([chosen] if isinstance(chosen, str) else chosen or [])]

    def save_copy(self) -> str:
        import webview
        chosen = self.window.create_file_dialog(webview.FileDialog.SAVE, save_filename="brainplug.html")
        target = chosen if isinstance(chosen, str) or not chosen else chosen[0]
        if target:
            shutil.copyfile(self.folder / MAP, target)
        return str(target or "")

    def show(self) -> None:
        if self.window is not None:
            self.window.restore()
            self.window.show()


def _claude_code_entry() -> tuple[str, list[str]] | None:
    """Claude Code's Brainplug for all folders, from its settings file (asking its command line takes seconds)."""
    base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home()).expanduser()
    entry = (_read(base / ".claude.json").get("mcpServers") or {}).get(assistants.NAME)
    if not isinstance(entry, dict):
        return None
    return str(entry.get("command") or ""), [str(a) for a in entry.get("args") or []]


def make_desk_handler(desk: Desk):
    class Handler(make_handler(desk)):
        def _json(self, data: dict, code: int = 200) -> None:
            self._send(code, json.dumps(data, ensure_ascii=False))

        def do_GET(self):
            url = urlparse(self.path)
            if url.path == "/map":
                given = (parse_qs(url.query).get("t") or [""])[0]
                host = (self.headers.get("Host") or "").split(":")[0]
                if host != "127.0.0.1" or not secrets.compare_digest(given.encode(), desk.map_token.encode()):
                    self._json({"ok": False, "error": "Forbidden"}, 403)
                elif not (desk.folder / MAP).exists():
                    self._json({"ok": False, "error": "Not found"}, 404)
                else:
                    self._send(200, (desk.folder / MAP).read_bytes(), "text/html")
                return
            path, _ = self._route()
            if path == "/":
                page = PAGE.read_text(encoding="utf-8")
                self._send(200, page.replace("__TOKEN__", desk.token).replace("__MAP__", desk.map_token), "text/html")
            elif path is not None:
                self._json({"ok": False, "error": "Not found"}, 404)

        def do_PUT(self):  # nothing is copied here: files are read where they are
            if self._route()[0] is not None:
                self._json({"ok": False, "error": "Not found"}, 404)

        def do_POST(self):
            path, _ = self._route()
            if path is None:
                return
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            try:
                asked = json.loads(raw or b"{}")
                if path == "/state":
                    self._json(desk.state())
                elif path == "/changed":
                    self._json({"ok": True, "changed": desk.changed()})
                elif path == "/build":
                    self._json(desk.build(asked.get("options")))
                elif path == "/assistants":
                    self._json(desk.assistants())
                elif path == "/connect":
                    self._json(desk.connect(str(asked.get("vault") or "")))
                elif path == "/pick":
                    self._json({"ok": True, "paths": desk.pick(str(asked.get("kind") or ""))})
                elif path == "/save":
                    self._json({"ok": True, "path": desk.save_copy()})
                elif path == "/show":
                    desk.show()
                    self._json({"ok": True})
                else:
                    self._json({"ok": False, "error": "Not found"}, 404)
            except Exception as err:  # noqa: BLE001  (shown in the window instead of a stack trace)
                self._json({"ok": False, "error": str(err) or type(err).__name__})

    return Handler


class _Server(ThreadingHTTPServer):
    daemon_threads = True

    def server_bind(self) -> None:
        """As usual, without asking the network for this computer's name: nobody needs it, and on a Mac that
        question makes the system ask whether Brainplug may look for devices nearby."""
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def start(desk: Desk) -> tuple[ThreadingHTTPServer, str]:
    """Serve the window's page on a free port of this computer. Returns the server and the page's address."""
    server = _Server(("127.0.0.1", 0), make_desk_handler(desk))
    threading.Thread(target=server.serve_forever, name="brainplug-desktop", daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def _already_open(folder: Path) -> bool:
    """Bring forward the window that is already open, if there is one."""
    other = _read(folder / RUNNING)
    if not other.get("url"):
        return False
    try:
        ask = urllib.request.Request(f"{other['url']}/show", data=b"{}",
                                     headers={"X-Brainplug-Token": str(other.get("token"))})
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # 127.0.0.1 never goes through a proxy
        with opener.open(ask, timeout=5) as answer:
            return bool(json.load(answer).get("ok"))
    except (OSError, ValueError):  # it was closed without cleaning up
        return False


def run() -> int:
    try:
        import webview
    except ImportError:
        print('The desktop window needs one more package: pip install "brainplug[desktop]"\n'
              "Or use it in your browser: brainplug app", file=sys.stderr)
        return 1
    desk = Desk()
    if _already_open(desk.folder):
        return 0
    server, url = start(desk)
    _write(desk.folder / RUNNING, {"url": url, "token": desk.token})
    webview.settings["ALLOW_DOWNLOADS"] = True  # the share card's image; it asks where to save it
    if sys.platform.startswith("linux"):  # Qt's Chromium: without these, some computers get a window with no map
        flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
        os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = f"{flags} --ignore-gpu-blocklist".strip()
        os.environ.setdefault("QTWEBENGINE_FORCE_USE_GBM", "0")
    if os.environ.get("BRAINPLUG_DEBUG_PORT"):  # lets the tests drive the real window
        webview.settings["REMOTE_DEBUGGING_PORT"] = int(os.environ["BRAINPLUG_DEBUG_PORT"])
    screen = webview.screens[0] if webview.screens else None  # a small screen gets a window that fits in it
    width, height = (min(1280, screen.width - 60), min(820, screen.height - 100)) if screen else (1280, 820)
    window = desk.window = webview.create_window(
        "Brainplug", f"{url}/?t={desk.token}", width=max(720, width), height=max(560, height), min_size=(720, 560),
        background_color="#000000", text_select=True)

    def dropped(event: dict) -> None:
        """Files dropped on the window: only the window, not its page, knows where they are on the disk."""
        files = (event.get("dataTransfer") or {}).get("files") or []
        paths = [f["pywebviewFullPath"] for f in files if f.get("pywebviewFullPath")]
        if paths:
            window.evaluate_js(f"addPaths({json.dumps(paths)})")

    def loaded() -> None:
        window.dom.document.events.drop += dropped

    window.events.loaded += loaded
    try:
        webview.start()
    finally:
        server.shutdown()
        server.server_close()
        (desk.folder / RUNNING).unlink(missing_ok=True)
    return 0
