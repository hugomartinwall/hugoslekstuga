"""
The carpenter's bench for the house.

Every room is a Python file in scripts/house/modules/ that builds its
geometry with a Module, bakes real light into it with Cycles, and exports a
.glb plus light maps that the browser puts back together (lib/house/).

HOUSE COORDINATES, everywhere, in Blender and in the browser alike:
    x to the right, y up, z toward the viewer, in metres.
    The house is cut open at z = +2.2; the back walls stand at z = -2.2.
Nothing in a module ever needs to know that Blender is z-up.

LIGHT is baked in four groups, so the browser can turn them up and down
on their own and the bounced light follows:
    lamp   colour   the room's own lamps (goes up when the room wakes)
    aux    grey     a second source: the stove's fire, a work lamp, screens
    sky    grey     the evening sky: most of it from above and in front
    key    grey     the low sun, from behind and to the right (SUN)

    M = Module("workshop")
    M.box((1.2, .05, .6), (0, 1.2, 0), "pine")          # size, centre, material
    with M.part("lamp", origin=(0, 2.8, 0)):            # moves on its own
        M.cyl(.02, .4, (0, 2.6, 0), "brass")
    M.light("lamp", (0, 2.3, 0), watts=60, color="#ffc27a", radius=.08)
    M.anchor("steam", (0.4, 1.3, 0.2))                  # a point the engine wants
    M.finish()                                          # build, bake, export

Command line, handled by finish():
    --preview out.png [--cam x,y,z --look x,y,z --fov 30]   quick Cycles look
    --draft      quarter-cost bake, to try it in the browser
    --no-bake    geometry only (keeps the light maps that exist, so only
                 when neither the shapes nor their order changed)
    --keep       build it, put it in build/<name>.blend and stop: whole.py
                 makes a picture of all of them together
    --with a,b   the others that stand round it while it is baked or looked at,
                 from build/: they shade it and send light back, no more
HOUSE_THREADS=2 leaves the machine some room for other work, HOUSE_RAYS=0.4
bakes at full size with two rays where there would be five.
"""

import contextlib
import ctypes
import glob
import json
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time

import bpy  # first: it brings bmesh and mathutils with it
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

from outward import face_out

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
PUBLIC = os.path.join(ROOT, "public", "house")
TEX = os.path.join(PUBLIC, "tex")
DATA = os.path.join(ROOT, "lib", "house", "models")

BUILD = os.path.join(HERE, "build")

Z_CUT = 2.2
Z_BACK = -2.2

# The evening. SUN is the way its light goes (house axes): it stands low behind
# the garden, a good deal to the right. WINDOW is the middle of the open sky,
# which is over the lawn in front: behind the house there are trees.
SUN = (-0.72, -0.29, 0.62)
WINDOW = (-0.30, 0.72, 0.62)

# Metres one tile covers (u, v). Wood grain runs along v.
TILE = {
    "wood": (0.55, 1.1),
    "boards": (0.6, 1.2),
    "gloss": (0.8, 0.8),
    "plaster": (1.6, 1.6),
    "earth": (1.5, 1.5),
    "stone": (0.7, 0.7),
    "brick": (0.96, 0.96),
    "weave": (0.35, 0.35),
    "metal": (0.5, 0.5),
}

# name -> c: colour texture, n: normal+roughness texture, color: a tint (sRGB),
# rough: multiplies the texture's roughness, metal: reflects its own colour,
# emit: glows by itself (sRGB) with `gain`; `wake` true dims it with the room.
MATS = {
    # wood
    "pine": dict(c="wood", n="wood", color="#ffffff"),
    "pine_floor": dict(c="wood", n="wood", color="#f0d9bb", rough=0.75),
    "pine_dark": dict(c="wood", n="wood", color="#a9764a", rough=0.8),
    "walnut": dict(c="wood", n="wood", color="#6d4630", rough=0.65),
    "raw_timber": dict(c="wood", n="wood", color="#fff2da", rough=1.1),
    "old_timber": dict(c="boards", n="boards", color="#8d8275"),
    # painted boards, outdoors
    "falu_red": dict(c="boards", n="boards", color="#a8361f", rough=1.05),
    "ochre": dict(c="boards", n="boards", color="#e0a63e", rough=1.0),
    "white_wood": dict(c="boards", n="boards", color="#fbf6ea", rough=0.85),
    # painted, indoors and toys
    "white_gloss": dict(c="gloss", n="gloss", color="#fdf9f0"),
    "red_gloss": dict(c="gloss", n="gloss", color="#c9301c"),
    "blue_gloss": dict(c="gloss", n="gloss", color="#2c5c9e"),
    "yellow_gloss": dict(c="gloss", n="gloss", color="#f2b632"),
    "green_gloss": dict(c="gloss", n="gloss", color="#2f7a55"),
    "black_gloss": dict(c="gloss", n="gloss", color="#1d1b1c"),
    "skin": dict(c="wood", n="gloss", color="#ffdcb4"),
    # minerals
    "plaster": dict(c="plaster", n="plaster", color="#ffffff"),
    "stone": dict(c="stone", n="stone", color="#b9b6b1"),
    "brick": dict(c="brick", n="brick", color="#ffffff"),
    "earth": dict(c="earth", n="earth", color="#ffffff"),
    # soft
    "cloth": dict(c="weave", n="weave", color="#ffffff"),
    # metal
    "iron": dict(c="metal", n="metal", color="#3a3a3d", metal=True),
    "brass": dict(c="metal", n="metal", color="#d9a441", metal=True, rough=0.8),
    "tin": dict(c="metal", n="metal", color="#c9ccd0", metal=True),
    # what grows: thin, seen from both sides, lit through by the sun. It is not
    # in the light map (a light map has no room for a thousand leaves); the
    # browser lights it, and the kit tells every corner how much sun gets there
    "leaf": dict(color="#ffffff", kind="leaf", rough=0.45),
    "petal": dict(color="#ffffff", kind="leaf", rough=0.6),
    # glow and glass
    "bulb": dict(color="#ffe3b0", emit="#ffc67d", gain=7.0, wake=True),
    "glass": dict(color="#dfeff2", kind="glass"),
}


def srgb(hexstr):
    h = hexstr.lstrip("#")
    c = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def tint_of(t):
    if t is None:
        return (1.0, 1.0, 1.0)
    if isinstance(t, str):
        return srgb(t)
    if isinstance(t, (int, float)):
        return (t, t, t)
    return tuple(t)


def to_blender(v):
    return Vector((v[0], -v[2], v[1]))


SWAP = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))


class Part:
    def __init__(self, name, origin, baked):
        self.name, self.origin, self.baked = name, Vector(origin), baked
        self.verts, self.faces, self.mats, self.uvs, self.tints, self.smooth = [], [], [], [], [], []


