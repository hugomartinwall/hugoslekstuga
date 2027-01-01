"""
Surferdude: what every district of the island is built with.

    from kit import *
    d = District("harbour")
    d.add(beam((0, 3, 0), (4, 3, 0), 0.2, 0.1, lin("#bf9a6c")), "timber", along=(1, 0, 0), solid=True)
    d.put("barrel", (2, 3, 1), yaw=0.4)
    d.lamp((3, 5, 0))
    d.look((12, 6, 14), (0, 3, 0), "/tmp/a.png")
    d.finish()

Everything is in the world's own place: metres, x east, y UP, z south, the
still sea at y = 0 (also inside bpy objects handed to `add`: nothing is
turned on the way). The ground is ground(x, z) from ground.py.

A piece of surface has a layer (a photographed or modelled material that
repeats, see LAYERS) and a tint that is multiplied into it. Where it is laid
on follows from its place in metres, so boards and stones are the same size
everywhere. `finish` works out how much sky each point sees and what the
lamps do to it at night, and writes OUT/<name>.raw (the look) and
OUT/<name>.json (what one can stand on, hold, run and do: lib/dyning/land/
format.ts). scripts/dyning/land-pack.ts makes the game's files of them.

Needs, besides Blender as a module: numpy, scipy and embreex (pip install).
"""
import json
import math
import os
import sys

import bpy  # first: mathutils only exists once Blender does
import numpy as np

from ground import CELL, KEPT, SIZE as WORLD_SIZE, ground, slope  # noqa: F401
from places import (Geo, Hand, Piece, RX, RY, RZ, ball, beam, box_profile, fbm, frames, hemisphere, join, lathe, lin, mix, pole, rope, rot, sag,  # noqa: F401
                    shade, sheet, smooth, sweep, tube_profile, unit, vnoise)

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
OUT = os.environ.get("DYNING_BUILT") or os.path.join(os.path.dirname(KEPT.rstrip("/")), "dyning-built")
TAU = 2 * math.pi

# ----------------------------------------------------------------------
# The surfaces. The place in this list is the number in the files, so only ever add to its end.
# name: metres one repeat covers (12 has to be a whole number of them), what it is underfoot, and what colour it is by itself:
# a tint is multiplied into that. "white" ones are made to be coloured.
# ----------------------------------------------------------------------
LAYERS = {
    "plaster": (2.4, "plaster", "white: limewash, trowelled, hairline cracks"),
    "plaster_worn": (3.0, "plaster", "white limewash come off in places, brick and stone under it"),
    "stone_wall": (2.0, "stone", "rubble wall, warm grey-brown, mortared"),
    "cobble": (2.0, "stone", "street cobbles, worn round, sand between"),
    "flag": (3.0, "stone", "large paving slabs, warm light grey"),
    "concrete": (3.0, "stone", "cast concrete, board marks, stains"),
    "planks": (2.0, "wood", "weathered brown boards; the boards run along v"),
    "painted": (2.0, "wood", "white painted boards, chipped; the boards run along v"),
    "timber": (1.5, "wood", "one piece of sawn wood, light brown, grain along v"),
    "thatch": (2.0, "leaf", "palm straw, straws along v"),
    "rooftile": (2.0, "tile", "clay pantiles, terracotta, courses along u, water runs along v"),
    "tin": (2.0, "metal", "corrugated iron, white-grey with rust; the waves run along v"),
    "metal": (1.5, "metal", "white: painted steel, chipped at random, a little rust"),
    "cloth": (1.0, "cloth", "white: canvas weave"),
    "rope": (0.5, "cloth", "laid rope, light tan, strands along v"),
    "rock": (4.0, "stone", "the island's basalt close up, warm dark grey"),
    "moss": (3.0, "stone", "old stone with moss"),
    "sand": (3.0, "sand", "pale warm sand, wind ripples and shells"),
    "grass": (3.0, "earth", "short meadow from above"),
    "forest": (3.0, "earth", "leaf litter, roots"),
    "road": (4.0, "stone", "old asphalt, patched, sand at its edge"),
    "azulejo": (1.2, "tile", "glazed tiles, six by six, blue on white"),
    "bark": (1.5, "wood", "trunk, brown, furrows along v"),
    "brick": (2.0, "stone", "red-brown bricks"),
    "floor": (2.0, "wood", "varnished floor boards, honey, along v"),
}
LAYER = {k: i for i, k in enumerate(LAYERS)}
# Lighter than its picture, which no tint can make it: 128 on top of the surface's number, and the page takes it this many times as light (DRESSED in lib/dyning/land/mesh.ts).
LIGHTER = {"hewn": ("rock", 2.15)}   # dressed stone: a tint of #b8ab98 comes out as the old grey of a bridge
LAYER.update({k: 128 + LAYER[of] for k, (of, _) in LIGHTER.items()})
FABRICS = ["stone", "wood", "metal", "sand", "earth", "cloth", "leaf", "tile", "plaster", "glass"]
SMOOTH, HOLDS, BOUNCE, THROUGH = 16, 32, 64, 128  # added to a face's fabric: see land/format.ts
MATS = ["land", "cut", "glass"]  # plain surfaces; cut out of the leaf-and-sign picture (uv into it, see CUT); panes

