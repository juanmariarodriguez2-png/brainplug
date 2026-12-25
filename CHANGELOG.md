# Changelog

## Unreleased

- **Ready for the Microsoft Store.** The same desktop app as a Store package, which installs without
  Windows' warning and updates itself. It connects your assistants through their own settings files; one
  that has none yet (a Claude Desktop just installed) has to create it first, and the app says how.

## 0.9.0 — 2026-12-25

- **Share your brain as a video.** A button on the map makes a ten-second vertical MP4 of your brain turning,
  ending in brainplug.app, to share or download. It is made on your device, from the shape and colours only:
  no titles, text or topic names.
- **Your computers on your phone.** The web app on a phone has a button that brings the files your computers
  keep in the shared folder (`--share`) and draws them together at once. Installed, it remembers each
  computer, so bringing one up to date does not lose the others. If the phone keeps loading a file from
  the cloud and never hands it over, the app says how to get around it.

## 0.8.1 — 2026-12-23

- **A new version shows its new map.** After an update, the desktop app opened the map that the previous
  version had drawn, and the new design only appeared after pressing Update. It now refreshes it by itself.

## 0.8.0 — 2026-12-22

- **A file Brainplug does not know no longer stops the rest**, such as an app's settings picked by
  mistake among your notes: it is left out and named. On the website too.
- **Brainplug as a desktop app.** A window of its own that remembers your files and folders, opens on
  the brainplug you already have, updates it with one button and connects your assistants without a
  terminal. Installers for Windows, Mac and Linux, with everything inside (no Python needed), come with
  each release; from the Python package it is `pip install "brainplug[desktop]"` and `brainplug desktop`.
- **The web app can be installed on a phone.** Open brainplug.app/app on the phone and add it to the
  home screen: it gets its own icon and window, opens without a connection, and starts on the last map
  you made there, which is kept on that device only and can be deleted from it. On Android, other apps
  can share files with it, such as a chat exported from WhatsApp.

## 0.7.2 — 2026-12-22

- **A search that finds your text and files.** Type in the box (or press `/`) and a list shows every item
  with all your words: its title, the passage where they are, the app, the date and the file. Accents
  and capitals do not matter. The dots of the results stay lit in the map.
- **Open the original.** An item opens with its whole text, and with a button for where it lives: ChatGPT,
  Claude, Obsidian, or the file itself. A Word, PDF or text file opens from a map saved on your computer;
  elsewhere its path can be copied.
- The map file now holds up to 20,000 characters of each item, so that search can read them, instead of
  the first 180, and where your files are. `--private` leaves all of it out, and a note marked private
  keeps only its first 180.

## 0.7.1 — 2026-12-22

- **Several computers, one brain.** With `--share`, `connect`, `mcp` and the new `brainplug share`
  write what each computer read into a folder they all see (Google Drive, iCloud, a USB stick…)
  and read what the others wrote, each thing once: chats are merged, an edited note is kept in
  its newest version, copies are dropped. The same text is also written as plain files a phone
  can read through Claude's connector to that service. Off by default; private notes and what
  you left out are never written there. The web app reads such a folder too.

## 0.7.0 — 2026-12-22

- **A brain and a galaxy with real detail.** The brain keeps its shape and is now a dense,
  luminous cloud: a frayed cortex, a full inside, the cerebellum, the spinal cord, and fans of light that
  open from the middle of each topic. The galaxy is drawn like the Milky Way seen from
  above: a round disc with a golden bar, long arms wound around it, blue gas, dark dust and rosy knots
  where stars are born. Up to 300,000 fine points draw them (80,000 on phones), and slower computers draw fewer.
- **Colour in motion.** A slow wave of colour, like RGB lights, flows through the dust and the spinal cord.
  Your items keep the colour of their topic, and choosing a topic stops the wave. The **RGB** button
  turns it off; it starts off when the system asks for reduced motion.
- That dust is scenery and is never counted or opened: only the bright shapes are yours. It takes the
  colour of the topic next to it, follows the filters and the time-lapse, and **Scenery** hides it.
- The galaxy spreads items by the order of their dates, so a record written mostly this month fills
  the disc instead of crowding the rim.
- Topic names no longer overlap: where two meet, the larger topic is shown.
- Generated files are about 250 KB smaller, because the outline is now computed when they open.

## 0.6.3 — 2026-12-22

- **Every file left out is named.** `brainplug app` listed only the first five. And a PDF or Word file
  that was locked, or not downloaded from the cloud yet, was left out of a folder without a word, in
  every command: it is now named like the rest. A file given on its own no longer stops the others.
- **No false alarm on Windows.** When Windows kept a temporary copy in use, `brainplug app` said that
  Brainplug was not answering. It now starts with a new folder and goes on.
- **Your assistants can read your PDFs.** `brainplug connect <vault> --pdf` includes the PDFs inside your
  vault. It is off unless you ask, because they are often other people's writing.
- `connect`, the README and the website say when claude.ai in a browser can use Brainplug: in a chat
  linked to your computer, while the desktop app is open there.
- **Coloured text that moves**, like RGB lights, on the website, in the app, in the map and in the
  extension. It stays still if your system asks for reduced motion.
