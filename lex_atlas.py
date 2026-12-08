#!/usr/bin/env python3
"""
lex_atlas.py - "Lex Fridman Podcast Atlas": a local interface to the transcript corpus.

    python lex_atlas.py            ->  http://localhost:8765

Six views, all offline and free (the page itself lives in static/):
  Ask       search by meaning across every conversation; answers are real passages
            with the episode, the timestamp and a link that opens the video there.
  Topics    the 40 topics the conversations organise themselves into.
  Map       every conversation placed by what it discusses (map.json).
  Library   every conversation, filterable, with a week-by-week publishing strip.
  People    the people, companies and places the show keeps returning to.
  Insights  Perspectives, Connections, Over time and Return visits.

stdlib http.server, no CDN, no API key, no cloud: the embedding model runs
locally and the index is already on disk. The index loads lazily on the
first question so startup stays instant. Add new episodes with update.py.
"""
import http.server, json, mimetypes, os, re, socketserver, sys, threading, urllib.parse, webbrowser

import numpy as np

from corpus import find

PORT = 8765

# In the one-file Windows build the page is unpacked to a temp folder.
STATIC = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "static")

# The Windows .exe is a viewer: it ships the graph but not the transcript
# tools, so search can never work there. Say so instead of pointing at steps
# the user cannot take.
VIEWER = getattr(sys, "frozen", False)
FULL_URL = "https://github.com/Amircode2050/lex-fridman-atlas#option-b--from-source-full-features-windows--macos--linux"
NO_ASK = ("Search by meaning isn't part of the Windows app: it reads what was said in "
          "each conversation, which needs the conversations on your computer. Topics, Map, "
          "Library, People and most of Insights work here. For search, install the "
          "full version from source: " + FULL_URL) if VIEWER else (
          "No search index yet. Build it once with: python update.py "
          "(about an hour, mostly unattended; see the README), then restart the Atlas.")

# Only this machine's own page may talk to the server. See Handler._local().
ALLOWED_HOSTS = {f"localhost:{PORT}", f"127.0.0.1:{PORT}", f"[::1]:{PORT}"}
ALLOWED_ORIGINS = {f"http://localhost:{PORT}", f"http://127.0.0.1:{PORT}",
                   f"http://[::1]:{PORT}"}

_state = {"emb": None, "meta": None, "graph": None, "map": None, "chapters": None, "file2ep": None}
_lock = threading.Lock()


# --------------------------------------------------------------------- data

def _json(name, empty):
    p = find(name)
    return json.load(open(p, encoding="utf-8")) if p else empty


def graph():
    if _state["graph"] is None:
        _state["graph"] = _json("graph.json", {"nodes": [], "edges": [], "topics": {}, "stats": {}})
    return _state["graph"]


def index():
    """Load the embedding index once, on first use (a few seconds)."""
    with _lock:
        if _state["emb"] is None:
            _state["emb"] = np.load(find("index.npy"))
            _state["meta"] = json.load(open(find("index_meta.json"), encoding="utf-8"))
    return _state["emb"], _state["meta"]


def has_index():
    return bool(find("index.npy") and find("index_meta.json"))


def ts_seconds(ts):
    try:
        h, m, s = (int(x) for x in ts.split(":"))
        return h * 3600 + m * 60 + s
    except Exception:
        return 0


def safe_url(u):
    """A URL only if it is http(s); otherwise the empty string.

    Every value that reaches an href passes through here. HTML-escaping the
    value is not enough on its own: `javascript:...` survives escaping intact
    and stays clickable, and these values come from transcript frontmatter,
    which is scraped rather than authored.
    """
    raw = (u or "").strip()
    return raw if raw.lower().startswith(("https://", "http://")) else ""


def yt_link(youtube, ts):
    """Build a timestamped YouTube URL, falling back to the frontmatter value."""
    vid = re.search(r"v=([\w-]+)", youtube or "")
    if vid:
        return f"https://youtube.com/watch?v={vid.group(1)}&t={ts_seconds(ts)}s"
    return safe_url(youtube)


def file2ep():
    """Transcript file -> the episode id the page uses (the graph's)."""
    if _state["file2ep"] is None:
        _state["file2ep"] = {(n["file"] if n["file"].endswith(".md") else n["file"] + ".md"): n["episode"]
                             for n in graph()["nodes"] if n["type"] == "episode"}
    return _state["file2ep"]


SPEAKER_TS = re.compile(r"(?:^|\s)(?:[A-Z][\w.'-]*(?: [A-Z][\w.'-]*){0,3} )?\(\d{1,2}:\d{2}(?::\d{2})?\)")


def clean(text):
    """Passage text without speaker labels, timestamps or heading marks."""
    return re.sub(r"\s+", " ", re.sub(r"#+\s*", "", SPEAKER_TS.sub(" ", text or ""))).strip()


# ------------------------------------------------------------------ actions