# What is in the picture that thin things are cut out of (cutouts.py draws it): its place in it (u0, v0, u1, v1; v upwards) and how big it is, m.
# CUT begins: written by cutouts.py
CUT = {
    "bougain_a": (0.2561, 0.43188, 0.43921, 0.61499, 1.4, 1.4),
    "bougain_b": (0.10767, 0.68579, 0.29077, 0.8689, 1.4, 1.4),
    "bougain_c": (0.71606, 0.49146, 0.89917, 0.67456, 1.4, 1.4),
    "leaves_a": (0.64478, 0.1311, 0.8103, 0.29663, 1.2, 1.2),
    "leaves_b": (0.29419, 0.61841, 0.45972, 0.78394, 1.2, 1.2),
    "creeper": (0.6106, 0.68579, 0.75171, 0.91187, 1.0, 1.6),
    "moss_hang": (0.90259, 0.51099, 0.98413, 0.67456, 0.6, 1.2),
    "fern": (0.82056, 0.35181, 0.99097, 0.48804, 1.0, 0.8),
    "palm_leaf": (0.00317, 0.67798, 0.10425, 0.99683, 0.9, 2.83),
    "big_leaf": (0.86353, 0.76294, 0.94897, 0.99683, 0.55, 1.5),
    "grass_a": (0.51685, 0.08618, 0.64136, 0.17944, 0.7, 0.525),
    "grass_b": (0.00317, 0.00317, 0.12769, 0.11206, 0.7, 0.61),
    "flowers_a": (0.76489, 0.01099, 0.88159, 0.12769, 0.6, 0.6),
    "flowers_b": (0.64478, 0.01099, 0.76147, 0.12769, 0.6, 0.6),
    "net": (0.14282, 0.09204, 0.31421, 0.26343, 2.0, 2.0),
    "net_fish": (0.00317, 0.11548, 0.1394, 0.25171, 1.0, 1.0),
    "chain_link": (0.56274, 0.30005, 0.69897, 0.43628, 1.0, 1.0),
    "lanterns": (0.29419, 0.78735, 0.6062, 0.8689, 2.4, 0.63),
    "bunting": (0.44263, 0.4397, 0.81714, 0.48804, 3.2, 0.417),
    "sign_bradgarden": (0.10767, 0.87231, 0.60718, 0.99683, 3.6, 0.9),
    "sign_glass": (0.44263, 0.52759, 0.66089, 0.60913, 1.6, 0.6),
    "sign_fisk": (0.12524, 0.26685, 0.32007, 0.34839, 1.43, 0.6),
    "sign_bageri": (0.6106, 0.91528, 0.86011, 0.99683, 1.83, 0.6),
    "sign_tvatt": (0.75513, 0.67798, 0.97339, 0.75952, 1.6, 0.6),
    "sign_hotell": (0.1311, 0.01489, 0.51343, 0.08862, 3.1, 0.6),
    "sign_radio": (0.24731, 0.35376, 0.55933, 0.42847, 2.5, 0.6),
    "sign_oppet": (0.75513, 0.85571, 0.84839, 0.91187, 0.5, 0.302),
    "sign_stangt": (0.75513, 0.79614, 0.84839, 0.85229, 0.5, 0.302),
    "sign_hyr": (0.00317, 0.59692, 0.25269, 0.67456, 1.6, 0.5),
    "sign_lugn": (0.46313, 0.61255, 0.71265, 0.68237, 1.6, 0.45),
    "street_storgatan": (0.12524, 0.55493, 0.24976, 0.59351, 0.72, 0.225),
    "street_trappgrand": (0.81372, 0.13892, 0.93823, 0.17749, 0.72, 0.225),
    "street_klockgatan": (0.51685, 0.04419, 0.64136, 0.08276, 0.72, 0.225),
    "street_skolgatan": (0.46313, 0.74536, 0.58765, 0.78394, 0.72, 0.225),
    "street_kajen": (0.46313, 0.70337, 0.58765, 0.74194, 0.72, 0.225),
    "sign_krukor": (0.24048, -0.05737, 0.4353, 0.00757, 1.5, 0.5),
    "sign_skradd": (0.00317, -0.06128, 0.23706, -0.00024, 1.9, 0.5),
    "sign_skola": (0.55298, -0.1394, 0.71655, -0.09302, 1.4, 0.4),
    "sign_badet": (0.55298, -0.2439, 0.75562, -0.14282, 1.6, 0.8),
    "sign_hopp": (0.4563, -0.0896, 0.59253, -0.0354, 1.0, 0.4),
    "sign_ring": (0.70239, 0.38794, 0.79956, 0.43628, 0.6, 0.3),
    "mural_sill": (0.00317, -0.20483, 0.26636, -0.0647, 3.0, 1.6),
    "lemon_a": (0.42505, -0.23218, 0.54956, -0.10767, 0.9, 0.9),
    "sign_tradtopp": (0.43872, -0.03198, 0.63354, 0.01147, 1.6, 0.36),
    "sign_akvedukt": (0.26978, -0.10425, 0.45288, -0.06079, 1.5, 0.36),
    "sign_duschen": (0.59595, -0.07886, 0.74194, -0.0354, 1.2, 0.36),
    "sign_kok": (0.26978, -0.23071, 0.40894, -0.16772, 1.1, 0.5),
    "sign_bibliotek": (0.74536, -0.04907, 0.89722, 0.00757, 1.2, 0.45),
    "sign_entaget": (0.88501, 0.09497, 0.9939, 0.1355, 0.8, 0.3),
    "sign_djup": (0.71997, -0.13647, 0.86987, -0.08228, 1.1, 0.4),
    "sign_verkstad": (0.26978, -0.16431, 0.42163, -0.10767, 1.2, 0.45),
    "poster_mormor": (0.00317, 0.42603, 0.12183, 0.59351, 0.5, 0.705),
    "poster_sill": (0.31763, 0.09595, 0.43628, 0.26343, 0.5, 0.705),
    "poster_dans": (0.81372, 0.18091, 0.93237, 0.34839, 0.5, 0.705),
    "poster_radio": (0.12524, 0.38403, 0.2439, 0.55151, 0.5, 0.705),
    "poster_glass": (0.00317, 0.25513, 0.12183, 0.42261, 0.5, 0.705),
    "poster_katt": (0.4397, 0.18286, 0.55835, 0.35034, 0.5, 0.705),
}
# CUT ends


