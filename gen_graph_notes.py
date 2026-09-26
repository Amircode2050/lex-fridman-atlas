#!/usr/bin/env python3
"""
gen_graph_notes.py - project graph.json into Obsidian notes.

Writes one note per topic and per guest under _graph/, each linking to its
episodes with [[wikilinks]]. That turns the computed graph into something
Obsidian's own graph view, backlinks and search can traverse natively - no
plugin, no Dataview.

    python gen_graph_notes.py

Regenerating overwrites _graph/ and nothing else. Episode files are never
touched here (that is enrich_frontmatter.py's job).
"""
import json, os, re, shutil
from collections import defaultdict

from corpus import find, path

OUT = path("_graph")
GRAPH = find("graph.json")


def safe(name):
    """Obsidian-safe note title."""
    return re.sub(r'[\\/:*?"<>|#\[\]^]', "-", name).strip()[:80]


def main():
    g = json.load(open(GRAPH, encoding="utf-8"))
    eps = {n["id"]: n for n in g["nodes"] if n["type"] == "episode"}
    topics = g["topics"]

    covers, mentions, similar = defaultdict(list), defaultdict(list), defaultdict(list)
    for e in g["edges"]:
        if e["type"] == "covers":
            covers[e["target"]].append((e["weight"], e["source"]))
        elif e["type"] == "mentions":
            mentions[e["target"]].append((e["weight"], e["source"]))
        elif e["type"] == "similar_to":
            similar[e["source"]].append((e["weight"], e["target"]))
            similar[e["target"]].append((e["weight"], e["source"]))

    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)

    def link(ep_id):
        n = eps[ep_id]
        return "[[" + os.path.splitext(n["file"])[0] + "]]"

    # ---- topic notes
    for cid, t in sorted(topics.items(), key=lambda x: int(x[0])):
        rows = sorted(covers.get(f"topic:{cid}", []), key=lambda x: -x[0])
        lines = [
            "---",
            f'type: lex-topic',
            f'topic: "{t["label"]}"',
            f'episodes: {len(rows)}',
            f'passages: {t["chunks"]}',
            'tags: ["lex-graph", "lex-topic"]',
            "---",
            "",
            f'# {t["label"]}',
            "",
            f'*{len(rows)} episodes · {t["chunks"]:,} passages*',
            "",
            "**Signal terms:** " + ", ".join(t["keywords"][:10]),
            "",
            "## Episodes",
            "",
        ]
        for w, ep_id in rows:
            n = eps[ep_id]
            lines.append(f'- `{w*100:4.0f}%` **#{n.get("episode") or "—"}** '
                         f'{n.get("guest","")} — {link(ep_id)}')
        open(os.path.join(OUT, f"Topic - {safe(t['label'])}.md"), "w",
             encoding="utf-8").write("\n".join(lines) + "\n")

    # ---- guest notes
    by_guest = defaultdict(list)
    for n in eps.values():
        if n.get("guest"):
            by_guest[n["guest"]].append(n["id"])
    ep_topics = defaultdict(list)
    for tid, rows in covers.items():
        for w, ep_id in rows:
            ep_topics[ep_id].append((w, topics[tid.split(":")[1]]["label"]))

    for guest, ids in sorted(by_guest.items()):
        ids.sort(key=lambda i: eps[i].get("date", ""))
        tset = sorted({l for i in ids for _, l in ep_topics.get(i, [])})
        lines = [
            "---",
            "type: lex-guest",
            f'guest: "{guest}"',
            f"appearances: {len(ids)}",
            'tags: ["lex-graph", "lex-guest"]',
            "---",
            "",
            f"# {guest}",
            "",
            f"*{len(ids)} appearance{'s' if len(ids) > 1 else ''}*",
            "",
            "**Topics:** " + ", ".join(f"[[Topic - {safe(t)}]]" for t in tset),
            "",
            "## Episodes",
            "",
        ]
        for i in ids:
            n = eps[i]
            lines.append(f'- **#{n.get("episode") or "—"}** ({n.get("date","")}) '
                         f'{link(i)}')
        open(os.path.join(OUT, f"Guest - {safe(guest)}.md"), "w",
             encoding="utf-8").write("\n".join(lines) + "\n")

    # ---- index note
    lines = ["---", "type: lex-graph-index",
             'tags: ["lex-graph"]', "---", "",
             "# Lex Fridman Podcast — Knowledge Graph", "",
             f'*{g["stats"].get("episodes",0)} episodes · '
             f'{g["stats"].get("chunks",0):,} passages · '
             f'{len(topics)} topics · {g["stats"].get("nodes",0)} nodes · '
             f'{g["stats"].get("edges",0)} edges*', "",
             "Built locally from sentence-embeddings — no transcript was sent to a model.",
             "Query it with `python lex_atlas.py`, or the database view in "
             "`LEX FRIDMAN PODCAST.base` (an Obsidian Base; see `docs/`).", "",
             "## Topics", ""]
    for cid, t in sorted(topics.items(), key=lambda x: -x[1]["chunks"]):
        n_eps = len(covers.get(f"topic:{cid}", []))
        lines.append(f'- [[Topic - {safe(t["label"])}]] — {n_eps} episodes')
    lines += ["", "## Guests", ""]
    multi = sorted(((len(v), k) for k, v in by_guest.items()), reverse=True)
    lines.append(f"*{len(by_guest)} distinct guests. Repeat guests:*")
    lines += [f"- [[Guest - {safe(k)}]] — {c} appearances"
              for c, k in multi if c > 1]
    open(os.path.join(OUT, "Lex Graph Index.md"), "w",
         encoding="utf-8").write("\n".join(lines) + "\n")

    n_files = len(os.listdir(OUT))
    print(f"_graph/: {n_files} notes ({len(topics)} topics, "
          f"{len(by_guest)} guests, 1 index)")


if __name__ == "__main__":
    main()
