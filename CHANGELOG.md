# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the project uses [Semantic Versioning](https://semver.org/).

## [2.0.3] - 2026-12-23

### Security
- Titles and guest names on the Map are shown as plain text, so markup in the
  graph data can no longer run when you point at a dot.
- Links built from the graph data open only `http` and `https` addresses.
- fastembed 0.10.0 and Pillow 13 replace versions with known vulnerabilities.
  Search results are the same and existing indexes keep working.
- The hosted playground has a Content Security Policy, and says that visits to
  it are counted. The app on your machine still counts nothing.

### Fixed
- `SECURITY.md` lists 2.x as supported and describes the one-time download of
  the embedding model.

## [2.0.2] - 2026-12-08

### Fixed
- Starting a second copy on Windows no longer shares port 8765 with the one
  already running. It now says the Atlas may already be open and points to the
  address, instead of splitting requests between the two.
- The social preview image shows the v2 design and the current numbers, to
  match the README banner.

### Removed
- `assets/make_banner.py`, which still drew the v1 design and would have
  overwritten the v2 banner.

## [2.0.1] - 2026-12-03

### Changed
- Wording: the app, the playground and the docs speak of conversations rather
  than transcripts. The quote panel on Ask is now **What the conversations say**,
  and the Library reads **Every conversation, in one place**.

## [2.0.0] - 2026-12-02

A redesign around six sections, and new ways to read across the whole show.

### Added
- **Ask**, rebuilt: a question as the headline, suggested questions,
  "What the transcripts say" (the three closest sentences, quoted exactly) and
  results grouped by episode with Watch-at buttons and a match bar.
- **Episode page**: topic mix, the people, companies and places it mentions,
  similar episodes, and chapters that open the video at each point.
- **Map**: every episode placed by what it discusses (`build_map.py`), with a
  Guests mode and search results lit up.
- **Library**: a one-square-per-week publishing strip and filters by format
  and topic.
- **People**: the names the show keeps returning to, and who comes up together.
- **Insights**: Perspectives (one answer per guest, side by side), Connections
  (the shortest chain of conversations between two names), Over time (every
  topic, year by year) and Return visits.
- **Search everything** with `Ctrl K`, and a light/dark switch.
- **`update.py`**: one command to build the corpus or add new episodes.
- **Playground**: `build_site.py` builds a browser-only version into `docs/`
  for GitHub Pages. It ships titles, chapter headings and the graph, never
  transcript text.
- **GUIDE.md**: an illustrated, step-by-step guide.

### Changed
- New interface design built on the Lantern design system: the same
  near-black ground and cyan light, new type and an original illustration.
- The page now lives in `static/` instead of inside `lex_atlas.py`.
- Updates run from the command line (`update.py`) instead of a button.
- The Obsidian Base moved to `obsidian/`.

### Security
- The server only serves files from inside `static/`, and the page loads
  nothing from the internet (both covered by new tests).

## [1.0.1] - 2026-12-02

### Changed
- The pre-built graph now covers 495 episodes (through #506).

### Fixed
- The scraper follows the transcript link from the podcast index instead of
  guessing it, so episodes whose transcript page has a different name are no
  longer skipped.
- Panel and debate episodes list their speakers as guests instead of the
  episode's topic (for example #459, #503 and #504).
- Rebuilding the search index drops passages of episode files that were
  renamed or deleted, so no passage is returned twice.

## [1.0.0] - 2026-09-27

First public release.

### Added
- **Local web interface** at `http://localhost:8765` with four tabs: Ask
  (semantic search with cited, timestamped passages), Graph (40 topics),
  Browse (filterable library) and Library (fold in new episodes).
- **Knowledge graph** built entirely from local embeddings and episode metadata:
  episodes, guests, topics and ~1,000 recurring people and organisations.
- **Fixed topic centres** (`topic_centers.npy`). Topic names stay correct as the
  corpus grows and when you build your own corpus; `--recluster` fits new ones.
- **Corpus builder** (`scrape_lex.py`): official transcripts first, YouTube
  captions as a fallback, resumable, incremental.
- **Obsidian integration**: topic/guest notes, frontmatter enrichment, and a Base.
- **Windows executable** (attached to the release, not the repository).
- Ships a pre-built graph of 491 episodes so Graph and Browse work immediately.

### Security
- Server binds to `127.0.0.1` only and validates `Host`/`Origin` on every
  request (blocks cross-site and DNS-rebinding attacks).
- POST bodies capped at 1 MB; outbound links restricted to `http(s)`.
- Offensive terms are never shown as topic keywords (they remain searchable).
