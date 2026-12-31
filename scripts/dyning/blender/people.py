"""
The people of the island -> public/dyning/people.v1.glb

Twelve of them, from nine to eighty, made with the same hands as he is
(human.py, man.py) and on the same bones, so that whatever moves him moves
them. Dressed for a harbour town where it is always hot.

    python people.py [OUT]              everybody
    python people.py --one p05 X.glb    one of them, to look at

Each is one mesh and one draw call. Skin, hair and clothes are first made as
his are, each on pictures of its own, and then packed on one half of a
picture that two people share: a face gets twice the room of a knee. A second,
lighter mesh does from fifteen metres and out.

What somebody's clothes cover is not in the file, neither as triangles nor as
paint (`decent`), and a file in which some of it is left is not written
(`main`). Everybody has something on above and below, and the tops hang plain
from the shoulders.

The environment as for man.py: DYNING_HUMAN, DYNING_ARA. DYNING_PEOPLE may
name a folder where each one is kept when he is done: then only those that
changed are made again.
"""
import math
import os
import pickle
import sys
import time

import numpy as np

from human import *  # noqa: F401,F403
from man import (
    HatBlock,
    Prop,
    circle,
    flat_round,
    flipflops,
    folds,
    glasses,
    grid,
    halmhatt,
    hemmed,
    hung,
    keps,
    leaf,
    painted,
    press_under,
    scattered,
    sneakers,
    solhatt,
    turned,
    washed,
    wayfarer,
)

SKINS = os.path.join(ARA, "textures")
SIZE = 1024  # the picture two of them share


# ------------------------------------------------------------------- cloth --


def cloth(rgb, print_=None, seed=1, much=0.10, rough=0.88, hem=0.014, fold=0.0009):
    """Something of one colour, or with a print on it: print_(t, c) gives the new colour."""

    def paint(t):
        c = washed(t, srgb(rgb), seed, much)
        h, st = hemmed(t, hem, 0.0006)
        if print_:
            c = print_(t, c)
        return mix(c, c * 0.72, st * 0.5), h + folds(t, seed + 4, fold), rough

    return paint


def halfway(t):
    """The middle between his front and his back at the height of each place: what lies before it is the front of a shirt."""
    X, step = t.X, 0.03 * t.k
    y = (X[:, 1] - X[:, 1].min()) / step
    b = np.round(y).astype(int)
    lo, hi = np.full(b.max() + 1, 9.0), np.full(b.max() + 1, -9.0)
    ok = np.abs(X[:, 0]) < 0.06 * t.k
    np.minimum.at(lo, b[ok], X[ok, 2])
    np.maximum.at(hi, b[ok], X[ok, 2])
    both = np.flatnonzero(hi - lo > 0.09 * t.k)
    if len(both) < 3:
        return np.full(len(X), t.p.points["spine"][2])
    m = np.interp(np.arange(len(lo)), both, (hi + lo)[both] * 0.5)
    m = np.convolve(np.pad(m, 2, mode="edge"), np.ones(5) / 5, "valid")
    return np.interp(y, np.arange(len(m)), m)


def across(t, trousers=False):
    """How far across its own piece of cloth each place lies, m: a shirt is cut flat, in front and behind, with a strip at each side, and its sleeves by themselves.
    Trousers go along each leg. (One has to say which it is: low down a loose shirt moves with the thighs too, and its stripes broke into blocks there.)"""
    X, P = t.X, t.p.points
    back = X[:, 2] - halfway(t)
    q = np.where(np.abs(np.sin(np.arctan2(X[:, 0], back))) > 0.86, back, X[:, 0])
    M = X * np.stack([np.where(X[:, 0] >= 0, 1.0, -1.0), 0 * back + 1, 0 * back + 1], 1)
    A = M - P["upperarm_L"]
    e = unit(np.cross(ARM, [0.0, 0, 1])[None])[0]
    q = np.where(t.W(*ARMS) > 0.5, np.arctan2(A @ e, A @ np.cross(ARM, e)) * 0.058 * t.k, q)
    if not trousers:
        return q
    A = M - P["thigh_L"] - np.outer((M - P["thigh_L"]) @ THIGH, THIGH)
    return np.where(t.W(*LEGS) > 0.5, np.arctan2(A[:, 0], A[:, 2]) * 0.095 * t.k, q)


def stripes(rgb, wide, every, up=False):
    """Lines round him, or up and down. (A shirt has one spot of the picture for each cm: below some 4 cm from line to line they break into blocks.)"""

    def f(t, c):
        q = (across(t) if up else t.X[:, 1]) / (every * t.k)
        d = np.abs(q - np.round(q)) * every
        return mix(c, washed(t, srgb(rgb), 5, 0.08), S(d, wide * 0.5 + 0.0008, wide * 0.5 - 0.0008))

    return f


def checks(rgb, wide):
    """The small check of a baker's trousers."""

    def f(t, c):
        a = np.sin(across(t, True) / (wide * t.k) * math.pi) > 0
        b = np.sin(t.X[:, 1] / (wide * t.k) * math.pi) > 0
        return mix(c, srgb(rgb), 0.5 * a + 0.4 * b)

    return f


def flowers(colours, n, size, seed=5, leaves=False):
    """Hibiscus or big leaves, strewn evenly."""

    def f(t, c):
        P, rng = scattered(t, n, seed, 0.2)
        for i, q in enumerate(P):
            ok, x, y = flat_round(t, q, rng.uniform(0, 6.28), *(() if leaves else (1.5 * size, -0.5)))
            rgb = srgb(colours[i % len(colours)])
            if leaves:
                long = size * rng.uniform(1.5, 2.2) * t.k
                m, rib = leaf(x, y + long * 0.5, long, long * 0.38)
            else:
                r, a = np.hypot(x, y) / (size * rng.uniform(0.8, 1.2) * t.k), np.arctan2(y, x)
                m = S(r, 0.62 + 0.38 * np.abs(np.cos(2.5 * a)) ** 0.7, 0.55 + 0.38 * np.abs(np.cos(2.5 * a)) ** 0.7)
                rib = S(r, 0.24, 0.12)
            c[ok] = mix(mix(c[ok], rgb, m * 0.95), rgb * 0.55, rib * m * 0.8)
        return c

    return f


def picture_on_chest(rgb, what):
    """One thing on the front of a shirt."""

    def f(t, c):
        x, y = t.B[:, 0] / t.k, (t.B[:, 1] - t.p.points["chest"][1]) / t.k - 0.10
        front = t.N[:, 2] > 0.1
        if what == "fish":
            body = (x / 0.062) ** 2 + ((y - 0.004 * np.sin(x * 40)) / 0.027) ** 2 < 1
            tail = (x < -0.050) & (x > -0.092) & (np.abs(y) < (-x - 0.046) * 0.72)
            eye = np.hypot(x - 0.040, y - 0.008) < 0.0052
            m = (body | tail) & ~eye & ~((np.abs(x - 0.022) < 0.0016) & (np.abs(y) < 0.016))
        else:
            r = np.hypot(x, y)
            m = (r < 0.055) & ~((np.abs(np.mod(y, 0.018) - 0.009) < 0.002) & (y < 0.0))
        return mix(c, srgb(rgb), (m & front) * 0.92)

    return f


def fallen(sk, under, ys, turn, cols, off=0.006, flare=0.0, waves=(0, 0.0), straight=1.0, seed=1):
    """
    Cloth that hangs round him in rows, from the first of `ys` down: each row
    as wide as what stands there, tight as a string round both legs, and never
    much narrower than the one above, since cloth falls straight. turn: from
    how far round to how far round (0 ahead). Gives the rows, (rows, cols, 3).
    """
    from scipy.spatial import ConvexHull

    p, k = sk.p, sk.p.height / 1.795
    arms = share(p.W, ("upperarm", "armtwist", "elbow", "forearm", "twist", "hand", "fingers", "fingertips", "thumb", "pinky", "shoulder"))
    body = sk.F0[~(arms[sk.F0] > 0.4).any(1)]
    rays = Rays((p.V, body), *[(c.low["V"], c.low["F"][~(share(c.low["W"], ("upperarm", "armtwist", "elbow", "forearm", "twist", "hand", "shoulder"))[c.low["F"]] > 0.4).any(1)]) for c in under])
    t = np.radians(np.arange(0, 360, 5))
    d = np.stack([np.sin(t), 0 * t, np.cos(t)], 1)
    a = np.linspace(turn[0], turn[1], cols)
    zc = p.points["hips"][2]
    R, last = [], None
    for i, y in enumerate(ys):
        o = np.array([0, y, zc]) + d * 0.6
        far = 0.6 - rays.far(o, -d)
        r = np.where(far > 0, far, 0.02)
        Q = np.stack([r * np.sin(t), r * np.cos(t)], 1)
        h = Q[ConvexHull(Q).vertices]
        # The string round them, seen from the middle.
        n = np.roll(h, -1, 0) - h
        n = np.stack([n[:, 1], -n[:, 0]], 1)
        c = (n * h).sum(1)
        n, c = np.where((c < 0)[:, None], -n, n), np.abs(c)
        q = np.stack([np.sin(a), np.cos(a)], 1) @ n.T
        r = np.where(q > 1e-9, c / np.maximum(q, 1e-9), 1e9).min(1) + off * k
        if last is not None:
            r = np.maximum(r, last * straight)
        last = r
        s = i / max(1, len(ys) - 1)
        many, tall = waves
        r = r + flare * k * s + tall * k * s**0.8 * (np.sin(a * many + 1.3 * np.sin(a * 2 + seed)) + 0.35 * np.sin(a * many * 1.7 + seed))
        R.append(np.stack([r * np.sin(a), np.full(cols, y), zc + r * np.cos(a)], 1))
    return np.stack(R)


