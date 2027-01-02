"""
The land's own surfaces, made from numbers.

    python scripts/house/modules/land_tex.py            # all of them
    python scripts/house/modules/land_tex.py turf yard  # just these

Each writes public/house/tex/land_<what>.webp (colour) and, where the kit has
nothing that fits, land_<what>_n.webp (normal xy + roughness, as textures.py).
Turf has its own colours. The others are neutral: every bed of the earth, and
every corner of the yard, gets its colour from a tint.

Everything in here is life size. One metre of the house is five and a half
centimetres of garden, so a straw is two centimetres wide and a clover leaf as
large as a hand.
"""

import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from textures import N, OUT, blur, fbm, hash_id, mix, normal_from, perlin, smooth, worley  # noqa: E402


def put(name, rgb, h=None, rough=None, strength=1.0, size=N, nsize=None, q=84):
    os.makedirs(OUT, exist_ok=True)
    c = Image.fromarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
    if size != c.width:
        c = c.resize((size, round(size * c.height / c.width)), Image.LANCZOS)
    c.save(os.path.join(OUT, f"{name}.webp"), quality=q, method=6)
    kb = os.path.getsize(os.path.join(OUT, f"{name}.webp")) // 1024
    if h is not None:
        nx, ny = normal_from(h, strength)
        m = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, np.clip(rough, 0, 1)], -1)
        m = Image.fromarray((m * 255 + 0.5).astype(np.uint8), "RGB")
        if (nsize or size) != m.width:
            m = m.resize((nsize or size,) * 2, Image.LANCZOS)
        m.save(os.path.join(OUT, f"{name}_n.webp"), quality=q, method=6)
        kb = f"{kb} + {os.path.getsize(os.path.join(OUT, name + '_n.webp')) // 1024}"
    print(f"{name}: {kb} KB, mean {np.clip(rgb, 0, 1).mean(axis=(0, 1)).round(2)}")


def stamp(shape_fn, count, rng, *layers):
    """Calls shape_fn(rng) -> (radius_px, fn(dx, dy) -> [(mask, value) per layer])
    and lays the results over the layers, wrapping at the edges."""
    n = layers[0].shape[0]
    for _ in range(count):
        r, fn = shape_fn(rng)
        cx, cy = rng.integers(0, n, 2)
        k = int(np.ceil(r)) + 2
        ix = np.arange(-k, k + 1)
        dx, dy = np.meshgrid(ix, ix)
        rows, cols = (cy + ix) % n, (cx + ix) % n
        at = np.ix_(rows, cols)
        for lay, (m, v) in zip(layers, fn(dx, dy)):
            if lay.ndim == 3:
                lay[at] = lay[at] * (1 - m[..., None]) + np.asarray(v) * m[..., None]
            else:
                lay[at] = lay[at] * (1 - m) + v * m


# ---------------------------------------------------------------- what lies on the ground


class Litter:
    """Small flat things strewn over a surface, each on top of those before it.
    They are drawn twice as large as they are needed, run on over the edge of
    the tile, and leave their colour in one picture and how high they lie in
    another. Everything is in metres; `tile` is how many the picture shows."""

    def __init__(self, rgb, tile):
        self.n, self.px = 2 * N, 2 * N / tile
        self.c = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8), "RGB").resize((self.n,) * 2, Image.BICUBIC)
        self.h = Image.new("L", (self.n,) * 2)
        self.dc, self.dh, self.top = ImageDraw.Draw(self.c, "RGBA"), ImageDraw.Draw(self.h), 20

    def shape(self, pts, col=None, alpha=1.0, high=None):
        q = np.asarray(pts, float) * self.px
        for ox in (-self.n, 0, self.n):
            for oy in (-self.n, 0, self.n):
                r = q + (ox, oy)
                if r.max() < 0 or (r.min(0) > self.n).any() or (r.max(0) < 0).any():
                    continue
                r = [tuple(p) for p in r]
                if col is not None:
                    self.dc.polygon(r, fill=(*(int(255 * min(1, max(0, c))) for c in col), int(255 * alpha)))
                if high is not None:
                    self.dh.polygon(r, fill=int(high))

    def straw(self, at, a, long, wide, bend, col, up=14, form=0.6, light=1.22):
        """A blade, a stalk, a root: along a from `at`, bent, its two halves in
        different light and a thin shadow beside it."""
        k = np.linspace(0, 1, 9)
        ang = a + bend * (k - 0.5)
        x = at[0] + np.concatenate([[0], np.cumsum(np.cos(ang[:-1]))]) * long / 8
        y = at[1] + np.concatenate([[0], np.cumsum(np.sin(ang[:-1]))]) * long / 8
        w = wide / 2 * np.clip(np.sin(np.pi * (0.06 + 0.90 * k)), 0, 1) ** form
        nx, ny = -np.sin(ang), np.cos(ang)
        mid = np.stack([x, y], 1)
        one, other = np.stack([x + nx * w, y + ny * w], 1), np.stack([x - nx * w, y - ny * w], 1)
        col = np.asarray(col, float)
        s = 0.35 * wide + 0.003
        self.shape(np.concatenate([one, other[::-1]]) + (s * 0.5, s), (0.05, 0.04, 0.02), 0.42)
        self.shape(np.concatenate([one, other[::-1]]), col, high=self.top)
        self.shape(np.concatenate([mid, other[::-1]]), col * light, 0.9, high=self.top + up)

    def done(self):
        """The colour, and the height 0..1."""
        c = np.asarray(self.c.resize((N, N), Image.BOX), float) / 255
        return c, np.asarray(self.h.resize((N, N), Image.BOX), float) / 255


