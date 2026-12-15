"""The nervous system under the brain: a nerve per app and month, a vertebra per month."""

import pytest

from conftest import GPU

FARTHEST = """() => {  // the drawn message farthest to the right: out on a nerve, away from the cord
  let best = null;
  for (let j = 0; j < window.__bpData.spine.length; j += 3) {
    const p = window.__bp.projectMessage(j);
    if (!best || p.x > best.x) best = p;
  }
  return best;
}"""


@pytest.mark.parametrize("lang", ["en", "es"])
def test_nerves_and_vertebrae(site, chrome, lang):
    from playwright.sync_api import sync_playwright

    msgs, items = ("messages", "items") if lang == "en" else ("mensajes", "elementos")
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, args=GPU)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto(f"{site}/{'demo.html' if lang == 'en' else 'demo_es.html'}")
        page.wait_for_function("window.__bp?.ready")
        page.evaluate("() => { window.__bp.pause(); window.__bp.yaw(-0.35); "
                      "window.__bpData = JSON.parse(document.getElementById('bp-data').textContent); }")
        data = page.evaluate("window.__bpData")
        months, nerves = data["months"], data["nerves"]
        assert len(data["vertebrae"]) == len(months) and nerves

        # a nerve: hovering names the app, the month and how much was written; clicking lists it
        spot = page.evaluate(FARTHEST)
        app_month, _, count, *_ = nerves[spot["nerve"]]
        page.mouse.move(spot["x"], spot["y"])
        page.wait_for_timeout(250)  # the pointer is checked on every frame
        assert f"{count} {msgs}" in page.inner_text("#tip")
        page.mouse.click(spot["x"], spot["y"])
        app = nerves[spot["nerve"]][1]
        listed = [it for it in data["items"] if not it["u"] and it["d"][:7] == months[app_month] and it["s"] == app]
        assert f"{count} {msgs} · {len(listed)} {items}" in page.inner_text("#detail")

        # a vertebra: the whole month, app by app (with every dot dimmed, only the cord answers)
        page.fill("#q", "nothing-matches-this")
        m = len(months) // 2
        v = page.evaluate(f"window.__bp.projectVertebra({m})")
        page.mouse.move(1, 1)
        page.mouse.move(v["x"], v["y"])
        page.wait_for_timeout(250)
        total = sum(n[2] for n in nerves if n[0] == m)
        tip = page.inner_text("#tip")
        assert f"{total} {msgs}" in tip and len(tip.splitlines()) == 3
        page.fill("#q", "")
        page.evaluate(f"window.__bp.showGroup({{ month: {m} }})")
        whole = [it for it in data["items"] if not it["u"] and it["d"][:7] == months[m]]
        assert f"{total} {msgs} · {len(whole)} {items}" in page.inner_text("#detail")
        browser.close()
    assert errors == []
