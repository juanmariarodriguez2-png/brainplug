"""The map makes an MP4 of the brain turning, on the device and without any of your text."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from conftest import GPU

ROOT = Path(__file__).resolve().parents[2]
SANDBOX = "allow-scripts allow-downloads allow-popups allow-popups-to-escape-sandbox"  # the desktop app's frame
SPY = """
  window.drawn = [];
  const fill = CanvasRenderingContext2D.prototype.fillText;
  CanvasRenderingContext2D.prototype.fillText = function(text, ...args) { window.drawn.push(String(text)); return fill.call(this, text, ...args); };
"""


@pytest.mark.parametrize("lang,framed", [("en", False), ("es", True)])
def test_video_is_made_offline_without_text(site, chrome, tmp_path, lang, framed):
    from playwright.sync_api import expect, sync_playwright

    demo = "demo.html" if lang == "en" else "demo_es.html"
    assert f'sandbox="{SANDBOX}"' in (ROOT / "brainplug/templates/desktop.html").read_text(encoding="utf-8")
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, args=GPU)
        context = browser.new_context(viewport={"width": 1000, "height": 700})
        context.add_init_script(SPY)
        page = context.new_page()
        errors, requests = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        if framed:
            page.route(f"{site}/frame.html", lambda route: route.fulfill(content_type="text/html", body=(
                f'<body style="margin:0"><iframe sandbox="{SANDBOX}" style="width:100vw;height:100vh;border:0" src="/{demo}"></iframe>')))
            page.goto(f"{site}/frame.html")
            view = page.frame(url=f"{site}/{demo}")
        else:
            page.goto(f"{site}/{demo}")
            view = page.main_frame
        view.wait_for_function("window.__bp?.ready")
        context.set_offline(True)
        page.on("request", lambda r: None if r.url.startswith("blob:") else requests.append(r.url))
        # a short one: software graphics take most of a second for each picture
        view.evaluate("Object.assign(__bp.film, { turn: 0.2, end: 0.2 })")
        view.evaluate("() => { __bp.setCut(0.5); __bp.select(3); __bp.state.focus = 1; }")
        size = "() => { const c = document.querySelector('#scene canvas'); return [c.width, c.height]; }"
        before = view.evaluate(size)

        # closed halfway, it stops and gives the map back
        view.click("#videoOpen")
        view.wait_for_function("document.getElementById('videoBar').value > 0")
        view.click("#closeVideo")
        view.wait_for_function("document.getElementById('scene').style.visibility === ''")
        assert view.evaluate(size) == before

        view.click("#videoOpen")
        expect(view.locator("#saveVideo")).to_be_visible(timeout=90000)
        view.wait_for_function("document.getElementById('videoPlay').readyState >= 2")
        assert view.evaluate("(({ videoWidth: w, videoHeight: h, duration: d }) => [w, h, Math.round(d * 10)])(document.getElementById('videoPlay'))") == [1080, 1920, 4]
        with page.expect_download() as download:
            view.click("#saveVideo")
        assert download.value.suggested_filename == "brainplug.mp4"
        target = tmp_path / "brainplug.mp4"
        download.value.save_as(target)
        data = target.read_bytes()
        assert data[4:8] == b"ftyp" and data.index(b"moov") < data.index(b"mdat")

        assert set(view.evaluate("window.drawn")) == {"brainplug.app", "See yours at" if lang == "en" else "Mira el tuyo en"}
        payload = json.loads(view.evaluate("document.getElementById('bp-data').textContent"))
        assert not any(t["name"].encode() in data for t in payload["topics"])
        view.click("#closeVideo")
        assert view.evaluate(size) == before
        assert view.evaluate("[__bp.state.cut, __bp.state.sel, __bp.state.focus]") == [0.5, 3, 1]
        assert requests == []
        assert errors == []
        browser.close()
    if shutil.which("ffprobe"):
        out = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_entries", "stream=nb_read_frames,r_frame_rate",
                              "-of", "json", str(target)], capture_output=True, text=True, check=True)
        assert out.stderr == ""
        assert json.loads(out.stdout)["streams"] == [{"r_frame_rate": "30/1", "nb_read_frames": "12"}]


def test_browser_without_a_video_encoder_says_so(site, chrome):
    from playwright.sync_api import expect, sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, args=GPU)
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.add_init_script("delete window.VideoEncoder")
        page.goto(f"{site}/demo.html")
        page.wait_for_function("window.__bp?.ready")
        page.click("#videoOpen")
        expect(page.locator("#videoStatus")).to_contain_text("cannot make videos")
        expect(page.locator("#saveVideo")).to_be_hidden()
        browser.close()
