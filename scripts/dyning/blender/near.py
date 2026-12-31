"""
Dyning: what grows and lies right in front of him, and the close models of
the trees and bushes in flora.v1.glb.

    python scripts/dyning/blender/near.py [OUT_DIR] [--view DIR]

writes OUT_DIR/near.v1.glb (public/dyning by default). Everything in it is
cut out of one painted picture of leaves (leaves.py). A close tree has the
trunk, the arms and the lumps of its own model in flora.py, so nothing
moves when one takes the other's place; only its leaves are leaves now.

Corner data: TEXCOORD_0 is the wind (how far it swings, whose turn it is;
no turn at all means bark), TEXCOORD_1 the place in the picture (bark:
metres round and up it, over 8), COLOR_0 a tint, 0.5 leaves a colour as it is.
"""
import io
import json
import math
import os
import struct
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import leaves  # noqa: E402

TAU = math.tau
UP = np.array([0.0, 1.0, 0.0])


def flora():
    """The tools of flora.py without its run: only what a tree was asked to be is wanted here, not its meshes."""
    src = open(os.path.join(HERE, "flora.py")).read()
    assert src.rstrip().endswith("main()")
    ns = {"__name__": "flora", "__file__": os.path.join(HERE, "flora.py")}
    argv, sys.argv = sys.argv, [sys.argv[0]]
    exec(compile(src.rstrip()[:-len("main()")], "flora.py", "exec"), ns)
    sys.argv = argv
    return ns


F = flora()
unit, blend, smooth, heading, rgb, turn = (F[k] for k in ("unit", "blend", "smooth", "heading", "rgb", "turn"))


class Geo:
    def __init__(self):
        self.p, self.n, self.c, self.w, self.u, self.t, self.k = [], [], [], [], [], [], 0

    def add(self, p, n, c, w, u, t):
        m = len(p)
        self.p.append(np.asarray(p, float)); self.n.append(np.broadcast_to(np.asarray(n, float), (m, 3))); self.c.append(np.broadcast_to(np.asarray(c, float), (m, 3)))
        self.w.append(np.broadcast_to(np.asarray(w, float), (m, 2))); self.u.append(np.asarray(u, float)); self.t.append(np.asarray(t, int) + self.k)
        self.k += m
        return self

    def join(self, g, at=(0, 0, 0), yaw=0.0, size=1.0, sway=0.0):
        """Another one of these set down in it."""
        c, s = math.cos(yaw), math.sin(yaw)
        for p, n, col, w, u, t in zip(g.p, g.n, g.c, g.w, g.u, g.t):
            spin = lambda v: np.stack([c * v[:, 0] + s * v[:, 2], v[:, 1], c * v[:, 2] - s * v[:, 0]], 1)
            self.p.append(spin(p) * size + np.asarray(at, float)); self.n.append(spin(n)); self.c.append(col); self.w.append(w + np.array([sway, 0])); self.u.append(u); self.t.append(t + self.k)
        self.k += g.k
        return self

    def done(self):
        p, n, c, w, u, t = (np.concatenate(v) for v in (self.p, self.n, self.c, self.w, self.u, self.t))
        return p, unit(n), np.clip(c, 0, 1), np.clip(w, 0, 1), u, t


TILE = leaves.TILES


def grid(cols, rows):
    j, i = np.meshgrid(np.arange(rows + 1), np.arange(cols + 1), indexing="ij")
    u, v = i.ravel() / cols, j.ravel() / rows
    a = (np.arange(rows)[:, None] * (cols + 1) + np.arange(cols)[None]).ravel()
    t = np.concatenate([np.stack([a, a + 1, a + cols + 1], 1), np.stack([a + 1, a + cols + 2, a + cols + 1], 1)])
    return u, v, t


def at_tile(tile, u, v, pad=0.0):
    """u to the right, v up from the tile's lower edge."""
    x, y, w, h = TILE[tile]
    return np.stack([x + w * (pad + (1 - 2 * pad) * u), y + h * (1 - pad - (1 - 2 * pad) * v)], 1)


def card(g, tile, foot, up, face, wide, high, tint=0.5, sway=(0.0, 1.0), phase=0.5, bow=0.0, fold=0.0, cols=1, rows=1, soft=None, much=0.5, shade=1.0, flip=False, power=1.6, waist=1.0, cut=0.0):
    """A piece of the picture (without the lowest part of it, `cut`): foot is the middle of its lower edge, `waist` how wide it is there, of its width. bow: how much its top leans back; fold: how far its
    sides do. soft: which way the whole plant faces here, mixed into its own normal by `much`. shade: how dark its foot is."""
    up, face = unit(up), np.asarray(face, float)
    side = unit(np.cross(up, face)); face = np.cross(side, up)
    u, v, t = grid(cols, rows)
    x = (u - 0.5) * wide * (waist + (1 - waist) * np.sin(np.clip(v, 0, 1) * math.pi / 2) ** 0.8)
    back = bow * high * v ** 2 + fold * wide * np.abs(u - 0.5) * 2
    rise = v * high * (1 - 0.18 * bow * v)
    p = np.asarray(foot, float) + side * x[:, None] + up * rise[:, None] - face * back[:, None]
    n = np.broadcast_to(face, p.shape) + side * (fold * 1.2 * np.sign(u - 0.5))[:, None] + up * (bow * v)[:, None]
    n = unit(n)
    if soft is not None:
        n = unit(n * (1 - much) * np.where(np.sum(n * soft, -1, keepdims=True) < 0, -1, 1) + unit(soft) * much)
    c = np.broadcast_to(np.asarray(tint, float), (3,))[None] * (shade + (1 - shade) * v)[:, None]
    w = np.stack([sway[0] + (sway[1] - sway[0]) * v ** power, np.full(len(v), phase)], 1)
    g.add(p, n, c, w, at_tile(tile, 1 - u if flip else u, cut + (1 - cut) * v, 0.004), t)
    return g


def strip(g, tile, pts, sides, overs, wide, tint=0.5, sway=None, phase=0.5, droop=0.0, cols=2, soft=None, much=0.3, span=(0, 1), shade=1.0):
    """The picture along a line: a frond, a long leaf. droop: how much its halves hang from the rib, radians, one for each point or one for all."""
    pts, sides, overs = (np.asarray(q, float) for q in (pts, sides, overs))
    k = len(pts)
    s = np.linspace(0, 1, k)
    droop = np.broadcast_to(np.asarray(droop, float), (k,))
    wide = np.broadcast_to(np.asarray(wide, float), (k,))
    u, v, t = grid(cols, k - 1)
    j = np.repeat(np.arange(k), cols + 1)
    x = (u - 0.5) * 2
    ax = np.abs(x)
    d = droop[j] * (0.75 + 0.25 * ax)
    p = pts[j] + (sides[j] * (np.sign(x) * ax * np.cos(d))[:, None] - overs[j] * (ax * np.sin(d))[:, None]) * (wide[j] / 2)[:, None]
    n = overs[j] * np.cos(d)[:, None] + sides[j] * (np.sign(x) * np.sin(d))[:, None]
    if soft is not None:
        n = unit(n * (1 - much) + soft * much)
    sw = np.asarray(sway if sway is not None else s ** 1.5, float)
    c = np.broadcast_to(np.asarray(tint, float), (3,))[None] * (shade + (1 - shade) * v)[:, None]
    g.add(p, n, c, np.stack([sw[j], np.full(len(j), phase)], 1), at_tile(tile, u, span[0] + (span[1] - span[0]) * v, 0.003), t)
    return g


