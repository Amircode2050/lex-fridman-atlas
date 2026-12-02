#!/usr/bin/env python3
"""
build_site.py - build the browser-only playground in docs/ (served by GitHub Pages).

    python build_site.py      (after update.py)

Copies the page from static/, the graph, the map and the chapter headings,
and adds playground.js, which answers the page's questions in the browser
with a keyword search over titles, guests and chapter headings. It also
refreshes data/, the snapshot the repository and the Windows app ship.
No transcript text is ever copied: graph.json, map.json and chapters.json
hold labels, titles, positions and headings only.
"""
import os, shutil

from corpus import find

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "docs")
DATA = ("graph.json", "map.json", "chapters.json")
# Visit counts for the hosted playground only (cookie-free); the app on your machine sends nothing.
VISITS = (
    '<script defer src="https://static.cloudflareinsights.com/beacon.min.js" '
    'data-cf-beacon=\'{"token": "0fef29760047458b9fe12c023ad04f68"}\'></script>\n'
    '<script defer src="https://cloud.umami.is/script.js" '
    'data-website-id="1b4e89b7-f12b-4b02-b017-5a292566b1e2"></script>\n'
)

if __name__ == "__main__":
    src = {n: find(n) for n in DATA}
    missing = [n for n, p in src.items() if not p]
    if missing:
        raise SystemExit(f"Missing {', '.join(missing)}: run update.py first.")
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(os.path.join(HERE, "static"), os.path.join(OUT, "static"))
    os.makedirs(os.path.join(OUT, "data"))
    os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
    for n, p in src.items():
        shutil.copy(p, os.path.join(OUT, "data", n))
        if os.path.abspath(p) != os.path.abspath(os.path.join(HERE, "data", n)):
            shutil.copy(p, os.path.join(HERE, "data", n))
    html = open(os.path.join(HERE, "static", "index.html"), encoding="utf-8").read()
    html = html.replace("<head>", '<head>\n<script src="playground.js"></script>', 1)
    html = html.replace("</body>", VISITS + "</body>", 1)
    open(os.path.join(OUT, "index.html"), "w", encoding="utf-8").write(html)
    shutil.copy(os.path.join(HERE, "playground.js"), OUT)
    open(os.path.join(OUT, ".nojekyll"), "w").close()
    print(f"Playground built in {OUT}. Data snapshot refreshed in data/.")
