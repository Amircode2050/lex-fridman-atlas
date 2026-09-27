#!/usr/bin/env python3
"""
make_banner.py - render the repository banner.

The constellation is not decoration: it is a spring layout of the real
knowledge graph in data/graph.json - actual topic clusters, actual
episode-to-episode similarity edges. Re-running after the graph changes
redraws it truthfully.

    python assets/make_banner.py

Outputs (assets/):
    banner.png          1280x400  - top of README
    social-preview.png  1280x640  - GitHub repo Settings > Social preview
"""
import json, os, random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
GRAPH = os.path.join(REPO, "data", "graph.json")

BG      = (7, 7, 11)
CYAN    = (34, 211, 238)
MAGENTA = (192, 38, 211)
WHITE   = (237, 242, 247)
MUTED   = (125, 133, 150)

# Font candidates per weight, most-preferred first. Pillow resolves a bare
# filename against the system font path, so these work on Windows, macOS and
# Linux without hardcoding a directory - and the banner renders on whichever
# machine regenerates it rather than only on the one it was first drawn on.
F_BOLD  = ["segoeuib.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf", "Helvetica.ttc"]
F_REG   = ["segoeui.ttf", "Arial.ttf", "DejaVuSans.ttf", "Helvetica.ttc"]
F_LIGHT = ["segoeuil.ttf", "Arial.ttf", "DejaVuSans.ttf", "Helvetica.ttc"]
F_MONO  = ["consolab.ttf", "Menlo.ttc", "DejaVuSansMono-Bold.ttf", "Courier New.ttf"]


def font(candidates, size):
    for name in candidates if isinstance(candidates, list) else [candidates]:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    print(f"  no preferred font found for {size}px - using Pillow's default")
    return ImageFont.load_default()


def layout_graph(seed=7, n_eps=150):
    """Spring layout over topics + a sample of episodes from the real graph."""
    import networkx as nx
    g = json.load(open(GRAPH, encoding="utf-8"))
    topics = [n["id"] for n in g["nodes"] if n["type"] == "topic"]
    eps = [n["id"] for n in g["nodes"] if n["type"] == "episode"]
    random.seed(seed)
    eps = random.sample(eps, min(n_eps, len(eps)))
    keep = set(topics) | set(eps)

    G = nx.Graph()
    G.add_nodes_from(keep)
    for e in g["edges"]:
        if e["source"] in keep and e["target"] in keep and \
                e["type"] in ("covers", "similar_to"):
            G.add_edge(e["source"], e["target"],
                       weight=float(e.get("weight", 1.0)))
    G.remove_nodes_from([n for n in list(G) if G.degree(n) == 0])
    pos = nx.spring_layout(G, seed=seed, k=0.55, iterations=90)
    return G, pos, set(topics)


def fit(pos, box):
    """Normalise layout coordinates into a pixel box."""
    x0, y0, x1, y1 = box
    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    ax, bx, ay, by = min(xs), max(xs), min(ys), max(ys)
    sx = (x1 - x0) / (bx - ax or 1)
    sy = (y1 - y0) / (by - ay or 1)
    return {n: (x0 + (p[0] - ax) * sx, y0 + (p[1] - ay) * sy)
            for n, p in pos.items()}


def glow(layer, radius, gain=1.0):
    """Blur a layer for bloom. Composite it with `emit`, never with blend."""
    b = layer.filter(ImageFilter.GaussianBlur(radius))
    if gain != 1.0:
        b = Image.eval(b, lambda v: min(255, int(v * gain)))
    return b


def emit(base, layer, bloom=0, gain=1.0):
    """Add a light-emitting layer onto the base.

    Neon is emitted light, so it composites additively. Alpha-blending it
    (Image.blend) pulls the result back toward the background and cancels
    exactly the effect we want.
    """
    out = base
    if bloom:
        out = ImageChops.screen(out, glow(layer, bloom, gain))
    return ImageChops.screen(out, layer)


