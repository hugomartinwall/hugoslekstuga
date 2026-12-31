"""
Surferdude: the upper town. Trappgränd, Klockgatan and Skolgatan, one over the
other above the main street, and the ledge with the bell tower.

    export DYNING_LAND=... DYNING_BUILT=... DYNING_LAYERS=...
    python scripts/dyning/blender/town_high.py [OUT_DIR] [--look NAME ...]

Paved at y 9.65 (z -135..-110), 16.45 (z -164..-146), 24.05 (z -193..-174)
and 31.55 (the ledge). South of z -110 is the lower town (town_low.py): it
holds up the edge of Trappgränd and has the stairs that lead to it.

How it is made: a house is walls with holes in them, bands, sills and
shutters, a roof with thickness, and for his feet a few clean blocks. The
things in the holes and on the streets are from props.py. Every house has a
frame of its own (At): x to the right, y up, z out of its front.
"""
import math
import os
import sys

import bpy  # noqa: F401  first: mathutils only exists once Blender does
import numpy as np

import ground as earth
import kit
from kit import *  # noqa: F401,F403
from places import ball, torus
from kit import BOUNCE, REPO, District, HOLDS, SMOOTH, THROUGH, beam, colour, ground, lathe, lin, mix, out_dir, pole, prism, quad, rope, sag, sheet, slab, sweep, tube_profile, unit

A = np.array
Y1, Y2, Y3, Y4 = 9.65, 16.45, 24.05, 31.55     # the pavings
OUTER = 0.35                                    # how thick a wall is: the windows and doors of props.py are made for it

# ----------------------------------------------------------------------
# earth: what this district needs dug (asked for in content/grading.ts; done here as long as it is not there)
# ----------------------------------------------------------------------
SPADE = [dict(x=-20, z=-183.5, w=22, d=11, y=20.0, b=0.0, soft=4.5), dict(x=45, z=-216, w=22, d=48, y=24.0, b=-0.05, soft=10), dict(x=118, z=-203, w=12, d=12, y=24.4, b=0.0, soft=6),
         dict(x=-14, z=-142.5, w=62, d=7, y=15.9, b=0.0, soft=3.5), dict(x=5, z=-171, w=88, d=8, y=22.5, b=0.0, soft=3.5)]


def dig():
    said = open(os.path.join(REPO, "lib/dyning/content/grading.ts")).read()
    h = earth._load(); c = (np.arange(earth.N) + 0.5) * earth.CELL - earth.SIZE / 2; X, Z = np.meshgrid(c, c)
    for s in SPADE:
        if f"x: {s['x']}, z: {s['z']}," in said:
            continue   # it is in the table: the packer brings the ground
        off = np.hypot(np.maximum(0, np.abs(X - s["x"]) - s["w"] / 2), np.maximum(0, np.abs(Z - s["z"]) - s["d"] / 2)); k = np.clip(1 - off / s["soft"], 0, 1); k = k * k * (3 - 2 * k)
        h += (s["y"] + s["b"] * np.clip(Z - s["z"], -s["d"] / 2, s["d"] / 2) - h) * k


# ----------------------------------------------------------------------
# colours
# ----------------------------------------------------------------------
WARM, OCHRE, CORALLE, SEAGREEN, BLUE, ROSE, BUTTER, CLAY = "#f6ecd9", "#e6b566", "#e58d6e", "#a5ccb4", "#a3c0d2", "#efc0aa", "#f0d793", "#d18660"
TEALE, MUSTARD, CHALK, NAVY, GREENE, WINE = "#2c8f88", "#d99f2b", "#f5f0e4", "#386a94", "#4f7c56", "#8e3f38"
IRONE, OAK, PALE, SOOT = "#2f3336", "#b28a5c", "#d9c39c", "#1b2226"
WHITE = (1.0, 1.0, 1.0)
GRAIN = 2.3      # m: a wall has a corner at least this often, for the light that is kept in them


def ticks(a, b, more=()):
    """From a to b with no step longer than GRAIN, by way of `more`."""
    v = sorted({round(float(q), 4) for q in (a, b, *more) if min(a, b) - 1e-6 <= q <= max(a, b) + 1e-6}); out = [v[0]]
    for p, q in zip(v[:-1], v[1:]):
        n = max(1, int(math.ceil((q - p) / GRAIN - 1e-6))); out += [p + (q - p) * i / n for i in range(1, n + 1)]
    return out


# ----------------------------------------------------------------------
# a place of its own
# ----------------------------------------------------------------------
def flat(what):
    if what is None:
        return []
    if isinstance(what, (list, tuple)):
        return [g for q in what for g in flat(q)]
    return [what]


class At:
    """x to the right, y up, z towards you, turned by yaw about the origin."""

    def __init__(self, d, x, y, z, yaw=0.0):
        self.d = d; self.o = A([x, y, z], float); self.yaw = yaw; self.M = RY(yaw)

    def p(self, x, y=None, z=None):
        q = A(x if y is None else (x, y, z), float); return q @ self.M.T + self.o

    def at(self, x, y, z, yaw=0.0):
        return At(self.d, *self.p(x, y, z), self.yaw + yaw)

    def turn(self, what):
        return [g.xf(self.M, self.o) for g in flat(what)]

    def add(self, what, layer, tint=None, along=None, longest=99.0, **k):
        """The pieces come small enough already (GRAIN): cutting long thin ones up afterwards makes three of each."""
        self.d.add(self.turn(what), layer, tint, along=None if along is None else self.M @ A(along, float), longest=longest, **k); return self

    def block(self, x0, x1, y0, y1, z0, z1, fabric="stone", hold=0):
        self.d.solid(slab(x0, x1, y0, y1, z0, z1).xf(self.M, self.o), fabric, hold); return self

    def hard(self, g, fabric="stone", hold=0):
        self.d.solid(g.xf(self.M, self.o), fabric, hold); return self

    def put(self, name, x, y, z, yaw=0.0, scale=1.0, tint=None):
        self.d.put(name, self.p(x, y, z), self.yaw + yaw, scale, tint); return self

    def lamp(self, x, y, z, **k):
        self.d.lamp(self.p(x, y, z), **k); return self

    def spot(self, id, kind, x, y, z, yaw=0.0, note=None):
        self.d.spot(id, kind, self.p(x, y, z), self.yaw + yaw, note); return self

    def line(self, kind, a, b, yaw=None):
        self.d.line(kind, self.p(a), self.p(b), None if yaw is None else self.yaw + yaw); return self


# ----------------------------------------------------------------------
# small joinery
# ----------------------------------------------------------------------
def band(a, b, w, h, out=(0, 0, 1), ch=0.012, caps=True):
    """A strip lying on a wall from a to b: w across, h proud of it, its edges taken off. No back."""
    a, b, out = A(a, float), A(b, float), unit(A(out, float)); t = unit(b - a); s = np.cross(out, t); x = w / 2; ch = min(ch, h * 0.6, x * 0.6)
    prof = [(-x, 0, -1, 0), (-x, h - ch, -1, 0), (-x + ch, h, 0, 1), (x - ch, h, 0, 1), (x, h - ch, 1, 0), (x, 0, 1, 0)]
    P = []; N = []; m = max(1, int(math.ceil(np.linalg.norm(b - a) / GRAIN)))
    for r in range(m + 1):
        q = a + (b - a) * r / m
        for u, v, nu, nv in prof:
            P.append(q + s * u + out * v); N.append(s * nu + out * nv)
    T = [t_ for r in range(m) for i in range(5) for t_ in ((r * 6 + i, r * 6 + i + 1, r * 6 + i + 7), (r * 6 + i, r * 6 + i + 7, r * 6 + i + 6))]; g = [Geo(P, T, N, WHITE)]
    if caps:
        for q, sg, k in ((a, -1, 0), (b, 1, 6 * m)):
            g.append(Geo(P[k:k + 6], [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 5)], t * sg, WHITE))
    return g


def face(x0, x1, y0, y1, z=0.0, holes=(), sign=1.0, extra=()):
    """A flat wall face in the plane z, with holes (x0, x1, y0, y1). One piece, so nothing cracks. extra: more x's to cut at."""
    xs = ticks(x0, x1, [q for h in holes for q in h[:2]] + list(extra)); ys = ticks(y0, y1, [q for h in holes for q in h[2:4]])
    P = [(x, y, z) for y in ys for x in xs]; w = len(xs); T = []
    for j in range(len(ys) - 1):
        for i in range(w - 1):
            cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
            if any(h[0] < cx < h[1] and h[2] < cy < h[3] for h in holes):
                continue
            a = j * w + i; T += [(a, a + 1, a + w + 1), (a, a + w + 1, a + w)]
    return Geo(P, T, (0, 0, sign), WHITE)


def reveal(h, z0, z1, floor=True, arch=False):
    """The four sides of a hole through a wall between the planes z0 (front) and z1 (back)."""
    x0, x1, y0, y1 = h[:4]; r = (x1 - x0) / 2; top = y1 - r if arch else y1
    g = [quad((x0, y0, z1), (x0, y0, z0), (x0, top, z0), (x0, top, z1)), quad((x1, y0, z0), (x1, y0, z1), (x1, top, z1), (x1, top, z0))]
    if floor:
        g.append(quad((x0, y0, z1), (x1, y0, z1), (x1, y0, z0), (x0, y0, z0)))
    if arch:
        n = 12; a = np.linspace(math.pi, 0, n + 1); cx = (x0 + x1) / 2; P = []; N = []
        for t in a:
            c, s = math.cos(t), math.sin(t); P += [(cx + c * r, top + s * r, z0), (cx + c * r, top + s * r, z1)]; N += [(-c, -s, 0)] * 2
        g.append(Geo(P, [q for i in range(n) for q in ((2 * i, 2 * i + 1, 2 * i + 3), (2 * i, 2 * i + 3, 2 * i + 2))], N, WHITE))
    else:
        g.append(quad((x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)))
    for q in g[:2] + ([g[2]] if floor else []) + ([] if arch else [g[-1]]):   # look into the hole
        c = q.p.mean(0); m = A([(x0 + x1) / 2 - c[0], (y0 + y1) / 2 - c[1], 0]); f = unit(np.cross(q.p[1] - q.p[0], q.p[2] - q.p[0]))
        if f @ m < 0:
            f = -f
        q.n = np.tile(f, (len(q.p), 1)); q.wind_up()
    return g


def spandrel(h, z, sign=1.0):
    """What a round arch leaves of the square hole it stands in, in the plane z."""
    x0, x1, y0, y1 = h[:4]; r = (x1 - x0) / 2; cx = (x0 + x1) / 2; top = y1 - r; out = []
    for side in (-1, 1):
        a = np.linspace(math.pi if side < 0 else 0, math.pi / 2, 7); P = [(cx + side * r, y1, z)] + [(cx + math.cos(t) * r, top + math.sin(t) * r, z) for t in a]
        out.append(Geo(P, [(0, i, i + 1) for i in range(1, 7)], (0, 0, sign), WHITE))
    return out


def arc(cx, cy, r, z, w, h, n=12, a0=math.pi, a1=0.0):
    """A band laid round an arch."""
    a = np.linspace(a0, a1, n + 1); P = []; N = []; T = []; ch = min(0.012, h * 0.5)
    for t in a:
        c, s = math.cos(t), math.sin(t)
        for q, zz, nr, nz in ((r, 0, -1, 0), (r, h - ch, -1, 0), (r + ch, h, 0, 1), (r + w - ch, h, 0, 1), (r + w, h - ch, 1, 0), (r + w, 0, 1, 0)):
            P.append((cx + c * q, cy + s * q, z + zz)); N.append((c * nr, s * nr, nz))
    for i in range(n):
        for j in range(5):
            k = i * 6 + j; T += [(k, k + 1, k + 7), (k, k + 7, k + 6)]
    return Geo(P, T, N, WHITE)


def patch(a, b, c, e, n):
    """A flat or bent piece with those four corners (c over b, e over a), in steps of GRAIN."""
    a, b, c, e = (A(q, float) for q in (a, b, c, e)); m = lambda p, q: max(1, int(math.ceil(np.linalg.norm(q - p) / GRAIN))); w = max(m(a, b), m(e, c)); h = max(m(a, e), m(b, c)); u, v = np.meshgrid(np.linspace(0, 1, w + 1), np.linspace(0, 1, h + 1)); u, v = u.reshape(-1, 1), v.reshape(-1, 1)
    P = (a * (1 - u) + b * u) * (1 - v) + (e * (1 - u) + c * u) * v; i = (np.arange(h)[:, None] * (w + 1) + np.arange(w)[None]).ravel(); return Geo(P, np.concatenate([np.stack([i, i + 1, i + w + 2], 1), np.stack([i, i + w + 2, i + w + 1], 1)]), n, WHITE)


def cylinder_half(a, b, r, up=(0, 1, 0), n=5, ends=True, taper=1.0):
    """Half a pipe from a to b, its round side up: ridge tiles, the ends of the eaves' tiles."""
    a, b, up = A(a, float), A(b, float), A(up, float); t = unit(b - a); s = unit(np.cross(up, t)); u = np.cross(t, s); P = []; N = []
    for q, k in ((a, 1.0), (b, taper)):
        for i in range(n + 1):
            th = math.pi * i / n; v = s * math.cos(th) + u * math.sin(th); P.append(q + v * r * k); N.append(v)
    T = [q for i in range(n) for q in ((i, i + 1, i + n + 2), (i, i + n + 2, i + n + 1))]; g = [Geo(P, T, N, WHITE)]
    if ends:
        g.append(Geo(P[:n + 1], [(0, i, i + 1) for i in range(1, n)], -t, WHITE)); g.append(Geo(P[n + 1:], [(0, i, i + 1) for i in range(1, n)], t, WHITE))
    return g


# ----------------------------------------------------------------------
# roofs
# ----------------------------------------------------------------------
def pitch(o, a, b, c, e, layer="rooftile", tint=None, thick=0.11, under="planks", hard=True, ends=True, seed=1):
    """One side of a roof. a, b: the eave's corners (left, right as you look at it from outside), c, e: the ridge's, over b and over a."""
    a, b, c, e = (A(q, float) for q in (a, b, c, e)); n = unit(np.cross(b - a, e - a)); n = n if n[1] > 0 else -n; down = unit((a + b) / 2 - (c + e) / 2); k = n * thick
    pts = [a, b, c, e] if np.linalg.norm(c - e) > 0.02 else [a, b, c]; m = len(pts); tri = [(0, i, i + 1) for i in range(1, m - 1)]
    o.add(patch(a, b, c, e, n), layer, tint, along=down, small=False)
    o.add(patch(a - k, b - k, c - k, e - k, -n), under, "#b9a184", along=down, small=False)
    for i in range(m):
        p, q = pts[i], pts[(i + 1) % m]; s = np.cross(q - p, n); mid = (p + q) / 2 - sum(pts) / m; s = s if s @ mid > 0 else -s
        if i == 2 or (m == 3 and i > 0):
            continue   # the ridge side is under its cap
        o.add(patch(p, q, q - k, p - k, unit(s)), layer, "#c9a48e" if layer == "rooftile" else tint, small=False)
    if hard:
        P = pts + [q - k for q in pts]; T = [t for t in tri] + [(t[2] + m, t[1] + m, t[0] + m) for t in tri] + [t for i in range(m) for t in ((i, i + m, (i + 1) % m + m), (i, (i + 1) % m + m, (i + 1) % m))]
        g = Geo(P, T, (0, 1, 0), WHITE); f = np.cross(g.p[g.t[:, 1]] - g.p[g.t[:, 0]], g.p[g.t[:, 2]] - g.p[g.t[:, 0]]); mid = g.p.mean(0); bad = ((g.p[g.t].mean(1) - mid) * f).sum(1) < 0; g.t[bad] = g.t[bad][:, ::-1]
        o.d.solid(Geo.xf(g, o.M, o.o), "metal" if layer == "tin" else "tile")
    if ends and layer == "rooftile":   # the round ends of the lowest row, one after the other
        L = np.linalg.norm(b - a); cnt = max(2, int(round(L / 0.215))); r = 0.082; u = unit(b - a); out = []
        for i in range(cnt):
            q = a + u * ((i + 0.5) / cnt * L) + n * 0.012; out += cylinder_half(q + down * 0.055, q - down * 0.30, r, n, 4, True, 0.8)[:2]
        o.add([join(out)], layer, tint, along=down, small=True)
    return n


def caps(o, a, b, tint=None, r=0.115, step=0.36, up=(0, 1, 0)):
    """Ridge tiles from a to b, each over the end of the last."""
    a, b = A(a, float), A(b, float); L = np.linalg.norm(b - a); n = max(1, int(round(L / step))); t = (b - a) / n; g = []
    for i in range(n):
        g += cylinder_half(a + t * i - unit(t) * 0.03 + A([0, 0.012, 0]), a + t * (i + 1) + unit(t) * 0.03 - A([0, 0.012, 0]), r, up, 5, i in (0, n - 1), 0.93)
    o.add([join(g)], "rooftile", tint, along=unit(t), small=False)


def gable(o, x0, x1, z0, z1, eave, rise, axis="x", over=0.34, side=0.22, layer="rooftile", tint=None, skew=0.5):
    """Two sides and a ridge over the walls x0..x1, z0..z1 (outer faces) with the ridge along `axis`. skew: where the ridge lies between the two eaves."""
    if axis == "x":
        zm = z0 + (z1 - z0) * (1 - skew); f = rise / (z1 - zm); g = rise / (zm - z0); X0, X1 = x0 - side, x1 + side
        pitch(o, (X0, eave - f * over, z1 + over), (X1, eave - f * over, z1 + over), (X1, eave + rise, zm), (X0, eave + rise, zm), layer, tint)
        pitch(o, (X1, eave - g * over, z0 - over), (X0, eave - g * over, z0 - over), (X0, eave + rise, zm), (X1, eave + rise, zm), layer, tint)
        a, b = (X0 - 0.02, eave + rise - 0.02, zm), (X1 + 0.02, eave + rise - 0.02, zm)
    else:
        xm = x0 + (x1 - x0) * skew; f = rise / (x1 - xm); g = rise / (xm - x0); Z0, Z1 = z0 - side, z1 + side
        pitch(o, (x1 + over, eave - f * over, Z1), (x1 + over, eave - f * over, Z0), (xm, eave + rise, Z0), (xm, eave + rise, Z1), layer, tint)
        pitch(o, (x0 - over, eave - g * over, Z0), (x0 - over, eave - g * over, Z1), (xm, eave + rise, Z1), (xm, eave + rise, Z0), layer, tint)
        a, b = (xm, eave + rise - 0.02, Z0 - 0.02), (xm, eave + rise - 0.02, Z1 + 0.02)
    if layer == "rooftile":
        caps(o, a, b, tint)
    else:
        o.add(beam(a, b, 0.34, 0.05, WHITE), layer, tint, along=unit(A(b) - A(a)))


def hip(o, x0, x1, z0, z1, eave, rise, over=0.34, layer="rooftile", tint=None):
    """Four sides. On a square plan it comes to a point."""
    w, d = x1 - x0, z1 - z0; r = min(w, d) / 2; f = rise / r; e = eave - f * over; X0, X1, Z0, Z1 = x0 - over, x1 + over, z0 - over, z1 + over; top = eave + rise
    p, q = ((x0 + r, (z0 + z1) / 2), (x1 - r, (z0 + z1) / 2)) if w >= d else (((x0 + x1) / 2, z0 + r), ((x0 + x1) / 2, z1 - r))
    P, Q = A([p[0], top, p[1]]), A([q[0], top, q[1]]); a, b, c, g = A([X0, e, Z1]), A([X1, e, Z1]), A([X1, e, Z0]), A([X0, e, Z0])
    if w >= d:
        pitch(o, a, b, Q, P, layer, tint); pitch(o, c, g, P, Q, layer, tint); pitch(o, b, c, Q, Q, layer, tint); pitch(o, g, a, P, P, layer, tint); hips = ((a, P), (b, Q), (c, Q), (g, P))
    else:
        pitch(o, b, c, P, Q, layer, tint); pitch(o, g, a, Q, P, layer, tint); pitch(o, a, b, Q, Q, layer, tint); pitch(o, c, g, P, P, layer, tint); hips = ((a, Q), (b, Q), (c, P), (g, P))
    for s, t in hips:
        caps(o, s + unit(t - s) * 0.05, t, tint)
    if np.linalg.norm(P - Q) > 0.1:
        caps(o, P, Q, tint)


def coping(o, x0, x1, z0, z1, y, t=0.25, tint="#efe6d4", layer="flag", out=0.04, high=0.07, gaps=()):
    """What lies on a parapet: slabs that throw the rain off. gaps: sides left out, of 'n', 's', 'w', 'e'."""
    for k, a, b in (("s", (x0 - out, z1 - t / 2), (x1 + out, z1 - t / 2)), ("n", (x0 - out, z0 + t / 2), (x1 + out, z0 + t / 2)), ("w", (x0 + t / 2, z0 + t), (x0 + t / 2, z1 - t)), ("e", (x1 - t / 2, z0 + t), (x1 - t / 2, z1 - t))):
        if k in gaps:
            continue
        L = math.hypot(b[0] - a[0], b[1] - a[1]); n = max(1, int(round(L / GRAIN)))
        o.add(beam((a[0], y + high / 2, a[1]), (b[0], y + high / 2, b[1]), t + 2 * out, high, WHITE, ch=0.016, segs=n), layer, tint, along=(1, 0, 0) if k in "ns" else (0, 0, 1), small=False)


# ----------------------------------------------------------------------
# what is in the holes
# ----------------------------------------------------------------------
# what the props' builder calls them: the plain ones are lit after dark, NAME_dark never is
HOLES = {   # wide, high, over the floor, what stands in it
    "w": (0.9, 1.3, 0.95, "window_tall"), "s": (0.9, 1.3, 0.95, "window_tall"), "h": (0.9, 1.3, 0.95, "window_tall"), "x": (0.9, 1.3, 0.95, "window_tall"), "n": (0.6, 0.9, 1.35, "window_small"), "o": (0.8, 0.8, 1.5, "window_round"), "a": (0.9, 1.7, 0.9, "window_arch"),
    "S": (2.4, 1.8, 0.65, "window_shop"), "d": (1.0, 2.15, 0.0, "door_plain"), "p": (1.0, 2.15, 0.0, "door_panel"), "k": (1.0, 2.15, 0.0, "door_half"), "D": (1.6, 2.3, 0.0, "door_double"), "G": (2.6, 2.3, 0.0, "door_garage"),
    "b": (1.0, 2.15, 0.0, "door_panel"), "B": (1.6, 2.3, 0.0, "door_double"), "O": (1.0, 2.15, 0.0, "door_frame"),
}
BALCONY = {"b": ("balcony_iron_16", "balcony_wood_16"), "B": ("balcony_iron_26", "balcony_wood_26")}


def shutter(o, x, y, w, h, tint, side, how, hand):
    """One leaf, hinged at x. side: -1 on the left of the window, 1 on the right. how: 'open' flat on the wall, 'half' standing out, 'shut'."""
    a = {"open": 0.06, "half": 1.05 + hand.u(-0.25, 0.25), "shut": math.pi - 0.02}[how]; q = o.at(x, y, 0.035 if how != "shut" else -0.02, 0.0); s = side
    q = At(o.d, *q.o, o.yaw + (-a if s > 0 else a)); t = colour(tint) * hand.u(0.86, 1.06)
    q.add([beam((s * w / 2, 0.02, 0.018), (s * w / 2, h - 0.02, 0.018), w - 0.012, 0.03, WHITE, ch=0, up=(0, 0, 1))], "painted", t, along=(0, 1, 0), small=False, cast=False)
    q.add([band((s * 0.03, f * h, 0.033), (s * (w - 0.03), f * h, 0.033), 0.09, 0.016, caps=False, ch=0) for f in (0.16, 0.84)], "painted", t * 0.94, along=(1, 0, 0), small=True, cast=False)


def frame_of(o, h, trim, kind="plain", sill=True):
    """The painted band round a hole, and its sill."""
    x0, x1, y0, y1 = h; w = 0.11
    g = [band((x0 - w / 2, y0, 0), (x0 - w / 2, y1 + w, 0), w, 0.028, ch=0, caps=False), band((x1 + w / 2, y1 + w, 0), (x1 + w / 2, y0, 0), w, 0.028, ch=0, caps=False), band((x0, y1 + w / 2, 0), (x1, y1 + w / 2, 0), w, 0.028, ch=0, caps=False)]
    o.add(g, "plaster", trim, small=True, cast=False)
    if kind == "hood":
        o.add(band((x0 - w - 0.05, y1 + w + 0.03, 0), (x1 + w + 0.05, y1 + w + 0.03, 0), 0.075, 0.10), "flag", "#f2ead9", small=True, cast=False)
    if sill:
        o.add(beam((x0 - 0.09, y0 - 0.035, 0.02), (x1 + 0.09, y0 - 0.035, 0.02), 0.20, 0.07, WHITE, ch=0.014), "flag", "#f0e7d6", along=(1, 0, 0), small=True, cast=False)


def dark(o, h, glow=0.0, tint=SOOT, z=-0.88, more=0.65, down=1.0):
    """Behind the room the window brings along: what one sees through the hole from so far away that the window is not drawn."""
    x0, x1, y0, y1 = h; low = y0 - min(more * 0.6, down); o.add(quad((x0 - more, low, z), (x1 + more, low, z), (x1 + more, y1 + more, z), (x0 - more, y1 + more, z)), "plaster", tint if not glow else "#7a5a34", glow=glow, small=False, cast=False)


# ----------------------------------------------------------------------
# leaves: built, because one walks past them at arm's length
# ----------------------------------------------------------------------
LEAF = [lin("#5f8c3a"), lin("#47742f"), lin("#7fa648"), lin("#386327")]
BRACTS = {"magenta": ["#d6338a", "#c2247a", "#e85aa5"], "orange": ["#f08a4b", "#e8703c", "#f7a765"], "white": ["#fbf3e6", "#f4e7d2", "#ffffff"], "red": ["#cf3340", "#b8242f", "#e2555c"], "violet": ["#8f55c7", "#7b43b3", "#ab7ada"], "yellow": ["#f2c53d", "#e7b12c", "#f7d668"]}


def leaves(o, P, N, size, cols, seed=1, sway=0.25, shape=0.55, layer="cloth", droop=0.25):
    """A blade at each point: two triangles with a fold. P, N: (n, 3) places and the way each looks."""
    h = np.random.default_rng(abs(int(seed))); P = np.asarray(P, float); n = len(P)
    if not n:
        return
    N = unit(np.asarray(N, float) + h.normal(0, 0.45, (n, 3))); a = unit(np.cross(N, h.normal(0, 1, (n, 3)))); a = unit(a + A([0, -droop, 0])); b = unit(np.cross(N, a)); s = size * h.uniform(0.7, 1.25, n)[:, None]
    fold = N * s * 0.16; Q = np.stack([P - a * s * 0.5, P + b * s * shape * 0.5 + fold, P + a * s * 0.62, P - b * s * shape * 0.5 + fold], 1).reshape(-1, 3)
    i = np.arange(n)[:, None] * 4; T = np.concatenate([i + [0, 2, 1], i + [0, 3, 2]]); C = A([colour(c) for c in cols])[h.integers(len(cols), size=n)] * h.uniform(0.72, 1.18, (n, 1)); C = np.repeat(C, 4, 0) * np.tile([0.72, 1.0, 1.08, 1.0], n)[:, None]
    M = np.repeat(unit(N + A([0, 0.35, 0])), 4, 0); g = Geo(Q, T, M, np.clip(C, 0, 1)); w = np.tile([0.2, 0.7, 1.0, 0.7], n) * sway
    g.xf(o.M, o.o); o.d.add(g, layer, None, both=True, sway=np.clip(w, 0, 1), small=False, longest=9.0)


def cloud(h, c, r, n, squash=(1, 1, 1), shell=0.55):
    """n places in the outer part of a ball, and the way out of it."""
    v = unit(h.normal(0, 1, (n, 3))); q = v * h.uniform(shell, 1.0, n)[:, None] ** 0.7
    return A(c) + q * r * A(squash), v


SPRAY = {"magenta": ("bougain_a", "#ffffff"), "violet": ("bougain_a", "#d9b8ff"), "orange": ("bougain_b", "#ffffff"), "red": ("bougain_b", "#ffb0a4"), "white": ("bougain_c", "#ffffff"), "yellow": ("bougain_c", "#ffe48a")}
GREENS = ["#8fb45a", "#79a24a", "#a6c46c", "#6b9444"]


def spray(o, name, x, y, z, yaw=0.0, scale=1.0, tint="#ffffff", **k):
    """Something out of the cut-out picture, where this place says."""
    o.d.cut(name, o.p(x, y, z), o.yaw + yaw, scale=scale, tint=colour(tint), **k)


def stems(o, x0, x1, y0, y1, z, h, seed):
    L, H = x1 - x0, y1 - y0; m = max(1, int(L / 1.9)); near = {"door": 0.82, "gara": 1.5, "wind": 1.18, "lett": 0.3, "bicy": 0.9}
    full = [(q[1], near[q[0][:4]]) for q in o.d.props if q[0][:4] in near and q[0] != "window_box"]
    def room(x):   # 1 and more: nothing on this wall that the stem would go across. It goes up beside a door, not in it
        w = o.p(x, y0, z); return min([math.hypot(w[0] - p[0], w[2] - p[2]) / r for p, r in full if y0 - 0.3 < p[1] < y1 - 0.4], default=9.0)
    for k in range(m):
        x = x0 + L * (k + 0.5) / m + h.normal(0, 0.15); x = max((x + 0.1 * j for j in range(-16, 17) if x0 - 0.5 < x + 0.1 * j < x1 + 0.5), key=lambda v: min(room(v), 1.0) - 0.05 * abs(v - x)); t = np.linspace(0, 1, 6); path = np.stack([x + np.sin(t * 5 + k) * 0.13 * (0.4 + t), y0 - 0.05 + H * t * 0.95, z + 0.05 + 0.04 * np.sin(t * 9 + k)], 1); o.add(sweep(path, tube_profile(0.032, 5), WHITE, scale=np.linspace(1.15, 0.45, 6)), "bark", "#a8917a", along=(0, 1, 0), small=True)


def bougainvillea(o, x0, x1, y0, y1, z=0.0, kind="magenta", seed=1, dense=1.0, thick=0.22, hang=0.5):
    """Over a wall from x0 to x1: woody stems up from the foot, a mass of flowers at the top that hangs over."""
    h = np.random.default_rng(abs(int(seed))); L = x1 - x0; H = y1 - y0; stems(o, x0, x1, y0, y1, z, h, seed); name, tint = SPRAY[kind]; m = max(6, int(dense * (L + 0.4) * (4.2 + 1.9 * min(H, 3.0))))
    for k in range(m):
        x = x0 + (L * (k + 0.5) / m + h.normal(0, 0.3)); x = min(max(x, x0 + 0.2), x1 - 0.2); blob = 0.5 + 0.5 * math.sin(x * 2.1 + seed) * math.sin(x * 0.9 + seed * 2.3); low = y1 - (hang + blob * 0.55 * H); y = low + (y1 + 0.05 - low) * h.beta(2.0, 1.1); q = (y - low) / (y1 - low + 0.01); s_ = h.uniform(0.55, 0.85) * (0.75 + 0.35 * q)
        spray(o, name, x, y, z + 0.05 + thick * h.uniform(0.2, 1.0) * (0.5 + 0.6 * blob), h.normal(0, 0.32), s_, colour(tint) * h.uniform(0.82, 1.0), turn=h.uniform(0, TAU), lean=h.normal(0.08, 0.2), bow=0.16 * s_, cells=(3, 3), cast=False)
        if k % 4 == 0:
            spray(o, "creeper", x + h.normal(0, 0.2), y - 0.1, z + 0.035, h.normal(0, 0.15), s_ * 0.85, "#dfe8cf", turn=h.uniform(0, TAU), bow=0.05, cells=(3, 3), cast=False)


def creeper(o, x0, x1, y0, y1, z=0.0, seed=1, dense=1.0, cols=None):
    """Ivy flat on a wall, thinning out upwards."""
    h = np.random.default_rng(abs(int(seed))); L, H = x1 - x0, y1 - y0; nx = max(1, int(round(L / 0.72))); ny = max(1, int(round(H / 1.05)))
    for i in range(nx):
        reach_ = 0.45 + 0.65 * (0.5 + 0.5 * math.sin(i * 1.9 + seed) * math.cos(i * 0.8 - seed))
        for j in range(ny):
            if (j + 0.3) / ny < reach_:
                spray(o, "creeper", x0 + L * (i + 0.5) / nx + h.normal(0, 0.08), min(y0 + H * (j + 0.55) / ny + h.normal(0, 0.1), y1 - 0.45), z + 0.03 + 0.03 * ((i + j) % 3), h.normal(0, 0.08), h.uniform(0.95, 1.2) * max(L / nx, 0.8), colour("#ffffff") * h.uniform(0.78, 1.0), turn=h.normal(0, 0.12) + (math.pi if h.random() < 0.25 else 0), bow=0.06, cells=(2, 3), sway=0.08, cast=False)


def bushy(o, x, y, z, r, h_=None, kind=None, seed=1, dense=1.0, cols=None, size=0.10, squash=0.85):
    """A round shrub, in flower or not."""
    h = np.random.default_rng(abs(int(seed))); n = max(6, int(9 * dense)); name, tint = SPRAY[kind] if kind else ("leaves_a", None)
    for k in range(n):
        a = k * 2.4 + seed; e = 0.15 + 0.85 * ((k * 0.618) % 1.0); c, s_ = math.cos(e * 1.35), math.sin(e * 1.35); t = tint if kind and k % 4 else GREENS[k % 4]; q = name if kind and k % 4 else ("leaves_a", "leaves_b")[k % 2]
        spray(o, q, x + math.sin(a) * c * r * 0.5, y + r * squash * (0.45 + 0.75 * s_), z + math.cos(a) * c * r * 0.5, a, r * h.uniform(0.95, 1.25), t, lean=e * 1.1, turn=h.uniform(0, TAU), bow=0.22 * r, cells=(3, 3))


def citrus(o, x, y, z, high=2.1, r=0.75, seed=1, fruit="#f3c832", tub=True, trunk=True):
    """A lemon tree, in a tub or in the ground: clipped into a ball by somebody who does it every Sunday."""
    h = np.random.default_rng(abs(int(seed))); foot = y
    if tub:
        w = 0.27; o.add([beam((x, y, z), (x, y + 0.5, z), 2 * w, 2 * w, WHITE, ch=0.02)], "painted", ["#3b7f79", "#d9d3c4", "#a8553f", "#4d6f91"][seed % 4], along=(0, 1, 0), small=False); o.add([band((x - w - 0.015, y + f, z + w), (x + w + 0.015, y + f, z + w), 0.05, 0.015, caps=False) for f in (0.07, 0.43)], "metal", IRONE, small=True)
        o.add(quad((x - w, y + 0.503, z + w), (x + w, y + 0.503, z + w), (x + w, y + 0.503, z - w), (x - w, y + 0.503, z - w)), "forest", "#8a7460", small=True); o.block(x - w, x + w, y - 0.1, y + 0.5, z - w, z + w, "wood"); foot = y + 0.48
    c = foot + high - r * 0.9; o.add(pole((x, foot - 0.1, z), (x + h.normal(0, 0.05), c - r * 0.2, z + h.normal(0, 0.05)), 0.05, WHITE, sides=7, segs=4, wob=0.08, seed=seed, taper=(1.2, 0.8)), "bark", "#b7a48c", along=(0, 1, 0), small=False)
    for k in range(4):
        a = k * 1.6 + seed; o.add(pole((x, c - r * 0.35, z), (x + math.cos(a) * r * 0.6, c + r * 0.25, z + math.sin(a) * r * 0.6), 0.024, WHITE, sides=4, segs=2, wob=0.05, seed=seed + k), "bark", "#b7a48c", small=True)
    m = int(15 + 26 * r * r); lemons = fruit == "#f3c832" and "lemon_a" in kit.CUT
    for k in range(m):   # a ball of sprays, more or less round
        e = math.asin(max(-1.0, min(1.0, -0.75 + 1.7 * (k + 0.5) / m))); a = k * 2.39996 + seed; q = A([math.sin(a) * math.cos(e), math.sin(e) * 0.92, math.cos(a) * math.cos(e)]) * r * h.uniform(0.62, 0.86); nm = ("lemon_a", "leaves_a", "lemon_a")[k % 3] if lemons else ("leaves_a", "leaves_b")[k % 2]
        spray(o, nm, x + q[0], c + q[1], z + q[2], a + h.normal(0, 0.25), r * h.uniform(0.85, 1.15), "#ffffff" if nm == "lemon_a" else ["#79a24a", "#6b9444", "#8fb45a"][k % 3], lean=e * 0.9 + h.normal(0, 0.15), turn=h.uniform(0, TAU), bow=0.2 * r, cells=(2, 2), cast=k % 2 == 0)
    Q, _ = cloud(h, (x, c + 0.10 * r, z), r * 0.84, 6 if lemons else 18, (1, 0.72, 1), 0.92); o.add([join([ball(0.042, WHITE, sides=6, rings=4, at=q) for q in Q])], "plaster", fruit, small=True)


def cypress(o, x, y, z, high=6.5, r=0.62, seed=1):
    """A dark body and a coat of sprays that all point upwards."""
    h = np.random.default_rng(abs(int(seed))); prof = lambda q: r * (0.06 + 0.94 * math.sin(math.pi * min(1.0, q * 0.88 + 0.12)) ** 0.62 * (1 - 0.42 * q)); n = int(high * 11)
    o.add(lathe([(prof(q) * 0.80, 0.25 + q * (high - 0.4)) for q in np.linspace(0, 1, 9)], 9, WHITE, crease=180).at(x, y, z), "forest", "#2c4426", small=False); o.add(pole((x, y - 0.3, z), (x, y + 0.6, z), 0.11, WHITE, sides=7), "bark", "#8f7a66", along=(0, 1, 0)); o.block(x - 0.2, x + 0.2, y - 0.3, y + 2.2, z - 0.2, z + 0.2, "wood", SMOOTH)
    for k in range(n):
        q = (k + 0.5) / n; a = k * 2.39996 + seed; rr = prof(q * 0.97); spray(o, ("leaves_a", "leaves_b")[k % 2], x + math.sin(a) * rr * 0.84, y + 0.2 + q * (high - 0.75), z + math.cos(a) * rr * 0.84, a + h.normal(0, 0.15), 1.0, ["#6d9a5a", "#5c8a4e", "#7ba765"][k % 3], pin="foot", wide=0.62 * h.uniform(0.8, 1.15) * (0.6 + 0.5 * rr / r), high=0.95 * h.uniform(0.85, 1.15), lean=-0.10 + 0.2 * q, turn=h.normal(0, 0.12), bow=0.10, sway=0.12, cells=(3, 3), cast=False)


