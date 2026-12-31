"""
The pictures that hang, lie and stick in the workshop (modules/workshop.py).

Everything is drawn here with Pillow and numpy: the blueprint, the "For fun."
sign, the pinned papers and tin labels (one atlas), the night in the window,
birch bark, knitting, lambskin, and the folding rule that edges the floor. There is no
handwriting font on the bench, so the lettering is two small hands of its own:
`write()` is a draughtsman's single-stroke capitals, `brush()` a sign painter's
brush that swells on the way down.

    python scripts/house/modules/workshop_art.py            # all of them
    python scripts/house/modules/workshop_art.py sign       # just this one
"""

import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from textures import fbm, perlin, save as surface, smooth  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "..", "public", "house", "tex")
S = 3  # drawn this many times too large, then shrunk

# ---------------------------------------------------------------- the hands

O_ = [(2, 6), (0.5, 5.1), (0, 3), (0.5, 0.9), (2, 0), (3.5, 0.9), (4, 3), (3.5, 5.1), (2, 6)]
P_ = [(0, 6), (2.7, 5.9), (3.6, 4.5), (2.7, 3.0), (0, 2.9)]
# strokes on a 4 by 6 grid; a leading "~" bends the stroke into a curve
GLYPH = {
    "A": [[(0, 0), (2, 6), (4, 0)], [(0.7, 2.1), (3.3, 2.2)]],
    "B": [[(0, 0), (0, 6)], ["~", (0, 6), (2.5, 5.9), (3.1, 4.7), (2.3, 3.4), (0, 3.2)], ["~", (0, 3.2), (2.8, 3.0), (3.7, 1.6), (2.8, 0.1), (0, 0)]],
    "C": [["~", (3.7, 5), (2.4, 6), (0.7, 5.1), (0, 3), (0.7, 0.9), (2.4, 0), (3.8, 1)]],
    "D": [[(0, 0), (0, 6)], ["~", (0, 6), (2.5, 5.5), (3.8, 3.1), (2.6, 0.5), (0, 0)]],
    "E": [[(3.3, 6), (0, 5.9), (0, 0), (3.4, 0)], [(0, 3.1), (2.6, 3.2)]],
    "F": [[(3.4, 6), (0, 5.9), (0, 0)], [(0, 3.1), (2.5, 3.2)]],
    "G": [["~", (3.7, 5), (2.4, 6), (0.7, 5.1), (0, 3), (0.7, 0.9), (2.3, 0), (3.7, 1)], [(3.7, 1), (3.7, 2.7), (2.2, 2.7)]],
    "H": [[(0, 0), (0, 6)], [(3.9, 0), (3.9, 6)], [(0, 3.0), (3.9, 3.2)]],
    "I": [[(0.4, 0), (0.4, 6)]],
    "J": [["~", (2.9, 6), (2.9, 1.7), (1.7, 0), (0.2, 0.9)]],
    "K": [[(0, 0), (0, 6)], [(3.5, 6), (0, 2.6)], [(1.1, 3.6), (3.8, 0)]],
    "L": [[(0, 6), (0, 0), (3.1, 0)]],
    "M": [[(0, 0), (0.4, 6), (2.4, 2), (4.4, 6), (4.8, 0)]],
    "N": [[(0, 0), (0, 6), (3.9, 0), (3.9, 6)]],
    "O": [["~"] + O_],
    "P": [[(0, 0), (0, 6)], ["~"] + P_],
    "Q": [["~"] + O_, [(2.5, 1.5), (4.2, -0.5)]],
    "R": [[(0, 0), (0, 6)], ["~"] + P_, [(1.6, 2.9), (3.8, 0)]],
    "S": [["~", (3.5, 5.2), (2.2, 6), (0.6, 5.4), (0.6, 3.9), (2, 3.1), (3.5, 2.1), (3.4, 0.7), (1.8, 0), (0.1, 0.8)]],
    "T": [[(0, 5.9), (4, 6)], [(2, 6), (2, 0)]],
    "U": [["~", (0, 6), (0, 1.9), (1.8, 0), (3.6, 1.9), (3.7, 6)]],
    "V": [[(0, 6), (2, 0), (4, 6)]],
    "W": [[(0, 6), (1.3, 0), (2.7, 4.2), (4, 0), (5.3, 6)]],
    "X": [[(0, 6), (3.9, 0)], [(3.9, 6), (0, 0)]],
    "Y": [[(0, 6), (2, 3), (4, 6)], [(2, 3), (1.9, 0)]],
    "Z": [[(0, 5.9), (3.8, 6), (0, 0), (3.9, 0)]],
    "0": [["~"] + O_],
    "1": [[(0, 4.6), (1.4, 6), (1.4, 0)]],
    "2": [["~", (0.1, 4.7), (1.6, 6), (3.3, 5), (2.8, 3), (0, 0)], [(0, 0), (3.7, 0)]],
    "3": [["~", (0.2, 5.3), (1.8, 6), (3.2, 4.8), (1.4, 3.2)], ["~", (1.4, 3.2), (3.7, 2.0), (2.4, 0), (0, 0.7)]],
    "4": [[(2.7, 0), (2.7, 6), (0, 1.9), (3.8, 1.9)]],
    "5": [[(3.3, 6), (0.5, 6), (0.3, 3.4)], ["~", (0.3, 3.4), (2.6, 3.6), (3.6, 1.8), (2.2, 0), (0, 0.6)]],
    "6": [["~", (3.2, 5.8), (1, 4.4), (0.1, 2), (1.4, 0), (3.4, 1.2), (2.8, 3.1), (0.4, 2.4)]],
    "7": [[(0, 6), (3.7, 6), (1.3, 0)]],
    "8": [["~", (2, 3.2), (0.4, 4.6), (2, 6), (3.5, 4.7), (2, 3.2), (0.1, 1.5), (2, 0), (3.8, 1.5), (2, 3.2)]],
    "9": [["~", (3.4, 4), (1.4, 3), (0.3, 4.8), (2, 6), (3.5, 4.6), (3.3, 2), (1.6, 0)]],
    ".": [[(0.3, 0), (0.5, 0.1)]], ",": [[(0.6, 0.3), (0.1, -1.1)]], "!": [[(0.4, 6), (0.4, 1.9)], [(0.4, 0.1), (0.5, 0)]],
    "?": [["~", (0.1, 4.8), (1.6, 6), (3.2, 4.9), (2.4, 3.3), (1.6, 2.6), (1.6, 1.8)], [(1.6, 0.1), (1.7, 0)]],
    ":": [[(0.3, 0.6), (0.4, 0.7)], [(0.3, 3.4), (0.4, 3.5)]], "-": [[(0.2, 2.9), (2.3, 3)]], "+": [[(0.1, 3), (3, 3)], [(1.5, 4.5), (1.5, 1.5)]],
    "/": [[(0, -0.5), (2.6, 6.4)]], "(": [["~", (1.4, 7), (0.2, 3.2), (1.4, -0.7)]], ")": [["~", (0, 7), (1.3, 3.2), (0, -0.7)]],
    "'": [[(0.4, 6.4), (0.2, 4.9)]], "=": [[(0, 2), (3, 2)], [(0, 4), (3, 4)]], "&": [["~", (4, 0), (0.8, 4.4), (1.8, 6), (2.8, 4.8), (0.3, 2), (1.3, 0), (3.7, 2.6)]],
    "%": [[(0, 0), (4, 6)], ["~", (0.8, 6), (0, 5), (0.8, 4), (1.6, 5), (0.8, 6)], ["~", (3.2, 2), (2.4, 1), (3.2, 0), (4, 1), (3.2, 2)]],
}