def colour(c):
    return lin(c) if isinstance(c, str) else np.asarray(c, float)


def split_axis(p, t, n_face, axis):
    """Points that are looked at from two sides (say a rounded edge) get one copy for each: (points' old numbers, triangles, side of each point)."""
    key = t * 3 + axis[:, None]
    u, inv = np.unique(key.ravel(), return_inverse=True)
    return u // 3, inv.reshape(-1, 3), u % 3


def from_object(ob):
    """What a bpy object looks like with its modifiers, as a Geo (its axes are taken as they are: y up)."""
    deps = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(deps)
    me = ev.to_mesh()
    me.calc_loop_triangles()
    M = np.array(ob.matrix_world)
    v = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", v); v = v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    tl = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get("loops", tl)
    lv = np.empty(len(me.loops), int); me.loops.foreach_get("vertex_index", lv)
    cn = np.empty(len(me.loops) * 3); me.corner_normals.foreach_get("vector", cn)
    cn = unit(cn.reshape(-1, 3) @ np.linalg.inv(M[:3, :3]))
    key = np.concatenate([lv[tl][:, None], np.round(cn[tl] * 64)], 1)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    ev.to_mesh_clear()
    return Geo(v[lv[tl[first]]], inv.reshape(-1, 3), cn[tl[first]], (1, 1, 1))


def slab(x0, x1, y0, y1, z0, z1, col=(1, 1, 1), ch=0.0):
    """A block between those planes, its edges taken off by `ch`."""
    if ch > 0:
        return beam(((x0 + x1) / 2, (y0 + y1) / 2, z0), ((x0 + x1) / 2, (y0 + y1) / 2, z1), x1 - x0, y1 - y0, col, ch=ch)
    p, t, n = [], [], []
    for a in range(3):
        for s in (0, 1):
            b, c = (a + 1) % 3, (a + 2) % 3
            lo, hi = np.array([x0, y0, z0], float), np.array([x1, y1, z1], float)
            q = np.empty((4, 3)); q[:, a] = hi[a] if s else lo[a]
            q[:, b] = [lo[b], hi[b], hi[b], lo[b]]; q[:, c] = [lo[c], lo[c], hi[c], hi[c]]
            k = len(p) * 4; p.append(q); t += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
            m = np.zeros(3); m[a] = 1 if s else -1; n.append(np.tile(m, (4, 1)))
    return Geo(np.concatenate(p), t, np.concatenate(n), col)


def quad(a, b, c, d, col=(1, 1, 1)):
    """Four corners in order, against the clock as seen from its front."""
    p = np.array([a, b, c, d], float)
    return Geo(p, [(0, 1, 2), (0, 2, 3)], unit(np.cross(p[1] - p[0], p[3] - p[0])), col)


def prism(outline, y0, y1, col=(1, 1, 1), holes=()):
    """A flat shape (x, z points, either way round) with some height to it: floors, terraces, steps. Holes are shapes in it."""
    from mathutils.geometry import tessellate_polygon
    loops = [np.asarray(outline, float)] + [np.asarray(h, float) for h in holes]
    out = []
    flat = np.concatenate(loops)
    tri = np.array(tessellate_polygon([[(q[0], q[1], 0) for q in L] for L in loops]), int).reshape(-1, 3)
    for y, up in ((y1, 1.0), (y0, -1.0)):
        out.append(Geo(np.stack([flat[:, 0], np.full(len(flat), y), flat[:, 1]], 1), tri, (0, up, 0), col))
    for h, L in enumerate(loops):
        area = np.sum(L[:, 0] * np.roll(L[:, 1], -1) - np.roll(L[:, 0], -1) * L[:, 1])
        turn = (1 if area > 0 else -1) * (-1 if h else 1)
        for i in range(len(L)):
            a, b = L[i], L[(i + 1) % len(L)]
            n = np.array([(b[1] - a[1]) * turn, 0, -(b[0] - a[0]) * turn])
            if np.linalg.norm(n) < 1e-9:
                continue
            out.append(Geo([(a[0], y0, a[1]), (b[0], y0, b[1]), (b[0], y1, b[1]), (a[0], y1, a[1])], [(0, 1, 2), (0, 2, 3)], n, col))
    return join(out)