def sheen(h):
    """What lies low gets less light."""
    return 1 - 0.55 * smooth(0.02, 0.16, blur(h, 7) - h)[..., None]


# ---------------------------------------------------------------- turf


def turf():
    """The floor of a lawn, as one sees it between the blades: last year's
    straw, moss, a blade or two that has been stepped on, small clover."""
    rng = np.random.default_rng(31)
    tile = 2.4
    big, fine = fbm(N, 3, 3, 5, 500), fbm(N, 80, 80, 3, 501)
    d, i = worley(N, 46, 502)
    crumb = smooth(0.03, 0.40, d[1] - d[0])
    base = mix((0.145, 0.112, 0.074), (0.235, 0.185, 0.120), np.clip(0.45 + big * 0.5 + fine * 0.3 + (hash_id(i, 503) - 0.5) * 0.5, 0, 1))
    L = Litter(base * (0.55 + 0.45 * crumb)[..., None], tile)
    at = lambda: rng.random(2) * tile
    STRAW = np.array([(0.66, 0.56, 0.36), (0.55, 0.46, 0.29), (0.75, 0.66, 0.46), (0.45, 0.37, 0.23), (0.60, 0.55, 0.33)])
    GREEN = np.array([(0.27, 0.40, 0.14), (0.36, 0.47, 0.17), (0.22, 0.34, 0.12), (0.44, 0.50, 0.20)])
    MOSS = np.array([(0.33, 0.41, 0.12), (0.45, 0.50, 0.17), (0.25, 0.34, 0.10), (0.52, 0.53, 0.22)])

    def straws(n, long, wide, cols, dark):
        for _ in range(n):
            L.top += 0.02
            L.straw(at(), rng.random() * 6.28, rng.uniform(*long), rng.uniform(*wide), rng.normal(0, 0.55), cols[rng.integers(len(cols))] * rng.uniform(*dark))

    def moss(n):
        for _ in range(n):
            c, r, k = at(), rng.uniform(0.030, 0.062), MOSS[rng.integers(len(MOSS))]
            m = rng.integers(8, 13)
            o = rng.random() * 6.28
            for j in range(m):
                a = o + 6.283 * j / m + rng.normal(0, 0.12)
                L.straw(c + np.array([np.cos(a), np.sin(a)]) * r * 0.12, a, r * rng.uniform(0.75, 1.1), 0.017, rng.normal(0, 0.3), k * rng.uniform(0.75, 1.1), up=8)
            for j in range(5):
                a = o + 1.2566 * j
                L.straw(c, a, r * 0.42, 0.013, 0, k * 1.35, up=12)

    straws(620, (0.25, 1.1), (0.010, 0.028), STRAW, (0.45, 0.75))
    # the moss grows in patches
    for _ in range(26):
        c, r = at(), rng.uniform(0.07, 0.24)
        was, at0 = at, c
        at = lambda: at0 + rng.normal(0, r, 2)
        moss(int(8 + r * 130))
        at = was
    straws(330, (0.3, 1.3), (0.012, 0.034), STRAW, (0.65, 1.0))
    straws(190, (0.35, 1.0), (0.026, 0.050), GREEN, (0.6, 1.0))
    moss(70)
    straws(120, (0.3, 1.2), (0.014, 0.030), STRAW, (0.85, 1.15))
    for _ in range(15):  # clover: three leaflets, each with its pale arrow
        c, o, s, k = at(), rng.random() * 6.28, rng.uniform(0.075, 0.13), np.array((0.27, 0.37, 0.15)) * rng.uniform(0.75, 1.15)
        L.top += 2
        for j in range(3):
            a = o + 2.094 * j + rng.normal(0, 0.08)
            t = np.linspace(0, 1, 9)
            w = 0.47 * np.sin(np.pi * np.clip(0.05 + 0.80 * t**0.85, 0, 1)) ** 0.9
            rot = np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])
            line = lambda u, v: c + (np.stack([u, v], 1) * s) @ rot
            edge = np.concatenate([np.stack([t, w], 1), [(0.93, 0)], np.stack([t, -w], 1)[::-1]])
            L.shape(line(edge[:, 0], edge[:, 1]) + 0.008, (0.04, 0.05, 0.02), 0.45)
            L.shape(line(edge[:, 0], edge[:, 1]), k, high=L.top + 12)
            L.shape(line(np.append(t, 0.93), np.append(w, 0)), k * 1.14, 0.7, high=L.top + 18)
            L.shape(line(np.array([0.42, 0.62, 0.42, 0.50, 0.74, 0.50]), np.array([0.36, 0, -0.36, -0.40, 0, 0.40])), k * 1.6, 0.40)
    rgb, h = L.done()
    rgb = rgb * sheen(h) * (1 + big * 0.10)[..., None]
    put("land_turf", rgb, h * 26 + crumb * 1.2 + fine, 0.88 + fine * 0.04, 0.8, 768, 384, 74)