def frond(o, name, at, yaw, up, length, droop, wide=None, tint="#ffffff", n=5):
    """A leaf out of the cut-out picture that bends under its own weight. up: how steeply it sets off, radians; droop: how much of that it loses."""
    u0, v0, u1, v1, w, _ = kit.CUT[name]; w = wide or w; P = np.zeros((n + 1, 3)); T = []; e = up
    for i in range(n):
        T.append(A([0, math.sin(e), math.cos(e)])); P[i + 1] = P[i] + T[-1] * length / n; e -= droop / n
    T.append(T[-1]); T = A(T); side = A([1.0, 0, 0]); up_ = np.cross(T, side); rows = []; uvs = []
    for i in range(n + 1):
        for s_ in (-1, 0, 1):
            rows.append(P[i] + side * s_ * w / 2 + up_[i] * (-0.10 * abs(s_) * w)); uvs.append((u0 + (u1 - u0) * (s_ + 1) / 2, v0 + (v1 - v0) * i / n))
    t = [q for i in range(n) for j in (0, 1) for q in ((i * 3 + j, i * 3 + j + 1, i * 3 + j + 4), (i * 3 + j, i * 3 + j + 4, i * 3 + j + 3))]; g = Geo(rows, t, np.repeat(up_, 3, 0), WHITE, uv=uvs); g.xf(kit.RY(o.yaw + yaw), o.p(*at)); o.d.add(g, "cloth", tint, uv="own", mat="cut", both=True, small=False, sway=np.repeat(np.linspace(0, 1, n + 1) ** 1.4 * 0.4, 3), longest=99.0)


def palm(o, x, y, z, high=6.5, seed=1, lean=0.06, leaves_=15):
    h = np.random.default_rng(abs(int(seed))); a = seed * 1.7; t = np.linspace(0, 1, 9); L = lean * high; base = np.stack([x + math.sin(a) * L * t ** 1.7, y - 0.4 + t * (high + 0.4), z + math.cos(a) * L * t ** 1.7], 1)
    o.add(sweep(base, tube_profile(0.17, 9), WHITE, scale=np.interp(t, [0, 0.08, 0.25, 1], [1.7, 1.25, 1.0, 0.72])), "bark", "#d8c4a6", along=(0, 1, 0), small=False); o.block(x - 0.16, x + 0.16, y - 0.4, y + high * 0.7, z - 0.16, z + 0.16, "wood", HOLDS); top = base[-1]
    for k in range(leaves_):
        e = 1.25 - 1.45 * ((k * 0.618) % 1.0); frond(o, "palm_leaf", tuple(top + A([0, 0.05, 0])), k * 2.39996 + seed, e, h.uniform(2.3, 2.9), 1.15 + 0.35 * h.random(), tint=colour("#ffffff") * h.uniform(0.8, 1.0))


# ----------------------------------------------------------------------
# shapes drawn from the side
# ----------------------------------------------------------------------
def extrude(prof, x0, x1, col=WHITE, ends=(True, True), skip=()):
    """A closed outline of (z, y) drawn along x. skip: sides (by number) that are not made."""
    from mathutils.geometry import tessellate_polygon
    L = A(prof, float); area = np.sum(L[:, 0] * np.roll(L[:, 1], -1) - np.roll(L[:, 0], -1) * L[:, 1]); s = 1 if area > 0 else -1; out = []
    tri = np.array(tessellate_polygon([[(q[0], q[1], 0) for q in L]]), int).reshape(-1, 3)
    for x, n, on in ((x0, -1, ends[0]), (x1, 1, ends[1])):
        if on:
            out.append(Geo(np.stack([np.full(len(L), x), L[:, 1], L[:, 0]], 1), tri, (n, 0, 0), col))
    for i in range(len(L)):
        a, b = L[i], L[(i + 1) % len(L)]
        if i in skip or np.hypot(*(b - a)) < 1e-6:
            continue
        n = A([0, -(b[0] - a[0]) * s, (b[1] - a[1]) * s]); out.append(Geo([(x0, a[1], a[0]), (x1, a[1], a[0]), (x1, b[1], b[0]), (x0, b[1], b[0])], [(0, 1, 2), (0, 2, 3)], n, col))
    return join(out)


def stairs(o, w, parts, riser="azulejo", tread="flag", rtint=None, ttint="#f3ead8", cheeks=(True, True), wall="plaster", wtint=WARM, base=-0.6, coping_=True, hard=True):
    """
    Up and away from you: from o's origin (the middle of the foot) towards -z. parts: ("up", steps, rise, run) and ("flat", length).
    cheeks: a low wall on the left, on the right. Returns (z, y) of the head.
    """
    z = 0.0; y = 0.0; prof = [(0.0, base), (0.0, 0.0)]; line = [(0.0, 0.0)]
    for q in parts:
        if q[0] == "up":
            _, n, rise, run = q
            for _i in range(n):
                g = [quad((-w / 2, y, z), (w / 2, y, z), (w / 2, y + rise - 0.045, z), (-w / 2, y + rise - 0.045, z))]; o.add(g, riser, rtint, small=False)
                o.add(beam((-w / 2, y + rise - 0.0225, z - run / 2 + 0.012), (w / 2, y + rise - 0.0225, z - run / 2 + 0.012), run + 0.026, 0.045, WHITE, ch=0.012, cap=(False, False)), tread, ttint, along=(1, 0, 0), small=False)
                prof.append((z, y + rise)); y += rise; z -= run; prof.append((z, y))
            line.append((z, y))
        else:
            o.add(quad((-w / 2, y, z), (w / 2, y, z), (w / 2, y, z - q[1]), (-w / 2, y, z - q[1])), tread, ttint, small=False); z -= q[1]; prof.append((z, y)); line.append((z, y))
    prof.append((z, base))
    if hard:
        o.hard(extrude(prof, -w / 2, w / 2))
    t = 0.26; up = 0.42
    for s, on in ((-1, cheeks[0]), (1, cheeks[1])):
        if not on:
            continue
        x0, x1 = (-w / 2 - t, -w / 2) if s < 0 else (w / 2, w / 2 + t); top = [(line[0][0] + 0.25, line[0][1] + up)] + [(a, b + up + 0.12) for a, b in line] + [(line[-1][0], line[-1][1] + up + 0.12)]; top[1] = (0.0, up + 0.12)
        P = [(0.25, base)] + top + [(line[-1][0], base)]; o.add(extrude(P, x0, x1), wall, wtint, small=False); o.hard(extrude(P, x0, x1))
        if coping_:
            xm = (x0 + x1) / 2
            for a, b in zip(top[:-1], top[1:]):
                if math.hypot(b[0] - a[0], b[1] - a[1]) > 0.05:
                    o.add(beam((xm, a[1] + 0.03, a[0]), (xm, b[1] + 0.03, b[0]), t + 0.07, 0.06, WHITE, ch=0.014, segs=max(1, int(abs(b[0] - a[0]) / 1.3))), "flag", "#efe5d2", along=(0, b[1] - a[1], b[0] - a[0]), small=False)
    return z, y


# ----------------------------------------------------------------------
# paving: rectangles, the later ones over the earlier, in one piece each kind
# ----------------------------------------------------------------------
class Paving:
    def __init__(self, d, y, x0, x1, z0, z1, thick=0.45, layer="cobble", tint=None):
        self.d = d; self.y = y; self.thick = thick; self.r = [(x0, x1, z0, z1, layer, tint)]; self.box = (x0, x1, z0, z1); self.bites = []

    def bite(self, x0, x1, z0):
        """Nothing at all here, from the south edge in to z0: a stair comes up through it."""
        self.bites.append((x0, x1, z0)); return self.hole(x0, x1, z0, self.box[3])

    def lay(self, x0, x1, z0, z1, layer, tint=None):
        self.r.append((x0, x1, z0, z1, layer, tint)); return self

    def hole(self, x0, x1, z0, z1):
        """Nothing is drawn here: something stands on it."""
        return self.lay(x0, x1, z0, z1, None)

    def finish(self, step=1.8, hard=True):
        cut = lambda k: np.unique(np.round(np.concatenate([[v for q in self.r for v in q[k:k + 2]]]), 3)); xs, zs = cut(0), cut(2)
        fine = lambda v: np.unique(np.concatenate([np.linspace(a, b, max(1, int(math.ceil((b - a) / step))) + 1) for a, b in zip(v[:-1], v[1:])])); xs, zs = fine(xs), fine(zs); X, Z = np.meshgrid((xs[1:] + xs[:-1]) / 2, (zs[1:] + zs[:-1]) / 2)
        what = np.full(X.shape, -1)
        for i, q in enumerate(self.r):
            what[(X > q[0]) & (X < q[1]) & (Z > q[2]) & (Z < q[3])] = i
        kinds = {}
        for i, q in enumerate(self.r):
            if q[4] is not None:
                kinds.setdefault((q[4], q[5]), []).append(i)
        w = len(xs); PX, PZ = np.meshgrid(xs, zs); P = np.stack([PX.ravel(), np.full(PX.size, self.y), PZ.ravel()], 1)
        for (layer, tint), ids in kinds.items():
            j, i = np.nonzero(np.isin(what, ids))
            if not len(i):
                continue
            a = j * w + i; T = np.concatenate([np.stack([a, a + w, a + w + 1], 1), np.stack([a, a + w + 1, a + 1], 1)]); u, inv = np.unique(T, return_inverse=True); self.d.add(Geo(P[u], inv.reshape(-1, 3), (0, 1, 0), WHITE), layer, tint, small=False, longest=99.0)
        if hard:
            x0, x1, z0, z1 = self.box; x = x0
            for a, b, c in sorted(self.bites) + [(x1, x1, z1)]:
                self.d.solid(slab(x, a, self.y - self.thick, self.y, z0, z1), "stone") if a - x > 0.01 else None
                self.d.solid(slab(a, b, self.y - self.thick, self.y, z0, c), "stone") if b - a > 0.01 else None
                x = b


def wall(o, L, high, t=0.3, layer="plaster", tint=WARM, cop=True, base=-0.6, holes=(), top_tint="#efe5d2", hard=True, plinth=None):
    """A garden wall from o's origin along x, its front at z = 0: two faces, two ends, stones on top."""
    ch = 0.03
    o.add([face(0, L, base, high, 0, holes), face(0, L, base, high, -t, holes, -1.0), quad((L, base, 0), (L, base, -t), (L, high, -t), (L, high, 0)), quad((0, base, -t), (0, base, 0), (0, high, 0), (0, high, -t)), *[q for h in holes for q in reveal(h, 0, -t, h[2] > 0.05)]], layer, tint, small=False)
    if plinth:
        o.add(band((0, 0.16, 0), (L, 0.16, 0), 0.5, 0.035), "stone_wall", plinth, along=(1, 0, 0), small=False)
    if cop:
        n = max(1, int(round(L / 1.2))); o.add(beam((-0.03, high + 0.035, -t / 2), (L + 0.03, high + 0.035, -t / 2), t + 0.09, 0.07, WHITE, ch=0.016, segs=n), "flag", top_tint, along=(1, 0, 0), small=False)
    if hard:
        top = high + (0.07 if cop else 0); xs = [0.0]
        for h in sorted(holes):
            if h[2] < 0.3:
                o.block(xs[-1], h[0], base, top, -t, 0, LAYERS[layer][1]); o.block(h[0], h[1], h[3], top, -t, 0, LAYERS[layer][1]) if top - h[3] > 0.05 else None; xs.append(h[1])
        o.block(xs[-1], L, base, top, -t, 0, LAYERS[layer][1])


def rampart(o, L, H, base=-0.7, layer="stone_wall", tint="#e9dcc6", batter=0.0, drains=2.8, top=0.0, seed=1, butts=0.0, hard=True, cop=True):
    """A wall that holds up a street: its face at z = 0, H high. Drains of clay stick out of it, damp under them."""
    g = patch((0, base, 0), (L, base, 0), (L, H + top, -batter), (0, H + top, -batter), (0, batter / max(H, 1), 1)); o.add([g], layer, tint, small=False)
    h = Hand(seed)
    if drains:
        n = int(L / drains)
        for i in range(n):
            x = (i + 0.5) / n * L + h.u(-0.3, 0.3); y = H * 0.36 + h.u(-0.2, 0.2); z = -batter * y / H; o.add(cylinder_half((x, y, z - 0.05), (x, y - 0.02, z + 0.14), 0.06, (0, -1, 0), 5), "rooftile", "#d8b49c", small=True)
            o.add(quad((x - 0.09, base * 0.3, z + 0.012), (x + 0.09, base * 0.3, z + 0.012), (x + 0.05, y - 0.05, z + 0.012), (x - 0.05, y - 0.05, z + 0.012)), "moss", "#7e7a5c", small=True)
    if butts:
        for x in np.arange(butts / 2, L, butts):
            o.add(extrude([(0.0, base), (0.62, base), (0.5, H * 0.55), (0.0, H * 0.82)], x - 0.28, x + 0.28), layer, tint, small=False); o.hard(extrude([(0.0, base), (0.62, base), (0.5, H * 0.55), (0.0, H * 0.82)], x - 0.28, x + 0.28))
    if cop:
        o.add(beam((0, H + top + 0.04, -batter - 0.13), (L, H + top + 0.04, -batter - 0.13), 0.36, 0.08, WHITE, ch=0.016, segs=max(1, int(L / 1.3))), "flag", "#e9dfcb", along=(1, 0, 0), small=False)
    if hard:
        o.block(0, L, base, H + top + (0.08 if cop else 0), -0.4, 0, "stone")


# ----------------------------------------------------------------------
# a house
# ----------------------------------------------------------------------
class House:
    """
    o: At, the middle of its front's foot, on the paving. w wide, dep deep (away from you), floors: how high each storey is.
    front/right/back/left: for each storey the holes, from left to right as one sees them from outside ("w . d w", see HOLES; "w@2.4" at that metre).
    roof: flat, gable-x (ridge along the front), gable-z, hip, tin, none.
    """

    def __init__(self, o, w, dep, floors, front=(), right=(), back=(), left=(), wall=WARM, trim=CHALK, shut=TEALE, door=None, roof="flat", rise=None, parapet=0.5, open_=(), layer="plaster", plinth="stone_wall", ptint="#efe2cc", seed=1, lit=0.35, course=True, deck="flag", dtint="#eadcc6", down=0.6, hood=False, tile=None, hollow=False, over=0.34, skew=0.5, body=True, iron=True):
        self.o = o; self.w = w; self.dep = dep; self.down = down; self.floors = floors; self.H = H = float(sum(floors)); self.hand = hand = Hand(seed * 97 + 5); self.roof = roof; self.doors = []; self.windows = []; self.wall = wall; self.trim = trim; self.shut = shut; self.door = door or shut; self.lit = lit; self.hood = hood; self.layer = layer; self.iron = iron; self.parapet = parapet if roof == "flat" else 0.0
        top = H + self.parapet; ch = 0.045; self.sides = {"front": (o.at(-w / 2, 0, 0), w, front), "right": (o.at(w / 2, 0, 0, math.pi / 2), dep, right), "back": (o.at(w / 2, 0, -dep, math.pi), w, back), "left": (o.at(-w / 2, 0, -dep, -math.pi / 2), dep, left)}
        rise = rise if rise is not None else (dep if roof == "gable-x" else w if roof == "gable-z" else min(w, dep)) * 0.5 * 0.46
        self.rise = rise; self.ridge = H + rise if roof not in ("flat", "none") else H
        for name, (f, L, spec) in self.sides.items():
            holes = []; y = 0.0
            for k, fl in enumerate(floors):
                if k < len(spec) and spec[k]:
                    holes += self.parse(spec[k], L, y, k, name)
                y += fl
            hs = [h for _, h, _ in holes]; low = -down; up = top - (0.0 if name not in open_ else self.parapet)
            f.add([face(ch, L - ch, low, up, 0, hs, 1.0), patch((L - ch, low, 0), (L, low, -ch), (L, up, -ch), (L - ch, up, 0), (1, 0, 1)), *[q for t, h, _ in holes for q in reveal(h, 0, -OUTER, h[2] > 0.05, t == "a")]], layer, wall, small=False)
            if roof in ("gable-x", "gable-z", "tin") and ((name in ("left", "right")) == (roof != "gable-z")):   # the wall under the roof's end
                m = L * (skew if name in ("left", "back") else 1 - skew) if roof != "tin" else (L - 0.02 if name == "right" else 0.02); xs = sorted({ch, L - ch, *[q for h in hs for q in h[:2]]}); f.add(Geo([(m, H + rise - 0.03, 0)] + [(x, H, 0) for x in xs], [(0, i, i + 1) for i in range(1, len(xs))], (0, 0, 1), WHITE), layer, wall, small=False)
            if roof == "tin" and name == "back":
                f.add(face(0, L, H, H + rise - 0.03), layer, wall, small=False)
            for t, h, k in holes:
                self.fill(f, t, h, k, name)
            if plinth:
                x = 0.0
                for h in sorted(q for q in hs if q[2] < 0.3) + [(L, L, 0, 0)]:
                    if h[0] - x > 0.12:
                        e = 0.045 if name in ("front", "back") else 0.0; f.add(band((x - (e if x == 0 else 0), 0.0, 0), (h[0] + (e if h[0] == L else 0), 0.0, 0), 1.0, 0.045, ch=0.03), plinth, ptint, along=(1, 0, 0), small=False, cast=False)
                    x = h[1]
            if course:
                y = 0.0; e1, e2 = (0.05, 0.09) if name in ("front", "back") else (0.0, 0.0); yy = H - 0.10 if roof != "flat" else H + 0.02
                for k, fl in enumerate(floors[:-1]):
                    y += fl; f.add(band((-e1, y - 0.02, 0), (L + e1, y - 0.02, 0), 0.13, 0.05), "plaster", trim, small=False, cast=False)
                f.add(band((-e2, yy, 0), (L + e2, yy, 0), 0.17, 0.09, ch=0.03), "plaster", trim, small=False, cast=False)
        x0, x1, z0, z1 = -w / 2, w / 2, -dep, 0.0
        if roof == "flat":
            t = 0.24; i0, i1, j0, j1 = x0 + t, x1 - t, z0 + t, z1 - t; gaps = tuple({"front": "s", "back": "n", "left": "w", "right": "e"}[q] for q in open_)
            j1 = z1 - (0.0 if "s" in gaps else t); j0 = z0 + (0.0 if "n" in gaps else t); i0 = x0 + (0.0 if "w" in gaps else t); i1 = x1 - (0.0 if "e" in gaps else t)
            o.add(patch((i0, H, j1), (i1, H, j1), (i1, H, j0), (i0, H, j0), (0, 1, 0)), deck, dtint, small=False)
            if parapet > 0.05:
                P = [(q, a, b) for q, a, b in (("s", (i0, H, j1), (i1, top, j1)), ("n", (i0, H, j0), (i1, top, j0)), ("w", (i0, H, j0), (i0, top, j1)), ("e", (i1, H, j0), (i1, top, j1))) if q not in gaps]
                for q, a, b in P:
                    n = {"s": (0, 0, -1), "n": (0, 0, 1), "w": (1, 0, 0), "e": (-1, 0, 0)}[q]; o.add(patch(a, (b[0], a[1], b[2]), b, (a[0], b[1], a[2]), n), layer, wall, small=False)
                coping(o, x0, x1, z0, z1, top, t, gaps=gaps)
                for q, bx in (("s", (x0, x1, H, top + 0.07, z1 - t, z1)), ("n", (x0, x1, H, top + 0.07, z0, z0 + t)), ("w", (x0, x0 + t, H, top + 0.07, z0, z1)), ("e", (x1 - t, x1, H, top + 0.07, z0, z1))):
                    if q not in gaps:
                        o.block(*bx, "plaster")
                for sx in (-0.32, 0.36):   # the rain has to go somewhere
                    if "s" not in gaps:
                        o.add(cylinder_half((sx * w, H + 0.03, z1 - 0.1), (sx * w, H - 0.02, z1 + 0.30), 0.07, (0, -1, 0), 5), "rooftile", "#d8a88c", small=True)
        elif roof == "gable-x":
            gable(o, x0, x1, z0, z1, H, rise, "x", over=over, tint=tile, skew=skew)
        elif roof == "gable-z":
            gable(o, x0, x1, z0, z1, H, rise, "z", over=over, tint=tile, skew=skew)
        elif roof == "hip":
            hip(o, x0, x1, z0, z1, H, rise, over=over, tint=tile)
        elif roof == "tin":   # one side, up towards the back
            f = rise / dep; pitch(o, (x0 - 0.2, H - f * over, z1 + over), (x1 + 0.2, H - f * over, z1 + over), (x1 + 0.2, H + rise + f * 0.2, z0 - 0.2), (x0 - 0.2, H + rise + f * 0.2, z0 - 0.2), "tin", tile, thick=0.05)
        if body and not hollow:
            o.block(x0, x1, -down, H, z0, z1, "plaster")
        elif hollow:   # a room one can walk into: its walls one by one
            for name, (f, L, spec) in self.sides.items():
                xs = [0.0]; hs = sorted(h for t, h, _ in self.of(name) if h[2] < 0.3 and t in "Ok")
                for h in hs:
                    f.block(xs[-1], h[0], -down, H, -OUTER, 0, "plaster"); f.block(h[0], h[1], h[3], H, -OUTER, 0, "plaster"); xs.append(h[1])
                f.block(xs[-1], L, -down, H, -OUTER, 0, "plaster")

    def of(self, side):
        return [q[1:] for q in self.windows + self.doors if q[0] == side]

    def parse(self, spec, L, y, k, side):
        out = []; items = spec.split()
        for i, tok in enumerate(items):
            t, _, at = tok.partition("@")
            if t == ".":
                continue
            w, h, s, _n = HOLES[t]; x = float(at) if at else (i + 0.5) / len(items) * L; out.append((t, (x - w / 2, x + w / 2, y + s, y + s + h), k))
        return out

    def fill(self, f, t, h, k, side):
        """What belongs in and round one hole."""
        hand = self.hand; x0, x1, y0, y1 = h; xm = (x0 + x1) / 2; w = x1 - x0; hi = y1 - y0; name = HOLES[t][3]; on = hand.u() < self.lit
        (self.doors if t in "dpkDGbBO" else self.windows).append((side, t, h, k))
        if t == "o":
            f.add(arc(xm, (y0 + y1) / 2, w / 2 - 0.01, 0, 0.12, 0.03, 16, math.pi, -math.pi), "plaster", self.trim, small=True, cast=False); f.add(spandrel(h, 0.001) + [q.xf(np.diag([1.0, -1.0, 1.0]), (0, y0 + y1, 0)) for q in spandrel((x0, x1, y0, y1), 0.001)], self.layer, self.wall, small=True)
        elif t == "a":
            r = w / 2; f.add(spandrel(h, 0.0), self.layer, self.wall, small=False); f.add([arc(xm, y1 - r, r, 0, 0.12, 0.03, 12), band((x0 - 0.06, y0, 0), (x0 - 0.06, y1 - r, 0), 0.12, 0.03, caps=False), band((x1 + 0.06, y1 - r, 0), (x1 + 0.06, y0, 0), 0.12, 0.03, caps=False)], "plaster", self.trim, small=True, cast=False); f.add(beam((x0 - 0.12, y0 - 0.035, 0.02), (x1 + 0.12, y0 - 0.035, 0.02), 0.2, 0.07, WHITE, ch=0.014), "flag", "#f0e7d6", small=True, cast=False)
        else:
            frame_of(f, h, self.trim, "hood" if self.hood and t in "wshx" else "plain", y0 > 0.05 and t in "wshxnS")
        if t == "O":
            f.put(name, xm, y0, 0.0); return
        if t in "wshxnoSa":
            dark(f, h, 0.8 if on else 0.0); f.put(name if on else name + "_dark", xm, y0, 0.0)
        else:
            dark(f, h, 0.0, self.door if t in "dpG" else SOOT, -0.28 if t in "dpG" else -0.88, 0.02 if t in "dpG" else 0.5, self.down); f.put(name, xm, y0, 0.0, 0.0, 1.0, self.door)
        if t in "wsh":
            for s in (-1, 1):
                how = {"w": "open", "s": "shut", "h": "half" if s > 0 else "open"}[t]
                shutter_shut(f, x0, x1, y0, hi, self.shut, s, hand) if how == "shut" else shutter(f, x0 - 0.05 if s < 0 else x1 + 0.05, y0, w / 2, hi, self.shut, s, how, hand)
        if t in "dpkD" and y0 < 0.1:
            lx = x1 + 0.42 if x1 + 0.6 < f_len(self, side) else x0 - 0.42; f.put("lamp_wall", lx, 2.5, 0.0); f.lamp(lx, 2.38, 0.42, power=1.0)
            f.put("doorstep", xm, 0.0, 0.0, 0.0, 1.0 if t != "D" else 1.15)
        if t in "bB":
            f.put(BALCONY[t][0 if self.iron else 1], xm, y0, 0.0, 0.0, 1.0, None if self.iron else self.shut)


def f_len(self, side):
    return self.sides[side][1]


def shutter_shut(f, x0, x1, y, h, tint, side, hand):
    m = (x0 + x1) / 2; a, b = (x0, m) if side < 0 else (m, x1); t = colour(tint) * hand.u(0.86, 1.06); c = (a + b) / 2
    f.add([beam((c, y + 0.01, -0.05), (c, y + h - 0.01, -0.05), b - a - 0.012, 0.03, WHITE, ch=0, up=(0, 0, 1))], "painted", t, along=(0, 1, 0), small=False, cast=False); f.add([band((a + 0.03, y + q * h, -0.035), (b - 0.03, y + q * h, -0.035), 0.09, 0.016, caps=False, ch=0) for q in (0.16, 0.84)], "painted", t * 0.94, along=(1, 0, 0), small=True, cast=False)


def balcony(f, x, y, w, hand, deep=0.85, tint=IRONE):
    """A slab on two brackets with an iron rail. He can stand on it and hold its edge."""
    x0, x1 = x - w / 2, x + w / 2
    f.add([beam((x0, y - 0.07, deep / 2), (x1, y - 0.07, deep / 2), deep, 0.12, WHITE, ch=0.02, segs=2)], "flag", "#ece1cc", along=(1, 0, 0), small=False)
    for q in (x0 + 0.22, x1 - 0.22):
        f.add(extrude([(0.0, y - 0.13), (deep * 0.72, y - 0.13), (deep * 0.66, y - 0.2), (0.12, y - 0.52), (0.0, y - 0.55)], q - 0.06, q + 0.06), "plaster", CHALK, small=False)
    P = [(x0 + 0.04, 0.02), (x0 + 0.04, deep - 0.05), (x1 - 0.04, deep - 0.05), (x1 - 0.04, 0.02)]; bars = []
    for (a, za), (b, zb) in zip(P[:-1], P[1:]):
        L = math.hypot(b - a, zb - za); n = max(1, int(round(L / 0.125)))
        for i in range(n if (b, zb) != P[-1] else n + 1):
            t = i / n; q = (a + (b - a) * t, za + (zb - za) * t); bars.append(pole((q[0], y - 0.01, q[1]), (q[0], y + 0.96, q[1]), 0.008, WHITE, sides=4, segs=1, cap=(False, False)))
        bars.append(beam((a, y + 0.97, za), (b, y + 0.97, zb), 0.045, 0.02, WHITE, ch=0.005)); bars.append(beam((a, y + 0.09, za), (b, y + 0.09, zb), 0.02, 0.012, WHITE, ch=0.003))
    f.add([join(bars)], "metal", tint, small=False)
    f.block(x0, x1, y - 0.13, y, 0, deep, "stone"); f.block(x0, x1, y, y + 0.98, deep - 0.07, deep - 0.03, "metal"); f.block(x0 + 0.02, x0 + 0.06, y, y + 0.98, 0, deep - 0.03, "metal"); f.block(x1 - 0.06, x1 - 0.02, y, y + 0.98, 0, deep - 0.03, "metal")


# ======================================================================
# the streets
# ======================================================================
FEET = []   # what stands on the pavings: x0, x1, z0, z1, y
HOUSES = []
STREETS = {Y1: (-46, 186, -132.7, -110.0), Y2: (-40, 181, -162.6, -146.0), Y3: (-3, 178, -193.0, -173.6), Y4: (61.4, 108.6, -222, -201.4)}


# what a flat roof is laid with: slabs, the red paint that keeps the rain out, brick, the green one, limewash
DECKS = [("flag", "#f3e6cf"), ("concrete", "#f0b096"), ("brick", "#ffe9dc"), ("concrete", "#bfded6"), ("flag", "#ecd9bd"), ("concrete", "#fbf3e2")]


def H(d, x0, x1, zs, zn, y, floors, face_="south", **k):
    """A house between those lines. zs: its south wall, zn: its north wall. face_: which way its front looks."""
    if k.get("roof", "flat") == "flat" and "deck" not in k:
        k["deck"], k["dtint"] = DECKS[k.get("seed", 1) % len(DECKS)]
    FEET.append((x0, x1, zn, zs, y)); o = At(d, (x0 + x1) / 2, y, zs) if face_ == "south" else At(d, (x0 + x1) / 2, y, zn, math.pi); h = House(o, x1 - x0, zs - zn, floors, **k); h.seed = k.get("seed", 1); h.box = (x0, x1, zn, zs, y); HOUSES.append(h); return h


def pavings(d):
    t1 = Paving(d, Y1, -46, 186, -135.2, -110.0); t2 = Paving(d, Y2, -40, 181, -164.5, -146.0); t3 = Paving(d, Y3, -3, 178, -193.0, -173.6); t4 = Paving(d, Y4, 61.4, 108.6, -222, -201.4)
    stone, light, worn = "#efe6d6", "#f7efe0", "#dfd3c0"
    # flat stones to walk on, one behind the other down the middle of each street: they lead on where the houses stop
    t1.lay(-46, 186, -124.3, -123.3, "flag", worn); t2.lay(-40, 181, -155.4, -154.4, "flag", worn); t3.lay(-3, 178, -184.7, -183.7, "flag", worn)
    t1.lay(-46, 186, -112.4, -110.0, "flag", light)
    for x in (-20, 38, 78, 130, 172):   # from each stair across the street
        t1.lay(x - 1.5, x + 1.5, -122, -110, "flag", stone)
    t1.lay(94, 110, -126.5, -110, "flag", light).lay(98.6, 105.4, -121.9, -115.1, "brick", "#ffffff").lay(145, 155, -128, -112.4, "flag", stone).lay(14, 21, -128, -121, "brick", "#fff4ea").lay(56, 75, -122, -112.4, "flag", worn)
    t2.lay(-40, 181, -147.2, -146.0, "flag", light).lay(56.5, 64, -160.5, -146, "flag", light).lay(-6, 25, -160, -153, "flag", stone).lay(26, 34, -156, -147.2, "brick", "#fff4ea").lay(100, 110, -160.5, -154, "brick", "#fff1e6")
    t3.lay(-3, 178, -175.0, -173.6, "flag", light).lay(-3, 10, -193, -184, "flag", stone).lay(104, 114, -191, -180, "flag", light).lay(118, 147, -184.6, -174.6, "concrete", "#f1ead9").lay(35, 57, -193, -187, "sand", "#f0e2c6").lay(72, 78, -190, -184, "brick", "#fff4ea")
    t4.lay(76.5, 93.5, -220.5, -203.5, "flag", stone).lay(61.4, 108.6, -203.2, -201.4, "flag", light).lay(61.4, 76.5, -222, -209, "grass", "#cfe0a0").lay(93.5, 108.6, -222, -209, "grass", "#cfe0a0")
    for x0, x1, z0, z1, y in FEET:
        t = {Y1: t1, Y2: t2, Y3: t3, Y4: t4}.get(y)
        if t is not None:
            t.hole(x0 + 0.3, x1 - 0.3, z0 + 0.3, z1 - 0.3)
    for t in (t1, t2, t3, t4):
        t.finish()


def edge(d, x0, x1, z, y0, y1, **k):
    """A wall that holds up a street, between the houses that do it elsewhere: its face looks south at z."""
    rampart(At(d, x0, y0, z), x1 - x0, y1 - y0, **k)


def parapet(d, x0, x1, z, y, high=0.85, t=0.3, tint=WARM, **k):
    wall(At(d, x0, y, z), x1 - x0, high, t, "plaster", tint, base=-0.3, **k)


def trappgrand(d):
    """Y 9.65. Small houses on the edge, bigger ones that hold up the street above."""
    out = {}
    # the row by the edge: fronts on the lane, backs to the sea
    out["potter"] = H(d, -40, -30, -112.8, -119.2, Y1, [2.9], "north", front=("n p n",), back=("w x w",), left=("O@3.2",), right=("n",), wall=CLAY, trim=CHALK, shut=TEALE, roof="gable-x", seed=1, hollow=True)
    H(d, -15.2, -5.6, -112.8, -121.4, Y1, [3.0, 2.9], "north", front=("w d w", "w b w"), back=("w B w", "w w w"), right=(". w", "w w"), left=("w .", "w w"), wall=OCHRE, trim=CHALK, shut=GREENE, seed=2, hood=True)
    H(d, 5.4, 13.0, -112.8, -121.8, Y1, [3.0, 2.9, 2.7], "north", front=("S@2.2 d@5.6", "w w", "n o n"), back=("w w", "w b@5.2", "w w"), right=("n w", "w .", "w w"), left=("w n", "w w", ". w"), wall=SEAGREEN, trim="#fbf7ec", shut=WINE, roof="hip", seed=3)
    H(d, 22.0, 32.0, -112.8, -120.4, Y1, [3.1], "north", front=("w k n",), back=("w a a w",), right=("w",), left=("w",), wall=ROSE, trim=CHALK, shut=NAVY, seed=4, parapet=0.35, deck="brick", dtint="#ffe9da")
    H(d, 44.2, 54.6, -112.8, -121.0, Y1, [3.0, 2.8], "north", front=("w p x", "b w w"), back=("w w w", "w B . w@8.8"), right=("w .", "w w"), left=("n w", "w ."), wall=BLUE, trim=CHALK, shut=CHALK, door=MUSTARD, roof="gable-x", seed=5)
    H(d, 83.2, 92.2, -112.8, -118.8, Y1, [3.0], "north", front=("w d w",), back=("w O w",), right=("n",), left=("n",), wall=BUTTER, trim=CHALK, shut=TEALE, seed=6, parapet=0.55)
    H(d, 112.0, 122.2, -112.8, -121.2, Y1, [3.1, 2.9], "north", front=("S@2.4 p@5.4 w@8.2", "w b w"), back=("w w w", "b w b"), right=("w .", "w w"), left=("n .", "h w"), wall=CORALLE, trim=CHALK, shut=TEALE, seed=7, hood=True)
    H(d, 135.0, 144.6, -112.8, -120.8, Y1, [2.9, 2.6], "north", front=("w d w", "w w"), back=("w w w", "w b w"), right=("n w", "w ."), left=("w", "w w"), wall=WARM, trim="#e2d6c0", shut=NAVY, roof="gable-z", seed=8)
    H(d, 157.0, 166.6, -112.8, -121.0, Y1, [2.9], "north", front=("w k w",), back=("w w w",), right=("w",), left=("n .",), wall=SEAGREEN, trim=CHALK, shut=MUSTARD, roof="tin", rise=1.5, seed=9)
    # the row under Klockgatan: roofs at its height. Only the southern third of a side stands clear of the hill: the first of "right", the last of "left"
    H(d, -28.0, -17.4, -127.0, -146.2, Y1, [3.5, 3.3], front=("n D w", "w b w"), right=("n . w", "w w ."), left=(". . w", ". w w"), wall=WARM, trim=CHALK, shut=TEALE, seed=11, open_=("back",), parapet=0.7)
    H(d, -14.0, -3.4, -125.8, -146.2, Y1, [3.5, 3.3], front=("w d G@8.4", "w h w"), right=("n w .", "w b w"), left=(". . n", ". w w"), wall=ROSE, trim=CHALK, shut=GREENE, seed=12, open_=("back",), parapet=0.7)
    H(d, 6.6, 17.0, -126.6, -146.2, Y1, [3.5, 3.5], front=("a p a", "w B w"), right=("w . .", "w w ."), left=("n . w", ". w w"), wall=BUTTER, trim=CHALK, shut=WINE, roof="gable-x", rise=3.0, seed=13)
    H(d, 36.4, 46.4, -127.4, -146.2, Y1, [3.5, 3.3], front=("S@2.6 d@6.2 n@8.4", "w b w"), right=("w . .", "w . ."), left=(". . w", ". w w"), wall=OCHRE, trim=CHALK, shut=NAVY, seed=14, open_=("back",), parapet=0.7)
    H(d, 49.6, 62.4, -128.4, -146.2, Y1, [3.6, 3.2], front=("w p w w", "b w w b"), left=(". . n", ". w w"), wall=CORALLE, trim=CHALK, shut=CHALK, door=TEALE, seed=15, open_=("back",), parapet=0.7, hood=True)
    H(d, 69.8, 80.6, -127.0, -146.2, Y1, [3.5, 3.4], front=("w D w", "w w w"), right=("w w .", "w w ."), wall=SEAGREEN, trim=CHALK, shut=OAK, roof="gable-z", rise=2.7, seed=16)
    # the house with the yard: two wings and a wall between them with a gate one looks through
    H(d, 84.4, 96.2, -140.4, -146.2, Y1, [3.5, 3.3], front=(". . .", "w d w"), left=("w", "w"), wall=WARM, trim=OCHRE, shut=MUSTARD, seed=17, open_=("back",), parapet=0.7)
    H(d, 84.4, 87.9, -127.0, -140.4, Y1, [3.2], front=("w",), right=("d w .",), left=(". w",), wall=WARM, trim=OCHRE, shut=MUSTARD, roof="gable-z", rise=0.9, seed=18)
    H(d, 92.7, 96.2, -127.0, -140.4, Y1, [3.2], front=("w",), left=(". w d",), right=("w .",), wall=WARM, trim=OCHRE, shut=MUSTARD, roof="gable-z", rise=0.9, seed=19)
    H(d, 112.4, 123.4, -127.6, -146.2, Y1, [3.5, 3.3], front=("w w p", "w B w"), right=("n . w", "w w ."), left=(". w w", ". . w"), wall=BLUE, trim=CHALK, shut=CHALK, door=WINE, seed=20, open_=("back",), parapet=0.7)
    H(d, 128.6, 139.8, -126.8, -146.2, Y1, [3.6, 3.4], front=("a a D@8.6", "w w w"), right=("w . w", "w w ."), left=("w . .", "w w ."), wall=OCHRE, trim=CHALK, shut=TEALE, roof="gable-x", rise=2.8, seed=21)
    H(d, 159.0, 170.2, -127.4, -146.2, Y1, [3.5, 3.3], front=("w d w", "h w h"), right=("w . .", "w w ."), left=(". . w", ". w w"), wall=ROSE, trim=CHALK, shut=NAVY, seed=22, open_=("back",), parapet=0.7)
    return out


