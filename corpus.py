#!/usr/bin/env python3
"""
corpus.py - where the corpus lives, decided in exactly one place.

Every script in this repository reads and writes the same working set:

    *.md                episode transcripts
    index.npy           embedding matrix
    index_meta.json     one record per passage
    graph.json          the knowledge graph
    map.json            2D episode positions (build_map.py)
    chapters.json       chapter headings and start times (build_map.py)
    .scraped.json       scraper manifest
    .ner_cache.json     entity-extraction cache
    .ep_topics.json     episode -> topic shares
    _graph/             generated Obsidian notes

By default all of it sits next to the scripts. Set LEX_CORPUS to keep it
somewhere else - an Obsidian vault, an external drive, a folder of transcripts
you already had:

    export LEX_CORPUS="/path/to/your/transcripts"    # Windows: set LEX_CORPUS=...

Stdlib only, deliberately: scrape_lex.py, enrich_frontmatter.py and
gen_graph_notes.py all need this and none of them should have to import numpy
to find out where a folder is.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))

# $LEX_CORPUS wins; otherwise the folder holding the scripts.
CORPUS = os.path.abspath(os.environ.get("LEX_CORPUS") or HERE)


def path(name):
    """Absolute path to `name` inside the corpus."""
    return os.path.join(CORPUS, name)


def find(name):
    """First existing copy of `name`: corpus, then repo, then bundled data/.

    The three-step search is what lets a fresh clone open the shipped
    data/graph.json while a built corpus transparently takes precedence.
    """
    for d in (CORPUS, HERE, os.path.join(HERE, "data")):
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    return None