def grid_split(p, t, attrs, longest):
    """Cut edges longer than `longest` in halves until there are none. Neighbours that share points stay joined."""
    for _ in range(9):
        e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
        s = np.sort(e, 1)
        long = np.linalg.norm(p[s[:, 0]] - p[s[:, 1]], axis=1) > longest
        if not long.any():
            break
        key = s[:, 0].astype(np.int64) * (len(p) + 1) + s[:, 1]
        u, inv = np.unique(key[long], return_inverse=True)
        a, b = u // (len(p) + 1), u % (len(p) + 1)
        new = np.full(len(e), -1); new[long] = len(p) + inv
        p = np.concatenate([p, (p[a] + p[b]) / 2])
        attrs = [np.concatenate([q, (q[a] + q[b]) / 2]) for q in attrs]
        k = len(t); m = new.reshape(3, k).T
        n_new = (m >= 0).sum(1); out = [t[n_new == 0]]
        one = n_new == 1
        if one.any():
            T, M = t[one], m[one]; w = np.argmax(M >= 0, 1); r = np.arange(len(T))
            A, B, C, D = T[r, w], T[r, (w + 1) % 3], T[r, (w + 2) % 3], M[r, w]
            out += [np.stack([A, D, C], 1), np.stack([D, B, C], 1)]
        two = n_new == 2
        if two.any():
            T, M = t[two], m[two]; w = np.argmin(M >= 0, 1); r = np.arange(len(T))   # w: the edge that stays whole
            A, B, C = T[r, w], T[r, (w + 1) % 3], T[r, (w + 2) % 3]; D, E = M[r, (w + 1) % 3], M[r, (w + 2) % 3]
            out += [np.stack([A, B, D], 1), np.stack([A, D, E], 1), np.stack([D, C, E], 1)]
        three = n_new == 3
        if three.any():
            T, M = t[three], m[three]
            out += [np.stack([T[:, 0], M[:, 0], M[:, 2]], 1), np.stack([M[:, 0], T[:, 1], M[:, 1]], 1), np.stack([M[:, 2], M[:, 1], T[:, 2]], 1), M]
        t = np.concatenate(out)
    return p, t, attrs


class Rays:
    """Everything that stands in the light's way."""

    def __init__(self, p, t):
        from embreex import rtcore_scene
        from embreex.mesh_construction import TriangleMesh
        self.p = np.ascontiguousarray(p, np.float32); self.t = np.ascontiguousarray(t, np.int32)
        self.s = rtcore_scene.EmbreeScene(); TriangleMesh(self.s, self.p, self.t)

    def hit(self, o, d):
        return self.s.run(np.ascontiguousarray(o, np.float32), np.ascontiguousarray(d, np.float32), query="INTERSECT")

    def far(self, o, d):
        return self.s.run(np.ascontiguousarray(o, np.float32), np.ascontiguousarray(d, np.float32), query="DISTANCE")

    def blocked(self, o, d, dist):
        return self.s.run(np.ascontiguousarray(o, np.float32), np.ascontiguousarray(d, np.float32), query="OCCLUDED", dists=np.ascontiguousarray(dist, np.float32)) >= 0


def basis(n):
    ref = np.where(np.abs(n[:, 1:2]) < 0.9, [[0.0, 1, 0]], [[1.0, 0, 0]])
    a = unit(np.cross(ref, n))
    return a, np.cross(n, a)


