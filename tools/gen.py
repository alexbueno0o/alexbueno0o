"""Profile README asset generator.

Produces every SVG used by the profile README in a dark and a light variant.
Fonts are subset and embedded (WOFF2) and text is laid out with real font
metrics. The hero renders the name as a field of data points that converge
out of noise.

    npm install && pip install fonttools brotli pillow && python3 gen.py
"""
import base64
import io
import math
import os
import random
import re

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("OUT_DIR", os.path.join(HERE, "..", "assets"))
FONT_DIR = os.environ.get("FONT_DIR", os.path.join(HERE, "node_modules", "@fontsource"))
os.makedirs(OUT, exist_ok=True)
W = 880

THEMES = {
    "dark": dict(tile="#0E1014", tile2="#14171D", border="#23272F", ink="#F2F0EA", body="#B6BAC2",
                 muted="#7D828C", faint="#454A53", accent="#2CC9A4", glow="#2CC9A4", glow_op=".09"),
    "light": dict(tile="#FAFBFB", tile2="#F0F4F3", border="#DFE5E3", ink="#141414", body="#3E4148",
                  muted="#6E717A", faint="#BDBFC4", accent="#0E8F74", glow="#2CC9A4", glow_op=".12"),
}

# ─────────────────────────────── typography ───────────────────────────────
FONTS = {
    "serif-i": ("instrument-serif/files/instrument-serif-latin-400-italic.woff2", "IS", 400, "italic"),
    "sans": ("inter/files/inter-latin-400-normal.woff2", "IN", 400, "normal"),
    "sans-m": ("inter/files/inter-latin-500-normal.woff2", "IN", 500, "normal"),
    "sans-b": ("inter/files/inter-latin-600-normal.woff2", "IN", 600, "normal"),
    "mono": ("jetbrains-mono/files/jetbrains-mono-latin-400-normal.woff2", "JB", 400, "normal"),
}
CHARS = "".join(chr(c) for c in range(32, 127)) + "áéíóúàèòÁÉÍÓÚñÑüïç·–’→↗€"
_tt, _b64 = {}, {}


def _font(key):
    if key not in _tt:
        path = os.path.join(FONT_DIR, FONTS[key][0])
        f = TTFont(path)
        o = Options(); o.flavor = "woff2"; o.layout_features = ["kern", "liga"]
        s = Subsetter(o); s.populate(text=CHARS); s.subset(f)
        buf = io.BytesIO(); f.flavor = "woff2"; f.save(buf)
        _b64[key] = base64.b64encode(buf.getvalue()).decode()
        _tt[key] = TTFont(path)
    return _tt[key]


def measure(text, key, size, ls=0.0):
    f = _font(key)
    cmap, hm, upm = f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm
    return sum(hm[cmap.get(ord(c), cmap[63])][0] for c in text) * size / upm + ls * len(text)


def wrap(text, key, size, maxw):
    out, cur = [], ""
    for w_ in text.split():
        nxt = (cur + " " + w_).strip()
        if measure(nxt, key, size) <= maxw:
            cur = nxt
        else:
            out.append(cur); cur = w_
    return out + [cur]


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def T(x, y, s, key, size, fill, anchor="start", ls=0, op=None):
    fam, wt, st = FONTS[key][1:]
    a = f' text-anchor="{anchor}"' if anchor != "start" else ""
    l = f' letter-spacing="{ls}"' if ls else ""
    o = f' opacity="{op}"' if op else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{fam}" font-weight="{wt}" font-style="{st}" '
            f'font-size="{size}" fill="{fill}"{a}{l}{o} xml:space="preserve">{esc(s)}</text>')


def rich(x, y, parts, size, t, anchor="start"):
    """Inline mix of sans and serif-italic accent words: parts = [(text, 'sans'|'accent'), ...]."""
    total = sum(measure(p, "sans-b" if k == "sans" else "serif-i", size * (1 if k == "sans" else 1.12)) for p, k in parts)
    if anchor == "middle":
        x -= total / 2
    out = []
    for p, k in parts:
        if k == "sans":
            out.append(T(x, y, p, "sans-b", size, t["ink"], ls=-0.4))
            x += measure(p, "sans-b", size) - 0.4 * len(p)
        else:
            out.append(T(x, y, p, "serif-i", size * 1.12, t["accent"]))
            x += measure(p, "serif-i", size * 1.12)
    return "".join(out)


def doc(h, body, t, title, defs=""):
    used = [k for k in FONTS if f'font-family="{FONTS[k][1]}" font-weight="{FONTS[k][2]}" font-style="{FONTS[k][3]}"' in body]
    faces = "".join(f"@font-face{{font-family:{FONTS[k][1]};font-weight:{FONTS[k][2]};font-style:{FONTS[k][3]};"
                    f"src:url(data:font/woff2;base64,{(_font(k), _b64[k])[1]}) format('woff2')}}" for k in used)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" role="img" fill="none">'
            f'<title>{esc(title)}</title><style>{faces}</style><defs>{defs}</defs>{body}</svg>')