def spline(pts, n=10):
    """Catmull-Rom through the points."""
    P = [np.array(p, float) for p in pts]
    if np.allclose(P[0], P[-1]):
        ends = P[-2], P[1]
    else:
        ends = P[0], P[-1]
    out = []
    for i in range(len(P) - 1):
        p0 = P[i - 1] if i else ends[0]
        p1, p2 = P[i], P[i + 1]
        p3 = P[i + 2] if i + 2 < len(P) else ends[1]
        for k in range(n):
            t = k / n
            out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t**3))
    return [tuple(q) for q in out + [P[-1]]]


class Sheet:
    """A drawing board with the pencil already in the hand. Pixels, y down."""

    def __init__(self, w, h, ground, seed=3):
        self.w, self.h = w, h
        self.rng = random.Random(seed)
        self.im = ground.resize((w * S, h * S), Image.LANCZOS).convert("RGB") if isinstance(ground, Image.Image) else Image.new("RGB", (w * S, h * S), ground)
        self.d = ImageDraw.Draw(self.im)

    def line(self, pts, w=1.6, ink="#ffffff", wob=0.5, dash=None, curve=False):
        """A hand-drawn line: it wanders a little and its weight is not even."""
        if curve:
            pts = spline(pts, 12)
        P = []
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            n = max(1, int(math.hypot(x1 - x0, y1 - y0) / 5))
            P += [(x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n) for k in range(n)]
        P.append(pts[-1])
        fx, fy, fw = (self.rng.uniform(0, 9) for _ in range(3))
        run, last = 0.0, None
        for i, (x, y) in enumerate(P):
            x += wob * math.sin(i * 0.37 + fx) * 0.8 + wob * math.sin(i * 0.11 + fy)
            y += wob * math.cos(i * 0.31 + fy) * 0.8 + wob * math.sin(i * 0.13 + fx)
            r = w * (0.5 + 0.11 * math.sin(i * 0.23 + fw)) * S
            q = (x * S, y * S)
            if last:
                run += math.hypot(q[0] - last[0], q[1] - last[1]) / S
                if not dash or run % (dash[0] + dash[1]) < dash[0]:
                    self.d.line([last, q], fill=ink, width=max(1, int(r * 2)))
                    self.d.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], fill=ink)
            last = q
        if len(P) == 1 or (len(pts) == 2 and math.hypot(pts[0][0] - pts[1][0], pts[0][1] - pts[1][1]) < 2):
            r = w * 0.75 * S
            x, y = P[0][0] * S, P[0][1] * S
            self.d.ellipse([x - r, y - r, x + r, y + r], fill=ink)

    def rect(self, x0, y0, x1, y1, **k):
        self.line([(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)], **k)

    def circle(self, x, y, r, ry=None, a0=0, a1=360, **k):
        ry = r if ry is None else ry
        n = max(8, int(r))
        self.line([(x + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), y + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)], **k)

    def fill(self, pts, col):
        self.d.polygon([(x * S, y * S) for x, y in pts], fill=col)

    def write(self, text, x, y, size=16, ink="#ffffff", w=None, slant=0.10, align="l", gap=1.7, turn=0.0, wob=0.25):
        """Draughtsman's capitals. x, y is the baseline; size the cap height."""
        k = size / 6
        w = size * 0.115 if w is None else w
        wide = sum(self._adv(c, gap) for c in text) * k
        ox = {"l": 0, "c": -wide / 2, "r": -wide}[align]
        ca, sa = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        for c in text:
            g = GLYPH.get(c.upper())
            jy, js = self.rng.uniform(-0.25, 0.25), self.rng.uniform(0.95, 1.05)
            for st in g or []:
                bend = st[0] == "~"
                pts = [(ox + (px + py * slant) * k * js, -(py * js + jy) * k) for px, py in (st[1:] if bend else st)]
                pts = [(x + px * ca - py * sa, y + px * sa + py * ca) for px, py in pts]
                self.line(spline(pts, 6) if bend else pts, w=w, ink=ink, wob=wob)
            ox += self._adv(c, gap) * k

    @staticmethod
    def _adv(c, gap):
        g = GLYPH.get(c.upper())
        if not g:
            return 3.0
        return max(p[0] for st in g for p in st if p != "~") + gap

    def done(self):
        return self.im.resize((self.w, self.h), Image.LANCZOS)


def brush(im, strokes, at, size, ink, thick=0.30, thin=0.085, slant=0.20, seed=1):
    """A sign painter's brush. strokes: centre lines (x-height 1, y up). The
    line swells where the hand pulls down and thins where it pushes up."""
    k = size * S
    d = ImageDraw.Draw(im)
    rng = random.Random(seed)
    for st in strokes:
        dab = st[0] == "dab"
        if dab:
            x, y = st[1]
            r = thick * 0.60 * k
            cx, cy = (at[0] * S + (x + y * slant) * k), at[1] * S - y * k
            poly = [(cx + r * math.cos(a) * (1.06 + 0.05 * math.sin(3 * a)), cy + r * 0.92 * math.sin(a)) for a in np.linspace(0, 6.28, 40)]
            d.polygon(poly, fill=ink)
            continue
        P = np.array(spline(st, 40))
        P = np.stack([at[0] * S + (P[:, 0] + P[:, 1] * slant) * k, at[1] * S - P[:, 1] * k], 1)
        v = np.gradient(P, axis=0)
        L = np.hypot(v[:, 0], v[:, 1]) + 1e-6
        down = np.clip(v[:, 1] / L, -0.15, 1)
        side = np.abs(v[:, 0] / L)
        w = thin + (thick - thin) * np.clip(down, 0, 1) ** 1.25 + (thick - thin) * 0.20 * side**2
        g = np.exp(-(np.linspace(-2, 2, 33) ** 2))
        w = np.convolve(np.pad(w, 16, "edge"), g / g.sum(), "valid")
        t = np.linspace(0, 1, len(w))
        w *= 0.45 + 0.55 * smooth(0, 0.05, t) * smooth(0, 0.06, 1 - t)
        w *= 1 + 0.025 * np.sin(t * 40 + rng.random() * 6)
        n = np.stack([-v[:, 1] / L, v[:, 0] / L], 1)
        for i in range(len(P)):
            r = w[i] * k / 2
            d.ellipse([P[i, 0] - r, P[i, 1] - r, P[i, 0] + r, P[i, 1] + r], fill=ink)
            if i:
                a, b = P[i - 1], P[i]
                q = w[i - 1] * k / 2
                d.polygon([tuple(a + n[i - 1] * q), tuple(b + n[i] * r), tuple(b - n[i] * r), tuple(a - n[i - 1] * q)], fill=ink)


# ---------------------------------------------------------------- grounds


def noise_img(w, h, base, amp=0.05, seed=5, fine=0.03):
    """Paper: a colour with soft blotches and a fine tooth."""
    n = 512
    a = fbm(n, 3, 3, 4, seed) * amp + fbm(n, 90, 90, 2, seed + 7) * fine
    c = np.array([int(base[i : i + 2], 16) / 255 for i in (1, 3, 5)])
    rgb = np.clip(c[None, None] * (1 + a[..., None]), 0, 1)
    return Image.fromarray((rgb * 255).astype(np.uint8), "RGB").resize((w, h), Image.BICUBIC)


def multiply(im, mask, col):
    """Lay a stain over the picture: mask 0..1 (L image or array), a colour."""
    if isinstance(mask, np.ndarray):
        mask = Image.fromarray((np.clip(mask, 0, 1) * 255).astype(np.uint8), "L").resize(im.size, Image.BICUBIC)
    tint = Image.new("RGB", im.size, col)
    return Image.composite(ImageChops.multiply(im, tint), im, mask)