def hanging(sk, R, below=0.0):
    """What cloth that hangs in rows is carried by: his hips, and further down each leg."""
    p, k = sk.p, sk.p.height / 1.795
    V = R.reshape(-1, 3)
    from scipy.spatial import cKDTree

    used = np.unique(sk.F0)
    arms = share(p.W, ("upperarm", "armtwist", "elbow", "forearm", "twist", "hand", "fingers", "fingertips", "thumb", "pinky"))
    used = used[arms[used] < 0.1]
    _, i = cKDTree(p.V[used]).query(V, k=6)
    W = p.W[used[i]].mean(1)
    y0 = p.points["thigh_L"][1]
    t = S(y0 + 0.05 * k - V[:, 1], 0, 0.10 * k)[:, None]
    L = np.zeros_like(W)
    left = S(V[:, 0], -0.11 * k, 0.11 * k)
    hips = 1 - 0.80 * S(y0 - V[:, 1], 0, 0.22 * k)
    shin = 0.35 * S(p.points["shin_L"][1] - V[:, 1], -0.05 * k, 0.20 * k)
    L[:, BI["hips"]] = hips
    for s, w in (("L", left), ("R", 1 - left)):
        L[:, BI[f"thigh_{s}"]] = (1 - hips) * w * (1 - shin)
        L[:, BI[f"shin_{s}"]] = (1 - hips) * w * shin
    return W * (1 - t) + L * t


def sheet(name, sk, R, col, H, rough=0.9, thick=0.0015):
    """Rows of points as a piece of cloth with two sides. col, H: its picture, row 0 where the first row is."""
    k = sk.p.height / 1.795
    V, N, F = grid(R)
    c = np.array([0, 0, sk.p.points["hips"][2]])
    if (N * ((V - c) * [1, 0, 1])).sum() < 0:
        N = -N
    m, n, _ = R.shape
    UV = np.stack([np.tile(np.linspace(0, 1, n), m), np.repeat(np.linspace(0, 1, m), n)], 1)
    wide = np.linalg.norm(np.diff(R, axis=1), axis=2).sum(1).mean()
    high = np.linalg.norm(np.diff(R, axis=0), axis=2).sum(0).mean()
    q = Prop(name, painted(col, H, rough, 0.0, wide, high))
    W = hanging(sk, R)
    q.add(V, N, F, UV, W, 0.95)
    q.span = (wide, high)
    return q


def flat_cloth(rgb, n=256, seed=1, much=0.10):
    """A square of washed cloth: its colour and its bumps, to paint on. u, v run over it."""
    v, u = np.mgrid[0:n, 0:n]
    u, v = (u + 0.5) / n, (v + 0.5) / n
    P = np.stack([u.ravel(), v.ravel(), 0 * u.ravel()], 1)
    a, b = fbm(P * 5, seed, 4).reshape(n, n), fbm(P * 70, seed + 3, 2).reshape(n, n)
    col = srgb(rgb) * (1 + much * 1.6 * (a - 0.5) + much * (b - 0.5))[..., None]
    crease = value_noise(P * [16, 3, 1], seed + 7).reshape(n, n)
    return u, v, col, 0.0016 * (1 - np.abs(2 * crease - 1)) ** 3 + 0.0008 * (a - 0.5)


def apron(sk, under, rgb, bib=True, low=0.36, seed=1, marks=None):
    """In front of him from the chest or the waist to over the knees, tied behind."""
    p, k = sk.p, sk.p.height / 1.795
    waist = p.points["hips"][1] + 0.075 * k
    y1 = p.points["thigh_L"][1] - low * k
    parts = []
    u, v, col, H = flat_cloth(rgb, seed=seed)
    for e in (u, 1 - u, 1 - v, v if not bib else v + 1):
        s = S(e, 0.030, 0.026)
        col = mix(col, col * 0.80, 0.8 * np.exp(-(((e - 0.028) / 0.004) ** 2)))
        H = H + 0.0008 * s
    # A pocket for what one needs in the middle of it.
    pu, pv = np.abs(u - 0.5) - 0.20, np.abs(v - 0.36) - 0.13
    e = np.maximum(pu * 1.3, pv)
    H = H + 0.0010 * S(e, 0.002, -0.002)
    col = mix(col, col * 0.72, np.exp(-((e / 0.004) ** 2)) * 0.9)
    if marks:
        col = marks(u, v, col)
    R = fallen(sk, under, np.linspace(waist, y1, 9), (-1.45, 1.45), 15, off=0.009, straight=0.985, waves=(5, 0.004), seed=seed)
    q = sheet("apron", sk, R, col, H)
    if bib:
        top_y = p.points["chest"][1] + 0.115 * k
        ys = np.linspace(top_y, waist, 6)
        B = np.stack([fallen(sk, under, [y], (-a, a), 9, off=0.009)[0] for y, a in zip(ys, np.linspace(0.72, 1.30, 6))])
        V, N, F = grid(B)
        N = N * np.sign((N[:, 2]).sum())
        UV = np.stack([np.tile(np.linspace(0.18, 0.82, 9), 6), np.repeat(np.linspace(0.60, 0.95, 6), 9)], 1)
        from scipy.spatial import cKDTree

        used = np.unique(sk.F0)
        W = p.W[used[cKDTree(p.V[used]).query(V, k=6)[1]]].mean(1)
        q.add(V, N, F, UV, W, 0.95)
        # The strap round the neck.
        neck = p.points["neck"]
        c0, c1 = B[0, 0], B[0, -1]
        t = np.linspace(-1, 1, 11)
        x = np.interp(t, [-1, -0.45, 0, 0.45, 1], [c0[0], -0.072 * k, 0, 0.072 * k, c1[0]])
        z = np.interp(np.abs(t), [0, 0.45, 1], [neck[2] - 0.066 * k, neck[2] + 0.004 * k, c0[2]])
        y = np.interp(np.abs(t), [0, 0.45, 1], [neck[1] + 0.010 * k, neck[1] + 0.010 * k, c0[1] - 0.004 * k])
        L = np.stack([x, y, z], 1)
        rays = np.unique(sk.F0)
        tree = cKDTree(np.concatenate([p.V[rays]] + [c.X for c in under]))
        NN = np.concatenate([sk.N0[rays]] + [c.Nf for c in under])
        VV = np.concatenate([p.V[rays]] + [c.X for c in under])
        # Well over the shirt: that is drawn with far fewer triangles than it is measured with here.
        for _ in range(4):
            _, i = tree.query(L)
            d = ((L - VV[i]) * NN[i]).sum(1)
            L = L + NN[i] * np.maximum(0, 0.011 * k - d)[:, None]
        V, N, F = tube(L, 0.0055 * k, 4)
        q.add(V, N, F, np.tile([0.1, 0.03], (len(V), 1)), p.W[rays[cKDTree(p.V[rays]).query(V, k=4)[1]]].mean(1), 0.9)
    return q


def skirt(sk, under, low, rgb, print_=None, flare=0.07, waves=(9, 0.010), seed=1, up=0.075):
    """From the waist down."""
    p, k = sk.p, sk.p.height / 1.795
    y0 = p.points["hips"][1] + up * k
    R = fallen(sk, under, np.linspace(y0, p.points["thigh_L"][1] - low * k, 9), (-math.pi, math.pi), 33, off=0.007, flare=flare, straight=1.0, waves=waves, seed=seed)
    R[:, -1] = R[:, 0]
    u, v, col, H = flat_cloth(rgb, seed=seed)
    if print_:
        col = print_(u, v, col)
    col = mix(col, col * 0.7, np.exp(-(((v - 0.965) / 0.006) ** 2)))
    q = sheet("skirt", sk, R, col, H)
    return q


def strewn(colours, n, size, seed=3):
    """Flowers on a flat piece."""

    def f(u, v, col):
        rng = np.random.default_rng(seed)
        for i in range(n):
            x, y, s = rng.random(), rng.random(), size * rng.uniform(0.7, 1.3)
            du, dv = ((u - x + 0.5) % 1 - 0.5) * 2.2, v - y
            r, a = np.hypot(du, dv) / s, np.arctan2(dv, du) + rng.uniform(0, 6)
            m = S(r, 0.62 + 0.38 * np.abs(np.cos(2.5 * a)) ** 0.7, 0.52 + 0.38 * np.abs(np.cos(2.5 * a)) ** 0.7)
            c = srgb(colours[i % len(colours)])
            col = mix(mix(col, c, m * 0.95), c * 0.5, S(r, 0.25, 0.12) * 0.8)
        return col

    return f


def spilt(colours, n, seed=3, big=0.06):
    """What has run down an apron over the years."""

    def f(u, v, col):
        rng = np.random.default_rng(seed)
        for i in range(n):
            x, y, s = rng.uniform(0.15, 0.85), rng.beta(1.6, 1.4), big * rng.uniform(0.15, 1.0) ** 1.6
            r = np.hypot(u - x, (v - y) * 0.8) / s
            run = (np.abs(u - x) < s * 0.22 * np.clip(1 - (v - y) / (s * 5), 0, 1)) & (v > y) & (v - y < s * 5)
            wob = 0.75 + 0.5 * value_noise(np.stack([np.arctan2(v - y, u - x).ravel() * 2, np.full(u.size, i * 3.3), 0 * u.ravel()], 1), seed).reshape(u.shape)
            col = mix(col, srgb(colours[i % len(colours)]), np.maximum(S(r, wob, wob - 0.15), run * (i % 3 == 0)) * 0.75)
        return col

    return f


# ------------------------------------------------------------------- heads --


