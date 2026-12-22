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
import base64, hashlib, os, re, shutil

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


def hosted(html):
    """static/index.html as the hosted page: the playground, the visit counters
    and a Content Security Policy. The page's own script is allowed by hash, so
    script injected as markup does not run. The policy sits before the first
    script because a <meta> policy only covers what follows it."""
    scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
    hashes = " ".join(f"'sha256-{base64.b64encode(hashlib.sha256(x.encode()).digest()).decode()}'" for x in scripts)
    csp = "; ".join((
        "default-src 'self'",
        f"script-src 'self' {hashes} https://static.cloudflareinsights.com/beacon.min.js https://cloud.umami.is/script.js",
        "style-src 'self' 'unsafe-inline'",           # the page sets style attributes
        "img-src 'self' data:",                       # data: is the favicon
        "connect-src 'self' https://cloudflareinsights.com https://gateway.umami.is",
        "object-src 'none'", "base-uri 'none'", "form-action 'self'"))
    charset = '<meta charset="utf-8">'
    html = html.replace(charset, f'{charset}\n<meta http-equiv="Content-Security-Policy" content="{csp}">\n'
                                 '<script src="playground.js"></script>', 1)
    return html.replace("</body>", VISITS + "</body>", 1)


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
    open(os.path.join(OUT, "index.html"), "w", encoding="utf-8").write(hosted(html))
    shutil.copy(os.path.join(HERE, "playground.js"), OUT)
    open(os.path.join(OUT, ".nojekyll"), "w").close()
    print(f"Playground built in {OUT}. Data snapshot refreshed in data/.")