def coffee_ring(im, x, y, r, col="#c79a6a", seed=4):
    w, h = im.size
    Y, X = np.mgrid[0:h, 0:w]
    a = np.arctan2(Y - y, X - x)
    d = np.hypot(X - x, Y - y)
    wob = r * (1 + 0.012 * np.sin(a * 3 + seed) + 0.008 * np.sin(a * 7))
    ring = np.exp(-(((d - wob) / (r * 0.055)) ** 2)) * (0.62 + 0.38 * np.sin(a * 1.0 + seed)) + 0.12 * (d < wob)
    return multiply(im, np.clip(ring, 0, 1) * 0.8, col)


def save(im, name, q=88):
    os.makedirs(OUT, exist_ok=True)
    f = os.path.join(OUT, f"workshop_{name}.webp")
    im.save(f, quality=q, method=6)
    print(f"workshop_{name}: {im.size}, {os.path.getsize(f) // 1024} KB")


# ---------------------------------------------------------------- the sign

FOR_FUN = [
    # F: stem, roof, middle
    [(0.66, 2.02), (0.60, 1.62), (0.47, 0.98), (0.31, 0.36), (0.12, 0.02), (-0.14, 0.02), (-0.24, 0.22)],
    [(-0.26, 1.62), (-0.16, 1.92), (0.16, 2.10), (0.62, 2.05), (1.06, 2.01), (1.40, 2.20)],
    [(0.12, 1.06), (0.44, 1.13), (0.78, 1.08), (1.02, 1.20)],
    # o, running into r
    [(1.62, 0.90), (1.40, 0.98), (1.18, 0.74), (1.14, 0.34), (1.34, 0.02), (1.64, 0.10), (1.82, 0.48), (1.76, 0.86), (1.56, 0.97), (1.60, 0.78), (1.86, 0.70), (2.10, 0.84)],
    [(2.06, 0.82), (2.18, 1.02), (2.26, 1.06), (2.32, 0.90), (2.52, 0.88), (2.60, 0.74), (2.50, 0.36), (2.52, 0.06), (2.70, 0.02), (2.88, 0.20)],
    # f, u, n in one breath
    [(3.42, 0.16), (3.66, 0.50), (3.98, 1.12), (4.14, 1.76), (4.02, 2.06), (3.84, 1.92), (3.76, 1.34), (3.70, 0.60), (3.62, -0.20), (3.50, -0.74), (3.32, -0.86), (3.24, -0.62), (3.42, -0.24), (3.80, 0.06), (4.14, 0.34)],
    [(3.50, 0.86), (3.74, 0.92), (4.00, 0.90), (4.22, 1.00)],
    [(4.14, 0.34), (4.36, 0.90), (4.40, 0.94), (4.36, 0.62), (4.34, 0.20), (4.50, 0.00), (4.74, 0.16), (4.94, 0.62), (5.02, 0.94), (4.98, 0.56), (4.98, 0.16), (5.10, 0.00), (5.28, 0.18), (5.44, 0.56)],
    [(5.44, 0.52), (5.56, 0.94), (5.60, 0.92), (5.56, 0.50), (5.48, 0.02)],
    [(5.50, 0.10), (5.66, 0.62), (5.90, 0.95), (6.10, 0.88), (6.12, 0.52), (6.08, 0.16), (6.20, 0.00), (6.42, 0.16), (6.54, 0.34)],
    ["dab", (6.86, 0.12)],
]


def sign():
    w, h = 640, 384
    im = noise_img(w * S, h * S, "#f3e6c6", 0.06, 21, 0.015)
    # brush marks in the ground coat, along the board
    m = perlin(512, 4, 120, 33)
    im = multiply(im, Image.fromarray(((m * 0.5 + 0.5).clip(0, 1) * 70).astype(np.uint8), "L").resize(im.size, Image.BICUBIC), "#d8c49a")
    brush(im, FOR_FUN, (72, 240), 72, "#a3301b", thick=0.29, thin=0.085)
    # one long stroke under it, and a border put on by hand
    brush(im, [[(0.2, -1.02), (1.6, -1.20), (3.0, -1.10), (4.6, -1.16), (6.0, -1.02), (6.9, -0.86)]], (72, 240), 72, "#5f8068", thick=0.13, thin=0.10, slant=0, seed=4)
    sh = Sheet(w, h, im, 8)
    g = "#5f8068"
    a = 22  # the border's distance from the edge
    sh.line([(a + 26, a), (w - a - 26, a)], 4.2, g, 0.9)
    sh.line([(a + 26, h - a), (w - a - 26, h - a)], 4.2, g, 0.9)
    sh.line([(a, a + 26), (a, h - a - 26)], 4.2, g, 0.9)
    sh.line([(w - a, a + 26), (w - a, h - a - 26)], 4.2, g, 0.9)
    for cx, cy, a0 in ((a, a, 0), (w - a, a, 90), (w - a, h - a, 180), (a, h - a, 270)):
        sh.circle(cx, cy, 26, a0=a0, a1=a0 + 90, w=4.2, ink=g, wob=0.5)
        sh.circle(cx + (8 if cx < w / 2 else -8), cy + (8 if cy < h / 2 else -8), 2.5, w=5, ink="#a3301b", wob=0)
    save(sh.done(), "sign", 92)


# ---------------------------------------------------------------- the blueprint


