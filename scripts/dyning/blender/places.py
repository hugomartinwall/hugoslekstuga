"""
Dyning: what people left on the island, and two things the sea made.

    python scripts/dyning/blender/places.py [OUT_DIR]      (default public/dyning)

writes places.v1.glb: huts on stilts, the surf shack, the pier in pieces, a
canoe, a fishing boat, the marks, the arch, the wreck, the glass float in its
net, the lighthouse on its rock, a swing, and what hangs between posts.

Everything is authored as numbers in the game's own space: metres, x east,
y up, z towards the front, y = 0 where it meets the water or the sand.
Colour is in the vertices (linear albedo times soft occlusion), so a hut is
two or three draw calls and no textures. Blender (as a module) does the ray
casting for the occlusion and the decimation of the rocks.

Bytes: normals and colours are packed to 8 bits (KHR_mesh_quantization, which
three.js reads without a decoder); positions stay plain floats, so a mesh can
be instanced or merged without minding its node.

creatures.py borrows the kit in the first half of this file.
"""
import json
import math
import os
import struct
import sys

import bpy  # first: mathutils only exists once Blender does
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PUBLIC = os.path.normpath(os.path.join(HERE, "..", "..", "..", "public", "dyning"))
TAU = 2 * math.pi


# ======================================================================
# the kit
# ======================================================================

def lin(hexstr):
    """'#c9a562' as linear rgb: the picture is in our heads as sRGB, the file is linear."""
    h = hexstr.lstrip("#")
    s = np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)]) / 255.0
    return np.where(s <= 0.04045, s / 12.92, ((s + 0.055) / 1.055) ** 2.4)


def mix(a, b, t):
    a = np.asarray(a, float); b = np.asarray(b, float); t = np.asarray(t, float)
    if t.ndim and a.ndim and a.shape[-1] == 3 and t.shape[-1:] != (1,):
        t = t[..., None]
    return a + (b - a) * t


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


# ---------- noise: hashed lattices, so nothing depends on a library's generator ----------
def _hash(ix, iy, iz, seed):
    u = np.uint32
    with np.errstate(over="ignore"):
        h = ix.astype(np.int64).astype(u) * u(374761393) + iy.astype(np.int64).astype(u) * u(668265263)
        h = h + iz.astype(np.int64).astype(u) * u(2246822519) + u(seed & 0xFFFFFFFF) * u(3266489917)
        h = (h ^ (h >> u(15))) * u(2246822519)
        h = (h ^ (h >> u(13))) * u(3266489917)
        h = h ^ (h >> u(16))
    return h.astype(np.float64) / 4294967296.0


def vnoise(p, seed=0):
    """Value noise, -1..1."""
    p = np.asarray(p, float)
    i = np.floor(p); f = p - i
    f = f * f * f * (f * (f * 6 - 15) + 10)
    x, y, z = i[..., 0], i[..., 1], i[..., 2]
    out = 0
    for dx in (0, 1):
        wx = f[..., 0] if dx else 1 - f[..., 0]
        for dy in (0, 1):
            wy = f[..., 1] if dy else 1 - f[..., 1]
            for dz in (0, 1):
                wz = f[..., 2] if dz else 1 - f[..., 2]
                out = out + wx * wy * wz * _hash(x + dx, y + dy, z + dz, seed)
    return out * 2 - 1


def fbm(p, octaves=4, seed=0, gain=0.5):
    p = np.asarray(p, float); out = 0; amp = 1; tot = 0
    for o in range(octaves):
        out = out + amp * vnoise(p * 2 ** o + 17.3 * o, seed + o * 101)
        tot += amp; amp *= gain
    return out / tot


# ---------- geometry ----------
class Geo:
    """A bit of surface: points, normals, colours, wind, triangles, one material."""

    def __init__(self, p, t, n, c, m="wood", w=None, uv=None, whole=False):
        self.p = np.asarray(p, float).reshape(-1, 3)
        k = len(self.p)
        self.t = np.asarray(t, int).reshape(-1, 3)
        self.n = unit(np.broadcast_to(np.asarray(n, float), (k, 3)).copy())
        self.c = np.broadcast_to(np.asarray(c, float), (k, 3)).copy()
        self.w = np.zeros((k, 2)) if w is None else np.broadcast_to(np.asarray(w, float), (k, 2)).copy()
        self.uv = np.zeros((k, 2)) if uv is None else np.asarray(uv, float)
        self.e = np.zeros(k)  # how far off the surface its occlusion is measured, over the usual hair's breadth
        self.kin = np.zeros(k, int)  # points of one number are one thing, though no triangle joins them (see ties)
        self.m = m
        self.whole = whole  # one cloth: all its triangles turn together, never one by one
        self.wind_up()

    def wind_up(self):
        """Turn every triangle to face the way its normals say, and drop the flat ones."""
        a, b, c = (self.p[self.t[:, i]] for i in range(3))
        f = np.cross(b - a, c - a)
        ok = np.linalg.norm(f, axis=1) > 1e-10
        self.t = self.t[ok]; f = f[ok]
        side = np.einsum("ij,ij->i", f, self.n[self.t].sum(1)); flip = np.full(len(side), side.sum() < 0) if self.whole else side < 0
        self.t[flip] = self.t[flip][:, ::-1]

    def copy(self):
        g = Geo.__new__(Geo)
        g.p, g.t, g.n, g.c, g.w, g.uv, g.e, g.kin, g.m, g.whole = (self.p.copy(), self.t.copy(), self.n.copy(), self.c.copy(), self.w.copy(), self.uv.copy(), self.e.copy(), self.kin.copy(), self.m, self.whole)
        return g

    def xf(self, M, t=(0, 0, 0)):
        M = np.asarray(M, float)
        self.p = self.p @ M.T + np.asarray(t, float)
        self.n = unit(self.n @ np.linalg.inv(M))
        if np.linalg.det(M) < 0:
            self.t = self.t[:, ::-1]
        return self

    def at(self, x=0, y=0, z=0):
        self.p = self.p + np.array([x, y, z], float)
        return self


def join(geos):
    """Geos of one material as one."""
    g = geos[0].copy(); off = 0; ts = []; g.whole = False
    for q in geos:
        ts.append(q.t + off); off += len(q.p)
    for k in ("p", "n", "c", "w", "uv", "e"):
        setattr(g, k, np.concatenate([getattr(q, k) for q in geos]))
    kin = []; top = 0
    for q in geos:   # two heaps of rock each count their own columns from one
        kin.append(np.where(q.kin > 0, q.kin + top, 0)); top = max(top, int(kin[-1].max(initial=0)))
    g.kin = np.concatenate(kin)
    g.t = np.concatenate(ts)
    return g


class Piece:
    """One named thing: a bag of Geos."""

    def __init__(self):
        self.g = []

    def add(self, *things):
        for q in things:
            if q is None:
                continue
            if isinstance(q, Piece):
                self.g += q.g
            elif isinstance(q, (list, tuple)):
                self.add(*q)
            else:
                self.g.append(q)
        return self

    def xf(self, M, t=(0, 0, 0)):
        for q in self.g:
            q.xf(M, t)
        return self

    def copy(self):
        o = Piece(); o.g = [q.copy() for q in self.g]
        return o

    def merged(self):
        by = {}
        for q in self.g:
            by.setdefault(q.m, []).append(q)
        self.g = [join(v) for v in by.values()]
        return self

    def tris(self):
        return sum(len(q.t) for q in self.g)


def rot(axis, a):
    x, y, z = unit(np.asarray(axis, float)); c, s = math.cos(a), math.sin(a); C = 1 - c
    return np.array([[c + x * x * C, x * y * C - z * s, x * z * C + y * s],
                     [y * x * C + z * s, c + y * y * C, y * z * C - x * s],
                     [z * x * C - y * s, z * y * C + x * s, c + z * z * C]])


RX = lambda a: rot((1, 0, 0), a)
RY = lambda a: rot((0, 1, 0), a)
RZ = lambda a: rot((0, 0, 1), a)


def frames(path, up=(0, 1, 0), carry=True):
    """A side and an up for each point of a path, turned as little as possible on the way."""
    path = np.asarray(path, float); k = len(path)
    t = np.empty_like(path)
    t[1:-1] = path[2:] - path[:-2]; t[0] = path[1] - path[0]; t[-1] = path[-1] - path[-2]
    t = unit(t)
    up = np.asarray(up, float)
    if abs(np.dot(unit(up), t[0])) > 0.97:
        up = np.array([0.0, 0.0, 1.0]) if abs(t[0][2]) < 0.9 else np.array([1.0, 0, 0])
    S = np.empty_like(path); U = np.empty_like(path); u = up
    for i in range(k):
        s = unit(np.cross(u if carry else up, t[i])); S[i] = s; U[i] = np.cross(t[i], s); u = U[i]
    return t, S, U


def box_profile(w, h, ch):
    """A plank's section. Four flat faces share their edge points with the chamfers between them,
    so eight points shade like a rounded board."""
    a, b = w / 2, h / 2; ch = min(ch, a * 0.9, b * 0.9)
    P = [(a, -b + ch), (a, b - ch), (a - ch, b), (-a + ch, b), (-a, b - ch), (-a, -b + ch), (-a + ch, -b), (a - ch, -b)]
    N = [(1, 0), (1, 0), (0, 1), (0, 1), (-1, 0), (-1, 0), (0, -1), (0, -1)]
    return np.array(P, float), np.array(N, float)


def tube_profile(r, sides, squash=1.0, turn=0.0):
    a = np.arange(sides) / sides * TAU + turn
    P = np.stack([np.cos(a) * r, np.sin(a) * r * squash], 1)
    return P, unit(np.stack([np.cos(a), np.sin(a) / squash], 1))


def sweep(path, prof, col, m="wood", scale=1.0, up=(0, 1, 0), cap=(True, True), open_=False, w=None, carry=True):
    """Draw a section along a path. col: one colour, one per ring, or (rings, points, 3)."""
    path = np.asarray(path, float); P, N = prof; k, q = len(path), len(P)
    t, S, U = frames(path, up, carry)
    sc = np.asarray(scale, float)
    sc = np.broadcast_to(sc if sc.ndim == 2 else np.repeat(np.atleast_1d(sc)[:, None], 2, 1) if sc.ndim else np.full((1, 2), float(sc)), (k, 2))
    p = path[:, None] + S[:, None] * (P[None, :, 0] * sc[:, :1])[..., None] + U[:, None] * (P[None, :, 1] * sc[:, 1:])[..., None]
    n = S[:, None] * N[None, :, :1] + U[:, None] * N[None, :, 1:]
    # the end of something thin borrows the points of its last ring, tipped outwards a little: nobody can tell, and it is half the bytes
    thin = np.abs(P).max(0).min() * sc.min() < 0.055
    # a taper tips the normals along the path
    L = np.maximum(np.linalg.norm(np.gradient(path, axis=0), axis=1), 1e-6)
    r = np.abs(P).max() * sc.mean(1)
    n = n - t[:, None] * (np.gradient(r) / L)[:, None, None]
    if thin:
        n = unit(n)
        n[0] = n[0] - t[0] * (0.35 if cap[0] else 0); n[-1] = n[-1] + t[-1] * (0.35 if cap[1] else 0)
    c = np.asarray(col, float)
    c = np.broadcast_to(c if c.ndim == 3 else c[:, None] if c.ndim == 2 else c[None, None], (k, q, 3))
    i = np.arange(k - 1)[:, None] * q; j = np.arange(q - 1 if open_ else q)[None]; j2 = (j + 1) % q
    a, b, d, e = i + j, i + j2, i + q + j2, i + q + j
    tri = np.concatenate([np.stack([a, b, d], -1).reshape(-1, 3), np.stack([a, d, e], -1).reshape(-1, 3)])
    wd = None if w is None else np.repeat(np.broadcast_to(np.asarray(w, float), (k, 2))[:, None], q, 1).reshape(-1, 2)
    if thin:
        fan = np.array([[0, x, x + 1] for x in range(1, q - 1)]); tri = np.concatenate([tri] + ([fan] if cap[0] else []) + ([fan + (k - 1) * q] if cap[1] else [])); cap = (False, False)
    out = [Geo(p.reshape(-1, 3), tri, n.reshape(-1, 3), c.reshape(-1, 3), m, wd)]
    for end, on in ((0, cap[0]), (-1, cap[1])):
        if on:
            f = np.array([[0, x, x + 1] for x in range(1, q - 1)])
            out.append(Geo(p[end], f, -t[0] if end == 0 else t[-1], c[end], m, None if w is None else np.broadcast_to(np.asarray(w, float), (k, 2))[end]))
    return join(out)


def beam(a, b, w, h, col, m="wood", ch=0.018, segs=1, up=(0, 1, 0), bow=0.0, cap=(True, True), taper=None):
    """A sawn board from a to b, w wide and h thick."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    s = np.linspace(0, 1, segs + 1)[:, None]
    path = a + (b - a) * s
    if bow:
        path = path + np.asarray(up, float) * (bow * 4 * s * (1 - s))
    return sweep(path, box_profile(w, h, ch), col, m, 1.0 if taper is None else np.interp(s[:, 0], [0, 1], taper), up, cap, carry=False)


def pole(a, b, r, col, m="wood", sides=7, segs=2, wob=0.0, seed=0, taper=(1, 1), cap=(True, True), w=None):
    """A round pole that grew, rather than one that was turned."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    s = np.linspace(0, 1, segs + 1)
    path = a + (b - a) * s[:, None]
    if wob:
        off = np.stack([vnoise(np.stack([s * 2.3 + seed, s * 0 + q, s * 0], 1), seed + q) for q in (3, 7, 11)], 1)
        path = path + off * wob * np.sin(np.pi * np.clip(s, 0.04, 0.96))[:, None]
    return sweep(path, tube_profile(r, sides, turn=seed * 1.7), col, m, np.interp(s, [0, 1], taper), cap=cap, w=w)


def rope(path, r, col, sides=5, m="wood", cap=(False, False), w=None):
    return sweep(path, tube_profile(r, sides), col, m, cap=cap, w=w)


def sag(a, b, drop, k=8):
    """A line hung between two points."""
    a, b = np.asarray(a, float), np.asarray(b, float); s = np.linspace(0, 1, k + 1)[:, None]
    q = a + (b - a) * s; q[:, 1] -= drop * 4 * (s * (1 - s))[:, 0]
    return q


def lathe(prof, sides, col, m="wood", crease=35, a0=0.0, a1=TAU, squash=(1, 1)):
    """Turn (r, y) pairs about the y axis; creases sharper than `crease` degrees stay sharp.
    col: one colour, one per pair, or f(points, angles) -> colours."""
    pr = np.asarray(prof, float); d = np.diff(pr, axis=0)
    fn = unit(np.stack([d[:, 1], -d[:, 0]], 1))
    P, N, src, seg = [], [], [], []
    for i in range(len(pr)):
        before = fn[i - 1] if i > 0 else None; after = fn[i] if i < len(fn) else None
        if before is None or after is None:
            one = after if before is None else before
            P.append(pr[i]); N.append(one); src.append(i)
        elif np.dot(before, after) > math.cos(math.radians(crease)):
            P.append(pr[i]); N.append(unit(before + after)); src.append(i)
        else:
            P += [pr[i], pr[i]]; N += [before, after]; src += [i, i]
    P, N = np.array(P), np.array(N); k = len(P)
    full = abs(a1 - a0 - TAU) < 1e-6
    q = sides if full else sides + 1
    a = a0 + (a1 - a0) * np.arange(q) / sides
    p = np.stack([P[:, :1] * np.sin(a) * squash[0], np.repeat(P[:, 1:], q, 1), P[:, :1] * np.cos(a) * squash[1]], -1)
    n = np.stack([N[:, :1] * np.sin(a) / squash[0], np.repeat(N[:, 1:], q, 1), N[:, :1] * np.cos(a) / squash[1]], -1)
    if callable(col):
        c = col(p.reshape(-1, 3), np.tile(a, k)).reshape(k, q, 3)
    else:
        c = np.asarray(col, float); c = c[src][:, None] if c.ndim == 2 else c[None, None]
        c = np.broadcast_to(c, (k, q, 3))
    i = np.array([x for x in range(k - 1) if src[x] != src[x + 1]])[:, None] * q
    j = np.arange(q if full else q - 1)[None]; j2 = (j + 1) % q
    A, B, D, E = i + j, i + j2, i + q + j2, i + q + j
    tri = np.concatenate([np.stack([A, B, D], -1).reshape(-1, 3), np.stack([A, D, E], -1).reshape(-1, 3)])
    g = Geo(p.reshape(-1, 3), tri, n.reshape(-1, 3), c.reshape(-1, 3), m)
    # a profile written from the top down would come out inside out
    if np.ptp(pr[:, 1]) > 1e-6:
        q = g.p[g.t] - [0, pr[:, 1].mean(), 0]
        if np.einsum("ij,ij->", q[:, 0], np.cross(q[:, 1], q[:, 2])) < 0:
            g.n = -g.n; g.t = g.t[:, ::-1]
    return g


def ball(r, col, m="wood", sides=10, rings=6, at=(0, 0, 0), squash=(1, 1, 1)):
    a = np.linspace(-np.pi / 2, np.pi / 2, rings + 1)
    g = lathe(np.stack([np.cos(a) * r, np.sin(a) * r], 1), sides, col, m, crease=180)
    return g.xf(np.diag(squash), at)


def sheet(P, col, m="cloth", w=None, flip=False, uv=None, wrap=False):
    """A grid of points (a, b, 3) as a smooth surface."""
    P = np.asarray(P, float); a, b = P.shape[:2]
    if wrap:
        Q = np.concatenate([P[:, -1:], P, P[:, :1]], 1); dv = (Q[:, 2:] - Q[:, :-2])
    else:
        dv = np.gradient(P, axis=1)
    n = unit(np.cross(np.gradient(P, axis=0), dv)) * (-1 if flip else 1)
    i = np.arange(a - 1)[:, None] * b; j = np.arange(b if wrap else b - 1)[None]; j2 = (j + 1) % b
    A, B, D, E = i + j, i + j2, i + b + j2, i + b + j
    tri = np.concatenate([np.stack([A, B, D], -1).reshape(-1, 3), np.stack([A, D, E], -1).reshape(-1, 3)])
    c = np.asarray(col, float)
    if c.ndim == 3:
        c = c.reshape(-1, 3)
    return Geo(P.reshape(-1, 3), tri, n.reshape(-1, 3), c, m, None if w is None else np.asarray(w, float).reshape(-1, 2), None if uv is None else np.asarray(uv).reshape(-1, 2), whole=True)


def shade(p, t, angle=40.0):
    """Normals for a bare triangle soup: smooth over gentle bends, split at sharp ones.
    Returns points, triangles, normals (points are duplicated along the creases)."""
    p = np.asarray(p, float); t = np.asarray(t, int)
    e1, e2 = p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]
    f = np.cross(e1, e2); area = np.linalg.norm(f, axis=1); fu = f / np.maximum(area, 1e-12)[:, None]
    # corner angle weights keep long thin triangles from pulling the normal
    ang = np.empty((len(t), 3))
    for i in range(3):
        a = unit(p[t[:, (i + 1) % 3]] - p[t[:, i]]); b = unit(p[t[:, (i + 2) % 3]] - p[t[:, i]])
        ang[:, i] = np.arccos(np.clip((a * b).sum(1), -1, 1))
    order = np.argsort(t.ravel(), kind="stable"); vs = t.ravel()[order]
    start = np.searchsorted(vs, np.arange(len(p))); end = np.searchsorted(vs, np.arange(len(p)), side="right")
    cosA = math.cos(math.radians(angle)); cn = np.empty((len(t) * 3, 3))
    for v in range(len(p)):
        cs = order[start[v]:end[v]]
        if not len(cs):
            continue
        fs = fu[cs // 3]; wt = (ang.ravel()[cs] * area[cs // 3])[:, None]
        near = (fs @ fs.T) >= cosA
        cn[cs] = unit((near[:, :, None] * (fs * wt)[None]).sum(1))
    key = np.concatenate([t.reshape(-1, 1), np.round(cn * 64)], 1)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return p[t.ravel()[first]], inv.reshape(-1, 3), cn[first], t.ravel()[first]


# ---------- soft occlusion ----------
def hemisphere(n):
    """Cosine-spread directions about +z, a spiral: the same for every point, so neighbours agree."""
    i = np.arange(n) + 0.5; r = np.sqrt(i / n); a = i * math.pi * (3 - math.sqrt(5))
    return np.stack([r * np.cos(a), r * np.sin(a), np.sqrt(np.maximum(0, 1 - r * r))], 1)


def occlusion(p, n, solids, near=0.0, far=3.0, rays=40, lift=0.012):
    """1 in the open, 0 walled in. A hit counts for less the further away it is."""
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector
    vs = np.concatenate([s.p for s in solids]); ts = []; off = 0
    for s in solids:
        ts.append(s.t + off); off += len(s.p)
    tree = BVHTree.FromPolygons(vs.tolist(), np.concatenate(ts).tolist(), all_triangles=True)
    H = hemisphere(rays); out = np.ones(len(p))
    ref = np.where(np.abs(n[:, 1:2]) < 0.9, [[0.0, 1, 0]], [[1.0, 0, 0]])
    a = unit(np.cross(ref, n)); b = np.cross(n, a)
    for i in range(len(p)):
        D = H[:, :1] * a[i] + H[:, 1:2] * b[i] + H[:, 2:] * n[i]
        o = Vector(p[i] + n[i] * lift); got = 0.0
        for d in D:
            v = Vector(d)
            hit = tree.ray_cast(o + v * near if near else o, v, far)
            if hit[3] is not None:
                got += (1 - hit[3] / far) ** 1.3
        out[i] = 1 - got / rays
    return out


def unseen(piece, solids, rays=88):
    """Throw away what nobody can ever see: the ends of beams inside walls, the backs of boards against boards.
    A triangle stays if from any of a few points on it, any of `rays` directions leads out into the open.
    Points with a negative e are told to stay whatever the rays say: the dark inside a hut is seen through a very small hole."""
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector
    vs = np.concatenate([s.p for s in solids]); ts = []; off = 0
    for s in solids:
        ts.append(s.t + off); off += len(s.p)
    tree = BVHTree.FromPolygons(vs.tolist(), np.concatenate(ts).tolist(), all_triangles=True); H = hemisphere(rays); H = H[np.argsort(-H[:, 2])]; before = piece.tris()
    few = np.array([(1 / 3, 1 / 3, 1 / 3), (0.8, 0.1, 0.1), (0.1, 0.8, 0.1), (0.1, 0.1, 0.8)]); many = np.array([(a, b, 1 - a - b) for a in (0.04, 0.27, 0.5, 0.73, 0.92) for b in np.linspace(0.04, 0.96 - a, max(1, int(round((1 - a) * 5))))])
    for q in piece.g:
        if q.m in ("glass", "lamp"):
            continue
        P = q.p[q.t]; f = unit(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])); keep = (q.e[q.t] < 0).any(1); long = np.linalg.norm(P - P[:, [1, 2, 0]], axis=2).max(1) > 0.8; both = SURFACE.get(q.m, (0, 0, False))[2] and q.m != "rock"
        ref = np.where(np.abs(f[:, 1:2]) < 0.9, [[0.0, 1, 0]], [[1.0, 0, 0]]); a = unit(np.cross(ref, f)); b = np.cross(f, a)
        for i in np.nonzero(~keep)[0]:
            S = (many if long[i] else few) @ P[i]
            for sgn in ((1, -1) if both else (1,)):
                D = H[:, :1] * a[i] + H[:, 1:2] * b[i] + H[:, 2:] * f[i] * sgn; o = S + f[i] * (0.006 * sgn)
                for d in D:
                    v = Vector(d)
                    if any(tree.ray_cast(Vector(x), v, 80.0)[3] is None for x in o):
                        keep[i] = True; break
                if keep[i]:
                    break
        q.t = q.t[keep]
    return before - piece.tris()


# what light is left in a corner is warm: it came off wood and sand
CORNER = np.array([0.34, 0.27, 0.25])


