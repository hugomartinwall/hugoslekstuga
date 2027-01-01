"""
Surferdude: the coast. What people have built out into the water, and what the water has kept.

    export DYNING_LAND=... DYNING_BUILT=... DYNING_LAYERS=...
    python scripts/dyning/blender/coast.py [OUT_DIR]

Bryggan  the quay, the pier, the fish landing with its boats, the bath house at the end of it, the boat shed on its slip,
         the breakwater and its beacon                                              (x -160..-74, z -46..64)
Byn      twelve huts on stilts round a square of water, the meeting house, the net loft (x 436..512, z -138..-28)
Vraket   the coaster Sigrid, 38 m, in two pieces on the reef                        (round 318, 352)
and what little there is on Storholmen and Lillholmen, and the swing between them.

Everything that stands in the sea is told twice: as it looks, board by board, and as he meets it, in a few clean blocks. The sea was asked
how high it comes at each place (sim/surface.ts, topAt, ten minutes of it): 0.7 m at the landing, 1.2 at the bath house and the beacon, 0.8 in the
village, 2.2 at the wreck's stern. No floor lies lower than that and a bit, but the wreck's, which is a wreck's.

COAST=pier,byn,wreck,isles builds only those (to look at one while working on it). The real run builds all.
"""
import math
import os
import sys

from kit import *
from kit import split_axis
from places import bitten, board, bamboo_wall, chain, fringe, hammock, hip_roof, lash, paddle, saddle, saddle_roof, surface_at, surfboard, thatch, torn, torus  # noqa: F401

d = District("coast", 7)
ONLY = set(filter(None, os.environ.get("COAST", "").split(",")))
wants = lambda name: not ONLY or name in ONLY

# the colours of the coast: what fades, fades towards the sea
# (the timber surface is warm brown by itself: these take the red out of it, as salt does)
WOOD = np.array([0.54, 0.76, 1.0]); WOOD2 = np.array([0.44, 0.62, 0.84]); WOOD3 = np.array([0.68, 0.90, 1.0]); WOODOLD = np.array([0.35, 0.50, 0.70]); WOODNEW = np.array([0.96, 0.96, 0.92]); TAR = np.array([0.10, 0.12, 0.15]); LOG = np.array([0.86, 0.97, 1.0])
WHITE = lin("#f4efe4"); CHALK = lin("#e9e2d0"); FALU = lin("#a4412f"); OCHRE = lin("#e0a94c"); MINT = lin("#a9d3bd"); SEA = lin("#5fa7a4"); TEAL = lin("#2f7f80"); BLUE = lin("#7fb0c9"); CORAL = lin("#e2745a"); MUSTARD = lin("#d99a34"); ROSE = lin("#e6a9a0"); NAVY = lin("#2f4a63"); GREEN = lin("#5f8f5a")
IRON = lin("#3d3a38"); RUST = lin("#8d4a2b"); RUST2 = lin("#6b3a26"); RUST3 = lin("#b87343"); WEED = lin("#4c5a34"); SLIME = lin("#4d4a35"); WET = lin("#6e5f4e")
ROPE = lin("#e8d6b0"); NET = lin("#4f8a86"); STRAW = lin("#f1ddb0"); STRAWDARK = lin("#7f6a4a")


# ======================================================================
# places inside places
# ======================================================================

def flat(what):
    if what is None:
        return []
    if isinstance(what, Piece):
        return flat(what.g)
    if isinstance(what, (list, tuple)):
        return [g for q in what for g in flat(q)]
    return [what]


GRAINED = {"timber", "rope", "bark"}


def grain_of(g):
    """Which way something long runs: the way it is longest."""
    q = g.p - g.p.mean(0)
    return np.linalg.svd(q.T @ q)[0][:, 0]


class F:
    """A frame: what is built in it is told in its own metres, and stands where it stands. The surface is laid on before it is turned, so a wall that stands askew has straight boards."""

    def __init__(self, x=0.0, y=0.0, z=0.0, yaw=0.0, M=None):
        self.M = RY(yaw) if M is None else np.asarray(M, float); self.t = np.array([x, y, z], float); self.a = yaw

    def on(self, x=0.0, y=0.0, z=0.0, yaw=0.0, M=None):
        q = F(); q.M = self.M @ (RY(yaw) if M is None else M); q.t = self.p((x, y, z)); q.a = self.a + yaw
        return q

    def p(self, q):
        return np.asarray(q, float) @ self.M.T + self.t

    def way(self, v):
        return self.M @ np.asarray(v, float)

    def turn(self, a=0.0):
        return (self.a + a + math.pi) % TAU - math.pi

    def bed(self, x, z):
        w = self.p((x, 0, z)); return ground(float(w[0]), float(w[2]))

    # ---- what is seen
    def add(self, what, layer, tint=None, along=None, off=None, solid=False, fabric=None, hold=0, seed=None, **k):
        """As District.add, in this frame. off: where on the surface it begins (None: every piece somewhere else, so no two boards are the same board; 0: all in one)."""
        gs = [g for g in flat(what) if len(g.t)]
        if not gs:
            return self
        out = []; size = LAYERS[layer][0]
        for g in gs:
            if solid:
                self.hard(g, fabric or LAYERS[layer][1], hold, solid)
            al = along if along is not None else grain_of(g) if layer in GRAINED else None
            if off is None:
                q = np.round(g.p[0] * 13.7 + g.p[-1] * 7.1, 2); o = np.array([(q[0] * 0.618 + q[1] * 0.37 + q[2] * 0.77) % 1.0, (q[0] * 0.29 + q[1] * 0.71 + q[2] * 0.47) % 1.0]) * size
            else:
                o = np.asarray(off, float)
            out.append(self.laid(g, al, o))
        g = join(out) if len(out) > 1 else out[0]
        d.add(g, layer, tint, uv="own", **k)
        return self

    def laid(self, g, along, off):
        A = np.eye(3)
        if along is not None:
            y = unit(np.asarray(along, float)); x = np.array([0.0, 1, 0]) if abs(y[1]) < 0.9 else np.array([1.0, 0, 0]); z = unit(np.cross(x, y)); A = np.stack([np.cross(y, z), y, z])
        L = g.p @ A.T; t = g.t; fn = np.cross(L[t[:, 1]] - L[t[:, 0]], L[t[:, 2]] - L[t[:, 0]]); ax = np.argmax(np.abs(fn) * (1.0, 1.02, 1.01), 1)
        old, T, side = split_axis(g.p, t, fn, ax); q = L[old]
        UV = np.where((side == 0)[:, None], q[:, [2, 1]], np.where((side == 1)[:, None], q[:, [0, 2]], q[:, [0, 1]])) + off
        o = Geo.__new__(Geo); k = len(old); o.p = g.p[old] @ self.M.T + self.t; o.n = unit(g.n[old] @ self.M.T); o.c = g.c[old]; o.w = g.w[old]; o.uv = UV; o.e = np.zeros(k); o.kin = np.zeros(k, int); o.m = g.m; o.whole = False; o.t = T
        return o

    def own(self, g, layer, tint=None, **k):
        """With the Geo's own uv (what is cut out of the picture)."""
        g = g.copy(); g.p = self.p(g.p); g.n = unit(g.n @ self.M.T); d.add(g, layer, tint, uv="own", **k); return self

    # ---- what it is to him
    def hard(self, g, fabric="wood", hold=0, how=True):
        q = g.copy(); q.p = self.p(g.p) if how is True else g.p
        if how is True:
            d.solid(q, fabric, hold)
        else:   # a box or a hull is made in the frame it was told in
            n = len(d.hard); d.solid(q, fabric, hold, how); p, t, f = d.hard[n]; d.hard[n] = (self.p(p), t, f)
        return self

    def block(self, x0, x1, y0, y1, z0, z1, fabric="wood", hold=0):
        return self.hard(slab(min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), min(z0, z1), max(z0, z1)), fabric, hold)

    def fence(self, a, b, thick, y0, y1, fabric="wood", hold=0):
        """An unseen upright board from a to b (x, z)."""
        (ax, az), (bx, bz) = a, b; L = math.hypot(bx - ax, bz - az); q = self.on(ax, 0, az, math.atan2(bx - ax, bz - az)); return q.block(-thick / 2, thick / 2, y0, y1, 0, L, fabric, hold)

    # ---- what is said
    def put(self, name, at, yaw=0.0, scale=1.0, tint=None):
        d.put(name, self.p(at), self.turn(yaw), scale, tint); return self

    def cut(self, name, at, yaw=0.0, **k):
        d.cut(name, self.p(at), self.turn(yaw), **k); return self

    def line(self, kind, a, b, yaw=None):
        d.line(kind, self.p(a), self.p(b), None if yaw is None else self.turn(yaw)); return self

    def spot(self, id, kind, at, yaw=0.0, note=None):
        d.spot(id, kind, self.p(at), self.turn(yaw), note); return self

    def lamp(self, at, col="#ffae5a", size=0.35, power=1.0):
        d.lamp(self.p(at), col, size, power); return self


W = F()


# ======================================================================
# timber
# ======================================================================

PILES = []   # x, z, r, how high: what stands in the water and can be hit by a board (PILES=1 prints them: content/piles.ts)
wood = lambda h, v=0.09: h.tone(h.pick((WOOD, WOOD, WOOD2, WOOD3, WOODOLD)), v)


def plank(a, b, w, t, col):
    """A deck board as feet and eyes meet it: its top, its two worn edges, its ends. What is under it is one sheet for the whole deck."""
    a, b = np.asarray(a, float), np.asarray(b, float); e = unit(b - a); s = unit(np.cross((0, 1, 0), e)); u = np.cross(e, s); c = 0.013; q = [s * (w / 2) + u * (t / 2 - 0.02), s * (w / 2) + u * (t / 2 - c * 0.7), s * (w / 2 - c) + u * (t / 2), -s * (w / 2 - c) + u * (t / 2), -s * (w / 2) + u * (t / 2 - c * 0.7), -s * (w / 2) + u * (t / 2 - 0.02)]
    P = np.array([a + q[1], a + q[2], a + q[3], a + q[4], b + q[1], b + q[2], b + q[3], b + q[4], a + q[1] - u * t * 0.8, a + q[1], a + q[4], a + q[4] - u * t * 0.8, b + q[1] - u * t * 0.8, b + q[1], b + q[4], b + q[4] - u * t * 0.8]); n1, n2 = unit(s + u * 0.6), unit(-s + u * 0.6); N = np.array([n1, u, u, n2, n1, u, u, n2, -e, -e, -e, -e, e, e, e, e]); T = [(1, 5, 6), (1, 6, 2), (0, 4, 5), (0, 5, 1), (2, 6, 7), (2, 7, 3), (8, 9, 10), (8, 10, 11), (12, 14, 13), (12, 15, 14)]; g = Geo(P, T, N, col); f = np.cross(P[g.t[:, 1]] - P[g.t[:, 0]], P[g.t[:, 2]] - P[g.t[:, 0]]); bad = (f * N[g.t[:, 0]]).sum(1) < 0; g.t[bad] = g.t[bad][:, ::-1]; return g


def stick(a, b, w, h, col, up=(0, 1, 0)):
    """Sawn timber nobody comes near: six flat sides."""
    a, b = np.asarray(a, float), np.asarray(b, float); e = unit(b - a); s = unit(np.cross(np.asarray(up, float), e)); u = np.cross(e, s); L = np.linalg.norm(b - a); g = slab(-w / 2, w / 2, -h / 2, h / 2, 0, L, col); M = np.stack([s, u, e], 1); return g.xf(M, a)


def hexa(x, z, r, y0, y1, sides=6, turn=0.0):
    a = np.arange(sides) / sides * TAU + turn
    return prism(np.stack([x + np.cos(a) * r, z + np.sin(a) * r], 1), y0, y1)


def pile(h, x, z, top, r=0.15, lean=0.04, sides=7, hard=True, hit=True, flat_top=True, foot=None, tint=None):
    """A log driven two metres into the sea bed: green below, black where the tide goes, silver above."""
    foot = ground(x, z) - 2.0 if foot is None else foot; col = h.tone(LOG if tint is None else tint, 0.07); lx, lz = h.g(lean, 2)
    foot_ = max(foot, ground(x, z) - 0.6); ys = np.array([foot_] + [q for q in (-0.35, 0.12, 0.5) if foot_ + 0.2 < q < top - 0.1] + [top]); s = (ys - ys[0]) / (ys[-1] - ys[0])
    tones = {-0.35: SLIME * 0.8, 0.12: WEED, 0.5: WET * 0.8}
    c = np.array([SLIME * 0.7 if foot < -0.8 else col * 0.7] + [tones[q] for q in (-0.35, 0.12, 0.5) if foot_ + 0.2 < q < top - 0.1] + [col * 1.06])
    path = np.stack([x + lx * (1 - s), ys, z + lz * (1 - s)], 1)
    W.add(sweep(path, tube_profile(r, sides, turn=h.u(0, 6)), c, scale=np.interp(s, [0, 1], [1.12, 0.96]), cap=(False, True)), "bark", along=(0, 1, 0), longest=4.0)
    if hard:
        W.hard(hexa(x, z, r * 1.02, max(foot, -3.5), top), "wood")
    if hit and ground(x, z) < 0.1:
        PILES.append((round(x, 2), round(z, 2), round(r + 0.03, 2), round(top, 2)))


def boards(h, x0, x1, z0, z1, y, run="x", wide=0.22, thick=0.05, gap=0.014, ragged=0.03, cols=None, new=0.06):
    """Boards side by side with daylight between them, no two off the same tree; now and then one that was put in last year."""
    out = []; lo, hi, a, b = (z0, z1, x0, x1) if run == "x" else (x0, x1, z0, z1); n = max(1, int(round((hi - lo) / wide))); w = (hi - lo) / n
    for i in range(n):
        c = lo + (i + 0.5) * w; s, e = a - h.u(0, ragged), b + h.u(0, ragged); yy = y - thick / 2 - abs(h.g(0.003)); col = h.tone(WOODNEW, 0.05) if h.u() < new else wood(h) if cols is None else h.tone(h.pick(cols), 0.09)
        p, q = ((s, yy, c), (e, yy, c)) if run == "x" else ((c, yy, s), (c, yy, e)); out.append(plank(p, q, w - gap, thick, col))
    return out


def deck(f, h, x0, x1, z0, z1, y, run="x", wide=0.22, joists=1.4, solid=0.26, fascia=True, cols=None, new=0.06, hard=True, low=0.18):
    """A floor of boards on joists. What carries him is one block under them."""
    f.add(boards(h, x0, x1, z0, z1, y, run, wide, cols=cols, new=new), "timber", along=(1, 0, 0) if run == "x" else (0, 0, 1), longest=5.3)
    lo, hi = (x0, x1) if run == "x" else (z0, z1); n = max(1, int(round((hi - lo - 0.3) / joists))); out = []
    for i in range(n + 1):
        c = lo + 0.12 + (hi - lo - 0.24) * i / n; yy = y - 0.05 - low / 2; a, b = ((c, yy, z0 + 0.02), (c, yy, z1 - 0.02)) if run == "x" else ((x0 + 0.02, yy, c), (x1 - 0.02, yy, c)); out.append(stick(a, b, 0.09, low, h.tone(WOODOLD, 0.08)))
    f.add(out, "timber", longest=7.0); m = 0.02; f.add(Geo([(x0 + m, y - 0.052, z0 + m), (x1 - m, y - 0.052, z0 + m), (x1 - m, y - 0.052, z1 - m), (x0 + m, y - 0.052, z1 - m)], [(0, 1, 2), (0, 2, 3)], (0, -1, 0), WOODOLD * 0.75), "planks", along=(1, 0, 0) if run == "x" else (0, 0, 1), both=True, longest=3.2)
    if fascia:
        k = []
        for c, s in ((lo, -1), (hi, 1)):
            a, b = ((c + s * 0.03, y - 0.16, z0), (c + s * 0.03, y - 0.16, z1)) if run == "x" else ((x0, y - 0.16, c + s * 0.03), (x1, y - 0.16, c + s * 0.03)); k.append(beam(a, b, 0.045, 0.2, h.tone(WOOD2, 0.06), ch=0.01))
        f.add(k, "timber", longest=6.0)
    if hard:
        f.block(x0, x1, y - solid, y, z0, z1, "wood")


def segs(pts):
    return [(np.asarray(a, float), np.asarray(b, float)) for a, b in zip(pts, pts[1:])]


def rail(f, h, pts, y, high=1.0, each=1.7, paint=WHITE, layer="painted", kind="board", hard=True, y1=None):
    """Along (x, z) points: posts, a rail to lean on, one half way. kind: board (painted, a flat top), rope, iron."""
    out, ropes = [], []
    pts = [q for i, q in enumerate(pts) if i == 0 or math.hypot(q[0] - pts[i - 1][0], q[1] - pts[i - 1][1]) > 0.12]
    for (a, b), last in zip(segs(pts), [False] * (len(pts) - 2) + [True]):
        L = np.linalg.norm(b - a); n = max(1, int(round(L / each))); e = (b - a) / L
        for i in range(n + (1 if last else 0)):
            q = a + (b - a) * i / n
            if kind == "iron":
                out.append(pole((q[0], y - 0.05, q[1]), (q[0], y + high, q[1]), 0.022, paint, segs=1, sides=6))
            else:
                w = 0.085 if kind == "board" else 0.11; t = high - 0.02 if kind == "board" else high + 0.08
                out.append(beam((q[0], y - 0.22, q[1]), (q[0] + h.g(0.008), y + t, q[1] + h.g(0.008)), w, w, h.tone(paint, 0.03), ch=0.014, up=(e[0], 0, e[1])))
        A, B = np.array([a[0], y, a[1]]), np.array([b[0], y, b[1]]); E = np.array([e[0], 0, e[1]])
        if kind == "board":
            out += [beam(A - E * 0.04 + [0, high - 0.02, 0], B + E * 0.04 + [0, high - 0.02, 0], 0.13, 0.042, h.tone(paint, 0.03), ch=0.012), stick(A + [0, high * 0.52, 0], B + [0, high * 0.52, 0], 0.035, 0.085, h.tone(paint, 0.03))]
        elif kind == "iron":
            out += [pole(A + [0, high * k, 0], B + [0, high * k, 0], 0.021 if k == 1 else 0.014, paint, segs=1, sides=6) for k in (1, 0.66, 0.34)]
        else:
            for i in range(n):
                p, q = A + (B - A) * i / n, A + (B - A) * (i + 1) / n
                ropes += [rope(sag(p + [0, high * k, 0], q + [0, high * k, 0], 0.07, 4), 0.02, h.tone(ROPE, 0.05), 5) for k in (0.95, 0.5)]
        if hard:
            f.fence(a, b, 0.1, y - 0.1, y + high, "metal" if kind == "iron" else "wood")
    f.add(out, "metal" if kind == "iron" else layer if kind == "board" else "timber", along=None if kind != "iron" else (0, 1, 0), longest=4.5)
    if ropes:
        f.add(ropes, "rope")


def stairs(f, h, w, y1, y0, run=0.29, rise=0.168, stone=False, tint=None, strings=True, riser=None, hard=True):
    """Down from a floor's edge (z = 0, y1) towards +z, to y0. Gives back how far out it reaches."""
    n = max(1, int(round((y1 - y0) / rise))); r = (y1 - y0) / n; tr = []
    for i in range(1, n):
        y = y1 - i * r; z = (i - 1) * run
        if stone:
            tr.append(slab(-w / 2, w / 2, y0 - 0.4, y, z, z + run + 0.02, (1, 1, 1), 0))
        else:
            tr.append(board((-w / 2, y - 0.025, z + run / 2), (w / 2, y - 0.025, z + run / 2), run - 0.012, 0.05, wood(h) if tint is None else h.tone(tint, 0.05)))
        if hard:
            f.block(-w / 2, w / 2, (y0 - 0.4) if stone else y - 0.2, y, z, z + run + 0.01, "stone" if stone else "wood")
    if stone:
        f.add(tr, stone if isinstance(stone, str) else "flag", tint, off=0)
    else:
        f.add(tr, "timber", along=(1, 0, 0))
    if riser is not None:
        f.add([slab(-w / 2 + 0.02, w / 2 - 0.02, y1 - i * r - r + 0.004, y1 - i * r - 0.04, i * run - 0.008 + 0.0, i * run + 0.012) for i in range(0, n - 1)], riser, off=0)
    far = (n - 1) * run
    if strings and not stone:
        for s in (-1, 1):
            f.add(beam((s * (w / 2 + 0.03), y1 - 0.12, -0.05), (s * (w / 2 + 0.03), y0 + 0.02, far + 0.02), 0.055, 0.26, h.tone(WOOD2, 0.05), up=(0, 1, 0)), "timber")
    return far


def ladder(f, h, y0, y1, wide=0.46, over=0.95, stand=0.1, paint=None, line=True, iron=False):
    """Upright against something whose face is at z = 0 and looks along +z. y1 is where one steps off. over: how far its sides reach above that."""
    c = IRON * 1.6 if iron else h.tone(WOOD2 if paint is None else paint, 0.05); out = []
    for s in (-1, 1):
        x = s * wide / 2; top = [(x, y0, stand), (x, y1 + over * 0.7, stand), (x, y1 + over, stand - 0.1), (x, y1 + over, stand - 0.34)] if over > 0.3 else [(x, y0, stand), (x, y1 + over, stand)]
        out.append(sweep(top, tube_profile(0.024, 7), c) if iron else beam((x, y0, stand), (x, y1 + over, stand), 0.05, 0.085, c, ch=0.012, up=(1, 0, 0)))
    n = int((y1 - y0) / 0.28)
    for i in range(n + 1):
        y = y1 - 0.02 - i * 0.28
        out.append(pole((-wide / 2, y, stand), (wide / 2, y, stand), 0.017 if iron else 0.021, c * 0.95, segs=1, sides=6, cap=(False, False)))
    f.add(out, "metal" if iron else "timber", longest=2.4)
    if line:
        f.line("ladder", (0, y0, stand), (0, y1, stand), math.pi)


def cross(h, a, b, c, e, r=0.05):
    """Two struts that cross."""
    return [pole(a, b, r, wood(h), segs=1, sides=6), pole(c, e, r, wood(h), segs=1, sides=6)]


# ======================================================================
# walls and roofs
# ======================================================================

def plate(a, b, c, e, thick, col=(1, 1, 1)):
    """Something flat with those four corners on top, against the clock from above, and `thick` of it under them."""
    P = np.array([a, b, c, e], float); n = unit(np.cross(P[1] - P[0], P[3] - P[0])); Q = P - n * thick; out = [Geo(P, [(0, 1, 2), (0, 2, 3)], n, col), Geo(Q, [(0, 1, 2), (0, 2, 3)], -n, col)]; m = P.mean(0)
    for i in range(4):
        j = (i + 1) % 4; q = np.array([P[i], P[j], Q[j], Q[i]]); s = unit(np.cross(P[j] - P[i], n)); s = s if s @ (q.mean(0) - m) > 0 else -s; out.append(Geo(q, [(0, 1, 2), (0, 2, 3)], s, col))
    return join(out)


def upright(shape, z0, z1, col=(1, 1, 1)):
    """A flat shape told in x and y, standing between z0 and z1: gables, brackets."""
    g = prism([(q[0], q[1]) for q in shape], z0, z1, col); return g.xf(np.array([[1.0, 0, 0], [0, 0, 1], [0, 1, 0]]))


def sideways(shape, x0, x1, col=(1, 1, 1)):
    """A flat shape told in z and y, from x0 to x1: ramps, hulls of sheds."""
    g = prism([(q[0], q[1]) for q in shape], x0, x1, col); return g.xf(np.array([[0.0, 1, 0], [0, 0, 1], [1, 0, 0]]))


def wall(f, x0, x1, y0, y1, thick, layer, tint, holes=(), along=(0, 1, 0), fabric=None, gable=None, hard=True, off=0.0, **k):
    """A wall along x with its outer face at z = 0, looking along +z. holes: (x0, x1, y0, y1). gable: how high its peak is over the middle."""
    xs = sorted({x0, x1, *[q for o in holes for q in o[:2] if x0 < q < x1]}); out, fine = [], []
    for a, b in zip(xs, xs[1:]):
        m = (a + b) / 2; y = y0
        for o in sorted((o for o in holes if o[0] < m < o[1]), key=lambda o: o[2]):
            if o[2] - y > 0.01:
                fine.append(slab(a, b, y, o[2], -thick, 0))
            y = o[3]
        if y1 - y > 0.01:
            (fine if y > y0 else out).append(slab(a, b, y, y1, -thick, 0))
    if gable:
        out.append(upright([(x0, y1), (x1, y1), ((x0 + x1) / 2, gable)], -thick, 0))
    f.add(out, layer, tint, along=along, off=off, solid=hard, fabric=fabric, **k)
    if fine:   # over and under a window: cut finer, or its shadow runs down the whole wall
        f.add(fine, layer, tint, along=along, off=off, solid=hard, fabric=fabric, **{**k, "longest": 0.55})


def casing(f, h, holes, tint, layer="painted", wide=0.1, out=0.035, sill=True, floor=None):
    """Boards round each hole."""
    g = []
    for a, b, lo, hi in holes:
        door = floor is not None and lo <= floor + 0.05; c = h.tone(tint, 0.03)
        for x in (a - wide / 2 + 0.01, b + wide / 2 - 0.01):
            g.append(beam((x, lo, out / 2), (x, hi + (0 if door else 0), out / 2), wide, out, c, ch=0.008, up=(0, 0, 1)))
        g.append(beam((a - wide - 0.03, hi + wide / 2, out / 2 + 0.004), (b + wide + 0.03, hi + wide / 2, out / 2 + 0.004), out + 0.008, wide + 0.02, c, ch=0.008))
        if not door and sill:
            g.append(beam((a - wide - 0.04, lo - 0.03, 0.035), (b + wide + 0.04, lo - 0.03, 0.035), 0.13, 0.05, c, ch=0.01))
    f.add(g, layer)


def tin_side(f, h, a, b, c, e, tint=None, over=0.02, wide=0.92, rust=0.18):
    """One slope of a roof in corrugated sheets that lap: a, b along its eave, c, e along its ridge (c over b). Every sheet has had its own weather."""
    a, b, c, e = (np.asarray(q, float) for q in (a, b, c, e)); L = np.linalg.norm(b - a); n = max(1, int(round(L / wide))); up = unit(e - a); nrm = unit(np.cross(b - a, e - a)); out = []
    for i in range(n):
        s, t = i / n, min(1.0, (i + 1) / n + 0.05 / L); lift = nrm * (0.012 * (i % 2) + over + abs(h.g(0.004))); lo = -up * h.u(0.0, 0.05)
        col = np.ones(3) * (1 + h.g(0.07)) if tint is None else h.tone(tint, 0.06)
        if h.u() < rust:
            col = mix(col, RUST3, h.u(0.25, 0.6))
        out.append(plate(a + (b - a) * s + lift + lo, a + (b - a) * t + lift + lo, e + (c - e) * t + lift, e + (c - e) * s + lift, 0.014, col))
    f.add(out, "tin", along=up)
    f.add(plate(a, b, c, e, 0.05, WOODOLD * 0.7), "planks", along=up)
    f.hard(plate(a + nrm * 0.04, b + nrm * 0.04, c + nrm * 0.04, e + nrm * 0.04, 0.12), "metal")


def ridge_cap(f, a, b, w=0.2, drop=0.09, tint=None, layer="tin"):
    a, b = np.asarray(a, float), np.asarray(b, float); s = unit(np.cross(unit(b - a), (0, 1, 0))) * w; u = np.array([0, drop, 0]); t = np.array([0, 0.035, 0])
    f.add([Geo([a + t, b + t, b + s - u + t, a + s - u + t], [(0, 1, 2), (0, 2, 3)], unit(s + [0, w, 0]), (1, 1, 1) if tint is None else tint), Geo([a + t, b + t, b - s - u + t, a - s - u + t], [(0, 1, 2), (0, 2, 3)], unit(-s + [0, w, 0]), (1, 1, 1) if tint is None else tint)], layer, along=s, both=False)


def gable_roof(f, h, w, dz, eave, ridge, side=0.45, end=0.4, kind="tin", tint=None, trim=WHITE, barge=True, rafters=True, hard=True, moss=0.2, tooth=0.3, courses=5, seed=3, tilt=0.0):
    """Two slopes, ridge along z. eave: how high the wall stands under it. kind: tin, boards, thatch, tile."""
    s = (ridge - eave) / (w / 2); X = w / 2 + side; ye = eave - side * s; Z = dz / 2 + end; k = 0.07 if kind != "thatch" else 0.16; lift = np.array([0, k, 0])
    R0, R1 = np.array([0, ridge - tilt, -Z]), np.array([0, ridge + tilt, Z]); out = []
    corners = {1: ((X, ye - tilt * 0.5, Z), (X, ye + tilt * 0.5, -Z)), -1: ((-X, ye, -Z), (-X, ye, Z))}
    for sd, (a, b) in corners.items():
        a, b = np.array(a, float), np.array(b, float); c, e = (R0, R1) if sd > 0 else (R1, R0)
        if kind == "tin":
            tin_side(f, h, a + lift, b + lift, c + lift, e + lift, tint)
        elif kind == "thatch":
            def S(u, v, a=a, b=b, c=c, e=e, sd=sd):
                u = np.asarray(u, float)[..., None]; v = np.asarray(v, float)[..., None]; lo, hi = a + (b - a) * u, e + (c - e) * u; belly = -0.06 * np.sin(np.pi * np.clip(v, 0, 1)); q = lo + (hi - lo) * v
                return q + np.array([0, 1.0, 0]) * (belly + 0.07 * np.abs(2 * u - 1) ** 3 * (1 - v)) + lift
            f.add(thatch(h, S, courses, tooth, 0.13, 0.34, seed + sd, moss, under=False), "thatch", along=unit(e - a), both=True, small=False)
            f.add(plate(a + [0, 0.1, 0], b + [0, 0.1, 0], c + [0, 0.1, 0], e + [0, 0.1, 0], 0.12, STRAWDARK), "thatch", along=unit(e - a))
            if hard:
                n = unit(np.cross(b - a, e - a)); f.hard(plate(*[q + n * 0.2 for q in (a, b, c, e)], 0.26), "leaf")
        else:
            lay = {"boards": "planks", "tile": "rooftile"}[kind]; n = unit(np.cross(b - a, e - a)); f.add(plate(*[q + n * 0.09 for q in (a, b, c, e)], 0.1), lay, tint, along=unit(e - a), off=0)
            if hard:
                f.hard(plate(*[q + n * 0.09 for q in (a, b, c, e)], 0.12), "tile" if kind == "tile" else "wood")
        if rafters:
            m = max(2, int(round(2 * Z / 1.15)))
            for i in range(m + 1):
                zz = -Z + 0.1 + (2 * Z - 0.2) * i / m; p, q = np.array([sd * (X - 0.03), ye + 0.0, zz]), np.array([0, ridge - 0.02, zz]); out.append(stick(p + [0, 0.0, 0], q, 0.06, 0.1, h.tone(WOOD2, 0.06)))
        if barge and kind != "thatch":
            for zz in (-Z, Z):
                g = math.copysign(0.02, zz); f.add(beam((sd * (X + 0.04), ye + k - 0.03, zz + g), (0, ridge + k + 0.03, zz + g), 0.035, 0.2, h.tone(trim, 0.03), ch=0.01), "painted")
    f.add(out, "timber", longest=2.6)
    if kind == "tin":
        ridge_cap(f, R0 + lift + [0, 0.05, 0], R1 + lift + [0, 0.05, 0], tint=tint)
    elif kind == "tile":
        n = int(2 * Z / 0.42); f.add([sweep([(0, ridge + 0.1, -Z + i * 2 * Z / n), (0, ridge + 0.12, -Z + (i + 1.08) * 2 * Z / n)], tube_profile(0.13, 9), h.tone(np.ones(3), 0.07), cap=(True, True)) for i in range(n)], "rooftile", tint, along=(0, 0, 1))
    elif kind == "thatch":
        t = np.linspace(0, 1, 7)[:, None]; L = R0 + (R1 - R0) * t + lift + [0, 0.02, 0]; dn = np.array([1.0, -s, 0]); f.add(saddle(h, L, np.tile(dn, (7, 1)), np.tile(dn * [-1, 1, 1], (7, 1)), 0.5, tooth * 1.1, 0.16, seed), "thatch", along=unit(dn), both=True, small=False)
        for i in range(int(2 * Z / 1.1)):
            z = -Z + 0.6 + i * 1.1; y = ridge + 0.25
            out2 = [pole((sg * 0.14, y + 0.16, z), (-sg * 0.42, y - 0.42 * s * 0.9 - 0.02, z + 0.05 * sg), 0.026, wood(h), segs=1, sides=5) for sg in (-1, 1)]; f.add(out2, "timber")


def boxed(f, w, dz):
    """The four walls' frames of a house w wide and dz deep, its front to +z: front, right, back, left."""
    return {"front": f.on(0, 0, dz / 2, 0), "right": f.on(w / 2, 0, 0, math.pi / 2), "back": f.on(0, 0, -dz / 2, math.pi), "left": f.on(-w / 2, 0, 0, -math.pi / 2)}


def cabin(f, h, w, dz, y, high, layer="painted", tint=WHITE, trim=WHITE, holes=None, rise=None, across=False, thick=0.13, along=(0, 1, 0), roof="tin", rtint=None, side=0.4, end=0.35, foot=0.0, posts=True, floor=True, corner=None, fabric=None, spare=None, **rk):
    """A wooden house: floor, four walls with real holes in them, corner boards, casings, a roof. holes: {"front": [(x0, x1, from, to)], ...}, heights over the floor. rise: from the top of its walls to its ridge. across: its ridge runs along x. spare: a Hand for the boards round what is in its back wall, and nothing drawn after them is another than without."""
    holes = holes or {}; S = boxed(f, w, dz); ridge = high + (min(w, dz) * 0.3 if rise is None else rise)
    for name, q in S.items():
        L = w if name in ("front", "back") else dz - 2 * thick; ends = (name in ("front", "back")) != across; hs = [(a, b, y + lo, y + hi) for a, b, lo, hi in holes.get(name, ())]
        if name in ("front", "back"):
            wall(q, -L / 2, L / 2, y - foot, y + high, thick, layer, tint, hs, along, fabric, gable=y + ridge if ends else None)
        else:
            wall(q, -L / 2, L / 2, y - foot, y + high, thick, layer, tint, hs, along, fabric)
            if ends:   # the peak has to be as wide as the house
                q.add(upright([(-dz / 2, y + high), (dz / 2, y + high), (0, y + ridge)], -thick, 0), layer, tint, along=along, off=0, solid=True, fabric=fabric)
        casing(q, spare if spare and name == "back" else h, hs, trim, floor=y)
    if posts:
        c = trim if corner is None else corner; out = [beam((sx * (w / 2 - 0.03), y - foot, sz * (dz / 2 - 0.03)), (sx * (w / 2 - 0.03), y + high, sz * (dz / 2 - 0.03)), 0.15, 0.15, h.tone(c, 0.03), ch=0.016) for sx in (-1, 1) for sz in (-1, 1)]
        f.add(out, "painted" if corner is None else "timber", along=(0, 1, 0))
    if floor:
        f.add(slab(-w / 2 + 0.02, w / 2 - 0.02, y - 0.12, y + 0.012, -dz / 2 + 0.02, dz / 2 - 0.02), "planks", WOOD, along=(0, 0, 1), off=0); f.block(-w / 2, w / 2, y - 0.2, y + 0.012, -dz / 2, dz / 2, "wood")
    if roof:
        q, a, b = (f.on(0, 0, 0, math.pi / 2), dz, w) if across else (f, w, dz); gable_roof(q, h, a, b, y + high, y + ridge, side, end, roof, rtint, trim, **rk)
    return S


def awning(f, h, x0, x1, y, reach=1.5, drop=0.5, cols=(CORAL, WHITE), stripes=9, poles=False, bounce=True, hem=0.16):
    """Striped cloth off a wall at z = 0: it gives, and gives back."""
    n = stripes; m = 6; g = []; at = lambda u, v: np.array([x0 + (x1 - x0) * u, y - drop * v - 0.10 * math.sin(math.pi * v) * (1 - 0.3 * math.cos(u * TAU * 1.5)), reach * v])
    for i in range(n):
        P = np.array([[at((i + j / 2) / n, v) for j in range(3)] for v in np.linspace(0, 1, m)]); e = P[-1:] + [0, -hem * 0.55, 0.012]; tip = P[-1:] + [0, -hem * 0.55, 0.012]; tip[0, 1, 1] -= hem * 0.5; P = np.concatenate([P, e, tip]); q = sheet(P, h.tone(cols[i % len(cols)], 0.02), "cloth"); g.append(q if q.n[0, 1] > 0 else sheet(P, h.tone(cols[i % len(cols)], 0.02), "cloth", flip=True))
    f.add(g, "cloth", both=True, small=False, sway=0.06, along=(0, 0.3, 1))
    f.add([pole((x0 - 0.03, y - drop, reach - 0.02), (x1 + 0.03, y - drop, reach - 0.02), 0.022, IRON * 2, segs=1, sides=6)] + [pole((x, y - 0.03 - (0.0 if poles else 0.45), 0.02), (x, y - drop, reach - 0.02), 0.016, IRON * 2, segs=1, sides=6) for x in (x0 + 0.03, x1 - 0.03)], "metal")
    if poles:
        f.add([beam((x, poles, reach - 0.04), (x, y - drop, reach - 0.04), 0.08, 0.08, h.tone(WHITE, 0.03), ch=0.012) for x in (x0 + 0.05, x1 - 0.05)], "painted")
        for x in (x0 + 0.05, x1 - 0.05):
            f.block(x - 0.05, x + 0.05, poles, y - drop, reach - 0.09, reach + 0.01)
    f.hard(plate((x0, y - drop, reach), (x1, y - drop, reach), (x1, y, 0), (x0, y, 0), 0.06), "cloth", BOUNCE if bounce else 0)


# ======================================================================
# stone
# ======================================================================

_stones = {}


def stone_shape(seed):
    """A quarried block: a lump cut by a dozen planes, its edges knocked off. (as seen, as met)"""
    if seed in _stones:
        return _stones[seed]
    import bmesh
    h = Hand(900 + seed); from scipy.spatial import HalfspaceIntersection
    n = unit(h.r.standard_normal((13, 3))); n = np.concatenate([n, np.eye(3), -np.eye(3)]); r = np.concatenate([h.u(0.66, 0.98, 13), h.u(0.6, 0.92, 6)])
    P = HalfspaceIntersection(np.concatenate([n, -r[:, None]], 1), np.zeros(3)).intersections; P = np.unique(np.round(P, 4), axis=0)
    bm = bmesh.new(); vs = [bm.verts.new(q) for q in P.tolist()]; res = bmesh.ops.convex_hull(bm, input=vs); bmesh.ops.delete(bm, geom=[v for v in res["geom_interior"] if isinstance(v, bmesh.types.BMVert)] + [v for v in res["geom_unused"] if isinstance(v, bmesh.types.BMVert)], context="VERTS") if res["geom_interior"] or res["geom_unused"] else None
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.12); bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(7), verts=bm.verts[:], edges=bm.edges[:])

    def out():
        b2 = bm.copy(); bmesh.ops.triangulate(b2, faces=b2.faces[:]); b2.verts.index_update(); p = np.array([v.co[:] for v in b2.verts]); t = np.array([[v.index for v in fc.verts] for fc in b2.faces]); b2.free(); return p, t
    p0, t0 = out(); bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.07, segments=1, affect="EDGES", profile=0.5); p1, t1 = out(); bm.free()
    q, t, nn, _ = shade(p1, t1, 24.0); a = Geo(q, t, nn, (1, 1, 1)); f = np.cross(p0[t0[:, 1]] - p0[t0[:, 0]], p0[t0[:, 2]] - p0[t0[:, 0]]); bad = (f * p0[t0].mean(1)).sum(1) < 0; t0[bad] = t0[bad][:, ::-1]
    m = Geo(p0[t0].reshape(-1, 3), np.arange(len(t0) * 3).reshape(-1, 3), np.repeat(unit(np.cross(p0[t0[:, 1]] - p0[t0[:, 0]], p0[t0[:, 2]] - p0[t0[:, 0]])), 3, 0), (1, 1, 1)); _stones[seed] = (a, m); return a, m


def stone(f, h, at, size, seed=None, layer="rock", tint=None, hard=True, squash=0.75, flat_=0.5, hit=False, plain=False):
    """One boulder, lying as it fell: `flat_` of the way to lying level."""
    a, m = stone_shape(int(h.r.integers(9)) if seed is None else seed); a = m if plain else a; s = np.array([h.u(0.85, 1.2), squash * h.u(0.85, 1.15), h.u(0.85, 1.2)]) * size / 1.7; M = RY(h.u(0, TAU)) @ RX(h.g(0.35) * (1 - flat_)) @ RZ(h.g(0.35) * (1 - flat_)) @ np.diag(s)
    base = np.ones(3) if tint is None else np.asarray(tint); g = a.copy().xf(M, at); y = f.p(g.p)[:, 1]; c = np.clip(base * (1 + h.g(0.11)) * np.array([1 + h.g(0.03), 1, 1 - h.g(0.03)]), 0, 1); wet = smooth(0.75, 0.2, y)[:, None]
    g.c = np.clip(np.broadcast_to(c, g.p.shape) * (1 - 0.45 * wet), 0, 1); g.c = mix(g.c, WEED * 0.8, smooth(0.45, 0.05, y)[:, None] * 0.75)
    f.add(g, layer)
    if hard:
        f.hard(m.copy().xf(M, at), "stone")


# ======================================================================
# boats
# ======================================================================

def hull(f, h, L, B, deck_, mid, bow, stern, draft=0.6, topside=WHITE, bottom=FALU, trim=NAVY, transom=0.72, full=0.42, rake=0.7, planks=True, inner=CHALK, deck_tint=None, k=17, wale=True, hard=True, cap=None):
    """A decked boat, bow along +z, its waterline at y = 0. Gives back functions for whoever puts things in her: half her width at a height, how high her side is."""
    t = np.linspace(0, 1, k) ** 0.94; z = (t - 0.5) * L; tm = 0.42
    b = np.where(t > tm, np.clip(1 - np.clip((t - tm) / (1 - tm), 0, 1) ** 2.4, 0, 1) ** 0.72, 1 - (1 - transom) * np.clip((tm - t) / tm, 0, 1) ** 2.0) * B / 2; b = np.maximum(b, 0.03)
    S = mid + (bow - mid) * np.clip((t - 0.35) / 0.65, 0, 1) ** 2.0 + (stern - mid) * np.clip((0.35 - t) / 0.35, 0, 1) ** 1.8; K = -draft + (draft + 0.25) * np.clip((t - 0.7) / 0.3, 0, 1) ** 2.6 + 0.35 * draft * np.clip((0.25 - t) / 0.25, 0, 1) ** 2
    e = full + (0.95 - full) * np.clip((t - 0.5) / 0.5, 0, 1) ** 1.4

    def at(i, v):   # a point of her starboard... of her +x side
        y = K[i] + (S[i] - K[i]) * v; return np.array([b[i] * max(v, 0.0) ** e[i], y, z[i] + rake * np.clip((t[i] - 0.6) / 0.4, 0, 1) ** 1.5 * v])
    v_of = lambda i, y: float(np.clip((y - K[i]) / (S[i] - K[i]), 0.0, 1.0))
    wl = [v_of(i, 0.10) for i in range(k)]; tr = [max(v_of(i, S[i] - 0.17), wl[i] + 0.02) for i in range(k)]

    def skin(v0, v1, m, sd, off=0.0):
        P = np.array([[at(i, v0[i] + (v1[i] - v0[i]) * j / (m - 1)) for j in range(m)] for i in range(k)]); P[..., 0] = np.maximum(P[..., 0] + off, 0.0); P[..., 0] *= sd; g = sheet(P, (1, 1, 1))
        side = np.einsum("ij,ij->", g.n, np.array([sd, -0.15, 0.0]) * np.ones_like(g.p)); g.n = g.n if (side > 0) == (off >= 0) else -g.n; g.wind_up(); return g
    one, zero = [1.0] * k, [0.0] * k
    for sd in (-1, 1):
        f.add(skin(zero, wl, 5, sd), "painted", bottom, along=(0, 0, 1), off=0); f.add(skin(wl, tr, 5, sd), "painted", topside, along=(0, 0, 1), off=0); f.add(skin(tr, one, 2, sd, 0.012), "painted", trim, along=(0, 0, 1), off=0)
        dv = [v_of(i, deck_ - 0.02) for i in range(k)]; f.add(skin(dv, one, 2, sd, -0.055), "painted", inner, along=(0, 0, 1), off=0)
        top = np.array([at(i, 1.0) for i in range(k)]); top[:, 0] = np.maximum(top[:, 0] - 0.03, 0.012); top[:, 0] *= sd; f.add(sweep(top + [0, 0.02, 0], box_profile(0.12, 0.05, 0.014), trim if cap is None else cap, up=(0, 1, 0), carry=False), "painted", along=(0, 0, 1))
    # the stern board
    v = np.linspace(0, 1, 7); q = np.array([at(0, s) for s in v]); q = np.concatenate([q[::-1] * [-1, 1, 1], q[1:]]); c = np.array([[0, (K[0] + S[0]) / 2, z[0]]])
    for sg, col in ((-1, topside), (1, inner)):
        f.add(Geo(np.concatenate([q + [0, 0, 0.0 if sg < 0 else 0.06], c + [0, 0, 0.0 if sg < 0 else 0.06]]), [(i, i + 1, len(q)) for i in range(len(q) - 1)] + [(len(q) - 1, 0, len(q))], (0, 0, sg), (1, 1, 1)), "painted", col, along=(1, 0, 0), off=0)
    f.add(beam((-b[0] + 0.02, S[0] + 0.02, z[0] + 0.03), (b[0] - 0.02, S[0] + 0.02, z[0] + 0.03), 0.13, 0.05, trim if cap is None else cap, ch=0.014), "painted")
    f.add(sweep([(0, K[-1] - 0.1, z[-1] - 0.15), *(at(k - 1, s) * [0, 1, 1] + [0, 0, 0.03] for s in (0.2, 0.6, 1.0)), at(k - 1, 1.0) * [0, 1, 1] + [0, 0.22, 0.09]], box_profile(0.09, 0.12, 0.02), trim, up=(0, 0, 1)), "painted")
    # her deck
    half = lambda i, y: float(at(i, v_of(i, y))[0]); dz = [at(i, v_of(i, deck_))[2] for i in range(k)]; dx = [max(half(i, deck_) - 0.05, 0.0) for i in range(k)]
    P = np.array([[(-dx[i], deck_, dz[i]), (0, deck_ + 0.02, dz[i]), (dx[i], deck_, dz[i])] for i in range(k)]); g = sheet(P, (1, 1, 1)); g.n = np.broadcast_to([0.0, 1, 0], g.n.shape).copy(); g.wind_up(); f.add(g, "planks", WOOD if deck_tint is None else deck_tint, along=(0, 0, 1), off=0)
    if hard:
        ix = list(range(0, k, 2)); ring = [(dx[i] + 0.05, dz[i]) for i in ix] + [(-dx[i] - 0.05, dz[i]) for i in reversed(ix)]; f.hard(prism(ring, max(K.min(), -1.2), deck_), "wood")
        for sd in (-1, 1):
            for i, j in zip(ix, ix[1:]):
                p, q = at(i, 1.0), at(j, 1.0); Q = [(sd * p[0], p[2]), (sd * q[0], q[2]), (sd * max(q[0] - 0.11, 0.0), q[2]), (sd * max(p[0] - 0.11, 0.0), p[2])]; g = prism(Q, deck_ - 0.05, 1.0); u = g.p[:, 1] > 0.5; near = np.abs(g.p[:, 2] - p[2]) < np.abs(g.p[:, 2] - q[2]); g.p[u, 1] = np.where(near[u], p[1] + 0.03, q[1] + 0.03); f.hard(g, "wood")
        f.block(-b[0], b[0], deck_ - 0.05, S[0] + 0.03, z[0] - 0.02, z[0] + 0.1)
    edge = lambda zz, y=None: float(np.interp(zz, z, [half(i, deck_ if y is None else y) for i in range(k)])); high = lambda zz: float(np.interp(zz, z, S))
    if hard:   # what a board hits
        n = max(2, int(round(L / (B * 0.8))))
        for i in range(n):
            zz = (-0.5 + (i + 0.5) / n) * L * 0.92; w = f.p((0, 0, zz)); PILES.append((round(float(w[0]), 2), round(float(w[2]), 2), round(max(edge(zz), 0.5), 2), round(high(zz), 2)))
    return edge, high


def glazed(f, h, holes, thick=0.1, tint=lin("#bcd6d4"), glow=0.0, bars=1, curtain=None):
    """Panes in a wall's holes, with a bar or two; behind them a curtain, drawn as far as whoever lives there cares."""
    for a, b, lo, hi in holes:
        if curtain is not None:
            cloth = h.tone(curtain, 0.05)
            for s0, s1 in ((a, a + (b - a) * h.u(0.16, 0.36)), (b - (b - a) * h.u(0.16, 0.36), b)):
                x = np.linspace(s0, s1, 7); f.add(sheet([[(q, y, -thick - 0.05 + 0.022 * (-1) ** i) for i, q in enumerate(x)] for y in (lo - 0.04, hi + 0.02)], cloth), "cloth", both=True, off=0)
        f.add(slab(a, b, lo, hi, -thick * 0.6, -thick * 0.6 + 0.012), "metal", tint, mat="glass", cast=False, glow=glow, off=0)
        f.add([beam((a + (b - a) * (i + 1) / (bars + 1), lo, -thick * 0.45), (a + (b - a) * (i + 1) / (bars + 1), hi, -thick * 0.45), 0.035, 0.045, WHITE, ch=0.006, up=(0, 0, 1)) for i in range(bars)], "painted")


def mooring(f, a, b, drop=0.35, r=0.022, h=None):
    """A rope from a boat to what holds her, in the world's own places."""
    W.add(rope(sag(a, b, drop, 7), r, ROPE if h is None else h.tone(ROPE, 0.06), 5), "rope", small=False)




def arc(a, b, n, up=0.9):
    """Coins over a jump."""
    a, b = np.asarray(a, float), np.asarray(b, float); return [a + (b - a) * (i + 1) / (n + 1) + [0, up * 4 * ((i + 1) / (n + 1)) * (1 - (i + 1) / (n + 1)), 0] for i in range(n)]


def along(pts, each=3.2, lift=0.95, skip=0.0):
    """Coins along a way at the height of his chest."""
    P = np.asarray(pts, float); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); n = max(1, int((L[-1] - skip) / each)); s = skip + (np.arange(n) + 0.5) * (L[-1] - skip) / n
    return [np.array([np.interp(q, L, P[:, i]) for i in range(3)]) + [0, lift, 0] for q in s]


# ======================================================================
# Bryggan
# ======================================================================
QY, PY, LY, FY = 2.4, 3.9, 1.55, 2.4   # how high: the quay, the pier, the boats' deck and the catwalk under the pier, the fish landing


def bent(h, z, xs, top, over=0.4, cap=0.22, r=0.16, knees=True, f=W):
    """A row of piles and the beam they carry. top: the underside of the joists."""
    for x in xs:
        w = f.p((x, 0, z)); pile(h, float(w[0]), float(w[2]), top - 0.02, r)
    f.add(beam((xs[0] - over, top - cap / 2, z), (xs[-1] + over, top - cap / 2, z), 0.22, cap, h.tone(WOODOLD, 0.06), ch=0.02), "timber")
    if knees:
        f.add([pole((x, top - cap - 0.75, z + 0.02), (x + s * 0.72, top - cap - 0.02, z + 0.02), 0.05, h.tone(WOOD2, 0.06), segs=1, sides=6) for x in xs for s in (-1, 1) if xs[0] - 0.1 < x + s * 0.72 < xs[-1] + 0.1], "timber")


def quay():
    h = Hand(11); x0, x1, z0, z1 = -95.5, -88.5, -38.0, -2.0
    W.add(slab(x0, x1, -2.8, 0.55, z0, z1), "moss", lin("#c9ccb8"), off=0, longest=5.0); W.add(slab(x0, x1, 0.55, QY - 0.17, z0, z1), "stone_wall", lin("#f3eadb"), off=0)
    cop = []
    for x, a, b in ((x0, x0 - 0.06, x0 + 0.52), (x1, x1 - 0.52, x1 + 0.06)):
        z = z0
        while z < z1 - 0.1:
            L = min(h.u(1.0, 1.7), z1 - z); L = z1 - z if z1 - z - L < 0.5 else L; cop.append(slab(a, b, QY - 0.18, QY + h.g(0.004), z + 0.006, z + L - 0.006, h.tone(lin("#efe9dc"), 0.06), 0.022)); z += L
    x = x0 + 0.52
    while x < x1 - 0.6:
        L = min(h.u(1.0, 1.6), x1 - 0.52 - x); cop.append(slab(x + 0.006, x + L - 0.006, QY - 0.18, QY, z1 - 0.56, z1 + 0.05, h.tone(lin("#efe9dc"), 0.06), 0.022)); x += L
    W.add(cop, "flag"); W.add(slab(x0 + 0.5, x1 - 0.5, QY - 0.2, QY - 0.012, z0, z1 - 0.5), "cobble", lin("#f2ece0"), off=0, longest=2.6); W.block(x0, x1, -2.8, QY, z0, z1, "stone")
    # up from the sand
    zb = -47.5; g = ground(-92, zb); ramp = sideways([(zb, g - 0.6), (zb, g + 0.03), (z0, QY), (z0, -0.6)], x0 + 0.35, x1 - 0.35); W.add(ramp, "cobble", lin("#efe7d8"), off=0, solid=True)
    for x in (x0 + 0.18, x1 - 0.18):
        W.add(sideways([(zb - 0.2, g - 0.6), (zb - 0.2, g + 0.26), (z0, QY + 0.24), (z0, -0.6)], x - 0.18, x + 0.18), "stone_wall", lin("#f3eadb"), off=0, solid=True)
        W.add(beam((x, g + 0.29, zb - 0.24), (x, QY + 0.27, z0 + 0.02), 0.44, 0.09, lin("#efe9dc"), ch=0.02), "flag")
    # steps down to the water on the bathers' side, a stone's thickness out from the wall
    f = W.on(x1 + 0.8, 0, -26.0); far = stairs(f, h, 1.5, QY, 0.2, stone="flag", tint=lin("#ece5d6")); f.add(slab(-0.8, 0.75, -1.2, QY - 0.01, -1.7, 0.0), "stone_wall", lin("#f3eadb"), off=0); f.add(slab(-0.8, 0.79, QY - 0.14, QY, -1.74, 0.02, (1, 1, 1), 0.02), "flag"); f.block(-0.8, 0.75, -1.2, QY, -1.7, 0.0, "stone")
    f.add(slab(-0.75, 0.75, -1.4, 0.12, far - 0.4, far + 1.3), "moss", off=0, solid=True)
    hand = [(0.68, QY + 0.92, -1.6), (0.68, QY + 0.92, 0.0), (0.68, 1.15, far)]; f.add([rope(hand, 0.022, IRON * 1.4, 6)] + [pole((0.68, y - 0.05, z), (0.68, y + 0.92, z), 0.02, IRON * 1.4, segs=1, sides=6) for y, z in ((QY, -1.6), (QY, 0.0), (1.38, far * 0.5), (0.35, far - 0.2))], "metal")
    ladder(W.on(x0 - 0.03, 0, -11.5, -math.pi / 2), h, -0.9, QY, iron=True, over=0.0); ladder(W.on(x1 + 0.03, 0, -7.0, math.pi / 2), h, -0.9, QY, iron=True, over=0.0)
    for z in (-34, -24.0, -13.5):
        W.put("bollard", (x0 + 0.42, QY, z if z < -20 else -3.0), h.u(0, 6)); W.put("bollard", (x1 - 0.42, QY, z + 3.4), h.u(0, 6))
    for z, x in ((-33.5, x1 - 0.55), (-19.5, x0 + 0.55), (-6.5, x1 - 0.55)):
        W.put("lamp_post", (x, QY, z), h.u(0, 6)); W.lamp((x, QY + 3.2, z), power=1.8)
    W.put("bench", (x1 - 0.95, QY, -16.5), -math.pi / 2, tint=MINT); W.put("bench", (x1 - 0.95, QY, -11.2), -math.pi / 2, tint=MINT); W.put("pot_agave", (x1 - 0.9, QY, -13.9), 0.4); W.put("bin", (x1 - 0.7, QY, -9.4), 1.0)
    W.put("signpost", (x0 + 0.75, QY, -36.7), 0.2); W.put("flag_pole", (x1 - 0.5, QY, -24.4), 1.9); W.put("rope_coil", (x0 + 0.95, QY, -23.0), 1.0); W.put("fender_tyre", (x0 - 0.02, QY - 0.1, -9.7), -math.pi / 2); W.put("lifebuoy_post", (x1 - 0.5, QY, -22.8), math.pi / 2)
    # crates that came with the morning boat: the first thing one jumps over
    W.put("crate_long", (-92.6, QY, -24.6), 0.12); W.put("fish_boxes", (-94.6, QY, -21.9), 0.3); W.put("crab_pots", (-94.55, QY, -17.55), math.pi / 2 + 0.1); W.put("barrel", (-94.75, QY, -20.6), 0.4)
    W.spot("kajen-bank", "sit", (x1 - 0.95, QY + 0.45, -16.5), -math.pi / 2); W.spot("kajen-bank2", "sit", (x1 - 0.95, QY + 0.45, -11.6), -math.pi / 2); W.spot("kajen-pollare", "lean", (x0 + 0.95, QY, -19.6), math.pi / 2); W.spot("kajen-meta", "fish", (x0 + 0.35, QY, -27.5), -math.pi / 2); W.spot("kajen-prat", "talk", (-93.2, QY, -30.5), 0.6); W.spot("kajen-prat2", "stand", (-92.3, QY, -29.6), 0.6 + math.pi); W.spot("kajen-trappa", "sit", (x1 + 0.8, 0.88, -23.5), 0.0)


def pier():
    h = Hand(12); x0, x1, z0, z1 = -94.5, -89.5, -2.0, 40.0; deck(W, h, x0, x1, z0, z1, PY, "x", 0.2); under = PY - 0.05 - 0.18
    for z in (-1.2, 3.5, 8.5, 15.0, 20.0, 25.0, 30.0, 35.0, 39.6):
        bent(h, z, (-93.95, -90.05), under)
    for sx in (-94.32, -89.68):   # struts along the pier near its root, where nobody rides
        W.add(cross(h, (sx, 0.5, -1.2), (sx, 3.3, 3.5), (sx, 3.3, -1.2), (sx, 0.5, 3.5)), "timber")
    # up from the quay: steps for people, a slope for carts
    q = W.on(-90.95, 0, z0, math.pi); far = stairs(q, h, 2.7, PY, QY)
    r = W.on(-93.55, 0, z0, math.pi); L = 9.2; r.add(sideways([(0, PY - 0.07), (0, PY), (L, QY + 0.015), (L, QY - 0.06)], -0.95, 0.95), "planks", WOOD, along=(1, 0, 0), off=0); r.hard(sideways([(0, PY - 0.3), (0, PY), (L, QY + 0.01), (L, QY - 0.3)], -0.95, 0.95), "wood")
    r.add([beam((-0.86, PY + 0.02 - (PY - QY) * t, L * t), (0.86, PY + 0.02 - (PY - QY) * t, L * t), 0.05, 0.03, h.tone(WOOD2, 0.08), ch=0.006) for t in np.linspace(0.04, 0.96, 19)], "timber"); r.add([beam((s * 0.98, PY - 0.13, 0.02), (s * 0.98, QY - 0.03, L), 0.06, 0.2, h.tone(WOOD2, 0.05)) for s in (-1, 1)] + [beam((s * 0.8, QY, z), (s * 0.8, PY - 0.1 - (PY - QY) * z / L, z), 0.12, 0.12, h.tone(WOODOLD, 0.05)) for s in (-1, 1) for z in (0.5, 3.4, 6.0)], "timber")
    # rails: white, all the way out: one sees where it goes from the hill
    rail(W, h, [(x0 + 0.06, z0 + 0.1), (x0 + 0.06, 18.4)], PY); rail(W, h, [(x0 + 0.06, 19.9), (x0 + 0.06, 39.9)], PY); rail(W, h, [(x1 - 0.06, z0 + 0.1), (x1 - 0.06, 21.6)], PY); rail(W, h, [(x1 - 0.06, 26.2), (x1 - 0.06, 35.9)], PY); rail(W, h, [(x1 - 0.06, 37.4), (x1 - 0.06, 39.9)], PY)
    for i, z in enumerate((2.6, 13.0, 23.6, 34.0)):
        x = x0 + 0.42 if i % 2 else x1 - 0.42; W.put("lamp_post", (x, PY, z), h.u(0, 6)); W.lamp((x, PY + 3.2, z), power=1.6)
    W.put("bench", (x1 - 0.6, PY, 7.2), -math.pi / 2, tint=MINT); W.put("bench", (x0 + 0.6, PY, 28.6), math.pi / 2, tint=MINT); W.put("bench", (x1 - 0.6, PY, 30.4), -math.pi / 2, tint=MUSTARD); W.put("lifebuoy", (x1 - 0.13, PY + 0.62, 16.4), -math.pi / 2); W.put("lifebuoy", (x0 + 0.13, PY + 0.62, 31.4), math.pi / 2)
    W.put("bucket", (x0 + 0.5, PY, 9.6), 0.3, tint=BLUE); W.put("bucket", (x0 + 0.42, PY, 10.3), 2.0); W.put("cool_box", (x0 + 0.5, PY, 8.4), 1.4, tint=CORAL); W.put("planter_wood", (x0 + 0.45, PY, 0.2), math.pi / 2, tint=WHITE); W.put("planter_wood", (x1 - 0.45, PY, 0.2), math.pi / 2, tint=WHITE)
    for z, a in ((8.8, 0.1), (10.9, -0.15)):   # rods left leaning on the rail
        W.add(sweep([(x0 + 0.25, PY + 0.02, z), (x0 - 0.35, PY + 1.35, z + a * 0.5), (x0 - 1.1, PY + 2.4, z + a), (x0 - 1.7, PY + 2.75, z + a * 1.2)], tube_profile(0.014, 5), TAR, scale=[1.5, 1.1, 0.7, 0.35]), "timber")
    W.spot("bryggan-meta", "fish", (x0 + 0.45, PY, 9.0), -math.pi / 2); W.spot("bryggan-meta2", "fish", (x0 + 0.45, PY, 11.6), -math.pi / 2); W.spot("bryggan-bank", "sit", (x1 - 0.6, PY + 0.45, 7.2), -math.pi / 2); W.spot("bryggan-bank2", "sit", (x0 + 0.6, PY + 0.45, 28.6), math.pi / 2); W.spot("bryggan-racke", "lean", (x1 - 0.4, PY, 19.0), math.pi / 2); W.spot("bryggan-racke2", "lean", (x0 + 0.4, PY, 36.0), -math.pi / 2); W.spot("bryggan-foto", "photo", (x1 - 0.5, PY, 38.4), 0.9, "The bath house from here. Everybody has this one.")
    # the davits, and the boat that has hung in them since the summer it was hung there
    for z in (22.4, 25.4):
        W.add(sweep([(x1 - 0.14, PY, z), (x1 - 0.14, PY + 1.7, z), (x1 + 0.05, PY + 2.15, z), (x1 + 0.55, PY + 2.35, z), (x1 + 1.1, PY + 2.2, z)], tube_profile(0.055, 8), WHITE * 0.95), "metal"); W.add(rope([(x1 + 1.05, PY + 2.2, z), (x1 + 1.05, PY + 0.62, z)], 0.018, ROPE, 5), "rope")
    W.put("boat_row", (x1 + 1.05, PY - 0.1, 23.9), 0.0, tint=BLUE)
    # the boats' deck, a man's height lower, and the way down to it
    deck(W, h, -96.0, -94.5, 18.4, 20.0, PY, "z", 0.19, joists=0.7); pile(h, -95.85, 18.55, PY - 0.24, 0.1); pile(h, -95.85, 19.85, PY - 0.24, 0.1); rail(W, h, [(-94.55, 18.45), (-95.94, 18.45), (-95.94, 19.95)], PY)
    s = W.on(-95.22, 0, 20.0); far = stairs(s, h, 1.35, PY, LY); s.add([beam((-0.74, PY + 0.94, 0.02), (-0.74, LY + 0.94, far), 0.06, 0.06, h.tone(WHITE, 0.03))] + [beam((-0.74, PY - (PY - LY) * t - 0.1, far * t), (-0.74, PY - (PY - LY) * t + 0.92, far * t), 0.07, 0.07, h.tone(WHITE, 0.03)) for t in (0.33, 0.66, 1.0)], "painted")
    deck(W, h, -100.0, -94.7, 10.0, 24.0, LY, "x", 0.2); deck(W, h, -100.0, -94.7, 24.0, 38.0, LY, "x", 0.2)
    for z in (10.6, 15.5, 20.5, 25.5, 30.5, 37.4):
        pile(h, -99.75, z, LY + h.u(0.95, 1.2), 0.14); pile(h, -97.2, z, LY - 0.26, 0.13); W.add(beam((-99.9, LY - 0.33, z + 0.2), (-94.75, LY - 0.33, z + 0.2), 0.16, 0.2, h.tone(WOODOLD, 0.05)), "timber")
    ladder(W.on(-100.03, 0, 28.0, -math.pi / 2), h, -1.2, LY, over=0.0); ladder(W.on(-97.0, 0, 38.03, 0), h, -1.2, LY)
    W.put("fender_tyre", (-100.03, LY, 17.6), -math.pi / 2); W.put("fender_tyre", (-100.03, LY, 22.4), -math.pi / 2); W.put("fender_tyre", (-100.03, LY, 33.4), -math.pi / 2)
    W.put("fuel_pump", (-95.2, LY, 36.8), -math.pi / 2, tint=CORAL); W.put("rope_coil", (-99.2, LY, 24.7), 2.0); W.put("crate_stack", (-95.15, LY, 16.9), -math.pi / 2, tint=BLUE); W.put("oars", (-94.75, LY, 12.6), -math.pi / 2); W.put("net_heap", (-98.8, LY, 35.8), 0.5); W.put("crab_pot", (-98.9, LY, 12.2), 0.4); W.put("tool_box", (-99.0, LY, 26.4), 1.1)
    W.put("lantern_stand", (-99.75, LY + 1.12, 20.5), 0.3); W.lamp((-99.75, LY + 1.35, 20.5), power=0.8); W.put("lantern_hang", (-94.62, PY - 0.25, 33.0), 0.0); W.lamp((-94.62, PY - 0.7, 33.0), power=0.8)
    W.spot("batar-jobb", "work", (-99.2, LY, 25.6), -math.pi / 2, "splicing a rope"); W.spot("batar-sitt", "sit", (-99.7, LY, 29.6), -math.pi / 2); W.spot("batar-prat", "talk", (-97.0, LY, 15.6), 0.8); W.spot("batar-prat2", "stand", (-96.2, LY, 16.4), 0.8 + math.pi)
    # under the pier: the way the man who mends it goes. Two of its lengths are gone; he has not needed them.
    cat = lambda a, b: (W.add(boards(h, -92.62, -91.42, a, b, LY, "x", 0.2, new=0.02), "timber", along=(1, 0, 0)), W.add([beam((x, LY - 0.12, a), (x, LY - 0.12, b), 0.07, 0.13, h.tone(WOODOLD, 0.06)) for x in (-92.5, -91.55)], "timber"), W.block(-92.62, -91.42, LY - 0.2, LY, a, b))
    W.add(boards(h, -94.7, -92.6, 12.0, 13.3, LY, "z", 0.2), "timber", along=(0, 0, 1)); W.add([beam((-94.7, LY - 0.12, z), (-92.6, LY - 0.12, z), 0.07, 0.13, h.tone(WOODOLD, 0.06)) for z in (12.15, 13.15)], "timber"); W.block(-94.7, -92.6, LY - 0.2, LY, 12.0, 13.3)
    cat(12.0, 19.0); cat(21.4, 27.6); cat(30.3, 38.0); deck(W, h, -91.4, -88.1, 34.9, 37.4, LY, "z", 0.2, joists=1.2, low=0.13); pile(h, -88.3, 35.1, LY - 0.2, 0.1); pile(h, -88.3, 37.3, LY - 0.2, 0.1)
    W.add([pole((x, LY - 0.1, z), (x, under - 0.15, z), 0.014, IRON * 1.5, segs=1, sides=5) for z in (12.4, 15.0, 18.6, 21.8, 25.0, 27.2, 30.7, 35.0, 37.7) for x in (-92.58, -91.46)] + [pole((x, LY - 0.1, z), (x, under, z), 0.014, IRON * 1.5, segs=1, sides=5) for x, z in ((-94.5, 12.1), (-94.5, 13.2))], "metal", longest=2.5)
    W.add([board((x1 - 0.03, LY - 0.1, zz), (x1 - 0.03, PY - 0.25, zz), 0.2, 0.035, wood(h), up=(1, 0, 0)) for zz in (36.55, 36.75, 36.95, 37.15)], "timber"); W.block(x1 - 0.05, x1 - 0.01, LY - 0.1, PY - 0.02, 36.45, 37.25)
    ladder(W.on(x1 + 0.03, 0, 36.85, math.pi / 2), h, LY, PY, over=0.9, paint=WHITE); ladder(W.on(-88.05, 0, 36.7, math.pi / 2), h, -1.4, LY, over=0.0)
    W.put("bucket", (-92.3, LY, 25.9), 1.0); W.put("lantern_hang", (-91.5, under - 0.24, 24.95), 0.5); W.lamp((-91.5, under - 0.7, 24.95), power=0.9); W.put("lantern_hang", (-92.55, under - 0.24, 14.95), 0.5); W.lamp((-92.55, under - 0.7, 14.95), power=0.8)


def fish_landing():
    h = Hand(13); x0, x1, z0, z1 = -113.0, -95.5, -8.0, 10.0; X = [x0, -107.2, -101.3, x1]
    for a, b in zip(X, X[1:]):
        deck(W, h, a, b, z0, z1, FY, "x", 0.2, hard=False, fascia=False)
    W.add([beam((x, FY - 0.16, z0), (x, FY - 0.16, z1), 0.05, 0.2, h.tone(WOOD2, 0.05)) for x in (x0 - 0.03, x1 - 0.02)], "timber"); W.block(x0, x1, FY - 0.26, FY, z0, z1)
    for z in (-7.4, -2.2, 3.4, 9.5):
        bent(h, z, (-112.6, -107.2, -101.6, -96.2), FY - 0.23, 0.35)
    # Bete och is
    b = W.on(-109.7, FY, -5.4); ho = {"front": [(0.95, 1.95, 0, 2.12), (-2.1, 0.25, 1.0, 2.12)], "right": [(-0.7, 0.5, 1.0, 1.95)], "left": [(-0.6, 0.6, 1.0, 1.95)]}
    S = cabin(b, h, 5.6, 4.0, 0.0, 2.55, "painted", FALU, WHITE, ho, 1.15, across=True, side=0.55, end=0.4, foot=0.12, along=(0, 1, 0)); q = S["front"]; q.add(slab(-2.25, 0.4, 0.94, 1.0, -0.2, 0.34, WOOD, 0.012), "timber"); q.block(-2.25, 0.4, 0.9, 1.0, 0.0, 0.34)
    q.add([beam((x, 0.62, 0.02), (x, 0.92, 0.3), 0.05, 0.05, WHITE) for x in (-2.0, 0.15)], "painted"); awning(q, h, -2.45, 0.6, 2.46, 1.35, 0.42, (SEA, WHITE), 9); glazed(S["right"], h, [(-0.7, 0.5, 1.0, 1.95)], glow=0.6); glazed(S["left"], h, [(-0.6, 0.6, 1.0, 1.95)], glow=0.6)
    b.put("counter_24", (-0.95, 0.012, 0.95), 0.0, tint=MINT); b.put("shelf_goods_a", (-1.9, 0.012, -1.82), 0.0); b.put("shelf_goods_c", (-0.6, 0.012, -1.82), 0.0); b.put("fridge", (0.75, 0.012, -1.5), 0.0, tint=WHITE); b.put("lamp_hang", (-0.6, 2.5, 0.0), 0.0, tint=MINT); b.lamp((-0.6, 1.6, 0.0), power=1.1); b.put("till", (0.0, 1.06, 0.95), math.pi); b.put("fish_scales", (-1.7, 2.35, 1.35), 0.3); b.put("crate_fish", (-1.6, 1.07, 0.95), 0.1)
    q.put("door_leaf", (0.98, 0.02, 0.03), -2.0, tint=WHITE); q.put("blackboard", (2.35, 0, 0.75), 0.3); q.put("crate_fish", (-1.75, 1.0, 0.16), 0.05); q.put("sign_board_24", (-0.95, 2.62, 0.04), 0.0, tint=WHITE); q.put("lamp_wall", (2.45, 2.2, 0.0), 0.0); q.lamp((2.45, 2.05, 0.45), power=1.2); b.spot("bete-disk", "sell", (-0.95, 0.012, 0.4), 0.0, "bait, ice, advice"); q.spot("bete-kund", "stand", (-1.75, 0, 0.85), math.pi - 0.5); q.spot("bete-dorr", "lean", (2.2, 0, 0.3), 0.4)
    q.cut("sign_fisk", (-0.95, 2.87, 0.125), wide=1.2, high=0.44)
    b.put("vent", (1.4, 3.35, -0.7), 0.0); b.put("aerial_b", (-2.2, 3.35, -0.6), 0.5)
    # the smokehouse, tarred, and its wood
    r = W.on(-101.4, FY, -6.2, 0.0); S = cabin(r, h, 2.7, 2.7, 0.0, 2.25, "planks", TAR, TAR * 1.2, {"front": [(-0.45, 0.45, 0, 1.95)]}, 1.0, side=0.4, end=0.35, foot=0.12, rtint=lin("#8d8378")); r.put("chimney_c", (0.55, 3.0, -0.6)); S["front"].put("door_leaf", (-0.42, 0.02, 0.0), -0.5, tint=TAR * 2.2)
    r.add([pole((-0.95, 1.95, z), (0.95, 1.95, z), 0.02, WOOD2, segs=1, sides=5) for z in (-0.8, -0.3, 0.2)], "timber"); r.put("crate_fish", (0.7, 0.02, -0.7), 0.4); r.lamp((0, 0.5, -0.6), "#ff7a30", power=0.9)
    logs = [pole((1.62 + 0.13 * (i % 2) + h.g(0.01), 0.09 + 0.155 * k, -1.05 + 0.17 * i), (2.02 + 0.1 * (i % 2), 0.09 + 0.155 * k, -1.05 + 0.17 * i), 0.082, h.tone(LOG, 0.1), segs=1, sides=6, seed=i + k) for k in range(6) for i in range(13)]; r.add(logs, "bark"); r.block(1.55, 2.15, 0, 0.98, -1.15, 1.05); r.put("barrel", (-1.85, 0, 0.9), 0.2); r.spot("rokeri", "work", (0.2, 0.0, 1.95), math.pi, "smoking fish, slowly")
    # from the one roof to the other: the pole the split fish dries on
    a, b_ = np.array([-102.72, FY + 2.30, -4.55]), np.array([-107.2, FY + 2.42, -4.1]); W.add(beam(a - [0, 0.1, 0], b_ - [0, 0.1, 0], 0.2, 0.2, h.tone(LOG, 0.05), ch=0.03), "timber", small=False); s_ = unit(np.cross(unit(b_ - a), (0, 1, 0))) * 0.11; q = [a - s_, a + s_, b_ + s_, b_ - s_]; W.hard(plate(*(q if np.cross(q[1] - q[0], q[3] - q[0])[1] > 0 else q[::-1]), 0.2), "wood"); W.add([beam((-105.0, FY, -4.33), (-105.0, FY + 2.2, -4.33), 0.13, 0.13, h.tone(WOODOLD, 0.05))], "timber"); W.block(-105.07, -104.93, FY, FY + 2.2, -4.4, -4.26); fish_line(W, h, a - [0.5, 0.2, 0], b_ + [0.5, -0.2, 0], 13)
    # the stall where the morning is sold
    W.put("market_stall_sea", (-104.6, FY, 3.2), 0.0); W.put("crate_fish", (-105.3, FY + 0.86, 3.4), 0.1); W.put("crate_fish", (-104.6, FY + 0.86, 3.35), -0.05); W.put("crate_fish", (-103.95, FY + 0.86, 3.4), 0.12); W.put("fish_boxes", (-106.6, FY, 3.0), 1.4); W.put("barrel_half", (-102.9, FY, 3.6), 0.0); W.put("fish_scales", (-105.5, FY + 2.05, 3.85), 0.2); W.put("bucket", (-102.6, FY, 2.6), 0.0)
    W.spot("fisk-salj", "sell", (-104.6, FY, 2.2), 0.0, "fish, by weight, by mood"); W.spot("fisk-kop", "stand", (-104.9, FY, 4.9), math.pi); W.spot("fisk-kop2", "talk", (-103.9, FY, 5.1), math.pi - 0.4)
    # nets and lines
    for x, z, a in ((-111.0, 1.2, 0.1), (-110.8, 4.2, -0.06), (-111.2, 7.2, 0.05)):
        W.put("net_rack", (x, FY, z), a)
    W.put("fish_rack", (-107.6, FY, 7.6), 0.1); W.put("net_heap", (-108.9, FY, 1.8), 0.7); W.put("buoy_ball", (-109.3, FY, 3.0), 0.0, tint=CORAL); W.put("buoy_ball", (-109.7, FY, 2.6), 1.0, tint=MUSTARD); W.put("buoy_can", (-112.3, FY, -1.4), 0.4, tint=CORAL); W.put("buoy_spar", (-112.5, FY, -2.2), 0.4); W.put("anchor", (-98.2, FY, -7.9), 0.0); W.put("crab_pots", (-98.4, FY, -4.6), 1.45); W.put("crate_stack", (-96.3, FY, 8.7), 0.4, tint=OCHRE); W.put("barrel", (-105.9, FY, -3.0), 0.3); W.put("barrel", (-105.25, FY, -3.25), 1.3); W.put("handcart", (-98.9, FY, 1.6), 0.8); W.put("bench_wood", (-110.2, FY, -2.2), 0.0)
    W.spot("nat-lagar", "work", (-109.6, FY, 1.3), -1.2, "mending what was mended"); W.spot("nat-bank", "sit", (-110.2, FY + 0.45, -2.2), 0.0); W.spot("landning-ut", "stand", (-112.4, FY, 8.8), -1.2)
    rail(W, h, [(x0 + 0.06, z0 + 0.1), (x0 + 0.06, z1 - 0.1)], FY, kind="rope", paint=WOOD2, each=2.2); rail(W, h, [(x0 + 0.1, z0 + 0.06), (-95.6, z0 + 0.06)], FY, kind="rope", paint=WOOD2, each=2.2)
    for x in (-108.4, -99.5):
        W.put("lamp_post", (x, FY, 9.4), 0.0); W.lamp((x, FY + 3.2, 9.4), power=1.7)
    W.put("bollard", (-105.6, FY, 9.6), 0.0); W.put("bollard", (-101.0, FY, 9.6), 0.0)
    # down to the boats
    stairs(W.on(-97.4, 0, z1), h, 2.6, FY, LY)
    # The crane. Its arm is the way out to the boats for whoever does not care for stairs.
    c = W.on(-102.35, FY, 8.7); c.add(lathe([(0.52, 0), (0.52, 0.12), (0.3, 0.2), (0.27, 0.3)], 14, IRON * 1.6), "metal", solid="box"); c.add([lathe([(0.17, 0.2), (0.14, 3.3), (0.0, 3.36)], 12, lin("#d9a63c"))], "metal"); c.hard(hexa(0, 0, 0.16, 0, 3.3), "metal")
    arm = 3.05; c.add([beam((0, arm, -0.9), (0, arm, 6.4), 0.22, 0.26, lin("#d9a63c"), ch=0.02), beam((0, arm - 0.18, 0.2), (0, arm - 0.05, 3.6), 0.1, 0.1, lin("#c08f2f")), beam((0, 1.35, 0.13), (0, arm - 0.13, 2.5), 0.12, 0.12, lin("#d9a63c"), up=(1, 0, 0)), beam((0, arm - 0.2, -0.78), (0, arm - 0.2, -0.3), 0.5, 0.5, IRON * 1.7, ch=0.05)], "metal", along=(0, 0, 1)); c.block(-0.13, 0.13, arm - 0.13, arm + 0.13, -0.9, 6.4, "metal");
    c.add([torus(0.09, 0.025, IRON * 1.5, at=(0, arm - 0.2, 6.2), M=RY(math.pi / 2), n=12, k=5), chain([(0, arm - 0.25, 6.2), (0, 1.2, 6.2)], 0.02, IRON * 1.4, 0.1), torus(0.38, 0.018, IRON * 1.5, at=(0.24, 1.2, 0.0), M=RY(math.pi / 2), n=18, k=5)] + [pole((0.24, 1.2, 0), (0.24, 1.2 + 0.38 * math.cos(a), 0.38 * math.sin(a)), 0.012, IRON * 1.5, segs=1, sides=5) for a in np.arange(5) * TAU / 5] + [pole((0.1, 1.2, 0), (0.3, 1.2, 0), 0.03, IRON * 1.5, segs=1, sides=6)], "metal")
    c.add(sweep([(0, 1.22, 6.2), (0, 1.08, 6.22), (0, 0.98, 6.14), (0, 1.02, 6.06), (0, 1.1, 6.07)], tube_profile(0.022, 6), IRON * 1.5, scale=[1.2, 1.2, 1.1, 0.8, 0.4]), "metal")
    ladder(c.on(0, 0, -0.95, math.pi), h, 0.1, arm + 0.12, iron=True, over=0.0, stand=0.12); c.add([beam((x, 0, -0.84), (x, arm - 0.1, -0.84), 0.08, 0.08, lin("#d9a63c"), ch=0.01) for x in (-0.24, 0.24)] + [beam((sg * 0.24, y0, -0.84), (-sg * 0.24, y0 + 0.75, -0.84), 0.05, 0.02, lin("#c08f2f"), ch=0.006) for sg, y0 in ((1, 0.1), (-1, 0.85), (1, 1.6))], "metal"); c.block(-0.27, 0.27, 0, arm - 0.12, -0.88, -0.8, "metal"); W.put("crate_big", (-104.3, FY, 8.5), 0.15); W.put("crate_long", (-104.4, FY, 7.3), 1.5)


def boats():
    h = Hand(14)
    # Berit, 11.5 m, who fishes
    f = W.on(-102.35, 0, 19.4, 0.0); edge, high = hull(f, h, 11.5, 3.6, 1.35, 1.95, 2.85, 2.1, 0.9, WHITE, FALU, NAVY)
    w = f.on(0, 0, -2.3); ho = {"front": [(-0.85, -0.1, 1.25, 1.95), (0.1, 0.85, 1.25, 1.95)], "right": [(-0.75, -0.1, 1.25, 1.95), (0.1, 0.75, 1.25, 1.95)], "left": [(-0.75, -0.1, 1.25, 1.95), (0.1, 0.75, 1.25, 1.95)], "back": [(-0.35, 0.35, 0.0, 1.9)]}
    S = cabin(w, h, 2.0, 1.9, 1.36, 2.15, "painted", WHITE, NAVY, ho, 0.0, roof=None, thick=0.07, along=(1, 0, 0), foot=0.02); w.add(slab(-1.2, 1.2, 3.5, 3.6, -1.15, 1.25, NAVY, 0.03), "painted", along=(0, 0, 1)); w.block(-1.2, 1.2, 3.46, 3.6, -1.15, 1.25)
    for k in ("front", "right", "left"):
        glazed(S[k], h, [(a, b, 1.36 + lo, 1.36 + hi) for a, b, lo, hi in ho[k]], 0.07, glow=0.5, bars=0)
    w.add([pole((0, 3.6, -0.6), (0, 5.4, -0.6), 0.03, WHITE, segs=1, sides=6), lathe([(0.1, 0), (0.13, 0.14), (0.13, 0.2), (0, 0.24)], 10, CORAL).at(0.75, 3.6, 0.7), pole((-0.75, 3.6, 0.6), (-0.75, 3.85, 0.6), 0.02, WHITE, segs=1), beam((-1.0, 3.88, 0.6), (-0.5, 3.88, 0.6), 0.1, 0.06, WHITE)], "painted"); w.put("lifebuoy", (1.02, 2.75, -0.55), math.pi / 2); w.lamp((0, 3.3, 0.0), power=0.7)
    m = f.on(0, 0, 1.35); mast = 8.4; m.add([pole((0, 1.3, 0), (0, mast, 0.0), 0.085, WOOD, segs=2, sides=8, taper=(1.15, 0.6))], "timber"); m.hard(hexa(0, 0, 0.1, 1.3, mast), "wood"); m.line("pole", (0, 1.4, 0), (0, mast - 0.4, 0)); bm = [(0, 2.9, 0.15), (0, 4.6, 3.9)]; m.add([pole(*bm, 0.06, WOOD, segs=1, sides=7)], "timber"); m.add([rope([(0, mast - 0.3, 0), bm[1]], 0.012, IRON * 1.5, 4), rope([(0, mast - 0.2, 0), (0, high(5.4) + 0.2, 4.75)], 0.012, IRON * 1.5, 4), rope([(0, mast - 0.4, 0), (edge(-0.2) + 0.02, high(0) + 0.05, -1.5)], 0.012, IRON * 1.5, 4), rope([(0, mast - 0.4, 0), (-edge(-0.2) - 0.02, high(0) + 0.05, -1.5)], 0.012, IRON * 1.5, 4), rope([bm[1], (0, 1.9, 3.7)], 0.014, ROPE, 4)], "metal")
    f.add(slab(-0.75, 0.75, 1.35, 1.72, 2.2, 3.7, NAVY, 0.03), "painted"); f.block(-0.75, 0.75, 1.3, 1.72, 2.2, 3.7); f.put("winch", (0, 1.36, 0.2), math.pi, 0.75); f.put("net_heap", (0.2, 1.36, -4.35), 0.3, 0.9); f.put("crate_fish", (-0.95, 1.36, 0.6), 0.2, tint=CORAL); f.put("crate", (1.0, 1.36, 0.9), 1.5, tint=BLUE); f.put("buoy_ball", (-1.1, 1.36, -3.6), 0.0, 0.8, CORAL); f.put("rope_coil", (0.0, 1.36, 4.3), 0.0, 0.8)
    for z in (-3.8, 3.6):
        a = f.p((edge(z) + 0.05, high(z) + 0.02, z)); mooring(f, a, (-99.75, LY + 0.75, 15.5 if z < 0 else 25.5), 0.25, h=h)
    # a launch from before the war with nobody
    f = W.on(-101.75, 0, 32.4, 0.05); edge, high = hull(f, h, 7.4, 2.35, 1.02, 1.32, 1.75, 1.4, 0.55, lin("#c98d54"), lin("#5d7f6a"), WHITE, transom=0.35, k=15, inner=WOOD)
    f.add(sheet([[(math.sin(a) * 1.0, 1.32 + 1.05 * math.cos(a) * (0.86 + 0.14 * v), 0.2 + v * 1.7) for a in np.linspace(-1.45, 1.45, 9)] for v in np.linspace(0, 1, 4)], NAVY), "cloth", both=True, small=False, along=(0, 0, 1)); f.hard(sideways([(0.2, 1.3), (0.2, 2.2), (1.9, 2.38), (1.9, 1.3)], -0.85, 0.85), "cloth", BOUNCE); f.add([slab(-0.8, 0.8, 1.02, 1.42, -2.6, -2.1, WOOD, 0.02), slab(-0.35, 0.35, 1.02, 1.55, -1.3, -0.4, WOOD2, 0.03)], "timber", solid=True); f.put("lantern_hang", (0, 2.2, 0.3), 0.0, 0.8); f.lamp((0, 1.8, 0.4), power=0.5)
    for z, p in ((-2.6, 30.5), (2.4, 37.4)):
        mooring(f, f.p((edge(z), high(z), z)), (-99.75, LY + 0.7, p), 0.2, h=h)
    # the sloop on the bathers' side
    f = W.on(-87.75, 0, 12.4, math.pi); edge, high = hull(f, h, 7.6, 2.3, 1.0, 1.12, 1.55, 1.15, 0.6, NAVY, FALU, WHITE, transom=0.6, k=15, deck_tint=WOODNEW)
    f.add([slab(-0.62, 0.62, 1.0, 1.42, -0.6, 1.9, WHITE, 0.05)], "painted", solid=True); f.add([slab(-0.55, 0.55, 1.02, 1.04, -2.9, -0.75, WOOD2)], "planks", along=(0, 0, 1)); f.add([pole((0, 1.0, 0.9), (0, 9.6, 0.75), 0.07, WOOD, segs=2, sides=8, taper=(1.1, 0.55)), pole((0, 2.05, 0.75), (0, 2.0, -2.7), 0.05, WOOD, segs=1, sides=7)], "timber"); f.hard(hexa(0, 0.85, 0.09, 1.0, 9.5), "wood"); f.line("pole", (0, 1.5, 0.85), (0, 9.2, 0.76))
    s = np.linspace(0, 1, 9); f.add(sweep(np.stack([0.04 * np.sin(s * 12), 2.2 + 0.03 * np.sin(s * 19), 0.65 - s * 3.2], 1), tube_profile(0.13, 9, 0.85), WHITE, scale=0.8 + 0.3 * np.sin(s * math.pi) + 0.06 * np.sin(s * 25)), "cloth"); f.add([rope([(0, 2.3, 0.6 - i * 0.62), (0.13, 2.17, 0.6 - i * 0.62), (0, 2.03, 0.6 - i * 0.62), (-0.13, 2.17, 0.6 - i * 0.62), (0, 2.3, 0.6 - i * 0.62)], 0.012, ROPE, 4) for i in range(5)], "rope")
    f.add([rope([(0, 9.4, 0.75), (0, high(3.7) + 0.1, 3.85)], 0.01, IRON * 1.6, 4), rope([(0, 9.4, 0.75), (edge(0.4), 1.15, 0.4)], 0.01, IRON * 1.6, 4), rope([(0, 9.4, 0.75), (-edge(0.4), 1.15, 0.4)], 0.01, IRON * 1.6, 4), rope([(0, 9.4, 0.75), (0, 1.2, -3.7)], 0.01, IRON * 1.6, 4), pole((-0.9, 6.0, 0.8), (0.9, 6.0, 0.8), 0.022, WOOD, segs=1)], "metal"); mooring(f, f.p((-edge(2.6), high(2.6), 2.6)), (-90.05, 2.9, 8.5), 0.3, h=h); mooring(f, f.p((-edge(-2.6), high(-2.6), -2.6)), (-90.05, 2.9, 15.0), 0.3, h=h)
    # the work barge, with what is left of the breakwater on it
    f = W.on(-126.5, 0, 15.5, 0.35); L, B = 10.5, 4.6; f.add(slab(-B / 2, B / 2, -0.7, 1.12, -L / 2, L / 2, lin("#7c4a35"), 0.12), "metal"); f.add([beam((s * (B / 2 + 0.03), 1.0, -L / 2 + 0.1), (s * (B / 2 + 0.03), 1.0, L / 2 - 0.1), 0.14, 0.2, WOODOLD) for s in (-1, 1)], "timber"); f.add(slab(-B / 2 + 0.05, B / 2 - 0.05, 1.12, 1.2, -L / 2 + 0.05, L / 2 - 0.05, WOOD), "planks", along=(1, 0, 0)); f.block(-B / 2, B / 2, -0.7, 1.2, -L / 2, L / 2)
    for x, z, s in ((-1.0, -3.4, 1.5), (0.7, -3.7, 1.3), (-0.2, -2.3, 1.2), (1.2, -2.4, 1.0), (-0.3, -3.3, 1.1)):
        stone(f, h, (x, 1.45 + (0.85 if s == 1.1 else 0.0), z), s)
    f.put("crane_hand", (0, 1.2, 0.6), math.pi * 0.97); f.put("winch", (-1.2, 1.2, 2.6), math.pi / 2); f.put("barrel", (1.7, 1.2, 4.3), 0.0); f.put("barrel", (1.05, 1.2, 4.6), 0.0, tint=CORAL); f.put("generator", (-1.0, 1.2, 4.3), 0.1); f.put("fender_tyre", (B / 2 + 0.1, 1.15, 2.2), math.pi / 2); f.put("fender_tyre", (B / 2 + 0.1, 1.15, -2.2), math.pi / 2); f.put("bollard", (1.9, 1.2, -4.7), 0.0); ladder(f.on(B / 2 + 0.05, 0, 3.6, math.pi / 2), h, -0.9, 1.2, iron=True, over=0.0)
    for zz in (-3.6, -1.2, 1.2, 3.6):
        w = f.p((0, 0, zz)); PILES.append((round(float(w[0]), 2), round(float(w[2]), 2), 2.3, 1.2))
    f.spot("pramen", "work", (0.9, 1.2, 2.4), 0.5, "adding to the breakwater, one stone a year")
    # posts to step on, from the landing by the barge to the breakwater: nobody planned it as a path
    for i, (x, z, t) in enumerate(((-115.2, 8.6, 2.1), (-117.6, 9.7, 1.9), (-119.9, 10.9, 1.75), (-122.2, 12.0, 1.7), (-131.6, 18.4, 1.75), (-134.2, 18.2, 1.9), (-136.8, 17.6, 2.0), (-139.4, 17.4, 2.1), (-142.0, 17.2, 2.2))):
        pile(h, x, z, t, 0.24, 0.03)


def bath_house():
    h = Hand(15); K = W.on(-92.0, 0, 49.0); wl, tr, dr, rf = lin("#f3dfae"), WHITE, (SEA, CORAL, MUSTARD, BLUE, MINT), lin("#9db8a4")
    for a, b, c, e, r in ((-9, 0, -9, -3.2, "z"), (0, 9, -9, -3.2, "z"), (-9, -4, -3.2, 4.8, "x"), (4, 9, -3.2, 4.8, "x"), (-9, 0, 4.8, 9, "z"), (0, 9, 4.8, 9, "z")):
        deck(K, h, a, b, c, e, PY, r, 0.2, joists=1.3)
    for z in (-8.6, -3.55, 0.8, 5.15, 8.6):
        bent(h, z, (-8.6, -4.35) if abs(z - 0.8) < 0.1 else (-8.6, -4.35, 4.35, 8.6) if abs(z) < 7 else (-8.6, -3.0, 3.0, 8.6), PY - 0.23, 0.35, f=K, knees=False)
    bent(h, 0.8, (4.35, 8.6), PY - 0.23, 0.35, f=K, knees=False)
    K.add([beam((x, PY - 0.2, z0), (x, PY - 0.2, z1), 0.05, 0.3, h.tone(WHITE, 0.03)) for x, z0, z1 in ((-3.97, -3.2, 4.8), (3.97, -3.2, 4.8))] + [beam((-4, PY - 0.2, z), (4, PY - 0.2, z), 0.05, 0.3, h.tone(WHITE, 0.03)) for z in (-3.17, 4.77)], "painted")
    # The gate: a room on each side, a passage, and a turret over it that can be seen from the town
    for sd, holes in ((-1, {"back": [(-2.4, -1.4, 0.9, 2.05), (0.9, 2.5, 0.95, 2.05)], "front": [(-0.5, 0.5, 0, 2.12), (1.5, 2.5, 0.9, 2.05)], "left": [(-0.5, 0.5, 0.9, 2.05)]}), (1, {"back": [(-2.5, -1.5, 0.9, 2.05), (-0.4, 0.6, 0.9, 2.05)], "front": [(-2.5, -1.5, 0, 2.12), (0.3, 1.3, 0.9, 2.05)], "right": [(-0.5, 0.5, 0.9, 2.05)]})):
        c = K.on(sd * 5.15, PY, -7.3); S = cabin(c, h, 7.3, 3.0, 0.0, 2.5, "painted", wl, tr, holes, 0.95, across=True, side=0.42, end=0.22, foot=0.1, rtint=rf)
        for k, hs in holes.items():
            glazed(S[k], h, [o for o in hs if o[2] > 0.5], glow=0.55, curtain=WHITE)
        if sd < 0:
            S["back"].add(slab(0.7, 2.7, 0.9, 0.96, -0.1, 0.32, WOOD, 0.012), "timber"); S["back"].spot("kallbad-kassa", "sell", (1.7, 0, -0.6), 0.0, "tickets. There is no charge."); awning(S["back"], h, 0.6, 2.8, 2.42, 1.15, 0.36, (SEA, WHITE), 7); c.put("counter_24", (0.4, 0.012, 0.2), math.pi, tint=MINT); c.put("coffee_machine", (1.2, 1.07, 0.2), 0.0); c.put("shelf_goods_c", (-2.6, 0.012, 1.3), math.pi); c.put("stool_bar", (-0.4, 0.012, -0.75), 0.0, tint=CORAL)
        else:
            c.put("stove", (2.7, 0.012, -0.95), 0.0); c.add([slab(-0.6, 3.4, 0.45, 0.5, 0.75, 1.35, WOODNEW, 0.01), slab(-0.6, 3.4, 0.0, 0.45, 1.3, 1.35, WOODNEW)], "timber", along=(1, 0, 0)); c.block(-0.6, 3.4, 0, 0.5, 0.75, 1.35); c.put("bucket", (0.2, 0.52, 1.05), 0.0); c.spot("bastu", "sit", (1.4, 0.5, 1.05), math.pi, "the sauna. In this heat."); c.lamp((2.4, 1.2, -0.4), "#ff8a3c", power=0.8)
        c.lamp((0, 2.2, 0), power=0.8)
    t = K.on(0, PY, -7.3); t.add([beam((x, -0.1, z), (x, 4.3, z), 0.2, 0.2, h.tone(tr, 0.02), ch=0.02) for x in (-1.5, 1.5) for z in (-1.5, 1.5)], "painted")
    for x in (-1.5, 1.5):
        for z in (-1.5, 1.5):
            t.block(x - 0.1, x + 0.1, 0, 2.6, z - 0.1, z + 0.1)
    for q in boxed(t, 3.2, 3.2).values():   # boarded above the passage, with a round eye on each side
        q.add(slab(-1.6, 1.6, 2.62, 4.35, -0.1, 0), "painted", wl, along=(0, 1, 0), off=0); q.add([beam((-1.66, 2.62, 0.02), (1.66, 2.62, 0.02), 0.08, 0.2, h.tone(tr, 0.02)), beam((-1.66, 4.3, 0.02), (1.66, 4.3, 0.02), 0.1, 0.16, h.tone(tr, 0.02))], "painted"); q.add([lathe([(0.0, 0.0), (0.42, 0.0), (0.46, 0.05), (0.54, 0.05), (0.56, 0.0)], 20, lambda p, a: np.where((np.hypot(p[:, 0], p[:, 2]) < 0.44)[:, None], lin("#f7f2e2"), SEA)).xf(RX(math.pi / 2), (0, 3.48, 0.01))], "painted"); q.add([beam((0, 3.48, 0.03), (0, 3.78, 0.03), 0.035, 0.015, NAVY, up=(0, 0, 1)), beam((0, 3.48, 0.035), (0.2, 3.38, 0.035), 0.04, 0.015, NAVY, up=(0, 0, 1))], "painted")
        q.add(sweep([(-1.38, 2.0, -0.05), (-1.2, 2.3, -0.05), (-0.7, 2.52, -0.05), (0, 2.58, -0.05), (0.7, 2.52, -0.05), (1.2, 2.3, -0.05), (1.38, 2.0, -0.05)], box_profile(0.09, 0.09, 0.01), tr, up=(0, 0, 1)), "painted")
    t.block(-1.6, 1.6, 2.62, 4.35, -1.6, 1.6); R = 2.0; ye, yt = 4.4, 6.7
    for i in range(4):   # a tent of a roof, swept a little at its foot
        q = t.on(0, 0, 0, i * math.pi / 2); prof = [(R + 0.12, ye - 0.12), (R * 0.8, ye + 0.32), (R * 0.42, ye + 1.15), (0.0, yt)]; P = np.array([[(-r, y, r), (0, y, r), (r, y, r)] for r, y in prof]); g = sheet(P, (1, 1, 1)); g = g if g.n[1, 1] > 0 else sheet(P, (1, 1, 1), flip=True); q.add(g, "tin", rf, along=(0, 1, 0), off=0); q.add(beam((-R - 0.12, ye - 0.15, R + 0.12), (R + 0.12, ye - 0.15, R + 0.12), 0.06, 0.1, tr), "painted")
        q.hard(Geo([(-R, ye, R), (R, ye, R), (0, yt, 0)], [(0, 1, 2)], (0, 0.6, 1), (1, 1, 1)), "metal"); q.add(sweep([(prof[k][0], prof[k][1] + 0.03, prof[k][0]) for k in range(4)], tube_profile(0.05, 6), rf * 1.1), "metal")
    t.add([ball(0.16, MUSTARD, sides=12, rings=8, at=(0, yt + 0.14, 0)), pole((0, yt, 0), (0, yt + 1.9, 0), 0.02, WHITE, segs=1)], "metal"); s = np.linspace(0, 1, 6); t.add(sheet([[(0.02 + 1.0 * u, yt + 1.85 - 0.5 * v * (1 - 0.4 * u) - 0.1 * u, 0.09 * math.sin(u * 6)) for u in s] for v in (0, 0.5, 1)], np.array([[MUSTARD if v == 1 else BLUE for u in s] for v in range(3)])), "cloth", both=True, sway=np.tile(s * 0.8, 3), small=False)
    t.put("lantern_hang", (0, 2.6, 0)); t.lamp((0, 2.15, 0), power=1.4); t.put("door_leaf", (-1.42, 0.02, 1.45), math.pi / 2 + 0.25, tint=SEA)
    # Two rows of cabins to undress in, each with its own colour, and a gallery before them
    for sd in (-1, 1):
        g = K.on(sd * 7.6, PY, -0.4); w = g.on(0, 0, 0, sd * -math.pi / 2)   # its front looks at the water
        hs = [(-5.4 + 2.16 * i + 0.63, -5.4 + 2.16 * i + 1.53, 0.0, 2.05) for i in range(5)]; S = cabin(w, h, 10.8, 2.4, 0.0, 2.4, "painted", wl, tr, {"front": hs, "back": [(-4.7 + 2.16 * i, -4.3 + 2.16 * i, 1.55, 1.95) for i in range(5)]}, 0.75, across=True, side=0.45, end=0.2, foot=0.1, rtint=rf)
        for i in range(5):
            x = hs[i][0]; op = (i + (0 if sd < 0 else 2)) % 5; S["front"].put("door_leaf", (x + 0.0, 0.02, -0.06), {0: 0.0, 1: -1.9, 2: 0.0, 3: -0.5, 4: 0.0}[op], 0.95, dr[(i + (2 if sd > 0 else 0)) % 5])
            if i:
                w.add(slab(-5.4 + 2.16 * i - 0.04, -5.4 + 2.16 * i + 0.04, 0, 2.4, -1.1, 1.1), "painted", CHALK, along=(0, 1, 0), off=0, solid=True)
            w.add([slab(-5.4 + 2.16 * i + 0.2, -5.4 + 2.16 * i + 1.96, 0.42, 0.47, -1.06, -0.62, WOODNEW, 0.01)], "timber", along=(1, 0, 0)); w.block(-5.4 + 2.16 * i + 0.2, -5.4 + 2.16 * i + 1.96, 0.0, 0.47, -1.06, -0.62)
        # the gallery's posts and its own small roof edge
        S["front"].add([pole((x, 1.55, 0.05), (x, 1.55, 0.16), 0.014, IRON * 2, segs=1, sides=5) for x in np.arange(-5.0, 5.2, 0.54)], "metal")
        S["front"].put("lamp_wall", (-3.24, 2.1, 0.0)); S["front"].lamp((-3.24, 1.98, 0.42), power=1.0); S["front"].put("lamp_wall", (3.24, 2.1, 0.0)); S["front"].lamp((3.24, 1.98, 0.42), power=1.0)
    # down into the water: a stair along the west side of it, a landing, ladders
    s = K.on(-3.3, 0, 4.6, math.pi); far = stairs(s, h, 1.3, PY, 1.7, tint=WOODNEW); zc = 4.6 - far; deck(K, h, -4.0, -2.2, -3.1, zc, 1.7, "x", 0.2); [pile(h, *(K.p((x, 0, z))[[0, 2]]), 1.45, 0.11) for x, z in ((-2.35, -2.9), (-2.35, zc - 0.2))]; ladder(K.on(-2.17, 0, -1.6, math.pi / 2), h, -1.5, 1.7, over=0.9, paint=WHITE); ladder(K.on(3.95, 0, 1.6, -math.pi / 2), h, -1.5, PY, over=0.9, paint=WHITE)
    s.add([beam((-0.7, PY + 0.94, 0.05), (-0.7, 1.7 + 0.94, far), 0.06, 0.06, h.tone(WHITE, 0.03))] + [beam((-0.7, PY - (PY - 1.7) * k - 0.1, far * k), (-0.7, PY - (PY - 1.7) * k + 0.92, far * k), 0.06, 0.06, h.tone(WHITE, 0.03)) for k in (0.02, 0.35, 0.68, 1.0)], "painted")
    rail(K, h, [(-3.94, -3.14), (3.94, -3.14)], PY, kind="rope", paint=WHITE, each=2.0); rail(K, h, [(3.94, -3.1), (3.94, 0.9)], PY, kind="rope", paint=WHITE, each=2.0); rail(K, h, [(3.94, 2.3), (3.94, 4.74)], PY, kind="rope", paint=WHITE, each=2.0)
    # the terrace towards the sea
    rail(K, h, [(-8.94, 5.2), (-8.94, 8.94), (-6.7, 8.94)], PY); rail(K, h, [(-4.3, 8.94), (-1.9, 8.94)], PY); rail(K, h, [(1.9, 8.94), (8.94, 8.94), (8.94, 5.2)], PY)
    for x, z, a, tn in ((-7.8, 6.9, 0.05, WHITE), (-6.6, 6.8, -0.04, WHITE), (3.4, 6.9, 0.06, WHITE), (4.6, 7.0, -0.03, WHITE), (5.8, 6.85, 0.04, WHITE)):
        K.put("lounger", (x, PY, z), a, tint=tn)
    K.put("parasol_open_sea", (-7.2, PY, 7.1), 0.3); K.put("parasol_open_coral", (5.2, PY, 7.1), 0.9); K.put("table_cafe", (-2.9, PY, 6.4), 0.0); K.put("chair_bistro", (-3.6, PY, 6.4), math.pi / 2, tint=SEA); K.put("chair_bistro", (-2.9, PY, 7.15), math.pi, tint=SEA); K.put("cups", (-2.9, PY + 0.75, 6.4), 0.5); K.put("telescope", (7.6, PY, 8.3), 0.5); K.put("bin", (8.3, PY, 5.7), 0.4); K.put("pot_palm", (-8.3, PY, 5.7), 0.0); K.put("pot_lemon", (2.3, PY, -4.2), 0.4); K.put("pot_lemon", (-2.3, PY, -4.2), 1.4)
    K.put("lamp_post", (-5.2, PY, 5.4), 0.0); K.lamp((-5.2, PY + 3.2, 5.4), power=1.6); K.put("lamp_post", (5.0, PY, 5.35), 0.0); K.lamp((5.0, PY + 3.2, 5.35), power=1.6)
    for i, (x, z, a, k) in enumerate(((-7.8, 6.9, 0, "lie"), (4.6, 7.0, 0, "lie"), (-3.6, 6.4, math.pi / 2, "sit"), (-2.9, 7.15, math.pi, "sit"), (5.2, 1.2, -math.pi / 2, "stand"), (-5.0, -4.6, 0.4, "talk"), (-4.4, -3.9, 0.4 + math.pi, "stand"), (8.4, 6.6, math.pi / 2, "lean"), (-6.0, 1.6, math.pi / 2, "lean"))):
        K.spot(f"kallbad-{i}", k, (x, PY + (0.35 if k == "lie" else 0.45 if k == "sit" else 0), z), a)
    # Three heights to go in from. The plank gives.
    s = K.on(-5.5, 0, 9.0); s.add([slab(-1.15, 1.15, 2.92, 3.0, 0.0, 1.5)], "planks", WOOD, along=(1, 0, 0), off=0); s.block(-1.15, 1.15, 2.75, 3.0, 0.0, 1.5); s.add([slab(-1.15, 1.15, 3.4, 3.46, 0.0, 0.32, WOOD)], "planks", along=(1, 0, 0)); s.block(-1.15, 1.15, 3.2, 3.46, 0.0, 0.32); [pile(h, *(s.p((x, 0, 1.3))[[0, 2]]), 2.75, 0.13) for x in (-1.0, 1.0)]
    s.add([beam((0, 3.03, -0.0 + 0.3), (0, 3.10, 4.1), 0.46, 0.06, lin("#cfe3df"), ch=0.02, segs=2), beam((-0.3, 3.0, 1.35), (0.3, 3.0, 1.35), 0.12, 0.12, IRON * 1.6)], "painted", along=(0, 0, 1)); s.hard(slab(-0.24, 0.24, 3.0, 3.1, 0.4, 4.1), "wood", BOUNCE); s.add([rope([(sx * 0.6, 3.0, 0.4), (sx * 0.6, 3.95, 0.4), (sx * 0.6, 3.95, 1.9), (sx * 0.6, 3.0, 1.45)], 0.022, WHITE, 6) for sx in (-1, 1)], "metal")
    T = K.on(0, 0, 10.6)
    for x, z in ((-1.55, -1.5), (1.55, -1.5), (-1.55, 2.1), (1.55, 2.1)):
        w = T.p((x, 0, z)); pile(h, float(w[0]), float(w[2]), 4.75 if z > 0 else 9.0, 0.16, 0.0, tint=WOOD)
        if z > 0:
            T.add(beam((x, 4.7, z), (x, 7.75, z), 0.17, 0.17, h.tone(WHITE, 0.03)), "painted"); T.block(x - 0.09, x + 0.09, 4.7, 7.75, z - 0.09, z + 0.09)
    T.add([], "timber"); T.add([beam((x, y, -1.7), (x, y, z1), 0.12, 0.22, h.tone(WHITE, 0.03)) for y, z1 in ((4.78, 3.3), (7.78, 4.3)) for x in (-1.45, 0, 1.45)] + [beam((-1.75, y, z), (1.75, y, z), 0.16, 0.2, h.tone(WHITE, 0.03)) for y in (4.58, 7.58) for z in (-1.5, 2.1)], "painted")
    T.add([pole((sx * 1.55, 1.4, -1.5), (sx * 1.55, 4.4, 2.1), 0.06, WOODOLD, segs=1) for sx in (-1, 1)] + [pole((sx * 1.55, 5.1, -1.5), (sx * 1.55, 7.4, 2.1), 0.05, WOODOLD, segs=1) for sx in (-1, 1)], "timber")
    T.add(boards(h, -1.7, 1.7, -1.6, 3.4, 5.0, "x", 0.2, cols=(WOOD, WOOD3)), "timber", along=(1, 0, 0)); T.block(-1.7, 1.7, 4.8, 5.0, -1.6, 3.4); T.add(boards(h, -1.6, 1.6, -1.6, 4.4, 8.0, "x", 0.2, cols=(WOOD, WOOD3)), "timber", along=(1, 0, 0)); T.block(-1.6, 1.6, 7.8, 8.0, -1.6, 4.4)
    up = T.on(0, 0, -1.6, math.pi); far = stairs(up, h, 1.5, 5.0, PY); ladder(T.on(-1.62, 0, 0.05, -math.pi / 2), h, 5.0, 8.0, over=0.9, paint=WHITE)
    T.add(boards(h, -2.6, -1.7, -0.6, 1.95, 5.0, "x", 0.2), "timber", along=(1, 0, 0)); T.block(-2.6, -1.7, 4.85, 5.0, -0.6, 1.95); T.add([pole((-1.72, 4.0, z), (-2.5, 4.86, z), 0.045, WOODOLD, segs=1) for z in (-0.4, 1.75)], "timber"); rail(T, h, [(-1.7, -0.55), (-2.55, -0.55), (-2.55, 1.9), (-1.75, 1.9)], 5.0, kind="iron", paint=WHITE)
    rail(T, h, [(-1.64, 0.6), (-1.64, -1.55), (-0.85, -1.55)], 5.0, kind="iron", paint=WHITE); rail(T, h, [(0.85, -1.55), (1.64, -1.55), (1.64, 2.7)], 5.0, kind="iron", paint=WHITE); rail(T, h, [(-1.64, 2.0), (-1.64, 2.75)], 5.0, kind="iron", paint=WHITE); rail(T, h, [(-1.54, -0.4), (-1.54, -1.55), (1.54, -1.55), (1.54, 3.6)], 8.0, kind="iron", paint=WHITE); rail(T, h, [(-1.54, 0.55), (-1.54, 3.6)], 8.0, kind="iron", paint=WHITE)
    T.lamp((0, 7.5, 0.3), power=1.2); T.put("lantern_hang", (0, 7.72, 0.3)); T.spot("torn-hopp", "stand", (0.0, 4.9, 2.3), 0.0, "making up his mind"); T.spot("torn-foto", "photo", (0.0, 7.9, 2.5), 0.0, "Eight metres. It said so on the sign.")
    # The harbour's own small light
    f = K.on(8.0, PY, 8.0); f.add([lathe([(0.42, 0), (0.42, 0.1), (0.3, 0.2), (0.22, 2.3), (0.34, 2.42), (0.62, 2.5), (0.62, 2.58), (0.0, 2.58)], 14, lambda p, a: np.where(((p[:, 1] > 0.9) & (p[:, 1] < 1.6))[:, None], CORAL, WHITE)), lathe([(0.52, 3.32), (0.5, 3.4), (0.16, 3.78), (0.06, 3.86), (0.06, 4.05), (0, 4.1)], 12, CORAL)] + [pole((0.4 * math.cos(a), 2.58, 0.4 * math.sin(a)), (0.4 * math.cos(a), 3.34, 0.4 * math.sin(a)), 0.022, WHITE, segs=1) for a in np.arange(6) * TAU / 6], "metal"); f.add(lathe([(0.36, 2.6), (0.36, 3.32)], 12, lin("#ffe2a8")), "metal", mat="glass", glow=1.0, cast=False); f.hard(hexa(0, 0, 0.36, 0, 2.58), "metal"); f.lamp((0, 2.95, 0), "#ffd28a", 0.9, 2.4)
    # Where the bell is: a raft on legs, a good swim out
    b = W.on(-79.2, 0, 60.4, -math.pi / 2); deck(b, h, -1.7, 1.7, -1.7, 1.7, 1.7, "x", 0.2); [pile(h, *(b.p((x, 0, z))[[0, 2]]), 1.45 if z < 0 else 1.45, 0.14) for x in (-1.45, 1.45) for z in (-1.45, 1.45)]
    ladder(b.on(0, 0, 1.73, 0), h, -1.6, 1.7, over=0.0, paint=WHITE); ladder(b.on(-1.73, 0, 0.6, -math.pi / 2), h, -1.6, 1.7, over=0.9, paint=WHITE); ladder(b.on(1.73, 0, 0.6, math.pi / 2), h, -1.6, 1.7, over=0.9, paint=WHITE); b.put("route_bell", (0, 1.7, -0.5), 0.0); b.lamp((0, 3.9, -0.5), power=1.0); b.put("lifebuoy_post", (-1.4, 1.7, -1.35), 0.3)


def breakwater():
    """Stones, tipped in by three generations, with a path along the top as wide as a wheelbarrow and its owner."""
    h = Hand(16); way = np.array([(-141.0, -24.0), (-144.2, -15.0), (-147.0, -4.0), (-149.3, 8.0), (-150.8, 21.0), (-151.4, 33.0), (-151.5, 41.0)]); Y = 2.2; g0 = ground(-141, -24)
    tops = np.array([g0 + 0.05, 1.75, Y, Y, Y, Y, Y]); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(way, axis=0), axis=1))]); at = lambda s: np.array([np.interp(s, L, way[:, 0]), np.interp(s, L, tops), np.interp(s, L, way[:, 1])]); T = lambda s: unit(at(min(s + 0.5, L[-1])) * [1, 0, 1] - at(max(s - 0.5, 0)) * [1, 0, 1])
    # the heart of it
    P = []; Hh = []
    for s in np.linspace(0, L[-1], 24):
        c, t = at(s), T(s); n = np.array([t[2], 0, -t[0]]); lo = min(ground(c[0], c[2]) - 0.6, c[1] - 0.4); w = 1.35 + (c[1] - lo) * 0.95; P.append([c - n * w + [0, lo - c[1], 0], c - n * 1.35 + [0, -0.1, 0], c + n * 1.35 + [0, -0.1, 0], c + n * w + [0, lo - c[1], 0]]); Hh.append(c)
    P = np.array(P); g = sheet(P, (1, 1, 1)); g = g if g.n[g.n.shape[0] // 2, 1] > 0 or g.n[:, 1].mean() > 0 else sheet(P, (1, 1, 1), flip=True); g.c = np.clip(np.ones(3) * (1 - 0.5 * smooth(0.8, 0.1, g.p[:, 1]))[:, None], 0, 1); W.add(g, "rock", off=0); W.hard(g, "stone")
    # slabs to walk on
    s = 0.3; sl = []
    while s < L[-1] - 0.2:
        ln = h.u(0.9, 1.5); a, b = at(s), at(min(s + ln, L[-1])); t = unit(b - a); n = np.array([t[2], 0, -t[0]]); n = unit(n); w = h.u(0.95, 1.08); sl.append(beam(a + t * 0.008 + [0, -0.07, 0] + n * h.g(0.03), b - t * 0.008 + [0, -0.07, 0] + n * h.g(0.03), 2 * w, 0.15, h.tone(lin("#ddd6c8"), 0.07), ch=0.025)); s += ln
    W.add(sl, "flag")
    for a, b in zip(np.linspace(0, L[-1], 12), np.linspace(0, L[-1], 12)[1:]):
        p, q = at(a), at(b); t = unit((q - p) * [1, 0, 1]); n = np.array([t[2], 0, -t[0]]); W.hard(plate(p - n * 1.05 - t * 0.1, q - n * 1.05 + t * 0.1, q + n * 1.05 + t * 0.1, p + n * 1.05 - t * 0.1, 0.4) if np.cross(q - p, n)[1] > 0 else plate(p + n * 1.05 - t * 0.1, q + n * 1.05 + t * 0.1, q - n * 1.05 + t * 0.1, p - n * 1.05 - t * 0.1, 0.4), "stone")
    # the stones themselves, three deep on each side
    for sd in (-1, 1):
        for row, (out, dy, size) in enumerate(((1.75, -0.45, 1.25), (2.75, -1.35, 1.5), (3.8, -2.35, 1.6))):
            s = 4.0 + row * 0.5
            while s < L[-1] + 0.5:
                c, t = at(min(s, L[-1])), T(min(s, L[-1])); n = np.array([t[2], 0, -t[0]]) * sd; q = c + n * (out + h.g(0.12)) + [0, dy + h.g(0.1), 0]; b = ground(q[0], q[2]); z = size * h.u(0.8, 1.2)
                if q[1] > b - 0.35:
                    stone(W, h, (q[0], q[1], q[2]), z, hard=row < 2, plain=row > 0 or int(s * 7) % 2 == 0)
                elif row == 0:
                    stone(W, h, (q[0], b + 0.1, q[2]), z * 0.8, plain=True)
                s += size * h.u(0.78, 1.0)
    # its head
    E = np.array([-151.5, 0, 45.0]); R = 4.0; W.add(lathe([(R + 0.1, -3.2), (R, 1.6), (R + 0.12, 1.75), (R + 0.12, Y - 0.02), (R - 0.05, Y + 0.02), (0, Y + 0.03)], 22, lambda p, a: np.clip(np.ones((len(p), 3)) * (1 - 0.45 * smooth(0.9, 0.1, p[:, 1]))[:, None], 0, 1), crease=30).at(*E), "stone_wall", lin("#f0e8da"), off=0); W.hard(hexa(E[0], E[2], R, -3.2, Y + 0.02, 12), "stone")
    for i in range(26):
        a = i / 26 * TAU + h.g(0.05)
        if abs((a - math.pi * 1.5 + math.pi) % TAU - math.pi) < 0.5 or 2.6 < a < 3.35:   # free where the path comes in, and where one jumps off
            continue
        for r, y, sz in ((R + 0.75, 1.25, 1.35), (R + 1.8, 0.2, 1.6), (R + 2.9, -1.0, 1.7)):
            if (i + int(r)) % 2 or r < R + 1:
                stone(W, h, (E[0] + math.cos(a) * r, y + h.g(0.12), E[2] + math.sin(a) * r), sz * h.u(0.85, 1.15), hard=r < R + 2, plain=r > R + 1)
    PILES.extend((round(float(at(s)[0]), 2), round(float(at(s)[2]), 2), 3.6, Y) for s in np.arange(9, L[-1], 4.5)); PILES.append((float(E[0]), float(E[2]), 6.6, 8.0))
    # the beacon
    b = W.on(E[0] - 0.3, Y, E[2] + 0.3); b.add([lathe([(1.5, 0.0), (1.5, 0.35), (1.42, 0.42), (1.2, 0.45)], 20, lin("#e9e2d4"))], "flag"); b.add(lathe([(1.2, 0.42), (0.86, 4.7), (0.98, 4.8), (1.55, 4.95), (1.55, 5.08), (0, 5.08)], 20, lambda p, a: np.where(((p[:, 1] > 1.75) & (p[:, 1] < 3.1))[:, None], CORAL, WHITE)), "plaster"); b.hard(hexa(0, 0, 1.5, 0, 0.42, 12), "stone"); b.hard(hexa(0, 0, 1.0, 0.4, 4.9, 12), "plaster"); b.hard(hexa(0, 0, 1.55, 4.92, 5.08, 12), "stone")
    b.add([lathe([(0.62, 5.08), (0.62, 5.3)], 14, WHITE), lathe([(0.78, 6.35), (0.74, 6.45), (0.3, 6.95), (0.1, 7.05), (0.1, 7.3), (0, 7.36)], 16, CORAL)] + [pole((0.58 * math.cos(a), 5.3, 0.58 * math.sin(a)), (0.58 * math.cos(a), 6.38, 0.58 * math.sin(a)), 0.025, WHITE, segs=1) for a in np.arange(8) * TAU / 8], "metal"); b.add(lathe([(0.55, 5.3), (0.55, 6.36)], 16, lin("#ffd9a0")), "metal", mat="glass", glow=1.0, cast=False); b.hard(hexa(0, 0, 0.6, 5.08, 6.4, 8), "metal"); b.hard(lathe([(0.78, 6.36), (0.1, 7.05), (0, 7.06)], 8, WHITE), "metal"); b.lamp((0, 5.85, 0), "#ffb46a", 1.1, 3.0)
    ring = [(1.45 * math.cos(a), 1.45 * math.sin(a)) for a in np.linspace(math.pi * 0.5 + 0.35, math.pi * 2.5 - 0.35, 13)]; rail(b, h, ring, 5.08, 0.95, 3, WHITE, kind="iron", hard=False); [b.fence(p, q, 0.08, 5.08, 6.0, "metal") for p, q in zip(ring, ring[1:])]
    ladder(b.on(0, 0, 1.0), h, 0.42, 5.08, iron=True, over=0.7, stand=0.55); b.on(0, 0, 0, math.pi).put("door_plain_flat", (0, 0.42, 1.16), 0.0, tint=SEA); b.hard(slab(-0.3, 0.3, 4.92, 5.08, 1.4, 1.75), "metal"); b.add(slab(-0.3, 0.3, 5.03, 5.08, 1.4, 1.75), "metal", IRON * 1.6)
    # a plank to go in from, a ladder to come up by
    p = W.on(E[0], 0, E[2], -math.pi / 2); p.add([beam((0, Y + 0.05, R - 1.6), (0, Y + 0.12, R + 3.1), 0.42, 0.06, lin("#cfe3df"), ch=0.02, segs=2), slab(-0.35, 0.35, Y, Y + 0.05, R - 1.7, R - 1.2, IRON * 1.7)], "painted", along=(0, 0, 1)); p.hard(slab(-0.22, 0.22, Y, Y + 0.1, R - 1.6, R + 3.1), "wood", BOUNCE); ladder(p.on(1.5, 0, R + 0.1), h, -1.5, Y, iron=True, over=0.0)
    for s, sd in ((14, 1), (30, -1), (46, 1), (60, -1)):
        c, t = at(s), T(s); n = np.array([t[2], 0, -t[0]]) * sd; q = c + n * 0.85; W.put("lantern_stand", q + [0, 0.0, 0], h.u(0, 6)); W.lamp(q + [0, 0.3, 0], power=0.7)
    for s, k, a in ((22, "fish", math.pi / 2), (38, "sit", -math.pi / 2), (52, "fish", -math.pi / 2)):
        c, t = at(s), T(s); n = np.array([math.sin(a), 0, math.cos(a)]); W.spot(f"piren-{s}", k, c + n * 0.75, a)
    W.put("bucket", at(22.8) + [0.6, 0, 0.3], 0.0, tint=CORAL); W.put("bench_stone", (E[0] + 2.4, Y + 0.02, E[2] + 1.2), -2.0); W.spot("fyrlykta-bank", "sit", (E[0] + 2.4, Y + 0.47, E[2] + 1.2), 1.1); W.spot("fyrlykta-foto", "photo", (E[0] + 2.6, Y, E[2] - 1.6), 2.0, "The harbour, all of it.")
    WALK["piren"] = [at(s) for s in np.arange(0, L[-1] + 1, 6.0)] + [np.array([E[0] + 2.5, Y, E[2] - 1.8]), np.array([E[0] + 2.7, Y, E[2] + 0.6])]


def boat_shed():
    """Built over its slip, so that what is mended is also launched."""
    h = Hand(17); y = 1.72; f = W.on(-122.5, 0, -31.0); w, dz = 9.0, 12.0; H = 2.9; ho = {"front": [(-2.6, 2.6, 0, 2.75)], "back": [(1.6, 2.7, 0, 2.15), (-2.9, -1.7, 1.0, 1.9)], "right": [(-3.6, -2.4, 1.0, 1.9), (0.4, 1.6, 1.0, 1.9)], "left": [(-4.2, -3.0, 1.0, 1.9), (-0.6, 0.6, 1.0, 1.9), (2.8, 4.0, 1.0, 1.9)]}
    S = cabin(f, h, w, dz, y, H, "planks", lin("#c2654c"), WHITE, ho, 2.3, side=0.6, end=0.55, foot=1.2, rtint=lin("#e8ded0")); [glazed(S[k], h, [(a, b, y + lo, y + hi) for a, b, lo, hi in ho[k] if lo > 0.5], glow=0.45) for k in ("back", "right", "left")]
    # its bones, seen from within
    fr = []
    for z in (-5.7, -2.85, 0.0, 2.85, 5.7):
        fr += [beam((sx * 4.28, y, z), (sx * 4.28, y + H, z), 0.16, 0.16, h.tone(WOOD2, 0.06)) for sx in (-1, 1)] + [beam((-4.3, y + H - 0.1, z), (4.3, y + H - 0.1, z), 0.15, 0.22, h.tone(WOOD2, 0.06)), beam((0, y + H, z), (0, y + H + 2.1, z), 0.14, 0.14, h.tone(WOOD2, 0.06))]; f.block(-4.3, 4.3, y + H - 0.21, y + H + 0.01, z - 0.075, z + 0.075)
    f.add(fr, "timber")
    # a loft at the back of it, with what is kept
    f.add(boards(h, -4.3, 4.3, -5.8, -2.9, y + H + 0.05, "z", 0.24), "timber", along=(0, 0, 1)); f.block(-4.3, 4.3, y + H - 0.15, y + H + 0.05, -5.8, -2.8); ladder(f.on(0.85, 0, -2.78), h, y, y + H + 0.05, over=0.8); f.put("sacks", (-2.0, y + H + 0.05, -4.9), 0.3); f.put("crate_big", (1.2, y + H + 0.05, -4.7), 0.2); f.put("lifebuoy", (0, y + H + 1.2, -5.85), 0.0)
    # the slip: two rails on sleepers, down into the water
    L = 30.0; drop = 3.0; q = W.on(-122.5, 0, -25.6); yy = lambda z: y - 0.05 - drop * z / L; q.add(sideways([(-0.6, yy(-0.6) - 1.4), (-0.6, yy(-0.6)), (L, yy(L)), (L, yy(L) - 1.2)], -2.3, 2.3), "concrete", lin("#e7dfd0"), off=0, solid=True, longest=4.5); q.add([stick((-1.75, yy(z) + 0.04, z), (1.75, yy(z) + 0.04, z), 0.22, 0.12, h.tone(WOODOLD, 0.08)) for z in np.arange(0.6, L, 1.15)], "timber", longest=4.0)
    q.add([stick((s * 1.1, yy(-6) + 0.15, -6), (s * 1.1, yy(L) + 0.15, L), 0.075, 0.12, RUST * 1.1) for s in (-1, 1)], "metal", along=(0, 0, 1), longest=6.0); f.add(slab(-1.6, 1.6, y - 0.02, y + 0.02, -5, 5.9), "concrete", lin("#e7dfd0"), off=0)
    # the cradle and the boat in it: eleven years, but it is getting there
    c = W.on(-122.5, 0, -27.6); b = c.on(0, y + 1.05, 0.0, 0.0); edge, _ = hull(b, h, 7.0, 2.2, 0.55, 0.95, 1.5, 1.05, 0.62, lin("#e8dcc2"), lin("#7e9c8c"), WOODNEW, transom=0.3, k=15, inner=WOOD, hard=False)
    b.hard(slab(-0.95, 0.95, -0.6, 0.55, -3.0, 2.6), "wood"); b.block(-1.05, 1.05, 0.5, 0.95, -3.4, -3.2)
    c.add([beam((-1.25, y + 0.35, z), (1.25, y + 0.35, z), 0.2, 0.22, h.tone(WOOD2, 0.05)) for z in (-2.0, 1.4)] + [beam((s * 1.1, y + 0.2, -2.6), (s * 1.1, y + 0.2, 2.1), 0.14, 0.16, h.tone(WOOD2, 0.05)) for s in (-1, 1)] + [beam((s * 1.2, y + 0.4, z), (s * (edge(z) + 0.02), y + 1.4, z), 0.1, 0.1, h.tone(WOOD2, 0.05)) for s in (-1, 1) for z in (-2.0, 1.4)], "timber"); c.add([lathe([(0, -0.05), (0.17, -0.05), (0.17, 0.05), (0, 0.05)], 12, RUST).xf(RZ(math.pi / 2), (s * 1.1, y + 0.18, z)) for s in (-1, 1) for z in (-2.2, 1.7)], "metal"); c.block(-1.2, 1.2, y, y + 0.5, -2.6, 2.1)
    # what is on the walls and along them
    f.add([slab(-4.25, -3.55, y + 0.86, y + 0.94, -2.4, 2.4, WOOD2, 0.012)] + [beam((-3.65, y, z), (-3.65, y + 0.86, z), 0.1, 0.1, h.tone(WOOD2, 0.05)) for z in (-2.2, 0, 2.2)], "timber", along=(0, 0, 1)); f.block(-4.3, -3.55, y + 0.8, y + 0.94, -2.4, 2.4)
    for n, x, yy_, z, a in (("tool_box", -3.9, 0.95, -1.4, 1.6), ("paint_tins", -3.9, 0.95, 0.9, 1.5), ("bottles", -3.95, 0.95, 1.7, 0.4), ("crate_stack", 3.7, 0, 2.0, -1.5), ("oars", 4.3, 0, -0.9, -math.pi / 2), ("oars", 4.3, 0, 0.0, -math.pi / 2), ("barrel", 3.8, 0, 4.6, 0), ("rope_coil", 3.6, 0, 3.4, 0.4), ("shaping_stand", 2.9, 0, -4.4, 0.1), ("stool", -3.0, 0, 0.3, 0.3), ("net_heap", -3.2, 0, -4.6, 0.2), ("anchor", 4.28, 0, -1.9, -math.pi / 2), ("bucket", -2.9, 0, 1.6, 0), ("lamp_hang", 0, H - 0.2, -2.0, 0), ("lamp_hang", 0, H - 0.2, 3.0, 0)):
        f.put(n, (x, y + yy_ + 0.01, z), a, tint=OCHRE if n in ("crate_stack",) else None)
    f.lamp((0, y + H - 1.15, -2.0), power=1.6); f.lamp((0, y + H - 1.15, 3.0), power=1.6); f.spot("bathus-bygg", "work", (1.75, y, 2.4), -math.pi / 2, "eleven years, but it is getting there"); f.spot("bathus-bank", "work", (-3.1, y, -0.6), -math.pi / 2); f.spot("bathus-kaffe", "sit", (-3.0, y + 0.45, 0.3), 1.2)
    f.add([paddle(h, 1.8, CORAL).xf(RY(math.pi / 2) @ RX(-math.pi / 2 + 0.2), (4.2, y + 1.0, 1.9))], "painted")
    # doors folded back, a lean-to against the evening side, a way up that is a pile of boxes
    for s in (-1, 1):
        q = f.on(s * 2.62, y, dz / 2 + 0.03, 0 if s > 0 else math.pi); g = [slab(0, 1.75, 0.02, 2.72, 0.02, 0.08)] if s > 0 else [slab(0, 1.75, 0.02, 2.72, -0.08, -0.02)]; q.add(g, "painted", SEA, along=(0, 1, 0), off=0, solid=True); q.add([beam((0.05, yy_, 0.1 * s), (1.7, yy_, 0.1 * s), 0.03, 0.14, WHITE, up=(0, 1, 0)) for yy_ in (0.3, 1.35, 2.45)] + [beam((0.1, 0.35, 0.1 * s), (1.65, 1.3, 0.1 * s), 0.03, 0.12, WHITE), beam((0.1, 1.4, 0.1 * s), (1.65, 2.4, 0.1 * s), 0.03, 0.12, WHITE)], "painted")
    s = W.on(-116.55, 0, -32.0); g = ground(-116.5, -32) - 0.4; s.add([beam((1.15, g, z), (1.15, y + 1.65, z), 0.14, 0.14, h.tone(WOOD2, 0.05)) for z in (-3.6, -0.2, 3.2)] + [beam((1.15, y + 1.62, -3.9), (1.15, y + 1.62, 3.5), 0.12, 0.16, h.tone(WOOD2, 0.05))], "timber"); [s.block(1.08, 1.22, g, y + 1.6, z - 0.07, z + 0.07) for z in (-3.6, -0.2, 3.2)]; tin_side(s, h, (1.6, y + 1.62, 3.9), (1.6, y + 1.62, -4.2), (-1.45, y + 2.45, -4.2), (-1.45, y + 2.45, 3.9), None, rust=0.5)
    s.put("boat_row_up", (0.0, ground(-116.5, -34) + 0.1, -1.8), 0.05, tint=MINT); s.put("crate_big", (0.2, ground(-116.3, -28) - 0.02, 4.9), 0.1); s.put("crate_stack", (-0.9, ground(-117.4, -28.6) - 0.02, 4.2), 0.3, tint=BLUE); s.put("barrel", (0.9, ground(-115.6, -30) - 0.02, 2.4), 0.0)
    W.put("dinghy_trolley", (-112.0, ground(-112, -29) + 0.0, -29.0), 0.5, tint=CORAL); W.put("boat_row_up", (-108.9, ground(-108.9, -26.5), -26.5), 0.35, tint=BLUE); W.put("winch", (-122.5, y + 0.02, -36.2), 0.0)


def bathers():
    """Four striped huts, as people have them who take bathing seriously, a shower, racks."""
    h = Hand(18)
    for i, (x, z, a, c, ro) in enumerate(((-86.6, -39.6, 0.06, BLUE, lin("#d98f7a")), (-84.3, -40.1, -0.03, MUSTARD, lin("#8fa9a0")), (-82.0, -39.9, 0.05, ROSE, lin("#7f98ab")), (-79.7, -40.3, -0.05, MINT, lin("#cfae7a")))):
        g = min(ground(x + sx, z + sz) for sx in (-0.8, 0.8) for sz in (-0.9, 0.9)); y = max(ground(x + sx, z + sz) for sx in (-0.8, 0.8) for sz in (-0.9, 0.9)) + 0.22; f = W.on(x, y, z, a); op = i == 2
        f.add([beam((sx * 0.75, g - y - 0.5, sz * 0.75), (sx * 0.75, 0, sz * 0.75), 0.14, 0.14, h.tone(WOOD2, 0.05)) for sx in (-1, 1) for sz in (-1, 1)], "timber"); S = cabin(f, h, 1.75, 1.75, 0.0, 2.1, "painted", c, WHITE, {"front": [(-0.36, 0.36, 0.0, 1.9)]}, 0.62, side=0.24, end=0.22, thick=0.07, rtint=ro, foot=0.1)
        for k in ("front", "right", "left", "back"):   # stripes
            S[k].add([slab(u - 0.09, u + 0.09, 0.02, 2.08, 0.0, 0.012) for u in np.arange(-0.7, 0.75, 0.35) if k != "front" or abs(u) > 0.45], "painted", WHITE, along=(0, 1, 0), off=0)
        S["front"].put("door_leaf", (-0.34, 0.02, 0.0), -1.7 if op else 0.0, 0.88, WHITE); f.add(slab(-0.5, 0.5, -0.16, -0.1, 0.9, 1.35, WOOD, 0.01), "timber", along=(1, 0, 0)); f.block(-0.5, 0.5, -0.4, -0.1, 0.9, 1.35)
    W.put("shower", (-88.0, ground(-88, -42.6), -42.6), 0.3); W.put("deck_chair_sea", (-85.6, ground(-85.6, -35.6), -35.6), 0.2); W.put("deck_chair", (-84.1, ground(-84.1, -35.9), -35.9), -0.15); W.put("towel_sun", (-82.0, ground(-82, -34.6) + 0.02, -34.6), 0.4); W.put("volley_net", (-103.5, ground(-103.5, -31), -31.0), 0.25); W.spot("badhytt-stol", "sit", (-85.6, ground(-85.6, -35.6) + 0.35, -35.6), 0.2); W.spot("badhytt-handduk", "lie", (-82.0, ground(-82, -34.6), -34.6), 0.4)
    for s, a in ((-1, 0), (1, math.pi)):
        W.spot(f"volley-{s}", "play", (-103.5 + s * 0.6, ground(-103.5, -31 + s * 2.5), -31.0 + s * 2.6), a if s < 0 else a)
    # boards
    for i, (x, z, a, n) in enumerate(((-85.4, -26.5, 0.15, "kajen"), (-137.2, -23.0, 0.2, "piren"))):
        g = ground(x, z); r = W.on(x, g, z, a); r.put("board_rack_6", (0, 0, 0), 0.0)
        for k, u in enumerate((-1.5, -0.9, -0.3, 0.3, 0.9, 1.5)):
            r.spot(f"rack-{n}-{k}", "rack", (u, 0.05, 0.24), 0.0)


# ======================================================================
# Byn
# ======================================================================
BY = 2.1       # the boardwalk
HUTS = {}


def hut(id, seed, x, z, yaw, w=4.6, dz=4.4, floor=2.3, high=2.15, pitch=0.7, roof="thatch", wall_=("planks", None), trim=WOOD3, porch=1.7, across=False, door=0.0, open_=True, windows=(), sidewin=((-0.5, 0.5, 0.85, 1.65),), rtint=None, water=True, canes=False, ladderside=1, brail=True, right=None, shut=TEAL, tooth=0.34, moss=0.25, lampy=True, back=None, gap=None, bare=0):
    """A house on stilts. Its own zero is the middle of its floor, its front, with the porch, looks along yaw. What he runs on: the floor, the rail, two clean slopes of roof. back: where in its back wall there is a door, m along x, over the ladder out of the sea: a ladder that ends at a shut wall leads nowhere, and so one goes in there and out on the porch."""
    h = Hand(seed); f = W.on(x, floor, z, yaw); HUTS[id] = f; f.w, f.dz, f.high, f.pitch, f.porch, f.across, f.floor = w, dz, high, pitch, porch, across, floor
    zf = dz / 2 + porch
    for a in (-w / 2 + 0.2, w / 2 - 0.2) if w < 5.6 else (-w / 2 + 0.2, 0.0, w / 2 - 0.2):
        for b in (-dz / 2 + 0.2, dz / 2 - 0.1, zf - 0.18):
            q = f.p((a, 0, b)); pile(h, float(q[0]), float(q[2]), floor - 0.36, h.u(0.12, 0.155), 0.09)
    for b in (-dz / 2 + 0.2, dz / 2 - 0.1, zf - 0.18):
        f.add(pole((-w / 2 - 0.25, -0.31, b), (w / 2 + 0.25, -0.31, b), 0.095, h.tone(LOG, 0.06), segs=1, sides=8, seed=h.next()), "bark")
    s = w / 2 - 0.2; bay = (dz / 2 - 0.1, zf - 0.18) if porch else (-dz / 2 + 0.2, dz / 2 - 0.1); f.add([pole((-s, -floor + 0.5, bay[1]), (0, -0.4, bay[1]), 0.05, wood(h), segs=1, sides=6), pole((s, -floor + 0.5, bay[1]), (0, -0.4, bay[1]), 0.05, wood(h), segs=1, sides=6), pole((-s, -floor + 0.4, -dz / 2 + 0.2), (-s, -0.4, dz / 2 - 0.1), 0.05, wood(h), segs=1, sides=6), pole((s, -0.4, -dz / 2 + 0.2), (s, -floor + 0.4, dz / 2 - 0.1), 0.05, wood(h), segs=1, sides=6)], "timber")
    deck(f, h, -w / 2, w / 2, -dz / 2, zf, 0.0, "z", 0.21, joists=1.4, low=0.14, solid=0.24)
    layer, tint = wall_; hs = [(door - 0.48, door + 0.48, 0.0, 2.0)] + [tuple(q) for q in windows]; ho = {"front": hs, "right": list(sidewin if right is None else right), "left": list(sidewin)}
    late = Hand(seed + 500)
    if back is not None:   # the back wall looks the other way
        ho["back"] = [(-back - 0.5, -back + 0.5, 0.0, 2.0)]
    S = cabin(f, h, w, dz, 0.0, high, layer, np.ones(3) if tint is None else tint, trim, ho, pitch * (dz if across else w) / 2, across=across, roof=None, thick=0.11, corner=None if layer == "painted" else WOOD2, floor=False, spare=late)
    if canes:   # split canes on the outside of the wall
        for k, q in S.items():
            L = (w if k in ("front", "back") else dz) / 2 - 0.06; q.add(bamboo_wall(h, (-L, 0.02), (L, 0.02), 0.0, high, [(a + L, b + L, lo, hi) for a, b, lo, hi in ho.get(k, ())], step=0.2, r=0.105, col=(np.array([0.95, 1.0, 0.8]), np.array([0.8, 0.9, 0.75]), np.array([1.0, 1.0, 1.0]))), "timber", along=(0, 1, 0))
    if across:
        gable_roof(f.on(0, 0, 0, math.pi / 2), h, dz, w, high, high + pitch * dz / 2, 0.75, 0.5, roof, rtint, trim, tooth=tooth, moss=moss, seed=seed)
    else:   # the roof comes out over the porch, and rests on two posts there
        gable_roof(f.on(0, 0, porch * 0.42), h, w, dz + porch * 0.84, high, high + pitch * w / 2, 0.5, 0.35, roof, rtint, trim, tooth=tooth, moss=moss, seed=seed, tilt=0.12 if roof == "thatch" else 0.0)
        zp = dz / 2 + porch * 0.84
        if porch:
            f.add([pole((a, -0.1, zp), (a, high - 0.02, zp), 0.07, h.tone(LOG, 0.05), segs=2, sides=7, wob=0.02, seed=h.next()) for a in (-w / 2 + 0.1, w / 2 - 0.1)] + [pole((-w / 2 - 0.35, high + 0.02, zp), (w / 2 + 0.35, high + 0.02, zp), 0.065, h.tone(LOG, 0.05), segs=1, sides=7), pole((0, high, zp), (0, high + pitch * w / 2 - 0.05, zp), 0.05, h.tone(LOG, 0.05), segs=1, sides=6)], "bark")
            [f.block(a - 0.07, a + 0.07, 0, high, zp - 0.07, zp + 0.07) for a in (-w / 2 + 0.1, w / 2 - 0.1)]
    for k in ("front", "right", "left"):   # shutters: a board held out with a stick
        for a, b, lo, hi in ho[k]:
            if lo > 0.3:
                m = max(2, int(round((b - a) / 0.26))); W_ = (b - a) / m; g = [board((a + (i + 0.5) * W_, hi, 0.05), (a + (i + 0.5) * W_, hi - 0.42, 0.55), W_ - 0.012, 0.025, h.tone(shut, 0.06)) for i in range(m)]; S[k].add(g, "painted"); S[k].add(pole(((a + b) / 2 + 0.1, lo + 0.03, 0.04), ((a + b) / 2 + 0.1, hi - 0.4, 0.5), 0.015, wood(h), segs=1, sides=5), "timber")
    if open_:
        S["front"].put("door_leaf", (door - 0.46, 0.02, 0.02), -2.1 + h.g(0.2), 0.95, shut); f.lamp((0.2, 1.7, -0.2), power=0.8); f.put("lamp_hang", (0.2, high + 0.42, -0.2), 0.0, 0.9, shut)
    else:
        S["front"].put("door_leaf", (door - 0.46, 0.02, -0.03), 0.0, 0.95, shut)
    if back is not None:   # its leaf folded back on the outside of the wall, to where there is more of it, and something to hold on to on the other side
        s = -1 if back <= 0 else 1; S["back"].put("door_leaf", (-back + s * 0.46, 0.02, 0.03), (-0.28 if s > 0 else 0.28 - math.pi) + late.g(0.05), 0.95, shut)
        x = -back - s * 0.57; S["back"].add([pole((x, 0.3, 0.075), (x, 1.0, 0.075), 0.014, IRON * 1.6, segs=1, sides=6)] + [pole((x, v, 0.0), (x, v, 0.08), 0.012, IRON * 1.6, segs=1, sides=6) for v in (0.33, 0.97)], "metal")
    if porch and brail:
        e = zf - 0.07; g = (ladderside * (w / 2 - 0.75) - 0.42, ladderside * (w / 2 - 0.75) + 0.42) if gap is None else gap
        f.gap = (g[0] + g[1]) / 2; f.zf = zf; a, b = [(-w / 2 + 0.07, dz / 2 + 0.05), (-w / 2 + 0.07, e), (g[0], e)], [(g[1], e), (w / 2 - 0.07, e), (w / 2 - 0.07, dz / 2 + 0.05)]
        rail(f, h, a[1:] if bare < 0 else a, 0.0, 0.95, 1.6, WOOD2, kind="rope"); rail(f, h, b[:2] if bare > 0 else b, 0.0, 0.95, 1.6, WOOD2, kind="rope")
    if water:   # every house has its way up out of the sea, one at the back too: nobody has to swim far
        ladder(f.on(-ladderside * (w / 2 - 0.9) if back is None else back, 0, -dz / 2 - 0.02, math.pi), h, -floor - 1.2, 0.0, over=0.0, stand=0.08)
    if lampy:
        a = -ladderside * (w / 2 - 0.9); f.put("lantern_hang", (a, high + 0.0, dz / 2 + porch * 0.7), 0.0); f.lamp((a, high - 0.45, dz / 2 + porch * 0.7), power=1.0)
    return f, S, h


def walkway(h, pts, wide=2.0, posts=5.0, rails=None):
    """The boardwalk: boards across, from point to point (x, y, z); where it turns, a deck like a slice of cake."""
    P = [np.asarray(q, float) for q in pts]
    for i, (a, b) in enumerate(zip(P, P[1:])):
        L = float(np.hypot(b[0] - a[0], b[2] - a[2])); yaw = math.atan2(b[0] - a[0], b[2] - a[2]); f = W.on(a[0], 0, a[2], yaw); rise = b[1] - a[1]
        if abs(rise) < 0.05:
            deck(f, h, -wide / 2, wide / 2, 0.0, L, a[1], "x", 0.2, joists=1.6)
        else:   # a slope with cleats
            n = int(L / 0.2); f.add([plank((-wide / 2 - h.u(0, 0.03), a[1] + rise * (k + 0.5) / n - 0.025, (k + 0.5) * L / n), (wide / 2 + h.u(0, 0.03), a[1] + rise * (k + 0.5) / n - 0.025, (k + 0.5) * L / n), L / n - 0.012, 0.05, wood(h)) for k in range(n)], "timber", along=(1, 0, 0)); f.hard(sideways([(0, a[1] - 0.25), (0, a[1]), (L, b[1]), (L, b[1] - 0.25)], -wide / 2, wide / 2), "wood"); f.add([beam((s * (wide / 2 - 0.12), a[1] - 0.14, 0), (s * (wide / 2 - 0.12), b[1] - 0.14, L), 0.09, 0.17, h.tone(WOODOLD, 0.05)) for s in (-1, 1)], "timber")
        m = max(1, int(round(L / posts)))
        for k in range(m):
            zz = (k + 0.5) * L / m; y = a[1] + rise * zz / L
            for s in (-1, 1):
                q = f.p((s * (wide / 2 - 0.16), 0, zz)); tall = h.u() < 0.3 and not rails; pile(h, float(q[0]), float(q[2]), y + h.u(0.85, 1.15) if tall else y - 0.24, 0.11 if not tall else 0.105, 0.05)
            f.add(pole((-wide / 2 - 0.1, y - 0.3, zz + 0.13), (wide / 2 + 0.1, y - 0.3, zz + 0.13), 0.075, h.tone(LOG, 0.05), segs=1, sides=7), "bark")
    for i in range(1, len(P) - 1):   # the corners
        a, b, c = P[i - 1], P[i], P[i + 1]; u, v = unit((b - a) * [1, 0, 1]), unit((c - b) * [1, 0, 1]); n1, n2 = np.array([u[2], 0, -u[0]]), np.array([v[2], 0, -v[0]]); turn = u[0] * v[2] - u[2] * v[0]
        if abs(turn) < 0.03:
            continue
        s = 1 if turn > 0 else -1; k1, k2 = b + n1 * s * wide / 2, b + n2 * s * wide / 2; ring = [(b[0] - n1[0] * s * wide * 0.4, b[2] - n1[2] * s * wide * 0.4), (k1[0], k1[2]), (k2[0], k2[2])]; g = prism(ring, b[1] - 0.05, b[1] - 0.003); W.add(g, "planks", WOOD, along=v, off=0); W.hard(prism(ring, b[1] - 0.25, b[1]), "wood")


def gang(h, f, ways, wide=1.15):
    """From a house's porch to the nearest boardwalk."""
    a = f.p((f.gap, 0, f.zf - 0.02)); best = None
    for way in ways:
        for p, q in zip(way, way[1:]):
            p, q = np.asarray(p, float), np.asarray(q, float); v = (q - p)[[0, 2]]; t = float(np.clip(((a - p)[[0, 2]] @ v) / (v @ v), 0, 1)); c = p + (q - p) * t; k = np.linalg.norm((c - a)[[0, 2]])
            if best is None or k < best[0]:
                best = (k, c)
    c = best[1]; e = (c - a) * [1, 0, 1]; c = c - unit(e) * 0.45; walkway(h, [a, (c[0], c[1] + 0.004, c[2])], wide, 2.6); return a, c


def rope_bridge(h, a, b, wide=1.2, dip=0.4):
    """Boards on two ropes: it hangs, and one runs down before one runs up."""
    a, b = np.asarray(a, float), np.asarray(b, float); L = math.hypot(b[0] - a[0], b[2] - a[2]); f = W.on(a[0], 0, a[2], math.atan2(b[0] - a[0], b[2] - a[2])); y = lambda z: a[1] + (b[1] - a[1]) * z / L - dip * 4 * (z / L) * (1 - z / L); n = int(L / 0.23)
    f.add([board((-wide / 2 - h.u(0, 0.05), y((i + 0.5) * L / n) - 0.022, (i + 0.5) * L / n), (wide / 2 + h.u(0, 0.05), y((i + 0.5) * L / n) - 0.022 + h.g(0.008), (i + 0.5) * L / n), L / n - 0.035, 0.04, wood(h)) for i in range(n) if i not in (9, 22)], "timber", along=(1, 0, 0)); m = 6; zz = np.linspace(0, L, m + 1)
    for p, q in zip(zz, zz[1:]):
        f.hard(sideways([(p, y(p) - 0.16), (p, y(p)), (q, y(q)), (q, y(q) - 0.16)], -wide / 2, wide / 2), "wood")
    t = np.linspace(0, L, 12)
    for s in (-1, 1):
        f.add([rope(np.stack([t * 0 + s * wide * 0.46, [y(q) - 0.06 for q in t], t], 1), 0.025, ROPE, 6), rope(np.stack([t * 0 + s * (wide / 2 + 0.06), [y(q) + 0.98 - 0.12 * math.sin(math.pi * q / L) for q in t], t], 1), 0.024, ROPE, 6)] + [rope([(s * wide * 0.47, y(q) - 0.05, q), (s * (wide / 2 + 0.06), y(q) + 0.98 - 0.12 * math.sin(math.pi * q / L), q)], 0.012, ROPE, 4) for q in np.linspace(0.4, L - 0.4, 11)], "rope"); [f.fence((s * (wide / 2 + 0.05), p), (s * (wide / 2 + 0.05), q), 0.06, y((p + q) / 2) - 0.1, y((p + q) / 2) + 0.95, "cloth") for p, q in zip(zz, zz[1:])]
        for q in (0.0, L):
            w = f.p((s * (wide / 2 + 0.07), 0, q)); pile(h, float(w[0]), float(w[2]), y(q) + 1.15, 0.1, 0.03)
    return f


def trampoline(h, x, z, y, half=1.35, yaw=0.0):
    """A herring net on four posts, laced tight. It was for drying on."""
    f = W.on(x, 0, z, yaw)
    for sx in (-1, 1):
        for sz in (-1, 1):
            w = f.p((sx * (half + 0.14), 0, sz * (half + 0.14))); pile(h, float(w[0]), float(w[2]), y + 0.12, 0.12, 0.03)
    c = [(-half - 0.1, y, -half - 0.1), (half + 0.1, y, -half - 0.1), (half + 0.1, y, half + 0.1), (-half - 0.1, y, half + 0.1)]; f.add([pole(p, q, 0.055, h.tone(LOG, 0.05), segs=1, sides=7) for p, q in zip(c, c[1:] + c[:1])], "bark"); bow = lambda a, b: y - 0.16 * (1 - (a / half) ** 2) * (1 - (b / half) ** 2); t = np.linspace(-half, half, 9); f.add([rope([(a, bow(a, b), b) for b in t[::2]], 0.014, NET, 4) for a in np.linspace(-half, half, 13)] + [rope([(a, bow(a, b), b) for a in t[::2]], 0.014, NET, 4) for b in np.linspace(-half, half, 13)] + [rope([(-half, y, -half), (half, y, -half), (half, y, half), (-half, y, half), (-half, y, -half)], 0.022, CORAL, 5)], "rope"); f.hard(slab(-half - 0.1, half + 0.1, y - 0.12, y - 0.02, -half - 0.1, half + 0.1), "cloth", BOUNCE)


def fish_line(f, h, a, b, n, y=None):
    """Split fish on a pole."""
    a, b = np.asarray(a, float), np.asarray(b, float); out = []
    for i in range(n):
        p = a + (b - a) * (i + 0.5) / n; L = h.u(0.3, 0.46); w = L * 0.17; c = h.tone(lin("#d9cdb4"), 0.1); P = np.array([[(p[0], p[1] - 0.02, p[2] - w * 0.3), (p[0] + 0.02, p[1] - 0.02, p[2]), (p[0], p[1] - 0.02, p[2] + w * 0.3)], [(p[0], p[1] - L * 0.3, p[2] - w), (p[0] + 0.03, p[1] - L * 0.3, p[2]), (p[0], p[1] - L * 0.3, p[2] + w)], [(p[0], p[1] - L * 0.75, p[2] - w * 0.8), (p[0] + 0.025, p[1] - L * 0.75, p[2]), (p[0], p[1] - L * 0.75, p[2] + w * 0.8)], [(p[0], p[1] - L, p[2] - w * 0.2), (p[0], p[1] - L, p[2]), (p[0], p[1] - L, p[2] + w * 0.2)]]); out.append(sheet(P, c))
    f.add(out, "cloth", both=True, sway=0.15)


def canoe(f, h, L=5.6, B=0.78, paint=CORAL, inner=WOODNEW, float_=True, hard=False):
    """An outrigger, its keel at y = 0."""
    n = len(PILES); edge, _ = hull(f.on(0, 0.12, 0), h, L, B, 0.16, 0.46, 0.92, 0.86, 0.12, paint, h.tone(paint * 0.6, 0.05), WHITE, transom=0.12, full=0.5, rake=0.35, k=13, inner=inner, hard=False); del PILES[n:]
    f.add([board((-edge(z) - 0.04, 0.5, z), (edge(z) + 0.04, 0.5, z), 0.2, 0.03, wood(h)) for z in (-1.4, 0.1, 1.3)], "timber")
    if float_:
        s = np.linspace(-1, 1, 7); f.add(sweep(np.stack([s * 0 - 1.55, 0.02 + 0.22 * np.abs(s) ** 3, s * 1.8], 1), tube_profile(0.1, 7), WHITE, scale=1 - 0.8 * np.abs(s) ** 4), "painted"); f.add([sweep([(0.42, 0.6, z), (-0.4, 0.72, z), (-1.1, 0.66, z), (-1.5, 0.3, z), (-1.55, 0.08, z)], tube_profile(0.032, 6), h.tone(LOG, 0.05)) for z in (-1.0, 0.95)], "bark")
    f.add(paddle(h, 1.6, SEA).xf(RY(0.1), (0.05, 0.56, -0.5)), "painted")
    if hard:
        f.block(-B / 2, B / 2, 0, 0.55, -L * 0.36, L * 0.36)


def stilt(h, x, z, top, r=0.25, nest=False):
    """A post one can stand on; with a crosspiece now and then, so that it looks as if somebody had meant it for nets."""
    pile(h, x, z, top, r, 0.02); W.add([lash((x, top - 0.28, z), (0, 1, 0), r * 0.98, h, 0.16, np.ones(3))], "rope")


def village():
    h = Hand(31)
    # The way out from the beach, the square, the ring round the water in the middle
    g = ground(466.6, -137.5); stem = [(466.6, g + 0.08, -137.5), (467.2, 1.5, -131.0), (468.0, BY, -125.0), (469.0, BY, -115.0), (470.0, BY, -104.0)]; walkway(h, stem, 2.4); T = W.on(474, BY, -98.0)
    for a, b in ((-9, -3), (-3, 3), (3, 9)):
        deck(T, h, a, b, -6.0, 6.0, 0.0, "z" if a == -3 else "x", 0.21, joists=1.5)
    for x in (-8.7, -3, 3, 8.7):
        for z in (-5.7, 0, 5.7):
            q = T.p((x, 0, z)); pile(h, float(q[0]), float(q[2]), BY - 0.24, 0.14)
    ring_w = [(464.9, BY, -94.6), (460.6, BY, -86.0), (458.4, BY, -76.4), (458.0, BY, -71.6)]; walkway(h, ring_w); ring_s = [(458.6, BY, -57.6), (463.6, BY, -53.2), (471.6, BY, -50.4), (481.4, BY, -50.2)]; walkway(h, ring_s); ring_e = [(492.0, BY, -63.4), (492.6, BY, -72.0), (491.0, BY, -82.0), (487.6, BY, -90.6), (483.1, BY, -94.6)]; walkway(h, ring_e)
    # the high bridge: boats go under it, and boards
    b = W.on(458.0, 0, -71.6, 0.02); hi = 3.55; L = 14.0
    s1 = b.on(0, 0, 3.0, math.pi); far = stairs(s1, h, 1.8, hi, BY); s2 = b.on(0, 0, L - 3.0); stairs(s2, h, 1.8, hi, BY); n = 40; crown = lambda z: hi + 0.28 * math.sin(math.pi * (z - 3.0) / (L - 6.0)); zz = np.linspace(3.0, L - 3.0, n + 1)
    b.add([board((-0.95, crown((p + q) / 2) - 0.025, (p + q) / 2), (0.95, crown((p + q) / 2) - 0.025, (p + q) / 2), (q - p) - 0.012, 0.05, wood(h)) for p, q in zip(zz, zz[1:])], "timber", along=(1, 0, 0))
    for p, q in zip(np.linspace(3, L - 3, 6), np.linspace(3, L - 3, 6)[1:]):
        b.hard(sideways([(p, crown(p) - 0.2), (p, crown(p)), (q, crown(q)), (q, crown(q) - 0.2)], -0.95, 0.95), "wood")
    for sx in (-1, 1):
        t = np.linspace(3.0, L - 3.0, 9); b.add([sweep(np.stack([t * 0 + sx * 0.88, [crown(q) - 0.16 for q in t], t], 1), box_profile(0.1, 0.2, 0.015), h.tone(WOOD2, 0.05)), sweep(np.stack([t * 0 + sx * 0.93, [crown(q) + 0.92 for q in t], t], 1), box_profile(0.1, 0.05, 0.012), CORAL)] + [beam((sx * 0.93, crown(q) - 0.2, q), (sx * 0.93, crown(q) + 0.92, q), 0.07, 0.07, CORAL) for q in t], "painted" if sx else "timber"); [b.fence((sx * 0.93, p), (sx * 0.93, q), 0.09, hi, hi + 1.05) for p, q in zip(t[::2], t[2::2])]
        for q in (3.1, L - 3.1):
            w = b.p((sx * 0.86, 0, q)); pile(h, float(w[0]), float(w[2]), hi - 0.2, 0.14)
    deck(b, h, -1.0, 1.0, -0.2, 0.7, BY, "x", 0.2, joists=1.4); deck(b, h, -1.0, 1.0, L - 0.7, L + 0.3, BY, "x", 0.2, joists=1.4)
    # The meeting house: a roof like a boat turned over, open below it on three sides
    M = W.on(474, 2.55, -85.6); mh = Hand(32); deck(M, mh, -7.4, 7.4, -5.4, 5.6, 0.0, "x", 0.22, joists=1.7)
    for x in (-7.0, -2.4, 2.4, 7.0):
        for z in (-5.0, 0.0, 5.2):
            q = M.p((x, 0, z)); pile(mh, float(q[0]), float(q[2]), 2.31, 0.16)
    stairs(M.on(0, 0, -5.4, math.pi), mh, 5.0, 0.0, BY - 2.55); st = M.on(-4.6, 0, 5.6); far = stairs(st, mh, 1.8, 0.0, 1.2 - 2.55); deck(M, mh, -6.4, -2.8, 5.6 + far, 5.6 + far + 2.2, 1.2 - 2.55, "x", 0.2); [pile(mh, *(M.p((x, 0, 5.6 + far + zz))[[0, 2]]), 1.0, 0.12) for x in (-6.2, -3.0) for zz in (0.2, 2.0)]; ladder(M.on(-2.78, 0, 5.6 + far + 1.1, math.pi / 2), mh, -2.55 - 1.4, 1.2 - 2.55, over=0.0)
    half, ev, rg = 5.4, 2.35, 6.15
    lift = lambda x: 1.15 * abs(x / 8.8) ** 2.3   # its ends go up

    def side(sd):
        def S_(u, v):
            u = np.asarray(u, float); v = np.asarray(v, float); w = (2 * u - 1) * -sd; f_ = 1 - v; x = w * (7.9 + 0.9 * v); y = ev + (rg - ev) * v + 1.15 * np.abs(w) ** 2.3 * (0.35 + 0.65 * v) - 0.12 * np.sin(np.pi * np.clip(v, 0, 1)); return np.stack([x, y, sd * half * f_], -1)
        return S_
    for sd in (-1, 1):
        S_ = side(sd); M.add(thatch(mh, S_, 8, 0.36, 0.15, 0.42, 40 + sd, 0.35, under=False), "thatch", along=unit(np.array([0, rg - ev, -sd * half])), both=True, small=False)
        U = np.linspace(0, 1, 7)
        for a, b_ in zip(U, U[1:]):
            q = [S_(np.array(k), np.array(v)) for k, v in ((a, 0.0), (b_, 0.0), (b_, 1.0), (a, 1.0))]; nrm = np.cross(q[1] - q[0], q[3] - q[0]); q = q if nrm[1] > 0 else [q[1], q[0], q[3], q[2]]; M.add(plate(*q, 0.1, STRAWDARK), "thatch", along=(0, 1, -sd))
            for v0, v1 in ((0.0, 0.3), (0.3, 0.7), (0.7, 1.0)):   # underfoot it sags as the straw does: one flat board from eave to ridge held him a hand's breadth over it
                q = [S_(np.array(k), np.array(v)) for k, v in ((a, v0), (b_, v0), (b_, v1), (a, v1))]; q = q if np.cross(q[1] - q[0], q[3] - q[0])[1] > 0 else [q[1], q[0], q[3], q[2]]; up = unit(np.cross(q[1] - q[0], q[3] - q[0])) * 0.10; M.hard(plate(*[k + up for k in q], 0.3), "leaf")
        for u in np.linspace(0.04, 0.96, 11):
            q = S_(np.full(3, u), np.linspace(0.0, 0.98, 3)) - np.array([0, 0.12, 0]); M.add(sweep(q, tube_profile(0.07, 6), mh.tone(LOG, 0.05)), "bark")
    r = np.linspace(-1, 1, 11); RL = np.stack([r * 8.8, rg + 1.15 * np.abs(r) ** 2.3 + 0.1, r * 0], 1); dn = np.array([0, -0.75, 1.0]); M.add(saddle(mh, RL, np.tile(dn, (11, 1)), np.tile(dn * [1, 1, -1], (11, 1)), 0.62, 0.34, 0.2, 44), "thatch", along=(0, 0.7, 1), both=True, small=False)
    M.add([pole((q[0], q[1] + 0.3, 0.16 * s), (q[0], q[1] - 0.5, -0.62 * s), 0.035, wood(mh), segs=1, sides=5) for q in RL[1:-1] for s in (-1, 1)], "timber")
    for e in (-1, 1):   # the painted boards at its ends, crossing into horns; the gable behind them
        for sd in (-1, 1):
            S_ = side(sd); u = 0.0 if e * -sd < 0 else 1.0; q = S_(np.full(6, u), np.linspace(-0.05, 1.0, 6)) + np.array([e * 0.08, 0.1, 0]); q = np.vstack([q, q[-1] + [e * 0.25, 0.95, -sd * 0.55]]); M.add(sweep(q, box_profile(0.07, 0.34, 0.015), np.array([CORAL] * 5 + [MUSTARD, WHITE]), scale=np.array([[1, 0.75], [1, 1], [1, 1], [1, 1], [1, 1], [1, 0.9], [0.8, 0.35]]), up=(0, 0.6, sd * 0.8)), "painted")
        g = M.on(e * 7.2, 0, 0, e * math.pi / 2); g.add(upright([(-3.7, 2.9), (3.7, 2.9), (0.0, 6.35)], -0.08, 0.0), "painted", SEA, along=(0, 1, 0), off=0); a = np.linspace(0, math.pi, 13); g.add([prism([(0, 0)] + [(math.cos(t) * 0.8, -math.sin(t) * 0.8) for t in a], 0, 0.02).xf(RX(math.pi / 2), (0, 3.15, 0.02))], "painted", MUSTARD); g.add([Geo([(math.cos(t - 0.07) * 0.95, 3.15 + math.sin(t - 0.07) * 0.95, 0.03), (math.cos(t + 0.07) * 0.95, 3.15 + math.sin(t + 0.07) * 0.95, 0.03), (math.cos(t) * (1.7 if i % 2 else 1.4), 3.15 + math.sin(t) * (1.7 if i % 2 else 1.4), 0.03)], [(0, 1, 2)], (0, 0, 1), (1, 1, 1)) for i, t in enumerate(np.linspace(0.12, math.pi - 0.12, 9))], "painted", MUSTARD); g.add(beam((-3.9, 2.88, 0.03), (3.9, 2.88, 0.03), 0.12, 0.2, WHITE), "painted")
    M.add([pole((x, -0.05, z), (x, 2.75 if abs(z) > 3 else 6.0, z), 0.13, mh.tone(LOG, 0.05), segs=2, sides=9, wob=0.03, seed=mh.next()) for x in (-6.8, -2.35, 2.35, 6.8) for z in (-3.9, 3.9)] + [pole((x, 2.62, z0), (x, 2.62, z1), 0.1, mh.tone(LOG, 0.05), segs=1, sides=8) for x in (-6.8, -2.35, 2.35, 6.8) for z0, z1 in ((-4.3, 4.3),)] + [pole((-7.4, 2.8, z), (7.4, 2.8, z), 0.1, mh.tone(LOG, 0.05), segs=1, sides=8) for z in (-3.9, 3.9)] + [pole((x, 2.7, 0), (x, 6.0 + lift(x), 0), 0.09, mh.tone(LOG, 0.05), segs=1, sides=7) for x in (-6.8, -2.35, 2.35, 6.8)], "bark"); [M.block(x - 0.13, x + 0.13, 0, 2.7, z - 0.13, z + 0.13) for x in (-6.8, -2.35, 2.35, 6.8) for z in (-3.9, 3.9)]
    # half walls, so that one sees the water from the benches; a west end with a stage
    wl = M.on(-6.8, 0, 0, -math.pi / 2); wall(wl, -3.8, 3.8, 0.0, 2.6, 0.1, "painted", MINT, [(-2.6, -0.9, 0.95, 2.0), (0.9, 2.6, 0.95, 2.0)]); casing(wl, mh, [(-2.6, -0.9, 0.95, 2.0), (0.9, 2.6, 0.95, 2.0)], WHITE)
    for x0, x1, zz in ((-6.7, -2.5, 3.95), (2.5, 6.7, 3.95), (2.5, 6.7, -3.95), (-6.7, -2.5, -3.95)):
        M.add([board((x0 + 0.14 + i * 0.21, 0.02, zz), (x0 + 0.14 + i * 0.21, 0.88, zz), 0.2, 0.03, mh.tone(MINT if i % 7 else WHITE, 0.05)) for i in range(int((x1 - x0) / 0.21))], "painted", along=(0, 1, 0)); M.add(beam((x0, 0.92, zz), (x1, 0.92, zz), 0.2, 0.05, mh.tone(WOOD3, 0.04)), "timber"); M.fence((x0, zz), (x1, zz), 0.12, 0, 0.945)
    deck(M, mh, -6.7, -4.4, -3.6, 3.6, 0.45, "z", 0.2, joists=1.2, solid=0.45)
    for n_, x, y, z, a in (("table_wood", -0.4, 0, -1.2, 0), ("table_wood", 1.3, 0, -1.2, 0.03), ("bench_wood", -0.4, 0, -0.45, 0), ("bench_wood", 1.3, 0, -0.45, 0), ("bench_wood", -0.4, 0, -1.95, 0), ("bench_wood", 1.35, 0, -1.95, 0), ("fruit_bowl", 0.2, 0.75, -1.2, 0), ("bottles", 1.5, 0.75, -1.15, 1), ("stove", 5.9, 0, -0.2, -math.pi / 2), ("shelf_goods_c", 6.5, 0, 2.4, -math.pi / 2), ("counter_24", 4.9, 0, 2.3, -math.pi / 2), ("rug", -3.0, 0.005, 1.5, 1.5), ("rug_round", 1.6, 0.005, 1.9, 0), ("guitar", -5.8, 0.45, 1.6, 1.2), ("record_player", 4.9, 1.06, 1.9, -1.5), ("stool", -5.4, 0.45, -1.0, 0), ("barrel", -5.9, 0.45, -2.3, 0), ("lamp_hang", -2.35, 2.55, 0, 0), ("lamp_hang", 2.35, 2.55, 0, 0), ("pot_palm", 6.2, 0, 4.9, 0), ("pot_fern", -6.4, 0, 4.9, 1), ("planter_wood", 3.6, 0, 4.4, 0), ("chair_wicker", 1.0, 0, 4.7, 0.2), ("chair_wicker", 2.0, 0, 4.8, -0.3)):
        M.put(n_, (x, y, z), a, tint=MINT if n_ in ("counter_24",) else CORAL if n_ == "lamp_hang" else WHITE if n_ == "planter_wood" else None)
    for x in (-2.35, 2.35):
        M.lamp((x, 1.6, 0), power=1.9)
    M.put("lamp_string_10", (0, 2.75, 4.6), 0.0); [M.lamp((x, 2.2, 4.6), power=0.7) for x in (-3.2, 0, 3.2)]; M.put("bunting_10", (-1.6, 3.7, 0.4), 1.2)
    for i, (x, y, z, a, k) in enumerate(((-0.6, 0.45, -0.45, math.pi, "eat"), (1.2, 0.45, -1.95, 0, "eat"), (-5.4, 0.9, -1.0, math.pi / 2, "play"), (0.4, 0, 1.9, 0.3, "dance"), (1.6, 0, 2.6, 3.6, "dance"), (1.0, 0.42, 4.7, 0.2, "sit"), (4.2, 0, 2.3, math.pi / 2, "lean"), (-3.5, 0, 4.9, 0, "stand"))):
        M.spot(f"samling-{i}", k, (x, y, z), a)
    M.spot("samling-radio", "radio", (4.2, 0, 1.9), math.pi / 2)
    # -------------------------------------------------------------- the huts
    f, S, k = hut("skolan", 41, 458.2, -109.2, 1.05, 5.4, 4.6, 2.3, pitch=0.62, roof="tin", wall_=("painted", MUSTARD), trim=WHITE, windows=((-2.2, -1.1, 0.85, 1.75),), sidewin=((-1.6, -0.5, 0.85, 1.75), (0.5, 1.6, 0.85, 1.75)), porch=2.0, door=1.2, rtint=lin("#b8cfc9"), ladderside=1, shut=WHITE, right=(), back=1.72)
    S["right"].cut("mural_sill", (0.0, 1.12, 0.02)); S["front"].cut("sign_skola", (-0.05, 1.5, 0.03), wide=1.1, high=0.31)
    f.put("fog_bell", (-2.1, 0, 3.7), 0.0, 0.9); f.put("bench_wood", (-1.2, 0, 0.6), 0.0, 0.8); f.put("bench_wood", (0.6, 0, 0.6), 0.0, 0.8); f.put("bench_wood", (-1.2, 0, -0.4), 0.0, 0.8); f.put("desk", (0, 0, -1.6), math.pi, 0.9); f.put("shelf_goods_b", (-2.0, 0, -2.18), 0.0, 0.9); f.put("books", (-0.3, 0.68, -1.6), 0.4); f.add([slab(-1.15, 0.85, 0.95, 1.95, -2.17, -2.14, lin("#2c4a40")), slab(-1.23, 0.93, 0.87, 0.95, -2.18, -2.08, WOOD)], "painted"); f.cut("poster_katt", (-2.18, 1.4, 0.0), math.pi / 2); f.spot("skolan-larare", "work", (0.5, 0, -1.0), math.pi, "geography: what is over there"); f.spot("skolan-barn", "play", (0.6, 0, 3.6), 0.4); f.spot("skolan-klocka", "bell", (-2.1, 0, 4.3 - 0.35), math.pi, "The school bell. It is always almost three."); S["front"].cut("sign_oppet", (0.1, 1.5, 0.02)); W.put("kick_scooter", f.p((1.9, 0, 3.7)), 0.6)
    f, S, k = hut("h1", 42, 455.4, -97.4, 1.36, 4.4, 4.4, 2.3, across=True, roof="thatch", wall_=("planks", np.array([0.75, 0.85, 1.0])), windows=((0.8, 1.8, 0.85, 1.65),), door=-0.9, moss=0.6, shut=CORAL, back=0.1)
    f.put("bed", (-1.4, 0, -0.9), 0.0, 0.95); f.put("rug_round", (0.5, 0.005, 0.3), 0.0); f.put("crab_pots", (1.35, 0, 2.58), 0.05); f.put("lifebuoy", (-1.95, 1.5, 2.23), 0.0, 0.8); f.put("table_cafe", (1.3, 0, -1.3), 0.0); f.put("hammock", (2.86, 1.5, 2.55), math.pi / 2, 0.95); f.spot("h1-hamn", "hammock", (2.86, 0.8, 2.55), math.pi / 2); fish_line(f, k, (-2.0, 1.9, 3.75), (2.0, 1.9, 3.75), 9)
    q = f.p((2.86, 0, 4.05)); pile(Hand(542), float(q[0]), float(q[2]), 4.0, 0.1, 0.02); f.add([stick((2.14, 1.6, 1.13), (2.98, 1.6, 1.13), 0.09, 0.09, WOOD2), stick((2.18, 0.95, 1.13), (2.78, 1.57, 1.13), 0.07, 0.07, WOOD2), pole((2.86, 1.6, 1.13), (2.86, 1.5, 1.13), 0.012, IRON * 1.6, segs=1, sides=6), pole((2.86, 1.52, 4.05), (2.86, 1.5, 3.95), 0.014, IRON * 1.6, segs=1, sides=6)], "timber")
    f, S, k = hut("h2", 43, 451.6, -87.2, 1.3, 4.8, 4.2, 2.35, across=True, roof="thatch", wall_=("painted", SEA), windows=((-1.9, -0.9, 0.85, 1.65),), door=0.6, porch=1.9, moss=0.3, shut=MUSTARD, trim=WHITE, back=-0.1)
    f.put("tomato_bed", (-1.4, 0, 3.5), 0.0, 0.85); f.put("pot_herbs", (0.6 + 0.9, 0.98, 2.3), 0.0); f.put("sewing_machine", (1.5, 0, -1.3), math.pi * 0.98); f.put("chair_wood", (1.5, 0, -0.6), math.pi, tint=CORAL); f.put("bed", (-1.8, 0, -0.8), 0.0, 0.9); f.put("washing_line_b", (0, 1.95, 3.85), 0.0, 0.86); f.put("stool", (1.9, 0, 2.9), 0.4); f.spot("h2-stol", "sit", (1.9, 0.45, 2.9), 0.2)
    f, S, k = hut("h3", 44, 450.0, -76.8, 1.5, 4.6, 4.4, 2.3, roof="thatch", wall_=("planks", np.array([0.9, 0.95, 1.0])), canes=True, windows=((-1.9, -0.9, 0.85, 1.65),), door=0.5, moss=0.15, shut=BLUE, back=0.2)
    f.put("net_heap", (-1.3, 0, 2.9), 0.3, 0.8); f.put("buoy_ball", (-1.9, 0.0, 3.4), 0.0, 0.9, CORAL); f.put("buoy_ball", (-1.5, 0.35, 2.7), 0.0, 0.8, WHITE); f.put("oars", (1.95, 0, 2.25), 0.0, 0.85); f.put("stool", (0.5, 0, 3.2), 0.0); f.put("bed", (1.5, 0, -0.9), 0.0, 0.95); f.put("shelf_goods_a", (-1.2, 0, -2.08), 0.0, 0.9); f.spot("h3-nat", "work", (0.5, 0.45, 3.2), -1.0, "a net that is mostly knots")
    f, S, k = hut("h4", 45, 452.4, -55.2, 1.95, 4.6, 4.4, 2.35, roof="thatch", wall_=("painted", CORAL), windows=((-1.9, -0.9, 0.85, 1.65),), door=0.7, moss=0.35, shut=WHITE, trim=WHITE, back=0.5)
    f.put("barrel_flowers", (-1.8, 0, 2.8), 0.0); f.put("pot_geranium", (-1.0, 0, 2.6), 0.4); f.put("chair_wood", (1.7, 0, 3.0), -0.4, tint=MINT); f.put("sofa", (-1.1, 0, -1.6), 0.0, 0.9, SEA); f.put("rug", (0.2, 0.005, 0.2), 1.57, 0.9); f.put("radio", (1.6, 0.76, -1.6), 0.0); f.put("table_cafe", (1.6, 0, -1.6), 0.0); f.spot("h4-stol", "sit", (1.7, 0.45, 3.0), -0.4)
    f, S, k = hut("h5", 46, 460.6, -46.4, 2.6, 5.0, 4.2, 2.3, across=True, roof="tin", wall_=("planks", np.array([0.62, 0.72, 0.9])), windows=((0.9, 1.9, 0.85, 1.65),), door=-0.8, porch=1.9, rtint=lin("#d2c3ae"), shut=CORAL, pitch=0.6, back=-1.6)
    f.put("fish_rack", (1.2, 0, 3.1), 0.0, 0.9); f.put("crate_fish", (-2.05, 0, 2.5), 1.4); f.put("fish_scales", (-2.0, 1.95, 3.3), 0.2); f.add([slab(-2.4, -1.72, 0.82, 0.88, 2.95, 3.85, WOODNEW, 0.012)] + [stick((x, 0, z), (x, 0.82, z), 0.06, 0.06, WOOD2, up=(1, 0, 0)) for x in (-2.32, -1.8) for z in (3.05, 3.75)], "timber", along=(0, 0, 1)); f.block(-2.4, -1.72, 0.78, 0.88, 2.95, 3.85); f.put("basket", (-2.05, 0.88, 3.62), 0.5); f.put("barrel", (2.1, 0, -1.3), 0.0); f.put("table_wood", (-0.4, 0, -0.6), 0.0, 0.9); f.put("bench_wood", (-0.4, 0, 0.05), 0.0, 0.9); f.spot("h5-rens", "work", (-1.42, 0, 3.05), -math.pi / 2, "gutting, humming")
    f, S, k = hut("h6", 47, 471.2, -42.6, 3.02, 4.6, 4.6, 2.3, roof="thatch", wall_=("planks", np.array([1.0, 0.95, 0.85])), canes=True, windows=((0.7, 1.8, 0.85, 1.65),), door=-0.9, moss=0.5, shut=SEA, back=-0.35)
    f.put("chair_wicker", (1.3, 0, 2.95), 0.5); f.put("table_cafe", (0.45, 0, 3.1), 0.0); f.put("cups", (0.45, 0.75, 3.1), 0.0); f.put("bed", (1.6, 0, -1.0), 0.0); f.put("picture_c", (0.4, 1.4, -2.17), 0.0); f.put("stove", (-1.6, 0, -1.7), 0.3, 0.9); f.spot("h6-stol", "sit", (1.3, 0.42, 2.95), 0.5)
    f, S, k = hut("h7", 48, 481.8, -42.9, 3.2, 4.8, 4.4, 3.5, across=False, roof="thatch", wall_=("painted", MINT), windows=((-1.8, -0.7, 0.85, 1.65),), door=0.8, porch=1.8, moss=0.2, shut=ROSE, trim=WHITE, ladderside=-1, gap=(1.0, 2.33), bare=-1, back=0.2)
    q = f.on(1.66, -f.floor, f.zf); stairs(q, h, 1.3, f.floor, BY)
    f.put("telescope_tripod", (1.9, 0, 3.3), math.pi * 0.8); f.put("armchair", (-0.9, 0, -1.3), 0.4, tint=MUSTARD); f.put("shelf_goods_b", (1.5, 0, -2.05), 0.0, 0.9); f.put("bed", (-1.8, 0, 0.6), 0.0, 0.9); f.put("flag", (2.32, 1.9, 3.5), 0.4); f.spot("h7-kikare", "stand", (1.05, 0, 3.45), 0.4)
    f, S, k = hut("h8", 49, 499.8, -66.2, -1.62, 4.6, 4.4, 2.3, roof="thatch", wall_=("painted", BLUE), windows=((0.7, 1.7, 0.85, 1.65),), door=-0.8, moss=0.45, shut=CORAL, trim=WHITE, back=-0.8)
    f.put("board_stand", (1.9, 0, 2.6), -0.3); f.put("wetsuit", (-1.9, 1.95, 2.35), 0.0); f.put("towel_sea", (0.4, -5, 0), 0.0); f.put("bed", (1.6, 0, -1.0), 0.0, 0.95); f.put("longboard_wheels", (0.4, 0, 2.7), 0.6); f.put("picture_a", (0.2, 1.5, -2.17), 0.0); f.spot("h8-surf", "stand", (0.6, 0, 3.4), 0.2, "looking at the reef, saying nothing")
    f, S, k = hut("h9", 50, 500.0, -77.4, -1.5, 5.0, 4.4, 2.35, across=True, roof="thatch", wall_=("planks", np.array([0.7, 0.8, 0.95])), windows=((-2.0, -0.9, 0.85, 1.65),), door=0.7, porch=1.9, moss=0.25, shut=SEA, back=1.2)
    f.put("counter_24", (-0.6, 0, -1.2), 0.0, 0.9, ROSE); f.put("shelf_goods_d", (-1.8, 0, -2.08), 0.0, 0.9); f.put("clothes_rack", (1.7, 0, 3.2), 0.0, 0.85); f.put("washing_line_c", (0.0, 2.0, 3.85), 0.0, 0.9); f.put("dummy", (1.9, 0, -1.2), -0.5); f.put("sign_board_12", (-1.4, 1.78, 2.23), 0.0, tint=WHITE); S["front"].cut("sign_tvatt", (-1.4, 1.98, 0.095), wide=1.1, high=0.36); f.spot("h9-tvatt", "work", (0.6, 0, 3.2), 0.2, "hanging what was hung yesterday")
    f, S, k = hut("h10", 51, 497.0, -88.2, -1.25, 4.6, 4.4, 2.3, roof="tin", wall_=("tin", lin("#cfc9ba")), windows=((-1.8, -0.8, 0.85, 1.65),), door=0.7, moss=0.0, shut=MUSTARD, rtint=lin("#c98f73"), pitch=0.6, back=0.45)
    f.put("generator", (-1.4, 0, 2.95), 0.1, 0.8); f.put("tool_box", (1.7, 0, 2.7), 0.4); f.put("gas_bottle", (1.95, 0, 3.4), 0.0, tint=BLUE); f.put("desk", (-1.1, 0, -1.6), 0.0, 0.9); f.put("fridge", (1.7, 0, -1.7), 0.0, tint=WHITE); f.put("solar_panel", (-1.3, 3.05, -0.3), 0.0, 0.8); f.put("aerial_b", (1.2, 3.1, 0.4), 0.0); f.spot("h10-lag", "work", (-0.4, 0, 3.0), 1.2, "fixing the generator, or teaching it a lesson")
    f, S, k = hut("h11", 52, 491.6, -100.0, -1.45, 4.8, 4.4, 2.3, roof="thatch", wall_=("painted", lin("#f0dcc0")), windows=((-1.9, -0.9, 0.85, 1.65),), door=0.6, moss=0.3, shut=TEAL, trim=WHITE, back=1.5)
    f.put("table_cafe", (-1.6, 0, 3.0), 0.0); f.put("chair_bistro", (-0.95, 0, 3.0), -1.4, tint=CORAL); f.put("chair_bistro", (-1.65, 0, 2.45), 0.2, tint=CORAL); f.put("counter_24", (0.0, 0, -0.9), 0.0, 0.95, MUSTARD); f.put("coffee_machine", (0.4, 1.0, -0.95), 0.0); f.put("shelf_goods_c", (-1.0, 0, -2.08), 0.0, 0.9); f.put("blackboard", (1.9, 0, 3.2), 0.2); f.spot("h11-fika", "eat", (-0.95, 0.45, 3.0), -1.4); f.spot("h11-disk", "sell", (0.0, 0, -1.6), 0.0, "coffee, on stilts")
    ways = [stem, ring_w, ring_s, ring_e, [(482.4, BY, -103.0), (482.4, BY, -94.0)]]
    for id in ("skolan", "h1", "h2", "h3", "h4", "h5", "h6", "h8", "h9", "h10", "h11"):
        gang(h, HUTS[id], ways)
    # the high way: from roof to roof, by what stands in the water between them
    stilt(h, 453.6, -92.3, 5.0, 0.27); stilt(h, 450.6, -82.0, 4.65, 0.27); stilt(h, 465.9, -43.9, 4.6, 0.27); trampoline(h, 456.3, -49.7, 3.35, 1.4, 0.75)
    f = HUTS["h3"]; rt = f.high + f.pitch * f.w / 2 + 0.24; py = rt + 0.95; deck(f, h, -0.85, 0.85, -1.5, 0.2, py, "x", 0.2, joists=1.2, solid=0.2, low=0.12); f.add([pole((a, rt - 0.6, b), (a, py - 0.1, b), 0.055, wood(h), segs=1, sides=6) for a in (-0.7, 0.7) for b in (-1.35, 0.05)], "timber")
    for sx in (-0.84, 0.84):   # boarded in at the sides, or one would crawl in under it
        f.add([board((sx, rt - 0.62 - 0.05, zz), (sx, py - 0.06, zz), 0.2, 0.03, wood(h), up=(1, 0, 0)) for zz in np.arange(-1.4, 0.2, 0.21)], "timber"); f.block(sx - 0.02, sx + 0.02, rt - 0.7, py - 0.02, -1.5, 0.2)
    za = f.p((-1.3, py + 2.2, -0.65)); zb = np.array([451.15, 7.05, -58.6]); u = (zb - za) / np.linalg.norm((zb - za)[[0, 2]]); zm = za - u * 2.05; q = f.p((0, rt - 0.7, 0)); W.add(pole((zm[0], q[1], zm[2]), (zm[0], zm[1] + 0.35, zm[2]), 0.085, h.tone(LOG, 0.05), segs=2, sides=8), "bark"); W.hard(hexa(zm[0], zm[2], 0.09, q[1], zm[1] + 0.35), "wood"); W.put("flag", (zm[0], zm[1] + 0.2, zm[2]), 0.6, 0.8); pile(h, zb[0], zb[2], 7.35, 0.13, 0.03); path = sag(za, zb, 0.3, 12); W.add(rope(np.concatenate([[zm], path]), 0.014, IRON * 1.5, 5), "metal", small=False); W.line("zip", za, zb)
    a, b_ = np.array([473.3, 4.72, -42.35]), np.array([479.5, 5.92, -42.75]); W.add(beam(a - [0, 0.15, 0], b_ - [0, 0.15, 0], 0.34, 0.3, h.tone(LOG, 0.05), ch=0.05), "timber", small=False); s_ = unit(np.cross(unit(b_ - a), (0, 1, 0))) * 0.17; q = [a - s_, a + s_, b_ + s_, b_ - s_]; W.hard(plate(*(q if np.cross(q[1] - q[0], q[3] - q[0])[1] > 0 else q[::-1]), 0.3), "wood"); pile(h, 476.4, -42.55, 5.05, 0.13, 0.04)
    rope_bridge(h, HUTS["h7"].p((-HUTS["h7"].w / 2 - 0.02, 0, HUTS["h7"].dz / 2 + 0.95)), W.on(497.2, 0, -53.4, -1.45).p((2.6, 3.5, 5.58)))
    # -------------------------------------------------------------- the net loft: nets want height
    N = W.on(497.2, 0, -53.4, -1.45); nh = Hand(33); hx, y1, y2, y3 = 2.6, 3.5, 7.4, 10.5
    for x in (-hx + 0.15, hx - 0.15):
        for z in (-hx + 0.15, hx - 0.15):
            q = N.p((x, 0, z)); pile(nh, float(q[0]), float(q[2]), y2 - 0.2, 0.19, 0.12, tint=np.array([0.7, 0.85, 1.0]))
    deck(N, nh, -hx - 0.9, hx + 0.9, -hx - 0.4, hx + 3.0, y1, "x", 0.2, joists=1.5); [pile(nh, *(N.p((x, 0, hx + 2.8))[[0, 2]]), y1 - 0.2, 0.14) for x in (-hx - 0.6, 0, hx + 0.6)]
    for a, b_ in (((-hx, -hx), (hx, -hx)), ((hx, -hx), (hx, hx)), ((-hx, hx), (-hx, -hx))):
        N.add(cross(nh, (a[0] * 0.95, y1 + 0.3, a[1] * 0.95), (b_[0] * 0.95, y2 - 0.4, b_[1] * 0.95), (b_[0] * 0.95, y1 + 0.3, b_[1] * 0.95), (a[0] * 0.95, y2 - 0.4, a[1] * 0.95), 0.06), "timber")
    deck(N, nh, -hx - 0.35, hx + 0.35, -hx - 0.35, hx + 1.5, y2, "z", 0.2, joists=1.3); c = N.on(0, y2, 0); ho = {"front": [(-1.2, 1.2, 0.0, 2.15)], "right": [(-0.6, 0.6, 0.8, 1.7)], "left": [(-0.5, 0.5, 0.0, 2.05)], "back": [(-0.6, 0.6, 0.8, 1.7)]}
    S = cabin(c, nh, 2 * hx, 2 * hx, 0.0, 2.5, "planks", lin("#c8705a"), WHITE, ho, 0.4, roof=None, floor=False, thick=0.11)
    deck(N, nh, -hx - 0.3, hx + 0.3, -hx - 0.3, hx + 0.3, y2 + 2.72, "x", 0.2, joists=1.3); y3 = y2 + 2.72; rail(N, nh, [(hx + 0.2, hx + 0.2), (hx + 0.2, -hx - 0.2), (-hx - 0.2, -hx - 0.2), (-hx - 0.2, 0.6)], y3, paint=WHITE); rail(N, nh, [(-hx - 0.2, 1.7), (-hx - 0.2, hx + 0.2), (1.35, hx + 0.2)], y3, paint=WHITE)
    rail(N, nh, [(-hx - 0.28, hx + 1.43), (-1.3, hx + 1.43)], y2, paint=WHITE); rail(N, nh, [(1.3, hx + 1.43), (hx + 0.28, hx + 1.43), (hx + 0.28, hx + 0.1)], y2, paint=WHITE)
    # the big net on the side that looks at the village: hung to dry in 1987 and climbed ever since
    nz = hx + 1.52; W0, W1, n0, n1 = -1.2, 1.2, y1 + 0.02, y2 + 0.05; rp = []
    for i in range(9):
        x = W0 + (W1 - W0) * i / 8; s = np.linspace(0, 1, 9); rp.append(rope(np.stack([x + 0.05 * np.sin(s * 9 + i), n1 - (n1 - n0) * s, nz + 0.05 + 0.10 * np.sin(s * math.pi) + 0.02 * np.sin(s * 14 + i * 2)], 1), 0.022, nh.tone(ROPE, 0.05), 5))
    for j in range(21):
        y = n1 - (n1 - n0) * (j + 0.3) / 21; s = np.linspace(0, 1, 9); v = (n1 - y) / (n1 - n0); rp.append(rope(np.stack([W0 + (W1 - W0) * s, y - 0.03 * np.abs(np.sin(s * 8 * math.pi)), nz + 0.05 + 0.10 * math.sin(v * math.pi) + 0 * s], 1), 0.02, nh.tone(ROPE, 0.05), 5))
    N.add(rp, "rope", small=False); N.hard(slab(W0, W1, n0, n1, nz - 0.02, nz + 0.12), "cloth", HOLDS); N.add(beam((W0 - 0.3, n1 - 0.02, nz + 0.02), (W1 + 0.3, n1 - 0.02, nz + 0.02), 0.12, 0.12, nh.tone(WOOD2, 0.05)), "timber")
    ladder(N.on(1.85, 0, hx + 0.32), nh, y2, y3, over=0.9); ladder(N.on(-hx - 0.36, 0, 0.0, -math.pi / 2), nh, y1, y2, over=0.6); ladder(N.on(hx + 0.92, 0, 0.5, math.pi / 2), nh, -1.5, y1, over=0.0)
    st = N.on(-hx - 0.9 - 0.02, 0, -1.9, -math.pi / 2); far = stairs(st, nh, 1.4, y1, BY); wp = [st.p((0, 0, far + 0.7)), (492.0, 0, -63.4)]; walkway(nh, [(wp[0][0], BY, wp[0][2]), (492.0, BY, -63.4)], 1.9)
    c.put("net_heap", (1.4, 0, -1.4), 0.2); c.put("net_heap", (-1.3, 0, -1.7), 1.2, 0.9); c.put("lamp_hang", (0, 2.5, 0), 0.0, tint=MUSTARD); c.lamp((0, 1.6, 0), power=1.6); c.put("bench_wood", (1.9, 0, 0.8), math.pi / 2); c.put("rope_coil", (-1.8, 0, 0.2), 0.3); c.put("buoy_ball", (-2.1, 0.0, -0.5), 0.0, tint=CORAL); c.spot("loft-nat", "work", (0.6, 0, -0.6), 2.4, "a net seventy metres long; he is at metre nine"); c.add([pole((-2.4, 2.05, z), (2.4, 2.05, z), 0.035, wood(nh), segs=1, sides=6) for z in (-1.8, 0.0)], "timber")
    for x, z in ((-1.4, -1.8), (0.6, -1.8), (1.5, 0.0)):
        c.cut("net", (x, 2.05, z), 0.1, pin="top", wide=1.5, high=1.6, tint=NET)
    N.put("route_bell", (0, y3, -0.4), 0.0); N.lamp((0, y3 + 2.2, -0.4), power=1.3); N.put("flag_pole", (hx - 0.3, y3, -hx + 0.3), 0.4, 0.62); N.put("crate_stack", (-1.9, y1, 2.9), 0.4, tint=OCHRE); N.put("barrel", (2.6, y1, 3.2), 0.0); N.put("crab_pots", (2.9, y1, 0.4), 1.5); N.put("fish_rack", (0.4, y1, -1.6), 0.0)
    z0, z1 = N.p((-1.9, y3 + 2.35, hx + 0.3)), np.array([482.4, BY + 2.3, -99.6])   # down again: a wire to the square
    N.add([beam((-1.9, y3 - 0.1, hx + 0.12), (-1.9, y3 + 2.5, hx + 0.12), 0.12, 0.12, nh.tone(WOOD2, 0.05)), beam((-1.9, y3 + 2.3, -0.6), (-1.9, y3 + 1.05, hx + 0.1), 0.08, 0.08, nh.tone(WOOD2, 0.05))], "timber"); W.add([rope(sag(z0, z1, 0.5, 16), 0.012, IRON * 1.5, 5)], "metal", small=False); W.line("zip", z0, z1); W.add([beam((z1[0], BY - 0.1, z1[2]), z1 + [0, 0.3, 0], 0.16, 0.16, nh.tone(WOOD2, 0.05)), beam((z1[0] - 0.05, BY, z1[2] - 1.1), z1 - [0, 0.1, 0], 0.1, 0.1, nh.tone(WOOD2, 0.05))], "timber"); W.block(z1[0] - 0.08, z1[0] + 0.08, BY, z1[1] + 0.3, z1[2] - 0.08, z1[2] + 0.08)
    # -------------------------------------------------------------- the shop that floats
    f = W.on(468.4, 0, -73.6, 0.35); hh = Hand(34); f.add([lathe([(0, -1.5), (0.3, -1.5), (0.31, 0), (0.3, 1.5), (0, 1.5)], 12, hh.tone(BLUE if i % 2 else RUST3, 0.08)).xf(RX(math.pi / 2), (x, 0.42, z)) for i, x in enumerate((-1.7, 0.0, 1.7)) for z in (-1.0, 1.0) if z < 0] + [], "metal"); f.add([beam((-2.1, 0.8, z), (2.1, 0.8, z), 0.14, 0.14, hh.tone(WOODOLD, 0.05)) for z in (-1.5, 0, 1.5)], "timber"); deck(f, hh, -2.3, 2.3, -1.8, 1.8, 1.05, "z", 0.2, joists=1.5, low=0.12)
    f.add([beam((x, 1.05, z), (x, 3.25 if z < 0 else 2.95, z), 0.09, 0.09, hh.tone(WHITE, 0.03)) for x in (-2.1, 2.1) for z in (-1.6, 1.0)], "painted"); [f.block(x - 0.05, x + 0.05, 1.05, 3.0, z - 0.05, z + 0.05) for x in (-2.1, 2.1) for z in (-1.6, 1.0)]; aw = f.on(0, 0, -1.7); awning(aw, hh, -2.35, 2.35, 3.35, 3.3, 0.45, (CORAL, WHITE), 13); f.put("counter_24", (0, 1.05, 0.75), 0.0, tint=SEA); f.put("shelf_goods_a", (-1.3, 1.05, -1.55), 0.0, 0.85); f.put("shelf_goods_c", (0.0, 1.05, -1.55), 0.0, 0.85); f.put("crate_oranges", (-0.7, 2.11, 0.75), 0.1, 0.8); f.put("crate_lemons", (0.1, 2.11, 0.75), -0.1, 0.8); f.put("cool_box", (1.7, 1.05, 0.2), 1.4, tint=CORAL); f.put("basket_fruit", (0.85, 2.11, 0.75), 0.4); f.put("lantern_hang", (1.4, 2.9, 0.95), 0.0); f.lamp((1.4, 2.4, 0.95), power=1.2); f.cut("sign_oppet", (-1.5, 1.7, 1.12)); f.spot("flytkiosk", "sell", (0, 1.05, 0.1), 0.0, "everything, and string"); f.fence((-2.25, -1.75), (2.25, -1.75), 0.08, 1.05, 2.9)
    PILES.extend((round(float(f.p((x, 0, 0))[0]), 2), round(float(f.p((x, 0, 0))[2]), 2), 1.7, 3.0) for x in (-1.2, 1.2)); mooring(f, f.p((-2.2, 1.1, -1.7)), M.p((-6.2, -0.4, 5.6 + 2.0)), 0.2, h=hh); mooring(f, f.p((2.2, 1.1, -1.7)), M.p((0.5, -0.1, 5.6)), 0.3, h=hh)
    # -------------------------------------------------------------- what lies, hangs, floats and grows between
    for id, x, z, a, c_ in (("h1", 0.6, 0.0, 0.0, MUSTARD), ("h4", -0.3, 0.2, 0.05, SEA), ("h8", 0.4, 0.1, -0.04, CORAL), ("h6", 0.2, -0.2, 0.0, BLUE), ("h11", 0.2, 0.1, 0.0, ROSE)):   # boats lie under the houses, on slings
        f = HUTS[id]; q = f.on(x, -f.floor + 1.02, z, a); canoe(q, h, 4.6, 0.72, c_, float_=False); q.add([rope([(sx * 1.0, f.floor - 1.3, zz), (sx * 0.45, 0.5, zz), (sx * 0.12, 0.0, zz), (0, -0.03, zz)][:4], 0.018, ROPE, 5) for sx in (-1, 1) for zz in (-1.1, 1.2)], "rope")
    q = W.on(485.8, 0, -68.6, 0.9); L = 8.6   # a sailing canoe with two hulls, lying in the middle
    for sx in (-1.35, 1.35):
        c_ = q.on(sx, 0, 0); hull(c_, h, L, 0.95, 0.78, 0.95, 1.5, 1.4, 0.4, lin("#e7d3a8") if sx < 0 else lin("#e7d3a8"), lin("#7a4a35"), TEAL, transom=0.15, k=13, inner=WOOD)
    deck(q, h, -1.75, 1.75, -1.7, 1.5, 1.12, "x", 0.2, joists=1.5, low=0.1); q.add([pole((0, 1.1, 0.4), (0.0, 8.4, 0.1), 0.075, h.tone(LOG, 0.04), segs=2, sides=8, taper=(1.15, 0.65)), pole((0.1, 1.6, 0.5), (0.4, 6.8, -2.9), 0.045, h.tone(LOG, 0.05), segs=1, sides=7)], "bark"); q.hard(hexa(0, 0.3, 0.1, 1.1, 8.3), "wood"); q.line("pole", (0, 1.3, 0.3), (0, 8.1, 0.1)); s = np.linspace(0, 1, 8); q.add(sweep(np.stack([0.12 + 0.28 * s, 1.75 + 4.9 * s, 0.42 - 3.1 * s], 1), tube_profile(0.13, 8), lin("#d98a4e"), scale=0.8 + 0.25 * np.sin(s * math.pi) + 0.08 * np.sin(s * 23)), "cloth"); q.add([rope([(0, 8.2, 0.1), (sx * 1.35, 1.2, zz)], 0.01, ROPE, 4) for sx, zz in ((-1, -1.6), (1, -1.6), (-1, 2.2), (1, 2.2))], "rope"); q.put("basket", (1.2, 1.12, -1.1), 0.4); q.spot("katamaran", "lie", (-0.8, 1.12, 0.0), 0.1); mooring(q, q.p((1.35, 1.0, -4.0)), (491.3, 2.4, -76.0), 0.3, h=h)
    # gardens in tubs
    for n_, x, z, a, tn in (("planter_wood", 466.2, -103.3, math.pi / 2, CORAL), ("tomato_bed", 482.0, -103.0, 0.0, None), ("barrel_flowers", 465.8, -92.9, 0.2, None), ("pot_lemon", 477.0, -103.2, 0.3, None), ("pot_palm", 482.3, -96.6, 0.0, None), ("planter_wood", 482.4, -101.2, -math.pi / 2, BLUE), ("pot_agave", 471.9, -103.4, 0.9, None), ("bench", 474.2, -103.4, 0.0, MUSTARD), ("water_pump", 466.0, -99.6, 1.4, None), ("trail_sign", 467.4, -103.6, 0.0, None), ("boat_row_up", 479.4, -99.2, 1.2, CORAL), ("crate_greens", 481.6, -101.8, 0.4, None), ("bin", 472.6, -92.6, 0.0, None), ("lifebuoy_post", 466.4, -96.2, -math.pi / 2, None)):
        W.put(n_, (x, BY, z), a, tint=tn)
    W.put("lamp_post", (470.4, BY, -94.4), 0.0); W.lamp((470.4, BY + 3.2, -94.4), power=1.8)
    # lanterns over the water, from mast to mast
    masts = [(461.8, -79.5, 6.4), (463.0, -58.8, 6.2), (477.6, -55.2, 6.6), (487.6, -78.8, 6.2)]
    for x, z, t in masts:
        pile(h, x, z, t, 0.11, 0.05, hard=True); W.add([lash((x, t - 0.15, z), (0, 1, 0), 0.115, h, 0.2, np.ones(3))], "rope")
    for (x0, z0_, t0), (x1, z1_, t1) in zip(masts, masts[1:] + masts[:1]):
        L = math.hypot(x1 - x0, z1_ - z0_); a, b_ = np.array([x0, t0 - 0.15, z0_]), np.array([x1, t1 - 0.15, z1_]); path = sag(a, b_, L * 0.075, 14); W.add(rope(path, 0.012, IRON * 1.3, 4), "metal", small=False)
        for i in range(1, 14):
            if i % 2:
                p = path[i]; col = (CORAL, MUSTARD, WHITE, SEA)[(i // 2) % 4]; W.add(lathe([(0.0, 0.0), (0.07, -0.02), (0.15, -0.12), (0.15, -0.24), (0.07, -0.34), (0.0, -0.36)], 9, h.tone(col, 0.05), crease=80).at(*p), "cloth", glow=0.9, small=True)
            if i in (3, 7, 11):
                W.lamp(path[i] - [0, 0.3, 0], "#ffb765", 0.3, 0.9)
    # poles with fish, seaweed, a gull's worth of flags
    for x0, z0_, x1, z1_, y in ((463.0, -98.4, 463.0, -103.6, 4.3),):
        for x, z in ((x0, z0_), (x1, z1_)):
            pile(h, x, z, y + 0.15, 0.09, 0.03)
        W.add(pole((x0, y, z0_ + 0.3), (x1, y, z1_ - 0.3), 0.05, h.tone(LOG, 0.05), segs=1, sides=7), "bark"); fish_line(W, h, (x0, y - 0.05, z0_), (x1, y - 0.05, z1_), 12); W.line("bar", (x0, y + 0.05, z0_ + 0.2), (x1, y + 0.05, z1_ - 0.2)); W.fence((x0, z0_), (x1, z1_), 0.1, y - 0.06, y + 0.05)
    # racks for boards, on the sand by the bridge
    r = W.on(461.6, ground(461.6, -131.6), -131.6, 0.3); r.put("board_rack_6", (0, 0, 0)); [r.spot(f"rack-byn-{k}", "rack", (u, 0.05, 0.24), 0.0) for k, u in enumerate((-1.5, -0.9, -0.3, 0.3, 0.9, 1.5))]; W.put("signpost", (464.6, ground(464.6, -138.0), -138.0), 0.4); W.put("boat_row_up", (472.8, ground(472.8, -132.6), -132.6), 1.9, tint=SEA); W.put("rope_coil", (471.2, ground(471.2, -131.0), -131.0), 0.0)
    for i, (x, z, a, k) in enumerate(((474.2, -103.38, 0, "sit"), (468.6, -99.4, 1.2, "talk"), (469.6, -99.0, 1.2 + math.pi, "stand"), (480.6, -94.0, 0.4, "play"), (472.9, -103.7, math.pi, "fish"), (459.2, -80.0, -1.5, "lean"), (467.6, -51.2, 0.2, "stand"), (492.2, -76.6, -1.6, "sit"))):
        W.spot(f"byn-{i}", k, (x, BY + (0.45 if k == "sit" and i == 0 else 0), z), a, "Rut i Byn" if k == "talk" else None)
    WALK["byn"] = [np.array(q, float) for q in stem] + [np.array([472.0, BY, -98.0])]; WALK["byn-v"] = [np.array([472.0, BY, -98.0])] + [np.array(q, float) for q in ring_w] + [b.p((0, crown(q), q)) for q in (3.0, 7.0, 11.0)] + [np.array(q, float) for q in ring_s]; WALK["byn-o"] = [np.array([472.0, BY, -98.0])] + [np.array(q, float) for q in reversed(ring_e)]; WALK["byn-hus"] = [np.array(q) for q in ((472.0, BY, -98.0), (474.0, BY, -92.4), (474.0, 2.55, -89.9), (471.4, 2.55, -88.6), (470.7, 2.55, -85.0), (471.8, 2.55, -82.4), (474.0, 2.55, -80.8))]
    d.named("byn", "Byn", 476, -74, 46, "The village. Low rent, wet floors.")


# ======================================================================
# letters, tubs, palms: used all along the coast
# ======================================================================
LETTERS = {
    "A": [[(0, 0), (.5, 1), (1, 0)], [(.2, .36), (.8, .36)]], "B": [[(0, 0), (0, 1), (.7, 1), (.92, .78), (.7, .54), (0, .54)], [(.7, .54), (1, .28), (.72, 0), (0, 0)]], "D": [[(0, 0), (0, 1), (.6, 1), (1, .68), (1, .32), (.6, 0), (0, 0)]], "E": [[(1, 0), (0, 0), (0, 1), (1, 1)], [(0, .53), (.8, .53)]],
    "F": [[(0, 0), (0, 1), (1, 1)], [(0, .53), (.8, .53)]], "G": [[(1, .84), (.7, 1), (.3, 1), (0, .7), (0, .3), (.3, 0), (.7, 0), (1, .2), (1, .46), (.6, .46)]], "H": [[(0, 0), (0, 1)], [(1, 0), (1, 1)], [(0, .52), (1, .52)]], "I": [[(.5, 0), (.5, 1)]], "J": [[(1, 1), (1, .25), (.7, 0), (.3, 0), (0, .22)]], "K": [[(0, 0), (0, 1)], [(1, 1), (0, .42)], [(.35, .6), (1, 0)]], "L": [[(0, 1), (0, 0), (1, 0)]],
    "M": [[(0, 0), (0, 1), (.5, .4), (1, 1), (1, 0)]], "N": [[(0, 0), (0, 1), (1, 0), (1, 1)]], "O": [[(.3, 0), (0, .3), (0, .7), (.3, 1), (.7, 1), (1, .7), (1, .3), (.7, 0), (.3, 0)]], "P": [[(0, 0), (0, 1), (.7, 1), (1, .76), (.7, .48), (0, .48)]], "R": [[(0, 0), (0, 1), (.7, 1), (1, .76), (.7, .5), (0, .5)], [(.5, .5), (1, 0)]], "S": [[(1, .85), (.72, 1), (.28, 1), (0, .78), (.2, .56), (.8, .44), (1, .22), (.72, 0), (.28, 0), (0, .15)]],
    "T": [[(0, 1), (1, 1)], [(.5, 1), (.5, 0)]], "U": [[(0, 1), (0, .3), (.3, 0), (.7, 0), (1, .3), (1, 1)]], "V": [[(0, 1), (.5, 0), (1, 1)]], "X": [[(0, 0), (1, 1)], [(0, 1), (1, 0)]], "Y": [[(0, 1), (.5, .5), (1, 1)], [(.5, .5), (.5, 0)]],
    "3": [[(0, .85), (.28, 1), (.72, 1), (1, .78), (.72, .54), (.4, .54)], [(.72, .54), (1, .28), (.72, 0), (.28, 0), (0, .15)]], "5": [[(.95, 1), (.1, 1), (.05, .56), (.65, .6), (1, .34), (.7, 0), (.28, 0), (0, .15)]], "8": [[(.3, .54), (.05, .76), (.3, 1), (.7, 1), (.95, .76), (.7, .54), (.3, .54), (0, .26), (.3, 0), (.7, 0), (1, .26), (.7, .54)]], "1": [[(.2, .8), (.55, 1), (.55, 0)]], "9": [[(.05, .1), (.6, 0), (1, .5), (.95, .8), (.68, 1), (.3, 1), (.04, .76), (.3, .5), (.7, .48), (.98, .66)]], "6": [[(.95, .9), (.4, 1), (0, .5), (.05, .2), (.32, 0), (.7, 0), (.96, .24), (.7, .5), (.3, .52), (.02, .34)]], "7": [[(0, 1), (1, 1), (.4, 0)]], "2": [[(0, .8), (.28, 1), (.72, 1), (1, .76), (.85, .5), (0, 0), (1, 0)]], "4": [[(.75, 0), (.75, 1), (0, .3), (1, .3)]],
}


def text(f, words, at, high, tint, layer="painted", bold=0.16, wide=0.62, air=0.3, centre=True, thick=0.014):
    """Letters painted by hand on a wall at z = 0: strokes a hair thick. Rings over A and O as Swedish has them."""
    L = 0.0; g = []; w = high * wide
    for ch in words:
        base = {"Å": "A", "Ä": "A", "Ö": "O"}.get(ch, ch); k = 0.34 if ch == "I" else 1.0
        for path in LETTERS.get(base, []):
            q = [(L + ((x - 0.5) * 1.0 + 0.5 * k) * w if ch == "I" else L + x * w, y * high, thick) for x, y in path]
            for a, b in zip(q, q[1:]):
                a, b = np.array(a), np.array(b); e = unit(b - a) * high * bold * 0.36; s = np.array([-e[1], e[0], 0]) / 0.72; g.append(Geo([a - e - s, b + e - s, b + e + s, a - e + s], [(0, 1, 2), (0, 2, 3)], (0, 0, 1), (1, 1, 1)))
        for x in {"Å": (0.5,), "Ä": (0.22, 0.78), "Ö": (0.22, 0.78)}.get(ch, ()):
            r = high * 0.09; g.append(Geo([(L + x * w - r, high * 1.12, thick), (L + x * w + r, high * 1.12, thick), (L + x * w + r, high * 1.12 + 2 * r, thick), (L + x * w - r, high * 1.12 + 2 * r, thick)], [(0, 1, 2), (0, 2, 3)], (0, 0, 1), (1, 1, 1)))
        L += w * k + high * air if ch != " " else high * 0.45
    q = f.on(at[0] - (L - high * air) / 2 if centre else at[0], at[1], at[2]); q.add(g, layer, tint, off=0, small=True); return L


def tub(f, h, at, yaw=0.0, tint=None, tip=0.0, fill=None, hard=True, roll=0.0):
    """A bath tub on four feet. Sigrid carried four hundred of them, and the coast has never been so clean."""
    q = f.on(at[0], at[1], at[2], 0, RY(yaw) @ RX(tip) @ RZ(roll)); n = 14; a = np.arange(n + 1) / n * TAU; P = []
    ring = lambda L, B, y, r=0.7: np.stack([np.sign(np.cos(a)) * np.abs(np.cos(a)) ** r * B, a * 0 + y, np.sign(np.sin(a)) * np.abs(np.sin(a)) ** r * L], 1)
    out = [ring(0.42, 0.16, 0.13), ring(0.60, 0.245, 0.17), ring(0.70, 0.31, 0.34), ring(0.75, 0.35, 0.56), ring(0.81, 0.40, 0.58), ring(0.80, 0.395, 0.61), ring(0.74, 0.34, 0.605), ring(0.68, 0.29, 0.36), ring(0.57, 0.22, 0.21), ring(0.2, 0.08, 0.19), ring(0.02, 0.008, 0.188)]
    P = np.array(out); g = sheet(P, h.tone(lin("#f3f1e8") if tint is None else tint, 0.03)); m = g.p - [0, 0.36, 0]; outer = np.zeros(len(g.p), bool); outer[: 5 * (n + 1)] = True
    if (g.n[(n + 1):(3 * (n + 1))] * (m[(n + 1):(3 * (n + 1))] * [1, 0.2, 0.3])).sum() < 0:
        g.n = -g.n; g.wind_up()
    q.add(g, "metal", off=0, both=False); q.add([sweep([(sx * 0.24, 0.24, sz * 0.5), (sx * 0.3, 0.1, sz * 0.55), (sx * 0.27, 0.0, sz * 0.6)], tube_profile(0.03, 4), OCHRE * 0.7) for sx in (-1, 1) for sz in (-1, 1)] + [pole((0, 0.6, -0.72), (0, 0.78, -0.7), 0.016, OCHRE, segs=1, sides=5), pole((-0.1, 0.77, -0.7), (0.1, 0.77, -0.7), 0.014, OCHRE, segs=1, sides=5)], "metal")
    if fill is not None:
        q.add(prism(ring(0.72, 0.325, 0)[:n, [0, 2]], 0.44, 0.5), "metal", fill, off=0)
    if hard:
        q.block(-0.37, 0.37, 0.0, 0.6, -0.78, 0.78, "metal")
    return q


def crate(f, h, x, y, z, s=1.0, yaw=0.0, words=None):
    """What a bath tub travels in: it leans as the ship leans."""
    q = f.on(x, y, z, yaw); k = s / 2; q.add(slab(-k + 0.02, k - 0.02, 0.02, s - 0.02, -k + 0.02, k - 0.02), "planks", h.tone(WOOD3, 0.06), along=(0, 1, 0)); t = 0.05; w = 0.12; g = []
    for sx in (-1, 1):
        for sz in (-1, 1):
            g.append(stick((sx * (k - w / 2 + 0.01), 0, sz * (k - t / 2 + 0.01)), (sx * (k - w / 2 + 0.01), s, sz * (k - t / 2 + 0.01)), w, t, h.tone(WOOD, 0.05), up=(0, 0, 1))); g.append(stick((sx * (k - t / 2 + 0.01), 0, sz * (k - w / 2 + 0.01)), (sx * (k - t / 2 + 0.01), s, sz * (k - w / 2 + 0.01)), t, w, h.tone(WOOD, 0.05), up=(0, 0, 1)))
        for yy in (w / 2, s - w / 2):
            g.append(stick((-k + w, yy, sx * (k - t / 2 + 0.01)), (k - w, yy, sx * (k - t / 2 + 0.01)), t, w, h.tone(WOOD, 0.05))); g.append(stick((sx * (k - t / 2 + 0.01), yy, -k + w), (sx * (k - t / 2 + 0.01), yy, k - w), t, w, h.tone(WOOD, 0.05)))
    q.add(g, "timber"); q.block(-k, k, 0, s, -k, k)
    if words:
        text(q.on(0, 0, k - 0.02), words, (0, s * 0.42, 0), s * 0.16, NAVY, "painted")
    return q


def palm(f, h, path, r=0.17, leaves=12, size=1.0, nuts=True, hard=True, line=False, tint=lin("#93b356"), foot=1.5):
    """A palm along a path of its trunk. Trunk ringed, crown of leaves that hang by their own weight."""
    P = np.asarray(path, float); s = np.linspace(0, 1, len(P)); m = 13; u = np.linspace(0, 1, m); Q = np.stack([np.interp(u, s, P[:, i]) for i in range(3)], 1)
    for _ in range(2):
        Q[1:-1] = (Q[:-2] + 2 * Q[1:-1] + Q[2:]) / 4
    f.add(sweep(Q, tube_profile(r, 9), np.where((np.arange(m) % 2)[:, None], np.array([[0.9, 0.86, 0.78]]), np.array([[0.72, 0.68, 0.6]])), scale=np.interp(u, [0, 0.08, 0.2, 1], [foot, 1.2, 1.0, 0.72])), "bark", along=(0, 1, 0), longest=1.2, small=False)
    if hard:
        for a, b in zip(Q[::2], Q[2::2]):
            e = unit(b - a); x = unit(np.cross((0, 0, 1) if abs(e[2]) < 0.9 else (1, 0, 0), e)); y = np.cross(e, x); w = r * 1.0; g = Geo(np.concatenate([[c + (x * i + y * j) * w for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for c in (a - e * 0.05, b + e * 0.05)]), [(0, 3, 2), (0, 2, 1), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)], (0, 1, 0), (1, 1, 1)); fn = np.cross(g.p[g.t[:, 1]] - g.p[g.t[:, 0]], g.p[g.t[:, 2]] - g.p[g.t[:, 0]]); c_ = g.p.mean(0); bad = (fn * (g.p[g.t].mean(1) - c_)).sum(1) < 0; g.t[bad] = g.t[bad][:, ::-1]; f.hard(g, "wood")
    top = Q[-1]; f.add(lathe([(0, -0.35), (r * 0.8, -0.3), (r * 1.15, 0.0), (r * 0.7, 0.3), (0, 0.36)], 9, lin("#8a7a4c")).at(*top), "bark")
    for i in range(leaves):   # three rings of leaves: the young ones up, the old ones down
        a = i * 2.39996 + h.u(-0.15, 0.15); k = i / leaves; up = 0.95 - 1.5 * k + h.u(-0.1, 0.1); L = 2.83 * size * h.u(0.85, 1.12) * (0.8 + 0.4 * math.sin(math.pi * min(1, k + 0.2))); n = 6; W_ = 0.62 * size; t = np.linspace(0, 1, n); el = up - 1.75 * t ** 1.4 * (0.6 + 0.5 * k); step = L / (n - 1); pts = [np.zeros(3)]
        for j in range(1, n):
            e = (el[j - 1] + el[j]) / 2; pts.append(pts[-1] + step * np.array([math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e)]))
        pts = np.array(pts) + top + [0, 0.15, 0]; sd = np.array([math.cos(a), 0, -math.sin(a)]); u0, v0, u1, v1 = CUT["palm_leaf"][:4]; c = np.clip(tint * h.u(0.8, 1.15) * np.array([1 + 0.25 * k, 1, 1]), 0, 1); rows = []; uv = []
        for j in range(n):
            w = W_ * (0.5 + 0.6 * math.sin(math.pi * min(1, 0.12 + t[j] * 0.85))); dn = np.array([0, -0.32 * w, 0]); rows += [pts[j] - sd * w + dn, pts[j], pts[j] + sd * w + dn]; v = v0 + (v1 - v0) * (0.02 + 0.97 * t[j]); uv += [(u0, v), ((u0 + u1) / 2, v), (u1, v)]
        T = [q for j in range(n - 1) for b in (0, 1) for q in ((3 * j + b, 3 * j + b + 1, 3 * j + b + 4), (3 * j + b, 3 * j + b + 4, 3 * j + b + 3))]; rows = np.array(rows); nn = np.tile(np.array([0.0, 1, 0]), (len(rows), 1)) + (rows - top) * 0.12; g = Geo(rows, T, unit(nn), c); g.uv = np.array(uv); f.own(g, "cloth", mat="cut", both=True, sway=0.35, small=False)
    if nuts:
        f.add([lathe([(0, -0.13), (0.09, -0.09), (0.12, 0), (0.09, 0.1), (0, 0.13)], 8, h.tone(lin("#8c8a3a") if i % 3 else lin("#b98a3a"), 0.08), crease=80).at(*(top + [math.sin(i * 1.9) * 0.24, -0.28 - 0.06 * (i % 2), math.cos(i * 1.9) * 0.24])) for i in range(6)], "painted")
    if line:
        f.line("pole", Q[0] + [0, 0.2, 0], Q[-1] - [0, 0.2, 0])
    return Q


# ======================================================================
# Vraket: M/S Sigrid, 38 m, bath tubs
# ======================================================================
SHIPYAW = math.radians(118.0); KEEL, DK, FC, BD, WR = -1.9, 3.4, 5.6, 5.85, 8.3   # keel, deck, forecastle, boat deck, wheelhouse roof
HULLTEAL = lin("#4f8f8b"); FOULRED = lin("#7b3a2c"); CREAM = lin("#ece0c4")


def deck_half(z):
    z = np.asarray(z, float); b = np.clip((z - 7.5) / 11.5, 0, 1); s = np.clip((-12.5 - z) / 6.5, 0, 1); return 4.0 * np.clip(1 - b ** 2.3, 0, 1) ** 0.8 * np.clip(1 - s ** 2.6, 0, 1) ** 0.55


def side_at(z, y, off=0.0):
    """A point of her side, half her width out: z along her keel, y over her waterline."""
    z, y = np.broadcast_arrays(np.asarray(z, float), np.asarray(y, float)); s = np.clip((y - KEEL) / (DK - KEEL), 0, 1.6); mid = np.clip(s / 0.24, 0, 1) ** 0.42; bow = np.clip(s, 0, 1.25) ** 0.85; st = np.clip((s - 0.10) / 0.62, 0, 1) ** 0.7
    k = smooth(6.5, 17.5, z); g = mid + (bow - mid) * k; k = smooth(-10.5, -18.0, z); g = g + (st - g) * k; x = np.maximum(deck_half(z) * g + off, 0.015); zz = z + 1.5 * np.clip((y - KEEL) / (DK - KEEL), 0, 1.5) * smooth(9, 19, z) - 0.7 * s * smooth(-13, -19, z); return np.stack([x, y, zz], -1)


def shiprust(p, base, amount, sd, h):
    q = p.copy(); q[..., 0] = sd; z, y = p[..., 2], p[..., 1]; s = sd * 9.0
    patch = fbm(np.stack([z * 0.42, y * 0.55, s + z * 0], -1), 4, 3); run = vnoise(np.stack([z * 2.6, y * 0.22, s + z * 0], -1), 8); fine = vnoise(np.stack([z * 1.7, y * 1.9, s + z * 0], -1), 12)
    k = np.clip(smooth(-0.34, 0.30, patch + 0.42 * run + amount - 0.35), 0, 1); r = mix(mix(RUST2, RUST, np.clip(0.55 + 0.9 * fine, 0, 1)), RUST3, np.clip(run * 0.7 + 0.12, 0, 0.75)); c = mix(base * (0.92 + 0.12 * fine[..., None]), r, k)
    return mix(c, mix(WEED, SLIME, 0.4) * 0.9, (smooth(0.65, 0.12, y + 0.18 * run) * 0.85)[..., None])


def shell(f, h, sd, z0, z1, whole, strakes, gates=()):
    """Her side between z0 and z1, plate by plate: each three metres long, each lapped over the one below, each rusted by itself. whole(z, y): how far from the nearest hole."""
    for i, (y0, y1, off, base) in enumerate(strakes):
        ends = [z0] + [q for q in np.arange(z0 + 2.9 * ((i * 0.618) % 1) + 0.4, z1 - 0.7, 2.9)] + [z1]
        for a, b in zip(ends, ends[1:]):
            if any(g[0] == sd and a < g[2] - 0.01 and b > g[1] + 0.01 for g in gates) and y0 >= DK - 0.05:
                cuts = [(a, b)]
                for g in gates:
                    if g[0] == sd:
                        cuts = [c for x, y in cuts for c in ((x, min(y, g[1])), (max(x, g[2]), y)) if c[1] - c[0] > 0.08]
            else:
                cuts = [(a, b)]
            for a_, b_ in cuts:
                nz, ny = max(3, int(round((b_ - a_) / 0.52)) + 1), 3; Z, Y = np.meshgrid(np.linspace(a_ - 0.02, b_, nz), np.linspace(y0, y1, ny), indexing="ij"); lift = off + 0.03 * (np.arange(ny) == 0) + h.g(0.012) + (np.arange(nz) == 0)[:, None] * 0.02; lift = np.broadcast_to(lift, Z.shape).copy(); lift[1:-1, 1] -= h.u(0.01, 0.05); p = side_at(Z, Y, lift); F_ = whole(Z, Y); c = shiprust(p, base, 0.30 + h.g(0.2) + 0.25 * smooth(1.6, 0.4, F_), sd, h) * (1 + h.g(0.08)); c = mix(c, RUST2 * 0.7, smooth(0.45, 0.0, F_)[..., None] * 0.7); p[..., 0] *= sd
                if F_.max() <= 0:
                    continue
                g = bitten(p, F_, np.clip(c, 0, 1), "metal", p * [1, 0, 0]); f.add(g, "metal", along=(0, 1, 0), both=True, small=False)
                if F_.min() < 0:
                    t = torn(h, g, F_, np.array([sd, 0.0, 0.0])); f.add(t, "metal", RUST2 * 1.1, both=True) if t is not None and flat(t) else None


def ribs(f, h, zs, y1, whole, r=0.075):
    for z in zs:
        for sd in (-1, 1):
            y = np.array([KEEL + 0.05, KEEL + 0.5, KEEL + 1.4, y1]); p = side_at(np.full(4, z), y, -0.13); p[:, 2] = z; p[:, 0] *= sd; f.add(sweep(p, tube_profile(0.1, 4, turn=math.pi / 4), h.tone(mix(RUST2, RUST, h.u(0, 0.8)), 0.08), up=(0, 0, 1)), "metal", along=(0, 1, 0))
        w = float(deck_half(z)) * 0.93; f.add(stick((-w, KEEL + 0.18, z), (w, KEEL + 0.18, z), 0.1, 0.3, h.tone(RUST2, 0.1)), "metal")


def ship_sides(f, sd, nodes, y1, skip=()):
    """What her side is to him: flat plates from node to node. skip: (z0, z1, y0, y1) is open."""
    for a, b in zip(nodes, nodes[1:]):
        m = (a + b) / 2; bands = [(KEEL + 0.5, y1)]
        for z0, z1, lo, hi in skip:
            if z0 - 0.01 <= m <= z1 + 0.01:
                bands = [q for u, v in bands for q in ((u, min(v, lo)), (max(u, hi), v)) if q[1] - q[0] > 0.08]
        for lo, hi in bands:
            A, B, C, E = (side_at(z, y) * [sd, 1, 1] for z, y in ((a, lo), (b, lo), (b, hi), (a, hi))); q = [A, B, C, E]; n = np.cross(B - A, E - A); q = q if n[0] * sd > 0 else [B, A, E, C]; f.hard(plate(*q, 0.13), "metal")


def runs(f, h, x0, x1, y, n, base, long=1.0):
    """Rust that has run down a wall from whatever is bolted to it."""
    g = []
    for x in h.u(x0, x1, n):
        w, L = h.u(0.02, 0.07), h.u(0.25, 1.0) * long; q = np.array([[(x - w, y, 0.006), (x + w, y, 0.006)], [(x - w * 0.9, y - L * 0.5, 0.006), (x + w * 0.9, y - L * 0.5, 0.006)], [(x - w * 0.5, y - L, 0.006), (x + w * 0.5, y - L, 0.006)]]); c = np.array([mix(RUST2, RUST, 0.5), mix(RUST, base, 0.35), mix(RUST3, base, 0.85)]); g.append(sheet(q, np.repeat(c[:, None], 2, 1)))
        if g[-1].n[0, 2] < 0:
            g[-1].n = -g[-1].n; g[-1].wind_up()
    f.add(g, "metal", off=0, small=True)


def porthole(f, x, y, r=0.19, open_=False):
    f.add(lathe([(r * 0.92, 0.0), (r * 0.96, 0.04), (r * 1.25, 0.045), (r * 1.4, 0.0)], 14, RUST3, crease=35).xf(RX(math.pi / 2), (x, y, 0)), "metal", OCHRE); f.add(lathe([(0, 0.012), (r * 0.95, 0.012)], 14, (1, 1, 1)).xf(RX(math.pi / 2), (x, y, 0)), "metal", lin("#1f2c2e"), glow=0.0)


def ship_deck(f, h, z0, z1, x0, x1, y, whole=None, tint=lin("#7d8f86"), under=True, hard=True, amount=0.45):
    """Steel deck between z0 and z1, from x0(z) to x1(z)."""
    nz = max(2, int(round((z1 - z0) / 0.6)) + 1); Z = np.linspace(z0, z1, nz); a, b = x0(Z), x1(Z); nx = max(2, int(round(float(np.max(b - a)) / 0.7)) + 1); T = np.linspace(0, 1, nx); X = a[:, None] + (b - a)[:, None] * T; p = np.stack([X, np.full_like(X, y), np.repeat(Z[:, None], nx, 1)], -1); q = np.stack([p[..., 1] * 0, p[..., 0] * 0.8, p[..., 2] * 0.9], -1); patch = fbm(q + [0, 7, 0], 4, 17); k = np.clip(smooth(-0.3, 0.28, patch + amount - 0.35), 0, 1); c = mix(np.asarray(tint) * np.ones(3), mix(RUST2, RUST3, np.clip(0.5 + patch, 0, 1) * 0.75), k)
    F_ = np.ones(X.shape) if whole is None else whole(X, p[..., 2]); g = bitten(p, F_, c, "metal", np.broadcast_to([0.0, 1, 0], p.shape)); f.add(g, "metal", both=True, small=False, along=(0, 0, 1), off=0)
    if under:
        n = int((z1 - z0) / 1.2)
        for i in range(n + 1):
            zz = z0 + (z1 - z0) * (i + 0.3) / (n + 1); xa, xb = float(np.interp(zz, Z, a)), float(np.interp(zz, Z, b)); f.add(beam((xa, y - 0.12, zz), (xb, y - 0.12, zz), 0.07, 0.2, h.tone(RUST2, 0.1)), "metal")
    if hard:
        m = max(1, int(round((z1 - z0) / 3.0))); e = np.linspace(z0, z1, m + 1)
        for u, v in zip(e, e[1:]):
            q = [(float(np.interp(s, Z, w)), s) for w, s in ((a, u), (b, u), (b, v), (a, v))]; f.hard(prism(q, y - 0.16, y), "metal")


def wreck_():
    h = Hand(61); S = W.on(318.0, 0.0, 352.0, SHIPYAW); FA = S.on(0.3, 0.1, 0.4, 0, RY(0.10) @ RX(math.radians(2.6)) @ RZ(math.radians(-9.0))); AF = S.on(0, 0, 0, 0, RX(math.radians(-0.8)) @ RZ(math.radians(-12.0)))
    noise = lambda z, y, s: fbm(np.stack([z * 0.62, y * 0.8, z * 0 + s], -1), 3, 31) + 0.45 * vnoise(np.stack([z * 1.9, y * 1.7, z * 0 + s], -1), 33)
    holes = lambda z, y, L: np.min([(np.sqrt(((z - a) / rz) ** 2 + ((y - b) / ry) ** 2) - 1) * min(rz, ry) for a, b, rz, ry in L] + [z * 0 + 9.0], axis=0)
    fore = lambda sd: (lambda z, y: np.minimum(z - (3.9 + 0.8 * np.sin(y * 1.5 + sd)) + 0.9 * noise(z, y, sd * 4), holes(z, y, [(7.6, 0.75, 1.6, 1.35)] if sd > 0 else [(13.4, 1.2, 0.8, 0.55), (6.4, 2.3, 0.7, 0.4)]) + 0.35 * noise(z, y, sd * 7)))
    aft = lambda sd: (lambda z, y: np.minimum((1.5 + 0.8 * np.sin(y * 1.4 + 2 * sd)) - z + 0.9 * noise(z, y, sd * 5), holes(z, y, [(-15.2, 1.0, 0.7, 0.5)] if sd > 0 else [(-3.4, 0.9, 1.3, 0.9), (-11.0, 1.9, 0.55, 0.35)]) + 0.35 * noise(z, y, sd * 9)))
    low = [(KEEL, -0.9, 0.0, FOULRED), (-0.95, -0.1, 0.01, FOULRED), (-0.12, 0.62, 0.02, FOULRED), (0.6, 1.36, 0.03, HULLTEAL), (1.34, 2.08, 0.02, HULLTEAL), (2.06, 2.78, 0.03, HULLTEAL), (2.76, 3.42, 0.02, HULLTEAL)]
    gf = [(1, 12.2, 13.3)]; ga = [(-1, -5.0, -3.8), (1, -16.6, -15.8)]
    for sd in (-1, 1):
        shell(FA, h, sd, 2.4, 19.0, fore(sd), low); shell(FA, h, sd, 2.6, 11.7, fore(sd), [(3.4, 4.36, 0.03, CREAM)]); shell(FA, h, sd, 11.7, 19.0, lambda z, y: z * 0 + 9, [(3.4, 4.36, 0.03, CREAM), (4.34, 5.62, 0.02, CREAM)]); shell(FA, h, sd, 11.7, 19.0, lambda z, y: z * 0 + 9, [(5.6, 6.35, 0.03, CREAM)], gf)
        shell(AF, h, sd, -19.0, 2.6, aft(sd), low); shell(AF, h, sd, -19.0, 2.6, aft(sd), [(3.4, 4.36, 0.03, CREAM)], ga)
    ribs(FA, h, np.arange(2.9, 11.4, 1.15), DK, None); ribs(AF, h, np.arange(-6.0, 2.6, 1.15), DK, None)
    # rails: a cap on her bulwarks
    for f, z0, z1, y, gates in ((FA, 4.4, 11.6, 4.38, ()), (FA, 11.75, 18.95, 6.37, gf), (AF, -18.95, 1.0, 4.38, ga)):
        for sd in (-1, 1):
            cuts = [(z0, z1)]
            for g in gates:
                if g[0] == sd:
                    cuts = [c for a, b in cuts for c in ((a, g[1]), (g[2], b))]
            for a, b in cuts:
                n = max(3, int((b - a) / 0.9)); zz = np.linspace(a, b, n); p = side_at(zz, np.full(n, y - 0.03), -0.03) * [sd, 1, 1]; f.add(sweep(p, box_profile(0.15, 0.06, 0.015), np.array([mix(CREAM, RUST, h.u(0.1, 0.8)) for _ in range(n)]), up=(0, 1, 0)), "metal"); q = side_at(zz[1:-1], np.full(n - 2, y - 0.75), -0.06) * [sd, 1, 1]; f.add([beam(u + [-sd * 0.22, 0, 0], v + [-sd * 0.02, 0, 0], 0.03, 0.05, h.tone(mix(CREAM, RUST2, 0.6), 0.08)) for u, v in zip(q, p[1:-1])], "metal")
    ship_sides(FA, 1, [4.4, 6.1, 9.1, 11.7, 14.2, 16.6, 18.4, 19.0], 4.38, [(6.1, 9.1, -0.7, 2.1)]); ship_sides(FA, -1, [4.4, 7.5, 11.7, 14.2, 16.6, 18.4, 19.0], 4.38); ship_sides(AF, 1, [-19.0, -18.5, -17.2, -16.6, -15.8, -12.5, -6.5, -2.0, 1.0], 4.38, [(-16.6, -15.8, DK, 9)]); ship_sides(AF, -1, [-19.0, -18.5, -17.2, -15.5, -12.5, -6.5, -5.0, -3.8, -2.0, 1.0], 4.38, [(-5.0, -3.8, DK, 9)])
    # ------------------------------------------------ the fore half
    wd = lambda z: deck_half(z) - 0.02; H = 2.3; broke = lambda x, z: z - (4.5 + 0.5 * np.sin(x * 1.7)) + 0.5 * noise(z, x, 2)
    for sd in (-1, 1):
        ship_deck(FA, h, 3.6, 5.3, (lambda z: -wd(z)) if sd < 0 else (lambda z: z * 0), (lambda z: z * 0) if sd < 0 else wd, DK, broke, hard=False)
        ship_deck(FA, h, 5.3, 10.9, (lambda z: -wd(z)) if sd < 0 else (lambda z: z * 0 + H), (lambda z: z * 0 - H) if sd < 0 else wd, DK)
    FA.hard(prism([(-3.9, 4.6), (3.9, 4.6), (3.9, 5.3), (-3.9, 5.3)], DK - 0.16, DK), "metal"); ship_deck(FA, h, 10.9, 16.0, lambda z: -wd(z), wd, DK)
    y = 0.9; FA.add(boards(h, -3.5, 3.5, 3.3, 11.3, y, "z", 0.24, 0.06, cols=(WOOD2, WOODOLD, WOOD), new=0.0), "timber", along=(0, 0, 1), longest=3.0); FA.block(-3.6, 3.6, y - 0.4, y, 3.6, 11.3); FA.add([slab(-3.2, 3.2, KEEL + 0.3, DK - 0.06, 11.3, 11.36, mix(RUST2, CREAM, 0.15))], "metal", off=0); FA.block(-3.9, 3.9, KEEL, DK - 0.1, 11.28, 11.42, "metal")
    coam = lambda f, z0, z1: (f.add([beam((-H, DK + 0.36, z0), (H, DK + 0.36, z0), 0.09, 0.76, h.tone(mix(RUST, CREAM, 0.5), 0.06), up=(0, 1, 0)), beam((-H, DK + 0.36, z1), (H, DK + 0.36, z1), 0.09, 0.76, h.tone(mix(RUST, CREAM, 0.3), 0.06), up=(0, 1, 0)), beam((-H, DK + 0.36, z0), (-H, DK + 0.36, z1), 0.09, 0.76, h.tone(mix(RUST, CREAM, 0.4), 0.06), up=(0, 1, 0)), beam((H, DK + 0.36, z0), (H, DK + 0.36, z1), 0.09, 0.76, h.tone(mix(RUST, CREAM, 0.6), 0.06), up=(0, 1, 0))] + [beam((sx * (H + 0.02), DK + 0.76, z0 - 0.05), (sx * (H + 0.02), DK + 0.76, z1 + 0.05), 0.2, 0.05, mix(RUST2, CREAM, 0.35)) for sx in (-1, 1)] + [beam((-H, DK + 0.76, z), (H, DK + 0.76, z), 0.2, 0.05, mix(RUST2, CREAM, 0.35)) for z in (z0 - 0.02, z1 + 0.02)], "metal"), [f.block(a, b, DK - 0.3, DK + 0.78, c, e, "metal") for a, b, c, e in ((-H - 0.09, H + 0.09, z0 - 0.1, z0 + 0.06), (-H - 0.09, H + 0.09, z1 - 0.06, z1 + 0.1), (-H - 0.09, -H + 0.06, z0, z1), (H - 0.06, H + 0.09, z0, z1))])
    coam(FA, 5.3, 10.9)
    for z in (7.2, 9.0):   # beams over the hold: one can walk them
        FA.add([beam((-H, DK + 0.62, z), (H, DK + 0.62, z), 0.06, 0.3, h.tone(RUST, 0.08)), beam((-H, DK + 0.76, z), (H, DK + 0.76, z), 0.24, 0.04, h.tone(mix(RUST, CREAM, 0.2), 0.08))], "metal"); FA.block(-H, H, DK + 0.5, DK + 0.78, z - 0.12, z + 0.12, "metal")
    FA.add([board((-H - 0.05, DK + 0.82, 9.25 + i * 0.56 + h.g(0.02)), (H + 0.05, DK + 0.82, 9.25 + i * 0.56 + h.g(0.03)), 0.53, 0.07, h.tone(WOOD3, 0.08)) for i in range(3)], "timber", along=(1, 0, 0)); FA.block(-H - 0.05, H + 0.05, DK + 0.7, DK + 0.855, 8.97, 10.68)
    # the forecastle, with the bosun's store under it
    ring = [(float(side_at(z, FC)[0]) - 0.03, float(side_at(z, FC)[2])) for z in np.linspace(11.75, 18.9, 9)]; rg = ring + [(-x, z) for x, z in reversed(ring)]; FA.add(boards(h, -3.55, 3.55, 11.7, 12.9, FC, "x", 0.19, 0.05, cols=(WOOD3, WOOD, WOOD2)), "timber", along=(1, 0, 0)); zz = np.arange(12.9, 20.0, 0.19)
    g = []
    for z in zz:
        w = float(np.interp(z + 0.09, [q[1] for q in ring], [q[0] for q in ring], right=-1)); g += [plank((-w, FC - 0.025, z + 0.095), (w, FC - 0.025, z + 0.095), 0.178, 0.05, wood(h))] if w > 0.15 else []
    FA.add(g, "timber", along=(1, 0, 0)); FA.hard(prism(rg, FC - 0.18, FC), "wood")
    fr = FA.on(0, 0, 11.72, math.pi); w = float(deck_half(11.7)) - 0.04; ho = [(-0.55, 0.45, DK, DK + 1.9)]; wall(fr, -w, w, DK, FC - 0.05, 0.08, "metal", mix(CREAM, RUST3, 0.12), ho); casing(fr, h, ho, mix(CREAM, RUST2, 0.4), "metal", floor=DK, wide=0.07); runs(fr, h, -w + 0.2, w - 0.2, FC - 0.1, 12, CREAM); porthole(fr, -1.7, DK + 1.45); porthole(fr, 1.7, DK + 1.45); FA.add(slab(-w, w, DK, FC - 0.1, 15.9, 15.96), "metal", mix(CREAM, RUST2, 0.6), off=0); FA.block(-w, w, DK, FC, 15.9, 16.0, "metal")
    dr = fr.on(-0.55, 0, 0.03, -2.2); dr.add([slab(0.02, 0.98, DK + 0.08, DK + 1.84, -0.03, 0.02)], "metal", mix(TEAL, RUST2, 0.35), off=0); dr.block(0.02, 0.98, DK + 0.06, DK + 1.85, -0.03, 0.02, "metal")
    for i, (x, z, a) in enumerate(((-2.0, 13.4, 0.4), (1.9, 13.2, -0.2))):
        FA.put(("rope_coil", "barrel")[i], (x, DK, z), a)
    FA.put("lantern_hang", (0.4, FC - 0.25, 12.9), 0); FA.lamp((0.4, FC - 0.7, 12.9), power=1.0)
    ladder(FA.on(1.9, 0, 11.7, math.pi), h, DK, FC, over=0.75, iron=True)
    # windlass, bollards, the anchor on its chain
    q = FA.on(0, FC, 15.0); q.add([lathe([(0, -0.95), (0.18, -0.95), (0.3, -0.8), (0.17, -0.65), (0.17, -0.3), (0.32, -0.22), (0.32, 0.22), (0.17, 0.3), (0.17, 0.65), (0.3, 0.8), (0.18, 0.95), (0, 0.95)], 12, RUST, crease=30).xf(RZ(math.pi / 2), (0, 0.55, 0))] + [beam((x, 0, 0), (x, 0.62, 0), 0.12, 0.5, h.tone(RUST2, 0.08), ch=0.02) for x in (-0.48, 0.48)] + [lathe([(0.0, -0.05), (0.42, -0.05), (0.42, 0.05), (0, 0.05)], 16, RUST3, crease=30).xf(RZ(math.pi / 2), (0.62, 0.55, 0))], "metal"); q.block(-0.95, 0.95, 0, 0.85, -0.32, 0.32, "metal")
    for x, z in ((-1.7, 16.4), (1.7, 16.4), (-2.3, 13.0)):
        b = FA.on(x, FC, z); b.add([lathe([(0.0, 0), (0.17, 0), (0.12, 0.08), (0.12, 0.36), (0.18, 0.42), (0.15, 0.5), (0, 0.52)], 10, RUST2, crease=30).at(0, 0, zz) for zz in (-0.26, 0.26)] + [slab(-0.2, 0.2, 0, 0.05, -0.5, 0.5, RUST2)], "metal"); b.block(-0.16, 0.16, 0, 0.5, -0.42, 0.42, "metal")
    cz = 12.75; e = side_at(cz, FC); E_ = FA.p((e[0], FC, cz)); out = S.way((1, 0, 0)); cat = E_ + out * 0.32 + [0, 1.0, 0]; back = FA.p((e[0] - 1.6, FC + 0.12, cz))   # the chain hangs close by her side: from the roller he steps across
    for o in (0.62, -0.62):
        W.add(beam(back + S.way((0, 0, o)), cat + S.way((0, 0, o * 0.1)), 0.16, 0.2, h.tone(RUST, 0.05), ch=0.02), "metal")
    W.add(lathe([(0, -0.09), (0.2, -0.09), (0.12, 0), (0.2, 0.09), (0, 0.09)], 12, RUST3, crease=30).xf(RX(math.pi / 2)).xf(RY(SHIPYAW), cat), "metal")
    lo = np.array([cat[0], -1.1, cat[2]]); W.add(chain([cat, lo], 0.05, mix(RUST, RUST3, 0.4), 0.17), "metal", small=False); y1 = float(E_[1]); W.line("ladder", [cat[0], 1.0, cat[2]], [cat[0], y1 + 0.05, cat[2]], SHIPYAW - math.pi / 2); W.put("anchor", (lo[0], ground(lo[0], lo[2]) + 0.35, lo[2]), SHIPYAW + math.pi / 2)
    for sd in (-1, 1):   # her name
        p = side_at(14.6, 5.35); q_ = side_at(16.2, 5.35); a = math.atan2(q_[2] - p[2], q_[0] - p[0]); n_ = FA.on(sd * (p[0] + 0.07), 4.55, p[2] + 0.1, 0, RY(math.pi / 2 - (a - math.pi / 2) if sd > 0 else -(math.pi / 2 - (a - math.pi / 2)))); text(n_, "SIGRID", (0, 0, 0.05), 0.52, NAVY, "metal")
    # what she carried: four hundred bath tubs, packed in straw
    for x, z, a, lvl in ((-2.6, 9.6, 0, 0), (-1.75, 9.65, 0.03, 0), (-2.2, 9.6, 0.02, 1), (2.7, 10.2, 0.1, 0), (2.75, 5.2, 1.4, 0), (-2.9, 6.0, 0.2, 0)):
        tub(FA, h, (x, y + lvl * 0.63, z), a)
    FA.add([prism([(-3.3, 8.6), (-1.2, 8.7), (-1.0, 10.9), (-3.3, 11.0)], y, y + 0.05), prism([(1.9, 9.2), (3.3, 9.0), (3.3, 11.1), (2.0, 11.0)], y, y + 0.05)], "thatch", STRAW, off=0); crate(FA, h, 1.2, y, 10.4, 1.1, 0.1, "SIGRID"); crate(FA, h, -0.2, y, 10.6, 0.8, -0.1)
    b = FA.on(0.9, y, 7.6); wpath = [(0, -0.3, 0), (0.15, 1.5, -0.1), (0.1, 3.4, -0.2), (-0.35, 5.6, -0.3), (-1.0, 7.6, -0.5)]; palm(b, h, wpath, 0.15, 13, 1.0, line=True); FA.add(lathe([(1.5, 0), (1.1, 0.14), (0.5, 0.3), (0, 0.34)], 12, lin("#6b5a3d")).at(0.9, y, 7.6), "forest", off=0)
    for i in range(7):
        FA.cut(("fern", "grass_a", "flowers_a", "big_leaf")[i % 4], (0.9 + math.cos(i * 0.9) * 0.9, y + 0.12, 7.6 + math.sin(i * 0.9) * 0.9), i * 1.3, pin="foot", scale=0.8 + 0.1 * (i % 3), bow=0.1)
    # ------------------------------------------------ the after half
    brk = lambda x, z: (1.0 + 0.5 * np.sin(x * 1.5 + 1)) - z + 0.5 * noise(z, x, 5)
    for sd in (-1, 1):
        ship_deck(AF, h, 0.3, 2.0, (lambda z: -wd(z)) if sd < 0 else (lambda z: z * 0), (lambda z: z * 0) if sd < 0 else wd, DK, brk, hard=False); ship_deck(AF, h, -5.6, 0.3, (lambda z: -wd(z)) if sd < 0 else (lambda z: z * 0 + H), (lambda z: z * 0 - H) if sd < 0 else wd, DK)
    [AF.hard(prism([(a, 0.3), (b, 0.3), (b, 1.0), (a, 1.0)], DK - 0.16, DK), "metal", o) for a, b, o in ((-3.9, -1.7, 0), (-1.7, 1.7, SMOOTH), (1.7, 3.9, 0))]; ship_deck(AF, h, -18.6, -5.6, lambda z: -wd(z), wd, DK, under=False); coam(AF, -5.6, 0.3)
    AF.add([board((-H - 0.05, DK + 0.82, -5.35 + i * 0.56 + h.g(0.02)), (H + 0.05, DK + 0.82, -5.35 + i * 0.56 + h.g(0.03)), 0.53, 0.07, h.tone(WOOD3, 0.08)) for i in range(4)], "timber", along=(1, 0, 0)); AF.block(-H - 0.05, H + 0.05, DK + 0.7, DK + 0.855, -5.62, -3.4); AF.add([beam((-H, DK + 0.62, z), (H, DK + 0.62, z), 0.06, 0.3, h.tone(RUST, 0.08)) for z in (-3.45, -1.6)] + [beam((-H, DK + 0.76, -1.6), (H, DK + 0.76, -1.6), 0.24, 0.04, h.tone(mix(RUST, CREAM, 0.2), 0.08))], "metal"); AF.block(-H, H, DK + 0.5, DK + 0.78, -1.72, -1.48, "metal")
    AF.add(boards(h, -3.5, 3.5, -6.3, 2.0, y, "z", 0.24, 0.06, cols=(WOOD2, WOODOLD, WOOD), new=0.0), "timber", along=(0, 0, 1), longest=3.0); AF.block(-3.6, 3.6, y - 0.4, y, -6.4, 1.7); AF.add([slab(-3.4, 3.4, KEEL + 0.3, DK - 0.06, -6.46, -6.4, mix(RUST2, CREAM, 0.25))], "metal", off=0); AF.block(-3.9, 3.9, KEEL, DK - 0.1, -6.5, -6.38, "metal")
    for x, z, a, lvl in ((2.65, -5.3, 0, 0), (1.8, -5.3, 0.04, 0), (2.2, -5.25, 0, 1), (-2.7, -5.2, 0, 0), (-2.7, -3.4, 0.05, 0), (2.8, -0.6, 1.2, 0)):
        tub(AF, h, (x, y + lvl * 0.63, z), a)
    AF.add([prism([(1.2, -6.3), (3.3, -6.3), (3.3, -4.2), (1.3, -4.3)], y, y + 0.05), prism([(-3.3, -6.3), (-2.0, -6.3), (-2.1, -2.4), (-3.3, -2.3)], y, y + 0.05)], "thatch", STRAW, off=0); crate(AF, h, 0.9, y, -2.15, 1.0, 0.04, "BAD"); crate(AF, h, 0.9, y, -3.2, 1.0, -0.03); crate(AF, h, 0.92, y + 1.0, -3.22, 1.0, 0.05, "BAD"); crate(AF, h, -0.4, y, -5.6, 1.1, 0.06); crate(AF, h, 0.8, y, -5.7, 0.9, -0.05); AF.put("lantern_stand", (-1.6, y, -5.9), 0.0); AF.lamp((-1.6, y + 0.4, -5.9), power=1.1)
    # the house: mess below, wheelhouse on top
    zf, zb, X = -9.0, -16.4, 2.9; wallc = mix(CREAM, RUST3, 0.08); fh = AF.on(0, 0, zf); bh = AF.on(0, 0, zb, math.pi); dh = (DK, DK + 1.95)
    wall(fh, -X, X, DK, BD - 0.12, 0.08, "metal", wallc, [(-2.3, -1.4, *dh)]); wall(bh, -X, X, DK, BD - 0.12, 0.08, "metal", wallc, [(-0.45, 0.45, *dh)]); casing(fh, h, [(-2.3, -1.4, *dh)], mix(CREAM, RUST2, 0.4), "metal", 0.07, floor=DK); casing(bh, h, [(-0.45, 0.45, *dh)], mix(CREAM, RUST2, 0.4), "metal", 0.07, floor=DK); runs(fh, h, -X + 0.1, X - 0.1, BD - 0.2, 16, CREAM, 1.3); runs(bh, h, -X + 0.1, X - 0.1, BD - 0.2, 10, CREAM, 1.3); [porthole(fh, x, DK + 1.45, 0.2) for x in (-0.4, 0.9, 2.1)]
    for sd in (-1, 1):
        q = AF.on(sd * X, 0, (zf + zb) / 2, sd * math.pi / 2); L = (zf - zb) / 2; hs = [(-0.6, 0.3, *dh)] if sd > 0 else [(1.6, 2.5, *dh)]; wall(q, -L, L, DK, BD - 0.12, 0.08, "metal", wallc, hs); casing(q, h, hs, mix(CREAM, RUST2, 0.4), "metal", 0.07, floor=DK); runs(q, h, -L + 0.2, L - 0.2, BD - 0.2, 18, CREAM, 1.3); [porthole(q, x, DK + 1.45, 0.2) for x in ((-2.9, -1.7, 1.4, 2.7) if sd > 0 else (-2.8, -1.4, 0.2))]
    AF.add([slab(-X + 0.1, X - 0.1, DK + 0.012, DK + 0.03, zb + 0.1, zf - 0.1)], "azulejo", mix(WHITE, SEA, 0.25), off=0)
    for n_, x, z, a, tn in (("table_wood", 1.6, -11.2, 0.0, None), ("bench_wood", 1.6, -10.5, 0.0, None), ("stove", 2.2, -14.4, -math.pi / 2, None), ("bed", -2.0, -15.2, 0.0, None), ("shelf_goods_b", -1.2, -12.0, math.pi / 2, None), ("chair_wood", 1.4, -13.4, 0.7, CORAL), ("barrel_half", 0.6, -15.6, 0.0, None)):
        AF.put(n_, (x, DK + 0.03, z), a, tint=tn)
    AF.put("cups", (1.6, DK + 0.79, -11.2), 0.4); AF.put("lamp_hang", (1.4, BD - 0.2, -11.6), 0.0, 0.8); AF.lamp((1.4, BD - 0.9, -11.6), power=1.3)
    # boat deck: bleached boards, a rail with gaps
    x0, x1, z0, z1 = -3.85, 3.85, -17.3, -8.3; deck(AF, h, x0, x1, z0, z1, BD, "z", 0.19, joists=1.2, solid=0.16, low=0.12, cols=(WOOD3, WOOD, WOODNEW)); AF.add([pole((sx * 3.65, DK, z), (sx * 3.65, BD - 0.1, z), 0.05, h.tone(mix(CREAM, RUST, 0.4), 0.06), segs=1, sides=7) for sx in (-1, 1) for z in (-8.5, -11.4, -14.3, -17.1)], "metal"); [AF.block(sx * 3.65 - 0.05, sx * 3.65 + 0.05, DK, BD - 0.1, z - 0.05, z + 0.05, "metal") for sx in (-1, 1) for z in (-8.5, -11.4, -14.3, -17.1)]
    c = mix(CREAM, RUST3, 0.25); rail(AF, h, [(3.75, -13.3), (3.75, -17.2), (-1.6, -17.2)], BD, 1.0, 1.5, c, kind="iron"); rail(AF, h, [(-2.2, -18.4), (-3.75, -18.4), (-3.75, -15.9)], BD, 1.0, 1.5, c, kind="iron"); deck(AF, h, x0, -2.1, -18.5, z0, BD, "z", 0.19, joists=1.1, solid=0.16, low=0.12, cols=(WOOD3, WOOD, WOODNEW)); AF.add(pole((-3.1, DK, -18.35), (-3.1, BD - 0.1, -18.35), 0.05, h.tone(mix(CREAM, RUST, 0.4), 0.06), segs=1, sides=7), "metal"); rail(AF, h, [(-3.75, -10.5), (-3.75, -8.4), (-1.3, -8.4)], BD, 1.0, 1.5, c, kind="iron"); rail(AF, h, [(1.3, -8.4), (3.75, -8.4), (3.75, -11.9)], BD, 1.0, 1.5, c, kind="iron")
    ladder(AF.on(0.6, 0, -8.28), h, DK, BD, over=0.8, iron=True); ladder(AF.on(float(side_at(-12.6, 4.3)[0]) + 0.04, 0, -12.6, math.pi / 2), h, -0.3, BD, over=0.8, iron=True, stand=0.12); ladder(AF.on(-2.08, 0, -17.9, math.pi / 2), h, DK, BD, over=0.8, iron=True)
    AF.add(slab(-2.17, -2.11, DK + 0.02, BD - 0.13, -18.26, -17.54), "metal", mix(CORAL, RUST2, 0.35), off=0); AF.block(-2.17, -2.11, DK, BD - 0.02, -18.26, -17.54, "metal")
    for x_, z_ in ((0.6, -8.38),):   # a plate behind each ladder: one's feet do not go through
        AF.add(slab(x_ - 0.36, x_ + 0.36, DK + 0.02, BD - 0.13, z_ - 0.03, z_ + 0.03), "metal", mix(CORAL, RUST2, 0.35), off=0); AF.block(x_ - 0.36, x_ + 0.36, DK, BD - 0.02, z_ - 0.03, z_ + 0.03, "metal")
    AF.add(slab(-2.75, -1.55, DK, DK + 0.62, -17.08, -16.5, mix(CORAL, WHITE, 0.15)), "painted"); AF.add(slab(-2.79, -1.51, DK + 0.62, DK + 0.68, -17.12, -16.48, mix(WHITE, RUST3, 0.1)), "painted"); AF.block(-2.79, -1.51, DK, DK + 0.68, -17.12, -16.48)   # life jackets; it also closes the slot between ladder and wall
    wf, wb, wx = -9.08, -12.9, 2.3; wh = {"front": AF.on(0, 0, wf), "back": AF.on(0, 0, wb, math.pi), "right": AF.on(wx, 0, (wf + wb) / 2, math.pi / 2), "left": AF.on(-wx, 0, (wf + wb) / 2, -math.pi / 2)}; hs = {"front": [(-2.0, -0.75, BD + 0.95, BD + 1.85), (-0.55, 0.55, BD + 0.95, BD + 1.85), (0.75, 2.0, BD + 0.95, BD + 1.85)], "right": [(-0.4, 0.45, BD, BD + 1.9)], "left": [(-0.45, 0.4, BD, BD + 1.9)], "back": [(-1.7, -0.7, BD + 0.95, BD + 1.75), (0.7, 1.7, BD + 0.95, BD + 1.75)]}
    for k, q in wh.items():
        L = wx if k in ("front", "back") else (wf - wb) / 2 - 0.08; wall(q, -L, L, BD, WR - 0.1, 0.08, "painted", WHITE, hs[k], along=(0, 1, 0)); casing(q, h, hs[k], TEAL if k == "front" else mix(TEAL, RUST2, 0.2), "painted", 0.08, floor=BD); runs(q, h, -L + 0.1, L - 0.1, WR - 0.15, 7, WHITE, 0.8); glazed(q, h, [o for o in hs[k] if o[2] > BD + 0.5], 0.08, glow=0.25, bars=0)
    AF.block(-2.75, 2.75, WR - 0.6, WR, wf - 0.08, -9.0, "metal"); AF.block(-wx, wx, BD, WR - 0.5, wf - 0.08, -9.0, "metal")
    deck(AF, h, -2.75, 2.75, -13.3, -9.0, WR, "z", 0.2, joists=1.2, solid=0.18, low=0.1, cols=(WOOD3, WOOD, WOODNEW)); AF.add([pole((0, BD + 0.02, -10.7), (0, BD + 0.95, -10.55), 0.05, OCHRE, segs=1, sides=7), lathe([(0.40, -0.03), (0.45, 0), (0.40, 0.03), (0.37, 0), (0.40, -0.03)], 20, WOODNEW, crease=80).xf(RX(math.pi / 2 - 0.2), (0, BD + 1.12, -10.42))] + [pole((0, BD + 1.12, -10.42), (math.cos(a) * 0.55, BD + 1.12 + math.sin(a) * 0.55, -10.42 - math.sin(a) * 0.1), 0.018, WOODNEW, segs=1, sides=5) for a in np.arange(8) * TAU / 8], "painted"); AF.block(-0.3, 0.3, BD, BD + 1.0, -10.75, -10.4); AF.put("chair_wicker", (1.3, BD, -11.8), -0.6); AF.spot("vrak-rorhytt", "sit", (1.3, BD + 0.42, -11.8), -0.6, "captain, since nobody else has asked"); AF.put("barrel", (-1.85, BD, -9.6), 0.0)
    ladder(AF.on(-1.6, 0, -13.32, math.pi), h, BD, WR, over=0.6, iron=True); AF.put("crate_long", (-1.7, BD, -8.78), 0.0)
    # funnel: with somebody's garden in it
    q = AF.on(0.0, BD, -14.95, 0, RX(-0.10)); q.add(lathe([(0.95, 0), (0.9, 0.12), (0.86, 0.3), (0.86, 2.2), (0.86, 2.2), (0.86, 3.05), (0.86, 3.05), (0.86, 4.15), (0.93, 4.2), (0.93, 4.32), (0.8, 4.34), (0.76, 4.2), (0.76, 3.6)], 20, lambda p, a_: np.where((p[:, 1] > 3.04)[:, None], TAR * 3, np.where((p[:, 1] > 2.19)[:, None], CORAL, MUSTARD)) * (1 - 0.35 * smooth(-0.2, 0.5, fbm(np.stack([np.sin(a_ * 1.0) * 2, p[:, 1] * 0.7, np.cos(a_ * 1.0) * 2], -1), 3, 5)))[:, None], crease=30), "metal", small=False); q.hard(hexa(0, 0, 0.88, 0, 4.3, 8), "metal"); a = np.arange(9) * 0.7; [q.cut(("fern", "bougain_a", "leaves_a", "bougain_a")[i % 4], (math.cos(a[i]) * 0.55, 4.3, math.sin(a[i]) * 0.55), a[i], pin="foot", scale=1.1, lean=-0.55, bow=0.15, tint=(1, 1, 1) if i % 4 != 2 else lin("#7fae55")) for i in range(9)]; q.add([torus_ring for torus_ring in [lathe([(0.88, -0.03), (0.92, 0), (0.88, 0.03)], 20, WHITE).at(0, yy, 0) for yy in (2.2, 3.05)]], "metal")
    # a tub on the boat deck with the best view on the island
    tub(AF, h, (2.5, BD, -15.3), 0.35); AF.spot("vrak-badkar", "lie", (2.5, BD + 0.3, -15.3), 0.35 + math.pi, "The last of four hundred. Reserved."); AF.put("bucket", (1.7, BD, -15.6), 0.0); AF.put("towel_sea", (3.0, BD + 0.01, -16.6), 0.3)
    AF.put("deck_chair", (0.9, BD, -16.5), math.pi - 0.3); AF.put("lantern_stand", (-1.2, BD, -16.6), 0.0); AF.lamp((-1.2, BD + 0.4, -16.6), power=1.0)
    # her boat, still in its davits on the high side
    lb = AF.on(-4.35, BD + 0.55, -13.2, 0.0); n0 = len(PILES); hull(lb.on(0, 0, 0), h, 4.8, 1.7, 0.18, 0.42, 0.72, 0.66, 0.42, WHITE, WHITE, CORAL, transom=0.2, k=13, inner=WOODNEW, hard=False); del PILES[n0:]; lb.block(-0.8, 0.8, -0.4, 0.45, -1.9, 1.9); lb.add([board((-0.7, 0.36, z), (0.7, 0.36, z), 0.22, 0.03, wood(h)) for z in (-1.3, 0, 1.3)], "timber")
    for z in (-14.9, -11.5):
        AF.add(sweep([(-3.6, BD, z), (-3.6, BD + 1.9, z), (-3.75, BD + 2.45, z), (-4.1, BD + 2.7, z), (-4.35, BD + 2.6, z)], tube_profile(0.06, 8), h.tone(mix(CREAM, RUST, 0.5), 0.05)), "metal"); AF.block(-3.67, -3.53, BD, BD + 2.3, z - 0.07, z + 0.07, "metal"); AF.add(rope([(-4.35, BD + 2.6, z), (-4.35, BD + 1.1, z)], 0.02, ROPE, 5), "rope")
    # ------------------------------------------------ the mast, its nest, its arm out over the reef
    mz = -7.15; top = 15.4; nest = 12.4; AF.add([sweep([(0, DK, mz), (0, 9.0, mz), (0, top, mz)], tube_profile(0.17, 10), np.array([mix(RUST2, CREAM, 0.3), mix(OCHRE, RUST, 0.4), OCHRE]), scale=[1.15, 0.95, 0.5]), pole((-1.7, 11.3, mz), (1.7, 11.3, mz), 0.06, mix(CREAM, RUST, 0.4), segs=1, sides=7), lathe([(0, 0), (0.12, 0.03), (0.12, 0.12), (0, 0.16)], 8, CORAL).at(0, top, mz)], "metal", small=False); AF.hard(hexa(0, mz, 0.18, DK, top - 1.0, 6), "metal")
    n1 = AF.on(0, 0, 0); deck(n1, h, -1.45, 1.45, mz + 0.22, mz + 2.7, nest, "z", 0.2, joists=1.2, solid=0.16, low=0.12, cols=(WOOD3, WOOD, WOODNEW)); n1.add([pole((sx * 1.2, nest - 0.2, mz + 2.4), (sx * 0.12, nest - 2.2, mz + 0.1), 0.045, wood(h), segs=1, sides=6) for sx in (-1, 1)], "timber"); rail(n1, h, [(-0.95, mz + 0.27), (-1.4, mz + 0.27), (-1.4, mz + 2.65), (-0.5, mz + 2.65)], nest, 0.95, 1.2, WOOD3, kind="rope"); rail(n1, h, [(0.9, mz + 2.65), (1.4, mz + 2.65), (1.4, mz + 0.27), (0.95, mz + 0.27)], nest, 0.95, 1.2, WOOD3, kind="rope")
    ladder(AF.on(0.45, 0, mz + 0.14, math.pi), h, DK, nest, over=0.9, iron=True); AF.put("route_bell", (0, nest, mz + 1.35), 0.0); AF.lamp((0, nest + 2.1, mz + 1.35), power=1.4)
    tip = np.array([-8.4, 10.0, -3.2]); AF.add([sweep([(-0.25, DK + 1.5, mz + 0.2), tip * 0.5 + np.array([-0.12, (DK + 1.5) / 2, (mz + 0.2) / 2]), tip], tube_profile(0.12, 8), np.array([RUST2, mix(OCHRE, RUST, 0.3), OCHRE]), scale=[0.9, 1.15, 0.75])], "metal", small=False); AF.add([rope([tip, (0, top - 0.6, mz)], 0.016, IRON, 4), rope([tip, (-3.8, DK + 0.9, -9.5)], 0.013, IRON, 4), rope([tip, (-3.8, DK + 0.9, 0.0)], 0.013, IRON, 4)], "metal", small=False)
    a = AF.p(tip); b_ = a + [0, -5.9, 0]; W.add([rope([a, (a + b_) / 2 + [0.03, 0, 0.02], b_], 0.028, ROPE, 6), lathe([(0, -0.07), (0.07, -0.04), (0.09, 0.02), (0.05, 0.09), (0, 0.1)], 8, ROPE).at(*b_), lathe([(0, -0.07), (0.07, -0.04), (0.08, 0.02), (0.05, 0.09), (0, 0.1)], 8, ROPE).at(*(b_ + [0, 1.2, 0]))], "rope", small=False); W.line("swing", a, b_)
    # stays: from the mast's top to the bow, and one that is a way down
    bow = FA.p((0, FC + 2.3, 17.3)); FA.add([pole((0, FC, 17.3), (0, FC + 2.6, 17.3), 0.07, mix(CREAM, RUST, 0.4), segs=1, sides=8)], "metal"); FA.block(-0.08, 0.08, FC, FC + 2.6, 17.22, 17.38, "metal"); za = AF.p((0.0, nest + 2.35, mz + 2.2)); AF.add([pole((-1.35, nest - 0.1, mz + 2.6), (-1.35, nest + 2.5, mz + 2.6), 0.05, wood(h), segs=1, sides=6), pole((1.35, nest - 0.1, mz + 2.6), (1.35, nest + 2.5, mz + 2.6), 0.05, wood(h), segs=1, sides=6), pole((-1.45, nest + 2.42, mz + 2.6), (1.45, nest + 2.42, mz + 2.6), 0.05, wood(h), segs=1, sides=6)], "timber"); path = sag(za, bow, 0.8, 18); W.add([rope(path, 0.016, IRON * 1.4, 5), rope([AF.p((0, top - 0.3, mz)), za], 0.014, IRON, 4)], "metal", small=False); W.line("zip", za, bow); FA.lamp((0, FC + 2.7, 17.3), power=0.9); FA.put("lantern_hang", (0, FC + 2.55, 17.0), 0.0)
    f1, f2 = AF.p((0, top - 0.2, mz)), AF.p((0, BD + 4.6, -14.95)); W.add(rope(sag(f1, f2, 0.4, 8), 0.012, IRON, 4), "metal"); cols = (CORAL, MUSTARD, WHITE, SEA, BLUE)
    p = sag(AF.p((0, top - 0.5, mz)), AF.p((3.7, BD + 1.1, -17.1)), 1.0, 22)   # flags, sewn from what was in the linen cupboard
    W.add(rope(p, 0.01, ROPE, 4), "rope"); W.add([Geo([p[i] + (p[i + 1] - p[i]) * 0.12, p[i] + (p[i + 1] - p[i]) * 0.88, p[i] + (p[i + 1] - p[i]) * 0.5 + [0.03, -0.42, 0.02]], [(0, 1, 2)], unit(np.cross(p[i + 1] - p[i], (0, -1, 0))), h.tone(cols[i % 5], 0.04)) for i in range(1, 21)], "cloth", both=True, sway=0.3)
    # ways up out of the water: a cargo net, rungs at the stern, the break itself
    nz0, nz1 = -4.7, -2.1; rp = []; P_ = lambda s, t: side_at(nz0 + (nz1 - nz0) * s, 4.45 - 5.6 * t, 0.09 + 0.12 * math.sin(math.pi * min(1, t * 1.3)) + 0.02 * math.sin(s * 19 + t * 9))
    for i in range(9):
        rp.append(rope([P_(i / 8, t) for t in np.linspace(0, 1, 9)], 0.024, h.tone(ROPE, 0.05), 5))
    for j in range(16):
        rp.append(rope([P_(s, (j + 0.2) / 16 + 0.012 * abs(math.sin(s * 8 * math.pi))) for s in np.linspace(0, 1, 9)], 0.022, h.tone(ROPE, 0.05), 5))
    AF.add(rp, "rope", small=False); A, B_, C, E = (side_at(z, yy, 0.14) for z, yy in ((nz0, -1.0), (nz1, -1.0), (nz1, 4.42), (nz0, 4.42))); q = [A, B_, C, E]; q = q if np.cross(B_ - A, E - A)[0] > 0 else [B_, A, E, C]; AF.hard(plate(*q, 0.1), "cloth", HOLDS)
    e = side_at(-16.2, 1.0); q = AF.on(float(side_at(-16.2, DK)[0]) + 0.02, 0, -16.45, math.pi / 2 + 0.33); ladder(q, h, -1.2, DK, over=0.0, iron=True, stand=0.12)
    e = side_at(10.4, DK); ladder(FA.on(float(e[0]) + 0.04, 0, 10.4, math.pi / 2), h, -1.0, 4.36, over=0.0, iron=True, stand=0.12)
    # her rail is as thin as a hand: three boards over it, for whoever comes up there to stand on, and a knee under them
    q = Hand(561); x = float(side_at(10.4, 4.36)[0]); FA.add([board((x - 0.56, 4.41, 10.13 + i * 0.27 + q.g(0.006)), (x + 0.07, 4.41, 10.13 + i * 0.27 + q.g(0.006)), 0.255, 0.05, h_) for i, h_ in enumerate((q.tone(WOOD3, 0.06), q.tone(WOOD2, 0.06), q.tone(WOOD3, 0.06)))] + [stick((x - 0.5, 4.36, z), (x + 0.02, 4.36, z), 0.07, 0.06, q.tone(WOOD2, 0.06)) for z in (10.15, 10.65)] + [stick((x - 0.46, 4.34, z), (x - 0.06, 3.72, z), 0.06, 0.06, q.tone(WOOD2, 0.06)) for z in (10.15, 10.65)], "timber", along=(1, 0, 0)); FA.block(x - 0.56, x + 0.07, 4.36, 4.435, 10.0, 10.8, "wood")
    # what has fallen off her, and what has moved in
    for x, z, a, t, r in ((6.2, 2.2, 0.6, 0.15, 0.2), (7.4, -1.6, 2.0, -0.1, -0.35), (5.6, 5.4, 1.1, 0.3, 0.1), (-5.8, 3.4, 0.2, 0.2, 0.3), (9.8, 6.8, 0.4, 0.0, -0.2), (-7.4, 0.2, 2.6, 0.4, 0.0)):
        w = S.p((x, 0, z)); tub(W, h, (w[0], ground(w[0], w[2]) + 0.06, w[2]), a, tip=t, roll=r, hard=True)
    for i, (x, z, s) in enumerate(((1.0, 2.7, 2.0), (-2.2, 2.9, 1.7), (2.9, 3.4, 1.5), (-0.6, 2.3, 1.2), (4.6, 2.9, 1.8), (-4.6, 2.4, 2.0), (5.6, -7.0, 1.7), (6.4, 10.0, 1.6), (-5.6, 9.0, 2.2), (-6.0, -8.0, 2.1), (5.2, -14.0, 1.6), (3.0, 20.5, 2.2), (-2.4, 21.6, 1.8), (0.6, -21.6, 2.0))):
        w = S.p((x, 0, z)); stone(W, h, (w[0], ground(w[0], w[2]) + s * 0.12, w[2]), s, layer="rock", tint=mix(lin("#b9a48c"), lin("#8f7f8c"), h.u()), flat_=0.7)
    coral(h, [S.p((x, 0, z)) for x, z in ((1.4, 2.9), (-1.6, 2.6), (3.6, 3.4), (5.0, 3.8), (-4.0, 3.0), (6.6, 0.6), (7.2, 4.4), (8.2, 8.0), (6.0, 12.4), (-5.6, 5.8), (-6.4, 1.6), (-6.8, 11.0), (5.4, -4.6), (6.8, -9.0), (5.6, -12.6), (-6.4, -3.8), (-7.2, -11.0), (3.8, 21.0), (-3.0, 20.2), (1.8, -21.0), (9.6, 2.4), (10.4, -4.0), (-8.6, -6.4), (-9.0, 5.0))])
    # the raft one lands at: oil drums, hatch boards, a post
    r = W.on(*(S.p((9.3, 0, 13.4))), SHIPYAW); r.add([lathe([(0, -0.44), (0.29, -0.44), (0.3, 0), (0.29, 0.44), (0, 0.44)], 12, h.tone((BLUE, RUST3, CORAL, MINT)[(i + j) % 4], 0.06), crease=40).xf(RZ(math.pi / 2), (x, 0.36, z)) for i, x in enumerate((-1.7, -0.6, 0.6, 1.7)) for j, z in enumerate((-2.0, 2.0))], "metal"); r.add([beam((-2.2, 0.72, z), (2.2, 0.72, z), 0.14, 0.14, h.tone(WOODOLD, 0.05)) for z in (-2.0, 0, 2.0)], "timber"); deck(r, h, -2.4, 2.4, -2.6, 2.6, 0.95, "z", 0.2, joists=1.6, low=0.1); r.put("route_post", (1.6, 0.95, 2.0), -math.pi / 2); r.lamp((1.6, 0.95 + 2.4, 2.0), power=0.9); r.put("board_rack_6", (1.75, 0.95, -0.9), -math.pi / 2); [r.spot(f"rack-vrak-{k}", "rack", (1.75 - 0.24, 1.0, -0.9 + u), -math.pi / 2) for k, u in enumerate((-1.5, -0.9, -0.3, 0.3, 0.9, 1.5))]; [PILES.append((*[round(float(v), 2) for v in r.p((x, 0, z))[[0, 2]]], 1.5, 1.0)) for x in (-1.2, 1.2) for z in (-1.3, 1.3)]; ladder(r.on(-0.8, 0, 2.62), h, -1.0, 0.95, over=0.0, stand=0.05)
    W.add([rope(sag(r.p((-2.3, 0.9, 2.3)), FA.p((3.0, 4.3, 14.4)), 0.6, 8), 0.025, ROPE, 5), rope(sag(r.p((-2.3, 0.9, -2.3)), FA.p((3.95, 3.5, 9.4)), 0.4, 8), 0.025, ROPE, 5)], "rope")
    for f, z0, z1 in ((AF, -18.0, 1.0), (FA, 4.5, 18.5)):
        for z in np.arange(z0, z1 + 0.1, 3.4):
            w = f.p((0, 0, z)); PILES.append((round(float(w[0]), 2), round(float(w[2]), 2), round(float(deck_half(z)) + 0.35 + (0.25 if abs(z) < 12 else 0), 2), round(float(DK + 1.0), 2)))
    AF.spot("vrak-fiskare", "fish", (1.55, DK, -17.5), math.pi - 0.55, "Something bit in 1994."); FA.spot("vrak-stav", "stand", (0.6, FC, 17.9), 0.0); r.spot("vrak-flotte", "sit", (-2.2, 0.95, -0.4), -math.pi / 2)
    S.f = (FA, AF, r)
    d.named("vraket", "Vraket", 318, 352, 34, "M/S Sigrid. Four hundred bath tubs, none delivered.")
    global SHIP; SHIP = S
    return S


def coral(h, at):
    """Under water, where it is bright: brain corals, table corals, fans, antlers."""
    cols = [lin(q) for q in ("#e58f7b", "#d9b35f", "#b98fc4", "#7fb7a3", "#e7c9a8", "#c9607a", "#8fa9d6")]
    for i, w in enumerate(at):
        x, z = float(w[0]), float(w[2]); y = ground(x, z)
        for j in range(4):
            a, r = h.u(0, TAU), h.u(0.2, 1.3); q = W.on(x + math.cos(a) * r, 0, z + math.sin(a) * r, h.u(0, TAU)); q.t[1] = ground(float(q.t[0]), float(q.t[2])) - 0.05; c = h.tone(h.pick(cols), 0.1); k = (i + j * 2) % 5; s = h.u(0.7, 1.3)
            if y > -0.7:
                s *= 0.5
            if k == 0:   # a brain
                n, m = 10, 5; th = np.linspace(0, math.pi / 2, m); q.add(lathe([(math.sin(t) * 0.42 * s, math.cos(t) * 0.36 * s) for t in th], n, lambda p, a_: c * (0.75 + 0.35 * (np.sin(a_ * 9 + p[:, 1] * 25) > 0))[:, None], crease=80), "rock")
            elif k == 1:   # a table
                q.add(lathe([(0.07 * s, 0), (0.08 * s, 0.3 * s), (0.3 * s, 0.42 * s), (0.62 * s, 0.5 * s), (0.66 * s, 0.53 * s), (0.3 * s, 0.5 * s), (0, 0.48 * s)], 11, c, crease=50).xf(RX(h.g(0.12)) @ RZ(h.g(0.12))), "rock")
            elif k == 2:   # antlers
                q.add([sweep([(0, 0, 0), (math.cos(b) * 0.12 * s, 0.22 * s, math.sin(b) * 0.12 * s), (math.cos(b) * 0.24 * s, 0.5 * s * h.u(0.8, 1.1), math.sin(b) * 0.24 * s)], tube_profile(0.05 * s, 4), np.array([c * 0.8, c, np.minimum(c * 1.5, 1)]), scale=[1, 0.9, 0.35]) for b in np.arange(6) * 1.05], "rock")
            elif k == 3:   # a fan
                q.cut("leaves_b", (0, 0.0, 0), h.u(0, 3), pin="foot", scale=0.75 * s, tint=c, bow=0.12, sway=0.5)
            else:   # tubes
                q.add([lathe([(0.05 * s, 0), (0.085 * s, H_), (0.06 * s, H_), (0.045 * s, H_ * 0.6)], 6, c, crease=50).xf(RX(h.g(0.15)) @ RZ(h.g(0.15)), (math.cos(b) * 0.13 * s, 0, math.sin(b) * 0.13 * s)) for b, H_ in zip(np.arange(5) * 1.3, h.u(0.25, 0.6, 5) * s)], "rock")


# ======================================================================
# Storholmen, Lillholmen, and the swing between them and nowhere
# ======================================================================

def jetty(h, x0, z0, x1, z1, y, wide=2.0, foot=1.2):
    """A small one. From the sand out to where a board floats."""
    yaw = math.atan2(x1 - x0, z1 - z0); L = math.hypot(x1 - x0, z1 - z0); f = W.on(x0, 0, z0, yaw); deck(f, h, -wide / 2, wide / 2, 0, L, y, "x", 0.2, joists=1.5)
    for i in range(int(L / 3.0) + 1):
        for s in (-1, 1):
            zz = 0.3 + (L - 0.6) * i / int(L / 3.0); q = f.p((s * (wide / 2 + 0.02), 0, zz)); tall = i == int(L / 3.0) or h.u() < 0.2; pile(h, float(q[0]), float(q[2]), y + (h.u(0.7, 1.0) if tall else -0.1), 0.11, 0.04)
    g = f.bed(0, -foot)
    if y - g > 0.25:
        stairs(f.on(0, 0, 0, math.pi), h, wide, y, g + 0.02)
    ladder(f.on(wide / 2 + 0.02, 0, L - 0.9, math.pi / 2), h, -0.9, y, over=0.0, stand=0.08); return f, L


def isles():
    h = Hand(71); G = lambda x, z: ground(x, z)
    # ---- Storholmen: a landing, a table too long for two, a roof against the sun
    f, L = jetty(h, 449.6, 203.4, 443.4, 186.2, 1.45); f.put("lantern_stand", (-0.8, 1.45, L - 0.3), 0.0); f.lamp((-0.8, 1.85, L - 0.3), power=0.8); f.put("rope_coil", (0.7, 1.45, L - 2.2), 0.3); f.put("bucket", (0.75, 1.45, L - 0.5), 0.0, tint=MINT); f.spot("storholmen-brygga", "sit", (0.2, 1.45, L - 0.05), 0.0); WALK["stor"] = [np.array([449.6 + 2.4, G(452, 208), 208.4]), f.p((0, 1.45, 1.0)), f.p((0, 1.45, L - 1.2))]
    q = W.on(456.6, G(456.6, 205.4), 205.4, 2.6); q.put("board_rack_6", (0, 0, 0)); [q.spot(f"rack-storholmen-{k}", "rack", (u, 0.05, 0.24), 0.0) for k, u in enumerate((-1.5, -0.9, -0.3, 0.3, 0.9, 1.5))]
    x, z = 470.5, 232.5; y = G(x, z) + 0.42; f = W.on(x, y, z, -2.5); w, dz = 5.0, 4.0; deck(f, h, -w / 2, w / 2, -dz / 2, dz / 2 + 1.0, 0.0, "x", 0.2, joists=1.5); [f.add(pole((a, -0.9, b), (a, 2.35 if abs(b) < 1.9 else 2.35, b), 0.1, h.tone(LOG, 0.05), segs=2, sides=8, wob=0.03, seed=h.next()), "bark") for a in (-w / 2 + 0.2, w / 2 - 0.2) for b in (-dz / 2 + 0.2, dz / 2 - 0.2)]; [f.block(a - 0.1, a + 0.1, 0, 2.35, b - 0.1, b + 0.1) for a in (-w / 2 + 0.2, w / 2 - 0.2) for b in (-dz / 2 + 0.2, dz / 2 - 0.2)]; [f.add(pole((a, -0.9, b), (a, -0.1, b), 0.12, h.tone(LOG, 0.05), segs=1, sides=8), "bark") for a in (-w / 2 + 0.3, 0, w / 2 - 0.3) for b in (dz / 2 + 0.8,)]
    f.add([pole((-w / 2 - 0.4, 2.35, b), (w / 2 + 0.4, 2.35, b), 0.08, h.tone(LOG, 0.05), segs=1, sides=7) for b in (-dz / 2 + 0.2, dz / 2 - 0.2)], "bark"); gable_roof(f.on(0, 0, 0, math.pi / 2), h, dz, w, 2.42, 3.75, 0.7, 0.6, "thatch", moss=0.5, tooth=0.34, seed=77)
    b = f.on(0, 0, -dz / 2 + 0.2, math.pi); b.add(bamboo_wall(h, (-w / 2 + 0.2, 0), (w / 2 - 0.2, 0), 0.05, 1.9, step=0.17, r=0.1, col=(np.array([0.95, 1.0, 0.8]), np.array([0.8, 0.9, 0.75]), np.array([1.0, 1.0, 1.0]))), "timber", along=(0, 1, 0)); b.fence((-w / 2 + 0.2, 0), (w / 2 - 0.2, 0), 0.12, 0, 1.9); f.put("bed", (-1.7, 0, -0.75), 0.0); f.put("hammock", (0.75, 1.9, -0.2), 0.0, 1.0); f.spot("storholmen-hangmatta", "hammock", (0.75, 1.15, -0.2), 0.0, "Nobody has ever got up from this one before four."); f.put("shelf_goods_b", (1.4, 0, -1.68), 0.0, 0.8); f.put("lamp_hang", (-0.8, 2.3, 0.4), 0.0, 0.9, CORAL); f.lamp((-0.8, 1.5, 0.4), power=1.4); f.put("pot_fern", (-2.1, 0, 2.5), 0.0); f.spot("storholmen-trapp", "sit", (0.6, 0.0, dz / 2 + 0.95), 0.0)
    t = W.on(461.4, 0, 221.6, 0.72)   # the table: three put end to end, a cloth, too many chairs
    for i, zz in enumerate((-1.72, 0.0, 1.72)):
        q = t.on(zz, 0, 0); q.t[1] = G(t.p((0, 0, 0))[0], t.p((0, 0, 0))[2]) + 0.02; q.put("table_wood", (0, 0, 0), h.g(0.02)); q.put("bench_wood", (0, 0, 0.72), h.g(0.03)); q.put("bench_wood", (0, 0, -0.72), h.g(0.03)); q.put(("fruit_bowl", "bottles", "cups")[i], (0.1, 0.75, 0.0), 0.4 * i); q.put("lantern_stand", (-0.55, 0.75, 0.05), 0.0)
    q = t.on(0, float(G(461.4, 221.6)) + 0.02, 0); q.lamp((0.0, 1.0, 0.0), power=1.6); q.spot("storholmen-bord-1", "eat", (1.1, 0.45, 0.72), math.pi, "waiting for the rest of the party"); q.spot("storholmen-bord-2", "eat", (-0.9, 0.45, -0.72), 0.0); q.spot("storholmen-bord-3", "eat", (0.3, 0.45, -0.72), 0.0)
    y = G(452.8, 216.4); W.put("fire_ring", (452.8, y, 216.4), 0.0); W.lamp((452.8, y + 0.4, 216.4), "#ff9040", 0.5, 1.6)
    for a in (0.3, 1.9, 3.4):
        x, z = 452.8 + math.sin(a) * 1.75, 216.4 + math.cos(a) * 1.75; q = W.on(x, G(x, z), z, a); q.add(pole((-0.95, 0.2, 0), (0.95, 0.22, 0), 0.21, h.tone(LOG, 0.06), segs=2, sides=9, wob=0.02, seed=h.next()), "bark"); q.block(-0.95, 0.95, 0, 0.42, -0.2, 0.2); W.spot(f"storholmen-eld-{int(a)}", "sit", (x, G(x, z) + 0.42, z), a + math.pi)
    for x, z, lx, lz, H, s in ((457.4, 226.4, 1.4, -0.6, 7.6, 1.05), (466.4, 218.6, -1.0, 1.6, 8.6, 1.1), (463.6, 228.6, 0.6, 1.4, 6.4, 0.95), (478.6, 238.4, 1.2, -1.2, 7.8, 1.05), (449.4, 211.6, -2.4, -1.6, 6.8, 1.0)):
        y = G(x, z); q = W.on(x, y - 0.4, z); palm(q, h, [(0, 0, 0), (lx * 0.12, H * 0.3, lz * 0.12), (lx * 0.45, H * 0.66, lz * 0.45), (lx, H, lz)], 0.17, 12, s, line=True)
    # one that grew out over the water before it thought of going up: a way out, and a rope at the end of it
    x0, z0 = 437.2, 215.4; y = G(x0, z0); q = W.on(x0, y - 0.35, z0, math.atan2(-13.0, -8.5)); Q = palm(q, h, [(0, 0, -0.4), (0, 0.75, 1.3), (0.15, 1.9, 4.6), (0.0, 3.1, 8.6), (-0.1, 4.6, 12.2), (0, 6.6, 14.2)], 0.235, 14, 1.12, hard=True, foot=1.35); p = q.p((Q[-4] + Q[-3]) / 2); p = q.p(Q[8]); W.add([rope([p + [0, -0.2, 0], p + [0.02, -1.6, 0], p + [0, -3.1, 0]], 0.028, ROPE, 6), lathe([(0, -0.07), (0.07, -0.04), (0.09, 0.02), (0.05, 0.09), (0, 0.1)], 8, ROPE).at(*(p + [0, -3.1, 0])), lash(p, q.way(unit(Q[9] - Q[7])), 0.225, h, 0.16, np.ones(3))], "rope", small=False); W.line("swing", p + [0, -0.2, 0], p + [0, -3.1, 0])
    x, z = 481.0, 243.0; tub(W, h, (x, G(x, z), z), 0.9, fill=lin("#6fb3b0")); W.put("barrel", (482.2, G(482.2, 242.2), 242.2), 0.0); W.put("bucket", (480.2, G(480.2, 242.4), 242.4), 0.0); W.spot("storholmen-badkar", "lie", (x, G(x, z) + 0.3, z), 0.9 + math.pi, "From the wreck. Everybody on the coast has one.")
    x, z = 486.4, 268.4; y = G(x, z); q = W.on(x, y, z, 0.6, RY(0.6) @ RX(1.2)); q.add(lathe([(0, 0), (0.05, 0.0), (0.056, 0.03), (0.056, 0.17), (0.02, 0.23), (0.02, 0.29), (0.026, 0.3), (0, 0.3)], 10, lin("#5f9f80"), crease=40), "metal", mat="glass", cast=False); q.add([lathe([(0, 0.05), (0.02, 0.05), (0.02, 0.19), (0, 0.19)], 7, lin("#efe6cf")), lathe([(0, 0.29), (0.018, 0.29), (0.02, 0.33), (0, 0.33)], 7, WOODNEW)], "cloth"); W.spot("flaskpost-1", "sign", (x + 0.5, G(x + 0.5, z - 0.5), z - 0.5), -0.8, "In the bottle: 'If you find this, the swell is better on the other side. It always is.'")
    x, z = 492.6, 250.6; W.put("signpost", (x, G(x, z), z), 1.0); W.put("deck_chair_sea", (458.0, G(458, 270.4), 270.4), 0.2); W.put("deck_chair_sun", (459.4, G(459.4, 270.6), 270.6), -0.2); W.spot("storholmen-stol", "lie", (458.0, G(458, 270.4) + 0.35, 270.4), 0.2)
    # ---- Gungan: a swing with its feet in the lagoon
    q = W.on(414.0, 0, 196.0, math.radians(-142)); top = 4.55
    for s in (-1, 1):
        for e in (-1, 1):
            w = q.p((s * 1.95, 0, e * 1.0)); y0 = G(w[0], w[2]) - 1.2; q.add(sweep([(s * 1.95, y0, e * 1.0), (s * 1.8, 1.0, e * 0.62), (s * 1.62, top - 0.05, e * 0.08)], tube_profile(0.1, 8), np.array([WEED, WET, h.tone(LOG, 0.05)]), scale=[1.1, 1.0, 0.9]), "bark", along=(0, 1, 0)); q.hard(plate((s * 1.95 - 0.09, 0, e * 1.0), (s * 1.95 + 0.09, 0, e * 1.0), (s * 1.62 + 0.09, top - 0.1, e * 0.1), (s * 1.62 - 0.09, top - 0.1, e * 0.1), 0.17), "wood")
        q.add([lash((s * 1.62, top - 0.05, 0), (0, 0, 1), 0.12, h, 0.2, np.ones(3))], "rope")
    q.add(pole((-2.1, top, 0), (2.1, top, 0), 0.095, h.tone(LOG, 0.04), segs=2, sides=9, wob=0.01, seed=5), "bark"); q.block(-2.1, 2.1, top - 0.09, top + 0.09, -0.09, 0.09); q.add([board((-0.62, 1.0, 0), (0.62, 1.0, 0), 0.3, 0.045, h.tone(WOODNEW, 0.04))], "timber"); q.add([rope([(s * 0.5, top - 0.06, 0), (s * 0.52, 2.7, 0.01), (s * 0.54, 1.0, 0)], 0.024, ROPE, 6) for s in (-1, 1)] + [lash((s * 0.5, top, 0), (1, 0, 0), 0.105, h, 0.12, np.ones(3)) for s in (-1, 1)], "rope"); q.line("swing", (0, top - 0.1, 0), (0, 1.0, 0)); q.line("bar", (-1.5, top + 0.08, 0), (1.5, top + 0.08, 0)); q.spot("gungan", "photo", (0, 1.02, 0), 0.0, "Both feet off the ground, please.")
    for s in (-1, 1):
        w = q.p((s * 1.8, 0, 0)); PILES.append((round(float(w[0]), 2), round(float(w[2]), 2), 0.75, 3.0))
    for i, (x, z) in enumerate(((427.4, 206.6), (424.9, 204.6), (422.2, 202.8), (419.6, 200.6), (417.0, 198.4))):
        stilt(h, x, z, 1.05 - 0.05 * (i % 2), 0.26)
    # ---- Lillholmen: the post office for bottles
    f, L = jetty(h, 580.0, 98.0, 564.4, 96.4, 1.3, 1.8); f.put("bollard", (-0.6, 1.3, L - 0.5), 0.0); f.put("lantern_stand", (0.6, 1.3, L - 0.3), 0.0); f.lamp((0.6, 1.7, L - 0.3), power=0.8); f.put("crate_bottles", (-0.5, 1.3, L - 2.0), 0.4); WALK["lill"] = [f.p((0, 1.3, L - 1.0)), f.p((0, 1.3, 1.0)), np.array([582.6, G(582.6, 98.2), 98.2]), np.array([588.4, G(588.4, 97.4), 97.4])]
    q = W.on(583.4, G(583.4, 103.6), 103.6, -1.9); q.put("board_rack_6", (0, 0, 0)); [q.spot(f"rack-lillholmen-{k}", "rack", (u, 0.05, 0.24), 0.0) for k, u in enumerate((-1.5, -0.9, -0.3, 0.3, 0.9, 1.5))]
    x, z = 593.0, 95.6; y = max(G(x + a, z + b) for a in (-1.8, 1.8) for b in (-1.6, 1.6)) + 0.12; f = W.on(x, y, z, -math.pi / 2 - 0.12); w, dz = 3.8, 3.0; ho = {"front": [(-1.45, 0.25, 0.95, 1.95), (0.65, 1.5, 0.0, 2.0)], "right": [(-0.5, 0.5, 0.9, 1.75)], "left": [(-0.5, 0.5, 0.9, 1.75)]}; Sx = cabin(f, h, w, dz, 0.0, 2.25, "painted", CORAL, WHITE, ho, 0.95, foot=0.9, rtint=lin("#cfd8d0"), side=0.45, end=0.55); fr = Sx["front"]; fr.add([slab(-1.55, 0.35, 0.9, 0.95, -0.35, 0.28)], "timber", WOODNEW, along=(1, 0, 0), off=0); fr.block(-1.55, 0.35, 0.85, 0.95, -0.35, 0.28); fr.add(slab(-1.95, 1.95, 2.02, 2.44, 0.02, 0.06), "painted", WHITE, off=0); text(fr.on(0, 0, 0.06), "FLASKPOST", (0, 2.1, 0), 0.26, NAVY); fr.put("door_leaf", (0.67, 0.02, 0.02), -2.0, 0.92, SEA); [fr.add([board((a, 1.95, 0.05), (a, 2.0, 0.85), 0.27, 0.025, h.tone(SEA, 0.05))], "painted") for a in (-1.3, -1.02, -0.74, -0.46, -0.18, 0.1)]
    for i in range(3):   # bottles, by ocean
        f.add(slab(-1.75, 1.75, 0.55 + i * 0.5, 0.58 + i * 0.5, -1.36, -1.1), "timber", WOOD, along=(1, 0, 0), off=0)
        for j in range(15):
            c = h.pick([lin(v) for v in ("#5f9f80", "#7fb7c4", "#b98a3a", "#d7e2dc", "#4d7f9a")]); f.add(lathe([(0, 0), (0.042, 0.0), (0.045, 0.02), (0.045, 0.14), (0.016, 0.19), (0.016, 0.24), (0, 0.24)], 7, c, crease=40).at(-1.65 + j * 0.236 + h.g(0.015), 0.58 + i * 0.5, -1.23 + h.g(0.03)), "metal", small=True)
    f.put("lamp_hang", (-0.5, 2.5, 0.2), 0.0, 0.8, MUSTARD); f.lamp((-0.5, 1.75, 0.2), power=1.2); f.put("stool", (-1.4, 0, 0.6), 0.0); f.spot("flaskpost-disk", "work", (-0.6, 0, -0.68), math.pi, "sorting bottles by ocean"); lp = f.p((-0.6, 0, 2.2)); f.spot("flaskpost-lucka", "talk", (-0.6, float(G(lp[0], lp[2])) - y, 2.2), math.pi); f.put("basket", (1.2, float(G(591, 97)) - y + 0.0, 1.95), 0.3); f.put("crate_bottles", (-1.7, float(G(591.2, 93.8)) - y, 1.8), 0.2)
    x, z = 598.6, 104.8; y = G(x, z); W.put("hammock_posts", (x, y, z), 0.5); W.spot("lillholmen-hangmatta", "hammock", (x, y + 0.7, z), 0.5); x, z = 589.6, 89.6; y = G(x, z); W.put("table_cafe", (x, y, z), 0.0); W.put("parasol_open_sea", (x, y, z), 0.3); W.put("deck_chair", (x - 1.0, y, z + 0.8), -1.1); W.put("deck_chair_sun", (x - 0.8, y, z - 1.0), -1.7); W.spot("lillholmen-stol", "lie", (x - 1.0, y + 0.35, z + 0.8), -1.1); W.put("bottles", (x, y + 0.75, z), 0.2)
    for x, z, lx, lz, H, s in ((597.6, 90.6, -1.2, 0.8, 7.2, 1.05), (601.4, 99.2, 0.8, 1.2, 8.2, 1.05), (586.6, 91.6, -1.8, -0.8, 6.0, 0.95)):
        y = G(x, z); q = W.on(x, y - 0.4, z); palm(q, h, [(0, 0, 0), (lx * 0.12, H * 0.3, lz * 0.12), (lx * 0.45, H * 0.66, lz * 0.45), (lx, H, lz)], 0.17, 12, s, line=True)
    x, z = 641.0, 99.0; y = G(x, z)   # the far side: a chair, looking at nothing but water
    W.put("chair_wood", (x, y, z), math.pi / 2, tint=BLUE); W.spot("lillholmen-utsikt", "sit", (x, y + 0.45, z), math.pi / 2, "The end of the islands. The next chair is in another ocean.")


# ======================================================================
# ways to run, ways to stroll, names
# ======================================================================

def coins_of(line, each=2.9, skip=1.5, over=0.95):
    """Coins from his feet's way: at the height of his chest along it, in a bow where he jumps, in the water on the water."""
    out = []; last = None
    for (a, do), (b, _) in zip([(np.array(q[:3], float), q[3] if len(q) > 3 else None) for q in line], [(np.array(q[:3], float), None) for q in line][1:]):
        L = np.linalg.norm(b - a); n = max(1, int(round(L / each)))
        if do in ("jump", "far"):
            q = arc(a + [0, over, 0], b + [0, over, 0], max(1, int(round(np.linalg.norm((b - a)[[0, 2]]) / 2.2))), 0.55 if b[1] < a[1] - 0.6 else 0.8)
        elif do == "climb":
            q = [np.array([a[0], y, a[2]]) for y in np.arange(a[1] + 2.0, b[1] + 0.3, 2.2)]
        elif do == "zip":
            q = [a + (b - a) * (i + 1) / (n + 1) + [0, 1.0, 0] for i in range(n)]
        elif do == "dive":
            q = [a + (b - a) * t + [0, 1.2 * math.sin(math.pi * t) + 1.0, 0] for t in (0.3, 0.55, 0.8)]
        else:
            q = [a + (b - a) * (i + 0.5) / n + [0, over, 0] for i in range(n)]
        for c in q:
            if a[1] < -0.8 and b[1] < 0.2:
                c = np.array([c[0], 0.42, c[2]])
            if last is None or np.linalg.norm(c - last) > skip:
                out.append(c); last = c
    return out


def way(f, *pts):
    """Points of a frame as points of the world: (x, y, z[, hint])."""
    return [(*[float(v) for v in f.p(q[:3])], *q[3:]) for q in pts]


def routes():
    if wants("pier"):
        L = [(-91.9, 2.4, -33.0), (-92.6, 2.4, -27.0), (-92.6, 2.4, -21.0), (-93.6, 2.4, -9.0), (-95.0, 2.4, -6.3), (-98.6, 2.4, -6.1, "climb"), (-101.2, 5.7, -5.9), (-102.7, 4.72, -5.0), (-105.0, 4.68, -4.2), (-107.6, 5.02, -3.7), (-108.0, 4.75, -3.0, "drop"), (-107.2, 2.4, -0.6), (-102.0, 2.4, 1.2), (-102.1, 2.4, 4.6), (-102.35, 2.4, 7.2, "climb"), (-102.35, 5.58, 8.7), (-102.35, 5.58, 10.4), (-102.35, 5.58, 14.6, "jump"), (-102.35, 3.6, 16.9), (-101.4, 3.6, 17.6, "jump"), (-98.8, 1.55, 18.2), (-97.4, 1.55, 14.4), (-95.6, 1.55, 12.65), (-93.2, 1.55, 12.65), (-92.0, 1.55, 14.2), (-92.0, 1.55, 18.5, "jump"), (-92.0, 1.55, 22.4), (-92.0, 1.55, 27.1, "jump"), (-92.0, 1.55, 31.4), (-91.9, 1.55, 34.6), (-90.6, 1.55, 35.7), (-88.8, 1.55, 35.7), (-88.75, 1.55, 36.85, "climb"), (-90.4, 3.9, 36.85), (-92.0, 3.9, 39.6), (-92.0, 3.9, 43.4), (-90.4, 3.9, 45.0), (-86.9, 3.9, 46.0), (-86.9, 3.9, 53.6), (-89.6, 3.9, 55.4), (-92.0, 3.9, 55.9), (-92.0, 5.0, 58.6), (-92.6, 5.0, 60.9), (-94.05, 5.0, 60.85), (-94.1, 5.0, 59.7, "climb"), (-92.8, 8.0, 59.8), (-92.0, 8.0, 61.2), (-92.0, 8.0, 63.7, "dive"), (-91.4, -1.25, 67.6), (-81.7, -1.25, 60.4, "climb"), (-80.3, 1.7, 60.4), (-78.7, 1.7, 60.4)]
        d.route("bryggan", "Bryggan", "The pier, all of it, the way the cat goes.", 2, (-91.9, 2.4, -33.0, 0.0), [(-95.0, 3.4, -6.3, 2.0), (-102.35, 6.5, 12.0, 1.8), (-92.0, 2.5, 25.0, 1.8), (-92.0, 4.9, 41.4, 2.0), (-92.0, 9.0, 62.6, 2.2), (-78.7, 2.7, 60.4, 1.6)], coins_of(L), L); W.put("route_post", (-90.2, 2.4, -34.2), 0.0); W.lamp((-90.2, 2.4 + 2.42, -34.2), power=0.8)
    if wants("byn"):
        H = HUTS; h1, h2, h3, h4, h5, h6, h7 = (H[k] for k in ("h1", "h2", "h3", "h4", "h5", "h6", "h7")); N = W.on(497.2, 0, -53.4, -1.45); rt = lambda f, z: f.high + f.pitch * ((f.dz if f.across else f.w) / 2 - abs(z)) + (0.24 if f is not h5 else 0.12); py = rt(h3, 0) + 0.95
        L = [(466.6, 2.1, -94.2), *way(W, (463.6, 2.12, -94.9))] + way(h1, (h1.gap, 0, h1.zf + 0.4), (h1.gap - 0.3, 0, h1.zf - 0.75), (1.35, 0, h1.zf - 0.65, "climb"), (1.35, 2.03, 2.6), (0.2, rt(h1, 1.6), 1.6), (-0.6, rt(h1, 0.5), 0.5), (-2.3, rt(h1, 0.9), 0.9, "jump")) + [(453.6, 5.0, -92.3, "jump")] + way(h2, (2.0, rt(h2, 1.0), 1.0), (-1.4, rt(h2, 0.7), 0.7), (-2.5, rt(h2, 0.8), 0.8, "jump")) + [(450.6, 4.65, -82.0, "jump")] + way(h3, (2.1, rt(h3, 2.1), -0.5), (1.25, rt(h3, 1.25), -0.6, "climb"), (0.4, py, -0.65), (-0.6, py, -0.65, "zip")) + way(h4, (2.1, rt(h4, 2.1), 0.2), (0.0, rt(h4, 0), 0.2), (-2.2, rt(h4, 2.2), 0.3, "jump")) + [(456.3, 3.35, -49.7)] + way(h5, (2.2, rt(h5, 0.8), 0.8), (-0.6, rt(h5, 0.6), 0.6), (-2.6, rt(h5, 0.4), 0.4, "jump")) + [(465.9, 4.6, -43.9, "jump")] + way(h6, (2.0, rt(h6, 2.0), 0.5), (0.0, rt(h6, 0), 0.4), (-1.9, rt(h6, 1.9), 0.4)) + [(473.7, 4.8, -42.38), (479.3, 5.88, -42.74)] + way(h7, (2.0, rt(h7, 2.0), 0.4), (0.0, rt(h7, 0), 1.6), (-2.5, rt(h7, 2.5), 2.75, "drop")) + way(N, (2.6, 3.5, 5.4), (0.6, 3.5, 4.9, "climb"), (0.6, 7.4, 3.6), (1.85, 7.4, 3.5, "climb"), (1.6, 10.12, 1.6), (0.0, 10.12, 1.2), (0.0, 10.12, -0.4))
        g = way(h2, (0, rt(h2, 0) + 0.9, 0)) + way(h4, (0, rt(h4, 0) + 0.9, 0)) + way(h6, (0, rt(h6, 0) + 0.9, 0)) + [tuple(N.p((1.2, 4.6, 5.0)))] + [tuple(N.p((0, 11.2, -0.4)))]
        d.route("stylta", "Stylta", "Round the village without a wet foot, and without asking.", 3, (466.6, 2.1, -94.2, -math.pi / 2), [(*q, r) for q, r in zip(g, (2.0, 2.0, 2.0, 1.8, 1.6))], coins_of(L), L); W.put("route_post", (467.6, 2.1, -92.7), -math.pi / 2); W.lamp((467.6, 2.1 + 2.42, -92.7), power=0.8)
    if wants("wreck"):
        FA, AF, r = SHIP.f; w = float(deck_half(12.75))
        L = way(r, (0.9, 0.95, 0.4), (-2.0, 0.95, -0.55, "jump")) + way(FA, (w - 0.45, FC, 12.75), (1.75, FC, 14.5), (1.0, FC, 16.0), (-0.9, FC, 16.0), (-1.6, FC, 14.2), (-0.8, FC, 11.95, "jump"), (-0.8, DK + 0.855, 10.0), (-0.8, DK + 0.855, 9.15, "drop"), (-0.8, 0.9, 7.9), (-0.4, 0.9, 5.4), (0.0, 0.9, 3.9, "jump")) + way(AF, (0.3, 0.9, 0.7), (0.9, 0.9, -1.2), (0.9, 1.9, -2.1), (0.9, 2.9, -3.1), (0.6, DK + 0.855, -4.4), (-0.4, DK + 0.855, -5.3), (-1.4, DK, -6.6), (-1.85, DK, -8.4), (-1.8, DK, -9.8), (-0.3, DK, -11.6), (-0.1, DK, -14.4), (0.0, DK, -16.2), (-0.15, DK, -17.5), (-1.4, DK, -17.9, "climb"), (-2.9, BD, -17.9), (-2.3, BD, -16.6), (-1.75, BD, -15.0), (-1.6, BD, -13.9, "climb"), (-1.4, WR, -12.4), (0.1, WR, -11.0), (0.45, WR, -9.12, "jump"), (0.45, 12.4, -6.6), (0.0, 12.4, -5.8))
        g = [(*FA.p((0.0, FC + 1, 16.0)), 1.9), (*S_mid(FA, AF), 2.2), (*AF.p((-0.1, DK + 1, -14.0)), 1.6), (*AF.p((-0.6, WR + 1, -11.8)), 1.8), (*AF.p((0, 13.4, -5.8)), 1.6)]
        d.route("vraket", "Vraket", "Aboard, across and up. She has been waiting since 1961.", 3, (*[float(v) for v in r.p((0.9, 0.95, 0.4))], SHIPYAW - math.pi / 2), g, coins_of(L), L)


def S_mid(FA, AF):
    return (FA.p((0.0, 2.0, 3.9)) + AF.p((0.3, 2.0, 0.9))) / 2


def walks():
    """Where people stroll. Each begins where another passes."""
    G = lambda x, z: [x, ground(x, z), z]
    if wants("pier"):
        # across the quay: past the net and the waffles, round the crates, behind those who dance
        d.walk([G(-80, -50), G(-86, -49.6), G(-92, -47.6), [-92, 2.4, -36.0], [-92.2, 2.4, -30.0], [-92.1, 2.4, -28.2], [-91.35, 2.4, -26.6], [-90.55, 2.4, -25.3], [-90.5, 2.4, -22.5], [-90.5, 2.4, -10.5], [-91.6, 2.4, -6.5], [-91.6, 2.4, -4.6]])
        d.walk([[-90.5, 2.4, -10.5], [-92.0, 2.4, -11.6], [-94.85, 2.4, -11.75], [-94.95, 2.4, -4.6], [-98.4, 2.4, -1.0], [-103.2, 2.4, 0.4], [-107.4, 2.4, 0.2]]); d.walk([[-98.4, 2.4, -1.0], [-97.2, 2.4, 0.6], [-97.4, 2.4, 8.6], [-97.4, 1.55, 12.4], [-97.4, 1.55, 20.0], [-97.4, 1.55, 33.0]])
        # up the stairs, out along the pier and once round the pool
        d.walk([[-91.6, 2.4, -4.6], [-91.6, 3.9, -1.9], [-91.0, 3.9, 0.2], [-92, 3.9, 6.0], [-92, 3.9, 20.0], [-92, 3.9, 43.6], [-88.2, 3.9, 44.0], [-86.7, 3.9, 45.2], [-86.7, 3.9, 53.4], [-87.6, 3.9, 54.6], [-92.0, 3.9, 54.7], [-96.3, 3.9, 54.5], [-97.0, 3.9, 53.3], [-97.2, 3.9, 51.5], [-97.2, 3.9, 45.0], [-95.4, 3.9, 44.0], [-92, 3.9, 43.6]])
        d.walk([G(-92, -47.6), G(-104, -44.0), G(-117, -43.0), G(-128, -41.5), G(-135, -34.0), WALK["piren"][0]]); d.walk(WALK["piren"])
    if wants("byn"):
        d.walk([G(458, -139.6), G(466.6, -138.6)] + WALK["byn"]); d.walk(WALK["byn-v"]); d.walk(WALK["byn-o"]); d.walk(WALK["byn-hus"])
    if wants("isles"):
        d.walk(WALK["stor"]); d.walk([WALK["stor"][0], G(456.6, 214.0), G(457.4, 222.5), G(459.6, 227.0), G(462.0, 229.7), G(467.4, 230.3)]); d.walk([G(459.6, 227.0), G(465.6, 235.5), G(472.0, 240.0), G(480.4, 252.0), G(484.0, 264.6)]); d.walk(WALK["lill"]); d.walk([WALK["lill"][-1], G(592.0, 100.4), G(599.0, 101.6), G(612, 100), G(626, 99.6), G(639, 99)])


def names():
    if wants("pier"):
        d.named("bryggan", "Bryggan", -92, 14, 34, "The pier. Boats on the left, opinions on the right."); d.named("kallbadet", "Kallbadet", -92, 50, 14, "The cold bath. It is 28 degrees."); d.named("piren", "Piren", -147, 14, 34, "One stone a year since 1888.")
    if wants("isles"):
        d.named("flaskposten", "Flaskposten", 591, 97, 12, "Post, by bottle. Delivery when it suits the sea.")


# ======================================================================
# what grows, what is hung up, what is left standing: the life between the big things
# ======================================================================
LEAF = lin("#7fae55")


def vine(q, h, path, n, kinds=("bougain_a", "leaves_a", "bougain_a"), spread=0.3, size=(0.5, 0.85), out=0.09, leaf=LEAF, stem=True):
    """Something that climbs: sprays overlapping along a path on a wall (its front along +z), and the stem they come from."""
    P = np.asarray(path, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    for i in range(n):
        u = (i + h.u(0, 1)) / n * s[-1]; p = [np.interp(u, s, P[:, k]) for k in range(3)]; kind = kinds[i % len(kinds)]; a = h.u(0, TAU); r = spread * math.sqrt(h.u(0, 1))
        q.cut(kind, (p[0] + math.cos(a) * r, p[1] + math.sin(a) * r, p[2] + out * h.u(0.4, 1.4)), h.u(-0.5, 0.5), scale=h.u(*size), turn=h.u(0, TAU), lean=h.u(-0.35, 0.35), bow=0.16, cells=(3, 3), tint=np.clip(leaf * h.u(0.8, 1.2), 0, 1) if kind.startswith(("leaves", "creeper")) else (1, 1, 1))
    if stem:
        q.add(sweep([tuple(np.array(p) + [h.g(0.03), 0, 0.03]) for p in P], tube_profile(0.022, 5), lin("#6d5a45"), scale=np.linspace(1.4, 0.5, len(P))), "bark")


def shutters(q, h, hole, tint, y=0.0, half=1.0):
    """Boarded shutters, open against the wall on both sides of a window."""
    a, b, lo, hi = hole; w = (b - a) / 2 + 0.03; lo += y - 0.03; hi += y + 0.03; g = []
    for x in (a - 0.09 - w / 2, b + 0.09 + w / 2):
        z = 0.045; g.append(slab(x - w / 2, x + w / 2, lo, hi, z - 0.015, z + 0.012, h.tone(tint, 0.05)))
        g += [slab(x - w / 2 + 0.03, x + w / 2 - 0.03, yy - 0.045, yy + 0.045, z + 0.012, z + 0.032, h.tone(tint, 0.05) * 0.9) for yy in (lo + 0.16, hi - 0.16)]
    q.add(g, "painted", along=(0, 1, 0))


def flowerbox(q, h, hole, tint=WHITE, y=0.0, kinds=("flowers_a", "flowers_b", "grass_a")):
    """A box of flowers under a window."""
    a, b, lo, _ = hole; lo += y - 0.1; q.add([slab(a, b, lo - 0.2, lo, 0.04, 0.24, tint, 0.012)] + [slab(x - 0.02, x + 0.02, lo - 0.3, lo - 0.18, 0.0, 0.16, tint) for x in (a + 0.12, b - 0.12)], "painted"); n = max(3, int((b - a) / 0.2))
    for i in range(n):
        q.cut(kinds[i % len(kinds)], (a + (b - a) * (i + 0.5) / n + h.g(0.02), lo - 0.03, 0.14 + h.g(0.02)), h.u(-0.7, 0.7), pin="foot", scale=h.u(0.42, 0.6), cells=(3, 3))


def drift(q, h, at, n, r, kinds=("grass_a", "flowers_a", "fern"), size=(0.5, 0.9), tint=None):
    """What seeds itself in a corner: a handful of low green round a point."""
    for i in range(n):
        a = i * 2.4 + h.u(-0.3, 0.3); k = r * math.sqrt((i + 0.5) / n); q.cut(kinds[i % len(kinds)], (at[0] + math.cos(a) * k, at[1] - 0.02, at[2] + math.sin(a) * k), h.u(0, TAU), pin="foot", scale=h.u(*size), cells=(3, 3), bow=0.08, tint=tint if tint is not None and kinds[i % len(kinds)].startswith(("grass", "fern", "leaves")) else (1, 1, 1))


def compass(h, x, z, y, R):
    """A wind rose set in the paving. Its north is a little off; whoever laid it was sure."""
    q = W.on(x, y, z, 0.05); up = (0, 1, 0); SLATE, CREAM, BRICKS = lin("#5e7f8c"), lin("#f0e6d2"), lin("#b9603f"); g = []
    n = 32; a = np.arange(n + 1) / n * TAU
    for r0, r1, c in ((R * 1.0, R * 1.09, CREAM), (R * 1.09, R * 1.17, SLATE), (R * 0.42, R * 0.47, CREAM)):
        g += [Geo([(math.sin(p) * r, 0, -math.cos(p) * r) for p, r in ((a[i], r0), (a[i + 1], r0), (a[i + 1], r1), (a[i], r1))], [(0, 1, 2), (0, 2, 3)], up, h.tone(c, 0.05)) for i in range(n)]
    for k in range(16):
        L = R * (0.97 if k % 4 == 0 else 0.74 if k % 2 == 0 else 0.56); w = R * (0.15 if k % 4 == 0 else 0.12 if k % 2 == 0 else 0.07); p = k / 16 * TAU; e, s = np.array([math.sin(p), 0, -math.cos(p)]), np.array([math.cos(p), 0, math.sin(p)]); m = e * R * (0.24 if k % 2 == 0 else 0.42); lift = [0, 0.004 if k % 4 == 0 else 0.002 if k % 2 == 0 else 0, 0]
        for sd, c in ((-1, CREAM), (1, BRICKS if k % 4 == 0 else SLATE)):
            g.append(Geo(np.array([(0, 0, 0), m + s * sd * w, e * L]) + lift, [(0, 1, 2)], up, h.tone(c, 0.05)))
    for o in g:
        f = np.cross(o.p[o.t[:, 1]] - o.p[o.t[:, 0]], o.p[o.t[:, 2]] - o.p[o.t[:, 0]]); bad = f[:, 1] < 0; o.t[bad] = o.t[bad][:, ::-1]
    q.add(g, "flag", off=0)
    for ch, p in (("N", 0), ("Ö", math.pi / 2), ("S", math.pi), ("V", -math.pi / 2)):
        text(q.on(math.sin(p) * R * 1.36, 0.0, -math.cos(p) * R * 1.36, 0, RX(-math.pi / 2)), ch, (0, -0.15, 0), 0.3, SLATE, "flag")


def welcome(h):
    """The gate to the pier. There is no gate in it, only the frame, and that is meant kindly."""
    g = W.on(-92.0, QY, -37.45, math.pi); X = 3.12; top = 3.55   # it looks up the beach, towards who comes
    g.add([beam((s * X, -0.05, 0), (s * X, top + 0.45, 0), 0.24, 0.24, h.tone(TEAL, 0.03), ch=0.025) for s in (-1, 1)] + [beam((s * (X - 0.52), -0.05, 0), (s * (X - 0.52), top, 0), 0.12, 0.12, h.tone(TEAL, 0.03), ch=0.015) for s in (-1, 1)] + [beam((-X - 0.32, top, 0), (X + 0.32, top, 0), 0.16, 0.2, h.tone(TEAL, 0.03), ch=0.02)], "painted", small=False)
    g.add([stick((s * (X - 0.12), y, 0), (s * (X - 0.46), y, 0), 0.03, 0.05, h.tone(WHITE, 0.03)) for s in (-1, 1) for y in np.arange(0.35, 3.4, 0.38)], "painted"); g.add([lathe([(0, 0.46), (0.15, 0.5), (0.17, 0.56), (0.1, 0.66), (0, 0.74)], 10, MUSTARD).at(s * X, top - 0.05, 0) for s in (-1, 1)], "painted")
    for s in (-1, 1):
        g.block(s * X - 0.13, s * X + 0.13, 0, top + 0.4, -0.13, 0.13); g.block(s * (X - 0.52) - 0.07, s * (X - 0.52) + 0.07, 0, top, -0.07, 0.07)
    x = np.linspace(-2.45, 2.45, 13); arch = [(q, top + 0.62 + 0.5 * (1 - (q / 2.45) ** 2)) for q in x]; board_ = [(-2.45, top + 0.1), (2.45, top + 0.1)] + arch[::-1]
    g.add(upright(board_, -0.04, 0.04), "painted", lin("#f6efdf"), along=(1, 0, 0), off=0, small=False, solid=True); g.add(sweep([(a, b, 0.0) for a, b in arch], box_profile(0.13, 0.07, 0.01), h.tone(TEAL, 0.03), up=(0, 0, 1)), "painted", small=False)
    text(g.on(0, 0, 0.045), "BRYGGAN", (0, top + 0.27, 0), 0.52, NAVY); text(g.on(0, 0, -0.045, math.pi), "VÄLKOMMEN HEM", (0, top + 0.27, 0), 0.33, CORAL)
    for s in (-1, 1):
        g.put("lantern_hang", (s * 1.35, top - 0.08, 0), 0.0); g.lamp((s * 1.35, top - 0.5, 0), power=1.1)
    vine(g, h, [(X + 0.02, 0.1, 0.12), (X - 0.05, 1.7, 0.14), (X + 0.03, 3.3, 0.12), (X - 0.05, 4.15, 0.12), (X - 0.5, 4.3, 0.1)], 34, ("bougain_a", "leaves_a", "bougain_a", "bougain_a"), 0.3, (0.42, 0.7)); back = g.on(0, 0, 0, math.pi); vine(back, h, [(-X, 0.6, 0.12), (-X, 2.4, 0.14), (-X + 0.05, 3.9, 0.12), (-X + 0.5, 4.25, 0.12)], 22, ("bougain_a", "leaves_a", "bougain_a"), 0.28, (0.42, 0.7), stem=False)
    vine(g, h, [(-X, 0.1, 0.12), (-X + 0.05, 1.3, 0.13), (-X, 2.7, 0.12)], 22, ("leaves_a", "bougain_c", "creeper"), 0.2, (0.28, 0.46))
    for s in (-1, 1):
        drift(g, h, (s * (X - 0.05), 0.0, 0.3), 5, 0.3, ("grass_a", "flowers_b", "fern"), (0.4, 0.65))


def waffles(h):
    """A cart that sells waffles with jam. It has two wheels, so nobody can say it is a building."""
    q = W.on(-89.55, QY, -29.6, -math.pi / 2)   # its front looks across the quay
    q.add([slab(-0.95, 0.95, 0.34, 1.0, -0.42, 0.36, lin("#f2d27a"), 0.03)], "painted", along=(1, 0, 0), solid=True); q.add([slab(-1.05, 1.05, 1.0, 1.05, -0.5, 0.52, WOODNEW, 0.012)], "timber", along=(1, 0, 0)); q.block(-1.05, 1.05, 0.98, 1.05, -0.5, 0.52); q.add([slab(x0, x1, 0.42, 0.92, 0.36, 0.375, WHITE, 0.01) for x0, x1 in ((-0.88, -0.32), (-0.28, 0.28), (0.32, 0.88))], "painted")
    text(q.on(0, 0, 0.375), "VÅFFLOR", (0, 0.58, 0), 0.19, CORAL)
    for x in (-0.62, 0.62):   # wheels off a bicycle that was not using them
        q.add([torus(0.34, 0.022, IRON * 0.8, at=(x, 0.34, -0.5), M=RX(math.pi / 2), n=20, k=5)] + [pole((x, 0.34, -0.5), (x + math.cos(a) * 0.33, 0.34 + math.sin(a) * 0.33, -0.5), 0.006, IRON * 2.2, segs=1, sides=4) for a in np.arange(8) * TAU / 8], "metal")
    q.add([beam((x, 0, 0.2), (x, 0.36, 0.2), 0.07, 0.07, WOOD2) for x in (-0.8, 0.8)] + [beam((-0.95, 0.9, -0.38), (-1.75, 0.98, -0.38), 0.05, 0.05, WOOD2), beam((-0.95, 0.9, 0.3), (-1.75, 0.98, 0.3), 0.05, 0.05, WOOD2), beam((-1.72, 0.98, -0.42), (-1.72, 0.98, 0.34), 0.045, 0.045, WOOD2)], "timber")
    q.add([pole((x, 1.05, z), (x, 2.3, z), 0.022, WHITE, segs=1, sides=6) for x in (-0.98, 0.98) for z in (-0.42, 0.44)], "metal"); awning(q.on(0, 0, -0.42), h, -1.12, 1.12, 2.52, 1.25, 0.34, (CORAL, WHITE), 9)
    q.add([lathe([(0.0, 0), (0.17, 0), (0.18, 0.05), (0.15, 0.1), (0, 0.11)], 14, IRON).at(x, 1.05, -0.1) for x in (-0.55, -0.12)] + [pole((x, 1.11, 0.04), (x, 1.14, 0.3), 0.012, IRON * 1.3, segs=1, sides=5) for x in (-0.55, -0.12)], "metal"); q.put("bottles", (0.62, 1.05, -0.2), 0.3); q.put("cups", (0.3, 1.05, 0.3), 0.8); q.put("basket_fruit", (0.75, 1.05, 0.25), 0.4); q.put("lantern_hang", (0, 2.42, 0.4)); q.lamp((0, 1.95, 0.4), power=1.0)
    q.spot("vaffel-salj", "sell", (0.0, 0, -0.95), 0.0, "waffles. The jam is from up the hill."); q.spot("vaffel-ko", "stand", (-0.1, 0, 1.15), math.pi); q.spot("vaffel-ko2", "talk", (0.75, 0, 1.75), math.pi + 0.5); q.put("blackboard", (-1.5, 0, 0.75), 0.4)


def quay_life():
    h = Hand(41); x0, x1 = -95.5, -88.5; welcome(h); compass(h, -92.05, -31.6, QY - 0.004, 1.55); waffles(h)
    # a table for whoever has a waffle now
    for x, z, a in ((-89.75, -26.3, 0.2),):
        W.put("table_cafe", (x, QY, z), a); W.put("chair_bistro", (x - 0.72, QY, z - 0.1), math.pi / 2 + 0.2, tint=CORAL); W.put("chair_bistro", (x + 0.1, QY, z + 0.75), math.pi, tint=SEA); W.put("cups", (x, QY + 0.75, z), 0.5); W.put("parasol_open_coral", (x + 0.55, QY, z - 0.5), 0.4)
        W.spot("vaffel-bord", "sit", (x - 0.72, QY + 0.45, z - 0.1), math.pi / 2 + 0.2); W.spot("vaffel-bord2", "sit", (x + 0.1, QY + 0.45, z + 0.75), math.pi)
    # a net hung up to dry and be mended, along the west side
    n = W.on(x0 + 0.62, QY, -32.6, math.pi / 2); xs = (-2.3, 0.0, 2.3); n.add([pole((x, 0, 0), (x + h.g(0.04), 2.2, h.g(0.03)), 0.045, wood(h), segs=1, sides=6) for x in xs] + [pole((-2.6, 2.05, 0), (2.6, 2.02, 0), 0.03, WOOD3, segs=2, sides=6)], "timber"); [n.block(x - 0.05, x + 0.05, 0, 2.1, -0.05, 0.05) for x in xs]
    n.cut("net_fish", (-1.15, 2.03, 0.03), 0.0, pin="top", wide=2.35, high=1.55, bow=0.12, tint=NET * 1.5); n.cut("net_fish", (1.2, 2.02, -0.02), 0.04, pin="top", wide=2.2, high=1.35, bow=-0.1, tint=lin("#c98a5a")); n.cut("net_fish", (0.1, 2.02, 0.06), -0.03, pin="top", wide=1.5, high=1.75, bow=0.2, tint=NET * 1.3)
    n.add([ball(0.075, c, sides=8, rings=6, at=(x, y, 0.09)) for x, y, c in ((-2.0, 1.94, CORAL), (-1.5, 1.95, MUSTARD), (-1.0, 1.93, CORAL), (-0.45, 1.95, WHITE), (0.35, 1.94, CORAL), (0.9, 1.95, MUSTARD), (1.5, 1.93, WHITE), (2.05, 1.95, CORAL))], "painted"); n.put("stool", (-1.35, 0, 0.8), 0.4); n.put("basket", (0.25, 0, 0.6), 0.2); n.put("buoy_ball", (1.5, 0, 0.35), 0.0, tint=CORAL); n.put("buoy_ball", (1.85, 0, 0.6), 1.0, tint=WHITE); n.spot("kajen-nat", "work", (-0.55, 0, 0.62), math.pi, "a net with more hole than net")
    # flowers where somebody carries water, wheels where somebody has stopped
    W.put("planter_stone", (x1 - 0.75, QY, -35.0), math.pi / 2); W.put("bicycle_lean", (-93.9, QY, -36.55), 0.0, tint=CORAL); W.put("pot_geranium", (x1 - 0.62, QY, -31.6), 0.3); W.put("pot_geranium", (x1 - 0.62, QY, -27.9), 1.3); W.put("sacks", (-94.5, QY, -25.1), 0.5); W.put("crate_lemons", (-94.45, QY, -26.1), 0.1); W.put("crate_oranges", (-94.4, QY, -26.9), 0.25); W.put("handcart", (-89.45, QY, -20.2), 0.15)
    for z in (-36.2, -29.0, -17.0, -6.0):   # what grows out of the wall, low down, where it is damp
        for sd, x in ((-1, x0 - 0.02), (1, x1 + 0.02)):
            q = W.on(x, 0, z + sd * 1.3, sd * math.pi / 2); q.cut("fern", (0, 1.75, 0.1), h.g(0.3), pin="foot", scale=0.55, lean=-0.5, cells=(3, 3)); q.cut("moss_hang", (0.5, 2.05, 0.05), h.g(0.2), pin="top", scale=0.7, cells=(3, 3))


def bath_life():
    """Kallbadhuset has been painted by people who had a good time."""
    h = Hand(42); K = W.on(-92.0, 0, 49.0)
    for sd in (-1, 1):
        S = boxed(K.on(sd * 5.15, PY, -7.3), 7.3, 3.0); north, side_ = S["back"], S["right" if sd > 0 else "left"]
        for o in ([(-2.4, -1.4, 0.9, 2.05)] if sd < 0 else [(-2.5, -1.5, 0.9, 2.05), (-0.4, 0.6, 0.9, 2.05)]):
            shutters(north, h, o, SEA); flowerbox(north, h, o)
        o = (-0.5, 0.5, 0.9, 2.05); shutters(side_, h, o, SEA); flowerbox(side_, h, o)
    n = boxed(K.on(5.15, PY, -7.3), 7.3, 3.0)["back"]; vine(n, h, [(-3.5, 0.05, 0.05), (-3.42, 1.2, 0.05), (-3.3, 2.25, 0.06), (-2.2, 2.38, 0.08), (-0.6, 2.42, 0.08)], 30, ("bougain_a", "bougain_b", "leaves_a"), 0.27, (0.45, 0.75)); n.cut("poster_dans", (1.75, 1.45, 0.02), turn=0.03); n.cut("poster_mormor", (2.5, 1.5, 0.02), turn=-0.02)
    n = boxed(K.on(-5.15, PY, -7.3), 7.3, 3.0)["back"]; vine(n, h, [(3.5, 0.05, 0.05), (3.4, 1.4, 0.05), (3.45, 2.3, 0.07)], 12, ("bougain_b", "leaves_a"), 0.24, (0.4, 0.65)); n.put("lifebuoy", (-0.4, 1.55, 0.05), 0.0); text(n.on(0, 0, 0.012), "28 GRADER", (-0.35, 0.62, 0), 0.13, NAVY)
    t = boxed(K.on(0, PY, -7.3), 3.2, 3.2); text(t["back"].on(0, 0, 0.065), "KALLBAD", (0, 2.545, 0), 0.155, NAVY); text(t["front"].on(0, 0, 0.065), "HEJ HAV", (0, 2.545, 0), 0.155, NAVY)
    # towels and swimsuits on lines across the galleries
    for sd in (-1, 1):
        K.add(rope(sag((sd * 4.6, PY + 2.15, -2.9), (sd * 4.6, PY + 2.15, 4.4), 0.16, 10), 0.008, ROPE, 4), "rope")
        for i, z in enumerate((-2.0, -0.9, 0.4, 1.7, 3.0)):
            k = K.on(sd * 4.6, PY + 2.07 - 0.02 * abs(i - 2), z, math.pi / 2); w, L = ((0.62, 1.05), (0.3, 0.55), (0.66, 1.2), (0.34, 0.6), (0.6, 0.95))[(i + (sd > 0)) % 5]; s = np.linspace(-0.5, 0.5, 5); a, b = ((CORAL, WHITE), (NAVY, NAVY), (SEA, WHITE), (MUSTARD, MUSTARD), (ROSE, WHITE))[(i * 2 + (sd > 0)) % 5]
            k.add(sheet([[(x * w, -v * L, 0.03 * math.sin(v * 5 + x * 6)) for x in s] for v in (0, 0.25, 0.5, 0.75, 1)], np.array([[a if (j // 1) % 2 == 0 else b for _ in s] for j in range(5)])), "cloth", both=True, sway=np.repeat(np.linspace(0, 0.6, 5), 5))


def lights(h, a, b, drop=0.5, n=8, cols=None):
    """A string of paper lanterns from here to there."""
    P = sag(np.asarray(a, float), np.asarray(b, float), drop, n * 2); W.add(rope(P, 0.009, IRON * 1.5, 4), "rope"); cols = cols or (CORAL, MUSTARD, WHITE, SEA, ROSE)
    for i in range(1, n):
        p = P[int(round(i * (len(P) - 1) / n))]; c = cols[i % len(cols)]; W.add(lathe([(0, 0.0), (0.045, -0.01), (0.1, -0.08), (0.115, -0.15), (0.1, -0.22), (0.045, -0.29), (0, -0.3)], 8, c, crease=60).at(p[0], p[1] - 0.01, p[2]), "cloth", glow=0.95, sway=0.12, cast=False)
        if i % 3 == 1:
            W.lamp((p[0], p[1] - 0.2, p[2]), power=0.6)


def square_tree(h, x, z, y):
    """The one tree of the square stands in what was the water tank. One sits on its rim, as one does on every square."""
    q = W.on(x, y, z, 0.3); R = 1.2; q.add(lathe([(R + 0.05, 0), (R, 0.44), (R, 0.45)], 24, lambda p, a: np.where((np.floor(a / TAU * 24 + 0.01).astype(int) % 5 == 0)[:, None], WOOD3 * 0.9, WOOD2), crease=30), "planks", along=(0, 1, 0), small=False); q.add([torus(R + 0.045 - k * 0.02, 0.014, IRON * 1.4, at=(0, 0.1 + 0.22 * k, 0), n=24, k=4) for k in (0, 1)], "metal")
    n = 16; seat = [prism([(math.cos(a) * r, math.sin(a) * r) for a, r in ((i / n * TAU + 0.012, R - 0.12), (i / n * TAU + 0.012, R + 0.3), ((i + 1) / n * TAU - 0.012, R + 0.3), ((i + 1) / n * TAU - 0.012, R - 0.12))], 0.45, 0.505, wood(h)) for i in range(n)]; q.add(seat, "timber"); q.add(lathe([(R - 0.1, 0.40), (0.6, 0.5), (0, 0.56)], 14, lin("#6b5a3d")), "forest", off=0); q.hard(hexa(0, 0, R + 0.3, 0, 0.505, 12), "wood")
    palm(q, h, [(0, 0.45, 0), (0.12, 2.0, 0.1), (0.42, 3.8, 0.25), (0.95, 5.6, 0.45)], 0.15, 14, 1.05, line=True)
    for i in range(16):
        a = i * 2.4; r = 0.35 + 0.55 * ((i * 0.37) % 1); k = ("big_leaf", "fern", "flowers_a", "bougain_a", "fern", "flowers_b", "bougain_a", "grass_a")[i % 8]; q.cut(k, (math.cos(a) * r, 0.46, math.sin(a) * r), -a + math.pi / 2 + h.g(0.3), pin="foot", scale=h.u(0.7, 1.0), lean=-0.35, bow=0.12, cells=(3, 3))
    for k, a in enumerate((0.3, 1.9, 3.6, 5.1)):
        q.spot(f"torget-kant-{k}", "sit", (math.sin(a) * (R + 0.12), 0.505, math.cos(a) * (R + 0.12)), a)
    q.spot("torget-prat", "talk", (math.sin(4.5) * (R + 0.95), 0, math.cos(4.5) * (R + 0.95)), 4.9 + math.pi)


def village_life():
    h = Hand(43); y = BY; square_tree(h, 476.2, -100.6, y); HX = HUTS
    # strings of light over the square, from the lamp to the tree to the poles
    [pile(h, x, z, y + 3.9, 0.075, 0.03, tint=WOOD) for x, z in ((465.3, -103.7), (482.7, -98.6))]
    lights(h, (465.3, y + 3.8, -103.7), (476.9, y + 4.1, -100.3), 0.7, 11); lights(h, (476.9, y + 4.2, -100.3), (482.7, y + 3.8, -98.6), 0.45, 6); lights(h, (476.7, y + 4.0, -100.4), (470.4, y + 3.55, -94.4), 0.5, 7)
    # three mats with what the sun is drying, and the woman who moves them after the shade
    for k, (x, z, a, c) in enumerate(((469.4, -102.4, 0.1, lin("#c9402a")), (471.0, -102.6, -0.06, lin("#dba033")), (472.4, -102.2, 0.16, lin("#8a5a34")))):
        q = W.on(x, y, z, a); q.add(slab(-0.6, 0.6, 0.004, 0.02, -0.42, 0.42, STRAW), "thatch", along=(1, 0, 0), off=0); n = 44; u, v = h.u(-0.52, 0.52, n), h.u(-0.35, 0.35, n); q.add([ball(0.035 if k != 2 else 0.028, h.tone(c, 0.12), sides=5, rings=3, at=(float(a_), 0.036, float(b_))) for a_, b_ in zip(u, v)], "painted")
    W.spot("torget-torka", "work", (470.2, y, -101.4), math.pi, "moving the chillies after the sun"); W.put("basket", (468.4, y, -102.1), 0.3); W.put("basket", (468.2, y, -101.5), 1.2)
    # the game that has been going on since Easter
    q = W.on(479.2, y, -102.5, 0.1); q.put("table_cafe", (0, 0, 0)); q.add([slab(-0.2, 0.2, 0.752, 0.766, -0.2, 0.2, lin("#e9d7b2"))] + [slab(-0.2 + i * 0.05, -0.15 + i * 0.05, 0.766, 0.769, -0.2 + j * 0.05, -0.15 + j * 0.05, lin("#5a3a28")) for i in range(8) for j in range(8) if (i + j) % 2], "painted"); q.add([lathe([(0.013, 0), (0.009, 0.02), (0.012, 0.04), (0, 0.055 + 0.01 * (k % 3))], 6, CHALK if k % 2 else TAR * 2).at(-0.175 + 0.05 * ((k * 5) % 8), 0.769, -0.175 + 0.05 * ((k * 3 + k // 3) % 8)) for k in range(13)], "painted")
    q.put("stool", (-0.62, 0, 0.0), 0.0); q.put("stool", (0.62, 0, 0.05), 0.0); q.spot("schack-a", "sit", (-0.62, 0.45, 0.0), math.pi / 2, "thinking, since Easter"); q.spot("schack-b", "sit", (0.62, 0.45, 0.05), -math.pi / 2)
    # the boat that has been nearly ready for some years
    W.spot("torget-batbygg", "work", (478.95, y, -98.05), 2.77, "caulking, slowly"); W.put("paint_tins", (479.9, y, -97.75), 0.7); W.put("bucket", (478.2, y, -98.0), 0.0)
    # what grows: each house its own
    for id, kinds, at in (("h1", ("bougain_b", "leaves_a"), -1), ("h2", ("bougain_a", "bougain_a", "leaves_a"), 1), ("h3", ("creeper", "leaves_b"), -1), ("h4", ("bougain_c", "leaves_a"), 1), ("h5", ("creeper", "bougain_b"), -1), ("h6", ("bougain_a", "leaves_a"), 1), ("h7", ("bougain_c", "bougain_a", "leaves_a"), 1), ("h8", ("leaves_b", "bougain_b"), 1), ("h9", ("bougain_a", "leaves_a"), -1), ("h10", ("creeper", "creeper", "leaves_a"), 1), ("h11", ("bougain_a", "bougain_b", "leaves_a"), 1), ("skolan", ("bougain_b", "leaves_a"), -1)):
        f = HX[id]; X, zp = at * (f.w / 2 - 0.1), (f.dz / 2 + 0.02 if f.across or not f.porch else f.dz / 2 + f.porch * 0.84); q = f.on(0, 0, zp); top = f.high - 0.05
        vine(q, h, [(X, 0.05, 0.02), (X + 0.03, top * 0.55, 0.03), (X, top, 0.05), (X - at * f.w * 0.22, top + 0.06, 0.1), (X - at * f.w * 0.4, top + 0.05, 0.12)], 22, kinds, 0.24, (0.4, 0.7)); drift(f, h, (X, 0.0, zp + 0.12), 5, 0.24, ("fern", "flowers_a", "big_leaf"), (0.35, 0.6)); f.put("pot_empty", (X, 0, zp + 0.1), 0.4)
    # floats and fenders under the edges, a rope to hold on to, weed where the water has been
    for (x, z) in ((464.8, -101.5), (464.8, -98.0), (483.2, -106.0 + 3.0), (470.5, -91.9)):
        W.put("fender_tyre", (x, y - 0.05, z), -math.pi / 2 if x < 470 else math.pi / 2 if x > 480 else 0.0)
    M = W.on(474, 2.55, -85.6)
    for x in (-6.8, 6.8):   # the meeting house is dressed for the evening, every evening
        vine(M.on(0, 0, -4.05, math.pi), h, [(-x, 0.02, 0.05), (-x + 0.02, 1.5, 0.12), (-x, 2.6, 0.14), (-x + (1.9 if x > 0 else -1.9), 2.74, 0.16)], 26, ("bougain_a", "bougain_a", "bougain_b", "leaves_a"), 0.3, (0.5, 0.85))
    for x in (-6.2, -3.4, 3.4, 6.2):
        M.put("pot_fern" if abs(x) > 5 else "pot_geranium", (x, 0, -4.7), x)


def planted(f, h, at, yaw=0.0, kinds=("flowers_a", "fern", "bougain_a", "flowers_b", "grass_a", "bougain_a"), n=10):
    """One of the four hundred, at work as a flower bed."""
    q = tub(f, h, at, yaw, fill=lin("#6b5a3d"))
    for i in range(n):
        q.cut(kinds[i % len(kinds)], (h.g(0.09), 0.46, -0.52 + 1.04 * (i + 0.5) / n), h.u(0, TAU), pin="foot", scale=h.u(0.5, 0.85), cells=(3, 3), bow=0.1, lean=h.u(-0.35, 0.35))
    return q


def wreck_life():
    """What has gone aboard since her crew went ashore."""
    h = Hand(44); FA, AF, _ = SHIP.f; DK, BD = 3.4, 5.85
    for x, z, f, a, y in ((3.05, -6.9, AF, 0.06, DK), (-3.2, -1.9, AF, -0.04, DK), (3.0, 7.5, FA, 0.05, DK), (-3.1, 9.6, FA, 0.0, DK), (3.1, -9.6, AF, 0.02, BD)):
        planted(f, h, (x, y, z), a, ("flowers_a", "fern", "bougain_a", "flowers_b", "grass_a", "bougain_b") if x > 0 else ("big_leaf", "fern", "bougain_c", "fern", "flowers_b", "bougain_c"))
    for x in np.linspace(-3.3, 3.3, 10):   # from the torn edges, where the rain runs off
        AF.cut("moss_hang", (x, DK - 0.12, 1.05 + 0.4 * math.sin(x * 1.5 + 1)), h.g(0.25), pin="top", scale=h.u(0.7, 1.4), cells=(3, 3)); FA.cut("moss_hang", (x + 0.2, DK - 0.12, 4.55 + 0.4 * math.sin(x * 1.7)), math.pi + h.g(0.25), pin="top", scale=h.u(0.7, 1.4), cells=(3, 3))
    for f, zs in ((AF, (-15.0, -13.4, -11.0, -8.4, -5.8, -3.6, -0.8)), (FA, (5.6, 8.2, 10.4))):   # and along the low side, where it gathers
        for z in zs:
            x = float(deck_half(z)) - 0.26; drift(f, h, (x, DK, z + h.g(0.2)), 3, 0.24, ("fern", "grass_a", "flowers_a"), (0.35, 0.6))
    vine(AF.on(0, 0, -8.97), h, [(2.75, DK, 0.05), (2.7, DK + 1.2, 0.05), (2.75, DK + 2.05, 0.06), (1.7, DK + 2.15, 0.08), (0.9, DK + 2.05, 0.08)], 26, ("creeper", "bougain_b", "leaves_b"), 0.26, (0.4, 0.7)); vine(FA.on(0, 0, 11.69, math.pi), h, [(3.2, DK, 0.05), (3.1, DK + 1.1, 0.05), (3.0, DK + 1.95, 0.06), (1.9, DK + 2.05, 0.07)], 20, ("bougain_a", "leaves_a", "bougain_a"), 0.26, (0.4, 0.7))
    vine(AF.on(2.34, 0, -10.99, math.pi / 2), h, [(-1.7, BD, 0.04), (-1.6, BD + 1.3, 0.05), (-1.3, BD + 2.2, 0.06)], 12, ("creeper", "leaves_b"), 0.2, (0.35, 0.55))


def mess_life():
    """Somebody has moved in, a little: what hangs on the walls of the mess is what they had."""
    AF = SHIP.f[1]; DK = 3.4; back = AF.on(0, DK, -16.31); left = AF.on(-2.81, DK, -13.4, math.pi / 2)
    back.put("picture_a", (-2.0, 1.45, 0.0)); back.put("picture_c", (-1.05, 1.3, 0.0)); back.put("lifebuoy", (1.5, 1.4, 0.05)); back.cut("sign_lugn", (1.5, 1.86, 0.012), wide=1.15, high=0.32, turn=0.03)
    left.cut("poster_sill", (-0.35, 1.3, 0.012), turn=0.03); left.cut("poster_mormor", (0.35, 1.34, 0.012), turn=-0.02); AF.add([lathe([(r, 0.0), (r, 0.03 + 0.004 * k), (0, 0.032 + 0.004 * k)], 20, t).at(0.2, DK, -13.6) for k, (r, t) in enumerate(((0.86, CORAL), (0.7, WHITE), (0.56, SEA), (0.42, MUSTARD), (0.27, WHITE), (0.14, CORAL)))], "rope")   # a rug that leans with the floor: loose things stand level
    AF.put("books", (1.25, DK + 0.79, -11.35), 0.6); AF.put("lantern_stand", (2.1, DK + 0.79, -11.1), 0.0)


def isles_life():
    h = Hand(45); G = lambda x, z: float(ground(x, z))
    # lanterns from palm to palm over the long table; a bed of flowers at the landing
    lights(h, (457.5, G(457.4, 226.4) + 3.9, 226.3), (466.3, G(466.4, 218.6) + 4.3, 218.8), 0.8, 10); lights(h, (463.65, G(463.6, 228.6) + 3.6, 228.8), (466.2, G(466.4, 218.6) + 4.1, 219.0), 0.7, 9, (WHITE, ROSE, MUSTARD))
    planted(W, h, (452.6, G(452.6, 203.6), 203.6), 0.8); planted(W, h, (586.8, G(586.8, 100.6), 100.6), 1.6, ("bougain_c", "fern", "flowers_b", "bougain_b"))
    # the hut's corner posts have been overgrown by whoever got here first
    f = W.on(470.5, G(470.5, 232.5) + 0.42, 232.5, -2.5); w, dz = 5.0, 4.0
    for s in (-1, 1):
        vine(f.on(s * (w / 2 - 0.2), 0, dz / 2 - 0.1), h, [(0, -0.35, 0.05), (0.02, 1.0, 0.08), (0, 2.2, 0.1), (-s * 0.9, 2.42, 0.14)], 16, ("bougain_a", "leaves_a", "bougain_a") if s > 0 else ("creeper", "leaves_b", "bougain_c"), 0.24, (0.4, 0.7)); drift(f, h, (s * 2.6, -0.42, 2.7), 5, 0.4, ("fern", "flowers_a", "big_leaf"), (0.5, 0.8))
    y = max(G(593 + a, 95.6 + b) for a in (-1.8, 1.8) for b in (-1.6, 1.6)) + 0.12; f = W.on(593.0, y, 95.6, -math.pi / 2 - 0.12)
    vine(f.on(0, 0, 1.52), h, [(-1.86, -0.6, 0.05), (-1.84, 0.8, 0.05), (-1.84, 1.9, 0.06), (-1.6, 2.45, 0.1)], 20, ("bougain_b", "bougain_a", "leaves_a"), 0.24, (0.4, 0.7)); drift(f, h, (1.8, -0.5, 1.8), 5, 0.35, ("fern", "flowers_b", "grass_a"), (0.45, 0.75)); drift(f, h, (-1.9, -0.5, 1.8), 4, 0.3, ("fern", "flowers_b", "grass_a"), (0.45, 0.75))


def bandstand():
    """Dance on the pier, every night until the band tires. The band is a guitar, a barrel and a bath tub."""
    h = Hand(46); q = W.on(-94.32, QY, -14.4, math.pi / 2); y = 0.32   # its front looks across the quay
    deck(q, h, -2.1, 2.1, -1.0, 1.0, y, "x", 0.19, joists=1.3, solid=0.32, low=0.2); q.add([slab(-2.1 + i * 0.6, -1.5 + i * 0.6, 0.03, y - 0.03, 1.0, 1.02, (CORAL, WHITE)[i % 2], 0.0) for i in range(7)], "painted")
    # the scene behind them: a sun that has been going down since the paint dried
    g = []; n = 21; w = 4.2 / n
    for i in range(n):
        x = -2.1 + (i + 0.5) * w; top = 2.45 + 0.42 * math.cos(x * 0.75); sea = 0.95 + 0.13 * math.sin(x * 2.6 + 0.6); k = 0.95 ** 2 - (x - 0.35) ** 2; sun = 0.98 + math.sqrt(k) if k > 0 else 0
        for a, b, c in ((y, sea - 0.28, TEAL), (sea - 0.28, sea, SEA), (sea, max(sea, sun), CORAL), (max(sea, sun), top, MUSTARD if abs(x - 0.35) < 1.35 else ROSE)):
            if b - a > 0.03:
                g.append(slab(x - w / 2 + 0.004, x + w / 2 - 0.004, a, b, -0.97, -0.94, h.tone(c, 0.05)))
    q.add(g, "painted", along=(0, 1, 0), small=False); q.add([beam((-2.1, yy, -1.0), (2.1, yy, -1.0), 0.05, 0.1, WOOD2) for yy in (0.7, 1.9)] + [beam((s * 2.02, 0, -1.0), (s * 2.02, 2.75, -1.0), 0.1, 0.1, WOOD2) for s in (-1, 1)] + [beam((s * 2.02, y, 0.92), (s * 2.02, 2.42, 0.92), 0.09, 0.09, WHITE) for s in (-1, 1)], "timber"); q.block(-2.1, 2.1, y, 2.6, -1.03, -0.93); [q.block(s * 2.02 - 0.05, s * 2.02 + 0.05, y, 2.4, 0.87, 0.97) for s in (-1, 1)]
    awning(q.on(0, 0, -0.98), h, -2.3, 2.3, 2.92, 2.15, 0.42, (TEAL, WHITE), 11)
    # the band
    q.put("stool", (-1.25, y, -0.1), 0.2); q.put("guitar", (-0.75, y, -0.6), 0.3); q.put("barrel", (0.1, y, -0.05), 0.0, tint=CORAL); q.add([pole((-0.12, y + 0.93, 0.1), (0.22, y + 1.0, -0.2), 0.012, WOODNEW, segs=1, sides=5), pole((0.3, y + 0.93, 0.15), (0.05, y + 0.99, -0.12), 0.012, WOODNEW, segs=1, sides=5)], "timber")
    tub(q, h, (1.35, y + 0.61, -0.25), 0.3, tip=math.pi); q.add([pole((1.75, y + 0.05, -0.35), (1.62, y + 1.75, -0.3), 0.022, WOOD, segs=1, sides=6), rope([(1.62, y + 1.72, -0.3), (1.35, y + 0.63, -0.25)], 0.006, ROPE, 4)], "timber"); q.add([pole((-0.55, y, 0.62), (-0.55, y + 1.42, 0.62), 0.013, IRON * 1.4, segs=1, sides=6), ball(0.045, IRON, sides=8, rings=6, at=(-0.55, y + 1.46, 0.64)), lathe([(0, 0), (0.16, 0), (0.15, 0.03), (0, 0.04)], 10, IRON).at(-0.55, y, 0.62)], "metal")
    q.spot("band-gitarr", "play", (-1.2, y, 0.25), 0.1, "the guitar"); q.spot("band-tunna", "dance", (0.1, y, -0.64), 0.0, "the barrel"); q.spot("band-badkar", "dance", (1.0, y, 0.35), -0.1, "the bath tub, which is the bass"); q.lamp((0.0, 2.25, 0.75), power=1.1)
    for i, (x, z, u, w) in enumerate(((-91.9, -14.9, -91.3, -14.1), (-92.4, -12.7, -91.6, -12.2), (-92.7, -16.9, -91.8, -17.2))):   # two and two, face to face
        W.spot(f"bryggan-dans-{2 * i}", "dance", (x, QY, z), math.atan2(u - x, w - z)); W.spot(f"bryggan-dans-{2 * i + 1}", "dance", (u, QY, w), math.atan2(x - u, z - w))
    # light over it all, criss and cross
    P = {k: (x, QY + 3.55, z) for k, (x, z) in dict(a=(-95.2, -18.9), b=(-88.75, -18.4), c=(-95.38, -12.1), d=(-88.75, -9.0)).items()}
    for x, y_, z in P.values():
        W.add([pole((x, QY - 0.02, z), (x, y_ + 0.08, z), 0.045, h.tone(TEAL * 0.8, 0.03), segs=1, sides=7), ball(0.07, CORAL, sides=8, rings=5, at=(x, y_ + 0.12, z))], "painted"); W.block(x - 0.05, x + 0.05, QY, y_, z - 0.05, z + 0.05)
    lights(h, P["a"], P["d"], 0.6, 11); lights(h, P["b"], P["c"], 0.75, 10); lights(h, P["a"], P["b"], 0.4, 7); lights(h, P["c"], P["d"], 0.4, 7)


def loft_life():
    """Where nets are made longer than anybody has asked for."""
    h = Hand(47); c = W.on(497.2, 7.4, -53.4, -1.45); q = boxed(c, 5.2, 5.2)
    # the bench along the left wall, with twine, a needle, a half-made mesh
    c.add([slab(-2.42, -1.78, 0.8, 0.86, 0.75, 2.35, WOOD3, 0.012)], "timber", along=(0, 0, 1)); c.add([beam((x, 0, z), (x, 0.8, z), 0.07, 0.07, WOOD2) for x in (-2.36, -1.84) for z in (0.85, 2.25)] + [slab(-2.4, -1.8, 0.28, 0.32, 0.85, 2.25, WOOD2)], "timber"); c.block(-2.42, -1.78, 0.75, 0.86, 0.75, 2.35)
    c.add([lathe([(0, -0.07), (0.06, -0.06), (0.09, 0), (0.06, 0.06), (0, 0.07)], 9, t).at(-2.15, 0.93, z) for t, z in ((NET * 1.6, 1.0), (CORAL, 1.24), (ROPE, 1.47))] + [lathe([(0, 0), (0.05, 0), (0.05, 0.26), (0, 0.26)], 8, t).at(-2.1, 0.32, z) for t, z in ((NET, 1.05), (NET * 1.5, 1.2), (ROPE, 1.36), (ROPE * 0.8, 1.52))], "rope"); c.cut("net_fish", (-1.95, 0.86, 1.95), -math.pi / 2, wide=0.7, high=0.7, pin="top", tint=NET * 1.6); c.put("lantern_stand", (-2.2, 0.86, 2.15), 0.3); c.put("stool", (-1.35, 0, 1.4), 0.2); c.put("radio", (-2.2, 0.32, 1.95), math.pi / 2)
    # floats on nails, all round, sorted by colour by somebody who had an evening to spare
    for name in ("back", "right"):
        n = 12
        for i in range(n):
            x = -2.3 + 4.6 * i / (n - 1)
            if abs(x) > 0.75:
                t = ((CORAL, CORAL, MUSTARD, MUSTARD, WHITE, WHITE) + (SEA, SEA, BLUE, BLUE, GREEN, GREEN))[i]; q[name].add([ball(0.09, h.tone(t, 0.05), sides=9, rings=6, at=(x, 1.62 + 0.05 * (i % 2), -0.21)), pole((x, 1.72, -0.21), (x, 1.92, -0.13), 0.006, ROPE, segs=1, sides=4)], "painted")
    q["back"].on(0, 0, -0.12, math.pi).cut("poster_sill", (1.55, 1.1, 0.0), turn=0.04); c.put("sacks", (2.0, 0, -1.9), 0.6); c.put("crate_stack", (1.95, 0, 1.95), 0.1, tint=SEA); c.put("oars", (2.35, 0, 0.9), -math.pi / 2, 0.8)


WALK = {}


def main():
    if wants("pier"):
        quay(); pier(); fish_landing(); boats(); bath_house(); breakwater(); boat_shed(); bathers(); quay_life(); bandstand(); bath_life()
    if wants("byn"):
        village(); village_life(); loft_life()
    if wants("wreck"):
        wreck_(); wreck_life(); mess_life()
    if wants("isles"):
        isles(); isles_life()
    routes(); walks(); names()


if __name__ == "__main__":
    main()
    if os.environ.get("PILES"):   # what a board can run into, as the rows of content/piles.ts: x, z, radius, how high. Nothing is written
        print("\n".join(f"  [{x:.2f}, {z:.2f}, {r:.2f}, {t:.2f}]," for x, z, r, t in PILES))
    else:
        d.finish(out_dir())