def tube(g, p, r, sides, tint, sway=0.0, flare=None, tile=None, phase=0.0, v0=0.0, close=False):
    """A stem through those points. Bark if it has no tile. flare(angle, height 0..1) adds to the radius."""
    p = np.asarray(p, float); k = len(p)
    r = np.broadcast_to(np.asarray(r, float), (k,))
    d = unit(np.gradient(p, axis=0))
    side = np.zeros((k, 3)); ref = np.array([1.0, 0, 0]) if abs(d[0][0]) < 0.8 else np.array([0, 0, 1.0])
    side[0] = unit(ref - d[0] * ref.dot(d[0]))
    for i in range(1, k):
        side[i] = unit(side[i - 1] - d[i] * side[i - 1].dot(d[i]))
    over = np.cross(d, side)
    a = np.arange(sides + 1) / sides * TAU
    out = side[:, None] * np.cos(a)[None, :, None] + over[:, None] * np.sin(a)[None, :, None]
    far = r[:, None] * np.ones(sides + 1)[None]
    if flare is not None:
        far = far + flare(a[None], np.arange(k)[:, None])
    pos = p[:, None] + out * far[..., None]
    # The skin leans with the radius: a foot that spreads faces up.
    lean = np.gradient(far, axis=0) / np.maximum(np.linalg.norm(np.gradient(p, axis=0), axis=1), 1e-6)[:, None]
    nor = unit(out - d[:, None] * lean[..., None])
    if flare is not None:
        tang = (np.roll(far[:, :-1], -1, 1) - np.roll(far[:, :-1], 1, 1)) / (2 * TAU / sides) / np.maximum(far[:, :-1], 1e-3)
        tang = np.concatenate([tang, tang[:, :1]], 1)
        nor = unit(nor - np.cross(d[:, None], out) * tang[..., None])
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]) + v0
    j, i = np.meshgrid(np.arange(k), np.arange(sides + 1), indexing="ij")
    # Whole turns of the picture round it, or there is a seam; as near to true size as that allows.
    turns = max(1.0, round(float(np.mean(r)) * TAU / 0.9))
    if tile is None:
        uv = np.stack([i.ravel() / sides * turns * 1.2 / 8, (run[j.ravel()] % 7.2) / 8 if run[-1] < 7.2 else run[j.ravel()] / 8 % 0.999], 1)
        if run[-1] >= 7.2:
            uv[:, 1] = run[j.ravel()] / max(run[-1], 1e-3) * 0.99 * min(1.0, run[-1] / 7.9)
    else:
        uv = at_tile(tile, i.ravel() / sides, j.ravel() / (k - 1), 0.02)
    a0 = (np.arange(k - 1)[:, None] * (sides + 1) + np.arange(sides)[None]).ravel()
    t = np.concatenate([np.stack([a0, a0 + sides + 1, a0 + 1], 1), np.stack([a0 + 1, a0 + sides + 1, a0 + sides + 2], 1)])
    c = np.asarray(tint, float); c = np.broadcast_to(c if c.ndim == 2 else c[None] if c.ndim else np.full((1, 3), float(c)), (k, 3))
    sw = np.broadcast_to(np.asarray(sway, float), (k,))
    g.add(pos.reshape(-1, 3), nor.reshape(-1, 3), np.repeat(c, sides + 1, 0), np.stack([np.repeat(sw, sides + 1), np.full(k * (sides + 1), phase)], 1), uv, t)
    if close:
        m = (k - 1) * (sides + 1)
        ring = pos.reshape(-1, 3)[m:m + sides]
        fan = np.stack([np.full(sides, sides), np.arange(sides), (np.arange(sides) + 1) % sides], 1)
        g.add(np.vstack([ring, p[-1] + d[-1] * r[-1] * 0.5]), np.vstack([nor.reshape(-1, 3)[m:m + sides], d[-1]]), c[-1], (sw[-1], phase), np.vstack([uv[m:m + sides], uv[m]]), fan[:, [0, 2, 1]])
    return g


def lump(g, at, r, high, tile, tint, sway=0.0, phase=0.4, rough=0.0, seed=0, size=1.0, fine=0, dark=1.0):
    """A round thing: a stone, a nut, the dark inside of a crown."""
    f = (1 + 5 ** 0.5) / 2
    v = np.array([[-1, f, 0], [1, f, 0], [-1, -f, 0], [1, -f, 0], [0, -1, f], [0, 1, f], [0, -1, -f], [0, 1, -f], [f, 0, -1], [f, 0, 1], [-f, 0, -1], [-f, 0, 1]], float)
    t = np.array([[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8], [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]])
    v = unit(v)
    for _ in range(fine):
        seen, w, q = {}, list(v), []
        def mid(a, b):
            k = (min(a, b), max(a, b))
            if k not in seen:
                seen[k] = len(w); w.append(unit(w[a] + w[b]))
            return seen[k]
        for a, b, c in t:
            x, y, z = mid(a, b), mid(b, c), mid(c, a)
            q += [[a, x, z], [b, y, x], [c, z, y], [x, y, z]]
        v, t = np.array(w), np.array(q)
    r_ = np.random.default_rng(seed)
    axes = unit(r_.normal(size=(5, 3))); amp = r_.uniform(-1, 1, 5)
    k = 1 + rough * (np.sin(v @ axes.T * 3.1 + amp * 3) @ np.abs(amp)) / 2.2
    p = v * k[:, None] * np.array([r, high, r])
    n = unit(v / np.array([r, high, r]))
    # Its faces keep their own direction: a stone has corners.
    if rough:
        fn = unit(np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]))
        acc = np.zeros_like(p)
        for i in range(3):
            np.add.at(acc, t[:, i], fn)
        n = unit(unit(acc) * 0.75 + n * 0.25)
    uv = np.stack([0.5 + 0.5 * v[:, 0] * 0.96, 0.5 + 0.5 * v[:, 1] * 0.96], 1) if tile != "dense" else np.stack([(np.arctan2(v[:, 0], v[:, 2]) / TAU + 0.5) * 0.96 + 0.02, 0.5 + 0.48 * v[:, 1]], 1)
    c = np.broadcast_to(np.asarray(tint, float), (3,))[None] * (dark + (1 - dark) * smooth(-0.6, 0.7, v[:, 1]))[:, None]
    g.add(p + np.asarray(at, float), n, c, (sway, phase), at_tile(tile, uv[:, 0], uv[:, 1], 0.02), t)
    return g


# ---------- what the picture is worth ----------
COLOUR, RELIEF = None, None
MEAN = {}


def means():
    for k, (x, y, w, h) in TILE.items():
        H, W = COLOUR.shape[:2]
        q = COLOUR[int(y * H):int((y + h) * H), int(x * W):int((x + w) * W)].astype(float) / 255
        c = np.where(q[..., :3] <= 0.04045, q[..., :3] / 12.92, ((q[..., :3] + 0.055) / 1.055) ** 2.4)
        a = q[..., 3] > 0.5
        MEAN[k] = c[a].mean(0)


def tint(colour, tile, much=1.0):
    """The tint that turns a tile into that colour on the whole. much: 0 leaves it its own."""
    k = np.asarray(colour, float) / MEAN[tile]
    return np.clip(0.5 * (k * much + 1 - much), 0.02, 1.0)


# ---------- trees ----------
def asked(make, name):
    """What flora.py asks of its builder: caught before anything is built."""
    got = []
    real = F[name]
    F[name] = lambda *a, **k: got.append((a, k)) or {}
    try:
        make()
    finally:
        F[name] = real
    return got


