"""
What stands behind it all: the real garden, out of focus.

The toy house stands in the grass of a real garden, and it is photographed with
a long lens. This is the rest of that photograph. A garden is built here in real
metres, with real leaves, at about nine on a June evening; the sun stands low
behind it to the right and breaks in the leaves. It is photographed once in
every direction from where the camera stands, and then put out of focus the way
a lens does it: every small light becomes a flat round disc.

    python scripts/house/garden_view.py                     # all of it (a quarter of an hour)
    python scripts/house/garden_view.py --take              # only the sharp picture, into build/garden/
    python scripts/house/garden_view.py --develop           # only the rest: light, blur, files
    python scripts/house/garden_view.py --look /tmp/a.png   # what the windows see of it
    python scripts/house/garden_view.py --sharp /tmp/a.png  # the sharp picture, as it was taken
    python scripts/house/garden_view.py --plan /tmp/a.png   # from above: where the sun gets in
    --fine n   dots round the whole circle (3072)     --spp n   rays for each (16)

METRES here are real ones, not the house's. x right, y up, z toward the viewer,
who stands at x = z = 0 with his eye 0.35 above the lawn and looks toward -z.
A place is an angle and a distance: `spot(20, 12)` is twelve metres away,
twenty degrees to the right of straight ahead.

What comes out is public/house/tex/garden.webp: all the way round (the middle is
-z, the angle grows to the right) and from LOW to HIGH degrees up, each colour
kept as its logarithm, v = (log2(x) + 9) / 11.5. `unpack` reads it again. And
build/garden.exr, the whole globe, for whole.py: that one is turned a quarter,
because Blender has its middle at +x, and it is nearly sharp, because the camera
there has a lens of its own.
"""

import math
import os
import random
import sys
import time

import bpy
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import BUILD, SUN, TEX, to_blender  # noqa: E402
import plants as P  # noqa: E402

A = sys.argv[1:]
opt = lambda n, d=None: A[A.index(n) + 1] if n in A else d
HERE = os.path.join(BUILD, "garden")
EYE = 0.35
LOW, HIGH = -22.5, 45.0
UP = np.array([0.0, 1.0, 0.0])


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


SUNWARD = unit(-np.array(SUN))


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return np.asarray(a, float) * (1 - t) + np.asarray(b, float) * t


def hill(x, z):
    """0 to 1: the field that rises on the other side of the hedge, to the right."""
    a = np.degrees(np.arctan2(x, -z))
    return smooth(34, 135, np.hypot(x, z)) * smooth(-9, 6, a) * smooth(88, 58, a)


def ground(x, z):
    """The lawn: a little uneven, and it climbs toward the hedge, so that one sees more of it."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    d = np.hypot(x, z)
    return 0.05 * np.sin(0.5 * x + 1.0) * np.cos(0.43 * z) * smooth(2, 6, d) + 0.040 * np.maximum(d - 7, 0) * (1 - 0.6 * smooth(20, 60, d)) + 7.0 * hill(x, z)


def spot(a, d, y=0.0):
    q = math.radians(a)
    x, z = d * math.sin(q), -d * math.cos(q)
    return np.array([x, float(ground(x, z)) + y, z])


# ---------------------------------------------------------------- shapes


class Stuff:
    """A mesh in the making: corners, faces of three or four, a colour for each corner."""

    def __init__(self):
        self.v, self.f, self.c, self.n = [], [], [], 0

    def add(self, v, faces, c):
        """faces: one array of them, or a list of arrays, each of its own kind."""
        v = np.asarray(v, np.float32).reshape(-1, 3)
        for f in faces if isinstance(faces, list) else [faces]:
            f = np.asarray(f, np.int64) + self.n
            self.f.append(f if f.shape[1] == 4 else np.concatenate([f, np.full((len(f), 1), -1)], 1))
        self.v.append(v)
        self.c.append(np.broadcast_to(np.asarray(c, np.float32), v.shape))
        self.n += len(v)
        return self

    def plant(self, p, at=(0, 0, 0), turn=0.0, scale=0.055):
        """One of plants.py, whose metres are the toy house's."""
        v = np.asarray(p.verts) * scale @ P.turn("y", turn).T + np.asarray(at)
        return self.add(v, [np.array([f for f in p.faces if len(f) == k]) for k in (3, 4) if any(len(f) == k for f in p.faces)], p.tints)

    def mesh(self, name, mat):
        v, f = np.concatenate(self.v), np.concatenate(self.f)
        real = f >= 0
        size = real.sum(1)
        me = bpy.data.meshes.new(name)
        me.vertices.add(len(v))
        me.vertices.foreach_set("co", np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1).ravel())
        me.loops.add(int(size.sum()))
        me.loops.foreach_set("vertex_index", f[real].astype(np.int32))
        me.polygons.add(len(f))
        me.polygons.foreach_set("loop_start", np.concatenate([[0], np.cumsum(size)[:-1]]).astype(np.int32))
        me.update(calc_edges=True)
        tint = me.color_attributes.new("Tint", "FLOAT_COLOR", "POINT")
        tint.data.foreach_set("color", np.concatenate([np.concatenate(self.c), np.ones((len(v), 1), np.float32)], 1).ravel())
        me.materials.append(mat)
        return me


def tube(o, pts, r, tint, sides=6):
    """A trunk or a bough through points. r and tint: one, or one for each."""
    p = np.asarray(pts, float)
    n = len(p)
    r = np.broadcast_to(np.asarray(r, float), (n,))
    d = unit(np.gradient(p, axis=0))
    s = unit(np.cross(d, [0.31, 0.12, 0.94]))
    t = np.cross(s, d)
    q = np.arange(sides) * 2 * np.pi / sides
    v = p[:, None] + (s[:, None] * np.cos(q)[None, :, None] + t[:, None] * np.sin(q)[None, :, None]) * r[:, None, None]
    i, j = np.meshgrid(np.arange(n - 1), np.arange(sides), indexing="ij")
    k = (j + 1) % sides
    f = np.stack([i * sides + j, i * sides + k, (i + 1) * sides + k, (i + 1) * sides + j], -1).reshape(-1, 4)
    o.add(v.reshape(-1, 3), f, np.repeat(np.broadcast_to(np.asarray(tint, float), (n, 3)), sides, 0))


def leaves(o, at, along, face, long, wide, tint, fold=0.22):
    """One leaf for every row of `at`: a folded lozenge along `along`, its face toward `face`."""
    n = len(at)
    along = unit(along)
    side = unit(np.cross(along, face))
    up = np.cross(side, along)
    long, wide = np.broadcast_to(long, (n,))[:, None], np.broadcast_to(wide, (n,))[:, None] * 0.5
    mid = at + along * long * 0.42
    v = np.stack([at, mid + side * wide + up * wide * fold, at + along * long, mid - side * wide + up * wide * fold], 1)
    o.add(v.reshape(-1, 3), np.arange(n * 4).reshape(n, 4), np.repeat(np.broadcast_to(tint, (n, 3)), 4, 0))


def tints(rng, n, a, b, vary=0.25):
    a, b = P.colour(a), P.colour(b)
    return (a + (b - a) * rng.random((n, 1))) * rng.uniform(1 - vary, 1 + vary, (n, 1))


def sprays(o, rng, at, along, long, n, leaf, a, b, droop=0.35, flat=0.9):
    """Shoots, one for every row of `at`, with n leaves to the left and right of each."""
    m = len(at)
    s = (np.arange(n) + rng.random((m, n))) / n
    p = at[:, None] + along[:, None] * (long[:, None] * s)[..., None]
    p[..., 1] -= droop * long[:, None] * s * s
    side = unit(np.cross(along, UP))[:, None] * np.where(np.arange(n) % 2, 1, -1)[None, :, None]
    d = along[:, None] * 0.55 + side * 0.85 + rng.normal(0, 0.35, (m, n, 3))
    d[..., 1] -= 0.25
    face = UP * flat + rng.normal(0, 0.55, (m, n, 3))
    k = m * n
    size = leaf * rng.uniform(0.65, 1.25, k)
    leaves(o, p.reshape(-1, 3), d.reshape(-1, 3), face.reshape(-1, 3), size, size * rng.uniform(0.6, 0.85, k), tints(rng, k, a, b))


def ball(o, at, r, tint, rings=7, seg=12):
    """A lump; r: three radii."""
    t, q = np.meshgrid(np.linspace(0, np.pi, rings + 1), np.arange(seg) * 2 * np.pi / seg, indexing="ij")
    v = np.stack([np.sin(t) * np.cos(q), np.cos(t), np.sin(t) * np.sin(q)], -1).reshape(-1, 3) * np.asarray(r) + np.asarray(at)
    i, j = np.meshgrid(np.arange(rings), np.arange(seg), indexing="ij")
    k = (j + 1) % seg
    o.add(v, np.stack([i * seg + j, i * seg + k, (i + 1) * seg + k, (i + 1) * seg + j], -1).reshape(-1, 4), tint)


