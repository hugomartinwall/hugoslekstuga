"""
Dyning: everything that grows on the island, and its stones.

    python scripts/dyning/blender/flora.py [OUT_DIR] [name ...]

writes OUT_DIR/flora.v1.glb (public/dyning by default). With names after
the folder it builds only those, for a quick look.
"""
import json
import math
import os
import struct
import sys

import bpy
import bmesh  # only there once bpy is
import numpy as np
from numba import njit, prange
from scipy import ndimage as ndi
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import ConvexHull, HalfspaceIntersection, Voronoi, cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "public", "dyning")
ONLY = sys.argv[2:]
TAU = math.tau

# Everything below is worked out in the game's own axes, so a number here is
# the number in the picture: x to the right, y up, z towards the one who looks.
UP = np.array([0.0, 1.0, 0.0])


# ---------- small tools ----------
def rgb(h):
    """A colour the way one picks it (#rrggbb) to the linear light the renderer multiplies with."""
    c = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def smooth(a, b, t):
    t = np.clip((np.asarray(t, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    """Between two numbers."""
    return a + (b - a) * t


def blend(a, b, t):
    """Between two vectors or two colours; t is a number, or one for each of them."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a + (b - a) * np.asarray(t, float)[..., None]


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def turn(v, axis, ang):
    """v turned about a unit axis (Rodrigues); any of the three may be arrays."""
    ang = np.asarray(ang, float)[..., None]
    axis = np.broadcast_to(axis, np.broadcast_shapes(np.shape(v), np.shape(axis)))
    return v * np.cos(ang) + np.cross(axis, v) * np.sin(ang) + axis * np.sum(axis * v, -1, keepdims=True) * (1 - np.cos(ang))


def heading(a):
    """Unit vector on the ground; 0 looks along +z, the way the plant faces."""
    a = np.asarray(a, float)
    return np.stack([np.sin(a), np.zeros_like(a), np.cos(a)], -1)


class Part:
    """A growing heap of triangles with all a vertex carries: place, normal, colour, and the two wind numbers."""

    def __init__(self, p, t, n=None, c=(1, 1, 1), sway=0.0, phase=0.0):
        self.p = np.asarray(p, float).reshape(-1, 3)
        self.t = np.asarray(t, int).reshape(-1, 3)
        k = len(self.p)
        each = lambda v, w: np.broadcast_to(np.asarray(v, float).reshape((-1,) + w), (k,) + w).copy()
        self.n = each(UP if n is None else n, (3,))
        self.c = each(c, (3,))
        self.sway = each(sway, ())
        self.phase = each(phase, ())

    @staticmethod
    def join(parts):
        parts = [q for q in parts if q is not None and len(q.p)]
        at = np.cumsum([0] + [len(q.p) for q in parts])
        out = Part(np.concatenate([q.p for q in parts]), np.concatenate([q.t + o for q, o in zip(parts, at)]))
        for k in ("n", "c", "sway", "phase"):
            setattr(out, k, np.concatenate([getattr(q, k) for q in parts]))
        return out

    def face_normals(self):
        a, b, c = (self.p[self.t[:, i]] for i in range(3))
        return unit(np.cross(b - a, c - a))

    def face_out(self):
        """Wind every triangle so that its front is the side its own normals speak for."""
        flip = np.sum(self.face_normals() * self.n[self.t].sum(1), 1) < 0
        self.t[flip] = self.t[flip][:, ::-1]
        return self


# ---------- light: how much sky a point sees ----------
def directions(n):
    """n directions spread evenly over the ball. The same set for every point, so the shade has no grain."""
    i = np.arange(n) + 0.5
    y = 1 - 2 * i / n
    a = TAU * i * 0.6180339887
    r = np.sqrt(1 - y * y)
    return np.stack([r * np.cos(a), y, r * np.sin(a)], 1)


@njit(parallel=True)
def _sky(p, n, a, e1, e2, stop, dirs, reach, start):
    out = np.zeros(len(p))
    for i in prange(len(p)):
        seen = 0.0
        full = 0.0
        for d in range(len(dirs)):
            dx, dy, dz = dirs[d]
            face = dx * n[i, 0] + dy * n[i, 1] + dz * n[i, 2]
            # The sky lights from above, the sand and the water throw a little back up.
            w = (0.25 + 0.75 * max(face, 0.0)) * (0.3 + 0.7 * max(dy, 0.0))
            if face < -0.35:
                continue
            ox = p[i, 0] + dx * start
            oy = p[i, 1] + dy * start
            oz = p[i, 2] + dz * start
            left = 1.0
            for k in range(len(a)):
                # Moller-Trumbore, both sides of the leaf.
                hx = dy * e2[k, 2] - dz * e2[k, 1]
                hy = dz * e2[k, 0] - dx * e2[k, 2]
                hz = dx * e2[k, 1] - dy * e2[k, 0]
                det = e1[k, 0] * hx + e1[k, 1] * hy + e1[k, 2] * hz
                if abs(det) < 1e-9:
                    continue
                f = 1.0 / det
                sx = ox - a[k, 0]
                sy = oy - a[k, 1]
                sz = oz - a[k, 2]
                u = f * (sx * hx + sy * hy + sz * hz)
                if u < 0.0 or u > 1.0:
                    continue
                qx = sy * e1[k, 2] - sz * e1[k, 1]
                qy = sz * e1[k, 0] - sx * e1[k, 2]
                qz = sx * e1[k, 1] - sy * e1[k, 0]
                v = f * (dx * qx + dy * qy + dz * qz)
                if v < 0.0 or u + v > 1.0:
                    continue
                t = f * (e2[k, 0] * qx + e2[k, 1] * qy + e2[k, 2] * qz)
                if t > 0.0 and t < reach:
                    left *= 1.0 - stop[k] * (1.0 - t / reach)
            seen += w * left
            full += w
        out[i] = seen / max(full, 1e-9)
    return out


def sky(part, blockers, stop=0.5, reach=6.0, start=0.12, rays=48):
    """0..1 for each vertex of part: the share of the sky the blockers leave it. Leaves let some light by."""
    a, b, c = (blockers.p[blockers.t[:, i]] for i in range(3))
    return _sky(part.p, part.n, a, b - a, c - a, np.broadcast_to(np.asarray(stop, float), (len(a),)).copy(), directions(rays), reach, start)


def even(lods):
    """Bring the further levels to the brightness of the first, leaves only, or the wood would blink as one sails past."""
    def mean(q):
        t = q.t[q.phase[q.t].min(1) > 0]
        a, b, c = (q.p[t[:, i]] for i in range(3))
        w = np.linalg.norm(np.cross(b - a, c - a), axis=1) * np.clip(q.n[t].mean(1) @ unit([0.3, 0.7, 0.6]), 0, 1)
        return (q.c[t].mean(1) * w[:, None]).sum(0) / w.sum()

    want = mean(lods[0])
    for lod, q in lods.items():
        if lod:
            q.c[q.phase > 0] *= want / mean(q)


# ---------- wood ----------
def grow(length, lean0, lean1, power, to, wander, rng, steps=60, at=(0, 0, 0), stand=0.25):
    """A stem that sets out leaning by lean0 and straightens to lean1 as it reaches for the light.

    to is the heading it leans towards, stand how much of its lean it has as it leaves the ground. Returns places,
    directions and the run 0..1 along it.
    """
    s = np.linspace(0, 1, steps + 1)
    # It comes out of the ground upright and finds its lean within a stride.
    lean = (lean1 + (lean0 - lean1) * (1 - s) ** power) * (stand + (1 - stand) * smooth(0, 1.1 / length, s))
    # A slow wander in heading: no stem is drawn with a ruler.
    a = to + wander * (np.sin(s * rng.uniform(3, 5) + rng.uniform(0, TAU)) - np.sin(rng.uniform(0, TAU))) * s
    d = heading(a) * np.sin(lean)[:, None] + UP * np.cos(lean)[:, None]
    p = np.vstack([np.zeros(3), np.cumsum((d[1:] + d[:-1]) * 0.5 * length / steps, 0)]) + np.asarray(at, float)
    return p, unit(d), s


def along(p, d, s, at):
    """Place and direction at any run along a sampled stem."""
    q = np.stack([np.interp(at, s, p[:, i]) for i in range(3)], -1)
    e = unit(np.stack([np.interp(at, s, d[:, i]) for i in range(3)], -1))
    return q, e


def tube(p, d, r, sides, c, sway=0.0, phase=0.0, twist=0.0, tip=False, tilt=0.0):
    """Skin rings of the given radii round a line. c is one colour a ring; tip closes the far end to a point."""
    p, d, r = np.asarray(p, float), np.asarray(d, float), np.asarray(r, float)
    k = len(p)
    # Carry one side vector up the line so the rings do not twist against each other.
    side = np.zeros((k, 3))
    ref = np.array([1.0, 0, 0]) if abs(d[0][0]) < 0.8 else np.array([0, 0, 1.0])
    side[0] = unit(ref - d[0] * ref.dot(d[0]))
    for i in range(1, k):
        side[i] = unit(side[i - 1] - d[i] * side[i - 1].dot(d[i]))
    over = np.cross(d, side)
    a = np.arange(sides) / sides * TAU + twist
    out = side[:, None] * np.cos(a)[None, :, None] + over[:, None] * np.sin(a)[None, :, None]
    pos = p[:, None] + out * r[:, None, None]
    nor = unit(out + d[:, None] * np.broadcast_to(np.asarray(tilt, float), (k,))[:, None, None])
    i, j = np.meshgrid(np.arange(k - 1), np.arange(sides), indexing="ij")
    a0 = i * sides + j
    a1 = i * sides + (j + 1) % sides
    t = np.concatenate([np.stack([a0, a1, a0 + sides], -1).reshape(-1, 3), np.stack([a1, a1 + sides, a0 + sides], -1).reshape(-1, 3)])
    each = lambda v, w: np.repeat(np.broadcast_to(np.asarray(v, float), (k,) + w)[:, None], sides, 1).reshape((-1,) + w)
    part = Part(pos.reshape(-1, 3), t, nor.reshape(-1, 3), each(c, (3,)), each(sway, ()), each(phase, ()))
    if tip:
        last = (k - 1) * sides
        end = Part([p[-1] + d[-1] * r[-1] * 0.8], np.zeros((0, 3), int), d[-1], np.broadcast_to(c, (k, 3))[-1], np.broadcast_to(sway, (k,))[-1], np.broadcast_to(phase, (k,))[-1])
        part = Part.join([part, end])
        fan = [[last + j, last + (j + 1) % sides, k * sides] for j in range(sides)]
        part.t = np.vstack([part.t, fan])
    return part.face_out()


def ball(at, r, sides, c0, c1, sway=0.0, phase=0.0, axis=UP, stretch=1.0, rings=2):
    """A small fruit: c0 at the stem end, c1 at the far end."""
    axis = unit(axis)
    ref = np.array([1.0, 0, 0]) if abs(axis[0]) < 0.8 else np.array([0, 0, 1.0])
    e = unit(np.cross(axis, ref))
    f = np.cross(axis, e)
    lat = np.linspace(-1, 1, rings + 2)[1:-1] * math.pi / 2 * 0.72
    n = [axis]
    for q, la in enumerate(lat[::-1]):
        a = (np.arange(sides) + 0.5 * q) / sides * TAU
        n += list(np.cos(la) * (np.cos(a)[:, None] * e + np.sin(a)[:, None] * f) + math.sin(la) * axis)
    n = np.array(n + [-axis])
    t = [[0, 1 + j, 1 + (j + 1) % sides] for j in range(sides)]
    for q in range(rings - 1):
        b = 1 + q * sides
        for j in range(sides):
            t += [[b + j, b + sides + j, b + (j + 1) % sides], [b + (j + 1) % sides, b + sides + j, b + sides + (j + 1) % sides]]
    b = 1 + (rings - 1) * sides
    t += [[b + j, len(n) - 1, b + (j + 1) % sides] for j in range(sides)]
    h = n @ axis
    p = np.asarray(at) + n * r + np.outer(h, axis) * r * (stretch - 1)
    return Part(p, t, n, blend(c1, c0, h * 0.5 + 0.5), sway, phase).face_out()


# ---------- palms ----------
# The signature of the picture. A palm is read by its edge: a stem that leans
# and then thinks better of it, and a crown of long arcs, every one a blade
# that is whole along its rib and torn to a fringe at its edge. The leaflets
# are geometry, and every level of detail is hung on the same arcs: when one
# takes over from the next, no arc moves.
PALM = dict(
    young=[rgb("#4c8a2c"), rgb("#86b83c"), rgb("#cfdc69")],
    ripe=[rgb("#1c4a28"), rgb("#478530"), rgb("#a8c44a")],
    old=[rgb("#40602b"), rgb("#858d38"), rgb("#d2b058")],
    dead=[rgb("#5c4429"), rgb("#93734a"), rgb("#c4a572")],
    rib=[rgb("#c9c06c"), rgb("#8ea34a")],
    bark=[rgb("#5a4b3d"), rgb("#bba78e"), rgb("#94816c")],
)


class Frond:
    """One arc of the crown: its line through the air and the frame the leaflets hang from."""

    def __init__(self, root, to, rise, bend, length, curl, roll, droop, age, phase, blow, power=1.3, steps=40, sway0=0.0):
        s = np.linspace(0, 1, steps + 1)
        ang = rise - bend * s ** power
        az = to + curl * s ** 1.6
        d = heading(az) * np.cos(ang)[:, None] + UP * np.sin(ang)[:, None]
        # The trade wind has combed the crown for years: arcs into it stand up, arcs with it stream.
        d = unit(d + np.asarray(blow) * (s ** 1.2)[:, None])
        self.s = s
        self.p = np.vstack([np.zeros(3), np.cumsum((d[1:] + d[:-1]) * 0.5 * length / steps, 0)]) + np.asarray(root)
        self.d = d
        side = unit(np.cross(d, UP) + 1e-6 * heading(to + math.pi / 2))
        # Straight up there is no level side: hold on to the one the arc set out with.
        flat = heading(to + math.pi / 2)
        side = unit(blend(side * np.sign(np.sum(side * flat, 1, keepdims=True) + 1e-9), np.broadcast_to(flat, side.shape), smooth(0.8, 0.98, np.abs(d[:, 1]))))
        side = unit(side - d * np.sum(side * d, 1, keepdims=True))
        tw = roll * s ** 1.4
        self.side = turn(side, d, tw)
        self.over = np.cross(self.side, d)
        self.over *= np.where(np.sum(self.over[0] * UP) < 0, -1, 1)
        self.length, self.droop, self.age, self.phase, self.sway0, self.blow = length, droop, age, phase, sway0, np.asarray(blow, float)

    def at(self, s):
        f = lambda v: np.stack([np.interp(s, self.s, v[:, i]) for i in range(3)], -1)
        return f(self.p), unit(f(self.d)), unit(f(self.side)), unit(f(self.over))

    def sway(self, s):
        return self.sway0 + (1 - self.sway0) * 0.92 * np.asarray(s, float) ** 1.35


def leaflet_length(t):
    """Short by the stalk, longest a third of the way out, short again at the tip."""
    return (0.45 + 0.55 * smooth(0, 0.26, t)) * (1 - 0.74 * smooth(0.5, 1.02, t) ** 1.15)


def palm_colours(age, dead=False):
    """Base, middle and tip of a leaflet: fresh in the heart of the crown, blue-green in its prime, gold at the end."""
    if dead:
        return PALM["dead"]
    y, r, o = PALM["young"], PALM["ripe"], PALM["old"]
    a = smooth(0.0, 0.42, age)
    b = smooth(0.7, 1.05, age)
    return [blend(blend(y[i], r[i], a), o[i], b * 0.8) for i in range(3)]


STALK = 0.17  # the bare part of a frond


def stitch(a, b, ia, ib):
    """Triangles between two rows of points that run side by side; a and b say how far along each point is."""
    i, j, t = 0, 0, []
    while i < len(a) - 1 or j < len(b) - 1:
        if j == len(b) - 1 or (i < len(a) - 1 and a[i + 1] + a[i] < b[j + 1] + b[j]):
            t.append([ia + i, ia + i + 1, ib + j])
            i += 1
        else:
            t.append([ia + i, ib + j + 1, ib + j])
            j += 1
    return t


def hang(f, t01, sg, reach, rng, loose=1.0):
    """Which way the leaflets go that leave the rib at t01 on one side: out from it, then down, and how long they are."""
    p, d, side, over = f.at(STALK + (1 - STALK) * t01)
    k = len(t01)
    # They sweep forward more and more towards the tip, like the barbs of a feather; in the heart of the crown they
    # have only begun to open.
    young = 1 - smooth(0.0, 0.34, f.age)
    sweep = np.radians(np.interp(t01, [0, 0.35, 1], [80, 60, 22]) * (1 - 0.38 * young) + rng.uniform(-5, 5, k) * loose)
    # The young hold theirs up in a trough, the old let them hang like a roof.
    lift = np.radians(mix(24, -16, smooth(0.1, 0.9, f.age)) + rng.uniform(-7, 7, k) * loose)
    d0 = unit(d * np.cos(sweep)[:, None] + (side * (sg * np.cos(lift))[:, None] + over * np.sin(lift)[:, None]) * np.sin(sweep)[:, None])
    fall = np.clip(f.droop * (1 + rng.uniform(-0.2, 0.2, k) * loose) * (1.08 - 0.35 * t01), 0, 0.96)
    d1 = unit(blend(d0, -UP, fall) + f.blow * 0.6)
    return p, d, side, over, d0, d1, reach * leaflet_length(t01) * (1 - 0.2 * young)


def keel(f, rib, tip, thick, s=(0, 0.08, 0.2, 0.38, 0.58, 0.84)):
    """The rib as one sees it from the beach: a pale keel under the blade, broad where it leaves the stem."""
    s, n = np.array(s), len(s)
    p, d, side, over = f.at(s)
    w = (thick * np.interp(s, [0, 0.09, 0.2, 0.5, 1], [1.15, 0.62, 0.42, 0.26, 0.08]))[:, None]
    ring = np.stack([p - side * w + over * w * 0.35, p - over * w * 0.8, p + side * w + over * w * 0.35], 1)
    nor = np.stack([unit(over * 0.45 - side), -over, unit(over * 0.45 + side)], 1)
    a = (np.arange(n - 1)[:, None] * 3 + np.arange(2)[None]).ravel()
    t = np.concatenate([np.stack([a, a + 1, a + 3], -1), np.stack([a + 1, a + 4, a + 3], -1)])
    return Part(ring, t, nor, np.repeat(blend(rib, tip, smooth(0.05, 0.7, s)), 3, 0), np.repeat(f.sway(s), 3), f.phase)


def frond_full(f, heart, rng, leaflets, reach, dead=False):
    """Near: a blade closed along the rib and split into points almost from there. Two and a half triangles a leaflet,
    and no daylight between them where there should be none."""
    col = palm_colours(f.age, dead)
    rows = 9
    tr = np.linspace(0, 1, rows + 1)
    p, d, side, over = f.at(STALK + (1 - STALK) * tr)
    P, N_, S = [p], [unit(over * 0.85 + unit(p - heart) * 0.4)], [f.sway(STALK + (1 - STALK) * tr)]
    C, H, T = [blend(col[0], col[1], 0.35 + 0.3 * tr) * 0.92], [np.full(rows + 1, f.phase)], []
    at = rows + 1
    for sg in (1.0, -1.0):
        m = leaflets
        # Where two leaflets part: some almost at the rib, some far out.
        tk = np.linspace(0, 1, m + 1)
        tk[1:-1] += rng.uniform(-0.2, 0.2, m - 1) / m
        q, d, side, over, d0, d1, ln = hang(f, tk, sg, reach, rng, 0.4)
        part = np.where(np.arange(m + 1) % 2 == 0, rng.uniform(0.07, 0.15, m + 1), rng.uniform(0.17, 0.30, m + 1))
        part[0] = 0.06
        knee = q + d0 * (ln * part)[:, None] - over * 0.02
        P.append(knee)
        out = unit(q - heart)
        N_.append(unit(over * 0.6 + out * 0.4 + side * sg * 0.35))
        C.append(blend(col[0], col[1], np.clip(0.55 + 0.9 * part, 0, 1)) * rng.uniform(0.9, 1.1, m + 1)[:, None])
        S.append(np.minimum(f.sway(STALK + (1 - STALK) * tk) + 0.03, 1))
        H.append(np.full(m + 1, f.phase))
        T += stitch(tr, tk, 0, at)
        # The points.
        tt = (tk[1:] + tk[:-1]) / 2
        q, d, side, over, d0, d1, ln = hang(f, tt, sg, reach, rng)
        ln = ln * rng.uniform(0.82, 1.12, m)
        end = q + d0 * (ln * 0.42)[:, None] + d1 * (ln * 0.58)[:, None]
        P.append(end)
        out = unit(q - heart)
        N_.append(unit(over * 0.35 + out * 0.4 + side * sg * 0.7))
        # Every so often one has caught more sun than its neighbours.
        C.append(blend(col[1], col[2], 0.25 + 0.6 * smooth(0.0, 0.8, tt)) * rng.uniform(0.74, 1.24, m)[:, None])
        S.append(np.minimum(f.sway(STALK + (1 - STALK) * tt) + 0.09, 1))
        H.append(np.clip(f.phase + rng.uniform(-0.03, 0.03, m), 0.05, 1))
        i = np.arange(m)
        T += np.stack([at + i, at + i + 1, at + m + 1 + i], -1).tolist()
        at += 2 * m + 1
    hue = rng.uniform(0.88, 1.12)
    blade = Part(np.concatenate(P), T, np.concatenate(N_), np.concatenate(C) * hue, np.concatenate(S), np.concatenate(H))
    rib = keel(f, col[1] if dead else PALM["rib"][0], col[0] if dead else blend(PALM["rib"][1], col[1], 0.5), 0.085)
    return [blade.face_out(), rib.face_out()]


def frond_saw(f, heart, teeth, reach, stalk_w=0.07, wide=1.0):
    """Middle distance: the comb closes to a saw. Teeth share the rib, one triangle each."""
    col = palm_colours(f.age)
    calm = np.random.default_rng(1)
    s = STALK + (1 - STALK) * np.linspace(0, 1, teeth + 1)
    p, d, side, over = f.at(s)
    t01 = (np.arange(teeth) + 0.62) / teeth
    P, N_, C, S, T = [p], [unit(over * 0.75 + unit(p - heart) * 0.35)], [np.broadcast_to(blend(col[0], col[1], 0.45), p.shape)], [f.sway(s)], []
    for q, sg in enumerate((1.0, -1.0)):
        pm, dm, sm, om, d0, d1, ln = hang(f, t01, sg, reach * wide, calm, 0.0)
        P.append(pm + d0 * (ln * 0.4)[:, None] + d1 * (ln * 0.6)[:, None])
        N_.append(unit(om * 0.45 + unit(pm - heart) * 0.35 + sm * sg * 0.55))
        C.append(blend(col[1], col[2], 0.2 + 0.55 * smooth(0, 0.8, t01)))
        S.append(np.minimum(f.sway(STALK + (1 - STALK) * t01) + 0.07, 1))
        i, b = np.arange(teeth), teeth + 1 + q * teeth
        T.append(np.stack([i, i + 1, b + i], -1))
    saw = Part(np.concatenate(P), np.concatenate(T), np.concatenate(N_), np.concatenate(C), np.concatenate(S), f.phase)
    return [saw.face_out(), keel(f, PALM["rib"][0], blend(PALM["rib"][1], col[1], 0.4), stalk_w, (0, 0.09, 0.2)).face_out()]


def frond_far(f, heart, reach, cuts=(0.02, 0.36, 0.68, 1.0)):
    """Far: six big teeth. From the water this is all a frond is, an arc with a torn lower edge."""
    col = palm_colours(f.age)
    s = np.array(cuts)
    p, d, side, over = f.at(s)
    t01 = np.array([0.42, 0.72, 0.95])
    pm, dm, sm, om = f.at(np.array([0.30, 0.62, 0.90]))
    ln = reach * np.array([1.0, 0.95, 0.5])
    sweep = np.radians([62, 50, 30])
    fall = np.clip(f.droop * np.array([1.0, 0.95, 0.85]), 0, 0.96)
    P, N_, C, S, T = [p], [unit(over * 0.75 + unit(p - heart) * 0.4)], [blend(col[0], col[1], np.array([0.0, 0.5, 0.8, 1.0]))], [f.sway(s)], []
    for q, sg in enumerate((1.0, -1.0)):
        d0 = unit(dm * np.cos(sweep)[:, None] + sm * sg * np.sin(sweep)[:, None])
        d1 = unit(blend(d0, -UP, fall))
        P.append(pm + d0 * (ln * 0.4)[:, None] + d1 * (ln * 0.6)[:, None])
        N_.append(unit(om * 0.45 + unit(pm - heart) * 0.4 + sm * sg * 0.5))
        C.append(blend(col[1], col[2], np.array([0.15, 0.35, 0.6])))
        S.append(np.minimum(f.sway(t01) + 0.05, 1))
        b = 4 + q * 3
        T += [[i, i + 1, b + i] for i in range(3)]
    return Part(np.concatenate(P), T, np.concatenate(N_), np.concatenate(C), np.concatenate(S), f.phase).face_out()


def palm(seed, length, lean0, lean1, power, fronds, frond_len, reach, thick, rings, blow, top_age=1.0, nuts=6, dead=1, sides=7, leaflets=27):
    rng = np.random.default_rng(seed)
    p, d, s = grow(length, lean0, lean1, power, 0.0, 0.18, rng, stand=0.7)
    # Below ground first, so a palm on a slope still has its feet in the soil.
    p, d = np.vstack([p[0] - unit(UP + d[0]) * 0.7, p]), np.vstack([unit(UP + d[0]), d])
    s = np.concatenate([[-0.7 / length], s])
    top, up = p[-1], d[-1]
    heart = top + up * 0.15
    trunk_sway = 0.2

    def girth(m):
        """Radius by metres from the ground: a swollen foot, a long even stem, a slight neck."""
        return thick * (1 + 0.85 * np.exp(-np.maximum(m, -0.1) / 0.30) + 0.42 * np.exp(-np.maximum(m, 0) / 1.5)) * (1 - 0.26 * np.clip(m / length, 0, 1))

    def trunk(lod):
        n = [rings, 7, 3][lod]
        k = [sides, 5, 3][lod]
        if lod == 0:
            # A ring for every leaf it has dropped: close together at the foot, where it grew slowly, and uneven all the way.
            gap = np.interp(np.arange(n), [0, 3, 8, n * 0.6, n - 1], [0.45, 0.6, 0.95, 1.15, 0.9]) * rng_t.uniform(0.72, 1.28, n)
            at = np.concatenate([[0], np.cumsum(gap)]) / gap.sum()
            # By turns the lip of a scar and the hollow over it, some of them worn away.
            scar = np.where(np.arange(n + 1) % 2 == 0, 1.0, -1.0) * rng_t.uniform(0.25, 1.0, n + 1)
        else:
            at = np.linspace(0, 1, n + 1) ** 0.9
            scar = np.zeros(n + 1)
        if lod == 1:
            at = np.sort(np.append(at, 0.42 / length))
            scar = np.zeros(len(at))
        if lod < 2:
            at, scar = np.concatenate([[s[0]], at]), np.concatenate([[0], scar])
        q, e = along(p, d, s, at)
        m = at * length
        # From far off the stem is thinner than a pixel, so it is drawn a little stouter than it is.
        r = girth(m) if lod < 2 else thick * (1.45 - 0.35 * at)
        dark, pale, mid = PALM["bark"]
        c = blend(blend(mid, pale, np.clip(0.4 + 0.6 * scar, 0, 1)), dark, 0.42 * np.clip(-scar, 0, 1))
        # Darker and mossier at the foot, sun-bleached in the open, stained under the crown.
        c = blend(c, rgb("#5e5a36"), 0.5 * np.exp(-np.maximum(m, 0) / 0.8))
        c = blend(c, dark, 0.6 * smooth(0.86, 1.0, at))
        o = tube(q, e, r * (1 + 0.03 * scar), k, c, trunk_sway * np.clip(at, 0, 1) ** 1.8, 0.0, tilt=0.4 * scar)
        if lod == 0:
            # A scar runs a little up on one side, and no stem is the same colour all the way round.
            turns, a = np.repeat(rng_t.uniform(0, TAU, len(at)), k), np.tile(np.arange(k) / k * TAU, len(at))
            o.p += np.repeat(e, k, 0) * (np.repeat(np.where(m > 0.3, r * 0.42, 0), k) * np.sin(a + turns))[:, None]
            o.c *= (1 + 0.15 * noise(o.p, 0.5, seed + 3, 2))[:, None]
        return o

    # The crown: youngest straight up in the middle, each older one lower and a golden angle on.
    arcs = []
    for i in range(fronds):
        g = (i + 0.35) / (fronds - 0.4)
        age = g * top_age
        rise = math.radians(np.interp(g, [0, 0.12, 0.4, 0.72, 1], [84, 70, 40, 10, -24]) + rng.uniform(-6, 6))
        bend = math.radians(np.interp(g, [0, 0.12, 0.35, 0.7, 1], [52, 72, 88, 90, 62]) * rng.uniform(0.88, 1.12))
        ln = frond_len * np.interp(g, [0, 0.12, 0.35, 0.8, 1], [0.62, 0.84, 1.0, 1.0, 0.9]) * rng.uniform(0.93, 1.05)
        a = i * 2.39996 + rng.uniform(-0.18, 0.18) + 0.7
        droop = np.interp(g, [0, 0.3, 0.7, 1], [0.30, 0.52, 0.74, 0.86])
        arcs.append(Frond(heart + heading(a) * 0.10 + up * (0.22 - 0.42 * g), a, rise, bend, ln, rng.uniform(-0.35, 0.35), rng.uniform(-0.6, 0.6), droop, age, 0.08 + 0.92 * ((i * 0.618) % 1), blow, sway0=trunk_sway))
    skirt = []
    for i in range(dead):
        a = rng.uniform(0, TAU)
        skirt.append(Frond(heart - up * 0.3 + heading(a) * 0.16, a, math.radians(-38), math.radians(46), frond_len * 0.72, 0.2, 0.4, 0.9, 1.0, 0.5, (0, 0, 0), sway0=trunk_sway))

    # Its heart: old sheaths round the neck, a spear of unopened leaf on top.
    def neck(k):
        h = np.array([-0.75, -0.3, 0.05, 0.45])
        q = heart + up * h[:, None]
        r = thick * np.array([0.8, 1.25, 1.15, 0.35])
        c = np.stack([PALM["bark"][0], rgb("#7d6340"), rgb("#7f7f3c"), rgb("#9db54c")])
        return tube(q, np.repeat(up[None], 4, 0), r, k, c, trunk_sway, 0.0, tip=True)

    fruit = []
    for i in range(nuts):
        a = i / max(nuts, 1) * TAU * 1.03 + rng.uniform(-0.2, 0.2)
        at = heart - up * rng.uniform(0.32, 0.62) + heading(a) * (thick * 1.0 + rng.uniform(0.12, 0.24))
        ripe = rng.uniform()
        c = blend(rgb("#6a7a2e"), rgb("#8a5f34"), smooth(0.35, 0.75, ripe))
        fruit.append((at, rng.uniform(0.135, 0.165), c, unit(UP - heading(a) * 0.4)))

    out = {}
    for lod in range(3):
        rng_t = np.random.default_rng(seed + 500)
        rng_l = np.random.default_rng(seed + 900)
        parts = [trunk(lod)]
        if lod == 0:
            parts.append(neck(6))
            parts += [ball(at, r, 5, c * 0.8, c * 1.15, trunk_sway, 0.0, ax, 1.16) for at, r, c, ax in fruit]
            for f in arcs:
                parts += frond_full(f, heart, rng_l, leaflets, reach)
            for f in skirt:
                parts += frond_full(f, heart, rng_l, leaflets // 2, reach * 0.8, dead=True)
        elif lod == 1:
            parts += [ball(at, r * 1.35, 4, c * 0.8, c * 1.15, trunk_sway, 0.0, ax, 1.16, rings=1) for at, r, c, ax in fruit[::3]]
            for f in arcs:
                parts += frond_saw(f, heart, 16, reach * 1.04)
        else:
            for f in arcs[1:]:
                parts.append(frond_far(f, heart, reach * (0.8 + 0.3 * smooth(0.0, 0.4, f.age))))
        out[lod] = Part.join(parts)

    # Shade every level with the same, middle one: the light must not jump when they change.
    for lod, part in out.items():
        vis = sky(part, out[1], stop=0.42, reach=3.2, start=0.15)
        part.c *= (0.2 + 0.8 * smooth(0.12, 0.92, vis))[:, None]
    even(out)
    return out


def palms():
    # a: tall, reaching out over the beach. b: the postcard, nearly lying down before it looks up. c: young, all crown.
    a = palm(11, 15.2, math.radians(33), math.radians(5), 1.25, 19, 5.8, 1.45, 0.185, 36, (0.20, 0.02, 0.10), nuts=7)
    b = palm(23, 10.4, math.radians(58), math.radians(6), 1.5, 18, 5.4, 1.38, 0.18, 27, (0.24, 0.0, -0.04), nuts=6)
    c = palm(37, 3.2, math.radians(16), math.radians(3), 1.2, 15, 4.1, 1.15, 0.17, 11, (0.14, 0.03, 0.05), top_age=0.72, nuts=0, dead=0, leaflets=23)
    return {"palm_a": a, "palm_b": b, "palm_c": c}


# ---------- solids ----------
# Crowns and stones are written down as a distance: how far a point is from
# the skin, negative inside. Lumps then melt into one another, or crack apart,
# by plain arithmetic, and every level of detail is cut from the same solid.
def noise(p, cell, seed, octaves=3, gain=0.5, billow=False):
    """Smooth noise in space, about -1..1. Billowing noise is round bumps with creases between."""
    p = np.asarray(p, float)
    out, amp, full = np.zeros(p.shape[:-1]), 1.0, 0.0
    for o in range(octaves):
        g = np.random.default_rng((seed, o)).standard_normal((24, 24, 24))
        q = p / (cell / 2 ** o) + 7.31 * (o + 1)
        n = ndi.map_coordinates(g, [q[..., i].ravel() for i in range(3)], order=3, mode="grid-wrap").reshape(out.shape)
        out += amp * ((np.abs(n) * 1.9 - 1) if billow else n)
        full += amp
        amp *= gain
    return out / full


def join_soft(a, b, k):
    """The nearer of two, with the seam filled over a width k."""
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def cut_soft(a, b, k):
    """What is inside both, with the edge rounded over a width k."""
    return -join_soft(-a, -b, k)


def lump(p, at, r):
    """Roughly the distance to an ellipsoid; good enough close to its skin."""
    q = (p - np.asarray(at, float)) / np.asarray(r, float)
    n = np.linalg.norm(q, axis=-1)
    m = np.linalg.norm(q / np.asarray(r, float), axis=-1)
    return np.where(n < 1e-6, -np.min(r), n * (n - 1) / np.maximum(m, 1e-6))


def slope(f, p, e=0.02):
    """Which way is out of the solid."""
    d = np.eye(3) * e
    return unit(np.stack([f(p + d[i]) - f(p - d[i]) for i in range(3)], -1))


def skin(f, lo, hi, step):
    """Surface nets: one vertex in each cell the skin runs through, a quad across each edge it crosses."""
    ax = [np.arange(l, h + step * 1.01, step) for l, h in zip(lo, hi)]
    g = np.stack(np.meshgrid(*ax, indexing="ij"), -1)
    v = f(g.reshape(-1, 3)).reshape(g.shape[:3])
    n = np.array(v.shape)
    corner = np.array(np.meshgrid([0, 1], [0, 1], [0, 1], indexing="ij")).reshape(3, -1).T
    part = lambda o: tuple(slice(o[i], n[i] - 1 + o[i]) for i in range(3))
    count = sum((v[part(o)] < 0).astype(int) for o in corner)
    live = (count > 0) & (count < 8)
    ids = np.full(live.shape, -1)
    ids[live] = np.arange(live.sum())
    where, hits = np.zeros((live.sum(), 3)), np.zeros(live.sum())
    for i in range(8):
        for j in range(i + 1, 8):
            if np.abs(corner[i] - corner[j]).sum() != 1:
                continue
            a, b = v[part(corner[i])][live], v[part(corner[j])][live]
            x = (a < 0) != (b < 0)
            t = np.where(x, a / np.where(x, a - b, 1), 0)[:, None]
            where += np.where(x[:, None], corner[i] + (corner[j] - corner[i]) * t, 0)
            hits += x
    p = (np.argwhere(live) + where / hits[:, None]) * step + np.array([q[0] for q in ax])
    faces = []
    for k in range(3):
        u, w = (k + 1) % 3, (k + 2) % 3
        a = np.take(v, range(0, n[k] - 1), k) < 0
        b = np.take(v, range(1, n[k]), k) < 0
        inner = np.ones(a.shape, bool)
        for q in (u, w):
            sl = [slice(None)] * 3
            for end in (0, a.shape[q] - 1):
                sl[q] = end
                inner[tuple(sl)] = False
        e = np.argwhere((a != b) & inner)
        du, dw = np.eye(3, dtype=int)[u], np.eye(3, dtype=int)[w]
        quad = np.stack([ids[tuple((e - o).T)] for o in (du + dw, dw, 0 * du, du)], 1)
        rev = ~a[tuple(e.T)]
        quad[rev] = quad[rev][:, ::-1]
        faces.append(quad)
    quad = np.concatenate(faces)
    return p, np.concatenate([quad[:, [0, 1, 2]], quad[:, [0, 2, 3]]])


def settle(f, p, steps=3):
    """Bring points back onto the skin after they have been moved about."""
    for _ in range(steps):
        p = p - slope(f, p) * np.clip(f(p), -0.4, 0.4)[:, None]
    return p


def thin(p, t, target, crumbs=0.03):
    """Blender's own quadric collapse, down to about so many triangles. Crumbs come off first: they cannot be thinned.

    Pieces that do not touch are thinned one by one, each to its share, or the collapse eats one of them whole.
    """
    k = len(p)
    _, piece = connected_components(coo_matrix((np.ones(len(t) * 2), (t[:, [0, 1]].ravel(), t[:, [1, 2]].ravel())), (k, k)), directed=False)
    piece = piece[t[:, 0]]
    area = np.bincount(piece, np.linalg.norm(np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]), axis=1))
    keep = np.flatnonzero(area > area.sum() * crumbs)
    share = area[keep] ** 0.6 / np.sum(area[keep] ** 0.6)
    P, T, at = [], [], 0
    for i, w in zip(keep, share):
        q, u = collapse(*tidy(p, t, piece == i), target * w)
        P.append(q)
        T.append(u + at)
        at += len(q)
    return np.concatenate(P), np.concatenate(T)


def collapse(p, t, target):
    me = bpy.data.meshes.new("thin")
    me.from_pydata(p.tolist(), [], t.tolist())
    o = bpy.data.objects.new("thin", me)
    bpy.context.scene.collection.objects.link(o)
    m = o.modifiers.new("less", "DECIMATE")
    m.ratio = min(target / len(t), 1)
    m.use_collapse_triangulate = True
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    q = np.empty(len(e.vertices) * 3, np.float32)
    e.vertices.foreach_get("co", q)
    e.calc_loop_triangles()
    k = np.empty(len(e.loop_triangles) * 3, np.int32)
    e.loop_triangles.foreach_get("vertices", k)
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(me)
    q, k = q.reshape(-1, 3).astype(float), k.reshape(-1, 3)
    # A collapse can fold a sliver shut or leave two faces back to back.
    s = np.sort(k, 1)
    _, first, times = np.unique(s, axis=0, return_index=True, return_counts=True)
    keep = np.zeros(len(k), bool)
    keep[first[times == 1]] = True
    keep &= (s[:, 0] != s[:, 1]) & (s[:, 1] != s[:, 2])
    keep &= np.linalg.norm(np.cross(q[k[:, 1]] - q[k[:, 0]], q[k[:, 2]] - q[k[:, 0]]), axis=1) > 1e-6
    return tidy(q, k, keep)


def outward(p, t):
    """Wind the triangles of a closed skin so that every one of them has its front outside."""
    bm = bmesh.new()
    v = [bm.verts.new(q) for q in p]
    bm.verts.index_update()
    for tri in t:
        bm.faces.new([v[i] for i in tri])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    t = np.array([[q.index for q in f.verts] for f in bm.faces])
    bm.free()
    return t


def tidy(p, t, keep):
    """Only the triangles worth drawing, and only the vertices they use."""
    t = t[keep]
    used, back = np.unique(t, return_inverse=True)
    return p[used], back.reshape(-1, 3)


# ---------- crowns ----------
# A crown is a pile of cushions, one to every armful of leaves, with single
# leaves laid on them like shingles, tips out: the cushions carry the light and
# the dark between them, the leaves the edge. From far off it is one skin.
def spread_on(p, t, n, count, rng, weight=None):
    """count places on a mesh, evenly spaced: throw too many, then keep the ones with elbow room."""
    a, b, c = p[t[:, 0]], p[t[:, 1]], p[t[:, 2]]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    if weight is not None:
        area = area * weight[t].mean(1)
    many = count * 6
    k = rng.choice(len(t), many, p=area / area.sum())
    u, v = rng.uniform(size=(2, many))
    over = u + v > 1
    u[over], v[over] = 1 - u[over], 1 - v[over]
    w = np.stack([1 - u - v, u, v], 1)
    q = np.einsum("ij,ijk->ik", w, p[t[k]])
    m = unit(np.einsum("ij,ijk->ik", w, n[t[k]]))
    tree = cKDTree(q)
    gap = math.sqrt(area.sum() / 2 / count) * 1.05
    for _ in range(12):
        left = np.ones(many, bool)
        near = tree.query_ball_point(q, gap)
        for i in range(many):
            if left[i]:
                left[[j for j in near[i] if j > i]] = False
        if left.sum() >= count:
            break
        gap *= 0.93
    pick = np.flatnonzero(left)
    # Too many still: out with whoever stands closest to another. Not with the last ones in, for those are the ones
    # that found the last bare patches.
    while len(pick) > count:
        d = cKDTree(q[pick]).query(q[pick], 2)[0][:, 1]
        pick = np.delete(pick, np.argmin(d))
    return q[pick], m[pick]


def on_edges(p, t, n, count, rng, weight):
    """count places along the edges of a mesh, the long edges first. The outline of a coarse mesh is drawn by its
    edges, from wherever one looks, so a leaf on each is what makes it a tree and not a cut stone."""
    e = np.unique(np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1), axis=0)
    a, b = e.T
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(p[a] - p[b], axis=1) * (weight[a] + weight[b]))])
    s = (np.arange(count) + rng.uniform(0.2, 0.8, count)) / count * run[-1]
    i = np.clip(np.searchsorted(run, s) - 1, 0, len(e) - 1)
    f = 0.15 + 0.7 * (s - run[i]) / (run[i + 1] - run[i])
    return blend(p[a[i]], p[b[i]], f), unit(blend(n[a[i]], n[b[i]], f))


def shingles(at, out, long, wide, rng, lift, c_base, c_tip, sway, phase, hang=0.7, stray=0.6, more=0.25):
    """Leaves laid down the slope of the crown like shingles, one triangle each: the root end is tucked under
    its neighbours and dark, the tip stands off the crown and catches the light."""
    k = len(at)
    down = -UP + out * out[:, 1:2]
    side = rng.standard_normal((k, 3))
    side -= out * np.sum(side * out, 1, keepdims=True)
    flow = unit(down * hang + unit(side) * stray)
    d = unit(flow * np.cos(lift)[:, None] + out * np.sin(lift)[:, None])
    w = unit(np.cross(d, out)) * (wide * 0.5)[:, None]
    base = at - out * 0.05 - d * (long * 0.3)[:, None]
    skew = (d * (long * rng.uniform(-0.16, 0.16, k))[:, None])
    p = np.stack([base + w + skew, base - w - skew, base + d * long[:, None]], 1).reshape(-1, 3)
    c = np.stack([c_base, c_base, c_tip], 1).reshape(-1, 3)
    sw = np.minimum(sway[:, None] + np.array([0, 0, 1]) * more, 1)
    return Part(p, np.arange(k * 3).reshape(-1, 3), np.repeat(out, 3, 0), c, sw.ravel(), np.repeat(phase, 3)).face_out()


class Crown:
    """Lumps of leaf melted into one solid: round on top, flat in the belly, bumpy all over."""

    def __init__(self, lumps, seed, melt=0.4, bump=0.24, cell=1.9, belly=0.45):
        self.lumps, self.seed, self.melt, self.bump, self.cell, self.belly = np.array(lumps, float), seed, melt, bump, cell, belly
        L = self.lumps
        self.lo = np.array([(L[:, 0] - L[:, 3]).min(), (L[:, 1] - L[:, 4]).min(), (L[:, 2] - L[:, 3]).min()]) - 1.0
        self.hi = np.array([(L[:, 0] + L[:, 3]).max(), (L[:, 1] + L[:, 4]).max(), (L[:, 2] + L[:, 3]).max()]) + 1.0

    def __call__(self, p):
        d = None
        for x, y, z, r, h in self.lumps:
            e = lump(p, (x, y, z), (r, h, r))
            e = cut_soft(e, y - h * self.belly - p[..., 1], 0.5 * h)
            d = e if d is None else join_soft(d, e, self.melt)
        return d - self.bump * self.tufts(p) if self.bump else d

    def tufts(self, p):
        """-1 in the creases to about 1 on the crest of a clump of leaves."""
        return noise(p, self.cell, self.seed, 2, 0.4, billow=True)

    def far(self, melt, fat, bump, cell):
        """The same crown with its small shapes smoothed away, for a mesh too coarse to hold them."""
        return Crown(self.lumps + np.array([0, 0, 0, fat, fat * 0.5]), self.seed, melt, bump, cell, self.belly)


def clumps(crown, lod, heart, rng):
    """Every lump of a crown as a cushion of its own, round on top and flat below, leaned outward and set into its
    neighbours. One skin over them all would be cheaper, but thinned it bridges the gaps with wedges as long as the
    crown, and it is the rounds and the dark between them that say leaves."""
    rows, k = [((0.0, 0.50, 0.98, 1.46, 2.02, math.pi), 9), ((0.0, 0.78, 1.60), 7)][lod]
    P, N_, T, at = [], [], [], 0
    for x, y, z, r, h in crown.lumps:
        c = np.array([x, y, z])
        out = (c - heart) * np.array([1, 0, 1])
        axis = unit(UP + out / max(np.linalg.norm(crown.lumps[:, [0, 2]], axis=1).max(), 1e-6) * 0.38)
        e = unit(np.cross(axis, heading(0.3)))
        f = np.cross(axis, e)
        spin = rng.uniform(0, TAU)
        p, n, count = [], [], []
        for i, a in enumerate(rows):
            m = 1 if a in (0.0, math.pi) else k
            b = spin + (np.arange(m) + 0.5 * (i % 2)) / m * TAU
            flat = np.cos(b)[:, None] * e + np.sin(b)[:, None] * f
            deep = h if a < math.pi / 2 else h * crown.belly * 1.1
            # Fuller in the shoulder than a ball pressed flat, which has a rim like a plate.
            p.append(flat * math.sin(a) ** 0.82 * r + axis * math.copysign(abs(math.cos(a)) ** 0.9, math.cos(a)) * deep)
            n.append(unit(flat * math.sin(a) / r + axis * math.cos(a) / deep * 1.15))
            count.append(m)
        p, n = np.concatenate(p), np.concatenate(n)
        # No two alike, and none quite round.
        p = c + p * (1 + 0.17 * noise(c + p, 0.8 * r, crown.seed + 5, 2) + 0.10 * crown.bump / 0.2 * crown.tufts(c + p))[:, None]
        o = np.cumsum([0] + count)
        for i in range(len(count) - 1):
            for q in range(k):
                q1 = (q + 1) % k
                if count[i] == 1:
                    T.append((at, at + 1 + q, at + 1 + q1))
                elif count[i + 1] == 1:
                    T.append((at + o[i] + q, at + o[i + 1], at + o[i] + q1))
                else:
                    a, b = at + o[i], at + o[i + 1]
                    # The rows are turned half a step against each other, so every triangle is a stout one.
                    T += [(a + q, b + (q - 1 + i % 2) % k, b + (q + i % 2) % k), (a + q, b + (q + i % 2) % k, a + q1)]
        P.append(p)
        N_.append(n)
        at += len(p)
    p, n, t = np.concatenate(P), np.concatenate(N_), np.array(T)
    # What is buried in the neighbours is never seen.
    deep = Crown(crown.lumps, crown.seed, 0.05, 0, 1, 1.0)(p)
    t = t[deep[t].max(1) > -0.45]
    used, back = np.unique(t, return_inverse=True)
    return p[used], back.reshape(-1, 3), n[used], smooth(-0.5, -0.05, deep[used])


def parasols(lumps, count=3):
    """A crown with storeys as a far eye sums it up: a few parasols, each over the lumps nearest to it. The same number
    of triangles ground down from the finer crown is a wedge."""
    L = np.asarray(lumps, float)
    at, w = L[:, :3] * np.array([1, 1.4, 1]), L[:, 3] ** 2
    hub = [int(np.argmax(L[:, 1]))]
    while len(hub) < count:
        hub.append(int(np.argmax(np.min([np.linalg.norm(at - at[h], axis=1) for h in hub], axis=0))))
    mid = at[hub]
    for _ in range(12):
        own = np.argmin(np.linalg.norm(at[:, None] - mid[None], axis=2), axis=1)
        mid = np.array([np.average(at[own == i], axis=0, weights=w[own == i]) for i in range(count)])
    P, N_, T = [], [], []
    k = np.arange(5)
    for i in range(count):
        q = L[own == i]
        c = np.average(q[:, :3], axis=0, weights=q[:, 3] ** 2)
        top, low = (q[:, 1] + q[:, 4]).max(), (q[:, 1] - q[:, 4] * 0.7).min()
        # The peak is off the middle, the shoulder uneven, and the rim hangs lower here and higher there: a true dome
        # is a helmet, and true storeys lie on each other like plates.
        peak = c * np.array([1, 0, 1]) + UP * top + heading(2.3 * i + 0.8) * 0.16 * q[:, 3].max()
        if i == 0:
            first = c
        elif top < first[1] + 0.5:
            # A lower storey grows out of the one above it. Otherwise the sky shows between them.
            peak = blend(peak, first, 0.5) * np.array([1, 0, 1]) + UP * (first[1] + 0.5)
        P.append(peak[None])
        N_.append(UP[None])
        for r, y, spin, rise in ((0.64 + 0.09 * np.sin(k * 2.9 + 1.3 * i), c[1] + (top - c[1]) * (0.64 + 0.13 * np.sin(k * 1.9 + 2.6 * i)), 0.0, 0.9),
                                 (0.98, c[1] + (low - c[1]) * (0.3 + 0.32 * np.sin(k * 2.4 + 1.7 * i)), 0.5, 0.12)):
            d = heading((k + spin) / 5 * TAU + i)
            # As wide each way as its own lumps reach.
            far = np.max((q[:, :3] - c) @ d.T + q[:, 3:4], axis=0)
            P.append(c * np.array([1, 0, 1]) + UP * y[:, None] + d * (far * r)[:, None])
            N_.append(unit(d + UP * rise))
        b = 11 * i
        for j in range(5):
            m = (j + 1) % 5
            T += [[b, b + 1 + j, b + 1 + m], [b + 1 + j, b + 6 + j, b + 1 + m], [b + 1 + m, b + 6 + j, b + 6 + m]]
    return np.concatenate(P), np.array(T), np.concatenate(N_)


def limb(a, b, ra, rb, sides, rings, c0, c1, rng, sway):
    """An arm from a to b that leaves the stem steeply and levels off under its load."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    s = np.linspace(0, 1, rings)
    far = np.linalg.norm(b - a)
    ctrl = np.array([mix(a[0], b[0], 0.30), mix(a[1], b[1], 0.74), mix(a[2], b[2], 0.30)]) + rng.uniform(-0.09, 0.09, 3) * far
    p = ((1 - s) ** 2)[:, None] * a + (2 * s * (1 - s))[:, None] * ctrl + (s ** 2)[:, None] * b
    d = unit(np.gradient(p, axis=0))
    return tube(p, d, mix(ra, rb, s ** 0.7), sides, blend(c0, c1, s), sway(p), 0.0)


def broadleaf(seed, height, trunk_r, fork, lumps, green, bark, leaf, arms, bloom=None, lean=0.06, skin2=40, leaves=(680, 130, 40), storeys=True, melt=0.45, bump=0.2, cell=2.3, belly=0.45, fall=0.7):
    """A tree from its lumps (x, y, z, radius, half height). green is deep, middle, sunlit; leaf is a leaf's length.
    A crown with storeys is drawn as parasols from afar, one without as a single round lump."""
    rng = np.random.default_rng(seed)
    crown = Crown(lumps, seed, melt, bump, cell, belly)
    L = crown.lumps
    spread = np.max(np.hypot(L[:, 0], L[:, 2]) + L[:, 3])
    low = L[:, 1].min()
    deep, mid, sun = green

    def bend(p):
        """How far the wind takes a point: one field for wood and leaf alike, so nothing comes off its branch."""
        p = np.atleast_2d(p)
        return 0.34 * np.clip(p[:, 1] / height, 0, 1) ** 1.6 + 0.10 * np.clip(np.hypot(p[:, 0], p[:, 2]) / spread, 0, 1) ** 2

    heart = np.array([0, low - 1.0, 0])

    def dress(p, n, tops):
        """Colour of the crown at a place: by how it faces the sky, how high it hangs, and a slow drift in hue."""
        up = n[:, 1]
        high = smooth(low - 0.5, height, p[:, 1])
        drift = noise(p, 3.4, seed + 9, 2)
        c = blend(deep, mid, smooth(-0.55, 0.45, up))
        c = blend(c, sun, tops * smooth(0.15, 1.0, up) * (0.55 + 0.45 * high) * np.clip(0.75 + 0.5 * drift, 0, 1))
        c = blend(c, deep, 0.25 * np.clip(-drift, 0, 1))
        if bloom is None:
            return c, np.zeros(len(p))
        # Flowers lie on top in drifts and hang over the edge; the green shows through between them and from below.
        w = smooth(-0.30, 0.22, up + 0.45 * noise(p, 2.2, seed + 17, 2))
        return blend(c, blend(bloom[0], bloom[1], smooth(0.1, 0.95, up)), w), w

    p, d, s = grow(fork, lean, lean * 0.4, 1, rng.uniform(0, TAU), 0.1, rng, 24)
    out, cover = {}, None
    for lod in (1, 0, 2):
        r = np.random.default_rng(seed + 100 + lod)
        parts = []
        # Wood: a flared foot, a stem, and arms that carry the lumps.
        at = [np.array([0, 0.06, 0.18, 0.5, 1.0]), np.array([0, 0.16, 1.0]), np.array([0, 1.0])][lod]
        q, e = along(p, d, s, at)
        q[0] -= UP * 0.6
        rad = trunk_r * [np.array([1.95, 1.7, 1.15, 0.92, 0.85]), np.array([1.8, 1.12, 0.85]), np.array([1.5, 1.0])][lod]
        c = blend(bark[0], bark[1], smooth(0, 0.6, at))
        parts.append(tube(q, e, rad, [7, 5, 3][lod], c, bend(q), 0.0))
        for i in arms[:len(arms) if lod == 0 else 4]:
            x, y, z, rm, hm = L[i]
            end = np.array([x * 0.9, y - hm * 0.2, z * 0.9])
            start = p[-1] - d[-1] * r.uniform(0.02, 0.2) * fork
            w = trunk_r * (0.36 + 0.14 * rm / L[:, 3].max())
            c0, c1 = blend(bark[0], bark[1], 0.75), blend(bark[1], deep, 0.55)
            if lod < 2:
                parts.append(limb(start, end, w * 1.2, w * 0.45, 4 if lod == 0 else 3, 5 if lod == 0 else 3, c0, c1, r, bend))
            else:
                # From there an arm is a line: two thin blades across each other, so one of them always shows.
                run = unit(end - start)
                u = unit(np.cross(run, UP + np.array([1e-3, 0, 0])))
                for across in (u, np.cross(run, u)):
                    b = np.stack([start - run * w + across * w * 1.3, start - run * w - across * w * 1.3, end])
                    parts.append(Part(b, [[0, 1, 2]], unit(run * np.array([1, 0, 1]) + UP * 0.4), np.stack([c0, c0, c1]), bend(b), 0.0))
        # The skin, a shade darker than the leaves that lie on it.
        dim = 0.92 if lod == 0 else 0.95
        if lod == 2 and storeys:
            v, t, n = parasols(L)
            soft = n
            # The finer levels have gaps with the dark in them. Here that is only paint: a dark rim, a restless top.
            dim = np.where(np.arange(len(v)) % 11 > 5, 0.7, r.uniform(0.7, 1.3, len(v)))[:, None]
        elif lod < 2:
            v, t, n, seen = clumps(crown, lod, np.array([0, low, 0]), r)
            soft = slope(crown.far(1.2, 0.1, 0, 1), v, 0.4)
        else:
            whole = crown.far(1.3, 0.3, 0, 1)
            v, t = thin(*skin(whole, whole.lo, whole.hi, 1.0), skin2)
            v = settle(whole, v, 2)
            n = slope(whole, v, 0.4)
            soft = slope(crown.far(1.2, 0.1, 0, 1), v, 0.4)
        cs, _ = dress(v, unit(soft + n * 0.5), [0.35, 0.5, 0.62][lod])
        body = Part(v, t, unit(n * [0.62, 0.62, 0.8][lod] + soft * 0.3 + unit(v - heart) * 0.3), cs * dim, bend(v), 0.35)
        body.n[:, 1] += 0.08
        parts.append(body)
        if lod == 1:
            cover = body
        # The leaves.
        if leaves[lod]:
            # On this level's own skin, or they would hang in the air where the coarser one cuts a corner.
            lit = 0.25 + 0.75 * smooth(-0.5, 0.3, n[:, 1])
            if lod < 2:
                # Most of them where a cushion turns away from the eye: there they are its outline.
                lit *= seen * (0.45 + 1.3 * np.exp(-((n[:, 1] - 0.1) / 0.4) ** 2))
            q, m = spread_on(v, t, n, leaves[lod] if lod < 2 else leaves[lod] * 2 // 5, r, lit)
            if lod == 2:
                q, m = (np.concatenate(z) for z in zip((q, m), on_edges(v, t, n, leaves[lod] - len(q), r, lit)))
            k = len(q)
            size = leaf * [1.0, 1.9, 3.1][lod] * r.uniform(0.7, 1.3, k)
            base, w = dress(q, m, 0.35)
            tip, w = dress(q, unit(m + UP * 0.25), 0.8)
            if bloom is not None:
                f = r.uniform(size=k) < w
                green_ = blend(blend(deep, mid, 0.6), sun, 0.45 * smooth(-0.3, 0.6, m[:, 1]))
                tip = np.where(f[:, None], blend(bloom[1], bloom[2], r.uniform(0, 1, k)), green_)
                base = np.where(f[:, None], bloom[0] * 0.8, blend(deep, mid, 0.4))
            tone = r.uniform((0.78, 0.78, 0.6)[lod], (1.25, 1.25, 1.42)[lod], k)[:, None]
            warm = r.uniform(0, 0.22, k)
            tip = blend(tip, sun if bloom is None else tip, warm)
            lf = shingles(q, m, size, size * r.uniform(*[(0.46, 0.74), (0.55, 0.85), (0.7, 1.05)][lod], k), r, np.radians(r.uniform([6, 6, 10][lod], [36, 34, 38][lod], k)), base * 0.85 * tone, tip * 1.12 * tone, bend(q), 0.08 + 0.92 * r.uniform(size=k), hang=fall)
            lf.n = unit(lf.n * 0.8 + unit(lf.p - heart) * 0.35 + UP * 0.08)
            parts.append(lf)
        out[lod] = Part.join(parts)
    for lod, part in out.items():
        # Two shades in one: the wide dark under the parasol, and the small dark between its lumps.
        wide = sky(part, cover, stop=0.75, reach=spread * 1.2, start=0.5)
        near = sky(part, cover, stop=0.9, reach=2.2, start=0.22)
        part.c *= ((0.46 + 0.62 * smooth(0.05, 0.75, wide)) * (0.6 + 0.45 * smooth(0.2, 0.95, near)))[:, None]
    even(out)
    return {k: out[k] for k in sorted(out)}


def ring(n, r, y, rm, hm, spin=0.0, rng=None, loose=0.0):
    """n lumps in a ring, a little out of place if loose."""
    a = (np.arange(n) / n + spin) * TAU
    o = [(math.cos(i) * r, y, math.sin(i) * r, rm, hm) for i in a]
    if rng is None:
        return o
    return [tuple(np.array(v) * np.array([1, 1, 1, rng.uniform(1 - loose, 1 + loose), 1]) + np.array([*rng.uniform(-loose, loose, 3) * np.array([rm, hm * 1.2, rm]), 0, 0])) for v in o]


def trees():
    # a: the wide shade tree by the beach. b: the pale giant that stands over the rest. c: a dense round breadfruit.
    r = np.random.default_rng(3)
    a = broadleaf(5, 11.6, 0.42, 3.3,
                  [(0.3, 10.1, -0.2, 2.9, 1.5)] + ring(5, 3.3, 9.3, 2.6, 1.35, 0.05, r, 0.16) + ring(8, 6.0, 8.0, 2.1, 1.1, 0.02, r, 0.2) + ring(3, 5.6, 6.2, 1.7, 0.8, 0.16, r, 0.2),
                  (rgb("#133d2c"), rgb("#438433"), rgb("#c0d04f")), (rgb("#5a4634"), rgb("#a08a70")), 0.78, [1, 2, 3, 4, 5, 7, 14, 15, 16], lean=0.1)
    b = broadleaf(8, 18.4, 0.46, 10.0,
                  [(0.2, 16.6, 0.1, 2.6, 1.7)] + ring(5, 2.9, 15.3, 2.2, 1.3, 0.08, r, 0.18) + ring(5, 4.3, 13.1, 1.9, 1.05, 0.0, r, 0.2) + ring(3, 3.2, 11.0, 1.5, 0.8, 0.3, r, 0.2),
                  (rgb("#103b31"), rgb("#3a7d4c"), rgb("#a3c45d")), (rgb("#7a6a55"), rgb("#c9b99c")), 0.74, [0, 2, 4, 6, 7, 8, 9, 10, 11, 12, 13], lean=0.05)
    c = broadleaf(14, 9.4, 0.34, 2.0,
                  [(0.2, 7.3, 0, 2.7, 1.7)] + ring(5, 2.7, 6.1, 2.1, 1.6, 0.1, r, 0.2) + ring(7, 3.8, 4.2, 1.8, 1.45, 0.0, r, 0.22) + ring(3, 3.0, 2.7, 1.4, 1.0, 0.2, r, 0.2),
                  (rgb("#163c22"), rgb("#4a7f2c"), rgb("#bccb46")), (rgb("#4a392b"), rgb("#86705a")), 0.8, [1, 3, 5, 7, 9, 11], lean=0.05, belly=0.6, fall=0.95, storeys=False)
    return {"tree_a": a, "tree_b": b, "tree_c": c}


def flamboyant():
    # A parasol on fire: the one tree the eye goes to from the water.
    r = np.random.default_rng(4)
    t = broadleaf(31, 7.6, 0.4, 1.8,
                  [(0, 6.7, 0, 2.6, 0.95)] + ring(5, 2.9, 6.4, 2.3, 0.85, 0.05, r, 0.14) + ring(9, 5.6, 5.7, 1.9, 0.72, 0.02, r, 0.18),
                  (rgb("#1d4726"), rgb("#558b35"), rgb("#b5c552")), (rgb("#6b5846"), rgb("#b8a68c")), 0.62, [1, 2, 3, 4, 5, 7, 9, 11, 13],
                  bloom=(rgb("#a8200f"), rgb("#e23a18"), rgb("#ff8a33")), lean=0.12, bump=0.15, cell=2.0, fall=0.5)
    return {"flamboyant": t}


# ---------- the undergrowth ----------
def blades(root, to, rise, bend, long, wide, c, sway0=0.0, sway1=1.0, phase=0.5, joints=(0.0, 0.5, 1.0), pinch=0.75, steps=16, roll=0.0):
    """Strap leaves: strips that arch over and end in a point. Every argument but c may be one number or one for each."""
    k = len(root)
    s = np.linspace(0, 1, steps + 1)
    each = lambda v: np.broadcast_to(np.asarray(v, float), (k,))[:, None]
    ang = each(rise) - each(bend) * s[None] ** 1.5
    d = heading(np.broadcast_to(each(to), ang.shape)) * np.cos(ang)[..., None] + UP * np.sin(ang)[..., None]
    p = np.concatenate([np.zeros((k, 1, 3)), np.cumsum((d[:, 1:] + d[:, :-1]) * 0.5 * each(long)[..., None] / steps, 1)], 1) + np.asarray(root)[:, None]
    flat = heading(each(to)[:, 0] + math.pi / 2)
    n = len(joints)
    at = [int(round(j * steps)) for j in joints]
    P, N_, C, S = [], [], [], []
    for i, a in enumerate(at):
        w = each(wide)[:, 0] * 0.5 * (pinch if i == 0 else 1.0)
        side = turn(flat, d[:, a], each(roll)[:, 0])
        over = unit(np.cross(side, d[:, a]))
        over *= np.where(over[:, 1:2] < 0, -1, 1)
        col = blend(blend(c[0], c[1], min(joints[i] * 2, 1)), c[2], max(joints[i] * 2 - 1, 0))
        col = np.broadcast_to(col, (k, 3))
        sw = mix(sway0, sway1, joints[i] ** 1.4)
        if i < n - 1:
            P += [p[:, a] - side * w[:, None], p[:, a] + side * w[:, None]]
            N_ += [unit(over - side * 0.35), unit(over + side * 0.35)]
            C += [col, col * 0.9]
            S += [sw, sw]
        else:
            P.append(p[:, a])
            N_.append(over)
            C.append(col)
            S.append(sw)
    m = len(P)
    pos = np.stack(P, 1).reshape(-1, 3)
    t = []
    for i in range(n - 2):
        t += [[2 * i, 2 * i + 1, 2 * i + 2], [2 * i + 1, 2 * i + 3, 2 * i + 2]]
    t.append([2 * (n - 2), 2 * (n - 2) + 1, m - 1])
    tri = (np.array(t)[None] + (np.arange(k) * m)[:, None, None]).reshape(-1, 3)
    return Part(pos, tri, np.stack(N_, 1).reshape(-1, 3), np.stack(C, 1).reshape(-1, 3), np.tile(S, k), np.repeat(np.broadcast_to(np.asarray(phase, float), (k,)), m)).face_out()


def grass():
    """A tuft of the coarse grass that holds the dune."""
    r = np.random.default_rng(51)
    k = 26
    a = np.arange(k) * 2.39996 + r.uniform(-0.3, 0.3, k)
    g = np.sqrt((np.arange(k) + 0.5) / k)
    root = heading(a) * (g * 0.13)[:, None] - UP * 0.05
    p = blades(root, a + r.uniform(-0.5, 0.5, k), np.radians(mix(86, 52, g) + r.uniform(-6, 6, k)), np.radians(mix(46, 92, g) * r.uniform(0.7, 1.2, k)), mix(0.95, 0.72, g) * r.uniform(0.75, 1.15, k), 0.042 * r.uniform(0.8, 1.3, k),
               (rgb("#4d5a26"), rgb("#93a044"), rgb("#ead994")), phase=0.08 + 0.92 * r.uniform(size=k), pinch=0.6)
    p.n = unit(p.n * 0.5 + UP * 0.6 + unit(p.p + UP * 0.1) * 0.2)
    p.c *= (0.45 + 0.55 * smooth(0.0, 0.38, p.p[:, 1]))[:, None] * np.repeat(r.uniform(0.85, 1.15, k), 5)[:, None]
    return {"grass": {0: p}}


def fern():
    """A clump of ferns: arcs from one heart, toothed to the very tip."""
    r = np.random.default_rng(61)
    parts = []
    k = 12
    col = [rgb("#235c2a"), rgb("#5fa036"), rgb("#c5dc62")]
    for i in range(k):
        g = (i + 0.5) / k
        a = i * 2.39996 + r.uniform(-0.2, 0.2)
        f = Frond(heading(a) * 0.06 - UP * 0.04, a, math.radians(mix(80, 34, g) + r.uniform(-6, 6)), math.radians(mix(74, 84, g) * r.uniform(0.85, 1.15)), mix(1.15, 1.5, g) * r.uniform(0.9, 1.1), r.uniform(-0.3, 0.3), r.uniform(-0.4, 0.4), 0.12, 0.4, 0.08 + 0.92 * ((i * 0.618) % 1), (0, 0, 0))
        teeth = 9
        s = 0.12 + 0.88 * np.linspace(0, 1, teeth + 1)
        p, d, side, over = f.at(s)
        t01 = (np.arange(teeth) + 0.7) / teeth
        pm, dm, sm, om = f.at(0.12 + 0.88 * t01)
        # Widest near the foot and running out to nothing: the outline that says fern.
        ln = 0.36 * (0.35 + 0.65 * smooth(0, 0.2, t01)) * (1 - t01) ** 0.75 + 0.03
        P, N_, C, S, T = [p], [unit(over + UP * 0.3)], [blend(col[0], col[1], 0.25 + 0.5 * s)], [f.sway(s)], []
        for q, sg in enumerate((1.0, -1.0)):
            e = unit(dm * 0.5 + sm * sg * 0.86 - UP * 0.16)
            P.append(pm + e * ln[:, None])
            N_.append(unit(om + UP * 0.3 + sm * sg * 0.35))
            C.append(blend(col[1], col[2], 0.3 + 0.6 * t01))
            S.append(np.minimum(f.sway(0.12 + 0.88 * t01) + 0.06, 1))
            b = teeth + 1 + q * teeth
            j = np.arange(teeth)
            T.append(np.stack([j, j + 1, b + j], -1))
        parts.append(Part(np.concatenate(P), np.concatenate(T), np.concatenate(N_), np.concatenate(C) * r.uniform(0.85, 1.15), np.concatenate(S), f.phase).face_out())
        parts.append(blades(np.array([f.p[0]]), a, math.radians(mix(80, 34, g)), 0.25, 0.3, 0.035, (rgb("#5a4a22"), rgb("#6f7a30"), rgb("#6f7a30")), joints=(0, 1.0), phase=f.phase, sway1=0.1))
    p = Part.join(parts)
    p.c *= (0.35 + 0.65 * smooth(0.02, 0.6, np.linalg.norm(p.p * np.array([1, 0.8, 1]), axis=1)))[:, None]
    return {"fern": {0: p}}


def flower(at, face, rad, petals, rng, lod):
    """Five petals in a shallow cup, pale-edged, dark in the throat, with a gold thread standing out of it."""
    u = unit(np.cross(face, UP + 1e-3))
    o = np.cross(face, u)
    a = np.arange(10) / 10 * TAU + rng.uniform(0, TAU)
    tip = np.arange(10) % 2 == 0
    r = np.where(tip, 1.0, 0.62) * rad
    edge = at + (np.cos(a)[:, None] * u + np.sin(a)[:, None] * o) * r[:, None] + face * np.where(tip, 0.22, 0.10)[:, None] * rad
    hue = blend(petals[1], petals[2], rng.uniform())
    parts = [Part(np.vstack([at, edge]), [[0, 1 + j, 1 + (j + 1) % 10] for j in range(10)], unit(face + UP * 0.3), np.vstack([petals[0], np.where(tip[:, None], hue, hue * 0.62)]), 0.5, 0.1 + 0.9 * rng.uniform())]
    if lod == 0:
        parts.append(Part(np.stack([at - u * 0.02, at + u * 0.02, at + face * rad * 1.1 + UP * 0.03]), [[0, 1, 2]], face, rgb("#ffd34d"), 0.5, 0.5))
    return [q.face_out() for q in parts]


def shrub(seed, lumps, green, leaf, slim, blooms=(0, 0), petals=None):
    """A bush the way it grows by the sea: every twig ends in a rosette of spoon-shaped leaves, and the dome is made of
    those. If it flowers, the flowers sit in the hearts of the rosettes."""
    crown = Crown(lumps, seed, 0.2, 0.05, 0.7, 1.4)
    L = crown.lumps
    top = (L[:, 1] + L[:, 4]).max()
    deep, mid, sun = green
    raw = skin(crown, np.array([crown.lo[0], -0.25, crown.lo[2]]) - 0.1, crown.hi, 0.12)
    raw = tidy(*raw, raw[0][raw[1]][:, :, 1].max(1) > -0.12)
    out = {}
    for lod in range(2):
        r = np.random.default_rng(seed + lod)
        v, t = thin(*raw, (60, 26)[lod])
        n = slope(crown, v, 0.15)
        high = smooth(-0.1, top, v[:, 1])
        dome = Part(v - n * 0.1, t, unit(n + UP * 0.2), blend(deep * 0.6, blend(deep, mid, 0.75) * 0.8, high), 0.35 * high, 0.4)

        # The leaves of last year, flat on the slope and dark: what one sees between the twigs.
        k = (84, 20)[lod]
        at, face = spread_on(v, t, n, k, r)
        h = smooth(-0.1, top, at[:, 1])
        tone = r.uniform(0.62, 1.3, k)[:, None]
        long = leaf * (1.4, 1.8)[lod] * r.uniform(0.8, 1.2, k)
        low = shingles(at, face, long, long * 0.8, r, np.radians(r.uniform(4, 24, k)), blend(deep, mid, 0.25 + 0.3 * h) * 0.7 * tone, blend(deep, mid, 0.7 + 0.3 * h) * 0.95 * tone, 0.35 * h, 0.1 + 0.9 * r.uniform(size=k), stray=0.9)

        # Far off a rosette is one leaf, the one that catches the light.
        k, m, big, loose = ((56, 6, 1.0, 9), (52, 1, 1.6, 24))[lod]
        at, face = spread_on(v, t, n, k, r, 0.7 + 0.3 * smooth(0.0, 0.5 * top, v[:, 1]))
        h = smooth(-0.1, top, at[:, 1])
        # Twigs are of different lengths, and every one of them turns up to the light.
        at = at + face * r.uniform(-0.06, 0.15, k)[:, None]
        axis = unit(face + UP * 0.4 + r.uniform(-0.22, 0.22, (k, 3)))
        u = unit(np.cross(axis, UP + np.array([1e-3, 0, 0])))
        o = np.cross(axis, u)
        # Leaf by leaf round the twig, the young ones standing in the middle, the old ones lying open.
        i, j = (q.ravel() for q in np.meshgrid(np.arange(k), np.arange(m), indexing="ij"))
        g = (j + 0.5) / m
        spin = j * 2.39996 + r.uniform(0, TAU, k)[i] + r.uniform(-0.2, 0.2, k * m)
        open_ = np.radians(mix(26, 82, g ** 0.8) + r.uniform(-loose, loose, k * m))
        d = axis[i] * np.cos(open_)[:, None] + (u[i] * np.cos(spin)[:, None] + o[i] * np.sin(spin)[:, None]) * np.sin(open_)[:, None]
        size = leaf * big * r.uniform(0.85, 1.2, k)[i] * mix(0.7, 1.08, g) * r.uniform(0.88, 1.12, k * m)
        w = unit(np.cross(d, axis[i])) * (size * slim * 0.5)[:, None]
        own = unit(np.cross(w, d))
        own *= np.sign(np.sum(own * axis[i], 1, keepdims=True) + 1e-9)
        root = at[i] + axis[i] * mix(0.05, -0.03, g)[:, None] - d * (size * (0.0, 0.3)[lod])[:, None]
        half = root + d * (size * 0.62)[:, None]
        tip = half + unit(d - own * 0.45 - UP * 0.25) * (size * 0.40)[:, None]
        lit = np.clip(0.2 + 0.7 * h[i] * (0.5 + 0.5 * face[i][:, 1]) + 0.25 * (1 - g) + r.uniform(-0.15, 0.2, k * m), 0, 1)
        tone = (r.uniform(0.84, 1.18, k)[i] * r.uniform(0.9, 1.1, k * m))[:, None]
        cb, cm, ct = blend(deep, mid, 0.15 + 0.35 * h[i]) * 0.7 * tone, blend(mid, sun, 0.5 * lit) * tone, blend(mid, sun, 0.2 + (0.7, 0.42)[lod] * lit) * tone
        # Folded along the middle: one half looks a little to each side.
        nl = unit(face[i] * 0.6 + own * 0.6 + UP * 0.25)
        side = unit(w) * 0.3
        sway = 0.35 * h[i][:, None] + np.array([0.02, 0.22, 0.22, 0.45])
        phase = np.clip(r.uniform(0.12, 1, k)[i] + r.uniform(-0.05, 0.05, k * m), 0.06, 1)
        q = np.arange(k * m) * 4
        leaves = Part(np.stack([root, half + w, half - w, tip], 1).reshape(-1, 3), np.concatenate([np.stack([q, q + 1, q + 2], -1), np.stack([q + 1, q + 3, q + 2], -1)]),
                      unit(np.stack([nl, nl + side, nl - side, nl], 1)).reshape(-1, 3), np.stack([cb, cm, cm * 0.84, ct], 1).reshape(-1, 3), np.clip(sway, 0, 1).ravel(), np.repeat(phase, 4)).face_out()
        parts = [dome, low, leaves]
        if blooms[lod]:
            # The highest, by and large: a flower wants to be seen.
            for b in np.argsort(-(h + 0.5 * r.uniform(size=k)))[:blooms[lod]]:
                parts += flower(at[b] + axis[b] * leaf * 0.42, unit(axis[b] + face[b] * 0.5), r.uniform(0.17, 0.23) * (1.0, 1.45)[lod], petals, r, lod)
        g = Part.join(parts)
        shade = sky(g, dome, stop=0.6, reach=1.6, start=0.12)
        g.c *= ((0.4 + 0.6 * smooth(0.05, 0.75, shade)) * (0.55 + 0.45 * smooth(-0.05, 0.45 * top, g.p[:, 1])))[:, None]
        out[lod] = g
    even(out)
    return out


def shrubs():
    a = shrub(71, [(0, 0.6, 0, 0.95, 0.9), (0.8, 0.42, 0.25, 0.72, 0.64), (-0.75, 0.42, 0.35, 0.74, 0.66), (-0.1, 0.4, -0.8, 0.78, 0.66)],
              (rgb("#17452a"), rgb("#4b8c36"), rgb("#c0d45a")), 0.52, 0.54)
    b = shrub(83, [(0, 0.95, 0, 0.85, 1.0), (0.6, 0.62, 0.35, 0.72, 0.8), (-0.62, 0.66, 0.2, 0.7, 0.82), (0.05, 0.55, -0.62, 0.7, 0.75)],
              (rgb("#133c25"), rgb("#3a7a31"), rgb("#9cbd4a")), 0.47, 0.6, (14, 7), (rgb("#8c0f2e"), rgb("#ff3650"), rgb("#ff7d5a")))
    return {"bush": a, "hibiscus": b}


def pandanus():
    """Screw pine: a stem on stilts, arms that reach out and turn up, and on every arm a mop of straps that break in the middle and hang."""
    r = np.random.default_rng(91)
    dark, pale = rgb("#6e5a44"), rgb("#b7a184")
    # Where the mops sit. The first is the stem's own; the arms to the others leave the stem at the last number.
    heads = [(0.10, 4.25, 0.10, 1.0, 0), (1.35, 3.45, 0.50, 0.92, 1.9), (-1.05, 3.65, 0.90, 0.95, 2.2), (-0.85, 3.05, -1.20, 0.88, 1.6), (0.95, 2.85, -1.15, 0.85, 1.45), (0.35, 2.55, 1.55, 0.8, 1.7)]
    sway = lambda p: 0.3 * np.clip(np.atleast_2d(p)[:, 1] / 4.6, 0, 1) ** 1.5
    stem = lambda y: np.stack([0.1 * smooth(0.6, 4.2, y) + 0.05 * np.sin(np.asarray(y, float) * 1.7), np.asarray(y, float), 0.1 * smooth(1.5, 4.2, y)], -1)
    legs = [(i / 8 * TAU + r.uniform(-0.2, 0.2), r.uniform(0.75, 1.3), r.uniform(0.55, 0.85)) for i in range(8)]
    out = {}
    for lod in range(2):
        q = np.random.default_rng(92 + lod)
        parts = []
        y = np.array([0.3, 0.75, 1.15, 1.9, 3.0, 4.25] if lod == 0 else [0.3, 1.1, 2.6, 4.25])
        thick = np.interp(y, [0.3, 0.75, 1.15, 1.9, 3.0, 4.25], [0.03, 0.10, 0.135, 0.125, 0.095, 0.085])
        p = stem(y)
        parts.append(tube(p, unit(np.gradient(p, axis=0)), thick, 6 if lod == 0 else 3, blend(pale, dark, smooth(2.2, 4.4, y) * 0.8 + 0.5 * smooth(0.9, 0.3, y)), sway(p), 0.0, tip=True))
        for a, h, far in legs[::1 if lod == 0 else 2]:
            t = np.array([0, 0.5, 1.0])
            w = blend(heading(a) * 0.05 + UP * h, heading(a) * far - UP * 0.25, t) + heading(a) * (np.sin(t * math.pi) * 0.12)[:, None]
            parts.append(tube(w, unit(np.gradient(w, axis=0)), [0.045, 0.04, 0.05], 3, blend(pale, dark, t), 0.0, 0.0))
        for i, (x, up, z, big, leaves_at) in enumerate(heads):
            end = np.array([x, up, z])
            if i:
                # Out first and then up, like the arms of a candlestick.
                root = stem(leaves_at)
                bend = np.array([mix(root[0], x, 0.82), mix(root[1], up, 0.34), mix(root[2], z, 0.82)])
                t = np.linspace(0, 1, 5 if lod == 0 else 3)
                w = blend(blend(root, bend, t), blend(bend, end, t), t)
                parts.append(tube(w, unit(np.gradient(w, axis=0)), np.interp(t, [0, 0.75, 1], [0.085, 0.066, 0.08]), 5 if lod == 0 else 3, blend(pale * 0.95, dark, t), sway(w), 0.0, tip=True))
            k = 24 if lod == 0 else 11
            g = (np.arange(k) + 0.5) / k
            a = np.arange(k) * 2.39996 + i
            # The oldest straps clasp the arm below its end, the youngest stand on top of it.
            at = end + UP * mix(0.26, -0.10, g)[:, None] + heading(a) * mix(0.015, 0.05, g)[:, None]
            lf = blades(at, a, np.radians(mix(84, 18, g) + q.uniform(-7, 7, k)), np.radians(mix(70, 126, g ** 0.7) * q.uniform(0.85, 1.12, k)), big * mix(1.15, 1.7, np.sqrt(g)) * q.uniform(0.85, 1.12, k), 0.135 if lod == 0 else 0.23,
                        (rgb("#3d6a2c"), rgb("#7fa53c"), rgb("#d8d470")), sway(end)[0], 1.0, 0.08 + 0.92 * q.uniform(size=k), joints=(0, 0.5, 1.0) if lod == 0 else (0, 0.45, 1.0), roll=np.radians(q.uniform(-38, 38, k)))
            lf.n = unit(lf.n * 0.6 + unit(lf.p - end + UP * 0.3) * 0.5)
            rim = smooth(0.0, 0.75, np.linalg.norm(lf.p - end, axis=1))
            lf.c *= ((0.35 + 0.65 * rim) * np.repeat(q.uniform(0.8, 1.2, k), 5))[:, None]
            parts.append(lf)
            if lod == 0 and i in (1, 3, 5):
                # A fruit the size of a head, on its stalk under the mop.
                side = unit(end * np.array([1, 0, 1]))
                w = np.stack([end - UP * 0.06, end + side * 0.15 - UP * 0.10, end + side * 0.19 - UP * 0.26])
                parts.append(tube(w, unit(np.gradient(w, axis=0)), [0.03, 0.025, 0.025], 3, rgb("#8a8b3c"), sway(end)[0], 0.0))
                parts.append(ball(end + side * 0.19 - UP * 0.40, 0.15, 6, rgb("#66752f"), rgb("#c07a34"), sway(end)[0], 0.0, stretch=1.2))
        out[lod] = Part.join(parts)
    for part in out.values():
        vis = sky(part, out[1], stop=0.45, reach=2.2, start=0.15)
        part.c *= (0.35 + 0.65 * smooth(0.1, 0.85, vis))[:, None]
    even(out)
    return {"pandanus": out}


# ---------- the far hillsides ----------
def canopy(seed, lumps, green, bare=21, leaves=40, leaf=3.1):
    """A knot of treetops, seen only from far off: the far trees' way of being drawn, without the trees.

    A closed ball of so few triangles is a pebble, however it is painted. The torn edge and the light tips of a
    few dozen big leaves are what makes it a wood. Nobody sees it from below, so it is open there.
    """
    rng = np.random.default_rng(seed)
    deep, mid, sun = green
    crown = Crown(lumps, seed, 1.0, 0, 1, 0.9)
    L = crown.lumps
    top = (L[:, 1] + L[:, 4]).max()
    v, t = thin(*skin(crown, np.array([crown.lo[0], -1.0, crown.lo[2]]), crown.hi, 0.8), int(bare * 1.7))
    v = settle(crown, v, 2)
    face = unit(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]))
    v, t = tidy(v, t, (face[:, 1] > -0.05) & (v[t][:, :, 1].mean(1) > 0.6))
    n = slope(crown, v, 0.5)

    def dress(p, m, lit):
        up, high = m[:, 1], smooth(0.5, top, p[:, 1])
        drift = noise(p, 7.0, seed + 9, 2)
        c = blend(deep, mid, np.clip(0.15 + 0.5 * smooth(-0.3, 0.7, up) + 0.4 * high, 0, 1))
        return blend(c, sun, np.clip(lit * smooth(0.0, 1.0, up) * (0.45 + 0.55 * high) * (0.8 + 0.5 * drift), 0, 1))

    body = Part(v, t, unit(n * 0.7 + UP * 0.35), dress(v, n, 0.4) * 0.88, 0.12, 0.3)
    q, m = spread_on(v, t, n, leaves, rng, 0.75 + 0.25 * smooth(-0.2, 0.5, n[:, 1]))
    size = leaf * rng.uniform(0.7, 1.25, leaves)
    tone = rng.uniform(0.82, 1.2, leaves)[:, None]
    lf = shingles(q, m, size, size * rng.uniform(0.7, 1.0, leaves), rng, np.radians(rng.uniform(6, 26, leaves)), dress(q, m, 0.3) * 0.82 * tone, dress(q, unit(m + UP * 0.3), 0.95) * 1.3 * tone,
                  np.full(leaves, 0.15), 0.1 + 0.9 * rng.uniform(size=leaves), stray=0.8)
    lf.n = unit(lf.n * 0.8 + UP * 0.3)
    o = Part.join([body, lf])
    # Where two treetops lean together it is dark between them, and it is dark near the ground.
    vis = sky(o, body, stop=0.85, reach=7.0, start=0.5)
    o.c *= ((0.46 + 0.58 * smooth(0.15, 0.85, vis)) * (0.55 + 0.47 * smooth(0.0, 0.55 * top, o.p[:, 1])))[:, None]
    return o.face_out()


def canopies():
    a = canopy(3, [(0.6, 5.0, 0.4, 4.9, 3.9), (-4.9, 3.7, 3.0, 4.0, 3.1), (4.6, 3.3, -3.9, 4.1, 3.0), (-2.9, 2.9, -4.7, 3.5, 2.7), (4.4, 2.2, 4.2, 3.4, 2.4)], (rgb("#133d2c"), rgb("#417f34"), rgb("#bacb4e")))
    b = canopy(4, [(-0.8, 6.6, 0.2, 4.2, 4.3), (4.4, 3.8, -2.4, 4.0, 3.1), (-4.6, 3.1, -3.4, 3.9, 2.9), (0.8, 3.0, 4.9, 4.2, 2.8), (-4.9, 2.2, 2.8, 3.3, 2.3)], (rgb("#103b34"), rgb("#377b4f"), rgb("#a0c45f")))
    c = canopy(6, [(0.2, 3.9, -0.6, 5.3, 3.1), (5.2, 2.9, 2.6, 3.9, 2.6), (-5.0, 3.0, 2.0, 4.2, 2.6), (-0.6, 2.6, -5.6, 3.9, 2.4)], (rgb("#1b3f22"), rgb("#54822e"), rgb("#c6ca50")))
    return {"canopy_a": {0: a}, "canopy_b": {0: b}, "canopy_c": {0: c}}


# ---------- stones ----------
# Basalt breaks along flat faces. A loose stone here is a heap of blocks, each
# the room between a dozen flat cuts, with the edges worn round: broad quiet
# planes and the light turning between them. A cliff is what the blocks were
# before they fell: columns, shoulder to shoulder, broken off in terraces.
STONE = dict(deep=rgb("#282625"), body=rgb("#5e5a56"), pale=rgb("#b5afa2"), rust=rgb("#775345"), wet=rgb("#191918"),
             ash=rgb("#8a4b38"), moss=rgb("#2c5223"), lit=rgb("#8aa63e"))


class Worn:
    """Many blocks, each after the sea has had it for a few thousand years: corners round, faces no longer quite flat."""

    def __init__(self, blocks, melt, seed):
        self.blocks, self.melt, self.seed = blocks, melt, seed
        self.n = np.concatenate([n for n, d in blocks])
        self.d = np.concatenate([d for n, d in blocks])
        self.at = np.cumsum([0] + [len(d) for n, d in blocks])

    def each(self, p):
        """How far out of every block a place is."""
        h = p @ self.n.T - self.d
        return np.stack([m * np.log(np.exp(h[:, a:b] / m).sum(1)) for a, b, m in zip(self.at[:-1], self.at[1:], self.melt)], 1)

    def __call__(self, p):
        return self.each(p).min(1) + 0.03 * noise(p, 0.75, self.seed, 2)


def weld(q):
    """Drop the vertices no triangle uses."""
    used, t = np.unique(q.t, return_inverse=True)
    q.t = t.reshape(-1, 3)
    for k in ("p", "n", "c", "sway", "phase"):
        setattr(q, k, getattr(q, k)[used])


def block(r, at, size, cuts, chips=0, yaw=0.0, lean=0.0, rough=0.09):
    """One block: the room between its cuts, given as directions, and then as many corners knocked off as there are chips."""
    n = unit(np.array(cuts, float) + r.uniform(-rough, rough, (len(cuts), 3)))
    size = np.asarray(size, float)
    d = np.linalg.norm(n * size, axis=1) * r.uniform(0.80, 0.97, len(n))
    for i in range(chips * 2):
        # The corner that sticks out the most is the next to go: first great pieces, then nicks.
        v = HalfspaceIntersection(np.hstack([n, -d[:, None]]), np.zeros(3)).intersections
        far = np.linalg.norm(v / size, axis=1) * r.uniform(0.8, 1.0, len(v))
        m = unit(unit(v[np.argmax(far)] / size) / size + r.uniform(-0.3, 0.3, 3) / size.mean())
        n = np.vstack([n, m])
        d = np.append(d, np.max(v @ m) * (r.uniform(0.78, 0.90) if i < chips else r.uniform(0.90, 0.96)))
    n = turn(turn(n, UP, np.full(len(n), yaw)), np.array([0, 0, 1.0]), np.full(len(n), lean))
    return n, d + n @ np.asarray(at, float)


def nooks(lods, size, sunk=None):
    """Shade for stone: from the whole heap, and once more from what is close by. sunk says which corners are inside
    another stone: those are no darker than the seam they run down to, or the dark would leak out over the face."""
    for q in lods.values():
        wide = sky(q, lods[1], stop=1.0, reach=size * 1.2, start=size * 0.034)
        near = sky(q, lods[0], stop=1.0, reach=size * 0.3, start=size * 0.022)
        lit = (0.4 + 0.6 * smooth(0.05, 0.75, wide)) * (0.45 + 0.55 * smooth(0.1, 0.9, near))
        q.c *= (lit if sunk is None else np.where(sunk(q.p), np.maximum(lit, 0.42), lit))[:, None]

    # And the same brightness at every distance, judged by what shows of it: above the ground, outside the neighbours.
    spots = np.array([[1, 1, 1], [4, 1, 1], [1, 4, 1], [1, 1, 4], [3, 3, 1], [3, 1, 3], [1, 3, 3]], float)
    spots /= spots.sum(1, keepdims=True)

    def mean(q):
        p, n, c = ((spots @ v[q.t]).reshape(-1, 3) for v in (q.p, q.n, q.c))
        a, b, d = (q.p[q.t[:, i]] for i in range(3))
        w = np.repeat(np.linalg.norm(np.cross(b - a, d - a), axis=1), len(spots)) * np.clip(unit(n) @ unit([0.3, 0.7, 0.6]), 0, 1)
        w = w * (p[:, 1] > 0.05) * (1 if sunk is None else ~sunk(p))
        return (c * w[:, None]).sum(0) / w.sum()

    want = mean(lods[0])
    for lod, q in lods.items():
        if lod:
            q.c *= want / mean(q)
    return lods


def weather(f, lo, hi, step, seed, lods, paint, size):
    """The skins of worn stones, thinned and painted. Each stone has its own and they simply stand in one another:
    in one skin over them all, the thinning pulls spikes out of the seams."""
    raw = [skin(Worn([b], [m], f.seed), np.array(lo, float), np.array(hi, float), step) for b, m in zip(f.blocks, f.melt)]
    at = np.cumsum([0] + [len(p) for p, t in raw])
    raw = np.concatenate([p for p, t in raw]), np.concatenate([t + o for (p, t), o in zip(raw, at)])
    tones = np.random.default_rng(seed + 7).uniform(0.70, 0.90, len(f.blocks))
    out = {}
    for lod, tris in enumerate(lods):
        p, t = thin(*raw, tris, 0.004)
        big = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
        # By area, so that a broad face stays calm and only the worn edge beside it turns.
        area, middle = np.linalg.norm(big, axis=1), p[t].mean(1)
        n, whole, mean = np.zeros_like(p), np.zeros(len(p)), np.zeros_like(p)
        for i in range(3):
            np.add.at(n, t[:, i], big)
            np.add.at(whole, t[:, i], area)
            np.add.at(mean, t[:, i], middle * area[:, None])
        edge = (1 - np.linalg.norm(n, axis=1) / whole) * (np.sum((p - mean / whole[:, None]) * n, 1) > 0)
        n = unit(n)
        # Which stone a corner belongs to: the one whose skin it lies on. How deep it lies in another says if it can be seen.
        far = f.each(p)
        mine = np.abs(far).argmin(1)
        far[np.arange(len(p)), mine] = 9
        q = Part(p, t[(far.min(1) > -0.06)[t].any(1)], n)
        # Where it is worn the most it is the palest.
        q.c = blend(paint(p, n), STONE["pale"], 0.5 * smooth(0.02, 0.16, edge)) * tones[mine][:, None]
        weld(q)
        out[lod] = q
    return nooks(out, size, lambda p: np.sort(f.each(p), 1)[:, 1] < 0.03)


def basalt(seed, size, tide, moss, tall=0.0):
    """The painter of a stone: warm black, paler where it faces the sky and high up, rust in drifts, green on the flat, black in the wash."""
    def paint(p, n):
        fine, big = noise(p, size * 0.21, seed + 2, 2), noise(p, size * 0.6, seed + 1, 2)
        high = np.clip(p[:, 1] / (tall or size), 0, 1)
        # Upright faces no darker than the land's own rock beside them (terrain.ts): what makes a wall dark is its shade.
        c = blend(STONE["deep"], STONE["body"], np.clip(0.8 + 0.3 * n[:, 1] + 0.35 * fine + 0.25 * high, 0, 1))
        c = blend(c, STONE["pale"], np.clip((0.26 if tall else 0.2) + 0.3 * smooth(-0.2, 1.0, fine) * high + 0.38 * smooth(0.3, 0.8, n[:, 1]), 0, 0.75))
        c = blend(c, STONE["rust"], 0.24 * smooth(0.2, 0.9, big))
        if tall:
            # A band of red ash, baked between two flows, and where water runs down it is dark.
            level = p[:, 1] + 1.8 * noise(p, 9.0, seed + 21, 2)
            c = blend(c, STONE["ash"], 0.34 * np.exp(-((level - tall * 0.5) / 2.0) ** 2))
            c = c * (1 - 0.3 * smooth(0.1, 0.9, noise(p * np.array([1.0, 0.1, 1.0]), 2.6, seed + 22, 2)) * (n[:, 1] < 0.5))[:, None]
        green = blend(STONE["moss"], STONE["lit"], np.clip(0.5 + 0.5 * noise(p, size * 0.17, seed + 25, 2), 0, 1))
        c = blend(c, green, moss * smooth(0.5, 0.76, n[:, 1] + 0.12 * fine) * smooth(tide * 1.4, tide * 4, p[:, 1]))
        return blend(c, STONE["wet"], 0.8 * (1 - smooth(tide * 0.2, tide * 2, p[:, 1] + 0.4 * tide * fine)))
    return paint


def rocks():
    def heap(seed, step, size, tide, moss, lods, stones, bed=(0.1, 1, 0.1)):
        """Stones leaned together: (place, half size, chips, yaw, lean). bed is how the layers they broke along lie: which way their tops look."""
        lump_ = [(1, 0.1, 0.2), (-1, 0.15, -0.1), (0.1, 0.1, 1), (-0.2, 0.15, -1), bed, (0, -1, 0), (0.7, 0.35, 0.75), (-0.75, 0.4, 0.6), (0.5, 0.6, -0.6)]
        r = np.random.default_rng(seed)
        # All of them sawn off level below the sand, or the thinning would trip over the open edge there.
        floor = 0.7
        f = Worn([(np.vstack([n, -UP]), np.append(d, floor)) for n, d in (block(r, at, half, lump_, chips, yaw, lean, 0.17) for at, half, chips, yaw, lean in stones)],
                 [0.05 * np.mean(q[1]) for q in stones], seed + 40)
        at, half = np.array([q[0] for q in stones], float), np.array([q[1] for q in stones], float).max(1, keepdims=True)
        lo, hi = (at - half * 1.3).min(0), (at + half * 1.3).max(0)
        lo[1] = -floor - 2 * step
        out = weather(f, lo, hi, step, seed, lods, basalt(seed, size, tide, moss), size)
        for q in out.values():
            q.t = q.t[q.p[q.t][:, :, 1].max(1) > -0.6 * floor]
            weld(q)
        return out

    # a: a boulder. b: a low slab one could sit on. c: a tall tooth. d: a family of small ones.
    return {
        "rock_a": heap(2, 0.085, 3.0, 0.22, 0.35, (640, 135), [((0, 0.7, 0), (1.75, 1.5, 1.5), 6, 0.2, 0.18), ((1.35, 0.25, 0.6), (0.95, 0.85, 0.9), 4, 0.9, 0), ((-1.2, 0.2, 0.8), (0.85, 0.7, 0.8), 4, -0.7, 0.1), ((0.2, 1.05, -0.75), (1.0, 1.1, 0.8), 4, 0.5, -0.2)]),
        "rock_b": heap(9, 0.09, 3.4, 0.16, 0.2, (600, 130), [((0, 0.25, 0), (2.5, 0.85, 1.7), 6, 0.1, 0.08), ((1.7, 0.1, 1.0), (1.1, 0.6, 0.95), 4, 0.6, -0.1), ((-1.75, 0.35, -0.5), (1.1, 0.75, 1.0), 4, 0.5, 0), ((0.7, 0.6, -0.5), (1.2, 0.65, 0.9), 4, -0.4, 0.1)]),
        "rock_c": heap(5, 0.1, 3.6, 0.3, 0.5, (760, 160), [((-0.2, 1.7, -0.1), (1.35, 3.1, 1.2), 5, 0.2, -0.12), ((1.0, 0.95, 0.25), (1.0, 2.0, 1.1), 4, 0.35, -0.16), ((-1.1, 0.7, 0.35), (0.85, 1.7, 1.0), 4, 0.1, -0.06), ((0.75, 0.1, 1.25), (1.15, 0.75, 0.8), 4, 0.3, -0.1), ((0.3, 1.3, -0.8), (1.0, 2.3, 0.8), 4, 0.1, -0.2)], bed=(0.62, 0.9, 0.25)),
        "rock_d": heap(12, 0.07, 2.2, 0.14, 0.2, (520, 150), [((-1.3, 0.35, 0.1), (1.05, 0.95, 0.95), 5, 0.3, 0.2), ((0.6, 0.22, 0.55), (0.8, 0.65, 0.75), 4, 0.9, 0), ((1.8, 0.3, -0.35), (0.75, 0.8, 0.7), 4, 0, 0.25), ((0.25, 0.15, -1.05), (0.65, 0.55, 0.6), 3, 0.4, 0), ((-0.35, 0.05, 1.4), (0.5, 0.42, 0.45), 3, -0.5, 0)]),
    }


def creased(p, t, seam=0.80, soft=0.22):
    """Give every corner as many normals as there are faces that do not belong together there. Faces that nearly lie in
    one plane share theirs, so a wall of two triangles stays one wall. Also: how far each corner stands proud."""
    big = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
    face = unit(big)
    whole, mean, some = np.zeros_like(p), np.zeros_like(p), np.zeros(len(p))
    at = [[] for _ in p]
    for i, tri in enumerate(t):
        for j in tri:
            at[j].append(i)
    for a, b in ((0, 1), (1, 2), (2, 0)):
        np.add.at(whole, t[:, a], big)
        np.add.at(mean, t[:, a], p[t[:, b]])
        np.add.at(some, t[:, a], 1)
    whole = unit(whole)
    out = np.sum((p - mean / some[:, None]) * whole, 1)
    P, N, proud, back = [], [], [], {}
    for v, left in enumerate(at):
        left = list(left)
        while left:
            herd, wait = [], [left.pop()]
            while wait:
                f = wait.pop()
                herd.append(f)
                near = [g for g in left if face[g] @ face[f] > seam]
                left = [g for g in left if g not in near]
                wait += near
            for f in herd:
                back[f, v] = len(P)
            P.append(p[v])
            # The sea has been at the edges: let the light begin to turn a little before it gets there.
            N.append(unit(unit(big[herd].sum(0)) * (1 - soft) + whole[v] * soft))
            proud.append(out[v])
    return Part(P, [[back[i, v] for v in tri] for i, tri in enumerate(t)], N), np.array(proud)


FOOT = -5.0  # how far below its waterline a wall of columns goes on


def stand(r, seed, half, gap, crags, tall):
    """Where the columns of a wall stand, which of them are real, how high each is and how its top is tilted."""
    brink, rear = 3.3, -4.6
    # A few stout ones first, and between them as many slender ones as there is room for. The ones past the edge are
    # only there to give the outermost their corners.
    at, room = np.zeros((0, 2)), np.zeros(0)
    for wide, tries in ((1.55, 60), (1.2, 160), (0.9, 900), (0.72, 5000)):
        for q in np.stack([r.uniform(-half - 4 * gap, half + 4 * gap, tries), r.uniform(rear - 4 * gap, brink + 4 * gap, tries)], 1):
            if np.all(np.hypot(*(at - q).T) > (room + wide * gap) / 2):
                at, room = np.vstack([at, q]), np.append(room, wide * gap)
    x, z = at.T
    k, spot = len(x), np.stack([x, 0 * x, z], 1)
    edge = brink - 2.2 * np.clip(np.abs(x) / half, 0, 1) ** 3 + 1.0 * noise(spot, 7.0, seed + 60, 1)
    real = (np.abs(x) < half) & (z > rear) & (z < np.minimum(edge, brink))
    # A crag is a few terraces, the highest at the back, and the wall is several crags with clefts between them. The
    # bed they broke along dips one way in all of one crag.
    high, tilt = np.zeros(k), np.zeros((k, 2))
    for cx, cz, wx, wz, h, dip in crags:
        d = np.hypot((x - cx * half) / (wx * half), (z - cz) / wz) + 0.14 * noise(spot + 40 * h, 5.0, seed + 61, 2)
        step = h * tall * np.interp(d, [0.0, 0.55, 0.60, 0.80, 0.86, 1.02, 1.08, 1.3, 1.5], [1.0, 0.94, 0.75, 0.70, 0.45, 0.40, 0.17, 0.08, 0.03])
        tilt[step > high] = (dip, 0.34)
        high = np.maximum(high, step)
    # Next to each other they break off at much the same height, seldom at quite the same, and here and there one is gone.
    high = high + r.uniform(-0.028, 0.028, k) * tall - (r.uniform(0, 1, k) < 0.14) * r.uniform(0.08, 0.2, k) * high
    return at, real, np.maximum(high, r.uniform(0.7, 2.2, k)), tilt + r.uniform(-0.17, 0.17, (k, 2))


def colonnade(r, at, real, high, tilt, chip):
    """The skin of columns that stand shoulder to shoulder: a lid on each, and between two of them as much wall as the
    one stands above the other. Closed all round, with a sole."""
    cells = Voronoi(at)
    spot = cells.vertices
    meets = [[] for _ in spot]
    for c in np.flatnonzero(real):
        for v in cells.regions[cells.point_region[c]]:
            meets[v].append(c)
    # How high each lid is over each of its corners.
    lid = {}
    for v, who in enumerate(meets):
        if not who:
            continue
        hs = sorted((max(high[c] - tilt[c] @ (spot[v] - at[c]), FOOT + 1), c) for c in who)
        over = hs[-1][0] - (hs[-2][0] if len(hs) == 3 else FOOT)
        if over > 1.2 and r.uniform() < 0.55:
            # A corner that has no neighbour up there is knocked off sooner or later.
            hs[-1] = (hs[-1][0] - min(r.uniform(0.25, 0.75) * chip, 0.6 * (hs[-1][0] - (hs[-2][0] if len(hs) > 1 else FOOT))), hs[-1][1])
        # Lids that all but agree are made to agree: a step of a hand's breadth is only a crack.
        run = []
        for h, c in hs + [(math.inf, -1)]:
            if run and h - run[-1][0] >= 0.3:
                for _, k in run:
                    lid[v, k] = np.mean([q[0] for q in run])
                run = []
            run.append((h, c))
    P, T, known, crossed, rim = [], [], {}, {}, []

    def corner(v, y):
        k = (v, round(float(y), 4))
        if k not in known:
            known[k] = len(P)
            P.append((spot[v][0], y, spot[v][1]))
        return known[k]

    def line(v, a, b):
        """The upright edge at a corner between two lids, with every other lid that ends on the way, or it would leave a crack."""
        lo, hi = sorted((a, b))
        if hi - lo < 1e-6:
            return [lo]
        return [lo] + sorted({lid[v, c] for c in meets[v] if lo + 1e-6 < lid[v, c] < hi - 1e-6}) + [hi]

    for (a, b), (v, w) in zip(cells.ridge_points, cells.ridge_vertices):
        if not (real[a] or real[b]):
            continue
        ha, hb = [(lid[v, c], lid[w, c]) if real[c] else (FOOT, FOOT) for c in (a, b)]
        if not (real[a] and real[b]):
            rim.append((corner(v, FOOT), corner(w, FOOT)))
        up = ha[0] - hb[0], ha[1] - hb[1]
        if max(map(abs, up)) < 1e-6:
            continue
        if up[0] * up[1] < -1e-9:
            # The two lids cross on the way: a small wall to each side of the crossing.
            k, mid = up[0] / (up[0] - up[1]), len(P)
            x, z = blend(spot[v], spot[w], k)
            P.append((x, mix(ha[0], ha[1], k), z))
            for q, ya, yb in ((v, ha[0], hb[0]), (w, ha[1], hb[1])):
                i = [corner(q, y) for y in line(q, ya, yb)]
                T += [(i[n], i[n + 1], mid) for n in range(len(i) - 1)]
            for c in (a, b):
                crossed.setdefault(c, []).append(({v, w}, mid))
            continue
        left, right = line(v, ha[0], hb[0]), line(w, ha[1], hb[1])
        n = len(left)
        i = np.array([corner(v, y) for y in left] + [corner(w, y) for y in right])
        T += [tuple(i[q]) for q in stitch(left, right, 0, n)]
    for c in np.flatnonzero(real):
        round_, loop = cells.regions[cells.point_region[c]], []
        for v, w in zip(round_, round_[1:] + round_[:1]):
            loop.append(corner(v, lid[v, c]))
            loop += [m for pair, m in crossed.get(c, []) if pair == {v, w}]
        # Fanned out so that the corner that was knocked off the most is a facet of its own.
        q = np.array([P[k] for k in loop])
        k = np.argmin(q[:, 1] + (q[:, [0, 2]] - at[c]) @ tilt[c]) + 1
        T += [[loop[(k + m) % len(loop)] for m in (0, n, n + 1)] for n in range(1, len(loop) - 1)]
    P.append((0, FOOT, -0.4))
    T += [(a, b, len(P) - 1) for a, b in rim]
    return np.array(P, float), outward(P, T)


def cliffs():
    """Walls to dress a steep shore with: basalt the way it cools, in columns. The front looks along +z, but there is a
    front all round: one never knows which end will stand out past the rock behind."""
    def wall(seed, half, tall, gap, tris, crags):
        r = np.random.default_rng(seed)
        at, real, high, tilt = stand(r, seed, half, gap, crags, tall)
        p, t = colonnade(r, at, real, high, tilt, gap)
        # Nothing that has stood for a million years is plumb: it leans back into the hill, closes up as it rises, and wavers.
        f = np.clip(p[:, 1] / tall, -0.2, 1.1)
        p[:, 0] = p[:, 0] * (1 - 0.07 * f) + 0.45 * noise(p * np.array([1, 0.6, 1]), 9.0, seed + 62, 1)
        p[:, 2] = p[:, 2] - 1.5 * f * np.abs(f) + 0.45 * noise(p * np.array([1, 0.6, 1]), 9.0, seed + 63, 1)
        paint, tones, tree = basalt(seed, 14.0, 1.1, 0.92, tall), np.random.default_rng(seed + 7).uniform(0.80, 1.16, len(at)), cKDTree(at)
        out = {}
        for lod, target in enumerate((len(t), tris)):
            q, proud = creased(*((p, t) if lod == 0 else thin(p, t, target, 0.0)))
            # Every column a shade of its own, and all of them pale along their worn edges.
            tone = tones[tree.query((q.p - q.n * 0.4)[:, [0, 2]])[1]][:, None]
            q.c = blend(paint(q.p, q.n) * tone, STONE["pale"], 0.42 * smooth(0.1, 1.6, proud) * (q.p[:, 1] > 1))
            out[lod] = q
        return nooks(out, 14.0)

    # Each crag: where along the wall and how far back, how wide and how deep, how high, and which way its tops dip.
    return {
        "cliff_a": wall(3, 10.8, 29.0, 1.75, 250, [(-0.10, -3.4, 0.66, 7.0, 1.0, 0.16), (0.66, -3.0, 0.44, 6.2, 0.74, 0.30), (-0.78, -3.0, 0.38, 5.8, 0.60, -0.26)]),
        "cliff_b": wall(8, 13.4, 21.4, 1.90, 250, [(0.24, -3.4, 0.48, 7.0, 1.0, 0.18), (-0.40, -2.8, 0.42, 6.8, 0.86, -0.16), (0.84, -3.0, 0.30, 5.4, 0.58, 0.3), (-0.88, -3.2, 0.28, 5.4, 0.52, -0.3)]),
    }


# ---------- the reef ----------
# Only whoever falls in sees it, from in among it and through blue water. So the
# shapes are plain and the colours those of the painted seabed (seabed.ts), a
# little clearer: dark in the seams, pale wherever something is growing.
CORAL = dict(ochre=rgb("#c28a34"), olive=rgb("#8c9340"), rose=rgb("#c4606a"), violet=rgb("#8264ad"), sea=rgb("#459686"), sand=rgb("#c8a964"), bone=rgb("#f0e0b4"), rock=rgb("#544c3a"))


def head(at, r, h, colour, rng, knobs, buried=()):
    """Stony coral: a round head of knobs. A knob is one cell, pale on its crown, where it grows, and dark along its seams."""
    crowns = unit(directions(knobs) + rng.normal(0, 0.5 / math.sqrt(knobs), (knobs, 3)))
    crowns = crowns @ np.linalg.qr(rng.normal(size=(3, 3)))[0]
    # The flats of the hull over the crowns look straight at the corners of the cells.
    seams = unit(ConvexHull(crowns).equations[:, :3])
    d = np.vstack([crowns, seams])
    t = ConvexHull(d).simplices
    up, depth = np.arange(len(d)) < knobs, 0.62 / math.sqrt(knobs)
    swell = np.where(up, depth * rng.uniform(0.4, 1.2, len(d)), -depth * rng.uniform(0.2, 0.6, len(d)))
    size = np.array([r, h, r])
    p = d * size * (1 + swell)[:, None]
    n = np.zeros_like(p)
    cross = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
    cross *= np.sign((cross * p[t[:, 0]]).sum(1))[:, None]
    np.add.at(n, t.ravel(), np.repeat(cross, 3, 0))
    n = unit(unit(n) + 0.5 * unit(d / size))
    lit = smooth(-0.5, 0.9, d[:, 1])
    c = np.where(up[:, None], blend(colour, CORAL["bone"], 0.12 + 0.3 * lit), colour * 0.5) * (0.6 + 0.5 * lit)[:, None]
    p += np.asarray(at, float)
    # What is under the sand or inside a neighbour is never seen.
    hid = (p[:, 1] < -0.3) | np.any([lump(p, q, (w, e, w)) < -0.06 * w for q, w, e in buried] or [np.zeros(len(p), bool)], 0)
    p, t = tidy(np.hstack([p, n, c]), t, ~hid[t].all(1))
    return Part(p[:, :3], t, p[:, 3:6], p[:, 6:]).face_out()


def table(at, r, colour, rng, lod, foot):
    """A table on one leg: thin, wavy at the rim and palest there, where it is still growing."""
    k = 14 if lod == 0 else 7
    a = np.arange(k) / k * TAU + rng.uniform(0, 1)
    w = r * (1 + 0.15 * np.sin(2 * a + rng.uniform(0, TAU)) + 0.11 * np.sin(3 * a + rng.uniform(0, TAU)) + rng.uniform(-0.06, 0.06, k))
    at = np.asarray(at, float)
    dish = lambda q, y: np.stack([np.cos(a) * w * q, np.broadcast_to(y, k), np.sin(a) * w * q], 1) + at
    lift = 0.07 * r * np.sin(2 * a + rng.uniform(0, TAU)) + rng.uniform(-0.03, 0.03, k)
    rim, mid = dish(1.0, 0.10 * r + lift), dish(0.6, 0.03 * r + lift * 0.5)
    old = rng.uniform(0.7, 1.15, k)[:, None]
    top = Part(np.vstack([at[None] - UP * 0.02, mid, rim]), [[0, 1 + j, 1 + (j + 1) % k] for j in range(k)] + [q for j in range(k) for q in ([1 + j, 1 + k + j, 1 + (j + 1) % k], [1 + (j + 1) % k, 1 + k + j, 1 + k + (j + 1) % k])],
               np.vstack([UP[None], unit(UP - 0.12 * (mid - at)), unit(UP - 0.25 * (rim - at))]), np.vstack([colour[None] * 0.55, colour * 0.85 * old, blend(colour, CORAL["bone"], 0.32) * old]))
    # The underside hugs the plate and only then turns down into the leg, which stands a little to one side.
    aside = heading(rng.uniform(0, TAU)) * r * 0.16
    neck, leg = dish(0.25, -0.09) + aside, dish(0.15, foot - at[1]) + aside * 1.4
    out = np.stack([np.cos(a), np.zeros(k), np.sin(a)], 1)
    rows = [rim - UP * 0.04, neck, leg]
    under = Part(np.vstack(rows), [q for i in range(2) for j in range(k) for q in ([i * k + j, (i + 1) * k + j, i * k + (j + 1) % k], [i * k + (j + 1) % k, (i + 1) * k + j, (i + 1) * k + (j + 1) % k])],
                 np.vstack([unit(out * 0.3 - UP), unit(out - UP * 0.4), out]), np.vstack([colour * 0.95 * old, colour * 0.8 * old, np.repeat(CORAL["rock"][None] * 1.8, k, 0)]))
    return [top.face_out(), under.face_out()]


def staghorn(at, spread, count, tall, colour, rng, lod):
    """A bush of antlers: stems that reach out and up and fork, every prong blunt and pale at the end, where it grows."""
    parts = []
    tan = blend(colour, CORAL["bone"], 0.25)

    def prong(a, b, w, c0, c1):
        d = unit(b - a)
        q = tube(np.stack([a, blend(a, b, 0.91)]), np.stack([d, d]), [w, w * 0.8], 4 - lod, np.stack([c0, c1]), tip=True, twist=rng.uniform(0, 2))
        q.p[-1], q.c[-1] = b, CORAL["bone"]
        return q

    if lod:
        count = max(count // 2, 4)
    for i in range(count):
        a, g = i * 2.39996 + rng.uniform(-0.3, 0.3), math.sqrt((i + 0.4) / count)
        foot = np.asarray(at, float) + heading(a) * g * spread * 0.5
        aim = unit(heading(a) * g * 0.95 + UP + rng.uniform(-0.18, 0.18, 3))
        h, w = tall * rng.uniform(0.75, 1.1) * (1 - 0.22 * g), rng.uniform(0.05, 0.065)
        if lod:
            parts.append(prong(foot, foot + aim * h, w * 1.7, colour * 0.55, tan))
            continue
        fork = foot + aim * h * 0.42
        parts.append(tube(np.stack([foot, fork]), np.stack([aim, aim]), [w * 1.2, w], 4, np.stack([colour * 0.45, colour * 0.85]), twist=rng.uniform(0, 2)))
        side = turn(unit(np.cross(aim, UP + np.array([1e-3, 0, 0]))), aim, rng.uniform(0, TAU))
        for q in range(3):
            to = unit(aim + turn(side, aim, q * TAU / 3 + rng.uniform(-0.4, 0.4)) * rng.uniform(0.3, 0.7))
            parts.append(prong(fork - aim * w, fork + to * h * rng.uniform(0.36, 0.6), w, colour * 0.8, tan))
    return parts


def corals():
    """a: a bommie, round heads grown into one tower. b: tables and staghorn on a low back of old rock."""
    C = CORAL
    a, b = {}, {}

    def heads(rows, r, lod):
        solid = [((x, y, z), w, h) for x, y, z, w, h, *_ in rows]
        return [head(solid[i][0], w, h, C[c], r, (k, max(k // 4, 7))[lod], buried=solid[:i] + solid[i + 1:]) for i, (x, y, z, w, h, c, k) in enumerate(rows)]

    for lod in range(2):
        r = np.random.default_rng(3)
        q = heads([(0, -0.1, 0, 1.62, 0.85, "rock", 30), (-0.35, 0.55, -0.1, 0.98, 0.94, "olive", 76), (0.92, 0.36, 0.5, 0.76, 0.7, "ochre", 52), (-1.12, 0.16, 0.78, 0.6, 0.54, "rose", 36), (0.52, 0.36, -1.0, 0.72, 0.68, "sand", 40),
                   (0.0, 0.08, 1.42, 0.46, 0.4, "violet", 26), (-1.42, 0.08, -0.66, 0.5, 0.44, "sea", 28)], r, lod)
        q += table((0.66, 1.26, -0.3), 0.76, C["ochre"], r, lod, 0.6)
        q += staghorn((-0.6, 1.25, 0.2), 0.45, 5, 0.5, C["sand"], r, lod)
        q += staghorn((1.62, 0.0, -0.3), 0.5, 6, 0.7, C["violet"], r, lod)
        a[lod] = Part.join(q)
        r = np.random.default_rng(17)
        q = heads([(0, -0.16, 0, 1.75, 0.46, "rock", 40), (1.0, 0.1, -1.12, 0.54, 0.48, "sea", 30), (-1.5, 0.04, -0.35, 0.42, 0.36, "rose", 24), (0.55, 0.08, 1.35, 0.42, 0.36, "olive", 26)], r, lod)
        q += table((0.05, 0.98, -0.3), 1.12, C["ochre"], r, lod, 0.1)
        q += table((-1.15, 0.62, 0.5), 0.80, C["sand"], r, lod, 0.0)
        q += table((1.18, 0.54, 0.45), 0.70, C["rose"], r, lod, 0.0)
        q += staghorn((-0.2, 0.2, 1.1), 0.7, 8, 0.75, C["sand"], r, lod)
        q += staghorn((-1.05, 0.15, -1.05), 0.6, 7, 0.8, C["violet"], r, lod)
        b[lod] = Part.join(q)
    for lods in (a, b):
        for q in lods.values():
            wide, near = sky(q, lods[1], stop=0.9, reach=2.6, start=0.12), sky(q, lods[0], stop=0.9, reach=0.7, start=0.05)
            q.c *= ((0.45 + 0.6 * smooth(0.05, 0.75, wide)) * (0.62 + 0.4 * smooth(0.1, 0.9, near)))[:, None]
    return {"coral_a": a, "coral_b": b}


# ---------- out ----------
def to_blender(name, part, kind, mats):
    """One object, one mesh, one material. Blender's z is our y."""
    me = bpy.data.meshes.new(name)
    q = np.stack([part.p[:, 0], -part.p[:, 2], part.p[:, 1]], 1)
    me.from_pydata(q.tolist(), [], part.t.tolist())
    me.shade_smooth()
    n = unit(part.n)
    a = me.attributes.new("custom_normal", "FLOAT_VECTOR", "POINT")
    a.data.foreach_set("vector", np.stack([n[:, 0], -n[:, 2], n[:, 1]], 1).astype(np.float32).ravel())
    c = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
    c.data.foreach_set("color", np.hstack([np.clip(part.c, 0, 1), np.ones((len(q), 1))]).astype(np.float32).ravel())
    me.color_attributes.active_color = c
    vi = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", vi)
    # The exporter turns v over on its way out, so it goes in turned over.
    w = np.stack([np.clip(part.sway, 0, 1), 1 - np.clip(part.phase, 0, 1)], 1).astype(np.float32)
    me.uv_layers.new(name="wind").data.foreach_set("uv", w[vi].ravel())
    if kind not in mats:
        m = bpy.data.materials.new(kind)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (1, 1, 1, 1)
        b.inputs["Roughness"].default_value = 0.85
        m.use_backface_culling = kind != "leaf"
        mats[kind] = m
    me.materials.append(mats[kind])
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def pack(path):
    """Write the exporter's file again with small numbers: a normal needs a byte an axis, not a float. A third less to fetch.

    Places stay floats, so a mesh can be taken out of the file and used as it is, without its node's scale. The
    wind map is named twice, TEXCOORD_0 and TEXCOORD_1, one accessor: three calls them `uv` and `uv1`, take either.
    """
    raw = open(path, "rb").read()
    n = struct.unpack("<I", raw[12:16])[0]
    g = json.loads(raw[20:20 + n])
    data = raw[20 + n + 8:]
    kinds = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
    wide = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}

    def read(i):
        a = g["accessors"][i]
        at = g["bufferViews"][a["bufferView"]].get("byteOffset", 0) + a.get("byteOffset", 0)
        return np.frombuffer(data, kinds[a["componentType"]], a["count"] * wide[a["type"]], at).reshape(a["count"], -1)

    views, access, blob = [], [], bytearray()

    def write(v, kind, type_, target, **more):
        blob.extend(b"\0" * (-len(blob) % 4))
        view = {"buffer": 0, "byteOffset": len(blob), "byteLength": v.nbytes, "target": target}
        if type_ == "VEC3" and v.shape[1] == 4:
            view["byteStride"] = v.itemsize * 4
        blob.extend(v.tobytes())
        views.append(view)
        access.append({"bufferView": len(views) - 1, "componentType": kind, "count": len(v), "type": type_, **more})
        return len(access) - 1

    for m in g["meshes"]:
        for p in m["primitives"]:
            a = p["attributes"]
            q = read(a["POSITION"])
            new = {"POSITION": write(q, 5126, "VEC3", 34962, min=q.min(0).tolist(), max=q.max(0).tolist())}
            v = np.zeros((len(q), 4), np.int8)
            v[:, :3] = np.round(read(a["NORMAL"]) * 127)
            new["NORMAL"] = write(v, 5120, "VEC3", 34962, normalized=True)
            new["COLOR_0"] = write(read(a["COLOR_0"]), 5123, "VEC4", 34962, normalized=True)
            w = np.round(np.clip(read(a["TEXCOORD_0"]), 0, 1) * 65535).astype(np.uint16)
            new["TEXCOORD_0"] = new["TEXCOORD_1"] = write(w, 5123, "VEC2", 34962, normalized=True)
            p["attributes"] = new
            p["indices"] = write(read(p["indices"]).astype(np.uint16), 5123, "SCALAR", 34963)
    blob.extend(b"\0" * (-len(blob) % 4))
    g.update(accessors=access, bufferViews=views, buffers=[{"byteLength": len(blob)}], extensionsUsed=["KHR_mesh_quantization"], extensionsRequired=["KHR_mesh_quantization"])
    head = json.dumps(g, separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    with open(path, "wb") as o:
        o.write(struct.pack("<4sII", b"glTF", 2, 28 + len(head) + len(blob)))
        o.write(struct.pack("<I4s", len(head), b"JSON") + head)
        o.write(struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = {}
    kinds = [("palm", palms, "leaf"), ("tree", trees, "leaf"), ("flamboyant", flamboyant, "leaf"), ("canopy", canopies, "leaf"),
             ("pandanus", pandanus, "leaf"), ("fern", fern, "leaf"), ("bush", shrubs, "leaf"), ("grass", grass, "leaf"),
             ("rock", rocks, "rock"), ("cliff", cliffs, "rock"), ("coral", corals, "coral")]
    for group, make, kind in kinds:
        if ONLY and not any(o.startswith(group) for o in ONLY):
            continue
        for name, lods in make().items():
            for lod, part in lods.items():
                to_blender(f"{name}_lod{lod}", part, kind, mats)
                print(f"{name}_lod{lod}: {len(part.t)} tris, {len(part.p)} verts")
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "flora.v1.glb")
    # Under another name until it is whole: a page that loads meanwhile gets the old file, not half of the new one.
    half = os.path.join(OUT, "flora.half.glb")
    bpy.ops.export_scene.gltf(filepath=half, export_format="GLB", export_apply=True, export_yup=True, export_cameras=False, export_lights=False,
                              export_animations=False, export_vertex_color="ACTIVE", export_all_vertex_colors=False)
    pack(half)
    os.replace(half, path)
    print(f"{path}: {os.path.getsize(path) / 1024:.0f} KB")


main()