def radial(size, center, radius, color, strength):
    """Soft radial wash, drawn small then upscaled - cheap and smooth."""
    w, h = size
    s = 6
    small = Image.new("RGB", (w // s, h // s), (0, 0, 0))
    d = ImageDraw.Draw(small)
    cx, cy, r = center[0] / s, center[1] / s, radius / s
    steps = 42
    for i in range(steps, 0, -1):
        t = i / steps
        rr = r * t
        a = int(255 * strength * (1 - t) ** 2.2)
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr],
                  fill=(color[0] * a // 255, color[1] * a // 255, color[2] * a // 255))
    return small.resize((w, h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(18))


def build(W, H, out, tall):
    img = Image.new("RGB", (W, H), BG)

    # ---- atmosphere: two washes, added as light
    img = emit(img, radial((W, H), (W * 0.70, H * 0.26), W * 0.60, CYAN, 0.30))
    img = emit(img, radial((W, H), (W * 0.96, H * 0.90), W * 0.46, MAGENTA, 0.26))

    # ---- grid
    grid = Image.new("RGB", (W, H), (0, 0, 0))
    gd = ImageDraw.Draw(grid)
    step = 44
    for x in range(0, W, step):
        gd.line([(x, 0), (x, H)], fill=(13, 17, 26), width=1)
    for y in range(0, H, step):
        gd.line([(0, y), (W, y)], fill=(13, 17, 26), width=1)
    img = emit(img, grid)

    # ---- the real graph
    G, pos, topics = layout_graph()
    gx0 = W * (0.30 if not tall else 0.20)
    gy0 = H * (0.06 if not tall else 0.30)
    P = fit(pos, (gx0, gy0, W * 1.02, H * 0.99))

    # edges first, so nodes sit on top of their own connections
    edges = Image.new("RGB", (W, H), (0, 0, 0))
    ed = ImageDraw.Draw(edges)
    for a, b, data in G.edges(data=True):
        if a not in P or b not in P:
            continue
        x1, y1 = P[a]; x2, y2 = P[b]
        t = max(0.0, min(1.0, ((x1 + x2) / 2 / W - 0.18) / 0.82))  # fade toward type
        k = (0.30 + 0.70 * data.get("weight", 0.5)) * (t ** 0.8)
        ed.line([x1, y1, x2, y2],
                fill=(int(24 * k), int(108 * k), int(126 * k)), width=1)
    img = emit(img, edges, bloom=4, gain=0.9)

    nodes = Image.new("RGB", (W, H), (0, 0, 0))
    nd = ImageDraw.Draw(nodes)
    for n, (x, y) in P.items():
        t = max(0.0, min(1.0, (x / W - 0.18) / 0.82))
        if n in topics:
            r, c, k = 4.6, (MAGENTA if hash(n) % 5 == 0 else CYAN), 0.55 + 0.45 * t
        else:
            r, c, k = 1.9, CYAN, 0.22 + 0.48 * t
        nd.ellipse([x - r, y - r, x + r, y + r],
                   fill=(int(c[0] * k), int(c[1] * k), int(c[2] * k)))
    img = emit(img, nodes, bloom=8, gain=1.15)

    # ---- scrim so type keeps contrast over the constellation
    scrim = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(scrim)
    edge = int(W * (0.62 if not tall else 0.72))
    for x in range(edge):
        sd.line([(x, 0), (x, H)], fill=int(232 * (1 - x / edge) ** 1.35))
    img = Image.composite(Image.new("RGB", (W, H), BG), img, scrim)

    d = ImageDraw.Draw(img)
    L = int(W * 0.055)

    if not tall:
        f_title, f_tag, f_stat, f_micro, f_eyebrow = (
            font(F_BOLD, 56), font(F_LIGHT, 22), font(F_MONO, 16),
            font(F_REG, 14), font(F_MONO, 14))
        y = int(H * 0.10)
    else:
        f_title, f_tag, f_stat, f_micro, f_eyebrow = (
            font(F_BOLD, 74), font(F_LIGHT, 29), font(F_MONO, 19),
            font(F_REG, 16), font(F_MONO, 16))
        y = int(H * 0.17)

    # eyebrow
    d.text((L, y), "K N O W L E D G E   G R A P H", font=f_eyebrow, fill=CYAN)
    y += int(f_eyebrow.size * 2.2)

    # title, with its own bloom added as light
    tl = Image.new("RGB", (W, H), (0, 0, 0))
    td = ImageDraw.Draw(tl)
    y2 = y + int(f_title.size * 1.06)
    td.text((L, y), "LEX FRIDMAN", font=f_title, fill=(46, 120, 140))
    td.text((L, y2), "PODCAST ATLAS", font=f_title, fill=(46, 120, 140))
    img = ImageChops.screen(img, glow(tl, 20, 1.0))
    d = ImageDraw.Draw(img)
    d.text((L, y), "LEX FRIDMAN", font=f_title, fill=WHITE)
    d.text((L, y2), "PODCAST ATLAS", font=f_title, fill=WHITE)

    # accent rule
    ry = y2 + int(f_title.size * 1.30)
    d.line([(L, ry), (L + 74, ry)], fill=CYAN, width=3)
    d.line([(L + 80, ry), (L + 104, ry)], fill=MAGENTA, width=3)

    # tagline
    ty = ry + int(f_tag.size * 0.95)
    d.text((L, ty), "Ask the Lex Fridman Podcast anything.", font=f_tag, fill=(198, 207, 222))
    ty += int(f_tag.size * 1.40)
    d.text((L, ty), "Runs entirely on your machine.", font=f_tag, fill=MUTED)

    # stats
    sy = ty + int(f_tag.size * 1.95)
    st = json.load(open(GRAPH, encoding="utf-8"))["stats"]  # never hard-code: it drifts
    parts = [(f"{st['episodes']:,}", "EPISODES"), (f"{st['chunks']:,}", "PASSAGES"),
             (f"{st['topics']:,}", "TOPICS")]
    x = L
    for i, (num, lab) in enumerate(parts):
        d.text((x, sy), num, font=f_stat, fill=CYAN)
        nw = d.textlength(num, font=f_stat)
        d.text((x + nw + 7, sy + 1), lab, font=f_micro, fill=MUTED)
        x += nw + 7 + d.textlength(lab, font=f_micro) + 26
        if i < len(parts) - 1:
            d.text((x - 17, sy), "·", font=f_stat, fill=(60, 68, 84))

    # microline
    my = sy + int(f_stat.size * 2.3)
    d.text((L, my), "MIT licensed   ·   no API key   ·   no telemetry",
           font=f_micro, fill=(96, 104, 120))

    img.save(out, "PNG", optimize=True)
    print(f"  {os.path.basename(out):22s} {W}x{H}  {os.path.getsize(out)/1024:6.0f} KB")


if __name__ == "__main__":
    print("Rendering banners from the live knowledge graph:")
    build(1280, 400, os.path.join(HERE, "banner.png"), tall=False)
    build(1280, 640, os.path.join(HERE, "social-preview.png"), tall=True)
