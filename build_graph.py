#!/usr/bin/env python3
"""
build_graph.py - local, zero-token knowledge graph over the Lex transcripts.

Everything here is derived from data already on disk: the embeddings in
index.npy (built once by ask_lex.py, offline and free) plus each episode's YAML
frontmatter. Nothing is sent anywhere and no model reads the transcripts.

Cluster labels are the one judgement call. topics.json holds a curated name per
cluster index; any cluster without one falls back to a label built from its own
top keywords, so the pipeline is complete without it. See --inspect and the
note above TOPICS_PATH before reusing a topics.json across corpora.

Usage:
    python build_graph.py                 # full build -> graph.json
    python build_graph.py --topics 50     # different cluster count
    python build_graph.py --no-ner        # skip entity extraction (faster)
    python build_graph.py --update        # re-embed only new .md, refresh graph
    python build_graph.py --inspect       # print clusters for the sanity gate
    python build_graph.py --recluster     # fit new topics (then rename them in topics.json)

Design note: KMeans + numpy cosine. No Leiden/UMAP/HDBSCAN installs unless the
clusters visibly fail the sanity check in --inspect.
"""
import argparse, glob, json, os, re, sys
from collections import defaultdict, Counter

import numpy as np

from ask_lex import parse_frontmatter  # reuse the frontmatter reader, don't rewrite it
from corpus import CORPUS, find, path

EMB_PATH = path("index.npy")
META_PATH = path("index_meta.json")
GRAPH_PATH = path("graph.json")
NER_CACHE = path(".ner_cache.json")
EP_TOPICS_PATH = path(".ep_topics.json")

# Curated cluster names, looked up by cluster index. A corpus-local topics.json
# wins over the one shipped with the repository.
#
# Those indices are only meaningful for the corpus the labels were written
# against: cluster 9 is "AI Safety & Existential Risk" in a 487-episode corpus
# and something else entirely in yours. load_topic_names() therefore refuses a
# topics.json whose recorded corpus does not match, rather than relabelling
# your clusters with confident, wrong names. Delete the file or run --inspect
# and write your own.
TOPICS_PATH = find("topics.json")

# The cluster centres topics.json was written against. While chunks are
# assigned to these fixed centres, cluster i is the same topic in every corpus
# built with the same embedding model, so the names stay valid as episodes are
# added - and for anyone who builds their own corpus from this repository.
# topics.json records the centres' fingerprint; --recluster fits new centres,
# the fingerprint stops matching, and the names are safely dropped.
CENTERS = "topic_centers.npy"


def centers_id(C):
    import hashlib
    return hashlib.sha256(np.ascontiguousarray(C, dtype=np.float32).tobytes()).hexdigest()[:12]


N_TOPICS = 40
SIM_TOPK = 6          # episode->episode edges kept per episode
SIM_MIN = 0.55        # ...and only above this cosine
TOPICS_PER_EP = 3     # topics written onto each episode
ENTITY_MIN_EPISODES = 3

# Conversational filler. Transcripts are speech, so without this the "topics"
# collapse into "yeah/know/think/really" for every cluster.
FILLER = """
like yeah know think really kind sort mean actually gonna lot thing things way
going get got just right okay yes well one two first time people world life
question talk conversation podcast lex fridman support sponsor episode said say
says saying said good great big small new old make makes made take takes come
comes goes went look looks looking want wants need needs try tried trying use
used using thats theres youre its im dont doesnt didnt cant wont isnt arent
maybe probably basically obviously certainly definitely absolutely exactly
interesting amazing incredible beautiful love loved crazy funny guess suppose
let lets sure course anyway thank thanks welcome hello everybody guys man oh ah
uh um hmm wow okay ok yep nope stuff bit little much many lots able far away
back down up out off over again still even though because however therefore
""".split()


# ---------------------------------------------------------------- corpus load

