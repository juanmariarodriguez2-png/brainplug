"""Connect your AI assistants to your brain, and check that it works.

    brainplug connect ~/Vault                    # every assistant found on this computer
    brainplug connect ~/Vault --only cursor,codex
    brainplug connect --print                    # show what would change, change nothing
    brainplug doctor ~/Vault                     # check everything, end to end

Each assistant's own settings file gets one "brainplug" entry (other entries are
kept, and the file is backed up first). The command written there is an absolute
path, because desktop apps do not see the PATH your terminal sees.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import __version__, access, memory

NAME = "brainplug"
_QUIT = {"win32": "right-click its icon by the clock › Quit", "darwin": "Claude › Quit Claude (⌘Q)"}
FIRST_QUESTIONS = (
    '"What do you know about me?"',
    '"When did I first write about <a topic>?"',
    '"What was I working on last spring?"',
    '"Remember that I prefer short answers."',
)


def _home() -> Path:
    return Path.home()


def _app_config(folder: str) -> Path:
    """Where desktop apps keep their settings on this system."""
    if sys.platform == "darwin":
        return _home() / "Library" / "Application Support" / folder
    if os.name == "nt":
        return Path(os.environ.get("APPDATA") or _home() / "AppData" / "Roaming") / folder
    return Path(os.environ.get("XDG_CONFIG_HOME") or _home() / ".config") / folder


def _codex_home() -> Path:
    return Path(os.environ.get("CODEX_HOME") or _home() / ".codex").expanduser()


@dataclass
class Client:
    key: str
    name: str
    config: Path | None = None  # a JSON settings file with a map of servers
    servers: str = "mcpServers"  # the name of that map
    cli: str = ""  # a command line tool that registers servers itself
    marker: Path | None = None  # its presence means the assistant is installed

    def found(self) -> bool:
        return bool((self.cli and shutil.which(self.cli)) or (self.marker and self.marker.exists()))


_PACKAGE = re.compile(r"(?i)^(?:[\w-]+\.)*claude_[a-z0-9]+$")  # an app package's folder, e.g. claude_pzs8sxrjxfjjc


def _claude_desktop() -> list[Client]:
    """Where Claude Desktop reads its settings: %APPDATA%\\Claude (or the Mac's equivalent) for the app
    from claude.ai/download. The Microsoft Store app (an MSIX package) reads
    %LOCALAPPDATA%\\Claude-Data\\<package>, e.g. claude_pzs8sxrjxfjjc, in recent versions. Older ones
    read %LOCALAPPDATA%\\Packages\\<package>\\LocalCache\\Roaming\\Claude, which recent ones leave
    behind with a .user-data-left.<package> file in it. Its "Edit Config" button may open a copy it does
    not read. Every place in use gets the entry."""
    found = [Client("claude-desktop", "Claude Desktop", _app_config("Claude") / "claude_desktop_config.json",
                    marker=_app_config("Claude"))]
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        return found
    data = Path(local) / "Claude-Data"
    moved = sorted(p for p in data.glob("*") if p.is_dir() and _PACKAGE.match(p.name)) if data.is_dir() else []
    for folder in moved:
        found.append(Client("claude-desktop", "Claude Desktop", folder / "claude_desktop_config.json", marker=folder))
    left = {p.name.lower() for p in moved}
    for package in sorted(Path(local).glob("Packages/Claude_*")) + sorted(Path(local).glob("Packages/AnthropicPBC.Claude_*")):
        folder = package / "LocalCache" / "Roaming" / "Claude"
        name = package.name.lower()
        if name in left or (folder / f".user-data-left.{name}").exists():
            continue  # this version moved to Claude-Data and reads this folder no more
        found.append(Client("claude-desktop", "Claude Desktop", folder / "claude_desktop_config.json", marker=package))
    return found


def clients() -> list[Client]:
    home = _home()
    return [
        *_claude_desktop(),
        Client("claude-code", "Claude Code", cli="claude", marker=home / ".claude"),
        Client("cursor", "Cursor", home / ".cursor" / "mcp.json", marker=home / ".cursor"),
        Client("codex", "Codex", _codex_home() / "config.toml", cli="codex", marker=_codex_home()),
        Client("windsurf", "Windsurf", home / ".codeium" / "windsurf" / "mcp_config.json",
               marker=home / ".codeium" / "windsurf"),
        Client("gemini", "Gemini CLI", home / ".gemini" / "settings.json", marker=home / ".gemini"),
        Client("vscode", "VS Code", _app_config("Code/User") / "mcp.json", servers="servers",
               marker=_app_config("Code/User")),
        Client("lmstudio", "LM Studio", home / ".lmstudio" / "mcp.json", marker=home / ".lmstudio"),
    ]


def _store_app() -> bool:
    """Is this the Microsoft Store's Brainplug? Windows runs a package apart: new files it writes in AppData
    stay in a private copy that no other program sees, while changes to a file already there are real."""
    if os.name != "nt" or not getattr(sys, "frozen", False):
        return False
    import ctypes
    return ctypes.windll.kernel32.GetCurrentPackageFullName(ctypes.byref(ctypes.c_uint32(0)), None) != 15700  # no package


def _private_copy(path: Path) -> bool:
    """Would a new file here stay out of sight of the assistant that should read it?"""
    places = [Path(os.environ[v]) for v in ("APPDATA", "LOCALAPPDATA") if os.environ.get(v)]
    return _store_app() and any(path.is_relative_to(p) for p in places)


def server_command(vault: str | Path | None, inputs: list[str] | None = None,
                   sessions: bool = False, pdf: bool = False, share: bool = False,
                   device: str = "") -> tuple[str, list[str]]:
    """The absolute command that starts this Brainplug's MCP server."""
    args = ["mcp"] + (["--brain", str(Path(vault).expanduser().resolve())] if vault else [])
    args += [str(Path(p).expanduser().resolve()) for p in inputs or []]
    args += (["--sessions"] if sessions else []) + (["--pdf"] if pdf else [])
    args += (["--share"] if share else []) + (["--device", device] if share and device else [])
    if getattr(sys, "frozen", False):  # the installed desktop app: its own command line, next to the window
        if os.environ.get("APPIMAGE"):  # Linux: inside, its files live only while the window is open
            return os.environ["APPIMAGE"], args
        if sys.platform == "darwin" and re.match(r"/Volumes/|.*/AppTranslocation/", sys.executable):
            raise ValueError("Move Brainplug to your Applications folder first, and open it from there.")
        if _store_app():  # its own folder is closed to other programs and changes with each version; this does not
            return str(Path(os.environ["LOCALAPPDATA"]) / "Microsoft" / "WindowsApps" / "brainplug-cli.exe"), args
        return str(Path(sys.executable).with_name("brainplug-cli" + (".exe" if os.name == "nt" else ""))), args
    exe = shutil.which(NAME)
    temporary = exe and re.search(r"[\\/](?:uv[\\/]archive-|\.cache[\\/]uv[\\/]|pipx[\\/]\.cache)", exe)
    if exe and not temporary:
        return os.path.abspath(exe), args
    uvx = shutil.which("uvx")
    if temporary and uvx:  # started with uvx: let uvx find it again next time
        return os.path.abspath(uvx), [NAME, *args]
    return sys.executable, ["-m", NAME, *args]


def obsidian_vaults() -> list[Path]:
    """The vaults Obsidian knows about on this computer, most recently opened first."""
    places = [_app_config("obsidian") / "obsidian.json",
              _home() / ".var" / "app" / "md.obsidian.Obsidian" / "config" / "obsidian" / "obsidian.json"]
    found: list[tuple[float, Path]] = []
    for place in places:
        try:
            vaults = json.loads(place.read_text(encoding="utf-8")).get("vaults") or {}
        except (OSError, ValueError, AttributeError):
            continue
        for v in vaults.values():
            if isinstance(v, dict) and v.get("path") and Path(v["path"]).is_dir():
                found.append((float(v.get("ts") or 0), Path(v["path"])))
    return [p for _, p in sorted(found, key=lambda tp: -tp[0])]


# ------------------------------------------------------------------ writing
NO_FILE = "no settings file yet"  # what connect_one answers when only the assistant itself can create it
_CREATE_FILE = {
    "claude-desktop": "in Claude Desktop, open Settings › Developer › Edit Config",
    "vscode": "in VS Code, press Ctrl+Shift+P and choose MCP: Open User Configuration",
}


def _merge_json(path: Path, servers: str, entry: dict, dry: bool) -> str:
    data: dict = {}
    private = _private_copy(path)
    if private and not path.exists():
        return NO_FILE
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8") or "{}")
        except ValueError:
            return "unreadable"
        if not isinstance(data, dict) or not isinstance(data.get(servers, {}), dict):
            return "unreadable"
    table = data.setdefault(servers, {})
    if table.get(NAME) == entry:
        return "unchanged"
    state = "updated" if NAME in table else "added"
    if dry:
        return f"would be {state}"
    table[NAME] = entry
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if private:  # in place: a new file put over it would be the private copy. The backup is ours to keep
        saved = access.private_dir(access.cache_dir() / "backups")
        shutil.copy2(path, saved / f"{path.parent.name}-{path.name}.{datetime.now():%Y%m%d-%H%M%S}.bak")
        path.write_text(text, encoding="utf-8")
        return state
    if path.exists():
        shutil.copy2(path, path.with_name(f"{path.name}.{datetime.now():%Y%m%d-%H%M%S}.bak"))
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)
    return state


