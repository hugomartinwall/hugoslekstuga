"""
Surferdude: the loose things that make a place lived in.

    python scripts/dyning/blender/props.py                                          all of them: OUT/props.raw and OUT/props.json
    ... props.py --look OUT.jpg --only barrel,crate,... [--night] [--wall] [--cam 0,1.6,4]     a row of them, as the player sees them
    ... props.py --list PROPS.md [SHEETS_DIR]                                        the list for whoever builds with them

Each is built round its own origin: foot on y = 0, front to +z (the table
LIST says what is otherwise), and is put up by name by the districts,
`d.put("barrel", (x, y, z), yaw, scale, tint)`, so one good chair is seen
two hundred times. What he bumps into comes along with it (`t.box`,
`t.hull`): plain blocks with clean edges, because he stands on them.

What makes a thing look used is done once for all of them, in T.add: dirt
from the ground up, sun on what looks up, no two boards of one colour. The
rest is each thing's own: a slat that is gone, a leg that was mended.
"""
import argparse
import zlib

from kit import *  # noqa: F401,F403
from kit import BOUNCE, FABRICS, HOLDS, SMOOTH, District, Geo, Hand, TAU, colour, grid_split, out_dir
import kit
from places import chain

import numpy as np
import math
import os
import sys

V = lambda *a: np.array(a, float)
UP = V(0, 1, 0)

# ----------------------------------------------------------------------
# colours: what is told apart by its name in the text below. Each is multiplied into its layer.
# ----------------------------------------------------------------------
WHITE = "#f4eee0"      # painted, a summer ago
IRON = "#23262a"
STEEL = "#8d9296"
TINNY = "#b9bcb6"      # galvanised
BRASS = "#c79a3e"
BRONZE = "#8a6a35"
COPPER = "#b4683c"
RUST = "#7d4527"
OAK = "#d9b98c"        # on timber (light brown): nearly as it is
WARM = "#c99f6e"
DARKWOOD = "#7c5a3f"
GREY = "#a89f92"       # wood that has been out
CLAY = "#c06a41"
CLAY2 = "#a95836"
CORAL = "#e8694a"
SEA = "#2f8f8c"
SUN = "#eeb440"
CREAM = "#f3e6c9"
SKY = "#6fa9c4"
NAVY = "#24405a"
BLUE = "#2c62a8"
LEAF = "#4f7f35"
LEAF2 = "#6f9a43"
LEAF3 = "#335d2e"
PINK = "#d9447a"
RED = "#c2352b"
STONE = "#cfc4b0"
SOIL = "#4a3424"
STRAW = "#d8b56a"
CANE = "#c89a5a"
TAR = "#1b1a1a"
PAPER = "#efe7d3"


# ----------------------------------------------------------------------
# shapes
# ----------------------------------------------------------------------
def _template():
    """A block with its edges taken off, told once: which corner each point sits at, along which axis it faces, and the triangles."""
    sg = np.array([(i, j, k) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)], float)
    vid = lambda s, a: (int(s[0] > 0) * 4 + int(s[1] > 0) * 2 + int(s[2] > 0)) * 3 + a
    S = np.repeat(sg, 3, 0); A = np.tile(np.arange(3), 8); face, edge, corner = [], [], []
    for a in range(3):
        b, c = (a + 1) % 3, (a + 2) % 3
        for s in (-1, 1):
            q = []
            for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                v = [0, 0, 0]; v[a], v[b], v[c] = s, x, y; q.append(vid(v, a))
            face += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
        for sb in (-1, 1):       # the edges that run along a
            for sc in (-1, 1):
                q = []
                for sa, ax in ((-1, b), (1, b), (1, c), (-1, c)):
                    v = [0, 0, 0]; v[a], v[b], v[c] = sa, sb, sc; q.append(vid(v, ax))
                edge += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
    for s in sg:
        corner.append(tuple(vid(s, a) for a in range(3)))
    return S, A, np.array(face), np.array(edge), np.array(corner)


_S, _A, _FACE, _EDGE, _CORNER = _template()


ROUND = 0.003        # how far off round a round thing may be, metres. Nobody sees less from a step away, and there are hundreds of them.
_lathe, _ball = lathe, ball


def sides_for(r, most):
    """As many sides as something that thick needs, and never more than were asked for."""
    n = 3 if r <= ROUND * 1.6 else math.ceil(math.pi / math.acos(1 - ROUND / r)); return int(min(most, max(n, 4 if r > ROUND * 1.6 else 3)))


def lathe(prof, sides, col, *a, inside=False, **kw):
    """As places.lathe, with the sides a thing of that size needs. A disc looks up its axis, a hollow shape out; inside: what is seen is its inner side (a tub, a rim)."""
    r = float(np.max(np.abs(np.asarray(prof, float)[:, 0]))) * max(kw.get("squash", (1, 1))); part = abs(kw.get("a1", TAU) - kw.get("a0", 0.0)) / TAU
    if isinstance(col, str) or np.ndim(col) == 1:      # what its outline has too much of
        prof = fewer(prof, min(0.0022, 0.0008 + 0.011 * r))
    g = _lathe(prof, max(2, min(sides, math.ceil(sides_for(r, 99) * part))) if part < 0.999 else sides_for(r, sides), col, *a, **kw); q = np.asarray(prof, float); disc = np.ptp(q[:, 1]) < 0.03 * q[:, 0].max() and min(q[0, 0], q[-1, 0]) < 1e-9 < max(q[0, 0], q[-1, 0])
    if inside or disc and g.n[:, 1].sum() < 0:
        g.n = -g.n; g.t = g.t[:, ::-1]
    return g


def ball(r, col, m="wood", sides=10, rings=6, at=(0, 0, 0), squash=(1, 1, 1)):
    n = sides_for(r * max(squash), 99); return _ball(r, col, m, min(sides, max(4, n)), min(rings, max(3, math.ceil(n * 0.5))), at, squash)


def block(h, F, at, col, ch=0.005, wear=None, taper=1.0, ends=True):
    """Half sizes h along the axes F (rows), about `at`. wear: the colour its edges have come to. taper: how much is left at the far end of the third axis.
    Thin sticks are plain, long boards have their long edges eased, only what is thick has all of them eased: the rest nobody sees."""
    h = np.asarray(h, float); c = min(ch, h.min() * 0.8); o = np.argsort(h); mid, L = h[o[1]] * 2, int(o[2]); plain = mid < (0.024 if wear is None else 0.018) or ch < 0.0016 or (wear is None and h.min() < 0.0125 and h[L] < 0.23); long = not plain and (h.min() * 2 < 0.045 or h[L] > 4 * h[o[1]]); P = _S * (h - c); P[np.arange(24), _A] = _S[np.arange(24), _A] * h[_A]
    if plain:
        P = _S * h
    elif long:
        P[:, L] = _S[:, L] * h[L]; P[_A == L] = _S[_A == L] * h
    if taper != 1.0:
        k = 1 + (taper - 1) * (P[:, 2:3] + h[2]) / (2 * h[2]); P[:, :2] *= k
    N = np.zeros((24, 3)); N[np.arange(24), _A] = _S[np.arange(24), _A]; E = np.zeros((0, 3), int) if plain else _EDGE[8 * L:8 * L + 8] if long else np.concatenate([_EDGE, _CORNER])
    if wear is None or plain:
        g = Geo(P, np.concatenate([_FACE, E]), N, col)
    else:
        t2 = E; p2 = P[t2.ravel()]; n2 = np.repeat(unit(N[t2].sum(1)), 3, 0); i2 = np.arange(len(p2)).reshape(-1, 3)
        u, inv = np.unique(np.round(np.concatenate([p2 * 1e5, n2 * 1e3], 1)), axis=0, return_inverse=True); inv = inv.ravel(); first = np.zeros(len(u), int); first[inv] = np.arange(len(p2))
        g = join([Geo(P, _FACE, N, col), Geo(p2[first], inv[i2], n2[first], colour(wear))])
    F = np.asarray(F, float)
    g.p = g.p @ F + np.asarray(at, float); g.n = unit(g.n @ F)
    if np.linalg.det(F) < 0:
        g.t = g.t[:, ::-1]
    return g


def frame_of(a, b, up=UP):
    t = unit(np.asarray(b, float) - np.asarray(a, float)); up = np.asarray(up, float)
    if abs(np.dot(unit(up), t)) > 0.98:
        up = V(0, 0, 1) if abs(t[2]) < 0.9 else V(1, 0, 0)
    s = unit(np.cross(up, t)); return np.stack([s, np.cross(t, s), t])


def stick(a, b, w, h, col, ch=0.005, wear=None, up=UP, taper=1.0):
    """A sawn or forged bar from a to b, w across and h along `up`."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    return block((w / 2, h / 2, np.linalg.norm(b - a) / 2), frame_of(a, b, up), (a + b) / 2, colour(col), ch, wear, taper)


def bx(x0, x1, y0, y1, z0, z1, col, ch=0.006, wear=None):
    return block(((x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2), np.eye(3), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), colour(col), ch, wear)


def aim(g, a, b, up=UP):
    """What was turned about the y axis from y = 0 up, now from a towards b."""
    F = frame_of(a, b, up); M = np.stack([F[0], F[2], -F[1]], 1)
    return g.xf(M, a)


def rod(a, b, r, col, sides=8, r2=None, ch=0.003):
    """A round bar; the ends of a thick one are eased."""
    L = float(np.linalg.norm(np.asarray(b, float) - np.asarray(a, float))); r2 = r if r2 is None else r2; ch = min(ch, r * 0.5, r2 * 0.5)
    return aim(lathe([(0, 0), (r - ch, 0), (r, ch), (r2, L - ch), (r2 - ch, L), (0, L)] if max(r, r2) > 0.016 else [(0, 0), (r, 0), (r2, L), (0, L)], sides, colour(col)), a, b)


def fewer(path, much):
    """A line without the points that say nothing new (Douglas and Peucker)."""
    path = np.asarray(path, float); keep = {0, len(path) - 1}; todo = [(0, len(path) - 1)]
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        d = path[b] - path[a]; q = path[a + 1:b] - path[a]; l = float(d @ d); off = np.linalg.norm(q - np.outer(np.clip(q @ d / l, 0, 1) if l > 1e-12 else np.zeros(len(q)), d), axis=1); k = int(np.argmax(off))
        if off[k] > much:
            keep.add(a + 1 + k); todo += [(a, a + 1 + k), (a + 1 + k, b)]
    return path[sorted(keep)]


def tube(path, r, col, sides=6, cap=True, turns=0.0):
    """A pipe or a rope along points; its own uv runs along it, metres (use uv='own')."""
    path = np.asarray(path, float); sides = sides_for(float(np.max(r)), sides)
    if np.ndim(r) == 0 and (isinstance(col, str) or np.ndim(col) == 1) and len(path) > 2:
        path = fewer(path, max(0.0012, 0.12 * float(r)))
    k = len(path); t, S, U = frames(path); r = np.broadcast_to(np.asarray(r, float), (k,)); q = sides + 1
    a = np.arange(q) / sides * TAU; run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    n = S[:, None] * np.cos(a)[None, :, None] + U[:, None] * np.sin(a)[None, :, None]; p = path[:, None] + n * r[:, None, None]
    uv = np.stack([np.broadcast_to(a / TAU * max(0.05, TAU * r.mean()), (k, q)) + turns * run[:, None], np.repeat(run[:, None], q, 1)], -1)
    i = np.arange(k - 1)[:, None] * q; j = np.arange(sides)[None]; A, B, D, E = i + j, i + j + 1, i + q + j + 1, i + q + j
    tri = [np.stack([A, B, D], -1).reshape(-1, 3), np.stack([A, D, E], -1).reshape(-1, 3)]; c = np.asarray(colour(col) if isinstance(col, str) else col, float)
    c = np.repeat(np.broadcast_to(c, (k, 3))[:, None], q, 1).reshape(-1, 3); g = [Geo(p.reshape(-1, 3), np.concatenate(tri), n.reshape(-1, 3), c, uv=uv.reshape(-1, 2))]
    if cap:
        for e, s in ((0, -1), (k - 1, 1)):
            g.append(Geo(p[e], [(0, x, x + 1) for x in range(1, sides - 1)], t[e] * s, c[e * q], uv=uv[e]))
    return join(g)


def torus(R, r, col, m="paint", n=18, k=7, at=(0, 0, 0), M=None):
    """A ring lying flat: its axis is y."""
    n, k = max(5, sides_for(R + r, n)), sides_for(r, k); a = np.arange(n) / n * TAU; b = np.arange(k) / k * TAU; out = np.stack([np.cos(a), a * 0, np.sin(a)], 1)[:, None]; nn = out * np.cos(b)[None, :, None] + np.sin(b)[None, :, None] * V(0, 1, 0); p = out * R + nn * r
    i = np.arange(n)[:, None] * k; i2 = (np.arange(n)[:, None] + 1) % n * k; j = np.arange(k)[None]; j2 = (j + 1) % k; A, B, D, E = i + j, i + j2, i2 + j2, i2 + j
    g = Geo(p.reshape(-1, 3), np.concatenate([np.stack([A, B, D], -1).reshape(-1, 3), np.stack([A, D, E], -1).reshape(-1, 3)]), nn.reshape(-1, 3), colour(col) if isinstance(col, str) else col, m); return g.xf(np.eye(3) if M is None else M, at)


def smoothline(pts, n=6):
    """A bent line through points (Catmull-Rom), n steps between two."""
    P = np.asarray(pts, float); Q = np.concatenate([[2 * P[0] - P[1]], P, [2 * P[-1] - P[-2]]]); out = []
    for i in range(1, len(Q) - 2):
        a, b, c, d = Q[i - 1:i + 3]
        for s in np.arange(n) / n:
            out.append(0.5 * (2 * b + (c - a) * s + (2 * a - 5 * b + 4 * c - d) * s * s + (3 * b - a - 3 * c + d) * s ** 3))
    return np.array(out + [P[-1]])


def arc(c, r, a0, a1, n=8, X=(1, 0, 0), Y=(0, 1, 0)):
    a = np.linspace(a0, a1, n + 1); return np.asarray(c, float) + r * (np.cos(a)[:, None] * np.asarray(X, float) + np.sin(a)[:, None] * np.asarray(Y, float))


def curl(c, r0, r1, a0, turns, n=14, X=(1, 0, 0), Y=(0, 1, 0)):
    s = np.linspace(0, 1, n + 1); a = a0 + turns * TAU * s; r = r0 + (r1 - r0) * s
    return np.asarray(c, float) + (r * np.cos(a))[:, None] * np.asarray(X, float) + (r * np.sin(a))[:, None] * np.asarray(Y, float)


def loft(loops, col, closed=True, angle=38, caps=(False, False)):
    """Skin over loops of points (all with as many), hard where it bends hard."""
    L = [np.asarray(q, float) for q in loops]; n = len(L[0]); p = np.concatenate(L); m = n if closed else n - 1; t = []
    for i in range(len(L) - 1):
        for j in range(m):
            a, b = i * n + j, i * n + (j + 1) % n; t += [(a, b, b + n), (a, b + n, a + n)]
    for e, on in ((0, caps[0]), (len(L) - 1, caps[1])):
        if on:
            t += [tuple(e * n + np.array(q if e else q[::-1])) for q in fan(L[e])]
    if caps[0] and caps[1]:           # a solid: whichever way round its loops were written, its skin is outside
        q = p[np.asarray(t)] - p.mean(0); t = [w[::-1] for w in t] if np.einsum("ij,ij->", q[:, 0], np.cross(q[:, 1], q[:, 2])) < 0 else t
    P, T_, N, src = shade(p, t, angle); c = np.asarray(colour(col) if isinstance(col, str) else col, float)
    if c.ndim == 2:
        c = np.repeat(c[:, None], n, 1).reshape(-1, 3)[src]
    g = Geo.__new__(Geo); g.p, g.t, g.n = P, T_, N; k = len(P); g.c = np.broadcast_to(c, (k, 3)).copy(); g.w = np.zeros((k, 2)); g.uv = np.zeros((k, 2)); g.e = np.zeros(k); g.kin = np.zeros(k, int); g.m = "wood"; g.whole = False
    return g


def fan(loop):
    from mathutils.geometry import tessellate_polygon
    return [tuple(q) for q in tessellate_polygon([[tuple(v) for v in loop]])]


def plate(loop, n, col):
    """A flat piece with that outline, facing n."""
    return Geo(loop, fan(loop), n, colour(col))


def extrude(outline, d, F=None, at=(0, 0, 0), col=(1, 1, 1), ch=0.0, both=True):
    """An outline (x, y) given thickness d towards +z, both faces eased by ch; F turns it, at moves it."""
    q = np.asarray(outline, float); area = np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]); q = q if area > 0 else q[::-1]
    e = np.roll(q, -1, 0) - q; nn = unit(np.stack([e[:, 1], -e[:, 0]], 1)); m = unit(nn + np.roll(nn, 1, 0)); cosm = np.clip((m * nn).sum(1), 0.35, 1)[:, None]; inner = q - m / cosm * ch
    z = lambda a, y: np.concatenate([a, np.full((len(a), 1), y)], 1); parts = []
    rows = [z(inner, 0), z(q, ch), z(q, d - ch), z(inner, d)] if ch > 0 else [z(q, 0), z(q, d)]
    parts.append(loft(rows, col, True, 30)); parts.append(plate(rows[-1], (0, 0, 1), col))
    if both:
        parts.append(plate(rows[0], (0, 0, -1), col))
    g = join(parts)
    if F is not None:
        g.xf(np.asarray(F, float), at)
    else:
        g.at(*at)
    return g


def grid(f, nu, nv, col, w=None):
    """A cloth: f(u, v) says where, 0..1 each. w(u, v): how far the wind takes it."""
    u, v = np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1); P = np.array([[f(a, b) for b in v] for a in u], float)
    c = col(np.array([[(a, b) for b in v] for a in u])) if callable(col) else colour(col); g = sheet(P, c); g.sway = np.zeros(len(g.p)) if w is None else np.array([[w(a, b) for b in v] for a in u], float).ravel()
    return g


def striped(f, n, cuts, cols, way="v", per=1, w=None):
    """A cloth in stripes, each of one colour and sharp at its edges. way: across them. cuts: where they begin and end, 0..1. n: points along them."""
    out = []
    for a, b, c in zip(cuts[:-1], cuts[1:], cols):
        q = (lambda u, v, a=a, b=b: (u, a + (b - a) * v)) if way == "v" else (lambda u, v, a=a, b=b: (a + (b - a) * u, v)); out.append(grid(lambda u, v: f(*q(u, v)), n if way == "v" else per, per if way == "v" else n, c, None if w is None else lambda u, v: w(*q(u, v))))
    return out


def only(g, faces):
    """The part of a thing that those faces make."""
    t = g.t[faces]; use = np.unique(t); new = np.full(len(g.p), -1); new[use] = np.arange(len(use)); o = g.copy(); o.t = new[t]
    for k in ("p", "n", "c", "w", "uv", "e", "kin"):
        setattr(o, k, getattr(g, k)[use].copy())
    return o


def seen(g, *ways, much=0.35):
    """The thing without what looks away: the backs of what stands on a shelf (0, 0, -1), the undersides of what lies on a table (0, -1, 0)."""
    e = g.p[g.t]; n = unit(np.cross(e[:, 1] - e[:, 0], e[:, 2] - e[:, 0])); k = np.ones(len(n), bool)
    for w in ways or ((0, 0, -1), (0, -1, 0)):
        k &= n @ np.asarray(w, float) < much
    return only(g, k)


def flat_ring(R, w, n, col, at=(0, 0, 0), M=None):
    """A ring out of sheet, facing +z: for what is too thin to be round."""
    a = np.arange(n) / n * TAU; d = np.stack([np.cos(a), np.sin(a), a * 0], 1); i = np.arange(n); j = (i + 1) % n; g = Geo(np.concatenate([d * (R - w / 2), d * (R + w / 2)]), np.concatenate([np.stack([i, i + n, j + n], 1), np.stack([i, j + n, j], 1)]), (0, 0, 1), colour(col)); return g.xf(np.eye(3) if M is None else M, at)


def fine(g, longest):
    """More points, for light and dirt to lie on."""
    p, t, (n, c, w, uv) = grid_split(g.p, g.t, [g.n, g.c, g.w, g.uv], longest); o = g.copy(); o.p, o.t, o.n, o.c, o.w, o.uv = p, t, unit(n), c, w, uv; o.e = np.zeros(len(p)); o.kin = np.zeros(len(p), int); return o


def blade(root, way, length, wide, col, bend=0.5, fold=0.25, segs=3, tip=None, up=UP, shape=(0.35, 1.0, 0.85, 0.0), roll=0.0):
    """One leaf: it leaves `root` along `way`, bends down by `bend`, is folded along its middle. Its sway grows to the tip."""
    way = unit(np.asarray(way, float)); side = np.cross(up, way); side = unit(side) if np.linalg.norm(side) > 1e-3 else V(1, 0, 0); s = np.linspace(0, 1, segs + 1); p = np.asarray(root, float); mids = [p]; d = way
    if roll:
        side = rot(way, roll) @ side
    for i in range(segs):
        d = unit(d - UP * bend / segs * (1.2 if i else 0.6)); mids.append(mids[-1] + d * length / segs)
    mids = np.array(mids); wd = np.interp(s, np.linspace(0, 1, len(shape)), shape) * wide / 2; T_ = np.gradient(mids, axis=0); nn = unit(np.cross(T_, side))
    P = np.stack([mids - side * wd[:, None] + nn * (fold * wd)[:, None], mids, mids + side * wd[:, None] + nn * (fold * wd)[:, None]], 1)
    c = colour(col); c = np.repeat(np.linspace(c, c if tip is None else colour(tip), segs + 1)[:, None], 3, 1); g = sheet(P, c)
    g.sway = np.repeat(s[:, None] ** 1.5, 3, 1).ravel(); return g


def bunch(leaves, sway=1.0):
    """Leaves or cloths as one, their wind with them."""
    g = join(leaves); g.whole = True; g.sway = np.concatenate([getattr(q, "sway", np.zeros(len(q.p))) for q in leaves]) * sway; return g


def scatter_ball(h, n, r, squash=(1, 1, 1), low=-0.3):
    """Places on a round bush, evenly: (points, ways out)."""
    i = np.arange(n) + 0.5; y = 1 - (1 - low) * i / n; a = i * math.pi * (3 - math.sqrt(5)) + h.u(0, TAU); q = np.sqrt(np.maximum(0, 1 - y * y)); d = np.stack([q * np.cos(a), y, q * np.sin(a)], 1)
    return d * r * np.asarray(squash) * (1 + h.g(0.08, n))[:, None], d


# ----------------------------------------------------------------------
# one thing while it is being made
# ----------------------------------------------------------------------
def _wound(g):
    g.wind_up(); return g


Geo.wound = _wound


class T:
    def __init__(s, d, k, name):
        s.d, s.k, s.name = d, k, name; s.h = Hand(zlib.crc32(name.encode()) & 0xFFFF); s.pts, s.fcs, s.fab = [], [], []; s.stack = [(np.eye(3), np.zeros(3))]
        s.foot, s.dirt, s.noise, s.sun = 0.16, 0.42, 0.055, 0.10     # how high the ground's dirt reaches, how dark; how uneven; how bleached from above
        s.lo, s.hi = np.full(3, 1e9), np.full(3, -1e9); s.lights = []

    # what follows is built as if it stood at the origin, and set down there
    def at(s, x=0, y=0, z=0, yaw=0.0, M=None):
        return _At(s, V(x, y, z), RY(yaw) if M is None else np.asarray(M, float))

    def age(s, g):
        p, c = g.p, g.c
        if s.noise:
            c *= (1 + s.noise * fbm(p * 2.3 + s.k * 7.1, 2, 5) + s.noise * 0.6 * vnoise(p * 9.0 + s.k, 9))[:, None]
        if s.sun:
            k = s.sun * np.clip(g.n[:, 1] * 0.8 + g.n[:, 0] * 0.45, 0, 1); grey = c.mean(1, keepdims=True); c += ((c * 0.55 + grey * 0.45) * 1.28 - c) * k[:, None]
        if s.dirt and s.foot:
            k = s.dirt * (1 - smooth(0, s.foot, p[:, 1])) * (0.75 + 0.5 * vnoise(p * 6 + 3.3, 4)); k = np.clip(k, 0, 1)[:, None]; c += (c * colour("#6b5236") * 1.25 - c) * k
        np.clip(c, 0, 1, out=c)

    def add(s, what, layer, tint=None, raw=False, along=None, sway=None, longest=1.1, turn=True, **kw):
        for g in (what if isinstance(what, (list, tuple)) else [what]):
            if g is None:
                continue
            if isinstance(g, (list, tuple)):
                s.add(g, layer, tint, raw, along, sway, longest, turn, **kw); continue
            w = getattr(g, "sway", None) if sway is None else sway; g = g.copy(); M, o = s.stack[-1]; e = g.p[g.t]; g.t = g.t[np.linalg.norm(np.cross(e[:, 1] - e[:, 0], e[:, 2] - e[:, 0]), axis=1) > 1e-10]
            if tint is not None:
                g.c[:] = colour(tint)
            what_ = layer
            if layer == "metal" and len(g.c) and any(np.abs(np.median(g.c, 0) - colour(q)).max() < 0.06 for q in (BRASS, BRONZE)):      # brass does not rust
                what_ = "plaster"; kw = {**kw, "gloss": max(0.6, kw.get("gloss", 0.0))}
            g.xf(M, o); a = None if along is None else M @ np.asarray(along, float)
            if turn and kw.get("both") and kw.get("mat", "land") == "land":      # a cloth shows both its sides, but the light on it is reckoned for one: the upper one, else the one in front, else the outer
                e = g.p[g.t]; q = np.cross(e[:, 1] - e[:, 0], e[:, 2] - e[:, 0]); A = q.sum(0) / max(1e-12, np.linalg.norm(q, axis=1).sum()); way = A[1] if abs(A[1]) > 0.25 else A[2] if abs(A[2]) > 0.25 else np.einsum("ij,ij->", q, e.mean(1) - g.p.mean(0))
                if way < 0:
                    g.n = -g.n; g.t = g.t[:, ::-1]
            if not raw:
                s.age(g)
            s.lo = np.minimum(s.lo, g.p.min(0)); s.hi = np.maximum(s.hi, g.p.max(0))
            s.d.add(g, what_, None, along=a, sway=w, longest=longest, group=s.k, **kw)
        return s

    # wood and iron by the piece: its grain runs along it
    def stick(s, a, b, w, h, layer, col, ch=0.005, wear=None, up=UP, taper=1.0, tone=0.06, **kw):
        g = stick(a, b, w, h, s.h.tone(colour(col), tone, 0.02) if tone else col, ch, wear, up, taper); kw.setdefault("longest", 2.4 if max(w, h) <= 0.09 else 1.7 if max(w, h) < 0.25 else 1.1)
        return s.add(g, layer, along=np.asarray(b, float) - np.asarray(a, float), **kw)

    def rod(s, a, b, r, layer, col, sides=8, r2=None, **kw):
        kw.setdefault("longest", 1.1 if r > 0.05 else 2.6); return s.add(rod(a, b, r, col, sides, r2), layer, along=np.asarray(b, float) - np.asarray(a, float), **kw)

    def tube(s, path, r, layer, col, sides=6, cap=True, turns=0.0, **kw):
        return s.add(tube(path, r, col, sides, cap, turns), layer, uv="own", **kw)

    def nails(s, pts, n=(0, 0, 1), r=0.005, col="#2a2522"):
        n = unit(np.asarray(n, float)); x = unit(np.cross(n, (0.3, 0.9, 0.2))); y = np.cross(n, x); g = []
        for p in pts:
            p = np.asarray(p, float) + n * 0.0012; g.append(Geo([p + x * r, p + y * r, p - x * r, p - y * r], [(0, 1, 2), (0, 2, 3)], n, colour(col)))
        return s.add(join(g), "metal", raw=True, cast=False) if g else s

    def leaves(s, gs, sway=0.35, layer="plaster", gloss=0.22, **kw):
        return s.add(bunch(gs, sway), layer, both=True, gloss=gloss, **kw)

    def cut(s, name, at, yaw=0.0, **kw):
        """Something out of the cut-out picture, at home in this thing: a leaf, a net, a poster (see District.cut)."""
        District.cut(_Here(s), name, at, yaw, **kw); return s

    def crop(s, name, part, w, h, at, tint="#ffffff", gloss=0.0):
        """A piece of something in the cut-out picture, flat, facing +z: part is (left, foot, right, top) of it, 0..1."""
        u0, v0, u1, v1, *_ = kit.CUT[name]; a, b, c, d = part; x, y, z = at; g = Geo([(x - w / 2, y - h / 2, z), (x + w / 2, y - h / 2, z), (x + w / 2, y + h / 2, z), (x - w / 2, y + h / 2, z)], [(0, 1, 2), (0, 2, 3)], (0, 0, 1), (1, 1, 1), uv=[(u0 + (u1 - u0) * p, v0 + (v1 - v0) * q) for p, q in ((a, b), (c, b), (c, d), (a, d))])
        return s.add(g, "plaster", tint, True, longest=0.5, uv="own", mat="cut", gloss=gloss)

    def frond(s, name, path, wide, fold=0.0, tint="#ffffff", sway=0.4, side=None, taper=None):
        """One leaf of the cut-out picture laid along a bent line, foot to tip; folded along its middle by `fold` of its half width."""
        u0, v0, u1, v1, *_ = kit.CUT[name]; P = np.asarray(path, float); n = len(P); k = np.linspace(0, 1, n); run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); run /= run[-1]; D = unit(np.gradient(P, axis=0))
        S = np.cross(D, UP) if side is None else np.broadcast_to(np.asarray(side, float), D.shape); S = unit(S - D * (S * D).sum(1, keepdims=True)); N = np.cross(S, D); N = np.where((N[:, 1:2] < 0) & (np.abs(N[:, 1:2]) > 0.02), -N, N); w = np.full(n, wide) if taper is None else wide * np.interp(run, np.linspace(0, 1, len(taper)), taper)
        Q = np.stack([P + S * (w * x)[:, None] + N * (fold * w * abs(x))[:, None] for x in (-0.5, 0.0, 0.5)], 1); uv = np.stack([np.stack([np.full(n, u0 + (u1 - u0) * (x + 0.5)), v0 + (v1 - v0) * run], 1) for x in (-0.5, 0.0, 0.5)], 1)
        g = sheet(Q, (1, 1, 1), uv=uv); g.n = np.where(((g.n * np.repeat(N, 3, 0)).sum(1) < 0)[:, None], -g.n, g.n); g.wind_up()
        return s.add(g, "cloth", tint, True, sway=np.repeat(run ** 1.4, 3) * sway, longest=99.0, uv="own", mat="cut", both=True, small=True)

    def glass(s, g, tint="#cfe3df", gloss=1.0, both=False):
        return s.add(g, "plaster", tint, raw=True, mat="glass", gloss=gloss, cast=False, both=both)

    # ------------------------------ what it is to him
    def hard(s, p, t, fabric="wood", hold=0):
        M, o = s.stack[-1]; p = np.asarray(p, float) @ M.T + o; k = sum(len(q) for q in s.pts); s.pts.append(p); s.fcs.append(np.asarray(t, int) + k); s.fab += [FABRICS.index(fabric) + hold] * len(t); return s

    def box(s, x0, x1, y0, y1, z0, z1, fabric="wood", hold=0, yaw=0.0):
        g = kit.slab(x0, x1, y0, y1, z0, z1)
        if yaw:
            m = V((x0 + x1) / 2, 0, (z0 + z1) / 2); g.at(*-m).xf(RY(yaw), m)
        return s.hard(g.p, g.t, fabric, hold)

    def hull(s, pts, fabric="wood", hold=0):
        from scipy.spatial import ConvexHull
        p = np.asarray(pts, float); h = ConvexHull(p); t = h.simplices.copy(); f = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]); bad = (f * h.equations[:, :3]).sum(1) < 0; t[bad] = t[bad][:, ::-1]; use = np.unique(t); new = np.full(len(p), -1); new[use] = np.arange(len(use))
        return s.hard(p[use], new[t], fabric, hold)

    def drum(s, r, y0, y1, fabric="wood", hold=0, sides=8, x=0.0, z=0.0, r2=None):
        a = (np.arange(sides) + 0.5) / sides * TAU; k = 1 / math.cos(math.pi / sides) * 0.985; r2 = r if r2 is None else r2
        return s.hull(np.concatenate([np.stack([x + np.cos(a) * r * k, np.full(sides, y0), z + np.sin(a) * r * k], 1), np.stack([x + np.cos(a) * r2 * k, np.full(sides, y1), z + np.sin(a) * r2 * k], 1)]), fabric, hold)

    def light(s, x, y, z):
        """Where the district's own lamp goes; it is used for the pictures."""
        s.lights.append((x, y, z)); return s


class _Here:
    """Lets District.cut add to a thing instead of a place."""
    def __init__(s, t):
        s.t = t

    def add(s, g, layer, tint, **kw):
        s.t.add(g, layer, tint, True, **kw); return s


class _At:
    def __init__(s, t, o, M):
        s.t, s.o, s.M = t, o, M

    def __enter__(s):
        M, o = s.t.stack[-1]; s.t.stack.append((M @ s.M, o + M @ s.o)); return s.t

    def __exit__(s, *_):
        s.t.stack.pop()


MAKE = {}


def thing(*names, **variants):
    """Says which name(s) a function makes. thing(crate_a=dict(kind="a"), ...) makes one of each with those arguments."""
    def put(f):
        for n in names:
            MAKE[n] = (f, {})
        for n, a in variants.items():
            MAKE[n] = (f, a)
        return f
    return put


# ----------------------------------------------------------------------
# the list: name | size | what is solid | what it is
# ----------------------------------------------------------------------
LIST = """
# Openings | Front to +z. **z = 0 is the outer face of the wall, x = 0 the middle, y = 0 the sill (windows) or the threshold (doors).** Two of each: the plain name stands in a HOLE of the size given, in a wall 0.35 thick, and has its own dark or lit room 0.8 m deep behind it (keep that free); `NAME_flat` is for a wall WITHOUT a hole: all of it stands in front of the wall, 0.09 to 0.17 (the shop 0.21), sill and all. Everything has a casing that covers the edge of the hole. Windows are lit after dark; `_dark` ones never. Shutters and doors are white: give a tint.
window_tall | 0.9 x 1.3 hole | its sill: hands hold, 0.12 deep | sash window, two leaves, curtains behind. Also `window_tall_dark`, `window_tall_flat`, `window_tall_flat_dark`
window_small | 0.6 x 0.9 hole | its sill | one leaf, four panes. Also `_dark`, `_flat`, `_flat_dark`
window_round | 0.8 hole, round, y = 0 its lowest point | - | a cross in it. Also `_dark`, `_flat`, `_flat_dark`
window_shop | 2.4 x 1.8 hole | sill he can stand on, 0.2 deep | mullions, a shelf with nothing on it behind (put things there: z -0.55..-0.2, y 0.02). Also `_dark`, `_flat`, `_flat_dark`
window_arch | 0.9 x 1.7 hole, round top | its sill | for chapel, hotel, school. Also `_dark`, `_flat`, `_flat_dark`
shutters_tall_open | 1.96 x 1.3 | - | both leaves flat on the wall; same place as its window. Tint them
shutters_tall_half | 1.8 x 1.3 x 0.42 | - | standing out a little, not both the same
shutters_tall_shut | 1.0 x 1.3 | - |
shutters_small_open | 1.36 x 0.9 | - |
shutters_small_half | 1.3 x 0.9 x 0.3 | - |
shutters_small_shut | 0.7 x 0.9 | - |
door_plain | 1.0 x 2.15 hole | shut: wall | boards, iron hinges, a latch. Tint it. Also `door_plain_flat`
door_panel | 1.0 x 2.15 hole | shut: wall | panels, a brass knob, a letter slot, a light above it. Also `_flat`
door_half | 1.0 x 2.15 hole | shut to him; the ledge at 1.05 can be held | the upper half stands open against the wall (to x 1.52), a lit room behind. Also `_flat`
door_double | 1.6 x 2.3 hole | shut: wall | two leaves with glass. Also `_flat`
door_garage | 2.6 x 2.3 hole | shut: wall | boards, a small door in it. Also `_flat`
door_frame | 1.0 x 2.15 hole | - | the frame alone, for a doorway he walks through (wall 0.35)
door_leaf | 0.94 x 2.1 x 0.05 | a thin wall | a door by itself, both sides good: hinge at the origin, it runs along +x: turn it open with yaw
doorstep | 1.3 x 0.17 x 0.42 | stone | y = 0 the street, z = 0 the wall
balcony_iron_16 | 1.6 x 1.0 x 0.9 | floor, rail 1.0 high (edge to hold) | **y = 0 is its floor**, z = 0 the wall. 0.3 under it, 1.0 over it
balcony_iron_26 | 2.6 x 1.0 x 0.9 | same | with a pot and a cloth over the rail
balcony_wood_16 | 1.6 x 1.0 x 0.95 | same | turned posts, wood. White: tint
balcony_wood_26 | 2.6 x 1.0 x 0.95 | same |
awning_24 | 2.4 x 0.75 x 1.3 | cloth, BOUNCE | **y = 0 is its top edge on the wall** (put it 2.6 to 3 over the street), 0.5 lower in front. White cloth: tint it
awning_24_coral | same | same | striped with white, as it is. Also `awning_24_sea`, `awning_24_sun`
awning_36 | 3.6 x 0.8 x 1.5 | cloth, BOUNCE | 0.55 lower in front
awning_36_coral | same | same | striped. Also `awning_36_sea`, `awning_36_sun`
sign_bracket | 0.05 x 0.45 x 0.95 | - | iron arm, z = 0 the wall, y = 0 the arm; two hooks at z 0.3 and 0.8
sign_hang | 0.05 x 0.75 x 0.95 | - | the arm with an empty board 0.62 x 0.45 (its middle at y -0.38, z 0.55, its faces at x +-0.022): put the painted sign on it. Tint it
sign_board_24 | 2.4 x 0.5 x 0.07 | - | board on the wall, y = 0 its lower edge, face at z 0.07. Tint it
sign_board_12 | 1.2 x 0.4 x 0.06 | - | same, face at z 0.06
# Street | Foot on y = 0, in the middle. What one sits on is sat on looking towards +z.
lamp_post | 0.5 x 3.6 x 0.5 | thin iron post | cast iron, one lantern. Light at y 3.2
lamp_post_double | 1.5 x 3.9 x 0.5 | thin iron post | two arms along x. Lights at x +-0.6, y 3.3
lamp_post_wood | 0.45 x 2.47 x 0.4 | thin wooden post | for paths, yards and the beach: a squared post, a lantern under two boards
lamp_wall | 0.3 x 0.55 x 0.6 | - | z = 0 the wall, y = 0 where it is fixed (2.6 over the street). Light at y -0.12, z 0.42
lamp_string_6 | 6.0 x 0.5 | - | **y = 0 is the height of its two ends (x +-3)**, it sags 0.45; nine bulbs. Along x
lamp_string_10 | 10 x 0.9 | - | ends x +-5, sags 0.8, fourteen bulbs
bench | 1.8 x 0.85 x 0.62 | seat 0.45, back 0.85: stand, vault | iron and boards. Tint the boards
bench_stone | 1.6 x 0.45 x 0.46 | stone |
bench_wood | 1.6 x 0.45 x 0.3 | wood | no back; goes with table_wood
table_cafe | 0.7 x 0.74 x 0.7 | top 0.74 | round, iron foot, stone top
table_wood | 1.6 x 0.74 x 0.8 | top 0.74 | long table, mended
chair_bistro | 0.42 x 0.86 x 0.48 | seat 0.45 | folding, slats. White: tint it
chair_wood | 0.44 x 0.9 x 0.46 | seat 0.45 | kitchen chair. White: tint it
chair_wicker | 0.62 x 0.82 x 0.62 | seat 0.42 | cane, arms round it
stool | 0.36 x 0.45 x 0.36 | seat 0.45 | three legs
stool_bar | 0.38 x 0.75 x 0.38 | seat 0.75 | iron, round seat. Tint it
parasol_open | 2.7 x 2.55 x 2.7 | cloth, BOUNCE, 2.1 to 2.45 up; thin pole | White cloth: tint it. Goes over table_cafe
parasol_open_coral | same | same | striped with white. Also `parasol_open_sea`
parasol_shut | 0.3 x 2.6 x 0.3 | thin pole | tint it
blackboard | 0.62 x 1.0 x 0.55 | 0.95 high | stands on the pavement, chalk on both sides (a fish, a cup)
pot_geranium | 0.5 x 0.62 x 0.5 | pot 0.32 | round clay pot, red flowers
pot_agave | 0.8 x 0.65 x 0.8 | pot 0.3 | wide clay bowl
pot_lemon | 1.1 x 2.0 x 1.1 | tub 0.45 | square wooden tub, lemon tree with lemons
pot_fern | 0.95 x 1.05 x 0.95 | pot 0.6 | tall clay urn
pot_palm | 1.5 x 1.95 x 1.5 | pot 0.55 | blue glazed jar, a young palm
pot_herbs | 0.75 x 0.36 x 0.24 | - | old tins on a board: for sills and steps
pot_empty | 0.36 x 0.34 x 0.36 | pot | clay. Tint it
pot_stack | 0.7 x 0.55 x 0.45 | - | empty clay pots, one broken
window_box | 0.9 x 0.42 x 0.24 | - | y = 0 its foot, z = 0 the wall: under a window (sill -0.28) or on a rail
planter_wood | 1.2 x 0.75 x 0.45 | box 0.45 | white boards: tint. Flowers and grass
planter_stone | 1.6 x 0.95 x 0.6 | box 0.5: sit, stand | low hedge
tree_ring | 1.9 x 0.45 x 1.9 | ring 0.45 high, 0.3 wide | round stone seat, open in the middle (1.3) for a tree or a palm
fountain | 3.4 x 2.3 x 3.4 | rim 0.5 high, 0.34 wide; column | eight sides, water at 0.38, a stone wave on top
fountain_wall | 1.2 x 1.6 x 0.6 | basin 0.6 | z = 0 the wall. A fish that spouts, blue tiles
water_pump | 0.4 x 1.3 x 0.75 | thin | iron, a stone under the spout
barrel | 0.62 x 0.92 x 0.62 | 0.92: vault, stand | oak and iron
barrel_lying | 0.62 x 0.68 x 0.95 | 0.62 | on two chocks, along z, a tap in front
barrel_half | 0.64 x 0.42 x 0.64 | 0.4 | a tub, empty
barrel_flowers | 0.8 x 0.85 x 0.8 | 0.4 | the tub with flowers
crate | 0.6 x 0.32 x 0.42 | 0.32 | slats, empty. Tint it
crate_oranges | 0.6 x 0.4 x 0.42 | 0.32 | also `crate_lemons`, `crate_greens`
crate_bread | 0.6 x 0.42 x 0.42 | 0.32 | loaves
crate_fish | 0.6 x 0.36 x 0.42 | 0.3 | silver fish on ice
crate_bottles | 0.46 x 0.34 x 0.34 | 0.3 | twelve bottles
crate_stack | 0.66 x 0.98 x 0.5 | 0.98 | three crates, crooked. Tint it
crate_big | 1.0 x 1.0 x 1.0 | 1.0: vault, stand | a shipping crate with corner boards
crate_long | 1.7 x 0.6 x 0.7 | 0.6 | same family
sack | 0.5 x 0.72 x 0.4 | - | tied up
sack_open | 0.52 x 0.55 x 0.5 | - | coffee beans
sacks | 1.3 x 0.62 x 0.85 | 0.5 | a heap of five
basket | 0.52 x 0.4 x 0.4 | - | woven, a handle
basket_fruit | 0.52 x 0.46 x 0.4 | - |
broom | 0.35 x 1.45 x 0.35 | - | **leans on a wall at z = 0**
bucket | 0.3 x 0.42 x 0.3 | - | tin. Tint it
bicycle | 0.55 x 1.05 x 1.8 | 0.9 high, thin | on its stand, heads +z. A basket. Tint the frame
bicycle_lean | 1.8 x 1.05 x 0.5 | same | **leans on a wall at z = 0**, along x
handcart | 0.95 x 0.95 x 1.9 | bed 0.6 | two wheels, stands on its leg, handles to +z
moped | 0.68 x 1.05 x 1.75 | 0.75 | our own make, heads +z. Tint it
moped_flak | 1.0 x 1.05 x 2.3 | bed 0.62 | the kind with a load bed in front. Tint it
kick_scooter | 0.46 x 0.95 x 1.1 | - | wood and iron, on its stand
letter_box | 0.3 x 1.3 x 0.45 | thin | on a post, a flag up: for a house by itself. Tint it
letter_box_wall | 0.36 x 0.5 x 0.24 | - | z = 0 the wall, y = 0 its middle (1.35 up). The town's
bin | 0.45 x 0.9 x 0.45 | 0.9 | slats round a tin
bin_ash | 0.52 x 0.75 x 0.5 | 0.72 | tin, a lid askew
washing_line_a | 5.0 x 1.25 | - | **y = 0 is the height of its ends (x +-2.5)**, along x: sheets
washing_line_b | 5.0 x 1.1 | - | shirts, trousers, a dress
washing_line_c | 5.0 x 0.8 | - | towels, socks, one small shirt
clothes_rack | 1.3 x 1.65 x 0.5 | thin bar | shirts on hangers
mirror | 0.62 x 1.75 x 0.45 | thin | stands by itself, faces +z
aerial_a | 1.0 x 1.7 x 1.2 | - | fishbone. All that stands on roofs goes 0.5 below y = 0
aerial_b | 0.9 x 1.4 x 0.3 | - | bent, somebody helped it with wire
dish | 0.8 x 0.95 x 0.6 | - | looks up to +z
chimney_a | 0.75 x 1.35 x 0.6 | 1.3, top to stand on | plaster, a hat of tiles
chimney_b | 0.62 x 1.6 x 0.62 | 1.2, edge to stand on | brick, a clay pot
chimney_c | 0.32 x 1.7 x 0.32 | thin | tin pipe with a hat
water_tank | 1.5 x 2.6 x 1.5 | 2.45: legs, top | round wooden tank on a timber stand
water_tank_low | 1.25 x 1.05 x 0.85 | 1.0: vault, stand | tin, a tap, a mended seam
roof_hatch | 0.95 x 0.5 x 1.05 | 0.45 | shut
skylight | 1.25 x 0.5 x 1.0 | 0.4 | glass, lit after dark
vent | 0.36 x 0.75 x 0.36 | - | turns in the wind, or did
solar_panel | 1.1 x 0.75 x 1.0 | slope he can stand on | faces +z
ladder_3 | 0.46 x 3.0 x 0.14 | - (add your own `line`) | **upright against a wall at z = 0**, rungs at z 0.12
ladder_5 | 0.46 x 5.0 x 0.14 | - (add your own `line`) |
cat_bowl | 0.22 x 0.06 x 0.22 | - | milk. The cat is elsewhere
watering_can | 0.25 x 0.34 x 0.5 | - |
market_stall | 2.4 x 2.5 x 1.6 | table 0.85; roof cloth, BOUNCE, 2.15 to 2.45 | sold over its front, +z. Striped coral. Also `market_stall_sea`
# Harbour |
boat_row | 1.35 x 0.62 x 3.7 | benches 0.4, sides 0.55 | bow to +z, y = 0 under its keel: afloat, put it 0.15 under the water. Tint its outside
boat_row_up | 1.35 x 0.58 x 3.7 | back 0.55: stand | keel up on two poles. Tint it
dinghy_trolley | 1.4 x 1.15 x 3.6 | 0.95 | sailing dinghy without its mast, on two wheels, covered. Tint it
fish_boxes | 0.85 x 0.95 x 1.2 | 0.9 | a stack of the harbour's own
net_heap | 1.7 x 0.6 x 1.4 | 0.4 | net, floats
net_rack | 2.4 x 1.9 x 0.7 | HOLDS: he climbs it, 1.85 | a net hung to dry, along x
buoy_ball | 0.5 x 0.6 x 0.5 | - | tint it
buoy_can | 0.45 x 1.0 x 0.45 | 0.7 | iron, a ring on top. Tint it
buoy_spar | 0.35 x 2.2 x 0.35 | - | a float with a stick and a flag
anchor | 0.9 x 1.25 x 0.45 | 0.9 | **leans on a wall at z = 0**, a bit of chain
bollard | 0.36 x 0.5 x 0.36 | 0.48 | iron, a rope round it
rope_coil | 0.75 x 0.24 x 0.75 | - |
oars | 0.5 x 2.5 x 0.6 | - | **lean on a wall at z = 0**, two
lifebuoy | 0.75 x 0.75 x 0.14 | - | z = 0 the wall, y = 0 its middle
lifebuoy_post | 0.8 x 1.75 x 0.3 | thin | ring, board and line on a post
crab_pot | 0.72 x 0.42 x 0.5 | 0.4 | tarred net on hoops
crab_pots | 1.5 x 0.86 x 0.65 | 0.82 | a stack of five
crane_hand | 0.7 x 3.1 x 2.8 | post, arm he can stand on: top 2.85 | arm to +z, hook at z 2.2. A `bar` line: (0, 2.72, 0.5) to (0, 2.72, 2.2)
fuel_pump | 0.55 x 1.55 x 0.42 | 1.5 | from when it was cheap. Tint it
fender_tyre | 0.62 x 1.1 x 0.22 | - | z = 0 the quay, **y = 0 its rope's upper end**
mooring_post | 0.3 x 1.2 x 0.3 | 1.15, thin | goes 1.5 below y = 0
fish_scales | 0.45 x 0.95 x 0.35 | - | hangs: y = 0 its hook
fish_rack | 2.4 x 2.1 x 0.9 | posts; bar on top | split fish drying, along x
# Surf |
board_rack_6 | 3.7 x 1.2 x 0.65 | thin rail 1.15 | empty. Six boards (spots): x -1.5 -0.9 -0.3 0.3 0.9 1.5, y 0.05, z 0.24, deck to +z, leaning back 8 degrees
board_stand | 0.5 x 1.05 x 0.5 | - | for one: tail at y 0.05, z 0.14
board_arms | 0.5 x 0.7 x 0.4 | - | two arms on a wall (z = 0) for one board lying on its edge; y = 0 the lower arm. Put two of them 1 m apart
wax_display | 0.55 x 1.55 x 0.4 | 1.5 | wax, fins, leashes, sun cream
shaping_stand | 0.5 x 0.9 x 1.5 | - | two horses with foam on top: board along z at y 0.9
board_blank | 0.56 x 0.14 x 2.3 | - | raw white foam, half shaped: on shaping_stand (y + 0.9) or against a wall it cannot be: it lies
wetsuit | 0.62 x 1.5 x 0.16 | - | hangs: y = 0 its hook. Tint the hanger's not worth it: black and coral
longboard_wheels | 0.24 x 0.13 x 1.05 | - | the kind with wheels, along z
guitar | 0.42 x 1.05 x 0.4 | - | on a stand, faces +z
hammock | 3.0 x 1.0 x 1.1 | cloth, BOUNCE | **y = 0 is the height of its two hooks (x +-1.5)**: hang it 1.45 up. Middle 0.75 lower. Red and cream
hammock_posts | 3.4 x 1.7 x 1.1 | same, posts | y = 0 the ground; its own two posts
cool_box | 0.6 x 0.42 x 0.38 | 0.42 | tint it
fire_ring | 1.4 x 0.45 x 1.4 | stones 0.25 | glows after dark. Light at y 0.35
deck_chair | 0.62 x 0.85 x 1.05 | seat | striped coral. Also `deck_chair_sea`, `deck_chair_sun`
lounger | 0.66 x 0.8 x 1.9 | 0.35 | by a pool, feet to +z. White slats: tint
towel | 0.85 x 0.02 x 1.75 | - | on sand, along z. Also `towel_sea`, `towel_sun`
volley_net | 8.4 x 2.45 x 0.3 | posts; net from 1.45 to 2.4 | along x
shower | 0.9 x 2.3 x 0.9 | post | outdoors: a pole, a rose, a grate of planks
# Inside | Front to +z.
counter_24 | 2.4 x 1.05 x 0.7 | 1.05: vault, stand | +z is the customers' side; shelves behind. Tint the front
till | 0.42 x 0.45 x 0.42 | - | keys towards +z: turn it to the one who sells
shelf_goods_a | 1.2 x 2.0 x 0.38 | 2.0 | jars, tins, boxes. z = 0 is its back
shelf_goods_b | 1.2 x 2.0 x 0.38 | 2.0 | books, a globe, a radio that was
shelf_goods_c | 1.2 x 2.0 x 0.38 | 2.0 | bottles in three rows, glasses
shelf_goods_d | 1.2 x 2.0 x 0.38 | 2.0 | folded shirts, hats, shoes
shelf_records | 1.6 x 1.0 x 0.38 | 1.0 | long playing records, spines out
coffee_machine | 0.75 x 0.6 x 0.52 | - | brass and steel, two groups
radio | 0.38 x 0.26 x 0.14 | - | its dial glows
record_player | 0.42 x 0.18 x 0.36 | - | lid off, record on
mic_desk | 0.2 x 0.45 x 0.5 | - | arm and microphone, clamps to a desk
fridge | 0.66 x 1.6 x 0.68 | 1.55 | round shoulders. Tint it
picture_a | 0.6 x 0.8 x 0.04 | - | z = 0 the wall, y = 0 its middle: a wave
picture_b | 0.9 x 0.65 x 0.04 | - | three herrings on a plate
picture_c | 0.36 x 0.46 x 0.03 | - | a photograph of an empty cat bowl
rug | 1.5 x 0.02 x 2.3 | - | woven stripes
rug_round | 1.6 x 0.02 x 1.6 | - | rags, in rings
ceiling_fan | 1.4 x 0.45 x 1.4 | - | **y = 0 is the ceiling**
lamp_hang | 0.42 x 1.0 x 0.42 | - | **y = 0 is the ceiling**. Light at y -0.92. Tint the shade
lantern_hang | 0.24 x 0.7 x 0.24 | - | **y = 0 its hook**: branches, porches. Light at y -0.45
lantern_stand | 0.24 x 0.4 x 0.24 | - | on tables, steps, piers. Light at y 0.18
jukebox | 0.9 x 1.5 x 0.6 | 1.5 | all lit up
bed | 1.0 x 0.95 x 2.1 | 0.5 | iron, a patched quilt; head at -z
stove | 0.65 x 2.6 x 0.6 | 0.85 | iron, wood fire (glows), pipe goes up to 2.6 at z -0.15
sofa | 1.9 x 0.8 x 0.85 | seat 0.42, back 0.8 | tint it
armchair | 0.8 x 0.8 x 0.8 | seat 0.42 | tint it
desk | 1.5 x 0.75 x 0.7 | 0.75 | drawers; the one who works sits at +z
sewing_machine | 0.9 x 1.05 x 0.5 | 0.78 | on its iron table, treadle
dummy | 0.42 x 1.5 x 0.35 | thin | a tailor's, with half a jacket
# On a table | y = 0 is what they stand on. All loose, none solid.
cups | 0.4 x 0.12 x 0.3 | - | two coffees, a bun each
bottles | 0.35 x 0.32 x 0.25 | - | three, and two glasses
fruit_bowl | 0.36 x 0.2 x 0.36 | - |
books | 0.26 x 0.2 x 0.32 | - | five, one open
paint_tins | 0.5 x 0.24 x 0.35 | - | four, drips, a brush
tool_box | 0.5 x 0.3 x 0.25 | - | open
# Wild |
bridge_posts | 1.3 x 1.3 x 0.25 | two thin posts | y = 0 the bridge's floor, one walks along z between them; goes 0.8 down
bridge_3 | 1.15 x 1.0 x 3.0 | floor; ropes 0.95 thin | along z, floor at y = 0, level: planks on ropes with ropes to hold
platform_3 | 3.0 x 0.4 x 3.0 | floor | **y = 0 is its floor**, 0.36 below it. No railing
plank_path_3 | 1.2 x 0.1 x 3.0 | floor 0.09 | along z, lies on sand or mud
signpost | 1.3 x 2.4 x 1.3 | thin post | three arms, +x, -x and +z. Blank arrows: words from the picture
cairn | 0.95 x 1.1 x 0.95 | 0.6 broad, 1.05 its tip | stones
trunk_fallen | 4.4 x 0.75 x 0.8 | 0.62: vault, stand | along x, moss, a broken branch
ruin_block_a | 0.95 x 0.5 x 0.62 | stone | squared, worn
ruin_block_b | 1.35 x 0.62 x 0.72 | stone | one corner gone
ruin_block_c | 0.8 x 0.55 x 0.6 | stone, leans | sunk on one side
ruin_drum_a | 0.95 x 0.72 x 0.95 | stone | a drum of a column, upright
ruin_drum_b | 0.92 x 0.85 x 1.05 | stone | lying, axis along z
ruin_drum_c | 1.15 x 0.6 x 1.15 | stone | a capital with leaves, a corner gone
stone_lantern | 0.55 x 1.35 x 0.55 | 1.3 | light at y 0.95
tent | 2.1 x 1.4 x 2.4 | slopes too steep to stand on | open to +z. Tint it
telescope | 0.55 x 1.55 x 0.75 | thin | on a column, takes a coin, looks to +z
telescope_tripod | 0.8 x 1.5 x 0.9 | - | somebody's own, brass
trail_sign | 1.0 x 1.9 x 0.35 | 1.9, thin | a board with a little roof, faces +z. A map that is no longer true
guard_rail_4 | 4.0 x 0.78 x 0.25 | 0.75: vault | along x, the road at +z; next one 4 m on
reflector_post | 0.13 x 1.05 x 0.1 | thin | white, a dark band, glass to +z and -z
km_stone | 0.36 x 0.8 x 0.24 | stone | white, a red top
road_sign_bend | 0.75 x 2.4 x 0.1 | thin | yellow, a bend. Faces +z
road_sign_wave | 0.7 x 2.3 x 0.1 | thin | blue, a wave: the sea is near
bus_stop | 0.5 x 2.6 x 0.4 | thin | pole, sign, a timetable that has given up
bus_shelter | 2.8 x 2.5 x 1.4 | roof 2.4, bench, walls | open to +z
parapet_3 | 3.0 x 0.85 x 0.42 | stone 0.85 | along x
flag_pole | 0.5 x 7.2 x 1.6 | thin pole | with the town's flag
flag | 0.1 x 1.6 x 1.3 | - | on a stick from a wall (z = 0), y = 0 where it is fixed
bunting_6 | 6.0 x 0.75 | - | **y = 0 is the height of its ends (x +-3)**, sags 0.4
bunting_10 | 10 x 1.1 | - | ends x +-5, sags 0.8
gate_field | 2.8 x 1.25 x 0.2 | 1.2: vault | five bars, between two posts, along x
scarecrow | 1.7 x 1.9 x 0.4 | thin | an old jacket and a straw hat
fog_bell | 0.9 x 2.2 x 0.9 | thin | bronze, in an iron frame
winch | 1.1 x 1.0 x 0.9 | 0.95 | drum, wire, crank: hauls to +z
generator | 1.5 x 1.1 x 0.8 | 1.05 | diesel, a sheet over half of it
vending_machine | 0.95 x 1.85 x 0.8 | 1.85 | our own brand, glows. Tint it
tomato_bed | 1.8 x 1.45 x 0.7 | box 0.35 | tomatoes on sticks
pigeon_loft | 1.6 x 2.1 x 1.2 | roof 1.75 to 2.05 | boards and wire. White: tint
gas_bottle | 0.32 x 0.65 x 0.32 | - | tint it
# Routes | Everybody sees these.
route_post | 0.9 x 3.0 x 0.6 | thin post on a round stone | where a route begins: carved post, flag flying to +x, a lamp on it. Faces +z
route_bell | 2.0 x 2.85 x 0.6 | two posts; roof 2.76 | where it ends: he runs through it along z (1.45 wide) and rings it. The bell hangs from y 2.18 to 1.66, its middle at y 1.9, the end of its rope at 1.49. Light at y 2.0, a little in front
route_bell_frame | same | same | without the bell
route_bell_only | 0.5 x 0.7 x 0.5 | - | the bell and its rope, y = 0 where it hangs (y 2.18 in the frame): for one that swings
"""


# ======================================================================
# openings
# ======================================================================
HOLE = {"tall": (0.9, 1.3), "small": (0.6, 0.9), "round": (0.8, 0.8), "shop": (2.4, 1.8), "arch": (0.9, 1.7)}


def edge_of(kind, w, h, g=0.0, door=False):
    """The edge of a hole, against the clock, g further out. A door's has no lower side."""
    a = w / 2 + g
    if kind == "round":
        q = np.arange(28) / 28 * TAU - math.pi / 2; return np.stack([np.cos(q) * a, h / 2 + np.sin(q) * a], 1)
    if kind == "arch":
        q = np.linspace(0, math.pi, 15); top = np.stack([np.cos(q) * a, h - w / 2 + np.sin(q) * a], 1)
        return np.concatenate([[(a, 0.0)], top, [(-a, 0.0)]]) if door else np.concatenate([[(-a, -g), (a, -g)], top])
    return np.array([(a, 0), (a, h + g), (-a, h + g), (-a, 0)], float) if door else np.array([(-a, -g), (a, -g), (a, h + g), (-a, h + g)], float)


def rim(kind, w, h, prof, col, door=False):
    """A frame round a hole with that section: (how far out, z), from its outer back edge to its inner one."""
    lay = lambda g, z: np.concatenate([edge_of(kind, w, h, g, door), np.full((len(edge_of(kind, w, h, g, door)), 1), z)], 1)
    return loft([lay(g, z) for g, z in prof], col, not door, 30)


def bar3(a, b, z, wd, th, col):
    """A bar of a window as it is seen from outside: its face and its two sides, nothing behind."""
    a, b = V(*a, z), V(*b, z); d = unit(b - a); s = np.cross(V(0, 0, 1), d) * wd / 2; f = V(0, 0, th / 2); e = wd * 0.16
    q = [a - s - f, a - s + f * 0.75, a - s * (1 - 2 * e / wd) + f, a + s * (1 - 2 * e / wd) + f, a + s + f * 0.75, a + s - f]; n = [-s, -s + f * 0.6, f, f, s + f * 0.6, s]; k = b - a
    return Geo(q + [p + k for p in q], [w for i in range(5) for w in ((i, i + 1, i + 7), (i, i + 7, i + 6))], np.array([unit(v) for v in n] * 2), colour(col)).wound()


def folds(x0, x1, y0, y1, z, n, deep, col, pinch=0.0, side=1, rows=6):
    """A curtain between x0 and x1, drawn together at two thirds of its height by `pinch`, towards `side`."""
    def f(u, v):
        k = 1 - pinch * math.exp(-((v - 0.62) / 0.22) ** 2); a = (x0 + (x1 - x0) * u * k) if side > 0 else (x1 - (x1 - x0) * (1 - u) * k)
        return (a, y1 + (y0 - y1) * v, z + deep * math.cos(u * n * TAU) * (0.35 + 0.65 * v))
    return grid(f, n * 2, 3, col)      # a point on every fold, in and out: the light rounds it


def room_behind(t, w, h, y0, dark, col="#8a6a48", deep=0.78, z=-0.2):
    """What one sees behind the pane: a back wall, a floor, a lamp on after dark. A box seen from inside."""
    a, b, y1 = -w / 2 - 0.16, w / 2 + 0.16, y0 + h + 0.12; y0 -= 0.12; q = lambda *p: kit.quad(*p); z1 = z - deep; g = 0.0 if dark else 1.0; c = colour(col)
    back = [(a, y0, z1), (b, y0, z1), (b, y1, z1), (a, y1, z1), (0, (y0 + y1) / 2, z1)]; t.add(Geo(back, [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], (0, 0, 1), c), "plaster", raw=True, glow=0.75 * g, longest=9)
    t.add([q((a, y0, z), (a, y0, z1), (a, y1, z1), (a, y1, z), c * 0.8), q((b, y0, z1), (b, y0, z), (b, y1, z), (b, y1, z1), c * 0.8)], "plaster", raw=True, glow=0.5 * g, longest=9)
    t.add(q((a, y1, z1), (b, y1, z1), (b, y1, z), (a, y1, z), c), "plaster", raw=True, glow=0.6 * g, longest=9)
    t.add(q((a, y0, z), (b, y0, z), (b, y0, z1), (a, y0, z1), c * 0.5), "plaster", raw=True, glow=0.3 * g, longest=9)
    s = 0.02; t.add([q((a - s, y0, z), (a - s, y1, z), (a - s, y1, z1), (a - s, y0, z1), (0.05, 0.05, 0.05)), q((b + s, y0, z1), (b + s, y1, z1), (b + s, y1, z), (b + s, y0, z), (0.05, 0.05, 0.05)), q((a, y1 + s, z), (b, y1 + s, z), (b, y1 + s, z1), (a, y1 + s, z1), (0.05, 0.05, 0.05))], "plaster", raw=True, longest=9)


def window(t, kind="tall", flat=False, dark=False):
    w, h = HOLE[kind]; t.foot = 0; zf, zp = (0.088, 0.036) if flat else (0.05, -0.12); g = 0.0 if dark else 1.0; h_ = t.h
    cw = {"tall": 0.095, "small": 0.085, "round": 0.10, "shop": 0.12, "arch": 0.13}[kind]; wood = kind in ("tall", "shop"); back = 0.002 if flat else -0.36
    # round it: painted boards, or a band of plaster, or cut stone
    lay, tint = ("painted", "#e9e2d0") if wood else ("flag", "#e6dcc8") if kind in ("arch", "round") else ("plaster", "#e8dfcc")
    t.add(rim(kind, w, h, [(cw, 0), (cw, zf - 0.008), (cw - 0.008, zf), (0.012, zf), (0.0, zf - 0.01), (0.0, zp + 0.012)], tint), lay, longest=2.2)
    if not flat:
        t.add(rim(kind, w, h, [(0.0, zp - 0.02), (0.0, back)], "#d8cdb8"), "plaster")
    if kind in ("arch", "round"):   # stones of the ring: dark joints, and the one on top that holds the others
        n = 9 if kind == "arch" else 12; cy = h - w / 2 if kind == "arch" else h / 2; r = w / 2
        for i in range(n + (kind == "arch")):
            q = (math.pi * i / n) if kind == "arch" else TAU * (i + 0.5) / n; c, s = math.cos(q), math.sin(q)
            t.stick((c * (r + 0.004), cy + s * (r + 0.004), zf - 0.001), (c * (r + cw - 0.004), cy + s * (r + cw - 0.004), zf - 0.001), 0.007, 0.004, "plaster", "#8d816c", ch=0.001, up=(0, 0, 1), tone=0)
        if kind == "arch":
            k = [(-0.055, 0), (0.055, 0), (0.075, cw + 0.04), (-0.075, cw + 0.04)]; t.add(extrude(k, zf + 0.02, None, (0, h - 0.012, 0), colour("#efe6d4"), 0.008, both=False), "flag")
    if kind != "round":              # the sill: water runs off it
        a = w / 2 + cw + 0.035; d1 = zf + (0.075 if kind != "shop" else 0.12); q = [(0, -0.062), (d1 - 0.004, -0.062), (d1, -0.056), (d1, -0.018), (d1 - 0.006, -0.012), (zp - 0.01, 0.006), (zp - 0.01, -0.062)]
        s = loft([[(x, y, z) for z, y in q] for x in (-a, a)], "#dcd2bf" if not wood else "#e6dfcf", True, 25, (True, True)); t.add(s, "flag" if not wood else "painted", along=(1, 0, 0), longest=2.2); t.box(-a, a, -0.062, -0.012, 0, d1, "wood" if wood else "stone")
        for x in (-a + 0.05, a - 0.05):
            if kind == "tall":
                t.stick((x, -0.062, 0.02), (x, -0.14, 0.012), 0.045, 0.05, "painted", "#e3dbc8", 0.001, up=(0, 0, 1), taper=0.6)
    if kind in ("tall", "shop"):     # a board on top that keeps the rain off
        a = w / 2 + cw + 0.03; y = h + cw - 0.006; t.stick((-a, y + 0.018, (zf + 0.05) / 2), (a, y + 0.018, (zf + 0.05) / 2), zf + 0.05, 0.036, "painted", "#eee7d6", up=UP, longest=2.2)
        t.stick((-a + 0.02, y - 0.012, (zf + 0.02) / 2), (a - 0.02, y - 0.012, (zf + 0.02) / 2), zf + 0.022, 0.026, "painted", "#e2dac7")
    # the frame that holds the panes
    fr = "#f1ebdc"; t.add(rim(kind, w, h, [(0.0, zp + 0.012), (-0.034, zp + 0.012), (-0.04, zp + 0.006), (-0.04, zp - 0.014)], fr), "painted", longest=2.2)
    m = lambda a, b, wd=0.03, th=0.028, z=zp: t.add(bar3(a, b, z, wd, th, fr), "painted", along=(b[0] - a[0], b[1] - a[1], 0), longest=2.4)
    if kind == "tall":
        m((0, 0.03), (0, h - 0.03), 0.062, 0.034, zp + 0.002); m((-w / 2 + 0.03, h * 0.7), (w / 2 - 0.03, h * 0.7), 0.028)
        for s in (-1, 1):
            m((s * 0.053, 0.03), (s * 0.053, h - 0.03), 0.02, 0.022); m((s * (w / 2 - 0.05), 0.03), (s * (w / 2 - 0.05), h - 0.03), 0.03, 0.022); m((s * (w / 2 - 0.02), 0.06), (s * 0.04, 0.06), 0.05, 0.024); m((s * (w / 2 - 0.02), h * 0.36), (s * 0.04, h * 0.36), 0.02, 0.018)
        t.add(ball(0.014, colour(BRASS), sides=8, rings=5, at=(0.012, h * 0.4, zp + 0.034)), "metal", gloss=0.7)
    elif kind == "small":
        m((0, 0.03), (0, h - 0.03), 0.022, 0.02); m((-w / 2 + 0.03, h * 0.52), (w / 2 - 0.03, h * 0.52), 0.022, 0.02); t.add(ball(0.012, colour(BRASS), sides=8, rings=5, at=(w / 2 - 0.05, h * 0.42, zp + 0.024)), "metal", gloss=0.7)
    elif kind == "round":
        m((0, 0.03), (0, h - 0.03), 0.026, 0.024); m((-w / 2 + 0.03, h / 2), (w / 2 - 0.03, h / 2), 0.026, 0.024)
    elif kind == "arch":
        m((0, 0.03), (0, h - 0.03), 0.034, 0.028); y = h - w / 2; m((-w / 2 + 0.03, y), (w / 2 - 0.03, y), 0.034, 0.028)
        for k in (0.3, 0.63):
            m((-w / 2 + 0.03, y * k), (w / 2 - 0.03, y * k), 0.02, 0.018)
        for a in (0.27, 0.73):
            m((0, y), (math.cos(a * math.pi) * (w / 2 - 0.03), y + math.sin(a * math.pi) * (w / 2 - 0.03)), 0.02, 0.018)
    else:
        for x in (-0.42, 0.42):
            m((x, 0.03), (x, h - 0.03), 0.046, 0.04)
        m((-w / 2 + 0.03, 1.36), (w / 2 - 0.03, 1.36), 0.05, 0.042); m((-w / 2 + 0.03, 0.05), (w / 2 - 0.03, 0.05), 0.07, 0.036)
        for x in (-0.81, 0.0, 0.81):
            m((x, 1.36), (x, h - 0.03), 0.022, 0.02)
    t.glass(plate(np.concatenate([edge_of(kind, w, h, -0.03), np.full((len(edge_of(kind, w, h)), 1), zp - 0.004)], 1), (0, 0, 1), "#ffffff"), "#ffffff" if kind == "shop" else "#b9d2d0" if dark else "#d8e4dc")   # white is the glass of a show case: one looks through that by day too
    # behind it
    if flat:
        o = edge_of(kind, w, h, 0.0); n = len(o); lo, hi = colour("#241c17"), colour("#5a4430" if not dark else "#2c2623"); p = fine(plate(np.concatenate([o, np.full((n, 1), 0.004)], 1), (0, 0, 1), "#ffffff"), 0.3); p.c = mix(lo, hi, smooth(0.0, h, p.p[:, 1])[:, None]); t.add(p, "plaster", raw=True, glow=0.85 * g, cast=False)
        zc, deep = 0.018, 0.007
    else:
        room_behind(t, w, h, 0.0, dark, h_.pick(["#a3825a", "#8c7a5c", "#97745a"])); zc, deep = zp - 0.07, 0.022
        t.box(-w / 2, w / 2, 0, h, -0.3, zp - 0.02, "glass", SMOOTH)
    c1, c2 = {"tall": ("#efe4cc", "#e7d9bd"), "small": ("#d98a6a", "#e8b79a"), "round": (None, None), "shop": (None, None), "arch": ("#e6ddc9", "#ded3bb")}[kind]
    if c1 and not (dark and kind == "arch"):
        a = w / 2 - 0.035
        t.add([folds(-a, -a * 0.12 if kind == "tall" else -0.02, 0.02, h - 0.05, zc, 3, deep, c1, 0.5, 1), folds(a * 0.16 if kind == "tall" else 0.02, a, 0.02, h - 0.05, zc - 0.002, 3, deep, c2, 0.62 if kind == "tall" else 0.4, -1)], "cloth", both=True, glow=0.5 * g, cast=False) if not dark else t.add(folds(-a, a, h * 0.22, h - 0.05, zc, 6, deep, "#cfc3aa"), "cloth", both=True, cast=False)
    if kind == "shop":               # an empty shelf to put things on, and a cloth across the back of it
        if not flat:
            t.stick((-1.2, 0.01, -0.4), (1.2, 0.01, -0.4), 0.44, 0.02, "timber", "#e2c79a", tone=0.02)
        t.add(folds(-1.16, 1.16, 1.02, 1.3, zc - (0.02 if not flat else 0), 9, deep, "#efe4cc", rows=2), "cloth", both=True, glow=0.4 * g, cast=False)
        t.tube([(-1.17, 1.305, zc), (1.17, 1.305, zc)], 0.007, "metal", BRASS, 5, gloss=0.6)
    if kind == "tall" and not flat and not dark:
        t.add(lathe([(0.05, 0), (0.06, 0.03), (0.022, 0.14), (0.03, 0.16)], 7, colour(SKY)).at(0.16, 0.0, zp - 0.05), "plaster", gloss=0.8)


for _k in HOLE:
    for _f in ("", "_flat"):
        for _d in ("", "_dark"):
            thing(**{f"window_{_k}{_f}{_d}": dict(kind=_k, flat=bool(_f), dark=bool(_d))})(window)


def shutter(t, w, h, broken=None, back=False):
    """One leaf, hinged at x = 0, running along +x, its louvres looking to +z. Built lying in its own plane."""
    c, wear = "#f3eee2", "#c8b694"; d = 0.034; st = 0.055
    for x in (st / 2 + 0.004, w - st / 2):
        t.stick((x, 0, 0), (x, h, 0), st, d, "painted", c, 0.005, wear, up=(0, 0, 1), tone=0.03)
    mid = h * 0.46
    for y, hh in ((0.045, 0.09), (h - 0.035, 0.07), (mid, 0.06)):
        t.stick((st, y, 0), (w - st, y, 0), hh, d - 0.006, "painted", c, 0.004, wear, up=(0, 0, 1), tone=0.03)
    n = 0; g = []
    for y0, y1 in ((0.09, mid - 0.03), (mid + 0.03, h - 0.07)):
        k = max(3, int((y1 - y0) / 0.056)); s = (y1 - y0) / k
        for i in range(k):
            y = y0 + s * (i + 0.5); n += 1; tip = 0.62
            if broken == n:
                continue
            if broken and n == broken + 1:
                tip = 0.15
            u = V(0, math.sin(tip), math.cos(tip)) * 0.024; n_ = unit(np.cross(u, V(1, 0, 0))); a, b, e = V(st - 0.003, y, 0), V(w - st + 0.003, y, 0), n_ * 0.004; q = [a + u, b + u, b - u, a - u]; k = t.h.tone(colour(c), 0.035)   # a slat: its two faces and the edge one sees
            g += [Geo([p + e for p in q], [(0, 1, 2), (0, 2, 3)], n_, k), Geo([p - e for p in q], [(0, 1, 2), (0, 2, 3)], -n_, k * 0.94), None if back else Geo([a + u + e, b + u + e, b + u - e, a + u - e], [(0, 1, 2), (0, 2, 3)], unit(u), k), Geo([a - u + e, b - u + e, b - u - e, a - u - e], [(0, 1, 2), (0, 2, 3)], -unit(u), k)]
    g = [q.wound() for q in g if q is not None]; t.add(join(g), "painted", along=(1, 0, 0))
    t.stick((0.02, mid, -0.02), (0.02, h - 0.1, -0.02), 0.012, 0.012, "metal", IRON, tone=0)
    for y in () if back else (h * 0.12, h * 0.88):   # hinges; back: they lie against the wall
        t.stick((-0.005, y, d / 2 + 0.002), (w * 0.42, y, d / 2 + 0.002), 0.026, 0.005, "metal", IRON, 0.001, up=(0, 0, 1), tone=0); t.rod((-0.004, y - 0.03, 0.012), (-0.004, y + 0.03, 0.012), 0.009, "metal", IRON, 6); t.nails([(w * 0.1, y, d / 2 + 0.005), (w * 0.24, y, d / 2 + 0.005), (w * 0.37, y, d / 2 + 0.005)], r=0.006, col="#4a4d50")


def shutters(t, kind="tall", how="open"):
    w, h = HOLE[kind]; t.foot = 0; lw = w / 2 + 0.03; x0 = w / 2 + 0.035; t.dirt = 0
    turn = {"open": (3.09, 3.11), "half": (1.95, 2.35) if kind == "tall" else (2.2, 1.7), "shut": (0.0, 0.0)}[how]
    for s, a, brk in ((-1, turn[0], 7 if kind == "tall" else None), (1, turn[1], None)):
        z = 0.108 if how == "shut" else 0.112
        M = RY(-a) if s < 0 else RY(a) @ np.diag([-1.0, 1, 1])
        with t.at(s * x0 * (1 if how != "shut" else 1), 0.0, z, M=M):
            shutter(t, lw + 0.005, h, brk, how == "open")
        if how == "open":            # the little iron man that holds it back
            t.tube(smoothline([(s * (x0 + lw * 0.9), -0.05, 0.0), (s * (x0 + lw * 0.9), -0.05, 0.14), (s * (x0 + lw * 0.9), 0.03, 0.155)], 3), 0.006, "metal", IRON, 5)
    for s in (-1, 1):
        for y in (h * 0.12, h * 0.88):
            t.stick((s * x0, y - 0.02, 0.0), (s * x0, y - 0.02, 0.115), 0.013, 0.013, "metal", IRON, tone=0)


for _k in ("tall", "small"):
    for _f in ("open", "half", "shut"):
        thing(**{f"shutters_{_k}_{_f}": dict(kind=_k, how=_f)})(shutters)


def knob(t, x, y, z, col=BRASS, s=1.0):
    t.add(aim(lathe(np.array([(0.026, 0), (0.026, 0.004), (0.011, 0.008), (0.01, 0.026), (0.024, 0.036), (0.028, 0.046), (0.02, 0.058), (0, 0.062)]) * s, 12, colour(col)), (x, y, z), (x, y, z + 1)), "metal", gloss=0.8)


def leaf_panels(t, x0, x1, y0, y1, z, rows, glass=0, st=0.1, face=1, c="#f2ecdf"):
    """A panelled door leaf. rows: heights between its rails from below; the topmost `glass` of them are panes. face -1: its other side."""
    wear = "#bfae8f"; d = 0.045; mid = z - face * d / 2; w = x1 - x0
    for x in (x0 + st / 2, x1 - st / 2):
        t.stick((x, y0, mid), (x, y1, mid), st, d, "painted", c, 0.005, wear, up=(0, 0, 1), tone=0.02, longest=2.4)
    y = y0; rail = [0.19] + [0.085] * (len(rows) - 1) + [0.1]; k = (y1 - y0 - sum(rail)) / sum(rows)
    for i, r in enumerate(rail):
        t.stick((x0 + st, y + r / 2, mid), (x1 - st, y + r / 2, mid), r, d - 0.004, "painted", c, 0.005, wear, up=(0, 0, 1), tone=0.02); y += r
        if i == len(rows):
            break
        hh = rows[i] * k; pane = i >= len(rows) - glass; cols = 2 if w > 0.7 and not pane else 1
        if cols == 2:
            t.stick(((x0 + x1) / 2, y, mid), ((x0 + x1) / 2, y + hh, mid), 0.075, d - 0.004, "painted", c, 0.005, wear, up=(0, 0, 1), tone=0.02)
        for j in range(cols):
            a = x0 + st + (w - 2 * st) * j / cols + (0.0375 if j else 0); b = x0 + st + (w - 2 * st) * (j + 1) / cols - (0.0375 if cols == 2 and j == 0 else 0)
            if pane:
                t.glass(plate([(a, y, mid), (b, y, mid), (b, y + hh, mid), (a, y + hh, mid)][::face], (0, 0, face), "#ffffff"), "#b9d2d0")
                for q in range(1, 3):
                    t.stick((a, y + hh * q / 3, mid), (b, y + hh * q / 3, mid), 0.02, 0.026, "painted", c, 0.005, up=(0, 0, 1), tone=0.02)
            else:
                f = face; m = min(0.05, (b - a) * 0.22); L = [[(a, y), (b, y), (b, y + hh), (a, y + hh)], [(a + 0.012, y + 0.012), (b - 0.012, y + 0.012), (b - 0.012, y + hh - 0.012), (a + 0.012, y + hh - 0.012)], [(a + m, y + m), (b - m, y + m), (b - m, y + hh - m), (a + m, y + hh - m)], [(a + m + 0.008, y + m + 0.008), (b - m - 0.008, y + m + 0.008), (b - m - 0.008, y + hh - m - 0.008), (a + m + 0.008, y + hh - m - 0.008)]]
                zz = [z - f * 0.004, z - f * 0.017, z - f * 0.014, z - f * 0.007]; g = loft([[(p[0], p[1], q) for p in l] for l, q in zip(L, zz)], c, True, 20); g2 = plate([(p[0], p[1], zz[3]) for p in L[3]], (0, 0, f), c); g.n = np.where((g.n[:, 2:3] * f) < 0, -g.n, g.n); g.wind_up(); t.add([g, g2], "painted")
        y += hh


def leaf_boards(t, x0, x1, y0, y1, z, n=6, c="#f1ebde", old=None, straps=(0.14, 0.86), side=-1):
    """A door of upright boards; `old` is the one that was put in later."""
    s = (x1 - x0) / n
    for i in range(n):
        x = x0 + s * (i + 0.5); k = colour(c) * (1 + t.h.g(0.05)); k = colour("#d9c39a") if i == old else np.clip(k, 0, 1); a = t.h.u(0, 0.004)
        t.stick((x, y0 + a, z - 0.018), (x, y1 - a * 0.5, z - 0.018), s - 0.003, 0.036, "painted", k, 0.006, "#b9a681", up=(0, 0, 1), tone=0, longest=2.4)
    for q in straps:
        y = y0 + (y1 - y0) * q; xa, xb = (x0 - 0.02, x0 + (x1 - x0) * 0.72) if side < 0 else (x1 + 0.02, x1 - (x1 - x0) * 0.72); t.stick((xa, y, z + 0.004), (xb, y, z + 0.004), 0.05, 0.007, "metal", IRON, 0.002, up=(0, 0, 1), tone=0, taper=0.6)
        t.add(aim(lathe([(0, 0), (0.026, 0), (0.024, 0.006), (0, 0.008)], 10, colour(IRON)), (xb, y, z), (xb, y, z + 1)), "metal"); t.rod((xa, y - 0.045, z + 0.006), (xa, y + 0.045, z + 0.006), 0.012, "metal", IRON, 7)
        t.nails([(xa + (xb - xa) * f, y, z + 0.009) for f in (0.1, 0.32, 0.54, 0.76)], r=0.008, col="#55595c")


def casing(t, w, h, zf, zp, cw=0.1, head=True, col="#e9e2d0", kind="tall", lay="painted"):
    t.add(rim(kind, w, h, [(cw, 0), (cw, zf - 0.008), (cw - 0.008, zf), (0.012, zf), (0.0, zf - 0.01), (0.0, zp - 0.05)], col, door=True), lay, longest=2.4)
    if head:
        a = w / 2 + cw + 0.03; y = h + cw; t.stick((-a, y + 0.016, zf / 2 + 0.025), (a, y + 0.016, zf / 2 + 0.025), zf + 0.05, 0.036, "painted", "#eee7d6"); t.stick((-a + 0.025, y - 0.014, zf / 2 + 0.01), (a - 0.025, y - 0.014, zf / 2 + 0.01), zf + 0.02, 0.026, "painted", "#dfd7c4")


def door(t, kind="plain", flat=False):
    w, h = {"double": (1.6, 2.3), "garage": (2.6, 2.3)}.get(kind, (1.0, 2.15)); zf, zp = (0.095, 0.05) if flat else (0.05, -0.08); t.foot, t.dirt = 0.45, 0.5; h_ = t.h; e = 0.008
    casing(t, w, h, zf, zp, 0.1 if kind != "garage" else 0.13, kind != "garage")
    t.stick((-w / 2 - 0.03, -0.012, (zf + zp) / 2 - 0.02), (w / 2 + 0.03, -0.012, (zf + zp) / 2 - 0.02), zf - zp + 0.09, 0.05, "flag", "#cfc4b0", 0.01)     # the threshold, worn
    if not flat:
        t.add(rim("tall", w, h, [(0.0, zp - 0.05), (0.0, -0.36)], "#d8cdb8", door=True), "plaster"); top = {"half": 1.03, "double": 0.94}.get(kind, h); t.add(kit.quad((-w / 2, 0, zp - 0.06), (w / 2, 0, zp - 0.06), (w / 2, top, zp - 0.06), (-w / 2, top, zp - 0.06), (0.02, 0.018, 0.015)), "plaster", raw=True)      # dark behind the leaf; not in front of a room one can see into
        t.box(-w / 2, w / 2, 0, h, -0.33, zp, "wood")
    else:
        t.add(kit.quad((-w / 2, 0, 0.003), (w / 2, 0, 0.003), (w / 2, h, 0.003), (-w / 2, h, 0.003), (0.02, 0.018, 0.015)), "plaster", raw=True)
        t.box(-w / 2, w / 2, 0, h, 0.0, zp, "wood")
    if kind == "plain":
        leaf_boards(t, -w / 2 + e, w / 2 - e, 0.016, h - e, zp, 6, old=4); x = w / 2 - 0.12
        t.stick((x, 0.93, zp + 0.003), (x, 1.13, zp + 0.003), 0.05, 0.006, "metal", IRON, 0.002, up=(0, 0, 1), tone=0); t.add(torus(0.042, 0.0065, colour(IRON), n=14, k=6, at=(x, 0.995, zp + 0.02), M=RX(-0.12) @ RX(math.pi / 2)), "metal", gloss=0.3); t.add(ball(0.013, colour(IRON), sides=7, rings=4, at=(x, 1.04, zp + 0.012)), "metal")
        t.add(plate([(x - 0.006, 0.955, zp + 0.0072), (x + 0.006, 0.955, zp + 0.0072), (x + 0.004, 0.975, zp + 0.0072), (x - 0.004, 0.975, zp + 0.0072)], (0, 0, 1), "#050505"), "metal", raw=True)
    elif kind == "panel":
        leaf_panels(t, -w / 2 + e, w / 2 - e, 0.016, h - e, zp, (0.52, 0.62, 0.3)); knob(t, w / 2 - 0.07, 1.02, zp); t.stick((w / 2 - 0.07, 0.93, zp + 0.002), (w / 2 - 0.07, 1.1, zp + 0.002), 0.036, 0.004, "metal", BRASS, 0.001, up=(0, 0, 1), tone=0, gloss=0.7)
        t.stick((-0.13, 0.92, zp + 0.003), (0.13, 0.92, zp + 0.003), 0.05, 0.006, "metal", BRASS, 0.002, up=(0, 0, 1), tone=0, gloss=0.7); t.stick((-0.11, 0.92, zp + 0.007), (0.11, 0.92, zp + 0.007), 0.026, 0.004, "metal", "#8a6a2a", 0.001, up=(0, 0, 1), tone=0, gloss=0.5)
        # a lamp over it
        y, z = h + 0.24, 0.085; t.add(aim(lathe([(0, 0), (0.055, 0), (0.055, 0.012), (0.02, 0.02)], 12, colour(IRON)), (0, y + 0.03, 0), (0, y + 0.03, 1)), "metal"); t.tube(smoothline([(0, y + 0.03, 0.01), (0, y + 0.07, 0.07), (0, y + 0.03, 0.12)], 4), 0.009, "metal", IRON, 6); t.add(lathe([(0.012, 0.05), (0.03, 0.04), (0.085, 0.0), (0.088, -0.006), (0.03, 0.03)], 14, colour(IRON)).at(0, y - 0.02, 0.12), "metal", both=True); t.add(ball(0.03, colour("#ffe2ae"), sides=10, rings=7, at=(0, y - 0.03, 0.12)), "plaster", raw=True, glow=1.0); t.light(0, y - 0.06, 0.16)
    elif kind == "half":
        g = 1.0; y = 1.03
        if flat:
            q = fine(kit.quad((-w / 2, y, 0.006), (w / 2, y, 0.006), (w / 2, h, 0.006), (-w / 2, h, 0.006)), 0.35); q.c = mix(colour("#2a2019"), colour("#6b5138"), smooth(1.0, 2.1, q.p[:, 1])[:, None]); t.add(q, "plaster", raw=True, glow=0.8)
        else:
            room_behind(t, w, h - y, y, False, "#9b7a55", 0.75, zp - 0.07)
        leaf_boards(t, -w / 2 + e, w / 2 - e, 0.016, y - 0.02, zp, 6, straps=(0.18, 0.8)); t.stick((-w / 2 - 0.02, y, zp + 0.01), (w / 2 + 0.02, y, zp + 0.01), 0.16, 0.036, "timber", "#e6cfa6", 0.007, "#caa877")
        t.box(-w / 2 - 0.02, w / 2 + 0.02, y - 0.018, y + 0.018, zp - 0.06, zp + 0.09)
        with t.at(w / 2 + 0.012, 0, zf + 0.02, M=RY(-3.02) @ np.diag([-1.0, 1, 1])):
            leaf_boards(t, 0.0, w - 2 * e, y + 0.03, h - e, 0.018, 6, straps=(0.2, 0.8), side=1); t.stick((0.05, y + 0.2, -0.03), (w - 0.07, h - 0.2, -0.03), 0.09, 0.022, "painted", "#e9e1cf", up=(0, 0, 1))
        t.add(folds(-w / 2 + 0.02, w / 2 - 0.02, h - 0.34, h - 0.03, 0.02 if flat else zp - 0.05, 5, 0.006 if flat else 0.015, CORAL, rows=2), "cloth", both=True, glow=0.35)
    elif kind == "double":
        for s in (-1, 1):
            a, b = sorted((s * 0.004, s * (w / 2 - e))); leaf_panels(t, a, b, 0.016, h - e, zp, (0.5, 1.0), 1, 0.095)
            t.tube(smoothline([(s * 0.05, 0.95, zp), (s * 0.05, 0.97, zp + 0.05), (s * 0.05, 1.23, zp + 0.05), (s * 0.05, 1.25, zp)], 2), 0.009, "metal", BRASS, 7, gloss=0.8); t.stick((s * 0.14, 0.07, zp + 0.002), (s * (w / 2 - 0.1), 0.07, zp + 0.002), 0.1, 0.003, "metal", BRASS, 0.001, up=(0, 0, 1), tone=0, gloss=0.5)
        t.stick((0, 0.02, zp + 0.012), (0, h - 0.02, zp + 0.012), 0.035, 0.018, "painted", "#efe8d8", up=(0, 0, 1))
        if not flat:
            room_behind(t, w, h - 0.95, 0.9, False, "#8d6f4c", 0.6, zp - 0.09)
        t.add([folds(-w / 2 + 0.1, -0.1, 0.92, h - 0.12, zp - 0.036, 5, 0.006, "#efe4cc"), folds(0.1, w / 2 - 0.1, 0.92, h - 0.12, zp - 0.036, 5, 0.006, "#efe4cc")], "cloth", both=True, glow=0.55, cast=False)
    else:
        for s in (-1, 1):
            a, b = sorted((s * 0.005, s * (w / 2 - e))); leaf_boards(t, a, b, 0.02, h - 0.36, zp, 8, straps=(0.1, 0.9), side=s, old=5 if s > 0 else None)
            t.stick((a, h - 0.34, zp - 0.016), (b, h - 0.34, zp - 0.016), 0.06, 0.044, "painted", "#ece5d5", up=(0, 0, 1)); t.stick((a, h - 0.03, zp - 0.016), (b, h - 0.03, zp - 0.016), 0.06, 0.044, "painted", "#ece5d5", up=(0, 0, 1))
            for i in range(4):
                x = a + (b - a) * i / 3; t.stick((x if 0 < i < 3 else x + (0.02 if i == 0 else -0.02), h - 0.32, zp - 0.016), (x if 0 < i < 3 else x + (0.02 if i == 0 else -0.02), h - 0.05, zp - 0.016), 0.045, 0.04, "painted", "#ece5d5", up=(0, 0, 1))
            t.glass(plate([(a, h - 0.32, zp - 0.02), (b, h - 0.32, zp - 0.02), (b, h - 0.05, zp - 0.02), (a, h - 0.05, zp - 0.02)], (0, 0, 1), "#ffffff"), "#8fa8a6")
        # the small door in it
        for x in (0.2, 0.95):
            t.stick((x, 0.05, zp + 0.012), (x, 1.76, zp + 0.012), 0.06, 0.02, "painted", "#ece5d5", 0.005, "#b9a681", up=(0, 0, 1))
        for y in (0.08, 1.76):
            t.stick((0.17, y, zp + 0.013), (0.98, y, zp + 0.013), 0.07, 0.02, "painted", "#ece5d5", 0.005, "#b9a681", up=(0, 0, 1))
        knob(t, 0.86, 0.98, zp + 0.004, IRON); t.stick((-0.25, 1.05, zp + 0.02), (0.12, 1.05, zp + 0.02), 0.045, 0.03, "timber", "#cfae7c", up=(0, 0, 1)); t.add(torus(0.03, 0.007, colour(STEEL), n=12, k=6, at=(-0.2, 1.0, zp + 0.045)), "metal", gloss=0.5); t.stick((-0.23, 0.945, zp + 0.045), (-0.17, 0.945, zp + 0.045), 0.05, 0.022, "metal", BRASS, 0.004, up=(0, 0, 1), tone=0, gloss=0.5)


for _k in ("plain", "panel", "half", "double", "garage"):
    thing(**{f"door_{_k}": dict(kind=_k), f"door_{_k}_flat": dict(kind=_k, flat=True)})(door)


@thing("door_frame")
def door_frame(t):
    w, h, c = 1.0, 2.15, 0.1; t.foot, t.dirt = 0.4, 0.5; z = 0.045
    t.add(rim("tall", w, h, [(c, 0), (c, z - 0.008), (c - 0.008, z), (0.012, z), (0, z - 0.01), (0, -0.35 - z + 0.01), (0.012, -0.35 - z), (c - 0.008, -0.35 - z), (c, -0.35 - z + 0.008), (c, -0.35)], "#e9e2d0", door=True), "painted")
    t.add(rim("tall", w, h, [(0.0, -0.17), (-0.018, -0.17), (-0.018, -0.21), (0.0, -0.21)], "#e2dac6", door=True), "painted"); t.stick((-w / 2 - 0.02, -0.014, -0.175), (w / 2 + 0.02, -0.014, -0.175), 0.42, 0.05, "flag", "#cfc4b0", 0.012)


@thing("door_leaf")
def door_leaf(t):
    t.foot, t.dirt = 0.4, 0.45; leaf_panels(t, 0.0, 0.94, 0.012, 2.1, 0.0225, (0.52, 0.62, 0.3)); n = len(t.d.parts)
    # the panels' other side
    y0, y1, st = 0.012, 2.1, 0.1; rail = [0.19, 0.085, 0.085, 0.1]; rows = (0.52, 0.62, 0.3); k = (y1 - y0 - sum(rail)) / sum(rows); y = y0 + rail[0]
    for i, r in enumerate(rows):
        hh = r * k
        for a, b in ((st, 0.47 - 0.0375), (0.47 + 0.0375, 0.94 - st)):
            t.add(bx(a, b, y, y + hh, -0.012, -0.006, "#f0eadc", 0.002), "painted")
        y += hh + rail[i + 1]
    knob(t, 0.875, 1.02, 0.0225)
    with t.at(0, 0, 0, M=np.diag([1.0, 1, -1])):
        knob(t, 0.875, 1.02, 0.0225)
    for y in (0.25, 1.85):
        t.rod((0.0, y - 0.05, 0.026), (0.0, y + 0.05, 0.026), 0.008, "metal", BRASS, 6)
    t.box(0.0, 0.94, 0, 2.1, -0.0225, 0.0225)


@thing("doorstep")
def doorstep(t):
    t.foot, t.dirt = 0.12, 0.35; g = bx(-0.65, 0.65, -0.12, 0.17, 0.0, 0.42, "#d3c8b5", 0.022); g = fine(g, 0.36); top = g.p[:, 1] > 0.12; g.p[top, 1] -= 0.012 * np.exp(-(g.p[top, 0] / 0.24) ** 2) * smooth(0.08, 0.4, g.p[top, 2]); t.add(g, "flag"); t.box(-0.65, 0.65, -0.1, 0.17, 0, 0.42, "stone")


def baluster(t, x, z, y0, y1, r=0.008, twist=False):
    t.rod((x, y0, z), (x, y1, z), r, "metal", IRON, 5)


def balcony(t, w=1.6, wood=False):
    d = 0.9 if not wood else 0.95; a = w / 2; t.foot = 0; h_ = t.h; H = 1.0
    if not wood:
        q = [(0, -0.13), (d - 0.06, -0.13), (d - 0.05, -0.12), (d - 0.05, -0.095), (d - 0.012, -0.06), (d, -0.05), (d, -0.008), (d - 0.008, 0.0), (0, 0.0)]
        t.add(loft([[(x, y, z) for z, y in q] for x in (-a, a)], "#d9cebb", True, 25, (True, True)), "flag")
        for x in ((-a + 0.18, a - 0.18) if w < 2 else (-a + 0.2, 0, a - 0.2)):      # it hangs on these
            t.tube(smoothline([(x, -0.42, 0.01), (x, -0.40, 0.08), (x, -0.27, 0.34), (x, -0.15, d - 0.14)], 3), 0.013, "metal", IRON, 4); t.tube(curl((x, -0.24, 0.12), 0.075, 0.015, 0, 1.4, 11, (0, 0, 1)), 0.0085, "metal", IRON, 3); t.stick((x, -0.14, 0.0), (x, -0.14, d - 0.12), 0.03, 0.012, "metal", IRON, tone=0); t.stick((x, -0.46, 0.006), (x, -0.12, 0.006), 0.034, 0.012, "metal", IRON, up=(0, 0, 1), tone=0)
        z1 = d - 0.05; ends = [((-a + 0.04, 0.0), (-a + 0.04, z1)), ((-a + 0.04, z1), (a - 0.04, z1)), ((a - 0.04, z1), (a - 0.04, 0.0))]
        for (x0, z0), (x1, z2) in ends:
            L = math.hypot(x1 - x0, z2 - z0); n = max(2, int(round(L / 0.115)))
            t.stick((x0, H - 0.008, z0), (x1, H - 0.008, z2), 0.045, 0.014, "metal", IRON, 0.004, "#3a3e42", tone=0); t.stick((x0, 0.09, z0), (x1, 0.09, z2), 0.022, 0.01, "metal", IRON, tone=0); t.stick((x0, 0.86, z0), (x1, 0.86, z2), 0.022, 0.01, "metal", IRON, tone=0)
            for i in range(1, n):
                k = i / n; x, z = x0 + (x1 - x0) * k, z0 + (z2 - z0) * k; bent = (k, )
                if x0 == x1 or i % 2:
                    t.rod((x, 0.09, z), (x, 0.86, z), 0.0065, "metal", IRON, 5)
                else:                 # every second one has a belly
                    t.tube([(x, 0.09, z), (x, 0.15, z + 0.037), (x, 0.235, z + 0.057), (x, 0.42, z + 0.035), (x, 0.58, z + 0.004), (x, 0.86, z)], 0.0075, "metal", IRON, 3, cap=False)
                if x0 != x1:
                    t.add(flat_ring(0.034, 0.009, 8, IRON, (x + (x1 - x0) / n / 2, 0.923, z)), "metal", both=True)
        for x in (-a + 0.04, a - 0.04):
            t.rod((x, 0.0, z1), (x, H + 0.02, z1), 0.012, "metal", IRON, 4); t.add(ball(0.026, colour(BRASS), sides=6, rings=4, at=(x, H + 0.042, z1)), "metal", gloss=0.6)
        fab = "stone"
        if w > 2:                    # somebody lives here
            t.add(striped(lambda u, v: (-0.75 + 0.62 * u, H + 0.012 + (0.02 if 0.38 < v < 0.5 else 0) - abs(v - 0.44) * (0.9 if v > 0.44 else 0.6), z1 + (0.034 if v > 0.44 else -0.034) + 0.012 * math.sin(u * 9 + v * 3) * abs(v - 0.44) * 3), 9, np.linspace(0, 1, 8), [CORAL, CREAM] * 4, "u", 1, lambda u, v: max(0, v - 0.5) * 0.35), "cloth", both=True)
            with t.at(0.95, 0, 0.26):
                pot_shape(t, 0.13, 0.2); geranium(t, 0.2, 0.17, 26, 5, PINK)
    else:
        for x in np.linspace(-a + 0.12, a - 0.12, 3 if w < 2 else 4):
            t.stick((x, -0.105, 0.0), (x, -0.105, d - 0.02), 0.09, 0.12, "painted", "#e8dfcc", 0.008, "#bfae8f"); t.stick((x, -0.5, 0.03), (x, -0.16, 0.55), 0.06, 0.06, "painted", "#e4dbc7", 0.008)
        n = int(round(w / 0.145)); s = w / n
        for i in range(n):
            x = -a + s * (i + 0.5); t.stick((x, -0.022, 0.0), (x, -0.022, d + h_.u(-0.004, 0.012)), s - 0.008, 0.04, "planks", "#d8cbb6", 0.006, tone=0.1)
        z1 = d - 0.07; t.stick((-a, H - 0.02, z1), (a, H - 0.02, z1), 0.09, 0.04, "painted", "#f1ebdd", 0.008, "#c3b08a")
        for s_ in (-1, 1):
            x = s_ * (a - 0.045); t.stick((x, H - 0.02, 0), (x, H - 0.02, z1), 0.08, 0.04, "painted", "#f1ebdd", 0.008, "#c3b08a"); t.stick((x, 0.1, 0), (x, 0.1, z1), 0.05, 0.05, "painted", "#eee7d8", 0.006); t.stick((x, 0.0, z1), (x, H + 0.06, z1), 0.09, 0.09, "painted", "#f1ebdd", 0.008, "#c3b08a", up=(0, 0, 1)); t.add(lathe([(0, H + 0.13), (0.03, H + 0.12), (0.042, H + 0.095), (0.03, H + 0.07), (0.05, H + 0.06)], 10, colour("#f1ebdd")).at(x, 0, z1), "painted")
        t.stick((-a, 0.1, z1), (a, 0.1, z1), 0.05, 0.05, "painted", "#eee7d8", 0.006)
        prof = [(0.018, 0.12), (0.024, 0.23), (0.014, 0.28), (0.03, 0.42), (0.013, 0.74), (0.022, 0.80), (0.018, 0.97)]; g = lathe(prof, 6, colour("#f0eadb"), crease=60)
        for (x0, z0), (x1, z2) in [((-a + 0.05, 0.0), (-a + 0.05, z1)), ((-a + 0.05, z1), (a - 0.05, z1)), ((a - 0.05, z1), (a - 0.05, 0.0))]:
            L = math.hypot(x1 - x0, z2 - z0); n = max(2, int(round(L / 0.15)))
            for i in range(1, n):
                q = g.copy(); q.c *= 1 + h_.g(0.04); t.add(q.at(x0 + (x1 - x0) * i / n, 0, z0 + (z2 - z0) * i / n), "painted")
        fab = "wood"
        if w > 2:
            with t.at(-0.88, 0, 0.45):
                pot_shape(t, 0.14, 0.24, "#3f7f86", gloss=0.7); palm_plant(t, 0.22, 0.44, 7)
    t.box(-a, a, -0.13, 0.0, 0, d, fab); k = 0.05
    t.box(-a, a, 0.0, H, d - 0.05 - k, d - 0.05 + k / 2, "metal" if not wood else "wood"); t.box(-a, -a + 0.075, 0.0, H, 0, d - 0.05, "metal" if not wood else "wood"); t.box(a - 0.075, a, 0.0, H, 0, d - 0.05, "metal" if not wood else "wood")


thing(balcony_iron_16=dict(w=1.6), balcony_iron_26=dict(w=2.6), balcony_wood_16=dict(w=1.6, wood=True), balcony_wood_26=dict(w=2.6, wood=True))(balcony)


def awning(t, w=2.4, col=None):
    d, drop = (1.3, 0.5) if w < 3 else (1.5, 0.55); a = w / 2; t.foot = 0; n = int(round(w / 0.24)) | 1; t.noise = 0.03
    top = lambda x, v: V(x, -drop * v - 0.045 * math.sin(math.pi * v) * (0.6 + 0.4 * math.cos(x * 5)), 0.03 + d * v)
    for i in range(n):                # stripe by stripe, so that the colours meet in a line
        x0, x1 = -a + w * i / n, -a + w * (i + 1) / n; c = colour(CREAM if (i % 2 or col is None) else col); c = c * (0.98 if col is None else 1)
        if col is None:
            c = colour("#f6f1e6")
        t.add(grid(lambda u, v: top(x0 + (x1 - x0) * u, v), 2, 6, c, lambda u, v: 0.05), "cloth", both=True)
        def flap(u, v):               # the scalloped edge hangs from it
            q = top(x0 + (x1 - x0) * u, 1.0); s = 0.13 + 0.07 * math.sin(math.pi * u); return q + V(0, -s * v, 0.012 * math.sin(3.0 * v + i))
        t.add(grid(flap, 4, 2, c * 0.97, lambda u, v: 0.05 + 0.4 * v), "cloth", both=True)
        t.tube([flap(u, 1.0) + V(0, 0, 0.002) for u in np.linspace(0, 1, 4)], 0.0045, "cloth", CREAM if col else "#e8e0d0", 3, cap=False)
    t.rod((-a, -0.03, 0.035), (a, -0.03, 0.035), 0.028, "metal", "#dcd8cc", 8); t.rod((-a, -drop - 0.022, d + 0.028), (a, -drop - 0.022, d + 0.028), 0.016, "metal", "#dcd8cc", 7)
    for s in (-1, 1):                 # the arms fold when the season is over
        x = s * (a - 0.03); t.tube([(x, -drop - 0.022, d + 0.02), (x, -0.62 - drop * 0.35, 0.03)], 0.012, "metal", "#dcd8cc", 6); t.stick((x, -0.86 - drop * 0.35, 0.012), (x, -0.4 - drop * 0.35, 0.012), 0.05, 0.018, "metal", IRON, up=(0, 0, 1), tone=0); t.rod((x - 0.02, -0.62 - drop * 0.35, 0.03), (x + 0.02, -0.62 - drop * 0.35, 0.03), 0.022, "metal", IRON, 8)
        t.stick((x, -0.09, 0.012), (x, 0.03, 0.012), 0.07, 0.02, "metal", IRON, up=(0, 0, 1), tone=0)
    t.hull([(s * a, y, z) for s in (-1, 1) for y, z in ((0.0, 0.0), (-0.08, 0.0), (-drop, d + 0.03), (-drop - 0.08, d + 0.03))], "cloth", BOUNCE)


for _w, _n in ((2.4, "24"), (3.6, "36")):
    for _c, _h in (("", None), ("_coral", CORAL), ("_sea", SEA), ("_sun", SUN)):
        thing(**{f"awning_{_n}{_c}": dict(w=_w, col=_h)})(awning)


def arm(t, z=0.95):
    """The iron arm a sign hangs on."""
    t.foot = 0; t.stick((0, 0, 0.0), (0, 0, z - 0.03), 0.018, 0.024, "metal", IRON, 0.003, tone=0); t.stick((0, -0.42, 0.006), (0, 0.05, 0.006), 0.045, 0.012, "metal", IRON, up=(0, 0, 1), tone=0); t.nails([(0, 0.03, 0.013), (0, -0.39, 0.013)], r=0.01, col="#5a5e61")
    t.tube(smoothline([(0, -0.36, 0.012), (0, -0.3, 0.12), (0, -0.12, 0.3), (0, -0.02, 0.5)], 4), 0.008, "metal", IRON, 5); t.tube(curl((0, -0.115, 0.12), 0.08, 0.014, -1.2, 1.5, 16, (0, 0, 1)), 0.007, "metal", IRON, 5); t.tube(curl((0, 0.028, z - 0.03), 0.03, 0.008, -math.pi / 2, 1.2, 12, (0, 0, 1)), 0.008, "metal", IRON, 5)
    for q in (0.3, 0.8):
        t.add(torus(0.016, 0.0035, colour(IRON), n=10, k=4, at=(0, -0.026, q), M=RX(math.pi / 2)), "metal")


@thing("sign_bracket", sign_hang=dict(board=True))
def sign_bracket(t, board=False):
    arm(t)
    if board:
        for q in (0.3, 0.8):
            t.add(chain([(0, -0.04, q), (0, -0.155, q)], 0.0032, colour(IRON), 0.026), "metal")
        o = [(-0.31, -0.225), (0.31, -0.225), (0.31, 0.15)] + [(0.31 * math.cos(a), 0.15 + 0.075 * math.sin(a)) for a in np.linspace(0, math.pi, 13)[1:-1]] + [(-0.31, 0.15)]; F = np.stack([V(0, 0, -1), V(0, 1, 0), V(1, 0, 0)], 1)
        t.add(extrude(o, 0.036, F, (-0.018, -0.38, 0.55), colour("#f4eee0"), 0.004), "painted")
        for s in (-1, 1):             # a moulding round it
            L = [(-0.31, -0.225), (0.31, -0.225), (0.31, 0.15)] + [(0.31 * math.cos(a), 0.15 + 0.075 * math.sin(a)) for a in np.linspace(0, math.pi, 13)[1:-1]] + [(-0.31, 0.15), (-0.31, -0.225)]
            t.tube([(s * 0.019, -0.38 + y * 0.965, 0.55 + z * 0.965) for z, y in L], 0.007, "painted", "#8a7a5e", 4, cap=False)


@thing(sign_board_24=dict(w=2.4, h=0.5, d=0.07), sign_board_12=dict(w=1.2, h=0.4, d=0.06))
def sign_board(t, w, h, d):
    t.foot = 0; a = w / 2; n = 3
    for i in range(n):
        y = h * (i + 0.5) / n; t.stick((-a + 0.02, y, d - 0.026), (a - 0.02, y, d - 0.026), h / n - 0.002, 0.03, "painted", "#f4eee0", 0.003, up=(0, 0, 1), tone=0.02)
    for y in (0.016, h - 0.016):
        t.stick((-a, y, d - 0.02), (a, y, d - 0.02), 0.04, 0.05, "painted", "#d8ceb8", 0.007, "#b9a681", up=(0, 0, 1), tone=0)
    for x in (-a + 0.018, a - 0.018):
        t.stick((x, 0, d - 0.02), (x, h, d - 0.02), 0.036, 0.048, "painted", "#d8ceb8", 0.007, "#b9a681", up=(0, 0, 1), tone=0)
    for x in (-a * 0.7, a * 0.7):
        t.stick((x, 0.05, 0.012), (x, h - 0.05, 0.012), 0.05, 0.03, "timber", GREY, up=(0, 0, 1))
        t.nails([(x, 0.12, d - 0.0105), (x, h - 0.12, d - 0.0105)], r=0.007)


# ======================================================================
# what grows in pots
# ======================================================================
def pot_shape(t, r, h, col=CLAY, gloss=0.0, foot=0.68, lip=0.16, soil=0.84, sides=14, saucer=False, solid=False):
    """A clay pot from y 0 to h, r at its lip, earth in it. A chip is out of its rim."""
    k = colour(col); th = max(0.008, r * 0.09); a = h * (1 - lip)
    g = lathe([(0, 0.0), (r * foot - 0.006, 0.0), (r * foot, 0.006), (r * 0.93, a), (r, a + 0.004), (r * 1.01, h - 0.006), (r * 1.0, h), (r - th, h), (r - th * 1.3, h - 0.012), (r * 0.8, h * soil - 0.005)], sides, k)
    c = g.p[:, 1] > h - 0.02; q = np.exp(-((np.arctan2(g.p[:, 0], g.p[:, 2]) - 0.9) / 0.22) ** 2); g.p[c, 1] -= (0.03 * q * r / 0.17)[c]; g.c *= (1 + 0.10 * vnoise(g.p * 11 + r * 50, 3))[:, None]
    if not gloss:   # salts come through clay and dry white
        w = np.clip(0.5 * smooth(0.25, 0.75, vnoise(g.p * (5, 9, 5) + 9.1, 7) * 0.5 + 0.5 - g.p[:, 1] / h * 0.3), 0, 1)[:, None]; g.c += (colour("#e6cdb4") - g.c) * w * 0.55
    t.add(g, "plaster", gloss=gloss); t.add(lathe([(r * 0.86, h * soil), (0.0, h * soil + 0.012)], 10, colour(SOIL)), "forest", raw=True)
    if saucer:
        t.add(lathe([(0, 0), (r * 0.95, 0), (r * 1.1, 0.02), (r * 1.06, 0.022), (r * 0.9, 0.008), (0, 0.008)], sides, k * 0.9), "plaster")
    if solid:
        t.drum(r * 0.92, 0, h, "tile", sides=6)


def leaf_round(p, n, r, col, h, lobes=6, cup=0.25):
    """A round leaf, a little cupped, crinkled at its edge."""
    n = unit(np.asarray(n, float)); x = unit(np.cross(n, (0.31, 0.2, 0.93))); y = np.cross(n, x); a = np.arange(lobes) / lobes * TAU + h.u(0, 6); q = r * (1 + h.g(0.12, lobes)); c = colour(col)
    P = np.concatenate([[np.asarray(p, float)], p + (np.cos(a) * q)[:, None] * x + (np.sin(a) * q)[:, None] * y + n * (cup * r * (0.6 + 0.4 * np.cos(a * 3)))[:, None]]); g = Geo(P, [(0, i + 1, (i + 1) % lobes + 1) for i in range(lobes)], n, np.concatenate([[c * 0.72], np.tile(c, (lobes, 1))]), whole=True); return g


def petals(p, n, r, col, h, k=5, mid=None):
    n = unit(np.asarray(n, float)); x = unit(np.cross(n, (0.2, 0.3, 0.9))); y = np.cross(n, x); a = np.arange(k) / k * TAU + h.u(0, 6); c = colour(col); P, T_, C = [p + n * 0.0], [], [colour(mid) if mid else c * 0.7]
    for q in a:
        d = np.cos(q) * x + np.sin(q) * y; e = np.cos(q + 0.52) * x + np.sin(q + 0.52) * y; f = np.cos(q - 0.52) * x + np.sin(q - 0.52) * y; b = len(P); P += [p + f * r * 0.62 + n * r * 0.1, p + d * r + n * r * 0.16, p + e * r * 0.62 + n * r * 0.1]; T_ += [(0, b, b + 1), (0, b + 1, b + 2)]; v = 1 + h.g(0.06); C += [c * v] * 3
    return Geo(P, T_, n, np.clip(C, 0, 1), whole=True)


def geranium(t, y, r, leaves=34, heads=6, col=RED, high=0.26, r2=None):
    h = t.h; r2 = r2 or r * 1.5; g = []; P, D = scatter_ball(h, leaves, r2, (1, high / r2 * 0.75, 1), -0.25)
    for p, d in zip(P, D):
        q = V(0, y + high * 0.35, 0) + p; g.append(leaf_round(q, unit(d + (0, 0.9, 0)), h.u(0.044, 0.068) * (r2 / 0.24) ** 0.5, h.tone(colour(h.pick([LEAF, LEAF2, LEAF])), 0.12), h))
    for _ in range(max(4, leaves // 7)):
        a = h.u(0, TAU); g.append(blade((0, y - 0.02, 0), (math.cos(a) * 0.6, 1, math.sin(a) * 0.6), high * 0.8, 0.009, "#7b8f4a", 0.1, 0, 2))
    t.leaves(g, 0.25); f = []
    for i in range(heads):
        a = TAU * i / heads + h.u(-0.5, 0.5); q = r2 * h.u(0.25, 0.9); top = V(math.cos(a) * q, y + high * h.u(0.85, 1.35), math.sin(a) * q); f.append(blade(V(math.cos(a) * q * 0.4, y + 0.05, math.sin(a) * q * 0.4), top - V(math.cos(a) * q * 0.4, y + 0.05, math.sin(a) * q * 0.4), float(np.linalg.norm(top - V(math.cos(a) * q * 0.4, y + 0.05, math.sin(a) * q * 0.4))), 0.007, "#6f8a3f", 0.0, 0, 1))
        P2, D2 = scatter_ball(h, 8, 0.040, (1, 0.75, 1), -0.1)
        for p, d in zip(P2, D2):
            f.append(petals(top + p, d, 0.031, h.tone(colour(col), 0.12), h, 3))
    t.leaves(f, 0.4, gloss=0.1)


def palm_plant(t, y, high, fronds=8, wide=0.34, tint="#e6f0d0", drop=1.1):
    """A young palm: leaves of the cut-out picture, each bent its own way, the young ones upright."""
    h = t.h
    for i in range(fronds):
        k = i / fronds; a = i * 2.399 + h.u(-0.2, 0.2); el = 0.45 + 1.0 * k + h.g(0.06); L = high * h.u(0.88, 1.08) * (1 - 0.18 * k); d = V(math.cos(a) * math.cos(el), math.sin(el), math.sin(a) * math.cos(el)); p = V(math.cos(a) * 0.02, y - 0.02, math.sin(a) * 0.02); path = [p]; n = 7
        for j in range(n):
            d = unit(d - UP * drop / n * (0.35 + 1.3 * j / n)); p = p + d * L / n; path.append(p)
        t.frond("palm_leaf", path, wide * L / high, 0.35, h.tone(colour(tint), 0.10), 0.6, side=(-math.sin(a), 0, math.cos(a)))


def ferns(t, at, n, long, wide, tint="#dfeeb8", el=(0.5, 1.4), drop=1.5):
    """Fern fronds round a point."""
    h = t.h; at = np.asarray(at, float)
    for i in range(n):
        a = i * 2.399 + h.u(-0.25, 0.25); e = el[0] + (el[1] - el[0]) * (i / n) + h.g(0.07); L = long * h.u(0.8, 1.1); d = V(math.cos(a) * math.cos(e), math.sin(e), math.sin(a) * math.cos(e)); p = at + V(math.cos(a), 0, math.sin(a)) * 0.02; path = [p]; m = 6
        for j in range(m):
            d = unit(d - UP * drop / m * (0.4 + 1.2 * j / m)); p = p + d * L / m; path.append(p)
        t.frond("palm_leaf", path, wide * h.u(0.85, 1.15), 0.15, h.tone(colour(tint), 0.14), 0.5, side=(-math.sin(a), 0, math.cos(a)), taper=(0.8, 1.15, 1.0, 0.7))


def sprays(t, places, ways, size, tints=("#6f9f45", "#8cb657", "#557f38"), sway=0.3, cells=(3, 3), bow=0.12, jitter=0.35):
    """Twigs full of leaves over a round or square bush: at each place one, lying back along its way out."""
    h = t.h
    for i, (p, d) in enumerate(zip(places, ways)):
        d = unit(np.asarray(d, float) + h.g(jitter, 3)); yaw = math.atan2(d[0], d[2]); up = math.asin(np.clip(d[1], -1, 1)); s = size * h.u(0.8, 1.2); t.cut("leaves_a" if i % 2 else "leaves_b", p, yaw=yaw, scale=s, tint=h.tone(colour(h.pick(list(tints))), 0.12), pin="middle", lean=up * 0.9, turn=h.u(-1.4, 1.4), bow=bow * s, sway=sway, cells=cells)


def tufts(t, places, high, wide, cols, n=9, sway=0.5, lean=0.5):
    """Grass in tufts: places (x, y, z)."""
    h = t.h; g = []
    for p in places:
        for _ in range(n):
            a = h.u(0, TAU); e = h.u(0.05, lean); g.append(blade(np.asarray(p, float) + V(h.g(0.018), 0, h.g(0.018)), (math.cos(a) * e, 1, math.sin(a) * e), high * h.u(0.6, 1.15), wide, h.tone(colour(h.pick(cols)), 0.1), h.u(0.3, 1.1), 0.15, 3, shape=(0.8, 1.0, 0.7, 0.0)))
    t.leaves(g, sway)


def daisies(t, places, r, col, stalk=0.2, mid="#d9a32c"):
    h = t.h; g = []
    for p in places:
        p = np.asarray(p, float); top = p + V(h.g(0.03), stalk * h.u(0.75, 1.2), h.g(0.03)); g.append(blade(p, top - p, float(np.linalg.norm(top - p)), 0.006, "#6f8a3f", 0, 0, 1)); g.append(petals(top, (h.g(0.35), 1, h.g(0.35) + 0.3), r, h.tone(colour(col), 0.08), h, 6, mid))
    t.leaves(g, 0.45, gloss=0.08)


@thing("pot_geranium")
def pot_geranium(t):
    pot_shape(t, 0.17, 0.3, solid=True, saucer=True); geranium(t, 0.26, 0.17, 44, 10, RED, 0.27, 0.235)


@thing("pot_agave")
def pot_agave(t):
    pot_shape(t, 0.3, 0.27, CLAY2, foot=0.55, soil=0.9, sides=18, solid=True); h = t.h; g = []
    for i in range(26):
        a = i * 2.399; e = 0.25 + 1.05 * (1 - i / 26); L = 0.42 - 0.16 * (i / 26) + h.g(0.02); g.append(blade((math.cos(a) * 0.03, 0.25, math.sin(a) * 0.03), (math.cos(a) * math.sin(e), math.cos(e), math.sin(a) * math.sin(e)), L, 0.10 - 0.03 * i / 26, h.tone(colour("#5f9277"), 0.07), 0.35 * (1 - i / 26), 0.5, 4, "#8fa86a", shape=(0.75, 1.0, 0.95, 0.6, 0.0)))
    t.leaves(g, 0.05, gloss=0.15)
    t.add([ball(0.02 + 0.012 * h.u(), h.tone(colour("#b9ad98"), 0.1), sides=6, rings=4, at=(math.cos(a) * 0.22, 0.25, math.sin(a) * 0.22), squash=(1, 0.6, 1)) for a in h.u(0, TAU, 9)], "concrete")


@thing("pot_lemon")
def pot_lemon(t):
    h = t.h; a, H = 0.24, 0.45; t.foot = 0.14
    for s in (-1, 1):
        for i in range(4):
            y = 0.045 + (H - 0.05) * (i + 0.5) / 4; t.stick((-a, y, s * a), (a, y, s * a), (H - 0.05) / 4 - 0.004, 0.024, "painted", "#eee8da", 0.004, "#bda987", up=(0, 0, 1)); t.stick((s * a, y, -a), (s * a, y, a), (H - 0.05) / 4 - 0.004, 0.024, "painted", "#eee8da", 0.004, "#bda987", up=(1, 0, 0))
        for q in (-1, 1):
            t.stick((s * (a + 0.004), 0, q * (a + 0.004)), (s * (a + 0.004), H + 0.03, q * (a + 0.004)), 0.05, 0.05, "painted", "#eee8da", 0.006, "#bda987", up=(0, 0, 1)); t.add(ball(0.03, colour("#eee8da"), sides=8, rings=5, at=(s * (a + 0.004), H + 0.05, q * (a + 0.004))), "painted")
    t.add(kit.quad((-a, H - 0.05, a), (a, H - 0.05, a), (a, H - 0.05, -a), (-a, H - 0.05, -a), colour(SOIL)), "forest", raw=True); trunk = smoothline([(0, H - 0.08, 0), (0.03, 0.8, 0.01), (-0.01, 1.05, -0.02), (0.02, 1.28, 0)], 4); t.tube(trunk, np.linspace(0.026, 0.017, len(trunk)), "bark", "#c9b8a0", 7)
    for i in range(6):
        b = i * 1.1 + 0.3; t.tube(smoothline([(0.0, 1.08 + 0.03 * i, 0), (math.cos(b) * 0.17, 1.28 + 0.05 * i, math.sin(b) * 0.17), (math.cos(b) * 0.33, 1.38 + 0.07 * i, math.sin(b) * 0.33)], 2), [0.014, 0.012, 0.010, 0.007, 0.004], "bark", "#b9ab8c", 3)
    P, D = scatter_ball(h, 46, 0.36, (1, 0.95, 1), -0.85); sprays(t, P * h.u(0.75, 1.1, 46)[:, None] + (0, 1.52, 0), D, 0.40)
    for i, (p, d) in enumerate(zip(P[4::4], D[4::4])):      # twigs with lemons and flowers on them
        d = unit(d + (0, 0.1, 0)); t.cut("lemon_a", p * 1.02 + (0, 1.50, 0), yaw=math.atan2(d[0], d[2]), scale=h.u(0.44, 0.52), pin="middle", lean=math.asin(np.clip(d[1], -1, 1)) * 0.6, turn=h.u(-0.5, 0.5), bow=0.05, sway=0.3, cells=(3, 3))
    P, D = scatter_ball(h, 14, 0.18, (1, 1, 1), -1.0); sprays(t, P + (0, 1.5, 0), D, 0.42, ("#3f6a2c", "#4a7532"), jitter=0.6)
    for i in range(6):
        d = unit(h.g(1, 3) * (1, 0.6, 1) + (0, 0.12, 0.1)); d[1] = max(d[1], -0.42); p = d * h.u(0.40, 0.47) * (1, 0.95, 1) + (0, 1.55, 0); t.add(aim(lathe([(0, 0), (0.024, 0.011), (0.034, 0.038), (0.023, 0.067), (0, 0.084)], 6, h.tone(colour("#f2c93a"), 0.05), crease=60), p, p + V(h.g(0.2), -1, h.g(0.2))), "plaster", gloss=0.35)
    t.box(-a, a, 0, H, -a, a); t.drum(0.05, H, 1.1, "wood", sides=5)


@thing("pot_fern")
def pot_fern(t):
    k = colour("#b0603c"); g = lathe([(0, 0), (0.13, 0), (0.135, 0.02), (0.1, 0.07), (0.075, 0.11), (0.085, 0.14), (0.15, 0.27), (0.185, 0.42), (0.19, 0.53), (0.21, 0.56), (0.225, 0.58), (0.225, 0.6), (0.2, 0.6), (0.18, 0.55)], 16, k); g.c *= (1 + 0.12 * vnoise(g.p * 8, 2))[:, None]; t.add(g, "plaster"); t.add(lathe([(0.19, 0.55), (0, 0.565)], 10, colour(SOIL)), "forest", raw=True); ferns(t, (0, 0.55, 0), 26, 0.58, 0.17); t.drum(0.17, 0, 0.6, "tile", sides=6)


@thing("pot_palm")
def pot_palm(t):
    k = colour("#2f6f9e"); g = lathe([(0, 0), (0.17, 0), (0.18, 0.02), (0.26, 0.2), (0.285, 0.34), (0.26, 0.46), (0.215, 0.5), (0.225, 0.53), (0.24, 0.55), (0.215, 0.55), (0.195, 0.5)], 20, k); y = g.p[:, 1]; drip = 0.12 + 0.05 * np.sin(np.arctan2(g.p[:, 0], g.p[:, 2]) * 5) + 0.03 * np.sin(np.arctan2(g.p[:, 0], g.p[:, 2]) * 11); g.c = np.where((y < drip)[:, None], colour("#b47a52"), g.c * (1 + 0.18 * vnoise(g.p * 7, 4))[:, None]); t.add(g, "plaster", gloss=0.85)
    t.add(lathe([(0.205, 0.49), (0, 0.51)], 10, colour(SOIL)), "forest", raw=True); tr = smoothline([(0, 0.48, 0), (0.015, 0.62, 0.01), (0, 0.78, 0)], 4); t.tube(tr, [0.055, 0.06, 0.055, 0.05, 0.046, 0.043, 0.04, 0.036, 0.03], "bark", "#c2a986", 9); palm_plant(t, 0.78, 0.98, 15, 0.36, drop=1.45); t.drum(0.25, 0, 0.55, "tile", sides=8)


@thing("pot_herbs")
def pot_herbs(t):
    h = t.h; t.foot = 0.05; t.stick((-0.37, 0.012, 0), (0.37, 0.012, 0), 0.2, 0.024, "timber", GREY, 0.004)
    for i, (x, r, hh, c) in enumerate(((-0.27, 0.05, 0.12, "#c94f3a"), (-0.13, 0.044, 0.105, "#e0b648"), (0.0, 0.056, 0.13, "#4f8d86"), (0.14, 0.047, 0.1, "#d9d2c0"), (0.27, 0.052, 0.125, "#7f9f58"))):
        with t.at(x, 0.024, h.g(0.012), yaw=h.u(0, 3)):
            g = lathe([(0, 0), (r, 0), (r, 0.004), (r * 0.985, 0.008), (r * 0.985, hh - 0.008), (r, hh - 0.004), (r, hh), (r - 0.003, hh), (r - 0.003, hh - 0.02)], 12, colour(c)); m = (g.p[:, 1] > hh * 0.3) & (g.p[:, 1] < hh * 0.7); t.add(g, "metal", gloss=0.35); t.add(lathe([(r * 1.004, hh * 0.32), (r * 1.004, hh * 0.68)], 12, colour(CREAM)), "metal", raw=True, both=True); t.add(lathe([(r * 0.95, hh - 0.018), (0, hh - 0.012)], 8, colour(SOIL)), "forest", raw=True)
            if i in (0, 3):
                tufts(t, [(h.g(0.018), hh - 0.015, h.g(0.018)) for _ in range(3)], 0.17, 0.006, ["#7fa24c", "#93b45a"], 8, 0.4)
            else:
                P, D = scatter_ball(h, 26, 0.075, (1, 1.05, 1), -0.2); t.leaves([blade(p * h.u(0.5, 1) + (0, hh + 0.05, 0), unit(d + (0, 0.5, 0)), h.u(0.03, 0.05), 0.024, h.tone(colour(h.pick(["#5f8f3c", "#78a648", "#4b7a35"])), 0.1), 0.4, 0.25, 2, shape=(0.4, 1, 0)) for p, d in zip(P, D)], 0.3)


@thing("pot_empty")
def pot_empty(t):
    t.add(lathe([(0, 0), (0.118, 0), (0.122, 0.006), (0.162, 0.27), (0.176, 0.272), (0.18, 0.33), (0.172, 0.34), (0.16, 0.336), (0.15, 0.27), (0.112, 0.02), (0, 0.018)], 16, colour("#dba07c")), "plaster"); t.drum(0.16, 0, 0.33, "tile", sides=6)


@thing("pot_stack")
def pot_stack(t):
    c = [CLAY, CLAY2, "#c97a52"]; prof = lambda r, h: [(0, 0), (r * 0.66, 0), (r * 0.68, 0.005), (r * 0.92, h * 0.83), (r, h * 0.84), (r, h), (r * 0.92, h), (r * 0.84, h * 0.82), (r * 0.6, 0.012), (0, 0.012)]
    for i in range(4):
        with t.at(-0.14 + 0.006 * i, 0.075 * i, -0.02 - 0.01 * i, M=RZ(0.02 * i) @ RX(-0.02 * i)):
            t.add(lathe(prof(0.135, 0.24), 14, colour(c[i % 3])), "plaster")
    for i in range(2):
        with t.at(0.17, 0.06 * i, 0.06, M=RZ(-0.03 * i)):
            t.add(lathe(prof(0.11, 0.19), 12, colour(c[(i + 1) % 3])), "plaster")
    with t.at(0.05, 0.085, 0.13, M=RY(0.7) @ RX(1.62)):    # the one that fell
        t.add(lathe(prof(0.1, 0.17), 12, colour(CLAY), a0=0.4, a1=TAU - 0.5), "plaster", both=True)
    for x, z, a in ((0.27, 0.17, 0.4), (-0.02, 0.24, 1.9), (0.13, 0.27, 2.6)):
        t.add(extrude([(-0.03, -0.02), (0.035, -0.025), (0.02, 0.03), (-0.015, 0.02)], 0.009, RY(a) @ RX(-math.pi / 2), (x, 0.002, z), colour(CLAY), 0.002), "plaster")


@thing("window_box")
def window_box(t):
    t.foot = 0; a = 0.44
    t.stick((-a, 0.09, 0.19), (a, 0.09, 0.19), 0.17, 0.02, "painted", "#eee8da", 0.004, "#bda987", up=(0, 0, 1)); t.stick((-a, 0.09, 0.02), (a, 0.09, 0.02), 0.17, 0.018, "painted", "#e4dccb", 0.004, up=(0, 0, 1)); t.stick((-a, 0.012, 0.105), (a, 0.012, 0.105), 0.18, 0.02, "painted", "#e4dccb")
    for s in (-1, 1):
        t.stick((s * a, 0.09, 0.012), (s * a, 0.09, 0.2), 0.02, 0.18, "painted", "#eee8da", 0.004, "#bda987"); t.stick((s * 0.3, -0.03, 0.0), (s * 0.3, -0.03, 0.17), 0.03, 0.014, "metal", IRON, tone=0); t.stick((s * 0.3, -0.13, 0.006), (s * 0.3, 0.0, 0.006), 0.03, 0.012, "metal", IRON, up=(0, 0, 1), tone=0)
    t.add(kit.quad((-a, 0.145, 0.18), (a, 0.145, 0.18), (a, 0.145, 0.03), (-a, 0.145, 0.03), colour(SOIL)), "forest", raw=True)
    for x, c in ((-0.32, PINK), (-0.1, RED), (0.12, "#f2ece2"), (0.33, PINK)):
        with t.at(x, 0, 0.11):
            geranium(t, 0.13, 0.08, 22, 4, c, 0.19, 0.125)
    h = t.h                           # and something that hangs over the edge
    for i in range(7):
        x = -0.38 + 0.127 * i + h.g(0.02); t.cut("creeper", (x, 0.175 + h.g(0.01), 0.205 + 0.008 * (i % 2)), yaw=h.g(0.25), scale=0.20 + 0.05 * h.u(), pin="top", lean=0.10, tint=h.tone(colour("#e3efc4"), 0.12), sway=0.5, cells=(3, 4))
    sprays(t, [(x, 0.17, 0.17) for x in np.linspace(-0.38, 0.38, 9)], [(0, 0.8, 1)] * 9, 0.16)


@thing("planter_wood")
def planter_wood(t):
    h = t.h; a, b, H = 0.58, 0.2, 0.42
    for i in range(3):
        y = 0.05 + (H - 0.05) * (i + 0.5) / 3
        for s in (-1, 1):
            t.stick((-a, y, s * b), (a, y, s * b), (H - 0.05) / 3 - 0.005, 0.026, "painted", "#eee8da", 0.005, "#bda987", up=(0, 0, 1)); t.stick((s * a, y, -b), (s * a, y, b), (H - 0.05) / 3 - 0.005, 0.026, "painted", "#eee8da", 0.005, "#bda987", up=(1, 0, 0))
    for x in (-a, 0, a):
        for s in (-1, 1):
            t.stick((x, 0, s * (b + 0.018)), (x, H + 0.015, s * (b + 0.018)), 0.06, 0.03, "painted", "#eee8da", 0.005, "#bda987", up=(0, 0, 1))
    t.stick((-a - 0.03, H + 0.012, b + 0.01), (a + 0.03, H + 0.012, b + 0.01), 0.07, 0.026, "painted", "#f3ede0", 0.006, "#bda987"); t.stick((-a - 0.03, H + 0.012, -b - 0.01), (a + 0.03, H + 0.012, -b - 0.01), 0.07, 0.026, "painted", "#f3ede0", 0.006, "#bda987")
    t.add(kit.quad((-a, H - 0.04, b), (a, H - 0.04, b), (a, H - 0.04, -b), (-a, H - 0.04, -b), colour(SOIL)), "forest", raw=True)
    for i in range(22):
        x, z = -0.5 + 1.0 * ((i * 0.618) % 1), h.u(-0.13, 0.13); t.cut(("flowers_b", "grass_a", "flowers_a", "grass_a")[i % 4], (x, H - 0.06, z), yaw=h.u(0, TAU), scale=h.u(0.62, 0.85), pin="foot", lean=h.g(0.16), bow=0.05, cells=(3, 3), sway=0.5)
    daisies(t, [(h.u(-0.5, 0.5), H - 0.03, h.u(-0.14, 0.16)) for _ in range(12)], 0.036, "#f4efe6", 0.24); daisies(t, [(h.u(-0.5, 0.5), H - 0.03, h.u(-0.14, 0.16)) for _ in range(8)], 0.034, CORAL, 0.2, "#7a3b20")
    t.box(-a - 0.03, a + 0.03, 0, H + 0.02, -b - 0.045, b + 0.045)


def hedge(t, x0, x1, y0, y1, z0, z1, n=95, size=0.24):
    """A clipped bush: a dark heart, and twigs all over it."""
    h = t.h; m = V((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2); s = V((x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2); g = _puff(x0 + 0.02, x1 - 0.02, y0, y1 - 0.02, z0 + 0.02, z1 - 0.02, min(s) * 0.8, "#86a857"); g.c *= (0.62 + 0.3 * vnoise(g.p * 14, 5) + 0.3 * smooth(y0, y1, g.p[:, 1]))[:, None]; t.add(g, "grass", raw=True)
    P, D = [], []
    for i in range(n):
        f = i % 7; u, v = h.u(-1, 1), h.u(-1, 1); p, d = {0: ((u, 1, v), (0, 1, 0)), 1: ((u, 1, v), (0, 1, 0)), 2: ((u, v, 1), (0, 0.3, 1)), 3: ((u, v, 1), (0, 0.3, 1)), 4: ((u, v, -1), (0, 0.3, -1)), 5: ((u, v, -1), (0, 0.3, -1)), 6: ((1 if u > 0 else -1, v, h.u(-1, 1)), (1 if u > 0 else -1, 0.3, 0))}[f]; P.append(m + np.asarray(p) * s * 0.97); D.append(d)
    sprays(t, P, D, size, sway=0.10, jitter=0.3, bow=0.15)


@thing("planter_stone")
def planter_stone(t):
    a, b, H = 0.8, 0.3, 0.5; t.foot = 0.2; w = 0.075
    q = [(-a, -b), (a, -b), (a, b), (-a, b)]; ins = lambda k: [(-a + k, -b + k), (a - k, -b + k), (a - k, b - k), (-a + k, b - k)]
    t.add(loft([[(x, y, z) for x, z in ins(k)][::-1] for k, y in ((0.02, 0.0), (0.02, 0.07), (0.035, 0.085), (0.035, H - 0.09), (0.0, H - 0.07), (0.0, H - 0.012), (0.012, H), (w, H), (w + 0.005, H - 0.08))], "#d6cbb7", True, 30), "flag")
    t.add(kit.quad((-a + w, H - 0.07, b - w), (a - w, H - 0.07, b - w), (a - w, H - 0.07, -b + w), (-a + w, H - 0.07, -b + w), colour(SOIL)), "forest", raw=True); hedge(t, -a + 0.1, a - 0.1, H - 0.05, 0.92, -b + 0.09, b - 0.09); t.box(-a, a, 0, H, -b, b, "stone")


@thing("tree_ring")
def tree_ring(t):
    n = 10; r0, r1, H = 0.65, 0.95, 0.45; t.foot = 0.2; h = t.h
    for i in range(n):               # curved stones, with joints
        a0, a1 = TAU * i / n + 0.008, TAU * (i + 1) / n - 0.008; q = lambda r, a: (math.sin(a) * r, math.cos(a) * r); aa = np.linspace(a0, a1, 4); o = [q(r1, a) for a in aa] + [q(r0, a) for a in aa[::-1]]; c = h.tone(colour("#d3c7b2"), 0.05); ch = 0.014; o2 = [q(r1 - ch, a) for a in aa] + [q(r0 + ch, a) for a in aa[::-1]]
        t.add(loft([[(x, y, z) for x, z in L] for L, y in ((o, -0.1), (o, H - 0.09))], c * 0.9, True, 30), "stone_wall"); o3 = [q(r1 + 0.025, a) for a in aa] + [q(r0 - 0.015, a) for a in aa[::-1]]; o4 = [q(r1 + 0.012, a) for a in aa] + [q(r0, a) for a in aa[::-1]]
        t.add(loft([[(x, y, z) for x, z in L] for L, y in ((o3, H - 0.09), (o3, H - 0.014), (o4, H))], c, True, 30), "flag"); t.add(Geo([(x, H, z) for x, z in o4], fan([(x, z, 0) for x, z in o4]), (0, 1, 0), c), "flag")
        m = (a0 + a1) / 2; b0, b1 = TAU * i / n, TAU * (i + 1) / n; k = 1 / math.cos(math.pi / n) * 0.99; t.hull([(math.sin(a) * r * k, y, math.cos(a) * r * k) for a in (b0, b1) for r in (r0, r1) for y in (-0.1, H)], "stone")
    t.add(lathe([(r0 + 0.03, 0.3), (0, 0.33)], 16, colour(SOIL)), "forest", raw=True)


# ======================================================================
# the street
# ======================================================================
def lantern_head(t, y, s=1.0, sides=6, col="#1d2a27", x=0.0, z=0.0, hang=False):
    """Opal glass in an iron cage, y at its foot, 0.42 high at s 1."""
    with t.at(x, y, z):
        q = 0.11 * s; w = 0.165 * s; H = 0.26 * s; t.add(lathe([(0, 0), (q * 0.6, 0), (q * 1.12, 0.012 * s), (q * 1.12, 0.026 * s), (q * 0.9, 0.03 * s)], sides, colour(col), crease=20), "metal", gloss=0.35)
        t.add(lathe([(q, 0.028 * s), (w, H)], sides, colour("#f7e8c6"), crease=10), "plaster", raw=True, glow=1.0, gloss=0.6)
        for i in range(sides):
            a = TAU * i / sides; t.stick((math.sin(a) * q * 1.03, 0.025 * s, math.cos(a) * q * 1.03), (math.sin(a) * w * 1.03, H, math.cos(a) * w * 1.03), 0.012 * s, 0.012 * s, "metal", col, 0.002, tone=0, up=(math.sin(a), 0, math.cos(a)))
        t.add(lathe([(w * 0.98, H - 0.004), (w * 1.22, H), (w * 1.22, H + 0.012 * s), (w * 0.86, H + 0.06 * s), (w * 0.42, H + 0.10 * s), (w * 0.4, H + 0.115 * s), (w * 0.3, H + 0.13 * s), (w * 0.12, H + 0.15 * s), (w * 0.15, H + 0.165 * s), (0, H + 0.19 * s)], sides if sides > 5 else 12, colour(col), crease=20), "metal", gloss=0.35)


def post_of(t, top, col="#1d2a27", r=0.05):
    prof = [(0.17, -0.12), (0.17, 0.05), (0.155, 0.10), (0.12, 0.13), (0.115, 0.5), (0.137, 0.54), (0.09, 0.6), (r * 1.1, 0.8), (r, 1.6), (r * 1.4, 1.645), (r * 0.95, 1.7), (r * 0.8, top - 0.08), (r * 1.35, top - 0.035), (r * 0.7, top)]
    t.add(lathe(prof, 10, colour(col), crease=25), "metal", gloss=0.35, longest=1.6)
    for i in range(8):               # the plinth is fluted
        a = TAU * i / 8 + 0.2; t.stick((math.sin(a) * 0.118, 0.14, math.cos(a) * 0.118), (math.sin(a) * 0.114, 0.49, math.cos(a) * 0.114), 0.03, 0.012, "metal", col, 0.004, tone=0, up=(math.sin(a), 0, math.cos(a)))
    t.drum(0.11, 0, top, "metal", sides=6)


@thing("lamp_post")
def lamp_post(t):
    post_of(t, 3.08); t.rod((-0.24, 2.86, 0), (0.24, 2.86, 0), 0.013, "metal", "#1d2a27", 7)
    for s in (-1, 1):
        t.add(ball(0.022, colour("#1d2a27"), sides=6, rings=3, at=(s * 0.245, 2.86, 0)), "metal", gloss=0.35); t.tube(curl((s * 0.1, 2.77, 0), 0.075, 0.018, math.pi / 2, s * -1.2, 9), 0.0085, "metal", "#1d2a27", 3)
    lantern_head(t, 3.08, 1.12); t.light(0, 3.2, 0)
    with t.at(0, 1.98, 0.045):       # somebody lost something
        t.add(bx(-0.09, 0.09, -0.12, 0.13, 0.0, 0.003, "#f0e8d6", 0.001), "plaster"); t.add(bx(-0.055, 0.055, -0.01, 0.075, 0.003, 0.0045, "#6f8f9c", 0.001), "plaster"); t.nails([(0, 0.115, 0.004)], r=0.006, col=RED)
        stencil(t, [((-0.06, -0.036 - 0.024 * i), (0.06 - 0.02 * (i % 2), -0.036 - 0.024 * i)) for i in range(3)], (0, 0, 0.0022), np.eye(3), "#5b5247", 0.008)


@thing("lamp_post_double")
def lamp_post_double(t):
    post_of(t, 3.42, r=0.055); c = "#1d2a27"
    for s in (-1, 1):
        t.tube(smoothline([(0, 3.2, 0), (s * 0.2, 3.32, 0), (s * 0.42, 3.66, 0), (s * 0.6, 3.72, 0), (s * 0.66, 3.62, 0), (s * 0.6, 3.56, 0)], 5), 0.016, "metal", c, 7); t.tube(curl((s * 0.25, 3.5, 0), 0.1, 0.02, -math.pi / 2, s * 1.3, 14), 0.009, "metal", c, 5); lantern_head(t, 3.12, 1.0, 6, c, s * 0.6); t.light(s * 0.6, 3.3, 0)
    t.add(lathe([(0.03, 3.4), (0.03, 3.6), (0.055, 3.63), (0.03, 3.68), (0.06, 3.76), (0.02, 3.84), (0, 3.9)], 10, colour(c)), "metal", gloss=0.35)


@thing("lamp_post_wood")
def lamp_post_wood(t):
    """For paths: a squared larch post, a lantern on it, a roof of two boards over the lantern."""
    h = t.h; oak = "#c9a87c"; t.foot = 0.3; t.stick((0, -0.4, 0), (0.012, 1.97, 0), 0.095, 0.095, "timber", oak, 0.014, "#e4cda0", up=(0, 0, 1), tone=0); t.stick((0, 1.985, 0), (0, 2.015, 0), 0.23, 0.23, "timber", "#b8956a", 0.006, "#dcc398", up=(0, 0, 1))
    for i in range(6):
        a = TAU * i / 6 + h.g(0.15); s = V(h.u(0.05, 0.085), h.u(0.035, 0.055), h.u(0.045, 0.065)); g = ball(1.0, h.tone(colour("#b9ae9c"), 0.1), sides=7, rings=4); g.p = g.p * s * (1 + 0.12 * vnoise(g.p * 1.7 + i, 3))[:, None]; t.add(g.xf(RY(h.u(0, 6)), (math.cos(a) * 0.12, 0.012, math.sin(a) * 0.12)), "concrete")
    lantern_head(t, 2.015, 0.80, 6, "#26302d"); t.light(0, 2.2, 0)
    for s in (-1, 1):                 # two irons that carry the roof
        t.tube([(s * 0.10, 2.01, 0), (s * 0.155, 2.20, 0), (s * 0.13, 2.40, 0)], 0.007, "metal", "#26302d", 5); t.stick((-0.21, 2.452 - 0.006, s * 0.004), (-0.21 + 0.42, 2.452 - 0.006, s * 0.004), 0.02, 0.02, "timber", "#9a7a56", 0.003)
        t.stick((0, 2.468, s * 0.006), (0, 2.365, s * 0.175), 0.44, 0.018, "timber", h.tone(colour("#a98a62"), 0.08), 0.004, "#d6bd92", up=(0, 1, 0))
    t.tube([(0.052 * math.cos(q) * 1.18, 1.52 + 0.011 * q, 0.052 * math.sin(q) * 1.18) for q in np.linspace(0, TAU * 3, 25)], 0.008, "rope", "#e2cfa4", 5); stencil(t, [((-0.022, 0), (0.0, 0.03)), ((0.0, 0.03), (0.022, 0)), ((-0.022, 0.035), (0.0, 0.065)), ((0.0, 0.065), (0.022, 0.035))], (0.008, 1.25, 0.0482), np.eye(3), CREAM, 0.011)
    t.drum(0.055, 0, 2.0, "wood", sides=6)


@thing("lamp_wall")
def lamp_wall(t):
    c = "#1d2a27"; t.foot = 0; t.stick((0, -0.2, 0.008), (0, 0.13, 0.008), 0.06, 0.016, "metal", c, 0.003, up=(0, 0, 1), tone=0); t.nails([(0, 0.1, 0.017), (0, -0.17, 0.017)], r=0.01, col="#5a5e61")
    t.tube(smoothline([(0, -0.12, 0.01), (0, -0.06, 0.14), (0, 0.1, 0.24), (0, 0.17, 0.34), (0, 0.14, 0.43), (0, 0.06, 0.42)], 3), 0.012, "metal", c, 4); t.tube(curl((0, 0.0, 0.2), 0.07, 0.014, 0.6, 1.5, 11, (0, 0, 1)), 0.0085, "metal", c, 3); t.add(torus(0.014, 0.004, colour(c), n=5, k=3, at=(0, 0.045, 0.42), M=RX(math.pi / 2)), "metal"); lantern_head(t, -0.42, 1.02, 6, c, 0, 0.42); t.light(0, -0.12, 0.42)


def light_string(t, L, drop, n):
    t.foot = 0; p = sag((-L / 2, 0, 0), (L / 2, 0, 0), drop, n * 3); t.tube(p, 0.006, "rope", "#2b2a2a", 4, cap=False); h = t.h; t.dirt = 0
    for i in range(n):
        k = (i + 0.5) / n; y = -drop * 4 * k * (1 - k); x = -L / 2 + L * k
        with t.at(x, y, 0, M=RZ(h.g(0.12)) @ RX(h.g(0.1))):
            t.add(lathe([(0, 0.004), (0.013, 0.0), (0.017, -0.012), (0.017, -0.045), (0.011, -0.05)], 7, colour("#23262a")), "metal"); t.add(lathe([(0.012, -0.05), (0.03, -0.075), (0.036, -0.098), (0.028, -0.124), (0, -0.137)], 9, colour(["#ffe6b4", "#ffd9a0", "#ffe6b4", "#f9c48a"][i % 4]), crease=70), "plaster", raw=True, glow=1.0, gloss=0.8)
        t.light(x, y - 0.1, 0) if i % 3 == 1 else None
    for s in (-1, 1):
        t.add(torus(0.022, 0.004, colour(IRON), n=10, k=4, at=(s * (L / 2 + 0.01), 0, 0), M=RX(math.pi / 2)), "metal")


thing(lamp_string_6=dict(L=6.0, drop=0.45, n=9), lamp_string_10=dict(L=10.0, drop=0.8, n=14))(light_string)


@thing("bench")
def bench(t):
    c = "#20302b"; h = t.h
    for x in (-0.72, 0.72):          # cast ends
        t.tube(smoothline([(x, 0.0, 0.27), (x, 0.12, 0.235), (x, 0.3, 0.26), (x, 0.42, 0.24)], 2), 0.017, "metal", c, 4); t.tube(smoothline([(x, 0.0, -0.3), (x, 0.14, -0.23), (x, 0.4, -0.2), (x, 0.65, -0.25), (x, 0.86, -0.31)], 2), 0.017, "metal", c, 4)
        t.stick((x, 0.42, -0.21), (x, 0.42, 0.26), 0.03, 0.03, "metal", c, 0.005, tone=0); t.tube(smoothline([(x, 0.64, -0.245), (x, 0.665, -0.1), (x, 0.655, 0.1), (x, 0.6, 0.22), (x, 0.44, 0.235)], 2), 0.015, "metal", c, 4); t.tube(curl((x, 0.27, 0.02), 0.13, 0.03, 0, 1.4, 11, (0, 0, 1)), 0.0105, "metal", c, 3)
        for z in (0.27, -0.3):
            t.stick((x, 0.012, z - 0.05), (x, 0.012, z + 0.05), 0.06, 0.024, "metal", c, 0.006, tone=0)
    t.rod((-0.72, 0.2, 0.0), (0.72, 0.2, 0.0), 0.01, "metal", c, 6)
    for i, z in enumerate((0.215, 0.075, -0.065, -0.185)):
        k = colour("#f2ecdf") if i != 2 else colour("#d8c49c"); t.stick((-0.9 + h.u(0, 0.01), 0.442 - (0.006 if i == 1 else 0), z), (0.9 - h.u(0, 0.01), 0.442 - (0.006 if i == 1 else 0), z), 0.128 if i != 3 else 0.09, 0.03, "painted", k, 0.008, "#b9a27c")
        t.nails([(s * 0.72, 0.4575 - (0.006 if i == 1 else 0), z) for s in (-1, 1)], (0, 1, 0), 0.01, "#6b6d6c")
    for y, z in ((0.6, -0.215), (0.75, -0.26)):
        t.stick((-0.9, y, z), (0.9, y, z), 0.12, 0.028, "painted", "#f2ecdf", 0.008, "#b9a27c", up=(0, 0.28, 1)); t.nails([(s * 0.72, y, z + 0.0165) for s in (-1, 1)], (0, 0.28, 1), 0.01, "#6b6d6c")
    t.box(-0.9, 0.9, 0.3, 0.457, -0.24, 0.29); t.hull([(s * 0.9, y, z) for s in (-1, 1) for y, z in ((0.45, -0.24), (0.45, -0.17), (0.83, -0.33), (0.83, -0.26))], "wood"); t.box(-0.76, -0.68, 0, 0.32, -0.28, 0.27, "metal"); t.box(0.68, 0.76, 0, 0.32, -0.28, 0.27, "metal")


@thing("bench_stone")
def bench_stone(t):
    t.foot = 0.15
    for x in (-0.55, 0.55):
        t.add(bx(x - 0.12, x + 0.12, -0.1, 0.35, -0.17, 0.17, "#c9bda8", 0.016), "stone_wall"); t.box(x - 0.12, x + 0.12, -0.1, 0.35, -0.17, 0.17, "stone")
    g = fine(bx(-0.8, 0.8, 0.34, 0.45, -0.23, 0.23, "#d9cebb", 0.018), 0.2); m = g.p[:, 1] > 0.42; g.p[m, 1] -= 0.008 * np.exp(-((np.abs(g.p[m, 0]) - 0.35) / 0.2) ** 2); t.add(g, "flag"); t.box(-0.8, 0.8, 0.34, 0.448, -0.23, 0.23, "stone")


@thing("bench_wood")
def bench_wood(t):
    h = t.h
    for i, z in enumerate((-0.077, 0.077)):
        t.stick((-0.8, 0.432, z), (0.8 - 0.012 * i, 0.432, z), 0.148, 0.036, "planks", "#d6c8b2", 0.008, "#e9dcc4", tone=0.08)
    for x in (-0.58, 0.58):
        t.stick((x, 0.395, -0.14), (x, 0.395, 0.14), 0.06, 0.04, "timber", GREY)
        for s in (-1, 1):
            t.stick((x + 0.0, 0.0, s * 0.15), (x, 0.4, s * 0.085), 0.055, 0.045, "timber", GREY, 0.006)
        t.stick((x, 0.16, -0.12), (x, 0.16, 0.12), 0.05, 0.022, "timber", GREY)
    t.stick((-0.58, 0.18, 0), (0.58, 0.18, 0), 0.03, 0.05, "timber", GREY); t.box(-0.8, 0.8, 0.38, 0.45, -0.15, 0.15); t.box(-0.62, -0.54, 0, 0.4, -0.13, 0.13); t.box(0.54, 0.62, 0, 0.4, -0.13, 0.13)


@thing("table_cafe")
def table_cafe(t):
    c = "#22302c"; t.add(lathe([(0.0, 0.69), (0.05, 0.69), (0.045, 0.66), (0.022, 0.62), (0.02, 0.45), (0.034, 0.405), (0.02, 0.36), (0.022, 0.2), (0.04, 0.14), (0, 0.11)][::-1], 8, colour(c)), "metal", gloss=0.35)
    for i in range(3):
        a = TAU * i / 3 + 0.5; d = V(math.sin(a), 0, math.cos(a)); t.tube(smoothline([d * 0.02 + V(0, 0.2, 0), d * 0.1 + V(0, 0.17, 0), d * 0.2 + V(0, 0.05, 0), d * 0.27 + V(0, 0.012, 0)], 3), 0.0145, "metal", c, 5); t.add(ball(0.02, colour(c), sides=7, rings=4, at=d * 0.27 + V(0, 0.012, 0), squash=(1, 0.6, 1)), "metal"); t.stick(V(0, 0.695, 0), d * 0.27 + V(0, 0.7, 0), 0.025, 0.012, "metal", c, 0.002, tone=0)
    t.add(lathe([(0, 0.71), (0.33, 0.71), (0.35, 0.722), (0.338, 0.74), (0, 0.74)], 22, colour("#efe9df")), "plaster", gloss=0.6); t.add(lathe([(0.351, 0.713), (0.3545, 0.716), (0.3515, 0.735), (0.338, 0.7405)], 22, colour(BRASS)), "metal", gloss=0.6)
    t.drum(0.35, 0.69, 0.74, "stone", sides=8); t.drum(0.06, 0, 0.7, "metal", sides=5)


@thing("table_wood")
def table_wood(t):
    h = t.h
    for i in range(5):
        z = -0.32 + 0.16 * i; t.stick((-0.8 + h.u(0, 0.015), 0.722, z), (0.8 - h.u(0, 0.015), 0.722, z), 0.155, 0.036, "planks", "#dccdb6" if i != 3 else "#f0dcb6", 0.007, "#e9dcc4", tone=0.08); t.nails([(s * 0.6, 0.7405, z + q) for s in (-1, 1) for q in (-0.04, 0.04)], (0, 1, 0), 0.006)
    for x in (-0.6, 0.6):
        t.stick((x, 0.68, -0.36), (x, 0.68, 0.36), 0.07, 0.05, "timber", GREY, 0.006)
        for s in (-1, 1):
            t.stick((x, 0.0, s * 0.33), (x, 0.69, -s * 0.2), 0.075, 0.045, "timber", h.tone(colour(GREY), 0.08), 0.006, up=(1, 0, 0))
    t.stick((-0.6, 0.35, 0), (0.6, 0.35, 0), 0.045, 0.08, "timber", GREY, 0.006)
    a, b = V(0.6, 0.0, 0.33), V(0.6, 0.69, -0.2); q = lambda k: a + (b - a) * k + V(0.05, 0, 0); t.stick(q(0.02), q(0.42), 0.05, 0.03, "timber", "#efd2a2", 0.004, up=(1, 0, 0))      # this leg broke once
    for k in (0.1, 0.33):
        for j in range(4):
            m = a + (b - a) * (k + 0.018 * j) + V(0.024, 0, 0); t.add(torus(0.052, 0.0065, colour("#cbb48c"), n=12, k=5, at=m, M=frame_of(a, b).T @ RX(math.pi / 2)), "rope")
    t.box(-0.8, 0.8, 0.68, 0.74, -0.4, 0.4); t.box(-0.64, -0.56, 0, 0.7, -0.33, 0.33); t.box(0.56, 0.64, 0, 0.7, -0.33, 0.33)


@thing("chair_bistro")
def chair_bistro(t):
    c = "#1f2b29"; h = t.h
    for s in (-1, 1):
        x = s * 0.185; t.stick((x, 0.0, 0.2), (x, 0.86, -0.215), 0.022, 0.012, "metal", c, 0.002, up=(1, 0, 0), tone=0); x = s * 0.168; t.stick((x, 0.0, -0.2), (x, 0.44, 0.17), 0.022, 0.012, "metal", c, 0.002, up=(1, 0, 0), tone=0); t.stick((x + s * 0.004, 0.43, -0.16), (x + s * 0.004, 0.43, 0.19), 0.012, 0.022, "metal", c, 0.002, tone=0); t.rod((s * 0.16, 0.225, -0.012), (s * 0.196, 0.225, -0.012), 0.012, "metal", c, 7)
    t.rod((-0.185, 0.08, 0.161), (0.185, 0.08, 0.161), 0.007, "metal", c, 6); t.rod((-0.168, 0.08, -0.133), (0.168, 0.08, -0.133), 0.007, "metal", c, 6)
    for i in range(6):
        z = -0.15 + 0.066 * i; t.stick((-0.205, 0.449 - (0.004 if i in (2, 3) else 0), z), (0.205, 0.449 - (0.004 if i in (2, 3) else 0), z), 0.05, 0.015, "painted", "#f4eee2", 0.005, "#b89f78")
    for y, z in ((0.69, -0.126), (0.79, -0.172)):
        t.stick((-0.205, y, z), (0.205, y, z), 0.07, 0.015, "painted", "#f4eee2", 0.005, "#b89f78", up=(0, 0.43, 1))
    t.box(-0.2, 0.2, 0.4, 0.455, -0.18, 0.2); t.hull([(s * 0.2, y, z) for s in (-1, 1) for y, z in ((0.45, -0.18), (0.45, -0.14), (0.85, -0.22), (0.85, -0.17))], "wood"); t.box(-0.19, 0.19, 0, 0.4, -0.12, 0.12)


@thing("chair_wood")
def chair_wood(t):
    c, w = "#f3ede0", "#b89f78"; leg = [(0, 0), (0.011, 0), (0.014, 0.04), (0.019, 0.16), (0.013, 0.19), (0.02, 0.23), (0.022, 0.38), (0.016, 0.44)]
    for x, z, b in ((-0.16, 0.16, 0), (0.16, 0.16, 1), (-0.15, -0.16, 2), (0.15, -0.16, 3)):
        g = lathe(leg, 6, colour(c), crease=60); t.add(aim(g, (x * 1.18, 0.0, z * 1.18), (x, 0.44, z)), "painted" if b != 1 else "timber")
    t.rod((-0.175, 0.2, 0.02), (0.175, 0.2, 0.02), 0.009, "painted", c, 6); t.rod((-0.178, 0.16, 0.175), (-0.17, 0.16, -0.175), 0.009, "painted", c, 6); t.rod((0.178, 0.16, 0.175), (0.17, 0.16, -0.175), 0.009, "painted", c, 6)
    o = [(-0.2, 0.2), (-0.17, 0.215), (0.17, 0.215), (0.2, 0.2), (0.205, 0.0), (0.185, -0.19), (0.16, -0.205), (-0.16, -0.205), (-0.185, -0.19), (-0.205, 0.0)]; g = fine(extrude(o, 0.032, RX(math.pi / 2) , (0, 0.45, 0), colour(c), 0.009), 0.16); q = g.p[:, 1] > 0.44; g.p[q, 1] -= 0.01 * np.exp(-((g.p[q, 0] / 0.12) ** 2 + ((g.p[q, 2] + 0.02) / 0.12) ** 2)); t.add(g, "painted")
    for s in (-1, 1):
        t.rod((s * 0.165, 0.44, -0.175), (s * 0.175, 0.86, -0.235), 0.014, "painted", c, 7, 0.011)
    for i in range(4):
        x = -0.1 + 0.0667 * i; t.rod((x, 0.445, -0.18), (x * 1.08, 0.82, -0.238), 0.0075, "painted", c, 6)
    P = smoothline([(-0.2, 0.83, -0.215), (-0.1, 0.845, -0.238), (0.1, 0.845, -0.238), (0.2, 0.83, -0.215)], 2); t.add(sweep(P, box_profile(0.02, 0.09, 0.007), colour(c), up=(0, 1, 0), carry=False), "painted", along=(1, 0, 0))
    t.box(-0.2, 0.2, 0.4, 0.455, -0.2, 0.21); t.hull([(s * 0.19, y, z) for s in (-1, 1) for y, z in ((0.45, -0.2), (0.45, -0.16), (0.885, -0.255), (0.885, -0.215))], "wood"); t.box(-0.17, 0.17, 0, 0.41, -0.17, 0.17)


@thing("chair_wicker")
def chair_wicker(t):
    h = t.h; c = colour(CANE); n = 16; a = np.linspace(-2.35, 2.35, n + 1)    # the shell: from one arm round the back to the other
    top = lambda q: 0.58 + 0.24 * float(smooth(-0.15, 0.75, math.cos(q)))
    P = np.array([[(math.sin(q) * (0.24 + 0.055 * v), 0.36 + (top(q) - 0.36) * v, 0.03 - math.cos(q) * (0.23 + 0.06 * v)) for v in np.linspace(0, 1, 5)] for q in a]); weave = lambda P: (0.82 + 0.18 * ((np.arange(P.shape[0])[:, None] + np.arange(P.shape[1])[None]) % 2))[..., None]
    g = sheet(P, c * weave(P)); t.add(g, "thatch", both=True, along=(1, 0, 0)); rim_ = np.array([P[i, -1] for i in range(n + 1)]); t.tube(rim_, 0.017, "rope", "#e2b878", 4); t.tube(P[:, 0], 0.012, "rope", "#d6ab6c", 3)
    for i in range(0, n + 1, 2):
        t.tube(P[i] * (1.012, 1, 1.012), 0.0055, "timber", "#d9ad6b", 3, cap=False)
    t.add(lathe([(0, 0.35), (0.25, 0.35), (0.27, 0.365), (0.265, 0.385), (0, 0.39)], 18, c).at(0, 0, 0.03), "thatch"); t.tube(arc((0, 0.372, 0.03), 0.268, 0, TAU, 14, (1, 0, 0), (0, 0, 1)), 0.014, "rope", "#e2b878", 4, cap=False)
    g = lathe([(0, 0.385), (0.2, 0.385), (0.225, 0.4), (0.215, 0.425), (0.14, 0.438), (0, 0.436)], 16, colour(CREAM), crease=60).at(0, 0, 0.04); t.add(g, "cloth")
    for x, z in ((-0.17, 0.2), (0.17, 0.2), (-0.17, -0.15), (0.17, -0.15)):
        t.rod((x * 1.2, 0, z * 1.15), (x, 0.36, z), 0.015, "timber", "#cfa064", 7)
        t.add(torus(0.018, 0.006, colour("#e9cf9b"), n=5, k=3, at=(x * 1.02, 0.31, z * 1.02)), "rope")
    t.tube(arc((0, 0.12, 0.025), 0.235, 0, TAU, 12, (1, 0, 0), (0, 0, 1)), 0.0095, "timber", "#cfa064", 3, cap=False)
    t.drum(0.25, 0.0, 0.42, "wood", sides=8, z=0.03); t.box(-0.3, 0.3, 0.42, 0.82, -0.28, -0.2); t.box(-0.31, -0.24, 0.42, 0.62, -0.2, 0.2); t.box(0.24, 0.31, 0.42, 0.62, -0.2, 0.2)


@thing("stool")
def stool(t):
    g = fine(lathe([(0, 0.415), (0.15, 0.415), (0.165, 0.422), (0.17, 0.436), (0.16, 0.448), (0.12, 0.45), (0, 0.45)], 16, colour(OAK)), 0.08); t.add(g, "timber", along=(1, 0, 0.3))
    for i in range(3):
        a = TAU * i / 3 + 0.4; d = V(math.sin(a), 0, math.cos(a)); t.rod(d * 0.175, d * 0.1 + V(0, 0.425, 0), 0.013, "timber", WARM if i else "#e8cfa0", 7, 0.017); b = a + TAU / 3; e = V(math.sin(b), 0, math.cos(b)); y = 0.14 + 0.03 * i; k = 0.175 - 0.075 * y / 0.425; t.rod(d * k + V(0, y, 0), e * k + V(0, y, 0), 0.008, "timber", WARM, 6)
    t.drum(0.16, 0, 0.45, "wood", sides=8)


@thing("stool_bar")
def stool_bar(t):
    c = "#2a2f31"
    for i in range(4):
        a = TAU * i / 4 + math.pi / 4; d = V(math.sin(a), 0, math.cos(a)); t.tube(smoothline([d * 0.19 + V(0, 0.0, 0), d * 0.15 + V(0, 0.35, 0), d * 0.105 + V(0, 0.69, 0)], 3), 0.011, "metal", c, 6); t.add(lathe([(0, 0), (0.017, 0), (0.015, 0.02), (0, 0.022)], 7, colour(TAR)).at(*(d * 0.19)), "metal")
    t.add(torus(0.165, 0.009, colour("#8b8f8e"), n=20, k=6, at=(0, 0.25, 0)), "metal", gloss=0.5); t.add(lathe([(0, 0.67), (0.13, 0.67), (0.16, 0.685), (0.165, 0.69), (0.155, 0.7)], 16, colour(c)), "metal"); t.add(lathe([(0.15, 0.69), (0.178, 0.7), (0.184, 0.722), (0.17, 0.742), (0.1, 0.752), (0.02, 0.747), (0, 0.744)], 18, colour("#efe8dc"), crease=60), "cloth", gloss=0.35); t.add(torus(0.172, 0.004, colour(BRASS), n=20, k=4, at=(0, 0.703, 0)), "metal", gloss=0.6); t.drum(0.17, 0, 0.75, "metal", sides=6)


def parasol(t, col=None):
    t.foot = 0.1; n = 8; R, y0, y1, top = 1.35, 2.12, 2.18, 2.48; h = t.h
    for i in range(n):
        a0, a1 = TAU * i / n, TAU * (i + 1) / n; c = colour("#f6f1e6") if col is None else colour(CREAM if i % 2 else col)
        def f(u, v):
            a = a0 + (a1 - a0) * u; w = math.sin(math.pi * u); r = R * v * (1 - 0.055 * w * v); return (math.sin(a) * r, top - (top - y0) * v ** 1.25 - 0.03 * w * v, math.cos(a) * r)
        t.add(grid(f, 4, 5, c, lambda u, v: 0.06 * v), "cloth", both=True)
        def flap(u, v):
            q = V(*f(u, 1.0)); return q + V(0, -0.13 * v - 0.02 * math.sin(math.pi * u) * v, 0) + unit(q * (1, 0, 1)) * 0.012 * v
        t.add(grid(flap, 4, 1, c * 0.96, lambda u, v: 0.06 + 0.3 * v), "cloth", both=True)
        d = V(math.sin(a0), 0, math.cos(a0)); t.tube([d * 0.03 + V(0, top - 0.03, 0), d * R * 0.5 + V(0, top - (top - y0) * 0.42 - 0.02, 0), d * R * 0.985 + V(0, y0 - 0.012, 0)], 0.007, "timber", "#dcb988", 4); t.rod(d * 0.04 + V(0, 1.86, 0), d * R * 0.52 + V(0, top - (top - y0) * 0.44 - 0.03, 0), 0.007, "timber", "#dcb988", 4)
    t.rod((0, 0.0, 0), (0, top + 0.02, 0), 0.021, "timber", "#dcb988", 9); t.add(lathe([(0.021, 1.82), (0.04, 1.83), (0.04, 1.9), (0.021, 1.91)], 10, colour("#c9a87a")), "timber"); t.add(lathe([(0.03, top + 0.0), (0.05, top + 0.015), (0.018, top + 0.05), (0.024, top + 0.065), (0, top + 0.08)], 9, colour("#dcb988")), "timber")
    t.add(lathe([(0, 0), (0.235, 0), (0.25, 0.012), (0.245, 0.06), (0.21, 0.085), (0.05, 0.1), (0.04, 0.16), (0.022, 0.165)], 18, colour("#bdb5a6")), "concrete")
    k = np.arange(8) / 8 * TAU; t.hull(np.concatenate([[(0, top + 0.02, 0)], np.stack([np.sin(k) * R, np.full(8, y0), np.cos(k) * R], 1), np.stack([np.sin(k) * R, np.full(8, y0 - 0.06), np.cos(k) * R], 1)]), "cloth", BOUNCE); t.drum(0.05, 0, y0, "wood", sides=5); t.drum(0.23, 0, 0.09, "stone", sides=6)


thing(parasol_open=dict(), parasol_open_coral=dict(col=CORAL), parasol_open_sea=dict(col=SEA))(parasol)


@thing("parasol_shut")
def parasol_shut(t):
    t.foot = 0.1; n = 8
    def f(u, v):
        a = u * TAU; r = (0.045 + 0.085 * v ** 0.8) * (0.72 + 0.28 * abs(math.cos(a * 4))) * (0.62 if 0.5 < v < 0.6 else 1); return (math.sin(a) * r, 2.5 - 1.32 * v, math.cos(a) * r)
    t.add(grid(f, 32, 11, "#f6f1e6", lambda u, v: 0.03), "cloth", both=True); t.add(torus(0.082, 0.008, colour("#cbb48c"), n=12, k=5, at=(0, 1.77, 0)), "rope"); t.rod((0, 0, 0), (0, 2.52, 0), 0.021, "timber", "#dcb988", 9); t.add(lathe([(0.03, 2.5), (0.05, 2.515), (0.018, 2.55), (0.024, 2.565), (0, 2.58)], 9, colour("#dcb988")), "timber"); t.add(lathe([(0, 0), (0.235, 0), (0.25, 0.012), (0.245, 0.06), (0.21, 0.085), (0.05, 0.1), (0.04, 0.16), (0.022, 0.165)], 18, colour("#bdb5a6")), "concrete"); t.drum(0.07, 0, 2.5, "wood", sides=5); t.drum(0.23, 0, 0.09, "stone", sides=6)


def chalk(t, lines, at, F, w=0.006, col="#e9e6da"):
    """Strokes on a board: lines of (x, y) in its plane, `at` its middle, F its axes (columns: across, up, out)."""
    g = []
    for L in lines:
        P = np.array([np.asarray(at) + F @ V(x, y, 0.0016) for x, y in L]); d = np.gradient(P, axis=0) if len(P) > 1 else np.zeros_like(P); s = unit(np.cross(F[:, 2], d)); k = w * (1 + 0.35 * vnoise(P * 40 + 1.7, 3))[:, None] / 2; g.append(Geo(np.concatenate([P - s * k, P + s * k]), [(i, i + 1, i + 1 + len(P)) for i in range(len(P) - 1)] + [(i, i + 1 + len(P), i + len(P)) for i in range(len(P) - 1)], F[:, 2], colour(col)))
    t.add(join(g), "plaster", raw=True, cast=False)


@thing("blackboard")
def blackboard(t):
    tip = math.atan2(0.24, 0.95); t.foot = 0.12
    fish = [[(-0.14 + 0.24 * k, 0.0 + 0.062 * math.sin(math.pi * k)) for k in np.linspace(0, 1, 13)], [(-0.14 + 0.24 * k, -0.062 * math.sin(math.pi * k)) for k in np.linspace(0, 1, 13)], [(0.1, 0.0), (0.17, 0.05), (0.155, 0.0), (0.17, -0.05), (0.1, 0.0)], [(-0.1, 0.012), (-0.092, 0.02), (-0.084, 0.012), (-0.092, 0.004), (-0.1, 0.012)], [(-0.055, 0.035), (-0.045, 0.0), (-0.055, -0.035)]]
    cup = [[(-0.09, 0.05), (-0.075, -0.05), (-0.05, -0.07), (0.03, -0.07), (0.055, -0.05), (0.07, 0.05), (-0.09, 0.05)], [(0.065, 0.03), (0.11, 0.03), (0.105, -0.02), (0.06, -0.03)], [(-0.12, -0.085), (0.1, -0.085)], [(-0.04, 0.08), (-0.055, 0.105), (-0.035, 0.13), (-0.05, 0.155)], [(0.01, 0.08), (-0.005, 0.105), (0.015, 0.13), (0.0, 0.155)]]
    words = lambda y0, k: [[(-0.17 + 0.34 * a, y0 - 0.055 * i + 0.009 * math.sin(a * 40 + i * 2) * (1 if a < 0.62 or a > 0.75 else 0)) for a in np.linspace(0, 0.6 if i % 2 else 0.68, 26)] for i in range(k)] + [[(0.11, y0 - 0.055 * i + 0.01), (0.12, y0 - 0.055 * i - 0.01), (0.135, y0 - 0.055 * i + 0.01), (0.15, y0 - 0.055 * i - 0.01)] for i in range(k)]
    for s in (1, -1):
        R = RX(-s * tip) if s > 0 else RY(math.pi) @ RX(-tip); up = R @ UP; out = R @ V(0, 0, 1); F = np.stack([R @ V(1, 0, 0), up, out], 1); foot = V(0, 0.0, s * 0.25)
        P = lambda x, y, z=0.0: foot + F @ V(x, y, z)
        for x in (-0.285, 0.285):
            t.stick(P(x, 0.0), P(x, 0.985), 0.05, 0.024, "timber", "#e2b98a", 0.005, up=out)
        for y in (0.14, 0.955):
            t.stick(P(-0.262, y), P(0.262, y), 0.05, 0.022, "timber", "#e2b98a", 0.005, up=out)
        g = block((0.262, 0.385, 0.005), F.T, P(0, 0.545, 0), colour("#26302d"), 0.001); t.add(g, "plaster", raw=True)
        chalk(t, [[(x, y + 0.2) for x, y in L] for L in (fish if s > 0 else cup)], P(0, 0.545, 0.0055), F, 0.008, "#f0c65a" if s > 0 else "#f2efe6"); chalk(t, [[(x * 1.1, y) for x, y in L] for L in words(0.04, 5)], P(0, 0.545, 0.0055), F, 0.006); chalk(t, [[(-0.2, 0.105), (0.2, 0.11)]], P(0, 0.545, 0.0055), F, 0.005, "#e88a7a")
    t.tube(sag((0.27, 0.3, 0.17), (0.27, 0.3, -0.17), 0.05, 6), 0.004, "rope", "#d8c49a", 4); t.hull([(s * 0.31, y, z) for s in (-1, 1) for y, z in ((0, -0.26), (0, 0.26), (0.97, 0.025), (0.97, -0.025))], "wood")


@thing("fountain")
def fountain(t):
    n, R, w, H = 8, 1.7, 0.34, 0.5; t.foot = 0.2; h = t.h; q = lambda r, i: (math.sin(TAU * (i + 0.5) / n) * r, math.cos(TAU * (i + 0.5) / n) * r); k = 1 / math.cos(math.pi / n) * 0.96
    for i in range(n):               # the rim, stone by stone
        ring = lambda ro, ri, y: [(*q(ro * k, i), ), (*q(ro * k, i + 1), ), (*q(ri * k, i + 1), ), (*q(ri * k, i), )]; L = lambda ro, ri, y: [(x, y, z) for x, z in ring(ro, ri, y)]; c = h.tone(colour("#d9cdb8"), 0.05)
        body = loft([L(R - 0.06, R - w + 0.05, -0.15), L(R - 0.06, R - w + 0.05, 0.05), L(R - 0.1, R - w + 0.05, 0.09), L(R - 0.1, R - w + 0.05, H - 0.12), L(R - 0.05, R - w + 0.05, H - 0.09)], c * 0.94, True, 25); t.add(body, "flag")
        a0, a1 = np.array(q(R * k, i)), np.array(q(R * k, i + 1)); e = (a1 - a0) / np.linalg.norm(a1 - a0) * 0.004
        top = loft([L(R, R - w, H - 0.09), L(R, R - w, H - 0.02), L(R - 0.02, R - w + 0.02, H)], c, True, 25); t.add(fine(top, 0.3), "flag", gloss=0.1); t.add(Geo(L(R - 0.02, R - w + 0.02, H), [(0, 1, 2), (0, 2, 3)], (0, 1, 0), c), "flag", gloss=0.12)
        m = [(x, y, z) for ro, ri in ((R, R - w),) for y in (-0.1, H) for x, z in ring(ro, ri, y)]; t.hull(m, "stone")
        # tiles on its outside
        A, B = np.array(q((R - 0.098) * k, i)), np.array(q((R - 0.098) * k, i + 1)); u = (B - A) / np.linalg.norm(B - A); A, B = A + u * 0.09, B - u * 0.09; nn = unit(V(A[0] + B[0], 0, A[1] + B[1])) * 0.004
        t.add(kit.quad((A[0] + nn[0], 0.13, A[1] + nn[2]), (B[0] + nn[0], 0.13, B[1] + nn[2]), (B[0] + nn[0], H - 0.14, B[1] + nn[2]), (A[0] + nn[0], H - 0.14, A[1] + nn[2])), "azulejo", "#ffffff", gloss=0.5)
    o = [q((R - w + 0.04) * k, i) for i in range(n)]; t.add(Geo([(x, 0.1, z) for x, z in o], fan([(x, z, 0) for x, z in o]), (0, 1, 0), colour("#6fa8a4")), "azulejo", gloss=0.4, raw=True); t.add(lathe([(R - w + 0.02, 0.1), (R - w + 0.02, 0.44)], n, colour("#a9c9c4"), a0=TAU * 0.5 / n, a1=TAU + TAU * 0.5 / n).xf(np.diag([k, 1, k])), "azulejo", both=True, gloss=0.4)
    o = [q((R - w + 0.05) * k, i) for i in range(n)]; t.add(fine(Geo([(x, 0.39, z) for x, z in o], fan([(x, z, 0) for x, z in o]), (0, 1, 0), colour("#7fc4c4")), 0.4), "plaster", raw=True, mat="glass", gloss=1.0, cast=False)
    # the column, the bowl, the wave
    col = lathe([(0, 0.08), (0.42, 0.08), (0.42, 0.2), (0.36, 0.24), (0.3, 0.26), (0.2, 0.42), (0.17, 0.62), (0.19, 0.8), (0.24, 0.9), (0.22, 0.95), (0.34, 1.06), (0.56, 1.17), (0.63, 1.24), (0.645, 1.275), (0.62, 1.29), (0.57, 1.25), (0.3, 1.17), (0, 1.16)], 20, colour("#ddd2be"), crease=40); d = (np.abs(col.p[:, 1] - 0.55) < 0.4) & (np.hypot(col.p[:, 0], col.p[:, 2]) < 0.4); col.c *= (1 + 0.1 * vnoise(col.p * 4, 3))[:, None]; damp = smooth(1.3, 0.3, col.p[:, 1])[:, None] * 0.35; col.c += (colour("#8d9a78") - col.c) * damp; t.add(col, "flag", gloss=0.15)
    t.add(lathe([(0, 1.235), (0.55, 1.235)], 20, colour("#7fc4c4")), "plaster", raw=True, mat="glass", gloss=1.0, cast=False)
    # a wave in stone, just before it breaks: what the town lives by
    back = smoothline([(-0.34, 0.0), (-0.27, 0.05), (-0.17, 0.2), (-0.05, 0.4), (0.09, 0.525), (0.25, 0.54), (0.36, 0.45), (0.395, 0.33)], 4); hollow = smoothline([(0.355, 0.315), (0.31, 0.39), (0.22, 0.415), (0.125, 0.36), (0.085, 0.25), (0.115, 0.13), (0.2, 0.05), (0.3, 0.0)], 4)
    g = extrude([(p[0] * 0.92, p[1]) for p in [*back, *hollow]], 0.2, None, (0, 1.385, -0.1), colour("#e6dcc9"), 0.012); g = fine(g, 0.24); k = smooth(-0.12, 0.42, g.p[:, 1] - 1.385); g.p[:, 2] *= 1.25 - 0.55 * k; g.xf(RY(-0.5)); t.add(g, "flag", gloss=0.12)
    t.add(lathe([(0.3, 1.16), (0.24, 1.24), (0.2, 1.3), (0.22, 1.36), (0, 1.4)], 14, colour("#ddd2be")), "flag")
    for i in range(6):                # the water that falls over
        a = TAU * i / 6 + 0.3; d = V(math.sin(a), 0, math.cos(a)); P = np.array([[d * (0.63 + 0.15 * s ** 0.6) + V(0, 1.285 - 0.89 * s * s, 0) + np.cross(UP, d) * (0.05 - 0.025 * s) * k for k in (-1, 0, 1)] for s in np.linspace(0, 1, 6)]); t.add(sheet(P, colour("#dff0ee")), "plaster", raw=True, mat="glass", gloss=1.0, both=True, cast=False)
    t.drum(0.4, 0.05, 0.24, "stone"); t.drum(0.2, 0.2, 1.1, "stone", sides=6); t.drum(0.62, 1.05, 1.28, "stone", sides=8); t.box(-0.33, 0.4, 1.28, 2.0, -0.17, 0.17, "stone")


@thing("fountain_wall")
def fountain_wall(t):
    t.foot = 0.2; t.add(bx(-0.52, 0.52, 0.0, 1.45, 0, 0.07, "#dacfba", 0.014), "flag"); top = [(-0.56, 0)] + [(0.56 * math.cos(a), 0.0 + 0.24 * math.sin(a)) for a in np.linspace(math.pi, 0, 15)] + [(0.56, 0)]
    t.add(extrude(top[1:-1], 0.09, None, (0, 1.44, 0), colour("#e2d7c3"), 0.014, both=False), "flag"); t.add(kit.quad((-0.42, 0.62, 0.0735), (0.42, 0.62, 0.0735), (0.42, 1.38, 0.0735), (-0.42, 1.38, 0.0735)), "azulejo", "#ffffff", gloss=0.5); t.add(rim("tall", 0.84, 0.76, [(0.03, 0.07), (0.03, 0.085), (0.0, 0.085), (0.0, 0.07)], "#e2d7c3").at(0, 0.62, 0), "flag")
    def basin(k, y, d):
        return [(x, y, z) for x, z in [(-0.6 + k, 0.05)] + [(math.cos(a) * (0.6 - k), 0.05 + math.sin(a) * (d - k)) for a in np.linspace(math.pi, 0, 13)] + [(0.6 - k, 0.05)]][::-1]
    t.add(loft([basin(0.12, 0.0, 0.52), basin(0.1, 0.32, 0.52), basin(0.0, 0.46, 0.55), basin(0.0, 0.59, 0.55), basin(0.012, 0.6, 0.55), basin(0.085, 0.6, 0.55), basin(0.1, 0.585, 0.55), basin(0.13, 0.36, 0.55)][::1], "#d8ccb7", False, 30), "flag", gloss=0.1, both=True); q = basin(0.1, 0.52, 0.55); t.add(Geo(q, fan([(x, z, 0) for x, y, z in q]), (0, 1, 0), colour("#7fc4c4")), "plaster", raw=True, mat="glass", gloss=1.0, cast=False); q = basin(0.13, 0.37, 0.55); t.add(Geo(q, fan([(x, z, 0) for x, y, z in q]), (0, 1, 0), colour("#7d9d92")), "azulejo", raw=True)
    # the fish: head out of the wall, mouth round
    c = colour("#7f8f6f"); y = 1.02; g = aim(lathe([(0.17, 0.0), (0.165, 0.05), (0.13, 0.12), (0.075, 0.18), (0.062, 0.2), (0.07, 0.215), (0.055, 0.225), (0.04, 0.2)], 12, colour(BRONZE), crease=60, squash=(0.8, 1.15)), (0, y, 0.07), (0, y - 0.05, 1.0)); t.add(g, "metal", gloss=0.4)
    for s in (-1, 1):
        t.add(ball(0.028, colour("#c9b27a"), sides=9, rings=6, at=(s * 0.088, y + 0.07, 0.15)), "metal", gloss=0.6); t.add(ball(0.013, colour(TAR), sides=7, rings=4, at=(s * 0.103, y + 0.074, 0.17)), "metal", gloss=0.8); t.add([blade((s * 0.12, y - 0.02 + 0.045 * i, 0.09), (s * 1.0, 0.25 * (i - 0.6), 0.25), 0.13 - 0.02 * i, 0.05, BRONZE, 0.1, 0.3, 2, shape=(0.6, 1, 0.2)) for i in range(3)], "metal", both=True, gloss=0.4)
    for i in range(4):
        t.add(blade((0, y + 0.15 - 0.005 * i, 0.08 + 0.018 * i), (0, 1, -0.15), 0.09 - 0.012 * i, 0.05, BRONZE, -0.1, 0.2, 2, shape=(0.8, 1, 0.1)), "metal", both=True, gloss=0.4)
    t.tube(np.array([(0, y - 0.02 - 0.46 * s * s, 0.285 + 0.13 * s) for s in np.linspace(0, 1, 7)]), 0.011, "plaster", "#e6f4f2", 6, raw=True, mat="glass", gloss=1.0, cast=False)
    for x, w_, k in ((0.02, 0.07, 0.6), (-0.05, 0.04, 0.4)):       # where it has always run
        t.add(fine(kit.quad((x - w_, 0.6, 0.0745), (x + w_, 0.6, 0.0745), (x + w_ * 0.4, 0.95, 0.0745), (x - w_ * 0.4, 0.95, 0.0745)), 0.12), "moss", "#8a9a6a")
    t.box(-0.56, 0.56, 0, 1.45, 0, 0.09, "stone"); t.hull([(x, y_, z) for y_, k in ((0, 0.1), (0.46, 0), (0.6, 0)) for x, _, z in basin(k, y_, 0.55)[::2] + [(-0.6 + k, 0, 0.0), (0.6 - k, 0, 0.0)]], "stone")


@thing("water_pump")
def water_pump(t):
    c = "#3c5a4c"; t.foot = 0.15; t.add(lathe([(0, 0), (0.15, 0), (0.15, 0.025), (0.085, 0.05), (0.075, 0.1), (0.07, 0.7), (0.095, 0.73), (0.095, 0.76), (0.075, 0.78), (0.075, 1.02), (0.1, 1.04), (0.1, 1.07), (0.05, 1.13), (0.03, 1.2), (0.045, 1.23), (0, 1.27)], 12, colour(c), crease=30), "metal", gloss=0.3)
    for i in range(6):
        a = TAU * i / 6; t.rod((math.sin(a) * 0.12, 0.02, math.cos(a) * 0.12), (math.sin(a) * 0.12, 0.04, math.cos(a) * 0.12), 0.012, "metal", "#55584f", 6)
    t.tube(smoothline([(0, 0.86, 0.05), (0, 0.88, 0.17), (0, 0.84, 0.26), (0, 0.74, 0.28)], 4), 0.032, "metal", c, 9, gloss=0.3); t.add(torus(0.036, 0.008, colour(c), n=12, k=5, at=(0, 0.75, 0.28)), "metal")
    t.tube(smoothline([(0.03, 1.12, 0.03), (0.035, 1.16, -0.08), (0.035, 1.02, -0.26), (0.035, 0.7, -0.36), (0.035, 0.55, -0.42)], 4), np.concatenate([np.linspace(0.016, 0.012, 13), [0.013, 0.015, 0.016, 0.014]]), "metal", c, 7, gloss=0.3); t.rod((-0.03, 1.12, 0.02), (0.06, 1.12, 0.02), 0.014, "metal", "#6d6f66", 7)
    g = fine(bx(-0.2, 0.2, -0.05, 0.12, 0.12, 0.46, "#b8ad98", 0.03), 0.09); p = g.p; m = p[:, 1] > 0.08; r = np.hypot(p[:, 0], p[:, 2] - 0.29); p[m, 1] -= 0.045 * np.exp(-(r[m] / 0.09) ** 2); g.c[m] = mix(g.c[m], colour("#6f7a58"), 0.6 * np.exp(-(r[m] / 0.13) ** 2)); t.add(g, "stone_wall"); t.drum(0.1, 0, 1.2, "metal", sides=6); t.box(-0.2, 0.2, 0, 0.11, 0.12, 0.46, "stone")
    with t.at(-0.02, 0.09, 0.3, yaw=0.5):
        bucket_shape(t, "#a9adaa", 0.85)


# ======================================================================
# barrels, crates, sacks
# ======================================================================
def barrel_shape(t, r, H, belly=0.13, staves=16, cut=1.0, open_=False, col="#c49a68", hoops=(0.06, 0.2, 0.8, 0.94), age=True, bottom=False):
    h = t.h; q = lambda y: r * (1 - belly) + r * belly * (1 - (2 * y / H - 1) ** 2); ys = np.linspace(0, H * cut, 5 if cut == 1 else 3)
    for i in range(staves):
        a0, a1 = TAU * i / staves, TAU * (i + 1) / staves; e = 0.012; c = h.tone(colour(col), 0.10, 0.03); P, N = [], []
        for y in ys:
            R = q(y); P.append([(math.sin(a) * (R - d), y, math.cos(a) * (R - d)) for a, d in ((a0, 0.006), (a0 + e * 2, 0), (a1 - e * 2, 0), (a1, 0.006))])
        P = np.array(P); g = sheet(P, c); m = (a0 + a1) / 2; g.n = unit(np.stack([np.sin(np.arctan2(g.p[:, 0], g.p[:, 2])), np.zeros(len(g.p)), np.cos(np.arctan2(g.p[:, 0], g.p[:, 2]))], 1)); g.n = unit(g.n * 0.55 + np.array([math.sin(m), 0, math.cos(m)]) * 0.45); g.whole = False; g.wind_up(); t.add(g, "timber", along=(0, 1, 0))
    for k in hoops:
        y = H * k
        if y > H * cut - 0.02:
            continue
        w = 0.042; R0, R1 = q(y - w / 2) + 0.003, q(y + w / 2) + 0.003; t.add(lathe([(R0, y - w / 2), (R1, y + w / 2), (R1 - 0.006, y + w / 2 + 0.001)], staves, colour("#4a4038")), "metal", gloss=0.2); t.nails([(math.sin(0.5 + k * 4) * (R0 + 0.001), y, math.cos(0.5 + k * 4) * (R0 + 0.001))], (math.sin(0.5 + k * 4), 0, math.cos(0.5 + k * 4)), 0.011, "#6d6058")
    top = H * cut; R = q(top)
    if open_:
        t.add(lathe([(R - 0.0003, top), (R - 0.022, top), (R - 0.024, top - 0.01), (q(top * 0.3) - 0.024, 0.05), (0, 0.05)], staves, colour(col) * 0.8, inside=True), "timber", along=(0, 1, 0))
    else:
        t.add(lathe([(R - 0.0003, top), (R - 0.02, top), (R - 0.024, top - 0.03)], staves, colour(col), inside=True), "timber", along=(0, 1, 0))
        if bottom:                    # the other end, for one that lies
            t.add(lathe([(q(0) - 0.004, 0), (q(0) - 0.02, 0), (q(0) - 0.022, 0.024), (0, 0.024)], staves, colour(col) * 0.92, inside=True), "timber", along=(1, 0, 0))
        n = 5; w = 2 * (R - 0.022) / n
        for i in range(n):           # the lid, five boards cut round
            x0, x1 = -(R - 0.022) + w * i + 0.002, -(R - 0.022) + w * (i + 1) - 0.002; xs = np.linspace(x0, x1, 4); zz = np.sqrt(np.maximum((R - 0.022) ** 2 - xs ** 2, 0.0)); o = [(x, z) for x, z in zip(xs, zz)] + [(x, -z) for x, z in zip(xs[::-1], zz[::-1])]; o = [p for j, p in enumerate(o) if j == 0 or abs(p[0] - o[j - 1][0]) + abs(p[1] - o[j - 1][1]) > 1e-4]
            t.add(Geo([(x, top - 0.026, z) for x, z in o], fan([(x, z, 0) for x, z in o]), (0, 1, 0), h.tone(colour(col), 0.09)), "timber", along=(0, 0, 1))


@thing("barrel")
def barrel(t):
    barrel_shape(t, 0.31, 0.92); t.add(rod((0.27, 0.46, 0.09), (0.312, 0.46, 0.104), 0.028, "#e3c79a", 9), "timber"); t.drum(0.31, 0, 0.915, "wood", sides=8)
    t.add(flat_ring(0.045, 0.006, 11, "#6b4a34", (0.1, 0.8955, -0.05), RX(-math.pi / 2)), "plaster", raw=True, cast=False)      # somebody's cup stood here


@thing("barrel_lying")
def barrel_lying(t):
    with t.at(0, 0.36, -0.475, M=RX(math.pi / 2)):
        with t.at(0, 0, 0, M=RY(0.1)):
            barrel_shape(t, 0.31, 0.95, bottom=True)
    for z in (-0.28, 0.28):
        o = [(-0.3, 0), (0.3, 0), (0.3, 0.17), (0.2, 0.15)] + [(0.305 * math.cos(a), 0.36 + 0.305 * math.sin(a)) for a in np.linspace(-0.85, -math.pi + 0.85, 9)] + [(-0.2, 0.15), (-0.3, 0.17)]; t.add(extrude(o, 0.07, None, (0, 0, z - 0.035), colour("#b99a74"), 0.006), "timber", along=(1, 0, 0))
    t.rod((0, 0.16, 0.44), (0, 0.16, 0.56), 0.017, "metal", BRASS, 9, gloss=0.6); t.tube(smoothline([(0, 0.16, 0.54), (0, 0.155, 0.585), (0, 0.12, 0.59)], 3), 0.012, "metal", BRASS, 7, gloss=0.6); t.stick((-0.035, 0.195, 0.525), (0.035, 0.195, 0.525), 0.012, 0.016, "metal", BRASS, tone=0, gloss=0.6); t.rod((0, 0.17, 0.525), (0, 0.195, 0.525), 0.008, "metal", BRASS, 6)
    k = np.arange(8) / 8 * TAU; t.hull([(math.sin(a) * 0.3, 0.35 + math.cos(a) * 0.3 * 1.02, z) for a in k + math.pi / 8 for z in (-0.47, 0.47)], "wood"); t.box(-0.3, 0.3, 0, 0.16, -0.32, 0.32)


@thing("barrel_half", barrel_flowers=dict(full=True))
def barrel_half(t, full=False):
    barrel_shape(t, 0.32, 0.86, cut=0.48, open_=True, hoops=(0.07, 0.25, 0.42)); t.drum(0.315, 0, 0.41, "wood", sides=8)
    for s in (-1, 1):
        t.tube(smoothline([(s * 0.318, 0.3, -0.07), (s * 0.36, 0.29, -0.05), (s * 0.36, 0.29, 0.05), (s * 0.318, 0.3, 0.07)], 4), 0.009, "metal", "#4a4038", 6)
    if full:
        h = t.h; t.add(lathe([(0.29, 0.36), (0, 0.385)], 14, colour(SOIL)), "forest", raw=True); geranium(t, 0.36, 0.26, 58, 9, "#e07aa0", 0.28, 0.33); tufts(t, [(h.g(0.1), 0.37, h.g(0.1)) for _ in range(6)], 0.42, 0.01, [LEAF, LEAF2, "#a3b86a"], 9, 0.6); daisies(t, [(h.g(0.13), 0.37, h.g(0.13)) for _ in range(14)], 0.034, "#f6f0e2", 0.36)


def crate_shape(t, w=0.6, H=0.32, d=0.42, col="#ead3a8", slats=3, gap=0.012, paint=False, floor=True, lay="timber", worn=None, brand=None):
    """Slats on corner posts; one slat is newer, one is cracked."""
    h = t.h; a, b = w / 2, d / 2; th = 0.012; s = (H - gap * (slats - 1)) / slats; odd = int(h.r.integers(slats))
    for x in (-1, 1):
        for z in (-1, 1):
            t.stick((x * (a - 0.026), 0.0, z * (b - 0.026)), (x * (a - 0.026), H - 0.006, z * (b - 0.026)), 0.03, 0.03, lay, col, 0.004, worn, up=(0, 0, 1))
    for i in range(slats):
        y = s * (i + 0.5) + gap * i
        for z in (-1, 1):
            t.stick((-a, y, z * (b - th / 2)), (a, y, z * (b - th / 2)), s, th, lay, np.clip(colour(col) * (1.14 if (i == odd and z > 0) else 1), 0, 1), 0.003, worn, up=(0, 0, 1), tone=0.07)
        for x in (-1, 1):
            t.stick((x * (a - th / 2), y, -b + th), (x * (a - th / 2), y, b - th), s, th, lay, col, 0.003, worn, up=(1, 0, 0), tone=0.07)
        t.nails([(x * (a - 0.026), y + q * s * 0.25, b + 0.0002) for x in (-1, 1) for q in (-1, 1)], (0, 0, 1), 0.0045); t.nails([(x * (a - 0.026), y, -b - 0.0002) for x in (-1, 1)], (0, 0, -1), 0.0045)
    if floor:
        for i in range(4):
            z = -b + th + (2 * b - 2 * th) * (i + 0.5) / 4; t.stick((-a + th, 0.014, z), (a - th, 0.014, z), (2 * b - 2 * th) / 4 - 0.008, 0.012, lay, col, 0.002, tone=0.07)
    if brand:                         # burnt into its side
        c = "#5b3a22"; y = H / 2; t.tube([(-0.09 + 0.18 * u, y - 0.012 + 0.03 * math.sin(u * math.pi * 2.0 - 0.4) + 0.012 * u, b + 0.001) for u in np.linspace(0, 1, 13)], 0.0045, "plaster", c, 3, raw=True, cap=False); t.tube(arc((0.125, y + 0.012, b + 0.001), 0.022, 0, TAU, 10), 0.004, "plaster", c, 3, raw=True, cap=False)
    t.box(-a, a, 0, H, -b, b)


@thing("crate")
def crate(t):
    crate_shape(t, brand=True)


def fruit(t, n, r, y, w, d, cols, squash=(1, 1, 1), gloss=0.35, bump=0.0, stem=None, dome=0.05):
    h = t.h; k = 0
    nx, nz = int((w - 2 * r) / (r * 1.75)) + 1, int((d - 2 * r) / (r * 1.75)) + 1
    for layer in range(2):
        for i in range(nx - layer):
            for j in range(nz - layer):
                x = (i - (nx - layer - 1) / 2) * r * 1.85 + h.g(0.004); z = (j - (nz - layer - 1) / 2) * r * 1.85 + h.g(0.004); yy = y + layer * r * 1.25 + dome * (1 - (2 * x / w) ** 2) * (1 - (2 * z / d) ** 2) + h.g(0.004)
                a_ = np.radians([-12, 40, 90]); g = _lathe(np.stack([np.cos(a_), np.sin(a_)], 1) * r * (1 + h.g(0.05)), 7 if layer else 5, h.tone(colour(h.pick(cols)), 0.07, 0.03), crease=180).xf(np.diag(squash)); g.xf(RY(h.u(0, 6)) @ RX(h.g(0.4)), (x, yy, z)); t.add(g, "plaster", gloss=gloss)
                if stem and layer:
                    t.stick((x, yy + r * 0.8, z), (x + 0.004, yy + r * 1.12, z), 0.005, 0.005, "timber", stem, 0.001, tone=0)
                k += 1
    return k


@thing(crate_oranges=dict(kind="o"), crate_lemons=dict(kind="l"), crate_greens=dict(kind="g"))
def crate_fruit(t, kind):
    crate_shape(t, col="#ead3a8" if kind != "g" else "#cfe0b8", slats=3, brand=kind == "o"); h = t.h; t.add(kit.quad((-0.28, 0.22, 0.19), (0.28, 0.22, 0.19), (0.28, 0.22, -0.19), (-0.28, 0.22, -0.19), colour("#4a3a26")), "forest", raw=True)
    if kind == "o":
        fruit(t, 40, 0.041, 0.26, 0.56, 0.38, ["#ef8a24", "#f29a2e", "#e97c1f"], gloss=0.3); t.leaves([blade((h.u(-0.2, 0.2), 0.37, h.u(-0.12, 0.12)), (h.g(1), 0.4, h.g(1)), 0.07, 0.034, LEAF, 0.4, 0.3, 2, shape=(0.3, 1, 0)) for _ in range(9)], 0.05, gloss=0.5)
    elif kind == "l":
        fruit(t, 40, 0.034, 0.265, 0.56, 0.38, ["#f4d13c", "#f0c630", "#e9d65a"], (0.95, 0.95, 1.35)); t.leaves([blade((h.u(-0.2, 0.2), 0.355, h.u(-0.12, 0.12)), (h.g(1), 0.4, h.g(1)), 0.07, 0.034, LEAF, 0.4, 0.3, 2, shape=(0.3, 1, 0)) for _ in range(9)], 0.05, gloss=0.5)
    else:                             # cabbages and leeks
        for x, z in ((-0.17, -0.07), (-0.17, 0.09), (0.0, 0.0), (-0.02, 0.13), (-0.02, -0.13)):
            c = V(x, 0.29 + h.g(0.012), z); P, D = scatter_ball(h, 15, 0.075, (1, 0.9, 1), -0.3); t.add(ball(0.066, colour("#b7cf8a"), sides=9, rings=6, at=c), "plaster"); t.leaves([blade(c + p * 0.75 - (0, 0.02, 0), unit(d * 0.5 + (0, 0.75, 0)), 0.085, 0.10, h.tone(colour(h.pick(["#8fb56a", "#a7c67c", "#7ba05c"])), 0.07), -0.3, 0.5, 3, shape=(0.6, 1.0, 1.0, 0.5)) for p, d in zip(P, D)], 0.0, gloss=0.2)
        for i in range(8):
            z = -0.15 + 0.043 * i; t.rod((0.08, 0.3, z), (0.2, 0.31, z), 0.013, "plaster", "#eef0d8", 7); t.leaves([blade((0.2, 0.31, z), (1, 0.35 + h.g(0.2), h.g(0.35)), h.u(0.12, 0.17), 0.026, "#6f9a4f", 0.9, 0.4, 3) for _ in range(3)], 0.05)


@thing("crate_bread")
def crate_bread(t):
    crate_shape(t, col="#e6cc9c"); h = t.h; t.add(grid(lambda u, v: (-0.3 + 0.6 * u, 0.25 + 0.02 * math.sin(u * 7) * math.cos(v * 5), -0.21 + 0.42 * v), 6, 5, "#f2ead8"), "cloth", both=True)
    def loaf(x, y, z, L, r, yaw, col, cuts=4, squash=0.8):
        with t.at(x, y, z, yaw=yaw):
            n = 9; s = np.linspace(0, 1, n); rr = r * np.sqrt(np.maximum(1 - (2 * s - 1) ** 4, 0.02)); P = np.stack([0 * s, 0 * s, (s - 0.5) * L], 1); g = tube(P, rr, col, 9); g.p[:, 1] *= squash; g.n = unit(g.n * (1, 1 / squash, 1)); k = smooth(-0.2, 0.9, g.n[:, 1]); g.c = mix(colour("#e2b878"), colour(col), k[:, None]) * (1 + 0.12 * vnoise(g.p * 30, 3))[:, None]; t.add(g, "plaster", uv="own", gloss=0.12)
            for i in range(cuts):
                z0 = (-0.5 + (i + 1) / (cuts + 1)) * L; yy = r * squash * 0.985; t.add(Geo([(-r * 0.55, yy * 0.86, z0 - 0.02), (-r * 0.1, yy + 0.002, z0 - 0.012), (r * 0.5, yy * 0.88, z0 + 0.024), (r * 0.05, yy + 0.003, z0 + 0.012)], [(0, 1, 3), (1, 2, 3)], (0, 1, 0), colour("#f0d9ab")), "plaster", raw=True)
    for i in range(4):
        loaf(-0.2 + 0.125 * i, 0.315 + 0.006 * (i % 2), h.g(0.008), 0.34, 0.055, h.g(0.06), "#a9662e")
    for i, (x, z) in enumerate(((-0.12, 0.06), (0.05, -0.05), (0.14, 0.08))):
        loaf(x, 0.385, z, 0.15, 0.06, h.u(0, 3), "#8f5226", 2, 0.7)
    for x in (0.235, 0.265):
        loaf(x, 0.33 if x < 0.25 else 0.37, 0.02, 0.36, 0.028, 0.08, "#b8793a", 5, 0.9)


@thing("crate_fish")
def crate_fish(t):
    crate_shape(t, col="#cfe0e6", lay="painted", slats=3, H=0.3); h = t.h; P = []
    n, m = 9, 7; Y = np.array([[0.245 + 0.018 * h.g(1.0) for _ in range(m + 1)] for _ in range(n + 1)]); Q = np.array([[(-0.285 + 0.57 * i / n, Y[i, j], -0.195 + 0.39 * j / m) for j in range(m + 1)] for i in range(n + 1)]); p, t_, nn, src = shade(Q.reshape(-1, 3), sheet(Q, (1, 1, 1)).t[:, ::-1], 8); t.add(Geo(p, t_, nn, colour("#e4f1f4")), "plaster", gloss=0.9)
    def fish(x, y, z, L, yaw, col, belly="#e9ecec"):
        with t.at(x, y, z, yaw=yaw):
            s = np.array([0, 0.13, 0.32, 0.6, 0.84, 1.0]); H = np.array([0.03, 0.36, 0.5, 0.33, 0.10, 0.07]) * L * 0.30; W = H * 0.52; k = 7; a = np.arange(k) / k * TAU; Pp = np.array([[(math.cos(b) * hh, math.sin(b) * w_, (q - 0.45) * L) for b in a] for q, hh, w_ in zip(s, H, W)]); g = sheet(Pp, (1, 1, 1), wrap=True); g.n = unit(np.repeat([[0, 0, 0]], len(g.p), 0) + g.p * (1 / 1.0, 3.0, 0)); g.whole = False; g.wind_up(); g.c = mix(colour(belly), colour(col), smooth(-0.02 * L, 0.12 * L, g.p[:, 0])[:, None]); t.add(seen(g, (0, -1, 0), much=0.45), "plaster", gloss=0.95)
            z1 = 0.55 * L; t.add(Geo([(0.0, 0.004, z1 - 0.01), (0.085 * L, 0.004, z1 + 0.13 * L), (0.02 * L, 0.004, z1 + 0.08 * L), (-0.085 * L, 0.004, z1 + 0.13 * L)], [(0, 1, 2), (0, 2, 3)], (0, 1, 0), colour(col)), "plaster", both=True, gloss=0.7); t.add(seen(ball(0.008, colour("#20262a"), sides=5, rings=3, at=(0.025 * L, 0.060 * L, -0.36 * L), squash=(1, 0.6, 1)), (0, -1, 0)), "plaster", gloss=1.0)
    for i in range(7):
        fish(-0.22 + 0.074 * i, 0.285 + 0.01 * (i % 2), h.g(0.012), 0.30 + h.g(0.015), math.pi * (i % 2) + h.g(0.06), ["#54788c", "#5f7f86", "#4f6a80"][i % 3])
    fish(0.03, 0.33, 0.03, 0.34, 1.25, "#c85a48", "#f0b8a0"); fish(-0.12, 0.318, -0.05, 0.27, 1.9, "#54788c")


def bottle(r, H, col, neck=0.32, cap=None):
    g = [lathe([(0, 0.003), (r * 0.9, 0.0), (r, 0.006), (r, H * (1 - neck)), (r * 0.9, H * (1 - neck) + r * 0.5), (r * 0.36, H * (1 - neck * 0.45)), (r * 0.34, H * 0.95), (r * 0.42, H * 0.955), (r * 0.42, H), (0, H)], 9, colour(col), crease=50)]
    return g[0]


@thing("crate_bottles")
def crate_bottles(t):
    crate_shape(t, 0.46, 0.27, 0.34, "#e9b84a", 2, 0.05, lay="painted", worn="#a88a5a"); h = t.h
    for i in range(4):
        for j in range(3):
            c = ["#2f6b3f", "#2f6b3f", "#7a4a1e", "#2f6b3f"][(i * 3 + j * 5) % 4]; x, z = -0.156 + 0.104 * i, -0.1 + 0.1 * j
            if (i, j) == (2, 2):
                continue
            t.add(bottle(0.036, 0.3 + h.g(0.004), c).at(x, 0.02, z), "plaster", gloss=1.0, raw=True); t.add(lathe([(0.0135, 0.302), (0.0165, 0.304), (0.0165, 0.316), (0.012, 0.324), (0, 0.325)], 8, colour(h.pick([RED, "#e9e4d6", BRASS]))).at(x, 0.0 + 0.02 - 0.0, z), "metal", gloss=0.6); t.add(lathe([(0.0368, 0.09), (0.0368, 0.16)], 9, colour(CREAM)).at(x, 0.02, z), "plaster", raw=True, both=True)
    for k in range(1, 4):
        t.stick((-0.208 + 0.104 * k, 0.16, -0.155), (-0.208 + 0.104 * k, 0.16, 0.155), 0.006, 0.05, "timber", OAK, 0.001)


@thing("crate_stack")
def crate_stack(t):
    t.pts, t.fcs, t.fab = [], [], []; h = t.h
    for i, (x, z, yaw, c) in enumerate(((0, 0, 0.0, "#ead3a8"), (0.012, -0.01, 0.07, "#dcc197"), (-0.02, 0.012, -0.10, "#f0dcb4"))):
        with t.at(x, 0.327 * i, z, yaw=yaw):
            crate_shape(t, col=c, brand=i == 1)
    t.pts, t.fcs, t.fab = [], [], []; t.box(-0.31, 0.31, 0, 0.975, -0.22, 0.22)


def case(t, a, b, H, boards, diag=True):
    """A shipping case: boards behind a frame. a, b: half its width and depth."""
    h = t.h; c = "#d9bc8d"; f = 0.095; th = 0.022
    for s in (-1, 1):
        for k in range(boards):
            y = H * (k + 0.5) / boards; t.stick((-a + th, y, s * (b - th * 1.5)), (a - th, y, s * (b - th * 1.5)), H / boards - 0.004, th, "timber", c, 0.003, up=(0, 0, 1), tone=0.09); t.stick((s * (a - th * 1.5), y, -b + th), (s * (a - th * 1.5), y, b - th), H / boards - 0.004, th, "timber", c, 0.003, up=(1, 0, 0), tone=0.09)
        for y in (f / 2, H - f / 2):
            t.stick((-a, y, s * (b - th / 2)), (a, y, s * (b - th / 2)), f, th, "timber", "#e6cda0", 0.005, "#f1dfba", up=(0, 0, 1)); t.stick((s * (a - th / 2), y, -b + th), (s * (a - th / 2), y, b - th), f, th, "timber", "#e6cda0", 0.005, "#f1dfba", up=(1, 0, 0))
            t.nails([(q * (a - 0.045), y + e, s * (b + 0.0004)) for q in (-1, 1) for e in (-0.022, 0.022)], (0, 0, s), 0.007); t.nails([(s * (a + 0.0004), y + e, q * (b - 0.06)) for q in (-1, 1) for e in (-0.022, 0.022)], (s, 0, 0), 0.007)
        for q in (-1, 1):
            t.stick((q * (a - f / 2), f, s * (b - th / 2)), (q * (a - f / 2), H - f, s * (b - th / 2)), f, th, "timber", "#e6cda0", 0.005, "#f1dfba", up=(0, 0, 1)); t.stick((s * (a - th / 2), f, q * (b - th - f / 2)), (s * (a - th / 2), H - f, q * (b - th - f / 2)), f, th, "timber", "#e6cda0", 0.005, "#f1dfba", up=(1, 0, 0))
    if diag:
        for s in (-1, 1):
            t.stick((-a + f, f, s * (b - th * 0.55)), (a - f, H - f, s * (b - th * 0.55)), f * 0.92, th * 0.85, "timber", "#e0c494", 0.005, "#f1dfba", up=(0, 0, 1)); t.stick((s * (a - th * 0.55), f, -s * (b - f)), (s * (a - th * 0.55), H - f, s * (b - f)), f * 0.92, th * 0.85, "timber", "#e0c494", 0.005, "#f1dfba", up=(1, 0, 0))
    n = max(4, int(round(2 * b / 0.17)))
    for k in range(n):
        z = -b + 2 * b * (k + 0.5) / n; t.stick((-a, H - 0.002 + th / 2, z), (a, H - 0.002 + th / 2, z), 2 * b / n - 0.005, th, "timber", "#dfc598", 0.004, tone=0.08); t.nails([(q * (a - 0.045), H + th - 0.0015, z) for q in (-1, 1)], (0, 1, 0), 0.007)
    t.box(-a, a, 0, H + th, -b, b)


def stencil(t, strokes, at, F, col="#3a2a20", w=0.02):
    """Paint through a stencil: straight strokes ((x0, y0), (x1, y1)) in a plane."""
    g = []
    for a, b in strokes:
        p, q = np.asarray(at) + F @ V(*a, 0.0014), np.asarray(at) + F @ V(*b, 0.0014); s = unit(np.cross(F[:, 2], q - p)) * w / 2; g.append(Geo([p - s, q - s, q + s, p + s], [(0, 1, 2), (0, 2, 3)], F[:, 2], colour(col)))
    t.add(join(g), "plaster", raw=True, cast=False)


@thing("crate_big")
def crate_big(t):
    case(t, 0.5, 0.5, 0.978, 6); F = np.eye(3); up = [((-0.06, -0.09), (-0.06, 0.07)), ((-0.1, 0.03), (-0.06, 0.08)), ((-0.02, 0.03), (-0.06, 0.08)), ((0.07, -0.09), (0.07, 0.07)), ((0.03, 0.03), (0.07, 0.08)), ((0.11, 0.03), (0.07, 0.08)), ((-0.12, -0.12), (0.13, -0.12))]
    stencil(t, up, (0.22, 0.26, 0.4675), F); stencil(t, up, (-0.22, 0.26, -0.4675), np.diag([-1.0, 1, -1])); t.stick((-0.2, 1.0, 0.1), (0.05, 1.0, 0.13), 0.12, 0.002, "plaster", "#efe5cc", 0.0005, tone=0)


@thing("crate_long")
def crate_long(t):
    case(t, 0.85, 0.35, 0.578, 4, False)
    for s in (-1, 1):
        t.tube(smoothline([(s * 0.852, 0.36, -0.1), (s * 0.90, 0.31, -0.06), (s * 0.90, 0.31, 0.06), (s * 0.852, 0.36, 0.1)], 4), 0.012, "rope", "#e6d2a8", 6)
    for x in (-0.3, 0.3):
        for s in (-1, 1):
            t.stick((x, 0.095, s * 0.341), (x, 0.483, s * 0.341), 0.095, 0.02, "timber", "#e6cda0", 0.005, "#f1dfba", up=(0, 0, 1))
    wave = [((-0.16 + 0.04 * i, 0.03 * math.sin(i * 1.4)), (-0.12 + 0.04 * i, 0.03 * math.sin((i + 1) * 1.4))) for i in range(8)]; stencil(t, wave, (0, 0.29, 0.3165), np.eye(3), "#2f6f8c", 0.016)


def printed(loops, cuts, col, way, up, lift=0.0022):
    """Stripes woven into a sack: they run from loop to loop on the side that looks along `up`, each between two marks on the axis `way`."""
    out = []; w, u = "xyz".index(way), "xyz".index(up)
    for c0, c1 in cuts:
        P = []
        for q in loops:
            q = np.asarray(q, float); m = q[:, u].mean(); q = q[q[:, u] >= m - 1e-6]; q = q[np.argsort(q[:, w])]; P.append([[np.interp(c, q[:, w], q[:, j]) for j in range(3)] for c in (c0, c1)])
        P = np.array(P); P[..., u] += lift; g = sheet(P, colour(col)); e = g.p[g.t]; k = np.cross(e[:, 1] - e[:, 0], e[:, 2] - e[:, 0]).sum(0)[u]
        if k < 0:
            g.t = g.t[:, ::-1]
        if g.n[:, u].sum() < 0:
            g.n = -g.n
        out.append(g)
    return out


def sack_shape(t, w, H, d, col="#cdb48a", seed=0, tie=True, ink=None):
    a = np.linspace(0, 1, 11); n = 14; loops = []; th = np.arange(n) / n * TAU
    for k in a:
        i = int(round(k * 10)); r = [0.74, 0.92, 0.99, 1.0, 0.98, 0.94, 0.87, 0.72, 0.38, 0.2, 0.44][i] if tie else [0.75, 0.93, 1.0, 1.0, 0.97, 0.94, 0.92, 0.93, 0.96, 0.98, 0.99][i]; y = H * [0, 0.05, 0.16, 0.3, 0.45, 0.58, 0.7, 0.79, 0.86, 0.9, 1.0][i]
        q = 1 + 0.07 * vnoise(np.stack([np.cos(th) * 1.6 + seed, np.sin(th) * 1.6, np.full(n, k * 3.0)], 1), 3 + seed) + (np.interp(k, (0.5, 0.7, 0.8, 1.0), (0, 0.045, 0.15, 0.17)) * np.cos(th * 7) if tie else 0) + (0.16, 0.10, 0.02, 0)[min(i, 3)] * np.abs(np.cos(th)) ** 12      # pleats where it is tied, two ears where it stands
        sq = (np.abs(np.cos(th)) ** 3.2 + np.abs(np.sin(th)) ** 3.2) ** (-1 / 3.2) if k < 0.7 else 1.0; loops.append(np.stack([np.cos(th) * w / 2 * r * q * (0.55 + 0.45 * sq), np.full(n, y) + 0.01 * np.sin(th * 3 + seed) * (k > 0), -np.sin(th) * d / 2 * r * q * (0.55 + 0.45 * sq)], 1))
    g = loft(loops, col, True, 75, (True, False)); g.c *= (1 + 0.12 * vnoise(g.p * 6 + seed, 2))[:, None]; t.add(g, "cloth", both=True)
    if ink:
        t.add(printed(loops[1:6], ((-0.142, -0.128), (-0.118, -0.092), (0.092, 0.118), (0.128, 0.142)), ink, "x", "z", 0.003), "cloth", raw=True, cast=False)
    if tie:
        t.add(torus(0.115 * w * 0.98, 0.009, colour("#8a6a44"), n=12, k=5, at=(0, H * 0.898, 0)).xf(np.diag([1, 1, d / w])), "rope")


@thing("sack")
def sack(t):
    sack_shape(t, 0.5, 0.72, 0.4, ink="#41698c"); stencil(t, [((0, -0.075), (0, 0.085))] + [((0, y), (x, y + 0.034)) for y in (-0.03, 0.0, 0.03, 0.06) for x in (-0.034, 0.034)], (0, 0.27, 0.2005), np.eye(3), "#7a4a35", 0.011)      # an ear of wheat


@thing("sack_open")
def sack_open(t):
    sack_shape(t, 0.5, 0.5, 0.46, "#c9ae80", 4, False); h = t.h; n = 14; th = np.arange(n) / n * TAU; roll = np.stack([np.cos(th) * 0.247, np.full(n, 0.5) + 0.012 * np.sin(th * 3), -np.sin(th) * 0.228], 1); t.tube(np.concatenate([roll, roll[:1]]), 0.024, "cloth", "#d6bd90", 7, cap=False)
    g = fine(lathe([(0.23, 0.44), (0.15, 0.475), (0, 0.5)], 14, colour("#5b3a22"), squash=(1, 0.92)), 0.06); g.p[:, 1] += 0.008 * vnoise(g.p * 40, 2); g.c *= (1 + 0.4 * vnoise(g.p * 70, 5))[:, None]; t.add(g, "rock", gloss=0.35)
    for _ in range(26):
        a, r = h.u(0, TAU), h.u(0, 0.19); t.add(ball(0.012, h.tone(colour("#6b4226"), 0.15), sides=6, rings=3, squash=(1, 0.6, 1.5)).xf(RY(h.u(0, 6)), (math.cos(a) * r, 0.503 - 0.1 * r, math.sin(a) * r)), "plaster", gloss=0.5)
    with t.at(0.06, 0.52, 0.02, M=RY(0.6) @ RZ(0.35)):
        t.add(lathe([(0, 0), (0.035, 0.004), (0.045, 0.02), (0.046, 0.06), (0.04, 0.06), (0.036, 0.018), (0, 0.008)], 10, colour(TINNY)), "metal", gloss=0.6, both=True); t.rod((0.04, 0.045, 0), (0.17, 0.06, 0), 0.01, "timber", OAK, 7)


@thing("sacks")
def sacks(t):
    BLUE_, RED_ = "#41698c", "#a34a3b"; three = ((-0.05, -0.036), (-0.018, 0.018), (0.036, 0.05)); two = ((-0.085, -0.055), (0.055, 0.085))
    for i, (x, y, z, yaw, s, c, ink, cuts) in enumerate(((-0.33, 0.0, -0.12, 0.1, 1.0, "#cdb48a", BLUE_, three), (0.3, 0.0, -0.1, -0.2, 0.97, "#c4a87c", RED_, two), (-0.02, 0.0, 0.2, 1.4, 0.95, "#d6be94", BLUE_, three), (-0.16, 0.235, -0.06, 0.4, 0.95, "#c9ae80", RED_, two), (0.24, 0.225, 0.02, -0.5, 0.92, "#d1b78c", BLUE_, three))):
        low = y == 0; sag = 0.012 if low else 0.055
        with t.at(x, y + 0.112, z, M=RY(yaw) @ RZ(-0.02 if low else -0.05)):      # lying: as wide as the cloth is where it is sewn, narrower and round where it is full
            n = 16; th = np.arange(n) / n * TAU; zc, yc = np.cos(th), np.sin(th); loops = []; dark = []
            for k in (0.0, 0.03, 0.09, 0.19, 0.33, 0.5, 0.67, 0.81, 0.91, 0.97, 1.0):
                u = 2 * k - 1; a = abs(u); q = 1 + 0.08 * vnoise(np.stack([zc * 1.5 + i * 3, yc * 1.5, np.full(n, k * 4)], 1), i) * (1 - a ** 6)
                up = yc * max(0.006, 0.134 * (1 - a ** 3.2) ** 0.6) * q + 0.013 * np.cos(zc * 11 + i) * (a ** 3 - a ** 9) - sag * u * u; loops.append(np.stack([u * 0.345 * (1 - 0.085 * (1 - zc ** 2) * a ** 5), np.maximum(up, -0.112) if low else up, -zc * (0.178 + 0.057 * a ** 4) * (0.5 + 0.5 * q)], 1) * s); dark.append(colour(c) * (1 - 0.22 * a ** 8))
            g = loft(loops, np.array(dark), True, 80, (True, True)); g.c *= (1 + 0.12 * vnoise(g.p * 6 + i, 2))[:, None]; t.add(g, "cloth"); t.add(printed(loops[1:-1], np.array(cuts) * s, ink, "z", "y"), "cloth", raw=True, cast=False)
            for e in (1, -2):                                  # the seams
                q = np.asarray(loops[e]); q = q[: n // 2 + 1]; t.tube(q + (0, 0.002, 0), 0.0045, "rope", "#7a5c3a", 4, cap=False)
    t.hull([(x, y, z) for y, a, b in ((0, 0.64, 0.4), (0.24, 0.6, 0.36)) for x in (-a, a) for z in (-b, b)] + [(x, 0.47, z) for x in (-0.42, 0.48) for z in (-0.2, 0.17)], "cloth")


def basket_shape(t, a, b, H, handle=True, col=CANE):
    n = 22; rows_ = 8; h = t.h; th = np.arange(n + 1) / n * TAU
    P = np.array([[(math.cos(q) * a * (0.78 + 0.22 * k), H * k, math.sin(q) * b * (0.78 + 0.22 * k)) for q in th] for k in np.linspace(0, 1, rows_ + 1)]); C = colour(col) * (0.72 + 0.34 * ((np.arange(rows_ + 1)[:, None] + np.arange(n + 1)[None]) % 2))[..., None]
    off = 0.006 * ((np.arange(rows_ + 1)[:, None] + np.arange(n + 1)[None]) % 2)[..., None]; P = P + unit(P * (1, 0, 1)) * off; t.add(sheet(P, C), "thatch", both=True, along=(1, 0, 0)); t.tube(P[-1], 0.012, "rope", "#dcb06e", 6, cap=False); t.tube(P[0] + (0, 0.008, 0), 0.01, "rope", "#c99a58", 5, cap=False); t.add(lathe([(0, 0.012), (a * 0.77, 0.012)], n, colour(col) * 0.7, squash=(1, b / a)), "thatch", both=True)
    if handle:
        t.tube([(a * math.cos(q) * 0.97, H * 0.96 + 0.21 * math.sin(q), 0) for q in np.linspace(0, math.pi, 13)], 0.011, "rope", "#dcb06e", 6)


@thing("basket")
def basket(t):
    basket_shape(t, 0.25, 0.19, 0.2)


@thing("basket_fruit")
def basket_fruit(t):
    basket_shape(t, 0.25, 0.19, 0.2); h = t.h; t.add(lathe([(0.21, 0.15), (0, 0.19)], 12, colour("#5a4530"), squash=(1, 0.74)), "forest", raw=True)
    for i in range(15):
        a = i * 2.4; r = 0.155 * math.sqrt((i + 0.4) / 15); k = i % 3; q = V(math.cos(a) * r, 0.232 - 0.2 * r + h.g(0.004), math.sin(a) * r * 0.72); c = ["#d8402f", "#f0a63a", "#a9bf4a"][k]; t.add(ball(0.042, h.tone(colour(c), 0.08), sides=9, rings=6, at=q, squash=(1, 0.93, 1)), "plaster", gloss=0.45); t.stick(q + (0, 0.035, 0), q + (0.004, 0.056, 0.003), 0.004, 0.004, "timber", DARKWOOD, 0.001, tone=0)
    for j in range(3):               # bananas over the edge
        P = [(0.13 + 0.02 * j, 0.2 + 0.055 * math.sin(s * 2.6) + 0.01 * j, -0.11 + 0.17 * s) for s in np.linspace(0, 1, 7)]; t.tube(P, [0.006, 0.015, 0.018, 0.0185, 0.017, 0.013, 0.005], "plaster", "#efc93f", 6, gloss=0.3)


@thing("broom")
def broom(t):
    a, b = V(0.0, 0.2, 0.31), V(0.05, 1.45, 0.02); t.rod(a, b, 0.0125, "timber", OAK, 7); d = unit(b - a); h = t.h; F = frame_of(a, b)
    t.add(loft([[a + d * s + F[0] * x * w + F[1] * y * q for x, y in ((-1, 1), (0, 1.15), (1, 1), (1, -1), (0, -1.15), (-1, -1))] for s, w, q in ((0.06, 0.018, 0.018), (0.03, 0.05, 0.022), (-0.03, 0.085, 0.024), (-0.18, 0.14, 0.03))], STRAW, True, 40), "thatch", along=d); g = []
    for i in range(34):
        x = h.u(-1, 1); y = h.u(-1, 1); p = a - d * 0.16 + F[0] * x * 0.13 + F[1] * y * 0.028; g.append(blade(p, -d + F[0] * x * 0.18 + F[1] * h.g(0.12), h.u(0.03, 0.065), 0.013, h.tone(colour("#d1aa5c"), 0.12), -0.1, 0, 1, shape=(1, 0.6)))
    t.add(bunch(g), "thatch", both=True)
    for s in (-0.0, -0.045):
        P = [a + d * s + F[0] * math.cos(q) * (0.066 - s * 0.6) + F[1] * math.sin(q) * 0.027 for q in np.linspace(0, TAU, 13)]; t.tube(P, 0.004, "rope", RED, 4, cap=False)


def bucket_shape(t, col=TINNY, s=1.0, up=True):
    t.add(lathe(np.array([(0, 0.012), (0.095, 0.012), (0.097, 0.0), (0.101, 0.0), (0.136, 0.255), (0.143, 0.26), (0.142, 0.27), (0.132, 0.268), (0.1, 0.03), (0, 0.022)]) * s, 13, colour(col)), "metal", gloss=0.45)
    for q in (-1, 1):
        t.stick((q * 0.137 * s, 0.215 * s, 0), (q * 0.141 * s, 0.275 * s, 0), 0.035 * s, 0.006, "metal", col, 0.001, up=(1, 0, 0), tone=0)
    P = [(math.cos(a) * 0.141 * s, 0.255 * s + math.sin(a) * 0.15 * s * (1 if up else 0.12), (0 if up else math.sin(a) * 0.13 * s)) for a in np.linspace(0, math.pi, 9)]; t.tube(P, 0.0038, "metal", "#7d807e", 3)
    if up:
        t.rod((-0.045 * s, 0.405 * s, 0), (0.045 * s, 0.405 * s, 0), 0.011, "timber", OAK, 7)


@thing("bucket")
def bucket(t):
    bucket_shape(t, "#d9dbd6", 1.02, False); t.add(lathe([(0, 0.13), (0.118, 0.13)], 14, colour("#8fb4b2")), "plaster", raw=True, gloss=1.0)


# ======================================================================
# what has wheels
# ======================================================================
def wheel(t, at, R, r, spokes, col="#c8cbc9", tyre="#26241f", hub=0.022, axis=(1, 0, 0), wire=True, rimw=0.018, white=False):
    """A wheel standing up, its axle along `axis`."""
    A = unit(np.asarray(axis, float)); F = frame_of((0, 0, 0), A); X, Y = F[0], F[1]; M = np.stack([X, A, Y], 1); at = np.asarray(at, float)
    t.add(torus(R - r, r, colour(tyre), n=18, k=5 if r > 0.03 else 4, at=at, M=M), "metal", gloss=0.05)
    if white:
        for s in (-1, 1):
            g = lathe([(R - 1.62 * r, 0.80 * r), (R - r, 1.09 * r), (R - 0.42 * r, 0.86 * r)], 18, colour("#ece5d4"), crease=80); t.add(aim(g, at, at + A * s), "metal")
    t.add(aim(lathe([(R - 2 * r - rimw * 0.4, -rimw), (R - 1.75 * r, -rimw), (R - 1.75 * r, rimw), (R - 2 * r - rimw * 0.4, rimw), (R - 2 * r - rimw * 0.8, 0), (R - 2 * r - rimw * 0.4, -rimw)], 18, colour(col), crease=30), at, at + A), "metal", gloss=0.6); t.rod(at - A * hub * 1.6, at + A * hub * 1.6, hub, "metal", "#8f9391", 8, gloss=0.4)
    for i in range(spokes):
        a = TAU * i / spokes; d = X * math.cos(a) + Y * math.sin(a); off = A * hub * 1.2 * (1 if i % 2 else -1)
        if wire:
            t.tube([at + off + d * hub * 0.8, at + d * (R - 2 * r)], 0.0018, "metal", "#a5a9a7", 3, cap=False)
        else:
            t.stick(at + d * hub * 0.8, at + d * (R - 2 * r + 0.004), 0.034, 0.03, "timber", "#d8b888", 0.005, up=A)


def bike(t):
    """Heads to +z, on the ground, upright."""
    c = "#f3f1ea"; R = 0.34; zr, zf = -0.52, 0.54; bb = V(0, 0.29, -0.08); seat = V(0, 0.80, -0.27); head = V(0, 0.83, 0.36); head2 = V(0, 0.66, 0.42); h = t.h
    wheel(t, (0, R, zr), R, 0.02, 18); wheel(t, (0, R, zf), R, 0.02, 18)
    T_ = lambda a, b, r, k=c: t.rod(a, b, r, "metal", k, 7, gloss=0.5)
    T_(bb, head2 + V(0, 0.02, -0.01), 0.017); T_(seat - V(0, 0.1, -0.03), bb, 0.016); t.tube(smoothline([seat - V(0, 0.16, -0.05), V(0, 0.60, 0.02), head - V(0, 0.05, 0.02)], 5), 0.014, "metal", c, 7, gloss=0.5); T_(head2 - V(0, 0.03, -0.012), head + V(0, 0.03, -0.01), 0.02)
    for s in (-1, 1):
        T_((s * 0.03, R, zr), bb + V(s * 0.02, 0, 0), 0.009); T_((s * 0.03, R, zr), seat - V(-s * 0.012, 0.13, -0.035), 0.008); t.tube(smoothline([(s * 0.032, R, zf), (s * 0.034, 0.52, zf - 0.05), (s * 0.03, 0.66, 0.42)], 4), 0.010, "metal", c, 6, gloss=0.5)
    for z, a0, a1 in ((zr, 0.35, 3.0), (zf, 0.7, 2.6)):    # mudguards
        P = arc((0, R, z), R + 0.028, a0, a1, 12, (0, 0, 1), (0, 1, 0)); n = unit(P - (0, R, z)); g = sheet(np.stack([P - V(0.028, 0, 0) - n * 0.012, P, P + V(0.028, 0, 0) - n * 0.012], 1), colour(c)); t.add(g, "metal", both=True, gloss=0.5); t.nails([], r=0.004)
    t.add(ball(0.016, colour(RED), sides=8, rings=5, at=(0, 0.62, zr - 0.24)), "plaster", gloss=0.9)
    # saddle, bars, basket, lamp, chain
    T_(seat - V(0, 0.1, -0.03), seat + V(0, 0.04, -0.01), 0.012, "#b8bbb9"); s_ = np.linspace(0, 1, 7); w = np.array([0.02, 0.022, 0.028, 0.05, 0.085, 0.09, 0.05]); P = np.array([[(x * w[i], 0.87 + 0.02 * (k - 0.2) ** 2 * 1.5 - 0.035 * abs(x) ** 2.0, -0.14 - 0.25 * k) for x in np.linspace(-1, 1, 7)] for i, k in enumerate(s_)]); t.add(sheet(P, colour("#7a4a2c")), "cloth", both=True, gloss=0.35); t.tube([(-0.04, 0.83, -0.33), (0.04, 0.83, -0.33)], 0.018, "metal", "#8d9190", 6)
    t.tube(smoothline([head + V(0, 0.02, 0), head + V(0, 0.13, -0.015), head + V(0, 0.15, 0.03)], 3), 0.012, "metal", "#c9cccb", 6, gloss=0.7)
    for s in (-1, 1):
        q = head + V(0, 0.15, 0.03); t.tube(smoothline([q, q + V(s * 0.1, 0.03, 0.02), q + V(s * 0.22, 0.05, -0.05), q + V(s * 0.27, 0.035, -0.17), q + V(s * 0.265, 0.02, -0.23)], 4), 0.011, "metal", "#c9cccb", 7, gloss=0.7); t.rod(q + V(s * 0.268, 0.027, -0.14), q + V(s * 0.265, 0.018, -0.24), 0.016, "metal", "#5b3a26", 8); t.tube(smoothline([q + V(s * 0.24, 0.045, -0.05), q + V(s * 0.25, 0.01, -0.12), q + V(s * 0.25, 0.0, -0.2)], 3), 0.005, "metal", "#c9cccb", 4, gloss=0.7)
    t.add(aim(lathe([(0, 0), (0.03, 0.01), (0.04, 0.04), (0.041, 0.055), (0.03, 0.058)], 12, colour("#d0d2cf")), (0, 0.72, 0.45), (0, 0.72, 1)), "metal", gloss=0.7); t.add(aim(lathe([(0, 0), (0.036, 0.0)], 12, colour("#fff2cc")), (0, 0.72, 0.503), (0, 0.72, 1)), "plaster", gloss=1.0, raw=True)
    with t.at(0, 0.80, 0.60):
        basket_shape(t, 0.17, 0.13, 0.18, False)
    t.leaves([blade((h.u(-0.05, 0.05), 0.95, 0.6 + h.u(-0.05, 0.05)), (h.g(0.4), 1, 0.5 + h.g(0.3)), h.u(0.12, 0.2), 0.03, h.tone(colour(LEAF2), 0.1), 0.5, 0.3, 3) for _ in range(9)], 0.3); t.rod((-0.04, 0.88, 0.52), (0.09, 1.0, 0.76), 0.026, "plaster", "#b8793a", 7)
    for a, b, k in ((V(0.026, 0.33, zr), V(0.026, 0.355, -0.08), 0.004), (V(0.026, 0.345 - 0.03, zr), V(0.026, 0.225, -0.08), 0.004)):
        t.tube([a, b], 0.004, "metal", "#4a4742", 4)
    t.add(aim(torus(0.065, 0.005, colour("#8d9190"), n=16, k=4), (0.026, 0.29, -0.08), (1, 0.29, -0.08)), "metal", gloss=0.5); t.stick((0.024, 0.29, -0.08), (0.034, 0.16, -0.02), 0.018, 0.01, "metal", "#a7abaa", tone=0); t.stick((-0.034, 0.29, -0.08), (-0.044, 0.42, -0.14), 0.018, 0.01, "metal", "#a7abaa", tone=0)
    for x, y, z in ((0.07, 0.16, -0.02), (-0.08, 0.42, -0.14)):
        t.stick((x - 0.035, y, z), (x + 0.035, y, z), 0.065, 0.018, "metal", TAR, tone=0)
    for q in (-0.07, 0.0, 0.07):      # the rack behind
        t.tube([(q, 0.735, -0.38), (q, 0.735, -0.74)], 0.005, "metal", "#c9cccb", 5, gloss=0.6)
    for z in (-0.4, -0.56, -0.74):
        t.tube([(-0.07, 0.735, z), (0.07, 0.735, z)], 0.005, "metal", "#c9cccb", 5, gloss=0.6)
    for s in (-1, 1):
        t.tube([(s * 0.034, R, zr), (s * 0.07, 0.735, -0.6)], 0.005, "metal", "#c9cccb", 5, gloss=0.6)


@thing("bicycle")
def bicycle(t):
    with t.at(0, 0, 0, M=RZ(-0.09)):
        bike(t)
    t.tube([(0.03, 0.28, -0.2), (0.2, 0.0, -0.12)], 0.008, "metal", "#a7abaa", 5); t.box(-0.06, 0.1, 0.05, 0.86, -0.86, 0.88, "metal"); t.box(-0.24, 0.32, 0.9, 1.0, 0.1, 0.42, "metal")


@thing("bicycle_lean")
def bicycle_lean(t):
    with t.at(0, 0, 0.30, M=RY(math.pi / 2) @ RZ(-0.2)):
        bike(t)
    t.hull([(x, y, z) for x in (-0.86, 0.88) for y, z in ((0.05, 0.24), (0.05, 0.36), (0.86, 0.06), (0.86, 0.18))], "metal"); t.hull([(x, y, z) for x in (0.1, 0.42) for y, z in ((0.88, 0.0), (0.88, 0.4), (0.98, 0.0), (0.98, 0.4))], "metal")


@thing("handcart")
def handcart(t):
    h = t.h; H = 0.55
    for s in (-1, 1):
        wheel(t, (s * 0.44, 0.36, -0.12), 0.36, 0.014, 10, "#4a4540", "#4a4540", 0.05, wire=False, rimw=0.02); t.add(aim(lathe([(0.346, -0.022), (0.352, -0.018), (0.352, 0.018), (0.346, 0.022), (0.30, 0.02), (0.30, -0.02), (0.346, -0.022)], 22, colour("#c9a878"), crease=30), (s * 0.44, 0.36, -0.12), (s * 2, 0.36, -0.12)), "timber")
        t.stick((s * 0.33, H - 0.05, -0.85), (s * 0.33, H + 0.02, 1.0), 0.05, 0.07, "timber", "#c9a878", 0.01, taper=0.8); t.stick((s * 0.33, H - 0.03, 0.42), (s * 0.33, 0.0, 0.5), 0.05, 0.05, "timber", "#c9a878", 0.006, up=(1, 0, 0))
        for i in range(2):
            t.stick((s * 0.375, H + 0.06 + 0.115 * i, -0.86), (s * 0.375, H + 0.06 + 0.115 * i, 0.5), 0.105, 0.02, "painted", SEA if i else "#3b9a95", 0.004, "#c7b08a", up=(1, 0, 0))
        for z in (-0.8, -0.15, 0.44):
            t.stick((s * 0.35, H, z), (s * 0.35, H + 0.24, z), 0.04, 0.03, "timber", "#c9a878", up=(1, 0, 0))
    for i in range(6):
        x = -0.31 + 0.124 * i; t.stick((x, H + 0.0, -0.86), (x, H + 0.012, 0.5), 0.118, 0.024, "planks", "#dccbb0", 0.004, tone=0.1)
    t.rod((-0.42, 0.36, -0.12), (0.42, 0.36, -0.12), 0.02, "metal", IRON, 8); t.stick((-0.33, 0.47, -0.12), (0.33, 0.47, -0.12), 0.09, 0.09, "timber", "#b9966a"); t.rod((-0.36, H + 0.02, 0.96), (0.36, H + 0.02, 0.96), 0.018, "timber", "#e3c493", 8); t.stick((-0.3, 0.12, 0.485), (0.3, 0.12, 0.485), 0.05, 0.03, "timber", "#c9a878")
    for i in range(2):
        t.stick((-0.37, H + 0.06 + 0.115 * i, -0.87), (0.37, H + 0.06 + 0.115 * i, -0.87), 0.105, 0.02, "painted", SEA if i else "#3b9a95", 0.004, "#c7b08a", up=(0, 0, 1))
    t.box(-0.39, 0.39, 0.42, 0.575, -0.88, 0.5); t.box(-0.39, -0.355, 0.57, 0.79, -0.88, 0.5); t.box(0.355, 0.39, 0.57, 0.79, -0.88, 0.5); t.box(-0.39, 0.39, 0.57, 0.79, -0.885, -0.86); t.box(-0.48, -0.4, 0.05, 0.68, -0.4, 0.16); t.box(0.4, 0.48, 0.05, 0.68, -0.4, 0.16); t.box(-0.35, 0.35, 0.5, 0.58, 0.5, 1.0)


def moped_front(t, z, c, bars=True):
    pass


@thing("moped")
def moped(t):
    c = "#f3efe4"; R = 0.27; zr, zf = -0.58, 0.60; dk = "#2a2c2d"; h = t.h
    with t.at(0, 0, 0, M=RZ(-0.07)):
        wheel(t, (0, R, zr), R, 0.045, 14, "#c8cbc9", "#1f1e1c", 0.045, white=True); wheel(t, (0, R, zf), R, 0.045, 14, "#c8cbc9", "#1f1e1c", 0.04, white=True)
        # the body: a tail that swells over the back wheel, a step-through, a shield for the legs
        S_ = [(-0.88, 0.50, 0.055, 0.05), (-0.8, 0.55, 0.105, 0.10), (-0.62, 0.585, 0.135, 0.145), (-0.42, 0.56, 0.14, 0.165), (-0.24, 0.50, 0.12, 0.16), (-0.12, 0.40, 0.085, 0.115), (0.0, 0.32, 0.065, 0.075), (0.16, 0.30, 0.06, 0.06), (0.30, 0.35, 0.058, 0.065), (0.40, 0.48, 0.055, 0.075), (0.45, 0.62, 0.05, 0.08)]; n = 12; a = np.arange(n) / n * TAU; loops = []
        for i, (z, y, w, hh) in enumerate(S_):
            d = np.array([S_[min(i + 1, 10)][0] - S_[max(i - 1, 0)][0], S_[min(i + 1, 10)][1] - S_[max(i - 1, 0)][1]]); d /= np.linalg.norm(d); up = V(0, d[0], -d[1]); q = (np.abs(np.cos(a)) ** 2.6 + np.abs(np.sin(a)) ** 2.6) ** (-1 / 2.6); loops.append(np.array([V(math.cos(b) * w * k, y, z) + up * math.sin(b) * hh * k for b, k in zip(a, q)]))
        t.add(loft(loops, c, True, 50, (True, True)), "metal", gloss=0.75)
        t.add(grid(lambda u, v: ((u * 2 - 1) * (0.21 - 0.05 * v), 0.30 + 0.50 * v, 0.33 + 0.10 * v + 0.07 * (1 - (u * 2 - 1) ** 2) - 0.05 * (1 - v) ** 2), 8, 7, c), "metal", both=True, gloss=0.75); g = []
        for s in (-1, 1):
            t.tube([((u * 2 - 1) * 0.0 + s * (0.21 - 0.05 * v), 0.30 + 0.50 * v, 0.33 + 0.10 * v - 0.05 * (1 - v) ** 2) for u in (0.5,) for v in np.linspace(0, 1, 7)], 0.008, "metal", "#cfd2cf", 5, gloss=0.8)
        t.add(bx(-0.17, 0.17, 0.262, 0.285, -0.16, 0.36, dk, 0.008), "metal"); [t.stick((x, 0.288, -0.13), (x, 0.288, 0.33), 0.014, 0.006, "metal", "#8f9391", 0.002, tone=0) for x in (-0.12, -0.04, 0.04, 0.12)]
        # saddle for two who like each other
        P = np.array([[((u * 2 - 1) * (0.115 + 0.03 * math.sin(k * 3.0)) * (1 if k < 0.96 else 0.8), 0.735 + 0.05 * k - 0.055 * abs(u * 2 - 1) ** 2.6 + 0.012 * math.sin(k * 9), -0.16 - 0.62 * k) for u in np.linspace(0, 1, 9)] for k in np.linspace(0, 1, 9)]); P[0, :, 1] -= 0.045; P[-1, :, 1] -= 0.05; t.add(sheet(P, colour("#7b4a30")), "cloth", both=True, gloss=0.4); t.add(bx(-0.11, 0.11, 0.665, 0.70, -0.76, -0.19, dk, 0.012), "metal")
        for u in (0.13, 0.87):
            t.tube([P[i][int(round(u * 8))] + V(0, 0.003, 0) for i in range(9)], 0.004, "cloth", CREAM, 4)
        # front fork, guard, lamp, bars
        for s in (-1, 1):
            t.tube(smoothline([(s * 0.055, R, zf), (s * 0.06, 0.45, 0.555), (s * 0.045, 0.66, 0.475)], 4), 0.018, "metal", "#c9cccb", 7, gloss=0.7); t.rod((s * 0.058, R + 0.05, zf - 0.012), (s * 0.06, 0.43, 0.56), 0.026, "metal", c, 8, gloss=0.6)
        P = arc((0, R, zf), R + 0.045, 0.1, 2.5, 12, (0, 0, 1), (0, 1, 0)); nn = unit(P - (0, R, zf)); t.add(sheet(np.stack([P - V(0.075, 0, 0) - nn * 0.05, P - V(0.055, 0, 0) - nn * 0.008, P, P + V(0.055, 0, 0) - nn * 0.008, P + V(0.075, 0, 0) - nn * 0.05], 1), colour(c)), "metal", both=True, gloss=0.75)
        t.rod((0, 0.60, 0.48), (0, 0.90, 0.40), 0.028, "metal", c, 9, gloss=0.6); t.add(aim(lathe([(0, 0), (0.05, 0.006), (0.075, 0.035), (0.085, 0.10), (0.088, 0.125), (0.078, 0.13)], 14, colour(c), crease=50), (0, 0.875, 0.40), (0, 0.865, 1.4)), "metal", gloss=0.75); t.add(aim(lathe([(0, 0.012), (0.045, 0.008), (0.078, 0)], 14, colour("#fff4d2")), (0, 0.874, 0.528), (0, 0.86, 1.5)), "plaster", gloss=1.0, raw=True); t.add(aim(torus(0.081, 0.007, colour("#d5d8d6"), n=18, k=5), (0, 0.874, 0.53), (0, 0.864, 1.5)), "metal", gloss=0.8)
        for s in (-1, 1):
            t.tube(smoothline([(0, 0.93, 0.385), (s * 0.12, 0.965, 0.38), (s * 0.24, 0.985, 0.33), (s * 0.31, 0.97, 0.25)], 4), 0.013, "metal", "#c9cccb", 7, gloss=0.7); t.rod((s * 0.27, 0.981, 0.30), (s * 0.325, 0.966, 0.225), 0.018, "metal", TAR, 8); t.tube([(s * 0.23, 0.975, 0.36), (s * 0.32, 0.955, 0.285)], 0.006, "metal", "#c9cccb", 5, gloss=0.7)
        t.tube([(-0.2, 0.98, 0.345), (-0.24, 1.1, 0.33)], 0.005, "metal", "#c9cccb", 5); t.add(aim(lathe([(0, 0), (0.045, 0.004), (0.048, 0.012), (0.04, 0.016)], 12, colour("#c9cccb")), (-0.245, 1.13, 0.325), (-0.245, 1.13, 1.3)), "metal", gloss=0.8); t.add(aim(lathe([(0, 0.0), (0.043, 0.0)], 12, colour("#a9c4cc")), (-0.245, 1.13, 0.324), (-0.245, 1.13, -1.3)), "metal", gloss=1.0)
        # engine, exhaust, stand, back lamp, plate
        t.add(bx(-0.07, 0.07, 0.2, 0.36, -0.36, -0.12, "#9a9d99", 0.03), "metal", gloss=0.4); [t.add(bx(-0.055, 0.055, 0.345 + 0.018 * i, 0.352 + 0.018 * i, -0.2, -0.08, "#a9aca8", 0.002), "metal") for i in range(4)]; t.tube(smoothline([(0.08, 0.27, -0.1), (0.12, 0.2, -0.16), (0.125, 0.19, -0.4), (0.125, 0.215, -0.86)], 4), [0.014] * 6 + [0.024, 0.03, 0.03, 0.03, 0.03, 0.03, 0.022], "metal", "#b9bcba", 8, gloss=0.6)
        t.add(bx(-0.05, 0.05, 0.50, 0.54, -0.905, -0.86, RED, 0.012), "plaster", gloss=0.9); t.add(bx(-0.07, 0.07, 0.38, 0.47, -0.90, -0.885, "#f2efe6", 0.003), "metal", raw=True); stencil(t, [((-0.045, -0.015), (-0.045, 0.02)), ((-0.02, -0.015), (-0.005, 0.02)), ((-0.005, 0.02), (0.008, -0.015)), ((0.03, -0.015), (0.03, 0.02)), ((0.03, 0.02), (0.048, 0.02))], (0, 0.42, -0.90), np.diag([-1.0, 1, -1]), "#22324a", 0.007)
        for s in (-1, 1):
            t.tube(smoothline([(s * 0.13, 0.69, -0.74), (s * 0.14, 0.72, -0.82), (0, 0.735, -0.9)], 3), 0.008, "metal", "#c9cccb", 5, gloss=0.8); t.tube([(s * 0.134, 0.45, -0.5 + 0.08 * i) for i in range(1)] + [(s * 0.137, 0.45, -0.3)], 0.006, "metal", "#cfd2cf", 4, gloss=0.8)
    t.tube([(-0.02, 0.26, -0.05), (0.2, 0.0, 0.02)], 0.011, "metal", dk, 5); t.box(-0.13, 0.16, 0.05, 0.76, -0.86, -0.12, "metal"); t.box(-0.17, 0.19, 0.05, 0.29, -0.14, 0.36, "metal"); t.box(-0.19, 0.22, 0.29, 0.84, 0.34, 0.5, "metal"); t.box(-0.06, 0.08, 0.05, 0.6, 0.5, 0.88, "metal"); t.box(-0.3, 0.36, 0.86, 1.02, 0.24, 0.5, "metal")


@thing("moped_flak")
def moped_flak(t):
    """A load bed between two front wheels, the driver behind it. Everybody's grandfather had one."""
    c = "#f3efe4"; R = 0.22; dk = "#2a2c2d"; h = t.h; blue = "#e9e4d6"
    wheel(t, (0, 0.26, -0.78), 0.26, 0.042, 12, "#c8cbc9", "#1f1e1c", 0.045)
    for s in (-1, 1):
        wheel(t, (s * 0.40, R, 0.58), R, 0.045, 10, "#c8cbc9", "#1f1e1c", 0.045); P = arc((s * 0.40, R, 0.58), R + 0.04, 0.2, 2.9, 10, (0, 0, 1), (0, 1, 0)); t.add(sheet(np.stack([P - V(0.06, 0, 0), P + V(0.06, 0, 0)], 1), colour(c)), "metal", both=True, gloss=0.6)
        t.stick((s * 0.33, 0.40, 0.02), (s * 0.33, 0.40, 1.12), 0.035, 0.05, "metal", dk, 0.004, tone=0); t.stick((s * 0.475, 0.62, 0.03), (s * 0.475, 0.62, 1.13), 0.2, 0.022, "painted", c, 0.005, "#a98f66", up=(1, 0, 0))
    t.rod((-0.4, R, 0.58), (0.4, R, 0.58), 0.018, "metal", dk, 8)
    for i in range(6):
        x = -0.39 + 0.156 * i; t.stick((x, 0.495, 0.03), (x, 0.495, 1.13), 0.148, 0.024, "planks", "#d9c8ac", 0.004, tone=0.1)
    for z in (0.04, 1.12):
        t.stick((-0.485, 0.62, z), (0.485, 0.62, z), 0.2, 0.022, "painted", c, 0.005, "#a98f66", up=(0, 0, 1))
    for s in (-1, 1):
        for z in (0.06, 1.1):
            t.stick((s * 0.478, 0.44, z), (s * 0.478, 0.735, z), 0.05, 0.034, "metal", dk, 0.004, up=(1, 0, 0), tone=0)
    T_ = lambda a, b, r=0.02, k=c: t.rod(a, b, r, "metal", k, 8, gloss=0.55)
    t.tube(smoothline([(0, 0.44, 0.06), (0, 0.34, -0.12), (0, 0.33, -0.35), (0, 0.46, -0.52), (0, 0.74, -0.58)], 4), 0.027, "metal", c, 8, gloss=0.55)
    for s in (-1, 1):
        T_((s * 0.055, 0.26, -0.78), (s * 0.04, 0.34, -0.36), 0.014); T_((s * 0.055, 0.26, -0.78), (s * 0.05, 0.66, -0.62), 0.013)
    t.add(grid(lambda u, v: ((u * 2 - 1) * (0.13 - 0.045 * v), 0.845 - 0.05 * abs(u * 2 - 1) ** 2.4 + 0.02 * (v - 0.4) ** 2 * 4, -0.80 + 0.36 * v), 8, 6, "#5a3a28"), "cloth", both=True, gloss=0.4); t.tube([(0.05 * s, 0.77, -0.68) for s in (-1, 1)], 0.03, "metal", dk, 7); t.add(ball(0.13, colour(c), sides=14, rings=8, at=(0, 0.60, -0.33), squash=(0.72, 0.62, 1.5)), "metal", gloss=0.75); t.add(lathe([(0, 0.0), (0.03, 0), (0.03, 0.015), (0, 0.02)], 10, colour("#c9cccb")).at(0, 0.675, -0.27), "metal", gloss=0.8)
    T_((0, 0.50, -0.02), (0, 0.98, -0.10), 0.016, "#c9cccb")
    for s in (-1, 1):
        t.tube(smoothline([(0, 0.98, -0.10), (s * 0.14, 1.0, -0.10), (s * 0.28, 1.01, -0.2), (s * 0.32, 0.99, -0.32)], 4), 0.013, "metal", "#c9cccb", 7, gloss=0.7); t.rod((s * 0.305, 0.998, -0.27), (s * 0.325, 0.985, -0.38), 0.019, "metal", TAR, 8)
    for s in (-1, 1):
        t.add(aim(lathe([(0, 0), (0.045, 0.006), (0.06, 0.05), (0.055, 0.055)], 12, colour(c), crease=50), (s * 0.36, 0.42, 1.12), (s * 0.36, 0.42, 2)), "metal", gloss=0.7); t.add(aim(lathe([(0, 0.004), (0.054, 0)], 12, colour("#fff4d2")), (s * 0.36, 0.42, 1.174), (s * 0.36, 0.42, 2)), "plaster", gloss=1.0, raw=True)
    t.add(bx(-0.08, 0.08, 0.17, 0.33, -0.44, -0.16, "#9a9d99", 0.03), "metal", gloss=0.4); t.tube(smoothline([(0.09, 0.24, -0.16), (0.12, 0.16, -0.3), (0.12, 0.17, -0.9)], 4), [0.013] * 4 + [0.026] * 4 + [0.02], "metal", "#b9bcba", 7, gloss=0.6); P = arc((0, 0.26, -0.78), 0.305, 0.5, 3.0, 10, (0, 0, 1), (0, 1, 0)); t.add(sheet(np.stack([P - V(0.055, 0, 0), P + V(0.055, 0, 0)], 1), colour(c)), "metal", both=True, gloss=0.6); t.add(bx(-0.035, 0.035, 0.46, 0.5, -1.1, -1.06, RED, 0.01), "plaster", gloss=0.9)
    with t.at(-0.18, 0.507, 0.4, yaw=0.12):
        k = (t.pts, t.fcs, t.fab); crate_shape(t, 0.46, 0.26, 0.36, "#e6cc9c", 3); t.pts, t.fcs, t.fab = k
    t.tube(curl((0.24, 0.52, 0.75), 0.13, 0.06, 0, 3.2, 40, (1, 0, 0), (0, 0, 1)), 0.012, "rope", "#e6d2a8", 5)
    n = len(t.pts); t.pts, t.fcs, t.fab = [], [], []; t.box(-0.5, 0.5, 0.36, 0.51, 0.02, 1.14); t.box(-0.5, 0.5, 0.5, 0.72, 0.02, 0.06); t.box(-0.5, 0.5, 0.5, 0.72, 1.1, 1.14); t.box(-0.5, -0.46, 0.5, 0.72, 0.02, 1.14); t.box(0.46, 0.5, 0.5, 0.72, 0.02, 1.14); t.box(-0.46, -0.34, 0.03, 0.38, 0.38, 0.78, "metal"); t.box(0.34, 0.46, 0.03, 0.38, 0.38, 0.78, "metal"); t.box(-0.1, 0.1, 0.05, 0.83, -1.05, -0.46, "metal"); t.box(-0.09, 0.09, 0.2, 0.68, -0.46, 0.02, "metal"); t.box(-0.33, 0.33, 0.92, 1.03, -0.38, -0.08, "metal")


@thing("kick_scooter")
def kick_scooter(t):
    for z in (-0.42, 0.43):
        wheel(t, (0, 0.1, z), 0.1, 0.013, 8, "#c94f3a", "#2a2825", 0.02)
    t.stick((0, 0.125, -0.4), (0, 0.125, 0.27), 0.13, 0.026, "planks", "#e2cfae", 0.006, "#c94f3a"); t.tube(smoothline([(0, 0.11, 0.2), (0, 0.17, 0.32), (0, 0.24, 0.36)], 4), 0.013, "metal", RED, 6)
    for s in (-1, 1):
        t.rod((s * 0.03, 0.1, 0.43), (s * 0.02, 0.26, 0.37), 0.008, "metal", RED, 5); t.stick((s * 0.03, 0.1, -0.42), (s * 0.03, 0.12, -0.3), 0.012, 0.02, "metal", RED, tone=0); t.rod((s * 0.02, 0.905, 0.27), (s * 0.21, 0.92, 0.245), 0.010, "metal", "#c9cccb", 6); t.rod((s * 0.12, 0.912, 0.257), (s * 0.23, 0.922, 0.243), 0.015, "metal", TAR, 7)
    t.rod((0, 0.24, 0.375), (0, 0.92, 0.26), 0.013, "metal", RED, 7); t.stick((0.04, 0.11, -0.1), (0.13, 0.0, -0.06), 0.014, 0.01, "metal", IRON, tone=0)


# ======================================================================
# by the door, on the line, on the roof
# ======================================================================
@thing("letter_box")
def letter_box(t):
    c = "#f2ecdf"; t.stick((0, -0.4, 0), (0, 1.0, 0), 0.075, 0.075, "timber", "#c9b18a", 0.008, "#e2cfa8", up=(0, 0, 1)); t.stick((0, 0.985, -0.12), (0, 0.985, 0.13), 0.08, 0.06, "timber", "#c9b18a", 0.006); t.stick((0, 0.68, 0.03), (0, 0.93, 0.14), 0.045, 0.045, "timber", "#c9b18a", 0.005, up=(1, 0, 0))
    o = [(-0.105, 0), (0.105, 0)] + [(0.105 * math.cos(a), 0.13 + 0.105 * math.sin(a)) for a in np.linspace(0, math.pi, 11)]; t.add(extrude(o, 0.42, None, (0, 1.018, -0.22), colour(c), 0.006), "metal", gloss=0.5); o2 = [(x * 1.05, y * 1.03 - 0.002) for x, y in o]; t.add(extrude(o2, 0.02, None, (0, 1.018, 0.196), colour(c), 0.004), "metal", gloss=0.5)
    t.add(bx(-0.03, 0.03, 1.175, 1.195, 0.216, 0.235, IRON, 0.004), "metal"); t.stick((0.112, 1.09, 0.02), (0.112, 1.30, 0.02), 0.014, 0.005, "metal", RED, 0.001, up=(1, 0, 0), tone=0); t.stick((0.112, 1.275, 0.045), (0.112, 1.275, -0.0), 0.05, 0.005, "metal", RED, 0.001, up=(1, 0, 0), tone=0); t.rod((0.1, 1.095, 0.02), (0.118, 1.095, 0.02), 0.01, "metal", IRON, 7)
    t.add(bx(-0.06, 0.05, 1.145, 1.15, 0.1, 0.262, PAPER, 0.001), "plaster"); t.nails([(0, 0.8, 0.039), (0, 0.9, 0.039)]); t.box(-0.05, 0.05, 0, 1.0, -0.05, 0.05); t.box(-0.11, 0.11, 1.0, 1.25, -0.22, 0.22, "metal")


@thing("letter_box_wall")
def letter_box_wall(t):
    c = "#e2b23a"; t.foot = 0; t.add(bx(-0.165, 0.165, -0.24, 0.17, 0.0, 0.17, c, 0.016), "metal", gloss=0.5); o = [(0.0, 0.0), (0.21, 0.0), (0.21, 0.02), (0.0, 0.085)]; t.add(loft([[(x, 0.168 + y, z) for z, y in o] for x in (-0.18, 0.18)], c, True, 25, (True, True)), "metal", gloss=0.5)
    t.add(bx(-0.12, 0.12, 0.105, 0.128, 0.164, 0.174, "#1c1a17", 0.002), "metal", raw=True); t.add(bx(-0.13, 0.13, 0.128, 0.14, 0.166, 0.196, c, 0.004), "metal", gloss=0.5); t.add(bx(-0.12, 0.12, -0.2, 0.06, 0.168, 0.176, "#e8bc48", 0.004), "metal", gloss=0.5)
    P = [(0.055 * math.cos(a), -0.04 + 0.05 * math.sin(a) - 0.02, 0.1775) for a in np.linspace(0.5, math.pi - 0.2, 9)]; t.tube([(-0.075, -0.06, 0.178), (0.075, -0.06, 0.178), (0.075, 0.02, 0.178), (-0.075, 0.02, 0.178), (-0.075, -0.06, 0.178)], 0.004, "metal", NAVY, 4, raw=True); t.tube([(-0.075, 0.02, 0.178), (0, -0.03, 0.178), (0.075, 0.02, 0.178)], 0.004, "metal", NAVY, 4, raw=True)      # an envelope
    t.add(aim(lathe([(0, 0), (0.012, 0), (0.011, 0.004), (0, 0.005)], 9, colour(IRON)), (0.09, -0.15, 0.175), (0.09, -0.15, 1)), "metal"); t.add(bx(-0.06, 0.06, -0.165, -0.115, 0.175, 0.178, "#f4efe2", 0.001), "plaster", raw=True); [t.add(bx(-0.05, 0.05 - 0.02 * i, -0.128 - 0.012 * i, -0.124 - 0.012 * i, 0.178, 0.1785, "#4a4238", 0.0002), "plaster", raw=True) for i in range(3)]


@thing("bin")
def bin_(t):
    n = 16; h = t.h; t.add(lathe([(0, 0.05), (0.155, 0.05), (0.175, 0.86), (0.165, 0.86), (0.15, 0.3), (0, 0.29)], 14, colour("#5b6460")), "metal", both=True)
    for i in range(n):
        a = TAU * i / n; d = V(math.sin(a), 0, math.cos(a)); t.stick(d * 0.178 + V(0, 0.05, 0), d * 0.205 + V(0, 0.83, 0), 0.058, 0.02, "timber", "#d6b98e" if i != 5 else "#f0d7ab", 0.005, up=d, tone=0.09)
    for y, r in ((0.16, 0.196), (0.72, 0.215)):
        t.add(lathe([(r - 0.002, y - 0.018), (r + 0.002, y - 0.016), (r + 0.002, y + 0.016), (r - 0.002, y + 0.018)], 16, colour(IRON)), "metal")
    t.add(lathe([(0.166, 0.845), (0.225, 0.845), (0.23, 0.852), (0.225, 0.868), (0.17, 0.872), (0.166, 0.845)], 18, colour("#2f4a43")), "metal", gloss=0.4)
    for i in range(3):
        a = TAU * i / 3 + 0.3; t.stick((math.sin(a) * 0.14, 0, math.cos(a) * 0.14), (math.sin(a) * 0.14, 0.06, math.cos(a) * 0.14), 0.05, 0.05, "metal", IRON, tone=0)
    t.add(extrude([(-0.1, -0.07), (0.09, -0.08), (0.11, 0.06), (-0.08, 0.08)], 0.004, RX(-1.0) @ RY(0.3), (0.03, 0.80, 0.02), colour(PAPER), 0.001), "plaster"); t.rod((-0.08, 0.66, 0.02), (-0.05, 0.88, 0.06), 0.03, "plaster", "#3f7a4a", 8, 0.028, gloss=1.0); t.drum(0.215, 0, 0.87, "wood", sides=8)


@thing("bin_ash")
def bin_ash(t):
    c = TINNY; pr = [(0, 0.015), (0.18, 0.015), (0.185, 0.0), (0.192, 0.004)]; ys = np.linspace(0.05, 0.60, 12); pr += [(0.195 + 0.028 * (y / 0.6) + (0.004 if i % 2 else 0), y) for i, y in enumerate(ys)] + [(0.232, 0.62), (0.232, 0.635), (0.22, 0.638), (0.186, 0.5), (0.165, 0.06), (0, 0.05)]; g = lathe(pr, 18, colour(c)); g.p[:, 0] -= 0.03 * np.exp(-((g.p[:, 1] - 0.3) / 0.1) ** 2 - ((np.arctan2(g.p[:, 0], g.p[:, 2]) - 0.8) / 0.3) ** 2); t.add(g, "metal", gloss=0.35)
    with t.at(0.028, 0.655, 0.02, M=RZ(-0.13) @ RX(0.05)):
        t.add(lathe([(0.24, -0.025), (0.247, -0.02), (0.243, 0.006), (0.2, 0.03), (0.1, 0.055), (0.0, 0.06)], 18, colour("#c5c8c2")), "metal", both=True, gloss=0.4); t.tube(smoothline([(-0.05, 0.055, 0), (-0.045, 0.09, 0), (0.045, 0.09, 0), (0.05, 0.055, 0)], 3), 0.007, "metal", "#8f9391", 6)
    for s in (-1, 1):
        t.tube(smoothline([(s * 0.21, 0.46, -0.05), (s * 0.255, 0.44, -0.035), (s * 0.255, 0.44, 0.035), (s * 0.21, 0.46, 0.05)], 3), 0.007, "metal", "#8f9391", 6)
    t.drum(0.225, 0, 0.72, "metal", sides=8)


def peg(t, x, y, z=0.0):
    t.stick((x - 0.004, y - 0.035, z + 0.002), (x + 0.003, y + 0.03, z), 0.011, 0.018, "timber", OAK, 0.002, up=(0, 0, 1))


def hung(t, x0, x1, y0, drop, col, seed=0, stripes=None, gather=0.02, hem=None, n=10, m=8, sway=0.55, dip=None, both_sides=False, taper=0.0):
    """Something flat on the line, from x0 to x1, its top at y0(x)."""
    h = t.h; w = x1 - x0
    def f(u, v):
        x = x0 + w * (u * (1 - taper * v) + taper * v / 2); fold = gather * (0.4 + v) * (math.sin(u * w * 13 + seed) + 0.5 * math.sin(u * w * 27 + seed * 2 + v * 2)); return (x, y0(x0 + w * u) - drop * v - 0.012 * math.sin(math.pi * u) * v, fold + 0.03 * math.sin(v * 2.4 + seed) * v)
    # each stripe a piece by itself: a colour for every point is lost where the packer leaves points out
    if stripes is not None:
        k = stripes[2]; cut = np.linspace(0, 1, k + 1); parts = [(cut[i], cut[i + 1], stripes[0] if i % 2 == 0 else col) for i in range(k)]
    else:
        parts = [(0.0, 1.0 if hem is None else 0.93, col)] + ([] if hem is None else [(0.93, 1.0, hem)])
    for a, b, k in parts:
        if stripes is not None and stripes[1]:
            t.add(grid(lambda u, v, a=a, b=b: f(a + (b - a) * u, v), max(1, round(n * (b - a))), m, k, lambda u, v: sway * v ** 1.3), "cloth", both=True)
        else:
            t.add(grid(lambda u, v, a=a, b=b: f(u, a + (b - a) * v), n, max(1, round(m * (b - a))), k, lambda u, v, a=a, b=b: sway * (a + (b - a) * v) ** 1.3), "cloth", both=True)
    if both_sides:
        def b(u, v):
            q = V(*f(u, v * 0.55)); return q + V(0, 0, -0.016 - 0.02 * v)
        t.add(grid(b, n, 4, col, lambda u, v: sway * 0.5 * v), "cloth", both=True)


def shirt(t, x, y, col, seed=0, s=1.0, sway=0.5, upside=True, sleeves=True, stripe=None, collar=None, y_of=None, short=0.24):
    """A shirt with its hem on the line (upside) or its shoulders on a hanger."""
    c = colour(col); W, H = 0.27 * s, 0.66 * s; k = -1 if not upside else 1
    prof = lambda v: W * (0.95 + 0.05 * v) if v < 0.72 else W * (1.0 - 0.02 * (v - 0.72)) if v < 0.93 else W * (1 - 1.6 * (v - 0.93) / 0.07 * 0.35)
    def f(u, v, o):                   # v 0: hem, 1: shoulders
        a = u * 2 - 1; px = a * prof(v); ff = 0.016 * math.sin(a * 7 + seed + v * 2) * (0.3 + v if upside else 1.3 - v); return (x + px, y + (-H * v if upside else -H * (1 - v)), o * 0.022 * (1 - a * a) + ff)
    for o in (1, -1):
        w_ = lambda u, v: sway * (v if upside else (1 - v) * 0.6); t.add(striped(lambda u, v: f(u, v, o), 6, np.linspace(0, 1, 12), [colour(stripe) if i % 2 == 0 else c for i in range(11)], "v", 1, w_) if stripe else grid(lambda u, v: f(u, v, o), 6, 6, c * (1 if o > 0 else 0.9), w_), "cloth", both=True)
    if sleeves:
        for q in (-1, 1):
            def g(u, v):              # a tube, flat
                a0 = V(x + q * W * 0.86, y - H * (0.98 if upside else 0.03), 0); hang = V(q * 0.55, -1.0 if upside else -1.0, 0.0); hang = unit(hang) * short * s; across = V(q * 0.0, 0.17 * s * (1 if upside else -1), 0); p = a0 + across * (u - 0.0) + hang * v; return p + V(0, 0, 0.012 * math.sin(u * 6 + seed + q) * (1 + v))
            t.add(grid(g, 4, 4, c * 0.95, lambda u, v: sway * (0.8 if upside else 0.3) * (0.6 + 0.5 * v)), "cloth", both=True)
    if collar:
        yy = y - H * (1.0 if upside else 0.0); t.add(grid(lambda u, v: (x + (u * 2 - 1) * 0.07 * s, yy + 0.035 * s * (v - 0.5) * (1 if not upside else -1) + 0.015 * abs(u * 2 - 1), 0.03), 6, 2, colour(collar), lambda u, v: sway * (1 if upside else 0)), "cloth", both=True)


def trousers(t, x, y, col, s=1.0, seed=0, long=0.92, sway=0.55):
    c = colour(col); W = 0.2 * s
    for q in (-1, 1):
        for o in (1, -1):
            t.add(grid(lambda u, v: (x + q * (W * (1 - u) * (1 - 0.0 * v)) * 0.98 + q * 0.055 * s * v * 1.0, y - long * s * v, o * 0.02 * math.sin(math.pi * u) + 0.018 * math.sin(v * 5 + seed + q) * v), 5, 9, c * (1 if o > 0 else 0.88), lambda u, v: sway * v ** 1.2), "cloth", both=True)
    t.add(grid(lambda u, v: (x + (u * 2 - 1) * W * 1.0, y + 0.004 - 0.045 * v, 0.024), 6, 1, c * 0.8), "cloth", both=True)


def wash_line(t, kind):
    t.foot = 0; t.dirt = 0; t.noise = 0.03; L = 5.0; drop = 0.13; Y = lambda x: -drop * (1 - (2 * x / L) ** 2); h = t.h; t.tube([(x, Y(x), 0) for x in np.linspace(-L / 2, L / 2, 17)], 0.0045, "rope", "#efe9da", 4, cap=False)
    for s in (-1, 1):
        t.add(torus(0.02, 0.004, colour(IRON), n=10, k=4, at=(s * (L / 2 + 0.008), 0, 0), M=RX(math.pi / 2)), "metal")
    def P(*xs):
        for x in xs:
            peg(t, x, Y(x))
    if kind == "a":
        hung(t, -2.2, -0.75, Y, 1.02, "#f6f3ea", 0.3, None, 0.026, None, 14, 9, 0.6, both_sides=True); hung(t, -0.6, 0.72, Y, 0.92, "#cfe0e2", 1.7, None, 0.03, "#8fb7bd", 14, 9, 0.6); hung(t, 0.86, 1.36, Y, 0.62, "#f4e6cf", 2.9, (CORAL, False, 9), 0.016, None, 7, 18, 0.5); hung(t, 1.5, 2.2, Y, 0.98, "#f6f3ea", 4.4, None, 0.024, None, 9, 9, 0.6, both_sides=True); P(-2.17, -1.48, -0.78, -0.57, 0.06, 0.69, 0.89, 1.33, 1.53, 2.17)
    elif kind == "b":
        shirt(t, -1.95, Y(-1.95), "#e9e4d6", 0.2, 1.0, stripe="#5d8fb0"); trousers(t, -1.3, Y(-1.3), "#3d5a78", 1.0, 1.1); shirt(t, -0.62, Y(-0.62), CORAL, 2.0, 0.98, collar="#f4ead8"); hung(t, -0.18, 0.62, lambda x: Y(x), 1.02, "#e9b94c", 3.1, None, 0.034, "#f4ead8", 10, 10, 0.7, taper=-0.28); trousers(t, 1.12, Y(1.12), "#c7b392", 0.92, 0.4, 0.5); shirt(t, 1.86, Y(1.86), "#7fae94", 3.3, 1.02); P(-2.18, -1.72, -1.47, -1.13, -0.86, -0.38, -0.12, 0.56, 0.96, 1.28, 1.62, 2.1)
    else:
        hung(t, -2.25, -1.62, Y, 0.62, "#f3ead6", 0.8, (SEA, False, 7), 0.015, None, 7, 14, 0.45); hung(t, -1.5, -0.98, Y, 0.55, "#e6a58c", 2.0, None, 0.014, "#f4ead8", 6, 8, 0.45); shirt(t, -0.62, Y(-0.62), "#f0c95c", 1.4, 0.6, short=0.16); hung(t, 0.92, 1.5, Y, 0.6, "#dfe9e4", 3.6, ("#d9735a", True, 6), 0.016, None, 12, 7, 0.45); hung(t, 1.66, 2.2, Y, 0.5, "#8fb7bd", 5.1, None, 0.014, None, 6, 7, 0.45); P(-2.22, -1.65, -1.47, -1.0, -0.76, -0.48, 0.95, 1.47, 1.69, 2.17)
        for i, (x, c) in enumerate(((-0.22, "#d2472f"), (-0.08, "#d2472f"), (0.1, "#e8e2d2"), (0.24, "#e8e2d2"), (0.45, "#35566f"), (0.68, "#e9b94c"))):       # one sock has lost the other
            with t.at(x, Y(x), 0, yaw=h.g(0.5)):
                q = lambda u, v, o: (0.042 * (u * 2 - 1) + (0.0 if v < 0.62 else (v - 0.62) * 0.26 * (1 if i % 2 else -1)), -0.24 * min(v, 0.78) - 0.02 * max(0, v - 0.78), o * 0.014 * math.sin(math.pi * u)); [t.add(grid(lambda u, v: q(u, v, o), 4, 7, c, lambda u, v: 0.4 * v), "cloth", both=True) for o in (1, -1)]
            P(x)


thing(washing_line_a=dict(kind="a"), washing_line_b=dict(kind="b"), washing_line_c=dict(kind="c"))(wash_line)


def hanger(t, x, y, z=0.0, yaw=0.0):
    with t.at(x, y, z, yaw=yaw):
        t.tube(smoothline([(0.02, -0.005, 0), (0.022, 0.03, 0), (0.0, 0.048, 0), (-0.02, 0.03, 0), (0.0, 0.005, 0), (0.0, -0.045, 0)], 2), 0.0028, "metal", "#9a9d9b", 3, cap=False); t.tube(smoothline([(-0.2, -0.115, 0), (-0.1, -0.075, 0), (0, -0.045, 0), (0.1, -0.075, 0), (0.2, -0.115, 0)], 2), 0.009, "timber", OAK, 4)


@thing("clothes_rack")
def clothes_rack(t):
    c = "#2a2f31"; H = 1.55
    for s in (-1, 1):
        t.rod((s * 0.6, 0.05, 0), (s * 0.6, H, 0), 0.014, "metal", c, 8); t.rod((s * 0.6, 0.06, -0.24), (s * 0.6, 0.06, 0.24), 0.014, "metal", c, 8)
        for z in (-0.22, 0.22):
            t.add(ball(0.028, colour(TAR), sides=8, rings=5, at=(s * 0.6, 0.028, z)), "metal")
    t.rod((-0.64, H, 0), (0.64, H, 0), 0.014, "metal", c, 8); t.rod((-0.6, 0.12, 0), (0.6, 0.12, 0), 0.01, "metal", c, 7); cols = [("#e8694a", None), ("#f1ead9", "#6d93a8"), ("#2f6f7a", None), ("#eec05a", None), ("#f1ead9", None), ("#7d9f6a", "#e9e4d0"), ("#c98a9a", None)]
    for i, (a, b) in enumerate(cols):
        x = -0.48 + 0.155 * i; yaw = math.pi / 2 + t.h.g(0.16)
        with t.at(x, H - 0.045, 0, yaw=yaw):
            hanger(t, 0, 0); k = t.dirt; t.dirt = 0; shirt(t, 0, -0.10, a, i * 1.3, 0.92, 0.12, False, True, b, "#f4ead8" if i % 2 else None, short=0.26); t.dirt = k
    t.box(-0.64, 0.64, H - 0.03, H + 0.02, -0.03, 0.03, "metal"); t.box(-0.63, -0.57, 0, H, -0.03, 0.03, "metal"); t.box(0.57, 0.63, 0, H, -0.03, 0.03, "metal")


@thing("mirror")
def mirror(t):
    with t.at(0, 0.03, 0.06, M=RX(-0.09)):
        c = "#d7b27c"; H = 1.68; o = [(-0.27, 0.05), (0.27, 0.05), (0.27, H - 0.16)] + [(0.27 * math.cos(a), H - 0.16 + 0.14 * math.sin(a)) for a in np.linspace(0, math.pi, 11)[1:-1]] + [(-0.27, H - 0.16)]
        q = lambda k, z: [(x * k, 0.05 + (y - 0.05) * (1 + (k - 1) * 0.6) - (k - 1) * 0.3, z) for x, y in o]; t.add(loft([q(1.13, -0.018), q(1.13, 0.012), q(1.10, 0.022), q(1.03, 0.018), q(1.0, 0.006)], c, True, 30), "timber", along=(0, 1, 0)); t.add(plate(q(1.13, -0.018)[::-1], (0, 0, -1), "#8a6a4a"), "timber"); t.add(plate(q(1.01, 0.004), (0, 0, 1), "#a9bfc9"), "plaster", raw=True, gloss=1.0); t.glass(plate(q(1.01, 0.0055), (0, 0, 1), "#ffffff"), "#dfeaec")
        t.add([Geo([(-0.2, 0.5, 0.0048), (-0.02, 1.3, 0.0048), (0.06, 1.3, 0.0048), (-0.12, 0.5, 0.0048)], [(0, 1, 2), (0, 2, 3)], (0, 0, 1), colour("#c9d8de"))], "plaster", raw=True, gloss=1.0)
        for s in (-1, 1):
            t.add(ball(0.03, colour(BRASS), sides=8, rings=5, at=(s * 0.33, 0.86, 0.0)), "metal", gloss=0.7)
    for s in (-1, 1):
        t.stick((s * 0.335, 0.02, -0.21), (s * 0.335, 0.9, 0.0), 0.035, 0.03, "timber", "#c9a470", 0.005, up=(1, 0, 0)); t.stick((s * 0.335, 0.02, 0.21), (s * 0.335, 0.9, 0.0), 0.035, 0.03, "timber", "#c9a470", 0.005, up=(1, 0, 0))
    t.box(-0.31, 0.31, 0, 1.7, -0.04, 0.06, "glass")


def mast(t, H, r=0.017, col="#8f9493"):
    t.rod((0, -0.5, 0), (0, H, 0), r, "metal", col, 7); t.foot = 0; t.add(lathe([(0.08, -0.02), (0.075, 0.01), (0.03, 0.05), (r, 0.09)], 10, colour("#6d6f6d")), "metal")


@thing("aerial_a")
def aerial_a(t):
    mast(t, 1.66); c = "#b9bdbb"; t.rod((0, 1.52, -0.55), (0, 1.56, 0.62), 0.009, "metal", c, 6)
    for i, (z, w) in enumerate(((-0.5, 0.5), (-0.36, 0.42), (-0.22, 0.4), (-0.06, 0.37), (0.12, 0.34), (0.3, 0.31), (0.46, 0.28), (0.58, 0.26))):
        y = 1.54 + 0.034 * z; k = 0.12 if i == 5 else 0.0; t.rod((-w, y - k * 0.6, z), (0, y, z), 0.0045, "metal", c, 5); t.rod((0, y, z), (w, y + k, z + (0.05 if i == 5 else 0)), 0.0045, "metal", c, 5)
    t.tube(smoothline([(0.02, 1.5, -0.05), (0.03, 1.2, 0.02), (0.02, 0.7, 0.02), (0.05, 0.1, 0.05), (0.2, 0.01, 0.12)], 4), 0.004, "rope", TAR, 4); [t.add(lathe([(0.021, y - 0.012), (0.021, y + 0.012)], 7, colour("#d8d2c2")), "cloth") for y in (0.5, 1.1)]


@thing("aerial_b")
def aerial_b(t):
    c = "#a9adab"; t.tube(smoothline([(0, -0.5, 0), (0, 0.5, 0), (0.015, 1.0, 0), (0.07, 1.36, 0.02)], 4), 0.014, "metal", "#8f9493", 7); t.foot = 0; t.add(lathe([(0.08, -0.02), (0.075, 0.01), (0.03, 0.05), (0.014, 0.09)], 10, colour("#6d6f6d")), "metal")
    for y, w, d in ((1.18, 0.42, 0.0), (0.98, 0.34, 0.06)):
        t.tube(smoothline([(-w, y + 0.05, d), (-0.1, y, 0.01), (0.03, y, 0.0), (w * 0.8, y + 0.02, -d), (w, y + 0.12, -d)], 3), 0.005, "metal", c, 5)
    L = []                            # a coat hanger, and it works
    t.tube(smoothline([(0.02, 1.1, 0.02), (-0.16, 1.32, 0.02), (0.06, 1.40, 0.02), (0.22, 1.28, 0.02), (0.04, 1.12, 0.02)], 4), 0.003, "metal", "#c2c6c4", 4); [t.add(torus(0.017, 0.004, colour("#d8c49a"), n=8, k=4, at=(0.012, y, 0)), "rope") for y in (1.08, 1.095, 1.11)]
    for s in (-1, 1):
        t.tube([(0, 0.85, 0), (s * 0.4, 0.0, 0.1)], 0.002, "metal", "#8f9493", 3)


@thing("dish")
def dish(t):
    mast(t, 0.55, 0.022); R = 0.4; n = 6; M = RX(-0.62); o = V(0, 0.55, 0.06)
    g = lathe([(R * k, 0.42 * R * k * k) for k in np.linspace(0, 1, n + 1)] + [(R * 1.02, 0.42 * R + 0.004), (R * 1.0, 0.42 * R - 0.012)] + [(R * k, 0.42 * R * k * k - 0.012) for k in np.linspace(1, 0, n + 1)][1:], 22, colour("#e6e4da"), crease=50); g.xf(RX(math.pi / 2)); g.xf(M, o); t.add(g, "metal", gloss=0.3)
    f = o + M @ V(0, 0, 0.42); t.rod(o + M @ V(0, -R * 0.92, 0.14), f, 0.008, "metal", "#8f9493", 6); [t.rod(o + M @ V(s * R * 0.75, R * 0.5, 0.13), f, 0.005, "metal", "#8f9493", 5) for s in (-1, 1)]; t.rod(f - M @ V(0, 0, 0.0), f + M @ V(0, 0, 0.07), 0.026, "metal", "#d8d5c8", 9); t.stick((0, 0.45, 0), (0, 0.58, 0.05), 0.06, 0.05, "metal", "#7d817f", tone=0)
    t.tube(smoothline([f, f + V(0, -0.2, -0.05), (0.03, 0.35, 0.1), (0.03, 0.05, 0.05), (0.15, 0.0, 0.1)], 4), 0.004, "rope", TAR, 4); t.leaves([blade((h_, 0.70 + 0.02 * i, -0.02), (0.3 * i - 0.3, 1, 0.2), 0.1, 0.012, "#a88f55", 0.8, 0, 2) for i, h_ in enumerate((0.0, 0.03, -0.03))], 0.2)


@thing("chimney_a")
def chimney_a(t):
    t.foot = 0.0; g = fine(bx(-0.32, 0.32, -0.6, 0.94, -0.24, 0.24, "#efe6d2", 0.02), 0.25); g.c *= (1 - 0.28 * smooth(0.5, 0.95, g.p[:, 1]) * (0.7 + 0.5 * vnoise(g.p * 5, 2)))[:, None]; t.add(g, "plaster_worn"); t.add(bx(-0.355, 0.355, 0.9, 0.96, -0.275, 0.275, "#e3d8c2", 0.014), "plaster"); t.add(bx(-0.2, 0.2, 0.955, 0.965, -0.12, 0.12, "#1a1613", 0.002), "plaster", raw=True)
    for x in (-0.29, 0.29):
        for z in (-0.2, 0.2):
            t.stick((x, 0.95, z), (x, 1.13, z), 0.105, 0.075, "brick", "#ffffff", 0.006, up=(0, 0, 1))
    t.add(bx(-0.375, 0.375, 1.125, 1.165, -0.3, 0.3, "#d9cdb8", 0.012), "concrete")
    for i in range(4):               # a hat of tiles, one pushed aside
        x = -0.27 + 0.18 * i
        for s in (-1, 1):
            a, b = V(x + (0.03 if (i, s) == (2, 1) else 0), 1.30, s * 0.02), V(x, 1.18, s * 0.315); n = unit(np.cross(b - a, V(1, 0, 0))) * -s; q = np.linspace(0, math.pi, 6); P = np.array([[p + V(math.cos(k) * 0.098, 0, 0) + n * math.sin(k) * 0.05 for k in q] for p in (a, b)]); t.add([sheet(P, t.h.tone(colour("#ffffff") * 0.93, 0.05)), sheet(P - n * 0.014, colour("#d9c4b4"))], "rooftile", both=True, along=(0, 0, 1))
    t.stick((-0.38, 1.315, 0), (0.38, 1.315, 0), 0.15, 0.045, "rooftile", "#f4e6da", 0.018); t.box(-0.34, 0.34, -0.5, 0.95, -0.26, 0.26, "plaster"); t.box(-0.375, 0.375, 0.95, 1.3, -0.3, 0.3, "tile")


@thing("chimney_b")
def chimney_b(t):
    t.foot = 0; H = 1.2; g = fine(bx(-0.26, 0.26, -0.6, H - 0.12, -0.26, 0.26, "#ffffff", 0.007), 0.3); g.c *= (1 - 0.35 * smooth(0.75, H, g.p[:, 1]))[:, None]; t.add(g, "brick")
    for y0, k in ((H - 0.13, 0.285), (H - 0.065, 0.31)):
        t.add(bx(-k, k, y0, y0 + 0.066, -k, k, "#e6d8d0", 0.006), "brick")
    t.add(bx(-0.27, 0.27, H - 0.002, H + 0.03, -0.27, 0.27, "#c9c0b2", 0.02), "concrete"); t.add(lathe([(0.15, H + 0.02), (0.125, H + 0.05), (0.11, H + 0.08), (0.1, H + 0.32), (0.125, H + 0.335), (0.125, H + 0.37), (0.1, H + 0.375), (0.085, H + 0.33), (0.08, H + 0.05)], 14, colour("#c07850")), "plaster"); t.add(lathe([(0.088, H + 0.3), (0, H + 0.3)], 10, colour("#14110f")), "plaster", raw=True)
    t.box(-0.26, 0.26, -0.5, H - 0.13, -0.26, 0.26, "stone"); t.box(-0.31, 0.31, H - 0.13, H + 0.02, -0.31, 0.31, "stone"); t.drum(0.11, H, H + 0.37, "stone", sides=6)


@thing("chimney_c")
def chimney_c(t):
    t.foot = 0; t.add(lathe([(0.10, -0.5), (0.10, 0.62), (0.106, 0.625), (0.106, 0.65), (0.10, 0.655), (0.10, 1.28), (0.107, 1.285), (0.107, 1.31), (0.09, 1.31), (0.085, 1.2), (0, 1.2)], 14, colour(TINNY)), "metal", gloss=0.3); t.add(lathe([(0.24, -0.05), (0.2, 0.0), (0.12, 0.09), (0.102, 0.12)], 14, colour("#8a8d8b")), "metal")
    for i in range(3):
        a = TAU * i / 3 + 0.4; t.stick((math.sin(a) * 0.1, 1.28, math.cos(a) * 0.1), (math.sin(a) * 0.13, 1.46, math.cos(a) * 0.13), 0.022, 0.004, "metal", "#8f9391", tone=0, up=(math.sin(a), 0, math.cos(a)))
    with t.at(0.0, 1.45, 0, M=RZ(0.06)):
        t.add(lathe([(0.165, 0), (0.168, 0.008), (0.09, 0.075), (0.02, 0.12), (0.012, 0.16), (0, 0.17)], 14, colour("#a9643f")), "metal", both=True)
    for s in ((-1, 0.3), (1, 0.3), (0, -1)):
        t.tube([(0, 1.0, 0), (s[0] * 0.6, -0.02, s[1] * 0.5)], 0.002, "metal", "#7d817f", 3, cap=False)
    t.drum(0.10, -0.3, 1.4, "metal", sides=6)


@thing("water_tank")
def water_tank(t):
    R, y0, y1 = 0.68, 1.18, 2.3; n = 20; h = t.h; t.foot = 0.1
    for x in (-0.48, 0.48):
        for z in (-0.48, 0.48):
            t.stick((x * 1.08, 0, z * 1.08), (x, y0 - 0.1, z), 0.11, 0.11, "timber", "#b99a74", 0.008, up=(0, 0, 1)); t.add(bx(x * 1.08 - 0.09, x * 1.08 + 0.09, -0.05, 0.04, z * 1.08 - 0.09, z * 1.08 + 0.09, "#b9b1a2", 0.012), "concrete")
        t.stick((x, y0 - 0.07, -0.7), (x, y0 - 0.07, 0.7), 0.1, 0.12, "timber", "#b99a74", 0.008)
    for s in (-1, 1):
        t.stick((-0.51, 0.2, s * 0.51), (0.49, 0.95, s * 0.49), 0.07, 0.035, "timber", "#c6a87f", 0.005, up=(0, 0, 1)); t.stick((s * 0.52, 0.95, -0.5), (s * 0.52, 0.2, 0.5), 0.07, 0.035, "timber", "#c6a87f", 0.005, up=(1, 0, 0))
    for i in range(7):
        x = -0.6 + 0.2 * i; w = math.sqrt(max(0.0, 0.74 ** 2 - x * x)); t.stick((x, y0 - 0.0, -w), (x, y0 - 0.0, w), 0.19, 0.03, "planks", "#d8c8ae", 0.004, tone=0.08)
    for i in range(n):
        a = TAU * i / n; d = V(math.sin(a), 0, math.cos(a)); t.stick(d * R + V(0, y0, 0), d * (R - 0.02) + V(0, y1, 0), TAU * R / n - 0.003, 0.03, "timber", "#cfae84" if i != 7 else "#eed3a6", 0.005, up=d, tone=0.1)
    for k in (0.06, 0.3, 0.6, 0.93):
        y = y0 + (y1 - y0) * k; r = R - 0.02 * k + 0.017; t.add(lathe([(r - 0.003, y - 0.018), (r + 0.002, y - 0.014), (r + 0.002, y + 0.014), (r - 0.003, y + 0.018)], 22, colour("#54483d")), "metal")
    t.add(lathe([(R + 0.07, y1 - 0.03), (R + 0.075, y1 - 0.015), (0.06, y1 + 0.20), (0.03, y1 + 0.22), (0.035, y1 + 0.27), (0, y1 + 0.3)], 12, colour("#e2ddd0"), crease=20), "tin", both=True)
    t.tube(smoothline([(0.3, y0 - 0.02, 0.5), (0.3, 0.9, 0.55), (0.33, 0.4, 0.55), (0.33, 0.05, 0.56), (0.5, 0.0, 0.7)], 4), 0.022, "metal", "#8f9391", 7); fl = V(0.0, 0, 0); y = y0 + 0.1     # it leaks
    t.add(fine(Geo([(-0.05, y0 + 0.02, R + 0.018), (0.07, y0 + 0.02, R + 0.017), (0.03, y0 + 0.34, R + 0.014), (0.0, y0 + 0.34, R + 0.014)], [(0, 1, 2), (0, 2, 3)], (0, 0, 1), colour("#57683f")), 0.12), "moss")
    t.box(-0.7, 0.7, y0 - 0.13, y0, -0.7, 0.7); t.drum(R + 0.01, y0, y1, "wood", sides=8); k = (np.arange(8) + 0.5) / 8 * TAU; t.hull(np.concatenate([np.stack([np.sin(k) * 0.76, np.full(8, y1 - 0.02), np.cos(k) * 0.76], 1), [(0.0, y1 + 0.18, 0.0)], np.stack([np.sin(k) * 0.12, np.full(8, y1 + 0.17), np.cos(k) * 0.12], 1)]), "metal")
    for x in (-0.5, 0.5):
        for z in (-0.5, 0.5):
            t.box(x - 0.06, x + 0.06, 0, y0 - 0.1, z - 0.06, z + 0.06)


@thing("water_tank_low")
def water_tank_low(t):
    a, b, H = 0.6, 0.4, 0.98; n = 24; h = t.h; t.foot = 0.15; pts = []
    def ring(k, y):
        q = []
        for i in range(48):
            u = i / 48; per = 2 * (2 * a + 2 * b) * u; s = [(2 * a, (-a, b, 1, 0)), (2 * b, (a, b, 0, -1)), (2 * a, (a, -b, -1, 0)), (2 * b, (-a, -b, 0, 1))]; per = (2 * (2 * a) + 2 * (2 * b)) * u
            for L, (x, z, dx, dz) in s:
                if per <= L:
                    c = 0.007 * math.sin(per * 62) * k; nx, nz = -dz, dx; nx, nz = (0, 1) if dz == 0 and dx > 0 else (0, -1) if dz == 0 else (1, 0) if dz < 0 else (-1, 0); q.append((x + dx * per + nx * c, y, z + dz * per + nz * c)); break
                per -= L
        return q
    t.add(loft([ring(1, 0.06), ring(1, H - 0.06)], "#ffffff", True, 60), "tin", along=(0, 1, 0)); t.add(bx(-a - 0.02, a + 0.02, 0.0, 0.07, -b - 0.02, b + 0.02, "#8f8a7e", 0.01), "metal"); t.add(bx(-a - 0.025, a + 0.025, H - 0.07, H, -b - 0.025, b + 0.025, "#c5c8c2", 0.012), "metal", gloss=0.3); t.add(lathe([(0.2, H), (0.2, H + 0.02), (0.17, H + 0.035), (0, H + 0.045)], 16, colour("#b9bcb6")), "metal", gloss=0.3); t.tube(arc((0, H + 0.04, 0), 0.05, 0, math.pi, 8), 0.007, "metal", IRON, 5)
    t.rod((0.4, 0.16, b), (0.4, 0.16, b + 0.09), 0.014, "metal", BRASS, 8, gloss=0.6); t.tube(smoothline([(0.4, 0.16, b + 0.08), (0.4, 0.15, b + 0.12), (0.4, 0.11, b + 0.12)], 3), 0.011, "metal", BRASS, 7, gloss=0.6); t.stick((0.37, 0.195, b + 0.075), (0.43, 0.195, b + 0.075), 0.01, 0.014, "metal", BRASS, tone=0, gloss=0.6)
    t.add(bx(-0.36, -0.12, 0.36, 0.62, b, b + 0.012, "#8f9391", 0.004), "metal"); t.nails([(-0.34 + 0.05 * i, y, b + 0.0135) for i in range(5) for y in (0.38, 0.6)], r=0.008, col="#5a5d5b"); t.box(-a - 0.02, a + 0.02, 0, H, -b - 0.02, b + 0.02, "metal")


@thing("roof_hatch")
def roof_hatch(t):
    t.foot = 0; a, b = 0.43, 0.46
    for s in (-1, 1):
        t.stick((-a, 0.05, s * b), (a, 0.05, s * b), 0.62, 0.05, "timber", "#b99a74", 0.006, up=(0, 0, 1)); t.stick((s * a, 0.05, -b), (s * a, 0.05, b), 0.05, 0.62, "timber", "#b99a74", 0.006)
    t.add(loft([[(x, y, z) for z, y in ((-b - 0.05, 0.33), (b + 0.06, 0.33), (b + 0.06, 0.38), (-b - 0.05, 0.42))] for x in (-a - 0.045, a + 0.045)], "#e9e6da", True, 25, (True, True)), "tin", along=(0, 0, 1))
    for x in (-0.28, 0.0, 0.28):
        t.stick((x, 0.427, -b - 0.03), (x, 0.39, b + 0.04), 0.05, 0.03, "timber", "#c6a87f", 0.004)
    t.tube(smoothline([(-0.07, 0.39, b + 0.055), (-0.06, 0.36, b + 0.1), (0.06, 0.36, b + 0.1), (0.07, 0.39, b + 0.055)], 3), 0.009, "metal", IRON, 6); [t.rod((x - 0.06, 0.40, -b - 0.055), (x + 0.06, 0.40, -b - 0.055), 0.014, "metal", IRON, 7) for x in (-0.25, 0.25)]; t.box(-a - 0.045, a + 0.045, -0.3, 0.42, -b - 0.05, b + 0.06)


@thing("skylight")
def skylight(t):
    t.foot = 0; a, b = 0.6, 0.46; y0, y1 = 0.12, 0.44
    for s in (-1, 1):
        t.stick((-a, -0.1, s * b), (a, -0.1, s * b), 0.46, 0.06, "plaster", "#e6dcc8", 0.01, up=(0, 0, 1)); t.stick((s * a, -0.1, -b), (s * a, -0.1, b), 0.06, 0.46, "plaster", "#e6dcc8", 0.01)
        n = unit(V(0, b, s * 0.31)); top, low = V(0, y1, 0), V(0, y0 + 0.02, s * (b + 0.03)); c = "#5d7f78"
        for x in np.linspace(-a, a, 5):
            t.stick(low + V(x, 0, 0), top + V(x, 0, 0), 0.03, 0.03, "metal", c, 0.004, up=n, tone=0)
        t.stick(low + V(-a - 0.02, 0, 0), low + V(a + 0.02, 0, 0), 0.05, 0.03, "metal", c, 0.004, up=n, tone=0); g = kit.quad(*(p for p in ((low + V(-a, 0, 0), low + V(a, 0, 0), top + V(a, 0, 0), top + V(-a, 0, 0)) if s > 0 else (low + V(a, 0, 0), low + V(-a, 0, 0), top + V(-a, 0, 0), top + V(a, 0, 0))))); t.glass(g, "#c3d9d8"); q = g.copy(); q.p = q.p * (0.94, 1, 0.94) - V(0, 0.05, 0); t.add(q, "plaster", "#6b533b", raw=True, glow=0.9)
    for s in (-1, 1):
        t.add(Geo([(s * a, y0, -b), (s * a, y0, b), (s * a, y1, 0)], [(0, 1, 2)], (s, 0, 0), colour("#5d7f78")), "metal", both=True)
    t.stick((-a - 0.03, y1 + 0.012, 0), (a + 0.03, y1 + 0.012, 0), 0.09, 0.03, "metal", "#6f948c", 0.008, tone=0); t.hull([(s * a, y, z) for s in (-1, 1) for y, z in ((-0.3, -b - 0.03), (-0.3, b + 0.03), (y0 + 0.03, -b - 0.03), (y0 + 0.03, b + 0.03), (y1 + 0.02, -0.03), (y1 + 0.02, 0.03))], "glass")


@thing("vent")
def vent(t):
    t.foot = 0; t.add(lathe([(0.15, -0.5), (0.15, 0.02), (0.11, 0.08), (0.11, 0.36), (0.125, 0.37), (0.125, 0.39), (0.1, 0.385), (0, 0.38)], 14, colour("#aeb2ae")), "metal", gloss=0.35); c = colour("#c9cdc9"); n = 14
    for i in range(n):
        a0 = TAU * i / n; P = np.array([[(math.sin(a0 + k * 0.42 + 0.25 * v) * r, 0.39 + y, math.cos(a0 + k * 0.42 + 0.25 * v) * r) for k in (0, 1)] for v, (r, y) in enumerate(((0.12, 0.0), (0.17, 0.06), (0.18, 0.13), (0.16, 0.2), (0.1, 0.26)))]); P[:, 1] = P[:, 1] * (0.86, 1, 0.86) ; t.add(sheet(P, c * (0.9 if i % 2 else 1)), "metal", both=True, gloss=0.6)
    t.add(lathe([(0.11, 0.645), (0.105, 0.655), (0.04, 0.68), (0.012, 0.69), (0.012, 0.73), (0, 0.74)], 12, c), "metal", gloss=0.6); t.add(lathe([(0.095, 0.4), (0.12, 0.52), (0.08, 0.64)], 10, colour("#23211f")), "metal", raw=True)


@thing("solar_panel")
def solar_panel(t):
    t.foot = 0; a, L = 0.52, 1.0; M = RX(0.5); o = V(0, 0.42, 0.0)
    with t.at(*o, M=M):
        t.add(bx(-a, a, -0.022, 0.012, -L / 2, L / 2, "#c9cdc9", 0.004), "metal", gloss=0.6); t.add(bx(-a + 0.02, a - 0.02, 0.010, 0.0135, -L / 2 + 0.02, L / 2 - 0.02, "#16264a", 0.0005), "plaster", raw=True, gloss=1.0)
        for i in range(1, 6):
            t.add(bx(-a + 0.02 + (2 * a - 0.04) * i / 6 - 0.002, -a + 0.02 + (2 * a - 0.04) * i / 6 + 0.002, 0.0135, 0.0142, -L / 2 + 0.02, L / 2 - 0.02, "#9fb0c4", 0.0002), "metal", raw=True, gloss=0.8)
        for i in range(1, 9):
            z = -L / 2 + 0.02 + (L - 0.04) * i / 9; t.add(bx(-a + 0.02, a - 0.02, 0.0135, 0.0142, z - 0.002, z + 0.002, "#9fb0c4", 0.0002), "metal", raw=True, gloss=0.8)
        t.hull([(x, y, z) for x in (-a, a) for y in (-0.03, 0.013) for z in (-L / 2, L / 2)], "glass")
    for x in (-0.4, 0.4):
        t.stick((x, -0.2, -0.40), (x, 0.60, -0.40), 0.035, 0.035, "metal", "#8f9391", up=(0, 0, 1), tone=0); t.stick((x, -0.2, 0.40), (x, 0.19, 0.40), 0.035, 0.035, "metal", "#8f9391", up=(0, 0, 1), tone=0); t.stick((x, 0.01, -0.42), (x, 0.01, 0.42), 0.035, 0.03, "metal", "#8f9391", tone=0)
    t.tube(smoothline([(0.2, 0.35, -0.2), (0.25, 0.1, -0.3), (0.3, 0.01, -0.45), (0.5, 0.0, -0.5)], 4), 0.006, "rope", TAR, 4)


@thing(ladder_3=dict(H=3.0), ladder_5=dict(H=5.0))
def ladder(t, H):
    h = t.h; n = int(H / 0.29); k = n // 2
    for s in (-1, 1):
        t.stick((s * 0.2, 0, 0.115), (s * 0.2, H, 0.115), 0.05, 0.032, "timber", "#cdb089", 0.007, "#e6d0a8", up=(0, 0, 1), tone=0.04)
    for i in range(n):
        y = 0.24 + 0.29 * i
        if y > H - 0.08:
            break
        t.rod((-0.2, y, 0.118), (0.2, y, 0.118), 0.016, "timber", "#e2c79c" if i != k else "#c2c5c2", 7) if i != k else t.rod((-0.225, y, 0.118), (0.225, y, 0.118), 0.014, "metal", "#a9adab", 7)
        for s in (-1, 1):
            t.add(ball(0.013, colour("#c2a57c"), sides=6, rings=3, at=(s * 0.217, y, 0.118), squash=(0.6, 1, 1)), "timber") if i % 3 == 0 else None
    for y in ([0.5, H - 0.35] if H < 4 else [0.5, 2.6, H - 0.35]):
        for s in (-1, 1):
            t.stick((s * 0.2, y, 0.0), (s * 0.2, y, 0.105), 0.035, 0.012, "metal", IRON, 0.002, tone=0); t.stick((s * 0.2, y - 0.06, 0.004), (s * 0.2, y + 0.06, 0.004), 0.05, 0.008, "metal", IRON, 0.002, up=(0, 0, 1), tone=0)


@thing("cat_bowl")
def cat_bowl(t):
    t.add(lathe([(0, 0.004), (0.085, 0.0), (0.09, 0.004), (0.106, 0.045), (0.11, 0.05), (0.104, 0.052), (0.08, 0.014), (0, 0.012)], 18, colour("#4f8f9c")), "plaster", gloss=0.8); t.add(lathe([(0.094, 0.034), (0, 0.034)], 16, colour("#f7f5ee")), "plaster", raw=True, gloss=0.9); t.tube(arc((0, 0.036, 0), 0.0985, 0, TAU, 18, (1, 0, 0), (0, 0, 1)), 0.0015, "plaster", "#f2efe4", 3, raw=True, cap=False)


@thing("watering_can")
def watering_can(t):
    c = "#5f8f86"; t.add(lathe([(0, 0.0), (0.095, 0.0), (0.1, 0.005), (0.1, 0.02), (0.096, 0.024), (0.09, 0.2), (0.094, 0.204), (0.094, 0.212), (0.08, 0.215), (0.05, 0.235), (0.045, 0.235), (0.05, 0.215)], 16, colour(c)), "metal", gloss=0.4, both=True); t.tube(smoothline([(0, 0.035, 0.085), (0, 0.10, 0.17), (0, 0.24, 0.29), (0, 0.27, 0.32)], 4), [0.024] * 3 + [0.018] * 4 + [0.013] * 6, "metal", c, 8, gloss=0.4); t.add(aim(lathe([(0.013, 0), (0.038, 0.035), (0.038, 0.042), (0, 0.05)], 12, colour("#c9a24a")), (0, 0.27, 0.315), (0, 0.42, 0.42)), "metal", gloss=0.6)
    t.tube(smoothline([(0, 0.215, 0.07), (0, 0.33, 0.04), (0, 0.33, -0.09), (0, 0.18, -0.13), (0, 0.09, -0.095)], 4), 0.008, "metal", c, 6, gloss=0.4)


def stall(t, col=CORAL):
    h = t.h; a, b = 1.2, 0.72; y0 = 2.2; dk = "#c9b18a"
    for x in (-a + 0.04, a - 0.04):
        for z, H in ((-b + 0.04, 2.5), (b - 0.04, 2.2)):
            t.stick((x, 0, z), (x, H, z), 0.06, 0.06, "painted", "#efe8d8", 0.007, "#b9a27c", up=(0, 0, 1))
        t.stick((x, 2.5, -b), (x, 2.18, b + 0.12), 0.05, 0.05, "painted", "#efe8d8", 0.006, "#b9a27c"); t.stick((x, 0.5, -b), (x, 0.5, b), 0.04, 0.06, "painted", "#efe8d8", 0.006)
    for z, y in ((-b + 0.02, 2.49), (b + 0.06, 2.205)):
        t.stick((-a, y, z), (a, y, z), 0.05, 0.05, "painted", "#efe8d8", 0.006, "#b9a27c")
    n = 9
    for i in range(n):
        x0, x1 = -a - 0.04 + (2 * a + 0.08) * i / n, -a - 0.04 + (2 * a + 0.08) * (i + 1) / n; c = colour(CREAM if i % 2 else col); top = lambda x, v: V(x, 2.53 - 0.33 * v - 0.05 * math.sin(math.pi * v), -b - 0.02 + (2 * b + 0.2) * v)
        t.add(grid(lambda u, v: top(x0 + (x1 - x0) * u, v), 2, 6, c, lambda u, v: 0.05), "cloth", both=True); flap = lambda u, v: top(x0 + (x1 - x0) * u, 1.0) + V(0, -(0.15 + 0.06 * math.sin(math.pi * u)) * v, 0.012 * math.sin(3 * v + i)); t.add(grid(flap, 4, 2, c * 0.97, lambda u, v: 0.05 + 0.4 * v), "cloth", both=True); fl2 = lambda u, v: top(x0 + (x1 - x0) * u, 0.0) + V(0, -(0.13 + 0.05 * math.sin(math.pi * u)) * v, -0.01); t.add(grid(fl2, 4, 1, c * 0.95, lambda u, v: 0.05 + 0.3 * v), "cloth", both=True)
    for i in range(5):
        z = -0.32 + 0.18 * i; t.stick((-a, 0.835 - 0.0 * i, z + 0.05), (a, 0.835, z + 0.05), 0.172, 0.03, "planks", "#dccbb0", 0.005, tone=0.09)
    t.stick((-a, 0.80, 0.54), (a, 0.80, 0.54), 0.14, 0.03, "painted", col, 0.005, "#d9c39a", up=(0, 0, 1)); t.stick((-a, 0.868, 0.535), (a, 0.868, 0.535), 0.05, 0.035, "painted", "#efe8d8", 0.006, "#b9a27c", up=(0, 0, 1))
    for x in (-a + 0.08, 0.0, a - 0.08):
        for z in (-0.3, 0.46):
            t.stick((x, 0, z), (x, 0.82, z), 0.06, 0.06, "timber", dk, 0.006, up=(0, 0, 1))
    t.add(grid(lambda u, v: (-a + 0.03 + (2 * a - 0.06) * u, 0.75 - 0.6 * v, 0.5 + 0.012 * math.sin(u * 40) * (0.3 + v)), 40, 3, "#e9dfc9", lambda u, v: 0.15 * v), "cloth", both=True)
    for i in range(3):
        t.stick((-a + 0.1, 0.26, -0.26 + 0.2 * i), (a - 0.1, 0.26, -0.26 + 0.2 * i), 0.18, 0.022, "planks", "#c9b799", 0.004)
    for x in (-0.7, 0.62):            # paper lamps under the roof, a pair of scales
        t.add(ball(0.09, colour("#ffe9c0"), sides=12, rings=8, at=(x, 1.98, 0.1), squash=(1, 0.86, 1)), "plaster", raw=True, glow=0.9); t.tube([(x, 2.05, 0.1), (x, 2.36, 0.1)], 0.003, "rope", TAR, 4)
    t.light(0, 2.0, 0.2); t.box(-a, a, 0.72, 0.855, -0.36, 0.56); t.box(-a, a, 0.0, 0.72, 0.44, 0.52)
    for x in (-a + 0.04, a - 0.04):
        t.box(x - 0.03, x + 0.03, 0, 2.48, -b + 0.01, -b + 0.07); t.box(x - 0.03, x + 0.03, 0, 2.18, b - 0.07, b - 0.01)
    t.hull([(s * (a + 0.04), y, z) for s in (-1, 1) for y, z in ((2.53, -b - 0.02), (2.44, -b - 0.02), (2.2, b + 0.18), (2.11, b + 0.18))], "cloth", BOUNCE)


thing(market_stall=dict(), market_stall_sea=dict(col=SEA))(stall)


# ======================================================================
# the harbour
# ======================================================================
def hull_of(L, W, H, bow=1.0, rake=0.25, sheer=0.12, flat=0.35, tail=0.72, n=11, m=8):
    """Half sections of a small boat, bow to +z: points[station][from the keel up], +x side."""
    out = []
    for i in range(n):
        k = i / (n - 1); z = -L / 2 + L * k; w = W / 2 * (tail + (1 - tail) * math.sin(min(1, k / 0.45) * math.pi / 2)) * (1 - max(0.0, (k - 0.45) / 0.55) ** 2.3 * bow); top = H * (1 + sheer * ((2 * k - 0.9) ** 2)); low = 0.0 + H * 0.55 * max(0, (k - 0.72) / 0.28) ** 2.2; row_ = []
        for j in range(m):
            q = j / (m - 1); y = low + (top - low) * q ** 1.25; x = w * (min(1, (q / 0.42)) ** 0.62 * 0.86 + 0.14 * q); row_.append((x, y, z + rake * L * 0.12 * max(0, (k - 0.7) / 0.3) * q))
        out.append(row_)
    return np.array(out, float)


def small_boat(t, L=3.6, W=1.32, H=0.5, out="#f4efe4", inn="#cfae84", up=False, strakes=5, wear="#b89f78", stripe=SEA, seats=3, oars=False):
    S = hull_of(L, W, H); n, m, _ = S.shape; h = t.h; th = 0.02
    for s in (-1, 1):
        for k in range(strakes):      # plank over plank: each stands out a little at its lower edge
            j0, j1 = (m - 1) * k / strakes, (m - 1) * (k + 1) / strakes; at = lambda q: np.stack([np.interp(q, np.arange(m), S[i, :, a]) for i in range(n) for a in range(3)]).reshape(n, 3); a, b = at(j0), at(j1); e = V(0.011, 0, 0); P = np.stack([a + e, (a + b) / 2 + e * 0.6, b + e * 0.1], 1) * (s, 1, 1); c = h.tone(colour(out), 0.03) if k < strakes - 1 else colour(stripe); t.add(sheet(P, c, flip=s > 0), "painted", both=True, along=(0, 0, 1))
        if not up:      # the inner skin: in from the outer one along the hull's own slant (sideways only, the two lay in one another at the keel). Nobody looks under an upturned one
            D = np.gradient(S[..., :2], axis=1); D /= np.maximum(np.linalg.norm(D, axis=2, keepdims=True), 1e-9); P = S.copy(); P[..., 0] = np.maximum(P[..., 0] - D[..., 1] * th * 1.2, 0); P[..., 1] += D[..., 0] * th * 1.2 * np.linspace(1, 0.2, m); P[:, 0, 0] = 0
            t.add(sheet(P * (s, 1, 1), colour(inn), flip=s < 0), "planks", both=True, along=(0, 0, 1))
        rail_ = S[:, -1] * (s, 1, 1); t.add(sweep(rail_ + V(s * 0.004, 0.008, 0), box_profile(0.05, 0.034, 0.008), colour("#d9b27c"), carry=False), "timber", along=(0, 0, 1), gloss=0.15)
        if not up:
            for i in range(1, n - 1, 1):   # ribs
                t.tube(S[i, 1:] * (s, 1, 1) - V(s * (th + 0.006), 0, 0), 0.010, "timber", "#c39f72", 3, cap=False)
            z = 0.12; x = float(np.interp(z, S[:, -1, 2], S[:, -1, 0])); y = float(np.interp(z, S[:, -1, 2], S[:, -1, 1])); t.add(bx(s * x - 0.03, s * x + 0.03, y, y + 0.05, z - 0.05, z + 0.05, "#b98f5f", 0.006), "timber"); t.tube([(s * x, y + 0.05, z - 0.03), (s * x, y + 0.12, z - 0.035), (s * x, y + 0.12, z + 0.035), (s * x, y + 0.05, z + 0.03)][:2], 0.008, "metal", IRON, 5); t.tube([(s * x, y + 0.05, z + 0.03), (s * x, y + 0.12, z + 0.035)], 0.008, "metal", IRON, 5)
    tr = S[0]; o = [(-p[0], p[1]) for p in tr[::-1]] + [(p[0], p[1]) for p in tr[1:]]; t.add(extrude(o, 0.03, None, (0, 0, tr[0, 2] - 0.015), colour(out), 0.005), "painted", along=(1, 0, 0)); t.stick((-tr[-1, 0], tr[-1, 1] + 0.008, tr[0, 2]), (tr[-1, 0], tr[-1, 1] + 0.008, tr[0, 2]), 0.05, 0.034, "timber", "#d9b27c", 0.008)
    keel = np.array([(0, S[i, 0, 1] - 0.012, S[i, 0, 2]) for i in range(n)]); t.add(sweep(keel, box_profile(0.04, 0.06, 0.008), colour("#b98f5f"), carry=False), "timber", along=(0, 0, 1)); t.stick((0, S[-1, 0, 1], S[-1, 0, 2]), (0, S[-1, -1, 1] + 0.06, S[-1, -1, 2] + 0.02), 0.045, 0.06, "timber", "#d9b27c", 0.008, up=(1, 0, 0)); t.add(torus(0.028, 0.006, colour(IRON), n=10, k=5, at=(0, S[-1, -1, 1] - 0.09, S[-1, -1, 2] + 0.035), M=RZ(math.pi / 2)), "metal")
    if not up:
        for z, w_ in ((-1.35, 0.3), (-0.3, 0.24), (0.8, 0.24))[:seats]:
            x = min(float(np.interp(q, S[:, m // 2, 2], S[:, m // 2, 0])) for q in (z - w_ / 2, z + w_ / 2)) - 0.006; t.stick((-x, 0.31, z), (x, 0.31, z), w_, 0.028, "timber", "#dcb98a", 0.007, "#ecd4aa")
        for i in range(4):
            x = -0.21 + 0.14 * i; t.stick((x, 0.075, -1.45), (x, 0.075 + 0.0, 0.94), 0.12, 0.018, "planks", "#d8c3a0", 0.001, longest=2.4)
        t.tube(curl((0.05, 0.115, 0.99), 0.125, 0.05, 0, 3.1, 28, (1, 0, 0), (0, 0, 1)) + np.linspace(0, 0.03, 29)[:, None] * UP, 0.012, "rope", "#e8d5ac", 3)
        for s in (-1, 1) if oars else ():
            oar(t, (s * 0.2, 0.345, -1.35), (s * 0.27, 0.37, 1.05))
    return S


def oar(t, a, b, col="#e0be8e", blade_=CORAL):
    a, b = np.asarray(a, float), np.asarray(b, float); d = unit(b - a); L = np.linalg.norm(b - a); t.tube([a, a + d * L * 0.4, a + d * L * 0.74], [0.02, 0.023, 0.017], "timber", col, 7); F = frame_of(a, b); q = [(0.74, 0.02, 0.016), (0.8, 0.045, 0.012), (0.9, 0.066, 0.008), (0.985, 0.066, 0.006), (1.0, 0.055, 0.005)]; loops = [[a + d * L * k + F[0] * x * w + F[1] * y * th_ for x, y in ((-1, 0), (-0.5, 1), (0.5, 1), (1, 0), (0.5, -1), (-0.5, -1))] for k, w, th_ in q]; cc = [colour(col)] * 2 + [colour(blade_)] * 3; t.add(loft(loops, np.array(cc), True, 50, (True, True)), "painted", along=d); t.add(aim(lathe([(0, 0), (0.024, 0.002), (0.024, 0.12), (0.018, 0.125)], 8, colour("#6b4a34")), a + d * L * 0.27, b), "cloth")


def boat_solid(t, S, benches=True, fabric="wood"):
    n, m, _ = S.shape; idx = [0, 3, 6, 8, n - 1]
    for i, j in zip(idx[:-1], idx[1:]):          # the floor, then the sides, piece by piece
        t.hull([(s * x, y, z) for s in (-1, 1) for q in (i, j) for x, y, z in ((S[q, 2, 0], S[q, 0, 1] - 0.02, S[q, 0, 2]), (S[q, 3, 0], S[q, 0, 1] + 0.085, S[q, 0, 2]))], fabric)
        for s in (-1, 1):
            t.hull([(s * (S[q, k, 0] - e), S[q, k, 1] + (0.02 if k == m - 1 else 0.05), S[q, k, 2]) for q in (i, j) for k in (2, m - 1) for e in (0.0, 0.05)], fabric)
    x = S[0, -1, 0]; t.box(-x, x, 0.05, S[0, -1, 1] + 0.02, S[0, 0, 2] - 0.03, S[0, 0, 2] + 0.03, fabric)
    if benches:
        for z, w_ in ((-1.35, 0.3), (-0.3, 0.24), (0.8, 0.24)):
            x = float(np.interp(z, S[:, m // 2, 2], S[:, m // 2, 0])) + 0.02; t.box(-x, x, 0.27, 0.325, z - w_ / 2, z + w_ / 2, fabric)


@thing("boat_row")
def boat_row(t):
    t.foot = 0.22; t.dirt = 0.6; S = small_boat(t, oars=True); boat_solid(t, S)
    with t.at(-0.2, 0.09, -0.85, yaw=0.5):
        bucket_shape(t, "#c2c6c1", 0.8, False)


@thing("boat_row_up")
def boat_row_up(t):
    t.foot = 0.1; H = 0.6; k = (t.foot, t.dirt); t.dirt = 0.0
    with t.at(0, H, 0, M=np.diag([-1.0, -1.0, 1.0])):
        S = small_boat(t, up=True, stripe=CORAL)
    t.dirt = 0.4
    for z in (-1.0, 0.95):
        t.rod((-0.85, 0.035, z), (0.85, 0.035, z + 0.08), 0.045, "bark", "#d8c3a4", 8)
    t.add(bx(-0.16, 0.12, H - 0.012, H + 0.008, -0.2, 0.16, "#a9b4b2", 0.003), "metal")      # a patch of tin
    n, m, _ = S.shape; idx = [0, 3, 6, 8, n - 1]
    for i, j in zip(idx[:-1], idx[1:]):
        t.hull([(s * S[q, k, 0], H - S[q, k, 1], S[q, k, 2]) for s in (-1, 1) for q in (i, j) for k in (0, 1, 2, 4, m - 1)], "wood")


@thing("dinghy_trolley")
def dinghy_trolley(t):
    for s in (-1, 1):
        wheel(t, (s * 0.62, 0.23, -0.35), 0.23, 0.05, 8, "#d9d6c8", "#2a2825", 0.03); t.stick((s * 0.16, 0.30, -1.2), (s * 0.05, 0.34, 1.9), 0.045, 0.045, "metal", "#8f9391", 0.004, tone=0)
    t.rod((-0.62, 0.23, -0.35), (0.62, 0.23, -0.35), 0.018, "metal", "#8f9391", 7); t.rod((-0.2, 0.36, 1.86), (0.2, 0.36, 1.86), 0.018, "metal", "#8f9391", 7); t.stick((0, 0.34, 1.6), (0, 0.0, 1.66), 0.05, 0.03, "metal", "#8f9391", up=(1, 0, 0), tone=0)
    for z, w in ((-0.75, 0.46), (0.55, 0.36)):
        t.tube(smoothline([(-w, 0.52, z), (-w * 0.6, 0.38, z), (0, 0.34, z), (w * 0.6, 0.38, z), (w, 0.52, z)], 3), 0.026, "cloth", "#4a5560", 7)
    k = (t.foot, t.dirt); t.foot = 0
    with t.at(0, 0.39, 0):
        S = hull_of(3.4, 1.36, 0.42, 1.0, 0.2, 0.06, 0.35, 0.8); n, m, _ = S.shape
        for s in (-1, 1):
            P = np.stack([S[:, j] * (s, 1, 1) for j in range(m)], 1); c = np.where((np.arange(m) >= m - 2)[None, :, None], colour("#e8e2d2"), colour("#f6f2e8")); t.add(sheet(P, np.broadcast_to(c, (n, m, 3)), flip=s > 0), "metal", both=True, gloss=0.6); t.add(sweep(S[:, -1] * (s, 1, 1), box_profile(0.05, 0.03, 0.01), colour("#d9b27c"), carry=False), "timber", along=(0, 0, 1), gloss=0.3)
        o = [(-p[0], p[1]) for p in S[0][::-1]] + [(p[0], p[1]) for p in S[0][1:]]; t.add(plate([(x, y, S[0, 0, 2]) for x, y in o], (0, 0, -1), "#f6f2e8"), "metal", gloss=0.6)
        # the cover, laced under its edge, with a sag where the rain stands
        def top(u, v):
            i = v * (n - 1); e = np.array([np.interp(i, np.arange(n), S[:, -1, a]) for a in range(3)]); a = u * 2 - 1; return (a * (e[0] + 0.03), e[1] + 0.03 + 0.24 * (1 - abs(a) ** 1.4) * (0.85 + 0.15 * math.cos(v * 9)) * math.sin(math.pi * min(1, v * 0.8 + 0.12)) - (0.1 if abs(a) > 0.99 else 0), e[2] + (0.02 if v > 0.97 else 0))
        t.add(grid(top, 14, 16, "#5f86a0", lambda u, v: 0.03), "cloth", both=True); t.tube([V(*top(0.0, v)) for v in np.linspace(0, 1, 13)], 0.008, "rope", "#efe6d0", 4); t.tube([V(*top(1.0, v)) for v in np.linspace(0, 1, 13)], 0.008, "rope", "#efe6d0", 4)
    t.foot, t.dirt = k; idx = [0, 3, 6, 8, n - 1]
    for i, j in zip(idx[:-1], idx[1:]):
        t.hull([(s * S[q, k_, 0], 0.39 + S[q, k_, 1], S[q, k_, 2]) for s in (-1, 1) for q in (i, j) for k_ in (0, 2, m - 1)] + [(0, 0.39 + S[q, -1, 1] + 0.24, S[q, -1, 2]) for q in (i, j)], "cloth")
    t.box(-0.68, -0.56, 0, 0.46, -0.58, -0.12, "metal"); t.box(0.56, 0.68, 0, 0.46, -0.58, -0.12, "metal")


@thing("fish_boxes")
def fish_boxes(t):
    h = t.h; k = 0
    for (x, z, n, yaw) in ((-0.0, -0.28, 5, 0.03), (0.03, 0.3, 3, -0.05)):
        for i in range(n):
            with t.at(x + h.g(0.008), 0.185 * i, z + h.g(0.008), yaw=yaw + h.g(0.02)):
                c = ["#5f93b4", "#e6e0d0", "#5f93b4", "#d9694f", "#5f93b4"][(i + k) % 5]; q = (t.pts, t.fcs, t.fab); a, b, H = 0.4, 0.26, 0.19
                t.add(loft([[(x_, y, z_) for x_, z_ in ((-a + e, b - e), (a - e, b - e), (a - e, -b + e), (-a + e, -b + e))] for e, y in ((0.02, 0.0), (0.012, 0.008), (0.004, H - 0.035), (-0.008, H - 0.033), (-0.008, H - 0.004), (-0.004, H), (0.012, H), (0.022, 0.02))], c, True, 28, (True, True)), "painted", along=(1, 0, 0), gloss=0.12)
                for s in (-1, 1):
                    t.add(bx(-0.06, 0.06, 0.09, 0.125, s * (b - 0.006) - 0.003, s * (b - 0.006) + 0.003, "#22282c", 0.002), "plaster", raw=True); t.stick((s * (a - 0.004), 0.05, -0.1), (s * (a - 0.004), 0.05, 0.1), 0.012, 0.03, "painted", c, 0.003, tone=0)
                if i == n - 1:
                    for _ in range(30):
                        p = V(h.u(-0.34, 0.34), 0.05 + h.u(0, 0.06), h.u(-0.2, 0.2)); t.add(ball(0.028, colour("#e8f2f4"), sides=5, rings=3, at=p, squash=(1.2, 0.7, 1)), "plaster", gloss=0.9)
        k += 2
    t.box(-0.42, 0.42, 0, 0.93, -0.55, -0.02); t.box(-0.4, 0.44, 0, 0.56, 0.03, 0.57)


def netting(t, P, col="#3f6f6a", w=0.0022, sway=None, both=True, fine_=(4, 3)):
    """A net laid over a grid of points, out of the cut-out picture: one piece of it a metre, so its meshes are the same size everywhere."""
    P = np.asarray(P, float); a, b = P.shape[:2]; u0, v0, u1, v1, *_ = kit.CUT["net_fish"]; run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P[:, b // 2], axis=0), axis=1))]); down = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P[a // 2], axis=0), axis=1))])
    n = max(1, int(round(run[-1]))) if run[-1] > 1 else 1; L = run[-1] / n; k = max(1.0, L); H = max(1.0, down[-1]); q = lambda s, d: np.array([[np.interp(d_, down, [np.interp(s_, run, P[:, j, c]) for j in range(b)]) for c in range(3)] for s_ in s for d_ in d]).reshape(len(s), len(d), 3)
    for i in range(n):
        s, d = np.linspace(i * L, (i + 1) * L, fine_[0] + 1), np.linspace(0, down[-1], fine_[1] + 1); uv = np.stack([np.repeat((u0 + (u1 - u0) * (s - i * L) / k)[:, None], len(d), 1), np.repeat((v1 - (v1 - v0) * d / H)[None], len(s), 0)], -1); g = sheet(q(s, d), (1, 1, 1), uv=uv)
        t.add(g, "cloth", colour(col) * 1.25, True, sway=0.0 if sway is None else np.array([[sway(x / run[-1], y / down[-1]) for y in d] for x in s]).ravel(), longest=99.0, uv="own", mat="cut", both=True, small=True)
    return t


@thing("net_heap")
def net_heap(t):
    h = t.h; R = lambda a, r: V(math.cos(a) * r * 0.78, 0, math.sin(a) * r * 0.62); f = lambda x, z: 0.42 * max(0.0, 1 - (x / 0.8) ** 2 - (z / 0.66) ** 2) ** 0.6 * (0.8 + 0.3 * vnoise(np.array([x * 2.6, z * 2.6, 1.0]), 5)) + 0.03 * vnoise(np.array([x * 9, z * 9, 2.0]), 6)
    out = lambda a: 1 + 0.07 * math.sin(3 * a + 0.8) + 0.045 * math.sin(5 * a)
    def mound(u, v, up=0.0, r1=1.06):
        a = -TAU * u; r = r1 * v * out(a); x, z = math.cos(a) * r * 0.8, math.sin(a) * r * 0.66; return (x, -0.012 + up if v > 0.999 else max(0.002, float(f(x / out(a), z / out(a)))) + up, z)
    g = grid(mound, 24, 7, "#33706a"); g.c *= (0.72 + 0.6 * (0.5 + 0.5 * vnoise(g.p * 13, 3)))[:, None]; t.add(g, "rope", both=True)
    for k, (cx, cz, w_, yaw) in enumerate(((-0.24, 0.06, 0.62, 0.3), (0.26, -0.02, 0.6, -0.5))):      # and the net itself, a layer you can see through, over it
        P = np.array([[(lambda x, z: (x, max(0.012, float(f(x, z))) + 0.028 + 0.012 * math.sin(9 * x + 7 * z + k), z))(cx + (math.cos(yaw) * (p - 0.5) - math.sin(yaw) * (q - 0.5)) * w_ * 1.25, cz + (math.sin(yaw) * (p - 0.5) + math.cos(yaw) * (q - 0.5)) * w_ * 1.2) for q in np.linspace(0, 1, 7)] for p in np.linspace(0, 1, 7)]); netting(t, P, ("#6fb3a6", "#5a9d93")[k], fine_=(6, 6))
    for k in range(26):               # folds and loops of it, on top
        a = h.u(0, TAU); r = h.u(0.1, 0.8); c = R(a, r); w = h.u(0.10, 0.3); b = h.u(0, TAU); P = []
        for s in np.linspace(0, 1, 7):
            x, z = c[0] + math.cos(b) * w * (s - 0.5) * 2 + 0.05 * math.sin(s * 7 + k), c[2] + math.sin(b) * w * (s - 0.5) * 1.6 + 0.05 * math.cos(s * 6 + k); P.append((x, max(0.012, float(f(x, z)) + 0.012 + 0.035 * math.sin(math.pi * s)), z))
        t.tube(P, 0.008 + 0.006 * h.u(), "rope", h.pick(["#4a958b", "#3f837b", "#5ea698", "#6fb3a0"]), 3, cap=False)
    P = []
    for s in np.linspace(0, 1, 40):
        a = 0.4 + s * 7.5; r = 0.55 + 0.35 * s; c = R(a, r); P.append((c[0], max(0.018, float(f(c[0], c[2])) + 0.03), c[2]))
    t.tube(P, 0.013, "rope", "#e2c893", 4)
    for i in range(2, 40, 4):         # corks on the head rope
        d = unit(np.array(P[i]) - np.array(P[i - 1])); t.add(aim(lathe([(0.012, -0.03), (0.048, -0.024), (0.048, 0.024), (0.012, 0.03)], 7, colour("#e8794f" if i % 3 else "#e9c08a"), crease=60), P[i], np.array(P[i]) + d), "plaster")
    t.hull([(x, y, z) for y, a, b in ((0, 0.72, 0.58), (0.36, 0.3, 0.24)) for x, z in [(math.cos(q) * a, math.sin(q) * b) for q in np.arange(8) / 8 * TAU]], "cloth")


@thing("net_rack")
def net_rack(t):
    H = 1.82
    for s in (-1, 1):
        t.rod((s * 1.12, -0.3, 0.3), (s * 1.12, H + 0.1, -0.03), 0.034, "bark", "#d9c6a6", 7, 0.028); t.rod((s * 1.12, -0.3, -0.3), (s * 1.12, H + 0.1, 0.03), 0.034, "bark", "#d9c6a6", 7, 0.028); t.stick((s * 1.12, 0.5, -0.2), (s * 1.12, 0.5, 0.2), 0.035, 0.05, "timber", GREY)
        for y in (H - 0.02, H, H + 0.02):
            t.add(torus(0.05, 0.007, colour("#d8c49a"), n=10, k=4, at=(s * 1.12, y, 0), M=RZ(0.3)), "rope")
    t.rod((-1.22, H + 0.03, 0), (1.22, H + 0.03, 0), 0.032, "bark", "#dcc9aa", 8)
    n, m = 34, 25; P = np.array([[(-1.02 + 2.04 * i / n, H - (H - 0.14) * j / m - 0.05 * abs(math.sin(i / n * math.pi * 4)) * (1 - j / m), 0.05 + 0.24 * (j / m) ** 1.5 + 0.03 * math.sin(i * 0.8) * (j / m)) for j in range(m + 1)] for i in range(n + 1)]); netting(t, P, "#4f938a", 0.0032, lambda u, v: 0.16 * v)
    top = P[:, 0]; t.tube(top, 0.012, "rope", "#e2c893", 5); t.tube(P[:, -1], 0.014, "rope", "#c9b080", 5)
    for i in range(1, n, 4):
        t.add(aim(lathe([(0.012, -0.03), (0.042, -0.026), (0.048, 0.0), (0.042, 0.026), (0.012, 0.03)], 9, colour("#e8794f"), crease=60), top[i], top[i] + (1, 0, 0)), "plaster")
        t.add(torus(0.038, 0.004, colour("#e2c893"), n=9, k=4, at=(P[i, 0, 0] + 0.03, H + 0.03, 0), M=RZ(math.pi / 2)), "rope")
    t.hull([(s * 1.05, y, z) for s in (-1, 1) for y, z in ((0.1, 0.27), (0.1, 0.33), (H - 0.05, 0.02), (H - 0.05, 0.08))], "cloth", HOLDS); t.box(-1.2, 1.2, H - 0.01, H + 0.065, -0.05, 0.05)
    for s in (-1, 1):
        t.hull([(s * 1.12 + e, y, z) for e in (-0.03, 0.03) for y, z in ((0, -0.3), (0, 0.3), (H, -0.03), (H, 0.03))], "wood")


@thing("buoy_ball")
def buoy_ball(t):
    t.add(ball(0.24, colour("#f3efe6"), sides=18, rings=11, at=(0, 0.26, 0), squash=(1, 1.02, 1)), "metal", gloss=0.45); t.add(lathe([(0.075, 0.47), (0.06, 0.5), (0.05, 0.53), (0.028, 0.555), (0.0, 0.56)], 12, colour("#8a8f8c")), "metal", gloss=0.3); t.add(torus(0.04, 0.012, colour("#8a8f8c"), n=12, k=6, at=(0, 0.575, 0), M=RX(math.pi / 2)), "metal"); t.add(lathe([(0.236, 0.292), (0.2475, 0.286), (0.2475, 0.236), (0.236, 0.23)], 18, colour("#2c3a44")), "metal"); t.tube(smoothline([(0.0, 0.60, 0.0), (0.06, 0.58, 0.05), (0.2, 0.45, 0.17), (0.28, 0.05, 0.24), (0.35, 0.012, 0.12), (0.2, 0.012, 0.32)], 4), 0.011, "rope", "#d9c69c", 5)


@thing("buoy_can")
def buoy_can(t):
    t.add(lathe([(0, 0), (0.17, 0), (0.2, 0.03), (0.2, 0.2), (0.21, 0.205), (0.21, 0.225), (0.2, 0.23), (0.2, 0.62), (0.21, 0.625), (0.21, 0.645), (0.2, 0.65), (0.16, 0.70), (0.05, 0.72), (0.04, 0.80), (0, 0.80)], 18, colour("#f1ede2")), "metal", gloss=0.25); t.add(lathe([(0.198, 0.355), (0.2085, 0.36), (0.2085, 0.505), (0.198, 0.51)], 18, colour("#2c3a44")), "metal", gloss=0.25); t.add(torus(0.065, 0.013, colour("#6f5a48"), n=14, k=6, at=(0, 0.87, 0), M=RX(math.pi / 2)), "metal")
    g = fine(lathe([(0.2015, 0.03), (0.2015, 0.20)], 18, colour("#6d7f52")), 0.08); k = smooth(0.0, 0.5, vnoise(g.p * 12, 4))[:, None]; g.c = mix(g.c, colour("#b9b39c"), k); t.add(g, "moss")
    t.drum(0.2, 0, 0.7, "metal", sides=6)


@thing("buoy_spar")
def buoy_spar(t):
    t.rod((0, 0.0, 0), (0.05, 2.0, 0), 0.016, "timber", OAK, 7); t.add(lathe([(0.02, 0.28), (0.13, 0.33), (0.165, 0.43), (0.165, 0.5), (0.13, 0.6), (0.02, 0.65)], 14, colour("#f3efe6"), crease=60).at(0.01, 0, 0), "plaster"); t.add(lathe([(0.16, 0.44), (0.172, 0.445), (0.172, 0.485), (0.16, 0.49)], 14, colour("#2c3a44")).at(0.01, 0, 0), "plaster"); t.add(lathe([(0.0, 0.0), (0.05, 0.0), (0.055, 0.1), (0.018, 0.12)], 10, colour("#5a5550")), "metal")
    t.add(grid(lambda u, v: (0.055 + 0.34 * u, 1.98 - 0.26 * v - 0.06 * u - 0.02 * math.sin(u * 6), 0.03 * math.sin(u * 7 + v)), 7, 3, "#f3efe6", lambda u, v: 0.7 * u), "cloth", both=True); t.tube(smoothline([(0.01, 0.12, 0.05), (0.12, 0.03, 0.12), (0.2, 0.012, 0.0), (0.05, 0.012, -0.2), (-0.12, 0.012, -0.08)], 5), 0.009, "rope", "#d9c69c", 5)


@thing("anchor")
def anchor(t):
    c = "#5d4a3f"; M = RX(-0.17); o = V(0.0, 0.03, 0.27)
    with t.at(*o, M=M):
        t.add(lathe([(0.022, 0.05), (0.03, 0.1), (0.026, 0.95), (0.03, 1.02), (0.022, 1.06)], 9, colour(c)), "metal"); t.add(torus(0.075, 0.015, colour(c), n=14, k=6, at=(0, 1.13, 0), M=RX(math.pi / 2)), "metal"); t.rod((-0.36, 0.93, 0.0), (0.36, 0.93, 0.0), 0.018, "metal", c, 8); [t.add(ball(0.032, colour(c), sides=8, rings=5, at=(s * 0.37, 0.93, 0)), "metal") for s in (-1, 1)]
        P = arc((0, 0.44, 0), 0.42, math.pi + 0.55, TAU - 0.55, 14); t.tube(P, np.concatenate([np.linspace(0.016, 0.03, 8), np.linspace(0.03, 0.016, 7)]), "metal", c, 8)
        for s in (-1, 1):
            e = P[0] if s < 0 else P[-1]; d = unit(e - (P[1] if s < 0 else P[-2])); q = unit(np.cross(d, (0, 0, 1))); g = [e + d * 0.12, e - d * 0.02 + V(0, 0, 0.085), e - d * 0.10, e - d * 0.02 - V(0, 0, 0.085)]; k = unit(V(-e[0], 0.35, 0)) * 0.012; loops = [[p - k for p in g], [p + k for p in g]]; t.add(loft(loops, c, True, 30, (True, True)), "metal", both=True)
    P = smoothline([(0, 1.1, 0.06), (0.1, 0.8, 0.14), (0.22, 0.3, 0.2), (0.28, 0.025, 0.3), (0.05, 0.02, 0.45), (-0.2, 0.02, 0.36)], 6); t.add(chain(P, 0.0065, colour("#6d5546"), 0.052), "metal"); t.hull([(x, y, z) for x in (-0.36, 0.36) for y, z in ((0.0, 0.2), (0.0, 0.36), (0.95, 0.05), (0.95, 0.17))], "metal")


@thing("bollard")
def bollard(t):
    t.add(lathe([(0, -0.1), (0.18, -0.1), (0.18, 0.025), (0.165, 0.04), (0.115, 0.055), (0.095, 0.1), (0.088, 0.3), (0.10, 0.36), (0.145, 0.39), (0.155, 0.43), (0.13, 0.47), (0.06, 0.49), (0, 0.492)], 16, colour("#33383a"), crease=40), "metal", gloss=0.3); t.nails([(math.sin(a) * 0.145, 0.036, math.cos(a) * 0.145) for a in np.arange(6) / 6 * TAU], (0, 1, 0), 0.014, "#5d6265")
    for i in range(3):
        t.add(torus(0.108, 0.016, colour("#d8c49a") * (1 - 0.06 * i), n=16, k=6, at=(0.004 * i, 0.13 + 0.03 * i, 0.003), M=RZ(0.05 * (i - 1))), "rope")
    t.tube(smoothline([(0.1, 0.14, 0.05), (0.14, 0.09, 0.13), (0.12, 0.02, 0.22), (-0.02, 0.017, 0.27), (-0.13, 0.017, 0.21)], 4), 0.016, "rope", "#d8c49a", 6); t.drum(0.15, 0, 0.485, "metal", sides=8, r2=0.14)


@thing("rope_coil")
def rope_coil(t):
    h = t.h; P = []
    for i in range(150):
        k = i / 149; turn = k * 6.0; lay = int(turn); r = 0.31 - 0.028 * (turn % 3); a = turn * TAU; P.append((math.cos(a) * r * 1.02, 0.022 + 0.037 * (turn / 1.5) * 0.78 + 0.004 * math.sin(a * 3 + lay), math.sin(a) * r))
    P = P[::2] + [(0.36, 0.13, 0.06), (0.37, 0.05, 0.14), (0.33, 0.02, 0.28), (0.18, 0.02, 0.36)]; t.tube(P, 0.0205, "rope", "#e0cba0", 5, turns=0.5)
    for a in (0.9, 3.4):
        d = V(math.cos(a), 0, math.sin(a)); t.add(torus(0.075, 0.009, colour("#cdb68a"), n=10, k=4, at=d * 0.275 + V(0, 0.085, 0), M=np.stack([d, np.cross(d, UP), UP], 1) @ np.diag([0.75, 1, 1.1])), "rope")


@thing("oars")
def oars(t):
    oar(t, (0.1, 0.02, 0.5), (0.03, 2.42, 0.03), blade_="#d9694f"); oar(t, (-0.13, 0.02, 0.44), (-0.03, 2.38, 0.03), blade_="#d9694f")


def ring_buoy(t, R=0.29, r=0.075):
    for i in range(4):
        q = math.pi / 4 + i * math.pi / 2; [t.add(tube(arc((0, 0, 0), R, q + a0, q + a1, m), r, c, 9, cap=False).xf(np.diag([1, 1, 0.8]), (0, 0, 0)), "plaster", gloss=0.25) for a0, a1, m, c in ((-0.33, 0.33, 3, "#e2553a"), (0.33, math.pi / 2 - 0.33, 4, "#f4efe4"))]
    for i in range(4):
        a0, a1 = math.pi / 4 + i * math.pi / 2, math.pi / 4 + (i + 1) * math.pi / 2; P = [(math.cos(a) * (R + r + 0.012 + 0.0 + 0.035 * math.sin(math.pi * k) * (1 if math.sin(a) < 0.5 else -0.2)), math.sin(a) * (R + r + 0.012) - 0.035 * math.sin(math.pi * k), 0.0) for k, a in zip(np.linspace(0, 1, 9), np.linspace(a0, a1, 9))]; t.tube(P, 0.0065, "rope", "#e6d6ae", 5); d = V(math.cos(a0), math.sin(a0), 0); t.add(torus(r * 1.03, 0.009, colour("#e6d6ae"), n=12, k=4, at=d * R, M=np.stack([d, np.cross(d, V(0, 0, 1)), V(0, 0, 0.8)], 1)), "rope")


@thing("lifebuoy")
def lifebuoy(t):
    t.foot = 0
    with t.at(0, 0, 0.068):
        ring_buoy(t)
    t.rod((0, 0.2, 0), (0, 0.2, 0.09), 0.012, "timber", OAK, 7)


@thing("lifebuoy_post")
def lifebuoy_post(t):
    t.stick((0, -0.4, 0), (0, 1.72, 0), 0.09, 0.09, "timber", "#f0e6d2", 0.008, up=(0, 0, 1)); t.add(lathe([(0.075, 1.71), (0.08, 1.725), (0, 1.79)], 4, colour("#d9694f"), crease=10).xf(RY(math.pi / 4)), "metal")
    for i in range(5):
        t.stick((-0.36, 0.77 + 0.17 * i, 0.055), (0.36, 0.77 + 0.17 * i, 0.055), 0.164, 0.022, "painted", "#f1eadb", 0.004, "#b9a27c", up=(0, 0, 1))
    with t.at(0, 1.12, 0.13):
        ring_buoy(t, 0.27, 0.07)
    t.rod((0, 1.33, 0.06), (0, 1.35, 0.19), 0.013, "timber", OAK, 7); t.tube(np.concatenate([curl((0.3, 0.86, 0.09), 0.07, 0.066, k, 1.0, 14) + V(0, 0, 0.008 * i) for i, k in enumerate((0, 0.3, 0.6, 0.9))]), 0.007, "rope", "#e2b04a", 5); t.box(-0.05, 0.05, 0, 1.75, -0.05, 0.05); t.box(-0.36, 0.36, 0.68, 1.54, 0.04, 0.2)


def pot_of(t):
    """A trap: hoops, tarred net, a wooden foot, a funnel at each end."""
    c = "#2f3a38"; L = 0.34; W = 0.24; H = 0.40
    for x in (-L, 0.0, L):
        t.tube(np.concatenate([[(x, 0.03, W)], [(x, 0.18 + 0.21 * math.sin(a), W * math.cos(a)) for a in np.linspace(0, math.pi, 8)], [(x, 0.03, -W)]]), 0.012, "timber", "#a98a62", 4, cap=False)
    for z in (-W + 0.02, 0, W - 0.02):
        t.stick((-L - 0.02, 0.02, z), (L + 0.02, 0.02, z), 0.045, 0.03, "timber", "#b99a70", 0.004)
    t.stick((-L, 0.395, 0), (L, 0.395, 0), 0.03, 0.025, "timber", "#b99a70", 0.004)
    A = [(0.03, W)] + [(0.18 + 0.205 * math.sin(a), W * math.cos(a)) for a in np.linspace(0, math.pi, 13)] + [(0.03, -W)]; P = np.array([[(-L + 2 * L * i / 12, y - 0.012 * math.sin(i / 12 * TAU * 1.0) ** 2, z) for y, z in A] for i in range(13)]); netting(t, P, c, 0.003, None, True, (2, 10))
    for s in (-1, 1):                 # the ends, drawn in to a ring
        Q = np.array([[(s * (L - 0.12 * k), 0.19 + (y - 0.19) * (1 - 0.72 * k), z * (1 - 0.72 * k)) for y, z in A[::1]] for k in np.linspace(0, 1, 5)]); netting(t, Q, c, 0.0028, None, True, (1, 10))
    t.tube(smoothline([(L, 0.3, 0.1), (L + 0.03, 0.2, 0.2), (0.1, 0.42, 0.16), (-0.1, 0.40, 0.05), (-0.2, 0.41, -0.05)], 3), 0.009, "rope", "#e8794f", 3)


@thing("crab_pot")
def crab_pot(t):
    pot_of(t); t.box(-0.36, 0.36, 0, 0.3, -0.24, 0.24); t.box(-0.35, 0.35, 0.3, 0.4, -0.13, 0.13)


@thing("crab_pots")
def crab_pots(t):
    for x, y, z, yaw in ((-0.37, 0, 0.02, 0.05), (0.37, 0, -0.01, -0.06), (-0.33, 0.41, 0.0, -0.1), (0.38, 0.41, 0.03, 0.12)):
        with t.at(x, y, z, yaw=yaw):
            pot_of(t)
    with t.at(0.02, 0.03, 0.31, M=RY(0.1) @ RX(0.0)):
        t.add(ball(0.1, colour("#e8794f"), sides=12, rings=8, at=(0.1, 0.08, 0.04)), "metal", gloss=0.4); t.tube(smoothline([(0.1, 0.18, 0.04), (0.0, 0.1, 0.02), (-0.15, -0.01, 0.05), (-0.4, -0.01, 0.0)], 4), 0.009, "rope", "#e2b04a", 5)
    t.box(-0.72, 0.72, 0, 0.72, -0.24, 0.25); t.box(-0.68, 0.7, 0.72, 0.81, -0.13, 0.14)


@thing("crane_hand")
def crane_hand(t):
    c = "#c9a63c"; k = "#33383a"; t.add(bx(-0.32, 0.32, -0.4, 0.12, -0.32, 0.32, "#c4baa8", 0.02), "concrete"); t.nails([(sx * 0.2, 0.15, sz * 0.2) for sx in (-1, 1) for sz in (-1, 1)], (0, 1, 0), 0.02, "#5d6265"); t.add(lathe([(0.24, 0.12), (0.24, 0.145), (0.12, 0.15), (0.105, 0.2), (0.1, 1.3), (0.085, 2.7), (0.1, 2.72), (0.1, 2.85), (0.0, 2.86)], 14, colour(c)), "metal", gloss=0.25)
    t.stick((0, 2.79, -0.35), (0, 2.79, 2.32), 0.09, 0.12, "metal", c, 0.008, "#8a6a4a"); t.stick((0, 1.35, 0.08), (0, 2.71, 1.45), 0.07, 0.07, "metal", c, 0.008, "#8a6a4a", up=(1, 0, 0)); t.tube([(0, 3.05, 0.0), (0, 2.86, 2.2)], 0.012, "metal", k, 6); t.rod((0, 2.85, 0), (0, 3.08, 0), 0.03, "metal", c, 8); t.tube([(0, 3.05, 0.0), (0, 2.86, -0.32)], 0.012, "metal", k, 6)
    for z, r in ((2.2, 0.085), (0.0, 0.07)):          # wheels the rope runs over
        t.add(aim(lathe([(0, -0.022), (r, -0.022), (r * 0.82, 0), (r, 0.022), (0, 0.022)], 14, colour(k)), (0.0, 2.72 if z else 2.98, z), (1, 2.72 if z else 2.98, z)), "metal")
    t.tube([(0.0, 2.72, 2.285), (0.0, 1.62, 2.285)], 0.010, "rope", "#d8c49a", 5); t.add(ball(0.06, colour(k), sides=10, rings=6, at=(0, 1.58, 2.285), squash=(0.8, 1.2, 0.8)), "metal"); t.tube(smoothline([(0, 1.52, 2.285), (0, 1.44, 2.285), (0, 1.37, 2.25), (0, 1.32, 2.285), (0, 1.36, 2.34), (0, 1.42, 2.345)], 4), 0.014, "metal", k, 7)
    t.tube([(0.0, 2.65, 2.13), (0.0, 1.35, 0.27)], 0.008, "rope", "#d8c49a", 4)
    # the winch on its side
    for s in (-1, 1):
        t.stick((s * 0.13, 0.98, 0.09), (s * 0.13, 1.3, 0.3), 0.12, 0.02, "metal", c, 0.004, up=(1, 0, 0))
    t.rod((-0.13, 1.17, 0.27), (0.13, 1.17, 0.27), 0.055, "rope", "#cdb68a", 12); t.rod((-0.17, 1.17, 0.27), (0.21, 1.17, 0.27), 0.016, "metal", k, 8); t.add(aim(lathe([(0, -0.012), (0.12, -0.012), (0.125, 0), (0.12, 0.012), (0, 0.012)], 18, colour(k)), (0.165, 1.17, 0.27), (1, 1.17, 0.27)), "metal"); t.stick((0.205, 1.17, 0.27), (0.205, 0.93, 0.36), 0.03, 0.014, "metal", k, 0.003, up=(1, 0, 0), tone=0); t.rod((0.2, 0.93, 0.36), (0.33, 0.93, 0.36), 0.016, "timber", OAK, 8)
    t.box(-0.32, 0.32, -0.3, 0.13, -0.32, 0.32, "stone"); t.drum(0.12, 0.1, 2.75, "metal", sides=6); t.box(-0.05, 0.05, 2.73, 2.852, -0.35, 2.32, "metal")


@thing("fuel_pump")
def fuel_pump(t):
    c = "#f1ece0"; t.add(bx(-0.26, 0.26, -0.05, 0.08, -0.2, 0.2, "#b9b1a2", 0.012), "concrete"); a, b = 0.23, 0.165
    body = [(-a, 0.08), (a, 0.08), (a, 1.2)] + [(a * math.cos(q), 1.2 + 0.2 * math.sin(q)) for q in np.linspace(0, math.pi, 13)][1:-1] + [(-a, 1.2)]; t.add(extrude(body, 2 * b, None, (0, 0, -b), colour(c), 0.016), "metal", gloss=0.55); t.add(extrude([(x * 0.86, 0.80 + (y - 0.8) * 0.93) for x, y in body if y > 1.1] + [(-a * 0.86, 0.84), (a * 0.86, 0.84)], 0.008, None, (0, 0, b - 0.002), colour("#f7f3e8"), 0.002), "metal", raw=True, gloss=0.4)
    t.add(aim(lathe([(0, 0), (0.12, 0), (0.125, 0.012), (0.115, 0.018), (0.11, 0.01), (0, 0.01)], 20, colour("#dcdfdd")), (0, 1.19, b + 0.005), (0, 1.19, 9)), "metal", gloss=0.7); t.add(aim(lathe([(0, 0.0), (0.11, 0.0)], 20, colour("#fbf6e6")), (0, 1.19, b + 0.0165), (0, 1.19, 9)), "plaster", raw=True); [t.stick((math.sin(q) * 0.082, 1.19 + math.cos(q) * 0.082, b + 0.0175), (math.sin(q) * 0.1, 1.19 + math.cos(q) * 0.1, b + 0.0175), 0.006, 0.001, "plaster", TAR, 0.0002, up=(0, 0, 1), tone=0) for q in np.arange(10) / 10 * TAU]; t.stick((-0.03, 1.165, b + 0.0185), (0.068, 1.245, b + 0.0185), 0.009, 0.0015, "metal", RED, 0.0003, up=(0, 0, 1), tone=0)
    t.add(bx(-0.12, 0.12, 0.90, 0.97, b + 0.004, b + 0.012, "#1f2426", 0.002), "metal", raw=True); [t.add(bx(-0.105 + 0.045 * i, -0.07 + 0.045 * i, 0.912, 0.958, b + 0.012, b + 0.0135, "#efe9da", 0.0005), "plaster", raw=True) for i in range(5)]; t.add(bx(-0.17, 0.17, 0.18, 0.72, b - 0.002, b + 0.006, c, 0.004), "metal", gloss=0.5); t.rod((0.13, 0.45, b), (0.13, 0.45, b + 0.02), 0.012, "metal", IRON, 8)
    t.add(bx(a - 0.005, a + 0.035, 0.98, 1.12, -0.05, 0.05, "#3a3f41", 0.008), "metal"); t.tube(smoothline([(a + 0.02, 1.2, 0.05), (a + 0.05, 1.16, 0.0), (a + 0.05, 1.04, -0.02)], 4), 0.014, "metal", "#8f9391", 7); t.tube(smoothline([(a + 0.02, 1.2, 0.05), (a + 0.05, 1.05, 0.1), (a + 0.08, 0.5, 0.12), (a + 0.05, 0.2, 0.05), (a + 0.05, 0.35, -0.1), (a, 0.62, -0.12)], 5), 0.013, "metal", TAR, 7)
    t.add(ball(0.1, colour("#fff2d6"), sides=16, rings=10, at=(0, 1.475, 0), squash=(1, 0.75, 0.5)), "plaster", raw=True, glow=0.9, gloss=0.5); t.add(lathe([(0.05, 1.39), (0.06, 1.41), (0.05, 1.42)], 12, colour(RED)), "metal"); t.box(-0.24, 0.24, 0, 1.4, -b, b, "metal")


@thing("fender_tyre")
def fender_tyre(t):
    t.foot = 0; o = V(0, -0.76, 0.11); t.add(aim(lathe([(0.17, -0.06), (0.2, -0.085), (0.27, -0.095), (0.305, -0.08), (0.315, -0.055), (0.318, 0.055), (0.305, 0.08), (0.27, 0.095), (0.2, 0.085), (0.17, 0.06), (0.2, 0.05), (0.27, 0.055), (0.285, 0.0), (0.27, -0.055), (0.2, -0.05), (0.17, -0.06)], 24, colour("#2b2a28"), crease=30), o, o + V(0, 0, 1)), "metal", gloss=0.05)
    for i in range(24):
        a = TAU * i / 24; d = V(math.cos(a), math.sin(a), 0); t.stick(o + d * 0.319 + V(0, 0, -0.05), o + d * 0.319 + V(0, 0, 0.05), 0.02, 0.008, "metal", "#22211f", 0.002, tone=0, up=d)
    for s in (-1, 1):
        t.tube(smoothline([(s * 0.03, 0, 0.012), (s * 0.05, -0.25, 0.09), (s * 0.04, -0.44, 0.215), (s * 0.03, -0.56, 0.17), (s * 0.03, -0.5, 0.05), (s * 0.03, -0.3, 0.02)], 4), 0.012, "rope", "#cdb68a", 5)
    t.add(torus(0.035, 0.008, colour(IRON), n=12, k=5, at=(0, -0.01, 0.02), M=RX(math.pi / 2)), "metal")


@thing("mooring_post")
def mooring_post(t):
    g = lathe([(0.13, -1.5), (0.125, 0.2), (0.12, 0.9), (0.118, 1.05), (0.10, 1.12), (0.0, 1.15)], 12, colour("#a98f72")); g = fine(g, 0.3); k = smooth(0.35, -0.6, g.p[:, 1])[:, None]; g.c = mix(g.c, colour("#4f5a3c"), k * 0.8); g.p[:, [0, 2]] *= (1 + 0.05 * vnoise(g.p * (6, 1.5, 6), 3))[:, None]; t.add(g, "timber", along=(0, 1, 0)); h = t.h
    for i in range(3):
        t.add(torus(0.135, 0.017, colour("#dcc89e") * (1 - 0.05 * i), n=16, k=6, at=(0, 0.74 + 0.034 * i, 0), M=RZ(0.06 * (i - 1))), "rope")
    t.tube(smoothline([(0.13, 0.74, 0.04), (0.17, 0.66, 0.08), (0.16, 0.45, 0.09), (0.15, 0.28, 0.06)], 4), 0.016, "rope", "#dcc89e", 6); [t.add(ball(0.02, colour("#d8d2c0"), sides=5, rings=3, at=(math.cos(a) * 0.127, y, math.sin(a) * 0.127)), "rock") for a, y in zip(h.u(0, TAU, 12), h.u(-0.7, 0.12, 12))]; t.drum(0.125, -1.5, 1.14, "wood", sides=6)


@thing("fish_scales")
def fish_scales(t):
    t.foot = 0; t.tube(smoothline([(0.0, -0.04, 0), (0.02, -0.02, 0), (0.0, 0.0, 0), (-0.02, -0.02, 0)], 3), 0.005, "metal", IRON, 5); o = V(0, -0.19, 0); t.add(aim(lathe([(0, -0.035), (0.125, -0.035), (0.14, -0.02), (0.14, 0.03), (0.13, 0.036), (0.125, 0.03)], 20, colour("#5f8f8a")), o, o + V(0, 0, 1)), "metal", gloss=0.5); t.add(aim(lathe([(0, 0.031), (0.125, 0.031)], 20, colour("#f7f1e0")), o, o + V(0, 0, 1)), "plaster", raw=True)
    [t.stick(o + V(math.sin(q) * 0.095, math.cos(q) * 0.095, 0.032), o + V(math.sin(q) * 0.115, math.cos(q) * 0.115, 0.032), 0.006, 0.001, "plaster", TAR, 0.0002, up=(0, 0, 1), tone=0) for q in np.arange(12) / 12 * TAU]; t.stick(o + V(0.01, -0.03, 0.034), o + V(-0.03, 0.1, 0.034), 0.008, 0.002, "metal", RED, 0.0005, up=(0, 0, 1), tone=0); t.rod(o + V(0, -0.14, 0), o + V(0, -0.22, 0), 0.008, "metal", BRASS, 7)
    c = V(0, -0.74, 0); t.add(lathe([(0.0, -0.06), (0.1, -0.05), (0.18, -0.02), (0.215, 0.02), (0.22, 0.03), (0.212, 0.03), (0.17, -0.01), (0.0, -0.045)], 20, colour("#c9a24a"), crease=60).at(*c), "metal", gloss=0.6, both=True); [t.tube([o + V(0, -0.22, 0), c + V(math.sin(a) * 0.212, 0.025, math.cos(a) * 0.212)], 0.0025, "metal", "#8f9391", 3) for a in (0.3, 2.4, 4.5)]


@thing("fish_rack")
def fish_rack(t):
    H = 2.0; h = t.h
    for s in (-1, 1):
        t.rod((s * 1.1, -0.3, 0.42), (s * 1.1, H + 0.1, -0.02), 0.032, "bark", "#d9c6a6", 7, 0.026); t.rod((s * 1.1, -0.3, -0.42), (s * 1.1, H + 0.1, 0.02), 0.032, "bark", "#d9c6a6", 7, 0.026)
        [t.add(torus(0.048, 0.007, colour("#d8c49a"), n=8, k=3, at=(s * 1.1, H - 0.01 + 0.02 * i, 0), M=RZ(0.25)), "rope") for i in range(3)]
    for y, z in ((H + 0.03, 0.0), (1.45, 0.14), (1.45, -0.14)):
        t.rod((-1.2, y, z), (1.2, y, z), 0.024, "bark", "#dcc9aa", 7)
    for y, z, n in ((H, 0.0, 9), (1.42, 0.14, 8), (1.42, -0.14, 8)):
        for i in range(n):
            x = -0.98 + 1.96 * i / (n - 1) + h.g(0.02); L = 0.36 + h.g(0.03); yaw = h.g(0.35)
            with t.at(x, y, z, yaw=yaw):
                c = h.tone(colour("#d9b983"), 0.12, 0.05); dark = c * colour("#a9835a") * 1.35
                for q in (-1, 1):     # split down to the tail, hung over the pole: a tail, a narrow root, shoulders, and no head
                    W = np.array([(0.0, 0.006), (0.13, 0.016), (0.45, 0.036), (0.80, 0.060), (0.96, 0.052), (1.0, 0.030)]); P = np.array([[(w * (u + 0.10 * math.sin(4 * v + i)), 0.028 - L * v, q * (0.030 + 0.020 * math.sin(math.pi * v) + 0.018 * (1 - abs(u)) * min(1, v * 3))) for u in (-1, 0, 1)] for v, w in W]); C = np.array([[c * (0.86 + 0.2 * v) if u else dark * 1.12 for u in (-1, 0, 1)] for v, w in W])
                    t.add(sheet(P, C), "plaster", both=True, sway=0.05, gloss=0.15)
                    t.add(Geo([(0, 0.03, q * 0.02), (-0.048, 0.085, q * 0.030), (-0.012, 0.066, q * 0.024), (0.014, 0.066, q * 0.024), (0.05, 0.082, q * 0.032)], [(0, 2, 1), (0, 3, 2), (0, 4, 3)], (0, 0, q), dark), "plaster", both=True)
                t.stick((0, 0.047, -0.030), (0, 0.047, 0.030), 0.036, 0.010, "rope", "#efe0ba", 0.001, tone=0)
    t.box(-1.15, 1.15, H - 0.0, H + 0.055, -0.035, 0.035)
    for s in (-1, 1):
        t.hull([(s * 1.1 + e, y, z) for e in (-0.03, 0.03) for y, z in ((0, -0.42), (0, 0.42), (H, -0.03), (H, 0.03))], "wood")


# ======================================================================
# surf
# ======================================================================
@thing("board_rack_6")
def board_rack_6(t):
    c = "#e6cb9e"; a = 1.8
    for s in (-1, 1):
        t.stick((s * a, 0.0, -0.3), (s * a, 0.05, 0.36), 0.07, 0.06, "timber", c, 0.008, up=UP); t.stick((s * a, 0.03, -0.1), (s * a, 1.2, 0.02), 0.08, 0.06, "timber", c, 0.008, up=(1, 0, 0)); t.stick((s * a, 0.06, -0.28), (s * a, 0.82, -0.02), 0.05, 0.05, "timber", c, 0.006, up=(1, 0, 0))
    t.stick((0, 0.0, -0.28), (0, 0.04, 0.34), 0.06, 0.05, "timber", c, 0.008); t.stick((0, 0.03, -0.1), (0, 1.12, 0.015), 0.07, 0.05, "timber", c, 0.008, up=(1, 0, 0))
    t.stick((-a, 1.11, 0.06), (a, 1.11, 0.06), 0.10, 0.045, "timber", c, 0.010, "#f1dfba"); t.stick((-a, 0.03, 0.3), (a, 0.03, 0.3), 0.13, 0.035, "timber", c, 0.008, "#f1dfba"); t.stick((-a + 0.04, 0.052, 0.27), (a - 0.04, 0.052, 0.27), 0.11, 0.012, "cloth", "#6f8f8c", 0.004, tone=0)
    for i in range(7):                # pegs between them, wound with rope
        x = -1.8 + 0.6 * i
        if 0 < i < 6:
            t.rod((x, 1.115, 0.09), (x, 1.16, 0.30), 0.017, "timber", "#d2ad78", 8); t.rod((x, 1.12, 0.12), (x, 1.156, 0.285), 0.024, "rope", "#ecd9b0", 8); t.add(bx(x - 0.02, x + 0.02, 0.045, 0.12, 0.33, 0.36, c, 0.006), "timber")
    t.stick((-0.42, 1.0, 0.055), (0.42, 1.0, 0.055), 0.12, 0.02, "painted", CORAL, 0.005, "#e6cb9e", up=(0, 0, 1)); w = [((-0.32 + 0.08 * i, 0.022 * math.sin(i * 1.6)), (-0.24 + 0.08 * i, 0.022 * math.sin((i + 1) * 1.6))) for i in range(8)]; stencil(t, w, (0, 1.0, 0.0655), np.eye(3), CREAM, 0.012)
    t.box(-a - 0.03, a + 0.03, 1.06, 1.14, 0.0, 0.11); t.box(-a, a, 0, 0.055, 0.2, 0.37)
    for s in (-1, 1):
        t.box(s * a - 0.035, s * a + 0.035, 0, 1.2, -0.12, 0.05)


@thing("board_stand")
def board_stand(t):
    c = "#e6cb9e"
    for s in (-1, 1):
        t.stick((s * 0.15, 0.02, -0.23), (s * 0.15, 0.02, 0.24), 0.05, 0.04, "timber", c, 0.007); t.stick((s * 0.15, 0.03, -0.12), (s * 0.15, 1.0, -0.025), 0.045, 0.035, "timber", c, 0.006, up=(1, 0, 0)); t.rod((s * 0.15, 0.98, -0.02), (s * 0.15, 1.02, 0.12), 0.015, "timber", "#d2ad78", 8); t.rod((s * 0.15, 0.985, 0.0), (s * 0.15, 1.018, 0.112), 0.022, "rope", "#ecd9b0", 8)
    t.stick((-0.2, 0.045, 0.15), (0.2, 0.045, 0.15), 0.16, 0.016, "cloth", "#6f8f8c", 0.004, tone=0); t.stick((-0.17, 0.05, 0.235), (0.17, 0.05, 0.235), 0.03, 0.06, "timber", c, 0.006); t.stick((-0.17, 0.55, -0.07), (0.17, 0.55, -0.07), 0.05, 0.025, "timber", c, 0.005, up=(0, 0, 1)); t.stick((-0.17, 0.95, -0.03), (0.17, 0.95, -0.03), 0.05, 0.025, "timber", c, 0.005, up=(0, 0, 1))


@thing("board_arms")
def board_arms(t):
    t.foot = 0; c = "#e6cb9e"; t.stick((0, -0.12, 0.015), (0, 0.55, 0.015), 0.07, 0.03, "timber", c, 0.006, up=(0, 0, 1)); t.rod((0, -0.01, 0.02), (0, 0.03, 0.34), 0.018, "timber", "#d2ad78", 9); t.rod((0, 0.0, 0.05), (0, 0.027, 0.32), 0.026, "rope", "#ecd9b0", 9); t.rod((0, 0.48, 0.02), (0, 0.5, 0.2), 0.014, "timber", "#d2ad78", 8); t.nails([(0, 0.2, 0.031), (0, -0.09, 0.031)], r=0.008)


@thing("wax_display")
def wax_display(t):
    c = "#efe3c8"; a, b, H = 0.26, 0.19, 1.5; h = t.h
    for s in (-1, 1):
        t.stick((s * a, 0, 0), (s * a, H - 0.02, 0), 0.022, 2 * b, "painted", c, 0.005, "#c9ae80", up=(0, 0, 1))
    t.stick((-a, H, 0), (a, H, 0), 2 * b + 0.02, 0.024, "painted", c, 0.006, "#c9ae80"); t.stick((-a, H / 2, -b + 0.008), (a, H / 2, -b + 0.008), H - 0.06, 0.012, "painted", "#7fb3ae", 0.002, up=(0, 0, 1), tone=0)
    for y in (0.12, 0.45, 0.78, 1.1):
        t.stick((-a, y, 0), (a, y, 0), 2 * b - 0.02, 0.018, "painted", c, 0.004, "#c9ae80")
    for i in range(4):                # cakes of wax in paper
        for k in range(3 if i % 2 else 2):
            t.add(lathe([(0, 0), (0.037, 0), (0.039, 0.003), (0.039, 0.021), (0.037, 0.024), (0, 0.024)], 12, colour(["#f6f1e2", "#f3a7b4", "#9fd3d6", "#f4d77a"][i])).at(-0.185 + 0.122 * i, 1.11 + 0.0245 * k, 0.08 + 0.004 * k), "plaster", gloss=0.2); t.add(lathe([(0.0395, 0.006), (0.0395, 0.018)], 12, colour("#e8694a" if i % 2 else NAVY)).at(-0.185 + 0.122 * i, 1.11 + 0.0245 * k, 0.08 + 0.004 * k), "plaster", raw=True, both=True)
    fin = lambda s: [(0, 0), (0.105 * s, 0), (0.10 * s, 0.03 * s), (0.085 * s, 0.065 * s), (0.055 * s, 0.1 * s), (0.02 * s, 0.118 * s), (0.028 * s, 0.09 * s), (0.028 * s, 0.05 * s), (0.015 * s, 0.02 * s)]
    for i in range(4):
        t.add(extrude(fin(1.0 + 0.15 * (i % 2)), 0.007, RY(-0.35), (-0.24 + 0.115 * i, 0.79, 0.02), colour(["#e8694a", "#f2ede0", "#2f8f8c", "#23303a"][i]), 0.0025), "plaster", gloss=0.85)
    for i in range(3):                # leashes, coiled
        o = V(-0.15 + 0.15 * i, 0.60, -0.02); t.tube(np.concatenate([curl(o + V(0, 0, 0.012 * k), 0.062, 0.058, 0.4 * k, 1.0, 14) for k in range(3)]), 0.006, "plaster", ["#2f8f8c", "#23303a", "#e8694a"][i], 5, gloss=0.6); t.stick(o + V(-0.02, -0.075, 0.015), o + V(0.05, -0.085, 0.015), 0.035, 0.012, "cloth", "#23303a", 0.003, up=(0, 0, 1), tone=0)
    for i in range(5):                # sun cream and a tub of something
        t.add(lathe([(0, 0), (0.022, 0.0), (0.024, 0.006), (0.024, 0.11), (0.016, 0.125), (0.012, 0.13), (0.012, 0.15), (0, 0.15)], 10, colour(["#f0a63a", "#f4e9cf"][i % 2])).at(-0.2 + 0.07 * i, 0.129, 0.07), "plaster", gloss=0.5)
    t.add(lathe([(0, 0), (0.05, 0), (0.052, 0.004), (0.052, 0.09), (0.055, 0.092), (0.055, 0.112), (0, 0.114)], 14, colour("#7fb3ae")).at(0.17, 0.129, 0.05), "plaster", gloss=0.4); t.box(-a - 0.01, a + 0.01, 0, H + 0.01, -b, b)


@thing("shaping_stand")
def shaping_stand(t):
    for z in (-0.5, 0.5):
        t.stick((-0.24, 0.02, z), (0.24, 0.02, z), 0.09, 0.04, "timber", "#cfae80", 0.006); t.stick((0, 0.02, z - 0.16), (0, 0.02, z + 0.16), 0.09, 0.04, "timber", "#cfae80", 0.006); t.stick((0, 0.03, z), (0, 0.68, z), 0.08, 0.08, "timber", "#cfae80", 0.008, up=(0, 0, 1)); t.stick((-0.2, 0.7, z), (0.2, 0.7, z), 0.08, 0.05, "timber", "#cfae80", 0.006)
        for s in (-1, 1):
            t.stick((s * 0.19, 0.68, z), (s * 0.24, 0.87, z), 0.08, 0.04, "timber", "#cfae80", 0.006, up=(1, 0, 0)); t.add(bx(s * 0.24 - 0.035, s * 0.24 + 0.035, 0.84, 0.90, z - 0.055, z + 0.055, "#8fb0ad", 0.014), "cloth"); t.stick((0, 0.3, z), (s * 0.18, 0.68, z), 0.05, 0.03, "timber", "#cfae80", up=(0, 0, 1))
    h = t.h; g = [ball(h.u(0.006, 0.016), colour("#fbf9f1"), sides=5, rings=3, at=(h.g(0.3), 0.006, h.g(0.5)), squash=(1.4, 0.5, 1)) for _ in range(70)]; t.add(g, "plaster"); g = lathe([(0.5, 0.001), (0.44, 0.007), (0.3, 0.02), (0.12, 0.03), (0, 0.032)], 30, colour("#efe9da"), squash=(0.72, 1.3)); a = np.arctan2(g.p[:, 2], g.p[:, 0]); g.p[:, [0, 2]] *= (1 + 0.10 * np.sin(3 * a + 1) + 0.06 * np.sin(7 * a) + 0.03 * np.sin(13 * a + 2))[:, None]; g.p[:, 1] *= 1 + 0.5 * vnoise(g.p * 9, 2); t.add(g, "plaster", raw=True)


@thing("board_blank")
def board_blank(t):
    L = 2.3; loops = []; n = 17
    for i in range(n):
        k = i / (n - 1); z = (k - 0.5) * L; w = 0.275 * max(0.12, (1 - abs(2 * k - 1.04) ** 2.7)) ** 0.55; r = 0.10 * max(0, (k - 0.55) / 0.45) ** 2.2 + 0.03 * max(0, (0.25 - k) / 0.25) ** 2; hh = 0.032 + 0.014 * math.sin(math.pi * min(1, max(0, k))) ; loops.append([(math.cos(a) * w * (1 if abs(math.cos(a)) < 0.9 else 1.0), 0.045 + r + hh * math.copysign(abs(math.sin(a)) ** 0.55, math.sin(a)), z) for a in np.arange(14) / 14 * TAU][::-1])
    g = loft(loops, "#fbf8ee", True, 42, (True, True)); g.c *= (1 + 0.03 * vnoise(g.p * (22, 5, 6), 3))[:, None]; t.add(g, "plaster"); t.tube([(0, 0.086 + 0.10 * max(0, (z / L + 0.5 - 0.55) / 0.45) ** 2.2 + 0.03 * max(0, (0.25 - z / L - 0.5) / 0.25) ** 2 + 0.006, z) for z in np.linspace(-1.1, 1.05, 14)], 0.0022, "plaster", "#5b6b7a", 3, raw=True)
    with t.at(0.12, 0.092, -0.3, yaw=0.6):
        t.add(bx(-0.035, 0.035, 0, 0.035, -0.12, 0.12, "#e0bd86", 0.006), "timber"); t.add(bx(-0.033, 0.033, -0.003, 0.004, -0.115, 0.115, "#8a5a3a", 0.001), "rock")


@thing("wetsuit")
def wetsuit(t):
    t.foot = 0; t.dirt = 0; k = "#22262a"; hanger(t, 0, -0.05, 0)
    def tube_cloth(path, rx, rz, col, n=10, sway=None):
        path = np.asarray(path, float); a = np.arange(n) / n * TAU; loops = [[p + V(math.cos(b) * x, 0, math.sin(b) * z) for b in a] for p, x, z in zip(path, rx, rz)]; g = loft(loops, col, True, 70, (True, True)); g.sway = sway(g.p) if sway else np.zeros(len(g.p)); t.add(g, "cloth", gloss=0.25)
    sw = lambda p: 0.18 * np.clip(-(p[:, 1] + 0.3), 0, 1); body = [(0, y, 0) for y in (-0.10, -0.15, -0.24, -0.4, -0.55, -0.68, -0.78)]; tube_cloth(body, [0.075, 0.18, 0.205, 0.19, 0.165, 0.17, 0.18], [0.03, 0.045, 0.06, 0.06, 0.055, 0.055, 0.05], k, 12, sw)
    for s in (-1, 1):
        tube_cloth([(s * 0.17, -0.17, 0), (s * 0.235, -0.24, 0.0), (s * 0.255, -0.42, 0.005), (s * 0.262, -0.60, 0.01), (s * 0.265, -0.72, 0.012)], [0.05, 0.056, 0.05, 0.042, 0.038], [0.035, 0.04, 0.036, 0.03, 0.028], CORAL if s > 0 else k, 8, sw); tube_cloth([(s * 0.095, -0.74, 0), (s * 0.10, -0.9, 0), (s * 0.105, -1.12, 0.006), (s * 0.108, -1.34, 0.01), (s * 0.11, -1.48, 0.012)], [0.088, 0.082, 0.066, 0.056, 0.048], [0.05, 0.048, 0.042, 0.036, 0.032], k, 8, sw)
        t.tube([(s * 0.15, -0.2, 0.052), (s * 0.12, -0.45, 0.066), (s * 0.14, -0.74, 0.06)], 0.0028, "cloth", CORAL, 4)
    t.stick((0.0, -0.12, -0.05), (0.0, -0.62, -0.068), 0.012, 0.006, "metal", "#8f9391", 0.001, tone=0, up=(0, 0, 1)); t.add(plate([(-0.04, -0.33, 0.0665), (0.04, -0.33, 0.0665), (0.03, -0.29, 0.065), (-0.03, -0.29, 0.065)], (0, 0, 1), CREAM), "cloth", raw=True)


@thing("longboard_wheels")
def longboard_wheels(t):
    P = np.array([[(x * 0.115 * max(0.16, 1 - abs(2 * k - 1) ** 3.4) ** 0.5, 0.115 + 0.012 * x * x + 0.05 * max(0, (k - 0.86) / 0.14) ** 1.6 + 0.045 * max(0, (0.13 - k) / 0.13) ** 1.6, (k - 0.5) * 1.05) for x in np.linspace(-1, 1, 7)] for k in np.linspace(0, 1, 15)]); t.add(sheet(P + (0, 0.006, 0), colour("#2a2a2a")), "rock", both=True); t.add(sheet(P - (0, 0.006, 0), colour("#e2b473")), "timber", both=True, along=(0, 0, 1), gloss=0.5); ed = np.concatenate([P[:, 0], P[::-1, -1], P[:1, 0]]); t.tube(ed, 0.007, "timber", "#d9a55f", 4, cap=False)
    for z in (-0.34, 0.34):
        t.add(bx(-0.03, 0.03, 0.085, 0.108, z - 0.045, z + 0.045, "#9a9d9b", 0.005), "metal", gloss=0.6); t.stick((-0.075, 0.062, z), (0.075, 0.062, z), 0.026, 0.026, "metal", "#b3b7b5", 0.008, tone=0, gloss=0.6); t.rod((-0.11, 0.036, z), (0.11, 0.036, z), 0.005, "metal", "#8f9391", 6)
        for s in (-1, 1):
            t.add(aim(lathe([(0, 0), (0.028, 0), (0.036, 0.008), (0.036, 0.036), (0.028, 0.044), (0.012, 0.044), (0.011, 0.036), (0, 0.036)], 14, colour("#f0a63a")), (s * 0.068, 0.036, z), (s * 2, 0.036, z)), "plaster", gloss=0.5)


@thing("guitar")
def guitar(t):
    with t.at(0, 0.10, 0.06, M=RX(-0.2)):
        def half(k):                  # its waist
            y = k; return 0.195 * math.sqrt(max(0, 1 - ((y - 0.17) / 0.19) ** 2)) if y < 0.24 else None
        ys = np.linspace(0, 0.49, 17); w = np.interp(ys, [0, 0.02, 0.07, 0.15, 0.22, 0.29, 0.34, 0.40, 0.45, 0.48, 0.49], [0.05, 0.115, 0.172, 0.19, 0.165, 0.128, 0.128, 0.143, 0.125, 0.07, 0.03]); o = [(a, y) for a, y in zip(w, ys)] + [(-a, y) for a, y in zip(w[::-1], ys[::-1])]
        t.add(extrude(o, 0.095, None, (0, 0, -0.05), colour("#9c5a2e"), 0.006), "timber", along=(0, 1, 0), gloss=0.6); t.add(extrude([(x * 0.985, 0.245 + (y - 0.245) * 0.985) for x, y in o], 0.004, None, (0, 0, 0.0425), colour("#e8b66c"), 0.001), "timber", along=(0, 1, 0), gloss=0.7); t.add(aim(lathe([(0, 0), (0.044, 0), (0.05, 0.0006), (0.052, 0)], 20, colour("#1a100a")), (0, 0.32, 0.0475), (0, 0.32, 1)), "plaster", raw=True); t.add(aim(torus(0.05, 0.003, colour("#5b2f18"), n=20, k=4), (0, 0.32, 0.047), (0, 0.32, 1)), "timber", raw=True)
        t.add(bx(-0.07, 0.07, 0.125, 0.15, 0.046, 0.056, "#4a2a1a", 0.003), "timber"); t.stick((0, 0.38, 0.05), (0, 0.86, 0.05), 0.052, 0.02, "timber", "#3f2416", 0.005, up=(0, 0, 1), tone=0, gloss=0.5); t.stick((0, 0.46, 0.034), (0, 0.86, 0.034), 0.046, 0.026, "timber", "#9c5a2e", 0.01, up=(0, 0, 1), tone=0); t.stick((0, 0.86, 0.042), (0, 0.98, 0.018), 0.068, 0.02, "timber", "#9c5a2e", 0.005, up=(0, 0, 1), tone=0)
        for i in range(12):
            y = 0.85 - 0.46 * (1 - 0.944 ** (i + 1)) / (1 - 0.944 ** 13); t.stick((-0.025, y, 0.0605), (0.025, y, 0.0605), 0.003, 0.002, "metal", "#d9dcda", 0.0004, up=(0, 0, 1), tone=0, gloss=0.8)
        for i in range(6):
            x = -0.0195 + 0.0078 * i; t.tube([(x * 1.4, 0.137, 0.0585), (x, 0.86, 0.063), (x * 1.3, 0.90 + 0.028 * (i % 3), 0.05)], 0.0007, "metal", "#d9c48a", 3, cap=False); s = -1 if i < 3 else 1; y = 0.90 + 0.028 * (i % 3); t.rod((s * 0.03, y, 0.034), (s * 0.05, y, 0.03), 0.004, "metal", "#d9dcda", 6); t.add(ball(0.009, colour("#f2ead6"), sides=6, rings=4, at=(s * 0.053, y, 0.03)), "plaster", gloss=0.7)
        t.tube(smoothline([(0, 0.0, 0.0), (0.12, -0.06, 0.09), (0.05, 0.5, 0.07), (0.02, 0.94, 0.04)], 5), 0.006, "cloth", "#c94f3a", 4)
    for s in (-1, 1):
        t.tube(smoothline([(0, 0.55, -0.16), (s * 0.12, 0.25, -0.02), (s * 0.17, 0.0, 0.16)], 4), 0.008, "metal", IRON, 5); t.tube(smoothline([(s * 0.1, 0.13, 0.03), (s * 0.1, 0.10, 0.12), (s * 0.1, 0.14, 0.14)], 3), 0.008, "metal", IRON, 5)
    t.tube([(0, 0.55, -0.16), (0, 0.0, -0.2)], 0.008, "metal", IRON, 5)


def hammock_cloth(t, H=0.0):
    n, m = 16, 10; half = 1.05; L = 1.5; cols = [CORAL, CREAM, "#e9b94c", CREAM, CORAL, CREAM, SEA, CREAM, "#e9b94c", CORAL]
    def f(u, v):
        a = u * 2 - 1; k = v * 2 - 1; pinch = 0.18 + 0.82 * max(0, 1 - abs(a) ** 2.6) ** 0.7; y = H - 0.75 * (1 - (a * half / L) ** 2) * (1.0 - 0.16 * abs(k) ** 2 * (1 - a * a) * 2.0) - 0.0; return (a * half, y - 0.10 * (1 - k * k) * (1 - a * a), k * 0.52 * pinch)
    for j in range(m):
        t.add(grid(lambda u, v: f(u, (j + v) / m), n, 1, cols[j], lambda u, v: 0.12 * (1 - abs(2 * u - 1))), "cloth", both=True)
    for s in (-1, 1):
        hook = V(s * L, H, 0)
        for j in range(m + 1):
            t.tube([V(*f(0 if s < 0 else 1, j / m)), hook - V(s * 0.05, 0.02, 0)], 0.003, "rope", "#efe2c0", 3, cap=False)
        t.add(torus(0.032, 0.007, colour(IRON), n=12, k=5, at=hook, M=RX(math.pi / 2)), "metal"); P = [V(*f(0.02 if s < 0 else 0.98, j / m)) for j in range(m + 1)]; t.tube(P, 0.008, "rope", "#efe2c0", 5)
    for v in (0, 1):                  # a fringe
        for i in range(2, 31):
            p = V(*f(i / 32, v)); q = p + V(0, -0.10 - 0.012 * (i % 3), (v * 2 - 1) * 0.012); t.add(bunch([_fr(p, q)]), "rope", both=True)
    with t.at(0.55, H - 0.665, 0.02, M=RZ(0.42) @ RY(0.2)):       # a cushion
        g = ball(1.0, colour("#7fb3ae"), sides=14, rings=8); g.p = np.sign(g.p) * np.abs(g.p) ** 0.72 * (0.17, 0.062, 0.24); g.n = unit(g.n * (1, 1.8, 1)); t.add(g, "cloth")
    s_ = np.linspace(-1, 1, 7); t.hull([V(*f(0.5 + a * 0.5, 0.5 + b * 0.5)) - V(0, e, 0) for a in (-0.98, -0.6, 0, 0.6, 0.98) for b in (-0.8, 0.8) for e in (0.0, 0.05)], "cloth", BOUNCE)


def _fr(p, q):
    d = V(0.004, 0, 0); g = Geo([p - d, p + d, q + d * 0.5, q - d * 0.5], [(0, 1, 2), (0, 2, 3)], (0, 0, 1), colour("#efe2c0"), whole=True); g.sway = np.array([0.1, 0.1, 0.4, 0.4]); return g


@thing("hammock")
def hammock(t):
    t.foot = 0; hammock_cloth(t)


@thing("hammock_posts")
def hammock_posts(t):
    for s in (-1, 1):
        t.rod((s * 1.78, -0.5, 0), (s * 1.56, 1.62, 0), 0.055, "bark", "#d8c6a8", 9, 0.045); [t.add(torus(0.056, 0.009, colour("#d8c49a"), n=12, k=5, at=(s * 1.575, 1.42 + 0.02 * i, 0), M=RZ(0.1)), "rope") for i in range(4)]; t.hull([(s * x + e, y, z) for x, y in ((1.76, 0), (1.56, 1.62)) for e in (-0.05, 0.05) for z in (-0.05, 0.05)], "wood")
    hammock_cloth(t, 1.45)


@thing("cool_box")
def cool_box(t):
    c = "#f3efe6"; a, b, H = 0.29, 0.18, 0.3; t.add(bx(-a, a, 0, H, -b, b, c, 0.024), "metal", gloss=0.5); t.add(bx(-a - 0.008, a + 0.008, H - 0.002, H + 0.085, -b - 0.008, b + 0.008, "#fbf9f2", 0.026), "metal", gloss=0.5); t.add(bx(-a - 0.002, a + 0.002, 0.1, 0.14, -b - 0.002, b + 0.002, "#3a4a54", 0.004), "metal", raw=True, gloss=0.4); t.add(bx(-0.035, 0.035, H - 0.06, H + 0.02, b, b + 0.018, "#8f9391", 0.005), "metal", gloss=0.6)
    for s in (-1, 1):
        t.rod((s * (a + 0.004), H - 0.03, 0), (s * (a + 0.03), H - 0.03, 0), 0.014, "metal", "#8f9391", 8)
    t.tube(smoothline([(-a - 0.02, H - 0.03, 0), (-a - 0.03, H + 0.06, 0.12), (-0.1, H + 0.075, b + 0.03), (0.1, H + 0.075, b + 0.03), (a + 0.03, H + 0.06, 0.12), (a + 0.02, H - 0.03, 0)], 4), 0.009, "metal", "#8f9391", 6, gloss=0.6); t.nails([(-0.15, 0.22, b + 0.001)], r=0.03, col=SUN); t.box(-a, a, 0, H + 0.085, -b, b, "metal")


@thing("fire_ring")
def fire_ring(t):
    h = t.h; n = 13
    for i in range(n):
        a = TAU * i / n + h.g(0.05); r = 0.56 + h.g(0.02); s = V(h.u(0.12, 0.17), h.u(0.10, 0.15), h.u(0.11, 0.15)); g = ball(1.0, h.tone(colour("#fff4e2"), 0.16), sides=7, rings=5); g.p *= (1 + 0.34 * vnoise(g.p * 1.5 + i * 5, 3))[:, None]; g.p[:, 1] = np.clip(g.p[:, 1], -0.9, 0.62 + 0.2 * h.u()); g.p *= s * 1.06; k = unit(-V(math.cos(a), 0, math.sin(a))); g.xf(RY(-a + h.g(0.3)) @ RZ(h.g(0.2)), (math.cos(a) * r, s[1] * 0.62, math.sin(a) * r)); q = ((g.n @ k) > 0.1)[:, None]; g.c = np.where(q, g.c * 0.38, g.c); t.add(g, "concrete")
    g = fine(lathe([(0.5, 0.0), (0.35, 0.03), (0, 0.055)], 14, colour("#8f8a82")), 0.2); g.c *= (0.7 + 0.5 * vnoise(g.p * 9, 3))[:, None]; t.add(g, "sand", raw=True)
    for i in range(6):                # logs, black at their inner ends
        a = TAU * i / 6 + 0.3; d = V(math.cos(a), 0, math.sin(a)); p, q = d * 0.42 + V(0, 0.05, 0), d * -0.03 + V(0.0, 0.30 + 0.02 * (i % 3), 0.0); m = p + (q - p) * 0.45; t.rod(p, m, 0.045, "bark", "#d0b898", 7, 0.042); t.rod(m, q, 0.0425, "bark", "#2a2320", 7, 0.03)
    for i in range(16):
        a, r = h.u(0, TAU), h.u(0, 0.24); t.add(ball(h.u(0.02, 0.042), colour(h.pick(["#ff8a3a", "#ff6a22", "#5a2a1a", "#ffb05a"])), sides=5, rings=3, at=(math.cos(a) * r, 0.06 + 0.03 * h.u(), math.sin(a) * r), squash=(1.2, 0.7, 1)), "plaster", raw=True, glow=0.85)
    for i in range(7):
        a = i * 2.1; r = 0.10 * h.u(0.2, 1); t.add(blade((math.cos(a) * r, 0.08, math.sin(a) * r), (h.g(0.25), 1, h.g(0.25)), h.u(0.14, 0.26), 0.075, "#ff9a3c", -0.1, 0.2, 3, "#ffd27a", shape=(0.6, 1.0, 0.55, 0.0)), "plaster", both=True, raw=True, glow=1.0, sway=0.25)
    t.light(0, 0.35, 0); 
    for i in range(8):
        a = TAU * i / 8; b = TAU * (i + 1) / 8; t.hull([(math.cos(q) * r, y, math.sin(q) * r) for q in (a, b) for r in (0.46, 0.68) for y in (0, 0.2)], "stone")


@thing(deck_chair=dict(col=CORAL), deck_chair_sea=dict(col=SEA), deck_chair_sun=dict(col=SUN))
def deck_chair(t, col):
    c = "#dcb887"
    A = [(0.0, -0.50), (0.84, -0.44)]     # (y, z)
    for s in (-1, 1):
        x = s * 0.28; t.stick((x, 0.0, 0.52), (x, 0.84, -0.42), 0.042, 0.024, "timber", c, 0.006, up=(1, 0, 0)); x = s * 0.245; t.stick((x, 0.0, -0.44), (x, 0.40, 0.50), 0.042, 0.024, "timber", c, 0.006, up=(1, 0, 0)); x = s * 0.31; t.stick((x, 0.64, -0.2), (x, 0.03, -0.47), 0.034, 0.02, "timber", c, 0.005, up=(1, 0, 0)); t.rod((s * 0.235, 0.215, 0.27), (s * 0.30, 0.215, 0.27), 0.01, "metal", BRASS, 7)
    t.rod((-0.30, 0.83, -0.41), (0.30, 0.83, -0.41), 0.015, "timber", c, 8); t.rod((-0.265, 0.395, 0.49), (0.265, 0.395, 0.49), 0.015, "timber", c, 8); t.rod((-0.26, 0.04, -0.35), (0.26, 0.04, -0.35), 0.013, "timber", c, 7); t.rod((-0.29, 0.05, 0.46), (0.29, 0.05, 0.46), 0.013, "timber", c, 7)
    P = smoothline([(0.845, -0.43), (0.60, -0.29), (0.33, -0.08), (0.235, 0.14), (0.31, 0.36), (0.41, 0.50)], 4); n = 8
    for i in range(n):
        x0, x1 = -0.225 + 0.45 * i / n, -0.225 + 0.45 * (i + 1) / n; g = sheet(np.array([[(x, y - 0.012 * (1 - (x / 0.225) ** 2), z) for x in (x0, x1)] for y, z in P]), colour(CREAM if i % 2 else col)); t.add(g, "cloth", both=True, sway=0.03)
    t.hull([(s * 0.26, y, z) for s in (-1, 1) for y, z in ((0.18, -0.02), (0.18, 0.28), (0.25, 0.12), (0.38, 0.5), (0.32, -0.05))], "cloth"); t.hull([(s * 0.26, y, z) for s in (-1, 1) for y, z in ((0.3, -0.05), (0.27, -0.09), (0.83, -0.4), (0.82, -0.45))], "cloth")


@thing("lounger")
def lounger(t):
    c = "#f2ecde"; w = "#bda987"
    for s in (-1, 1):
        t.stick((s * 0.3, 0.29, -0.92), (s * 0.3, 0.29, 0.93), 0.035, 0.06, "painted", c, 0.007, w)
        for z in (-0.62, 0.72):
            t.stick((s * 0.3, 0.0, z), (s * 0.3, 0.28, z), 0.05, 0.05, "painted", c, 0.006, w, up=(0, 0, 1))
        t.stick((s * 0.265, 0.33, -0.28), (s * 0.265, 0.78, -0.82), 0.045, 0.03, "painted", c, 0.006, w, up=(1, 0, 0))
    for i in range(10):
        z = -0.2 + 0.12 * i; t.stick((-0.3, 0.33, z), (0.3, 0.33, z), 0.095, 0.02, "painted", c if i != 6 else "#d9c49a", 0.006, w)
    d = unit(V(0, 0.45, -0.54)); n = unit(V(0, 0.54, 0.45))
    for i in range(6):
        p = V(0, 0.35, -0.29) + d * (0.06 + 0.115 * i); t.stick(p + V(-0.27, 0, 0) + n * 0.02, p + V(0.27, 0, 0) + n * 0.02, 0.092, 0.02, "painted", c, 0.006, w, up=n)
    t.stick((0.0, 0.62, -0.66), (0, 0.28, -0.86), 0.04, 0.02, "painted", c, up=(1, 0, 0)); t.add(striped(lambda u, v: (-0.24 + 0.48 * u, 0.352 + 0.006 * math.sin(v * 20 + u * 3), -0.2 + 1.0 * v), 4, np.linspace(0, 1, 10), ["#8fc1bd", "#f4efe2"] * 5, "v", 1), "cloth", both=True)
    t.box(-0.32, 0.32, 0.25, 0.345, -0.3, 0.93); t.hull([(s * 0.29, y, z) for s in (-1, 1) for y, z in ((0.3, -0.26), (0.34, -0.22), (0.84, -0.83), (0.8, -0.88))], "wood")
    for z in (-0.62, 0.72):
        t.box(-0.32, 0.32, 0, 0.27, z - 0.03, z + 0.03)


@thing(towel=dict(a=CORAL, b=CREAM), towel_sea=dict(a=SEA, b="#eef0e6"), towel_sun=dict(a=SUN, b="#f6efe0"))
def towel(t, a, b):
    h = t.h; t.dirt = 0; k = h.u(0, 9)
    def f(u, v):
        x, z = (u - 0.5) * 0.84, (v - 0.5) * 1.72; y = 0.008 + 0.012 * max(0.0, float(vnoise(np.array([x * 5 + k, z * 3.4, 0.5]), 3))); 
        if u > 0.85 and v < 0.12:
            y += 0.05 * (u - 0.85) / 0.15 * (0.12 - v) / 0.12; x -= 0.03
        return (x, y, z)
    q = [0] + [i + j for i in (0, 5, 10) for j in (1, 2, 3, 5)]; t.add(striped(f, 6, np.array(q) / 15, [a, b, a, b] * 3, "v", 1), "cloth", both=True)
    for v in (0, 1):
        t.add(bunch([_fr2(V(*f(i / 24, v)), v) for i in range(25)]), "cloth", tint=b, both=True)


def _fr2(p, v):
    q = p + V(0, -0.004, 0.035 * (v * 2 - 1)); d = V(0.006, 0, 0); g = Geo([p - d, p + d, q + d * 0.6, q - d * 0.6], [(0, 1, 2), (0, 2, 3)], (0, 1, 0), (1, 1, 1), whole=True); g.sway = np.zeros(4); return g


@thing("volley_net")
def volley_net(t):
    W = 4.15
    for s in (-1, 1):
        t.rod((s * W, -0.6, 0), (s * W, 2.46, 0), 0.05, "timber", "#dcc29a", 10, 0.042); t.add(lathe([(0.065, 0.2), (0.075, 0.22), (0.075, 1.75), (0.065, 1.78)], 12, colour(CORAL)).at(s * W, 0, 0), "cloth"); t.drum(0.055, 0, 2.45, "wood", sides=6, x=s * W)
    n, m = 56, 7; P = np.array([[(-W + 0.12 + (2 * W - 0.24) * i / n, 2.4 - 0.95 * j / m - 0.05 * (1 - (2 * i / n - 1) ** 2), 0.02 * math.sin(i * 0.5 + j)) for j in range(m + 1)] for i in range(n + 1)]); netting(t, P, "#39424a", 0.0035, lambda u, v: 0.2 * v, True, (3, 1))
    for j in (0, m):
        L = P[:, j]; t.add(sheet(np.stack([L + V(0, 0.034, 0), L - V(0, 0.034, 0)], 1), colour("#f6d873" if j == 0 else "#f3efe2")), "cloth", both=True, sway=0.1); [t.tube([L[0 if s < 0 else -1], (s * W, L[0, 1], 0)], 0.006, "rope", "#efe2c0", 4) for s in (-1, 1)]
    t.box(-W, W, 1.44, 2.4, -0.02, 0.02, "cloth", SMOOTH)


@thing("shower")
def shower(t):
    for i in range(7):
        x = -0.39 + 0.13 * i; t.stick((x, 0.045, -0.42), (x, 0.045, 0.42), 0.108, 0.026, "planks", "#d2c0a2", 0.006, tone=0.1)
    for z in (-0.3, 0.3):
        t.stick((-0.44, 0.015, z), (0.44, 0.015, z), 0.07, 0.035, "timber", GREY)
    t.stick((0, -0.4, -0.36), (0, 2.12, -0.36), 0.11, 0.09, "timber", "#cdb490", 0.01, "#e6d3ad", up=(0, 0, 1)); t.tube(smoothline([(0.03, 0.05, -0.30), (0.03, 1.0, -0.30), (0.03, 1.95, -0.30), (0.03, 2.2, -0.22), (0.03, 2.22, -0.05), (0.03, 2.16, 0.02)], 5), 0.0125, "metal", COPPER, 8, gloss=0.5); t.add(lathe([(0.014, 2.17), (0.03, 2.15), (0.1, 2.115), (0.105, 2.10), (0.1, 2.095), (0, 2.095)], 16, colour(COPPER)).at(0.03, 0, 0.03), "metal", gloss=0.5)
    for y in (0.4, 1.3, 1.8):
        t.stick((-0.02, y, -0.30), (0.08, y, -0.30), 0.02, 0.03, "metal", COPPER, 0.003, tone=0)
    t.add(aim(torus(0.035, 0.007, colour("#c9553f"), n=12, k=5), (0.03, 1.08, -0.26), (0.03, 1.08, 1)), "metal", gloss=0.4); t.rod((0.03, 1.08, -0.30), (0.03, 1.08, -0.255), 0.009, "metal", BRASS, 7); t.add(bx(-0.16, -0.055, 1.02, 1.045, -0.36, -0.24, "#cdb490", 0.004), "timber"); t.add(bx(-0.14, -0.08, 1.045, 1.07, -0.33, -0.28, "#e8a9b4", 0.010), "plaster", gloss=0.4)
    g = grid(lambda u, v: (-0.055 - 0.02 * math.sin(v * 8), 1.62 - 0.72 * v, -0.36 - 0.10 + 0.24 * u), 6, 8, "#f0c95c", lambda u, v: 0.4 * v); t.add(g, "cloth", both=True); t.rod((-0.05, 1.63, -0.36), (-0.12, 1.65, -0.36), 0.01, "timber", OAK, 6); t.box(-0.45, 0.45, 0, 0.06, -0.43, 0.43); t.box(-0.06, 0.06, 0, 2.12, -0.42, -0.3)


# ======================================================================
# inside
# ======================================================================
@thing("counter_24")
def counter_24(t):
    a, b, H = 1.2, 0.35, 1.05; c = "#f1ebdd"; w = "#b99d74"
    t.stick((-a, H - 0.02, 0.0), (a, H - 0.02, 0.0), 2 * b, 0.042, "timber", "#d6ab74", 0.009, "#ecd0a0", gloss=0.45); t.add(bx(-a + 0.03, a - 0.03, 0.0, 0.09, -b + 0.09, b - 0.07, "#4d3a2b", 0.006), "timber")
    for i in range(4):                # panelled front, white: takes the tint
        x0, x1 = -a + 0.02 + 0.59 * i, -a + 0.02 + 0.59 * (i + 1); t.add(bx(x0 + 0.055, x1 - 0.055, 0.17, 0.92, b - 0.062, b - 0.045, c, 0.003), "painted")
        for x in (x0 + 0.03, x1 - 0.03):
            t.stick((x, 0.09, b - 0.045), (x, H - 0.04, b - 0.045), 0.06, 0.03, "painted", c, 0.006, w, up=(0, 0, 1))
        for y in (0.13, 0.965):
            t.stick((x0 + 0.055, y, b - 0.045), (x1 - 0.055, y, b - 0.045), 0.09, 0.026, "painted", c, 0.006, w, up=(0, 0, 1))
    for s in (-1, 1):
        t.stick((s * (a - 0.03), 0.09, -0.0), (s * (a - 0.03), H - 0.04, -0.0), 0.03, 2 * b - 0.12, "painted", c, 0.005, w, up=(0, 0, 1))
    for y in (0.35, 0.68):
        t.stick((-a + 0.05, y, -0.06), (a - 0.05, y, -0.06), 0.46, 0.022, "timber", "#cba274", 0.004)
    t.stick((-a + 0.05, 0.10, -0.03), (a - 0.05, 0.10, -0.03), 0.5, 0.022, "timber", "#cba274", 0.004); t.tube([(-a + 0.1, 0.16, b + 0.02), (a - 0.1, 0.16, b + 0.02)], 0.014, "metal", BRASS, 8, gloss=0.8); [t.rod((x, 0.16, b - 0.03), (x, 0.16, b + 0.02), 0.01, "metal", BRASS, 6) for x in (-0.9, 0, 0.9)]
    h = t.h
    for i in range(6):                # what is kept under it: paper, string, a roll
        t.add(bx(-0.95 + 0.3 * i, -0.75 + 0.3 * i, 0.692, 0.76 + 0.03 * (i % 3), -0.2, 0.05, ["#b98a5a", "#e9dfc8", "#7f9fa5", "#c9b58a"][i % 4], 0.004), "plaster")
    t.rod((0.3, 0.42, -0.25), (0.95, 0.42, -0.25), 0.055, "plaster", "#c9a779", 12); t.box(-a, a, 0, H, -b, b)


@thing("till")
def till(t):
    c = "#a7742f"; t.add(bx(-0.205, 0.205, 0.0, 0.11, -0.2, 0.2, "#7a4f2c", 0.012), "timber", gloss=0.5); t.add(bx(-0.175, 0.175, 0.02, 0.09, 0.2, 0.212, "#8f5f35", 0.005), "timber", gloss=0.5); t.rod((-0.03, 0.055, 0.225), (0.03, 0.055, 0.225), 0.009, "metal", BRASS, 8, gloss=0.8)
    prof = [(0.17, 0.11), (0.185, 0.16), (0.10, 0.24), (0.07, 0.30), (0.075, 0.41), (0.04, 0.44), (-0.09, 0.44), (-0.12, 0.40), (-0.13, 0.11)]; t.add(loft([[(x, y, z) for z, y in prof] for x in (-0.185, 0.185)], c, True, 25, (True, True)), "metal", gloss=0.85)
    for s in (-1, 1):
        t.tube([(s * 0.187, y, z) for z, y in prof], 0.007, "metal", "#caa04c", 5, gloss=0.8)
    for r in range(4):                # keys in steps
        for i in range(6):
            z, y = 0.165 - 0.018 * r - 0.004, 0.185 + 0.018 * r; x = -0.125 + 0.05 * i; t.rod((x, y - 0.02, z), (x, y + 0.012, z + 0.02), 0.0035, "metal", "#8f9391", 5); t.add(aim(lathe([(0, 0), (0.012, 0), (0.0135, 0.003), (0.012, 0.006), (0, 0.006)], 9, colour("#f3ecd8" if (r + i) % 5 else "#c2352b")), (x, y + 0.012, z + 0.02), (x, y + 0.042, z + 0.04)), "plaster", gloss=0.7)
    t.add(bx(-0.14, 0.14, 0.325, 0.40, 0.066, 0.076, "#1c1a18", 0.003), "metal"); [t.add(bx(-0.1 + 0.055 * i, -0.06 + 0.055 * i, 0.335, 0.39, 0.076, 0.079, "#f3ecd8", 0.001), "plaster", raw=True) for i in range(4)]; t.rod((0.19, 0.2, 0.0), (0.225, 0.2, 0.0), 0.012, "metal", "#8f9391", 7); t.stick((0.222, 0.2, 0.0), (0.222, 0.31, 0.06), 0.014, 0.01, "metal", "#8f9391", 0.002, tone=0); t.add(ball(0.018, colour("#5a2c1a"), sides=8, rings=6, at=(0.222, 0.32, 0.065)), "timber", gloss=0.7)


def shelf(t, w=1.2, H=2.0, d=0.38, ys=(0.08, 0.5, 0.9, 1.28, 1.64), c="#cfa673", back="#8f6a45", paint=False):
    """An open cupboard, its back at z = 0; what it has on it comes after."""
    a = w / 2; lay = "painted" if paint else "timber"; h_ = t.h; t.add(kit.quad((-a, 0.02, 0.006), (a, 0.02, 0.006), (a, H - 0.02, 0.006), (-a, H - 0.02, 0.006)), lay, "#2a2019")
    for s in (-1, 1):
        t.stick((s * (a - 0.014), 0, d / 2), (s * (a - 0.014), H - 0.03, d / 2), 0.028, d - 0.02, lay, c, 0.005, up=(0, 0, 1))
    for i in range(5):
        x = -a + 0.03 + (w - 0.06) * (i + 0.5) / 5; q = (w - 0.06) / 10 - 0.002; t.add(kit.quad((x - q, 0.05, 0.018), (x + q, 0.05, 0.018), (x + q, H - 0.04, 0.018), (x - q, H - 0.04, 0.018)), lay, h_.tone(colour(back), 0.08), along=UP)
    for y in ys:
        t.stick((-a + 0.028, y, d / 2 + 0.005), (a - 0.028, y, d / 2 + 0.005), d - 0.03, 0.024, lay, c, 0.004)
    t.stick((-a - 0.02, H - 0.015, d / 2), (a + 0.02, H - 0.015, d / 2), d, 0.03, lay, c, 0.008); t.stick((-a - 0.01, H - 0.055, d - 0.02), (a + 0.01, H - 0.055, d - 0.02), 0.05, 0.02, lay, c, 0.008, up=(0, 0, 1)); t.box(-a, a, 0, H, 0, d)
    return [y + 0.012 for y in ys]


def jar(t, x, y, z, r, H, what, lid="#8f9391"):
    t.add(seen(lathe([(r * 0.93, 0.004), (r * 0.95, H * 0.72), (0, H * 0.74)], 8, colour(what))).at(x, y, z), "plaster", raw=True); t.glass(seen(lathe([(r, 0.0), (r, H * 0.86), (r * 0.8, H * 0.94), (r * 0.8, H)], 8, (1, 1, 1))).at(x, y, z), "#ffffff"); t.add(seen(lathe([(r * 0.86, H * 0.98), (r * 0.86, H * 1.09), (0, H * 1.1)], 8, colour(lid))).at(x, y, z), "metal", gloss=0.5)


@thing("shelf_goods_a")
def shelf_goods_a(t):
    h = t.h; Y = shelf(t); d = 0.2
    for i in range(6):
        jar(t, -0.46 + 0.185 * i + h.g(0.008), Y[3], d + h.g(0.02), 0.065, 0.19, ["#c2352b", "#e2a23a", "#7f9a3f", "#5a3a26", "#eadfc0", "#c65b2a"][i])
    for i in range(5):
        H = 0.22 if i % 2 else 0.17; t.add(seen(lathe([(0.063, 0.0), (0.063, H), (0.058, H + 0.012), (0, H + 0.014)], 12, colour(["#2f8f8c", "#e8694a", "#f3e6c9", "#24405a", "#eeb440"][i]))).at(-0.44 + 0.15 * i, Y[2], d), "metal", gloss=0.5); t.add(seen(lathe([(0.0645, H * 0.3), (0.0645, H * 0.68)], 12, colour("#f3e6c9" if i != 2 else "#c2352b"))).at(-0.44 + 0.15 * i, Y[2], d + 0.0015), "plaster", raw=True)
    for i in range(3):
        t.add(bx(0.32 + 0.0, 0.5, Y[2] + 0.075 * i, Y[2] + 0.075 * i + 0.07, 0.07, 0.3, ["#c98a4a", "#e9dfc8", "#7fa3a5"][i], 0.004), "plaster")
    for k, (n, r, H, cs) in enumerate(((7, 0.05, 0.11, ("#c2352b", "#f3e6c9")), (7, 0.05, 0.11, ("#24405a", "#eeb440")))):
        for i in range(n):
            x, y, z = -0.47 + 0.115 * i, Y[1] + 0.112 * k, d + h.g(0.012); t.add(seen(lathe([(r, 0), (r, H - 0.002), (0, H - 0.004)], 10, colour("#c9ccc9"))).at(x, y, z), "metal", gloss=0.6); t.add(seen(lathe([(r + 0.0012, 0.012), (r + 0.0012, H - 0.014)], 10, colour(cs[(i + k) % 2]))).at(x, y, z + 0.001), "plaster", raw=True)
    for i in range(3):
        with t.at(-0.4 + 0.36 * i, Y[0], 0.2):
            t.add(bx(-0.15, 0.15, 0, 0.26 - 0.05 * (i % 2), -0.13, 0.13, ["#c9a06a", "#b98d5a", "#d6b684"][i], 0.004), "plaster"); t.add(bx(-0.151, 0.151, 0.1, 0.125, -0.131, 0.131, "#e9dfc8", 0.001), "plaster", raw=True)
    for i in range(4):                # on the top board: enamel pots
        r = 0.09 - 0.012 * (i % 2); t.add(seen(lathe([(r * 0.9, 0), (r, 0.02), (r, 0.15), (r * 1.05, 0.156), (r * 0.6, 0.185), (r * 0.12, 0.195), (0.013, 0.21), (0, 0.222)], 11, colour(["#e9e4d6", "#3f7f9a", "#c94f3a", "#e9e4d6"][i]))).at(-0.42 + 0.27 * i, Y[4], d), "metal", gloss=0.8)


def book_row(t, x0, x1, y, z, tall=0.24, deep=0.17, cols=("#7f2f2a", "#2f4a5f", "#c9a24a", "#e3d7ba", "#3f5f45", "#8a5a36", "#b8674a")):
    h = t.h; x = x0
    while x < x1 - 0.02:
        w = h.u(0.018, 0.045); H = tall * h.u(0.72, 1.0); lean = 0.0 if h.u() < 0.9 else 0.12; c = h.tone(colour(h.pick(list(cols))), 0.1); f = z + deep / 2 + h.u(-0.02, 0.02); t.add(seen(bx(x, x + w - 0.002, y, y + H, z - deep / 2, f, c, 0.0005)), "cloth", raw=True)
        if h.u() < 0.6:               # gilt on its back
            t.add(kit.quad((x + 0.002, y + H * 0.7, f + 0.0012), (x + w - 0.004, y + H * 0.7, f + 0.0012), (x + w - 0.004, y + H * 0.78, f + 0.0012), (x + 0.002, y + H * 0.78, f + 0.0012), colour("#dcb869")), "plaster", raw=True)
        x += w


@thing("shelf_goods_b")
def shelf_goods_b(t):
    Y = shelf(t, c="#a77b4e", back="#6f4f35"); d = 0.2; h = t.h; book_row(t, -0.54, 0.2, Y[4], d); book_row(t, -0.54, 0.54, Y[3], d); book_row(t, -0.2, 0.54, Y[2], d); book_row(t, -0.54, 0.05, Y[1], d, 0.3, 0.22); book_row(t, -0.54, 0.54, Y[0], d, 0.34, 0.24)
    with t.at(0.38, Y[4], 0.2):       # a globe with the island on it
        t.add(lathe([(0, 0), (0.07, 0), (0.07, 0.012), (0.015, 0.03), (0.012, 0.06)], 12, colour("#5b3a25")), "timber", gloss=0.5); g = ball(0.1, colour("#5f9fb0"), sides=14, rings=9); k = vnoise(g.p * 16, 3) > 0.12; g.c[k] = colour("#c9b276"); t.add(g.xf(RZ(0.4), (0, 0.165, 0)), "plaster", gloss=0.6); t.tube(arc((0, 0.165, 0), 0.112, -math.pi / 2, math.pi / 2 + 0.3, 12), 0.005, "metal", BRASS, 5)
    with t.at(-0.38, Y[2], 0.2, yaw=0.2):   # the radio that was
        t.add(bx(-0.14, 0.14, 0, 0.19, -0.07, 0.07, "#6b4329", 0.02), "timber", gloss=0.5); t.add(bx(-0.12, 0.02, 0.03, 0.16, 0.069, 0.073, "#cdb488", 0.003), "cloth", raw=True); t.add(aim(lathe([(0, 0), (0.04, 0), (0.042, 0.008), (0, 0.01)], 14, colour("#e9ddbe")), (0.075, 0.11, 0.07), (0.075, 0.11, 1)), "plaster", gloss=0.6)
    for i in range(4):
        t.add(bx(0.12, 0.50 - 0.02 * i, Y[1] + 0.04 * i, Y[1] + 0.04 * i + 0.037, 0.09, 0.31 - 0.01 * i, ["#7f2f2a", "#e3d7ba", "#2f4a5f", "#c9a24a"][i], 0.003), "cloth")


@thing("shelf_goods_c")
def shelf_goods_c(t):
    h = t.h; Y = shelf(t, c="#b98a58", back="#5a3f2b"); cols = ["#3f6b3f", "#8a4a22", "#dfeee8", "#c98a2a", "#24565a", "#7f2433", "#e9e0c0"]
    for k, y in enumerate((Y[4], Y[3], Y[2])):
        for i in range(10):
            H = h.u(0.24, 0.31); g = bottle(0.034 + 0.006 * h.u(), H, colour(cols[(i * 3 + k) % 7]), cap=["#2a2320", "#c2352b", "#d9b24a"][(i + k) % 3]); g = seen(g); o = (-0.485 + 0.108 * i + h.g(0.006), y, 0.21 + h.g(0.012)); g.at(*o); t.add(g, "plaster", raw=True, gloss=0.95); t.add(seen(lathe([(0.0415, H * 0.2), (0.0415, H * 0.46)], 8, colour(["#efe3c6", "#d9cfae", "#e8b24a"][(i + 2 * k) % 3]))).at(o[0], y, o[2] + 0.001), "plaster", raw=True) if i % 2 else None
    for i in range(9):
        for j in range(2):
            t.glass(lathe([(0.0, 0.004), (0.03, 0.0), (0.034, 0.10)], 7, (1, 1, 1)).at(-0.46 + 0.115 * i, Y[1], 0.14 + 0.13 * j), "#ffffff", both=True)
    for x, w in ((-0.33, 0.36), (0.2, 0.5)):
        with t.at(x, Y[0], 0.2):
            crate_shape(t, w, 0.24, 0.3, "#dcbc88", 3)


@thing("shelf_goods_d")
def shelf_goods_d(t):
    h = t.h; Y = shelf(t, c="#efe8d8", back="#7fb3ae", paint=True); cs = [CREAM, CORAL, SEA, "#f7f3e8", SUN, NAVY, "#e7a7a0", "#9fc4c9"]
    for r, y in enumerate((Y[2], Y[3])):
        for i in range(4):            # shirts folded, in piles
            x = -0.41 + 0.272 * i; n = 3 + (i + r) % 3
            for k in range(n):
                c = cs[(i * 2 + k + r * 3) % 8]; g = bx(x - 0.115, x + 0.115, y + 0.034 * k, y + 0.034 * k + 0.034, 0.06, 0.345 - 0.006 * (k % 2), c, 0.014 if k == n - 1 else 0.001); t.add(seen(g), "cloth")
            t.tube(smoothline([(x - 0.045, y + 0.034 * n + 0.002, 0.30), (x, y + 0.034 * n + 0.006, 0.325), (x + 0.045, y + 0.034 * n + 0.002, 0.30), (x, y + 0.034 * n + 0.003, 0.27), (x - 0.045, y + 0.034 * n + 0.002, 0.30)], 2), 0.008, "cloth", c, 3, cap=False)
    for i in range(3):                # hats on top
        o = V(-0.38 + 0.38 * i, Y[4], 0.2); c = [STRAW, "#e9dcc0", STRAW][i]; t.add(lathe([(0.17, 0.012), (0.155, 0.006), (0.1, 0.008), (0.088, 0.012), (0.082, 0.09), (0.07, 0.105), (0, 0.1)], 13, colour(c)).at(*o), "thatch", both=True); t.add(lathe([(0.0895, 0.013), (0.087, 0.045)], 13, colour([CORAL, NAVY, SEA][i])).at(*o), "cloth", raw=True, both=True)
    for r, y in enumerate((Y[0], Y[1])):   # shoes in pairs
        for i in range(5):
            for s in (-1, 1):
                x = -0.42 + 0.21 * i + s * 0.045; c = colour([NAVY, CORAL, CREAM, SEA, "#8a5a36"][(i + r) % 5]); t.add(loft([[(x + a * 0.036, y + 0.0, z0) for a, z0 in ((-1.0, 0.24), (-0.7, 0.34), (0.7, 0.34), (1.0, 0.24), (0.9, 0.11), (-0.9, 0.11))], [(x + a * 0.038, y + 0.018, z0) for a, z0 in ((-1.0, 0.24), (-0.7, 0.345), (0.7, 0.345), (1.0, 0.24), (0.9, 0.105), (-0.9, 0.105))]], "#f3efe2", True, 30, (True, False)), "plaster"); t.add(loft([[(x + a * 0.036 * k, y + q, z0 + e) for a, z0 in ((-1.0, 0.24), (-0.7, 0.34), (0.7, 0.34), (1.0, 0.24), (0.9, 0.11), (-0.9, 0.11))] for k, q, e in ((1, 0.018, 0), (0.95, 0.045, -0.004), (0.7, 0.07, -0.02), (0.45, 0.075, -0.045))], c, True, 50, (False, True)), "cloth")


@thing("shelf_records")
def shelf_records(t):
    h = t.h; Y = shelf(t, 1.6, 1.0, 0.38, (0.08, 0.5), "#c79a64", "#5a3f2b"); cs = ["#c2352b", "#24405a", "#eeb440", "#f3e6c9", "#2f8f8c", "#1d1c1c", "#e8694a", "#7f9a3f", "#d9447a", "#e9e2cf", "#6b4a7a"]
    for k, y in enumerate(Y):
        for s in range(3):
            x0, x1 = -0.77 + 0.52 * s, -0.77 + 0.52 * s + 0.49; x = x0; end = x1 - (0.12 if (s + k) % 3 == 1 else 0.0)
            while x < end:
                w = h.pick([0.012, 0.016, 0.024]); z = h.u(-0.006, 0.012); t.add(seen(bx(x, x + w - 0.0012, y, y + 0.312, 0.03, 0.345 + z, h.tone(colour(h.pick(cs)), 0.12), 0.0008)), "plaster", raw=True, gloss=0.25); x += w
            if end < x1:
                with t.at(end + 0.004, y, 0.19, M=RZ(-0.2)):
                    t.add(bx(0, 0.008, 0, 0.312, -0.156, 0.156, h.pick(cs), 0.001), "plaster", raw=True, gloss=0.25)
            t.stick((x1 + 0.013, y, 0.2), (x1 + 0.013, y + 0.38, 0.2), 0.02, 0.34, "timber", "#c79a64", 0.003, up=(0, 0, 1)) if s < 2 else None
    with t.at(0.45, 1.0, 0.12, M=RX(-0.22)):       # the one that is playing
        t.add(bx(-0.156, 0.156, 0.0, 0.312, 0, 0.004, "#f0a63a", 0.001), "plaster", raw=True, gloss=0.25); t.add(aim(lathe([(0, 0), (0.09, 0.0006)], 24, colour("#24405a")), (0, 0.17, 0.0045), (0, 0.17, 1)), "plaster", raw=True); stencil(t, [((-0.11 + 0.028 * i, 0.10 + 0.02 * math.sin(i * 1.5)), (-0.082 + 0.028 * i, 0.10 + 0.02 * math.sin((i + 1) * 1.5))) for i in range(8)], (0, 0, 0.0055), np.eye(3), CREAM, 0.012)


@thing("coffee_machine")
def coffee_machine(t):
    a = 0.36; c = "#d6d9d7"; t.add(bx(-a, a, 0.05, 0.12, -0.24, 0.25, c, 0.012), "plaster", gloss=0.9); t.add(bx(-a + 0.02, a - 0.02, 0.118, 0.125, -0.02, 0.235, "#4a4d4e", 0.002), "plaster", gloss=0.5); [t.add(bx(-a + 0.05 + 0.055 * i, -a + 0.075 + 0.055 * i, 0.125, 0.129, 0.0, 0.225, "#a9adab", 0.001), "plaster", gloss=0.8) for i in range(12)]
    prof = [(-0.24, 0.12), (-0.03, 0.12), (-0.04, 0.32), (0.10, 0.34), (0.13, 0.38), (0.12, 0.50), (0.08, 0.545), (-0.2, 0.545), (-0.24, 0.5)]; t.add(loft([[(x, y, z) for z, y in prof] for x in (-a, a)], c, True, 25, (True, True)), "plaster", gloss=0.95)
    for s in (-1, 1):
        t.tube([(s * (a + 0.003), y, z) for z, y in prof], 0.010, "metal", BRASS, 6, gloss=0.9); [t.add(lathe([(0, 0), (0.028, 0), (0.022, 0.03), (0.02, 0.05), (0, 0.05)], 8, colour("#2a2d2e")).at(s * (a - 0.05), 0, z), "metal") for z in (-0.18, 0.2)]
        o = V(s * 0.15, 0.32, 0.06); t.add(lathe([(0, -0.055), (0.036, -0.055), (0.042, -0.045), (0.042, 0.02), (0, 0.02)], 14, colour("#b9bdbb")).at(*o), "plaster", gloss=0.9); t.rod(o + V(0, -0.03, 0.04), o + V(0, -0.045, 0.17), 0.014, "timber", "#33201a", 9, gloss=0.6); [t.tube([o + V(q * 0.012, -0.055, 0), o + V(q * 0.018, -0.085, 0.0)], 0.005, "metal", c, 5, gloss=0.8) for q in (-1, 1)]; t.add(lathe([(0, 0.129), (0.022, 0.129), (0.032, 0.165), (0.029, 0.165), (0.02, 0.135), (0, 0.135)], 12, colour("#f4efe2")).at(s * 0.15, 0, 0.06), "plaster", gloss=0.8)
        t.tube(smoothline([(s * 0.29, 0.37, 0.12), (s * 0.31, 0.34, 0.17), (s * 0.31, 0.2, 0.19), (s * 0.30, 0.15, 0.17)], 4), 0.006, "metal", "#c6cac8", 6, gloss=0.9); t.add(aim(lathe([(0, 0), (0.018, 0), (0.022, 0.012), (0.018, 0.024), (0, 0.024)], 8, colour("#33201a")), (s * 0.29, 0.40, 0.125), (s * 0.29, 0.40, 1)), "timber")
    t.add(aim(lathe([(0, 0), (0.035, 0), (0.038, 0.008), (0.033, 0.01), (0, 0.009)], 16, colour("#f7f2e2")), (0, 0.44, 0.125), (0, 0.44, 1)), "plaster", gloss=0.8); t.add(aim(torus(0.036, 0.004, colour(BRASS), n=16, k=5), (0, 0.44, 0.133), (0, 0.44, 1)), "metal", gloss=0.9)
    for i in range(6):                # cups warm on its back
        t.add(lathe([(0, 0), (0.02, 0), (0.032, 0.05), (0.029, 0.05), (0.018, 0.006), (0, 0.006)], 10, colour(["#f4efe2", "#7fb3ae"][i % 3 == 0])).at(-0.24 + 0.095 * i, 0.548, -0.06 - 0.06 * (i % 2)), "plaster", gloss=0.8)
    t.tube([(-0.32, 0.6, 0.06), (0.32, 0.6, 0.06)], 0.006, "metal", BRASS, 6, gloss=0.9); [t.rod((x, 0.545, 0.06), (x, 0.6, 0.06), 0.006, "metal", BRASS, 6) for x in (-0.31, 0, 0.31)]


@thing("radio")
def radio(t):
    prof = [(-0.18, 0.0), (0.18, 0.0), (0.18, 0.17)] + [(0.18 * math.cos(q), 0.17 + 0.075 * math.sin(q)) for q in np.linspace(0, math.pi, 13)][1:-1] + [(-0.18, 0.17)]; t.add(extrude(prof, 0.12, None, (0, 0.008, -0.06), colour("#8a5730"), 0.01), "timber", along=(1, 0, 0), gloss=0.7); t.add(extrude([(x * 0.82 - 0.0, 0.02 + y * 0.86) for x, y in prof], 0.004, None, (0, 0.008, 0.058), colour("#6b4124"), 0.001), "timber", raw=True, gloss=0.5); t.add(bx(-0.135, 0.005, 0.045, 0.19, 0.061, 0.0655, "#d8bf92", 0.002), "cloth", raw=True)
    for i in range(4):
        t.stick((-0.115 + 0.033 * i, 0.05, 0.068), (-0.115 + 0.033 * i, 0.185, 0.068), 0.006, 0.006, "timber", "#8a5730", 0.001, tone=0, up=(0, 0, 1))
    t.add(aim(lathe([(0, 0), (0.05, 0), (0.05, 0.002), (0, 0.002)], 20, colour("#ffdf9a")), (0.075, 0.135, 0.063), (0.075, 0.135, 1)), "plaster", raw=True, glow=0.8, gloss=0.8); t.add(aim(torus(0.05, 0.004, colour(BRASS), n=20, k=5), (0.075, 0.135, 0.065), (0.075, 0.135, 1)), "metal", gloss=0.8); t.stick((0.075, 0.135, 0.067), (0.108, 0.16, 0.067), 0.003, 0.001, "metal", RED, 0.0003, up=(0, 0, 1), tone=0)
    for x in (0.045, 0.108):
        t.add(aim(lathe([(0, 0), (0.017, 0), (0.016, 0.016), (0.012, 0.02), (0, 0.02)], 12, colour("#3a2418")), (x, 0.055, 0.063), (x, 0.055, 1)), "timber", gloss=0.6)
    t.tube(smoothline([(-0.1, 0.24, -0.02), (-0.14, 0.255, -0.02)], 2), 0.003, "metal", "#8f9391", 5)


@thing("record_player")
def record_player(t):
    t.add(bx(-0.205, 0.205, 0.01, 0.10, -0.175, 0.175, "#8a5730", 0.008), "timber", gloss=0.6); t.add(bx(-0.198, 0.198, 0.098, 0.106, -0.168, 0.168, "#e9e2cf", 0.002), "metal", gloss=0.5); o = V(-0.035, 0.106, 0); t.add(lathe([(0, 0), (0.145, 0), (0.147, 0.004), (0.147, 0.012), (0.144, 0.015), (0, 0.015)], 28, colour("#b9bdbb")).at(*o), "metal", gloss=0.8)
    for r0, r1, c in ((0.05, 0.142, "#191818"), (0.0, 0.05, CORAL)):
        t.add(lathe([(r0, 0.0175), (r1, 0.0172)], 28, colour(c)).at(*o), "plaster", raw=True, gloss=0.8)
    [t.add(torus(r, 0.0006, colour("#3a3838"), n=28, k=3, at=o + V(0, 0.0176, 0)), "plaster", raw=True) for r in (0.07, 0.095, 0.12)]; t.rod(o + V(0, 0.017, 0), o + V(0, 0.026, 0), 0.003, "metal", "#d9dcda", 6)
    t.rod((0.155, 0.106, -0.12), (0.155, 0.145, -0.12), 0.016, "metal", "#b9bdbb", 10, gloss=0.8); t.tube(smoothline([(0.155, 0.142, -0.15), (0.155, 0.142, -0.06), (0.135, 0.138, 0.02), (0.06, 0.129, 0.055)], 4), 0.004, "metal", "#d9dcda", 6, gloss=0.9); t.stick((0.075, 0.131, 0.05), (0.045, 0.127, 0.062), 0.016, 0.009, "metal", TAR, 0.002, tone=0); [t.add(lathe([(0, 0), (0.012, 0), (0.011, 0.012), (0, 0.012)], 10, colour(BRASS)).at(0.165, 0.106, z), "metal", gloss=0.8) for z in (0.10, 0.135)]


@thing("mic_desk")
def mic_desk(t):
    c = "#2a2d2f"; t.add(bx(-0.03, 0.03, -0.05, 0.02, -0.23, -0.17, c, 0.006), "metal"); t.rod((0, 0.01, -0.2), (0, 0.07, -0.2), 0.012, "metal", c, 8); a, b, d = V(0, 0.07, -0.2), V(0, 0.34, -0.12), V(0, 0.37, 0.2)
    for p, q in ((a, b), (b, d)):
        for s in (-1, 1):
            t.rod(p + V(s * 0.012, 0, 0), q + V(s * 0.012, 0, 0), 0.0045, "metal", "#8f9391", 6, gloss=0.6)
        t.tube(np.array([p + (q - p) * k + V(0.004 * math.sin(k * 90), 0.018 + 0.004 * math.cos(k * 90), 0) for k in np.linspace(0.1, 0.45, 26)]), 0.0016, "metal", "#b9bdbb", 3)
    t.rod(b - V(0.022, 0, 0), b + V(0.022, 0, 0), 0.012, "metal", c, 8); m = V(0, 0.27, 0.215); t.rod(d, m + V(0, 0.06, 0), 0.006, "metal", c, 6); t.add(lathe([(0, -0.06), (0.018, -0.058), (0.027, -0.045), (0.029, 0.03), (0.024, 0.045), (0, 0.048)], 14, colour("#c9cdca")).at(*m), "metal", gloss=0.6); [t.add(torus(0.029, 0.002, colour("#6f7371"), n=14, k=4, at=m + V(0, -0.045 + 0.012 * i, 0)), "metal") for i in range(6)]; t.add(torus(0.052, 0.005, colour(c), n=18, k=5, at=m), "metal"); [t.rod(m + V(math.cos(q) * 0.03, 0, math.sin(q) * 0.03), m + V(math.cos(q) * 0.05, 0, math.sin(q) * 0.05), 0.002, "metal", "#c9cdca", 4) for q in (0.4, 2.0, 3.5, 5.2)]
    t.add(ball(0.012, colour("#ff5a3a"), sides=8, rings=5, at=m + V(0, 0.056, 0.01)), "plaster", raw=True, glow=1.0); t.tube(smoothline([b, b + V(0, 0.03, -0.05), (0.02, 0.2, -0.24), (0.02, 0.0, -0.25), (0.03, 0.004, -0.1)], 4), 0.003, "plaster", TAR, 4)


@thing("fridge")
def fridge(t):
    a, b, H = 0.33, 0.30, 1.6; c = "#f3efe5"
    out = lambda s, y0, y1, r: [(-a * s, y0), (a * s, y0)] + [(a * s - r + r * math.cos(q), y1 - r + r * math.sin(q)) for q in np.linspace(0, math.pi / 2, 6)] + [(-a * s + r - r * math.sin(q), y1 - r + r * math.cos(q)) for q in np.linspace(0, math.pi / 2, 6)]
    t.add(extrude(out(1, 0.08, H - 0.02, 0.12), 0.54, None, (0, 0, -0.33), colour(c), 0.01), "metal", gloss=0.75)
    def bulge(y0, y1, r, up):
        O = np.array(out(0.985, y0, y1, r) if up else [(-a * 0.985, y0), (a * 0.985, y0), (a * 0.985, y1), (-a * 0.985, y1)]); m = O.mean(0); return loft([np.concatenate([m + (O - m) * k, np.full((len(O), 1), z)], 1) for k, z in ((1, 0.2), (1, 0.255), (0.985, 0.275), (0.93, 0.292), (0.7, 0.303))], c, True, 45, (False, True))
    t.add(bulge(0.12, 1.10, 0, False), "metal", gloss=0.8); t.add(bulge(1.12, H - 0.025, 0.12, True), "metal", gloss=0.8); t.stick((-a + 0.01, 1.11, 0.21), (a - 0.01, 1.11, 0.21), 0.02, 0.03, "metal", "#5a5d5e", 0.003, up=(0, 0, 1), tone=0)
    for y0, y1 in ((0.86, 1.04), (1.18, 1.31)):
        t.tube(smoothline([(-0.25, y0, 0.285), (-0.25, y0 + 0.02, 0.33), (-0.25, y1 - 0.02, 0.33), (-0.25, y1, 0.285)], 4), 0.011, "metal", "#d9dcda", 8, gloss=0.95)
    t.add(bx(-0.06, 0.06, 1.44, 1.47, 0.302, 0.31, "#d9dcda", 0.004), "metal", gloss=0.95); [t.rod((x * 0.27, 0, z), (x * 0.27, 0.09, z), 0.022, "metal", "#2a2d2e", 8) for x in (-1, 1) for z in (-0.26, 0.15)]; t.add(plate([(0.05, 0.72, 0.3085), (0.2, 0.74, 0.3085), (0.19, 0.93, 0.3085), (0.04, 0.91, 0.3085)], (0, 0, 1), PAPER), "plaster", raw=True); stencil(t, [((0.075, 0.88 - 0.03 * i), (0.165 - 0.02 * (i % 2), 0.889 - 0.03 * i)) for i in range(4)], (0, 0, 0.309), np.eye(3), "#3a5f8a", 0.006); t.nails([(0.12, 0.915, 0.309)], r=0.012, col=RED)
    t.add(lathe([(0, 0), (0.09, 0), (0.12, 0.05), (0.115, 0.055), (0.085, 0.01), (0, 0.01)], 14, colour("#7fb3ae")).at(0.08, H - 0.02, -0.08), "plaster", gloss=0.8); [t.add(ball(0.036, colour(q), sides=9, rings=6, at=(0.08 + x, H + 0.03, -0.08 + z)), "plaster", gloss=0.4) for x, z, q in ((-0.035, 0.02, "#e8872a"), (0.04, 0.03, "#e8872a"), (0.0, -0.04, "#d9b22a"))]; t.box(-a, a, 0, H - 0.03, -0.32, 0.29, "metal")


def framed(t, w, h_, col="#a9783f", mat_=True, fw=0.04):
    a, b = w / 2, h_ / 2
    for s in (-1, 1):
        t.stick((-a, s * (b - fw / 2), 0.02), (a, s * (b - fw / 2), 0.02), fw, 0.032, "timber", col, 0.008, up=(0, 0, 1), gloss=0.3); t.stick((s * (a - fw / 2), -b + fw, 0.02), (s * (a - fw / 2), b - fw, 0.02), fw, 0.032, "timber", col, 0.008, up=(0, 0, 1), gloss=0.3)
    t.add(bx(-a + 0.01, a - 0.01, -b + 0.01, b - 0.01, 0.002, 0.008, "#efe7d3", 0.001), "plaster", raw=True); return a - fw, b - fw


@thing("picture_a")
def picture_a(t):
    """The wave, off a poster, in a frame that was too big for it."""
    a, b = framed(t, 0.6, 0.8, "#e9e2cf"); t.crop("poster_mormor", (0.04, 0.155, 0.96, 0.81), 0.40, 0.402, (0, 0.045, 0.0105), gloss=0.2); t.add(bx(-0.05, 0.05, -0.222, -0.212, 0.008, 0.0095, "#8a7f6c", 0.0005), "plaster", raw=True)


@thing("picture_b")
def picture_b(t):
    """Three herrings on a plate: hangs in every other kitchen."""
    a, b = framed(t, 0.9, 0.65, "#8a5a33"); t.crop("poster_sill", (0.07, 0.31, 0.93, 0.715), 0.72, 0.478, (0, 0.0, 0.0105), "#f4f0e4", gloss=0.2)


@thing("picture_c")
def picture_c(t):
    """Seen from above: a cat's bowl, empty, and half a tail."""
    a, b = framed(t, 0.36, 0.46, "#3f2a1e", fw=0.032); t.crop("poster_katt", (0.10, 0.365, 0.90, 0.775), 0.245, 0.177, (0, 0.03, 0.0105), gloss=0.3)


@thing("rug")
def rug(t):
    h = t.h; t.dirt = 0.12; cs = [colour(c) for c in ("#b8402f", "#f0e2c4", "#2f6f77", "#e0a23a", "#f0e2c4", "#7f2f2a")]; w = np.array([0.18, 0.05, 0.12, 0.04, 0.05, 0.10]); e = np.cumsum(np.tile(w, 5)); n = 64
    def c(q):
        v = q[..., 1] * 2.2; k = np.searchsorted(e, v) % 6; C = np.array(cs)[k]; return C * (1 + 0.04 * np.sin(q[..., 0] * 150))[..., None]
    t.add(grid(lambda u, v: ((u - 0.5) * 1.5, 0.012 + 0.006 * max(0.0, float(vnoise(np.array([u * 4, v * 5, 1.0]), 4))), (v - 0.5) * 2.2), 8, n, c), "cloth", both=True)
    for s in (-1, 1):
        t.add(bunch([_fr2(V(x, 0.010, s * 1.1), (s + 1) / 2) for x in np.linspace(-0.74, 0.74, 48)]), "cloth", tint="#efe3c8", both=True); t.stick((s * 0.75, 0.006, -1.1), (s * 0.75, 0.006, 1.1), 0.012, 0.012, "cloth", "#7f2f2a", 0.003, tone=0)


@thing("rug_round")
def rug_round(t):
    h = t.h; t.dirt = 0.1; cs = ["#d9694f", "#efe3c8", "#4f8f94", "#e3b04e", "#8a9f8a", "#efe3c8", "#b8674a", "#5f7f9a"]; R = 0.8; n = 13
    k = 22; q = np.arange(2 * n + 1); prof = [(R * i / (2 * n), 0.017 if i % 2 else 0.007) for i in q]; c = np.array([h.tone(colour(cs[min(n - 1, i // 2) % 8]), 0.03) * (1.06 if i % 2 else 0.72) for i in q])      # a plait laid round and round
    g = _lathe(prof[::-1], k, c[::-1], crease=180); g.n = np.where(g.n[:, 1:2] < 0, -g.n, g.n); g.wind_up(); t.add(g, "cloth"); t.add(_lathe([(R + 0.006, 0.0), (R, 0.007)], k, colour(cs[(n - 1) % 8]) * 0.6), "cloth", both=True)


@thing("ceiling_fan")
def ceiling_fan(t):
    t.foot = 0; t.add(lathe([(0, -0.03), (0.05, -0.03), (0.065, -0.012), (0.066, 0)], 14, colour(BRASS)), "metal", gloss=0.6); t.rod((0, 0, 0), (0, -0.24, 0), 0.012, "metal", BRASS, 8, gloss=0.6); t.add(lathe([(0, -0.37), (0.05, -0.365), (0.085, -0.34), (0.095, -0.31), (0.09, -0.27), (0.05, -0.24), (0, -0.235)], 16, colour("#6b4a2f")), "timber", gloss=0.5); t.add(torus(0.095, 0.008, colour(BRASS), n=18, k=5, at=(0, -0.305, 0)), "metal", gloss=0.7)
    for i in range(4):
        a = TAU * i / 4 + 0.3
        with t.at(0, -0.32, 0, yaw=a):
            t.stick((0, 0, 0.07), (0, -0.005, 0.2), 0.03, 0.008, "metal", BRASS, 0.002, tone=0, gloss=0.6); g = extrude([(-0.045, 0.16), (0.045, 0.16), (0.072, 0.3), (0.075, 0.64), (0.05, 0.685), (-0.05, 0.685), (-0.075, 0.64), (-0.072, 0.3)], 0.008, RX(math.pi / 2), (0, 0.0, 0), colour("#a9783f"), 0.002); g.xf(RZ(0.2)); t.add(g, "timber", along=(0, 0, 1), gloss=0.35)
    t.add(ball(0.05, colour("#ffedc8"), sides=14, rings=9, at=(0, -0.41, 0), squash=(1, 0.85, 1)), "plaster", raw=True, glow=1.0, gloss=0.5); t.tube([(0.05, -0.36, 0.03), (0.05, -0.44, 0.03)], 0.0015, "metal", BRASS, 4)


@thing("lamp_hang")
def lamp_hang(t):
    t.foot = 0; t.add(lathe([(0, -0.022), (0.035, -0.022), (0.045, -0.008), (0.046, 0)], 12, colour("#e9e2cf")), "plaster"); t.tube([(0, 0, 0), (0, -0.7, 0)], 0.004, "cloth", "#3a2f26", 5); t.add(lathe([(0.024, -0.80), (0.026, -0.72), (0.02, -0.70), (0, -0.695)], 10, colour(BRASS)), "metal", gloss=0.7); t.add(lathe([(0.208, -0.945), (0.212, -0.935), (0.19, -0.865), (0.11, -0.785), (0.045, -0.75), (0.028, -0.745)], 22, colour("#f1ecdf")), "metal", gloss=0.6); t.add(lathe([(0.205, -0.943), (0.186, -0.87), (0.107, -0.792), (0.03, -0.755)], 22, colour("#fff4dd")), "plaster", raw=True, both=True, glow=0.35); t.add(torus(0.21, 0.004, colour("#3a3f41"), n=24, k=5, at=(0, -0.94, 0)), "metal"); t.add(ball(0.035, colour("#fff0cc"), sides=12, rings=8, at=(0, -0.865, 0), squash=(1, 1.25, 1)), "plaster", raw=True, glow=1.0); t.light(0, -0.92, 0)


def storm_lantern(t, y=0.0, hook=True):
    c = "#a7472f"; g = "#8f9391"
    with t.at(0, y, 0):
        t.add(lathe([(0, 0), (0.087, 0), (0.09, 0.055), (0.07, 0.075), (0.045, 0.082), (0.04, 0.10), (0, 0.10)], 11, colour(c)), "metal", gloss=0.4); t.rod((0.06, 0.06, 0.02), (0.09, 0.085, 0.03), 0.014, "metal", g, 8); t.glass(lathe([(0.042, 0.10), (0.062, 0.13), (0.066, 0.17), (0.042, 0.235)], 10, (1, 1, 1)), "#ffffff"); t.add(blade((0, 0.12, 0), (0.05, 1, 0), 0.075, 0.032, "#ffb347", 0, 0.3, 3, "#fff2b8", shape=(0.5, 1.0, 0.6, 0.0)), "plaster", raw=True, both=True, glow=1.0); t.add(blade((0, 0.12, 0), (0.0, 1, 0.05), 0.07, 0.03, "#ffb347", 0, 0.3, 3, "#fff2b8", up=(1, 0, 0), shape=(0.5, 1.0, 0.6, 0.0)), "plaster", raw=True, both=True, glow=1.0)
        t.add(lathe([(0.044, 0.235), (0.055, 0.25), (0.035, 0.285), (0.04, 0.31), (0, 0.332)], 10, colour(c)), "metal", gloss=0.4)
        for s in (-1, 1):
            t.tube(smoothline([(s * 0.082, 0.05, 0), (s * 0.108, 0.10, 0), (s * 0.108, 0.24, 0), (s * 0.07, 0.31, 0), (s * 0.03, 0.31, 0)], 2), 0.009, "metal", c, 4)
        t.tube([(math.cos(a) * 0.066, 0.17, math.sin(a) * 0.066) for a in np.linspace(0, TAU, 9)], 0.0018, "metal", g, 3, cap=False); [t.tube([(math.cos(a) * 0.044, 0.10, math.sin(a) * 0.044), (math.cos(a) * 0.067, 0.17, math.sin(a) * 0.067), (math.cos(a) * 0.046, 0.236, math.sin(a) * 0.046)], 0.0018, "metal", g, 3) for a in (0.7, 2.27, 3.84, 5.4)]
    P = [(0.108, y + 0.2, 0)] + [(0.108 * math.cos(q) * (1 if hook else 1.0), y + 0.24 + (0.20 if hook else 0.07) * math.sin(q), (0.0 if hook else 0.09 * math.sin(q))) for q in np.linspace(0, math.pi, 11)] + [(-0.108, y + 0.2, 0)]; t.tube(P, 0.0025, "metal", g, 4)


@thing("lantern_hang")
def lantern_hang(t):
    t.foot = 0; storm_lantern(t, -0.64); t.tube([(0, 0, 0), (0, -0.2, 0)], 0.005, "rope", "#cdb68a", 5); t.light(0, -0.45, 0)


@thing("lantern_stand")
def lantern_stand(t):
    t.foot = 0; storm_lantern(t, 0.0, False); t.light(0, 0.18, 0)


@thing("jukebox")
def jukebox(t):
    a, H = 0.45, 1.5; b = 0.28; dome = lambda s, y0, top: [(-a * s, y0), (a * s, y0)] + [(a * s * math.cos(q), top - a * s + a * s * math.sin(q)) for q in np.linspace(0, math.pi, 17)]
    t.add(extrude(dome(1.0, 0.06, H), 0.44, None, (0, 0, -b), colour("#7a3d24"), 0.012), "timber", along=(0, 1, 0), gloss=0.8)
    for s, z0, z1, c, gl in ((0.97, 0.15, 0.25, "#ffa52e", 0.15), (0.86, 0.15, 0.262, "#e2361f", 0.22), (0.80, 0.15, 0.268, "#ffc04a", 0.12)):      # weak enough to keep their colour after dark
        O = dome(s, 0.1, H - 0.02 - (0.97 - s) * a * 0.6); t.add(extrude(O, z1 - z0, None, (0, 0, z0), colour(c), 0.012), "plaster", raw=True, glow=gl, gloss=0.8)
    O = dome(0.70, 0.12, H - 0.11); t.add(extrude(O, 0.115, None, (0, 0, 0.16), colour("#4a2618"), 0.008), "timber", gloss=0.7); t.add(extrude([(-0.27, 0.86), (0.27, 0.86)] + [(0.27 * math.cos(q), 1.05 + 0.27 * math.sin(q)) for q in np.linspace(0, math.pi, 13)], 0.012, None, (0, 0, 0.272), colour("#ffe7b0"), 0.003), "plaster", raw=True, glow=0.13, gloss=0.9)
    for i in range(9):                # the records in their fan, behind glass
        x = -0.2 + 0.05 * i; t.stick((x, 0.89, 0.286), (x * 1.05, 1.06 + 0.02 * (i % 2), 0.286), 0.012, 0.006, "plaster", TAR if i % 2 else "#c2352b", 0.001, tone=0, up=(0, 0, 1), gloss=0.8)
    t.add(bx(-0.27, 0.27, 0.70, 0.83, 0.272, 0.30, "#d9dcda", 0.008), "metal", gloss=0.95)
    for r in range(2):
        for i in range(10):
            t.add(bx(-0.235 + 0.048 * i, -0.2 + 0.048 * i, 0.715 + 0.055 * r, 0.75 + 0.055 * r, 0.299, 0.312, ["#f7f0de", "#e8694a", "#7fb3ae"][(i + r) % 3], 0.003), "plaster", gloss=0.7)
    t.add(bx(-0.26, 0.26, 0.15, 0.66, 0.272, 0.278, "#c9a24a", 0.003), "cloth", raw=True); [t.stick((-0.22 + 0.055 * i, 0.16, 0.284), (-0.22 + 0.055 * i, 0.65 - 0.012 * (i - 4) ** 2 * 0.6, 0.284), 0.012, 0.012, "metal", "#d9dcda", 0.003, tone=0, up=(0, 0, 1), gloss=0.95) for i in range(9)]; t.add(aim(torus(0.09, 0.012, colour("#d9dcda"), n=20, k=6), (0, 0.42, 0.292), (0, 0.42, 1)), "metal", gloss=0.95)
    [t.add(bx(s * 0.40 - 0.05, s * 0.40 + 0.05, 0, 0.09, -0.24, 0.26, "#2a2320", 0.01), "timber") for s in (-1, 1)]; t.light(0, 1.1, 0.5); t.box(-a, a, 0, H - 0.2, -b, 0.28); t.hull([(x, y, z) for x, y in ((-a, H - 0.45), (a, H - 0.45), (-0.3, H - 0.1), (0.3, H - 0.1), (-0.12, H), (0.12, H)) for z in (-b, 0.16)], "wood")


@thing("bed")
def bed(t):
    a, L = 0.46, 1.0; c = "#23282b"; t.dirt = 0.1
    for z, H in ((-L, 0.95), (L, 0.7)):
        for s in (-1, 1):
            t.rod((s * a, 0, z), (s * a, H - 0.04, z), 0.016, "metal", c, 9, gloss=0.3); t.add(ball(0.03, colour(BRASS), sides=10, rings=7, at=(s * a, H - 0.02, z)), "metal", gloss=0.8)
        t.tube(smoothline([(-a, H - 0.12, z), (-a * 0.5, H - 0.03, z), (0, H, z), (a * 0.5, H - 0.03, z), (a, H - 0.12, z)], 4), 0.011, "metal", c, 7, gloss=0.3); t.rod((-a, 0.35, z), (a, 0.35, z), 0.011, "metal", c, 7)
        for i in range(1, 6):
            x = -a + 2 * a * i / 6; t.rod((x, 0.35, z), (x, H - 0.03 - 0.06 * abs(x / a) ** 2, z), 0.006, "metal", c, 6); t.add(ball(0.012, colour(BRASS), sides=7, rings=5, at=(x, 0.6 if z < 0 else 0.5, z)), "metal", gloss=0.7)
    for s in (-1, 1):
        t.stick((s * a, 0.27, -L), (s * a, 0.27, L), 0.02, 0.05, "metal", c, 0.003, tone=0)
    t.add(bx(-0.45, 0.45, 0.29, 0.46, -0.97, 0.97, "#efe6d2", 0.045), "cloth"); h = t.h
    for i in range(2):                # two pillows, one fallen a little
        g = _ball(1.0, colour("#fbf7ec"), "wood", 12, 7); g.p = np.sign(g.p) * np.abs(g.p) ** 0.7 * (0.22, 0.075, 0.15); g.n = unit(g.n * (1, 2, 1)); g.xf(RY(0.12 * (1 - 2 * i)) @ RX(-0.15), (-0.215 + 0.43 * i, 0.525, -0.78)); t.add(g, "cloth")
    cs = [colour(q) for q in ("#e8694a", "#f3e6c9", "#2f8f8c", "#eeb440", "#c9d6cf", "#7f5a7a", "#f0b9a6", "#24405a")]; nx, nz = 8, 11; W = 1.24
    def f(u, v):                      # a patched quilt, over the edge at both sides
        x = (u - 0.5) * W; z = -0.5 + 1.52 * v; d = max(0, abs(x) - 0.46); y = 0.485 + 0.012 * math.sin(u * 25) * math.sin(v * 30) - d * 1.5; return (math.copysign(min(abs(x), 0.46 + d * 0.16), x), y - 0.0, z)
    for i in range(nx):
        for j in range(nz):
            t.add(grid(lambda u, v: f((i + u) / nx, (j + v) / nz), 1, 1, cs[(i * 3 + j * 5 + (i * j) % 3) % 8]), "cloth", both=True)
    t.add(grid(lambda u, v: f(u, -0.09 + 0.1 * v) + np.array((0, 0.012, 0)), 10, 2, "#fbf7ec"), "cloth", both=True); t.box(-0.48, 0.48, 0, 0.5, -1.0, 1.0, "cloth", BOUNCE); t.box(-0.48, 0.48, 0.5, 0.92, -1.02, -0.98, "metal")


@thing("stove")
def stove(t):
    c = "#2b2e30"; a, b = 0.32, 0.27; [t.stick((x * 0.26, 0, z * 0.21), (x * 0.24, 0.16, z * 0.19), 0.04, 0.03, "metal", c, 0.006, tone=0) for x in (-1, 1) for z in (-1, 1)]; t.add(bx(-0.29, 0.29, 0.15, 0.80, -0.24, 0.24, c, 0.018), "metal", gloss=0.25); t.add(bx(-a, a, 0.80, 0.84, -b, b, "#3a3e40", 0.010), "metal", gloss=0.5); t.add(bx(-0.27, 0.05, 0.38, 0.72, 0.24, 0.262, "#363a3c", 0.008), "metal", gloss=0.35); t.add(bx(0.08, 0.27, 0.24, 0.72, 0.24, 0.258, "#363a3c", 0.008), "metal", gloss=0.35)
    t.add(bx(-0.22, 0.0, 0.50, 0.62, 0.261, 0.266, "#ff9a3c", 0.003), "plaster", raw=True, glow=0.45); [t.stick((-0.225 + 0.045 * i, 0.49, 0.268), (-0.225 + 0.045 * i, 0.63, 0.268), 0.012, 0.008, "metal", c, 0.002, tone=0, up=(0, 0, 1)) for i in range(6)]; t.add(bx(-0.27, 0.05, 0.20, 0.33, 0.24, 0.256, "#363a3c", 0.006), "metal", gloss=0.35)
    for x, y in ((0.02, 0.42), (0.11, 0.48), (-0.11, 0.265)):
        t.add(ball(0.016, colour(BRASS), sides=8, rings=6, at=(x, y, 0.275)), "metal", gloss=0.8)
    t.tube([(-a + 0.03, 0.78, b + 0.035), (a - 0.03, 0.78, b + 0.035)], 0.009, "metal", BRASS, 7, gloss=0.8); [t.rod((x, 0.78, b - 0.03), (x, 0.78, b + 0.035), 0.007, "metal", BRASS, 6) for x in (-0.27, 0.27)]
    for x in (-0.15, 0.14):
        t.add(lathe([(0, 0.8425), (0.09, 0.8425), (0.092, 0.840)], 20, colour("#1d1f20")).at(x, 0, 0.05), "metal", raw=True); t.add(torus(0.05, 0.002, colour("#44484a"), n=16, k=4, at=(x, 0.843, 0.05)), "metal", raw=True)
    t.add(lathe([(0.06, 0.84), (0.075, 0.84), (0.075, 0.86), (0.06, 0.865), (0.06, 2.1), (0.066, 2.105), (0.066, 2.13), (0.06, 2.135), (0.06, 2.6), (0.052, 2.6), (0.05, 2.52), (0, 2.52)], 14, colour("#3a3e40")).at(0, 0, -0.15), "metal", gloss=0.3)
    with t.at(0.14, 0.843, 0.05, yaw=0.5):         # the kettle
        t.add(lathe([(0, 0), (0.085, 0), (0.095, 0.02), (0.09, 0.07), (0.06, 0.11), (0.03, 0.12), (0.028, 0.128), (0.01, 0.135), (0.012, 0.15), (0, 0.155)], 16, colour(COPPER)), "metal", gloss=0.8); t.tube(smoothline([(0, 0.05, 0.08), (0, 0.08, 0.125), (0, 0.125, 0.15)], 4), np.linspace(0.02, 0.010, 9), "metal", COPPER, 7, gloss=0.8); t.tube(arc((0, 0.10, 0), 0.085, 0.25, math.pi - 0.25, 10, (0, 0, 1), (0, 1, 0)), 0.006, "metal", BRASS, 6)
    t.light(-0.1, 0.56, 0.45); t.box(-a, a, 0, 0.84, -b, b, "metal"); t.drum(0.07, 0.84, 2.6, "metal", sides=6, z=-0.15)


def sofa_shape(t, W, legs="#6b4a2f", seats=2, c="#f2ebdc", D=0.85):
    a = W / 2; b = D / 2; ar = 0.16
    t.dirt = 0.12; t.add(bx(-a + 0.03, a - 0.03, 0.11, 0.27, -b + 0.05, b - 0.05, c, 0.02), "cloth"); t.add(_puff(-a + 0.02, a - 0.02, 0.2, 0.8, -b, -b + 0.24, 0.09, c), "cloth")
    for s in (-1, 1):
        x0, x1 = sorted((s * a, s * (a - ar))); t.add(_puff(x0, x1, 0.12, 0.60, -b + 0.03, b - 0.02, 0.07, c), "cloth"); [t.add(lathe([(0.018, 0), (0.028, 0.10), (0.03, 0.13)], 8, colour(legs)).at(s * (a - 0.08), 0, z), "timber", gloss=0.4) for z in (-b + 0.1, b - 0.1)]
    w = (W - 2 * ar) / seats
    for i in range(seats):
        x = -a + ar + w * i; t.add(_puff(x + 0.004, x + w - 0.004, 0.26, 0.43, -b + 0.2, b - 0.02, 0.06, c), "cloth"); g = _puff(x + 0.01, x + w - 0.01, 0.42, 0.78, -b + 0.18, -b + 0.36, 0.08, c); g.xf(RX(-0.12), (0, 0.0, -0.05)); t.add(g, "cloth")
    t.box(-a, a, 0, 0.42, -b, b, "cloth", BOUNCE); t.box(-a, a, 0.42, 0.78, -b, -b + 0.28, "cloth"); [t.box(min(s * a, s * (a - ar)), max(s * a, s * (a - ar)), 0.42, 0.59, -b + 0.28, b, "cloth") for s in (-1, 1)]


def _puff(x0, x1, y0, y1, z0, z1, e, col, n=6):
    """A cushion: a block blown up, its edges round."""
    q = np.linspace(-1, 1, n); out = []
    for ax in range(3):
        for s in (-1, 1):
            U, W_ = np.meshgrid(q, q, indexing="ij"); P = np.zeros((n, n, 3)); P[..., ax] = s; P[..., (ax + 1) % 3] = U; P[..., (ax + 2) % 3] = W_; P = P if s > 0 else P[:, ::-1]; out.append(P)
    H = np.array([x1 - x0, y1 - y0, z1 - z0]) / 2; M = np.array([x1 + x0, y1 + y0, z1 + z0]) / 2; g = []
    for P in out:
        c = P * H; k = np.clip(np.abs(c) - (H - e), 0, None) * np.sign(c); inner = np.clip(c, -(H - e), H - e); L = np.linalg.norm(k, axis=-1, keepdims=True); d = np.where(L > 1e-9, k / np.maximum(L, 1e-9), 0); far = np.max(np.abs(k), axis=-1, keepdims=True); p = inner + d * far; g.append(sheet(p + M, colour(col)))
    g = join(g); d = g.p - M; k = np.clip(np.abs(d) - (H - e), 0, None) * np.sign(d); g.n = unit(k + d / H * e * 0.25); f = np.cross(g.p[g.t[:, 1]] - g.p[g.t[:, 0]], g.p[g.t[:, 2]] - g.p[g.t[:, 0]]); bad = (f * g.n[g.t].sum(1)).sum(1) < 0; g.t[bad] = g.t[bad][:, ::-1]; return g


@thing("sofa")
def sofa(t):
    sofa_shape(t, 1.9, seats=2)
    with t.at(-0.55, 0.60, -0.02, M=RY(0.25) @ RX(-0.35)):
        g = ball(1.0, colour("#e2a13f"), sides=14, rings=8); g.p = np.sign(g.p) * np.abs(g.p) ** 0.62 * (0.2, 0.2, 0.07); g.n = unit(g.n * (1, 1, 2)); t.add(g, "cloth")
    t.add(striped(lambda u, v: (0.42 + 0.42 * u, 0.815 + 0.01 * math.sin(u * 14) - 0.33 * max(0, v - 0.45) / 0.55 * 1.0 - 0.3 * max(0, 0.25 - v) / 0.25, -0.44 + 0.27 * smooth(0.2, 0.5, v) + 0.03 * v), 8, np.array([0, 1, 3, 4, 6, 7, 9, 10, 12]) / 12, ["#2f6f77", "#e9dfc8"] * 4, "v", 1), "cloth", both=True)


@thing("armchair")
def armchair(t):
    sofa_shape(t, 0.8, seats=1, D=0.8)


@thing("desk")
def desk(t):
    c = "#c99c68"; a, b, H = 0.75, 0.35, 0.75
    for i in range(4):
        z = -b + 0.0875 + 0.175 * i; t.stick((-a, H - 0.016, z), (a, H - 0.016, z), 0.173, 0.032, "timber", c, 0.006, "#e6c79a", gloss=0.3)
    for s in (-1, 1):
        t.stick((s * (a - 0.06), 0, -b + 0.06), (s * (a - 0.06), H - 0.03, -b + 0.06), 0.055, 0.055, "timber", c, 0.007, up=(0, 0, 1)); t.stick((s * (a - 0.06), 0, b - 0.06), (s * (a - 0.06), H - 0.03, b - 0.06), 0.055, 0.055, "timber", c, 0.007, up=(0, 0, 1))
    t.add(bx(a - 0.42, a - 0.05, 0.10, H - 0.035, -b + 0.05, b - 0.04, "#b98a58", 0.006), "timber", along=(0, 1, 0)); t.stick((-a + 0.08, H - 0.09, b - 0.05), (a - 0.42, H - 0.09, b - 0.05), 0.12, 0.022, "timber", c, 0.005, up=(0, 0, 1)); t.stick((-a + 0.08, 0.4, -b + 0.05), (a - 0.42, 0.4, -b + 0.05), 0.5, 0.018, "timber", "#b98a58", 0.004, up=(0, 0, 1))
    for i in range(3):
        y = 0.215 + 0.195 * i; t.add(bx(a - 0.40, a - 0.07, y - 0.088, y + 0.088, b - 0.043, b - 0.022 + (0.05 if i == 1 else 0), c, 0.006), "timber", along=(1, 0, 0)); z = b - 0.02 + (0.05 if i == 1 else 0); t.tube(arc((a - 0.235, y + 0.012, z), 0.035, math.pi, TAU, 8), 0.004, "metal", BRASS, 5, gloss=0.6)
    t.add(bx(-0.3, 0.2, H, H + 0.004, -0.16, 0.2, "#4f7f6a", 0.001), "cloth", raw=True); t.add(bx(-0.18, 0.06, H + 0.004, H + 0.007, -0.1, 0.17, PAPER, 0.0005), "plaster", raw=True); t.add(lathe([(0, 0), (0.035, 0), (0.038, 0.09), (0.034, 0.09), (0.031, 0.006), (0, 0.006)], 12, colour("#7fb3ae")).at(0.38, H, -0.2), "plaster", gloss=0.7); [t.rod((0.38 + 0.01 * i, H + 0.01, -0.2), (0.38 + 0.022 * i, H + 0.17 - 0.01 * abs(i), -0.21 + 0.012 * i), 0.0035, "timber", ["#e2a13f", "#c2352b", "#2f4a5f"][i % 3], 6) for i in (-1, 0, 1)]
    t.box(-a, a, H - 0.05, H, -b, b); t.box(a - 0.42, a, 0, H - 0.05, -b, b); t.box(-a + 0.02, -a + 0.1, 0, H - 0.05, -b, b)


@thing("sewing_machine")
def sewing_machine(t):
    H = 0.78; k = "#1c1d1f"; t.stick((-0.45, H - 0.014, 0), (0.45, H - 0.014, 0), 0.48, 0.028, "timber", "#b98350", 0.007, gloss=0.5)
    for s in (-1, 1):                 # iron legs, full of curls
        x = s * 0.33
        for z in (-0.19, 0.19):
            t.tube(smoothline([(x, 0.0, z * 1.1), (x, 0.12, z * 0.75), (x, 0.4, z * 0.55), (x, H - 0.03, z * 0.95)], 4), 0.011, "metal", k, 6)
        t.tube([(x, 0.03, -0.2), (x, 0.03, 0.2)], 0.011, "metal", k, 6); t.tube([(x, H - 0.04, -0.2), (x, H - 0.04, 0.2)], 0.011, "metal", k, 6); [t.tube(curl((x, 0.56, q * 0.045), 0.055, 0.015, 0, q * 1.4, 14, (0, 0, 1), (0, 1, 0)), 0.006, "metal", k, 5) for q in (-1, 1)]; [t.tube(curl((x, 0.24, q * 0.04), 0.05, 0.015, 3.1, -q * 1.4, 14, (0, 0, 1), (0, 1, 0)), 0.006, "metal", k, 5) for q in (-1, 1)]
    for y in (0.3, 0.1):
        t.rod((-0.33, y, -0.03 if y > 0.2 else 0.02), (0.33, y, -0.03 if y > 0.2 else 0.02), 0.009, "metal", k, 6)
    t.stick((-0.16, 0.115, 0.0), (0.16, 0.115, 0.0), 0.26, 0.014, "metal", k, 0.004, tone=0); wheel(t, (0.27, 0.34, -0.05), 0.15, 0.008, 6, k, k, 0.02)
    # the machine itself: black and gold
    t.add(bx(-0.2, 0.2, H, H + 0.03, -0.09, 0.09, "#8a5a33", 0.006), "timber", gloss=0.5); t.add(bx(0.09, 0.17, H + 0.03, H + 0.23, -0.045, 0.045, k, 0.018), "metal", gloss=0.9); t.add(bx(-0.17, 0.15, H + 0.17, H + 0.235, -0.038, 0.038, k, 0.02), "metal", gloss=0.9); t.add(bx(-0.185, -0.12, H + 0.10, H + 0.225, -0.035, 0.035, k, 0.014), "metal", gloss=0.9); t.rod((-0.15, H + 0.03, 0), (-0.15, H + 0.11, 0), 0.005, "metal", "#d9dcda", 6, gloss=0.9); wheel(t, (0.195, H + 0.19, 0), 0.055, 0.008, 5, "#d9dcda", k, 0.016); t.tube([(-0.11, H + 0.203, 0.0395), (0.13, H + 0.203, 0.0395)], 0.0025, "metal", BRASS, 4, raw=True); t.tube([(-0.11, H + 0.19, 0.0395), (0.08, H + 0.19, 0.0395), (0.13, H + 0.12, 0.0465), (0.13, H + 0.05, 0.0465)], 0.002, "metal", BRASS, 4, raw=True)
    t.add(lathe([(0, 0), (0.012, 0), (0.012, 0.035), (0, 0.035)], 8, colour(CORAL)).at(0.06, H + 0.235, 0), "cloth"); t.add(grid(lambda u, v: (-0.36 + 0.34 * u, H + 0.034 + 0.012 * math.sin(u * 9) + (0 if v < 0.75 else -0.9 * (v - 0.75)), -0.06 + 0.37 * min(v, 0.75) / 0.75 + (0.0 if v < 0.75 else 0.02)), 8, 10, "#7fb3ae"), "cloth", both=True); t.box(-0.45, 0.45, H - 0.06, H, -0.24, 0.24); [t.box(s * 0.33 - 0.03, s * 0.33 + 0.03, 0, H - 0.06, -0.2, 0.2, "metal") for s in (-1, 1)]


@thing("dummy")
def dummy(t):
    for i in range(3):
        a = TAU * i / 3 + 0.5; t.tube(smoothline([(0, 0.20, 0), (math.cos(a) * 0.08, 0.12, math.sin(a) * 0.08), (math.cos(a) * 0.17, 0.02, math.sin(a) * 0.17), (math.cos(a) * 0.2, 0.012, math.sin(a) * 0.2)], 4), 0.013, "timber", "#7a4f2c", 7)
    t.rod((0, 0.15, 0), (0, 0.86, 0), 0.02, "timber", "#8a5a33", 9); prof = [(0.80, 0.165, 0.115), (0.86, 0.185, 0.13), (0.95, 0.178, 0.125), (1.06, 0.135, 0.10), (1.14, 0.145, 0.11), (1.24, 0.18, 0.135), (1.33, 0.185, 0.115), (1.39, 0.13, 0.08), (1.42, 0.06, 0.058), (1.48, 0.052, 0.052)]
    L = [[(math.cos(q) * w, y, math.sin(q) * d + 0.02 * (1.18 < y < 1.32) * max(0, math.sin(q))) for q in np.arange(16) / 16 * TAU][::-1] for y, w, d in prof]; t.add(loft(L, "#e3cfa6", True, 60, (True, True)), "cloth"); t.add(lathe([(0.05, 1.48), (0.056, 1.485), (0.04, 1.51), (0.012, 1.52), (0.016, 1.54), (0, 1.55)], 12, colour("#8a5a33")), "timber", gloss=0.6)
    # half a jacket, pinned; the other half is still on the table
    H_ = lambda y: (np.interp(y, [p[0] for p in prof], [p[1] for p in prof]) + 0.012, np.interp(y, [p[0] for p in prof], [p[2] for p in prof]) + 0.012)
    def f(u, v):
        q = 1.62 - 3.3 * u; y = 1.40 - 0.62 * v; w, d = H_(max(y, 0.82)); k = 1 + 0.10 * max(0, v - 0.6); return (math.cos(q) * w * k, y, math.sin(q) * d * k + 0.018 * (1.18 < y < 1.32) * max(0, math.sin(q)))
    t.add(grid(f, 14, 12, "#2f5f70"), "cloth", both=True); t.tube([V(*f(0.0, v)) for v in np.linspace(0, 1, 10)], 0.004, "cloth", "#f3efe2", 4); [t.nails([V(*f(0.06, v)) + V(0, 0, 0.006)], r=0.010, col=BRASS) for v in (0.3, 0.55, 0.8)]; t.tube(smoothline([(0.13, 1.40, 0.02), (0.0, 1.43, 0.075), (-0.10, 1.38, 0.10), (-0.12, 1.15, 0.135), (-0.10, 0.98, 0.15)], 4), 0.006, "cloth", "#f0c94a", 4); t.drum(0.17, 0.8, 1.5, "cloth", sides=6); t.drum(0.05, 0, 0.8, "wood", sides=5)


# ----------------------------------------------------------------------
# on a table
# ----------------------------------------------------------------------
def cup(t, x, z, col, y=0.0, a=0.6):
    with t.at(x, y, z, yaw=a):
        t.add(lathe([(0, 0), (0.05, 0), (0.078, 0.013), (0.045, 0.007), (0, 0.007)], 12, colour(col)), "plaster", gloss=0.8); t.add(lathe([(0.024, 0.008), (0.041, 0.065), (0.0385, 0.065), (0.036, 0.056)], 10, colour(col)), "plaster", gloss=0.8); t.add(lathe([(0, 0.057), (0.0365, 0.057)], 10, colour("#4a2a18")), "plaster", raw=True, gloss=0.9); t.tube(arc((0.043, 0.038, 0), 0.016, -1.9, 1.9, 8), 0.004, "plaster", col, 5); t.stick((-0.06, 0.017, 0.02), (0.02, 0.013, 0.062), 0.008, 0.002, "metal", "#d9dcda", 0.0005, tone=0, gloss=0.95)


def bun(t, x, z, y=0.0):
    with t.at(x, y, z):               # a cinnamon bun on its plate
        t.add(lathe([(0, 0), (0.05, 0), (0.08, 0.010), (0.045, 0.006), (0, 0.006)], 12, colour("#f4efe2")), "plaster", gloss=0.8); n = 15; k = np.linspace(0, 1, n); P = np.stack([np.cos(k * 15) * (0.012 + 0.036 * k), 0.026 + 0.010 * (1 - k), np.sin(k * 15) * (0.012 + 0.036 * k)], 1); t.tube(P, 0.0115, "plaster", "#c98a45", 5, gloss=0.35); t.add(join([Geo([q + V(-0.004, 0.0115, 0.002), q + V(0.004, 0.0125, 0.003), q + V(0.001, 0.0125, -0.004)], [(0, 1, 2)], (0, 1, 0), colour("#fbf7ec")) for q in P[3::3]]), "plaster", raw=True)


@thing("cups")
def cups(t):
    t.foot = 0; cup(t, -0.1, 0.05, "#f4efe2"); cup(t, 0.11, -0.05, "#7fb3ae", a=2.4); bun(t, -0.1, -0.11); bun(t, 0.12, 0.11); t.add(lathe([(0, 0), (0.03, 0), (0.033, 0.005), (0.033, 0.05), (0.026, 0.06), (0, 0.062)], 12, colour("#f4efe2")).at(0.0, 0, -0.03), "plaster", gloss=0.8)


@thing("bottles")
def bottles(t):
    t.foot = 0
    for x, z, r, H, c, cap in ((-0.1, 0.02, 0.037, 0.3, "#2f5f3a", "#2a2320"), (0.0, -0.06, 0.04, 0.26, "#8a4a22", "#d9b24a"), (0.1, 0.0, 0.034, 0.23, "#d7ebe6", "#c2352b")):
        g = bottle(r, H, colour(c), cap=cap); g = g if isinstance(g, (list, tuple)) else [g]; [q.at(x, 0, z) for q in g]; t.add(g, "plaster", raw=True, gloss=0.95); t.add(lathe([(r + 0.0008, H * 0.18), (r + 0.0008, H * 0.44)], 10, colour("#efe3c6" if x < 0.05 else "#e8b24a")).at(x, 0, z), "plaster", raw=True, both=True)
    for x, z in ((-0.03, 0.09), (0.09, 0.09)):
        t.glass(lathe([(0.029, 0), (0.034, 0.095), (0.032, 0.095), (0.027, 0.008), (0, 0.008)], 12, (1, 1, 1)).at(x, 0, z), "#ffffff"); t.add(lathe([(0, 0.05), (0.029, 0.05)], 12, colour("#c9742a")).at(x, 0, z), "plaster", raw=True, gloss=0.9)


@thing("fruit_bowl")
def fruit_bowl(t):
    t.foot = 0; h = t.h; t.add(lathe([(0, 0), (0.07, 0), (0.075, 0.012), (0.14, 0.05), (0.178, 0.095), (0.17, 0.098), (0.13, 0.058), (0.0, 0.02)], 22, colour("#3f7f9a"), crease=50), "plaster", gloss=0.8); t.add(torus(0.174, 0.005, colour("#f4efe2"), n=24, k=5, at=(0, 0.096, 0)), "plaster", gloss=0.8)
    for x, y, z, r, c in ((-0.07, 0.10, 0.03, 0.046, "#e8872a"), (0.05, 0.10, 0.06, 0.045, "#e8872a"), (0.07, 0.10, -0.04, 0.044, "#c2352b"), (-0.03, 0.10, -0.07, 0.046, "#8fa83a"), (0.0, 0.155, 0.0, 0.046, "#e8872a"), (-0.10, 0.11, -0.05, 0.036, "#e3c23a"), (0.0, 0.09, 0.11, 0.036, "#e3c23a")):
        g = ball(r, h.tone(colour(c), 0.08), sides=11, rings=7, at=(x, y, z)); t.add(g, "plaster", gloss=0.35); t.rod((x, y + r * 0.94, z), (x + 0.003, y + r * 1.12, z), 0.0025, "timber", "#5a3a22", 4)
    for i in range(3):
        a = 0.2 * i; P = smoothline([(-0.02 + 0.02 * i, 0.17 + 0.012 * i, -0.13), (0.03 + 0.012 * i, 0.205 + 0.01 * i, -0.06), (0.09 + 0.01 * i, 0.20 + 0.01 * i, 0.01), (0.135 + 0.008 * i, 0.165 + 0.008 * i, 0.06)], 4); t.tube(P, np.interp(np.linspace(0, 1, len(P)), [0, 0.12, 0.5, 0.88, 1], [0.006, 0.016, 0.019, 0.016, 0.005]), "plaster", "#ecc43c", 6, gloss=0.3)


@thing("books")
def books(t):
    t.foot = 0; cs = ["#7f2f2a", "#2f4a5f", "#c9a24a", "#3f5f45"]; y = 0.0
    for i, (w, d, H) in enumerate(((0.17, 0.24, 0.035), (0.16, 0.23, 0.028), (0.15, 0.21, 0.04), (0.14, 0.2, 0.024))):
        with t.at(0.004 * i, y, -0.03, yaw=(-0.1, 0.12, -0.05, 0.3)[i]):
            t.add(bx(-w / 2, w / 2, 0, 0.004, -d / 2, d / 2, cs[i], 0.001), "cloth", raw=True); t.add(bx(-w / 2, w / 2, H - 0.004, H, -d / 2, d / 2, cs[i], 0.001), "cloth", raw=True); t.add(bx(-w / 2 + 0.002, w / 2 - 0.006, 0.004, H - 0.004, -d / 2 + 0.005, d / 2 - 0.005, "#efe6cf", 0.001), "plaster", raw=True); t.add(bx(-w / 2 - 0.003, -w / 2 + 0.003, 0, H, -d / 2, d / 2, cs[i], 0.002), "cloth", raw=True)
        y += H + 0.0005
    with t.at(0.0, y, -0.02, yaw=0.5):   # the one that is being read, face down
        for s in (-1, 1):
            t.add(grid(lambda u, v: (s * u * 0.13, 0.055 - 0.05 * u ** 0.7, (v - 0.5) * 0.2), 5, 1, CORAL), "cloth", both=True); t.add(grid(lambda u, v: (s * u * 0.124, 0.048 - 0.046 * u ** 0.7, (v - 0.5) * 0.19), 5, 1, "#efe6cf"), "plaster", raw=True, both=True)


@thing("paint_tins")
def paint_tins(t):
    t.foot = 0; h = t.h; tins = ((-0.15, 0.02, 0.085, 0.18, CORAL, True), (0.05, -0.05, 0.085, 0.18, SEA, False), (0.17, 0.08, 0.06, 0.12, SUN, True), (0.04, -0.05, 0.06, 0.05, CREAM, False))
    for i, (x, z, r, H, c, open_) in enumerate(tins):
        y = 0.18 if i == 3 else 0.0
        with t.at(x, y, z, yaw=h.u(0, 6)):
            t.add(lathe([(0, 0.002), (r, 0.002), (r * 1.02, 0.006), (r, 0.01), (r, H - 0.01), (r * 1.02, H - 0.006), (r * 1.02, H), (r * 0.9, H), (r * 0.88, H - 0.02)], 18, colour("#c3c6c3")), "metal", gloss=0.6); t.add(lathe([(r + 0.0008, H * 0.2), (r + 0.0008, H * 0.75)], 18, colour("#f4efe2")), "plaster", raw=True, both=True); t.add(lathe([(r + 0.0014, H * 0.34), (r + 0.0014, H * 0.6)], 18, colour(c)), "plaster", raw=True, both=True)
            t.add(lathe([(0, H - 0.018 if open_ else H - 0.004), (r * 0.89, H - 0.018 if open_ else H - 0.004)], 18, colour(c if open_ else "#c9ccc9")), "plaster" if open_ else "metal", raw=True, gloss=0.9)
            if open_:
                for k in range(4):    # drips
                    a = h.u(0, TAU); L = h.u(0.3, 0.8) * H; p = V(math.cos(a) * (r * 1.02 + 0.002), H, math.sin(a) * (r * 1.02 + 0.002)); t.tube([p, p - V(0, L * 0.6, 0), p - V(0, L, 0)], [0.007, 0.005, 0.007], "plaster", c, 5, gloss=0.9)
            t.tube(arc((0, H * 0.75, 0), r * 1.12, -0.5, -math.pi + 0.5, 10, (1, 0, 0), (0, 0.75, 0.66)), 0.002, "metal", "#8f9391", 4)
    t.stick((-0.2, 0.188, 0.1), (-0.12, 0.190, -0.09), 0.022, 0.012, "timber", OAK, 0.004, gloss=0.4); t.stick((-0.2, 0.188, 0.1), (-0.212, 0.187, 0.13), 0.04, 0.016, "metal", "#b9bdbb", 0.002, tone=0); t.stick((-0.212, 0.187, 0.13), (-0.232, 0.183, 0.18), 0.04, 0.012, "cloth", CORAL, 0.003, tone=0); g = lathe([(0.05, 0.001), (0.03, 0.004), (0, 0.005)], 10, colour(CORAL)); g.p[:, [0, 2]] *= (1 + 0.35 * vnoise(g.p * 40, 2))[:, None]; t.add(g.at(-0.08, 0, 0.15), "plaster", raw=True, gloss=0.8)


@thing("tool_box")
def tool_box(t):
    t.foot = 0; c = "#b8402f"; a, b, H = 0.24, 0.11, 0.17
    for s in (-1, 1):
        t.add(bx(-a, a, 0.0, H, s * b - 0.004, s * b + 0.004, c, 0.002), "metal", gloss=0.4); t.add(bx(s * a - 0.004, s * a + 0.004, 0, H, -b, b, c, 0.002), "metal", gloss=0.4)
        with t.at(0, H, s * b, M=RX(s * 1.0)):   # its two lids, folded back
            t.add(bx(-a, a, 0, 0.12, -0.003, 0.003, c, 0.002), "metal", gloss=0.4)
    t.add(bx(-a, a, 0, 0.006, -b, b, "#7a2f24", 0.002), "metal"); t.tube([(-a + 0.02, H, 0), (-a + 0.02, H + 0.12, 0), (a - 0.02, H + 0.12, 0), (a - 0.02, H, 0)], 0.007, "metal", "#8f9391", 7, gloss=0.5)
    t.stick((-0.2, 0.15, -0.05), (0.12, 0.16, -0.04), 0.022, 0.028, "timber", "#dcb074", 0.007); t.add(bx(0.11, 0.2, 0.135, 0.18, -0.055, -0.025, "#5d6265", 0.006), "metal", gloss=0.5); [t.rod((-0.19 + 0.03 * i, 0.12, 0.02 + 0.02 * i), (-0.08 + 0.03 * i, 0.165, 0.03 + 0.018 * i), 0.012, "plaster", [SUN, SEA, CORAL][i], 8, gloss=0.6) for i in range(3)]; [t.rod((-0.08 + 0.03 * i, 0.165, 0.03 + 0.018 * i), (0.04 + 0.03 * i, 0.21, 0.04 + 0.016 * i), 0.004, "metal", "#b9bdbb", 6, gloss=0.8) for i in range(3)]; t.stick((0.02, 0.13, 0.07), (0.2, 0.19, 0.05), 0.03, 0.006, "metal", "#a9adab", 0.002, tone=0, gloss=0.7)


# ======================================================================
# the wild
# ======================================================================
def rope_ring(t, x, y, z, r, k=3, thick=0.012, col="#d8c49a", tilt=0.12):
    for i in range(k):
        t.add(torus(r + thick * 0.7, thick, colour(col) * (1 - 0.05 * i), n=12, k=3, at=(x, y + thick * 1.9 * (i - (k - 1) / 2), z), M=RZ(tilt * (1 - i))), "rope")


@thing("bridge_posts")
def bridge_posts(t):
    for s in (-1, 1):
        x = s * 0.57; g = lathe([(0.075, -0.8), (0.072, 0.4), (0.066, 1.0), (0.064, 1.2), (0.05, 1.26), (0, 1.28)], 9, colour("#d6c3a2")); g.p[:, [0, 2]] *= (1 + 0.06 * vnoise(g.p * (5, 1.3, 5) + s * 9, 3))[:, None]; t.add(g.at(x, 0, 0), "bark", along=(0, 1, 0)); rope_ring(t, x, 0.95, 0, 0.066, 4, 0.016); rope_ring(t, x, 0.02, 0, 0.074, 3, 0.018)
        t.tube(smoothline([(x + s * 0.06, 0.93, 0.05), (x + s * 0.10, 0.7, 0.07), (x + s * 0.085, 0.42, 0.05), (x + s * 0.10, 0.28, 0.06)], 4), 0.014, "rope", "#d8c49a", 5); t.box(x - 0.065, x + 0.065, -0.8, 1.25, -0.065, 0.065)
    t.stick((-0.6, -0.05, 0), (0.6, -0.05, 0), 0.12, 0.09, "timber", "#cdb78f", 0.012)


@thing("bridge_3")
def bridge_3(t):
    h = t.h; t.foot = 0; n = 15; gone = 9
    for s in (-1, 1):
        for y, x, r in ((-0.045, 0.42, 0.018), (0.95, 0.54, 0.02)):   # the ropes under it and the ones for the hands
            P = np.array([(s * (x + (0.012 * math.sin(z * 2.1) if y > 0 else 0)), y - (0.035 * (1 - (z / 1.5) ** 2) if y > 0 else 0), z) for z in np.linspace(-1.5, 1.5, 13)]); t.tube(P, r, "rope", "#dcc79c", 6, cap=False, turns=0.8)
        for i in range(6):            # what ties them together
            z = -1.25 + 0.5 * i; a = V(s * 0.545, 0.94 - 0.03 * (1 - (z / 1.5) ** 2), z); b = V(s * 0.435, -0.03, z + 0.03 * h.g()); t.tube(np.array([a, (a + b) / 2 + V(s * 0.012, 0, 0.01), b]), 0.0085, "rope", "#d3bd90", 5); t.add(torus(0.026, 0.008, colour("#c9b285"), n=9, k=4, at=a, M=RX(math.pi / 2)), "rope")
    for i in range(n):
        z = -1.4 + 0.2 * i; d = 0.004 * h.g(); w = 0.165 + 0.012 * h.g(); a = 0.018 * h.g(); newer = i == gone
        t.stick((-0.52 + 0.012 * h.g(), -0.018 + d, z - a), (0.52 + 0.012 * h.g(), -0.018 - d, z + a), w, 0.036, "planks", "#d9b98a" if newer else "#cfc0a5", 0.007, tone=0.10); t.nails([(s * 0.42, 0.0008 + (-d if s > 0 else d), z + q) for s in (-1, 1) for q in (-0.04, 0.04)], (0, 1, 0), 0.007)
    t.box(-0.52, 0.52, -0.036, 0.0, -1.5, 1.5); [t.box(s * 0.545 - 0.03, s * 0.545 + 0.03, 0.88, 0.95, -1.5, 1.5, "cloth") for s in (-1, 1)]


@thing("platform_3")
def platform_3(t):
    t.foot = 0; h = t.h
    for i in range(16):
        x = -1.4 + 0.1866 * i; e = 0.03 * h.g(); t.stick((x, -0.02, -1.5 + e), (x, -0.02 + 0.002 * h.g(), 1.5 + 0.03 * h.g()), 0.178, 0.04, "planks", "#d4c4a6" if i != 5 else "#dcb98a", 0.007, tone=0.09); t.nails([(x + q, 0.0008, z) for z in (-1.1, 0.0, 1.1) for q in (-0.05, 0.05)], (0, 1, 0), 0.007)
    for z in (-1.1, 0.0, 1.1):
        t.rod((-1.55, -0.12, z), (1.55, -0.12, z), 0.08, "bark", "#d6c3a2", 9)
    for x in (-1.0, 1.0):
        t.rod((x, -0.27, -1.45), (x, -0.27, 1.45), 0.085, "bark", "#d6c3a2", 9)
        for z in (-1.1, 1.1):
            for q in (-1, 1):
                t.tube(np.array([(x - 0.09, -0.12 + 0.0, z - q * 0.09), (x, -0.03 - 0.02, z), (x + 0.09, -0.27, z + q * 0.09), (x, -0.365, z), (x - 0.09, -0.2, z - q * 0.09)]), 0.014, "rope", "#d8c49a", 5)
    t.box(-1.49, 1.49, -0.36, 0.0, -1.5, 1.5)


@thing("plank_path_3")
def plank_path_3(t):
    h = t.h; t.foot = 0.05
    for z in (-1.3, -0.45, 0.42, 1.3):
        t.stick((-0.6, 0.028, z), (0.6, 0.028, z + 0.02 * h.g()), 0.10, 0.056, "timber", "#b5a184", 0.01)
    for i in range(5):
        x = -0.44 + 0.22 * i; a = 1.5 - (0.35 if i == 3 else 0.02 * abs(h.g())); t.stick((x + 0.006 * h.g(), 0.073, -1.5 + 0.03 * h.u()), (x + 0.006 * h.g(), 0.073 + 0.003 * h.g(), a), 0.205, 0.034, "planks", "#d2c3a8", 0.007, tone=0.1); t.nails([(x + q, 0.0908, z) for z in (-1.3, -0.45, 0.42) for q in (-0.05, 0.05)], (0, 1, 0), 0.007)
    t.box(-0.55, 0.55, 0, 0.09, -1.5, 1.5)


def arrow(t, a, b, y, w=0.17, th=0.026, col=CREAM, paint=True):
    """A board cut to a point, from a to b (x, z)."""
    a, b = V(a[0], y, a[1]), V(b[0], y, b[1]); d = unit(b - a); L = np.linalg.norm(b - a); up = UP; n = np.cross(d, up); M = np.stack([d, up, n], 1); o = [(0, -w / 2), (L - 0.09, -w / 2), (L, 0), (L - 0.09, w / 2), (0, w / 2), (0.035, 0.0)]; g = extrude(o, th, M, a - n * th / 2, t.h.tone(colour(col), 0.05), 0.005); t.add(g, "painted" if paint else "timber", along=d); return M, L


@thing("signpost")
def signpost(t):
    t.stick((0, -0.5, 0), (0, 2.3, 0), 0.10, 0.10, "timber", "#cdb490", 0.012, "#e6d3ad", up=(0, 0, 1)); t.add(lathe([(0.085, 2.28), (0.09, 2.30), (0, 2.40)], 4, colour(CORAL), crease=10).xf(RY(math.pi / 4)), "painted")
    for a, b, y, c in (((-0.12, 0.066), (0.66, 0.066), 2.10, CREAM), ((0.12, -0.066), (-0.64, -0.066), 1.88, "#f1d9a0"), ((0.066, -0.10), (0.066, 0.62), 1.66, "#cfe0dc")):
        arrow(t, a, b, y, col=c); q = V(a[0] + 0.12 * np.sign(b[0] - a[0]) if abs(b[0] - a[0]) > 0.2 else a[0], y, a[1] + 0.10 if abs(b[1] - a[1]) > 0.2 else a[1])
        n = (0, 0, np.sign(a[1])) if abs(b[0] - a[0]) > 0.2 else (1, 0, 0); t.nails([q * (1, 1, 1) + np.array(n) * 0.014 + V(0, s * 0.045, 0) for s in (-1, 1)], n, 0.008)
    h = t.h
    for i in range(5):                # stones round its foot
        a = i * 1.3 + 0.3; s = V(h.u(0.09, 0.13), h.u(0.06, 0.09), h.u(0.08, 0.12)); g = ball(1.0, h.tone(colour(STONE), 0.12), sides=8, rings=5); g.p *= (1 + 0.16 * vnoise(g.p * 1.8 + i * 5, 3))[:, None]; g.p *= s; t.add(g.at(math.cos(a) * 0.16, s[1] * 0.5, math.sin(a) * 0.16), "concrete")
    t.box(-0.05, 0.05, 0, 2.35, -0.05, 0.05)


def pebble(h, s, col, i=0, rough=0.16, sides=10, rings=6, flat=0.0):
    g = ball(1.0, h.tone(colour(col), 0.10), sides=sides, rings=rings); g.p *= (1 + rough * vnoise(g.p * 1.7 + i * 5.3 + 1.1, 3))[:, None]
    if flat:
        g.p[:, 1] = np.clip(g.p[:, 1], -flat, flat)
    g.p *= np.asarray(s, float); g.n = unit(g.n / np.asarray(s, float)); return g


@thing("cairn")
def cairn(t):
    h = t.h; y = 0.0; k = 0
    for lay, (r, n, s) in enumerate(((0.33, 7, 0.19), (0.25, 6, 0.17), (0.17, 5, 0.15), (0.09, 3, 0.135), (0.0, 1, 0.14), (0.0, 1, 0.115), (0.0, 1, 0.09), (0.0, 1, 0.06))):
        hh = s * 0.62
        for i in range(n):
            a = TAU * i / n + lay * 0.7 + h.g(0.08); q = V(s * h.u(0.9, 1.1), hh * h.u(0.9, 1.05), s * h.u(0.75, 0.95)); g = pebble(h, q, h.pick(["#efe4d0", "#e2d8c6", "#d3cabc"]) if lay < 5 else "#fff8ea", k, flat=0.82, sides=7, rings=4); g.xf(RY(-a + h.g(0.2)) @ RZ(h.g(0.07)), (math.cos(a) * r, y + hh * 0.86, math.sin(a) * r)); t.add(g, "concrete"); k += 1
        if lay in (0, 1, 2):          # what is inside, dark
            t.add(lathe([(r * 0.95, y), (r * 0.9, y + hh * 1.5), (0, y + hh * 1.5)], 8, colour("#4d463c")), "rock", raw=True)
        y += hh * 1.62
    t.hull([(math.cos(a) * r, yy, math.sin(a) * r) for r, yy in ((0.46, 0), (0.24, 0.6)) for a in np.arange(8) / 8 * TAU], "stone"); t.drum(0.12, 0.6, 1.05, "stone", sides=6, r2=0.05)


@thing("trunk_fallen")
def trunk_fallen(t):
    h = t.h; n = 22; m = 12; xs = np.linspace(-2.15, 2.15, n); R = np.interp(xs, [-2.15, -1.7, 0, 2.15], [0.37, 0.31, 0.285, 0.23]); C = np.stack([xs, R - 0.03 + 0.015 * np.sin(xs * 2), 0.05 * np.sin(xs * 1.3)], 1); a = np.arange(m + 1) / m * TAU; P = np.zeros((n, m + 1, 3))
    for i in range(n):
        r = R[i] * (1 + 0.05 * np.sin(a * 5 + xs[i]) + 0.05 * vnoise(np.stack([np.cos(a) * 2, np.sin(a) * 2, np.full_like(a, xs[i] * 1.6)], 1), 3)); r[-1] = r[0]; P[i] = C[i] + np.stack([a * 0, np.sin(a) * r, np.cos(a) * r], 1)
    g = sheet(P, colour("#d6c8b2")); n_ = unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0))).reshape(-1, 3); g.n = n_ if (n_ * (g.p - np.repeat(C, m + 1, 0))).sum() > 0 else -n_; g.wind_up(); t.foot = 0.12; t.add(g, "bark", along=(1, 0, 0), both=False)
    for e, s in ((0, -1), (-1, 1)):    # its ends, rings in the wood
        L = P[e, :-1]; g = Geo(np.concatenate([[C[e]], L]), [(0, 1 + i, 1 + (i + 1) % m) for i in range(m)], (s, 0, 0), np.concatenate([[colour("#b98f5f")], np.repeat(colour("#e0c394")[None], m, 0)]), whole=False); g.wind_up(); t.add(g, "timber", raw=True)
    # moss along its back
    q = P[2:-2, 1:6].copy(); mid = C[2:-2][:, None]; k = 1.02 + 0.03 * np.sin(np.arange(q.shape[0]) * 1.7)[:, None, None]; k = np.repeat(k, q.shape[1], 1); k[:, 0] = k[:, -1] = 0.97; q = mid + (q - mid) * k; g = sheet(q, colour("#8fae55")); nn = unit(q - mid).reshape(-1, 3); g.n = nn; g.wind_up(); g.c *= (0.8 + 0.4 * (0.5 + 0.5 * vnoise(g.p * 6, 4)))[:, None]; t.add(g, "grass", raw=True)
    for x, z, L, r, tilt in ((0.75, 0.12, 0.5, 0.075, 0.5), (-0.6, -0.2, 0.28, 0.06, -0.8)):   # broken branches
        o = V(x, 0.42, z); d = unit(V(0.35, 0.8, tilt)); t.rod(o, o + d * L, r, "bark", "#d6c8b2", 8, r * 0.72); e = o + d * L; [t.add(blade(e - d * 0.02 + V(h.g(0.03), 0, h.g(0.03)), d + V(h.g(0.2), 0, h.g(0.2)), h.u(0.06, 0.16), 0.04, "#e0c394", 0, 0.4, 1, shape=(1.0, 0.0)), "timber", raw=True, both=True) for _ in range(5)]
    for x, z in ((-1.2, 0.27), (-1.05, 0.29), (-0.2, 0.28), (1.4, 0.2)):   # shelf mushrooms
        y = 0.30 + 0.05 * h.g(); t.add(lathe([(0, 0.0), (0.05, 0.004), (0.075, 0.016), (0.07, 0.024), (0.03, 0.034), (0, 0.034)], 10, colour("#e8c08a"), squash=(1, 0.8)).at(x, y, z + 0.03), "plaster")
    t.hull([(x, y + 0.0, z) for x, r in ((-2.15, 0.33), (2.15, 0.22)) for y, z in [(r + math.sin(q) * r, math.cos(q) * r) for q in np.arange(6) / 6 * TAU + 0.52]], "wood")


def ashlar(t, a, b, c, corner=None, tilt=0.0, sink=0.0, yaw=0.0, col="#d8cdb8"):
    """A squared stone that has lain about for a few hundred years: worn edges, a hollow or two, lichen."""
    k = np.linspace(-1, 1, 9); H = V(a, b, c) / 2; out = []
    for ax in range(3):
        for s in (-1, 1):
            U, W = np.meshgrid(k, k, indexing="ij"); P = np.zeros((9, 9, 3)); P[..., ax] = s; P[..., (ax + 1) % 3] = U; P[..., (ax + 2) % 3] = W; out.append(P if s > 0 else P[:, ::-1])
    parts = []; seed = t.k * 3.1
    for P in out:
        p = P * H; e = 0.045; i = np.clip(p, -(H - e), H - e); d = p - i; L = np.linalg.norm(d, axis=-1, keepdims=True); p = i + np.where(L > 1e-9, d / np.maximum(L, 1e-9), 0) * np.max(np.abs(d), axis=-1, keepdims=True); q = p.reshape(-1, 3); dirn = unit(q / H); q = q + dirn * (0.018 * vnoise(q * 3.3 + seed, 3) + 0.008 * vnoise(q * 11 + seed, 4))[:, None]
        if corner is not None:        # broken off along a plane
            n = unit(np.asarray(corner[:3], float)); far = q @ n - corner[3]; far = far + 0.02 * vnoise(q * 7 + seed, 5); q = q - n * np.maximum(far, 0)[:, None]
        parts.append((q, P))
    g = []
    for q, P in parts:
        w = sheet(q.reshape(9, 9, 3), colour(col)); g.append(w)
    g = join(g); f = np.cross(g.p[g.t[:, 1]] - g.p[g.t[:, 0]], g.p[g.t[:, 2]] - g.p[g.t[:, 0]]); bad = (f * g.p[g.t].mean(1)).sum(1) < 0; g.t[bad] = g.t[bad][:, ::-1]; f[bad] *= -1; key = np.round(g.p, 4); _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel(); N = np.zeros((inv.max() + 1, 3)); [np.add.at(N, inv[g.t[:, i]], f) for i in range(3)]; g.n = unit(N[inv]); M = RY(yaw) @ RZ(tilt)
    g.xf(M, (0, b / 2 - sink, 0)); k_ = (g.n[:, 1] > 0.3) * smooth(0.05, 0.5, vnoise(g.p * 6 + seed, 4)); g.c = mix(g.c, colour("#b9b56a"), (k_ * 0.55)[:, None]); k2 = smooth(0.15, 0.55, vnoise(g.p * 9 + seed * 2, 5)) * 0.5; g.c = mix(g.c, colour("#efe9dc"), k2[:, None]); t.foot = 0.22; t.add(g, "concrete")
    B = kit.slab(-a / 2, a / 2, -b / 2, b / 2, -c / 2, c / 2); p = B.p
    if corner is not None:
        n = unit(np.asarray(corner[:3], float)); Q = [q for q in np.unique(np.round(p, 5), axis=0) if q @ n <= corner[3]]; C8 = np.unique(np.round(p, 5), axis=0)
        for i in range(8):
            for j in range(i + 1, 8):
                if (np.abs(C8[i] - C8[j]) > 1e-6).sum() == 1:
                    u, v = C8[i] @ n - corner[3], C8[j] @ n - corner[3]
                    if u * v < 0:
                        Q.append(C8[i] + (C8[j] - C8[i]) * (u / (u - v)))
        p = np.array(Q)
    t.hull(np.asarray(p) @ M.T + V(0, b / 2 - sink, 0), "stone")


@thing("ruin_block_a")
def ruin_block_a(t):
    ashlar(t, 0.95, 0.5, 0.62)


@thing("ruin_block_b")
def ruin_block_b(t):
    ashlar(t, 1.35, 0.62, 0.72, corner=(1.0, 0.9, 0.5, 0.66))


@thing("ruin_block_c")
def ruin_block_c(t):
    ashlar(t, 0.8, 0.55, 0.6, tilt=0.2, sink=0.1, corner=(-0.8, 1.0, -0.7, 0.50))


def fluted(t, R, H, n=20, M=None, at=(0, 0, 0), chip=0.0, col="#d8cdb8"):
    k = 4; m = n * k; a = np.arange(m) / m * TAU; r = R * (1 - 0.045 * np.abs(np.sin(a * n / 2)) ** 0.7); ys = np.array([0.0, 0.03, 0.12, 0.35, 0.6, 0.85, 0.97, 1.0]) * H; pad = np.array([0.95, 0.985, 1, 1, 1, 1, 0.985, 0.95]); L = []
    for y, q in zip(ys, pad):
        p = np.stack([np.cos(a) * r * q, np.full(m, y), np.sin(a) * r * q], 1); w = vnoise(p * 3.0 + t.k * 2.3, 4); p[:, [0, 2]] *= (1 - 0.05 * np.maximum(0, w - 0.1) - chip * smooth(0.25, 0.6, vnoise(p * 2.2 + t.k, 7)))[:, None]; L.append(p[::-1])
    g = loft(L, colour(col), True, 55, (True, True)); k2 = smooth(0.1, 0.5, vnoise(g.p * 7 + 4, 5)) * 0.5; g.c = mix(g.c, colour("#efe9dc"), k2[:, None])
    if M is not None:
        g.xf(M, at)
    k_ = (g.n[:, 1] > 0.3) * smooth(0.0, 0.5, vnoise(g.p * 6, 4)); g.c = mix(g.c, colour("#b9b56a"), (k_ * 0.5)[:, None]); t.foot = 0.22; t.add(g, "concrete")


@thing("ruin_drum_a")
def ruin_drum_a(t):
    fluted(t, 0.47, 0.70, chip=0.1); t.add(lathe([(0, 0.7015), (0.05, 0.7015)], 8, colour("#6b6355")), "plaster", raw=True); t.drum(0.46, 0, 0.7, "stone", sides=8)


@thing("ruin_drum_b")
def ruin_drum_b(t):
    M = RY(0.0) @ RX(math.pi / 2); fluted(t, 0.45, 1.04, M=M, at=(0, 0.41, -0.52), chip=0.12); a = (np.arange(8) + 0.5) / 8 * TAU; t.hull([(math.cos(q) * 0.46, 0.41 + math.sin(q) * 0.46, z) for q in a for z in (-0.5, 0.5)], "stone")


@thing("ruin_drum_c")
def ruin_drum_c(t):
    h = t.h; t.foot = 0.2; c = "#dcd2be"; g = lathe([(0, 0), (0.36, 0), (0.37, 0.03), (0.34, 0.05), (0.36, 0.2), (0.42, 0.34), (0.44, 0.40), (0, 0.40)], 24, colour(c)); t.add(g, "concrete")
    for row_, (n, y0, r0, L, w) in enumerate(((10, 0.05, 0.345, 0.20, 0.2), (10, 0.12, 0.35, 0.30, 0.2))):
        for i in range(n):            # leaves that curl over at the top
            a = TAU * (i + 0.5 * row_) / n; d = V(math.cos(a), 0, math.sin(a)); s = V(-math.sin(a), 0, math.cos(a)); prof = [(0, 0.004, 0.5), (0.45, 0.02, 0.62), (0.8, 0.06, 0.52), (0.98, 0.12, 0.34), (0.94, 0.15, 0.18)]; P = np.array([[d * (r0 + o + 0.10 * k * L / 0.3 - 0.018 * abs(e)) + UP * (y0 + k * L) + s * e * w * q for e in (-1, -0.5, 0, 0.5, 1)] for k, o, q in prof]); g = sheet(P, colour(c)); g.n = np.where(((g.n * np.repeat(d[None], len(g.n), 0)).sum(1) < 0)[:, None], -g.n, g.n); g.wind_up(); t.add(g, "concrete", both=True, turn=False)
    e = 0.52; o = [(-e, -e), (0.2, -e), (0.38, -0.42), (e, -0.2), (e, e), (-e, e)]; t.add(extrude(o, 0.14, RX(-math.pi / 2), (0, 0.42, 0), colour(c), 0.02), "concrete"); t.hull([(x, y, -z) for x, z in o for y in (0.42, 0.56)], "stone"); t.drum(0.4, 0, 0.42, "stone", sides=8)


@thing("stone_lantern")
def stone_lantern(t):
    c = "#cdc3b0"; k = 6; t.foot = 0.3; L = lambda prof, s=6: t.add(lathe(prof, s, colour(c), crease=25), "concrete")
    L([(0, -0.1), (0.27, -0.1), (0.27, 0.06), (0.24, 0.10), (0.15, 0.13), (0, 0.13)]); L([(0.10, 0.12), (0.095, 0.2), (0.085, 0.45), (0.105, 0.52), (0.105, 0.56), (0.085, 0.60), (0.09, 0.72), (0, 0.72)], 12); L([(0, 0.70), (0.10, 0.70), (0.2, 0.78), (0.215, 0.80), (0.215, 0.835), (0, 0.835)])
    for i in range(k):                # a house for the light: six posts
        a = TAU * i / k; p = V(math.sin(a) * 0.15, 0, math.cos(a) * 0.15); t.stick(p + V(0, 0.83, 0), p + V(0, 1.055, 0), 0.055, 0.045, "concrete", c, 0.008, up=(math.sin(a), 0, math.cos(a)), tone=0)
    t.add(lathe([(0.115, 0.835), (0.118, 1.05)], 6, colour("#ffe2a6"), crease=10), "plaster", raw=True, glow=1.0); L([(0.13, 1.045), (0.30, 1.05), (0.315, 1.075), (0.25, 1.11), (0.13, 1.18), (0.07, 1.23), (0, 1.235)])
    for i in range(k):
        a = TAU * i / k; d = V(math.sin(a), 0, math.cos(a)); t.add(ball(0.035, colour(c), sides=7, rings=5, at=d * 0.30 + V(0, 1.085, 0)), "concrete")
    t.add(lathe([(0.03, 1.225), (0.06, 1.24), (0.065, 1.27), (0.04, 1.31), (0, 1.36)], 10, colour(c)), "concrete"); g = lathe([(0.273, -0.02), (0.273, 0.05), (0.243, 0.105), (0.16, 0.135)], 6, colour("#8fae55")); t.add(fine(g, 0.1), "moss"); t.light(0, 0.95, 0); t.drum(0.25, 0, 0.12, "stone", sides=6); t.drum(0.1, 0.12, 0.72, "stone", sides=6); t.drum(0.2, 0.72, 1.06, "stone", sides=6); t.drum(0.3, 1.06, 1.12, "stone", sides=6, r2=0.24)


@thing("tent")
def tent(t):
    H, a, L = 1.4, 1.02, 1.15; c = "#f3ead2"; t.foot = 0.1; n = 10
    def side(s):                      # one slope, taut between ridge and pegs
        def f(u, v):
            z = -L + 2 * L * u; y = H * (1 - v) + 0.03 * v; x = s * a * v; q = math.sin(math.pi * v) * (0.05 + 0.03 * math.cos(u * TAU * 2)); return (x - s * q, y - q * 0.6 - 0.05 * math.sin(math.pi * u) * (1 - v), z)
        return f
    for s in (-1, 1):
        t.add(grid(side(s), n, 9, c), "cloth", both=True, sway=0.05); [t.tube([V(*side(s)(u, 0.97)), V(s * (a + 0.13), 0.02, -L + 2 * L * u)], 0.005, "rope", "#efe2c0", 4) for u in (0.02, 0.35, 0.65, 0.98)]; [t.rod((s * (a + 0.12), 0.09, -L + 2 * L * u), (s * (a + 0.16), -0.05, -L + 2 * L * u), 0.011, "timber", OAK, 5) for u in (0.02, 0.35, 0.65, 0.98)]
        t.tube([V(*side(s)(u, 1.0)) for u in np.linspace(0, 1, 8)], 0.010, "cloth", "#d9c9a0", 4)
        # the front flaps, tied back
        t.add(grid(lambda u, v: (s * (a * (1 - 0.94 * v) * (0.98 - 0.16 * u * (1 - v) ** 0.5) ), 0.03 + (H - 0.06) * v * 0.98, L + 0.02 + 0.10 * u * math.sin(math.pi * v)), 4, 8, c), "cloth", both=True, sway=0.12)
    t.add(grid(lambda u, v: ((u * 2 - 1) * a * (1 - v) * 0.99, 0.02 + (H - 0.04) * v, -L + 0.02), 8, 7, c), "cloth", both=True, sway=0.04)
    for z in (-L, L):
        t.rod((0, 0, z), (0, H + 0.12, z), 0.02, "timber", OAK, 8)
    t.rod((0, H + 0.0, -L - 0.06), (0, H + 0.0, L + 0.06), 0.014, "timber", OAK, 7); t.add(bx(-a + 0.05, a - 0.05, 0.0, 0.012, -L + 0.05, L - 0.02, "#7f8a6a", 0.003), "cloth")
    with t.at(0.0, 0.012, -0.05):     # somebody lives here
        g = _puff(-0.75, -0.12, 0.0, 0.11, -0.95, 0.85, 0.05, "#b8674a"); t.add(g, "cloth"); g = ball(1.0, colour("#f3efe2"), sides=12, rings=7); g.p = np.sign(g.p) * np.abs(g.p) ** 0.7 * (0.24, 0.06, 0.14); t.add(g.at(-0.43, 0.15, -0.75), "cloth"); t.add(grid(lambda u, v: (-0.78 + 0.70 * u, 0.12 + 0.012 * math.sin(u * 20 + v * 9), -0.35 + 1.15 * v), 10, 12, "#3f6f77"), "cloth", both=True)
    t.hull([(-a, 0, -L), (-a, 0, L), (0, H, -L), (0, H, L), (-a + 0.08, 0, -L), (-a + 0.08, 0, L)], "cloth", SMOOTH); t.hull([(a, 0, -L), (a, 0, L), (0, H, -L), (0, H, L), (a - 0.08, 0, -L), (a - 0.08, 0, L)], "cloth", SMOOTH); t.hull([(-a, 0, -L), (a, 0, -L), (0, H, -L), (-a, 0, -L + 0.05), (a, 0, -L + 0.05), (0, H, -L + 0.05)], "cloth", SMOOTH)


@thing("telescope")
def telescope(t):
    c = "#5f8f8c"; t.add(lathe([(0, -0.05), (0.2, -0.05), (0.2, 0.03), (0.17, 0.05), (0.075, 0.08), (0.06, 0.14), (0.055, 1.0), (0.075, 1.03), (0.075, 1.06), (0, 1.06)], 14, colour(c)), "metal", gloss=0.35); t.nails([(math.sin(a) * 0.17, 0.052, math.cos(a) * 0.17) for a in np.arange(6) / 6 * TAU], (0, 1, 0), 0.012, "#c9ccc9"); t.add(bx(-0.05, 0.05, 1.05, 1.13, -0.04, 0.04, c, 0.01), "metal", gloss=0.35)
    for s in (-1, 1):
        t.stick((s * 0.075, 1.10, 0), (s * 0.075, 1.30, 0.0), 0.02, 0.05, "metal", c, 0.005, tone=0)
    t.rod((-0.09, 1.28, 0), (0.09, 1.28, 0), 0.018, "metal", "#c9ccc9", 9); M = RX(0.06)
    with t.at(0, 1.33, 0.02, M=M):
        t.add(aim(lathe([(0, -0.32), (0.028, -0.32), (0.034, -0.31), (0.034, -0.26), (0.05, -0.22), (0.06, -0.2), (0.062, 0.12), (0.078, 0.16), (0.082, 0.36), (0.085, 0.365), (0.085, 0.385), (0.076, 0.39), (0.074, 0.36)], 16, colour(c)), (0, 0, 0), (0, 0, 1)), "metal", gloss=0.45); t.add(aim(lathe([(0, 0.35), (0.075, 0.35)], 16, colour("#23343f")), (0, 0, 0), (0, 0, 1)), "plaster", raw=True, gloss=1.0); [t.add(aim(torus(r, 0.006, colour(BRASS), n=18, k=5), (0, 0, z), (0, 0, z + 1)), "metal", gloss=0.8) for z, r in ((-0.19, 0.061), (0.13, 0.067), (0.375, 0.085))]; t.add(aim(lathe([(0, 0), (0.026, 0), (0.026, 0.006), (0, 0.006)], 10, colour(TAR)), (0, 0, -0.32), (0, 0, -1)), "plaster", gloss=0.6)
        t.add(bx(-0.045, 0.045, -0.13, -0.055, -0.12, 0.05, c, 0.008), "metal", gloss=0.35); t.add(bx(-0.012, 0.012, -0.115, -0.075, -0.126, -0.119, "#2a2d2e", 0.001), "metal", raw=True); t.add(bx(-0.022, 0.022, -0.12, -0.07, -0.123, -0.120, "#c9ccc9", 0.001), "metal", gloss=0.7); [t.tube(smoothline([(s * 0.05, -0.02, -0.15), (s * 0.12, -0.03, -0.17), (s * 0.15, -0.03, -0.24)], 4), 0.010, "metal", "#2a2d2e", 6) for s in (-1, 1)]
    t.add(bx(-0.075, 0.075, 0.62, 0.72, 0.054, 0.062, "#f3efe2", 0.002), "metal", raw=True); stencil(t, [((-0.05, 0.69), (0.05, 0.69)), ((-0.05, 0.668), (0.03, 0.668)), ((-0.05, 0.646), (0.045, 0.646))], (0, 0, 0.0625), np.eye(3), NAVY, 0.007); t.drum(0.07, 0, 1.4, "metal", sides=6)


@thing("telescope_tripod")
def telescope_tripod(t):
    t.dirt = 0.15; top = V(0, 1.12, 0)
    for i in range(3):
        a = TAU * i / 3 + math.pi / 6 + math.pi; f = V(math.cos(a) * 0.40, 0, math.sin(a) * 0.40); s = V(-math.sin(a), 0, math.cos(a)) * 0.022; m = top + (f - top) * 0.52
        for q in (-1, 1):
            t.stick(top + V(math.cos(a) * 0.035, 0, math.sin(a) * 0.035) + s * q, m + s * q * 0.7, 0.018, 0.026, "timber", "#b5793f", 0.004, gloss=0.6)
        t.stick(m - (f - top) * 0.10, f, 0.024, 0.024, "timber", "#b5793f", 0.004, gloss=0.6); t.stick(m - s * 1.2, m + s * 1.2, 0.04, 0.02, "metal", BRASS, 0.004, gloss=0.8, tone=0); t.rod(f, f + unit(top - f) * 0.05, 0.010, "metal", BRASS, 7, 0.016); t.tube([top + (f - top) * 0.62, V(0, 0.42, 0)], 0.003, "metal", BRASS, 4)
    t.add(lathe([(0, 1.08), (0.05, 1.08), (0.06, 1.10), (0.06, 1.14), (0.03, 1.16), (0.022, 1.22), (0, 1.22)], 14, colour(BRASS)), "metal", gloss=0.85)
    with t.at(0, 1.27, 0, M=RX(-0.42)):
        t.add(aim(lathe([(0, -0.38), (0.018, -0.38), (0.022, -0.37), (0.022, -0.33), (0.014, -0.32), (0.014, -0.27), (0.032, -0.26), (0.032, -0.08), (0.038, -0.075), (0.038, 0.30), (0.05, 0.31), (0.05, 0.42), (0.052, 0.425), (0.052, 0.435), (0.046, 0.435), (0.045, 0.41)], 18, colour(BRASS)), (0, 0, 0), (0, 0, 1)), "metal", gloss=0.95); t.add(aim(lathe([(0.0388, -0.05), (0.0388, 0.24)], 18, colour("#5a2f1c")), (0, 0, 0), (0, 0, 1)), "cloth", gloss=0.3); t.add(aim(lathe([(0, 0.405), (0.046, 0.405)], 16, colour("#23343f")), (0, 0, 0), (0, 0, 1)), "plaster", raw=True, gloss=1.0); t.add(aim(lathe([(0, -0.2), (0.012, -0.2), (0.012, 0.05), (0, 0.05)], 9, colour(BRASS)), (0, 0.062, 0), (0, 0.062, 1)), "metal", gloss=0.95); [t.rod((0, 0.03, z), (0, 0.055, z), 0.005, "metal", BRASS, 6) for z in (-0.12, 0.0)]


@thing("trail_sign")
def trail_sign(t):
    c = "#c2a57c"
    for s in (-1, 1):
        t.stick((s * 0.42, -0.4, 0), (s * 0.42, 1.74, 0), 0.09, 0.09, "timber", c, 0.010, up=(0, 0, 1)); t.box(s * 0.42 - 0.045, s * 0.42 + 0.045, 0, 1.74, -0.045, 0.045)
    for i in range(4):
        t.stick((-0.38, 0.86 + 0.19 * i, 0.0), (0.38, 0.86 + 0.19 * i, 0.0), 0.185, 0.03, "timber", "#d3b88c", 0.004, up=(0, 0, 1))
    for s in (-1, 1):                 # a little roof of shingles
        for k in range(2):
            for i in range(6):
                x = -0.42 + 0.168 * i; z0, y0 = s * 0.015, 1.90; d = V(0, -0.52, s * 0.85); d = unit(d); a = V(x, y0, z0) + d * (0.12 * k - 0.0) + V(0, 0.012 * (1 - k), 0); t.stick(a, a + d * 0.15, 0.16, 0.014, "timber", t.h.tone(colour("#a08a6c"), 0.12), 0.003, up=(0, 1, 0))
    t.stick((-0.5, 1.905, 0), (0.5, 1.905, 0), 0.05, 0.03, "timber", c, 0.006)
    # the map: what the island looked like before the sea took the corner
    a, b = 0.33, 0.33; L = lambda *q: [colour(v) for v in q]; sea, land, hill, path_, sand = L("#9cc6c4", "#c9c98a", "#a8a86a", "#c2452f", "#efe0b4")
    z = [0.0166 + 0.0007 * i for i in range(6)]; w = np.arange(44) / 44 * TAU; shore = lambda k: (k - 0.12 * np.sin(w * 3 + 0.6) - 0.06 * np.sin(w * 7)) / np.sqrt(np.cos(w) ** 2 + 1.3225 * np.sin(w) ** 2); flat = lambda x, y, zz, c: t.add(plate([(u * a, 1.15 + v * b, zz) for u, v in zip(x, y)], (0, 0, 1), c), "plaster", raw=True)
    flat([-1, 1, 1, -1], [-1, -1, 1, 1], z[0], sea); [flat(shore(k) * np.cos(w), shore(k) * np.sin(w), zz, c) for k, zz, c in ((0.86, z[1], sea * 1.18), (0.78, z[2], sand), (0.70, z[3], land))]; [flat(0.1 + r * np.cos(w[::2]), 0.12 + r * np.sin(w[::2]), zz, c) for r, zz, c in ((0.30, z[4], hill), (0.15, z[5], hill * 0.72))]
    y_ = lambda x: 0.35 * math.sin(x * 4 + 0.5) - 0.1; g = []
    for x in np.arange(-0.60, 0.56, 0.085):      # the way up, in dashes
        p, q = V(x, y_(x), 0), V(x + 0.05, y_(x + 0.05), 0); d = unit(q - p); n = V(-d[1], d[0], 0) * 0.022; g.append(Geo([((u + s * n) * (a, b, 1) + (0, 1.15, z[5] + 0.0006)) for u, s in ((p, -1), (q, -1), (q, 1), (p, 1))], [(0, 1, 2), (0, 2, 3)], (0, 0, 1), path_))
    t.add(join(g), "plaster", raw=True); [t.stick(p, q, 0.022, 0.014, "timber", "#8a6a45", 0.003, up=(0, 0, 1)) for p, q in (((-0.34, 1.485, 0.022), (0.34, 1.485, 0.022)), ((-0.34, 0.815, 0.022), (0.34, 0.815, 0.022)), ((-0.335, 0.82, 0.022), (-0.335, 1.48, 0.022)), ((0.335, 0.82, 0.022), (0.335, 1.48, 0.022)))]; t.nails([(-0.12, 1.06, 0.018)], r=0.014, col=RED); t.box(-0.42, 0.42, 0.75, 1.9, -0.05, 0.05)


@thing("guard_rail_4")
def guard_rail_4(t):
    c = "#e2ddd0"; prof = [(0.0, 0.40), (0.05, 0.44), (0.05, 0.50), (0.0, 0.54), (-0.008, 0.58), (0.0, 0.62), (0.05, 0.66), (0.05, 0.72), (0.0, 0.76)]
    P = np.array([[(x, y + 0.004 * math.sin(x * 3), z + 0.03 - 0.028 * math.exp(-((x + 0.7) / 0.35) ** 2) * (1 if y < 0.6 else 0.5)) for z, y in prof] for x in np.linspace(-2, 2, 22)]); g = sheet(P, colour(c)); g.n = np.where((g.n[:, 2] < 0)[:, None], -g.n, g.n); g.wind_up(); t.dirt = 0.25; t.foot = 0.6; t.add(g, "metal", both=True, longest=2); t.foot = 0.3; t.dirt = 0.45
    for x in (-1.0, 1.0):
        t.stick((x, -0.5, -0.035), (x, 0.74, -0.035), 0.10, 0.09, "timber", "#a8977e", 0.008, up=(0, 0, 1)); t.nails([(x, y, 0.045) for y in (0.51, 0.65)], r=0.013, col="#8f9391"); t.box(x - 0.05, x + 0.05, 0, 0.74, -0.08, 0.01)
    for i in range(3):
        t.add(bx(-1.9 + 1.33 * i, -1.84 + 1.33 * i, 0.60, 0.635, 0.032, 0.04, "#e8902f", 0.003), "plaster", raw=True, gloss=0.8)
    t.box(-2, 2, 0.4, 0.755, -0.0, 0.08, "metal")


@thing("reflector_post")
def reflector_post(t):
    o = [(-0.03, 0.045), (0.03, 0.045), (0.06, -0.045), (-0.06, -0.045)]; L = lambda y0, y1, c, top=False: t.add(loft([[(x, y, z) for x, z in o] for y in (y0, y1)][::1] if not top else [[(x, y0, z) for x, z in o], [(x, y1 + (-0.045 - z) * 0.45, z) for x, z in o]], c, True, 25, (False, top)), "metal", gloss=0.25)
    L(-0.3, 0.72, "#f4f0e6"); L(0.72, 0.90, "#22272a"); L(0.90, 1.05, "#f4f0e6", True); t.add(bx(-0.022, 0.022, 0.76, 0.86, 0.044, 0.05, "#ffb04a", 0.003), "plaster", raw=True, glow=0.35, gloss=1.0); [t.add(aim(lathe([(0, 0), (0.02, 0), (0.018, 0.005), (0, 0.006)], 10, colour("#f7f3e2")), (0, y, -0.045), (0, y, -1)), "plaster", raw=True, glow=0.35, gloss=1.0) for y in (0.78, 0.84)]; t.box(-0.05, 0.05, 0, 1.02, -0.045, 0.045, "metal")


@thing("km_stone")
def km_stone(t):
    prof = lambda s: [(-0.17 * s, -0.15), (0.17 * s, -0.15), (0.17 * s, 0.60)] + [(0.17 * s * math.cos(q), 0.60 + 0.19 * s * math.sin(q)) for q in np.linspace(0, math.pi, 12)][1:-1] + [(-0.17 * s, 0.60)]; g = extrude(prof(1.0), 0.22, None, (0, 0, -0.11), colour("#f1ece0"), 0.022); g = fine(g, 0.12); t.add(g, "concrete"); O = [(x * 1.004, y) for x, y in prof(1.0) if y > 0.55]; t.add(extrude([(0.171, 0.56)] + [(x * 1.006, y + (0.001 if y > 0.6 else 0)) for x, y in prof(1.0)[2:-1]] + [(-0.171, 0.60), (-0.171, 0.56)], 0.222, None, (0, 0, -0.111), colour("#b8402f"), 0.022), "concrete"); stencil(t, [((-0.035, 0.45), (0.0, 0.48)), ((0.0, 0.48), (0.0, 0.33)), ((-0.04, 0.33), (0.04, 0.33))], (0, 0, 0.1105), np.eye(3), "#23262a", 0.018); stencil(t, [((-0.08, 0.22), (0.08, 0.22))], (0, 0, 0.1105), np.eye(3), "#23262a", 0.012); t.box(-0.17, 0.17, 0, 0.76, -0.11, 0.11, "stone")


def sign_pole(t, H, lean=0.0):
    t.rod((0, -0.4, 0), (0, H, 0), 0.028, "metal", "#a9adab", 10); t.add(lathe([(0.029, H - 0.005), (0.031, H), (0.02, H + 0.012), (0, H + 0.014)], 10, colour("#4a4d4e")), "metal"); t.drum(0.035, 0, H, "metal", sides=5)


def tin_sign(t, outline, y, z, col, edge, ew=0.022, back="#a9adab"):
    t.add(extrude(outline, 0.006, None, (0, y, z), colour(edge), 0.0015), "metal", gloss=0.35); q = np.asarray(outline, float); c = q.mean(0); r = np.linalg.norm(q - c, axis=1, keepdims=True); t.add(plate([(x, y + v, z + 0.0066) for x, v in c + (q - c) * (1 - ew / r)], (0, 0, 1), col), "metal", raw=False, gloss=0.35); t.add(plate([(x, y + v, z - 0.0005) for x, v in q], (0, 0, -1), back), "metal")
    for s in (-1, 1):
        t.stick((-0.05, y + s * 0.14, z - 0.012), (0.05, y + s * 0.14, z - 0.012), 0.03, 0.022, "metal", "#8f9391", 0.003, tone=0, up=(0, 0, 1))


def rounded(a, b, r, n=4):
    out = []
    for cx, cy, a0 in ((a - r, -b + r, -math.pi / 2), (a - r, b - r, 0), (-a + r, b - r, math.pi / 2), (-a + r, -b + r, math.pi)):
        out += [(cx + r * math.cos(q), cy + r * math.sin(q)) for q in np.linspace(a0, a0 + math.pi / 2, n)]
    return out


@thing("road_sign_bend")
def road_sign_bend(t):
    sign_pole(t, 2.36); o = [(x * 0.7071 - y * 0.7071, x * 0.7071 + y * 0.7071) for x, y in rounded(0.262, 0.262, 0.05)]; tin_sign(t, o, 2.0, 0.036, "#efb53a", "#2a2723", 0.03); P = smoothline([(0.06, -0.2), (0.06, -0.08), (-0.02, 0.0), (-0.07, 0.06), (-0.07, 0.12)], 5); w = [((P[i][0], P[i][1]), (P[i + 1][0], P[i + 1][1])) for i in range(len(P) - 1)]; stencil(t, w, (0, 2.0, 0.0426), np.eye(3), "#23201c", 0.045); t.add(plate([(-0.135, 2.115, 0.0442), (-0.005, 2.115, 0.0442), (-0.07, 2.20, 0.0442)], (0, 0, 1), "#23201c"), "plaster", raw=True)


@thing("road_sign_wave")
def road_sign_wave(t):
    sign_pole(t, 2.28); o = rounded(0.32, 0.32, 0.05); tin_sign(t, o, 1.94, 0.036, "#2f6fa8", "#f4f0e6", 0.022)
    # a wave with its lip thrown over, and the lines of the sea under it
    Q = smoothline([(-0.24, -0.06), (-0.14, -0.03), (-0.06, 0.06), (0.02, 0.17), (0.12, 0.20), (0.19, 0.14), (0.18, 0.06)], 5); P = [tuple(q) for q in Q] + [tuple(q) for q in smoothline([(0.18, 0.06), (0.13, 0.115), (0.07, 0.09), (0.05, 0.01), (0.10, -0.06), (0.24, -0.08)], 5)[1:]] + [(0.24, -0.11), (-0.24, -0.11)]; t.add(plate([(x, 1.94 + y, 0.0432) for x, y in P], (0, 0, 1), "#f7f3e8"), "plaster", raw=True)
    for k in (0, 1):
        w = [((-0.23 + 0.0575 * i, -0.155 - 0.06 * k + 0.012 * math.sin(i * 1.57 + k)), (-0.23 + 0.0575 * (i + 1), -0.155 - 0.06 * k + 0.012 * math.sin((i + 1) * 1.57 + k))) for i in range(8)]; stencil(t, w, (0, 1.94, 0.0418), np.eye(3), "#f7f3e8", 0.02)


@thing("bus_stop")
def bus_stop(t):
    sign_pole(t, 2.55); a = np.arange(24) / 24 * TAU; o = [(math.cos(q) * 0.22, math.sin(q) * 0.22) for q in a]; tin_sign(t, o, 2.34, 0.036, "#eeb440", "#2a2723", 0.02); n = "#23262a"; stencil(t, [((-0.1, 0.04), (0.1, 0.04)), ((-0.1, -0.05), (0.1, -0.05)), ((-0.1, 0.045), (-0.1, -0.055)), ((0.1, 0.045), (0.1, -0.055)), ((-0.1, 0.0), (0.1, 0.0)), ((-0.035, 0.04), (-0.035, 0.0)), ((0.035, 0.04), (0.035, 0.0)), ((-0.075, -0.075), (-0.045, -0.075)), ((0.045, -0.075), (0.075, -0.075))], (0, 2.34, 0.0426), np.eye(3), n, 0.018)
    t.add(bx(-0.16, 0.16, 1.25, 1.68, 0.03, 0.045, "#3a5a6b", 0.004), "metal", gloss=0.3); t.add(bx(-0.14, 0.14, 1.27, 1.66, 0.045, 0.0465, PAPER, 0.0005), "plaster", raw=True)
    for i in range(9):                # the times, crossed out one after the other
        y = 1.615 - 0.036 * i; stencil(t, [((-0.115, y), (-0.06, y)), ((-0.04, y), (0.02, y)), ((0.04, y), (0.10 - 0.02 * (i % 3), y))], (0, 0, 0.0468), np.eye(3), "#4a4a48", 0.008)
        if i in (1, 2, 4, 5, 6, 8):
            stencil(t, [((-0.12, y - 0.006), (0.115, y + 0.007))], (0, 0, 0.0472), np.eye(3), RED, 0.004)
    t.add(lathe([(0, -0.02), (0.16, -0.02), (0.165, 0.03), (0.14, 0.06), (0.05, 0.075), (0.03, 0.08)], 14, colour("#8f8a80")), "concrete")


@thing("bus_shelter")
def bus_shelter(t):
    c = "#efe7d5"; a, b = 1.4, 0.7; t.add(bx(-a, a, -0.15, 0.05, -b, b, "#b9b0a0", 0.015), "concrete"); w = "#b99d74"
    for x in (-a + 0.06, a - 0.06):
        for z in (-b + 0.06, b - 0.12):
            t.stick((x, 0.04, z), (x, 2.27 + (0.0 if z < 0 else 0.10), z), 0.10, 0.10, "painted", c, 0.008, w, up=(0, 0, 1))
        for i in range(6):            # its sides, boards up to the window
            t.stick((x, 0.17 + 0.165 * i, -b + 0.10), (x, 0.17 + 0.165 * i, b - 0.17), 0.026, 0.16, "painted", "#7fb0ac", 0.004, w)
        t.stick((x, 1.15, -b + 0.1), (x, 1.15, b - 0.17), 0.05, 0.05, "painted", c, 0.006, w)
    for i in range(13):               # the back
        x = -a + 0.165 + 0.205 * i; t.stick((x, 0.05, -b + 0.05), (x, 2.24, -b + 0.05), 0.2, 0.024, "painted", "#7fb0ac", 0.004, w, up=(0, 0, 1)) if i != 9 else t.stick((x, 0.05, -b + 0.05), (x, 2.24, -b + 0.05), 0.2, 0.024, "timber", "#dcb98a", 0.004, up=(0, 0, 1))
    for y in (0.5, 1.7):
        t.stick((-a + 0.1, y, -b + 0.085), (a - 0.1, y, -b + 0.085), 0.08, 0.04, "painted", c, 0.006, w, up=(0, 0, 1))
    for z, y in ((-b + 0.06, 2.29), (b - 0.12, 2.39)):
        t.stick((-a - 0.05, y, z), (a + 0.05, y, z), 0.09, 0.10, "painted", c, 0.008, w)
    s = math.atan2(0.10, 1.22); n = 72; P = np.array([[(-a - 0.12 + (2 * a + 0.24) * i / n, 2.45 + 0.017 * math.sin(i / n * 26 * TAU / 2) + (z - 0.0) * 0.09, z) for z in (-b - 0.12, 0.0, b + 0.14)] for i in range(n + 1)]); t.add(sheet(P, colour("#e6e0d2")), "tin", both=True, along=(0, 0, 1))
    for k in range(3):                # a seat along the back
        t.stick((-a + 0.12, 0.45, -b + 0.18 + 0.115 * k), (a - 0.12, 0.45, -b + 0.18 + 0.115 * k), 0.105, 0.028, "timber", "#cfa674", 0.006)
    for x in (-1.0, 0.0, 1.0):
        t.stick((x, 0.05, -b + 0.36), (x, 0.44, -b + 0.36), 0.06, 0.05, "painted", c, 0.006, w, up=(0, 0, 1)); t.stick((x, 0.41, -b + 0.08), (x, 0.41, -b + 0.40), 0.05, 0.05, "painted", c, 0.006, w)
    t.cut("poster_dans", (0.62, 1.42, -b + 0.112), scale=1.0, turn=0.03); t.cut("poster_radio", (0.02, 1.40, -b + 0.112), turn=-0.02)
    t.box(-a, a, -0.15, 0.05, -b, b, "stone"); t.box(-a + 0.05, a - 0.05, 0.05, 2.3, -b + 0.02, -b + 0.10); [t.box(x - 0.05, x + 0.05, 0.05, 1.18, -b + 0.05, b - 0.07) for x in (-a + 0.06, a - 0.06)]; [t.box(x - 0.05, x + 0.05, 1.18, 2.35, b - 0.17, b - 0.07) for x in (-a + 0.06, a - 0.06)]; t.box(-a + 0.1, a - 0.1, 0.05, 0.465, -b + 0.1, -b + 0.46); t.hull([(x, y + dy, z) for x in (-a - 0.12, a + 0.12) for y, z in ((2.44 - 0.09 * (b + 0.12) - 0.0, -b - 0.12), (2.46 + 0.09 * (b + 0.14), b + 0.14)) for dy in (-0.05, 0.005)], "metal")


@thing("parapet_3")
def parapet_3(t):
    h = t.h; H = 0.85; t.foot = 0.2; t.add(fine(bx(-1.5, 1.5, -0.3, H - 0.12, -0.17, 0.17, "#efe6d4", 0.02), 0.45), "stone_wall")
    for i in range(3):                # coping stones, a joint between them
        x = -1.0 + i; e = 0.004 * h.g(); t.add(fine(bx(x - 0.494, x + 0.494, H - 0.12 + e, H + e, -0.21, 0.21, h.tone(colour("#d9cfbd"), 0.05), 0.022), 0.4), "concrete")
    t.box(-1.5, 1.5, 0, H, -0.19, 0.19, "stone")


def banded(f, nu, edges, cols, sway, per=2):
    """A cloth in stripes. edges[i] is where stripe i begins, a number or a line over u (0..1): sharp, where a colour for every point would be a blur."""
    u = np.linspace(0, 1, nu + 1); E = [np.clip([q(a) if callable(q) else q for a in u], 0, 1).astype(float) for q in edges]; out = []
    for i, c in enumerate(cols):
        W = E[i][:, None] + (E[i + 1] - E[i])[:, None] * np.linspace(0, 1, per + 1)[None]; g = sheet(np.array([[f(a, b) for b in r] for a, r in zip(u, W)], float), colour(c)); g.n = np.array([[facing(f, a, b) for b in r] for a, r in zip(u, W)]).reshape(-1, 3); g.wind_up(); g.sway = np.array([[sway(a, b) for b in r] for a, r in zip(u, W)], float).ravel(); out.append(g)
    return out


def facing(f, u, v, e=2e-3):
    q = lambda a, b: np.asarray(f(a, b), float); return unit(np.cross(q(u + e, v) - q(u - e, v), q(u, v + e) - q(u, v - e)))


def spot_on(f, u0, v0, ru, rv, c, sway, off=0.004, n=18):
    """A round spot sewn on a cloth, on both its sides."""
    out = []
    for s in (-1, 1):
        k = [(u0, v0)] + [(u0 + ru * r * math.cos(q), v0 + rv * r * math.sin(q)) for r in (0.55, 1.0) for q in np.arange(n) / n * TAU]; N = np.array([facing(f, *q) for q in k]); p = np.array([f(*q) for q in k], float) + N * off * s; t = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)] + [w for i in range(n) for w in ((1 + i, 1 + n + i, 1 + n + (i + 1) % n), (1 + i, 1 + n + (i + 1) % n, 1 + (i + 1) % n))]
        g = Geo(p, t, N * s, colour(c)); g.wind_up(); g.sway = np.array([sway(*q) for q in k], float); out.append(g)
    return out


def flag_cloth(t, foot, L, H, n=16, wind=(1, 0, 0), droop=0.22, amp=0.09, sway=0.75, k=0.0):
    """The town's flag held along one edge (foot up H), flying along wind."""
    d = unit(np.asarray(wind, float)); s = np.cross(d, UP); foot = np.asarray(foot, float)
    def f(u, v):
        u_ = max(u, 0.0); w = amp * u_ ** 0.8 * math.sin(u * 8.5 + v * 1.3 + k); return foot + UP * (H * v - droop * L * u * u * 0.6 - 0.02 * math.sin(u * 7 + k)) + d * (L * u * (1 - 0.05 * u) + 0.02 * math.cos(u * 8.5)) + s * w
    return t.add(town_flag(f, n, lambda u, v: sway * u), "cloth", both=True)


def town_flag(f, n, sway):
    """Two waves of cream on blue-green, and a sun the colour of a ripe apricot."""
    w = lambda y, a: lambda u: y + a * math.sin(u * 13); return banded(f, n, [0.0, w(0.25, 0.06), w(0.35, 0.06), w(0.5, 0.07), 1.0], ["#1f6f74", CREAM, "#1f6f74", "#2f8f8c"], sway) + spot_on(f, 0.32, 0.735, 0.115, 0.18, "#f2a53c", sway)


@thing("flag_pole")
def flag_pole(t):
    H = 7.1; t.add(lathe([(0, -0.2), (0.24, -0.2), (0.24, 0.10), (0.21, 0.14), (0.10, 0.17), (0.075, 0.24)], 12, colour("#d3c8b5")), "concrete"); t.add(lathe([(0.07, 0.1), (0.068, 1.0), (0.055, 3.5), (0.04, H - 0.05), (0, H - 0.05)], 12, colour("#f6f2e8")), "metal", gloss=0.4); t.add(ball(0.075, colour("#d9a83c"), sides=12, rings=8, at=(0, H + 0.02, 0)), "metal", gloss=0.9); t.tube(np.array([(0.075, 1.15, 0.02), (0.10, 3.5, 0.03), (0.06, H - 0.12, 0.01)]), 0.005, "rope", "#efe6d0", 4); t.tube(np.array([(0.082, 1.15, -0.01), (0.115, 3.4, -0.02), (0.06, H - 0.12, -0.01)]), 0.005, "rope", "#efe6d0", 4); t.stick((0.06, 1.1, 0.0), (0.10, 1.1, 0.0), 0.14, 0.02, "metal", "#8f9391", 0.004, tone=0)
    flag_cloth(t, (0.07, H - 1.12, 0), 1.55, 0.98, 22, (0.25, 0, 1)); t.drum(0.24, -0.2, 0.15, "stone", sides=8); t.drum(0.065, 0.15, 5.0, "metal", sides=6)


@thing("flag")
def flag(t):
    t.foot = 0; a, b = V(0, 0, 0.0), V(0, 0.95, 1.02); t.add(bx(-0.04, 0.04, -0.09, 0.07, 0.0, 0.02, IRON, 0.004), "metal"); t.rod(a + V(0, -0.02, 0.0), a + V(0, 0.14, 0.15), 0.026, "metal", IRON, 9); t.rod(a, b, 0.014, "timber", "#f1ead9", 8); t.add(ball(0.03, colour("#d9a83c"), sides=9, rings=6, at=b), "metal", gloss=0.9); d = unit(b - a)
    def f(u, v):                      # it hangs from the stick
        p = a + d * (0.62 + 0.72 * v); return p + V(0.10 * u * math.sin(v * 5 + u * 4), -0.98 * u + 0.10 * u * (1 - v), -0.16 * u * v + 0.05 * u * math.sin(v * 9 + 1))
    t.add(town_flag(f, 14, lambda u, v: 0.6 * u), "cloth", both=True)


def bunting(t, L, drop, n):
    P = sag((-L / 2, 0, 0), (L / 2, 0, 0), drop, 24); t.tube(P, 0.005, "rope", "#efe6d0", 4); run = np.linspace(0, 1, 25); cs = [CORAL, CREAM, SEA, SUN, "#8fbfd6", CREAM, "#d9547a"]; g = []
    for i in range(n):
        k = (i + 0.5) / n; w = L / n * 0.40; a, b = [V(*[np.interp(q, run, P[:, j]) for j in range(3)]) for q in (k - w / L, k + w / L)]; m = (a + b) / 2 - V(0, 0.24, 0) + V(0.012 * math.sin(i * 2.3), 0, 0.03 * math.sin(i * 1.7)); q = Geo([a, b, (a + m) / 2 + V(0, 0, 0.012), (b + m) / 2 + V(0, 0, 0.012), m], [(0, 2, 1), (1, 2, 3), (2, 4, 3)], (0, 0, 1), t.h.tone(colour(cs[i % 7]), 0.06), whole=True); q.sway = np.array([0.03, 0.03, 0.35, 0.35, 0.8]); g.append(q)
    t.foot = 0; t.add(bunch(g), "cloth", both=True); [t.add(torus(0.02, 0.005, colour("#8f9391"), n=9, k=4, at=(s * L / 2, 0, 0), M=RX(math.pi / 2)), "metal") for s in (-1, 1)]


@thing("bunting_6")
def bunting_6(t):
    bunting(t, 6.0, 0.4, 17)


@thing("bunting_10")
def bunting_10(t):
    bunting(t, 10.0, 0.8, 28)


@thing("gate_field")
def gate_field(t):
    c = "#c9b799"
    for s in (-1, 1):
        g = lathe([(0.075, -0.5), (0.075, 0.6), (0.07, 1.2), (0.06, 1.25), (0, 1.28)], 9, colour("#cbb894")); t.add(g.at(s * 1.32, 0, 0), "bark", along=(0, 1, 0)); t.box(s * 1.32 - 0.065, s * 1.32 + 0.065, 0, 1.25, -0.065, 0.065)
    for i in range(5):
        y = 0.22 + 0.23 * i; t.stick((-1.19, y + 0.0, 0.0), (1.19, y - 0.015, 0.0), 0.10 if i < 4 else 0.12, 0.034, "timber", c if i != 2 else "#dcbd90", 0.007, up=(0, 0, 1))
    for x in (-1.13, 1.13, 0.0):
        t.stick((x, 0.12, 0.03), (x, 1.21, 0.03), 0.09, 0.03, "timber", c, 0.007, up=(0, 0, 1))
    t.stick((-1.1, 0.2, 0.032), (1.1, 1.12, 0.032), 0.085, 0.026, "timber", c, 0.006, up=(0, 0, 1)); [t.stick((-1.3, y, 0.05), (-0.95, y, 0.05), 0.04, 0.01, "metal", "#4a3a30", 0.003, up=(0, 0, 1), tone=0) for y in (0.3, 1.02)]; t.stick((1.1, 0.78, 0.055), (1.36, 0.78, 0.055), 0.03, 0.015, "metal", "#4a3a30", 0.003, up=(0, 0, 1), tone=0); rope_ring(t, 1.32, 1.0, 0, 0.07, 2, 0.010); t.tube(smoothline([(1.25, 1.0, 0.03), (1.15, 1.06, 0.06), (1.10, 1.0, 0.05)], 4), 0.009, "rope", "#8fae9f", 5); t.box(-1.2, 1.2, 0.12, 1.2, -0.02, 0.05)


@thing("scarecrow")
def scarecrow(t):
    h = t.h; t.rod((0, -0.4, 0), (0.02, 1.72, 0), 0.028, "bark", "#d6c3a2", 7); t.rod((-0.82, 1.32, 0), (0.82, 1.38, 0), 0.02, "bark", "#d6c3a2", 7)
    prof = [(0.80, 0.27, 0.13), (0.95, 0.25, 0.135), (1.15, 0.235, 0.13), (1.32, 0.25, 0.115), (1.41, 0.17, 0.08), (1.46, 0.08, 0.06)]; L = [[(math.cos(q) * w * (1 + 0.05 * math.sin(q * 5 + y * 9)), y + (0.03 * math.sin(q * 4) if y < 0.85 else 0), math.sin(q) * d * (1 + 0.08 * math.sin(q * 7 + y * 5))) for q in np.arange(16) / 16 * TAU][::-1] for y, w, d in prof]; g = loft(L, "#5f7f94", True, 70, (True, True)); g.sway = np.clip((1.0 - g.p[:, 1]) * 0.8, 0, 0.2); t.add(g, "cloth")
    for s in (-1, 1):                 # sleeves, straw out of them
        P = np.array([(s * 0.2, 1.345, 0), (s * 0.45, 1.335, 0.01), (s * 0.68, 1.33, 0)]) + V(0, s * 0.02, 0); g = tube(P, [0.085, 0.075, 0.08], "#5f7f94", 9); g.sway = np.full(len(g.p), 0.05); t.add(g, "cloth", uv="own"); t.leaves([blade((s * 0.66, 1.335 + s * 0.02 + h.g(0.02), h.g(0.02)), (s, h.g(0.35) - 0.2, h.g(0.35)), h.u(0.14, 0.24), 0.012, STRAW, 0.3, 0.1, 2) for _ in range(22)], 0.2, "thatch")
    t.leaves([blade((h.g(0.12), 0.84, h.g(0.06)), (h.g(0.25), -1, h.g(0.25)), h.u(0.15, 0.3), 0.013, STRAW, -0.1, 0.1, 2) for _ in range(34)], 0.25, "thatch"); g = pebble(h, (0.125, 0.145, 0.12), "#dcc191", 3, 0.06, 14, 9); t.add(g.at(0.015, 1.60, 0.0), "cloth"); t.tube(arc((0.015, 1.475, 0), 0.062, 0, TAU, 12, (1, 0, 0), (0, 0, 1)), 0.009, "rope", "#b8402f", 5, cap=False)
    o = V(0.015, 1.60, 0.118); [t.add(aim(lathe([(0, 0), (0.017, 0), (0.015, 0.006), (0, 0.007)], 9, colour(TAR)), o + V(x, 0.03, -0.012), o + V(x, 0.03, 1)), "plaster", gloss=0.6) for x in (-0.045, 0.045)]; stencil(t, [((-0.05 + 0.02 * i, -0.045 + 0.012 * abs(i - 2.5) ** 1.4 * 0.4), (-0.03 + 0.02 * i, -0.045 + 0.012 * abs(i + 1 - 2.5) ** 1.4 * 0.4)) for i in range(5)], o + V(0, 0, -0.002), RX(0.25), "#5a2f1c", 0.007)
    with t.at(0.015, 1.68, -0.005, M=RZ(0.10) @ RX(-0.1)):
        t.add(lathe([(0.255, -0.035), (0.21, -0.012), (0.135, 0.0), (0.125, 0.012), (0.115, 0.10), (0.095, 0.125), (0.04, 0.115), (0, 0.12)], 18, colour(STRAW)), "thatch", both=True); t.add(lathe([(0.127, 0.012), (0.121, 0.05)], 18, colour(CORAL)), "cloth", raw=True, both=True)
    t.add(bx(-0.16, -0.05, 1.10, 1.2, 0.118, 0.126, "#c9a24a", 0.002), "cloth"); t.nails([(0.0, y, 0.135) for y in (0.95, 1.08, 1.21)], r=0.011, col="#efe6cf"); t.drum(0.05, 0, 1.7, "wood", sides=5)


def bell_shape(t, s=1.0, col="#8f5a20", band="#c08a34", tongue=True, rope=0.0, y=0.0, skin="plaster"):
    """A bronze bell, y = 0 the pin it hangs from. 0.30 high at s 1, its mouth 0.30 across."""
    with t.at(0, y, 0):
        g = lathe([(0, -0.05), (0.052, -0.052), (0.075, -0.066), (0.082, -0.09), (0.088, -0.15), (0.103, -0.22), (0.130, -0.275), (0.150, -0.305), (0.150, -0.315), (0.138, -0.318), (0.118, -0.27), (0.092, -0.215), (0.076, -0.15), (0.07, -0.09), (0, -0.075)], 26, colour(col), crease=32).at(0, 0, 0).xf(np.eye(3) * s)
        if skin == "plaster":         # bronze that hands have polished on the waist and salt has greened at the crown and the lip
            v = g.p[:, 1] / s; k = (0.55 * smooth(-0.12, -0.055, v) + 0.35 * smooth(-0.285, -0.312, v)) * (0.6 + 0.8 * (0.5 + 0.5 * vnoise(g.p * 22, 3))); g.c = mix(g.c * (1 + 0.16 * vnoise(g.p * (30, 6, 30), 5))[:, None], colour("#4f7a62"), np.clip(k, 0, 0.8)[:, None])
        t.add(g, skin, gloss=0.8)
        for yy, r in ((-0.078, 0.0815), (-0.086, 0.0835), (-0.262, 0.1265), (-0.272, 0.131)):
            t.add(torus(r * s, 0.0034 * s, colour(band), n=24, k=3, at=(0, yy * s, 0)), skin, gloss=0.9)
        t.add(aim(torus(0.026 * s, 0.009 * s, colour(col), n=14, k=6), (0, -0.026 * s, 0), (0, -0.026 * s, 1)), skin, gloss=0.7)
        if tongue:
            t.rod((0, -0.08 * s, 0), (0, -0.30 * s, 0), 0.007 * s, "metal", IRON, 7); t.add(ball(0.028 * s, colour(IRON), sides=10, rings=7, at=(0, -0.315 * s, 0)), "metal", gloss=0.4)
        if rope:
            P = np.array([(0, -0.335 * s, 0), (0.004, -0.42 * s, 0.002), (0, -0.335 * s - rope * 0.7, 0.0), (0.002, -0.335 * s - rope, 0)]); t.tube(P, 0.011, "rope", "#efe0ba", 7, turns=1.0); [t.add(ball(r, colour(c), sides=9, rings=6, at=(0.002, -0.335 * s - rope * q, 0), squash=(1, 0.85, 1)), "rope") for q, r, c in ((0.55, 0.020, "#efe0ba"), (0.8, 0.024, CORAL), (0.97, 0.028, "#efe0ba"))]; h = t.h; t.leaves([blade((0.002, -0.335 * s - rope, 0), (h.g(0.35), -1, h.g(0.35)), h.u(0.05, 0.085), 0.009, "#efe0ba", 0, 0.1, 1, shape=(1, 0.8)) for _ in range(14)], 0.4, "rope")


@thing("fog_bell")
def fog_bell(t):
    c = "#3a4a4c"; t.add(bx(-0.44, 0.44, -0.2, 0.10, -0.44, 0.44, "#c4baa8", 0.025), "concrete")
    for x in (-1, 1):
        for z in (-1, 1):
            t.stick((x * 0.38, 0.10, z * 0.38), (x * 0.24, 1.98, z * 0.24), 0.05, 0.05, "metal", c, 0.006, "#7d4a30")
        t.stick((x * 0.345, 0.58, -0.345), (x * 0.345, 0.58, 0.345), 0.035, 0.035, "metal", c, 0.005); t.stick((-0.345, 0.58, x * 0.345), (0.345, 0.58, x * 0.345), 0.035, 0.035, "metal", c, 0.005); t.stick((x * 0.24, 1.97, -0.28), (x * 0.24, 1.97, 0.28), 0.05, 0.05, "metal", c, 0.006)
    t.stick((-0.30, 2.0, 0), (0.30, 2.0, 0), 0.07, 0.06, "metal", c, 0.007); t.add(lathe([(0.42, 2.02), (0.43, 2.03), (0.2, 2.15), (0.04, 2.21), (0, 2.22)], 4, colour("#7f9a92"), crease=10).xf(RY(math.pi / 4)), "metal"); bell_shape(t, 1.7, y=1.97, rope=0.35, col="#7f8f6a", band="#a3b08a"); t.add(bx(0.30, 0.42, 1.0, 1.25, -0.06, 0.06, "#5a6a6c", 0.01), "metal"); t.tube(smoothline([(0.33, 1.25, 0), (0.30, 1.5, 0), (0.26, 1.6, 0)], 4), 0.01, "metal", IRON, 6)
    t.box(-0.44, 0.44, -0.2, 0.1, -0.44, 0.44, "stone"); [t.hull([(x * u + e, y, z * u + f) for u, y in ((0.38, 0.1), (0.24, 1.98)) for e in (-0.025, 0.025) for f in (-0.025, 0.025)], "metal") for x in (-1, 1) for z in (-1, 1)]; t.box(-0.28, 0.28, 1.95, 2.05, -0.28, 0.28, "metal")


@thing("winch")
def winch(t):
    c = "#4f6f6c"; k = "#33383a"; t.add(bx(-0.5, 0.5, -0.1, 0.08, -0.38, 0.38, "#bdb3a1", 0.02), "concrete")
    for s in (-1, 1):
        o = [(-0.32, 0.08), (0.32, 0.08), (0.30, 0.16), (0.12, 0.74), (0.05, 0.82), (-0.05, 0.82), (-0.12, 0.74), (-0.30, 0.16)]; M = np.stack([V(0, 0, 1), UP, V(-1, 0, 0)], 1); t.add(extrude(o, 0.035, M, (s * 0.36 + 0.0175, 0, 0), colour(c), 0.006), "metal", gloss=0.3); t.add(aim(lathe([(0, 0), (0.05, 0), (0.05, 0.02), (0, 0.022)], 12, colour(k)), (s * 0.378, 0.58, 0), (s, 0.58, 0)), "metal")
    t.rod((-0.34, 0.58, 0), (0.34, 0.58, 0), 0.10, "metal", k, 14); [t.add(aim(lathe([(0.1, 0), (0.22, 0), (0.225, 0.01), (0.22, 0.02), (0.1, 0.02)], 22, colour(c)), (x, 0.58, 0), (x + 1, 0.58, 0)), "metal") for x in (-0.33, 0.31)]
    n = 118; q = np.linspace(0, 1, n); P = np.stack([-0.29 + 0.58 * (np.abs((q * 2) % 2 - 1)), 0.58 + np.cos(q * TAU * 16) * (0.115 + 0.012 * (q > 0.5)), np.sin(q * TAU * 16) * (0.115 + 0.012 * (q > 0.5))], 1); t.tube(P, 0.0115, "rope", "#8f8a80", 3, cap=False); t.tube(np.array([(0.05, 0.71, 0.0), (0.05, 0.60, 0.42), (0.05, 0.45, 0.9)])[:2], 0.009, "rope", "#8f8a80", 5); t.add(aim(torus(0.028, 0.007, colour(k), n=10, k=5), (0.05, 0.59, 0.44), (1, 0.59, 0.44)), "metal")
    g = 26; [t.add(aim(extrude([(math.cos(a) * r, math.sin(a) * r) for i in range(n_) for a, r in ((TAU * i / n_, R - 0.012), (TAU * (i + 0.3) / n_, R + 0.006), (TAU * (i + 0.6) / n_, R + 0.006), (TAU * (i + 0.9) / n_, R - 0.012))], 0.025, RX(-math.pi / 2), (0, 0, 0), colour(k)), (-0.42, y, 0.0), (-1, y, 0.0)), "metal") for n_, R, y in ((26, 0.19, 0.58), (10, 0.07, 0.84))]
    t.rod((-0.5, 0.84, 0), (0.42, 0.84, 0), 0.018, "metal", k, 8); t.stick((-0.5, 0.86, 0), (-0.5, 0.54, 0.16), 0.03, 0.018, "metal", k, 0.004, up=(1, 0, 0), tone=0); t.rod((-0.49, 0.54, 0.16), (-0.66, 0.54, 0.16), 0.018, "timber", OAK, 9); t.box(-0.5, 0.5, 0, 0.08, -0.38, 0.38, "stone"); t.hull([(x, y, z) for x in (-0.42, 0.40) for y, z in ((0.08, -0.32), (0.08, 0.32), (0.82, -0.08), (0.82, 0.08))], "metal")


@thing("generator")
def generator(t):
    c = "#c98a2f"; k = "#2b2e30"; a, b = 0.72, 0.36; [t.stick((-a, 0.06, z), (a, 0.06, z), 0.08, 0.12, "metal", k, 0.008, tone=0) for z in (-0.28, 0.28)]; t.add(bx(-a, a - 0.35, 0.12, 0.98, -b, b, c, 0.02), "metal", gloss=0.3); t.add(bx(a - 0.35, a, 0.12, 0.62, -0.26, 0.26, "#5d6a6c", 0.015), "metal"); t.add(aim(lathe([(0, 0), (0.2, 0), (0.22, 0.03), (0.22, 0.14), (0.16, 0.18), (0, 0.18)], 18, colour("#5d6a6c")), (a - 0.34, 0.5, 0), (a, 0.5, 0)), "metal")
    for i in range(9):
        t.stick((-a + 0.1, 0.32 + 0.045 * i, b + 0.004), (-0.05, 0.32 + 0.045 * i, b + 0.004), 0.028, 0.010, "metal", "#8f6220", 0.002, tone=0, up=(0, 0.5, 1))
    t.add(bx(0.02, 0.33, 0.62, 0.9, b - 0.002, b + 0.012, "#e9e2cf", 0.004), "metal"); [t.add(aim(lathe([(0, 0), (0.045, 0), (0.047, 0.01), (0, 0.011)], 14, colour("#f7f2e2")), (x, 0.81, b + 0.012), (x, 0.81, 2)), "plaster", gloss=0.8) for x in (0.1, 0.24)]; t.add(ball(0.018, colour("#5fd08a"), sides=8, rings=5, at=(0.1, 0.69, b + 0.016)), "plaster", raw=True, glow=1.0); t.add(ball(0.018, colour(RED), sides=8, rings=5, at=(0.17, 0.69, b + 0.016)), "plaster", raw=True)
    t.tube(smoothline([(-0.45, 0.97, -0.12), (-0.45, 1.12, -0.12), (-0.45, 1.2, -0.16), (-0.45, 1.24, -0.28)], 4), 0.035, "metal", "#7d4a30", 9); t.add(aim(lathe([(0.06, 0), (0.06, 0.24), (0.036, 0.24)], 12, colour("#6f6a62"), crease=30), (-0.45, 1.0, -0.12), (-0.45, 2, -0.12)), "metal")
    def f(u, v):                      # an old sheet over half of it
        x = 0.40 - 0.72 * u; s = (v - 0.5) * 1.75; z = np.clip(s, -b - 0.02, b + 0.02); d = max(0, abs(s) - b - 0.02); return (x + 0.03 * math.sin(v * 9 + u * 3), 1.0 - d * 0.98 + 0.012 * math.sin(u * 11) * math.cos(v * 14), math.copysign(abs(z) + d * 0.12 + 0.02 * abs(math.sin(u * 12)) * (d > 0), s))
    t.add(grid(f, 12, 18, "#6f8f86", lambda u, v: 0.25 * abs(v - 0.5) * 2), "cloth", both=True); t.tube(smoothline([(0.6, 0.2, 0.28), (0.72, 0.02, 0.36), (0.6, 0.015, 0.5), (0.2, 0.015, 0.46), (-0.2, 0.015, 0.55)], 5), 0.014, "plaster", TAR, 6); t.box(-a, a - 0.35, 0, 1.0, -b, b, "metal"); t.box(a - 0.35, a, 0, 0.72, -0.27, 0.27, "metal")


@thing("vending_machine")
def vending_machine(t):
    a, b, H = 0.46, 0.38, 1.84; c = "#f1ece0"; t.add(bx(-a, a, 0.05, H, -b, b - 0.06, c, 0.03), "metal", gloss=0.5); t.add(bx(-a + 0.03, a - 0.03, 0, 0.06, -b + 0.05, b - 0.12, "#2a2d2e", 0.006), "metal"); t.add(bx(-a + 0.02, a - 0.02, 0.10, H - 0.02, b - 0.065, b - 0.03, "#f7f3e8", 0.012), "metal", gloss=0.5)
    # the lit head: a wave and a sun, no words
    t.add(bx(-a + 0.05, a - 0.05, 1.52, 1.78, b - 0.032, b - 0.018, "#ffdf9f", 0.005), "plaster", raw=True, glow=0.22); w = smoothline([(-0.36, 1.58), (-0.2, 1.60), (-0.08, 1.70), (0.04, 1.735), (0.10, 1.68), (0.05, 1.63), (0.12, 1.585), (0.36, 1.58)], 5); t.add(plate([(x, y, b - 0.0165) for x, y in w] + [(0.36, 1.545, b - 0.0165), (-0.36, 1.545, b - 0.0165)], (0, 0, 1), "#2f8f8c"), "plaster", raw=True, glow=0.55); t.add(plate([(0.25 + math.cos(q) * 0.055, 1.69 + math.sin(q) * 0.055, b - 0.0165) for q in np.arange(18) / 18 * TAU], (0, 0, 1), CORAL), "plaster", raw=True, glow=0.45)
    t.add(bx(-a + 0.05, 0.20, 0.50, 1.48, b - 0.034, b - 0.030, "#fff3d6", 0.002), "plaster", raw=True, glow=0.18); cs = [CORAL, SEA, SUN, "#8fbfd6", "#d9547a", CREAM]
    for r in range(4):                # the bottles, in rows
        y = 0.55 + 0.235 * r; t.add(bx(-a + 0.05, 0.20, y - 0.014, y, b - 0.03, b + 0.045, "#c9ccc9", 0.003), "metal", gloss=0.6)
        for i in range(6):
            x = -0.36 + 0.1 * i; t.add(lathe([(0, 0), (0.026, 0), (0.027, 0.10), (0.012, 0.14), (0.012, 0.165), (0, 0.165)], 8, colour(cs[(i + r) % 6])).at(x, y, b + 0.0), "plaster", raw=True, glow=0.3, gloss=0.8)
    t.glass(bx(-a + 0.05, 0.20, 0.50, 1.48, b + 0.05, b + 0.053, "#ffffff", 0.001), "#ffffff"); [t.stick(p, q, 0.03, 0.03, "metal", "#c9ccc9", 0.006, tone=0, gloss=0.6) for p, q in (((-a + 0.05, 0.50, b + 0.02), (0.2, 0.5, b + 0.02)), ((-a + 0.05, 1.49, b + 0.02), (0.2, 1.49, b + 0.02)), ((-a + 0.04, 0.5, b + 0.02), (-a + 0.04, 1.49, b + 0.02)), ((0.205, 0.5, b + 0.02), (0.205, 1.49, b + 0.02)))]
    t.add(bx(0.25, 0.41, 0.95, 1.46, b - 0.032, b - 0.010, "#3a4a54", 0.006), "metal", gloss=0.5); [t.add(bx(0.27, 0.39, 1.40 - 0.05 * i, 1.43 - 0.05 * i, b - 0.012, b - 0.002, cs[i], 0.003), "plaster", raw=True, glow=0.4, gloss=0.6) for i in range(6)]; t.add(bx(0.30, 0.36, 1.0, 1.08, b - 0.012, b - 0.004, "#c9ccc9", 0.003), "metal", gloss=0.8); t.add(bx(0.327, 0.333, 1.02, 1.06, b - 0.005, b - 0.003, TAR, 0.0005), "metal", raw=True); t.add(bx(-0.34, 0.14, 0.20, 0.40, b - 0.033, b - 0.012, "#22262a", 0.008), "metal", gloss=0.5); t.light(0, 1.3, 0.75); t.box(-a, a, 0, H, -b, b, "metal")


@thing("tomato_bed")
def tomato_bed(t):
    h = t.h; a, b, H = 0.9, 0.35, 0.34
    for i in range(2):
        for s in (-1, 1):
            t.stick((-a, 0.085 + 0.17 * i, s * (b - 0.015)), (a, 0.085 + 0.17 * i, s * (b - 0.015)), 0.165, 0.03, "planks", "#d2bf9e", 0.006, up=(0, 0, 1)); t.stick((s * (a - 0.015), 0.085 + 0.17 * i, -b + 0.03), (s * (a - 0.015), 0.085 + 0.17 * i, b - 0.03), 0.165, 0.03, "planks", "#d2bf9e", 0.006, up=(1, 0, 0))
    [t.stick((x * (a - 0.04), 0, z * (b - 0.045)), (x * (a - 0.04), H + 0.03, z * (b - 0.045)), 0.05, 0.05, "timber", "#c2ab86", 0.006, up=(0, 0, 1)) for x in (-1, 1) for z in (-1, 1)]; g = grid(lambda u, v: ((u - 0.5) * 1.74, H - 0.05 + 0.02 * float(vnoise(np.array([u * 9, v * 5, 2.0]), 3)), (0.5 - v) * 0.64), 6, 3, SOIL); t.add(g, "sand", raw=True)
    for i in range(5):
        for z in (-0.14, 0.14):
            x = -0.7 + 0.35 * i + (0.08 if z > 0 else 0); top = 1.42 if z < 0 else 1.25; t.rod((x, H - 0.06, z), (x + h.g(0.02), top, z + h.g(0.02)), 0.008, "timber", CANE, 5); P = np.array([(x + 0.02 * math.sin(q * 9), H - 0.05 + (top - 0.15 - H) * q, z + 0.02 * math.cos(q * 9)) for q in np.linspace(0, 1, 5)]); t.tube(P, 0.006, "plaster", "#5f8a3a", 3, cap=False)
            for k in range(5):
                y = H + 0.06 + (top - H - 0.22) * k / 4; r = h.u(0, TAU); t.cut("leaves_a" if k % 2 else "leaves_b", (x, y, z), yaw=r, scale=0.30 - 0.025 * k, tint="#7fb84a" if k % 2 else "#639a3c", pin="foot", lean=-1.0 + h.g(0.2), bow=0.05, cells=(2, 2))
            for k in range(2):
                q = h.u(0, TAU); y = h.u(H + 0.12, top - 0.35); t.add([ball(0.026 * h.u(0.8, 1.15), colour(["#d8362a", "#e2552f", "#8fae3f"][min(2, int(h.u(0, 3.2)))]), sides=5, rings=3, at=(x + math.cos(q) * 0.055 + h.g(0.012), y - 0.045 * j, z + math.sin(q) * 0.055 + h.g(0.012))) for j in range(2)], "plaster", gloss=0.6)
    t.box(-a, a, 0, H, -b, b)


@thing("pigeon_loft")
def pigeon_loft(t):
    c = "#f3eee2"; w = "#b99d74"; a, b = 0.72, 0.5
    for x in (-1, 1):
        for z in (-1, 1):
            t.stick((x * (a - 0.03), 0, z * (b - 0.03)), (x * (a - 0.03), 1.70 + (0.22 if z > 0 else 0), z * (b - 0.03)), 0.06, 0.06, "painted", c, 0.006, w, up=(0, 0, 1))
    y0 = 0.62; t.stick((-a, y0, 0), (a, y0, 0), 2 * b, 0.03, "timber", "#c9a878", 0.005)
    for i in range(8):                # back, sides, half the front in boards
        x = -a + 0.09 + 0.18 * i; t.stick((x, y0, -b + 0.012), (x, 1.72, -b + 0.012), 0.175, 0.02, "painted", c, 0.004, w, up=(0, 0, 1)) if x < a else None
        if x < -0.05:
            t.stick((x, y0, b - 0.012), (x, 1.93, b - 0.012), 0.175, 0.02, "painted", c, 0.004, w, up=(0, 0, 1))
    for s in (-1, 1):
        for i in range(6):
            z = -b + 0.085 + 0.166 * i; t.stick((s * (a - 0.012), y0, z), (s * (a - 0.012), 1.73 + 0.22 * (z + b) / (2 * b), z), 0.02, 0.162, "painted", c, 0.004, w, up=(0, 0, 1))
    t.cut("chain_link", (0.36, (y0 + 1.9) / 2, b - 0.02), wide=0.68, high=1.25)
    for x in (0.02, a - 0.02):
        t.stick((x, y0, b - 0.012), (x, 1.92, b - 0.012), 0.05, 0.03, "painted", c, 0.005, w, up=(0, 0, 1))
    for y in (y0 + 0.02, 1.25, 1.90):
        t.stick((0.0, y, b - 0.006), (a, y, b - 0.006), 0.045, 0.028, "painted", c, 0.005, w, up=(0, 0, 1))
    for i in range(3):                # doors for those who come home late
        x = -0.56 + 0.24 * i; o = [(x - 0.06, 1.42), (x + 0.06, 1.42), (x + 0.06, 1.52)] + [(x + 0.06 * math.cos(q), 1.52 + 0.06 * math.sin(q)) for q in np.linspace(0, math.pi, 7)][1:-1] + [(x - 0.06, 1.52)]; t.add(plate([(u, v, b - 0.0005) for u, v in o], (0, 0, 1), "#231c16"), "plaster", raw=True)
    t.stick((-0.7, 1.40, b + 0.06), (-0.02, 1.40, b + 0.06), 0.14, 0.02, "timber", "#c9a878", 0.004); n = 40; P = np.array([[(-a - 0.08 + (2 * a + 0.16) * i / n, 1.76 + 0.24 * (z + b) / (2 * b) + 0.016 * math.sin(i / n * 14 * math.pi), z) for z in (-b - 0.10, 0.0, b + 0.12)] for i in range(n + 1)]); t.add(sheet(P, colour("#d9d2c2")), "tin", both=True, along=(0, 0, 1))
    for x, y, z, yaw, k in ((-0.45, 1.41, b + 0.07, 0.6, "#b9bcc4"), (0.3, 2.01, b - 0.05, 2.2, "#efece4"), (0.45, 1.98, 0.2, -0.5, "#8f98a4"), (0.4, y0 + 0.015, 0.2, 1.0, "#9aa3ae")):
        with t.at(x, y, z, yaw=yaw):  # pigeons
            t.add(ball(1.0, colour(k), sides=10, rings=7).xf(RX(-0.35) @ np.diag([0.05, 0.055, 0.10]), (0, 0.09, 0)), "plaster"); t.add(ball(0.031, colour(k) * 0.75, sides=8, rings=6, at=(0, 0.175, 0.075), squash=(0.9, 1, 1)), "plaster"); t.add(aim(lathe([(0.009, 0), (0, 0.024)], 5, colour("#3a3630")), (0, 0.173, 0.102), (0, 0.168, 1)), "plaster"); t.add(blade((0, 0.085, -0.07), (0, -0.25, -1), 0.10, 0.06, colour(k) * 0.7, 0, 0.1, 1, shape=(0.8, 1)), "plaster", both=True); [t.rod((s * 0.018, 0, 0.0), (s * 0.018, 0.05, 0.0), 0.004, "plaster", "#c9553f", 4) for s in (-1, 1)]; t.nails([(s * 0.026, 0.18, 0.085) for s in (-1, 1)][:1], (-1, 0, 0), 0.005, "#e88a2a")
    for x in (-0.4, 0.4):
        t.stick((x, 0.28, -b + 0.05), (x, 0.60, b - 0.05), 0.04, 0.03, "timber", "#c9a878", 0.005)
    t.box(-a, a, y0 - 0.02, 1.72, -b, b); [t.box(x * (a - 0.03) - 0.03, x * (a - 0.03) + 0.03, 0, y0, z * (b - 0.03) - 0.03, z * (b - 0.03) + 0.03) for x in (-1, 1) for z in (-1, 1)]; t.hull([(x, y + d, z) for x in (-a - 0.08, a + 0.08) for y, z in ((1.735, -b - 0.1), (2.03, b + 0.12)) for d in (-0.04, 0.01)], "metal")


@thing("gas_bottle")
def gas_bottle(t):
    t.add(lathe([(0, 0.02), (0.13, 0.02), (0.15, 0.04), (0.155, 0.08), (0.155, 0.40), (0.145, 0.46), (0.11, 0.505), (0.04, 0.525), (0, 0.526)], 18, colour("#f1ece0")), "metal", gloss=0.4); t.add(lathe([(0.12, 0.0), (0.128, 0.0), (0.128, 0.05), (0.12, 0.05)], 18, colour("#8f9391")), "metal"); t.add(lathe([(0.1555, 0.27), (0.1575, 0.275), (0.1575, 0.285), (0.1555, 0.29)], 18, colour("#d9d5c9")), "metal", gloss=0.3)
    P = np.array([(math.cos(a) * 0.10, 0.50, math.sin(a) * 0.10) for a in np.linspace(0.6, TAU - 0.6, 18)]); t.add(sheet(np.stack([P, P + V(0, 0.12, 0)], 1), colour("#f1ece0")), "metal", both=True, gloss=0.4); t.tube(P + V(0, 0.12, 0), 0.007, "metal", "#f1ece0", 6); t.add(lathe([(0.022, 0.52), (0.022, 0.55), (0.014, 0.56), (0.014, 0.60), (0, 0.60)], 10, colour(BRASS)), "metal", gloss=0.7); t.add(torus(0.026, 0.006, colour("#2f2f2f"), n=12, k=5, at=(0, 0.605, 0)), "metal"); t.rod((0.01, 0.58, 0), (0.05, 0.58, 0.0), 0.010, "metal", BRASS, 8, gloss=0.7); t.drum(0.15, 0, 0.62, "metal", sides=6)


# ======================================================================
# the routes: what everybody sees
# ======================================================================
def carved_wave(t, y, a, F, at, w=0.013, n=3, col=CREAM, step=0.028):
    """Waves cut into wood and painted: one after another along a face."""
    m = 9 if n == 1 else 16; P = [(-a + 2 * a * i / m, y + step * 0.5 * math.sin(i / m * TAU * n)) for i in range(m + 1)]; stencil(t, [(P[i], P[i + 1]) for i in range(m)], at, F, col, w)


@thing("route_post")
def route_post(t):
    h = t.h; oak = "#d9b98c"; teal = "#2a7f7c"; t.foot = 0.1; t.dirt = 0.35
    # a round stone it stands in, with a ring of small ones
    t.add(fine(lathe([(0, -0.25), (0.31, -0.25), (0.31, 0.07), (0.29, 0.105), (0.24, 0.125), (0.10, 0.13), (0, 0.13)], 20, colour("#d8cebb"), crease=30), 0.2), "concrete")
    for i in range(11):
        a = TAU * i / 11 + 0.2 + h.g(0.05); s = V(h.u(0.055, 0.075), h.u(0.03, 0.045), h.u(0.045, 0.06)); g = pebble(h, s, h.pick(["#fff6e4", "#cfc0a8", "#e6dcc8"]), i, 0.12, 8, 5); g.xf(RY(-a), (math.cos(a) * 0.33, s[1] * 0.55, math.sin(a) * 0.33)); t.add(g, "concrete")
    # the post: eight-sided, belted, carved
    k = math.pi / 8; O = lambda r, y: (r / math.cos(k), y); P8 = lambda prof, c, **q: t.add(lathe([O(r, y) for r, y in prof], 8, colour(c), crease=20).xf(RY(k)), q.pop("layer", "timber"), along=(0, 1, 0), **q)
    P8([(0.075, 0.10), (0.085, 0.13), (0.085, 0.44), (0.072, 0.47)], oak); P8([(0.072, 0.47), (0.080, 0.48), (0.080, 0.53), (0.072, 0.54)], teal, layer="painted"); P8([(0.068, 0.54), (0.066, 1.42), (0.064, 1.46)], oak); P8([(0.064, 1.46), (0.076, 1.47), (0.076, 1.54), (0.064, 1.55)], CORAL, layer="painted"); P8([(0.064, 1.55), (0.062, 1.92)], oak); P8([(0.062, 1.92), (0.074, 1.93), (0.074, 1.98), (0.062, 1.99)], teal, layer="painted"); P8([(0.06, 1.99), (0.058, 2.76), (0.066, 2.78), (0.066, 2.80), (0.0, 2.80)], oak)
    for i in range(8):                # three waves on every face, white in the cut
        a = TAU * i / 8; F = RY(a)
        for y in (0.20, 0.255, 0.31, 0.365):
            carved_wave(t, y, 0.026, F, F @ V(0, 0, 0.0852), 0.009, 1, CREAM, 0.022)
        stencil(t, [((0, 1.60 + 0.045 * j), (0.013, 1.62 + 0.045 * j)) for j in range(6)] + [((0, 1.60 + 0.045 * j), (-0.013, 1.62 + 0.045 * j)) for j in range(6)], F @ V(0, 0, 0.0632), F, "#7a4f2c", 0.006) if i % 2 == 0 else None
    # the disc that says: here it begins. A sun over a wave, and a foot's print of a path going up
    with t.at(0, 1.20, 0.082):
        n = 28; t.add(aim(lathe([(0, -0.012), (0.15, -0.012), (0.16, -0.004), (0.16, 0.012), (0.15, 0.02), (0.14, 0.02), (0.135, 0.012), (0, 0.012)], n, colour("#c89a5e"), crease=30), (0, 0, 0), (0, 0, 1)), "timber", along=(0, 1, 0)); disc = lambda r, z, c, y=0.0, a0=0.0, a1=TAU, m=24: t.add(plate([(math.cos(q) * r, y + math.sin(q) * r, z) for q in np.linspace(a0, a1, m + 1)[: m if a1 - a0 > 6.2 else m + 1]], (0, 0, 1), c), "painted", raw=True)
        disc(0.134, 0.0128, "#f6e8c6"); disc(0.052, 0.0136, "#f0953c", 0.035); [t.add(plate([(math.cos(q - 0.07) * 0.066, 0.035 + math.sin(q - 0.07) * 0.066, 0.0136), (math.cos(q + 0.07) * 0.066, 0.035 + math.sin(q + 0.07) * 0.066, 0.0136), (math.cos(q) * 0.092, 0.035 + math.sin(q) * 0.092, 0.0136)], (0, 0, 1), "#f0953c"), "painted", raw=True) for q in np.linspace(0.12, math.pi - 0.12, 9)]
        xs = np.linspace(-1, 1, 25); W = lambda y0, amp, ph: [(x * math.sqrt(max(0, 0.134 ** 2 - (y0) ** 2)) * 0.995, y0 + amp * math.sin(x * 9 + ph)) for x in xs]; seg = lambda y0, amp, ph, c, z: t.add(plate([(x, y, z) for x, y in W(y0, amp, ph)] + [(0.134 * math.cos(q), 0.134 * math.sin(q), z) for q in np.linspace(math.asin(y0 / 0.134), -math.pi - math.asin(y0 / 0.134), 22)[1:-1]], (0, 0, 1), c), "painted", raw=True)
        seg(0.0, 0.010, 0.4, "#2f8f8c", 0.0144); seg(-0.040, 0.009, 2.2, "#f6e8c6", 0.0152); seg(-0.058, 0.009, 2.2, "#1f6a72", 0.0160)
    # an arm for the lamp, forged, on its left; the flag on its right
    y = 2.42; t.tube(smoothline([(-0.05, 2.06, 0), (-0.13, 2.20, 0), (-0.20, 2.42, 0), (-0.27, 2.62, 0), (-0.335, 2.655, 0), (-0.375, 2.615, 0), (-0.365, 2.575, 0)], 3), np.linspace(0.013, 0.009, 19), "metal", "#22302e", 5); t.tube(curl((-0.135, 2.40, 0), 0.055, 0.012, -0.3, 1.35, 15, (1, 0, 0), (0, 1, 0)), 0.007, "metal", "#22302e", 4); [t.add(torus(0.066, 0.009, colour("#22302e"), n=10, k=4, at=(0, yy, 0)), "metal") for yy in (2.05, 2.62)]; t.tube([(-0.058, 2.62, 0), (-0.27, 2.625, 0)], 0.008, "metal", "#22302e", 6)
    lantern_head(t, 2.275, 0.66, 6, "#22302e", x=-0.365); t.light(-0.365, 2.38, 0.0)
    # the top: a turned knob with a small gilded wave-cock on it
    t.add(lathe([(0.05, 2.80), (0.066, 2.815), (0.07, 2.84), (0.05, 2.865), (0.024, 2.875), (0.022, 2.895), (0.046, 2.915), (0.053, 2.945), (0.044, 2.975), (0.018, 2.995), (0, 3.0)], 16, colour(CORAL)), "painted", gloss=0.35); t.add(torus(0.028, 0.006, colour(BRASS), n=14, k=5, at=(0, 2.885, 0)), "metal", gloss=0.8)
    # the flag: a swallow's tail, coral, one cream wave
    def f(u, v):
        k = 0.085 * max(u, 0.0) ** 0.85 * math.sin(u * 7.2 + v * 1.0 + 0.4); H = 0.44 * (1 - 0.12 * u); cut = 0.13 * (1 - abs(2 * v - 1)) * smooth(0.55, 1.0, u); return (0.066 + 0.66 * u * (1 - 0.04 * u) - cut, 2.16 + H * (v - 0.5) + 0.22 - 0.07 * u * u - 0.018 * math.sin(u * 6), k)
    w = lambda q: lambda u: 0.5 + 0.13 * math.sin(u * 9 + 0.5) + q; t.add(banded(f, 22, [0.0, 0.06, w(-0.095), w(0.095), 0.94, 1.0], ["#c9442c", "#e4573a", "#fbefd2", "#e4573a", "#c9442c"], lambda u, v: 0.8 * u), "cloth", both=True)
    for v in (0.02, 0.5, 0.98):
        yy = 2.16 + 0.44 * (v - 0.5) + 0.22; t.add(torus(0.066, 0.006, colour("#efe0ba"), n=10, k=3, at=(0, yy, 0), M=RZ(0.08)), "rope")
    # beads and a shell on a string: people leave things here
    t.tube(smoothline([(0.0, 1.95, 0.078), (0.05, 1.80, 0.085), (0.03, 1.68, 0.09), (0.0, 1.66, 0.092), (-0.03, 1.68, 0.09), (-0.05, 1.80, 0.085), (0.0, 1.95, 0.078)], 4), 0.003, "rope", "#efe0ba", 4); [t.add(ball(r, colour(q), sides=8, rings=6, at=p), "plaster", gloss=0.6) for p, r, q in (((0.043, 1.76, 0.088), 0.012, SEA), ((0.028, 1.695, 0.091), 0.011, SUN), ((-0.043, 1.76, 0.088), 0.012, CORAL), ((-0.028, 1.695, 0.091), 0.011, CREAM))]; t.add(lathe([(0.0, -0.034), (0.02, -0.024), (0.027, -0.004), (0.02, 0.012), (0.008, 0.02), (0, 0.022)], 10, colour("#f6e6d2"), squash=(1, 0.4)).at(0, 1.648, 0.096), "plaster", gloss=0.7)
    t.drum(0.31, -0.2, 0.12, "stone", sides=8); t.drum(0.075, 0.12, 2.8, "wood", sides=6)


def bell_frame(t):
    h = t.h; oak = "#d3b083"; dark = "#b98f60"; teal = "#2a7f7c"; H = 2.40; a = 0.80; t.foot = 0.14
    for s in (-1, 1):
        x = s * a; t.add(fine(lathe([(0, -0.25), (0.165, -0.25), (0.165, 0.06), (0.15, 0.09), (0, 0.095)], 12, colour("#d8cebb"), crease=30).at(x, 0, 0), 0.2), "concrete")
        t.stick((x, 0.05, 0), (x, H, 0), 0.12, 0.12, "timber", oak, 0.016, "#ecd2a4", up=(0, 0, 1), tone=0)
        for y, c in ((0.36, teal), (1.05, CORAL)):
            t.stick((x, y - 0.028, 0), (x, y + 0.028, 0), 0.132, 0.132, "painted", c, 0.006, "#e6cb9e", up=(0, 0, 1), tone=0)
        for z in (-1, 1):             # waves cut into the front and the back of the posts
            F = np.eye(3) if z > 0 else RY(math.pi)
            for y in (0.17, 0.235, 0.30):
                carved_wave(t, y - 0.012, 0.042, F, V(x, 0, z * 0.0605), 0.012, 1, CREAM, 0.026)
        # a brace, bent like a rib
        P = [(s * (a - 0.03), 1.62, 0), (s * (a - 0.09), 1.90, 0), (s * (a - 0.24), 2.13, 0), (s * (a - 0.46), 2.24, 0)]; P = smoothline(P, 5); t.add(sweep(P, box_profile(0.062, 0.062, 0.010), colour(dark), carry=False), "timber", along=(s, 1, 0)); t.add(aim(lathe([(0, 0), (0.014, 0), (0.012, 0.007), (0, 0.009)], 8, colour("#5a3a22")), (s * (a - 0.055), 1.76, 0.032), (s * (a - 0.055), 1.76, 1)), "timber")
        rope_ring(t, x, 1.40, 0, 0.082, 4, 0.0125, "#efe0ba", 0.05); t.tube(smoothline([(x + s * 0.05, 1.37, 0.085), (x + s * 0.055, 1.25, 0.10), (x + s * 0.045, 1.16, 0.095)], 4), 0.010, "rope", "#efe0ba", 5)
    t.stick((-a - 0.15, H - 0.10, 0), (a + 0.15, H - 0.10, 0), 0.115, 0.15, "timber", oak, 0.016, "#ecd2a4", tone=0)
    for s in (-1, 1):                 # the beam's ends, cut like a wave's lip
        t.add(aim(lathe([(0, 0), (0.05, 0), (0.05, 0.012), (0.03, 0.018), (0, 0.02)], 14, colour(CORAL)), (s * (a + 0.15), H - 0.10, 0), (s * 3, H - 0.10, 0)), "painted")
    # a small roof with a bend in it, shingles, teal ridge
    n = 11; prof = [(0.0, 2.735), (0.06, 2.67), (0.15, 2.595), (0.27, 2.535)]
    for s in (-1, 1):
        t.stick((s * a, H - 0.04, 0), (s * a, 2.66, 0), 0.07, 0.09, "timber", dark, 0.008, up=(0, 0, 1))
        for x in (-a, 0.0, a):
            t.stick((x, 2.69, 0.0), (x, 2.505, s * 0.23), 0.05, 0.045, "timber", dark, 0.007, up=(0, 1, 0))
        for r in range(3):
            (z0, y0), (z1, y1) = prof[r], prof[r + 1]; z1 += 0.015; y1 -= 0.010
            for i in range(n):
                x = -0.93 + 1.86 * (i + 0.5 + (0.25 if r % 2 else 0.0) - (0.12 if r % 2 else 0)) / n; up = V(0, 1, 0); lift = 0.012 + 0.010 * (2 - r) + h.g(0.0015); t.stick((x, y0 + lift, s * z0), (x + h.g(0.003), y1 + lift, s * (z1 + h.g(0.004))), 0.162, 0.014, "timber", h.tone(colour("#c49a68" if h.u() < 0.8 else "#a98458"), 0.14), 0.003, up=(0, 1, 0))
    t.stick((-0.97, 2.765, 0), (0.97, 2.765, 0), 0.05, 0.045, "painted", teal, 0.012, "#e6cb9e", tone=0); [t.add(ball(0.036, colour(CORAL), sides=12, rings=8, at=(s * 0.985, 2.77, 0)), "painted", gloss=0.35) for s in (-1, 1)]
    # the iron the bell hangs in, and two small lanterns
    t.stick((-0.07, 2.215, 0), (0.07, 2.215, 0), 0.05, 0.02, "metal", "#22302e", 0.004, tone=0); [t.stick((s * 0.055, 2.215, 0), (s * 0.055, 2.165, 0), 0.016, 0.03, "metal", "#22302e", 0.003, tone=0) for s in (-1, 1)]; t.rod((-0.075, 2.18, 0), (0.075, 2.18, 0), 0.008, "metal", BRASS, 8, gloss=0.7)
    for s in (-1, 1):
        x = s * 0.46; t.tube([(x, 2.23, 0), (x, 2.155, 0)], 0.005, "metal", "#22302e", 5); lantern_head(t, 1.955, 0.48, 6, "#22302e", x=x)
    t.light(0, 2.0, 0.34)
    # pennants between the braces
    for s in (-1, 1):
        t.box(s * a - 0.065, s * a + 0.065, 0, 2.32, -0.065, 0.065); t.drum(0.165, -0.2, 0.09, "stone", sides=6, x=s * a)
    t.box(-a - 0.15, a + 0.15, 2.24, 2.37, -0.06, 0.06); t.hull([(x, y, z) for x in (-0.95, 0.95) for y, z in ((2.76, -0.02), (2.76, 0.02), (2.53, -0.28), (2.53, 0.28), (2.50, -0.26), (2.50, 0.26))], "wood")


@thing("route_bell_only")
def route_bell_only(t):
    t.foot = 0; bell_shape(t, 1.65, y=0.0, rope=0.14)


@thing("route_bell_frame")
def route_bell_frame(t):
    bell_frame(t)


@thing("route_bell")
def route_bell(t):
    bell_frame(t)
    with t.at(0, 2.18, 0):
        k = t.foot; t.foot = 0; bell_shape(t, 1.65, y=0.0, rope=0.14); t.foot = k


# ======================================================================
# making them, looking at them, listing them
# ======================================================================
def rows():
    """LIST as (section, about, [(name, size, solid, note)])."""
    out = []
    for line in LIST.strip("\n").split("\n"):
        if line.startswith("#"):
            a, _, b = line[1:].partition("|"); out.append((a.strip(), b.strip(), []))
        elif line.strip():
            c = [q.strip() for q in line.split("|")] + ["", "", ""]; out[-1][2].append(tuple(c[:4]))
    return out


def names():
    """Every name, in the order of the list; what the list only mentions ("also ...") comes after its elder."""
    first = [r[0] for s in rows() for r in s[2]]; out = []
    for n in first + [m for m in MAKE if m not in first]:
        if n in MAKE and n not in out:
            out.append(n)
    return out


def apart(parts):
    """
    What is painted on a thing lies a hair above it. The packed file keeps places to 2 mm in a thing longer than 2 m (0.5 mm in a shorter one), so
    a hair is nothing there: the two become one plane and flicker. So whatever lies too close over another face, looking the same way, is lifted off it
    until it is safe; and what lies on that, with it.
    """
    ps = [q for q in parts if len(q["t"])]
    if not ps:
        return 0
    n0 = np.cumsum([0] + [len(q["p"]) for q in ps]); p = np.concatenate([q["p"] for q in ps]).astype(float); n = np.concatenate([q["n"] for q in ps]); t = np.concatenate([q["t"] + o for q, o in zip(ps, n0)]); part = np.repeat(np.arange(len(ps)), [len(q["t"]) for q in ps])
    reach = (p.max(0) - np.floor(p.min(0) * 10) / 10).max(); step = 0.002 if reach > 1.95 else 0.0005
    comp = np.arange(len(p))          # the faces: what hangs together without a hard edge
    while True:
        m = comp[t].min(1); new = comp.copy(); np.minimum.at(new, t.ravel(), np.repeat(m, 3))
        if (new == comp).all():
            break
        comp = new
    N = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]); area = np.linalg.norm(N, axis=1); N /= np.maximum(area, 1e-15)[:, None]; good = area > 1e-9
    slant = np.abs(N).max(1) < 0.9995; need = step * np.where(slant, 1.9, 1.25)
    tri = np.repeat(np.nonzero(good)[0], 4); W = np.tile(np.array([(1, 1, 1), (8, 1, 1), (1, 8, 1), (1, 1, 8)], float) / (np.array([3, 10, 10, 10])[:, None]), (good.sum(), 1)); at = lambda q: (q[t[tri]] * W[:, :, None]).sum(1); C = at(p); D = N[tri]; r = kit.Rays(p, t); own = comp[t[tri, 0]]; rel = []
    for up in (-2e-5, 2.5e-4):        # just under itself; and, for those that lie in the very same plane, from above
        o = C + D * up; h = r.hit(o, -D); f = r.far(o, -D) - up; ok = h >= 0; hh = np.where(ok, h, 0); ok &= (comp[t[hh, 0]] != own) & ((N[hh] * D).sum(1) > 0.97) & (f < 5 * need[tri])
        ok &= (f > 1e-5) if up < 0 else (np.abs(f) <= 1e-5) & (part[hh] < part[tri])
        rel.append(np.stack([np.nonzero(ok)[0], hh[ok]], 1))
    rel = np.concatenate(rel); q = p.copy(); many = set()
    # only what is flat, or lies on its neighbour all the way round (a painted band): two ropes that touch are not one on top of the other
    k = len(p); way = np.zeros((k, 3)); np.add.at(way, comp[t[:, 0]], N * area[:, None]); size = np.bincount(comp[t[:, 0]], area, k); near = np.bincount(own[np.unique(rel[:, 0])], minlength=k) / np.maximum(np.bincount(own, minlength=k), 1)
    fit = (np.linalg.norm(way, axis=1) > 0.6 * size) | (near > 0.6); rel = rel[fit[own[rel[:, 0]]]]; risen = np.zeros(k)
    for _ in range(8):
        if not len(rel):
            break
        i, h = rel.T; gap = ((at(q)[i] - q[t[h, 0]]) * N[h]).sum(1); lack = need[tri[i]] - gap; ok = lack > 1e-5
        if not ok.any():
            break
        lift = np.zeros(len(p)); np.maximum.at(lift, own[i[ok]], lack[ok]); lift = np.minimum(lift, 5 * step - risen); risen += lift; many |= set(own[i[ok]].tolist()); q += n * lift[comp][:, None]
    for w, a, b in zip(ps, n0, n0[1:]):
        w["p"] = q[a:b].astype(w["p"].dtype)
    return len(many)


def daylight(d):
    """
    The kit stands each loose thing alone on a floor and asks every corner how much sky it sees. In a narrow place that goes wrong twice:
    a corner that is buried in the next piece (the frame in its hole) sees nothing and drags its whole face to black, and pale sides that
    stand close together send each other light, which is not reckoned. So: ask a little way in from the corner, along the face, and
    give back a part of what is missing; not where no sky comes at all (inside a cupboard, behind a dark window).
    """
    pure = d.light; at = [0]

    def light(p, n, *a, **kw):
        ps = []
        while not sum(len(q["p"]) for q in ps):   # the kit takes them in their order and leaves out the empty ones
            ps = [q for q in d.parts if q["group"] == at[0] % len(d.only)]; at[0] += 1
        move = []
        for q in ps:
            t = q["t"]; c = q["p"][t].mean(1); s = np.zeros_like(q["p"], float); m = np.zeros(len(s))
            for j in range(3):
                np.add.at(s, t[:, j], c); np.add.at(m, t[:, j], 1)
            v = s / np.maximum(m, 1)[:, None] - q["p"]; v[m == 0] = 0; v -= (v * q["n"]).sum(1, keepdims=True) * q["n"]
            move.append(v * np.minimum(0.04 / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9), 0.5))
        sky, lamp = pure(p + np.concatenate(move), n, *a, **kw)
        return sky + 0.28 * (1 - sky) * np.clip(sky / 0.16, 0, 1), lamp

    d.light = light


def build(only=None):
    d = District("props"); d.only = only or names(); d.things = {}; made = {}
    for k, n in enumerate(d.only):
        f, a = MAKE[n]; t = T(d, k, n); f(t, **a); made[n] = t
        if t.fab:
            d.things[n] = {"points": [round(float(v), 3) for v in np.concatenate(t.pts).ravel()], "faces": np.concatenate(t.fcs).ravel().tolist(), "fabric": t.fab}
    by = [[] for _ in d.only]
    for q in d.parts:
        by[q["group"]].append(q)
    d.lifted = {n: apart(q) for n, q in zip(d.only, by)}; daylight(d)
    return d, made


def counted(d):
    n = np.zeros(len(d.only), int)
    for q in d.parts:
        n[q["group"]] += len(q["t"])
    return n


def hole_of(n):
    """How big a hole in the wall that thing is made for, and what shape."""
    if n.startswith("window") and "_flat" not in n and n != "window_box":
        k = n.split("_")[1]; return (*HOLE[k], k)
    if n.startswith("door_") and "_flat" not in n and n not in ("door_leaf",):
        return {"double": (1.6, 2.3, "tall"), "garage": (2.6, 2.3, "tall")}.get(n.split("_")[1], (1.0, 2.15, "tall"))
    return None


def row(d, made, path, gap=0.35, night=False, wall=False, cam=None, size=(960, 540), samples=24, width=None, floor="#cbb894", fov=40.0, yaw=0.0, label=False):
    """The things stood side by side on a floor (and against a wall), as somebody sees them who is 1.6 m tall."""
    import look as painter
    s = District("row"); s.parts = []; at = {}; holes = {}; x = 0.0; rows_ = [[]]; W = width or 1e9; high = 0.0
    for k, n in enumerate(d.only):
        t = made[n]; w = t.hi[0] - t.lo[0]
        if x + w > W and rows_[-1]:
            rows_.append([]); x = 0.0
        rows_[-1].append((k, n, x - t.lo[0])); x += w + gap
    z = 0.0; R = RY(yaw)
    for r in rows_:
        L = max(q[2] + made[q[1]].hi[0] for q in r); deep = max(made[q[1]].hi[2] for q in r) - min(made[q[1]].lo[2] for q in r)
        for k, n, x in r:
            t = made[n]; hang = 0.0
            if n.startswith(("awning", "lamp_wall", "lamp_string", "washing", "bunting", "hammock")) and n != "hammock_posts" or n in ("balcony_iron_16", "balcony_iron_26", "balcony_wood_16", "balcony_wood_26", "sign_bracket", "sign_hang", "ceiling_fan", "lamp_hang", "lantern_hang", "wetsuit", "fish_scales", "fender_tyre", "flag", "route_bell_only", "lifebuoy", "picture_a", "picture_b", "picture_c", "letter_box_wall", "board_arms"):
                hang = {"b": 1.1}.get(n[0], 2.7) if not n.startswith(("picture", "life", "letter", "board")) else 1.5
                hang = 2.5 if n.startswith("bunting") else hang
            if n.startswith("window"):
                hang = 0.95 if n != "window_box" else 0.65
            if n.startswith("shutters"):
                hang = 0.95
            o = V(x - L / 2, hang, z)
            if hole_of(n):
                holes[n] = (o[0], o[1])
            at[n] = R @ V((t.lo[0] + t.hi[0]) / 2, t.lo[1], t.hi[2]) + o
            for q in d.parts:
                if q["group"] == k:
                    c = dict(q); c["p"] = q["p"] @ R.T + o; c["n"] = q["n"] @ R.T; s.parts.append(c)
            for q in t.lights:
                s.lamp(V(*q) + o, power=0.8)
            high = max(high, t.hi[1] + hang)
        z += deep + gap * 2 + 0.6
    L = max(max(q[2] + made[q[1]].hi[0] for q in r) for r in rows_)
    s.add(kit.slab(-L / 2 - 12, L / 2 + 12, -0.3, -0.002, -6, z + 40, colour(floor)), "concrete", longest=30)
    if wall:                          # with the holes that the windows and doors are made for
        x = -L / 2 - 12; c = colour("#e9d3a4" if wall is True else wall); part = lambda q: s.add(plate([(u, v, -0.001) for u, v in q], (0, 0, 1), c), "plaster", longest=30)
        for n, (ox, oy) in sorted(holes.items(), key=lambda q: q[1][0]):
            w_, h_, kind = hole_of(n); e = edge_of(kind, w_, h_, 0.004, n.startswith("door")) + (ox, oy); top = oy + h_ + 0.5; x1, x2 = ox - w_ / 2 - 0.05, ox + w_ / 2 + 0.05; m = int(np.argmin(np.abs(e[:, 0] - ox) - e[:, 1] * 1e3 if kind in ("round", "arch") else np.abs(e[:, 0] - ox)))
            part([(x, 0), (x1, 0), (x1, 7), (x, 7)]); part([(x1, top), (x2, top), (x2, 7), (x1, 7)]); x = x2
            if n.startswith("door"):
                part([(x1, 0), (e[-1][0], 0), *[tuple(q) for q in e[::-1]][1:], (e[0][0], 0), (x2, 0), (x2, top), (x1, top)])
            else:                     # round a closed hole: a slit from its lowest point down
                k = int(np.argmin(e[:, 1] + np.abs(e[:, 0] - ox) * 1e-3)); r = np.roll(e, -k, 0)[::-1]; r = np.concatenate([r[-1:], r[:-1]]); a_ = r[0]; part([(x1, 0), (a_[0], 0), *[tuple(q) for q in r], (a_[0] + 1e-4, a_[1]), (a_[0] + 1e-4, 0), (x2, 0), (x2, top), (x1, top)])
        part([(x, 0), (L / 2 + 12, 0), (L / 2 + 12, 7), (x, 7)])
    if cam is None:
        tan = math.tan(math.radians(fov) / 2); dist = max((L + 0.3) / 2 / tan, (high + 0.15 + 0.3 * min(1.0, high)) / 2 / tan * size[0] / size[1]); cam = (L * 0.08, 1.65, deep * 0.5 + dist, 0, high * 0.47, 0)
    painter.look(s, cam[:3], cam[3:], path, size, samples, fov, (0.5, 0.62, 0.6), night, False, os.environ.get("DYNING_LAYERS"))
    if label:
        labelled(path, d, made, d.only, at, cam, size, fov)


HEAD = """
# The loose things: `d.put(NAME, (x, y, z), yaw, scale, tint)`

*From props (scripts/dyning/blender/props.py, which wrote this page: sizes are measured, not promised). The pictures are taken in the game's own light, each thing with its name under it.*

- Metres. **Foot on y = 0, the middle at x = z = 0, front to +z** (yaw 0 looks south, +z), unless its line says otherwise. Things on a wall: z = 0 is the face of the wall, and they come out towards +z. For a wall that faces a way w (radians, 0 = south, pi/2 = east): `yaw = w`.
- `tint` multiplies the thing's own colours. What is made to be tinted is white where it takes it, and dark (iron, rope, glass) where it should not. No tint: it looks finished as it is.
- *solid* is what he bumps into, stands on, vaults or bounces on; it comes along with the thing by itself. `-`: he goes through it. Number: how high its top is.
- *Light*: the thing glows there after dark but gives no light by itself; put your own `d.lamp(...)` at that place of it (turned and scaled with it). The game draws a glow in the air round every lamp, so keep it at the flame, not in front of it. A loose thing is lit by the lamps as if it were one point (0.6 over its foot): a strong lamp close to something big burns all of it white. For `jukebox`, `vending_machine` and `stove`, which shine by themselves: `power=0.3, size=0.1`.
- The two that everybody sees: `route_post` where a route begins (flag to +x, lamp to -x) and `route_bell` where it ends. They glow, and stand in the dark all the same without `d.lamp((x - 0.37, y + 2.38, z), power=0.9)` for a post and `d.lamp((x, y + 2.0, z + 0.34), power=1.0)` for a bell (yaw 0; the exact places are in their lines).
- `moped` is a real one: wherever it is put up he can get on it and drive off. `moped_flak` only stands there.
- Windows and doors: the plain name wants a hole in the wall, `NAME_flat` does not.
- Only yaw and one scale: nothing can be tipped. Scale 0.85 to 1.15 is safe; crates, barrels, steps and what is jumped on keep 1.
- Two of the same side by side show: turn them (yaw), mix them, change the scale a little, tint them a little differently (0.85 to 1.0).
- Want something that is not here? Add it here.
"""


SHEETS = [     # name, how it is looked at, what is on it (names, or rows of names)
    ("openings-1", dict(wall=True), "window_tall,window_small,window_round,window_arch,window_shop,window_tall_flat,window_small_flat,window_round_flat"),
    ("openings-2", dict(wall=True), "door_plain,door_panel,door_half,door_double,door_garage,door_plain_flat"),
    ("openings-3", dict(wall=True), "shutters_tall_open,shutters_tall_half,shutters_tall_shut,shutters_small_open,door_frame,door_leaf,doorstep"),
    ("openings-4", dict(wall=True), "balcony_iron_16,balcony_iron_26,balcony_wood_16,balcony_wood_26"),
    ("openings-5", dict(wall=True), "awning_24_coral,awning_36_sea,sign_bracket,sign_hang,sign_board_24,sign_board_12,window_box"),
    ("street-1", {}, "pot_geranium,pot_agave,pot_lemon,pot_fern,pot_palm,pot_herbs,pot_empty,pot_stack"),
    ("street-2", {}, "planter_wood,planter_stone,tree_ring,barrel_flowers,tomato_bed"),
    ("street-3", {}, "bench,bench_stone,bench_wood,table_cafe,table_wood,chair_bistro,chair_wood,chair_wicker,stool,stool_bar"),
    ("street-4", {}, "lamp_post,lamp_post_double,lamp_post_wood,parasol_open_coral,parasol_shut,blackboard,bin,bin_ash,letter_box"),
    ("street-5", {}, "fountain,fountain_wall,water_pump"),
    ("street-6", {}, "barrel,barrel_lying,barrel_half,crate,crate_oranges,crate_lemons,crate_greens,crate_bread,crate_fish,crate_bottles"),
    ("street-7", {}, "crate_stack,crate_big,crate_long,sack,sack_open,sacks,basket,basket_fruit,broom,bucket,watering_can,cat_bowl"),
    ("street-8", {}, "bicycle,moped,moped_flak,handcart,kick_scooter"),
    ("street-9", {}, "market_stall,clothes_rack,mirror,ladder_3,ladder_5"),
    ("roofs", {}, "aerial_a,aerial_b,dish,chimney_a,chimney_b,chimney_c,water_tank_low,roof_hatch,skylight,vent,solar_panel"),
    ("lines", {}, "washing_line_a,washing_line_b"),
    ("harbour-1", {}, "boat_row,boat_row_up,dinghy_trolley"),
    ("harbour-2", {}, "fish_boxes,net_heap,net_rack,buoy_ball,buoy_can,buoy_spar,anchor,bollard,rope_coil,oars"),
    ("harbour-3", {}, "lifebuoy_post,crab_pot,crab_pots,crane_hand,fuel_pump,mooring_post,fish_rack"),
    ("surf-1", {}, "board_rack_6,board_stand,wax_display,shaping_stand,board_blank,longboard_wheels,guitar,cool_box"),
    ("surf-2", {}, "hammock_posts,fire_ring,deck_chair,deck_chair_sea,lounger,towel,shower"),
    ("inside-1", {}, "counter_24,shelf_goods_a,shelf_goods_b,shelf_goods_c,shelf_goods_d,shelf_records"),
    ("inside-2", {}, "fridge,jukebox,bed,stove,desk,sewing_machine,dummy"),
    ("inside-3", {}, "sofa,armchair,rug_round,vending_machine"),
    ("table-1", {}, "till,coffee_machine,radio,record_player,tool_box"),
    ("table-2", {}, "cups,bottles,fruit_bowl,books,paint_tins,mic_desk,lantern_stand"),
    ("wall", dict(wall=True), "picture_a,picture_b,picture_c,letter_box_wall,lamp_wall,lifebuoy,board_arms,wetsuit,lamp_hang,ceiling_fan,lantern_hang,fish_scales"),
    ("wild-1", {}, "signpost,cairn,trunk_fallen,stone_lantern,tent,telescope,telescope_tripod,trail_sign"),
    ("wild-2", {}, "ruin_block_a,ruin_block_b,ruin_block_c,ruin_drum_a,ruin_drum_b,ruin_drum_c,parapet_3"),
    ("wild-3", {}, "reflector_post,km_stone,road_sign_bend,road_sign_wave,bus_stop,bus_shelter,guard_rail_4"),
    ("wild-4", {}, "gate_field,scarecrow,fog_bell,winch,generator,pigeon_loft,gas_bottle"),
    ("wild-5", {}, "bridge_posts,bridge_3,plank_path_3,flag,bunting_6"),
    ("routes", {}, "route_post,route_bell"),
]


def labelled(path, d, made, names_, where, cam, size, fov):
    """Writes each thing's name under it, into the picture."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(path).convert("RGB"); dr = ImageDraw.Draw(im); W, H = im.size; e, a = V(*cam[:3]), V(*cam[3:]); f = unit(a - e); r = unit(np.cross(f, UP)); u = np.cross(r, f); k = max(W, H) / 2 / math.tan(math.radians(fov) / 2); font = ImageFont.load_default(size=max(11, W // 90)); low = []
    for n in names_:
        q = where[n] - e; z = q @ f; x, y = W / 2 + q @ r / z * k, H / 2 - q @ u / z * k; w = dr.textlength(n, font=font); y = min(H - 16, y + 3); x = min(max(2, x - w / 2), W - w - 2)
        while any(abs(y - b) < 13 and x < c + 3 and x + w > a_ - 3 for a_, b, c in low):
            y += 13
        low.append((x, y, x + w)); dr.rectangle((x - 2, y - 1, x + w + 2, y + 13), fill=(28, 26, 24)); dr.text((x, y), n, fill=(255, 244, 220), font=font)
    im.save(path, quality=88)


def sheets(folder, only=None, samples=10, size=(1280, 640)):
    """A picture of every part of the list, with the names in it. A "|" between the names: another strip under it."""
    from PIL import Image
    os.makedirs(folder, exist_ok=True)
    for name, how, what in SHEETS:
        if only and name not in only:
            continue
        strips = what.split("|"); h = size[1] // len(strips); out = os.path.join(folder, name + ".jpg"); ims = []
        for w in strips:
            d, made = build([n for n in w.split(",") if n in MAKE]); row(d, made, out, 0.3 if len(strips) == 1 else 0.18, samples=samples, size=(size[0], h), label=True, fov=36.0, **how); ims.append(Image.open(out).convert("RGB"))
        if len(ims) > 1:
            im = Image.new("RGB", (size[0], h * len(ims))); [im.paste(q, (0, h * k)) for k, q in enumerate(ims)]; im.save(out, quality=88)
        print("sheet", name, flush=True)


def write_list(path, folder=None, got=None):
    """PROPS.md: what there is, how big it came out, what of it is solid, where its light goes."""
    folder = folder or os.path.join(os.path.dirname(os.path.abspath(path)), "props", "sheets"); d, made = got or build(); n = counted(d); out = [HEAD.strip(), ""]; pics = {s[0]: s[2].replace("|", ",").split(",") for s in SHEETS}
    for title, about, items in rows():
        out += [f"## {title}", ""] + ([about, ""] if about else []); mine = {r[0] for r in items}; seen = [k for k, v in pics.items() if len(mine & set(v)) * 2 >= len(v)]
        if seen:
            out += ["Pictures: " + ", ".join(f"`{os.path.join(folder, k + '.jpg')}`" for k in seen), ""]
        out += ["| name | wide x high x deep, m | from .. to (x; y; z) | solid | what it is |", "|---|---|---|---|---|"]
        for name, size, solid, note in items:
            if name not in made:
                continue
            t = made[name]; a, b = t.lo, t.hi; e = b - a; hole = f"hole {size.split(' hole')[0]}; all " if " hole" in size else ""; L = "".join(f" **Light ({x:g}, {y:g}, {z:g}).**" for x, y, z in np.round(np.array(t.lights).reshape(-1, 3), 2) + 0.0); out.append(f"| `{name}` | {hole}{e[0]:.2f} x {e[1]:.2f} x {e[2]:.2f} | {a[0]:.2f}..{b[0]:.2f}; {a[1]:.2f}..{b[1]:.2f}; {a[2]:.2f}..{b[2]:.2f} | {solid} | {note}{L} |")
        out.append("")
    listed = {r[0] for s in rows() for r in s[2]}; more = [q for q in made if q not in listed]
    out += ["## The same in other colours, or never lit", "", ", ".join(f"`{q}`" for q in more), ""]
    tmp = path + ".tmp"; open(tmp, "w").write("\n".join(out)); os.replace(tmp, path); print(path, len(made), "things", int(n.sum()), "triangles")


def main():
    a = argparse.ArgumentParser(); a.add_argument("out", nargs="?"); a.add_argument("--only"); a.add_argument("--look"); a.add_argument("--night", action="store_true"); a.add_argument("--wall", action="store_true"); a.add_argument("--cam"); a.add_argument("--width", type=float); a.add_argument("--size", default="960x540"); a.add_argument("--samples", type=int, default=24); a.add_argument("--gap", type=float, default=0.35)
    a.add_argument("--list"); a.add_argument("--sheets"); a.add_argument("--fov", type=float, default=40.0); a.add_argument("--check", action="store_true"); a.add_argument("--yaw", type=float, default=0.0); a.add_argument("--finish", action="store_true"); o = a.parse_args()
    only = None
    if o.only and not o.sheets:
        import fnmatch
        only = [n for w in o.only.split(",") for n in (fnmatch.filter(names(), w) if "*" in w else [w])]
    if o.list:
        return write_list(o.list)
    if o.sheets:
        return sheets(o.sheets, set(o.only.split(",")) if o.only else None, o.samples)
    d, made = build(only); n = counted(d)
    if o.look or o.check:
        for k, q in enumerate(d.only):
            t = made[q]; print(f"{q:24s} {n[k]:6d} tris   {t.hi[0] - t.lo[0]:.2f} x {t.hi[1] - t.lo[1]:.2f} x {t.hi[2] - t.lo[2]:.2f}   x {t.lo[0]:.2f}..{t.hi[0]:.2f} y {t.lo[1]:.2f}..{t.hi[1]:.2f} z {t.lo[2]:.2f}..{t.hi[2]:.2f}  {len(t.fab)} hard")
    if o.look:
        row(d, made, o.look, o.gap, o.night, o.wall, None if not o.cam else [float(v) for v in o.cam.split(",")], tuple(int(v) for v in o.size.split("x")), o.samples, o.width, fov=o.fov, yaw=o.yaw); return
    if o.check:
        return
    out = o.out or kit.OUT; d.finish(out)
    lost = [q for s in rows() for q in [r[0] for r in s[2]] if q not in MAKE]
    if lost:
        print("in the list, not made:", ", ".join(lost))


if __name__ == "__main__":
    main()
