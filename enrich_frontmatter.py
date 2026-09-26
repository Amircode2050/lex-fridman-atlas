#!/usr/bin/env python3
"""
enrich_frontmatter.py - write derived topics/series/tags back into each episode.

Adds, per episode .md:
    topics:  the 2-3 strongest topic clusters, as human labels
    series:  "MIT AI Podcast" (the unnumbered 2018-2020 run) or "Lex Fridman Podcast"
    tags:    existing tags + one slug per topic
    episode: L01..L69 by air date for the legacy run, which Lex never numbered

Idempotent: re-running rewrites the same four keys and touches nothing else.
The transcript body is never modified.

    python enrich_frontmatter.py --dry-run     # report only, write nothing
    python enrich_frontmatter.py               # apply
"""
import argparse, glob, json, os, re, sys

from corpus import CORPUS, find, path

# Labels come from the graph, not from topics.json. build_graph.py decides
# whether a curated topics.json actually applies to this corpus and falls back
# to keyword labels when it does not; reading topics.json again here would
# quietly reinstate names the graph already rejected.
GRAPH_PATH = find("graph.json")
EP_TOPICS = path(".ep_topics.json")

MANAGED = ("topics", "series", "tags", "episode")

# The Base filters on these, so every episode must carry them. Asserted rather
# than merely copied forward: a few files wrote tags as a YAML block list, which
# a flat key:value reader cannot see, and silently dropping them would hide
# those episodes from the database view.
BASE_TAGS = ["podcast", "lex-fridman"]


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def split_frontmatter(raw):
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", raw, re.S)
    if not m:
        return None, raw
    return m.group(1), raw[m.end():]


def parse_lines(block):
    """Ordered [(key, value)]. Values are strings, or lists for YAML block lists -
    Obsidian rewrites `tags: [a, b]` into `tags:` + `  - a` lines when a property
    is edited, and dropping those lines would silently delete user tags."""
    out = []
    for line in block.replace("\r\n", "\n").split("\n"):
        if not line.strip():
            continue
        s = line.strip()
        if s.startswith("- ") and line[:1].isspace() and out:
            prev = out[-1]
            prev[1] = (prev[1] if isinstance(prev[1], list) else []) + \
                [s[2:].strip().strip('"').strip("'")]
            continue
        k, sep, v = line.partition(":")
        if not sep:
            continue
        out.append([k.strip(), v.strip()])
    return out


def parse_tags(v):
    if isinstance(v, list):
        return v
    v = v.strip()
    if v.startswith("[") and v.endswith("]"):
        v = v[1:-1]
    return [t.strip().strip('"').strip("'") for t in v.split(",") if t.strip()]


def fmt_list(items):
    """Quote every item: labels contain commas, which would break a flow list."""
    return "[" + ", ".join('"' + i.replace('"', "'") + '"' for i in items) + "]"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    if not (GRAPH_PATH and os.path.exists(EP_TOPICS)):
        sys.exit("Run build_graph.py first (need graph.json + .ep_topics.json).")
    graph = json.load(open(GRAPH_PATH, encoding="utf-8"))
    labels = {c: t["label"] for c, t in graph["topics"].items()}
    ep_topics = json.load(open(EP_TOPICS, encoding="utf-8"))
    topic_slugs = {slugify(v) for v in labels.values()}

    files = {}
    for p in sorted(glob.glob(os.path.join(CORPUS, "*.md"))):
        raw = open(p, encoding="utf-8").read()
        block, body = split_frontmatter(raw)
        if block is None:
            continue
        kv = parse_lines(block)
        d = {k: v for k, v in kv}
        if "youtube" not in d and "episode" not in d:
            continue                       # not an episode note
        files[os.path.basename(p)] = (p, kv, d, body)

    # L-numbers: the legacy run, ordered by air date
    legacy = [f for f, (_, _, d, _) in files.items()
              if not d.get("episode", "").strip()
              or re.fullmatch(r"L\d+", d.get("episode", "").strip())]
    legacy.sort(key=lambda f: files[f][2].get("date", "") or "9999")
    lnum = {f: f"L{i:02d}" for i, f in enumerate(legacy, 1)}

    changed = 0
    for f, (p, kv, d, body) in files.items():
        topics = [labels[str(c)] for c, _ in ep_topics.get(f, []) if str(c) in labels]
        series = "MIT AI Podcast" if f in lnum else "Lex Fridman Podcast"
        prior = [t for t in parse_tags(d.get("tags", "")) if t not in topic_slugs]
        base_tags = BASE_TAGS + [t for t in prior if t not in BASE_TAGS]
        tags = base_tags + [slugify(t) for t in topics]

        new = {"topics": fmt_list(topics), "series": f'"{series}"',
               "tags": fmt_list(tags)}
        if f in lnum:
            new["episode"] = lnum[f]

        out, seen = [], set()
        for k, v in kv:
            if k in new:
                out.append((k, new[k]))
                seen.add(k)
            else:
                out.append((k, v))
        for k in MANAGED:                  # insert any key the file lacked
            if k in new and k not in seen:
                out.append((k, new[k]))

        block_new = "\n".join(
            f"{k}: {fmt_list(v) if isinstance(v, list) else v}" for k, v in out)
        raw_new = f"---\n{block_new}\n---\n{body}"
        if raw_new != open(p, encoding="utf-8").read():
            changed += 1
            if a.dry_run:
                print("  would change:", f)
            else:
                with open(p, "w", encoding="utf-8", newline="") as fh:
                    fh.write(raw_new)

    print(f"episodes: {len(files)} | legacy L-numbered: {len(lnum)} | "
          f"{'would change' if a.dry_run else 'changed'}: {changed}")
    if lnum:
        print(f"L-range: {min(lnum.values())}..{max(lnum.values())}")
        assert len(set(lnum.values())) == len(lnum), "duplicate L-numbers"

    if not a.dry_run:                      # every episode must reach the Base
        missing = [f for f, (p, _, _, _) in files.items()
                   if not all(t in open(p, encoding="utf-8").read(3000)
                              for t in (f'"{t}"' for t in BASE_TAGS))]
        assert not missing, (f"{len(missing)} episodes lack the Base tags "
                             f"{BASE_TAGS}, e.g. {missing[:3]}")
        print(f"all {len(files)} episodes carry {BASE_TAGS} -> visible in the Base")


if __name__ == "__main__":
    main()
