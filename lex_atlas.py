#!/usr/bin/env python3
"""
lex_atlas.py - "Lex Fridman Podcast Atlas": a local interface to the transcript corpus.

    python lex_atlas.py            ->  http://localhost:8765

Four things, all offline and free:
  Ask     semantic search over every episode; answers are passages with an
          episode + speaker + timestamp and a YouTube link that jumps to it.
  Graph   the topic map from build_graph.py; click a topic to see its episodes.
  Browse  filter the whole corpus by topic, guest or free text.
  Library drop in new .md files, then press the button to fold them into the
          index and the graph.

stdlib http.server + one self-contained page. No CDN, no API key, no cloud:
the embedding model runs locally and the index is already on disk.
Design note: the index loads lazily on first query so startup stays instant.
"""
import http.server, json, re, socketserver, sys, threading, urllib.parse, webbrowser

import numpy as np

from corpus import find

PORT = 8765

# The Windows .exe is a viewer: it ships the graph but not the transcript
# tools, so Ask and Update can never work there. Say so instead of pointing
# at steps the user cannot take.
VIEWER = getattr(sys, "frozen", False)
FULL_URL = "https://github.com/Amircode2050/lex-fridman-podcast-atlas#option-b--from-source-full-features-windows--macos--linux"
NO_ASK = ("Ask isn't part of the Windows app: it searches what was said in each "
          "episode, which needs the transcripts on your computer. Graph and Browse "
          "work here. For Ask, install the full version: " + FULL_URL) if VIEWER else (
          "No search index yet. Build the corpus first (see the README), then press "
          "Update index & graph on the Library tab.")

# Only this machine's own page may talk to the server. See Handler._local().
ALLOWED_HOSTS = {f"localhost:{PORT}", f"127.0.0.1:{PORT}", f"[::1]:{PORT}"}
ALLOWED_ORIGINS = {f"http://localhost:{PORT}", f"http://127.0.0.1:{PORT}",
                   f"http://[::1]:{PORT}"}

_state = {"emb": None, "meta": None, "graph": None, "job": "idle"}
_lock = threading.Lock()


# --------------------------------------------------------------------- data

def graph():
    if _state["graph"] is None:
        p = find("graph.json")
        _state["graph"] = json.load(open(p, encoding="utf-8")) if p \
            else {"nodes": [], "edges": [], "topics": {}, "stats": {}}
    return _state["graph"]


def index():
    """Load the embedding index once, on first use (a few seconds)."""
    with _lock:
        if _state["emb"] is None:
            _state["emb"] = np.load(find("index.npy"))
            _state["meta"] = json.load(
                open(find("index_meta.json"), encoding="utf-8"))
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


def episodes():
    return [n for n in graph()["nodes"] if n["type"] == "episode"]


def ep_topic_map():
    """episode node id -> [topic label], strongest first."""
    labels = {f"topic:{c}": t["label"] for c, t in graph()["topics"].items()}
    out = {}
    for e in graph()["edges"]:
        if e["type"] == "covers":
            out.setdefault(e["source"], []).append(
                (e["weight"], labels.get(e["target"], "")))
    return {k: [l for _, l in sorted(v, key=lambda x: -x[0])]
            for k, v in out.items()}


# ------------------------------------------------------------------ actions

def do_ask(q, k=8):
    if not has_index():
        return {"error": NO_ASK}
    from ask_lex import embed
    emb, meta = index()
    qv = embed([q], query=True)[0]
    scores = emb @ qv
    top = np.argsort(-scores)[:k]
    hits = []
    for i in top:
        m = meta[int(i)]
        hits.append(dict(
            episode=m.get("episode", ""), guest=m.get("guest", ""),
            title=m.get("title", ""), ts=m.get("ts", "00:00:00"),
            score=round(float(scores[i]), 3), file=m.get("file", ""),
            link=yt_link(m.get("youtube", ""), m.get("ts", "00:00:00")),
            text=m.get("text", "")[:1200]))
    return hits


