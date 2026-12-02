#!/usr/bin/env python3
"""
scrape_lex.py - Build/refresh a local Markdown knowledge base of the
Lex Fridman Podcast.

Source: lexfridman.com. Official-first (clean speaker-labeled transcript at
the transcript page the index links to), YouTube auto-caption fallback where no official transcript
exists. One .md file per episode, resumable via .scraped.json manifest.

Usage:
    python scrape_lex.py               # scrape all not-yet-saved episodes
    python scrape_lex.py --update      # same thing (alias); run later for new eps
    python scrape_lex.py --limit 3     # first 3 new episodes (testing)
    python scrape_lex.py --only jensen-huang betul-kacar   # specific slugs
    python scrape_lex.py --force       # re-fetch even if already saved

Design note: single script, no package/CLI framework. requests + bs4 +
youtube-transcript-api. Manifest-based skip makes every run incremental, so
--update is just "run it again".
"""
import argparse, json, os, re, sys, time

import requests
from bs4 import BeautifulSoup

from corpus import CORPUS, path

OUT_DIR = CORPUS
MANIFEST = path(".scraped.json")
ERRORS = path("errors.json")
INDEX_URL = "https://lexfridman.com/podcast/"
BASE = "https://lexfridman.com/"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
SLEEP = 1.0

NON_EPISODE = {"podcast", "ai", "contact", "sponsors", "podcast-notes",
               "commencement", "students", "about", "support"}


def fetch(url):
    r = requests.get(url, headers=UA, timeout=45)
    r.encoding = "utf-8"  # lexfridman.com is UTF-8; chardet mis-detects it
    if "Database Error" in r.text[:2000] or "Error establishing a database" in r.text[:2000]:
        raise RuntimeError("WordPress database error page (transient) - retry later")
    if r.status_code == 404 or "Page not found" in (soup_title(r.text) or ""):
        raise RuntimeError(f"404 / page not found: {url}")
    return r


def soup_title(html):
    m = re.search(r"<title>(.*?)</title>", html, re.S)
    return m.group(1) if m else None


def sanitize(name):
    name = name.replace("–", "-").replace("—", "-")
    name = re.sub(r'[\\/:*?"<>|]', "", name)
    name = re.sub(r"\s+", " ", name).strip(" .")
    return name


def slug_to_name(slug):
    slug = re.sub(r"-\d+$", "", slug)  # drop trailing dedupe number
    return " ".join(w.capitalize() for w in slug.split("-"))


def hms(seconds):
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def enumerate_episodes():
    """Return ordered list of {slug, ytid, transcript} from the podcast index."""
    soup = BeautifulSoup(fetch(INDEX_URL).text, "lxml")
    eps, seen = [], set()
    for it in soup.select("div.episode-item"):
        slug = ytid = None
        tr_url = None
        for a in it.find_all("a", href=True):
            href = a["href"]
            if a.get_text(strip=True) == "Episode":
                m = re.search(r"lexfridman\.com/([a-z0-9-]+)", href)
                if m:
                    slug = m.group(1)
            m = re.search(r"youtube\.com/watch\?v=([\w-]+)", href)
            if m:
                ytid = m.group(1)
            if href.rstrip("/").endswith("-transcript"):
                tr_url = requests.compat.urljoin(BASE, href)  # real URL; slug-based guess can 404
        if slug and slug not in seen and slug not in NON_EPISODE:
            seen.add(slug)
            eps.append(dict(slug=slug, ytid=ytid, transcript=tr_url))
    return eps


def _meta_from_title(title):
    """Parse guest/title/number from a lexfridman <title> tag."""
    num = None
    m = re.search(r"Lex Fridman Podcast #(\d+)", title) or re.match(r"\s*#(\d+)\b", title)
    if m:
        num = int(m.group(1))
    # transcript pages: "Transcript for GUEST: TITLE | Lex Fridman Podcast #N - Lex Fridman"
    # episode pages:    "#N - GUEST: TITLE | Lex Fridman Podcast"
    body = re.sub(r"\s*\|\s*Lex Fridman Podcast.*$", "", title)
    body = re.sub(r"^Transcript for\s+", "", body)
    body = re.sub(r"^#\d+\s*[-–]\s*", "", body)
    guest, sep, subj = body.partition(":")
    if not sep:  # no "GUEST:" prefix (e.g. #502) - it's all subject; caller falls back to the slug
        guest, subj = "", body
    return num, guest.strip(), subj.strip()


