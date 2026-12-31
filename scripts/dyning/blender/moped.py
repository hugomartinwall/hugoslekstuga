"""
Surferdude: the old moped that anybody may borrow.

    python moped.py [OUT.glb] [--keep=DIR]

A step-through of 1974 or thereabouts, our own make: SALTVIK 50. Somebody has
mended it for fifty years and never thrown a part of it away, and that is what
is modelled: a patch with rivets in the leg shield, tape on the seat, one
mirror that is not like the other, an exhaust that has gone blue, a crate that
once held oranges, a key on a cork.

It is built in metres in its own axes, as everything in the game: x to its
left, y up, +z ahead, nought on the ground under its middle. The places the
driver and the sea of numbers need (seat, grips, pegs, lamp ...) are MACHINE
in lib/dyning/content/moped.ts; the same are written here as empties, and
test/dyning/moped.test.ts holds the two together.

There are no pictures in the file. Every point carries its colour, how rough
it is, how much of it is metal, how worn it is and how much sky it sees;
render/moped.ts makes paint, chrome, rust and dust of that. In the colour's
fourth place stands what a point is: 1 takes the tint, the lamps have numbers
of their own.

Two versions: `near` in five parts that move (body, fork, two wheels, stand;
and the strap that holds a board), and `far`, all of it in one piece.
"""
import math
import os
import sys

import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.sparse import coo_matrix

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
TAU = 2 * math.pi

# --- what lib/dyning/content/moped.ts says as well -------------------------
R = 0.275
ZF, ZR = 0.58, -0.58
HEAD, RAKE = np.array([0, 0.72, 0.404]), 0.42
SEAT, GRIP, PEG = (0, 0.765, -0.2), (0.31, 1.005, 0.235), (0.19, 0.285, 0.05)
BOARD, LAMP, TAIL, SMOKE = (0.445, 0.6, -0.12), (0, 0.86, 0.5), (0, 0.62, -0.78), (-0.14, 0.27, -0.86)
PARKED = 0.42  # how far the bars are turned to the left on the stand
AX = np.array([0, math.cos(RAKE), -math.sin(RAKE)])

# --- colours, as one sees them ----------------------------------------------
CREAM, INK, RUBBER, ALU, STEEL = "#efe6cf", "#26282a", "#232120", "#b9bab4", "#d9dad6"
BROWN, WOOD, CORAL, SEA, RUST, BLUETAPE = "#7a4a2f", "#dfa06a", "#e06a4e", "#2f8f93", "#8a4a26", "#3c6fa3"
TINT = "#ffffff"
PLAIN, TIMBER, HEADLIGHT, TAILLIGHT, DIAL, TINTED = 0.0, 0.12, 0.25, 0.5, 0.75, 1.0


def rgb(c):
    return np.array([int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]) if isinstance(c, str) else np.asarray(c, float)


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def S(x, a, b):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def noise(p, seed=0):
    """Smooth noise at points, about -1..1: a few waves that never come together."""
    p = np.asarray(p, float)
    g = np.random.default_rng(seed)
    d, f = unit(g.normal(size=(7, 3))), g.uniform(0.7, 1.9, 7)
    return np.sin(p @ (d * f[:, None]).T + g.uniform(0, TAU, 7)).sum(-1) / 3.2


class Part:
    """A heap of pieces that move together. NEAR: with everything one sees from two metres."""

    def __init__(s, near=True):
        s.near, s.V, s.N, s.F, s.C, s.L, s.K, s.n = near, [], [], [], [], [], [], 0

    def k(s, n, least=5):
        """So many sides near by; about a third of them from afar."""
        return (n if n < 7 else round(n * 0.74)) if s.near else max(least, round(n * 0.30))

    def add(s, V, F, col, rough=0.5, metal=0.0, wear=0.0, what=PLAIN, crease=38, keep=False):
        V, F = np.asarray(V, float).reshape(-1, 3), np.asarray(F)
        if F.shape[1] == 4:
            F = np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]])
        a = V[F]
        fn = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0])
        big = np.linalg.norm(fn, axis=1)
        F, fn = F[big > 1e-11], fn[big > 1e-11]
        c = F.ravel()
        f = np.repeat(np.arange(len(F)), 3)
        # Points in the same place are one point for the way it faces, whatever built them.
        _, at = np.unique(np.round(V * 2e5).astype(np.int64), axis=0, return_inverse=True)
        A = coo_matrix((np.ones(len(c)), (np.arange(len(c)), at.ravel()[c])), shape=(len(c), len(V))).tocsr()
        i, j = (A @ A.T).nonzero()
        u = unit(fn)
        ok = (u[f[i]] * u[f[j]]).sum(1) > math.cos(math.radians(crease))
        n = np.zeros((len(c), 3))
        np.add.at(n, i[ok], fn[f[j[ok]]])
        n = unit(n)
        key = np.concatenate([c[:, None], np.round(n * 40).astype(int)], 1)
        _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        col = rgb(col)
        C = (np.broadcast_to(col, (len(V), 3)) if col.ndim == 1 else col.reshape(-1, 3))[c[first]]
        look = np.stack([np.broadcast_to(np.asarray(x, float).reshape(-1), (len(V),)) for x in (rough, metal, wear)], 1)[c[first]]
        s.V.append(V[c[first]]); s.N.append(n[first]); s.F.append(inv.reshape(-1, 3) + s.n); s.L.append(look)
        s.C.append(np.concatenate([C, np.full((len(C), 1), what)], 1)); s.K.append(np.full(len(first), keep)); s.n += len(first)

    def grid(s, P, col, wrap=(False, False), caps=(False, False), flip=False, both=0.0, face=None, away=None, **k):
        """P[m][n]: a skin over rows of points. wrap: it closes across, along. both: it has a thickness. face, away: the way it looks, or what it turns its back to."""
        P = np.asarray(P, float)
        m, n = P.shape[:2]
        i, j = np.meshgrid(np.arange(m - (not wrap[1])), np.arange(n - (not wrap[0])), indexing="ij")
        q = np.stack([i * n + j, i * n + (j + 1) % n, (i + 1) % m * n + (j + 1) % n, (i + 1) % m * n + j], -1).reshape(-1, 4)
        F = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
        V = P.reshape(-1, 3)
        colours = rgb(col)
        first = colours
        for end, row in enumerate((0, m - 1)):
            if caps[end]:
                mid = len(V)
                V = np.vstack([V, P[row].mean(0)])
                if colours.ndim > 1:
                    colours = np.vstack([colours.reshape(-1, 3), first.reshape(m, n, 3)[row].mean(0)])
                a = np.arange(n - (not wrap[0]))
                e = np.stack([row * n + a, row * n + (a + 1) % n, np.full(len(a), mid)], 1)
                F = np.vstack([F, e[:, ::-1] if end == 0 else e])
        for q in ("rough", "metal", "wear"):
            a = np.ravel(k.get(q, 0.0))
            if len(a) > 1 and len(a) < len(V):
                k[q] = np.r_[a, np.full(len(V) - len(a), a.mean())]
        if face is not None or away is not None:
            fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
            flip = (fn * (np.asarray(face, float) if away is None else V[F].mean(1) - np.asarray(away, float))).sum() < 0
        if flip:
            F = F[:, ::-1]
        s.add(V, F, colours, **k)
        if both:
            a = np.gradient(P, axis=0); b = np.gradient(P, axis=1)
            nn = unit(np.cross(b, a)) * (-1 if flip else 1)
            s.add((P - nn * both).reshape(-1, 3), F[:, ::-1], colours, **k)

    def tube(s, path, r, col, sides=8, caps=True, squash=1.0, up=(0, 0, 1), loop=False, **k):
        """A pipe along a path. r: one number, or one for every point of it."""
        P = np.asarray(path, float)
        n = s.k(sides, 4)
        # Round it is, however few sides it has.
        k["crease"] = max(k.get("crease", 38), min(88, 460 / n))
        t = unit(np.roll(P, -1, 0) - np.roll(P, 1, 0)) if loop else unit(np.gradient(P, axis=0))
        u = np.empty_like(P)
        a = np.cross(np.asarray(up, float), t[0])
        u[0] = unit(a if np.linalg.norm(a) > 1e-3 else np.cross((1.0, 0.2, 0.1), t[0]))
        for i in range(1, len(P)):
            u[i] = unit(u[i - 1] - t[i] * (u[i - 1] @ t[i]))
        v = np.cross(t, u)
        a = np.arange(n) / n * TAU
        rr = np.broadcast_to(np.asarray(r, float), (len(P),))
        ring = P[:, None] + rr[:, None, None] * (np.cos(a)[None, :, None] * u[:, None] + squash * np.sin(a)[None, :, None] * v[:, None])
        col = rgb(col)
        if col.ndim > 1:
            col = np.repeat(col[:, None], n, 1)
        wear = k.pop("wear", 0.0)
        s.grid(ring, col, wrap=(True, loop), caps=(caps and not loop,) * 2, wear=np.repeat(np.asarray(wear), n) if np.ndim(wear) else wear, **k)

    def lathe(s, prof, at, axis, col, sides=24, squash=(1, 1), open_=False, **k):
        """prof: (radius, how far along) from one end to the other. Turned about `axis` through `at`. open_: nothing closes its far end."""
        prof = np.asarray(prof, float)
        n = s.k(sides, 6)
        w = unit(axis)
        u = unit(np.cross((0, 1, 0) if abs(w[1]) < 0.9 else (0, 0, 1), w))
        v = np.cross(w, u)
        a = np.arange(n) / n * TAU
        ring = np.cos(a)[:, None] * u * squash[0] + np.sin(a)[:, None] * v * squash[1]
        P = np.asarray(at, float) + prof[:, None, :1] * ring[None] + prof[:, None, 1:] * w
        col = rgb(col)
        if col.ndim > 1:
            col = np.repeat(col[:, None], n, 1)
        s.grid(P, col, wrap=(True, False), caps=(prof[0, 0] > 1e-6, prof[-1, 0] > 1e-6 and not open_), **k)

    def box(s, at, size, col, M=None, bevel=0.0, **k):
        """A box with its edges taken off. M: its three axes as rows."""
        h = np.asarray(size, float) / 2
        b = min(bevel, h.min() * 0.9)
        M = np.eye(3) if M is None else np.asarray(M, float)
        if b <= 0 or not s.near:
            c = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float) * h
            F = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        else:
            # Three small faces at each corner: 24 points.
            c, F, id_ = [], [], {}
            for x in (-1, 1):
                for y in (-1, 1):
                    for z in (-1, 1):
                        for a in range(3):
                            q = np.array([x, y, z], float) * (h - b); q[a] = (x, y, z)[a] * h[a]
                            id_[x, y, z, a] = len(c); c.append(q)
            g = lambda x, y, z, a: id_[x, y, z, a]
            for e in (-1, 1):
                F += [[g(e, y, z, 0) for y, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))][::e], [g(x, e, z, 1) for x, z in ((-1, -1), (-1, 1), (1, 1), (1, -1))][::e], [g(x, y, e, 2) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))][::e]]
                for d in (-1, 1):
                    F += [[g(-1, e, d, 1), g(1, e, d, 1), g(1, e, d, 2), g(-1, e, d, 2)][::e * d], [g(e, -1, d, 2), g(e, 1, d, 2), g(e, 1, d, 0), g(e, -1, d, 0)][::e * d], [g(e, d, -1, 0), g(e, d, 1, 0), g(e, d, 1, 1), g(e, d, -1, 1)][::e * d]]
            for x in (-1, 1):
                for y in (-1, 1):
                    for z in (-1, 1):
                        t = [g(x, y, z, 0), g(x, y, z, 1), g(x, y, z, 2)][::x * y * z]
                        F.append([*t, t[2]])
            c = np.array(c)
        k.setdefault("crease", 30)
        s.add(np.asarray(at, float) + c @ M, F, col, **k)

    def stick(s, a, b, w, h, col, up=(0, 1, 0), **k):
        a, b = np.asarray(a, float), np.asarray(b, float)
        z = unit(b - a); x = unit(np.cross(up, z)); y = np.cross(z, x)
        s.box((a + b) / 2, (w, h, np.linalg.norm(b - a)), col, M=np.array([x, y, z]), **k)

    def bolt(s, at, axis, r=0.006, h=0.004, col=STEEL, **k):
        if s.near:
            s.lathe([(r, 0), (r * 0.94, h)], at, axis, col, sides=6, **{"rough": 0.35, "metal": 0.9, "wear": 0.35, "crease": 20, **k})

    def done(s):
        return np.concatenate(s.V), unit(np.concatenate(s.N)), np.concatenate(s.F), np.concatenate(s.C), np.concatenate(s.L), np.concatenate(s.K)