def tree(a, k, tile, cards, size, hang=(0, 0), ferns=0, far=False):
    """far: the same tree from twenty steps away, with a third of the leaves, each half as large again."""
    (seed, height, trunk_r, fork, lumps, green, bark, leaf, arms) = a[:9]
    bloom, lean = k.get("bloom"), k.get("lean", 0.06)
    L = np.array(lumps, float)
    spread, low = np.max(np.hypot(L[:, 0], L[:, 2]) + L[:, 3]), L[:, 1].min()
    deep, mid, sun = green
    r = np.random.default_rng(seed)
    p, d, s = F["grow"](fork, lean, lean * 0.4, 1, r.uniform(0, TAU), 0.1, r, 24)
    bend = lambda q: 0.34 * np.clip(q[..., 1] / height, 0, 1) ** 1.6 + 0.10 * np.clip(np.hypot(q[..., 0], q[..., 2]) / spread, 0, 1) ** 2
    g = Geo()
    # The trunk: roots that hold on to the ground, then a stem that is not quite round.
    at = np.unique(np.concatenate([[0, 0.05, 0.12, 0.22, 0.4, 0.7, 1.1, 1.7], np.arange(2.5, fork, 1.1), [fork]]).clip(0, fork)) / fork
    if far:
        at = np.array([0, 0.35, 1.3, fork * 0.6, fork]) / fork
    q = np.stack([np.interp(at, s, p[:, i]) for i in range(3)], 1)
    q = np.vstack([q[0] - UP * 0.55, q[0] - UP * 0.2, q])
    m = np.concatenate([[-0.55, -0.2], at * fork])
    rad = trunk_r * np.interp(np.clip(m / fork, 0, 1), [0, 0.06, 0.18, 0.5, 1.0], [1.55, 1.42, 1.12, 0.92, 0.85])
    R = np.random.default_rng(seed + 7)
    legs, off, off2 = int(R.integers(4, 6)), R.uniform(0, TAU), R.uniform(0, TAU)
    def flare(ang, row):
        h = m[row]
        wave = np.clip(0.5 + 0.5 * np.cos(ang * legs + off + 0.5 * np.sin(ang + off2)), 0, 1) ** 1.6
        return trunk_r * (1.55 * np.exp(-np.maximum(h + 0.1, 0) / 0.33) + 0.35 * np.exp(-np.maximum(h, 0) / 1.3)) * wave - trunk_r * 0.08 * np.cos(ang * 3 + off2 + h * 0.6)
    bk = lambda t: np.clip(0.5 * blend(bark[0], bark[1], t) / np.array([0.158, 0.105, 0.062]), 0.05, 1)
    moss = np.array([0.36, 0.5, 0.2])
    col = bk(smooth(0, 0.6, np.clip(m / fork, 0, 1)))
    col = blend(col, moss * 0.8, 0.55 * np.exp(-np.maximum(m, 0) / 0.7)) * (0.55 + 0.45 * smooth(-0.1, 0.9, m))[:, None]
    tube(g, q, rad, 7 if far else 14, col, bend(q), flare)
    # The arms, as in flora.py.
    r0 = np.random.default_rng(seed + 100)
    ends = []
    for i in arms:
        x, y, z, rm, hm = L[i]
        b = np.array([x * 0.9, y - hm * 0.2, z * 0.9])
        a_ = p[-1] - d[-1] * r0.uniform(0.02, 0.2) * fork
        w = trunk_r * (0.36 + 0.14 * rm / L[:, 3].max())
        span = np.linalg.norm(b - a_)
        ctrl = np.array([a_[0] + (b[0] - a_[0]) * 0.30, a_[1] + (b[1] - a_[1]) * 0.74, a_[2] + (b[2] - a_[2]) * 0.30]) + r0.uniform(-0.09, 0.09, 3) * span
        t = np.linspace(0, 1, 7)[:, None]
        v = (1 - t) ** 2 * a_ + 2 * t * (1 - t) * ctrl + t ** 2 * b
        # No bough is drawn with a compass.
        v[1:-1] += R.uniform(-0.05, 0.05, (5, 3)) * span * 0.35
        t = t[:, 0]
        if far:
            v, t = v[::2], t[::2]
        tube(g, v, w * (1.25 + (0.34 - 1.25) * t ** 0.7), 4 if far else 6, bk(0.75 - 0.3 * t) * (0.95 - 0.35 * t)[:, None], bend(v))
        ends.append(v)
        if far:
            continue
        # Two smaller ones off it, up into the leaves.
        for f in (0.45, 0.7):
            o = v[int(f * 6)]; e = np.array([x, y, z]) + unit(R.normal(size=3) * np.array([1, 0.5, 1])) * np.array([rm, hm, rm]) * 0.75
            c_ = np.stack([o, (o + e) / 2 + UP * 0.18 * np.linalg.norm(e - o), e])
            tube(g, c_, [w * 0.42, w * 0.3, w * 0.12], 4, bk(0.5) * 0.75, bend(c_))
    # The dark inside: leaves behind leaves.
    for x, y, z, rm, hm in L:
        lump(g, (x, y - 0.05 * hm, z), rm * 0.72, hm * 0.62, "dense", tint(blend(deep, mid, 0.35) * 0.42, "dense"), bend(np.array([x, y, z])), 0.35, dark=0.55)
    # The leaves: branches as one sees them from below or from beside, one over the other like tiles, most of them where a cushion turns away.
    area = L[:, 3] * (L[:, 3] + 1.6 * L[:, 4])
    n = np.maximum(3, np.round(cards * area / area.sum())).astype(int)
    crown = np.array([0, low, 0])
    for (x, y, z, rm, hm), count in zip(L, n):
        for i in range(count):
            f = (i + 0.5) / count
            up_ = 1 - 1.62 * f
            a_ = i * 2.39996 + x * 3 + z * 5
            h_ = math.sqrt(max(0, 1 - up_ ** 2))
            m_ = unit(np.array([math.cos(a_) * h_, up_ * 1.15, math.sin(a_) * h_]) + R.normal(0, 0.16, 3))
            at_ = np.array([x, y, z]) + m_ * np.array([rm, hm, rm]) * R.uniform(0.86, 1.04)
            # Not where another cushion covers it.
            if any(((at_[0] - c[0]) / c[3]) ** 2 + ((at_[1] - c[1]) / c[4]) ** 2 + ((at_[2] - c[2]) / c[3]) ** 2 < 0.42 for c in L):
                continue
            tang = unit(np.cross(m_, R.normal(size=3)))
            up2 = unit(tang * 0.72 + m_ * 0.62 + UP * (0.22 - 0.3 * max(0, -m_[1])))
            sz = size * R.uniform(0.8, 1.2)
            high = float(smooth(low - 0.5, height, at_[1])); face = float(m_[1])
            lit = float(smooth(0.1, 1.0, face)) * (0.55 + 0.45 * high)
            c = blend(deep, mid, float(smooth(-0.6, 0.35, face)))
            c = blend(c, sun, 0.62 * lit * R.uniform(0.7, 1.25))
            ao = (0.50 + 0.50 * float(smooth(-0.75, 0.6, face))) * (0.74 + 0.26 * min(1, math.hypot(at_[0], at_[2]) / spread * 1.3))
            c = c * ao * R.uniform(0.86, 1.16)
            tl = tile
            much = 0.85
            if bloom is not None:
                tl = "flame" if face > -0.25 + R.uniform(-0.25, 0.25) else "broad"
                c = blend(MEAN["flame"], c, 0.25) * ao if tl == "flame" else blend(deep, mid, 0.5) * ao
                much = 1.0 if tl == "broad" else 0.8
            soft = unit(m_ * 0.75 + unit(at_ - crown) * 0.4 + UP * 0.12)
            foot = at_ - up2 * sz * 0.52 - m_ * 0.10 * sz
            card(g, tl, foot, up2, m_ - up2 * up2.dot(m_), sz, sz, tint(c, tl, much), (bend(foot), min(1, bend(at_) + 0.12)), 0.08 + 0.9 * R.uniform(), bow=0.16, fold=0.0 if far else 0.13, cols=1 if far else 2, rows=1, soft=soft, much=0.72, shade=0.62, flip=bool(R.integers(0, 2)), cut=0 if tl == "flame" else 0.12)
    # Creepers down from the arms, and ferns that sit where the arms leave the stem.
    for i in range(hang[0]):
        v = ends[int(R.integers(0, len(ends)))]; o = v[int(R.integers(3, 6))]
        long = min(o[1] - 1.7, R.uniform(*hang[1]))
        if long < 1:
            continue
        rows = max(2, int(long / 1.1))
        for rot in (0.0, 1.5):
            f_ = heading(R.uniform(0, TAU) if rot == 0 else rot)
            u, w_, t = grid(1, rows)
            side = np.array([f_[2], 0, -f_[0]])
            swing = 0.12 * np.sin(w_ * 5 + i)
            pp = o + side * ((u - 0.5) * 0.62 + swing)[:, None] - UP * (w_ * long)[:, None]
            x_, y_, tw, th = TILE["liana"]
            # The picture goes round and round down the creeper: each length begins where the last ended.
            vv = (w_ * long / 1.24)
            for q0 in range(rows):
                sel = [(q0) * 2, (q0) * 2 + 1, (q0 + 1) * 2, (q0 + 1) * 2 + 1]
                lo = vv[sel[0]] % 1.0
                hi = lo + (vv[sel[2]] - vv[sel[0]])
                if hi > 1:
                    lo, hi = 1 - (hi - lo), 1.0
                uv = np.array([[x_ + tw * u[e], y_ + th * (lo if e < (q0 + 1) * 2 else hi)] for e in sel])
                g.add(pp[sel], unit(f_ + UP * 0.35), tint(blend(deep, mid, 0.6), "liana", 0.6), np.stack([0.25 + 0.75 * w_[sel], np.full(4, 0.2 + 0.1 * i)], 1), uv, [[0, 1, 2], [1, 3, 2]])
    for i in range(ferns):
        a_ = R.uniform(0, TAU); h = fork * R.uniform(0.55, 0.95)
        c_ = np.array([np.interp(h / fork, s, p[:, j]) for j in range(3)])
        fern(g, c_ + heading(a_) * trunk_r * 0.7, R, 5, R.uniform(0.45, 0.7), out=heading(a_), sway=float(bend(c_)))
    return g


