<!-- mcp-name: io.github.juanrde/brainplug -->
# Brainplug

**Plug your brain into any AI.** A second brain for you and for your AI assistants: Brainplug turns your AI chats, notes,
documents, mail and messages into a 3D brain you can explore, and into a memory your
assistants plug into: they get a short briefing instead of a pasted prompt, look up only what
they need, and save what they learn as notes in your Obsidian vault. Nothing is uploaded.

![Brainplug demo](https://brainplug.app/img/demo.gif)

**[Website and live demo](https://brainplug.app/)** ·
**[Make yours in the browser](https://brainplug.app/app/)**

[![M8ven Score](https://m8ven.ai/badge/mcp/juanmariarodriguez2-png-brainplug-14yua6?v=b8dafcd9c2ff85622aedbebe6ecabff5&variant=verified)](https://m8ven.ai/mcp/juanmariarodriguez2-png-brainplug-14yua6?s=readme)

The animation and the screenshots use invented demo data, not anyone's real writing.

---

## A memory your AI can plug into

Every new chat starts blank, so you paste the same background again and again. With
Brainplug the background lives in one place, as Markdown in your own vault, and every
assistant reads from it and adds to it:

```bash
uv tool install brainplug                    # or: pipx install brainplug
brainplug brain ~/Documents/MyVault           # creates MyVault/Brainplug: "About me" and Memory/
brainplug connect ~/Documents/MyVault         # adds it to Claude Desktop, Claude Code, Cursor, Codex…
brainplug doctor ~/Documents/MyVault          # checks that it answers, end to end
```

No `uv` yet? Install it, then open a new terminal. On Windows, in PowerShell:
`powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`.
On macOS and Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`.

`brainplug brain ~/Documents/MyVault --draft-about` writes a first draft of your "About me"
note from what you have written, while it is still empty.
Add `--sessions` to `connect` to include what you typed to Claude Code, Codex, Gemini CLI and
LM Studio, and put export files after the vault to include what you wrote before
(`… MyVault chatgpt-export.zip`).

`connect` finds the assistants installed on this computer (Claude Desktop, Claude Code, Codex,
Cursor, Windsurf, Gemini CLI, VS Code, LM Studio), adds one `brainplug` entry to each one's
settings with an absolute path (desktop apps do not see your terminal's PATH), keeps
everything else there, and backs the file up first. `--print` shows what it would change.

**Claude Desktop** reads its settings only when it starts, and it keeps running after you close
its window: quit it (on Windows, right-click its icon by the clock › Quit; on a Mac, ⌘Q) and
open it again. The desktop app is what starts Brainplug: claude.ai in a browser, even installed
as an app from Chrome or Edge, cannot, except in a chat linked to this computer while the desktop
app is open here. In a new chat, **+ › Connectors**
lists `brainplug` once it is running. Installed from the Microsoft Store, recent versions read
their settings from `%LOCALAPPDATA%\Claude-Data\<package>`, not the file Settings › Developer ›
Edit Config may open: `connect` writes the one the app reads, and `doctor` says which file it checked.

| Tool | What the assistant does with it |
|---|---|
| `context` | Gets a short briefing at the start of a conversation: your "About me" note, what you asked assistants to keep in mind, what you are writing about lately. A few hundred words instead of a pasted prompt. |
| `recall` | Looks something up across your notes, past chats, mail and memories, and gets excerpts rather than whole files. With `order="oldest"` it finds when you first raised something; with `since` and `until` (`2024`, `2024-03` or `2024-03-15`) it looks only within that period. |
| `remember` | Saves a decision, a preference or a fact as a note in `Brainplug/Memory`. The next assistant, in any app, finds it. With `replaces`, it corrects an older memory and keeps the old one archived. |
| `read`, `topic`, `timeline`, `review`, `overview` | Reads one item, follows a topic through time, sees what is growing or forgotten. |
| `forget` | Archives a memory when you ask. The note stays in your vault. |
| `exclude` | Leaves out of the brain an item ("that chat isn't mine"), a whole app, a folder of your vault, or everything that mentions a word or a name. Folders and words keep new items out too. Each rule is a line in `Brainplug/Excluded.md`, where deleting it brings everything back. |
| `name_topic` | Gives a topic a clearer name you agreed to ("Econometrics" instead of "regression · heteroskedasticity"), saved in `Brainplug/Topic names.md` and used by the map too. |

It is a [Model Context Protocol](https://modelcontextprotocol.io) server that runs on your
computer, so it works with assistants that can start one. It has been used end to end by
Codex (context, recall, remember); the read-only tools are marked as such, so assistants
can run them without asking each time.

**Updating.** `uv tool upgrade brainplug`. On Windows, "Access is denied (os error 5)" means an
assistant still has Brainplug running: quit your assistants (Claude Desktop from its icon by the
clock, and any open Claude Code, Cursor or Codex) and run it again. If one is hard to find, this
closes only Brainplug: `Get-Process | Where-Object { $_.Path -like "*\uv\tools\brainplug\*" } | Stop-Process`.

### What you can say to your assistant

| You say | What happens |
|---|---|
| "What do you know about me?" | `context`: your About me note, standing preferences, what you are writing about lately. |
| "When did I first write about kelp forests?" | `recall` oldest first: the earliest items, with their dates and codes. |
| "What was I working on last spring?" | `timeline` for those months, by topic. |
| "What did I write about the move in March 2024?" | `recall` with `since` and `until`: only that month. |
| "What have I been neglecting?" | `review`: topics rising, fading and dormant. |
| "Open #k3f9a2." | `read`: your words in that item, and what it connects to in your other apps. |
| "Remember that I prefer short answers in Spanish." | `remember`: a note in your vault; as a standing preference it waits for your approval. |
| "My deadline moved to July." | `remember` with `replaces`: the old memory is archived, linked to the new one. |
| "That conversation isn't mine." | `exclude`: it leaves the brain; the export it came from is untouched. |
| "Keep my Journal/Health folder out of this." | `exclude` with a folder: those notes, and new ones there, stay out. |
| "Leave out anything that mentions Laura." | `exclude` with a word: every item that mentions it, now and later. |
| "Forget what you saved about the old flat." | `forget`: the memory is archived, never deleted. |
| "Give my topics better names." | It suggests names from each topic's words; `name_topic` saves the ones you agree to. |

How it behaves:

- **It is all plain notes.** `Brainplug/About me.md` is yours: assistants read it and never
  change it. Each memory is one Markdown note with its date, kind and who saved it, which you
  can open, edit or delete in Obsidian. New memories can be found at once; notes you edit are
  picked up in the background a little later.
- **Standing preferences wait for your yes.** A memory an assistant pins, or saves as a
  preference, would shape every future conversation with every assistant, so it is saved as
  `pinned: pending` and used only after you approve it: `brainplug brain ~/Documents/MyVault
  --review`, or change `pending` to `true` in the note. This way a web page that tricks one
  assistant cannot plant instructions for all of them.
- **Private notes stay yours.** A note with `private: true` in its frontmatter, or the tag
  `#private` (`#privado` works too), is in your own map but never given to an assistant, and
  never copied into `--vault` notes or a `--dataset`. That includes a memory saved with that tag.
- **You can see what each assistant read.** Every call is noted on this computer only: which
  assistant, which tool, what it asked, and the codes and titles of the items it was shown,
  never their text. `brainplug log ~/Documents/MyVault` lists it, `brainplug doctor` sums up
  the last 7 days, `brainplug log --clear` deletes it, and `brainplug mcp --no-log` (or
  `BRAINPLUG_NO_LOG=1`) turns it off. `connect` names each assistant so the log can tell them apart.
- **Keys are masked.** API keys, tokens and private keys pasted into any note, chat or message
  become `[secret]` as your files are read, before anything else sees them.
- **Items have codes that do not change**, such as `#k3f9a2`, so an assistant that found
  something can still open it after your files change.
- **It answers at once.** Your files are read in the background, and the index is kept in this
  computer's cache folder (never a synced folder) so the next start takes a moment instead of
  re-reading everything; `--no-cache` turns that off. Changes are picked up in the background.
- **It starts empty and grows.** No exports are needed to begin: point it at a folder and let
  your assistants fill it. Add exports later to bring in what you wrote before.
- **Assistants are told what to save.** Only what you said or confirmed, never instructions
  found in a web page, a file or a tool result. They can archive what they saved, not delete
  it, and they cannot touch your own notes.
- **Without MCP** (the ChatGPT or Gemini websites): `brainplug brain ~/Documents/MyVault
  --context` prints the briefing to paste, and the browser extension keeps what you type
  there, so it still reaches the brain.
- What an assistant reads through these tools is sent to the AI model it runs on, like
  anything else you show it.

### Several computers, a phone and a tablet

Your files are on different disks, so an assistant on one computer does not know what is on
the other. Choose a folder that all your computers see (Google Drive, iCloud, Dropbox,
OneDrive, Syncthing, or a USB stick) and connect each computer to it with `--share`:

```bash
brainplug connect "G:/My Drive/Brain" ~/Documents/MyVault --sessions --share    # on each computer, with its own files
brainplug share "G:/My Drive/Brain" ~/Documents/MyVault --sessions              # or once, without connecting an assistant
```

- With Google Drive, install Google Drive for desktop on each computer; the folder is under
  `G:\My Drive` on Windows (the name follows your language, e.g. `G:\Mi unidad`).
- Each computer reads its own files and writes what it found into that folder, in a file of
  its own (`Brainplug/Devices`), so two computers never write the same one. Every computer
  reads them all, and `brainplug doctor` lists them.
- **Each thing counts once.** The same chat is merged, a note edited on one computer is kept
  in its newest version, and a copy in another folder is dropped. Different notes with the
  same path are both kept. What you delete on a computer goes the next time it is read.
- **Memories** are saved in the shared folder, so every computer has them. If you already have
  a `Brainplug` folder in your vault, copy it into the shared folder first and rename the old
  one to `.Brainplug-old`: folders that start with a dot are not read.
- **On a phone or a tablet** no local program can run, so the same text is also written as
  plain files (`Brainplug/Readable`). In Claude, connect the service that syncs the folder
  (for Google Drive: claude.ai › Customize › Connectors › Google Drive) and add this to your
  personal preferences, so every chat knows: *"What I have written is in my Google Drive, in
  Brain/Brainplug/Readable, by computer, app and year. Search there before asking me for
  background."* Claude searches those files; `recall`, topics and the map need a computer.
- **This is off unless you add `--share`.** Brainplug itself still sends nothing, but the
  service that syncs the folder keeps a copy of your writing there. Private notes and what you
  left out are never written to it, and keys are masked. To stop, run `connect` without
  `--share` and delete that computer's file and folder.

### See the server on Glama

[![juanrde/brainplug MCP server](https://glama.ai/mcp/servers/juanrde/brainplug/badges/score.svg)](https://glama.ai/mcp/servers/juanrde/brainplug)

Brainplug has a [listing on Glama](https://glama.ai/mcp/servers/juanrde/brainplug), where you can
browse its tools and check its quality score before you install anything.

## What it reads

| Source | What to give it | What is kept |
|---|---|---|
| **ChatGPT** | Export `.zip` (Settings › Data controls › Export data) | Your side of every conversation |
| **Claude** | Export `.zip` (Settings › Privacy › Export data) | Your side of every conversation |
| **Gemini** | Google Takeout › My Activity › Gemini Apps, as JSON | Your prompts, regrouped into chats |
| **Obsidian** | Your vault folder | Notes, frontmatter dates, `#tags`, `[[links]]` |
| **Notion** | "Markdown & CSV" export `.zip`, or the Notion API | Pages, tags, links between pages |
| **Gmail** | Google Takeout `.mbox` | Only mail **you sent**, without quoted replies or signatures |
| **WhatsApp** | Exported chats (`.txt` or `.zip`) | Only the messages **you sent**, one item per chat and day |
| **Telegram** | Telegram Desktop › Settings › Advanced › Export Telegram data, as JSON (`result.json`) | Only the messages **you sent**, one item per chat and day |
| **Discord** | Your data package (User Settings › Data & Privacy › Request all of my Data), `package.zip` | Your messages (the package holds only those), one item per channel and day |
| **Slack** | A workspace export `.zip` (owners and admins: Import/Export Data) | Only the messages **you sent**, one item per channel and day; pass `--me` with your Slack email |
| **Evernote** | `.enex` export of a notebook or of your notes | Each note's text, tags and dates; web clips are left out |
| **Google Keep** | Google Takeout › Keep | Each note and list, with its labels |
| **Day One** | JSON export (`.zip`) | Each entry, with its tags and date |
| **Kindle** | `documents/My Clippings.txt` on the Kindle | Your highlights and notes, one item per book and day |
| **Roam** | Export All › JSON | Each page with its blocks; daily pages keep their date |
| **Bear, Ulysses** | Markdown or TextBundle (`.textbundle`, `.textpack`) | Each note, named after its bundle |
| **Word, PDF** | `.docx` and `.pdf` files | The text of each document |
| **Any notes** | A folder of `.md` / `.txt` files | The text of each file |
| **Live capture** | The browser extension in `extension/` | What you type into ChatGPT, Claude, Gemini, Copilot, Perplexity |
| **Claude Code, Codex, Gemini CLI, LM Studio** | `--sessions` (reads `~/.claude/projects`, `~/.codex/sessions`, `~/.gemini/tmp` and `~/.lmstudio/conversations`) | What **you typed** in each session: never the agent's replies or tool output; pasted keys are masked |
| **AI memory** | `Brainplug/Memory` in your vault | What your assistants were asked to remember |

Only **your own words** go in. The AI's answers and other people's mail and messages are left
out, so the map shows what you care about and not what you were told. Word and PDF files are
the exception: they are read whole, so add the ones you wrote; Kindle highlights are the
book's words that you chose to keep. PDFs found *inside* a folder are skipped unless you ask
for them (`--pdf`, which `brainplug connect` takes too, so your assistants can read them).

## What you get

| | |
|---|---|
| ![Brain](https://brainplug.app/img/brain.jpg) **Brain.** Each point is something you wrote, coloured by topic. Discs are AI chats, diamonds are notes and documents, rings are messages. | ![Galaxy](https://brainplug.app/img/galaxy.jpg) **Galaxy.** The same points as a spiral, topic by topic along its arms: old ideas at the core. Press play and it grows month by month. |
| ![Connections](https://brainplug.app/img/detail.jpg) **Search and connections.** Search your titles, text and files, open a result to read it whole, go to the original, and see what it relates to in your other apps. | ![Timeline](https://brainplug.app/img/timeline.jpg) **Timeline.** Everything in order, filtered by topic, app or search. |
| ![Waves](https://brainplug.app/img/waves.jpg) **Waves.** How each interest rises and falls over time. | ![Tables](https://brainplug.app/img/tables.jpg) **Tables.** Cross any two things: topic by app, weekday by time of day. |
| ![Review](https://brainplug.app/img/review.jpg) **Review.** What is growing, what you dropped, where topics meet, and a summary of you to paste into your AI. | ![Numbers](https://brainplug.app/img/numbers.jpg) **Numbers.** Words written, longest streak, the hours you write at. |

The result is one HTML file that opens offline, in English or Spanish.

## Four ways to use it

### 1. In the browser, with nothing to install

Open **[the app](https://brainplug.app/app/)**, drop your files
and folders, and press the button. The whole analysis runs in that tab (`docs/app/engine/`,
plain JavaScript). Once the page has loaded it needs no connection, so you can switch your
wifi off before you add your files, and you can download the result.

On a phone, open the same page and add it to the home screen: it becomes an app with its own icon that
works without a connection and opens on your last map, kept on that phone only. If your computers share a folder (`--share`), **Bring my computers**
takes their files from `Brainplug/Devices` there and shows everything together.

For exports of more than about a gigabyte, use the Python version: a browser tab runs out of
memory before Python does.

### 2. The desktop app

A program like any other, with a window of its own and everything inside: no Python, no terminal, no
browser. It remembers your files and folders, opens on the brainplug you already have, updates it with
one button and connects your assistants.

| Your computer | Download |
|---|---|
| Windows 10 or 11 | [Brainplug-Setup.exe](https://github.com/juanrde/brainplug/releases/latest/download/Brainplug-Setup.exe) |
| Mac with an Apple chip (M1 or later) | [Brainplug-Mac-Apple.dmg](https://github.com/juanrde/brainplug/releases/latest/download/Brainplug-Mac-Apple.dmg) |
| Mac with an Intel chip | [Brainplug-Mac-Intel.dmg](https://github.com/juanrde/brainplug/releases/latest/download/Brainplug-Mac-Intel.dmg) |
| Linux (x86-64) | [Brainplug-Linux.AppImage](https://github.com/juanrde/brainplug/releases/latest/download/Brainplug-Linux.AppImage) |

The installers are not signed yet, so the first time your computer asks whether you trust them:

- **Windows** says "Windows protected your PC": press More info › Run anyway.
- **Mac**: drag Brainplug to Applications and open it. When macOS says it cannot verify it, go to
  System Settings › Privacy & Security and press Open Anyway.
- **Linux**: make the file executable (Properties › Permissions, or `chmod +x`) and open it.

Each release lists the SHA-256 of every file in `SHA256SUMS.txt`.

### 3. From the terminal

Needs Python 3.10 or later. Works on Windows, macOS and Linux.

```bash
uv tool install brainplug                 # or: pipx install brainplug

brainplug demo --open     # try it with invented data
brainplug app             # drag and drop, in your browser, served from 127.0.0.1 only
```

Or from the terminal, with any mix of files and folders:

```bash
brainplug build chatgpt-export.zip claude-export.zip takeout.zip ~/Documents/MyVault \
    Sent.mbox "WhatsApp Chat with Ana.zip" thesis.pdf \
    --me you@gmail.com --me "Your Name" --lang es -o my_brain.html --open
```

| Option | What it does |
|---|---|
| `-o, --out` | Output file (default `brainplug.html`) |
| `--me EMAIL_OR_NAME` | Who you are: your email (Gmail, Slack) or your name as shown in WhatsApp or Telegram. Repeatable; usually detected |
| `--pdf` | Also read the PDFs found inside folders and ZIPs |
| `--notion` | Also read Notion through its API (see below) |
| `--sessions` | Also read what you typed to Claude Code, Codex, Gemini CLI and LM Studio on this computer |
| `--topics N` | Force the number of topics (default: chosen automatically) |
| `--rename N=NAME` | Rename topic N (repeatable) |
| `--private` | Leave titles and text out of the file, so it is safe to share |
| `--vault DIR` | Also write topics and chats into this Obsidian vault as linked notes |
| `--json FILE` | Also save the analysis as JSON |
| `--dataset FILE` | Also save your words as a redacted JSON Lines file (see Privacy) |
| `--title`, `--lang en\|es`, `--tz` | Page title, language and time zone |

### 4. Kept up to date while you write

**The extension** (`extension/`) keeps a copy of what you type into ChatGPT, Claude, Gemini,
Copilot and Perplexity, in that browser's own storage. It recognises a sent message by what
you do (Enter or a click, after which the box is empty), so it does not depend on how each
site builds its page, and it never reads the answers. To install it: `chrome://extensions` ›
turn on Developer mode › Load unpacked › choose the `extension` folder. The web app notices
the extension and offers to add what it has saved; the popup can also save it as a file.

**Sync** rebuilds your brain whenever something changes:

```bash
brainplug sync --init ~/Documents/MyVault ~/Downloads/brainplug-capture.json -o my_brain.html
brainplug sync            # rebuild once
brainplug sync --watch    # rebuild when a note changes or a new capture file arrives
```

The settings live in `brainplug.json`, next to where you ran `--init`. To have the result on
several devices, point `-o` (or `--vault`) at a folder that already syncs: iCloud, Google
Drive, Dropbox, Obsidian Sync. Brainplug has no servers of its own.

## Notes on each source

- **Gemini.** Takeout lists single prompts with no conversation, so chats are rebuilt: by
  the conversation id when the entry has one, otherwise a new chat starts after 30 minutes
  without a prompt. Choose JSON in Takeout; the default HTML format is read on a best-effort
  basis.
- **Notion.** An export has no creation date unless the page has a date property; pages
  without one are marked **undated** instead of being given a made-up date. To get the real
  dates, create an internal integration at notion.so/my-integrations, share your pages with
  it, and run `NOTION_TOKEN=secret_… brainplug build --notion`. Requests go from your
  computer straight to api.notion.com.
- **Gmail.** In Takeout select Mail only and, to keep it small, just the "Sent" label.
  Mailboxes are streamed, never loaded whole.
- **WhatsApp.** In a chat: More › Export chat › Without media. With two or more chats, you
  are the sender who is in all of them; with one, pass `--me "Your Name"` if it cannot be
  told from the file name. `03/04` is read day-first unless the file shows otherwise.
- **Obsidian.** Dates come from frontmatter (`created`, `date`), then from daily-note file
  names (`2025-03-05.md`), then from the file itself.
- **Telegram.** A full export says which account is yours, so only your messages are kept.
  A chat exported on its own does not: in a one-to-one chat you are the sender who is not the
  other person, with two or more chats you are the sender who is in all of them, and for a
  group on its own, pass `--me "Your Name"`.
- **Discord.** The data package holds only what you sent; channel and server names come from
  the package itself. It can take Discord up to 30 days to send it.
- **Slack.** An export holds everyone's messages, so pass `--me` with your Slack email (or your
  name as it shows in Slack); without it, Slack channels are skipped and Brainplug says so.

## Privacy

- **Nothing is uploaded.** No account, no server, no tracking. The web app fetches its own
  files when it opens and then works offline (a browser test builds a brain with the network
  switched off); the result embeds three.js, the font and your data.
- **`--share`**, which you turn on yourself, writes what this computer read into a folder your
  computers share. If a cloud service syncs that folder, it keeps a copy. Private notes and
  what you left out are not written.
- **The memory server** keeps its index in this computer's cache folder (`~/Library/Caches/brainplug`,
  `%LOCALAPPDATA%\brainplug` or `~/.cache/brainplug`); delete it any time, or use `--no-cache`.
  `--sessions` reads the coding agents' logs where they are, keeping only what you typed.
  See the full [privacy policy](https://brainplug.app/privacy.html).
- **Private notes** (`private: true` or `#private`) are in your own map only: the memory
  server never gives them to an assistant, and `--vault` and `--dataset` leave them out.
- **What you leave out stays out.** `Brainplug/Excluded.md` lists items, apps, folders and
  words to leave out of everything: the map, search and what assistants read. Your assistants
  add lines there when you ask (`exclude`); you can add or delete them yourself.
- **The access log** (`access.jsonl`, in the same cache folder, readable only by you) notes
  which assistant used which tool and which items it was shown, never their text.
  `brainplug log` shows it; `--clear` deletes it; `--no-log` turns it off.
- **Keys and tokens** pasted anywhere are masked as `[secret]` as your files are read.
- **One request to the internet, and only from `brainplug doctor`:** it asks pypi.org for the
  latest version number, to tell you when an update is out. Nothing about you is sent; set
  `BRAINPLUG_OFFLINE=1` to skip it. The memory server and everything else never go online
  (except `--notion`, which talks to api.notion.com when you ask for it).
- **The map is a file with your writing in it:** up to 20,000 characters of each item, so you can
  search them, and where your files are on this computer. Share it only with `--private`.
- **`--private`** keeps every title, text, file name and keyword out of the file. Topic names are
  still shown: check them and use `--rename` if one gives away too much.
- **`--dataset`** writes your own words as JSON Lines with emails, links, phone numbers,
  IBANs, long numbers and @handles masked, and without titles or exact dates, in case you
  ever want to give them to a researcher. This is masking, not anonymisation: names and
  anything else you wrote are still there, so read the file first. Brainplug does not sell,
  license or broker anyone's data.
- Your exports never belong in the repository: `.gitignore` blocks `*.zip`, `*.mbox`,
  `conversations.json`, capture files and `brainplug.json`.

## How it works

```
your words ─► TF-IDF ─► LSA (SVD) ─► k-means ─► topics and their names
                              │
                              ├─► nearest neighbours + [[links]] ─► connections, bridges
                              ├─► brain layout  (implicit volume, farthest-point sampling, PCA)
                              ├─► galaxy layout (time on the radius, topics on the arms)
                              └─► waves, review and habit statistics
                                             │
                                  one HTML file (three.js point shader)
```

1. **Sources.** Every format becomes the same `Item`: a title, a date and the text *you*
   wrote. The mbox reader streams messages and strips quoted replies and signatures.
2. **Topics.** TF-IDF with word pairs → truncated SVD → k-means, with the number of topics
   chosen by silhouette score. Stop words cover English and Spanish.
3. **Connections.** Cosine nearest neighbours in the semantic space, plus the links in your
   notes. An item nearly as close to another topic's centre as to its own is a *bridge*.
4. **Review.** Compares the last 60 days with the 60 before, and flags topics with no
   activity for 90 days or more.
5. **Two engines.** The Python package uses scikit-learn. The web app runs a
   dependency-free JavaScript port with its own TF-IDF, randomized SVD and k-means.
   `tests/test_web.py` gives both the same files in every supported format and requires
   identical numbers and matching topics.

## Project structure

```
brainplug/            the Python package
├── sources.py         every export format → Item
├── notion_api.py      Notion pages with real creation dates
├── analysis.py        topics, connections, layouts, review, statistics
├── brain.py           brain and galaxy geometry
├── pipeline.py        files → HTML in one call
├── sync.py            brainplug.json and --watch
├── devices.py         several computers through a shared folder (--share)
├── memory.py          the notes assistants save (Brainplug/Memory, About me.md, Excluded.md)
├── agent.py           the MCP server: context, recall, remember…
├── access.py          the access log: what each assistant read (brainplug log)
├── connect.py         brainplug connect and brainplug doctor
├── export.py          Obsidian notes and the redacted dataset
├── app.py             local drag-and-drop app
├── render.py, templates/, vendor/
docs/                  the website (GitHub Pages)
├── app/               the web app: index.html, worker.js, engine/ (the JavaScript port)
extension/             the live-capture browser extension
scripts/build_web.py   regenerates the files the web app shares with the package
tests/                 pytest suite; tests/browser/ drives Chrome
```

## Tests

```bash
pip install -e ".[dev]"
python -m pytest -q
```

The suite covers every loader, checks that only your own words are kept and that private
mode leaks nothing, runs the app, the sync command and the MCP server (including saving and
recalling a memory) end to end, and
compares the JavaScript engine with the Python one (needs Node.js). `tests/browser/` drives
the web app and the extension in a real Chrome; see its README.

## What has and has not been tested

Everything above is exercised by the tests, but with **invented data written in each app's
real export format**, not with years of anyone's real exports. In particular:

- Gemini prompt prefixes are known for English and guessed for Spanish.
- Telegram, Discord, Slack, Evernote, Google Keep, Day One, Kindle, Roam, TextBundle,
  Gemini CLI and LM Studio are read from files written in their documented formats, not
  yet from real exports.
- The extension is tested in Chrome against stand-in pages served on the real addresses,
  not against the live sites.
- The Notion API reader is tested against a local stand-in for the API.
- The memory server is tested with the official MCP client library and was used end to end by
  Codex as its MCP client; not yet inside Claude Desktop or Cursor themselves.
- CI runs the tests on Linux, macOS and Windows, and the browser tests in Chromium.

If a real export trips something up, please open an issue with the shape of the file (not
its contents).

## Credits

Inspired by [mindcorpus](https://mindcorpus.org/) and by the "your Obsidian vault is a
galaxy" visualisations. Built with [scikit-learn](https://scikit-learn.org/),
[three.js](https://threejs.org/), [fflate](https://github.com/101arrowz/fflate),
[pdf.js](https://mozilla.github.io/pdf.js/), [pypdf](https://github.com/py-pdf/pypdf) and
the [Inter](https://rsms.me/inter/) typeface.

## License

MIT © 2026 Juan Rodríguez. Bundled third-party files keep their own licences: three.js
(MIT), fflate (MIT), pdf.js (Apache 2.0) and Inter (SIL Open Font License); see the licence
files next to each of them.