def felt():
    """What a sod looks like from the side: roots as fine as hair, thousands of
    them, hanging down out of each other, with crumbs of earth in between."""
    rng = np.random.default_rng(33)
    tile = 1.3
    big, fine = fbm(N, 5, 3, 5, 520), fbm(N, 90, 60, 3, 521)
    d, i = worley(N, 60, 522)
    crumb = smooth(0.02, 0.40, d[1] - d[0])
    v = (0.30 + big * 0.10 + fine * 0.08) * (0.5 + 0.5 * crumb)
    L = Litter(np.stack([v, v * 0.90, v * 0.78], -1), tile)
    at = lambda: rng.random(2) * tile
    for n, wide, lo, hi in ((1500, (0.003, 0.006), 0.26, 0.44), (1400, (0.003, 0.006), 0.36, 0.56), (900, (0.003, 0.007), 0.48, 0.72), (260, (0.004, 0.009), 0.62, 0.92), (36, (0.009, 0.016), 0.66, 0.88)):
        for _ in range(n):
            c = rng.uniform(lo, hi)
            a = 1.571 + rng.normal(0, 0.45) + (rng.random() < 0.12) * rng.normal(0, 1.0)
            L.straw(at(), a, rng.uniform(0.07, 0.40), rng.uniform(*wide), rng.normal(0, 1.3), (c, c * rng.uniform(0.84, 0.94), c * rng.uniform(0.62, 0.80)), up=10, light=1.12)
        L.top += 14
        for _ in range(110):  # crumbs that hang on
            c, r, k = at(), rng.uniform(0.005, 0.018), rng.uniform(0.22, 0.44)
            a = np.arange(7) * 0.898 + rng.random()
            q = r * rng.uniform(0.7, 1.15, 7)
            L.shape(c + np.stack([np.cos(a) * q, np.sin(a) * q], 1) + 0.003, (0.04, 0.03, 0.02), 0.5)
            L.shape(c + np.stack([np.cos(a) * q, np.sin(a) * q], 1), (k, k * 0.86, k * 0.70), high=L.top + 10)
    rgb, h = L.done()
    put("land_felt", rgb * sheen(h), h * 20 + fine * 0.8 + crumb, 0.93 + fine * 0.03, 0.8, 512, 384, 74)


# ---------------------------------------------------------------- the yard