def line(P, n=6):
    """A smooth line through a few points."""
    n = max(2, round(n * 0.62)) if n > 2 else n
    P = np.asarray(P, float)
    t = np.r_[0, np.cumsum(np.maximum(1e-6, np.sqrt(np.linalg.norm(np.diff(P, axis=0), axis=1))))]
    return CubicSpline(t, P)(np.concatenate([np.linspace(a, b, n, endpoint=False) for a, b in zip(t, t[1:])] + [[t[-1]]]))


def turned(P, about, axis, a):
    P = np.asarray(P, float) - about
    w = unit(axis)
    return about + P * math.cos(a) + np.cross(w, P) * math.sin(a) + np.outer(P @ w, w) * (1 - math.cos(a))


CHROME = dict(rough=0.16, metal=1.0, wear=0.22)
PAINT = dict(rough=0.3, metal=0.0, wear=0.2, what=TINTED)
WHITE = dict(rough=0.34, metal=0.0, wear=0.2)
BLACK = dict(rough=0.42, metal=0.0, wear=0.3)
ALLOY = dict(rough=0.42, metal=0.85, wear=0.1)
SOFT = dict(rough=0.86, metal=0.0, wear=0.0)
X = np.array([1.0, 0, 0])


# ------------------------------------------------------------------ wheels --


def wheel(p, back):
    """About its own axle. The chain's wheel sits on the back one, on the left."""
    n = 36 if p.near else 16
    a = np.arange(n) / n * TAU
    # The tyre: blocks on the shoulders, worn in the middle, and a thin white line somebody still paints every spring.
    if p.near:
        ring = lambda q, x, d=0.0: np.stack([np.full(n, x), (q - d) * np.sin(a), (q - d) * np.cos(a)], -1)
        # Every other piece of the shoulder is cut away.
        cut = 0.0044 * (np.arange(n) % 2 == 0)
        half = [ring(0.219, 0.0175), ring(0.2375, 0.0310), ring(0.2465, 0.0314), ring(0.2655, 0.0232, cut), ring(0.2745, 0.0105, cut * 0.6)]
        for s in (-1, 1):
            skin = [q * [s, 1, 1] for q in half]
            p.grid(np.array(skin[:2]), RUBBER, wrap=(True, False), away=(-s, 0, 0), crease=70, rough=0.9)
            p.grid(np.array(skin[1:3]), "#e2dac6", wrap=(True, False), away=(-s, 0, 0), crease=70, rough=0.7)
            p.grid(np.array(skin[2:4]), RUBBER, wrap=(True, False), away=(-s, 0, 0), crease=30, rough=0.92)
        p.grid(np.array([half[3], half[4], half[4] * [-1, 1, 1], half[3] * [-1, 1, 1]]), "#35322e", wrap=(True, False), away=(0, 0, 0), crease=30, rough=0.95)
    else:
        prof = [(0.219, 0.018), (0.247, 0.0316), (0.268, 0.021), (0.275, 0.0), (0.268, -0.021), (0.247, -0.0316), (0.219, -0.018)]
        P = np.array([np.stack([np.full(n, x), q * np.sin(a), q * np.cos(a)], -1) for q, x in prof])
        p.grid(P, RUBBER, wrap=(True, False), rough=0.9, crease=70)
    # The rim, and the holes in it full of rust.
    m = 32 if p.near else 14
    b = np.arange(m) / m * TAU
    rim = np.array([(0.2245, 0.0205), (0.2190, 0.0228), (0.2110, 0.0165), (0.2065, 0.0)] if p.near else [(0.2240, 0.0215), (0.2065, 0.0)])
    rim = np.concatenate([rim, [(r, -x) for r, x in rim[:-1][::-1]]])
    P = np.stack([np.repeat(rim[:, 1:], m, 1), rim[:, :1] * np.sin(b), rim[:, :1] * np.cos(b)], -1)
    p.grid(P[:, ::-1], STEEL, wrap=(True, False), rough=0.17, metal=1.0, wear=np.repeat(0.24 + 0.24 * (rim[:, 0] < 0.21), m), crease=70)
    # Hub, drum, spokes.
    if p.near:
        hub = [(0.012, -0.052), (0.013, -0.039), (0.035, -0.036), (0.022, -0.026), (0.022, 0.006), (0.061, 0.010), (0.0585, 0.017), (0.0625, 0.022), (0.060, 0.034), (0.050, 0.039), (0.013, 0.040), (0.012, 0.052)]
        hub = np.array(hub) * [1, -1 if back else 1]
        p.lathe(hub[::-1] if back else hub, (0, 0, 0), X, ALU, sides=22, crease=34, **{**ALLOY, "wear": 0.16})
        for i in range(36):
            side = 1 if i % 2 else -1
            turn = 1 if i % 4 < 2 else -1
            g = (i + 0.5) / 36 * TAU
            h = g + turn * 0.98
            rr = 0.058 if (side > 0) != back else 0.033
            p.tube([(side * 0.027, rr * math.sin(h), rr * math.cos(h)), (side * 0.004, 0.2085 * math.sin(g), 0.2085 * math.cos(g))], 0.0018, "#c9c8c1", sides=3, caps=False, rough=0.28, metal=0.9, wear=0.36)
    else:
        p.lathe([(0.0, -0.045), (0.05, -0.035), (0.05, 0.035), (0.0, 0.045)], (0, 0, 0), X, ALU, sides=18, **ALLOY)
        for i in range(9):
            g = i / 9 * TAU
            d, e = np.array([0, math.sin(g), math.cos(g)]), np.array([0, math.cos(g), -math.sin(g)])
            q = [d * 0.05 - e * 0.004, d * 0.05 + e * 0.004, d * 0.208 + e * 0.004, d * 0.208 - e * 0.004]
            p.add(q + [v for v in q], [(0, 1, 2, 3), (7, 6, 5, 4)], "#a9a8a2", rough=0.4, metal=0.8)
    if back and p.near:
        # The chain's wheel.
        t = 15
        b = np.arange(t * 2) / (t * 2) * TAU
        r = np.where(np.arange(t * 2) % 2, 0.0735, 0.068)
        ring = lambda q, x: np.stack([np.full(t * 2, x), q * np.sin(b), q * np.cos(b)], -1)
        p.grid([ring(np.full(t * 2, 0.040), 0.0445), ring(r, 0.0445), ring(r, 0.048), ring(np.full(t * 2, 0.040), 0.048)], "#77756f", wrap=(True, False), rough=0.45, metal=0.8, wear=0.5, crease=20)


# -------------------------------------------------------------------- fork --