class District:
    def __init__(self, name, seed=1):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.name = name; self.hand = Hand(seed)
        self.parts = []     # what is seen
        self.hard = []      # (points, triangles, fabric number)
        self.props = []     # (name, place, yaw, scale, tint)
        self.lines = []; self.routes = []; self.spots = []; self.walks = []; self.lamps = []; self.names = []
        self.only = None    # set by props.py: this file holds loose things by name, not a place
        self.inward = 0.0   # how far in from its corners a face looks for the light, metres: see _look_from
        self.glare = 0.0   # the most the lamps may do to anything (8 is what the file holds), 0 as it comes: see _tame

    # ------------------------------------------------------------------ what is seen
    def add(self, what, layer, tint=None, *, along=None, uv="box", solid=False, fabric=None, hold=0, small=None, gloss=0.0, glow=0.0, sway=None, both=False, longest=1.6, mat="land", cast=True, group=0):
        """
        what:   a Geo, a Piece, a list of them, or a bpy object.
        layer:  a name from LAYERS, or from LIGHTER.
        tint:   '#c9a562' or linear rgb; without it the colours the Geo already has.
        along:  which way the surface's grain runs (boards, straw, water off a roof), in the world.
        uv:     "box": laid on from the side it faces most. "own": the Geo's uv, in metres (for `cut`: a place in the picture, 0..1).
        solid:  True: he can stand on it and bump into it, just as it is. "box": a block round it is enough. "hull": its hull is.
        fabric: what it is underfoot if not what its layer is; hold: SMOOTH, HOLDS, BOUNCE or THROUGH.
        small:  True: not there from far away. Without it, things less than 1.2 m across are.
        gloss:  0 as the surface is, 1 wet or varnished. glow: 0..1, lit from inside after dark.
        sway:   0..1 how far the wind takes it, one number or one a point.
        both:   seen from both sides (cloth, leaves): light comes through it.
        """
        if isinstance(what, bpy.types.Object):
            what = from_object(what)
        for g in (what.g if isinstance(what, Piece) else what if isinstance(what, (list, tuple)) else [what]):
            if g is None:
                continue
            if isinstance(g, (Piece, list, tuple)):
                self.add(g, layer, tint, along=along, uv=uv, solid=solid, fabric=fabric, hold=hold, small=small, gloss=gloss, glow=glow, sway=sway, both=both, longest=longest, mat=mat, cast=cast, group=group)
                continue
            if not len(g.t):
                continue
            p, t = g.p, g.t; e = np.ptp(p, axis=0); lay = LAYER[layer]
            if solid:
                self.solid(g, fabric or LAYERS[LIGHTER.get(layer, (layer,))[0]][1], hold, solid)
            c = g.c if tint is None else np.broadcast_to(colour(tint), (len(p), 3))
            w = np.zeros(len(p)) if sway is None else np.broadcast_to(np.asarray(sway, float), (len(p),))
            if isinstance(uv, str) and uv == "own":
                q = [g.n, c, w[:, None], g.uv]; P, T = p, t
            else:
                F = np.eye(3)
                if along is not None:
                    y = unit(np.asarray(along, float)); x = np.array([0.0, 1, 0]) if abs(y[1]) < 0.9 else np.array([1.0, 0, 0]); z = unit(np.cross(x, y)); F = np.stack([np.cross(y, z), y, z])
                L = p @ F.T; fn = np.cross(L[t[:, 1]] - L[t[:, 0]], L[t[:, 2]] - L[t[:, 0]])
                ax = np.argmax(np.abs(fn) * (1.0, 1.02, 1.01), 1)
                old, T, side = split_axis(p, t, fn, ax); P = p[old]; l = L[old]
                # facing x: across is z, up is y. Facing y: x and z. Facing z: x and y.
                UV = np.where((side == 0)[:, None], l[:, [2, 1]], np.where((side == 1)[:, None], l[:, [0, 2]], l[:, [0, 1]]))
                q = [g.n[old], c[old], w[old][:, None], UV]
            P, T, q = grid_split(P, T, q, longest)
            self.parts.append(dict(p=P, t=T, n=unit(q[0]), c=np.clip(q[1], 0, 1), w=q[2][:, 0], uv=q[3], layer=lay, gloss=gloss, glow=glow, both=both, mat=MATS.index(mat),
                                   small=bool(np.linalg.norm(e) < 1.2) if small is None else small, cast=cast, group=group))
        return self

    def put(self, prop, at, yaw=0.0, scale=1.0, tint=None):
        """One of the loose things in props.py, standing there."""
        self.props.append((prop, [float(v) for v in at], float(yaw), float(scale), None if tint is None else [float(v) for v in colour(tint)]))
        return self

    def cut(self, name, at, yaw=0.0, *, scale=1.0, tint=(1, 1, 1), pin="middle", lean=0.0, turn=0.0, bow=0.0, sway=None, wide=None, high=None, glow=0.0, both=True, cells=None, cast=True):
        """
        Something out of the cut-out picture (see CUT): a sign, a poster, a spray of bougainvillea, a net.
        at:    where it is held: pin "middle", or the middle of its "foot" (what grows), its "top" (what hangs), or its "left" edge.
        yaw:   the way its front looks (0 south, grows towards the east). lean: its top goes back that far, radians. turn: in its own plane, against the clock.
        wide, high: m, instead of its own size times scale (a net fitted into a frame). bow: how far its middle comes forward, m.
        tint:  is multiplied into it: leaves_a, leaves_b and net_fish are nearly white for that. glow: 0..1 after dark (lanterns 1).
        sway:  how far the wind takes the loose end, 0..1; what grows or hangs has some by itself, signs have none.
        A sign or poster wants to stand 1 to 2 cm off its wall. Nothing here is solid: put a `block` or a `line` where one can hold on.
        """
        u0, v0, u1, v1, w, h = CUT[name]; w = wide or w * scale; h = high or h * scale; still = name.startswith(("sign", "street", "poster", "chain")); nx, ny = cells or ((2, 2) if still and not bow else (5, 5))
        if sway is None:
            sway = 0.0 if still else {"net": 0.12, "net_fish": 0.2}.get(name, 0.35)
        s, t = np.meshgrid(np.linspace(0, 1, nx), np.linspace(0, 1, ny)); ox, oy = {"middle": (0.5, 0.5), "foot": (0.5, 0.0), "top": (0.5, 1.0), "left": (0.0, 0.5)}[pin]
        P = np.stack([(s - ox) * w, (t - oy) * h, bow * (1 - (2 * s - 1) ** 2) * (1 - (2 * t - 1) ** 2)], -1); loose = {"middle": np.hypot(s - 0.5, t - 0.5) * 1.4, "foot": t, "top": 1 - t, "left": s}[pin]
        g = sheet(P.transpose(1, 0, 2), (1, 1, 1), uv=np.stack([u0 + (u1 - u0) * s, v0 + (v1 - v0) * t], -1).transpose(1, 0, 2)); g.n = np.where((g.n[:, 2] < 0)[:, None], -g.n, g.n); g.wind_up()
        g.xf(RY(yaw) @ RX(-lean) @ RZ(turn), at); return self.add(g, "metal" if name.startswith(("street", "chain")) else "painted" if still else "cloth", tint, uv="own", mat="cut", both=both, small=True, sway=(np.clip(loose, 0, 1) ** 1.3 * sway).T.ravel(), longest=99.0, glow=glow, cast=cast)

    # ------------------------------------------------------------------ what it is to him
    def solid(self, g, fabric="stone", hold=0, how=True):
        p, t = np.asarray(g.p, float), np.asarray(g.t, int)
        if how == "box":
            b = slab(*np.stack([p.min(0), p.max(0)], 1).ravel()); p, t = b.p, b.t
        elif how == "hull":
            from scipy.spatial import ConvexHull
            h = ConvexHull(p, qhull_options="QJ"); t = h.simplices.copy()
            f = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]); bad = (f * h.equations[:, :3]).sum(1) < 0; t[bad] = t[bad][:, ::-1]
        self.hard.append((p, t, FABRICS.index(fabric) + hold))
        return self

    def block(self, x0, x1, y0, y1, z0, z1, fabric="stone", hold=0, yaw=0.0, about=None):
        """An unseen block: for what is too fine to bump into as it is. Turned by yaw about its middle, or about a point."""
        g = slab(x0, x1, y0, y1, z0, z1)
        if yaw:
            m = np.array([(x0 + x1) / 2, 0, (z0 + z1) / 2]) if about is None else np.array([about[0], 0, about[1]])
            g.at(*-m).xf(RY(yaw), m)
        return self.solid(g, fabric, hold)

    def line(self, kind, a, b, yaw=None):
        self.lines.append({"k": kind, "a": r3(a), "b": r3(b), **({} if yaw is None else {"yaw": round(float(yaw), 3)})}); return self

    def route(self, id, name, about, grade, start, gates, coins, line):
        """line: points (x, y, z) or (x, y, z, hint)."""
        self.routes.append(dict(id=id, name=name, about=about, grade=grade, start=[round(float(v), 3) for v in start], gates=[[round(float(v), 2) for v in g] for g in gates], coins=[r3(c) for c in coins],
                                line=[{"p": r3(q[:3]), **({"do": q[3]} if len(q) > 3 and q[3] else {})} for q in line])); return self

    def spot(self, id, kind, at, yaw=0.0, note=None):
        self.spots.append({"id": id, "k": kind, "p": r3(at), "yaw": round(float(yaw), 3), **({} if note is None else {"note": note})}); return self

    def walk(self, points):
        """Where people stroll: points on something one can stand on."""
        self.walks.append([r3(q) for q in points]); return self

    def lamp(self, at, col="#ffae5a", size=0.35, power=1.0):
        """Comes on at dusk. power 1 lights a doorway, 3 a small square. The page lights him and the sand by it: lib/dyning/render/lamps.ts has the same law as `lit`."""
        self.lamps.append({"p": r3(at), "colour": [round(float(v), 4) for v in colour(col)], "size": size, "power": power}); return self

    def named(self, id, name, x, z, r, line):
        self.names.append(dict(id=id, name=name, x=x, z=z, r=r, line=line)); return self

    # ------------------------------------------------------------------ light
    def gather(self):
        """All parts as one: points and triangles, and which part each belongs to."""
        ps = [q["p"] for q in self.parts]; off = np.cumsum([0] + [len(p) for p in ps])
        return dict(p=np.concatenate(ps), t=np.concatenate([q["t"] + o for q, o in zip(self.parts, off)]), n=np.concatenate([q["n"] for q in self.parts]), c=np.concatenate([q["c"] for q in self.parts]),
                    uv=np.concatenate([q["uv"] for q in self.parts]), w=np.concatenate([q["w"] for q in self.parts]), of=np.repeat(np.arange(len(ps)), [len(p) for p in ps]), tof=np.repeat(np.arange(len(ps)), [len(q["t"]) for q in self.parts]))

    def around(self, lo, hi, more=24.0, step=1.5):
        """The ground the district stands on, as triangles."""
        xs = np.arange(lo[0] - more, hi[0] + more + step, step); zs = np.arange(lo[2] - more, hi[2] + more + step, step)
        X, Z = np.meshgrid(xs, zs); P = np.stack([X, ground(X, Z), Z], -1).reshape(-1, 3); w = len(xs)
        i = np.arange(len(zs) - 1)[:, None] * w; j = np.arange(w - 1)[None]; a = (i + j).ravel()
        return P, np.concatenate([np.stack([a, a + w, a + w + 1], 1), np.stack([a, a + w + 1, a + 1], 1)]), (xs, zs)

    def light(self, p, n, both, scene, tris_light, rays=56, soft=5.0, reach=90.0):
        """For points looking along n: how much sky they see (0..1), and what the lamps give them (rgb), one bounce and all."""
        H = hemisphere(rays); k = len(p); sky = np.zeros(k); lamp = np.zeros((k, 3)); a, b = basis(n); hits = []
        o = p + n * 0.015
        for h in H:
            d = a * h[0] + b * h[1] + n * h[2]
            f = scene.far(o, d); near = np.clip(1 - f / soft, 0, 1) ** 1.3; open_ = np.where(f > reach, 1.0, 0.0)
            # a wall across the street still sends some light back: only what is near is truly dark
            sky += 0.62 * np.maximum(open_, 0.55 * np.clip(f / 30.0, 0, 1)) + 0.38 * (1 - near)
            if tris_light is not None:
                i = scene.hit(o, d); lamp += np.where((i >= 0)[:, None], tris_light[np.maximum(i, 0)], 0)
        return sky / rays, lamp / rays

    def lit(self, p, n, scene, wrap=0.0):
        """What the lamps send straight at each point."""
        out = np.zeros((len(p), 3))
        for L in self.lamps:
            w = L["power"]; q = np.asarray(L["p"]); c = np.asarray(L["colour"]) * w * 7.0; v = q - p; far2 = (v * v).sum(1); reach = 6.5 + 6.0 * math.sqrt(w)
            i = np.nonzero(far2 < reach * reach)[0]
            if not len(i):
                continue
            r = np.sqrt(far2[i]); u = v[i] / r[:, None]; cos = np.clip(((n[i] * u).sum(1) + wrap) / (1 + wrap), 0, 1)
            fade = np.clip(1 - (r / reach) ** 4, 0, 1) ** 2; seen = ~scene.blocked(p[i] + n[i] * 0.02, u, np.maximum(r - 0.32, 0.01))
            out[i] += (cos * fade * seen / np.maximum(far2[i], 0.16))[:, None] * c
        return out

    # ------------------------------------------------------------------ the files
    def finish(self, out=None, rays=56):
        out = out or OUT; os.makedirs(out, exist_ok=True)
        g = self.gather() if self.parts else None; arrays = {}; head = {"v": 1, "name": self.name, "props": [], "only": self.only}
        if g is not None:
            lo, hi = g["p"].min(0), g["p"].max(0)
            cast = np.array([q["cast"] and q["mat"] != 2 for q in self.parts])[g["tof"]]
            if self.only is None:
                E, ET, _ = self.around(lo, hi)
            else:   # a loose thing stands on a floor
                E, ET = np.array([[-40.0, 0, -40], [40, 0, -40], [40, 0, 40], [-40, 0, 40]]), np.array([[0, 2, 1], [0, 3, 2]])
            T = np.concatenate([g["t"][cast], ET + len(g["p"])]); P = np.concatenate([g["p"], E])
            both = np.array([q["both"] for q in self.parts])[g["of"]]
            if self.only is None:
                sky, lamp = self.shine(g, P, T, len(E), rays)
            else:
                sky = np.ones(len(g["p"])); lamp = np.zeros((len(g["p"]), 3))
                for k in range(len(self.only)):   # each by itself: they are not in one another's way
                    mine = np.array([q["group"] == k for q in self.parts]); pt = mine[g["of"]]; idx = np.nonzero(pt)[0]
                    if not len(idx):
                        continue
                    new = np.full(len(g["p"]), -1); new[idx] = np.arange(len(idx)); tt = new[g["t"][mine[g["tof"]] & cast]]
                    sc = Rays(np.concatenate([g["p"][idx], E]), np.concatenate([tt, ET + len(idx)])); sky[idx] = self.light(g["p"][idx], g["n"][idx], None, sc, None, rays, 1.6)[0]
            m = np.array([q["mat"] for q in self.parts]); part = self.parts
            lay = np.array([[q["layer"], int(round(q["gloss"] * 255)), 1 if q["both"] else 0, 0] for q in part], np.uint8)[g["of"]]
            lay[:, 3] = np.clip(np.round(g["w"] * 255), 0, 255)
            glow = np.array([q["glow"] for q in part])[g["of"]]
            arrays = dict(p=g["p"].astype(np.float32), n=np.round(g["n"] * 127).astype(np.int8), uv=g["uv"].astype(np.float32),
                          c=np.concatenate([np.round(np.sqrt(g["c"]) * 255), np.round(np.clip(sky, 0, 1) * 255)[:, None]], 1).astype(np.uint8), l=lay,
                          g=np.concatenate([np.round(np.sqrt(np.clip(lamp / 8, 0, 1)) * 255), np.round(glow * 255)[:, None]], 1).astype(np.uint8),
                          t=g["t"].astype(np.uint32), m=m[g["tof"]].astype(np.uint8), s=np.array([q["small"] for q in part], np.uint8)[g["tof"]], k=np.array([q["group"] for q in part], np.uint16)[g["tof"]])
        if self.props:
            q = np.array([r[1] for r in self.props]) + [0, 0.6, 0]
            if g is not None:
                sc = self.scene; D = np.array([(1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, 1, 0), (0.6, 0.5, 0.6), (-0.6, 0.5, -0.6)], float); D = unit(D)
                up = np.tile([0.0, 1, 0], (len(q), 1)); s = self.light(q, up, None, sc, None, 24)[0]; lampy = sum(self.lit(q, np.tile(d, (len(q), 1)), sc, 0.3) for d in D) / len(D)
                if self.inward > 0:   # a lamp on a wall, a ring of stone round a trunk: its middle lies in something and is black. Then one looks round it
                    i = np.nonzero(s < 0.06)[0]
                    for r, w in ((0.35, 1.0), (1.1, 0.9)) if len(i) else ():
                        for e in range(8):
                            o = q[i] + [r * math.sin(e * math.pi / 4), 0, r * math.cos(e * math.pi / 4)]; s[i] = np.maximum(s[i], w * self.light(o, up[i], None, sc, None, 24)[0])
                            lampy[i] = np.maximum(lampy[i], w * sum(self.lit(o, np.tile(d, (len(i), 1)), sc, 0.3) for d in D) / len(D))
                lampy = self._tame(lampy)
            else:
                s = np.ones(len(q)); lampy = np.zeros((len(q), 3))
            head["props"] = [[n, *[round(v, 3) for v in at], round(y, 3), round(k, 3), None if c is None else [round(v, 3) for v in c], round(float(s[i]), 3), [round(float(v), 3) for v in lampy[i]]] for i, (n, at, y, k, c) in enumerate(self.props)]
        off = 0; blob = []; head["arrays"] = []
        for name, v in arrays.items():
            v = np.ascontiguousarray(v); b = v.tobytes(); b += b"\0" * (-len(b) % 4); head["arrays"].append([name, v.dtype.str[1:], list(v.shape), off]); blob.append(b); off += len(b)
        j = json.dumps(head).encode(); j += b" " * (-len(j) % 4)
        with open(os.path.join(out, f"{self.name}.raw"), "wb") as f:
            f.write(b"DYR1" + len(j).to_bytes(4, "little") + j + b"".join(blob))
        pts, faces, fab = [], [], []; k = 0
        for p, t, f in self.hard:
            u, inv = np.unique(np.round(p, 3), axis=0, return_inverse=True); tt = inv.ravel()[t]; ok = (tt[:, 0] != tt[:, 1]) & (tt[:, 1] != tt[:, 2]) & (tt[:, 2] != tt[:, 0]); tt = tt[ok]
            pts.append(u); faces.append(tt + k); fab += [int(f)] * len(tt); k += len(u)
        doc = dict(name=self.name, points=[round(float(v), 3) for v in np.concatenate(pts).ravel()] if pts else [], faces=np.concatenate(faces).ravel().tolist() if faces else [], fabric=fab,
                   lines=self.lines, routes=self.routes, spots=self.spots, walks=self.walks, lamps=self.lamps, named=self.names)
        if getattr(self, "things", None):
            doc["things"] = self.things   # props.py: what each loose thing is to bump into, by its name; land-pack.ts sets it down wherever the thing is put
        with open(os.path.join(out, f"{self.name}.json"), "w") as f:
            json.dump(doc, f)
        print(f"{self.name}: {0 if g is None else len(g['t'])} triangles, {0 if g is None else len(g['p'])} points, {len(fab)} hard faces, {len(self.props)} loose things, {len(self.lines)} lines, {len(self.routes)} routes, {len(self.lamps)} lamps")
        return self

    def _look_from(self, g):
        """
        Where the light at each point is looked for. A corner that lies exactly on another face (a step between two cheeks, a wall on
        its paving) hits that face with every ray and is pitch dark, and a face that has no points but such corners is dark all over:
        every stair of the upper town was. So one looks from a hand's breadth further in, along the face.
        """
        p, t, n = g["p"], g["t"], g["n"]; c = np.repeat(p[t].mean(1), 3, 0); d = np.zeros_like(p, float); k = np.zeros(len(p)); i = t.ravel()
        for a in range(3):
            d[:, a] = np.bincount(i, c[:, a], len(p))
        k = np.maximum(np.bincount(i, minlength=len(p)), 1); d = d / k[:, None] - p; d -= n * (d * n).sum(1)[:, None]; L = np.linalg.norm(d, axis=1)
        return p + d * (np.minimum(self.inward, 0.3 * L) / np.maximum(L, 1e-6))[:, None]

    def shine(self, g, P, T, extra, rays):
        self.scene = sc = Rays(P, T); n = g["n"]; both = np.array([q["both"] for q in self.parts])[g["of"]]
        if self.inward > 0:
            g = dict(g, p=self._look_from(g))
        direct = self.lit(g["p"], n, sc) if self.lamps else np.zeros((len(g["p"]), 3))
        if both.any() and self.lamps:
            direct[both] = np.maximum(direct[both], 0.6 * self.lit(g["p"][both], -n[both], sc))
        bounce = None
        if self.lamps:
            nE = np.tile([0.0, 1, 0], (extra, 1)); dE = self.lit(P[-extra:], nE, sc); full = np.concatenate([direct * g["c"] * 0.7, dE * 0.35]); bounce = full[T].mean(1)
        sky, more = self.light(g["p"], n, both, sc, bounce, rays)
        if both.any():
            s2, m2 = self.light(g["p"][both], -n[both], None, sc, bounce, max(16, rays // 2)); sky[both] = np.maximum(sky[both], s2 * 0.9); more[both] = np.maximum(more[both], m2)
        return sky, self._tame(direct + more)

    def _tame(self, lamp):
        """A wall right beside a lantern takes so much of it that by night it is a white hole as wide as a door. With `glare` set it comes up to that, softly, and no further; what it throws on is as before."""
        if not self.glare:
            return lamp
        most = lamp.max(1); knee = 0.6 * self.glare; left = self.glare - knee; hot = most > knee; lamp = lamp.copy()
        lamp[hot] *= ((knee + left * (1 - np.exp(-(most[hot] - knee) / left))) / most[hot])[:, None]; return lamp

    # ------------------------------------------------------------------ a look at it
    def look(self, eye, at, path, size=(960, 540), samples=20, fov=60.0, sun=(0.45, 0.42, 0.55), night=False, land=True, layers=None):
        """
        Blender's own picture of it (Cycles, 20 to 60 s; run it through `turn`). eye, at: places in the world. sun: the way to it.
        With `layers` (or $DYNING_LAYERS), a folder with NAME.jpg for each surface, it wears them; without, plain tints. Loose
        things (put) are not in it: look at them in props.py.
        """
        import look as painter
        return painter.look(self, eye, at, path, size, samples, fov, sun, night, land, layers or os.environ.get("DYNING_LAYERS"))


def r3(p):
    return [round(float(v), 3) for v in p]


def out_dir():
    """The first word on the command line that is not a switch, or the usual place."""
    a = [x for x in sys.argv[1:] if not x.startswith("-")]
    return a[0] if a else OUT