def klockgatan(d):
    """Y 16.45."""
    H(d, -38.0, -29.0, -147.4, -153.2, Y2, [2.9], "north", front=("w d n",), back=("w w w",), left=("w",), right=("w",), wall=WARM, trim=CHALK, shut=TEALE, roof="tin", rise=1.1, seed=31)
    H(d, 44.0, 54.2, -147.4, -153.2, Y2, [2.9], "north", front=("n k w",), back=("w w w",), left=("w",), right=("n",), wall=BUTTER, trim=CHALK, shut=GREENE, seed=32, parapet=0.4, deck="brick", dtint="#ffe9da")
    H(d, 74.0, 84.2, -147.4, -153.4, Y2, [2.9, 2.7], "north", front=("w p w", "w b w"), back=("w w w", "w w w"), left=("w", "w"), right=("w", "w"), wall=CORALLE, trim=CHALK, shut=TEALE, roof="hip", seed=33)
    H(d, 112.0, 121.4, -147.4, -153.2, Y2, [2.9], "north", front=("w d w",), back=("w S w",), left=("n",), right=("w",), wall=SEAGREEN, trim=CHALK, shut=CHALK, door=NAVY, roof="gable-x", seed=34)
    H(d, 141.0, 150.6, -147.4, -153.2, Y2, [2.9, 2.6], "north", front=("w d w", "w w"), back=("w w w", "w b w"), left=("w", "w"), right=("w", "n"), wall=OCHRE, trim=CHALK, shut=WINE, roof="gable-x", seed=35)
    # under Skolgatan
    n = {}
    n["shed"] = H(d, 26.0, 35.0, -161.2, -165.5, Y2, [2.4], front=("w G w@8.1",), right=("n",), left=(". w",), wall=ROSE, trim=CHALK, shut=TEALE, roof="tin", rise=1.5, seed=41)
    n["b22"] = H(d, 37.0, 45.0, -157.0, -174.0, Y2, [3.25, 2.9], front=("w p", "w w"), left=(". . w", ". w w"), wall=BLUE, trim=CHALK, shut=CHALK, door=MUSTARD, seed=42, parapet=0.0)
    n["tailor"] = H(d, 48.8, 57.0, -156.6, -174.0, Y2, [3.45, 3.0], front=("S@2.4 p@5.6", "w b w"), right=("w . .", "w . ."), wall=WARM, trim=TEALE, shut=TEALE, seed=43, parapet=0.0)
    n["thin"] = H(d, 57.0, 63.6, -163.2, -174.0, Y2, [3.4, 4.2], front=("w p", "w w"), wall=SEAGREEN, trim=CHALK, shut=WINE, seed=49, open_=("back",), parapet=0.9)
    n["b24"] = H(d, 63.6, 72.4, -157.0, -174.0, Y2, [3.25, 2.9], front=("n d w", "w w w"), left=(". . w", ". . w"), wall=OCHRE, trim=CHALK, shut=NAVY, seed=44, parapet=0.0)
    H(d, 78.2, 89.4, -156.4, -174.0, Y2, [3.9, 3.7], front=("w w D@8.6", "w B w"), right=("w . .", "w w ."), left=(". . w", ". w w"), wall=SEAGREEN, trim=CHALK, shut=CHALK, door=WINE, seed=45, open_=("back",), hood=True)
    H(d, 92.2, 103.4, -157.2, -174.0, Y2, [3.9, 3.9], front=("w p w w", "w w . b"), right=("w . .", "w w ."), wall=ROSE, trim=CHALK, shut=GREENE, roof="gable-x", rise=2.7, seed=46)
    H(d, 106.0, 117.4, -156.6, -174.0, Y2, [3.9, 3.7], front=("w d S@8.8", "b w b"), left=(". . w", ". w w"), wall=BUTTER, trim=CHALK, shut=TEALE, seed=47, open_=("back",))
    H(d, 124.6, 136.0, -157.2, -174.0, Y2, [3.6, 3.4], front=("w D w", "w w w"), right=("w . .", "w w ."), left=(". . w", ". . w"), wall=WARM, trim=CHALK, shut=NAVY, roof="hip", rise=2.6, seed=48)
    return n


def skolgatan(d):
    """Y 24.05."""
    n = {}
    n["c2"] = H(d, 49.0, 54.8, -174.4, -182.4, Y3, [2.9, 2.6], "north", front=("w d", "w w"), back=("w", "b"), right=(". n", "w ."), left=("w w", "w w"), wall=CLAY, trim=CHALK, shut=CHALK, door=TEALE, roof="flat", seed=51, parapet=0.4)
    n["c3"] = H(d, 57.8, 68.0, -174.0, -183.0, Y3, [2.9, 2.55], "north", front=("w p w", "w w w"), left=(". w", "n ."), wall=WARM, trim=CHALK, shut=MUSTARD, roof="flat", seed=52, parapet=0.0, course=False)
    n["c4"] = H(d, 60.0, 72.0, -189.4, -198.6, Y3, [3.0, 2.9], front=("w d w w", "w w b w"), right=("w .", "w ."), left=("w .", "w w"), wall=BLUE, trim=CHALK, shut=CHALK, door=WINE, seed=53, parapet=0.0)
    H(d, 80.2, 91.0, -174.4, -182.6, Y3, [2.9, 2.6], "north", front=("w w p", "w b w"), back=("w w w", "w B w"), left=("w w", "w w"), right=("w w", "w w"), wall=ROSE, trim=CHALK, shut=TEALE, roof="gable-x", seed=54, hood=True)
    H(d, 94.8, 104.0, -174.4, -181.6, Y3, [2.9], "north", front=("w k w",), back=("w w w",), left=("w",), right=("w",), wall=SEAGREEN, trim=CHALK, shut=WINE, roof="gable-z", seed=55)
    H(d, 12.0, 22.4, -185.8, -193.4, Y3, [2.9], front=("w d w",), left=("w",), right=("w",), wall=OCHRE, trim=CHALK, shut=GREENE, roof="gable-x", seed=56)
    H(d, 26.0, 34.6, -186.2, -193.4, Y3, [2.8], front=("w k n",), left=("n",), right=("w",), wall=WARM, trim=CHALK, shut=NAVY, roof="tin", rise=1.3, seed=57)
    n["school"] = H(d, 122.0, 143.0, -185.0, -193.4, Y3, [3.6], front=("a a D a a a",), left=("a",), right=("a",), wall=BUTTER, trim=CHALK, shut=TEALE, door=WINE, roof="hip", rise=2.7, seed=58)
    n["cats"] = H(d, 160.0, 167.0, -176.4, -182.0, Y3, [2.6], "north", front=("w O@5.4",), back=("w w",), left=("n",), right=("n",), wall=ROSE, trim=CHALK, shut=GREENE, roof="gable-x", seed=59, hollow=True)
    return n


# ----------------------------------------------------------------------
# letters
# ----------------------------------------------------------------------
def words(text, size=0.3, deep=0.03, fine=2):
    """Raised letters, their middle at x = 0, standing on y = 0, their back at z = 0."""
    c = bpy.data.curves.new("words", "FONT"); c.body = text; c.size = size; c.extrude = deep / 2; c.resolution_u = fine; c.align_x = "CENTER"; c.space_character = 1.06; ob = bpy.data.objects.new("words", c); bpy.context.scene.collection.objects.link(ob); bpy.context.view_layer.update()
    g = kit.from_object(ob); bpy.data.objects.remove(ob); g.p = g.p + [0, 0, deep / 2]; return g


# ----------------------------------------------------------------------
# what holds the hill up between the houses
# ----------------------------------------------------------------------
def top_of(x0, x1, z0, z1):
    X, Z = np.meshgrid(np.linspace(x0, x1, 9), np.linspace(z0, z1, 9)); return float(ground(X, Z).max())


def soil(d, x0, x1, z0, z1, y, seed=1, what="herbs"):
    """A bed: earth, and what somebody grows in it, in rows."""
    X, Z = ticks(x0, x1), ticks(z0, z1); d.add([patch((a, y, f), (b, y, f), (b, y, e), (a, y, e), (0, 1, 0)) for a, b in zip(X[:-1], X[1:]) for e, f in zip(Z[:-1], Z[1:])], "forest", "#c9b196", small=False, longest=99.0); d.solid(slab(x0, x1, y - 0.5, y, z0, z1), "earth"); h = np.random.default_rng(abs(int(seed))); o = At(d, 0, 0, 0)
    if what == "herbs":
        for r, z in enumerate(np.arange(z0 + 0.45, z1 - 0.3, 0.8)):
            n = max(2, int((x1 - x0) / 0.5)); kind, s_, t = [("grass_a", 0.75, "#ffffff"), ("flowers_b", 0.7, "#ffffff"), ("leaves_a", 0.42, "#8fb45a"), ("fern", 0.6, "#ffffff"), ("flowers_a", 0.75, "#ffffff")][(r + seed) % 5]
            for x in np.linspace(x0 + 0.35, x1 - 0.35, n) + h.normal(0, 0.06, n):
                a = h.uniform(-0.5, 0.5); q = s_ * h.uniform(0.8, 1.15); [spray(o, kind, x, y - 0.03, z + h.normal(0, 0.04), a + e, q, t, pin="foot", cells=(2, 2)) for e in (0.0, 1.5)]
    elif what == "vines":
        for z in np.arange(z0 + 0.7, z1 - 0.3, 1.5):
            o.add([pole((q, y - 0.1, z), (q, y + 1.45, z), 0.03, WHITE, sides=5, segs=1) for q in np.arange(x0 + 0.4, x1, 2.2)], "timber", "#a98d6c", along=(0, 1, 0), small=True); o.add([rope([(x0 + 0.3, y + 0.75, z), (x1 - 0.3, y + 0.75, z)], 0.006, WHITE, 3), rope([(x0 + 0.3, y + 1.35, z), (x1 - 0.3, y + 1.35, z)], 0.006, WHITE, 3)], "metal", IRONE, small=True)
            for i, x in enumerate(np.arange(x0 + 0.5, x1 - 0.3, 0.52)):
                spray(o, ("leaves_a", "leaves_b")[i % 2], x + h.normal(0, 0.06), y + h.uniform(0.75, 1.15), z + 0.05 * (-1) ** i, h.normal(0, 0.25) + (math.pi if i % 2 else 0), h.uniform(0.7, 0.95), GREENS[i % 4], turn=h.normal(0, 0.5), bow=0.12, cells=(3, 3))
    elif what == "flowers":
        for i, z in enumerate(np.arange(z0 + 0.6, z1 - 0.4, 1.5)):
            for j, x in enumerate(np.arange(x0 + 0.7 + 0.5 * (i % 2), x1 - 0.5, 1.35)):
                x_ = x + h.normal(0, 0.15); z_ = z + h.normal(0, 0.15); q = (i * 5 + j * 3 + seed) % 6
                if q in (0, 3):
                    bushy(o, x_, y - 0.05, z_, h.uniform(0.42, 0.62), kind=["magenta", "white", "orange", "yellow", "violet"][(i + j + seed) % 5], seed=seed + i * 7 + j, dense=0.7)
                else:
                    [spray(o, ["flowers_a", "flowers_b", "grass_b", "big_leaf"][q % 4], x_ + 0.14 * e, y - 0.03, z_ + 0.1 * e, h.uniform(0, TAU), h.uniform(0.75, 1.1), pin="foot", cells=(2, 2)) for e in (-1, 0, 1)]


def beds(d, x0, x1, zs, zn, y0, y1, n=3, seed=1, plants=("herbs", "vines", "flowers")):
    """Steps of earth behind walls from y0 (at zs) up to the street at y1 (at zn). Each wall is a climb; the last one carries the street."""
    dz = (zs - zn) / n; dy = (y1 - y0) / n
    for i in range(n):
        z = zs - dz * i; top = y0 + dy * (i + 1); low = y0 + dy * i; rampart(At(d, x0, low, z), x1 - x0, dy, base=-0.8 if i else -0.7, seed=seed + i, drains=0 if i % 2 else 3.4)
        if i < n - 1:
            y = max(top - 0.12, top_of(x0, x1, z - dz, z - 0.3) + 0.05)
            if y > top + 0.25:
                print("bed under the ground at", x0, z, round(y - top, 2))
            soil(d, x0, x1, z - dz, z - 0.36, y, seed + i, plants[i % len(plants)])


def wash_house(d):
    """Tvätten: five arches, four basins, and the whole street's news."""
    x0, x1, z0, z1 = 19.0, 33.2, -133.1, -127.7; o = At(d, x0, Y1, z1); L = x1 - x0; n = 5; holes = [(L * (i + 0.5) / n - 1.12, L * (i + 0.5) / n + 1.12, -0.5, 2.55) for i in range(n)]; H_ = 2.85; FEET.append((x0, x1, z0, z1, None))
    o.add([face(0, L, -0.5, H_, 0, holes), face(0, L, -0.5, H_, -0.35, holes, -1.0)] + [q for h in holes for q in spandrel(h, 0) + spandrel(h, -0.35, -1.0) + reveal(h, 0, -0.35, False, True)] + [quad((L, -0.5, 0), (L, -0.5, -0.35), (L, H_, -0.35), (L, H_, 0)), quad((0, -0.5, -0.35), (0, -0.5, 0), (0, H_, 0), (0, H_, -0.35))], "plaster", "#f3e0b8", small=False)
    for a, b in zip([0] + [h[1] for h in holes], [h[0] for h in holes] + [L]):
        o.block(a, b, -0.5, H_, -0.35, 0, "plaster"); o.add(band((a - 0.05, 0.25, 0), (b + 0.05, 0.25, 0), 0.6, 0.05, ch=0.03), "stone_wall", "#f0e2ca", small=False)
    f = 0.29; pitch(o, (-0.25, H_ - 0.1, 0.4), (L + 0.25, H_ - 0.1, 0.4), (L + 0.25, H_ + 5.8 * f - 0.1, z0 - z1), (-0.25, H_ + 5.8 * f - 0.1, z0 - z1))
    for sx in (0.0, L):   # the ends under the roof
        o.add([extrude([(-0.35, -0.5), (-0.35, H_), (z0 - z1, H_ + 5.0 * f), (z0 - z1, -0.5)], sx - (0.3 if sx else 0), sx + (0 if sx else 0.3))], "plaster", "#f3e0b8", small=False); o.block(sx - (0.3 if sx else 0), sx + (0 if sx else 0.3), -0.5, H_, z0 - z1, 0, "plaster")
    o.add([beam((x, H_ - 0.05, 0.3), (x, H_ + 5.3 * f - 0.2, z0 - z1 + 0.05), 0.12, 0.16, WHITE, segs=2) for x in np.arange(0.7, L, 1.42)], "timber", "#b3906a", along=(0, 0.3, -1), small=False)
    for i in range(4):   # basins with a slope to scrub on
        q = o.at(L * (i + 1) / 5, 0, -4.3); q.add([beam((-1.0, 0.42, 0), (1.0, 0.42, 0), 0.95, 0.84, WHITE, ch=0.03)], "concrete", "#f3ead8", small=False); q.add(beam((-1.06, 0.87, 0.42), (1.06, 0.87, 0.42), 0.16, 0.07, WHITE, ch=0.02), "azulejo", small=False); q.add(quad((-0.88, 0.845, 0.33), (0.88, 0.845, 0.33), (0.88, 0.845, -0.36), (-0.88, 0.845, -0.36)), "metal", "#7fb4b4", gloss=1.0, mat="glass", small=False); q.block(-1.0, 1.0, 0, 0.88, -0.48, 0.5); q.add([pole((0, 0.9, -0.55), (0, 1.35, -0.55), 0.022, WHITE, sides=6), pole((0, 1.33, -0.56), (0, 1.27, -0.3), 0.018, WHITE, sides=6)], "metal", "#b89a5a", small=True); d.spot(f"tvatt-{i}", "work", q.p(0.2 - 0.4 * (i % 2), 0, 0.85), math.pi)
    o.add(patch((0.3, 0.02, -0.35), (L - 0.3, 0.02, -0.35), (L - 0.3, 0.02, z0 - z1), (0.3, 0.02, z0 - z1), (0, 1, 0)), "flag", "#efe4cf", small=False); o.put("bucket", 2.0, 0, -3.3); o.put("basket", 5.2, 0, -3.2, 0.4); o.put("basket", 11.0, 0, -3.35, 1.2); o.put("bench_stone", 1.3, 0, -1.0, math.pi / 2); o.put("washing_line_c", L / 2, 2.55, -2.2); o.lamp(L * 0.3, 2.3, -2.4, power=1.0); o.lamp(L * 0.7, 2.3, -2.4, power=1.0); o.put("lantern_hang", L * 0.3, 2.75, -2.4); o.put("lantern_hang", L * 0.7, 2.75, -2.4)


def across(d, x, w, y, z0, z1, under, tint, shut, seed, trim=CHALK):
    """A room over the street: from the houses on one side to a pier on the other. under: how high it is clear."""
    L = z1 - z0; o = At(d, x, y, z1); T = w; hole = (0.75, L - 0.02, -0.4, under + 0.35); f = 0.5
    for sx, a in ((-w / 2, -math.pi / 2), (w / 2, math.pi / 2)):
        q = o.at(sx, 0, 0 if a > 0 else -L, a); hh = hole if a > 0 else (L - hole[1], L - hole[0], hole[2], hole[3]); r = (hh[1] - hh[0]) / 2; c = (hh[0] + hh[1]) / 2; top = under + 0.55
        # a flat arch: a slice of a wide one
        R = (r * r + 1.1 ** 2) / 2.2; n = 14; an = np.linspace(-math.asin(r / R), math.asin(r / R), n + 1); P = [(c + R * math.sin(k), under - 1.1 + 1.1 + (R * math.cos(k) - R), 0) for k in an]
        g = [Geo([p for p in P] + [(p[0], top, 0) for p in P], [t for i in range(n) for t in ((i, i + 1, n + 2 + i), (i, n + 2 + i, n + 1 + i))], (0, 0, 1), WHITE), face(0, hh[0], -0.4, top, 0) if a > 0 else face(hh[1], L, -0.4, top, 0)]; q.add(g, "plaster", tint, small=False)
        if a > 0:
            V = [(p[0], p[1], zz) for p in P for zz in (0, -w)]; NN = [(-math.sin(k), -math.cos(k), 0) for k in an for _ in (0, 1)]; q.add(Geo(V, [t for i in range(n) for t in ((2 * i, 2 * i + 1, 2 * i + 3), (2 * i, 2 * i + 3, 2 * i + 2))], NN, WHITE), "plaster", CHALK, small=False); q.add(patch((hh[0], -0.4, 0), (hh[0], -0.4, -w), (hh[0], under, -w), (hh[0], under, 0), (1, 0, 0)), "plaster", tint, small=False)
    o.add(patch((-w / 2, -0.4, 0), (w / 2, -0.4, 0), (w / 2, under + 0.55, 0), (-w / 2, under + 0.55, 0), (0, 0, 1)), "plaster", tint, small=False); o.block(-w / 2, w / 2, -0.4, under + 0.55, -0.75, 0, "plaster"); o.block(-w / 2, w / 2, under, under + 0.55, -L, 0, "plaster")
    h = House(At(d, x, y + under + 0.55, z1), w, L, [2.7], front=("w w" if w > 3.6 else "w",), right=("w b w" if L > 7 else "w w",), left=("w w w" if L > 7 else "w w",), wall=tint, trim=trim, shut=shut, roof="gable-z", rise=w * 0.24, seed=seed, plinth=None, down=0.0, lit=0.7); o.lamp(0, under - 0.55, -L / 2, power=1.4); o.put("lantern_hang", 0, under - 0.05, -L / 2); return h


def green(d, x0, x1, z, y0, y1, seed=1, dense=1.0):
    """Creepers so old that one can climb them."""
    creeper(At(d, 0, 0, z), x0, x1, y0, y1, 0.0, seed, dense); d.block(x0 + 0.1, x1 - 0.1, y0, y1, z, z + 0.07, "leaf", HOLDS)


def flight(d, x, z, y, w, parts, yaw=0.0, **k):
    return stairs(At(d, x, y, z, yaw), w, parts, **k)


def climbs(d):
    """Every stair of the upper town."""
    two = lambda rise, n, run, flat_: [("up", n, rise / (2 * n), run), ("flat", flat_), ("up", n, rise / (2 * n), run)]
    flight(d, 1.5, -127.3, Y1, 2.4, two(6.8, 20, 0.30, 1.6))
    flight(d, 66.0, -133.2, Y1, 2.4, [("up", 40, 0.17, 0.305)], wtint=WARM); terrace(d, 64.8, 67.2, -146.1, -145.4, Y2)   # one go, 40 steps: with a landing in it the hill came through its upper half
    flight(d, 109.2, -132.4, Y1, 2.2, two(6.8, 20, 0.30, 1.6), riser="flag", rtint="#e6d8c2")
    flight(d, 126.0, -132.4, Y1, 2.4, two(6.8, 20, 0.30, 1.6), wtint=BLUE)
    flight(d, 46.9, -156.9, Y2, 2.4, two(7.6, 22, 0.29, 1.24), riser="stone_wall", rtint="#fff3e2")
    flight(d, 75.3, -159.45, Y2, 2.6, two(7.6, 22, 0.29, 1.24), wtint=ROSE)
    flight(d, 121.0, -159.45, Y2, 2.6, two(7.6, 22, 0.29, 1.24), riser="flag", rtint="#e6d8c2", wtint=BUTTER)
    flight(d, 75.3, -187.3, Y3, 2.6, two(7.5, 22, 0.29, 1.3), wall="stone_wall", wtint="#eee0c8")
    # along the wall under the pool, westwards
    flight(d, -7.0, -160.93, Y2, 1.9, two(7.6, 22, 0.29, 1.3), yaw=math.pi / 2, cheeks=(True, False), wtint="#f0cdb6")
    q = At(d, -22.2, Y2, -159.98); q.add([face(-1.15, 1.15, -0.6, 7.6, 0), patch((1.15, -0.6, 0), (1.15, -0.6, -2.7), (1.15, 7.6, -2.7), (1.15, 7.6, 0), (1, 0, 0)), patch((-1.15, -0.6, -2.7), (-1.15, -0.6, 0), (-1.15, 7.6, 0), (-1.15, 7.6, -2.7), (-1, 0, 0))], "plaster", "#f0cdb6", small=False); q.add(patch((-1.15, 7.6, 0), (1.15, 7.6, 0), (1.15, 7.6, -2.8), (-1.15, 7.6, -2.8), (0, 1, 0)), "flag", "#f3ead8", small=False); q.block(-1.15, 1.15, -0.6, 7.6, -2.8, 0); rail(q, (-1.0, 7.6, -0.15), (1.0, 7.6, -0.15)); rail(q, (-1.0, 7.6, -0.15), (-1.0, 7.6, -2.7))
    q = At(d, 0, Y3, -162.15); rail(q, (-37.4, 0, 0), (-23.5, 0, 0)); rail(q, (-20.9, 0, 0), (-3.2, 0, 0))
    # one for cats
    flight(d, 143.6, -138.3, Y1, 0.5, [("up", 34, 0.2, 0.225)], riser="plaster", rtint=TEALE, cheeks=(True, True), wtint=WARM)


def terrace(d, x0, x1, z0, z1, y, layer="flag", tint="#f3ead8"):
    """A piece of street behind a wall: paved, and nothing but earth under it."""
    X, Z = ticks(x0, x1), ticks(z0, z1); d.add([patch((a, y, f), (b, y, f), (b, y, e), (a, y, e), (0, 1, 0)) for a, b in zip(X[:-1], X[1:]) for e, f in zip(Z[:-1], Z[1:])], layer, tint, small=False, longest=99.0); d.solid(slab(x0, x1, y - 0.6, y, z0, z1))


def between(d):
    """Walls, beds and parapets where no house stands."""
    # Trappgränd to Klockgatan: the hill begins at z -132.7, and there stands a wall
    edge(d, -46.0, -28.0, -132.7, Y1, 12.95, seed=1, drains=3.0, butts=6.0); soil(d, -46.0, -28.0, -137.2, -133.1, 12.85, 2, "herbs"); edge(d, -46.0, -28.0, -137.2, 12.9, Y2, seed=1, drains=0); green(d, -44.6, -40.4, -137.2, 12.9, Y2, 3); green(d, -33.6, -29.4, -132.7, Y1, 12.95, 4); green(d, -33.6, -29.4, -137.2, 12.9, Y2, 5); soil(d, -46.0, -28.0, -146.0, -137.6, Y2 - 0.02, 3, "flowers")
    for x0, x1, k in ((-17.4, -14.0, 2), (-3.4, 0.04, 3), (2.96, 6.6, 4), (46.4, 49.6, 6), (80.6, 84.4, 7), (96.2, 98.6, 8), (105.4, 107.84, 8), (110.56, 112.4, 9), (123.4, 124.54, 10), (127.46, 128.6, 11)):   # between the roofs: a piece of Klockgatan with a view
        edge(d, x0, x1, -132.7, Y1, Y2, seed=k, drains=3.0 if x1 - x0 > 3 else 0); terrace(d, x0, x1, -146.1, -133.0, Y2, "brick" if k in (2, 6, 7) else "flag", "#fff1e4" if k in (2, 6, 7) else "#f3ead8")
    terrace(d, 98.6, 105.4, -146.1, -137.6, Y2); edge(d, 98.6, 105.4, -137.3, Y2 - 2.8, Y2, seed=8, drains=0); rampart(At(d, 98.6, Y1, -132.7, math.pi / 2), 4.6, Y2 - Y1, seed=8, drains=0); rampart(At(d, 105.4, Y1, -137.3, -math.pi / 2), 4.6, Y2 - Y1, seed=8, drains=0)
    terrace(d, 0.04, 2.96, -146.1, -140.9, Y2)
    edge(d, 17.0, 36.4, -133.1, Y1, Y2, seed=5, drains=0); soil(d, 17.0, 26.0, -145.9, -133.5, Y2 - 0.02, 5, "flowers"); soil(d, 33.6, 36.4, -145.9, -133.5, Y2 - 0.02, 6, "herbs"); terrace(d, 26.0, 33.6, -146.1, -133.4, Y2, "brick", "#fff4ea")
    terrace(d, 139.7, 144.3, -141.1, -135.2, Y1); terrace(d, 144.3, 159.1, -137.5, -135.2, Y1); terrace(d, 170.1, 183.1, -137.5, -135.2, Y1)
    beds(d, 144.2, 159.0, -137.4, -146.1, Y1, Y2, 3, 10, ("vines", "herbs", "flowers")); edge(d, 139.8, 143.0, -141.0, Y1, Y2, seed=11, drains=0); beds(d, 170.2, 183.0, -137.4, -146.1, Y1, Y2, 3, 12, ("herbs", "vines", "herbs"))
    for z0, z1, hi, sd, what in ((-128.6, -123.4, 0.85, 71, "flowers"), (-132.7, -128.6, 1.5, 72, "herbs")):
        rampart(At(d, -45.6, Y1, z1), 2.7, hi, seed=sd, drains=0); rampart(At(d, -42.9, Y1, z1, math.pi / 2), z1 - z0, hi, seed=sd, drains=0); soil(d, -45.6, -43.2, z0, z1 - 0.36, Y1 + hi - 0.08, sd, what)
    palm(At(d, 0, 0, 0), -44.3, Y1 + 1.4, -130.7, 6.4, 17, 0.09)
    # Klockgatan to Skolgatan
    edge(d, 22.6, 26.0, -161.7, Y2, Y3, seed=21, drains=0); terrace(d, 22.6, 26.0, -173.7, -162.0, Y3); edge(d, 35.0, 37.0, -161.7, Y2, Y2 + 6.15, seed=24, drains=0); edge(d, 26.0, 35.0, -165.7, Y2 + 1.5, Y2 + 6.15, seed=22, drains=0); edge(d, 26.0, 37.0, -172.4, Y2 + 5.4, Y3, seed=22, base=-2.5, drains=0)
    [edge(d, x0, x1, -173.98, y0 - 0.05, Y3, seed=int(x0), base=-0.6, drains=0) for x0, x1, y0 in ((37.0, 45.0, Y2 + 6.15), (68.6, 72.4, Y2 + 6.15))]
    for x0, x1, z, y0, la in ((48.8, 57.0, -173.25, Y2 + 6.45, "flag"), (63.6, 68.6, -171.0, Y2 + 6.15, "brick")):   # the hill is higher than the roof there
        edge(d, x0, x1, z, y0 - 0.05, Y3, seed=int(x0), base=-0.6, drains=0); terrace(d, x0, x1, -174.0, z - 0.3, Y3, la, "#fff1e4")
    d.put("bench", (65.0, Y3, -172.6), 0.0, 1.0, "#e3b9a4"); d.spot("sg-utsikt-tak", "sit", (65.4, Y3 + 0.45, -172.6), 0.0); d.put("pot_agave", (67.6, Y3, -172.0))
    kitchen(d, 26.0, 37.0, -172.4, -166.0, Y2 + 6.15); terrace(d, 35.0, 37.0, -166.0, -162.0, Y2 + 6.15)
    for x0, x1 in ((45.0, 45.44), (48.36, 48.8), (72.4, 73.74), (76.86, 78.2), (117.4, 119.44), (122.56, 124.6)):
        edge(d, x0, x1, -162.7, Y2, Y3, seed=int(x0), drains=0); terrace(d, x0, x1, -173.7, -163.0, Y3)
    for x0, x1 in ((89.4, 92.2), (103.4, 106.0)):   # two places to look out from, and a bench in each
        edge(d, x0, x1, -162.7, Y2, Y3, seed=int(x0), drains=0); terrace(d, x0, x1, -173.7, -163.0, Y3, "brick", "#fff1e4"); parapet(d, x0, x1, -162.4, Y3, tint=WARM); d.put("bench", ((x0 + x1) / 2, Y3, -164.6), 0.0, 1.0, "#d9c7a4"); d.spot(f"sg-utsikt-{int(x0)}", "sit", ((x0 + x1) / 2 - 0.4, Y3 + 0.45, -164.6), 0.0); d.put("pot_geranium", (x0 + 0.45, Y3, -163.5)); d.put("pot_agave", (x1 - 0.55, Y3, -163.6))
    terrace(d, 45.44, 48.36, -173.7, -170.9, Y3)
    beds(d, 136.0, 150.4, -163.0, -173.7, Y2, Y3, 3, 31, ("vines", "vines", "herbs")); beds(d, 153.6, 178.0, -163.0, -173.7, Y2, Y3, 3, 34, ("herbs", "flowers", "vines"))
    # Skolgatan to the ledge, and round it
    rampart(At(d, 61.4, Y3, -201.4), 12.54, 7.5, base=-2.0, seed=41, butts=4.2, layer="stone_wall"); rampart(At(d, 76.96, Y3, -201.4), 31.64, 7.5, base=-2.0, seed=42, butts=5.2, layer="stone_wall")
    rampart(At(d, 61.4, Y3, -222.0, -math.pi / 2), 20.6, 7.5, base=-4.0, seed=43, butts=0); rampart(At(d, 108.6, Y3, -201.4, math.pi / 2), 20.6, 7.5, base=-4.0, seed=44, butts=0)
    # along the edges of the streets: low enough to go over with a hand on it
    for x0, x1, z, y, t in ((-46.0, -28.0, -136.9, Y2, WARM), (-17.4, -14.0, -132.4, Y2, ROSE), (-3.4, 0.04, -132.4, Y2, WARM), (2.96, 6.6, -132.4, Y2, WARM), (17.0, 36.4, -132.8, Y2, ROSE), (46.4, 49.6, -132.4, Y2, WARM), (80.6, 84.4, -132.4, Y2, WARM), (96.2, 98.5, -132.4, Y2, WARM), (105.5, 107.6, -132.4, Y2, WARM), (98.6, 105.4, -137.0, Y2, WARM), (139.8, 142.9, -140.7, Y2, WARM), (144.4, 159.0, -145.8, Y2, OCHRE), (170.2, 181.0, -145.8, Y2, WARM),
                            (22.6, 26.0, -161.4, Y3, OCHRE), (26.0, 37.0, -172.1, Y3, WARM), (136.0, 150.4, -173.4, Y3, BUTTER), (153.6, 178.0, -173.4, Y3, WARM)):
        parapet(d, x0, x1, z, y, tint=t)
    for x0, x1, high, t in ((22.4, 26.0, 1.9, OCHRE), (34.6, 41.0, 1.5, WARM), (51.0, 60.0, 1.5, WARM), (76.96, 106.0, 1.7, WARM), (114.5, 122.0, 1.7, BUTTER), (143.0, 149.4, 1.5, WARM), (151.4, 178.0, 1.5, WARM)):   # between the last two the path goes up to the aqueduct
        wall(At(d, x0, Y3, -192.9), x1 - x0, high, 0.32, "plaster", t, base=-1.2)
    # the south-east corner of the lowest: past the last house there is a drop of six metres
    wall(At(d, 182.9, Y1, -109.62), 2.8, 1.5, 0.35, "plaster", WARM, base=-0.6); rampart(At(d, 182.95, Y1, -109.57), 2.75, -0.42, base=float(min(ground(x, -109.4) for x in (183.2, 184.2, 185.3))) - Y1 - 0.5, seed=7, drains=0, cop=True)
    # the ends of the streets
    for x, y, z0, z1, gap in ((-37.7, Y3, -193.0, -162.2, (-184.1, -181.9)), (-39.7, Y2, -161.8, -146.4, (-157.0, -154.8)), (-45.7, Y1, -133.2, -109.65, (-122.0, -118.0)), (185.7, Y1, -135.0, -109.65, (-124.0, -121.0)), (180.7, Y2, -164.0, -146.4, (-157.0, -154.6)), (177.7, Y3, -192.6, -174.2, (-185.0, -182.8))):
        e = x > 0; q = At(d, x, y, z0 if not e else z1, -math.pi / 2 if not e else math.pi / 2); L = z1 - z0; a, b = (gap[0] - z0, gap[1] - z0) if not e else (z1 - gap[1], z1 - gap[0]); foot = lambda u, v: min(-1.5, float(ground(np.repeat(x + 0.5 * np.linspace(-1, 1, 5), 24), np.tile(np.linspace(z0 + u, z0 + v, 24) if not e else np.linspace(z1 - v, z1 - u, 24), 5)).min()) - y - 0.5)   # as deep as the hill lies there: it falls away outside
        for u, v in ((0, a), (b, L)):
            f = foot(u, v); wall(q.at(u, 0, 0), v - u, 1.5, 0.35, "plaster", WARM, base=-1.5)
            if f < -1.5:
                rampart(q.at(u, 0, 0.02), v - u, -0.42, base=f, seed=int(abs(x) + u), drains=0, cop=True)
        f = foot(a, b); rampart(q.at(a, 0, 0.0), b - a, -0.1, base=min(f, -0.7), seed=int(abs(x)) + 7, drains=0, cop=False)   # and under the gate
        for g in (a - 0.25, b + 0.25):   # posts of the gate
            q.add([beam((g, -0.5, -0.175), (g, 2.2, -0.175), 0.5, 0.5, WHITE, ch=0.03)], "stone_wall", "#f3e6d0", along=(0, 1, 0), small=False); q.add([beam((g, 2.2, -0.175), (g, 2.3, -0.175), 0.62, 0.62, WHITE, ch=0.03), ball(0.19, WHITE, sides=10, rings=7, at=(g, 2.48, -0.175))], "flag", "#efe5d2", small=False); q.block(g - 0.25, g + 0.25, -0.5, 2.3, -0.425, 0.075)


def kitchen(d, x0, x1, z0, z1, y):
    """Behind the shed, over its roof: somebody's vegetables and hens. One comes here by the roofs or not at all."""
    terrace(d, x0, x1, z0, z1, y, "sand", "#e6cfae"); soil(d, x0 + 0.5, x0 + 5.4, z0 + 0.6, z0 + 3.9, y + 0.12, 7, "herbs"); d.put("tomato_bed", (x0 + 1.5, y, z1 - 1.3), 0.1); d.put("tomato_bed", (x0 + 3.7, y, z1 - 1.2), -0.1); d.put("pigeon_loft", (x1 - 3.6, y, z0 + 0.8), 0.0, 1.0, "#e9b48c"); d.put("watering_can", (x0 + 5.9, y, z0 + 2.2), 0.7); d.put("bucket", (x1 - 2.3, y, z0 + 0.7), 0.0); d.put("chair_wood", (x1 - 1.2, y, z0 + 1.1), 0.5, tint=TEALE); d.put("sack_open", (x1 - 0.6, y, z0 + 2.0), 0.4); d.spot("kg-odlare", "work", (x0 + 5.8, y, z0 + 1.6), -math.pi / 2)


# ----------------------------------------------------------------------
# the house over the stair
# ----------------------------------------------------------------------
def over_the_stair(d):
    """Trapporna goes under it: two piers, a vault, and a room with a window each way."""
    o = At(d, 62.4, Y1, -133.0); L = 7.4; T = 4.0; hole = (2.1, 5.1, -0.6, 4.55); top = 4.75
    for z, sg in ((0.0, 1.0), (-T, -1.0)):
        o.add([face(0, L, -0.6, top, z, [hole], sg), *spandrel(hole, z, sg)], "plaster", WARM, small=False)
    o.add(reveal(hole, 0, -T, False, True), "plaster_worn", WARM, small=False); o.add(arc(3.6, 4.55 - 1.5, 1.5, 0, 0.26, 0.035, 14), "stone_wall", "#f6e8d2", small=False)
    o.block(0, 2.1, -0.6, top, -T, 0, "plaster"); o.block(5.1, L, -0.6, top, -T, 0, "plaster"); o.block(2.1, 5.1, 4.5, top, -T, 0, "plaster")
    r = House(At(d, 66.1, Y1 + top, -133.0), L, T, [2.75], front=("w b w",), back=("w w",), wall=CORALLE, trim=CHALK, shut=TEALE, roof="gable-x", rise=1.0, seed=61, plinth=None, down=0.0, over=0.28); o.lamp(3.6, 3.7, -2.0, power=1.2); o.put("lantern_hang", 3.6, 4.5, -2.0)
    for x0, x1 in ((62.4, 64.52), (67.48, 69.8)):   # beds beside the upper flight
        for z1, z0, y in ((-137.0, -141.4, 12.3), (-141.4, -146.1, 14.5)):
            y = max(y, top_of(x0, x1, z0, z1) + 0.06); rampart(At(d, x0, y - 1.6, z1), x1 - x0, 1.6, base=-1.5, seed=int(x0), drains=0); soil(d, x0, x1, z0, z1 - 0.36, y - 0.1, int(x0) + int(y), "flowers")
        rampart(At(d, x0, Y2 - 1.8, -146.1), x1 - x0, 1.8, base=-1.0, drains=0)
    return r