def scarf(block, rgb, seed=2):
    """A square of cloth round the hair, tied in the neck."""
    k = block.k
    t = np.linspace(0, 2 * math.pi, 29)
    r = block.ring(t) - 0.0030 * k
    back = np.clip(-np.cos(t), 0, 1)
    f = 0.0016 * k * np.sin(np.cos(t * 3 + 1) * 5)
    rows = [(r * m + f * m, np.full_like(t, h * k) - back * lo * k) for m, h, lo in ((0.02, 0.100, 0), (0.40, 0.094, 0), (0.70, 0.076, 0.004), (0.88, 0.052, 0.010), (0.975, 0.026, 0.022), (1.0, 0.004, 0.036), (0.99, -0.010, 0.048), (0.955, -0.012, 0.052))]
    # It lies on the head as that is, not as a hatter's block is.
    d = np.sin(t)[:, None] * [1.0, 0, 0] + np.cos(t)[:, None] * block.ahead
    top_ = 0.3 - float(block.rays.far((block.o + block.up * 0.3)[None], -block.up[None])[0])
    for i, (r_, h) in enumerate(rows):
        h = h * max(1.0, (top_ + 0.008 * k) / (0.100 * k)) if i < 4 else h
        far = block.rays.far(block.o + block.up * h[:, None] + d * 0.3, -d)
        rows[i] = (np.maximum(r_, np.where((far < 0.3) & (i > 0), 0.3 - far + 0.0075 * k, 0)), h)
    V, N, F, UV, _ = turned(block, t, rows)
    u, v, col, H = flat_cloth(rgb, seed=seed)
    d = np.hypot((u * 14) % 1 - 0.5, (v * 7) % 1 - 0.5)
    col = mix(col, srgb("#f2e6cb"), S(d, 0.20, 0.15))
    p = Prop("scarf", painted(col, H * 1.6, 0.9, 0.0, 0.58 * k, 0.2 * k), part="head").add(V, N, F, UV, hung(len(V), "head"))
    tie = block.at(math.pi, block.ring(np.array(math.pi)) - 0.002 * k, -0.058 * k)
    for x in (-1, 1):
        L = tie + np.array([[0, 0, 0], [0.012 * x, 0.004, -0.014], [0.024 * x, -0.020, -0.016], [0.030 * x, -0.055, -0.006]]) * k
        q = tube(L, np.array([0.006, 0.010, 0.012, 0.004]) * k, 6)
        p.add(q[0], q[1], q[2], np.tile([0.5, 0.5], (len(q[0]), 1)) + (q[0][:, :2] - tie[:2]) * 0.8, hung(len(q[0]), "head"))
    return p


def boat_hat(block, rgb="#f1ede2", line="#d9788c"):
    """A paper cap, as those wear who sell ice cream."""
    k = block.k
    t = np.linspace(0, 2 * math.pi, 29)
    r = block.ring(t)
    c, s = np.cos(t), np.abs(np.sin(t))
    ends = np.abs(c) ** 3
    rows = []
    for m, h in ((0.02, 0.052), (0.35, 0.054), (0.55, 0.060), (0.62, 0.088), (0.86, 0.060), (1.0, 0.012), (1.0, 0.0)):
        w = m + (1 - m) * ends * (0.96 if m > 0.5 else 0.0)
        rows.append((r * w + 0.001 * k, np.full_like(t, h * k) + 0.012 * k * ends * (h > 0.03)))
    V, N, F, UV, S_ = turned(block, t, rows)
    u, v, col, H = flat_cloth(rgb, seed=4, much=0.04)
    col = mix(col, srgb(line), S(np.abs(v - 0.86), 0.022, 0.018))
    return Prop("boat_hat", painted(col, H * 0.5, 0.75, 0.0, 0.58 * k, S_[-1]), part="head").add(V, N, F, UV, hung(len(V), "head"))


def twist(prop, block, a):
    """The same hat, turned on the head: a cap back to front."""
    R = axis_angle(block.up, a)
    prop.parts = [((V - block.o) @ R.T + block.o, N @ R.T, F, UV, W, q) for V, N, F, UV, W, q in prop.parts]
    return prop


def beard(head, sk, long, chin=True, lip=True, seed=3, low=0.055):
    """Fur where a beard grows, in shells: long is how far it stands out, m. Gives a part for `grow`."""
    p, k = head.p, head.k
    V = p.V
    up, side = head.up(V), head.side(V)
    jaw = head.mouth[1] - V[:, 1]
    near = np.linalg.norm((V - head.mouth) * [1, 1, 0.7], axis=1)
    m = S(0.24 + 0.62 * S(side, 50, 84) - up, -0.06, 0.12) * S((low + 0.02 * S(side, 20, 70)) * k - jaw, -0.012 * k, 0.012 * k) * (1 - S(side, 88, 98)) * chin
    if lip:
        # Fullest under the nose, thinner and lower towards the ends.
        e = np.clip(side / 40, 0, 1.2)
        m = np.maximum(m, S(np.abs(up - 0.21 + 0.11 * e**2) / (0.19 - 0.11 * e**2), 1.0, 0.30) * S(side, 40, 20) * (V[:, 2] > head.eye[2] - 0.01 * k))
    # Not on the lips, and never into the mouth.
    m *= S(np.abs(V[:, 1] - head.mouth[1]) + 0.4 * np.abs(V[:, 0]), 0.0065 * k, 0.011 * k) * (p.W[:, BI["head"]] + p.W[:, BI["jaw"]] + p.W[:, BI["neck"]] + p.W[:, BI["mouth_L"]] + p.W[:, BI["mouth_R"]] > 0.6)
    F = head.F[(m[head.F] > 0.02).any(1) & (V[head.F][:, :, 2] > head.zc - 0.01 * k).all(1)]
    F, i = compact(F, np.arange(len(V)))
    # The face under it is far finer than fur has to be.
    F = thin(V[i], F, 260 if chin else 80, attrs=m[i][:, None], weights=[0.03])
    F, i = compact(F, i)
    P, N, m = V[i], head.smooth[i], m[i]
    az = np.arctan2(P[:, 0], P[:, 2] - head.zc) / (2 * math.pi)
    out = []
    for j in range(3):
        s = (j + 0.4) / 2.4
        o = long * s * m**0.6
        Q = P + N * (0.0006 * k + o)[:, None] + np.array([0, -0.55, 0.10]) * o[:, None]
        t = np.clip(1 - m * (1.10 - 0.35 * s), 0, 1)
        UV = np.stack([np.clip(az * 1.6 + 0.5 + 0.07 * j, 0, 1), CAP_V[0] + 0.004 + (CAP_V[1] - CAP_V[0] - 0.006) * t], 1)
        out.append(dict(V=Q, N=N, UV=UV, F=F, along=np.zeros(len(P)), which=np.full(len(P), -1), shade=np.full(len(P), 0.70 + 0.35 * s), root=P, W=p.W[i]))
    return out


# ---------------------------------------------------------------- the cast --
#
# who: the name he goes by in content/feed.ts. shape: what `grown` takes.
# look: how he is painted. hair: a cut, how much of it, its colour. wears:
# what is cut from cloth, from the skin out; more: what is not.

tee = lambda **k: dict(dict(sleeve=0.20, hem=-0.050, room=0.024, arm=0.018, wide=1.06), **k)
tank = lambda **k: dict(dict(sleeve=0, scoop=(0.080, 0.130, 0.075), armhole=([-0.3, -0.170, -0.150, -0.125, -0.08, -0.03, 0.02, 0.10], [0.5, 0.5, 0.205, 0.178, 0.160, 0.146, 0.136, 0.128]), room=0.014, wide=1.03, hem=-0.045), **k)
# Without sleeves, but closed under the arm and high in front, and wide.
vest = lambda **k: tank(**dict(dict(scoop=(0.080, 0.085, 0.060), armhole=([-0.3, -0.112, -0.098, -0.078, -0.05, -0.02, 0.02, 0.10], [0.5, 0.5, 0.205, 0.180, 0.162, 0.150, 0.140, 0.132]), room=0.024, wide=1.06, hem=-0.050), **k))
brown = dict(sun=(0.72, 0.66, 0.60), flush=0.45, lips=(0.95, 0.72, 0.70))
pale = dict(sun=(0.60, 0.44, 0.33))

