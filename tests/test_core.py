"""
Regression tests for the logic most likely to break silently.

    python tests/test_core.py          (or: python -m pytest tests)

No fixtures, no network, no corpus: runs against the shipped data only.
"""
import json, os, re, sys, tempfile, types

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
os.environ["LEX_CORPUS"] = tempfile.mkdtemp()  # an empty corpus: only shipped files count

import numpy as np
import build_graph, build_site, enrich_frontmatter, lex_atlas, scrape_lex


def test_title_parser_handles_both_page_shapes():
    m = scrape_lex._meta_from_title
    assert m("Transcript for Gary Gallagher: American Civil War | Lex Fridman Podcast #499 - Lex Fridman") \
        == (499, "Gary Gallagher", "American Civil War")
    # No "GUEST:" prefix (episode #502): the title must not land in the guest field.
    assert m("Transcript for Psychiatry, ECT | Lex Fridman Podcast #502 - Lex Fridman") \
        == (502, "", "Psychiatry, ECT")


def test_panel_episode_guests_come_from_speakers():
    # Episode #504: the title prefix is a topic, so the speakers are the guests.
    seg = '<div class="ts-segment"><span class="ts-name">{}</span><span class="ts-timestamp">(00:00:01)</span><span class="ts-text">Hi.</span></div>'
    html = ("<title>Transcript for Russia-Ukraine War: Drones | Lex Fridman Podcast #504 - Lex Fridman</title>"
            '<div class="entry-content">' + "".join(seg.format(n) for n in ("Lex Fridman", "Michael Kofman", "Preston Stewart")) + "</div>")
    m = scrape_lex.parse_transcript(html, "ukraine-war")
    assert (m["guest"], m["title"]) == ("Michael Kofman, Preston Stewart", "Russia-Ukraine War: Drones")


def test_index_drops_passages_of_renamed_files():
    import ask_lex
    c = os.environ["LEX_CORPUS"]
    np.save(os.path.join(c, "index.npy"), np.eye(2, dtype=np.float32))
    json.dump([{"file": "gone.md"}, {"file": "kept.md"}], open(os.path.join(c, "index_meta.json"), "w"))
    open(os.path.join(c, "kept.md"), "w").close()
    try:
        ask_lex.chunk_file = lambda p: []        # kept.md is already indexed; nothing new to embed
        ask_lex.build()
        assert [m["file"] for m in json.load(open(os.path.join(c, "index_meta.json")))] == ["kept.md"]
        assert np.load(os.path.join(c, "index.npy")).tolist() == [[0.0, 1.0]]
    finally:
        for n in ("index.npy", "index_meta.json", "kept.md"):
            os.remove(os.path.join(c, n))


def test_frontmatter_keeps_obsidian_block_lists():
    kv = dict(enrich_frontmatter.parse_lines(
        "episode: 194\ntags:\n  - podcast\n  - my-tag\naliases:\n  - \"Weinstein, B.\"\nseries: x"))
    assert kv["tags"] == ["podcast", "my-tag"]          # user tags survive
    assert kv["aliases"] == ["Weinstein, B."]            # unmanaged lists survive, commas intact
    assert enrich_frontmatter.parse_tags("[a, b]") == ["a", "b"]


def test_topic_names_follow_the_centres_not_the_corpus_size():
    C = np.load(os.path.join(ROOT, "topic_centers.npy"))
    cid = build_graph.centers_id(C)
    grown = build_graph.load_topic_names(40, 9999, 999999, cid=cid)
    assert len(grown) == 40, "names must survive corpus growth while the centres are fixed"
    reclustered = build_graph.load_topic_names(40, 9999, 999999, cid=build_graph.centers_id(C + 1e-3))
    assert reclustered == {}, "names must be dropped when the centres change"


def test_shipped_graph_is_clean_and_consistent():
    g = json.load(open(os.path.join(ROOT, "data", "graph.json"), encoding="utf-8"))
    topics = json.load(open(os.path.join(ROOT, "topics.json"), encoding="utf-8"))
    blob = json.dumps(g)
    assert not re.findall(r"[\w.+-]+@[\w-]+\.[a-z]{2,}", blob), "no email addresses"
    assert all(g["topics"][c]["label"] == topics[c] for c in g["topics"])
    shown = {k for t in g["topics"].values() for k in t["keywords"]}
    assert not any(w in build_graph.NEVER_DISPLAY for k in shown for w in re.findall(r"[a-z]+", k.lower()))


def test_links_are_http_only():
    assert lex_atlas.yt_link("https://youtube.com/watch?v=abc123", "00:01:05") \
        == "https://youtube.com/watch?v=abc123&t=65s"
    assert lex_atlas.yt_link("javascript:alert(1)", "00:00:00") == ""


