"""The desktop app without its window: what it remembers, what it serves and to whom."""

import json
import os
import sys
import urllib.error
import urllib.request

import pytest
from helpers import notes_folder

from brainplug import connect, desktop


@pytest.fixture
def home(tmp_path, monkeypatch):
    """A computer with nothing on it: no assistants, no vaults, no sessions."""
    home = tmp_path / "home"
    home.mkdir()
    for name in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(name, str(home))
    for name, folder in (("APPDATA", "Roaming"), ("LOCALAPPDATA", "Local"), ("XDG_CONFIG_HOME", ".config")):
        monkeypatch.setenv(name, str(home / folder))
    for name in ("CLAUDE_CONFIG_DIR", "CODEX_HOME"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(connect.shutil, "which", lambda name: None)
    return home


@pytest.fixture
def desk(home, tmp_path):
    return desktop.Desk(tmp_path / "data")


@pytest.fixture
def vault(tmp_path):
    folder = tmp_path / "Notas ñ"
    notes_folder(folder, 20)
    return folder


def test_it_remembers_the_files_and_opens_on_the_same_map(desk, vault, tmp_path):
    assert desk.state()["built"] is None
    built = desk.build({"inputs": [str(vault), str(vault)], "lang": "es", "title": "El mío"})
    assert built["items"] == 20 and built["options"]["inputs"] == [str(vault)]
    page = (desk.folder / desktop.MAP).read_text(encoding="utf-8")
    assert "El mío" in page

    again = desktop.Desk(tmp_path / "data")  # the next day
    assert again.state()["items"] == 20 and again.state()["options"]["title"] == "El mío"
    assert not again.changed()
    (vault / "Nueva.md").write_text("Una nota nueva sobre el huerto y los tomates.", encoding="utf-8")
    assert again.changed()
    assert again.build()["items"] == 21  # Update: the same files and options, read again
    assert not again.changed()


def test_a_map_from_another_version_is_drawn_again(desk, vault):
    assert not desk.state()["outdated"]  # nothing built yet
    desk.build({"inputs": [str(vault)]})
    assert not desk.state()["outdated"]
    saved = json.loads((desk.folder / desktop.SETTINGS).read_text(encoding="utf-8"))
    del saved["version"]  # as 0.8.0 and older left it
    (desk.folder / desktop.SETTINGS).write_text(json.dumps(saved), encoding="utf-8")
    assert desk.state()["outdated"]
    desk.build()
    assert not desk.state()["outdated"]


def test_a_missing_folder_keeps_the_map_there_was(desk, vault):
    desk.build({"inputs": [str(vault)]})
    before = (desk.folder / desktop.MAP).read_bytes()
    vault.rename(vault.with_name("Gone"))
    with pytest.raises(FileNotFoundError, match="Not found"):
        desk.build()
    assert (desk.folder / desktop.MAP).read_bytes() == before
    with pytest.raises(ValueError, match="at least one"):
        desk.build({"inputs": []})


def test_the_page_cannot_choose_where_files_are_written(desk, vault, tmp_path):
    desk.build({"inputs": [str(vault)], "out": str(tmp_path / "x.html"), "vault": str(tmp_path / "v"), "json": str(tmp_path / "j")})
    assert not any((tmp_path / name).exists() for name in ("x.html", "v", "j"))


def test_only_the_window_is_answered(desk, vault):
    desk.build({"inputs": [str(vault)]})
    server, url = desktop.start(desk)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def code(path, data=None, **headers):
        try:
            return opener.open(urllib.request.Request(url + path, data=data, headers=headers)).status
        except urllib.error.HTTPError as err:
            return err.code

    try:
        assert code("/") == code("/state", b"{}") == code("/map") == code("/map?t=%C3%B1") == 403
        assert code(f"/?t={desk.token}") == code(f"/map?t={desk.map_token}") == 200
        assert code(f"/map?t={desk.map_token}", Host="evil.example") == 403
        # the map's own page knows its token, which opens nothing else
        assert code(f"/state?t={desk.map_token}", b"{}") == 403
        with opener.open(urllib.request.Request(url + "/state", data=b"{}", headers={"X-Brainplug-Token": desk.token})) as r:
            assert json.load(r)["items"] == 20
    finally:
        server.shutdown()
        server.server_close()


def test_a_second_start_shows_the_window_that_is_open(desk):
    class Window:
        shown = 0

        def restore(self):
            pass

        def show(self):
            self.shown += 1

    assert not desktop._already_open(desk.folder)
    desk.window = Window()
    server, url = desktop.start(desk)
    desktop._write(desk.folder / desktop.RUNNING, {"url": url, "token": desk.token})
    assert desktop._already_open(desk.folder) and desk.window.shown == 1
    server.shutdown()
    server.server_close()
    assert not desktop._already_open(desk.folder)  # closed without cleaning up


def test_it_connects_the_assistants_found_and_keeps_their_other_servers(desk, home, vault, tmp_path):
    (home / ".cursor").mkdir()
    config = home / ".cursor" / "mcp.json"
    config.write_text(json.dumps({"mcpServers": {"other": {"command": "x"}}}), encoding="utf-8")
    assert desk.assistants()["found"] == [{"name": "Cursor", "connected": False}]
    export = tmp_path / "extra"
    notes_folder(export, 5)
    desk.build({"inputs": [str(vault), str(export)], "me": ["me@example.com"]})
    with pytest.raises(FileNotFoundError):
        desk.connect(str(tmp_path / "nowhere"))
    assert desk.connect(str(vault))["found"] == [{"name": "Cursor", "connected": True, "state": "added"}]
    servers = json.loads(config.read_text(encoding="utf-8"))["mcpServers"]
    args = servers["brainplug"]["args"]
    assert set(servers) == {"other", "brainplug"}
    assert args[-4:] == ["--me", "me@example.com", "--client", "Cursor"]
    assert args.count(str(vault.resolve())) == 1 and str(export.resolve()) in args
    found = desk.assistants()
    assert found["found"][0]["connected"] and found["vault"] == str(vault.resolve())


def test_the_installed_app_gives_assistants_its_own_command_line(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "Brainplug.exe"))
    command, args = connect.server_command(None, sessions=True)
    assert command == str(tmp_path / ("brainplug-cli.exe" if os.name == "nt" else "brainplug-cli"))
    assert args == ["mcp", "--sessions"]  # no "-m brainplug": it is not Python