def _date_from(soup):
    t = soup.find("time")
    if t and t.get("datetime"):
        return t["datetime"][:10]
    m = soup.find("meta", {"property": "article:published_time"})
    if m and m.get("content"):
        return m["content"][:10]
    return ""


def _youtube_from(html):
    m = re.search(r"https?://(?:www\.)?youtube\.com/watch\?v=([\w-]+)", html)
    return (f"https://youtube.com/watch?v={m.group(1)}", m.group(1)) if m else ("", "")


def parse_transcript(html, slug):
    soup = BeautifulSoup(html, "lxml")
    num, guest, subj = _meta_from_title(soup.title.string if soup.title else "")
    yt_url, yt_id = _youtube_from(html)
    date = _date_from(soup)
    content = soup.find("div", class_="entry-content") or soup
    lines = []
    for el in content.descendants:
        nm = getattr(el, "name", None)
        cls = el.get("class") if nm else None
        if nm == "h2":
            txt = el.get_text(strip=True)
            if txt and txt.lower() != "table of contents":
                lines.append(("chapter", txt))
        elif nm == "div" and cls and "ts-segment" in cls:
            name = el.find(class_="ts-name")
            ts = el.find(class_="ts-timestamp")
            tx = el.find(class_="ts-text")
            name = name.get_text(strip=True) if name else ""
            ts = ts.get_text(strip=True) if ts else ""
            tx = tx.get_text(" ", strip=True) if tx else ""
            if tx:
                lines.append(("seg", name, ts, tx))
    spk = list(dict.fromkeys(ln[1] for ln in lines if ln[0] == "seg" and ln[1] and ln[1] not in ("Lex Fridman", "Lex")))
    if spk and guest.lower() not in {s.lower() for s in spk}:  # panel episode or no "GUEST:" prefix: the speakers are the guests
        guest, subj = ", ".join(spk), f"{guest}: {subj}" if guest else subj
    body = []
    for ln in lines:
        if ln[0] == "chapter":
            body.append(f"\n## {ln[1]}\n")
        else:
            _, name, ts, tx = ln
            ts = ts if ts.startswith("(") else f"({ts})"  # .ts-timestamp already has parens
            body.append(f"{name} {ts} {tx}\n")
    return dict(num=num, guest=guest or slug_to_name(slug), title=subj,
                yt_url=yt_url, date=date, slug=slug, source="official",
                body="\n".join(body))


def parse_youtube_fallback(slug, ytid):
    """Fetch episode page for metadata, YouTube captions (via ytid) for body."""
    from youtube_transcript_api import YouTubeTranscriptApi
    r = fetch(BASE + slug)
    soup = BeautifulSoup(r.text, "lxml")
    num, guest, subj = _meta_from_title(soup.title.string if soup.title else "")
    date = _date_from(soup)
    if not ytid:
        _, ytid = _youtube_from(r.text)
    if not ytid:
        raise RuntimeError("no youtube id available")
    yt_url = f"https://youtube.com/watch?v={ytid}"
    segs = list(YouTubeTranscriptApi().fetch(ytid))
    # group captions into ~30s paragraphs, each prefixed with a timestamp
    body, buf, para_start = [], [], None
    for s in segs:
        if para_start is None:
            para_start = s.start
        buf.append(s.text.replace("\n", " ").strip())
        if s.start - para_start >= 30:
            body.append(f"({hms(para_start)}) " + " ".join(buf))
            buf, para_start = [], None
    if buf:
        body.append(f"({hms(para_start or 0)}) " + " ".join(buf))
    return dict(num=num, guest=guest or slug_to_name(slug), title=subj,
                yt_url=yt_url, date=date, slug=slug, source="youtube-captions",
                body="\n\n".join(body))