def bake(piece, far=3.0, strength=1.0, ground=None, rays=40, soft=("thatch", "cloth", "leaf"), extra=(), cull=True):
    """Multiply soft occlusion into the colours. `ground`: a floor at that height also shuts out light."""
    piece.merged()
    solids = list(piece.g) + list(extra)
    if ground is not None:
        s = 60.0
        solids.append(Geo([(-s, ground, -s), (s, ground, -s), (s, ground, s), (-s, ground, s)], [(0, 1, 2), (0, 2, 3)], (0, 1, 0), (1, 1, 1)))
    if cull:  # not counting the ground: it may fall away under one corner
        unseen(piece, list(piece.g) + list(extra))
    for q in piece.g:
        if q.m in ("glass", "lamp"):
            continue
        # points that share a place and a way of facing share a value: the bake is a third of the work
        at = q.p + q.n * np.maximum(q.e, 0)[:, None]; key = np.round(np.concatenate([at * 200, q.n * 8], 1)).astype(np.int64)
        _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        near = 0.16 if q.m in soft else 0.0
        a = occlusion(at[first], q.n[first], solids, near, far, rays)
        b = occlusion(at[first], q.n[first], solids, near, far * 0.22, max(16, rays // 2)) if q.m not in soft else 1.0
        ao = (a * (0.45 + 0.55 * b))[inv.ravel()]
        ao = np.where(q.e < 0, 0.62, ao)  # rooms are lit by what is in them
        q.ao = ao
        dark = CORNER * 0.42
        q.c = q.c * (dark + (1 - dark) * (ao ** 1.15)[:, None]) ** strength
    return piece


# ---------- the file ----------
SURFACE = {
    # name: roughness, metallic, both sides, extra
    "wood": (0.86, 0.0, False, {}),
    "paint": (0.62, 0.0, False, {}),
    "rock": (0.93, 0.0, True, {}),  # both sides: a hair-crack between two columns then shows rock, not sky
    "rust": (0.78, 0.15, True, {}),
    "thatch": (1.0, 0.0, True, {}),
    "cloth": (0.9, 0.0, True, {}),
    "leaf": (0.75, 0.0, True, {}),
    "rope": (0.95, 0.0, False, {}),
    "lamp": (0.4, 0.0, False, {"emissiveFactor": [1.0, 0.56, 0.2]}),
    "glass": (0.06, 0.0, False, {"alphaMode": "BLEND", "alpha": 0.62}),
}
WINDY = {"thatch", "cloth", "leaf"}
FINE = {"glass"}


def write_glb(path, pieces, surface=SURFACE, second_uv=WINDY, fine=FINE, note="dyning", hung={}, short=lambda name: False):
    """pieces: {node name: Piece}. One mesh per node, one primitive per material. hung: {node: the node it is a child of}.
    short(name): this node's points go as 16-bit steps in a box of its own, a third less to fetch. A child without a name carries the mesh and
    undoes the steps, so the node keeps its name and its place, and whoever reads it through three's matrices sees no difference."""
    # one long view for each kind of data, not five for every mesh: the names of things weighed more than some of the things
    heaps = {}; accs, meshes, nodes, mats, where = [], [], [], [], {}

    def view(data, stride=None, target=34962):
        h = heaps.setdefault((stride, target), bytearray())
        while len(h) % 4:
            h.append(0)
        at = len(h); h.extend(data)
        return (stride, target), at

    def acc(v, ctype, count, kind, norm=False, lo=None, hi=None):
        a = dict(bufferView=v[0], componentType=ctype, count=count, type=kind)
        if v[1]:
            a["byteOffset"] = v[1]
        if norm:
            a["normalized"] = True
        if lo is not None:
            a["min"], a["max"] = lo, hi
        accs.append(a)
        return len(accs) - 1

    def material(m):
        if m not in where:
            rough, metal, both, more = surface[m]
            d = dict(name=m, pbrMetallicRoughness=dict(baseColorFactor=[1, 1, 1, more.get("alpha", 1)], metallicFactor=metal, roughnessFactor=rough))
            if both:
                d["doubleSided"] = True
            d.update({k: v for k, v in more.items() if k != "alpha"})
            where[m] = len(mats); mats.append(d)
        return where[m]

    stats = {}
    for name, piece in pieces.items():
        piece.merged(); prims = []; tri = 0; start = sum(map(len, heaps.values())); box = None
        if short(name):
            q = np.concatenate([g.p for g in piece.g]); lo = np.round(q.min(0), 4) - 1e-4; box = (lo, float(np.ceil((q.max(0) - lo).max() * 1e4 + 1) / 1e4) / 65535)
        for g in piece.g:
            wide = g.m in fine
            pos = np.round(g.p, 4).astype("<f4")
            if box:   # as floats still, so that all below is the same for both
                pos = np.clip(np.round((g.p - box[0]) / box[1]), 0, 65535).astype("<f4")
            up = unit(g.n); up[np.linalg.norm(up, axis=1) < 0.5] = (0, 1, 0)  # where two slopes meet head on they cancel, and a normal of nothing is NaN on the card
            nq = np.round(np.clip(up, -1, 1) * (32767 if wide else 127)).astype("<i2" if wide else "i1")
            cq = np.round(np.clip(g.c, 0, 1) * 255).astype("u1")
            two = second_uv is True or g.m in second_uv
            uq = np.round(np.clip(g.w, 0, 1) * 65535).astype("<u2") if two else np.zeros((len(pos), 0), "<u2")
            # one row per distinct vertex
            row = np.concatenate([pos.view("<u4").reshape(len(pos), 3).astype(np.int64), nq.astype(np.int64), cq.astype(np.int64), uq.astype(np.int64)], 1)
            _, first, inv = np.unique(row, axis=0, return_index=True, return_inverse=True)
            t = inv.ravel()[g.t]
            t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
            first, t = near_order(first, t); tri += len(t); t = np.concatenate([t, ties(t, g.kin[first])])
            pos, nq, cq, uq = pos[first], nq[first], cq[first], uq[first]; k = len(first)
            pad = np.zeros((k, 1), nq.dtype)
            if box:
                at = {"POSITION": acc(view(np.concatenate([pos, np.zeros((k, 1))], 1).astype("<u2").tobytes(), 8), 5123, k, "VEC3", lo=[int(x) for x in pos.min(0)], hi=[int(x) for x in pos.max(0)])}
            else:
                at = {"POSITION": acc(view(pos.tobytes(), 12), 5126, k, "VEC3", lo=[round(float(x), 4) for x in pos.min(0)], hi=[round(float(x), 4) for x in pos.max(0)])}
            at["NORMAL"] = acc(view(np.concatenate([nq, pad], 1).tobytes(), 8 if wide else 4), 5122 if wide else 5120, k, "VEC3", True)
            at["COLOR_0"] = acc(view(np.concatenate([cq, np.full((k, 1), 255, "u1")], 1).tobytes(), 4), 5121, k, "VEC4", True)
            if two:
                # nothing here is textured, so the first map would be dead weight: both names point at the one that matters
                at["TEXCOORD_0"] = at["TEXCOORD_1"] = acc(view(uq.tobytes(), 4), 5123, k, "VEC2", True)
            small = k < 65536
            ix = acc(view(t.astype("<u2" if small else "<u4").tobytes(), target=34963), 5123 if small else 5125, t.size, "SCALAR")
            prims.append(dict(attributes=at, indices=ix, material=material(g.m)))
        meshes.append(dict(primitives=prims))
        if box:
            nodes += [dict(name=name, children=[len(nodes) + 1]), dict(mesh=len(meshes) - 1, translation=[round(float(x), 4) for x in box[0]], scale=[box[1]] * 3)]
        else:
            nodes.append(dict(name=name, mesh=len(meshes) - 1))
        stats[name] = (tri, sum(map(len, heaps.values())) - start)
    place = {q["name"]: i for i, q in enumerate(nodes) if "name" in q}
    for child, parent in hung.items():
        nodes[place[parent]].setdefault("children", []).append(place[child])
    blob = bytearray(); views = []; order = {}
    for (stride, target), h in heaps.items():
        while len(blob) % 4:
            blob.append(0)
        v = dict(buffer=0, byteOffset=len(blob), byteLength=len(h), target=target)
        if stride:
            v["byteStride"] = stride
        order[(stride, target)] = len(views); views.append(v); blob.extend(h)
    for a in accs:
        a["bufferView"] = order[a["bufferView"]]
    doc = dict(asset=dict(version="2.0", generator=note), extensionsUsed=["KHR_mesh_quantization"], extensionsRequired=["KHR_mesh_quantization"],
               scene=0, scenes=[dict(nodes=[i for i, q in enumerate(nodes) if q.get("name", next(iter(hung), "")) not in hung])], nodes=nodes, meshes=meshes, materials=mats,
               accessors=accs, bufferViews=views, buffers=[dict(byteLength=len(blob))])
    while len(blob) % 4:
        blob.append(0)
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(js) + len(blob)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))
    for name, (tri, size) in stats.items():
        print(f"  {name:20s} {tri:6d} tris {size / 1024:7.1f} kB")
    print(f"{os.path.basename(path)}: {sum(s[0] for s in stats.values())} tris, {os.path.getsize(path) / 1024:.0f} kB")


def ties(t, kin):
    """Triangles of no size, one for every loose scrap of a thing that is one thing: kin says which, 0 for none.
    The game gives each scrap of mesh a tone and a grain of its own (render/island.ts): a column whose faces are loose from each other would be a patchwork."""
    up = list(range(len(kin)))

    def root(i):
        while up[i] != i:
            up[i] = up[up[i]]; i = up[i]
        return i
    for a, b, c in t.tolist():
        a = root(a); up[root(b)] = a; up[root(c)] = a
    head = {}; out = []
    for i, k in enumerate(kin.tolist()):
        if k > 0 and root(i) == i:
            if k in head:
                out.append((head[k], i, i))
            else:
                head[k] = i
    return np.array(out, int).reshape(-1, 3)


def near_order(first, t):
    """Number the vertices in the order the triangles meet them: kinder to a phone's vertex cache."""
    seen, idx = np.unique(t.ravel(), return_index=True)
    order = seen[np.argsort(idx, kind="stable")]
    new = np.full(len(first), -1); new[order] = np.arange(len(order))
    return first[order], new[t]


# ======================================================================
# what things are made of
# ======================================================================

PLANK = lin("#bf9a6c"); BLEACH = lin("#dcc49b"); BEAM = lin("#a07d57"); DARK = lin("#5f4631"); DRIFT = lin("#cdb48c")
BAMBOO = lin("#d9b873"); BAMBOO2 = lin("#b99458"); ROPE = lin("#d8bd8a"); IRON = lin("#4b3b34")
STRAW = lin("#e6c27c"); STRAW2 = lin("#c4964f"); STRAWOLD = lin("#a8875a"); STRAWROOT = lin("#6a4826")
TEAL = lin("#4fae9f"); CORAL = lin("#e26c50"); SUN = lin("#f0b848"); CREAM = lin("#f3e4c5"); SKY = lin("#7fbcd2")
RED = lin("#cc3f2c"); WHITE = lin("#f4ecdd"); PINK = lin("#ee8fa0"); GREEN = lin("#6f9a3e"); LEAFDARK = lin("#3f6d2f")
LAMP = lin("#ffd48a")


class Hand:
    """A seeded hand: each thing gets its own, so changing one leaves the others alone."""

    def __init__(self, seed):
        self.r = np.random.default_rng(seed); self.k = seed

    def u(self, a=0.0, b=1.0, n=None):
        return self.r.uniform(a, b, n)

    def g(self, s=1.0, n=None):
        return np.clip(self.r.standard_normal(n), -2.2, 2.2) * s

    def pick(self, xs):
        return xs[int(self.r.integers(len(xs)))]

    def tone(self, col, value=0.09, warm=0.035):
        """No two boards came off the same tree."""
        v = 1 + self.g(value); h = self.g(warm)
        return np.clip(np.asarray(col) * v * np.array([1 + h, 1.0, 1 - 1.4 * h]), 0, 1)

    def next(self):
        self.k += 1
        return self.k


def board_profile(w, h, ch=0.014):
    """A deck board: rounded where feet go, plain underneath, where only fish look."""
    a, b = w / 2, h / 2
    P = [(-a + ch, b), (a - ch, b), (a, b - ch), (a, -b), (-a, -b), (-a, b - ch)]
    N = [(0, 1), (0, 1), (1, 0), (0.6, -0.8), (-0.6, -0.8), (-1, 0)]
    # clockwise as the others are counter-clockwise; wind_up sorts it out
    return np.array(P, float), np.array(N, float)


def board(a, b, w, h, col, segs=1, up=(0, 1, 0), m="wood", ch=0.014, cap=(True, True), bow=0.0):
    a, b = np.asarray(a, float), np.asarray(b, float); s = np.linspace(0, 1, segs + 1)[:, None]
    path = a + (b - a) * s + np.asarray(up, float) * (bow * 4 * s * (1 - s))
    return sweep(path, board_profile(w, h, ch), col, m, 1.0, up, cap, carry=False)


def strip(a, b, w, h, col, out, m="wood"):
    """A strip of wood laid on something, its face looking `out`: no back, no ends, eight points."""
    x = w / 2; prof = np.array([(-x, -h / 2), (-x, h / 2), (x, h / 2), (x, -h / 2)]), unit(np.array([(-1.0, 0.15), (-0.42, 0.9), (0.42, 0.9), (1.0, 0.15)]))
    return sweep([a, b], prof, col, m, 1.0, out, (False, False), open_=True, carry=False)


def grain(hand, col, rings, amt=0.07):
    """A colour per ring, wandering a little along the board."""
    return np.clip(np.asarray(col)[None] * (1 + hand.g(amt, (rings, 1))), 0, 1)


def decking(hand, x0, x1, z0, z1, y, along="z", wide=0.24, thick=0.055, gap=0.022, ragged=0.07, cols=(PLANK, PLANK, BLEACH, DRIFT), step=2.2):
    """Boards side by side with daylight between them, none quite the same length."""
    out = []; lo, hi = (x0, x1) if along == "z" else (z0, z1); a, b = (z0, z1) if along == "z" else (x0, x1)
    n = max(1, round((hi - lo) / wide)); w = (hi - lo) / n
    for i in range(n):
        c = lo + (i + 0.5) * w; s, e = a - hand.u(0, ragged), b + hand.u(0, ragged); yy = y - thick / 2 + hand.g(0.006)
        k = max(1, round((e - s) / step)); col = grain(hand, hand.tone(hand.pick(cols), 0.10), k + 1)
        p, q = ((c, yy, s), (c, yy, e)) if along == "z" else ((s, yy, c), (e, yy, c))
        out.append(board(p, q, w - gap, thick, col, k))
    return out


def lash(at, axis, r, hand, wide=0.10, col=ROPE):
    """A few turns of rope where two poles cross."""
    s = np.array([-0.5, 0, 0.5]) * wide
    return sweep(np.asarray(at, float) + unit(np.asarray(axis, float)) * s[:, None], tube_profile(r * 1.03, 6), hand.tone(col, 0.08), "wood", np.array([1.04, 1.24, 1.04]), cap=(False, False))


def fringe(hand, U, V, n, drop, lift, fall, body, seed=0, sway=(0.06, 0.16), root=0.72, moss=0.0):
    """One ragged skirt of straw. U: its upper edge, tucked under something. V: where its lower edge
    lies. Both (k+1, 3), with normals n and the way loose straw hangs, fall.

    A saw's edge with every tooth its own length, and every point its own shade and its own slight
    turn: the light then runs down it in streaks, the way it does down straw."""
    k = len(U) - 1; side = unit(np.gradient(V, axis=0)); drop = np.broadcast_to(np.asarray(drop, float), (k + 1,)); lift = np.broadcast_to(np.asarray(lift, float), (k + 1,))
    mid = lambda a: (a[1:] + a[:-1]) / 2
    j = hand.g(0.13, k)[:, None] * np.linalg.norm(np.diff(V, axis=0), axis=1)[:, None]
    A = U + n * 0.02
    B = V + n * (lift * hand.u(0.75, 1.1, k + 1))[:, None] + fall * (drop * hand.u(0.10, 0.62, k + 1))[:, None]
    T = mid(V) + mid(side) * j + mid(n) * (mid(lift) * hand.u(0.8, 1.2, k))[:, None] + mid(fall) * (mid(drop) * hand.u(0.72, 1.25, k))[:, None]
    up = -fall
    nA = unit(n + side * hand.g(0.30, k + 1)[:, None]); nB = unit(n + side * hand.g(0.42, k + 1)[:, None] + fall * 0.30); nT = unit(mid(n) + mid(side) * hand.g(0.34, k)[:, None] + mid(fall) * 0.5)
    i = np.arange(k); a, b, t = i, k + 1 + i, 2 * (k + 1) + i
    tri = np.concatenate([np.stack([a, a + 1, t], 1), np.stack([a, t, b], 1), np.stack([a + 1, b + 1, t], 1)])
    age = 0.5 + 0.5 * fbm(V * 0.6, 3, seed + 5); slow = hand.g(0.06, k + 1)[:, None]
    base = mix(mix(STRAW2, STRAW, hand.u(0.15, 1.0, k + 1)), STRAWOLD, np.clip(age * 1.3 - 0.45, 0, 0.7)) * (1 + slow) * body
    if moss:
        base = mix(base, lin("#80893f"), np.clip(fbm(V * 0.8, 3, seed + 9) * 1.5 - 0.2 + moss * 0.5, 0, 0.6) * moss)
    cA = mix(base, STRAWROOT, root) * 0.72 * (1 + hand.g(0.10, k + 1))[:, None]; cB = base * (0.80 + hand.g(0.13, k + 1))[:, None]; cT = mid(base) * (1.12 + hand.g(0.15, k))[:, None]
    ph = np.concatenate([np.linspace(0, 1, k + 1)] * 2 + [mid(np.linspace(0, 1, k + 1))]) * 7 % 1.0
    W = np.stack([np.concatenate([np.zeros(k + 1), np.full(k + 1, sway[0]), np.full(k, sway[1])]), ph], 1)
    return Geo(np.concatenate([A, B, T]), tri, np.concatenate([nA, nB, nT]), np.clip(np.concatenate([cA, cB, cT]), 0, 1), "thatch", W)


def surface_at(S, u, v, e=1e-3):
    """A roof's point there, its sideways, its uphill and its outside."""
    u = np.asarray(u, float); v = np.asarray(v, float)
    side = unit(S(np.clip(u + e, 0, 1), v) - S(np.clip(u - e, 0, 1), v)); up = unit(S(u, v + e) - S(u, v - e)); n = unit(np.cross(up, side)); n = np.where(n[:, 1:2] < 0, -n, n)
    return S(u, v), side, up, n


def thatch(hand, S, courses, tooth=0.17, thick=0.13, hang=0.44, seed=0, moss=0.0, shell=None, under=True, lap=1.5, body=1.0):
    """Palm thatch over the surface S(u, v): v 0 at the eave, 1 at the ridge. Courses of fringe, each over the one below."""
    out = []; down = np.array([[0.0, -1.0, 0.0]])
    for c in range(courses):
        v0 = c / courses; v1 = min(1.0, (c + lap) / courses); first = c == 0
        L = np.linalg.norm(np.diff(S(np.linspace(0, 1, 9), np.full(9, v0)), axis=0), axis=1).sum(); k = max(2, int(round(L / tooth))); u = np.linspace(0, 1, k + 1)
        A, _, _, _ = surface_at(S, u, np.full(k + 1, v1)); B, _, up, n = surface_at(S, u, np.full(k + 1, v0))
        g = 0.6 if first else 0.15; fall = unit(-up * (1 - g) + down * g)
        out.append(fringe(hand, A, B, n, hang if first else thick * 0.8 + 0.12, thick, fall, body, seed, (0.30, 0.75) if first else (0.05, 0.15), moss=moss * (1.2 - v0)))
    if under:
        a, b = shell or ((2, 3) if courses < 4 else (3, 5)); U, V = np.meshgrid(np.linspace(0, 1, a + 1), np.linspace(-0.02, 1, b + 1)); Q, _, _, n = surface_at(S, U.ravel(), V.ravel())
        g = sheet((Q - n * 0.09).reshape(b + 1, a + 1, 3), STRAWROOT * 1.15, "thatch"); g.n = n; g.wind_up(); out.append(g)
    return out


def saddle(hand, line, left, right, reach=0.42, tooth=0.17, thick=0.2, seed=0, body=1.05):
    """What covers a hip or a ridge: straw laid over the line and hanging down both sides.
    line: points. left, right: for each point, the way down that side's slope."""
    line = np.asarray(line, float); L = np.linalg.norm(np.diff(line, axis=0), axis=1); s = np.concatenate([[0], np.cumsum(L)]); k = max(2, int(round(s[-1] / tooth))); t = np.linspace(0, s[-1], k + 1)
    at = lambda q: np.stack([np.interp(t, s, np.asarray(q, float)[:, i]) for i in range(3)], 1); P = at(line); a, b = unit(at(left)), unit(at(right)); top = unit(-(a + b)); out = []
    top = np.where(top[:, 1:2] < 0, -top, top)
    for d, o in ((a, b), (b, a)):
        n = unit(top + d * 0.55); out.append(fringe(hand, P + top * thick, P + d * reach + top * thick * 0.35, n, 0.20, thick * 0.35, d, body, seed, (0.05, 0.2), root=0.12))
    return out


def weather(piece, water=True, salt=0.35, seed=1, mats=("wood", "paint", "rope", "rock", "rust"), afloat=False):
    """Sun on what faces up, and the sea's marks near the waterline: a wet band, weed, a crust of barnacles.
    What floats has no tide: only a line of slime where it always sits."""
    for q in piece.g:
        if q.m not in mats:
            continue
        y = q.p[:, 1]; nz = fbm(q.p * 1.7, 3, seed); fine = fbm(q.p * 7.0, 2, seed + 3)
        if salt and q.m == "wood":
            t = smooth(0.35, 0.95, q.n[:, 1]) * (0.5 + 0.5 * nz) * salt * smooth(0.4, 1.4, y)
            q.c = mix(q.c, BLEACH * 1.05, np.clip(t, 0, 1))
        if afloat:
            yy = y + 0.02 * nz + 0.012 * fine
            q.c = q.c * mix(np.ones(3), np.array([0.62, 0.58, 0.52]), 1 - smooth(0.02, 0.13, yy)); q.c = mix(q.c, lin("#6b8438") * 0.45, smooth(0.045, 0.0, yy) * smooth(-0.5, -0.05, yy) * (0.55 + 0.4 * fine))
        elif water:
            yy = y + 0.07 * nz + 0.03 * fine
            wet = 1 - smooth(0.24, 0.60, yy)
            q.c = q.c * mix(np.ones(3), np.array([0.40, 0.36, 0.31]), wet)
            weed = smooth(0.34, 0.12, yy) * smooth(-3.0, -0.4, yy) * (0.75 + 0.35 * fine)
            q.c = mix(q.c, lin("#6b8438") * 0.55, np.clip(weed, 0, 1) * 0.85)
            q.c = mix(q.c, lin("#55705c") * 0.5, smooth(-0.5, -2.6, yy) * 0.8)
            crust = smooth(0.05, 0.45, fine + 0.3 * nz) * smooth(-0.9, -0.3, yy) * smooth(0.36, 0.1, yy)
            q.c = mix(q.c, lin("#d6cbb2") * 0.75, crust * 0.6)
    return piece


def lantern(hand, at, size=0.17, drop=0.35):
    """A ship's lantern: a lit glass in a small iron cage. `lamp` is the part that glows."""
    x, y, z = at; s = size; out = []; y = y - drop; iron = hand.tone(IRON, 0.05)
    if drop:
        out.append(rope([(x, y + drop, z), (x, y, z)], 0.013, ROPE * 0.8, 3))
    out.append(lathe([(0.0, 0.0), (s * 0.30, -s * 0.24), (s * 0.84, -s * 0.66), (0.0, -s * 0.74)], 6, lin("#a8763a"), crease=100).at(x, y, z))
    out.append(lathe([(s * 0.55, -s * 0.70), (s * 0.55, -s * 1.95)], 6, LAMP, "lamp", crease=80).at(x, y, z))
    out.append(lathe([(s * 0.60, -s * 1.92), (s * 0.74, -s * 1.95), (s * 0.70, -s * 2.15), (0.0, -s * 2.2)], 6, iron, crease=100).at(x, y, z))
    for i in range(3):
        a = i * TAU / 3 + 0.4; dx, dz = math.sin(a) * s * 0.70, math.cos(a) * s * 0.70
        out.append(rope([(x + dx, y - s * 0.6, z + dz), (x + dx, y - s * 1.98, z + dz)], 0.012, iron, 3))
    return out


def surfboard(hand, length=2.1, wide=0.52, thick=0.065, col=CREAM, stripe=None, nose=0.55, m="paint", ns=7, fins=True):
    """Lying on its belly: nose towards +z, deck up, middle at the origin."""
    s = np.linspace(0, 1, ns + 1); s = 0.5 - 0.5 * np.cos(np.pi * s); z = (s - 0.5) * length
    # outline: a rounded square tail, widest a little ahead of the middle, a drawn-out nose
    out = np.where(s < 0.53, (1 - (1 - np.clip(s / 0.53, 0, 1)) ** 2.4) * 0.72 + 0.28 * smooth(0, 0.04, s), (1 - np.clip((s - 0.53) / 0.47, 0, 1) ** (2.6 - nose)) ** 0.82)
    half = np.maximum(out * wide / 2, 0.012); th = thick * np.clip(np.sin(np.pi * np.clip(s * 0.96 + 0.02, 0, 1)) ** 0.45, 0.12, 1)
    rocker = 0.20 * np.clip((s - 0.45) / 0.55, 0, 1) ** 2.4 + 0.05 * np.clip((0.35 - s) / 0.35, 0, 1) ** 2
    ring = [(-1.0, 0.0), (-0.84, 0.38), (-0.12, 0.5), (0.12, 0.5), (0.84, 0.38), (1.0, 0.0), (0.72, -0.5), (-0.72, -0.5)]
    P = np.array([[(x * half[i], y * th[i] + rocker[i] * length * 0.42, z[i]) for x, y in ring] for i in range(ns + 1)])
    band = np.asarray(col)[None, None] * np.ones((ns + 1, len(ring), 1))
    if stripe is not None:
        band[:, 2:4] = stripe
        band[int(ns * 0.72):int(ns * 0.72) + 2] = stripe
    band[0] *= 0.8
    g = sheet(P, band, m, wrap=True)
    c = P.mean(1, keepdims=True); flip = np.einsum("ijk,ijk->", g.n.reshape(P.shape), P - c) < 0
    if flip:
        g.n = -g.n; g.wind_up()
    parts = [g]
    if fins:
        for x, zz, h in ((0, -0.44, 0.11), (-0.16, -0.36, 0.09), (0.16, -0.36, 0.09)):
            y = np.interp(zz * length, z, rocker) * length * 0.42 - thick * 0.4
            F = np.array([(x * wide * 1.4, y, zz * length + 0.05), (x * wide * 1.4, y, zz * length - 0.06), (x * wide * 1.5, y - h, zz * length - 0.10)])
            f = Geo(np.concatenate([F, F + [0.008, 0, 0]]), [(0, 1, 2), (3, 4, 5), (0, 1, 4), (0, 4, 3), (1, 2, 5), (1, 5, 4), (0, 2, 5), (0, 5, 3)], np.array([(-1, 0, 0)] * 3 + [(1, 0, 0)] * 3), DARK, m)
            parts.append(f)
    return join(parts)


# ======================================================================
# huts, and the parts huts share
# ======================================================================

def bamboo_wall(hand, a, b, y0, y1, holes=(), step=0.285, r=0.152, col=(BAMBOO, BAMBOO, BAMBOO2, PLANK), top=None):
    """Split canes side by side from a to b (x, z), their round side to the right of the way you walk.
    holes: (from, to, low, high), metres along it. top(s 0..1): a height, for a gable."""
    a, b = np.asarray(a, float), np.asarray(b, float); L = np.linalg.norm(b - a); d = (b - a) / L; n = max(1, int(round(L / step))); out = []
    side = np.array([-d[1], d[0]])
    prof = np.array([(-1.0, 0.0), (-0.55, 0.62), (0.55, 0.62), (1.0, 0.0)]) * r; pn = unit(np.array([(-0.9, 0.45), (-0.42, 0.9), (0.42, 0.9), (0.9, 0.45)]))
    for i in range(n):
        s = (i + 0.5) / n * L; q = a + d * s + side * hand.g(0.008); spans = [(y0, y1 if top is None else float(top(s / L)))]
        for f, t, lo, hi in holes:
            if f - 0.02 < s < t + 0.02:
                spans = [(y0, lo), (hi, spans[-1][1])]
        c = hand.tone(hand.pick(col), 0.11)
        for lo, hi in spans:
            if hi - lo > 0.06:
                # built by hand: a swept section would turn with the wall
                ys = (lo, hi); k = 2
                P = np.array([[(q[0] + d[0] * u + side[0] * v, yy, q[1] + d[1] * u + side[1] * v) for u, v in prof] for yy in ys])
                N = np.array([[(d[0] * u + side[0] * v, 0, d[1] * u + side[1] * v) for u, v in pn]] * k)
                tri = [(g * 4 + j, g * 4 + j + 1, g * 4 + 5 + j) for g in range(k - 1) for j in range(3)] + [(g * 4 + j, g * 4 + 5 + j, g * 4 + 4 + j) for g in range(k - 1) for j in range(3)]
                C = np.stack([c * 0.86, c * 0.98])[:, None] * np.ones((k, 4, 1))
                out.append(Geo(P.reshape(-1, 3), tri, N.reshape(-1, 3), C.reshape(-1, 3)))
    return out


def dark_room(x0, x1, y0, y1, z0, z1, col=lin("#4a3423")):
    """The inside, seen only through a door: dark walls facing in."""
    P = []; T = []; N = []
    for ax, (val, s) in [(0, (x0, 1)), (0, (x1, -1)), (2, (z0, 1)), (2, (z1, -1)), (1, (y1, -1))]:
        q = [(x0, x1), (y0, y1), (z0, z1)]; o = [i for i in range(3) if i != ax]; k = len(P)
        for u in (0, 1):
            for v in (0, 1):
                p = [0, 0, 0]; p[ax] = val; p[o[0]] = q[o[0]][u]; p[o[1]] = q[o[1]][v]; P.append(p); n = [0, 0, 0]; n[ax] = s; N.append(n)
        T += [(k, k + 1, k + 3), (k, k + 3, k + 2)]
    g = Geo(P, T, N, col); g.e[:] = -1; return g


WET = (-0.9, 0.22, 0.62)  # heights where anything standing in the sea changes colour


def stilts(hand, spots, top, foot, r=0.13, sides=6, brace=(), segs=3, thin=0.055):
    out = []
    for x, z, *t in spots:
        tp = t[0] if t else top; col = grain(hand, hand.tone(BEAM, 0.10), segs + 1, 0.08); lean = hand.g(0.05, 2); k = hand.u(0.9, 1.12)
        # rings where the colour has to change: under water, wet, dry
        a, b = np.array([x + lean[0], foot, z + lean[1]]), np.array([x, tp, z]); q = np.array([0, *((np.array(WET[1:]) - foot) / (tp - foot)), 1]) if foot < -1 else np.linspace(0, 1, 3)
        out.append(sweep(a + (b - a) * q[:, None], tube_profile(r * k, sides, turn=hand.u(0, 6)), np.resize(col, (len(q), 3)), "wood", np.interp(q, [0, 1], [1.12, 0.94]), cap=(False, tp > top)))
    for a, b in brace:
        out.append(pole(a, b, thin, grain(hand, hand.tone(BEAM, 0.1), 2), segs=1, sides=5, seed=hand.next(), cap=(False, False)))
    return out