- The repository is now github.com/juanrde/brainplug, and the MCP Registry lists Brainplug as
  `io.github.juanrde/brainplug`. The package on PyPI and its commands keep their names.

## 0.6.2 — 2026-12-22

- **One unreadable file no longer stops everything.** In `brainplug app`, a file the browser could not
  read (open in another program, changed since you chose it, not downloaded from OneDrive yet) ended
  in "Failed to fetch". It is now left out and named, and the rest goes on. The same in a folder
  given by its path, and with files you drop on the page, where one that could not be opened lost the
  whole drop. If Brainplug itself was closed, the page says so.
- The website explains that `~/Vault` is an example, to be replaced with the path of your notes.

## 0.6.1 — 2026-12-16

Fixes found on a Windows PC.

- **Claude Desktop from the Microsoft Store.** Recent versions read their settings from
  `%LOCALAPPDATA%\Claude-Data\<package>` and leave the old folder behind, so `connect` wrote a
  file the app no longer reads, and `doctor` checked that one. Both now use the new folder (and
  skip the old one once the app has moved), and `doctor` says which file it checked. Run
  `brainplug connect` again after updating.
- **`doctor` and `log` no longer fail when another program reads what they print on Windows**,
  such as an assistant running them, or `> file.txt`. Windows gives those an old code page with no
  ✓ or →; Brainplug now writes UTF-8 there, and elsewhere replaces what a terminal cannot show.
- **Old Claude Code entries.** `doctor` points out a Brainplug that Claude Code keeps for one folder
  only (the local scope, in `~/.claude.json`) when it is not yours, because in that folder it wins,
  and says how to remove it.

## 0.6.0 — 2026-12-16

### More of what you write
- New sources, in both the Python package and the web app: **Telegram** (`result.json`),
  **Discord** (your data package), **Slack** (a workspace export), **Evernote** (`.enex`),
  **Google Keep** (Takeout), **Day One** (JSON), **Kindle** (`My Clippings.txt`), **Roam** (JSON),
  **Bear and Ulysses** (TextBundle), and the chats you typed into **Gemini CLI** and **LM Studio**
  on this computer (`--sessions`, which already read Claude Code and Codex).
- Only your own words, as always: in Telegram and Slack only the messages you sent (pass `--me`
  with your Slack email; Telegram tells by itself when it can), one item per chat and day.
- The web app's export guide covers each new app, and its checklist reminds you to request the
  Discord package, which can take up to 30 days.

### What stays out
- **Private notes.** A note with `private: true` (or `privado: sí`, or `brainplug: private`) in
  its frontmatter, or the tag `#private` / `#privado`, stays in your own map but is never given
  to an assistant, and `--vault` and `--dataset` leave it out. A private "About me" is not used.
- **Rules by folder and by word.** `Brainplug/Excluded.md` can now leave out a folder of your
  vault (`` - folder: `Journal/Health` ``) or everything that mentions a word or a name
  (`` - word: `Laura` ``), now and later, in the map, the web app and the memory server alike.
  Assistants add such rules with `exclude(folder=…)` or `exclude(word=…)` when you ask; a word
  that would empty most of your brain is refused.
- **Keys are masked.** API keys, tokens and private keys pasted into any note, chat or message
  become `[secret]` as your files are read, in every source and in both engines.

### Knowing what your assistants read
- **Access log.** Each call to the memory server is noted on this computer: which assistant,
  which tool, what it asked, and the codes and titles of the items it was shown (never the
  text). `brainplug log` lists it, `brainplug log --clear` deletes it, `brainplug mcp --no-log`
  (or `BRAINPLUG_NO_LOG=1`) turns it off, and `brainplug doctor` sums up the last 7 days.
  `connect` now names each assistant (`--client`) so the log can tell them apart: run it again
  to add the names.
- **Search by dates.** `recall` takes `since` and `until` (`2024`, `2024-03` or `2024-03-15`), and
  with no query lists what you wrote in that period; `timeline` can keep to one app.
- **Update notice.** `brainplug doctor` tells you when a newer Brainplug is out. It is the one
  request Brainplug makes on its own, to pypi.org, for the version number;
  `BRAINPLUG_OFFLINE=1` skips it.

### Fixes
- Notes so alike that they cannot be split into topics (a daily template, say) no longer stop
  the analysis.
- The cache folder is made readable only by you on macOS and Linux, as the index file already was.

## 0.5.1 — 2026-12-15

- Back to the brain with its short spinal cord, as in 0.4.3: the nervous system of 0.5.0 is
  gone, and the map, the web app and the pictures look as they did before.

## 0.5.0 — 2026-12-15

### A nervous system under the brain
- The spinal cord is longer and curves like a real spine, and it is your timeline: one vertebra
  per month, the newest just under the brain.
- From each vertebra leaves a nerve for every app you wrote in that month (ChatGPT, Claude,
  Gmail, WhatsApp, Obsidian…), longer when you wrote more, coloured by that month's main topic
  there, and splitting into finer fibres. Each app keeps its own direction, so its nerves line up.