def yard():
    """Earth that has been walked on all summer: sand trodden hard, dry cracks,
    small stones worn flush with it, and bits of straw."""
    rng = np.random.default_rng(35)
    tile = 2.6
    big, mid, fine = fbm(N, 3, 3, 6, 540), fbm(N, 14, 14, 4, 541), fbm(N, 130, 130, 2, 542)
    d, i = worley(N, 210, 543)
    grain = hash_id(i, 544)
    v = 0.76 + big * 0.08 + mid * 0.07 + fine * 0.05 + (grain - 0.5) * 0.11 + (grain > 0.94) * 0.10 - (grain < 0.06) * 0.20
    h = big * 2.0 + mid * 1.6 + fine * 0.5 + grain * 0.35
    # where it dried: a net of cracks as fine as threads, here and there
    bx, by = fbm(N, 9, 9, 4, 545) * 0.022, fbm(N, 9, 9, 4, 546) * 0.022
    d2, _ = worley(N, 8, 547)
    r = bend(d2[1] - d2[0], bx, by)
    crack = smooth(0.030, 0.004, r) * smooth(0.05, 0.45, fbm(N, 3, 3, 3, 548))
    v -= crack * 0.24
    h -= crack * 2.2
    rgb = np.stack([v, v * 0.965, v * 0.915], -1)
    rough = np.full((N, N), 0.95)

    def stone(r_):
        rad = 2.4 + 15 * r_.random() ** 5
        a, sq, bump = r_.random() * np.pi, r_.uniform(0.6, 0.95), r_.random(3) * 6.28
        t = r_.uniform(0.60, 1.02)
        warm = r_.uniform(-0.05, 0.08)
        col = (t * (1 + warm), t * 0.985, t * (0.98 - warm))

        def fn(dx, dy):
            u = (dx * np.cos(a) + dy * np.sin(a)) / rad
            w = (-dx * np.sin(a) + dy * np.cos(a)) / (rad * sq)
            th = np.arctan2(w, u)
            q = np.sqrt(u * u + w * w) / (1 + 0.10 * np.sin(2 * th + bump[0]) + 0.08 * np.sin(3 * th + bump[1]) + 0.05 * np.sin(5 * th + bump[2]))
            m = smooth(1.0, 0.82, q)
            shade = np.clip(1.03 - 0.22 * q**5, 0, 1)[..., None] * np.asarray(col)
            return [(m, shade), (m, 1.2 + 2.2 * np.sqrt(np.clip(1 - q * q, 0, 1)) * min(1, rad / 8)), (m, 0.66)]

        return rad, fn

    stamp(stone, 620, rng, rgb, h, rough)
    L = Litter(rgb, tile)
    for _ in range(58):  # straw, and crumbs of bark
        straw = rng.random() < 0.55
        c = np.array((0.74, 0.66, 0.48) if straw else (0.40, 0.33, 0.26)) * rng.uniform(0.7, 1.05)
        L.top = 60
        L.straw(rng.random(2) * tile, rng.random() * 6.28, rng.uniform(0.04, 0.30) * (1 if straw else 0.5), rng.uniform(0.006, 0.014) * (1 if straw else 1.6), rng.normal(0, 0.45), c, up=12)
    rgb, up = L.done()
    put("land_yard", rgb, h + up * 7, rough + fine * 0.02, 0.9, 1024, 512, 74)


# ---------------------------------------------------------------- soil


