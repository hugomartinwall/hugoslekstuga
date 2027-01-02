"""
The pictures in the surfing room, drawn from scratch.

    python scripts/house/surf_art.py            # all of them
    python scripts/house/surf_art.py paper rug  # just these

Each one is written as SVG by the functions below, rasterised with the
Chromium that Playwright brings, given a breath of paper grain with numpy and
saved to public/house/tex/surf_<name>.webp (the view is a photograph instead,
and wants the Python that has Blender):

    paper    the wallpaper, a botanical print. One tile is 1.3 m and repeats
             without a seam: every motif is drawn again across each edge
    view     what the window looks out on: the evening garden, in life size
    tiles    the stove's tiles, 3 by 3 of them, blue sea pictures on cream
    rug      a flat-woven rug, once across
    decks    three old longboards, side by side
    prints   an atlas of everything small and printed (CELLS says where)
    cellar   only when it is asked for: a photograph and a child's flower in
             tex/cellar_atlas.webp, whose other cards were painted by hand
"""

import base64
import io
import math
import os
import random
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "public", "house", "tex")

SHOOT = """
const { chromium } = require('playwright'); const fs = require('fs');
(async () => { const [svg, png, w, h] = process.argv.slice(1);
const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: +w, height: +h } });
await p.setContent('<style>*{margin:0}svg{display:block}</style>' + fs.readFileSync(svg, 'utf8'));
await p.screenshot({ path: png, clip: { x: 0, y: 0, width: +w, height: +h } }); await b.close(); })();
"""