CAST = {
    "p01": dict(
        who="barbro", tall=1.72, posture=3, look=dict(pale, picture="middleage_caucasian_female", tone=(0.60, 0.385, 0.270), tan=0.75, freckles=0.7, lines=0.8, photo=0.0014, brow="eyebrow004", brow_colour=(0.16, 0.12, 0.08), eyes="grey", moles=0.6),
        shape=dict(sex=0, age=54, muscle=0.68, weight=0.56, tall=0.5, ideal=0.55, race=(0, 0, 1), cup=0.52, firm=0.4, face={"head/head-square": 0.35, "chin/chin-width-incr": 0.3, "mouth/mouth-angles-up": 0.5, "expression/units/caucasian/mouth-corner-puller": 0.35, "nose/nose-hump-incr": 0.3, "torso/torso-muscle-dorsi-incr": 0.4}),
        hair=("knut", 0.55, "#a99c86"),
        wears=[("bottoms", dict(below=0.10, room=0.013, flare=0.016, wide=1.05), cloth("#3a4a57", seed=3, much=0.16)), ("top", tee(sleeve=0.17), cloth("#b5533c", seed=4, much=0.14))],
        more=[lambda sk, h, b, under: apron(sk, under, "#cbbd9e", low=0.30, seed=2, marks=spilt(["#e8e2d4", "#2f7c80", "#d9823f", "#e8e2d4", "#c14f3c"], 34)), lambda sk, h, b, under: sneakers(sk, "#6a5038", "#5b4634", "#7d654a")],
    ),
    "p02": dict(
        who="goran", tall=1.75, posture=2, look=dict(pale, picture="middleage_caucasian_male", tone=(0.60, 0.375, 0.265), tan=0.55, lines=0.5, stubble=0.35, brow="eyebrow009", brow_colour=(0.05, 0.035, 0.025), eyes="brown", flush=1.4),
        shape=dict(sex=1, age=47, muscle=0.45, weight=0.93, tall=0.45, ideal=0.4, race=(0.05, 0, 0.95), face={"head/head-round": 0.6, "head/head-fat-incr": 0.5, "mouth/mouth-angles-up": 0.6, "expression/units/caucasian/mouth-corner-puller": 0.4, "nose/nose-scale-horiz-incr": 0.3}),
        hair=("kort", 0.42, "#5a4230"), beard=dict(long=0.008, chin=False),
        wears=[("bottoms", dict(below=0.33, room=0.014, flare=0.012, wide=1.05), cloth("#d8cfba", seed=5)), ("top", tee(sleeve=0.215, room=0.022), cloth("#efe9dc", stripes("#d9788c", 0.024, 0.056, up=True), seed=6, much=0.05))],
        more=[lambda sk, h, b, under: apron(sk, under, "#eee9de", bib=False, low=0.22, seed=4, marks=spilt(["#d9788c", "#6b3f2a", "#e9c46a"], 9, big=0.03)), lambda sk, h, b, under: sneakers(sk, "#e4dfd3", "#d9788c"), lambda sk, h, b, under: boat_hat(b)],
    ),
    "p03": dict(
        who="olle", tall=1.80, posture=6, look=dict(pale, picture="old_caucasian_male", tone=(0.52, 0.310, 0.205), tan=0.8, sun=(0.62, 0.50, 0.40), lines=1.2, photo=0.0018, stubble=0.0, brow="eyebrow011", brow_colour=(0.42, 0.39, 0.35), eyes="lightblue", flush=1.3, moles=0.8),
        shape=dict(sex=1, age=67, muscle=0.62, weight=0.46, tall=0.55, ideal=0.45, race=(0, 0, 1), face={"head/head-rectangular": 0.4, "nose/nose-scale-vert-incr": 0.3, "nose/nose-hump-incr": 0.35, "chin/chin-bones-incr": 0.3}),
        hair=("kort", 0.40, "#c9c4b8"), beard=dict(long=0.026),
        wears=[("bottoms", dict(below=0.22, room=0.018, flare=0.016, wide=1.08), cloth("#3f4a45", seed=7, much=0.18)), ("top", tee(sleeve=0.34, room=0.026, neck=(0.020, 0.004), arm=0.020), cloth("#c9d3d6", stripes("#3d5f7d", 0.014, 0.042), seed=8))],
        more=[lambda sk, h, b, under: apron(sk, under, "#7d7a45", low=0.34, seed=6, marks=spilt(["#c9c9bd", "#565a3a"], 14, big=0.05)), lambda sk, h, b, under: sneakers(sk, "#3d4a3c", "#39443a", "#5a6553"), lambda sk, h, b, under: keps(b, front="#5b6a66", back="#46544f", badge=False)],
    ),
    "p04": dict(
        who="gun", tall=1.67, posture=4, look=dict(pale, picture="old_caucasian_female", tone=(0.52, 0.315, 0.210), tan=0.95, sun=(0.60, 0.46, 0.36), freckles=1.0, lines=1.2, photo=0.0018, brow="eyebrow002", brow_colour=(0.40, 0.36, 0.31), eyes="lightblue", moles=0.9),
        shape=dict(sex=0, age=72, muscle=0.80, weight=0.40, tall=0.45, ideal=0.6, race=(0, 0, 1), cup=0.4, firm=0.35, face={"torso/torso-vshape-incr": 0.6, "torso/torso-muscle-dorsi-incr": 0.8, "mouth/mouth-angles-up": 0.6, "expression/units/caucasian/mouth-corner-puller": 0.35, "cheek/*-cheek-bones-incr": 0.4}),
        hair=("langt", 0.42, "#d9d4c9"),
        wears=[("bottoms", dict(down=0.26, room=0.012, flare=0.018, wide=1.05), cloth("#d9823f", flowers(["#f3e7d3", "#c14f3c"], 16, 0.045), seed=9)), ("top", vest(), cloth("#1f6a72", stripes("#efe4cb", 0.010, 0.300), seed=2))],
        more=[lambda sk, h, b, under: flipflops(sk)],
    ),
    "p05": dict(
        who="pelle", tall=1.35, posture=2, look=dict(brown, picture="young_african_male", tan=0.35, brow="eyebrow012", brow_colour=(0.03, 0.02, 0.015), eyes="brown"),
        shape=dict(sex=1, age=9, muscle=0.5, weight=0.42, tall=0.5, ideal=0.6, race=(0.85, 0, 0.15), face={"mouth/mouth-angles-up": 0.6, "expression/units/caucasian/mouth-corner-puller": 0.5}),
        hair=("buzz", 0.6, "#1d1512"),
        wears=[("bottoms", dict(down=0.33, room=0.020, flare=0.034, wide=1.08), cloth("#c14f3c", stripes("#efe4cb", 0.010, 0.500), seed=3)), ("top", tee(sleeve=0.24, hem=-0.095, room=0.040, arm=0.030, wide=1.10), cloth("#e2b33f", picture_on_chest("#23415a", "fish"), seed=4))],
        more=[lambda sk, h, b, under: twist(keps(b.reversed(), front="#2f7c80", back="#efe4cb", badge=False), b, math.pi)],
    ),
    "p06": dict(
        who="noor", tall=1.48, posture=2, look=dict(picture="young_asian_female", sun=(0.70, 0.60, 0.50), tan=0.5, brow="eyebrow001", brow_colour=(0.04, 0.028, 0.022), eyes="brown", flush=0.8),
        shape=dict(sex=0, age=12, muscle=0.5, weight=0.40, tall=0.5, ideal=0.6, race=(0.15, 0.55, 0.30), cup=0.0, firm=0.6, face={"mouth/mouth-angles-up": 0.4, "expression/units/caucasian/mouth-corner-puller": 0.3}),
        hair=("knut", 0.55, "#2a1d16"),
        wears=[("bottoms", dict(down=0.30, room=0.016, flare=0.026, wide=1.07), cloth("#7f9db8", seed=5, much=0.22)), ("top", tee(sleeve=0.22, hem=-0.055, room=0.038, arm=0.028, wide=1.10), cloth("#efe6d2", stripes("#2f7c80", 0.014, 0.032), seed=6))],
        more=[lambda sk, h, b, under: flipflops(sk)],
    ),
    "p07": dict(
        who="dennis", tall=1.85, posture=3, look=dict(pale, picture="young_caucasian_male", tone=(0.74, 0.47, 0.375), tan=0.35, sun=(0.95, 0.62, 0.54), flush=1.9, stubble=0.3, brow="eyebrow009", brow_colour=(0.20, 0.12, 0.06), eyes="blue", freckles=0.5),
        shape=dict(sex=1, age=38, muscle=0.40, weight=0.74, tall=0.6, ideal=0.35, race=(0, 0, 1), face={"head/head-oval": 0.4, "head/head-fat-incr": 0.35, "mouth/mouth-angles-up": 0.5, "expression/units/caucasian/mouth-corner-puller": 0.35, "chin/chin-prominent-decr": 0.3}),
        hair=("kort", 0.42, "#8a5a34"),
        wears=[("bottoms", dict(down=0.36, room=0.016, flare=0.024, wide=1.07), cloth("#c8b48a", seed=7)), ("top", tee(sleeve=0.235, room=0.034, arm=0.026, wide=1.09, neck=(0.034, 0.004)), cloth("#c8452f", flowers(["#f2e6cb", "#efb54a", "#2f7468"], 26, 0.070, leaves=True), seed=8))],
        more=[lambda sk, h, b, under: sneakers(sk), lambda sk, h, b, under: solhatt(b, "#e5dcc6"), lambda sk, h, b, under: glasses(h, "solglasogon", wayfarer(), "black", "smoke", rim=0.0056, deep=0.0046)],
    ),
    "p08": dict(
        who="isak", tall=1.86, posture=3, look=dict(brown, picture="young_african_male", tan=0.3, stubble=0.0, brow="eyebrow012", brow_colour=(0.03, 0.02, 0.015), eyes="brown", cut=1.2),
        shape=dict(sex=1, age=24, muscle=0.86, weight=0.34, tall=0.55, ideal=0.75, race=(0.95, 0, 0.05), face={"torso/torso-vshape-incr": 0.4, "stomach/stomach-tone-incr": 0.5, "mouth/mouth-angles-up": 0.5, "expression/units/caucasian/mouth-corner-puller": 0.4, "chin/chin-bones-incr": 0.2}),
        hair=("kort", 0.45, "#241a15"),
        wears=[("bottoms", dict(down=0.30, room=0.016, flare=0.028, wide=1.06), cloth("#e6ddc6", stripes("#1f6a72", 0.050, 0.110), seed=9)), ("top", tank(room=0.024, wide=1.07, hem=-0.060), cloth("#c8573c", picture_on_chest("#f2dcae", "sun"), seed=5, much=0.16))],
        more=[],
    ),
    "p09": dict(
        who="mei", tall=1.69, posture=3, look=dict(picture="young_asian_female", tone=(0.55, 0.36, 0.245), sun=(0.66, 0.53, 0.42), tan=0.8, brow="eyebrow003", brow_colour=(0.035, 0.025, 0.02), eyes="brown", freckles=0.4),
        shape=dict(sex=0, age=27, muscle=0.66, weight=0.40, tall=0.5, ideal=0.7, race=(0.1, 0.8, 0.1), cup=0.42, firm=0.75, face={"torso/torso-muscle-dorsi-incr": 0.4, "mouth/mouth-angles-up": 0.55, "expression/units/caucasian/mouth-corner-puller": 0.45, "stomach/stomach-tone-incr": 0.4}),
        hair=("surf", 0.42, "#2a1c15"),
        wears=[("bottoms", dict(down=0.24, room=0.014, flare=0.024, wide=1.06), cloth("#23415a", stripes("#d9823f", 0.010, 0.600), seed=2)), ("top", tee(sleeve=0.19, hem=-0.060, room=0.034, arm=0.024, wide=1.09), cloth("#7fb0a6", picture_on_chest("#23415a", "sun"), seed=3, much=0.16))],
        more=[],
    ),
    "p10": dict(
        who="lena", tall=1.68, posture=3, look=dict(brown, picture="middleage_african_female", tan=0.2, lines=0.3, brow="eyebrow005", brow_colour=(0.03, 0.02, 0.015), eyes="brown"),
        shape=dict(sex=0, age=39, muscle=0.5, weight=0.80, tall=0.45, ideal=0.5, race=(1, 0, 0), cup=0.7, firm=0.45, face={"head/head-round": 0.4, "mouth/mouth-angles-up": 0.6, "expression/units/caucasian/mouth-corner-puller": 0.4, "cheek/*-cheek-bones-incr": 0.3}),
        hair=("buzz", 0.6, "#1b1411"),
        wears=[("bottoms", dict(below=0.30, room=0.014, flare=0.016, wide=1.06), cloth("#e6e2d8", checks("#5d6f80", 0.011), seed=4)), ("top", tee(sleeve=0.19), cloth("#efeae0", seed=5, much=0.05))],
        more=[lambda sk, h, b, under: apron(sk, under, "#d9b26b", low=0.30, seed=8, marks=spilt(["#f6f2ea", "#f6f2ea", "#fbf8f2"], 26, big=0.09)), lambda sk, h, b, under: sneakers(sk, "#b4483a", "#b4483a"), lambda sk, h, b, under: scarf(b, "#c8573c")],
    ),
    "p11": dict(
        who="blom", tall=1.74, posture=10, look=dict(pale, picture="old_caucasian_male", tone=(0.62, 0.405, 0.300), tan=0.45, lines=1.3, photo=0.0020, brow="eyebrow011", brow_colour=(0.60, 0.58, 0.54), eyes="ice", flush=1.4, moles=1.0),
        shape=dict(sex=1, age=80, muscle=0.35, weight=0.38, tall=0.5, ideal=0.35, race=(0, 0, 1), face={"head/head-oval": 0.4, "nose/nose-scale-vert-incr": 0.3, "ears/*-ear-scale-incr": 0.4}),
        hair=("kort", 0.36, "#eeebe4"), beard=dict(long=0.018),
        wears=[("bottoms", dict(below=0.35, room=0.016, flare=0.014, wide=1.06), cloth("#26354a", seed=6)), ("top", tee(sleeve=0.40, room=0.028, neck=(0.024, 0.004), arm=0.022), cloth("#ece6d8", seed=7, much=0.06))],
        more=[lambda sk, h, b, under: sneakers(sk, "#26354a", "#26354a"), lambda sk, h, b, under: keps(b, front="#f0ece2", back="#f0ece2", peak="#14181c", badge="anchor", puff=0.16, band="#14181c")],
    ),
    "p12": dict(
        who="rut", tall=1.71, posture=2, look=dict(picture="young_caucasian_female2", tone=(0.50, 0.305, 0.205), sun=(0.70, 0.58, 0.48), tan=0.7, brow="eyebrow001", brow_colour=(0.05, 0.032, 0.022), eyes="brownlight", freckles=0.3, flush=0.8),
        shape=dict(sex=0, age=33, muscle=0.50, weight=0.52, tall=0.5, ideal=0.6, race=(0.25, 0.1, 0.65), cup=0.55, firm=0.6, face={"head/head-oval": 0.4, "mouth/mouth-angles-up": 0.55, "expression/units/caucasian/mouth-corner-puller": 0.45, "nose/nose-scale-horiz-incr": 0.2}),
        hair=("langt", 0.45, "#4a2f1d"),
        # Shorts to the knee under the dress.
        wears=[("bottoms", dict(down=0.41, room=0.004, flare=0.004, wide=1.02), cloth("#2f6553", seed=8)), ("top", vest(hem=0.040, room=0.012, wide=1.03), cloth("#3f7f6a", flowers(["#f2e6cb", "#e9a24c"], 20, 0.030), seed=8))],
        more=[lambda sk, h, b, under: skirt(sk, under, 0.46, "#3f7f6a", strewn(["#f2e6cb", "#e9a24c"], 60, 0.030)), lambda sk, h, b, under: flipflops(sk), lambda sk, h, b, under: halmhatt(b)],
    ),
}


