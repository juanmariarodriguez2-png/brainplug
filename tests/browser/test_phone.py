"""The web app as an app on a phone: installable, open without a connection, files shared from
other apps, and the last result kept on the device only when it is installed."""

import json
from pathlib import Path

import pytest

from conftest import GPU

NOTES = {f"note-{n}.md": f"# {topic}\n\n" + f"{words} " * 12 for n, (topic, words) in enumerate([
    ("Garden", "tomato seeds soil watering compost"), ("Bread", "flour yeast oven sourdough crust"),
    ("Guitar", "chords strings rhythm melody practice"), ("Greenhouse", "tomato soil seeds glass watering"),
])}
INSTALLED = """const real = window.matchMedia.bind(window);
window.matchMedia = q => (q === '(display-mode: standalone)' ? { matches: true } : real(q));"""
CONTROLLED = "navigator.serviceWorker.ready.then(() => new Promise(ok => navigator.serviceWorker.controller ? ok() : navigator.serviceWorker.addEventListener('controllerchange', ok)))"


@pytest.fixture
def phone(chrome):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, args=GPU)

        def new(installed=False, device="Pixel 7", **extra):
            context = browser.new_context(**{**p.devices[device], "locale": "en-GB", **extra})
            if installed:
                context.add_init_script(INSTALLED)
            page = context.new_page()
            page.errors = []
            page.on("pageerror", lambda e: page.errors.append(str(e)))
            return page

        yield new
        browser.close()


def add_notes(page):
    page.set_input_files("#inFiles", [{"name": n, "mimeType": "text/markdown", "buffer": t.encode()} for n, t in NOTES.items()])


def test_can_be_installed(site, phone):
    page = phone()
    page.goto(f"{site}/app/")
    page.evaluate("window.__ready")
    cdp = page.context.new_cdp_session(page)
    manifest = cdp.send("Page.getAppManifest")
    assert manifest["errors"] == []
    data = json.loads(manifest["data"])
    root = Path(__file__).resolve().parent.parent.parent / "docs" / "app"
    for icon in data["icons"]:
        size = int.from_bytes((root / icon["src"]).read_bytes()[16:20], "big")  # a PNG says its width there
        assert icon["sizes"] == f"{size}x{size}"
    problems = [e["errorId"] for e in cdp.send("Page.getInstallabilityErrors")["installabilityErrors"]]
    assert [p for p in problems if p != "in-incognito"] == []  # test profiles are always private ones
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.errors == []


def test_offers_to_install(site, phone):
    from playwright.sync_api import expect

    page = phone()
    page.goto(f"{site}/app/")
    expect(page.locator("#install")).to_be_hidden()
    page.evaluate("""() => { const e = new Event('beforeinstallprompt', { cancelable: true });
        e.prompt = async () => { window.asked = true; }; dispatchEvent(e); }""")
    page.click("#installGo")
    assert page.evaluate("window.asked")
    expect(page.locator("#install")).to_be_hidden()

    page = phone(device="iPhone 15")
    page.goto(f"{site}/app/")
    expect(page.locator("#install")).to_contain_text("Add to Home Screen")
    expect(page.locator("#installGo")).to_be_hidden()

    page = phone(installed=True, device="iPhone 15")
    page.goto(f"{site}/app/")
    expect(page.locator("#install")).to_be_hidden()


def test_opens_and_builds_without_a_connection(site, phone):
    from playwright.sync_api import expect

    page = phone(installed=True)
    page.goto(f"{site}/app/")
    page.evaluate("window.__ready")
    page.evaluate(CONTROLLED)
    page.context.set_offline(True)
    page.goto(f"{site}/app/?lang=es")
    expect(page.locator("#build")).to_have_text("Crear mi Brainplug")
    page.evaluate("window.__ready")  # engine, viewer, worker and PDF reader, all from the device
    assert page.locator("#offline").inner_text()
    add_notes(page)
    page.click("#build")
    expect(page.locator("#result")).to_be_visible(timeout=60_000)

    expect(page.locator("#lastText")).not_to_be_empty()  # saved
    # The next time, the app opens on the result; deleting it leaves nothing behind.
    page.reload()
    expect(page.locator("#result")).to_be_visible(timeout=20_000)
    expect(page.frame_locator("#frame").locator("#title")).to_contain_text("Brainplug")
    page.click("#back")
    expect(page.locator("#last")).to_be_visible()
    page.click("#lastForget")
    expect(page.locator("#last")).to_be_hidden()
    page.reload()
    page.evaluate("window.__ready")
    expect(page.locator("#result")).to_be_hidden()
    expect(page.locator("#last")).to_be_hidden()
    assert page.errors == []


def test_a_browser_tab_keeps_nothing(site, phone):
    from playwright.sync_api import expect

    page = phone()
    page.goto(f"{site}/app/")
    page.evaluate("window.__ready")
    add_notes(page)
    page.click("#build")
    expect(page.locator("#result")).to_be_visible(timeout=60_000)
    assert page.evaluate("indexedDB.databases()") == []