def fern(g, at, r, count, long, out=None, sway=0.0, segs=4, colour=None):
    """Fronds in a ring that rise and then bend over under their own weight."""
    for i in range(count):
        a = i / count * TAU + r.uniform(-0.3, 0.3)
        to = heading(a)
        if out is not None:
            to = unit(to + out * 0.9)
        L = long * r.uniform(0.75, 1.12)
        rise, bend = math.radians(r.uniform(52, 74)), math.radians(r.uniform(78, 120))
        s = np.linspace(0, 1, segs + 1)
        ang = rise - bend * s ** 1.3
        d = to * np.cos(ang)[:, None] + UP * np.sin(ang)[:, None]
        p = np.asarray(at) + np.vstack([np.zeros(3), np.cumsum((d[1:] + d[:-1]) / 2 * L / segs, 0)])
        side = np.broadcast_to(unit(np.cross(UP, to)), p.shape)
        over = np.cross(d, side)
        over = np.where(over[:, 1:2] < 0, -over, over)
        c = (np.array([0.5, 0.5, 0.5]) if colour is None else colour) * r.uniform(0.78, 1.12)
        strip(g, "fern", p, side, over, L * 0.40, c, sway + (1 - sway) * 0.8 * s ** 1.6, 0.1 + 0.85 * r.uniform(), droop=0.25 + 0.3 * s, soft=unit(to * 0.4 + UP), much=0.45, shade=0.5)
    return g


# ---------- palms ----------
def palm(a, k):
    """The same palm as in flora.py, its fronds each a painted one along the same line through the air."""
    (seed, length, lean0, lean1, power, fronds, frond_len, reach, thick, rings, blow) = a[:11]
    arcs, wood = [], []
    keep = {n: F[n] for n in ("frond_full", "frond_saw", "frond_far", "sky", "even", "ball")}
    F["frond_full"] = lambda f, heart, rng, leaflets, reach, dead=False: arcs.append((f, dead)) or []
    F["frond_saw"] = lambda *a, **k: []
    F["frond_far"] = lambda f, *a, **k: F["Part"]([[0, 0, 0]], np.zeros((0, 3), int), [[0, 1, 0]])
    F["sky"] = lambda part, *a, **k: np.ones(len(part.p))
    F["even"] = lambda out: None
    F["ball"] = lambda at, r, sides, c0, c1, sway=0.0, phase=0.0, axis=UP, stretch=1.0, rings=2: wood.append((at, r, c1)) or F["Part"]([[0, 0, 0]], np.zeros((0, 3), int), [[0, 1, 0]])
    grown = []
    real = F["grow"]
    F["grow"] = lambda *a, **k: grown.append(real(*a, **k)) or grown[-1]
    try:
        F["real_palm"](*a, **k)
    finally:
        F.update(keep); F["grow"] = real
    p, d, s = grown[0]
    R = np.random.default_rng(seed + 50)
    g = Geo()
    girth = lambda m: thick * (1 + 0.95 * np.exp(-np.maximum(m, -0.1) / 0.28) + 0.42 * np.exp(-np.maximum(m, 0) / 1.5)) * (1 - 0.26 * np.clip(m / length, 0, 1))
    n = max(10, int(length * 1.7))
    at = np.concatenate([[0, 0.012, 0.03], np.linspace(0.06, 1, n)])
    q = np.stack([np.interp(at, s, p[:, i]) for i in range(3)], 1)
    q = np.vstack([q[0] - unit(UP + d[0]) * 0.6, q]); m = np.concatenate([[-0.6], at * length])
    lip = np.where(np.arange(len(m)) % 2 == 0, 1.0, -1.0) * R.uniform(0.3, 1, len(m)) * (m > 0.4)
    dark, pale, mid = F["PALM"]["bark"]
    c = blend(blend(mid, pale, 0.4 + 0.35 * lip), dark, 0.35 * np.clip(-lip, 0, 1))
    c = blend(c, rgb("#5e5a36"), 0.5 * np.exp(-np.maximum(m, 0) / 0.8)); c = blend(c, dark, 0.6 * smooth(0.86, 1.0, m / length))
    c = np.clip(0.5 * c / np.array([0.158, 0.105, 0.062]), 0.04, 1) * (0.6 + 0.4 * smooth(-0.1, 0.8, m))[:, None]
    foot = R.uniform(0, TAU)
    tube(g, q, girth(m) * (1 + 0.035 * lip), 10, c, 0.2 * np.clip(m / length, 0, 1) ** 1.8, lambda ang, row: thick * 0.5 * np.exp(-np.maximum(m[row], 0) / 0.22) * (0.5 + 0.5 * np.cos(ang * 7 + foot)))
    heart = p[-1] + d[-1] * 0.15
    # Old sheaths round the neck.
    for i in range(7):
        t_ = heading(i * 2.4)
        card(g, "plain", heart - d[-1] * 0.75 + t_ * thick * 0.7, d[-1] + t_ * 0.28, t_, 0.34, 0.95, np.clip(0.5 * rgb("#8a6d45") / MEAN["plain"], 0, 1) * R.uniform(0.6, 1.0), (0.2, 0.22), 0.3, bow=0.1, soft=t_, much=0.6)
    for at_, r_, col in wood:
        lump(g, at_, r_ * 1.05, r_ * 1.25, "plain", np.clip(0.5 * np.asarray(col) / MEAN["plain"], 0, 1), 0.2, 0.3, dark=0.5)
    for f, dead in arcs:
        tile = "frond" if dead else "palm"
        t = np.array([0.0, 0.10, 0.24, 0.4, 0.56, 0.71, 0.85, 1.0])
        q, dd, side, over = f.at(t)
        old = float(smooth(0.7, 1.05, f.age)); young = 1 - float(smooth(0, 0.4, f.age))
        c = np.array([0.5, 0.5, 0.5]) * (1 - 0.15 * old) * R.uniform(0.86, 1.12)
        c = blend(c, np.array([0.62, 0.60, 0.42]), 0.55 * old); c = blend(c, np.array([0.60, 0.62, 0.42]), 0.6 * young)
        if dead:
            c = np.array([0.46, 0.45, 0.44])
        droop = f.droop * (0.35 + 0.65 * smooth(0.0, 0.5, t))
        wide = 2 * reach * 0.92 * (0.8 if dead else 1)
        soft = unit(over * 0.6 + unit(q - (heart - UP * 1.2)) * 0.6)
        j = np.repeat(np.arange(len(t)), 3)
        strip(g, tile, q, side, over, wide, c, f.sway(t), max(0.06, f.phase), droop=droop, soft=soft[j], much=0.4, shade=0.6)
    return g