def soil():
    """Crumbly till: aggregates, pores, pebbles of every size, a few hair roots."""
    rng = np.random.default_rng(7)
    big = fbm(N, 3, 4, 6, 200)
    fine = fbm(N, 90, 90, 3, 201)
    h = big * 1.6 + fine * 0.8
    tone = 0.79 + big * 0.09 + fine * 0.09
    # crumbs, three sizes: each a rounded lump with its own shade and a dark seam
    for cells, amp, seed in ((34, 1.0, 210), (78, 0.7, 211), (170, 0.4, 212)):
        d, i = worley(N, cells, seed)
        lump = smooth(0.02, 0.42, d[1] - d[0])
        tone += (hash_id(i, seed + 5) - 0.5) * 0.14 * amp + (lump - 0.80) * 0.15 * amp
        h += lump * 1.5 * amp
    # pores and little hollows where a crumb fell out
    d, i = worley(N, 30, 220)
    pore = (hash_id(i, 221) > 0.80) * smooth(0.24, 0.08, d[0] + fine * 0.12)
    tone -= pore * 0.30
    h -= pore * 2.4
    rgb = np.stack([tone, tone * 0.965, tone * 0.925], -1)
    rough = np.full((N, N), 0.94)

    def pebble(r):
        big_one = r.random() ** 7
        rad = 2.6 + 23 * big_one
        a, sq, bump = r.random() * np.pi, r.uniform(0.55, 0.95), r.random(3) * 6.28
        v = r.uniform(0.62, 1.02)
        warm = r.uniform(-0.05, 0.07)
        col = (v * (1 + warm), v * 0.985, v * (0.985 - warm))

        def fn(dx, dy):
            u = (dx * np.cos(a) + dy * np.sin(a)) / rad
            w = (-dx * np.sin(a) + dy * np.cos(a)) / (rad * sq)
            t = np.arctan2(w, u)
            edge = 1 + 0.10 * np.sin(2 * t + bump[0]) + 0.07 * np.sin(3 * t + bump[1]) + 0.05 * np.sin(5 * t + bump[2])
            q = np.sqrt(u * u + w * w) / edge
            m = smooth(1.0, 0.80, q)
            dome = 1.5 + 3.6 * np.sqrt(np.clip(1 - q * q, 0, 1)) * min(1.0, rad / 9)
            shade = np.clip(1.02 - 0.24 * q**4, 0, 1)[..., None] * np.asarray(col)
            return [(m, shade), (m, dome), (m, 0.72)]

        return rad, fn

    stamp(pebble, 1500, rng, rgb, h, rough)

    # hair roots: thin pale threads that wander downwards
    for _ in range(46):
        x, y, a = rng.random() * N, rng.random() * N, rng.normal(1.57, 0.5)
        c = np.array([0.93, 0.86, 0.74]) * rng.uniform(0.7, 1.0)
        for k in range(int(rng.uniform(60, 230))):
            a += rng.normal(0, 0.16)
            x, y = x + np.cos(a), y + np.sin(a)
            xi, yi = int(x) % N, int(y) % N
            rgb[yi, xi] = rgb[yi, xi] * 0.35 + c * 0.65
            h[yi, xi] += 1.2
    put("land_soil", rgb, h, rough + fine * 0.03, 1.0, 1024, 768, 74)


# ---------------------------------------------------------------- rock


def bend(a, dx, dy):
    """Look `a` up somewhere else: dx, dy in tiles, wrapping."""
    n = a.shape[0]
    y, x = np.mgrid[0:n, 0:n]
    x, y = (x + dx * n) % n, (y + dy * n) % n
    x0, y0 = x.astype(int) % n, y.astype(int) % n
    fx, fy = x - np.floor(x), y - np.floor(y)
    x1, y1 = (x0 + 1) % n, (y0 + 1) % n
    return (a[y0, x0] * (1 - fx) + a[y0, x1] * fx) * (1 - fy) + (a[y1, x0] * (1 - fx) + a[y1, x1] * fx) * fy


def rock():
    """Bedded stone, split along its layers: limestone, slate, old gneiss."""
    V = np.arange(N)[:, None] / N
    warp = fbm(N, 2, 3, 6, 300) * 0.055
    fine = fbm(N, 70, 110, 3, 301)
    big = fbm(N, 3, 4, 6, 302)
    # beds of different thickness; the edge between two is a small ledge
    rng = np.random.default_rng(9)
    cuts = np.sort(rng.random(21))
    v = (V + warp) % 1.0
    k = np.searchsorted(cuts, v) % len(cuts)
    lo = np.where(k > 0, cuts[k - 1], cuts[-1] - 1)
    hi = np.where(v > cuts[-1], cuts[0] + 1, cuts[k])
    lo = np.where(v > cuts[-1], cuts[-1], lo)
    f = np.clip((v - lo) / (hi - lo), 0, 1)
    shade, depth = rng.random(len(cuts)), rng.random(len(cuts))
    w = (hi - lo) * N
    open_ = np.clip(0.55 + fbm(N, 5, 3, 3, 310) * 1.3, 0.12, 1)
    seam = np.exp(-np.minimum(f, 1 - f) * w / 1.9) * open_
    h = depth[k] * 2.6 - seam * 3.0 + f * 1.4
    # joints: steep cracks that wander and die out, and a net of hair cracks
    bx, by = fbm(N, 7, 7, 5, 304) * 0.035, fbm(N, 7, 7, 5, 314) * 0.035
    d, _ = worley(N, 4, 303, stretch=(1, 2))
    r1 = bend(d[1] - d[0], bx, by)
    crack = smooth(0.022, 0.003, r1) * smooth(-0.05, 0.35, fbm(N, 3, 3, 3, 315))
    d2, i2 = worley(N, 11, 305, stretch=(1, 2))
    r2 = bend(d2[1] - d2[0], bx * 1.4, by * 1.4)
    crack2 = smooth(0.045, 0.006, r2) * smooth(0.0, 0.4, fbm(N, 4, 4, 3, 307))
    pits = smooth(0.42, 0.75, fbm(N, 60, 60, 2, 316))
    h += -crack * 3.6 - crack2 * 1.3 - pits * 1.4 + big * 3.0 + fine * 0.8 + bend(hash_id(i2, 308) - 0.5, bx, by) * 1.1
    t = 0.80 + (shade[k] - 0.5) * 0.15 + big * 0.11 + fine * 0.07 - seam * 0.16 - crack * 0.26 - crack2 * 0.09 - pits * 0.06
    rgb = np.stack([t, t * 0.985, t * 0.965], -1)
    # a little rust bleeding out of the seams
    rust = smooth(0.05, 0.6, fbm(N, 5, 7, 4, 309)) * np.clip(blur(seam, 5) * 2.2 + 0.12, 0, 1)
    rgb = mix(rgb, rgb * np.array([1.04, 0.83, 0.62]), rust * 0.8)
    put("land_rock", rgb, h, 0.84 + fine * 0.05 - crack * 0.05, 1.0, 1024, 768, 78)


