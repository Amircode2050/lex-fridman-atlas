<div align="center">

![Lex Fridman Podcast Atlas](assets/banner.png)

[![CI](https://github.com/Amircode2050/lex-fridman-atlas/actions/workflows/ci.yml/badge.svg)](https://github.com/Amircode2050/lex-fridman-atlas/actions/workflows/ci.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)
![Runs locally](https://img.shields.io/badge/runs-100%25%20locally-0e7490)

</div>

**Ask the Lex Fridman Podcast anything: a private, offline search engine and knowledge graph that runs on your own machine.**

Roughly 13 million words of conversation, turned into something you can
actually question. Ask what guests said about a topic and get the exact
moments back, with the guest, the episode and a link that opens the video at
the second it was said. See the whole show as topics, a map and a timeline.
Compare what different guests said about the same question.

Runs entirely on your machine. No API key, no account, no cloud, no telemetry.

![Ask the Lex Fridman Podcast anything](assets/home.jpg)

Not affiliated with or endorsed by Lex Fridman. An independent tool that links you to the show's own videos.

**New here?** Read the [step-by-step guide](GUIDE.md).

**Try it online:** [the playground](https://amirrahdari.com/lex-fridman-atlas/) runs in your browser with no install. It browses every topic, the map, the library, people and insights, and searches episode titles, guests and chapter headings. For search by meaning across every word, run the Atlas on your own machine.

## A look around

| | |
|---|---|
| ![Ask](assets/ask.jpg)<br>**Ask**: plain-language questions, real moments, quoted exactly | ![Episode page](assets/episode.jpg)<br>**Episode page**: topic mix, who and what it mentions, similar episodes, chapters |
| ![Topics](assets/topics.jpg)<br>**Topics**: forty themes found in what is actually said | ![Map](assets/map.jpg)<br>**Map**: every conversation, placed by what it discusses |
| ![Library](assets/library.jpg)<br>**Library**: every conversation, with a week-by-week publishing strip | ![People](assets/people.jpg)<br>**People**: the names the show keeps returning to |
| ![Perspectives](assets/perspectives.jpg)<br>**Perspectives**: one question, one answer per guest, side by side | ![Over time](assets/over-time.jpg)<br>**Over time**: how the show's subjects shifted, year by year |

More in the [guide](GUIDE.md).

## What you can do

**Ask.** Type a question the way you'd say it out loud. You get:

- **What the conversations say**: the three closest sentences, quoted exactly
  and never rewritten, each with its episode and a timestamp link.
- **The moments themselves**: up to 20, best match first, grouped by episode,
  each with a **Watch at** button that opens the video at that second and a
  bar showing how closely it matches.

It understands what you **mean**, not just the words you type. Ask *"is the
mind a computer?"* and you'll surface conversations about computation and
consciousness that never use your phrasing.

> *"Who talked about Stoicism and a Roman emperor?"* → Gregory Aldrete, #443,
> at 2:49:42: "Stoicism as a philosophical ideology had a role to play during that time."

**Topics.** The conversations organise themselves into forty topics, from
*Deep Learning & LLM Architecture* to *Grappling & Martial Arts* to *Ancient &
Medieval Empires*. Nobody assigned them. Select one to see the episodes that
spend the most time there: the fastest way to find the five episodes worth
watching on a subject you're new to.

**Map.** Every conversation as a dot, placed near the ones that discuss similar
things and coloured by its main topic. After a search, your results light up
so you can see where in the show the answers live. Switch to **Guests** to see
who bridges which topics.

**Library.** Every conversation in one filterable list (by name, format or topic),
under a strip with one square per week since 2018.

**People.** The people, companies and places mentioned across the show, sized
by how many episodes discuss them, plus a grid of who comes up together.
Select any name to see where it's discussed and the years it peaked.

**Insights.** Four ways to read across all the conversations at once:

- **Perspectives**: ask one question and get one answer from each guest, side
  by side, each one click from the source.
- **Connections**: pick any two names or topics and the Atlas finds the
  shortest chain of conversations between them.
- **Over time**: all forty topics, year by year, showing how the show's
  subjects have shifted.
- **Return visits**: the guests who keep coming back, one dot per conversation.

**Everywhere.** Select any episode for its own page: the topic mix, who and
what it mentions, the most similar episodes, and its chapters with timestamps.
Press `Ctrl K` (`Cmd K` on a Mac) to jump to any conversation, guest, topic or name.
A light/dark switch sits in the header.

## What makes it useful

**It answers across episodes, not within one.** A single guest is one data
point. The value of hundreds of conversations is triangulation: seeing that
four researchers define consciousness four incompatible ways, and reading all
four in one place.

**It never invents a quote.** Results are retrieved passages, not generated
prose. Every line came out of someone's mouth, and the timestamp lets you
confirm it.

**It's genuinely private.** Everything runs on your computer. Your questions
never leave the machine, and there's nothing to sign up for.

**It's fast.** After a one-second warm-up, answers from across the whole
archive come back effectively instantly.

## Quick start

Two ways in. **Option A** is a double-click Windows app for exploring.
**Option B** installs from source and unlocks everything, including search.

| | Topics, Map, Library, People, Insights | Ask and Perspectives (search what was said) | Needs Python |
|---|---|---|---|
| **A · Windows app** | ✅ immediately | No | No |
| **B · From source** | ✅ immediately | ✅ after building your corpus | Yes |

### Option A: Windows app

1. Open the [**Releases**](https://github.com/Amircode2050/lex-fridman-atlas/releases)
   page and download **`Lex.Fridman.Podcast.Atlas.exe`**.
2. *(Optional)* confirm the download is genuine in PowerShell:
   ```powershell
   Get-FileHash ".\Lex.Fridman.Podcast.Atlas.exe" -Algorithm SHA256
   ```
   and compare it with the SHA-256 printed in the release notes.
3. Double-click it. The app is not code-signed, so Windows SmartScreen will warn
   you: choose **More info → Run anyway**.
4. Your browser opens at **http://localhost:8765**. Close the console window to
   stop it.

The app ships with a ready-made knowledge graph, so Topics, Map, Library,
People, Connections, Over time and Return visits work straight away. Searching
what was said (Ask and Perspectives) needs the conversations on your computer,
which comes with Option B.

<a id="option-b--from-source-full-features-windows--macos--linux"></a>

### Option B: From source (full features, Windows / macOS / Linux)

**1. Install the prerequisites:** [Python 3.12+](https://www.python.org/downloads/)
(on Windows, tick *"Add python.exe to PATH"* in the installer) and
[Git](https://git-scm.com/downloads).

**2. Get the code**

```bash
git clone https://github.com/Amircode2050/lex-fridman-atlas.git
cd lex-fridman-atlas
```

**3. Create an isolated environment** (keeps these packages out of the rest of your system)

```bash
# Windows (Command Prompt)
py -3.12 -m venv .venv
.venv\Scripts\activate

# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
```

**4. Install** (a few minutes; under 1 GB)

```bash
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

**5. Start it**

```bash
python lex_atlas.py
```

Open **http://localhost:8765**. Everything except search works immediately.
Press `Ctrl+C` in the terminal to stop.

**6. Unlock search: build your corpus** (once; roughly an hour, mostly
unattended, and resumable if interrupted)

```bash
python update.py
```

It fetches the conversations from the public source, builds the local search
index, the knowledge graph and the map. Restart `python lex_atlas.py` and Ask
and Perspectives are live.

**7. Stay current:** when new episodes come out, run `python update.py` again.
Only the new episodes are processed. Add `--notes` to also refresh the
Obsidian notes (see *Also included*).

> **Windows:** if `pip install` fails with a "No such file or directory" error
> inside `site-packages`, the folder path is longer than Windows' 260-character
> limit. Clone to a short path (e.g. `C:\src\`) or enable long paths.

> **Windows, first search:** the first time you search, the search model is
> downloaded. Windows may print red "WinError 1314" lines while it does; they
> are harmless, the download retries and completes on its own.

**None of the conversations are distributed with this repository.** They belong to their
creator. The scraper fetches them from the public source onto your own machine,
where they stay.

### Keeping the corpus somewhere else

By default everything (conversations, index, graph) lives next to the scripts.
Set `LEX_CORPUS` to put it anywhere, an Obsidian vault or an external drive
included, and every script in the repo follows it:

```bash
export LEX_CORPUS="/path/to/your/conversations"     # Windows: set LEX_CORPUS=...
```

### Discovering your own topics (optional)

The 40 topics and their names work out of the box, and stay correct as new
episodes are added. To let the topics emerge from your own corpus instead, run
`python build_graph.py --recluster`, then `python build_graph.py --inspect` to
see each topic's keywords and top episodes, and write your own names into
`topics.json`.

## Also included

- **`gen_graph_notes.py`** projects the graph into Obsidian notes (one per
  topic and guest, wikilinked) so it's traversable in your own vault.
- **`obsidian/LEX FRIDMAN PODCAST.base`** is an Obsidian Base giving you the
  whole library as a sortable database: number, guest, topic, main topics,
  series, date, source, link.
- **`enrich_frontmatter.py`** writes each episode's topics and tags back into
  its own YAML frontmatter, so your notes stay useful outside this tool.
- **`docs/`** is the browser-only [playground](https://amirrahdari.com/lex-fridman-atlas/)
  (rebuild it with `python build_site.py`). It browses everything and searches episode titles,
  guests and chapter headings; search by meaning needs the full version.

## Security

Built to be safe to run on your own machine:

- **Localhost only.** The server binds to `127.0.0.1`, and every request's
  `Host` and `Origin` are checked, so other web pages you have open cannot reach
  it (no cross-site requests, no DNS rebinding). The page loads nothing from
  the internet, and the server only ever serves files from its own `static/`
  folder.
- **Nothing leaves your machine** when you search. The only network traffic is
  the corpus builder fetching the public conversation pages.
- **Security-scanned.** Every release is scanned with
  [NVIDIA SkillSpector](https://github.com/NVIDIA/SkillSpector) (static
  analysis) before it ships, and every finding is read in the source. For
  v2.0.0: **no high or critical issues in the code.** The scanner's two high
  flags were keyword matches in the chapter-title data (an episode chapter
  called "Self-modifying AI agent"), and its medium flags were the build and
  update scripts running the project's own Python files with fixed arguments;
  all were reviewed and are false positives.
- **Guarded on every change.** CI runs the regression tests and fails the
  build if any conversation text or search-index file is ever committed, or if the
  playground carries anything but titles and headings. Dependencies and CI
  actions are pinned.

Found a problem? See [SECURITY.md](SECURITY.md) to report it privately.

## Requirements

Python 3.12+. Under 1 GB of disk for the dependencies, and about another 1 GB
for a full corpus and index. Everything is local and free, no PyTorch, no GPU.

## Limitations

- **Auto-captions are imperfect.** Conversations the show has not published as
  text fall back to machine captions: misspelled names, no punctuation, occasional
  mangled words. The timestamp link is always the ground truth.
- **Retrieval finds moments, not summaries.** Ask for a specific idea rather
  than "summarise episode 400".
- **Topics and names are statistical, not editorial.** Clusters reflect how the
  corpus distributes, and names are found automatically, so a few are missed or
  misfiled.

## Credits

Interface design uses the Lantern design system (a near-black ground with one
cyan light), including its original library
illustration. Typefaces Space Grotesk, Inter and JetBrains Mono (SIL Open Font
License).

## License & attribution

MIT, see [LICENSE](LICENSE).

Not affiliated with, endorsed by, or produced by Lex Fridman. An independent
tool for searching publicly available conversations. The podcast and its
conversations remain the property of their creator; this repository contains
none of their text.