# ---------- bushes ----------
def bush(seed, lumps, green, tile, count, size, colour=0.8, core=True, other=None, far=False):
    r = np.random.default_rng(seed)
    L = np.array(lumps, float); deep, mid, sun = green
    top = (L[:, 1] + L[:, 4]).max()
    g = Geo()
    if core:
        for x, y, z, rm, hm in L:
            lump(g, (x, y * 0.98, z), rm * 0.66, hm * 0.72, "dense", tint(blend(deep, mid, 0.4) * 0.5, "dense"), 0.12, 0.3, dark=0.5)
    n = np.maximum(3, np.round(count * L[:, 3] ** 2 / (L[:, 3] ** 2).sum())).astype(int)
    for (x, y, z, rm, hm), k in zip(L, n):
        for i in range(k):
            f = (i + 0.5) / k
            # Down to the ground on every side, or it stands there in a black pot.
            up_ = 1 - 1.78 * f; a_ = i * 2.39996 + x * 5 + z * 3; h_ = math.sqrt(max(0, 1 - up_ ** 2))
            m_ = unit(np.array([math.cos(a_) * h_, up_ * 0.9, math.sin(a_) * h_]) + r.normal(0, 0.12, 3))
            at = np.array([x, y, z]) + m_ * np.array([rm, hm, rm]) * r.uniform(0.84, 1.02)
            if at[1] < 0.2:
                at = np.array([x, 0.2 + 0.1 * r.uniform(), z]) + np.array([m_[0], 0, m_[2]]) / max(1e-6, math.hypot(m_[0], m_[2])) * rm * r.uniform(0.7, 0.95)
                m_ = unit(np.array([m_[0], 0.25, m_[2]]))
            if any(((at[0] - c[0]) / c[3]) ** 2 + ((at[1] - c[1]) / c[4]) ** 2 + ((at[2] - c[2]) / c[3]) ** 2 < 0.4 for c in L):
                continue
            tang = unit(np.cross(m_, r.normal(size=3)))
            up2 = unit(tang * 0.5 + m_ * 0.6 + UP * 0.5)
            sz = size * r.uniform(0.8, 1.18)
            h = float(smooth(-0.1, top, at[1]))
            c = blend(blend(deep, mid, 0.35 + 0.65 * h), sun, 0.5 * h * max(0, m_[1]) * r.uniform(0.6, 1.3)) * (0.5 + 0.5 * h) * r.uniform(0.86, 1.14)
            tl = other[0] if other and h > 0.45 and r.uniform() < other[1] else tile
            foot = at - up2 * sz * 0.5 - m_ * 0.12 * sz
            card(g, tl, foot, up2, m_ - up2 * up2.dot(m_), sz, sz, tint(c, tl, colour), (0.30 * h, min(1, 0.42 * h + 0.22)), 0.1 + 0.88 * r.uniform(), bow=0.2, fold=0.0 if far else 0.14, cols=1 if far else 2, soft=unit(m_ + UP * 0.35), much=0.7, shade=0.6, flip=bool(r.integers(0, 2)))
    return g


def straps(seed, count, long, wide, rise, bend, tile="strap", colour=None, at=(0, 0, 0), stem=0.0, segs=5, droop=0.35, spin=0.0):
    """Long leaves that stand up out of one foot and bend over: a young banana, ginger, a lily."""
    r = np.random.default_rng(seed)
    g = Geo()
    for i in range(count):
        q = (i + 0.5) / count
        a = i * 2.39996 + spin + r.uniform(-0.2, 0.2); to = heading(a)
        L = long * (0.7 + 0.3 * q) * r.uniform(0.88, 1.1)
        s = np.linspace(0, 1, segs + 1)
        ang = math.radians(rise[0] + (rise[1] - rise[0]) * q + r.uniform(-5, 5)) - math.radians((bend[0] + (bend[1] - bend[0]) * q) * r.uniform(0.85, 1.15)) * s ** 1.5
        d = to * np.cos(ang)[:, None] + UP * np.sin(ang)[:, None]
        foot = np.asarray(at, float) + UP * stem * (1 - 0.3 * q) + to * 0.04
        p = foot + np.vstack([np.zeros(3), np.cumsum((d[1:] + d[:-1]) / 2 * L / segs, 0)])
        side = np.broadcast_to(unit(np.cross(UP, to)), p.shape); over = np.cross(d, side); over = np.where((over @ UP)[:, None] < 0, -over, over)
        c = (np.array([0.42, 0.46, 0.42]) if colour is None else np.asarray(colour)) * r.uniform(0.8, 1.14)
        strip(g, tile, p, side, over, L * wide * np.interp(s, [0, 0.12, 0.3, 1], [0.35, 0.8, 1, 1]), c, 0.75 * s ** 1.5, 0.1 + 0.85 * r.uniform(), droop=droop * np.ones(segs + 1), soft=unit(UP + to * 0.3), much=0.3, shade=0.5)
        if stem:
            tube(g, np.stack([np.asarray(at, float) + to * 0.03, foot, p[1]]), [0.05, 0.035, 0.016], 3, 0.5 * np.array([0.25, 0.31, 0.09]) / MEAN["plain"], [0, 0.05, 0.12], tile="plain", phase=0.2)
    return g


def bigleaf(seed, tile, count, tall, size, colour=None):
    """Leaves as wide as his chest, each on its own stalk, all of them turned to the light."""
    r = np.random.default_rng(seed)
    g = Geo()
    for i in range(count):
        q = (i + 0.5) / count
        a = i * 2.39996 + r.uniform(-0.25, 0.25); to = heading(a)
        h = tall * (1.05 - 0.62 * q) * r.uniform(0.85, 1.12); out = tall * (0.16 + 0.55 * q) * r.uniform(0.8, 1.2)
        end = to * out + UP * h
        mid = to * out * 0.35 + UP * h * 0.72
        phase = 0.1 + 0.85 * r.uniform()
        tube(g, np.stack([to * 0.03 - UP * 0.05, mid, end]), [0.016, 0.012, 0.009], 3, 0.5 * np.array([0.150, 0.230, 0.055]) / MEAN["plain"], [0, 0.25, 0.55], tile="plain", phase=phase)
        L = size * r.uniform(0.75, 1.15) * (1 - 0.2 * q)
        tilt = math.radians(r.uniform(18, 48))
        ang = np.array([0.35, 0.05, -0.35, -0.75]) - tilt * 0.6
        d = to * np.cos(ang)[:, None] + UP * np.sin(ang)[:, None]
        k = 4
        p = end - (to * math.cos(ang[0]) + UP * math.sin(ang[0])) * L * (0.30 if tile == "taro" else 0.06) + np.vstack([np.zeros(3), np.cumsum((d[1:] + d[:-1]) / 2 * L / (k - 1), 0)])
        side = np.broadcast_to(unit(np.cross(UP, to) + UP * r.uniform(-0.22, 0.22)), p.shape); over = np.cross(d, side); over = np.where((over @ UP)[:, None] < 0, -over, over)
        x, y, w, h_ = leaves.BOX[tile]
        c = (np.array([0.5, 0.5, 0.5]) if colour is None else np.asarray(colour)) * r.uniform(0.8, 1.15)
        strip(g, tile, p, side, over, L * w / h_, c, 0.55 + 0.3 * np.linspace(0, 1, k), phase, droop=0.28 * np.ones(k), soft=unit(UP + to * 0.35), much=0.25, shade=0.85)
    return g