# ------------------------------------------------------ one picture for all --


def lighter(L, target):
    """A piece with fewer triangles, its picture as it was."""
    F = thin(L["V"], L["F"], target, attrs=np.hstack([L["N"], L["UV"]]), weights=[0.25] * 3 + [0.6] * 2)
    F, V, N, UV, W, a = compact(F, L["V"], L["N"], L["UV"], L["W"], L["a"])
    return dict(V=V, N=N, UV=UV, W=W, a=a, F=F)


def modest(p):
    """Under a shirt everybody is smooth: the tip of a breast is taken off before anything is laid over it."""
    b = Base.get()
    k = p.height / 1.795
    q = b.faces("body")[0]
    for side in "LR":
        w = b.W[:, b.wbones.index(f"breast.{side}")]
        F = q[(w[q] > 0.05).all(1)]
        F, use = np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]]), np.unique(F)
        F = np.searchsorted(use, F)
        V = p.V[use]
        out = ((V - spread(V, F, 8)) * normals(V, F)).sum(1) * (w[use] > 0.5)
        near = S(np.linalg.norm(V - V[np.argmax(out)], axis=1), 0.052 * k, 0.026 * k)
        p.V[use] = spread(V, F, 160, 0.6, keep=(1 - near) ** 2)


def bridged(c, much=0.9, falls=0.10):
    """Cloth goes straight across the front, and from there straight down: it lies in no hollow. falls: how much it may come back towards him on its way down, m a metre."""
    p, k = c.p, c.k
    y0, y1 = p.points["hips"][1] - 0.10 * k, p.points["chest"][1] + 0.09 * k
    front = (c.B[:, 2] > p.points["spine"][2] + 0.03 * k) & (c.arms() < 0.3)
    ys, xs = np.linspace(y0, y1, 49), np.linspace(-0.17, 0.17, 69) * k
    Z = np.full((len(ys), len(xs)), -9.0)
    for i, y in enumerate(ys):
        m = front & (np.abs(c.X[:, 1] - y) < 0.009 * k)
        if m.sum() < 8:
            continue
        x, z = c.X[m, 0], c.X[m, 2]
        # The string round the front of him at this height.
        hull = []
        for j in np.argsort(x):
            while len(hull) > 1 and (hull[-1][0] - hull[-2][0]) * (z[j] - hull[-2][1]) >= (hull[-1][1] - hull[-2][1]) * (x[j] - hull[-2][0]):
                hull.pop()
            hull.append((x[j], z[j]))
        hx, hz = np.array(hull).T
        Z[i] = np.interp(xs, hx, hz, left=-9, right=-9)
    # A palm's width of it is flat, whatever pushes it out there, a bow under it for one: no ridge down the middle.
    from scipy.ndimage import gaussian_filter1d, map_coordinates, maximum_filter1d

    there, wide = Z > -1, maximum_filter1d(Z, 1 + 2 * round(0.035 * k / (xs[1] - xs[0])), axis=1)
    near = gaussian_filter1d(1.0 * there, 4, axis=1)
    Z = np.where(there, np.maximum(Z, gaussian_filter1d(np.where(there, wide, 0.0), 4, axis=1) / np.maximum(near, 1e-3)), -9.0)
    # From the top down: no row further in than the one above it, but for the little it falls back.
    for i in range(len(ys) - 2, -1, -1):
        Z[i] = np.where(Z[i] > -1, np.maximum(Z[i], Z[i + 1] - falls * (ys[1] - ys[0])), Z[i])
    at = map_coordinates(Z, [(c.X[:, 1] - y0) / (ys[1] - ys[0]), (c.X[:, 0] - xs[0]) / (xs[1] - xs[0])], order=1, cval=-9.0)
    more = np.where(front & (at > -1), np.clip(at - c.X[:, 2], 0, 0.09 * k), 0.0) * much
    # Fading out towards the neck, where it lies on him.
    more = more * S(c.X[:, 1], y1, y1 - 0.06 * k)
    first, inv = c._weld()
    c.X[:, 2] += spread(more[first], inv[c.F], 6)[inv]


def ironed(c):
    """Where the cloth is made of tiny triangles (over a navel) it has crumpled as it fell: there it is pulled smooth."""
    first, inv = c._weld()
    X, G = c.X[first], inv[c.F]
    e = np.linalg.norm(X[G] - X[np.roll(G, 1, 1)], axis=2)
    size = np.bincount(G.ravel(), e.ravel(), minlength=len(X)) / np.maximum(1, np.bincount(G.ravel(), minlength=len(X)))
    tiny = np.clip(2.5 * spread(S(size, 0.62 * np.median(size), 0.40 * np.median(size)), G, 4), 0, 1)
    # Not at an edge: that is where it was cut, and would creep up.
    tiny *= S(c.region(c.B[first], c.A["W"][first]), 0.030 * c.k, 0.050 * c.k)
    c.X = spread(X, G, 60, 0.5, keep=1 - tiny)[inv]