# ----------------------------------------------------------------------
# the chapel at the head of the grand stair
# ----------------------------------------------------------------------
def chapel(d):
    x, zf, w, dep, h, rise = 102.0, -127.0, 6.2, 10.0, 4.3, 2.3; FEET.append((x - w / 2, x + w / 2, zf - dep, zf, Y1)); o = At(d, x, Y1, zf); c = House(o, w, dep, [h], front=("O@3.1",), left=("a . a a",), right=("a a . a",), back=(".",), wall="#fbf7ee", trim="#fbf7ee", shut=NAVY, roof="gable-z", rise=rise, seed=71, hollow=True, plinth="stone_wall", lit=1.0, course=False)
    # the front goes up over the roof and has the bell in it
    f = o.at(-w / 2, 0, 0.0); peak = h + rise
    f.add(extrude([(0.03, h + 0.5), (0.03, peak + 0.35), (-0.40, peak + 0.35), (-0.40, h + 0.5)], w / 2 - 0.95, w / 2 + 0.95), "plaster", "#fbf7ee", small=False)
    b = o.at(0, peak + 0.35, 0.03); hole = (-0.42, 0.42, 0.35, 1.45); b.add([face(-0.95, 0.95, 0, 1.75, 0, [hole]), *spandrel(hole, 0), *reveal(hole, 0, -0.43, True, True), face(-0.95, 0.95, 0, 1.75, -0.43, [hole], -1.0), *spandrel(hole, -0.43, -1.0), quad((0.95, 0, 0), (0.95, 0, -0.43), (0.95, 1.75, -0.43), (0.95, 1.75, 0)), quad((-0.95, 0, -0.43), (-0.95, 0, 0), (-0.95, 1.75, 0), (-0.95, 1.75, -0.43))], "plaster", "#fbf7ee", small=False)
    b.add(extrude([(0.09, 1.75), (0.09, 1.85), (-0.215, 1.85), (-0.52, 1.85), (-0.52, 1.75)], -1.05, 1.05), "flag", "#efe5d2", small=False); b.add(lathe([(0.0, 0.62), (0.06, 0.62), (0.13, 0.5), (0.17, 0.2), (0.24, 0.0), (0.2, 0.0)], 12, WHITE).at(0, 0.62, -0.215), "metal", "#a07a3c", gloss=0.4, small=False); b.add([beam((0, 1.85, -0.215), (0, 2.65, -0.215), 0.06, 0.06, WHITE), beam((-0.2, 2.38, -0.215), (0.2, 2.38, -0.215), 0.06, 0.06, WHITE)], "metal", IRONE, small=False); b.block(-0.95, 0.95, -0.8, 1.85, -0.43, 0, "plaster")
    # inside: benches, a table, a ship under the roof, and a board somebody was thankful for
    o.add(patch((-w / 2 + 0.3, 0.02, -0.3), (w / 2 - 0.3, 0.02, -0.3), (w / 2 - 0.3, 0.02, -dep + 0.3), (-w / 2 + 0.3, 0.02, -dep + 0.3), (0, 1, 0)), "azulejo", "#fff6ea", small=False)
    for sx in (-1, 1):
        o.add(patch((sx * (w / 2 - OUTER), 0, -0.3), (sx * (w / 2 - OUTER), 0, -dep + 0.3), (sx * (w / 2 - OUTER), h, -dep + 0.3), (sx * (w / 2 - OUTER), h, -0.3), (-sx, 0, 0)), "plaster", "#fbf7ee", small=False)
        for z in (-3.0, -4.4, -5.8):
            q = o.at(sx * 1.45, 0, z); q.add([beam((-0.95, 0.44, 0), (0.95, 0.44, 0), 0.34, 0.045, WHITE, ch=0.008), beam((-0.95, 0.78, -0.2), (0.95, 0.78, -0.2), 0.03, 0.22, WHITE, ch=0.008)], "timber", "#a98262", along=(1, 0, 0), small=True); q.add([beam((s, 0, -0.02), (s, 0.42, -0.02), 0.05, 0.3, WHITE, up=(0, 0, 1)) for s in (-0.85, 0.85)] + [beam((s, 0.4, -0.2), (s, 0.88, -0.2), 0.05, 0.04, WHITE, up=(0, 0, 1)) for s in (-0.85, 0.85)], "timber", "#94704f", along=(0, 1, 0), small=True); q.block(-0.95, 0.95, 0, 0.46, -0.2, 0.17, "wood"); o.d.spot(f"kapell-{sx}-{int(-z)}", "sit", q.p(-0.4, 0.45, 0), math.pi)
    o.add(patch((w / 2 - 0.3, 0, -dep + OUTER), (-w / 2 + 0.3, 0, -dep + OUTER), (-w / 2 + 0.3, h + 1.6, -dep + OUTER), (w / 2 - 0.3, h + 1.6, -dep + OUTER), (0, 0, 1)), "plaster", "#9dbfd0", small=False)
    o.add(beam((-1.0, 0.45, -8.7), (1.0, 0.45, -8.7), 0.7, 0.9, WHITE, ch=0.02), "plaster", "#fbf7ee", small=False); o.block(-1.0, 1.0, 0, 0.92, -9.05, -8.35); o.add(beam((-1.1, 0.93, -8.7), (1.1, 0.93, -8.7), 0.84, 0.05, WHITE), "flag", "#f3ead8", small=False)
    o.put("lantern_stand", -0.7, 0.95, -8.7); o.put("lantern_stand", 0.72, 0.95, -8.65); o.put("pot_geranium", 1.7, 0.0, -8.6); o.lamp(0, 1.5, -8.0, power=1.1); o.lamp(0, 2.5, 0.5, power=0.8); o.put("lamp_wall", 0.95, 2.75, 0.03); o.put("door_leaf", -0.47, 0.02, -0.02, -1.95, tint=NAVY)
    s = o.at(0, 3.55, -5.2, 0.2); H_ = [(-1.0 + 2.0 * t, 0.24 * math.sin(math.pi * min(1, t * 1.15)) ** 0.7, 0.10 * (2 * t - 1) ** 2) for t in np.linspace(0, 1, 9)]
    s.add(sheet([[(b_ * math.sin(a), k - 0.02 - b_ * 0.95 * math.cos(a), z_) for a in np.linspace(-1.45, 1.45, 7)] for z_, b_, k in H_], WHITE), "painted", WINE, along=(0, 0, 1), both=True, small=True); s.add([pole((0, 0, zz), (0, hh, zz), 0.012, WHITE, sides=4, segs=1) for zz, hh in ((-0.5, 0.75), (0.05, 0.95), (0.5, 0.7))] + [rope([(0, 0.95, 0.05), (0, 1.9, 0.0)], 0.005, WHITE, 3)], "timber", "#b39468", small=True)
    s.add([sheet([[(0.02 * math.sin(v * 3), y0 + v * yh, zz - zw / 2 + u * zw) for u in (0, 0.5, 1)] for v in (0, 0.5, 1)], WHITE) for zz, y0, yh, zw in ((-0.5, 0.2, 0.45, 0.42), (0.05, 0.25, 0.6, 0.46), (0.5, 0.2, 0.4, 0.38))], "cloth", CHALK, both=True, small=True)
    return c


# ----------------------------------------------------------------------
# the hotel
# ----------------------------------------------------------------------
def rail(q, a, b, rim="#f8efdf"):
    """A stone rail with posts like bottles, as it was done."""
    a, b = A(a, float), A(b, float); L = np.linalg.norm(b - a); t = (b - a) / L; n = max(1, int(round(L / 3.2)))
    for i in range(n + 1):
        p = a + t * L * i / n; q.add(beam(p, p + [0, 0.95, 0], 0.3, 0.3, WHITE, ch=0.02), "plaster", rim, small=False); q.block(p[0] - 0.15, p[0] + 0.15, p[1], p[1] + 0.95, p[2] - 0.15, p[2] + 0.15)
    m = int(L / 0.26); prof = [(0.05, 0.0), (0.05, 0.05), (0.035, 0.09), (0.075, 0.26), (0.03, 0.52), (0.05, 0.6), (0.05, 0.64)]; q.add([join([lathe(prof, 6, WHITE, crease=60).at(*(a + t * L * (i + 0.5) / m + [0, 0.14, 0])) for i in range(m)])], "plaster", rim, small=True)
    q.add([beam(a + [0, 0.07, 0], b + [0, 0.07, 0], 0.22, 0.14, WHITE, ch=0.02, segs=n), beam(a + [0, 0.84, 0], b + [0, 0.84, 0], 0.27, 0.12, WHITE, ch=0.025, segs=n)], "flag", "#f3ead8", along=t, small=False); q.block(min(a[0], b[0]) - 0.1, max(a[0], b[0]) + 0.1, a[1], a[1] + 0.9, min(a[2], b[2]) - 0.1, max(a[2], b[2]) + 0.1)


def hotel(d):
    """Five storeys: two under Skolgatan with their feet on Klockgatan, three over it, and a sign one reads from the sea."""
    pink, rim = "#f4c3b0", "#fbf4e6"; FEET.append((-3.0, 22.6, -176.4, -160.0, Y2)); FEET.append((-3.0, 22.6, -176.4, -160.0, Y3))
    o = At(d, 9.8, Y2, -160.0); low = House(o, 25.6, 16.4, [3.9, 3.7], front=("a a a a D@12.8 a a a a".replace("D@12.8", "D"), "w w b w w w b w w"), left=("a . a . .", "w w . . ."), right=("a . a . .", "w w w . ."), wall=pink, trim=rim, shut="#6fa39b", door="#6fa39b", roof="none", seed=81, hood=True, lit=0.45)
    o.add(patch((-12.8, 7.6, 0), (12.8, 7.6, 0), (12.8, 7.6, -7.2), (-12.8, 7.6, -7.2), (0, 1, 0)), "azulejo", "#f2e4cf", small=False); o.block(-12.8, 12.8, 7.0, 7.6, -16.4, 0)
    # the terrace's stone rail: posts like bottles, as it was done
    rail(o, (-12.6, 7.6, -0.2), (12.6, 7.6, -0.2)); rail(o, (12.6, 7.6, -0.2), (12.6, 7.6, -7.0))
    u = At(d, 9.6, Y3, -167.2); up = House(u, 22.4, 9.2, [3.2, 3.0, 2.9], front=("a D a a D a a D a", "b w b w b w b", "w b w B w b w"), back=("w w w w w w@17 w@20".replace("w@17 w@20", "D w w"), "w w w w w w w w", "w . w w . w w"), left=("a . a", "w b w", "w w ."), right=("a a .", "w b w", ". w w"), wall=pink, trim=rim, shut="#6fa39b", door="#6fa39b", roof="flat", parapet=0.8, seed=82, hood=True, lit=0.5, deck="brick", dtint="#ffe9da")
    # the sign: letters on a frame, and one of them gone
    s = u.at(0, 9.1 + 0.3, -1.2); g = words("HOTELL UTSIKTEN", 2.3, 0.12, 3); s.add(g.at(0, 1.15, 0), "metal", "#fff6e2", glow=0.85, small=False); bars = [beam((x, 0, -0.14), (x, 3.0, -0.14), 0.08, 0.08, WHITE) for x in np.linspace(-9.9, 9.9, 9)] + [beam((x, 0.0, -1.6), (x, 2.7, -0.16), 0.06, 0.06, WHITE) for x in np.linspace(-9.9, 9.9, 9)] + [beam((-10.2, y, -0.09), (10.2, y, -0.09), 0.07, 0.07, WHITE, segs=6) for y in (1.05, 1.95, 2.9)]
    s.add(bars, "metal", IRONE, small=False); s.block(-10.2, 10.2, 1.0, 1.12, -0.16, 0.0, "metal")
    for x in np.linspace(-7.0, 7.0, 5):
        s.lamp(x, 0.8, 0.9, col="#ff8a6a", power=0.9, size=0.2)
    # the way in from Skolgatan: a glass roof on irons, a mat, two trees
    b = u.at(1.6, 0, -9.2, math.pi); b.add([beam((x, 2.75, 0), (x, 2.55, 1.7), 0.05, 0.08, WHITE) for x in (-1.6, 0, 1.6)] + [beam((-1.7, 2.55, 1.7), (1.7, 2.55, 1.7), 0.05, 0.1, WHITE)] + [rope([(x, 3.6, 0.02), (x, 2.6, 1.6)], 0.012, WHITE, 4) for x in (-1.6, 1.6)], "metal", IRONE, small=False); b.add(quad((-1.7, 2.58, 1.68), (1.7, 2.58, 1.68), (1.7, 2.78, 0), (-1.7, 2.78, 0)), "metal", "#bfe0dc", mat="glass", both=True, small=False); b.block(-1.7, 1.7, 2.5, 2.8, 0, 1.7, "glass"); b.put("rug", 0, 0.01, 1.4); b.lamp(0, 2.3, 0.9, power=1.6); b.put("pot_lemon", -2.6, 0, 0.8); b.put("pot_lemon", 2.7, 0, 0.8, 1.2)
    return low, up


def pool(d):
    """Skålen. The hotel let the water out in 1986 and has not found the plug since."""
    cx, cz = -20.0, -183.5; y = Y3; a = np.linspace(0, TAU, 49)[:-1]
    # the rim: a kidney, 17 m long; its deep end lies to the east
    def rim(k=1.0):
        c, s = np.cos(a), np.sin(a); rx = 8.4; rz = 4.35 + 0.35 * c; X = cx + rx * k * c - (0 if k == 1 else 0); Z = cz + rz * k * s; dent = np.exp(-((a - math.pi * 1.46) / 0.42) ** 2) * 1.55; return np.stack([X, Z + dent * k], 1)
    R = rim(); deep = lambda x: 1.05 + 2.15 * np.clip((x - (cx - 3.2)) / 6.0, 0, 1) ** 2 * (3 - 2 * np.clip((x - (cx - 3.2)) / 6.0, 0, 1))
    # rings from the edge down a wall that bends into the floor, and to the middle
    m = R.mean(0); prof = [(0.0, 0.0), (0.0, 0.22), (0.02, 0.45), (0.09, 0.62), (0.2, 0.77), (0.33, 0.89), (0.48, 0.96), (0.64, 1.0)]; rings = []
    for f, g_ in prof:   # f: how far in from the wall, over the depth there; g: how far down
        ring = []
        for p in R:
            D = deep(p[0]); v = m - p; L = np.linalg.norm(v); q = p + v / L * min(f * D * 0.95, L * 0.55); D2 = deep(q[0]) * (1 if g_ > 0.8 else 1); ring.append((q[0], y - g_ * (D if g_ < 0.8 else D + (D2 - D) * (g_ - 0.8) / 0.2), q[1]))
        rings.append(np.array(ring))
    last = rings[-1]
    for k in (0.66, 0.33):
        c = m + (last[:, [0, 2]] - m) * k; rings.append(np.stack([c[:, 0], y - deep(c[:, 0]), c[:, 1]], 1))
    mid = A([m[0], y - deep(m[0]), m[1]]); P = np.concatenate(rings + [mid[None]]); n = len(a); T = []
    for r in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % n; T += [(r * n + i, r * n + j, (r + 1) * n + j), (r * n + i, (r + 1) * n + j, (r + 1) * n + i)]
    e = (len(rings) - 1) * n; T += [(e + i, e + (i + 1) % n, len(P) - 1) for i in range(n)]; T = np.array(T); from places import shade
    N = np.zeros_like(P); f = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); f *= np.sign((f * (A([m[0], y - 0.4, m[1]]) - P[T].mean(1))).sum(1))[:, None]
    for c in range(3):
        np.add.at(N, T[:, c], f)
    N = unit(N); g = Geo(P, T, N, WHITE); g.wind_up(); u = np.zeros((len(P), 2)); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(R, axis=0), axis=1))])
    wallT = g.t[(g.t < 5 * n).all(1)]; floorT = g.t[~(g.t < 5 * n).all(1)]
    d.solid(Geo(P, T, N, WHITE), "tile", 0); d.bowl = kit.Rays(P, T)
    for tri, tint in ((wallT, "#ffffff"), (floorT, "#cfe6ea")):
        used, inv = np.unique(tri, return_inverse=True); d.add(Geo(P[used], inv.reshape(-1, 3), N[used], WHITE), "azulejo" if tint == "#ffffff" else "plaster", tint, longest=99.0, small=False)
    # coping: thick, round, proud of the deck: made to be stood on
    out = unit(R - m); loop = np.concatenate([R, R[:1]]); path = np.stack([loop[:, 0], np.full(len(loop), y + 0.02), loop[:, 1]], 1); w = 0.42; Q = []; NN = []
    for p, o_ in zip(R, out):
        for q, hgt, nn in ((-0.05, -0.10, (-1, -0.2)), (-0.06, 0.02, (-1, 0.3)), (-0.02, 0.08, (-0.5, 1)), (0.18, 0.10, (0, 1)), (w - 0.04, 0.08, (0.4, 1)), (w, 0.0, (1, 0.2))):
            Q.append((p[0] + o_[0] * q, y + hgt, p[1] + o_[1] * q)); NN.append((o_[0] * nn[0], nn[1], o_[1] * nn[0]))
    T = [t for i in range(n) for k in range(5) for t in ((i * 6 + k, i * 6 + k + 1, ((i + 1) % n) * 6 + k + 1), (i * 6 + k, ((i + 1) % n) * 6 + k + 1, ((i + 1) % n) * 6 + k))]; g = Geo(Q, T, NN, WHITE); d.add(g, "concrete", "#f7f0e2", longest=99.0, small=False)
    # the deck, with the pool cut out of it
    X0, X1, Z0, Z1 = -37.6, -3.0, -193.2, -162.0; hole = R + out * (w - 0.03)
    for z0, z1, hh in ((Z0, -190.0, ()), (-190.0, -177.4, (hole,)), (-177.4, Z1, ())):
        for x0, x1 in ((X0, X1),):
            g = prism([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], y - 0.4, y, holes=hh); d.add(g, "concrete", "#efe2cb", small=False, longest=2.6, cast=True)
    for z0, z1, hh in ((Z0, -190.0, ()), (-190.0, -177.4, (R,)), (-177.4, Z1, ())):
        d.solid(prism([(X0, z0), (X1, z0), (X1, z1), (X0, z1)], y - 0.4, y, holes=hh), "stone")
    ring = [np.stack([R[:, 0] + out[:, 0] * q, np.full(n, y + hgt), R[:, 1] + out[:, 1] * q], 1) for q, hgt in ((0.0, 0.0), (0.0, 0.09), (w, 0.09), (w, 0.0))]; P = np.concatenate(ring); T = [t for r in range(3) for i in range(n) for t in ((r * n + i, r * n + (i + 1) % n, (r + 1) * n + (i + 1) % n), (r * n + i, (r + 1) * n + (i + 1) % n, (r + 1) * n + i))]; g = Geo(P, T, np.concatenate([-np.stack([out[:, 0], out[:, 0] * 0, out[:, 1]], 1)] * 1 + [np.tile([0, 1.0, 0], (n, 1))] * 2 + [np.stack([out[:, 0], out[:, 0] * 0, out[:, 1]], 1)]), WHITE); d.solid(g, "stone")
    d.hotel_rim = R
    # the wall that holds up all this: arches in it, a lion that no longer spits
    o = At(d, X0, Y2, -161.9); L = X1 - X0; n_ = 9; holes = [(L * (i + 0.5) / n_ - 1.35, L * (i + 0.5) / n_ + 1.35, 0.72, 4.6) for i in range(n_)]
    o.add([face(0, L, -0.7, 7.52, 0, holes)] + [q for h in holes for q in spandrel(h, 0)] + [q for h in holes for q in reveal(h, 0, -0.5, True, True)], "plaster", "#f0cdb6", small=False); o.add([face(h[0], h[1], 0.7, 4.6, -0.5) for h in holes], "stone_wall", "#e6d6bd", small=False); o.add([arc((h[0] + h[1]) / 2, 4.6 - 1.35, 1.35, 0, 0.22, 0.04, 12) for h in holes], "plaster", rim_ := "#f8efdf", small=False); o.add([band((-0.05, 5.4, 0), (L, 5.4, 0), 0.2, 0.07), band((-0.05, 7.42, 0), (L, 7.42, 0), 0.3, 0.12, ch=0.03)], "plaster", rim_, small=False)
    o.block(0, L, -0.7, 7.6, -1.2, -0.5); o.block(0, L, -0.7, 0.72, -0.5, 0); o.block(0, L, 4.4, 7.6, -0.5, 0); [o.block(a_, b_, 0.7, 4.4, -0.5, 0) for a_, b_ in zip([0] + [h[1] for h in holes], [h[0] for h in holes] + [L])]
    return R


# ----------------------------------------------------------------------
# the bell tower
# ----------------------------------------------------------------------
TX, TZ, TW = 85.0, -212.0, 7.0      # its middle, how wide it is
FLOOR = 52.8                        # what one stands on beside the bell


def tower(d):
    """Klocktornet: 21 m of wall, a gallery round the bell, a roof, and a scaffold somebody has been meaning to take away."""
    h = TW / 2; t = 0.9; white, stone = "#f7efde", "#eadbc2"; H_ = FLOOR - Y4; sides = [At(d, TX, Y4, TZ, a).at(0, 0, h) for a in (0, math.pi / 2, math.pi, -math.pi / 2)]
    slits = {0: [(-0.7, 0.7, 0.0, 2.6), (-0.25, 0.25, 6.2, 7.6)], 1: [(-0.25, 0.25, 4.4, 5.8), (-0.25, 0.25, 12.2, 13.6)], 2: [(-0.25, 0.25, 7.6, 9.0), (-0.25, 0.25, 16.6, 18.0)], 3: [(-0.25, 0.25, 9.8, 11.2)]}
    for i, o in enumerate(sides):
        c = 0.05; o.add([face(-h + c, h - c, -1.0, H_ - 0.9, 0, slits[i]), patch((h - c, -1.0, 0), (h, -1.0, -c), (h, H_ - 0.9, -c), (h - c, H_ - 0.9, 0), (1, 0, 1))] + [q for s in slits[i] for q in reveal(s, 0, -t, s[2] > 0.1, True)] + [q for s in slits[i] for q in spandrel(s, 0)], "plaster", white, small=False); r_ = np.random.default_rng(1700 + i)
        for k in range(5):   # where the plaster has let go: what the masons came for
            bx, by = r_.uniform(-h + 1.2, h - 1.2), 1.2 + (H_ - 4.0) * (k + r_.uniform(0.1, 0.9)) / 5
            if not any(s[0] - 0.9 < bx < s[1] + 0.9 and s[2] - 0.9 < by < s[3] + 0.9 for s in slits[i]):
                bared(o, bx, by, r_.uniform(0.9, 2.1), r_.uniform(0.6, 1.3), r_)
        for k in range(int(H_ / 0.62)):   # cornerstones, long and short
            w = 0.62 if k % 2 else 0.4; yy = k * 0.62 + 0.02
            if yy + 0.6 < H_ - 0.9:
                o.add(band((-h - 0.02, yy + 0.3, 0), (-h + w, yy + 0.3, 0), 0.58, 0.045, ch=0.02), "flag", stone, along=(1, 0, 0), small=False, cast=False); o.add(band((h - (1.02 - w), yy + 0.3, 0), (h + 0.02, yy + 0.3, 0), 0.58, 0.045, ch=0.02), "flag", stone, along=(1, 0, 0), small=False, cast=False)
        for s in slits[i]:
            r = (s[1] - s[0]) / 2; o.add([arc(0, s[3] - r, r, 0, 0.16, 0.05, 10)], "flag", stone, small=False)
        e = 0.12 if i % 2 == 0 else 0.0; o.add([band((a_, 0.1, 0), (b_, 0.1, 0), 1.3, 0.12, ch=0.05) for a_, b_ in ([(-h - e, -0.72), (0.72, h + e)] if i == 0 else [(-h - e, h + e)])], "stone_wall", "#f0e2ca", along=(1, 0, 0), small=False)
        # two ledges all round, wide enough for feet
        for yy, wide in ((LEDGE1 - Y4, 0.55), (LEDGE2 - Y4, 0.5)):
            e = wide if i % 2 == 0 else 0.0; o.add(beam((-h - e, yy - 0.11, wide / 2), (h + e, yy - 0.11, wide / 2), wide, 0.22, WHITE, ch=0.03, segs=4), "flag", stone, along=(1, 0, 0), small=False); o.add(band((-h - e * 0.55, yy - 0.33, 0), (h + e * 0.55, yy - 0.33, 0), 0.22, wide * 0.55, ch=0.05), "plaster", white, small=False); o.block(-h - wide, h + wide, yy - 0.22, yy, -0.3, wide, "stone")
        o.add([extrude([(0.0, H_ - 0.95), (0.62, H_ - 0.24), (0.62, H_ - 0.12), (0.0, H_ - 0.12)], x - 0.13, x + 0.13) for x in np.linspace(-h + 0.35, h - 0.35, 7)], "flag", stone, small=False)
    # its walls and its floors, for his feet
    base = At(d, TX, Y4, TZ)
    base.block(-h, h, -1, H_ - 0.12, -h, -h + t, "plaster"); base.block(-h, -h + t, -1, H_ - 0.12, -h, h, "plaster"); base.block(h - t, h, -1, H_ - 0.12, -h, h, "plaster"); base.block(-h, -0.7, -1, H_ - 0.12, h - t, h, "plaster"); base.block(0.7, h, -1, H_ - 0.12, h - t, h, "plaster"); base.block(-0.7, 0.7, 2.6, H_ - 0.12, h - t, h, "plaster")
    q = h - t; base.add(patch((-q, 0.02, q), (q, 0.02, q), (q, 0.02, -q), (-q, 0.02, -q), (0, 1, 0)), "brick", "#f0e0d0", small=False)
    for sg, nx, nz in ((-1, 1, 0), (1, -1, 0)):
        base.add(patch((sg * q, 0, -q * sg), (sg * q, 0, q * sg), (sg * q, H_, q * sg), (sg * q, H_, -q * sg), (nx, 0, 0)), "stone_wall", "#e3d4bb", small=False); base.add(patch((-q * sg, 0, -sg * q), (q * sg, 0, -sg * q), (q * sg, H_, -sg * q), (-q * sg, H_, -sg * q), (0, 0, sg)), "stone_wall", "#e3d4bb", small=False) if sg < 0 else base.add([face(-q, q, 0, H_, q, [(-0.7, 0.7, 0, 2.6)], -1.0)], "stone_wall", "#e3d4bb", small=False)
    levels = np.linspace(0, H_, 6); hatch = [(-q + 0.1, -q + 1.2), (q - 1.2, q - 0.1)]
    for i in range(5):   # a ladder to each floor, on the west wall and on the east one by turns
        x0, x1 = hatch[i % 2]; y0, y1 = levels[i], levels[i + 1]; zc = 0.4 if i % 2 else -0.4; xw = -q + 0.08 if i % 2 == 0 else q - 0.08; side = 1 if i % 2 == 0 else -1; zz = (zc - 0.65, zc + 0.65); xh = (-q, -q + 1.25) if i % 2 == 0 else (q - 1.25, q)
        for a, b, e, g in ((-q, xh[0], -q, q), (xh[1], q, -q, q), (xh[0], xh[1], -q, zz[0]), (xh[0], xh[1], zz[1], q)):
            if b - a > 0.02 and i < 4:
                base.add([beam(((a + b) / 2, y1 - 0.03, e), ((a + b) / 2, y1 - 0.03, g), b - a, 0.06, WHITE, segs=2)], "planks", "#d8c3a4", along=(0, 0, 1), small=False); base.block(a, b, y1 - 0.06, y1, e, g, "wood")
        if i < 4:
            base.add([beam((-q, y1 - 0.17, z_), (q, y1 - 0.17, z_), 0.16, 0.22, WHITE, segs=2) for z_ in (-1.6, 1.6)], "timber", "#b99a77", along=(1, 0, 0), small=False)
        base.add([beam((xw + side * 0.1, y0, zc + s_), (xw + side * 0.1, y1 + (0.9 if i < 4 else 0.0), zc + s_), 0.05, 0.08, WHITE, segs=2) for s_ in (-0.24, 0.24)], "timber", "#c9a678", along=(0, 1, 0), small=False); base.add([join([pole((xw + side * 0.1, yy, zc - 0.24), (xw + side * 0.1, yy, zc + 0.24), 0.018, WHITE, sides=5, segs=1) for yy in np.arange(y0 + 0.3, y1 + 0.8, 0.3)])], "timber", "#d8b98d", along=(0, 0, 1), small=True)
        base.line("ladder", (xw + side * 0.1, y0, zc), (xw + side * 0.1, y1 + 0.25, zc), yaw=-side * math.pi / 2); base.lamp(0.0 if i else 0.6, y0 + 2.6, 1.2 if i % 2 else -1.2, power=0.5, size=0.15); base.put("lantern_hang", 0.0 if i else 0.6, y0 + 3.0, 1.2 if i % 2 else -1.2)
    belfry(d)


def belfry(d):
    base = At(d, TX, FLOOR, TZ); h = TW / 2; g = h + 0.75; white, stone = "#f7efde", "#eadbc2"; q = h - 0.9; xh = (-q, -q + 1.25); zz = (-0.4 - 0.65, -0.4 + 0.65)   # the last ladder comes up on the west side
    for a, b, e, f in ((-g, xh[0], -g, g), (xh[1], g, -g, g), (xh[0], xh[1], -g, zz[0]), (xh[0], xh[1], zz[1], g)):
        base.add([patch((a, 0, f), (b, 0, f), (b, 0, e), (a, 0, e), (0, 1, 0)), patch((a, -0.13, e), (b, -0.13, e), (b, -0.13, f), (a, -0.13, f), (0, -1, 0))], "flag", "#efe4cf", small=False); base.block(a, b, -0.13, 0, e, f)
    for i in range(4):
        o = At(d, TX, FLOOR, TZ, i * math.pi / 2); z = g
        e = 0.08 if i % 2 == 0 else -0.08; o.add(beam((-g - e, -0.07, z), (g + e, -0.07, z), 0.16, 0.2, WHITE, ch=0.03, segs=4), "flag", stone, along=(1, 0, 0), small=False)
        for a, b in ([(-g, -2.95), (-1.75, -0.6), (0.6, g)] if i == 0 else [(-g, g)] if i == 2 else [(-g + 0.24, g - 0.24)]):   # to the south one steps out for the wire, and in from the rope
            o.add([beam((a, 0.45, z - 0.1), (b, 0.45, z - 0.1), 0.18, 0.72, WHITE, ch=0.02, segs=max(1, int((b - a) / 2)))], "plaster", white, small=False); o.add(beam((a - 0.02, 0.86, z - 0.1), (b + 0.02, 0.86, z - 0.1), 0.28, 0.1, WHITE, ch=0.025, segs=max(1, int((b - a) / 2))), "flag", stone, along=(1, 0, 0), small=False); o.block(a, b, 0, 0.91, z - 0.24, z + 0.04)
        # the arches: a corner pier each, two openings to a side
        f = o.at(-h, 0, h); L = TW; ho = [(0.85, 3.15, 0.0, 3.9), (3.85, 6.15, 0.0, 3.9)]
        f.add([face(0.04, L - 0.04, 0, 4.9, 0, ho), patch((L - 0.04, 0, 0), (L, 0, -0.04), (L, 4.9, -0.04), (L - 0.04, 4.9, 0), (1, 0, 1)), *[r for s in ho for r in spandrel(s, 0)], *[r for s in ho for r in reveal(s, 0, -0.75, False, True)], face(0.7, L - 0.7, 0, 4.9, -0.75, ho, -1.0), *[r for s in ho for r in spandrel(s, -0.75, -1.0)]], "plaster", white, small=False)
        f.add([arc((s[0] + s[1]) / 2, s[3] - 1.15, 1.15, 0, 0.2, 0.05, 12) for s in ho], "flag", stone, small=False); f.add([band((s[0] - 0.12, 2.75, 0), (s[0] + 0.02, 2.75, 0), 0.14, 0.08) for s in ho], "flag", stone, small=True)
        e = 0.3 if i % 2 == 0 else 0.0; f.add([band((-e, 4.95, 0), (L + e, 4.95, 0), 0.34, 0.3, ch=0.08)], "flag", stone, small=False)
        for a, b in ((0, 0.85), (3.15, 3.85), (6.15, L)):
            f.block(a, b, 0, 3.7, -0.75, 0, "plaster")
        f.block(0, L, 3.7, 5.1, -0.75, 0, "plaster")
        o.lamp(0.0, 3.2, h - 1.3, power=1.6)
    r = At(d, TX, FLOOR, TZ); hip(r, -h - 0.1, h + 0.1, -h - 0.1, h + 0.1, 5.1, 3.6, over=0.45); r.add([pole((0, 8.5, 0), (0, 10.6, 0), 0.04, WHITE, sides=6), beam((-0.5, 9.5, 0), (0.5, 9.5, 0), 0.03, 0.03, WHITE), beam((0, 9.5, -0.5), (0, 9.5, 0.5), 0.03, 0.03, WHITE)], "metal", IRONE, small=False)
    fish = [(-0.62, 0), (-0.4, 0.07), (-0.1, 0.2), (0.25, 0.18), (0.6, 0.0), (0.25, -0.14), (-0.1, -0.15), (-0.4, -0.04), (-0.62, -0.18), (-0.56, -0.02), (-0.62, 0.16)]; r.at(0, 10.2, 0, 0.6).add(extrude([(a, b) for a, b in fish], -0.012, 0.012), "metal", "#c99a3f", gloss=0.3, small=False)
    # the bell itself, on its beam
    r.add([beam((-h + 0.4, 3.75, 0), (h - 0.4, 3.75, 0), 0.3, 0.34, WHITE, ch=0.03, segs=3)], "timber", "#a98a66", along=(1, 0, 0), small=False); r.block(-h + 0.4, h - 0.4, 3.58, 3.92, -0.15, 0.15, "wood")
    prof = [(0.0, 1.62), (0.16, 1.62), (0.34, 1.56), (0.46, 1.42), (0.52, 1.15), (0.57, 0.8), (0.66, 0.42), (0.82, 0.14), (0.93, 0.0), (0.88, 0.0), (0.8, 0.06), (0.6, 0.45), (0.5, 0.9), (0.42, 1.3), (0.0, 1.45)]; r.add(lathe(prof, 26, WHITE, crease=50).at(0, 1.85, 0), "metal", "#a98545", gloss=0.45, small=False); r.add([torus(0.75, 0.018, WHITE, n=26, k=5, at=(0, 2.15, 0)), torus(0.55, 0.018, WHITE, n=26, k=5, at=(0, 2.95, 0))], "metal", "#b8924c", gloss=0.4, small=True); r.add([beam((0, 3.4, 0), (0, 3.62, 0), 0.4, 0.1, WHITE), pole((0, 3.2, 0), (0, 1.75, 0), 0.035, WHITE, sides=6)] + [ball(0.12, WHITE, at=(0, 1.78, 0))], "metal", IRONE, small=False); r.add(rope([(0, 1.7, 0), (0.05, 1.2, 0.1), (0.08, 0.75, 0.15)], 0.016, WHITE, 5), "rope", small=False)
    r.block(-0.7, 0.7, 1.85, 3.4, -0.7, 0.7, "metal", SMOOTH)
    d.spot("klockan", "bell", (TX + 0.9, FLOOR, TZ + 1.0), math.pi + 0.7, "tower"); d.spot("klocktornet-utsikt", "photo", (TX + 2.6, FLOOR, TZ + 3.9), 0.2)


LEDGE1, LEDGE2 = 41.6, 46.4
ZIP = ((TX, FLOOR + 2.35, TZ + 4.7), (60.0, 3.6, -52.0))


def clocks(d):
    """Four faces, four opinions: wrong twice a day, each of them."""
    for i, (h_, m_) in enumerate(((4, 40), (9, 5), (11, 55), (7, 22))):
        a = i * math.pi / 2; o = At(d, TX, 49.55, TZ, a).at(0, 0, TW / 2); r = 1.28; o.add(lathe([(0.0, 0.05), (r - 0.05, 0.05), (r - 0.03, 0.04)], 32, WHITE, crease=20).xf(RX(math.pi / 2)), "plaster", "#fbf8ee", glow=0.6, small=False)
        o.add([arc(0, 0, r - 0.05, 0, 0.2, 0.11, 32, math.pi, -math.pi)], "azulejo", "#ffffff", small=False)
        for k in range(12):
            t = k * TAU / 12; L = 0.22 if k % 3 == 0 else 0.12; o.add(band((math.sin(t) * (r - 0.16 - L), math.cos(t) * (r - 0.16 - L), 0.05), (math.sin(t) * (r - 0.16), math.cos(t) * (r - 0.16), 0.05), 0.07 if k % 3 == 0 else 0.045, 0.015, ch=0.004), "metal", SOOT, small=True)
        for t, L, w in (((h_ + m_ / 60) * TAU / 12, 0.62, 0.10), (m_ * TAU / 60, 0.95, 0.07)):
            o.add(band((-math.sin(t) * 0.18, -math.cos(t) * 0.18, 0.075), (math.sin(t) * L, math.cos(t) * L, 0.075), w, 0.02, ch=0.006), "metal", SOOT, small=False)
        o.lamp(0, 1.65, 0.75, power=0.8, size=0.2)


def scaffold(d):
    """They began on the west side in April. It does not say which April."""
    x0, x1 = TX - TW / 2 - 2.6, TX - TW / 2 - 0.12; zs = (TZ - 4.1, TZ, TZ + 4.1); o = At(d, 0, 0, 0); g = []; steel = "#b9bdb6"
    for x in (x0 + 0.1, x1 - 0.1):
        for z in zs:
            g.append(pole((x, Y4, z), (x, 43.2, z), 0.036, WHITE, sides=6, segs=5)); g.append(beam((x, Y4 + 0.02, z - 0.15), (x, Y4 + 0.02, z + 0.15), 0.3, 0.04, WHITE))
    lev = [34.0, 36.4, 38.8, 41.2]
    for y in lev:
        g += [pole((x, y - 0.12, zs[0] - 0.25), (x, y - 0.12, zs[2] + 0.25), 0.03, WHITE, sides=6, segs=4) for x in (x0 + 0.1, x1 - 0.1)] + [pole((x0 - 0.15, y - 0.12, z), (x1 + 0.1, y - 0.12, z), 0.03, WHITE, sides=6) for z in zs]
    g += [pole((x0 + 0.06, a, za), (x0 + 0.06, b, zb), 0.026, WHITE, sides=5, segs=3) for a, b, za, zb in ((Y4 + 0.2, 36.3, zs[0], zs[1]), (36.4, 41.1, zs[1], zs[2]))]; o.add([join(g)], "metal", steel, along=(0, 1, 0), small=False)
    for i, y in enumerate(lev):   # planks on one half and on the other by turns: from each one climbs to the next
        z0, z1 = (zs[1], zs[2] + 0.15) if i % 2 == 0 else (zs[0] - 0.15, zs[1]); n = 9; w = (x1 - x0) / n
        o.add([beam((x0 + w * (k + 0.5), y - 0.03, z0 - 0.06 * ((k * 7 + i) % 3)), (x0 + w * (k + 0.5), y - 0.03, z1 + 0.05 * ((k * 5 + i) % 3)), w - 0.015, 0.06, WHITE, ch=0.008, segs=2) for k in range(n)], "planks", ["#e8d5b5", "#d8c2a0", "#efdfc4", "#cdb896"][i], along=(0, 0, 1), small=False); d.block(x0, x1, y - 0.09, y, z0, z1, "wood")
        far = z1 if i % 2 == 0 else z0; o.add([pole((x0 + 0.1, y + q, far), (x1 - 0.1, y + q, far), 0.024, WHITE, sides=5) for q in (0.5, 1.0)] + [pole((x0 + 0.1, y + q, z0), (x0 + 0.1, y + q, z1), 0.024, WHITE, sides=5, segs=2) for q in (0.5, 1.0) if i], "metal", "#d9a12d", small=False)
    d.put("bucket", (x0 + 0.5, 34.0, TZ + 3.5)); d.put("paint_tins", (x1 - 0.5, 36.4, TZ - 3.4), 0.4); d.put("tool_box", (x1 - 0.45, 38.8, TZ + 3.2), 1.3); d.put("sacks", (x0 + 0.2, Y4, TZ + 5.4), 0.4); d.put("sack", (x0 - 0.9, Y4, TZ + 4.9), 1.2)
    # boards round its foot, so that nobody walks into it: and a good wall to go up by
    h = 33.88 - Y4; r = np.random.default_rng(4); n = 20; o.add([beam((x0 - 0.03, Y4 + 0.03, zs[1] + 0.02 + (zs[2] - zs[1] + 0.1) * (k + 0.5) / n), (x0 - 0.03, Y4 + h - 0.05 * r.random(), zs[1] + 0.02 + (zs[2] - zs[1] + 0.1) * (k + 0.5) / n), 0.03, (zs[2] - zs[1] + 0.1) / n - 0.012, WHITE) for k in range(n)], "planks", "#dfe9e4", along=(0, 1, 0), small=False); o.add([beam((x0 + (x1 - x0) * (k + 0.5) / 12, Y4 + 0.03, zs[2] + 0.13), (x0 + (x1 - x0) * (k + 0.5) / 12, Y4 + h - 0.05 * r.random(), zs[2] + 0.13), (x1 - x0) / 12 - 0.012, 0.03, WHITE) for k in range(12)], "planks", "#dfe9e4", along=(0, 1, 0), small=False)
    d.block(x0 - 0.06, x0 + 0.04, Y4, 33.95, zs[1], zs[2] + 0.15, "wood"); d.block(x0, x1, Y4, 33.95, zs[2] + 0.05, zs[2] + 0.17, "wood"); d.cut("poster_dans", (x0 - 0.055, Y4 + 1.45, zs[1] + 0.8), -math.pi / 2, turn=0.03); d.cut("poster_katt", (x0 - 0.055, Y4 + 1.5, zs[1] + 1.45), -math.pi / 2, turn=-0.04); d.cut("poster_mormor", (x0 + 1.2, Y4 + 1.5, zs[2] + 0.155), 0.0, turn=0.02)
    # the cradle on the east side, hung from the gallery
    a, b, c, e = TX + TW / 2 + 0.62, TX + TW / 2 + 1.75, TZ - 1.2, TZ + 2.4; y = 44.0; o.add([beam((a + (b - a) * (k + 0.5) / 4, y - 0.03, c), (a + (b - a) * (k + 0.5) / 4, y - 0.03, e), (b - a) / 4 - 0.015, 0.06, WHITE, segs=2) for k in range(4)], "planks", "#e6d2b0", along=(0, 0, 1), small=False); d.block(a, b, y - 0.1, y, c, e, "wood"); o.add([beam((a - 0.05, y - 0.11, z), (b + 0.05, y - 0.11, z), 0.1, 0.1, WHITE) for z in (c + 0.3, e - 0.3)], "timber", "#b3946c", small=False)
    o.add([rope([(x, y - 0.1, z), (x + 0.02, y + 4.0, z), (TX + TW / 2 + 0.72 + (0.3 if x > a + 0.3 else 0), FLOOR - 0.1, z)], 0.02, WHITE, 5) for x in (a + 0.02, b - 0.02) for z in (c + 0.3, e - 0.3)], "rope", along=(0, 1, 0), small=False); o.add([rope([(b, y + q, c), (b, y + q - 0.05, (c + e) / 2), (b, y + q, e)], 0.012, WHITE, 4) for q in (0.55, 1.0)], "rope", small=True); d.put("bucket", (b - 0.25, y, e - 0.4), 0.6)
    # the rope to the gallery, on an arm from the south side: whatever was mended up there went up here
    rx, rz = TX - 2.35, TZ + TW / 2 + 1.55; o.add([beam((rx, FLOOR + 3.1, TZ + 2.9), (rx, FLOOR + 3.1, rz + 0.25), 0.16, 0.2, WHITE, ch=0.02), beam((rx, FLOOR + 1.9, TZ + TW / 2), (rx, FLOOR + 3.0, rz - 0.4), 0.1, 0.12, WHITE)], "timber", "#9c7c58", along=(0, 0, 1), small=False); o.add(lathe([(0.0, -0.05), (0.11, -0.05), (0.13, -0.03), (0.09, 0.0), (0.13, 0.03), (0.11, 0.05), (0.0, 0.05)], 12, WHITE).xf(RZ(math.pi / 2), (rx, FLOOR + 2.86, rz)), "metal", IRONE, small=True)
    o.add(rope([(rx, FLOOR + 2.8, rz), (rx + 0.01, 50.0, rz), (rx, 47.0, rz + 0.01), (rx, 46.6, rz)], 0.026, WHITE, 6), "rope", along=(0, 1, 0), small=False); o.add(ball(0.07, WHITE, at=(rx, 46.55, rz), sides=8, rings=6), "rope", small=True); d.line("pole", (rx, 46.6, rz), (rx, FLOOR + 1.6, rz))