def test_connecting_again_keeps_the_folder_shared_with_other_computers(desk, home, vault, tmp_path):
    desk.build({"inputs": [str(vault)]})
    (home / ".cursor").mkdir(exist_ok=True)
    settings = home / ".cursor" / "mcp.json"
    command, args = connect.server_command(vault, share=True, device="Tower")
    settings.write_text(json.dumps({"mcpServers": {"brainplug": {"command": command, "args": args}}}), encoding="utf-8")
    desk.connect(str(vault))
    args = json.loads(settings.read_text(encoding="utf-8"))["mcpServers"]["brainplug"]["args"]
    assert "--share" in args and args[args.index("--device") + 1] == "Tower"
    other = tmp_path / "Other"  # a different folder was never shared
    other.mkdir()
    desk.connect(str(other))
    assert "--share" not in json.loads(settings.read_text(encoding="utf-8"))["mcpServers"]["brainplug"]["args"]


def test_the_command_the_assistants_get_outlives_the_window(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setenv("APPIMAGE", "/home/me/Brainplug-Linux.AppImage")
    assert connect.server_command(None) == ("/home/me/Brainplug-Linux.AppImage", ["mcp"])
    monkeypatch.delenv("APPIMAGE")
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(sys, "executable", "/private/var/folders/x/AppTranslocation/1/d/Brainplug.app/Contents/MacOS/Brainplug")
    with pytest.raises(ValueError, match="Applications folder"):
        connect.server_command(None)


def test_the_store_app_only_changes_settings_the_assistant_will_see(desk, home, vault, tmp_path, monkeypatch):
    """Windows keeps new files a Store app writes in AppData to itself, so it changes the file that is there."""
    roaming, local = tmp_path / "Roaming", tmp_path / "Local"
    (roaming / "Claude").mkdir(parents=True)
    monkeypatch.setenv("APPDATA", str(roaming))
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    monkeypatch.setenv("BRAINPLUG_CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(connect, "_store_app", lambda: True)
    settings = roaming / "Claude" / "claude_desktop_config.json"
    client = connect.Client("claude-desktop", "Claude Desktop", settings, marker=settings.parent)
    monkeypatch.setattr(connect, "clients", lambda: [client])
    assert desk.connect(str(vault))["found"] == [
        {"name": "Claude Desktop", "connected": False, "state": connect.NO_FILE}]
    assert not list(settings.parent.iterdir())  # it would have looked connected, and Claude would not know
    said = []
    connect.connect(vault, say=said.append)
    assert any("Edit Config" in line for line in said)

    settings.write_text('{"mcpServers": {"other": {"command": "x"}}, "theme": "dark"}', encoding="utf-8")
    before = settings.stat().st_ino
    assert desk.connect(str(vault))["found"][0]["state"] == "added"
    data = json.loads(settings.read_text(encoding="utf-8"))
    assert set(data["mcpServers"]) == {"other", "brainplug"} and data["theme"] == "dark"
    assert settings.stat().st_ino == before and [p.name for p in settings.parent.iterdir()] == [settings.name]
    assert len(list((tmp_path / "cache" / "backups").glob("*.bak"))) == 1

    unused = connect.Client("claude-desktop", "Claude Desktop", local / "Claude-Data" / "x.json", marker=settings.parent)
    monkeypatch.setattr(connect, "clients", lambda: [client, unused])  # an older place nobody reads any more
    assert [f["state"] for f in desk.connect(str(vault))["found"]] == ["unchanged"]


def test_the_store_app_gives_assistants_a_command_that_survives_updates(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.delenv("APPIMAGE", raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(connect, "_store_app", lambda: True)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "Brainplug_1.8.1.0_x64__abc" / "Brainplug.exe"))
    assert connect.server_command(None)[0] == str(tmp_path / "Microsoft" / "WindowsApps" / "brainplug-cli.exe")


def test_a_file_it_does_not_know_does_not_stop_the_rest(desk, vault, tmp_path):
    """Claude Code's settings, picked by mistake among the notes; inside the vault they are not even read."""
    settings = vault / ".claude.json"
    settings.write_text(json.dumps({"oauthAccount": {"emailAddress": "hidden@example.com"}, "projects": {}}), encoding="utf-8")
    broken = tmp_path / "broken.zip"
    broken.write_bytes(b"not a zip")
    picked = [str(p) for p in sorted(vault.glob("*.md"))]
    state = desk.build({"inputs": [str(settings), str(broken), *picked]})
    assert state["items"] == 20
    assert [n.rsplit(": ", 1)[-1] for n in state["notes"]] == [".claude.json", "broken.zip"]
    state = desk.build({"inputs": [str(vault)]})
    assert state["items"] == 20 and state["notes"] == []
    assert "hidden@example.com" not in (desk.folder / desktop.MAP).read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="Unknown JSON"):  # nothing else to go on with: say what is wrong
        desk.build({"inputs": [str(settings)]})