def block(o, size, at, tint, turn=0.0):
    """A box standing on `at`, turned (degrees) about the upright through 0, 0."""
    w, h, d = np.asarray(size, float) / 2
    v = np.array([(x, y, z) for y in (-h, h) for x, z in ((-w, -d), (w, -d), (w, d), (-w, d))]) + np.asarray(at, float) + (0, h, 0)
    o.add(v @ P.turn("y", math.radians(turn)).T, np.array([(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]), P.colour(tint))


# ---------------------------------------------------------------- what grows


def broad(seed, high=15.0, wide=5.5, foot=2.6, pads=40, pad=1.5, leaf=0.10, shoots=150, a="#2c5a1c", b="#5f8f30", trunk=0.30, bark="#3d352c", lean=0.0, core=0.0, n=11, lead=0.62, bloom=None):
    """A tree with a round crown. Its boughs end in cushions of leaves, with
    dark air between them: that is where the sky comes through. core: how much
    of the crown is closed, for a tree that lets nothing through. lead: how far
    up the crown its trunk goes. bloom: (how many, how large, a, b)."""
    rng = np.random.default_rng(seed)
    wood, green, dark, petal = Stuff(), Stuff(), Stuff(), Stuff()
    tall = high - foot
    k = np.arange(pads)
    y = 1 - 2 * (k + 0.5) / pads
    q = k * 2.39996 + rng.uniform(-0.3, 0.3, pads)
    out = np.stack([np.sqrt(1 - y * y) * np.cos(q), np.where(y < 0, y * 0.75, y), np.sqrt(1 - y * y) * np.sin(q)], 1)
    mid = np.array([lean * 0.6, foot + tall * 0.46, 0])
    c = mid + out * (rng.uniform(0.35, 1.0, pads) ** 0.5)[:, None] * [wide - pad * 0.6, tall * 0.5 - pad * 0.35, wide - pad * 0.6]
    t = np.linspace(0, 1, 11)
    line = np.stack([lean * 0.7 * t**1.4 + 0.022 * high * np.sin(6.0 * t + seed) * t, (foot + tall * lead) * t, 0.018 * high * np.sin(5.1 * t + 2 * seed) * t], 1)
    girth = trunk * (1.0 - 0.72 * t) * (1 + 0.45 * np.exp(-t * 18))
    tone = P.colour(bark)
    tube(wood, line, girth, tone, 9)
    w = np.linspace(0, 1, 6)[:, None]
    for i in range(pads):
        side = np.hypot(*(c[i] - mid)[[0, 2]])
        from_ = np.clip((c[i][1] - 0.8 * side) / line[-1][1], 0.9 * foot / line[-1][1], 0.98)  # the lower boughs leave the trunk lower down
        root = np.array([np.interp(from_, t, line[:, k]) for k in range(3)])
        far = np.linalg.norm(c[i] - root)
        bend = mix(root, c[i], 0.45) + [0, 0.14 * far, 0] + rng.normal(0, 0.07 * far, 3)
        tube(wood, root * (1 - w) ** 2 + 2 * w * (1 - w) * bend + c[i] * w**2, float(np.interp(from_, t, girth)) * np.linspace(0.5, 0.06, 6), tone, 5)
        s = pad * rng.uniform(0.7, 1.3)
        m = int(shoots * (s / pad) ** 2)
        away = unit(c[i] - mid)
        e = unit(rng.normal(0, 1, (m, 3)) + away * 0.8 + UP * 0.45)
        at = c[i] + e * [s, s * 0.6, s] * (rng.uniform(0.25, 1.1, m) ** 0.5)[:, None]
        sprays(green, rng, at, unit(e + away * 0.4 + rng.normal(0, 0.4, (m, 3)) - UP * 0.15), rng.uniform(0.3, 0.6, m) * (leaf / 0.1) ** 0.5, n, leaf, a, b)
        if core and out[i][1] < 0.6:
            ball(dark, mix(mid, c[i], 0.8), np.array([1, 0.55, 1]) * s * 0.42 * core, P.colour(a) * 0.35, 5, 9)
        if bloom:
            m = round(bloom[0] / pads)
            e = unit(rng.normal(0, 1, (m, 3)) + away * 1.1 + UP * 0.5)
            blooms(petal, rng, c[i] + e * [s, s * 0.6, s] * 1.08, bloom[1] * rng.uniform(0.6, 1.15, m), bloom[2], bloom[3], 22)
    for _ in range(24 if core else 0):  # its heart, where leaf lies on leaf
        q = unit(rng.normal(0, 1, 3)) * rng.random() ** 0.5 * 0.52
        ball(dark, mid + q * [wide, tall * 0.44, wide], np.array([1, 0.7, 1]) * wide * rng.uniform(0.16, 0.28) * core, P.colour(a) * 0.35, 5, 9)
    return dict(wood=wood, leaf=green, plain=dark, petal=petal)


def birch(seed, high=16.0, wide=2.9, foot=3.2, a="#3c6a22", b="#86ab40", leaf=0.058, lean=0.6):
    """A weeping birch: a white trunk, and twigs that hang like rain."""
    rng = np.random.default_rng(seed)
    wood, green = Stuff(), Stuff()
    t = np.linspace(0, 1, 16)
    way = rng.uniform(0, 6.28)
    line = np.stack([lean * t**1.6 * math.cos(way) + 0.10 * np.sin(4.1 * t + seed), high * t, lean * t**1.6 * math.sin(way) + 0.10 * np.sin(5.3 * t + 2 * seed)], 1)
    white, black = P.colour("#dcd8cc"), P.colour("#3b352f")
    skin = np.array([mix(black, white, float(smooth(0.0, 0.07, q) * (1 - 0.75 * smooth(0.55, 0.9, q))) * (0.80 + 0.2 * rng.random())) for q in t])
    tube(wood, line, 0.145 * (1 - t) ** 0.8 + 0.012, skin, 9)
    at, out, long = [], [], []
    boughs, k7 = 52, np.linspace(0, 1, 7)
    for i in range(boughs):
        h = (foot + (high - foot) * (i + rng.random()) / boughs) / high * 0.985
        p = np.array([np.interp(h, t, line[:, k]) for k in range(3)])
        up = (h * high - foot) / (high - foot)
        size = wide * (0.55 + 1.6 * up * (1 - up) ** 0.75) * rng.uniform(0.75, 1.2) * (1 if up < 0.9 else 0.7)
        q = i * 2.39996 + rng.uniform(-0.5, 0.5)
        flat = np.array([math.cos(q), 0, math.sin(q)])
        rise = rng.uniform(0.55, 1.0) + 0.5 * up
        s = k7[:, None]
        arm = p + flat * size * s * (1 - 0.10 * s) + UP * size * (rise * s - 0.62 * s**2.4)
        tube(wood, arm, np.linspace(0.030, 0.004, 7) * (size / wide) ** 0.7, P.colour("#4a4038"), 4)
        for s in np.linspace(0.22, 1, 9):
            here = np.array([np.interp(s, k7, arm[:, k]) for k in range(3)])
            for _ in range(5):
                w = rng.normal(0, 1, 3) * [1, 0.25, 1]
                at.append(here + w * 0.16 * size)
                out.append(unit(flat * 0.5 + w * 0.45) * rng.uniform(0.1, 0.35))
                long.append(rng.uniform(0.4, 1.5) * (0.5 + 0.5 * s) * (1.1 - 0.45 * up))
    at, out, long = np.array(at), np.array(out), np.array(long)
    n = 30
    s = (np.arange(n) + rng.random((len(at), n))) / n
    p = at[:, None] + out[:, None] * (long[:, None] * np.minimum(s * 1.6, 1.2))[..., None] - UP * (s * long[:, None] * (0.35 + 0.65 * s))[..., None]
    p += rng.normal(0, 0.022, p.shape)
    k = p.shape[0] * n
    size = leaf * rng.uniform(0.7, 1.25, k)
    leaves(green, p.reshape(-1, 3), rng.normal(0, 0.55, (k, 3)) - UP * 0.9, rng.normal(0, 1, (k, 3)), size, size * 0.85, tints(rng, k, a, b))
    return dict(wood=wood, leaf=green)


def hedge(seed, long=4.0, high=1.2, deep=0.9, leaf=0.05, n=17000, a="#2f5e1f", b="#6c9a35"):
    """It is cut once a year, in August: by June its shoots stand out again."""
    rng = np.random.default_rng(seed)
    green, dark = Stuff(), Stuff()
    top = rng.random(n) < 0.3
    x = rng.uniform(-long / 2, long / 2, n)
    side = np.where(rng.random(n) < 0.5, 1.0, -1.0)
    swell = 0.05 * np.sin(x * 2.1 + seed) + 0.04 * np.sin(x * 5.3 + 2 * seed) - rng.exponential(0.07, n) + 0.05
    y = np.where(top, high + swell, rng.uniform(0.05, high, n))
    z = np.where(top, rng.uniform(-deep / 2, deep / 2, n), side * (deep / 2 + swell) * (1 - 0.18 * (y / high) ** 3))
    out = np.where(top[:, None], UP, np.stack([0 * x, 0 * x, side], 1))
    size = leaf * rng.uniform(0.7, 1.3, n)
    leaves(green, np.stack([x, y, z], 1), rng.normal(0, 0.7, (n, 3)) + out * 0.6 - UP * 0.1, out + UP * 0.4 + rng.normal(0, 0.6, (n, 3)), size, size * 0.72, tints(rng, n, a, b))
    m = int(long * 26)
    at = np.stack([rng.uniform(-long / 2, long / 2, m), np.full(m, high), rng.uniform(-deep / 2, deep / 2, m)], 1)
    sprays(green, rng, at, unit(UP + rng.normal(0, 0.22, (m, 3))), rng.uniform(0.08, 0.34, m), 9, leaf, a, b, droop=0.0, flat=0.3)
    block(dark, (long, high * 0.86, deep * 0.62), (0, 0, 0), P.colour(a) * 0.3)
    return dict(leaf=green, plain=dark)


def turf(seed, size=1.6, n=1500, high=(0.05, 0.09), wide=0.007, bow=0.45, a="#31601f", b="#8cb33c", seg=2):
    """A square of grass."""
    rng = np.random.default_rng(seed)
    at = np.stack([rng.uniform(-size / 2, size / 2, n), np.zeros(n), rng.uniform(-size / 2, size / 2, n)], 1)
    q, h = rng.uniform(0, 6.283, n), rng.uniform(*high, n)[:, None]
    out = np.stack([np.cos(q), 0 * q, np.sin(q)], 1)
    side = np.stack([-np.sin(q + 0.6), 0 * q, np.cos(q + 0.6)], 1)
    bow = (rng.uniform(0.2, 1.6, n) * bow)[:, None]
    w = (wide * rng.uniform(0.7, 1.3, n))[:, None] * 0.5
    a, b = P.colour(a), P.colour(b)
    k = rng.uniform(0.75, 1.25, (n, 1))
    v, c = [], []
    for i in range(seg + 1):
        t = i / seg
        for s in (-1, 1) if i < seg else (0,):
            v.append(at + h * (UP * (t - 0.28 * bow * t * t) + out * bow * t * t) + side * w * s * (1 - 0.35 * t))
            c.append((a * 0.5 + (b - a * 0.5) * t) * k)
    root = (np.arange(n) * (2 * seg + 1))[:, None]
    quads = [root + [2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2] for i in range(seg - 1)]
    return dict(grass=Stuff().add(np.stack(v, 1), quads + [root + [2 * seg - 2, 2 * seg - 1, 2 * seg]], np.stack(c, 1).reshape(-1, 3)))


def blooms(o, rng, at, r, a, b, petals=26, flat=False):
    """Flowers, one for every row of `at`: petals all round, or a ring that looks up."""
    m, k = len(at), len(at) * petals
    d = rng.normal(0, 1, (m, petals, 3))
    d[..., 1] = 0.15 if flat else np.abs(d[..., 1]) + 0.1
    d = unit(d)
    r = np.broadcast_to(r, (m,))[:, None]
    face = np.broadcast_to(UP, d.shape) if flat else np.cross(d, rng.normal(0, 1, (m, petals, 3)))
    size = (r * rng.uniform(0.7, 1.0, (m, petals))).ravel()
    leaves(o, (at[:, None] + d * (r * 0.25)[..., None]).reshape(-1, 3), d.reshape(-1, 3), face.reshape(-1, 3), size, size * 0.8, tints(rng, k, a, b, 0.12), 0.3)


def border(seed, at, n, sorts):
    """A flower bed. at: where its middle line goes; sorts: (where its groups
    stand, 0 to 1, how many in each, high, across, a, b, how)."""
    rng = np.random.default_rng(seed)
    green, petal = Stuff(), Stuff()
    at = np.asarray(at, float)
    s = np.linspace(0, 1, len(at))
    place = lambda k, wide: np.stack([np.interp(k, s, at[:, 0]), 0 * k, np.interp(k, s, at[:, 2])], 1) + rng.normal(0, wide, (len(k), 3)) * [1, 0, 1]
    # its leaves, in low heaps
    heap = place(np.sort(rng.random(n)), 0.28)
    heap[:, 1] = ground(heap[:, 0], heap[:, 2])
    for h in heap:
        m, r = 60, rng.uniform(0.28, 0.48)
        e = unit(rng.normal(0, 1, (m, 3)) * [1, 0.7, 1] + UP * 0.7)
        sprays(green, rng, h + np.abs(e) * [0, 1, 0] * r * 1.3 + e * [1, 0, 1] * r, unit(e + UP * 0.6), rng.uniform(0.12, 0.28, m), 9, 0.055, "#33612a", "#6f9d44")
    for where, count, high, across, a, b, how in sorts:
        k = np.clip(np.repeat(where, count) + rng.normal(0, 0.028, count * len(where)), 0, 1)
        count = len(k)
        p = place(k, 0.24)
        p[:, 1] = ground(p[:, 0], p[:, 2]) + rng.uniform(*high, count)
        for q in p[:: 2 if count > 30 else 1]:
            tube(green, [[q[0] * 1.0 + 0.04, ground(q[0], q[2]), q[2]], q], 0.004, P.colour("#4b7638"), 3)
        if how == "spire":  # many small flowers up a stalk
            m = 9
            y = np.linspace(0, 1, m)
            at2 = (p[:, None] - UP * (y * across * 5.5)[None, :, None] + rng.normal(0, across * 0.18, (count, m, 3)) * [1, 0, 1]).reshape(-1, 3)
            blooms(petal, rng, at2, np.tile(across * (0.45 + 0.55 * y), count), a, b, 9)
        else:
            blooms(petal, rng, p, across * rng.uniform(0.8, 1.15, count) * 0.5, a, b, 13 if how == "ring" else 30, how == "ring")
            if how == "ring":
                blooms(petal, rng, p + UP * 0.006, across * 0.16, "#ffcf2e", "#e08a10", 7)
    return dict(leaf=green, petal=petal)


# ---------------------------------------------------------------- what people put there


def cottage():
    """Red boards, white corners, a tiled roof, and somebody has lit the lamps."""
    o, lit = Stuff(), Stuff()
    red, white, tile = "#a63d28", "#e9e4d6", "#5b3a2e"
    w, d, h, ridge = 9.6, 6.4, 2.9, 5.7
    block(o, (w, h, d), (0, 0, 0), red)
    block(o, (w + 0.1, 0.35, d + 0.1), (0, -0.05, 0), "#8d8a84")
    for s in (-1, 1):  # the gables, and the two sides of the roof
        o.add([(s * w / 2, h, -d / 2), (s * w / 2, h, d / 2), (s * w / 2, ridge, 0)], np.array([(0, 1, 2)]), P.colour(red))
        y0, z0 = h - 0.28, s * (d / 2 + 0.42)
        o.add([(-w / 2 - 0.3, y0, z0), (w / 2 + 0.3, y0, z0), (w / 2 + 0.3, ridge + 0.1, 0), (-w / 2 - 0.3, ridge + 0.1, 0)], np.array([(0, 1, 2, 3)]), P.colour(tile))
        for z in (-d / 2, d / 2):
            block(o, (0.2, h, 0.2), (s * w / 2, 0, z), white)
        for z in (-1, 1):  # white boards under the edge of the roof
            tube(o, [(s * (w / 2 + 0.31), h - 0.3, z * (d / 2 + 0.44)), (s * (w / 2 + 0.31), ridge + 0.08, 0)], 0.09, P.colour(white), 4)
    block(o, (0.8, 1.5, 0.7), (1.3, ridge - 0.7, 0.2), "#8f4b38")
    for x, on in ((-3.6, 0.9), (-1.5, 0.0), (2.1, 1.0), (3.9, 0.0)):
        block(o, (1.25, 1.45, 0.06), (x, 0.95, d / 2 + 0.03), white)
        block(lit if on else o, (1.0, 1.2, 0.06), (x, 1.07, d / 2 + 0.05), np.array([1.0, 0.60, 0.20]) * on if on else "#20303a")
        for dx, size in ((0, (0.07, 1.2, 0.03)), (0, (1.0, 0.06, 0.03))):
            block(o, size, (x, 1.07 if size[1] > 1 else 1.75, d / 2 + 0.09), white)
    block(o, (1.05, 2.1, 0.08), (0.3, 0.15, d / 2 + 0.05), "#3f6f6a")
    block(o, (1.9, 0.12, 1.3), (0.3, 2.45, d / 2 + 0.6), tile)
    for s in (-1, 1):
        block(o, (0.11, 2.4, 0.11), (0.3 + s * 0.85, 0.1, d / 2 + 1.15), white)
    block(o, (1.9, 0.18, 1.3), (0.3, 0, d / 2 + 0.6), "#8d8a84")
    ball(lit, (1.0, 2.15, d / 2 + 0.2), (0.11, 0.14, 0.11), (1.6, 0.9, 0.34), 5, 8)  # the lamp at the door
    return dict(plain=o, lamp=lit)


def washing(seed=3):
    """A line between two posts, with what was washed today. Along x, 6.4 long."""
    rng = np.random.default_rng(seed)
    o, cloth = Stuff(), Stuff()
    line = lambda x: 2.02 - 0.20 * (1 - (x / 3.2) ** 2)
    for s in (-1, 1):
        block(o, (0.10, 2.15, 0.10), (s * 3.2, 0, 0), "#b9b3a6")
        block(o, (0.09, 0.09, 0.9), (s * 3.2, 1.98, 0), "#b9b3a6")
    x = np.linspace(-3.2, 3.2, 17)
    for z in (-0.35, 0.35):
        tube(o, np.stack([x, line(x), 0 * x + z], 1), 0.004, P.colour("#e6e0d2"), 3)

    def hang(x0, w, long, tint, z=0.35, band=None, blow=0.10):
        nu, nv = 14, 10
        u, v = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nv))
        px = x0 + w * u
        f = rng.uniform(0, 6)
        wave = np.sin(u * w * 7.0 + f) * 0.035 * (0.3 + v) + blow * v**1.6 * (1 + 0.4 * np.sin(u * 2.4 + f))
        p = np.stack([px, line(px) - long * v, z + wave], -1)
        i, j = np.meshgrid(np.arange(nv - 1), np.arange(nu - 1), indexing="ij")
        c = np.broadcast_to(P.colour(tint), (nv, nu, 3)).copy()
        if band:
            c[(np.arange(nv) % 3) == 1] = P.colour(band)
        cloth.add(p.reshape(-1, 3), np.stack([i * nu + j, i * nu + j + 1, (i + 1) * nu + j + 1, (i + 1) * nu + j], -1).reshape(-1, 4), c.reshape(-1, 3))

    hang(-2.95, 1.75, 1.45, "#fbf7ec")
    hang(-0.85, 1.80, 1.50, "#f8f4ea", blow=0.16)
    hang(1.25, 0.55, 0.75, "#f2c14a", band="#fbf2dc")
    hang(1.95, 0.42, 0.62, "#6fb0dc")
    hang(2.50, 0.36, 0.40, "#f2919f")
    hang(-1.6, 0.5, 0.7, "#f3ead6", z=-0.35)
    hang(0.4, 0.9, 0.9, "#cfe3ea", z=-0.35)
    return dict(plain=o, cloth=cloth)