def wire(d):
    """From the bell to the beach: 160 m, and nobody has ever come back up by it."""
    a, b = A(ZIP[0]), A(ZIP[1]); o = At(d, 0, 0, 0); n = 8; t = np.linspace(0, 1, n + 1)[:, None]; W = a + (b - a) * t - A([0, 4 * 2.5, 0]) * t * (1 - t)   # 2.5 m of sag, in pieces one after the other
    for p, q in zip(W[:-1], W[1:]):
        d.line("zip", p, q)
    o.add(sweep(np.concatenate([p + (q - p) * np.linspace(0, 1, 4)[:-1, None] for p, q in zip(W[:-1], W[1:])] + [W[-1:]]), tube_profile(0.02, 6), WHITE, cap=(False, False)), "metal", "#8d9496", small=False)
    o.add([beam((TX - 0.0, FLOOR + 2.45, TZ + 2.75), (TX - 0.0, FLOOR + 2.45, a[2] + 0.12), 0.18, 0.22, WHITE, ch=0.02, segs=2)], "timber", "#9c7c58", along=(0, 0, 1), small=False); o.add([beam((TX, FLOOR + 2.3, a[2] - 0.05), (TX, FLOOR + 2.62, a[2] - 0.05), 0.24, 0.12, WHITE)], "metal", IRONE, small=True)
    g = min(ground(58.6, -51.2), ground(61.4, -51.2)); o.add([pole((x, g - 1.2, -51.2), (60 + (x - 60) * 0.72, 4.3, -51.2), 0.13, WHITE, sides=9, segs=3, taper=(1.1, 0.85)) for x in (58.4, 61.6)] + [pole((58.7, 3.98, -51.2), (61.3, 3.98, -51.2), 0.10, WHITE, sides=8)] + [pole((60 + sx * 1.35, g - 0.6, -47.9), (60 + sx * 1.12, 3.7, -51.15), 0.08, WHITE, sides=7) for sx in (-1, 1)], "timber", "#b5946a", along=(0, 1, 0), small=False)
    o.add([beam((60, 3.4, -51.2), (60, 3.85, -51.2), 0.2, 0.16, WHITE)], "metal", IRONE, small=True)
    for x in (58.55, 61.45):
        d.block(x - 0.14, x + 0.14, g - 1, 4.1, -51.34, -51.06, "wood", SMOOTH)
    d.put("bunting_6", (60, 4.25, -51.1), 0.0, 0.45); d.put("lantern_hang", (59.1, 3.9, -51.2)); d.lamp((59.1, 3.45, -51.2), power=0.9)


# ======================================================================
# what somebody left there
# ======================================================================
def street_at(p, wide=0.35):
    """Is that a piece of street, with nothing built on it?"""
    r = STREETS.get(round(float(p[1]), 2)); return bool(r) and r[0] + 0.3 < p[0] < r[1] - 0.3 and r[2] + 0.2 < p[2] < r[3] - 0.2 and not any(x0 - wide < p[0] < x1 + wide and z0 - wide < p[2] < z1 + wide for x0, x1, z0, z1, y in FEET if y == round(float(p[1]), 2) or y is None and p[1] < 10)


# what people put by a wall: name, how wide, how far out its middle stands, tints
BY_WALLS = [("pot_geranium", 0.55, 0.36, None), ("planter_wood", 1.3, 0.34, ["#7fb0a6", "#c98a6a", "#e8dcc2"]), ("bench_wood", 1.7, 0.34, None), ("pot_agave", 0.85, 0.5, None), ("barrel", 0.7, 0.4, None), ("chair_wood", 0.6, 0.42, [TEALE, MUSTARD, CORALLE, CHALK]), ("crate_stack", 0.75, 0.34, None), ("pot_fern", 1.0, 0.56, None), ("bicycle_lean", 1.9, 0.0, [CORALLE, TEALE, MUSTARD, NAVY]), ("pot_stack", 0.75, 0.34, None), ("barrel_flowers", 0.85, 0.46, None), ("basket", 0.6, 0.3, None),
            ("pot_lemon", 1.15, 0.62, None), ("stool", 0.45, 0.32, None), ("bin_ash", 0.6, 0.36, None), ("broom", 0.4, 0.0, None), ("bench", 1.95, 0.42, ["#d9c7a4", "#c9dfd4", "#e3b9a4"]), ("pot_empty", 0.42, 0.3, ["#ffffff", "#9fc3c0", "#f0ddc0"]), ("crate_long", 1.8, 0.42, None), ("bucket", 0.36, 0.26, None), ("sacks", 1.4, 0.5, None), ("planter_stone", 1.7, 0.42, None), ("kick_scooter", 0.6, 0.4, None), ("gas_bottle", 0.4, 0.26, ["#c96a4a", "#7f9fb0"])]
AWNINGS = ["coral", "sea", "sun"]


def bared(f, x, y, w, h, r, tint="#f6e2d0", edge_="#d8ccb6"):
    """The plaster has come off: brick, and the broken edge round it."""
    for u, v, s_ in ((0.0, 0.0, 1.0), (r.uniform(0.25, 0.45), r.uniform(-0.35, 0.35), 0.55), (r.uniform(-0.45, -0.25), r.uniform(-0.35, 0.35), 0.62), (r.uniform(-0.2, 0.2), r.uniform(0.3, 0.5), 0.45)):   # four pieces that ran into one another
        n = 11; t = (np.arange(n) + r.uniform(-0.32, 0.32, n)) * TAU / n; k = r.uniform(0.5, 1.0, n); cx, cy = x + u * w, y + v * h
        for g_, z, layer, c in ((1.0, 0.004, "plaster", edge_), (0.9, 0.008, "brick", tint)):
            P = [(cx, cy, z)] + [(cx + math.cos(a) * w * 0.42 * s_ * q * g_, cy + math.sin(a) * h * 0.42 * s_ * q * g_, z) for a, q in zip(t, k)]; f.add(Geo(P, [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)], (0, 0, 1), WHITE), layer, c, small=False, cast=False)


def facade(h, k, thick=0.55, boxes=0.45):
    """Along every wall of a house that a street goes past: pots by the door, something to sit on, boxes under the windows, a letter box, an awning over the shop."""
    r = np.random.default_rng(h.seed * 131 + 9)
    for si, side in enumerate(("front", "right", "back", "left")):
        f, L, _ = h.sides[side]; H_ = h.of(side); low = sorted([q for q in H_ if q[1][2] < 0.8 and q[2] == 0], key=lambda q: q[1][0]); open_ = lambda x, z=0.95: street_at(f.p(x, 0, z), 0.0)
        for t, q, fl in H_:
            m = (q[0] + q[1]) / 2
            if fl == 0 and t == "S" and open_(m):
                f.put(f"awning_24_{AWNINGS[(h.seed + si) % 3]}", m, q[3] + 0.42, 0.0)
            elif fl == 0 and t in "dpk" and open_(m) and r.random() < 0.3 and h.floors[0] > 2.85:
                f.add([beam((m - 0.75, 2.62, 0.38), (m + 0.75, 2.62, 0.38), 0.86, 0.05, WHITE, up=(0, 1, -0.42), ch=0.01)] + [beam((m + e, 2.2, 0.03), (m + e, 2.52, 0.62), 0.05, 0.07, WHITE) for e in (-0.62, 0.62)], "painted", h.trim if r.random() < 0.5 else h.shut, small=False, cast=False)
            if fl > 0 and t in "wh" and r.random() < boxes:
                f.put("window_box", m, q[2] - 0.29, 0.0)
            elif fl == 0 and t in "w" and r.random() < 0.35 and open_(m):
                f.put(r.choice(["pot_herbs", "cat_bowl", "pot_herbs"]), m + r.uniform(-0.12, 0.12), q[2] + 0.01, 0.02, 0.0, 0.9)
        for i in range(int(L / 4.5) if h.seed % 3 != 1 else 0):   # old plaster lets go where the wall is wet: low, and at the corners
            x, y, w_ = r.uniform(0.6, L - 0.6), r.uniform(1.05, 1.9), r.uniform(0.5, 1.15)
            if open_(x) and all(x + w_ / 2 + 0.5 < q[1][0] or x - w_ / 2 - 0.5 > q[1][1] for q in H_ if q[2] == 0):
                bared(f, x, y, w_, w_ * r.uniform(0.5, 0.85), r)
        doors = [(q[1][0] - 0.2, q[1][1] + 0.7) for q in low if q[0] in "dpkDGbBO"] + [(q[1][0] - 0.1, q[1][1] + 0.1) for q in low if q[0] == "S"]; edges = [0.25] + [v for d_ in doors for v in d_] + [L - 0.25]; free = [(edges[i], edges[i + 1]) for i in range(0, len(edges), 2)]
        for a, b in free:
            x = a + r.uniform(0.0, 0.5)
            while x < b - 0.4:
                n = BY_WALLS[(k[0] * 7 + int(r.integers(0, 3))) % len(BY_WALLS)]; k[0] += 1
                if x + n[1] < b and open_(x + n[1] / 2, max(n[2], 0.5) + 0.35) and open_(x + 0.05, 0.9) and open_(x + n[1] - 0.05, 0.9) and r.random() < thick:
                    f.put(n[0], x + n[1] / 2, 0.0, n[2], r.uniform(-0.2, 0.2) if n[2] > 0 and n[1] < 1.2 else 0.0, r.uniform(0.92, 1.06) if n[1] < 1.2 else 1.0, None if n[3] is None else n[3][int(r.integers(len(n[3])))]); x += n[1] + r.uniform(0.05, 0.5)
                else:
                    x += 0.8
                x += 0.0 if r.random() < 0.45 else r.uniform(0.6, 2.6)
        if doors and open_(doors[0][1] + 0.2) and side == "front":
            m = f.p(doors[0][1] - 0.15, 1.35, 0.0); half = any(q[0] == "k" for q in low)
            if r.random() < 0.4 and not half and not any(q[0] == "letter_box_wall" and np.linalg.norm(A(q[1]) - m) < 3 for q in f.d.props):
                f.put("letter_box_wall", doors[0][1] - 0.15, 1.35, 0.0)


ON_ROOFS = [("pot_geranium", 0.35, None), ("chair_wood", 0.4, [TEALE, CORALLE, MUSTARD, CHALK, NAVY]), ("water_tank_low", 0.9, None), ("aerial_a", 0.4, None), ("pot_agave", 0.55, None), ("vent", 0.4, None), ("tomato_bed", 1.2, None), ("dish", 0.5, None), ("planter_wood", 0.85, ["#7fb0a6", "#c98a6a", "#e8dcc2"]), ("solar_panel", 0.9, None), ("pot_fern", 0.65, None), ("crate_stack", 0.55, None), ("barrel", 0.45, None), ("skylight", 1.0, None), ("pot_herbs", 0.3, None), ("aerial_b", 0.4, None), ("stool", 0.3, None), ("pot_lemon", 0.65, None), ("bucket", 0.25, None), ("gas_bottle", 0.25, ["#c96a4a", "#7f9fb0"]), ("water_tank", 0.9, None), ("planter_stone", 0.95, None), ("deck_chair", 0.7, None), ("pot_empty", 0.3, ["#ffffff", "#9fc3c0", "#f0ddc0"]), ("table_wood", 0.9, None), ("parasol_shut", 0.35, [CORALLE, TEALE, MUSTARD])]


def rooftops(d):
    """Nobody has a garden up here, so everybody has a roof. Nothing in the way of those who run."""
    ways = [(A(a[:3], float), A(b[:3], float)) for L in RUNS for a, b in zip(L[:-1], L[1:])]; there = [(A(q[1]), 0.8) for q in d.props]; n = 0; o = At(d, 0, 0, 0)

    def free(x, y, z, r):
        p = A([x, y, z], float)
        for a, b in ways:
            v = b - a; t = min(1.0, max(0.0, float((p - a) @ v) / max(float(v @ v), 1e-6))); q = a + v * t
            if abs(q[1] - y) < 4.0 and math.hypot(q[0] - x, q[2] - z) < r + 1.0:
                return False
        return all(abs(q[1] - y) > 1.6 or math.hypot(q[0] - x, q[2] - z) > r + s + 0.25 for q, s in there)
    for h in HOUSES:
        if h.roof != "flat" or not hasattr(h, "box"):
            continue
        x0, x1, z0, z1, y = h.box; y += h.H; r = np.random.default_rng(h.seed * 17 + 3); m = int((x1 - x0) * (z1 - z0) / 13)
        for i in range(m * 3):
            nm, rad, tints = ON_ROOFS[(n * 5 + h.seed) % len(ON_ROOFS)]; x, z = r.uniform(x0 + 0.5 + rad, x1 - 0.5 - rad), r.uniform(z0 + 0.5 + rad, z1 - 0.5 - rad)
            if m > 0 and free(x, y, z, rad):
                d.put(nm, (x, y, z), r.uniform(0, TAU) if rad < 0.6 else (0, math.pi / 2, math.pi)[int(r.integers(3))] + r.normal(0, 0.06), r.uniform(0.92, 1.05), None if tints is None else tints[int(r.integers(len(tints)))]); there.append((A([x, y, z]), rad)); m -= 1; n += 1
        for k in range(8 if (x1 - x0) * (z1 - z0) > 60 and h.seed % 3 else 0):   # somebody's washing
            L = min(5.6, (x1 - x0) - 2.4); x, z = r.uniform(x0 + 1.0, x1 - 1.0 - L), r.uniform(z0 + 1.2, z1 - 1.2)
            if all(free(x + L * t, y, z, 0.3) for t in (0, 0.25, 0.5, 0.75, 1)):
                laundry(d, (x, y + 1.95, z), (x + L, y + 1.95, z), h.seed + 50, 0.22, 0.85); [o.add(pole((x + e, y - 0.1, z), (x + e, y + 2.05, z), 0.035, WHITE, sides=6), "timber", "#bfa27c", along=(0, 1, 0), small=False) for e in (0, L)]; there += [(A([x + L * t, y, z]), 0.5) for t in (0, 0.33, 0.66, 1)]; break


def figs(d):
    """Between the stairs at x 126 and 130 the street is as wide as a square. So somebody planted a tree in it, in 1890."""
    o = At(d, 0, 0, 0); p = d.put; x, z = 125.2, -116.4; p("tree_ring", (x, Y1, z), 0.3, 1.15); tree(o, x, Y1, z, 7.6, 3.5, 27, trunk=0.32, dense=20); [d.spot(f"tg-fikon-{i}", "sit", (x + 0.9 * math.sin(q), Y1 + 0.5, z + 0.9 * math.cos(q)), q) for i, q in enumerate((-2.6, -0.4, 1.3))]
    p("market_stall", (133.2, Y1, -116.6), -math.pi / 2); p("crate_lemons", (133.1, Y1 + 0.85, -117.1), -1.5); p("crate_greens", (133.1, Y1 + 0.85, -116.2), -1.6); p("basket_fruit", (132.6, Y1, -114.8), 0.3); d.spot("tg-stand", "sell", (134.3, Y1, -116.6), -math.pi / 2, "lemons"); d.spot("tg-stand-kund", "stand", (131.8, Y1, -117.3), 1.4); p("moped", (122.9, Y1, -119.6), 0.5, 1.0, "#d9685a"); p("bench", (127.6, Y1, -112.0), 0.0, 1.0, "#c9dfd4"); d.spot("tg-bank-fikon", "sit", (127.2, Y1 + 0.45, -112.0), 0.0)


def bowl(d):
    """What lies in a pool nobody has filled since 1986: a line where the water stood, leaves, a crack with a garden in it, someone's ring."""
    o = At(d, 0, 0, 0); p = d.put; R = d.hotel_rim; m = R.mean(0); n = len(R); floor_ = lambda x, z, up=0.008: (float(x), Y3 + 0.5 - float(d.bowl.far(A([[x, Y3 + 0.5, z]]), A([[0.0, -1.0, 0.0]]))[0]) + up, float(z))
    # tiles in blue where the water used to end, and the mark it left
    for y0, y1, inn, col, layer in ((-0.20, -0.02, 0.006, "#4f93bd", "azulejo"), (-0.235, -0.205, 0.008, "#8f8a68", "plaster")):
        I = R + unit(m - R) * inn; P = [(q[0], Y3 + yy, q[1]) for yy in (y0, y1) for q in I]; N = [(*(unit(m - q)[0:1]), 0, unit(m - q)[1]) for _ in (0, 1) for q in I]; T = [t for i in range(n) for t in ((i, (i + 1) % n, n + (i + 1) % n), (i, n + (i + 1) % n, n + i))]; d.add(Geo(P, T, N, WHITE), layer, col, longest=99.0, small=False, both=True, cast=False)
    # depth, for those who can read
    flat_ = lambda g, x, z, yaw=0.0: g.xf(kit.RY(yaw) @ kit.RX(-math.pi / 2), (x, Y3 + 0.012, z))
    for s, x, z, yaw in (("3,2 M", -13.6, -178.75, 0.45), ("1,0 M", -27.0, -178.9, -0.35), ("3,2 M", -11.9, -187.6, 2.5)):
        o.add(flat_(words(s, 0.36, 0.004, 1), x, z, yaw), "painted", "#3f7f9c", small=False, cast=False)
    # the plug that is not there
    x, z = -14.9, -183.6; g = lathe([(0.0, 0.0), (0.30, 0.0), (0.34, 0.012), (0.38, 0.0)], 18, WHITE); o.add(g.at(*floor_(x, z)), "metal", "#5d6668", small=False, cast=False); o.add([band((x - 0.24, floor_(x, z)[1] + 0.012, z + e), (x + 0.24, floor_(x, z)[1] + 0.012, z + e), 0.03, 0.004, out=(0, 1, 0), caps=False) for e in (-0.15, -0.05, 0.05, 0.15)], "metal", "#20262a", small=True, cast=False)
    # cracks, and what lives in them; the black lines somebody's small wheels left
    r = np.random.default_rng(86)
    def ribbon(pts, w, col, up):
        pts = A(pts, float); t = np.gradient(pts, axis=0); s = unit(np.stack([-t[:, 1], t[:, 0]], 1)) * w / 2; Q = [floor_(*(q + e * v), up) for q, v in zip(pts, s) for e in (-1, 1)]; o.add(Geo(Q, [k for i in range(len(pts) - 1) for k in ((2 * i, 2 * i + 1, 2 * i + 3), (2 * i, 2 * i + 3, 2 * i + 2))], (0, 1, 0), WHITE), "plaster", col, small=False, cast=False, both=True, longest=99.0)
    for a, b, sd in (((-25.6, -181.2), (-19.4, -185.6), 1), ((-22.0, -183.4), (-20.6, -180.6), 2), ((-17.6, -185.9), (-15.6, -182.0), 3)):
        k = np.linspace(0, 1, 12)[:, None]; q = A(a) + (A(b) - A(a)) * k + r.normal(0, 0.10, (12, 2)); ribbon(q, 0.03, "#4d5a55", 0.010)
        for i in (2, 5, 8):
            spray(o, ("grass_a", "flowers_a", "grass_b")[(i + sd) % 3], *floor_(*q[i], 0.0), r.uniform(0, TAU), r.uniform(0.35, 0.6), pin="foot", cells=(2, 2))
    for cx, cz, rr, a0, a1 in ((-19.6, -183.4, 1.7, 0.4, 3.4), (-18.2, -183.9, 1.35, 3.0, 6.2), (-21.4, -183.2, 1.2, -1.2, 1.9)):
        k = np.linspace(a0, a1, 18); ribbon(np.stack([cx + np.cos(k) * rr * 1.5, cz + np.sin(k) * rr], 1), 0.035, "#8a989b", 0.009)
    # leaves that the wind has swept to where it is deepest
    P = A([floor_(x, z, 0.012 + 0.05 * math.exp(-((x + 14.6) ** 2 + (z + 185.0) ** 2) / 0.3) * q) for x, z, q in zip(np.concatenate([-14.6 + r.normal(0, 0.42, 110), -17.5 + r.normal(0, 2.6, 40)]), np.concatenate([-185.0 + r.normal(0, 0.3, 110), -183.6 + r.normal(0, 1.0, 40)]), r.uniform(0, 1, 150)) if ((x + 20) / 7.0) ** 2 + ((z + 183.5) / 3.3) ** 2 < 1]); leaves(o, P, np.tile([0, 1.0, 0], (len(P), 1)), 0.17, ["#d9a35a", "#b9793f", "#c98f4a", "#a89a58", "#8f6a3c"], 5, 0.0, 0.6)
    # somebody still comes here to swim
    p("deck_chair_sun", floor_(-25.3, -185.0, 0.0), 0.7); p("cool_box", floor_(-24.5, -185.4, 0.0), 0.4, 0.9, CORALLE); d.spot("sg-bad-g", "lie", floor_(-25.3, -185.0, 0.45), 0.7); g = torus(0.36, 0.125, WHITE, n=24, k=9); t = np.arctan2(g.p[:, 1], g.p[:, 0]); g.c = np.where((np.floor(t / (TAU / 8)) % 2 == 0)[:, None], lin("#e7785c"), lin("#fbf3e2")); o.add(g.xf(kit.RX(math.pi / 2 - 0.05), floor_(-22.9, -185.1, 0.125)), "plaster", None, gloss=0.4, small=False)
    sign(d, "sign_entaget", "EN I TAGET", (TX + 1.2, FLOOR + 0.46, TZ + 4.045), math.pi, 0.8, 0.3, "#f6f3ea", "#c23c2c")


def wires(d):
    """Somebody led the electricity through the town in 1958 and has not been back."""
    o = At(d, 0, 0, 0); g = []
    for a, b, s_ in (((-20.0, Y1 + 6.4, -127.0), (-8.0, Y1 + 5.6, -121.4), 0.5), ((-8.0, Y1 + 5.6, -121.4), (9.0, Y1 + 7.9, -121.8), 0.8), ((9.0, Y1 + 7.9, -121.8), (27.0, Y1 + 4.0, -127.7), 0.9), ((27.0, Y1 + 4.0, -127.7), (49.0, Y1 + 5.4, -121.0), 1.0), ((49.0, Y1 + 5.4, -121.0), (56.0, Y1 + 6.4, -128.4), 0.4), ((75.0, Y1 + 6.4, -127.0), (87.0, Y1 + 3.4, -118.8), 0.6), ((114.0, Y1 + 5.6, -121.2), (118.0, Y1 + 6.4, -127.6), 0.35), ((118.0, Y1 + 6.4, -127.6), (134.0, Y1 + 6.6, -126.8), 0.8), ((138.0, Y1 + 5.2, -120.8), (165.0, Y1 + 6.4, -127.4), 1.2),
                     ((22.6, Y2 + 6.9, -160.4), (41.0, Y2 + 5.8, -157.0), 0.9), ((41.0, Y2 + 5.8, -157.0), (49.0, Y2 + 2.6, -153.2), 0.4), ((53.0, Y2 + 6.1, -156.6), (68.0, Y2 + 5.8, -157.0), 0.7), ((68.0, Y2 + 5.8, -157.0), (79.0, Y2 + 5.2, -153.4), 0.5), ((101.0, Y2 + 7.4, -157.2), (116.0, Y2 + 2.8, -153.2), 0.8), ((112.0, Y2 + 7.2, -156.6), (130.0, Y2 + 6.6, -157.2), 0.9), ((130.0, Y2 + 6.6, -157.2), (146.0, Y2 + 5.1, -153.2), 0.8),
                     ((22.0, Y3 + 2.6, -185.8), (52.0, Y3 + 5.2, -182.4), 1.6), ((66.0, Y3 + 5.2, -183.0), (66.0, Y3 + 5.6, -189.4), 0.3), ((72.0, Y3 + 5.6, -190.0), (85.0, Y3 + 5.2, -182.6), 0.8), ((85.0, Y3 + 5.2, -182.6), (99.0, Y3 + 2.7, -181.6), 0.7), ((99.0, Y3 + 2.7, -181.6), (124.0, Y3 + 3.4, -185.0), 1.3)):
        g.append(rope(sag(a, b, s_, 9), 0.012, WHITE, 4)); g += [beam((p[0], p[1] - 0.12, p[2]), (p[0], p[1] + 0.12, p[2]), 0.06, 0.05, WHITE) for p in (a, b)]
    o.add([join(g)], "metal", "#30363a", small=False, cast=False)


CLOTHES = ["#f7f3ea", "#d9604a", "#e9c25a", "#5f9ab5", "#f2ece0", "#7fb39a", "#b9d3df", "#f7f3ea", "#c98a9d"]


def laundry(d, a, b, seed=1, drop=0.35, fill=0.8):
    """A line from wall to wall, and what they wore last week."""
    r = np.random.default_rng(abs(int(seed))); a, b = A(a, float), A(b, float); L = np.linalg.norm(b - a); t = (b - a) / L; side = unit(np.cross(t, (0, 1, 0))); o = At(d, 0, 0, 0); k = 12; line = sag(a, b, drop, k); o.add(rope(line, 0.007, WHITE, 4), "rope", small=False); at = lambda q: a + t * q - A([0, drop * 4 * (q / L) * (1 - q / L), 0]); x = 0.35; i = 0
    while x < L - 0.6:
        w = r.choice([0.42, 0.55, 0.95, 1.3]); h = {0.42: 0.35, 0.55: 0.7, 0.95: 1.15, 1.3: 1.5}[w] * r.uniform(0.9, 1.1)
        if x + w > L - 0.3:
            break
        if r.random() < fill:
            c = CLOTHES[(i * 3 + seed) % len(CLOTHES)]; U = np.linspace(0, 1, 5); V = np.linspace(0, 1, 4); P = [[at(x + w * u) + A([0, -h * v, 0]) + side * (0.045 * math.sin(u * 7 + i) * (0.3 + v) + 0.05 * v * math.sin(i * 2.1)) for u in U] for v in V]
            if w == 0.55:   # a shirt has arms
                o.add([sheet([[at(x + w * (0.5 + sg * (0.28 + 0.30 * u))) + A([0, -0.05 - 0.17 * v - 0.32 * u, 0]) + side * 0.03 for u in (0, 1)] for v in (0, 1)], WHITE) for sg in (-1, 1)], "cloth", c, both=True, sway=0.5, small=False); P = [[at(x + w * (0.2 + 0.6 * u)) + A([0, -h * v, 0]) + side * 0.04 * math.sin(u * 6 + v * 2 + i) for u in U] for v in V]
            o.add(sheet(P, WHITE), "cloth", c, both=True, sway=np.repeat(V, 5) * 0.8, small=False)
        x += w + r.uniform(0.08, 0.3); i += 1


def tree(o, x, y, z, high=6.5, r=2.6, seed=1, cols=None, bloom=None, trunk=0.24, dense=21, lean=0.0):
    """A shade tree somebody's grandfather planted: a bent trunk, limbs, and a wide crown."""
    h = np.random.default_rng(abs(int(seed))); top = high - r * 0.9; t = np.linspace(0, 1, 8); base = np.stack([x + lean * t ** 1.5 * high * 0.3 + 0.12 * np.sin(t * 5 + seed), y - 0.3 + t * (top + 0.3), z + 0.10 * np.sin(t * 4 + seed * 2)], 1); o.add(sweep(base, tube_profile(trunk, 11), WHITE, scale=np.interp(t, [0, 0.1, 0.3, 1], [1.65, 1.15, 1.0, 0.72])), "bark", "#c2ab92", along=(0, 1, 0), small=False); o.block(x - trunk * 0.8, x + trunk * 0.8, y - 0.3, y + top * 0.95, z - trunk * 0.8, z + trunk * 0.8, "wood"); c = base[-1]; P = []; N = []
    for k in range(7):
        a = k * TAU / 7 + seed; e = 0.35 + 0.4 * (k % 3); tip = c + A([math.cos(a) * r * 0.72, r * e * 0.75, math.sin(a) * r * 0.72]) if k < 6 else c + [0, r * 0.95, 0]; m = (c + tip) / 2 + h.normal(0, 0.14, 3) + [0, -0.12 * r, 0]; o.add(sweep([c - [0, 0.15, 0], c * 0.6 + m * 0.4, m, tip], tube_profile(trunk * 0.5, 7), WHITE, scale=[1.1, 0.8, 0.6, 0.22]), "bark", "#c2ab92", along=tip - c, small=False); q, v = cloud(h, tip, r * h.uniform(0.46, 0.6), int(dense * r * r / 7), (1.15, 0.75, 1.15), 0.3); P.append(q); N.append(v)
    P, N = np.concatenate(P), np.concatenate(N); n = SPRAY[bloom] if bloom else None
    for i in range(len(P)):
        k = i % len(GREENS); v = N[i]; yw = math.atan2(v[0], v[2]); fl = bloom and i % 5 < 3; spray(o, n[0] if fl else ("leaves_a", "leaves_b")[i % 2], *P[i], yw + h.normal(0, 0.3), h.uniform(0.95, 1.4), n[1] if fl else (cols or GREENS)[k], lean=math.asin(max(-1.0, min(1.0, v[1] * 0.7))) + h.normal(0, 0.2), turn=h.uniform(0, TAU), bow=0.2, cells=(2, 2), cast=i % 2 == 0)