def episode_meta():
    """Fresh frontmatter per episode file, keyed by basename.

    Deliberately re-read from the .md rather than trusting index_meta.json:
    the index was built before the frontmatter enrichment step, so its copies
    of episode/guest go stale the moment we write L-numbers and topics.
    """
    out = {}
    for p in sorted(glob.glob(os.path.join(CORPUS, "*.md"))):
        with open(p, encoding="utf-8") as f:
            fm, _ = parse_frontmatter(f.read(4000))
        if "episode" not in fm and "youtube" not in fm:
            continue                      # README and other non-episode notes
        base = os.path.basename(p)
        out[base] = dict(
            file=base,
            episode=fm.get("episode", "").strip(),
            guest=fm.get("guest", "").strip(),
            title=fm.get("title", "").strip(),
            date=fm.get("date", "").strip(),
            youtube=fm.get("youtube", "").strip(),
            source=fm.get("source", "").strip(),
        )
    return out


def load_index():
    if not (os.path.exists(EMB_PATH) and os.path.exists(META_PATH)):
        sys.exit("No index. Run: python ask_lex.py build")
    vecs = np.load(EMB_PATH)
    meta = json.load(open(META_PATH, encoding="utf-8"))
    if len(meta) != vecs.shape[0]:
        sys.exit(f"Index corrupt: {vecs.shape[0]} vectors vs {len(meta)} metas.")
    return vecs, meta


# ------------------------------------------------------------------ clustering

def cluster_chunks(vecs, k, seed=0):
    from sklearn.cluster import MiniBatchKMeans
    # MiniBatch: 51k x 384 exact KMeans is needlessly slow for what is a
    # labelling aid, not a precision instrument.
    km = MiniBatchKMeans(n_clusters=k, random_state=seed, n_init=10,
                         batch_size=4096, max_iter=300)
    labels = km.fit_predict(vecs)
    return labels, km.cluster_centers_


# Never shown as topic keywords. These words occur legitimately in the transcripts
# (one episode is a history of a slur) and stay fully searchable, but a keyword
# is displayed out of context on the topic card, so it is filtered there.
NEVER_DISPLAY = {"nigger", "niggers", "nigga", "niggas", "negro", "negroes"}


def cluster_keywords(meta, labels, k, topn=12, extra_stop=()):
    """c-TF-IDF: treat each cluster as one document, rank its distinctive terms.

    Two transcript-specific guards, both learned from inspecting real output:
    the token pattern rejects digits (otherwise speaker labels fuse with
    timestamps into junk terms like "beato 00"), and guest surnames are
    stopworded so topics describe subjects rather than whoever was talking.
    """
    from sklearn.feature_extraction.text import TfidfVectorizer
    docs = [[] for _ in range(k)]
    for m, lab in zip(meta, labels):
        docs[lab].append(m.get("text", ""))
    joined = [" ".join(d) for d in docs]
    vec = TfidfVectorizer(stop_words="english", max_features=60000,
                          ngram_range=(1, 2), min_df=2, sublinear_tf=True,
                          token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z\-]{2,}\b")
    X = vec.fit_transform(joined)
    terms = np.array(vec.get_feature_names_out())
    filler = set(FILLER) | set(extra_stop) | NEVER_DISPLAY
    out = []
    for i in range(k):
        row = X[i].toarray().ravel()
        order = np.argsort(-row)
        kws, seen = [], set()
        for j in order:
            t = terms[j]
            if row[j] <= 0:
                break
            words = t.split()
            if any(w in filler for w in words):
                continue
            if t in seen or len(t) < 3:
                continue
            # skip a bigram whose words are already covered by chosen unigrams
            if len(words) == 2 and all(w in seen for w in words):
                continue
            kws.append(t)
            seen.update(words)
            seen.add(t)
            if len(kws) >= topn:
                break
        out.append(kws)
    return out


# ------------------------------------------------------------------------ NER