def ladder(hand, top, foot, wide=0.62, rungs=9, r=0.045):
    """From a deck's edge down into the water. top and foot are the middle of each end."""
    top, foot = np.asarray(top, float), np.asarray(foot, float); d = unit(foot - top); side = unit(np.cross(d, (0, 1, 0))) * wide / 2; out = []
    for s in (-1, 1):
        out.append(pole(top + side * s - d * 0.85, foot + side * s, r, grain(hand, hand.tone(BAMBOO2, 0.1), 4), segs=3, sides=6, wob=0.03, seed=hand.next(), cap=(True, False)))
    for i in range(rungs):
        c = top + (foot - top) * ((i + 0.35) / rungs)
        out.append(pole(c - side * 1.22, c + side * 1.22, 0.032, hand.tone(BAMBOO, 0.12), segs=1, sides=5))
    return out


def railing(hand, pts, y, high=0.92, post=0.055, rail=0.038, each=1.9, mids=(0.5,)):
    """Posts and poles along a run of (x, z) points."""
    out = []
    for q, ((x0, z0), (x1, z1)) in enumerate(zip(pts[:-1], pts[1:])):
        L = math.hypot(x1 - x0, z1 - z0); n = max(1, round(L / each))
        for i in range(1 if q else 0, n + 1):
            t = i / n; x, z = x0 + (x1 - x0) * t, z0 + (z1 - z0) * t
            out.append(pole((x, y - 0.15, z), (x + hand.g(0.015), y + high + 0.07 + hand.g(0.02), z + hand.g(0.015)), post, hand.tone(BEAM, 0.1), segs=1, sides=5, seed=hand.next(), cap=(False, True)))
        for f in (*mids, 1.0):
            e = unit(np.array([x1 - x0, 0, z1 - z0])) * 0.12
            out.append(pole(np.array([x0, y + high * f + hand.g(0.02), z0]) - e, np.array([x1, y + high * f + hand.g(0.02), z1]) + e, rail, grain(hand, hand.tone(BAMBOO, 0.1), 3), segs=2, sides=5, wob=0.02, seed=hand.next()))
    return out


def curtain(hand, a, b, y0, y1, col, col2=None, folds=3, deep=0.05, rows=4, sway=0.55):
    """Cloth hung along a line from a to b (x, z): folded, freer the lower it gets."""
    a, b = np.asarray(a, float), np.asarray(b, float); d = b - a; L = np.linalg.norm(d); n = np.array([-d[1], d[0]]) / L; ph = hand.u(0, 6)
    s = np.linspace(0, 1, folds * 3 + 1); v = np.linspace(0, 1, rows + 1); P = np.zeros((len(v), len(s), 3)); C = np.zeros_like(P); W = np.zeros((len(v), len(s), 2))
    for i, t in enumerate(v):
        w = np.cos(s * folds * TAU) * deep * (0.55 + 0.6 * t)
        P[i, :, 0] = a[0] + d[0] * s + n[0] * w; P[i, :, 2] = a[1] + d[1] * s + n[1] * w; P[i, :, 1] = y1 - (y1 - y0) * t * (1 + 0.02 * np.sin(s * 9 + ph))
        k = np.asarray(col)[None] if col2 is None else np.where((np.floor(s * folds * 2 + 0.25).astype(int) % 2)[:, None] == 0, col, col2)
        C[i] = k * (0.9 + 0.12 * np.cos(s * folds * TAU)[:, None]) * (1.04 - 0.10 * t); W[i, :, 0] = t ** 1.5 * sway; W[i, :, 1] = s * 0.35
    return sheet(P, np.clip(C, 0, 1), "cloth", W)


def bloom(hand, P, T, N, C, W, at, d, r, col, w=(0, 0)):
    """Five broad petals and a yellow heart, added to lists that are being built."""
    q = len(P); c = hand.tone(col, 0.08); a = unit(np.cross(d, (0.3, 1, 0.2))); b = np.cross(d, a)
    P.append(at - d * r * 0.2); N.append(d); C.append(np.clip(mix(c, SUN, 0.75), 0, 1)); W.append(w)
    for j in range(5):
        for t, k, up, f in ((-0.46, 0.98, 0.18, 1.08), (0.40, 0.84, 0.02, 0.86)):  # each petal turned a little, like a propeller
            t += j * TAU / 5; v = a * math.cos(t) + b * math.sin(t); P.append(at + (v * k + d * up) * r); N.append(unit(d + v * 0.4)); C.append(np.clip(c * f, 0, 1)); W.append(w)
        k = q + 1 + j * 2; T.append((q, k, k + 1))


def bush(hand, at, size, leaves, flower=None, col=(GREEN, LEAFDARK, lin("#86ab48"))):
    """A loose ball of leaves, each a folded blade, with normals that point out of the ball."""
    P, T, N, C, W = [], [], [], [], []; at = np.asarray(at, float)
    for i in range(leaves):
        a = i * 2.39996 + hand.u(0, 0.4); e = hand.u(0.15, 1.35); d = np.array([math.cos(a) * math.cos(e), math.sin(e), math.sin(a) * math.cos(e)])
        L = size * hand.u(0.55, 1.0); w = L * hand.u(0.14, 0.20); side = unit(np.cross(d, (0, 1, 0.01))); tip = at + d * L - np.array([0, L * 0.28 * math.cos(e), 0]); mid = at + d * L * 0.55
        k = len(P); up = unit(np.cross(side, d)); up = up if up[1] > 0 else -up; c = hand.tone(hand.pick(col), 0.14)
        P += [at + d * L * 0.08, mid + side * w + up * w * 0.35, tip, mid - side * w + up * w * 0.35]; n = unit(d + np.array([0, 0.9, 0]))
        N += [n, unit(n + side * 0.5), n, unit(n - side * 0.5)]; C += [c * 0.58, c * 0.98, np.clip(c * 1.15, 0, 1), c * 0.98]; ph = hand.u(0, 1); W += [(0, ph), (0.35, ph), (0.8, ph), (0.35, ph)]
        T += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
        if flower is not None and i % 2 == 0:
            bloom(hand, P, T, N, C, W, at + d * L * hand.u(0.8, 1.05) + np.array([0, 0.03, 0]), unit(d + np.array([0, 0.4, 0.3])), size * 0.14, flower, (0.6, ph))
    return Geo(P, T, N, np.clip(C, 0, 1), "leaf", W)


def pot(hand, at, r=0.2, h=0.34, col=CORAL, plant=PINK, leaves=9, high=0.75):
    """A clay pot of something that flowers."""
    x, y, z = at
    return [lathe([(r * 0.68, 0), (r * 0.98, h * 0.6), (r * 0.86, h * 0.9), (r, h), (0, h * 0.93)], 8, hand.tone(col, 0.06), "paint", crease=50).at(x, y, z), bush(hand, (x, y + h * 0.95, z), high, leaves, flower=plant)]


def barrel(hand, at, r=0.29, h=0.78, col=BEAM):
    x, y, z = at; f = lambda t: r * (0.80 + 0.20 * math.sin(math.pi * (0.08 + 0.84 * t)) ** 0.8); pr, c = [], []; wood = hand.tone(col, 0.04)
    for t, iron in ((0.03, 1), (0.15, 1), (0.15, 0), (0.5, 0), (0.85, 0), (0.85, 1), (0.97, 1)):
        pr.append((f(t) + (0.008 if iron else 0), t * h)); c.append(IRON * 1.3 if iron else wood * (1.0 + 0.1 * math.sin(t * 9)))
    return lathe(pr + [(0, h * 0.94)], 9, np.array(c + [wood * 0.8]), crease=70).at(x, y, z)


def hole_run(holes, y, L):
    """The stretches of a wall, along its length, that are solid at height y."""
    runs = [(0.0, L)]
    for f, t, lo, hi in holes:
        if lo - 0.03 < y < hi + 0.03:
            runs = [r for s, e in runs for r in ((s, min(e, f)), (max(s, t), e))]
    return [(s, e) for s, e in runs if e - s > 0.25]


def framed_wall(hand, a, b, y0, y1, holes, shutter=TEAL, top=None, bands=(0.24, 0.8), **k):
    """A cane wall with its bands, door posts, window frames, and a shutter propped out over each window."""
    out = [bamboo_wall(hand, a, b, y0, y1, holes, top=top, **k)]; a, b = np.asarray(a, float), np.asarray(b, float); L = np.linalg.norm(b - a); d = (b - a) / L; o = np.array([-d[1], d[0]])
    at = lambda s, y, off=0.0: np.array([a[0] + d[0] * s + o[0] * off, y, a[1] + d[1] * s + o[1] * off]); d3, o3 = np.array([d[0], 0, d[1]]), np.array([o[0], 0, o[1]])
    for f in bands:
        y = y0 + (y1 - y0) * f
        for s, e in hole_run(holes, y, L):
            out.append(pole(at(s, y, 0.085), at(e, y, 0.085), 0.034, hand.tone(BAMBOO2, 0.08), segs=1, sides=5, cap=(False, False)))
    for f, t, lo, hi in holes:
        c = hand.tone(BEAM, 0.06); door = lo < y0 + 0.1
        for s in (f, t):
            out.append(strip(at(s, lo, 0.05), at(s, hi, 0.05), 0.12, 0.14, c, o3))
        out.append(strip(at(f - 0.14, hi + 0.05, 0.06), at(t + 0.14, hi + 0.05, 0.06), 0.13, 0.16, c, o3))
        if not door:
            out.append(strip(at(f - 0.12, lo, 0.08), at(t + 0.12, lo, 0.08), 0.08, 0.22, c, o3)); W = t - f; n = 3
            for i in range(n):
                p = at(f + (i + 0.5) / n * W, hi, 0.13)
                out.append(board(p, p + o3 * 0.60 + np.array([0, -0.36, 0]), W / n - 0.014, 0.03, hand.tone(shutter, 0.09), m="paint", cap=(False, True)))
            p = at((f + t) / 2 + W * 0.33, lo + 0.03, 0.14); out.append(pole(p, p + o3 * 0.50 + np.array([0, hi - lo - 0.36, 0]), 0.02, BAMBOO, segs=1, sides=4, cap=(False, False)))
    return out


def hip_roof(x0, x1, z0, z1, eave, ridge_y, rz0, rz1, flare=1.42, lift=0.24, rise=0.3):
    """The four sides of a swooping hipped roof, each as S(u, v)."""
    corners = {"front": ((x0, z1), (x1, z1)), "right": ((x1, z1), (x1, z0)), "back": ((x1, z0), (x0, z0)), "left": ((x0, z0), (x0, z1))}
    tops = {"front": ((0, rz1), (0, rz1)), "right": ((0, rz1), (0, rz0)), "back": ((0, rz0), (0, rz0)), "left": ((0, rz0), (0, rz1))}

    def side(k):
        (ax, az), (bx, bz) = corners[k]; (cx, cz), (dx, dz) = tops[k]

        def S(u, v):
            u = np.asarray(u, float); v = np.asarray(v, float); v1 = np.clip(v, 0, 1); f = np.where(v < 0, 1 - 1.5 * v, (1 - v1) ** flare)
            ex, ez = ax + (bx - ax) * u, az + (bz - az) * u; tx, tz = cx + (dx - cx) * u, cz + (dz - cz) * u
            top = ridge_y + rise * (abs(2 * u - 1) ** 2 if k in ("left", "right") else 1.0)
            y = eave + (top - eave) * v + lift * np.abs(2 * u - 1) ** 3 * (1 - v1) ** 2
            return np.stack([tx + (ex - tx) * f, y, tz + (ez - tz) * f], -1)
        return S
    return {k: side(k) for k in corners}


def hat(hand, roof, courses, tooth, hang=0.46, moss=0.35, seed=4, ridge=None, rafters=True, thick=0.13):
    """Thatch on all four sides of a hipped roof, its hips and its ridge covered."""
    out = []
    for k, S in roof.items():
        out.append(thatch(hand, S, courses, tooth, thick, hang, seed, moss))
        if rafters:
            for u in (0.15, 0.5, 0.85):
                q = S(np.full(3, u), np.linspace(-0.02, 0.45, 3)) - np.array([0, 0.17, 0]); out.append(sweep(q, tube_profile(0.05, 4), hand.tone(BAMBOO2 * 0.85, 0.1), cap=(True, False)))
    v = np.linspace(0.0, 0.985, 7); ones = np.ones(7)
    for a, ua, b, ub in (("front", 0.0, "left", 1.0), ("front", 1.0, "right", 0.0), ("back", 0.0, "right", 1.0), ("back", 1.0, "left", 0.0)):
        A, sa, _, _ = surface_at(roof[a], ones * ua, v); _, sb, _, _ = surface_at(roof[b], ones * ub, v)
        da = sa * (1 if ua < 0.5 else -1); db = sb * (1 if ub < 0.5 else -1)
        # straw falls: across the hip, and down it
        fall = -unit(np.gradient(A, axis=0)); out.append(saddle(hand, A - np.array([0, 0.03, 0]), unit(da + fall * 0.9), unit(db + fall * 0.9), 0.34, tooth * 1.4, thick * 1.55, seed))
    if ridge is not None:
        r = np.asarray(ridge, float); o = np.ones(len(r)); down = np.array([0, -1.6, 0])
        out.append(saddle(hand, r + np.array([0, -0.02, 0]), o[:, None] * (np.array([1.0, 0, 0]) + down), o[:, None] * (np.array([-1.0, 0, 0]) + down), 0.42, tooth, 0.16, seed))
        for i in range(0, len(r), 2):
            for s in (-1, 1):
                out.append(pole(r[i] + np.array([s * 0.12, 0.22, 0]), r[i] + np.array([-s * 0.34, -0.42, 0]), 0.026, hand.tone(BAMBOO2, 0.1), segs=1, sides=4, cap=(True, True)))
    return out


def hut_a(lod=0):
    """The small one: a square room under a tall swooping hat, a porch towards the water."""
    h = Hand(11); P = Piece(); y = 2.25
    roof = hip_roof(-3.35, 3.35, -3.45, 3.55, y + 1.62, y + 6.25, -0.75, 0.85)
    ridge = [(0, y + 6.25 + 0.3 * (2 * s - 1) ** 2, -0.95 + s * 2.0) for s in np.linspace(0, 1, 5)]
    if lod:
        P.add(hat(h, roof, 3, 0.95, ridge=ridge[::4], rafters=False, thick=0.18))
        P.add(beam((0, y - 0.05, -2.95), (0, y - 0.05, 5.0), 6.3, 0.14, PLANK, segs=3))
        for a, b in [((-2.2, 2.0), (2.2, 2.0)), ((2.2, 2.0), (2.2, -2.4)), ((2.2, -2.4), (-2.2, -2.4)), ((-2.2, -2.4), (-2.2, 2.0))]:
            P.add(sheet(np.array([[(a[0] + (b[0] - a[0]) * u, yy, a[1] + (b[1] - a[1]) * u) for u in (0, 0.5, 1)] for yy in (y, y + 1.2, y + 2.4)]), BAMBOO * 0.85, "wood", flip=True))
        P.add(sheet(np.array([[(-1.35, yy, 2.03), (-0.35, yy, 2.03)] for yy in (y, y + 1.9)]), DARK * 0.35, "wood", flip=True))
        P.add(stilts(h, [(x, z) for x in (-2.7, 0, 2.7) for z in (-2.5, 4.6)], y - 0.1, -4.8, sides=4))
        for x in (-2.95, 2.95):
            P.add(railing(h, [(x, 2.3), (x, 4.86), (x * 0.2, 4.86)], y, each=6.0, mids=(), rail=0.05, post=0.07))
        P.add(ladder(h, (0, y, 5.05), (0, -1.5, 6.25), rungs=0, r=0.06))
        return bake(weather(P), far=3.4, rays=32)

    # what it stands on
    xs, zs = (-2.7, 0.0, 2.7), (-2.5, 0.8, 4.6)
    P.add(stilts(h, [(x, z) for x in xs for z in zs], y - 0.16, -4.8, brace=[
        ((-2.7, 0.25, 4.6), (0, 1.9, 4.6)), ((2.7, 0.25, 4.6), (0, 1.9, 4.6)), ((-2.7, 0.3, -2.5), (-2.7, 1.9, 0.8)), ((2.7, 0.3, -2.5), (2.7, 1.9, 0.8)), ((-2.7, 1.9, 0.8), (-2.7, 0.3, 4.6)), ((2.7, 1.9, 0.8), (2.7, 0.3, 4.6))]))
    for z in zs:
        P.add(pole((-3.25, y - 0.24, z), (3.25, y - 0.24, z), 0.105, h.tone(BEAM), segs=1, sides=7, seed=h.next()))
        P.add([lash((x, y - 0.33, z), (0, 1, 0), 0.135, h, 0.18) for x in xs if x or z > 4])
    for x in (-2.9, -1.45, 0, 1.45, 2.9):
        P.add(beam((x, y - 0.105, -2.95), (x, y - 0.105, 5.02), 0.10, 0.13, h.tone(BEAM)))
    P.add(decking(h, -3.15, 3.15, -2.95, 5.0, y, "z", wide=0.39, step=20))

    # the room
    P.add(framed_wall(h, (-2.2, 2.0), (2.2, 2.0), y, y + 2.55, [(0.85, 1.85, y, y + 1.95), (2.75, 3.9, y + 0.85, y + 1.7)]))
    P.add(framed_wall(h, (2.2, 2.0), (2.2, -2.4), y, y + 2.55, [(1.5, 2.7, y + 0.85, y + 1.7)]), framed_wall(h, (2.2, -2.4), (-2.2, -2.4), y, y + 2.55, []))
    P.add(framed_wall(h, (-2.2, -2.4), (-2.2, 2.0), y, y + 2.55, [(1.7, 2.9, y + 0.85, y + 1.7)]), dark_room(-2.1, 2.1, y + 0.02, y + 2.5, -2.3, 1.9))
    for x in (-2.2, 2.2):
        for z in (-2.4, 2.0):
            P.add(pole((x, y - 0.1, z), (x, y + 2.75, z), 0.125, grain(h, h.tone(BEAM), 3), segs=2, sides=8, wob=0.03, seed=h.next(), cap=(False, False)))
    P.add(curtain(h, (-1.32, 1.98), (-0.82, 1.98), y + 0.12, y + 1.93, CORAL))

    # the hat, and the pole its front eave rests on
    P.add(hat(h, roof, 7, 0.30, ridge=ridge))
    for s, z in ((-1, -0.78), (1, 0.88)):
        for x in (-1, 1):
            P.add(pole((x * -0.10, y + 6.2, z), (x * 0.42, y + 7.35, z + s * 0.22), 0.05, h.tone(BEAM), segs=1, sides=6, taper=(1.1, 0.6), cap=(False, True)))
    for x in (-2.7, 2.7):
        P.add(pole((x, y - 0.1, 3.15), (x, y + 1.78, 3.15), 0.085, grain(h, h.tone(BEAM), 3), segs=2, sides=7, wob=0.03, seed=h.next(), cap=(False, False)), lash((x, y + 1.70, 3.15), (0, 1, 0), 0.095, h, 0.16))
    P.add(pole((-3.1, y + 1.74, 3.15), (3.1, y + 1.74, 3.15), 0.07, grain(h, h.tone(BAMBOO2), 3), segs=2, sides=6, wob=0.03, seed=h.next()))

    # the porch, and the way down
    P.add(railing(h, [(-3.0, 2.25), (-3.0, 4.86), (-0.55, 4.86)], y), railing(h, [(0.55, 4.86), (3.0, 4.86), (3.0, 2.25)], y), ladder(h, (0, y, 5.05), (0, -1.5, 6.25), rungs=10))
    P.add(lantern(h, (-1.7, y + 1.68, 3.15), 0.17, 0.12), lantern(h, (1.7, y + 1.68, 3.15), 0.17, 0.2))
    P.add(pot(h, (2.45, y, 2.5), plant=PINK), pot(h, (-2.5, y, 4.35), r=0.24, h=0.3, col=TEAL, plant=SUN, high=0.6))
    P.add(surfboard(h, 2.05, 0.50, col=CREAM, stripe=CORAL).xf(RZ(-0.10) @ RX(-math.pi / 2 + 0.2), (-1.85, y + 1.04, 2.34)))
    s = np.linspace(-0.5, 0.42, 7)  # a towel over the rail
    T = np.array([[(-3.0 + math.copysign(0.045, q) * min(1, abs(q) * 12), y + 0.965 - abs(q), 3.0 + u * 0.75) for u in np.linspace(0, 1, 5)] for q in s])
    P.add(sheet(T, np.array([[SUN if i % 2 else CREAM for i in range(5)] for _ in s]), "cloth", np.stack([np.repeat(np.abs(s)[:, None] * 0.7, 5, 1), np.zeros((7, 5))], -1)))
    return bake(weather(P), far=3.2, rays=40)


def saddle_roof(half, z0, z1, rz0, rz1, eave, ridge_y, sweep_up=1.7, eave_up=0.75, flare=1.18, low=0.0):
    """A long roof whose ridge climbs at both ends, further out than its eaves: a boat turned over. Two sides, S(u, v), u along z."""
    def side(s):
        def S(u, v):
            u = np.asarray(u, float); v = np.asarray(v, float); v1 = np.clip(v, 0, 1); w = u if s > 0 else 1 - u; w = 1 - w
            t = np.abs(2 * w - 1); f = np.where(v < 0, 1 - 1.3 * v, (1 - v1) ** flare)
            zb = z0 + (z1 - z0) * w; zt = rz0 + (rz1 - rz0) * w; yb = eave + eave_up * t ** 2.4; yt = ridge_y + sweep_up * t ** 2.2
            return np.stack([s * half * f, yb + (yt - yb) * v, zb + (zt - zb) * v1], -1)
        return S
    return {"right": side(1), "left": side(-1)}


def prow_boards(hand, roof, pts=4):
    """The painted boards along both gable edges, crossing at the top into horns."""
    out = []
    for end, z_out in ((0.0, 1), (1.0, -1)):
        for s, k in ((1, "right"), (-1, "left")):
            u = end if s > 0 else 1 - end; v = np.linspace(-0.06, 1.0, pts); q = roof[k](np.full(pts, u), v) + np.array([0, 0.02, 0.05 * z_out]); q = np.vstack([q, q[-1] + np.array([-s * 0.42, 0.95, 0.30 * z_out])])
            c = np.vstack([np.repeat(CORAL[None], pts - 1, 0), [CREAM, CREAM]]) * (1 + hand.g(0.03)); size = np.ones((pts + 1, 2)); size[0, 1] = 0.7; size[-1, 1] = 0.25
            out.append(sweep(q, box_profile(0.06, 0.30, 0.015), c, "paint", size, up=(-s * 0.8, 0.6, 0)))
    return out


