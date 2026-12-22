"""Searching the map: a list with the text and the file of each result, and a way to open the original."""

from datetime import timezone

from conftest import GPU

from brainplug import analysis, sources
from brainplug.render import render


def _page(tmp_path):
    vault = tmp_path / "vault"
    (vault / "Garden").mkdir(parents=True)
    filler = "Rows of beans and onions along the fence. " * 12
    (vault / "Garden" / "Riego.md").write_text(filler + "La canción del depósito <azul & verde", encoding="utf-8")
    (vault / "Depósito.md").write_text("Notes about paint and brushes for the wall", encoding="utf-8")
    (vault / "Other.md").write_text("Nothing to see here about trains and boats", encoding="utf-8")
    items = sources.load([vault])
    payload = analysis.analyse(items, timezone.utc)
    return render(payload, tmp_path / "map.html", lang="es")


def test_search_shows_text_and_files(tmp_path, chrome):
    from playwright.sync_api import sync_playwright

    out = _page(tmp_path)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, args=GPU)
        page = browser.new_page(viewport={"width": 1000, "height": 700})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(out.as_uri())
        page.wait_for_function("window.__bp?.ready")

        # accents and capitals do not matter, and a title counts more than the text
        page.keyboard.press("/")
        page.keyboard.type("DEPOSITO")
        hits = page.locator("#foundList .hit")
        assert hits.count() == 2
        assert "Depósito" in hits.nth(0).inner_text()
        assert "Garden/Riego.md" in hits.nth(1).inner_text()
        assert "depósito <azul & verde" in hits.nth(1).inner_text()  # far into the text, and shown as text
        assert hits.nth(1).locator("mark").all_inner_texts() == ["depósito"]

        # every word must be there; the keyboard is enough to open one
        page.fill("#q", "deposito cancion")
        assert hits.count() == 1
        page.keyboard.press("Enter")
        assert not page.locator("#found").is_visible()
        detail = page.locator("#detail")
        assert "La canción del depósito <azul & verde" in detail.inner_text()
        link = detail.locator("a.btn").get_attribute("href")
        assert link == (tmp_path / "vault" / "Garden" / "Riego.md").resolve().as_uri()

        # back to the list, and out of it
        page.click("#dBack")
        assert hits.count() == 1 and not detail.is_visible()
        page.focus("#q")
        page.keyboard.press("Escape")
        assert not page.locator("#found").is_visible()
        page.fill("#q", "zzz")
        assert hits.count() == 0 and "No hay nada" in page.inner_text("#foundList")
        page.fill("#q", "")
        assert not page.locator("#found").is_visible()
        assert page.evaluate("__bp.hits().length") == 0
        assert errors == []
        browser.close()
