"""The desktop app's page in a real browser: build, open the map, close, and find it again."""

import sys
from pathlib import Path

from conftest import GPU

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from helpers import notes_folder  # noqa: E402

from brainplug import connect, desktop  # noqa: E402


def see_map(page):
    """Wait until the map is drawn, as a person would."""
    from playwright.sync_api import expect
    expect(page.frame_locator("#map").locator("canvas").first).to_be_visible(timeout=90000)


def leave_map(page, tab):
    """Open another tab, and wait until the mouse is its own: until Chrome shows the new picture, which is slow
    without a graphics card, it still sends clicks to the map that was there."""
    page.click(tab)
    page.evaluate("() => { window.mouse = 0; addEventListener('mousemove', () => { window.mouse++; }); }")
    for step in range(200):
        page.mouse.move(400 + step, 400)
        if page.evaluate("window.mouse"):
            return
        page.wait_for_timeout(50)
    raise AssertionError("the map keeps the mouse")


def test_build_reopen_and_update(tmp_path, chrome, monkeypatch):
    from playwright.sync_api import expect, sync_playwright

    monkeypatch.setattr(connect, "clients", lambda: [])
    monkeypatch.setattr(connect, "obsidian_vaults", lambda: [])
    vault = tmp_path / "Vault"
    notes_folder(vault, 20)
    desk = desktop.Desk(tmp_path / "data")
    desk.pick = lambda kind: [str(vault)]  # the native dialog
    server, url = desktop.start(desk)
    errors = []
    try:
        with sync_playwright() as p:
            page = p.chromium.launch(executable_path=chrome, args=GPU).new_page(locale="es-ES")
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.goto(f"{url}/?t={desk.token}")
            page.click("#go")
            expect(page.locator("#status")).to_contain_text("Añade antes")
            settings = vault / ".claude.json"  # picked by mistake, as happened on a real computer
            settings.write_text('{"projects": {}}', encoding="utf-8")
            notes = [str(p) for p in sorted(vault.glob("*.md"))]
            desk.pick = lambda kind: [str(settings)]
            page.click("#pickFiles")
            page.click("#go")
            expect(page.locator("#status")).to_contain_text("no reconoce ese archivo")
            desk.pick = lambda kind: notes[:5]
            page.click("#pickFiles")
            page.click("#go")
            expect(page.locator("#when")).to_contain_text("5 elementos", timeout=60000)
            see_map(page)
            leave_map(page, "#tab-files")
            expect(page.locator("#status")).to_contain_text("Se ha dejado fuera .claude.json")
            expect(page.locator("#inputs > div")).to_have_count(7)  # the six, and the folder they came from
            page.click("text=Usar la carpeta")
            expect(page.locator("#inputs > div")).to_have_count(1)
            page.click("#inputs .x")
            desk.pick = lambda kind: [str(vault)]
            page.click("#pickFolder")
            expect(page.locator("#inputs")).to_contain_text(str(vault))
            page.click("#go")
            expect(page.locator("#when")).to_contain_text("20 elementos", timeout=60000)
            see_map(page)

            (vault / "New.md").write_text("A new note about the vegetable garden and tomatoes.", encoding="utf-8")
            page.reload()  # opened again: straight to the map
            expect(page.locator("#map")).to_be_visible()
            expect(page.locator("#when")).to_contain_text("Hay cambios")
            page.click("#update")
            expect(page.locator("#when")).to_contain_text("21 elementos", timeout=60000)
            see_map(page)

            # a new version was installed: the map is drawn again without asking, on the tab that is open
            saved = desk.folder / desktop.SETTINGS
            fresh = saved.read_text(encoding="utf-8")
            before = fresh.replace(f'"version": "{desktop.__version__}"', '"version": "0.0.1"')
            assert before != fresh
            saved.write_text(before, encoding="utf-8")
            (desk.folder / desktop.MAP).write_text("<p>the old map</p>", encoding="utf-8")
            page.reload()
            expect(page.locator("#when")).to_contain_text("Versión nueva")
            expect(page.locator("#when")).to_contain_text("21 elementos", timeout=60000)
            see_map(page)
            assert not desk.state()["outdated"]

            saved.write_text(before, encoding="utf-8")  # the same with the folder out of reach: the map there was stays
            vault.rename(tmp_path / "Moved")
            page.reload()
            expect(page.locator("#when")).to_contain_text("21 elementos", timeout=60000)
            expect(page.locator("#map")).to_be_visible()
            page.click("#update")
            expect(page.locator("#status")).to_contain_text("No se encuentra")
            page.click("#tab-map")
            expect(page.locator("#map")).to_be_visible()
            page.click("#tab-ai")
            expect(page.locator("#found")).to_contain_text("No se ha encontrado")
    finally:
        server.shutdown()
        server.server_close()
    assert not errors


def test_an_assistant_without_settings_says_how_to_create_them(tmp_path, chrome, monkeypatch):
    """The Store's app cannot create them itself."""
    from playwright.sync_api import expect, sync_playwright

    client = connect.Client("claude-desktop", "Claude Desktop", tmp_path / "Claude" / "config.json", marker=tmp_path)
    monkeypatch.setattr(connect, "clients", lambda: [client])
    monkeypatch.setattr(connect, "obsidian_vaults", lambda: [tmp_path])
    monkeypatch.setattr(connect, "_private_copy", lambda path: True)
    monkeypatch.setenv("BRAINPLUG_CACHE", str(tmp_path / "cache"))
    desk = desktop.Desk(tmp_path / "data")
    server, url = desktop.start(desk)
    try:
        with sync_playwright() as p:
            page = p.chromium.launch(executable_path=chrome, args=GPU).new_page(locale="es-ES")
            page.goto(f"{url}/?t={desk.token}")
            page.click("#tab-ai")
            page.click("#connect")
            expect(page.locator("#aiStatus")).to_contain_text("Editar configuración")
            client.config.parent.mkdir()
            client.config.write_text("{}", encoding="utf-8")
            page.click("#connect")
            expect(page.locator("#aiStatus")).to_contain_text("Listo")
            expect(page.locator("#found .side.on")).to_have_count(1)
    finally:
        server.shutdown()
        server.server_close()