def do_ask(q, k=20):
    """Closest passages, plus the three closest sentences quoted exactly."""
    if not has_index():
        return {"error": NO_ASK}
    from ask_lex import embed
    emb, meta = index()
    qv = embed([q], query=True)[0]
    scores = emb @ qv
    hits = []
    for i in np.argsort(-scores)[:k]:
        m = meta[int(i)]
        ts = m.get("ts", "00:00:00")
        hits.append(dict(episode=file2ep().get(m.get("file", ""), m.get("episode", "")),
                         guest=m.get("guest", ""), title=m.get("title", ""), timestamp=ts,
                         score=round(float(scores[i]), 3), text=clean(m.get("text", ""))[:900],
                         link=yt_link(m.get("youtube", ""), ts)))
    return {"query": q, "hits": hits, "points": points(qv, hits)}


def points(qv, hits, n=3):
    """Zero-generation summary: the sentences closest to the question, one per episode."""
    cand = [(s, h) for h in hits[:14] for s in re.split(r"(?<=[.!?])\s+", h["text"])
            if 55 <= len(s) <= 320 and not re.search(r"sponsor|brought to you", s, re.I)]
    if not cand:
        return []
    from ask_lex import embed
    sc = embed([c[0] for c in cand]) @ qv
    out, seen = [], set()
    for i in np.argsort(-sc):
        s, h = cand[int(i)]
        if h["episode"] not in seen:
            seen.add(h["episode"])
            out.append(dict(text=s, episode=h["episode"], timestamp=h["timestamp"], link=h["link"]))
            if len(out) == n:
                break
    return out


def chapters(ep_id):
    """Chapter headings and their start times (no transcript text)."""
    if _state["chapters"] is None:
        _state["chapters"] = _json("chapters.json", {})
    return {"episode": ep_id, "chapters": _state["chapters"].get(ep_id, [])}


def static_path(rel):
    """Absolute path of a file inside static/, or None for anything outside it."""
    p = os.path.realpath(os.path.join(STATIC, rel))
    root = os.path.realpath(STATIC)
    return p if p.startswith(root + os.sep) and os.path.isfile(p) else None


# --------------------------------------------------------------------- HTTP

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, body, ctype="application/json"):
        b = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(200)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith(("text/", "application/json")) else ""))
        self.send_header("Content-Length", str(len(b)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(b)

    def _local(self):
        """Reject requests that did not originate from this machine's own page.

        Binding to 127.0.0.1 stops remote connections but not the browser: any
        site you visit while this is running can send requests to localhost, and
        a domain that rebinds to 127.0.0.1 becomes same-origin and could read
        replies. Validating Host (and Origin, when sent) closes both.
        """
        host = (self.headers.get("Host") or "").strip()
        if host not in ALLOWED_HOSTS:
            return False
        origin = self.headers.get("Origin")
        if origin and origin not in ALLOWED_ORIGINS:
            return False
        return True

    def do_GET(self):
        if not self._local():
            return self.send_error(403, "Forbidden")
        u = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(u.query)
        one = lambda k: (qs.get(k) or [""])[0]
        if u.path == "/":
            return self._send(open(os.path.join(STATIC, "index.html"), "rb").read(), "text/html")
        if u.path.startswith("/static/"):
            p = static_path(urllib.parse.unquote(u.path[len("/static/"):]))
            if not p:
                return self.send_error(404)
            return self._send(open(p, "rb").read(), mimetypes.guess_type(p)[0] or "application/octet-stream")
        if u.path == "/api/graph":
            return self._send(json.dumps(graph()))
        if u.path == "/api/map":
            if _state["map"] is None:
                _state["map"] = _json("map.json", {})
            return self._send(json.dumps(_state["map"]))
        if u.path == "/api/episode":
            return self._send(json.dumps(chapters(one("id"))))
        if u.path == "/api/ask":
            try:
                k = max(1, min(int(one("k") or 20), 100))
                return self._send(json.dumps(do_ask(one("q")[:500], k)))
            except Exception as ex:
                # Exception text can carry absolute paths; log it, don't serve it.
                print(f"  /api/ask failed: {type(ex).__name__}: {ex}")
                return self._send(json.dumps({"error": "Search failed. See the terminal for details."}))
        self.send_error(404)


mimetypes.add_type("font/woff2", ".woff2")


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    # On Windows SO_REUSEADDR lets a second copy bind a port that is already
    # serving, and the two then split requests; elsewhere it only allows a
    # quick restart after a stop.
    allow_reuse_address = os.name != "nt"


def main():
    if not graph()["nodes"]:
        print("  No graph.json found - run: python build_graph.py")
    url = f"http://localhost:{PORT}"
    try:
        server = Server(("127.0.0.1", PORT), Handler)
    except OSError:
        print(f"\n  Port {PORT} is already in use: the Atlas may already be running at {url}")
        print("  Close the other copy, or open that address in your browser.\n")
        return
    print(f"\n  Lex Fridman Podcast Atlas  ->  {url}")
    print("  Ctrl-C to stop\n")
    try:
        webbrowser.open(url)
    except Exception:
        pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("stopped")


if __name__ == "__main__":
    main()