def do_browse(topic="", guest="", q="", limit=400):
    tmap = ep_topic_map()
    out = []
    for n in episodes():
        tl = tmap.get(n["id"], [])
        if topic and topic not in tl:
            continue
        if guest and guest.lower() not in (n.get("guest") or "").lower():
            continue
        if q:
            blob = f"{n.get('title','')} {n.get('guest','')} {' '.join(tl)}".lower()
            if q.lower() not in blob:
                continue
        out.append(dict(episode=n.get("episode", ""), guest=n.get("guest", ""),
                        title=n.get("title", ""), date=n.get("date", ""),
                        source=n.get("source", ""),
                        youtube=safe_url(n.get("youtube", "")),
                        topics=tl[:3], file=n.get("file", "")))
    out.sort(key=lambda r: r["date"], reverse=True)
    return out[:limit]


def do_topic(cid):
    rows_e = [e for e in graph()["edges"]
              if e["type"] == "covers" and e["target"] == f"topic:{cid}"]
    by_id = {n["id"]: n for n in episodes()}
    rows = []
    for e in sorted(rows_e, key=lambda x: -x["weight"]):
        n = by_id.get(e["source"])
        if n:
            rows.append(dict(weight=e["weight"], episode=n.get("episode", ""),
                             guest=n.get("guest", ""), title=n.get("title", ""),
                             date=n.get("date", ""),
                             youtube=safe_url(n.get("youtube", ""))))
    return rows


def do_update():
    """Fold any new .md into the index and rebuild the graph."""
    if VIEWER:
        return "error: " + NO_ASK
    def run():
        try:
            _state["job"] = "embedding new episodes"
            import importlib, ask_lex
            importlib.reload(ask_lex)
            ask_lex.build()
            _state["job"] = "rebuilding graph"
            import build_graph
            importlib.reload(build_graph)
            build_graph.build()
            _state.update(emb=None, meta=None, graph=None)   # force reload
            _state["job"] = "done"
        except Exception as ex:
            _state["job"] = f"error: {ex}"
    if _state["job"] in ("idle", "done") or _state["job"].startswith("error"):
        _state["job"] = "starting"
        threading.Thread(target=run, daemon=True).start()
    return _state["job"]