# ---------- what one wades through ----------
def tuft(seed, tile, wide, high, count, rows=2, lean=0.16, colour=0.5, sway=0.9, shade=0.45, spread=0.10, bow=0.12, waist=0.40):
    """Pictures of grass that stand across each other. All of it comes out of one foot, or one sees where the picture was cut."""
    r = np.random.default_rng(seed)
    g = Geo()
    c = np.broadcast_to(np.asarray(colour, float), (3,))
    for i in range(count):
        a = i / count * math.pi + r.uniform(-0.15, 0.15) + (math.pi if i % 2 else 0)
        f = heading(a)
        foot = np.array([r.uniform(-spread, spread), -0.05 * high, r.uniform(-spread, spread)]) - f * 0.03
        card(g, tile, foot, UP + f * r.uniform(-lean, lean), f, wide * r.uniform(0.88, 1.1), high * r.uniform(0.85, 1.1), c * r.uniform(0.9, 1.1), (0, sway), 0.1 + 0.85 * r.uniform(), bow=bow * r.uniform(-1, 1), rows=rows, soft=unit(UP + f * 0.25), much=0.8, shade=shade, flip=bool(i % 2), waist=waist)
    return g


def flat(tile, wide, long, colour=0.5, cols=2, rows=2, lift=0.015, arch=0.02, seed=0):
    """Something that lies on the ground, seen from above."""
    r = np.random.default_rng(seed)
    g = Geo()
    u, v, t = grid(cols, rows)
    x, z = (u - 0.5) * wide, (0.5 - v) * long
    y = lift + arch * np.sin(u * math.pi) * np.sin(v * math.pi) + r.uniform(0, arch * 0.4, len(u))
    c = np.broadcast_to(np.asarray(colour, float), (3,))
    g.add(np.stack([x, y, z], 1), UP, c, (0, 0.5), at_tile(tile, u, v, 0.004), t[:, [0, 1, 2]])
    return g


def curl(seed, tiles, count, spread, size, colour=0.5):
    """Dead leaves, each lying its own way and curled at its edges."""
    r = np.random.default_rng(seed)
    g = Geo()
    for i in range(count):
        a, d = r.uniform(0, TAU), spread * math.sqrt(r.uniform())
        k = Geo()
        s_ = size * r.uniform(0.75, 1.3)
        u, v, t = grid(2, 2)
        x, z = (u - 0.5) * s_, (0.5 - v) * s_
        diag = (u - v) * r.uniform(0.5, 1.0)
        y = 0.02 + s_ * 0.34 * diag ** 2 + r.uniform(0, 0.012)
        k.add(np.stack([x, y, z], 1), unit(np.stack([-diag * 0.6, np.ones(9), -diag * 0.6], 1)), np.broadcast_to(np.asarray(colour, float), (3,)) * r.uniform(0.75, 1.2), (0, 0.5), at_tile(tiles[int(r.integers(0, len(tiles)))], u, v, 0.01), t)
        g.join(k, (math.cos(a) * d, 0, math.sin(a) * d), r.uniform(0, TAU))
    return g


GREY = lambda h: np.clip(0.5 * rgb(h) / MEAN["plain"], 0.02, 1)


def pebbles(seed, count, spread, size, hues):
    r = np.random.default_rng(seed)
    g = Geo()
    for i in range(count):
        a, d = r.uniform(0, TAU), spread * math.sqrt(r.uniform())
        s = size * r.uniform(0.45, 1.25) * (1.3 if i == 0 else 1)
        h = s * r.uniform(0.45, 0.7)
        lump(g, (math.cos(a) * d, h * 0.28, math.sin(a) * d), s, h, "plain", GREY(hues[i % len(hues)]) * r.uniform(0.8, 1.15), 0, 0.5, rough=0.24, seed=seed * 31 + i, dark=0.45)
    return g


def stone(seed, r_, high, hues, fine=1):
    r = np.random.default_rng(seed)
    g = Geo()
    lump(g, (0, high * 0.18, 0), r_, high, "plain", GREY(hues[0]), 0, 0.5, rough=0.30, seed=seed, fine=fine, dark=0.35)
    lump(g, (r_ * 0.8, high * 0.02, r_ * 0.35), r_ * 0.45, high * 0.5, "plain", GREY(hues[1]), 0, 0.5, rough=0.3, seed=seed + 1, dark=0.35)
    return g


def driftwood(seed, long, thick):
    r = np.random.default_rng(seed)
    g = Geo()
    t = np.linspace(-0.5, 0.5, 8)
    p = np.stack([t * long, thick * (0.55 + 1.6 * t ** 2 + 0.3 * np.sin(t * 7 + seed)), 0.13 * long * np.sin(t * 4 + seed)], 1)
    c = GREY("#b9ab97")
    rad = thick * np.interp(t, [-0.5, -0.42, 0, 0.5], [0.7, 1.05, 0.85, 0.32])
    tube(g, p, rad, 7, np.stack([c * k for k in np.linspace(0.8, 1.05, 8)]), tile="blade", phase=0.5, close=True)
    for f, a, l in ((2, 0.9, 0.34), (4, -1.1, 0.26), (5, 0.7, 0.2)):
        o = p[f]; d = unit(np.array([0.5, 0.55, a]))
        q = np.stack([o, o + d * long * l * 0.5 + UP * 0.02, o + d * long * l + np.array([0.04, 0.05, 0])])
        tube(g, q, [thick * 0.5, thick * 0.34, thick * 0.12], 5, c * 0.95, tile="blade", phase=0.5)
    return g


def coconut(seed):
    g = Geo()
    lump(g, (0, 0.075, 0), 0.115, 0.13, "plain", GREY("#8a6640"), 0, 0.5, rough=0.05, seed=seed, fine=1, dark=0.4)
    lump(g, (0.31, 0.05, 0.12), 0.10, 0.115, "plain", GREY("#6f7a35"), 0, 0.5, rough=0.05, seed=seed + 1, fine=1, dark=0.4)
    return g


def shells(seed):
    r = np.random.default_rng(seed)
    g = Geo()
    for i in range(3):
        u, v, t = grid(3, 3)
        s = r.uniform(0.07, 0.12)
        x, z = (u - 0.5) * s, (0.5 - v) * s
        dome = np.sqrt(np.clip(1 - ((u - 0.5) * 1.9) ** 2 - ((v - 0.55) * 1.8) ** 2, 0, 1))
        k = Geo()
        k.add(np.stack([x, 0.008 + s * 0.32 * dome, z], 1), unit(np.stack([(u - 0.5) * 1.6, 0.5 + dome, (0.55 - v) * 1.6], 1)), np.array([(0.5, 0.5, 0.5), (0.55, 0.42, 0.40), (0.42, 0.42, 0.46)][i]), (0, 0.5), at_tile("shell", u, v, 0.01), t)
        a, d = i * 2.1 + r.uniform(), (0, 0.34, 0.22)[i]
        g.join(k, (math.cos(a) * d, 0, math.sin(a) * d), r.uniform(0, TAU))
    return g


