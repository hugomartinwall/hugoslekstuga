"""
The left half of the yard (yard.py): the vegetable patch with the great carrot
and the three who are pulling at it, the one who minds the patch, and the cows.

The vegetables are as large as they are. They grow in the edge where the garden
is cut off (z = 2.2), so half of each stands out of the earth, as in a section.
Where everything stands is in garden.py; everything stands on garden.height.

    python scripts/house/modules/yard.py --left --preview /tmp/look.png --cam -8.5,2.5,14 --look -8.5,1.5,0
"""

import math
import random

import numpy as np
from mathutils import Matrix, Vector
from mathutils.noise import noise

import garden as G
import pegs
import plants as P
from kit import TILE, srgb, tint_of
from plants import Plant, paint, turn

CUT = 2.2  # the axis of whatever grows in the edge
UP = np.array([0.0, 1.0, 0.0])
ground = lambda x, z: float(G.height(x, z))
V = lambda *a: np.array(a, float)
unit = lambda v: np.asarray(v, float) / (np.linalg.norm(v) or 1)


def start(M):
    """The surfaces that only this half has."""
    M.material("yard_skin", c="yard_skin", n="yard_skin_n", color="#ffffff", tile=(1.13, 1.13))
    M.material("yard_bags", c="yard_bags", n="plaster", color="#ffffff")
    M.material("yard_soil", c="land_soil", n="land_soil_n", color="#ffffff", tile=(2.0, 2.0))


# ---------------------------------------------------------------- tools


def through(knots):
    """A smooth line through (t, value) that never swings past a knot."""
    t, v = np.array(knots, float).T
    h, d = np.diff(t), np.diff(v) / np.diff(t)
    m = np.concatenate([[d[0]], np.where(d[:-1] * d[1:] > 0, 2 * d[:-1] * d[1:] / (d[:-1] + d[1:] + 1e-12), 0), [d[-1]]])

    def at(x):
        x = np.clip(np.asarray(x, float), t[0], t[-1])
        i = np.clip(np.searchsorted(t, x, side="right") - 1, 0, len(h) - 1)
        s = (x - t[i]) / h[i]
        return v[i] * (1 + 2 * s) * (1 - s) ** 2 + m[i] * h[i] * s * (1 - s) ** 2 + v[i + 1] * s * s * (3 - 2 * s) + m[i + 1] * h[i] * s * s * (s - 1)

    return at


def spline(pts, n):
    """n + 1 points, evenly spaced, on a soft line through some."""
    Q = [V(*p) for p in pts]
    Q = [2 * Q[0] - Q[1]] + Q + [2 * Q[-1] - Q[-2]]
    out = []
    for i in range(1, len(Q) - 2):
        a, b, c, d = Q[i - 1 : i + 3]
        for t in np.linspace(0, 1, 14, endpoint=False):
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t**3))
    out = np.array(out + [Q[-2]])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(out, axis=0), axis=1))])
    q = np.linspace(0, s[-1], n + 1)
    return np.stack([np.interp(q, s, out[:, k]) for k in range(3)], 1)


def skin(M, rows, mat, tints, shut=False, around=None, open_=None):
    """A surface over rows of points, seen from the side where a row runs to the
    right and the rows go up. shut joins each row's end to its beginning.
    tints: as the points. around: how many tiles go round it. open_(i, j): leave
    out the piece above row i and to the right of point j."""
    g, c = np.asarray(rows, float), np.asarray(tints, float)
    n, m = g.shape[:2]
    tu, tv = TILE.get(M.specs[mat].get("c"), (1.0, 1.0))
    ring = np.linalg.norm(np.roll(g, -1, 1) - g, axis=2)
    wide = ring[int(ring.sum(1).argmax())]
    u = np.concatenate([[0], np.cumsum(wide)]) / tu
    if shut:
        u = u * (around or max(1, round(u[-1]))) / u[-1]
    v = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(g, axis=0), axis=2).mean(1))]) / tv
    faces, uvs = [], []
    for i in range(n - 1):
        for j in range(m if shut else m - 1):
            if open_ and open_(i, j):
                continue
            k = (j + 1) % m
            faces.append((i * m + j, i * m + k, (i + 1) * m + k, (i + 1) * m + j))
            uvs.append(((u[j], v[i]), (u[j + 1], v[i]), (u[j + 1], v[i + 1]), (u[j], v[i + 1])))
    M.mesh(g.reshape(-1, 3).tolist(), faces, mat, uvs=uvs, tint=[tuple(q) for q in np.broadcast_to(c, g.shape).reshape(-1, 3)], smooth=True)


_ICO = None


def crumb(M, R, at, r, tint="#8a6f58", rough=0.28):
    """A crumb of earth, or a small stone: twenty faces, no two alike."""
    global _ICO
    if _ICO is None:
        g = (1 + 5**0.5) / 2
        v = [(-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g), (0, -1, -g), (0, 1, -g), (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1)]
        f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
        _ICO = (np.array(v, float) / math.hypot(1, g), f)
    v, f = _ICO
    q = v * (1 + np.array([R.uniform(-rough, rough) for _ in v]))[:, None] * r * np.array([R.uniform(0.85, 1.2), 0.75, R.uniform(0.85, 1.2)])
    k = R.uniform(0.82, 1.15)
    M.mesh((q @ turn("y", R.random() * 6.28).T @ turn("x", R.uniform(-0.4, 0.4)).T + np.asarray(at, float)).tolist(), f, "yard_soil", tint=tuple(c * k for c in tint_of(tint)), smooth=True)


# ---------------------------------------------------------------- what is in the earth

ORANGE, DEEP, PALE, GREENED, EARTH = (paint(c) for c in ("#ff9a38", "#ff8226", "#ffc384", "#b8c25c", "#9c7859"))


def carrot_root(M, R, x, top, tip, r, creases, seg, sway=0.05):
    """A carrot standing in the cut. Below the ground only the half that stands
    out of it is made. Gives back where its skin is: spot(y, angle)."""
    long = top - tip
    form = through([(0, 0.24), (0.010, 0.55), (0.026, 0.83), (0.050, 0.965), (0.085, 1.0), (0.25, 0.955), (0.45, 0.83), (0.62, 0.67), (0.76, 0.48), (0.86, 0.27), (0.915, 0.13), (0.955, 0.060), (1.0, 0.014)])
    o = R.random() * 50

    def axis(t):
        return x + sway * (math.sin(t * 5.1 + o) - math.sin(o)) * (0.25 + t), CUT + sway * 0.5 * math.sin(t * 4.1 + o) * t

    def spot(y, a, out=0.0):
        t = (top - y) / long
        rr = r * float(form(t)) * (1 + 0.035 * noise(Vector((math.sin(a), y * 1.3, math.cos(a) + o)))) + out
        ax, az = axis(t)
        return V(ax + math.sin(a) * rr, y, az + math.cos(a) * rr)

    # where the folds are: close together at the shoulder, further apart below
    ys, y = [], top - long * 0.045
    while y > tip + long * 0.06:
        ys.append(y)
        y -= long / creases * R.uniform(0.45, 1.5)
    rows = [(top - long * t, 0, None) for t in (0.0, 0.006, 0.014, 0.026)]
    for a, b in zip(ys, ys[1:] + [tip + long * 0.05]):
        rows += [(a, R.uniform(0.010, 0.026), (R.random() * 6.28, R.uniform(0.9, 2.6))), ((a + b) / 2, 0, None)]
    rows += [(tip + long * k, 0, None) for k in (0.03, 0.012, 0.0)]
    rows.sort(key=lambda q: q[0])

    n, P_, C = 2 * seg, [], []
    for y, deep, arc in rows:
        t = (top - y) / long
        for j in range(n):
            a = 2 * math.pi * (j + 0.5) / n
            fold = deep * (0.25 + 0.75 * max(0, math.cos((a - arc[0]) * 0.5)) ** arc[1]) if deep else -0.006
            P_.append(spot(y, a, -fold * (r / 0.36) ** 0.5))
            k = 0.5 + 0.5 * noise(Vector((math.sin(a) * 1.6, y * 2.2, math.cos(a) * 1.6 + o)))
            c = DEEP + (ORANGE - DEEP) * min(1, k * 1.5) + (PALE - ORANGE) * max(0, k - 0.62) * 1.6
            c = c * (0.86 if deep > 0.012 else 1.0)
            # green where the light got at it, and pale down in the tail
            g = float(G.smooth(0.075, 0.020, t + 0.022 * noise(Vector((a * 1.3, y, o)))))
            c = c + (GREENED - c) * g
            c = c + (PALE * 0.9 - c) * float(G.smooth(0.84, 1.0, t)) * 0.6
            s = float(G.smooth(0.42, 0.66, noise(Vector((math.sin(a) * 2.1 + o, y * 3.0, math.cos(a) * 2.1))) + 0.22 * float(G.smooth(0.13, 0.05, abs(t - 0.08)))))
            C.append(c + (EARTH - c) * 0.60 * s * (1 - g))
    # nobody sees its back below the ground
    low = next(i for i, q in enumerate(rows) if q[0] > ground(x, CUT) - 0.20)
    skin(M, np.reshape(P_, (-1, n, 3)), "yard_skin", np.reshape(C, (-1, n, 3)), shut=True, around=2, open_=lambda i, j: i < low and math.cos(2 * math.pi * (j + 1) / n) < -0.25)
    return spot


def hairs(M, R, spot, n, y0, y1, long, tint="#e3bd92", r=0.011):
    """The fine roots at its sides, feeling their way along the cut."""
    for i in range(n):
        y = y0 + (y1 - y0) * (i + R.random() * 0.8) / n
        s = 1 if (i % 2 == 0) == (R.random() < 0.8) else -1
        a = s * math.radians(R.uniform(52, 88))
        p, q = spot(y, a, -0.01), -0.35 - R.random() * 0.5
        L, pts = long * R.uniform(0.4, 1.0), [spot(y, a, -0.01)]
        steps = max(3, round(L / 0.13))
        for k in range(steps):
            q += R.gauss(-0.05, 0.28)
            p = p + V(s * math.cos(q), math.sin(q), 0) * L / steps
            p[2] += (CUT + 0.035 - p[2]) * 0.45 + R.uniform(-0.012, 0.012)
            pts.append(p)
        w = r * R.uniform(0.6, 1.15)
        M.tube(pts, [w * (1 - 0.78 * k / steps) for k in range(steps + 1)], "plaster", seg=3, caps=False, tint=tint)
        if L > 0.55:  # it forks once
            k = steps // 2
            e = pts[k] + V(s * 0.10, -R.uniform(0.12, 0.25), 0.0)
            M.tube([pts[k], (pts[k] + e) / 2 + V(s * 0.03, 0, 0.01), e], [w * 0.5, w * 0.35, w * 0.15], "plaster", seg=3, caps=False, tint=tint)


# ---------------------------------------------------------------- the leaves of a carrot


def arch(base, heading, up, L, bend, n=10, power=1.5):
    """A line that starts `up` degrees from level and bends over by `bend`."""
    p, out, pts = V(*base), V(math.cos(heading), 0, math.sin(heading)), [V(*base)]
    for i in range(n):
        e = math.radians(up - bend * ((i + 0.5) / n) ** power)
        p = p + (out * math.cos(e) + UP * math.sin(e)) * L / n
        pts.append(p)
    return pts


def frond(R, path, heading, bare, wide, pairs, twist, r=(0.042, 0.010)):
    """One leaf of a carrot: a bare stalk, then side leaves in pairs, each of
    them feathered once more. heading: which way it bends over. twist: how far
    its blade is turned about its own rib, in degrees."""
    o, n = Plant(), 13
    Q = spline(path, n)
    w = [r[0] * (1 - i / n) ** 0.8 + r[1] for i in range(n + 1)]
    o.put(P.tube(Q, w, 5, "#a8c06a", "#749f42"))
    side0 = np.cross(UP, V(math.cos(heading), 0, math.sin(heading)))
    ca, cb, tw = paint("#28621e"), paint("#75ab38"), math.radians(twist)

    def at(s):
        i = min(int(s * n), n - 1)
        f = s * n - i
        t = unit(Q[min(i + 2, n)] - Q[max(i - 1, 0)])
        side = unit(side0 - t * (side0 @ t))
        side = side * math.cos(tw) + np.cross(t, side) * math.sin(tw)
        return Q[i] + (Q[i + 1] - Q[i]) * f, t, side, np.cross(t, side)

    def feather(p, u, w_, size, k, teeth):
        """A small leaf along u, cut so deep that only narrow lobes are left,
        and they all point forward."""
        b = 0.010 + 0.045 * size
        v, c, f = [p - w_ * b, p + w_ * b, p + u * size * 1.12], [ca * k * 0.8, ca * k * 0.8, cb * k], [(0, 1, 2)]
        for i in range(teeth):
            z, h = (i + 0.25) / (teeth + 0.60), size * (0.37 - 0.11 * i)
            q = len(v)
            v += [p + u * size * (z - 0.09), p + u * size * (z + 0.10), p + u * size * (z + 0.36) + w_ * h, p + u * size * (z + 0.36) - w_ * h]
            c += [(ca + (cb - ca) * z * 0.6) * k] * 2 + [cb * k] * 2
            f += [(q, q + 2, q + 1), (q, q + 1, q + 3)]
        o.add(v, f, c)

    shape = through([(0, 0.62), (0.16, 1.0), (0.45, 0.74), (0.75, 0.38), (1, 0.10)])
    for i in range(pairs):
        s = (i + 0.35) / pairs
        p, t, side, nn = at(bare + (1 - bare) * s * 0.985)
        for q in (-1, 1):
            l = wide * float(shape(s)) * R.uniform(0.82, 1.14)
            f = math.radians(R.uniform(30, 46) + 16 * s)
            d = unit(side * q * math.cos(f) + t * math.sin(f) + nn * R.uniform(0.02, 0.34))
            m = max(1, round(l / 0.155))
            k, sag = R.uniform(0.8, 1.15), R.uniform(0.05, 0.22)
            line = [p + d * l * j / m - UP * sag * l * (j / m) ** 2 for j in range(m + 1)]
            o.put(P.tube(line, np.linspace(0.011, 0.005, m + 1), 3, "#749f42", "#75ab38"))
            for j in range(1, m + 1):
                u = unit(line[j] - line[j - 1])
                flat = unit(np.cross(unit(np.cross(u, np.cross(nn, u))), u))
                if j == m:
                    feather(line[j] - u * 0.03, u, flat, 0.20 + 0.04 * l, k, 2)
                    continue
                size = l * 0.40 * (1 - 0.62 * j / m) * R.uniform(0.85, 1.15) + 0.045
                for z in (-1, 1):
                    e = unit(u * 0.62 + flat * z * 0.78 + nn * R.uniform(-0.1, 0.25))
                    feather(line[j], e, unit(np.cross(np.cross(u, flat), e)), size, k, 2 if size > 0.17 else 1)
    p, t, side, nn = at(0.995)
    feather(p, t, side, 0.22, 1.0, 2)
    return o


# ---------------------------------------------------------------- the great carrot

# The rope runs in a straight line from the knot round the leaves to the last
# one's teeth: ROPE(s) is a point on it, s metres from the knot.
KNOT, LAST = V(-7.415, 0.86, 2.135), V(-6.285, 0.730, 1.495)
PULL = unit(LAST - KNOT)
AWAY = unit(PULL * V(1, 0, 1))  # level, the way they lean
ASIDE = V(AWAY[2], 0, -AWAY[0])  # and away from the one who looks
ROPE = lambda s: KNOT + PULL * s


def bank(x, z):
    """How high the earth lies there that they have dug up to get at it. It is a
    good thing to stand on: one sees more, and one pulls upward."""
    a, b = KNOT + AWAY * 0.60 + ASIDE * 0.16, KNOT + AWAY * 1.96 + ASIDE * 0.01
    d = float(G.far_from([(a[0], a[2]), (b[0], b[2])], x, z))
    d *= 1 + 0.40 * noise(Vector((x * 2.3, z * 2.3, 4.0)))
    k = max(0.0, min(1.0, (0.50 - d) / 0.41))  # as steep as loose earth will lie
    k *= float(G.smooth(CUT - 0.05, CUT - 0.34, z))  # it does not fall over the edge
    return 0.40 * k * (0.6 + 0.4 * k * (3 - 2 * k)) * (1 + 0.16 * noise(Vector((x * 3.7, z * 3.7, 9.0))))


stand = lambda x, z: ground(x, z) + bank(x, z)
HEMP = ("#e3cfa2", "#c3a878", "#a98e62")
CLODS = ("#95643e", "#b98853", "#80553a", "#a6764a")


def lay(M, pts, r, n, seg=6):
    """Rope: n pieces of it along some points, its strands painted round it."""
    Q = spline(pts, n)
    c = [paint(t) for t in HEMP]
    M.tube([tuple(q) for q in Q], r, "cloth", seg=seg, tint=[tuple(c[(i + j) % len(c)]) for i in range(n + 1) for j in range(seg)])


