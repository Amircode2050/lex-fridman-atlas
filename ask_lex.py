#!/usr/bin/env python3
"""
ask_lex.py - Semantic retrieval over the Lex Fridman transcript knowledge base.

Builds a local, free embedding index (fastembed, offline) over every
episode .md, then answers a question by returning the most relevant passages with
episode + timestamp citations. Output is the retrieved passages themselves, so
nothing is ever paraphrased or invented. No API key, no cloud.

Usage:
    python ask_lex.py build                 # build/refresh the index (run after scraping)
    python ask_lex.py "your question"       # retrieve top passages for a question
    python ask_lex.py -k 12 "question"      # more passages

Design note: numpy brute-force cosine over the chunk matrix (~100k chunks < 1s).
Add FAISS only if it measurably falls short. The embedding backend is isolated in
embed() so it can be swapped (sentence-transformers -> fastembed) in one place.
"""
import argparse, glob, json, os, re, sys
import numpy as np

from corpus import CORPUS, path

EMB_PATH = path("index.npy")
META_PATH = path("index_meta.json")
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
CHUNK_WORDS = 200          # ~200 words per retrievable passage
TS_RE = re.compile(r"\((\d{1,2}:\d{2}:\d{2})\)")

_model = None
_backend = None


def embed(texts, query=False):
    """Return L2-normalized float32 embeddings.

    fastembed (ONNX) first, sentence-transformers as fallback. Both run the same
    all-MiniLM-L6-v2 weights and were measured to agree to cosine 1.0 on this
    corpus, so an index built with either backend is readable by the other -
    switching does not require re-embedding. fastembed is preferred because it
    drops the ~2 GB PyTorch dependency, which is what makes a standalone
    executable practical.
    """
    global _model, _backend
    if _model is None:
        try:
            from fastembed import TextEmbedding
            _model, _backend = TextEmbedding(MODEL_NAME), "fastembed"
        except ImportError:
            from sentence_transformers import SentenceTransformer
            _model, _backend = SentenceTransformer(MODEL_NAME), "sentence-transformers"
    if _backend == "fastembed":
        v = np.asarray(list(_model.embed(texts)), dtype=np.float32)
        n = np.linalg.norm(v, axis=1, keepdims=True)
        return v / np.where(n == 0, 1, n)
    v = _model.encode(texts, batch_size=64, show_progress_bar=not query,
                      normalize_embeddings=True)
    return np.asarray(v, dtype=np.float32)


def ts_to_seconds(ts):
    h, m, s = (int(x) for x in ts.split(":"))
    return h * 3600 + m * 60 + s


def parse_frontmatter(text):
    fm = {}
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return fm, text
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        fm[k.strip()] = v.strip().strip('"')
    return fm, text[m.end():]


def chunk_file(path):
    """Yield (text, meta) chunks from one episode .md."""
    with open(path, encoding="utf-8") as f:
        raw = f.read()
    fm, body = parse_frontmatter(raw)
    if "episode" not in fm:      # skip non-transcript notes (README, etc.)
        return
    episode = fm.get("episode", "")
    guest = fm.get("guest", "")
    title = fm.get("title", "")
    youtube = fm.get("youtube", "")
    cur_ts, buf, count = "00:00:00", [], 0
    for line in body.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line.startswith(">") \
                or line.startswith("---") or line.startswith("- "):
            continue
        m = TS_RE.search(line)
        if m and not buf:
            cur_ts = m.group(1)
        buf.append(line)
        count += len(line.split())
        if count >= CHUNK_WORDS:
            yield " ".join(buf), dict(episode=episode, guest=guest, title=title,
                                      youtube=youtube, ts=cur_ts, file=os.path.basename(path))
            buf, count = [], 0
            nm = TS_RE.search(line)
            cur_ts = nm.group(1) if nm else cur_ts
    if buf:
        yield " ".join(buf), dict(episode=episode, guest=guest, title=title,
                                  youtube=youtube, ts=cur_ts, file=os.path.basename(path))


def build(force=False):
    meta = []
    if os.path.exists(META_PATH) and not force:
        meta = json.load(open(META_PATH, encoding="utf-8"))
    # Drop passages of episode files deleted or renamed since the last build.
    keep = [i for i, m in enumerate(meta) if os.path.exists(os.path.join(CORPUS, m["file"]))]
    pruned = len(meta) - len(keep)
    meta = [meta[i] for i in keep]
    done_files = {m["file"] for m in meta}
    files = [p for p in glob.glob(os.path.join(CORPUS, "*.md"))
             if os.path.basename(p) not in done_files or force]
    if force:
        meta = []
    new_texts, new_meta = [], []
    for p in sorted(files):
        for text, m in chunk_file(p):
            m["text"] = re.sub(r"\s+", " ", text).strip()
            new_texts.append(text)
            new_meta.append(m)
    if not new_texts and not pruned:
        print("Index already up to date.")
        return
    if pruned:
        print(f"Dropping {pruned} chunks of removed or renamed files.")
    if new_texts:
        print(f"Embedding {len(new_texts)} new chunks from {len(files)} files...")
    vecs = embed(new_texts) if new_texts else None
    if os.path.exists(EMB_PATH) and not force:
        old = np.load(EMB_PATH)[keep]
        vecs = old if vecs is None else np.vstack([old, vecs])
    np.save(EMB_PATH, vecs)
    meta = meta + new_meta
    json.dump(meta, open(META_PATH, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"Index built: {vecs.shape[0]} chunks total -> {EMB_PATH}")


def query(q, k):
    if not os.path.exists(EMB_PATH):
        sys.exit("No index. Run: python ask_lex.py build")
    emb = np.load(EMB_PATH)
    meta = json.load(open(META_PATH, encoding="utf-8"))
    qv = embed([q], query=True)[0]
    scores = emb @ qv
    top = np.argsort(-scores)[:k]
    print(f"# Top {k} passages for: {q}\n")
    for rank, i in enumerate(top, 1):
        m = meta[i]
        vid = re.search(r"v=([\w-]+)", m.get("youtube", ""))
        t = ts_to_seconds(m["ts"])
        link = f"https://youtube.com/watch?v={vid.group(1)}&t={t}s" if vid else m.get("youtube", "")
        text = m.get("text", "")
        print(f"## {rank}. #{m['episode']} {m['guest']} @ {m['ts']}  (score {scores[i]:.2f})")
        print(f"{m['title']}")
        print(f"{link}\n")
        print(text[:900] + ("..." if len(text) > 900 else ""))
        print()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", nargs="?", help='"build" or a question')
    ap.add_argument("rest", nargs="*")
    ap.add_argument("-k", type=int, default=8)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    if args.cmd == "build":
        build(force=args.force)
    elif args.cmd:
        query(" ".join([args.cmd] + args.rest), args.k)
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