def furniture(d, B):
    """Streets with nobody in them should still look as if everybody had just gone in."""
    p = d.put; L = lambda x, y, z, power=1.8: d.put("lamp_post", (x, y, z), 0.3 * math.sin(x)).lamp((x, y + 3.2, z), power=power)
    for x, z in ((-23.6, -123.0), (17.9, -120.0), (35.2, -122.6), (57.4, -119.0), (80.6, -118.4), (95.6, -125.2), (108.6, -125.2), (125.0, -121.0), (146.4, -121.4), (154.6, -115.0), (174.6, -124.8), (-41.0, -122.6)):
        L(x, Y1, z)
    for x, z in ((-24.0, -151.0), (-12.0, -153.0), (24.6, -153.6), (35.6, -158.4), (57.6, -150.6), (70.4, -151.0), (88.4, -149.2), (103.6, -153.7), (122.6, -154.6), (137.2, -158.6), (157.0, -155.0), (172.0, -155.4)):
        L(x, Y2, z)
    for x, z in ((-1.8, -183.0), (10.6, -183.6), (35.4, -184.4), (56.4, -186.6), (73.2, -183.6), (92.8, -184.4), (105.4, -187.6), (117.0, -183.8), (147.6, -183.0), (158.0, -186.6), (172.0, -186.8)):
        L(x, Y3, z)
    # Trappgränd: a round bench and a tree where Taken ends, lemon trees in the square by the wash house, tables at the head of the grand stair
    o = At(d, 0, 0, 0); p("tree_ring", (150, Y1, -123.4)); tree(o, 150, Y1, -123.4, 7.4, 3.0, 3, bloom="violet"); p("fountain", (102, Y1, -118.5)); d.lamp((102, Y1 + 0.9, -118.5), col="#bfe6ff", power=0.7, size=0.2)
    for i, (x, z) in enumerate(((15.6, -122.4), (19.4, -122.6), (15.8, -126.4), (15.9, -130.2))):
        citrus(o, x, Y1, z, 2.3 + 0.2 * (i % 2), 0.78, 20 + i, tub=True)
    p("bench", (17.8, Y1, -132.8), 0.0, 1.0, "#c9dfd4"); p("table_cafe", (24.4, Y1, -122.6)); p("chair_bistro", (23.6, Y1, -122.6), math.pi / 2, tint=TEALE); p("chair_bistro", (25.2, Y1, -122.9), -1.4, tint=MUSTARD); p("cups", (24.4, Y1 + 0.74, -122.6), 0.4)
    for x, z, t in ((61.0, -114.6, CORALLE), (66.0, -116.4, None), (70.6, -114.4, "#5c9aa8")):   # where the view is
        p("table_cafe", (x, Y1, z)); p("parasol_open", (x, Y1, z), 0.4 * x, 1.0, t) if t else p("parasol_open_sea", (x, Y1, z), 0.7); p("chair_bistro", (x - 0.85, Y1, z + 0.1), math.pi / 2, tint=CHALK); p("chair_bistro", (x + 0.8, Y1, z - 0.2), -math.pi / 2 + 0.3, tint=CHALK); p("chair_bistro", (x + 0.1, Y1, z - 0.9), 0.1, tint=CHALK); p("cups", (x, Y1 + 0.74, z), x)
        d.spot(f"tg-kafe-{int(x)}-a", "sit", (x - 0.85, Y1 + 0.45, z + 0.1), math.pi / 2); d.spot(f"tg-kafe-{int(x)}-b", "eat", (x + 0.8, Y1 + 0.45, z - 0.2), -math.pi / 2 + 0.3)
    p("blackboard", (72.6, Y1, -118.6), 0.5); p("planter_stone", (57.6, Y1, -113.4), math.pi / 2); p("planter_stone", (74.4, Y1, -113.4), math.pi / 2)
    for x, z, y in ((-6.0, -111.4, 0), (17.4, -111.3, 0), (90.0, -111.3, 0), (126.0, -111.3, 0), (161.0, -111.3, 0), (34.6, -111.3, 0)):
        z -= 1.05; p("bench", (x, Y1, z), 0.0, 1.0, ["#d9c7a4", "#c9dfd4", "#e3b9a4"][int(abs(x)) % 3]); d.spot(f"tg-bank-{int(x)}", "sit", (x - 0.4, Y1 + 0.45, z), 0.0)
    p("water_pump", (34.6, Y1, -130.6), -0.6); p("fountain_wall", (-15.7, Y1, -132.7)); p("bicycle_lean", (47.9, Y1, -132.66)); p("handcart", (35.0, Y1, -127.9), 0.5); p("crate_oranges", (35.2, Y1 + 0.6, -127.5), 0.5); p("moped", (140.9, Y1, -125.4), 1.2, 1.0, "#8fc1b5"); p("signpost", (-43.4, Y1, -118.2), 0.0)
    p("crate_big", (111.6, Y1, -130.0), 0.12); p("crate_stack", (111.5, Y1, -131.3), 0.3); p("barrel", (111.0, Y1, -129.1)); p("barrel", (156.0, Y1, -124.0), 0.7); p("barrel_flowers", (157.0, Y1, -124.6)); p("planter_wood", (172.0, Y1, -128.0), 0.0, 1.0, "#6f9f97"); p("tomato_bed", (180.0, Y1, -116.0), 0.2); p("tomato_bed", (180.4, Y1, -118.2), 0.1); p("tomato_bed", (177.6, Y1, -117.0), 0.3); p("scarecrow", (179.0, Y1, -120.4), 0.4); p("watering_can", (176.6, Y1, -115.4), 0.9); p("bench_wood", (182.4, Y1, -122.4), -0.8)
    # washing over the lanes
    for (a, b, sd) in (((-9.6, Y1 + 5.1, -121.45), (-9.2, Y1 + 5.3, -125.75), 1), ((9.2, Y1 + 5.4, -121.85), (9.8, Y1 + 5.0, -126.55), 2), ((-6.8, Y1 + 4.7, -121.45), (-6.6, Y1 + 4.9, -125.75), 5), ((141.6, Y1 + 4.6, -120.85), (141.0, Y1 + 5.0, -126.75), 3), ((143.6, Y1 + 4.9, -120.85), (143.0, Y1 + 4.7, -126.75), 7), ((49.0, Y2 + 2.75, -153.25), (49.6, Y2 + 5.0, -156.55), 4), ((79.0, Y2 + 4.7, -153.45), (79.8, Y2 + 4.9, -156.35), 6), ((116.0, Y2 + 2.8, -153.25), (115.0, Y2 + 5.3, -156.55), 8), ((64.6, Y3 + 4.6, -183.05), (64.9, Y3 + 4.9, -189.35), 9)):
        laundry(d, a, b, sd, 0.28)
    p("lamp_string_6", (117.0, Y1 + 5.0, -124.4), math.pi / 2, 1.05); p("bunting_6", (161.6, Y1 + 3.6, -124.2), math.pi / 2, 1.05); p("lamp_string_10", (66.0, Y1 + 3.6, -118.6), 0.0, 1.0); [d.lamp((x, Y1 + 2.9, -118.6), power=0.8, size=0.12) for x in (62.6, 66.0, 69.4)]
    for x in (61.0, 71.0):
        o.add(pole((x, Y1 - 0.2, -118.6), (x, Y1 + 3.65, -118.6), 0.05, WHITE, sides=7), "timber", "#bfa27c", along=(0, 1, 0)); d.block(x - 0.06, x + 0.06, Y1, Y1 + 3.6, -118.66, -118.54, "wood", SMOOTH)
    # Klockgatan: the square in front of the hotel, the little one where the climb begins
    for i, (x, z) in enumerate(((-2.0, -149.6), (6.5, -149.4), (14.5, -149.6), (21.6, -149.4))):
        citrus(o, x, Y2, z, 2.6, 0.85, 40 + i, tub=True, fruit="#f2902c")
    for x, y_ in ((4.3, 0), (10.4, 0), (16.6, 0)):
        p("bench", (x, Y2, -148.4), 0.0, 1.0, "#d9c7a4"); d.spot(f"kg-bank-{int(x)}", "sit", (x + 0.4, Y2 + 0.45, -148.4), 0.0)
    p("moped_flak", (-14.6, Y2, -159.2), 1.7, 1.0, "#d9a94a"); p("crate_bottles", (-14.9, Y2 + 0.62, -159.1), 0.2); p("bicycle", (25.4, Y2, -157.4), 2.0, 1.0, CORALLE); p("bin", (36.2, Y2, -157.6)); p("handcart", (33.6, Y2, -152.0), 2.6); p("crate_big", (27.4, Y2, -160.4), 0.1); p("crate_long", (29.2, Y2, -160.5), 0.0); p("barrel", (34.4, Y2, -160.4)); p("tree_ring", (60.2, Y2, -157.8)); tree(o, 60.2, Y2, -157.8, 6.8, 2.5, 8, bloom="red")
    p("letter_box_wall", (43.85, Y2 + 1.35, -156.98)); p("dummy", (52.6, Y2, -156.2), 0.2); p("chair_wood", (58.4, Y2, -156.0), 0.6, tint=MUSTARD); p("cat_bowl", (56.5, Y2, -156.35)); p("pot_stack", (96.8, Y2, -141.9 - 4.6), 0.4)
    p("vending_machine", (104.7, Y2, -162.2), 0.0, 1.0, CORALLE); d.lamp((104.7, Y2 + 1.2, -161.6), col="#ffb0a0", power=0.6, size=0.15); p("bin_ash", (91.4, Y2, -162.1), 0.4); p("gas_bottle", (90.0, Y2, -162.4))
    # on the roofs: tanks, chairs, washing, a loft for pigeons, a garden nobody sees from below
    p("water_tank", (41.6, Y1 + 6.8, -130.4), 0.2); p("aerial_a", (38.0, Y1 + 6.8, -129.0), 0.4); p("chair_wood", (44.4, Y1 + 6.8, -128.9), 0.2, tint=NAVY); p("table_wood", (56.0, Y1 + 6.8, -131.0), 0.1); [p("chair_wood", (56.0 + dx, Y1 + 6.8, -131.0 + dz), yw, tint=t) for dx, dz, yw, t in ((-0.4, 0.75, math.pi, TEALE), (0.45, 0.72, math.pi - 0.3, CHALK), (0.0, -0.75, 0.1, CORALLE))]; p("fruit_bowl", (56.1, Y1 + 7.54, -131.0)); p("roof_hatch", (60.4, Y1 + 6.8, -142.6), 0.0)
    laundry(d, (50.2, Y1 + 8.6, -136.5), (57.8, Y1 + 8.6, -136.8), 12, 0.3); [o.add(pole((x, Y1 + 6.7, z), (x, Y1 + 8.7, z), 0.035, WHITE, sides=6), "timber", "#bfa27c", along=(0, 1, 0), small=False) for x, z in ((50.2, -136.5), (57.8, -136.8))]
    p("chimney_a", (-26.4, Y1 + 6.8, -136.0)); p("solar_panel", (-22.0, Y1 + 6.8, -133.6)); p("solar_panel", (-20.8, Y1 + 6.8, -133.7)); p("deck_chair_sea", (-8.4, Y1 + 6.8, -128.6), 0.3); p("deck_chair", (-6.8, Y1 + 6.8, -128.4), -0.2); p("cool_box", (-7.6, Y1 + 6.8, -128.9), 0.4, tint=CORALLE); p("chimney_b", (-13.0, Y1 + 6.8, -140.0)); p("pigeon_loft", (118.0, Y1 + 6.8, -139.4), 0.0, 1.0, "#cfe0dc"); p("aerial_b", (114.0, Y1 + 6.8, -130.0), 0.7); p("dish", (121.8, Y1 + 6.8, -129.6), -0.5); p("chimney_a", (166.8, Y1 + 6.8, -140.2), math.pi / 2); laundry(d, (160.4, Y1 + 8.5, -132.5), (168.6, Y1 + 8.6, -132.9), 14, 0.3); [o.add(pole((x, Y1 + 6.7, z), (x, Y1 + 8.7, z), 0.035, WHITE, sides=6), "timber", "#bfa27c", along=(0, 1, 0), small=False) for x, z in ((160.4, -132.5), (168.6, -132.9))]
    p("water_tank_low", (24.0, Y1 + 3.1, -114.0), 0.1); p("deck_chair_sun", (29.4, Y1 + 3.1, -116.4), 0.1); p("parasol_shut", (30.4, Y1 + 3.1, -117.6), tint=CORALLE); p("pot_herbs", (26.4, Y1 + 3.48, -112.95)); p("vent", (90.6, Y1 + 3.0, -117.6)); p("skylight", (86.0, Y1 + 3.0, -115.8)); p("chimney_c", (-7.4, Y1 + 5.9, -120.4)); p("aerial_a", (-14.0, Y1 + 5.9, -114.2), 1.0); p("chair_wicker", (-9.6, Y1 + 5.9, -114.4), 0.1); p("guitar", (-10.6, Y1 + 5.9, -114.2), 0.3); p("chimney_b", (120.6, Y1 + 6.0, -119.6)); p("telescope_tripod", (115.0, Y1 + 6.0, -114.2), 0.1); p("stool", (115.9, Y1 + 6.0, -115.0))
    p("chimney_a", (38.4, Y2 + 6.15, -159.6), math.pi / 2); p("vent", (39.0, Y2 + 6.15, -171.8)); p("chimney_b", (54.6, Y2 + 6.45, -159.4)); p("roof_hatch", (50.4, Y2 + 6.45, -158.2)); p("aerial_b", (56.2, Y2 + 6.45, -158.0), 0.4); p("chimney_c", (65.2, Y2 + 6.15, -159.2)); p("skylight", (67.0, Y2 + 6.15, -162.6)); p("table_cafe", (84.0, Y2 + 7.6, -159.6)); p("parasol_open_coral", (84.0, Y2 + 7.6, -159.6), 0.5); p("chair_wicker", (83.0, Y2 + 7.6, -159.4), 1.3); p("chair_wicker", (85.1, Y2 + 7.6, -159.9), -1.7); p("bottles", (84.0, Y2 + 8.34, -159.6)); p("water_tank", (115.0, Y2 + 7.6, -170.4), 0.3); p("aerial_a", (108.0, Y2 + 7.6, -158.4), 0.2); p("pot_agave", (107.0, Y2 + 7.6, -171.6)); p("pot_palm", (109.6, Y2 + 7.6, -172.0)); p("chimney_b", (61.0, Y3 + 5.45, -175.2)); p("dish", (59.0, Y3 + 5.45, -181.8), 0.3); p("chimney_a", (70.6, Y3 + 5.9, -196.8)); p("vent", (61.4, Y3 + 5.9, -191.0)); p("chimney_c", (50.4, Y3 + 5.5, -181.2)); p("cat_bowl", (53.4, Y3 + 5.5, -176.0))
    # Skolgatan
    p("bench", (47.0, Y3, -190.6), 0.0, 1.0, "#c9dfd4"); d.spot("sg-bank", "sit", (47.4, Y3 + 0.45, -190.6), 0.0); p("bus_stop", (24.2, Y3, -180.0), 0.4); p("letter_box", (24.4, Y3, -186.6), 0.0, 1.0, CORALLE); p("sofa", (57.0, Y3, -190.8), 0.25, 1.0, "#b7614d"); d.spot("sg-soffa", "sit", (56.8, Y3 + 0.42, -190.6), 0.25)
    p("ruin_drum_a", (103.4, Y3, -189.0), 0.3); p("ruin_block_b", (105.0, Y3, -190.8), 0.5); p("trail_sign", (4.4 + 4.4, Y3, -191.6), 0.2); p("signpost", (116.2, Y3, -188.4), 0.3)
    # the ledge
    for x, z, h_ in ((64.4, -206.0, 7.4), (64.8, -210.6, 6.6), (64.2, -215.4, 7.9), (105.4, -206.4, 7.0), (105.8, -211.4, 7.8), (105.2, -216.0, 6.4), (96.0, -219.6, 7.2), (74.6, -219.8, 6.9)):
        cypress(o, x, Y4, z, h_, 0.66, int(x * 3 - z))
    p("bench_stone", (97.0, Y4, -204.2), 0.0); p("bench_stone", (72.0, Y4, -204.4), 0.0); d.spot("av-bank-a", "sit", (97.2, Y4 + 0.45, -204.2), 0.0); d.spot("av-bank-b", "sit", (71.8, Y4 + 0.45, -204.4), 0.0); p("telescope", (90.6, Y4, -203.0), 0.0); p("stone_lantern", (93.0, Y4, -203.4)); d.lamp((93.0, Y4 + 0.95, -203.4), power=0.9); p("stone_lantern", (79.0, Y4, -203.4)); d.lamp((79.0, Y4 + 0.95, -203.4), power=0.9); L(100.0, Y4, -208.6); p("handcart", (75.2, Y4, -212.4), 1.2)


# ======================================================================
# the ways one runs up here
# ======================================================================
def coins_on(line, every=3.3, high=0.95):
    """Along a line, closer where he flies: an arc over each leap, a row under each wire, none inside a wall."""
    out = []; left = 1.6
    for a, b in zip(line[:-1], line[1:]):
        p, q = A(a[:3], float), A(b[:3], float); do = a[3] if len(a) > 3 else ""; L = np.linalg.norm(q - p); flat_ = np.linalg.norm((q - p)[[0, 2]])
        if do in ("jump", "far", "wall", "dive"):
            n = max(2, int(round(L / 1.5))); T = (np.arange(n) + 0.5) / n; hump = 0.75 if do != "wall" else 0.45
            out += [tuple(p + (q - p) * t + [0, high + hump * 4 * t * (1 - t), 0]) for t in T]; left = 1.6; continue
        if do == "climb" or (q[1] - p[1] > 1.6 and flat_ < 2.6):
            out.append(tuple(q + [0, high, 0])); left = every; continue
        if do == "zip":
            continue
        s_ = left
        while s_ < L - 0.3:
            out.append(tuple(p + (q - p) * s_ / L + [0, high, 0])); s_ += every
        left = max(0.6, s_ - L)
    return out


def ring(at, r=1.7):
    return (at[0], at[1] + 0.9, at[2], r)


def on_the_roofs(d):
    """What makes a way of the roofs between Klockgatan and the ledge: a plank, a hut, a hoist, an arm to lift with."""
    o = At(d, 0, 0, 0)
    # a plank from the blue house: somebody else has thought of this before
    y = Y2 + 6.15; o.add([beam((43.6, y + 0.03, -161.5 + q), (46.0, y + 0.03, -161.5 + q), 0.2, 0.06, WHITE, ch=0.008, segs=2) for q in (-0.105, 0.105)], "planks", "#8fd0c6", along=(1, 0, 0), small=False); o.add([beam((x, y - 0.01, -161.74), (x, y - 0.01, -161.26), 0.09, 0.05, WHITE) for x in (43.9, 45.8)], "timber", "#c9a678", small=True); d.block(43.6, 46.0, y - 0.02, y + 0.06, -161.71, -161.29, "wood"); d.put("sacks", (43.7, y, -162.6), 0.3, 0.8)
    # the hut on the ochre roof: a bed, a radio, no address
    x0, x1, z0, z1, y0 = 68.6, 72.4, -174.0, -169.4, Y2 + 6.15; h = House(At(d, (x0 + x1) / 2, y0, z1), x1 - x0, z1 - z0, [2.5], front=("k n",), left=("w .",), right=("w",), wall=CLAY, trim=CHALK, shut=TEALE, roof="flat", parapet=0.0, plinth=None, down=0.0, seed=62, lit=0.9, course=False, deck="tin", dtint="#cfe0dc"); d.put("chair_wood", (69.0, y0, -168.6), 0.4, tint=CORALLE); d.put("pot_herbs", (71.6, y0, -169.2)); d.put("radio", (68.95, y0 + 0.45, -168.62), 0.4); d.put("cat_bowl", (71.9, y0, -168.7)); d.spot("kg-takradio", "radio", (69.0, y0 + 0.45, -168.6), 0.4)
    # the platform on the tall house's gable, where the piano went in
    y = 27.0; x0, x1, z0, z1 = 68.0, 69.35, -178.2, -175.5; o.add([beam((x0 + (x1 - x0) * (k + 0.5) / 5, y - 0.03, z0), (x0 + (x1 - x0) * (k + 0.5) / 5, y - 0.03, z1), (x1 - x0) / 5 - 0.012, 0.06, WHITE, ch=0.008, segs=2) for k in range(5)], "planks", "#e9d2ab", along=(0, 0, 1), small=False); d.block(x0, x1, y - 0.12, y, z0, z1, "wood")
    for z in (z0 + 0.25, (z0 + z1) / 2, z1 - 0.25):
        o.add([beam((x0, y - 0.12, z), (x1, y - 0.12, z), 0.12, 0.14, WHITE), beam((x0 + 0.03, y - 1.15, z), (x1 - 0.12, y - 0.18, z), 0.09, 0.1, WHITE)], "timber", "#b3906a", along=(1, 0, 0), small=False)
    o.add([pole((x1 - 0.06, y, z), (x1 - 0.06, y + 1.0, z), 0.03, WHITE, sides=6, segs=1) for z in (z0 + 0.1, (z0 + z1) / 2, z1 - 0.1)] + [pole((x1 - 0.06, y + q, z0 + 0.05), (x1 - 0.06, y + q, z1 - 0.05), 0.025, WHITE, sides=6, segs=2) for q in (0.5, 0.98)], "metal", "#d9a12d", small=False)
    # the arm over Skolgatan: a beam one can walk, a block and a hook at its end
    bx, z0, z1, top = 64.0, -181.6, -187.6, 29.78; o.add(beam((bx, top - 0.16, z0), (bx, top - 0.16, z1), 0.46, 0.32, WHITE, ch=0.03, segs=4), "timber", "#dcb98c", along=(0, 0, 1), small=False); d.block(bx - 0.23, bx + 0.23, top - 0.32, top, z1, z0, "wood"); o.add([beam((bx, top - 0.3, -186.2), (bx, 27.3, -183.04), 0.16, 0.18, WHITE, ch=0.02)], "timber", "#b3906a", along=(0, 1, -1), small=False)
    o.add([beam((bx, top + 0.01, z), (bx, top + 0.01, z - 0.12), 0.5, 0.05, WHITE) for z in (-181.7, -184.4, -187.4)], "metal", IRONE, small=True); o.add([lathe([(0.0, -0.05), (0.13, -0.05), (0.15, -0.03), (0.11, 0.0), (0.15, 0.03), (0.13, 0.05), (0.0, 0.05)], 12, WHITE).xf(RZ(math.pi / 2), (bx, 29.2, -187.3))], "metal", IRONE, small=False); o.add([rope([(bx + 0.14, 29.2, -187.3), (bx + 0.15, 27.4, -187.3), (bx + 0.14, 25.9, -187.3)], 0.014, WHITE, 5), rope([(bx - 0.14, 29.2, -187.3), (bx - 0.6, 26.5, -186.6), (bx - 1.6, Y3 + 0.9, -185.4)], 0.014, WHITE, 5)], "rope", along=(0, 1, 0), small=False); o.add(torus(0.09, 0.018, WHITE, n=12, k=5, at=(bx + 0.14, 25.75, -187.3)), "metal", IRONE, small=True)
    # a painted arrow where the wall carries one, and hands of those who went before
    o.at(0, 0, -163.19).add([band((57.6, 23.75, 0), (62.2, 23.75, 0), 0.16, 0.006, caps=False, ch=0.001), band((61.5, 24.2, 0), (62.35, 23.75, 0), 0.14, 0.006, caps=False, ch=0.001), band((61.5, 23.3, 0), (62.35, 23.75, 0), 0.14, 0.006, caps=False, ch=0.001)], "painted", TEALE, small=False)


RUNS = []     # the lines of the ways, for whoever puts something down on a roof


def klocktornet(d):
    """Grade 4. From the square with the shed, over seven roofs, up four floors of scaffold and a rope, to the bell."""
    y22, y29, y43 = Y2 + 6.15, Y2 + 6.45, Y3 + 5.9
    L = [(30.0, Y2, -150.0), (31.0, Y2, -156.5), (31.4, Y2, -160.0, "climb"), (31.8, 19.1, -162.3), (32.6, 20.15, -165.0, "climb"), (33.2, y22, -166.6), (38.6, y22, -165.2), (43.0, y22, -161.6), (45.8, y22 + 0.05, -161.5, "jump"), (49.6, y29, -161.6), (53.4, y29, -162.0), (56.5, y29, -162.4, "wall"), (64.4, y22, -162.4), (67.4, y22, -170.3, "climb"), (69.6, y22 + 2.5, -170.8), (68.7, y22 + 2.5, -173.7, "jump"), (68.7, 27.0, -176.2), (68.6, 27.0, -177.2, "climb"), (67.0, Y3 + 5.45, -177.2), (64.0, Y3 + 5.45, -180.6), (64.0, 29.78, -183.4), (64.0, 29.78, -187.5, "jump"), (64.0, y43, -190.4), (66.0, y43, -198.3, "jump"), (66.6, Y4, -202.4),
         (74.4, Y4, -208.8), (78.2, Y4, -209.8, "climb"), (79.8, 34.0, -209.8), (80.2, 34.0, -211.3, "climb"), (80.2, 36.4, -213.0), (80.3, 36.4, -213.4), (80.3, 36.4, -212.5, "climb"), (80.2, 38.8, -211.0), (80.2, 38.8, -210.6), (80.2, 38.8, -211.5, "climb"), (80.2, 41.2, -213.0), (80.5, 41.2, -215.6), (81.6, LEDGE1, -215.78), (88.4, LEDGE1, -215.78), (88.78, LEDGE1, -215.3), (88.78, LEDGE1, -211.6, "climb"), (89.7, 44.0, -211.6), (89.4, 44.0, -211.0, "climb"), (88.75, LEDGE2, -211.0), (88.75, LEDGE2, -208.6), (88.4, LEDGE2, -208.25), (82.75, LEDGE2, -208.25, "jump"), (82.65, 50.4, -206.95), (82.65, FLOOR + 0.2, -206.95), (82.7, FLOOR, -208.3), (83.5, FLOOR, -209.4), (84.6, FLOOR, -210.8)]
    gates = [ring(L[3]), ring(L[9]), ring(L[12]), ring(L[18]), ring(L[24]), ring(L[32]), ring(L[38], 1.5), ring(L[44], 1.5), (TX, FLOOR + 1.0, TZ, 1.5)]
    RUNS.append(L); d.route("klocktornet", "Klocktornet", "Seven roofs, four floors of scaffold and a rope. The clock is wrong, so nobody knows how fast you were.", 4, (30.0, Y2, -150.0, math.pi), gates, coins_on(L), L); d.put("route_post", (28.5, Y2, -150.3), 0.0); d.lamp((28.5, Y2 + 2.42, -150.0), power=1.2)


# ----------------------------------------------------------------------
# what stands round the empty pool
# ----------------------------------------------------------------------
POOL = lambda deg, out=0.21: (-20.0 + 8.4 * math.cos(math.radians(deg)) + out * math.cos(math.radians(deg)), -183.5 + (4.35 + 0.35 * math.cos(math.radians(deg))) * math.sin(math.radians(deg)) + math.exp(-((math.radians(deg % 360) - math.pi * 1.46) / 0.42) ** 2) * 1.55 + out * math.sin(math.radians(deg)))   # a place on its rim: 0 east, 90 south
HOUSE_Y = Y3 + 2.45


def poolside(d):
    """1986: a diving tower, a row of cabins, a bar, a fountain, a wall somebody's children painted. The sun beds are from last year."""
    o = At(d, 0, 0, 0); p = d.put; y = Y3; blue, white = "#5fa9b4", "#f6f1e4"
    # the diving tower: one slab, two legs, a ladder
    x0, x1, z0, z1, t = -12.5, -8.5, -185.2, -182.2, HOUSE_Y + 0.05; o.add(beam((x0, t - 0.12, (z0 + z1) / 2), (x1, t - 0.12, (z0 + z1) / 2), z1 - z0, 0.24, WHITE, ch=0.03, segs=3), "concrete", white, small=False); d.block(x0, x1, t - 0.24, t, z0, z1); o.add(patch((x0 + 0.05, t + 0.004, z1 - 0.05), (x0 + 1.5, t + 0.004, z1 - 0.05), (x0 + 1.5, t + 0.004, z0 + 0.05), (x0 + 0.05, t + 0.004, z0 + 0.05), (0, 1, 0)), "planks", blue, along=(1, 0, 0), small=True)
    for z in (z0 + 0.35, z1 - 0.35):
        o.add(extrude([(z - 0.2, y - 0.5), (z + 0.2, y - 0.5), (z + 0.2, t - 0.2), (z - 0.2, t - 0.2)], -9.5, -8.8), "concrete", "#ece4d3", small=False); d.block(-9.5, -8.8, y - 0.5, t - 0.2, z - 0.2, z + 0.2)
    lx = x1 + 0.12; zc = (z0 + z1) / 2; o.add([pole((lx, y, zc + q), (lx, t + 1.0, zc + q), 0.028, WHITE, sides=6, segs=2) for q in (-0.24, 0.24)] + [pole((lx, yy, zc - 0.24), (lx, yy, zc + 0.24), 0.018, WHITE, sides=5, segs=1) for yy in np.arange(y + 0.3, t, 0.3)] + [pole((x1 - 0.1 - 1.9 * k, t, zz), (x1 - 0.1 - 1.9 * k, t + 1.0, zz), 0.026, WHITE, sides=6, segs=1) for k in (0, 1) for zz in (z0 + 0.08, z1 - 0.08) if not (zz < zc and k == 1)] + [pole((x1 - 0.1, t + q, z1 - 0.08), (x1 - 2.0, t + q, z1 - 0.08), 0.022, WHITE, sides=6, segs=1) for q in (0.5, 1.0)], "metal", "#e4e6de", gloss=0.35, small=False); d.line("ladder", (lx, y, zc), (lx, t + 0.25, zc), yaw=-math.pi / 2); d.block(x1 - 2.0, x1 - 0.1, t, t + 1.0, z1 - 0.12, z1 - 0.05, "metal")
    # cabins: five doors, one of them open
    c = H(d, -13.6, -4.4, -188.0, -193.0, Y3, [2.45], front=("k n@2.0 d@3.4 d@4.7 d@6.0 n@7.4 d@8.5",), wall=white, trim=blue, shut=blue, door="#e7785c", roof="flat", parapet=0.0, seed=71, course=False, deck="tin", dtint="#dfeceb"); f = c.sides["front"][0]
    f.add([band((x, 2.32, 0.0), (x + 0.46, 2.32, 0.0), 0.22, 0.012, caps=False, ch=0.003) for x in np.arange(0.0, 9.0, 0.92)], "painted", blue, small=False)
    # the bar: a roof on posts, a counter, a shelf of bottles nobody finished
    bx0, bx1, bz0, bz1, by = -22.2, -16.7, -192.7, -189.5, HOUSE_Y - 0.3; o.add([pole((x, y - 0.2, z), (x, by - 0.1, z), 0.07, WHITE, sides=8, segs=2) for x in (bx0 + 0.2, (bx0 + bx1) / 2, bx1 - 0.2) for z in (bz1 - 0.2,)], "timber", "#cfae83", along=(0, 1, 0), small=False); [d.block(x - 0.07, x + 0.07, y, by - 0.1, bz1 - 0.27, bz1 - 0.13, "wood", SMOOTH) for x in (bx0 + 0.2, (bx0 + bx1) / 2, bx1 - 0.2)]
    o.add([beam((bx0, by - 0.05, bz0 + (bz1 - bz0) * (k + 0.5) / 8), (bx1, by - 0.05, bz0 + (bz1 - bz0) * (k + 0.5) / 8), (bz1 - bz0) / 8 - 0.012, 0.07, WHITE, ch=0.008, segs=3) for k in range(8)], "planks", "#e6cfa9", along=(1, 0, 0), small=False); d.block(bx0, bx1, by - 0.14, by, bz0, bz1, "wood"); o.add([beam((bx0 - 0.04, by - 0.1, bz1 + 0.03), (bx1 + 0.04, by - 0.1, bz1 + 0.03), 0.05, 0.24, WHITE, ch=0.01, segs=3)], "painted", "#e7785c", small=False)
    wall(At(d, bx0, y, bz0 + 0.35), bx1 - bx0, by - y - 0.12, 0.35, "plaster", "#f1c9a6", cop=False, base=-0.8); [p("counter_24", (x, y, bz1 - 0.55), 0.0, 1.0, "#7fbcb4") for x in (bx0 + 1.45, bx1 - 1.45)]; p("shelf_goods_c", (bx0 + 1.4, y, bz0 + 0.36)); p("fridge", (bx1 - 0.8, y, bz0 + 0.75), 0.0, 1.0, "#f0b49c"); p("radio", (bx0 + 2.0, y + 1.05, bz1 - 0.6), 0.2); p("lamp_hang", ((bx0 + bx1) / 2, by - 0.1, bz1 - 1.2), 0.0, 1.0, CORALLE); d.lamp(((bx0 + bx1) / 2, by - 1.0, bz1 - 1.2), power=1.4); [p("stool_bar", (x, y, bz1 + 0.35), 0.3 * x, 1.0, "#e7785c") for x in (bx0 + 0.9, bx0 + 1.9, bx1 - 1.9, bx1 - 0.8)]; d.spot("skalen-bar", "sell", ((bx0 + bx1) / 2, y, bz1 - 1.4), 0.0, "bar"); d.spot("skalen-bar-gast", "sit", (bx1 - 1.9, y + 0.75, bz1 + 0.35), math.pi); d.spot("skalen-radio", "radio", (bx0 + 2.0, y, bz1 + 0.4), math.pi)
    # the fountain: a rim, a bowl, a smaller bowl; dry
    fx, fz = -32.6, -172.6; o8 = lambda prof, n=8: lathe(prof, n, WHITE, crease=30).at(fx, y, fz); o.add(o8([(2.02, 0.0), (2.02, 0.42), (2.06, 0.5), (2.4, 0.5), (2.44, 0.44), (2.4, 0.36), (2.36, 0.0)], 8), "flag", "#f3ead8", small=False); o.add(o8([(0.0, 0.05), (2.03, 0.05)], 8), "azulejo", "#d7ecee", small=False); o.add([lathe([(0.62, 0.0), (0.62, 0.14), (0.36, 0.22), (0.3, 0.6), (0.42, 0.8), (1.0, 1.0), (1.06, 1.08), (1.0, 1.12), (0.42, 1.06), (0.0, 1.06)], 16, WHITE, crease=40).at(fx, y, fz), lathe([(0.24, 1.06), (0.16, 1.3), (0.2, 1.6), (0.46, 1.76), (0.5, 1.82), (0.45, 1.86), (0.12, 1.8), (0.07, 2.1), (0.12, 2.22), (0.0, 2.32)], 12, WHITE, crease=40).at(fx, y, fz)], "flag", "#efe4d0", small=False)
    for k in range(8):   # its solids: a rim of eight, a drum one can stand on
        a = k * TAU / 8 + TAU / 16; m = A([fx + math.cos(a) * 2.04, 0, fz + math.sin(a) * 2.04]); d.block(m[0] - 0.92, m[0] + 0.92, y - 0.1, y + 0.5, m[2] - 0.18, m[2] + 0.18, "stone", 0, yaw=math.pi / 2 - a)
    d.solid(prism([(fx + math.cos(k * TAU / 8) * 1.02, fz + math.sin(k * TAU / 8) * 1.02) for k in range(8)], y + 0.85, y + 1.12), "stone"); d.block(fx - 0.3, fx + 0.3, y, y + 0.9, fz - 0.3, fz + 0.3); d.block(fx - 0.17, fx + 0.17, y + 1.1, y + 2.2, fz - 0.17, fz + 0.17, "stone", SMOOTH); p("pot_fern", (fx + 1.35, y + 0.05, fz + 0.9), 0.4, 0.8); p("lifebuoy", (-13.65 - 0.0, y + 1.5, -190.6), -math.pi / 2)
    # a long table, chairs pushed back, one plate too many
    tx0, tx1, tz = -29.6, -26.2, -168.8; o.add([beam((tx0, y + 0.72, tz + q), (tx1, y + 0.72, tz + q), 0.21, 0.05, WHITE, ch=0.008, segs=2) for q in (-0.33, -0.11, 0.11, 0.33)], "planks", "#e0c69c", along=(1, 0, 0), small=False); o.add([beam((x, y, tz + q), (x, y + 0.7, tz + q), 0.09, 0.09, WHITE) for x in (tx0 + 0.3, tx1 - 0.3) for q in (-0.3, 0.3)] + [beam((tx0 + 0.3, y + 0.62, tz + q), (tx1 - 0.3, y + 0.62, tz + q), 0.05, 0.1, WHITE) for q in (-0.3, 0.3)], "timber", "#b99a77", small=False); d.block(tx0, tx1, y + 0.66, y + 0.75, tz - 0.44, tz + 0.44, "wood"); [d.block(x - 0.05, x + 0.05, y, y + 0.7, tz - 0.35, tz + 0.35, "wood") for x in (tx0 + 0.3, tx1 - 0.3)]
    for i, (x, sg) in enumerate(((-29.0, 1), (-27.9, 1), (-26.9, 1), (-28.5, -1), (-27.3, -1))):
        p("chair_bistro", (x, y, tz + sg * (0.85 + 0.12 * (i % 2))), math.pi if sg > 0 else 0.0, 1.0, [CHALK, "#e7785c", blue][i % 3])
    p("fruit_bowl", (-28.7, y + 0.75, tz + 0.1)); p("bottles", (-27.2, y + 0.75, tz - 0.12), 0.4); p("cups", (-27.9, y + 0.75, tz + 0.2), 1.0); d.spot("skalen-bord-a", "eat", (-27.9, y + 0.45, tz + 0.95), math.pi); d.spot("skalen-bord-b", "eat", (-28.5, y + 0.45, tz - 0.88), 0.0)
    # beds for the sun, two rows; some of the parasols still open
    for i, (x, z, yaw) in enumerate(((-24.6, -176.0, 0.05), (-22.9, -175.9, -0.03), (-19.4, -176.1, 0.1), (-17.7, -175.8, 0.0), (-14.2, -176.4, -0.12), (-12.6, -176.0, 0.04), (-35.2, -180.6, 1.5), (-35.3, -178.7, 1.62), (-35.0, -186.6, 1.45))):
        p("lounger", (x, y, z), yaw, 1.0, ["#ffffff", "#f3d9c6", "#cfe4e2"][i % 3])
        if i in (1, 3, 6):
            d.spot(f"skalen-sol-{i}", "lie", (x, y + 0.35, z), yaw)
    for x, z, n, t in ((-23.7, -177.2, "parasol_open_coral", None), (-18.5, -177.3, "parasol_open_sea", None), (-13.4, -177.5, "parasol_shut", "#e7785c"), (-35.6, -179.6, "parasol_shut", blue)):
        p(n, (x, y, z), x, 1.0, t)
    p("towel", (-10.9, y + 0.01, -175.2), 0.3); p("cool_box", (-16.4, y, -175.6), 0.4, 1.0, "#e7785c"); p("shower", (-15.6, y, -187.9), 0.0) ; p("bucket", (-30.6, y, -186.4), 0.2, 1.0, blue)
    # the hotel's low wall, with a step at its end
    wall(At(d, -4.35, y, -176.4, math.pi / 2), 9.4, 0.8, 0.42, "plaster", "#f0cdb6", base=-0.3); p("planter_stone", (-4.55, y, -166.2), 0.0)
    # a wall at the back, and what the children of 1985 painted on it
    b = At(d, -37.4, y, -192.85); wall(b, 14.8, 2.35, 0.32, "plaster", "#f4e9d2", base=-0.8)
    m = b.at(0, 0, 0.004); xs = np.linspace(0.4, 14.4, 43)
    for k, (base_, amp, c_) in enumerate(((1.28, 0.20, "#8fc7c9"), (0.98, 0.24, "#5fa9b4"), (0.62, 0.22, "#3c7f92"))):
        top = base_ + amp * np.sin(xs * (0.9 + 0.13 * k) + k * 1.7); z = 0.003 * (k + 1); m.add(Geo(np.concatenate([np.stack([xs, np.full(43, 0.16), np.full(43, z)], 1), np.stack([xs, top, np.full(43, z)], 1)]), [t_ for i in range(42) for t_ in ((i, i + 1, 43 + i + 1), (i, 43 + i + 1, 43 + i))], (0, 0, 1), WHITE), "painted", c_, small=False)
    m.add(Geo([(11.2, 1.75, 0.002)] + [(11.2 + 0.42 * math.cos(q), 1.72 + 0.42 * math.sin(q), 0.002) for q in np.linspace(0, TAU, 21)], [(0, i, i + 1) for i in range(1, 21)], (0, 0, 1), WHITE), "painted", "#efa23c", small=False)
    # the deck has moved: cracks, and what grows in them
    r = np.random.default_rng(86)
    for k in range(9):
        q = A([r.uniform(-36, -8), 0, r.uniform(-178, -166)] if k % 2 else [r.uniform(-36, -30), 0, r.uniform(-191, -176)]); a = r.uniform(0, TAU); pts = [q]
        for _ in range(7):
            a += r.normal(0, 0.55); q = q + A([math.cos(a), 0, math.sin(a)]) * r.uniform(0.35, 0.8); pts.append(q)
        pts = [v for v in pts if -37 < v[0] < -4 and -192 < v[2] < -164.5]
        for a_, b_ in zip(pts[:-1], pts[1:]):
            t_ = unit(b_ - a_); n_ = A([-t_[2], 0, t_[0]]) * 0.018; o.add(quad(a_ - n_ + [0, y + 0.005, 0], b_ - n_ * 0.6 + [0, y + 0.005, 0], b_ + n_ * 0.6 + [0, y + 0.005, 0], a_ + n_ + [0, y + 0.005, 0]), "forest", "#6d6250", small=True, both=True)
        for v in pts[::2]:
            d.cut("grass_b" if k % 3 else "flowers_b", (v[0], y - 0.03, v[2]), r.uniform(0, TAU), scale=r.uniform(0.35, 0.6), pin="foot", cells=(2, 2))


def skalen(d):
    """Grade 2. Round the rim, down, a leap through the deep end and up its far wall by the tower (his hands reach the rim from every place down there: no wall run), and home over what the hotel has left standing about."""
    c = 0.09; rim_ = lambda deg: (POOL(deg)[0], Y3 + c, POOL(deg)[1])
    L = [(-6.4, Y3, -181.0), (-11.2, Y3, -179.6), rim_(62), rim_(90), rim_(118), rim_(150), (*rim_(168), "jump"), (-24.4, Y3 - 1.05, -183.7), (-21.6, Y3 - 1.5, -181.4), (-18.8, Y3 - 2.8, -180.8, "wall"), (-12.4, Y3 - 1.8, -183.6), (-13.1, Y3 - 2.9, -183.0, "climb"), (-11.1, Y3 + c, -183.7), (-7.6, Y3, -183.8), (-7.7, Y3, -183.2, "climb"), (-9.2, HOUSE_Y + 0.05, -183.4), (-10.6, HOUSE_Y + 0.05, -185.0, "jump"), (-10.8, HOUSE_Y, -189.0), (-13.4, HOUSE_Y, -190.9, "jump"), (-17.4, HOUSE_Y - 0.3, -191.0), (-22.0, HOUSE_Y - 0.3, -190.9, "jump"), (-26.0, Y3, -190.2), (-31.6, Y3, -186.6), (-33.2, Y3, -177.2), (-32.6, Y3, -175.8, "jump"), (-32.5, Y3 + 1.12, -173.2), (-31.8, Y3 + 1.12, -172.3, "jump"), (-29.3, Y3 + 0.75, -168.9), (-26.5, Y3 + 0.75, -168.8, "jump"), (-22.8, Y3, -168.8), (-7.4, Y3, -168.0), (-4.6, Y3, -165.6), (-4.55, Y3 + 0.5, -166.2), (-4.55, Y3 + 0.87, -167.6), (-4.55, Y3 + 0.87, -176.1, "jump"), (-4.6, Y3, -179.4)]
    gates = [ring(L[3]), ring(L[9]), ring(L[13]), ring(L[18]), ring(L[26]), ring(L[29]), (L[-1][0], Y3 + 1.0, L[-1][2], 1.4)]
    RUNS.append(L); d.route("skalen", "Skålen", "Once round a pool without water. They let it out in 1986 and have not found the plug.", 2, (*L[0][:3], -math.pi / 2), gates, coins_on(L), L); d.put("route_post", (-6.2, Y3, -182.9), math.pi / 2); d.lamp((-5.9, Y3 + 2.42, -182.9), power=1.2); d.put("route_bell", (-4.6, Y3, -179.4), 0.0); d.lamp((-4.6, Y3 + 2.2, -179.2), power=1.2)


# ======================================================================
# signs, flowers, pipes
# ======================================================================
def sign(d, name, text, at, yaw=0.0, wide=1.5, high=0.5, ground_="#f3ead8", ink=TEALE):
    """The painted sign if the cut-out picture has it, letters on a board if not."""
    if name in kit.CUT:
        d.cut(name, at, yaw, wide=wide, high=high); return
    o = At(d, *at, yaw); o.add(beam((-wide / 2, 0, -0.005), (wide / 2, 0, -0.005), high, 0.03, WHITE, up=(0, 0, 1)), "painted", ground_, small=False); o.add(words(text, high * 0.62, 0.012, 1).at(0, -high * 0.24, 0.012), "painted", ink, small=True)


def pipe(d, x, z, y0, y1, yaw, tint="#b9855c", line=True):
    """From the gutter to the gully: and the other way, for those who can."""
    o = At(d, x, y0, z, yaw); h = y1 - y0; o.add([pole((0, 0.12, 0.10), (0, h - 0.25, 0.10), 0.05, WHITE, sides=7, segs=max(2, int(h / 2.4))), pole((0, h - 0.27, 0.10), (0, h - 0.02, -0.12), 0.05, WHITE, sides=7), pole((0, 0.14, 0.10), (0, 0.0, 0.24), 0.05, WHITE, sides=7)] + [torus(0.056, 0.011, WHITE, n=9, k=4, at=(0, q, 0.10)) for q in np.arange(0.5, h - 0.3, 1.9)], "metal", tint, along=(0, 1, 0), small=False)
    if line:
        o.line("pole", (0, 0.1, 0.10), (0, h + 0.1, 0.10), yaw=0.0)


