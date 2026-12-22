"""A folder shared by two computers, opened in the web app and in the local app: each thing once, in both."""

import json
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from helpers import notes_folder  # noqa: E402

from brainplug import app, devices, memory  # noqa: E402
from brainplug.pipeline import Options  # noqa: E402


def test_shared_folder_in_both_apps(tmp_path, chrome, site):
    from playwright.sync_api import expect, sync_playwright

    shared, desktop, laptop = (tmp_path / n for n in ("Shared", "desktop", "laptop"))
    memory.init(shared)
    notes_folder(desktop, 20)
    notes_folder(laptop, 20)  # the same notes on both
    (laptop / "Lisbon.md").write_text("Train tickets to Lisbon are booked for the second weekend", encoding="utf-8")
    for name, folder in (("desktop", desktop), ("laptop", laptop), ("desktop", desktop)):
        together = devices.load(Options(inputs=[str(folder)]), shared, name, lambda text: None)
    assert len(together) == 21

    server, state = app.start(port=8941)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=chrome)
            page = browser.new_page(locale="en-US")
            page.goto(f"http://127.0.0.1:{server.server_address[1]}/?t={state.token}")
            page.set_input_files("#inFolder", str(shared))
            page.click("#go")
            expect(page.locator("#done")).to_be_visible(timeout=60000)
            expect(page.locator("#sum")).to_contain_text("21 items")

            page = browser.new_page(locale="en-US")
            page.goto(site + "/app/")
            page.set_input_files("#inFolder", str(shared))
            page.click("#build")
            page.wait_for_function("document.getElementById('frame').src.startsWith('blob:')", timeout=60000)
            viewer = page.frame_locator("#frame")
            data = json.loads(viewer.locator("#bp-data").text_content(timeout=60000))
            assert data["numbers"]["items"] == 21 and sum(i["t"] == "Lisbon" for i in data["items"]) == 1
    finally:
        server.shutdown()
        server.server_close()
        state.close()