def raster(body, vw, vh, w, h):
    """SVG innards in a vw by vh box -> an RGB float array, w by h pixels."""
    with tempfile.TemporaryDirectory() as d:
        s, p = os.path.join(d, "a.svg"), os.path.join(d, "a.png")
        with open(s, "w") as f:
            f.write(f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" height="{h}" viewBox="0 0 {vw} {vh}">{body}</svg>')
        subprocess.run(["node", "-e", SHOOT, s, p, str(w), str(h)], cwd=ROOT, check=True)
        return np.asarray(Image.open(p).convert("RGB"), np.float32) / 255


def save(name, a, q=86):
    os.makedirs(OUT, exist_ok=True)
    f = os.path.join(OUT, f"surf_{name}.webp")
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").save(f, quality=q, method=6)
    print(f"surf_{name}: {a.shape[1]}x{a.shape[0]}, {os.path.getsize(f) // 1024} KB")


def noise(w, h, cells, seed, octaves=3):
    """Soft tileable value noise, about -1..1."""
    out, amp, rng = np.zeros((h, w), np.float32), 1.0, np.random.default_rng(seed)
    for o in range(octaves):
        cx, cy = cells * 2**o, max(1, round(cells * h / w)) * 2**o
        g = rng.random((cy, cx)).astype(np.float32) * 2 - 1
        x, y = np.arange(w) / w * cx, np.arange(h) / h * cy
        xi, yi = x.astype(int), y.astype(int)
        u, v = x - xi, (y - yi)[:, None]
        u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
        a, b = g[yi][:, xi], g[yi][:, (xi + 1) % cx]
        c, d = g[(yi + 1) % cy][:, xi], g[(yi + 1) % cy][:, (xi + 1) % cx]
        out += amp * ((a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v)
        amp *= 0.5
    return out


# ---------------------------------------------------------------- drawing


def n1(v):
    return f"{v:.1f}"


def curve(pts, closed=True, k=1 / 6):
    """A soft line through the points (Catmull-Rom, written as Beziers)."""
    n = len(pts)
    at = (lambda i: pts[i % n]) if closed else (lambda i: pts[min(max(i, 0), n - 1)])
    d = "M" + n1(pts[0][0]) + " " + n1(pts[0][1])
    for i in range(n if closed else n - 1):
        a, b, c, e = at(i - 1), at(i), at(i + 1), at(i + 2)
        d += "C" + " ".join(n1(q) for q in (b[0] + (c[0] - a[0]) * k, b[1] + (c[1] - a[1]) * k, c[0] - (e[0] - b[0]) * k, c[1] - (e[1] - b[1]) * k, c[0], c[1]))
    return d + ("Z" if closed else "")


def poly(pts, closed=True):
    return "M" + "L".join(f"{n1(x)} {n1(y)}" for x, y in pts) + ("Z" if closed else "")


def path(d, fill="none", stroke=None, w=0.0, o=1.0, extra=""):
    s = f' stroke="{stroke}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"' if stroke else ""
    return f'<path d="{d}" fill="{fill}"{s}{f" opacity={chr(34)}{o}{chr(34)}" if o != 1 else ""} {extra}/>'


def disc(x, y, r, fill, ry=None, rot=0, stroke=None, w=0, o=1.0):
    t = f' transform="rotate({rot} {n1(x)} {n1(y)})"' if rot else ""
    s = f' stroke="{stroke}" stroke-width="{w}"' if stroke else ""
    return f'<ellipse cx="{n1(x)}" cy="{n1(y)}" rx="{n1(r)}" ry="{n1(ry or r)}" fill="{fill}"{s}{t}{f" opacity={chr(34)}{o}{chr(34)}" if o != 1 else ""}/>'


def put(g, x, y, rot=0, s=1.0, flip=False):
    return f'<g transform="translate({n1(x)} {n1(y)}) rotate({n1(rot)}) scale({-s if flip else s} {s})">{g}</g>'


class Rib:
    """A leaf's midrib: a bent line growing up from (0, 0), with sideways."""

    def __init__(self, length, bend):
        self.a, self.b, self.c = (0, 0), (bend * -0.15, -length * 0.55), (bend, -length)

    def at(self, t, off=0.0):
        a, b, c, q = self.a, self.b, self.c, 1 - t
        x, y = q * q * a[0] + 2 * q * t * b[0] + t * t * c[0], q * q * a[1] + 2 * q * t * b[1] + t * t * c[1]
        dx, dy = 2 * q * (b[0] - a[0]) + 2 * t * (c[0] - b[0]), 2 * q * (b[1] - a[1]) + 2 * t * (c[1] - b[1])
        m = math.hypot(dx, dy) or 1
        return (x - dy / m * off, y + dx / m * off)

    def taper(self, w0, w1, fill, t0=-0.0, t1=1.0, n=10):
        ts = [t0 + (t1 - t0) * i / n for i in range(n + 1)]
        w = [w0 + (w1 - w0) * i / n for i in range(n + 1)]
        return path(poly([self.at(t, q) for t, q in zip(ts, w)] + [self.at(t, -q) for t, q in zip(ts[::-1], w[::-1])]), fill)


# ---------------------------------------------------------------- wallpaper

CORAL, CORAL_D, CORAL_L = "#de6a56", "#cb5846", "#ec8b76"
BOTTLE, PINE, LEAF, MOSS, SAGE = "#1e4a3f", "#2b6650", "#418462", "#6f9f62", "#a9bd78"
CREAM, SAND, MUSTARD, OCHRE, UMBER = "#fdf1d8", "#f0d7a8", "#e9ac34", "#c98620", "#6b4426"
BLUSH, WINE, SEA, NAVY, LAKE = "#f6b7a0", "#7d2b31", "#4aa39a", "#24456b", "#2f7099"
CHEST = "#33658a"        # surf.py paints the rest of the chest with it
KEY = 5.5  # the ground shows as a thin line round every shape, as in a hand print


def silhouette(d, fill, key=KEY, ground=CORAL):
    return path(d, fill, ground, key * 2, extra='paint-order="stroke"')


def banana(rg, L, W, bend, dark, light, vein, tears=5):
    """A long leaf the wind has torn along its veins."""
    rib, slant = Rib(L, bend), 0.09
    wide = lambda t: W * max(0.0, math.sin(math.pi * min(1, 0.03 + t * 0.97)) ** 0.6 * (1.08 - 0.35 * t))
    halves = []
    for s in (-1, 1):
        cuts = sorted(rg.uniform(0.16, 0.9) for _ in range(tears))
        pts, t = [rib.at(0)], 0.02
        while t < 1:
            c = next((q for q in cuts if t <= q < t + 0.02), None)
            pts.append(rib.at(t, s * wide(t)))
            if c is not None:
                deep = rg.uniform(0.3, 0.62)
                pts += [rib.at(c - slant * deep, s * wide(c) * (1 - deep)), rib.at(min(1, c + 0.028), s * wide(c + 0.028) * 0.965)]
                t = c + 0.03
            t += 0.02
        pts.append(rib.at(1))
        halves.append((s, pts))
    out = silhouette(poly(halves[0][1] + halves[1][1][::-1]), dark)
    out += path(poly(halves[1][1]), light)
    for s, _ in halves:
        d = ""
        t = 0.03
        while t < 0.93:
            w = wide(min(1, t + slant))
            a, b, c = rib.at(t, s * 2), rib.at(t + slant * 0.4, s * w * 0.5), rib.at(min(1, t + slant), s * w * 0.95)
            d += f"M{n1(a[0])} {n1(a[1])}Q{n1(b[0])} {n1(b[1])} {n1(c[0])} {n1(c[1])}"
            t += 0.022
        out += path(d, "none", vein, 1.5, 0.55)
    return out + rib.taper(4.6, 1.2, vein, -0.06)


def monstera(rg, R, dark, light, vein):
    """The big slotted leaf. Drawn round its stalk, the tip pointing up."""
    edge = [(0, 1.0), (18, 0.95), (40, 0.86), (65, 0.77), (92, 0.70), (118, 0.63), (140, 0.54), (158, 0.42), (172, 0.20), (180, 0.10)]

    def r(a):
        for (a0, r0), (a1, r1) in zip(edge, edge[1:]):
            if a <= a1:
                f = (a - a0) / (a1 - a0)
                f = f * f * (3 - 2 * f)
                return (r0 + (r1 - r0) * f) * R
        return edge[-1][1] * R

    pol = lambda a, q, s: (s * math.sin(math.radians(a)) * q, -math.cos(math.radians(a)) * q)
    cuts = [15, 32, 50, 70, 92, 114, 134]
    out, veins, holes, halves = "", "", "", []
    for s in (-1, 1):
        pts, lobes, last = [(0, -R)], [], 0
        for c in cuts + [None]:
            end = 180 if c is None else c + rg.uniform(-2, 2)
            half = 0 if c is None else rg.uniform(2.0, 3.0)
            a = last + 1.5
            while a < end - half:
                f = (a - last) / max(end - last, 1)
                pts.append(pol(a, r(a) * (1 - 0.05 * abs(2 * f - 1) ** 4), s))
                a += 3
            lobes.append((last + end) / 2 if c is not None else 152)
            if c is not None:
                deep = rg.uniform(0.40, 0.54)
                e = r(end)
                pts += [pol(end - half, e * 0.97, s), pol(end - half * 0.9, e * (deep + 0.18), s), pol(end + 2.4, e * deep, s), pol(end + half * 1.5, e * (deep + 0.16), s), pol(end + half, e * 0.97, s)]
                last = end + half
        pts.append((0, R * 0.10))
        halves.append(pts)
        for i, a in enumerate(lobes):
            y0 = -R * (0.62 - i * 0.10) if i < 6 else 0
            tip = pol(a, r(a) * 0.93, s)
            veins += f"M0 {n1(y0)}Q{n1(tip[0] * 0.45)} {n1(y0 * 0.55 + tip[1] * 0.45 + 6)} {n1(tip[0])} {n1(tip[1])}"
            if 1 <= i <= 5:
                h = pol(a + 8, r(a) * 0.30, s)
                holes += disc(h[0], h[1], R * 0.026, CORAL, R * 0.058, rot=s * (a + 12))
    soft = lambda p: curve(p, True, 1 / 9)
    out += silhouette(soft(halves[0] + halves[1][::-1]), dark)
    out += f'<path d="{soft(halves[1])}" fill="{light}"/>'
    out += path(veins, "none", vein, 2.3, 0.85) + path(f"M0 {n1(-R * 0.96)}L0 0", "none", vein, 4.2) + holes
    return path(curve([(0, 0), (4, R * 0.3), (-4, R * 0.62)], False), "none", dark, 9) + out


def fan(rg, R, tones, vein, spread=118, n=17):
    """A fan palm: pleated blades from one point."""
    out, order = "", sorted(range(n), key=lambda i: -abs(i - (n - 1) / 2))
    blades = {}
    for i in range(n):
        a = -spread + 2 * spread * i / (n - 1)
        L = R * (1 - 0.22 * abs(a / spread) ** 2) * rg.uniform(0.94, 1.04)
        rib = Rib(L, rg.uniform(-10, 10) + a * 0.12)
        w = R * 0.082
        side = lambda t: w * (math.sin(math.pi * (t * 0.80 + 0.10)) ** 1.1) * (1 - t) ** 0.35
        ts = [0, 0.15, 0.3, 0.45, 0.6, 0.75, 0.88, 0.97]
        pts = [rib.at(t, side(t)) for t in ts] + [rib.at(1)] + [rib.at(t, -side(t)) for t in ts[::-1]]
        half = [rib.at(t, side(t)) for t in ts] + [rib.at(1)] + [rib.at(t) for t in ts[::-1]]
        k = i % len(tones)
        blades[i] = put(silhouette(curve(pts), tones[k], 3.2) + path(curve(half, True, 1 / 8), tones[(k + 1) % len(tones)], o=0.75) + path(curve([rib.at(t) for t in ts], False), "none", vein, 1.6, 0.8), 0, 0, a)
    return path(curve([(0, 0), (3, R * 0.35), (-5, R * 0.75)], False), "none", tones[0], 8) + "".join(blades[i] for i in order) + disc(0, 0, R * 0.055, tones[0])


def frond(rg, L, bend, tone, tone2, vein, n=22, W=92):
    """A feather palm: a bent stem with narrow leaflets, smaller to the tip."""
    rib, out = Rib(L, bend), ""
    for i in range(n):
        t = 0.10 + 0.88 * i / (n - 1)
        for s in (-1, 1):
            tt = t + (0.015 if s > 0 else 0)
            p, q = rib.at(min(tt, 1)), rib.at(min(tt, 1), 10)
            ang = math.degrees(math.atan2(q[1] - p[1], q[0] - p[0]))
            l = W * (math.sin(math.pi * (0.16 + 0.80 * t)) ** 0.7) * rg.uniform(0.92, 1.06)
            w = 6.4
            leaf = f"M0 0C{-w} {n1(-l * .3)} {-w * .8} {n1(-l * .75)} 0 {n1(-l)}C{w * .8} {n1(-l * .75)} {w} {n1(-l * .3)} 0 0Z"
            tilt = s * (62 - 26 * t) + rg.uniform(-3, 3)
            out += put(silhouette(leaf, tone if (i + (s > 0)) % 2 else tone2, 2.6), p[0], p[1], ang + tilt)
    return out + rib.taper(4.2, 1.0, vein, -0.05)


def ovate(rg, L, W, bend, dark, light, vein, stripes=0, blot=None, tip=1.6):
    """A plain leaf, two-toned, with curved veins. With `blot`, the painted
    patches of a prayer plant between the veins."""
    rib = Rib(L, bend)
    wide = lambda t: W * math.sin(math.pi * min(1.0, t) ** 0.78) ** 0.9 * (1 - 0.12 * t)
    ts = [i / 14 for i in range(15)]
    a, b = [rib.at(t, wide(t)) for t in ts], [rib.at(t, -wide(t)) for t in ts]
    out = silhouette(curve(a + b[::-1][1:-1]), dark) + path(curve(a + [rib.at(t) for t in ts[::-1][1:-1]], True, 1 / 7), light)
    d = ""
    n = stripes or 8
    for i in range(n):
        t = 0.07 + 0.78 * i / n
        e = min(1.0, t + 0.17)
        for s in (-1, 1):
            p, q, r = rib.at(t), rib.at(t + 0.04, s * wide(e) * 0.55), rib.at(e, s * wide(e) * 0.92)
            d += f"M{n1(p[0])} {n1(p[1])}Q{n1(q[0])} {n1(q[1])} {n1(r[0])} {n1(r[1])}"
            if blot and 0 < i < n - 1:
                u = t + 0.085
                p, q, r = rib.at(u + 0.005, s * wide(u) * 0.14), rib.at(u + 0.035, s * wide(u + 0.06) * 0.48), rib.at(u + 0.085, s * wide(u + 0.1) * 0.76)
                nx, ny = r[1] - p[1], -(r[0] - p[0])
                m = math.hypot(nx, ny) or 1
                k = L * 0.016
                out += path(curve([p, (q[0] + nx / m * k, q[1] + ny / m * k), r, (q[0] - nx / m * k, q[1] - ny / m * k)]), blot)
    return out + path(d, "none", vein, 1.8, 0.9) + rib.taper(3.4, 0.9, vein, -0.05)


def twig(rg, pts, wood, w0, w1, step=34, start=0.08, size=(58, 17), tones=((CREAM, SAND),), veins=OCHRE, berries=None, span=None):
    """A branch through pts with leaves left and right. span: keep only what
    lies between two heights, so a stem can meet itself in the next tile."""
    P = []
    for i in range(len(pts) - 1):
        a, b, c, d = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, len(pts) - 1)]
        for k in range(24):
            t = k / 24
            P.append(tuple(0.5 * (2 * b[j] + (c[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t * t + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * t**3) for j in (0, 1)))
    P.append(pts[-1])
    if span:
        P = [q for q in P if span[0] <= q[1] <= span[1]]
    run = [0]
    for p, q in zip(P, P[1:]):
        run.append(run[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
    left, right = [], []
    for i, p in enumerate(P):
        q0, q1 = P[max(i - 1, 0)], P[min(i + 1, len(P) - 1)]
        dx, dy = q1[0] - q0[0], q1[1] - q0[1]
        m = math.hypot(dx, dy) or 1
        w = w0 + (w1 - w0) * run[i] / run[-1]
        left.append((p[0] - dy / m * w, p[1] + dx / m * w))
        right.append((p[0] + dy / m * w, p[1] - dx / m * w))
    stem = silhouette(poly(left + right[::-1]), wood, 3)
    back, front, s, at = "", "", 1, run[-1] * start
    while at < run[-1] - 4:
        i = next(k for k, r in enumerate(run) if r >= at)
        q = P[max(i - 1, 0)]
        ang = math.degrees(math.atan2(P[i][1] - q[1], P[i][0] - q[0])) + 90
        f = 1 - 0.35 * at / run[-1]
        tone = tones[rg.randrange(len(tones))]
        g = ovate(rg, size[0] * f * rg.uniform(0.9, 1.12), size[1] * f, s * rg.uniform(4, 14), tone[0], tone[1], veins, 5)
        if s > 0:
            back += put(g, *P[i], ang + s * rg.uniform(44, 62))
        else:
            front += put(g, *P[i], ang + s * rg.uniform(44, 62))
        if berries and rg.random() < 0.55:
            a2 = math.radians(ang - 90 - s * rg.uniform(40, 80))
            r2 = rg.uniform(16, 26)
            bx, by = P[i][0] + math.cos(a2) * r2, P[i][1] + math.sin(a2) * r2
            front += path(f"M{n1(P[i][0])} {n1(P[i][1])}L{n1(bx)} {n1(by)}", "none", wood, 2) + disc(bx, by, 7, berries, stroke=CORAL, w=2) + disc(bx - 2, by - 2.4, 1.8, CREAM)
        at += step * rg.uniform(0.85, 1.15) * (0.7 + 0.3 * f)
        s = -s
    if not span:
        end, q = P[-1], P[-4]
        ang = math.degrees(math.atan2(end[1] - q[1], end[0] - q[0])) + 90
        front += put(ovate(rg, size[0] * 0.75, size[1] * 0.7, 4, *tones[0], veins, 5), *end, ang)
    return back + stem + front


def pineapple(rg, s=1.0):
    out = ""
    for a, l, t in [(-64, 92, PINE), (64, 92, PINE), (-46, 118, LEAF), (46, 116, LEAF), (-30, 138, PINE), (30, 140, PINE), (-15, 158, LEAF), (16, 154, LEAF), (0, 170, MOSS)]:
        rib = Rib(l, a * 0.45)
        w = 12
        ts = [0, 0.2, 0.45, 0.7, 0.88]
        g = silhouette(curve([rib.at(q, w * (1 - q) ** 0.6) for q in ts] + [rib.at(1)] + [rib.at(q, -w * (1 - q) ** 0.6) for q in ts[::-1]]), t, 3)
        out += put(g + path(curve([rib.at(q) for q in ts], False), "none", SAGE, 1.5, 0.8), a * 0.35, -70, a * 0.6)
    body = curve([(0, -92), (42, -80), (66, -40), (72, 8), (60, 58), (32, 88), (0, 95), (-32, 88), (-60, 58), (-72, 8), (-66, -40), (-42, -80)])
    out += silhouette(body, MUSTARD)
    cid = f"pine{rg.randrange(10**9)}"
    g = f'<clipPath id="{cid}"><path d="{body}"/></clipPath><g clip-path="url(#{cid})">'
    g += path("M14 -100C70 -60 90 60 40 100L110 100L110 -100Z", OCHRE, o=0.55)
    for i in range(-9, 10):
        g += path(f"M{i * 24 - 100} -110Q{i * 24 + 10} 0 {i * 24 + 100} 110M{i * 24 + 100} -110Q{i * 24 - 10} 0 {i * 24 - 100} 110", "none", "#a5651a", 2.2, 0.85)
    for j in range(-8, 9):
        for i in range(-4, 5):
            x, y = i * 24 + (12 if j % 2 else 0), j * 12.6
            g += path(f"M{n1(x - 3.4)} {n1(y + 1.5)}L{n1(x)} {n1(y - 4)}L{n1(x + 3.4)} {n1(y + 1.5)}", "none", CREAM if x < 14 else SAND, 2)
    return out + g + "</g>"


def papaya(rg):
    """Cut in half, the seeds showing."""
    o = curve([(0, -98), (28, -80), (50, -36), (62, 18), (52, 66), (22, 92), (0, 96), (-22, 92), (-52, 66), (-62, 18), (-50, -36), (-28, -80)])
    k = lambda s: curve([(0, -98 * s), (28 * s, -80 * s), (50 * s, -36 * s), (62 * s, 18 * s), (52 * s, 66 * s), (22 * s, 92 * s), (0, 96 * s), (-22 * s, 92 * s), (-52 * s, 66 * s), (-62 * s, 18 * s), (-50 * s, -36 * s), (-28 * s, -80 * s)])
    out = silhouette(o, LEAF) + path(k(0.92), SAND) + path(k(0.84), "#f3a35c") + path(k(0.66), BLUSH)
    pit = curve([(0, -52), (14, -30), (22, 10), (16, 42), (0, 56), (-16, 42), (-22, 10), (-14, -30)])
    out += path(pit, WINE)
    for i in range(34):
        y = rg.uniform(-42, 48)
        x = rg.uniform(-1, 1) * 15 * math.cos((y - 6) / 58 * 1.45)
        out += disc(x, y, 3.9, BOTTLE, 4.8, rot=rg.uniform(0, 90)) + disc(x - 1.2, y - 1.6, 1.1, SAND)
    return out


def lemon(rg, r=34, leaf=True):
    out = ""
    if leaf:
        out += put(ovate(rg, r * 2.3, r * 0.62, 12, PINE, LEAF, SAGE, 6), 0, -r * 0.8, 62) + put(ovate(rg, r * 2.0, r * 0.55, -10, LEAF, MOSS, SAGE, 6), 0, -r * 0.8, -48)
    d = curve([(0, -r * 1.06), (r * 0.62, -r * 0.82), (r, 0), (r * 0.66, r * 0.80), (r * 0.16, r * 1.10), (0, r * 1.30), (-r * 0.16, r * 1.10), (-r * 0.66, r * 0.80), (-r, 0), (-r * 0.62, -r * 0.82)])
    out += silhouette(d, MUSTARD) + path(curve([(r * 0.35, -r * 0.92), (r * 0.98, 0), (r * 0.64, r * 0.8), (r * 0.12, r * 1.1), (r * 0.52, r * 0.3)]), OCHRE, o=0.6)
    out += path(curve([(-r * 0.62, -r * 0.35), (-r * 0.45, -r * 0.66), (-r * 0.2, -r * 0.8)], False), "none", CREAM, 4, 0.9)
    for _ in range(16):
        a, q = rg.uniform(0, 6.28), r * 0.75 * math.sqrt(rg.random())
        out += disc(math.cos(a) * q, math.sin(a) * q, 1.3, UMBER, o=0.45)
    return out


def hibiscus(rg, R, petal, shade, throat, tube=MUSTARD):
    out, back = "", ""
    for i in range(5):
        a = i * 72 + rg.uniform(-5, 5)
        w = R * 0.56
        pts = [(0, 0), (-w * 0.45, -R * 0.35), (-w * 0.92, -R * 0.72), (-w * 0.72, -R * 0.98), (-w * 0.28, -R * 0.99), (0, -R * 1.07), (w * 0.34, -R * 0.98), (w * 0.78, -R * 0.96), (w * 0.90, -R * 0.68), (w * 0.42, -R * 0.33)]
        g = silhouette(curve(pts), petal, 3.4)
        g += path(curve([(0, 0), (w * 0.42, -R * 0.33), (w * 0.90, -R * 0.68), (w * 0.78, -R * 0.96), (w * 0.40, -R * 0.70)]), shade, o=0.8)
        for k in (-26, -13, 0, 13, 26):
            x = math.sin(math.radians(k)) * R * 0.8
            g += path(f"M0 {n1(-R * .12)}Q{n1(x * .4)} {n1(-R * .45)} {n1(x)} {n1(-math.cos(math.radians(k)) * R * .82)}", "none", throat, 1.5, 0.7)
        g += path(curve([(0, 0), (-w * 0.30, -R * 0.30), (0, -R * 0.42), (w * 0.30, -R * 0.30)]), throat)
        out += put(g, 0, 0, a)
    st = [(0, 0), (R * 0.22, -R * 0.24), (R * 0.36, -R * 0.60)]
    out += path(curve(st, False), "none", CREAM, 5) + path(curve(st, False), "none", tube, 3)
    for _ in range(15):
        t = rg.uniform(0.45, 1.05)
        x, y = R * 0.36 * t + rg.uniform(-9, 9), -R * 0.60 * t + rg.uniform(-9, 9)
        out += disc(x, y, 3.0, tube, stroke=UMBER, w=0.7)
    return back + out


def strelitzia(rg):
    """The bird of paradise flower: a beak and a crest of flames."""
    out = path(curve([(-10, 6), (-26, 90), (-20, 210)], False), "none", CORAL, 20) + path(curve([(-10, 6), (-26, 90), (-20, 210)], False), "none", PINE, 10)
    for a, l, c, c2 in [(-34, 128, OCHRE, MUSTARD), (4, 150, MUSTARD, "#f4c65a"), (34, 126, OCHRE, MUSTARD), (-14, 150, MUSTARD, "#f4c65a"), (20, 104, SEA, BOTTLE)]:
        rib = Rib(l, a * 0.35)
        ts = [0, 0.18, 0.42, 0.66, 0.86]
        w = 15 if c != SEA else 8
        sh = lambda q: w * math.sin(math.pi * (q * 0.8 + 0.12)) ** 0.8
        out += put(silhouette(curve([rib.at(q, sh(q)) for q in ts] + [rib.at(1)] + [rib.at(q, -sh(q)) for q in ts[::-1]]), c, 3) + path(curve([rib.at(q, sh(q)) for q in ts] + [rib.at(1)] + [rib.at(q) for q in ts[::-1]], True, 1 / 8), c2), -4, -4, a)
    out += silhouette(curve([(-30, 14), (-14, -12), (30, -20), (92, -26), (138, -20), (92, -4), (30, 18), (-6, 24)]), LEAF)
    out += path(curve([(-26, 13), (-6, 2), (40, -8), (92, -14), (134, -20), (92, -4), (30, 18), (-6, 24)]), PINE) + path("M-10 -10Q40 -22 128 -21", "none", WINE, 3, 0.8)
    return out


def daisy(rg, R, petal=CREAM, eye=MUSTARD, n=8):
    out = disc(0, 0, R + 4, CORAL)
    for i in range(n):
        out += put(f'<ellipse cx="0" cy="{n1(-R * .62)}" rx="{n1(R * .27)}" ry="{n1(R * .42)}" fill="{petal}"/>', 0, 0, 360 / n * i + rg.uniform(-4, 4))
    return out + disc(0, 0, R * 0.30, eye) + disc(-R * 0.06, -R * 0.06, R * 0.12, UMBER, o=0.5)


def feather(l, w, fill, line, bend=0):
    rib = Rib(l, bend)
    sh = lambda q: w * math.sin(math.pi * (0.16 + q * 0.62)) ** 0.7
    ts = [0, 0.2, 0.45, 0.7, 0.88, 0.97]
    return silhouette(curve([rib.at(q, sh(q)) for q in ts] + [rib.at(1)] + [rib.at(q, -sh(q)) for q in ts[::-1]]), fill, 1.8) + path(curve([rib.at(q) for q in ts], False), "none", line, 1.5, 0.8)


def parrot(rg):
    """Sits facing left, tail hanging. About 170 by 390."""
    out = ""
    for dx, a, l, c in [(34, 190, 172, PINE), (26, 183, 205, MUSTARD), (38, 186, 190, LEAF), (32, 179, 160, SEA)]:
        out += put(feather(l, 14, c, CREAM, 8), dx, 150, a)
    body = [(-30, 20), (-12, -4), (18, -6), (44, 16), (58, 62), (66, 112), (58, 160), (34, 182), (6, 176), (-20, 148), (-34, 108), (-36, 66)]
    out += silhouette(curve(body), LEAF)
    out += path(curve([(-34, 60), (-10, 66), (8, 100), (10, 150), (2, 174), (-22, 148), (-34, 108)]), MUSTARD)
    for y, xs in ((84, (-22, -8)), (100, (-24, -10, 2)), (116, (-20, -7, 5)), (132, (-14, -2)), (148, (-8, 4))):
        for x in xs:
            out += path(f"M{x - 5} {y}Q{x} {y + 8} {x + 5} {y}", "none", OCHRE, 2.2)
    # the wing: long feathers first, then the small ones laid over them
    for i, (a, l, c) in enumerate([(196, 128, BOTTLE), (190, 132, PINE), (184, 128, BOTTLE), (177, 116, PINE), (170, 100, SEA)]):
        out += put(feather(l, 13, c, SAGE, 4), 40 - i * 6, 72 + i * 2, a - 6)
    out += silhouette(curve([(8, 66), (26, 52), (50, 58), (62, 84), (58, 112), (38, 124), (16, 112), (4, 88)]), PINE, 2)
    for row, (y, n) in enumerate([(76, 3), (90, 4), (104, 3)]):
        for i in range(n):
            x = 16 + i * 13 + row % 2 * 3
            out += path(f"M{x - 7} {y}Q{x} {y + 13} {x + 7} {y}", MUSTARD if row == 0 else SAGE, BOTTLE, 1.4)
    # head
    out += path(curve([(-34, 22), (-14, -2), (16, -5), (36, 12), (30, 34), (4, 44), (-24, 46)]), CREAM)
    out += path(curve([(-24, 6), (-8, -5), (20, -6), (42, 14), (48, 40), (28, 26), (4, 12)]), LEAF)
    out += silhouette(curve([(-28, 14), (-48, 18), (-62, 36), (-58, 62), (-48, 50), (-30, 44)]), WINE, 2) + path(curve([(-30, 17), (-46, 22), (-56, 36), (-44, 32), (-32, 30)]), CORAL_L)
    out += path(curve([(-34, 46), (-46, 54), (-38, 62), (-26, 54)]), UMBER)
    out += disc(-8, 22, 8.5, MUSTARD) + disc(-8, 22, 5.2, "#1a1512") + disc(-10, 20, 1.8, CREAM)
    for i in range(4):
        out += path(f"M{-20 + i * 7} {34 + (i % 2) * 4}l4 1", "none", CORAL, 1.8)
    # feet on the branch
    for x in (2, 22):
        for k in (-6, 0, 6):
            out += path(f"M{x} 172Q{x + k} 180 {x + k * 1.4} 190", "none", OCHRE, 5)
    return out


def toucan(rg):
    """Sits facing right, about 230 by 260."""
    out = ""
    for a, l in [(204, 128), (197, 138), (190, 126)]:
        out += put(feather(l, 14, BOTTLE, LEAF, -6), -36, 118, a)
    body = [(28, 4), (6, -8), (-20, 0), (-36, 30), (-52, 74), (-62, 118), (-48, 148), (-18, 156), (14, 140), (36, 106), (44, 66), (44, 30)]
    out += silhouette(curve(body), BOTTLE)
    out += path(curve([(40, 20), (45, 50), (40, 84), (20, 96), (4, 76), (4, 40), (16, 18)]), CREAM)
    out += path(curve([(38, 88), (20, 98), (4, 80), (8, 92), (22, 106), (34, 102)]), CORAL_D)
    for i, (a, l, c) in enumerate([(214, 112, PINE), (207, 116, LEAF), (200, 110, PINE), (193, 98, LEAF)]):
        out += put(feather(l, 14, c, SAGE, -4), -26 + i * 7, 58 + i * 3, a)
    out += silhouette(curve([(-4, 48), (-24, 46), (-42, 66), (-44, 90), (-26, 100), (-4, 88), (4, 68)]), PINE, 2)
    for y, xs in ((66, (-32, -18, -4)), (80, (-34, -20, -6))):
        for x in xs:
            out += path(f"M{x - 7} {y}Q{x} {y + 12} {x + 7} {y}", LEAF, BOTTLE, 1.4)
    out += silhouette(curve([(36, 6), (62, -12), (104, -14), (136, 4), (150, 34), (146, 46), (128, 32), (92, 26), (52, 32), (38, 32)]), MUSTARD, 3)
    out += path(curve([(38, 24), (70, 16), (108, 18), (138, 30), (148, 44), (128, 33), (92, 27), (52, 32)]), OCHRE)
    out += path(curve([(122, -6), (138, 6), (151, 34), (146, 46), (134, 34), (128, 14)]), "#1a1512") + path("M40 27Q90 14 140 32", "none", UMBER, 2)
    out += path(curve([(60, -8), (84, -8), (100, 2), (84, 6), (62, 6)]), CORAL_L, o=0.9)
    out += path("M37 6Q32 20 38 33", "none", "#1a1512", 5)
    out += disc(18, 14, 11, SEA) + disc(18, 14, 6, "#1a1512") + disc(16, 12, 2, CREAM)
    for x in (-22, -2):
        for k in (-6, 0, 6):
            out += path(f"M{x} 148Q{x + k} 156 {x + k * 1.4} 167", "none", OCHRE, 5)
    return out


def hummer(rg):
    """A small bird in the air, beak to the left."""
    out = ""
    for a, l, c in [(118, 66, PINE), (106, 70, LEAF), (95, 60, MUSTARD)]:
        out += put(feather(l, 9, c, CREAM), 40, 24, a)
    for i, (a, l) in enumerate([(-20, 96), (-4, 104), (12, 106), (28, 98), (44, 82)]):
        out += put(feather(l, 11, [PINE, LEAF][i % 2], SAGE, 6), 10, 6, a)
    out += silhouette(curve([(-52, -6), (-40, -22), (-20, -22), (4, -10), (30, 6), (52, 26), (36, 34), (6, 30), (-22, 18), (-44, 8)]), LEAF, 3)
    out += path(curve([(-46, 4), (-26, 4), (0, 14), (30, 26), (36, 33), (6, 30), (-22, 18)]), CREAM)
    out += path(curve([(-48, 2), (-36, 0), (-22, 6), (-24, 16), (-40, 10)]), WINE)
    out += path("M-50 -7Q-80 -12 -112 -4", "none", "#1a1512", 4) + disc(-38, -11, 4.2, "#1a1512") + disc(-39.4, -12.4, 1.4, CREAM)
    for i, (a, l) in enumerate([(-58, 74), (-42, 86), (-27, 88)]):
        out += put(feather(l, 11, [MUSTARD, CREAM][i % 2], OCHRE, -4), 2, 4, a)
    return out


def heron(rg):
    """Wades to the right on long legs, about 190 by 330."""
    out = ""
    for x0, x1, k in ((-6, -10, -5), (14, 20, 6)):
        out += path(f"M{x0} 10Q{x0 + k} 70 {x1} 128", "none", CORAL, 9) + path(f"M{x0} 10Q{x0 + k} 70 {x1} 128", "none", OCHRE, 4.2)
        out += path(f"M{x1 - 14} 134L{x1} 128L{x1 + 20} 133M{x1} 128L{x1 + 12} 139", "none", OCHRE, 3.4) + disc(x0 + k * 0.62 + (x1 - x0) * 0.25, 68, 4, OCHRE)
    rib = [(34, -30, 17), (60, -62, 12.5), (56, -100, 9.5), (34, -132, 8.5), (38, -164, 8.5), (56, -180, 9)]
    out += silhouette(curve([(x - w, y - w * 0.3) for x, y, w in rib] + [(x + w, y + w * 0.3) for x, y, w in rib[::-1]]), CREAM, 4)
    out += path(curve([(40, -34), (66, -66), (63, -100), (41, -134), (45, -160)], False), "none", SAND, 4)
    out += silhouette(curve([(-92, 26), (-52, -14), (-6, -42), (34, -46), (54, -28), (44, 2), (8, 20), (-40, 20)]), CREAM, 4)
    for i, (a, l, c) in enumerate([(-112, 104, BOTTLE), (-106, 108, PINE), (-100, 100, CREAM), (-93, 96, SAND), (-86, 88, CREAM), (-78, 76, SAND)]):
        out += put(feather(l, 11, c, OCHRE if c in (CREAM, SAND) else SAGE, 4), 26 - i * 2, -24 + i * 5, a)
    out += silhouette(curve([(40, -182), (52, -196), (70, -192), (76, -180), (66, -170), (50, -170)]), CREAM, 3)
    out += path("M74 -186L146 -172L74 -176Z", MUSTARD, CORAL, 1.6) + path("M76 -181L144 -172", "none", UMBER, 1.6)
    out += disc(63, -184, 4.4, MUSTARD) + disc(63, -184, 2.7, "#1a1512")
    return out + path("M46 -190Q20 -198 0 -184M46 -186Q24 -188 8 -172", "none", BOTTLE, 3.6)


def moth(rg, a=CREAM, b=MUSTARD, c=WINE):
    out = ""
    for s in (-1, 1):
        g = silhouette(curve([(0, -4), (20, -34), (52, -46), (62, -28), (46, -4), (14, 4)]), a, 3) + silhouette(curve([(2, 2), (30, 4), (44, 22), (34, 42), (16, 34)]), b, 3)
        g += path(curve([(22, -26), (50, -40), (56, -28), (44, -12)]), b) + disc(40, -26, 5.4, c) + disc(40, -26, 2, a) + disc(28, 22, 4.6, c)
        g += path("M4 -2L36 -14M4 -4L30 -28", "none", OCHRE, 1.5)
        out += f'<g transform="scale({s} 1)">{g}</g>'
    return out + disc(0, 0, 4, UMBER, 20) + path("M-1 -18Q-8 -34 -14 -38M1 -18Q8 -34 14 -38", "none", UMBER, 1.8)


def wallpaper():
    S, rg, items = 1300, random.Random(23), []

    def add(g, x, y, rot=0, s=1.0, flip=False, r=300):
        """One motif, and its twins wherever it crosses an edge."""
        for ox in (-S, 0, S):
            for oy in (-S, 0, S):
                if -r * s < x + ox < S + r * s and -r * s < y + oy < S + r * s:
                    items.append(put(g, x + ox, y + oy, rot, s, flip))

    # 1. shadows of leaves on the ground, tone on tone
    for i, (x, y, a) in enumerate([(150, 150, 20), (560, 80, -40), (880, 190, 30), (1190, 90, -20), (250, 470, 70), (700, 520, -10), (1120, 520, 50), (90, 800, -60), (520, 830, 10), (900, 830, -35), (1240, 860, 15), (280, 1120, 40), (690, 1190, -70), (1010, 1130, 25)]):
        g = fan(rg, 160, (CORAL_D, "#d2604d"), CORAL_D) if i % 2 else frond(rg, 330, 60, "#d05d4a", CORAL_D, CORAL_D, 16, 80)
        add(g, x, y, a, 1, r=360)

    # 2. the great dark leaves
    add(fan(rg, 215, (PINE, BOTTLE), SAGE), 640, 1130, -10, r=360)
    add(fan(rg, 200, (BOTTLE, PINE), MOSS), 1060, 330, 16, r=360)
    add(frond(rg, 480, 130, PINE, LEAF, SAGE), 420, 560, 58, r=560)
    add(frond(rg, 470, -130, LEAF, PINE, SAGE), 930, 1010, -52, r=560)
    add(frond(rg, 430, 110, BOTTLE, PINE, MOSS), 210, 1290, 36, r=560)
    add(frond(rg, 430, -110, BOTTLE, PINE, MOSS), 1010, 640, 62, r=560)
    add(banana(rg, 500, 94, 90, BOTTLE, PINE, SAGE), 190, 640, -34, r=560)
    add(banana(rg, 500, 90, -100, BOTTLE, PINE, SAGE), 830, 560, 12, r=560)
    add(banana(rg, 450, 84, 80, PINE, LEAF, SAGE), 1150, 1290, 14, r=560)
    add(banana(rg, 430, 80, -70, PINE, LEAF, SAGE), 520, 330, -30, r=560)

    # 3. two stems that climb from tile to tile, so the print has no floor
    green = ((LEAF, MOSS), (PINE, LEAF), (MOSS, SAGE))
    add(twig(rg, [(330, 1600), (400, 1470), (330, 1300), (270, 1110), (350, 900), (280, 700), (370, 500), (330, 300), (400, 170), (330, 0), (270, -190), (350, -400)], UMBER, 8, 8, 66, 0.015, (108, 32), green, CREAM, span=(-6, 1306)), 0, 0, r=1700)
    add(twig(rg, [(950, 1760), (890, 1560), (930, 1420), (980, 1250), (900, 1060), (960, 860), (880, 660), (950, 460), (890, 260), (930, 120), (980, -50), (900, -240), (960, -440)], UMBER, 8, 8, 72, 0.02, (112, 33), green, CREAM, span=(-6, 1306)), 0, 0, r=1700)

    # 4. slotted leaves and prayer plants
    add(monstera(rg, 170, PINE, LEAF, SAGE), 130, 960, -38, r=290)
    add(monstera(rg, 160, LEAF, MOSS, CREAM), 720, 850, 28, r=290)
    add(monstera(rg, 150, PINE, LEAF, SAGE), 1180, 740, 40, r=290)
    add(monstera(rg, 140, LEAF, MOSS, CREAM), 640, 330, -24, r=290)
    for x, y, a, z in [(480, 740, -46, 1.0), (420, 760, 24, 0.9), (1090, 1010, 52, 1.0), (1120, 990, -8, 0.86), (740, 100, 60, 0.95), (60, 330, -62, 1.0), (90, 350, 12, 0.85)]:
        add(ovate(rg, 230, 62, 14, BOTTLE, PINE, SAGE, 8, SAGE), x, y, a, z, r=240)

    # 5. cream branches, light against all that green
    pale = ((CREAM, SAND), (CREAM, "#f6e2bb"))
    add(twig(rg, [(420, 1010), (510, 950), (560, 850), (650, 780), (690, 680)], OCHRE, 5, 2.4, 40, 0.10, (92, 25), pale, OCHRE, WINE), 0, 0, r=1400)
    add(twig(rg, [(950, 560), (1040, 500), (1090, 400), (1190, 340), (1240, 230)], OCHRE, 5, 2.4, 40, 0.10, (92, 25), pale, OCHRE, WINE), 0, 0, r=1400)
    add(twig(rg, [(330, 330), (230, 270), (190, 170), (90, 110), (50, -10)], OCHRE, 5, 2.4, 40, 0.10, (92, 25), pale, OCHRE, WINE), 0, 0, r=1400)
    add(twig(rg, [(900, 1130), (810, 1090), (770, 990), (680, 960)], OCHRE, 4.6, 2.4, 38, 0.12, (84, 23), pale, OCHRE, WINE), 0, 0, r=1400)

    # 6. fruit
    add(pineapple(rg), 560, 590, -14, 1.02, r=300)
    add(pineapple(rg), 1215, 1120, 12, 0.98, r=300)
    add(papaya(rg), 250, 840, 28, 0.92, r=130)
    add(papaya(rg), 830, 300, -24, 0.88, r=130)
    for x, y, a, z in [(388, 1180, 10, 1.0), (300, 1090, -14, 0.92), (330, 560, 8, 0.95), (985, 960, -8, 1.0), (900, 740, 12, 0.92), (980, 180, -6, 0.95), (430, 90, 14, 0.9)]:
        add(lemon(rg), x, y, a, z, r=120)

    # 7. flowers
    add(hibiscus(rg, 92, CREAM, SAND, WINE), 120, 640, 10, 1.0, r=130)
    add(hibiscus(rg, 84, BLUSH, CORAL_L, WINE), 860, 940, -30, 1.0, r=130)
    add(hibiscus(rg, 88, CREAM, SAND, WINE), 700, 60, 40, 1.0, r=130)
    add(hibiscus(rg, 78, BLUSH, CORAL_L, WINE), 200, 60, 0, 1.0, r=130)
    add(hibiscus(rg, 74, CREAM, SAND, WINE), 1130, 610, 70, 1.0, r=130)
    add(strelitzia(rg), 1090, 900, -8, 1.0, r=260)
    add(strelitzia(rg), 470, 420, 6, 0.95, True, r=260)
    add(put(ovate(rg, 190, 50, 12, PINE, LEAF, SAGE, 8), 0, 0, -50) + put(ovate(rg, 200, 52, -10, BOTTLE, PINE, SAGE, 8, SAGE), 0, 0, 10) + put(ovate(rg, 170, 44, 12, LEAF, MOSS, CREAM, 8), 0, 0, 66), 520, 150, -20, 1, r=230)
    add(put(ovate(rg, 180, 46, 12, LEAF, MOSS, CREAM, 8), 0, 0, -40) + put(ovate(rg, 190, 50, -10, PINE, LEAF, SAGE, 8), 0, 0, 22), 1190, 60, 30, 1, r=230)
    for x, y, z, c in [(480, 1010, 26, CREAM), (780, 720, 22, CREAM), (1010, 420, 24, BLUSH), (40, 480, 24, CREAM), (620, 960, 20, BLUSH), (1260, 470, 24, CREAM), (560, 180, 24, BLUSH), (300, 940, 20, CREAM), (1060, 90, 24, CREAM), (770, 1240, 24, BLUSH), (1240, 900, 20, BLUSH), (225, 1220, 24, CREAM), (430, 1290, 20, CREAM), (560, 40, 22, CREAM), (20, 1010, 20, BLUSH), (850, 1200, 20, CREAM), (1080, 1230, 22, BLUSH)]:
        add(daisy(rg, z, c), x, y, rg.uniform(0, 40), 1, r=50)

    # 8. those who live here
    add(parrot(rg), 330, 150, 4, 1.06, r=420)
    add(toucan(rg), 905, 480, -4, 1.0, r=320)
    add(parrot(rg), 985, 1090, -4, 0.98, True, r=420)
    add(hummer(rg), 716, 590, 6, 0.86, r=190)
    add(heron(rg), 96, 1168, 0, 1.0, r=260)
    add(moth(rg), 180, 430, -22, 1.0, r=90)
    add(moth(rg, BLUSH, CREAM), 1160, 200, 28, 0.9, r=90)
    return S, items


def paper():
    S, items = wallpaper()
    a = raster(f'<rect width="{S}" height="{S}" fill="{CORAL}"/>' + "".join(items), S, S, 1024, 1024)
    # block-printed on laid paper: the ink lies uneven, the sheet has lines
    y = np.arange(1024)[:, None]
    ink = 1 + noise(1024, 1024, 7, 1, 4) * 0.028 + noise(1024, 1024, 170, 2, 2) * 0.022 + np.sin(y * 2 * np.pi / 4) * 0.008
    save("paper", a * ink[..., None], 84)


# ---------------------------------------------------------------- the view


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def ramp(t, stops):
    """Colours along t. stops: [(place, hex), ...]"""
    xs = [q[0] for q in stops]
    cs = np.array([[int(q[1][i : i + 2], 16) / 255 for i in (1, 3, 5)] for q in stops])
    return np.stack([np.interp(t, xs, cs[:, k]) for k in range(3)], -1)


def mix(a, b, t):
    return a * (1 - t[..., None]) + np.asarray(b) * t[..., None]


def hexc(h):
    return np.array([int(h[i : i + 2], 16) / 255 for i in (1, 3, 5)])


def data_uri(a):
    f = io.BytesIO()
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").save(f, "PNG")
    return "data:image/png;base64," + base64.b64encode(f.getvalue()).decode()


def view():
    """The garden as it stands right outside the window, in life size: a daisy
    that looks in. It is a photograph, taken in Blender with the garden's own
    plants and its own sun, so what is out there and what is seen from in here
    are one and the same evening."""
    import bpy
    from mathutils import Matrix

    import plants as P
    from kit import Module, to_blender

    W, H, rg = 672, 1024, random.Random(11)
    X, Y, wide, high, z0 = 3.05, 5.0, 1.05, 1.6, -2.25      # the window, as surf.py has it, and the pane
    M = Module("view")

    def stands(plant, top, at, turn=0.0, lean=(0, 0)):
        """A plant whose top is to come to a certain height."""
        h = max(v[1] for v in plant.verts)
        M.grow(plant, (at[0], top - h, at[1]), turn, 1.0, lean)

    def white(L, w, droop, tint):
        """A petal of hers from close by, along +x: two furrows all the way out,
        and three small teeth at the end."""
        v, t, q, n, across = [], [], [], 16, (-1, -0.72, -0.36, 0, 0.36, 0.72, 1)
        for i in range(n + 1):
            k = i / n
            ww = w * 0.5 * (0.40 + 0.60 * math.sin(min(1, k * 1.45) * math.pi / 2)) * (1 - max(0, (k - 0.74) / 0.26) ** 2.6 * 0.34)
            for s in across:
                x = L * (k - 0.055 * k**6 * s * s) + (0.018 * L * math.cos(s * 7.6) if i == n else 0)
                v.append((x, 0.10 * math.sin(k * 1.6) * L - droop * L * k * k + w * (0.055 * math.cos(s * 8.7) * math.sin(k * 3) - 0.07 * s * s), s * ww))
                t.append(P.paint(tint) * (0.90 + 0.10 * k) * (1 if abs(math.cos(s * 4.35)) > 0.3 else 0.95))
        for i in range(n):
            for j in range(6):
                c = i * 7 + j
                q.append((c, c + 1, c + 8, c + 7))
        return P.Plant().add(v, q, t, "petal")

    # the one who looks in
    at, look, r = np.array([3.085, 4.945, -2.82]), np.array([0.30, 0.34, 1.0]), 0.445
    face, she = P.toward(look), P.Plant()
    for i in range(21):
        c = P.turn("y", 2 * math.pi * (i + rg.uniform(-0.24, 0.24)) / 21)
        she.put(white(r * rg.uniform(0.77, 0.87), r * 0.272, rg.uniform(-0.03, 0.16), rg.choice(["#fdfbf2", "#faf7ea", "#fffdf6"])), c @ np.array([r * 0.22, rg.uniform(0, 0.012), 0]), c)
    for i in range(330):      # her middle is a flower for every dot
        k = math.sqrt((i + 0.5) / 330)
        p = np.array([math.cos(i * 2.39996) * k * r * 0.32, r * (0.15 * math.sqrt(1 - 0.9 * k * k) - 0.05 * math.exp(-(k / 0.3) ** 2)), math.sin(i * 2.39996) * k * r * 0.32])
        she.put(P.dome(r * 0.0185, r * 0.030, "#ffe147" if k > 0.42 else "#ecd03c", "#e79a14", 2, 6, mat="petal"), p)
    she.put(P.dome(r * 0.31, r * 0.13, "#b87a10", "#b87a10", 4, 24, mat="petal"))
    she.put(P.dome(r * 0.36, r * 0.22, "#466f2a", "#5f8a3a", 5, 20, mat="leaf"), (0, -0.012, 0), P.turn("x", math.pi))
    o = P.Plant()
    o.put(P.tube([(2.76, -0.1, -3.0), (2.90, 2.3, -2.95), (3.04, 4.05, -2.97), (3.075, 4.66, -2.95), tuple(at - face @ np.array([0, 0.05, 0]))], [0.045, 0.042, 0.036, 0.033, 0.042], 10, "#4f8a2c", "#7fae45"))
    M.grow(o.put(she, at, face))
    # and a friend of hers, who is not open yet
    bud = P.Plant()
    bud.put(P.tube([(0, -5, 0), (0.05, -2, 0), (0.02, -0.5, 0), (0, 0, 0)], [0.034, 0.032, 0.026, 0.03], 8, "#4f8a2c", "#7fae45"))
    bud.put(P.dome(0.112, 0.085, "#d9cf98", "#fbf6dc", 7, 26, 0.05, rg)).put(P.dome(0.124, 0.14, "#4c7a2c", "#7ba848", 6, 26, 0.03, rg, mat="leaf"), (0, 0.006, 0), P.turn("x", math.pi))
    M.grow(bud, (2.645, 5.46, -3.20), 0, 1.0, (10, -6))
    # blades of grass that cross the window, near ones and far ones
    for x, top, z, w, lean, curl, yaw in ((2.66, 5.05, -2.62, 0.115, 0.03, 0.9, 160), (3.50, 5.62, -2.72, 0.100, 0.02, 0.7, 20), (2.84, 6.3, -3.3, 0.095, 0.05, 0.5, 200), (3.30, 6.6, -3.6, 0.11, -0.05, 0.6, -20),
            (3.62, 6.1, -3.1, 0.12, 0.06, 1.0, 170), (2.48, 6.0, -3.0, 0.10, 0.02, 0.8, 10)):
        stands(P.blade(5.6, w, lean, curl, math.radians(yaw), "#3f7a24", "#a5cc46", 12, 0.3, 0.5), top, (x, z))
    for i in range(46):
        z = -3.6 - 7.5 * rg.random() ** 1.3
        s = 0.9 + (-z - 3) * 0.16
        stands(P.blade(rg.uniform(3.5, 6), rg.uniform(0.08, 0.13), rg.uniform(-0.12, 0.2), rg.uniform(0.4, 1.3), rg.uniform(0, 6.28), "#3a7020", rg.choice(["#9cc63f", "#b9cf5a", "#86b53a"]), 8),
            rg.uniform(4.5, 6.4), (X + rg.uniform(-1, 1) * s, z))
    for x, top, z in ((3.50, 5.72, -4.9), (2.72, 5.16, -5.2), (3.80, 5.35, -5.6), (3.02, 6.00, -6.2), (2.30, 5.7, -5.9), (4.05, 5.9, -7.0)):
        stands(P.timothy(rg, 7.5), top, (x, z), rg.uniform(0, 360))
    # what else is in flower out there, further off than the eye can hold on to
    for make, x, top, z in ((P.buttercup, 2.72, 4.72, -4.2), (P.buttercup, 3.52, 4.86, -5.2), (P.clover, 3.46, 4.52, -3.75), (P.clover, 2.60, 4.40, -4.9), (P.clover, 3.05, 4.35, -6.0), (P.cornflower, 2.52, 5.08, -5.4),
            (P.cornflower, 3.80, 5.20, -6.8), (P.harebell, 3.33, 5.28, -6.2), (P.parsley, 2.20, 6.15, -8.5), (P.parsley, 4.35, 5.9, -9.5), (P.parsley, 3.30, 5.5, -11), (P.poppy, 2.05, 5.0, -8.0)):
        stands(make(rg), top, (x, z), rg.uniform(0, 360))
    for i in range(34):
        z = -6 - 12 * rg.random()
        stands(P.daisy(rg, 6.0, 0.44, (0.3, 0.9, 0.8), False), rg.uniform(3.8, 5.3) - 0.03 * z, (X + rg.uniform(-1, 1) * (1.0 - z * 0.14), z), 0)
    # a ladybird on her way to the middle
    dx, dy = 0.185, -0.235
    M.stack.append(M.stack[-1] @ Matrix.Translation(tuple(at + np.array([dx, dy, 0]) - np.array([0, 0, 1]) * (look[0] * dx + look[1] * dy) + face @ np.array([0, 0.030, 0])))
        @ Matrix(face.tolist()).to_4x4() @ Matrix.Rotation(math.radians(212), 4, "Y") @ Matrix.Scale(0.062, 4))
    M.ball(1.0, (0, 0.20, 0), "red_gloss", seg=26, rings=16, squash=0.70, tint="#ff5a34")
    M.ball(0.50, (0, 0.14, 0.88), "black_gloss", seg=16, rings=10, squash=0.8)
    M.tube([(0, 0.91, 0.72), (0, 0.925, 0), (0, 0.76, -0.64), (0, 0.5, -0.9)], 0.028, "black_gloss", seg=5)
    for s in (-1, 1):
        M.ball(0.14, (s * 0.27, 0.32, 1.14), "white_gloss", seg=8, rings=6)
        M.tube([(s * 0.14, 0.34, 1.26), (s * 0.30, 0.52, 1.56), (s * 0.46, 0.46, 1.74)], 0.035, "black_gloss", seg=4)
        for z in (0.55, 0.05, -0.5):
            M.tube([(s * 0.6, 0.0, z), (s * 1.12, 0.02, z * 1.25), (s * 1.32, -0.36, z * 1.45)], 0.05, "black_gloss", seg=4)
        for a, b, q in ((0.46, 0.44, 0.19), (0.64, -0.22, 0.19), (0.34, -0.70, 0.17)):
            M.ball(q, (s * a, 0.20 + 0.70 * math.sqrt(max(0, 1 - a * a - b * b)), b), "black_gloss", seg=12, rings=8, squash=0.45)
    M.stack.pop()
    M.build()

    # the camera stands in the room; the pane is exactly its picture
    sc, far = bpy.context.scene, 7.0
    c = bpy.data.cameras.new("cam")
    c.sensor_fit, c.angle = "VERTICAL", 2 * math.atan(high / 2 / far)
    c.dof.use_dof, c.dof.focus_distance = True, far + 0.53
    c.dof.aperture_fstop = c.lens / 1000 / 0.42              # a lens 0.42 m across
    o = bpy.data.objects.new("cam", c)
    o.location = to_blender((X, Y, z0 + far))
    o.rotation_euler = (to_blender((X, Y, z0)) - o.location).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(o)
    sc.camera = o
    M._cycles(int(os.environ.get("VIEW_RAYS", 160)))
    sc.cycles.use_denoising, sc.cycles.transmission_bounces = True, 4
    M._show(("key", "sky"))
    M.bg.inputs[1].default_value, M.hue.inputs[1].default_value = 0.62, (0.62, 0.74, 0.95)
    M.key.data.energy, M.key.data.color = 3.1416 * 7.6, (1.0, 0.62, 0.28)
    r = sc.render
    r.resolution_x, r.resolution_y, r.film_transparent = W, H, True
    r.image_settings.file_format, r.image_settings.color_mode = "OPEN_EXR", "RGBA"
    with tempfile.TemporaryDirectory() as d:
        r.filepath = os.path.join(d, "view.exr")
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(r.filepath)
        a = np.empty(W * H * 4, np.float32)
        im.pixels.foreach_get(a)
    a = a.reshape(H, W, 4)[::-1]

    # behind it all the trees at the end of the garden, with the sun in them:
    # every chink a round patch of light, as a lens sees it
    x, y = np.meshgrid((np.arange(W) + 0.5) / H, (np.arange(H) + 0.5) / H)
    sunx, suny = 0.60, 0.13
    d = np.hypot(x - sunx, (y - suny) * 0.9)
    dark = ramp(np.clip(y * 0.9 + 0.22 * noise(W, H, 3, 5, 2), 0, 1), [(0, "#4a6a2c"), (0.45, "#2f5526"), (0.8, "#1d3d20"), (1, "#16301c")]) ** 2.2
    back = dark * 0.9 + np.exp(-(d / 0.55) ** 2)[..., None] * np.array([1.15, 0.54, 0.10]) + np.exp(-(d / 0.20) ** 2)[..., None] * np.array([2.1, 1.22, 0.34])
    for _ in range(120):
        q, far_ = rg.uniform(0, 6.28), abs(rg.gauss(0, 0.42))
        bx, by, br = sunx + math.cos(q) * far_, suny + math.sin(q) * far_ * 1.1, rg.uniform(0.026, 0.062)
        t = np.hypot(x - bx, y - by) / br
        edge = smooth(1.04, 0.94, t) * (0.72 + 0.40 * smooth(0.6, 0.98, t))
        k = rg.uniform(0.25, 1.0) * math.exp(-far_ * 2.2)
        back = back + edge[..., None] * np.array([1.45, 0.84 + 0.2 * rg.random(), 0.22]) * k
    a = a[..., :3] + (1 - np.clip(a[..., 3:], 0, 1)) * back
    a = a + np.exp(-(d / 0.42) ** 2)[..., None] * np.array([0.30, 0.155, 0.035])      # and it gets into the lens
    grey = (a @ np.array([0.30, 0.55, 0.15]))[..., None]
    a = 1 - np.exp(-np.maximum(grey + (a - grey) * 1.22, 0) * 0.80)
    save("view", np.where(a <= 0.0031308, a * 12.92, 1.055 * np.maximum(a, 1e-8) ** (1 / 2.4) - 0.055), 90)


# ---------------------------------------------------------------- stove tiles

COBALT, COBALT_D, COBALT_L, GLAZE = "#2f5aa6", "#1c3873", "#9db6dc", "#f6f1e2"


def sea_picture(k, rg):
    """Nine small sea pictures in a 100 by 100 box, painted in one blue."""
    line = lambda d, w=2.2, c=COBALT_D, o=1.0: path(d, "none", c, w, o)
    water = "".join(line(f"M{x} {y}q4 -4 8 0t8 0", 1.8, COBALT, 0.9) for x, y in ((8, 80), (30, 84), (56, 80), (76, 85), (20, 91), (46, 92), (66, 93)))
    if k == 0:  # a full-rigged ship
        g = path("M20 66L82 66Q78 80 68 80L32 80Q24 78 20 66Z", COBALT, COBALT_D, 2) + line("M34 66L34 18M52 66L52 10M70 66L70 22M20 66L8 58")
        for x, tops in ((34, (22, 36, 50)), (52, (14, 30, 47)), (70, (27, 40, 53))):
            for i, y in enumerate(tops):
                w = 7 + i * 2
                g += path(f"M{x - w} {y}L{x + w} {y}Q{x + w + 5} {y + 7} {x + w} {y + 12}L{x - w} {y + 12}Q{x - w + 5} {y + 6} {x - w} {y}Z", COBALT_L, COBALT_D, 1.5)
        return g + path("M52 10l14 3l-14 4Z", COBALT_D) + water
    if k == 1:  # a whale, pleased with itself
        g = path("M10 60C12 38 40 30 62 40C74 46 80 54 88 46C84 40 82 30 76 24C86 24 92 30 94 36C98 30 102 28 104 28C104 42 98 54 88 64C76 78 50 82 30 78C16 76 10 70 10 60Z", COBALT, COBALT_D, 2)
        g += path("M14 66C30 72 56 74 76 66C66 78 44 80 30 77C20 75 15 71 14 66Z", GLAZE, COBALT_D, 1.4) + disc(27, 57, 2.6, GLAZE) + disc(27, 57, 1.3, COBALT_D) + line("M38 32C36 20 26 16 20 20M40 32C42 18 52 14 58 19M39 30L39 16", 2)
        return g + water
    if k == 2:  # a fish
        g = path("M10 50C24 30 52 28 72 48L92 34Q86 50 93 66L72 53C52 74 24 70 10 50Z", COBALT_L, COBALT_D, 2.2) + path("M36 34Q48 20 60 36Z", COBALT, COBALT_D, 1.6) + path("M40 66Q48 76 56 63Z", COBALT, COBALT_D, 1.6)
        for x in range(3):
            for y in range(4):
                g += line(f"M{38 + x * 10} {40 + y * 6}q4 3 0 6", 1.6, COBALT)
        return g + line("M29 37Q35 50 28 62") + disc(20, 47, 2.8, COBALT_D) + line("M78 44L88 40M79 50L90 50M78 56L88 60", 1.4)
    if k == 3:  # a lighthouse
        g = path("M42 28L58 28L64 78L36 78Z", GLAZE, COBALT_D, 2) + path("M41 38L59 38L60.5 50L39.5 50ZM38.4 60L61.6 60L63 71L37 71Z", COBALT) + path("M43 16L57 16L57 28L43 28Z", COBALT_L, COBALT_D, 1.8) + path("M40 16L50 7L60 16Z", COBALT_D)
        return g + line("M38 21L12 13M38 24L10 25M62 21L88 13M62 24L90 25", 2, COBALT) + path("M22 82Q30 72 40 78Q52 72 62 78Q72 74 80 83Z", COBALT, COBALT_D, 1.6) + water
    if k == 4:  # a crab
        g = path("M28 54Q30 36 50 36Q70 36 72 54Q68 70 50 70Q32 70 28 54Z", COBALT, COBALT_D, 2.2)
        for sx in (-1, 1):
            X = lambda v: n1(50 + sx * v)
            for i in range(3):
                g += line(f"M{X(19)} {56 + i * 4}L{X(32 + i)} {52 + i * 8}L{X(37)} {62 + i * 9}", 2.4)
            g += line(f"M{X(17)} 42L{X(30)} 32", 3) + path(f"M{X(26)} 34Q{X(24)} 16 {X(40)} 14Q{X(34)} 22 {X(36)} 26Q{X(42)} 24 {X(44)} 19Q{X(46)} 34 {X(30)} 38Z", COBALT_L, COBALT_D, 1.8)
            g += line(f"M{X(7)} 37L{X(8)} 29") + disc(50 + sx * 8, 28, 3, COBALT_D)
        return g + line("M40 58Q50 64 60 58", 1.8, GLAZE) + water
    if k == 5:  # an anchor with its rope
        return line("M50 24L50 84M34 34L66 34", 5) + line("M18 62Q24 86 50 86Q76 86 82 62", 5) + path("M12 68L19 54L27 67ZM73 67L81 54L88 68Z", COBALT_D) + f'<circle cx="50" cy="17" r="7" fill="none" stroke="{COBALT_D}" stroke-width="4"/>' + line("M52 12C76 4 84 22 66 32C44 44 30 46 40 58C50 70 74 58 72 50", 2.6, COBALT)
    if k == 6:  # a great wave
        g = path("M6 84C10 50 34 22 62 20C84 19 94 36 88 50C84 42 74 38 66 42C54 48 54 66 70 74C80 79 90 80 96 84Z", COBALT, COBALT_D, 2.2)
        for i in range(5):
            g += line(f"M{14 + i * 7} 82C{18 + i * 7} {60 - i * 2} {32 + i * 5} {40 - i * 2} {54 + i * 3} {30 + i * 1.4}", 1.8, COBALT_L)
        for x, y, r in ((88, 51, 4), (94, 45, 3), (83, 45, 3.4), (90, 58, 2.6), (97, 53, 2.2), (78, 41, 3)):
            g += disc(x, y, r, GLAZE, stroke=COBALT_D, w=1.4)
        return g + water
    if k == 7:  # someone riding one
        g = path("M4 74C24 66 60 66 98 48L98 90L4 90Z", COBALT_L) + path("M22 70Q50 72 80 56Q78 64 56 72Q34 78 22 70Z", COBALT_D) + line("M46 66L44 50L54 40M58 63L62 52L54 40M54 40L56 24", 4.4) + line("M55 28L36 34M55 28L74 20", 3.4) + disc(57, 16, 7, GLAZE, stroke=COBALT_D, w=2.2)
        return g + disc(59.5, 15, 1.2, COBALT_D) + line("M8 78q8 -5 16 0t16 0t16 -2t16 -4", 2, COBALT) + line("M10 86q8 -5 16 0t16 0t16 -1t16 -3", 2, COBALT)
    g = ""  # a starfish
    for i in range(5):
        g += put(path("M0 0C-11 -10 -8 -30 0 -38C8 -30 11 -10 0 0Z", COBALT_L, COBALT_D, 2) + "".join(disc(0, -8 - j * 7, 1.9 - j * 0.2, COBALT_D) for j in range(4)), 50, 52, i * 72 + 8)
    return g + disc(50, 52, 6, COBALT_L) + disc(50, 52, 2.4, COBALT_D)


def tiles():
    N, rg = 512, random.Random(9)
    c, g = N / 3, f'<rect width="{N}" height="{N}" fill="#c9bda4"/>'
    order = [6, 0, 4, 3, 1, 7, 8, 5, 2]
    for j in range(3):
        for i in range(3):
            tone = rg.choice([GLAZE, "#f3ecd9", "#f8f4e8", "#efe9d8"])
            x, y = i * c, j * c
            g += f'<rect x="{n1(x + 2)}" y="{n1(y + 2)}" width="{n1(c - 4)}" height="{n1(c - 4)}" rx="3" fill="{tone}"/>'
            g += path(f"M{n1(x + 4)} {n1(y + c - 5)}L{n1(x + 4)} {n1(y + 4)}L{n1(x + c - 5)} {n1(y + 4)}", "none", "#ffffff", 2.4, 0.9) + path(f"M{n1(x + 5)} {n1(y + c - 4)}L{n1(x + c - 4)} {n1(y + c - 4)}L{n1(x + c - 4)} {n1(y + 5)}", "none", "#b9ad95", 2.4, 0.8)
            for k in range(4):
                corner = path("M8 20C8 12 12 8 20 8M12 26Q18 24 16 17Q24 18 26 12", "none", COBALT, 2.2) + disc(10, 10, 3, COBALT_D) + disc(24, 22, 2, COBALT)
                g += put(put(corner, -c / 2, -c / 2), x + c / 2, y + c / 2, k * 90)
            a = rg.uniform(-3, 3)
            g += f'<g transform="translate({n1(x + c / 2)} {n1(y + c / 2)}) rotate({n1(a)}) scale(1.06) translate(-50 -50)">{sea_picture(order[j * 3 + i], rg)}</g>'
            d = ""
            for _ in range(5):  # the glaze has cracked a little
                px, py = x + rg.uniform(8, c - 8), y + rg.uniform(8, c - 8)
                d += f"M{n1(px)} {n1(py)}"
                for _ in range(4):
                    px, py = min(max(px + rg.uniform(-16, 16), x + 5), x + c - 5), min(max(py + rg.uniform(-16, 16), y + 5), y + c - 5)
                    d += f"L{n1(px)} {n1(py)}"
            g += path(d, "none", "#8d7f66", 0.7, 0.35)
    a = raster(g, N, N, N, N)
    save("tiles", a * (1 + noise(N, N, 9, 4, 3) * 0.025)[..., None], 86)


# ---------------------------------------------------------------- the rug


def rug():
    """A flat weave: every shape climbs in steps, because the threads do."""
    W, H, k = 168, 112, 6
    TEAL, CRM, COR, MUS, DRK = (hexc(h) for h in ("#245b60", "#f0e2c4", "#cc5f4b", "#d9a240", "#2b2a35"))
    a = np.empty((H, W, 3))
    a[:] = TEAL
    X, Y = np.meshgrid(np.arange(W), np.arange(H))
    e = np.minimum(np.minimum(X, W - 1 - X), np.minimum(Y, H - 1 - Y))

    def put_px(mask, c):
        a[mask] = c

    put_px(e < 14, CRM)
    put_px((e < 3) | ((e >= 14) & (e < 16)), DRK)
    put_px((e == 3) | (e == 13), MUS)
    # the running wave in the border, eight threads high
    scroll = ["....####....", "..##....##..", ".##.###..##.", ".#.##.#...#.", ".#.#......##", ".##.......##", "############", "############"]
    n = len(scroll[0])
    for side in range(4):
        L = W if side % 2 == 0 else H
        for t in range(8, L - 8):
            for r in range(8):
                if scroll[r][(t - 8) % n] == "#":
                    d = 5 + r if side in (2, 1) else 5 + r
                    x, y = [(t, d), (W - 1 - d, t), (L - 1 - t, H - 1 - d), (d, L - 1 - t)][side]
                    if e[y, x] == d:
                        a[y, x] = TEAL if side % 2 == 0 else COR
    # three stepped medallions on the field
    for m, (cx, c0, c1) in enumerate([(42, COR, CRM), (84, MUS, COR), (126, COR, CRM)]):
        q = np.abs(X - cx + 0.5) // 2 * 2 + np.abs(Y - H / 2 + 0.5) // 2 * 2
        for lim, c in ((36, CRM if m % 2 else MUS), (34, DRK), (32, c0), (24, c1), (22, TEAL), (14, MUS if m != 1 else CRM), (8, DRK), (5, CRM)):
            put_px((q < lim) & (e >= 16), c)
        for sx in (-1, 1):
            for sy in (-1, 1):
                r = np.maximum(np.abs(X - cx - sx * 10 + 0.5), np.abs(Y - H / 2 - sy * 10 + 0.5))
                put_px((r < 3) & (e >= 16), c1 if m % 2 else TEAL)
    # little fish swim in the corners between them
    fish = ["..###...#", ".######.#", "##.######", ".######.#", "..###...#"]
    for cx, cy, f in ((63, 27, 1), (105, 27, -1), (63, 84, -1), (105, 84, 1), (22, 25, 1), (146, 25, -1), (22, 86, -1), (146, 86, 1)):
        for r, row in enumerate(fish):
            for q, ch in enumerate(row):
                if ch == "#":
                    x, y = cx + (q - 4) * f, cy + r - 2
                    if e[y, x] >= 16 and np.allclose(a[y, x], TEAL):
                        a[y, x] = CRM if r != 2 else MUS
    a = a.repeat(k, 0).repeat(k, 1)
    h, w = a.shape[:2]
    y, x = np.arange(h)[:, None], np.arange(w)[None, :]
    rib = 0.90 + 0.10 * np.abs(np.sin(x * np.pi / 3)) + 0.03 * np.sin(y * np.pi / 1.5)
    # wool from different dye baths, and a worn path across the middle
    bath = 1 + np.repeat(np.random.default_rng(3).normal(0, 0.035, (H * 2, 1)), k // 2, 0)[:h] + noise(w, h, 9, 5, 4) * 0.045
    worn = np.exp(-(((y / h - 0.52 - 0.10 * np.sin(x / w * 5)) / 0.16) ** 2)) * 0.20 * (0.7 + 0.5 * noise(w, h, 24, 6, 3))
    a = a * (rib * bath)[..., None]
    a = mix(a, hexc("#cdb894"), np.clip(worn, 0, 0.4))
    save("rug", a, 82)


# ---------------------------------------------------------------- longboards


def planks(w, h, seed, tones, joints):
    """Glued strips of wood, grain along the board."""
    x, y = np.arange(w) / w, np.arange(h)[:, None] / h
    rng = np.random.default_rng(seed)
    a, edge = np.empty((h, w, 3)), np.zeros((h, w))
    idx = np.searchsorted(joints, x)
    base = np.array([hexc(tones[i % len(tones)]) * rng.uniform(0.92, 1.08) for i in range(len(joints) + 1)])
    a[:] = base[idx]
    g = np.random.default_rng(seed + 1).random((40, 900)).astype(np.float32)
    yy = y[:, 0] * 39
    yi = np.minimum(yy.astype(int), 38)
    f = (yy - yi)[:, None]
    f = f * f * (3 - 2 * f)
    fib = (g[yi] * (1 - f) + g[yi + 1] * f)[:, (x * 899).astype(int)]
    ring = np.sin((x[None, :] * 60 + idx[None, :] * 2.3 + noise(w, h, 3, seed + 2, 3) * 5.0) * 2.2)
    a *= (0.90 + fib * 0.16 + ring * 0.045)[..., None]
    for j in joints:
        edge = np.maximum(edge, np.exp(-(((x - j) * w / 1.1) ** 2))[None, :])
    return a * (1 - edge * 0.45)[..., None]


def decks():
    W, H, c, rg = 1024, 1024, 1024 / 3, random.Random(12)
    cw = [341, 342, 341]
    cols = [
        planks(cw[0], H, 31, ["#a8552f", "#8f4325", "#b9683b", "#9c4c2a"], [0.12, 0.24, 0.35, 0.44, 0.56, 0.65, 0.76, 0.88]),
        planks(cw[1], H, 32, ["#e9cf9c", "#e3c58e", "#eed7aa"], [0.2, 0.36, 0.64, 0.8]),
        planks(cw[2], H, 33, ["#5e2e1e", "#d9b27c", "#6b3422", "#d2a870"], [0.10, 0.17, 0.30, 0.37, 0.48, 0.52, 0.63, 0.70, 0.83, 0.90]),
    ]
    base = np.concatenate(cols, 1)
    g = f'<image href="{data_uri(base)}" width="{W}" height="{H}"/>'
    mid = [c * 0.5, c * 1.5, c * 2.5]

    # 1. cedar, blue nose with chevrons, a sun over a wave
    x0, m = 0, mid[0]
    for dx, w, col in ((-5, 4, CREAM), (0, 3.4, "#3a1c12"), (5, 4, CREAM)):
        g += path(f"M{n1(m + dx)} 0L{n1(m + dx)} 1024", "none", col, w)
    for i, (y, col) in enumerate([(300, CREAM), (288, NAVY), (214, CREAM), (202, MUSTARD), (182, CREAM), (170, NAVY)]):
        g += path(f"M{x0} -10L{n1(x0 + c)} -10L{n1(x0 + c)} {y - 74}Q{n1(m + 60)} {y - 22} {n1(m)} {y}Q{n1(m - 60)} {y - 22} {x0} {y - 74}Z", col)
    g += path(f"M{x0} 930L{n1(x0 + c)} 930L{n1(x0 + c)} 1030L{x0} 1030Z", "#5a2917") + path(f"M{x0} 930L{n1(x0 + c)} 930M{x0} 918L{n1(x0 + c)} 918", "none", CREAM, 5)
    R = 62
    g += f'<g transform="translate({n1(m)} 420) scale(1.42 .85)">' + disc(0, 0, R, CREAM) + disc(0, 0, R - 6, NAVY) + disc(0, 0, R - 9, CREAM) + disc(8, -14, 21, MUSTARD)
    for i in range(12):
        an = math.radians(i * 30)
        g += path(f"M{n1(8 + math.cos(an) * 25)} {n1(-14 + math.sin(an) * 25)}L{n1(8 + math.cos(an) * 33)} {n1(-14 + math.sin(an) * 33)}", "none", OCHRE, 3.4)
    g += path("M-51 14C-40 -14 -14 -26 8 -14C20 -7 20 6 12 10C10 2 0 0 -4 8C-8 20 14 26 50 14C40 44 14 54 -4 53C-30 51 -46 36 -51 14Z", LAKE) + path("M-46 24C-34 4 -18 -6 -2 -4M-38 36C-24 22 -14 16 -10 16", "none", "#a9cfdd", 3) + "</g>"

    # 2. balsa under ivory lacquer, racing stripes to one side
    x0, m = c, mid[1]
    g += f'<rect x="{n1(x0)}" y="0" width="{n1(c)}" height="1024" fill="#f6ead0" opacity=".80"/>'
    for dx, w, col in ((-74, 46, "#2f8f8c"), (-42, 7, CREAM), (-34, 9, CORAL_D), (-20, 12, MUSTARD), (46, 5, "#2f8f8c")):
        g += f'<rect x="{n1(m + dx)}" y="0" width="{w}" height="1024" fill="{col}"/>'
    g += path(f"M{n1(m)} 0L{n1(m)} 1024", "none", "#6b3d22", 4)
    g += path(f"M{n1(x0)} -10L{n1(x0 + c)} -10L{n1(x0 + c)} 96Q{n1(m)} 176 {n1(x0)} 96Z", CORAL_D) + path(f"M{n1(x0)} 108Q{n1(m)} 188 {n1(x0 + c)} 108", "none", NAVY, 6)
    g += f'<g transform="translate({n1(m)} 330) scale(1.5 .9)">' + disc(0, 0, 47, NAVY) + disc(0, 0, 42, CREAM) + f'<text x="0" y="27" font-family="Caladea" font-weight="700" font-size="76" text-anchor="middle" fill="{NAVY}">7</text></g>'
    g += path(f"M{n1(x0)} 960L{n1(x0 + c)} 960L{n1(x0 + c)} 1030L{n1(x0)} 1030Z", "#6b3422") + path(f"M{n1(x0)} 956L{n1(x0 + c)} 956", "none", MUSTARD, 6)

    # 3. mahogany and balsa, one bold diagonal
    x0, m = c * 2, mid[2]
    for y, w, col in ((560, 128, CREAM), (560, 108, LAKE), (560, 60, MUSTARD), (560, 40, CORAL_D)):
        g += path(f"M{n1(x0)} {y + 120 + w / 2}L{n1(x0 + c)} {y - 120 + w / 2}L{n1(x0 + c)} {y - 120 - w / 2}L{n1(x0)} {y + 120 - w / 2}Z", col)
    g += path(f"M{n1(x0)} -10L{n1(x0 + c)} -10L{n1(x0 + c)} 128L{n1(m)} 176L{n1(x0)} 128Z", CREAM) + path(f"M{n1(x0)} -10L{n1(x0 + c)} -10L{n1(x0 + c)} 108L{n1(m)} 156L{n1(x0)} 108Z", LAKE)
    for i in range(-3, 4):
        g += path(f"M{n1(m)} 150L{n1(m + i * 42)} -10", "none", MUSTARD, 5)
    g += path(f"M{n1(x0)} 940L{n1(m)} 900L{n1(x0 + c)} 940L{n1(x0 + c)} 1030L{n1(x0)} 1030Z", CREAM) + path(f"M{n1(x0)} 958L{n1(m)} 918L{n1(x0 + c)} 958L{n1(x0 + c)} 1030L{n1(x0)} 1030Z", LAKE)
    a = raster(g, W, H, W, H)

    # sixty summers: wax, scratches, one honest repair
    rng = np.random.default_rng(4)
    x, y = np.meshgrid(np.arange(W), np.arange(H))
    wax = np.clip(noise(W, H, 9, 41, 4) * 0.5 + 0.1, 0, 1) * smooth(0.30, 0.45, y / H) * smooth(0.92, 0.80, y / H)
    a = mix(a, hexc("#efe6d2"), wax * 0.20)
    scr = np.zeros((H, W))
    for _ in range(90):
        px, py, l, k = rng.uniform(0, W), rng.uniform(0, H), rng.uniform(20, 120), rng.uniform(-0.25, 0.25)
        for t in np.arange(0, l, 0.6):
            xx, yy = int(px + t * k) % W, int(py + t) % H
            scr[yy, xx] = max(scr[yy, xx], rng.uniform(0.3, 0.9))
    a = mix(a, hexc("#fff4dc"), scr * 0.30)
    a *= (1 + noise(W, H, 5, 42, 4) * 0.05)[..., None]
    a *= np.array([1.0, 0.975, 0.92])  # varnish yellows
    save("decks", a, 86)


# ---------------------------------------------------------------- small prints

# name: (x, y, w, h) in the 1024 atlas. surf.py reads this table.
CELLS = {
    "founder": (4, 4, 300, 380),
    "skerry": (312, 4, 300, 216),
    "chart": (620, 4, 272, 200),
    "moths": (900, 4, 120, 160),
    "news": (4, 392, 180, 250),
    "dial": (192, 392, 170, 170),
    "barometer": (370, 392, 150, 150),
    "ring": (528, 392, 240, 240),
    "ananas": (776, 212, 116, 160),
    "summer": (900, 172, 120, 92),
    "card1": (900, 272, 120, 84),
    "card2": (900, 364, 120, 84),
    "sign": (312, 228, 300, 150),
    "letter": (620, 212, 100, 150),
    "seed": (728, 212, 40, 56),
    "chest": (4, 650, 512, 176),
    "book": (524, 640, 250, 170),
    "radio": (782, 456, 238, 140),
    "frieze": (4, 834, 256, 64),
    "lid": (268, 834, 248, 64),
    "cover1": (782, 604, 110, 150),
    "cover2": (900, 604, 110, 150),
    "labels": (660, 818, 110, 128),
    "blind": (782, 762, 228, 120),
    "stamp": (192, 570, 60, 72),
    "spines": (4, 904, 510, 116),
    "gauge": (524, 956, 496, 34),
    "hopptorn": (778, 890, 240, 58),
}

# In the cellar's atlas: a photograph (x, y), and where a flower is drawn (x0, y0, x1, y1).
CELLAR = {"photo": (856, 862), "flower": (692, 622, 726, 704)}

# The books' backs, side by side in "spines": title, cloth, ink, and how it is
# bound (b raised bands, l a pasted label, p plain, o an ornament).
SPINES = [
    ("VÅGOR  I", "#23564a", "#e9c46a", "b"), ("VÅGOR  II", "#23564a", "#e9c46a", "b"), ("VÅGOR  III", "#23564a", "#e9c46a", "b"),
    ("TÅNG", "#6d7d3f", "#fdf1d8", "p"), ("HAVET", "#24507a", "#f0d7a8", "o"), ("Fisk jag mött", "#b9492f", "#fdf1d8", "l"),
    ("SALT", "#f0e6cf", "#b9492f", "p"), ("KNOPAR", "#5a3a28", "#e9c46a", "b"), ("Om maneter", "#a85a52", "#5b2430", "l"),
    ("ATLAS", "#6b1f28", "#e9c46a", "b"), ("Ö-LIV", "#e0a53a", "#3a2a1c", "o"), ("STILTJE", "#6f8f8c", "#f6e3b4", "p"),
    ("Ebb &amp; Flod", "#1f6f73", "#fdf1d8", "l"), ("MÅSAR", "#d9c493", "#24507a", "o"), ("BRÄNNING", "#c4622d", "#fdf1d8", "b"),
    ("Plask!", "#7a4a32", "#f0d7a8", "p"), ("DROPP", "#36506b", "#d9e6d8", "p"), ("STORM", "#2a2a33", "#d9c08a", "o"),
    ("Sjömansbiff", "#8c2f24", "#f6e3b4", "l"), ("LOTSEN", "#40604a", "#f0d7a8", "b"), ("Blöt", "#4b3a4a", "#e6c9a0", "p"),
    ("TORRT", "#b98c3f", "#6b2a1c", "l"), ("SJÖKORT", "#1d3c4e", "#e9c46a", "b"), ("Simma lugnt", "#c0563d", "#fdf1d8", "o"),
]

INK = "#2a2420"


def words(t, x, y, size, fill=INK, font="Caladea", weight=400, anchor="middle", italic=False, spacing=0, extra=""):
    return f'<text x="{n1(x)}" y="{n1(y)}" font-family="{font}" font-weight="{weight}" font-size="{size}" text-anchor="{anchor}" fill="{fill}"{" font-style=" + chr(34) + "italic" + chr(34) if italic else ""} letter-spacing="{spacing}" {extra}>{t}</text>'


def box(x, y, w, h, fill, r=0, stroke=None, sw=0, o=1.0):
    s = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
    return f'<rect x="{n1(x)}" y="{n1(y)}" width="{n1(w)}" height="{n1(h)}" rx="{r}" fill="{fill}"{s} opacity="{o}"/>'


def lines(x, y, w, n, step, rg, col=INK, h=1.6, last=0.6, o=0.75):
    """Text too small to read: rows of little dashes."""
    d = ""
    for i in range(n):
        px, end = x, x + w * (last if i == n - 1 else 1)
        while px < end - 4:
            l = min(rg.uniform(4, 15), end - px)
            d += f"M{n1(px)} {n1(y + i * step)}h{n1(l)}"
            px += l + 3.2
    return f'<path d="{d}" stroke="{col}" stroke-width="{h}" fill="none" opacity="{o}"/>'


def peg(x, y, s, suit, stripe=None, hat=None, board=None, moustache=False, arm=-30):
    """One of the turned wooden people who live here, front view. y: feet."""
    wood, dark = "#e8bd8a", "#c48f5d"
    g = ""
    if board:
        g += put(path("M0 6C-17 -50 -17 -150 0 -196C17 -150 17 -50 0 6Z", board[0]) + path("M-4 0C-9 -50 -9 -150 -4 -186L4 -186C9 -150 9 -50 4 0Z", board[1]) + path("M0 6L0 -196", "none", "#5b2f1f", 1.6) + path("M-9 -40C-15 -90 -13 -140 -3 -186", "none", "#fff", 2, 0.4), 38, 0, 5)
    g += path("M-19 0L-15 -70Q0 -78 15 -70L19 0Q0 5 -19 0Z", suit)
    if stripe:
        for i in range(5):
            y0 = -9 - i * 14
            w = 18.6 - i * 0.8
            g += path(f"M{n1(-w)} {y0}Q0 {y0 + 5} {n1(w)} {y0}L{n1(w - 0.4)} {y0 - 6.4}Q0 {n1(y0 - 1.4)} {n1(-w + 0.4)} {y0 - 6.4}Z", stripe)
    g += path("M8 -73Q17 -60 19 0Q12 3 5 3.4Q12 -40 8 -73Z", "#000", o=0.16)
    g += path("M-14 -64L-30 -40", "none", dark, 7) + path("M-14 -64L-30 -40", "none", wood, 4.6)
    g += path(f"M14 -64L33 {-64 - math.sin(math.radians(-arm)) * 20}", "none", dark, 7) + path(f"M14 -64L33 {-64 - math.sin(math.radians(-arm)) * 20}", "none", wood, 4.6)
    g += disc(0, -93, 21, wood) + path("M6 -113A21 21 0 0 1 10 -74.5Q17 -92 6 -113Z", dark, o=0.45)
    g += disc(-7, -94, 2.3, INK) + disc(7, -94, 2.3, INK) + disc(-12.5, -87, 4, "#e58f7a", o=0.55) + disc(12.5, -87, 4, "#e58f7a", o=0.55)
    if moustache:
        g += path("M0 -88C-5 -91 -11 -89 -16 -83C-20 -80 -23 -83 -22 -86C-24 -80 -19 -76 -13 -78C-7 -79 -3 -82 0 -83C3 -82 7 -79 13 -78C19 -76 24 -80 22 -86C23 -83 20 -80 16 -83C11 -89 5 -91 0 -88Z", "#4a2f20")
    if hat == "boater":
        g += path("M-31 -106Q0 -98 31 -106Q31 -111 0 -112Q-31 -111 -31 -106Z", "#e9cf92") + path("M-18 -109L-17 -125Q0 -130 17 -125L18 -109Q0 -104 -18 -109Z", "#f3dda6") + path("M-18 -109L-17.6 -116Q0 -111 17.6 -116L18 -109Q0 -104 -18 -109Z", CORAL_D)
    if hat == "cap":
        g += path("M-22 -95Q-22 -117 0 -118Q22 -117 22 -95Q0 -104 -22 -95Z", hat and stripe or PINE) + path("M-22 -95Q0 -104 22 -95", "none", CREAM, 2.4)
    if hat == "bow":
        g += path("M-16 -112Q-30 -124 -26 -106ZM-16 -112Q-6 -128 -4 -110Z", CORAL_D) + path("M-21 -95Q-20 -114 0 -115Q20 -114 21 -95Q12 -108 -4 -108Q-16 -106 -21 -95Z", "#6b4426")
    return put(g, x, y, 0, s)


def the_house(x, y, s, glow="#ffcf73"):
    """The house itself, as the daisies see it. They are a good deal taller."""
    g = path("M-34 0L-34 -40L34 -40L34 0Z", "#a8402a") + path("M-40 -40L-40 -84L52 -84L52 -40Z", "#e0a63e") + path("M-40 -84L0 -136L42 -84Z", "#d8a86a") + path("M-48 -80L0 -142L50 -80L44 -78L0 -132L-42 -78Z", "#7a4a3a")
    g += path("M-27 -108L-27 -140L-15 -140L-15 -122Z", "#8d4634") + path("M-29 -139h16v-4h-16Z", "#5c3226")
    for x0, y0, w, h in ((-26, -30, 16, 18), (8, -30, 14, 30), (-30, -72, 20, 22), (-2, -72, 20, 22), (26, -72, 18, 22), (-8, -108, 16, 16)):
        g += box(x0 - 2, y0 - 2, w + 4, h + 4, "#f6efe0") + box(x0, y0, w, h, glow) + path(f"M{x0 + w / 2} {y0}v{h}M{x0} {y0 + h / 2}h{w}", "none", "#f6efe0", 1.6)
    return put(g, x, y, 0, s)


def cell_founder(w, h, rg):
    """Oil, a good deal of varnish, and the evening he always spoke of."""
    g = '<defs><radialGradient id="fo" cx=".47" cy=".34" r=".86"><stop offset="0" stop-color="#86a9b6"/><stop offset=".5" stop-color="#557a92"/><stop offset="1" stop-color="#263a55"/></radialGradient>'
    g += '<linearGradient id="fg" x1="0" y1="0" x2="0" y2="1"><stop offset=".30" stop-color="#f4b874" stop-opacity="0"/><stop offset=".49" stop-color="#f6bd78" stop-opacity=".62"/><stop offset=".56" stop-color="#ffd28c" stop-opacity=".95"/></linearGradient></defs>'
    g += f'<rect width="{w}" height="{h}" fill="url(#fo)"/><rect width="{w}" height="{h * .60}" fill="url(#fg)"/>' + disc(w * 0.135, h * 0.515, 15, "#fff0bd")
    g += path(f"M0 {h * .56}C70 {h * .53} 120 {h * .57} 180 {h * .47}C220 {h * .40} 262 {h * .42} {w} {h * .36}L{w} {h}L0 {h}Z", "#2f6783") + path(f"M176 {h * .485}C214 {h * .40} 262 {h * .42} {w} {h * .36}L{w} {h * .39}C268 {h * .45} 222 {h * .44} 196 {h * .52}Z", "#f7e6c8", o=0.95)
    for i in range(7):
        g += path(f"M{190 + i * 15} {h * (.52 - i * .012)}q8 40 -6 80", "none", "#a5c9d4", 2.4, 0.5)
    for i, (x, l) in enumerate(((20, 44), (34, 30), (16, 52), (40, 22), (26, 34), (44, 14))):      # the sun comes all the way in to the beach
        g += path(f"M{x} {h * (.585 + i * .034)}h{l}", "none", "#ffd594", 3.2 - i * 0.2, 0.75)
    g += path(f"M0 {h * .82}Q{w * .5} {h * .76} {w} {h * .84}L{w} {h}L0 {h}Z", "#c99a62") + path(f"M40 {h * .90}Q{w * .5} {h * .86} 250 {h * .91}Q{w * .5} {h * .95} 40 {h * .90}Z", "#5c4229", o=0.5)
    g += peg(w * 0.44, h * 0.90, 1.86, "#f3e4c3", CORAL_D, "boater", (CREAM, NAVY), True, -34)
    for _ in range(260):  # brushwork
        x, y, l = rg.uniform(0, w), rg.uniform(0, h), rg.uniform(6, 22)
        g += path(f"M{n1(x)} {n1(y)}q{n1(l / 2)} {n1(rg.uniform(-3, 3))} {n1(l)} {n1(rg.uniform(-3, 3))}", "none", rg.choice(["#fff3cf", "#1b2230", "#e3b987"]), rg.uniform(0.8, 2), 0.10)
    return g + f'<rect width="{w}" height="{h}" fill="#7a4d16" opacity=".10"/>'


def cell_skerry(w, h, rg):
    """A very small boat under a very large sky."""
    hz = h * 0.765                       # where the sea begins
    g = f'<defs><linearGradient id="wi" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1f5f97"/><stop offset=".34" stop-color="#4f97b8"/><stop offset=".56" stop-color="#a9cdbd"/><stop offset=".70" stop-color="#f6dc9c"/><stop offset=".77" stop-color="#f7b063"/></linearGradient>'
    g += '<radialGradient id="wg"><stop offset="0" stop-color="#fff3c4"/><stop offset=".3" stop-color="#ffe09a" stop-opacity=".8"/><stop offset="1" stop-color="#ffc873" stop-opacity="0"/></radialGradient>'
    g += '<linearGradient id="ws" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f0b673"/><stop offset=".18" stop-color="#7fa9a5"/><stop offset=".5" stop-color="#2f7c8e"/><stop offset="1" stop-color="#174f69"/></linearGradient></defs>' + f'<rect width="{w}" height="{h}" fill="url(#wi)"/>'

    def cloud(x, y, s, n, tall):
        """A heap of it, flat underneath, gold on the side where the sun is."""
        out = ["", "", ""]
        for i in range(n):
            t = i / (n - 1) * 2 - 1
            r = s * rg.uniform(0.36, 0.5) * (1.15 - 0.78 * abs(t))
            for k in range(1 + int(tall * (1 - abs(t)) * 2.6)):
                cx, cy = x + t * s * 1.28 * (1 - 0.16 * k) + rg.uniform(-3, 3), y - r * 0.5 - k * r * 0.85
                out[0] += disc(cx, cy, r, "#7fa3b5")
                out[1] += disc(cx - r * 0.12, cy - r * 0.10, r * 0.86, "#e7d9c4")
                out[2] += disc(cx - r * 0.34, cy + r * 0.02, r * 0.52, "#ffeab8")
        cut = f"c{n}{int(x)}"
        return f'<clipPath id="{cut}"><rect x="0" y="0" width="{w}" height="{n1(y)}"/></clipPath><g clip-path="url(#{cut})">{"".join(out)}</g>' + path(f"M{n1(x - s * 1.4)} {n1(y)}h{n1(s * 2.8)}", "none", "#6d93a8", 1.6, 0.4)

    g += cloud(212, 104, 48, 9, 1.0) + cloud(76, 84, 26, 7, 0.6) + cloud(142, 138, 20, 6, 0.3) + cloud(282, 142, 18, 5, 0.3)
    g += disc(64, hz - 9, 62, "url(#wg)") + disc(64, hz - 9, 9, "#fffbe0")
    # skerries far off, then the water
    g += path(f"M150 {hz}q14 -9 30 -6t26 1q22 -8 40 -2t30 7Z", "#7c8fa0", o=0.85) + path(f"M0 {hz}h{w}V{h}H0Z", "url(#ws)")
    for i in range(54):
        y = hz + 2 + rg.random() ** 1.5 * 44
        k = (y - hz) / 44
        x = 64 + rg.gauss(0, 7 + k * 20)
        g += path(f"M{n1(x - 2 - k * 9)} {n1(y)}h{n1(4 + k * 18)}", "none", rg.choice(["#ffe7a6", "#ffd27d", "#fff6d4"]), 1 + k * 1.1, 0.85)
    for i in range(40):
        y = hz + 4 + rg.random() ** 1.3 * 42
        g += path(f"M{n1(rg.uniform(90, w))} {n1(y)}q5 -1.6 10 0t10 0", "none", rg.choice(["#8fc0bd", "#1d5d73", "#bfe0d2"]), 1, 0.5)
    # a skerry of pink granite, and the one hut that is on it
    rock = [(198, 180), (206, 166), (222, 157), (240, 153), (262, 155), (280, 163), (300, 168), (306, 184)]
    g += path(curve(rock + [(252, 188)]), "#a7796a") + path(curve([(202, 172), (222, 157), (240, 153), (262, 155), (280, 163), (262, 163), (238, 162), (216, 168)]), "#f0bd94") + path("M198 180Q250 190 306 184", "none", "#46535c", 3)
    g += path("M238 155L238 140L258 140L258 156Z", "#e3a537") + path("M234 142L248 129L262 142Z", "#5d4a4c") + box(244, 144, 6, 6, "#fff4cf") + path("M238 155V140M258 156V140", "none", "#f8efd8", 1.6) + path("M272 160q2 -14 -1 -24", "none", "#4a3a33", 1.8)
    for x, y, r in ((269, 134, 8), (277, 139, 6), (263, 140, 5.5)):
        g += disc(x, y, r, "#35604f", r * 0.5) + disc(x - 1.5, y - 1, r * 0.6, "#6d9460", r * 0.26)
    # the boat. He has caught nothing and would not have it otherwise
    g += path("M116 191Q132 195 150 190", "none", "#17475c", 3, 0.5) + path("M114 182Q132 187 152 180L148 189Q132 193 119 190Z", "#f7ecd2", "#3b5563", 1.2) + path("M115.4 184.4Q132 189.4 151 182.4", "none", "#2f74a8", 1.8)
    g += path("M129 184L130.5 173Q134 171 137.5 173L139 184Z", "#e9ac34") + disc(134, 169, 4.2, "#e9bd8b") + path("M128 167.2Q134 165 140 167.2L137.6 166L137 163Q134 161.6 131 163L130.4 166Z", "#f3dda6", "#8a6a3a", 0.5)
    g += path("M138 177L164 161", "none", "#4a3426", 1.2) + path("M164 161L170 190", "none", "#f6ecd6", 0.6, 0.9) + disc(170, 190, 1.7, CORAL_D)
    for x, y, k in ((92, 52, 1.0), (106, 44, 0.8), (158, 66, 0.7)):
        g += path(f"M{n1(x - 8 * k)} {n1(y - 3 * k)}Q{n1(x - 3 * k)} {n1(y - 4 * k)} {x} {y}Q{n1(x + 3 * k)} {n1(y - 4 * k)} {n1(x + 8 * k)} {n1(y - 2 * k)}", "none", "#f9f3e0", 1.6)
    for _ in range(150):  # brushwork
        x, y, l = rg.uniform(0, w), rg.uniform(0, h), rg.uniform(6, 20)
        g += path(f"M{n1(x)} {n1(y)}q{n1(l / 2)} {n1(rg.uniform(-2, 2))} {n1(l)} {n1(rg.uniform(-2, 2))}", "none", rg.choice(["#fff3cf", "#123a4c", "#ffe0a0"]), rg.uniform(0.8, 1.8), 0.10)
    return g


def cell_chart(w, h, rg):
    """A nautical chart of the sitting room. The armchair is a skerry."""
    g = box(0, 0, w, h, "#e9dcb8") + box(9, 9, w - 18, h - 18, "#cfe0d4", stroke=INK, sw=1.6)
    for i in range(1, 9):
        g += path(f"M{9 + i * 28} 9v{h - 18}M9 {9 + i * 22}h{w - 18}", "none", "#7a8f86", 0.5, 0.6)
    isl = [((58, 118), 26, 19, "FÅTÖLJEN"), ((36, 54), 15, 32, "BOKHYLLAN"), ((92, 40), 20, 11, "SPISEN"), ((214, 42), 24, 9, "KISTAN"), ((78, 166), 13, 9, "BORDET")]
    for (x, y), a, b, name in isl:
        pts = [(x + math.cos(t) * a * rg.uniform(0.82, 1.15), y + math.sin(t) * b * rg.uniform(0.82, 1.15)) for t in np.linspace(0, 6.28, 11)[:-1]]
        big = [(x + (px - x) * 1.32, y + (py - y) * 1.38) for px, py in pts]
        g += path(curve(big), "#a9cdc4", "#5f8a84", 0.9) + path(curve(pts), "#ead08e", INK, 1.3) + words(name, x, y + b + 11, 7.6, weight=700, spacing=0.8)
    for _ in range(46):
        x, y = rg.uniform(110, w - 18), rg.uniform(60, h - 30)
        g += words(rg.choice(["3", "4", "4", "5", "7", "9"]), x, y, 6.4, "#3e5a5c", italic=True)
    g += path("M118 178C128 120 150 84 196 80C224 78 236 92 226 104C214 92 190 98 186 116", "none", CORAL_D, 2.2) + path("M126 176C138 128 158 96 194 91M136 176C148 136 164 108 188 102", "none", CORAL_D, 1.1) + words("här bryter det", 176, 150, 10.5, CORAL_D, italic=True)
    g += path("M250 176C228 170 214 160 210 142C206 128 214 118 224 112", "none", INK, 1.2, extra='stroke-dasharray="4 3"') + path("M220 108l8 8m0 -8l-8 8", "none", CORAL_D, 2.4)
    cx, cy = 238, 164
    for i in range(16):
        r = 17 if i % 4 == 0 else 11 if i % 2 == 0 else 7
        g += put(path(f"M0 0L2.4 -4L0 {-r}L-2.4 -4Z", INK if i % 2 == 0 else CORAL_D), cx, cy, i * 22.5)
    g += box(112, 14, 96, 26, "#f4ead0", stroke=INK, sw=1) + words("SITTRUMMET", 160, 26, 11, weight=700, spacing=1.4) + words("djup i tum  ·  skala 1:20", 160, 36, 6.6, italic=True)
    return g + path(f"M{w / 3} 0v{h}M{w * 2 / 3} 0v{h}M0 {h / 2}h{w}", "none", "#8d7a50", 1.4, 0.35)


def cell_moths(w, h, rg):
    g = box(0, 0, w, h, "#f3ead2")
    for i, (a, b, c) in enumerate([(CREAM, MUSTARD, WINE), (SEA, BOTTLE, CREAM), (MUSTARD, CORAL_D, CREAM), (BLUSH, WINE, MUSTARD), (PINE, SAGE, CREAM), (CORAL_D, OCHRE, CREAM)]):
        x, y = 32 + (i % 2) * 56, 32 + (i // 2) * 46
        g += put(moth(rg, a, b, c).replace(CORAL, "#4a3a2c"), x, y, 0, 0.42) + box(x - 12, y + 19, 24, 5, "#fffaf0", stroke="#b7a581", sw=0.5) + path(f"M{x - 9} {y + 21.6}h17", "none", INK, 0.7)
    return g


def cell_news(w, h, rg):
    g = box(0, 0, w, h, "#ece4cf") + words("Dagens Våg", w / 2, 27, 27, weight=700) + path(f"M8 33h{w - 16}M8 43h{w - 16}", "none", INK, 1) + words("LEKSTUGAN  ·  TORSDAG  ·  PRIS 25 ÖRE", w / 2, 41, 6.2, spacing=0.6)
    g += words("HAVET ÄR INNE", w / 2, 65, 20.5, weight=700) + words("”Vi trodde det var radion”", w / 2, 77, 8.6, italic=True)
    g += box(8, 84, w - 16, 78, "#b9b19c") + path("M8 150C40 146 60 100 100 98C130 97 138 112 130 122C120 112 104 118 104 132C106 148 150 150 172 148L172 162L8 162Z", "#4b463e") + path("M22 158C40 150 64 112 96 104M34 160C52 150 74 124 98 114", "none", "#d8d0ba", 2) + peg(118, 131, 0.25, "#efe8d5", "#4b463e")
    for i in range(3):
        g += lines(8 + i * 57, 172, 50, 9, 8.2, rg, h=1.8)
    return g + path(f"M0 {h / 2}h{w}", "none", "#8d8369", 1.4, 0.5)


def cell_dial(w, h, rg):
    c = w / 2
    g = box(0, 0, w, h, "#e8d9b4") + disc(c, c, c - 1, "#f7eed6") + f'<circle cx="{c}" cy="{c}" r="{c - 7}" fill="none" stroke="{INK}" stroke-width="1.4"/><circle cx="{c}" cy="{c}" r="{c - 14}" fill="none" stroke="{INK}" stroke-width="1"/>'
    for i in range(60):
        a = math.radians(i * 6)
        g += path(f"M{n1(c + math.sin(a) * (c - 14))} {n1(c - math.cos(a) * (c - 14))}L{n1(c + math.sin(a) * (c - 7))} {n1(c - math.cos(a) * (c - 7))}", "none", INK, 3.4 if i % 5 == 0 else 1)
    for i, t in enumerate(["XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI"]):
        g += put(words(t, 0, -c + 34, 19, weight=700), c, c, i * 30)
    g += words("LEKSTUGAN", c, c + 26, 8.6, weight=700, spacing=1.2) + path(f"M{c - 24} {c - 22}q6 -9 12 0t12 0t12 0t12 0", "none", CORAL_D, 1.8)
    return g + disc(c, c, 3, INK)


def cell_barometer(w, h, rg):
    c = w / 2
    g = box(0, 0, w, h, "#d8c79c") + disc(c, c, c - 1, "#f6ecd2") + f'<circle cx="{c}" cy="{c}" r="{c - 5}" fill="none" stroke="{INK}" stroke-width="1.4"/><path id="bp" d="M{c - 48} {c}A48 48 0 1 1 {c + 48} {c}" fill="none"/>'
    for i in range(61):
        a = math.radians(-135 + i * 4.5)
        g += path(f"M{n1(c + math.sin(a) * (c - 5))} {n1(c - math.cos(a) * (c - 5))}L{n1(c + math.sin(a) * (c - (15 if i % 5 == 0 else 10)))} {n1(c - math.cos(a) * (c - (15 if i % 5 == 0 else 10)))}", "none", INK, 2 if i % 5 == 0 else 0.9)
    for t, a in (("STORM", -118), ("REGN", -80), ("OSTADIGT", -32), ("VACKERT", 26), ("MYCKET TORRT", 97)):
        for k, ch in enumerate(t):
            g += put(words(ch, 0, -c + 27, 8.4, weight=700), c, c, a + (k - (len(t) - 1) / 2) * 6.9)
    return g + path(f"M{c - 14} {c + 34}q7 -8 14 0t14 0", "none", CORAL_D, 2) + words("Väderglas", c, c + 24, 9, italic=True) + disc(c, c, 5, "#a8803a")


def cell_ring(w, h, rg):
    c = w / 2
    g = box(0, 0, w, h, "#f3ead6")
    for a in (45, 135, 225, 315):
        a0, a1 = math.radians(a - 9), math.radians(a + 9)
        g += path(f"M{c} {c}L{n1(c + math.sin(a0) * 190)} {n1(c - math.cos(a0) * 190)}L{n1(c + math.sin(a1) * 190)} {n1(c - math.cos(a1) * 190)}Z", NAVY)
    for t, a, inv in (("S/S LEKSTUGAN", 0, 1), ("POTENTIELLT", 180, -1)):
        for k, ch in enumerate(t):
            o = a + inv * (k - (len(t) - 1) / 2) * 5.3
            y = -(c - 32) if inv > 0 else c - 21
            g += put(words(ch, 0, y, 14, NAVY, "Carlito", 700), c, c, o if inv > 0 else o - 180)
    return g


def cell_ananas(w, h, rg):
    return box(0, 0, w, h, "#f1e7cd") + put(pineapple(rg).replace(CORAL, "#f1e7cd"), w / 2, 92, 0, 0.42) + path("M30 126q28 6 56 0", "none", "#8d7a50", 1.2) + words("Ananas", w / 2, 138, 11, italic=True) + words("TAB. XXIII", w / 2, 149, 6, spacing=1)


def cell_summer(w, h, rg):
    """A photograph, long ago: the whole family and its board."""
    g = box(0, 0, w, h, "#f5eedd") + '<g filter="url(#sepia)">' + box(6, 6, w - 12, h - 12, "#cdbb95") + path("M6 58C40 52 60 34 84 33C100 33 106 42 101 48C95 42 86 46 86 54C90 62 104 62 114 60L114 86L6 86Z", "#8f7d5c") + path("M6 70Q60 62 114 72L114 86L6 86Z", "#e0cfa6")
    g += peg(30, 80, 0.36, "#f0e3c4", "#6b573a", "boater", ("#efe2c2", "#6b573a"), True) + peg(60, 81, 0.33, "#6b573a", None, "bow") + peg(80, 82, 0.24, "#f0e3c4", "#8a7551") + peg(96, 82, 0.20, "#8a7551", None)
    return g + "</g>"


def cell_card1(w, h, rg):
    g = box(0, 0, w, h, "#fbf2dc") + box(5, 5, w - 10, h - 10, "#f29a63") + disc(74, 44, 17, "#ffe39a") + box(5, 50, w - 10, 29, "#2d8f91") + path("M5 60q6 -4 12 0t12 0t12 0t12 0t12 0t12 0t12 0t12 0t12 0M5 69q6 -4 12 0t12 0t12 0t12 0t12 0t12 0t12 0t12 0t12 0", "none", "#bfe6d6", 1.6)
    g += path("M30 78Q34 50 26 28", "none", "#17343a", 4)
    for a in (-100, -60, -20, 20, 60, 100):
        g += put(path("M0 0Q-5 -14 0 -26Q4 -14 0 0Z", "#17343a"), 26, 28, a)
    return g + words("ALOHA", 74, 24, 15, CREAM, "Carlito", 700, spacing=2)


def cell_card2(w, h, rg):
    g = box(0, 0, w, h, "#fbf2dc") + box(5, 5, w - 10, h - 10, "#dfeaf0") + path("M5 74C20 40 44 20 66 20C88 20 96 34 90 44C84 36 74 36 70 44C64 58 80 68 115 70L115 79L5 79Z", "#2a6f8f")
    for i in range(4):
        g += path(f"M{16 + i * 8} 76C{24 + i * 8} {58 - i * 2} {38 + i * 6} {38 - i * 2} {58 + i * 4} {29 + i}", "none", "#cfe6ea", 1.8)
    return g + disc(98, 22, 8, CORAL_D) + words("Hälsningar från Vågen", w / 2, 15, 9, "#23424f", italic=True)


def cell_sign(w, h, rg):
    g = box(0, 0, w, h, "#e9e0c8") + box(4, 4, w - 8, h - 8, "#f8f2e2", 12) + box(9, 9, w - 18, h - 18, "none", 9, "#1f4f86", 5)
    g += words("DYKNING", w / 2 + 34, 66, 41, "#1f4f86", "Carlito", 700, spacing=1.5) + words("FÖRBJUDEN", w / 2 + 34, 104, 35, "#1f4f86", "Carlito", 700, spacing=1) + words("i sittrummet", w / 2 + 34, 126, 15, "#1f4f86", italic=True)
    g += f'<circle cx="55" cy="75" r="31" fill="#fff" stroke="{CORAL_D}" stroke-width="7"/>' + path("M40 62L56 74L70 66M56 74L48 90", "none", INK, 5) + disc(37, 58, 5.4, INK) + path("M33 53L77 97", "none", CORAL_D, 7) + path("M34 97q5 -5 10 0t10 0t10 0t10 0", "none", "#1f4f86", 3)
    for x, y in ((17, 17), (w - 17, 17), (17, h - 17), (w - 17, h - 17)):
        g += disc(x, y, 7, "#8a4a22", o=0.85) + disc(x, y, 3.6, "#4a3426")
    for x, y, r in ((284, 60, 9), (8, 90, 8), (190, 145, 8), (281, 68, 5)):
        g += path(curve([(x + math.cos(t) * r * rg.uniform(0.6, 1.3), y + math.sin(t) * r * rg.uniform(0.6, 1.3)) for t in np.linspace(0, 6.28, 8)[:-1]]), "#5b3b28")
    return g


def cell_letter(w, h, rg):
    g = box(0, 0, w, h, "#f6ecd0") + words("Hej!", 20, 26, 19, "#2c3f66", "Caladea", 700, "middle", True)
    for i in range(9):
        y, d, x = 42 + i * 10.4, "", 12.0
        end = w - (14 if i < 8 else 46)
        d = f"M{x} {n1(y)}"
        while x < end:
            s = rg.uniform(3, 6)
            d += f"q{n1(s * .3)} {n1(-rg.uniform(3, 7))} {n1(s * .5)} 0t{n1(s * .5)} 0"
            x += s
            if rg.random() < 0.22:
                x += 4
                d += f"M{n1(x)} {n1(y)}"
        g += path(d, "none", "#2c3f66", 1.3, 0.9)
    return g + words("/ Hugo", 74, 143, 14, "#2c3f66", italic=True) + path(f"M0 {h / 3}h{w}M0 {h * 2 / 3}h{w}", "none", "#b9a478", 1.4, 0.5)


def cell_seed(w, h, rg):
    return box(0, 0, w, h, "#e8d6a6") + put(lemon(rg, 12, False).replace(CORAL, "#e8d6a6"), 20, 26) + words("CITRON", 20, 50, 7, weight=700)


def rosemal(rg, x, y, s, flip=1):
    """A swag of kurbits: leaves and a gourd flower that owe nothing to nature."""
    g = path(f"M0 0C{10 * flip} -30 {-14 * flip} -52 {4 * flip} -84", "none", "#1b2f45", 4)
    for a, y0, l, c in ((62, -14, 40, CREAM), (-66, -22, 38, MUSTARD), (54, -40, 34, MUSTARD), (-58, -50, 34, CREAM), (40, -64, 26, CREAM), (-42, -70, 26, CORAL)):
        g += put(path(f"M0 0C{l * .30:.1f} {-l * .24:.1f} {l * .34:.1f} {-l * .8:.1f} 0 {-l}C{-l * .22:.1f} {-l * .7:.1f} {-l * .20:.1f} {-l * .2:.1f} 0 0Z", c, "#1b2f45", 1.4) + path(f"M0 -4Q{l * .1:.1f} {-l * .5:.1f} 0 {-l * .86:.1f}", "none", "#1b2f45", 1.1, 0.7), 0, y0, a * flip)
    for r, c in ((21, CORAL_D), (15, CREAM), (9.5, MUSTARD), (4.5, "#1b2f45")):
        g += "".join(put(disc(0, -r * 0.62, r * 0.44, c, r * 0.52), 0, -98, k * 45) for k in range(8)) + disc(0, -98, r * 0.66, c)
    return put(g, x, y, 0, s)


def cell_chest(w, h, rg):
    g = box(0, 0, w, h, CHEST)
    for _ in range(240):
        x, y = rg.uniform(0, w), rg.uniform(0, h)
        g += path(f"M{n1(x)} {n1(y)}h{n1(rg.uniform(10, 50))}", "none", rg.choice(["#244c6b", "#4c7c9e"]), 1.4, 0.35)
    for x0 in (16, 266):
        g += box(x0, 12, 230, h - 24, "#efdcb0", 6, MUSTARD, 5) + box(x0 + 6, 18, 218, h - 36, "none", 3, "#a8452f", 2)
        g += rosemal(rg, x0 + 62, 152, 1.16) + rosemal(rg, x0 + 168, 152, 1.16, -1)
        g += path(f"M{x0 + 96} 150q19 -22 38 0q-19 14 -38 0Z", MUSTARD, "#1b2f45", 1.6) + "".join(disc(x0 + 105 + i * 10, 150, 2.6, CORAL_D) for i in range(3))
    g += words("17", 131, 62, 29, "#8a2f22", weight=700) + words("87", 381, 62, 29, "#8a2f22", weight=700)
    return g + box(0, 0, w, h, "none", 0, "#1b2f45", 5)


def cell_book(w, h, rg):
    """How to ride a wave, in three figures."""
    g = box(0, 0, w, h, "#f4ead0") + f'<defs><linearGradient id="bo"><stop offset="0" stop-color="#5d4c30" stop-opacity=".10"/><stop offset=".47" stop-color="#5d4c30" stop-opacity="0"/><stop offset=".5" stop-color="#5d4c30" stop-opacity=".42"/><stop offset=".53" stop-color="#5d4c30" stop-opacity="0"/><stop offset="1" stop-color="#5d4c30" stop-opacity=".10"/></linearGradient></defs>'
    g += words("KONSTEN ATT", 63, 26, 9, weight=700, spacing=1) + words("RIDA EN VÅG", 63, 38, 11, CORAL_D, weight=700, spacing=0.6) + words("D", 17, 62, 25, CORAL_D, weight=700)
    g += lines(29, 48, 80, 3, 7.2, rg) + lines(12, 71, 97, 12, 7.2, rg)
    for i, (y, t) in enumerate(((42, "Fig. 1  Ligg."), (88, "Fig. 2  Tveka."), (138, "Fig. 3  Stå!"))):
        g += path(f"M138 {y + 6}C160 {y + 4} 176 {y - 14} 200 {y - 16}C216 {y - 17} 222 {y - 8} 218 {y - 2}C212 {y - 6} 204 {y - 4} 206 {y + 6}Z", "#9fc4bd", INK, 1)
        if i == 0:
            g += path(f"M158 {y - 3}L184 {y - 12}", "none", CORAL_D, 4) + path(f"M163 {y - 8}L176 {y - 13}", "none", INK, 3.6) + disc(180, y - 17, 3.6, INK)
        if i == 1:
            g += path(f"M158 {y - 3}L184 {y - 12}", "none", CORAL_D, 4) + path(f"M166 {y - 9}L170 {y - 16}L176 {y - 10}M170 {y - 16}L178 {y - 20}", "none", INK, 3) + disc(181, y - 23, 3.6, INK)
        if i == 2:
            g += path(f"M158 {y - 3}L184 {y - 12}", "none", CORAL_D, 4) + path(f"M167 {y - 8}L169 {y - 17}L176 {y - 11}M169 {y - 17}L171 {y - 28}M160 {y - 25}L182 {y - 29}", "none", INK, 3) + disc(172, y - 33, 3.8, INK)
        g += words(t, 226, y + 14, 7, anchor="end", italic=True)
    return g + '<rect width="250" height="170" fill="url(#bo)"/>' + words("12", 20, 163, 6) + words("13", 230, 163, 6)


def cell_radio(w, h, rg):
    g = box(0, 0, w, h, "#6b3d22") + box(8, 8, 132, h - 16, "#c9ab74", 6)
    for i in range(22):
        g += path(f"M{10 + i * 6} 9v{h - 18}", "none", "#8d6f3e", 1.2, 0.6) + (path(f"M9 {10 + i * 6}h130", "none", "#f0dcab", 0.9, 0.5) if i < 21 else "")
    g += box(148, 12, 82, 62, "#1b2a26", 4) + box(151, 15, 76, 56, "#f7d98a", 3)
    for i, t in enumerate(("MOTALA", "BIARRITZ", "HÖRBY", "HONOLULU", "LULEÅ")):
        g += words(t, 155, 25 + i * 10, 7.4, "#3a2414", "Carlito", 700, "start") + path(f"M198 {22.6 + i * 10}h26", "none", "#a8452f" if i == 3 else "#3a2414", 1)
    g += path("M214 16v54", "none", "#c22f1c", 2)
    for x in (166, 212):
        g += disc(x, 104, 16, "#2a1810") + disc(x, 104, 13, "#efe0bd") + path(f"M{x} 104L{x + 6} 94", "none", INK, 2.4)
    return g


def cell_frieze(w, h, rg):
    """The running wave along the edge of the floor, one crest to the tile."""
    g = box(0, 0, w, h, "#23564a") + box(0, 0, w, 4, MUSTARD) + box(0, h - 4, w, 4, MUSTARD)
    for x in (-128, 0, 128, 256):
        g += put(path("M0 52C22 50 34 12 72 12C98 12 106 34 92 42C82 47 72 40 77 32C66 28 58 40 66 48C76 56 104 54 128 52L128 56L0 56Z", CREAM) + path("M20 52C36 40 42 22 66 19", "none", "#23564a", 2.2, 0.55) + disc(108, 22, 3, MUSTARD) + disc(117, 30, 2, MUSTARD), x, 0)
    return g


def cell_lid(w, h, rg):
    g = box(0, 0, w, h, "#2d6a68") + box(6, 6, w - 12, h - 12, "none", 4, MUSTARD, 3)
    for i in range(5):
        x = 32 + i * 46
        g += path(f"M{x - 18} 40Q{x} 14 {x + 18} 40Q{x} 30 {x - 18} 40Z", CREAM if i % 2 else CORAL_D, "#17343a", 1.4) + disc(x, 44, 4, MUSTARD)
    return g


def cell_cover1(w, h, rg):
    return box(0, 0, w, h, "#24507a") + box(7, 7, w - 14, h - 14, "none", 2, MUSTARD, 1.6) + put(sea_picture(6, rg).replace(COBALT_D, "#152c45").replace(COBALT_L, CREAM).replace(COBALT, "#4aa39a"), 18, 26, 0, 0.75) + words("VÅGOR", w / 2, 122, 20, CREAM, weight=700, spacing=1) + words("och deras skötsel", w / 2, 135, 8.6, MUSTARD, italic=True)


def cell_cover2(w, h, rg):
    return box(0, 0, w, h, "#b9492f") + box(7, 7, w - 14, h - 14, "none", 2, CREAM, 1.6) + words("SIMMA", w / 2, 36, 22, CREAM, weight=700) + words("LUGNT", w / 2, 57, 22, CREAM, weight=700) + path("M20 78q9 -8 18 0t18 0t18 0t18 0M20 92q9 -8 18 0t18 0t18 0t18 0M20 106q9 -8 18 0t18 0t18 0t18 0", "none", MUSTARD, 3) + words("av en som kan", w / 2, 132, 9.5, CREAM, italic=True)


def cell_labels(w, h, rg):
    g = ""
    for i, (t, c) in enumerate((("SAND", CORAL_D), ("SNÄCKOR", BOTTLE), ("SALT", "#1f4f86"), ("REGN", OCHRE))):
        g += box(0, i * 32, w, 32, "#f3e7c9") + box(4, 4 + i * 32, w - 8, 24, "none", 3, c, 2) + words(t, w / 2, 22 + i * 32, 15, c, weight=700, spacing=1.6)
    return g


def cell_blind(w, h, rg):
    """Tea-towel stripes, for whatever hangs on a hook."""
    g, blue = box(0, 0, w, h, "#f8f0dc"), "#3d84b5"
    for x, ww, c in ((14, 20, blue), (40, 5, MUSTARD), (52, 5, blue), (w - 34, 20, blue), (w - 45, 5, MUSTARD), (w - 57, 5, blue)):
        g += box(x, 0, ww, h, c)
    return g


def cell_stamp(w, h, rg):
    g = box(0, 0, w, h, "#f3e7c9") + box(5, 5, w - 10, h - 10, "#86bcd2") + path(f"M5 57Q{w / 2} 50 {w - 5} 58V{h - 5}H5Z", "#7f9f45") + the_house(28, 60, 0.33)
    for x, y, r in ((45, 27, 5.4), (51, 40, 4.2), (11, 42, 4.4)):      # life size, all three
        g += path(f"M{x} {y}Q{x + 1} {(y + h) / 2} {x - 1} {h - 5}", "none", "#4c7a35", 1.4) + "".join(put(disc(0, -r * 0.62, r * 0.24, "#fffaf0", r * 0.42), x, y, k * 40) for k in range(9)) + disc(x, y, r * 0.32, MUSTARD)
    return g + words("5", 12, 18, 12, "#fffaf0", weight=700)


def cell_spines(w, h, rg):
    g, c = "", w / len(SPINES)
    for i, (title, cloth, ink, how) in enumerate(SPINES):
        x, m = i * c, i * c + c / 2
        g += box(x, 0, c + 0.5, h, cloth)
        at = 58
        if how == "b":
            for y in (10, 14, 30, 88, 104):
                g += box(x, y, c, 1.7, ink)
            at = 59
        if how == "l":
            g += box(x + 1.5, 16, c - 3, 66, "#f6ecd0") + box(x + 2.8, 18, c - 5.6, 62, "none", 0, ink if ink != "#fdf1d8" and ink != "#f6e3b4" else cloth, 0.8) + box(x, 98, c, 2, ink) + box(x, 102, c, 1, ink)
            at = 49
        if how == "o":
            g += box(x, 7, c, 1.4, ink) + box(x, 108, c, 1.4, ink) + path(f"M{n1(m - 6)} 97q3 -5 6 0t6 0M{n1(m - 6)} 101q3 -5 6 0t6 0", "none", ink, 1.2) + disc(m, 16, 2.6, ink)
        if how == "p":
            g += box(x, 6, c, 1.2, ink, o=0.8) + disc(m, 103, 2.2, ink)
        col = ink if how != "l" else ("#5b2430" if ink in ("#fdf1d8", "#f6e3b4") else ink)
        up = title == title.upper()
        size = min(11.5, 66 / (len(title.replace("&amp;", "&")) * (0.74 if up else 0.52)))
        g += put(words(title, 0, size * 0.34, n1(size), col, weight=700, italic=not up), m, at, 90)
        g += box(x, 0, 2.2, h, "#000", o=0.20) + box(x + c - 2.2, 0, 2.2, h, "#000", o=0.20) + box(x + c * 0.3, 0, 2.4, h, "#fff", o=0.10)
    return g


def cell_gauge(w, h, rg):
    """A harbour's staff gauge, twelve decimetres, lying on its side: the foot
    is to the left."""
    g, dm = box(0, 0, w, h, "#f6f0de"), w / 12
    cm = dm / 10
    for i in range(12):
        c = CORAL_D if i < 10 else INK
        x = i * dm
        g += box(x, 2, cm * 5, 4.4, c) + "".join(box(x + k * cm, 2, cm, 15, c) for k in (0, 2, 4))
        g += "".join(box(x + k * cm, 2, cm, 9, INK, o=0.75) for k in (6, 8))
        g += put(words(str(i % 10), 0, 0, 17, c, "Carlito", 700), x + 3.2, 25.6, 90)
    for _ in range(26):          # what the sea has done to the lower half
        x = rg.random() ** 1.7 * w * 0.5
        g += disc(x, rg.uniform(0, h), rg.uniform(1.2, 4.2), rg.choice(["#7d8a5a", "#93a06b", "#b9a77c"]), rg.uniform(0.8, 2.2), o=0.45)
    return g


def cell_hopptorn(w, h, rg):
    """A bit of plank and four pots of paint."""
    g = box(0, 0, w, h, "#e3c48f")
    for k in range(9):
        y = 3 + k * 6.6
        g += path(f"M0 {y:.1f}Q{w * 0.3:.0f} {y + rg.uniform(-3, 3):.1f} {w * 0.55:.0f} {y:.1f}T{w} {y + rg.uniform(-2, 2):.1f}", "none", "#c79f66", 0.9, 0.7)
    ink = [CORAL_D, "#1f6f73", "#24456b", CORAL_D, "#1f6f73", "#b9731c", CORAL_D, "#24456b"]
    wide = dict(H=24, O=26, P=20, T=19, R=21, N=25)          # how much room each letter takes
    x = (w - sum(wide[c] + 5 for c in "HOPPTORN")) / 2
    for i, ch in enumerate("HOPPTORN"):
        g += put(words(ch, 0, 0, 37 + rg.uniform(-3, 3), ink[i], "Carlito", 700), x + wide[ch] / 2 + 2, 37 + rg.uniform(-2.5, 2), rg.uniform(-7, 7))
        x += wide[ch] + 5
    g += put(words("ej för katter", 0, 0, 13.5, "#3a2a22", "Caladea", italic=True), w / 2 + 26, 52, -2)
    return g + disc(8, 9, 2.4, "#5b4632") + disc(w - 8, 8, 2.4, "#5b4632")


def prints():
    rg = random.Random(77)
    g = '<defs><filter id="sepia"><feColorMatrix type="matrix" values=".45 .45 .15 0 .02 .40 .40 .14 0 0 .30 .32 .12 0 -.02 0 0 0 1 0"/></filter></defs>' + box(0, 0, 1024, 1024, "#8a7350")
    for name, (x, y, w, h) in CELLS.items():
        g += f'<svg x="{x}" y="{y}" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{globals()["cell_" + name](w, h, rg)}</svg>'
    a = raster(g, 1024, 1024, 1024, 1024)
    age = 1 + noise(1024, 1024, 11, 21, 4) * 0.035 + noise(1024, 1024, 200, 22, 1) * 0.018
    a = a * age[..., None] * np.array([1.0, 0.985, 0.955])
    # let each picture bleed into its margin, so small mip levels stay clean
    for x, y, w, h in CELLS.values():
        for k in range(1, 4):
            x0, y0, x1, y1 = max(x - k, 0), max(y - k, 0), min(x + w + k - 1, 1023), min(y + h + k - 1, 1023)
            a[y0, max(x, 0) : x + w], a[y1, max(x, 0) : x + w] = a[y, x : x + w], a[y + h - 1, x : x + w]
            a[y : y + h, x0], a[y : y + h, x1] = a[y : y + h, x], a[y : y + h, x + w - 1]
    save("prints", a, 88)


# ---------------------------------------------------------------- down in the cellar


def cellar():
    """Two things pinned to the cellar's wall: a photograph of a summer, and the
    flower beside the house on a drawing of the next one."""
    file = os.path.join(OUT, "cellar_atlas.webp")
    a = np.asarray(Image.open(file).convert("RGB"), np.float32) / 255
    a, rg = a.copy(), random.Random(3)
    w, h = 164, 120
    g = box(0, 0, w, h, "#e9e2cb") + f'<clipPath id="ph"><rect x="9" y="9" width="{w - 18}" height="{h - 18}"/></clipPath><defs><linearGradient id="ps" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#6fabcf"/><stop offset="1" stop-color="#dbe9d2"/></linearGradient></defs><g clip-path="url(#ph)">'
    g += '<rect width="164" height="82" fill="url(#ps)"/>' + disc(126, 27, 9, "#fff1b8") + path("M0 78Q40 70 84 75T164 72V120H0Z", "#a9bf57") + path("M0 92Q60 84 164 92V120H0Z", "#95ad49")
    g += path("M52 82V48L75 30L98 48V82Z", "#a93f2a") + path("M46 52L75 28L104 52L100 54L75 34L50 54Z", "#f4eee0") + box(70, 60, 12, 22, "#f2c64e") + box(56, 56, 9, 10, "#f4eee0") + box(57.5, 57.5, 6, 7, "#40607a") + box(86, 56, 9, 10, "#f4eee0") + box(87.5, 57.5, 6, 7, "#40607a")
    g += path("M53 82V49M97 82V49", "none", "#f4eee0", 2)
    for x, y, r in ((30, 40, 11), (18, 62, 8), (118, 60, 8.5)):      # taller than the house, as they are
        g += path(f"M{x} {y}Q{x + 3} {(y + 100) / 2} {x - 1} 100", "none", "#5f8a3c", 2.4) + "".join(put(disc(0, -r * 0.64, r * 0.22, "#fffdf4", r * 0.40), x, y, k * 36) for k in range(10)) + disc(x, y, r * 0.32, "#f0b02c")
    g += peg(138, 102, 0.34, "#3d84b5", "#f6efdc", "boater", None, False, 40) + disc(112, 98, 6, "#f08a3c") + path("M107 96Q112 92 117 97M108 101Q112 97 116 101", "none", "#fffaf0", 1.2) + "</g>"
    at = CELLAR["photo"]
    a[at[1] : at[1] + h, at[0] : at[0] + w] = raster(g, w, h, w, h) * np.array([1.0, 0.97, 0.88])
    # the flower: first clean paper, as the paper is to the left and right of it
    x0, y0, x1, y1 = CELLAR["flower"]
    for y in range(y0, y1):
        left, right = a[y, x0 - 3 : x0].mean(0), a[y, x1 : x1 + 3].mean(0)
        a[y, x0:x1] = left + (right - left) * np.linspace(0, 1, x1 - x0)[:, None]
    W, H = x1 - x0, y1 - y0
    g = f'<image href="{data_uri(a[y0:y1, x0:x1])}" width="{W}" height="{H}"/>' + path(f"M17 {H}Q15 {H * 0.6:.0f} 17 28M16 {H * 0.72:.0f}Q8 {H * 0.60:.0f} 5 {H * 0.66:.0f}", "none", "#4d8a3c", 3)
    g += "".join(put(path("M0 -4C-5 -8 -4 -13 0 -13C4 -13 5 -8 0 -4", "none", "#d8699a", 2.4), 17, 17, k * 60 + 8) for k in range(6)) + disc(17, 17, 3.2, "#e8ae2c")
    a[y0:y1, x0:x1] = raster(g, W, H, W, H)
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").save(file, quality=92, method=6)
    print(f"cellar_atlas: {os.path.getsize(file) // 1024} KB")


if __name__ == "__main__":
    for n in sys.argv[1:] or ["paper", "view", "tiles", "rug", "decks", "prints"]:
        globals()[n]()