def blueprint():
    w, h = 768, 1024
    n = 512
    a = fbm(n, 3, 4, 5, 41)
    b = fbm(n, 60, 60, 2, 44)
    Y, X = np.mgrid[0:n, 0:n] / n
    edge = np.minimum(np.minimum(X, 1 - X) * 0.75, np.minimum(Y, 1 - Y))
    pale = smooth(0.03, 0.0, edge) * 0.55 + 0.10 * smooth(0.12, 0.0, edge)
    v = 1 + a * 0.18 + b * 0.05
    rgb = np.stack([0.105 * v, 0.275 * v, 0.520 * v], -1)
    rgb = rgb * (1 - pale[..., None]) + np.array([0.52, 0.66, 0.80]) * pale[..., None]
    for f, ax in ((0.335, 0), (0.665, 0), (0.5, 1)):  # the folds of a much used sheet
        d = (Y if ax == 0 else X) - f + 0.002 * a
        rgb += (0.16 * np.exp(-((d / 0.0035) ** 2)) - 0.05 * np.exp(-(((d - 0.006) / 0.006) ** 2)))[..., None] * np.array([0.8, 0.9, 1.0])
    g = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8), "RGB")
    s = Sheet(w, h, g, 12)
    ink, soft = "#eaf3fb", "#a9c8e6"

    # house metres to paper: the real one, drawn to scale
    k, ox, gy = 36.0, 356, 838
    X_ = lambda x: ox + x * k
    Y_ = lambda y: gy - y * k
    ln = lambda pts, **q: s.line([(X_(x), Y_(y)) for x, y in pts], **{"ink": ink, "w": 1.7, **q})
    bx = lambda x0, y0, x1, y1, **q: s.rect(X_(x0), Y_(y1), X_(x1), Y_(y0), **{"ink": ink, "w": 1.7, **q})

    # a faint grid
    for i in range(1, 16):
        s.line([(i * 48, 26), (i * 48, h - 26)], 0.6, "#3f6da2", 0.1)
    for i in range(1, 22):
        s.line([(26, i * 48 - 10), (w - 26, i * 48 - 10)], 0.6, "#3f6da2", 0.1)

    # the ground, and the earth hatched under it
    ln([(-8.6, 0.05), (-2.9, 0), (3, 0.02), (9.6, 0.05)], w=2.6)
    for i in range(30):
        x = -8.4 + i * 0.6
        if not -5.0 < x < 5.1:
            ln([(x, -0.1), (x - 0.35, -0.55)], w=1.0, ink=soft)
    # cellar with its vaults and pictures
    bx(-4.6, -3.4, 4.6, -0.5, w=2.2)
    for x in (-3.05, 0, 3.05):
        s.circle(X_(x), Y_(-2.0), 1.35 * k, 1.1 * k, 180, 360, w=1.3, ink=soft)
        ln([(x - 1.35, -2.0), (x - 1.35, -3.4)], w=1.2, ink=soft)
        ln([(x + 1.35, -2.0), (x + 1.35, -3.4)], w=1.2, ink=soft)
        bx(x - 0.75, -2.5, x - 0.15, -1.85, w=1.1)
        bx(x + 0.15, -2.6, x + 0.8, -2.0, w=1.1)
    # workshop
    bx(-2.76, 0.2, 2.76, 2.75, w=2.6)
    bx(-2.2, 0.45, -1.35, 2.2)  # door
    s.circle(X_(-1.52), Y_(1.3), 2, w=2, ink=ink)
    ln([(-0.7, 0.45), (-0.7, 1.3), (1.5, 1.3), (1.5, 0.45)])
    ln([(-0.7, 1.18), (1.5, 1.18)], w=1.1)
    for i in range(8):  # stair
        ln([(1.85, 0.62 + i * 0.28), (2.35, 0.62 + i * 0.28)], w=1.0)
    ln([(1.85, 0.45), (1.85, 2.75)], w=1.2)
    ln([(2.35, 0.45), (2.35, 2.75)], w=1.2)
    bx(0.25, 1.32, 0.55, 1.75, w=1.1)  # the model of the house on the bench...
    ln([(0.2, 1.75), (0.4, 1.95), (0.6, 1.75)], w=1.1)
    # surfing room and its wave
    bx(-3.06, 2.75, 4.16, 6.65, w=2.6)
    for off, wd in ((0, 2.4), (0.22, 1.2), (0.44, 1.0)):
        ln([(-2.8, 3.35 + off * 0.5), (-1.7, 3.5 + off), (-0.7, 4.3 + off * 0.7), (0.3, 5.5 - off * 0.3), (1.35, 5.95 - off), (2.1, 5.35 - off * 0.6), (2.0, 4.75), (1.6, 4.62)], w=wd, curve=True, ink=ink if off == 0 else soft)
    ln([(1.6, 3.4), (2.4, 3.2), (3.2, 3.4), (3.9, 3.25)], w=1.3, curve=True, ink=soft)
    for x in (2.9, 3.6):
        ln([(x, 2.75), (x + 0.55, 2.35), (2.76, 1.9)], w=1.2)
    # attic: the left slope done, the right one still ribs
    ln([(-3.35, 7.05), (0, 10.15), (3.35, 7.05)], w=2.6)
    ln([(-2.7, 6.65), (-2.7, 7.6)], w=2)
    ln([(2.7, 6.65), (2.7, 7.6)], w=2)
    for i in range(6):
        x = 0.4 + i * 0.46
        ln([(x, 9.78 - i * 0.43), (x, 6.65)], w=1.0, ink=soft)
    bx(-1.9, 8.6, -1.1, 10.95, w=1.8)
    # measures
    ln([(-4.0, 0), (-4.0, 10.15)], w=1.0, ink=soft)
    for y in (0, 2.75, 6.65, 10.15):
        ln([(-4.25, y - 0.12), (-3.75, y + 0.12)], w=1.3, ink=soft)

    # what is still to come: pencil lines, nothing decided
    dash = dict(dash=(9, 6), w=1.8)
    ln([(1.0, 10.0), (1.0, 13.2), (5.2, 13.2), (5.2, 9.2), (3.2, 7.35)], **dash)  # glass house
    ln([(1.0, 13.2), (3.1, 14.9), (5.2, 13.2)], **dash)
    for x in (2.05, 3.1, 4.15):
        ln([(x, 13.2), (x, 9.6 if x < 3 else 8.6)], w=1.0, dash=(4, 6), ink=soft)
    ln([(3.1, 9.0), (3.0, 10.6), (3.25, 11.6)], w=1.5, curve=True)  # with a palm in it
    for a in (-150, -120, -60, -25, 10, 195):
        r = math.radians(a)
        ln([(3.25, 11.6), (3.25 + 0.75 * math.cos(r), 11.75 - 0.35 * math.sin(r)), (3.25 + 1.25 * math.cos(r), 11.45 - 0.75 * math.sin(r))], w=1.3, curve=True)
    ln([(-3.9, 11.2), (-3.9, 14.6), (0.6, 14.6), (0.6, 11.0)], **dash)  # observatory
    ln([(-3.9, 11.2), (0.4, 11.0)], **dash)
    s.circle(X_(-1.65), Y_(14.6), 2.25 * k, 2.1 * k, 180, 360, **dash, ink=ink)
    ln([(-2.3, 15.0), (-0.4, 16.9)], w=3.4)
    ln([(-1.05, 15.95), (-0.15, 17.25)], w=5.0)
    ln([(-1.5, 15.5), (-1.7, 14.6)], w=1.4)
    ln([(-1.5, 15.5), (-1.1, 14.6)], w=1.4)
    for sx, sy in ((-4.9, 17.6), (1.6, 18.1), (3.6, 17.2), (2.7, 19.0), (-6.4, 18.8), (5.6, 18.6)):
        ln([(sx - 0.13, sy), (sx + 0.13, sy)], w=1.4)
        ln([(sx, sy - 0.13), (sx, sy + 0.13)], w=1.4)
    ln([(-3.9, 11.3), (-5.6, 11.3), (-5.6, 13.2), (-3.9, 13.2)], **dash)  # a room on a bracket
    ln([(-5.6, 11.3), (-3.9, 10.1)], w=1.4)
    s.write("?", X_(-4.95), Y_(11.75), 34, ink)
    s.circle(X_(6.9), Y_(15.6), 34, 40, **dash, ink=ink)  # and one that is not even attached
    ln([(6.1, 15.0), (6.55, 14.1)], w=1.2)
    ln([(7.7, 15.0), (7.25, 14.1)], w=1.2)
    bx(6.5, 13.55, 7.3, 14.1, w=1.5)

    # the hand's remarks
    wr = lambda t, x, y, z=12, **q: s.write(t, x, y, z, q.pop("ink", ink), **q)
    wr("WAVE GOES HERE", X_(-2.75), Y_(6.05), 13)
    wr("SHOP", X_(-0.45), Y_(2.25), 12)
    wr("EVERYTHING BEFORE", X_(-2.15), Y_(-3.95), 12)
    wr("NEXT!", X_(-1.95), Y_(7.5), 16)
    wr("GLASS HOUSE?", X_(5.45), Y_(12.3), 12)
    wr("(PALMS)", X_(5.45), Y_(11.75), 10, ink=soft)
    wr("STARS,", X_(-7.9), Y_(15.6), 13)
    wr("OBVIOUSLY", X_(-7.9), Y_(15.05), 13)
    wr("NOT SURE", X_(-9.0), Y_(12.6), 11, ink=soft)
    wr("HOW", X_(-9.0), Y_(12.1), 11, ink=soft)
    wr("TOO MUCH?", X_(5.75), Y_(17.1), 11, ink=soft)
    wr("10 M", X_(-5.5), Y_(5.0), 12, ink=soft)
    # red pencil: the decision
    red = "#ff7d62"
    s.circle(X_(-1.05), Y_(7.72), 50, 21, a0=-20, a1=352, w=2.6, ink=red, wob=1.4)
    s.line([(X_(6.0), Y_(7.4)), (X_(4.4), Y_(7.75)), (X_(3.2), Y_(8.6))], 2.4, red, 0.8, curve=True)
    s.line([(X_(3.2) + 12, Y_(8.6) - 1), (X_(3.2), Y_(8.6)), (X_(3.2) + 4, Y_(8.6) + 13)], 2.4, red, 0.4)
    s.write("FINISH ROOF", X_(5.1), Y_(6.9), 12, red)
    s.write("FIRST!", X_(5.1), Y_(6.4), 12, red)
    s.line([(X_(-3.7), Y_(5.05)), (X_(-3.25), Y_(5.05))], 1.0, soft)

    # title block
    x0, y0, x1, y1 = 496, 926, 736, 994
    s.fill([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], "#1b467f")
    s.rect(x0, y0, x1, y1, w=1.8, ink=ink)
    s.line([(x0, y0 + 32), (x1, y0 + 32)], 1.2, ink)
    s.line([(x0 + 132, y0 + 32), (x0 + 132, y1)], 1.2, ink)
    s.write("THE HOUSE", x0 + 12, y0 + 24, 15, ink)
    s.write("SCALE: ROUGHLY", x0 + 12, y0 + 54, 8.5, ink)
    s.write("SHEET 4 OF ?", x0 + 142, y0 + 54, 8.5, ink)
    s.rect(24, 24, w - 24, h - 22, w=1.6, ink=soft)
    im = coffee_ring(s.done(), 150, 905, 46, "#6f7f8e")
    save(im, "blueprint", 90)


