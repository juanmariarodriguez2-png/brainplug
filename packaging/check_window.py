"""Open the installed desktop app on a Mac or on Linux, and look at it.

    python packaging/check_window.py /Applications/Brainplug.app/Contents/MacOS/Brainplug out
    python packaging/check_window.py dist/Brainplug-Linux.AppImage out

Their windows cannot be driven from outside like the one on Windows (check_installed.py), so the map is asked
for as the window's page does, and a picture of the screen shows whether the window draws it.
"""

import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tests"))
from helpers import notes_folder  # noqa: E402

MAC = sys.platform == "darwin"


def screen(path: Path) -> Image.Image:
    subprocess.run(["screencapture", "-x", str(path)] if MAC else ["import", "-window", "root", str(path)], check=True)
    return Image.open(path).convert("RGB")


def shows_the_map(picture: Image.Image) -> bool:
    """The middle of the screen is black with bright, coloured dust on it."""
    w, h = picture.size
    middle = picture.crop((w // 3, h // 3, 2 * w // 3, 2 * h // 3)).resize((200, 150))
    pixels = [middle.getpixel((x, y)) for x in range(200) for y in range(150)]
    dark = sum(max(p) < 40 for p in pixels) / len(pixels)
    coloured = sum(max(p) - min(p) > 50 for p in pixels) / len(pixels)
    print(f"middle of the screen: {dark:.0%} dark, {coloured:.0%} coloured")
    return dark > 0.1 and coloured > 0.05


def main(program: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp()).resolve()
    data, vault = work / "data", work / "Mis notas ñ"
    notes_folder(vault, 30)
    env = {**os.environ, "BRAINPLUG_DATA": str(data)}
    running = data / "running.json"

    def start() -> subprocess.Popen:
        before = running.read_bytes() if running.exists() else b""
        app = subprocess.Popen([str(program)], env=env)
        for _ in range(90):
            assert app.poll() is None, f"it closed on its own with {app.returncode}"
            if running.exists() and running.read_bytes() not in (b"", before):
                time.sleep(12)
                assert app.poll() is None, f"it closed on its own with {app.returncode}"
                return app
            time.sleep(1)
        raise SystemExit("the window did not open")

    def ask(path: str, body: dict) -> dict:
        at = json.loads(running.read_text(encoding="utf-8"))
        request = urllib.request.Request(at["url"] + path, json.dumps(body).encode(), {"X-Brainplug-Token": at["token"]})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=180) as answer:
            said = json.load(answer)
        assert said["ok"], said
        return said

    def close(app: subprocess.Popen) -> None:
        subprocess.run(["osascript", "-e", 'quit app "Brainplug"'] if MAC else ["wmctrl", "-c", "Brainplug"], check=True)
        assert app.wait(30) == 0, f"it closed with {app.returncode}"
        assert MAC or not running.exists()  # a Mac ends the program without a goodbye; the next start copes

    app = start()
    try:
        screen(out / "1-first-start.png")
        assert ask("/build", {"options": {"inputs": [str(vault)]}})["items"] == 30
        second = subprocess.Popen([str(program)], env=env)
        assert second.wait(60) == 0 and app.poll() is None, "a second start opened another window"
        print("a second start: brings the open window forward")
        close(app)
        app = start()
        for _ in range(8):  # these computers have no graphics card
            drawn = shows_the_map(screen(out / "2-map.png"))
            if drawn:
                break
            time.sleep(5)
        if not drawn and MAC:  # is it the window, or does this computer draw no 3D at all?
            subprocess.run(["open", "-a", "Safari", str(data / "brainplug.html")], check=True)
            time.sleep(25)
            print("the same map in Safari:")
            safari = shows_the_map(screen(out / "3-safari.png"))
            subprocess.run(["osascript", "-e", 'quit app "Safari"'], check=False)
            assert not safari, "Safari draws the map and the window does not"
            print("NOT CHECKED: this computer shows no 3D, not even in Safari (GitHub's Intel and macOS 26 Macs)")
        assert drawn or MAC, "the window does not show the map"
        print("opened again: straight to the map" if drawn else "opened again, without 3D")
        close(app)
    finally:
        if app.poll() is None:
            app.send_signal(signal.SIGKILL)

    cli = [str(program.with_name("brainplug-cli")) if MAC else str(program)]
    print(subprocess.run([*cli, "--version"], capture_output=True, text=True, check=True).stdout.strip())
    said = subprocess.run([*cli, "doctor", str(vault)], capture_output=True, encoding="utf-8",
                          env={**env, "BRAINPLUG_OFFLINE": "1"}).stdout
    print(said)
    assert "✓ the server starts and answers" in said, "an assistant would get no answer"


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]))