FACE = [BI[b] for b in BONES if b == "head" or parent_of(b) == "head"]


def beneath(V, N, W, cloth, k):
    """
    Which of these places on somebody lie beneath his clothes, [(V, F, W), ...]:
    where there is cloth straight out from the skin, or all the way round the
    limb. An arm that hangs beside a shirt is not beneath it, nor a chin over a
    collar.
    """
    n = np.cumsum([0] + [len(v) for v, _, _ in cloth])
    X, T = np.concatenate([v for v, _, _ in cloth]), np.concatenate([f + i for (_, f, _), i in zip(cloth, n)])
    if not len(T) or not len(V):
        return np.zeros(len(V), bool)
    sleeve = share(np.concatenate([w for _, _, w in cloth]), ARMS)[T].mean(1)
    rays, arm = Rays((X, T)), share(W, ARMS)
    axis = np.where(arm[:, None] > 0.5, ARM * np.stack([np.where(V[:, 0] >= 0, 1.0, -1.0), 0 * arm + 1, 0 * arm + 1], 1), [[0.0, 1.0, 0.0]])

    def out(d, reach):
        # From a little way in: what is under something has been drawn in, or is just coming through.
        o = V - d * 0.004
        return (rays.far(o, d) < reach) & ~((arm > 0.6) & (N[:, 1] < 0.3) & (sleeve[rays.what(o, d)] < 0.25))

    # And a few degrees to every side of straight: a hem is an edge, and the file keeps only roughly which way the skin faces.
    way, reach = unit(N), max(0.10, 0.13 * k)
    side = unit(np.cross(way, [0.31, 0.17, 0.93]))
    straight = out(way, reach)
    for t in (side, -side, np.cross(way, side), -np.cross(way, side)):
        straight |= out(unit(way + 0.05 * t), reach)
    a = unit(np.cross(axis, [0.13, 0.21, 0.97]))
    b = np.cross(axis, a)
    around = np.ones(len(V), bool)
    for t in np.arange(8) * math.pi / 4:
        around &= out(a * math.cos(t) + b * math.sin(t), 0.45 * k)
    return (straight | around) & (W[:, FACE].sum(1) < 0.5)


def decent(m, k):
    """The same mesh (as `together` gives it) without the skin that lies beneath the clothes with all its corners. And how many triangles that was."""
    what = m["C"][:, 3]
    i, on = np.flatnonzero(what > 0.8), (what > 0.03) & (what < 0.17)
    hid = np.zeros(len(what), bool)
    hid[i] = beneath(m["V"][i], m["N"][i], m["W"][i], [(m["V"], m["F"][on[m["F"]].all(1)], m["W"])], k)
    gone = hid[m["F"]].all(1)
    F, *rest = compact(m["F"][~gone], *(m[a] for a in m if a != "F"))
    return {**dict(zip([a for a in m if a != "F"], rest)), "F": F}, int(gone.sum())


def as_shown(pic, lods):
    """His half of a picture with nothing on it but what his two meshes show. All the rest is the nearest paint of that."""
    h, w = pic["col"].shape[:2]
    ok = np.zeros((h, h), bool)
    for m in lods:
        ok |= raster((m["UV"] * [w, h])[m["F"]].astype(np.float64), h, 3.5)[0] >= 0
        # What is of one plain colour (glasses, a strap) has all its corners in one spot of the picture.
        x, y = np.clip((m["UV"] * [w, h]).astype(int), 0, [w - 1, h - 1]).T
        for i in range(-2, 3):
            for j in range(-2, 3):
                ok[np.clip(y + i, 0, h - 1), np.clip(x + j, 0, w - 1)] = True
    return {a: fill(x, ok[:, :w]) for a, x in pic.items()}


def pieces_of(who, seed=0):
    """Somebody as separate pieces, each on pictures of its own."""
    d = CAST[who]
    p = Person(height=d["tall"], posture=math.radians(d.get("posture", 3)), drop=8, **d["shape"])
    if any(w[0] == "top" for w in d["wears"]):
        modest(p)
    look = dict(d["look"], picture=os.path.join(SKINS, f"skin_{d['look']['picture']}_bare.jpg"))
    look.setdefault("line", 0.0)
    sk = Skin(p, target=3000, size=1024, head=1.25, hands=0.30, **look)
    col, nor, orm = sk.paint()
    m = sk.whole()
    head = Head(p, sk)
    block = HatBlock(head)
    k = p.height / 1.795
    B, hid = p.V[sk.src], np.zeros(len(m["V"]), bool)
    # How far in under his clothes each point lies, m: below nothing where it shows.
    deep = np.full(len(m["V"]), -1.0)
    out, under, sole = [], [], 0.0
    # What is cut from cloth, from the skin out.
    for i, (kind, cut, paint) in enumerate(d["wears"]):
        over = [c for c in under] if kind == "top" and under and not cut.get("tight") else None
        c = (top if kind == "top" else bottoms)(sk, steps=60, **(dict(over=over) if over else {}), **cut)
        if kind == "top":
            if d["shape"]["sex"] < 0.5:
                bridged(c)
            ironed(c)
        c.bake(paint, size=512, target=620 if kind == "top" else 560, hem=0.0035, lean=True)
        hid[: len(B)] |= c.covers(B, sk.W, c.region)
        deep[: len(B)] = np.maximum(deep[: len(B)], c.region(B, sk.W))
        if cut.get("tight"):
            # A bathing top is tucked in: a finger under the waistband it ends.
            for b in under:
                e = b.region(c.low["V"], c.low["W"])
                c.low["deep"] = e + 0.03 * k * (e > 0.010 * k)
        elif kind == "top":
            for q in out:
                q["deep"] = c.region(q["V"], q["W"])
        under.append(c)
        out.append(dict(name=kind, kind=0.0, parted=True, **c.pictures, **c.low))
    hat = None
    for make in d["more"]:
        q = make(sk, head, block, under)
        L = q.low
        many = {"sneakers": 620, "flipflops": 360, "solglasogon": 260, "halmhatt": 420, "keps": 420, "solhatt": 380}.get(q.name)
        if many:
            L = lighter(L, many)
        sole = max(sole, q.extras.get("sole", 0.0))
        if hasattr(q, "hides"):
            hid[: len(B)] |= q.hides
        if q.extras.get("part") == "head":
            hat = q
        out.append({**q.pictures, **L, "name": q.name, "kind": 0.0, "parted": False})
    # What an apron or a skirt hangs over is left out from afar (`shut` in somebody).
    for z in out:
        if z["name"] in ("apron", "skirt"):
            rays = Rays((z["V"], z["F"]))

            def hung_over(V, N, F):
                # From a finger further in: what is just coming through lies under it as well.
                hit = rays.far(V - N * 0.015 * k, N) < 0.105 * k
                # Round its edges what is under it is drawn in a little.
                return np.where(hit, 0.02 * k, np.where(spread(1.0 * hit, F, 1, 1.0) > 0, 0.0, -1.0))

            deep = np.maximum(deep, hung_over(m["V"], m["N"], m["F"]))
            for q in out:
                if q["name"] in ("top", "bottoms"):
                    q["deep"] = np.maximum(q.get("deep", -1.0), hung_over(q["V"], q["N"], q["F"]))
    # Trousers end a hand up under the shirt: both are made of few triangles, and would come through each other.
    for q in out:
        if "deep" in q:
            F = q["F"][~(q["deep"] > 0.030 * k)[q["F"]].all(1)]
            q["V"] = q["V"] - q["N"] * (0.012 * k * S(q["deep"], 0.0, 0.020 * k))[:, None]
            q["F"], q["V"], q["N"], q["UV"], q["W"], q["a"], q["deep"] = compact(F, *(q[x] for x in ("V", "N", "UV", "W", "a", "deep")))
    # The skin that is seen: nothing with all its corners beneath something. By where his clothes end, and by where they really hang.
    hid |= beneath(m["V"], m["N"], m["W"], [(q["V"], q["F"], q["W"]) for q in out if q["name"] in ("top", "bottoms", "skirt", "apron")], k)
    F = m["F"][~hid[m["F"]].all(1)]
    # The deeper in under his clothes, the further it is drawn in: its triangles are wide, and cut corners.
    V = m["V"] - m["N"] * (hid * k * (0.005 + 0.014 * S(deep, 0.012 * k, 0.040 * k)))[:, None]
    F, V, N, UV, W, C, deep = compact(F, V, m["N"], m["UV"], m["W"], m["C"], deep)
    out.insert(0, dict(name="skin", kind=1.0, parted=True, V=V, N=N, UV=UV, W=W, F=F, C=C, col=col, nor=nor, orm=orm, deep=deep))
    # Hair, once for close by and once for far off.
    style, many, dye = d["hair"]
    S_ = strands()
    tint = to_srgb(np.clip(to_linear(S_[..., :3]) * srgb(dye), 0, 1))
    pic = np.concatenate([tint, S_[..., 3:]], 2)
    fur = beard(head, sk, d["beard"]["long"] * head.k, **{k: v for k, v in d["beard"].items() if k != "long"}) if "beard" in d else []
    for far in (False, True):
        h = haircut(head, sk, style, many=many * (0.22 if far else 1), across=2, steps=4 if far else 6, once=True, loose=0.0 if far else 0.3)
        if far:
            # From there nobody sees lashes, and the cap under the hair is a round thing.
            on = h["lock"][h["F"]]
            flat = thin(h["V"], h["F"][(on == -1).all(1)], 150, attrs=np.hstack([h["N"], h["UV"]]), weights=[0.2] * 3 + [0.4] * 2)
            h["F"] = np.concatenate([h["F"][(on >= 0).all(1)], flat])
        if hat:
            press, reach = press_under(head, block, h)
            u = press[:, 3] > 0
            h["V"] = h["V"] + press[:, :3] / 127 * reach
            h["F"] = h["F"][~u[h["F"]].all(1)]
        F, V, N, UV, W, C = compact(h["F"], h["V"], h["N"], h["UV"], h["W"], h["C"])
        if fur:
            g = fur[1:2] if far else fur
            n = np.cumsum([len(V)] + [len(q["V"]) for q in g])
            F = np.concatenate([F] + [q["F"] + i for q, i in zip(g, n)])
            V, N, UV, W = (np.concatenate([a] + [q[x] for q in g]) for a, x in ((V, "V"), (N, "N"), (UV, "UV"), (W, "W")))
            C = np.concatenate([C] + [np.repeat(q["shade"][:, None] / 1.5, 3, 1) for q in g])
        out.append(dict(name="far_hair" if far else "hair", kind=0.5, parted=False, V=V, N=N, UV=np.clip(UV, 0, 1), W=W, F=F, C=C, col=pic, orm=None))
    return p, out, sole