# ---------------------------------------------------------------- papers

# where each paper sits in the atlas: x, y, w, h in pixels, y down.
# workshop.py cuts its notes and labels out with these.
PAPER = {
    "todo": (0, 0, 232, 300),
    "moose": (240, 0, 288, 224),
    "gull": (536, 0, 240, 200),
    "crayon": (784, 0, 240, 184),
    "swatch": (784, 192, 112, 232),
    "wrong": (904, 192, 120, 120),
    "wet": (904, 320, 120, 72),
    "hours": (536, 208, 240, 136),
    "news": (0, 352, 320, 376),
    "news2": (328, 352, 320, 376),
    "card": (240, 232, 168, 112),
    "tiny": (416, 232, 112, 112),
    # wrap-round labels for tins and boxes
    "t0": (656, 432, 180, 92), "t1": (844, 432, 180, 92), "t2": (656, 530, 180, 92), "t3": (844, 530, 180, 92),
    "t4": (656, 628, 180, 92), "t5": (844, 628, 180, 92), "t6": (0, 736, 180, 92), "t7": (188, 736, 180, 92),
    "ideas": (376, 736, 240, 128), "good": (624, 736, 128, 64), "eyes": (624, 808, 128, 56),
    "wheels": (760, 736, 128, 64), "misc": (760, 808, 128, 56), "more": (896, 736, 128, 64), "nails": (896, 808, 128, 56),
    # book backs, read from the side
    "b0": (0, 836, 180, 36), "b1": (188, 836, 180, 36), "b2": (0, 880, 180, 36), "b3": (188, 880, 180, 36), "b4": (0, 924, 180, 36), "b5": (188, 924, 180, 36),
    "wave": (376, 872, 240, 144), "plain": (624, 872, 120, 144), "kraft": (752, 872, 128, 144), "ruled": (888, 872, 136, 144),
}