def tile(x, y, w, h, t, gid, glow_at=(0.15, 0.0)):
    """Rounded card with a soft light source; returns (defs, body)."""
    d = (f'<radialGradient id="{gid}" cx="{glow_at[0]}" cy="{glow_at[1]}" r="0.9">'
         f'<stop offset="0" stop-color="{t["glow"]}" stop-opacity="{t["glow_op"]}"/>'
         f'<stop offset="1" stop-color="{t["glow"]}" stop-opacity="0"/></radialGradient>')
    b = (f'<rect x="{x+.5}" y="{y+.5}" width="{w-1}" height="{h-1}" rx="18" fill="{t["tile"]}"/>'
         f'<rect x="{x+.5}" y="{y+.5}" width="{w-1}" height="{h-1}" rx="18" fill="url(#{gid})"/>'
         f'<rect x="{x+.5}" y="{y+.5}" width="{w-1}" height="{h-1}" rx="18" stroke="{t["border"]}"/>')
    return d, b


def kicker(x, y, s, t, color=None):
    return T(x, y, s.upper(), "mono", 10, color or t["muted"], ls=1.8)


def pulse(cx, cy, t, r=3.5, color=None):
    c = color or t["accent"]
    return (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{c}"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" stroke="{c}"><animate attributeName="r" values="{r};{r*3.4}" dur="2.2s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values=".9;0" dur="2.2s" repeatCount="indefinite"/></circle>')


# ═══════════════════════════════════ HERO ═══════════════════════════════════
def name_points(step=5):
    """Rasterise the name and sample a regular grid of points inside the glyphs."""
    Wc, Hc = 820, 220
    img = Image.new("L", (Wc, Hc), 0)
    dr = ImageDraw.Draw(img)
    ttf = os.path.join(HERE, "inter700.ttf")
    if not os.path.exists(ttf):
        f = TTFont(os.path.join(FONT_DIR, "inter/files/inter-latin-700-normal.woff2")); f.flavor = None; f.save(ttf)
    big = ImageFont.truetype(ttf, 96)
    dr.text((0, -4), "Alejandro", font=big, fill=255)
    dr.text((0, 100), "Bueno González", font=big, fill=255)
    pts = []
    for y in range(0, Hc, step):
        for x in range(0, Wc, step):
            if img.getpixel((x, y)) > 140:
                pts.append((x, y))
    return pts


def hero(t):
    H = 430
    rnd = random.Random(11)
    defs, body = tile(0, 0, W, H, t, "hg", (0.85, 0.0))
    defs += (f'<linearGradient id="shine" gradientUnits="userSpaceOnUse" x1="-260" y1="0" x2="0" y2="0">'
             f'<stop offset="0" stop-color="{t["ink"]}"/><stop offset=".5" stop-color="{t["accent"]}"/>'
             f'<stop offset="1" stop-color="{t["ink"]}"/>'
             f'<animateTransform attributeName="gradientTransform" type="translate" values="-100 0;1300 0;1300 0" '
             f'keyTimes="0;.55;1" dur="7s" begin="3.2s" repeatCount="indefinite"/></linearGradient>')
    b = [body]
    # running head
    b.append(kicker(36, 44, "Portfolio", t) + kicker(W / 2, 44, "Data Engineering  ·  Data Science  ·  AI", t).replace("<text ", '<text text-anchor="middle" ', 1))
    b.append(f'<g>{pulse(round(W - 36 - measure("BUILDING", "mono", 10, 1.8) - 12), 40, t, 3)}</g>' + kicker(W - 36, 44, "Building", t, t["ink"]).replace("<text ", '<text text-anchor="end" ', 1))
    b.append(f'<path d="M36 62H{W-36}" stroke="{t["border"]}"/>')

    # noise to signal
    ox, oy = 36, 92
    pts = name_points()
    dots = []
    for (x, y) in pts:
        tx, ty = ox + x, oy + y
        sx, sy = rnd.uniform(20, W - 20), rnd.uniform(80, 330)
        dx, dy = sx - tx, sy - ty
        delay = 0.25 + x / 820 * 1.1 + rnd.uniform(0, .35)
        dots.append(f'<circle cx="{tx}" cy="{ty}" r="1.75" transform="translate({dx:.0f} {dy:.0f})">'
                    f'<animateTransform attributeName="transform" type="translate" values="{dx:.0f} {dy:.0f};0 0" keyTimes="0;1" '
                    f'dur="1.7s" begin="{delay:.2f}s" fill="freeze" calcMode="spline" keySplines=".16 .8 .2 1"/></circle>')
    # residual noise that stays in the background
    for _ in range(70):
        x, y = rnd.uniform(36, W - 36), rnd.uniform(80, 330)
        dots.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="1.2" fill="{t["faint"]}" opacity=".5"/>')
    b.append(f'<g fill="url(#shine)">{"".join(dots)}</g>')

    # positioning line
    y = 362
    b.append(f'<path d="M36 {y-22}H{W-36}" stroke="{t["border"]}"/>')
    b.append(T(36, y + 6, "Data Engineer", "sans-b", 17, t["ink"]))
    x = 36 + measure("Data Engineer", "sans-b", 17) + 10
    b.append(T(x, y + 6, "turning legacy data into reliable pipelines, models and products.", "sans", 17, t["muted"]))
    b.append(kicker(36, y + 40, f"Fig. 00  ·  {len(pts):,} points converging from noise into signal", t, t["faint"]))
    b.append(kicker(W - 36, y + 40, "Valencia, ES", t, t["faint"]).replace("<text ", '<text text-anchor="end" ', 1))
    return doc(H, "".join(b), t, "Alejandro Bueno González. Data Engineer turning legacy data into reliable pipelines, models and products.", defs)


# ═══════════════════════════════════ SECTION HEADER ═══════════════════════════════════
def section(num, kick, parts, t, sub=""):
    H = 112 if sub else 92
    b = [kicker(4, 34, f"{num}  /  {kick}", t, t["accent"]), rich(4, 76, parts, 34, t)]
    if sub:
        b.append(T(4, 102, sub, "sans", 14, t["muted"]))
    return doc(H, "".join(b), t, f"{num} {kick}")


# ═══════════════════════════════════ OVERVIEW BENTO ═══════════════════════════════════
IBERIA = [(-5.6, 36.0), (-6.3, 36.5), (-7.4, 37.2), (-8.9, 37.0), (-8.8, 38.5), (-9.5, 38.75), (-9.4, 39.4),
          (-8.9, 40.2), (-8.7, 41.2), (-8.9, 42.1), (-9.3, 42.9), (-8.3, 43.5), (-7.0, 43.65), (-5.8, 43.6),
          (-4.0, 43.45), (-3.0, 43.4), (-1.8, 43.4), (-1.0, 43.05), (0.7, 42.8), (1.7, 42.5), (3.2, 42.4),
          (3.2, 41.9), (2.2, 41.4), (1.0, 41.05), (0.7, 40.6), (0.0, 40.0), (-0.3, 39.45), (0.2, 38.8),
          (-0.5, 38.3), (-0.8, 37.6), (-1.6, 37.0), (-2.1, 36.7), (-3.0, 36.75), (-4.4, 36.7), (-5.3, 36.2)]
MALLORCA = [(2.35, 39.55), (2.95, 39.95), (3.45, 39.75), (3.25, 39.3), (2.7, 39.45)]
IBIZA = [(1.2, 38.9), (1.6, 39.1), (1.6, 38.85), (1.35, 38.82)]


def inside(px, py, poly):
    c = False
    for i in range(len(poly)):
        x1, y1 = poly[i]; x2, y2 = poly[i - 1]
        if (y1 > py) != (y2 > py) and px < (x2 - x1) * (py - y1) / (y2 - y1) + x1:
            c = not c
    return c


def overview(t):
    H = 480
    defs, b = "", []
    # A: profile statement
    d, r = tile(0, 0, 560, 290, t, "ga", (0.0, 0.0)); defs += d; b.append(r)
    b.append(kicker(28, 40, "Profile", t))
    b.append(rich(28, 92, [("I make data ", "sans"), ("dependable", "accent"), (".", "sans")], 30, t))
    lines = wrap("Data Engineer with a Data Science degree. I design the pipelines, data models and internal "
                 "platforms a business runs on: modular, engine-agnostic and easy to maintain. Experience in "
                 "automotive and banking, on-premise and on AWS.", "sans", 14.5, 500)
    for i, ln in enumerate(lines):
        b.append(T(28, 132 + i * 23, ln, "sans", 14.5, t["body"]))
    b.append(f'<path d="M28 236H532" stroke="{t["border"]}"/>')
    for i, (k, v) in enumerate([("Sectors", "Automotive, Banking"), ("Cloud", "AWS"), ("Degree", "UPV")]):
        x = 28 + [0, 236, 360][i]
        b.append(kicker(x, 266, k, t, t["faint"]) + T(x + measure(k.upper(), "mono", 10, 1.8) + 10, 266, v, "sans-m", 13, t["ink"]))

    # B: dot map
    X0, Y0 = 576, 0
    d, r = tile(X0, Y0, 304, 290, t, "gb", (0.7, 0.2)); defs += d; b.append(r)
    b.append(kicker(X0 + 24, 40, "Based in", t))
    k, cosl = 21.0, math.cos(math.radians(40))
    mx = lambda lon: X0 + 34 + (lon + 9.6) * k * cosl
    my = lambda lat: 66 + (43.9 - lat) * k
    step = 6.4
    yy = 66.0
    while yy < 66 + 8.2 * k:
        xx = X0 + 30.0
        while xx < X0 + 290:
            lon = (xx - X0 - 34) / (k * cosl) - 9.6
            lat = 43.9 - (yy - 66) / k
            if inside(lon, lat, IBERIA) or inside(lon, lat, MALLORCA) or inside(lon, lat, IBIZA):
                b.append(f'<circle cx="{xx:.1f}" cy="{yy:.1f}" r="1.5" fill="{t["muted"]}" opacity=".55"/>')
            xx += step
        yy += step
    vx, vy = mx(-0.38), my(39.47)
    b.append(f'<path d="M{vx:.1f} {vy:.1f}L{vx+26:.1f} {vy+30:.1f}H{X0+282}" stroke="{t["accent"]}" stroke-width="1" opacity=".8"/>')
    b.append(pulse(round(vx, 1), round(vy, 1), t, 3.5))
    b.append(T(X0 + 282, vy + 48, "Valencia", "sans-b", 15, t["ink"], anchor="end"))
    b.append(T(X0 + 282, vy + 66, "39.47° N  0.38° W", "mono", 10, t["muted"], anchor="end"))

    # C: availability
    Y = 306
    d, r = tile(0, Y, 284, 174, t, "gc", (0.0, 1.0)); defs += d; b.append(r)
    b.append(kicker(24, Y + 38, "Approach", t))
    b.append(pulse(30, Y + 78, t, 4, "#3FB27F"))
    b.append(T(48, Y + 84, "Built like a factory", "sans-b", 17, t["ink"]))
    for i, ln in enumerate(["Reusable frameworks that run on", "any SQL engine and scale."]):
        b.append(T(24, Y + 118 + i * 21, ln, "sans", 13.5, t["body"]))

    # D: craft (animated mini pipeline)
    d, r = tile(298, Y, 284, 174, t, "gd", (0.5, 0.0)); defs += d; b.append(r)
    b.append(kicker(322, Y + 38, "How I work", t))
    nodes = [(338, "Extract"), (440, "Validate"), (542, "Load")]
    py = Y + 86
    b.append(f'<path id="pp" d="M{nodes[0][0]} {py}H{nodes[-1][0]}" stroke="{t["border"]}" stroke-width="1.5"/>')
    for i in range(3):
        b.append(f'<circle r="2.6" fill="{t["accent"]}"><animateMotion dur="3s" begin="{-i}s" repeatCount="indefinite" path="M{nodes[0][0]} {py}H{nodes[-1][0]}"/>'
                 f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.1;.9;1" dur="3s" begin="{-i}s" repeatCount="indefinite"/></circle>')
    for x, lab in nodes:
        b.append(f'<circle cx="{x}" cy="{py}" r="7" fill="{t["tile"]}" stroke="{t["ink"]}" stroke-width="1.3"/>'
                 + T(x, py + 28, lab, "mono", 10, t["muted"], anchor="middle"))
    b.append(T(322, Y + 150, "Every load validated and audited.", "sans", 13, t["body"]))

    # E: languages
    d, r = tile(596, Y, 284, 174, t, "ge", (1.0, 1.0)); defs += d; b.append(r)
    b.append(kicker(620, Y + 38, "Languages", t))
    for i, (code, lvl) in enumerate([("ES", "Native"), ("VA", "Native"), ("EN", "Professional")]):
        x = 620 + i * 84
        b.append(T(x, Y + 104, code, "serif-i", 44, t["ink"]))
        b.append(T(x + 2, Y + 132, lvl, "mono", 10, t["muted"]))
    return doc(H, "".join(b), t, "Profile overview: Data Engineer at FORVIA, based in Valencia, open to Data Engineering roles. Spanish and Valencian native, English professional.", defs)


# ═══════════════════════════════════ PROJECT CARDS ═══════════════════════════════════
CW, CH = 430, 336          # two cards per row in the README
VW, VH = CW - 48, 170      # visual band, local coordinates


def card(t, gid, idx, name, kind, desc, stack, status, visual):
    assert measure(desc, "sans", 14) <= VW, f"{name}: description too long"
    defs, body = tile(0, 0, CW, CH, t, gid, (0.5, 0.0))
    b = [body.replace(f'width="{W-1}"', f'width="{CW-1}"'),
         f'<rect x="24" y="24" width="{VW}" height="{VH}" rx="12" fill="{t["tile2"]}"/>',
         f'<g transform="translate(24 24)">{visual}</g>',
         kicker(24, 232, f"{idx}  ·  {kind}", t, t["accent"]),
         T(CW - 24, 232, status.upper(), "mono", 10, t["muted"], anchor="end", ls=1.6),
         T(24, 266, name, "sans-b", 24, t["ink"], ls=-0.4),
         T(24, 290, desc, "sans", 14, t["muted"]),
         T(24, 316, "  ·  ".join(stack), "mono", 11, t["body"])]
    return docw(CW, CH, "".join(b), t, f"{name}: {desc}", defs)


def docw(w, h, body, t, title, defs):
    return doc(h, body, t, title, defs).replace(f'width="{W}" height="{h}" viewBox="0 0 {W} {h}"', f'width="{w}" height="{h}" viewBox="0 0 {w} {h}"', 1)


def code(x, y, parts):
    """One line of code in mono: parts = [(text, colour), ...]."""
    out = []
    for p, c in parts:
        out.append(T(x, y, p, "mono", 9, c))
        x += measure(p, "mono", 9)
    return "".join(out)


def appear(at, dur=6):
    """Opacity animation: hidden until `at` (0-1 of the cycle), shown until the end."""
    return (f'<animate attributeName="opacity" values="0;0;1;1;0" keyTimes="0;{at:.2f};{at + .04:.2f};.9;1" '
            f'dur="{dur}s" repeatCount="indefinite"/>')


def v_keel(t):
    ink, mut, acc = t["ink"], t["muted"], t["accent"]
    lines = [[("Table", ink), ('("campaigns", [', mut)],
             [("  ", mut), ("text", acc), ('("name", unique=True),', mut)],
             [("  ", mut), ("ref", acc), ('("release_id"),', mut)],
             [("  ", mut), ("date", acc), ('("deadline"),', mut)],
             [("  ", mut), ("choice", acc), ('("status"),', mut)],
             [("])", ink)]]
    v = [T(18, 20, "TABLES.PY", "mono", 8.5, mut, ls=1.2), T(198, 20, "/T/CAMPAIGNS", "mono", 8.5, mut, ls=1.2)]
    for k, ln in enumerate(lines):
        v.append(f'<g opacity="0">{appear(k * .05)}{code(18, 40 + k * 18, ln)}</g>')
    v.append(f'<path d="M180 72l5 5-5 5" stroke="{acc}" stroke-width="1.4"/>')
    x0, y0, w, cols = 198, 30, 166, [(208, "NAME", 40), (258, "RELEASE", 34), (308, "DEADLINE", 30)]
    v.append(f'<rect x="{x0}" y="{y0}" width="{w}" height="102" rx="6" fill="{t["tile"]}" stroke="{t["border"]}"/>')
    for cx, lab, _ in cols:
        v.append(T(cx, y0 + 14, lab, "mono", 7, mut, ls=.8))
        v.append(f'<rect x="{cx}" y="{y0 + 21}" width="44" height="9" rx="2.5" stroke="{t["border"]}"/>')
    v.append(f'<path d="M{x0} {y0 + 36}H{x0 + w}" stroke="{t["border"]}"/>')
    for r in range(4):
        y = y0 + 44 + r * 15
        row = "".join(f'<rect x="{cx}" y="{y}" width="{bw - 6 * ((r + i) % 3)}" height="5" rx="2.5" '
                      f'fill="{acc if r == 1 and i == 0 else t["faint"]}"/>' for i, (cx, _, bw) in enumerate(cols))
        v.append(f'<g opacity="0">{appear(.34 + r * .06)}{row}</g>')
    v.append(T(VW / 2, 152, "screens  ·  row-level access  ·  audit  ·  any SQL engine", "mono", 9, mut, anchor="middle"))
    return "".join(v)


def v_ferry(t):
    mut, acc = t["muted"], t["accent"]
    v = [T(18, 22, "LEGACY.ACCDB", "mono", 8.5, mut, ls=1.2), T(VW - 18, 22, "POSTGRESQL", "mono", 8.5, mut, anchor="end", ls=1.2)]
    p = "M106 19H290"
    v.append(f'<path d="{p}" stroke="{t["border"]}" stroke-dasharray="2 4"/>'
             f'<circle r="2.4" fill="{acc}"><animateMotion dur="2.6s" repeatCount="indefinite" path="{p}"/></circle>')
    x0, w = 104, 196
    for i, (name, rows) in enumerate([("Customers", "1,204"), ("Voyages", "3,410"), ("Cargo", "12,880"), ("Invoices", "8,930")]):
        y = 52 + i * 24
        a, b = .06 + i * .17, .2 + i * .17
        v.append(T(18, y, name, "mono", 9.5, t["ink"]))
        v.append(f'<rect x="{x0}" y="{y - 6}" width="{w}" height="5" rx="2.5" fill="{t["border"]}"/>')
        v.append(f'<rect x="{x0}" y="{y - 6}" width="0" height="5" rx="2.5" fill="{acc}"><animate attributeName="width" '
                 f'values="0;0;{w};{w};0" keyTimes="0;{a:.2f};{b:.2f};.9;1" dur="6s" repeatCount="indefinite"/></rect>')
        v.append(T(VW - 18, y, rows, "mono", 9, mut, anchor="end"))
    v.append(T(VW / 2, 152, "capture  ·  check  ·  map  ·  order  ·  move", "mono", 9, mut, anchor="middle"))
    return "".join(v)


def v_maxi(t):
    """An orb that listens and a conversation: the instant route first, then the model with a tool."""
    acc, ink, mut = t["accent"], t["ink"], t["muted"]
    gid = "orb" + acc.lstrip("#")
    v = [f'<defs><radialGradient id="{gid}" cx="38%" cy="32%" r="70%"><stop offset="0" stop-color="#eafffa"/>'
         f'<stop offset=".45" stop-color="{acc}"/><stop offset="1" stop-color="{ink}" stop-opacity=".55"/></radialGradient></defs>',
         f'<circle cx="58" cy="64" r="40" stroke="{acc}" stroke-opacity=".35">'
         f'<animate attributeName="r" values="36;44;36" dur="2.4s" repeatCount="indefinite"/>'
         f'<animate attributeName="stroke-opacity" values=".45;0;.45" dur="2.4s" repeatCount="indefinite"/></circle>',
         f'<circle cx="58" cy="64" r="29" fill="url(#{gid})"><animate attributeName="r" values="28;30.5;28" dur="2.4s" '
         f'repeatCount="indefinite"/></circle>']
    for k in range(9):
        x, low, high = 34 + k * 6, 3 + (k % 3), 8 + (4 - abs(4 - k)) * 3
        v.append(f'<rect x="{x}" y="118" width="3" height="{low}" rx="1.5" fill="{acc}"><animate attributeName="height" '
                 f'values="{low};{high};{low}" dur="{0.7 + k % 4 * 0.15:.2f}s" repeatCount="indefinite"/>'
                 f'<animate attributeName="y" values="{124 - low / 2};{124 - high / 2};{124 - low / 2}" dur="{0.7 + k % 4 * 0.15:.2f}s" '
                 f'repeatCount="indefinite"/></rect>')
    lines = [(30, "mono", 9, mut, "→ I spent 12.50 on lunch", 0.05), (48, "sans", 12, ink, "Logged €12.50 for lunch.", 0.12),
             (62, "mono", 8, acc, "INSTANT · 4 MS · LOG_EXPENSE", 0.16), (88, "mono", 9, mut, "→ and in 10 years, saving 200 more?", 0.36),
             (106, "sans", 12, ink, "Most likely around €122,000.", 0.5), (120, "mono", 8, acc, "LOCAL MODEL · TOOL: PROJECTION", 0.54)]
    for y, font, size, colour, text, at in lines:
        v.append(f'<g opacity="0">{appear(at, 8)}{T(118, y, text, font, size, colour, ls=1 if size == 8 else 0)}</g>')
    v.append(T(VW / 2, 152, "voice  ·  local LLM  ·  tools  ·  memory  ·  evals", "mono", 9, mut, anchor="middle"))
    return "".join(v)


def v_amordoku(t):
    v, n, s = [], 6, 20
    x0, y0 = 24, 25
    marks = [(0, 1), (1, 4), (2, 2), (3, 5), (4, 0), (5, 3)]
    for i in range(n):
        for j in range(n):
            v.append(f'<rect x="{x0+j*s}" y="{y0+i*s}" width="{s}" height="{s}" stroke="{t["border"]}" fill="{t["tile"]}"/>')
    for k, (i, j) in enumerate(marks):
        v.append(f'<circle cx="{x0+j*s+s/2}" cy="{y0+i*s+s/2}" r="4.5" fill="{t["accent"] if k == 2 else t["ink"]}" opacity="0">'
                 f'<animate attributeName="opacity" values="0;0;1;1;0" keyTimes="0;{k*0.1+0.05:.2f};{k*0.1+0.1:.2f};.9;1" dur="6s" repeatCount="indefinite"/></circle>')
    v.append(f'<rect x="{x0}" y="{y0}" width="{n*s}" height="{n*s}" stroke="{t["ink"]}" stroke-width="1.3"/>')
    for k, cl in enumerate(["Who was in the kitchen?", "Nobody shares a row.", "One suspect per column."]):
        v.append(T(170, 52 + k * 25, cl, "serif-i", 15, t["muted"]))
    v.append(T(170, 140, "6 × 6  ·  unique solution", "mono", 9, t["muted"], ls=1))
    return "".join(v)


def v_quest(t):
    art = ["...11...11...", "..1221.1221..", ".12222122221.", ".12222222221.", "..122222221..",
           "...1222221...", "....12221....", ".....121.....", "......1......"]
    s = 9
    x0 = VW / 2 - len(art[0]) * s / 2
    px = []
    for i, row in enumerate(art):
        for j, c in enumerate(row):
            if c != ".":
                px.append(f'<rect x="{x0 + j*s:.0f}" y="{30 + i*s}" width="{s-1}" height="{s-1}" fill="{t["ink"] if c == "1" else t["accent"]}"/>')
    v = [f'<g><animateTransform attributeName="transform" type="translate" values="0 0;0 -4;0 0" dur="1.6s" repeatCount="indefinite"/>{"".join(px)}</g>']
    v.append("".join(f'<rect x="{18 + k*12}" y="134" width="10" height="4" fill="{t["faint"]}"/>'
                     f'<rect x="{18 + k*12}" y="134" width="10" height="4" fill="{t["accent"]}" opacity="0">{appear(.1 + k * .02)}</rect>'
                     for k in range(29)))
    v.append(T(18, 24, "FINAL BOSS", "mono", 9, t["muted"], ls=1.2) + T(VW - 18, 24, "ENERGY", "mono", 9, t["muted"], anchor="end", ls=1.2))
    return "".join(v)


def all_repos(t):
    defs, body = tile(0, 0, CW, CH, t, "gr", (1.0, 1.0))
    b = [body.replace(f'width="{W-1}"', f'width="{CW-1}"'), kicker(24, 48, "Archive", t)]
    b.append(rich(24, 150, [("Everything else,", "sans")], 30, t))
    b.append(rich(24, 188, [("in the ", "sans"), ("open", "accent"), (".", "sans")], 30, t))
    b.append(T(24, 226, "Experiments, coursework and tools,", "sans", 14, t["muted"]))
    b.append(T(24, 246, "published as they are ready.", "sans", 14, t["muted"]))
    b.append(f'<circle cx="{CW-62}" cy="{CH-62}" r="28" stroke="{t["ink"]}"/>'
             f'<path d="M{CW-71} {CH-53}L{CW-53} {CH-71}M{CW-67} {CH-71}H{CW-53}V{CH-57}" stroke="{t["ink"]}" stroke-width="1.6"/>')
    return docw(CW, CH, "".join(b), t, "All repositories", defs)


# ═══════════════════════════════════ STACK ARCHITECTURE ═══════════════════════════════════
def stack(t):
    H = 560
    defs, body = tile(0, 0, W, H, t, "gs", (0.5, 0.0))
    b = [body]
    cols = [
        ("Sources", ["Legacy databases", "REST APIs", "Excel / CSV"]),
        ("Processing", ["Python", "SQL / T-SQL", "PHP", "Pandas"]),
        ("Storage", ["SQL Server", "Any SQL engine", "Amazon S3", "DynamoDB"]),
        ("Serving", ["Web applications", "JavaScript UI", "Power BI", "ML models"]),
    ]
    cw, gap, x0, y0 = 182, 30, 34, 78
    centers = []
    for i, (title, items) in enumerate(cols):
        x = x0 + i * (cw + gap)
        b.append(kicker(x, 54, f"0{i+1}  {title}", t, t["accent"] if i == 1 else t["muted"]))
        ys = []
        for k, it in enumerate(items):
            y = y0 + k * 46
            b.append(f'<rect x="{x}" y="{y}" width="{cw}" height="34" rx="9" fill="{t["tile2"]}" stroke="{t["border"]}"/>'
                     f'<rect x="{x+12}" y="{y+13}" width="8" height="8" rx="2" fill="{t["ink"] if k == 0 else t["muted"]}"/>'
                     + T(x + 30, y + 22, it, "sans-m", 13.5, t["ink"]))
            ys.append(y + 17)
        centers.append((x, ys))
    # connections
    for i in range(3):
        xa, ya = centers[i][0] + cw, centers[i][1]
        xb, yb = centers[i + 1][0], centers[i + 1][1]
        for k, (a_, b_) in enumerate([(ya[0], yb[0]), (ya[-1], yb[min(1, len(yb)-1)]), (ya[1], yb[-1])]):
            p = f"M{xa} {a_}C{xa+18} {a_} {xb-18} {b_} {xb} {b_}"
            b.append(f'<path d="{p}" stroke="{t["faint"]}" stroke-width="1"/>')
            b.append(f'<circle r="2.2" fill="{t["accent"]}"><animateMotion dur="2.6s" begin="{-(i*0.6+k*0.9):.2f}s" repeatCount="indefinite" path="{p}"/></circle>')

    def band(y, title, items, dashed, note):
        out = [f'<rect x="34" y="{y}" width="{W-68}" height="86" rx="12" stroke="{t["accent"] if dashed else t["border"]}" '
               f'{"stroke-dasharray=\"4 5\"" if dashed else ""} fill="{t["tile"] if dashed else t["tile2"]}"/>',
               kicker(54, y + 28, title, t, t["accent"] if dashed else t["muted"]),
               T(W - 54, y + 28, note, "sans", 12, t["muted"], anchor="end")]
        x = 54
        for it in items:
            w_ = measure(it, "sans-m", 13) + 26
            out.append(f'<rect x="{x:.0f}" y="{y+44}" width="{w_:.0f}" height="28" rx="14" stroke="{t["border"]}" fill="{t["tile"]}"/>'
                       + T(x + 13, y + 62, it, "sans-m", 13, t["ink"] if not dashed else t["body"]))
            x += w_ + 8
        return "".join(out)
    b.append(band(270, "Cloud & delivery", ["AWS Lambda", "Step Functions", "CloudWatch", "Git", "Jenkins", "CI/CD", "Agile / Scrum"], False,
                  "Delivered to production"))
    b.append(band(370, "Analytics & ML", ["NumPy", "scikit-learn", "Machine learning", "R", "Statistics", "Forecasting"], False,
                  "Used day to day"))
    b.append(band(470, "Engineering", ["Clean architecture", "Engine-agnostic SQL", "Metadata-driven design", "Reusable frameworks", "Testing"], False, "How everything is built"))
    return doc(H, "".join(b), t, "Stack as an architecture: sources, processing, storage and serving, plus cloud and delivery, analytics and ML, and what I am learning next.", defs)


# ═══════════════════════════════════ JOURNEY ═══════════════════════════════════
def principles(t):
    H = 168
    defs, b = "", []
    items = [("01", "Engine-agnostic", "One data access layer, any SQL engine. Switching database is configuration, not a rewrite."),
             ("02", "Modular by design", "Shared frameworks and reusable components, so every new app starts at eighty percent."),
             ("03", "Data you can trust", "Validation before every load, constraints in the model and a full audit trail."),
             ("04", "Built for the business", "Clear interfaces and documented code that any team can run and extend.")]
    w_, gap = 211, 12
    for i, (n, title, desc) in enumerate(items):
        x = i * (w_ + gap)
        d, r = tile(x, 0, w_, H, t, f"gp{i}", (0.0, 0.0)); defs += d; b.append(r)
        b.append(kicker(x + 20, 38, n, t, t["accent"]))
        b.append(T(x + 20, 76, title, "sans-b", 16, t["ink"]))
        for k, ln in enumerate(wrap(desc, "sans", 13, w_ - 40)):
            b.append(T(x + 20, 104 + k * 20, ln, "sans", 13, t["body"]))
    return doc(H, "".join(b), t, "Principles: engine-agnostic, modular by design, data you can trust, built for the business.", defs)


# ═══════════════════════════════════ CLOSING ═══════════════════════════════════
def closing(t):
    H = 230
    defs, body = tile(0, 0, W, H, t, "gz", (0.5, 1.2))
    b = [body, kicker(W / 2, 54, "Contact", t).replace("<text ", '<text text-anchor="middle" ', 1)]
    b.append(rich(W / 2, 118, [("Let's build something ", "sans"), ("reliable", "accent"), (".", "sans")], 38, t, anchor="middle"))
    b.append(T(W / 2, 166, "linkedin.com/in/alejandrobuenogonzalez", "mono", 14, t["body"], anchor="middle"))
    return doc(H, "".join(b), t, "Let's build something reliable. linkedin.com/in/alejandrobuenogonzalez", defs)


PROJECTS = [
    ("keel", "01", "Keel", "Enterprise", "Metadata-driven kernel for business apps", ["Python", "FastAPI", "SQLAlchemy", "HTMX"], "Released", v_keel),
    ("ferry", "02", "Ferry", "Enterprise", "Capture, check and move legacy databases", ["Python", "SQLAlchemy", "Access", "SQL Server"], "Released", v_ferry),
    ("amordoku", "03", "Amordoku", "Personal", "Personalised logic puzzle generator", ["React", "TypeScript", "Web Worker", "PDF"], "Live", v_amordoku),
    ("heartbeat-quest", "04", "Heartbeat Quest", "Personal", "A pixel-art love letter disguised as an RPG", ["TypeScript", "Canvas", "Web Audio"], "Playable", v_quest),
    ("maxi", "05", "Maxi", "Personal", "A personal assistant you talk to, on local AI", ["Python", "Svelte", "Ollama", "Voice", "MCP"], "Released", v_maxi),
]


def write(path, svg):
    """Write only real changes: embedded fonts differ from one fontTools build to another."""
    fonts = re.compile(r"base64,[^)]+")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            if fonts.sub("", fh.read()) == fonts.sub("", svg):
                return
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(svg)


if __name__ == "__main__":
    for th, t in THEMES.items():
        files = {
            "hero": hero(t),
            "s-overview": section("01", "Overview", [("Engineer by trade, ", "sans"), ("data scientist", "accent"), (" by training.", "sans")], t),
            "overview": overview(t),
            "s-work": section("02", "Selected work", [("Things I have ", "sans"), ("built", "accent"), (".", "sans")], t,
                              "Enterprise projects are published anonymised."),
            "s-stack": section("03", "Stack", [("The tools behind the ", "sans"), ("pipeline", "accent"), (".", "sans")], t),
            "stack": stack(t),
            "s-principles": section("04", "Principles", [("Engineered to ", "sans"), ("last", "accent"), (".", "sans")], t),
            "principles": principles(t),
            "closing": closing(t),
            "card-archive": all_repos(t),
        }
        for key, idx, nm, kind, desc, st, status, vis in PROJECTS:
            files[f"card-{key}"] = card(t, f"g{key}", idx, nm, kind, desc, st, status, vis(t))
        for k, v in files.items():
            write(os.path.join(OUT, f"{k}-{th}.svg"), v)
    tot = sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT))
    print("ok", len(os.listdir(OUT)), "files,", tot // 1024, "KB")