def _merge_toml(path: Path, command: str, args: list[str], dry: bool) -> str:
    block = f"[mcp_servers.{NAME}]\ncommand = {json.dumps(command)}\nargs = {json.dumps(args)}\n"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    section = re.compile(rf"(?ms)^\[mcp_servers\.{NAME}\]\n.*?(?=^\[|\Z)")
    old = section.search(text)
    if old and old.group(0).strip() == block.strip():
        return "unchanged"
    new = section.sub(block + "\n", text) if old else (text.rstrip("\n") + "\n\n" if text.strip() else "") + block
    if dry:
        return "would be " + ("updated" if old else "added")
    if path.exists():
        shutil.copy2(path, path.with_name(f"{path.name}.{datetime.now():%Y%m%d-%H%M%S}.bak"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(new, encoding="utf-8")
    return "updated" if old else "added"


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=60,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))  # no console over the app
    except (subprocess.TimeoutExpired, OSError) as err:  # a CLI that hangs or vanished: report it, go on
        return subprocess.CompletedProcess(cmd, 1, "", f"{type(err).__name__}: {err}")


def connect_one(client: Client, command: str, args: list[str], dry: bool = False) -> str:
    """Add Brainplug to one assistant. Returns what happened, in a few words."""
    if client.key in ("claude-code", "codex") and client.cli and shutil.which(client.cli):
        add = [client.cli, "mcp", "add"] + (["--scope", "user"] if client.key == "claude-code" else [])
        add += [NAME, "--", command, *args]
        if dry:
            return "would run: " + " ".join(add)
        _run([client.cli, "mcp", "remove", NAME] + (["--scope", "user"] if client.key == "claude-code" else []))
        done = _run(add)
        return "added" if done.returncode == 0 else f"failed: {(done.stderr or done.stdout).strip()[:200]}"
    if client.key == "codex" and client.config:
        return _merge_toml(client.config, command, args, dry)
    if client.config:
        entry = {"command": command, "args": args}
        if client.servers == "servers":
            entry = {"type": "stdio", **entry}
        return _merge_json(client.config, client.servers, entry, dry)
    return "manual"


