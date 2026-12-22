"""brainplug app in a real browser: a file that cannot be read is left out by name, and the rest goes on."""

import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from helpers import notes_folder  # noqa: E402

from brainplug import app  # noqa: E402


def test_a_file_that_cannot_be_read_does_not_stop_the_rest(tmp_path, chrome):
    from playwright.sync_api import expect, sync_playwright

    vault = tmp_path / "Vault"
    notes_folder(vault, 20)
    gone = vault / "Gone.md"
    gone.write_text("This note disappears after it is chosen.", encoding="utf-8")
    server, state = app.start(port=8931)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            page = p.chromium.launch(executable_path=chrome).new_page(locale="en-US")
            page.goto(f"http://127.0.0.1:{server.server_address[1]}/?t={state.token}")
            page.set_input_files("#inFolder", str(vault))
            expect(page.locator("#status")).to_contain_text("21 files ready")
            gone.unlink()
            page.click("#go")
            expect(page.locator("#done")).to_be_visible(timeout=60000)
            expect(page.locator("#sum")).to_contain_text("20 items")
            expect(page.locator("#notes")).to_contain_text("1 file could not be read and was left out")
            expect(page.locator("#notes li")).to_have_text(["Vault/Gone.md"])
            server.shutdown()
            server.server_close()
            page.click("#go")
            expect(page.locator("#status")).to_contain_text("Brainplug is not answering any more")
    finally:
        server.server_close()
        state.close()


def test_a_dropped_file_that_cannot_be_opened_does_not_stop_the_rest(tmp_path, chrome):
    from playwright.sync_api import expect, sync_playwright

    notes_folder(tmp_path, 12)
    texts = [f.read_text(encoding="utf-8") for f in sorted(tmp_path.glob("*.md"))]
    server, state = app.start(port=8932)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            page = p.chromium.launch(executable_path=chrome).new_page(locale="en-US")
            page.goto(f"http://127.0.0.1:{server.server_address[1]}/?t={state.token}")
            page.evaluate("""texts => {
                const note = (name, text) => ({ name, isFile: true, file: (res, rej) => text
                    ? res(new File([text], name)) : rej(new DOMException('', 'NotReadableError')) });
                let batch = [note('Locked.md', ''), ...texts.map((text, i) => note(`Note ${i}.md`, text))];
                const folder = { name: 'Vault', isDirectory: true, createReader: () => ({
                    readEntries: res => { res(batch); batch = []; } }) };
                const drop = new Event('drop', { cancelable: true });
                Object.defineProperty(drop, 'dataTransfer', { value: { items: [{ webkitGetAsEntry: () => folder }], files: [] } });
                document.getElementById('drop').dispatchEvent(drop);
            }""", texts)
            expect(page.locator("#status")).to_contain_text("12 files ready")
            expect(page.locator("#status")).to_contain_text("1 file could not be read and was left out")
            page.click("#go")
            expect(page.locator("#done")).to_be_visible(timeout=60000)
            expect(page.locator("#sum")).to_contain_text("12 items")
            expect(page.locator("#notes")).to_contain_text("1 file could not be read and was left out")
    finally:
        server.shutdown()
        server.server_close()
        state.close()


def test_every_file_left_out_is_named(tmp_path, chrome):
    from playwright.sync_api import expect, sync_playwright

    vault = tmp_path / "Vault"
    notes_folder(vault, 20)
    gone = [vault / f"Gone {n}.md" for n in range(8)]
    for note in gone:
        note.write_text("This note disappears after it is chosen.", encoding="utf-8")
    server, state = app.start(port=8933)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            page = p.chromium.launch(executable_path=chrome).new_page(locale="es-ES")
            page.goto(f"http://127.0.0.1:{server.server_address[1]}/?t={state.token}")
            page.set_input_files("#inFolder", str(vault))
            expect(page.locator("#status")).to_contain_text("28 archivos listos")
            for note in gone:
                note.unlink()
            page.click("#go")
            expect(page.locator("#done")).to_be_visible(timeout=60000)
            expect(page.locator("#notes")).to_contain_text("No se pudieron leer 8 archivos")
            assert sorted(page.locator("#notes li").all_inner_texts()) == [f"Vault/{note.name}" for note in gone]
    finally:
        server.shutdown()
        server.server_close()
        state.close()
