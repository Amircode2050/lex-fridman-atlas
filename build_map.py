#!/usr/bin/env python3
"""
build_map.py - the 2D episode map and the chapter list, for the Map tab and
the episode page.

    python build_map.py       (after ask_lex.py build and build_graph.py)

map.json       {"506": [x, y], ...}: each episode is the mean of its passage
               embeddings; t-SNE (cosine, PCA init, fixed seed) places them
               in 0..1, so similar conversations sit close together.
chapters.json  {"506": [{"title": "...", "ts": "00:12:04"}, ...]}: the
               chapter headings of official transcripts and the time each
               starts. Headings only, never transcript text.

Both are written into the corpus folder (see corpus.py).
"""
import json, os, re

import numpy as np

from corpus import CORPUS, path


def episode_nodes():
    g = json.load(open(path("graph.json"), encoding="utf-8"))
    return {(n["file"] if n["file"].endswith(".md") else n["file"] + ".md"): n
            for n in g["nodes"] if n["type"] == "episode"}


def build_map(eps):
    from sklearn.manifold import TSNE
    emb = np.load(path("index.npy"))
    meta = json.load(open(path("index_meta.json"), encoding="utf-8"))
    rows = {}
    for i, m in enumerate(meta):
        if m["file"] in eps:
            rows.setdefault(m["file"], []).append(i)
    files = sorted(rows)
    cent = np.stack([emb[rows[f]].mean(axis=0) for f in files])
    cent /= np.linalg.norm(cent, axis=1, keepdims=True)
    xy = TSNE(n_components=2, metric="cosine", init="pca", perplexity=25,
              random_state=0).fit_transform(cent)
    xy = (xy - xy.min(0)) / (xy.max(0) - xy.min(0))
    return {eps[f]["episode"]: [round(float(a), 4), round(float(b), 4)] for f, (a, b) in zip(files, xy)}


TS = re.compile(r"\((\d{1,2}:\d{2}:\d{2})\)")


def build_chapters(eps):
    out = {}
    for f, n in eps.items():
        p = os.path.join(CORPUS, f)
        if not os.path.exists(p):
            continue
        lines = open(p, encoding="utf-8").read().split("\n")
        for i, ln in enumerate(lines):
            if ln.startswith("## "):
                ts = next((m.group(1) for nx in lines[i + 1:i + 6] if (m := TS.search(nx))), "")
                if ts:
                    out.setdefault(n["episode"], []).append({"title": ln[3:].strip(), "ts": ts})
    return out


if __name__ == "__main__":
    eps = episode_nodes()
    m = build_map(eps)
    json.dump(m, open(path("map.json"), "w"))
    ch = build_chapters(eps)
    json.dump(ch, open(path("chapters.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print(f"Map: {len(m)} episodes -> map.json; chapters for {len(ch)} episodes -> chapters.json")