def coffee():
    """A white table and two chairs, a pot of coffee, and a jar with what the children picked."""
    o, petal = Stuff(), Stuff()
    white = "#e8e4d8"
    at = np.linspace(0, 2 * np.pi, 25)
    o.add(np.concatenate([[(0, 0.74, 0)], np.stack([0.52 * np.cos(at), 0 * at + 0.74, 0.52 * np.sin(at)], 1)]), np.array([(0, i + 1, i) for i in range(1, 25)]), P.colour(white))
    tube(o, [(0.52 * math.cos(q), 0.725, 0.52 * math.sin(q)) for q in at], 0.016, P.colour(white), 4)
    for i in range(4):
        q = i * 1.571 + 0.5
        tube(o, [(0.1 * math.cos(q), 0.72, 0.1 * math.sin(q)), (0.18 * math.cos(q), 0.35, 0.18 * math.sin(q)), (0.42 * math.cos(q), 0, 0.42 * math.sin(q))], 0.014, P.colour(white), 4)
    for x, t in ((-1.0, 75), (0.95, -70)):
        c, s = math.cos(math.radians(t)), math.sin(math.radians(t))
        at2 = lambda a, b, y: (x + a * c + b * s, y, -a * s + b * c + 0.1)
        for a in (-0.2, 0.2):
            for b in (-0.2, 0.2):
                tube(o, [at2(a, b, 0), at2(a * 0.9, b * 0.9, 0.44)], 0.013, P.colour(white), 4)
            tube(o, [at2(a, -0.2, 0.44), at2(a, -0.28, 0.92)], 0.013, P.colour(white), 4)
        for k in range(5):
            b = -0.18 + 0.09 * k
            tube(o, [at2(-0.21, b, 0.45), at2(0.21, b, 0.45)], 0.02, P.colour(white), 4)
            y = 0.56 + 0.085 * k
            tube(o, [at2(-0.2, -0.22 - 0.018 * k, y), at2(0.2, -0.22 - 0.018 * k, y)], 0.016, P.colour(white), 4)
    ball(o, (0.08, 0.84, 0.1), (0.075, 0.11, 0.075), P.colour("#2f6cc0"))
    for x, z in ((-0.25, 0.12), (0.28, -0.1)):
        ball(o, (x, 0.775, z), (0.04, 0.035, 0.04), P.colour("#f6f1e4"), 4, 8)
    rng = np.random.default_rng(1)
    blooms(petal, rng, np.array([(-0.08, 0.99, -0.12)]) + rng.normal(0, 0.06, (11, 3)), 0.03, "#f6f4ea", "#f29ab0", 9)
    return dict(plain=o, petal=petal)