# ---------------------------------------------------------------- birch bark


def birch():
    """White birch: peeling bands, lenticels in broken rows, black diamonds."""
    rng = np.random.default_rng(21)
    blot, streak, fine = fbm(N, 3, 5, 4, 400), fbm(N, 2, 34, 4, 401), fbm(N, 30, 160, 2, 402)
    t = 0.90 + blot * 0.05 + streak * 0.08 + fine * 0.03
    rgb = np.stack([t, t * 0.985, t * 0.95], -1)
    # pinkish new bark where the old has peeled, with the curl's shadow above
    p = fbm(N, 3, 9, 5, 403)
    peel = smooth(0.24, 0.30, p)
    curl = smooth(0.17, 0.24, p) * (1 - smooth(0.24, 0.27, p))
    rgb = mix(rgb, np.array([0.87, 0.70, 0.56]) * (0.93 + streak[..., None] * 0.3), peel * 0.6)
    rgb *= (1 - curl * 0.18)[..., None]
    dark = np.zeros((N, N))
    rows = rng.random(34) * N  # they stand in rows round the trunk

    for _ in range(620):
        w, k, m0 = 5 + 46 * rng.random() ** 2.2, rng.uniform(0.9, 2.7), rng.uniform(0.35, 0.95)
        cx, cy = int(rng.random() * N), int((rng.choice(rows) + rng.normal(0, 5)) if rng.random() < 0.75 else rng.random() * N)
        ix, iy = np.arange(-int(w) - 2, int(w) + 3), np.arange(-5, 6)
        dx, dy = np.meshgrid(ix, iy)
        q = np.sqrt((dx / w) ** 4 + (dy / k) ** 2)
        at = np.ix_((cy + iy) % N, (cx + ix) % N)
        dark[at] = np.maximum(dark[at], smooth(1.1, 0.5, q) * m0)
    rag = fbm(N, 26, 60, 4, 404)
    rag2 = fbm(N, 7, 16, 4, 405)
    yy, xx = np.mgrid[0:N, 0:N]
    for _ in range(11):
        w, k = rng.uniform(34, 84), rng.uniform(13, 40)
        dx = (xx - rng.random() * N + N / 2) % N - N / 2
        dy = (yy - rng.random() * N + N / 2) % N - N / 2
        q = np.abs(dx / w) ** 0.85 + np.abs(dy / k) + rag * 0.55 + rag2 * 0.55
        dark = np.maximum(dark, smooth(1.0, 0.78, q))
    rgb = mix(rgb, np.array([0.125, 0.10, 0.09]) * (1 + rag[..., None] * 0.6), np.clip(dark, 0, 1) * 0.94)
    put("land_birch", rgb, size=768, q=80)


ALL = dict(turf=turf, felt=felt, yard=yard, soil=soil, rock=rock, birch=birch)

if __name__ == "__main__":
    for what in sys.argv[1:] or ALL:
        ALL[what]()