def render_md(m):
    title = m["title"] or ""
    ep = f"#{m['num']}" if m["num"] else "#?"
    fm = [
        "---",
        f"episode: {m['num'] if m['num'] else ''}",
        f'guest: "{m["guest"]}"',
        f'title: "{title.replace(chr(34), chr(39))}"',
        f"date: {m['date']}",
        f"youtube: {m['yt_url']}",
        f"source: {m['source']}",
        "tags: [podcast, lex-fridman]",
        "---",
        "",
        f"# {ep} – {m['guest']}: {title}".rstrip(": "),
        "",
    ]
    if m["source"] == "youtube-captions":
        fm.append("> Source: YouTube auto-captions (no speaker labels).\n")
    links = [
        "",
        "---",
        f"- YouTube: {m['yt_url']}",
        f"- Episode page: {BASE}{m['slug']}/",
    ]
    if m["source"] == "official":
        links.append(f"- Transcript: {m.get('tr_url') or BASE + m['slug'] + '-transcript'}")
    return "\n".join(fm) + "\n" + m["body"] + "\n" + "\n".join(links) + "\n"


def make_filename(m):
    ep = f"{m['num']:03d}" if m["num"] else "000"
    guest = sanitize(m["guest"])[:40]
    subj = sanitize(m["title"])
    subj = " ".join(subj.split()[:6]).rstrip(",;:.- ")  # short: first ~6 words
    base = f"{ep} - {guest} - {subj}".strip(" -")
    return base[:120] + ".md"


def load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default
    return default


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--update", action="store_true", help="alias; incremental by default")
    ap.add_argument("--force", action="store_true", help="re-fetch already-saved")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only", nargs="*", default=None)
    args = ap.parse_args()

    manifest = load_json(MANIFEST, {})
    errors = load_json(ERRORS, {})
    os.makedirs(OUT_DIR, exist_ok=True)

    eps = enumerate_episodes()
    if args.only:
        want = set(args.only)
        eps = [e for e in eps if e["slug"] in want]
        # allow slugs not on the index page (manual override -> assume fallback)
        for s in args.only:
            if not any(e["slug"] == s for e in eps):
                eps.append(dict(slug=s, ytid=None, transcript=None))
    else:
        n_tr = sum(1 for e in eps if e["transcript"])
        print(f"Enumerated {len(eps)} episodes; {n_tr} have official transcripts.")

    stats = dict(official=0, fallback=0, skipped=0, failed=0)
    done = 0
    consecutive_blocked = 0
    for ep in eps:
        slug = ep["slug"]
        if not args.force and slug in manifest and \
                os.path.exists(os.path.join(OUT_DIR, manifest[slug])):
            stats["skipped"] += 1
            continue
        if args.limit and done >= args.limit:
            break
        try:
            if ep["transcript"]:
                r = fetch(ep["transcript"])
                m = parse_transcript(r.text, slug)
                m["tr_url"] = ep["transcript"]
                stats["official"] += 1
            else:
                m = parse_youtube_fallback(slug, ep["ytid"])
                stats["fallback"] += 1
            fn = make_filename(m)
            with open(os.path.join(OUT_DIR, fn), "w", encoding="utf-8") as f:
                f.write(render_md(m))
            manifest[slug] = fn
            errors.pop(slug, None)
            done += 1
            consecutive_blocked = 0
            print(f"  [{m['source'][:4]}] #{m['num']} {slug} -> {fn}")
        except Exception as e:
            stats["failed"] += 1
            errors[slug] = f"{type(e).__name__}: {e}"
            print(f"  [FAIL] {slug}: {e}", file=sys.stderr)
            if type(e).__name__ == "IpBlocked":
                consecutive_blocked += 1
                if consecutive_blocked >= 5:
                    print("\nYouTube is rate-limiting this IP (5 consecutive "
                          "IpBlocked errors). Stopping early instead of "
                          "burning through the rest of the queue - they'd "
                          "all fail the same way. Wait a while (hours) and "
                          "re-run `python scrape_lex.py`; it will only retry "
                          "what's still missing.", file=sys.stderr)
                    break
            else:
                consecutive_blocked = 0
        finally:
            with open(MANIFEST, "w", encoding="utf-8") as f:
                json.dump(manifest, f, indent=2, ensure_ascii=False)
            with open(ERRORS, "w", encoding="utf-8") as f:
                json.dump(errors, f, indent=2, ensure_ascii=False)
            time.sleep(SLEEP)

    print("\nSummary:", stats, f"(total saved: {len(manifest)})")


if __name__ == "__main__":
    main()