def fallen(seed):
    """A frond that has come down: it lies on its ribs, one end up."""
    r = np.random.default_rng(seed)
    g = Geo()
    s = np.linspace(0, 1, 8)
    p = np.stack([0.28 * np.sin(s * 2.4), 0.05 + 0.16 * np.sin(s * math.pi) ** 2 + 0.10 * (1 - s) ** 3, 1.7 - 3.4 * s], 1)
    d = unit(np.gradient(p, axis=0))
    side = unit(np.cross(d, UP)); over = np.cross(side, d)
    strip(g, "frond", p, side, over, 1.25, np.array([0.5, 0.5, 0.5]), 0.03 * np.ones(8), 0.5, droop=0.10 + 0.20 * np.sin(s * math.pi), soft=UP, much=0.4)
    return g


def heliconia(seed):
    r = np.random.default_rng(seed)
    g = straps(seed, 8, 1.35, 0.26, (84, 52), (30, 85), colour=(0.32, 0.42, 0.36), stem=0.25, segs=4, droop=0.3)
    for i in range(3):
        a = i * 2.2 + 0.4; f = heading(a); at = f * r.uniform(0.1, 0.22)
        for q in (0, 1):
            card(g, "claw", at, UP + f * 0.16, heading(a + q * math.pi / 2), 0.36, 0.9 * r.uniform(0.95, 1.35), 0.5, (0.05, 0.5), 0.3 + 0.2 * i, bow=0.08, rows=2, soft=UP + f * 0.3, much=0.4, shade=0.8)
    return g


def pandanus_near():
    """The arms and stilts of flora.py's own, with painted straps."""
    g = Geo()
    r = np.random.default_rng(91)
    heads = [(0.10, 4.25, 0.10, 1.0, 0), (1.35, 3.45, 0.50, 0.92, 1.9), (-1.05, 3.65, 0.90, 0.95, 2.2), (-0.85, 3.05, -1.20, 0.88, 1.6), (0.95, 2.85, -1.15, 0.85, 1.45), (0.35, 2.55, 1.55, 0.8, 1.7)]
    sway = lambda y: 0.3 * np.clip(np.asarray(y) / 4.6, 0, 1) ** 1.5
    stem = lambda y: np.stack([0.1 * smooth(0.6, 4.2, y) + 0.05 * np.sin(np.asarray(y, float) * 1.7), np.asarray(y, float), 0.1 * smooth(1.5, 4.2, y)], -1)
    bk = lambda h: np.clip(0.5 * rgb(h) / np.array([0.158, 0.105, 0.062]), 0.05, 1)
    y = np.array([0.3, 0.75, 1.15, 1.9, 3.0, 4.25])
    tube(g, stem(y), [0.04, 0.10, 0.135, 0.125, 0.095, 0.085], 8, np.stack([bk("#a8957a") * k for k in (0.5, 0.7, 0.9, 1, 0.9, 0.7)]), sway(y))
    for i in range(8):
        a, h, far = i / 8 * TAU + r.uniform(-0.2, 0.2), r.uniform(0.75, 1.3), r.uniform(0.55, 0.85)
        t = np.array([0, 0.4, 0.75, 1.0])
        w = blend(heading(a) * 0.05 + UP * h, heading(a) * far - UP * 0.25, t) + heading(a) * (np.sin(t * math.pi) * 0.12)[:, None]
        tube(g, w, [0.05, 0.045, 0.05, 0.06], 5, bk("#b7a184") * 0.85, 0)
    for i, (x, up, z, big, at) in enumerate(heads):
        end = np.array([x, up, z])
        if i:
            root = stem(at); bend = np.array([root[0] + (x - root[0]) * 0.82, root[1] + (up - root[1]) * 0.34, root[2] + (z - root[2]) * 0.82])
            t = np.linspace(0, 1, 5)
            w = blend(blend(root, bend, t), blend(bend, end, t), t)
            tube(g, w, np.interp(t, [0, 0.75, 1], [0.085, 0.066, 0.08]), 6, bk("#9c8a70"), sway(w[:, 1]))
        m = straps(92 + i, 15, 1.5 * big, 0.10, (84, 16), (75, 135), tile="blade", colour=np.clip(np.array([0.10, 0.17, 0.045]) * 0.9, 0, 1), segs=4, droop=0.55, spin=i)
        g.join(m, end - UP * 0.05, 0, 1.0, float(sway(up)))
        if i in (1, 3, 5):
            sd = unit(end * np.array([1, 0, 1]))
            lump(g, end + sd * 0.19 - UP * 0.40, 0.14, 0.17, "plain", GREY("#c07a34"), float(sway(up)), 0.3, rough=0.12, seed=i, fine=1, dark=0.6)
    return g


