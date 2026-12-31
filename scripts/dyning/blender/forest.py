"""
Surferdude: the forest west of the town, the old aqueduct, and the shower.

    python scripts/dyning/blender/forest.py [OUT_DIR] [--only=trees,aqueduct,shower,paths]

Three places, each with its own feeling:

  Trädtopparna  a village in nine big trees over a stream, x -260..-150, z -222..-130: decks at 5 to 16 m,
                crooked huts, rope bridges, a slack line, a swing over the gully, a crow's nest 24 m up and a
                zip from there out to the road.
  Akvedukten    what is left of an aqueduct on the flank of the ridge right over the town: from the spring
                house (165, -303, y 54) to its last pier at Skolgatan's east end (112, -187, y 26).
  Duschen       the face the waterfall comes over, as basalt columns one can climb, a cave behind the curtain,
                a pool on top, a plank to dive from.

The land under them is as content/grading.ts has it: nothing here needs a spade. Where the game's own trees
keep off is in the glades there. All of it is numbers; every heap of things has a seeded hand of its own, so
moving one leaves the others as they were.
"""
import math
import sys

from kit import *  # noqa: F401,F403
from kit import BOUNCE, HOLDS, SMOOTH, TAU, District, Geo, beam, ground, join, lathe, lin, mix, pole, prism, r3, rope, sag, sheet, slab, sweep, unit, vnoise, fbm, smooth as ease, out_dir, box_profile, tube_profile, quad
from places import Hand
import numpy as np

UP = np.array([0.0, 1.0, 0.0])
A = np.asarray

# What things are made of here. Tints are multiplied into the photographed surfaces, so they stay light.
WOODS = [lin(c) for c in ("#d8c2a2", "#c7ad8b", "#e2d3b8", "#b89c7c", "#cfc3b0", "#a98f74")]
DARKWOOD = [lin(c) for c in ("#8d7459", "#7b644c", "#9a8166")]
BARKS = [lin(c) for c in ("#cbbfae", "#bfae98", "#b3a693")]
STONES = [lin(c) for c in ("#d9d0bf", "#cfc5b2", "#e4dccb", "#c4bba9", "#d2c4a8", "#bdb7a8")]
LEAVES = [lin(c) for c in ("#6f9a3c", "#5d8a37", "#83a845", "#4c7a35", "#94b455")]
TEAL, MUSTARD, CORAL, CREAM, SKY, WHITE = (lin(c) for c in ("#3f9c90", "#e0a63a", "#e0694c", "#f2e6cc", "#7db4cc", "#f6f0e2"))
ROPE = lin("#e6d6b4")
IRON = lin("#3f3a37")
MOSS = lin("#8fa35c")

d = None  # the district being built: see build()
HEAPS = {}  # boards and ropes, gathered and handed over in one go: see wood(), line3() and flush()
FACES = {}  # decks by name: middle, height, for whoever hangs a bridge between two of them


def flat(p):
    return A([p[0], p[2]], float)


def ring(cx, cz, r, n, a0=0.0, loose=0.0, hand=None, squash=(1, 1)):
    """n corners round a point, (x, z)."""
    a = a0 + np.arange(n) * TAU / n
    k = np.ones(n) if hand is None or not loose else 1 + hand.u(-loose, loose, n)
    return np.stack([cx + np.sin(a) * r * k * squash[0], cz + np.cos(a) * r * k * squash[1]], 1)


def toward(a, b):
    """The yaw that looks from a to b: 0 is south, grows towards the east."""
    return math.atan2(b[0] - a[0], b[-1] - a[-1])


def ahead(yaw, k=1.0):
    return A([math.sin(yaw) * k, 0.0, math.cos(yaw) * k])


def g3(x, z, up=0.0):
    return A([x, ground(float(x), float(z)) + up, z])


def lowest(pts):
    pts = np.asarray(pts, float)
    return float(np.min(ground(pts[:, 0], pts[:, 1])))


def highest(pts):
    pts = np.asarray(pts, float)
    return float(np.max(ground(pts[:, 0], pts[:, 1])))


class Dressed:
    """Dressed stones, many at a time: boxes whose edges only look worn (their normals lean out at the corners), each with a piece of the surface of its own."""
    F = {"f": ((1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1)), "b": ((-1, 1, -1), (-1, -1, -1), (-1, -1, 1), (-1, 1, 1)), "l": ((-1, 1, -1), (-1, 1, 1), (1, 1, 1), (1, 1, -1)),
         "r": ((1, -1, -1), (1, -1, 1), (-1, -1, 1), (-1, -1, -1)), "t": ((-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)), "d": ((-1, 1, -1), (1, 1, -1), (1, -1, -1), (-1, -1, -1))}

    def __init__(self, hand, layer="concrete", soft=0.30, gloss=0.0, moss=0.25, grain=False):
        self.q = []; self.hand = hand; self.layer = layer; self.soft = soft; self.gloss = gloss; self.moss = moss; self.grain = grain   # grain: wood, which runs along the piece

    def put(self, c, u, l, h, w, col, skip="d", up=UP, l1=None, wob=0.0):
        """c its middle; l along u (l1: at its upper side), h along up, w across. wob: how crooked it lies."""
        u = unit(A(u, float)); up = A(up, float)
        if wob:
            u = unit(u + np.cross(up, u) * self.hand.g(wob) + up * self.hand.g(wob * 0.6))
        self.q.append((A(c, float), u, unit(up), l, l if l1 is None else l1, h, w, A(col, float), skip)); return self

    def flush(self, small=False, solid=False):
        if not self.q:
            return
        C = A([q[0] for q in self.q]); U_ = A([q[1] for q in self.q]); Y = A([q[2] for q in self.q]); V = unit(np.cross(Y, U_)); Y = np.cross(U_, V); l0, l1, h, w = (A([q[k] for q in self.q], float) for k in (3, 4, 5, 6)); col = A([q[7] for q in self.q]); off = self.hand.u(0, 7, (len(C), 2)); P0, N, T_, K, uv = [], [], [], [], []; n = 0
        for name, S4 in self.F.items():
            i = A([k for k, q in enumerate(self.q) if name not in q[8]], int)
            if not len(i):
                continue
            face = {"f": U_, "b": -U_, "l": V, "r": -V, "t": Y, "d": -Y}[name][i]
            for su, sv, sy in S4:
                L = l0[i] if sy < 0 else l1[i]; p = C[i] + U_[i] * (su * L / 2)[:, None] + V[i] * (sv * w[i] / 2)[:, None] + Y[i] * (sy * h[i] / 2)[:, None]; e = U_[i] * su * (name not in "fb") + V[i] * sv * (name not in "lr") + Y[i] * sy * (name not in "td"); P0.append(p); N.append(unit(face + e * self.soft))
                k = col[i] * (0.9 if sy < 0 and not self.grain else 1.0); m = (self.moss if name == "t" else self.moss * 0.35) * (0.5 + 0.9 * (np.sin(p[:, 0] * 0.9 + p[:, 2] * 1.3) * np.sin(p[:, 1] * 0.8 + p[:, 2] * 0.5) * 0.5 + 0.5)); K.append(k * (1 - m)[:, None] + MOSS * 0.8 * m[:, None])
                uv.append(off[i] + np.stack({"f": (sv * w[i] / 2, sy * h[i] / 2), "l": (su * L / 2, sy * h[i] / 2), "t": (su * L / 2, sv * w[i] / 2)}[{"b": "f", "r": "l", "d": "t"}.get(name, name)][::-1 if self.grain and name not in "fb" else 1], 1))
            m = len(i); a = n + np.arange(m); T_ += [np.stack([a, a + m, a + 2 * m], 1), np.stack([a, a + 2 * m, a + 3 * m], 1)]; n += 4 * m
        d.add(Geo(np.concatenate(P0), np.concatenate(T_), np.concatenate(N), np.concatenate(K), uv=np.concatenate(uv)), self.layer, uv="own", small=small, gloss=self.gloss, longest=9); self.q = []


# ---------------------------------------------------------------- wood and rope
def heap(layer, small, gloss=0.0):
    k = (layer, bool(small), gloss)
    if k not in HEAPS:
        HEAPS[k] = Dressed(Hand(77 + len(HEAPS)), layer, soft=0.22, gloss=gloss, moss=0.06, grain=True)
    return HEAPS[k]


def flush():
    for k, H in list(HEAPS.items()):
        if isinstance(H, Dressed):
            H.flush(small=k[1])
        elif H:
            d.add(join(H), "rope", uv="own", small=k[1], longest=9)
    HEAPS.clear()


def wood(a, b, w, h, col, layer="timber", solid=False, ch=0.012, bow=0.0, segs=1, up=(0, 1, 0), small=None, gloss=0.0, taper=None):
    a, b = A(a, float), A(b, float); L = float(np.linalg.norm(b - a))
    if solid:
        d.solid(beam(a, b, w, h, (1, 1, 1), ch=0.0001, up=up), "wood")
    if bow or segs > 1 or taper:
        d.add(beam(a, b, w, h, col, ch=ch, segs=max(segs, 3 if bow else 1), bow=bow, up=up, taper=taper), layer, along=b - a, small=small, gloss=gloss, longest=9); return
    u = (b - a) / max(L, 1e-6); up = A(up, float); up = A([1.0, 0, 0]) if abs(up @ u) > 0.98 else up; up = unit(up - u * (up @ u)); heap(layer, L < 1.2 if small is None else small, gloss).put((a + b) / 2, u, L, h, w, col, "", up=up)


def log(a, b, r, col, hand=None, sides=8, segs=3, wob=0.0, taper=(1, 1), layer="bark", solid=False, small=None):
    a, b = A(a, float), A(b, float)
    d.add(pole(a, b, r, col, sides=sides, segs=segs, wob=wob, seed=0 if hand is None else hand.next(), taper=taper), layer, along=b - a, solid=solid, small=small)


def line3(path, r=0.022, col=ROPE, sides=5, small=False):
    """A rope: strands along it."""
    path = A(path, float); sides = 4 if r < 0.02 else sides; t = unit(np.gradient(path, axis=0)); ref = np.where(np.abs(t[:, 1:2]) > 0.9, [[1.0, 0, 0]], [[0.0, 1, 0]]); S = unit(np.cross(ref, t)); U_ = np.cross(t, S); a = np.linspace(0, TAU, sides + 1); n = S[:, None] * np.cos(a)[None, :, None] + U_[:, None] * np.sin(a)[None, :, None]; P0 = path[:, None] + n * r; v = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    k, q = len(path), sides + 1; i = np.arange(k - 1)[:, None] * q; j = np.arange(sides)[None]; T_ = np.concatenate([np.stack([i + j, i + j + 1, i + q + j + 1], -1).reshape(-1, 3), np.stack([i + j, i + q + j + 1, i + q + j], -1).reshape(-1, 3)]); uv = np.stack(np.broadcast_arrays(a[None] / TAU * max(0.12, r * 4), v[:, None]), -1).reshape(-1, 2)
    HEAPS.setdefault(("ropes", bool(small)), []).append(Geo(P0.reshape(-1, 3), T_, n.reshape(-1, 3), np.tile(A(col, float), (k * q, 1)), uv=uv))


def guard(path, high=0.95, wide=0.06, fabric="wood"):
    """What keeps him on a bridge: thin, unseen, and nothing to hold on to, so that he glides along it."""
    path = A(path, float) + UP * (high / 2)
    g = sweep(path, (A([(wide / 2, -high / 2), (wide / 2, high / 2), (-wide / 2, high / 2), (-wide / 2, -high / 2)]), unit(A([(1.0, -1), (1, 1), (-1, 1), (-1, -1)]))), (1, 1, 1), carry=False)
    d.solid(g, fabric, SMOOTH)


def tread(path, wide, thick=0.14, fabric="wood", hold=0):
    """A clean strip to walk on that follows a path (its top)."""
    path = A(path, float) - UP * (thick / 2)
    g = sweep(path, (A([(wide / 2, -thick / 2), (wide / 2, thick / 2), (-wide / 2, thick / 2), (-wide / 2, -thick / 2)]), unit(A([(1.0, -1), (1, 1), (-1, 1), (-1, -1)]))), (1, 1, 1), carry=False)
    d.solid(g, fabric, hold)


def cut_line(poly, o, u, holes=()):
    """Where the line o + s u runs inside a flat shape: spans of s, without the round holes."""
    v = A([-u[1], u[0]]); hits = []
    for i in range(len(poly)):
        a, b = poly[i] - o, poly[(i + 1) % len(poly)] - o; da, db = a @ v, b @ v
        if (da < 0) != (db < 0):
            t = da / (da - db); hits.append((a + (b - a) * t) @ u)
    hits.sort(); spans = [(hits[i], hits[i + 1]) for i in range(0, len(hits) - 1, 2)]
    for cx, cz, r in holes:
        c = A([cx, cz]) - o; off = abs(c @ v)
        if off >= r:
            continue
        half = math.sqrt(r * r - off * off); m = c @ u; out = []
        for a, b in spans:
            if m + half <= a or m - half >= b:
                out.append((a, b)); continue
            if m - half - a > 0.12:
                out.append((a, m - half))
            if b - m - half > 0.12:
                out.append((m + half, b))
        spans = out
    return spans


def boards(poly, y, yaw, hand, cols=WOODS, wide=0.2, thick=0.05, gap=0.012, holes=(), ragged=0.05, layer="timber", missing=0.0):
    """Boards side by side over a flat shape (x, z), running along yaw."""
    poly = A(poly, float); u = A([math.sin(yaw), math.cos(yaw)]); v = A([-u[1], u[0]]); s = poly @ v; lo, hi = s.min(), s.max(); n = max(1, int(round((hi - lo) / wide))); w = (hi - lo) / n
    for i in range(n):
        if missing and hand.u() < missing:
            continue
        o = v * (lo + (i + 0.5) * w)
        for a, b in cut_line(poly, o, u, holes):
            a -= hand.u(-0.01, ragged); b += hand.u(-0.01, ragged); dy = hand.g(0.004); parts = [(a, b)]
            if b - a > 4.2:
                m = a + (b - a) * hand.u(0.35, 0.65); parts = [(a, m - 0.004), (m + 0.004, b)]
            for p, q in parts:
                P0, P1 = o + u * p, o + u * q; c = hand.tone(hand.pick(cols), 0.10)
                wood((P0[0], y - thick / 2 + dy, P0[1]), (P1[0], y - thick / 2 + dy, P1[1]), w - gap, thick, c, layer, small=False)


def deck(name, poly, y, yaw, hand, holes=(), cols=WOODS, rim=True, solid=True, thick=0.05, under=True):
    """A floor of boards on joists. What he stands on is one clean block."""
    poly = A(poly, float)
    boards(poly, y, yaw, hand, cols, holes=holes, thick=thick)
    if solid:
        d.solid(prism(poly, y - 0.24, y), "wood")
    if under:
        u = A([math.cos(yaw), -math.sin(yaw)]); v = A([-u[1], u[0]]); s = poly @ v; lo, hi = s.min() + 0.25, s.max() - 0.25; n = max(2, int(math.ceil((hi - lo) / 1.15)) + 1)
        for i in range(n):
            o = v * (lo + (hi - lo) * i / (n - 1))
            for a, b in cut_line(poly, o, u, holes):
                p, q = o + u * (a + 0.08), o + u * (b - 0.08)
                wood((p[0], y - thick - 0.09, p[1]), (q[0], y - thick - 0.09, q[1]), 0.1, 0.17, hand.tone(hand.pick(DARKWOOD), 0.1), small=False)
    if rim:
        for i in range(len(poly)):
            a, b = poly[i], poly[(i + 1) % len(poly)]
            wood((a[0], y - 0.15, a[1]), (b[0], y - 0.15, b[1]), 0.06, 0.2, hand.tone(hand.pick(DARKWOOD), 0.1), small=False)
    if name:
        FACES[name] = (poly.mean(0), y, poly)
    return poly


def rail(path, hand, high=1.0, each=1.7, cols=WOODS, ropes=False, solid=True, white=False):
    """A railing along a path (feet of it, x y z): crooked posts, two rails or two ropes. He can stand on it no more than anybody could."""
    path = A(path, float); seg = np.linalg.norm(np.diff(path, axis=0), axis=1); s = np.concatenate([[0], np.cumsum(seg)]); n = max(1, int(round(s[-1] / each))); at = np.linspace(0, s[-1], n + 1)
    at = np.unique(np.round(np.concatenate([at, s[1:-1]]), 3)); at = at[np.concatenate([[True], np.diff(at) > 0.45])]
    P0 = np.stack([np.interp(at, s, path[:, k]) for k in range(3)], 1); tops = []
    for p in P0:
        lean = A([hand.g(0.03), 0, hand.g(0.03)]); c = hand.tone(hand.pick(BARKS if not white else [WHITE]), 0.08); hh = high + hand.u(0.02, 0.1)
        log(p - UP * 0.18, p + UP * hh + lean, 0.042, c, hand, sides=5, segs=1, layer="bark" if not white else "painted", small=False); tops.append(p + lean)
    for k, r in ((0.96, 0.034), (0.5, 0.026)):
        for a, b in zip(tops[:-1], tops[1:]):
            q0, q1 = a + UP * high * k, b + UP * high * k
            if ropes:
                line3(sag(q0, q1, 0.05 + hand.u(0, 0.04), 4), 0.018 if k < 0.9 else 0.024)
            else:
                log(q0 - (q1 - q0) * 0.03, q1 + (q1 - q0) * 0.03, r, hand.tone(hand.pick(cols), 0.1) if not white else WHITE, hand, sides=5, segs=1, layer="bark" if not white else "painted", small=False)
    if solid:
        for a, b in zip(path[:-1], path[1:]):
            guard([a, b], high, 0.07)


def bridge(a, b, drop, hand, wide=1.15, gone=(), high=0.95, cols=WOODS, posts=True, rope_col=ROPE, old=0.0):
    """A rope bridge from a to b (middle of the floor at each end): boards on two ropes, two more to hold. gone: pieces of it, 0..1, where the boards are missing.
    Returns the line one walks along."""
    a, b = A(a, float), A(b, float); L = float(np.linalg.norm(b - a)); n = max(4, int(round(L / 1.5))); way = sag(a, b, drop, n * 2)
    side = unit(np.cross(UP, b - a)); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(way, axis=0), axis=1))]); run = s[-1]
    at = lambda q: A([np.interp(q, s, way[:, k]) for k in range(3)])
    k = int(run / 0.27); steps = (np.arange(k) + 0.5) * run / k
    for q in steps:
        f = q / run
        if any(g0 < f < g1 for g0, g1 in gone) or (old and hand.u() < old):
            continue
        p = at(q) + UP * (-0.022 + hand.g(0.006)); t = unit(at(min(run, q + 0.1)) - at(max(0, q - 0.1))); w = wide / 2 + hand.u(-0.03, 0.05); yaw = hand.g(0.025); sd = unit(side + t * yaw)
        wood(p - sd * w, p + sd * w, 0.235, 0.042, hand.tone(hand.pick(cols), 0.11), up=np.cross(t, sd) if np.cross(t, sd)[1] > 0 else -np.cross(t, sd), small=False)
    for sg in (-1, 1):
        low = way + side * sg * (wide / 2 - 0.08) - UP * 0.055
        line3(low, 0.026, rope_col, 5)
        hand_a, hand_b = a + side * sg * (wide / 2 + 0.1) + UP * high, b + side * sg * (wide / 2 + 0.1) + UP * high
        top = sag(hand_a, hand_b, drop * 0.86, n * 2); line3(top, 0.024, rope_col, 5)
        m = int(run / 1.0)
        for i in range(1, m):   # the thin ones between them, now and then one that has come loose
            f = i / m + hand.g(0.004); p, q = at(f * run) + side * sg * (wide / 2 - 0.08) - UP * 0.05, A([np.interp(f, np.linspace(0, 1, len(top)), top[:, c]) for c in range(3)])
            line3([p, (p + q) / 2 + side * sg * 0.03, q], 0.010, rope_col, 4, small=True)
        guard([way[i] + side * sg * (wide / 2 + 0.06) for i in range(0, len(way), 2)], high)
    if posts:
        for e, o in ((a, a - b), (b, b - a)):
            for sg in (-1, 1):
                p = e + side * sg * (wide / 2 + 0.12) + unit(o * [1, 0, 1]) * 0.06
                log(p - UP * 0.3, p + UP * (high + 0.22), 0.07, hand.tone(hand.pick(BARKS), 0.08), hand, sides=8, segs=2, wob=0.02, small=False)
                line3([p + UP * (high + 0.02) + A([math.cos(t) * 0.085, (t - 6) * 0.007, math.sin(t) * 0.085]) for t in np.arange(0, 12.6, 0.9)], 0.014, rope_col, 4, small=True)
    # what he runs on: straight pieces, whole where the boards are
    cuts = [0.0]
    for g0, g1 in sorted(gone):
        cuts += [g0, g1]
    cuts.append(1.0)
    for f0, f1 in zip(cuts[::2], cuts[1::2]):
        m = max(1, int(round((f1 - f0) * run / 1.6)))
        tread([at((f0 + (f1 - f0) * i / m) * run) for i in range(m + 1)], wide)
    return way


def spiral(cx, cz, r0, r1, y0, y1, a0, way, hand, rise=0.25, tread_deg=None, cols=WOODS, rails=True, thick=0.07):
    """A stair round a trunk: boards let into it. a0: where its first step is; way: +1 or -1 round. Returns the points one walks through and the yaw of the last step."""
    n = max(2, int(round((y1 - y0) / rise))); rise = (y1 - y0) / n; rm = (r0 + r1) / 2; da = way * (tread_deg or math.degrees(0.43 / rm)) * math.pi / 180; pts = []; outer = []
    for i in range(n):
        y = y0 + rise * (i + 1); a = a0 + da * i; c = hand.tone(hand.pick(cols), 0.1)
        inn, out_, half = A([math.sin(a), 0, math.cos(a)]), r1 + hand.u(-0.03, 0.05), abs(da) / 2
        p0, p1 = A([cx, y - thick / 2, cz]) + inn * (r0 - 0.12), A([cx, y - thick / 2, cz]) + inn * out_
        wood(p0, p1, 0.40 * r1 / rm * 0.86, thick, c, small=False)
        k0, k1 = p0 + inn * 0.12 - UP * 0.36, p0 + inn * (out_ - r0) * 0.72 - UP * 0.05
        wood(k0, k1, 0.07, 0.08, hand.tone(hand.pick(DARKWOOD), 0.1), small=True)
        e0, e1 = a - half * 1.12, a + half * 1.12
        w = A([[cx + math.sin(q) * r, cz + math.cos(q) * r] for q, r in ((e0, r0 - 0.05), (e0, r1), (e1, r1), (e1, r0 - 0.05))])
        d.solid(prism(w, y - 0.16, y), "wood")
        pts.append(A([cx, y, cz]) + inn * rm); outer.append(A([cx, y, cz]) + inn * (r1 - 0.02))
    if rails and n > 4:
        rail(outer[1:-1], hand, 0.95, 1.25, ropes=True, solid=False)
        guard(outer[1:-1], 0.95)
    return A(pts), a0 + da * (n - 1)


def ladder(foot, head, yaw, hand, wide=0.5, rung=0.3, line="ladder"):
    """yaw: the way one looks when one climbs it."""
    foot, head = A(foot, float), A(head, float); side = A([math.cos(yaw), 0, -math.sin(yaw)]); n = int(np.linalg.norm(head - foot) / rung)
    for sg in (-1, 1):
        log(foot + side * sg * wide / 2 - UP * 0.2, head + side * sg * wide / 2 + UP * 0.55, 0.036, hand.tone(hand.pick(BARKS), 0.08), hand, sides=6, segs=4, wob=0.025, small=False)
    for i in range(n):
        p = foot + (head - foot) * ((i + 0.6) / n) + A([0, hand.g(0.012), 0])
        log(p - side * (wide / 2 + 0.05), p + side * (wide / 2 + 0.05), 0.022, hand.tone(hand.pick(WOODS), 0.1), hand, sides=6, segs=1, layer="timber", small=True)
    d.line(line, foot, head, yaw)


def net(a, b, high, hand, mesh=0.24, slack=0.12, out=None, solid=True, col=ROPE):
    """A climbing net hung from the line a-b (its upper edge), `high` tall. He climbs it anywhere."""
    a, b = A(a, float), A(b, float); L = np.linalg.norm(b - a); side = unit(b - a); n = unit(np.cross(side, UP)) if out is None else A(out, float); nu, nv = max(2, int(L / mesh)), max(2, int(high / mesh))
    P0 = lambda u, v: a + (b - a) * (u + 0.02 * math.sin(v * 9 + u * 5)) - UP * (high * v + slack * 0.6 * math.sin(math.pi * u) * v) + n * (slack * math.sin(math.pi * v) * (0.7 + 0.3 * math.sin(u * 7)))
    for i in range(nu + 1):
        line3([P0(i / nu, v) for v in np.linspace(0, 1, 9)], 0.014 if 0 < i < nu else 0.022, col, 4)
    for j in range(nv + 1):
        line3([P0(u, j / nv) for u in np.linspace(0, 1, 7)], 0.014 if 0 < j < nv else 0.03, col, 4)
    if solid:
        p, q = a + n * 0.05, b + n * 0.05; g = Geo(*(lambda s: (s.p, s.t, s.n))(quad(p - UP * high, q - UP * high, q, p)), (1, 1, 1)); t = n * 0.08
        h = sweep([p - UP * high / 2, q - UP * high / 2], (A([(0.05, -high / 2), (0.05, high / 2), (-0.05, high / 2), (-0.05, -high / 2)]), unit(A([(1.0, -1), (1, 1), (-1, 1), (-1, -1)]))), (1, 1, 1), carry=False)
        d.solid(h, "cloth", HOLDS)


# ---------------------------------------------------------------- stone
def block_(cx, y0, y1, cz, w, l, yaw, col, layer, ch=0.03, solid=False, small=False, jit=None):
    """A squared stone standing at (cx, cz): w across, l along yaw."""
    u = ahead(yaw); c = A([cx, (y0 + y1) / 2, cz])
    g = beam(c - u * l / 2, c + u * l / 2, w, y1 - y0, col, ch=ch)
    d.add(g, layer, solid=solid, small=small)


def stone_path(pts, wide, hand, layer="flag", size=0.62, lift=0.035, gaps=0.10, cols=STONES):
    """Flat stones let into the ground: they follow it."""
    pts = A(pts, float); seg = np.linalg.norm(np.diff(pts, axis=0), axis=1); s = np.concatenate([[0], np.cumsum(seg)]); n = int(s[-1] / (size * 0.92)); rows = max(1, int(round(wide / size)))
    out = []
    for i in range(n):
        q = (i + 0.5) / n * s[-1]; p = A([np.interp(q, s, pts[:, 0]), np.interp(q, s, pts[:, 1])]); e = A([np.interp(min(q + 0.3, s[-1]), s, pts[:, k]) - np.interp(max(q - 0.3, 0), s, pts[:, k]) for k in (0, 1)]); u = unit(e); v = A([-u[1], u[0]])
        for r in range(rows):
            if hand.u() < gaps:
                continue
            c = p + v * ((r + 0.5) / rows - 0.5) * wide + v * hand.g(0.05) + u * (hand.g(0.06) + (0.5 * size * (r % 2) * 0.5)); k = int(hand.r.integers(5, 8)); a = hand.u(0, TAU) + np.arange(k) * TAU / k + hand.u(-0.25, 0.25, k); R = size * 0.52 * hand.u(0.78, 1.04, k)
            w = c + np.stack([np.sin(a), np.cos(a)], 1) * R[:, None]; y = ground(w[:, 0], w[:, 1]) + lift + hand.g(0.006); inner = c + (w - c) * 0.9
            yi = ground(inner[:, 0], inner[:, 1]) + lift + 0.012 + hand.g(0.004); m = len(w); P0 = np.concatenate([np.stack([inner[:, 0], yi, inner[:, 1]], 1), np.stack([w[:, 0], y - 0.012, w[:, 1]], 1), np.stack([w[:, 0], y - 0.16, w[:, 1]], 1)])
            j = np.arange(m); j2 = (j + 1) % m; t = [(0, x, x + 1) for x in range(1, m - 1)] + [(m + x, m + z, z) for x, z in zip(j, j2)] + [(m + x, z, x) for x, z in zip(j, j2)] + [(2 * m + x, 2 * m + z, m + z) for x, z in zip(j, j2)] + [(2 * m + x, m + z, m + x) for x, z in zip(j, j2)]
            o = np.stack([np.sin(a), np.zeros(m), np.cos(a)], 1); e_ = 0.4; sl = unit(A([ground(c[0] - e_, c[1]) - ground(c[0] + e_, c[1]), 2 * e_, ground(c[0], c[1] - e_) - ground(c[0], c[1] + e_)])); nn = np.concatenate([np.tile(sl, (m, 1)), unit(o * 0.6 + sl), o]); out.append(Geo(P0, t, nn, hand.tone(hand.pick(cols), 0.09)))
    if out:
        d.add(join(out), layer, small=False, longest=9)
    return out


def stone_stairs(a, b, wide, hand, rise=0.18, layer="flag", side=True, cols=STONES, kerb=True):
    """Steps up a slope from a to b (x, z): each lies on the ground where that is highest under it, and stands in it."""
    a, b = A(a, float), A(b, float); L = np.linalg.norm(b - a); u = (b - a) / L; v = A([-u[1], u[0]]); n0 = max(2, int(L / 0.36)); yaw = math.atan2(u[0], u[1]); ys = []
    for i in range(n0):
        q = a + u * L * (i + 0.5) / n0; ys.append(max(ground(*(q + v * w)) for w in (-wide * 0.3, 0, wide * 0.3)) + 0.05)
    for i in range(1, n0):   # a stair goes one way
        ys[i] = max(ys[i], ys[i - 1]) if ys[-1] > ys[0] else min(ys[i], ys[i - 1])
    way = []
    for i in range(n0):
        q = a + u * L * (i + 0.5) / n0; y = ys[i]; low = min(ground(*(q + v * w + u * e)) for w in (-wide / 2, wide / 2) for e in (-0.3, 0.3)) - 0.3; dep = L / n0 + 0.05
        block_(q[0], y - 0.16, y, q[1], wide + hand.u(-0.04, 0.06), dep, yaw, hand.tone(hand.pick(cols), 0.08), layer, ch=0.022, small=False)
        if side and y - 0.16 - low > 0.1:
            block_(q[0], min(low, y - 0.4), y - 0.15, q[1], wide - 0.08, dep, yaw, hand.tone(hand.pick(cols), 0.06) * 0.86, "stone_wall", ch=0.0, small=False)
        g = slab(-wide / 2, wide / 2, min(low, y - 0.4), y, -dep / 2, dep / 2); g.xf(A([[math.cos(yaw), 0, math.sin(yaw)], [0, 1, 0], [-math.sin(yaw), 0, math.cos(yaw)]]), (q[0], 0, q[1])); d.solid(g, "stone")
        way.append((q[0], y, q[1]))
    return way


# ---------------------------------------------------------------- what shows the way
def dot(p, n, r=0.085, col=CORAL, hand=None):
    """The mark of a path, dabbed on bark or stone with somebody's brush: coral, so that one sees the next one from the last."""
    p, n = A(p, float), unit(A(n, float)); s = unit(np.cross(UP if abs(n[1]) < 0.9 else A([1.0, 0, 0]), n)); u = np.cross(n, s); k = 10; a = np.arange(k) * TAU / k; w = 1 + 0.08 * np.sin(a * 2 + p[0]) + 0.05 * np.sin(a * 5 + p[2]); P0 = np.concatenate([[p + n * 0.012], p + n * 0.010 + (s[None] * (np.sin(a) * w)[:, None] + u[None] * (np.cos(a) * w * 1.08)[:, None]) * r])
    d.add(Geo(P0, [(0, 1 + i, 1 + (i + 1) % k) for i in range(k)], n, A(col, float)), "plaster", both=True, small=False)


def light_post(x, y, z, hand, yaw=0.0, high=2.25, power=0.9, col="#ffc27a", size=0.24):
    """A stake with an arm and somebody's lantern on it."""
    arm = ahead(yaw, 0.62); top = y + high; lean = A([hand.g(0.05), 0, hand.g(0.05)]); foot, head = A([x, y - 0.5, z]), A([x, top, z]) + lean
    log(foot, head, 0.062, hand.tone(hand.pick(BARKS), 0.08), hand, sides=7, segs=3, wob=0.02, small=False, taper=(1.1, 0.85)); q = head - UP * 0.12; wood(q - arm * 0.22, q + arm, 0.055, 0.07, hand.tone(hand.pick(DARKWOOD), 0.1), small=False); wood(q - UP * 0.42, q + arm * 0.6 - UP * 0.02, 0.045, 0.05, hand.tone(hand.pick(DARKWOOD), 0.1), small=True)
    line3([head - UP * 0.05 + A([math.cos(t) * 0.07, t * 0.008 - 0.1, math.sin(t) * 0.07]) for t in np.arange(0, 12.6, 0.9)], 0.012, ROPE, 4, small=True); h = q + arm * 0.86 - UP * 0.035; d.put("lantern_hang", h, yaw + hand.g(0.4), 1.0); d.lamp(tuple(h - UP * 0.45), col, size, power); d.block(x - 0.055, x + 0.055, y - 0.5, top, z - 0.055, z + 0.055, "wood", SMOOTH)


def sign(name, p, yaw, hand, scale=1.0, back=DARKWOOD[2], tilt=None, nails=True):
    """One of the painted signs on a board of its own; while the picture does not have it, the board hangs there empty no longer than it must: nothing is put up."""
    if name not in CUT:
        return False
    u0, v0, u1, v1, w, h = CUT[name]; w, h = w * scale, h * scale; r = hand.g(0.025) if tilt is None else tilt; n = ahead(yaw); s = A([math.cos(yaw), 0, -math.sin(yaw)]); s = s * math.cos(r) + UP * math.sin(r); p = A(p, float); wood(p - s * (w / 2 + 0.05), p + s * (w / 2 + 0.05), 0.03, h + 0.05, back, up=np.cross(n, s) if np.cross(n, s)[1] > 0 else -np.cross(n, s), small=False)
    d.cut(name, tuple(p + n * 0.024), yaw, scale=scale, turn=r)
    if nails:
        for sg in (-1, 1):
            d.add(ball_(p + s * sg * (w / 2 + 0.01) + n * 0.02 + UP * 0.02, 0.014, sides=5, rings=3), "metal", IRON, small=True)
    return True


def board_on_posts(name, x, z, yaw, hand, high=1.85, scale=1.25, light=True):
    """A painted board on two posts of its own beside a path, with a lantern over it."""
    if name not in CUT:
        return False
    w = CUT[name][4] * scale; s = A([math.cos(yaw), 0, -math.sin(yaw)]); g = float(ground(x, z)); m = A([x, g + high, z]); tops = []
    for sg in (-1, 1):
        q = m + s * sg * (w / 2 + 0.12); gy = float(ground(q[0], q[2])); t = A([q[0] + hand.g(0.02), g + high + 0.34 + hand.u(-0.04, 0.12), q[2] + hand.g(0.02)]); log((q[0], gy - 0.35, q[2]), t, 0.055, hand.pick(BARKS), hand, sides=7, small=False); d.block(q[0] - 0.07, q[0] + 0.07, gy, t[1], q[2] - 0.07, q[2] + 0.07, "wood", SMOOTH); tops.append(t)
    n = ahead(yaw); wood(tops[0] - s * 0.2 - UP * 0.05 + n * 0.05, tops[1] + s * 0.2 - UP * 0.05 + n * 0.05, 0.05, 0.09, WOODS[2], small=False); sign(name, m + n * 0.075, yaw, hand, scale)
    if light:
        e = tops[1] + s * 0.02 + n * 0.1 - UP * 0.12; d.put("lantern_hang", tuple(e), hand.u(0, 3), 0.8); d.lamp(tuple(e - UP * 0.3 + n * 0.15), power=0.6)
    return True


# Where he really flies, measured on the robot (scratch: arcs.py): route -> the point he leaves -> places for coins.
ARCS = {
    "tradtopparna": {
        12: [(-219.45, 25.06, -177.2), (-219.27, 25.97, -178.01), (-219.0, 26.07, -179.22)],
        21: [(-207.09, 27.66, -180.34), (-205.66, 27.9, -179.26), (-204.52, 26.65, -178.4)],
        33: [(-176.1, 28.55, -176.71), (-175.26, 28.89, -177.5)],
        34: [(-173.77, 29.01, -178.78), (-173.1, 29.39, -179.45)],
        35: [(-171.75, 29.6, -180.62), (-171.09, 29.94, -181.3)],
        36: [(-169.74, 30.13, -182.47), (-168.93, 30.45, -183.27)],
        45: [(-172.83, 34.74, -194.78), (-174.19, 34.04, -196.52), (-175.63, 34.63, -198.36), (-177.04, 35.77, -200.16), (-178.44, 34.87, -201.95)],
        50: [(-192.07, 34.09, -209.0), (-193.23, 34.46, -209.0)],
        52: [(-195.56, 34.84, -209.2), (-196.37, 35.26, -209.07)],
        74: [(-203.66, 49.13, -200.96), (-203.98, 46.41, -196.43), (-204.31, 43.72, -191.89), (-204.61, 41.16, -187.56), (-204.91, 38.67, -183.34), (-205.25, 35.9, -178.64), (-205.55, 33.37, -174.35), (-205.85, 30.84, -170.06), (-206.19, 28.06, -165.33), (-206.5, 25.52, -161.03), (-206.8, 22.99, -156.73), (-207.13, 20.2, -152.0), (-207.44, 17.67, -147.71), (-207.75, 15.13, -143.41), (-208.08, 12.35, -138.68)],
    },
    "akvedukten": {
        8: [(164.41, 55.68, -285.52), (164.3, 55.73, -283.65), (164.19, 54.8, -281.84)],
        12: [(162.84, 53.41, -261.78), (162.75, 52.92, -260.56)],
        14: [(162.5, 51.96, -257.25), (162.42, 52.12, -255.79), (162.35, 51.71, -254.57)],
        25: [(167.33, 47.9, -220.27), (167.39, 47.07, -218.27), (167.43, 45.3, -216.87)],
        27: [(166.89, 44.37, -212.32), (166.43, 43.63, -210.56), (166.09, 41.93, -209.25)],
        29: [(164.99, 41.34, -206.06), (164.28, 40.07, -204.74), (163.96, 38.35, -204.14)],
        32: [(160.41, 35.83, -200.08), (159.61, 35.22, -199.78)],
        35: [(136.89, 33.83, -199.0), (135.04, 33.72, -199.0), (133.29, 34.81, -199.0), (131.44, 34.22, -199)],
        38: [(122.75, 33.15, -198.31), (121.33, 32.62, -197.81), (120.42, 31.06, -197.49)],
        41: [(112.77, 26.88, -184.96), (112.88, 26.18, -184.17)],
    },
    "duschen": {
        7: [(333.13, 6.34, -691.06), (334.29, 6.92, -691.11), (335.63, 6.7, -691.17)],
        22: [(346.62, 20.01, -687.46), (344.95, 19.43, -687.26), (344.13, 19.63, -686.88)],
        24: [(343.75, 19.82, -686.63)],
        28: [(340.7, 20.15, -696.92), (340.7, 20.43, -698.58), (340.7, 19.21, -699.9), (340.7, 17.79, -700.72)],
    },
}


def arc(route, k):
    """The coins on the flight that begins at point k, or None."""
    return ARCS.get(route, {}).get(k)




# ---------------------------------------------------------------- the big trees
def tube(path, radii, sides, col, layer="bark", squash=1.0, solid=False, small=False, repeat=1.5):
    """A limb: its bark runs along it and meets itself without a seam."""
    path = A(path, float); r = np.broadcast_to(A(radii, float), (len(path),)); t = np.gradient(path, axis=0); t = unit(t); ref = np.where(np.abs(t[:, 1:2]) > 0.95, [[1.0, 0, 0]], [[0.0, 1, 0]]); S = unit(np.cross(ref, t)); U = np.cross(t, S)
    a = np.linspace(0, TAU, sides + 1); ring_ = S[:, None] * np.cos(a)[None, :, None] + U[:, None] * (np.sin(a) * squash)[None, :, None]; P0 = path[:, None] + ring_ * r[:, None, None]
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]); around = repeat * max(1, round(TAU * r.max() / repeat)); uv = np.stack(np.broadcast_arrays(a[None] / TAU * around, s[:, None]), -1)
    k, q = len(path), sides + 1; i = np.arange(k - 1)[:, None] * q; j = np.arange(sides)[None]; tri = np.concatenate([np.stack([i + j, i + j + 1, i + q + j + 1], -1).reshape(-1, 3), np.stack([i + j, i + q + j + 1, i + q + j], -1).reshape(-1, 3)])
    c = A(col, float); c = np.repeat(c[:, None], q, 1).reshape(-1, 3) if c.ndim == 2 else c
    g = Geo(P0.reshape(-1, 3), tri, ring_.reshape(-1, 3), c, uv=uv.reshape(-1, 2)); d.add(g, layer, uv="own", solid=solid, small=small, longest=2.4)
    return path


def bark_colour(p, base, hand_seed):
    """Moss climbs the shaded side of a trunk (north and west), the foot is damp and dark."""
    n = fbm(p * 0.7, 3, hand_seed)[:, None]; c = np.asarray(base) * (1 + 0.16 * n); return c


def trunk(x, z, r, top, seed, roots=5, lean=(0.0, 0.0), spread=2.3, col=None, wave=0.35, rtop=0.42):
    """The bole with its roots like walls. Returns at(y): its middle there, and rad(y): how thick."""
    hand = Hand(seed); base = lowest([(x + dx, z + dz) for dx in (-2, 0, 2) for dz in (-2, 0, 2)]) - 0.5; y0 = ground(x, z); col = hand.pick(BARKS) if col is None else col; H = top - y0
    pa, pb = hand.u(0, TAU), hand.u(0, TAU)
    at = lambda y: A([x + lean[0] * max(0, (y - y0)) / H + wave * math.sin((y - y0) / 7.0 + pa) * min(1, max(0, y - y0) / 6), y, z + lean[1] * max(0, (y - y0)) / H + wave * math.sin((y - y0) / 8.3 + pb) * min(1, max(0, y - y0) / 6)])
    rad = lambda y: r * (rtop + (1 - rtop) * (1 - min(1.0, max(0.0, (y - y0) / H))) ** 0.8)
    if isinstance(roots, int):
        th = np.sort((hand.u(0, TAU) + np.arange(roots) * TAU / roots + hand.u(-0.35, 0.35, roots)) % TAU)
    else:   # where they are to be, in degrees
        th = np.sort(np.radians(roots) % TAU); roots = len(th)
    amp = r * spread * hand.u(0.7, 1.15, roots); hi = hand.u(0.9, 1.9, roots) * (0.7 + 0.5 * r)
    aa = np.unique(np.round(np.concatenate([(th[:, None] + A([-0.42, -0.2, -0.085, 0, 0.085, 0.2, 0.42])[None]).ravel() % TAU, np.linspace(0, TAU, 14, endpoint=False)]), 3)); aa = aa[np.concatenate([[True], np.diff(aa) > 0.045])]; aa = np.append(aa, aa[0] + TAU)
    ys = np.concatenate([[base], y0 + A([0.0, 0.3, 0.7, 1.2, 1.8, 2.6, 3.6]), np.linspace(y0 + 5, top, max(3, int(H / 2.6)))]); P0 = np.empty((len(ys), len(aa), 3)); C = np.empty_like(P0)
    for i, y in enumerate(ys):
        up = max(0.0, y - y0); R = np.full(len(aa), rad(y))
        for k in range(roots):
            dth = np.abs((aa - th[k] + math.pi) % TAU - math.pi); w = 0.13 + 0.16 * min(1, up / hi[k]); R = R + amp[k] * math.exp(-(up / hi[k]) ** 1.35) * np.exp(-(dth / w) ** 1.6)
        c = at(y); P0[i] = np.stack([c[0] + np.sin(aa) * R, np.full(len(aa), y), c[2] + np.cos(aa) * R], 1); m = fbm(np.stack([np.sin(aa) * 2 + seed, np.full(len(aa), y * 0.35), np.cos(aa) * 2], 1), 3, seed)
        shade_ = np.clip(0.5 - 0.5 * np.cos(aa - 0.6), 0, 1) * np.exp(-up / 6.0) * np.clip(m * 1.6 + 0.6, 0, 1)
        C[i] = mix(col * (0.86 + 0.14 * min(1, up / 2.5)), MOSS * 0.85, np.clip(shade_ * 0.85, 0, 0.8)) * (1 + 0.12 * m[:, None])
    P0[:, -1] = P0[:, 0]; gu = np.gradient(P0, axis=0); Q = np.concatenate([P0[:, -2:-1], P0, P0[:, 1:2]], 1); gv = Q[:, 2:] - Q[:, :-2]; n = unit(np.cross(gv, gu)); around = 1.5 * max(2, round(TAU * r * 1.15 / 1.5)); uv = np.stack(np.broadcast_arrays((aa - aa[0])[None] / TAU * around, ys[:, None]), -1)
    k, q = len(ys), len(aa); i = np.arange(k - 1)[:, None] * q; j = np.arange(q - 1)[None]; tri = np.concatenate([np.stack([i + j, i + j + 1, i + q + j + 1], -1).reshape(-1, 3), np.stack([i + j, i + q + j + 1, i + q + j], -1).reshape(-1, 3)])
    d.add(Geo(P0.reshape(-1, 3), tri, n.reshape(-1, 3), np.clip(C, 0, 1).reshape(-1, 3), uv=uv.reshape(-1, 2)), "bark", uv="own", small=False, longest=2.6)
    # what he bumps into: ten sides, straight up, and the roots as low walls that run out
    a = np.arange(10) * TAU / 10; hs = [base, y0 + 1.4, y0 + 4.0, y0 + 0.5 * (H + 4), top]; pts = []
    for y in hs:
        c = at(y); R = rad(y) * (1.12 if y < y0 + 1.5 else 1.0); pts.append(np.stack([c[0] + np.sin(a) * R, np.full(10, y), c[2] + np.cos(a) * R], 1))
    S = np.concatenate(pts); f = []
    for i in range(len(hs) - 1):
        for j in range(10):
            j2 = (j + 1) % 10; f += [(i * 10 + j, i * 10 + j2, i * 10 + 10 + j2), (i * 10 + j, i * 10 + 10 + j2, i * 10 + 10 + j)]
    f += [(len(S) - 10 + 0, len(S) - 10 + j, len(S) - 10 + j + 1) for j in range(1, 9)]; d.solid(Geo(S, f, np.concatenate([np.stack([np.sin(a), a * 0, np.cos(a)], 1)] * len(hs)), (1, 1, 1)), "wood", SMOOTH)
    for k in range(roots):
        u = A([math.sin(th[k]), 0, math.cos(th[k])]); v = A([u[2], 0, -u[0]]); far = r + amp[k] * 0.86; h1 = hi[k] * 0.95; c = at(y0); c[1] = 0; w = 0.17; gy = ground(*(flat(c + u * far))); low = min(gy, y0) - 0.5
        q = [c + u * r * 0.7 + UP * (y0 + h1), c + u * far + UP * (gy + 0.05), c + u * far + UP * low, c + u * r * 0.7 + UP * low]; pts = A([p + v * w for p in q] + [p - v * w for p in q]); f = [(0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6), (0, 4, 5), (0, 5, 1), (1, 5, 6), (1, 6, 2)]
        nn = A([v] * 4 + [-v] * 4); g = Geo(pts, f, nn, (1, 1, 1)); g.t = A(f); fn = np.cross(pts[g.t[:, 1]] - pts[g.t[:, 0]], pts[g.t[:, 2]] - pts[g.t[:, 0]]); cen = pts.mean(0); bad = (fn * (pts[g.t].mean(1) - cen)).sum(1) < 0; g.t[bad] = g.t[bad][:, ::-1]; d.hard.append((g.p, g.t, 1 + SMOOTH))
    return at, rad


def limb(at, rad, y, yaw, length, rise, r, hand, bend=0.12, col=None, sides=9, end=0.35, walk=None, layer="bark"):
    """One big arm of a tree, from the bole at height y. walk: how wide he may walk on it."""
    u = ahead(yaw); v = A([u[2], 0, -u[0]]); s = np.linspace(0, 1, 8); k0 = hand.u(0, TAU); b = hand.g(bend); p0 = at(y) + u * rad(y) * 0.3; col = hand.pick(BARKS) if col is None else col
    path = p0 + u * (s[:, None] * length) + UP * (rise * s ** (1.0 if walk else 1.35))[:, None] + v * (length * b * np.sin(s * 2.6)[:, None]) + UP * (0.0 if walk else 0.25) * np.sin(s * 7 + k0)[:, None] * s[:, None]
    rr = r * (1 + (end - 1) * s ** 0.8) * (1 + 0.35 * np.exp(-(s * length / 0.9) ** 2)); cc = np.stack([mix(col, MOSS, 0.25 + 0.2 * math.sin(q * 9 + k0)) for q in s]); tube(path, rr, sides, cc, layer)
    if walk:
        top = path + UP * (rr * 0.93)[:, None]; tread(top[1:], walk, 0.2)
        return path, rr, top
    return path, rr, None


def cards(lumps, hand, size=1.25, dens=1.0, cols=LEAVES, low=-0.35, sway=0.35, layer="cloth"):
    """Leaves over soft lumps [(middle, (rx, ry, rz)), ...]: twigs of them that lie like tiles, bright on top, lit as one rounded crown."""
    import kit
    CUT = getattr(kit, "CUT", {}); names = [n for n in ("leaves_a", "leaves_b") if n in CUT]; geos = {n: [] for n in names}; soft = []
    for m, R in lumps:
        m, R = A(m, float), A(R, float); area = 4 * math.pi * (R[0] * R[1] * R[2]) ** (2 / 3); n = max(8, int(area / (size * size) * 1.55 * dens)); i = np.arange(n) + 0.5; y = 1 - (1 - low) * i / n * 1.0; f = i * math.pi * (3 - math.sqrt(5)) + hand.u(0, TAU); s = np.sqrt(np.maximum(0, 1 - y * y)); D = np.stack([np.sin(f) * s, y, np.cos(f) * s], 1)
        for q in D:
            k = 1 + hand.g(0.1); p = m + q * R * k; nrm = unit(q / R); out = unit(nrm * 0.75 + UP * 0.45 + A([hand.g(0.22), hand.g(0.12), hand.g(0.22)])); down = unit(q * [1, 0, 1] * 1.0 - UP * 0.55 + A([hand.g(0.35), 0, hand.g(0.35)])); down = unit(down - out * (down @ out)); side = np.cross(down, out); sz = size * hand.u(0.8, 1.2)
            tone = hand.tone(hand.pick(cols), 0.10) * (0.72 + 0.34 * max(0, q[1])); shade_n = unit(q * 0.8 + UP * 0.35)
            if names:
                nm = hand.pick(names); u0, v0, u1, v1, wm, hm = CUT[nm][:6]; w, h = sz * wm / max(wm, hm) * 1.15, sz * 1.15; rows = 2
                P0 = A([[p - down * h * 0.5 + down * h * t_ + side * w * e - out * (0.18 * h * (t_ - 0.35) ** 2 * 2 + 0.10 * w * (abs(e) * 2) ** 2) for e in (-0.5, 0.5)] for t_ in np.linspace(0, 1, rows + 1)]); uv = A([[(u0 + (u1 - u0) * (e + 0.5), v1 + (v0 - v1) * (1 - t_) if v0 < v1 else v0) for e in (-0.5, 0.5)] for t_ in np.linspace(0, 1, rows + 1)])
                g = sheet(P0, tone, uv=uv); g.n = np.tile(out, (len(g.p), 1)); g.wind_up(); g.n = np.tile(shade_n, (len(g.p), 1)); geos[nm].append(g)
            else:
                k = 6; pts, tri, nn, cc = [], [], [], []
                for j in range(k):
                    a = (j - (k - 1) / 2) * 0.42 + hand.g(0.12); L = sz * (0.62 - 0.05 * abs(j - 2.5)); dd = unit(down * math.cos(a) + side * math.sin(a) - out * hand.u(0.05, 0.35)); ss = unit(np.cross(dd, out)); o = p - down * sz * 0.28 + side * (j - 2.5) * 0.05 * sz; w = L * 0.26; b = len(pts)
                    pts += [o, o + dd * L * 0.45 + ss * w - out * 0.02, o + dd * L - out * 0.12 * L, o + dd * L * 0.45 - ss * w - out * 0.02]; tri += [(b, b + 1, b + 2), (b, b + 2, b + 3)]; nn += [shade_n] * 4; c = tone * hand.u(0.86, 1.14); cc += [c * 0.8, c, c * 1.12, c]
                soft.append(Geo(pts, tri, nn, np.clip(A(cc), 0, 1)))
    for nm, gs in geos.items():
        if gs:
            d.add(join(gs), layer, mat="cut", uv="own", both=True, sway=sway, small=False, longest=9)
    if soft:
        d.add(join(soft), layer, both=True, sway=sway, small=False, longest=9)


def crown(at, rad, y0, y1, reach, hand, arms=6, lumps=None, cols=LEAVES, skip=None, size=1.32, dens=1.0, flat_=0.62, first=None):
    """The arms and leaves over a bole: arms leave it between y0 and y1 and end in lumps of leaves. skip(yaw, y): True where there must be air (a view, a zip)."""
    L = []; a0 = hand.u(0, TAU) if first is None else first
    for i in range(arms):
        f = i / max(1, arms - 1); y = y0 + (y1 - y0) * f; yaw = a0 + i * 2.4 + hand.g(0.15); ln = reach * (1.0 - 0.45 * f) * hand.u(0.85, 1.1)
        if skip and skip(yaw, y):
            continue
        path, rr, _ = limb(at, rad, y, yaw, ln, ln * hand.u(0.35, 0.6), rad(y) * 0.62, hand, sides=7, end=0.22)
        tip = path[-1]; w = 2.0 + 0.24 * reach * hand.u(0.8, 1.15); L.append((tip + UP * 0.5, (w, w * flat_, w)))
        mid_ = path[5]; e = hand.g(0.8); v = A([math.cos(yaw), 0, -math.sin(yaw)]); q = mid_ + v * (1.8 + e) * (1 if i % 2 else -1) + UP * 1.0; tube([mid_, (mid_ + q) / 2 + UP * 0.25, q], [rr[5] * 0.6, rr[5] * 0.4, 0.05], 5, hand.pick(BARKS)); L.append((q + UP * 0.4, (w * 0.8, w * 0.8 * flat_, w * 0.8)))
    top = at(y1 + 1.2); w = 2.3 + 0.2 * reach; L.append((top + UP * 1.6, (w, w * 0.7, w)))
    if lumps:
        L += lumps
    if skip:
        L = [q for q in L if not skip(math.atan2(q[0][0] - at(y1)[0], q[0][2] - at(y1)[2]), q[0][1])]
    cards(L, hand, size, dens, cols)
    return L


def lianas(tips, hand, n=5, long=(3, 7)):
    for i in range(n):
        p = A(hand.pick(tips), float) + A([hand.g(0.8), 0, hand.g(0.8)]); L = hand.u(*long); k = hand.u(0, TAU); path = [p + A([0.16 * math.sin(k + t * 3), -L * t, 0.16 * math.cos(k * 1.7 + t * 2.4)]) for t in np.linspace(0, 1, 6)]
        line3(path, 0.022, hand.pick(BARKS) * 0.8, 5)


# ---------------------------------------------------------------- huts
def cone(c, r, y0, y1, off, k=1.0, wob=0.05, ph=0.0, belly=0.0):
    """A crooked hat as a surface: u round it, v from the eave up. off: how far its tip has slid."""
    def S(u, v):
        u, v = np.broadcast_arrays(A(u, float), A(v, float)); a = u * TAU; v = np.clip(v, 0.0, 1.0); R = r * (1 - v) ** k * (1 + wob * np.sin(3 * a + ph) + wob * 0.6 * np.sin(5 * a + 1.3 * ph)) + 0.03 + belly * np.sin(v * math.pi); m = v ** 1.2
        return np.stack([c[0] + off[0] * m + np.sin(a) * R, y0 + (y1 - y0) * v + 0.05 * np.sin(2 * a + ph) * (1 - v), c[1] + off[1] * m + np.cos(a) * R], -1)
    return S


def hat(S, hand, kind="thatch", courses=6, sides=12, tint=None):
    """A roof over S: straw, shingles or old tin. He can stand on it where it is not too steep."""
    from places import thatch
    if kind == "thatch":
        gs = thatch(hand, S, courses, tooth=0.2, thick=0.12, hang=0.38, seed=hand.next(), moss=0.35)
        for g in gs:
            sw = g.w[:, 0] * 0.5; up = np.array([0, 1, 0.0]); d.add(g, "thatch", along=None, both=True, sway=sw, small=False)
    elif kind == "shingle":
        slope_ = float(np.linalg.norm(S(0.0, 0.92) - S(0.0, 0.0))); n = max(5, int(slope_ / 0.3))
        for i in range(n):
            v0, v1 = i / n * 0.97, min(0.995, (i + 1.55) / n * 0.97); R = np.linalg.norm(S(A([0.0, 0.5]), A([v0, v0]))[0] - S(A([0.0, 0.5]), A([v0, v0]))[1]) / 2; m = max(5, int(TAU * R / 0.24)); gs = []
            for j in range(m):
                u0, u1 = (j + hand.u(-0.06, 0.06) + 0.5 * (i % 2)) / m, (j + 0.93 + 0.5 * (i % 2)) / m; e = hand.u(-0.02, 0.03); q = S(A([u0, u1, u1, u0]) % 1.0, A([max(0, v0 - e)] * 2 + [v1] * 2)); n_ = unit(np.cross(q[1] - q[0], q[3] - q[0])); n_ = n_ if n_[1] > 0 else -n_
                lift = A([0.05, 0.05, 0.012, 0.012])[:, None] * n_; top, bot = q + lift, q + lift - n_ * 0.03; c = hand.tone(hand.pick(WOODS), 0.13); pts = np.concatenate([top, bot]); gs.append(Geo(np.concatenate([top, bot[[0, 1]], top[[0, 1]]]), [(0, 1, 2), (0, 2, 3), (4, 5, 7), (4, 7, 6)], np.concatenate([np.tile(n_, (4, 1)), np.tile(unit(q[0] - q[3]), (4, 1))]), c))
            d.add(join(gs), "timber", along=UP, small=False, longest=9)
        u, v = np.meshgrid(np.linspace(0, 1, sides + 1), np.linspace(0, 1, 5)); P0 = S(u, v) - UP * 0.05; g = sheet(P0, DARKWOOD[0]); d.add(g, "planks", both=True, small=False)
        tip = S(0.0, 1.0); d.add(lathe([(0.16, -0.18), (0.13, 0.05), (0.05, 0.22), (0.0, 0.5)], 8, hand.pick(WOODS)).at(*tip), "timber", along=UP, small=True)
    else:
        m = sides * 2
        for j in range(m):   # sheets of tin that got what was over from somewhere
            u = np.linspace(j / m, (j + 1.16) / m, 3); v = np.linspace(-0.02, 0.985, 6); P0 = S(u[None] % 1.0 if j == m - 1 else u[None], v[:, None]) + UP * (0.012 * (j % 2) + 0.015); c = hand.tone(tint if tint is not None else hand.pick([lin("#e9e2d2"), lin("#c9d6cf"), lin("#e2c6a8")]), 0.08); g = sheet(P0, c); g.n = np.where(g.n[:, 1:2] < 0, -g.n, g.n); d.add(g, "tin", along=S(u[1], 0.9) - S(u[1], 0.1), both=True, small=False)
    u, v = np.linspace(0, 1, sides + 1)[:-1], A([0.0, 0.5, 0.97]); U, V = np.meshgrid(u, v); T = S(U, V) + UP * 0.05; B = S(U, V) - UP * 0.14; n = sides; P0 = np.concatenate([T.reshape(-1, 3), B.reshape(-1, 3)]); f = []; k = 3 * n
    for i in range(2):
        for j in range(n):
            j2 = (j + 1) % n; a, b, c_, e = i * n + j, i * n + j2, (i + 1) * n + j2, (i + 1) * n + j; f += [(a, b, c_), (a, c_, e), (k + a, k + c_, k + b), (k + a, k + e, k + c_)]
    for j in range(n):
        j2 = (j + 1) % n; f += [(j, k + j2, j2), (j, k + j, k + j2)]
    f += [(2 * n, 2 * n + j, 2 * n + j + 1) for j in range(1, n - 1)]; g = Geo(P0, f, np.concatenate([np.tile(UP, (k, 1)), np.tile(-UP, (k, 1))]), (1, 1, 1)); f = A(f); fn = np.cross(P0[f[:, 1]] - P0[f[:, 0]], P0[f[:, 2]] - P0[f[:, 0]]); up_ = np.arange(len(f)); mid_ = P0[f].mean(1); cen = P0.mean(0)
    want = np.where((f < k).all(1), 1.0, np.where((f >= k).all(1), -1.0, 0.0)); sgn = np.where(want != 0, fn[:, 1] * want, ((mid_ - cen) * [1, 0, 1] * fn).sum(1)); f[sgn < 0] = f[sgn < 0][:, ::-1]
    d.hard.append((P0, f, {"thatch": 6, "shingle": 1}.get(kind, 2)))


def hut(cx, cz, y, r, sides, h, door, hand, cols=WOODS, layer="timber", roof="thatch", tip=1.9, over=0.6, off=None, windows=(), trim=None, half=False, wide=0.17, floor=True, a0=None, tint=None):
    """A round house that is not quite round. door: the yaw its door looks. windows: yaws. Its walls lean out a little, its hat sits askew."""
    a0 = door + math.pi / sides if a0 is None else a0; off = (hand.g(0.35), hand.g(0.35)) if off is None else off; low = ring(cx, cz, r, sides, a0, 0.02, hand); high = ring(cx + off[0] * 0.25, cz + off[1] * 0.25, r * 1.07, sides, a0, 0.02, hand); trim = hand.pick(DARKWOOD) if trim is None else trim
    ang = lambda a, b: abs((a - b + math.pi) % TAU - math.pi)
    for i in range(sides):
        A0, B0, A1, B1 = low[i], low[(i + 1) % sides], high[i], high[(i + 1) % sides]; m = (A0 + B0) / 2; look = math.atan2(m[0] - cx, m[1] - cz); L = np.linalg.norm(B0 - A0); n = max(3, int(round(L / wide))); is_door = ang(look, door) < math.pi / sides + 0.02; win = any(ang(look, w) < math.pi / sides for w in windows); out = ahead(look)
        P0 = lambda f, g: A([mix(mix(A0, B0, f), mix(A1, B1, f), g)[0], y + h * g, mix(mix(A0, B0, f), mix(A1, B1, f), g)[1]])
        hole = None
        if is_door:
            w = min(1.0, L - 0.24) / L / 2; hole = (0.5 - w, 0.5 + w, -0.01, 2.12 / h)
        elif win:
            w = min(0.62, L - 0.3) / L / 2; hole = (0.5 - w, 0.5 + w, 0.95 / h, 1.75 / h)
        for k in range(n):
            f = (k + 0.5) / n; spans = [(0.0, 1.0)]
            if hole and hole[0] - 0.3 / n < f < hole[1] + 0.3 / n:
                spans = [s for s in ((0.0, hole[2]), (hole[3], 1.0)) if s[1] - s[0] > 0.02]
            for g0, g1 in spans:
                p, q = P0(f, g0) - UP * (0.04 if g0 == 0 else 0), P0(f, g1) + UP * (hand.u(0, 0.05) if g1 == 1 else 0); wood(p, q, L / n - 0.008, 0.045 + hand.u(0, 0.012), hand.tone(hand.pick(cols), 0.09), layer, up=out, small=False)
        for f in (0.0,):   # corner posts, and a band at the foot and under the eave
            log(P0(f, 0) - UP * 0.1, P0(f, 1.02), 0.065, trim, hand, sides=6, segs=2, wob=0.02, small=False)
        for g in (0.015, 0.975):
            if not (is_door and g < 0.5):
                p, q = P0(0, g) + out * 0.045, P0(1, g) + out * 0.045; wood(p, q, 0.11, 0.05, trim, small=False)
        if hole:
            f0, f1, g0, g1 = hole; fr = lambda f, g: P0(f, g) + out * 0.03
            for (a, b) in (((f0, max(0, g0)), (f0, g1)), ((f1, max(0, g0)), (f1, g1)), ((f0, g1), (f1, g1))) + ((((f0, g0), (f1, g0)),) if g0 > 0 else ()):
                wood(fr(*a), fr(*b), 0.09, 0.12, trim, up=out, small=False)
            if g0 > 0:
                mm = (f0 + f1) / 2; wood(fr(mm, g0), fr(mm, g1), 0.03, 0.05, trim, up=out, small=True); wood(fr(f0, (g0 + g1) / 2), fr(f1, (g0 + g1) / 2), 0.03, 0.05, trim, up=out, small=True)
                pane = quad(fr(f0, g0) - out * 0.02, fr(f1, g0) - out * 0.02, fr(f1, g1) - out * 0.02, fr(f0, g1) - out * 0.02, lin("#cfe3df")); d.add(pane, "cloth", mat="glass", both=True, glow=0.7, small=False)
        # what he bumps into
        for f0, f1, g0, g1 in ([(0, 1, 0, 1)] if not is_door else [(0, hole[0], 0, 1), (hole[1], 1, 0, 1), (hole[0], hole[1], hole[3], 1)]):
            p = [P0(f0, g0), P0(f1, g0), P0(f1, g1), P0(f0, g1)]; pts = A([q + out * 0.04 for q in p] + [q - out * 0.06 for q in p]); f = A([(0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6), (3, 2, 6), (3, 6, 7), (0, 5, 1), (0, 4, 5), (0, 3, 7), (0, 7, 4), (1, 6, 2), (1, 5, 6)]); cen = pts.mean(0); fn = np.cross(pts[f[:, 1]] - pts[f[:, 0]], pts[f[:, 2]] - pts[f[:, 0]]); bad = (fn * (pts[f].mean(1) - cen)).sum(1) < 0; f[bad] = f[bad][:, ::-1]; d.hard.append((pts, f, 1))
    S = cone((cx, cz), r * 1.07 + over, y + h - 0.16 - over * 0.12, y + h + tip, off, 0.92, 0.035, hand.u(0, TAU)); hat(S, hand, roof, courses=max(4, int((r + tip) * 1.3)), sides=max(8, sides), tint=tint)
    for i in range(sides):   # rafters: seen from inside and under the eave
        a = a0 + i * TAU / sides; p = S((a / TAU) % 1.0, 0.02) - UP * 0.13; q = S((a / TAU) % 1.0, 0.93) - UP * 0.10; log(p, q, 0.04, trim, hand, sides=5, segs=2, wob=0.02, small=True)
    if floor:
        g = prism(low, y - 0.02, y + 0.03, (1, 1, 1)); d.add(g, "floor", lin("#e4cfae"), along=ahead(door), small=False)
    return S


# ================================================================ Trädtopparna
def polar(c, pts, inner=None):
    """A deck's outline from (yaw in degrees, metres) round a trunk. inner: it stops short of a full round, and goes back along the bole at this radius."""
    P0 = [(c[0] + math.sin(math.radians(a)) * r, c[1] + math.cos(math.radians(a)) * r) for a, r in pts]
    if inner:
        a1, a0 = pts[-1][0], pts[0][0]
        P0 += [(c[0] + math.sin(math.radians(a)) * inner, c[1] + math.cos(math.radians(a)) * inner) for a in np.linspace(a1, a0, 9)]
    return A(P0, float)


def edge(name, to, back=0.0):
    """Where one leaves a deck on the way to a place: (x, y, z) on its rim."""
    c, y, poly = FACES[name]; o = TREES[name][0] if name in TREES else c; o = A(o, float); t = A(to, float) - o; u = unit(t); best = 0
    v = A([-u[1], u[0]])
    for i in range(len(poly)):
        a, b = poly[i] - o, poly[(i + 1) % len(poly)] - o; da, db = a @ v, b @ v
        if (da < 0) != (db < 0):
            q = ((a + (b - a) * da / (da - db)) @ u); best = max(best, q)
    p = o + u * (best - back)
    return A([p[0], y, p[1]])


def rim_rail(poly, y, hand, gaps, n_outer=None, **k):
    """A railing along a deck's rim, open where one leaves it: gaps [(x, z, half width)]."""
    m = len(poly) if n_outer is None else n_outer - 1
    for i in range(m):
        a, b = A(poly[i]), A(poly[(i + 1) % len(poly)]); L = np.linalg.norm(b - a); u = (b - a) / L; spans = [(0.0, L)]
        for gx, gz, w in gaps:
            q = A([gx, gz]) - a; s = q @ u; off = abs(q @ A([-u[1], u[0]]))
            if off < 0.75:
                out = []
                for p, r in spans:
                    if s + w <= p or s - w >= r:
                        out.append((p, r)); continue
                    if s - w - p > 0.3:
                        out.append((p, s - w))
                    if r - s - w > 0.3:
                        out.append((s + w, r))
                spans = out
        for p, r in spans:
            q0, q1 = a + u * p, a + u * r; inward = A([0, 0]); rail([(q0[0], y, q0[1]), (q1[0], y, q1[1])], hand, **k)


def struts(c, at, rad, y, poly, hand, n=6, drop=2.2, reach=0.78):
    """Knees from the bole out to the rim, under the floor."""
    o = A(c, float)
    for i in range(n):
        a = i * TAU / n + 0.3 + hand.g(0.12); u = A([math.sin(a), math.cos(a)]); v = A([-u[1], u[0]]); best = 0
        for j in range(len(poly)):
            p, q = poly[j] - o, poly[(j + 1) % len(poly)] - o; da, db = p @ v, q @ v
            if (da < 0) != (db < 0):
                best = max(best, (p + (q - p) * da / (da - db)) @ u)
        if best < 1.8:
            continue
        e = o + u * best * reach; p0 = at(y - drop - 0.12 * best) + A([u[0], 0, u[1]]) * rad(y - drop) * 0.8
        log(p0, (e[0], y - 0.26, e[1]), 0.085, hand.tone(hand.pick(BARKS), 0.08), hand, sides=7, segs=2, wob=0.03, small=False)


def wood_stair(foot, head, wide, hand, cols=WOODS, rails=(1, 1), rise=0.19):
    """A straight stair of planks from foot to head (middles, x y z). Returns the points of it."""
    foot, head = A(foot, float), A(head, float); f = (head - foot) * [1, 0, 1]; L = np.linalg.norm(f); u = f / L; side = A([u[2], 0, -u[0]]); H = head[1] - foot[1]; n = max(2, int(round(H / rise))); way = [foot]
    for sg in (-1, 1):
        wood(foot + side * sg * (wide / 2 - 0.05) - UP * 0.25, head + side * sg * (wide / 2 - 0.05) - UP * 0.17, 0.06, 0.26, hand.tone(hand.pick(DARKWOOD), 0.08), small=False)
    for i in range(1, n):
        p = foot + u * L * i / n + UP * H * i / n; e = p + u * L / n * 0.5
        wood(e - side * (wide / 2 + 0.03) - UP * 0.025, e + side * (wide / 2 + 0.03) - UP * 0.025, L / n + 0.05, 0.05, hand.tone(hand.pick(cols), 0.1), small=False); q = A([[*flat(p - side * wide / 2)], [*flat(p + side * wide / 2)], [*flat(p + side * wide / 2 + u * (L / n + 0.03))], [*flat(p - side * wide / 2 + u * (L / n + 0.03))]]); d.solid(prism(q, p[1] - 0.14, p[1]), "wood"); way.append(e)
    way.append(head)
    for sg, on in zip((-1, 1), rails):
        if on:
            rail([foot + side * sg * (wide / 2 + 0.02), head + side * sg * (wide / 2 + 0.02)], hand, 0.95, 1.4)
    return way


TREES = {}


def tree(name, c, r, top, seed, roots, y_deck, **k):
    at, rad = trunk(c[0], c[1], r, top, seed, roots=roots, **k); TREES[name] = (A(c, float), at, rad); return at, rad


def village():
    H = Hand(11)
    kitchen(); workshop(); stump(); library(); middle(); washing(); swing_tree(); lookout(); garden(); sleepers()
    hanging(); square(); stream(); railings(); treetop_route(); d.named("tradtopparna", "Trädtopparna", -205.0, -180.0, 60, "They were only going to stay the summer. That was nine summers ago.")


def kitchen():
    h = Hand(21); c = (-222.0, -166.0); y = 22.0; at, rad = tree("A", c, 0.85, 36.0, 21, [290, 340, 35, 82, 122], y, lean=(0.5, -0.4))
    out = [(150, 4.0), (168, 4.4), (190, 4.8), (212, 5.6), (229, 6.7), (246, 8.0), (262, 8.4), (280, 8.2), (298, 6.8), (318, 5.2), (345, 4.4)]; poly = np.concatenate([polar(c, out), polar(c, [(345, 2.25), (320, 2.25)]), polar(c, [(a, 0.7) for a in np.linspace(320, 150, 9)])]); deck("A", poly, y, math.radians(262), h); struts(c, at, rad, y, poly, h, 7)
    way, last = spiral(c[0], c[1], 0.86, 2.15, ground(-221.2, -167.4), y, math.radians(147), 1, h, rise=0.26, tread_deg=165 / 10.5); FACES["A_stair"] = way
    crown(at, rad, 29.0, 34.5, 6.2, h, 6, first=0.4)
    # the kitchen, with its door to the bole and its chimney out through the roof
    hc = (c[0] - 5.35, c[1] - 0.7); S = hut(hc[0], hc[1], y, 1.95, 9, 2.35, math.radians(88), h, [lin("#e9c9a0"), lin("#dcb890"), lin("#f0d8b6")], roof="shingle", tip=1.7, windows=[math.radians(q) for q in (330, 210, 270)], off=(-0.35, 0.15))
    x, z = hc; d.put("stove", (x - 1.15, y + 0.03, z + 0.75), math.radians(130), 0.92); d.put("table_wood", (x - 0.55, y + 0.03, z - 1.05), math.radians(200), 0.72); d.put("shelf_goods_a", (x + 0.35, y + 0.03, z + 1.72), math.radians(190), 0.78); d.put("fruit_bowl", (x - 0.5, y + 0.57, z - 1.05), 0.3); d.put("lamp_hang", (x - 0.1, y + 3.1, z), 0, 0.9, "#e0a63a"); d.lamp((x - 0.1, y + 2.2, z), power=0.9)
    d.put("chimney_c", (x - 1.0, y + 2.9, z + 0.8), 0.4); d.put("bucket", (x + 1.0, y + 0.03, z - 1.15), 0.8, tint="#7db4cc"); d.put("basket_fruit", (hc[0] + 2.4, y, hc[1] + 1.5), 0.5); d.put("pot_herbs", (hc[0] + 2.2, y, hc[1] - 1.7), 1.4); d.put("rug_round", (x + 0.2, y + 0.035, z - 0.1), 0.5, 0.85)
    d.put("table_wood", (c[0] - 1.95, y, c[1] + 2.78), math.radians(-8), 0.95); d.put("bench_wood", (c[0] - 1.88, y, c[1] + 3.46), math.radians(-10)); d.put("bench_wood", (c[0] - 2.02, y, c[1] + 2.08), math.radians(-6)); d.put("cups", (c[0] - 1.6, y + 0.7, c[1] + 2.75), 0.4); d.put("bottles", (c[0] - 2.4, y + 0.7, c[1] + 2.84), 1.4)
    d.put("lantern_hang", tuple(at(y) + A([-1.0, 2.35, 1.2])), 0.3); d.lamp(tuple(at(y) + A([-1.0, 1.9, 1.2])), power=1.0); d.put("lantern_hang", tuple(at(y) + A([-1.2, 2.3, -2.2])), 1.3); d.lamp(tuple(at(y) + A([-1.2, 1.85, -2.2])), power=0.7)
    d.spot("tree_kitchen_eat1", "eat", (c[0] - 2.1, y + 0.45, c[1] + 3.42), math.radians(170)); d.spot("tree_kitchen_eat2", "eat", (c[0] - 1.75, y + 0.45, c[1] + 2.05), math.radians(-8)); d.spot("tree_kitchen_cook", "work", (x - 0.45, y + 0.03, z + 0.4), math.radians(305)); d.spot("tree_kitchen_lean", "lean", (c[0] - 4.4, y, c[1] + 2.9), math.radians(330))
    # up without the stair: a net from the ground on the side of the square
    a, b = [A(polar(c, [(q, r)])[0]) for q, r in ((322, 5.02), (341, 4.5))]; net((a[0], y - 0.02, a[1]), (b[0], y - 0.02, b[1]), y - min(ground(*a), ground(*b)) + 0.1, h, out=(math.sin(math.radians(331)) * 1.0, 0, math.cos(math.radians(331)) * 1.0))
    FACES["A_net"] = (a, b)


def workshop():
    h = Hand(22); c = (-217.0, -188.0); y = 25.5; at, rad = tree("B", c, 0.8, 38.0, 22, [20, 80, 150, 215, 290], y, lean=(-0.6, -0.5))
    out = [(5, 3.9), (28, 3.6), (52, 3.6), (75, 3.6), (100, 3.7), (125, 3.9), (146, 4.2), (175, 4.2), (205, 5.2), (228, 7.2), (244, 8.6), (262, 7.9), (280, 7.9), (296, 8.2), (318, 5.6), (345, 4.1)]; poly = polar(c, out); deck("B", poly, y, math.radians(90), h, holes=[(c[0], c[1], 0.78)]); struts(c, at, rad, y, poly, h, 8)
    crown(at, rad, 31.5, 37.0, 5.8, h, 6, first=1.3)
    # the shed, open to the bole: somebody was going to build a canoe and has got half way
    x0, x1, z0, z1 = c[0] - 7.4, c[0] - 3.4, c[1] - 1.55, c[1] + 2.05; cols = [lin("#c9d8d0"), lin("#b7cbc4"), lin("#dbe4da")]
    for (a, b, holes) in (((x0, z1), (x0, z0), [(1.2, 2.2, 1.0, 1.7)]), ((x0, z0), (x1, z0), []), ((x1, z1), (x0, z1), [(1.4, 2.6, 1.0, 1.7)])):
        a, b = A(a), A(b); L = np.linalg.norm(b - a); u = (b - a) / L; n = int(L / 0.19); yy = math.atan2(-u[1], u[0]); out_ = A([-(-u[1]), 0, -(u[0])])
        for i in range(n):
            q = a + u * (i + 0.5) * L / n; s = (i + 0.5) * L / n; spans = [(0.0, 2.5)]
            for ha, hb, ya, yb in holes:
                if ha < s < hb:
                    spans = [(0.0, ya), (yb, 2.5)]
            for p, r in spans:
                wood((q[0], y + p, q[1]), (q[0], y + r + (hand_u(h) if r > 2.4 else 0), q[1]), L / n - 0.01, 0.04, h.tone(h.pick(cols), 0.09), "painted", up=(u[1], 0, -u[0]))
        d.solid(prism([a, b, b + A([u[1], -u[0]]) * 0.08, a + A([u[1], -u[0]]) * 0.08], y, y + 2.5), "wood")
    for x in (x0, x1):
        for z in (z0, z1):
            log((x, y - 0.1, z), (x, y + (2.95 if x == x1 else 2.45), z), 0.075, h.pick(DARKWOOD), h, small=False); d.block(x - 0.08, x + 0.08, y, y + 2.4, z - 0.08, z + 0.08, "wood", SMOOTH)
    q = [(x0 - 0.35, y + 2.42, z1 + 0.4), (x1 + 0.7, y + 3.05, z1 + 0.4), (x1 + 0.7, y + 3.05, z0 - 0.4), (x0 - 0.35, y + 2.42, z0 - 0.4)]; n = 8
    for i in range(n):
        f0, f1 = i / n, (i + 1.12) / n; e = lambda a, b, f: mix(A(a), A(b), min(1.0, f)); g = quad(e(q[0], q[3], f0), e(q[1], q[2], f0), e(q[1], q[2], f1), e(q[0], q[3], f1), h.tone(h.pick([lin("#dfe6e0"), lin("#e9d2b8"), lin("#cfdcd6")]), 0.07)); g.p += UP * 0.012 * (i % 2); d.add(g, "tin", along=(1, 0.15, 0), both=True, small=False)
    for f in (0.02, 0.5, 0.98):
        wood(mix(A(q[0]), A(q[3]), f) - UP * 0.07, mix(A(q[1]), A(q[2]), f) - UP * 0.07, 0.07, 0.1, h.pick(DARKWOOD), small=False)
    pts = A([*q, *[A(p) - UP * 0.12 for p in q]]); f = A([(0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6), (0, 4, 5), (0, 5, 1), (1, 5, 6), (1, 6, 2), (2, 6, 7), (2, 7, 3), (3, 7, 4), (3, 4, 0)]); fix(pts, f); d.hard.append((pts, f, 2)); FACES["B_roof"] = (x0, x1, z0, z1, y + 2.42, y + 3.05)
    half_canoe((c[0] - 5.2, y, c[1] + 0.3), h); d.put("tool_box", (c[0] - 3.9, y, c[1] - 1.1), 0.4); d.put("paint_tins", (c[0] - 6.9, y, c[1] - 1.0), 1.2); d.put("oars", (c[0] - 6.0, y, z0 + 0.06), 0); d.put("lamp_hang", (c[0] - 5.0, y + 2.75, c[1] + 0.2), 0, 0.85, "#3f9c90"); d.lamp((c[0] - 5.0, y + 1.9, c[1] + 0.2), power=1.0)
    d.put("crate_long", (c[0] + 0.6, y, c[1] - 2.9), math.radians(12)); d.put("rope_coil", (c[0] + 2.3, y, c[1] - 1.6), 0.4); d.put("barrel_half", (c[0] - 1.6, y, c[1] - 3.2), 0); d.put("broom", (x1 + 0.03, y, z1 - 0.3), math.radians(90))
    d.spot("tree_work", "work", (c[0] - 4.2, y, c[1] + 0.5), math.radians(265)); d.spot("tree_work_sit", "sit", (c[0] + 0.6, y + 0.6, c[1] - 2.9), math.radians(190)); d.spot("tree_work_lean", "lean", (c[0] + 2.6, y, c[1] + 1.9), math.radians(60))
    d.put("lantern_hang", tuple(at(y) + A([1.3, 2.35, 1.0])), 0.9); d.lamp(tuple(at(y) + A([1.3, 1.9, 1.0])), power=0.8)


def hand_u(h):
    return h.u(0.0, 0.08)


def fix(p, f):
    """Turn the faces of a convex thing to the outside."""
    cen = p.mean(0); fn = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]]); bad = (fn * (p[f].mean(1) - cen)).sum(1) < 0; f[bad] = f[bad][:, ::-1]


def half_canoe(p, h):
    """On two horses: keel, seven ribs, and planks only on one side yet."""
    x, y, z = p; n = 9; st = np.linspace(-1, 1, n); sec = lambda t, a: A([x + t * 1.95, y + 0.78 + 0.30 * abs(t) ** 3 - 0.30 * math.cos(a) * (1 - t * t) ** 0.6 + 0.02, z + 0.42 * math.sin(a) * (1 - t * t) ** 0.55])
    line = [sec(t, 0) for t in st]; d.add(sweep(line, box_profile(0.05, 0.07, 0.01), WOODS[2]), "timber", along=(1, 0, 0), small=False)
    for t in np.linspace(-0.86, 0.86, 9):
        d.add(sweep([sec(t, a) for a in np.linspace(-1.75, 1.75, 11)], box_profile(0.028, 0.02, 0.004), WOODS[0]), "timber", along=(0, 0, 1), small=False)
    for sg, m in ((1, 9), (-1, 4)):
        for i in range(m):
            a0, a1 = 0.06 + i * 0.185, 0.06 + (i + 0.96) * 0.185; P0 = A([[sec(t, sg * a) + A([0, -0.012 * math.cos(a), 0.012 * math.sin(a) * sg]) for a in (a0, a1)] for t in np.linspace(-0.98, 0.98, 13)]); d.add(sheet(P0, h.tone(h.pick(WOODS), 0.1)), "timber", along=(1, 0, 0), both=True, small=False)
    for sg in (-1, 1):
        d.add(sweep([sec(t, sg * 1.75) for t in np.linspace(-1, 1, 11)], box_profile(0.035, 0.05, 0.008), WOODS[1]), "timber", along=(1, 0, 0), small=False)
    for t in (-1.05, 1.05):
        for sg in (-1, 1):
            log((x + t + 0.18, y, z + sg * 0.42), (x + t, y + 0.5, z + sg * 0.12), 0.03, DARKWOOD[0], h, sides=5, small=True); log((x + t - 0.18, y, z + sg * 0.42), (x + t, y + 0.5, z + sg * 0.12), 0.03, DARKWOOD[0], h, sides=5, small=True)
        wood((x + t, y + 0.5, z - 0.5), (x + t, y + 0.5, z + 0.5), 0.07, 0.07, DARKWOOD[1], small=True)
    d.block(x - 1.85, x + 1.85, y, y + 0.95, z - 0.36, z + 0.36, "wood")


def stump():
    """What the lightning left of the tenth. The top is a floor now."""
    h = Hand(23); c = (-204.0, -178.0); y = 24.0; at, rad = tree("M", c, 0.75, y - 0.2, 23, [10, 95, 170, 260], y, lean=(0.2, 0.1), rtop=0.8); poly = ring(c[0], c[1], 1.95, 9, 0.2, 0.05, h); deck("M", poly, y, math.radians(50), h); struts(c, at, rad, y, poly, h, 5, 1.5)
    d.put("lantern_stand", (c[0] - 0.9, y, c[1] - 1.3), 0.3); d.lamp((c[0] - 0.9, y + 0.3, c[1] - 1.3), power=0.5)
    ladder((c[0] - 1.1, ground(c[0] - 1.1, c[1] - 1.75), c[1] - 1.75), (c[0] - 0.98, y, c[1] - 1.62), math.radians(28), h)


def library():
    h = Hand(24); c = (-191.0, -168.0); y = 25.2; at, rad = tree("C", c, 0.92, 40.0, 24, [40, 100, 165, 235, 310], y, lean=(0.5, 0.7))
    out = [(0, 4.0), (22, 4.7), (40, 6.8), (56, 7.9), (74, 7.7), (92, 6.0), (108, 4.6), (125, 4.4), (155, 4.0), (190, 3.9), (225, 4.1), (240, 4.1), (270, 3.9), (305, 4.3), (335, 4.6)]; poly = polar(c, out); deck("C", poly, y, math.radians(0), h, holes=[(c[0], c[1], 0.9)]); struts(c, at, rad, y, poly, h, 8, 2.6)
    crown(at, rad, 32.0, 38.5, 6.6, h, 7, first=2.2)
    hc = (c[0] + 4.45, c[1] + 2.35); S = hut(hc[0], hc[1], y, 2.15, 10, 2.9, math.radians(242), h, [lin("#d98c5f"), lin("#cf7d52"), lin("#e39b70")], layer="painted", roof="thatch", tip=2.6, windows=[math.radians(q) for q in (20, 120, 170, 310)], off=(0.55, -0.3), trim=CREAM * 0.9)
    x, z = hc; d.put("shelf_goods_b", (x + 1.55, y + 0.03, z + 0.75), math.radians(245), 0.95); d.put("shelf_goods_b", (x + 0.2, y + 0.03, z + 1.75), math.radians(185), 0.9); d.put("armchair", (x + 0.55, y + 0.03, z - 1.05), math.radians(300), 0.85, "#3f9c90"); d.put("rug_round", (x - 0.1, y + 0.035, z), 0.2, 1.1); d.put("books", (x - 0.75, y + 0.03, z + 1.2), 0.7); d.put("lamp_hang", (x, y + 3.4, z), 0, 0.9, "#e0694c"); d.lamp((x, y + 2.5, z), power=1.1); d.put("picture_c", (x + 1.75, y + 1.6, z - 0.7), math.radians(290))
    d.put("guitar", (c[0] + 1.6, y, c[1] + 3.0), math.radians(200)); d.put("chair_wicker", (c[0] + 0.7, y, c[1] + 3.1), math.radians(170)); d.put("books", (c[0] - 0.3, y, c[1] + 3.3), 0.3); d.put("record_player", (c[0] - 2.6, y + 0.45, c[1] + 2.6), math.radians(140)); d.put("crate", (c[0] - 2.6, y, c[1] + 2.6), math.radians(140)); d.put("hammock", (c[0] + 0.2, y + 1.5, c[1] - 2.45), math.radians(4)); log((c[0] + 1.75, y, c[1] - 2.6), (c[0] + 1.72, y + 1.75, c[1] - 2.58), 0.06, BARKS[0], h, small=False); log((c[0] - 1.35, y, c[1] - 2.35), (c[0] - 1.32, y + 1.75, c[1] - 2.33), 0.06, BARKS[1], h, small=False)
    d.spot("tree_hammock", "hammock", (c[0] + 0.2, y, c[1] - 1.7), math.radians(180)); d.spot("tree_guitar", "sit", (c[0] + 0.7, y + 0.42, c[1] + 3.1), math.radians(170), note="guitar"); d.spot("tree_books", "stand", (x + 0.7, y + 0.03, z + 0.5), math.radians(60)); d.spot("tree_library_talk", "talk", (c[0] - 2.2, y, c[1] + 1.2), math.radians(250), note="library")
    d.put("lantern_hang", tuple(at(y) + A([-1.4, 2.5, 0.6])), 0.9); d.lamp(tuple(at(y) + A([-1.4, 2.05, 0.6])), power=0.9)
    a, b = [polar(c, [(q, r)])[0] for q, r in ((309, 4.3), (331, 4.55))]; low = min(ground(*a), ground(*b)); net((a[0], y - 0.02, a[1]), (b[0], y - 0.02, b[1]), y - low + 0.1, h, out=(math.sin(math.radians(320)), 0, math.cos(math.radians(320))))


def middle():
    h = Hand(25); c = (-178.0, -175.0); y = 26.4; at, rad = tree("I", c, 0.7, 36.0, 25, [30, 110, 190, 280], y, lean=(0.3, 0.3)); poly = ring(c[0], c[1], 2.0, 8, 0.3, 0.04, h); deck("I", poly, y, math.radians(130), h, holes=[(c[0], c[1], 0.7)]); struts(c, at, rad, y, poly, h, 5, 1.6)
    crown(at, rad, 31.5, 35.0, 5.4, h, 5, first=0.2)


def washing():
    h = Hand(26); c = (-166.0, -186.0); y = 28.5; at, rad = tree("D", c, 0.8, 41.0, 26, [15, 95, 175, 240, 310], y, lean=(0.6, 0.5))
    out = [(0, 3.7), (35, 4.3), (62, 5.8), (90, 6.4), (112, 5.8), (140, 4.3), (180, 3.7), (218, 3.6), (255, 3.6), (290, 3.8), (312, 3.9), (335, 3.7)]; poly = polar(c, out); deck("D", poly, y, math.radians(90), h, holes=[(c[0], c[1], 0.78)]); struts(c, at, rad, y, poly, h, 7)
    crown(at, rad, 37.0, 40.5, 6.0, h, 6, first=0.9)
    y2 = 32.2; up = polar(c, [(120, 2.9), (145, 3.2), (175, 3.4), (205, 3.6), (225, 3.6), (250, 3.4), (275, 3.0), (292, 2.8)], 0.68); deck("D2", up, y2, math.radians(205), h); TREES["D2"] = TREES["D"]
    for q, r in ((128, 2.7), (165, 3.05), (262, 3.0)):
        p = polar(c, [(q, r)])[0]; log((p[0], y - 0.1, p[1]), (p[0], y2 - 0.2, p[1]), 0.08, h.pick(BARKS), h, small=False); d.block(p[0] - 0.09, p[0] + 0.09, y, y2 - 0.2, p[1] - 0.09, p[1] + 0.09, "wood", SMOOTH)
    a, b = [polar(c, [(q, r)])[0] for q, r in ((279, 2.98), (293, 2.8))]; a, b = polar(c, [(291, 2.82)])[0], polar(c, [(291, 1.0)])[0]; n = A([math.sin(math.radians(21)), 0, math.cos(math.radians(21))]); net((a[0], y2 - 0.02, a[1]), (b[0], y2 - 0.02, b[1]), y2 - y - 0.1, h, out=n, slack=0.06); FACES["D_net"] = (a, b, n)
    # washing, a tub, a tin roof over it
    e = lambda q, r, yy=y: (*polar(c, [(q, r)])[0][:1], yy, polar(c, [(q, r)])[0][1])
    p = e(62, 5.3); q = e(118, 5.0); log((p[0], y, p[2]), (p[0], y + 2.1, p[2]), 0.05, BARKS[0], h, small=False); log((q[0], y, q[2]), (q[0], y + 2.1, q[2]), 0.05, BARKS[1], h, small=False); m = (A(p) + A(q)) / 2; d.put("washing_line_b", (m[0], y + 2.0, m[2]), math.atan2(-(q[2] - p[2]), q[0] - p[0]), float(np.linalg.norm(A(p) - A(q)) / 5.0)); d.put("washing_line_c", (m[0] - 1.5, y + 2.05, m[2] - 0.1), math.atan2(-(q[2] - p[2]), q[0] - p[0]) + 0.06, float(np.linalg.norm(A(p) - A(q)) / 5.2))
    d.put("barrel_half", e(20, 2.9), 0.2, 1.25); d.put("bucket", e(33, 2.6), 0.9, tint="#e0a63a"); d.put("basket", e(75, 3.4), 0.6); d.put("shower", e(345, 2.7), math.radians(165)); d.put("stool", e(5, 2.2), 0.4); d.put("lantern_hang", tuple(at(y) + A([1.2, 2.4, 1.0])), 0.9); d.lamp(tuple(at(y) + A([1.2, 1.95, 1.0])), power=0.9)
    d.spot("tree_washing", "work", e(80, 3.9), math.radians(85)); d.spot("tree_washing_lean", "lean", e(330, 3.3), math.radians(330))
    f = e(90, 6.35); wood_stair((f[0] + 5.4, ground(f[0] + 5.4, f[2] + 1.4) + 0.02, f[2] + 1.4), (f[0] + 0.02, y, f[2] + 0.05), 1.1, h); FACES["D_foot"] = (f[0] + 5.6, f[2] + 1.45)


def swing_tree():
    h = Hand(27); c = (-184.0, -209.0); y = 31.6; at, rad = tree("E", c, 0.8, 43.5, 27, [60, 135, 200, 285, 345], y, lean=(-0.5, 0.4))
    out = [(10, 3.4), (38, 3.6), (60, 3.5), (100, 3.3), (140, 3.4), (185, 3.5), (225, 3.6), (262, 3.7), (278, 3.7), (320, 3.5)]; poly = polar(c, out); deck("E", poly, y, math.radians(38), h, holes=[(c[0], c[1], 0.8)]); struts(c, at, rad, y, poly, h, 6)
    crown(at, rad, 38.0, 43.0, 5.8, h, 6, first=3.6)
    d.put("bench_wood", (c[0] - 0.6, y, c[1] - 2.5), math.radians(8)); d.put("telescope_tripod", (c[0] + 1.6, y, c[1] - 1.9), math.radians(20)); d.spot("tree_swing_sit", "sit", (c[0] - 0.6, y + 0.45, c[1] - 2.5), math.radians(8)); d.spot("tree_swing_wait", "stand", (c[0] - 1.5, y, c[1] + 2.0), math.radians(40))
    d.put("lantern_hang", tuple(at(y) + A([-0.6, 2.4, 1.4])), 0.2); d.lamp(tuple(at(y) + A([-0.6, 1.95, 1.4])), power=0.8)
    g = polar(c, [(150, 3.4)])[0]; q = polar(c, [(150, 4.0)])[0]; ladder((q[0], ground(*q), q[1]), (g[0], y, g[1]), math.radians(150 + 180), h)


def lookout():
    h = Hand(28); c = (-203.0, -209.0); y = 34.5; at, rad = tree("F", c, 1.0, 57.0, 28, [5, 70, 140, 215, 285], y, lean=(0.2, 0.3), wave=0.18, rtop=0.45)
    out = [(0, 3.4), (45, 3.6), (75, 3.7), (98, 3.7), (135, 3.6), (180, 4.6), (205, 5.6), (232, 5.4), (255, 4.0), (300, 3.5)]; poly = polar(c, out); deck("F", poly, y, math.radians(0), h, holes=[(c[0], c[1], 1.0)]); struts(c, at, rad, y, poly, h, 7, 2.4)
    south = lambda yaw, yy: abs((yaw - 0.05 + math.pi) % TAU - math.pi) < 0.62 and yy < 55
    crown(at, rad, 47.5, 55.5, 6.8, h, 8, first=1.2, skip=south)
    y2 = 46.5; r0 = rad(40) + 0.02; way, last = spiral(c[0], c[1], r0, r0 + 1.2, y, y2, math.radians(78), 1, h, rise=0.25); FACES["F_stair"] = way; la = math.degrees(last) + 9
    up = polar(c, [(la + q, r) for q, r in ((0, 2.3), (25, 2.6), (60, 2.7), (95, 2.8), (118, 3.3), (150, 3.5), (172, 3.0), (188, 2.3))], rad(y2) * 0.9); deck("F2", up, y2, math.radians(la + 90), h); TREES["F2"] = TREES["F"]; n = 8; rim_rail(up, y2, h, [], n, ropes=True); FACES["F2_a"] = la
    # the nest: a big basket on the south side, over everything
    yb = 50.6; m = at(yb); bc = A([m[0] - 0.35, m[2] + 2.05]); poly = ring(bc[0], bc[1], 1.45, 9, 0.35, 0.03, h); deck("nest", poly, yb, math.radians(90), h, thick=0.045); FACES["nest_c"] = bc
    for i in range(9):   # woven: withies in and out of the stakes
        a, b = poly[i], poly[(i + 1) % 9]; look = math.atan2((a + b)[0] / 2 - bc[0], (a + b)[1] / 2 - bc[1]); low = abs((look + 0.1 + math.pi) % TAU - math.pi) < 0.4; back = abs((look - math.radians(270) + math.pi) % TAU - math.pi) < 0.42
        if back:
            continue
        hi = 0.26 if low else 0.95
        for k in range(int(hi / 0.085)):
            bow = 0.035 * (1 if (k + i) % 2 else -1); p, q = A([a[0], yb + 0.05 + k * 0.085, a[1]]), A([b[0], yb + 0.05 + k * 0.085, b[1]]); mid_ = (p + q) / 2 + ahead(look, 0.04 + bow); line3([p + ahead(look, 0.02 - bow * 0.5), mid_, q + ahead(look, 0.02 - bow * 0.5)], 0.026, h.tone(h.pick(BARKS[:2] + WOODS[:2]), 0.12), 4)
        log((a[0], yb - 0.2, a[1]), (a[0], yb + hi + 0.1, a[1]), 0.03, BARKS[1], h, sides=5, small=False); guard([(a[0], yb, a[1]), (b[0], yb, b[1])], hi, 0.08)
    for i in (1, 3, 5, 7):
        p = poly[i]; log(at(yb - 2.4) + A([(p[0] - m[0]) * 0.18, 0, 0.4]), (p[0], yb - 0.22, p[1]), 0.07, BARKS[0], h, small=False)
    k = min(range(9), key=lambda i: abs((math.atan2((poly[i] + poly[(i + 1) % 9])[0] / 2 - bc[0], (poly[i] + poly[(i + 1) % 9])[1] / 2 - bc[1]) - math.radians(270) + math.pi) % TAU - math.pi)); p = (poly[k] + poly[(k + 1) % 9]) / 2; w = unit(p - bc); q = p + w * 0.1; foot, head = A([q[0] + w[0] * 0.05, y2, q[1] + w[1] * 0.05]), A([q[0], yb, q[1]]); ladder(foot, head, math.atan2(-w[0], -w[1]), h, 0.46); FACES["nest_ladder"] = (foot, head, w)
    d.put("telescope_tripod", (bc[0] + 0.75, yb, bc[1] + 0.25), math.radians(30), 0.9); d.put("lantern_hang", (bc[0] - 0.6, yb + 2.3, bc[1] - 1.1), 0.2); d.lamp((bc[0] - 0.6, yb + 1.85, bc[1] - 1.1), power=0.8)
    d.spot("tree_nest", "photo", (bc[0] - 0.2, yb, bc[1] + 0.3), math.radians(-8), note="The nest. From here everybody is small and nobody is in a hurry"); d.spot("tree_nest_lean", "lean", (bc[0] + 0.7, yb, bc[1] + 0.75), math.radians(35))
    # a keeper's bunk on the lower deck
    hc = (c[0] - 2.5, c[1] - 3.1); hut(hc[0], hc[1], y, 1.55, 8, 2.15, math.radians(40), h, [lin("#5d8f86"), lin("#6fa198"), lin("#4f7f77")], layer="painted", roof="tin", tip=1.2, over=0.45, windows=[math.radians(q) for q in (130, 220, 310)], off=(-0.2, -0.25), trim=CREAM * 0.9, tint=lin("#e8a27c")); d.put("bed", (hc[0] - 0.35, y + 0.03, hc[1] - 0.3), math.radians(130), 0.8); d.put("lantern_stand", (hc[0] + 0.7, y + 0.03, hc[1] - 0.7), 0.4); d.lamp((hc[0] + 0.3, y + 1.6, hc[1]), power=0.7)
    g = polar(c, [(320, 3.5)])[0]; q = polar(c, [(320, 4.1)])[0]; ladder((q[0], ground(*q), q[1]), (g[0], y, g[1]), math.radians(140), h)


def garden():
    h = Hand(29); c = (-243.0, -184.0); y = 21.5; at, rad = tree("G", c, 0.78, 35.0, 29, [25, 90, 150, 220, 300], y, lean=(-0.4, 0.4))
    out = [(0, 5.2), (25, 4.6), (49, 3.9), (70, 3.7), (110, 3.6), (150, 3.7), (172, 3.7), (205, 3.9), (240, 4.8), (270, 5.8), (300, 6.4), (330, 6.0)]; poly = polar(c, out); deck("G", poly, y, math.radians(315), h, holes=[(c[0], c[1], 0.78)]); struts(c, at, rad, y, poly, h, 7, 1.8)
    crown(at, rad, 28.5, 34.0, 5.6, h, 6, first=5.0, skip=lambda yaw, yy: abs((yaw - math.radians(300) + math.pi) % TAU - math.pi) < 0.5 and yy < 33)
    e = lambda q, r, yy=y: (float(polar(c, [(q, r)])[0][0]), yy, float(polar(c, [(q, r)])[0][1]))
    for q, r, n, w in ((282, 4.9, "tomato_bed", 285), (302, 5.3, "tomato_bed", 118), (325, 5.1, "planter_wood", 325), (350, 4.5, "planter_wood", 352), (262, 4.6, "barrel_flowers", 0), (240, 3.9, "pot_lemon", 20), (10, 3.9, "pot_herbs", 190), (316, 3.0, "pot_stack", 60), (333, 3.1, "watering_can", 200), (205, 3.2, "sack_open", 20), (220, 3.1, "pot_fern", 0)):
        d.put(n, e(q, r), math.radians(w), h.u(0.92, 1.05), {"planter_wood": "#7fb0a4"}.get(n))
    d.put("water_tank_low", e(120, 2.6), math.radians(120), 0.9); d.put("stool", e(300, 3.2), 0.4); d.put("lantern_hang", tuple(at(y) + A([-1.2, 2.3, 0.9])), 0.9); d.lamp(tuple(at(y) + A([-1.2, 1.85, 0.9])), power=0.8); d.spot("tree_garden", "work", e(292, 3.9), math.radians(290)); d.spot("tree_garden_sit", "sit", e(300, 3.2, y + 0.45), math.radians(120))
    g = polar(c, [(90, 3.62)])[0]; q = polar(c, [(90, 4.2)])[0]; ladder((q[0], ground(*q), q[1]), (g[0], y, g[1]), math.radians(270), h)


def sleepers():
    h = Hand(30); c = (-238.0, -206.0); y = 23.5; at, rad = tree("H", c, 0.85, 37.0, 30, [10, 75, 145, 230, 300], y, lean=(-0.3, -0.5))
    out = [(5, 4.2), (30, 4.0), (49, 4.0), (75, 4.6), (100, 6.2), (122, 7.2), (142, 7.0), (165, 5.2), (195, 5.6), (222, 7.2), (245, 7.0), (268, 5.0), (300, 3.8), (335, 3.8)]; poly = polar(c, out); deck("H", poly, y, math.radians(180), h, holes=[(c[0], c[1], 0.84)]); struts(c, at, rad, y, poly, h, 8, 2.4)
    crown(at, rad, 30.5, 36.0, 6.0, h, 6, first=4.1)
    e = lambda q, r: polar(c, [(q, r)])[0]
    for (q, r, w, cols, kind, tint, sz) in ((128, 4.7, 300, [lin("#e8c65c"), lin("#dcb84c"), lin("#f0d27a")], "thatch", None, 1.65), (232, 4.9, 40, [lin("#86b6c6"), lin("#78a8ba"), lin("#98c4d0")], "shingle", None, 1.6)):
        p = e(q, r); hut(p[0], p[1], y, sz, 8, 2.15, math.radians(w), h, cols, layer="painted", roof=kind, tip=1.7, over=0.5, windows=[math.radians(w + t) for t in (95, 180, 262)], trim=CREAM * 0.9); d.put("bed", (p[0] - math.sin(math.radians(w)) * 0.35, y + 0.03, p[1] - math.cos(math.radians(w)) * 0.35), math.radians(w + 90), 0.8); d.lamp((p[0], y + 1.7, p[1]), power=0.7); d.put("lantern_hang", (p[0], y + 2.3, p[1]), 0.3, 0.8)
    d.put("deck_chair_sea", (*[float(v) for v in (e(8, 3.1)[0],)], y, float(e(8, 3.1)[1])), math.radians(12)); d.put("towel_sun", (float(e(335, 2.7)[0]), y, float(e(335, 2.7)[1])), 1.2, 0.9); d.put("books", (float(e(20, 2.4)[0]), y, float(e(20, 2.4)[1])), 0.4); d.spot("tree_sleep_sit", "sit", (float(e(8, 3.1)[0]), y + 0.4, float(e(8, 3.1)[1])), math.radians(12)); d.spot("tree_sleep_lie", "lie", (float(e(335, 2.7)[0]), y, float(e(335, 2.7)[1])), 1.2)
    g = e(300, 3.8); f = A([g[0] - 5.2, g[1] + 1.6]); wood_stair((f[0], ground(*f) + 0.02, f[1]), (g[0], y, g[1]), 1.0, h); FACES["H_foot"] = f


def hanging():
    """The bridges, and all that hangs between the trees."""
    h = Hand(31); c = {k: TREES[k][0] for k in TREES}; B_ = {}
    def rope_way(a, b, drop, wide=1.15, **k):
        p, q = edge(a, c[b], 0.02), edge(b, c[a], 0.02); B_[a + b] = bridge(p, q, drop, h, wide, **k); return p, q
    rope_way("A", "B", 0.75, gone=[(0.44, 0.56)]); rope_way("A", "G", 1.0); rope_way("G", "H", 0.8); rope_way("H", "B", 0.9); rope_way("C", "I", 0.4); rope_way("E", "F", 0.5, gone=[(0.3, 0.385), (0.62, 0.70)])
    FACES["ways"] = B_
    # from the workshop one walks out along the tree's own arm, and jumps to the stump
    at, rad = TREES["B"][1:]; yaw = toward(c["B"], c["M"]); path, rr, top = limb(at, rad, 24.75, yaw, 11.0, 0.35, 0.46, h, bend=0.0, sides=11, end=0.72, walk=0.62); FACES["limb_BM"] = top
    yaw = toward(c["B"], c["F"]); path, rr, top = limb(at, rad, 24.7, yaw, 9.8, 0.5, 0.40, h, bend=0.0, sides=10, end=0.6, walk=0.55); FACES["limb_BF"] = top
    # the short way for the brave: a rope down from the lookout's lowest arm
    at, rad = TREES["F"][1:]; yaw = toward(c["F"], c["B"]); path, rr, top = limb(at, rad, 34.1, yaw, 12.6, 0.4, 0.46, h, bend=0.0, sides=10, end=0.6, walk=0.6); p = top[-1] - ahead(yaw, 0.5) - UP * 0.15; line3([p + UP * 0.2, p - UP * 5, p - UP * 9.6], 0.034, ROPE, 6); d.line("pole", p - UP * 9.6, p); FACES["rope_BF"] = p
    for k in (0.2, 0.55, 0.92):
        d.add(ball_(p - UP * 9.6 * k, 0.075), "rope", ROPE, small=True)
    # the slack line, red, tight as a string
    p, q = edge("M", c["C"], 0.1) + UP * 0.02, edge("C", c["M"], 0.1) + UP * 0.02; w = sag(p, q, 0.12, 8); d.add(sweep(w, box_profile(0.055, 0.012, 0.003), lin("#d8452f")), "cloth", along=q - p, small=False); d.line("rope", p, q); FACES["slack"] = (p, q)
    for e, o in ((p, q), (q, p)):
        u = unit((e - o) * [1, 0, 1]); line3([e, e + u * 0.9 + UP * 0.03], 0.02, IRON, 5)
    # three slices of a trunk on ropes, and the wire they hang from
    a, b = edge("I", c["D"]), edge("D", c["I"]); u = unit((b - a) * [1, 0, 1]); L = np.linalg.norm((b - a) * [1, 0, 1]); hi0, hi1 = TREES["I"][1](32.4), TREES["D"][1](34.6); line3(sag(hi0, hi1, 0.5, 8), 0.018, IRON, 5); FACES["discs"] = []
    for i in range(3):
        f = (i + 0.5) / 3; s = L * (0.115 + 0.77 * f); p = a + u * s + UP * ((b - a)[1] * (0.1 + 0.8 * f)); disc(p, 0.72, h); FACES["discs"].append(p); top = sag(hi0, hi1, 0.5, 30); k = top[np.argmin(np.hypot(top[:, 0] - p[0], top[:, 2] - p[2]))]
        for j in range(3):
            t = j * TAU / 3 + i; line3([p + A([math.sin(t) * 0.6, 0.02, math.cos(t) * 0.6]), k], 0.017, ROPE, 5)
    # out from the washing place on an arm, over the gully on a rope, into the landing on the other side
    at, rad = TREES["D"][1:]; yaw = toward(c["D"], c["E"]); path, rr, top = limb(at, rad, 31.55, yaw, 9.8, 0.3, 0.46, h, bend=0.0, sides=11, end=0.7, walk=0.65); FACES["limb_DE"] = top; o = top[-1]; u = ahead(yaw); land = o + u * 8.3; land[1] = 31.5; v = A([u[2], 0, -u[0]])
    q = [land + v * 1.35, land + u * 2.5 + v * 1.35, land + u * 2.5 - v * 1.35, land - v * 1.35]; poly = A([flat(p) for p in q]); deck("land", poly, 31.5, yaw + math.pi / 2, h); FACES["land_u"] = u
    p0, p1 = land + u * 2.5, edge("E", c["D"], 0.05); tread_boards(p0, p1, 0.95, h)
    hang = o + u * 3.75; hang[1] = 41.6; wire = sag(TREES["D"][1](40.2), TREES["E"][1](41.8), 0.2, 10); line3(wire, 0.02, IRON, 5); k = wire[np.argmin(np.hypot(wire[:, 0] - hang[0], wire[:, 2] - hang[2]))]; hang = A([hang[0], k[1], hang[2]]); end = A([hang[0], 32.9, hang[2]]); line3([hang, (hang + end) / 2, end - UP * 0.35], 0.032, ROPE, 6); d.add(ball_(end - UP * 0.2, 0.11), "rope", ROPE, small=True); d.line("swing", hang, end); FACES["swing"] = (o, hang, end, land)
    for s in (-1, 1):
        for t in (0.1, 2.4):
            p = land + u * t + v * s * 1.25; line3([p, TREES["E"][1](37.5)], 0.02, ROPE, 5)
    # the nest's zip, out over the whole village and down to the road
    bc = FACES["nest_c"]; a = A([bc[0] - 0.25, 50.6 + 2.62, bc[1] + 1.0]); b = A([-208.2, ground(-208.2, -137.0) + 2.55, -137.0]); d.line("zip", a, b); line3(sag(a, b, 0.7, 24), 0.016, IRON, 5); FACES["zip"] = (a, b); at = TREES["F"][1]; line3([a, at(53.2)], 0.016, IRON, 5)
    for i, t in enumerate((0.0, 0.25)):
        d.add(lathe([(0.0, -0.05), (0.05, -0.05), (0.06, 0), (0.05, 0.05), (0, 0.05)], 10, IRON).xf(rot_z(math.pi / 2)).at(*(a + (b - a) * (t * 0.02) - UP * 0.02)), "metal", small=True)
    zip_end(b, h); culvert(h)
    # lights and little flags from tree to tree over the square
    for (p, q) in ((TREES["A"][1](19.6) + A([1.0, 0, 0.6]), A([-206.4, 18.6, -157.2])), (A([-206.4, 18.6, -157.2]), TREES["M"][1](21.0) + A([-0.2, 0, 0.7]))):
        m = (p + q) / 2; L = np.linalg.norm((q - p) * [1, 0, 1]); w = sag(p, q, 0.9, 14); line3(w, 0.010, IRON, 4, small=False)
        for i in range(1, 14):
            d.add(ball_(w[i] - UP * 0.07, 0.045), "metal", lin("#ffd48a"), glow=1.0, small=True)
            if i % 4 == 2:
                d.lamp(tuple(w[i] - UP * 0.15), power=0.45, size=0.18)


def rot_z(a):
    return A([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1.0]])


def ball_(p, r, col=(1, 1, 1), sides=8, rings=5, squash=(1, 1, 1)):
    from places import ball
    return ball(r, A(col, float), sides=sides, rings=rings, at=tuple(p), squash=squash)


def disc(p, r, h):
    """A slice of a trunk: bark round it, rings on top."""
    n = 12; poly = ring(p[0], p[2], r, n, h.u(0, 1), 0.03, h); y = p[1]; g = prism(poly, y - 0.13, y - 0.012); d.add(g, "bark", h.pick(BARKS), along=UP, small=False); inner = p[[0, 2]] + (poly - p[[0, 2]]) * 0.95; d.add(prism(inner, y - 0.02, y), "timber", h.pick(WOODS), along=(1, 0, 0.3), small=False); d.solid(prism(poly, y - 0.15, y), "wood")


def tread_boards(a, b, wide, h):
    """A gangway: boards across two poles."""
    a, b = A(a, float), A(b, float); L = np.linalg.norm(b - a); u = (b - a) / L; v = unit(np.cross(UP, u)); n = int(L / 0.24)
    for i in range(n):
        p = a + u * L * (i + 0.5) / n; w = wide / 2 + h.u(-0.03, 0.06); wood(p - v * w - UP * 0.025, p + v * w - UP * 0.025, L / n - 0.012, 0.045, h.tone(h.pick(WOODS), 0.1), small=False)
    for s in (-1, 1):
        log(a + v * s * wide * 0.36 - UP * 0.12, b + v * s * wide * 0.36 - UP * 0.12, 0.07, h.pick(BARKS), h, small=False)
    tread([a, b], wide)


def zip_end(b, h):
    """Where the wire from the nest comes down: two timbers, a tyre, straw."""
    u = unit((b - FACES["zip"][0]) * [1, 0, 1]); v = A([u[2], 0, -u[0]]); e = b + u * 0.35; g = ground(e[0], e[2])
    for s in (-1, 1):
        p = e + v * s * 1.15; log((p[0], g - 0.6, p[2]), tuple(e + v * s * 0.12 + UP * 0.35), 0.12, BARKS[0], h, sides=9, segs=3, small=False)
    wood(e - v * 0.62 + UP * -0.25, e + v * 0.62 + UP * -0.25, 0.12, 0.14, DARKWOOD[0], small=False); line3([e, e + u * 3.4 + UP * (ground(*flat(e + u * 3.4)) - e[1])], 0.02, IRON, 5)
    d.put("fender_tyre", tuple(e - u * 0.12 - UP * 0.05), math.atan2(-u[0], -u[2]))


def culvert(h):
    """Where the stream goes under the road."""
    x, z = -213.5, -131.2; g = ground(x, z + 0.6); yaw = 0.42
    for i in range(7):
        a = math.pi * (i + 0.5) / 7; u = A([math.cos(yaw), 0, -math.sin(yaw)]); p = A([x, g - 0.15, z]) + u * math.cos(a) * 0.62 + UP * math.sin(a) * 0.62; q = A([x, g - 0.15, z]) + u * math.cos(a) * 0.92 + UP * math.sin(a) * 0.92; d.add(beam(p, q, 0.5, 0.27, h.tone(h.pick(STONES), 0.08), ch=0.02, up=(math.sin(yaw), 0, math.cos(yaw))), "rock", small=False)
    d.add(ball_((x, g - 0.1, z + 0.35), 0.62, (0.02, 0.02, 0.02)), "rock", lin("#1c1a18"), small=False)


def square():
    """The ground under the trees, where everybody meets: a fire, a long table, the fallen giant over the stream."""
    h = Hand(32); q = A([-211.5, -160.0]); G = lambda x, z, up=0.0: (float(x), float(ground(float(x), float(z))) + up, float(z))
    d.put("fire_ring", G(q[0], q[1], 0.02), 0.4); d.lamp(G(q[0], q[1], 0.5), "#ff9a42", 0.5, 2.2)
    for a, L, r in ((70, 2.6, 0.27), (165, 2.2, 0.24), (250, 2.8, 0.29), (330, 1.9, 0.25)):   # logs to sit on, worn flat on top
        a = math.radians(a); c = q + A([math.sin(a), math.cos(a)]) * 2.5; v = A([math.cos(a), -math.sin(a)]); p0, p1 = c - v * L / 2, c + v * L / 2; ya, yb = ground(*p0) + r * 0.72, ground(*p1) + r * 0.72; log((p0[0], ya, p0[1]), (p1[0], yb, p1[1]), r, h.pick(BARKS), h, sides=10, segs=3, wob=0.03, small=False)
        g = beam((p0[0], ya + r * 0.35, p0[1]), (p1[0], yb + r * 0.35, p1[1]), r * 1.3, r * 1.2, WOODS[2], ch=0.02); d.add(g, "timber", along=(v[0], 0, v[1]), small=False); d.solid(beam((p0[0], ya - 0.1, p0[1]), (p1[0], yb - 0.1, p1[1]), r * 1.6, r * 2 + 0.05, (1, 1, 1), ch=0.0001), "wood"); d.spot(f"tree_fire_{int(math.degrees(a))}", "sit", (float(c[0]), float((ya + yb) / 2 + r * 0.95), float(c[1])), a + math.pi)
    d.put("guitar", G(q[0] - 2.9, q[1] + 0.9), 2.1); d.put("cool_box", G(q[0] + 1.6, q[1] + 2.4), 0.7, tint="#7db4cc"); d.put("signpost", G(-217.6, -156.0), math.radians(60)); d.put("stone_lantern", G(-206.6, -164.6), 0.3); d.lamp(G(-206.6, -164.6, 0.95), power=0.8); d.put("stone_lantern", G(-219.8, -151.6), 0.9); d.lamp(G(-219.8, -151.6, 0.95), power=0.8)
    log(G(-206.4, -157.2, -0.4), (-206.4, 18.9, -157.2), 0.075, BARKS[1], h, small=False)
    d.spot("tree_square_talk", "talk", G(-214.6, -157.2), math.radians(80), note="forest"); d.spot("tree_square_play", "play", G(-208.0, -154.6), math.radians(200)); d.spot("tree_square_dance", "dance", G(-209.2, -162.4), math.radians(330))
    # a swing for the small ones, from an arm of the kitchen tree
    at, rad = TREES["A"][1:]; path, rr, _ = limb(at, rad, 20.2, math.radians(10), 6.4, 0.9, 0.3, h, bend=0.03, sides=8, end=0.4); p = path[5]; gy = ground(p[0], p[2]); v = A([1.0, 0, -0.15]); v = unit(v)
    for s in (-1, 1):
        line3([p + v * s * 0.28 - UP * 0.1, A([p[0], gy + 0.55, p[2]]) + v * s * 0.27], 0.016, ROPE, 5)
    wood(A([p[0], gy + 0.55, p[2]]) - v * 0.34, A([p[0], gy + 0.55, p[2]]) + v * 0.34, 0.2, 0.035, CORAL, "painted", small=True); d.spot("tree_swing_small", "play", (float(p[0]), float(gy), float(p[2] + 0.9)), math.radians(180))
    giant(h)
    for x, z, n, w, s in ((-226.4, -158.2, "crate_stack", 40, 1), (-227.9, -158.8, "barrel", 0, 1), (-214.2, -171.6, "cairn", 20, 0.8), (-197.0, -181.6, "bench_wood", 230, 1.0), (-228.6, -171.4, "sacks", 200, 0.9), (-199.6, -162.8, "bucket", 0, 1), (-218.0, -174.6, "handcart", 150, 1.0), (-209.4, -186.6, "net_heap", 60, 0.8), (-222.6, -147.2, "trail_sign", 200, 1.0)):
        d.put(n, G(x, z), math.radians(w), s)


def giant(h):
    """The tree that fell first. One runs over the stream on it, or creeps through: it is hollow."""
    a, b = A([-197.2, -152.6]), A([-211.8, -146.4]); r0, r1 = 1.05, 0.72; ya, yb = ground(*a) + r0 * 0.66, ground(*b) + r1 * 0.72; pa, pb = A([a[0], ya, a[1]]), A([b[0], yb, b[1]]); n = 9; s = np.linspace(0, 1, n)[:, None]; path = pa + (pb - pa) * s; path[:, 1] += 0.10 * np.sin(s[:, 0] * 5 + 1); r = r0 + (r1 - r0) * s[:, 0]; c = np.stack([mix(BARKS[1], MOSS, 0.35 + 0.3 * vnoise(A([q * 5, 1.0, 2.0]), 5)) for q in s[:, 0]]); tube(path, r, 16, c); tube(path, -(r - 0.16), 14, DARKWOOD[1] * 0.8)
    for e, k, sg in ((path[0], r[0], -1), (path[-1], r[-1], 1)):   # the broken ends: a ring of wood
        t = unit(path[-1] - path[0]) * sg; v = unit(np.cross(UP, t)); w = np.cross(t, v); m = 16; o = [e + (v * math.cos(q) + w * math.sin(q)) * k + t * h.u(0, 0.16) for q in np.arange(m) * TAU / m]; i_ = [e + (v * math.cos(q) + w * math.sin(q)) * (k - 0.16) + t * h.u(0, 0.1) for q in np.arange(m) * TAU / m]
        P0 = A([o + o[:1], i_ + i_[:1]]); g = sheet(P0, WOODS[1]); g.n = np.tile(t, (len(g.p), 1)); d.add(g, "timber", along=v, both=True, small=False)
    # on top a clean floor, inside another, walls between
    top = path + UP * (r * 0.90)[:, None]; tread(top, 1.05, 0.2); inside = path - UP * (r * 0.62)[:, None]; tread(inside, 0.9, 0.2); v = unit(np.cross(UP, path[-1] - path[0]))
    for sg in (-1, 1):
        w = path + v[None] * (r * 0.9)[:, None] * sg; q = sweep(w, (A([(0.08, -0.6), (0.08, 0.55), (-0.08, 0.55), (-0.08, -0.6)]), unit(A([(1.0, -1), (1, 1), (-1, 1), (-1, -1)]))), (1, 1, 1), carry=False); d.solid(q, "wood", SMOOTH)
    for i, (f, sd) in enumerate(((0.3, 1), (0.62, -1), (0.8, 1))):
        p = pa + (pb - pa) * f + v * sd * 0.8; q = p + v * sd * h.u(0.9, 1.6) + UP * h.u(0.5, 1.4); tube([p, (p + q) / 2 + UP * 0.1, q], [0.22, 0.16, 0.05], 7, BARKS[2])
    up_ = unit(path[1] - path[0]); foot = pa - up_ * 1.0
    FACES["giant"] = top
    wood_stair((float((pb + unit(pb - pa) * 2.0)[0]), float(ground(*(flat(pb + unit(pb - pa) * 2.0)))) + 0.02, float((pb + unit(pb - pa) * 2.0)[2])), tuple(top[-1]), 0.9, h, rails=(0, 0))
    # roots at the thick end, like a hand
    for i in range(7):
        t = i * TAU / 7 + 0.3; k = -up_; w = np.cross(k, v); o = pa + (v * math.cos(t) + w * math.sin(t)) * 0.8; e = o + k * h.u(0.7, 1.3) + (v * math.cos(t) + w * math.sin(t)) * h.u(0.7, 1.5); tube([o - k * 0.4, (o + e) / 2 + k * 0.15, e], [0.3, 0.18, 0.04], 7, BARKS[1] * 0.9)


STREAM = [(-157.5, -223), (-160, -216.5), (-164.5, -211.5), (-168.5, -207.5), (-172.5, -203.5), (-176, -199.5), (-179.4, -196), (-180.5, -192), (-181.4, -188), (-184.5, -185), (-188.5, -183), (-191.6, -179.6), (-193.8, -175.6), (-196.8, -172), (-200.2, -168.2), (-203, -164.4), (-204, -160), (-204, -156), (-204.4, -151.6), (-206, -147.6), (-207.6, -143.6), (-210.6, -140), (-213, -136), (-213.4, -132.4)]


def stream():
    """It comes out of the gully, stands a while in the bath, and goes under the road."""
    h = Hand(33); P0 = A(STREAM); k = 3; s = np.arange(len(P0)); q = np.linspace(0, len(P0) - 1, (len(P0) - 1) * k + 1); xz = np.stack([np.interp(q, s, P0[:, 0]), np.interp(q, s, P0[:, 1])], 1); xz[1:-1] = (xz[:-2] + 2 * xz[1:-1] + xz[2:]) / 4; y = ground(xz[:, 0], xz[:, 1]); lev = y.copy()
    for i in range(len(lev) - 2, -1, -1):   # water does not run uphill: it stands behind what is higher further down
        lev[i] = max(lev[i], lev[i + 1] + 0.004)
    lev += 0.09; t = unit(np.gradient(xz, axis=0)); v = np.stack([-t[:, 1], t[:, 0]], 1); w = 0.75 + 0.22 * np.sin(np.arange(len(xz)) * 0.9) + np.clip((lev - y - 0.12) * 1.8, 0, 2.6); FACES["stream"] = (xz, lev, w)
    for off, wd, layer, col, gloss in ((-0.055, 1.25, "rock", lin("#a99c86"), 0.9),):
        g = sheet(A([[(xz[i, 0] + v[i, 0] * w[i] * wd * e, (ground(xz[i, 0] + v[i, 0] * w[i] * wd * e, xz[i, 1] + v[i, 1] * w[i] * wd * e) + 0.03), xz[i, 1] + v[i, 1] * w[i] * wd * e) for e in (-1, -0.5, 0, 0.5, 1)] for i in range(len(xz))]), col); g.n = np.where(g.n[:, 1:2] < 0, -g.n, g.n); d.add(g, layer, gloss=gloss, small=False)
    g = sheet(A([[(xz[i, 0] + v[i, 0] * w[i] * e, lev[i] + 0.004 * math.sin(i * 2.1 + e * 3), xz[i, 1] + v[i, 1] * w[i] * e) for e in (-1.15, -0.4, 0.4, 1.15)] for i in range(len(xz))]), lin("#7fb3a8")); g.n = np.where(g.n[:, 1:2] < 0, -g.n, g.n); d.add(g, "cloth", mat="glass", both=True, gloss=1.0, small=False, cast=False)
    for i in range(len(xz)):   # stones along both banks, and a few in it
        for sg in (-1, 1):
            if h.u() < 0.8:
                c = xz[i] + v[i] * sg * (w[i] * 1.05 + h.g(0.12)) + t[i] * h.g(0.3); pebble(c, h.u(0.16, 0.42), h, lev[i])
        if h.u() < 0.3:
            c = xz[i] + v[i] * h.u(-0.6, 0.6) * w[i]; pebble(c, h.u(0.12, 0.26), h, lev[i] - 0.1)
    # the bath: flat stones laid in the hollow below the gully, a jetty of three planks
    b = A([-180.6, -192.2]); i = int(np.argmin(np.hypot(*(xz - b).T))); L = float(lev[i]); poly = ring(b[0], b[1], 3.0, 11, 0.2, 0.08, h, (0.8, 1.35)); d.add(prism(poly, L - 1.4, L - 0.34), "flag", lin("#b9c2b4"), small=False, gloss=0.6); d.solid(prism(poly, L - 1.4, L - 0.34), "stone"); g = Geo(np.concatenate([[(b[0], L, b[1])], np.stack([poly[:, 0] + (poly[:, 0] - b[0]) * 0.12, np.full(11, L), poly[:, 1] + (poly[:, 1] - b[1]) * 0.12], 1)]), [(0, 1 + j, 1 + (j + 1) % 11) for j in range(11)], UP, lin("#6fb0a6")); d.add(g, "cloth", mat="glass", both=True, gloss=1.0, small=False, cast=False)
    for j in range(22):
        a = j * TAU / 22 + h.g(0.05); c = b + A([math.sin(a) * 2.55, math.cos(a) * 4.2]); pebble(c, h.u(0.3, 0.6), h, L + 0.05, True)
    d.put("bench_wood", (b[0] - 3.9, float(ground(b[0] - 3.9, b[1] + 0.5)), b[1] + 0.5), math.radians(95)); d.put("lantern_stand", (b[0] - 3.4, float(ground(b[0] - 3.4, b[1] - 1.6)) + 0.02, b[1] - 1.6), 0.2); d.lamp((b[0] - 3.4, float(ground(b[0] - 3.4, b[1] - 1.6)) + 0.35, b[1] - 1.6), power=0.8); d.spot("tree_bath", "sit", (b[0] - 3.9, float(ground(b[0] - 3.9, b[1] + 0.5)) + 0.45, b[1] + 0.5), math.radians(95)); d.put("towel", (b[0] - 3.3, float(ground(b[0] - 3.3, b[1] + 2.6)) + 0.04, b[1] + 2.6), 0.3)
    for j in range(14):   # glow-worms over the water
        c = b + A([h.u(-3.2, 3.2), h.u(-5, 5)]); y_ = max(L, ground(*c)) + h.u(0.3, 1.8); d.add(ball_((c[0], y_, c[1]), 0.022, sides=5, rings=3), "metal", lin("#b8ff9a"), glow=1.0, small=True)
    d.lamp((b[0], L + 1.0, b[1]), "#a8f0b0", 0.12, 0.35)
    # a plank bridge where the path goes over
    c0, c1 = A([-201.6, -171.4]), A([-197.0, -168.0]); top = max(ground(*c0), ground(*c1), float(lev[int(np.argmin(np.hypot(*(xz - (c0 + c1) / 2).T)))]) + 0.3) + 0.12; tread_boards((c0[0], ground(*c0) + 0.10, c0[1]), ((c0[0] + c1[0]) / 2, top, (c0[1] + c1[1]) / 2), 1.5, h); tread_boards(((c0[0] + c1[0]) / 2, top, (c0[1] + c1[1]) / 2), (c1[0], ground(*c1) + 0.10, c1[1]), 1.5, h)


def pebble(c, r, h, level=None, solid=False):
    """A stone that stands in the ground."""
    g = ground(float(c[0]), float(c[1])); n = 6; k = h.u(0, TAU); a = np.arange(n) * TAU / n + k; P0 = []; sq = h.u(0.55, 0.85); rr = r * h.u(0.8, 1.2, n)
    for i, f in enumerate((-0.45, 0.2, 0.75)):
        w = math.sqrt(max(0.05, 1 - f * f)); P0.append(np.stack([c[0] + np.sin(a + i * 0.12) * rr * w, np.full(n, g + r * sq * f + r * 0.05) + h.g(0.05 * r, n), c[1] + np.cos(a + i * 0.12) * rr * w], 1))
    P0.append(np.tile([[c[0], g + r * sq * 1.02, c[1]]], (n, 1))); s = sheet(A(P0), h.tone(h.pick([lin("#b5aa98"), lin("#a59c8d"), lin("#c2b8a4")]), 0.12), wrap=True, flip=True); wet = 0.8 if level is not None and g < level + 0.05 else 0.1; d.add(s, "rock", gloss=wet, small=r < 0.33)
    if solid or r > 0.42:
        d.solid(prism(ring(c[0], c[1], r * 0.8, 6, k), g - 0.3, g + r * sq * 0.92), "stone")


def treetop_route():
    """Trädtopparna: up the kitchen tree, over the bridge with the hole, out on an arm, the stump, the slack line, the library, the slices, the washing, over the gully on a rope, and up to the nest."""
    c = {k: TREES[k][0] for k in TREES}; W = FACES["ways"]; Y = lambda x, z, up=0.0: (float(x), float(ground(float(x), float(z))) + up, float(z)); L = []; coins = []; gates = []
    add = lambda p, do=None: L.append((float(p[0]), float(p[1]), float(p[2]), do)); coin = lambda p, up=0.9: coins.append((float(p[0]), float(p[1]) + up, float(p[2])))
    s = A([-216.6, -171.6]); start = (*Y(*s), toward(s, (-221.2, -168.3))); d.put("route_post", (s[0] + 0.9, ground(s[0] + 0.9, s[1] - 0.9), s[1] - 0.9), math.radians(250)); d.lamp((s[0] + 0.9, ground(s[0] + 0.9, s[1] - 0.9) + 2.42, s[1] - 0.9), power=0.9); add(start[:3], "run")
    st = FACES["A_stair"]; add(Y(-219.6, -169.4)); coin(Y(-219.2, -169.8))
    for i in range(0, len(st), 3):
        add(st[i]); 
        if i % 6 == 3:
            coin(st[i])
    e = edge("A", c["B"]); add(polar3(c["A"], 158, 2.6, 22.0)); w = W["AB"]; add(w[0]); n = len(w)
    for f in (0.2, 0.40):
        p = w[int(f * (n - 1))]; add(p, "jump" if f == 0.40 else None); coin(p)
    m = w[int(0.5 * (n - 1))]; coin(m, 1.9); add(w[int(math.ceil(0.62 * (n - 1)))]); add(w[-1]); coin(w[int(0.8 * (n - 1))]); gates.append((*(w[-1] + UP * 0.9), 2.0))
    add(polar3(c["B"], 20, 2.6, 25.5)); t = FACES["limb_BM"]; q = [p for p in t if np.hypot(*(flat(p) - c["B"])) > 3.2]
    for i, p in enumerate(q):
        add(p, "jump" if i == len(q) - 1 else None)
        if i % 2 == 0:
            coin(p)
    M = FACES["M"]; mid_ = (q[-1] + A([c["M"][0], 24.0, c["M"][1]])) / 2; [coin(p, 0) for p in arc("tradtopparna", len(L) - 1) or [mid_ + UP * 1.6]]; add((c["M"][0], 24.0, c["M"][1])); a, b = FACES["slack"]; add(a)
    for f in (0.25, 0.5, 0.75):
        p = a + (b - a) * f; add(p); coin(p, 1.0)
    add(b); gates.append((*(b + UP * 0.9), 2.0)); add(polar3(c["C"], 190, 2.7, 25.2)); coin(polar3(c["C"], 185, 2.7, 25.2)); w = W["CI"]; add(w[0]); add(w[len(w) // 2]); coin(w[len(w) // 2]); add(w[-1])
    add(polar3(c["I"], 60, 1.45, 26.4)); u = unit(c["D"] - c["I"]); p = c["I"] + u * 1.8; add((p[0], 26.4, p[1]), "jump"); D_ = FACES["discs"]
    for i, p in enumerate(D_):
        add(p, "jump"); coin(p, 1.0)
    p = edge("D", c["I"], 0.6); add(p); coin(p); a, b, nn = FACES["D_net"]; m = (a + b) / 2; f = A([m[0], 28.5, m[1]]) + nn * 0.75; add(f, "climb"); coin(f, 2.4); add((m[0] - nn[0] * 0.7, 32.2, m[1] - nn[2] * 0.7)); gates.append((float(m[0]), 32.9, float(m[1]), 2.2))
    t = FACES["limb_DE"]; q = [p for p in t if np.hypot(*(flat(p) - c["D"])) > 3.0]; add(polar3(c["D"], 232, 2.4, 32.2))
    for i, p in enumerate(q):
        add(p, "swing" if i == len(q) - 1 else None)
        if i % 2 == 1:
            coin(p)
    o, hang, end, land = FACES["swing"]; [coin(p, 0) for p in arc("tradtopparna", len(L) - 1) or [end - UP * 0.3, (end + land) / 2 + UP * 0.9]]; u = FACES["land_u"]; add(land + u * 1.2); add(edge("E", c["D"], 0.4)); coin(edge("E", c["D"], 0.8)); gates.append((*(edge("E", c["D"], 0.4) + UP * 0.9), 2.2)); add(polar3(c["E"], 330, 2.4, 31.6)); w = W["EF"]; n = len(w); add(w[0])
    for f, do in ((0.27, "jump"), (0.42, None), (0.59, "jump"), (0.75, None)):
        p = w[int(round(f * (n - 1)))]; add(p, do)
        if do:
            coin(p, 1.5)
    add(w[-1]); gates.append((*(w[-1] + UP * 0.9), 2.2)); st = FACES["F_stair"]
    for i in range(0, len(st), 3):
        add(st[i])
        if i % 7 == 3:
            coin(st[i])
    foot, head, w = FACES["nest_ladder"]; p = foot + A([w[0], 0, w[1]]) * 0.5; add(polar3(c["F"], FACES["F2_a"] + 60, 1.7, 46.5)); add(p, "climb"); coin(p, 2.6); add(head - A([w[0], 0, w[1]]) * 0.55); gates.append((*(head - A([w[0], 0, w[1]]) * 0.9 + UP * 0.9), 2.0))
    a, b = FACES["zip"]; add((a[0], 50.6, a[2] - 0.35), "zip")
    for f in np.linspace(0.08, 0.94, 11):
        p = a + (b - a) * f; coin(p, -1.6 - 0.7 * 4 * f * (1 - f))
    u = unit((b - a) * [1, 0, 1]); e = b + u * 1.2; add(Y(e[0], e[2])); B = A([-208.6, -130.7]); add(Y(B[0], B[1] - 1.4)); add(Y(*B)); add(Y(B[0], B[1] + 1.4)); d.put("route_bell", Y(*B), 0.05); d.lamp(Y(B[0], B[1], 2.2), power=1.0); gates.append((*Y(B[0], B[1], 1.2), 1.5))
    d.route("tradtopparna", "Trädtopparna", "Up through the kitchen, out on a limb, over a gully. People live here, so wipe your feet.", 3, start, gates, coins, L)
    # shorter, for the brave: off the workshop's second arm to the rope, and up it to the lookout
    t = FACES["limb_BF"]; FACES["short"] = t


def polar3(c, yaw, r, y):
    p = polar(c, [(yaw, r)])[0]; return A([p[0], y, p[1]])


# ================================================================ what living there leaves behind
def nail(p, n):
    n = unit(A(n, float)); d.add(pole(A(p) - n * 0.03, A(p) + n * 0.05, 0.008, IRON, sides=4, segs=1), "metal", small=True)


def straw_hat(p, yaw, h, band=CORAL):
    """On a nail: it hangs by its crown."""
    g = lathe([(0.0, 0.10), (0.07, 0.098), (0.088, 0.07), (0.094, 0.0), (0.15, -0.012), (0.20, -0.002), (0.195, -0.016), (0.0, -0.02)][::-1], 12, h.tone(lin("#efdcab"), 0.06)); b = lathe([(0.095, 0.0), (0.096, 0.028), (0.090, 0.03)], 12, band); R = r_yaw(yaw) @ r_x(math.pi / 2 - 0.12)
    for k, m in ((g, "thatch"), (b, "cloth")):
        k.xf(R, A(p) + ahead(yaw, 0.02)); d.add(k, m, both=True, small=True)


def r_yaw(a):
    return A([[math.cos(a), 0, math.sin(a)], [0, 1.0, 0], [-math.sin(a), 0, math.cos(a)]])


def r_x(a):
    return A([[1.0, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])


def pan(p, yaw, h, r=0.13, col=None):
    """A frying pan on a nail, its bottom to the wall."""
    col = IRON * 1.2 if col is None else col; g = lathe([(0.0, 0.0), (r * 0.86, 0.0), (r, 0.035), (r * 0.985, 0.036), (r * 0.84, 0.008), (0.0, 0.008)], 12, col); g.xf(r_yaw(yaw) @ r_x(math.pi / 2), A(p) + ahead(yaw, 0.012) - UP * (r + 0.17)); d.add(g, "metal", gloss=0.5, small=True); q = A(p) + ahead(yaw, 0.03); wood(q - UP * 0.19, q - UP * 0.005, 0.022, 0.008, col, "metal", up=ahead(yaw), small=True)


def boots(p, yaw, h, col="#5d8f86"):
    """Rubber ones, by a door, one of them tired."""
    for s, t in ((-0.09, 0.0), (0.09, 0.13)):
        c = A(p, float) + A([math.cos(yaw), 0, -math.sin(yaw)]) * s; u = ahead(yaw + t); d.add(pole(c + UP * 0.02, c + UP * 0.33 + u * -0.02 * s * 20, 0.055, lin(col), sides=8, segs=2, taper=(1.0, 1.15)), "metal", gloss=0.5, small=True); d.add(beam(c - u * 0.05 + UP * 0.045, c + u * 0.17 + UP * 0.045, 0.095, 0.09, lin(col) * 0.9, ch=0.03), "metal", gloss=0.5, small=True)


def chimes(p, h, n=6):
    """Bottle necks and bits of pipe on strings."""
    p = A(p, float); d.add(lathe([(0.0, -0.008), (0.1, -0.008), (0.1, 0.008), (0.0, 0.008)], 10, WOODS[0]).at(*p), "timber", small=True); line3([p, p + UP * 0.24], 0.006, ROPE, 4, small=True)
    for i in range(n):
        a = i * TAU / n; q = p + A([math.sin(a) * 0.08, -0.05 - 0.02 * (i % 3), math.cos(a) * 0.08]); L = h.u(0.16, 0.30); line3([p + A([math.sin(a) * 0.08, 0, math.cos(a) * 0.08]), q], 0.004, ROPE, 4, small=True); d.add(pole(q - UP * L, q, 0.013, lin(h.pick(["#8fd0b8", "#d9b36a", "#b7c9d6", "#7fb7d2"])), sides=6, segs=1), "metal", gloss=1.0, small=True)


def fairy(p, q, drop, h, lamps=2, colour="#ffd48a", cols=None):
    """A string of bulbs from p to q."""
    p, q = A(p, float), A(q, float); L = float(np.linalg.norm((q - p) * [1, 0, 1])); n = max(4, int(L / 0.95)); w = sag(p, q, drop, n); line3(w, 0.010, IRON, 4, small=False); on = {int(round((i + 0.5) * n / lamps)) for i in range(lamps)}
    for i in range(1, n):
        c = lin(colour if cols is None else cols[i % len(cols)]); d.add(ball_(w[i] - UP * 0.075, 0.047, sides=7, rings=4), "metal", c, glow=1.0, small=True); d.add(pole(w[i] - UP * 0.04, w[i], 0.016, IRON, sides=5, segs=1), "metal", small=True)
        if i in on:
            d.lamp(tuple(w[i] - UP * 0.16), colour if cols is None else cols[i % len(cols)], 0.18, 0.5)


def paper_lights(p, q, drop, h, lamps=1):
    """Paper lanterns, the fair's own: several of the picture's strings end to end."""
    p, q = A(p, float), A(q, float); L = float(np.linalg.norm((q - p) * [1, 0, 1])); n = max(1, int(round(L / 2.4))); w = sag(p, q, drop, n)
    for a, b in zip(w[:-1], w[1:]):
        m = (a + b) / 2; e = b - a; l_ = float(np.linalg.norm(e * [1, 0, 1])); yaw = math.atan2(-e[2], e[0]); d.cut("lanterns", tuple(m + UP * 0.02), yaw, pin="top", wide=l_, high=0.63 * l_ / 2.4 * 1.1, turn=math.atan2(e[1], l_), glow=1.0, sway=0.12)
    for i in range(lamps):
        d.lamp(tuple(w[int((i + 0.5) * len(w) / lamps)] - UP * 0.4), "#ffb070", 0.3, 0.7)


def flags(p, q, drop, h):
    p, q = A(p, float), A(q, float); L = float(np.linalg.norm((q - p) * [1, 0, 1])); n = max(1, int(round(L / 3.0))); w = sag(p, q, drop, n)
    for a, b in zip(w[:-1], w[1:]):
        m = (a + b) / 2; e = b - a; l_ = float(np.linalg.norm(e * [1, 0, 1])); d.cut("bunting", tuple(m + UP * 0.02), math.atan2(-e[2], e[0]), pin="top", wide=l_, high=0.40, turn=math.atan2(e[1], l_), sway=0.3)


def side_of(hc, r, sides, door, w, up):
    """The wall of a hut nearest to the yaw w: (a point on its outside, the way it looks)."""
    looks = [door + math.pi / sides + (i + 0.5) * TAU / sides for i in range(sides)]; a = min(looks, key=lambda q: abs((q - w + math.pi) % TAU - math.pi)); k = r * math.cos(math.pi / sides) * 1.035 + 0.05
    return A([hc[0] + math.sin(a) * k, up, hc[1] + math.cos(a) * k]), a


def woodpile(x, z, yaw, L, H, h, r=0.075):
    """Split logs between two stakes, ends out."""
    g = float(ground(x, z)); u = A([math.cos(yaw), 0, -math.sin(yaw)]); f = ahead(yaw); rows = int(H / (r * 1.74)); n = int(L / (r * 2))
    for s in (-1, 1):
        p = A([x, g, z]) + u * s * (L / 2 + 0.05); gp = ground(p[0], p[2]); log((p[0], gp - 0.4, p[2]), (p[0] + u[0] * s * 0.05, g + H + 0.18, p[2] + u[2] * s * 0.05), 0.045, h.pick(BARKS), h, sides=6, segs=2, small=False)
    gs, ends = [], []
    for j in range(rows):
        for i in range(n - (j % 2)):
            c = A([x, g + 0.02 + r + j * r * 1.72, z]) + u * ((i + 0.5 + 0.5 * (j % 2)) * r * 2 - L / 2) + A([0, h.g(0.006), 0]); e = f * h.u(0.20, 0.25); q = r * h.u(0.86, 1.0); gs.append(pole(c - e, c + e, q, h.tone(h.pick(BARKS), 0.12), sides=7, segs=1)); a = np.arange(7) * TAU / 7; v = [c + e + (u * math.cos(t) + UP * math.sin(t)) * q * 0.94 + f * 0.004 for t in a]; ends.append(Geo(A(v), [(0, k, k + 1) for k in range(1, 6)], f, h.tone(h.pick(WOODS[:3]), 0.1)))
    d.add(join(gs), "bark", along=f, small=False, longest=9); g_ = join(ends); fn = np.cross(g_.p[g_.t[:, 1]] - g_.p[g_.t[:, 0]], g_.p[g_.t[:, 2]] - g_.p[g_.t[:, 0]]); bad = (fn @ f) < 0; g_.t[bad] = g_.t[bad][:, ::-1]; d.add(g_, "timber", small=False, longest=9)
    c = slab(-L / 2, L / 2, g - 0.3, g + rows * r * 1.72 + 0.04, -0.23, 0.23); c.xf(r_yaw(yaw), (x, 0, z)); d.solid(c, "wood")


def hoist(p, yaw, y, h):
    """How the groceries come up: an arm over the edge, a rope, a basket half way."""
    p = A([p[0], y, p[1]]); u = ahead(yaw); g = float(ground(*flat(p + u * 1.1))); log(p - u * 0.1 - UP * 0.3, p - u * 0.1 + UP * 2.2, 0.07, BARKS[0], h, sides=7, small=False); wood(p - u * 0.35 + UP * 2.05, p + u * 1.35 + UP * 2.12, 0.08, 0.11, DARKWOOD[1], small=False); wood(p - u * 0.08 + UP * 1.35, p + u * 0.75 + UP * 2.02, 0.05, 0.06, DARKWOOD[2], small=False); top = p + u * 1.2 + UP * 2.0
    d.add(lathe([(0.0, -0.03), (0.09, -0.03), (0.075, 0), (0.09, 0.03), (0.0, 0.03)], 12, WOODS[1]).xf(r_yaw(yaw) @ rot_z(math.pi / 2)).at(*(top - UP * 0.12)), "timber", small=True); b = A([top[0], g + (y - g) * 0.52, top[2]]); line3([top - UP * 0.12 + u * 0.09, b + UP * 0.75 + u * 0.05], 0.014, ROPE, 5); line3([top - UP * 0.12 - u * 0.09, p + u * 0.02 + UP * 1.0, p - u * 0.02 + UP * 0.9], 0.014, ROPE, 5); line3([p - u * 0.1 + UP * 0.9 + A([math.cos(t) * 0.085, 0.012 * t, math.sin(t) * 0.085]) for t in np.arange(0, 15, 0.9)], 0.013, ROPE, 4, small=True)
    for a in (0.6, 2.2, 3.7, 5.3):
        line3([b + UP * 0.75 + u * 0.05, b + A([math.sin(a) * 0.24, 0.3, math.cos(a) * 0.19])], 0.010, ROPE, 4, small=True)
    d.put("basket_fruit", tuple(b), yaw + 0.4); d.block(p[0] - 0.08, p[0] + 0.08, y, y + 2.2, p[2] - 0.08, p[2] + 0.08, "wood", SMOOTH)


def climber(k, y, a, h, name):
    """What climbs a bole lies close to the bark, all the way round to where one no longer sees it."""
    at, rad = TREES[k][1:]; u0, v0, u1, v1 = CUT[name][:4]; wide, high = (min(2.0 * rad(y), h.u(0.8, 1.3)), h.u(1.4, 2.5)) if name == "creeper" else (0.55, h.u(0.8, 1.2)); S_, T_ = np.meshgrid(np.linspace(0, 1, 5), np.linspace(0, 1, 5), indexing="ij"); P, N = np.zeros((5, 5, 3)), np.zeros((5, 5, 3)); lift = h.u(0, 6); up = h.u() < 0.5   # half of them climb, half of them hang; where they begin they are narrow
    for i in range(5):
        for j in range(5):
            yy = y - T_[i, j] * high; r = rad(yy); q = a + (S_[i, j] - 0.5) * wide * (0.28 + 0.72 * min(1.0, ((1 - T_[i, j]) if up else T_[i, j]) / 0.45)) / max(r, 0.3) + 0.12 * math.sin(lift + 2.0 * T_[i, j]); P[i, j] = at(yy) + ahead(q, r + 0.035 + 0.03 * abs(math.sin(lift + 2.3 * i + 1.7 * j))); N[i, j] = ahead(q, 1.0)
    g = sheet(P, (1, 1, 1), uv=np.stack([u0 + (u1 - u0) * S_, (v0 + (v1 - v0) * T_) if up else (v1 + (v0 - v1) * T_)], -1)); g.n = N.reshape(-1, 3); d.add(g, "cloth", h.tone(lin("#b4c59b") if name == "creeper" else lin("#d5dcbc"), 0.1), uv="own", mat="cut", both=True, small=True, sway=(T_ ** 1.3 * 0.12).ravel(), longest=9, cast=False)


def lived_in():
    """The small things: what hangs on the nails, what grows at the feet, who wrote what on which tree."""
    h = Hand(51); c = {k: TREES[k][0] for k in "ABCDEFGHIM"}; G = lambda x, z, up=0.0: (float(x), float(ground(float(x), float(z))) + up, float(z)); walks = A([[p[0], p[2]] for w in d.walks for p in np.concatenate([np.linspace(A(a, float), A(b, float), max(2, int(math.dist(a, b) / 0.8))) for a, b in zip(w[:-1], w[1:])])] or [[0.0, 0.0]])
    on_way = lambda x, z, k=0.8: float(np.min(np.hypot(walks[:, 0] - x, walks[:, 1] - z))) < k
    on = lambda k, y, yaw, out=0.0: (lambda at, rad: at(y) + ahead(yaw, rad(y) + out))(*TREES[k][1:]); deg = math.radians
    # ferns in the lap of the roots, thick on the shaded side; air plants and creepers up the boles; ropes round them where a floor hangs
    for k in "ABCDEFGHIM":
        at, rad = TREES[k][1:]; x, z = c[k]; r0 = rad(ground(x, z) + 1.0); y_deck = FACES[k][1]
        for i in range(26 if k != "M" else 14):
            a = h.u(0, TAU) if i % 3 else h.g(0.9) + math.pi; q = r0 + 0.45 + 2.6 * h.u() ** 1.4; px, pz = x + math.sin(a) * q, z + math.cos(a) * q
            if on_way(px, pz):
                continue
            name = h.pick(["fern", "fern", "fern", "big_leaf", "grass_a", "flowers_b", "flowers_a", "leaves_a"]); fern(G(px, pz, -0.05), h, {"big_leaf": 0.75, "fern": 1.0, "leaves_a": 0.7}.get(name, 0.85) * h.u(0.6, 1.1), n=3 if name != "big_leaf" else 2, name=name, tint=h.pick(LEAVES[:3]) * 1.5 if name == "leaves_a" else None)
        if k == "M":
            continue
        lo = ground(x, z)
        for i in range(8):   # what lives in the forks and on the bark
            y = h.pick([h.u(lo + 1.8, y_deck - 0.8), h.u(y_deck + 2.6, y_deck + 7.5)]); a = h.u(0, TAU); p = on(k, y, a, -0.06)
            for q in (-0.7, 0.0, 0.7):
                d.cut(h.pick(["fern", "fern", "fern"]) if i % 3 else "fern", tuple(p), a + q + h.g(0.15), scale=h.u(0.45, 0.85), pin="foot", lean=-h.u(0.5, 0.95), tint=h.tone(lin("#d8e6bc"), 0.1), cells=(2, 3), cast=False)
        for i in range(5):
            a = h.u(0, TAU); y = h.u(lo + 2.5, y_deck + 6.0); climber(k, y, a, h, h.pick(["creeper", "creeper", "moss_hang"]))
        for yy in (y_deck - 0.42, y_deck + 0.10):
            line3([at(yy + t * 0.0105) + ahead(t, rad(yy) + 0.022) for t in np.arange(0, 3.2 * TAU, 0.52)], 0.021, ROPE, 5)
        e = [p for p in FACES[k][2] if np.hypot(*(p - c[k])) > 1.6]
        for i in range(5):   # and hangs from the edges of the floors
            p = h.pick(e); m = p + (c[k] - p) * 0.04; hang((m[0], y_deck - 0.2, m[1]), math.atan2(m[0] - x, m[1] - z), h, h.u(0.5, 1.0), h.pick(["moss_hang", "creeper", "moss_hang"]))
    # the way in from the road: two crooked posts, a beam, a name
    a, b = A([-224.9, -140.9]), A([-221.4, -142.1]); ga, gb = ground(*a), ground(*b); top = max(ga, gb) + 3.05
    for p, g in ((a, ga), (b, gb)):
        log((p[0], g - 0.6, p[1]), (p[0] + h.g(0.06), top + 0.25, p[1] + h.g(0.06)), 0.13, h.pick(BARKS), h, sides=9, segs=4, wob=0.035, small=False, taper=(1.15, 0.85)); d.block(p[0] - 0.12, p[0] + 0.12, g - 0.4, top, p[1] - 0.12, p[1] + 0.12, "wood", SMOOTH); line3([(p[0] + math.cos(t) * 0.14, top - 0.14 + t * 0.012, p[1] + math.sin(t) * 0.14) for t in np.arange(0, 16, 0.7)], 0.018, ROPE, 5)
    u = unit(A([b[0] - a[0], 0, b[1] - a[1]])); pa, pb = A([a[0], top - 0.03, a[1]]) - u * 0.5, A([b[0], top + 0.06, b[1]]) + u * 0.55; log(pa, pb, 0.11, BARKS[0], h, sides=9, segs=5, wob=0.04, small=False); m = (pa + pb) / 2; yaw = math.atan2(-u[2], u[0]); yaw = yaw if math.cos(yaw) > 0 else yaw + math.pi
    if sign("sign_tradtopp", m - UP * 0.42 + ahead(yaw, 0.05), yaw, h, 1.35):
        for s in (-0.8, 0.8):
            line3([m + u * s, m + u * s - UP * 0.24], 0.014, ROPE, 4, small=True)
    flags(pa + u * 0.6 - UP * 0.05 - ahead(yaw, 0.1), pb - u * 0.6 - UP * 0.05 - ahead(yaw, 0.1), 0.35, h); d.put("lantern_hang", tuple(pb - u * 0.22 - UP * 0.1), 0.4); d.lamp(tuple(pb - u * 0.22 - UP * 0.55), power=0.9)
    d.put("letter_box", G(-226.6, -140.2), yaw + 0.1, 1.0, "#e0694c"); d.put("bicycle", G(-219.4, -140.6), 2.0, 1.0, "#3f9c90"); d.put("bicycle", G(-218.6, -140.2), 2.35, 1.0, "#e0a63a"); d.put("handcart", G(-228.0, -142.0), 0.9)
    # on the trees, at the height of the eye
    y = ground(*c["A"]); up = lambda k, a, e: on(k, ground(*c[k]) + e, deg(a), 0.03)
    d.cut("poster_dans", tuple(up("A", 12, 1.75)), deg(12), turn=0.04); d.cut("poster_katt", tuple(up("A", 58, 1.7)), deg(58), turn=-0.05, scale=0.9)
    for k, a, e in (("A", 12, 2.12), ("A", 58, 2.04)):
        dot(tuple(up(k, a, e)), ahead(deg(a)), 0.013, IRON * 1.5)
    straw_hat(on("A", 23.75, deg(196), 0.06), deg(196), h); d.put("wetsuit", tuple(on("A", 24.0, deg(230), 0.05)), deg(230)); nail(on("A", 24.0, deg(230)), ahead(deg(230)))
    Y = 22.0   # how tall they were, by year: on the kitchen tree
    for i, q in enumerate((0.74, 0.83, 0.97, 1.02, 1.09, 1.18, 1.27, 1.31, 1.46, 1.58, 1.66)):
        a = deg(155 + 3.2 * (i % 3)); p = on("A", Y + q, a, 0.012); s = A([math.cos(a), 0, -math.sin(a)]); wood(p - s * (0.05 + 0.02 * (i % 2)), p + s * 0.06, 0.004, 0.012, (CREAM, CORAL, SKY)[i % 3], "plaster", up=UP, small=True)
    # the kitchen: pans under the eave, herbs drying, a name over the door, the hoist
    hc = (c["A"][0] - 5.35, c["A"][1] - 0.7); p, a = side_of(hc, 1.95, 9, deg(88), deg(48), Y + 1.85); s = A([math.cos(a), 0, -math.sin(a)])
    for i, (e, r) in enumerate(((-0.38, 0.13), (-0.08, 0.10), (0.18, 0.15), (0.46, 0.085))):
        q = p + s * e; nail(q, ahead(a)); pan(q, a, h, r, (IRON * 1.2, lin("#c98a54"), IRON * 1.5, lin("#c98a54"))[i])
    p, a = side_of(hc, 1.95, 9, deg(88), deg(128), Y + 1.72); sign("sign_kok", p + ahead(a, 0.05), a, h, 0.85) or d.cut("sign_oppet", tuple(p + ahead(a, 0.05)), a, turn=0.05)
    for i in range(7):   # bunches of what they dry
        p, a = side_of(hc, 1.95, 9, deg(88), deg(8 + 0 * i), Y + 2.14); s = A([math.cos(a), 0, -math.sin(a)]); q = p + s * (i - 3) * 0.17 + ahead(a, 0.09); d.cut(h.pick(["flowers_a", "flowers_b", "grass_b", "fern"]), tuple(q), a + h.g(0.4), scale=h.u(0.4, 0.62), pin="foot", turn=math.pi + h.g(0.1), cells=(2, 3), sway=0.2, tint=h.tone(lin("#e2d6a4"), 0.12))
    hoist(polar(c["A"], [(203, 5.35)])[0], deg(203), Y, h); boots(A([hc[0] + 2.35, Y, hc[1] - 0.95]), deg(70), h); chimes(on("A", Y + 2.45, deg(100), 0.25), h)
    # strings of light: over the long table, over the square, on the reading deck, between the sleepers
    e = polar(c["A"], [(168, 4.3)])[0]; q = polar(c["A"], [(345, 4.3)])[0]; ends = []
    for p in (e, q):
        log((p[0], Y - 0.15, p[1]), (p[0], Y + 2.6, p[1]), 0.045, h.pick(BARKS), h, sides=6, segs=2, small=False); d.block(p[0] - 0.045, p[0] + 0.045, Y, Y + 2.6, p[1] - 0.045, p[1] + 0.045, "wood", SMOOTH); ends.append(A([p[0], Y + 2.55, p[1]]))
    p, a = side_of(hc, 1.95, 9, deg(88), deg(48), Y + 2.5); fairy(ends[1], p, 0.35, h, 1); fairy(ends[0], on("A", Y + 2.75, deg(120)), 0.2, h, 1)
    pole_ = A([-206.4, 18.7, -157.2]); paper_lights(pole_, on("C", 21.4, deg(300)), 1.0, h, 2); flags(on("A", 21.5, deg(100)), on("M", 23.35, deg(330)), 0.5, h)
    p = polar(c["C"], [(335, 4.5)])[0]; log((p[0], 25.0, p[1]), (p[0], 27.9, p[1]), 0.045, BARKS[1], h, sides=6, segs=2, small=False); d.block(p[0] - 0.045, p[0] + 0.045, 25.2, 27.9, p[1] - 0.045, p[1] + 0.045, "wood", SMOOTH); hc_ = (c["C"][0] + 4.45, c["C"][1] + 2.35); w, a = side_of(hc_, 2.15, 10, deg(242), deg(310), 28.0); fairy((p[0], 27.85, p[1]), w, 0.35, h, 1); fairy((p[0], 27.85, p[1]), on("C", 28.3, deg(300)), 0.35, h, 1)
    # the library
    p, a = side_of(hc_, 2.15, 10, deg(242), deg(278), 25.2 + 1.62); sign("sign_bibliotek", p + ahead(a, 0.05), a, h, 0.95); p, a = side_of(hc_, 2.15, 10, deg(242), deg(205), 25.2 + 1.5); d.cut("poster_mormor", tuple(p + ahead(a, 0.045)), a, turn=-0.03); boots(A([hc_[0] - 2.25, 25.2, hc_[1] + 0.35]), deg(250), h, "#e0a63a"); d.put("cat_bowl", (hc_[0] - 2.4, 25.2, hc_[1] - 1.9), 0.4)
    # the workshop, which says the same thing every year
    x0, x1, z0, z1 = c["B"][0] - 7.4, c["B"][0] - 3.4, c["B"][1] - 1.55, c["B"][1] + 2.05; yb = 25.5; sign("sign_verkstad", (x1 + 0.10, yb + 2.62, (z0 + z1) / 2), deg(90), h, 1.0); d.cut("poster_radio", (x0 + 0.10, yb + 1.55, z0 + 0.75), deg(90), turn=0.04); d.cut("poster_sill", ((x0 + x1) / 2 + 0.3, yb + 1.6, z1 - 0.11), math.pi, turn=-0.06)
    for i, (n_, L_) in enumerate((("saw", 0.62), ("plane", 0.3), ("mallet", 0.34), ("square", 0.36), ("chisel", 0.22), ("chisel", 0.25), ("chisel", 0.2))):   # each on its nail, on the back wall
        p = A([x0 + 0.45 + i * 0.40, yb + 1.78, z0 + 0.10]); q = p + ahead(0.0, 0.02); nail(q, (0, 0, 1))
        if n_ == "saw":
            d.add(Geo(A([q + A([-0.05, 0.02, 0.02]), q + A([0.05, 0.02, 0.02]), q + A([0.12, -L_, 0.02]), q + A([-0.02, -L_, 0.02])]), [(0, 2, 1), (0, 3, 2)], (0, 0, 1), lin("#c9ccce")), "metal", both=True, gloss=0.8, small=True); wood(q + A([-0.06, 0.05, 0.02]), q + A([0.08, 0.03, 0.02]), 0.03, 0.09, WOODS[1], up=(0, 0, 1), small=True)
        elif n_ in ("mallet", "square"):
            wood(q, q - UP * L_, 0.03, 0.03, WOODS[2], up=(0, 0, 1), small=True); wood(q - UP * L_ + A([-0.10, 0, 0.01]), q - UP * L_ + A([0.10, 0, 0.01]), 0.07, 0.10 if n_ == "mallet" else 0.03, WOODS[5], up=(0, 0, 1), small=True)
        else:
            wood(q, q - UP * L_ * 0.5, 0.032, 0.032, h.pick([CORAL, MUSTARD, WOODS[1]]), "painted", up=(0, 0, 1), small=True); wood(q - UP * L_ * 0.5, q - UP * L_, 0.022, 0.006, lin("#b9bcc0"), "metal", up=(0, 0, 1), small=True, gloss=0.7)
    for i in range(26):   # shavings under the canoe
        p = A([c["B"][0] - 5.2 + h.g(0.9), yb + 0.012, c["B"][1] + 0.3 + h.g(0.45)]); a = h.u(0, TAU); w = [p + ahead(a, 0.035 * t) + UP * (0.018 + 0.018 * math.sin(t * 2.6)) for t in range(5)]; s = A([math.cos(a), 0, -math.sin(a)]) * 0.018; d.add(sheet(A([[q - s, q + s] for q in w]), lin("#f0d9ae")), "timber", both=True, small=True)
    # the washing place, the swing, the lookout, the beds
    e = lambda k, q, r, yy: A([polar(c[k], [(q, r)])[0][0], yy, polar(c[k], [(q, r)])[0][1]]); p = on("D", 28.5 + 1.62, deg(42), 0.03); a = deg(42); s = A([math.cos(a), 0, -math.sin(a)]); wood(p - s * 0.19, p + s * 0.19, 0.03, 0.5, WOODS[4], up=UP, small=False); d.add(quad(p - s * 0.15 - UP * 0.2 + ahead(a, 0.018), p + s * 0.15 - UP * 0.2 + ahead(a, 0.018), p + s * 0.15 + UP * 0.2 + ahead(a, 0.018), p - s * 0.15 + UP * 0.2 + ahead(a, 0.018), lin("#c9dbe2")), "cloth", mat="glass", gloss=1.0, both=True, small=True); sign("sign_entaget", on("E", 31.6 + 1.75, deg(18), 0.04), deg(18), h, 0.9)
    straw_hat(on("F", 34.5 + 1.75, deg(25), 0.06), deg(25), h, TEAL); chimes(on("H", 23.5 + 2.5, deg(20), 0.3), h, 7); p = on("H", 23.5 + 1.75, deg(190), 0.05); d.cut("sign_lugn", tuple(p), deg(190), scale=0.62, turn=-0.03) if "sign_lugn" in CUT else None
    for hc2, r_, n_, door, w, cc in ((hc, 1.95, 9, 88, 330, "A"), (hc_, 2.15, 10, 242, 20, "C"), (hc_, 2.15, 10, 242, 310, "C"), ((c["F"][0] - 2.5, c["F"][1] - 3.1), 1.55, 8, 40, 220, "F")):
        yy = FACES[cc][1]; p, a = side_of(hc2, r_, n_, deg(door), deg(w), yy + 0.62); d.put("window_box", tuple(p + ahead(a, 0.02)), a, 0.78)
    for q, r, w, sz in ((128, 4.7, 300, 1.65), (232, 4.9, 40, 1.6)):
        m = polar(c["H"], [(q, r)])[0]; p, a = side_of((m[0], m[1]), sz, 8, deg(w), deg(w + 48), 23.5); boots(p + ahead(a, 0.14), a, h, h.pick(["#e0694c", "#7db4cc"]))
    m0, m1 = (polar(c["H"], [(q, r)])[0] for q, r in ((128, 4.7), (232, 4.9))); fairy(on("H", 26.6, deg(150)), side_of((m0[0], m0[1]), 1.65, 8, deg(300), deg(330), 25.6)[0], 0.3, h, 1, cols=["#ffd48a", "#ff9a7a", "#8fd8c8", "#ffe9b0"]); fairy(on("H", 26.6, deg(215)), side_of((m1[0], m1[1]), 1.6, 8, deg(40), deg(20), 25.6)[0], 0.3, h, 1, cols=["#8fd8c8", "#ffd48a", "#ff9a7a"])
    # below: the wood for the stove, what has been carried this far and no further
    woodpile(-226.8, -163.2, deg(40), 1.9, 0.95, h); woodpile(-214.2, -183.6, deg(150), 1.5, 0.8, h); d.put("crate_big", G(-224.6, -172.6), 0.5); d.put("crate", G(-223.6, -173.3), 1.2, 1.0, "#c9b08a"); d.put("water_pump", G(-219.0, -162.6), deg(60)); d.put("bucket", G(-218.5, -162.2, 0.02), 0.4); d.put("hammock_posts", G(-187.6, -196.0), deg(115)); d.spot("tree_bath_hammock", "hammock", G(-187.0, -196.6), deg(115)); d.put("barrel", G(-228.6, -165.0), 0.3)
    # dabs of paint, the way they all go
    for k, a, e in (("A", 96, 1.5), ("A", 20, 1.2), ("M", 40, 1.4), ("C", 330, 1.4), ("D", 100, 1.4), ("B", 10, 1.4), ("H", 320, 1.4), ("G", 100, 1.4)):
        dot(tuple(up(k, a, e)), ahead(deg(a)), 0.085)


def mark_jumps(line, r=0.115):
    """Where many have jumped somebody has put a dab of paint: on the edge itself."""
    for q in line:
        if len(q) > 3 and q[3] in ("jump", "swing", "zip", "dive"):
            dot((q[0], q[1] + 0.004, q[2]), UP, r)
# ================================================================ Akvedukten
def quads(list4, fabric="stone", hold=0):
    """Faces to bump into, each four corners, seen from the side their corners go against the clock."""
    P0 = A(list4, float).reshape(-1, 3); a = np.arange(len(P0) // 4) * 4; d.solid(Geo(P0, np.concatenate([np.stack([a, a + 1, a + 2], 1), np.stack([a, a + 2, a + 3], 1)]), np.tile(UP, (len(P0), 1)), (1, 1, 1)), fabric, hold)


def turned(x, z, yaw):
    """From along (s) and across (t) to the world, about (x, z)."""
    u = A([math.sin(yaw), 0, math.cos(yaw)]); v = A([u[2], 0, -u[0]])
    return lambda s, y, t: A([x, 0, z]) + u * s + v * t + UP * y


def stonecol(h, k=1.0, lo=0.10):
    return h.tone(h.pick(STONES), lo) * k


def pier(H, x, z, yaw, y0, y1, tp, wide, h, plinth=0.13, solid=True, cap=False):
    """Courses of dressed stone, their joints never over each other; wider at the foot, a band where the arch begins."""
    at = turned(x, z, yaw); u = ahead(yaw); g = min(ground(*flat(at(s, 0, t))) for s in (-tp / 2, tp / 2) for t in (-wide / 2, wide / 2)); y0 = min(y0, g - 0.4); y = y0; i = 0; top_g = max(ground(*flat(at(s, 0, t))) for s in (-tp / 2, tp / 2) for t in (-wide / 2, wide / 2))
    while y < y1 - 0.02:
        ch = min(h.u(0.44, 0.62), y1 - y); ch = y1 - y if y1 - y - ch < 0.22 else ch; w = plinth if y < top_g + 0.55 else 0.0; band = y1 - y - ch < 0.05 and y1 - top_g > 2; w += 0.09 if band else 0; damp = 0.80 + 0.2 * min(1, max(0, y - top_g) / 3)
        cuts = (0.5,) if i % 2 else (0.3, 0.72)
        if y + ch > g - 0.1:
            if i % 3 != 1 or band:
                e = [0, *[c + h.g(0.03) for c in cuts], 1]
                for a, b in zip(e[:-1], e[1:]):
                    H.put(at(h.g(0.008), y + ch / 2, ((a + b) / 2 - 0.5) * (wide + 2 * w)), u, tp + 2 * w + h.g(0.012), ch - 0.012, (b - a) * (wide + 2 * w) - 0.012, stonecol(h, damp), "d" if (band or w) else "dt", wob=0.008)
            else:
                for s in (-1, 1):
                    H.put(at(s * (tp / 4 + w / 2), y + ch / 2, h.g(0.008)), u, tp / 2 + w - 0.012, ch - 0.012, wide + 2 * w + h.g(0.012), stonecol(h, damp), "d" if w else "dt", wob=0.008)
        y += ch; i += 1
    if solid:
        d.block(x - wide / 2, x + wide / 2, y0, y1, z - tp / 2, z + tp / 2, "stone", 0, yaw)
        d.block(x - wide / 2 - plinth, x + wide / 2 + plinth, y0, top_g + 0.5, z - tp / 2 - plinth, z + tp / 2 + plinth, "stone", 0, yaw)


def arch(H, x, z, yaw, y, R, depth, wide, h, n=11, keep=None, solid=True, fill=None, w_fill=None):
    """A half round of wedge stones over (x, z), springing at y. keep: which of them are left. fill: how high the wall over it goes."""
    at = turned(x, z, yaw); u = ahead(yaw); k0, k1 = keep or (0, n)
    for i in range(k0, k1):
        a = math.pi * (i + 0.5) / n; rad_ = u * math.cos(a) + UP * math.sin(a); tan_ = -u * math.sin(a) + UP * math.cos(a); key = i == n // 2; dp = depth + (0.07 if key else h.g(0.012)); skip = "t" + ("" if i == k1 - 1 and k1 < n else "f") + ("" if i == k0 and k0 > 0 else "b")
        H.put(at(0, y, 0) + rad_ * (R + dp / 2 - (0.03 if key else 0)), tan_, math.pi * R / n * 0.985, dp, wide + (0.10 if key else 0.05), stonecol(h, 1.0), skip, up=rad_, l1=math.pi * (R + dp) / n * 0.985)
    if solid and keep is None:
        m = 6; q = []; W = wide / 2; tp_ = fill if fill is not None else y + R + depth
        for i in range(m):
            a, b = math.pi * i / m, math.pi * (i + 1) / m; s0, y0, s1, y1 = R * math.cos(a), y + R * math.sin(a), R * math.cos(b), y + R * math.sin(b)
            q += [at(s0, y0, W), at(s0, y0, -W), at(s1, y1, -W), at(s1, y1, W)]
            q += [at(s0, y0, W), at(s1, y1, W), at(s1, tp_, W), at(s0, tp_, W)]; q += [at(s1, y1, -W), at(s0, y0, -W), at(s0, tp_, -W), at(s1, tp_, -W)]
            if fill is None:
                q += [at(s0, tp_, W), at(s1, tp_, W), at(s1, tp_, -W), at(s0, tp_, -W)]
        quads(q)


def facing(x, z, yaw, y, R, depth, top0, top1, half, wide, h, tint, part=(0, 1)):
    """The wall over an arch, both faces of it: from the back of the wedge stones to the line top0..top1, out to `half` on either side."""
    at = turned(x, z, yaw); n = 12; a = np.linspace(math.pi, 0, n + 1); s = np.concatenate([[-half], np.cos(a) * (R + depth), [half]]); low = np.concatenate([[y], y + np.sin(a) * (R + depth), [y]]); f = (s + half) / (2 * half); top = top0 + (top1 - top0) * f; keep = (f >= part[0] - 1e-6) & (f <= part[1] + 1e-6); s, low, top, f = s[keep], low[keep], top[keep], f[keep]
    if part[0] > 0:
        top = np.minimum(top, low + (top - low) * np.clip((f - part[0]) / 0.18 + 0.25, 0, 1))
    if part[1] < 1:
        top = np.minimum(top, low + (top - low) * np.clip((part[1] - f) / 0.18 + 0.25, 0, 1))
    for sg in (-1, 1):
        P0 = A([[at(q, lo, sg * (wide / 2 - 0.05)) for q, lo in zip(s, low)], [at(q, max(lo + 0.01, t), sg * (wide / 2 - 0.05)) for q, lo, t in zip(s, low, top)]]); g = sheet(P0, tint); nn = A([math.cos(yaw), 0, -math.sin(yaw)]) * sg; bad = (g.n @ nn) < 0
        if bad.mean() > 0.5:
            g.t = g.t[:, ::-1]
        g.n = np.tile(nn, (len(g.p), 1)); d.add(g, "stone_wall", small=False, longest=3)


def arcade(a, b, ya, yb, h, tp=1.2, wide=1.9, bay=4.2, broken=(True, True), water=False, cover=False, open_=(), second=True, first_pier=True, moss=0.25, over=0.3):
    """A stretch of the aqueduct from a to b (x, z), its channel at ya..yb. broken: which end hangs in the air. open_: [(side, s0, s1)] where the channel's wall has fallen.
    Returns lev(s) and at(s, y, t)."""
    a, b = A(a, float), A(b, float); L = float(np.linalg.norm(b - a)); yaw = math.atan2(b[0] - a[0], b[1] - a[1]); u = ahead(yaw); at = turned(a[0], a[1], yaw); lev = lambda s: ya + (yb - ya) * s / L; H = Dressed(h, moss=moss); n = max(1, int(round((L - tp - 2 * over) / bay))); sp = (L - tp - 2 * over) / n; R = (sp - tp) / 2; depth = 0.42; ps = [over + tp / 2 + sp * i for i in range(n + 1)]; tint = h.tone(lin("#d9cdb8"), 0.04)
    spring = [lev(q + sp / 2) - 0.74 - R for q in ps[:-1]]; gm = [max(ground(*flat(at(q + sp / 2 + e, 0, 0))) for e in (-R, 0, R)) for q in ps[:-1]]; walls = [sp_ < g + 0.35 for sp_, g in zip(spring, gm)]
    for i, s in enumerate(ps):
        c = at(s, 0, 0); near = [spring[j] for j in (i - 1, i) if 0 <= j < n]; y1 = min(near); pier(H, c[0], c[2], yaw, y1 - 3, y1, tp, wide, h)
        top = lev(s) - 0.30   # over the band: up to under the channel, between two arches
        for sg in (-1, 1):
            y = y1
            while y < top - 0.05:
                ch = min(h.u(0.4, 0.55), top - y); ch = top - y if top - y - ch < 0.2 else ch; H.put(at(s, y + ch / 2, sg * (wide / 4 - 0.02)), u, tp - 0.02 + (0.25 if i in (0, n) else 0), ch - 0.012, wide / 2 - 0.02, stonecol(h), "dt"); y += ch
        d.block(c[0] - wide / 2, c[0] + wide / 2, y1, lev(s) - 0.2, c[2] - tp / 2, c[2] + tp / 2, "stone", 0, yaw)
    for i in range(n):
        m = ps[i] + sp / 2; c = at(m, 0, 0); y = spring[i]
        if walls[i]:
            lo = min(ground(*flat(at(m + e, 0, t))) for e in (-R, R) for t in (-wide / 2, wide / 2)) - 0.4; g = slab(-wide / 2 + 0.04, wide / 2 - 0.04, lo, lev(m) - 0.28, -R - 0.05, R + 0.05); g.xf(A([[math.cos(yaw), 0, math.sin(yaw)], [0, 1, 0], [-math.sin(yaw), 0, math.cos(yaw)]]), (c[0], 0, c[2])); d.add(g, "stone_wall", tint, solid=True, small=False, longest=3); continue
        arch(H, c[0], c[2], yaw, y, R, depth, wide, h, solid=True, fill=lev(m) - 0.2); facing(c[0], c[2], yaw, y, R, depth, lev(m - sp / 2) - 0.30, lev(m + sp / 2) - 0.30, sp / 2 - tp / 2 + 0.02, wide, h, tint)
        lowg = min(ground(*flat(at(ps[j], 0, 0))) for j in (i, i + 1)); y2 = y - 5.6
        if second and y2 - R > lowg + 2.0:   # high piers lean on each other half way: one can walk there too
            arch(H, c[0], c[2], yaw, y2, R, 0.36, 1.15, h, n=9, solid=True, fill=y2 + R + 0.55); facing(c[0], c[2], yaw, y2, R, 0.36, y2 + R + 0.42, y2 + R + 0.42, R + 0.02, 1.13, h, tint)
            for q in np.arange(-R + 0.3, R, 0.62):
                H.put(at(m + q + 0.02, y2 + R + 0.48, 0), u, 0.6, 0.14, 1.3 + h.g(0.03), stonecol(h), "", wob=0.012)
            t0, t1 = at(m - R, y2 + R + 0.55, 0), at(m + R, y2 + R + 0.55, 0); tread([t0, t1], 1.2, 0.3, "stone"); SECOND.append((at(m, 0, 0), y2 + R + 0.55, R, yaw))
    for e, (s, sg) in enumerate(((ps[0], -1), (ps[-1], 1))):   # what is left of the next arch
        if broken[e]:
            k = 3 + int(h.u(0, 1.99)); y = near_y = spring[0 if e == 0 else -1]; c = at(s + sg * (tp / 2 + R), 0, 0); arch(H, c[0], c[2], yaw, y, R, depth, wide - h.u(0, 0.1), h, keep=(11 - k, 11) if sg > 0 else (0, k), solid=False); facing(c[0], c[2], yaw, y, R, depth, lev(s) - 0.30, lev(s) - 0.30, R + 0.02, wide, h, tint, part=(0, 0.2) if sg > 0 else (0.8, 1))
    # the channel: a band of long stones, the floor, two walls
    for sg in (-1, 1):
        s = 0.0 if not broken[0] else -h.u(0, 0.12)
        while s < L - 0.1:
            l = min(h.u(0.8, 1.35), L - s + h.u(0, 0.1)); H.put(at(s + l / 2, lev(s + l / 2) - 0.17, sg * (wide / 2 - 0.05)), (at(1, lev(1), 0) - at(0, lev(0), 0)), l - 0.015, 0.27, 0.46, stonecol(h, 1.03), "", wob=0.01); s += l
        s = -h.u(0, 0.3) if broken[0] else 0.0; gone = [(p, q) for w, p, q in open_ if w == sg]
        while s < L - 0.05:
            l = min(h.u(0.65, 1.15), L - s + h.u(0.0, 0.25)); m = s + l / 2; hole = any(p < m < q for p, q in gone); near_hole = any(p - 0.7 < m < q + 0.7 for p, q in gone)
            if not hole:
                hh = 0.44 + h.g(0.015) - (0.12 if near_hole and h.u() < 0.5 else 0); H.put(at(m, lev(m) + hh / 2 - 0.02, sg * 0.685), (at(1, lev(1), 0) - at(0, lev(0), 0)), l - 0.016, hh, 0.42 + h.g(0.012), stonecol(h), "d", wob=0.014)
            s += l
        cut = [0.0] + [q for pq in sorted(gone) for q in pq] + [L]
        for p, q in zip(cut[::2], cut[1::2]):
            if q - p > 0.1:
                P0 = [at(p, lev(p) + 0.42, sg * 0.685), at(q, lev(q) + 0.42, sg * 0.685)]; tread(P0, 0.42, 0.44, "stone")
    s = 0.0
    while s < L - 0.02:   # its floor: worn down the middle
        l = min(h.u(0.7, 1.2), L - s); H.put(at(s + l / 2, lev(s + l / 2) - 0.06, 0), (at(1, lev(1), 0) - at(0, lev(0), 0)), l - 0.012, 0.12, 0.96, mix(stonecol(h, 0.86), MOSS * 0.8, 0.3 if water else 0.12), "d" if s > 0 else "d"); s += l
    tread([at(0, lev(0), 0), at(L, lev(L), 0)], wide - 0.05, 0.42, "stone")
    if cover:
        s = 0.02; first = True
        while s < L - 0.3:
            l = min(h.u(0.55, 0.95), L - s); H.put(at(s + l / 2, lev(s + l / 2) + 0.50 + h.g(0.006), h.g(0.02)), (at(1, lev(1), 0) - at(0, lev(0), 0)), l - 0.03, 0.14, 1.76 + h.g(0.04), stonecol(h, 1.05), "", wob=0.012); s += l
        tread([at(0, lev(0) + 0.57, 0), at(L, lev(L) + 0.57, 0)], 1.76, 0.2, "stone")
    H.flush()
    if water:
        w = sheet(A([[at(s, lev(s) + 0.10 + 0.006 * math.sin(s * 3 + t * 9), t) for t in (-0.475, -0.16, 0.16, 0.475)] for s in np.linspace(0, L, max(3, int(L / 0.9)))]), lin("#86b8a8")); w.n = np.where(w.n[:, 1:2] < 0, -w.n, w.n); d.add(w, "cloth", mat="glass", both=True, gloss=1.0, small=False, cast=False)
        for s in np.arange(0.4, L - 0.3, 0.95):   # ferns in its corners
            if h.u() < 0.75:
                sg = 1 if h.u() < 0.5 else -1; fern(at(s, lev(s) + 0.05, sg * 0.42), h, h.u(0.3, 0.5))
    return lev, at, yaw, L


def fern(p, h, size=0.5, n=3, name="fern", tint=None, lean=0.25):
    """A tuft: a few cut-outs through one middle."""
    a = h.u(0, TAU)
    if name == "big_leaf":   # a rosette, not a paddle
        n = max(4, n + 1)
        for i in range(n):   # the first sixth of the card is a stalk as thin as a pencil: from two steps away the leaves would hang in the air
            to = a + i * TAU / n + h.g(0.25); k = size * h.u(0.55, 1.0); d.cut(name, (p[0], p[1] - 0.24 * k, p[2]), to, scale=k, pin="foot", lean=h.u(0.45, 1.0), tint=h.tone(tint if tint is not None else lin("#d3e0b4"), 0.12), cells=(2, 4), cast=False)
        return
    for i in range(n):
        d.cut(name, p, a + i * math.pi / n + h.g(0.2), scale=size * h.u(0.85, 1.2), pin="foot", lean=lean * h.u(-1, 1), tint=h.tone(tint if tint is not None else lin("#dfe8c8"), 0.1), cells=(2, 3), cast=False)


def hang(p, yaw, h, size=1.0, name="creeper", tint=None, turn=None):
    d.cut(name, p, yaw, scale=size * h.u(0.85, 1.15), pin="top", tint=h.tone(tint if tint is not None else lin("#b4c59b") if name == "creeper" else lin("#d5dcbc"), 0.1), bow=0.12, cells=(3, 4), lean=-0.02, turn=h.g(0.12) if turn is None else turn)


def climb_green(a, b, high, h, out, leafy=1.0):
    """Creepers so thick that one can climb them: from the line a-b down. out: which way they face."""
    a, b = A(a, float), A(b, float); L = np.linalg.norm(b - a); yaw = math.atan2(out[0], out[2]); out = unit(A(out, float)); nu, nv = max(2, int(L / 0.62)), max(2, int(high / 0.95))
    for j in range(nv):
        for i in range(nu):
            f = (i + 0.5 + h.g(0.16)) / nu; p = a + (b - a) * f - UP * (j * high / nv - 0.18 + h.g(0.1)) + out * (0.05 + 0.05 * h.u()); hang(p, yaw + h.g(0.22), h, 0.85 * leafy)
    for i in range(max(2, int(L / 0.7))):
        f = (i + 0.5) / max(2, int(L / 0.7)); path = [a + (b - a) * (f + 0.05 * math.sin(t * 9 + i)) - UP * high * t + out * 0.05 for t in np.linspace(0, 1, 8)]; tube(path, np.linspace(0.03, 0.055, 8), 5, BARKS[i % 3] * 0.8)
    m = (a + b) / 2 - UP * high / 2; side = unit(b - a); w = [m - side * L / 2 + out * s for s in (0.0, 0.10)] + [m + side * L / 2 + out * s for s in (0.10, 0.0)]; d.solid(prism(A([[q[0], q[2]] for q in w]), a[1] - high, a[1]), "leaf", HOLDS)


def plank(a, b, wide, h, n=2, thick=0.055, solid=True, cols=WOODS):
    """A few planks laid over a gap."""
    a, b = A(a, float), A(b, float); side = unit(np.cross(UP, b - a))
    for i in range(n):
        o = side * ((i + 0.5) / n - 0.5) * wide; e = unit(b - a) * h.u(-0.05, 0.25); wood(a + o - e - UP * thick / 2, b + o + unit(b - a) * h.u(0, 0.25) - UP * (thick / 2 + 0.004 * i), wide / n - 0.015, thick, h.tone(h.pick(cols), 0.1), small=False, bow=-0.03)
    if solid:
        tread([a, b], wide, 0.12, "wood")


AQ = {}   # its stretches by name: (lev, at, yaw, L)


def aqueduct():
    h = Hand(501)
    spring_house()
    AQ["U1"] = arcade((165.5, -301.0), (164.5, -287.0), 54.9, 53.8, h, broken=(False, True), water=True, open_=[(-1, 9.4, 11.6)])
    AQ["U2"] = arcade((164.3, -283.6), (163.0, -264.0), 52.6, 51.4, h, water=True, open_=[(1, 6.2, 8.4)])
    lone()
    AQ["U3"] = arcade((162.3, -255.0), (163.0, -241.0), 49.18, 48.28, h, cover=True)
    AQ["U4"] = arcade((164.3, -234.0), (167.4, -222.0), 46.6, 45.9, h, open_=[(-1, 1.6, 3.6)], moss=0.35)
    giants()
    AQ["T1"] = arcade((160.6, -199.6), (139.0, -199.0), 33.4, 32.6, h, moss=0.12, open_=[(1, 8.0, 9.4)])
    AQ["T2"] = arcade((132.7, -199.0), (124.2, -199.0), 31.6, 31.2, h, moss=0.12)
    AQ["T3"] = arcade((121.5, -198.3), (112.0, -187.0), 28.2, 26.0, h, moss=0.08, broken=(True, True), bay=3.9)
    fig(); scaffolds(); ruins(); aqueduct_green(); aqueduct_night(); aqueduct_route()
    d.named("akvedukten", "Akvedukten", 163.5, -258.0, 60, "The water gave up half way. The view did not.")


def spring_house():
    """A vault over the spring: a basin, a doorway to the hill, the channel going out under an arch. Its floor stands on a high foot where the slope falls away."""
    h = Hand(511); y = 55.6; x0, x1, z0, z1 = 162.7, 167.9, -307.0, -301.0; H = Dressed(h, moss=0.3); W = 0.5; wt = lin("#d8ccb6")
    low = min(ground(x, z) for x in (x0, x1) for z in (z0, z1)) - 0.8; d.add(slab(x0 - 0.15, x1 + 0.15, low, y - 0.12, z0 - 0.15, z1 + 0.15), "stone_wall", wt * 0.92, solid=True, small=False, longest=3)
    for x in np.arange(x0 + 0.05, x1, 0.86):   # the floor
        for z in np.arange(z0 + 0.05, z1, 0.86):
            H.put((x + 0.41, y - 0.05, z + 0.41), (1, 0, 0), 0.84, 0.1, 0.84, stonecol(h, 0.95), "d", wob=0.006)
    d.solid(slab(x0 - 0.15, x1 + 0.15, y - 0.4, y, z0 - 0.15, z1 + 0.15), "stone")
    hh = 2.5
    def wall(p, q, spans):   # spans: (from, to, low, high) in metres along it
        p, q = A(p, float), A(q, float); L = np.linalg.norm(q - p); e = (q - p) / L; yaw = math.atan2(e[0], e[1]); at = turned(p[0], p[1], yaw)
        for s0, s1, g0, g1 in spans:
            g = slab(-W / 2, W / 2, y + g0, y + g1, s0, s1); g.xf(A([[math.cos(yaw), 0, math.sin(yaw)], [0, 1, 0], [-math.sin(yaw), 0, math.cos(yaw)]]), (p[0], 0, p[1])); d.add(g, "stone_wall", wt, solid=True, small=False, longest=3)
        return at, e, yaw
    m = W / 2
    wall((x0 + m, z0), (x0 + m, z1), [(0, 2.4, -0.1, hh), (3.6, z1 - z0, -0.1, hh), (2.4, 3.6, 2.12, hh)])   # to the hill: the doorway
    wall((x1 - m, z0), (x1 - m, z1), [(0, 2.0, -0.1, hh), (3.2, z1 - z0, -0.1, hh), (2.0, 3.2, -0.1, 0.9), (2.0, 3.2, 1.9, hh)])   # to the sea: a window
    wall((x0 + W, z0 + m), (x1 - W, z0 + m), [(0, x1 - x0 - 2 * W, -0.1, hh + 1.6)])
    wall((x0 + W, z1 - m), (x1 - W, z1 - m), [(0, 1.45, -0.1, hh), (3.15, x1 - x0 - 2 * W, -0.1, hh)])
    # quoins at its corners and round the openings
    for cx in (x0, x1):
        for cz in (z0, z1):
            yy = y - 3.4; i = 0
            while yy < y + hh - 0.1:
                H.put((cx + (0.18 if cx == x0 else -0.18), yy + 0.21, cz + (0.18 if cz == z0 else -0.18)), (1, 0, 0) if i % 2 else (0, 0, 1), 0.72, 0.41, 0.5, stonecol(h, 1.03), "d", wob=0.006); yy += 0.42; i += 1
    for sg in (-1, 1):
        for i in range(5):
            H.put((x0 + m, y + 0.21 + i * 0.42, -304.0 + sg * 0.72), (1, 0, 0), W + 0.08, 0.41, 0.26, stonecol(h, 1.03), "d", wob=0.006)
            H.put((x0 + W + 2.3 + sg * 0.98, y + 0.21 + i * 0.42 - 0.02, z1 - m), (0, 0, 1), W + 0.08, 0.41, 0.28, stonecol(h, 1.03), "d", wob=0.006)
    H.put((x0 + m, y + 2.26, -304.0), (0, 0, 1), 1.9, 0.3, W + 0.1, stonecol(h, 1.05), "", wob=0.01)
    arch(H, x0 + W + 2.3, z1 - m, math.pi / 2, y + 2.0, 0.85, 0.34, W + 0.08, h, n=9, solid=False)
    # the vault: long stones from wall to wall, three rows of it fallen in
    cx, R = (x0 + x1) / 2, (x1 - x0) / 2 - 0.1; n = 13; q = []
    for i in range(n):
        a = math.pi * (i + 0.5) / n; rad_ = A([math.cos(a), math.sin(a) * 0.78, 0]); nn = unit(A([math.cos(a) * 0.78, math.sin(a), 0])); z = z0
        while z < z1 - 0.05:
            l = min(h.u(0.8, 1.4), z1 - z); hole = 5 <= i <= 8 and -304.9 + 0.25 * (i % 2) < z + l / 2 < -302.6 - 0.3 * (i % 3)
            if not hole:
                H.put((cx + rad_[0] * (R + 0.1), y + hh - 0.02 + rad_[1] * (R + 0.1), z + l / 2), (0, 0, 1), l - 0.015, 0.26, math.pi * R / n * 0.93, stonecol(h), "", up=nn, wob=0.008)
            z += l
    P0 = lambda i, z, k: A([cx + math.cos(math.pi * i / 6) * (R + k), y + hh + 0.78 * math.sin(math.pi * i / 6) * (R + k), z])
    for i in range(6):   # its hull, to stand on and to bump into; the hole stays open
        for za, zb in (((z0, z1),) if i not in (2, 3) else ((z0, -304.9), (-302.8, z1))):
            quads([P0(i, zb, 0.24), P0(i, za, 0.24), P0(i + 1, za, 0.24), P0(i + 1, zb, 0.24), P0(i, za, 0), P0(i, zb, 0), P0(i + 1, zb, 0), P0(i + 1, za, 0)])
    # the basin and what runs into it
    bx0, bx1, bz0, bz1 = 164.0, 166.9, -306.4, -303.9
    for (xa, xb, za, zb) in ((bx0, bx1, bz1 - 0.3, bz1), (bx0, bx0 + 0.3, bz0, bz1 - 0.3), (bx1 - 0.3, bx1, bz0, bz1 - 0.3)):
        L = max(xb - xa, zb - za); k = max(1, int(L / 0.8)); alongx = xb - xa > zb - za
        for i in range(k):
            f = (i + 0.5) / k; H.put((xa + (xb - xa) * (f if alongx else 0.5), y + 0.24, za + (zb - za) * (0.5 if alongx else f)), (1, 0, 0) if alongx else (0, 0, 1), L / k - 0.012, 0.48, 0.32, stonecol(h, 1.04), "d", wob=0.008)
        d.solid(slab(xa, xb, y - 0.1, y + 0.48, za, zb), "stone")
    g = slab(bx0 + 0.2, bx1 - 0.2, y + 0.33, y + 0.36, bz0, bz1 - 0.2); d.add(g, "cloth", lin("#6fae9f"), mat="glass", both=True, gloss=1.0, small=False, cast=False); d.solid(slab(bx0, bx1, y - 0.2, y + 0.04, bz0, bz1), "stone")
    H.put((165.4, y + 1.35, bz0 - 0.02), (1, 0, 0), 0.9, 0.9, 0.24, stonecol(h, 1.05), "", wob=0.01); d.add(lathe([(0.17, 0), (0.16, 0.10), (0.10, 0.12), (0.09, 0.02)], 10, lin("#8a8378")).xf(A([[1, 0, 0], [0, 0, -1], [0, 1, 0]]), (165.4, y + 1.35, bz0 + 0.08)), "metal", small=True)
    jet = [A([165.4, y + 1.33 - 1.0 * t * t, bz0 + 0.16 + 0.55 * t]) for t in np.linspace(0, 1, 6)]; tube(jet, np.linspace(0.05, 0.075, 6), 7, lin("#cfe6e2"), layer="cloth", small=True)
    # the outlet: from the basin to the channel
    H.put((165.2, y + 0.20, bz1 + 0.35), (0, 0, 1), 0.7, 0.1, 0.5, stonecol(h, 0.9), "", wob=0.01)
    w = sheet(A([[(165.45 + t, y + 0.03 - 0.0 * k, z) for t in (-0.3, 0.3)] for k, z in enumerate(np.linspace(bz1, z1 + 0.05, 5))]), lin("#86b8a8")); w.n = np.where(w.n[:, 1:2] < 0, -w.n, w.n); d.add(w, "cloth", mat="glass", both=True, gloss=1.0, small=False, cast=False)
    H.flush()
    d.lamp((163.6, y + 1.5, -305.6), "#ffb86a", 0.3, 0.8); d.put("lamp_hang", (163.6, y + 1.9, -305.6), 0.4); d.spot("aq_spring", "sit", (163.6, y, -302.0), 0.6, "spring"); d.put("bench_stone", (163.75, y, -302.1), math.pi / 2)
    d.put("bucket", (166.6, y, -302.0), 0.3)
    # the way to it from the hill
    p = [(159.4, -304.3), (161.0, -304.1), (162.5, -304.0)]
    for i in range(6):
        f = i / 5; x = 160.0 + 2.5 * f; g = max(ground(x, -304.0 + e) for e in (-0.5, 0, 0.5)); top = max(g + 0.04, y); H.put((x, top - 0.12, -304.0), (1, 0, 0), 0.55, 0.24, 1.5, stonecol(h), "d", wob=0.02); d.solid(slab(x - 0.28, x + 0.28, top - 0.6, top, -304.75, -303.25), "stone")
    H.flush()


def lone():
    """One pier that stands by itself, a piece of the channel still on it."""
    h = Hand(521); H = Dressed(h); x, z, yaw = 162.65, -259.5, 0.03; y = 50.2; pier(H, x, z, yaw, 30, y - 0.85, 1.35, 1.9, h, plinth=0.25); u = ahead(yaw); at = turned(x, z, yaw)
    for sg in (-1, 1):
        H.put(at(sg * 0.45, y - 0.62, 0), u, 0.88, 0.44, 1.95, stonecol(h), "", wob=0.012); H.put(at(sg * 0.46, y - 0.20, 0), u, 0.92, 0.4, 2.05, stonecol(h), "", wob=0.012)
    H.put(at(-0.35, y + 0.20, 0.72), u, 0.8, 0.42, 0.42, stonecol(h), "d", wob=0.02); H.put(at(0.5, y + 0.17, 0.72), u, 0.7, 0.34, 0.42, stonecol(h), "d", wob=0.05); H.put(at(0.42, y + 0.2, -0.73), u, 0.75, 0.42, 0.42, stonecol(h), "d", wob=0.02); H.flush()
    d.block(x - 1.0, x + 1.0, y - 0.86, y, z - 0.92, z + 0.92, "stone", 0, yaw); d.block(x + 0.5, x + 0.93, y, y + 0.4, z - 0.75, z + 0.85, "stone", 0, yaw); d.block(x - 0.94, x - 0.52, y, y + 0.4, z + 0.05, z + 0.8, "stone", 0, yaw)
    fern(at(-0.5, y, -0.5), h, 0.6); fern(at(0.1, y, 0.35), h, 0.4)


GIANTS = [((167.45, -216.0), 0.02, 42.4), ((166.1, -209.0), -0.18, 38.8), ((163.0, -202.2), -0.42, 35.2)]


def giants():
    """Where the hill drops, the water did too: from basin to basin, three towers of them."""
    h = Hand(531)
    for k, ((x, z), yaw, y) in enumerate(GIANTS):
        H = Dressed(h, moss=0.3); L, W = 3.9, 3.1; u = ahead(yaw); at = turned(x, z, yaw); pier(H, x, z, yaw, y - 3, y - 0.5, L - 0.3, W - 0.3, h, plinth=0.2)
        for i in range(4):
            for sg in (-1, 1):
                H.put(at((i - 1.5) * L / 4, y - 0.25, sg * W / 4), u, L / 4 - 0.012, 0.5, W / 2 - 0.012, stonecol(h, 1.02), "d", wob=0.008)
        for i in range(4):   # the rim: open where the water came and where it went
            for sg in (-1, 1):
                if not (k == 1 and i == 2 and sg == 1):
                    H.put(at((i - 1.5) * L / 4, y + 0.21, sg * (W / 2 - 0.22)), u, L / 4 - 0.015, 0.44 + h.g(0.02), 0.44, stonecol(h), "d", wob=0.014)
        d.block(x - W / 2, x + W / 2, y - 0.6, y, z - L / 2, z + L / 2, "stone", 0, yaw)
        for sg in (-1, 1):
            d.block(x + sg * (W / 2 - 0.22) - 0.22, x + sg * (W / 2 - 0.22) + 0.22, y, y + 0.42, z - L / 2, z + (L / 2 if not (k == 1 and sg == 1) else 0.0), "stone", 0, yaw, about=(x, z))
        H.flush(); fern(at(-1.2, y, 0.6), h, 0.7); fern(at(0.9, y, -0.8), h, 0.55)


def fig():
    """A strangler fig has taken the place of an arch: its arms lie on both broken ends, and one runs over there on them."""
    h = Hand(541); at, rad = trunk(165.9, -237.5, 0.85, 57.0, 542, roots=[70, 130, 200, 262, 320, 20], lean=(0.3, 0.2), spread=2.1, wave=0.2); c = BARKS[1]
    N = [A(p) for p in ((165.5, 46.2, -237.6), (164.6, 47.45, -238.0), (163.6, 48.15, -239.2), (163.1, 48.5, -240.6), (162.9, 48.55, -242.2), (162.4, 48.1, -243.8))]; S_ = [A(p) for p in ((165.5, 45.6, -237.4), (164.7, 46.85, -236.6), (164.2, 46.75, -235.3), (164.25, 46.42, -234.0), (164.75, 46.1, -232.2), (165.3, 45.6, -231.0))]
    tube(N, [0.5, 0.36, 0.33, 0.3, 0.22, 0.08], 9, c); tube(S_, [0.5, 0.36, 0.33, 0.3, 0.2, 0.07], 9, c)
    way = [(163.05, 48.86, -241.1), (163.35, 48.62, -239.7), (163.95, 48.2, -238.55), (164.45, 47.75, -237.4), (164.4, 47.3, -236.2), (164.2, 47.02, -235.1), (164.25, 46.75, -233.8)]; tread(way, 0.62, 0.3, "wood")
    tube([A(p) - UP * 0.3 for p in way], [0.26, 0.30, 0.33, 0.36, 0.33, 0.30, 0.2], 9, c)
    FACES["fig"] = way
    for k, (a, y0, y1, r) in enumerate(((195, 47, 37, 0.16), (330, 48, 37.5, 0.14), (300, 46, 36, 0.12), (225, 46, 36, 0.15))):   # roots that came down through the air
        an = math.radians(a); p = A([164.2 + 1.2 * math.sin(an), y0, -237.5 + 2.4 * math.cos(an)]); g = ground(p[0], p[2]); path = [p + A([0.25 * math.sin(t * 4 + k), (g - 0.3 - y0) * t, 0.25 * math.cos(t * 3.3 + k)]) for t in np.linspace(0, 1, 8)]; tube(path, np.linspace(r * 0.6, r, 8), 6, c)
        d.line("pole", path[-1] + UP * 0.4, path[0], None)
    skip = lambda yaw, y: y < 49.5
    crown(at, rad, 50.5, 56.0, 6.5, h, arms=6, size=1.45, dens=0.85, first=1.0)
    lianas([(162.0, 52.0, -240.0), (166.5, 52, -233), (168, 52, -240)], h, 7, (3, 8))


def frame(xs, zs, y0, y1, h, levels, cross=True):
    """A scaffold: poles, bars lashed to them, a floor of planks at each level (x0, x1, z0, z1, y)."""
    for x in xs:
        for z in zs:
            log((x, ground(x, z) - 0.3, z), (x + h.g(0.04), y1 + h.u(0.3, 1.2), z + h.g(0.04)), 0.062, h.tone(h.pick(BARKS), 0.1), h, sides=6, segs=4, wob=0.02, small=False); g = ground(x, z); d.block(x - 0.07, x + 0.07, g - 0.3, y1 + 0.4, z - 0.07, z + 0.07, "wood", SMOOTH)
    ys = sorted({l[4] - 0.13 for l in levels}) + [y1]
    for y in ys:
        for x in xs:
            log((x + 0.08, y, min(zs) - 0.3), (x + 0.08, y + h.g(0.03), max(zs) + 0.3), 0.045, h.tone(h.pick(BARKS), 0.1), h, sides=5, segs=1, small=False)
        for z in zs:
            log((min(xs) - 0.3, y - 0.09, z + 0.08), (max(xs) + 0.3, y - 0.09 + h.g(0.03), z + 0.08), 0.045, h.tone(h.pick(BARKS), 0.1), h, sides=5, segs=1, small=False)
    if cross:
        for z in (min(zs), max(zs)):
            log((min(xs), ys[0] - 2.0, z - 0.07), (max(xs), ys[min(1, len(ys) - 1)], z - 0.07), 0.04, h.tone(h.pick(BARKS), 0.1), h, sides=5, segs=1, small=False)
    for x0, x1, z0, z1, y in levels:
        lx = x1 - x0 > z1 - z0; n = max(2, int(round((z1 - z0 if lx else x1 - x0) / 0.24)))
        for i in range(n):
            if h.u() < 0.08 and 0 < i < n - 1:
                continue
            f = (i + 0.5) / n; e0, e1 = h.u(-0.1, 0.3), h.u(-0.1, 0.3)
            a, b = ((x0 - e0, y - 0.03, z0 + (z1 - z0) * f), (x1 + e1, y - 0.03, z0 + (z1 - z0) * f)) if lx else ((x0 + (x1 - x0) * f, y - 0.03, z0 - e0), (x0 + (x1 - x0) * f, y - 0.03, z1 + e1)); wood(a, b, 0.225, 0.05, h.tone(h.pick(WOODS), 0.12), small=False)
        d.solid(slab(x0, x1, y - 0.14, y, z0, z1), "wood")


def scaffolds():
    h = Hand(551)
    # up the tallest arches, on their sea side: from the moss garden to the channel in three ladders
    x0, x1, z0, z1 = 165.62, 167.55, -276.2, -273.0; lv = []; hx = 166.6; LV = (41.6, 45.4, 49.2, 52.35)   # a hatch in each floor where the ladder comes up: by turns on the sea's side and on the arches'
    for k, y in enumerate(LV):
        lv += [(x0, hx, z0, z1, y), (hx, x1, z0, -274.45, y), (hx, x1, -273.5, z1, y)] if k % 2 == 0 else [(hx, x1, z0, z1, y), (x0, hx, z0, -275.6, y), (x0, hx, -274.65, z1, y)]
    frame((x0, x1), (z0, z1), 36, 53.0, h, lv)
    for k, y in enumerate(LV):
        x, z = (167.1, -273.75) if k % 2 == 0 else (166.08, -274.9); ladder((x, LV[k - 1] if k else float(ground(x, z)), z), (x, y, z - 0.55), math.pi, h)
    plank((165.8, 52.36, -274.1), (164.25, 52.27, -274.1), 0.72, h, 3)
    rail([(x1 - 0.05, 52.35, z0 + 0.1), (x1 - 0.05, 52.35, z1 - 0.1)], h, 1.0, 1.5)
    # the gap over the town: two frames, a bar between them, and the planks one level down
    zc = -199.0; X0, X1 = 134.3, 137.4; frame((X0, X1), (zc - 1.15, zc + 1.15), 24, 34.4, h, [(132.5, 139.2, zc - 0.62, zc + 0.62, 29.9)], cross=True); log((135.85, 34.35, zc - 1.6), (135.85, 34.35, zc + 1.6), 0.05, WOODS[2], h, sides=8, segs=1, layer="timber", small=False); d.line("bar", (135.85, 34.35, zc - 1.1), (135.85, 34.35, zc + 1.1))
    log((X0 - 0.2, 34.25, zc - 1.15), (X1 + 0.2, 34.25, zc - 1.15), 0.05, BARKS[0], h, sides=6, segs=1, small=False); log((X0 - 0.2, 34.25, zc + 1.15), (X1 + 0.2, 34.25, zc + 1.15), 0.05, BARKS[0], h, sides=6, segs=1, small=False)
    ladder((132.75, 29.9, zc + 0.0), (132.75, 31.6, zc + 0.0), -math.pi / 2, h, wide=0.55); ladder((138.75, 29.9, zc), (138.75, 32.6, zc), math.pi / 2, h, wide=0.55)
    g = ground(135.8, zc + 1.6); ladder((135.9, g, zc + 1.75), (135.9, 29.9, zc + 0.85), math.pi, h, wide=0.55)
    # a plank from the hill to the channel
    e = A([164.35, 47.05, -230.7]); b = A([157.6, 0, -231.6]); b[1] = ground(b[0], b[2]) + 0.12; plank(b, e, 0.62, h, 2); AQ["plank"] = (b, e)
    for f in (0.42,):
        p = b + (e - b) * f; log((p[0], ground(p[0], p[2]) - 0.3, p[2] - 0.25), p + A([0, -0.1, -0.25]), 0.06, BARKS[0], h, small=False); log((p[0], ground(p[0], p[2]) - 0.3, p[2] + 0.25), p + A([0, -0.1, 0.25]), 0.06, BARKS[1], h, small=False)
    # over the first gap, for those who do not jump
    lev, at, yaw, L = AQ["U1"]; lev2, at2, yaw2, L2 = AQ["U2"]; plank(at(L - 0.35, lev(L) + 0.47, -0.68), at2(0.35, lev2(0) + 0.47, -0.68), 0.3, h, 1)


def ruins():
    """What fell lies where it fell."""
    h = Hand(561); H = Dressed(h, moss=0.55)
    for cx, cz, n, r in ((168.5, -285.2, 7, 3.2), (166.0, -262.2, 9, 3.5), (160.0, -257.5, 6, 3.0), (169.5, -237.0, 6, 3.2), (166.5, -232, 5, 3), (137.0, -201.8, 5, 2.4), (134.0, -196.2, 5, 1.8), (124.0, -201.5, 4, 2.0)):
        for i in range(n):
            a, q = h.u(0, TAU), r * math.sqrt(h.u()); x, z = cx + math.sin(a) * q, cz + math.cos(a) * q; l, hh, w = h.u(0.6, 1.2), h.u(0.4, 0.56), h.u(0.45, 0.8); g = ground(x, z); yaw = h.u(0, TAU); tilt = unit(A([h.g(0.35), 1, h.g(0.35)])); H.put((x, g + hh * 0.22, z), ahead(yaw), l, hh, w, stonecol(h, 0.95), "", up=tilt)
            d.block(x - w * 0.45, x + w * 0.45, g - 0.4, g + hh * 0.7, z - l * 0.45, z + l * 0.45, "stone", 0, yaw)
            if h.u() < 0.4:
                fern((x + h.g(0.4), g, z + h.g(0.4)), h, 0.7)
    H.flush()
    for name, x, z, yaw, s in (("ruin_drum_a", 169.6, -262.6, 0.5, 1.0), ("ruin_drum_b", 158.6, -262.6, 1.9, 1.0), ("ruin_drum_c", 170.6, -240.2, 2.6, 1.0), ("ruin_block_a", 158.3, -285.0, 0.9, 1.0), ("ruin_block_b", 172.2, -232.4, 0.2, 1.0), ("ruin_block_c", 160.2, -245.2, 2.2, 1.0)):
        d.put(name, (x, ground(x, z), z), yaw, s)
    for (p, yaw, n) in (((164.95, 51.9, -285.0), 0, 0),):
        pass
    for key, spots in (("U1", ((3.0, 1), (6.5, -1), (12.0, 1))), ("U2", ((1.0, -1), (4.0, 1), (9.0, 1), (12.5, -1), (15.0, 1), (18.6, -1))), ("U3", ((2.0, 1), (6.0, -1), (9.5, 1), (13.0, 1))), ("U4", ((2.0, 1), (6.0, 1), (9.0, -1))), ("T1", ((3.0, 1), (11.0, -1), (18.0, 1))), ("T2", ((4.0, 1),)), ("T3", ((5.0, -1), (10.0, 1)))):
        lev, at, yaw, L = AQ[key]
        for s, sg in spots:   # what hangs over its edge
            p = at(s, lev(s) + 0.40, sg * 0.93); o = at(0, 0, sg) - at(0, 0, 0); hang(p + unit(o) * 0.05, math.atan2(o[0], o[2]), h, h.u(0.8, 1.3), "creeper" if h.u() < 0.7 else "moss_hang")
    lev, at, yaw, L = AQ["U3"]; o = at(0, 0, -1) - at(0, 0, 0); p = at(5.3, lev(5) - 0.35, -0.98); q = at(6.9, lev(6) - 0.35, -0.98); climb_green(p, q, p[1] - ground(p[0], p[2]) - 0.2, h, o)


def aqueduct_night():
    h = Hand(571)
    for i in range(46):   # glow-worms under the arches, where it is damp
        z = h.u(-283, -243); x = 163.4 + h.g(1.6); y = ground(x, z) + h.u(0.3, 3.2); d.add(ball_((x, y, z), 0.022, sides=5, rings=3), "metal", lin("#b8ff9a"), glow=1.0, small=True)
    for x, z, c, p in ((163.6, -273.4, "#a4ecc0", 0.5), (163.3, -266.6, "#a4ecc0", 0.45), (162.6, -249.0, "#a4ecc0", 0.45)):
        d.lamp((x, ground(x, z) + 1.6, z), c, 0.14, p)
    for x, z in ((165.0, -268.5), (161.6, -252.8), (170.3, -271.0)):
        d.put("stone_lantern", (x, ground(x, z), z), h.u(0, 6)); d.lamp((x, ground(x, z) + 0.75, z), "#ffb86a", 0.2, 0.6)


def aqueduct_route():
    """Down the water's way: from the spring to the square at the end of Skolgatan."""
    def P(key, s, dy=0.0, t=0.0, do=None):
        lev, at, yaw, L = AQ[key]; s = s if s >= 0 else L + s; p = at(s, lev(s) + dy, t); return (*p, do) if do else tuple(p)
    y = 55.6; y0 = max(y, float(max(ground(160.7, -304.0 + q) for q in (-0.5, 0, 0.5))) + 0.04); way = [(160.7, y0, -304.0), (162.9, y, -303.95), (163.5, y, -303.2), (165.2, y, -302.9), (165.45, y, -301.4), P("U1", 0.8), P("U1", 5.0), P("U1", 10.0), P("U1", -0.45, do="jump"), P("U2", 0.7), P("U2", 6.0), P("U2", 13.0), P("U2", -0.45, do="jump"), (162.7, 50.2, -259.9), (162.62, 50.2, -258.95, "jump"), P("U3", 0.7, 0.57), P("U3", 7.0, 0.57), P("U3", -0.6, 0.57)]
    way += [tuple(p) for p in FACES["fig"][1:-1]] + [P("U4", 0.8), P("U4", 6.0), P("U4", -0.45, do="jump")]
    (g1, w1, y1), (g2, w2, y2), (g3_, w3, y3) = GIANTS; e = lambda g, w, y, s: (g[0] + math.sin(w) * s, y, g[1] + math.cos(w) * s)
    way += [e(g1, w1, y1, -1.0), (*e(g1, w1, y1, 1.55), "jump"), e(g2, w2, y2, -1.0), (*e(g2, w2, y2, 1.55), "jump"), e(g3_, w3, y3, -1.0), e(g3_, w3, y3, 0.6), (162.6, 35.2, -200.6, "drop"), P("T1", 1.6), P("T1", 10.0), P("T1", -0.45, do="swing"), P("T2", 0.9), P("T2", 5.0), P("T2", -0.45, do="jump"), P("T3", 0.8), P("T3", 8.0), P("T3", -0.4, do="drop"), (112.9, 24.05, -184.0), (110.6, 24.05, -181.4), (107.9, 24.05, -182.5)]
    d.put("route_post", (160.6, float(ground(160.6, -302.7)), -302.7), -0.5); d.put("route_bell", (107.0, 24.05, -183.0), 0.9); d.lamp((160.6, float(ground(160.6, -302.7)) + 2.42, -302.7), power=0.9); d.lamp((107.0, 26.05, -183.0), power=1.0)
    q = [w[:3] for w in way]; coins = []; s = 0.0
    for k in range(1, len(q)):
        a, b = A(q[k - 1]), A(q[k]); L = np.linalg.norm(b - a); do = way[k - 1][3] if len(way[k - 1]) > 3 else None
        if arc("akvedukten", k - 1):
            coins += [A(p) for p in arc("akvedukten", k - 1)]
        elif do in ("jump", "swing"):
            for f in (0.25, 0.5, 0.75):
                coins.append(a + (b - a) * f + UP * (0.95 + (1.4 if do == "jump" else 0.4) * 4 * f * (1 - f) * 0.8))
        else:
            m = int(L / 3.6)
            coins += [a + (b - a) * (i + 1) / (m + 1) + UP * 0.9 for i in range(m)]
        s += L
    d.route("akvedukten", "Akvedukten", "The way the water used to go, from the spring to the town. The water did not have to jump.", 3, (160.7, y0, -304.0, math.pi / 2), [(*P("U1", 7.0, 0.9), 1.6), (*P("U2", 10.0, 0.9), 1.6), (162.65, 51.1, -259.5, 1.6), (*P("U3", 7.0, 1.4), 1.6), (164.45, 48.6, -237.4, 1.7), (*P("U4", 6.0, 0.9), 1.6), (*A(e(g2, w2, y2 + 0.9, 0)), 2.0), (*P("T1", 11.0, 0.9), 1.6), (*P("T3", 6.0, 0.9), 1.6), (107.3, 25.0, -182.8, 1.7)], coins[:60], way)
    for k, (key, s, kind, yaw_) in enumerate((("U1", 4.0, "photo", 1.5), ("U2", 9.0, "sit", 1.5), ("U4", 4.0, "photo", 1.5), ("T1", 6.0, "sit", 0.0))):
        lev, at, yaw, L = AQ[key]; d.spot(f"aq_{k}", kind, at(s, lev(s) + 0.42, -0.685 if yaw_ else 0.685), yaw_, note={"U1": "East. That is where they keep the mornings", "U4": "The same view as further up, eight metres cheaper"}.get(key) if kind == "photo" else None)


# ================================================================ where the water went, and what came instead
SECOND = []   # the arches that hold the high piers half way up: (their middle, the height one walks at, half their width, yaw)


def runs(pts, wide, h, tint="#8fb8aa", stones=1.0, bed="rock", drop=0.05):
    """A rill down a slope: a wet bed, water over it, stones that keep it in."""
    P0 = A(pts, float); k = 4; s = np.arange(len(P0)); q = np.linspace(0, len(P0) - 1, (len(P0) - 1) * k + 1); xz = np.stack([np.interp(q, s, P0[:, 0]), np.interp(q, s, P0[:, 1])], 1); xz[1:-1] = (xz[:-2] + 2 * xz[1:-1] + xz[2:]) / 4; y = np.array([ground(*p) for p in xz]); t = unit(np.gradient(xz, axis=0)); v = np.stack([-t[:, 1], t[:, 0]], 1); w = wide * (0.42 + 0.12 * np.sin(np.arange(len(xz)) * 1.7) + 0.05 * np.sin(np.arange(len(xz)) * 4.1))
    for up, k_, mat, col, gl in ((0.05, 1.55, None, lin("#b7ab98"), 0.9), (0.10, 1.0, "glass", lin(tint), 1.0)):
        g = sheet(A([[(xz[i, 0] + v[i, 0] * w[i] * k_ * e, max(ground(xz[i, 0] + v[i, 0] * w[i] * k_ * e, xz[i, 1] + v[i, 1] * w[i] * k_ * e), y[i] - 0.1) + up + (0.02 * math.sin(i * 1.9 + e * 2) if mat else 0), xz[i, 1] + v[i, 1] * w[i] * k_ * e) for e in (-1, -0.4, 0.4, 1)] for i in range(len(xz))]), col); g.n = np.where(g.n[:, 1:2] < 0, -g.n, g.n); d.add(g, "cloth" if mat else bed, gloss=gl, small=False, cast=not mat, **({"mat": "glass", "both": True} if mat else {}))
    for i in range(len(xz)):
        for sg in (-1, 1):
            if h.u() < 0.85 * stones:
                pebble(xz[i] + v[i] * sg * (w[i] * 1.25 + h.u(0, 0.22)) + t[i] * h.g(0.12), h.u(0.13, 0.36), h, y[i] + 0.1)
        if h.u() < 0.35 * stones:
            pebble(xz[i] + v[i] * w[i] * h.u(-0.5, 0.5), h.u(0.08, 0.17), h, y[i] + 0.1)
        if h.u() < 0.5:
            sg = 1 if h.u() < 0.5 else -1; c = xz[i] + v[i] * sg * (w[i] * 1.5 + h.u(0.1, 0.7)); fern((c[0], ground(*c) - 0.03, c[1]), h, h.u(0.45, 0.95), name=h.pick(["fern", "fern", "big_leaf", "grass_a", "fern"]), n=3)
    return xz, y


def strands(p, y1, out, h, n=6, wide=0.6, speed=1.5, yaw=0.0):
    """Water that falls a long way in threads and forgets to arrive all at once."""
    s_ = A([math.cos(yaw), 0, -math.sin(yaw)]); T = math.sqrt(2 * (p[1] - y1) / 9.8)
    for i in range(n):
        e = (i + 0.5) / n - 0.5; o = A(p) + s_ * e * wide + UP * h.g(0.01); sp = speed * h.u(0.75, 1.15); ts = np.linspace(0, T, 12); path = [o + A(out) * sp * t - UP * 4.9 * t * t + s_ * (0.05 * math.sin(t * 5 + i * 2) * t) for t in ts]; r = np.interp(ts, [0, T * 0.2, T], [0.055, 0.032, 0.016]) * h.u(0.7, 1.2)
        tube(path, r, 5, lin("#dff0ee"), layer="cloth", small=False)
    g = sheet(A([[A(p) + s_ * wide * e * (1 - 0.35 * t / T) + A(out) * speed * 0.95 * t - UP * 4.9 * t * t for e in (-0.5, 0, 0.5)] for t in np.linspace(0, T, 12)]), lin("#cfe8e4")); d.add(g, "cloth", mat="glass", both=True, gloss=1.0, small=False, cast=False)
    return A(p) + A(out) * speed * T - UP * (p[1] - y1)


def water_lost():
    """The channel ends in the air, so that is where the water goes: down into a bowl of stones, on down the ravine, into a pool that somebody has made nice."""
    h = Hand(581); lev, at, yaw, L = AQ["U2"]; p = at(L + 0.12, lev(L) + 0.08, 0); u = ahead(yaw); land = strands(p, float(ground(p[0], p[2] + 1.6)) + 0.35, u, h, 6, 0.62, 0.9, yaw); c = A([land[0], land[2]]); g = float(ground(*c)); top = float(max(ground(*(c + A([math.sin(a), math.cos(a)]) * 0.9)) for a in np.arange(8) * TAU / 8))
    lvl = g + 0.32; poly = ring(c[0], c[1], 1.02, 10, 0.2, 0.06, h); d.add(prism(poly, g - 0.8, lvl - 0.26), "rock", lin("#b3a893"), small=False, gloss=0.6); q = Geo(np.concatenate([[(c[0], lvl, c[1])], np.stack([poly[:, 0], np.full(10, lvl), poly[:, 1]], 1)]), [(0, 1 + j, 1 + (j + 1) % 10) for j in range(10)], UP, lin("#a5cfc6")); d.add(q, "cloth", mat="glass", both=True, gloss=1.0, small=False, cast=False)
    for j in range(15):
        a = j * TAU / 15 + h.g(0.06)
        if abs((a - math.pi / 2 + math.pi) % TAU - math.pi) > 0.30:
            pebble(c + A([math.sin(a), math.cos(a)]) * h.u(1.05, 1.22), h.u(0.26, 0.46), h, lvl)
    for i in range(9):
        a = h.u(0, TAU); d.add(ball_((c[0] + math.sin(a) * 0.35 * h.u(), lvl + 0.02, c[1] + math.cos(a) * 0.35 * h.u()), h.u(0.04, 0.09), sides=6, rings=4, squash=(1, 0.5, 1)), "cloth", lin("#f2faf8"), small=True)
    way = [(c[0] + 0.9, c[1] + 0.05), (165.8, -262.0), (167.6, -261.4), (169.4, -260.6), (170.6, -260.3), (171.4, -260.0)]; runs(way, 0.95, h)
    # the pool: a dam across the ravine, of blocks from the arches, and what stands behind it
    pc = A([173.2, -258.2]); L_ = 25.30; X0, X1, Z0, Z1 = 169.4, 177.2, -262.4, -256.0; FACES["pool"] = (pc, L_); under = lambda q, k=0.0: float(ground(*q)) < L_ - k
    g = slab(X0, X1, L_ - 0.55, L_ - 0.42, Z0, Z1); d.add(g, "moss", lin("#cdd6bc"), small=False, gloss=0.5, longest=2); d.solid(g, "stone"); w = sheet(A([[(x, L_ + 0.004 * math.sin(x * 3 + z * 2), z) for x in np.linspace(X0, X1, 7)] for z in np.linspace(Z0, Z1 + 0.15, 7)]), lin("#6fb0a0")); w.n = np.where(w.n[:, 1:2] < 0, -w.n, w.n); d.add(w, "cloth", mat="glass", both=True, gloss=1.0, small=False, cast=False)
    H = Dressed(h, moss=0.6); zz = -255.65; k = 0; y_ = 22.4
    while y_ < L_ - 0.1:
        hh = min(0.42, L_ + 0.02 - y_); hh = L_ + 0.02 - y_ if L_ + 0.02 - y_ < 0.6 else hh; x = 169.3 - 0.4 * (k % 2)
        while x < 177.5:
            l = h.u(0.75, 1.15); m = x + l / 2
            if float(ground(m, zz)) < y_ + hh + 0.3:
                H.put((m, y_ + hh / 2, zz + h.g(0.012)), (1, 0, 0), l - 0.015, hh - 0.012, 0.74 + h.g(0.015), stonecol(h, 0.95), "d", wob=0.008)
            x += l
        y_ += hh; k += 1
    x = 169.4
    while x < 177.3:   # its coping, open where it runs over
        l = h.u(0.8, 1.15); m = x + l / 2
        if not (172.95 < x + l and x < 173.55) and float(ground(m, zz)) < L_ + 0.35:
            H.put((m, L_ + 0.12, zz), (1, 0, 0), l - 0.015, 0.2, 0.86, stonecol(h, 1.0), "d", wob=0.012); d.solid(slab(x, x + l, L_ - 0.3, L_ + 0.22, zz - 0.43, zz + 0.43), "stone")
        x += l
    d.solid(slab(169.2, 177.5, 21.6, L_ + 0.02, zz - 0.37, zz + 0.37), "stone"); H.flush()
    for i in range(16):
        q = A([h.u(170.3, 176.4), zz + 0.40]); hang((q[0], L_ + h.u(-0.25, 0.12), q[1]), h.g(0.2), h, h.u(0.6, 1.2), h.pick(["moss_hang", "creeper", "moss_hang"]))
    foot = strands((173.25, L_ + 0.03, zz + 0.38), float(ground(173.25, -254.6)) + 0.1, (0, 0, 1), h, 5, 0.46, 0.7)
    for i in range(60):   # what they threw in and wished for
        q = pc + A([h.g(1.5), h.g(1.3)])
        if under(q, 0.5) and q[1] < -256.2:
            d.add(lathe([(0.0, 0.0), (0.030, 0.0), (0.030, 0.006), (0.0, 0.006)], 8, h.tone(h.pick([lin("#d9a441"), lin("#c9c9c4"), lin("#b8743c")]), 0.1)).at(q[0], L_ - 0.415, q[1]), "metal", gloss=1.0, small=True)
    for i in range(70):   # stones where water and bank meet
        a_ = h.u(0, TAU); r = 0.3
        while r < 5 and under(pc + A([math.sin(a_), math.cos(a_)]) * r, 0.02) and (pc + A([math.sin(a_), math.cos(a_)]) * r)[1] < -256.2:
            r += 0.15
        q = pc + A([math.sin(a_), math.cos(a_)]) * (r + h.g(0.10))
        if q[1] < -256.3 and r < 4.9:
            pebble(q, h.u(0.15, 0.42), h, L_)
            if h.u() < 0.6:
                q = pc + A([math.sin(a_), math.cos(a_)]) * (r + h.u(0.4, 1.0)); fern((q[0], ground(*q) - 0.04, q[1]), h, h.u(0.5, 1.0), name=h.pick(["fern", "fern", "grass_a", "flowers_b", "fern", "big_leaf"]), n=3)
    for j, (x, z) in enumerate(((171.9, -260.2), (172.5, -259.2), (173.0, -258.1), (173.3, -257.0))):   # one crosses on these
        poly = ring(x, z, 0.36, 7, j * 0.7, 0.1, h); d.add(prism(poly, L_ - 0.45, L_ + 0.10), "rock", h.tone(lin("#d8d0be"), 0.06), small=False); d.solid(prism(poly, L_ - 0.45, L_ + 0.10), "stone")
    for i in range(7):   # leaves that float, and two flowers
        a = h.u(0, TAU); q = pc + A([math.sin(a) * 1.5 + 0.6, math.cos(a) * 1.2]) * h.u(0.7, 1.3); r = h.u(0.13, 0.24); n = 11; aa = np.linspace(0.25, TAU - 0.25, n) + h.u(0, TAU); d.add(Geo(np.concatenate([[(q[0], L_ + 0.012, q[1])], np.stack([q[0] + np.sin(aa) * r, np.full(n, L_ + 0.014), q[1] + np.cos(aa) * r], 1)]), [(0, 1 + j, 2 + j) for j in range(n - 1)], UP, h.tone(LEAVES[1], 0.15)), "cloth", both=True, gloss=0.6, small=True)
        if i < 3:
            for ring_, n_, r_, up_ in ((0, 7, 0.085, 0.5), (1, 6, 0.06, 1.1)):
                for j in range(n_):
                    b = j * TAU / n_ + ring_ * 0.4; o = A([q[0] + 0.02, L_ + 0.03, q[1]]); tip = o + A([math.sin(b), up_, math.cos(b)]) * r_; s_ = A([math.cos(b), 0, -math.sin(b)]) * 0.022; m = (o + tip) / 2; d.add(Geo(A([o, m + s_, tip, m - s_]), [(0, 1, 2), (0, 2, 3)], UP, lin("#f7c9d4") if ring_ else lin("#fbe9ee")), "cloth", both=True, small=True)
    runs([(173.3, -254.7), (173.9, -252.4), (174.8, -250.2), (176.0, -248.0), (177.6, -245.6), (179.6, -243.6)], 0.8, h, stones=0.8)
    G = lambda x, z, up=0.0: (float(x), float(ground(float(x), float(z))) + up, float(z)); b_ = (170.15, -258.6)
    d.put("bench_stone", G(*b_), math.radians(85)); d.spot("aq_garden", "sit", G(*b_, 0.45), math.radians(85)); d.put("stone_lantern", G(170.2, -256.7), 0.4); d.lamp(G(170.2, -256.7, 0.95), "#ffb86a", 0.22, 0.9); d.put("ruin_drum_c", G(176.4, -260.4), 1.1); d.put("ruin_drum_a", G(177.4, -255.0), 0.6, 0.9); d.spot("aq_garden_stand", "stand", (172.0, L_ + 0.22, zz), math.pi)
    d.lamp((pc[0], L_ + 0.9, pc[1]), "#8fe8c8", 0.16, 0.7); d.lamp((c[0], lvl + 0.9, c[1]), "#8fd8f0", 0.14, 0.6)
    for i in range(34):
        q = pc + A([h.g(2.6), h.g(2.6)]); d.add(ball_((q[0], ground(*q) + h.u(0.3, 2.6), q[1]), 0.022, sides=5, rings=3), "metal", lin("#b8ff9a"), glow=1.0, small=True)
    for i in range(60):   # green round it, thick at its back
        a = h.u(0, TAU); k = h.u(3.2, 6.4); q = pc + A([math.sin(a), math.cos(a)]) * k
        if not under(q, -0.15) and math.hypot(q[0] - 170.2, q[1] + 258.4) > 1.5 and math.hypot(q[0] - 171, q[1] + 263) > 1.6 or q[1] > -254.6 and abs(q[0] - 174) > 1.2:
            name = h.pick(["fern", "fern", "fern", "big_leaf", "flowers_b", "grass_b", "flowers_a"]); fern((q[0], ground(*q) - 0.04, q[1]), h, h.u(0.6, 1.25) * (0.62 if name == "big_leaf" else 1), name=name, n=3)
    st = stone_stairs((170.6, -265.6), (171.3, -261.4), 1.15, h, side=False); q = [(170.4, float(ground(170.4, -266.0)) + 0.04, -266.0), *thin(st, 2.0), (171.5, float(ground(171.5, -261.2)) + 0.05, -261.2)]; d.walk(q)
    for x, z in ((170.0, -264.8), (171.9, -262.6)):
        dot((x, ground(x, z) + 0.40, z), (-0.3, 0.5, -0.8), 0.07); pebble(A([x, z]), 0.42, h)


def half_way():
    """Along the arches that hold the piers half way up: planks round each pier on timbers let into it, and at the far end somebody's bed with the best view of the sea."""
    h = Hand(591); lines = sorted([s for s in SECOND if -283 < s[0][2] < -264], key=lambda s: s[0][2]); done = []
    for (a, ya, ra, wa), (b, yb, rb, wb) in zip(lines[:-1], lines[1:]):
        gap = b[2] - a[2]
        if gap > 5.4:
            continue
        x = (a[0] + b[0]) / 2 + 1.36; z0, z1 = a[2] + ra - 0.72, b[2] - rb + 0.72; y0, y1 = ya + 0.02, yb + 0.02; n = 3
        for i in range(n):
            xx = x + (i - 1) * 0.27; wood((xx, y0 - 0.03, z0 - h.u(0, 0.25)), (xx, y1 - 0.03, z1 + h.u(0, 0.25)), 0.255, 0.055, h.tone(h.pick(WOODS), 0.12), small=False)
        d.solid(prism(A([(x - 0.42, z0), (x + 0.42, z0), (x + 0.42, z1), (x - 0.42, z1)]), min(y0, y1) - 0.12, (y0 + y1) / 2), "wood"); m = (z0 + z1) / 2
        for z in (m - 0.42, m + 0.42):
            wood((x - 0.75, (y0 + y1) / 2 - 0.13, z), (x + 0.5, (y0 + y1) / 2 - 0.13, z), 0.11, 0.13, h.pick(DARKWOOD), small=False); wood((x - 0.45, (y0 + y1) / 2 - 0.95, z), (x + 0.4, (y0 + y1) / 2 - 0.18, z), 0.08, 0.09, h.pick(DARKWOOD), small=False)
        line3([(x + 0.36, y0 + 1.0, z0 - 0.1), (x + 0.36, (y0 + y1) / 2 + 0.94, m), (x + 0.36, y1 + 1.0, z1 + 0.1)], 0.022, ROPE, 5)
        for z in (z0 + 0.05, z1 - 0.05):
            log((x + 0.36, y0 - 0.15, z), (x + 0.37, y0 + 1.08, z), 0.035, h.pick(BARKS), h, sides=5, segs=1, small=False)
        dot((x - 0.415, y0 + 1.25, m), (1, 0, 0), 0.085); done.append((x, y0, z0, z1))
    if lines:
        m, y, r, w = lines[-1]; FACES["half"] = (lines, done); z = m[2]; x = m[0]   # the bed
        d.add(beam((x - 0.05, y + 0.09, z - 0.95), (x - 0.05, y + 0.09, z + 0.95), 0.74, 0.16, lin("#d8c39a"), ch=0.05), "cloth", small=False); d.add(beam((x - 0.02, y + 0.185, z - 0.45), (x - 0.02, y + 0.185, z + 0.97), 0.80, 0.05, lin("#c9553f"), ch=0.02), "cloth", small=False); d.add(beam((x - 0.05, y + 0.22, z - 0.86), (x - 0.05, y + 0.22, z - 0.52), 0.52, 0.12, CREAM, ch=0.05), "cloth", small=False); d.solid(slab(x - 0.42, x + 0.35, y - 0.1, y + 0.18, z - 0.95, z + 0.95), "cloth")
        d.put("lantern_stand", (x + 0.42, y, z - 1.15), 0.4, 0.9); d.lamp((x + 0.42, y + 0.3, z - 1.15), power=0.7); d.put("books", (x + 0.42, y, z - 0.75), 0.8, 0.9); d.spot("aq_bed", "lie", (x, y + 0.2, z), math.pi if h.u() < 0 else 0.0)
        hang((x - 0.5, y + 2.2, z + 1.2), -math.pi / 2, h, 1.0, "creeper")


def through_the_arch():
    """A rope from the crown of a low arch: from the hill's side through it, out over the garden."""
    h = Hand(593); lines = [s for s in SECOND if abs(s[0][2] + 271.5) < 1.6]
    if not lines:
        return
    m, y, r, w = lines[0]; top = A([m[0], y - 0.55 - 0.40, m[2]]); ex = 160.35; ey = float(ground(ex - 1.2, m[2])) + 0.42; end = A([m[0], max(ey + 0.75, 38.8), m[2]]); FACES["arch_swing"] = (A([ex, ey, m[2]]), top, end)
    line3([top + UP * 0.35, (top + end) / 2 + A([0.02, 0, 0.03]), end - UP * 0.45], 0.032, ROPE, 6); d.add(ball_(end - UP * 0.25, 0.10), "rope", ROPE, small=True); d.line("swing", top, end)
    line3([top + UP * 0.30 + A([math.cos(t) * 0.5, 0.35 * math.sin(t) + 0.3, 0.02 * t]) for t in np.linspace(0, TAU, 9)], 0.03, ROPE, 5)
    # what one jumps from: three planks out from the slope
    poly = A([(ex - 2.2, m[2] - 0.62), (ex, m[2] - 0.62), (ex, m[2] + 0.62), (ex - 2.2, m[2] + 0.62)]); boards(poly, ey, math.pi / 2, h, wide=0.4, ragged=0.14); d.solid(prism(poly, ey - 0.2, ey), "wood")
    for z in (m[2] - 0.5, m[2] + 0.5):
        log((ex - 0.25, ground(ex - 0.25, z) - 0.4, z), (ex - 0.25, ey - 0.05, z), 0.075, h.pick(BARKS), h, sides=7, small=False)
    wood((ex - 0.25, ey - 0.12, m[2] - 0.7), (ex - 0.25, ey - 0.12, m[2] + 0.7), 0.12, 0.13, DARKWOOD[1], small=False); dot((ex - 0.3, ey + 0.003, m[2]), UP, 0.12)


def on_the_walls():
    """Ferns and grass in the joints, thickest where it drips; moss like cushions on the ledges."""
    h = Hand(597)
    for key, n in (("U1", 16), ("U2", 34), ("U3", 22), ("U4", 14), ("T1", 14), ("T2", 6), ("T3", 8)):
        lev, at, yaw, L = AQ[key]; o1 = at(0, 0, 1) - at(0, 0, 0)
        for i in range(n):
            s = h.u(0.4, L - 0.4); sg = 1 if h.u() < 0.5 else -1; dy = -h.pick([0.05, 0.32, 0.34, h.u(0.8, 3.4)]); p = at(s, lev(s) + dy, sg * (0.97 if dy > -0.5 else 0.93)); o = unit(o1 * sg)
            if p[1] < ground(p[0], p[2]) + 0.4:
                continue
            a = math.atan2(o[0], o[2])
            for q in (-0.5, 0.5):
                d.cut(h.pick(["fern", "fern", "grass_a", "fern"]), tuple(p - o * 0.03), a + q + h.g(0.2), scale=h.u(0.28, 0.62), pin="foot", lean=-h.u(0.35, 0.9), tint=h.tone(lin("#cfdcb4"), 0.12), cells=(2, 3), cast=False)
    lev, at, yaw, L = AQ["U2"]; o1 = at(0, 0, 1) - at(0, 0, 0)   # a green beard where the wall is open and it runs over
    for i in range(13):
        s = 6.2 + 2.2 * (i + h.u(0.1, 0.9)) / 13; p = at(s, lev(s) - 0.02, 0.97); a = math.atan2(o1[0], o1[2]); hang(p + unit(o1) * 0.05 * h.u(0.5, 1.6) - UP * h.u(0, 0.25), a + h.g(0.25), h, h.u(0.9, 1.7), h.pick(["moss_hang", "creeper", "moss_hang"]))
    p = at(7.3, lev(7.3) + 0.03, 0.98); strands(p, float(ground(p[0] + 0.7, p[2])) + 0.1, unit(o1), h, 3, 0.5, 0.45, yaw + math.pi / 2)


def spring_inside():
    """Those who come here leave something, and drink."""
    h = Hand(599); y = 55.6; bx0, bx1, bz0, bz1 = 164.0, 166.9, -306.4, -303.9
    for i in range(20):
        q = A([h.u(bx0 + 0.4, bx1 - 0.4), h.u(bz0 + 0.3, bz1 - 0.4)]); d.add(lathe([(0.0, 0.0), (0.030, 0.0), (0.030, 0.006), (0.0, 0.006)], 8, h.tone(h.pick([lin("#d9a441"), lin("#c9c9c4"), lin("#b8743c")]), 0.1)).at(q[0], y + 0.045, q[1]), "metal", gloss=1.0, small=True)
    for x, z, s, n in ((164.05, -306.3, 0.75, "fern"), (166.85, -306.3, 0.8, "fern"), (166.95, -304.4, 0.55, "fern"), (163.4, -306.6, 0.6, "big_leaf"), (167.2, -301.6, 0.6, "fern"), (167.2, -306.4, 0.7, "fern"), (163.35, -301.7, 0.5, "grass_a")):
        fern((x, y + (0.46 if bx0 <= x <= bx1 and z < bz1 else 0.0), z), h, s, name=n)
    for i in range(12):   # down through the hole in the vault, towards the light
        a = h.u(0, TAU); p = A([165.3 + 0.95 * math.sin(a), 60.05 - 0.25 * abs(math.sin(a)), -303.75 + 1.05 * math.cos(a)]); hang(p, a + math.pi + h.g(0.3), h, h.u(0.7, 1.3), h.pick(["creeper", "moss_hang", "creeper"]))
    for i in range(24):   # and over the roof
        x, z = h.u(162.6, 168.0), h.u(-307.0, -301.0); f = (x - 165.3) / 2.6; yy = 58.1 + 0.78 * 2.75 * math.sqrt(max(0, 1 - f * f)); fern((x, yy - 0.08, z), h, h.u(0.3, 0.65), name=h.pick(["grass_a", "fern", "grass_b", "flowers_b"]), n=2)
    for i in range(16):
        s = h.u(-307, -301); sg = -1 if i % 2 else 1; hang((165.3 + sg * 2.72, 58.05 + h.u(-0.1, 0.15), s), sg * math.pi / 2 + h.g(0.2), h, h.u(0.8, 1.5), "creeper")
    p = A([164.42, y + 1.02, bz0 + 0.12]); nail(p, (0, 0, 1)); line3([p, p + A([0.05, -0.22, 0.05]), p + A([0.12, -0.36, 0.06])], 0.007, IRON, 4, small=True); d.add(lathe([(0.0, 0.0), (0.036, 0.0), (0.042, 0.085), (0.039, 0.085), (0.034, 0.006), (0.0, 0.006)], 10, lin("#c9ccce")).at(*(p + A([0.13, -0.46, 0.07]))), "metal", gloss=0.8, both=True, small=True)
    for i, (x, z, s) in enumerate(((166.45, -303.98, 1.0), (166.62, -304.05, 0.7), (166.3, -304.06, 0.8))):   # three lights on the rim
        d.add(lathe([(0.0, 0.0), (0.035, 0.0), (0.033, 0.12 * s), (0.0, 0.11 * s)], 8, CREAM).at(x, y + 0.48, z), "plaster", small=True); d.add(ball_((x, y + 0.48 + 0.12 * s + 0.03, z), 0.016, sides=5, rings=4, squash=(1, 1.9, 1)), "metal", lin("#ffd48a"), glow=1.0, small=True)
    d.lamp((166.45, y + 0.8, -304.0), "#ffb45e", 0.14, 0.8); d.lamp((165.4, y + 1.0, -305.4), "#8fd8f0", 0.12, 0.6)


def aqueduct_green():
    water_lost(); half_way(); through_the_arch(); on_the_walls(); spring_inside()
# ---------------------------------------------------------------- the young wood between the old trees, and what grows on the ground
YOUNG = [lin(c) for c in ("#8fb455", "#7fa64b", "#a3bd64", "#6f9a4a", "#89ab5f")]


def all_lines():
    """What nothing may stand in the way of: (a, b, room to each side, how far over it is free)."""
    out = []
    for w in d.walks:
        out += [(A(a, float), A(b, float), 1.35, 2.6) for a, b in zip(w[:-1], w[1:])]
    for r in d.routes:
        L = [A(w["p"] if isinstance(w, dict) else w[:3], float) for w in r["line"]]; out += [(a, b, 1.7, 3.4) for a, b in zip(L[:-1], L[1:])]; s = A(r["start"][:3], float); out.append((s, L[0], 2.2, 3.0))
    for k, l in enumerate(d.lines):
        out.append((A(l["a"], float), A(l["b"], float), 1.3, 1.0))
    for w in FACES.get("ways", {}).values():
        out += [(A(a, float), A(b, float), 1.5, 2.6) for a, b in zip(w[:-1], w[1:])]
    return A([q[0] for q in out]), A([q[1] for q in out]), A([q[2] for q in out]), A([q[3] for q in out])


def free_at(x, z, y0, y1, r, lines, more=0.0):
    """Nothing of it within r of the upright from y0 to y1 at (x, z)."""
    a, b, room, over = lines; p = A([x, z]); u = (b - a)[:, [0, 2]]; w = p[None] - a[:, [0, 2]]; t = np.clip((w * u).sum(1) / np.maximum((u * u).sum(1), 1e-9), 0, 1); y = a[:, 1] + (b[:, 1] - a[:, 1]) * t; e = w - u * t[:, None]
    return not bool(np.any((y - 0.4 <= y1) & (y + over >= y0) & (np.hypot(e[:, 0], e[:, 1]) < room + r + more)))


def off_poly(p, poly):
    """How far outside of a floor a point is, m (0 inside)."""
    P0 = A(poly, float); q = np.roll(P0, -1, 0); u = q - P0; w = A(p, float)[None] - P0; t = np.clip((w * u).sum(1) / np.maximum((u * u).sum(1), 1e-9), 0, 1); e = np.hypot(*(w - u * t[:, None]).T).min(); s = u[:, 0] * w[:, 1] - u[:, 1] * w[:, 0]
    inside = False
    for (x0, z0), (x1, z1) in zip(P0, q):
        if (z0 > p[1]) != (z1 > p[1]) and p[0] < (x1 - x0) * (p[1] - z0) / (z1 - z0) + x0:
            inside = not inside
    return 0.0 if inside else float(e)


def young(x, z, high, h, wide=1.75, lean=None):
    """A slim tree, three arms, four lumps of light leaves."""
    g = float(ground(x, z)); k = h.u(0, TAU); ln = A([math.sin(k), 0, math.cos(k)]) * (h.u(0.3, 1.3) if lean is None else lean); r = 0.10 + 0.010 * high; col = mix(h.pick(BARKS), lin("#b9ad97"), h.u(0.2, 0.75)); s = np.linspace(0, 1, 6)
    path = A([[x, g - 0.4, z]]) + ln * (s[:, None] ** 1.6) + UP * ((high + 0.4) * s)[:, None] + A([[0.14 * math.sin(k + 5 * q), 0, 0.14 * math.cos(k * 1.7 + 4 * q)] for q in s]); rr = r * (1.45 - 1.05 * s ** 0.7); rr[0] *= 1.35; tube(path, rr, 7, np.stack([mix(col, MOSS * 0.9, 0.5 * (1 - q) ** 2) for q in s]))
    d.block(x - r, x + r, g - 0.2, g + min(high * 0.7, 5.0), z - r, z + r, "wood", SMOOTH); L = [(path[-1] + UP * 0.35, (wide, wide * 0.72, wide))]; a0 = h.u(0, TAU)
    for i in range(3):
        f = 0.60 + 0.13 * i; o = path[0] * (1 - f) + path[-1] * f + ln * (f ** 1.6 - f); a = a0 + i * 2.2 + h.g(0.2); m = wide * (1.18 - 0.16 * i) * h.u(0.9, 1.15); e = o + ahead(a, m) + UP * m * h.u(0.55, 0.85); tube([o, (o + e) / 2 + ahead(a, 0.12) - UP * 0.1, e], [r * 0.55, r * 0.38, 0.03], 5, col); w = wide * h.u(0.72, 0.9); L.append((e + UP * 0.2, (w, w * 0.62, w)))
    cards(L, h, 1.02, 0.62, YOUNG, low=-0.45, sway=0.5)


def young_wood():
    """Where nobody runs, sits or looks out: the wood that grows up between them. It makes the place a wood, and frames what one sees through it."""
    h = Hand(911); lines = all_lines(); decks = [(FACES[k][1], FACES[k][2]) for k in FACES if isinstance(FACES[k], tuple) and len(FACES[k]) == 3 and hasattr(FACES[k][2], "shape") and getattr(FACES[k][2], "ndim", 0) == 2]; huts = []
    xz, lev, w = FACES["stream"]; got = []; bole = [(TREES[k][0], 3.6) for k in TREES]; spots = [A(s["p"], float) for s in d.spots]; put = [A(q[1], float) for q in d.props]
    want = [(-226.0, -176.0), (-231.5, -170.5), (-209.0, -197.0), (-222.0, -199.0), (-228.0, -196.0), (-198.0, -187.5), (-195.0, -194.0), (-236.0, -175.0), (-190.0, -176.5), (-184.0, -178.5), (-175.0, -190.0), (-173.5, -168.0), (-180.0, -162.0), (-199.0, -158.0), (-228.5, -152.0), (-233.0, -158.0), (-192.0, -204.0), (-214.0, -211.0), (-226.0, -211.0), (-246.0, -194.0), (-250.5, -177.0), (-243.0, -168.0), (-171.0, -178.5), (-160.0, -178.0), (-165.0, -196.0), (-196.0, -215.0), (-187.0, -158.0), (-205.5, -190.0), (-238.0, -163.0), (-203.0, -147.0)]
    for x0, z0 in want:
        for k in range(14):
            x, z = x0 + (h.g(1.1) if k else 0), z0 + (h.g(1.1) if k else 0); g = float(ground(x, z)); high = h.u(7.5, 12.5); wide = h.u(1.45, 2.0)
            if any(np.hypot(x - q[0], z - q[1]) < 5.2 for q in got) or any(np.hypot(x - c[0], z - c[1]) < r for c, r in bole) or np.hypot(xz[:, 0] - x, xz[:, 1] - z).min() < 1.9 or np.hypot(x + 211.5, z + 160.0) < 7.0:
                continue
            if not free_at(x, z, g, g + high * 0.62, 0.35, lines) or not free_at(x, z, g + high * 0.62, g + high + wide * 1.5, wide * 1.7, lines, -0.9):
                continue
            if any(off_poly((x, z), P0) < (0.8 if y > g + high * 0.62 + 0.5 and y - 1 > g + high else wide * 1.5 if y + 4.5 > g + high * 0.55 and y - 1 < g + high + wide else 0.8) for y, P0 in decks):
                continue
            if any(np.hypot(x - s[0], z - s[2]) < (1.3 if s[1] - g < 3 else 2.4) for s in spots) or any(np.hypot(x - s[0], z - s[2]) < 1.1 and abs(s[1] - g) < 2.5 for s in put):
                continue
            young(x, z, high, h, wide); got.append((x, z)); break
    return got


def carpet():
    """Ferns, flowers, big leaves: thick where it is wet and at the edge of the path, never on it."""
    h = Hand(912); lines = all_lines(); xz, lev, w = FACES["stream"]; n = 0; spots = [A(s["p"], float) for s in d.spots]
    def put(x, z, name, k, room=0.0):
        g = float(ground(x, z))
        if not free_at(x, z, g, g + 0.8, 0.0, lines, room - 0.45) or any(np.hypot(x - s[0], z - s[2]) < 0.7 and abs(s[1] - g) < 1.2 for s in spots):
            return 0
        fern((x, g - 0.05, z), h, k, n=2 if name in ("grass_a", "grass_b", "flowers_a", "flowers_b") else 3, name=name); return 1
    for i in range(4, len(xz) - 6, 1):   # along the water
        t = xz[min(i + 1, len(xz) - 1)] - xz[i - 1]; v = A([-t[1], t[0]]) / max(1e-6, float(np.hypot(*t)))
        for s in (-1, 1):
            if h.u() < 0.62:
                c = xz[i] + v * s * (w[i] * 1.15 + h.u(0.15, 0.9)); n += put(c[0], c[1], h.pick(["fern", "fern", "big_leaf", "grass_b", "flowers_a", "fern"]), h.u(0.55, 1.0))
    done = 0
    for wk in d.walks:   # both sides of the paths in the wood, in clumps
        for a, b in zip(wk[:-1], wk[1:]):
            a, b = A(a, float), A(b, float); L = float(np.hypot(*(flat(b) - flat(a))))
            if L < 0.5 or abs(a[1] - float(ground(a[0], a[2]))) > 0.6 or not (-262 < a[0] < -100 or 140 < a[0] < 180) or a[2] < -340:
                continue
            u = (flat(b) - flat(a)) / L; v = A([-u[1], u[0]])
            for q in np.arange(0.6, L, 1.5):
                for s in (-1, 1):
                    if vnoise(A([(a[0] + u[0] * q) * 0.21 + s * 7, 3.0, (a[2] + u[1] * q) * 0.21]), 9) > 0.08 and h.u() < 0.8:
                        c = flat(a) + u * (q + h.g(0.3)) + v * s * h.u(1.15, 2.1); done += put(c[0], c[1], h.pick(["fern", "fern", "grass_a", "flowers_b", "big_leaf", "flowers_a", "grass_b"]), h.u(0.5, 1.0))
    return n, done
# ---------------------------------------------------------------- what is written, and what it says when one reads it
def tell(key, p, face, y, note, off=0.6):
    """Something to read at p, that looks towards face; he stands before it on a floor at y."""
    q = A([p[0], 0, p[-1]]) + ahead(face, off); d.spot(key, "sign", (float(q[0]), float(y), float(q[2])), (face + math.pi) % TAU, note=note)


def off_poly_in(k, q, r, back=0.5):
    """A place on a deck, r out from its tree towards q degrees, drawn in until it stands back from the rim."""
    c = TREES[k][0]; y, poly = FACES[k][1], A(FACES[k][2]); a = math.radians(q); u = A([math.sin(a), math.cos(a)])
    while r > 1.2:
        p = c + u * r; e = np.roll(poly, -1, 0) - poly; w = p[None] - poly; t = np.clip((w * e).sum(1) / np.maximum((e * e).sum(1), 1e-9), 0, 1); far = np.hypot(*(w - e * t[:, None]).T).min(); inside = False
        for (x0, z0), (x1, z1) in zip(poly, np.roll(poly, -1, 0)):
            if (z0 > p[1]) != (z1 > p[1]) and p[0] < (x1 - x0) * (p[1] - z0) / (z1 - z0) + x0:
                inside = not inside
        if inside and far >= back:
            break
        r -= 0.1
    return float((c + u * r)[0]), y, float((c + u * r)[1])


def on_the_deck(k, p, q, r=2.15):
    """From one place on a deck to another, round the tree that stands in it."""
    c, y, poly = TREES[k][0], FACES[k][1], FACES[k][2]; a, b = (math.atan2(e[0] - c[0], e[-1] - c[1]) for e in (p, q)); turn = (b - a + math.pi) % TAU - math.pi; best = None
    for t in (turn, turn - math.copysign(TAU, turn)):
        n = max(1, int(abs(t) / 0.62)); w = [polar3(c, math.degrees(a + t * i / (n + 1)), r, y) for i in range(1, n + 1)]
        if all(off_poly(flat(e), poly) == 0.0 for e in w):
            best = w; break
    return [] if best is None else best


def walks_up():
    """Those who live here go home over the bridges: up the kitchen stair, to the garden, to the beds, to the workshop; and down behind."""
    W = FACES["ways"]; c = {k: TREES[k][0] for k in "ABGH"}; P = lambda p: tuple(float(v) for v in p); st = FACES["A_stair"]; e = lambda a, b: edge(a, c[b], 0.45); foot = [w for w in d.walks if math.dist(w[-1], (-216.6, float(ground(-216.6, -170.6)), -170.6)) < 0.6]
    top = polar3(c["A"], 158, 2.2, 22.0); way = [P(foot[0][-1])] if foot else []; way += [(-219.6, float(ground(-219.6, -169.4)) + 0.02, -169.4), *[P(p) for p in st[::2]], P(st[-1]), P(top), *map(P, on_the_deck("A", top, e("A", "G"))), P(e("A", "G")), *[P(p) for p in W["AG"][::4]], P(e("G", "A")), *map(P, on_the_deck("G", e("G", "A"), e("G", "H"))), P(e("G", "H")), *[P(p) for p in W["GH"][::4]], P(e("H", "G"))]; d.walk(way)
    b_ = (c["B"][0] - 2.9, 25.5, c["B"][1] + 0.6); d.walk([P(e("H", "G")), *map(P, on_the_deck("H", e("H", "G"), e("H", "B"))), P(e("H", "B")), *[P(p) for p in W["HB"][::4]], P(e("B", "H")), *map(P, on_the_deck("B", e("B", "H"), b_)), P(b_)])
    f = FACES["H_foot"]; g = polar3(c["H"], 300, 3.3, 23.5); q = [(-250.0, -196.0), (-250.8, -188.0), (-249.6, -178.0), (-241.0, -171.0), (-232.6, -163.4), (-222.0, -157.0)]; d.walk([P(e("H", "G")), *map(P, on_the_deck("H", e("H", "G"), g)), P(g), (float(f[0]), float(ground(*f)) + 0.03, float(f[1])), *[(x, float(ground(x, z)) + 0.03, z) for x, z in q], (-214.4, float(ground(-214.4, -157.0)) + 0.04, -157.0)])


def told():
    """Every board, list and mark in the trees has one dry line to it; and a few things more to come upon."""
    h = Hand(931); c = {k: TREES[k][0] for k in "ABCDEFGHIM"}; deg = math.radians; G = lambda x, z, up=0.0: (float(x), float(ground(float(x), float(z))) + up, float(z)); Y = 22.0
    a, b = A([-224.9, -140.9]), A([-221.4, -142.1]); m = (a + b) / 2; u = unit(b - a); yaw = math.atan2(-u[1], u[0]); yaw = yaw if math.cos(yaw) > 0 else yaw + math.pi; q = m + A([math.sin(yaw), math.cos(yaw)]) * 0.7
    tell("tree_read_gate", (m[0], 0, m[1]), yaw, float(ground(q[0], q[1])), "Ten trees, nine people, one good saucepan", 0.7)
    tell("tree_read_post", (-226.6, 0, -140.2), yaw + 0.1, float(ground(-226.4, -139.6)), "Post for people in trees. The postman whistles, somebody lets down a basket", 0.7)
    hc = (c["A"][0] - 5.35, c["A"][1] - 0.7); p, a = side_of(hc, 1.95, 9, deg(88), deg(128), Y + 1.7); tell("tree_read_kitchen", p, a, Y, "Whoever eats washes up. Whoever cooks has already eaten")
    at, rad = TREES["A"][1:]; p = at(Y + 1.2) + ahead(deg(159), rad(Y + 1.2)); tell("tree_read_marks", p, deg(159), Y, "How tall they were, by year. The tree is still winning", 0.65)
    p = polar(c["A"], [(203, 5.35)])[0]; tell("tree_read_hoist", (p[0], 0, p[1]), deg(203) + math.pi, Y, "Up: milk, post, the cat. Down: the cat", 0.7)
    hc = (c["C"][0] + 4.45, c["C"][1] + 2.35); p, a = side_of(hc, 2.15, 10, deg(242), deg(278), 26.8); tell("tree_read_library", p, a, 25.2, "Take one, leave one. The last chapter of the crime novel is out on loan")
    x1, z0, z1, yb = c["B"][0] - 3.4, c["B"][1] - 1.55, c["B"][1] + 2.05, 25.5; tell("tree_read_canoe", (x1, 0, (z0 + z1) / 2), deg(90), yb, "Half a canoe. It is the front half, which is the important one", 0.9)
    at, rad = TREES["E"][1:]; p = at(33.3) + ahead(deg(18), rad(33.3)); tell("tree_read_bridge", p, deg(18), 31.6, "One at a time. Two tried once. They are married now", 0.8)
    at, rad = TREES["H"][1:]; p = at(25.2) + ahead(deg(190), rad(25.2)); tell("tree_read_beds", p, deg(190), 23.5, "Two beds, one of them made. That is the guest's", 0.8)
    d.named("boet", "Boet", -203.2, -207.4, 6, "The nest. It is further up."); d.named("biblioteket", "Biblioteket", -188.4, -166.8, 8, "The library. Forty books and one hammock, and it is the hammock that is always out."); d.named("skogsbadet", "Skogsbadet", -181.4, -192.2, 6.5, "The bath. Warm in August. One day in August.")
    walks_up()
    # the radio in the workshop, between the glue and the good intentions
    x0 = c["B"][0] - 7.4; p = A([x0 + 0.42, yb + 1.06, z1 - 0.62]); wood(p + A([0, -0.03, -0.42]), p + A([0, -0.03, 0.42]), 0.34, 0.035, WOODS[2], small=False)
    for s in (-0.32, 0.32):
        wood(p + A([-0.14, -0.30, s]), p + A([0.10, -0.05, s]), 0.03, 0.045, DARKWOOD[1], small=True)
    d.put("radio", tuple(p - UP * 0.012), deg(90)); d.put("bottles", tuple(p + A([0.02, -0.012, 0.3])), 0.7, 0.8); d.spot("tree_radio", "radio", tuple(p), deg(270))
    # on the decks: what one has when one has lived there for nine summers
    for k, n, q, r, w, s, t in (("C", "rug", 14, 2.5, 100, 0.9, None), ("C", "pot_palm", 352, 4.0, 0, 0.9, None), ("C", "pot_fern", 118, 3.6, 0, 0.9, None), ("A", "blackboard", 196, 3.5, 25, 1.0, None), ("A", "pot_geranium", 318, 4.6, 0, 1.0, None), ("A", "pot_geranium", 160, 3.6, 0, 0.85, None), ("A", "crate_oranges", 232, 5.6, 40, 1.0, None), ("B", "board_blank", 208, 4.2, 118, 1.0, None), ("B", "pot_stack", 172, 3.6, 10, 0.9, None), ("B", "pot_agave", 24, 3.2, 0, 0.8, None), ("D", "sewing_machine", 140, 3.6, 320, 0.95, None), ("D", "mirror", 38, 3.6, 218, 0.95, None), ("D", "pot_fern", 325, 3.2, 0, 0.85, None), ("E", "pot_herbs", 268, 3.2, 88, 1.0, None), ("F", "chair_wood", 178, 3.8, 10, 1.0, "#5d8f86"), ("F", "pot_agave", 95, 3.2, 0, 0.75, None), ("H", "pot_palm", 182, 4.2, 0, 0.8, None), ("H", "pot_geranium", 262, 4.4, 0, 0.9, None), ("D2", "sack_open", 178, 2.9, 30, 0.85, None)):
        if k in FACES:
            d.put(n, off_poly_in(k, q, r, 0.55), deg(w), s, t)
    d.put("moped", G(-216.9, -139.2), deg(118), 1.0, "#e0694c")   # whoever wants to be in town before supper
    d.put("solar_panel", (c["B"][0] - 5.6, yb + 2.76, c["B"][1] - 0.4), deg(90), 0.9)
    d.put("scarecrow", G(-239.4, -174.4), deg(150)); d.put("clothes_rack", (*[float(v) for v in polar(c["D"], [(128, 4.0)])[0][:1]], 28.5, float(polar(c["D"], [(128, 4.0)])[0][1])), deg(40), 0.9)


def camp():
    """On the ridge between the wood and the town, where it is flat and one sees the whole bay: a tent that was going to be there one night."""
    h = Hand(941); deg = math.radians; G = lambda x, z, up=0.0: (float(x), float(ground(float(x), float(z))) + up, float(z)); q = A([-105.4, -165.2])
    w = trail([(-107.4, -176.0), (-108.0, -172.6), (-106.6, -169.0)], 1.0, h); d.walk([(-107.0, float(ground(-107.0, -177.0)) + 0.04, -177.0), *thin(w, 2), G(-105.8, -166.8, 0.02)])
    d.put("tent", G(-109.0, -168.8, -0.02), deg(16), 1.05, "#e0a63a"); d.put("fire_ring", G(q[0], q[1], 0.02), 1.0, 0.85); d.lamp(G(q[0], q[1], 0.5), "#ff9a42", 0.45, 1.9); d.put("trunk_fallen", G(-103.6, -167.4), deg(38), 0.62); d.put("stool", G(-107.3, -164.4), 0.6); d.put("cool_box", G(-107.0, -167.4), 2.2, 1.0, "#7db4cc"); d.put("lantern_stand", G(-107.6, -166.2, 0.02), 0.3); d.lamp(G(-107.6, -166.2, 0.4), power=0.6); d.put("towel_sea", G(-102.6, -163.2, 0.05), 0.6); d.put("cups", G(-104.4, -164.4, 0.03), 0.4); d.put("bucket", G(-110.6, -167.0, 0.02), 0.4); d.put("guitar", G(-104.4, -168.6), 2.4)
    p, r = A(G(-111.2, -165.6)), A(G(-101.8, -169.4)); log(p - UP * 0.4, p + UP * 3.0, 0.05, BARKS[0], h, small=False); log(r - UP * 0.4, r + UP * 3.0, 0.05, BARKS[1], h, small=False); fairy(p + UP * 2.9, r + UP * 2.9, 0.4, h, 2, cols=["#ffd48a", "#ff9a7a", "#8fd8c8", "#ffe9b0"])
    d.spot("ridge_camp_sit", "sit", G(-107.3, -164.4, 0.45), deg(80)); d.spot("ridge_camp_log", "sit", G(-103.6, -167.4, 0.42), deg(322)); d.spot("ridge_camp_lie", "lie", G(-102.6, -163.2, 0.06), 0.6)
    d.named("lagret", "Lägret", -106.4, -166.6, 8, "The camp. For one night, they said."); tell("ridge_camp_read", (-108.6, 0, -167.4), deg(16), float(ground(-108.4, -166.6)), "They are only here for the night. The grass under the tent is from May", 0.9)


def halvvags_terrace():
    """Where the path into the mountain draws breath: a floor of old stones on a shoulder of the hill, a bench, and a milestone nobody has asked for."""
    h = Hand(947); y = 77.6; H = Dressed(h, moss=0.5); x0, x1, z0, z1 = 143.15, 145.65, -318.55, -316.15
    for i in range(3):
        for j in range(2):
            m, n = (x1 - x0) / 3, (z1 - z0) / 2; H.put((x0 + m * (i + 0.5), y - 0.16 + h.u(-0.012, 0.012), z0 + n * (j + 0.5)), (1, 0, 0), m + 0.03, 0.34, n + 0.03, stonecol(h, 0.95), "d", wob=0.014)
    for c in range(6):   # the wall that carries it, course by course, down into the hill
        yy = y - 0.52 - 0.36 * c; out = 0.02 + 0.035 * c
        for (p0, p1, u) in ((A([x0 + 0.1, z1]), A([x1, z1]), A([0, 1])), (A([x1, z1]), A([x1, z0 + 0.1]), A([1, 0]))):
            v = p1 - p0; L = float(np.linalg.norm(v)); v = v / L; t = -0.3 if c % 2 else 0.0
            while t < L - 0.1:
                w = h.u(0.5, 0.95); t0, t1 = max(0.0, t), min(L, t + w); m = p0 + v * (t0 + t1) / 2 + u * (out - 0.2)
                if t1 - t0 > 0.14 and yy + 0.2 > float(ground(m[0], m[1])):
                    H.put((m[0], yy, m[1]), (v[0], 0, v[1]), t1 - t0 + 0.012, 0.37, 0.42 + h.u(-0.03, 0.05), stonecol(h, 0.92), "d", wob=0.016)
                t += w
    d.solid(slab(x0, x1, min(ground(x1, z1), ground(x1, z0)) - 0.4, y, z0, z1), "stone"); H.put((145.95, 76.94, -317.2), (0, 0, 1), 0.9, 0.64, 0.5, stonecol(h), "d", wob=0.02); d.solid(slab(145.7, 146.2, 76.5, 77.26, -317.65, -316.75), "stone"); H.flush()
    d.put("bench_stone", (144.3, y, -318.05), -0.12); d.spot("path_half_sit", "sit", (144.3, y + 0.45, -318.05), -0.12); d.put("km_stone", (143.5, y - 0.03, -316.75), 1.45, 0.9); tell("path_read_half", (143.5, 0, -316.75), 1.6, y, "Half way, says the stone. It does not say to what", 0.75); d.put("lantern_stand", (145.35, y, -318.2), 0.6); d.lamp((145.35, y + 0.4, -318.2), "#ffb45e", 0.24, 0.9)
    d.spot("path_half_photo", "photo", (145.1, y, -316.7), -0.26, note="The old waterway, the town, the sea. In that order, should you slip"); d.named("halvvags", "Halvvägs", 144.4, -317.4, 5, "Half way. The bench is for those who came for the view, and for those who say so.")
    f = math.radians(150); q = A([161.4, 0, -306.6]) + ahead(f, 0.9); tell("path_read_up", (161.4, 0, -306.6), f, float(ground(q[0], q[2])), "The way to the lookout. The map is no longer true, but up is still up", 0.9)
    f = math.radians(100); q = A([-92.6, 0, -181.0]) + ahead(f, 0.9); tell("path_read_ridge", (-92.6, 0, -181.0), f, float(ground(q[0], q[2])), "The town that way, the trees this way. Lunch is where you left it", 0.9)
    for i in range(9):
        a = h.u(0, TAU); fern((lambda x, z: (x, float(ground(x, z)) - 0.03, z))(144.4 + math.sin(a) * h.u(1.8, 2.4), -317.4 + math.cos(a) * h.u(1.6, 2.1)), h, h.u(0.3, 0.55), name=h.pick(["fern", "grass_a", "flower_a", "grass_b"] if "flower_a" in CUT else ["fern", "grass_a", "grass_b"]), n=2, lean=0.5)


def told_aqueduct():
    """Along the water's way."""
    h = Hand(951); lev, at, yaw, L = AQ["U1"]; s = L - 1.15; f = yaw + math.pi if not callable(yaw) else yaw(s) + math.pi; w = 0.74
    if "sign_hopp" in CUT:   # just where one has to
        o = A(at(s, lev(s) + 0.40, w), float); log(o - UP * 0.1, o + UP * 1.62 + A([0.02, 0, 0.03]), 0.045, BARKS[1], h, sides=6, small=False); e = A(at(s, lev(s) + 1.72, w + 0.16), float); sign("sign_hopp", e + ahead(f, 0.05), f, h, 0.92, tilt=0.05); p = A(at(s, 0, 0.35), float); tell("aq_read_jump", p, f, float(lev(s)), "No jumping. It does not say how else one gets across", 0.8)
    d.named("kallan", "Källan", 165.3, -304.0, 6, "The spring. All of it begins here. After that it makes up its own mind."); d.named("groddammen", "Groddammen", 173.2, -259.0, 8, "The frog pool. Nobody built it. It is what the aqueduct dropped.")
    tell("aq_read_spring", (165.4, 0, -303.95), 0.0, 55.6, "Nine degrees, all year. Nobody has told it about summer", 0.55)
    if "sign_stangt" in CUT:
        g = float(ground(166.35, -272.6)); sign("sign_stangt", (166.35, g + 1.72, -272.93), 0.0, h, 1.2, tilt=-0.09); tell("aq_read_works", (166.35, 0, -272.93), 0.0, g, "Closed for repairs. So are the repairs", 0.7)
    tell("aq_read_bed", (163.2, 0, -267.1), 0.0, 45.8, "Half way up. For those who cannot make up their minds", 0.8)
    tell("aq_read_pool", (171.0, 0, -256.6), 0.0, 25.52, "What the aqueduct lost. The frogs call it a success", 0.95)
    p = A([152.7, 0, -194.0]); tell("aq_read_town", p, math.radians(8), float(ground(152.8, -193.3)), "Built to bring the water to the town. The water preferred the valley", 0.7)


def told_shower():
    d.named("malningen", "Målningen", 345.8, -687.8, 4.5, "The painting. Behind the water it is dry. Somebody knew that long before you."); y = 0.87; tell("fall_read_jetty", (322.5, 0, -692.6), math.pi, y, "No hot water, no queue, no complaints in writing", 0.7)
    tell("fall_read_wall", (346.6, 0, -688.9), math.pi, 6.4, "Older than the town, and better than what hangs in the hotel", 0.5)
    if "sign_djup" in CUT:
        tell("fall_read_plank", (342.2, 0, -687.54), 0.0, 17.9, "Deep. Cold. Come. Nobody has found a better way to put it", 0.7)
# ================================================================ Duschen
FX, FZ, LIP, TOP = 346.0, -690.5, 17.4, 17.9   # the water leaves the rock at (FX, LIP, FZ), see FALL in content/places.ts; the shelf over it
FLIGHTS = [((316.6, -691.3, 0.95), (328.0, -691.0, 4.4)), ((328.0, -688.6, 4.7), (318.6, -687.2, 8.2)), ((318.4, -684.6, 8.6), (331.0, -684.2, 13.1), (336.5, -685.0, 15.4), (342.0, -685.2, 17.8))]
LEDGES = [  # x0, x1, z0, z1, height: what one climbs by, in the order of the climb
    (327.0, 332.2, -692.6, -688.4, 4.4), (335.6, 339.2, -693.2, -688.4, 4.8), (339.0, 351.4, -692.8, -686.6, 6.4),
    (351.4, 354.4, -693.4, -691.0, 8.6), (354.4, 357.6, -693.4, -690.6, 10.8), (353.2, 356.4, -690.6, -687.6, 13.1), (350.2, 353.2, -691.0, -688.2, 15.4)]
CAVE = (340.4, 351.2, -691.6, -686.4)


def seg_near(x, z, pts):
    """How far (x, z) is from a path of (x, z, y), and how high the path is there."""
    best = (1e9, 0.0, 0.0)
    for a, b in zip(pts[:-1], pts[1:]):
        dx, dz = b[0] - a[0], b[1] - a[1]; t = min(1, max(0, ((x - a[0]) * dx + (z - a[1]) * dz) / (dx * dx + dz * dz))); q = math.hypot(x - a[0] - dx * t, z - a[1] - dz * t)
        if q < best[0]:
            best = (q, a[2] + (b[2] - a[2]) * t, z - a[1] - dz * t)
    return best


STREAM_UP = [(345.2, -664.5, 18.5), (346.4, -668.0, 18.15), (345.6, -672.0, 17.9), (346.0, -677.5, 17.6)]


def rock_wants(x, z, g, h):
    """What stands at (x, z): [(from, to, what it is like)]."""
    n1, n2 = h.u(), h.g(1.0); pool = ((x - 346.0) / 4.9) ** 2 + ((z + 681.4) / 4.3) ** 2; roof = None
    if 314.0 < x < 324.6 and z < -692.35:
        return []
    if 332.2 < x < 335.6 and z < -688.6:   # the cleft one jumps over
        return [(-9, 0.5 + 1.1 * n1 - 0.6 * max(0.0, -691.5 - z), "wet")]
    if pool < 1.0:
        return [(-9, 16.5 if pool < 0.62 else 17.15, "wet")]
    if abs(x - FX) < 1.75 and -691.3 < z < -685.0:
        top, kind = 17.2, "wet"
    else:
        front = -691.0 + 0.35 * math.sin(x * 1.7) + 0.25 * math.sin(x * 0.61 + 2); ox = max(0.0, 334.5 - x, x - 359.5); on = max(0.0, front - z); os_ = max(0.0, z + 670.0)
        fall = 2.0 * max(0.0, ox - 0.4) ** 1.1 + 9.0 * on + 0.55 * os_ + (h.pick([0, 0, 0.4, 0.8, 1.7, 3.2]) if on == 0 and z < front + 0.75 and abs(x - FX) > 2.6 and not 339.3 < x < 342.2 and ox == 0 else 0)
        top = TOP - fall + 0.05 * n2 - (0.4 if n1 < 0.12 and fall == 0 and abs(x - FX) > 5.5 else 0); kind = "top" if fall < 1.0 else "side"
        if ox > 0 and z > -676:   # beside the shelf the hill is there by itself
            top = min(top, g + 0.6 * n1)
    for f in FLIGHTS:
        q, y, side = seg_near(x, z, [(p[0], p[1], p[2]) for p in f])
        if q < 0.86:
            return [(-9, y, "path")]
        if q < 4.2 and (z < -683.0):
            e = y + (0.5 + 0.5 * n1 if side > 0 and q < 1.7 else -0.5 - 1.5 * n1) - (2.3 * (q - 1.5) if side > 0 and q > 1.7 else 0) - (3.4 * (q - 0.8) if side < 0 else 0)
            if x < 334 and e > top:
                top, kind = e, "side"
    for x0, x1, z0, z1, y in LEDGES:
        if x0 <= x <= x1 and z0 <= z <= z1:
            out = [(-9, y, "path")]
            if CAVE[0] < x < CAVE[1] and z > CAVE[2] and y == 6.4:
                under = 10.3 + 0.55 * n2 * (1 if z > -690.6 else 0.7) + 0.8 * n1 + (1.0 if 343 < x < 349 else 0.3); out.append((under, max(top, 17.0), kind))
            return out
        if x0 - 0.5 <= x <= x1 + 0.5 and z0 - 1.5 <= z < z0:
            top = min(top, y - 0.7 - 2.2 * n1 - 2.0 * (z0 - z)); kind = "side"
    q, y, side = seg_near(x, z, STREAM_UP)
    if q < 0.62:
        return [(-9, y - 0.12, "wet")]
    if q < 2.4 and z > -678:
        top = max(top, y + 0.25 + 0.12 * n2 - 0.35 * max(0, q - 1.3)); kind = "top"
    return [(-9, top, kind)]


def shower():
    h = Hand(601); p = 0.82; X0, X1, Z0, Z1 = 311.0, 372.0, -696.0, -663.0; ni, nj = int((X1 - X0) / p) + 2, int((Z1 - Z0) / (p * 0.866)) + 2; J, I = np.meshgrid(np.arange(nj), np.arange(ni), indexing="ij"); cx = X0 + (I + 0.5 * (J % 2)) * p + h.g(0.075, I.shape); cz = Z0 + J * p * 0.866 + h.g(0.075, I.shape); G = ground(cx, cz)
    N = {0: ((1, 0), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1)), 1: ((1, 0), (1, 1), (0, 1), (-1, 0), (0, -1), (1, -1))}; cell = {}
    for j in range(nj):
        for i in range(ni):
            w = [q for q in rock_wants(float(cx[j, i]), float(cz[j, i]), float(G[j, i]), h) if q[1] > G[j, i] + 0.12 or q[2] in ("path", "wet") and q[1] > G[j, i] - 0.02]
            cell[(i, j)] = w
    LOOK = {"top": ("moss", lin("#eef0dc"), 0.0), "path": ("concrete", lin("#b8ab98"), 0.0), "side": ("moss", lin("#dfe3cc"), 0.0), "wet": ("rock", lin("#f4efe4"), 0.85)}; tops = {k: [] for k in LOOK}; walls = {0: [], 1: [], 2: []}; hard = []; rims = []
    DRY = [lin(q) for q in ("#fffdf8", "#efe8dc", "#fbf0de", "#dcd9d3", "#f4e4cc")]; DARK = [lin(q) for q in ("#fff6e6", "#efe6d8", "#fffaf0")]
    for j in range(1, nj - 1):
        for i in range(1, ni - 1):
            me = cell[(i, j)]
            if not me:
                continue
            nb = [(i + a, j + b) for a, b in N[j % 2]]; c = A([cx[j, i], cz[j, i]]); nc = [A([cx[b, a], cz[b, a]]) for a, b in nb]; vs = [(c + nc[k] + nc[(k + 1) % 6]) / 3 for k in range(6)]; g = float(G[j, i]); wet = abs(c[0] - FX) < 3.9 + 1.3 * math.sin(c[0] * 5.3 + c[1] * 3.1) and c[1] < -685.5; sort = 1 if wet else 0 if h.u() < 0.46 else 2; tone = h.tone(h.pick(DRY if sort == 0 else DARK), 0.08); voff = h.u(0, 4); joint = h.u(0.9, 1.7); green = max(0.0, math.sin(c[0] * 0.8 + 0.6) * math.sin(c[1] * 1.3 + c[0] * 0.31)) * 0.75
            for (b0, t0, kind) in me:
                lay, tint, gloss = LOOK[kind]; o = np.stack([[v[0], t0 - 0.03, v[1]] for v in vs]); m = A([c[0], t0, c[1]]); inn = np.stack([[c[0] + (v[0] - c[0]) * 0.88, t0, c[1] + (v[1] - c[1]) * 0.88] for v in vs]); k6 = np.arange(6); k7 = (k6 + 1) % 6; out = np.stack([[(v[0] - c[0]), 0.5, (v[1] - c[1])] for v in vs])
                T_ = [(6 + 0, 6 + q + 1, 6 + q) for q in range(1, 5)] + [(6 + a, 6 + b, b) for a, b in zip(k6, k7)] + [(6 + a, b, a) for a, b in zip(k6, k7)]; tops[kind].append(Geo(np.concatenate([o, inn]), T_, np.concatenate([unit(out), np.tile(UP, (6, 1))]), h.tone(tint, 0.10)))
                hard.append((np.stack([[v[0], t0, v[1]] for v in vs]), A([(0, q + 1, q) for q in range(1, 5)])))
                if b0 > -8:   # hanging: its lower end is seen
                    lo = np.stack([[v[0], b0, v[1]] for v in vs]); tops["wet"].append(Geo(lo, [(0, q, q + 1) for q in range(1, 5)], (0, -1, 0), tone * 0.62)); hard.append((lo, A([(0, q, q + 1) for q in range(1, 5)])))
                for k in range(6):
                    nk = nb[k]; gn = float(G[nk[1], nk[0]]); low = max(b0, min(g, gn) - 0.5); spans = [(low, t0)]
                    for (b1, t1, _) in cell.get(nk, []):
                        spans = [s for a, b in spans for s in ((a, min(b, b1)), (max(a, t1), b)) if s[1] - s[0] > 0.002]
                    under_ = max([t1 for (b1, t1, _) in cell.get(nk, [])] + [gn]); e0, e1 = vs[(k - 1) % 6], vs[k]; nn = unit(A([nc[k][0] - c[0], 0, nc[k][1] - c[1]])); r0, r1 = unit(A([e0[0] - c[0], 0, e0[1] - c[1]])), unit(A([e1[0] - c[0], 0, e1[1] - c[1]])); L = np.linalg.norm(e1 - e0)
                    if t0 - under_ > 0.9 and nn[2] < -0.3 and c[1] < -682.5:
                        rims.append(((e0[0] + e1[0]) / 2, t0, (e0[1] + e1[1]) / 2, nn, t0 - max(under_, 0.6), kind))
                    for a, b in spans:
                        hard.append((A([[e0[0], a, e0[1]], [e1[0], a, e1[1]], [e1[0], b, e1[1]], [e0[0], b, e0[1]]]), A([(0, 1, 2), (0, 2, 3)]), nn)); cut = [a] + [y for y in np.arange(math.floor(a / joint) * joint + voff % joint, b, joint) if a + 0.12 < y < b - 0.12] + [b]
                        for s, (u, v) in enumerate(zip(cut[:-1], cut[1:])):
                            f = tone * (1 + 0.16 * math.sin(s * 5.1 + voff * 3)); mossy = green * min(1, max(0, 1.25 - (t0 - v) / 2.6)); f = f * (1 - mossy) + f * A([0.72, 1.0, 0.42]) * mossy; f = f * A([1.06, 0.94, 0.76]) if math.sin(s * 2.3 + voff * 11) > 0.93 and not wet else f; damp = 0.5 + 0.5 * min(1, max(0, (u - 0.2) / 1.6)); walls[sort].append((A([[e0[0], u, e0[1]], [e1[0], u, e1[1]], [e1[0], v, e1[1]], [e0[0], v, e0[1]]]), unit(A([nn + r0 * 0.7, nn + r1 * 0.7, nn + r1 * 0.7, nn + r0 * 0.7])), A([f * damp * 0.74, f * damp * 0.74, f, f]), A([[k * 0.47 + voff, u], [k * 0.47 + L + voff, u], [k * 0.47 + L + voff, v], [k * 0.47 + voff, v]]), nn))
    for kind, gs in tops.items():
        if gs:
            d.add(join(gs), LOOK[kind][0], small=False, gloss=LOOK[kind][2], longest=9)
    for w, q in walls.items():
        if q:
            P0 = np.concatenate([a[0] for a in q]); nn = np.stack([a[4] for a in q]); a = np.arange(len(q)) * 4; fn = np.cross(P0[a + 1] - P0[a], P0[a + 2] - P0[a]); bad = (fn * nn).sum(1) < 0; t = np.stack([a, a + 1, a + 2, a, a + 2, a + 3], 1); t[bad] = t[bad][:, [0, 2, 1, 3, 5, 4]]
            d.add(Geo(P0, t.reshape(-1, 3), np.concatenate([a_[1] for a_ in q]), np.concatenate([a_[2] for a_ in q]), uv=np.concatenate([a_[3] for a_ in q])), "rock", uv="own", small=False, gloss=0.7 if w == 1 else 0.0, longest=9)
    P0, T_, n = [], [], 0
    for q in hard:
        t = q[1].copy()
        if len(q) > 2 and np.cross(q[0][1] - q[0][0], q[0][2] - q[0][0]) @ q[2] < 0:
            t = t[:, ::-1]
        elif len(q) == 2:
            pass
        P0.append(q[0]); T_.append(t + n); n += len(q[0])
    d.hard.append((np.concatenate(P0), np.concatenate(T_), 0))
    faces = [q for w in walls.values() for q in w]
    def mark(x, y, r=0.10):   # a dab of paint on the rock one looks at from the sea
        best = None
        for q in faces:
            P_, nn = q[0], q[4]
            if nn[2] < -0.35 and P_[0][1] + 0.05 < y < P_[2][1] - 0.05 and min(P_[0][0], P_[1][0]) - 0.02 <= x <= max(P_[0][0], P_[1][0]) + 0.02:
                m = (P_[0] + P_[1]) / 2
                if best is None or m[2] < best[0][2]:
                    best = (m, nn)
        if best is not None:
            dot((best[0][0], y, best[0][2]), best[1], r)
    for x0, x1, z0, z1, y in LEDGES:
        mark((x0 + x1) / 2 + 0.2, y - 0.42)
    for f in FLIGHTS:
        for a, b in zip(f[:-1], f[1:]):
            for t in np.arange(0.12, 1.0, 2.6 / math.dist(a, b)):
                mark(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t - 0.4, 0.085)
    shower_green(rims); shower_water(); shower_cave(); shower_jetty(); shower_top(); shower_route()
    d.named("duschen", "Duschen", FX, FZ - 4, 34, "The island's shower. One temperature, seventeen metres, no queue.")


def shower_green(rims):
    """What grows on the rock: it hangs from the edges in curtains where the spray reaches, and leaves the edges bare that one climbs by."""
    h = Hand(607)
    for x, y, z, nn, drop, kind in rims:
        thick = 0.5 + 0.5 * math.sin(x * 0.83 + 1.1) * math.sin(y * 0.55 + x * 0.19 + 0.8) + 0.30 * math.exp(-((x - FX) / 7.5) ** 2) - (0.55 if kind == "path" else 0) - (0.5 if abs(x - 340.7) < 1.0 and y > 16 else 0) + 0.12 * h.g(1.0)
        yaw = math.atan2(nn[0], nn[2]); base = A([x, y, z]) + nn * 0.05
        if thick > 0.56:
            for q in range(2 if thick < 0.8 else 3):
                name = h.pick(["creeper", "creeper", "moss_hang", "creeper", "leaves_a"]); size = min(h.u(0.75, 1.5), drop / 1.25); green = h.pick(LEAVES[:3]) * 1.3 if name == "leaves_a" else lin(h.pick(["#a9bf90", "#b9c9a2", "#93ad7e"]))
                hang(base + nn * (0.03 + 0.05 * q) + A([h.g(0.16), -0.03 - 0.30 * h.u(), 0]), yaw + h.g(0.35), h, size, name, np.minimum(1, green), turn=h.g(0.26))
            if drop > 2.4 and thick > 0.75:
                hang(base + nn * 0.10 - UP * h.u(0.8, 1.3), yaw + h.g(0.3), h, h.u(0.9, 1.4), "creeper", lin("#9fb689"), turn=h.g(0.3))
            for q in range(2):
                fern(base - nn * 0.10 + A([h.g(0.2), -0.05, 0]), h, h.u(0.3, 0.55), name=h.pick(["fern", "grass_a", "fern", "leaves_a"]), n=2, lean=0.7, tint=lin("#b7c79c"))
        if kind != "path" and h.u() < 0.16 + 0.25 * max(0, thick - 0.4):
            fern(base - nn * 0.18 - UP * 0.04, h, h.u(0.35, 0.75), name=h.pick(["fern", "fern", "grass_a", "grass_b", "big_leaf"]), n=2, lean=0.5)
    for (cx, cy, cz), n, r, name in (((357.3, 17.6, -689.6), 15, 1.5, "bougain_a"), ((333.4, 9.8, -688.4), 11, 1.35, "bougain_a"), ((361.2, 12.6, -690.6), 6, 0.9, "bougain_b")):   # the two that seeded themselves: one sees them from the sea
        for i in range(n):
            a = h.u(0, TAU); q = r * math.sqrt(h.u()); d.cut(name, (cx + math.sin(a) * q, cy - 0.5 * q + h.u(-0.6, 0.35), cz - 0.55 - h.u(0, 0.5)), math.pi + h.g(0.5), scale=h.u(0.45, 0.85), turn=h.u(0, 6), bow=0.15, tint=h.tone((1, 1, 1), 0.08))


def glass(P0, tint, wrap=False):
    w = sheet(A(P0), lin(tint)); w.n = np.where(w.n[:, 1:2] < 0, -w.n, w.n); d.add(w, "cloth", mat="glass", both=True, gloss=1.0, small=False, cast=False)


def shower_water():
    a = np.linspace(0, TAU, 25); y = 17.66
    glass([[(346.0 + math.sin(t) * 4.9 * r, y + 0.004 * math.sin(t * 5), -681.4 + math.cos(t) * 4.4 * r) for t in a] for r in (0.02, 0.5, 1.04)], "#5fa8a0")
    P0 = [(p[0], p[1], p[2]) for p in STREAM_UP]; S_ = np.linspace(0, 3, 16); X = np.interp(S_, range(4), [p[0] for p in P0]); Z = np.interp(S_, range(4), [p[1] for p in P0]); Y = np.interp(S_, range(4), [p[2] for p in P0]) + 0.06; glass([[(x + e, yy, z) for e in (-0.75, 0, 0.75)] for x, yy, z in zip(X, Y, Z)], "#86b8a8")


def shower_cave():
    """Behind the curtain: a floor to stand on, a painted wall, a lamp somebody keeps filled, a chest of old floats."""
    h = Hand(611); y = 6.4; z = -687.55
    d.add(sheet(A([[(x, y + 0.02 + 3.0 * v, z + 0.05 * math.sin(x * 1.9 + v * 4) + 0.03 * math.sin(x * 4.1)) for x in np.linspace(342.4, 349.6, 13)] for v in np.linspace(0, 1, 6)]), lin("#e9ddc6"), flip=True), "concrete", both=True, small=False); d.solid(slab(342.4, 349.6, y - 0.1, y + 3.0, z, z + 0.7), "stone")
    for sx, k in ((342.15, 0), (349.85, 1)):   # rock grown round it, so that it is a wall and not a board
        yy = y - 0.1
        while yy < y + 3.5:
            hh = h.u(0.5, 1.0); block_(sx + h.g(0.05), yy, yy + hh, z - 0.05 + h.g(0.05), h.u(0.55, 0.72), h.u(0.5, 0.66), h.g(0.10), h.tone(lin("#f6eee0"), 0.08), "rock", ch=0.05, small=False); yy += hh
        d.block(sx - 0.3, sx + 0.3, y - 0.1, y + 3.4, z - 0.32, z + 0.3, "stone", SMOOTH)
    for i in range(15):
        hang((342.3 + 7.4 * (i + h.u(0.2, 0.8)) / 15, y + h.u(3.45, 3.75), z - 0.28 - h.u(0, 0.2)), math.pi + h.g(0.3), h, h.u(0.55, 0.95), h.pick(["moss_hang", "creeper", "moss_hang"]))
    def shape(pts, col, off=0.03):   # what is painted: flat shapes on the wall
        pts = A(pts, float); c = pts.mean(0); n = len(pts); P0 = np.array([[c[0], c[1], z - 0.08 - off]] + [[q[0], q[1], z - 0.08 - off] for q in pts]); T_ = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]; g = Geo(P0, T_, (0, 0, -1), lin(col)); d.add(g, "plaster", both=True, small=False)
    blob = lambda cx, cy, r, n=14, w=0.06: [(cx + math.sin(a) * r * (1 + h.u(-w, w)), cy + math.cos(a) * r * (1 + h.u(-w, w))) for a in np.arange(n) * TAU / n]
    shape(blob(348.2, y + 2.35, 0.36), "#e2a23b", 0.01)
    for i in range(9):
        a = i * TAU / 9 + 0.2; c, s = math.cos(a), math.sin(a); shape([(348.2 + c * 0.46 - s * 0.05, y + 2.35 + s * 0.46 + c * 0.05), (348.2 + c * 0.72, y + 2.35 + s * 0.72), (348.2 + c * 0.46 + s * 0.05, y + 2.35 + s * 0.46 - c * 0.05)], "#e2a23b", 0.012)
    wave = [(342.6, y + 0.25), (343.1, y + 0.9), (343.7, y + 1.75), (344.5, y + 2.3), (345.4, y + 2.42), (346.15, y + 2.1), (346.45, y + 1.65), (346.3, y + 1.32), (345.95, y + 1.55), (345.45, y + 1.72), (344.95, y + 1.5), (344.8, y + 1.05), (345.2, y + 0.62), (346.2, y + 0.42), (347.8, y + 0.36), (349.3, y + 0.42), (349.4, y + 0.2), (346, y + 0.12)]
    def round_(q, closed=True, k=5):   # through the points, as a brush goes
        q = A(q, float); n = len(q); out = []
        for i in range(n if closed else n - 1):
            p0, p1, p2, p3 = (q[(i + j) % n] if closed else q[min(n - 1, max(0, i + j))] for j in (-1, 0, 1, 2))
            out += [0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3) for t in np.arange(k) / k]
        return A(out if closed else out + [q[-1]])
    def stroke(q, wide, col, off):   # thick in the middle, thin at the ends
        q = round_(q, False, 6); t = unit(np.gradient(q, axis=0)); n = np.stack([-t[:, 1], t[:, 0]], 1); f = np.linspace(0, 1, len(q)); b = (wide * (0.25 + 0.75 * np.sin(math.pi * f) ** 0.6) * (1 + 0.12 * np.sin(f * 23)))[:, None] / 2; P0 = np.concatenate([q + n * b, q - n * b]); m = len(q); T_ = [t_ for i in range(m - 1) for t_ in ((i, i + 1, m + i + 1), (i, m + i + 1, m + i))]
        d.add(Geo(np.stack([P0[:, 0], P0[:, 1], np.full(2 * m, z - 0.08 - off)], 1), T_, (0, 0, -1), lin(col)), "plaster", both=True, small=False)
    w = round_(wave)
    from mathutils.geometry import tessellate_polygon
    tri = np.array(tessellate_polygon([[(q[0], q[1], 0) for q in w]]), int).reshape(-1, 3); d.add(Geo(np.stack([w[:, 0], w[:, 1], np.full(len(w), z - 0.10)], 1), tri, (0, 0, -1), lin("#2f7f86")), "plaster", both=True, small=False)
    stroke([(343.35, y + 1.42), (343.85, y + 2.0), (344.55, y + 2.36), (345.4, y + 2.47), (346.15, y + 2.18), (346.5, y + 1.7), (346.38, y + 1.28)], 0.13, "#efe6d0", 0.026)
    stroke([(343.45, y + 1.0), (343.95, y + 1.62), (344.65, y + 2.02), (345.4, y + 2.1)], 0.05, "#7fc0bd", 0.024); stroke([(343.6, y + 0.72), (344.1, y + 1.25), (344.6, y + 1.62)], 0.045, "#7fc0bd", 0.024); stroke([(344.2, y + 0.5), (345.2, y + 0.42), (346.6, y + 0.3), (348.6, y + 0.3)], 0.045, "#7fc0bd", 0.024)
    for k in range(9):
        a = -0.5 + k * 0.33; shape(blob(346.42 + 0.24 * math.sin(a) + h.g(0.03), y + 1.12 - 0.30 * k / 9 + h.g(0.05), h.u(0.02, 0.05), 7), "#efe6d0", 0.027)
    for k, (px, py, s) in enumerate(((343.65, 1.35, 1.0), (346.9, 0.62, 0.8), (348.1, 0.55, 0.9), (344.4, 0.75, 0.7), (347.5, 1.5, 0.75))):   # people on boards: old, thin as matches
        col = ("#8c3b2a", "#2b2a2c", "#8c3b2a", "#e8dfcb", "#2b2a2c")[k]; X, Y = px, y + py; L = 0.3 * s; tilt = (0.9, 0, 0, 0.6, 0)[k]; ca, sa = math.cos(tilt), math.sin(tilt); R = lambda u, v: (X + (u * ca - v * sa) * s, Y + (u * sa + v * ca) * s)
        shape([R(-0.32, 0), R(0, -0.035), R(0.32, 0.02), R(0, 0.03)], col, 0.035); shape([R(-0.03, 0.03), R(0.03, 0.03), R(0.05, 0.3), R(-0.02, 0.3)], col, 0.035); shape([R(-0.22, 0.24), R(-0.2, 0.28), R(0.24, 0.33), R(0.25, 0.28)], col, 0.036); shape([(R(0.02 + 0.055 * math.sin(a), 0.38 + 0.055 * math.cos(a))) for a in np.arange(8) * TAU / 8], col, 0.036)
    for k in range(9):   # hands, by all who have been here
        cx, cy = 342.75 + 0.36 * (k % 3) + h.g(0.05), y + 1.5 + 0.36 * (k // 3) + h.g(0.05); col = h.pick(["#8c3b2a", "#e2a23b", "#2b2a2c", "#d8653f"]); shape(blob(cx, cy, 0.065, 7), col, 0.02)
        for q in range(5):
            a = -0.9 + q * 0.42 + h.g(0.05); c, s = math.sin(a), math.cos(a); L = 0.15 if q else 0.12; shape([(cx + c * 0.05 - s * 0.013, cy + s * 0.05 + c * 0.013), (cx + c * L, cy + s * L), (cx + c * 0.05 + s * 0.013, cy + s * 0.05 - c * 0.013)], col, 0.021)
    # the chest
    cx, cz = 350.0, -688.7; yaw = -0.5; at = turned(cx, cz, yaw)
    for (s0, s1, y0, y1, t0, t1) in ((-0.36, -0.32, 0, 0.42, -0.5, 0.5), (0.32, 0.36, 0, 0.42, -0.5, 0.5), (-0.32, 0.32, 0, 0.42, -0.5, -0.46), (-0.32, 0.32, 0, 0.42, 0.46, 0.5), (-0.32, 0.32, 0.02, 0.06, -0.46, 0.46)):
        g = slab(t0, t1, y + y0, y + y1, s0, s1); g.xf(A([[math.cos(yaw), 0, math.sin(yaw)], [0, 1, 0], [-math.sin(yaw), 0, math.cos(yaw)]]), (cx, 0, cz)); d.add(g, "timber", h.tone(DARKWOOD[1], 0.1), small=False)
    d.block(cx - 0.5, cx + 0.5, y, y + 0.42, cz - 0.36, cz + 0.36, "wood", 0, yaw)
    lid = [at(0.36, y + 0.42, -0.5), at(0.36, y + 0.42, 0.5), at(0.62, y + 1.02, 0.5), at(0.62, y + 1.02, -0.5)]; wood((A(lid[0]) + A(lid[3])) / 2, (A(lid[1]) + A(lid[2])) / 2, 0.05, 0.66, DARKWOOD[1], up=unit(A(lid[3]) - A(lid[0])), small=False)
    for k in range(11):   # glass floats that drifted in from the other side of the sea
        q = at(h.u(-0.24, 0.24), y + 0.30 + 0.12 * (k > 6) + h.u(0, 0.06), h.u(-0.36, 0.36)); c = h.pick(["#6fc0a4", "#7fb7d2", "#a8cf7a", "#d8a85a", "#5f9fb8"]); d.add(ball_(q, h.u(0.09, 0.14), sides=9, rings=6), "metal", lin(c), gloss=1.0, glow=0.55, small=True)
    d.lamp((cx, y + 0.75, cz), "#8fe0c8", 0.25, 0.9); d.put("lantern_stand", (343.2, y, -688.3), 0.4); d.lamp((343.2, y + 0.36, -688.3), "#ffb45e", 0.22, 1.2); d.lamp((349.6, y + 2.2, -688.2), "#ffb45e", 0.2, 0.8)
    log((342.0, y + 0.18, -690.0), (344.6, y + 0.2, -690.35), 0.2, h.pick(BARKS), h, sides=8, segs=3, wob=0.03, solid=True, small=False); d.spot("fall_cave", "sit", (343.3, y + 0.38, -690.2), math.pi)
    d.spot("fall_wall", "stand", (346.6, y, -689.4), 0.0); d.lamp((346.0, 3.0, -692.0), "#8fe0f0", 0.2, 1.4)


def pile(x, z, y0, y1, h, r=0.12):
    log((x, y0, z), (x + h.g(0.03), y1, z + h.g(0.03)), r, h.tone(h.pick(BARKS), 0.1) * 0.85, h, sides=7, segs=4, wob=0.02, small=False); d.block(x - r * 0.8, x + r * 0.8, y0, y1, z - r * 0.8, z + r * 0.8, "wood", SMOOTH)


def shower_jetty():
    """Where his board waits: a jetty of driftwood from the foot of the stair out over deep water."""
    h = Hand(621); x0, x1, z0, z1, y = 321.4, 323.6, -707.0, -692.5, 0.85; poly = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]; boards(poly, y, math.pi / 2, h, wide=0.21, ragged=0.09); d.solid(slab(x0, x1, y - 0.24, y, z0, z1), "wood")
    head = [(x0 - 1.6, z0 - 2.6), (x1 + 2.4, z0 - 2.6), (x1 + 2.4, z0 + 0.6), (x0 - 1.6, z0 + 0.6)]; boards(head, y + 0.02, 0.0, h, wide=0.22, ragged=0.1); d.solid(prism(A(head), y - 0.24, y + 0.02), "wood")
    for x in (x0 + 0.15, x1 - 0.15):
        wood((x, y - 0.15, z0), (x, y - 0.15, z1), 0.12, 0.18, h.pick(DARKWOOD), small=False)
        for z in np.arange(z0 + 0.8, z1 - 1.0, 3.4):
            pile(x + (0.18 if x > 322 else -0.18), z, ground(x, z) - 0.6, y + h.u(0.1, 0.75), h)
    for x, z in ((x0 - 1.5, z0 - 2.5), (x1 + 2.3, z0 - 2.5), (x0 - 1.5, z0 + 0.5), (x1 + 2.3, z0 + 0.5), (322.8, z0 - 2.5)):
        pile(x, z, ground(x, z) - 0.6, y + h.u(0.5, 1.2), h, 0.13)
    for z in (z0 - 2.4, z0 + 0.4):
        wood((x0 - 1.6, y - 0.14, z), (x1 + 2.4, y - 0.14, z), 0.14, 0.2, h.pick(DARKWOOD), small=False)
    d.put("board_rack_6", (320.3, y + 0.02, z0 - 1.0), math.pi / 2); d.spot("rack", "rack", (321.6, y + 0.02, z0 - 1.0), -math.pi / 2, "rack"); d.put("lifebuoy_post", (325.4, y + 0.02, z0 - 2.0), math.pi); d.put("bench_wood", (325.3, y + 0.02, z0 - 0.4), -math.pi / 2); d.spot("fall_bench", "sit", (325.3, y + 0.47, z0 - 0.4), math.pi / 2)
    ladder((324.7, -1.2, z0 - 2.72), (324.7, y, z0 - 2.66), 0.0, h, wide=0.5); light_post(320.0, y, z0 + 0.2, h, math.radians(120), power=1.2); d.put("rope_coil", (323.2, y + 0.02, z0 - 2.1), 0.7); d.spot("fall_fish", "fish", (322.2, y + 0.02, z0 - 2.3), math.pi)
    sign("sign_duschen", (322.5, y + 1.35, -692.60), math.pi, h); d.put("bucket", (323.0, y + 0.02, z0 - 1.6), 0.4); d.put("towel_sea", (324.6, y + 0.03, z0 + 0.1), 1.9, 0.9); d.put("cool_box", (325.3, y + 0.02, z0 - 1.5), 1.2, 1.0, "#e0a63a"); d.put("crate_bottles", (320.6, y + 0.02, z0 - 2.2), 0.3)
    # along the rock to the first stones
    walk_ = [(315.4, -694.3), (x0 + 0.05, -694.3), (x0 + 0.05, -692.45), (315.4, -692.45)]; boards(walk_, y, 0.0, h, wide=0.21, ragged=0.09); d.solid(prism(A(walk_), y - 0.24, y), "wood")
    for zz in (-694.1, -692.7):
        wood((315.4, y - 0.15, zz), (x0, y - 0.15, zz), 0.1, 0.18, h.pick(DARKWOOD), small=False)
    for xx in (315.8, 318.6):
        pile(xx, -694.45, ground(xx, -694.45) - 0.6, y + h.u(0.3, 0.9), h)
    d.put("crab_pot", (315.9, y, -693.9), 0.4); d.put("buoy_ball", (316.5, y, -694.0), 0.4, 0.8, "#e0694c")


def shower_top():
    h = Hand(631)
    # the plank: over the edge west of the water, weighed down by stones
    x = 340.7; y = TOP + 0.10; wood((x - 0.17, y - 0.045, -686.9), (x - 0.17, y - 0.03, -696.0), 0.33, 0.09, WOODS[2], small=False, bow=-0.06, segs=4); wood((x + 0.17, y - 0.045, -687.1), (x + 0.17, y - 0.03, -695.9), 0.33, 0.09, WOODS[0], small=False, bow=-0.06, segs=4); d.solid(slab(x - 0.36, x + 0.36, y - 0.16, y, -695.95, -687.0), "wood", BOUNCE if False else 0)
    wood((x - 0.55, y - 0.14, -691.6), (x + 0.55, y - 0.14, -691.6), 0.16, 0.14, DARKWOOD[0], small=False); d.add(slab(x - 0.35, x + 0.35, y + 0.001, y + 0.006, -695.9, -695.55), "painted", CORAL, small=False)
    for sg in (-1, 1):
        for k in range(2):
            block_(x + sg * (0.62 + 0.1 * k), TOP - 0.05, TOP + 0.32 - 0.1 * k, -687.6 - 0.5 * k, 0.42, 0.5, 0.4 * sg, stonecol(h), "rock", ch=0.05, small=True)
    for sx in (345.15, 346.9):   # stones to cross the outlet on
        d.add(lathe([(0.0, 17.86), (0.40, 17.85), (0.47, 17.78), (0.5, 17.1)][::-1], 8, lin("#b9b09c")).at(sx, 0, -687.3 - 0.2 * (sx > 346)), "rock", small=False); d.solid(prism(ring(sx, -687.3 - 0.2 * (sx > 346), 0.46, 8), 17.0, 17.86), "stone")
    # the boom with the bell, out over the water where one falls past it
    a, b = A([336.2, 9.9, -691.2]), A([341.15, 13.1, -702.5]); FACES["bell"] = b; tube([a - (b - a) * 0.06, a, a + (b - a) * 0.5 + UP * 0.25, b, b + (b - a) * 0.03], [0.16, 0.15, 0.12, 0.08, 0.07], 8, BARKS[0]); line3([b, A([337.0, TOP + 0.3, -690.4])], 0.02); line3([b, A([345.0, 14.5, -691.2]) + A([-2.5, 1.5, 0])], 0.02); d.put("route_bell_only", (b[0], b[1] - 0.12, b[2]), 0.0)
    line3([b - UP * 0.5, b - UP * 4.0], 0.016)
    # a rope down the east side: up it, or down in one go
    r0, r1 = A([352.2, 17.95, -691.6]), A([352.25, 7.0, -692.4]); path = [r0 + (r1 - r0) * t + A([0.05 * math.sin(t * 9), 0, 0.05 * math.cos(t * 7)]) for t in np.linspace(0, 1, 12)]; line3([A([353.2, 18.05, -688.6]), A([352.6, 18.0, -690.4]), *path], 0.03)
    for t in np.linspace(0.12, 0.96, 9):
        p = r0 + (r1 - r0) * t; d.add(ball_(p, 0.055, sides=6, rings=4), "rope", ROPE, small=True)
    d.line("pole", r1, r0, 0.0); log((353.2, 17.6, -688.6), (353.25, 18.7, -688.6), 0.09, BARKS[1], h, sides=7, small=False)
    d.put("bench_wood", (337.4, TOP, -680.5), 0.8); d.spot("fall_top", "sit", (337.4, TOP + 0.45, -680.5), 0.8); d.spot("fall_photo", "photo", (350.6, TOP, -689.6), math.pi, note="Where the water lets go"); d.put("towel", (338.6, TOP + 0.02, -683.0), 0.5)
    if "sign_djup" in CUT:   # what is said at the plank
        log((342.2, TOP - 0.3, -687.6), (342.24, TOP + 1.52, -687.62), 0.05, BARKS[1], h, small=False); sign("sign_djup", (342.2, TOP + 1.2, -687.54), 0.0, h, 1.0)
    d.put("stone_lantern", (342.8, TOP, -676.4), 0.3); d.lamp((342.8, TOP + 0.8, -676.4), power=0.8); d.spot("fall_pool", "sit", (341.0, TOP, -681.0), 1.4)
    for i in range(60):   # green along the edge and in the cracks, thickest where it is wet
        a = h.u(0, TAU); q = h.u(1.05, 1.25); fx, fz = 346 + math.sin(a) * 4.9 * q, -681.4 + math.cos(a) * 4.4 * q
        if fz > -685.5:
            fern((fx, TOP - 0.05, fz), h, h.u(0.4, 0.8), name=h.pick(["fern", "fern", "grass_a", "big_leaf"]), n=2)
    for i in range(16):
        hang((h.u(341, 351), h.u(10.6, 11.4), -691.5 + h.u(0, 0.7)), math.pi + h.g(0.5), h, h.u(0.8, 1.4), "moss_hang")
    fig_ = Hand(633)
    for x, z in ((334.0, -677.0), (356.5, -678.0)):   # two old ones that lean out over the edge
        at, rad = trunk(x, z, 0.42, ground(x, z) + 8.5, 640 + int(x), roots=4, lean=(1.2 if x > 346 else -1.0, -2.0), spread=1.8); crown(at, rad, ground(x, z) + 6, ground(x, z) + 8.2, 4.4, fig_, arms=5, size=1.35, dens=0.8)


def shower_route():
    y = 0.87; L_ = lambda i, fx=0.5, fz=0.5: (LEDGES[i][0] + (LEDGES[i][1] - LEDGES[i][0]) * fx, LEDGES[i][4], LEDGES[i][2] + (LEDGES[i][3] - LEDGES[i][2]) * fz)
    way = [(322.4, y, -696.0), (321.4, y, -693.5), (317.3, y, -693.2), (317.4, 1.2, -691.4), (321.5, 2.45, -691.2), (325.0, 3.5, -691.1), (328.2, 4.4, -691.0), (331.75, 4.4, -691.0, "jump"), (336.4, 4.8, -691.2), (338.6, 4.8, -691.0, "climb"), (339.9, 6.4, -691.0), (343.0, 6.4, -691.5), (348.6, 6.4, -691.6), (350.8, 6.4, -692.0, "climb"), (352.3, 8.6, -692.1), (353.8, 8.6, -692.1, "climb"), (355.2, 10.8, -692.0), (355.2, 10.8, -691.2, "climb"), (355.0, 13.1, -689.8), (353.8, 13.1, -689.5, "climb"), (352.1, 15.4, -689.6, "climb"), (349.6, TOP, -689.0), (348.2, TOP, -687.7, "jump"), (346.9, 17.86, -687.5, "jump"), (345.15, 17.86, -687.3, "jump"), (343.4, TOP, -686.4), (340.9, TOP, -685.6), (340.7, TOP + 0.10, -688.5), (340.7, TOP + 0.10, -695.6, "dive"), (340.7, 0.0, -703.5)]
    q = [w[:3] for w in way]; coins = []
    for k in range(1, len(q)):
        a, b = A(q[k - 1]), A(q[k]); L = np.linalg.norm(b - a); do = way[k - 1][3] if len(way[k - 1]) > 3 else None
        if arc("duschen", k - 1):
            coins += [A(p) for p in arc("duschen", k - 1)]
        elif do == "jump":
            coins += [a + (b - a) * f + UP * (0.95 + 1.1 * 4 * f * (1 - f)) for f in ((0.25, 0.5, 0.75) if L > 2.5 else (0.5,))]
        elif do == "climb":
            coins.append(b + UP * 0.9)
        elif do == "dive":
            coins += [a + A([0, 1.6 - 9.0 * t * t + 5.0 * t, -6.2 * t]) for t in (0.3, 0.6, 0.85, 1.1)]
        else:
            m = int(round(L / 2.3 - 0.35)); coins += [a + (b - a) * (i + 1) / (m + 1) + UP * 0.9 for i in range(m)]
    d.put("route_post", (321.7, y, -696.4), 1.2); d.lamp((321.7, y + 2.42, -696.4), power=0.9); b = FACES["bell"]
    d.route("duschen", "Duschen", "In behind the water, up the other side, out along a plank. After that it is only down.", 4, (322.4, y, -698.5, 0.0), [(329.5, 5.3, -691.0, 1.7), (338.0, 5.7, -691.0, 1.6), (346.0, 7.3, -691.3, 1.9), (355.1, 11.7, -691.6, 1.8), (351.6, 16.3, -689.5, 1.8), (346.0, 18.7, -687.4, 1.9), (340.7, 18.9, -693.5, 1.5), (b[0], b[1] - 0.8, b[2], 2.2)], coins[:58], way)
    d.walk([(322.5, y, -706.0), (322.5, y, -693.4), (317.3, y, -693.3), (317.4, 1.2, -691.4), (322.5, 2.7, -691.2), (328.6, 4.4, -690.9)]); d.walk([(337.8, TOP, -682.0), (339.2, TOP, -686.0), (343.0, TOP, -687.0)])
# ================================================================ the ways between
def steps(H, a, b, wide, h, rise=0.19, wood_=False):
    """A stair in the open, from a to b (x, z): one block a step, each let into the ground; it never goes back down. Returns the middles of its steps."""
    a, b = A(a, float), A(b, float); L = float(np.linalg.norm(b - a)); u = (b - a) / L; v = A([-u[1], u[0]]); yaw = math.atan2(u[0], u[1]); up = ground(*b) >= ground(*a); dy = abs(ground(*b) - ground(*a)); n = max(2, int(round(max(dy / rise, L / 0.75)))); n = min(n, int(L / 0.27)); dep = L / n; ys = []
    for i in range(n):
        q = a + u * dep * (i + 0.5); ys.append(max(ground(*(q + v * w + u * e)) for w in (-wide * 0.35, 0, wide * 0.35) for e in (-dep * 0.4, dep * 0.4)) + 0.05)
    ys = np.maximum.accumulate(ys) if up else np.maximum.accumulate(ys[::-1])[::-1]; ys = A(ys)
    for i in (range(1, n) if up else range(n - 2, -1, -1)):   # no step higher than a knee
        j = i - 1 if up else i + 1
        if ys[i] - ys[j] > 0.34:
            for k in (range(i - 1, -1, -1) if up else range(i + 1, n)):
                need = ys[i] - 0.34 * abs(i - k)
                if ys[k] < need:
                    ys[k] = need
                else:
                    break
    out, side = [], []
    for i in range(n):
        q = a + u * dep * (i + 0.5); y = float(ys[i]); low = min(ground(*(q + v * w + u * e)) for w in (-wide / 2, wide / 2) for e in (-dep / 2, dep / 2)) - 0.25; w = wide + h.u(-0.08, 0.1); hh = max(0.22, min(y - low, 0.42))
        if y - low > 0.5:   # it stands clear of the hill: a wall of small stones carries it
            for e in (-1, 1):
                r0, r1 = q + v * e * (w / 2 - 0.045) - u * (dep / 2 + 0.004), q + v * e * (w / 2 - 0.045) + u * (dep / 2 + 0.004); side.append(Geo(A([[r0[0], low, r0[1]], [r1[0], low, r1[1]], [r1[0], y - 0.3, r1[1]], [r0[0], y - 0.3, r0[1]]]), [(0, 1, 2), (0, 2, 3)] if e * (u[0] * v[1] - u[1] * v[0]) < 0 else [(0, 2, 1), (0, 3, 2)], (v[0] * e, 0, v[1] * e), h.tone(lin("#efe6d8"), 0.05)))
            for e in ((-1,) if i == 0 else ()) + ((1,) if i == n - 1 else ()):
                r0, r1 = q + u * e * dep / 2 - v * (w / 2 - 0.045), q + u * e * dep / 2 + v * (w / 2 - 0.045); side.append(Geo(A([[r0[0], low, r0[1]], [r1[0], low, r1[1]], [r1[0], y - 0.3, r1[1]], [r0[0], y - 0.3, r0[1]]]), [(0, 1, 2), (0, 2, 3)], (u[0] * e, 0, u[1] * e), lin("#efe6d8")))
        H.put((q[0], y - hh / 2, q[1]), (u[0], 0, u[1]), dep + 0.07, hh, w, stonecol(h, 0.95), "d", wob=0.012); g = slab(-wide / 2, wide / 2, min(low, y - 0.4), y, -dep / 2 - 0.01, dep / 2 + 0.01); g.xf(A([[math.cos(yaw), 0, math.sin(yaw)], [0, 1, 0], [-math.sin(yaw), 0, math.cos(yaw)]]), (q[0], 0, q[1])); d.solid(g, "stone"); out.append((float(q[0]), y, float(q[1])))
    if side:
        d.add(join(side), "stone_wall", small=False, longest=9)
    return out


def trail(pts, wide, h, steep=0.24, stones=0.62, every=1):
    """A footpath along points (x, z): flat stones where it is level, steps where it climbs. Returns the way in x, y, z."""
    H = Dressed(h, moss=0.5); way = []
    for a, b in zip(pts[:-1], pts[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1]); n = max(1, int(L / 3.0)); m = [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n + 1)]; gs = [ground(*q) for q in m]; k = 0
        while k < n:   # pieces that climb together become one stair
            s = abs(gs[k + 1] - gs[k]) / (L / n); e = k + 1
            while e < n and (abs(gs[e + 1] - gs[e]) / (L / n) > steep) == (s > steep) and ((gs[e + 1] > gs[e]) == (gs[k + 1] > gs[k]) or s <= steep):
                e += 1
            if s > steep:
                way += steps(H, m[k], m[e], wide, h)
            else:
                stone_path([m[k], m[e]], wide * 0.62, h, size=stones, gaps=0.12); q = np.linspace(0, 1, max(2, int(L / n * (e - k) / 3.0) + 1)); way += [(m[k][0] + (m[e][0] - m[k][0]) * f, ground(m[k][0] + (m[e][0] - m[k][0]) * f, m[k][1] + (m[e][1] - m[k][1]) * f) + 0.04, m[k][1] + (m[e][1] - m[k][1]) * f) for f in q]
            k = e
    H.flush(); return way


def thin(way, every=3.5):
    """A walk wants a point now and then, not one a step; but it must not leave the stair."""
    out = [way[0]]
    for i, p in enumerate(way[1:-1], 1):
        q = out[-1]; far = math.dist(p, q); dirs = (A(way[i + 1]) - A(p)) @ (A(p) - A(q)) / max(1e-6, np.linalg.norm(A(way[i + 1]) - A(p)) * np.linalg.norm(A(p) - A(q)))
        if far > every or dirs < 0.93 and far > 0.8:
            out.append(p)
    return out + [way[-1]]


def path_light(x, z, h, yaw=None):
    light_post(x, float(ground(x, z)), z, h, h.u(0, 6) if yaw is None else yaw)


def paths():
    h = Hand(701)
    # from the gap in the town's west wall: a bridge to a trestle, another to the ridge
    y = 24.05; z = -183.0; tx, ty = -57.2, 22.4; rx = -87.4; ry = float(max(ground(rx, z + e) for e in (-0.8, 0, 0.8))) + 0.08
    poly = [(-41.4, z - 1.15), (-37.95, z - 1.15), (-37.95, z + 1.15), (-41.4, z + 1.15)]; deck("gate", poly, y, 0.0, h)
    for sx in (-41.2, -38.6):
        for sz in (-1.0, 1.0):
            log((sx, ground(sx, z + sz) - 0.4, z + sz), (sx, y - 0.2, z + sz), 0.1, BARKS[0], h, small=False)
    for sz in (-1.08, 1.08):
        rail([(-41.3, y, z + sz), (-38.0, y, z + sz)], h, white=True)
    T = [(tx - 1.6, z - 1.6), (tx + 1.6, z - 1.6), (tx + 1.6, z + 1.6), (tx - 1.6, z + 1.6)]; deck("trestle", T, ty, math.pi / 2, h)
    for sx in (-1.35, 1.35):
        for sz in (-1.35, 1.35):
            fx, fz = tx + sx * 1.5, z + sz * 1.7; g = ground(fx, fz); log((fx, g - 0.4, fz), (tx + sx, ty - 0.24, z + sz), 0.12, BARKS[1], h, sides=8, small=False); d.block(tx + sx * 1.25 - 0.12, tx + sx * 1.25 + 0.12, g, ty - 0.3, z + sz * 1.35 - 0.12, z + sz * 1.35 + 0.12, "wood", SMOOTH)
    for sz in (-1.5, 1.5):
        g = ground(tx, z + sz * 1.6); log((tx - 1.9, g + 1.2, z + sz * 1.5), (tx + 1.5, ty - 0.8, z + sz * 0.95), 0.06, BARKS[2], h, sides=6, small=False); log((tx + 1.9, g + 1.2, z + sz * 1.5), (tx - 1.5, ty - 0.8, z + sz * 0.95), 0.06, BARKS[2], h, sides=6, small=False); rail([(tx - 1.55, ty, z + sz), (tx + 1.55, ty, z + sz)], h)
    b1 = bridge((-41.4, y, z), (tx + 1.6, ty, z), 0.7, h, 1.2); b2 = bridge((tx - 1.6, ty, z), (rx, ry, z), 1.25, h, 1.2, old=0.03)
    d.put("lantern_hang", (tx + 1.3, ty + 2.2, z - 1.5), 0.3); log((tx + 1.3, ty, z - 1.55), (tx + 1.3, ty + 2.35, z - 1.55), 0.06, BARKS[0], h, small=False); d.lamp((tx + 1.3, ty + 1.8, z - 1.4), power=0.9); d.spot("path_trestle", "lean", (tx, ty, z + 1.15), 0.0); d.put("bench_wood", (tx - 0.4, ty, z - 1.2), 0.0); d.spot("path_trestle_sit", "sit", (tx - 0.4, ty + 0.45, z - 1.2), 0.0)
    H = Dressed(h, moss=0.4); H.put((rx - 0.5, ry - 0.2, z), (1, 0, 0), 1.1, 0.42, 1.7, stonecol(h), "d"); d.solid(slab(rx - 1.05, rx + 0.05, ry - 0.6, ry, z - 0.85, z + 0.85), "stone"); H.flush()
    w1 = trail([(rx - 0.9, z), (-97.5, -180.4), (-104, -178), (-110, -176.2), (-122, -174), (-134, -172), (-146, -170), (-156, -169), (-172, -170), (-184, -169.6), (-188.4, -172.0), (-193.4, -171.4), (-196.6, -167.7)], 1.5, h)
    far = [(-38.0, y, z), *[tuple(p) for p in b1[::4]], tuple(b1[-1]), (tx, ty, z), *[tuple(p) for p in b2[::5]], tuple(b2[-1])]; d.walk(far); d.walk([tuple(b2[-1]), *thin(w1)])
    for x, zz in ((-91.4, -184.6), (-107.2, -175.8), (-128.0, -174.6), (-150.0, -168.0), (-168.4, -171.6), (-188.2, -167.4)):
        path_light(x, zz, h)
    d.put("bench_stone", (-126.0, float(ground(-126.0, -171.9)), -171.9), math.radians(20)); d.spot("path_ridge_sit", "sit", (-126.0, float(ground(-126.0, -171.9)) + 0.45, -171.9), math.radians(20)); d.put("signpost", (-92.6, float(ground(-92.6, -181.0)), -181.0), math.radians(100)); d.spot("path_ridge_photo", "photo", (-129.6, float(ground(-129.6, -172.4)) + 0.04, -172.4), 0.1, note="The whole bay. Count the surfers, then count again")
    d.put("cairn", (-116.4, float(ground(-116.4, -177.2)), -177.2), 0.4)
    # through the village: from the plank bridge to the square, and from the road up to it
    c1 = FACES.get("over"); w2 = trail([(-201.9, -171.6), (-207.6, -168.4), (-210.8, -163.6)], 1.5, h); d.walk([w1[-1], (-199.3, float(ground(-199.3, -169.7)) + 0.75, -169.7), *thin(w2, 3)])
    w3 = trail([(-222.8, -139.6), (-221.4, -145.0), (-219.0, -151.4), (-214.4, -157.0)], 1.6, h); d.walk([(-228.982, 8.98, -131.475), (-224.0, 8.9, -136.6), *thin(w3, 3), (-210.8, float(ground(-210.8, -163.6)) + 0.04, -163.6)]); w4 = trail([(-213.0, -165.6), (-216.6, -170.6)], 1.3, h); d.walk([(-210.8, float(ground(-210.8, -163.6)) + 0.04, -163.6), *thin(w4, 3)])
    d.put("trail_sign", (-225.0, float(ground(-225.0, -139.4)), -139.4), math.radians(20)); path_light(-220.2, -142.6, h)
    # beside the aqueduct: from the town, under its last arches, up the hill in bends, along it to the spring
    w5 = trail([(150.4, -193.6), (146.3, -197.4), (145.7, -201.3), (154.2, -205.2), (145.8, -210.8), (155.4, -214.6), (149.2, -220.8), (156.6, -225.6), (156.4, -231.4), (153.6, -238.4), (151.4, -246.4), (150.6, -256.0), (151.8, -266.0), (152.8, -276.0), (154.4, -286.0), (156.0, -294.0), (158.0, -301.0), (159.6, -304.0)], 1.4, h); d.walk([(147.4, 24.05, -185.1), (150.4, 24.05, -192.9), (150.4, 23.83, -193.5), *thin(w5)[1:]])
    # the street ends in a wall with a gap here, and the hill outside lies half a metre lower: a stone to step on
    sill = Dressed(Hand(78)); sill.put((150.4, 23.68, -193.55), (1, 0, 0), 1.9, 0.30, 0.66, stonecol(sill.hand), "d", wob=0.012); sill.flush(); d.solid(slab(149.46, 151.34, 23.1, 23.83, -193.88, -193.22), "stone")
    for x, zz in ((143.6, -200.8), (156.4, -214.0), (158.2, -226.6), (150.0, -248.0), (150.6, -268.4), (155.6, -296.4)):
        path_light(x, zz, h)
    for x, zz, w in ((150.2, -258.2, 95), (152.0, -272.4, 85)):
        d.put("bench_stone", (x, float(ground(x, zz)), zz), math.radians(w)); d.spot(f"aq_bench_{int(-zz)}", "sit", (x, float(ground(x, zz)) + 0.45, zz), math.radians(w))
    board_on_posts("sign_akvedukt", 152.7, -194.0, math.radians(8), h) or d.put("trail_sign", (152.2, 24.05, -193.4), math.radians(10)); d.spot("aq_photo_low", "photo", (155.2, float(ground(155.2, -233.0)) + 0.04, -233.0), math.radians(110), note="Three hundred years, and not a spoonful of mortar"); gd = float(ground(153.2, -262.6)); d.put("stool", (153.2, gd - 0.02, -262.6), math.radians(80)); d.put("paint_tins", (153.0, gd, -262.0), math.radians(200)); d.spot("aq_draw", "sit", (153.2, gd + 0.43, -262.6), math.radians(80), note="drawing")
    # under the arches, on their sea side: where it drips and everything is green
    w6 = trail([(153.0, -262.8), (158.4, -268.6), (163.4, -272.0), (168.4, -271.6), (170.4, -266.0)], 1.2, h); d.walk([min(thin(w5), key=lambda p: math.dist(p, (151.6, 50.4, -263.0))), *thin(w6, 3)])
    # and on, up into the mountain, to where one stops to look
    w7 = trail([(159.4, -304.6), (156.0, -312.6), (149.8, -306.6), (147.0, -315.4), (143.6, -323.4), (138.6, -314.8), (135.2, -322.6), (137.4, -331.0), (136.0, -338.0), (134.4, -344.0), (133.4, -351.0), (131.4, -356.6), (128.4, -353.0), (126.8, -351.0)], 1.2, h); d.walk([thin(w5)[-1], *thin(w7), *[(x, max(low, float(ground(x, z_)) + 0.03), z_) for x, low, z_ in ((126.4, 114.57, -350.25), (126.0, 113.55, -349.0), (126.0, 113.55, -346.6))], (126.0, 113.55, -341.0)])
    for x, zz in ((157.6, -314.4), (147.9, -314.2), (133.8, -324.0), (137.8, -338.6), (129.8, -356.8)):
        d.put("cairn", (x, float(ground(x, zz)), zz), h.u(0, 6), h.u(0.85, 1.1))
    d.put("trail_sign", (161.4, float(ground(161.4, -306.6)), -306.6), math.radians(150))


RAILS = {}


def leave(name, p, w=0.72):
    RAILS.setdefault(name, []).append((float(p[0]), float(p[-1]), w))


def railings():
    """Round every deck in the trees, open where one leaves it: over a bridge, along an arm, down a stair, up a net."""
    h = Hand(41); c = {k: TREES[k][0] for k in TREES}
    for a, b in ("AB", "AG", "GH", "HB", "CI", "EF", "ID", "DI"):
        leave(a, edge(a, c[b])); leave(b, edge(b, c[a]))
    leave("B", edge("B", c["M"]), 0.6); leave("B", edge("B", c["F"]), 0.6); leave("F", edge("F", c["B"]), 0.6); leave("C", edge("C", c["M"]), 0.6); leave("D2", edge("D2", c["E"]), 0.7); leave("E", edge("E", c["D"]), 0.8)
    leave("A", FACES["A_stair"][-1], 1.0); leave("A", (FACES["A_net"][0] + FACES["A_net"][1]) / 2, 0.8); leave("C", polar3(c["C"], 320, 4.45, 0), 0.9); leave("D", polar3(c["D"], 90, 6.4, 0), 0.75); leave("H", polar3(c["H"], 300, 3.8, 0), 0.75)
    for k, q, r in (("E", 150, 3.4), ("F", 320, 3.5), ("G", 90, 3.62)):
        leave(k, polar3(c[k], q, r, 0), 0.5)
    for k, n, style in (("A", 11, "white"), ("B", None, "log"), ("C", None, "rope"), ("D", None, "log"), ("D2", 8, "rope"), ("E", None, "rope"), ("F", None, "log"), ("G", None, "log"), ("H", None, "rope")):
        _, y, poly = FACES[k]; rim_rail(poly, y, h, RAILS.get(k, []), n, ropes=style == "rope", white=style == "white")


# ================================================================ all of it
PARTS = {"trees": village, **({"aqueduct": aqueduct} if "aqueduct" in globals() else {}), **({"shower": shower} if "shower" in globals() else {}), **({"paths": paths} if "paths" in globals() else {})}


def build(parts=None):
    global d
    d = District("forest", 7); FACES.clear(); TREES.clear(); HEAPS.clear(); RAILS.clear(); AQ.clear(); SECOND.clear()
    for k, f in PARTS.items():
        if parts is None or k in parts:
            f()
    if parts is None or "trees" in parts:
        lived_in(); told()
    if parts is None or "paths" in parts:
        camp(); halvvags_terrace()
    if parts is None or "aqueduct" in parts:
        told_aqueduct()
    if parts is None or "shower" in parts:
        told_shower()
    if parts is None or "trees" in parts:
        young_wood(); carpet()
    for r in d.routes:   # where many have jumped
        mark_jumps([(*w["p"], w.get("do")) if isinstance(w, dict) else tuple(w) for w in r["line"]])
    for q in d.parts:   # what would be inside out: the game draws no backs
        if not q["both"]:
            p, t = q["p"], q["t"]; f = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]); bad = (f * q["n"][t].mean(1)).sum(1) < -1e-7
            if bad.any():
                q["t"] = np.where(bad[:, None], t[:, [0, 2, 1]], t)
    for q in d.spots:
        q["yaw"] = round((q["yaw"] + math.pi) % TAU - math.pi, 3)
    flush()
    return d


def main():
    only = [a.split("=", 1)[1].split(",") for a in sys.argv[1:] if a.startswith("--only=")]
    build(only[0] if only else None).finish(out_dir())


if __name__ == "__main__":
    main()
