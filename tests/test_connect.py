"""brainplug connect and brainplug doctor, against a pretend home folder (never your real settings)."""

import json
import os
import sys

import pytest

from brainplug import connect as bc
from brainplug.__main__ import main
from helpers import notes_folder


@pytest.fixture
def home(tmp_path, monkeypatch):
    h = tmp_path / "home"
    h.mkdir()
    for name, value in (("HOME", h), ("USERPROFILE", h), ("APPDATA", h / "AppData" / "Roaming"),
                        ("LOCALAPPDATA", h / "AppData" / "Local"),  # never a real Windows app package
                        ("XDG_CONFIG_HOME", h / ".config"), ("BRAINPLUG_CACHE", tmp_path / "cache")):
        monkeypatch.setenv(name, str(value))
    monkeypatch.delenv("CODEX_HOME", raising=False)
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setenv("BRAINPLUG_OFFLINE", "1")  # doctor does not ask PyPI for the latest version
    return h


def entry_for(vault, client):
    return {"command": os.path.abspath("/opt/tools/brainplug"),
            "args": ["mcp", "--brain", str(vault.resolve()), "--client", client]}


def fake_which(found):
    return lambda name, *a, **k: found.get(name)


def test_connect_adds_brainplug_to_every_assistant_found(home, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(bc.shutil, "which", fake_which({"brainplug": "/opt/tools/brainplug"}))
    vault = tmp_path / "Vault"
    vault.mkdir()
    claude = bc._app_config("Claude")
    claude.mkdir(parents=True)
    (claude / "claude_desktop_config.json").write_text(json.dumps({"mcpServers": {"other": {"command": "x"}}, "theme": "dark"}))
    (home / ".cursor").mkdir()
    (home / ".codex").mkdir()
    (home / ".codex" / "config.toml").write_text('model = "o4"\n\n[mcp_servers.other]\ncommand = "y"\n')
    (home / ".gemini").mkdir()
    assert main(["connect", str(vault)]) == 0
    desktop = json.loads((claude / "claude_desktop_config.json").read_text())
    assert desktop["theme"] == "dark" and desktop["mcpServers"]["other"] == {"command": "x"}  # nothing else changes
    assert desktop["mcpServers"]["brainplug"] == entry_for(vault, "Claude Desktop")  # each says who it is, for the log
    assert len(list(claude.glob("claude_desktop_config.json.*.bak"))) == 1  # a backup of what was there
    assert json.loads((home / ".cursor" / "mcp.json").read_text())["mcpServers"]["brainplug"] == entry_for(vault, "Cursor")
    assert json.loads((home / ".gemini" / "settings.json").read_text())["mcpServers"]["brainplug"] == entry_for(vault, "Gemini CLI")
    toml = (home / ".codex" / "config.toml").read_text()
    assert "[mcp_servers.brainplug]" in toml and 'model = "o4"' in toml and "[mcp_servers.other]" in toml
    if sys.version_info >= (3, 11):
        import tomllib
        assert tomllib.loads(toml)["mcp_servers"]["brainplug"] == entry_for(vault, "Codex")
    out = capsys.readouterr().out
    assert "Restart the assistants" in out and "What do you know about me?" in out and "Windsurf" not in out
    assert "Claude Desktop keeps running when you close its window" in out and "claude.ai in a browser" in out
    assert (vault / "Brainplug" / "About me.md").exists()

    # once more: nothing changes and no new backup is made
    assert main(["connect", str(vault)]) == 0 and "unchanged" in capsys.readouterr().out
    assert len(list(claude.glob("*.bak"))) == 1
    # --print shows and changes nothing
    (home / ".codeium" / "windsurf").mkdir(parents=True)
    assert main(["connect", str(vault), "--print"]) == 0
    assert "would be added" in capsys.readouterr().out and not (home / ".codeium" / "windsurf" / "mcp_config.json").exists()


def test_connect_reads_pdfs_only_when_asked(home, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(bc.shutil, "which", fake_which({"brainplug": "/opt/tools/brainplug"}))
    vault = tmp_path / "Vault"
    vault.mkdir()
    (home / ".cursor").mkdir()
    args = lambda: json.loads((home / ".cursor" / "mcp.json").read_text())["mcpServers"]["brainplug"]["args"]  # noqa: E731
    assert main(["connect", str(vault), "--pdf"]) == 0 and "--pdf" in args()
    assert "reads your PDFs" in capsys.readouterr().out
    monkeypatch.setattr(bc, "_handshake", lambda *a: (True, "answered"))
    main(["doctor", str(vault)])
    assert "read the PDFs in your vault too" in capsys.readouterr().out
    assert main(["connect", str(vault)]) == 0 and "--pdf" not in args()


def test_connect_leaves_a_file_it_cannot_read(home, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(bc.shutil, "which", fake_which({}))
    settings = bc._app_config("Code/User")
    settings.mkdir(parents=True)
    commented = '{\n  // my servers\n  "servers": {}\n}\n'
    (settings / "mcp.json").write_text(commented)
    (tmp_path / "Vault").mkdir()
    assert main(["connect", str(tmp_path / "Vault"), "--only", "vscode"]) == 0
    assert (settings / "mcp.json").read_text() == commented and "add this by hand" in capsys.readouterr().out
    assert bc.server_command(tmp_path / "Vault")[1][:2] == ["-m", "brainplug"]  # not installed as a command


def test_connect_finds_your_obsidian_vault(home, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(bc.shutil, "which", fake_which({}))
    old, new = tmp_path / "Old vault", tmp_path / "Notes"
    old.mkdir()
    new.mkdir()
    config = bc._app_config("obsidian")
    config.mkdir(parents=True)
    (config / "obsidian.json").write_text(json.dumps({"vaults": {
        "a": {"path": str(old), "ts": 1700000000000}, "b": {"path": str(new), "ts": 1760000000000, "open": True},
        "c": {"path": str(tmp_path / "gone"), "ts": 1790000000000}}}))
    assert bc.obsidian_vaults() == [new, old]
    (home / ".cursor").mkdir()
    assert main(["connect"]) == 0
    assert f"Using your Obsidian vault {new} (the most recent of 2)" in capsys.readouterr().out
    assert str(new.resolve()) in json.loads((home / ".cursor" / "mcp.json").read_text())["mcpServers"]["brainplug"]["args"]


def test_doctor_checks_everything_end_to_end(home, tmp_path, monkeypatch, capsys):
    pytest.importorskip("mcp")
    monkeypatch.setattr(bc.shutil, "which", fake_which({}))  # the server starts as python -m brainplug
    vault = tmp_path / "Vault"
    notes_folder(vault, 20)
    (home / ".cursor").mkdir()
    assert main(["connect", str(vault)]) == 0
    (vault / "Brainplug" / "About me.md").write_text("# About me\n\n- Name: Ada\n- What I do: marine biology\n")
    capsys.readouterr()
    assert main(["doctor", str(vault)]) == 0
    out = capsys.readouterr().out
    assert "the server starts and answers" in out and "All good." in out and "✗" not in out
    assert "your brain: 21 items" in out  # it waits for the files to be read, then says how much is there
    assert "No assistant has used your brain in the last 7 days." in out  # its own check is not noted
    (home / ".cursor" / "mcp.json").write_text('{"mcpServers": {"brainplug": {"command": "/no/such/brainplug", "args": []}}}')
    assert main(["doctor", str(vault)]) == 1
    assert "brainplug connect" in capsys.readouterr().out


def test_connect_refuses_a_vault_that_does_not_exist(home, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(bc.shutil, "which", fake_which({}))
    (home / ".cursor").mkdir()
    assert main(["connect", str(tmp_path / "MyVualt")]) == 2 and "does not exist" in capsys.readouterr().out
    assert not (tmp_path / "MyVualt").exists() and not (home / ".cursor" / "mcp.json").exists()


def test_a_hanging_assistant_cli_is_reported_not_fatal(monkeypatch):
    def hang(*a, **k):
        raise bc.subprocess.TimeoutExpired("claude", 60)
    monkeypatch.setattr(bc.subprocess, "run", hang)
    assert bc._run(["claude", "mcp", "add"]).returncode == 1


def test_connect_finds_claude_desktop_installed_as_a_windows_package(home, tmp_path, monkeypatch, capsys):
    # The packaged (MSIX) app from the Microsoft Store read a virtualized copy of %APPDATA%\\Claude under its package folder.
    monkeypatch.setattr(bc.shutil, "which", fake_which({"brainplug": "/opt/tools/brainplug"}))
    local = home / "AppData" / "Local"
    package = local / "Packages" / "Claude_pzs8sxrjxfjjc"
    package.mkdir(parents=True)
    vault = tmp_path / "Vault"
    vault.mkdir()
    assert main(["connect", str(vault)]) == 0
    old = package / "LocalCache" / "Roaming" / "Claude" / "claude_desktop_config.json"
    assert json.loads(old.read_text())["mcpServers"]["brainplug"] == entry_for(vault, "Claude Desktop")
    assert not bc._app_config("Claude").exists()  # the copy this app does not read is not created
    assert "Claude Desktop" in capsys.readouterr().out

    # Recent versions moved it to %LOCALAPPDATA%\\Claude-Data\\<package>, leaving the old folder behind with a note.
    moved = local / "Claude-Data" / "claude_pzs8sxrjxfjjc"
    moved.mkdir(parents=True)
    (moved / "claude_desktop_config.json").write_text(json.dumps({"preferences": {"sidebarMode": "chat"}}))
    for extra in ("logs", "Claude Extensions"):  # not an app's folder
        (moved.parent / extra).mkdir()
    (old.parent / ".user-data-left.claude_pzs8sxrjxfjjc").write_text("")
    before = old.read_text()
    other = tmp_path / "Other vault"
    other.mkdir()
    assert main(["connect", str(other)]) == 0
    new = json.loads((moved / "claude_desktop_config.json").read_text())
    assert new["mcpServers"]["brainplug"] == entry_for(other, "Claude Desktop") and new["preferences"]  # the app's own kept
    assert old.read_text() == before  # the folder it reads no more is left as it is
    assert not any((moved.parent / extra / "claude_desktop_config.json").exists() for extra in ("logs", "Claude Extensions"))
    out = capsys.readouterr().out
    assert str(moved / "claude_desktop_config.json") in out and str(old) not in out


def test_doctor_says_which_claude_desktop_file_and_finds_old_claude_code_entries(home, tmp_path, monkeypatch, capsys):
    exe = tmp_path / "bin" / "brainplug"
    exe.parent.mkdir()
    exe.write_text("")
    monkeypatch.setattr(bc.shutil, "which", fake_which({"brainplug": str(exe), "claude": "/opt/tools/claude"}))
    monkeypatch.setattr(bc, "_run", lambda cmd: bc.subprocess.CompletedProcess(cmd, 0, "", ""))
    monkeypatch.setattr(bc, "_handshake", lambda command, args: (True, "answered in 0.1 s with 11 tools; your brain: 3 items"))
    vault = tmp_path / "Vault"
    vault.mkdir()
    store = home / "AppData" / "Local" / "Claude-Data" / "claude_pzs8sxrjxfjjc"
    store.mkdir(parents=True)
    bc._app_config("Claude").mkdir(parents=True)  # a folder from an earlier install: it gets the entry too
    (home / ".claude").mkdir()
    assert main(["connect", str(vault)]) == 0
    (vault / "Brainplug" / "About me.md").write_text("# About me\n\n- Name: Ada\n- What I do: marine biology\n")
    capsys.readouterr()
    assert main(["doctor", str(vault)]) == 0
    out = capsys.readouterr().out
    assert f"✓ Claude Desktop ({store}): the command exists" in out
    assert f"✓ Claude Desktop ({bc._app_config('Claude')}): the command exists" in out
    assert "✓ Claude Code has Brainplug" in out and "All good." in out and "wins over yours" not in out

    projects = {"/work/site": {"mcpServers": {"brainplug": {"type": "stdio", "command": "/old/python/Scripts/brainplug.exe",
                                                            "args": ["mcp", "--brain", str(vault.resolve())]}}},
                "/work/same": {"mcpServers": {"brainplug": {"command": str(exe),
                                                            "args": ["mcp", "--brain", str(vault.resolve()), "--client", "X"]}}},
                "/work/none": {"mcpServers": {}}, "/work/odd": "not settings"}
    (home / ".claude.json").write_text(json.dumps({"mcpServers": {}, "projects": projects}))
    assert main(["doctor", str(vault)]) == 0  # a note, not a failure: it may be on purpose
    out = capsys.readouterr().out
    assert "! In /work/site, Claude Code starts another Brainplug, and there it wins over yours: /old/python" in out
    assert "claude mcp remove brainplug --scope local" in out and "/work/same" not in out and "/work/none" not in out


def test_doctor_says_when_a_newer_brainplug_is_out(home, monkeypatch):
    class Answer:
        def __init__(self, version):
            self.body = json.dumps({"info": {"version": version}}).encode()

        def read(self, *a):
            return self.body

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    import urllib.request
    asked = []
    monkeypatch.setattr(urllib.request, "urlopen", lambda url, timeout: asked.append(url) or Answer("99.0.0"))
    assert bc.newer_version() == ""  # BRAINPLUG_OFFLINE: not even asked
    assert not asked
    monkeypatch.delenv("BRAINPLUG_OFFLINE")
    assert bc.newer_version() == "99.0.0" and asked == ["https://pypi.org/pypi/brainplug/json"]
    monkeypatch.setattr(urllib.request, "urlopen", lambda url, timeout: Answer(bc.__version__))
    assert bc.newer_version() == ""  # up to date

    def offline(url, timeout):
        raise OSError("no network")
    monkeypatch.setattr(urllib.request, "urlopen", offline)
    assert bc.newer_version() == ""  # no network is not a problem to report
    said = []
    monkeypatch.setattr(bc, "newer_version", lambda: "99.0.0")
    bc.doctor(home / "nowhere", say=said.append)
    assert any("Brainplug 99.0.0 is out" in line and "uv tool upgrade brainplug" in line for line in said)