# ---------------------------------------------------------------- what it is made of


def matter(name, thin=0.0, warm=(1.6, 1.35, 0.35), shine=0.0, rough=0.4, glow=0.0):
    """Everything takes its colour from its corners. thin: how much of the
    light goes through, warm: what it does to its colour on the way; shine:
    how much it glitters; glow: it gives light itself."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    out, tint = N("ShaderNodeOutputMaterial"), N("ShaderNodeVertexColor")
    tint.layer_name = "Tint"
    if glow:
        last = N("ShaderNodeEmission")
        last.inputs[1].default_value = glow
        L(tint.outputs[0], last.inputs[0])
    else:
        last = N("ShaderNodeBsdfDiffuse")
        L(tint.outputs[0], last.inputs[0])
    if thin:
        k, through, half = N("ShaderNodeVectorMath"), N("ShaderNodeBsdfTranslucent"), N("ShaderNodeMixShader")
        k.operation = "MULTIPLY"
        k.inputs[1].default_value = warm
        half.inputs[0].default_value = thin
        L(tint.outputs[0], k.inputs[0])
        L(k.outputs[0], through.inputs[0])
        L(last.outputs[0], half.inputs[1])
        L(through.outputs[0], half.inputs[2])
        last = half
    if shine:
        edge, gloss, over, k = N("ShaderNodeLayerWeight"), N("ShaderNodeBsdfGlossy"), N("ShaderNodeMixShader"), N("ShaderNodeMath")
        edge.inputs[0].default_value = 0.22
        gloss.inputs["Roughness"].default_value = rough
        gloss.inputs["Color"].default_value = (0.86, 1.0, 0.62, 1)
        k.operation = "MULTIPLY_ADD"
        k.inputs[1].default_value, k.inputs[2].default_value = 0.5, shine
        L(edge.outputs["Fresnel"], k.inputs[0])
        L(k.outputs[0], over.inputs[0])
        L(last.outputs[0], over.inputs[1])
        L(gloss.outputs[0], over.inputs[2])
        last = over
    L(last.outputs[0], out.inputs[0])
    # how far away it is, for the lens and for the air: 1 / metres, how much air is before it, 1
    ray, near, air, sum_, note = N("ShaderNodeLightPath"), N("ShaderNodeMath"), N("ShaderNodeMath"), N("ShaderNodeCombineXYZ"), N("ShaderNodeOutputAOV")
    near.operation, air.operation = "DIVIDE", "DIVIDE"
    near.inputs[0].default_value = 1.0
    air.inputs[1].default_value = 100.0
    sum_.inputs[2].default_value = 1.0
    note.aov_name = "where"
    L(ray.outputs["Ray Length"], near.inputs[1])
    L(ray.outputs["Ray Length"], air.inputs[0])
    L(near.outputs[0], sum_.inputs[0])
    L(air.outputs[0], sum_.inputs[1])
    L(sum_.outputs[0], note.inputs["Color"])
    return m


# ---------------------------------------------------------------- the evening

SUN_LIGHT = np.array([1.0, 0.62, 0.28]) * 24.0


def round_about(high, wide):
    """Which way every dot of a picture of the whole round looks: degrees to the right of -z, degrees up."""
    a = ((np.arange(wide) + 0.5) / wide - 0.5) * 360
    e = (0.5 - (np.arange(high) + 0.5) / high) * 180
    return np.meshgrid(a, e)


def ways(a, e):
    a, e = np.radians(a), np.radians(e)
    return np.stack([np.sin(a) * np.cos(e), np.sin(e), -np.cos(a) * np.cos(e)], -1)


def from_sun(a, e):
    return np.degrees(np.arccos(np.clip(ways(a, e) @ SUNWARD, -1, 1)))


def sky(a, e):
    """Pale gold low down where the sun is, a light blue-green higher up, and very bright close to the sun."""
    s, az = from_sun(a, e)[..., None], np.radians(a - 49.3)[..., None]
    toward = (0.5 + 0.5 * np.cos(az)) ** 1.6
    low = mix((0.50, 0.56, 0.56), (1.45, 1.06, 0.44), toward)
    c = mix(low, (0.36, 0.55, 0.62), smooth(-2, 42, e)[..., None])
    c = mix((0.05, 0.08, 0.03), c, smooth(-3, 0, e)[..., None])
    return c + np.array([1.0, 0.74, 0.28]) * (60 * np.exp(-s / 2.2) + 9 * np.exp(-s / 7) + 1.5 * np.exp(-s / 22))


def light_it():
    sc = bpy.context.scene
    d = bpy.data.lights.new("sun", "SUN")
    d.energy, d.angle, d.color = float(SUN_LIGHT[0]), math.radians(0.9), SUN_LIGHT / SUN_LIGHT[0]
    o = bpy.data.objects.new("sun", d)
    o.rotation_euler = to_blender(SUN).to_track_quat("-Z", "Y").to_euler()
    o.lightgroup = "sun"
    sc.collection.objects.link(o)
    a, e = round_about(512, 1024)
    px = np.ones((512, 1024, 4), np.float32)
    px[..., :3] = sky(a, e)
    im = bpy.data.images.new("sky", 1024, 512, float_buffer=True)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(px[::-1].ravel())
    im.pack()
    w = bpy.data.worlds.new("evening")
    sc.world = w
    w.lightgroup = "sky"
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    at, turned, seen, bg, out = N("ShaderNodeTexCoord"), N("ShaderNodeMapping"), N("ShaderNodeTexEnvironment"), N("ShaderNodeBackground"), N("ShaderNodeOutputWorld")
    turned.inputs["Rotation"].default_value = (0, 0, -math.pi / 2)  # Blender's own middle is +x, ours is -z
    seen.image = im
    L(at.outputs["Generated"], turned.inputs[0])
    L(turned.outputs[0], seen.inputs[0])
    L(seen.outputs[0], bg.inputs[0])
    L(bg.outputs[0], out.inputs[0])


# ---------------------------------------------------------------- the garden


# what stands where: a tree, degrees to the right, metres away, how large
TREES = (
    # to the left it is closed and dark
    ("maple", -13.5, 27.5, 1.25), ("linden", -5.5, 34.0, 1.25), ("linden", -21.0, 43.0, 1.4), ("maple", -44.0, 33.0, 1.15), ("maple", -33.0, 48.0, 1.5), ("open", -57.0, 24.0, 1.1), ("linden", -68.0, 34.0, 1.3),
    ("lilac", -14.5, 25.0, 1.0), ("lilac", -36.5, 27.0, 1.1), ("lilac", -10.5, 23.5, 0.8), ("birch1", -24.6, 21.5, 1.05), ("birch0", -36.5, 19.0, 1.0), ("lilac", -52.0, 17.0, 1.0), ("jasmine", -59.5, 15.0, 1.15),
    # to the right the sun gets in, most of all between the apple tree and the birches beyond it
    ("apple", 25.0, 12.9, 1.0), ("birch0", 8.6, 20.5, 1.0), ("birch2", 12.4, 22.5, 1.0), ("jasmine", 16.8, 17.5, 1.0), ("open", 23.5, 36.0, 1.25),
    ("birch2", 45.0, 17.5, 0.9), ("birch0", 51.5, 20.5, 1.0), ("birch1", 42.8, 25.5, 1.05), ("open", 53.0, 31.0, 1.3), ("birch2", 60.0, 23.0, 1.0), ("open", 66.0, 27.0, 1.25), ("maple", 80.0, 29.0, 1.1), ("lilac", 63.0, 16.5, 1.1), ("lilac", 74.0, 15.0, 1.0),
    # behind us it is open
    ("maple", 98.0, 34.0, 1.0), ("open", 122.0, 40.0, 1.0), ("linden", 150.0, 47.0, 1.0), ("birch0", 166.0, 38.0, 1.0), ("open", 196.0, 50.0, 1.1), ("maple", 222.0, 42.0, 1.0), ("apple", 236.0, 20.0, 1.0), ("linden", 252.0, 37.0, 1.0), ("open", 268.0, 30.0, 1.0), ("birch2", 276.0, 24.0, 0.9),
)
# these close the gap the sun comes in by. They are seen, but throw no shadow on the lawn
IN_THE_SUN = (
    ("open", 3.0, 41.0, 1.05), ("hazel", 3.0, 27.5, 0.8), ("rowan", 9.8, 31.0, 1.0), ("rowan", 15.2, 28.5, 1.05), ("open", 15.0, 41.0, 1.15), ("hazel", 20.5, 27.5, 0.85),
    ("hazel", 27.5, 25.5, 1.0), ("hazel", 33.5, 27.0, 1.15), ("hazel", 39.0, 24.5, 1.0), ("open", 31.0, 41.0, 1.15), ("maple", 37.5, 47.0, 1.2), ("open", 44.0, 43.0, 1.25), ("hazel", 48.0, 27.0, 1.1), ("hazel", 57.5, 26.0, 1.1),
)


def build():
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    for g in ("sun", "sky", "lamps"):
        sc.view_layers[0].lightgroups.add(name=g)
    look = dict(
        leaf=matter("leaf", thin=0.46, shine=0.045, rough=0.2), grass=matter("grass", thin=0.46, shine=0.03, rough=0.25),
        petal=matter("petal", thin=0.45, warm=(1.05, 1.0, 0.92)), cloth=matter("cloth", thin=0.45, warm=(1.3, 1.5, 1.85)),
        wood=matter("wood"), plain=matter("plain"), lamp=matter("lamp", glow=1.0))
    made = {}

    def make(name, parts):
        made[name] = [(k, s.mesh(f"{name}_{k}", look[k])) for k, s in parts.items() if s.n]

    def put(name, at, turn=0.0, size=1.0, sink=0.0, shade=True):
        """turn: degrees; at: where its foot is; shade: whether it stands in the way of the sun."""
        for kind, me in made[name]:
            o = bpy.data.objects.new(me.name, me)
            o.location = to_blender(np.asarray(at, float) - UP * sink)
            o.rotation_euler = (0, 0, math.radians(turn))
            o.scale = (size,) * 3 if isinstance(size, (int, float)) else (size[0], size[2], size[1])
            if kind == "lamp":
                o.lightgroup = "lamps"
            o["tree"] = name == "far" or any(name == t[0] for t in TREES + IN_THE_SUN)
            o.visible_shadow = shade
            sc.collection.objects.link(o)

    rng = np.random.default_rng(11)

    # the ground, and the lawn on it
    d = np.concatenate([[0.01], np.geomspace(0.4, 260, 60)])
    q = np.arange(180) * 2 * np.pi / 180
    D, Q = np.meshgrid(d, q, indexing="ij")
    x, z = D * np.sin(Q), -D * np.cos(Q)
    i, j = np.meshgrid(np.arange(60), np.arange(180), indexing="ij")
    k = (j + 1) % 180
    soil = mix(P.colour("#2b3a18"), P.colour("#4c6a2a"), smooth(20, 60, D)[..., None])
    hay = mix(P.colour("#8fae3c"), P.colour("#b9bb45"), 0.5 + 0.5 * np.sin(D * 0.16 + 3 * Q)[..., None])
    soil = mix(soil, hay, smooth(0.0, 0.1, hill(x, z))[..., None]) * rng.uniform(0.8, 1.2, D.shape)[..., None]
    o = Stuff().add(np.stack([x, ground(x, z) - 0.01, z], -1).reshape(-1, 3), np.stack([i * 180 + j, i * 180 + k, (i + 1) * 180 + k, (i + 1) * 180 + j], -1).reshape(-1, 4), soil.reshape(-1, 3))
    make("ground", dict(plain=o))
    put("ground", (0, 0, 0))
    for i, (a, b) in enumerate((("#31601f", "#8cb33c"), ("#3a6a20", "#a2bd48"), ("#2f5c1d", "#77a336"))):
        make(f"lawn{i}", turf(i, a=a, b=b))
        make(f"rough{i}", turf(20 + i, 1.1, 620, (0.10, 0.27), 0.008, 0.7, a, ("#a9b85a", "#8fae45", "#b9b673")[i], 3))
    step = 1.3
    for gx in np.arange(-27, 27, step):
        for gz in np.arange(-27, 27, step):
            px, pz = gx + rng.uniform(-0.3, 0.3), gz + rng.uniform(-0.3, 0.3)
            far = math.hypot(px, pz)
            if far > 27 or far < 1.2 or (pz > 4 and far > 14):
                continue
            put(f"lawn{rng.integers(3)}", (px, ground(px, pz), pz), rng.uniform(0, 360), float(rng.uniform(0.95, 1.25) * (1 + 0.5 * smooth(8, 22, far))))
    for _ in range(190):  # where nobody mows: round where we stand
        a, far = rng.uniform(-180, 180), 1.5 + 4.6 * rng.random() ** 0.7
        p = spot(a, far)
        put(f"rough{rng.integers(3)}", p, rng.uniform(0, 360), float(rng.uniform(0.75, 1.15) * (1 - 0.45 * smooth(4.2, 6.3, far))))
    rr = random.Random(4)  # life-size flowers in the unmown grass
    o = dict(petal=Stuff(), grass=Stuff())
    for kind, make_one, count in (
        ("daisy", lambda: P.daisy(rr, rr.uniform(5, 7.5), 0.44, fine=False), 34), ("butter", lambda: P.buttercup(rr, rr.uniform(4.5, 6.5)), 26),
        ("clover", lambda: P.clover(rr, rr.uniform(3.5, 5)), 20), ("timothy", lambda: P.timothy(rr, rr.uniform(6, 8.5)), 46)):
        for _ in range(count):
            a = rr.uniform(-180, 180)
            p = spot(a, rr.uniform(3.4, 6.2))
            o["grass" if kind == "timothy" else "petal"].plant(make_one(), p, rr.uniform(0, 6.28))
    make("wildflowers", o)
    put("wildflowers", (0, 0, 0))

    # the flower bed, from behind the house and away to the right
    bed = [spot(a, far) for a, far in ((2, 13.6), (7, 12.6), (12, 11.4), (17, 10.3), (22, 9.5), (27, 9.1))]
    make("bed", border(7, bed, 42, (
        ((0.10, 0.42, 0.76), 11, (0.42, 0.72), 0.115, "#f7c3d2", "#e0608f", "round"), ((0.26, 0.56, 0.92), 10, (0.45, 0.75), 0.11, "#fff8ee", "#f6dcd6", "round"), ((0.05, 0.34, 0.5, 0.68, 0.85), 15, (0.45, 0.8), 0.06, "#fdfbf2", "#f4f0dc", "ring"),
        ((0.14, 0.38), 12, (0.80, 1.20), 0.055, "#c470b4", "#ee9fc4", "spire"), ((0.48,), 11, (0.85, 1.25), 0.055, "#fdf6ee", "#f3e3da", "spire"), ((0.64, 0.88), 8, (0.95, 1.35), 0.055, "#3f55c8", "#7f9bf0", "spire"),
        ((0.29, 0.43), 4, (1.3, 1.9), 0.09, "#e0609a", "#f6a8c4", "spire"), ((0.36, 0.50), 3, (1.4, 1.95), 0.09, "#fff4ee", "#f9dcdc", "spire"),
        ((0.72, 0.97), 11, (0.5, 0.8), 0.085, "#f7b733", "#ffd862", "round"), ((0.80,), 12, (0.4, 0.7), 0.08, "#e8452a", "#f5794a", "round"))))
    put("bed", (0, 0, 0))

    # the hedge, and the trees
    for i in range(3):
        make(f"hedge{i}", hedge(30 + i))
    for i, a in enumerate((-20, -10.4, -0.8, 27, 36.6, 46)):  # it is open between the birches: there one looks out over the field
        put(f"hedge{i % 3}", spot(a, 23.2), -a + rng.uniform(-3, 3), (1.02, float(rng.uniform(0.95, 1.08)), 1.0), sink=0.06)
    for i, a in enumerate((-41, -53, -65, -77, -89, 58, 70, 82, 94, 106, 118, 131, 144, 158, 172, 186, 200, 213, 226, 240, 252, 264)):
        put(f"hedge{i % 3}", spot(a, 21 + 7 * smooth(60, 120, a) + 4 * (a < 0)), -a + rng.uniform(-4, 4), (1.8, float(rng.uniform(1.0, 1.25)), 1.1), sink=0.06)
    make("maple", broad(1, 15.5, 6.3, 2.6, 46, 1.7, 0.11, 230, core=0.9))
    make("linden", broad(2, 17.0, 5.6, 3.0, 46, 1.6, 0.085, 280, "#2f5f1f", "#6b9a36", core=0.85))
    make("open", broad(3, 13.0, 4.8, 2.4, 38, 1.4, 0.095, 200, "#35631f", "#7fa53c"))
    make("apple", broad(4, 4.9, 3.1, 0.75, 32, 0.85, 0.075, 150, "#35611f", "#7d9f45", trunk=0.17, bark="#574a3d", lean=0.5, lead=0.3))
    make("lilac", broad(5, 3.0, 1.7, 0.15, 20, 0.7, 0.075, 130, "#2f5b2a", "#5f8f48", trunk=0.05, bloom=(46, 0.13, "#b79ad6", "#e6d6f0")))
    make("jasmine", broad(8, 2.3, 1.35, 0.1, 18, 0.55, 0.05, 110, "#35632a", "#76a545", trunk=0.04, bloom=(190, 0.065, "#fffdf2", "#f3eedd")))
    make("hazel", broad(7, 6.2, 3.2, 0.2, 34, 1.05, 0.09, 150, "#2f5c20", "#77a13c", trunk=0.09))
    make("rowan", broad(11, 7.4, 3.0, 0.5, 34, 0.95, 0.07, 75, "#36641f", "#8aae40", trunk=0.10))
    make("far", broad(6, 15.0, 5.8, 0.2, 46, 2.0, 0.22, 60, "#2a5424", "#4f7d38", core=1.0, n=8))
    make("birch0", birch(8))
    make("birch1", birch(9, 14.0, 2.6, 2.8, lean=1.0))
    make("birch2", birch(10, 18.0, 3.2, 4.0, lean=0.4))
    for name, a, far, size in TREES:
        put(name, spot(a, far), rng.uniform(0, 360), size, sink=0.08)
    for name, a, far, size in IN_THE_SUN:
        put(name, spot(a, far), rng.uniform(0, 360), size, sink=0.08, shade=False)
    for a in np.arange(-88, 0, 6.0):  # the wood beyond
        put("far", spot(a + rng.uniform(-1.5, 1.5), rng.uniform(56, 74)), rng.uniform(0, 360), float(rng.uniform(1.0, 1.45)), sink=0.5)
    for a in (0, 2.5, 5, 8.6, 9.8, 14.6, 18, 19.2, 24, 26.5, 31, 33, 35.5, 40, 43, 47, 49, 54, 57, 60, 63, 66, 69, 72, 75):  # and across the field, a long way off
        put("far", spot(a + rng.uniform(-0.5, 0.5), rng.uniform(138, 170)), rng.uniform(0, 360), float(rng.uniform(0.55, 0.9)), sink=1.5)
    for a in np.arange(78, 272, 9.0):
        put("far", spot(a + rng.uniform(-2, 2), rng.uniform(75, 110)), rng.uniform(0, 360), float(rng.uniform(0.8, 1.2)), sink=0.8)

    # what people put there
    make("cottage", cottage())
    put("cottage", spot(-25.0, 33.0), 25.0 - 12, 1.0)
    make("washing", washing())
    put("washing", spot(30.5, 15.2), -30.5 + 12, 1.0)
    make("coffee", coffee())
    put("coffee", spot(-46.0, 12.5), 20)

    light_it()
    n = sum(len(o.data.polygons) for o in sc.objects if o.type == "MESH")
    print(f"the garden: {len(sc.objects)} things, {sum(len(m.polygons) for p in made.values() for _, m in p) / 1000:.0f} thousand faces made, {n / 1e6:.1f} million seen, in {time.time() - t0:.0f}s")


def cycles(spp):
    sc = bpy.context.scene
    r, y = sc.render, sc.cycles
    r.engine = "CYCLES"
    y.device, y.samples, y.use_adaptive_sampling, y.use_denoising = "CPU", spp, False, False
    y.max_bounces, y.diffuse_bounces, y.glossy_bounces, y.transmission_bounces, y.transparent_max_bounces = 7, 4, 2, 5, 4
    y.sample_clamp_indirect = 8
    y.caustics_reflective = y.caustics_refractive = False
    r.threads_mode, r.threads = "FIXED", int(os.environ.get("HOUSE_THREADS", os.cpu_count() or 4))
    r.use_persistent_data = True


def read(path):
    im = bpy.data.images.load(path, check_existing=False)
    w, h = im.size
    px = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(px)
    bpy.data.images.remove(im)
    return px.reshape(h, w, 4)[::-1, :, :3].copy()


PASSES = {"sun": "Combined_sun", "sky": "Combined_sky", "lamps": "Combined_lamps", "open": "Environment", "where": "where"}


def take(name, a0, a1, e0, e1, fine, spp):
    """A sharp picture from a0 to a1 degrees round and e0 to e1 up, the light
    of the sun, of the sky and of the lamps each for itself, into build/garden/."""
    sc = bpy.context.scene
    vl = sc.view_layers[0]
    vl.use_pass_environment = True
    if not vl.aovs:
        v = vl.aovs.add()
        v.name, v.type = "where", "COLOR"
    c = bpy.data.cameras.new("eye")
    c.type, c.panorama_type = "PANO", "EQUIRECTANGULAR"
    c.longitude_min, c.longitude_max = math.radians(a0), math.radians(a1)
    c.latitude_min, c.latitude_max = math.radians(e0), math.radians(e1)
    o = bpy.data.objects.new("eye", c)
    o.location, o.rotation_euler = to_blender((0, EYE, 0)), (math.pi / 2, 0, 0)
    sc.collection.objects.link(o)
    sc.camera = o
    sc.render.resolution_x, sc.render.resolution_y = round(fine * (a1 - a0) / 360), round(fine * (e1 - e0) / 360)
    cycles(spp)
    g = bpy.data.node_groups.new("passes", "CompositorNodeTree")
    sc.compositing_node_group = g
    seen, out = g.nodes.new("CompositorNodeRLayers"), g.nodes.new("CompositorNodeOutputFile")
    os.makedirs(HERE, exist_ok=True)
    out.directory, out.file_name = HERE, name + "_"
    out.format.media_type = "IMAGE"
    out.format.file_format, out.format.color_depth, out.format.exr_codec = "OPEN_EXR", "32", "ZIP"
    for k, v in PASSES.items():
        out.file_output_items.new("RGBA", k)
        g.links.new(seen.outputs[v], out.inputs[k])
    t = time.time()
    bpy.ops.render.render()
    files = {k: os.path.join(HERE, f"{name}_{k}.exr") for k in PASSES}
    np.savez(os.path.join(HERE, name + ".npz"), at=np.array([a0, a1, e0, e1]), **{k: read(f) for k, f in files.items()})
    for f in files.values():
        os.remove(f)
    print(f"{name}: {sc.render.resolution_x} x {sc.render.resolution_y} at {spp} in {time.time() - t:.0f}s")


def plan(path, across=64, high=560):
    """From above, with the trees taken away but not their shadows: where the
    sun gets in. The lines are ten degrees apart, the rings five metres."""
    sc = bpy.context.scene
    for o in sc.objects:
        if o.get("tree"):
            o.visible_camera = False
    c = bpy.data.cameras.new("above")
    c.type, c.ortho_scale, c.clip_end = "ORTHO", across, 200
    o = bpy.data.objects.new("above", c)
    o.location = to_blender((0, 80, -across * 0.36))
    sc.collection.objects.link(o)
    sc.camera = o
    sc.render.resolution_x = sc.render.resolution_y = high
    cycles(4)
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform, sc.view_settings.exposure = "AgX", 1.0
    sc.render.image_settings.file_format, sc.render.filepath = "PNG", os.path.abspath(path)
    bpy.ops.render.render(write_still=True)
    im = Image.open(path).convert("RGB")
    d = ImageDraw.Draw(im)
    dot = lambda x, z: ((x / across + 0.5) * high, ((z + across * 0.36) / across + 0.5) * high)
    for a in range(-90, 91, 10):
        p = spot(a, 50)
        d.line([dot(0, 0), dot(p[0], p[2])], fill=(255, 255, 255) if a % 30 == 0 else (150, 150, 150))
    for r in range(5, 50, 5):
        d.arc([*dot(-r, -r), *dot(r, r)], 180, 360, fill=(150, 150, 150))
    for name, a, far, size in TREES:
        p = spot(a, far)
        x, y = dot(p[0], p[2])
        d.ellipse([x - 3, y - 3, x + 3, y + 3], outline=(255, 90, 60))
        d.text((x + 4, y - 5), name, fill=(255, 220, 120))
    im.save(path)


# ---------------------------------------------------------------- the darkroom


def resize(px, h, w):
    """Another size, by weighing the nearest dots. Goes round at the sides."""
    H, W = px.shape[:2]
    if (H, W) == (h, w):
        return px
    y, x = np.clip((np.arange(h) + 0.5) * H / h - 0.5, 0, H - 1), (np.arange(w) + 0.5) * W / w - 0.5
    i, j = np.floor(y).astype(int), np.floor(x).astype(int)
    u, v = (y - i)[:, None, None], (x - j)[None, :, None]
    a, b = px[i], px[np.minimum(i + 1, H - 1)]
    row = a * (1 - u) + b * u
    return (row[:, j % W] * (1 - v) + row[:, (j + 1) % W] * v).astype(np.float32)


def ramp(n, edge):
    """0 to 1 over the first `edge` of n dots, and back again over the last."""
    return np.minimum(1, np.minimum(np.arange(n) + 1, np.arange(n)[::-1] + 1) / edge)


def whole_round(fine):
    """The sharp pictures put together: the whole round, and the front of it with more dots, laid over."""
    H, W = fine // 2, fine
    rest, front = (np.load(os.path.join(HERE, f"{n}.npz")) for n in ("rest", "front"))
    a0, a1, e0, e1 = front["at"]
    x0, x1 = round((a0 + 180) / 360 * W), round((a1 + 180) / 360 * W)
    y0, y1 = round((90 - e1) / 180 * H), round((90 - e0) / 180 * H)
    k = ramp(x1 - x0, W // 120)[None, :, None] * ramp(y1 - y0, W // 120)[:, None, None]
    out = {}
    for p in PASSES:
        out[p] = resize(rest[p], H, W).copy()
        out[p][y0:y1, x0:x1] = mix(out[p][y0:y1, x0:x1], resize(front[p], y1 - y0, x1 - x0), k)
    return out


def box(a, e, a0, a1, e0, e1, soft):
    """1 inside a part of the picture, 0 outside, and soft between."""
    return smooth(a0 - soft, a0 + soft, a) * smooth(a1 + soft, a1 - soft, a) * smooth(e0 - soft, e0 + soft, e) * smooth(e1 + soft, e1 - soft, e)


DISC = 1.12  # a light out of focus is a disc: half across, in degrees, for what is far away
RIM = 0.35  # how much brighter it is along its edge


def spread(px, r):
    """The mean over a square, r dots to each side, and round at the sides."""
    for ax in (0, 1):
        q = np.pad(px, [(r + 1, r) if k == ax else (0, 0) for k in range(px.ndim)], mode="wrap" if ax else "edge")
        q = np.cumsum(q, ax, dtype=np.float64)
        n = px.shape[ax]
        px = ((q.take(range(2 * r + 1, 2 * r + 1 + n), ax) - q.take(range(n), ax)) / (2 * r + 1)).astype(np.float32)
    return px


def where_calm(a, e):
    """1 where the name hangs: to the left of the house, and over it. There it stays dark and quiet."""
    return np.maximum(box(a, e, -41, -5.5, -12, 12, 3), 0.88 * box(a, e, -6, 5.3, 0, 16, 1.7))


def develop(p):
    """From what the camera saw to light: how strong each source is and where,
    and the air between us and the trees, which glows toward the sun."""
    H, W = p["sun"].shape[:2]
    a, e = round_about(H, W)
    calm = where_calm(a, e)[..., None]
    shade = box(a, e, -100, 2, -6, 90, 9)[..., None]  # on that side the light is the sky's, and cool
    toward = ((0.5 + 0.5 * np.cos(np.radians(a - 49.3))) ** 4)[..., None]
    s = from_sun(a, e)[..., None]
    cover = p["where"][..., 2:]
    far = p["where"][..., 1:2] * 100 / np.maximum(cover, 1e-3)
    thick = 1 - np.exp(-np.minimum(far, 400) / 150)
    air = np.array([0.018, 0.034, 0.030]) + np.array([1.0, 0.72, 0.20]) * (0.9 * np.exp(-s / 12) + 0.30 * np.exp(-s / 34)) * (1 - 0.7 * shade)
    # a small hole between the leaves is a light: a film shows it stronger than what is broad
    hole = spread(1 - np.minimum(cover, 1), max(1, round(0.5 * W / 360)))
    gold = mix((1, 1, 1), (1.0, 0.90, 0.45), toward) * (1 + toward * (0.6 + 5.0 * (1 - smooth(0.06, 0.55, hole))))
    lit = p["sun"] * (1 - 0.78 * calm) + (p["sky"] - p["open"]) * mix((1, 1, 1), (1.0, 1.9, 1.75), shade) + p["lamps"] * (0.8 - 0.35 * calm)
    lit = lit + p["open"] * mix(gold, (0.14, 0.24, 0.22), calm)
    lit = lit * (1 - thick * cover) + air * thick * cover
    # beside the house, to the right, all of it is held back: the lights stand out against it
    lit = lit * (1 - 0.55 * box(a, e, 6, 34, 0.5, 12, 4))[..., None]
    # one dot of it may make a disc this bright, and no brighter
    most = 2.0 * math.pi * DISC**2 / (360 / W) ** 2
    return (lit * np.minimum(1, most / np.maximum(lit.max(-1, keepdims=True), 1e-6))).astype(np.float32)


def glints(p, size, seed=5):
    """Here and there a leaf lies so that it throws the sun straight at us, like
    a mirror. Seen sharp it is a dot, out of focus it is a disc of light.
    One row for each: degrees round, degrees up, half across, its light.
    seed: which leaves it happens to. It is chosen by eye, at full size, for what the front shows."""
    rng = np.random.default_rng(seed)
    a, e = round_about(*size.shape)
    calm = where_calm(a, e)
    dot = (360 / a.shape[1]) ** 2 * np.cos(np.radians(e))  # its size, in square degrees
    sun = p["sun"]
    leaf = smooth(0.03, 0.2, sun.max(-1)) * smooth(0.30, 0.22, sun[..., 2] / np.maximum(sun[..., 0], 1e-3))  # only what is green: a sheet or a petal has more blue in it
    low = smooth(-3.5, -0.5, e)  # fewer in the grass
    right = smooth(-6, 11, a) * smooth(115, 60, a)
    many = mix(0.14, 1.6, right) * mix(0.10, 1, low) * (1 - 0.6 * calm)  # in a square degree of leaves in the sun
    hit = rng.random(a.shape) < many * dot * leaf
    n = int(hit.sum())
    strong = np.minimum(np.exp(rng.normal(math.log(0.16), 1.25, n)), 2.4 - 1.9 * calm[hit]) * (mix(0.4, 1, right) * mix(0.5, 1, low) * (1 - 0.7 * calm))[hit]
    lime = rng.random(n) ** 1.8 * (1 - 0.8 * smooth(0.3, 1.2, strong))  # the strongest throw the sun back as it is, gold; some of the others let it through
    light = mix((1.0, 0.50, 0.03), (0.70, 0.88, 0.09), lime[:, None]) * strong[:, None]
    jog = rng.uniform(-0.5, 0.5, (2, n)) * 360 / a.shape[1]
    return np.column_stack([a[hit] + jog[0], e[hit] + jog[1], size[hit], light])


def discs(p):
    """Half across, in degrees, for every dot: the lens is sharp at two metres and a half, where the house stands."""
    near = p["where"][..., 0]
    for by, ax in ((1, 0), (-1, 0), (1, 1), (-1, 1), (2, 0), (-2, 0), (2, 1), (-2, 1)):  # a hole between leaves is as far away as the leaves
        near = np.maximum(near, np.roll(near, by, ax))
    return DISC * np.clip(1.03 * (1 - 2.5 * near), 0.66, 1.0)


def lens(light, size, rows, kinds=6):
    """Puts a picture of the whole round out of focus. Every dot is spread over
    a disc on the globe, a little brighter along its rim, as real lenses do."""
    H, W = light.shape[:2]
    step = 360 / W
    up = np.radians(90 - (np.arange(H) + 0.5) * 180 / H)
    sin, cos = np.sin(up), np.cos(up)
    out = np.zeros((len(rows), W, 4))
    steps = np.linspace(size.min(), size.max(), kinds) if kinds > 1 else [float(size.max())]
    which = np.round((size - steps[0]) / max(steps[-1] - steps[0], 1e-6) * (len(steps) - 1)).astype(int)
    for n, r in enumerate(steps):
        here = (which == n)[..., None] * cos[:, None, None]
        if not here.any():
            continue
        top = max(0, min(rows) - int(r / step) - 3)
        end = min(H, max(rows) + int(r / step) + 4)
        src = np.concatenate([light[top:end] * here[top:end], here[top:end]], -1).astype(np.float64)
        high = np.abs(up[[min(rows), max(rows)]]).max() + math.radians(r)
        pad = W if high > 1.45 else min(W, int(r / math.cos(high) / step) + 4)
        run = np.cumsum(np.concatenate([np.zeros((end - top, 1, 4)), src[:, W - pad :], src, src[:, :pad]], 1), 1)
        # a disc with a soft edge, and the rim: what is left when a smaller one is taken away
        for part, radius in [(1 + RIM, r + k * 0.5 * step) for k in (-2, -1, 0, 1, 2)] + [(-2.5 * RIM, r * 0.80), (-2.5 * RIM, r * 0.90)]:
            R = math.cos(math.radians(radius))
            reach = int(radius / step) + 1
            for i, y in enumerate(rows):
                for q in range(max(top, y - reach), min(end, y + reach + 1)):
                    c = (R - sin[y] * sin[q]) / (cos[y] * cos[q])
                    if c >= 1:
                        continue
                    w = W / 2 if c <= -1 else math.degrees(math.acos(c)) / step
                    hi, lo = pad + 0.5 + w, pad + 0.5 - w
                    a, b = int(hi), int(lo)
                    f, g, line = hi - a, lo - b, run[q - top]
                    out[i] += (part / r**2) * ((1 - f) * line[a : a + W] + f * line[a + 1 : a + 1 + W] - (1 - g) * line[b : b + W] - g * line[b + 1 : b + 1 + W])
    return (out[..., :3] / np.maximum(out[..., 3:], 1e-9)).astype(np.float32)


def strike(out, rows, marks):
    """Adds the discs of `glints` to a picture that is out of focus already, each with a clean edge."""
    W = out.shape[1]
    step = 360 / W
    el = 90 - (np.asarray(rows) + 0.5) * step
    for az, up, r, *light in marks:
        i = np.nonzero(np.abs(el - up) < r + 2 * step)[0]
        if not len(i):
            continue
        reach = int((r + 2 * step) / math.cos(math.radians(min(abs(up) + r, 80))) / step) + 1
        j = np.arange(-reach, reach + 1) + int((az + 180) / step)
        u, v = np.radians(el[i])[:, None], math.radians(up)
        far = np.degrees(np.arccos(np.clip(np.sin(u) * math.sin(v) + np.cos(u) * math.cos(v) * np.cos(np.radians((j + 0.5) * step - 180 - az))[None], -1, 1)))
        edge = lambda q, w=0.9 * step: smooth(q + w, q - w, far)
        disc = ((1 + RIM) * edge(r) - RIM / 2 * (edge(r * 0.80) + edge(r * 0.90))) / (1 + RIM * (1 - (0.64 + 0.81) / 2))
        out[i[:, None], j[None] % W] += disc[..., None] * np.array(light, np.float32)
    return out


# ---------------------------------------------------------------- what it becomes


def pack(x):
    """Linear light to 0..255: its logarithm, with a little noise, so that a soft dusk has no steps in it."""
    v = np.clip((np.log2(np.maximum(x, 1e-9)) + 9) / 11.5, 0, 1) * 255
    return np.clip(v + np.random.default_rng(1).uniform(-0.5, 0.5, x.shape[:2] + (1,)) + 0.5, 0, 255).astype(np.uint8)


def unpack(v):
    return 2.0 ** (v / 255.0 * 11.5 - 9)


def film(c, exposure=1.07):
    """lib/house/engine/post.ts: the same film as in the browser."""
    I = np.array([0.856627153315983, 0.137318972929847, 0.11189821299995, 0.0951212405381588, 0.761241990602591, 0.0767994186031903, 0.0482516061458583, 0.101439036467562, 0.811302368396859]).reshape(3, 3)
    O = np.array([1.1271005818144368, -0.1413297634984383, -0.14132976349843826, -0.11060664309660323, 1.157823702216272, -0.11060664309660294, -0.016493938717834573, -0.016493938717834257, 1.2519364065950405]).reshape(3, 3)
    wide, back = np.array([0.6274, 0.0691, 0.0164, 0.3293, 0.9195, 0.0880, 0.0433, 0.0113, 0.8956]).reshape(3, 3), np.array([1.6605, -0.1246, -0.0182, -0.5876, 1.1329, -0.1006, -0.0728, -0.0083, 1.1187]).reshape(3, 3)
    c = np.clip((np.log2(np.maximum(np.maximum(c * exposure, 0) @ wide @ I, 1e-10)) + 12.47393) / 16.5, 0, 1)
    c = 15.5 * c**6 - 40.14 * c**5 + 31.96 * c**4 - 6.868 * c**3 + 0.4298 * c**2 + 0.1191 * c - 0.00232
    c = np.maximum(c, 0) ** 1.22
    grey = (c @ np.array([0.2126, 0.7152, 0.0722]))[..., None]
    c = np.clip(np.maximum((grey + (c - grey) * 1.34) @ O, 0) ** 2.2 @ back, 0, 1)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.maximum(c, 1e-5) ** (1 / 2.4) - 0.055)


def window(pic, high, a=0.0, e=-3.5, fov=21.0, aspect=1.8, sx=0.0, sy=0.0, top=90.0, low=-90.0):
    """What a window sees of a picture of the whole round (from `top` to `low`
    degrees up): a = which way, e = how far up it looks, sx and sy as in camera.ts."""
    wide = round(high * aspect)
    t = math.tan(math.radians(fov) / 2)
    x, y = np.meshgrid((((np.arange(wide) + 0.5) / wide * 2 - 1) - sx) * t * aspect, ((1 - (np.arange(high) + 0.5) / high * 2) - sy) * t)
    q, w = math.radians(e), math.radians(a)
    up, ahead = y * math.cos(q) + math.sin(q), math.cos(q) - y * math.sin(q)
    az = np.degrees(np.arctan2(x, ahead)) + a
    el = np.degrees(np.arctan2(up, np.hypot(x, ahead)))
    H, W = pic.shape[:2]
    u, v = ((az + 180) / 360 * W - 0.5), np.clip((top - el) / (top - low) * H - 0.5, 0, H - 1.001)
    i, j = np.floor(v).astype(int), np.floor(u).astype(int)
    f, g = (v - i)[..., None], (u - j)[..., None]
    at = lambda r, k: pic[np.minimum(r, H - 1), k % W].astype(np.float32)
    return (at(i, j) * (1 - g) + at(i, j + 1) * g) * (1 - f) + (at(i + 1, j) * (1 - g) + at(i + 1, j + 1) * g) * f


GAIN = 1.5  # how strong the browser makes it: uGardenGain in lib/house/engine/house.ts
VIEWS = dict(wide=dict(sx=0.2), phone=dict(e=-2.5, aspect=0.462, sy=0.33), left=dict(a=-44, sx=0.2), right=dict(a=44, sx=0.2))


def sheet(path, high=420):
    """What four windows see of the picture: a wide one, a phone's, and with the house turned each way."""
    pic = np.asarray(Image.open(os.path.join(TEX, "garden.webp")).convert("RGB"))
    ims = {}
    for n, view in VIEWS.items():
        c = unpack(window(pic, high, top=HIGH, low=LOW, **view)) * GAIN
        y, x = np.meshgrid(np.linspace(-1, 1, c.shape[0]), np.linspace(-1, 1, c.shape[1]), indexing="ij")
        q = np.hypot(x * (1 + (c.shape[1] / c.shape[0] - 1) * 0.35), y)
        ims[n] = film(c * (1 - 0.48 * smooth(0.55, 1.85, q))[..., None])
    w = ims["left"].shape[1]
    out = np.ones((2 * high + 6, 2 * w + 6, 3))
    for n, y, x in (("wide", 0, 0), ("phone", 0, w + 6), ("left", high + 6, 0), ("right", high + 6, w + 6)):
        out[y : y + high, x : x + ims[n].shape[1]] = ims[n]
    Image.fromarray((out * 255 + 0.5).astype(np.uint8)).save(path)