def papers():
    n = 1024
    atlas = Image.new("RGB", (n, n), "#e9dfc6")
    pencil, blue, red = "#4b4a4d", "#2f527e", "#b8321f"

    def put(name, sh):
        x, y, w, h = PAPER[name]
        im = sh.done() if isinstance(sh, Sheet) else sh
        atlas.paste(im.resize((w, h), Image.LANCZOS), (x, y))

    def paper(name, col="#f4ead2", seed=1, amp=0.05):
        _, _, w, h = PAPER[name]
        return Sheet(w, h, noise_img(w * S, h * S, col, amp, seed), seed)

    # the list
    s = paper("todo", "#f7efd9", 2)
    for i in range(11):
        s.line([(8, 52 + i * 23), (224, 52 + i * 23)], 0.8, "#b9cbdc", 0.1)
    s.line([(34, 4), (34, 296)], 0.9, "#e0a59a", 0.1)
    s.write("TO DO", 46, 38, 21, blue)
    for i, (t, done) in enumerate((("WAVE", 1), ("FEED CAT", 1), ("STAIRS", 1), ("FIX LEAK", 0), ("MORE ROOMS", 0), ("MOOSE", 0), ("SLEEP", 0))):
        y = 76 + i * 31
        s.rect(42, y - 13, 56, y + 1, w=1.5, ink=pencil)
        s.write(t, 68, y, 13.5, blue)
        if done:
            s.line([(43, y - 6), (49, y + 1), (62, y - 19)], 2.8, red, 0.3)
    s.line([(66, 76 + 6 * 31 + 6), (128, 76 + 6 * 31 + 5)], 1.6, red, 0.8)
    s.write("(LATER)", 140, 76 + 6 * 31, 10.5, red)
    put("todo", coffee_ring(s.done(), 196, 262, 26))

    # the moose, before it was built
    s = paper("moose", "#efe3c4", 3)
    L = lambda p, **q: s.line(p, **{"ink": pencil, "w": 2.0, "wob": 0.7, **q})
    L([(92, 104), (120, 92), (172, 94), (204, 108), (208, 138), (190, 150), (116, 150), (94, 136), (92, 104)], curve=True)
    L([(100, 106), (84, 84), (66, 76), (44, 84), (38, 98), (50, 106), (74, 104), (96, 122)], curve=True)
    for sx in (0, 14):
        L([(78 + sx, 76), (70 + sx, 54), (48 + sx, 40), (54 + sx, 56), (40 + sx, 52), (52 + sx, 68), (74 + sx, 76)], w=1.7)
    for x in (112, 128, 178, 194):
        L([(x, 148), (x + (4 if x > 150 else -4), 186)], w=2.2)
    L([(70, 176), (110, 190), (160, 194), (206, 188), (238, 172)], curve=True, w=3.0)
    s.circle(62, 88, 2, w=2.6, ink=pencil)
    L([(236, 96), (236, 188)], w=1.1, ink=red)
    s.write("70", 244, 146, 12, red)
    s.write("WHY NOT A MOOSE?", 76, 28, 14, blue)
    s.write("ROCKS", 96, 214, 11, pencil)
    put("moose", s)

    # the gull and how it flaps
    s = paper("gull", "#f6edd8", 4)
    L = lambda p, **q: s.line(p, **{"ink": pencil, "w": 1.9, "wob": 0.6, **q})
    L([(78, 108), (110, 98), (150, 104), (186, 116), (150, 124), (108, 122), (78, 108)], curve=True)
    L([(118, 100), (92, 62), (40, 44), (72, 78), (108, 104)], curve=True)
    L([(130, 100), (150, 58), (206, 40), (180, 78), (142, 104)], curve=True)
    L([(124, 122), (124, 162)], w=1.2)
    s.circle(124, 170, 6, w=1.8, ink=pencil)
    L([(40, 60), (34, 84), (44, 106)], curve=True, ink=red)
    L([(37, 98), (44, 106), (50, 97)], ink=red)
    L([(212, 56), (218, 82), (206, 104)], curve=True, ink=red)
    s.write("PULL = FLAP", 66, 190, 11, blue)
    s.write("GULL", 20, 26, 15, blue)
    put("gull", s)

    # someone small has drawn the house as well
    s = paper("crayon", "#fbf7ec", 5)
    c = lambda p, col, w=5, **q: s.line(p, w, col, 1.3, **q)
    for i in range(9):
        c([(70 + i * 9, 158), (71 + i * 9, 116)], "#d4452f", 7)
        c([(66 + i * 9.6, 114), (68 + i * 9.4, 76)], "#e9b13a", 7)
    c([(60, 74), (108, 34), (158, 76)], "#8a5a33", 5)
    c([(96, 104), (108, 88), (122, 86), (128, 98), (118, 104)], "#35b0b8", 5, curve=True)
    c([(84, 158), (84, 132), (98, 132), (98, 158)], "#3a68a8", 4)
    c([(6, 162), (80, 160), (160, 164), (234, 160)], "#58a05a", 6)
    s.circle(206, 34, 14, w=6, ink="#f2b81f", wob=1)
    for a in range(0, 360, 45):
        r = math.radians(a)
        c([(206 + 20 * math.cos(r), 34 + 20 * math.sin(r)), (206 + 30 * math.cos(r), 34 + 30 * math.sin(r))], "#f2b81f", 3)
    c([(186, 158), (186, 140), (200, 138), (202, 158)], "#e08a3a", 5)
    c([(184, 138), (188, 130), (192, 137), (198, 129), (201, 138)], "#e08a3a", 4)
    s.write("CAT", 180, 180, 10, "#7a5a8a")
    put("crayon", s)

    # paint card
    s = paper("swatch", "#f8f2e4", 6)
    for i, (col, t) in enumerate((("#a8361f", "FALU"), ("#e0a63e", "SUN"), ("#7e9480", "FOG"), ("#2fa9ad", "WAVE"), ("#24406e", "NIGHT"))):
        y = 10 + i * 43
        s.fill([(10, y), (64, y + 1), (63, y + 34), (11, y + 33)], col)
        s.write(t, 70, y + 22, 8.5, pencil)
    put("swatch", s)

    s = paper("wrong", "#f7e27c", 7)
    s.write("?", 44, 92, 62, pencil, w=6.5)
    put("wrong", s)

    s = paper("wet", "#fbf5e6", 8)
    s.write("WET", 60, 32, 19, red, align="c", w=3)
    s.write("PAINT", 60, 60, 19, red, align="c", w=3)
    put("wet", s)

    s = paper("hours", "#e9dcb8", 9)
    s.rect(8, 8, 232, 128, w=2.2, ink="#6a4c32")
    s.write("OPEN", 120, 46, 25, "#6a4c32", align="c", w=3.4)
    s.write("WHEN IT IS FUN", 120, 78, 14, "#6a4c32", align="c")
    s.write("(MOSTLY NIGHTS)", 120, 106, 11, red, align="c")
    put("hours", s)

    # yesterday's paper, under the paint
    for name, head, sub in (("news", "THE DAILY PLANK", ("MORE", "SNOW")), ("news2", "WEATHER", ("STILL", "WINTER"))):
        _, _, w, h = PAPER[name]
        s = paper(name, "#ddd6c4", 10 + len(head), 0.06)
        g, k = "#6b675f", "#35322d"
        s.write(head, w / 2, 38, 21 if len(head) > 9 else 24, k, align="c", w=3.2)
        s.line([(12, 50), (w - 12, 50)], 1.6, k, 0.1)
        z = 38 if len(sub[1]) < 6 else 27
        s.write(sub[0], 14, 104, z, k, w=z * 0.16)
        s.write(sub[1], 14, 104 + z * 1.4, z, k, w=z * 0.16)
        s.fill([(188, 64), (w - 14, 64), (w - 14, 164), (188, 164)], "#a39d8e")
        s.fill([(188, 164), (188, 136), (220, 112), (250, 138), (270, 122), (w - 14, 150), (w - 14, 164)], "#ece6d6")
        s.circle(278, 86, 8, w=6, ink="#ece6d6")
        for col in range(3):
            x = 14 + col * (w - 28) / 3
            y = 180
            while y < h - 14:
                e = (w - 28) / 3 - 10
                s.line([(x, y), (x + e * (1 if s.rng.random() < 0.85 else s.rng.uniform(0.3, 0.8)), y)], 2.0, g, 0.1)
                y += 6.5 if s.rng.random() < 0.93 else 15
        put(name, s)

    # a postcard: hills, a lake and a sun
    s = paper("card", "#f5efe0", 11)
    s.fill([(8, 8), (160, 8), (160, 104), (8, 104)], "#f0b869")
    s.fill([(8, 60), (50, 40), (90, 58), (128, 36), (160, 54), (160, 104), (8, 104)], "#6d8f7b")
    s.fill([(8, 74), (160, 70), (160, 104), (8, 104)], "#3f7f98")
    s.circle(92, 34, 9, w=12, ink="#fbe7b0")
    for i in range(5):
        s.line([(60 + i * 5, 80 + i * 5), (118 - i * 4, 80 + i * 5)], 1.6, "#f3d79a", 0.3)
    put("card", s)

    s = paper("tiny", "#f0d6cf", 12)
    s.write("BUY", 14, 34, 14, blue)
    s.write("GLUE", 14, 60, 14, blue)
    s.write("BUNS", 14, 86, 14, blue)
    s.line([(12, 54), (62, 52)], 2.0, red)
    put("tiny", s)

    # tins: a colour, a name, a line of nonsense
    for i, (col, t, sub) in enumerate((("#a8361f", "BARN", "RED"), ("#dca03a", "OCHRE", "OLD GOLD"), ("#2fa3a8", "WAVE", "NO. 7"), ("#7d9380", "FOG", "GREEN"),
                                       ("#efe8d8", "SNOW", "WHITE"), ("#2a4674", "NIGHT", "5 PM"), ("#b9793c", "VARNISH", "SLOW"), ("#d98a86", "CHEEK", "PINK"))):
        s = paper(f"t{i}", "#efe4c8", 20 + i)
        dark = "#3b332b"
        s.fill([(0, 0), (180, 0), (180, 22), (0, 22)], col)
        s.fill([(0, 78), (180, 78), (180, 92), (0, 92)], col)
        s.write(t, 90, 56, 22 if len(t) < 7 else 18, dark, align="c", w=3.2)
        s.write(sub, 90, 72, 9, dark, align="c")
        put(f"t{i}", s)

    for name, t, z in (("ideas", "IDEAS", 44), ("good", "GOOD ONES", 15), ("eyes", "EYES", 22), ("wheels", "WHEELS", 20), ("misc", "MISC", 22), ("more", "MORE MISC", 14), ("nails", "NAILS", 21)):
        s = paper(name, "#efe6cf", 40 + len(t))
        _, _, w, h = PAPER[name]
        s.rect(5, 5, w - 5, h - 5, w=1.8, ink="#7a5b3c")
        s.write(t, w / 2, h / 2 + z / 2, z, "#3b332b", align="c", w=z * 0.14)
        put(name, s)

    for i, (col, t, ink) in enumerate((("#7c2f22", "HOW TO", "#e8c98a"), ("#2b4a53", "KNOTS", "#e6dcc0"), ("#c98f34", "WHY NOT", "#3a2a1c"), ("#46613f", "BIRDS", "#eadfc0"), ("#e4d7b6", "WHEELS II", "#6b2f22"), ("#3b3a55", "NIGHT SKY", "#e0cf9a"))):
        s = paper(f"b{i}", col, 60 + i, 0.08)
        s.line([(12, 4), (12, 32)], 2.0, ink, 0.1)
        s.line([(168, 4), (168, 32)], 2.0, ink, 0.1)
        s.write(t, 90, 27, 17, ink, align="c", w=2.2)
        put(f"b{i}", s)

    # a study of a wave, in blue crayon
    s = paper("wave", "#f3ebd8", 13)
    for j in range(6):  # each line of water climbs the face and falls into the barrel
        o = j / 5
        s.line([(10 + o * 30, 128 - o * 4), (70 + o * 24, 122 - o * 12), (116 + o * 12, 92 - o * 4), (136 + o * 6, 56 + o * 6), (166 + o * 2, 30 + o * 13), (200 - o * 6, 36 + o * 12), (218 - o * 16, 66 + o * 2), (212 - o * 14, 88 - o * 8)],
               3.0 - j * 0.35, "#2f7f9e" if j % 2 else "#2a5b8c", 0.8, curve=True)
    for x, y in ((206, 102), (222, 96), (214, 114), (228, 110), (196, 112)):
        s.circle(x, y, 2.4, w=1.6, ink="#2f7f9e", wob=0.2)
    s.line([(12, 134), (120, 130), (230, 134)], 2.2, "#2a5b8c", 1.0, curve=True)
    s.write("TALLER!", 22, 40, 14, "#b8321f")
    s.line([(92, 34), (150, 28)], 1.8, "#b8321f")
    put("wave", s)
    put("plain", paper("plain", "#f3e9d2", 14))
    s = paper("kraft", "#b98d5c", 15, 0.10)  # the side of the crate he stands on
    for i, t in enumerate(("THIS", "SIDE", "UP")):
        s.write(t, 64, 44 + i * 30, 21, "#4a2f1a", align="c", w=3.6)
    s.line([(24, 128), (104, 128)], 3.0, "#4a2f1a", 0.4)
    for x in (34, 94):
        s.line([(x, 124), (x, 108)], 3.0, "#4a2f1a", 0.3)
        s.line([(x - 7, 114), (x, 105), (x + 7, 114)], 3.0, "#4a2f1a", 0.3)
    put("kraft", s)
    s = paper("ruled", "#f7f1de", 16)
    for i in range(8):
        s.line([(10, 22 + i * 15), (10 + s.rng.uniform(60, 116), 22 + i * 15)], 1.7, pencil, 0.9)
    put("ruled", s)
    save(atlas, "papers", 90)