def hut_b(lod=0):
    """The long house: a saddle roof with prows at both ends, a painted sun in the front one, steps to a landing."""
    h = Hand(23); P = Piece(); y = 2.35; half = 3.35
    roof = saddle_roof(half, -4.9, 3.3, -5.9, 4.7, y + 1.55, y + 5.0, 1.55, 0.7)
    ridge = np.array([(0, *roof["right"](np.array(1 - w), np.array(1.0))[1:]) for w in np.linspace(0, 1, 9)])
    wall_z = (2.2, -4.2)

    def gable_top(x, z=2.26):
        # the underside of the thatch, straight above (x, z)
        v = 1 - np.clip(abs(x) / half, 0, 1) ** (1 / 1.18); w = (z - (-4.9 * (1 - v) - 5.9 * v)) / (8.2 * (1 - v) + 10.6 * v)
        return float(roof["right"](np.array(1 - w), np.array(v))[1]) - 0.24
    if lod:
        for k, S in roof.items():
            P.add(thatch(h, S, 3, 0.85, 0.18, 0.5, 6, 0.3))
        P.add(saddle(h, ridge[::2], np.tile([1.0, -1.1, 0], (5, 1)), np.tile([-1.0, -1.1, 0], (5, 1)), 0.45, 0.6, 0.2, 6))
        P.add(beam((0, y - 0.05, -4.7), (0, y - 0.05, 5.6), 7.0, 0.14, PLANK, segs=3))
        P.add(prow_boards(h, roof, 2))
        for a, b in [((-2.5, 2.2), (2.5, 2.2)), ((2.5, 2.2), (2.5, -4.2)), ((2.5, -4.2), (-2.5, -4.2)), ((-2.5, -4.2), (-2.5, 2.2))]:
            P.add(sheet(np.array([[(a[0] + (b[0] - a[0]) * u, yy, a[1] + (b[1] - a[1]) * u) for u in (0, 0.5, 1)] for yy in (y, y + 1.2, y + 2.2)]), BAMBOO * 0.62, "wood", flip=True))
        for z, s in ((2.2, 1), (-4.2, -1)):
            P.add(Geo([(-2.5, y + 2.2, z), (2.5, y + 2.2, z), (0, y + 5.1, z)], [(0, 1, 2)], (0, 0, s), TEAL * 0.9, "paint"))
        P.add(Geo([(-0.9, y + 2.35, 2.24), (0.9, y + 2.35, 2.24), (0.6, y + 3.0, 2.24), (0, y + 3.3, 2.24), (-0.6, y + 3.0, 2.24)], [(0, 1, 2), (0, 2, 3), (0, 3, 4)], (0, 0, 1), SUN, "paint"))
        P.add(sheet(np.array([[(-0.55, yy, 2.24), (0.55, yy, 2.24)] for yy in (y, y + 1.9)]), DARK * 0.35, "wood", flip=True))
        P.add(stilts(h, [(x, z) for x in (-3.0, 3.0) for z in (-4.3, 0.5, 5.2)], y - 0.1, -4.8, sides=4))
        for x in (-3.3, 3.3):
            P.add(railing(h, [(x, 2.4), (x, 5.4), (x * 0.1 + 1.0 * (x < 0) * -1 + 0.4 * (x > 0), 5.4)], y, each=6.0, mids=(), rail=0.05, post=0.07))
        return bake(weather(P), far=3.4, rays=32)

    xs, zs = (-3.05, 0.0, 3.05), (-4.35, -1.1, 2.2, 5.15)
    P.add(stilts(h, [(x, z) for x in xs for z in zs if x or z in (-4.35, 5.15)], y - 0.16, -4.8, r=0.14, brace=[
        ((-3.05, 0.25, 5.15), (0, 1.95, 5.15)), ((3.05, 0.25, 5.15), (0, 1.95, 5.15)), ((3.05, 1.95, 5.15), (3.05, 0.25, 2.2)), ((3.05, 0.25, -1.1), (3.05, 1.95, 2.2)), ((-3.05, 1.95, 5.15), (-3.05, 0.25, 2.2)), ((-3.05, 0.25, -1.1), (-3.05, 1.95, 2.2)), ((3.05, 0.25, -1.1), (3.05, 1.95, -4.35)), ((-3.05, 0.25, -1.1), (-3.05, 1.95, -4.35))]))
    for z in zs:
        P.add(pole((-3.65, y - 0.25, z), (3.65, y - 0.25, z), 0.115, h.tone(BEAM), segs=1, sides=7, seed=h.next()))
        P.add([lash((x, y - 0.34, z), (0, 1, 0), 0.142, h, 0.18) for x in (-3.05, 3.05)])
    for x in (-3.2, -1.1, 1.1, 3.2):
        P.add(beam((x, y - 0.105, -4.75), (x, y - 0.105, 5.6), 0.10, 0.13, h.tone(BEAM)))
    P.add(decking(h, -3.5, 3.5, -4.75, 5.6, y, "z", wide=0.41, step=20))

    # walls; the two ends climb into the roof
    P.add(framed_wall(h, (-2.5, 2.2), (2.5, 2.2), y, y + 2.12, [(1.95, 3.05, y, y + 1.95), (3.5, 4.6, y + 0.85, y + 1.7), (0.4, 1.5, y + 0.85, y + 1.7)], CORAL))
    P.add(framed_wall(h, (2.5, 2.2), (2.5, -4.2), y, y + 2.45, [(1.0, 2.2, y + 0.85, y + 1.7), (4.1, 5.3, y + 0.85, y + 1.7)], CORAL), framed_wall(h, (-2.5, -4.2), (-2.5, 2.2), y, y + 2.45, [(1.1, 2.3, y + 0.85, y + 1.7), (4.2, 5.4, y + 0.85, y + 1.7)], CORAL))
    P.add(bamboo_wall(h, (2.5, -4.2), (-2.5, -4.2), y, y + 2.0, top=lambda s: gable_top(abs(5 * s - 2.5) + 0.1, -4.25)))
    P.add(dark_room(-2.4, 2.4, y + 0.02, y + 2.3, -4.1, 2.08))
    n = 11  # the painted gable
    for i in range(n):
        x = (i + 0.5) / n * 5.3 - 2.65; top = gable_top(abs(x) + 0.2); c = TEAL if i % 2 else mix(TEAL, SKY, 0.6)
        if top > y + 2.25:
            P.add(board((x, y + 2.1, 2.26), (x, top, 2.26), 5.3 / n - 0.012, 0.035, h.tone(c, 0.07), m="paint", up=(0, 0, 1)))
    for i in range(9):  # the sun on it
        a = math.radians(8 + i * 20.5); d = np.array([math.cos(a), math.sin(a), 0]); o = np.array([0, y + 2.32, 2.30]); s = np.array([-d[1], d[0], 0]); r0, r1 = 0.66, 1.18 if i % 2 == 0 else 0.98
        P.add(Geo([o + d * r0 + s * 0.12, o + d * r0 - s * 0.12, o + d * r1], [(0, 1, 2)], (0, 0, 1), h.tone(SUN, 0.05), "paint"))
    a = np.linspace(0, math.pi, 10); q = np.stack([np.cos(a) * 0.56, np.sin(a) * 0.56, a * 0], 1) + [0, y + 2.32, 2.31]
    P.add(Geo(np.concatenate([[(0, y + 2.32, 2.33)], q]), [(0, i, i + 1) for i in range(1, 10)], (0, 0, 1), np.concatenate([[mix(SUN, CREAM, 0.4)], np.repeat(SUN[None], 10, 0)]), "paint"))
    P.add(beam((-2.75, y + 2.2, 2.3), (2.75, y + 2.2, 2.3), 0.14, 0.16, h.tone(CREAM, 0.05), "paint"))
    for x in (-2.5, 2.5):
        for z in wall_z:
            P.add(pole((x, y - 0.1, z), (x, y + 2.3, z), 0.13, grain(h, h.tone(BEAM), 3), segs=2, sides=8, wob=0.03, seed=h.next(), cap=(False, False)))
    P.add(curtain(h, (-0.52, 2.2), (0.0, 2.2), y + 0.12, y + 1.93, SUN), curtain(h, (0.36, 2.2), (0.56, 2.2), y + 0.12, y + 1.93, SUN, folds=2))

    # the roof
    for k, S in roof.items():
        P.add(thatch(h, S, 7, 0.32, 0.14, 0.46, 6, 0.4, shell=(5, 3)))
        for u in np.linspace(0.05, 0.95, 5):
            q = S(np.full(3, u), np.linspace(-0.02, 0.97, 3)) - np.array([0, 0.17, 0]); P.add(sweep(q, tube_profile(0.055, 4), h.tone(BAMBOO2 * 0.85, 0.1), cap=(True, False)))
        for v in (0.25, 0.52, 0.80):  # laths, seen from under the prows
            q = S(np.linspace(0.02, 0.98, 5), np.full(5, v)) - np.array([0, 0.12, 0]); P.add(sweep(q, tube_profile(0.032, 3), h.tone(BAMBOO * 0.9, 0.1), cap=(False, False)))
    P.add(saddle(h, ridge, np.tile([1.0, -1.1, 0], (9, 1)), np.tile([-1.0, -1.1, 0], (9, 1)), 0.45, 0.32, 0.17, 6))
    for i in range(1, 8, 2):
        for s in (-1, 1):
            P.add(pole(ridge[i] + np.array([s * 0.12, 0.24, 0]), ridge[i] + np.array([-s * 0.36, -0.40, 0]), 0.028, h.tone(BAMBOO2, 0.1), segs=1, sides=4))
    P.add(prow_boards(h, roof))
    for x in (-3.05, 3.05):   # porch posts
        P.add(pole((x, y - 0.1, 3.0), (x, y + 2.0, 3.0), 0.095, grain(h, h.tone(BEAM), 3), segs=2, sides=7, wob=0.03, seed=h.next(), cap=(False, False)), lash((x, y + 1.72, 3.0), (0, 1, 0), 0.105, h, 0.16))
    for x in (-3.0, 3.0):
        P.add(pole((x, y + 1.72, -4.6), (x, y + 1.72, 3.5), 0.075, grain(h, h.tone(BAMBOO2), 4), segs=3, sides=6, wob=0.03, seed=h.next()))

    # the terrace: rails, a hammock, a barrel, paddles, and steps down to a landing
    P.add(railing(h, [(-3.35, 2.5), (-3.35, 5.42), (-1.2, 5.42)], y), railing(h, [(0.2, 5.42), (3.35, 5.42), (3.35, 2.5)], y))
    P.add(hammock(h, (-3.05, y + 1.35, 3.05), (-0.95, y + 1.35, 2.35)))
    P.add(barrel(h, (2.95, y, 2.75)), pot(h, (2.35, y, 2.6), plant=CORAL, col=SUN), pot(h, (-3.0, y, 5.05), r=0.22, h=0.28, col=CREAM, plant=PINK, high=0.55))
    P.add([paddle(h, col=c).xf(RZ(t) @ RX(-math.pi / 2 + 0.2), (x, y + 0.86, 2.46)) for x, t, c in ((0.95, 0.12, TEAL), (0.86, -0.08, SUN))])
    P.add(lantern(h, (-1.9, y + 1.95, 2.95), 0.17, 0.25), lantern(h, (1.9, y + 1.95, 2.95), 0.17, 0.12), pole((-3.0, y + 1.95, 2.95), (3.0, y + 1.95, 2.95), 0.05, h.tone(BAMBOO2), segs=2, sides=5, wob=0.02))
    top, foot = np.array([-0.5, y - 0.05, 5.7]), np.array([-0.5, 0.55, 7.35])
    for s in (-0.55, 0.55):
        P.add(beam(top + [s, -0.12, -0.1], foot + [s, -0.12, 0.1], 0.07, 0.24, h.tone(BEAM)))
    for i in range(6):
        c = top + (foot - top) * ((i + 0.6) / 6); P.add(board(c - [0.62, 0, 0], c + [0.62, 0, 0], 0.27, 0.05, h.tone(PLANK, 0.1)))
    P.add(decking(h, -1.7, 1.1, 7.2, 8.7, 0.62, "x", wide=0.38, step=20), stilts(h, [(-1.5, 7.4), (0.9, 7.4), (-1.5, 8.5, 1.25), (0.9, 8.5, 1.25)], 0.56, -4.8, r=0.1, sides=5), beam((-1.5, 0.5, 7.2), (-1.5, 0.5, 8.7), 0.1, 0.12, BEAM), beam((0.9, 0.5, 7.2), (0.9, 0.5, 8.7), 0.1, 0.12, BEAM))
    return bake(weather(P), far=3.2, rays=40)


def hammock(hand, a, b, col=CORAL, col2=CREAM, slack=0.62, wide=0.85):
    """Striped cloth between two hooks, heavy in the middle."""
    a, b = np.asarray(a, float), np.asarray(b, float); d = unit(b - a); side = unit(np.cross(d, (0, 1, 0))); s = np.linspace(0.13, 0.87, 9); r = np.linspace(-1, 1, 6); P = np.zeros((9, 6, 3)); C = np.zeros((9, 6, 3)); W = np.zeros((9, 6, 2))
    for i, t in enumerate(s):
        w = wide / 2 * (0.12 + 0.88 * max(0.0, math.sin(math.pi * (t - 0.13) / 0.74)) ** 0.6); y = -slack * 4 * t * (1 - t)
        for j, q in enumerate(r):
            P[i, j] = a + (b - a) * t + side * q * w + np.array([0, y + 0.20 * q * q * math.sin(math.pi * t), 0]); C[i, j] = (col if j % 2 else col2) * (0.95 + 0.05 * math.cos(t * 9)); W[i, j] = (0.25 * math.sin(math.pi * t), t * 0.3)
    out = [sheet(P, C, "cloth", W)]
    for end, i in ((a, 0), (b, -1)):
        for j in (0, 2, 5):
            out.append(rope([end, P[i, j]], 0.012, ROPE, 3))
    return out


def paddle(hand, length=1.55, col=TEAL):
    """Blade towards +z, middle at the origin."""
    z = np.array([-0.5, -0.47, 0.12, 0.2, 0.32, 0.44, 0.5]) * length; w = np.array([1.6, 1.0, 1.0, 1.8, 4.6, 4.2, 1.6]); t = np.array([1.2, 1.0, 1.0, 0.8, 0.45, 0.4, 0.4]); c = np.array([PLANK, PLANK, PLANK, PLANK, col, col, col])
    return sweep(np.stack([z * 0, z * 0, z], 1), tube_profile(0.02, 6), c, "paint", np.stack([w, t], 1))


# ======================================================================
# the surf shack
# ======================================================================

def weatherboard(hand, a, b, y0, y1, cols, holes=(), course=0.30, thick=0.035, m="paint", top=None):
    """Boards laid lengthwise up a wall, each lapping the one below; paint gone thin here and there."""
    a, b = np.asarray(a, float), np.asarray(b, float); L = np.linalg.norm(b - a); d = (b - a) / L; o = np.array([-d[1], d[0]]); n = max(1, round((y1 - y0) / course)); c = (y1 - y0) / n; out = []
    for i in range(n):
        lo, hi = y0 + i * c, y0 + (i + 1) * c; mid = (lo + hi) / 2; s0, s1 = 0.0, L
        if top is not None:
            half = top(hi)
            if half < 0.15:
                continue
            s0, s1 = L / 2 - half, L / 2 + half
        for s, e in [(max(s0, x), min(s1, z)) for x, z in hole_run(holes, mid, L)]:
            if e - s < 0.06:
                continue
            k = max(1, round((e - s) / 1.7)); col = hand.tone(hand.pick(cols), 0.06); bare = np.clip(hand.g(0.22, k + 1), 0, 0.5)[:, None]; col = mix(np.repeat(col[None], k + 1, 0), PLANK, bare)
            t = np.linspace(s, e, k + 1); q = np.stack([a[0] + d[0] * t, t * 0, a[1] + d[1] * t], 1); o3 = np.array([o[0], 0, o[1]])
            # three edges: the foot stands proud of the board below, the head goes behind the one above
            low, front, head = q + o3 * 0.004 + [0, lo - 0.015, 0], q + o3 * (thick + 0.012) + [0, lo - 0.012, 0], q + o3 * 0.008 + [0, hi + 0.01, 0]
            face = np.stack([front, head], 0); g = sheet(face, np.stack([col * 0.96, col], 0), m); g.n = np.broadcast_to(unit(o3 + [0, 0.10, 0]), g.n.shape).copy(); g.wind_up(); out.append(g)
            u = sheet(np.stack([low, front], 0), np.stack([col * 0.5, col * 0.6], 0), m); u.n = np.broadcast_to([0.0, -1.0, 0.0], u.n.shape).copy(); u.wind_up(); out.append(u)
    return out


def awning(hand, a, b, y, reach=1.35, drop=0.42, cols=(CORAL, CREAM), stripes=9, scallop=0.17):
    """Striped cloth on a frame, with a scalloped edge that flutters. a to b (x, z) along the wall."""
    a, b = np.asarray(a, float), np.asarray(b, float); d = b - a; o = np.array([-d[1], d[0]]) / np.linalg.norm(d); P, C, W, T, N = [], [], [], [], []
    n = unit(np.array([o[0] * drop, reach, o[1] * drop])); face = np.array([o[0], 0.25, o[1]])
    for i in range(stripes):
        c = cols[i % len(cols)] * (1 + hand.g(0.03)); u0, u1 = i / stripes, (i + 1) / stripes; k = len(P)
        for u in (u0, u1):
            w = a + d * u
            for t in (0, 0.5, 1.0):
                r = reach * t; P.append((w[0] + o[0] * r, y - drop * t - 0.05 * math.sin(math.pi * t), w[1] + o[1] * r)); N.append(n); C.append(c * (0.92 + 0.08 * t)); W.append((0.10 * t, 0.2 + u * 0.5))
        T += [(k, k + 1, k + 4), (k, k + 4, k + 3), (k + 1, k + 2, k + 5), (k + 1, k + 5, k + 4)]
        k = len(P); m = 5
        for j in range(m):
            u = u0 + (u1 - u0) * j / (m - 1); w = a + d * u + o * reach; h = 0.10 + scallop * math.sin(math.pi * j / (m - 1)) ** 0.7
            P += [(w[0], y - drop, w[1]), (w[0] + o[0] * 0.02, y - drop - h, w[1] + o[1] * 0.02)]; N += [face, face]; C += [c, c * 0.96]; W += [(0.10, 0.2 + u * 0.5), (0.6, 0.2 + u * 0.5)]
        for j in range(m - 1):
            q = k + 2 * j; T += [(q, q + 1, q + 3), (q, q + 3, q + 2)]
    return Geo(P, T, N, np.clip(C, 0, 1), "cloth", W)


def pennants(hand, a, b, drop=0.35, n=11, size=0.30, cols=(CORAL, SUN, CREAM, TEAL, SKY), square=False, long=None, seg=2):
    """Little flags on a line between two points."""
    path = sag(a, b, drop, 10); out = [rope(path, 0.013, ROPE, 3)]; s = np.linspace(0, 1, 11); along = unit(np.asarray(b, float) - np.asarray(a, float)); face = unit(np.cross(along, (0, 1, 0))); L = long or size * 1.15
    for i in range(n):
        t = (i + 0.5) / n; w = size / 2; c = hand.tone(cols[i % len(cols)], 0.05); ph = hand.u(0, 1); P, C, W = [], [], []
        dt = w / np.linalg.norm(np.asarray(b, float) - np.asarray(a, float)); l, r = (np.array([np.interp(q, s, path[:, j]) for j in range(3)]) for q in (t - dt, t + dt)); lean = face * hand.g(0.05)
        for j in range(seg + 1):
            v = j / seg; k = 1.0 if square else 1 - v; m = (l + r) / 2
            for e in (l, r):
                P.append(m + (e - m) * max(k, 0.02) + np.array([0, -L * v, 0]) + lean * v); C.append(c * (1.04 - 0.12 * v)); W.append((0.75 * v ** 1.2, ph))
        T = [t_ for j in range(seg) for t_ in ((2 * j, 2 * j + 1, 2 * j + 3), (2 * j, 2 * j + 3, 2 * j + 2))]
        out.append(Geo(P, T, unit(face + np.array([0, 0.25, 0])), np.clip(C, 0, 1), "cloth", W))
    return out


BOARDS = [(CREAM, CORAL), (TEAL, CREAM), (SUN, WHITE), (SKY, CREAM), (CORAL, SUN), (WHITE, TEAL)]


def shack(lod=0):
    """Paint, thatch and boards: the place on the beach where everything smells of wax. Stands on sand, looks at the sea (+z)."""
    h = Hand(37); P = Piece(); y = 0.55; X0, X1, Z0, Z1 = -2.3, 2.3, -1.9, 1.5; wall = 2.35; rise = 1.75
    paint = [mix(TEAL, CREAM, k) for k in (0.16, 0.24, 0.34)] + [mix(TEAL, SKY, 0.5)]

    def slope(sign):
        # ridge along x; the front side comes further down, over the counter
        z1 = 2.35 if sign > 0 else -2.75; e = y + wall - (0.10 if sign > 0 else 0.22)

        def S(u, v):
            u = np.asarray(u, float); v = np.asarray(v, float); w = u if sign > 0 else 1 - u; x = -2.95 + 5.9 * w; v1 = np.clip(v, 0, 1); f = np.where(v < 0, 1 - 1.4 * v, (1 - v1) ** 1.12); t = np.abs(2 * w - 1)
            top = y + wall + rise + 0.16 * t ** 2 - 0.05; return np.stack([x, e + (top - e) * v, -0.2 + (z1 + 0.2) * f], -1)
        return S
    sides = {"front": slope(1), "back": slope(-1)}; ridge = sides["front"](np.linspace(0, 1, 6), np.ones(6))
    gable = lambda yy: 1.7 * np.clip(1 - (yy - (y + wall)) / rise, 0, 1) - 0.12
    if lod:
        for S in sides.values():
            P.add(thatch(h, S, 3, 0.6, 0.16, 0.42, 8, 0.2))
        P.add(saddle(h, ridge[::5], np.tile([0, -0.9, 1.0], (2, 1)), np.tile([0, -0.9, -1.0], (2, 1)), 0.4, 0.6, 0.18, 8))
        for a, b in [((X0, Z1), (X1, Z1)), ((X1, Z1), (X1, Z0)), ((X1, Z0), (X0, Z0)), ((X0, Z0), (X0, Z1))]:
            P.add(sheet(np.array([[(a[0] + (b[0] - a[0]) * u, yy, a[1] + (b[1] - a[1]) * u) for u in (0, 0.5, 1)] for yy in (y - 0.05, y + 1.2, y + wall)]), TEAL, "paint", flip=True))
        for x, s in ((X0, -1), (X1, 1)):
            P.add(Geo([(x, y + wall, Z1), (x, y + wall, Z0), (x, y + wall + rise * 0.93, -0.2)], [(0, 1, 2)], (s, 0, 0), TEAL, "paint"))
        P.add(sheet(np.array([[(-0.75, yy, Z1 + 0.03), (1.9, yy, Z1 + 0.03)] for yy in (y + 1.0, y + 2.1)]), DARK * 0.35, "wood", flip=True))
        P.add(awning(h, (-0.95, Z1 + 0.05), (2.1, Z1 + 0.05), y + 2.2, stripes=9), beam((0, y - 0.06, Z0), (0, y - 0.06, 3.3), 5.2, 0.14, PLANK, segs=2), beam((0.55, y + 0.98, Z1 + 0.2), (0.55, y + 0.98, Z1 + 0.21), 2.9, 0.08, CREAM, "paint"))
        P.add(surfboard(h, 2.7, 0.62, col=CREAM, stripe=CORAL, ns=4, fins=False).xf(RY(math.pi / 2) @ RZ(0) @ RX(0), (0, 0, 0)).xf(RX(math.pi / 2), (0.1, y + wall + rise + 0.30, 0.16)))
        for i in range(4):
            c, t = BOARDS[i]; P.add(surfboard(h, 2.0, 0.55, col=c * 0.92, stripe=t * 0.92, ns=3, fins=False).xf(RX(-math.pi / 2 + 0.30), (3.2 + i * 0.58, 1.0, 1.5)))
        for x in (X0 + 0.1, X1 - 0.1):
            P.add(pole((x, -0.6, 3.0), (x, y, 3.0), 0.09, BEAM, segs=1, sides=5))
        return bake(weather(P, water=False), far=3.0, ground=0.0, rays=32)

    # posts in the sand, a floor that runs out in front of the counter
    P.add([pole((x, -0.7, z), (x, y - 0.1, z), 0.11, h.tone(BEAM, 0.1), segs=1, sides=7, cap=(False, False)) for x in (-2.3, 0, 2.3) for z in (-1.7, 1.2, 3.05)])
    for z in (-1.7, 1.2, 3.05):
        P.add(beam((-2.6, y - 0.16, z), (2.6, y - 0.16, z), 0.12, 0.16, h.tone(BEAM)))
    P.add(decking(h, -2.65, 2.65, -1.95, 3.25, y, "z", wide=0.35, step=20))
    for i in range(2):
        P.add(board((-1.75, 0.36 - i * 0.19, 3.42 + i * 0.30), (-0.55, 0.36 - i * 0.19, 3.42 + i * 0.30), 0.30, 0.06, h.tone(PLANK)))
    for x in (-1.7, -0.6):
        P.add(beam((x, 0.44, 3.25), (x, -0.12, 4.0), 0.06, 0.2, h.tone(BEAM)))

    hatch = (1.55, 4.2, y + 1.0, y + 2.1); door = (0.35, 1.25, y, y + 2.0)
    P.add(weatherboard(h, (X0, Z1), (X1, Z1), y, y + wall, paint, [hatch, door]), weatherboard(h, (X1, Z1), (X1, Z0), y, y + wall, paint, [(1.2, 2.2, y + 1.0, y + 1.8)]), weatherboard(h, (X1, Z0), (X0, Z0), y, y + wall, paint), weatherboard(h, (X0, Z0), (X0, Z1), y, y + wall, paint, [(1.2, 2.2, y + 1.0, y + 1.8)]))
    P.add(weatherboard(h, (X1, Z1 - 0.0), (X1, Z0), y + wall, y + wall + rise, (CREAM, mix(CREAM, TEAL, 0.25)), top=gable), weatherboard(h, (X0, Z0), (X0, Z1), y + wall, y + wall + rise, (CREAM, mix(CREAM, TEAL, 0.25)), top=gable))
    P.add(dark_room(X0 + 0.1, X1 - 0.1, y + 0.02, y + wall, Z0 + 0.1, Z1 - 0.1, lin("#5a3f2a")))
    trim = lambda: h.tone(CREAM, 0.04)
    for x in (X0, X1):
        for z in (Z0, Z1):
            P.add(beam((x, y - 0.1, z), (x, y + wall, z), 0.17, 0.17, trim(), "paint"))
    for x in (0.35, 1.25, 1.55, 4.2):
        lo = y if x < 1.3 else hatch[2]; P.add(beam((X0 + x, lo, Z1 + 0.05), (X0 + x, y + 2.12, Z1 + 0.05), 0.12, 0.10, trim(), "paint", up=(0, 0, 1)))
    P.add(beam((X0 + 0.25, y + 2.08, Z1 + 0.06), (X0 + 1.35, y + 2.08, Z1 + 0.06), 0.10, 0.14, trim(), "paint"))
    P.add(board((X0 + 1.35, hatch[2] + 0.0, Z1 + 0.20), (X0 + 4.4, hatch[2], Z1 + 0.20), 0.55, 0.07, h.tone(PLANK), 2))
    for x in (1.7, 4.05):
        P.add(beam((X0 + x, hatch[2] - 0.45, Z1 + 0.04), (X0 + x, hatch[2] - 0.05, Z1 + 0.38), 0.07, 0.07, trim(), "paint"))
    for i in range(3):  # half a door, open
        P.add(board((X0 + 0.42, y + 0.05, Z1 + 0.12 + i * 0.27), (X0 + 0.42, y + 1.0, Z1 + 0.12 + i * 0.27), 0.25, 0.04, h.tone(CORAL, 0.07), m="paint", up=(1, 0, 0)))
    for x, s in ((X0, -1), (X1, 1)):  # side windows
        for z in (Z0 + 1.18, Z0 + 2.22) if s < 0 else (Z1 - 1.18, Z1 - 2.22):
            P.add(board((x + s * 0.06, y + 0.95, z), (x + s * 0.06, y + 1.85, z), 0.10, 0.05, trim(), m="paint", up=(s, 0, 0)))
        zs = (Z0 + 1.1, Z0 + 2.3) if s < 0 else (Z1 - 2.3, Z1 - 1.1)
        for yy in (y + 0.96, y + 1.84):
            P.add(board((x + s * 0.07, yy, zs[0]), (x + s * 0.07, yy, zs[1]), 0.10, 0.06, trim(), m="paint", up=(s, 0, 0)))
    for u, x in ((0.0, -1), (1.0, 1)):  # barge boards
        for k, S in sides.items():
            q = S(np.full(3, u if k == "front" else 1 - u), np.array([-0.06, 0.5, 1.0])) + np.array([0.04 * x, -0.02, 0]); P.add(sweep(q, box_profile(0.05, 0.22, 0.012), trim(), "paint", up=(0, 1, 0), carry=False))
    # inside: a shelf with coloured bottles, and a lit lantern
    P.add(board((-0.8, y + 1.55, Z0 + 0.3), (2.1, y + 1.55, Z0 + 0.3), 0.3, 0.04, PLANK), [lathe([(0.058, 0), (0.058, 0.15), (0.022, 0.2), (0.022, 0.27)], 5, h.tone(c, 0.1), "paint", crease=100).at(-0.6 + i * 0.27, y + 1.57, Z0 + 0.32) for i, c in enumerate([TEAL, SUN, CORAL, GREEN, SKY, SUN, PINK, TEAL, CORAL])])
    P.add(lantern(h, (0.9, y + 2.2, 0.4), 0.17, 0.15), lantern(h, (-1.5, y + 2.2, 2.25), 0.16, 0.15))
    P.add(awning(h, (X0 + 1.35, Z1 + 0.06), (X0 + 4.45, Z1 + 0.06), y + 2.22))
    for x in (X0 + 1.45, X0 + 4.35):
        P.add(pole((x, y, Z1 + 1.40), (x, y + 1.82, Z1 + 1.38), 0.035, trim(), "paint", sides=6, segs=1), )
    for x in (-0.35, 0.65, 1.6):  # stools
        P.add(lathe([(0.0, 0.6), (0.19, 0.61), (0.19, 0.66), (0.0, 0.66)], 9, h.tone(h.pick([CORAL, SUN, TEAL]), 0.05), "paint").at(x, y, Z1 + 0.85))
        P.add([pole((x + 0.15 * math.cos(a), y, Z1 + 0.85 + 0.15 * math.sin(a)), (x + 0.09 * math.cos(a), y + 0.62, Z1 + 0.85 + 0.09 * math.sin(a)), 0.018, BEAM, segs=1, sides=4, cap=(False, False)) for a in (0.5, 2.6, 4.7)])

    # the roof, and the sign on it
    for S in sides.values():
        P.add(thatch(h, S, 5, 0.31, 0.13, 0.38, 8, 0.25, shell=(3, 3)))
        for u in np.linspace(0.04, 0.96, 6):
            q = S(np.full(3, u), np.linspace(-0.02, 0.9, 3)) - np.array([0, 0.16, 0]); P.add(sweep(q, tube_profile(0.045, 4), h.tone(BAMBOO2 * 0.9, 0.1), cap=(True, False)))
    P.add(saddle(h, ridge, np.tile([0, -0.9, 1.0], (6, 1)), np.tile([0, -0.9, -1.0], (6, 1)), 0.40, 0.27, 0.16, 8))
    big = surfboard(h, 2.9, 0.66, 0.08, CREAM, CORAL, ns=9, fins=False).xf(RY(math.pi / 2)).xf(RX(math.pi / 2)); P.add(big.xf(RZ(0.05), (0.1, y + wall + rise + 0.36, 0.12)))
    for x in (-0.7, 0.9):
        P.add(pole((x, y + wall + rise - 0.2, 0.05), (x, y + wall + rise + 0.55, 0.06), 0.035, BEAM, segs=1, sides=5))
    # the rack
    for x in (2.95, 5.35):
        P.add(pole((x, -0.4, 0.55), (x, 1.75, 0.95), 0.06, h.tone(BEAM), segs=1, sides=6), pole((x, -0.4, 1.75), (x, 1.75, 0.95), 0.06, h.tone(BEAM), segs=1, sides=6))
    for yy, z in ((1.45, 1.10), (0.42, 1.52)):
        P.add(pole((2.75, yy, z), (5.55, yy, z), 0.045, h.tone(BAMBOO), segs=2, sides=6))
    for i, (c, t) in enumerate(BOARDS[:5]):
        L = h.u(1.85, 2.35); P.add(surfboard(h, L, 0.50 + 0.03 * h.g(), col=c, stripe=t).xf(RZ(h.g(0.03)) @ RX(-math.pi / 2 + 0.32), (3.2 + i * 0.475, L * 0.47, 1.62)))
    P.add(pennants(h, (2.75, y + wall + 0.35, 2.0), (5.35, 2.35, 0.95), 0.30, 8, 0.26), pole((5.35, -0.4, 0.95), (5.35, 2.45, 0.95), 0.045, BAMBOO, segs=1, sides=6))
    P.add(barrel(h, (-2.35, y, 2.85), col=mix(BEAM, CORAL, 0.4)), pot(h, (2.35, y, 2.9), col=SUN, plant=PINK), pot(h, (-2.9, 0.0, 1.9), r=0.28, h=0.36, col=CORAL, plant=CREAM, high=0.95))
    return bake(weather(P, water=False), far=3.0, ground=0.0, rays=40)


# ======================================================================
# the pier
# ======================================================================
# Pieces stand on the same grid: 6 m from one middle to the next, walking along z, and each has
# its posts at its own middle. So a rider crossing under has 5.6 m between one pair and the next,
# and the braces lie in the plane of the posts, never across the way through.