def test_receives_files_shared_from_another_app(site, phone):
    from playwright.sync_api import expect

    page = phone()
    page.goto(f"{site}/app/")
    page.evaluate("window.__ready")
    page.evaluate(CONTROLLED)
    page.evaluate("""notes => {
        const form = Object.assign(document.createElement('form'), { method: 'post', enctype: 'multipart/form-data', action: './share' });
        const input = Object.assign(document.createElement('input'), { type: 'file', name: 'files', multiple: true });
        const data = new DataTransfer();
        for (const [name, text] of Object.entries(notes)) data.items.add(new File([text], name, { type: 'text/plain' }));
        input.files = data.files; form.append(input); document.body.append(form); form.submit();
    }""", {**NOTES, "Chat de WhatsApp con Ñu.txt": "hola"})
    expect(page.locator("#list li")).to_have_count(len(NOTES) + 1)
    assert page.url == f"{site}/app/"
    expect(page.locator("#list")).to_contain_text("Chat de WhatsApp con Ñu.txt")
    page.reload()  # taken once, and not left on the device
    page.evaluate("window.__ready")
    expect(page.locator("#list li")).to_have_count(0)
    assert page.evaluate("caches.open('brainplug-shared').then(c => c.keys()).then(k => k.length)") == 0
    assert page.errors == []


def computer(name, saved, *titles):
    rows = [{"id": f"note:{t}", "title": t, "created": f"2026-0{n % 9 + 1}-05T10:00:00+00:00", "source": "obsidian", "kind": "note",
             "text": f"{t} " + "tomato soil seeds flour oven " * 9} for n, t in enumerate(titles)]
    data = {"format": "brainplug-device", "version": 1, "device": name, "saved": saved, "items": rows}
    return {"name": f"brainplug-{name}.json", "mimeType": "application/json", "buffer": json.dumps(data).encode()}


def test_brings_the_computers_together(site, phone):
    from playwright.sync_api import expect

    built = "window.__brainplug && window.__brainplug.payload.items.length === "
    page = phone(installed=True, device="iPhone 15")
    page.goto(f"{site}/app/")
    page.evaluate("window.__ready")
    page.set_input_files("#inComputers", [computer("tower", "2026-12-22T19:39:00+00:00", "Garden", "Bread", "Guitar"),
                                          computer("laptop", "2026-12-20T08:00:00+00:00", "Garden", "Lisbon")])
    page.wait_for_function(built + "4", timeout=60_000)  # at once, and the note both have only once
    expect(page.locator("#result")).to_be_visible()

    # Next time: one computer brought up to date, from the map itself, keeps the other.
    expect(page.locator("#lastText")).not_to_be_empty()
    page.reload()
    page.evaluate("window.__ready")
    expect(page.locator("#result")).to_be_visible()
    with page.expect_file_chooser() as chooser:
        page.click("#compAgain")
    chooser.value.set_files(computer("tower", "2026-12-23T09:00:00+00:00", "Garden", "Bread", "Guitar", "Greenhouse"))
    page.wait_for_function(built + "5", timeout=60_000)
    page.click("#back")
    expect(page.locator("#compList li")).to_have_count(2)
    # An older copy does not replace a newer one, and another file is named as what it is.
    page.set_input_files("#inComputers", computer("tower", "2026-12-01T09:00:00+00:00", "Garden"))
    expect(page.locator("#compList")).to_contain_text("4 items")
    expect(page.locator("#result")).to_be_visible()
    page.click("#back")
    page.set_input_files("#inComputers", {"name": "x.json", "mimeType": "application/json", "buffer": b"{}"})
    expect(page.locator("#status")).to_contain_text("brainplug-<name>.json")

    page.click("#lastForget")
    expect(page.locator("#compList")).to_be_hidden()
    page.reload()
    page.evaluate("window.__ready")
    expect(page.locator("#list li")).to_have_count(0)
    expect(page.locator("#compPick")).to_have_text("Bring my computers")
    assert page.errors == []


def test_says_what_to_do_when_the_file_never_arrives(site, phone):
    from playwright.sync_api import expect

    page = phone(installed=True, device="iPhone 15")
    page.goto(f"{site}/app/")
    page.evaluate("window.__ready")
    expect(page.locator("#compStuck")).to_be_hidden()
    with page.expect_file_chooser():
        page.click("#compPick")
    page.reload()  # the app was closed with the picker still loading
    expect(page.locator("#compStuck")).to_be_visible()
    page.reload()
    page.evaluate("window.__ready")
    expect(page.locator("#compStuck")).to_be_hidden()
    page.locator("#inComputers").dispatch_event("cancel")
    expect(page.locator("#compStuck")).to_be_visible()
    page.set_input_files("#inComputers", computer("tower", "2026-12-22T19:39:00+00:00", "Garden", "Bread", "Guitar"))
    expect(page.locator("#result")).to_be_visible(timeout=60_000)
    expect(page.locator("#compStuck")).to_be_hidden()
    assert page.errors == []