def extract_entities(ep_texts, use_cache=True):
    """spaCy NER per episode.

    Resumable: the cache is flushed every few episodes and reloaded on start,
    so an interrupted run picks up where it stopped instead of redoing ~15
    minutes of CPU. This is the slowest step in the pipeline and its output
    never changes for an unchanged .md.
    """
    out = {}
    if use_cache and os.path.exists(NER_CACHE):
        try:
            out = json.load(open(NER_CACHE, encoding="utf-8"))
        except Exception:
            out = {}
    todo = [f for f in ep_texts if f not in out]
    if not todo:
        print(f"NER: cache hit ({len(ep_texts)} episodes)")
        return {k: out[k] for k in ep_texts}

    import spacy
    nlp = spacy.load("en_core_web_sm",
                     disable=["tagger", "parser", "lemmatizer", "attribute_ruler"])
    nlp.max_length = 4_000_000
    keep = {"PERSON", "ORG", "WORK_OF_ART", "GPE", "PRODUCT", "EVENT"}
    done = len(out)
    print(f"NER: {done} cached, {len(todo)} to process...")

    def flush():
        json.dump(out, open(NER_CACHE, "w", encoding="utf-8"), ensure_ascii=False)

    texts = [ep_texts[f] for f in todo]
    for i, (f, doc) in enumerate(zip(todo, nlp.pipe(texts, batch_size=2)), 1):
        c = Counter()
        for e in doc.ents:
            if e.label_ not in keep:
                continue
            name = normalize_entity(e.text)
            if name:
                c[(name, e.label_)] += 1
        out[f] = [[n, l, cnt] for (n, l), cnt in c.items() if cnt >= 2]
        if i % 10 == 0:
            flush()
            print(f"  {done + i}/{len(ep_texts)}", flush=True)
    flush()
    return {k: out[k] for k in ep_texts}


def normalize_entity(s):
    s = re.sub(r"\s+", " ", s).strip().strip(".,;:!?\"'()[]")
    s = re.sub(r"'s$|'s$", "", s)
    if len(s) < 3 or len(s) > 40:
        return None
    if not re.search(r"[A-Za-z]", s):
        return None
    if s.islower():                       # transcription noise, not a name
        return None
    if s.lower() in {"lex", "lex fridman", "fridman"}:
        return None
    return s


# ---------------------------------------------------------------- graph build

def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def load_topic_names(k, n_eps, n_chunks, force=False, cid=None):
    """Curated cluster labels, but only when they describe *this* corpus.

    Cluster indices are an artefact of one KMeans run over one set of
    embeddings. Reused against a different corpus they do not degrade
    gracefully - every topic gets a plausible, authoritative, wrong name, and
    nothing in the output looks broken. So the file records the corpus it was
    written for and is skipped, with a warning, when that does not match.
    """
    if not TOPICS_PATH:
        return {}
    raw = json.load(open(TOPICS_PATH, encoding="utf-8"))
    stamp = raw.pop("_corpus", None)
    written_for = raw.pop("_centers", None)
    names = {int(kk): vv for kk, vv in raw.items() if kk.lstrip("-").isdigit()}
    if force or (written_for and written_for == cid):
        return names  # same centres => same clusters, whatever the corpus size
    want = dict(episodes=n_eps, chunks=n_chunks, topics=k)
    if stamp == want:
        return names
    print(f"\n  Ignoring {os.path.basename(TOPICS_PATH)}: its names were written for "
          f"cluster centres {written_for or '(unrecorded)'}, but these clusters "
          f"come from {cid}\n"
          "  (typically after --recluster). Cluster numbers do not carry across\n"
          "  different centres, so those names would be wrong. Falling back to\n"
          "  keyword labels. Run --inspect to see the clusters and write your\n"
          "  own, or pass --force-topics to apply the file anyway.\n", file=sys.stderr)
    return {}


