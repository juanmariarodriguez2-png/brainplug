"""The dust that shapes the brain and the galaxy is decoration: it can be hidden, never opened."""

import pytest

from conftest import GPU


@pytest.mark.parametrize("layout", [0, 1])
def test_scenery_is_not_data(site, chrome, layout):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, args=GPU)
        page = browser.new_page(viewport={"width": 1000, "height": 700})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto(f"{site}/demo_es.html")
        page.wait_for_function("window.__bp?.ready")
        page.evaluate(f"__bp.morph({layout}); __bp.pause()")
        page.wait_for_timeout(500)

        scenery = page.evaluate("__bp.scenery()")
        assert scenery["on"] and scenery["total"] >= 60_000 and scenery["drawn"] > 0
        assert "decorado" in page.inner_text("#hint")

        # every point of the scene that opens something is one of the items
        n = page.evaluate("JSON.parse(document.getElementById('bp-data').textContent).items.length")
        spots = page.evaluate("n => Array.from({length: n}, (_, i) => __bp.project(i))", n)
        far = next((x, y) for x in range(300, 900, 7) for y in range(150, 550, 7)
                   if all((s["x"] - x) ** 2 + (s["y"] - y) ** 2 > 20 ** 2 for s in spots))
        page.mouse.click(*far)
        assert page.evaluate("__bp.state.sel") == -1

        # the moving colours can be stopped, and start stopped with reduced motion
        assert scenery["rgb"] is True
        page.click("#rgb")
        assert page.evaluate("__bp.scenery().rgb") is False

        if layout == 0:  # phones draw less, and must start too
            phone = browser.new_page(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
            phone.goto(f"{site}/demo_es.html")
            phone.wait_for_function("window.__bp?.ready")
            assert phone.evaluate("__bp.scenery().total") < scenery["total"]
            assert phone.evaluate("__bp.scenery().rgb") is False
            phone.close()

        page.click("#dust")
        assert page.evaluate("__bp.scenery().on") is False
        page.click("#dust")
        assert page.evaluate("__bp.scenery().on") is True
        assert errors == []
        browser.close()