def make():
    """Everything in the file, by name."""
    out = {}
    F["real_palm"] = F["palm"]
    names = ["tree_a", "tree_b", "tree_c"]
    for name, (a, k), (tile, cards, size, hang, ferns) in zip(names + ["flamboyant"], asked(F["trees"], "broadleaf") + asked(F["flamboyant"], "broadleaf"),
                                                              (("broad", 300, 1.75, (3, (2.5, 5.0)), 2), ("slim", 260, 1.7, (4, (3.0, 7.0)), 3), ("broad", 230, 1.55, (1, (1.5, 3.0)), 1), ("flame", 260, 1.6, (1, (1.5, 3.0)), 1))):
        out[name] = tree(a, k, tile, cards, size, hang, ferns)
        out[name + "_far"] = tree(a, k, tile, round(cards * 0.42), size * 1.42, far=True)
    for name, (a, k) in zip(("palm_a", "palm_b", "palm_c"), asked(F["palms"], "palm")):
        out[name] = palm(a, k)
    lumps_a = [(0, 0.6, 0, 0.95, 0.9), (0.8, 0.42, 0.25, 0.72, 0.64), (-0.75, 0.42, 0.35, 0.74, 0.66), (-0.1, 0.4, -0.8, 0.78, 0.66)]
    lumps_b = [(0, 0.95, 0, 0.85, 1.0), (0.6, 0.62, 0.35, 0.72, 0.8), (-0.62, 0.66, 0.2, 0.7, 0.82), (0.05, 0.55, -0.62, 0.7, 0.75)]
    green_a = (rgb("#17452a"), rgb("#4b8c36"), rgb("#c0d45a")); green_b = (rgb("#133c25"), rgb("#3a7a31"), rgb("#9cbd4a"))
    out["bush"] = bush(71, lumps_a, green_a, "broad", 104, 0.74)
    out["bush_far"] = bush(71, lumps_a, green_a, "broad", 40, 1.12, far=True)
    out["hibiscus"] = bush(83, lumps_b, green_b, "slim", 110, 0.68, 0.6, other=("bloom", 0.75))
    out["hibiscus_far"] = bush(83, lumps_b, green_b, "slim", 42, 1.05, 0.6, other=("bloom", 0.75), far=True)
    out["croton"] = bush(85, [(0, 0.55, 0, 0.6, 0.62), (0.4, 0.4, 0.2, 0.42, 0.45), (-0.36, 0.42, -0.2, 0.44, 0.45)], green_b, "croton", 46, 0.60, 0.0)
    out["pandanus"] = pandanus_near()
    r = np.random.default_rng(5)
    out["fern"] = fern(Geo(), (0, 0, 0), r, 9, 1.0, segs=5)
    out["fern_far"] = fern(Geo(), (0, 0, 0), np.random.default_rng(5), 6, 1.0, segs=2)
    out["grass"] = tuft(1, "grass", 0.92, 0.62, 3, spread=0.06)
    out["grass_far"] = tuft(1, "grass", 1.25, 0.60, 2, rows=1)
    out["meadow"] = tuft(2, "meadow", 0.80, 1.02, 3, rows=3, lean=0.2, colour=(0.40, 0.37, 0.31))
    out["meadow_far"] = tuft(2, "meadow", 1.05, 0.98, 2, rows=1, colour=(0.40, 0.37, 0.31))
    out["dune"] = tuft(3, "dune", 0.82, 1.0, 3, rows=3, lean=0.24, bow=0.3)
    out["dune_far"] = tuft(3, "dune", 1.0, 0.95, 2, rows=1)
    out["sun"] = tuft(4, "sun", 0.52, 0.50, 2, rows=1, shade=0.6, sway=0.6)
    out["bells"] = tuft(5, "bells", 0.50, 0.46, 2, rows=1, shade=0.6, sway=0.6)
    out["cover"] = Geo().join(flat("cover", 0.62, 0.62, 0.5, lift=0.05, arch=0.05, seed=1)).join(flat("cover", 0.55, 0.55, 0.42, lift=0.02, arch=0.03, seed=2), (0.3, 0, 0.2), 1.3)
    out["seedling"] = tuft(6, "slim", 0.55, 0.52, 3, rows=1, shade=0.45, spread=0.02, bow=0.2, colour=(0.52, 0.55, 0.45))
    out["monstera"] = bigleaf(7, "monstera", 7, 0.95, 0.72)
    out["taro"] = bigleaf(8, "taro", 6, 1.15, 0.86)
    out["banana"] = straps(9, 8, 2.1, 0.30, (86, 40), (45, 95), stem=0.55, segs=6)
    out["heliconia"] = heliconia(10)
    out["litter"] = flat("litter", 0.95, 0.95, lift=0.012, arch=0.03, seed=3)
    out["curl"] = curl(11, ["dead0", "dead1", "dead2", "dead3"], 5, 0.42, 0.17)
    out["sticks"] = flat("sticks", 0.95, 0.95, lift=0.014, arch=0.03, seed=4)
    out["bits"] = flat("bits", 1.1, 1.1, lift=0.008, arch=0.008, seed=5)
    out["wrack"] = flat("wrack", 2.0, 0.95, lift=0.012, arch=0.05, cols=4, rows=2, seed=6)
    out["crab"] = flat("crab", 0.42, 0.42, lift=0.006, arch=0.006, seed=7)
    out["vine"] = Geo().join(flat("vine", 1.15, 1.15, lift=0.03, arch=0.05, seed=8)).join(flat("vine", 1.0, 1.0, 0.44, lift=0.015, arch=0.03, seed=9), (0.75, 0, 0.35), 2.0)
    out["pebbles"] = pebbles(12, 5, 0.34, 0.052, ["#7d766b", "#a89a86", "#5f5a53", "#b9ab97", "#8f8172"])
    out["stone"] = stone(13, 0.30, 0.24, ["#6f685e", "#7d7468"])
    out["shells"] = shells(14)
    out["coconut"] = coconut(15)
    out["driftwood"] = driftwood(16, 2.3, 0.10)
    out["fallen"] = fallen(17)
    return out


def write(path, parts):
    blob, views, acc, meshes, nodes = bytearray(), [], [], [], []

    def view(b, target=None, stride=None):
        while len(blob) % 4:
            blob.append(0)
        v = {"buffer": 0, "byteOffset": len(blob), "byteLength": len(b)}
        if target:
            v["target"] = target
        if stride:
            v["byteStride"] = stride
        blob.extend(b); views.append(v)
        return len(views) - 1

    def accessor(a, kind, comp, norm=False, target=34962, stride=None, box=False):
        o = {"bufferView": view(a.tobytes(), target, stride), "componentType": comp, "count": len(a), "type": kind}
        if norm:
            o["normalized"] = True
        if box:
            o["min"], o["max"] = [float(v) for v in a[:, :3].min(0)], [float(v) for v in a[:, :3].max(0)]
        acc.append(o)
        return len(acc) - 1

    for name, (p, n, c, w, u, t) in parts.items():
        four = lambda a, fill, ty: np.concatenate([a, np.full((len(a), 1), fill, a.dtype)], 1).astype(ty)
        at = {
            "POSITION": accessor(p.astype(np.float32), "VEC3", 5126, box=True),
            "NORMAL": accessor(four(np.round(n * 127), 0, np.int8), "VEC3", 5120, True, stride=4),
            "COLOR_0": accessor(four(np.round(c * 255), 255, np.uint8), "VEC4", 5121, True, stride=4),
            "TEXCOORD_0": accessor(np.round(w * 65535).astype(np.uint16), "VEC2", 5123, True, stride=4),
            "TEXCOORD_1": accessor(np.round(np.clip(u, 0, 1) * 65535).astype(np.uint16), "VEC2", 5123, True, stride=4),
        }
        ix = accessor(t.astype(np.uint16).ravel(), "SCALAR", 5123, target=34963)
        meshes.append({"name": name, "primitives": [{"attributes": at, "indices": ix, "material": 0}]})
        nodes.append({"name": name, "mesh": len(meshes) - 1})
    images = []
    for im, q in ((Image.fromarray(COLOUR), 84), (Image.fromarray(RELIEF).resize((leaves.W // 2, leaves.H // 2), Image.BOX), 88)):
        b = io.BytesIO()
        im.save(b, "WEBP", quality=q, method=6, exact=True, alpha_quality=90)
        images.append({"bufferView": view(b.getvalue()), "mimeType": "image/webp"})
        print("picture", im.size, len(b.getvalue()) // 1024, "KB")
    tex = [{"sampler": 0, "extensions": {"EXT_texture_webp": {"source": i}}} for i in (0, 1)]
    doc = {
        "asset": {"version": "2.0", "generator": "surferdude near.py"}, "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": meshes, "accessors": acc, "bufferViews": views,
        "buffers": [{"byteLength": 0}], "images": images, "textures": tex, "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}],
        "materials": [{"name": "leaves", "doubleSided": True, "alphaMode": "MASK", "alphaCutoff": 0.5, "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0, "roughnessFactor": 1}, "normalTexture": {"index": 1, "texCoord": 0}}],
        "extensionsUsed": ["EXT_texture_webp", "KHR_mesh_quantization"], "extensionsRequired": ["EXT_texture_webp", "KHR_mesh_quantization"],
    }
    while len(blob) % 4:
        blob.append(0)
    doc["buffers"][0]["byteLength"] = len(blob)
    head = json.dumps(doc, separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    with open(path + ".half", "wb") as o:
        o.write(struct.pack("<4sII", b"glTF", 2, 28 + len(head) + len(blob)))
        o.write(struct.pack("<I4s", len(head), b"JSON") + head + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))
    os.replace(path + ".half", path)


def main():
    global COLOUR, RELIEF
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out = args[0] if args else os.path.join(HERE, "..", "..", "..", "public", "dyning")
    # A picture that has been painted already, for work on the models only.
    had = os.environ.get("LEAVES")
    if had and os.path.exists(had + "/leaves.png"):
        COLOUR, RELIEF = np.asarray(Image.open(had + "/leaves.png")), np.asarray(Image.open(had + "/leaves_n.png"))
    else:
        COLOUR, RELIEF = leaves.compose(had)
    means()
    parts = {k: g.done() for k, g in make().items()}
    for k, q in parts.items():
        print(f"{k}: {len(q[5])} tris, {len(q[0])} corners, high {q[0][:, 1].max():.2f}")
    path = os.path.join(out, "near.v1.glb")
    write(path, parts)
    print(f"{path}: {os.path.getsize(path) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