def islands(F, n):
    """Which piece of the picture each point belongs to."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]]])
    return connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)), directed=False)[1]


def slots(pieces):
    """What has to find room: for each part of each piece its corner of the old picture, and how many metres that is across and down."""
    out = []
    for i, q in enumerate(pieces):
        V, UV, F = q["V"], q["UV"], q["F"]
        lab = islands(F, len(V)) if q["parted"] else np.zeros(len(V), int)
        q["slot"] = np.zeros(len(V), int)
        seen = {}
        P, T = V[F], UV[F]
        e1, e2, d1, d2 = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0], T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
        det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
        ok = np.abs(det) > 1e-10
        det = np.where(ok, det, 1)
        du = np.linalg.norm(e1 * d2[:, 1:] - e2 * d1[:, 1:], axis=1) / np.abs(det)
        dv = np.linalg.norm(e2 * d1[:, :1] - e1 * d2[:, :1], axis=1) / np.abs(det)
        area = np.linalg.norm(np.cross(e1, e2), axis=1) * ok
        for l in np.unique(lab):
            m = lab == l
            f = m[F[:, 0]]
            if q["parted"]:
                lo, hi = UV[m].min(0), UV[m].max(0)
            else:
                lo, hi = np.zeros(2), np.ones(2)
            key = tuple(np.round(np.concatenate([lo, hi]) * 200).astype(int))
            if key in seen:
                # The other eye looks at the same picture.
                q["slot"][m] = seen[key]
                continue
            w = area[f] + 1e-12
            across, down = (du[f] * w).sum() / w.sum(), (dv[f] * w).sum() / w.sum()
            high = V[m][:, 1].mean()
            s = dict(piece=i, lo=lo, hi=hi, wide=(hi[0] - lo[0]) * across, high=(hi[1] - lo[1]) * down, m=m, weight=1.0, at=high)
            s["whole"] = not q["parted"]
            seen[key] = q["slot"][m] = len(out)
            out.append(s)
    return out


def pack(sizes, W, H):
    """Puts oblongs on a sheet, each upright or on its side. Gives (x, y, turned) for each, or None when they do not fit."""
    free = [(0, 0, W, H)]
    at = [None] * len(sizes)
    for i in sorted(range(len(sizes)), key=lambda i: -max(sizes[i])):
        best = None
        for t in (False, True):
            w, h = sizes[i][::-1] if t else sizes[i]
            for x, y, fw, fh in free:
                if w <= fw and h <= fh:
                    score = (min(fw - w, fh - h), max(fw - w, fh - h))
                    if best is None or score < best[0]:
                        best = (score, x, y, w, h, t)
        if best is None:
            return None
        _, x, y, w, h, t = best
        at[i] = (x, y, t)
        new = []
        for fx, fy, fw, fh in free:
            if x >= fx + fw or x + w <= fx or y >= fy + fh or y + h <= fy:
                new.append((fx, fy, fw, fh))
                continue
            if x > fx:
                new.append((fx, fy, x - fx, fh))
            if x + w < fx + fw:
                new.append((x + w, fy, fx + fw - x - w, fh))
            if y > fy:
                new.append((fx, fy, fw, y - fy))
            if y + h < fy + fh:
                new.append((fx, y + h, fw, fy + fh - y - h))
        free = [a for i_, a in enumerate(new) if not any(j != i_ and b[0] <= a[0] and b[1] <= a[1] and b[0] + b[2] >= a[0] + a[2] and b[1] + b[3] >= a[1] + a[3] and (b != a or j < i_) for j, b in enumerate(new))]
    return at


def crop(img, lo, hi, w, h, turned_, normal=False):
    """A corner of a picture as w x h texels."""
    from PIL import Image

    n = img.shape[0]
    # Past the edge of the old picture: its rim again.
    m = int(np.ceil(max(0.0, -min(lo), max(hi) - 1) * n))
    if m:
        img = np.pad(img, ((m, m), (m, m), (0, 0)), mode="edge")
    a = np.clip(np.round(img * 255), 0, 255).astype(np.uint8)
    box = tuple(float(np.clip(v * n + m, 0, n + 2 * m)) for v in (*lo, *hi))
    # On its side: what ran across runs down.
    size = (h, w) if turned_ else (w, h)
    im = Image.fromarray(a).resize(size, Image.LANCZOS if (hi[0] - lo[0]) * n > size[0] * 0.8 else Image.BICUBIC, box=box)
    a = np.asarray(im, np.float32) / 255
    if turned_:
        # u' = v, v' = 1 - u
        a = a.transpose(1, 0, 2)[::-1]
        if normal:
            a = np.stack([1 - a[..., 1], a[..., 0], a[..., 2]], 2)
    return a


def one_picture(p, pieces):
    """All the pieces on one half of a picture. Gives the picture's halves and puts each point's new place in `uv`, 0..1 over the half."""
    k = p.height / 1.795
    W, H, gap = SIZE // 2, SIZE, 3
    use = slots([q for q in pieces if q["name"] != "far_hair"])
    fixed = {"hair": (232, 250)}
    small = {"sneakers": 0.75, "flipflops": 0.0, "solglasogon": 0.0}
    eye = p.J["eye_L"]
    want = []
    named = [q for q in pieces if q["name"] != "far_hair"]
    for s in use:
        q = named[s["piece"]]
        w = 1.0
        if q["name"] == "skin":
            c = q["V"][s["m"]].mean(0)
            w = 3.6 if np.linalg.norm(c - [0, eye[1] - 0.02 * k, eye[2] - 0.07 * k]) < 0.10 * k and c[1] > p.points["neck"][1] else 1.25 if abs(c[0]) > 0.5 * k and s["wide"] < 0.35 * k else 0.85
            if s["wide"] < 0.05 * k and c[2] > eye[2] - 0.02 * k:
                w = 2.6
        elif q["name"] in ("top", "bottoms", "apron", "skirt"):
            w = 0.95
        elif q["name"] in ("keps", "solhatt", "halmhatt", "scarf", "boat_hat"):
            w = 0.9
        s["ask"] = w * small.get(q["name"], 1.0)
    lo, hi = 50.0, 3000.0
    best = None

    def sized(d):
        """How many texels each part gets at d of them a metre."""
        out = []
        for s in use:
            q = named[s["piece"]]
            if q["name"] in fixed:
                out.append(fixed[q["name"]])
            elif q["col"].shape[0] < 128:
                out.append((40, 40))
            else:
                out.append((max(6, round(s["wide"] / k * d * s["ask"])), max(6, round(s["high"] / k * d * s["ask"]))))
        return out

    for _ in range(16):
        d = math.sqrt(lo * hi)
        size = sized(d)
        at = pack([(a + 2 * gap, b + 2 * gap) for a, b in size], W, H)
        if at:
            best, lo = (size, at, d), d
        else:
            hi = d
    # Whether they fit does not follow the size alone: what is a little larger may lie better.
    for d in best[2] * np.geomspace(1.04, 2.4, 22):
        size = sized(d)
        at = pack([(a + 2 * gap, b + 2 * gap) for a, b in size], W, H)
        if at:
            best = (size, at, d)
    size, at, d = best
    col, nor, orm = np.zeros((H, W, 4), np.float32), np.zeros((H, W, 3), np.float32) + np.array([0.5, 0.5, 1.0], np.float32), np.zeros((H, W, 3), np.float32) + np.array([0, 0.9, 0], np.float32)
    ok = np.zeros((H, W), bool)
    for q in named:
        q["uv"] = np.zeros((len(q["V"]), 2))
    for i, (s, (w, h), (x, y, t)) in enumerate(zip(use, size, at)):
        q = named[s["piece"]]
        # A little more than the piece itself on every side, so that nothing bleeds in from next door.
        e = gap * (s["hi"] - s["lo"]) / np.array([w, h])
        lo_, hi_ = s["lo"] - e, s["hi"] + e
        W_, H_ = w + 2 * gap, h + 2 * gap
        if t:
            W_, H_ = H_, W_
        c = crop(q["col"], lo_, hi_, W_, H_, t)
        col[y:y + H_, x:x + W_, :3] = c[..., :3]
        col[y:y + H_, x:x + W_, 3] = c[..., 3] if c.shape[2] == 4 and q["kind"] == 0.5 else 1
        if q.get("nor") is not None:
            nor[y:y + H_, x:x + W_] = crop(q["nor"], lo_, hi_, W_, H_, t, True)
        if q.get("orm") is not None:
            orm[y:y + H_, x:x + W_] = crop(q["orm"], lo_, hi_, W_, H_, t)
        elif q["kind"] == 0.5:
            orm[y:y + H_, x:x + W_] = [0, 0.75, 0.2]
        ok[y:y + H_, x:x + W_] = True
        m = q["slot"] == i
        f = (q["UV"][m] - lo_) / (hi_ - lo_)
        if t:
            f = np.stack([f[:, 1], 1 - f[:, 0]], 1)
        q["uv"][m] = (f * [W_, H_] + [x, y]) / [W, H]
        if q["name"] == "hair":
            far = next(z for z in pieces if z["name"] == "far_hair")
            f = (far["UV"] - lo_) / (hi_ - lo_)
            if t:
                f = np.stack([f[:, 1], 1 - f[:, 0]], 1)
            far["uv"] = (f * [W_, H_] + [x, y]) / [W, H]
    print(f"   {len(use)} parts at {d:.0f} texels a metre, {ok.mean() * 100:.0f} % of the half used")
    bare = ok
    c = fill(col, bare)
    c[..., 3] = np.where(bare, col[..., 3], 1)
    return dict(col=c, nor=fill(nor, bare), orm=fill(orm, bare))


# So that a copy of somebody can have another shirt and other trousers: which piece of cloth it is (render/people reads it, under 0.2 all of it is cloth).
PIECE = {"bottoms": 0.05, "skirt": 0.05, "top": 0.10, "apron": 0.15, "keps": 0.19, "solhatt": 0.19, "halmhatt": 0.19, "scarf": 0.19, "boat_hat": 0.19}


def together(pieces):
    """Pieces as one mesh. The fourth of each point's colours says what it is: 1 skin, a half hair, under 0.2 cloth (PIECE)."""
    n = np.cumsum([0] + [len(q["V"]) for q in pieces])
    V, N, UV, W = (np.concatenate([q[a] for q in pieces]) for a in ("V", "N", "uv", "W"))
    F = np.concatenate([q["F"] + i for q, i in zip(pieces, n)])
    C = []
    for q in pieces:
        if "C" in q:
            c = q["C"]
        else:
            a = np.clip(0.30 + 0.70 * q["a"], 0, 1)
            c = np.stack([a**0.95, a, a**1.05], 1)
        # Forty steps of light are enough on a point, and pack far smaller.
        C.append(np.hstack([np.round(c * 42.5) / 42.5, np.full((len(c), 1), q["kind"] or PIECE.get(q["name"], 0.0))]))
    return dict(V=V, N=N, UV=UV, W=W, F=F, C=np.concatenate(C))