def connect(vault: str | Path | None, inputs: list[str] | None = None, only: list[str] | None = None,
            sessions: bool = False, dry: bool = False, pdf: bool = False, say=print, share: bool = False,
            device: str = "") -> int:
    if vault is None:
        known = obsidian_vaults()
        if not known:
            say("Name the folder for your brain, e.g.: brainplug connect ~/Documents/MyVault")
            return 2
        vault = known[0]
        say(f"Using your Obsidian vault {vault}" + (f" (the most recent of {len(known)})" if len(known) > 1 else ""))
    if not Path(vault).expanduser().is_dir():
        say(f"{vault} does not exist. Check the path, or create it first with: brainplug brain \"{vault}\"")
        return 2
    if not dry:
        memory.init(vault)
    command, args = server_command(vault, inputs, sessions, pdf, share, device)
    say(f"Brainplug {__version__} will start as:\n  {command} {' '.join(args)}\n")
    if share:
        from . import devices
        name = devices.clean_name(device) or devices.default_name()
        say(f"What is read on this computer will also be written into\n  {devices.part_file(vault, name).parent.parent}\n"
            f"as \"{name}\", for your other devices, except private notes and what you left out. If a cloud\n"
            "service syncs that folder, it keeps a copy.\n")
    wanted = [c for c in clients() if not only or c.key in only]
    unknown = sorted(set(only or []) - {c.key for c in clients()})
    if unknown:
        say(f"Unknown assistant(s): {', '.join(unknown)}. Known: {', '.join(c.key for c in clients())}.")
    connected, desktop = 0, False
    for client in wanted:
        if not client.found() and not only:
            continue
        own = [*args, "--client", client.name]  # so `brainplug log` can say which assistant read what
        state = connect_one(client, command, own, dry)
        connected += state in ("added", "updated", "unchanged")
        desktop |= client.key == "claude-desktop" and state in ("added", "updated", "unchanged")
        where = f" ({client.config})" if client.config and client.key not in ("claude-code",) else ""
        if state == "unreadable":
            state = "its settings file could not be read, so it was left as it is; add this by hand:\n    " + json.dumps(
                {client.servers: {NAME: {"command": command, "args": own}}})
        elif state == NO_FILE:
            state = f"{NO_FILE}: {_CREATE_FILE.get(client.key, 'open its MCP settings once')}, then connect again"
        elif state == "manual":
            state = f"run: claude mcp add --scope user {NAME} -- {command} {' '.join(own)}"
        say(f"  {client.name:<15} {state}{where if state in ('added', 'updated', 'unchanged') else ''}")
    if not any(c.found() for c in wanted) and not only:
        say("  No assistant found on this computer. Install Claude Desktop, Claude Code, Cursor or Codex, "
            "or pass --only to write a settings file anyway.")
    if connected and not dry:
        say("\nRestart the assistants that were open.")
        if desktop:
            say(f"  Claude Desktop keeps running when you close its window: "
                f"{_QUIT.get(sys.platform, 'quit it from its menu')}, then open it again.\n"
                "  The desktop app is what starts Brainplug: claude.ai in a browser cannot, except in a chat\n"
                "  linked to this computer while the desktop app is open here.\n"
                "  In a new chat, + › Connectors lists brainplug.")
        if pdf:
            say("  The first start reads your PDFs, which can take a few minutes.")
        say("Then ask, for example:")
        say("  " + "\n  ".join(FIRST_QUESTIONS))
        say(f"\nCheck it any time with: brainplug doctor \"{vault}\"")
    return 0