def sharp(path):
    """The picture as it was taken, before anything is done to it."""
    d = np.load(os.path.join(HERE, "front.npz"))
    Image.fromarray((film(d["sun"] + d["sky"] + d["lamps"]) * 255 + 0.5).astype(np.uint8)).save(path)


def deliver(wide=4096):
    """Out of focus, and into the files."""
    t = time.time()
    p = whole_round(wide)
    light, size = develop(p), discs(p)
    marks = glints(p, size)
    rows = np.arange(round((90 - HIGH) / 360 * wide), round((90 - LOW) / 360 * wide))
    pic = strike(lens(light, size, rows), rows, marks)
    f = os.path.join(TEX, "garden.webp")
    for path, px in ((f, pic), (f.replace(".webp", ".s.webp"), pic.reshape(len(rows) // 2, 2, wide // 2, 2, 3).mean((1, 3)))):
        Image.fromarray(pack(px)).save(path, quality=95, method=6, use_sharp_yuv=True)
        print(f"{path}: {px.shape[1]} x {px.shape[0]}, {os.path.getsize(path) / 1000:.0f} kB")
    # the camera of whole.py has a lens of its own: for that one it is nearly sharp, or it would be out of focus twice
    k = 0.36
    pic = strike(lens(light, size * k, rows, 3), rows, marks * ([1, 1, k] + [1 / k**2] * 3))
    q = whole_round(1024)  # what is above and below hardly shows, so it is done small
    all_ = resize(lens(develop(q), np.full((512, 1024), DISC), np.arange(512), 1), wide // 2, wide)
    all_[rows] = mix(all_[rows], pic, ramp(len(rows), 40)[:, None, None])
    px = np.ones((wide // 2, wide, 4), np.float32)
    px[..., :3] = np.roll(all_, -wide // 4, 1)[::-1]
    im = bpy.data.images.new("garden", wide, wide // 2, float_buffer=True)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(px.ravel())
    r = bpy.context.scene.render.image_settings
    r.file_format, r.color_mode, r.color_depth, r.exr_codec = "OPEN_EXR", "RGB", "16", "DWAA"
    im.save_render(os.path.join(BUILD, "garden.exr"))
    print(f"out of focus in {time.time() - t:.0f}s")


if __name__ == "__main__":
    if opt("--plan"):
        build()
        plan(opt("--plan"))
    elif opt("--sharp"):
        sharp(opt("--sharp"))
    elif opt("--look"):
        sheet(opt("--look"))
    else:
        if "--develop" not in A:
            build()
            fine, spp = int(opt("--fine", "3072")), int(opt("--spp", "16"))
            take("front", -80, 80, LOW, HIGH, fine, spp)
            take("rest", -180, 180, -90, 90, fine // 2, max(spp // 2, 1))
        if "--take" not in A:
            deliver()