class Module:
    def __init__(self, name, res=2048, seed=7, sky=1.0):
        self.name, self.res = name, res
        self.rng = random.Random(seed)
        self.parts = {}
        self.stack = [Matrix.Identity(4)]
        self.lights, self.anchors, self.specs = [], {}, {k: dict(v) for k, v in MATS.items()}
        self.used = set()
        self._part = self._get_part("static", (0, 0, 0), True)
        bpy.ops.wm.read_factory_settings(use_empty=True)

    # ------------------------------------------------------ structure

    def _get_part(self, name, origin, baked):
        if name not in self.parts:
            self.parts[name] = Part(name, origin, baked)
        return self.parts[name]

    @contextlib.contextmanager
    def part(self, name, origin=(0, 0, 0), baked=True, moves=False):
        """Geometry made inside moves on its own, about `origin`. `moves`: it
        goes right away from where it was made, so what stays is lit as if it
        were not there, and no shadow of it is left behind."""
        before = self._part
        self._part = self._get_part(name, self._m() @ Vector(origin), baked)
        self._part.moves = moves
        try:
            yield
        finally:
            self._part = before

    @contextlib.contextmanager
    def at(self, pos=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
        """Everything made inside is placed, turned (degrees) and scaled."""
        s = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
        m = Matrix.Translation(Vector(pos)) @ Euler([math.radians(a) for a in rot]).to_matrix().to_4x4()
        self.stack.append(self.stack[-1] @ m @ Matrix.Diagonal((*s, 1)))
        try:
            yield
        finally:
            self.stack.pop()

    def _m(self):
        return self.stack[-1]

    def material(self, name, **spec):
        """A material of the room's own. `c` may name an image in tex/."""
        if "tile" in spec:
            TILE[spec["c"]] = spec.pop("tile")
        self.specs[name] = spec
        return name

    def anchor(self, name, at, **extra):
        p = self._m() @ Vector(at)
        self.anchors[name] = dict(at=[round(c, 4) for c in p], **extra)

    def light(self, group, at, watts=50, color="#ffd9a8", radius=0.1, kind="POINT", size=None, look=None, angle=80, spares=()):
        """group: lamp | aux, or key for more sun. kind: POINT, SPOT (look, angle) or
        AREA (look, size).
        spares: the parts that get nothing of it, such as what stands outside the
        window in the way of a lamp that is meant for the floor."""
        self.lights.append(
            dict(group=group, at=self._m() @ Vector(at), watts=watts, color=srgb(color), radius=radius, kind=kind, size=size,
                 look=None if look is None else self._m() @ Vector(look), angle=angle, spares=frozenset(spares))
        )

    # ------------------------------------------------------ raw meshes

    def mesh(self, verts, faces, mat, uvs=None, tint=None, smooth=False, grain="y", local=True, jitter=True):
        """Any mesh. uvs: per face, a list of (u, v) per corner, in tile units
        (metres / TILE). Left out, faces are box-projected in metres with
        the grain along `grain`. tint: one, or a list with one per vertex.
        A leaf with two sides names its corners twice, there and back."""
        p = self._part
        self.used.add(mat)
        spec = self.specs[mat]
        tile = TILE.get(spec.get("c"), (1.0, 1.0))
        m = self._m() if local else Matrix.Identity(4)
        flip = m.determinant() < 0
        base = len(p.verts)
        lv = [Vector(v) for v in verts]
        per_vertex = isinstance(tint, list)
        tint = list(tint) if per_vertex else tint_of(tint)
        # Blender keeps one of two faces on the same corners, and the bake cannot
        # tell two in one place apart: the back gets its own, a hair behind
        faces, seen = [tuple(f) for f in faces], set()
        for i, f in enumerate(faces):
            if frozenset(f) in seen:
                off = (lv[f[1]] - lv[f[0]]).cross(lv[f[2]] - lv[f[1]]).normalized() * 0.0008
                faces[i] = tuple(range(len(lv), len(lv) + len(f)))
                lv += [lv[k] + off for k in f]
                tint += [tint[k] for k in f] if per_vertex else ()
            seen.add(frozenset(f))
        p.verts.extend((m @ v) - p.origin for v in lv)
        ou, ov = (self.rng.random(), self.rng.random()) if jitter else (0, 0)
        g = "xyz".index(grain)
        for fi, f in enumerate(faces):
            idx = list(f)
            if uvs is not None:
                fuv = [tuple(q) for q in uvs[fi]]
            else:
                a = lv[idx[0]]
                n = Vector((0, 0, 0))
                for i in range(1, len(idx) - 1):
                    n += (lv[idx[i]] - a).cross(lv[idx[i + 1]] - a)
                ax = max(range(3), key=lambda k: abs(n[k]))
                rest = [k for k in (0, 1, 2) if k != ax]
                if g in rest:
                    kv, ku = g, [k for k in rest if k != g][0]
                else:
                    ku, kv = rest
                fuv = [(lv[i][ku] / tile[0] + ou, lv[i][kv] / tile[1] + ov) for i in idx]
            tt = [tint_of(tint[i]) for i in idx] if per_vertex else [tint] * len(idx)
            if flip:
                idx, fuv, tt = idx[::-1], fuv[::-1], tt[::-1]
            p.faces.append([base + i for i in idx])
            p.uvs.append(fuv)
            p.tints.append(tt)
            p.mats.append(mat)
            p.smooth.append(smooth)

    # ------------------------------------------------------ shapes

    def box(self, size, at, mat, rot=(0, 0, 0), bevel=0.004, seg=1, tint=None, grain=None, skip="", vary=0.0, sawn=None):
        """A block. skip: faces nobody sees, letters of l r b t k f
        (left right bottom top bacK front). vary: random lightness per block.
        sawn: the tint of the front, where a painted beam is sawn off."""
        w, h, d = size
        x, y, z = w / 2, h / 2, d / 2
        if grain is None:
            grain = "xyz"[max(range(3), key=lambda k: size[k])]
        tint = tint_of(tint)
        if vary:
            k = 1 + self.rng.uniform(-vary, vary)
            tint = tuple(c * k for c in tint)
        v = [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z), (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
        f = {"k": (0, 3, 2, 1), "f": (4, 5, 6, 7), "b": (0, 1, 5, 4), "t": (3, 7, 6, 2), "l": (0, 4, 7, 3), "r": (1, 2, 6, 5)}
        bevel = min(bevel, min(size) * 0.45)
        with self.at(at, rot):
            if bevel > 0:
                bm = bmesh.new()
                bv = [bm.verts.new(q) for q in v]
                keep = {}
                for k, q in f.items():
                    keep[k] = bm.faces.new([bv[i] for i in q])
                bm.normal_update()
                edges = [e for e in bm.edges if not all(any(e in keep[s].edges for s in skip if keep[s] is lf) for lf in e.link_faces)]
                dirs = {"k": (0, 0, -1), "f": (0, 0, 1), "b": (0, -1, 0), "t": (0, 1, 0), "l": (-1, 0, 0), "r": (1, 0, 0)}
                bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=seg, profile=0.5, affect="EDGES", clamp_overlap=True)
                bm.normal_update()
                bm.verts.index_update()
                faces = []
                for q in bm.faces:
                    if any(q.normal.dot(Vector(dirs[s])) > 0.98 for s in skip):
                        continue
                    faces.append([vv.index for vv in q.verts])
                verts = [vv.co.copy() for vv in bm.verts]
                bm.free()
                if sawn:
                    tint = [sawn if q.z > z - bevel * 0.6 else tint for q in verts]
                self.mesh(verts, faces, mat, tint=tint, grain=grain, smooth=seg > 1)
            else:
                self.mesh(v, [q for k, q in f.items() if k not in skip], mat, tint=tint, grain=grain)

    def boards(self, plane, u0, u1, v0, v1, at, mat, width=0.12, thick=0.02, gap=0.003, run="v", holes=(),
               vary=0.10, tint=None, face=1, lengths=None, wobble=0.0015):
        """A run of separate boards covering a rectangle, with holes cut out.

        plane 'xy' (a wall, facing z), 'zy' (a wall, facing x) or 'xz' (floor,
        facing y); u0..u1 by v0..v1 in that plane; `at` is the plane's place on
        its axis and `face` +1/-1 which way it looks. run: the boards lie along
        'u' or 'v'. holes: (u0, u1, v0, v1). lengths: butt-joint floor boards
        in random lengths around this many metres."""
        ax = {"xy": (0, 1, 2), "zy": (2, 1, 0), "xz": (0, 2, 1)}[plane]
        a0, a1, b0, b1 = (u0, u1, v0, v1) if run == "v" else (v0, v1, u0, u1)
        n = max(1, round((a1 - a0) / width))
        w = (a1 - a0) / n
        for i in range(n):
            s, e = a0 + i * w, a0 + (i + 1) * w
            runs = [(b0, b1)]
            for hu0, hu1, hv0, hv1 in holes:
                ha0, ha1, hb0, hb1 = (hu0, hu1, hv0, hv1) if run == "v" else (hv0, hv1, hu0, hu1)
                if e <= ha0 + 0.004 or s >= ha1 - 0.004:
                    continue
                nxt = []
                for q0, q1 in runs:
                    if hb0 > q0:
                        nxt.append((q0, min(q1, hb0)))
                    if hb1 < q1:
                        nxt.append((max(q0, hb1), q1))
                    # a board only partly inside the hole is notched, and the
                    # casing hides the notch: cut it all the same
                runs = [(q0, q1) for q0, q1 in nxt if q1 - q0 > 0.01]
            if lengths:
                cut = []
                for q0, q1 in runs:
                    p = q0 + self.rng.uniform(0.2, 1.0) * lengths
                    last = q0
                    while p < q1 - 0.25:
                        cut.append((last, p))
                        last = p
                        p += self.rng.uniform(0.75, 1.25) * lengths
                    cut.append((last, q1))
                runs = cut
            for q0, q1 in runs:
                size, c = [0, 0, 0], [0, 0, 0]
                ia, ib = (ax[0], ax[1]) if run == "v" else (ax[1], ax[0])
                size[ia], size[ib], size[ax[2]] = w - gap, q1 - q0 - (0.002 if lengths else 0), thick
                c[ia], c[ib] = (s + e) / 2, (q0 + q1) / 2
                c[ax[2]] = at - face * thick / 2 + self.rng.uniform(-wobble, wobble)
                back = {("xy", 1): "k", ("xy", -1): "f", ("zy", 1): "l", ("zy", -1): "r", ("xz", 1): "b", ("xz", -1): "t"}[(plane, face)]
                self.box(size, c, mat, bevel=min(0.004, thick * 0.3), tint=tint, grain="xyz"[ib], skip=back, vary=vary)

    def cyl(self, r, h, at, mat, r2=None, seg=20, rot=(0, 0, 0), caps=True, tint=None, bevel=0.0):
        """A cylinder (or cone, with r2 at the top) standing on y, centred."""
        r2 = r if r2 is None else r2
        prof = [(r, -h / 2), (r2, h / 2)]
        if bevel:
            prof = [(r - bevel, -h / 2), (r, -h / 2 + bevel), (r2, h / 2 - bevel), (r2 - bevel, h / 2)]
        if caps:
            prof = [(0, prof[0][1])] + prof + [(0, prof[-1][1])]
        self.lathe(prof, at, mat, seg=seg, rot=rot, tint=tint)

    def lathe(self, profile, at, mat, seg=28, rot=(0, 0, 0), tint=None, sharp=True, arc=360):
        """Turn a profile [(radius, y), ...] from bottom to top about y.
        tint may be a list with one tint per profile point (painted rings)."""
        spec = self.specs[mat]
        tu, tv = TILE.get(spec.get("c"), (1.0, 1.0))
        full = arc >= 360
        cols = seg if full else seg + 1
        verts, tints = [], []
        rmax = max(p[0] for p in profile) or 1
        for i, (r, y) in enumerate(profile):
            t = tint[i] if isinstance(tint, list) else tint
            for j in range(cols):
                a = math.radians(arc) * j / seg
                verts.append((math.sin(a) * r, y, math.cos(a) * r))
                tints.append(tint_of(t))
        faces, uvs = [], []
        run = 0.0
        circ = max(1, round(2 * math.pi * rmax / tu)) if full else 2 * math.pi * rmax * arc / 360 / tu
        for i in range(len(profile) - 1):
            (r0, y0), (r1, y1) = profile[i], profile[i + 1]
            step = math.hypot(r1 - r0, y1 - y0)
            for j in range(seg):
                k = (j + 1) % cols if full else j + 1
                a, b, c, d = i * cols + j, i * cols + k, (i + 1) * cols + k, (i + 1) * cols + j
                ua, ub = j / seg * circ, (j + 1) / seg * circ
                va, vb = run / tv, (run + step) / tv
                if r0 < 1e-6 and r1 < 1e-6:
                    continue
                if r0 < 1e-6:
                    faces.append((a, c, d)); uvs.append(((ua, va), (ub, vb), (ua, vb)))
                elif r1 < 1e-6:
                    faces.append((a, b, d)); uvs.append(((ua, va), (ub, va), (ua, vb)))
                else:
                    faces.append((a, b, c, d)); uvs.append(((ua, va), (ub, va), (ub, vb), (ua, vb)))
            run += step
        with self.at(at, rot):
            self.mesh(verts, faces, mat, uvs=uvs, tint=tints, smooth=True)

    def ball(self, r, at, mat, seg=24, rings=14, squash=1.0, rot=(0, 0, 0), tint=None):
        prof = [(math.sin(math.pi * i / rings) * r, -math.cos(math.pi * i / rings) * r * squash) for i in range(rings + 1)]
        prof[0], prof[-1] = (0, prof[0][1]), (0, prof[-1][1])
        self.lathe(prof, at, mat, seg=seg, rot=rot, tint=tint)

    def tube(self, pts, r, mat, seg=8, tint=None, caps=True, smooth_path=0):
        """A round bar, rope, pipe or cable through points. r: one radius or
        one per point. smooth_path: Catmull-Rom points added per segment."""
        P = [Vector(p) for p in pts]
        R = list(r) if isinstance(r, (list, tuple)) else [r] * len(P)
        if smooth_path:
            Q, S = [], []
            for i in range(len(P) - 1):
                p0, p1, p2, p3 = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
                for k in range(smooth_path):
                    t = k / smooth_path
                    Q.append(0.5 * ((2 * p1) + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t**2 + (3 * p1 - p0 - 3 * p2 + p3) * t**3))
                    S.append(R[i] + (R[i + 1] - R[i]) * t)
            P, R = Q + [P[-1]], S + [R[-1]]
        spec = self.specs[mat]
        tu, tv = TILE.get(spec.get("c"), (1.0, 1.0))
        up = Vector((0, 1, 0)) if abs((P[1] - P[0]).normalized().y) < 0.9 else Vector((1, 0, 0))
        verts, faces, uvs = [], [], []
        run, runs = 0.0, []
        for i, p in enumerate(P):
            d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
            s = d.cross(up).normalized()
            up = s.cross(d).normalized()
            if i:
                run += (p - P[i - 1]).length
            runs.append(run)
            for j in range(seg):
                a = 2 * math.pi * j / seg
                verts.append(p + (s * math.cos(a) + up * math.sin(a)) * R[i])
        for i in range(len(P) - 1):
            for j in range(seg):
                k = (j + 1) % seg
                faces.append((i * seg + j, i * seg + k, (i + 1) * seg + k, (i + 1) * seg + j))
                uvs.append(((j / seg, runs[i] / tv), ((j + 1) / seg, runs[i] / tv), ((j + 1) / seg, runs[i + 1] / tv), (j / seg, runs[i + 1] / tv)))
        if caps:
            n = len(P) - 1
            faces.append(tuple(range(seg - 1, -1, -1))); uvs.append([(0, 0)] * seg)
            faces.append(tuple(n * seg + j for j in range(seg))); uvs.append([(0, 0)] * seg)
        self.mesh(verts, faces, mat, uvs=uvs, tint=tint, smooth=True)

    def sheet(self, fn, nu, nv, mat, tint=None, uv=None, two_sided=False, thick=0.0):
        """A surface from fn(s, t) -> (x, y, z), s and t in 0..1. uv(s, t) in
        tile units; left out, arc length in metres. two_sided adds the back."""
        g = [[Vector(fn(i / nu, j / nv)) for i in range(nu + 1)] for j in range(nv + 1)]
        spec = self.specs[mat]
        tu, tv = TILE.get(spec.get("c"), (1.0, 1.0))
        lu = sum((g[nv // 2][i + 1] - g[nv // 2][i]).length for i in range(nu)) / tu
        lv = sum((g[j + 1][nu // 2] - g[j][nu // 2]).length for j in range(nv)) / tv
        uvf = uv or (lambda s, t: (s * lu, t * lv))
        verts = [q for row in g for q in row]
        w = nu + 1
        faces = [(j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i) for j in range(nv) for i in range(nu)]
        uvs = [[uvf(i / nu, j / nv), uvf((i + 1) / nu, j / nv), uvf((i + 1) / nu, (j + 1) / nv), uvf(i / nu, (j + 1) / nv)] for j in range(nv) for i in range(nu)]
        tints = tint
        if callable(tint):
            tints = [tint(i / nu, j / nv) for j in range(nv + 1) for i in range(nu + 1)]
        self.mesh(verts, faces, mat, uvs=uvs, tint=tints, smooth=True)
        if two_sided:
            off = []
            for j in range(nv + 1):
                for i in range(nu + 1):
                    a = g[j][min(i + 1, nu)] - g[j][max(i - 1, 0)]
                    b = g[min(j + 1, nv)][i] - g[max(j - 1, 0)][i]
                    n = a.cross(b)
                    off.append(g[j][i] - (n.normalized() if n.length > 0 else Vector((0, 0, 1))) * max(thick, 0.002))
            self.mesh(off, [f[::-1] for f in faces], mat, uvs=[u[::-1] for u in uvs], tint=tints, smooth=True)

    def cushion(self, size, at, mat, rot=(0, 0, 0), puff=0.35, tint=None, div=8):
        """A stuffed block: a rounded, slightly swollen box."""
        w, h, d = size
        verts, faces, idx = [], [], {}

        def vid(p):
            k = tuple(round(c, 5) for c in p)
            if k not in idx:
                q = Vector(p)
                s = Vector([math.copysign(abs(c) ** (1 - puff * 0.55), c) for c in q])
                r = Vector([c * math.sqrt(max(0.0, 1 - 0.5 * (s[(i + 1) % 3] ** 2) * puff - 0.5 * (s[(i + 2) % 3] ** 2) * puff)) for i, c in enumerate(s)])
                idx[k] = len(verts)
                verts.append((r.x * w / 2, r.y * h / 2, r.z * d / 2))
            return idx[k]

        for ax in range(3):
            for sg in (-1, 1):
                for i in range(div):
                    for j in range(div):
                        c = []
                        for (a, b) in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                            q = [0, 0, 0]
                            q[ax] = sg
                            q[(ax + 1) % 3] = a / div * 2 - 1
                            q[(ax + 2) % 3] = b / div * 2 - 1
                            c.append(vid(q))
                        faces.append(tuple(c) if sg > 0 else tuple(c[::-1]))
        with self.at(at, rot):
            self.mesh(verts, faces, mat, tint=tint, smooth=True)

    def rock(self, r, at, mat="stone", rough=0.25, tint=None, squash=0.7, div=2, seed=None):
        rg = random.Random(self.rng.random() if seed is None else seed)
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=div + 1, radius=1)
        import mathutils.noise as mn
        o = Vector((rg.random() * 90, rg.random() * 90, rg.random() * 90))
        for v in bm.verts:
            k = 1 + rough * 1.6 * mn.noise(v.co * 1.1 + o) + rough * 0.5 * mn.noise(v.co * 3.1 + o)
            v.co = Vector((v.co.x * k, v.co.y * k * squash, v.co.z * k)) * r
        bm.verts.index_update()
        verts = [v.co.copy() for v in bm.verts]
        faces = [[v.index for v in f.verts] for f in bm.faces]
        bm.free()
        with self.at(at, (0, rg.random() * 360, 0)):
            self.mesh(verts, faces, mat, tint=tint, smooth=True)

    def text(self, string, size, at, mat, rot=(0, 0, 0), depth=0.02, font=None, align="CENTER", bevel=0.0, tint=None):
        """Solid letters, facing z. font: a .ttf path."""
        cu = bpy.data.curves.new("t", "FONT")
        cu.body, cu.size, cu.extrude, cu.align_x, cu.align_y = string, size, depth / 2, align, "CENTER"
        cu.bevel_depth, cu.bevel_resolution, cu.resolution_u = bevel, 1, 6
        if font:
            cu.font = bpy.data.fonts.load(font)
        ob = bpy.data.objects.new("t", cu)
        bpy.context.scene.collection.objects.link(ob)
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        verts = [v.co.copy() for v in me.vertices]
        faces = [list(p.vertices) for p in me.polygons]
        bpy.data.objects.remove(ob)
        with self.at(at, rot):
            self.mesh(verts, faces, mat, tint=tint)

    def blender(self, ob, mat, tint=None, smooth=True, coords="house"):
        """Take over an object made with bpy, modifiers applied. coords says
        whether its mesh was modelled in 'house' or 'blender' axes."""
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        me.transform(ob.matrix_world)
        if coords == "blender":
            me.transform(SWAP.inverted())
        self.mesh([v.co.copy() for v in me.vertices], [list(p.vertices) for p in me.polygons], mat, tint=tint, smooth=smooth)
        bpy.data.objects.remove(ob, do_unlink=True)

    def grow(self, plant, at=(0, 0, 0), turn=0.0, scale=1.0, lean=(0, 0), mat=None, tint=None):
        """Puts a plant from plants.py here. turn and lean in degrees. Its green
        is "leaf", its flowers "petal", unless `mat` says something else."""
        with self.at(at, (lean[0], turn, lean[1]), scale):
            for name, verts, faces, tints in plant.pieces():
                k = tint_of(tint)
                self.mesh(verts, faces, mat or name, tint=[tuple(c * q for c, q in zip(t, k)) for t in tints], smooth=True, jitter=False)

    # ------------------------------------------------------ joinery

    def picture(self, size, at, image_mat, frame="walnut", rot=(0, 0, 0), border=0.035, depth=0.03):
        """A framed picture facing z. image_mat's texture is stretched to fit."""
        w, h = size
        with self.at(at, rot):
            self.quad((w, h), (0, 0, depth * 0.35), image_mat)
            b = border
            self.box((w + 2 * b, b, depth), (0, h / 2 + b / 2, 0), frame, grain="x")
            self.box((w + 2 * b, b, depth), (0, -h / 2 - b / 2, 0), frame, grain="x")
            self.box((b, h, depth), (-w / 2 - b / 2, 0, 0), frame)
            self.box((b, h, depth), (w / 2 + b / 2, 0, 0), frame)

    def quad(self, size, at, mat, rot=(0, 0, 0), tint=None):
        """A flat picture facing z with its texture stretched once across it."""
        w, h = size[0] / 2, size[1] / 2
        with self.at(at, rot):
            self.mesh([(-w, -h, 0), (w, -h, 0), (w, h, 0), (-w, h, 0)], [(0, 1, 2, 3)], mat,
                      uvs=[((0, 0), (1, 0), (1, 1), (0, 1))], tint=tint)

    def window(self, w, h, at, rot=(0, 0, 0), frame="white_wood", cols=2, rows=3, depth=0.09, casing=0.09, sill=True, glass="glass"):
        """A framed casement facing z, centred at `at`; casings on the front."""
        with self.at(at, rot):
            t = 0.045
            for sx in (-1, 1):
                self.box((t, h, depth), (sx * (w / 2 - t / 2), 0, 0), frame)
            for sy in (-1, 1):
                self.box((w, t, depth), (0, sy * (h / 2 - t / 2), 0), frame)
            for i in range(1, cols):
                x = -w / 2 + i * w / cols
                self.box((0.03 if cols != 2 else 0.05, h, 0.035), (x, 0, 0), frame)
            for j in range(1, rows):
                self.box((w - t, 0.022, 0.028), (0, -h / 2 + j * h / rows, 0), frame)
            if glass:
                self.quad((w - t, h - t), (0, 0, -0.005), glass)
            c = casing
            if c:
                z = depth / 2 + 0.012
                self.box((w + 2 * c + 0.04, c * 1.15, 0.03), (0, h / 2 + c * 0.55, z), frame)
                for sx in (-1, 1):
                    self.box((c, h, 0.024), (sx * (w / 2 + c / 2), 0, z), frame)
                if sill:
                    self.box((w + 2 * c + 0.06, 0.04, 0.09), (0, -h / 2 - 0.02, z + 0.025), frame)

    # ------------------------------------------------------ build

    def _material(self, name):
        spec = self.specs[name]
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfDiffuse")
        nt.links.new(bsdf.outputs[0], out.inputs[0])
        rgb = nt.nodes.new("ShaderNodeRGB")
        rgb.outputs[0].default_value = (*srgb(spec.get("color", "#ffffff")), 1)
        vc = nt.nodes.new("ShaderNodeVertexColor")
        vc.layer_name = "Tint"
        mul = nt.nodes.new("ShaderNodeVectorMath")
        mul.operation = "MULTIPLY"
        nt.links.new(rgb.outputs[0], mul.inputs[0])
        nt.links.new(vc.outputs[0], mul.inputs[1])
        last = mul.outputs[0]
        if spec.get("c"):
            f = os.path.join(TEX, spec["c"] + "_c.webp")
            if not os.path.exists(f):
                f = os.path.join(TEX, spec["c"] + ".webp")
            img = bpy.data.images.load(f, check_existing=True)
            tx = nt.nodes.new("ShaderNodeTexImage")
            tx.image = img
            uv = nt.nodes.new("ShaderNodeUVMap")
            uv.uv_map = "UVMap"
            nt.links.new(uv.outputs[0], tx.inputs[0])
            m2 = nt.nodes.new("ShaderNodeVectorMath")
            m2.operation = "MULTIPLY"
            nt.links.new(tx.outputs[0], m2.inputs[0])
            nt.links.new(last, m2.inputs[1])
            last = m2.outputs[0]
        nt.links.new(last, bsdf.inputs[0])
        if spec.get("kind") == "leaf":
            # half of the light goes through, and is yellower for it
            thin = nt.nodes.new("ShaderNodeBsdfTranslucent")
            warm = nt.nodes.new("ShaderNodeVectorMath")
            warm.operation = "MULTIPLY"
            warm.inputs[1].default_value = (1.5, 1.4, 0.45) if name.startswith("leaf") else (1.05, 1.0, 0.95)
            nt.links.new(last, warm.inputs[0])
            nt.links.new(warm.outputs[0], thin.inputs[0])
            half = nt.nodes.new("ShaderNodeMixShader")
            half.inputs[0].default_value = 0.42
            nt.links.new(bsdf.outputs[0], half.inputs[1])
            nt.links.new(thin.outputs[0], half.inputs[2])
            nt.links.new(half.outputs[0], out.inputs[0])
        elif spec.get("emit"):
            # seen by the camera; the lights do the lighting, without noise
            em = nt.nodes.new("ShaderNodeEmission")
            em.inputs[0].default_value = (*srgb(spec["emit"]), 1)
            em.inputs[1].default_value = spec.get("gain", 3.0)
            lp = nt.nodes.new("ShaderNodeLightPath")
            mx = nt.nodes.new("ShaderNodeMixShader")
            tr = nt.nodes.new("ShaderNodeBsdfTransparent")
            nt.links.new(lp.outputs["Is Camera Ray"], mx.inputs[0])
            nt.links.new(tr.outputs[0], mx.inputs[1])
            nt.links.new(em.outputs[0], mx.inputs[2])
            nt.links.new(mx.outputs[0], out.inputs[0])
        elif spec.get("kind") == "glass":
            tr = nt.nodes.new("ShaderNodeBsdfTransparent")
            tr.inputs[0].default_value = (0.92, 0.97, 0.98, 1)
            nt.links.new(tr.outputs[0], out.inputs[0])
        return m

    def build(self):
        self.mat_objs = {n: self._material(n) for n in sorted(self.used)}
        self.objects = []
        face_out(self.parts.values(), self.name)
        for p in self.parts.values():
            if not p.faces:
                continue
            me = bpy.data.meshes.new(p.name)
            me.from_pydata([to_blender(v) for v in p.verts], [], p.faces)
            names = sorted(set(p.mats))
            for n in names:
                me.materials.append(self.mat_objs[n])
            me.polygons.foreach_set("material_index", [names.index(n) for n in p.mats])
            me.polygons.foreach_set("use_smooth", [True] * len(p.faces))
            uv = me.uv_layers.new(name="UVMap")
            uv.data.foreach_set("uv", [c for f in p.uvs for q in f for c in q])
            col = me.color_attributes.new("Tint", "FLOAT_COLOR", "CORNER")
            col.data.foreach_set("color", [c for f in p.tints for q in f for c in (*q, 1.0)])
            me.set_sharp_from_angle(angle=math.radians(38))
            hard = [not s for s in p.smooth]
            if any(hard):
                me.polygons.foreach_set("use_smooth", p.smooth)
            me.validate()
            ob = bpy.data.objects.new(p.name, me)
            ob.location = to_blender(p.origin)
            bpy.context.scene.collection.objects.link(ob)
            ob["baked"] = p.baked
            ob["moves"] = getattr(p, "moves", False)
            self.objects.append(ob)
        tris = sum(len(q.vertices) - 2 for o in self.objects for q in o.data.polygons)
        print(f"[{self.name}] {len(self.objects)} parts, {tris} triangles, {len(self.used)} materials")
        self._lights()

    def _lights(self):
        s = bpy.context.scene
        for i, L in enumerate(self.lights):
            d = bpy.data.lights.new(f"L{i}", L["kind"])
            d.energy, d.color = L["watts"], L["color"]
            if L["kind"] == "AREA":
                d.shape = "RECTANGLE"
                d.size, d.size_y = L["size"] or (0.5, 0.5)
            else:
                d.shadow_soft_size = L["radius"]
            if L["kind"] == "SPOT":
                d.spot_size, d.spot_blend = math.radians(L["angle"]), 0.7
            o = bpy.data.objects.new(f"L{i}", d)
            o.location = to_blender(L["at"])
            if L["look"] is not None:
                o.rotation_euler = (to_blender(L["look"]) - o.location).to_track_quat("-Z", "Y").to_euler()
            s.collection.objects.link(o)
            o["group"] = L["group"]
            L["ob"] = o
        d = bpy.data.lights.new("key", "SUN")
        d.energy, d.angle = 3.1416, math.radians(2.6)
        o = bpy.data.objects.new("key", d)
        o.rotation_euler = to_blender(SUN).to_track_quat("-Z", "Y").to_euler()
        s.collection.objects.link(o)
        o["group"] = "key"
        self.key = o
        w = bpy.data.worlds.new("sky")
        s.world = w
        w.use_nodes = True
        nt = w.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputWorld")
        self.bg = nt.nodes.new("ShaderNodeBackground")
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        toward = nt.nodes.new("ShaderNodeVectorMath")
        toward.operation = "DOT_PRODUCT"
        toward.inputs[1].default_value = -to_blender(WINDOW).normalized()
        ramp = nt.nodes.new("ShaderNodeMapRange")
        ramp.inputs[1].default_value, ramp.inputs[2].default_value = -0.55, 0.85
        ramp.inputs[3].default_value, ramp.inputs[4].default_value = 0.16, 1.15
        nt.links.new(geo.outputs["Incoming"], toward.inputs[0])
        nt.links.new(toward.outputs["Value"], ramp.inputs[0])
        self.hue = nt.nodes.new("ShaderNodeVectorMath")       # grey in the bake, blue in a preview
        self.hue.operation = "MULTIPLY"
        self.hue.inputs[1].default_value = (1, 1, 1)
        nt.links.new(ramp.outputs[0], self.hue.inputs[0])
        nt.links.new(self.hue.outputs[0], self.bg.inputs[0])
        nt.links.new(self.bg.outputs[0], out.inputs[0])

    def _show(self, groups):
        for o in bpy.context.scene.objects:
            if o.type == "LIGHT":
                o.hide_render = o["group"] not in groups
        self.bg.inputs[1].default_value = 1.0 if "sky" in groups else 0.0

    # ------------------------------------------------------ look

    def preview(self, path, cam=(0, 4, 14), look=(0, 3, 0), fov=30, size=(960, 600), spp=24, mixv=(0.42, 0.55, 7.6, 0.25)):
        """A quick Cycles picture with roughly the browser's light balance:
        lamps, sky, sun (and what a room has more of it), and the second source."""
        s = bpy.context.scene
        self._cycles(spp)
        s.cycles.use_denoising = True
        self._show(("lamp", "aux", "key", "sky"))
        self.bg.inputs[1].default_value = mixv[1]
        self.hue.inputs[1].default_value = (0.62, 0.74, 0.95)
        gold = (1.0, 0.62, 0.28)
        self.key.data.energy, self.key.data.color = 3.1416 * mixv[2], gold
        for L in self.lights:
            L["ob"].data.energy = L["watts"] * {"lamp": mixv[0], "key": mixv[2]}.get(L["group"], mixv[3])
            if L["group"] == "key":
                L["ob"].data.color = gold
        c = bpy.data.cameras.new("cam")
        c.sensor_fit = "VERTICAL"
        c.angle = math.radians(fov)
        o = bpy.data.objects.new("cam", c)
        o.location = to_blender(cam)
        o.rotation_euler = (to_blender(look) - o.location).to_track_quat("-Z", "Y").to_euler()
        s.collection.objects.link(o)
        s.camera = o
        s.render.resolution_x, s.render.resolution_y = size
        s.view_settings.view_transform = "AgX"
        s.view_settings.look = "AgX - Punchy"
        s.view_settings.exposure = 1.0
        s.render.filepath = os.path.abspath(path)
        s.render.image_settings.file_format = "PNG"
        t = time.time()
        bpy.ops.render.render(write_still=True)
        self.key.data.energy, self.key.data.color = 3.1416, (1, 1, 1)
        self.hue.inputs[1].default_value = (1, 1, 1)
        for L in self.lights:
            L["ob"].data.energy, L["ob"].data.color = L["watts"], L["color"]
        print(f"[{self.name}] preview {path} in {time.time() - t:.0f}s")

    def _cycles(self, spp):
        s = bpy.context.scene
        s.render.engine = "CYCLES"
        c = s.cycles
        spp = max(4, round(spp * float(os.environ.get("HOUSE_RAYS", 1))))
        c.device, c.samples, c.use_adaptive_sampling = "CPU", spp, False
        c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transparent_max_bounces = 5, 5, 0, 8
        c.sample_clamp_indirect = 6
        c.caustics_reflective = c.caustics_refractive = False
        s.render.threads_mode = "FIXED"
        s.render.threads = int(os.environ.get("HOUSE_THREADS", os.cpu_count() or 4))

    # ------------------------------------------------------ bake

    def _light_uvs(self):
        bpy.ops.object.select_all(action="DESELECT")
        obs = [o for o in self.objects if o["baked"]]
        for o in obs:
            lm = o.data.uv_layers.new(name="Light")
            o.data.uv_layers.active = lm
            o.select_set(True)
        if not obs:
            return False                        # nothing here keeps its light
        for o in obs:                           # a leaf is lit in the browser
            thin = self._thin(o)
            o.data.polygons.foreach_set("hide", thin)
        bpy.context.view_layer.objects.active = obs[0]
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=0.0, area_weight=0.6, correct_aspect=False, scale_to_bounds=False)
        bpy.ops.uv.select_all(action="SELECT")
        bpy.ops.uv.average_islands_scale()
        bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="FRACTION", margin=1.6 / self.res, shape_method="AABB")
        bpy.ops.object.mode_set(mode="OBJECT")
        for o in obs:
            thin = np.array(self._thin(o))
            if thin.any():
                me = o.data
                me.polygons.foreach_set("hide", np.zeros(len(me.polygons), bool))
                me.vertices.foreach_set("hide", np.zeros(len(me.vertices), bool))
                me.edges.foreach_set("hide", np.zeros(len(me.edges), bool))
                n = np.empty(len(me.polygons), np.int32)
                me.polygons.foreach_get("loop_total", n)
                uv = np.empty(len(me.loops) * 2, np.float32)
                me.uv_layers["Light"].data.foreach_get("uv", uv)
                uv.reshape(-1, 2)[np.repeat(thin, n)] = 0
                me.uv_layers["Light"].data.foreach_set("uv", uv)
        return True

    def _thin(self, o):
        """Which faces of an object are leaves."""
        kinds = [self.specs.get(m.name.split(".")[0], {}).get("kind") == "leaf" for m in o.data.materials]
        return [kinds[p.material_index] for p in o.data.polygons]

    def leaf_light(self, rays=14):
        """How much of the sky and of the sun every corner of a leaf sees. The
        sky goes into its colour, the sun into the fourth number beside it:
        the browser turns the leaf in the wind and does the rest. (The colour is
        kept as its root: eight bits are too few for dark greens.)"""
        todo = [o for o in self.objects if any(self._thin(o))]
        if not todo:
            return
        t = time.time()
        if self.name != "critters":
            bpy.context.view_layer.update()
            V, T, clear = triangles([o for o in bpy.context.scene.objects if o.type == "MESH"])
            hit = BVHTree.FromPolygons(V.tolist(), T[clear < 0.8].tolist(), all_triangles=True).ray_cast      # a pane is in nobody's way
        up = to_blender(WINDOW).normalized()
        dirs, weight = [], []
        for i in range(rays):                   # a spread of directions over the whole ball
            y = 1 - 2 * (i + 0.5) / rays
            r, a = math.sqrt(1 - y * y), i * 2.39996
            d = Vector((r * math.cos(a), r * math.sin(a), y))
            dirs.append(d)
            weight.append(0.16 + 0.99 * max(0.0, min(1.0, (d.dot(up) + 0.55) / 1.4)))
        whole = sum(weight)
        sun = -to_blender(SUN).normalized()
        side = sun.orthogonal().normalized()
        near = [(sun + (side * math.cos(a) + sun.cross(side) * math.sin(a)) * 0.022 * k).normalized() for a, k in ((0, 0), (0.5, 1), (2.6, 1), (4.7, 1))]
        n = 0
        for o in todo:
            me, m = o.data, o.matrix_world
            thin = self._thin(o)
            seen = {}
            for p, leaf in zip(me.polygons, thin):
                if leaf:
                    for i in p.vertices:
                        seen[i] = None
            for i in seen:
                if self.name == "critters":     # a wing: the air says how bright it is where it flies
                    seen[i] = (1.0, 1.0)
                    continue
                q = m @ me.vertices[i].co
                clear = sum(w for d, w in zip(dirs, weight) if hit(q + d * 0.012, d, 14)[0] is None)
                lit = sum(1 for d in near if hit(q + d * 0.03, d, 60)[0] is None)
                seen[i] = (0.25 + 0.75 * clear / whole, lit / len(near))
            col = me.color_attributes["Tint"].data
            for p, leaf in zip(me.polygons, thin):
                if leaf:
                    for li, i in zip(p.loop_indices, p.vertices):
                        a, b = seen[i]
                        c = col[li].color
                        col[li].color = (math.sqrt(c[0] * a), math.sqrt(c[1] * a), math.sqrt(c[2] * a), b)
            n += len(seen)
        print(f"[{self.name}] light on {n} corners of leaves in {time.time() - t:.0f}s")

    # ------------------------------------------------------ the others

    def keep(self):
        """Puts what was built in build/<name>.blend, for whole.py and --with."""
        os.makedirs(BUILD, exist_ok=True)
        for o in self.objects:
            o["module"] = self.name
        bpy.context.scene["anchors"] = json.dumps(self.anchors)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(BUILD, f"{self.name}.blend"), compress=False, copy=True)

    def company(self, names):
        """The others, as they were last kept, round this one while it is baked:
        the front walls open, and the front steps folded away. Not itself: it
        would lie in its own twin, and the light would start inside it."""
        self.others = []
        names = [n for n in names if n != self.name]
        gone = [n for n in names if not os.path.exists(os.path.join(BUILD, f"{n}.blend"))]
        if gone:
            sys.exit(f"[{self.name}] it cannot stand beside {', '.join(gone)}: not in build/, run modules/<name>.py --keep first")
        for n in names:
            f = os.path.join(BUILD, f"{n}.blend")
            with bpy.data.libraries.load(f) as (src, dst):
                dst.objects = list(src.objects)
            for o in dst.objects:
                if o is not None and o.type == "MESH" and o.name.split(".")[0] != "porch":
                    bpy.context.scene.collection.objects.link(o)
                    o.select_set(False)
                    if n == "leaves":
                        swing_open(o)
                    self.others.append(o)

    def bake(self, draft=False, groups=None):
        t0 = time.time()
        if not self._light_uvs():
            return
        print(f"[{self.name}] light uvs in {time.time() - t0:.0f}s")
        have = {L["group"] for L in self.lights}
        plan = [("lamp", self.res, 40), ("aux", self.res // 2, 48), ("sky", self.res // 2, 48), ("key", self.res // 2, 32)]
        self.maps = {}
        obs = [o for o in self.objects if o["baked"]]
        for group, res, spp in plan:
            if group in ("lamp", "aux") and group not in have:
                continue
            if groups and group not in groups:
                continue
            if draft:
                res, spp = res // 2, max(8, spp // 4)
            self._cycles(spp)
            self._show((group,))
            img = bpy.data.images.new("bake_" + group, res, res, alpha=True, float_buffer=True)
            img.colorspace_settings.name = "Non-Color"
            nodes = []
            for m in self.mat_objs.values():
                n = m.node_tree.nodes.new("ShaderNodeTexImage")
                n.image = img
                m.node_tree.nodes.active = n
                nodes.append((m, n))
            b = bpy.context.scene.render.bake
            b.use_pass_direct = b.use_pass_indirect = True
            b.use_pass_color = False
            b.margin = 0      # Blender paints the margin of one part over the pieces of the next: _spread lays one for all
            t = time.time()

            def shoot(some, without):
                """The light on some of them, as one: for every piece that is baked
                the whole scene is set up again, with the garden round the house."""
                one = as_one(some)
                for o in (*some, *without):
                    o.hide_render = True
                bpy.ops.object.select_all(action="DESELECT")
                one.select_set(True)
                bpy.context.view_layer.objects.active = one
                bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, uv_layer="Light")
                px = np.empty(res * res * 4, np.float32)
                img.pixels.foreach_get(px)
                bpy.data.meshes.remove(one.data)
                for o in (*some, *without):
                    o.hide_render = False
                return px.reshape(res, res, 4)[::-1].copy()      # alpha: the dots that are really theirs

            # those that stay together, those that go away, and whoever some lamp spares
            goes, sets = [o for o in obs if o["moves"]], {}
            for o in obs:
                dark = tuple(L["ob"] for L in self.lights if o.name in L["spares"] and L["group"] == group)
                sets.setdefault((o["moves"], dark), []).append(o)
            a = np.zeros((res, res, 4), np.float32)
            for (moves, dark), some in sets.items():
                got = shoot(some, dark if moves else (*dark, *goes))
                a = np.where(got[..., 3:] > 0, got, a)
            a = denoise(np.nan_to_num(np.clip(self._spread(a, 3 if draft else 6), 0, 1e3)))
            self._save_map(group, a)
            print(f"[{self.name}] {group} {res} @{spp} in {time.time() - t:.0f}s, peak {self.maps[group]:.2f}")
            for m, n in nodes:
                m.node_tree.nodes.remove(n)
            bpy.data.images.remove(img)

    def _spread(self, a, dots):
        """The margin round the pieces of the light map, laid for all parts at
        once, so that nobody's light ends up on somebody else."""
        have = a[..., 3] > 0
        light = a[..., :3] * have[..., None]
        for _ in range(dots):
            n, sum_ = np.zeros(have.shape, np.float32), np.zeros_like(light)
            for by, ax in ((1, 0), (-1, 0), (1, 1), (-1, 1)):
                k = np.roll(have, by, ax)
                n += k
                sum_ += np.roll(light, by, ax) * k[..., None]
            new = ~have & (n > 0)
            light[new] = sum_[new] / n[new][:, None]
            have = have | new
        return light

    def _save_map(self, group, a):
        from PIL import Image

        lit = a[a.max(axis=2) > 1e-5]
        peak = float(np.percentile(lit, 99.6)) * 1.1 if len(lit) else 1.0
        self.maps[group] = round(peak, 4)
        v = np.clip(a / peak, 0, 1)
        e = np.where(v <= 0.0031308, v * 12.92, 1.055 * np.power(np.maximum(v, 1e-8), 1 / 2.4) - 0.055)
        # a hair of noise so dark walls do not band
        e = e * 255 + np.random.default_rng(1).uniform(-0.5, 0.5, e.shape[:2])[..., None] * 0.9
        q = (np.clip(e, 0, 255) + 0.5).astype(np.uint8)
        im = Image.fromarray(q, "RGB") if group == "lamp" else Image.fromarray(q.mean(axis=2).astype(np.uint8), "L").convert("RGB")
        im.save(self._waiting(f"{self.name}_{group}.webp"), quality=90, method=6)
        s = im.resize((im.width // 2, im.height // 2), Image.LANCZOS)
        s.save(self._waiting(f"{self.name}_{group}.s.webp"), quality=86, method=6)

    def _waiting(self, file):
        """A room is delivered whole, by export(): new light on the old model
        is a room in pieces, and a bake takes minutes."""
        if not getattr(self, "_shed", None):
            self._shed = tempfile.mkdtemp(prefix=f"house_{self.name}_")
        return os.path.join(self._shed, file)

    # ------------------------------------------------------ export

    def export(self):
        os.makedirs(PUBLIC, exist_ok=True)
        os.makedirs(DATA, exist_ok=True)
        raw = self._waiting(f"{self.name}.raw.glb")
        bpy.ops.object.select_all(action="DESELECT")
        for o in self.objects:
            o.select_set(True)
            o.data.color_attributes.active_color = o.data.color_attributes["Tint"]
            o.data.uv_layers.active = o.data.uv_layers["UVMap"]
        opts = dict(filepath=raw, export_format="GLB", use_selection=True, export_yup=True, export_apply=False,
                    export_texcoords=True, export_normals=True, export_tangents=False, export_materials="EXPORT",
                    export_image_format="NONE", export_animations=False, export_extras=True, export_cameras=False, export_lights=False)
        props = bpy.ops.export_scene.gltf.get_rna_type().properties.keys()
        if "export_vertex_color" in props:
            opts["export_vertex_color"] = "ACTIVE"
        if "export_all_vertex_colors" in props:
            opts["export_all_vertex_colors"] = False
        if "export_active_vertex_color_when_no_material" in props:
            opts["export_active_vertex_color_when_no_material"] = True
        bpy.ops.export_scene.gltf(**{k: v for k, v in opts.items() if k in props})
        js = os.path.join(DATA, f"{self.name}.json")
        old = json.load(open(js)) if os.path.exists(js) else {}
        maps = {**(old.get("maps", {})), **getattr(self, "maps", {})}
        mats = {}
        for n in sorted(self.used):
            s = self.specs[n]
            mats[n] = {k: v for k, v in dict(
                c=s.get("c"), n=s.get("n"), color=[round(c, 4) for c in srgb(s.get("color", "#ffffff"))],
                rough=s.get("rough", 1.0), metal=s.get("metal"), emit=[round(c, 4) for c in srgb(s["emit"])] if s.get("emit") else None,
                gain=s.get("gain"), wake=s.get("wake"), kind=s.get("kind")).items() if v is not None}
        data = dict(name=self.name, maps=maps, anchors=self.anchors,
                    parts={p.name: dict(baked=p.baked, at=[round(c, 4) for c in p.origin]) for p in self.parts.values() if p.faces},
                    materials=mats)
        r = subprocess.run(["node", os.path.join(HERE, "pack.mjs"), raw, self._waiting(f"{self.name}.glb")], capture_output=True, text=True)
        print(r.stdout.strip() or r.stderr[-1500:])
        if r.returncode:
            sys.exit(f"[{self.name}] was not packed; what was baked is in {self._shed}")
        os.remove(raw)
        for f in os.listdir(self._shed):
            shutil.move(os.path.join(self._shed, f), os.path.join(PUBLIC, f))
        os.rmdir(self._shed)
        self._shed = None
        with open(js, "w") as f:
            json.dump(data, f, indent=1)

    def finish(self):
        a = sys.argv[1:]

        def opt(n, d=None):
            return a[a.index(n) + 1] if n in a else d

        vec = lambda s: tuple(float(c) for c in s.split(","))
        self.build()
        if "--keep" in a:
            return self.keep()
        if "--with" in a:
            self.company(opt("--with").split(","))
        if "--preview" in a:
            self.preview(opt("--preview"), cam=vec(opt("--cam", "0,4.5,15")), look=vec(opt("--look", "0,4.5,0")),
                         fov=float(opt("--fov", "30")), spp=int(opt("--spp", "24")),
                         size=tuple(int(c) for c in opt("--size", "960x600").split("x")))
            return
        if "--no-bake" in a:
            self._light_uvs()
        else:
            self.bake(draft="--draft" in a, groups=opt("--groups", "").split(",") if "--groups" in a else None)
        self.leaf_light()
        self.export()


def as_one(objects):
    """A copy of these in one piece. What they were made of stays as it was."""
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        twin = o.copy()
        twin.data = o.data.copy()
        bpy.context.scene.collection.objects.link(twin)
        twin.select_set(True)
        bpy.context.view_layer.objects.active = twin
    if len(objects) > 1:
        bpy.ops.object.join()
    return bpy.context.view_layer.objects.active


def triangles(objects):
    """All the corners of these, all their triangles, and how much light each lets through."""
    V, T, thin, n = [], [], [], 0
    for o in objects:
        me = o.data
        me.calc_loop_triangles()
        v = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", v)
        m = np.array(o.matrix_world)
        V.append(v.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3])
        k = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.loop_triangles.foreach_get("vertices", k)
        T.append(k.reshape(-1, 3) + n)
        mat = np.empty(len(me.loop_triangles), np.int32)
        me.loop_triangles.foreach_get("material_index", mat)
        clear = {"leaf": 0.55, "petal": 0.6, "glass": 0.9}
        let = np.array([clear.get((s.name if s else "").split(".")[0].split("_")[0], 0.0) for s in me.materials] or [0.0])
        thin.append(let[np.clip(mat, 0, len(let) - 1)])
        n += len(me.vertices)
    return np.concatenate(V), np.concatenate(T), np.concatenate(thin)


def swing_open(o):
    """A front wall is modelled shut. This is how the page has it."""
    o.rotation_mode = "XYZ"
    o.rotation_euler = (0, 0, math.radians(-132 if "_l" in o.name.split(".")[0] else 138))


# ---------------------------------------------------------------- denoise

_oidn = None


def denoise(rgb):
    """Intel Open Image Denoise, the copy that ships inside bpy."""
    global _oidn
    try:
        if _oidn is None:
            here = [d for d in sys.path if d.endswith("site-packages")] + [os.path.dirname(os.path.dirname(bpy.__file__))]
            lib = [f for d in here for f in glob.glob(os.path.join(d, "bpy", "lib", "libOpenImageDenoise.so*"))][0]
            _oidn = ctypes.CDLL(lib)
            for f in ("oidnNewDevice", "oidnNewFilter"):
                getattr(_oidn, f).restype = ctypes.c_void_p
        o = _oidn
        h, w, _ = rgb.shape
        src = np.ascontiguousarray(rgb, np.float32)
        dst = np.empty_like(src)
        dev = ctypes.c_void_p(o.oidnNewDevice(1))
        o.oidnCommitDevice(dev)
        for kind in (b"RT",):  # bpy's build leaves the RTLightmap weights out
            flt = ctypes.c_void_p(o.oidnNewFilter(dev, kind))
            for name, arr in ((b"color", src), (b"output", dst)):
                o.oidnSetSharedFilterImage(flt, name, arr.ctypes.data_as(ctypes.c_void_p), 3, ctypes.c_size_t(w), ctypes.c_size_t(h),
                                           ctypes.c_size_t(0), ctypes.c_size_t(0), ctypes.c_size_t(0))
            if kind == b"RT":
                o.oidnSetFilterBool(flt, b"hdr", True)
            o.oidnCommitFilter(flt)
            o.oidnExecuteFilter(flt)
            msg = ctypes.c_char_p()
            err = o.oidnGetDeviceError(dev, ctypes.byref(msg))
            o.oidnReleaseFilter(flt)
            if err == 0:
                break
            print("denoise:", kind, msg.value)
        o.oidnReleaseDevice(dev)
        return np.clip(dst, 0, None) if err == 0 else rgb
    except Exception as e:  # noqa: BLE001
        print("denoise skipped:", e)
        return rgb