# ---------------------------------------------------------------- the window


def fern(d, rg, x, y, a, L, w, depth=0):
    """A frond of frost: a stem, and leaves of the same kind down both sides."""
    n = max(3, int(L / (30 if depth == 0 else 15)))
    bend = rg.uniform(-0.5, 0.5) / n
    px, py = x, y
    for i in range(n):
        t = (i + 1) / n
        a += bend
        nx, ny = px + math.cos(a) * L / n, py + math.sin(a) * L / n
        d.line([(px, py), (nx, ny)], fill=int(255 * (0.95 - 0.35 * t)), width=max(1, round(w * (1 - t * 0.75))))
        if depth < 2:
            leaf = L * (0.30 if depth == 0 else 0.34) * (1 - t) ** 0.7 * rg.uniform(0.7, 1.15)
            if leaf > 7:
                for sg in (-1, 1):
                    fern(d, rg, nx, ny, a + sg * rg.uniform(0.75, 1.0), leaf, w * 0.62, depth + 1)
        px, py = nx, ny


def night():
    """Blue hour through six panes, frost creeping in from their corners."""
    w, h = 512, 512
    n = 1024
    Y, X = np.mgrid[0:n, 0:n] / n
    # sky: ink above, a last cold light low down
    t = np.clip(Y / 0.72, 0, 1)[..., None]
    top, mid, low = np.array([0.030, 0.085, 0.235]), np.array([0.085, 0.215, 0.450]), np.array([0.36, 0.50, 0.66])
    rgb = np.where(t < 0.6, top + (mid - top) * (t / 0.6), mid + (low - mid) * np.clip((t - 0.6) / 0.4, 0, 1) ** 1.5)
    rgb = rgb + np.array([0.46, 0.20, 0.02]) * (0.62 * np.exp(-(((Y - 0.70) / 0.085) ** 2)) * (0.55 + 0.45 * np.cos((X - 0.72) * 3.2)))[..., None]
    rng = np.random.default_rng(5)
    for _ in range(90):
        x, y, a = rng.random(), rng.random() ** 1.4 * 0.55, rng.uniform(0.25, 1.0)
        r = rng.uniform(0.0009, 0.0021)
        rgb += (a * np.exp(-(((X - x) / r) ** 2 + ((Y - y) / r) ** 2)))[..., None]
    # moonlit snow on the ground
    hill = 0.735 + 0.03 * np.sin(X * 5 + 1) + 0.012 * np.sin(X * 13)
    snow = smooth(0, 0.006, Y - hill)
    sn = np.array([0.34, 0.47, 0.68]) * (0.85 + 0.35 * (Y - hill) / 0.3)[..., None]
    rgb = rgb * (1 - snow[..., None]) + sn * snow[..., None]
    im = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im)
    rg = random.Random(9)
    # far forest, then a few near spruces with snow on their arms
    for i in range(70):
        x, H = i / 69 * n + rg.uniform(-8, 8), rg.uniform(50, 120)
        b = (0.742 + 0.03 * math.sin(x / n * 5 + 1)) * n
        d.polygon([(x, b - H), (x - H * 0.19, b), (x + H * 0.19, b)], fill=(20, 44, 78))
    for x, H, b in ((110, 430, 905), (905, 520, 930), (330, 210, 800), (765, 260, 830)):
        for k in range(11):
            f0, f1 = k / 11, (k + 1.6) / 11
            y0, y1 = b - H * (1 - f0 * 0.96), b - H * (1 - min(f1, 1) * 0.96)
            r = H * 0.26 * f1 * rg.uniform(0.85, 1.1)
            d.polygon([(x, y0), (x - r, y1 + r * 0.16), (x - r * 0.4, y1 - 3), (x, y1 + 5), (x + r * 0.45, y1 - 3), (x + r * rg.uniform(0.9, 1.1), y1 + r * 0.16)], fill=(9, 25, 50))
            d.line([(x - r, y1 + r * 0.15), (x - r * 0.42, y1 - r * 0.22)], fill=(120, 152, 200), width=4)
            d.line([(x + r * 0.35, y1 - r * 0.24), (x + r * 0.9, y1 + r * 0.12)], fill=(92, 124, 176), width=3)
    im = im.filter(ImageFilter.GaussianBlur(1.6))
    # frost, pane by pane (2 across, 3 up): ferns that grow in from the corners
    pw, ph, q = n // 2, n // 3, 3
    haze = fbm(n, 8, 8, 5, 71)
    for pj in range(3):
        for pi in range(2):
            m = Image.new("L", (pw * q, (ph + 1) * q), 0)
            md = ImageDraw.Draw(m)
            low = 1.35 if pj == 2 else 1.0
            for cx, cy, a0 in ((0, 0, 45), (pw, 0, 135), (pw, ph, 225), (0, ph, 315)):
                reach = rg.uniform(0.50, 0.92) * ph * (low if cy else 0.85)
                for k in range(9):
                    t = k / 8 - 0.5
                    fern(md, rg, cx * q + rg.uniform(-8, 8), cy * q + rg.uniform(-8, 8), math.radians(a0 + t * 96 + rg.uniform(-5, 5)),
                         reach * q * (0.58 + 0.75 * abs(t)) * rg.uniform(0.7, 1.05), 3.0 * q)
            fr = np.asarray(m.resize((pw, ph + 1), Image.LANCZOS)).astype(float) / 255
            v, u = np.mgrid[0 : ph + 1, 0:pw]
            du, dv = np.minimum(u, pw - u) / ph, np.minimum(v, ph - v) / ph
            wall = np.minimum(du * 1.0 + dv * 0.42, dv * 1.25 + du * 0.36) + haze[pj * ph : pj * ph + ph + 1, pi * pw : pi * pw + pw] * 0.10
            mist = smooth(0.19 * low, 0.0, wall) * 0.72
            f = np.clip(np.maximum(fr * 0.92, mist) + fr * mist * 0.3, 0, 0.97)[..., None]
            box = (pi * pw, pj * ph)
            tile = np.asarray(im.crop((*box, box[0] + pw, box[1] + ph + 1))).astype(float) / 255
            ice = np.array([0.80, 0.91, 1.0]) * (0.86 + 0.14 * fr[..., None])
            im.paste(Image.fromarray((np.clip(tile * (1 - f) + ice * f, 0, 1) * 255).astype(np.uint8), "RGB"), box)
    im = im.resize((w, h), Image.LANCZOS)
    save(im, "night", 90)