def guard(p, zc, a0, a1, wide, deep, r=0.312, stripe=True, flare=0.0):
    """A mudguard round an axle at zc: rolled edges, a ridge, and a stripe of cream. Angles from straight ahead, upwards."""
    m, n = 19 if p.near else 8, 9 if p.near else 5
    a = np.linspace(a0, a1, m)
    u = np.linspace(-1, 1, n)
    # Across: flat on top with a ridge, round over the shoulder, straight down the side.
    s = np.abs(u)
    x = np.sign(u) * wide * np.clip(np.sin(np.minimum(s / 0.72, 1) * math.pi / 2), 0, 1)
    down = deep * S(s, 0.30, 1.0) ** 0.9 - 0.004 * np.exp(-(s / 0.10) ** 2)
    ends = 1 - 0.6 * np.clip(1 - np.minimum(a - a0, a1 - a) / 0.22, 0, 1) ** 2
    rr = r - down[None] * ends[:, None] + flare * S(a, a1 - 0.7, a1)[:, None]
    P = np.stack([np.repeat(x[None], m, 0) * (0.86 + 0.14 * ends[:, None]), R + rr * np.sin(a)[:, None], zc + rr * np.cos(a)[:, None]], -1)
    p.grid(P if p.near else P[:, ::-1], TINT, both=0.0 if p.near else 0.004, crease=70, **{**PAINT, "wear": np.repeat(0.2 + 0.22 * S(np.abs(np.linspace(-1, 1, m)), 0.7, 1.0), n)})
    if p.near:
        q = P[::3] if (m - 1) % 3 == 0 else P
        p.grid((q - np.stack([np.zeros(len(q)), np.sin(a[::3]), np.cos(a[::3])], 1)[:, None] * 0.0024)[:, ::-2], "#4a4038", crease=70, rough=0.8)
        for e in (0, -1):
            p.tube(P[::2, e], 0.0036, TINT, sides=3, crease=130, **PAINT)
    if stripe:
        # Cream down the middle, by a steady hand.
        out = np.stack([np.zeros(m), np.sin(a), np.cos(a)], 1)
        mid = P[:, n // 2]
        Q = np.stack([mid + out * h + X * x for x, h in ((-0.0155, -0.0004), (0.0, 0.0012), (0.0155, -0.0004))], 1)
        p.grid(Q[1:-1], CREAM, away=(0, R, zc), crease=70, keep=True, **WHITE)
    return P


def fork(p):
    ends = lambda s: HEAD + AX * s
    for s in (-1, 1):
        blade = line([(s * 0.050, 0.735, 0.405), (s * 0.057, 0.60, 0.462), (s * 0.063, 0.46, 0.512), (s * 0.066, 0.355, 0.520), (s * 0.066, 0.300, 0.500)], 4 if p.near else 2)
        t = np.linspace(0, 1, len(blade))
        p.tube(blade, 0.024 - 0.007 * t, TINT, sides=11, squash=0.62, up=(0, 0, 1), crease=60, **{**PAINT, "wear": 0.22 + 0.2 * t})
        # The short arm it is sprung on, and the spring in its sleeve.
        p.stick((s * 0.072, 0.302, 0.492), (s * 0.072, 0.275, 0.592), 0.014, 0.030, ALU, bevel=0.004, **ALLOY)
        if p.near:
            p.tube([(s * 0.073, 0.292, 0.548), (s * 0.068, 0.350, 0.552)], 0.0065, STEEL, sides=8, **CHROME)
            p.tube([(s * 0.069, 0.340, 0.5517), (s * 0.063, 0.432, 0.545)], [0.0145, 0.0135], TINT, sides=10, **PAINT)
            for at in ((s * 0.080, 0.302, 0.497), (s * 0.080, 0.275, 0.58), (s * 0.0725, 0.425, 0.546)):
                p.bolt(at, (s, 0, 0), 0.0075, 0.007)
    p.tube([(-0.085, R, ZF), (0.085, R, ZF)], 0.007, STEEL, sides=8, **CHROME)
    # Between the blades: a yoke over the wheel; and the stem.
    p.box((0, 0.665, 0.434), (0.112, 0.05, 0.05), TINT, M=[X, AX, np.cross(X, AX)], bevel=0.012, **PAINT)
    p.tube([ends(-0.03), ends(0.095)], 0.024, TINT, sides=12, **PAINT)
    p.tube(line([ends(0.075), ends(0.110), (0, 0.868, 0.388), (0, 0.900, 0.410)], 3 if p.near else 1), np.linspace(0.0285, 0.0440, 7 if p.near else 4), TINT, sides=14, **PAINT)
    P = guard(p, ZF, 0.30, 3.18, 0.052, 0.052, flare=0.004)
    if p.near:
        # Stays of the mudguard, the brake's arm and its cable.
        for s in (-1, 1):
            p.tube(line([(s * 0.078, R + 0.004, ZF - 0.004), (s * 0.066, 0.36, 0.42), (s * 0.0535, 0.425, 0.318)], 4), 0.0028, STEEL, sides=4, **CHROME)
        p.stick((-0.060, 0.275, 0.585), (-0.062, 0.325, 0.615), 0.005, 0.012, ALU, up=X, bevel=0.0015, **ALLOY)
        p.tube(line([(-0.064, 0.325, 0.614), (-0.090, 0.45, 0.60), (-0.094, 0.62, 0.52), (-0.075, 0.76, 0.45), (-0.05, 0.83, 0.42)], 7), 0.0032, INK, sides=4, **BLACK)
        # A mudflap that was once a boot.
        q = P[-1]
        m = len(q)
        flap = np.stack([q[2:-2], q[2:-2] + [0, -0.035, -0.004], q[2:-2] * [1.06, 1, 1] + [0, -0.075, -0.016]])
        flap[..., 1] = np.minimum(flap[..., 1], q[m // 2][1] + 0.012 - np.array([0, 0.035, 0.075])[:, None])
        p.grid(flap, "#2d2a28", both=0.003, flip=True, **SOFT)
        herring(p, (0, R + 0.3195 * math.sin(1.05), ZF + 0.3195 * math.cos(1.05)), 1.05)
    lamp(p)
    bars(p)


def herring(p, at, a):
    """What other makes have a lady or a leaping cat for."""
    t = np.linspace(0, 1, 12)
    h = 0.0125 * np.sin(math.pi * np.clip(t * 1.08, 0, 1) ** 0.72) * (1 - 0.25 * t) + 0.0016
    up, on = np.array([0, math.sin(a), math.cos(a)]), np.array([0, -math.cos(a), math.sin(a)])
    c = np.asarray(at) + up * 0.018
    along = [c + on * (0.044 - 0.088 * u) + up * (0.012 * math.sin(u * 3.0 + 0.2)) for u in t]
    ring = np.arange(10) / 10 * TAU
    P = np.array([q + np.outer(np.cos(ring) * r * 0.42, X) + np.outer(np.sin(ring) * r, up) for q, r in zip(along, h)])
    p.grid(P[::-1], STEEL, wrap=(True, False), caps=(True, True), crease=70, **{**CHROME, "wear": 0.1})
    e = along[-1]
    for s in (1, -1):
        p.add([e + on * 0.006, e - on * 0.022 + up * 0.016 * s, e - on * 0.012 + up * 0.002 * s, e + X * 0.002, e - X * 0.002], [(0, 1, 2, 3), (0, 4, 2, 1)] if s > 0 else [(0, 3, 2, 1), (0, 1, 2, 4)], STEEL, **CHROME)
    p.add([along[5] + up * 0.010 + on * 0.008, along[6] + up * 0.021, along[7] + up * 0.009, along[6] + X * 0.0015 + up * 0.01, along[6] - X * 0.0015 + up * 0.01], [(0, 3, 2, 1), (0, 1, 2, 4)], STEEL, **CHROME)
    p.tube([np.asarray(at) - up * 0.004, c - up * 0.008], 0.004, STEEL, sides=6, **CHROME)


def lamp(p):
    """The lamp in its pod, the clock in the top of it, the key in its side."""
    n = p.k(24, 9)
    a = np.arange(n) / n * TAU
    # From behind the bars to the ring in front: a drop, lying.
    rows = [(0.345, 0.905, 0.020, 0.018), (0.352, 0.905, 0.040, 0.032), (0.372, 0.902, 0.056, 0.046), (0.405, 0.893, 0.070, 0.060), (0.44, 0.880, 0.080, 0.074), (0.475, 0.868, 0.086, 0.084), (0.497, 0.862, 0.088, 0.088)]
    if not p.near:
        rows = [rows[1], rows[3], rows[6]]
    P = [np.stack([w * np.cos(a), y + h * np.sin(a), np.full(n, z)], -1) for z, y, w, h in rows]
    p.grid(P, TINT, wrap=(True, False), caps=(True, False), crease=60, **PAINT)
    c = np.array(LAMP)
    ahead = unit((0, -0.045, 1))
    p.lathe([(0.0880, -0.004), (0.0925, 0.000), (0.0935, 0.008), (0.0895, 0.015), (0.0815, 0.017), (0.0790, 0.012)], c, ahead, STEEL, sides=30, open_=True, crease=60, **{**CHROME, "wear": 0.12})
    # The glass: ground in upright ribs; a peak over it.
    if p.near:
        m, k = 5, 26
        r = 0.0795 * np.cos(np.linspace(0, 1, m) * math.pi / 2)
        b = np.arange(k) / k * TAU
        Q = np.array([[c + np.array([q * math.cos(t), q * math.sin(t), 0]) + ahead * (0.013 + 0.016 * (1 - (q / 0.0795) ** 2)) for t in b] for q in r])
        p.grid(Q, "#f7f0dc", wrap=(True, False), rough=0.07, metal=0.0, what=HEADLIGHT, crease=70)
        t = np.linspace(0.35, math.pi - 0.35, 10)
        peak = np.array([[c + np.array([0.0945 * math.cos(q), 0.0945 * math.sin(q), 0]) + ahead * d + (0, -0.010 * d / 0.05, 0) for q in t] for d in (0.004, 0.022, 0.024 + 0.022)])
        peak[2, :, 2] -= 0.030 * np.abs(np.linspace(-1, 1, 10)) ** 2
        p.grid(peak[:, ::-1], STEEL, both=0.0014, crease=70, **CHROME)
    else:
        p.lathe([(0.080, 0.014), (0.0, 0.028)], c, ahead, "#f7f0dc", sides=30, rough=0.07, what=HEADLIGHT)
    if not p.near:
        return
    # The clock: it goes to sixty, the moped to forty-five.
    at, up = np.array([0, 0.9585, 0.398]), unit((0, 1, -0.50))
    p.lathe([(0.041, -0.026), (0.040, -0.004), (0.039, 0.0), (0.0395, 0.004), (0.036, 0.0065), (0.0335, 0.004)], at, up, STEEL, sides=24, open_=True, crease=60, **CHROME)
    p.lathe([(0.0335, 0.003), (0.0, 0.003)], at, up, "#f1ead6", sides=24, rough=0.5, what=DIAL)
    e1, e2 = X, np.cross(up, X)
    put = lambda q, r, h: at + up * h + (e1 * math.cos(q) + e2 * math.sin(q)) * r
    for i in range(13):
        q = math.radians(-215 + 250 * i / 12) + math.pi
        r0, w = (0.0215, 0.0011) if i % 2 == 0 else (0.0245, 0.0007)
        side = (e1 * -math.sin(q) + e2 * math.cos(q)) * w
        p.add([put(q, r0, 0.0036) - side, put(q, r0, 0.0036) + side, put(q, 0.029, 0.0036) + side, put(q, 0.029, 0.0036) - side], [(3, 2, 1, 0)], "#2a2c2d", rough=0.6, what=DIAL)
    q = math.radians(-215) + math.pi
    side = (e1 * -math.sin(q) + e2 * math.cos(q)) * 0.0012
    p.add([put(q, -0.006, 0.0044) - side, put(q, -0.006, 0.0044) + side, put(q, 0.0245, 0.0044)], [(2, 1, 0, 0)], "#d8472f", rough=0.5, what=DIAL)
    p.lathe([(0.0035, 0.003), (0.003, 0.0065), (0.0, 0.0068)], at, up, INK, sides=8, **BLACK)
    # The key, always in it, on a cork: it floats, in case.
    k = np.array([-0.058, 0.922, 0.390])
    d = unit((-0.75, 0.55, -0.35))
    p.lathe([(0.0095, -0.004), (0.0095, 0.003), (0.006, 0.0045)], k, d, STEEL, sides=12, **CHROME)
    p.stick(k + d * 0.003, k + d * 0.016, 0.0016, 0.006, STEEL, up=(0, 1, 0.2), **CHROME)
    p.lathe([(0.0085, -0.0009), (0.0085, 0.0009)], k + d * 0.022, np.cross(d, (0, 1, 0)), "#caa94f", sides=12, rough=0.35, metal=0.9, wear=0.2)
    p.tube(line([k + d * 0.026, k + d * 0.034 + (0, -0.012, 0), k + d * 0.036 + (0, -0.038, 0.002)], 5), 0.0012, CREAM, sides=4, **SOFT)
    p.lathe([(0.0, -0.016), (0.009, -0.0155), (0.0125, -0.010), (0.0128, 0.008), (0.010, 0.014), (0.0, 0.015)], k + d * 0.036 + (0, -0.054, 0.002), (0.1, 1, 0.1), "#c9955c", sides=12, crease=60, **SOFT)
    p.lathe([(0.0130, -0.002), (0.0131, 0.003)], k + d * 0.036 + (0, -0.052, 0.002), (0.1, 1, 0.1), CORAL, sides=12, **SOFT)


def bars(p):
    g0 = np.array(GRIP)
    out = unit((0.80, -0.045, -0.60))
    for s in (-1, 1):
        f = np.array([s, 1, 1])
        a, b = g0 - out * 0.062, g0 + out * 0.062
        way = line([(0.035, 0.935, 0.392), (0.085, 0.960, 0.390), (0.150, 0.995, 0.372), (0.208, 1.010, 0.326), tuple(a - out * 0.012), tuple(b)], 5 if p.near else 1)
        p.tube(way * f, 0.0112, STEEL, sides=10, crease=60, **CHROME)
        if p.near:
            # Rubber with rings in it, one end worn smooth by the same hand for fifty years.
            t = np.linspace(0, 1, 19)
            r = 0.0168 + 0.0012 * np.cos(t * TAU * 9) + 0.005 * np.exp(-((t - 0.02) / 0.03) ** 2) + 0.0014 * S(t, 0.93, 1.0)
            p.tube((a + (b - a) * t[:, None]) * f, r, "#2a2725", sides=10, crease=50, **SOFT)
            # The lever, its clamp, and a cable that takes the long way.
            c = np.array([0.213, 1.004, 0.333])
            p.tube(np.array([c - (0.014, 0, -0.013), c + (0.014, 0, -0.013)]) * f, 0.0155, ALU, sides=12, **ALLOY)
            lever = line([c + (-0.002, -0.003, 0.010), c + (0.022, -0.006, 0.026), c + (0.080, -0.014, -0.006), c + (0.140, -0.020, -0.058)], 5)
            p.tube(lever * f, np.interp(np.linspace(0, 1, len(lever)), [0, 0.2, 0.9, 0.95, 1], [0.0070, 0.0058, 0.0048, 0.0075, 0.0062]), STEEL, sides=8, squash=0.7, up=(0, 1, 0), crease=60, **CHROME)
            p.tube(line([c + (0.006, 0, 0.020), c + (-0.040, 0.004, 0.075), c + (-0.120, -0.030, 0.095), (0.055, 0.935, 0.465), (0.045, 0.895, 0.455)], 6) * f, 0.0030, INK, sides=3, **BLACK)
            # Mirrors: the left one is what it came with, the right one is from something else.
            foot, top = c + (-0.018, 0.012, 0.0), np.array([0.335, 1.196, 0.318]) if s > 0 else np.array([0.318, 1.176, 0.322])
            stalk = line([foot, foot + (0.004, 0.055, 0.004), top + (-0.052, -0.045, 0.002), top + (0, -0.002, 0.008)], 5)
            p.tube(stalk * f, 0.0043, STEEL if s > 0 else INK, sides=5, **(CHROME if s > 0 else BLACK))
            look = unit((-0.16 * s, -0.03, -1))
            m, rr = top * f + (0, 0, 0.012), 0.054 if s > 0 else 0.047
            sq = (1, 1) if s > 0 else (1.22, 0.86)
            p.lathe([(0.012, -0.020), (rr * 0.62, -0.0165), (rr * 0.93, -0.006), (rr, 0.0), (rr * 0.985, 0.003), (rr * 0.95, 0.002)], m, look, STEEL if s > 0 else INK, sides=20, squash=sq, open_=True, crease=60, **(CHROME if s > 0 else BLACK))
            p.lathe([(rr * 0.95, 0.0012), (0.0, 0.0018)], m, look, "#dfe6e8", sides=22, squash=sq, rough=0.03, metal=1.0)
        else:
            p.tube(np.array([a, b]) * f, 0.018, "#2a2725", sides=12, **SOFT)
            top = np.array([0.335, 1.196, 0.318])
            p.tube(np.array([(0.2, 1.012, 0.333), top]) * f, 0.005, STEEL, sides=8, **CHROME)
            p.lathe([(0.05, -0.012), (0.052, 0.0)], top * f, (0, 0, -1), "#aab2b4", sides=20, rough=0.1, metal=1.0)
    if p.near:
        # A bell: two notes, both of them polite.
        p.lathe([(0.0215, 0.0), (0.0225, 0.004), (0.019, 0.012), (0.009, 0.018), (0.0, 0.0195)], (0.118, 0.992, 0.383), (0.05, 1, -0.3), STEEL, sides=16, crease=60, **CHROME)


# -------------------------------------------------------------------- body --

# The beam that is the frame and the tank in one: height, z, half its width, half its height.
BEAM = np.array([(0.672, 0.372, 0.036, 0.046), (0.640, 0.322, 0.046, 0.054), (0.578, 0.225, 0.060, 0.066), (0.512, 0.105, 0.071, 0.075), (0.464, -0.02, 0.075, 0.076), (0.446, -0.14, 0.070, 0.068), (0.462, -0.26, 0.056, 0.052), (0.500, -0.35, 0.040, 0.036)])


def beam_at(t):
    k = np.linspace(0, 1, len(BEAM))
    return CubicSpline(k, BEAM)(t)


def superloop(n, e):
    a = np.arange(n) / n * TAU
    q = (np.abs(np.cos(a)) ** e + np.abs(np.sin(a)) ** e) ** (-1 / e)
    return np.cos(a) * q, np.sin(a) * q


def beam(p):
    m, n = 18 if p.near else 6, 20 if p.near else 8
    t = np.linspace(0, 1, m)
    B = beam_at(t)
    d = unit(np.gradient(B[:, :2], axis=0))
    cx, cy = superloop(n, 2.7)
    # `up` is across the line in the machine's middle plane.
    P = np.array([np.stack([w * cx, y + h * cy * (-dz), z + h * cy * dy], -1) for (y, z, w, h), (dy, dz) in zip(B, d)])
    p.grid(P[:, ::-1], TINT, wrap=(True, False), caps=(True, True), crease=60, keep=True, **PAINT)

    def on(tt, up, side=1, off=0.0):
        """A place on its side: how far along, how far up (-1..1)."""
        (y, z, w, h), e = beam_at(tt), 2.7
        a, b = beam_at(min(1, tt + 0.01))[:2], beam_at(max(0, tt - 0.01))[:2]
        dy, dz = unit(a - b)
        x = w * (1 - abs(up) ** e) ** (1 / e) + off
        return np.array([side * x, y + h * up * -dz, z + h * up * dy])
    if not p.near:
        return on
    for s in (-1, 1):
        # A cream spear along the tank with a fine line round it, and the maker's name.
        tt = np.linspace(0.16, 0.80, 16)
        hi, lo = 0.34 * np.sin(math.pi * (tt - 0.16) / 0.64) ** 0.5, -0.34 * np.sin(math.pi * (tt - 0.16) / 0.64) ** 0.5
        Q = np.array([[on(a, b, s, 0.0013) for b in np.linspace(q, r, 4)] for a, q, r in zip(tt, lo, hi)])
        p.grid(Q, CREAM, face=(s, 0, 0), crease=70, keep=True, **WHITE)
        for row in (0, -1):
            ribbon(p, Q[:, row] + [s * 0.0007, 0, 0], 0.0019, (s, 0, 0), STEEL, **CHROME)
        name(p, lambda u, v: on(0.285 + 0.35 * u if s > 0 else 0.635 - 0.35 * u, -0.02 + v * 0.36, s, 0.0030), 0.0021, s)
    # The cap of the tank, where it is highest over the engine.
    y, z, w, h = beam_at(0.40)
    dy, dz = unit(beam_at(0.41)[:2] - beam_at(0.39)[:2])
    up = np.array([0, -dz, dy])
    at = np.array([0, y, z]) + up * h
    p.lathe([(0.030, -0.004), (0.030, 0.006), (0.027, 0.013), (0.020, 0.0165), (0.0, 0.0175)], at, up, STEEL, sides=22, crease=40, **CHROME)
    for i in range(12):
        q = i / 12 * TAU
        e = np.array([math.cos(q), 0, 0]) + np.cross(up, X) * math.sin(q)
        p.stick(at + e * 0.030 - up * 0.001, at + e * 0.0295 + up * 0.0075, 0.005, 0.004, STEEL, up=e, **CHROME)
    return on


# As a pen would write it: the big letter, then all the rest without lifting it, then the k's leg, the bar of the t and the dot.
SCRIPT = [
    [(0.56, 0.86), (0.42, 1.0), (0.21, 0.93), (0.16, 0.74), (0.31, 0.55), (0.45, 0.34), (0.37, 0.09), (0.15, 0.01), (-0.03, 0.17)],
    [(1.02, 0.40), (0.88, 0.52), (0.71, 0.40), (0.67, 0.15), (0.80, 0.0), (0.96, 0.14), (1.04, 0.48), (1.04, 0.10), (1.13, 0.01), (1.25, 0.15), (1.41, 0.60), (1.43, 0.94), (1.34, 1.0), (1.28, 0.72), (1.30, 0.12), (1.40, 0.0), (1.52, 0.14), (1.65, 0.52), (1.70, 0.92), (1.66, 0.52), (1.66, 0.09), (1.76, 0.0), (1.87, 0.16), (1.96, 0.50), (2.02, 0.14), (2.09, 0.01), (2.20, 0.20), (2.27, 0.52), (2.37, 0.44), (2.49, 0.50), (2.49, 0.10), (2.58, 0.0), (2.70, 0.14), (2.86, 0.60), (2.89, 0.94), (2.80, 1.0), (2.75, 0.72), (2.75, 0.0)],
    [(2.76, 0.24), (2.93, 0.50), (3.02, 0.41), (2.92, 0.28), (2.82, 0.27), (2.93, 0.09), (3.05, 0.0), (3.22, 0.13)],
    [(1.51, 0.60), (1.84, 0.66)],
    [(2.505, 0.70), (2.52, 0.745)],
]


def ribbon(p, P, r, face, col, **k):
    """A flat stroke along a line on something, half as wide as r says (one number or one for every point)."""
    P = np.asarray(P, float)
    t = unit(np.gradient(P, axis=0))
    side = unit(np.cross(np.asarray(face, float), t)) * np.broadcast_to(np.asarray(r, float), (len(P),))[:, None]
    p.grid(np.stack([P - side, P + side], 1), col, face=face, **{"crease": 80, "rough": 0.3, "keep": True, **k})


def name(p, put, r, s):
    """The maker's name, as somebody wrote it once and had cast. put(u, v): u 0..1 along it, v about -1..1. Down it is broader than up, as with a pen."""
    for q in SCRIPT:
        q = np.array(q, float)
        w = line(q, 4) if len(q) > 2 else q
        d = unit(np.gradient(w, axis=0))
        ribbon(p, [put(x / 3.2, (y - 0.5) * 1.9) for x, y in w], r * (0.72 + 0.62 * np.clip(np.abs(d[:, 1]) - 0.25 * d[:, 0], 0, 1)), (s, 0, 0), "#173a47")


LETTERS = {
    "S": [[(1, 0.85), (0.7, 1), (0.3, 1), (0, 0.8), (0.1, 0.6), (0.9, 0.4), (1, 0.2), (0.7, 0), (0.3, 0), (0, 0.15)]], "A": [[(0, 0), (0.5, 1), (1, 0)], [(0.2, 0.36), (0.8, 0.36)]], "L": [[(0, 1), (0, 0), (0.9, 0)]], "T": [[(0, 1), (1, 1)], [(0.5, 1), (0.5, 0)]],
    "V": [[(0, 1), (0.5, 0), (1, 1)]], "I": [[(0.5, 0), (0.5, 1)]], "K": [[(0, 0), (0, 1)], [(0.95, 1), (0.05, 0.45), (1, 0)]], "2": [[(0, 0.8), (0.25, 1), (0.75, 1), (1, 0.75), (0, 0), (1, 0)]], "1": [[(0.2, 0.8), (0.55, 1), (0.55, 0)]], "4": [[(0.75, 0), (0.75, 1), (0, 0.3), (1, 0.3)]],
    "5": [[(0.95, 1), (0.1, 1), (0.05, 0.55), (0.6, 0.6), (1, 0.32), (0.65, 0), (0.05, 0.08)]], "0": [[(0.5, 1), (0.9, 0.85), (0.95, 0.5), (0.9, 0.15), (0.5, 0), (0.1, 0.15), (0.05, 0.5), (0.1, 0.85), (0.5, 1)]], "7": [[(0, 1), (1, 1), (0.35, 0)]],
}


def words(p, text, at, along, up, high, thick, col, gap=0.32, wide=0.62, **k):
    """Letters of flat strokes on a flat thing, centred."""
    along, up = unit(along), unit(up)
    out = np.cross(along, up)
    w = high * wide
    x = -(len(text) * w + (len(text) - 1) * w * gap) / 2
    for c in text:
        for q in LETTERS.get(c, []):
            q = np.array(q, float) * [w, high]
            for a, b in zip(q, q[1:]):
                a, b = (np.asarray(at) + along * (x + v[0]) + up * (v[1] - high / 2) + out * 0.0006 for v in (a, b))
                d = unit(b - a)
                e = np.cross(out, d) * thick / 2
                a, b = a - d * thick * 0.4, b + d * thick * 0.4
                p.add([a - e, b - e, b + e, a + e], [(0, 1, 2, 3)], col, **{"rough": 0.6, "keep": True, **k})
        x += w * (1 + gap)


def shield(p):
    """What keeps the road off his trousers. Double curved, cream, and mended."""
    m, n = 13 if p.near else 6, 17 if p.near else 7
    v, u = np.linspace(0, 1, m), np.linspace(-1, 1, n)
    k = [0, 0.18, 0.42, 0.68, 0.88, 1.0]
    half = PchipInterpolator(k, [0.150, 0.196, 0.224, 0.208, 0.150, 0.082])
    high = PchipInterpolator(k, [0.236, 0.300, 0.420, 0.560, 0.680, 0.742])
    mid = PchipInterpolator(k, [0.176, 0.218, 0.246, 0.302, 0.356, 0.374])

    def at(a, b, off=0.0):
        """a: across -1..1, b: up 0..1, off: out of its front."""
        f = lambda a, b: np.array([a * half(b), high(b) - 0.022 * abs(a) ** 3 * (b - 0.4), mid(b) - (0.085 - 0.03 * b) * abs(a) ** 2.0 - 0.012 * math.exp(-((abs(a) - 0.55) / 0.18) ** 2) * S(b, 0.1, 0.3) * S(-b, -0.9, -0.6)])
        q = f(a, b)
        if off:
            q = q + off * unit(np.cross(f(min(1, a + 0.01), b) - f(max(-1, a - 0.01), b), f(a, min(1, b + 0.01)) - f(a, max(0, b - 0.01))))
        return q
    P = np.array([[at(a, b) for a in u] for b in v])
    worn = 0.14 + 0.30 * np.maximum(S(np.abs(u), 0.86, 1.0)[None], S(-v, -0.16, 0.0)[:, None])
    p.grid(P, CREAM, both=0.0 if p.near else 0.0035, crease=70, keep=True, **{**WHITE, "wear": worn.ravel()})
    if p.near:
        p.grid(P[::2, ::2][:, ::-1] - [0, 0, 0.0035], CREAM, crease=70, **WHITE)
    if not p.near:
        return
    rim = np.concatenate([P[0], P[1:, -1], P[-1][::-1][1:], P[1:-1, 0][::-1]])
    p.tube(rim, 0.0044, "#e3d9c0", sides=4, loop=True, crease=100, **WHITE)
    # A wave along the bottom, painted by hand: three lines that do not quite agree.
    for i, c in enumerate((SEA, "#6fb7b2", CORAL)):
        for s in (-1, 1):
            aa = np.linspace(0.20, 0.93, 17)
            w = lambda a, e: 0.285 + 0.034 * i + (0.030 - 0.006 * i) * math.sin(a * 13.5 + i * 0.5 + (0.3 if s > 0 else 0)) + e * (0.0085 + 0.003 * math.sin(a * 5 + i)) * min(1, (0.95 - a) * 9) * min(1, (a - 0.17) * 9)
            Q = np.array([[at(s * a, w(a, e), 0.0009) for e in (-1, 1)] for a in aa])
            p.grid(Q, c, face=(0, 0, 1), crease=70, keep=True, rough=0.45, wear=0.34)
    # The patch: tin, seven rivets.
    q = np.array([[at(-0.80 + 0.34 * a, 0.10 + 0.13 * b, 0.0022) for a in np.linspace(0, 1, 5)] for b in np.linspace(0, 1, 4)])
    p.grid(q, "#c3c4be", face=(0, 0, 1), crease=70, rough=0.5, metal=0.85, wear=0.3)
    for a, b in ((0.06, 0.1), (0.5, 0.08), (0.94, 0.1), (0.06, 0.9), (0.5, 0.92), (0.94, 0.9), (0.94, 0.5)):
        o, o2 = at(-0.80 + 0.34 * a, 0.10 + 0.13 * b, 0.002), at(-0.80 + 0.34 * a, 0.10 + 0.13 * b, 0.02)
        p.lathe([(0.0042, 0), (0.0036, 0.0018), (0.0, 0.0028)], o, o2 - o, "#d5d5cf", sides=7, crease=60, rough=0.4, metal=0.85)
    for a, b in ((0.42, 0.90), (-0.42, 0.90), (0.72, 0.42), (-0.72, 0.42), (0.55, 0.05), (-0.55, 0.05)):
        o, o2 = at(a, b, 0.0), at(a, b, 0.02)
        p.bolt(o, o2 - o, 0.0058, 0.004)
    # The badge: a wave in enamel.
    c, o = at(0, 0.93, 0.034), unit((0, 0.38, 1))
    p.lathe([(0.018, -0.03), (0.0285, -0.004), (0.0295, 0.001), (0.0270, 0.003)], c, o, STEEL, sides=24, open_=True, crease=50, **CHROME)
    p.lathe([(0.0270, 0.0022), (0.0, 0.0040)], c, o, "#1f5f77", sides=24, rough=0.12)
    e2 = np.cross(o, X)
    for j, col in enumerate((CREAM, CREAM)):
        w = np.array([c + o * 0.0046 + X * x + e2 * (0.0062 * math.sin(x * 260 + j * 0.6) + 0.004 - 0.011 * j) for x in np.linspace(-0.0195 + 0.002 * j, 0.0195 - 0.002 * j, 17)])
        p.tube(w, 0.0015, col, sides=4, rough=0.2)


def seat(p):
    """Room for two who like each other. Mended with tape."""
    m, n = 21 if p.near else 7, 15 if p.near else 7
    t = np.linspace(0, 1, m)
    z = 0.045 - 0.585 * t
    top = PchipInterpolator([0, 0.08, 0.30, 0.42, 0.62, 0.84, 1.0], [0.708, 0.745, 0.7655, 0.7660, 0.779, 0.800, 0.779])(t)
    half = PchipInterpolator([0, 0.07, 0.30, 0.62, 0.90, 1.0], [0.060, 0.096, 0.134, 0.150, 0.146, 0.120])(t)
    base = PchipInterpolator([0, 0.3, 1.0], [0.660, 0.672, 0.700])(t)
    rows = []
    a = np.linspace(0, math.pi, n)
    for i in range(m):
        cx = np.sign(np.cos(a)) * np.abs(np.cos(a)) ** 0.42
        sy = np.sin(a) ** 0.62
        # Buttons and seams pull it down in rows.
        sink = 0.0045 * (1 - np.abs(cx) ** 4) * (0.5 + 0.5 * math.cos(t[i] * TAU * 5.0)) ** 6 if p.near and 0.12 < t[i] < 0.92 else 0
        rows.append(np.stack([half[i] * cx * (1 + 0.035 * sy), base[i] + (top[i] - base[i]) * sy - sink * sy - 0.010 * np.abs(cx) ** 3 * sy, np.full(n, z[i])], -1))
    P = np.array(rows)
    col = np.repeat(rgb(BROWN)[None], m * n, 0) * (0.94 + 0.10 * noise(P.reshape(-1, 3) * 28, 3))[:, None]
    # Where one sits it is lighter.
    col = col * (1 + 0.22 * np.exp(-((P[..., 2].ravel() + 0.2) / 0.13) ** 2) * S(P[..., 1].ravel(), 0.745, 0.768))[:, None]
    p.grid(P[:, ::-1], np.clip(col, 0, 1), caps=(True, True), crease=62, rough=0.46, wear=0.0)
    p.grid(np.stack([P[:, 0] * [0.93, 1, 1], P[:, -1] * [0.93, 1, 1]], 1), INK, **BLACK)
    if not p.near:
        return
    for s in (0, -1):
        # Piping, and a strip of chrome under it.
        q = P[:, 2 if s == 0 else -3] + 0
        p.tube(q[1:], 0.0032, CREAM, sides=3, crease=130, **SOFT)
        p.tube(P[1:, s] + [0, 0.004, 0], 0.0050, STEEL, sides=4, crease=100, **CHROME)
    p.tube(line([P[0, 0], P[0, 0] * [0.6, 1, 1] + [0, 0.004, 0.016], P[0, n // 2] * [1, 0, 1] + [0, P[0, 0, 1] + 0.004, 0.022], P[0, -1] * [0.6, 1, 1] + [0, 0.004, 0.016], P[0, -1]], 5), 0.0048, STEEL, sides=6, **CHROME)
    # The strap for whoever sits behind, and the tape.
    i = int(np.argmin(np.abs(z + 0.315)))
    st = np.stack([P[i - 1] + [0, 0.0028, 0], P[i] * [1.012, 1, 1] + [0, 0.0034, 0]], 0)
    st[1][:, 2] = st[0][:, 2] - 0.024
    p.grid(st, "#2b2724", away=(0, 0.6, -0.32), crease=70, rough=0.6)
    for k_, (i0, i1, j0, j1) in enumerate(((m - 6, m - 3, n - 8, n - 4), (m - 5, m - 2, n - 7, n - 3))):
        q = P[i0:i1 + 1, j0:j1 + 1].copy()
        c = q.mean((0, 1)) - [0, 0.06, 0]
        q = q + unit(q - c) * (0.0020 + 0.0012 * k_)
        p.grid(q, "#4f83b5" if k_ else BLUETAPE, away=c, crease=70, keep=True, rough=0.55)


def panels(p):
    """The two covers under the seat: tools in the one, a sandwich in the other."""
    for s in (-1, 1):
        # Its outline in the middle plane (z, y), and how it swells.
        o = line([(0.010, 0.585), (0.004, 0.640), (-0.055, 0.664), (-0.20, 0.668), (-0.345, 0.678), (-0.392, 0.640), (-0.372, 0.560), (-0.315, 0.500), (-0.245, 0.500), (-0.16, 0.540), (-0.05, 0.556), (0.010, 0.585)], 4 if p.near else 1)[:-1]
        c = np.array([-0.19, 0.605])
        rows = [np.column_stack([np.full(len(o), s * (0.052 + 0.056 * (1 - r ** 2.6))), c[1] + (o[:, 1] - c[1]) * r, c[0] + (o[:, 0] - c[0]) * r]) for r in ((1.0, 0.985, 0.93, 0.80, 0.55, 0.25) if p.near else (1.0, 0.8))]
        rows[0][:, 0] = s * 0.044
        p.grid(np.array(rows) if s < 0 else np.array(rows)[:, ::-1], CREAM, wrap=(True, False), caps=(False, True), crease=60, keep=True, **{**WHITE, "wear": 0.16})
        if not p.near:
            continue
        on = lambda z, y, off=0.0: np.array([s * (0.108 - 0.056 * min(1.0, math.hypot((z - c[0]) / 0.205, (y - c[1]) / 0.098)) ** 2.6 + off), y, z])
        # A flash of the tank's colour, louvres, a screw one can turn with a coin.
        zz = np.linspace(-0.030, -0.338, 13)
        Q = np.array([[on(z, 0.612 + 0.010 * math.sin((z + 0.03) * 10) + e * (0.013 * (1 - ((z + 0.184) / 0.158) ** 2) + 0.001), 0.0010) for e in (-1, 0, 1)] for z in zz])
        p.grid(Q, TINT, face=(s, 0, 0), crease=70, keep=True, **PAINT)
        for i in range(5):
            z = -0.262 - 0.016 * i
            p.tube([on(z, 0.545 + 0.004 * i, 0.001), on(z - 0.008, 0.582 + 0.002 * i, 0.001)], 0.0030, "#cfc6b0", sides=4, squash=0.7, crease=100, **WHITE)
        a = on(-0.105, 0.640, -0.002)
        p.lathe([(0.0125, 0), (0.0125, 0.004), (0.010, 0.006)], a, (s, 0.2, 0), STEEL, sides=14, **CHROME)
        p.stick(a + (s * 0.0062, 0.001, -0.008), a + (s * 0.0062, 0.001, 0.008), 0.0022, 0.0016, INK, up=(s, 0.2, 0), **BLACK)
        # Fifty: what it is allowed to be.
        words(p, "50", on(-0.186, 0.5535, 0.0025), (0, 0, -s), (0, 1, 0), 0.026, 0.0052, STEEL, rough=0.2, metal=1.0)


def engine(p):
    a = X
    if not p.near:
        p.box((0, 0.265, -0.045), (0.15, 0.15, 0.20), "#92938e", **ALLOY)
        p.box((0, 0.315, 0.115), (0.10, 0.10, 0.13), "#7f807b", rough=0.6, metal=0.6)
        return
    # The case in two halves, one round lid on each side.
    m = 24
    b = np.arange(m) / m * TAU
    r = 0.078 + 0.020 * np.exp(-((np.abs(((b - 3.2 + math.pi) % TAU) - math.pi)) / 0.7) ** 2) + 0.006 * np.cos(b * 2)
    shape = lambda k, x: np.stack([np.full(m, x), 0.258 + r * k * np.sin(b), -0.045 + r * k * np.cos(b) * 1.12], -1)
    p.grid([shape(0.90, -0.060), shape(1.0, -0.048), shape(1.0, -0.004), shape(1.035, -0.0035), shape(1.035, 0.0035), shape(1.0, 0.004), shape(1.0, 0.048), shape(0.90, 0.060)][::-1], "#a9aaa4", wrap=(True, False), caps=(True, True), crease=35, **{**ALLOY, "rough": 0.5, "wear": 0.2})
    p.lathe([(0.062, 0.0), (0.064, 0.012), (0.058, 0.022), (0.040, 0.026), (0.038, 0.0235), (0.0, 0.0245)], (-0.058, 0.262, -0.030), -a, "#c4c5bf", sides=24, crease=35, **{**ALLOY, "rough": 0.3})
    words(p, "S", (-0.0833, 0.262, -0.030), (0, 0, 1), (0, 1, 0), 0.030, 0.0055, INK)
    p.lathe([(0.056, 0.0), (0.058, 0.014), (0.050, 0.021), (0.018, 0.024), (0.016, 0.030), (0.0, 0.031)], (0.058, 0.250, -0.075), a, "#b5b6b0", sides=20, crease=35, **ALLOY)
    for i in range(5):
        q = i / 5 * TAU + 0.4
        p.bolt((-0.066, 0.262 + 0.0555 * math.sin(q), -0.030 + 0.0555 * math.cos(q)), -a, 0.0045, 0.012)
        p.bolt((0.066, 0.250 + 0.050 * math.sin(q), -0.075 + 0.050 * math.cos(q)), a, 0.0045, 0.013)
    # The cylinder lies ahead, all fins, sooty between them.
    o, d = np.array([0, 0.292, 0.030]), unit((0, 0.16, 1))
    up = np.cross(d, X)
    p.tube([o, o + d * 0.135], 0.034, "#4b4a47", sides=14, rough=0.8, metal=0.4)
    for i in range(9):
        w = 0.050 if i < 6 else 0.054
        p.box(o + d * (0.018 + 0.0145 * i), (w * 2, w * 1.9, 0.0032 if i < 6 else 0.0042), "#6e6d69" if i < 6 else "#b4b5af", M=[X, up, d], bevel=0.0, rough=0.62, metal=0.65, wear=0.3)
    p.lathe([(0.020, 0.0), (0.020, 0.010), (0.0105, 0.012), (0.0105, 0.020), (0.006, 0.022), (0.006, 0.030)], o + d * 0.138, d, "#c6c7c1", sides=10, **ALLOY)
    p.tube([o + d * 0.160, o + d * 0.186 + up * 0.002], 0.0085, INK, sides=9, **BLACK)
    p.tube(line([o + d * 0.180, o + d * 0.20 + up * 0.030 + X * 0.01, (0.052, 0.418, 0.170), (0.058, 0.408, 0.060), (0.045, 0.340, -0.030)], 6), 0.0036, INK, sides=6, **BLACK)
    # What it breathes through, and the hose the petrol comes down.
    c = np.array([-0.042, 0.355, -0.060])
    p.lathe([(0.019, -0.022), (0.019, 0.010), (0.015, 0.012), (0.015, 0.022)], c, (0, 1, 0), "#b9bab4", sides=14, **ALLOY)
    p.lathe([(0.016, 0.0), (0.027, 0.006), (0.030, 0.040), (0.024, 0.048), (0.0, 0.050)], c + (0, -0.004, -0.014), (-0.35, 0.1, -1), "#3d3b38", sides=16, rough=0.7, metal=0.4)
    p.tube(line([c + (0.0, 0.022, 0), c + (-0.012, 0.042, 0.010), (-0.046, 0.402, 0.010), (-0.030, 0.402, 0.030)], 5), 0.0034, "#c98f3c", sides=6, rough=0.2)
    # Kick it here.
    k = line([(0.090, 0.250, -0.075), (0.112, 0.256, -0.078), (0.120, 0.300, -0.112), (0.122, 0.352, -0.152), (0.150, 0.372, -0.166)], 4)
    p.tube(k, 0.0068, STEEL, sides=8, **CHROME)
    p.tube([k[-1] + (-0.012, 0, 0.004), k[-1] + (0.026, 0.003, -0.004)], 0.0105, INK, sides=9, **SOFT)
    # The bar his feet are on.
    p.tube(line([(-0.235, 0.268, 0.05), (-0.12, 0.262, 0.05), (-0.085, 0.180, 0.045), (0.085, 0.180, 0.045), (0.12, 0.262, 0.05), (0.235, 0.268, 0.05)], 5), 0.0085, INK, sides=6, **BLACK)


def pegs(p):
    for s in (-1, 1):
        x, y, z = PEG
        if p.near:
            w = np.linspace(0, 1, 13)
            r = 0.0158 + 0.0014 * np.cos(w * TAU * 6) + 0.003 * (w < 0.04) + 0.003 * (w > 0.96)
            p.tube(np.column_stack([s * (x - 0.052 + 0.108 * w), np.full(13, y - 0.0165), np.full(13, z)]), r, "#292624", sides=10, crease=40, **SOFT)
        else:
            p.box((s * x, y - 0.015, z), (0.11, 0.03, 0.03), "#292624", **SOFT)


BLUED = [(0.0, "#8d7a5a"), (0.10, "#c79a52"), (0.20, "#a8617a"), (0.32, "#5b5f9e"), (0.46, "#5d86b8"), (0.62, "#a3b1ba"), (0.80, "#d2d3cf"), (1.0, "#d2d3cf")]


def exhaust(p):
    """Long, and gone blue where it is hot."""
    head = line([(0.0, 0.246, 0.118), (-0.010, 0.205, 0.130), (-0.050, 0.164, 0.118), (-0.098, 0.150, 0.062), (-0.128, 0.158, -0.040), (-0.140, 0.178, -0.200), (-0.142, 0.190, -0.300)], 5 if p.near else 1)
    t = np.linspace(0, 1, len(head))
    col = np.stack([np.interp(t, [a for a, _ in BLUED], [rgb(c)[i] for _, c in BLUED]) for i in range(3)], 1)
    p.tube(head, 0.0138, col, sides=12, crease=60, **{**CHROME, "rough": 0.2, "wear": 0.12})
    a, b = np.array([-0.142, 0.186, -0.270]), np.array(SMOKE)
    k = np.array([0, 0.025, 0.05, 0.10, 0.14, 0.78, 0.86, 0.90, 0.905, 1.0])
    r = np.array([0.0145, 0.0175, 0.024, 0.0345, 0.0375, 0.0375, 0.034, 0.020, 0.0125, 0.0125])
    if not p.near:
        k, r = np.array([0, 0.12, 0.85, 1.0]), np.array([0.015, 0.037, 0.035, 0.012])
    way = a + (b - a) * k[:, None]
    warm = np.stack([np.interp(k, [0, 0.10, 0.22, 1.0], [rgb(c)[i] for c in ("#a9abc0", "#b7a58f", "#d5d5d0", "#d5d5d0")]) for i in range(3)], 1)
    p.tube(way, r, warm, sides=20, crease=48, **{**CHROME, "wear": np.interp(k, [0, 0.2, 0.7, 1], [0.12, 0.2, 0.32, 0.42])})
    if not p.near:
        return
    e = unit(b - a)
    p.lathe([(0.0125, 0.0), (0.0095, 0.0004), (0.0095, -0.03)], b, e, "#1a1816", sides=12, rough=0.95)
    for u in (0.17, 0.80):
        # Clips, and a guard so nobody burns a calf.
        p.tube([a + (b - a) * u, a + (b - a) * (u + 0.022)], 0.0392, STEEL, sides=20, caps=False, crease=60, **CHROME)
        p.bolt(a + (b - a) * (u + 0.011) + (-0.004, 0.0385, 0), (0, 1, 0), 0.0045, 0.008)
    side = unit(np.cross(e, (0, 1, 0)))
    side = side if side[0] < 0 else -side
    up = np.cross(side, e)
    up = up if up[1] > 0 else -up
    rows = []
    for u in np.linspace(0.27, 0.70, 12):
        q = np.linspace(-0.5, 1.35, 8)
        rows.append([a + (b - a) * u + (side * math.cos(w) + up * math.sin(w)) * 0.0435 for w in q])
    p.grid(np.array(rows)[:, ::-1], STEEL, crease=60, **{**CHROME, "wear": 0.16})
    for i in range(6):
        o = a + (b - a) * (0.32 + 0.065 * i)
        q = [o + (side * math.cos(w) + up * math.sin(w)) * 0.0441 + e * f for f, w in ((-0.004, 0.05), (0.010, 0.05), (0.004, 0.80), (-0.010, 0.80))]
        p.add(q, [(0, 1, 2, 3)] if np.dot(np.cross(q[1] - q[0], q[2] - q[0]), side) > 0 else [(3, 2, 1, 0)], "#17181a", rough=0.9)


def back(p):
    """Mudguard, springs, lamp, plate, carrier and crate."""
    guard(p, ZR, 0.62, 3.42, 0.062, 0.050, r=0.316, flare=0.006)
    for s in (-1, 1):
        # The arm the wheel sits in, and its spring.
        p.tube(line([(s * 0.050, 0.300, -0.170), (s * 0.078, 0.292, -0.330), (s * 0.082, 0.275, -0.600)], 3 if p.near else 1), 0.016, INK, sides=9, squash=0.7, **BLACK)
        lo, hi = np.array([s * 0.104, 0.292, -0.592]), np.array([s * 0.104, 0.640, -0.492])
        up = unit(hi - lo)
        L = np.linalg.norm(hi - lo)
        p.tube([lo, lo + up * L * 0.6], 0.0085, STEEL, sides=8, **CHROME)
        p.tube([lo + up * L * 0.50, lo + up * L * 0.96], [0.0255, 0.0245], TINT, sides=16, crease=50, **PAINT)
        if p.near:
            e1 = unit(np.cross(up, X)); e2 = np.cross(up, e1)
            w = np.linspace(0, 1, 42)
            p.tube([lo + up * (0.030 + (L * 0.50 - 0.028) * u) + (e1 * math.cos(u * TAU * 6.6) + e2 * math.sin(u * TAU * 6.6)) * 0.0205 for u in w], 0.0039, STEEL, sides=3, caps=False, crease=130, **CHROME)
            p.lathe([(0.024, 0.0), (0.0255, 0.006), (0.012, 0.010)], lo + up * 0.020, up, STEEL, sides=14, **CHROME)
            p.lathe([(0.026, -0.004), (0.0275, 0.0), (0.0275, 0.004), (0.0255, 0.008)], lo + up * L * 0.50, up, STEEL, sides=16, **CHROME)
            for q in (lo, hi):
                p.lathe([(0.013, -0.011), (0.013, 0.011)], q, X, INK, sides=12, **SOFT)
                p.bolt(q + (s * 0.011, 0, 0), (s, 0, 0), 0.0085, 0.006)
        # The carrier's rail and its stay.
        p.tube(line([(s * 0.108, 0.690, -0.420), (s * 0.114, 0.732, -0.480), (s * 0.116, 0.744, -0.560), (s * 0.116, 0.744, -0.880), (s * 0.090, 0.744, -0.925), (0, 0.744, -0.932)], 4 if p.near else 1), 0.0068, STEEL, sides=8, **CHROME)
        p.tube(line([(s * 0.090, 0.288, -0.600), (s * 0.118, 0.420, -0.670), (s * 0.118, 0.640, -0.770), (s * 0.116, 0.742, -0.812)], 3 if p.near else 1), 0.0056, STEEL, sides=7, **CHROME)
    p.tube([(-0.100, R, ZR), (0.100, R, ZR)], 0.0075, STEEL, sides=8, **CHROME)
    if p.near:
        for z in (-0.545, -0.655, -0.765, -0.872):
            p.tube([(-0.116, 0.745, z), (0.116, 0.745, z)], 0.0052, STEEL, sides=7, **CHROME)
        chain(p)
    # The lamp with its number under it.
    c = np.array(TAIL)
    a = np.array([0, 0.05, -1.0])
    p.lathe([(0.030, -0.030), (0.040, -0.016), (0.0425, 0.0), (0.0415, 0.004)], c, a, STEEL, sides=22, crease=50, **CHROME)
    p.lathe([(0.0395, 0.002), (0.0385, 0.016), (0.034, 0.026), (0.022, 0.032), (0.0, 0.034)], c, a, "#c22f22", sides=22, crease=60, rough=0.1, what=TAILLIGHT)
    if p.near:
        p.stick((0, 0.600, -0.756), (0, 0.555, -0.716), 0.05, 0.014, INK, bevel=0.003, **BLACK)
        p.lathe([(0.007, 0.0), (0.0065, 0.004), (0.0, 0.005)], c + (0, 0.052, -0.004), a, "#e08a2c", sides=10, rough=0.15)
    n = unit((0, 0.34, -1))
    u = np.array([0, -n[2], n[1]])
    q = np.array([0, 0.488, -0.874])
    p.box(q, (0.150, 0.090, 0.003), "#f0ead8", M=[X, u, np.cross(X, u)], bevel=0.001, rough=0.4, wear=0.24)
    if p.near:
        for e in (-1, 1):
            p.stick(q + X * -0.075 + u * 0.045 * e, q + X * 0.075 + u * 0.045 * e, 0.004, 0.005, INK, up=n, **BLACK)
            p.stick(q + X * 0.075 * e - u * 0.045, q + X * 0.075 * e + u * 0.045, 0.004, 0.005, INK, up=n, **BLACK)
            p.stick(q + X * 0.030 * e + u * 0.03, (0.030 * e, 0.505, -0.838), 0.010, 0.004, INK, up=u, **BLACK)
            p.bolt(q + X * 0.055 * e + n * 0.0015 + u * 0.032, n, 0.0045, 0.003)
        words(p, "SV 214", q + n * 0.0018 - u * 0.004, -X, u, 0.046, 0.0070, "#23314a", gap=0.30, wide=0.40)
    crate(p)


def chain(p):
    """On the left, with a guard over the upper half of it."""
    f, r = np.array([0.0465, 0.250, -0.075]), np.array([0.0465, R, ZR])
    for s, k in ((1, 0.040), (-1, 0.040)):
        a, b = f + (0, s * 0.034, 0), r + (0, s * 0.0705, 0)
        w = np.linspace(0, 1, 26)
        q = a + (b - a) * w[:, None] + np.outer(np.sin(w * math.pi), (0, -0.007, 0))
        col = np.where((np.arange(26) % 2 == 0)[:, None], rgb("#4a4641"), rgb("#8a8478"))
        p.tube(q, np.where(np.arange(26) % 2, 0.0050, 0.0036), col, sides=4, rough=0.5, metal=0.7)
    w = np.linspace(0, 1, 14)
    top = f + (0.004, 0.052, 0.04) + (r + (0.004, 0.092, -0.055) - f - (0.004, 0.052, 0.04)) * w[:, None] + np.outer(np.sin(w * math.pi), (0, 0.006, 0))
    drop = 0.040 + 0.012 * w
    drop = drop * np.clip(np.minimum(w, 1 - w) / 0.10, 0.25, 1) ** 0.5
    P = np.array([[t + (-0.018, 0.0, 0), t + (0.004, 0.003, 0), t + (0.0115, -0.003, 0), t + (0.0135, -0.010, 0), t + (0.0130, -d, 0)] for t, d in zip(top, drop)])
    p.grid(P[:, ::-1], TINT, both=0.0015, crease=50, **PAINT)
    for i in (2, 10):
        p.bolt(P[i, 3] + (0, -0.008, 0), X, 0.006, 0.004)


def crate(p):
    """It held oranges. Now it holds a towel, coffee and whatever is found on the way."""
    c, w, h, d = np.array([0, 0.752, -0.735]), 0.36, 0.205, 0.290
    old = lambda i: rgb(WOOD) * (0.88 + 0.16 * ((i * 0.618) % 1))
    wood = dict(rough=0.78, wear=0.0, crease=30, what=TIMBER)
    for i, (x, z) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
        p.box(c + (x * (w / 2 - 0.018), h / 2, z * (d / 2 - 0.018)), (0.024, h - 0.004, 0.024), old(i + 5) * 0.9, **wood)
    for j in range(2 if p.near else 1):
        y, t = (0.050 + 0.105 * j, 0.088) if p.near else (0.1, 0.19)
        for i, z in enumerate((-1, 1)):
            p.box(c + (0, y, z * d / 2), (w, t, 0.0095), old(j * 2 + i) if (j, z) != (1, -1) else rgb(SEA) * 1.05, **{**wood, "wear": 0.5 if (j, z) == (1, -1) else 0.0, "what": PLAIN if (j, z) == (1, -1) else TIMBER})
        for i, x in enumerate((-1, 1)):
            p.box(c + (x * (w / 2 - 0.0002), y + 0.002, 0), (0.0095, t, d - 0.010), old(j * 2 + i + 3), **wood)
    for i in range(4 if p.near else 1):
        p.box(c + (0, 0.004, -d / 2 + 0.038 + 0.071 * i if p.near else 0), (w - 0.012, 0.008, 0.062 if p.near else d - 0.01), old(i + 2) * 0.8, **wood)
    if not p.near:
        p.box(c + (0, 0.15, 0), (w - 0.03, 0.02, d - 0.03), "#d98a6a", **SOFT)
        return
    # Branded on the back, where everybody behind it can read it.
    words(p, "SALTVIK", c + (0, 0.155, -d / 2 - 0.0048), -X, (0, 1, 0), 0.044, 0.0082, CREAM, gap=0.36, wide=0.58, rough=0.7)
    words(p, "SALTVIK", c + (0, 0.050, d / 2 + 0.0048), X, (0, 1, 0), 0.040, 0.0075, "#6d4a2c", gap=0.36, wide=0.58, rough=0.8)
    for x, y in ((-1, 0.03), (-1, 0.07), (1, 0.03), (1, 0.07), (-1, 0.135), (-1, 0.175), (1, 0.135), (1, 0.175)):
        p.lathe([(0.0032, 0), (0.002, 0.0012)], c + (x * 0.162, y, -d / 2 - 0.0046), (0, 0, -1), "#5a5550", sides=6, rough=0.5, metal=0.6, wear=0.6)
    # The towel, rolled up; coffee; an orange that stayed.
    o, n = c + (0, 0.090, 0.062), 14
    q = np.arange(n) / n * TAU
    rr = 0.047 + 0.0022 * np.cos(q * 2 + 0.6)
    loop = lambda x, k=1.0: np.column_stack([np.full(n, x) + 0.003 * np.sin(q + x * 60), o[1] + rr * k * np.sin(q), o[2] + rr * k * np.cos(q)])
    xs = np.linspace(-0.125, 0.140, 9)
    for i, (x0, x1) in enumerate(zip(xs, xs[1:])):
        p.grid([loop(x0), loop(x1)], (CORAL, "#f3ead8", "#e9b04c", "#f3ead8")[i % 4], wrap=(True, False), away=o, crease=80, rough=0.95)
    for x, w in ((-0.125, -1), (0.140, 1)):
        p.grid([loop(x), loop(x + w * 0.004, 0.86), loop(x + w * 0.001, 0.05)], CORAL if w < 0 else "#f3ead8", wrap=(True, False), face=(w, 0, 0), crease=80, rough=0.95)
        k_ = np.linspace(0.06, 0.80, 26)
        ribbon(p, np.column_stack([np.full(26, x + w * 0.0048), o[1] + 0.047 * k_ * np.sin(k_ * 17), o[2] + 0.047 * k_ * np.cos(k_ * 17)]), 0.0014, (w, 0, 0), "#9c4a3a" if w < 0 else "#b9a98c", rough=0.95)
    f = c + (-0.075, 0.012, -0.070)
    p.lathe([(0.036, 0.0), (0.038, 0.004), (0.038, 0.170), (0.034, 0.182), (0.030, 0.184), (0.030, 0.186), (0.033, 0.188), (0.033, 0.232), (0.029, 0.238), (0.0, 0.239)], f, (0.10, 1, -0.04), np.array([rgb(c_) for c_ in (SEA, SEA, SEA, SEA, STEEL, STEEL, CREAM, CREAM, CREAM, CREAM)]), sides=16, crease=40, rough=0.32, wear=0.2)
    p.lathe([(0.0385, 0.060), (0.0385, 0.110)], f, (0.10, 1, -0.04), CREAM, sides=16, keep=True, rough=0.35, wear=0.2)
    u = np.linspace(0, math.pi, 9)
    for at in (c + (0.060, 0.048, -0.075), c + (0.110, 0.046, -0.030)):
        p.lathe(np.column_stack([0.0375 * np.sin(u), -0.0365 * np.cos(u)]), at, (0.2, 1, 0.3), "#ea8a2b", sides=16, crease=80, rough=0.55)
        p.lathe([(0.004, 0.0355), (0.0, 0.038)], at, (0.2, 1, 0.3), "#5c6b32", sides=6, rough=0.8)
    # A length of rubber with hooks holds it down.
    for x in (-0.152, 0.150):
        w = line([(x, 0.742, -0.900), (x, 0.800, -0.8865), (x, 0.940, -0.8865), (x, 0.9605, -0.872), (x + 0.004, 0.9625, -0.735), (x, 0.9605, -0.598), (x, 0.940, -0.584), (x, 0.800, -0.584), (x, 0.744, -0.572)], 3)
        P = np.array([[q_ + (-0.0095, 0, 0), q_ + (0.0095, 0, 0)] for q_ in w])
        p.grid(P, "#262422", flip=True, crease=70, **SOFT)
    # And rope over the side: four turns, tied where they are thickest.
    a = np.linspace(0, TAU * 2.8, 32)
    t = a / a[-1]
    p.tube(np.column_stack([c[0] + 0.188 + 0.010 * t + 0.004 * np.sin(a * 1.31), c[1] + 0.118 + (0.066 - 0.010 * np.cos(a * 0.53)) * np.sin(a) - 0.012, c[2] + 0.030 + (0.036 + 0.007 * np.sin(a * 0.77)) * np.cos(a)]), 0.0054, "#d9c59a", sides=3, crease=130, **SOFT)
    p.tube([c + (0.180, 0.165, 0.030), c + (0.206, 0.168, 0.030)], 0.0135, CORAL, sides=8, **SOFT)
    p.tube(line([c + (0.170, 0.150, 0.030), c + (0.176, 0.212, 0.030), c + (0.196, 0.205, 0.030), c + (0.200, 0.172, 0.030)], 4), 0.0045, "#d9c59a", sides=4, crease=100, **SOFT)


# ------------------------------------------------------------ rack and stand --


def rack(p):
    """Two hooks for a board, on its left; what the board lies in is padded with what was left of a wetsuit and some tape."""
    for z, way in ((0.235, [(0.030, 0.400, 0.215), (0.090, 0.345, 0.235), (0.240, 0.312, 0.235)]), (-0.505, [(0.112, 0.625, -0.496), (0.190, 0.590, -0.503), (0.300, 0.430, -0.505)])):
        hook = way + [(0.385, 0.322, z), (0.445, 0.314, z), (0.492, 0.330, z), (0.503, 0.385, z), (0.505, 0.430, z)]
        w = line(hook, 4 if p.near else 1)
        p.tube(w, 0.0085, INK, sides=6, crease=80, **BLACK)
        post = [(0.392, 0.322, z), (0.394, 0.45, z), (0.392, 0.640, z)]
        p.tube(post, 0.0085, INK, sides=8, **BLACK)
        # The pads: wound round, not quite evenly.
        for q, n in ((w[np.argmin(np.abs(w[:, 0] - 0.40)):], 11), (np.array([(0.394, 0.400, z), (0.392, 0.645, z)]), 11)):
            t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
            at = np.linspace(0, t[-1], n if p.near else 3)
            q = np.stack([np.interp(at, t, q[:, i]) for i in range(3)], 1)
            r = 0.0195 + (0.0012 * np.cos(np.arange(n) * 2.1) if p.near else 0)
            p.tube(q, r, "#30343a", sides=9, crease=70, **SOFT)
            # Where the wetsuit ended there is tape.
            for i in (2, 6) if p.near else ():
                p.tube([q[i], q[i + 1]], 0.0214, CORAL, sides=9, crease=70, rough=0.6)
    p.tube([(0.389, 0.322, 0.235), (0.389, 0.322, -0.505)], 0.0075, INK, sides=8, **BLACK)
    if p.near:
        # The strap waits on its nail.
        for z in (0.235,):
            q = line([(0.392, 0.628, z), (0.366, 0.600, z + 0.006), (0.362, 0.520, z + 0.010), (0.372, 0.455, z + 0.006), (0.380, 0.520, z - 0.004), (0.390, 0.622, z)], 5)
            p.grid(np.stack([q - (0, 0, 0.009), q + (0, 0, 0.009)], 1), "#262422", both=0.003, **SOFT)


def strap(p):
    """Round the board, when there is one."""
    for z in (0.235, -0.505):
        q = line([(0.396, 0.634, z), (0.430, 0.648, z), (0.474, 0.640, z), (0.4915, 0.600, z), (0.4935, 0.500, z), (0.5055, 0.432, z), (0.512, 0.418, z)], 4)
        p.grid(np.stack([q - (0, 0, 0.011), q + (0, 0, 0.011)], 1)[:, ::-1], "#262422", both=0.0032, **SOFT)
        p.box((0.492, 0.560, z), (0.006, 0.022, 0.028), STEEL, bevel=0.0015, **CHROME)


STAND_AT = np.array([0.085, 0.215, -0.120])
STAND_FOOT = np.array([0.268, 0.034, -0.020])
STAND_UP = np.array([0.118, 0.205, -0.420])


def stand(p):
    """Down. Its node turns it up: about STAND_AXIS by STAND_TURN, see `empties`."""
    a, b = STAND_AT, STAND_FOOT
    p.tube(line([a, a + (b - a) * 0.5 + (0.008, 0, 0), b], 3 if p.near else 1), 0.0085, INK, sides=8, **BLACK)
    d = unit(b - a)
    p.box(b + (0.006, -0.002, 0), (0.05, 0.007, 0.034), INK, M=[unit((1, 0.131, 0)), unit((-0.131, 1, 0)), (0, 0, 1)], bevel=0.002, **BLACK)
    if p.near:
        p.lathe([(0.015, -0.010), (0.015, 0.012), (0.010, 0.016)], a, X, STEEL, sides=12, **CHROME)
        q = a + d * 0.055
        w = np.linspace(0, 1, 28)
        s0 = a + (0.0, -0.004, -0.075)
        e = unit(q - s0); e1 = unit(np.cross(e, X)); e2 = np.cross(e, e1)
        p.tube([s0 + (q - s0) * u + (e1 * math.cos(u * TAU * 7) + e2 * math.sin(u * TAU * 7)) * 0.005 for u in w], 0.0014, STEEL, sides=3, caps=False, crease=130, **CHROME)


def body(p):
    p.tube([HEAD + AX * -0.085, HEAD + AX * 0.055], 0.031, TINT, sides=16, crease=50, **PAINT)
    if p.near:
        for s in (-0.085, 0.052):
            p.lathe([(0.034, -0.005), (0.035, 0.0), (0.034, 0.006)], HEAD + AX * s, AX, STEEL, sides=16, **CHROME)
    beam(p); shield(p); seat(p); panels(p); engine(p); pegs(p); exhaust(p); back(p); rack(p)
    # What holds the seat, the springs and the carrier: seen between the covers.
    p.box((0, 0.605, -0.255), (0.088, 0.105, 0.36), INK, bevel=0.01, **BLACK)
    p.box((0, 0.640, -0.470), (0.195, 0.022, 0.050), INK, bevel=0.004, **BLACK)
    if p.near:
        # The horn.
        c = np.array([0.0, 0.470, 0.262])
        p.lathe([(0.030, -0.012), (0.036, 0.0), (0.0365, 0.006), (0.028, 0.010), (0.010, 0.012), (0.0, 0.014)], c + (0.0, 0.0, 0.0), (0, 0.10, 1), STEEL, sides=20, crease=40, **CHROME)
        for i in range(3):
            p.tube([c + (-0.018 + 0.0 * i, -0.010 + 0.010 * i, 0.0125), c + (0.018, -0.010 + 0.010 * i, 0.0125)], 0.0014, INK, sides=4, **BLACK)


# ---------------------------------------------------------------- how much sky --


def sky(V, N, F, solids, rays=64, far=0.42, seed=5):
    """How much of what is round it a point sees, 0..1, when these are in the way. It is asked a little way in from the edge: a corner in a corner would darken a whole board."""
    from embreex import rtcore_scene
    from embreex.mesh_construction import TriangleMesh
    P, G, n = [], [], 0
    for v, f in solids:
        P.append(np.asarray(v, np.float32)); G.append(np.asarray(f) + n); n += len(v)
    scene = rtcore_scene.EmbreeScene()
    TriangleMesh(scene, np.concatenate(P), np.concatenate(G).astype(np.int32))
    big = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
    mid, w = np.zeros((len(V), 3)), np.zeros(len(V))
    for c in range(3):
        np.add.at(mid, F[:, c], V[F].mean(1) * big[:, None]); np.add.at(w, F[:, c], big)
    at = V + 0.38 * (mid / np.maximum(w, 1e-12)[:, None] - V)
    g = (np.arange(rays) + 0.5) / rays
    r, a = np.sqrt(g), np.arange(rays) * TAU * 0.6180339887
    local = np.stack([r * np.cos(a), r * np.sin(a), np.sqrt(1 - g)], 1)
    t = unit(np.cross(N, np.where(np.abs(N[:, 1:2]) < 0.9, [[0.0, 1.0, 0.0]], [[1.0, 0.0, 0.0]])))
    b = np.cross(N, t)
    d = local[None, :, :1] * t[:, None] + local[None, :, 1:2] * b[:, None] + local[None, :, 2:] * N[:, None]
    o = np.repeat((at + N * 0.0025)[:, None], rays, 1)
    hit = scene.run(o.reshape(-1, 3).astype(np.float32), d.reshape(-1, 3).astype(np.float32), query="DISTANCE").reshape(len(V), rays)
    near = np.clip(hit / far, 0, 1)
    # Close by it is dark, further off it only takes a little.
    return np.where(hit > far, 1.0, near ** 0.7).mean(1)


def dusty(k, V, N, C, L):
    """Fifty summers of sand road: low down, on what looks up, and behind the wheels."""
    o = np.array(ORIGIN[k], float)
    W = V + (o if k.startswith("wheel") else 0)
    if k.startswith("wheel"):
        q = 0.16 + 0.10 * noise(V * 40, 2)
        q = q * np.where(L[:, 1] > 0.5, 0.35, 1.0)
    else:
        q = S(-W[:, 1], -0.52, -0.16) * (0.34 + 0.20 * noise(W * 22, 4) + 0.22 * np.clip(N[:, 1], 0, 1))
        q = np.maximum(q, 0.10 * np.clip(N[:, 1], 0, 1) * (0.6 + 0.4 * noise(W * 30, 9)))
    q = np.clip(q, 0, 0.7) * (C[:, 3] < 0.2) + 0.5 * np.clip(q, 0, 0.7) * (C[:, 3] > 0.9)
    C, L = C.copy(), L.copy()
    sand = np.where((C[:, 3] > 0.9)[:, None], [0.93, 0.86, 0.74], [0.66, 0.58, 0.45])
    C[:, :3] += (sand - C[:, :3]) * q[:, None]
    L[:, 0] += (0.9 - L[:, 0]) * q * 0.7
    L[:, 1] *= 1 - q * 0.6
    return C, L


def fewer(V, N, F, C, L, K, target, error):
    """As many triangles as it needs and no more: where nothing bends and no colour changes one does for ten. K: points that stay."""
    from human import thin
    A = np.concatenate([N * 0.30, C[:, :3] * 0.8, C[:, 3:] * 2.0, L[:, :2] * 0.6], 1)
    return thin(V, F, target, attrs=A, weights=[0.006] * A.shape[1], lock=K, error=error, flags=("ErrorAbsolute",))


# -------------------------------------------------------------------- the file --


def quat_about(axis, a):
    w = unit(axis) * math.sin(a / 2)
    return [float(w[0]), float(w[1]), float(w[2]), float(math.cos(a / 2))]


def make(near):
    out = {}
    for k, f in (("body", body), ("fork", fork), ("wheel_front", lambda p: wheel(p, False)), ("wheel_rear", lambda p: wheel(p, True)), ("stand", stand), ("strap", strap)):
        p = Part(near); f(p); out[k] = list(p.done())
    return out


# Letters lie a millimetre or two over what they are written on, so both keep their points; the rest may move three.
MOST = {"body": 9540, "fork": 2900, "stand": 210}
ORIGIN = {"far": (0, 0, 0), "body": (0, 0, 0), "fork": tuple(HEAD), "wheel_front": (0, R, ZF), "wheel_rear": (0, R, ZR), "stand": tuple(STAND_AT), "strap": (0, 0, 0)}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    keep = next((a[7:] for a in sys.argv if a.startswith("--keep=")), None)
    out = args[0] if args else os.path.join(REPO, "public", "dyning", "moped.v1.glb")
    sys.path.insert(0, HERE)
    from human import Glb

    parts = make(True)
    # Where they stand, for what shades what: a wheel turns, so only what turns with it shades it, and all round it alike.
    there = {k: v[0] + (np.array(ORIGIN[k]) if k.startswith("wheel") else 0) for k, v in parts.items()}
    street = (np.array([(-3, 0, -3), (3, 0, -3), (3, 0, 3), (-3, 0, 3)], float), np.array([(0, 2, 1), (0, 3, 2)]))
    whole = [(there[k], parts[k][2]) for k in ("body", "fork", "wheel_front", "wheel_rear")]
    g = Glb()
    g.exts.add("KHR_mesh_quantization")
    mat = g.material("moped", rough=0.5, metal=0.0)
    ids, tris = {}, 0
    root = g.node("moped")
    for k, (V, N, F, C, L, K) in parts.items():
        if k.startswith("wheel"):
            ao = sky(V, N, F, [(V, F)], far=0.3) * 0.9
        elif k in ("stand", "strap"):
            ao = sky(V, N, F, [(V, F), whole[0], street])
        else:
            ao = sky(V, N, F, whole + [street])
        C, L = dusty(k, V, N, C, L)
        if k in MOST:
            F = fewer(V, N, F, C, L, K, MOST[k], 0.0038 if k == "body" else 0.0034)
        look = np.round(np.clip(np.concatenate([L, ao[:, None]], 1), 0, 1) * 127).astype(np.int8)
        o = np.array(ORIGIN[k], float)
        P = V if k.startswith("wheel") else V - o
        parent = root if k != "wheel_front" else ids["fork"]
        at = o - (HEAD if k == "wheel_front" else 0)
        ids[k] = g.mesh(k, P, N, F, mat, C=C, more={"_LOOK": look}, parent=parent)
        if np.abs(at).max() > 0:
            g.j["nodes"][ids[k]]["translation"] = [float(x) for x in at]
        parts[k].append(ao)
        tris += len(F)
        print(f"{k:12} {len(F):6} triangles {len(V):6} points")
    d0, d1 = unit(STAND_FOOT - STAND_AT), unit(STAND_UP - STAND_AT)
    axis, turn = unit(np.cross(d0, d1)), math.acos(float(d0 @ d1))
    g.j["nodes"][ids["stand"]]["extras"] = {"axis": [round(float(x), 5) for x in axis], "turn": round(turn, 5)}
    # The places, each a node without a mesh. What moves with the bars hangs on the fork.
    for k, q, on in (("seat", SEAT, root), ("grip_L", GRIP, ids["fork"]), ("grip_R", (-GRIP[0], *GRIP[1:]), ids["fork"]), ("foot_L", PEG, root), ("foot_R", (-PEG[0], *PEG[1:]), root), ("board", BOARD, root), ("lamp", LAMP, ids["fork"]), ("tail", TAIL, root), ("smoke", SMOKE, root)):
        g.node(k, on, translation=[float(x) for x in np.array(q) - (HEAD if on == ids["fork"] else 0)])
    # From afar: one piece, on its stand, the bars turned.
    lo = make(False)
    VV, NN, FF, CC, LL, KK, n = [], [], [], [], [], [], 0
    for k in ("body", "fork", "wheel_front", "wheel_rear", "stand"):
        V, N, F, C, L, K = lo[k]
        if k.startswith("wheel"):
            V = V + np.array(ORIGIN[k])
        if k in ("fork", "wheel_front"):
            V, N = turned(V, HEAD, AX, PARKED), turned(N, np.zeros(3), AX, PARKED)
        VV.append(V); NN.append(N); FF.append(F + n); CC.append(C); LL.append(L); KK.append(K); n += len(V)
    V, N, F, C, L, K = (np.concatenate(a) for a in (VV, NN, FF, CC, LL, KK))
    ao = sky(V, N, F, [(V, F), street], rays=96)
    C, L = dusty("far", V, N, C, L)
    F = fewer(V, N, F, C, L, None, 1500, 0.024)
    look = np.round(np.clip(np.concatenate([L, ao[:, None]], 1), 0, 1) * 127).astype(np.int8)
    g.mesh("far", V, N, F, mat, C=C, more={"_LOOK": look})
    print(f"far          {len(F):6} triangles {len(V):6} points;  near in all {tris}")
    size = g.save(out, pack=True)
    print(f"{out}: {size / 1024:.0f} KB")
    if keep:
        os.makedirs(keep, exist_ok=True)
        np.savez(os.path.join(keep, "moped.npz"), **{f"{k}_{n_}": a for k, v in parts.items() for n_, a in zip("VNFCLKA", v)}, **{f"far_{n_}": a for n_, a in zip("VNFCLA", (V, N, F, C, L, ao))})


if __name__ == "__main__":
    main()
