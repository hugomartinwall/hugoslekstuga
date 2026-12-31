"""
The land's own surfaces and small pictures, made from numbers.

    python scripts/house/modules/land_tex.py            # all of them
    python scripts/house/modules/land_tex.py soil birch # just these

Each writes public/house/tex/land_<what>.webp (colour) and, where the kit has
nothing that fits, land_<what>_n.webp (normal xy + roughness, as textures.py).
Soil and rock are neutral: every layer of the earth gets its colour from a tint.
"""

import os
import sys

import numpy as np
from PIL import Image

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


ALL = dict(soil=soil, rock=rock, birch=birch)

if __name__ == "__main__":
    for what in sys.argv[1:] or ALL:
        ALL[what]()
