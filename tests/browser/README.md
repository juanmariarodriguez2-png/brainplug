# Browser checks

These drive the real pages in Chrome, so they are not part of the normal test run
(`python -m pytest` skips them unless Playwright and Chrome are available).

```bash
pip install playwright pytest
export BRAINPLUG_CHROME=/path/to/chrome      # Chrome for Testing or Chromium
python -m pytest tests/browser -q
```

* `test_web_app.py` opens `docs/app/`, adds one file of every supported format, builds the
  brain in the page and checks that the numbers match the Python package, that the result
  renders and that the page talks to no other server.
* `test_phone.py` opens the web app on an emulated phone: it can be installed, opens and builds
  without a connection, takes files shared from other apps, and keeps the last result only when installed.
* `test_local_app.py` opens `brainplug app`, takes away a file after it is chosen, drops one
  that cannot be opened, and checks that each is named and the rest is built.
* `test_shared_folder.py` opens a folder shared by two computers in both apps and checks that each
  thing appears once.
* `test_video.py` makes a short video of the brain, also inside the desktop app's sandboxed frame, plays and downloads it,
  and checks that only brainplug.app is written on it and the map comes back as it was.
* `test_extension.py` loads `extension/` into Chrome, types into stand-in pages served on
  the real addresses of ChatGPT, Claude, Gemini and Perplexity, and checks what is stored:
  only what you sent, nothing while paused, the same conversation id as the address bar.
  It then hands the captures to the web app. The live sites themselves are not contacted.