def great_carrot(M):
    R = random.Random("carrot")
    x, top = -7.55, 0.25
    with M.part("carrot", origin=(x, ground(x, CUT), CUT)):
        M.anchor("carrot", (x, ground(x, CUT), CUT), rise=0.10)
        spot = carrot_root(M, R, x, top, -3.75, 0.36, 36, 10)
        hairs(M, R, spot, 13, -0.25, -3.4, 0.9)
        # the leaves are gathered by the rope, and spread again above it
        lean = unit(KNOT - V(x, top, CUT))
        for i in range(8):
            h, k = i * 2.4, 0.045 + 0.10 * math.sqrt(i / 8)
            b = V(x + k * 0.9 * math.cos(h), top - 0.035 - 0.25 * k * k, CUT + k * 0.9 * math.sin(h))
            q = KNOT + V(math.cos(h) * k, 0.02 * (i % 3 - 1), math.sin(h) * k) * 0.72
            # those on the right go straight up: behind them stands the one who minds the patch
            right = max(0, math.cos(h))
            out = math.atan2(0.62 * math.sin(h) - 0.10, 0.62 * math.cos(h) + 0.12)
            path = [b, (b + q) / 2 + V(math.cos(h), 0, math.sin(h)) * 0.045, q] + arch(q, out, 78 - 90 * k + 22 * right, R.uniform(4.0, 5.0) - 0.45 * right, (R.uniform(26, 52) + 120 * k) * (1 - 0.72 * right), n=8)[1:]
            M.grow(frond(R, path, out, bare=0.36 + 0.13 * right, wide=R.uniform(0.85, 1.05) * (1 - 0.30 * right), pairs=8 if right < 0.4 else 7, twist=R.uniform(15, 50) * (1 if R.random() < 0.5 else -1)))
        for i in range(5):  # what is left of last month's
            h = 0.9 + i * 1.26
            b = V(x + 0.16 * math.cos(h), top - 0.05, CUT + 0.16 * math.sin(h))
            M.tube([b, b + V(0.05 * math.cos(h), 0.05, 0.05 * math.sin(h)), b + V(0.10 * math.cos(h), 0.05 + R.uniform(0, 0.04), 0.10 * math.sin(h))], [0.027, 0.019, 0.010], "plaster", seg=5, tint=["#a9b06a"] * 5 + ["#b79a68"] * 5 + ["#8a6a45"] * 5)
        # three turns of the rope, and the knot
        a, b = unit(np.cross(lean, V(0, 0, 1))), lean
        c = np.cross(a, b)
        turns = [KNOT + (a * math.cos(q) + c * math.sin(q)) * (0.163 + 0.006 * math.sin(3 * q)) + b * (-0.075 + 0.050 * q / 6.283) for q in np.linspace(-0.3, 3 * 6.283 + 0.1, 40)]
        lay(M, turns, 0.025, 54, seg=6)


# ---------------------------------------------------------------- the three who pull


class Puller:
    """One of them: heels on the ground, beside the rope, leaning back. Inside
    it y goes up along the body and z toward the carrot. When they heave, each
    turns about the heels; with a pivot deep below them, one slides instead.
    Their hands slip along the rope then, so it is lit as if they let go of it."""

    def __init__(self, M, n, heel, tilt, scale, beside, degrees, deep=0.0):
        self.M, self.n, self.tilt, self.scale = M, n, tilt, scale
        at = ROPE(heel / (PULL @ AWAY)) + ASIDE * beside
        self.heel = (at[0], stand(at[0], at[2]), at[2])
        self.pivot = (at[0], self.heel[1] - deep, at[2])
        self.turn = math.degrees(math.atan2(-AWAY[0], -AWAY[2]))
        self.axis = [round(float(c), 4) for c in np.cross(UP, AWAY)]
        self.degrees = degrees

    def __enter__(self):
        M = self.M
        self.inside = [M.part(f"puller_{self.n}", origin=self.pivot, moves=True), M.at(self.heel, (0, self.turn, 0)), M.at((0, 0, 0), (-self.tilt, 0, 0), self.scale)]
        self.inside[0].__enter__()
        M.anchor(f"puller_{self.n}", self.pivot, axis=self.axis, degrees=self.degrees)
        for c in self.inside[1:]:
            c.__enter__()
        return self

    def __exit__(self, *e):
        for c in self.inside[::-1]:
            c.__exit__(*e)

    def here(self, p):
        """A point of the garden, as this one sees it."""
        return self.M._m().inverted() @ Vector(p)

    def under(self, x, z):
        """How high the earth is at a place beside the heels."""
        p = self.M._m() @ Vector((x, 0, z))
        return stand(p.x, p.z) - self.heel[1]


def grip(M, who, s, shoulder, r, tint):
    """An arm, straight with the strain, and a fist round the rope."""
    b = who.here(ROPE(s))
    a = Vector(shoulder)
    M.tube([a, (a + b) / 2, b], [r * 1.15, r, r * 0.92], "white_gloss", seg=8, tint=tint, smooth_path=3)
    M.ball(r * 1.85, b, "skin", seg=10, rings=7, squash=0.86)


def grandfather(M):
    """He has done this before. He has not done one of this size."""
    with Puller(M, 0, 0.56, 25, 1.0, 0.175, 12) as me:
        with M.at((0, 0, 0.170)):
            blue, cream, wool = "#3f6fb0", "#f6e7c4", "#2c4a7c"
            pegs.peg(M, body=(blue, blue, wool), bands=[wool] * 7 + ["#f0c35a", "#f0c35a", blue, blue, blue, blue, blue, blue, "#ffffff", "#ffffff"])
            for s in (-1, 1):  # his braces, crossed behind
                P_ = [(s * 0.072, 0.300, 0.131), (s * 0.085, 0.45, 0.112), (s * 0.088, 0.58, 0.096), (s * 0.072, 0.668, 0.058), (s * 0.045, 0.672, -0.062), (-s * 0.005, 0.58, -0.128), (-s * 0.062, 0.45, -0.126), (-s * 0.078, 0.300, -0.126)]
                M.tube(P_, 0.0125, "cloth", seg=5, tint="#f0c35a", smooth_path=3)
                for z in (P_[0], P_[-1]):
                    M.ball(0.016, (z[0], z[1] + 0.012, z[2] * 1.05), "brass", seg=7, rings=5)
            # a spotted handkerchief hangs out of his pocket
            M.sheet(lambda s, t: (-0.10 - 0.055 * s - 0.02 * math.sin(t * 5), 0.26 - 0.17 * t + 0.02 * math.sin(s * 6), -0.118 + 0.05 * s - 0.03 * t - 0.012 * math.sin(s * 9 + t * 3)), 5, 5, "cloth",
                    tint=lambda s, t: srgb("#fff2d8") if (round(s * 5) + round(t * 5)) % 3 == 0 else srgb("#d9647f"), two_sided=True, thick=0.006)
            with M.at((0, 0.885, 0.012), (17, 8, 0)):
                pegs.head(M, (0, 0, 0))
                # a cap, and the moustache he keeps under it
                M.lathe([(0.158, 0.018), (0.170, 0.040), (0.176, 0.070), (0.160, 0.112), (0.110, 0.142), (0.030, 0.154), (0, 0.155)], (0, 0.018, -0.006), "cloth", seg=20, rot=(-13, 0, 4), tint=["#8a6a42", "#a98552", "#b08c58", "#b08c58", "#a98552", "#9c7a4a", "#8a6a42"])
                M.ball(0.014, (0.011, 0.176, -0.041), "cloth", seg=7, rings=5, tint="#8a6a42")
                with M.at((0, 0.068, 0.118), (14, 0, 4)):
                    M.lathe([(0, -0.009), (0.088, -0.006), (0.094, 0.0), (0.086, 0.007), (0, 0.012)], (0, 0, 0), "cloth", seg=16, tint="#97754a")
                for s in (-1, 1):
                    M.ball(0.036, (s * 0.036, -0.043, 0.136), "white_gloss", seg=9, rings=6, rot=(0, s * 20, s * -24), squash=0.56, tint="#f4f1ea")
                    M.ball(0.022, (s * 0.074, -0.060, 0.122), "white_gloss", seg=8, rings=5, rot=(0, s * 30, s * -42), squash=0.56, tint="#f4f1ea")
                    M.ball(0.027, (s * 0.143, 0.000, -0.012), "skin", seg=8, rings=6, squash=1.2)
                    for k in range(4):  # the hair he has left
                        M.ball(0.030, (s * (0.128 - 0.030 * k), -0.030 - 0.006 * k, -0.062 - 0.024 * k), "white_gloss", seg=6, rings=5, tint="#ece8df")
                M.ball(0.024, (0, -0.014, 0.150), "skin", seg=8, rings=6, tint="#f7c2a2")
            grip(M, me, 0.32, (-0.112, 0.590, 0.050), 0.026, cream)
            grip(M, me, 0.45, (0.112, 0.600, 0.040), 0.026, cream)


def girl(M):
    """She pulls harder than she looks."""
    with Puller(M, 1, 0.99, 30, 0.74, 0.135, 12) as me:
        with M.at((0, 0, 0.170)):
            pink, cream, sea = "#f191a9", "#fff3da", "#2f9c9a"
            pegs.peg(M, body=(pink, cream, sea), bands=[sea, sea, sea, sea, sea, pink, pink, cream, cream, pink, pink, pink, pink, pink, cream, "#ffffff", "#ffffff"])
            for k in range(12):  # dots on the skirt
                a = k * 0.5236
                M.ball(0.011, (math.sin(a) * 0.1755, 0.050 + 0.022 * (k % 2), math.cos(a) * 0.1755), "white_gloss", seg=5, rings=3, tint=cream)
            hair = "#ffc658"
            with M.at((0, 0.885, 0.010), (21, -7, 0)):
                pegs.head(M, (0, 0, 0), hair="bowl", tint=hair)
                down = (M._m().to_3x3().inverted() @ Vector((0, -1, 0))).normalized()
                for s in (-1, 1):  # her plaits hang straight down, however she leans
                    p = Vector((s * 0.146, -0.006, -0.050))
                    for k in range(6):
                        M.ball(0.034 - 0.0025 * k, p + Vector((s * 0.008 * math.sin(k * 3.1), 0, 0.006 * math.cos(k * 3.1))), "white_gloss", seg=6, rings=5, tint=hair, squash=1.1)
                        p = p + down * 0.045 + Vector((s * 0.004, 0, 0))
                    for z in (-1, 1):
                        M.ball(0.020, p + Vector((z * 0.019, 0.004, 0)), "cloth", seg=7, rings=5, tint="#3f8fd0", squash=0.7)
                    M.ball(0.018, p + down * 0.030, "white_gloss", seg=7, rings=5, tint=hair, squash=1.4)
            grip(M, me, 0.74, (-0.112, 0.590, 0.050), 0.027, pink)
            grip(M, me, 0.86, (0.112, 0.600, 0.040), 0.027, pink)


MOUSE = 1.36  # 0.19 high, sitting up


def mouse(M, at, paws, tail, look, rot=(0, 0, 0)):
    """A mouse, its nose toward z. paws: where its hands are, in its own measure."""
    fur, pale = "#cdbda9", "#f3eadb"
    with M.at(at, rot, MOUSE):
        M.lathe([(0, 0), (0.034, 0.003), (0.043, 0.026), (0.038, 0.058), (0.022, 0.088), (0, 0.094)], (0, 0, 0), "white_gloss", seg=9, tint=fur)
        M.ball(0.027, (0, 0.036, 0.022), "white_gloss", seg=7, rings=4, tint=pale, squash=1.3)
        with M.at((0, 0.105, 0.008), (look[0], look[1], 0)):
            M.lathe([(0, -0.030), (0.025, -0.018), (0.028, 0.006), (0.014, 0.038), (0, 0.052)], (0, 0, 0.006), "white_gloss", seg=9, rot=(90, 0, 0), tint=[fur, fur, fur, pale, pale])
            M.ball(0.0064, (0, 0.002, 0.060), "white_gloss", seg=5, rings=4, tint="#d98590")
            for s in (-1, 1):
                M.ball(0.0054, (s * 0.0178, 0.012, 0.022), "black_gloss", seg=5, rings=4)
                M.lathe([(0.021, 0.0), (0.022, 0.005), (0, 0.002)], (s * 0.024, 0.028, -0.008), "white_gloss", seg=8, rot=(62, s * 24, s * -30), tint=[fur, fur, "#eab7b0"])
                M.lathe([(0, -0.001), (0.021, 0.0)], (s * 0.024, 0.028, -0.008), "white_gloss", seg=8, rot=(62, s * 24, s * -30), tint=fur)
        for s, p in zip((-1, 1), paws):
            M.tube([(s * 0.026, 0.070, 0.014), ((s * 0.034 + p[0]) / 2, (0.064 + p[1]) / 2 - 0.006, (0.018 + p[2]) / 2), p], [0.0085, 0.0075, 0.007], "white_gloss", seg=4, tint=fur, caps=False)
            M.ball(0.0095, p, "white_gloss", seg=5, rings=4, tint="#eab7b0")
            M.ball(0.014, (s * 0.022, 0.007, 0.026), "white_gloss", seg=6, rings=4, tint="#eab7b0", squash=0.6)
        M.tube(list(tail), [0.0065, 0.005, 0.0025], "white_gloss", seg=4, tint="#d8a79d", smooth_path=2)


def dog(M):
    """He has the end of it between his teeth, and is enjoying himself. Behind
    him is the one who will make the difference."""
    wood, dark, collar = "#ffd9a0", "#7b4a2c", "#3f8fd0"
    with Puller(M, 2, 1.705, 0, 1.0, 0.0, 2.4, deep=1.2) as me:
        mouth = me.here(LAST)
        head = mouth + Vector((0, -0.020, -0.098))
        rump, chest = Vector((0, 0.190, -0.075)), Vector((0, 0.262, 0.175))
        d = (chest - rump).normalized()
        slope = math.degrees(math.atan2(d.z, d.y))
        M.lathe([(0, -0.02), (0.045, -0.012), (0.068, 0.020), (0.074, 0.070), (0.064, 0.130), (0.070, 0.185), (0.084, 0.235), (0.074, 0.285), (0.040, 0.310), (0, 0.316)], tuple(rump), "pine", seg=16, rot=(slope, 0, 0), tint=[wood] * 10)
        M.ball(0.058, (0.008, 0.234, 0.016), "white_gloss", seg=12, rings=8, tint=dark)  # a spot
        M.tube([chest + Vector((0, 0.01, -0.02)), (chest + head) / 2 + Vector((0, 0.012, -0.012)), head], [0.056, 0.046, 0.050], "pine", seg=10, tint=wood, smooth_path=2)
        n = (head - chest).normalized()
        c = (chest * 0.52 + head * 0.48) + Vector((0, 0.006, -0.006))
        M.lathe([(0.053, -0.011), (0.059, -0.008), (0.059, 0.008), (0.053, 0.011)], tuple(c), "cloth", seg=14, rot=(math.degrees(math.atan2(n.z, n.y)), 0, 0), tint=collar)
        M.ball(0.014, c + Vector((0, -0.045, 0.045)), "brass", seg=8, rings=6, squash=1.2)
        # the head is turned up along the rope, and its jaws are round it
        up = math.degrees(math.asin(-PULL[1]))
        with M.at(tuple(head), (-up, 0, 0)):
            M.ball(0.072, (0, 0.010, -0.005), "pine", seg=14, rings=10, tint=wood, squash=0.95)
            M.lathe([(0.046, 0.0), (0.040, 0.05), (0.034, 0.088), (0.022, 0.102), (0, 0.105)], (0, 0.018, 0.030), "pine", seg=11, rot=(92, 0, 0), tint=wood)
            M.lathe([(0.034, 0.0), (0.030, 0.045), (0.022, 0.078), (0, 0.083)], (0, -0.028, 0.028), "pine", seg=10, rot=(97, 0, 0), tint="#f2c98e")
            M.ball(0.0165, (0, 0.046, 0.128), "black_gloss", seg=8, rings=6, squash=0.8)
            for s in (-1, 1):
                M.ball(0.0115, (s * 0.034, 0.046, 0.048), "black_gloss", seg=7, rings=5)
                # his ears fly out behind him
                M.sheet(lambda a, b, s=s: (s * (0.050 + 0.030 * b + 0.012 * math.sin(a * 3.14)), 0.052 - 0.050 * b + 0.030 * math.sin(b * 2.6), -0.020 - 0.125 * b + 0.052 * (a - 0.5) * (1.1 - 0.75 * abs(b - 0.55))), 4, 5, "cloth", tint=dark, two_sided=True, thick=0.008)
        # and the last of the rope hangs out at the side
        q = mouth + Vector((0.0, 0.0, -0.035))
        lay(M, [q, q + Vector((-0.045, -0.006, 0.0)), q + Vector((-0.062, -0.055, 0.006)), q + Vector((-0.058, -0.115, -0.004))], 0.0185, 8, seg=5)
        for s in (-1, 1):
            for a, b, c_ in ((Vector((s * 0.048, 0.225, 0.160)), Vector((s * 0.060, 0.120, 0.262)), Vector((s * 0.070, 0.022, 0.345))), (Vector((s * 0.046, 0.180, -0.050)), Vector((s * 0.062, 0.095, -0.012)), Vector((s * 0.066, 0.022, 0.010)))):
                c_.y += me.under(c_.x, c_.z) - 0.004
                M.tube([a, b, c_], [0.027, 0.020, 0.018], "pine", seg=8, tint=wood, smooth_path=2)
                M.ball(0.027, c_ + Vector((0, -0.006, 0.012)), "pine", seg=9, rings=6, tint=dark, squash=0.72)
        back = rump.z - 0.227  # the one behind him, who has hold of his tail
        sits = me.under(0.006, back)
        tail = [rump + Vector((0, 0.018, -0.015)), rump + Vector((0, 0.022, -0.080)), Vector((0.003, (rump.y + sits + 0.190) / 2, back + 0.065)), Vector((0.006, sits + 0.172, back - 0.030))]
        M.tube(tail, [0.019, 0.016, 0.012, 0.009], "pine", seg=7, tint=wood, smooth_path=2)
        mouse(M, (0.006, sits, back), ((-0.012, 0.118, 0.045), (0.012, 0.112, 0.062)), ((0, 0.02, -0.04), (0.02, 0.05, -0.08), (-0.01, 0.075, -0.13)), (-14, 12), rot=(-27, 0, 0))