# --------------------------------------------------------------------- HTTP

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, body, ctype="application/json"):
        b = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(200)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(b)

    def _local(self):
        """Reject requests that did not originate from this machine's own page.

        Binding to 127.0.0.1 stops remote connections but not the browser: any
        site you visit while this is running can POST to localhost, and a domain
        that rebinds to 127.0.0.1 becomes same-origin and could read replies.
        Validating Host (and Origin, when sent) closes both.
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
            return self._send(PAGE, "text/html")
        if u.path == "/api/meta":
            g = graph()
            return self._send(json.dumps(dict(
                stats=g.get("stats", {}),
                topics=[dict(id=c, label=t["label"], chunks=t["chunks"],
                             keywords=t["keywords"][:8])
                        for c, t in sorted(g["topics"].items(),
                                           key=lambda x: -x[1]["chunks"])],
                guests=sorted({n["guest"] for n in episodes() if n.get("guest")}),
                episodes=len(episodes()),
                entities=sum(1 for n in g["nodes"] if n["type"] == "entity"),
                searchable=has_index(), viewer=VIEWER, full_url=FULL_URL)))
        if u.path == "/api/browse":
            return self._send(json.dumps(
                do_browse(one("topic"), one("guest"), one("q"))))
        if u.path == "/api/topic":
            return self._send(json.dumps(do_topic(one("id"))))
        if u.path == "/api/job":
            return self._send(json.dumps({"job": _state["job"]}))
        self.send_error(404)

    def do_POST(self):
        if not self._local():
            return self.send_error(403, "Forbidden")
        u = urllib.parse.urlparse(self.path)
        try:
            n = min(max(int(self.headers.get("Content-Length") or 0), 0), 1 << 20)
            data = json.loads(self.rfile.read(n) or "{}")
        except ValueError:      # unparseable length, or body that is not JSON
            return self._send(json.dumps({"error": "bad request"}))
        if u.path == "/api/ask":
            try:
                return self._send(json.dumps(
                    do_ask(str(data.get("q", "")), max(1, min(int(data.get("k", 8)), 100)))))
            except Exception as ex:
                # Exception text can carry absolute paths; log it, don't serve it.
                print(f"  /api/ask failed: {type(ex).__name__}: {ex}")
                return self._send(json.dumps(
                    {"error": "Search failed. See the terminal for details."}))
        if u.path == "/api/update":
            return self._send(json.dumps({"job": do_update()}))
        self.send_error(404)


PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lex Fridman Podcast Atlas</title><style>
:root{
  --bg:#08080C; --bg2:#0C0C13; --surface:rgba(20,20,30,.72); --surface2:rgba(28,28,40,.6);
  --line:rgba(140,150,190,.16); --line2:rgba(140,150,190,.28);
  --fg:#F2F4FB; --mut:#9AA0B8; --dim:#767C92;
  --cy:#22D3EE; --vi:#A78BFA; --pk:#F472B6; --ok:#34D399;
  --glow:0 0 0 1px rgba(34,211,238,.45), 0 0 22px -4px rgba(34,211,238,.5);
  --r:14px;
}
@media(prefers-color-scheme:light){
  :root{--bg:#F7F8FC;--bg2:#EDEFF6;--surface:rgba(255,255,255,.88);--surface2:rgba(246,247,252,.94);
  --line:rgba(30,40,80,.14);--line2:rgba(30,40,80,.26);
  --fg:#12141C;--mut:#4A5068;--dim:#5C6379;
  --cy:#0E7490;--vi:#6D28D9;--pk:#BE185D;--ok:#047857;
  --glow:0 0 0 1px rgba(14,116,144,.5), 0 0 18px -6px rgba(14,116,144,.4);}
}
*{box-sizing:border-box}
html,body{max-width:100%;overflow-x:hidden}
body{margin:0;background:var(--bg);color:var(--fg);
 font:15px/1.6 Inter,ui-sans-serif,-apple-system,"Segoe UI",Roboto,system-ui,sans-serif;
 -webkit-font-smoothing:antialiased}
.aura{position:fixed;inset:0;z-index:-1;overflow:hidden;pointer-events:none}
.aura i{position:absolute;display:block;border-radius:50%;filter:blur(90px);opacity:.5}
.aura i:nth-child(1){width:52vw;height:52vw;left:-14vw;top:-18vw;
 background:radial-gradient(circle,rgba(34,211,238,.42),transparent 68%);animation:d1 26s ease-in-out infinite}
.aura i:nth-child(2){width:46vw;height:46vw;right:-12vw;top:6vh;
 background:radial-gradient(circle,rgba(167,139,250,.4),transparent 68%);animation:d2 32s ease-in-out infinite}
.aura i:nth-child(3){width:40vw;height:40vw;left:26vw;bottom:-20vw;
 background:radial-gradient(circle,rgba(244,114,182,.26),transparent 70%);animation:d3 38s ease-in-out infinite}
@keyframes d1{0%,100%{transform:translate(0,0)}50%{transform:translate(6vw,4vh)}}
@keyframes d2{0%,100%{transform:translate(0,0)}50%{transform:translate(-5vw,6vh)}}
@keyframes d3{0%,100%{transform:translate(0,0)}50%{transform:translate(4vw,-5vh)}}
@media(prefers-color-scheme:light){.aura i{opacity:.28}}
.wrap{max-width:1140px;margin:0 auto;padding:0 24px}
header{padding:30px 0 0}
.brand{display:flex;align-items:center;gap:11px}
.mark{width:30px;height:30px;flex:none;filter:drop-shadow(0 0 7px rgba(34,211,238,.55))}
h1{font-size:19px;font-weight:650;letter-spacing:-.025em;margin:0;
 background:linear-gradient(92deg,var(--fg) 12%,var(--cy) 58%,var(--vi));
 -webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}
.sub{color:var(--mut);font-size:12.5px;margin-top:6px;font-variant-numeric:tabular-nums}
.dot{display:inline-block;width:5px;height:5px;border-radius:50%;background:var(--ok);
 margin-right:6px;vertical-align:1px;box-shadow:0 0 8px var(--ok)}
nav{display:flex;gap:2px;margin-top:20px;border-bottom:1px solid var(--line);
 overflow-x:auto;scrollbar-width:none}
nav::-webkit-scrollbar{display:none}
nav button{background:none;border:0;padding:11px 15px;font:inherit;font-size:13.5px;
 color:var(--mut);cursor:pointer;position:relative;white-space:nowrap;min-height:44px;
 display:flex;align-items:center;gap:7px;transition:color .2s}
nav button:hover{color:var(--fg)}
nav button[aria-selected=true]{color:var(--fg);font-weight:600}
nav button[aria-selected=true]::after{content:"";position:absolute;left:10px;right:10px;bottom:-1px;
 height:2px;border-radius:2px;background:linear-gradient(90deg,var(--cy),var(--vi));
 box-shadow:0 0 12px rgba(34,211,238,.8)}
nav svg{width:15px;height:15px;flex:none}
main{padding:26px 0 90px}
.bar{display:flex;gap:9px;flex-wrap:wrap}
.field{position:relative;flex:1;min-width:230px;display:flex;align-items:center}
.field>svg{position:absolute;left:13px;width:16px;height:16px;color:var(--dim);pointer-events:none}
input[type=text],select{font:inherit;font-size:14.5px;padding:12px 14px;border:1px solid var(--line);
 border-radius:var(--r);background:var(--surface);color:var(--fg);width:100%;min-height:44px;
 backdrop-filter:blur(12px);transition:border-color .2s,box-shadow .2s}
.field input{padding-left:39px}
input::placeholder{color:var(--dim)}
input:focus-visible,select:focus-visible,button:focus-visible,a:focus-visible{
 outline:none;box-shadow:var(--glow);border-color:transparent}
select{width:auto;min-width:76px;cursor:pointer}
.go{background:linear-gradient(96deg,var(--cy),var(--vi));color:#05060A;border:0;
 border-radius:var(--r);padding:12px 22px;font:inherit;font-weight:650;font-size:14.5px;
 cursor:pointer;min-height:44px;white-space:nowrap;transition:transform .16s,box-shadow .2s;
 box-shadow:0 0 20px -6px rgba(34,211,238,.75)}
.go:hover{transform:translateY(-1px);box-shadow:0 0 26px -4px rgba(34,211,238,.9)}
.go:active{transform:scale(.975)}
.go[disabled]{opacity:.45;cursor:default;transform:none;box-shadow:none}
@media(prefers-color-scheme:light){.go{color:#fff}}
.hint{color:var(--dim);font-size:12.5px;margin-top:10px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:var(--r);
 padding:16px 18px;margin:12px 0;backdrop-filter:blur(14px);
 animation:rise .34s cubic-bezier(.16,1,.3,1) both}
@keyframes rise{from{opacity:0;transform:translateY(9px)}to{opacity:1;transform:none}}
.hh{display:flex;gap:9px;align-items:baseline;flex-wrap:wrap;margin-bottom:8px}
.ep{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12px;font-weight:650;
 color:var(--cy);border:1px solid rgba(34,211,238,.34);background:rgba(34,211,238,.09);
 border-radius:7px;padding:2px 8px;font-variant-numeric:tabular-nums;white-space:nowrap}
.who{font-weight:640}
.ttl{color:var(--mut);font-size:13px}
.sc{margin-left:auto;color:var(--dim);font-size:11.5px;font-variant-numeric:tabular-nums;
 font-family:ui-monospace,monospace}
.txt{font-size:14.5px;color:var(--fg);opacity:.92}
.jump{display:inline-flex;align-items:center;gap:6px;margin-top:11px;color:var(--cy);
 text-decoration:none;font-size:13px;font-weight:600;font-variant-numeric:tabular-nums;
 min-height:32px;transition:color .2s}
.jump:hover{color:var(--vi)}
.jump svg{width:14px;height:14px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(232px,1fr));gap:11px}
.tp{background:var(--surface);border:1px solid var(--line);border-radius:var(--r);
 padding:14px 15px;cursor:pointer;text-align:left;font:inherit;color:var(--fg);width:100%;
 backdrop-filter:blur(12px);position:relative;overflow:hidden;min-height:44px;
 transition:transform .18s cubic-bezier(.16,1,.3,1),border-color .2s,box-shadow .2s}
.tp::before{content:"";position:absolute;left:0;top:0;bottom:0;width:2px;
 background:linear-gradient(180deg,var(--cy),var(--vi));opacity:0;transition:opacity .2s}
.tp:hover{transform:translateY(-2px);border-color:var(--line2);
 box-shadow:0 10px 30px -12px rgba(34,211,238,.5)}
.tp:hover::before,.tp[aria-pressed=true]::before{opacity:1}
.tp[aria-pressed=true]{border-color:rgba(34,211,238,.5)}
.tp b{display:block;font-size:14px;font-weight:620;margin-bottom:4px;letter-spacing:-.01em}
.tp .n{color:var(--cy);font-size:11.5px;font-variant-numeric:tabular-nums;font-weight:600}
.tp .kw{color:var(--dim);font-size:12px;margin-top:5px;display:block;
 overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.scroll{overflow-x:auto;border:1px solid var(--line);border-radius:var(--r);
 background:var(--surface);backdrop-filter:blur(12px);margin-top:12px}
table{width:100%;border-collapse:collapse;font-size:13.5px;min-width:640px}
th,td{text-align:left;padding:10px 13px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--dim);font-weight:600;font-size:11px;text-transform:uppercase;
 letter-spacing:.08em;position:sticky;top:0;background:var(--bg2)}
tr:last-child td{border-bottom:0}
tbody tr{transition:background .15s}
tbody tr:hover{background:var(--surface2)}
td.n{font-variant-numeric:tabular-nums;font-family:ui-monospace,monospace;
 color:var(--mut);white-space:nowrap;font-size:12.5px}
.tag{display:inline-block;background:rgba(167,139,250,.13);color:var(--vi);
 border:1px solid rgba(167,139,250,.26);border-radius:6px;padding:1px 7px;
 font-size:11px;margin:1px 3px 1px 0;white-space:nowrap}
.mut{color:var(--mut)}
.hide{display:none}
.spin{display:inline-block;width:13px;height:13px;border:2px solid var(--line2);
 border-top-color:var(--cy);border-radius:50%;animation:sp .7s linear infinite;vertical-align:-2px}
@keyframes sp{to{transform:rotate(360deg)}}
.skel{height:74px;border-radius:var(--r);border:1px solid var(--line);margin:12px 0;
 background:linear-gradient(100deg,var(--surface) 30%,var(--surface2) 50%,var(--surface) 70%);
 background-size:220% 100%;animation:sh 1.3s ease-in-out infinite}
@keyframes sh{to{background-position:-220% 0}}
.empty{text-align:center;padding:52px 20px;color:var(--mut)}
.empty svg{width:34px;height:34px;color:var(--dim);margin-bottom:12px}
.empty b{display:block;color:var(--fg);font-size:15px;margin-bottom:5px;font-weight:600}
.warn{border-color:rgba(244,114,182,.4);background:rgba(244,114,182,.07)}
.count{color:var(--dim);font-size:12.5px;margin:12px 0 0;font-variant-numeric:tabular-nums}
@media(max-width:520px){.wrap{padding:0 16px}h1{font-size:17px}.go{width:100%}}
@media(prefers-reduced-motion:reduce){
  *,*::before,*::after{animation-duration:.001ms!important;animation-iteration-count:1!important;
   transition-duration:.001ms!important}
}
</style></head><body>
<div class="aura" aria-hidden="true"><i></i><i></i><i></i></div>
<div class="wrap">
<header>
  <div class="brand">
    <svg class="mark" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <g stroke="#22D3EE" stroke-width="1.1" opacity=".55">
        <path d="M12 12 4.5 6M12 12l7.5-6M12 12l-7.5 6M12 12l7.5 6"/></g>
      <circle cx="12" cy="12" r="2.4" fill="#22D3EE"/>
      <circle cx="4.5" cy="6" r="1.8" fill="#A78BFA"/><circle cx="19.5" cy="6" r="1.8" fill="#A78BFA"/>
      <circle cx="4.5" cy="18" r="1.8" fill="#F472B6"/><circle cx="19.5" cy="18" r="1.8" fill="#22D3EE"/>
    </svg>
    <h1>Lex Fridman Podcast Atlas</h1>
  </div>
  <div class="sub" id="sub">connecting…</div>
  <nav role="tablist" aria-label="Sections">
    <button role="tab" aria-selected="true" aria-controls="ask" data-t="ask">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>Ask</button>
    <button role="tab" aria-selected="false" aria-controls="graph" data-t="graph">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="5" cy="6" r="2"/><circle cx="19" cy="6" r="2"/><circle cx="12" cy="18" r="2"/><path d="M7 6h10M6 8l5 8M18 8l-5 8"/></svg>Graph</button>
    <button role="tab" aria-selected="false" aria-controls="browse" data-t="browse">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h10"/></svg>Browse</button>
    <button role="tab" aria-selected="false" aria-controls="add" data-t="add">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>Library</button>
  </nav>
</header>
<main>

<section id="ask" role="tabpanel" aria-label="Ask">
  <div class="bar">
    <label class="field"><span class="hide">Question</span>
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
      <input type="text" id="q" placeholder="What do guests disagree about on AGI timelines?"></label>
    <select id="k" aria-label="Number of passages">
      <option value="8">8</option><option value="12">12</option><option value="20">20</option></select>
    <button class="go" id="go">Ask</button>
  </div>
  <p class="hint">Searches every episode and returns what guests actually said, with a link that jumps to the moment. The first query loads the model.</p>
  <div id="hits"></div>
</section>

<section id="graph" role="tabpanel" aria-label="Graph" class="hide">
  <p class="hint" style="margin:0 0 14px">Topics discovered by clustering the corpus. Select one to see the episodes that spend the most time there.</p>
  <div class="grid" id="tops"></div>
  <div id="tdet"></div>
</section>

<section id="browse" role="tabpanel" aria-label="Browse" class="hide">
  <div class="bar">
    <label class="field"><span class="hide">Filter</span>
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M4 5h16l-6 7v5l-4 2v-7z"/></svg>
      <input type="text" id="bq" placeholder="Filter by title, guest or topic…"></label>
    <select id="bt" aria-label="Topic"><option value="">All topics</option></select>
    <button class="go" id="bgo">Filter</button>
  </div>
  <div id="btbl"></div>
</section>

<section id="add" role="tabpanel" aria-label="Library" class="hide">
  <div class="card">
    <div class="hh"><span class="who">Add new episodes</span></div>
    <p class="mut" style="margin:0 0 14px;font-size:14px">Drop new <code>.md</code> transcripts into the podcast folder, then update. New files are embedded and folded into the graph; existing ones are skipped.</p>
    <button class="go" id="upd">Update index &amp; graph</button>
    <div id="job" class="hint"></div>
  </div>
</section>
</main></div>
<script>
const $=s=>document.querySelector(s),
 h=s=>(s==null?"":String(s)).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let META={},VIEWER_NOTE='';
const I_EMPTY='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>';
const I_PLAY='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 4l13 8-13 8z"/></svg>';

document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>{
  document.querySelectorAll('nav button').forEach(x=>x.setAttribute('aria-selected',String(x===b)));
  ['ask','graph','browse','add'].forEach(t=>$('#'+t).classList.toggle('hide',t!==b.dataset.t));
  if(b.dataset.t==='browse'&&!$('#btbl').innerHTML)browse();
});

fetch('/api/meta').then(r=>r.json()).then(setMeta)
  .catch(()=>{$('#sub').textContent='could not reach the local server'});

function setMeta(m){
  META=m;
  const s=m.stats||{};
  $('#sub').innerHTML='<span class="dot"></span>'+
    [m.episodes+' episodes',(s.chunks||0).toLocaleString()+' passages',
     (m.topics||[]).length+' topics',(m.entities||0)+' entities'].join(' · ');
  $('#tops').innerHTML=(m.topics||[]).map(t=>
    `<button class="tp" data-id="${h(t.id)}" aria-pressed="false"><b>${h(t.label)}</b>
     <span class="n">${t.chunks.toLocaleString()} passages</span>
     <span class="kw">${h(t.keywords.slice(0,4).join(' · '))}</span></button>`).join('');
  document.querySelectorAll('.tp').forEach(e=>e.onclick=()=>topic(e.dataset.id,e));
  $('#bt').innerHTML='<option value="">All topics</option>'+
    (m.topics||[]).map(t=>`<option>${h(t.label)}</option>`).join('');
  const full='<a class="jump" href="'+h(m.full_url)+'" target="_blank" rel="noopener">install the full version</a>';
  if(m.viewer){
    const note=VIEWER_NOTE='<div class="card warn"><b>Ask is available in the full version.</b>'+
     '<p class="mut" style="margin:6px 0 0;font-size:14px">This Windows app explores the topic map and the episode library. '+
     'Ask searches what was said in every episode, which needs the transcripts on your computer. To get it, '+full+'.</p></div>';
    $('#hits').innerHTML=note; $('#add').querySelector('.card').outerHTML=note;
    document.querySelector('nav button[data-t="graph"]').click();
  }else if(m.searchable===false){
    $('#hits').innerHTML='<div class="card warn"><b>No search index yet.</b>'+
     '<p class="mut" style="margin:6px 0 0;font-size:14px">Graph and Browse work now. '+
     'To enable Ask, build the corpus (see the README) and press Update index &amp; graph on the Library tab.</p></div>';
  }
}

async function ask(){
  const q=$('#q').value.trim(); if(!q)return;
  if(VIEWER_NOTE){$('#hits').innerHTML=VIEWER_NOTE;return}
  $('#go').disabled=true;
  $('#hits').innerHTML='<div class="skel"></div><div class="skel"></div><div class="skel"></div>';
  try{
    const r=await fetch('/api/ask',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({q,k:+$('#k').value})});
    const d=await r.json();
    $('#go').disabled=false;
    if(d&&d.error){$('#hits').innerHTML='<div class="card warn">'+h(d.error)+'</div>';return}
    if(!d.length){$('#hits').innerHTML='<div class="empty">'+I_EMPTY+
      '<b>Nothing matched</b>Try different wording or a broader question.</div>';return}
    $('#hits').innerHTML='<p class="count">'+d.length+' passages</p>'+d.map((x,i)=>
     `<div class="card" style="animation-delay:${Math.min(i*35,280)}ms"><div class="hh">
      <span class="ep">#${h(x.episode||'—')}</span><span class="who">${h(x.guest)}</span>
      <span class="ttl">${h(x.title)}</span><span class="sc">${x.score}</span></div>
      <div class="txt">${h(x.text)}</div>
      <a class="jump" href="${h(x.link)}" target="_blank" rel="noopener">${I_PLAY}${h(x.ts)}</a></div>`).join('');
  }catch(e){$('#go').disabled=false;
    $('#hits').innerHTML='<div class="card warn">'+h(e.message||e)+'</div>'}
}
$('#go').onclick=ask; $('#q').onkeydown=e=>{if(e.key==='Enter')ask()};

async function topic(id,el){
  document.querySelectorAll('.tp').forEach(x=>x.setAttribute('aria-pressed',String(x===el)));
  const d=await(await fetch('/api/topic?id='+encodeURIComponent(id))).json();
  const t=(META.topics||[]).find(x=>x.id===id)||{label:'',keywords:[]};
  $('#tdet').innerHTML='<div class="card"><div class="hh"><span class="who">'+h(t.label)+
   '</span><span class="ttl">'+d.length+' episodes</span></div>'+
   '<p class="mut" style="font-size:12.5px;margin:0">'+h((t.keywords||[]).join(' · '))+'</p>'+
   '<div class="scroll"><table><thead><tr><th>#</th><th>Guest</th><th>Episode</th><th>Share</th><th></th></tr></thead><tbody>'+
   d.slice(0,40).map(r=>`<tr><td class="n">${h(r.episode||'—')}</td><td>${h(r.guest)}</td>
   <td>${h(r.title)}</td><td class="n">${(r.weight*100).toFixed(0)}%</td>
   <td><a class="jump" href="${h(r.youtube)}" target="_blank" rel="noopener" aria-label="Open episode on YouTube">${I_PLAY}</a></td></tr>`).join('')+
   '</tbody></table></div></div>';
  $('#tdet').scrollIntoView({behavior:'smooth',block:'nearest'});
}

async function browse(){
  const p=new URLSearchParams({q:$('#bq').value,topic:$('#bt').value});
  $('#btbl').innerHTML='<div class="skel"></div>';
  const d=await(await fetch('/api/browse?'+p)).json();
  if(!d.length){$('#btbl').innerHTML='<div class="empty">'+I_EMPTY+
    '<b>No episodes match</b>Clear the filter or pick another topic.</div>';return}
  $('#btbl').innerHTML='<p class="count">'+d.length+' episodes</p>'+
   '<div class="scroll"><table><thead><tr><th>#</th><th>Guest</th><th>Episode</th><th>Main topics</th><th>Date</th><th></th></tr></thead><tbody>'+
   d.map(r=>`<tr><td class="n">${h(r.episode||'—')}</td><td>${h(r.guest)}</td><td>${h(r.title)}</td>
   <td>${r.topics.map(t=>'<span class="tag">'+h(t)+'</span>').join('')}</td>
   <td class="n">${h(r.date)}</td>
   <td><a class="jump" href="${h(r.youtube)}" target="_blank" rel="noopener" aria-label="Open episode on YouTube">${I_PLAY}</a></td></tr>`).join('')+
   '</tbody></table></div>';
}
$('#bgo').onclick=browse; $('#bq').onkeydown=e=>{if(e.key==='Enter')browse()};
$('#bt').onchange=browse;

$('#upd').onclick=async()=>{
  $('#upd').disabled=true;
  await fetch('/api/update',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
  const poll=setInterval(async()=>{
    const j=(await(await fetch('/api/job')).json()).job;
    const done=(j==='done'||j.startsWith('error'));
    $('#job').innerHTML=done?h(j):'<span class="spin"></span> '+h(j)+'…';
    if(done){clearInterval(poll);$('#upd').disabled=false;
      if(j==='done')fetch('/api/meta').then(r=>r.json()).then(setMeta)}
  },1500);
};
</script></body></html>"""


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main():
    if not graph()["nodes"]:
        print("  No graph.json found - run: python build_graph.py")
    url = f"http://localhost:{PORT}"
    print(f"\n  Lex Fridman Podcast Atlas  ->  {url}")
    print("  Ctrl-C to stop\n")
    try:
        webbrowser.open(url)
    except Exception:
        pass
    try:
        Server(("127.0.0.1", PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        print("stopped")


if __name__ == "__main__":
    main()