def flowers(d):
    south = lambda z: At(d, 0, 0, z); east = lambda x: At(d, x, 0, 0, math.pi / 2); west = lambda x: At(d, x, 0, 0, -math.pi / 2)
    # over the walls that hold the streets up
    for x0, x1, y0, y1, z, kind, sd in ((-39.6, -34.6, Y1, 13.0, -132.7, "magenta", 1), (-27.9, -28.0 + 0.6, Y1, 13.0, -132.7, "white", 2), (46.7, 49.3, Y1, Y2 + 0.4, -132.7, "white", 3), (80.8, 84.2, Y1, Y2 + 0.5, -132.7, "magenta", 4), (96.4, 98.4, Y1, Y2 + 0.6, -132.7, "orange", 5), (105.6, 107.6, Y1, Y2 + 0.5, -132.7, "magenta", 6), (-17.2, -14.2, Y1, Y2 + 0.4, -132.7, "orange", 7), (2.98, 6.4, Y1 + 0.5, Y2 + 0.6, -132.7, "magenta", 8), (19.6, 24.8, 14.2, Y2 + 0.5, -133.1, "magenta", 9), (34.0, 36.2, Y1, Y2 + 0.4, -133.1, "white", 10),
                                    (22.8, 25.8, Y2, Y3 + 0.4, -161.7, "magenta", 11), (89.6, 92.0, 20.4, Y3 + 0.7, -162.4, "magenta", 12), (103.6, 105.8, 20.0, Y3 + 0.7, -162.4, "white", 13), (-36.6, -33.4, 20.2, Y3 + 0.3, -161.9, "magenta", 14), (-29.0, -25.0, 21.6, Y3 + 0.2, -161.9, "white", 15), (-12.4, -8.2, 20.6, Y3 + 0.3, -161.9, "orange", 16), (137.0, 141.0, Y2, 18.9, -163.0, "magenta", 17), (160.0, 164.0, Y2, 18.9, -163.0, "white", 18), (144.6, 148.4, Y1, 11.9, -137.4, "orange", 19), (173.0, 177.0, Y1, 11.9, -137.4, "magenta", 20)):
        bougainvillea(south(z), x0, x1, y0, y1, 0.0, kind, sd)
    bougainvillea(west(5.38), -121.6, -120.0, Y1, Y1 + 6.2, 0.02, "white", 41, 1.3, thick=0.2); d.cut("mural_sill", (5.375, Y1 + 1.98, -117.1), -math.pi / 2, wide=2.62, high=1.4)
    bougainvillea(west(128.58), -131.2, -128.0, Y1, Y1 + 5.8, 0.02, "violet", 43, 1.2, thick=0.2)
    # round doors and up corners
    for o, a, b, y0, y1, kind, sd in ((south(-125.8), -9.4, -7.4, Y1, Y1 + 3.7, "magenta", 21), (south(-128.4), 57.6, 60.2, Y1, Y1 + 5.6, "magenta", 22), (south(-127.6), 119.9, 122.6, Y1, Y1 + 3.9, "white", 23), (south(-127.4), 166.0, 169.6, Y1, Y1 + 4.0, "orange", 24), (south(-157.0), 41.6, 44.4, Y2, Y2 + 5.2, "orange", 25), (south(-156.4), 78.6, 80.4, Y2, Y2 + 4.4, "white", 26), (south(-157.2), 132.6, 135.6, Y2, Y2 + 4.2, "magenta", 27), (south(-185.8), 19.4, 22.2, Y3, Y3 + 2.9, "magenta", 28), (south(-189.4), 69.4, 71.8, Y3, Y3 + 4.6, "orange", 29), (south(-185.0), 122.3, 124.0, Y3, Y3 + 3.4, "magenta", 30), (east(-28.0 + 0.0), 135.6, 137.0, Y1, Y1 + 3.2, "white", 31),
                                     (west(-3.0), -172.4, -167.4, Y2 + 2.0, Y3 + 0.3, "magenta", 32), (south(-167.2), -1.3, 0.6, Y3, Y3 + 5.6, "white", 33), (south(-127.0), 84.5, 85.6, Y1, Y1 + 3.3, "magenta", 34), (south(-133.0), 62.5, 64.4, Y1, Y1 + 4.9, "magenta", 35), (south(-147.4), -37.6, -36.4, Y2, Y2 + 2.8, "orange", 36), (south(-147.4), 119.4, 121.2, Y2, Y2 + 2.9, "white", 37), (south(-112.8), -34.6, -32.4, Y1, Y1 + 2.9, "orange", 38), (south(-112.8), 119.6, 122.0, Y1, Y1 + 5.4, "magenta", 39), (south(-112.8), 46.0, 47.6, Y1, Y1 + 3.4, "white", 40)):
        bougainvillea(o, a, b, y0, y1, 0.02, kind, sd, thick=0.18)
    # ivy where nobody has asked it not to
    for o, a, b, y0, y1, sd in ((south(-201.4), 63.0, 68.0, Y3 - 0.5, Y4 + 0.2, 51), (south(-201.4), 87.0, 95.5, Y3 + 0.5, Y4 + 0.2, 52), (south(-201.4), 100.0, 104.4, Y3 + 0.5, Y4 + 0.2, 53), (south(-161.9), -20.0, -16.6, Y2, Y2 + 5.0, 54), (east(37.0), 146.4, 150.0, Y1 + 3.0, Y2, 56)):
        creeper(o, a, b, y0, y1, 0.02, sd)


def signs(d):
    y1, y2, y3 = Y1 + 2.55, Y2 + 2.6, Y3 + 2.55; c = d.cut
    c("street_trappgrand", (-3.42, y1, -124.6 - 1.6), math.pi / 2); c("street_trappgrand", (75.0 + 5.63, y1, -127.4), math.pi / 2); c("street_trappgrand", (109.0 + 3.38, y1, -127.9), -math.pi / 2); c("street_trappgrand", (-5.58, y1, -120.6), math.pi / 2)
    c("street_klockgatan", (-3.02, y2, -160.6), -math.pi / 2); c("street_klockgatan", (45.02, y2, -157.6), math.pi / 2); c("street_klockgatan", (72.42, y2, -157.7), math.pi / 2); c("street_klockgatan", (117.42, y2, -157.4), math.pi / 2); c("street_skolgatan", (57.78, y3, -182.4), -math.pi / 2); c("street_skolgatan", (72.02, y3, -190.0), math.pi / 2); c("street_skolgatan", (22.42, y3, -186.4), math.pi / 2); c("street_skolgatan", (121.98, y3, -185.6), -math.pi / 2)
    # what is pasted up, and where: the cats, mostly
    for name, x, y, z, a in (("poster_katt", -16.2, 1.6, -132.685, 0), ("poster_dans", -2.2, 1.55, -132.685, 0), ("poster_mormor", 48.9, 1.6, -132.685, 0), ("poster_katt", 64.0, 1.6, -132.985, 0), ("poster_sill", 82.2, 1.6, -132.685, 0), ("poster_radio", 97.0, 1.55, -132.685, 0), ("poster_katt", 128.0, 1.6, -132.685, 0), ("poster_glass", 111.6, 1.6, -132.685, 0)):
        c(name, (x, Y1 + y, z), a, turn=0.03 * math.sin(x))
    for name, x, y, z, a in (("poster_mormor", 26.0 - 0.6, 1.6, -161.685, 0), ("poster_katt", 24.6, 1.55, -161.685, 0), ("poster_dans", 73.0, 1.6, -162.685, 0), ("poster_katt", 91.2, 1.6, -162.685, 0), ("poster_radio", 104.0 - 0.3, 1.7, -162.685, 0), ("poster_sill", 118.4, 1.6, -162.685, 0)):
        c(name, (x, Y2 + y, z), a, turn=0.03 * math.sin(x))
    for name, x, y, z, a in (("poster_katt", 90.4, 1.6, -182.62, math.pi), ("poster_dans", 81.0, 1.6, -182.62, math.pi), ("poster_mormor", 67.4, 1.55, -183.02, math.pi)):
        c(name, (x, Y3 + y, z), a, turn=0.03 * math.sin(x))
    sign(d, "sign_krukor", "KRUKOR", (-40.03, Y1 + 2.62, -116.0 + 0.0), -math.pi / 2, 1.5, 0.5, "#f3ead8", "#b8552f"); sign(d, "sign_krukor", "KRUKOR", (-37.9, Y1 + 2.6, -119.23), math.pi, 1.5, 0.5, "#f3ead8", "#b8552f")
    sign(d, "sign_skradd", "SKRÄDDERI", (51.2, Y2 + 2.95, -156.57), 0.0, 2.3, 0.6, GREENE, CHALK); sign(d, "sign_skola", "SKOLA", (134.0, Y3 + 2.85, -184.96), 0.0, 1.5, 0.43, NAVY, CHALK); c("sign_tvatt", (26.1, Y1 + 2.72, -127.67), 0.0, wide=1.6); c("sign_hotell", (10.9 - 1.6, Y2 + 3.05, -159.93), 0.0, wide=3.4, high=0.66); c("sign_oppet", (8.0 + 0.95, Y3 + 1.6, -176.43), math.pi); c("sign_stangt", (54.9, Y2 + 1.6, -156.57), 0.0)
    sign(d, "sign_badet", "BADET", (-20.0, Y3 + 2.0, -192.32), 0.0, 1.6, 0.8, "#f3f1e6", "#3c7f92"); sign(d, "sign_hopp", "HOPP FÖRBJUDET", (-12.53, HOUSE_Y - 0.09, -183.7), -math.pi / 2, 1.5, 0.42, "#f6f3ea", "#c23c2c"); sign(d, "sign_ring", "RING INTE", (TX - 0.35 + 0.35, FLOOR + 1.62, TZ + 2.76), 0.0, 0.6, 0.3, "#f6f3ea", "#c23c2c")


def pipes(d):
    """Copper, every one of them tried."""
    a = math.pi / 2
    for x, z, y0, y1, yaw in ((-1.6 - 0.02, -167.6, Y3, 33.95, -a), (20.82, -176.0, Y3, 33.95, a), (-3.42, -127.0, Y1, Y2, a), (17.02, -128.0, Y1, Y2 + 0.2, a), (46.42, -128.2, Y1, Y2, a), (84.42 - 0.04, -128.4, Y1, Y1 + 3.2, -a), (112.38, -128.4, Y1, Y2, -a), (139.82, -127.4, Y1, Y1 + 7.0, a), (158.98, -128.0, Y1, Y2, -a), (35.02 + 1.96, -157.6, Y2, Y2 + 6.15, -a), (78.18, -157.0, Y2, Y3, -a), (106.0 - 0.02, -157.2, Y2, Y3, -a), (117.42, -163.2, Y2, Y3, a), (68.02, -174.6, Y3, Y3 + 5.45, a), (54.82, -181.8, Y3, Y3 + 5.5, a), (60.0 - 0.02, -190.0, Y3, Y3 + 5.9, -a), (91.02, -182.0, Y3, Y3 + 5.5, a)):
        pipe(d, x, z, y0, y1, yaw)


# ======================================================================
# yards and corners, each with somebody's reason for it
# ======================================================================
def corners(d):
    o = At(d, 0, 0, 0); p = d.put; a = math.pi / 2
    # what lies in the shop windows: each has a board behind its pane, and one looks through the pane
    wares = lambda x, y, z, yaw, *what: [p(n, tuple(A([x, y + 0.67 + h_, z], float) + RY(yaw) @ A([u, 0, v], float)), yaw + t_, k_, col) for n, u, h_, v, t_, k_, col in what]
    wares(10.8, Y1, -121.8, math.pi, ("books", -0.85, 0, -0.38, 0.2, 1.2, None), ("lantern_stand", -0.35, 0, -0.42, 0.0, 1.0, None), ("picture_a", 0.15, 0.5, -0.94, 0.0, 1.0, None), ("books", 0.42, 0, -0.38, -0.4, 1.2, "#e8c9a0"), ("bottles", 0.9, 0, -0.36, 0.3, 1.0, None))
    wares(119.8, Y1, -121.2, math.pi, ("basket_fruit", -0.75, 0, -0.42, 0.2, 0.95, None), ("crate_oranges", 0.02, 0, -0.42, 0.0, 0.95, None), ("basket_fruit", 0.72, 0, -0.42, -0.3, 0.9, None))
    wares(39.0, Y1, -127.4, 0.0, ("pot_stack", -0.72, 0, -0.42, 0.1, 0.8, None), ("pot_empty", -0.1, 0, -0.42, 0.4, 1.0, "#9fc3c0"), ("pot_empty", 0.32, 0, -0.38, 0.0, 0.8, "#f0ddc0"), ("pot_geranium", 0.8, 0, -0.42, 0.0, 0.8, None))
    wares(116.7, Y2, -147.4, 0.0, ("pot_fern", -0.7, 0, -0.44, 0.0, 0.62, None), ("books", 0.1, 0, -0.38, 0.2, 1.2, None), ("pot_geranium", 0.8, 0, -0.42, 0.0, 0.8, None))
    wares(51.2, Y2, -156.6, 0.0, ("dummy", -0.62, 0, -0.45, 0.25, 0.74, None), ("clothes_rack", 0.42, 0, -0.62, 0.0, 0.85, None), ("basket", 0.92, 0, -0.32, 0.3, 0.7, None))
    wares(114.8, Y2, -156.6, 0.0, ("crate_bread", -0.72, 0, -0.42, 0.1, 0.95, None), ("basket", 0.0, 0, -0.42, 0.4, 0.95, None), ("crate_bread", 0.72, 0, -0.42, -0.1, 0.95, None))
    # the potter: a wheel by the window, shelves, and a kiln outside that is still warm
    k = At(d, -43.0, Y1, -114.6); k.add([lathe([(1.02, -0.3), (1.02, 0.35), (0.96, 0.4), (0.92, 0.9), (0.78, 1.35), (0.5, 1.72), (0.24, 1.86), (0.24, 2.5), (0.29, 2.52), (0.29, 2.6), (0.17, 2.6), (0.17, 2.3)], 18, WHITE, crease=35)], "brick", "#f6d9c4", small=False); k.add(face(-0.32, 0.32, 0.35, 0.95, 0.985), "plaster", "#2a201c", glow=0.0, small=False); k.add(face(-0.2, 0.2, 0.4, 0.62, 0.99), "plaster", "#ff9a4a", glow=0.9, small=False); k.block(-0.92, 0.92, -0.3, 1.3, -0.92, 0.92, "stone", SMOOTH); k.block(-0.6, 0.6, 1.3, 1.8, -0.6, 0.6, "stone", SMOOTH); k.lamp(0, 0.6, 1.5, col="#ff8a3a", power=0.8); p("pot_stack", (-41.4, Y1, -113.6), 0.6); p("pot_stack", (-44.4, Y1, -116.6), 2.1); p("pot_empty", (-42.0, Y1, -112.9), 0.0, 1.2); p("pot_empty", (-41.5, Y1, -114.7), 0.0, 0.8, "#e9b48c"); p("crate_long", (-44.6, Y1, -112.7), 0.1)
    q = At(d, -35.0, Y1, -116.0); q.add(patch((-4.7, 0.02, 2.9), (4.7, 0.02, 2.9), (4.7, 0.02, -2.9), (-4.7, 0.02, -2.9), (0, 1, 0)), "concrete", "#e8dcc6", small=False); q.add([lathe([(0.0, 0.62), (0.26, 0.62), (0.26, 0.58), (0.06, 0.56), (0.06, 0.16), (0.38, 0.16), (0.38, 0.08), (0.0, 0.08)], 16, WHITE, crease=30).at(-1.2, 0, 1.7), beam((-1.75, 0.4, 1.7), (-0.65, 0.4, 1.7), 0.7, 0.06, WHITE)], "timber", "#b99a77", small=True); q.add(lathe([(0.10, 0.62), (0.13, 0.72), (0.09, 0.84), (0.06, 0.9), (0.075, 0.94), (0.05, 0.93), (0.0, 0.7)], 14, WHITE).at(-1.2, 0, 1.7), "rooftile", "#c98a68", small=True); q.block(-1.6, -0.8, 0, 0.6, 1.4, 2.0, "wood"); d.spot("kruk-dreja", "work", (-36.2, Y1, -115.0), 0.0, "pottery"); p("stool", (-36.2, Y1, -114.95)); p("shelf_goods_a", (-31.2, Y1, -118.78 + 5.6), math.pi); p("shelf_goods_a", (-32.6, Y1, -113.17), math.pi); p("counter_24", (-33.4, Y1, -117.3), 0.0, 1.0, "#c9896a"); p("lamp_hang", (-35.0, Y1 + 2.85, -116.0), tint="#e7a27c"); d.lamp((-35.0, Y1 + 1.9, -116.0), power=1.5); p("rug_round", (-38.0, Y1 + 0.02, -116.6)); d.spot("kruk-disk", "sell", (-33.4, Y1, -118.2), 0.0, "pottery")
    for i, (x, y, z, sc) in enumerate(((-32.6, 1.07, -117.3, 0.8), (-33.2, 1.07, -117.25, 0.6), (-34.1, 1.07, -117.4, 0.7))):
        p("pot_empty", (x, Y1 + y, z), i, sc, ["#e9b48c", "#9fc3c0", "#f0ddc0"][i])
    # the little yard between the wings, which one looks into through the gate: the hill comes in at the back, so it goes up in three
    # steps of a garden to the door of the upper floor. Somebody's Sunday table stands below, lemons and herbs on the steps
    zs, up = (-134.4, -137.0, -139.1, -140.4), 1.15
    for k in range(3):
        z, low, y = zs[k], Y1 + up * k, Y1 + up * (k + 1); flight(d, 90.3, z + 1.96, low, 1.2, [("up", 7, up / 7, 0.28)], riser="flag", rtint="#e6d8c2", wtint="#efe2c8")
        for x0, x1 in ((87.9, 89.6), (91.0, 92.7)):
            rampart(At(d, x0, low, z), x1 - x0, up, seed=90 + k, drains=0)
        if k < 2:
            terrace(d, 89.4, 91.2, zs[k + 1], z, y); [soil(d, x0, x1, zs[k + 1], z - 0.36, y - 0.06, sd, "herbs") for x0, x1, sd in ((87.9, 89.4, 3 + k), (91.2, 92.7, 5 + k))]
        else:
            terrace(d, 87.9, 92.7, zs[3], z, y)
    F1, F3 = Y1 + up, Y1 + 3 * up; citrus(o, 88.72, F1 - 0.06, -135.75, 2.75, 0.86, 77, tub=False); citrus(o, 91.9, F1 - 0.06, -135.9, 2.5, 0.8, 78, tub=False); p("doorstep", (90.3, F3, -140.4)); p("lamp_wall", (91.25, F3 + 2.35, -140.4)); d.lamp((91.25, F3 + 2.23, -139.98), power=1.0); p("pot_fern", (91.7, F3, -139.95), 0.4); p("pot_geranium", (88.6, F3, -139.9)); p("pot_agave", (92.2, Y1, -130.2), 0.8, 0.9)
    p("water_pump", (91.75, Y1, -133.9)); p("table_wood", (88.75, Y1, -131.7), a); p("chair_wood", (88.75, Y1, -130.5), math.pi, tint=TEALE); p("chair_wood", (88.72, Y1, -132.95), 0.15, tint=MUSTARD); p("bottles", (88.75, Y1 + 0.74, -131.5)); p("fruit_bowl", (88.8, Y1 + 0.74, -132.05)); p("pot_geranium", (88.35, Y1, -128.1)); p("pot_fern", (92.25, Y1, -128.1)); p("bicycle_lean", (92.66, Y1, -131.8), -a); d.lamp((88.9, Y1 + 2.3, -132.0), power=0.8)
    d.spot("gard-bord", "sit", (88.75, Y1 + 0.45, -130.5), math.pi); d.spot("gard-prat", "talk", (91.4, Y1, -130.6), -1.4)
    b = At(d, 90.3, Y1, -127.35); b.add([pole((x, 0, 0), (x, 2.0 + 0.35 * math.cos((x) * 0.65), 0), 0.012, WHITE, sides=4, segs=1) for x in np.arange(-2.3, 2.31, 0.14) if abs(x) > 0.62] + [beam((-2.35, q_, 0), (-0.6, q_, 0), 0.03, 0.045, WHITE) for q_ in (0.18, 1.7)] + [beam((0.6, q_, 0), (2.35, q_, 0), 0.03, 0.045, WHITE) for q_ in (0.18, 1.7)] + [beam((sx * 0.62, 0, 0), (sx * 0.62, 2.35, 0), 0.05, 0.05, WHITE) for sx in (-1, 1)], "metal", IRONE, small=True); [b.block(*bx, 0.0, 2.0, -0.02, 0.02, "metal") for bx in ((-2.4, -0.6), (0.6, 2.4))]
    # by the wash house: what is drying there. By the hotel: two who have seen it all
    laundry(d, (17.4, Y1 + 2.4, -121.2), (21.7, Y1 + 2.5, -119.0), 31, 0.25, 0.9); [o.add(pole((x, Y1 - 0.2, z), (x, Y1 + 2.55, z), 0.045, WHITE, sides=6), "timber", "#bfa27c", along=(0, 1, 0), small=False) for x, z in ((17.4, -121.2),)]
    # the forest's water comes in here and goes round a basin before it gives up
    f = At(d, 109.5, Y3, -184.5); f.add([lathe([(1.25, 0.05), (1.25, 0.62), (1.3, 0.7), (1.6, 0.7), (1.64, 0.62), (1.6, 0.5), (1.55, 0.0), (1.55, -0.2)], 20, WHITE, crease=30)], "flag", "#efe4d0", small=False); f.add(lathe([(0.0, 0.5), (1.26, 0.5)], 20, WHITE), "metal", "#6fb3b0", gloss=1.0, mat="glass", small=False); f.add(lathe([(0.0, 0.06), (1.26, 0.06)], 20, WHITE), "azulejo", "#d7ecee", small=False); [f.hard(prism([(math.cos(t) * r_, math.sin(t) * r_) for r_, t in ((1.25, t0), (1.62, t0), (1.62, t0 + TAU / 12), (1.25, t0 + TAU / 12))], -0.2, 0.7), "stone") for t0 in np.arange(12) * TAU / 12]; f.lamp(0, 0.9, 0.0, col="#bfe6ff", power=0.6, size=0.15)
    # the school's yard: hopscotch, a goal somebody painted, a bar to hang from, a bell
    y = Y3 + 0.006
    for i in range(8):   # hopscotch
        zz = -176.0 - 0.52 * i; xs = (126.0,) if i in (0, 1, 3, 6) else (125.74, 126.26)
        for x in xs:
            w = 0.25; o.add([quad((x - w, y, zz + w), (x + w, y, zz + w), (x + w, y, zz + w - 0.045), (x - w, y, zz + w - 0.045)), quad((x - w, y, zz - w + 0.045), (x + w, y, zz - w + 0.045), (x + w, y, zz - w), (x - w, y, zz - w)), quad((x - w, y, zz + w), (x - w + 0.045, y, zz + w), (x - w + 0.045, y, zz - w), (x - w, y, zz - w)), quad((x + w - 0.045, y, zz + w), (x + w, y, zz + w), (x + w, y, zz - w), (x + w - 0.045, y, zz - w))], "painted", ["#f3ead8", "#e7785c", "#efc14a", "#7fc1bd"][i % 4], small=True)
    for x in (131.0, 133.4, 135.8):   # bars, three heights
        h_ = {131.0: 1.5, 133.4: 1.95, 135.8: 2.45}[x]; o.add([pole((x, Y3 - 0.2, -177.2), (x, Y3 + h_ + 0.05, -177.2), 0.045, WHITE, sides=7)], "metal", "#e7785c", small=False)
    for x0, x1, h_ in ((131.0, 133.4, 1.5), (133.4, 135.8, 1.95), (135.8, 138.2, 2.45)):
        o.add([pole((x0, Y3 + h_, -177.2), (x1, Y3 + h_, -177.2), 0.024, WHITE, sides=7)], "metal", "#e4e6de", gloss=0.3, small=False); d.line("bar", (x0 + 0.05, Y3 + h_, -177.2), (x1 - 0.05, Y3 + h_, -177.2))
    o.add([pole((138.2, Y3 - 0.2, -177.2), (138.2, Y3 + 2.5, -177.2), 0.045, WHITE, sides=7)], "metal", "#e7785c", small=False); [d.block(x - 0.05, x + 0.05, Y3, Y3 + h_, -177.25, -177.15, "metal") for x, h_ in ((131.0, 1.5), (133.4, 1.95), (135.8, 2.45), (138.2, 2.45))]
    g = At(d, 146.7, Y3, -180.0, -a); wall(At(d, 147.0, Y3, -176.4, a), 7.4, 2.2, 0.3, "plaster", "#f1e4c9", base=-0.6); wall(At(d, 146.7, Y3, -183.8, -a), 7.4, 2.2, 0.02, "plaster", "#f1e4c9", cop=False, base=-0.1, hard=False); g.at(0, 0, 0.012).add([band((-1.7, 0, 0), (-1.7, 1.75, 0), 0.1, 0.004, caps=False, ch=0), band((1.7, 1.75, 0), (1.7, 0, 0), 0.1, 0.004, caps=False, ch=0), band((-1.75, 1.7, 0), (1.75, 1.7, 0), 0.1, 0.004, caps=False, ch=0)], "painted", CHALK, small=False)
    p("bench", (121.0, Y3, -180.0), a, 1.0, "#e3b9a4"); p("bench", (140.4, Y3, -183.8 - 0.4), 0.0, 1.0, "#c9dfd4"); p("flag_pole", (144.6, Y3, -186.6), 0.3); p("fog_bell", (118.9, Y3, -186.4), 0.4, 0.8); p("bicycle", (120.6, Y3, -182.0), 2.4, 0.85, TEALE); p("bicycle_lean", (145.0 - 6.6, Y3, -184.96), 0.0, 0.85, CORALLE); p("kick_scooter", (124.0, Y3, -183.4), 1.1); tree(o, 141.8, Y3, -179.6, 6.6, 2.7, 15, bloom="orange"); p("tree_ring", (141.8, Y3, -179.6)); d.spot("skola-bank", "sit", (121.1, Y3 + 0.45, -179.6), a); d.spot("skola-hage", "play", (126.0, Y3, -179.0), 0.0, "hopscotch"); d.spot("skola-mal", "play", (143.4, Y3, -178.6), a, "ball"); d.spot("skola-mal-b", "play", (140.6, Y3, -181.6), a - 0.4, "ball"); d.spot("skola-racke", "play", (134.6, Y3, -176.4), math.pi, "bars"); d.spot("skola-froken", "stand", (130.6, Y3, -184.0), 0.0)
    # boules, under a vine: six men, one opinion
    pg = At(d, 46.0, Y3, -191.6); xs_ = (-8.6, -4.4, 0.0, 4.4, 8.6); pg.add([beam((x, -0.2, z), (x, 2.55, z), 0.14, 0.14, WHITE, ch=0.015) for x in xs_ for z in (-0.6, 1.8)] + [beam((-9.0, 2.6, z), (9.0, 2.6, z), 0.12, 0.16, WHITE, ch=0.015, segs=5) for z in (-0.6, 1.8)] + [beam((x, 2.74, -1.1), (x, 2.74, 2.3), 0.07, 0.12, WHITE) for x in np.linspace(-8.8, 8.8, 13)], "timber", "#cdb08a", small=False); [pg.block(x - 0.07, x + 0.07, 0, 2.6, z - 0.07, z + 0.07, "wood") for x in xs_ for z in (-0.6, 1.8)]; pg.block(-9.0, 9.0, 2.52, 2.8, -0.68, -0.52, "wood"); pg.block(-9.0, 9.0, 2.52, 2.8, 1.72, 1.88, "wood"); h = np.random.default_rng(46)
    for i in range(104):
        spray(pg, ("leaves_a", "leaves_b", "bougain_c")[0 if i % 7 else 2] if i % 2 else "leaves_b", h.uniform(-9.0, 9.0), 2.9 + h.uniform(0, 0.24), h.uniform(-1.1, 2.3), h.uniform(0, TAU), h.uniform(0.95, 1.4), GREENS[i % 4] if i % 7 or not i % 2 else "#e9d6ff", lean=1.15 + h.normal(0, 0.25), bow=0.16, cells=(2, 2), cast=i % 3 == 0)
    for i in range(54):   # and down its sides, with what will be wine
        spray(pg, ("leaves_a", "leaves_b")[i % 2] if i % 6 else "bougain_a", h.uniform(-9.0, 9.0), 2.78, 2.38 if i % 2 else -1.12, (0.0 if i % 2 else math.pi) + h.normal(0, 0.35), h.uniform(0.5, 1.05), GREENS[i % 4] if i % 6 else "#b9a4ff", pin="top", lean=h.normal(0, 0.12), bow=0.08, cells=(2, 2), cast=False)
    o.add([beam((x0, Y3 + 0.08, z0), (x1, Y3 + 0.08, z1), 0.14, 0.2, WHITE, ch=0.015, segs=3) for x0, z0, x1, z1 in ((37.0, -188.6, 53.6, -188.6), (37.0, -185.4, 53.6, -185.4), (37.0, -188.6, 37.0, -185.4), (53.6, -188.6, 53.6, -185.4))], "timber", "#a98a66", small=False); o.add(patch((37.0, Y3 + 0.01, -185.4), (53.6, Y3 + 0.01, -185.4), (53.6, Y3 + 0.01, -188.6), (37.0, Y3 + 0.01, -188.6), (0, 1, 0)), "sand", "#f3e4c8", small=False); o.add([join([ball(0.05, WHITE, sides=8, rings=6, at=(x, Y3 + 0.06, z)) for x, z in ((49.2, -187.2), (49.7, -186.6), (48.6, -186.9), (50.1, -187.5), (41.0, -186.2))])], "metal", "#b9bfc0", gloss=0.5, small=True); o.add(ball(0.025, WHITE, sides=6, rings=5, at=(49.4, Y3 + 0.035, -187.0)), "painted", "#e7785c", small=True)
    for i, x in enumerate((38.6, 41.4, 50.0)):
        p("bench_wood", (x, Y3, -191.2), 0.0, 1.0); d.spot(f"boule-bank-{i}", "sit", (x + 0.3, Y3 + 0.45, -191.2), 0.0)
    for i, (x, z, yw) in enumerate(((40.6, -187.0, a), (39.6, -184.8, a + 0.4), (43.0, -184.7, a - 0.2), (52.6, -184.8, -a), (47.2, -189.4, 0.6))):
        d.spot(f"sg-boule-{i}", "play" if i < 2 else "stand", (x, Y3, z), yw, "boules")
    # the hotel's terrace: as if breakfast had been put off
    for i, (x, z, t) in enumerate(((-0.4, -162.2, "coral"), (5.0, -162.4, "sea"), (10.6, -162.2, "coral"), (16.6, -162.4, "sea"), (20.4, -164.8, "coral"))):
        p("table_cafe", (x, Y3, z), 0.2 * i); p("parasol_open_" + t, (x, Y3, z), 0.3 * i); p("chair_wicker", (x - 0.9, Y3, z + 0.1), a + 0.1); p("chair_wicker", (x + 0.9, Y3, z - 0.15), -a + 0.2 * (i % 2)); (p("cups", (x, Y3 + 0.74, z), i) if i % 2 == 0 else p("fruit_bowl", (x, Y3 + 0.74, z)))
        d.spot(f"hotell-bord-{i}", "sit" if i % 2 else "eat", (x - 0.9, Y3 + 0.42, z + 0.1), a + 0.1)
    for x in (2.4, 8.0, 13.6, 19.2):
        p("pot_palm", (x, Y3, -160.75), x)
    p("record_player", (3.2, Y3 + 0.74, -165.9)); p("table_wood", (3.4, Y3, -165.9)); d.spot("hotell-staden", "lean", (12.0, Y3, -160.8), 0.0); d.spot("hotell-portier", "stand", (6.4, Y3, -177.4), math.pi, "porter"); p("letter_box_wall", (6.6, Y3 + 1.35, -176.42), math.pi); p("rug", (9.8, Y2 + 0.01, -158.6), 0.0, 0.9); [p("pot_palm", (x, Y2, -159.2), x) for x in (7.6, 12.0)]; d.spot("hotell-entre", "door", (9.8, Y2, -159.3), 0.0); d.spot("hotell-koffert", "sit", (14.2, Y2 + 0.45, -159.1), 0.0); p("bench", (14.6, Y2, -159.1), 0.0, 1.0, "#6fa39b")
    # on the hotel's roof, where only the pigeons and one other person go
    y = Y3 + 9.1; p("deck_chair_sun", (15.2, y, -170.6), 0.2); p("deck_chair", (16.6, y, -170.4), -0.1); p("parasol_open_sea", (15.9, y, -171.6), 0.4); p("hammock_posts", (3.0, y, -172.6), 0.3); p("pot_agave", (18.8, y, -169.0)); p("pot_lemon", (19.4, y, -174.4)); p("pot_palm", (0.4, y, -175.0)); p("record_player", (16.0, y + 0.42, -169.6)); p("stool", (16.0, y, -169.6)); p("cool_box", (14.4, y, -170.9), 0.5, 1.0, CORALLE); p("water_tank", (9.4, y, -174.0), 0.3); p("lantern_stand", (17.6, y, -170.2)); d.lamp((17.6, y + 0.3, -170.2), power=0.7); d.spot("hotell-tak-lat", "lie", (15.2, y + 0.4, -170.6), 0.2); d.spot("hotell-tak-hang", "hammock", (3.0, y + 0.9, -172.6), 0.3)
    # the cats' house. All seven of them live here. They have never been away
    c = At(d, 163.5, Y3, -179.2); c.add(patch((-3.2, 0.02, 2.5), (3.2, 0.02, 2.5), (3.2, 0.02, -2.5), (-3.2, 0.02, -2.5), (0, 1, 0)), "planks", "#e6cfa9", along=(1, 0, 0), small=False); p("rug_round", (163.0, Y3 + 0.03, -179.0)); p("armchair", (161.4, Y3 + 0.02, -178.0), 2.2, 1.0, "#b7614d"); p("sofa", (164.6, Y3 + 0.02, -177.3), math.pi, 1.0, "#6f9f97"); p("bed", (161.2, Y3 + 0.02, -180.3), a, 0.9); p("lamp_hang", (163.4, Y3 + 2.55, -179.2), 0.0, 1.0, MUSTARD); d.lamp((163.4, Y3 + 1.6, -179.2), power=1.5); p("door_leaf", (161.12, Y3 + 0.02, -181.9), -1.3, 1.0, GREENE)
    for i in range(7):
        t = i * TAU / 7; p("cat_bowl", (163.2 + 0.72 * math.cos(t), Y3 + 0.05, -179.0 + 0.72 * math.sin(t)), t)
    d.cut("poster_katt", (166.62, Y3 + 1.6, -179.6), -a); p("picture_c", (166.64, Y3 + 1.75, -178.6), -a); d.spot("katthuset", "photo", (163.2, Y3, -180.8), 0.0, "cats"); p("cat_bowl", (142.6, Y1, -137.6)); p("cat_bowl", (143.0, Y2, -146.6))
    # by the gates out: where one sits and thinks about it
    p("bench_stone", (-35.6, Y3, -186.0 - 4.6), a); p("signpost", (-36.6, Y3, -184.9), 0.4); p("trail_sign", (-36.9, Y2, -153.6), a); p("bench", (178.6, Y2, -152.8), -a, 1.0, "#d9c7a4"); d.spot("kg-ost", "sit", (178.5, Y2 + 0.45, -152.8), -a)
    # by the tower's door: what the masons left in April
    p("sacks", (76.2, Y4, -206.2), 0.8); p("crate_long", (77.4, Y4, -217.4), 1.1); p("barrel_half", (77.3, Y4, -207.2)); p("bench_wood", (83.0 - 0.6, Y4, -207.9), 0.0); d.spot("torn-murare", "sit", (82.4, Y4 + 0.45, -207.9), 0.0); d.spot("torn-hejd", "photo", (88.4, Y4, -203.4), 0.0)