def somebody(who):
    """One of them, whole: his joints, his half of a picture, his two meshes."""
    t = time.time()
    p, pieces, sole = pieces_of(who)
    k = p.height / 1.795
    pic = one_picture(p, pieces)
    near = together([q for q in pieces if q["name"] != "far_hair"])
    # From afar: the same picture, a quarter of the points.
    # Without what is behind the lips: nobody sees it from there, and it would come through them.
    shut = []
    for q in pieces:
        if q["kind"] == 0.5:
            continue
        if q["name"] == "skin":
            u, v = q["UV"].T
            in_ = lambda x, y, w, h: (u > x - 0.002) & (u < x + w + 0.002) & (v > y - 0.002) & (v < y + h + 0.002)
            behind = in_(MOUTH_AT[0], MOUTH_AT[1], 0.166 * MOUTH_AT[2], 0.124 * MOUTH_AT[2]) | in_(*TEETH_AT)
            q = {**q, "F": q["F"][~behind[q["F"]].any(1)]}
        if "deep" in q:
            # And nothing lies double, or one layer comes through the other when there are so few triangles.
            e = q["deep"] / k
            q = {**q, "F": q["F"][~(e > 0.004)[q["F"]].all(1)], "V": q["V"] - q["N"] * ((0.007 if q["name"] == "skin" else 0.012) * k * S(e, -0.012, 0.004))[:, None]}
        shut.append(q)
    solid = together(shut)
    hair = [q for q in pieces if q["name"] == "far_hair"]
    X = solid["V"].copy()
    neck = p.points["neck"][1]
    X += S(X[:, 1], neck, neck + 0.08)[:, None] * 1.1 * (X - [0, neck, 0])
    F = thin(X, solid["F"], 1000, attrs=np.hstack([solid["N"], solid["UV"]]), weights=[0.15] * 3 + [0.35] * 2, flags=["Prune"])
    F, V, N, UV, W, C = compact(F, solid["V"], solid["N"], solid["UV"], solid["W"], solid["C"])
    far = dict(V=V, N=N, UV=UV, W=W, C=C, F=F)
    if hair:
        h = together(hair)
        n = len(far["V"])
        far = {a: np.concatenate([far[a], h[a] + (n if a == "F" else 0)]) for a in far}
    print("   " + ", ".join(f"{q['name']} {len(q['F'])}" for q in pieces))
    print(f"{who} ({CAST[who]['who']}): {len(near['F'])} and {len(far['F'])} triangles, {len(near['V'])} and {len(far['V'])} points, {time.time() - t:.0f} s")
    return dict(points=p.points, tall=p.height, sole=sole, pic=pic, lods=[near, far])


def kept(who):
    """The same, out of the cupboard when it lies there."""
    at = os.environ.get("DYNING_PEOPLE")
    path = at and os.path.join(at, who + ".pkl")
    if path and os.path.exists(path):
        return pickle.load(open(path, "rb"))
    d = somebody(who)
    if path:
        os.makedirs(at, exist_ok=True)
        with open(path + ".part", "wb") as f:
            pickle.dump(d, f)
        os.replace(path + ".part", path)
    return d


def dressed(who):
    """
    The same as he goes into the file: without anything his clothes cover, near
    or far, on the mesh or in the picture. If a change ever leaves some of it,
    or somebody without something on above and below, there is no file.
    """
    d = kept(who)
    k = d["tall"] / 1.795
    lods = [decent(m, k)[0] for m in d["lods"]]
    for l, m in enumerate(lods):
        left, what = decent(m, k)[1], m["C"][:, 3]
        bare = [n for n in ("top", "bottoms") if not (np.abs(what - PIECE[n]) < 0.01).any()]
        if left or bare:
            raise SystemExit(f"not written: {who}_lod{l} has {left} triangles of skin beneath his clothes, and is without {bare or 'nothing'}")
    return {**d, "lods": lods, "pic": as_shown(d["pic"], lods)}


def combed(m, most=150):
    """The same mesh with every fifth lock of hair left out, or as many as there are too many: under them lies the cap, and one sees no difference."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    F, n = m["F"], len(m["V"])
    piece = connected_components(coo_matrix((np.ones(2 * len(F)), (F[:, [0, 1]].ravel(), F[:, [1, 2]].ravel())), (n, n)), directed=False)[1][F[:, 0]]
    many, fur = np.bincount(piece), (np.abs(m["C"][:, 3] - 0.5) < 0.1)[F].all(1)
    # A lock is a strip of eight to twelve triangles: what is larger is the cap, and the lashes have sixteen.
    lock = np.unique(piece[fur & (many[piece] > 6) & (many[piece] < 13)])
    gone = lock[np.arange(len(lock)) * 0.618034 % 1 > min(0.8, most * 12 / max(1, many[lock].sum()))]
    F, *rest = compact(F[~np.isin(piece, gone)], *(m[a] for a in m if a != "F"))
    return {**dict(zip([a for a in m if a != "F"], rest)), "F": F}


def rounded(m, far):
    """
    The same mesh in steps nobody sees: a quarter of a millimetre (from afar
    half of one) and an eighth of a texel. What is finer only makes the file
    long. (Not rougher in the picture: a beard is as thick as a few texels say.)
    """
    step = 2048 if far else 4096
    return {**m, "V": np.round(m["V"] * step) / step, "UV": np.round(np.clip(m["UV"], 0, 1) * 8191.875) / 8191.875}


def main(path, who=None, pack=True):
    who = who or list(CAST)
    g = Glb()
    for i in range(0, len(who), 2):
        pair = [(w, dressed(w)) for w in who[i:i + 2]]
        n = i // 2 + 1
        sheet_ = {k: np.concatenate([d["pic"][k] for _, d in pair] + ([pair[0][1]["pic"][k]] if len(pair) < 2 else []), 1) for k in ("col", "nor", "orm")}
        small = sheet_["orm"].reshape(SIZE // 2, 2, SIZE // 2, 2, 3).mean((1, 3))
        mat = g.material(f"folk_{n}", rough=1.0, map=g.picture(sheet_["col"], f"folk_{n}", 80), normal=g.picture(sheet_["nor"], f"folk_{n}_n", 72), orm=g.picture(small, f"folk_{n}_o", 70), cut=0.36, both=True, extras={"kind": "folk"})
        for j, (w, d) in enumerate(pair):
            s = g.rig(d["points"], name=w, extras={f"lid_{q}": {"shut": 30} for q in "LR"})
            g.j["nodes"][g.root]["extras"] = {"who": CAST[w]["who"], "age": CAST[w]["shape"]["age"], "tall": d["tall"], "sole": round(d["sole"], 4)}
            for l, m in enumerate(d["lods"]):
                m = m if l else combed(m)
                m = rounded({**m, "UV": m["UV"] * [0.5, 1] + [0.5 * j, 0]}, l > 0)
                g.mesh(f"{w}_lod{l}", m["V"], m["N"], m["F"], mat, UV=m["UV"], C=m["C"], W=four(m["W"]), skin=s, extras={"lod": l})
    print(f"{path}: {g.save(path, pack=pack) / 1e6:.2f} MB", {k: v // 1000 for k, v in g.sizes.items()})


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--one":
        main(sys.argv[3] if len(sys.argv) > 3 else sys.argv[2] + ".glb", sys.argv[2].split(","), pack=False)
    else:
        main(os.path.join(sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "public", "dyning"), "people.v1.glb"))