def build(k=N_TOPICS, do_ner=True, force_topics=False, recluster=False):
    eps = episode_meta()
    vecs, meta = load_index()
    print(f"Corpus: {len(eps)} episodes, {len(meta)} chunks.")

    # chunk -> episode, dropping chunks whose file no longer exists
    idx_by_file = defaultdict(list)
    for i, m in enumerate(meta):
        if m["file"] in eps:
            idx_by_file[m["file"]].append(i)
    missing = len(meta) - sum(len(v) for v in idx_by_file.values())
    if missing:
        print(f"  ({missing} chunks skipped - source .md no longer present)")

    # episode centroids
    files = sorted(idx_by_file)
    cent = np.zeros((len(files), vecs.shape[1]), dtype=np.float32)
    for r, f in enumerate(files):
        v = vecs[idx_by_file[f]].mean(axis=0)
        n = np.linalg.norm(v)
        cent[r] = v / n if n else v

    # topics
    fixed = find(CENTERS)
    if fixed and not recluster:
        C = np.load(fixed)
        assert C.shape == (k, vecs.shape[1]), \
            f"{fixed} is {C.shape}; pass --recluster to fit {k} new topics"
        print(f"Assigning {vecs.shape[0]} chunks to {k} fixed topics...")
        labels = np.argmin((C * C).sum(1) - 2 * vecs @ C.T, axis=1)  # nearest centre
    else:
        print(f"Clustering {vecs.shape[0]} chunks into {k} topics...")
        labels, C = cluster_chunks(vecs, k)
        np.save(path(CENTERS), C.astype(np.float32))
    # Speaker labels are structural noise in a transcript, not subject matter.
    guest_tokens = {w.lower() for e in eps.values() for w in
                    re.findall(r"[A-Za-z][A-Za-z\-]{2,}", e["guest"])}
    kws = cluster_keywords(meta, labels, k, extra_stop=guest_tokens)

    # how much of each episode sits in each topic
    share = defaultdict(Counter)
    for f in files:
        for i in idx_by_file[f]:
            share[f][int(labels[i])] += 1

    names = load_topic_names(k, len(files), int(vecs.shape[0]), force_topics, centers_id(C))

    def topic_label(c):
        return names.get(c) or f"Topic {c:02d}: {', '.join(kws[c][:3])}"

    nodes, edges = [], []
    for c in range(k):
        nodes.append(dict(id=f"topic:{c}", type="topic", label=topic_label(c),
                          keywords=kws[c], cluster=c,
                          size=int((labels == c).sum())))

    guests = defaultdict(list)
    for f in files:
        e = eps[f]
        nodes.append(dict(id=f"ep:{f}", type="episode", label=e["title"] or f,
                          **{kk: e[kk] for kk in
                             ("episode", "guest", "title", "date", "youtube", "source")},
                          file=f))
        if e["guest"]:
            guests[e["guest"]].append(f)
        tot = sum(share[f].values()) or 1
        for c, n in share[f].most_common(TOPICS_PER_EP):
            edges.append(dict(source=f"ep:{f}", target=f"topic:{c}",
                              type="covers", weight=round(n / tot, 4)))

    # Key by slug, not by the raw string: "Yann LeCun" and "Yann Lecun" are one
    # guest and must not become two nodes sharing a single id.
    by_slug = defaultdict(list)
    for g, fs in guests.items():
        by_slug[slugify(g)].append((g, fs))
    for slug, variants in by_slug.items():
        label = Counter({g: len(fs) for g, fs in variants}).most_common(1)[0][0]
        fs = sorted({f for _, files in variants for f in files})
        nodes.append(dict(id=f"guest:{slug}", type="guest", label=label,
                          episodes=len(fs)))
        for f in fs:
            edges.append(dict(source=f"guest:{slug}", target=f"ep:{f}",
                              type="appears_in", weight=1.0))

    # episode <-> episode similarity (top-k, thresholded, deduped)
    sims = cent @ cent.T
    np.fill_diagonal(sims, -1.0)
    seen = set()
    for r, f in enumerate(files):
        for c2 in np.argsort(-sims[r])[:SIM_TOPK]:
            s = float(sims[r][c2])
            if s < SIM_MIN:
                break
            a, b = sorted((f, files[c2]))
            if (a, b) in seen:
                continue
            seen.add((a, b))
            edges.append(dict(source=f"ep:{a}", target=f"ep:{b}",
                              type="similar_to", weight=round(s, 4)))

    # entities
    if do_ner:
        ep_texts = {}
        for f in files:
            ep_texts[f] = " ".join(meta[i].get("text", "") for i in idx_by_file[f])
        ner = extract_entities(ep_texts)
        # Key by slug: spaCy tags the same string under several labels
        # ("Python" as ORG and PRODUCT) and casing varies between episodes.
        # Both collapse to one entity, or the graph grows colliding ids.
        by_ent = defaultdict(list)
        for f, ents in ner.items():
            for name, lab, cnt in ents:
                by_ent[slugify(name)].append((f, cnt, name, lab))
        kept = 0
        for slug, occ in by_ent.items():
            per_ep = defaultdict(int)
            for f, cnt, _, _ in occ:
                per_ep[f] += cnt
            if len(per_ep) < ENTITY_MIN_EPISODES:
                continue
            label = Counter(n for _, _, n, _ in occ).most_common(1)[0][0]
            kind = Counter(l for _, _, _, l in occ).most_common(1)[0][0]
            eid = f"entity:{slug}"
            nodes.append(dict(id=eid, type="entity", label=label, kind=kind,
                              episodes=len(per_ep)))
            kept += 1
            for f, cnt in per_ep.items():
                edges.append(dict(source=f"ep:{f}", target=eid,
                                  type="mentions", weight=int(cnt)))
        print(f"Entities: {kept} kept (>= {ENTITY_MIN_EPISODES} episodes)")

    # integrity: ids unique, and no edge may point at a node that does not exist
    ids = {n["id"] for n in nodes}
    dupes = [i for i, c in Counter(n["id"] for n in nodes).items() if c > 1]
    assert not dupes, f"{len(dupes)} duplicate node ids, e.g. {dupes[:5]}"
    bad = [e for e in edges if e["source"] not in ids or e["target"] not in ids]
    assert not bad, f"{len(bad)} edges reference missing nodes, e.g. {bad[:3]}"
    orphans = [f for f in files
               if not any(e["source"] == f"ep:{f}" and e["type"] == "covers"
                          for e in edges)]
    assert not orphans, f"{len(orphans)} episodes have no topic, e.g. {orphans[:3]}"

    graph = dict(nodes=nodes, edges=edges,
                 topics={str(c): dict(label=topic_label(c), keywords=kws[c],
                                      chunks=int((labels == c).sum()))
                         for c in range(k)},
                 stats=dict(episodes=len(files), chunks=int(vecs.shape[0]),
                            topics=k, nodes=len(nodes), edges=len(edges)))
    json.dump(graph, open(GRAPH_PATH, "w", encoding="utf-8"), ensure_ascii=False)
    # episode->topic shares, needed by the frontmatter enrichment step
    json.dump({f: share[f].most_common(TOPICS_PER_EP) for f in files},
              open(EP_TOPICS_PATH, "w", encoding="utf-8"))
    print(f"\nGraph: {len(nodes)} nodes, {len(edges)} edges -> {GRAPH_PATH}")
    by_type = Counter(n["type"] for n in nodes)
    print("  nodes:", dict(by_type))
    print("  edges:", dict(Counter(e["type"] for e in edges)))
    return graph