# ======================================================================
# who goes where, and what it is called
# ======================================================================
def squares(d):
    """What fills the wide places: trees older than the hotel, a walk under vines along the edge, tables."""
    o = At(d, 0, 0, 0); p = d.put; a = math.pi / 2
    for x, z, h_, r_, sd, bl in ((2.6, -152.8, 8.4, 3.3, 5, "violet"), (17.2, -153.0, 7.8, 3.1, 11, None), (99.4, -150.4, 7.4, 2.9, 21, "red"), (133.0, -150.6, 7.2, 2.9, 31, None), (-32.0, -160.0 + 2.0, 6.4, 2.4, 41, "orange"), (168.0, -150.8, 7.4, 2.9, 51, "violet")):
        p("tree_ring", (x, Y2, z), sd); tree(o, x, Y2, z, h_, r_, sd, bloom=bl); [d.spot(f"kg-trad-{sd}-{i}", "sit", (x + 0.78 * math.sin(q), Y2 + 0.45, z + 0.78 * math.cos(q)), q) for i, q in enumerate((0.2, 2.4))]
    for x, y, z, h_, r_, sd, bl in ((-36.8, Y1, -127.6, 6.9, 2.8, 61, None), (157.4, Y3, -188.4, 7.2, 3.0, 71, None)):   # at the ends the streets are as wide as squares, and there somebody has planted one too
        p("tree_ring", (x, y, z), sd); tree(o, x, y, z, h_, r_, sd, bloom=bl); [d.spot(f"trad-{sd}-{i}", "sit", (x + 0.78 * math.sin(q), y + 0.45, z + 0.78 * math.cos(q)), q) for i, q in enumerate((0.2, 2.4))]
    p("bench_wood", (-32.4, Y1, -119.55)); [p("pot_empty", (-32.4 + q, Y1 + 0.45, -119.55), q * 3, k, t) for q, k, t in ((-0.55, 0.85, "#e9b48c"), (-0.12, 0.7, "#9fc3c0"), (0.22, 0.8, "#f0ddc0"), (0.58, 0.65, "#d98a6a"))]; p("handcart", (-40.4, Y1, -128.6), 0.7); p("pot_stack", (-39.2, Y1, -129.6), 0.5)   # the potter's, out to dry
    p("ladder_3", (185.84, Y1 - 3.19, -122.5), a, 1.08); d.line("ladder", (186.0, float(ground(186.0, -122.5)) + 0.05, -122.5), (186.0, Y1 + 0.05, -122.5), -a)   # the east gate opens over a drop of three metres
    p("bench", (156.2, Y2, -161.85), 0.0, 1.0, "#d9c7a4"); d.spot("kg-bank-ost", "sit", (156.6, Y2 + 0.45, -161.85), 0.0); p("planter_stone", (153.9, Y2, -162.0), 0.0); p("planter_stone", (158.5, Y2, -162.0), 0.0); p("barrel_flowers", (151.4, Y2, -153.9), 0.3)
    p("bench", (165.2, Y3, -191.6), 0.0, 1.0, "#c9dfd4"); d.spot("sg-bank-ost", "sit", (164.8, Y3 + 0.45, -191.6), 0.0); p("planter_wood", (162.6, Y3, -191.7), 0.0, 1.0, "#6f9f97")
    p("lamp_string_10", (9.9, Y2 + 3.8, -152.9), 0.0, 1.1); [d.lamp((x, Y2 + 3.0, -152.9), power=0.9, size=0.12) for x in (6.3, 9.9, 13.5)]; p("lamp_post", (-3.0, Y2, -157.6)); d.lamp((-3.0, Y2 + 3.2, -157.6), power=1.8)   # and light to dance by
    # the walk under the vines, from the hotel's square to the shed: its beams are as good a way as the street
    for x0, x1 in ((18.0, 34.6),):
        n = 5; xs = np.linspace(x0, x1, n); zs = (-146.7, -149.1); top = Y2 + 2.7; o.add([beam((x, Y2 - 0.2, z), (x, top - 0.08, z), 0.26, 0.26, WHITE, ch=0.02, segs=2) for x in xs for z in zs], "plaster", "#f8efdf", small=False); o.add([band((x - 0.17, Y2 + 0.12, z + 0.13), (x + 0.17, Y2 + 0.12, z + 0.13), 0.24, 0.03, caps=True) for x in xs for z in zs], "flag", "#efe4d0", small=True); o.add([beam((x0 - 0.3, top, z), (x1 + 0.3, top, z), 0.2, 0.2, WHITE, ch=0.02, segs=6) for z in zs] + [beam((x, top + 0.17, zs[0] + 0.5), (x, top + 0.17, zs[1] - 0.5), 0.09, 0.15, WHITE) for x in np.linspace(x0, x1, 17)], "timber", "#c4a57e", small=False)
        [d.block(x - 0.13, x + 0.13, Y2, top - 0.1, z - 0.13, z + 0.13, "plaster") for x in xs for z in zs]; [d.block(x0 - 0.3, x1 + 0.3, top - 0.1, top + 0.24, z - 0.1, z + 0.1, "wood") for z in zs]; r = np.random.default_rng(18)
        for i in range(74):
            nm, tn = (SPRAY["magenta"] if i % 5 == 1 else ("leaves_a", GREENS[i % 4]) if i % 2 else ("leaves_b", GREENS[(i + 1) % 4])); spray(o, nm, r.uniform(x0, x1), top + 0.3 + r.uniform(0, 0.16), r.uniform(zs[1] - 0.4, zs[0] + 0.4), r.uniform(0, TAU), r.uniform(0.85, 1.3), tn, lean=1.15 + r.normal(0, 0.25), bow=0.16, cells=(2, 2), cast=i % 3 == 0)
        for i in range(44):
            nm, tn = SPRAY["magenta"] if i % 3 == 0 else ("leaves_a", GREENS[i % 4]); spray(o, nm, r.uniform(x0, x1), top + 0.1, zs[i % 2] + (0.18 if i % 2 == 0 else -0.18), (0 if i % 2 == 0 else math.pi) + r.normal(0, 0.35), r.uniform(0.5, 1.0), tn, pin="top", bow=0.08, lean=r.normal(0, 0.12), cells=(2, 2), cast=False)
        for x in (20.2, 28.4, 32.6):
            p("bench_stone", (x, Y2, -147.2), math.pi if x == 28.4 else 0.0); d.spot(f"kg-vin-{int(x)}", "sit", (x - 0.3, Y2 + 0.45, -147.2), math.pi if x == 28.4 else 0.0)
        [p("lantern_hang", (x, top - 0.12, -147.9)) for x in (22.1, 30.4)]; [d.lamp((x, top - 0.6, -147.9), power=0.9) for x in (22.1, 30.4)]
    # Kafé Klockan: its tables stand across the street, where the view is
    for i, (x, z, t) in enumerate(((103.4, -148.3, "sea"), (106.5, -149.1, None), (105.4, -152.4, "coral"))):
        p("table_cafe", (x, Y2, z), i); p("parasol_open" + ("" if t is None else "_" + t), (x, Y2, z), 0.5 * i, 1.0, MUSTARD if t is None else None); [p("chair_bistro", (x + 0.85 * math.sin(q), Y2, z + 0.85 * math.cos(q)), q + math.pi, 1.0, [TEALE, CHALK, CORALLE][(i + j) % 3]) for j, q in enumerate((0.4, 2.5, 4.6)[: 3 - i % 2])]; p(["cups", "bottles", "cups"][i], (x, Y2 + 0.74, z), i); d.spot(f"kg-kafe-{i}", "sit", (x + 0.85 * math.sin(0.4), Y2 + 0.45, z + 0.85 * math.cos(0.4)), 0.4 + math.pi)
    p("blackboard", (110.6, Y2, -155.8), 0.3); p("lamp_string_6", (109.4, Y2 + 3.5, -153.2), 0.35); d.lamp((109.4, Y2 + 2.9, -153.2), power=1.2)
    # the street's south side between the low houses: a wall with a seat, a trough, somebody's stall
    p("market_stall_sea", (92.6 + 3.2, Y2, -148.2), math.pi); p("crate_oranges", (95.2, Y2 + 0.85, -148.3), 0.1); p("crate_greens", (96.1, Y2 + 0.85, -148.3), -0.1); d.spot("kg-stand", "sell", (95.8, Y2, -147.2), math.pi, "fruit"); p("basket_fruit", (94.3, Y2, -148.6), 0.4); d.spot("kg-stand-kund", "stand", (95.4, Y2, -149.8), 0.1); p("bench", (61.8, Y2, -146.9), 0.0, 1.0, "#c9dfd4"); p("planter_stone", (70.6, Y2, -146.7), 0.0); p("planter_stone", (72.4, Y2, -146.7), 0.0); p("handcart", (152.8, Y2, -151.8), 1.9); p("moped", (139.6, Y2, -151.0), -0.6, 1.0, "#e0a75a")


def yard(d):
    """Painted by eleven pupils in one week of rain: a rose of the winds, a row of fish, the numbers."""
    o = At(d, 0, 0, 0); p = d.put; a = math.pi / 2; x, z, y = 131.4, -181.2, Y3 + 0.007; g = []; h = []
    for i in range(8):   # north is where the hill is
        t = i * TAU / 8; R = 1.75 if i % 2 == 0 else 1.1; tip = (x + math.sin(t) * R, y, z - math.cos(t) * R); w = 0.36 if i % 2 == 0 else 0.27; s1, s2 = ((x + math.sin(t + e) * w * 1.25, y, z - math.cos(t + e) * w * 1.25) for e in (-0.39, 0.39))
        for q, side in ((g, s1), (h, s2)):
            q.append(Geo([(x, y, z), tip, side], [(0, 1, 2)], (0, 1, 0), WHITE))
    for q in g + h:
        q.wind_up()
    o.add(g, "painted", "#e7785c", small=False, cast=False); o.add(h, "painted", "#f3ead8", small=False, cast=False)
    n = 40; an = np.linspace(0, TAU, n + 1); o.add(Geo([(x + math.sin(t) * r_, y, z - math.cos(t) * r_) for r_ in (1.98, 2.08) for t in an], [q for i in range(n) for q in ((i, i + 1, n + 2 + i), (i, n + 2 + i, n + 1 + i))], (0, 1, 0), WHITE), "painted", "#3f8f9c", small=False, cast=False, both=True)
    f = At(d, 146.685, Y3, -180.0, -a)   # a fish from each class, whatever colours were left
    for i, (u, v, s, c, sg) in enumerate(((-3.0, 1.55, 0.42, "#e7785c", 1), (-2.45, 0.85, 0.34, "#3f8f9c", 1), (2.35, 1.6, 0.36, "#efc14a", -1), (3.05, 1.05, 0.46, "#7f6fb0", -1), (2.45, 0.6, 0.26, "#6fae7c", -1), (-3.15, 0.42, 0.24, "#efc14a", 1), (0.0, 1.98, 0.3, "#e7785c", 1))):
        t = np.linspace(0, TAU, 15)[:-1]; b = [(u + math.cos(k) * s, v + math.sin(k) * s * 0.48, 0) for k in t]; f.add([Geo(b, [(0, k, k + 1) for k in range(1, 13)], (0, 0, 1), WHITE), Geo([(u - sg * s * 0.86, v, 0), (u - sg * s * 1.45, v + s * 0.42, 0), (u - sg * s * 1.45, v - s * 0.42, 0)], [(0, 1, 2)], (0, 0, 1), WHITE)], "painted", c, small=False, cast=False, both=True); f.at(0, 0, 0.003).add(lathe([(0.0, 0.0), (s * 0.1, 0.0)], 8, WHITE).xf(kit.RX(math.pi / 2), (u + sg * s * 0.55, v + s * 0.1, 0)), "painted", CHALK, small=True, cast=False, both=True)
    for i, bx in enumerate((126.6, 138.6)):
        p("bench", (bx, Y3, -175.1), 0.0, 1.0, ["#c9dfd4", "#e3b9a4"][i]); d.spot(f"skola-utsikt-{i}", "sit", (bx + 0.4, Y3 + 0.45, -175.1), 0.0)
    p("planter_stone", (130.0, Y3, -184.6)); p("planter_stone", (135.4, Y3, -184.6)); p("bunting_6", (128.0, Y3 + 3.3, -182.0), a, 1.0); o.add(pole((128.0, Y3 - 0.2, -178.95), (128.0, Y3 + 3.45, -178.95), 0.045, WHITE, sides=7), "timber", "#bfa27c", along=(0, 1, 0), small=False); d.block(127.94, 128.06, Y3, Y3 + 3.4, -179.0, -178.9, "wood", SMOOTH)


def long_wall(d):
    """29 m of white wall opposite a school is an invitation."""
    f = At(d, 76.96, Y3, -192.9, 0.0); X = np.linspace(0.15, 28.9, 74); top = 0.62 + 0.24 * np.sin(X * 0.62) + 0.09 * np.sin(X * 1.9 + 1); crest = top + 0.15 + 0.05 * np.sin(X * 1.3)
    for lo, hi, c in ((X * 0 + 0.05, top - 0.02, "#3f8fa6"), (top + 0.03, crest, "#9fd0cf"), (crest + 0.10, crest + 0.17, "#efc14a")):
        P = [(x, y, 0.009) for x, a_, b_ in zip(X, lo, hi) for y in (a_, b_)]; f.add(Geo(P, [q for i in range(len(X) - 1) for q in ((2 * i, 2 * i + 2, 2 * i + 3), (2 * i, 2 * i + 3, 2 * i + 1))], (0, 0, 1), WHITE), "plaster", c, small=False, cast=False, both=True)
    for i, (x, y, s_, c, sg) in enumerate(((3.4, 1.28, 0.2, "#e7785c", 1), (8.2, 1.36, 0.16, "#3f8f9c", 1), (12.6, 1.22, 0.24, "#7f6fb0", 1), (25.0, 1.32, 0.2, "#6fae7c", -1), (27.4, 1.2, 0.15, "#e7785c", -1))):   # birds, or boats: they did not agree
        f.add([Geo([(x - s_ * 1.5, y, 0.01), (x + s_ * 1.5, y, 0.01), (x + s_ * 0.9, y - s_ * 0.55, 0.01), (x - s_ * 0.9, y - s_ * 0.55, 0.01)], [(0, 3, 2), (0, 2, 1)], (0, 0, 1), WHITE), Geo([(x, y + 0.03, 0.01), (x + sg * s_ * 1.2, y + 0.03, 0.01), (x, y + s_ * 1.7, 0.01)], [(0, 1, 2)], (0, 0, 1), WHITE)], "plaster", c, small=False, cast=False, both=True)
    # and where the hill leans in under the wall, a bed with a rim one can sit on
    z = -191.2; [rampart(q, L, 0.45, seed=91, drains=0) for q, L in ((At(d, 93.4, Y3, z), 9.2), (At(d, 102.6, Y3, z, math.pi / 2), 1.7), (At(d, 93.4, Y3, z - 1.7, -math.pi / 2), 1.7))]; soil(d, 93.75, 102.25, -192.85, z - 0.36, Y3 + 0.38, 91, "flowers"); [bushy(At(d, 0, 0, 0), x, Y3 + 0.4, -192.2, 0.7, kind=k, seed=int(x)) for x, k in ((95.2, "red"), (98.4, None), (100.9, "white"))]; [d.spot(f"sg-rand-{i}", "sit", (x, Y3 + 0.5, z - 0.12), 0.0) for i, x in enumerate((96.4, 99.6))]


def sun_at(h):
    """Where the game's sun stands at that hour: the same way every day (pathOver(97, 247.5, 64) in lib/dyning/render/light.ts, up at 0.25 and down at 0.77 of the day)."""
    R = math.pi / 180; rise, down, top = 97 * R, 247.5 * R, 64 * R; mid = (rise + down) / 2; wide = math.cos((down - rise) / 2); du = math.cos(top) - wide; dy = math.sin(top); l = math.hypot(du, dy); pu, py = du / l, dy / l
    off = -py * wide; r = math.sqrt(1 - off * off); cy = off * pu; a = math.acos(-cy / (r * py)) * (2 * (h / 24 - 0.25) / 0.52 - 1); u = -off * py + r * math.cos(a) * pu; w = r * math.sin(a)
    return math.sin(mid) * u + math.cos(mid) * w, cy + r * math.cos(a) * py, -math.cos(mid) * u + math.sin(mid) * w


def sundial(d):
    """The one clock in the town that is right. The rod's shadow lies along the hour's ray and the ball's shadow ends it: reckoned, not guessed."""
    f = At(d, 69.8, Y1, -130.1, -math.pi / 2); L = 0.8; x0, y0 = 0.56, 6.14
    paint = lambda P, T, col, z: f.add(Geo([(x, y, z) for x, y in P], T, (0, 0, 1), WHITE), "plaster", col, small=False, cast=False, both=True)
    box = lambda a, b, c, e, col, z: paint([(a, c), (b, c), (b, e), (a, e)], [(0, 1, 2), (0, 2, 3)], col, z)
    line = lambda a, b, w, col, z: (lambda nx, ny: paint([(a[0] - nx, a[1] - ny), (b[0] - nx, b[1] - ny), (b[0] + nx, b[1] + ny), (a[0] + nx, a[1] + ny)], [(0, 1, 2), (0, 2, 3)], col, z))(-(b[1] - a[1]) / math.dist(a, b) * w / 2, (b[0] - a[0]) / math.dist(a, b) * w / 2)
    ring_ = lambda r, n, a0=0.0: [(x0 + math.cos(a0 + i * TAU / n) * r, y0 + math.sin(a0 + i * TAU / n) * r) for i in range(n)]
    W, B, T = 1.36, 3.76, 6.6; box(-W, W, B, T, "#3f7f96", 0.006); box(-W + 0.07, W - 0.07, B + 0.07, T - 0.07, "#fbf4e2", 0.009); box(-W + 0.12, W - 0.12, B + 0.12, T - 0.12, "#e0a94a", 0.012); box(-W + 0.14, W - 0.14, B + 0.14, T - 0.14, "#fdf7e8", 0.015)
    foot = lambda h: (lambda s: (x0 - L * s[2] / -s[0], y0 - L * s[1] / -s[0]))(sun_at(h))     # where the ball's shadow falls
    for h, name, size in ((14, "II", 0.26), (15, "III", 0.24), (16, "IIII", 0.2), (17, "V", 0.19), (18, "VI", 0.17)):
        q = foot(h); r = math.dist(q, (x0, y0)); ux, uy = (q[0] - x0) / r, (q[1] - y0) / r; line((x0 + ux * 0.27, y0 + uy * 0.27), (q[0] + ux * 0.03, q[1] + uy * 0.03), 0.028, "#386a94", 0.018)
        f.add(words(name, size, 0.012, 1).at(*((q[0] - 0.2, q[1] - 0.02) if h == 14 else (q[0] + ux * (0.06 + size * 0.5) - size * 0.12 * len(name) * (h < 16), q[1] + uy * (0.06 + size * 0.5) - size * 0.36)), 0.016), "painted", NAVY, small=True, cast=False)
    way = [foot(h) for h in np.arange(14.0, 18.3, 0.25)]; [line(a, b, 0.022, "#c8573f", 0.021) for a, b in zip(way[:-1], way[1:])]
    for i in range(16):   # the sun itself, and the rod is its nose
        a = i * TAU / 16; r = 0.33 if i % 2 == 0 else 0.27; paint([(x0 + math.cos(a - 0.15) * 0.19, y0 + math.sin(a - 0.15) * 0.19), (x0 + math.cos(a) * r, y0 + math.sin(a) * r), (x0 + math.cos(a + 0.15) * 0.19, y0 + math.sin(a + 0.15) * 0.19)], [(0, 1, 2)], "#e58d3e", 0.022)
    paint([(x0, y0)] + ring_(0.205, 20), [(0, 1 + i, 1 + (i + 1) % 20) for i in range(20)], "#f2bd45", 0.024)
    for s_ in (-1, 1):
        line((x0 + s_ * 0.095, y0 + 0.065), (x0 + s_ * 0.045, y0 + 0.07), 0.022, "#7c4a1e", 0.027)
    smile = [(x0 + math.sin(a) * 0.12, y0 - math.cos(a) * 0.12) for a in np.linspace(-0.85, 0.85, 7)]; [line(a, b, 0.018, "#7c4a1e", 0.027) for a, b in zip(smile[:-1], smile[1:])]
    for x, y, s_ in ((-0.86, 6.1, 0.13), (-0.52, 6.27, 0.09), (-0.98, 5.78, 0.08)):   # gulls
        for g in (-1, 1):
            line((x, y), (x + g * s_ * 0.55, y + s_ * 0.5), 0.02, "#6f8f9c", 0.018); line((x + g * s_ * 0.55, y + s_ * 0.5), (x + g * s_ * 1.15, y + s_ * 0.36), 0.02, "#6f8f9c", 0.018)
    m = words("JAG RÄKNAR BARA DE LJUSA", 0.15, 0.012, 1); k = 2.08 / float(m.p[:, 0].max() - m.p[:, 0].min()); m.p = m.p * [k, 1, 1]; f.add(m.at(0, B + 0.2, 0.016), "painted", NAVY, small=True, cast=False)
    f.add([rope([(x0, y0, 0.0), (x0, y0, L)], 0.021, WHITE, 6)], "metal", SOOT, small=False); f.add([ball(0.07, WHITE, sides=10, rings=7, at=(x0, y0, L))], "metal", "#d9a441", small=False)
    d.put("bench", (69.36, Y1, -130.9), -math.pi / 2, 1.0, "#e3b9a4"); d.spot("tg-solur", "sit", (69.36, Y1 + 0.45, -130.5), -math.pi / 2); d.put("pot_geranium", (69.42, Y1, -132.3))


def garden(d):
    """The hotel's garden round the pool: two lawns, a walk between them, palms, and beds along the wall."""
    o = At(d, 0, 0, 0); y = Y3; p = d.put
    lawn = lambda x0, x1, z0, z1: (d.add([patch((a, y + 0.035, f), (b, y + 0.035, f), (b, y + 0.035, e), (a, y + 0.035, e), (0, 1, 0)) for a, b in zip(ticks(x0, x1)[:-1], ticks(x0, x1)[1:]) for e, f in zip(ticks(z0, z1)[:-1], ticks(z0, z1)[1:])], "grass", "#d6e6a6", small=False, longest=99.0), o.add([beam((x0 - 0.06, y + 0.02, z), (x1 + 0.06, y + 0.02, z), 0.14, 0.12, WHITE, ch=0.015, segs=5) for z in (z0, z1)] + [beam((x, y + 0.02, z0), (x, y + 0.02, z1), 0.14, 0.12, WHITE, ch=0.015, segs=4) for x in (x0, x1)], "flag", "#efe4d0", small=False))
    lawn(-36.9, -30.2, -190.6, -188.0); lawn(-19.4, -5.6, -174.4, -164.6); lawn(-36.9, -31.0, -169.2, -163.4)
    # joints: the deck was cast in squares
    for x in np.arange(-34.6, -4.0, 3.4):
        for z0, z1 in ((-177.6, -162.4), (-193.0, -188.6)):
            o.add(quad((x - 0.018, y + 0.004, z1), (x + 0.018, y + 0.004, z1), (x + 0.018, y + 0.004, z0), (x - 0.018, y + 0.004, z0)), "forest", "#8d8069", small=True, cast=False)
    for z in np.arange(-191.0, -163.0, 3.4):
        for x0, x1 in ((-37.4, -29.2), (-10.9, -3.2)) if -188.4 < z < -178.4 else ((-37.4, -3.2),):
            o.add(quad((x0, y + 0.004, z + 0.018), (x1, y + 0.004, z + 0.018), (x1, y + 0.004, z - 0.018), (x0, y + 0.004, z - 0.018)), "forest", "#8d8069", small=True, cast=False)
    # beds along the edge, and what the gardener left when they stopped paying him
    for x0, x1, sd in ((-37.0, -31.4, 3), (-19.2, -13.4, 4), (-12.2, -5.0, 5)):
        z0, z1 = -163.6, -162.45; o.add([beam((x0, y + 0.18, z0), (x1, y + 0.18, z0), 0.18, 0.36, WHITE, ch=0.02, segs=3), beam((x0, y + 0.18, z0), (x0, y + 0.18, z1), 0.18, 0.36, WHITE, ch=0.02), beam((x1, y + 0.18, z0), (x1, y + 0.18, z1), 0.18, 0.36, WHITE, ch=0.02)], "flag", "#efe4d0", small=False); d.block(x0 - 0.09, x1 + 0.09, y, y + 0.34, z0 - 0.09, z1, "earth"); d.add(patch((x0, y + 0.33, z1), (x1, y + 0.33, z1), (x1, y + 0.33, z0), (x0, y + 0.33, z0), (0, 1, 0)), "forest", "#c9b196", small=False, longest=99.0); r = np.random.default_rng(sd)
        for x in np.arange(x0 + 0.5, x1 - 0.2, 0.62):
            q = int(r.integers(6)); [spray(o, ["big_leaf", "fern", "flowers_a", "flowers_b", "big_leaf", "grass_b"][q], x + r.normal(0, 0.08), y + 0.3, (z0 + z1) / 2 + r.normal(0, 0.18), r.uniform(0, TAU) + e, r.uniform(0.8, 1.25), pin="foot", lean=0.12, cells=(3, 3)) for e in (0.0, 2.1)]
    for x, z, h_, sd, le in ((-10.4, -169.4, 7.4, 3, 0.10), (-16.8, -166.8, 6.2, 8, 0.07), (-34.6, -165.4, 7.8, 5, 0.08), (-35.2, -189.4, 6.8, 12, 0.09), (-6.4, -186.2, 6.6, 15, 0.05), (-29.0, -190.4, 5.6, 21, 0.12)):
        palm(o, x, y, z, h_, sd, le)
    for x, z, k in ((-3.75, -192.2, "white"), (-13.8, -172.8, "magenta"), (-7.0, -166.4, "white"), (-32.2, -168.4, "orange"), (-31.2, -189.6, "magenta")):
        bushy(o, x, y, z, 0.8, kind=k, seed=int(x * 7), dense=1.6)
    p("pot_palm", (-23.4, y, -166.2), 0.4); p("pot_palm", (-20.6, y, -166.4), 1.9); p("stone_lantern", (-24.0, y, -172.6)); d.lamp((-24.0, y + 0.95, -172.6), power=0.9); p("stone_lantern", (-20.2, y, -174.9)); d.lamp((-20.2, y + 0.95, -174.9), power=0.9); p("lamp_post", (-29.6, y, -176.9)); d.lamp((-29.6, y + 3.2, -176.9), power=1.7); p("lamp_post", (-7.4, y, -176.8)); d.lamp((-7.4, y + 3.2, -176.8), power=1.7)


def people(d):
    N = d.named
    N("trappgrand", "Trappgränd", 66, -122, 44, "Stair Lane. There used to be a lane as well."); N("klockgatan", "Klockgatan", 62, -154, 44, "Bell Street. One hears it. One does not set one's watch by it."); N("skolgatan", "Skolgatan", 82, -186, 40, "School Street. Eleven pupils, and a view for five hundred.")
    N("klocktornet", "Klocktornet", TX, TZ, 15, "The bell tower. Right twice a day, nobody knows when."); N("skalen", "Skålen", -20, -181, 19, "The bowl. A pool until 1986. Dry humour ever since."); N("hotell-utsikten", "Hotell Utsikten", 10, -167, 13, "Hotel View. Nineteen rooms, one guest, and he only came to fix the sign.")
    N("soluret", "Soluret", 69, -130.1, 4, "The sundial. The one clock in town that is right. It takes the evenings off."); N("kapellet", "Kapellet", 102, -132, 6, "The chapel. Seats fourteen and a boat."); N("skolan", "Skolan", 132, -183, 13, "The school. Closed when the waves are good, which is in the timetable."); N("tvatten", "Tvätten", 26, -130, 8, "The wash house. Four basins. Everything comes out here."); N("krukmakaren", "Krukmakaren", -37, -116, 8, "The potter. All of it leaks a little, and none of it on purpose."); N("skradderiet", "Skrädderiet", 53, -154, 6, "The tailor. He measures everybody and says nothing.")
    # where they stroll: every line begins or ends in another
    W = d.walk; t = Y1; k = Y2; s = Y3
    main1 = [(-45.6, -120.0), (-29.0, -123.4), (-20.0, -123.6), (-10.0, -123.6), (1.5, -123.6), (10.0, -124.3), (17.6, -124.8), (27.0, -124.4), (38.0, -124.2), (50.0, -124.8), (62.0, -125.2), (66.0, -127.6), (72.0, -124.6), (78.0, -123.4), (88.0, -122.9), (96.6, -123.2), (106.8, -123.2), (109.2, -124.6), (117.0, -124.4), (126.0, -124.2), (130.0, -124.0), (139.0, -123.8), (147.0, -120.8), (155.4, -121.0), (162.0, -124.4), (172.0, -124.2), (184.6, -122.5)]
    W([(x, t, z) for x, z in main1]); W([(x, t, -110.75) for x in (-44, -20, 0, 20, 38, 60, 78, 90, 102, 116, 130, 150, 172, 184)])
    for x, z in ((-20, -123.6), (38, -124.2), (78, -123.4), (130, -124.0), (172, -124.2)):
        W([(x, t, -110.0), (x, t, -110.75), (x, t, z)])
    W([(102, t, -110.0), (102, t, -110.75), (99.0, t, -116.0), (96.6, t, -123.2)]); W([(102, t, -110.75), (105.2, t, -116.0), (106.8, t, -123.2)]); W([(102.0, t, -121.6), (102.0, t, -126.4), (102.0, t + 0.02, -130.6)]); W([(96.6, t, -123.2), (102.0, t, -121.6), (106.8, t, -123.2)]); W([(150, t, -110.75), (147.8, t, -118.0), (147.0, t, -120.8)])
    W([(1.5, t, -123.6), (1.5, t, -127.1), (1.5, t + 3.4, -133.9), (1.5, t + 3.4, -134.4), (1.5, k, -141.1), (1.5, k, -147.0), (1.5, k, -153.6)]); W([(66.0, t, -127.6), (66.0, t, -133.1), (66.0, k, -145.4), (66.0, k, -155.0)])
    for x, ze in ((109.2, -155.0), (126.0, -155.2)):
        W([(x, t, -124.4 if x < 120 else -124.2), (x, t, -132.3), (x, t + 3.4, -138.5), (x, t + 3.4, -139.9), (x, k, -146.2), (x, k, ze)])
    main2 = [(-39.5, -155.9), (-20.0, -156.4), (-7.0, -156.2), (1.5, -153.6), (9.8, -154.4), (22.0, -154.8), (30.0, -154.0), (40.0, -154.9), (46.9, -155.0), (60.0, -155.2), (66.0, -155.0), (75.3, -155.2), (84.0, -154.9), (91.0, -152.6), (99.0, -154.4), (109.2, -155.0), (121.0, -155.2), (126.0, -155.2), (138.0, -155.4), (146.0, -156.6), (158.0, -156.0), (180.4, -155.8)]
    W([(x, k, z) for x, z in main2]); W([(-7.0, k, -156.2), (-6.2, k, -160.9), (-13.3, k + 3.8, -160.9), (-14.8, k + 3.8, -160.9), (-21.4, s, -160.9), (-22.2, s, -164.8)])
    for x, z0, z1, zm in ((46.9, -156.9, -170.95, -184.4), (75.3, -159.45, -173.5, -184.4), (121.0, -159.45, -173.5, -183.9)):
        W([(x, k, -155.0 if x < 50 else -155.2), (x, k, z0 + 0.2), (x, k + 3.8, z0 - 6.5), (x, k + 3.8, z0 - 7.5), (x, s, z1 - 0.2), (x, s, zm if x != 121 else -176.0)] + ([(116.6, s, -178.0), (116.6, s, -184.4)] if x == 121 else []))
    main3 = [(-38.0, -183.0), (-34.2, -188.6), (-33.6, -176.4), (-35.4, -172.6), (-35.5, -168.4), (-33.6, -166.7), (-22.2, -164.8), (-8.0, -165.0), (-2.2, -178.6), (4.0, -183.4), (10.0, -180.4), (24.0, -182.6), (36.0, -183.6), (46.9, -184.4), (56.4, -184.6), (75.3, -184.4), (92.0, -185.4), (105.6, -186.0), (109.5, -187.1), (113.4, -186.3), (116.6, -184.4), (130.0, -183.4), (138.0, -182.9), (143.6, -183.6), (147.4, -185.1), (158.4, -184.6), (177.4, -183.9)]
    W([(x, s, z) for x, z in main3[2:]]); W([(-38.0, s, -183.0), (-34.2, s, -183.0), (-33.6, s, -176.4)]); W([(4.0, s, -183.4), (1.4, s, -186.6), (4.0, s, -192.0)]); W([(75.3, s, -184.4), (75.3, s, -187.1), (75.3, s + 3.75, -193.8), (75.3, s + 3.75, -194.9), (75.3, Y4, -201.6), (75.3, Y4, -204.4), (85.0, Y4, -205.6), (97.0, Y4, -206.4), (99.0, Y4, -214.0)]); W([(85.0, Y4, -205.6), (85.0, Y4, -209.6), (85.6, Y4 + 0.02, -211.0)]); W([(163.0, s, -184.45), (161.62, s, -183.2), (161.62, s, -181.0), (162.6, s, -180.6)]); W([(10.0, s, -180.4), (8.0, s, -177.6)]); W([(-2.2, s, -178.6), (-2.3, s, -166.4), (4.0, s, -164.6), (20.6, s, -165.9)])
    # who stands about
    S = d.spot; a = math.pi / 2; T = 0
    for i, (id_, kind, x, y, z, yaw) in enumerate((
        ("tg-prat-1", "talk", -24.8, t, -121.6, 1.2), ("tg-prat-2", "talk", -23.6, t, -121.2, -1.9), ("tg-katt", "photo", 141.6, t, -136.0, 2.6), ("tg-dorr-a", "door", -9.9, t, -122.0, math.pi), ("tg-dorr-b", "door", 52.4, t, -127.8, 0.0), ("tg-dorr-c", "door", 87.7, t, -119.4, math.pi), ("tg-dorr-d", "door", 164.6, t, -126.8, 0.0), ("tg-stod-a", "lean", 47.0, t, -122.6 - 4.4, 0.0), ("tg-stod-b", "lean", 113.0, t, -127.2, 0.0), ("tg-stod-c", "lean", 6.2, t, -126.2, 0.3), ("tg-utsikt-a", "stand", 34.8, t, -110.6, 0.0), ("tg-utsikt-b", "photo", 86.6, t, -110.6, 0.1), ("tg-utsikt-c", "lean", -31.0, t, -110.6, 0.0), ("tg-utsikt-d", "stand", 164.0, t, -110.6, -0.2), ("tg-stad", "work", 126.4, t, -127.6, 2.0), ("tg-trapp-a", "sit", 0.7, t + 1.55, -130.0, 0.0), ("tg-trapp-b", "sit", 110.0, t + 1.2, -134.4, 0.0), ("tg-prat-3", "talk", 99.4, t, -124.8, 0.9), ("tg-prat-4", "talk", 100.3, t, -124.1, -2.2), ("tg-kapell", "stand", 103.4, t, -125.6, math.pi), ("tg-fontan", "sit", 100.67, t + 0.5, -117.8, -1.09), ("tg-fontan-b", "sit", 103.13, t + 0.5, -117.52, 0.86), ("tg-ring", "sit", 149.4, t + 0.45, -122.9, -0.9), ("tg-ring-b", "sit", 150.66, t + 0.45, -123.81, 2.13), ("tg-odla", "work", 178.4, t, -118.6, a), ("tg-glas", "stand", 62.6, t, -119.8, 0.4),
        ("kg-prat-1", "talk", 28.4, k, -156.6, 1.0), ("kg-prat-2", "talk", 29.4, k, -156.2, -2.0), ("kg-verkstad", "work", 30.4, k, -159.8, math.pi), ("kg-moped", "work", -13.6, k, -158.6, -1.2), ("kg-dorr-a", "door", -33.5, k, -153.8, math.pi), ("kg-dorr-b", "door", 43.0, k, -156.4, 0.0), ("kg-dorr-c", "door", 79.1, k, -154.0, math.pi), ("kg-dorr-d", "door", 111.7 - 3.0, k, -156.0, 0.0), ("kg-dorr-e", "door", 130.3, k, -156.6, 0.0), ("kg-skraddare", "stand", 53.0, k, -155.4, 0.0), ("kg-kund", "talk", 53.8, k, -154.6, 3.6), ("kg-utsikt-a", "lean", -15.7, k, -133.3, 0.0), ("kg-utsikt-b", "lean", 82.6, k, -133.3, 0.0), ("kg-utsikt-c", "photo", 48.0, k, -133.3, 0.0), ("kg-utsikt-d", "lean", 106.4, k, -133.3, 0.0), ("kg-utsikt-e", "stand", 30.0, k, -134.8, 0.0), ("kg-mur", "sit", 61.4, k + 0.45, -146.9, 0.0), ("kg-ring", "sit", 60.02, k + 0.45, -158.56, 3.36), ("kg-ring-b", "sit", 59.58, k + 0.45, -157.33, -0.93), ("kg-automat", "stand", 104.6, k, -160.9, math.pi), ("kg-trapp", "sit", 76.0, k + 1.2, -161.6, 0.0), ("kg-stod-a", "lean", 88.4, k, -155.9, 0.0), ("kg-stod-b", "lean", 126.0, k, -156.7, 0.4), ("kg-prat-3", "talk", 145.0, k, -155.4, 0.8), ("kg-prat-4", "talk", 146.0, k, -154.6, 3.9), ("kg-odla", "work", 142.0, k + 2.5, -165.0, 0.3), ("kg-apelsin", "photo", 6.0, k, -151.4, math.pi), ("kg-dans", "dance", 33.0, k, -155.2, 0.4), ("kg-dans-b", "dance", 34.0, k, -154.6, -2.7),
        ("sg-prat-1", "talk", 26.0, s, -181.4, 1.0), ("sg-prat-2", "talk", 27.1, s, -181.0, -2.1), ("sg-dorr-a", "door", 17.2, s, -185.2, 0.0), ("sg-dorr-b", "door", 62.9, s, -183.6, math.pi), ("sg-dorr-c", "door", 85.6 - 3.0, s, -183.2, math.pi), ("sg-dorr-d", "door", 64.5, s, -188.8, 0.0), ("sg-stod", "lean", 70.6, s, -188.9, 0.0), ("sg-basang", "sit", 109.2, s + 0.7, -183.0, 0.0), ("sg-basang-b", "stand", 111.6, s, -183.6, -1.2), ("sg-grind", "lean", 112.0, s, -191.4, 0.4), ("sg-utsikt", "photo", 35.0, s, -174.3, 0.0), ("sg-trapp", "sit", 74.6, s + 1.0, -189.2, 0.0), ("sg-bad-a", "sit", -20.0, s + 0.1, -179.0, math.pi), ("sg-bad-b", "talk", -14.9, s, -178.6, 2.6), ("sg-bad-c", "stand", -9.6, HOUSE_Y + 0.05, -183.8, -a), ("sg-bad-d", "dance", -26.6, s, -188.2, 0.6), ("sg-bad-e", "lean", -30.0, s, -162.9, 0.0), ("sg-bad-f", "lean", -8.4, s, -162.9, 0.0), ("sg-tak", "sit", 60.0, s + 0.45, -166.6, 0.0), ("sg-tak-b", "photo", 62.4, s, -164.0, 0.1), ("sg-katt", "stand", 165.2, s, -183.4, math.pi), ("sg-stig", "stand", 175.6, s, -186.0, a),
        ("av-prat-1", "talk", 95.0, Y4, -207.4, 0.9), ("av-prat-2", "talk", 96.0, Y4, -206.8, -2.2), ("av-rand", "lean", 100.6, Y4, -202.4, 0.0))):
        S(id_, kind, (x, y, z), yaw)
    for id_, who, x, y, z, yaw in (("skola-prat", "Fröken Lind", 130.6, s, -182.8, math.pi), ("torn-prat", "Klockar-Anders", 82.4, Y4, -206.7, math.pi), ("hotell-prat", "Hotell Utsikten", 6.4, s, -178.6, 0.0)):   # a step in front of whom one has a word with (content/people.ts)
        S(id_, "talk", (x, y, z), yaw, who)
    p = d.put; p("bench", (60.0, s, -166.8), 0.0, 1.0, "#c9dfd4"); p("table_cafe", (61.6, s, -169.4)); p("chair_bistro", (61.6, s, -170.2), 0.0, 1.0, CORALLE); p("chair_bistro", (62.4, s, -169.2), -a, 1.0, TEALE); p("parasol_open_sea", (61.6, s, -169.4), 0.3); p("pot_lemon", (58.2, s, -164.4)); p("pot_agave", (62.8, s, -164.5)); p("pot_fern", (58.0, s, -172.8))


def build(only=None):
    FEET.clear(); HOUSES.clear(); RUNS.clear(); dig(); d = District("town_high", seed=5); d.inward = 0.05; d.glare = 2.6
    trappgrand(d); klockgatan(d); skolgatan(d); over_the_stair(d); chapel(d); hotel(d); pool(d); tower(d); clocks(d); scaffold(d); wire(d); furniture(d, None); climbs(d); between(d); wash_house(d); across(d, 91.0, 4.2, Y2, -156.9, -148.4, 3.6, OCHRE, TEALE, 66); across(d, 137.2, 3.4, Y1, -126.9, -120.7, 3.35, CLAY, GREENE, 67); on_the_roofs(d); poolside(d); klocktornet(d); skalen(d); flowers(d); signs(d); pipes(d); corners(d); people(d); squares(d); garden(d); wires(d); yard(d); figs(d); bowl(d); long_wall(d); sundial(d); n = [3]; [facade(h, n) for h in HOUSES]; rooftops(d); pavings(d)
    doors = [q[1] for q in d.props if q[0].startswith("door_")]
    d.props = [q for q in d.props if q[0] != "bin_ash" or all(math.hypot(q[1][0] - p[0], q[1][2] - p[2]) > 0.6 or abs(q[1][1] - p[1]) > 1 for p in doors)]   # no dustbin on a doorstep
    return d


if __name__ == "__main__":
    import time
    t0 = time.time(); d = build(); print("built", round(time.time() - t0, 1), sum(len(q["t"]) for q in d.parts), "triangles")
    if "--look" in sys.argv:
        out = sys.argv[sys.argv.index("--look") + 1]
        d.look((62, 60, -40), (66, 12, -150), out, (1280, 720), 12); print("looked", round(time.time() - t0, 1))
    else:
        d.finish(out_dir(), int(os.environ.get("RAYS", "56"))); print("finished", round(time.time() - t0, 1))