PIER_TOP = 3.6
PIER_FOOT = -5.9


def pier_bent(hand, z, xs=(-1.42, 1.42), y=PIER_TOP, r=0.165, cross=True, over=0.0):
    """A pair of posts, the beam they carry, and the cross between them."""
    out = [stilts(hand, [(x, z, y - 0.30 + over) for x in xs], y - 0.31, PIER_FOOT, r=r, sides=8)]
    out.append(beam((xs[0] - 0.42, y - 0.36, z), (xs[1] + 0.42, y - 0.36, z), 0.24, 0.26, hand.tone(BEAM), segs=2, ch=0.03))
    out += [lash((x, y - 0.62, z), (0, 1, 0), r * 0.97, hand, 0.2) for x in xs]
    if cross:
        a, b = xs[0], xs[1]
        for s, dz in ((1, 0.17), (-1, -0.17)):
            out.append(pole((a if s > 0 else b, 0.75, z + dz), (b if s > 0 else a, y - 0.75, z + dz), 0.062, grain(hand, hand.tone(BEAM, 0.1), 3), segs=2, sides=6, wob=0.02, seed=hand.next()))
    return out


def pier_deck(lod=0):
    """Six metres of it, middle at the origin, planks across. All wood: one draw call however long the pier is."""
    h = Hand(53); P = Piece(); y = PIER_TOP
    if lod:
        P.add(beam((0, y - 0.05, -3.0), (0, y - 0.05, 3.0), 3.5, 0.10, PLANK, segs=2, ch=0.03))
        P.add(stilts(h, [(x, 0) for x in (-1.42, 1.42)], y - 0.2, PIER_FOOT, r=0.165, sides=5), beam((-1.8, y - 0.36, 0), (1.8, y - 0.36, 0), 0.24, 0.26, BEAM))
        for s in (-1, 1):
            P.add(beam((s * 1.3, y - 0.2, -3), (s * 1.3, y - 0.2, 3), 0.14, 0.22, BEAM * 0.9, cap=(False, False)), beam((s * 1.62, y + 0.92, -3), (s * 1.62, y + 0.92, 3), 0.07, 0.07, BAMBOO, cap=(False, False)))
            P.add([pole((s * 1.62, y - 0.1, z), (s * 1.62, y + 1.0, z), 0.06, BEAM, segs=1, sides=4, cap=(False, True)) for z in (-2.0, 1.0)])
        P.add(beam((-1.42, 0.75, 0), (1.42, y - 0.75, 0), 0.1, 0.1, BEAM, cap=(False, False)))
        return bake(weather(P), far=2.6, rays=32)
    P.add(pier_bent(h, 0.0))
    for x in (-1.3, 0.0, 1.3):
        P.add(beam((x, y - 0.17, -3.0), (x, y - 0.17, 3.0), 0.13, 0.20, h.tone(BEAM), segs=2, cap=(False, False)))
    n = 19; w = 6.0 / n
    for i in range(n):
        z = -3 + (i + 0.5) * w; e = 1.72 + h.u(0, 0.07); f = 1.72 + h.u(0, 0.07); yy = y - 0.03 + h.g(0.006)
        P.add(board((-f, yy, z), (e, yy, z), w - 0.026, 0.06, grain(h, h.tone(h.pick((PLANK, PLANK, BLEACH, DRIFT)), 0.10), 3), 2))
    for s in (-1, 1):   # a rope rail: posts every three metres, sagging between them across the joints
        for z in (-2.0, 1.0):
            P.add(pole((s * 1.62, y - 0.45, z), (s * 1.62 + h.g(0.02), y + 1.02 + h.g(0.03), z), 0.062, h.tone(BEAM, 0.1), segs=1, sides=6, seed=h.next()))
            P.add(lash((s * 1.62, y + 0.90, z), (0, 1, 0), 0.062, h, 0.10))
        P.add(rope(sag((s * 1.62, y + 0.90, -2.0), (s * 1.62, y + 0.90, 1.0), 0.16, 6), 0.024, h.tone(ROPE, 0.05), 5))
        a, b = sag((s * 1.62, y + 0.90, 1.0), (s * 1.62, y + 0.90, 4.0), 0.16, 6), sag((s * 1.62, y + 0.90, -5.0), (s * 1.62, y + 0.90, -2.0), 0.16, 6)
        P.add(rope(a[:5], 0.024, h.tone(ROPE, 0.05), 5), rope(b[4:], 0.024, h.tone(ROPE, 0.05), 5))
    return bake(weather(P), far=2.6, rays=40)


def torus(R, r, col, m="paint", n=18, k=7, at=(0, 0, 0), M=None):
    a = np.linspace(0, TAU, n, endpoint=False); q = np.stack([np.cos(a) * R, np.sin(a) * R, a * 0], 1); b = np.arange(k) / k * TAU
    p = q[:, None] * (1 + np.cos(b)[None, :, None] * r / R) + np.array([0, 0, 1]) * (np.sin(b)[None, :, None] * r)
    nn = unit(q)[:, None] * np.cos(b)[None, :, None] + np.array([0, 0, 1]) * np.sin(b)[None, :, None]
    i = np.arange(n)[:, None] * k; i2 = (np.arange(n)[:, None] + 1) % n * k; j = np.arange(k)[None]; j2 = (j + 1) % k
    A, B, D, E = i + j, i + j2, i2 + j2, i2 + j; t = np.concatenate([np.stack([A, B, D], -1).reshape(-1, 3), np.stack([A, D, E], -1).reshape(-1, 3)])
    c = np.asarray(col, float); c = np.repeat(c[:, None], k, 1).reshape(-1, 3) if c.ndim == 2 else c
    return Geo(p.reshape(-1, 3), t, nn.reshape(-1, 3), c, m).xf(np.eye(3) if M is None else M, at)