# ------------------------------------------------------------------- doctor
def _numbers(version: str) -> tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"\d+", version)[:3])


def newer_version(timeout: float = 3.0) -> str:
    """The latest Brainplug on PyPI when it is newer than this one, else "". It asks pypi.org for the version
    number and sends nothing about you; BRAINPLUG_OFFLINE=1 skips it."""
    if os.environ.get("BRAINPLUG_OFFLINE"):
        return ""
    try:
        import urllib.request
        with urllib.request.urlopen("https://pypi.org/pypi/brainplug/json", timeout=timeout) as answer:
            latest = str(json.load(answer)["info"]["version"])
    except Exception:  # noqa: BLE001  (offline, or PyPI did not answer: not a problem to report)
        return ""
    return latest if _numbers(latest) > _numbers(__version__) else ""


def _handshake(command: str, args: list[str], timeout: float = 90.0) -> tuple[bool, str]:
    """Start the server exactly as an assistant would and ask it for the briefing."""
    try:
        import anyio  # noqa: F401  (comes with the MCP SDK)
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
    except ImportError:
        return False, "the MCP SDK is missing: reinstall Brainplug (uv tool install --force brainplug)"
    import asyncio

    import tempfile

    log = tempfile.TemporaryFile(mode="w+", encoding="utf-8")  # what the server says, to show if it fails

    async def talk():
        began = time.monotonic()
        params = StdioServerParameters(command=command, args=args, env=dict(os.environ))
        async with stdio_client(params, errlog=log) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = [t.name for t in (await session.list_tools()).tools]
                await session.call_tool("context", {})  # answers at once, before the files are read
                answered = time.monotonic() - began
                summary = (await session.call_tool("overview", {})).content[0].text  # waits for the index
                return answered, tools, summary

    try:
        took, tools, summary = asyncio.run(asyncio.wait_for(talk(), timeout))
    except Exception as err:  # noqa: BLE001  (shown to the person, who can act on it)
        log.seek(0)
        said = " | ".join(line.strip() for line in log.read().splitlines()[-3:] if line.strip())
        return False, f"the server did not answer: {type(err).__name__}: {err}" + (f" (it said: {said})" if said else "")
    finally:
        log.close()
    first = next((line for line in summary.splitlines() if line.strip()), "(empty)")
    return True, f"answered in {took:.1f} s with {len(tools)} tools; your brain: {first}"