def test_server_rejects_foreign_hosts_and_origins():
    ok = lambda headers: lex_atlas.Handler._local(types.SimpleNamespace(headers=headers))
    assert ok({"Host": f"localhost:{lex_atlas.PORT}"})
    assert not ok({"Host": "evil.com"})                                    # DNS rebinding
    assert not ok({"Host": f"localhost:{lex_atlas.PORT}", "Origin": "https://evil.com"})  # CSRF


def test_second_copy_cannot_share_the_port():
    first = lex_atlas.Server(("127.0.0.1", 0), lex_atlas.Handler)
    try:
        lex_atlas.Server(("127.0.0.1", first.server_address[1]), lex_atlas.Handler).server_close()
    except OSError:
        pass
    else:
        raise AssertionError("a second server bound a port already in use")
    finally:
        first.server_close()


def test_windows_app_explains_missing_ask():
    import importlib
    assert "update.py" in lex_atlas.NO_ASK and not lex_atlas.VIEWER
    assert lex_atlas.do_ask("anything") == {"error": lex_atlas.NO_ASK}   # empty corpus: explain, don't crash
    sys.frozen = True                     # what PyInstaller sets inside the .exe
    try:
        v = importlib.reload(lex_atlas)
        assert v.VIEWER and "full version" in v.NO_ASK and v.FULL_URL in v.NO_ASK
    finally:
        del sys.frozen
        importlib.reload(lex_atlas)


def test_static_files_never_leave_the_static_folder():
    assert lex_atlas.static_path("index.html")
    assert lex_atlas.static_path("../lex_atlas.py") is None
    assert lex_atlas.static_path("..\\lex_atlas.py") is None
    assert lex_atlas.static_path("fonts/../../corpus.py") is None


def test_page_loads_nothing_from_the_internet():
    html = open(os.path.join(ROOT, "static", "index.html"), encoding="utf-8").read()
    assert not re.findall(r"<(?:script|link|img)[^>]+(?:src|href)=\"(?:https?:)?//", html), "offline: no CDN"


def test_page_never_turns_data_into_markup_or_unsafe_links():
    html = open(os.path.join(ROOT, "static", "index.html"), encoding="utf-8").read()
    # A decoded data attribute is raw text again, so it must never reach innerHTML.
    assert not re.findall(r"innerHTML\s*\+?=[^;]*\.dataset\.", html)
    # Every link built from data goes through the http(s) check.
    assert "const ytAt = (url, ts) => (url = safeUrl(url)) &&" in html
    links = re.findall(r'href="\$\{(.*?)\}"', html)
    assert links and all(x.startswith(("esc(safeUrl(", "esc(ytAt(")) for x in links), links


def test_only_the_hosted_page_counts_visits_and_it_has_a_policy():
    local = open(os.path.join(ROOT, "static", "index.html"), encoding="utf-8").read()
    page = open(os.path.join(ROOT, "docs", "index.html"), encoding="utf-8").read()
    assert page == build_site.hosted(local), "docs/ is out of date: run build_site.py"
    assert "Content-Security-Policy" not in local and "cloud.umami.is" not in local
    policy = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', page)
    assert policy and policy.start() < page.index("<script"), "the policy must come before any script"
    assert "'unsafe-inline'" not in re.search(r"script-src[^;]+", policy[1])[0]


def test_passage_text_loses_speaker_labels_and_timestamps():
    assert lex_atlas.clean("Lex Fridman (00:01:02) Is it? Max Tegmark (00:01:05) It is.") == "Is it? It is."


def test_playground_ships_no_transcript_text():
    docs = os.path.join(ROOT, "docs")
    for dp, _, fs in os.walk(docs):
        for f in fs:
            assert not f.endswith((".md", ".npy")) and f != "index_meta.json", f
    ch = json.load(open(os.path.join(docs, "data", "chapters.json"), encoding="utf-8"))
    rows = [c for cs in ch.values() for c in cs]
    assert rows and all(set(c) == {"title", "ts"} and len(c["title"]) < 200 for c in rows), "headings only"
    for n in ("graph.json", "map.json", "chapters.json"):
        assert open(os.path.join(docs, "data", n), "rb").read() == open(os.path.join(ROOT, "data", n), "rb").read(), \
            f"docs/data/{n} and data/{n} must match: run build_site.py"


if __name__ == "__main__":
    tests = [f for n, f in sorted(globals().items()) if n.startswith("test_")]
    for t in tests:
        t()
        print("ok  ", t.__name__)
    print(f"{len(tests)} passed")