- Every message you wrote sits on its nerve, and impulses run along the nerves and up the cord;
  when one reaches the top, the brain lights up.
- Point at a nerve to see the app, the month and how much you wrote; click it to list what you
  wrote there that month. A vertebra shows the whole month, app by app. Years are marked on the
  spine, and search, topic and app filters light the nerves up too.
- Both engines, Python and the browser, build the same nerves, vertebrae and cord, and a test
  checks it. In the Galaxy layout the nervous system fades and the messages form the core, as before.

## 0.4.3 — 2026-12-09

- Each MCP tool now spells out its four hints (`readOnlyHint`, `destructiveHint`, `idempotentHint`,
  `openWorldHint`) as plain true/false, so directories that read the code, not only clients that
  ask the server, see them. What the server tells clients is unchanged, and a test now checks it.
- The README, and so the PyPI page, says how to install uv on Windows, macOS and Linux, and how
  to restart Claude Desktop so it loads Brainplug.
- Publishing can run again for a version that is already out, so a GitHub release can follow a
  release made by hand.

## 0.4.2 — 2026-11-15

Found by the first real use, asking "when did I first write about…":
- Word files written by AI assistants no longer claim to be from 23 December 2013. python-docx,
  which they often use to write them, stamps every new document with its template's date. That
  date, and impossible ones (before 1990 or in the future, in Word files and PDFs alike), are now
  ignored: the document's "modified" date is used when it is real, and otherwise the file's own
  date. The index kept by the MCP server is rebuilt once with the new version, so the corrected
  dates show up after updating.
- `brainplug connect` says how to restart Claude Desktop, which keeps running after its window
  closes, and that claude.ai in a browser, even installed as an app, cannot start Brainplug.

## 0.4.1 — 2026-11-15

Found by the first install on Windows:
- `brainplug connect` finds Claude Desktop installed as a Windows app package (MSIX), which
  reads its settings from a copy under `%LOCALAPPDATA%\Packages\Claude_…\LocalCache\Roaming\Claude`
  instead of `%APPDATA%\Claude` (its own "Edit Config" button may open the other one).
- `brainplug doctor` waits for your files to be read and says how big your brain is.
- `brainplug brain` no longer creates a folder for a path that does not exist when you ask for
  `--draft-about`, `--context`, `--review` or `--remember` (or start `mcp` on it); setting up a new
  brain still creates the folder, and says so.

## 0.4.0 — 2026-11-14

### Memory for your assistants (MCP server)
- Answers at once: files are read in the background, and the index is kept in this
  computer's cache folder so the next start loads it (25,000 items: first answer in a
  millisecond instead of 25 s, next start in 0.2 s). `--no-cache` turns it off.
- Items have codes that stay the same when files change (`#k3f9a2`), instead of positions.
- Standing preferences saved by an assistant wait for your approval (`pinned: pending`);
  `brainplug brain VAULT --review` approves or archives them.
- `recall(order="oldest")` finds when you first raised something.
- `remember(replaces=…)` corrects a memory and archives the old one, linked both ways.
- `exclude` leaves an item or a whole source out (`Brainplug/Excluded.md`).
- `name_topic` saves clearer topic names in `Brainplug/Topic names.md`, recognised by the topic's
  words after it is recomputed, and used by built maps too (private ones included).
- `brainplug brain VAULT --draft-about` drafts your "About me" note from your writing.
- Read-only tools are marked as such, so assistants can run them without asking.
- `brainplug connect` adds Brainplug to Claude Desktop, Claude Code, Codex, Cursor,
  Windsurf, Gemini CLI, VS Code and LM Studio with an absolute command and a backup;
  `brainplug doctor` checks everything, including a real MCP handshake.

- The MCP SDK is a regular dependency now, so `uvx brainplug mcp --brain VAULT` works as is
  (`brainplug[agent]` still installs). `server.json` describes Brainplug for the official MCP registry.

### Sources
- `--sessions`: what you typed to Claude Code and Codex (never the agent's work; pasted
  keys masked as `[secret]`).
- The same chat in an export and a later capture is merged message by message instead of
  keeping only the longer copy; notes with the same name in two folders are both kept.
- The detected Gmail address and WhatsApp name are shown, marked "unsure" when the evidence is weak.
- ZIP files cannot exhaust disk or memory (depth, entries, compression ratio and size
  budgets; forged sizes are caught).

### Privacy
- `--private` no longer keeps topic keywords in the file.
- The browser extension keeps only messages you send, never drafts (new chat, clear…).
- A privacy policy page: https://brainplug.app/privacy.html

### Website and app
- The app says what works at once and offers a checklist to request each export, with a
  calendar reminder.
- Numbers › Share: a "Your year with AI" image to post, with no titles or text on it.

### Project
- CI on Linux, macOS and Windows, browser tests that really run, ruff.
- Windows: `tzdata` is installed so `--tz` works.
- Ready for PyPI (trusted publishing on release), Chrome Web Store kit (`STORE.md`,
  `scripts/package_extension.py`), `CONTRIBUTING.md`.

## 0.3.0 — 2026-11-13
- First public version.