# ---------------------------------------------------------------- stuffs that repeat


def birch():
    """Bark: paper white, black dashes across the trunk, a little rust."""
    n = 512
    a = fbm(n, 3, 5, 5, 81)
    peel = perlin(n, 3, 60, 82)
    v = np.stack([0.90 + a * 0.06 + peel * 0.04, 0.87 + a * 0.07 + peel * 0.04, 0.80 + a * 0.08 + peel * 0.03], -1)
    Y, X = np.mgrid[0:n, 0:n] / n
    rng = np.random.default_rng(8)
    dark = np.zeros((n, n))
    wob = fbm(n, 12, 12, 3, 83) * 0.006
    for i in range(95):
        x, y = rng.random(), rng.random()
        L, T = rng.uniform(0.02, 0.12) ** 1.0, rng.uniform(0.002, 0.006)
        if i < 7:
            L, T = rng.uniform(0.07, 0.13), rng.uniform(0.014, 0.030)
        du = np.abs((X - x + 0.5) % 1 - 0.5) / L
        dv = ((Y - y + 0.5 + wob) % 1 - 0.5) / T
        dark = np.maximum(dark, smooth(1.15, 0.7, np.hypot(du, dv)) * rng.uniform(0.6, 1))
    v = v * (1 - dark[..., None]) + np.array([0.13, 0.11, 0.10]) * dark[..., None]
    rust = smooth(0.25, 0.7, fbm(n, 4, 9, 4, 86))[..., None] * 0.35
    v = v * (1 - rust) + v * np.array([0.92, 0.72, 0.52]) * rust
    save(Image.fromarray((np.clip(v, 0, 1) * 255).astype(np.uint8), "RGB"), "birch", 86)


def knit():
    """Stocking stitch, eight by eight, grey-white so that a tint can dye it."""
    n, c = 512, 8
    Y, X = np.mgrid[0:n, 0:n] / n
    U, V = X * c, Y * c
    best = np.zeros((n, n))
    for side in (-1, 1):
        for oy in (-1, 0, 1):
            u = U % 1 - 0.5
            row = np.floor(V) + oy
            v = V - row - 0.5
            # each leg of the V leans in towards the bottom of the stitch
            cx = side * (0.255 - 0.15 * v)
            du = (u - cx) * 0.95
            dv = v * 0.60
            lean = side * 0.42
            p, q = du * math.cos(lean) + dv * math.sin(lean), -du * math.sin(lean) + dv * math.cos(lean)
            d = (p / 0.215) ** 2 + (q / 0.50) ** 2
            ply = 0.5 + 0.5 * np.sin((q * 16 + p * side * 13) * 2)
            hgt = np.sqrt(np.clip(1 - d, 0, 1)) * (0.86 + 0.14 * ply)
            best = np.maximum(best, hgt)
    fuzz = fbm(n, 64, 64, 2, 91)
    v = 0.30 + 0.62 * np.clip(best, 0, 1) ** 0.75 + fuzz * 0.05
    rgb = np.stack([v, v * 0.985, v * 0.96], -1)
    save(Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8), "RGB").resize((256, 256), Image.LANCZOS), "knit", 88)


def fleece():
    """Lambskin, from above: a crowd of small curls, each wound its own way,
    warm and dark where they meet. Colour and relief; one tile is 10 curls."""
    n, c = 512, 10
    rng = np.random.default_rng(44)
    jit, turn, wind, size = rng.uniform(0.18, 0.82, (c, c, 2)), rng.uniform(0, 6.28, (c, c)), rng.choice((-1, 1), (c, c)), rng.uniform(0.85, 1.12, (c, c))
    Y, X = np.mgrid[0:n, 0:n] / n * c
    warp = 0.10
    X, Y = X + fbm(n, 18, 18, 2, 45) * warp, Y + fbm(n, 18, 18, 2, 46) * warp
    xi, yi = np.floor(X).astype(int), np.floor(Y).astype(int)
    top, best = np.zeros((n, n)) - 9, np.zeros((n, n))
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            j, i = (yi + oy) % c, (xi + ox) % c
            dx, dy = X - (xi + ox + jit[j, i, 0]), Y - (yi + oy + jit[j, i, 1])
            r = np.hypot(dx, dy) / (0.92 * size[j, i])
            a = np.arctan2(dy, dx) * wind[j, i]
            dome = 1 - r * r
            coil = 0.5 + 0.5 * np.sin(a + r * 13.0 + turn[j, i])  # one arm, wound twice
            hair = 0.5 + 0.5 * np.sin(a * 5 + r * 62 + turn[j, i] * 5)
            h = 0.70 * dome + 0.62 * coil**0.8 * np.clip(1.2 - r, 0, 0.8) + 0.12 * hair
            best = np.where(dome > top, h, best)
            top = np.maximum(top, dome)
    h = np.clip(best, -0.2, 1.5)
    v = smooth(0.05, 1.05, h)
    lo, hi = np.array([0.80, 0.70, 0.54]), np.array([1.0, 0.975, 0.915])
    rgb = lo + (hi - lo) * v[..., None] ** 0.7
    rgb = rgb * (1 + 0.05 * fbm(n, 3, 3, 3, 47)[..., None])
    surface("workshop_fleece", rgb, h, np.full((n, n), 0.97), 4.0, size=n, q=84)


def rule():
    """One metre of folding rule: the workshop's floor is edged with it."""
    w, h = 1024, 256
    s = Sheet(w, h, noise_img(w * S, h * S, "#ecd28c", 0.08, 31, 0.02), 6)
    k = "#2a2622"
    px = w / 100
    for i in range(100):
        L = 74 if i % 10 == 0 else 54 if i % 5 == 0 else 34
        s.line([(i * px + 0.5, 0), (i * px + 0.5, L)], 2.3 if i % 5 == 0 else 1.7, k, 0.05)
        s.line([(i * px + 0.5, h), (i * px + 0.5, h - L * 0.8)], 2.3 if i % 5 == 0 else 1.7, k, 0.05)
        if i % 10 == 0:
            t = str(i) if i else "1 M"
            red = i == 0
            s.write(t, i * px + (12 if i else 14), 150, 46 if i else 50, "#b2301c" if red else k, w=6.5, slant=0.0, wob=0.15)
    im = s.done()
    # rubbed pale in the middle, grey at the lower edge
    Y, X = np.mgrid[0:256, 0:1024]
    a = fbm(1024, 14, 14, 4, 37)[:256] * 0.9 + perlin(1024, 5, 90, 38)[:256] * 0.4
    im = multiply(im, np.clip(0.18 + a * 0.45, 0, 0.7), "#b8935a")
    wear = smooth(0.35, 0.75, fbm(1024, 20, 20, 4, 39)[:256])
    im = Image.composite(Image.new("RGB", im.size, "#e9d3a0"), im, Image.fromarray((wear * 150).astype(np.uint8), "L"))
    save(im, "rule", 86)


ALL = dict(sign=sign, blueprint=blueprint, papers=papers, night=night, birch=birch, knit=knit, fleece=fleece, rule=rule)

if __name__ == "__main__":
    for name in sys.argv[1:] or ALL:
        ALL[name]()