def pier_end(lod=0):
    """Where the pier stops to look at the sea: a wide deck, a small roof, two benches, a ladder.
    Goes where the next pier_deck would; its deck runs from z = -3 to 5.4."""
    h = Hand(59); P = Piece(); y = PIER_TOP; W = 4.0; z0, z1 = -0.9, 5.4; post = 1.75; zc = 2.25
    S = hip_roof(-2.75, 2.75, zc - 2.75, zc + 2.75, y + 2.22, y + 4.75, zc - 0.25, zc + 0.25, flare=1.3, lift=0.2, rise=0.16)
    ridge = [(0, y + 4.75 + 0.16 * (2 * s - 1) ** 2, zc - 0.42 + s * 0.84) for s in np.linspace(0, 1, 3)]
    if lod:
        P.add(beam((0, y - 0.05, -3), (0, y - 0.05, z0), 3.5, 0.1, PLANK), beam((0, y - 0.05, z0), (0, y - 0.05, z1), 2 * W, 0.1, PLANK, segs=2))
        P.add(hat(h, S, 2, 0.95, 0.42, 0.2, 9, ridge[::2], False, 0.16))
        P.add(stilts(h, [(x, z) for x in (-3.55, 3.55) for z in (-0.5, 4.9)] + [(0, 2.2)], y - 0.1, PIER_FOOT, r=0.18, sides=4))
        P.add([pole((x, y, z), (x, y + 2.5, z), 0.1, BEAM, segs=1, sides=5, cap=(False, False)) for x in (-post, post) for z in (zc - post, zc + post)])
        for x in (-3.85, 3.85):
            P.add(railing(h, [(x, z0 + 0.1), (x, z1 - 0.15), (x * 0.2, z1 - 0.15)], y, 0.95, 0.07, 0.05, 6, ()))
        P.add(ladder(h, (0, y, z1 + 0.05), (0, -1.2, z1 + 0.75), rungs=0, r=0.06))
        return bake(weather(P), far=3.0, rays=32)
    # five big posts, more than four metres from each other every way
    P.add(stilts(h, [(x, z, y - 0.3) for x in (-3.55, 3.55) for z in (-0.5, 4.9)] + [(0, 2.2, y - 0.3)], y - 0.31, PIER_FOOT, r=0.19, sides=8))
    for z in (-0.5, 2.2, 4.9):
        P.add(beam((-W + 0.05, y - 0.36, z), (W - 0.05, y - 0.36, z), 0.26, 0.28, h.tone(BEAM), ch=0.03))
    P.add([lash((x, y - 0.62, z), (0, 1, 0), 0.185, h, 0.2) for x in (-3.55, 3.55) for z in (-0.5, 4.9)])
    for x in (-3.55, 3.55):
        P.add(pole((x, 0.7, -0.35), (x, y - 0.55, 1.6), 0.07, h.tone(BEAM), segs=1, sides=6), pole((x, 0.7, 4.75), (x, y - 0.55, 2.8), 0.07, h.tone(BEAM), segs=1, sides=6))
    for x in (-3.5, -1.75, 0, 1.75, 3.5):
        P.add(beam((x, y - 0.17, z0 + 0.05), (x, y - 0.17, z1 - 0.05), 0.12, 0.20, h.tone(BEAM)))
    for x in (-1.3, 0.0, 1.3):
        P.add(beam((x, y - 0.17, -3.0), (x, y - 0.17, z0 + 0.1), 0.13, 0.20, h.tone(BEAM), cap=(False, False)))
    P.add(decking(h, -1.75, 1.75, -3.0, z0, y, "x", wide=0.32, step=1.8), decking(h, -W, W, z0, z1, y, "x", wide=0.40, step=20))
    # the little roof
    for x in (-post, post):
        for z in (zc - post, zc + post):
            P.add(pole((x, y - 0.1, z), (x, y + 2.55, z), 0.10, grain(h, h.tone(BEAM), 3), segs=2, sides=8, wob=0.03, seed=h.next(), cap=(False, False)))
            for d in ((1, 0), (0, 1)):  # knees
                s = np.array([-math.copysign(1, x) * d[0], 0, -math.copysign(1, z - zc) * d[1]]); P.add(pole(np.array([x, y + 1.75, z]), np.array([x, y + 2.35, z]) + s * 0.6, 0.045, h.tone(BEAM), segs=1, sides=5, cap=(False, False)))
    for s in (-1, 1):
        P.add(pole((s * post, y + 2.38, zc - 2.3), (s * post, y + 2.38, zc + 2.3), 0.075, h.tone(BAMBOO2), segs=2, sides=6, wob=0.02), pole((-2.3, y + 2.46, zc + s * post), (2.3, y + 2.46, zc + s * post), 0.075, h.tone(BAMBOO2), segs=2, sides=6, wob=0.02))
    P.add(hat(h, S, 4, 0.31, 0.40, 0.3, 9, ridge))
    P.add(railing(h, [(-1.72, -2.9), (-1.72, z0 + 0.1), (-3.85, z0 + 0.1), (-3.85, z1 - 0.15), (-0.5, z1 - 0.15)], y, 0.95, 0.058, 0.04, 2.8), railing(h, [(1.72, -2.9), (1.72, z0 + 0.1), (3.85, z0 + 0.1), (3.85, z1 - 0.15), (0.5, z1 - 0.15)], y, 0.95, 0.058, 0.04, 2.8))
    for s in (-1, 1):  # benches along the sides, under the roof
        for k in range(2):
            P.add(board((s * (1.29 + k * 0.25), y + 0.46, zc - 1.35), (s * (1.29 + k * 0.25), y + 0.46, zc + 1.35), 0.235, 0.045, h.tone(PLANK)))
        for z in (-1.1, 1.1):
            P.add(beam((s * 1.42, y, zc + z), (s * 1.42, y + 0.44, zc + z), 0.40, 0.09, h.tone(BEAM)))
    P.add(ladder(h, (0, y, z1 + 0.05), (0, -1.4, z1 + 0.75), 0.6, 11))
    P.add(lantern(h, (-1.75, y + 2.3, zc + 2.1), 0.17, 0.1), lantern(h, (1.75, y + 2.3, zc + 2.1), 0.17, 0.22))
    ringc = np.array([WHITE if (i // 3) % 2 else CORAL for i in range(12)]); P.add(torus(0.30, 0.075, ringc, n=12, k=5, at=(3.80, y + 0.52, 1.6), M=RY(math.pi / 2)))
    # rods leaning out over the sea, a bucket, a coil of rope
    for x, a in ((2.3, 0.10), (2.9, -0.08)):
        P.add(sweep([(x, y + 0.75, z1 - 0.35), (x + a, y + 1.55, z1 + 0.5), (x + 1.7 * a, y + 2.1, z1 + 1.5), (x + 2.2 * a, y + 2.3, z1 + 2.4)], tube_profile(0.018, 4), DARK, "wood", [1.4, 1.0, 0.7, 0.35]))
    P.add(lathe([(0.12, 0), (0.17, 0.3), (0.15, 0.3), (0.12, 0.1), (0, 0.1)], 9, h.tone(SKY, 0.05), "paint").at(3.2, y, 4.4), torus(0.24, 0.05, ROPE, "wood", 12, 5, (-3.1, y + 0.05, 4.5), RX(math.pi / 2)), barrel(h, (-3.2, y, 0.0)), pot(h, (3.3, y, 0.0), plant=PINK, col=TEAL))
    return bake(weather(P), far=3.0, rays=40)


# ======================================================================
# boats
# ======================================================================

def hull(stations, ring, col_out, col_in, thick=0.035, m="paint", gunwale=None, wale=0.05):
    """A boat's skin. stations: (k,) z. ring(i) -> (q, 2) points from one gunwale under the keel to the other.
    col_out, col_in: (k, q, 3). Outside, inside, and the rim that joins them."""
    k = len(stations); R = np.array([ring(i) for i in range(k)]); q = R.shape[1]
    O = np.concatenate([R, np.repeat(np.asarray(stations, float)[:, None, None], q, 1)], 2)
    g = sheet(O, col_out, m); mid = O.mean(1, keepdims=True) + [0, 0.25, 0]
    if np.einsum("ijk,ijk->", g.n.reshape(O.shape), O - mid) < 0:
        g.n = -g.n; g.wind_up()
    nn = g.n.reshape(O.shape); I = O - nn * thick; I[:, 0, 1] = O[:, 0, 1]; I[:, -1, 1] = O[:, -1, 1]
    # where she narrows to nothing the inside must not come out on the other side
    I[..., 0] = np.sign(O[..., 0]) * np.clip(np.abs(I[..., 0]), 0, np.maximum(np.abs(O[..., 0]) - thick * 0.6, 0)); I[..., 1] = np.maximum(I[..., 1], O[..., 1] + thick * 0.15); I[..., 2] = O[..., 2]
    inner = sheet(I, col_in, "wood"); inner.n = -nn.reshape(-1, 3); inner.wind_up(); out = [g, inner]
    for e in (0, -1):
        line = (O[:, e] + I[:, e]) / 2 + [0, 0.01, 0]; out.append(sweep(line, box_profile(thick + wale, wale, 0.012), CREAM if gunwale is None else gunwale, m))
    return out, O


def breadth(O, y):
    """Half a hull's width at a height, station by station: what fits inside her there."""
    q = O.shape[1] // 2
    return np.array([np.interp(y, o[q:, 1], o[q:, 0]) for o in O])


def canoe(lod=0):
    """An outrigger: a long thin hull with her ends in the air, and a float held off to one side by two bent arms. Bow at +z."""
    h = Hand(71); P = Piece(); k = 7 if lod else 13; q = 7 if lod else 9; t = np.linspace(-1, 1, k); z = t * 3.35
    half = 0.33 * (1 - np.abs(t) ** 2.6) ** 0.75 + 0.012; sheer = 0.44 + 0.66 * np.abs(t) ** 3.4 + 0.10 * np.clip(t, 0, 1) ** 4; keel = -0.12 + 0.80 * np.abs(t) ** 6
    a = np.linspace(-1, 1, q)

    def ring(i):
        return np.stack([np.sign(a) * np.abs(np.sin(a * math.pi / 2)) ** 0.85 * half[i], keel[i] + (sheer[i] - keel[i]) * (1 - np.cos(a * math.pi / 2)) ** 1.25], 1)
    lift = np.abs(a)[None, :, None] * np.ones((k, 1, 1)); wood = mix(BEAM, CORAL, 0.25)
    out = np.where(lift > 0.86, CREAM, np.where(lift > 0.5, TEAL, wood)) * (1 + 0.05 * fbm(np.stack(np.meshgrid(a * 3, z * 1.4), -1)[..., [0, 1, 1]], 2, 3))[..., None]
    out[np.abs(t) > 0.86] = SUN
    skin, O = hull(z, ring, out, np.ones((k, q, 3)) * PLANK * 0.9, 0.03, gunwale=mix(BEAM, SUN, 0.3), wale=0.035); P.add(skin)
    for s in (-1, 1):  # the carved ends
        y = sheer[-1] if s > 0 else sheer[0]
        P.add(sweep([(0, y - 0.30, s * 3.20), (0, y - 0.10, s * 3.42), (0, y + 0.10, s * 3.58), (0, y + 0.32, s * 3.64), (0, y + 0.50, s * 3.58)], box_profile(0.05, 0.20, 0.014), np.array([SUN, SUN, SUN, CREAM, CREAM]), "paint", np.array([[1, 1.0], [1, 1.15], [0.9, 0.95], [0.7, 0.6], [0.5, 0.3]]), up=(0, 0, 1)))
    ax = -1.75  # the float rides to the left, as they do
    f = np.linspace(-1, 1, 5 if lod else 9)
    P.add(sweep(np.stack([f * 0 + ax, -0.06 + 0.26 * np.abs(f) ** 3.2, f * 1.9 + 0.1], 1), tube_profile(0.105, 5 if lod else 8), np.where(np.abs(f)[:, None] > 0.7, CREAM, mix(PLANK, TEAL, 0.25)), "paint", (1 - np.abs(f) ** 5) * 0.75 + 0.25))
    for zz in (-0.95, 1.05):
        s = np.linspace(0, 1, 4 if lod else 8); arm = np.stack([0.42 + (ax - 0.42) * s, 0.50 + 0.16 * np.sin(np.pi * s ** 0.9) - 0.50 * s ** 3.2, zz + 0 * s], 1)
        P.add(sweep(arm, tube_profile(0.036, 4 if lod else 6), h.tone(BAMBOO, 0.06), "wood", [1.1 - 0.35 * x for x in s]))
        if not lod:
            P.add([lash((x, 0.48, zz), (0, 0, 1), 0.05, h, 0.16) for x in (-0.31, 0.31)], lash((ax, 0.02, zz), (0, 0, 1), 0.118, h, 0.14))
    # a floor over the waterline: the sea is drawn as one sheet, and would be seen standing in her otherwise
    zf = np.linspace(-2.75, 2.75, 4 if lod else 9); wf = np.interp(zf, z, breadth(O, 0.13)) - 0.03; fl = sheet(np.stack([np.stack([wf * s, 0.13 + 0 * zf, zf], 1) for s in (-1, 1)]), PLANK * 0.8, "wood"); fl.n = np.broadcast_to([0.0, 1.0, 0.0], fl.n.shape).copy(); fl.wind_up(); P.add(fl)
    if lod:
        return bake(weather(P, afloat=True), far=1.4, rays=32)
    for zz in (-1.7, -0.35, 1.7):
        w = np.interp(zz, z, half) * 1.9; P.add(board((-w / 2, 0.36, zz), (w / 2, 0.36, zz), 0.2, 0.035, h.tone(PLANK)))
    P.add(paddle(h, 1.6, CORAL).xf(RY(0.1), (0.05, 0.44, -0.7)), paddle(h, 1.6, SUN).xf(RY(-0.13), (-0.08, 0.44, 0.95)))
    P.add(lathe([(0.10, 0), (0.16, 0.12), (0.15, 0.22), (0.12, 0.22), (0, 0.12)], 9, h.tone(STRAW, 0.05), crease=60).at(0.03, 0.13, 0.6), ball(0.055, SUN, "paint", 6, 4, (0.02, 0.32, 0.6)), ball(0.055, h.tone(CORAL), "paint", 6, 4, (0.08, 0.32, 0.56)), ball(0.055, GREEN, "paint", 6, 4, (-0.03, 0.32, 0.55)))
    P.add(torus(0.13, 0.03, ROPE, "wood", 10, 4, (0, 0.16, 2.2), RX(math.pi / 2)))
    return bake(weather(P, afloat=True), far=1.4, rays=40)


def boat(lod=0):
    """The fishing boat: lapped planks, a high bow, a small outboard, and nets that will be mended tomorrow. Bow at +z."""
    h = Hand(83); P = Piece(); k = 7 if lod else 13; t = np.linspace(0, 1, k) ** 0.9; z = -2.6 + 5.4 * t; strakes = 3 if lod else 5
    half = 0.92 * np.clip(1 - np.clip((t - 0.38) / 0.62, 0, 1) ** 2.3, 0, 1) ** 0.8 * (0.86 + 0.14 * smooth(0, 0.35, t)) + 0.02
    sheer = 0.72 + 0.52 * t ** 2.4 + 0.05 * (1 - t) ** 2; keel = -0.24 + 0.54 * np.clip((t - 0.62) / 0.38, 0, 1) ** 2.6; rake = 0.34 * np.clip((t - 0.7) / 0.3, 0, 1)
    f = []  # each plank stands proud of the one under it: two points at every lap
    for i in range(strakes):
        f += [(i / strakes, 0.0), ((i + 1) / strakes, 0.022 if not lod else 0.0)]
    f = np.array(f); side = f[:, 0]; lap = f[:, 1]

    def ring(i):
        a = side; x = half[i] * (0.06 + 0.94 * np.sin(np.clip(a * 1.12, 0, 1) * math.pi / 2) ** 0.8) * (0.90 + 0.10 * a); y = keel[i] + (sheer[i] - keel[i]) * (a ** 1.7 * 0.9 + 0.1 * a)
        r = np.stack([x + lap * min(1, half[i] * 4), y - lap * 0.2], 1); return np.concatenate([r[::-1] * [-1, 1], r])
    q = 2 * len(f); s2 = np.concatenate([side[::-1], side]); lapc = np.concatenate([np.tile([1.0, 0.80], strakes), np.tile([0.80, 1.0], strakes)])
    out = np.where((s2 > 0.84)[None, :, None], CREAM, np.where((s2 > 0.36)[None, :, None], mix(SKY, TEAL, 0.45), mix(CORAL, RED, 0.35))) * np.ones((k, q, 3)) * lapc[None, :, None]
    zz = np.repeat(z[:, None], q, 1); out = out * (1 + 0.07 * fbm(np.stack([zz * 1.2, np.repeat(s2[None] * 4, k, 0), zz * 0], -1), 3, 5))[..., None]
    skin, O = hull(z, ring, out, np.ones((k, q, 3)) * mix(CREAM, PLANK, 0.45), 0.045, gunwale=CORAL, wale=0.055)
    for g in skin[:2]:
        g.p[:, 2] += np.interp(g.p[:, 1], [-0.3, 1.1], [0, 1]) * np.interp(g.p[:, 2], z, rake)
    for g in skin[2:]:
        g.p[:, 2] += np.interp(g.p[:, 2], z, rake)
    P.add(skin)
    tr = O[0]; c = np.concatenate([tr, [[0, 0.1, z[0]]]]); n = len(tr)   # the transom
    P.add(Geo(np.concatenate([c + [0, 0, -0.01], c + [0, 0, 0.05]]), [(i, i + 1, n) for i in range(n - 1)] + [(n - 1, 0, n)] + [(n + 1 + i, n + 2 + i, 2 * n + 1) for i in range(n - 1)] + [(2 * n, n + 1, 2 * n + 1)], np.array([(0, 0, -1)] * (n + 1) + [(0, 0, 1)] * (n + 1)), np.array([CREAM] * (n + 1) + [mix(CREAM, PLANK, 0.5)] * (n + 1)), "paint"))
    at = lambda q_: float(np.interp(q_, z, half))
    zf = np.linspace(-2.58, 2.35, 4 if lod else 8); wf = np.interp(zf, z, breadth(O, 0.15)) - 0.035; fl = sheet(np.stack([np.stack([wf * s, 0.15 + 0 * zf, zf], 1) for s in (-1, 1)]), mix(CREAM, PLANK, 0.6) * 0.8, "wood"); fl.n = np.broadcast_to([0.0, 1.0, 0.0], fl.n.shape).copy(); fl.wind_up(); P.add(fl)
    P.add(sweep([(0, 0.32, 2.55), (0, 0.88, 2.98), (0, 1.42, 3.22)], box_profile(0.09, 0.14, 0.02), np.array([RED * 0.8, CREAM, CORAL]), "paint", up=(0, 0, 1)))
    if lod:
        P.add(Geo([(-at(1.4) * 0.9, 0.74, 1.4), (at(1.4) * 0.9, 0.74, 1.4), (0, 1.08, 2.9)], [(0, 1, 2)], (0, 1, 0), PLANK, "wood"))
        P.add([board((-at(b) * 0.85, 0.48, b), (at(b) * 0.85, 0.48, b), 0.3, 0.05, PLANK) for b in (-1.6, -0.2)])
        P.add(beam((0, 1.05, -2.75), (0, 0.6, -2.85), 0.24, 0.34, TEAL, "paint"), pole((0, 0.1, 0.9), (0, 2.3, 0.75), 0.04, PLANK, segs=1, sides=4))
        return bake(weather(P, afloat=True), far=1.6, rays=32)
    P.add([board((x, 0.17, -2.4), (x, 0.17, 1.25), 0.21, 0.03, h.tone(PLANK, 0.1), 2) for x in (-0.5, -0.27, -0.04, 0.19, 0.42)])
    for b, y in ((-1.75, 0.50), (-0.35, 0.50), (0.95, 0.54)):
        w = float(np.interp(b + 0.15, z, breadth(O, y))) - 0.03; P.add(board((-w, y, b), (w, y, b), 0.30, 0.05, h.tone(PLANK), 2), beam((0, 0.15, b), (0, y - 0.03, b), 0.2, 0.05, h.tone(PLANK), up=(0, 0, 1)))
    for i in range(5):  # the little foredeck, planked fore and aft
        x0 = (i - 2) * 0.185; P.add(board((x0, 0.72 + 0.02 * (2 - abs(i - 2)), 1.35), (x0 * 0.16, 1.07, 2.90), 0.18, 0.03, h.tone(BLEACH, 0.08), 2))
    # outboard: a cowl, a leg, a tiller
    P.add(lathe([(0, 0.34), (0.10, 0.33), (0.155, 0.24), (0.165, 0.10), (0.14, 0.0), (0, 0.0)], 9, np.array([TEAL * 0.9, TEAL, TEAL, CREAM, CREAM, DARK]), "paint", crease=60, squash=(0.85, 1.25)).at(0.0, 0.80, -2.82), beam((0, 0.84, -2.84), (0, -0.52, -2.92), 0.09, 0.15, IRON * 1.4, "paint", up=(0, 0, 1)), beam((0, 0.74, -2.76), (0, 0.54, -2.62), 0.2, 0.1, IRON, "paint"), pole((0, 0.90, -2.7), (0.10, 0.98, -2.02), 0.022, DARK, segs=1, sides=5))
    P.add(Geo([(0, -0.45, -2.98), (0.02, -0.58, -3.1), (0.16, -0.5, -3.03), (-0.02, -0.32, -3.1), (-0.16, -0.4, -3.03)], [(0, 1, 2), (0, 3, 4)], (0, 0, -1), IRON * 1.6, "paint"))
    # a short mast with a lantern, the net in a heap with its floats, a basket, a pair of oars, a coil
    P.add(pole((0, 0.15, 0.92), (0.03, 2.35, 0.78), 0.042, h.tone(PLANK), segs=2, sides=6, taper=(1.15, 0.7)), lantern(h, (0.03, 2.3, 0.86), 0.13, 0.05), pole((0.03, 2.25, 0.66), (0.03, 2.28, 0.98), 0.02, IRON, segs=1, sides=4), rope([(0.03, 2.3, 0.78), (0, 1.42, 3.18)], 0.010, ROPE, 3))
    a = np.linspace(0, TAU, 12, endpoint=False); rings = []
    for v in np.linspace(0, 1, 5):
        r = 0.50 * math.cos(v * math.pi / 2) ** 0.7 * (1 + 0.16 * np.sin(a * 3 + 1) + 0.10 * np.sin(a * 5 + v * 4)); rings.append(np.stack([np.cos(a) * r * 0.95, 0.02 + 0.38 * math.sin(v * math.pi / 2) + 0 * a + 0.03 * np.sin(a * 4 + v * 9), np.sin(a) * r * 0.85], 1))
    net = sheet(np.array(rings), np.array([[mix(TEAL * 0.62, DARK, 0.5 + 0.5 * math.sin(i * 2.1 + j * 1.7)) for i in range(12)] for j in range(5)]), "wood", wrap=True)
    if net.n[-12:, 1].mean() < 0:
        net.n = -net.n; net.wind_up()
    P.add(net.at(0.12, 0.15, -1.05), [ball(0.085, h.tone(h.pick([CORAL, SUN, CREAM]), 0.05), "paint", 7, 4, (0.12 + 0.42 * math.cos(b), 0.36 + 0.1 * math.sin(b * 3), -1.05 + 0.36 * math.sin(b))) for b in (0.3, 1.5, 2.8, 4.2, 5.3)])
    P.add(lathe([(0.17, 0), (0.24, 0.3), (0.22, 0.3), (0.17, 0.06), (0, 0.06)], 9, h.tone(STRAW, 0.05), crease=60).at(-0.32, 0.15, 0.35), torus(0.16, 0.035, ROPE, "wood", 8, 4, (0.3, 0.19, 0.4), RX(math.pi / 2)))
    for s in (-1, 1):
        P.add(paddle(h, 2.5, CORAL).xf(RY(0.05 * s) @ RX(-0.05), (s * 0.60, 0.62, -0.35)))
    P.add([torus(0.13, 0.055, DARK * 0.8, "wood", 8, 5, (s * (at(b) + 0.05), 0.50, b), RY(math.pi / 2)) for s in (-1, 1) for b in (-1.2, 0.5)])
    return bake(weather(P, afloat=True), far=1.6, rays=40)


# ======================================================================
# marks
# ======================================================================

def buoy(lod=0):
    """Red and white, upright stripes: safe water all round. Floats with its waterline at 0; three and a half metres stand above."""
    h = Hand(91); n = 16
    pr = [(0.0, -1.5), (0.35, -1.5), (0.95, -0.75), (1.0, -0.6), (1.0, 0.32), (0.92, 0.46), (0.62, 0.55), (0.50, 0.62), (0.30, 2.30), (0.30, 2.42), (0.40, 2.46), (0.40, 2.56), (0.0, 2.58)]
    if lod:
        pr = [(0.0, -1.5), (0.95, -0.75), (1.0, 0.32), (0.62, 0.55), (0.32, 2.42), (0.0, 2.58)]

    def paint(p, a):
        c = np.where((np.floor(a / TAU * 8 + 0.25).astype(int) % 2 == 0)[:, None], RED, WHITE); y = p[:, 1]
        rust = np.clip(fbm(np.stack([a * 2.2, y * 0.6, a * 0], 1), 3, 4) * 1.5 - 0.25 + 0.35 * smooth(0.75, 0.55, y) * smooth(-0.4, 0.5, y), 0, 0.8); c = mix(c, lin("#9a5a2c"), rust)
        gull = smooth(2.35, 2.6, y) * 0.4; return mix(c, WHITE, gull)
    # sectors with their own edges, so a stripe ends where it ends
    P = Piece(); s = 8
    for i in range(s):
        a0 = (i - 0.25) * TAU / s; g = lathe(pr, 1 if lod else 2, lambda p, a, i=i, a0=a0: paint(p, np.full(len(p), a0 + 0.5 * TAU / s)), "paint", crease=38, a0=a0, a1=a0 + TAU / s); P.add(g)
    P.add(ball(0.30, mix(RED, CORAL, 0.2), "paint", 6 if lod else 10, 4 if lod else 6, (0, 3.22, 0)), pole((0, 2.5, 0), (0, 3.0, 0), 0.05, IRON, segs=1, sides=5))
    if lod:
        return bake(weather(P, afloat=True), far=1.6, rays=24)
    P.add(lathe([(0.12, 2.58), (0.13, 2.62), (0.12, 2.86), (0.05, 2.92), (0, 2.92)], 8, LAMP, "lamp", crease=50), [pole((0.17 * math.cos(a), 2.55, 0.17 * math.sin(a)), (0.10 * math.cos(a), 2.98, 0.10 * math.sin(a)), 0.014, IRON, segs=1, sides=4) for a in (0.5, 2.07, 3.64, 5.21)])
    for i in range(4):   # lifting eyes, and a rail to hold on to
        a = i * TAU / 4 + 0.4; P.add(torus(0.10, 0.026, IRON * 1.2, "paint", 7, 3, (0.80 * math.sin(a), 0.60, 0.80 * math.cos(a)), RY(a)))
    P.add(torus(1.03, 0.075, DARK * 0.8, "wood", 16, 5, (0, 0.10, 0), RX(math.pi / 2)))
    P.add([pole((0.52 * math.sin(a) * 0.93 + d * math.cos(a), 0.72, 0.52 * math.cos(a) * 0.93 - d * math.sin(a)), (0.33 * math.sin(a) + d * math.cos(a), 2.30, 0.33 * math.cos(a) - d * math.sin(a)), 0.018, IRON * 1.3, "paint", segs=1, sides=4) for a in (0.0,) for d in (-0.15, 0.15)],
          [pole(((0.52 - 0.022 * i * 1.6) * 0.0 - 0.15, 0.95 + i * 0.3, 0.50 - i * 0.038), (0.15, 0.95 + i * 0.3, 0.50 - i * 0.038), 0.016, IRON * 1.3, "paint", segs=1, sides=4) for i in range(5)])
    return bake(weather(P, afloat=True), far=1.6, rays=40)


def daymark(lod=0):
    """A post in the shallows that says which side to keep: three piles leaned together, a coral triangle, a white band."""
    h = Hand(97); P = Piece(); foot = -6.5; top = 3.9
    c = lambda n: np.vstack([np.repeat(h.tone(BEAM)[None], 3, 0), np.repeat(h.tone(BEAM)[None], n - 3, 0)])
    q = np.array([foot, *WET, 1.7, top]); s = 5 if lod else 8
    P.add(sweep(np.stack([q * 0, q, q * 0], 1), tube_profile(0.17, s), c(6), "wood", np.linspace(1.15, 0.9, 6)))
    for i in range(0 if lod else 3):
        a = i * TAU / 3 + 0.5; d = np.array([math.sin(a), 0, math.cos(a)]); t = np.array([foot, *WET, 1.55]); P.add(sweep(np.stack([d[0] * (0.30 - 0.20 * (t - foot) / 8 + 0.72 * (1.55 - t) / 8), t, d[2] * (0.30 - 0.20 * (t - foot) / 8 + 0.72 * (1.55 - t) / 8)], 1), tube_profile(0.125, 7), c(5)[:5], "wood"))
    P.add([lash((0, y, 0), (0, 1, 0), 0.30, h, 0.10) for y in (1.16, 1.32)] if not lod else None)
    band = lathe([(0.178, 1.75), (0.172, 2.35)], s, WHITE, "paint"); P.add(band)
    # the board: slats behind a frame, so it reads as made and not as printed
    y0, y1, w = 2.62, 4.35, 1.02
    if lod:
        P.add(Geo([(-w, y0, 0.2), (w, y0, 0.2), (0, y1, 0.2), (-w, y0, 0.14), (w, y0, 0.14), (0, y1, 0.14)], [(0, 1, 2), (3, 5, 4)], np.array([(0, 0, 1)] * 3 + [(0, 0, -1)] * 3), mix(CORAL, RED, 0.45), "paint"))
        return bake(weather(P), far=1.4, rays=24)
    for i in range(6):
        a, b = y0 + (y1 - y0) * i / 6, y0 + (y1 - y0) * (i + 1) / 6; hw = w * (1 - ((a + b) / 2 - y0) / (y1 - y0)) ; P.add(board((-hw, (a + b) / 2, 0.2), (hw, (a + b) / 2, 0.2), (b - a) - 0.02, 0.035, h.tone(mix(CORAL, RED, 0.25), 0.06), m="paint", up=(0, 0, 1)))
    for a, b in (((-w - 0.06, y0 - 0.04), (w + 0.06, y0 - 0.04)), ((-w - 0.02, y0 - 0.08), (0.03, y1 + 0.1)), ((w + 0.02, y0 - 0.08), (-0.03, y1 + 0.1))):
        P.add(board((a[0], a[1], 0.235), (b[0], b[1], 0.235), 0.12, 0.045, h.tone(WHITE, 0.03), m="paint", up=(0, 0, 1)))
    P.add(ball(0.10, LAMP, "lamp", 7, 5, (0, top + 0.72, 0.02)), pole((0, top - 0.1, 0.02), (0, top + 0.66, 0.02), 0.045, IRON, segs=1, sides=5), lathe([(0.0, 0.17), (0.13, 0.10), (0.14, 0.06), (0, 0.07)], 7, IRON, "paint").at(0, top + 0.72, 0.02))
    P.add([pole((-0.16, y, 0.10), (0.16, y, 0.24 - 0.1), 0.02, IRON, segs=1, sides=4) for y in (0.9, 1.5)])
    return bake(weather(P), far=1.4, rays=40)


# ======================================================================
# the swing, and what hangs between posts
# ======================================================================

SWING_BEAM = 4.05  # where the ropes are tied: swing the seat about this height


def swing(lod=0):
    """A swing standing in the sea: two crossed pairs of driftwood, a beam, two ropes and a board. Looks out along +z."""
    h = Hand(101); P = Piece(); foot = -2.6; y = SWING_BEAM; n = 5 if lod else 7
    for x in (-1.7, 1.7):
        for s in (-1, 1):
            a, b = np.array([x * 1.10, foot, s * 1.55]), np.array([x * 0.98, y + 0.42, -s * 0.20]); q = np.array([0, *((np.array(WET[1:]) - foot) / (y + 0.42 - foot)), 0.72, 1.0]); path = a + (b - a) * q[:, None] + np.stack([h.g(0.02, 5), q * 0, h.g(0.03, 5)], 1)
            P.add(sweep(path, tube_profile(0.095, n), grain(h, h.tone(DRIFT, 0.06), 5), "wood", [1.25, 1.12, 1.1, 0.98, 0.8]))
        if not lod:
            P.add(lash((x * 0.99, y + 0.05, 0), (1, 0, 0), 0.16, h, 0.24))
    s = np.linspace(-1, 1, 3 if lod else 6); P.add(sweep(np.stack([s * 2.15, y + 0.13 + 0.07 * (1 - s * s), s * 0], 1), tube_profile(0.10, n), grain(h, h.tone(DRIFT, 0.05), len(s)), "wood", 1 + 0.12 * s))
    P.add(swing_seat_parts(h, y, lod))
    if not lod:
        # flowers wound round the beam and down the posts a little: somebody was married here
        t = np.linspace(-1, 1, 19); q = np.stack([t * 1.75, y + 0.15 + 0.07 * (1 - t * t) + 0.11 * np.sin(t * 17), 0.13 * np.cos(t * 17)], 1); P.add(blossoms(h, q, 0.10, (PINK, CREAM, CORAL, CREAM), leaf=1.3))
        for sx in (-1, 1):
            P.add(blossoms(h, sag((sx * 1.72, y + 0.05, 0.12), (sx * 0.62, y + 0.02, 0.12), 0.42, 7), 0.10, (CREAM, PINK, SUN), leaf=1.2))
    return bake(weather(P), far=1.8, rays=24 if lod else 40)


def swing_seat_parts(hand, y, lod=0):
    out = [board((-0.42, y - 3.15, 0), (0.42, y - 3.15, 0), 0.26, 0.05, hand.tone(PLANK, 0.05))]
    for x in (-0.36, 0.36):
        out.append(rope([(x, y + 0.02, 0), (x, y - 1.6, 0), (x, y - 3.18, 0)], 0.020, hand.tone(ROPE, 0.04), 4 if lod else 5))
        if not lod:
            out += [lash((x, y + 0.16, 0), (1, 0, 0), 0.115, hand, 0.12), ball(0.045, ROPE, "wood", 6, 4, (x, y - 3.21, 0)), ball(0.032, ROPE, "wood", 5, 3, (x, y - 2.1, 0))]
    return out


def blossoms(hand, path, r, cols, leaf=0.0, every=1):
    """Flowers strung along a line, each looking its own way, with a leaf now and then."""
    P, T, N, C, W = [], [], [], [], []
    for i, at in enumerate(np.asarray(path, float)[::every]):
        a = i * 2.4 + hand.u(0, 0.6); d = unit(np.array([math.cos(a) * 0.8, 0.25 + hand.g(0.3), math.sin(a) * 0.9])); w = (0.35, (i * 0.13) % 1.0)
        bloom(hand, P, T, N, C, W, at + d * r * 0.4, d, r * hand.u(0.85, 1.25), hand.pick(cols), w)
        if leaf and i % 2 == 0:
            e = unit(np.array([math.cos(a + 2), -0.5, math.sin(a + 2)])); s = unit(np.cross(e, (0, 1, 0.1))) * r * 0.38 * leaf; k = len(P); g = hand.tone(hand.pick([GREEN, LEAFDARK]), 0.1)
            P += [at, at + e * r * 1.1 * leaf + s, at + e * r * 2.4 * leaf, at + e * r * 1.1 * leaf - s]; N += [unit(e + [0, 1, 0])] * 4; C += [g * 0.6, g, g * 1.15, g]; W += [w] * 4; T += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
    return Geo(P, T, N, np.clip(C, 0, 1), "leaf", W)


SPAN = 6.0  # posts stand as far apart as the pier's pieces


def garland_flags(lod=0):
    """Pennants from (0, 0, 0) to (6, 0, 0): hang it at any height."""
    h = Hand(103); return bake(Piece().add(pennants(h, (0, 0, 0), (SPAN, 0, 0), 0.42, 12, 0.32, square=True, long=0.40, seg=2)), far=0.8, rays=16)


def garland_flowers(lod=0):
    """Frangipani on a string, from (0, 0, 0) to (6, 0, 0)."""
    h = Hand(107); q = sag((0, 0, 0), (SPAN, 0, 0), 0.55, 12); f = sag((0.05, 0, 0), (SPAN - 0.05, 0, 0), 0.55, 24)
    P = Piece().add(rope(q, 0.012, ROPE, 3), blossoms(h, f, 0.11, (CREAM, CREAM, PINK, SUN, CREAM, CORAL), leaf=1.25))
    for i in (6, 12, 18):   # tassels
        P.add(rope([f[i], f[i] + [0, -0.34, 0]], 0.008, ROPE, 3), blossoms(h, f[i] + np.array([[0, -0.17, 0], [0, -0.34, 0]]), 0.10, (CORAL, SUN, PINK)))
    return bake(P, far=0.8, rays=16)


def garland_post(lod=0):
    """A bamboo post for them, planted in sand or lashed to a rail: line at 2.6 m."""
    h = Hand(109); P = Piece(); q = np.array([-0.6, 0.0, 0.9, 1.8, 2.72]); P.add(sweep(np.stack([0.02 * np.sin(q * 2), q, q * 0], 1), tube_profile(0.045, 7), grain(h, BAMBOO, 5, 0.06), "wood", [1.15, 1.1, 1.02, 0.96, 0.9]))
    P.add([lathe([(0.046, -0.012), (0.056, 0), (0.046, 0.012)], 7, BAMBOO2, crease=70).at(0.02 * math.sin(y * 2), y, 0) for y in (0.45, 1.05, 1.6, 2.15)], lash((0.0, 2.58, 0), (0, 1, 0), 0.045, h, 0.09))
    P.add(blossoms(h, np.array([[0.05 * math.cos(a), 2.60 + 0.02 * a, 0.05 * math.sin(a)] for a in np.linspace(0, 9, 5)]), 0.09, (PINK, CREAM, CORAL), leaf=1.4))
    return bake(weather(P, water=False), far=0.8, ground=0.0, rays=24)


# ======================================================================
# the glass float
# ======================================================================

FLOAT_R = 0.42


def float_glass(lod=0):
    """Blown, so not quite round, thicker at the bottom, with the seal where the pipe came off. 2 x 0.42 m."""
    g = ball(FLOAT_R, (1, 1, 1), "glass", 22, 13); d = unit(g.p); wob = 1 + 0.012 * vnoise(d * 1.7 + 3.1, 5); g.p = d * FLOAT_R * wob[:, None]
    g.c = mix(mix(lin("#5fd0b8"), lin("#1f8f86"), smooth(0.35, -0.9, d[:, 1])), lin("#c9f3df"), smooth(0.86, 1.0, np.abs(d[:, 1])) * 0.5)
    seal = lathe([(0.0, -0.035), (0.055, -0.03), (0.075, -0.008), (0.07, 0.01)], 12, lin("#2a9a8c"), "glass", crease=80).at(0, -FLOAT_R + 0.004, 0); seal.n = seal.n; return Piece().add(g, seal)


def float_net(lod=0):
    """The net it was fished with: two families of cords wound over the ball, a ring at each end, a tail to lift it by."""
    h = Hand(113); P = Piece(); R = FLOAT_R + 0.012; n = 7; col = lin("#cfa869"); a = np.linspace(0.42, math.pi - 0.42, 8); knots = []
    for s in (-1, 1):
        for i in range(n):
            b = i * TAU / n + s * (a - a[0]) * 0.98; q = np.stack([np.sin(a) * np.cos(b), np.cos(a), np.sin(a) * np.sin(b)], 1) * (R + (0.004 if s > 0 else 0.0)); P.add(sweep(q, tube_profile(0.014, 4), h.tone(col, 0.07), "rope", cap=(False, False)))
    for j in range(1, 8):   # where they cross they are knotted
        for i in range(n):
            t = a[0] + (a[-1] - a[0]) * j / 8; b = i * TAU / n + (t - a[0]) * 0.98
            # both families meet where the turn between them is a whole share of the ring
            k = (2 * (t - a[0]) * 0.98) / (TAU / n)
            if abs(k - round(k)) < 0.30:
                tt = a[0] + round(k) * (TAU / n) / (2 * 0.98); b = i * TAU / n + (tt - a[0]) * 0.98; knots.append(np.array([math.sin(tt) * math.cos(b), math.cos(tt), math.sin(tt) * math.sin(b)]) * (R + 0.006))
    for q in knots:
        P.add(ball(0.029, h.tone(col, 0.08), "rope", 4, 2, q))
    for t, r in ((a[0], 0.020), (a[-1], 0.020)):
        P.add(torus(math.sin(t) * R, r, h.tone(col * 0.9, 0.05), "rope", 14, 4, (0, math.cos(t) * R, 0), RX(math.pi / 2)))
    top = math.cos(a[0]) * R; P.add([rope([(math.sin(a[0]) * R * math.cos(b), top, math.sin(a[0]) * R * math.sin(b)), (0.03 * math.cos(b), top + 0.12, 0.03 * math.sin(b))], 0.013, h.tone(col), 4, "rope") for b in np.arange(4) * TAU / 4])
    s = np.linspace(0, 1, 9); P.add(sweep(np.stack([0.09 * np.sin(s * TAU) * (s > 0), top + 0.12 + 0.20 * np.sin(s * math.pi), 0.0 * s], 1), tube_profile(0.017, 5), col, "rope"), ball(0.036, h.tone(col), "rope", 6, 4, (0, top + 0.13, 0)))
    P.add(sweep([(0.0, top + 0.12, 0), (0.12, top + 0.10, 0.05), (0.22, top - 0.02, 0.08), (0.30, top - 0.16, 0.10)], tube_profile(0.015, 5), h.tone(col), "rope", [1, 1, 1.1, 1.6]))
    return bake(P, far=0.35, rays=24, extra=[ball(FLOAT_R * 0.98, (1, 1, 1), "wood", 16, 10)])


# ======================================================================
# basalt: the arch, and the rock the lighthouse stands on
# ======================================================================
# Lava that cools slowly cracks into columns. So the rock here is grown, not carved: a crowd of
# cells seen from above, each with a foot and a head of its own, and only the faces that show.

BASALT = lin("#4a484c"); BASALT2 = lin("#7b7775"); BASALT3 = lin("#64564f"); LICHEN = lin("#b48c4c"); PALE = lin("#b9b2a2"); MOSS = lin("#84a043"); MOSS2 = lin("#557a30"); EARTH = lin("#5f4530")


def cells(sites, keep, reach):
    """Voronoi cells of the sites we keep: corners in order, and who is on the other side of each edge (-1: nobody)."""
    from scipy.spatial import Voronoi
    far = reach * 6; vor = Voronoi(np.vstack([sites, [[far, far], [-far, far], [far, -far], [-far, -far]]])); out = {i: [] for i in range(len(sites)) if keep[i]}
    for (a, b), (u, v) in zip(vor.ridge_points, vor.ridge_vertices):
        if u < 0 or v < 0:
            continue
        for me, other in ((a, b), (b, a)):
            if me in out:
                out[me].append((u, v, other if other in out else -1))
    V = vor.vertices; res = {}
    for i, es in out.items():
        c = sites[i]; e = []
        for u, v, o in es:
            p, q = V[u], V[v]
            if (p[0] - c[0]) * (q[1] - c[1]) - (p[1] - c[1]) * (q[0] - c[0]) < 0:
                p, q = q, p
            e.append((math.atan2(*(((p + q) / 2 - c)[::-1])), p, q, o))
        res[i] = [(p, q, o) for _, p, q, o in sorted(e, key=lambda x: x[0]) if np.linalg.norm(p - q) > 0.05]
    return res


def columns(hand, sites, keep, foot, head, warp, step=3.4, bare=None, seed=0, soft=0.16, low=-1e9, sea=True, slip=0.0):
    """Stand a column on every kept cell, from foot[i] to head[i]. warp(p) bends the finished rock.
    A column is a stack of drums, light at its top and dark at its foot: that is what tells it from a tree. bare(i): False where something
    else covers the top. low: feet under this get no floor. sea: the tide reaches it. slip: how far the drums have shifted on each other, m."""
    V, T, N, C, K = [], [], [], [], []; cs = cells(sites, keep, np.abs(sites).max() + 5); up = np.array([0.0, 1.0, 0.0]); drums = {}
    for i in cs:
        b, t = foot[i], head[i]; ys = [t]; deep = max(b, min(t, -0.6)) if sea else b
        while ys[-1] - deep > step * 0.8:
            ys.append(ys[-1] - step * hand.u(0.55, 1.35))
        ys = (ys[:-1] if len(ys) > 1 else ys) + ([deep] if deep > b + 0.5 and deep < t - 0.5 else []) + [b]; base = mix(mix(BASALT, BASALT2, hand.u(0, 1) if not slip else hand.u(0.55, 1.15)), BASALT3, hand.u(0, 0.6))
        drums[i] = (np.array(ys[::-1]), [base * (1 + hand.g(0.11 if not slip else 0.06)) for _ in range(len(ys))], [(hand.g(slip, 2), 1 + slip * (1.2 + hand.g(0.4))) if slip else (np.zeros(2), 1.0) for _ in range(len(ys))])
    for i, edges in cs.items():
        c = sites[i]; b, t = foot[i], head[i]; ys, tone, off = drums[i]; own = len(V)
        for p, q, o in edges:
            spans = [(b, t)] if o < 0 else [(b, min(t, foot[o])), (max(b, head[o]), t)]
            n = unit(np.array([q[1] - p[1], -(q[0] - p[0])])); n = n if np.dot(n, (p + q) / 2 - c) > 0 else -n; rp, rq = unit(p - c), unit(q - c)
            n0, n1 = unit(n * (1 - soft) + rp * soft), unit(n * (1 - soft) + rq * soft)
            for lo, hi in spans:
                for d in range(len(ys) - 1):
                    y0, y1 = max(lo, ys[d]), min(hi, ys[d + 1])
                    if y1 - y0 < 0.06:
                        continue
                    # a ring at the tide's edge, so the wet band ends where it ends
                    cut = [y0] + [w for w in (0.7, 2.3) if sea and y0 + 0.5 < w < y1 - 0.5] + [y1]; k0 = len(V); f = lambda y: 0.74 + 0.36 * ((y - ys[d]) / max(0.1, ys[d + 1] - ys[d])) ** 0.6
                    P, Q = (c + (e - c) * off[d][1] + off[d][0] for e in (p, q))
                    for y in cut:
                        V.extend([(P[0], y, P[1]), (Q[0], y, Q[1])]); N.extend([(n0[0], 0.0, n0[1]), (n1[0], 0.0, n1[1])]); C.extend([tone[d] * f(y)] * 2)
                    for r in range(len(cut) - 1):
                        a = k0 + r * 2; T.extend([(a, a + 1, a + 3), (a, a + 3, a + 2)])
        poly = c + (np.array([p for p, q, o in edges]) - c) * off[len(ys) - 2][1] + off[len(ys) - 2][0]; w = np.linalg.norm(poly - c, axis=1).mean()
        for y, s, on, col in ((t, 1, bare is None or bare(i), tone[-2]), (b, -1, b > low, tone[0])):
            if not on or len(poly) < 3:
                continue
            q = len(poly); k = len(V); inner = c + (poly - c) * 0.78; dome = 0.11 * w * s; out = unit(poly - c) * 0.55
            V.extend([(v[0], y, v[1]) for v in poly]); N.extend(unit(np.stack([out[:, 0], np.full(q, s * 0.85), out[:, 1]], 1))); C.extend([col * (1.18 if s > 0 else 0.82)] * q)
            V.extend([(v[0], y + dome, v[1]) for v in inner]); N.extend([up * s] * q); C.extend([col * (1.05 if s > 0 else 0.74)] * q)
            for j in range(q):
                j2 = (j + 1) % q; T.extend([(k + j, k + j2, k + q + j2), (k + j, k + q + j2, k + q + j)])
            T.extend([(k + q, k + q + j, k + q + j + 1) for j in range(1, q - 1)])
        K.extend([i + 1] * (len(V) - own))
    g = Geo(np.array(V), np.array(T), np.array(N), np.array(C), "rock"); g.kin = np.array(K); y0 = g.p.copy(); g.p = warp(g.p)
    e = 0.01; J = np.stack([(warp(y0 + np.eye(3)[a] * e) - g.p) / e for a in range(3)], -1); g.n = unit(np.einsum("nij,nj->ni", np.linalg.inv(J).transpose(0, 2, 1), g.n)); g.wind_up(); return g


def grass_edge(hand, line, out, drop, reach, col, tooth=0.42, seed=0, sway=(0.15, 0.45)):
    """Grass hanging over an edge: the same ragged skirt as thatch, but alive. line: points; out: which way is out, per point."""
    line = np.asarray(line, float); L = np.linalg.norm(np.diff(line, axis=0), axis=1); s = np.concatenate([[0], np.cumsum(L)]); k = max(2, int(round(s[-1] / tooth))); t = np.linspace(0, s[-1], k + 1)
    at = lambda q: np.stack([np.interp(t, s, np.asarray(q, float)[:, i]) for i in range(3)], 1); P, o = at(line), unit(at(out)); n = unit(o + np.array([0, 0.9, 0])); fall = unit(o * 0.35 + np.array([0, -1.0, 0]))
    g = fringe(hand, P - o * reach, P + o * 0.05, n, drop * hand.u(0.5, 1.5, k + 1), 0.16, fall, 1.0, seed, sway, root=0.1); lum = (g.c / (STRAW * 0.8)).mean(1, keepdims=True)
    tone = mix(MOSS2, col, np.clip(0.5 + 0.8 * fbm(g.p * 0.5, 2, seed + 3), 0, 1)); g.c = np.clip(tone * lum ** 1.2, 0, 1); g.m = "leaf"; return g


def rock_age(g, seed=0, tide=True, moss_from=5.0, moss=1.0, splash=2.6):
    """What grows on rock, and what the sea does to it."""
    x, y, z = g.p.T; a = fbm(g.p * 0.16, 3, seed + 1); b = fbm(g.p * 0.55, 3, seed + 2); f = fbm(g.p * 1.8, 2, seed + 3); up = g.n[:, 1]; c = g.c
    dry = smooth(splash, splash + 3.0, y + 1.2 * b) if tide else np.ones(len(y))
    c = mix(c, LICHEN * 0.85, np.clip(smooth(0.12, 0.62, a + 0.5 * b), 0, 1) * 0.42 * dry)
    c = mix(c, PALE, np.clip(smooth(0.25, 0.7, b - 0.6 * a), 0, 1) * 0.40 * dry)
    if moss:
        m = smooth(moss_from, moss_from + 5, y + 2.0 * b) * np.clip(smooth(0.25, 0.8, up) * smooth(-0.42, 0.10, b + 0.6 * f) + 0.75 * smooth(0.05, 0.55, b + 0.35 * a) * smooth(0.02, 0.35, up), 0, 1) * moss
        c = mix(c, mix(MOSS2, MOSS, 0.5 + 0.5 * f[:, None]), np.clip(m, 0, 0.9))
    if tide:
        yy = y + 0.5 * b + 0.2 * f; wet = 1 - smooth(splash - 1.6, splash, yy); c = c * mix(np.ones(3), np.array([0.44, 0.42, 0.42]), wet)
        c = mix(c, lin("#5f7d34") * 0.55, smooth(1.1, 0.5, yy) * smooth(-3.0, -0.4, yy) * 0.80)
        c = mix(c, lin("#d3c8ae") * 0.62, smooth(0.0, 0.5, f + 0.5 * b) * smooth(0.6, 1.1, yy) * smooth(2.0, 1.3, yy) * 0.55)
        c = mix(c, lin("#5a7566") * 0.5, smooth(-1.0, -5.0, yy) * 0.85)
    g.c = np.clip(c, 0, 1); return g


def scatter(hand, x0, x1, z0, z1, gap, jitter=0.30):
    """A loose honeycomb of points."""
    out = []; r = 0; z = z0
    while z <= z1:
        x = x0 + (gap / 2 if r % 2 else 0)
        while x <= x1:
            out.append((x + hand.g(jitter * 0.45) * gap, z + hand.g(jitter * 0.45) * gap)); x += gap
        z += gap * 0.866; r += 1
    return np.array(out)


ARCH_MID = 0.6  # the middle of the way through, m east of the origin


def arch_shape():
    """The arch as three curves: how high it stands, how thick it is, how high the hole goes."""
    X = np.array([-19.2, -17.4, -15.2, -12.0, -8, -4, 0, 4, 8, 12.0, 14.9, 17.2, 19.0]); H = np.array([1.5, 8.5, 16.0, 20.2, 22.8, 23.6, 22.4, 20.6, 19.4, 17.6, 13.0, 6.2, 1.2]); D = np.array([2.0, 4.6, 6.2, 6.4, 5.4, 4.3, 3.9, 4.0, 4.9, 6.0, 5.6, 4.0, 1.6])
    top = lambda x: np.interp(x, X, H); half = lambda x: np.interp(x, X, D)
    # the hole: straight-sided at the water, round at the top, a little lop-sided
    hole = lambda x: 16.0 * np.clip(1 - np.abs((x - ARCH_MID) / 8.7) ** 3.2, 0, 1) ** 0.6 - 0.9 * smooth(0, 6, x - ARCH_MID)
    return top, half, hole


def sea_arch(lod=0):
    """A piece of an old lava flow the sea has gone through. You ride through it along z.
    34 m across, 24 high with what grows on it; the way through is 15 m wide at the water and 15 high. Its feet go down to -12.5."""
    h = Hand(131); P = Piece(); gap = 3.3 if lod else 1.8; top, half, hole = arch_shape()
    st = scatter(h, -20 - 2 * gap, 20 + 2 * gap, -12 - 2 * gap, 12 + 2 * gap, gap); x, z = st.T; wob = 0.7 * vnoise(np.stack([x * 0.35, z * 0 + 3, z * 0], 1), 3)
    edge = half(x) + wob - np.abs(z)   # metres in from the face
    keep = (edge > 0) & (x > -19) & (x < 18.8); n = len(st); rnd = h.u(0, 1, n); head = top(x) + h.g(0.45, n); foot = np.full(n, -12.5)
    # organ pipes: the outer rows stop short, some far down
    k = edge < gap * 0.72; head = np.where(k & (rnd < 0.62), head * (0.35 + 0.5 * h.u(0, 1, n)), head); head = np.where((edge >= gap * 0.72) & (edge < gap * 1.5) & (rnd < 0.35), head - h.u(1.0, 4.0, n), head)
    o = hole(x); inside = np.abs(x - ARCH_MID) < 7.85 + gap / 2; over = inside & (o > 0.5); foot = np.where(over, o + 0.25 * np.abs(z) + h.u(-0.15, 1.0, n), foot); gone = inside & ~over
    # over the hole nothing may stop short: it would hang there
    head = np.where(over, np.maximum(head, foot + np.maximum(3.2, 0.62 * (top(x) - o))), head); keep &= ~gone; keep &= head - foot > 0.6
    stub = ~keep & (np.abs(x - ARCH_MID) > 10.4) & (edge > -gap * 1.8) & (rnd < 0.6) & (np.abs(x) < 20); head = np.where(stub, h.u(-1.5, 2.8, n), head); foot = np.where(stub, -12.5, foot); keep |= stub

    def warp(p):
        q = p.copy(); y = p[:, 1]; s = 1 - 0.0052 * (y - 4); mid = ARCH_MID
        q[:, 0] = mid + (p[:, 0] - mid) * s + 0.55 * np.sin(y * 0.14 + p[:, 2] * 0.21) - 0.25; q[:, 2] = p[:, 2] * (1 - 0.0075 * (y - 4)) + 0.50 * np.sin(y * 0.12 + p[:, 0] * 0.17 + 1.0); q[:, 1] = y + 0.35 * np.sin(p[:, 0] * 0.5 + p[:, 2] * 0.7) * smooth(3, 12, y)
        return q
    turf = keep & ~stub & (edge > gap * 0.4) & (head > top(x) - 1.2) & (np.abs(x) < 13)
    P.add(rock_age(columns(h, st, keep, foot, head, warp, 30.0 if lod else 6.2, lambda i: not turf[i], 7, 0.32, low=-12, sea=not lod, slip=0.0 if lod else 0.035), 9))
    # the line one of the glass floats hangs in, six metres up (content/floats.ts): somebody has made it fast up there
    y = np.array([17.2, 14.0, 10.5, 7.6, 6.95]); P.add(rope(np.stack([0.05 * np.sin(y * 0.9), y, 0.04 * np.sin(y * 1.3 + 1)], 1)[::2 if lod else 1], 0.05, ROPE * 0.9, 3 if lod else 5, "rope"))
    # a dark heart, so the hair-cracks between columns show rock and not sky. Kept well inside the inner faces.
    a = np.array([-13.6, -12.0, -10.75, -10.7, -7.0, -3.2, 0.6, 4.4, 8.2, 11.9, 11.95, 13.0, 13.8]); ring = []
    for ax in a:
        y1 = top(ax) - 2.4; y0 = hole(ARCH_MID + (ax - ARCH_MID) * 0.80) + 2.2 if abs(ax - ARCH_MID) < 11.32 else -10; w = max(0.3, half(ax) - 1.3 * gap); ring.append([(ax, y0, -w), (ax, y0, w), (ax, max(y1, y0 + 0.5), w * 0.9), (ax, max(y1, y0 + 0.5), -w * 0.9)])
    core = np.array(ring); m = len(a); q = warp(core.reshape(-1, 3)); mid = warp(core.mean(1, keepdims=True).repeat(4, 1).reshape(-1, 3)); i = np.arange(m - 1)[:, None] * 4; j = np.arange(4)[None]; j2 = (j + 1) % 4
    P.add(Geo(q, np.concatenate([np.stack([i + j, i + j2, i + 4 + j2], -1).reshape(-1, 3), np.stack([i + j, i + 4 + j2, i + 4 + j], -1).reshape(-1, 3)]), unit(q - mid + 1e-6), BASALT * 0.35, "rock"))

    # what grows on it: a thin green back that follows the rock, grass over its edges, shrubs, and what trails
    a, b = (9, 3) if lod else (19, 5); u = np.linspace(-12.6, 12.0, a); v = np.linspace(-1, 1, b); G = np.zeros((a, b, 3)); rough = lambda ux: half(ux) - 0.35 * gap * 0.5 + 0.7 * vnoise(np.array([[ux * 0.8, 1.0, 4.0]]), 6)[0]
    for i, ux in enumerate(u):
        for j, vv in enumerate(v):
            zz = vv * rough(ux); G[i, j] = (ux, top(ux) + 0.35 + 0.95 * (1 - abs(vv) ** 2.2) * min(1.0, (ux + 13.2) / 3, (12.6 - ux) / 3) + 0.45 * vnoise(np.array([[ux * 0.6, zz * 0.6, 0.0]]), 12)[0], zz)
    W = warp(G.reshape(-1, 3)); g = sheet(W.reshape(a, b, 3), (1, 1, 1), "rock")
    if g.n[:, 1].mean() < 0:
        g.n = -g.n; g.wind_up()
    q = fbm(W * 0.35, 3, 15)[:, None]; r = fbm(W * 1.3, 2, 16)[:, None]; g.c = np.clip(mix(mix(MOSS2, MOSS, np.clip(0.45 + 0.8 * q, 0, 1)), lin("#b3b45c"), np.clip(r * 0.8 + 0.05, 0, 0.6)) * (1 + 0.15 * r), 0, 1); g.n = unit(g.n + np.array([0, 0.5, 0])); P.add(g)
    R = W.reshape(a, b, 3); loop = np.concatenate([R[:, 0], R[-1, 1:], R[::-1, -1][1:], R[0, ::-1][1:]]); cen = np.array([0, 0, 0.0]); outw = loop - np.stack([np.clip(loop[:, 0], -11, 10.5), loop[:, 1], loop[:, 2] * 0], 1)
    P.add(grass_edge(h, loop, outw, 1.0, 0.7, MOSS, 2.4 if lod else 0.72, 21))
    if not lod:
        P.add(grass_edge(h, loop + np.array([0, 0.18, 0]) - unit(outw) * 0.8, outw, 0.8, 0.8, lin("#a3b552"), 0.95, 23))
        for i in range(11):  # shrubs, most of them near an edge, a few in flower
            ux = h.u(-12.5, 11.8); vv = h.pick((-1, 1)) * h.u(0.35, 0.98); p = warp(np.array([[ux, top(ux) + 0.75 - 0.6 * vv ** 4, vv * half(ux)]]))[0]; P.add(bush(h, p, h.u(1.3, 2.5), 8, PINK if i % 6 == 0 else None))
        for i in range(9):
            ux = h.u(-12.0, 11.0); s = h.pick((-1, 1)); L = h.u(2.4, 6.5); ys = np.linspace(0, 1, 5); q = warp(np.stack([ux + 0.25 * np.sin(ys * 5 + i), top(ux) + 0.1 - L * ys, s * (half(ux) + 0.45 + 0.25 * np.sin(ys * 3))], 1)); w = 0.30 * (1 - ys * 0.8) * (1 + 0.4 * np.sin(ys * 14)); c = h.tone(h.pick([MOSS, MOSS2, GREEN]), 0.12)
            pts = np.stack([q - np.array([1, 0, 0]) * w[:, None], q + np.array([0, 0, s * 0.12]), q + np.array([1, 0, 0]) * w[:, None]], 1); vine = sheet(pts, np.repeat((c * (1.05 - 0.35 * ys)[:, None])[:, None], 3, 1), "leaf", np.stack([np.repeat((ys ** 1.3 * 0.55)[:, None], 3, 1), np.full((5, 3), h.u(0, 1))], -1)); vine.n = unit(np.array([[0, 0.35, s]]) + 0 * vine.p); vine.wind_up(); P.add(vine)
    return bake(P, far=5.5, rays=32 if lod else 48)


# ======================================================================
# the wreck
# ======================================================================
RUST = lin("#98502d"); RUST2 = lin("#6b3a26"); RUST3 = lin("#c07c46"); RUST4 = lin("#3a251c"); FOULING = lin("#8a4433"); OLDTEAL = lin("#5d9c9a"); OLDWHITE = lin("#e4d8be")


def chain(path, r, col, step=0.24):
    """A chain, from far enough away: a line that swells and thins once for every link."""
    path = np.asarray(path, float); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]); k = max(3, int(s[-1] / step) * 2 + 1); t = np.linspace(0, s[-1], k)
    return sweep(np.stack([np.interp(t, s, path[:, i]) for i in range(3)], 1), tube_profile(r, 4), col, "rust", np.where(np.arange(k) % 2, 0.55, 1.35))


def bitten(P, F, col, m="rust", out=None):
    """A grid of plates, eaten away where F < 0. The last points before a hole slide to its edge, so holes are round and ragged, not stepped."""
    a, b = F.shape; Q = P.copy()
    for i in range(a):
        for j in range(b):
            if F[i, j] >= 0:
                continue
            best = 2.0; to = None
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
                x, y = i + di, j + dj
                if 0 <= x < a and 0 <= y < b and F[x, y] > 0:
                    k = F[i, j] / (F[i, j] - F[x, y])
                    if k < best:
                        best, to = k, P[i, j] + (P[x, y] - P[i, j]) * k
            if to is not None:
                Q[i, j] = to
    g = sheet(P, col, m); g.p = Q.reshape(-1, 3)
    if out is not None and np.einsum("ij,ij->", g.n, out.reshape(-1, 3)) < 0:
        g.n = -g.n
    f = F.ravel(); g.t = g.t[(f[g.t] > 0).any(1)]; g.wind_up(); return g


def torn(hand, g, F, out, longest=0.45):
    """Rags along the edge of a hole: plate does not end in a curve, it rips, here and there and never evenly. g: from bitten(), F: what it was bitten by, out: which way is off the plate."""
    edge = {}
    for a, b, c in g.t.tolist():
        for i, j, k in ((a, b, c), (b, c, a), (c, a, b)):
            edge.setdefault((min(i, j), max(i, j)), []).append(k)
    f = F.ravel(); P, C = [], []
    for (i, j), thirds in edge.items():
        if len(thirds) > 1 or f[i] >= 0 or f[j] >= 0:
            continue
        a, b = g.p[i], g.p[j]; e = b - a; L = np.linalg.norm(e)
        if L < 0.08:
            continue
        away = a - g.p[thirds[0]]; away = unit(away - e * (away @ e) / L ** 2); k = max(1, int(round(L / 0.30))); ends = np.sort(np.concatenate([[0, 1], (np.arange(1, k) + hand.u(-0.45, 0.45, k - 1)) / k]))
        for q0, q1 in zip(ends, ends[1:]):
            if hand.u() < 0.45:
                continue
            w = (q1 - q0) * L; tip = a + e * (q0 + (q1 - q0) * hand.u(-0.3, 1.3)) + away * min(longest, w * (0.12 + 1.5 * hand.u() ** 2.2)) + out * hand.g(0.09)
            P += [a + e * q0, a + e * q1, tip]; C += [g.c[i] * (1 - q0) + g.c[j] * q0, g.c[i] * (1 - q1) + g.c[j] * q1, RUST2 * hand.u(0.5, 1.1)]
    if not P:
        return Piece()
    P = np.array(P); t = np.arange(len(P)).reshape(-1, 3); n = unit(np.cross(P[t[:, 1]] - P[t[:, 0]], P[t[:, 2]] - P[t[:, 0]])); n = n * np.sign(n @ out + 1e-9)[:, None]; h = Geo(P, t, np.repeat(n, 3, 0), np.array(C), g.m); h.e[:] = 0.14; return Piece().add(h)


def rusted(p, base, amount, seed=0):
    """Paint, and what the sea has made of it: patches that eat in from the edges, and streaks that run down."""
    z, y = p[..., 2], p[..., 1]; s = np.sign(p[..., 0]) * 9.0
    patch = fbm(np.stack([z * 0.42, y * 0.55, s], -1), 4, seed); run = vnoise(np.stack([z * 2.6, y * 0.22, s], -1), seed + 5); fine = vnoise(np.stack([z * 1.7, y * 1.9, s], -1), seed + 9)
    k = np.clip(smooth(-0.34, 0.30, patch + 0.42 * run + amount - 0.35), 0, 1)
    r = mix(mix(RUST2, RUST, np.clip(0.55 + 0.9 * fine, 0, 1)), RUST3, np.clip(run * 0.7 + 0.12, 0, 0.75))
    return mix(base * (0.9 + 0.12 * fine[..., None]), r, k)


def wreck(lod=0):
    """The fore half of a small freighter that ran up on the reef one night and stayed: 26 m, bow in the air at +z, heeled over, the after end broken off and open, sinking into the reef.
    Her waterline is y = 0; she reaches 9 m over it and 7 m under (the reef takes the rest)."""
    h = Hand(149); P = Piece(); L0 = -10.6; full = 3.9; deck = 5.4; fdeck = lambda z: 7.45 + 0.62 * smooth(4, 13, z)
    top = lambda z: 6.25 + (1.95 + 0.75 * smooth(5, 13, z)) * smooth(3.2, 5.3, z)
    # rows up the side: the bottom in two, then strakes, each lapped over the one below it
    n = 3 if lod else 7; rows = [(0.0, 0.0), (0.13, 0.0)]
    for i in range(n):
        a, b = 0.20 + 0.80 * i / n, 0.20 + 0.80 * (i + 1) / n; rows += [(a, 0.0), (b, 0.0)] if lod else [(a, 0.0), (b, 0.055)]
    if lod:
        rows = rows[:3] + rows[3::2]
    v = np.array([r[0] for r in rows]); lap = np.array([r[1] for r in rows]); nv = len(v); nu = 12 if lod else 31
    s = np.linspace(0, 1, nu); s = 1 - (1 - s) ** 1.12

    def height(v_, z):
        t_, r = top(z), 1.5; y = np.where(v_ < 0.20, r * (1 - np.cos(v_ / 0.20 * math.pi / 2)), r + (t_ - r) * (v_ - 0.20) / 0.80); return y
    stem = lambda y: 10.0 + 3.1 * (np.clip(y, 0, 10) / 9.0) ** 1.5 - 0.9 * smooth(1.6, 0.0, y)

    def skin(s_, v_, side, off=0.0):
        ys = height(v_, np.full_like(v_, 13.0)); zs = stem(ys); z = L0 + (zs - L0) * s_; y = height(v_, z); t_ = np.clip((zs - z) / (13.5 - 0.62 * np.clip(y, 0, 9)), 0, 1)
        x = full * np.sin(np.clip(t_, 0, 1) * math.pi / 2) ** 0.92 * np.where(v_ < 0.20, np.sin(np.clip(v_ / 0.20, 0, 1) * math.pi / 2) ** 0.75, 1) * (1 - 0.10 * smooth(5.8, 7.5, y) * smooth(8, 2, z)) + off
        return np.stack([side * np.maximum(x, 0.02), y, z], -1)

    def whole(p, side):
        """How far from the nearest hole, m. Below zero there is no plate."""
        z, y = p[..., 2], p[..., 1]; nz = fbm(np.stack([z * 0.62, y * 0.8, z * 0 + side * 5], -1), 3, 31) + 0.45 * vnoise(np.stack([z * 1.9, y * 1.7, z * 0 + side * 3], -1), 33); f = z - (-6.2 + 2.6 * np.sin(y * 1.15 + side) - 0.45 * (y - 3) * side) + 1.9 * nz
        for zz, yy, rz, ry, sd in ((-1.6, 3.7, 1.9, 1.15, -1), (3.4, 2.6, 1.3, 0.8, -1), (0.6, 3.1, 2.3, 1.3, 1), (7.3, 3.5, 0.75, 0.42, 1), (-3.6, 5.9, 1.3, 0.9, 1), (9.2, 3.0, 0.8, 0.6, 1)):
            if sd == side:
                f = np.minimum(f, (np.sqrt(((z - zz) / rz) ** 2 + ((y - yy) / ry) ** 2) - 1) * min(rz, ry) + 0.55 * nz)
        return f
    def plate(side, ss, vv, off, coat=None, tone=1.0, more=0.0, foot=1.0):
        """A piece of her side. coat: one paint all over it. more: how much further gone it is than the next. foot: how dark its lower edge is, where the lap is."""
        S, Vv = np.meshgrid(ss, vv, indexing="ij"); p = skin(S, Vv, side, off); F = whole(p, side); y, z = p[..., 1], p[..., 2]
        base = np.where((y > top(z) - 0.95)[..., None], OLDWHITE, np.where((y > 3.55)[..., None], OLDTEAL, FOULING)) if coat is None else np.where((y > 3.55)[..., None], coat, FOULING)
        c = rusted(p, base, 0.10 + 0.40 * smooth(4, -8, z) + 0.34 * smooth(4.6, 2.6, y) + 0.22 * smooth(0.5, 0.0, top(z) - y) + more, 3) * tone
        c[:, 0] *= foot; g = bitten(p, F, mix(c, RUST4, smooth(0.42, 0.0, F) * 0.75), "rust", p * [1, 0, 0]); g.e[:] = 0.14; return g if lod else Piece().add(g, torn(h, g, F, np.array([side, 0.0, 0.0])))

    def facing(side, zz, vv, off):
        """A frame on her side: a place, and the matrix that turns +y out of the plate and +z up it."""
        u = np.array([(zz - L0) / (12.4 - L0)] * 3) + [0, 0.02, 0]; w = np.array([vv] * 3) + [0, 0, 0.03]; o, e, up = skin(u, w, side, off); up = unit(up - o); n = unit(np.cross(up, unit(e - o))); n = n if n[0] * side > 0 else -n; return o, np.stack([np.cross(n, up), n, up], 1)
    for side in (-1, 1):
        if lod:
            P.add(plate(side, s, v, lap[None]))
        else:
            P.add(plate(side, s[::2], np.array([0.0, 0.13, 0.20]), 0.0))
            for i in range(n):
                # Plates three metres long, the joints of one row over the middles of the next. Each has rusted, and buckled between its ribs, by itself.
                a, b = 0.20 + 0.80 * i / n, 0.20 + 0.80 * (i + 1) / n; ends = [0.0] + [q for q in np.arange(0.135 * (i * 0.618 % 1), 1.0, 0.135) if 0.04 < q < 0.96] + [1.0]
                for e0, e1 in zip(ends, ends[1:]):
                    k = max(3, int(round((e1 - e0) * 25)) + 1); off = np.array([0.0, 0.028, 0.055])[None] + np.full((k, 3), h.g(0.012)); off[1:-1, 1] -= h.u(0.02, 0.07); off[0] += 0.022 + abs(h.g(0.012)); off[-1] += h.g(0.012)   # each laps over the end of the one before, or light comes in between them
                    P.add(plate(side, np.linspace(max(e0 - 0.003, 0.0), e1, k), np.array([a, (a + b) / 2, b]), off, OLDWHITE if i == n - 1 else OLDTEAL, 1 + h.g(0.10), h.g(0.17), 0.72))
            # the line she was loaded to, what is left of it
            q = np.linspace(0.22, 0.985, 26); m = np.full(26, 0.5)
            for _ in range(5):
                m = 0.2 + 0.8 * (3.55 - 1.5) / (top(skin(q, m, side)[:, 2]) - 1.5)
            line = np.stack([skin(q, m + d, side, 0.075) for d in (-0.016, 0.016)], 1); f = whole(line, side); P.add(bitten(line, f - 0.1, rusted(line, OLDWHITE, 0.34, 4), "rust", line * [1, 0, 0]))
            # rust runs down from every seam and every hole, and it runs in lines
            for zz, i, L, w in zip(h.u(-5.0, 10.6, 26), h.r.integers(3, 8, 26), h.u(0.08, 0.36, 26), h.u(0.05, 0.17, 26)):
                q = np.linspace(0, 1, 4); r = skin(np.full(4, (zz - L0) / (12.4 - L0)), 0.198 + 0.80 * i / n - q * L, side, 0.08); r[:, 2] += 0.05 * np.sin(q * 4 + zz * 9)
                if whole(r, side).min() < 0.22:
                    continue
                # and it thins out into the paint: a run that ends in a point is a dagger
                paint = np.where((r[:, 1] > top(r[:, 2]) - 0.95)[:, None], OLDWHITE, np.where((r[:, 1] > 3.55)[:, None], OLDTEAL, FOULING)); w = w * (1 - 0.45 * q) * (1 + 0.25 * np.sin(q * 9 + zz * 5))
                run = mix(mix(RUST2 * 0.8, h.pick([RUST, RUST3, RUST]), (0.35 + 0.6 * q)[:, None]), paint * 0.92, smooth(0.15, 1.0, q)[:, None] * 0.94); g = sheet(np.stack([r - np.array([0, 0, 1]) * w[:, None], r + np.array([0, 0, 1]) * w[:, None]], 1), np.repeat(run[:, None], 2, 1), "rust"); g.n = g.n * np.sign((g.n[:, 0] * side).mean()); g.wind_up(); P.add(g)
            # portholes under the foredeck, where they slept
            for zz in (5.7, 6.75, 7.8, 8.85):
                o, M = facing(side, zz, 0.925, 0.05); P.add(lathe([(0.0, -0.02), (0.165, -0.02), (0.17, 0.045), (0.24, 0.05), (0.26, 0.0)], 9, lambda p, a_: np.where((np.hypot(p[:, 0], p[:, 2]) < 0.167)[:, None], RUST4 * 0.25, mix(OLDWHITE, RUST2, 0.55)), "rust", crease=35).xf(M, o))
        if not lod:   # the inside: rust all through, with the light coming in where the plates are gone
            s1, v1 = np.meshgrid(s[::3], np.array([0.0, 0.2, 0.4, 0.6, 0.8, 1.0]), indexing="ij"); q = skin(s1, v1, side, -0.10); f = whole(q, side); P.add(bitten(q, f - 0.06, rusted(q, RUST2, 0.6, 8) * 0.38, "rust", -q * [1, 0, 0]))

    # ribs. Forward they only show through the holes; aft they are all that is left
    for i, zr in enumerate(np.arange(-12.6, -2.0, 2.1 if lod else 1.32)):
        for side in (-1, 1):
            gone = h.u(0.50, 1.0) if zr < -9 else h.u(0.78, 1.0); m = 3 if lod else 6; vv = np.linspace(0.10, gone, m); q = skin(np.full(m, (zr - L0) / (12.4 - L0)), vv, side, -0.20); q[:, 2] = zr; lean = smooth(0.55, 1.0, vv) * h.g(0.35); q[:, 0] += lean; q[:, 2] += lean * 0.6
            P.add(sweep(q, tube_profile(0.15 if lod else 0.125, 4, 0.55, math.pi / 4), mix(RUST2, RUST, h.u(0, 0.9)), "rust", up=(0, 0, 1)))
    if not lod:
        for side in (-1, 1):   # stringers, that held the ribs at their distance
            for vv, a, b in ((0.42, -12.9, -3.5), (0.66, -11.4, -4.0)):
                zz = np.linspace(a, b, 7); q = skin((zz - L0) / (12.4 - L0), np.full(7, vv), side, -0.30); q[:, 2] = zz; q[:, 1] += 0.08 * np.sin(zz * 2.0); P.add(sweep(q, tube_profile(0.075, 4), h.tone(RUST), "rust"))
    wide = lambda z, y: np.interp(z, *(lambda Z: (Z, np.maximum(0.02, full * np.sin(np.clip((stem(np.full_like(Z, y)) - Z) / (13.5 - 0.62 * y), 0, 1) * math.pi / 2) ** 0.92)))(np.linspace(-13, 13.4, 60)))

    def floor(z0, z1, y, k, m, eaten, col, seed):
        zz = np.linspace(z0, z1, k); xx = np.linspace(-1, 1, m); w = wide(zz, float(np.mean(y(zz)))) - 0.10; q = np.stack([w[:, None] * xx[None], np.repeat(y(zz)[:, None], m, 1) + 0.10 * (1 - xx[None] ** 2), np.repeat(zz[:, None], m, 1)], -1)
        f = eaten(q); c = rusted(q[..., [1, 0, 2]] * [1, 1.4, 1] + [5, 0, 0], col, 0.42, seed); P.add(bitten(q, f, mix(c, RUST4, smooth(0.5, 0, f) * 0.6), "rust", np.broadcast_to([0.0, 1, 0], q.shape)))
    noise2 = lambda q, sd: fbm(np.stack([q[..., 0] * 0.6, q[..., 2] * 0.55, q[..., 1] * 0], -1), 3, sd)
    floor(-9.0, 4.7, lambda z: deck - 0.55 * smooth(-3, -9, z), 6 if lod else 13, 3 if lod else 7, lambda q: np.minimum(q[..., 2] + 7.0 + 1.6 * np.sin(q[..., 0] * 1.3) + 1.2 * noise2(q, 4), np.sqrt((q[..., 0] - 1.9) ** 2 + ((q[..., 2] + 4.4) * 0.7) ** 2) - 1.25 + 0.8 * noise2(q, 6)), lin("#7f8a80"), 21)
    floor(4.6, 12.75, fdeck, 5 if lod else 10, 3 if lod else 6, lambda q: np.sqrt((q[..., 0] + 1.6) ** 2 + (q[..., 2] - 6.4) ** 2) - 0.75 + 0.5 * noise2(q, 9), lin("#8b9486"), 23)
    # the wall under the foredeck, with its door standing open
    zb = 4.62; wb = wide(np.array([zb]), 6.6)[0] - 0.08; yb = lambda x: fdeck(zb) + 0.10 * (1 - (x / wb) ** 2)
    xs = [-wb, -0.45, 0.45, wb]
    for a, b, lo in ((xs[0], xs[1], deck), (xs[2], xs[3], deck), (xs[1], xs[2], deck + 1.75)):
        q = np.array([[(a + (b - a) * i / 2, lo + (yb(a + (b - a) * i / 2) - lo) * j / 2, zb) for j in range(3)] for i in range(3)]); P.add(bitten(q, np.ones((3, 3)), rusted(q[..., [2, 1, 0]], OLDWHITE, 0.38, 12), "rust", np.broadcast_to([0.0, 0, -1], q.shape)))
    P.add(Geo([(-0.5, deck, zb + 0.9), (0.5, deck, zb + 0.9), (0.5, deck + 1.8, zb + 0.9), (-0.5, deck + 1.8, zb + 0.9)], [(0, 1, 2), (0, 2, 3)], (0, 0, -1), RUST4 * 0.4, "rust"))
    # hatch: a coaming, and most of its boards
    hx, h0, h1, hy = 1.55, -4.2, 1.6, deck + 0.78
    for a, b in (((-hx, h0), (hx, h0)), ((hx, h0), (hx, h1)), ((hx, h1), (-hx, h1)), ((-hx, h1), (-hx, h0))):
        P.add(beam((a[0], deck + 0.36, a[1]), (b[0], deck + 0.36, b[1]), 0.10, 0.84, h.tone(mix(RUST, OLDWHITE, 0.35), 0.06), "rust", ch=0.03, up=(0, 1, 0)))
    P.add(Geo([(-hx, deck + 0.30, h0), (hx, deck + 0.30, h0), (hx, deck + 0.30, h1), (-hx, deck + 0.30, h1)], [(0, 1, 2), (0, 2, 3)], (0, 1, 0), RUST4 * 0.5, "rust"))
    for i in range(3 if lod else 9):
        zz = h0 + 0.35 + i * (1.9 if lod else 0.62)
        if not lod and i in (3, 6):
            continue
        P.add(board((-hx - 0.05, hy + 0.03, zz + h.g(0.03)), (hx + 0.05, hy + 0.03, zz + h.g(0.05)), 1.7 if lod else 0.58, 0.06, h.tone(mix(BLEACH, DRIFT, 0.5), 0.10) * 0.86, m="wood"))

    # the mast, still up; its boom, not
    mz = 2.7; mast = [(0, deck, mz), (0.06, deck + 4.0, mz - 0.10), (0.16, deck + 8.4, mz - 0.35)]
    P.add(sweep(mast, tube_profile(0.21, 5 if lod else 8), np.array([RUST2, mix(OLDWHITE, RUST3, 0.35), OLDWHITE * 0.9]), "rust", [1.1, 0.9, 0.5]))
    P.add(beam((-1.5, deck + 6.0, mz - 0.2), (1.6, deck + 5.8, mz - 0.2), 0.14, 0.14, h.tone(RUST), "rust", segs=1), sweep([(0.2, deck + 0.9, mz - 0.4), (1.7, deck + 2.5, mz - 3.4), (3.4, deck + 3.7, mz - 6.6)], tube_profile(0.13, 5 if lod else 7), np.array([RUST2, RUST, mix(RUST3, OLDWHITE, 0.3)]), "rust", [1.0, 1.0, 0.75]))
    rail = lambda side, a, b, k: (lambda zz: np.stack([side * (wide(zz, 8.0) - 0.02), top(zz) + 0.03, zz], 1))(np.linspace(a, b, k))
    for side in (-1, 1):
        q = skin(np.linspace(0.20 if side < 0 else 0.42, 1.0, 6 if lod else 14), np.full(6 if lod else 14, 1.0), side, 0.03); P.add(sweep(q + [0, 0.03, 0], tube_profile(0.075, 4 if lod else 5), h.tone(mix(OLDWHITE, RUST3, 0.45), 0.05), "rust"))
    P.add(sweep(np.stack([0 * v[1:], height(v[1:], np.full(nv - 1, 13.0)), stem(height(v[1:], np.full(nv - 1, 13.0))) + 0.02], 1), tube_profile(0.10, 4 if lod else 6), np.array([mix(RUST2, RUST3, 0.5 + 0.5 * math.sin(i * 2.3)) for i in range(nv - 1)]), "rust", up=(1, 0, 0)))
    if not lod:
        P.add([rope(q, 0.022, IRON * 1.2, 3, "rust") for q in (sag((0.15, deck + 8.2, mz - 0.3), (0, top(13) + 0.05, 12.6), 1.5, 8), [(0.15, deck + 8.2, mz - 0.3), (-1.2, deck + 5.8, mz - 0.4), (-1.55, deck + 3.4, mz - 0.5), (-1.62, deck + 1.2, mz - 0.6)], [(3.4, deck + 3.7, mz - 6.6), (3.45, deck + 2.3, mz - 6.7), (3.40, deck + 0.9, mz - 6.75)])], beam((3.4, deck + 0.95, mz - 6.75), (3.4, deck + 0.60, mz - 6.75), 0.22, 0.14, RUST2, "rust"))
        # foredeck: the windlass, bollards, two ventilators looking different ways
        wy = fdeck(9.2) + 0.09
        P.add([lathe([(0.0, -a), (0.42, -a), (0.42, -a + 0.08), (0.26, -a + 0.14), (0.26, a - 0.14), (0.42, a - 0.08), (0.42, a), (0, a)], 8, h.tone(RUST, 0.06), "rust", crease=60).xf(RZ(math.pi / 2), (x, wy + 0.62, 9.2)) for x, a in ((-0.72, 0.32), (0.72, 0.32))], lathe([(0, -0.10), (0.58, -0.10), (0.58, 0.10), (0, 0.10)], 9, h.tone(RUST2), "rust", crease=40).xf(RZ(math.pi / 2), (0, wy + 0.62, 9.2)), pole((-1.25, wy + 0.62, 9.2), (1.25, wy + 0.62, 9.2), 0.09, RUST4 * 1.6, "rust", 6, 1))
        P.add([beam((x, wy - 0.05, 9.2), (x, wy + 0.74, 9.2), 0.10, 0.62, h.tone(RUST2), "rust", up=(1, 0, 0), taper=(1.3, 0.8)) for x in (-1.15, -0.24, 0.24, 1.15)])
        for x, z_ in ((-1.55, 11.0), (1.55, 11.0)):
            w = wide(np.array([z_]), 8.0)[0] - 0.45; x = math.copysign(min(abs(x), w), x); y_ = fdeck(z_); P.add([lathe([(0.15, 0), (0.13, 0.5), (0.19, 0.56), (0.19, 0.66), (0, 0.70)], 7, h.tone(mix(RUST, OLDWHITE, 0.25)), "rust", crease=50).at(x, y_, z_ + d) for d in (-0.26, 0.26)])
        for x, z_, a in ((-1.5, 5.4, 0.5), (1.5, 5.4, -2.4)):
            y_ = fdeck(z_); q = np.array([(0, 0, 0), (0, 0.75, 0), (0, 1.12, 0.05), (0, 1.40, 0.22), (0, 1.50, 0.52), (0, 1.50, 0.66)]); c = np.array([RUST2, mix(OLDWHITE, RUST3, 0.3), OLDWHITE, OLDWHITE, mix(OLDWHITE, RUST, 0.4), RUST]); P.add(Piece().add(sweep(q, tube_profile(0.20, 8), c, "rust", [1.05, 1, 1.05, 1.35, 1.9, 2.0], cap=(False, False)), lathe([(0, 0), (0.37, 0)], 9, RUST4 * 0.4, "rust").xf(RX(math.pi / 2), (0, 1.50, 0.60))).xf(RY(a), (x, y_, z_)))
        # her anchor, on the low side, and the chain she let go
        hz = 10.35; hw = skin(np.array([(hz - L0) / (12.4 - L0)]), np.array([0.70]), -1)[0]; ax, ay, az = hw + [-0.22, -0.3, 0.1]; hole_ = lathe([(0.24, 0.10), (0.38, 0.10), (0.40, 0.0), (0.24, -0.02)], 10, RUST2, "rust").xf(RZ(math.pi / 2 - 0.35), (hw[0] - 0.02, hw[1] + 0.35, hw[2])); P.add(hole_)
        P.add(beam((ax, ay + 0.45, az), (ax - 0.05, ay - 0.95, az), 0.15, 0.18, h.tone(RUST2), "rust", ch=0.03), [sweep([(ax - 0.05, ay - 1.0, az), (ax - 0.10, ay - 0.95, az + 0.42 * d), (ax - 0.16, ay - 0.35, az + 0.62 * d)], box_profile(0.14, 0.30, 0.03), h.tone(RUST), "rust", [1.1, 1.0, 0.35], up=(1, 0, 0)) for d in (-1, 1)])
        P.add(chain([(-0.72, wy + 0.30, 9.4), (-0.75, wy + 0.10, 10.3), (-0.62, fdeck(11.3) + 0.1, 11.3)], 0.055, RUST2, 0.26))
        # green has found her
        for x, z_, sz in ((2.1, 7.6, 1.0), (-2.5, 7.9, 1.2), (-2.9, 3.4, 1.05)):
            P.add(bush(h, np.array([math.copysign(min(abs(x), wide(np.array([z_]), 8.0)[0] - 0.3), x), (fdeck(z_) if z_ > 4.6 else deck) + 0.05, z_]), sz, 8))
        for side, u in ((-1, 0.86), (-1, 0.815), (1, 0.80), (1, 0.90)):
            m = 5; t = np.linspace(0, 1, m); vv = 1.0 - t * h.u(0.18, 0.42); q = skin(np.full(m, u), vv, side, 0.13); q[:, 2] += 0.12 * np.sin(t * 5 + u * 40); w = 0.17 * (1 - 0.8 * t) * (1 + 0.4 * np.sin(t * 14 + u * 60)); c = mix(h.tone(h.pick([MOSS, MOSS2, GREEN]), 0.1), lin("#4a5a2c"), 0.55) * 0.62; g = sheet(np.stack([q - np.array([0, 0, 1]) * w[:, None], q + [side * 0.10, 0, 0], q + np.array([0, 0, 1]) * w[:, None]], 1), np.repeat((c * (1.05 - 0.35 * t)[:, None])[:, None], 3, 1), "leaf", np.stack([np.repeat((t ** 1.3 * 0.4)[:, None], 3, 1), np.full((m, 3), h.u(0, 1))], -1)); g.n = unit(np.array([[side, 0.35, 0.0]]) + 0 * g.p); g.wind_up(); P.add(g)
    P.xf(RZ(0.19) @ RX(-0.155), (0.6, -2.85, -0.4))
    # what the tide has done to her, now that she lies as she lies
    for g in P.g:
        y = g.p[:, 1] + 0.35 * fbm(g.p * 0.7, 2, 5)
        if g.m == "leaf":
            continue
        wet = smooth(0.85, 0.15, y); g.c = g.c * mix(np.ones(3), np.array([0.50, 0.50, 0.52]), wet); g.c = mix(g.c, lin("#5f7d34") * 0.55, smooth(0.75, 0.2, y) * smooth(-2.6, -0.2, y) * 0.62); g.c = mix(g.c, lin("#cfc5ac") * 0.6, smooth(0.05, 0.5, fbm(g.p * 1.9, 2, 7)) * smooth(0.3, 0.7, y) * smooth(1.5, 0.9, y) * 0.5); g.c = mix(g.c, lin("#4f6f62") * 0.5, smooth(-0.8, -4, y) * 0.8)
    return bake(P, far=3.2, rays=32 if lod else 44)


# ======================================================================
# the light
# ======================================================================
LAMP_Y = 12.35  # the middle of the lamp, over the ground: a beam of light starts here


def lighthouse(lod=0):
    """A small whitewashed light on a knuckle of basalt, twelve metres to the lamp. Door at +z.
    The rock is let 4.5 m into the ground, so it can stand on a crooked headland."""
    h = Hand(163); P = Piece(); gap = 3.4 if lod else 2.0; st = scatter(h, -8.5, 8.5, -8.5, 8.5, gap); x, z = st.T; r = np.hypot(x * 0.96, z) + 0.5 * vnoise(np.stack([x * 0.5, z * 0.5, x * 0], 1), 5)
    head = 1.42 - 0.05 * np.abs(h.g(1, len(st))) - 2.1 * smooth(3.9, 7.2, r) + h.g(0.32, len(st)) * smooth(3.0, 4.6, r) - 0.9 * (h.u(0, 1, len(st)) < 0.35) * smooth(3.8, 5.0, r); keep = r < 6.6
    # a way up to the door: the columns there have been worn into steps
    way = (np.abs(x) < 1.5) & (z > 2.4); head = np.where(way, np.minimum(head, 1.40 - 0.42 * np.clip(np.floor((z - 2.6) / (gap * 0.86)) + 0, 0, 9)), head)
    g = rock_age(columns(h, st, keep, np.full(len(st), -4.5), head, lambda p: p.copy(), 3.0, None, 13, low=-4.4, sea=False), 17, tide=False, moss_from=-4.0, moss=1.0); P.add(g)
    n = 8 if lod else 16; y0 = 1.2

    def lime(p, a):
        y = p[:, 1]; c = np.where(((y > 5.35) & (y < 7.65))[:, None], mix(CORAL, RED, 0.25), WHITE); q = np.stack([np.sin(a) * 2.2, y * 0.35, np.cos(a) * 2.2], 1); run = fbm(q, 3, 7)
        c = c * (1 + 0.05 * run[:, None]); c = mix(c, lin("#b9a27c"), np.clip(smooth(0.05, 0.6, run) * 0.35 + 0.30 * smooth(2.6, 1.3, y) + 0.22 * smooth(9.6, 10.6, y), 0, 0.6)); return np.where((y < 1.95)[:, None], mix(BASALT2, PALE, 0.35), c)
    rad = lambda y: 1.95 - 0.62 * smooth(1.2, 11.5, y) ** 0.85 - 0.02 * y / 10
    ys = [1.95, 3.4, 5.34, 5.36, 7.64, 7.66, 9.0, 10.35]
    pr = [(2.15, y0), (2.12, 1.85), (2.02, 1.949)] + [(rad(y), y + 0.001) for y in ys] + [(1.62, 10.75), (1.95, 10.84), (1.95, 11.02), (0.0, 11.02)]
    # a band begins where it begins: its first and last rings are doubled
    if lod:
        pr = [(2.15, y0), (rad(1.9), 1.96), (rad(5.35), 5.349), (rad(5.35), 5.36), (rad(7.65), 7.64), (rad(7.65), 7.66), (rad(10.3), 10.3), (1.95, 10.9), (1.95, 11.02), (0.0, 11.02)]
    P.add(lathe(pr, n, lime, "paint", crease=30))
    # the lantern: mullions, the lamp, a coral hat with a fish on it
    m = 4 if lod else 7; R = 0.98; roof = [(1.32, 13.20), (1.30, 13.30), (0.98, 13.62), (0.58, 14.02), (0.22, 14.30), (0.10, 14.52), (0.0, 14.55)]
    P.add(lathe([(1.08, 11.02), (1.08, 11.36), (0.98, 11.38), (0.98, 11.02)] if not lod else [(1.06, 11.02), (1.02, 11.38), (0, 11.38)], n if lod else 16, WHITE * 0.96, "paint", crease=40), lathe(roof if not lod else roof[::2], m * 2, lambda p, a: mix(CORAL, RED, 0.2) * (0.92 + 0.10 * (np.round(a / TAU * m * 2) % 2))[:, None], "paint", crease=40), lathe([(0, 13.20), (1.32, 13.20)], m * 2, DARK, "paint"))
    P.add([pole((R * math.sin(a), 11.36, R * math.cos(a)), (R * math.sin(a), 13.22, R * math.cos(a)), 0.045, WHITE, "paint", 4 if lod else 5, 1, cap=(False, False)) for a in (np.arange(m) + 0.5) * TAU / m])
    P.add(lathe([(0.0, 11.45), (0.34, 11.55), (0.50, 11.95), (0.54, 12.35), (0.50, 12.75), (0.34, 13.05), (0.0, 13.12)], 6 if lod else 12, LAMP, "lamp", crease=60))
    # the walk round it
    q = 6 if lod else 11; a = np.arange(q + 1) * TAU / q; Rr = 1.86; ring = lambda y: np.stack([Rr * np.sin(a), 0 * a + y, Rr * np.cos(a)], 1)
    P.add([sweep(ring(y), tube_profile(rr, 4), mix(CORAL, RED, 0.2) if y > 11.9 else IRON, "paint", cap=(False, False)) for y, rr in (((12.02, 0.045),) if lod else ((12.02, 0.045), (11.68, 0.022), (11.35, 0.022)))])
    P.add([pole((Rr * math.sin(b), 11.0, Rr * math.cos(b)), (Rr * math.sin(b), 12.04, Rr * math.cos(b)), 0.035, IRON, "paint", 4, 1, cap=(False, False)) for b in a[:-1]])

    def set_in(b, y, w, hgt, col, arch=False, shut=None):
        """A door or a window let into the round wall at angle b."""
        ro = float(rad(y)) if not arch else 2.13; M = RY(b); o = Piece(); d = ro + 0.12
        top_ = [(w / 2 * math.cos(t), hgt + (0.42 * w * math.sin(t) if arch else 0)) for t in np.linspace(0, math.pi, 7 if arch else 2)]; loop = [(w / 2, 0)] + top_ + [(-w / 2, 0)]; e = np.array([(px, py, d - 0.10) for px, py in loop]); kk = len(e)
        o.add(Geo(e, [(0, i, i + 1) for i in range(1, kk - 1)], (0, 0, 1), col, "paint"), sweep([(px * 1.04, py * 1.01, d - 0.03) for px, py in loop], tube_profile(0.085, 4, 2.4 if arch else 1.4, math.pi / 4), mix(CREAM, PLANK, 0.25), "paint", up=(0, 0, 1), cap=(False, False)))
        if not arch:
            o.add(beam((-w * 0.75, -0.05, d + 0.05), (w * 0.75, -0.05, d + 0.05), 0.24, 0.08, mix(CREAM, PLANK, 0.3), "paint"), beam((0, 0.02, d - 0.08), (0, hgt, d - 0.08), 0.05, 0.05, CREAM, "paint", cap=(False, False)))
        if shut is not None:
            o.add([beam((s * w * 0.86, 0.0, d - 0.02), (s * w * 0.86, hgt, d - 0.02), w * 0.52, 0.045, shut, "paint", up=(0, 0, 1)) for s in (-1, 1)])
        return o.xf(M, (0, y, 0))
    glass_dark = lin("#3a3f3c")
    if lod:
        P.add(Geo([(-0.45, 1.4, 2.0), (0.45, 1.4, 2.0), (0.45, 3.3, 1.93), (-0.45, 3.3, 1.93)], [(0, 1, 2), (0, 2, 3)], (0, 0, 1), TEAL, "paint"))
    else:
        P.add(set_in(0.0, 1.42, 0.98, 1.62, TEAL, True), [set_in(b, y, 0.52, 0.86, glass_dark, shut=TEAL) for b, y in ((0.0, 5.95), (math.pi * 0.66, 3.7), (-math.pi * 0.66, 8.3))], set_in(0.0, 8.75, 0.46, 0.74, glass_dark))
        P.add(ball(0.045, SUN, "paint", 6, 4, (0.32, 2.3, 1.98)), [beam((-0.8 - i * 0.12, 1.40 - 0.18 * i, 2.35 + 0.36 * i), (0.8 + i * 0.12, 1.40 - 0.18 * i, 2.35 + 0.36 * i), 0.42, 0.2, h.tone(mix(BASALT2, PALE, 0.5)), "rock", ch=0.03, up=(0, 1, 0)) for i in range(3)])
        P.add([lantern(h, (0.86, 3.05, 2.12), 0.15, 0.05)], beam((0.86, 3.1, 1.75), (0.86, 3.1, 2.2), 0.05, 0.05, IRON, "paint"))
        # brackets under the walk, and the fish that knows where the wind is
        P.add([sweep([(rad(9.9) * math.sin(b), 9.9, rad(9.9) * math.cos(b)), (1.52 * math.sin(b), 10.35, 1.52 * math.cos(b)), (1.86 * math.sin(b), 10.84, 1.86 * math.cos(b))], tube_profile(0.085, 4, 1.2, math.pi / 4), WHITE * 0.95, "paint", cap=(False, False)) for b in (np.arange(8) + 0.5) * TAU / 8])
        f = np.array([(0.46, 0.0), (0.30, 0.12), (0.05, 0.15), (-0.22, 0.05), (-0.46, 0.17), (-0.38, 0.0), (-0.46, -0.17), (-0.22, -0.05), (0.05, -0.13), (0.30, -0.10)]); fp = np.array([(0.0, 15.15 + b, a_) for a_, b in f]); tri = [(0, i, i + 1) for i in range(1, 3)] + [(0, 3, 7), (3, 4, 5), (5, 6, 7), (3, 5, 7), (0, 7, 8), (0, 8, 9)]
        P.add(pole((0, 14.5, 0), (0, 15.05, 0), 0.028, IRON, "paint", 5, 1), [Geo(fp + [0.012 * s, 0, 0], tri, (s, 0, 0), mix(SUN, CORAL, 0.25), "paint").xf(RY(0.9), (0, 0, 0)) for s in (-1, 1)], ball(0.12, SUN, "paint", 8, 5, (0, 14.62, 0)))
    # the store, leaning on the tower
    b = 2.25; cx, cz, w2, d2, ht = -2.6, 0.15, 1.25, 1.15, 2.0; base = 1.15
    wall = [((cx - w2, cz + d2), (cx + 0.9, cz + d2)), ((cx - w2, cz - d2), (cx - w2, cz + d2)), ((cx + 0.9, cz - d2), (cx - w2, cz - d2))]
    for (ax, az), (bx, bz) in wall:
        nrm = unit(np.array([-(bz - az), 0, (bx - ax)])) * 1.0; hh = lambda px: base + ht + 0.62 * (px - (cx - w2)) / (w2 + 0.9); k = 2 if lod else 4; tt = np.linspace(0, 1, k); rows = 2 if lod else 4; q_ = np.array([[(ax + (bx - ax) * t, base + (hh(ax + (bx - ax) * t) - base) * j / (rows - 1), az + (bz - az) * t) for j in range(rows)] for t in tt]); c = WHITE * (1 + 0.05 * fbm(q_ * 0.8, 2, 3))[..., None]; c = mix(c, lin("#b9a27c"), 0.4 * smooth(base + 0.9, base, q_[..., 1])); g = sheet(q_, c, "paint"); g.n = np.broadcast_to(nrm if np.dot(nrm, [(ax + bx) / 2 - cx, 0, (az + bz) / 2 - cz]) > 0 else -nrm, g.p.shape).copy(); g.wind_up(); P.add(g)
    k = 1 if lod else 5; lo, hi = np.array([cx - w2 - 0.25, base + ht - 0.06, 0]), np.array([cx + 1.0, base + ht + 0.62, 0])
    P.add([beam(lo + [0, 0.05, cz - d2 - 0.12 + (2 * d2 + 0.24) * (i + 0.5) / k], hi + [0, 0.05, cz - d2 - 0.12 + (2 * d2 + 0.24) * (i + 0.5) / k], (2 * d2 + 0.24) / k * 0.96, 0.10, h.tone(mix(CORAL, RED, 0.2), 0.10), "paint", up=(0, 1, 0)) for i in range(k)])
    if not lod:
        P.add(Geo([(cx - 0.65, base + 0.1, cz + d2 + 0.015), (cx + 0.15, base + 0.1, cz + d2 + 0.015), (cx + 0.15, base + 1.75, cz + d2 + 0.015), (cx - 0.65, base + 1.75, cz + d2 + 0.015)], [(0, 1, 2), (0, 2, 3)], (0, 0, 1), TEAL * 0.95, "paint"), [beam((cx - 0.70 + 0.9 * i, base + 0.1, cz + d2 + 0.03), (cx - 0.70 + 0.9 * i, base + 1.8, cz + d2 + 0.03), 0.09, 0.05, CREAM, "paint", up=(0, 0, 1)) for i in (0, 1)], beam((cx - 0.78, base + 1.8, cz + d2 + 0.03), (cx + 0.28, base + 1.8, cz + d2 + 0.03), 0.09, 0.05, CREAM, "paint", up=(0, 0, 1)))
        P.add(barrel(h, (cx - 0.95, base + 0.02, cz + d2 + 0.42)), pot(h, (1.35, 1.32, 2.15), 0.2, 0.32, CORAL, PINK, 9), board((1.7, 1.78, 1.0), (2.3, 1.78, -0.5), 0.34, 0.06, h.tone(PLANK)), [beam((1.80 + 0.36 * i, 1.35, 0.75 - 0.95 * i), (1.80 + 0.36 * i, 1.76, 0.75 - 0.95 * i), 0.28, 0.08, h.tone(BEAM)) for i in (0, 1)])
        for x_, z_, s_, f_ in ((-3.9, -1.9, 1.5, None), (3.4, -2.6, 1.7, PINK), (2.9, 3.2, 1.0, None), (-2.0, 3.6, 0.9, PINK)):
            P.add(bush(h, (x_, 0.95, z_), s_, 9, f_))
    return bake(P, far=3.0, ground=-0.4, rays=32 if lod else 44)


# ======================================================================
# all of it
# ======================================================================
# name: how many levels of detail. A piece with one keeps its plain name plus _lod0, so every node is found the same way;
# the float's glass and its net are two halves of one thing and go by their own names. The net is the glass's child: take the glass and you have both.
PIECES = [("hut_a", 2), ("hut_b", 2), ("shack", 2), ("pier_deck", 2), ("pier_end", 2), ("canoe", 2), ("boat", 2), ("buoy", 2), ("daymark", 2), ("swing", 2),
          ("sea_arch", 2), ("wreck", 2), ("lighthouse", 2), ("garland_flags", 1), ("garland_flowers", 1), ("garland_post", 1)]


def build(only=None):
    out = {}
    for name, lods in PIECES:
        if only and name not in only:
            continue
        for lod in range(lods):
            out[f"{name}_lod{lod}"] = globals()[name](lod)
    if not only or "float" in only:
        out["float_glass"] = float_glass(); out["float_net"] = float_net()
    return out


# What still stands by itself in the sea. The rest of the list was the island before there were districts (coast.py, town_low.py ...).
KEPT = {"buoy", "daymark", "sea_arch", "float"}


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    where = [a for a in sys.argv[1:] if not a.startswith("-")]; out = where[0] if where else PUBLIC
    os.makedirs(out, exist_ok=True); write_glb(os.path.join(out, "places.v1.glb"), build(KEPT), note="dyning places", hung={"float_net": "float_glass"}, short=lambda name: not name.startswith("float"))


if __name__ == "__main__":
    main()