def inspect(n_show=8):
    """Sanity gate: are the clusters real topics, or noise?"""
    g = json.load(open(GRAPH_PATH, encoding="utf-8"))
    ep = {n["id"]: n for n in g["nodes"] if n["type"] == "episode"}
    top_eps = defaultdict(list)
    for e in g["edges"]:
        if e["type"] == "covers":
            top_eps[e["target"]].append((e["weight"], ep[e["source"]]))
    for c, t in sorted(g["topics"].items(), key=lambda x: -x[1]["chunks"]):
        rows = sorted(top_eps.get(f"topic:{c}", []), key=lambda x: -x[0])[:5]
        print(f"\n[{c}] {t['label']}   ({t['chunks']} chunks)")
        print("     kw:", ", ".join(t["keywords"][:8]))
        for w, e in rows:
            print(f"     - {w:.2f}  #{e['episode'] or '--':>4}  {e['guest'][:28]:28s} {e['title'][:44]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--topics", type=int, default=N_TOPICS)
    ap.add_argument("--no-ner", action="store_true")
    ap.add_argument("--update", action="store_true",
                    help="embed any new .md first, then rebuild")
    ap.add_argument("--inspect", action="store_true")
    ap.add_argument("--force-topics", action="store_true",
                    help="apply topics.json even if it labels another corpus")
    ap.add_argument("--recluster", action="store_true",
                    help="fit new topics from scratch (topics.json names then no longer apply)")
    a = ap.parse_args()
    if a.inspect:
        inspect()
        return
    if a.update:
        import ask_lex
        ask_lex.build()
    build(k=a.topics, do_ner=not a.no_ner, force_topics=a.force_topics,
          recluster=a.recluster)


if __name__ == "__main__":
    main()