def _registered(client: Client) -> tuple[str, list[str]] | None:
    """The command an assistant has for Brainplug, if any (from its settings file)."""
    path = client.config
    if not path or not path.exists():
        return None
    text = path.read_text(encoding="utf-8", errors="ignore")
    if path.suffix == ".toml":
        m = re.search(rf"(?ms)^\[mcp_servers\.{NAME}\]\n(.*?)(?=^\[|\Z)", text)
        if not m:
            return None
        command = re.search(r'^command\s*=\s*(".*")\s*$', m.group(1), re.M)
        args = re.search(r"^args\s*=\s*(\[.*\])\s*$", m.group(1), re.M)
        try:
            return json.loads(command.group(1)) if command else "", json.loads(args.group(1)) if args else []
        except ValueError:
            return "", []
    try:
        entry = (json.loads(text or "{}").get(client.servers) or {}).get(NAME)
    except (ValueError, AttributeError):
        return None
    return (entry.get("command", ""), entry.get("args", [])) if isinstance(entry, dict) else None


def _claude_code_folders() -> dict[str, tuple[str, list[str]]]:
    """The Brainplug entries Claude Code keeps for one folder only (`claude mcp add` with the local scope,
    stored in ~/.claude.json). Inside that folder they win over the one for all folders."""
    base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or _home()).expanduser()
    try:
        projects = list((json.loads((base / ".claude.json").read_text(encoding="utf-8")).get("projects") or {}).items())
    except (OSError, ValueError, AttributeError):
        return {}
    found = {}
    for folder, settings in projects:
        try:
            entry = (settings.get("mcpServers") or {}).get(NAME)
        except AttributeError:  # not the shape Claude Code writes: not ours to judge
            continue
        if isinstance(entry, dict):
            args = entry.get("args")
            found[str(folder)] = (str(entry.get("command") or ""), [str(a) for a in args] if isinstance(args, list) else [])
    return found


def _plain(command: str, args: list[str]) -> tuple[str, list[str]]:
    """A server command without the --client part, which only names the assistant: to compare two."""
    out = [a for i, a in enumerate(args) if a != "--client" and (i == 0 or args[i - 1] != "--client")]
    return os.path.normcase(command), [os.path.normcase(a) for a in out]


