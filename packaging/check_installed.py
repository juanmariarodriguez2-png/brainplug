"""Drive the installed desktop app as a person would, on a real Windows desktop.

    python packaging/check_installed.py "%LOCALAPPDATA%\\Programs\\Brainplug" out

Drops a folder on the window, builds the map, closes the window, opens it again and finds the map there;
then asks the command line next to it what an assistant would. Needs `pip install playwright pillow`.
"""

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tests"))
from helpers import notes_folder  # noqa: E402

PORT = 9333


def screen(path: Path) -> None:
    from PIL import ImageGrab
    ImageGrab.grab().save(path)


def answer_dialog(path: Path, enters: int = 1) -> None:
    """Type a path in the Windows dialog that has just opened, and accept it. Choosing a folder takes
    two Enters: the first one only goes into it."""
    time.sleep(4)
    subprocess.run(["powershell", "-NoProfile", "-Command", "Add-Type -AssemblyName System.Windows.Forms; "
                    f"[System.Windows.Forms.SendKeys]::SendWait('{path}'); "
                    + "Start-Sleep 2; [System.Windows.Forms.SendKeys]::SendWait('{ENTER}'); " * enters], check=True)


def attach(p):
    """The page inside the app's window, through WebView2's own debugging port."""
    for _ in range(60):
        try:
            browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{PORT}")
            page = next(pg for ctx in browser.contexts for pg in ctx.pages if "127.0.0.1" in pg.url)
            return browser, page
        except Exception:  # noqa: BLE001  (still starting)
            time.sleep(1)
    raise SystemExit("the window did not open")


def close(app: subprocess.Popen) -> None:
    subprocess.run(["taskkill", "/PID", str(app.pid)], check=True)  # without /F: the same as its X button
    assert app.wait(30) == 0, f"it closed with {app.returncode}"


def main(folder: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp()).resolve()  # without the short names (RUNNER~1), which SendKeys would misread
    data, vault = work / "data", work / "Mis notas ñ"
    notes_folder(vault, 30)
    more, copy = work / "More", work / "copy.html"
    more.mkdir()
    (more / "Garden.md").write_text("Tomatoes, beans and a plan for the vegetable garden this spring.", encoding="utf-8")
    env = {**os.environ, "BRAINPLUG_DATA": str(data), "BRAINPLUG_DEBUG_PORT": str(PORT)}
    exe = folder / "Brainplug.exe"

    def start() -> subprocess.Popen:
        return subprocess.Popen([str(exe)], env=env)

    with sync_playwright() as p:
        began = time.monotonic()
        app = start()
        browser, page = attach(p)
        print(f"window open in {time.monotonic() - began:.1f} s")
        expect(page.locator("#files")).to_be_visible()
        screen(out / "1-first-start.png")

        box = page.locator("#drop").bounding_box()
        cdp = page.context.new_cdp_session(page)
        drag = {"x": box["x"] + 40, "y": box["y"] + 40,
                "data": {"items": [], "files": [str(vault)], "dragOperationsMask": 1}}
        for kind in ("dragEnter", "dragOver", "drop"):
            cdp.send("Input.dispatchDragEvent", {"type": kind, **drag})
        expect(page.locator("#inputs")).to_contain_text(str(vault), timeout=10000)
        print("a folder dropped on the window: added by its path")

        page.click("#pickFolder")
        answer_dialog(more, enters=2)
        try:
            expect(page.locator("#inputs")).to_contain_text(str(more), timeout=15000)
        finally:
            screen(out / "1b-after-dialog.png")
        print("a folder chosen in the Windows dialog: added")

        page.click("#go")
        expect(page.locator("#when")).to_contain_text("31", timeout=120000)
        expect(page.frame_locator("#map").locator("canvas").first).to_be_visible(timeout=60000)
        time.sleep(4)
        screen(out / "2-map.png")

        page.click("#save")
        answer_dialog(copy)
        expect(page.locator("#when")).to_contain_text(str(copy), timeout=15000)
        assert copy.read_bytes() == (data / "brainplug.html").read_bytes()
        print("a copy saved where the Windows dialog said")

        second = start()
        assert second.wait(60) == 0 and app.poll() is None, "a second start opened another window"
        print("a second start: brings the open window forward")
        page.click("#tab-ai")
        time.sleep(3)
        screen(out / "3-assistants.png")
        browser.close()
        close(app)
        assert not (data / "running.json").exists()

        app = start()
        browser, page = attach(p)
        expect(page.locator("#map")).to_be_visible(timeout=90000)  # drawn without a graphics card
        expect(page.locator("#when")).to_contain_text("31")
        print("opened again: straight to the map")
        browser.close()
        close(app)

    cli = str(folder / "brainplug-cli.exe")
    print(subprocess.run([cli, "--version"], capture_output=True, text=True, check=True).stdout.strip())
    said = subprocess.run([cli, "doctor", str(vault)], capture_output=True, encoding="utf-8",
                          env={**env, "BRAINPLUG_OFFLINE": "1"}).stdout
    print(said)
    assert "✓ the server starts and answers" in said, "an assistant would get no answer"
    settings = json.loads((data / "settings.json").read_text(encoding="utf-8"))
    assert settings["options"]["inputs"] == [str(vault), str(more)]


if __name__ == "__main__":
    main(Path(os.path.expandvars(sys.argv[1])), Path(sys.argv[2]))
