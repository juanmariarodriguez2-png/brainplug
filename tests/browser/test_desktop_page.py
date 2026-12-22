"""The desktop app's page in a real browser: build, open the map, close, and find it again."""

import sys
from pathlib import Path

from conftest import GPU

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from helpers import notes_folder  # noqa: E402

from brainplug import connect, desktop  # noqa: E402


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
            page.click("#tab-files")
            expect(page.locator("#status")).to_contain_text("Se ha dejado fuera .claude.json")
            expect(page.locator("#inputs > div")).to_have_count(7)  # the six, and the folder they came from
            page.evaluate("""() => { window.seen = []; for (const k of ['pointerdown', 'mouseup', 'click', 'blur'])
                window.addEventListener(k, e => window.seen.push([k, e.target.outerHTML?.slice(0, 80), e.clientX, e.clientY]), true); }""")
            page.click("text=Usar la carpeta")
            page.wait_for_timeout(1500)
            if page.locator("#inputs > div").count() != 1:
                raise AssertionError(str(page.evaluate("[window.seen, inputs, document.getElementById('inputs').innerText]"))
                                     + str(page.locator("text=Usar la carpeta").bounding_box()) + str(errors))
            expect(page.locator("#inputs > div")).to_have_count(1)
            page.click("#inputs .x")
            desk.pick = lambda kind: [str(vault)]
            page.click("#pickFolder")
            expect(page.locator("#inputs")).to_contain_text(str(vault))
            page.click("#go")
            expect(page.locator("#when")).to_contain_text("20 elementos", timeout=60000)
            expect(page.frame_locator("#map").locator("canvas").first).to_be_visible(timeout=30000)

            (vault / "New.md").write_text("A new note about the vegetable garden and tomatoes.", encoding="utf-8")
            page.reload()  # opened again: straight to the map
            expect(page.locator("#map")).to_be_visible()
            expect(page.locator("#when")).to_contain_text("Hay cambios")
            page.click("#update")
            expect(page.locator("#when")).to_contain_text("21 elementos", timeout=60000)

            vault.rename(tmp_path / "Moved")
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