def doctor(vault: str | Path | None = None, say=print) -> int:
    problems = 0

    def check(good: bool, text: str, fix: str = "") -> None:
        nonlocal problems
        problems += not good
        say(f"  {'✓' if good else '✗'} {text}" + (f"\n      → {fix}" if fix and not good else ""))

    say(f"Brainplug {__version__} · Python {sys.version.split()[0]} · {sys.platform}")
    latest = newer_version()
    if latest:
        say(f"  ! Brainplug {latest} is out (you have {__version__}). Update with: uv tool upgrade brainplug "
            "(or: pip install -U brainplug)" + (", after quitting your assistants" if os.name == "nt" else ""))
    check(sys.version_info >= (3, 10), "Python 3.10 or later")
    try:
        import importlib.metadata as md
        check(True, f"MCP SDK {md.version('mcp')}")
    except Exception:  # noqa: BLE001
        check(False, "MCP SDK installed", "reinstall Brainplug: uv tool install --force brainplug")
    if vault is None:
        known = obsidian_vaults()
        vault = known[0] if known else None
    if vault is None:
        check(False, "a vault to check", "brainplug doctor ~/path/to/your/vault")
        return 1
    vault = Path(vault).expanduser()
    check(vault.is_dir(), f"vault {vault}", "create the folder, or point to your Obsidian vault")
    if vault.is_dir():
        base = memory.brain_dir(vault)
        check(base.is_dir(), "Brainplug folder in the vault", f'brainplug brain "{vault}"')
        about = memory.profile(vault)
        if memory.profile_private(vault):
            say('  ! "About me" is marked private, so your assistants are not given it')
        else:
            check(bool(about), '"About me" note filled in', f"write a few lines in {base / memory.PROFILE}")
        try:
            probe = base / memory.MEMORY / ".brainplug-write-check"
            probe.parent.mkdir(parents=True, exist_ok=True)
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            check(True, "memories can be saved")
        except OSError as err:
            check(False, "memories can be saved", f"the Memory folder is not writable: {err}")
        from . import devices
        for row in devices.listed(vault):
            say(f"  · {row['device']}: {row['items']} items shared, last change {row['saved'][:10]}")
        waiting = memory.pending(vault)
        if waiting:
            say(f"  ! {len(waiting)} preference(s) from assistants wait for your approval: "
                f'brainplug brain "{vault}" --review')
    command, args = server_command(vault)
    ok, said = _handshake(command, [*args, "--no-log"])  # a check, not an assistant: not noted in the log
    check(ok, f"the server starts and answers: {said}" if ok else "the server starts and answers", said)
    say("Assistants:")
    found = [c for c in clients() if c.found()]
    pdfs = False
    for client in found:
        if client.key == "claude-code" and shutil.which("claude"):
            listed = _run(["claude", "mcp", "get", NAME])
            check(listed.returncode == 0, "Claude Code has Brainplug", f'brainplug connect "{vault}" --only claude-code')
            for folder, (cmd, cmd_args) in _claude_code_folders().items():
                if _plain(cmd, cmd_args) != _plain(command, args):
                    say(f"  ! In {folder}, Claude Code starts another Brainplug, and there it wins over yours: "
                        f"{cmd} {' '.join(cmd_args)}\n"
                        f"      → if it is an old one, run this in that folder: claude mcp remove {NAME} --scope local")
            continue
        name = client.name
        if client.key == "claude-desktop" and client.config:  # it has moved its settings before: say which file
            name += f" ({client.config.parent})"
        got = _registered(client)
        if got is None:
            check(False, f"{name} has Brainplug", f'brainplug connect "{vault}" --only {client.key}')
            continue
        cmd, cmd_args = got
        pdfs |= "--pdf" in cmd_args
        exists = bool(cmd) and (Path(cmd).exists() or bool(shutil.which(cmd)))
        same_vault = str(vault.resolve()) in [str(Path(a).expanduser()) for a in cmd_args] if cmd_args else False
        check(exists, f"{name}: the command exists ({cmd or 'none'})", f'brainplug connect "{vault}" --only {client.key}')
        if exists and not same_vault:
            say(f"  ! {name} uses another vault: {' '.join(cmd_args)}")
    if not found:
        say("  (no assistant found on this computer)")
    if pdfs:
        say("  Your assistants read the PDFs in your vault too; the count above leaves them out.")
    say("  " + access.summary(brain=str(vault.resolve())))
    say("All good." if not problems else f"{problems} thing(s) to fix, listed above.")
    return 0 if not problems else 1