def rope(M):
    with M.part("rope", origin=tuple(KNOT)):
        M.anchor("rope", tuple(KNOT), to=[round(float(c), 4) for c in LAST])
        n = unit(np.cross(PULL, UP))
        L = float(np.linalg.norm(LAST - KNOT))
        # the knot sits where the rope leaves the leaves
        k = KNOT + PULL * 0.17
        q = [k + unit(V(math.sin(a * 2), math.cos(a * 3), math.sin(a * 3 + 1))) * 0.034 for a in np.linspace(0, 6.1, 13)]
        lay(M, q, 0.022, 22, seg=5)
        # it goes on behind his teeth: when they heave, it is longer from here to there
        lay(M, [ROPE(0.12), ROPE(0.5), ROPE(1.0), ROPE(L + 0.09)], 0.0235, 54, seg=6)
        e = ROPE(0.20) + n * 0.02
        lay(M, [e, e + V(0.03, -0.05, 0.05), e + V(0.02, -0.16, 0.06), e + V(0.05, -0.24, 0.05)], 0.018, 8, seg=5)


def dug(M):
    """What came up when they dug: a bank of loose earth. The large clods have
    rolled the furthest."""
    R = random.Random("dug")
    n, m, a, b = 26, 12, 0.02, 2.62
    at = lambda s, f: KNOT + AWAY * s + ASIDE * f
    heels = [at(s, f) for s, f in ((0.55, 0.175), (0.98, 0.135), (1.36, 0.07), (1.36, -0.07), (1.70, 0.07), (1.70, -0.07), (2.00, 0.0))]
    v, c, high = [], [], []
    for i in range(n + 1):
        for j in range(m + 1):
            p = at(a + (b - a) * i / n, 0.68 - 1.24 * j / m)
            p[2] = min(p[2], CUT - 0.05)
            h = bank(p[0], p[2])
            rag = (0.085 * noise(Vector((p[0] * 7.5, p[2] * 7.5, 1.0))) + 0.050 * noise(Vector((p[0] * 3.1, p[2] * 3.1, 5.0)))) * min(1, h * 9) * float(G.smooth(0.10, 0.28, abs(0.56 - 1.24 * j / m)))
            v.append((p[0], ground(p[0], p[2]) + (h + rag if h > 0.004 else -0.03), p[2]))
            high.append(h)
            dry = 0.5 + 0.9 * noise(Vector((p[0] * 4.1, p[2] * 4.1, 6.0))) + 0.35 * h / 0.4
            under = 1 - 0.55 * max(math.exp(-(((p - q) * V(1, 0, 1) @ (p - q)) / 0.016)) for q in heels)
            c.append(tuple((q + (w - q) * max(0, min(1, dry))) * under for q, w in zip(srgb("#7c4e30"), srgb("#c79562"))))
    w = m + 1
    quads = [(k, k + 1, k + w + 1, k + w) for k in (i * w + j for i in range(n) for j in range(m))]
    quads = [q for q in quads if max(high[k] for k in q) > 0.004]
    M.mesh(v, quads, "yard_soil", tint=c, smooth=True, uvs=[[((k // w) * 0.05, (k % w) * 0.05) for k in q] for q in quads])
    for s, f, r in ((0.27, 0.08, 0.062), (0.79, -0.10, 0.050), (0.77, 0.26, 0.075), (1.19, -0.10, 0.056), (1.21, 0.20, 0.070), (1.53, 0.16, 0.054), (1.87, 0.10, 0.048), (2.28, 0.05, 0.072), (2.22, -0.15, 0.050),
                    (0.58, -0.17, 0.070), (0.93, -0.24, 0.092), (1.33, -0.21, 0.066), (1.50, -0.30, 0.085), (1.78, -0.20, 0.078), (2.04, -0.26, 0.060)):
        p = at(s, f)  # the ones that did not break, between their feet and down the side
        crumb(M, R, (p[0], stand(p[0], p[2]) + r * 0.12, p[2]), r, tint=R.choice(CLODS), rough=0.34)
    for i in range(26):
        s, k = R.uniform(0.25, 2.45), R.random()
        front = R.random() < 0.72
        p = at(s, 0.12 - (0.20 + 0.36 * k) * (1 if front else -1))
        r = R.uniform(0.020, 0.038) + 0.040 * k * k
        if p[2] < CUT - 0.10:
            crumb(M, R, (p[0], stand(p[0], p[2]) + r * 0.32, p[2]), r, tint=R.choice(CLODS), rough=0.34)


def skids(M):
    """Where their heels have slid: for every hand's breadth it comes up, they
    have given way twice."""
    R = random.Random("skids")
    for heel, beside, width, long in ((0.56, 0.175, 0.20, 0.30), (0.99, 0.135, 0.16, 0.30)):
        skid(M, R, ROPE((heel - 0.02) / (PULL @ AWAY)) + ASIDE * beside, width, long)


def skid(M, R, heel, width, long):
    """The mark of one pair of heels: two low walls, and what they pushed up."""

    def at(s, t):
        u, v = s * 2 - 1, t  # across, and from the front to the heels
        p = heel - AWAY * (long * (1 - v) - 0.07 * (v > 0.99)) - ASIDE * u * width * (0.62 + 0.05 * math.sin(v * 9))
        wall = math.exp(-(((abs(u) - 0.80) / 0.22) ** 2)) * 0.030 * min(1, v * 2.2) + 0.050 * math.exp(-(((v - 0.93) / 0.10) ** 2)) * max(0, 1 - abs(u) ** 3)
        rag = 0.5 + 0.9 * abs(noise(Vector((p[0] * 9, p[2] * 9, 3))))
        edge = min(1, (1 - abs(u)) * 5, v * 6, (1.0001 - v) * 30)
        return (p[0], stand(p[0], p[2]) - 0.014 + edge * (0.018 + wall * rag), p[2])

    M.sheet(at, 8, 9, "yard_soil", tint=lambda s, t: tuple(srgb("#80583c")[k] * (0.72 + 0.4 * abs(s * 2 - 1)) for k in range(3)))
    for _ in range(5):
        p = heel + AWAY * R.uniform(0.02, 0.14) + ASIDE * R.uniform(-0.7, 0.7) * width
        crumb(M, R, (p[0], stand(p[0], p[2]) + 0.012, p[2]), R.uniform(0.018, 0.038), tint="#80583c")


def cracked(M):
    """The ground round the great carrot gives way: it has risen, and come apart
    in clods."""
    R, x, r0 = random.Random("cracked"), -7.55, 0.345
    n, m = 22, 5

    def heap(a, k):
        """How high the earth stands at the angle a, from the carrot (0) outward (1)."""
        rag = noise(Vector((math.cos(a) * 2.4, math.sin(a) * 2.4, k * 2.1)))
        cleft = 0.55 if math.sin(a * 9 + 1.5) > 0.80 and k < 0.9 else 1
        return 0.150 * (1 - k) ** 1.15 * (1 + 0.8 * rag) * cleft * (1 if k < 1 else 0)

    def at(i, j):
        a, k = math.pi * (1 + i / n), max(j, 0) / m
        d = r0 - 0.06 * (j < 0) + k * (0.50 + 0.10 * math.sin(a * 5 + 1))
        px, pz = x + math.cos(a) * d, CUT + math.sin(a) * d
        return (px, ground(px, pz) + heap(a, k) * (j >= 0) - 0.012 * (j == m) - 0.05 * (j < 0), pz)

    w = m + 2  # from the crack beside the carrot (-1) out to where nothing has moved
    v = [at(i, j) for i in range(n + 1) for j in range(-1, m + 1)]
    deep, dry = srgb("#7d5639"), srgb("#b78b60")
    c = [tuple(p * 0.6 if j < 0 else p + (q - p) * min(1, 0.15 + j / m * 1.1) for p, q in zip(deep, dry)) for i in range(n + 1) for j in range(-1, m + 1)]
    M.mesh(v, [(k, k + w, k + w + 1, k + 1) for k in (i * w + j for i in range(n) for j in range(w - 1))], "yard_soil", tint=c, smooth=True)
    for i in (0, n):  # where it is cut off
        top = [at(i, j) for j in range(m + 1)]
        q = [(p[0], p[1], CUT + 0.002) for p in top] + [(p[0], ground(p[0], CUT) - 0.03, CUT + 0.002) for p in top]
        f = [(j + m + 1, j + m + 2, j + 1, j) for j in range(m)]
        M.mesh(q, f if i == n else [u[::-1] for u in f], "yard_soil", tint=[deep] * len(q))
    for i in range(34):  # the clods, large ones close by
        a, k = math.pi * (1 + (i + R.random()) / 34), R.random() ** 1.3
        d = r0 + 0.05 + k * 0.58
        r = (0.075 if i % 4 == 0 else 0.046 if i % 2 else 0.028) * R.uniform(0.8, 1.2) * (1 - 0.35 * k)
        px, pz = x + math.cos(a) * d, min(CUT - r * 0.7, CUT + math.sin(a) * d)
        crumb(M, R, (px, ground(px, pz) + heap(a, min(k, 1)) + r * 0.30, pz), r, tint=R.choice(CLODS), rough=0.34)


def small_carrot(M):
    R = random.Random("small carrot")
    x, top = -8.40, 0.13
    spot = carrot_root(M, R, x, top, -3.25, 0.255, 28, 9, sway=0.085)
    hairs(M, R, spot, 11, -0.25, -2.9, 0.7)
    # its leaves go straight up, so that what is behind them can be seen
    for i, (h, up, L, bend) in enumerate(((1.9, 87, 5.3, 16), (-0.5, 84, 5.0, 30), (3.0, 83, 5.0, 26), (0.9, 79, 4.5, 44), (4.3, 80, 4.9, 34))):
        k = 0.055 if i else 0.01
        b = V(x + k * math.cos(h), top - 0.02, CUT + k * math.sin(h))
        M.grow(frond(R, arch(b, h, up, L, bend), h, bare=0.44, wide=(0.95, 0.85, 0.80, 0.74, 0.8)[i], pairs=7, twist=(10, 40, -35, -20, 30)[i], r=(0.034, 0.009)))


# ---------------------------------------------------------------- radishes


def radish_root(M, R, at, r, tail, seg=18):
    """Round as an apple, with a tail like a mouse's. at: the middle of its round
    part. Gives back where its crown is."""
    o = R.random() * 40
    form = [(0.0, 0.94), (0.16, 0.99), (0.42, 0.965), (0.68, 0.80), (0.88, 0.54), (0.985, 0.18), (1.0, -0.12), (0.955, -0.42), (0.80, -0.70), (0.55, -0.92), (0.30, -1.08), (0.165, -1.24), (0.105, -1.46)]
    rows, tints = [], []
    a, b = paint("#ee4f80"), paint("#fff4ee")
    low = lambda y: max(0, -y / r - 1.1)
    bend = lambda y: V(0.10 * r * math.sin(y * 2.2 / r + o) * low(y), y, 0.06 * r * math.sin(y * 1.7 / r + 1 + o) * low(y))
    for w, y in form[::-1]:
        row, tint = [], []
        c0 = V(*at) + bend(y * r)
        for j in range(seg):
            q = 2 * math.pi * j / seg
            k = 1 + 0.035 * noise(Vector((math.sin(q) * 1.1, y * 1.1, math.cos(q) * 1.1 + o)))
            row.append(c0 + V(math.sin(q) * w * r * k, y * r * (k - 1) * (y > -1), math.cos(q) * w * r * k))
            g = float(G.smooth(-0.62, -1.02, y + 0.16 * noise(Vector((q * 1.2, y * 2, o)))))
            c = a * (0.94 + 0.12 * noise(Vector((q * 2, y * 2.5, o)))) + (b - a) * g
            d = float(G.smooth(0.25, 0.6, noise(Vector((math.sin(q) * 2.4 + o, y * 3.1, math.cos(q) * 2.4)))))
            c = c + (EARTH - c) * d * 0.55 * (1 if y < 0.5 else 0.2)
            tint.append(c * (0.80 if y > 0.95 else 1))
        rows.append(row)
        tints.append(tint)
    skin(M, rows, "white_gloss", tints, shut=True)
    n = 13
    line = [V(*at) + bend(y) for y in np.linspace(-1.40 * r, -tail, n + 1)]
    M.tube([tuple(p) for p in line], [r * (0.112 * (1 - i / n) ** 0.9 + 0.010) for i in range(n + 1)], "white_gloss", seg=7, tint=[tuple(b * (1 - 0.10 * (i % 3 == 0))) for i in range(n + 1) for _ in range(7)])
    return V(at[0], at[1] + 0.93 * r, at[2])


def radish_leaf(R, path, heading, wide, twist, r=0.045, veins=6):
    """Two pairs of small lobes, and a large one at the end. Every vein runs out
    into a tooth, and between the veins the leaf is puffed up."""
    o = Plant()
    form = through([(0.58, 0.30), (0.65, 0.74), (0.74, 0.98), (0.83, 1.0), (0.92, 0.74), (1.0, 0.05)])
    # where along the leaf, how wide, whether on a vein, and how far the vein slants
    rows = [(0.27, 0.05, 1, 0), (0.32, 0.27, 1, 0), (0.365, 0.24, 0, 0), (0.405, 0.08, 1, 0), (0.47, 0.42, 1, 0.1), (0.53, 0.35, 0, 0.1), (0.57, 0.20, 1, 0.1)]
    for i in range(veins):
        s, e = (0.61 + 0.345 * (i + k) / veins for k in (0, 0.55))
        rows += [(s, float(form(s)) * 1.04, 1, 0.38), (e, float(form(e)) * 0.94, 0, 0.38)]
    rows.append((1.0, 0.0, 1, 0))
    Q = spline(path, 28)
    side0 = np.cross(UP, V(math.cos(heading), 0, math.sin(heading)))
    ca, cb, pale, tw = paint("#3b7426"), paint("#7fae3e"), paint("#d3e2a4"), math.radians(twist)
    v, t, f, k0 = [], [], [], R.uniform(0.85, 1.1)
    for s, w, vein, slant in rows:
        q = s * 28
        j = min(int(q), 27)
        p = Q[j] + (Q[j + 1] - Q[j]) * (q - j)
        d = unit(Q[min(j + 2, 28)] - Q[max(j - 1, 0)])
        side = unit(side0 - d * (side0 @ d))
        side = side * math.cos(tw) + np.cross(d, side) * math.sin(tw)
        n = np.cross(d, side)
        for u in (-1, -0.52, 0, 0.52, 1):
            ww = wide * w * (1 + R.uniform(-0.05, 0.05)) * u
            half = abs(u) == 0.52
            lift = 0.22 * abs(ww) + 0.055 * wide * math.sin(s * 23 + u * 2.2) * abs(u) * (w > 0.2) + half * wide * w * (-0.030 if vein else 0.045)
            v.append(p + side * ww + n * lift + d * slant * abs(ww))
            c = ca + (cb - ca) * (0.25 + 0.55 * s + 0.2 * abs(u))
            t.append((c + (pale - c) * 0.30 if vein and half else c * (0.90 if half else 1.0)) * k0)
    for i in range(len(rows) - 1):
        for j in range(4):
            q = i * 5 + j
            f.append((q, q + 1, q + 6, q + 5))
    o.add(v, f, t)
    m = 9
    o.put(P.tube([Q[round(28 * 0.96 * i / m)] for i in range(m + 1)], [r * (1 - 0.82 * i / m) for i in range(m + 1)], 5, "#e79ab0", "#c3d58c"))
    return o


def radishes(M):
    R = random.Random("radish")
    for x, r, tail, leaves in ((-9.62, 0.285, 1.42, ((-0.95, 82, 2.9, 50), (1.85, 72, 2.5, 84), (3.3, 78, 2.3, 66), (2.2, 87, 2.4, 20), (4.5, 80, 2.2, 60))),
                               (-9.02, 0.255, 1.36, ((-0.5, 82, 2.5, 48), (1.45, 76, 2.6, 84), (3.95, 80, 2.4, 52), (-1.5, 84, 2.6, 46)))):
        crown = radish_root(M, R, (x, 0.175 - r * 0.93, CUT), r, tail)
        hairs(M, R, lambda y, a, out=0.0: V(x + math.sin(a) * 0.03, y, CUT + 0.02), 5, -r * 2.3, -r * 4.2, 0.34, tint="#f3dccb", r=0.008)
        for h, up, L, bend in leaves:
            b = crown + V(0.045 * math.cos(h), -0.01, 0.045 * math.sin(h))
            M.grow(radish_leaf(R, arch(b, h, up, L, bend, n=9, power=1.7), h, wide=R.uniform(0.34, 0.42), twist=R.uniform(-25, 25)))


# ---------------------------------------------------------------- the pea

PEA = (-9.85, 0.70)
POD = ("#5f9a3c", "#a9cf62")


def pod(R, L, w, thick, bow):
    """Shut, with six peas in it: it hangs from the origin, its seams to the left
    and right."""
    o, n, m = Plant(), 15, 8
    v, t = [], []
    ca, cb = (paint(c) for c in POD)
    for i in range(n + 1):
        s = i / n
        ww = w * min(1, (s * 7 + 0.10)) ** 0.6 * min(1, (1 - s) * 6.5 + 0.03) ** 0.75
        lump = 1 + 0.42 * math.sin((s - 0.07) / 0.86 * 6 * 2 * math.pi - 1.57) * (0.05 < s < 0.95)
        for j in range(m):
            q = 2 * math.pi * j / m
            x, z = math.cos(q) * ww, math.sin(q) * min(thick * lump, ww * 0.9 + 0.01)
            v.append((x + bow * L * math.sin(s * math.pi), -s * L, z))
            t.append((ca + (cb - ca) * (0.25 + 0.6 * abs(math.sin(q)) * (0.55 + 0.45 * lump / 1.4))) * (1.0 if j % (m // 2) else 1.18))
    f = [(i * m + j, (i + 1) * m + j, (i + 1) * m + (j + 1) % m, i * m + (j + 1) % m) for i in range(n) for j in range(m)]
    o.add(v, f, t)
    o.put(P.tube([(0, -L + 0.01, 0), (0.02, -L - 0.05, 0), (0.055, -L - 0.085, 0)], [0.013, 0.008, 0.004], 4, POD[1], "#c9c48a"))
    return o.put(calyx(R))


def calyx(R, size=0.15):
    o = Plant()
    for i in range(5):
        o.put(P.leaf(size, size * 0.55, "#4c8a3e", "#86b560", 0.1, 0.1, 2), (0, 0.02, 0), turn("y", i * 1.2566 + R.random() * 0.3) @ turn("z", -1.05))
    return o


def pea_flower(R, size):
    """A butterfly of a flower: a pale banner, two dark wings, and a keel. It
    looks along +x."""
    o = Plant()
    ca, cb = paint("#f6b9d2"), paint("#fff0f4")
    for s in (-1, 1):  # the banner, folded in the middle and bent back at its edge
        v, t, f = [], [], []
        for i in range(6):
            for j in range(5):
                q, k = i / 5, j / 4 * 1.75 - 0.15
                r = 0.27 * size * (1 + 0.10 * math.sin(k * 2.4) - 0.16 * math.exp(-((k / 0.25) ** 2)))
                v.append((size * (0.07 * math.sin(q * 2.6) - 0.10 * q * q * (0.3 + math.sin(max(k, 0)))), r * q * math.cos(k) + 0.02, s * r * q * math.sin(k) * 1.12))
                t.append(ca * (0.74 + 0.26 * q) + (cb - ca) * q * q * 0.75)
        for i in range(5):
            for j in range(4):
                n = i * 5 + j
                f.append((n, n + 1, n + 6, n + 5))
        o.add(v, f, t, "petal")
        o.put(P.petal(0.21 * size, 0.18 * size, 0.3, 0.1, "#b43c7c", "#94306c", 4, 0.6, 0), (0.0, 0.0, s * 0.02), turn("y", -s * 0.28) @ turn("x", s * 1.15) @ turn("z", 0.10))
    o.put(P.petal(0.14 * size, 0.09 * size, 0.5, -0.2, "#f2e3e0", "#f7d5e2", 2, 0.5, 0), (0.0, -0.015, 0))
    return o.put(calyx(R, 0.10 * size), how=turn("z", -1.3))


def tendril(p, d, L, turns):
    """A thread that feels for something to hold, and curls up if there is nothing."""
    d, seg = unit(d), 9
    u = unit(np.cross(d, V(0.3, 1, 0.2)))
    w = np.cross(d, u)
    pts = []
    for i in range(seg + 1):
        s = i / seg
        q, r = max(0, s - 0.45) * turns * 6.283 / 0.55, 0.085 * max(0, s - 0.35) * (1.5 - s)
        pts.append(V(*p) + d * L * (s if s < 0.5 else 0.5 + (s - 0.5) * 0.55) + u * r * math.cos(q) + w * r * math.sin(q) + UP * 0.10 * L * math.sin(s * 2))
    return P.tube(pts, [0.011 * (1 - 0.6 * i / seg) for i in range(seg + 1)], 3, "#7fae50", "#a9c96a")


def bead(r, a, b, seg=12, rings=7):
    """A ball that belongs to a plant: a at the top, b below."""
    o, v, t, f = Plant(), [], [], []
    ca, cb = paint(a), paint(b)
    for i in range(rings + 1):
        q = math.pi * i / rings
        for j in range(seg):
            p = 2 * math.pi * (j + 0.5 * (i % 2)) / seg
            v.append((r * math.sin(q) * math.cos(p), r * math.cos(q), r * math.sin(q) * math.sin(p)))
            t.append(ca + (cb - ca) * i / rings)
    for i in range(rings):
        for j in range(seg):
            k = (j + 1) % seg
            f.append((i * seg + j, i * seg + k, (i + 1) * seg + k, (i + 1) * seg + j))
    return o.add(v, f, t)


POD_TURN = -0.30  # the open pod looks a little to the left, where the ladder comes from


def open_pod(M, R, o, top):
    """Two halves, open like a book, and still shut further down. There were seven
    peas in it. Somebody has taken the place of the last three."""
    how, L, w = turn("y", POD_TURN), 1.62, 0.165
    n, m = 20, 6
    wide = lambda s: w * min(1, s * 6.5 + 0.08) ** 0.6 * min(1, (1 - s) * 5.5 + 0.02) ** 0.7
    gape = lambda s: math.radians(4 + 66 * math.sin(min(1, s * 1.5 + 0.10) * math.pi * 0.5) ** 1.3 * (1 - float(G.smooth(0.60, 0.77, s))))

    def half(q, s, u):
        """On the left half (-1) or the right: s down along it, u from its back to its edge."""
        g = gape(s) * (1.0 if q > 0 else 0.90)
        r, out = 2 * wide(s) * u, 0.085 * math.sin(u * math.pi) * min(1, wide(s) / w)
        return V(q * (r * math.sin(g) + out * math.cos(g)), -s * L, r * math.cos(g) - out * math.sin(g) - 0.13 + 0.05 * math.sin(s * math.pi))

    ca, cb = paint(POD[0]), paint("#c9e58a")
    for q in (-1, 1):
        v = [half(q, i / n, j / m) for i in range(n + 1) for j in range(m + 1)]
        t = [(ca + (cb - ca) * (0.35 + 0.5 * math.sin(j / m * math.pi))) * (1.15 if j in (0, m) else 1) for i in range(n + 1) for j in range(m + 1)]
        f = [(k, k + 1, k + m + 2, k + m + 1) for k in (i * (m + 1) + j for i in range(n) for j in range(m))]
        o.put(Plant().add(v, f, t), top, how)
    o.put(calyx(R), top, how)
    o.put(P.tube([(0, -L + 0.02, -0.10), (0.02, -L - 0.05, -0.09), (0.05, -L - 0.10, -0.08)], [0.016, 0.009, 0.004], 4, "#a9cf62", "#c9c48a"), top, how)
    for i, (y, r) in enumerate(((0.19, 0.066), (0.335, 0.087), (0.515, 0.099), (0.71, 0.104))):
        at = V(0.020 * (-1) ** i, -y, 0.020)
        o.put(bead(r, "#b5dd5a", "#7fb53c"), top + how @ at, how @ turn("z", R.uniform(-0.5, 0.5)))
        o.put(P.tube([at + V(0.02 * (-1) ** i, 0, -r * 0.8), at + V(0.055 * (-1) ** i, 0.02, -0.12)], 0.010, 3, "#c9e58a"), top, how)
    pod_child(M, tuple(top), half)


def pod_child(M, top, half):
    """The best place to hide there is, and as good as a sleeping bag. Both hands
    stay on the edge, also when the rest of it ducks."""
    green, r, y = "#98c94a", 0.108, -0.905
    with M.at(top, (0, math.degrees(POD_TURN), 0)):
        for s in (-1, 1):
            e = half(s, 0.685, 1.0)
            M.ball(0.029, e + V(0, 0.010, 0), "skin", seg=8, rings=6, squash=0.9)
            M.tube([e + V(-s * 0.004, -0.004, -0.012), e + V(-s * 0.040, -0.060, -0.055), V(s * 0.060, e[1] - 0.16, 0.055)], 0.020, "white_gloss", seg=6, tint=green, smooth_path=2)
        with M.part("pea_child", origin=(0, y, 0.045)):
            M.anchor("pea_child", (0, y, 0.045), rise=-0.15)
            pegs.head(M, (0, y, 0.045), turn=-8, tilt=-3, r=r, hair="crop", tint=green)
            M.lathe([(0, -0.41), (0.045, -0.405), (0.070, -0.33), (0.080, -0.24), (0.074, -0.165), (0.052, -0.128), (0.050, -0.122), (0.050, -0.105), (0.040, -0.085)], (0, y, 0.050), "white_gloss", seg=12, tint=["#6fa53c", "#6fa53c", green, green, green, green, "#fff4dc", "#fff4dc", "#fff4dc"])


def match(M, a, b, head=None, r=0.0215, burnt=0.0):
    """A match from a to b, sawn square. head: the colour at its far end. burnt:
    how much of it has gone black."""
    a, b = V(*a), V(*b)
    d = unit(b - a)
    L = np.linalg.norm(b - a)
    yaw, pitch = math.degrees(math.atan2(d[0], d[2])), math.degrees(math.acos(max(-1, min(1, d[1]))))
    with M.at(tuple((a + b) / 2), (pitch, yaw, 0)):
        if burnt:
            k = L * burnt
            M.box((2 * r, L - k, 2 * r), (0, -k / 2, 0), "pine", bevel=0, tint="#fff0d2", grain="y")
            M.lathe([(r * 1.25, 0), (r * 1.05, k * 0.35), (r * 0.95, k * 0.7), (r * 1.5, k * 0.86), (r * 1.2, k * 1.02), (0, k * 1.06)], (0, L / 2 - k, 0), "plaster", seg=6, tint="#3a332f")
        else:
            M.box((2 * r, L, 2 * r), (0, 0, 0), "pine", bevel=0, tint="#fff0d2", grain="y")
        if head and not burnt:
            M.ball(r * 1.75, (0, L / 2 - r * 0.6, 0), "plaster", seg=7, rings=4, squash=1.5, tint=head)


def ladder(M):
    """Matches, tied end to end: somebody had to get up there."""
    R = random.Random("ladder")
    foot, top = V(-11.02, 0, 1.55), V(-10.67, 0, 1.19)
    foot[1], top[1] = ground(foot[0], foot[2]) - 0.02, 3.02
    d = unit(top - foot)
    across = unit(np.cross(d, V(0.22, 0, 0.97)))
    L = float(np.linalg.norm(top - foot))
    for s in (-1, 1):
        k, side = 0.0, across * s * 0.115
        while k < L - 0.05:
            e = min(k + 0.78, L + 0.03 * s)
            off = np.cross(d, across) * (0.022 if int(k * 10) % 2 else -0.022)
            match(M, foot + side * (1 - 0.12 * k / L) + d * k + off, foot + side * (1 - 0.12 * e / L) + d * e + off, head="#d9a03a" if e > L - 0.1 else None)
            if k:
                q = foot + side * (1 - 0.12 * k / L) + d * (k + 0.05)
                for z in (-0.028, 0.0, 0.028):  # the binding
                    c = [q + d * z + (across * math.cos(a) * 0.036 + np.cross(d, across) * math.sin(a) * 0.056) for a in np.linspace(0, 6.283, 7)]
                    M.tube([tuple(p) for p in c], 0.008, "cloth", seg=3, caps=False, tint=HEMP[0])
            k += 0.68
    n = 12
    for i in range(n):
        q = foot + d * (0.20 + (L - 0.34) * i / (n - 1))
        w = across * (0.150 + R.uniform(-0.008, 0.008))
        t = np.cross(across, d) * 0.040 + d * R.uniform(-0.012, 0.012)
        match(M, q - w + t, q + w + t - d * R.uniform(-0.01, 0.01), burnt=0.20 if i in (2, 7) else 0, r=0.0185)


def twig(M, R):
    """What it has to climb: a twig of birch, pushed into the ground."""
    x, z = PEA
    bark = "#dcae90"
    y = ground(x, z)
    S = spline([(x + 0.10, y - 0.12, z), (x + 0.02, y + 1.0, z + 0.02), (x + 0.12, y + 2.1, z - 0.03), (x - 0.02, y + 3.2, z + 0.02), (x + 0.08, y + 4.2, z), (x + 0.02, y + 5.1, z + 0.05)], 20)
    M.tube([tuple(q) for q in S], [0.070 * (1 - 0.76 * (i / 20) ** 0.9) for i in range(21)], "old_timber", seg=7, tint=bark)
    for k, a, L, up in ((3, 0.35, 0.85, 42), (5, 2.9, 1.25, 50), (7, 0.15, 1.35, 48), (9, 3.6, 1.05, 52), (11, 0.9, 1.05, 50), (13, 2.6, 0.95, 55), (15, -0.3, 0.85, 55), (17, 3.3, 0.55, 60)):
        p = S[k]
        Q = arch(p, a, up, L, -R.uniform(5, 30), n=5)
        w = 0.033 * (1 - k / 30)
        M.tube([tuple(q) for q in Q], [w * (1 - 0.16 * i) for i in range(6)], "old_timber", seg=5, tint=bark, caps=False)
        for i, s in ((2, 1), (3, -1)):
            e = Q[i] + unit(Q[i + 1] - Q[i]) * 0.16 * L + V(math.cos(a + s * 1.3), 0.5, math.sin(a + s * 1.3)) * 0.20 * L
            M.tube([tuple(Q[i]), tuple((Q[i] + e) / 2 + V(0, 0.012, 0)), tuple(e)], [w * 0.55, w * 0.4, w * 0.2], "old_timber", seg=4, tint=bark, caps=False)
    return S


def pea(M):
    R = random.Random("pea")
    S = twig(M, R)
    o = Plant()
    n = 9
    spot = lambda s: S[min(int(s * 20), 19)] + (S[min(int(s * 20), 19) + 1] - S[min(int(s * 20), 19)]) * (s * 20 - min(int(s * 20), 19))
    # the stem goes round the twig once and a half, with a knee at every leaf
    knees, aims = [], []
    for i in range(n + 1):
        s = 0.035 + 0.94 * i / n
        a = -2.2 + i * 1.02
        r = 0.05 + 0.075 * (1 - 0.5 * s) + 0.045 * (i % 2)
        knees.append(spot(s) + V(math.cos(a) * r, 0, math.sin(a) * r))
        # the leaves go to the side and toward the light, one this way and one that
        aims.append((0.25 if i % 2 else 2.9) + R.uniform(-0.35, 0.35) + (0.35 if i % 2 else -0.35))
    aims[4] = -2.5  # this one goes behind the open pod
    foot = V(PEA[0] - 0.24, ground(PEA[0] - 0.24, PEA[1] + 0.12) - 0.04, PEA[1] + 0.12)
    line = spline([foot, foot + V(0.03, 0.10, 0)] + knees, 44)
    o.put(P.tube(line, [0.036 * (1 - 0.62 * i / 44) for i in range(45)], 5, "#8fb763", "#9cc96c"))
    ca, cb = "#3c7a44", "#8fc06c"
    for i, (k, a) in enumerate(zip(knees, aims)):
        big = (0.72, 0.95, 1.0, 1.0, 1.0, 0.95, 0.90, 0.78, 0.60, 0.42)[i]
        for s in (-1, 1):  # two ears clasp the stem
            o.put(P.leaf(0.52 * big, 0.40 * big, ca, cb, 0.12, 0.30, 4), k, turn("x", R.uniform(0.5, 0.9)) @ turn("y", -a + s * 1.0) @ turn("z", 0.25 + R.uniform(-0.15, 0.15)))
        d = V(math.cos(a), 0.55, math.sin(a))
        L = 0.95 * big
        rib = [k + unit(d) * L * t - UP * 0.16 * L * t * t for t in np.linspace(0, 1, 5)]
        o.put(P.tube(rib, [0.016, 0.015, 0.013, 0.011, 0.009], 4, "#7fae50", "#9cc96c"))
        for j, t in ((2, 0.52), (3, 0.78)):
            for s in (-1, 1):
                l = R.uniform(0.46, 0.55) * big * (1 if j == 2 else 0.88)
                # they turn their faces to the light
                o.put(P.leaf(l, l * 0.66, ca, cb, 0.10, 0.28, 4, tip=0.6), rib[j], turn("x", R.uniform(0.55, 1.05)) @ turn("y", -a + s * (1.12 - 0.2 * (j - 2))) @ turn("z", R.uniform(0.0, 0.30)))
        e = rib[-1]
        for s in (-0.6, 0.0, 0.6)[i < 2 :]:
            q = V(math.cos(a + s), 0.45 + R.uniform(-0.2, 0.3), math.sin(a + s))
            o.put(tendril(e, q, (0.52 if s else 0.66) * big, R.uniform(1.3, 2.4) if s else R.uniform(0.8, 1.6)))
    # what it has made of the summer so far
    for i, a, kind, size in ((3, 1.35, "pod", 1.0), (4, 0.55, "pod", 1.12), (5, 2.0, "pod", 0.66), (6, 1.2, "flower", 1.0), (7, 2.4, "flower", 1.1), (8, 0.8, "flower", 0.9), (9, 1.9, "flower", 0.55)):
        p = knees[i]
        d = V(math.cos(a), 0.25 if kind == "pod" else 0.75, math.sin(a))
        e = p + unit(d) * (0.34 if kind == "pod" else 0.50)
        h = e + V(math.cos(a) * 0.07, -0.07 if kind == "pod" else 0.02, math.sin(a) * 0.07)
        o.put(P.tube([p, (p + e) / 2 + UP * 0.06, e, h], [0.017, 0.015, 0.014, 0.014], 4, "#7fae50", "#8fbf5c"))
        if kind == "pod":
            o.put(pod(R, 1.25 * size, 0.135 * size, 0.062 * size if size > 0.8 else 0.030, R.uniform(-0.09, 0.09)), h, turn("y", R.uniform(-0.5, 0.5)) @ turn("x", R.uniform(-0.08, 0.08)))
        else:
            o.put(pea_flower(R, size * 1.05), h, turn("y", -a + R.uniform(-0.5, 0.3)) @ turn("z", 0.15))
    # and one that has opened
    k = knees[4]
    top = V(PEA[0] - 0.50, 3.28, PEA[1] + 0.40)
    o.put(P.tube([k, k * 0.5 + top * 0.5 + UP * 0.14, top + UP * 0.05, top], [0.022, 0.020, 0.018, 0.018], 5, "#7fae50", "#8fbf5c"))
    open_pod(M, R, o, top)
    M.grow(o)
    return knees


# ---------------------------------------------------------------- the patch


def cord(M, a, b, sag=0.03, r=0.009, n=6):
    """A string from a to b, never quite tight."""
    a, b = V(*a), V(*b)
    M.tube([tuple(a + (b - a) * i / n - UP * sag * 4 * (i / n) * (1 - i / n)) for i in range(n + 1)], r, "cloth", seg=3, caps=False, tint=HEMP[0])


def tied(M, at, r, turns=2, w=0.009):
    """A few turns of string round something upright."""
    n = 6 * turns
    M.tube([(at[0] + math.cos(q) * r, at[1] + 0.014 * (i / 6 - turns / 2), at[2] + math.sin(q) * r) for i, q in enumerate(np.linspace(0, 6.283 * turns, n + 1))], w, "cloth", seg=3, caps=False, tint=HEMP[0])


def stick(M, foot, top):
    """A small stick, pushed into the ground."""
    a, b = V(*foot), V(*top)
    a = V(a[0], ground(a[0], a[2]) - 0.06, a[2])
    M.tube([a, a + (b - a) * 0.55 + V(0.010, 0, 0.006), b], [0.0253, 0.022, 0.0198], "old_timber", seg=6, tint="#d3aa84")


def ridge(M, R, x0, x1, z):
    """A row, as the rake has left it."""
    o = R.random() * 40

    def at(s, t):
        x, v = x0 + (x1 - x0) * s, 1 - 2 * t
        k = min(1, s * 7, (1 - s) * 7) ** 0.5 * (1 + 0.5 * noise(Vector((x * 3.1, v, o))))
        zz = z + v * 0.20 * (1 + 0.25 * noise(Vector((x * 2.2, 5, o))))
        return (x, ground(x, zz) - 0.014 + 0.075 * k * max(0, math.cos(v * 1.5708)) ** 0.8, zz)

    M.sheet(at, 16, 6, "yard_soil", tint=lambda s, t: tuple(c * (0.80 + 0.30 * math.sin(t * math.pi)) for c in srgb("#946a4a")))
    return lambda s: at(s, 0.5)


def seedling(R, kind):
    """Two seed leaves on a stem, in life size."""
    o = Plant()
    if kind == "radish":
        h = R.uniform(0.26, 0.42)
        q = R.random() * 6.28
        pts = [V(0, -0.02, 0), V(0.03 * math.cos(q), h * 0.55, 0.03 * math.sin(q)), V(0.012 * math.cos(q), h, 0.012 * math.sin(q))]
        o.put(P.tube(pts, [0.014, 0.012, 0.011], 4, "#e58aa4", "#b9d27e"))
        for s in (0, math.pi):
            o.put(P.petal(0.19, 0.24, 0.25, 0.12, "#5f9a3c", "#a3cb5c", 3, 0.5, 0.20, mat="leaf"), pts[-1], turn("y", q + s + R.uniform(-0.2, 0.2)) @ turn("z", 0.35))
    else:
        h = R.uniform(0.12, 0.22)
        o.put(P.tube([(0, -0.02, 0), (0, h, 0)], 0.010, 3, "#d9b27e", "#8fbf5c"))
        q = R.random() * 6.28
        for s in (0, math.pi):
            o.put(P.leaf(R.uniform(0.34, 0.46), 0.042, "#4f8a34", "#8fbf5c", 0.1, 0.25, 3), (0, h, 0), turn("y", q + s + R.uniform(-0.3, 0.3)) @ turn("z", 0.85))
    return o


def patch(M):
    """Three rows. One can see which of them was sown by somebody who could not wait."""
    R = random.Random("patch")
    for z, x0, x1, kind, n in ((1.50, -9.42, -8.30, "radish", 8), (0.92, -9.30, -7.55, "carrot", 9), (0.34, -9.20, -7.60, None, 0)):
        on = ridge(M, R, x0, x1, z)
        a, b = (x0 - 0.03, ground(x0, z) + 0.36, z), (x1 + 0.03, ground(x1, z) + 0.33, z)
        for p in (a, b):
            stick(M, p, (p[0] + R.uniform(-0.02, 0.02), p[1] + 0.10, p[2]))
            tied(M, p, 0.030)
        cord(M, V(*a) + V(0, 0, 0.026), V(*b) + V(0, 0, 0.026), 0.035)
        for i in range(n):
            s = (i + R.uniform(0.25, 0.75)) / n
            p = on(s)
            M.grow(seedling(R, kind), (p[0], p[1] - 0.01, p[2] + R.uniform(-0.02, 0.02)))
    for i in range(38):  # what the rake did not break up
        x, z = R.uniform(-9.75, -6.75), R.uniform(-0.05, 2.12)
        if ((x + 8.35) / 1.55) ** 2 + ((z - 0.95) / 1.2) ** 2 > 1:
            continue
        r = R.choice((0.018, 0.024, 0.030, 0.045, 0.060))
        crumb(M, R, (x, ground(x, z) + r * 0.35, z), r, tint=R.choice(CLODS))
    for x, z, r, c in ((-8.92, 1.98, 0.085, "#d9d2c6"), (-8.05, 2.06, 0.060, "#b9a898"), (-9.33, 2.08, 0.055, "#c9b7a2"), (-7.35, 1.05, 0.10, "#cfc8c0")):
        M.rock(r, (x, ground(x, z) + r * 0.25, z), "stone", 0.16, tint=c, squash=0.62, div=1, seed=x)


def seed_bag(M, which, x, z, h, turn_, lean):
    """An empty bag on a stick says what was in it. which: its column in yard_bags."""
    w = 0.52
    H, y = w * 1.406, ground(x, z)
    with M.at((x, y, z), (lean[0], turn_, lean[1])):
        M.tube([(0, -0.08, -0.03), (0.006, h * 0.6, -0.028), (0, h + H + 0.09, -0.03)], [0.024, 0.021, 0.018], "old_timber", seg=6, tint="#d3aa84")

        def at(s, t, k=1.0):
            u = s * 2 - 1
            puff = (1 - u * u) ** 0.6 * max(0, math.sin(min(1, t * 1.12) * math.pi)) ** 0.7
            return (u * w / 2 * (1 - 0.05 * puff), h + H * t, k * (0.055 * puff + 0.008 * math.sin(s * 11 + t * 7) * puff))

        M.sheet(lambda s, t: at(s, t), 7, 8, "yard_bags", uv=lambda s, t: ((which + 0.01 + 0.98 * s) / 4, 0.004 + 0.992 * t))
        M.sheet(lambda s, t: at(1 - s, t, -0.5), 4, 5, "yard_bags", uv=lambda s, t: ((3.01 + 0.98 * s) / 4, 0.004 + 0.992 * t), tint="#e9dcc2")
        M.ball(0.022, (0, h + H * 0.955, 0.012), "brass", seg=8, rings=5, squash=0.7)


def signs(M):
    seed_bag(M, 0, -9.325, 2.00, h=0.36, turn_=-6, lean=(-3, 2))
    seed_bag(M, 1, -8.73, 1.36, h=0.26, turn_=6, lean=(-3, 3))
    seed_bag(M, 2, -8.21, 1.40, h=1.06, turn_=8, lean=(-2, -3))


def question(M):
    """Nobody remembers what was in the third bag. It does not seem to know either."""
    x, z = -8.03, 1.70
    y = ground(x, z) + 0.02
    o = Plant()
    line = spline([(0, -0.04, 0), (0.0, 0.24, 0), (0.035, 0.40, 0), (0.165, 0.56, 0.01), (0.20, 0.74, 0.02), (0.075, 0.90, 0.02), (-0.095, 0.875, 0.02), (-0.155, 0.74, 0.03)], 18)
    o.put(P.tube(line, np.linspace(0.042, 0.028, 19), 7, "#c9d98a", "#9cc763"))
    e, d = line[-1], unit(line[-1] - line[-2])
    for s in (-1, 1):  # the two halves of the bean, and a first leaf between them
        o.put(bead(0.075, "#e3dca0", "#b9cf78", 8, 5), e + d * 0.05 + V(s * 0.036, 0, 0.0), turn("z", s * 0.35) @ np.diag([0.55, 1.15, 0.8]))
        o.put(P.leaf(0.17, 0.11, "#5f9a3c", "#a9d068", 0.1, 0.3, 3), e + d * 0.09, turn("y", 1.57 - s * 0.8) @ turn("z", -1.1))
    M.grow(o, (x, y + 0.05, z), turn=-10)
    M.rock(0.072, (x + 0.01, y + 0.085, z + 0.13), "stone", 0.10, tint="#f1ece2", squash=0.8, div=1, seed=4)


# ---------------------------------------------------------------- the one who minds it

CROW = (-6.48, 0.42)  # where he stands
SACK = ("#ffe3a8", "#eccb90", "#fff0c9")
STRAW = ("#f3db96", "#cda352", "#deb968", "#f7e2a6")


def wisp(M, R, at, d, n, L, spread, r=0.0085):
    """Straw that sticks out of something, along d."""
    d = unit(d)
    u = unit(np.cross(d, V(0.3, 0.9, 0.31)))
    w = np.cross(d, u)
    for _ in range(n):
        a, k = R.random() * 6.283, math.sqrt(R.random())
        out = u * math.cos(a) + w * math.sin(a)
        b = V(*at) + out * k * spread * 0.6 - d * 0.04
        e = b + unit(d + out * k * R.uniform(0.25, 0.9)) * (L * R.uniform(0.6, 1.2) + 0.04)
        M.tube([b, e], [r, r * 0.7], "cloth", seg=3, caps=False, tint=R.choice(STRAW))


def button(M, at, rot, r, tint, thread="#fff4dc"):
    """A button with a dent, sewn on with a cross."""
    with M.at(at, rot):
        M.lathe([(r, 0.0), (r * 0.92, 0.015), (r * 0.66, 0.010), (0, 0.010)], (0, 0, 0), "white_gloss", seg=11, rot=(90, 0, 0), tint=tint)
        for a in (45, -45):
            M.box((r * 0.95, r * 0.18, 0.006), (0, 0, 0.0125), "cloth", rot=(0, 0, a), bevel=0, tint=thread, skip="k")


def crow_head(M, R):
    """A sack with straw in it. At the top there is none: somebody lives there."""
    n = 20
    form = [(-0.258, 0.03, 0), (-0.272, 0.108, 1), (-0.286, 0.128, 1), (-0.254, 0.098, 0.7), (-0.228, 0.074, 0.1), (-0.190, 0.110, 0.5), (-0.135, 0.174, 0.2), (-0.06, 0.216, 0), (0.02, 0.224, 0), (0.09, 0.206, 0), (0.140, 0.178, 0), (0.166, 0.160, 0), (0.160, 0.146, 0), (0.08, 0.140, 0), (0.02, 0.10, 0), (0.008, 0.0, 0)]
    a_, b_, c_ = (paint(t) for t in SACK)
    rows, tints = [], []
    for i, (y, r, f) in enumerate(form):
        row, tint = [], []
        for j in range(n):
            a = 2 * math.pi * j / n
            k = 1 + 0.16 * f * math.cos(a * 9 + 0.6) + (0.055 * noise(Vector((math.sin(a) * 1.4, y * 5, math.cos(a) * 1.4 + 3))) if 5 < i < 12 else 0)
            row.append((math.sin(a) * r * k, y, math.cos(a) * r * k))
            c = a_ + (b_ - a_) * (0.5 + 0.5 * math.cos(a * 9 + 3.7)) * f + (c_ - a_) * max(0, noise(Vector((math.sin(a) * 2, y * 7, math.cos(a) * 2)))) * 0.9
            if j in (4, 16) and 4 < i < 12:  # the stripe of a flour sack
                c = c * 0.45 + paint("#5f86b0") * 0.55
            tint.append(c * (0.35 if i < 1 or i > 12 else 1))
        rows.append(row)
        tints.append(tint)
    skin(M, rows, "cloth", tints, shut=True)
    for q in (-0.010, 0.014):
        M.tube([(math.cos(a) * 0.080, -0.226 + q + 0.006 * math.sin(a), math.sin(a) * 0.080) for a in np.linspace(0, 6.283, 13)], 0.013, "cloth", seg=5, caps=False, tint=HEMP[1])

    def face(px, y, out=0.0):
        r = float(np.interp(y, [q[0] for q in form[4:12]], [q[1] for q in form[4:12]])) * 1.01
        return (px, y, math.sqrt(r * r - px * px) + out), math.degrees(math.asin(px / r))

    for px, y, r, tint, thread in ((-0.080, 0.030, 0.046, "#4f93cf", "#22324a"), (0.084, 0.022, 0.040, "#f0a23a", "#4a2c1a")):
        q, turn_ = face(px, y)
        button(M, q, (-4, turn_, 0), r, tint, thread)
    q, _ = face(0, -0.030, 0.004)
    M.ball(0.029, q, "cloth", seg=9, rings=6, squash=0.85, tint="#e3a486")
    for s in (-1, 1):  # two rounds of pink felt
        q, turn_ = face(s * 0.122, -0.052, 0.001)
        with M.at(q, (6, turn_, 0)):
            M.lathe([(0.036, 0.0), (0.034, 0.005), (0, 0.007)], (0, 0, 0), "cloth", seg=12, rot=(90, 0, 0), tint="#ff9cb0")
    smile = lambda px: V(*face(px, -0.116 + 0.040 * (px / 0.075) ** 2, 0.002)[0])
    M.tube([tuple(smile(px)) for px in np.linspace(-0.072, 0.080, 8)], 0.0085, "cloth", seg=4, caps=False, tint="#6b4a30")
    for px in (-0.072, -0.030, 0.016, 0.058, 0.080):  # one thread, and the stitches across it
        M.tube([tuple(smile(px) + V(0.004, q, 0.003)) for q in (-0.014, 0.014)], 0.0042, "cloth", seg=3, caps=False, tint="#6b4a30")
    for k in range(6):  # where he was sewn up
        y = 0.118 - 0.033 * k
        for z in (-1, 1):
            p, _ = face(0.162 + 0.005 * math.sin(k * 2), y, 0.003)
            e, _ = face(0.162 + 0.005 * math.sin(k * 2) + 0.017 * z, y + 0.016, 0.003)
            d = V(*e) - V(*p)
            M.tube([V(*p) - d * 0.6, V(*p) + d * 0.6], 0.0042, "cloth", seg=3, caps=False, tint="#c08a58")
    for s in (-1, 1):
        wisp(M, R, (s * 0.185, 0.115, 0.055), (s * 0.55, -0.9, 0.25), 9, 0.11, 0.07, 0.007)
    wisp(M, R, (0.02, -0.270, 0.05), (0.05, -0.8, 0.6), 7, 0.08, 0.10, 0.007)
    for q in (-0.085, -0.015, 0.060):  # his fringe
        wisp(M, R, (q, 0.172, 0.140 - 4 * q * q), (q * 2 - 0.25, -0.55, 0.75), 6, 0.095, 0.075, 0.007)

    # the one who lives there. She keeps a look-out, when somebody is so kind as to lift the roof
    feet = (0, -0.045, 0)
    with M.part("hat_mouse", origin=feet, baked=False):
        M.anchor("hat_mouse", feet, rise=0.19)
        mouse(M, feet, ((-0.012, 0.118, 0.070), (0.012, 0.112, 0.052)), ((0, 0.02, -0.04), (0.03, 0.012, -0.08), (0.07, 0.014, -0.06)), (-4, 0))
        with M.at(feet, scale=MOUSE):  # her spyglass
            M.tube([(-0.008, 0.118, 0.046), (-0.009, 0.121, 0.074), (-0.009, 0.122, 0.075), (-0.010, 0.126, 0.104)], [0.0085, 0.0085, 0.0115, 0.0125], "brass", seg=8)
    hat(M, R, (0, 0.143, -0.022))


def hat(M, R, at):
    """Wide, and older than he is. A jay has left a feather in it."""
    n = 23
    top = [(0.470, -0.014), (0.430, -0.004), (0.385, 0.003), (0.340, 0.008), (0.295, 0.011), (0.250, 0.015), (0.214, 0.022), (0.199, 0.045), (0.194, 0.080), (0.187, 0.115), (0.170, 0.150), (0.128, 0.174), (0.066, 0.184), (0.0, 0.187)]
    under = [(0.0, 0.062), (0.165, 0.040), (0.188, 0.010), (0.300, -0.002), (0.400, -0.010), (0.470, -0.014)]

    def ring(r, y, j):
        a = 2 * math.pi * j / n
        k = (r / 0.47) ** 2
        bite = 0.075 * max(0, 1 - abs(j - 20)) * (r > 0.46) + 0.03 * (j == 19) * (r > 0.46)  # she has had a taste
        rr = r * (1 + 0.022 * k * math.sin(a * 3 + 1.1)) - bite
        return (math.sin(a) * rr, y + k * (0.026 * math.sin(a * 2 + 0.9) + 0.010 * math.sin(a * 5)) , math.cos(a) * rr)

    with M.part("hat", origin=at, moves=True):  # so that his face is not in its shade
        M.anchor("hat", at, r=0.47)
        with M.at(at, (-25, 0, 6)):  # pushed back: it is a fine evening
            C = [paint(c) for c in STRAW]
            skin(M, [[ring(r, y, j) for j in range(n)] for r, y in top], "cloth",
                 [[C[(i + j) % 2] * (1.0 if (i * 3 + j) % 7 else 0.84) * (0.72 if i == 0 else 1) for j in range(n)] for i in range(len(top))], shut=True)
            skin(M, [[ring(r, y - 0.006, j) for j in range(n)] for r, y in under], "cloth",
                 [[C[1 + (i + j) % 2] * (0.35 if i < 2 else 0.9) for j in range(n)] for i in range(len(under))], shut=True)
            for _ in range(15):  # it frays
                j = R.randrange(0, 18)
                a, e = 2 * math.pi * j / n, V(*ring(0.455, -0.013, j))
                d = V(math.sin(a + R.uniform(-0.8, 0.8)), R.uniform(-0.3, 0.2), math.cos(a + R.uniform(-0.8, 0.8)))
                M.tube([e - d * 0.02, e + d * R.uniform(0.05, 0.10)], [0.006, 0.004], "cloth", seg=3, caps=False, tint=R.choice(STRAW))
            M.lathe([(0.212, 0.024), (0.208, 0.030), (0.203, 0.072), (0.198, 0.076)], (0, 0, 0), "cloth", seg=n, tint=["#c9607f", "#ef93ab", "#ef93ab", "#c9607f"])
            feather(M, (0.190, 0.035, 0.085), (24, 18, -38))


def feather(M, at, rot, L=0.66, w=0.085):
    """From the wing of a jay, in life size: blue, with bars of black and white."""
    bars = [paint(c) for c in ("#5aaeea", "#3b86cf", "#141c28", "#eef3f6")]
    n = 21
    with M.at(at, rot):
        line = lambda t: V(0.10 * t * t, L * t, -0.05 * math.sin(t * 2.5))
        M.tube([line(t) for t in np.linspace(0, 1, 7)], [0.0085 * (1 - 0.8 * t) for t in np.linspace(0, 1, 7)], "white_gloss", seg=4, caps=False, tint="#e9dfcb")
        for s in (-1, 1):
            wide = lambda t, s=s: w * (1.0 if s < 0 else 0.72) * max(0.0, math.sin(min(1, max(0, t - 0.20) * 2.6) * 1.57)) * (1 - max(0, t - 0.72) ** 2 * 11)
            M.sheet(lambda p, t, s=s: tuple(line(t) + V(s * wide(t) * (p if s > 0 else 1 - p), wide(t) * 0.55 * (p if s > 0 else 1 - p), 0.018 * math.sin((p if s > 0 else 1 - p) * 2.2))), 1, n, "plaster",
                    tint=lambda p, t, s=s: tuple((bars[(0, 1, 2, 3)[round(t * n) % 4]] if s < 0 else paint("#2c3646") * (1 + 0.4 * (round(t * n) % 4 == 3))) * (1 if t > 0.24 else 1.0)) if t > 0.26 else tuple(paint("#dfe3e4")), two_sided=True, thick=0.003)


def scarecrow(M):
    """Two sticks, a shirt nobody wanted any more, and a sack. He has never
    scared anybody, and one can see that he is glad of it."""
    R = random.Random("scarecrow")
    x, z = CROW
    with M.at((x, ground(x, z), z), (-2, -14, 2.5)):
        blue, light, dark = "#6aa5d8", "#9cc6e8", "#3a5f86"
        M.tube([(0.02, -0.10, 0), (0.0, 0.9, 0.01), (0.015, 1.98, 0)], [0.044, 0.038, 0.032], "old_timber", seg=8, tint="#d9b08a")
        bar = lambda s: V(0.86 * s, 1.765 + 0.030 * s * s * (1 if s > 0 else -1) + 0.012 * math.sin(s * 5), 0.005)
        M.tube([bar(s) for s in np.linspace(-1, 1, 9)], [0.024, 0.027, 0.029, 0.030, 0.030, 0.029, 0.028, 0.026, 0.023], "old_timber", seg=7, tint="#d9b08a")

        # the shirt: what hangs from the shoulders falls in folds
        form = [(1.00, 0.03, 0.03, 0), (0.915, 0.27, 0.15, 0.6), (0.900, 0.305, 0.175, 1.0), (0.99, 0.290, 0.165, 0.85), (1.12, 0.262, 0.148, 0.6), (1.255, 0.222, 0.128, 0.35), (1.305, 0.212, 0.122, 0.2), (1.36, 0.226, 0.130, 0.3), (1.50, 0.262, 0.143, 0.25), (1.66, 0.280, 0.138, 0.15), (1.775, 0.262, 0.116, 0.08), (1.832, 0.175, 0.096, 0), (1.862, 0.100, 0.085, 0)]
        n, rows, tints = 26, [], []

        def body(a, y, out=0.0):
            ys = [q[0] for q in form[2:]]
            w, d, f = (float(np.interp(y, ys, [q[k] for q in form[2:]])) for k in (1, 2, 3))
            k = 1 + f * (0.13 * math.sin(a * 6 + 0.8 + y * 1.4) + 0.05 * math.sin(a * 11 + 2))
            e = 0.82  # rather a box than a barrel
            s, c = math.sin(a), math.cos(a)
            return V((w * k + out) * math.copysign(abs(s) ** e, s), y + 0.016 * f * math.sin(a * 3 + 1), (d * k + out) * math.copysign(abs(c) ** e, c))

        for i, (y, w, d, f) in enumerate(form):
            row, tint = [], []
            for j in range(n):
                a = 2 * math.pi * j / n
                p = V(w * math.sin(a), y, d * math.cos(a)) if i < 2 else body(a, y)
                row.append(p)
                fold = 0.5 + 0.5 * math.sin(a * 6 + 0.8 + y * 1.4) * f ** 0.5
                tint.append(paint(dark) * 0.6 if i < 2 else (paint(light) if i == 2 else paint(blue) * (0.80 + 0.32 * fold)))
            rows.append(row)
            tints.append(tint)
        skin(M, rows, "cloth", tints, shut=True)
        for s in (-1, 1):  # the sleeves hang over the crossbar
            rows, tints = [], []
            for q, h, w in ((0.17, 0.225, 0.076), (0.28, 0.222, 0.076), (0.39, 0.212, 0.068), (0.50, 0.200, 0.070), (0.61, 0.196, 0.062), (0.70, 0.212, 0.076), (0.705, 0.175, 0.060), (0.69, 0.02, 0.01)):
                b = bar(s * q / 0.86)
                m = 12
                last = q == 0.69
                rows.append([b + V(0.02 * s * math.sin(a * 2), 0.042 - h * (1 - math.cos(a)) * 0.5 * (1 + 0.10 * math.sin(q * 27)) if not last else -0.07 + 0.01 * math.cos(a), s * math.sin(a) * w * (1 + 0.22 * math.sin(q * 30 + a * 2))) for a in np.linspace(0, 2 * math.pi, m, endpoint=False)])
                tints.append([paint(dark) * 0.5 if q in (0.69, 0.705) else paint(light) if q == 0.70 else paint(blue) * (0.9 + 0.22 * math.sin(q * 30 + a * 2)) for a in np.linspace(0, 2 * math.pi, m, endpoint=False)])
            skin(M, rows, "cloth", tints, shut=True)
            e = bar(s * 0.72 / 0.86)
            wisp(M, R, (e[0], e[1] - (0.06 if s < 0 else 0.02), e[2]), (s, -0.25, 0.1) if s < 0 else (1, 0.25, 0.35), 15 if s < 0 else 11, 0.19, 0.085 if s < 0 else 0.06)
        wisp(M, R, (0, 0.93, 0.02), (0, -1, 0.15), 13, 0.20, 0.27)

        def patch_on(a0, y0, w, h, tint, dots=None, turn_=0.0):
            """A patch, and the stitches that hold it."""
            c, s = math.cos(turn_), math.sin(turn_)
            at = lambda u, v, out: body(a0 + (u * c - v * s) / 0.24, y0 + u * s + v * c, out)
            M.sheet(lambda p, q: at((p - 0.5) * w, (q - 0.5) * h, 0.010), 4, 4, "cloth", tint=(lambda p, q: srgb(dots) if dots and round(p * 4) % 2 and round(q * 4) % 2 else srgb(tint)))
            for k in range(4):
                for u, v, du, dv in (((k + 0.5) / 4 - 0.5, 0.5, 0, 1), ((k + 0.5) / 4 - 0.5, -0.5, 0, 1), (0.5, (k + 0.5) / 4 - 0.5, 1, 0), (-0.5, (k + 0.5) / 4 - 0.5, 1, 0)):
                    M.tube([at(u * w - du * 0.016, v * h - dv * 0.016, 0.013), at(u * w + du * 0.016, v * h + dv * 0.016, 0.013)], 0.0045, "cloth", seg=3, caps=False, tint="#fff4dc")

        patch_on(0.60, 1.185, 0.150, 0.140, "#f2c14e", turn_=0.12)
        patch_on(-0.50, 1.54, 0.125, 0.135, "#f29cb4", dots="#fff4dc", turn_=-0.15)
        for y, tint in ((1.70, "#fff1d6"), (1.56, "#fff1d6"), (1.42, "#e8a33c")):  # the last one is from another shirt
            p = body(0.02, y, 0.004)
            button(M, tuple(p), (0, 2, 0), 0.026, tint, "#3a5f86")
        # a piece of rope holds it together
        belt = [body(a, 1.305 + 0.010 * math.sin(a), 0.016) for a in np.linspace(0.25, 6.45, 20)]
        M.tube(belt, 0.016, "cloth", seg=5, tint=HEMP[1])
        b = body(0.28, 1.305, 0.035)
        M.ball(0.032, b, "cloth", seg=7, rings=5, tint=HEMP[0])
        for q in (-1, 1):
            M.tube([b, b + V(0.025 * q, -0.07, 0.014), b + V(0.032 * q + 0.01, -0.15, 0.004)], [0.013, 0.012, 0.014], "cloth", seg=5, tint=HEMP[0])

        with M.at((0.012, 2.135, 0.012), (-5, 16, -5)):
            crow_head(M, R)


# ---------------------------------------------------------------- the cows

CHAR = "#3b2f2b"  # a match that has been lit


def along(form, n):
    """n places from 0 to 1, closer together where it is thicker."""
    t = np.linspace(0, 1, 200)
    c = np.cumsum(form(t))
    return np.interp((np.arange(n) + 0.5) / n * c[-1], c, t)


def spruce_cone(M, R, L, r, n, w, l, form=((0, 0.20), (0.02, 0.48), (0.06, 0.80), (0.12, 0.93), (0.25, 1.0), (0.6, 0.95), (0.85, 0.66), (0.96, 0.36), (1.0, 0.12))):
    """A cone of a spruce, scale by scale. It lies along y, the end that sat on
    the twig at the origin, and its scales point the other way."""
    form = through(form)
    M.lathe([(0, -0.012), (0.045, -0.012), (0.056, 0.0)] + [(float(form(t)) * r * 0.84, L * t) for t in np.linspace(0.01, 1, 10)] + [(0, L)], (0, 0, 0), "plaster", seg=9, tint=["#d9b58c", "#b08a62"] + ["#4b301d"] * 12)
    v, f, c = [], [], []
    deep, mid, pale = paint("#7a5030"), paint("#c9935f"), paint("#f2d4a8")
    for i, t in enumerate(along(form, n)):
        k, a = float(form(t)), i * 2.39996 + R.uniform(-0.06, 0.06)
        ww, ll, lift = w * (0.5 + 0.5 * k), l * (0.62 + 0.38 * k), R.uniform(0.98, 1.06)
        q, tone = len(v), R.uniform(0.86, 1.12)
        for u, s, out, col in ((-0.30, 0, 0.82, deep), (0.30, 0, 0.82, deep), (-0.50, 0.55, 0.99, mid), (0, 0.50, 1.045, mid * 1.1), (0.50, 0.55, 0.99, mid), (-0.31, 0.90, 1.045, pale * 0.9), (0.31, 0.90, 1.045, pale * 0.9), (0.03, 1.0, 1.055, pale)):
            y = max(0.0, L * t + (s - 0.45) * ll)
            rr = r * float(form(y / L)) * (1 + (out - 1) * (1 if s < 0.3 else lift ** 3))
            b = a + u * ww / max(rr, 0.03)
            v.append((math.sin(b) * rr, y, math.cos(b) * rr))
            c.append(tuple(col * tone))
        f += [(q, q + 1, q + 3), (q, q + 3, q + 2), (q + 1, q + 4, q + 3), (q + 2, q + 3, q + 7, q + 5), (q + 3, q + 4, q + 6, q + 7)]
    M.mesh(v, f, "plaster", tint=c, smooth=True)


def pine_cone(M, R, L, r, n, w):
    """A cone of a pine, wide open, as they are when the weather is good."""
    form = through([(0, 0.45), (0.10, 0.80), (0.30, 1.0), (0.55, 0.92), (0.80, 0.62), (1.0, 0.22)])
    M.lathe([(0, 0.02)] + [(float(form(t)) * r * 0.42, 0.02 + L * 0.94 * t) for t in np.linspace(0, 1, 7)] + [(0, L * 0.97)], (0, 0, 0), "plaster", seg=8, tint="#40281a")
    v, f, c = [], [], []
    dark, rim, top = paint("#5d3c27"), paint("#c9a982"), paint("#f3dfbd")
    for i, t in enumerate(along(form, n)):
        k, a, tone = float(form(t)), i * 2.39996 + R.uniform(-0.07, 0.07), R.uniform(0.85, 1.12)
        el = math.radians(-22 + 96 * t ** 1.15 + R.uniform(-5, 5))
        out, side = V(math.sin(a), 0, math.cos(a)), V(math.cos(a), 0, -math.sin(a))
        d = out * math.cos(el) + UP * math.sin(el)
        n_ = UP * math.cos(el) - out * math.sin(el)
        ww, h = w * (0.5 + 0.5 * k), w * 0.50 * (0.6 + 0.4 * k)
        p1 = UP * (L * (0.06 + 0.86 * t)) + d * (r * k)
        p0 = UP * (L * (0.06 + 0.86 * t)) + d * (r * k * 0.30)
        q = len(v)
        v += [p0 - side * ww * 0.20, p0 + side * ww * 0.20, p1 - side * ww * 0.5, p1 - n_ * h * 0.42, p1 + side * ww * 0.5, p1 + n_ * h * 0.5, p1 + d * 0.034]
        c += [tuple(x * tone) for x in (dark, dark, rim, rim * 0.8, rim, rim * 1.1, top)]
        f += [(q + 2, q + 3, q + 6), (q + 3, q + 4, q + 6), (q + 4, q + 5, q + 6), (q + 5, q + 2, q + 6), (q + 1, q, q + 5), (q, q + 2, q + 5), (q + 1, q + 5, q + 4), (q, q + 1, q + 3), (q, q + 3, q + 2), (q + 1, q + 4, q + 3)]
    M.mesh([tuple(p) for p in v], f, "plaster", tint=c, smooth=False)


def acorn(M, L, r, tint=("#8a5a30", "#b98345", "#cf9d58", "#d9ae6c")):
    """An acorn along y: its cup at the bottom, its point at the top."""
    a, b, c, d = tint
    n = 14
    M.lathe([(r * 0.80, 0.0), (r * 0.97, L * 0.12), (r, L * 0.34), (r * 0.93, L * 0.58), (r * 0.70, L * 0.80), (r * 0.34, L * 0.945), (r * 0.10, L * 0.98), (r * 0.06, L * 1.06), (0, L * 1.07)], (0, 0, 0), "white_gloss", seg=n, tint=[d, d, c, c, b, b, a, a, a])
    M.lathe([(0, -L * 0.20), (r * 0.60, -L * 0.17), (r * 0.98, -L * 0.03), (r * 1.13, L * 0.12), (r * 1.10, L * 0.20), (r * 0.99, L * 0.20)], (0, 0, 0), "plaster", seg=n, tint=["#8d7350", "#a88a62", "#8d7350", "#b89b70", "#a88a62", "#6f5838"])
    for i in range(n * 2):  # the small scales of the cup, in two rounds
        q = i * 6.283 / n + (0.22 if i >= n else 0)
        k, y = (1.09, 0.07) if i < n else (0.90, -0.05)
        M.ball(r * 0.15, (math.sin(q) * r * k, L * y, math.cos(q) * r * k), "plaster", seg=4, rings=2, squash=0.8, tint="#c2a67c")


def ears_and_horns(M, at, wide, horn, ear, tint="#c79a72", reach=0.30):
    """Two bits of twig, and two seeds of a maple."""
    for s in (-1, 1):
        p = V(*at) + V(0, 0, s * wide)
        if horn:
            M.tube([p, p + V(-0.01, 0.06, s * 0.07) * horn, p + V(0.01, 0.15, s * 0.115) * horn, p + V(0.04, 0.25, s * 0.09) * horn, p + V(0.05, 0.30, s * 0.055) * horn], [0.024 * horn, 0.021 * horn, 0.017 * horn, 0.011 * horn, 0.005 * horn], "old_timber", seg=6, tint="#dcb590", smooth_path=2)
        q = p + V(-0.02, -0.03, s * 0.03)
        M.sheet(lambda a, b, s=s: tuple(q + V(-0.06 * b, 0.02 - 0.07 * b * b, s * reach * b) + V(0.45, 0.89, 0) * (a - 0.5) * ear * 1.1 * math.sin(min(1, b * 1.25 + 0.15) * 2.75) + V(0.89, -0.45, 0) * 0.018 * math.sin(a * 3.14)), 2, 4, "plaster", tint=lambda a, b: srgb(tint) if b < 0.7 else srgb("#e3c196"), two_sided=True, thick=0.008)


def cow(M, at, yaw):
    """What a cow stands on, turned the way it looks: x is forward."""
    return M.at((at[0], ground(*at), at[1]), (0, yaw, 0))


def nod(yaw):
    """The axis a head turns about when it goes down to graze."""
    a = math.radians(yaw)
    return [round(-math.sin(a), 4), 0.0, round(-math.cos(a), 4)]


def legs(M, xs, zs, top):
    """Four matches, their black ends down."""
    for x, lean in zip(xs, (0.05, -0.05)):
        for s in (-1, 1):
            match(M, (x, top, s * zs), (x + lean, 0.02, s * (zs + 0.06)), head=CHAR)


def cows(M):
    """A cone on four matches is a cow: everybody here knows that."""
    R = random.Random("cows")
    yaw = -13
    with cow(M, (-12.50, 0.10), yaw):
        legs(M, (0.56, -0.46), 0.15, 1.10)
        with M.at((0.88, 1.26, 0), (0, 0, 92)):
            spruce_cone(M, R, 1.84, 0.325, 112, 0.235, 0.240)
        M.tube([(-0.92, 1.33, 0), (-1.05, 1.34, 0.02), (-1.13, 1.20, 0.04), (-1.14, 0.86, 0.05)], [0.014, 0.013, 0.012, 0.012], "cloth", seg=4, tint=HEMP[0], smooth_path=2)
        wisp(M, R, (-1.14, 0.86, 0.05), (0, -1, 0.05), 8, 0.14, 0.05)
        neck = (0.84, 1.38, 0)
        with M.part("cow_a_head", origin=neck):
            M.anchor("cow_a_head", neck, axis=nod(yaw), degrees=58)
            with M.at(neck, (0, -16, 0)):
                M.tube([(-0.06, -0.06, 0), (0.06, 0.05, 0), (0.17, 0.17, 0), (0.24, 0.22, 0)], [0.060, 0.055, 0.050, 0.05], "old_timber", seg=7, tint="#c9a07c")
                with M.at((0.47, 0.155, 0), (0, 0, 76)):
                    spruce_cone(M, R, 0.42, 0.135, 34, 0.13, 0.13, form=((0, 0.66), (0.2, 0.94), (0.5, 1.0), (0.8, 0.72), (1.0, 0.25)))
                with M.at((0.475, 0.155, 0), (0, 0, -14)):  # the muzzle: a slice of a hazel twig
                    M.lathe([(0, -0.02), (0.088, -0.015), (0.094, 0.0), (0.092, 0.030), (0.080, 0.040), (0, 0.040)], (0, 0, 0), "raw_timber", seg=14, rot=(0, 0, -90), tint=["#b98d68", "#a67a58", "#a67a58", "#a67a58", "#ffe7c4", "#ffe7c4"])
                    for s in (-1, 1):
                        M.ball(0.014, (0.040, 0.016, s * 0.036), "black_gloss", seg=6, rings=4)
                for s in (-1, 1):
                    M.ball(0.027, (0.335, 0.268, s * 0.096), "black_gloss", seg=8, rings=5)
                ears_and_horns(M, (0.20, 0.300, 0), 0.070, 1.0, 0.13)
                # she has found something
                M.tube([(0.50, 0.118, 0.02), (0.58, 0.10, 0.10), (0.62, 0.135, 0.20)], [0.008, 0.007, 0.006], "cloth", seg=3, caps=False, tint="#8fae55")
                for k in range(6):
                    a = k * 1.047
                    M.ball(0.018, (0.625 + 0.006 * math.sin(k), 0.145 + 0.026 * math.sin(a), 0.210 + 0.026 * math.cos(a)), "plaster", seg=5, rings=3, tint="#fff6e4")
                M.ball(0.017, (0.634, 0.145, 0.212), "plaster", seg=6, rings=4, tint="#f2b632")

    yaw = -38
    with cow(M, (-12.84, 1.00), yaw):
        legs(M, (0.22, -0.22), 0.13, 1.06)
        with M.at((0.42, 1.20, 0), (0, 0, 84)):
            pine_cone(M, R, 0.84, 0.385, 62, 0.285)
        neck = (0.40, 1.36, 0)
        with M.part("cow_b_head", origin=neck):
            M.anchor("cow_b_head", neck, axis=nod(yaw), degrees=46)
            with M.at(neck, (0, 10, 0)):
                M.tube([(-0.10, -0.08, 0), (0.05, 0.04, 0), (0.17, 0.14, 0)], [0.062, 0.056, 0.050], "old_timber", seg=7, tint="#c9a07c")
                with M.at((0.17, 0.195, 0), (0, 0, -104)):
                    acorn(M, 0.31, 0.130)
                for s in (-1, 1):
                    M.ball(0.026, (0.320, 0.242, s * 0.100), "black_gloss", seg=8, rings=5)
                    M.ball(0.012, (0.460, 0.150, s * 0.030), "black_gloss", seg=6, rings=4)
                ears_and_horns(M, (0.21, 0.295, 0), 0.066, 0.86, 0.12, "#b98a62")
                # the one with the bell goes first
                ring = [(0.095 + 0.052 * math.cos(a), 0.085 - 0.068 * math.cos(a), 0.080 * math.sin(a)) for a in np.linspace(0, 6.283, 11)]
                M.tube(ring, 0.014, "cloth", seg=5, caps=False, tint="#3f8fd0")
                with M.at((0.165, -0.012, 0), (0, 0, 6)):
                    M.lathe([(0, -0.085), (0.058, -0.085), (0.062, -0.078), (0.048, -0.02), (0.034, 0.012), (0, 0.018)], (0, 0, 0), "brass", seg=12)
                    M.ball(0.016, (0, -0.092, 0), "brass", seg=6, rings=5)
        M.tube([(-0.40, 1.24, 0), (-0.53, 1.28, 0), (-0.60, 1.14, 0.02), (-0.61, 0.90, 0.02)], 0.012, "cloth", seg=4, tint=HEMP[1], smooth_path=2)
        wisp(M, R, (-0.61, 0.90, 0.02), (0, -1, 0), 7, 0.11, 0.05)

    yaw = -52
    at = (-11.84, 1.02)
    with M.part("calf", origin=(at[0], ground(*at), at[1])):
        M.anchor("calf", (at[0], ground(*at), at[1]))
        with cow(M, at, yaw):
            for x, lean in ((0.12, 0.05), (-0.13, -0.04)):
                for s in (-1, 1):
                    match(M, (x, 0.74, s * 0.07), (x + lean, 0.02, s * 0.125), head=CHAR, r=0.0185)
            with M.at((-0.17, 0.800, 0), (0, 0, -88)):
                acorn(M, 0.42, 0.150, ("#8a5a30", "#a8743c", "#b98345", "#c9975a"))
            M.tube([(0.16, 0.84, 0), (0.24, 0.95, 0)], [0.040, 0.036], "old_timber", seg=6, tint="#c9a07c")
            with M.at((0.300, 0.995, 0), (0, 14, 0)):  # a hazelnut: where it sat in its husk it is pale
                M.lathe([(0, 0.095), (0.030, 0.092), (0.064, 0.080), (0.068, 0.070), (0.098, 0.020), (0.106, -0.030), (0.090, -0.085), (0.050, -0.122), (0.012, -0.142), (0, -0.144)], (0, 0, 0), "white_gloss", seg=14, rot=(0, 0, -96),
                        tint=["#f0d9b0", "#f0d9b0", "#e3c698", "#a86a3c", "#b47444", "#a8683a", "#a8683a", "#945a32", "#d9b98a", "#d9b98a"])
                for s in (-1, 1):
                    M.ball(0.011, (0.092, -0.004, s * 0.028), "black_gloss", seg=6, rings=4)
                    M.ball(0.025, (0.030, 0.050, s * 0.088), "black_gloss", seg=8, rings=5)
                ears_and_horns(M, (-0.045, 0.070, 0), 0.060, 0.0, 0.11, reach=0.20)
            M.tube([(-0.27, 0.81, 0), (-0.34, 0.84, 0), (-0.37, 0.74, 0.01), (-0.38, 0.64, 0.02)], [0.010, 0.010, 0.010, 0.016], "cloth", seg=4, tint=HEMP[0], smooth_path=2)


def bucket(M, at, rot, handle):
    """Tin, with a handle of wire. handle: how far it has fallen over."""
    r = 0.115
    h = r * 1.75
    with M.at(at, rot):
        M.lathe([(0, 0.008), (r * 0.74, 0.0), (r * 0.78, 0.012), (r * 0.90, h * 0.55), (r * 0.915, h * 0.58), (r * 0.92, h * 0.62), (r, h * 0.97), (r * 1.05, h), (r * 0.985, h * 1.01), (r * 0.75, 0.03), (0, 0.028)], (0, 0, 0), "tin", seg=14, tint=["#e3e6e8"] * 9 + ["#8f9499"] * 2)
        a = math.radians(handle)
        M.tube([(math.cos(q) * r * 1.0, h * 0.90 + math.sin(q) * r * 1.0 * math.cos(a), math.sin(q) * r * 1.0 * math.sin(a)) for q in np.linspace(0, math.pi, 9)], 0.0065, "iron", seg=4)


def stool(M, at, rot):
    """For whoever milks. Three legs stand on any ground."""
    with M.at(at, rot):
        M.lathe([(0, 0.165), (0.112, 0.165), (0.122, 0.175), (0.122, 0.195), (0.112, 0.204), (0, 0.200)], (0, 0, 0), "pine", seg=14, tint="#f6cf96")
        for k in range(3):
            a = k * 2.094 + 0.4
            M.tube([(math.sin(a) * 0.060, 0.175, math.cos(a) * 0.060), (math.sin(a) * 0.110, 0.0, math.cos(a) * 0.110)], [0.017, 0.013], "pine", seg=6, tint="#f6cf96")


def clothes_peg(M, at, rot):
    """In life size: two halves and a spring. Its jaws are at the origin, its
    length goes along x."""
    L = 1.36
    half = [(0.0, 0.006), (0.03, 0.000), (0.16, 0.002), (0.20, 0.022), (0.24, 0.022), (0.28, 0.002), (0.60, 0.004), (L * 0.62, 0.040), (L, 0.105), (L, 0.165), (L * 0.97, 0.178), (0.62, 0.128), (0.30, 0.126), (0.10, 0.096), (0.0, 0.052)]
    w = 0.095
    with M.at(at, rot):
        for s in (-1, 1):
            v = [(x, y * s, z * w) for z in (-1, 1) for x, y in half]
            n = len(half)
            # the side is cut up so that no piece of it is hollow
            mid = [(0, 1, 13, 14), (1, 2, 12, 13), (2, 3, 4, 5, 12), (5, 6, 11, 12), (6, 7, 11), (7, 8, 9, 10, 11)]
            side = [tuple(i + n for i in m) for m in mid] + [m[::-1] for m in mid]
            rim = [((i + 1) % n, i, i + n, (i + 1) % n + n) for i in range(n)]
            f = side + [r_[::-1] for r_ in rim]
            M.mesh(v, f if s < 0 else [q[::-1] for q in f], "pine", tint="#f3cd98", grain="x")
        # the spring: three turns in the middle, and an arm over each half
        x, turns = 0.555, 3
        coil = [(x + 0.052 * math.cos(q), 0.052 * math.sin(q), -0.085 + 0.170 * k / 21) for k, q in enumerate(np.linspace(0, 6.283 * turns, 22))]
        M.tube(coil, 0.015, "tin", seg=5, tint="#eef0f2")
        for s in (-1, 1):
            M.tube([coil[0 if s < 0 else -1], (x - 0.06, s * 0.10, s * 0.105), (0.30, s * 0.139, s * 0.100), (0.285, s * 0.139, 0), (0.285, s * 0.136, -s * 0.085)], 0.012, "tin", seg=5, tint="#eef0f2")


FENCE = ((-12.62, 1.54), (-13.40, 1.50), (-13.50, 0.76), (-13.47, 0.02), (-13.36, -0.68), (-12.62, -0.80), (-11.92, -0.78), (-11.28, -0.66), (-11.14, 0.06), (-11.16, 0.80), (-11.24, 1.50))


def fence(M):
    """Matches and two rounds of string. Nobody has ever run away: the gate is
    only there because every pasture has one."""
    R = random.Random("fence")
    tops = []
    for x, z in FENCE:
        y, a, b = ground(x, z), R.uniform(-0.05, 0.05), R.uniform(-0.05, 0.05)
        match(M, (x, y - 0.06, z), (x + a, y + 1.00 + R.uniform(-0.03, 0.03), z + b), head="#93503f", r=0.024)
        tops.append((V(x, y, z), V(a, 1.00, b)))
    for h in (0.52, 0.86):
        on = [p + d * h for p, d in tops]
        for p, q in zip(on, on[1:]):
            cord(M, p, q, R.uniform(0.02, 0.05), 0.0085, 4)
        for p in on if h > 0.8 else on[:3] + on[-2:]:
            tied(M, p, 0.036, 1, 0.0095)
    # the gate bites the post at one end, and a loop holds it at the other
    p, d = tops[-1]
    q, _ = tops[0]
    yaw = math.degrees(math.atan2(-(q[2] - p[2]), q[0] - p[0]))
    clothes_peg(M, tuple(p + d * 0.70 + V(0.12, 0.0, 0.045)), (0, yaw, 1.5))
    e = tops[0][0] + tops[0][1] * 0.71
    tied(M, tuple(e + V(0.03, 0, 0.02)), 0.085, 2, 0.011)
    # the bucket dries on one post, the stool hangs on another
    a, d = tops[1]
    bucket(M, tuple(a + d + V(0.0, 0.085, 0)), (184, 20, 7), handle=60)
    a, d = tops[8]
    stool(M, tuple(a + d * 0.86 + V(0.10, -0.075, 0.035)), (0, 24, 80))


def washing(M):
    """Between two flower sticks. The one in the patch does not miss his trousers."""
    R = random.Random("washing")
    a, b = V(-13.42, 0, -1.02), V(-11.72, 0, -1.06)
    for p, h in ((a, 3.05), (b, 2.95)):
        y = ground(p[0], p[2])
        M.tube([(p[0], y - 0.05, p[2]), (p[0] + 0.02, y + h * 0.5, p[2] + 0.01), (p[0] + (0.05 if p is a else -0.05), y + h, p[2])], [0.034, 0.031, 0.028], "pine", seg=7, tint="#e7c48f")
        p[0] += 0.045 if p is a else -0.045
        p[1] = y + h - 0.09
        tied(M, tuple(p), 0.036, 2)
    line = lambda s: a + (b - a) * s - UP * 0.26 * 4 * s * (1 - s)
    M.tube([tuple(line(s)) for s in np.linspace(0, 1, 13)], 0.0085, "cloth", seg=3, caps=False, tint=HEMP[0])

    def peg_at(s):
        p = line(s)
        M.box((0.018, 0.075, 0.034), (p[0], p[1] + 0.006, p[2]), "pine", bevel=0, tint="#ffe2b0", rot=(0, 0, R.uniform(-8, 8)))

    def hang(s0, s1, drop, tint, shape, nu=8, nv=6, blow=0.06):
        """A piece of cloth on the line from s0 to s1. shape(q, v) is how far it
        reaches to the side there: q across (-1..1), v down (0..1)."""
        m = (s0 + s1) / 2
        w = (s1 - s0) * (b - a)[0] / 2
        ph = R.random() * 6

        def at(u, v):
            q = u * 2 - 1
            p = line(m + q * (s1 - s0) / 2)
            x = line(m)[0] + shape(q, v) * w
            belly = blow * v * (1.0 + 0.5 * math.sin(q * 3 + ph)) + 0.016 * math.sin(q * 8 + v * 3 + ph) * v ** 0.5
            return (x, p[1] - 0.012 - drop * v + 0.012 * math.sin(q * 5 + ph) * v, p[2] + belly)

        M.sheet(lambda u, v: at(u, 1 - v), nu, nv, "cloth", tint=(lambda u, v: srgb(tint(u, 1 - v))) if callable(tint) else tint, two_sided=True, thick=0.006)
        for s in (s0 + 0.012, s1 - 0.012):
            peg_at(s)

    m = (a + b) / 2
    way = unit(b - a)
    with M.part("washing", origin=tuple(m)):  # it swings on the line, all of it
        M.anchor("washing", tuple(m), axis=[round(float(c), 4) for c in way], degrees=9)
        # a dress, his trousers, a shirt with stripes, and two socks
        hang(0.10, 0.27, 0.46, lambda u, v: "#fff4dc" if v > 0.84 or v < 0.04 else "#f29cb4", lambda q, v: q * (0.62 + 0.95 * v ** 1.3 - 0.16 * math.sin(v * 4.5)), blow=0.10)
        blue = lambda u, v: "#f2c14e" if 0.55 < v < 0.80 and 0.60 < u < 0.90 else "#5a94c9"
        for s in (-1, 1):
            hang(0.445 + s * 0.046 - 0.046, 0.445 + s * 0.046 + 0.046, 0.66, blue if s > 0 else "#5a94c9", lambda q, v, s=s: q * (1.0 - 0.12 * v) + s * 0.30 * v, nu=4, nv=7, blow=0.07 + 0.03 * s)
        hang(0.60, 0.76, 0.36, lambda u, v: "#f6c65b" if int(v * 7.99) % 2 else "#fff4dc", lambda q, v: q * (1.0 + (0.52 * max(0, 1 - abs(v - 0.16) / 0.22) if abs(q) > 0.7 else 0)), nu=8, nv=8, blow=0.05)
        for s, c in ((0.835, "#7cc0d8"), (0.895, "#7cc0d8")):
            hang(s - 0.020, s + 0.020, 0.22, lambda u, v, c=c: "#fff4dc" if v > 0.86 or v < 0.12 else c, lambda q, v: q + 0.9 * max(0, v - 0.62) * 2.2 * (q > -0.5), nu=4, nv=6, blow=0.03)


# ---------------------------------------------------------------- what else has been left about


def slab(M, q, thick, mat, tint):
    """A board from its four corners, counter-clockwise as one sees its good side."""
    q = [V(*p) for p in q]
    n = unit(np.cross(q[1] - q[0], q[3] - q[0]))
    M.mesh([tuple(p) for p in q] + [tuple(p - n * thick) for p in q], [(0, 1, 2, 3), (7, 6, 5, 4)] + [(i, i + 4, (i + 1) % 4 + 4, (i + 1) % 4) for i in range(4)], mat, tint=tint, grain="x")


def barrow(M):
    """It takes one radish, and then it is full."""
    R = random.Random("barrow")
    x, z = -10.27, 1.80
    yellow, old = "#f4bd45", "#e0a233"
    with M.at((x, ground(x, z) - 0.01, z), (0, -13, 0)):
        lo, hi = ((-0.25, 0.27), (0.25, 0.27), 0.16), ((-0.36, 0.56), (0.40, 0.56), 0.25)
        mix = lambda k: tuple(tuple(a + (b - a) * k for a, b in zip(p, q)) for p, q in zip(lo[:2], hi[:2])) + (lo[2] + (hi[2] - lo[2]) * k,)
        slab(M, [(-0.25, 0.285, 0.16), (0.25, 0.285, 0.16), (0.25, 0.285, -0.16), (-0.25, 0.285, -0.16)], 0.022, "pine", "#e9b873")
        for k0, k1, c in ((0.0, 0.485, old), (0.515, 1.0, yellow)):  # two boards to each side
            (a, b, w), (c_, d, v) = mix(k0), mix(k1)
            for s in (-1, 1):
                q = [(a[0], a[1], s * w), (b[0], b[1], s * w), (d[0], d[1], s * v), (c_[0], c_[1], s * v)]
                slab(M, q if s > 0 else q[::-1], 0.022, "white_gloss", c)
            slab(M, [(b[0], b[1], w), (b[0], b[1], -w), (d[0], d[1], -v), (d[0], d[1], v)], 0.022, "white_gloss", c)
            slab(M, [(a[0], a[1], -w), (a[0], a[1], w), (c_[0], c_[1], v), (c_[0], c_[1], -v)], 0.022, "white_gloss", c)
        for s in (-1, 1):
            M.tube([(0.53, 0.155, s * 0.060), (0.20, 0.235, s * 0.125), (-0.28, 0.325, s * 0.185), (-0.50, 0.395, s * 0.200), (-0.66, 0.405, s * 0.200)], [0.022, 0.022, 0.021, 0.018, 0.021], "pine", seg=7, tint="#e9b873")
            M.tube([(-0.17, 0.31, s * 0.165), (-0.21, 0.0, s * 0.195)], [0.020, 0.017], "pine", seg=6, tint="#e9b873")
        with M.at((0.52, 0.155, 0), (90, 0, 0)):  # the wheel
            M.lathe([(0.128, -0.022), (0.150, -0.022), (0.156, 0.0), (0.150, 0.022), (0.128, 0.022), (0.128, -0.022)], (0, 0, 0), "pine", seg=18, tint="#d99f5c")
            M.lathe([(0.151, -0.016), (0.161, -0.014), (0.161, 0.014), (0.151, 0.016)], (0, 0, 0), "tin", seg=18)
            M.cyl(0.032, 0.060, (0, 0, 0), "pine", seg=10, tint="#d99f5c")
            M.cyl(0.011, 0.165, (0, 0, 0), "iron", seg=6)
            for k in range(6):
                a = k * math.pi / 3
                M.tube([(math.sin(a) * 0.028, 0, math.cos(a) * 0.028), (math.sin(a) * 0.132, 0, math.cos(a) * 0.132)], 0.010, "pine", seg=4, caps=False, tint="#e9b873")
        # the harvest, its leaves over the edge and its tail in the air
        with M.at((0.030, 0.640, 0.0), (6, 12, 66)):
            crown = radish_root(M, R, (0, 0, 0), 0.235, 0.62, seg=14)
            for h, up, L, bend in ((0.5, 74, 0.85, 62), (2.6, 60, 1.00, 74), (4.4, 66, 0.90, 50)):
                M.grow(radish_leaf(R, arch(crown + V(0.03 * math.cos(h), -0.01, 0.03 * math.sin(h)), h, up, L, bend, n=7), h, wide=0.21, r=0.028, twist=R.uniform(-15, 15), veins=4))


def rake(M):
    """Small, for a small garden. It leans on the arm of the one who has the time."""
    a, b = V(-5.82, 0, 0.92), V(-6.09, 1.80, 0.52)
    a[1] = ground(a[0], a[2])
    d = unit(b - a)
    M.tube([tuple(a), tuple((a + b) / 2 + V(0.006, 0, 0.008)), tuple(b + d * 0.05)], 0.017, "pine", seg=6, tint="#f1c98f")
    side = unit(np.cross(d, V(-0.2, 0.1, 1)))
    n = unit(np.cross(side, d))
    M.tube([tuple(b - side * 0.20), tuple(b), tuple(b + side * 0.20)], [0.017, 0.020, 0.017], "white_gloss", seg=6, tint="#ef93ab")
    for k in range(7):
        p = b + side * (k - 3) * 0.060
        M.tube([tuple(p), tuple(p + n * 0.045 + d * 0.006), tuple(p + n * 0.095 - d * 0.016)], [0.0085, 0.0080, 0.0050], "pine", seg=4, tint="#f1c98f")


def lamp(M):
    """Hangs from his other arm, for whoever comes home late."""
    x, z = CROW
    with M.at((x, ground(x, z), z), (-2, -14, 2.5)):
        top = (0.800, 1.768, 0.006)
        with M.at(top):
            M.tube([(math.cos(a) * 0.033, -0.006 + math.sin(a) * 0.036, 0.0) for a in np.linspace(0, 6.283, 9)], 0.006, "iron", seg=4, caps=False)
            with M.at((0, -0.040, 0), (2, 0, -2.5)):
                M.tube([(0, 0.0, 0), (0, -0.05, 0)], 0.006, "iron", seg=4, caps=False)
                M.lathe([(0, -0.100), (0.060, -0.101), (0.070, -0.099), (0.064, -0.090), (0.030, -0.064), (0.020, -0.050), (0, -0.045)], (0, 0, 0), "white_gloss", seg=12, tint="#4f93cf")
                M.lathe([(0, -0.252), (0.058, -0.252), (0.062, -0.244), (0.062, -0.226), (0.052, -0.220), (0, -0.220)], (0, 0, 0), "white_gloss", seg=12, tint="#4f93cf")
                M.lathe([(0.048, -0.221), (0.055, -0.190), (0.055, -0.135), (0.046, -0.101)], (0, 0, 0), "glass", seg=12)
                for k in range(4):
                    a = k * 1.571 + 0.785
                    M.tube([(math.sin(a) * 0.059, -0.222, math.cos(a) * 0.059), (math.sin(a) * 0.060, -0.100, math.cos(a) * 0.060)], 0.005, "iron", seg=4, caps=False)
                M.ball(0.024, (0, -0.172, 0), "bulb", seg=8, rings=6, squash=1.3)
                M.light("lamp", (0, -0.172, 0), watts=10, color="#ffc27a", radius=0.03)


def arched(w, h):
    """The outline of a small door, from its lower left corner round to the right."""
    return [(-w, 0.0), (w, 0.0)] + [(w * math.cos(q), h - w + w * math.sin(q)) for q in np.linspace(0, math.pi, 7)]


def plate(M, edge, z0, z1, mat, tint):
    """A flat piece with that outline, from z0 to z1."""
    n = len(edge)
    M.mesh([(x, y, z1) for x, y in edge] + [(x, y, z0) for x, y in edge], [tuple(range(n))] + [((i + 1) % n, i, i + n, (i + 1) % n + n) for i in range(n)], mat, tint=tint)


def shell_house(M):
    """A snail has moved out and somebody has moved in. The door is as high as a
    mouse."""
    x, z = -12.95, 1.90
    y = ground(x, z) + 0.17
    M.rock(0.46, (x + 0.03, y + 0.02, z - 0.05), "stone", 0.12, tint="#efe9df", squash=0.66, div=1, seed=8)
    bone, band = paint("#f4d98c"), paint("#6f4326")
    # the spire looks at the one who looks, and the mouth is on the ground
    S = unit(V(0.30, 0.26, 0.90))
    X = V(math.cos(math.radians(-22)), math.sin(math.radians(-22)), 0)
    X = unit(X - S * (X @ S))
    B = np.stack([X, S, np.cross(X, S)], 1)
    turns, n, m, c0, r0, low = 4, 46, 12, 0.140, 0.155, 0.250

    def skin_at(q, a, out=0.0):
        k = math.exp(0.122 * q)
        o = V(math.cos(q), 0, math.sin(q))
        return B @ (o * c0 * k - UP * low * k + (o * math.cos(a) + UP * math.sin(a)) * (r0 * k + out)), B @ (o * math.cos(a) + UP * math.sin(a))

    rows, tints = [], []
    for i in range(n + 1):  # a tube that grows as it goes round
        q = 2 * math.pi * turns * (i / n - 1)
        rows.append([skin_at(q, 2 * math.pi * j / m, 0.014 * max(0, i - n + 1))[0] for j in range(m)])
        t = [bone * (0.86 + 0.18 * noise(Vector((q * 2.2, j * 0.45, 2)))) * (0.90 if i % 3 == 0 else 1) for j in range(m)]
        for j in (1, 3, 5):
            t[j] = t[j] * 0.15 + band * 0.85
        tints.append(t if i < n else [paint("#fff6e4")] * m)
    rest = V(x, y + 0.245 - min(p[1] for row in rows for p in row), z - 0.03)
    with M.at(tuple(rest)):
        skin(M, rows, "white_gloss", tints, shut=True)
        p, d = skin_at(-0.42, 1.30)
        up = unit(UP - d * d[1])
        turned = [math.degrees(c) for c in Matrix(np.stack([np.cross(up, d), up, d], 1).tolist()).to_euler()]
        with M.at(tuple(p - up * 0.085), turned):
            plate(M, arched(0.068, 0.192), -0.06, 0.010, "white_gloss", "#fff6e4")
            plate(M, arched(0.054, 0.176), 0.0, 0.016, "white_gloss", "#4f93cf")
            for s in (-1, 1):
                M.box((0.004, 0.13, 0.003), (s * 0.018, 0.070, 0.0165), "white_gloss", bevel=0, tint="#33628f", skip="k")
            M.ball(0.008, (0.036, 0.080, 0.021), "brass", seg=6, rings=5)
        M.ball(0.075, tuple(p - up * 0.120 + d * 0.050), "stone", seg=9, rings=5, squash=0.45, tint="#efe9df")
        p, d = skin_at(-2.1, 1.25)  # a window upstairs
        turned = [math.degrees(c) for c in Matrix(np.stack([unit(np.cross(UP, d)), unit(np.cross(d, np.cross(UP, d))), d], 1).tolist()).to_euler()]
        with M.at(tuple(p), turned):
            M.lathe([(0.046, -0.02), (0.045, 0.010), (0.035, 0.011), (0.033, 0.004), (0, 0.004)], (0, 0, 0), "white_gloss", seg=12, rot=(90, 0, 0), tint=["#fff6e4", "#fff6e4", "#fff6e4", "#7fa6b8", "#a9cbd6"])
            for a in (0, 90):
                M.box((0.072, 0.006, 0.005), (0, 0, 0.006), "white_gloss", rot=(0, 0, a), bevel=0, tint="#fff6e4", skip="k")
        p, _ = skin_at(-1.25, 0.35)  # and a pipe for the stove
        M.tube([tuple(p - UP * 0.05), tuple(p + UP * 0.10), tuple(p + V(0.012, 0.145, 0)), tuple(p + V(0.055, 0.165, 0))], 0.020, "tin", seg=8)


# ---------------------------------------------------------------- all of it


def build(M):
    start(M)
    for make in (great_carrot, cracked, dug, skids, rope, grandfather, girl, dog, small_carrot, radishes, pea, ladder, patch, signs, question, barrow, scarecrow, rake, lamp, cows, fence, washing, shell_house):
        make(M)
