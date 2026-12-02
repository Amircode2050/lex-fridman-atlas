# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the project uses [Semantic Versioning](https://semver.org/).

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
