<div align="center">

![Lex Fridman Podcast Atlas](assets/banner.png)

[![CI](https://github.com/Amircode2050/lex-fridman-podcast-atlas/actions/workflows/ci.yml/badge.svg)](https://github.com/Amircode2050/lex-fridman-podcast-atlas/actions/workflows/ci.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)
![Runs locally](https://img.shields.io/badge/runs-100%25%20locally-blueviolet)

</div>

**A private, offline search engine and knowledge graph for ~500 episodes of the Lex Fridman Podcast.**


Roughly 13 million words of conversation, turned into something you can
actually question. Ask what guests said about a topic and get the exact
passages back, speaker, episode, and a link that jumps to the second it was
said. Explore the topics the corpus organises itself into. Find the episode you
half-remember.


![The Ask tab: a plain-language question returns cited passages with timestamp links](assets/screenshot-ask.png)


Runs entirely on your machine. No API key, no account, no cloud, no telemetry.

```bash
python lex_atlas.py     →  http://localhost:8765
```

---

## The interface

A single local page with four tabs.

![The Graph tab: 40 topics the corpus organises itself into](assets/screenshot-graph.png)


### Ask

Type a question the way you'd say it out loud. You get back the passages that
actually answer it, each with the guest, the episode number, a relevance score,
and a timestamp link that opens the video at that moment.

> *"Where do AI researchers disagree about AGI timelines?"* → Sundar Pichai,
> Max Tegmark, Yann LeCun, Jensen Huang and Roman Yampolskiy, each at the
> minute they made the argument.

Search is **semantic**, not keyword. Ask *"is the mind a computer"* and you'll
surface a conversation about computability and consciousness that never uses
your phrasing. This is the difference between searching a corpus and grepping
it.

### Graph

The corpus clusters itself into topics, *Deep Learning & LLM Architecture*,
*Astrobiology & Exoplanets*, *Grappling & Martial Arts*, *Free Speech & Race in
America*, and dozens more. Nobody assigned these; they emerge from what the
conversations are actually about.

Select any topic to see which episodes spend the most time there, ranked by
share. It's the fastest way to find the five episodes worth watching on a
subject you're new to.

### Browse

The whole library as a filterable table: episode number, guest, title, main
topics, date. Filter by topic or search by name. Useful when you know roughly
what you're looking for.

### Library

Drop new `.md` transcripts into your corpus folder and press one button. New
episodes are embedded and folded into the graph; everything already there is
skipped. The corpus is designed to grow. Note that you need to scrape the 
episodes transcripts, following instructions on building your corpus below.

## What makes it useful

**It answers across episodes, not within one.** A single guest is one data
point. The value of 500 conversations is triangulation, seeing that four
researchers define consciousness four incompatible ways, and reading all four
in one place.

**It never invents a quote.** Results are retrieved passages, not generated
prose. Every line came out of someone's mouth, and the timestamp lets you
confirm it.

**It's genuinely private.** The embedding model is a small file on disk. Your
questions never leave the machine, and there's nothing to sign up for.

**It's fast after the first second.** Searching 50,000+ passages is a single
matrix multiply, results are effectively instant once the model is warm.

## Quick start

Two ways in. **Option A** is a double-click Windows app for exploring the
topics and the library. **Option B** installs from source and unlocks
everything, including Ask.

| | Graph & Browse | Ask (search passages) | Needs Python |
|---|---|---|---|
| **A · Windows app** | ✅ immediately | — | No |
| **B · From source** | ✅ immediately | ✅ after building your corpus | Yes |

### Option A — Windows app

1. Open the [**Releases**](https://github.com/Amircode2050/lex-fridman-podcast-atlas/releases)
   page and download **`Lex Fridman Podcast Atlas.exe`**.
2. *(Optional)* confirm the download is genuine — in PowerShell:
   ```powershell
   Get-FileHash ".\Lex Fridman Podcast Atlas.exe" -Algorithm SHA256
   ```
   and compare it with the SHA-256 printed in the release notes.
3. Double-click it. The app is not code-signed, so Windows SmartScreen will warn
   you: choose **More info → Run anyway**.
4. Your browser opens at **http://localhost:8765**. Close the console window to
   stop it.

The app ships with the knowledge graph of 491 episodes, so **Graph** and
**Browse** work straight away. **Ask** needs a local search index, and adding
episodes needs the corpus tools — both come with Option B.

### Option B — From source (full features, Windows / macOS / Linux)

**1. Install the prerequisites** — [Python 3.12+](https://www.python.org/downloads/)
(on Windows, tick *"Add python.exe to PATH"* in the installer) and
[Git](https://git-scm.com/downloads).

**2. Get the code**

```bash
git clone https://github.com/Amircode2050/lex-fridman-podcast-atlas.git
cd lex-fridman-podcast-atlas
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

Open **http://localhost:8765**. Graph and Browse work immediately. Press
`Ctrl+C` in the terminal to stop.

**6. Unlock Ask — build your corpus** (once; roughly an hour, mostly unattended,
and resumable if interrupted)

```bash
python scrape_lex.py      # fetch the transcripts from the public source
python ask_lex.py build   # build the local search index
python build_graph.py     # rebuild the graph over your corpus
```

Restart `python lex_atlas.py` and the Ask tab is live.

**7. Stay current** — when new episodes come out, run the same three commands
again (only the new episodes are processed), or press **Update** on the Library
tab.

> **Windows:** if `pip install` fails with a "No such file or directory" error
> inside `site-packages`, the folder path is longer than Windows' 260-character
> limit. Clone to a short path (e.g. `C:\src\`) or enable long paths.

**No transcripts are distributed with this repository.** They belong to their
creator. The scraper fetches them from the public source onto your own machine,
where they stay.

### Keeping the corpus somewhere else

By default everything — transcripts, index, graph — lives next to the scripts.
Set `LEX_CORPUS` to put it anywhere, an Obsidian vault or an external drive
included, and every script in the repo follows it:

```bash
export LEX_CORPUS="/path/to/your/transcripts"     # Windows: set LEX_CORPUS=...
```

### Topic names when you build your own graph

The 40 topics are defined by fixed cluster centres shipped in
`topic_centers.npy`, and `topics.json` holds a curated name for each. Every
passage is assigned to its nearest centre, so topic 25 is always *Deep Learning
& LLM Architecture* — in your corpus as in this one, and as new episodes are
added. The names just work.

To discover your own topics instead:

```bash
python build_graph.py --recluster    # fit new centres from your corpus
python build_graph.py --inspect      # each cluster, its keywords and top episodes
```

`topics.json` records a fingerprint of the centres its names were written for.
After `--recluster` the fingerprint no longer matches, so the shipped names are
set aside (never silently misapplied) and each topic is labelled by its own
keywords until you write new names.

## How it works

**Passages, not documents.** Each episode is cut into short overlapping
passages that keep their speaker and timestamp. A three-hour conversation
becomes ~100 individually addressable moments.

**Meaning as coordinates.** A small language model converts each passage into a
vector, a point in a 384-dimensional space where position encodes meaning.
Passages about black holes land near each other; passages about jiu-jitsu land
somewhere else entirely. Your question becomes a point in that same space, and
search is simply "what's nearest".

**Topics as neighbourhoods.** Clustering that space reveals regions the corpus
naturally forms, that's where the 40 topics come from. Each is labelled by the
terms that distinguish it from every other region.

**A graph over the whole thing.** Episodes, guests, topics and the people and
organisations mentioned throughout become nodes; edges connect an episode to
the topics it covers, to guests who appear in it, and to episodes it resembles.
The result is a map you can traverse rather than a list you scroll.

**Two engines, one app.** The **Ask** tab searches the 52,409 passages directly
by meaning. The **knowledge graph** powers the **Graph** and **Browse** tabs —
topics, their member episodes, guests and entities — and gives every episode its
topic labels.

**Everything is incremental.** Add an episode and only that episode is
processed, its passages embedded, its position in the graph computed. The
corpus grows without ever being rebuilt from scratch.

## Also included

- **`gen_graph_notes.py`**, projects the graph into Obsidian notes (one per
  topic and guest, wikilinked) so it's traversable in your own vault.
- **`docs/LEX FRIDMAN PODCAST.base`**, an Obsidian Base giving you the whole
  library as a sortable database: number, guest, topic, main topics, series,
  date, source, link.
- **`enrich_frontmatter.py`**, writes each episode's topics and tags back into
  its own YAML frontmatter, so your notes stay useful outside this tool.

## Security

Built to be safe to run on your own machine:

- **Localhost only.** The server binds to `127.0.0.1`, and every request's
  `Host` and `Origin` are checked — other web pages you have open cannot reach
  it (no cross-site requests, no DNS rebinding).
- **Nothing leaves your machine** when you search. The only network traffic is
  the corpus builder fetching public transcript pages.
- **Security-scanned.** v1.0.0 was scanned with
  [NVIDIA SkillSpector](https://github.com/NVIDIA/SkillSpector) (static
  analysis): **no high or critical findings.** The one medium finding — the
  Windows build script runs PyInstaller with a fixed argument list — was
  reviewed and accepted.
- **Guarded on every change.** CI runs the regression tests and fails the
  build if any transcript or search-index file is ever committed. Dependencies
  and CI actions are pinned.

Found a problem? See [SECURITY.md](SECURITY.md) to report it privately.

## Requirements

Python 3.12+. Under 1 GB of disk for the dependencies, and about another 1 GB
for a full corpus and index. Everything is local and free —
no PyTorch, no GPU.

## Limitations

- **Auto-captions are imperfect.** Episodes without official transcripts fall
  back to machine captions: misspelled names, no punctuation, occasional
  mangled words. The timestamp link is always the ground truth. 
- **Retrieval finds moments, not summaries.** Ask for a specific idea rather
  than "summarise episode 400".
- **Topics are statistical, not editorial.** Clusters reflect how the corpus
  distributes.

## License & attribution

MIT — see [LICENSE](LICENSE).

Not affiliated with, endorsed by, or produced by Lex Fridman. An independent
tool for searching publicly available transcripts. The podcast and its
transcripts remain the property of their creator; this repository contains no
transcript content.
