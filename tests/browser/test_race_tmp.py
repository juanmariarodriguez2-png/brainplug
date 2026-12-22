import time
from conftest import GPU
from brainplug import connect, desktop
from helpers import notes_folder


def test_race(tmp_path, chrome, monkeypatch):
    from playwright.sync_api import sync_playwright
    monkeypatch.setattr(connect, "clients", lambda: [])
    monkeypatch.setattr(connect, "obsidian_vaults", lambda: [])
    vault = tmp_path / "Vault"
    notes_folder(vault, 20)
    desk = desktop.Desk(tmp_path / "data")
    server, url = desktop.start(desk)
    notes = [str(p) for p in sorted(vault.glob("*.md"))][:5]
    log, n = [], 0
    LISTEN = """w => { window.seen = []; if (!window.h) { window.h = 1; for (const k of ['pointerdown', 'pointerup', 'click'])
        addEventListener(k, e => seen.push([k, e.target.id || e.target.className || e.target.nodeName, e.clientX, e.clientY, Math.round(e.timeStamp)]), true); } }"""
    with sync_playwright() as p:
        page = p.chromium.launch(executable_path=chrome, args=GPU).new_page(locale="es-ES")
        page.goto(f"{url}/?t={desk.token}")
        end = time.time() + 90
        while time.time() < end:
            n += 1
            page.evaluate("async n=>{inputs=n;listInputs();await build({inputs:n,title:'x',lang:'es',topics:null,me:[],pdf:false,private:false,sessions:false})}", notes)
            frame = page.frame(url="**/map**")
            page.evaluate(LISTEN)
            if frame and n % 2:
                try:
                    frame.evaluate(LISTEN)
                except Exception as err:
                    log.append(str(err)[:80])
            page.click("#tab-files")
            page.click("text=Usar la carpeta")
            page.wait_for_timeout(300)
            if page.locator("#inputs > div").count() != 1:
                inner = frame.evaluate("window.seen") if frame and n % 2 else None
                log.append((n, page.evaluate("[seen, document.activeElement.id, Math.round(performance.now())]"), "map:", inner))
    server.shutdown()
    server.server_close()
    assert not log, f"RACE {len(log)}/{n} {log[:4]}"
    assert False, f"RACE none in {n}"
