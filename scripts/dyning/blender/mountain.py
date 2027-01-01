"""
Surferdude: the mountain. The road Serpentinen and what stands along it, the
fields below it, the lookout Utsikten, the radio station with its mast, the
short cut down to the town, and the top.

    python scripts/dyning/blender/mountain.py OUT_DIR [--only=mast,station] [--look=NAME,NAME] [--dry]

writes mountain.raw and mountain.json (kit.py says what they are). headland.py,
the lighthouse, is built with the first half of this file.

Measures are the world's: metres, x east, y up, z south. A Site is a corner of
it with straight axes of its own: a yaw of 0 has its front to the south (+z)
and its left hand to the east (+x), and grows towards the east.
"""
from kit import *

SCRATCH = os.environ.get("DYNING_LOOKS") or os.path.join(OUT, "looks")

# ----------------------------------------------------------------------
# colours: the house paints of Saltvik, and what rock and wood are here
# ----------------------------------------------------------------------
LIME = "#f4ecdd"; OCHRE = "#dba55a"; CORAL = "#d9684c"; SEAGREEN = "#7fb09c"; BLUE = "#7fa8bf"; MUSTARD = "#d9a53a"; TEAL = "#3f8f86"
RED = "#c43a2b"; WHITE = "#f1ede4"; IRON = "#4a4542"; STEEL = "#a9b0b0"; TAR = "#3a3431"; CREAM = "#efe2c4"; RUST = "#9a5b38"
OLDWOOD = "#c9b79b"; WARM = "#d8b68a"; DARKWOOD = "#8a6a4c"; STONE = "#ffffff"; MOSSY = "#dfe6cf"; GRASS = "#cfd8a6"


# ----------------------------------------------------------------------
# shapes the kit does not have
# ----------------------------------------------------------------------
_S = np.array([[s if k == a else (u if k == (a + 1) % 3 else v) for k in range(3)] for a in range(3) for s in (0, 1) for u in (0, 1) for v in (0, 1)])
_A = np.repeat(np.arange(3), 8)
_AT = {(int(a), *map(int, s)): i for i, (a, s) in enumerate(zip(_A, _S))}


def _cube_net():
    t, face = [], []
    for a in range(3):
        b, e = (a + 1) % 3, (a + 2) % 3
        for s in (0, 1):
            q = []
            for u, v in ((0, 0), (1, 0), (1, 1), (0, 1)):
                k = [0, 0, 0]; k[a] = s; k[b] = u; k[e] = v; q.append(_AT[(a, *k)])
            t += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]; face += [a * 2 + s] * 2
    for c in range(3):
        a, b = (c + 1) % 3, (c + 2) % 3
        for sa in (0, 1):
            for sb in (0, 1):
                q = []
                for f, w in ((a, 0), (a, 1), (b, 1), (b, 0)):
                    k = [0, 0, 0]; k[a] = sa; k[b] = sb; k[c] = w; q.append(_AT[(f, *k)])
                t += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]; face += [6 + a * 2 + sa] * 2
    for s in np.ndindex(2, 2, 2):
        t.append(tuple(_AT[(a, *s)] for a in range(3))); face.append(12)
    return np.array(t), np.array(face)


_T, _F = _cube_net()


def cubes(lo, hi, ch=0.02, col=(1, 1, 1), jitter=0.0, hand=None, turn=None, skip=()):
    """Many blocks at once, all their edges and corners taken off, each a little crooked. lo, hi: (n, 3). turn: a matrix each,
    about its middle. skip: faces nobody sees (0 and 1 are -x and +x, 2 and 3 -y and +y, 4 and 5 -z and +z)."""
    lo, hi = np.atleast_2d(np.asarray(lo, float)), np.atleast_2d(np.asarray(hi, float)); n = len(lo); size = hi - lo
    c = np.minimum(np.broadcast_to(np.asarray(ch, float), (n,)), 0.42 * size.min(1))
    S = _S[None].astype(float); inset = np.where(_S[None] > 0, -1.0, 1.0) * c[:, None, None] * (np.arange(3)[None, None] != _A[None, :, None])
    p = lo[:, None] + S * size[:, None] + inset
    if jitter:
        h = hand or Hand(3); J = h.g(jitter, (n, 2, 2, 2, 3)) * size[:, None, None, None]
        w = (p - lo[:, None]) / size[:, None]; x, y, z = w[..., 0:1], w[..., 1:2], w[..., 2:3]
        for i in (0, 1):
            for j in (0, 1):
                for k in (0, 1):
                    p = p + (x if i else 1 - x) * (y if j else 1 - y) * (z if k else 1 - z) * J[:, i, j, k][:, None]
    q = p.reshape(n, 6, 4, 3); nn = np.cross(q[:, :, 2] - q[:, :, 0], q[:, :, 3] - q[:, :, 1])   # order in a face: 00 01 10 11
    nn = np.cross(q[:, :, 3] - q[:, :, 0], q[:, :, 1] - q[:, :, 2])
    ax = np.zeros((6, 3)); ax[np.arange(6), np.arange(6) // 2] = np.where(np.arange(6) % 2, 1, -1); nn = nn * np.sign((nn * ax[None]).sum(-1, keepdims=True) + 1e-12)
    nn = np.repeat(unit(nn)[:, :, None], 4, 2).reshape(n, 24, 3)
    if turn is not None:
        m = (lo + hi)[:, None] / 2; T = np.asarray(turn, float).reshape(-1, 3, 3); p = np.einsum("nij,nkj->nki", np.broadcast_to(T, (n, 3, 3)), p - m) + m; nn = np.einsum("nij,nkj->nki", np.broadcast_to(T, (n, 3, 3)), nn)
    keep = np.ones(len(_T), bool) if np.any(np.asarray(ch)) else _F < 6   # sharp edges have no bevels
    for f in skip:
        keep &= (_F != f) & (_F != 6 + f) & ~((_F == 12) & ((_S[_T][:, :, f // 2] == f % 2).all(1)))
        # the bevels round a face that is not there go too: those between it and its neighbours
        keep &= ~((_F >= 6) & (_F < 12) & (_S[_T][:, :, f // 2] == f % 2).all(1) & ((_A[_T] == f // 2).any(1)))
    t = (_T[keep][None] + np.arange(n)[:, None, None] * 24).reshape(-1, 3); col = np.asarray(col, float)
    C = np.repeat(np.broadcast_to(col, (n, 3))[:, None], 24, 1).reshape(-1, 3)
    return raw(p.reshape(-1, 3), t, nn.reshape(-1, 3), C)


def cube(x0, x1, y0, y1, z0, z1, ch=0.02, col=(1, 1, 1), skip=()):
    return cubes([[x0, y0, z0]], [[x1, y1, z1]], ch, col, skip=skip)


def raw(p, t, n, c, uv=None):
    """A Geo from arrays that are right already, but for the way its triangles are wound."""
    k = len(p); g = Geo.__new__(Geo); g.p = np.asarray(p, float); g.t = np.asarray(t, int); g.n = np.broadcast_to(np.asarray(n, float), (k, 3)).copy(); g.c = np.broadcast_to(np.asarray(c, float), (k, 3)).copy()
    g.w = np.zeros((k, 2)); g.uv = np.zeros((k, 2)) if uv is None else uv; g.e = np.zeros(k); g.kin = np.zeros(k, int); g.m = "wood"; g.whole = False; g.wind_up(); return g


def flat(what):
    if what is None:
        return
    if isinstance(what, bpy.types.Object):
        yield from_object(what)
    elif isinstance(what, Piece):
        yield from what.g
    elif isinstance(what, (list, tuple)):
        for q in what:
            yield from flat(q)
    else:
        yield what


def laid(g, along=None, off=(0.0, 0.0)):
    """The kit's way of laying a surface on, in the thing's own axes: a house that stands askew keeps straight boards."""
    p, t = g.p, g.t; F = np.eye(3)
    if along is not None:
        y = unit(np.asarray(along, float)); x = np.array([0.0, 1, 0]) if abs(y[1]) < 0.9 else np.array([1.0, 0, 0]); z = unit(np.cross(x, y)); F = np.stack([np.cross(y, z), y, z])
    L = p @ F.T; fn = np.cross(L[t[:, 1]] - L[t[:, 0]], L[t[:, 2]] - L[t[:, 0]]); ax = np.argmax(np.abs(fn) * (1.0, 1.02, 1.01), 1)
    u, inv = np.unique((t * 3 + ax[:, None]).ravel(), return_inverse=True); old, side = u // 3, u % 3; l = L[old]
    uv = np.where((side == 0)[:, None], l[:, [2, 1]], np.where((side == 1)[:, None], l[:, [0, 2]], l[:, [0, 1]])) + np.asarray(off, float)
    h = Geo.__new__(Geo); h.p = p[old]; h.t = inv.reshape(-1, 3); h.n = g.n[old]; h.c = g.c[old]; h.w = g.w[old]; h.uv = uv; h.e = g.e[old]; h.kin = g.kin[old]; h.m = g.m; h.whole = False
    return h


class Site:
    """A corner of the world with its own straight axes: build in it as if it stood at the origin and looked south."""

    def __init__(self, d, at=(0, 0, 0), yaw=0.0, off=None):
        self.d = d; self.o = np.asarray(at, float); self.yaw = float(yaw); self.M = RY(self.yaw)
        self.off = (0.0, 0.0) if off is None and yaw == 0 and not np.any(self.o) else off if off is not None else (float(self.o[0] * 0.37 % 7), float(self.o[2] * 0.61 % 7))
        self.hand = Hand(int(abs(self.o[0] * 13 + self.o[2] * 7 + self.o[1] * 3)) + 11)

    def w(self, p):
        return np.asarray(p, float) @ self.M.T + self.o

    def v(self, q):
        return np.asarray(q, float) @ self.M.T

    def gy(self, x, z):
        """How high the ground is there, in this place's own measure."""
        q = self.w((x, 0, z)); return ground(float(q[0]), float(q[2])) - self.o[1]

    def sub(self, at, yaw=0.0):
        return Site(self.d, self.w(at), self.yaw + yaw)

    def add(self, what, layer, tint=None, along=None, uv="box", solid=False, off=None, **k):
        for g in flat(what):
            if not len(g.t):
                continue
            h = laid(g, along, self.off if off is None else off) if uv == "box" else g.copy()
            h.xf(self.M, self.o); self.d.add(h, layer, tint, uv="own", solid=solid, **k)
        return self

    def hard(self, what, fabric="stone", hold=0):
        for g in flat(what):
            self.d.solid(g.copy().xf(self.M, self.o), fabric, hold)
        return self

    def block(self, x0, x1, y0, y1, z0, z1, fabric="stone", hold=0):
        return self.hard(slab(x0, x1, y0, y1, z0, z1), fabric, hold)

    def box(self, x0, x1, y0, y1, z0, z1, layer, tint=None, ch=0.02, solid=True, skip=(), fabric=None, hold=0, **k):
        """Seen with its edges off, felt with clean ones."""
        self.add(cube(x0, x1, y0, y1, z0, z1, ch, skip=skip), layer, tint, **k)
        if solid:
            self.block(x0, x1, y0, y1, z0, z1, fabric or LAYERS[layer][1], hold)
        return self

    def put(self, name, at, yaw=0.0, scale=1.0, tint=None):
        self.d.put(name, self.w(at), self.yaw + yaw, scale, tint); return self

    def lamp(self, at, *a, **k):
        self.d.lamp(self.w(at), *a, **k); return self

    def line(self, kind, a, b, yaw=None):
        self.d.line(kind, self.w(a), self.w(b), None if yaw is None else wrap(self.yaw + yaw)); return self

    def spot(self, id, kind, at, yaw=0.0, note=None):
        self.d.spot(id, kind, self.w(at), wrap(self.yaw + yaw), note); return self

    def walk(self, pts):
        self.d.walk([self.w(q) for q in pts]); return self


def wrap(a):
    return (a + math.pi) % TAU - math.pi


def heading(a, b):
    """The yaw of looking from a to b."""
    return math.atan2(b[0] - a[0], b[2 if len(b) > 2 else 1] - a[2 if len(a) > 2 else 1])


# ---------------------------------------------------------------- words, as things: cut out of something and screwed on
_WORDS = {}


def words(text, size=0.3, deep=0.02, fine=2, bold=0.0):
    """Letters in the xy plane, looking to +z, their middle at the origin."""
    key = (text, size, deep, fine, bold)
    if key not in _WORDS:
        cu = bpy.data.curves.new("words", "FONT"); cu.body = text; cu.size = size; cu.extrude = deep / 2; cu.offset = bold; cu.align_x = "CENTER"; cu.align_y = "CENTER"; cu.resolution_u = fine
        ob = bpy.data.objects.new("words", cu); bpy.context.scene.collection.objects.link(ob); bpy.context.view_layer.update(); g = from_object(ob); bpy.data.objects.remove(ob); bpy.data.curves.remove(cu); g.c[:] = 1; _WORDS[key] = g
    return _WORDS[key].copy()


# ---------------------------------------------------------------- things that are built again and again, never twice alike
def ladder(s, x, y0, y1, z, face, wide=0.42, tint=WHITE, layer="metal", lean=0.0, over=0.95, r=0.022, step=0.3):
    """Upright at (x, z), climbed looking `face` (yaw in the site). lean: how far its top is from its foot, along `face`. Goes `over` past y1 with its rails."""
    f = np.array([math.sin(face), 0, math.cos(face)]); a = np.array([math.cos(face), 0, -math.sin(face)]); foot = np.array([x, y0, z]); top = np.array([x, y1, z]) + f * lean; up = (top - foot) / max(0.01, y1 - y0)
    for q in (-1, 1):
        s.add(pole(foot + a * q * wide / 2 - up * 0.15, top + a * q * wide / 2 + up * over, r * 1.25, (1, 1, 1), sides=6, segs=1), layer, tint, small=True, longest=6.0)
    n = int((y1 - y0 + over * 0.4) / step)
    s.add([pole(foot + up * (0.18 + i * step) - a * wide / 2, foot + up * (0.18 + i * step) + a * wide / 2, r * 0.8, (1, 1, 1), sides=5, segs=1, cap=(False, False)) for i in range(n)], layer, tint, small=True)
    s.line("ladder", foot, top, face)
    return s


def rail(s, pts, h=1.0, kind="iron", every=1.7, tint=None, solid=True, mid=2, hold=0, ends=(True, True), seed=0):
    """A railing along points (its foot), with an unseen board in its place for him to vault."""
    pts = np.asarray(pts, float); up = np.array([0, 1.0, 0]); hand = Hand(seed + 5)
    for a, b in zip(pts[:-1], pts[1:]):
        L = np.linalg.norm(b - a); n = max(1, round(L / every)); t = (b - a) / L; side = unit(np.cross(up, t))
        for i in range(n + 1):
            if i == n and not np.allclose(b, pts[-1]):
                continue
            if (i == 0 and np.allclose(a, pts[0]) and not ends[0]) or (i == n and not ends[1]):
                continue
            q = a + (b - a) * i / n
            if kind == "iron":
                s.add(beam(q - up * 0.05, q + up * h, 0.045, 0.045, (1, 1, 1), ch=0.006, up=t), "metal", tint or IRON, small=True, longest=4.0)
            elif kind == "wood":
                s.add(beam(q - up * 0.25, q + up * (h + 0.04), 0.095, 0.095, (1, 1, 1), ch=0.012, up=t), "timber", hand.tone(colour(tint or OLDWOOD), 0.06), along=up, small=True, longest=4.0)
            else:
                s.add(pole(q - up * 0.05, q + up * h, 0.028, (1, 1, 1), sides=7, segs=1), "metal", tint or WHITE, small=True, longest=4.0)
        for j in range(mid + 1):
            y = h if j == mid else h * (j + 0.6) / (mid + 0.45); A, B = a + up * y, b + up * y
            if kind == "iron":
                s.add(beam(A, B, 0.055 if j == mid else 0.028, 0.03 if j == mid else 0.028, (1, 1, 1), ch=0.006), "metal", tint or IRON, small=True, longest=4.0)
            elif kind == "wood":
                s.add(beam(A, B, 0.14 if j == mid else 0.045, 0.045 if j == mid else 0.11, (1, 1, 1), ch=0.01), "timber", hand.tone(colour(tint or OLDWOOD), 0.06), along=t, small=True, longest=4.0)
            else:
                s.add(pole(A, B, 0.028 if j == mid else 0.018, (1, 1, 1), sides=7, segs=1), "metal", tint or WHITE, small=True, longest=4.0)
        if solid:
            w = 0.05; q = np.array([a + side * w, a - side * w, b - side * w, b + side * w]); s.hard(hexa(q - up * 0.02, q + up * h), "wood" if kind == "wood" else "metal", hold)
    return s


def hexa(low, high):
    """A solid with four corners below and four above, in the same order."""
    low, high = np.asarray(low, float), np.asarray(high, float); p = np.concatenate([low, high]); m = p.mean(0)
    f = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]; P, T, N = [], [], []
    for q in f:
        a, b, c, d = p[list(q)]; n = np.cross(c - a, d - b); n = n if np.dot(n, (a + b + c + d) / 4 - m) > 0 else -n; k = len(P); P += [a, b, c, d]; N += [n] * 4; T += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
    return raw(np.array(P), T, unit(np.array(N)), (1, 1, 1))


def strip(left, right, y_down=0.0, col=(1, 1, 1)):
    """A flat band between two rows of points (walked from the first to the last, left on the left hand), and nothing under it."""
    l, r = np.asarray(left, float), np.asarray(right, float); n = len(l); p = np.stack([l, r], 1).reshape(-1, 3); i = np.arange(n - 1) * 2
    t = np.concatenate([np.stack([i, i + 1, i + 3], 1), np.stack([i, i + 3, i + 2], 1)]); a = np.gradient((l + r) / 2, axis=0); nn = unit(np.cross(r - l, a)); nn = np.where(nn[:, 1:2] < 0, -nn, nn)
    return raw(p, t, np.repeat(nn, 2, 0), col)


# ---------------------------------------------------------------- stone
def drystone(s, pts, h=1.0, thick=0.5, seed=0, layer="stone_wall", tint=None, caps=True, real=0.35, level=None, foot=0.5, on_ground=True, solid=True, piece=2.4, lean=0.05, capw=(0.24, 0.52), face=0):
    """A wall somebody piled up without mortar: along points (x, z), standing on the ground, its top in level lengths that step with the hill.
    real: how many of its stones stand out by themselves, 0..1. level: a height for all of its top instead. capw: how long the
    stones of its top are. face: 1 or -1 if only its left or its right hand side (walking along it) is ever seen."""
    hand = Hand(seed + 101); P = [np.asarray(q, float) for q in pts]; tint = colour(tint or "#ffffff")
    for a, b in zip(P[:-1], P[1:]):
        L = float(np.linalg.norm(b - a)); n = max(1, round(L / piece)); yaw = math.atan2(b[0] - a[0], b[1] - a[1])
        for i in range(n):
            p, q = a + (b - a) * i / n, a + (b - a) * (i + 1) / n; m = (p + q) / 2; l = L / n; gs = [ground(*(p + (q - p) * t)) for t in (0, 0.5, 1)] if on_ground else [s.o[1]] * 3
            top = (max(gs) + min(gs)) / 2 + h if level is None else level; low = min(gs) - foot; c = Site(s.d, (m[0], 0, m[1]), yaw, off=(0.0, float(i * piece + seed)))
            if top - low < 0.2:
                continue
            tb = thick / 2 + lean * (top - low); g = cube(-1, 1, low, top - (0.13 if caps else 0), -l / 2 - 0.03, l / 2 + 0.03, 0.05); f = (g.p[:, 1] - low) / (top - low); g.p[:, 0] = np.sign(g.p[:, 0]) * (tb + (thick / 2 - tb) * f) * np.abs(g.p[:, 0]); c.add(g, layer, hand.tone(tint, 0.05))
            if solid:
                c.block(-thick / 2, thick / 2, low, top, -l / 2, l / 2, "stone")
            if caps:
                z = -l / 2; lo, hi = [], []
                while z < l / 2 - 0.05:
                    w = min(hand.u(*capw), l / 2 - z + 0.03); k = hand.u(0.10, 0.19); o = hand.u(0.0, 0.05); lo.append((-thick / 2 - o, top - k, z)); hi.append((thick / 2 + hand.u(0, 0.05), top + hand.g(0.012), z + w - 0.012)); z += w
                c.add(cubes(lo, hi, 0.03, np.array([hand.tone(tint, 0.12) for _ in lo]), 0.045, hand, skip=(2,)), layer)
            if real > 0:
                lo, hi = [], []; H = top - 0.16 - max(low, min(gs) - 0.1)
                for k in range(int(real * l * H * 9)):
                    side = face or (-1 if k % 2 else 1); y = top - 0.18 - hand.u(0, 1) ** 1.2 * H; w = hand.u(0.18, 0.44); e = hand.u(0.10, 0.22); x = thick / 2 + lean * (top - y); z = hand.u(-l / 2, l / 2 - w)
                    x0, x1 = (x - 0.10, x + hand.u(0.015, 0.05)) if side > 0 else (-x - hand.u(0.015, 0.05), -x + 0.10); lo.append((x0, y - e, z)); hi.append((x1, y, z + w))
                if lo:
                    c.add(cubes(lo, hi, 0.028, np.array([hand.tone(tint, 0.13) for _ in lo]), 0.06, hand), layer, small=True)
    return s


def slope_path(d, pts, wide=1.5, seed=0, layer="flag", tint=None, steep=0.95, rise=0.24, long=1.25, thick=0.5, skirt="stone_wall", sides=True, up=0.05, curb=0.0, lead=(True, True)):
    """
    A stone path over crooked ground, along points (x, z): level slabs, longer where it is flat, steps where it is steep, each at
    least as high as the ground under it. Gives the middles of what was laid, from the first point to the last: (x, y, z) each.
    """
    P = np.asarray([q[:2] for q in pts], float); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); n = max(3, int(L[-1] / 0.2) + 1); s = np.linspace(0, L[-1], n)
    from scipy.ndimage import gaussian_filter1d
    X = np.stack([np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])], 1); k = int(5 * 1.1)
    Y = np.stack([gaussian_filter1d(X[:, i], k, mode="nearest") for i in (0, 1)], 1); w = np.minimum(1, np.minimum(np.arange(n), np.arange(n)[::-1]) / (k * 2.5))[:, None]; X = X * (1 - w) + Y * w
    T = unit(np.gradient(X, axis=0)); N = np.stack([T[:, 1], -T[:, 0]], 1); hw = wide / 2
    G = np.max([ground(X[:, 0] + N[:, 0] * o, X[:, 1] + N[:, 1] * o) for o in np.linspace(-hw, hw, 5)], 0) + up; low = np.min([ground(X[:, 0] + N[:, 0] * o, X[:, 1] + N[:, 1] * o) for o in np.linspace(-hw, hw, 5)], 0)
    ds = s[1] - s[0]; E = G.copy()
    for i in range(1, n):
        E[i] = max(E[i], E[i - 1] - steep * ds)
    for i in range(n - 2, -1, -1):
        E[i] = max(E[i], E[i + 1] - steep * ds)
    hand = Hand(seed + 31); W = Site(d); out = []; i = 0; tint = colour(tint or "#ffffff"); lo, hi, turn, col = [], [], [], []; last = None
    while i < n - 1:
        j = i + 1; most = long * hand.u(0.75, 1.2)
        while j < n - 1 and s[j] - s[i] < most and (E[i:j + 1].max() - E[i:j + 1].min()) < rise:
            j += 1
        y = E[i:j + 1].max()
        if last is not None and abs(y - last) < 0.035:
            y = last
        c = (X[i] + X[j]) / 2; t = unit(X[j] - X[i]) if np.linalg.norm(X[j] - X[i]) > 1e-6 else T[i]; l = max(np.linalg.norm(X[j] - X[i]), 0.2) + 0.12; yaw = math.atan2(t[0], t[1]); foot = min(low[i:j + 1].min() - 0.35, y - thick); q = Site(d, (c[0], 0, c[1]), yaw, off=(float(seed), float(s[i])))
        o = hand.g(0.05, 2); a, b = -hw + o[0], hw + o[1]
        tone = hand.tone(tint, 0.07)
        q.add(cubes([(a, y - 0.16, -l / 2)], [(b, y, l / 2)], 0.028, tone, 0.012, hand), layer)
        if y - 0.12 - foot > 0.1:
            q.add(cube(a + 0.05, b - 0.05, foot, y - 0.13, -l / 2 + 0.03, l / 2 - 0.03, 0.0, skip=(2, 3)), skirt, hand.tone(colour("#e9e4da"), 0.06))
        q.block(a, b, foot, y, -l / 2, l / 2, "stone"); out.append((float(c[0]), float(y), float(c[1]))); last = y; i = j
    for e, t, y, wanted in ((0, T[0], out[0][1], lead[0]), (n - 1, -T[-1], out[-1][1], lead[1])):   # where they begin and end on a hillside the first of them stands high over the grass: lower ones before it
        for m in range(4):
            g = float(ground(*(X[e] - t * (0.3 + 0.36 * m))))
            if (y - g) / (m + 1) <= 0.42 or not wanted:
                break
        for k in range(1, m + 1):
            top = y - (y - g) * k / (m + 1); c = X[e] - t * (0.06 + 0.36 * (k - 0.5)); q = Site(d, (c[0], 0, c[1]), math.atan2(t[0], t[1]), off=(float(seed), float(k))); foot = float(ground(*c)) - 0.45
            q.add(cubes([(-hw + 0.02 * k, top - 0.16, -0.22)], [(hw - 0.03 * k, top, 0.22)], 0.028, hand.tone(tint, 0.07), 0.012, hand), layer); q.add(cube(-hw + 0.07, hw - 0.08, foot, top - 0.13, -0.19, 0.19, 0.0, skip=(2, 3)), skirt, hand.tone(colour("#e9e4da"), 0.06)); q.block(-hw, hw, foot, top, -0.22, 0.22, "stone")
    return out


def chain(s, pts, h=0.95, every=2.4, seed=0, tint=IRON, drop=0.16):
    """Iron pins with a chain between them, along points in the world that are walked beside."""
    p = np.asarray(pts, float); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]); n = max(1, round(L[-1] / every)); at = np.stack([np.interp(np.linspace(0, L[-1], n + 1), L, p[:, i]) for i in range(3)], 1); hand = Hand(seed)
    for i, q in enumerate(at):
        t = q + np.array([hand.g(0.03), h, hand.g(0.03)]); s.add(pole(q - np.array([0, 0.5, 0]), t, 0.022, (1, 1, 1), sides=6, segs=1), "metal", RUST, small=True); s.add(ball(0.035, (1, 1, 1), sides=7, rings=4, at=t), "metal", RUST, small=True)
        if i:
            k = 13; line = sag(at[i - 1] + [0, h - 0.04, 0], q + [0, h - 0.04, 0], drop, k); s.add([torus(0.036, 0.0095, 6, 4).xf(turned(line[j + 1] - line[j], j % 2), (line[j] + line[j + 1]) / 2) for j in range(k)] if every < 2 else rope(line, 0.014, (1, 1, 1), 4), "metal", tint, small=True)
    return s


def torus(R, r, n=12, m=6, stretch=1.0):
    a = np.arange(n + 1) * TAU / n; return sweep(np.stack([np.cos(a) * R * stretch, np.sin(a) * R, 0 * a], 1), tube_profile(r, m), (1, 1, 1), cap=(False, False))


def turned(d, quarter=0):
    """A turn that takes x to the direction d."""
    x = unit(np.asarray(d, float)); u = np.array([0, 1.0, 0]) if abs(x[1]) < 0.95 else np.array([1.0, 0, 0]); z = unit(np.cross(x, u)); y = np.cross(z, x); M = np.stack([x, y, z], 1); return M @ RX(math.pi / 2 * quarter)



def tufts(d, pts, every=0.62, off=0.14, seed=0, skip=0.3, size=(0.45, 0.9), names=("grass_a", "grass_b", "flowers_a", "fern", "grass_b", "flowers_b"), tint="#dfe8c0", but=()):
    """What grows along the foot of a wall, on the left of whoever walks along pts (x, z). but: (x, z, r) where nothing does (doors)."""
    hand = Hand(seed + 900); P = np.asarray([[q[0], q[-1]] for q in pts], float)
    for a, b in zip(P[:-1], P[1:]):
        l = float(np.linalg.norm(b - a)); t = (b - a) / max(l, 1e-6); n = np.array([t[1], -t[0]])
        for s in np.arange(every * 0.5, l, every):
            q = a + t * (s + hand.g(0.16)) + n * (off + abs(hand.g(0.10))); k = hand.u(*size); name = names[int(hand.u(0, len(names)))]; a_ = math.atan2(n[0], n[1]) + hand.g(0.55); c = hand.tone(lin(tint), 0.09)
            if hand.u() < skip or any(math.hypot(q[0] - x, q[1] - z) < r for x, z, r in but):
                continue
            leafy(d, name, (q[0], ground(*q) - 0.04, q[1]), a_, k, c, **({} if name == "big_leaf" else {"cells": (2, 3)}))


def leafy(d, name, at, yaw, size, tint, **how):
    """What grows, by its foot. The big leaf is one leaf: a plant of it is five of them round one foot, or it stands in the grass like a paddle."""
    if name != "big_leaf":
        return d.cut(name, at, yaw, scale=size, pin="foot", tint=tint, **how)
    for i, (k, back) in enumerate(((0.78, 0.5), (0.58, 0.85), (0.70, 0.65), (0.50, 1.0), (0.64, 0.75))):
        d.cut(name, np.asarray(at, float) - [0, 0.24 * k * size, 0], yaw + i * TAU / 5 + 0.3 * math.sin(2.3 * i + yaw), scale=k * size, pin="foot", tint=tint, lean=back, cells=(2, 4))


def boulder(hand, at, size, sink=0.25, squash=(1, 0.8, 1), sides=9, rings=6, tint=None):
    """A stone the size of a man's arms, with flats knocked into it, standing in the ground."""
    g = ball(1.0, (1, 1, 1), sides=sides, rings=rings); d = unit(g.p); seed = hand.next(); r = 1 + 0.16 * fbm(d * 1.6 + seed, 3, seed)
    for _ in range(7):
        n = unit(hand.g(1, 3)); e = hand.u(0.72, 0.92); k = d @ n * r; r = np.where(k > e, r * e / np.maximum(k, 1e-6), r)
    p = d * r[:, None] * np.asarray(squash) * size; p = p @ RY(hand.u(0, TAU)).T; q, t, n, _ = shade(p, g.t, 38); q[:, 1] += size * squash[1] * (1 - 2 * sink)
    return raw(q + np.asarray(at, float), t, n, (1, 1, 1))


# ----------------------------------------------------------------------
# the road
# ----------------------------------------------------------------------
class Road:
    """Serpentinen as content/grading.ts has it, by the metre."""

    def __init__(self):
        import re
        from scipy.interpolate import CubicSpline
        text = open(os.path.join(REPO, "lib/dyning/content/grading.ts")).read(); text = text[text.index("export const ROAD"):]; text = text[:text.index("];")]
        self.at = np.array([[float(v) for v in m] for m in re.findall(r"\[(-?[\d.]+), (-?[\d.]+), (-?[\d.]+)\]", text)]); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(self.at[:, :2], axis=0), axis=1))]); self.long = float(L[-1]); self.f = CubicSpline(L, self.at[:, :2]); self.L = L

    def p(self, s):
        """(x, z) there, and the way it goes, and its right hand."""
        q = self.f(np.clip(s, 0, self.long)); t = unit(self.f(np.clip(s, 0, self.long), 1)); return q, t, np.stack([-t[..., 1], t[..., 0]], -1)

    def off(self, s, o):
        """The point o metres to the right of the middle (looking up the road), on the ground: (x, y, z)."""
        q, _, r = self.p(s); a = q + r * o; return np.array([a[0], ground(float(a[0]), float(a[1])), a[1]])

    def near(self, x, z):
        s = np.linspace(0, self.long, 2640); q = self.f(s); return float(s[np.argmin((q[:, 0] - x) ** 2 + (q[:, 1] - z) ** 2)])

    def yaw(self, s):
        t = self.p(s)[1]; return math.atan2(t[0], t[1])

    def site(self, d, s, o=0.0, turn=0.0, up=0.0):
        """A place beside the road; turn 0 looks up the road, +90 degrees to its left (the yaw grows towards the east when one looks south)."""
        q = self.off(s, o); return Site(d, q + [0, up, 0], self.yaw(s) + turn)


ROAD = Road()

# ----------------------------------------------------------------------
# the mast
# ----------------------------------------------------------------------
YARD = 127.2                      # how high the station's yard is
MAST = (-56.0, YARD, -373.0)
ARM_END = (-49.2, YARD + 42.45, -372.75)      # where the wire to Utsikten begins
WIRE_END = (117.2, 116.0, -340.0)            # and where one lets go of it
MH = np.array([0.4, 14.0, 27.0, 40.0, 42.6]); MA = np.array([1.80, 1.28, 0.95, 0.66, 0.64])
half = lambda h: float(np.interp(h, MH, MA))
# the four sides, in the order one winds up it: which way out, and which way on
FACES = {"S": ((0, 0, 1), (1, 0, 0)), "E": ((1, 0, 0), (0, 0, -1)), "N": ((0, 0, -1), (-1, 0, 0)), "W": ((-1, 0, 0), (0, 0, 1))}


def on_face(f, u, r, h):
    """A place on the mast: u along the side, r out from its middle, h over the yard; in the mast's own place."""
    n, t = (np.array(q, float) for q in FACES[f]); return n * r + t * u + np.array([0, h, 0])


def bars(rows, w, h):
    """Flat iron on its edge, many at once: (from, to) pairs of points on its top. Three sides; nobody sees the fourth."""
    a, b = np.array([r[0] for r in rows], float), np.array([r[1] for r in rows], float); n = len(a); side = unit(np.cross(b - a, (0, 1, 0))) * w / 2; dn = np.array([0, -h, 0]); P, N = [], []
    for u, v, m in ((a - side, a + side, (0, 1, 0)), (a + side, a + side + dn, None), (a - side + dn, a - side, None)):
        e = b - a; P.append(np.stack([u, v, v + e, u + e], 1)); N.append(np.repeat((np.broadcast_to(m, (n, 3)) if m else unit(side) * (1 if len(N) == 1 else -1))[:, None], 4, 1))
    p = np.concatenate(P).reshape(-1, 3); k = np.arange(len(p) // 4)[:, None] * 4; return raw(p, np.concatenate([k + [0, 1, 2], k + [0, 2, 3]]), np.concatenate(N).reshape(-1, 3), (1, 1, 1))


def grate(s, x0, x1, z0, z1, y, tint=STEEL, rim=True, solid=True, deep=0.09):
    """A walkway of open steel: bars, a rim, a clean plate for his feet."""
    along_x = (x1 - x0) >= (z1 - z0); a, b = (z0, z1) if along_x else (x0, x1); n = max(2, int((b - a) / 0.075)); q = a + (np.arange(n) + 0.5) * (b - a) / n
    s.add(bars([((x0, y, v), (x1, y, v)) if along_x else ((v, y, z0), (v, y, z1)) for v in q], 0.014, 0.034), "metal", tint, small=True, longest=5.0)
    c, e = (x0, x1) if along_x else (z0, z1); m = max(1, int((e - c) / 0.42)); q = c + (e - c) * np.arange(m + 1) / m
    s.add(bars([((v, y - 0.004, z0), (v, y - 0.004, z1)) if along_x else ((x0, y - 0.004, v), (x1, y - 0.004, v)) for v in q], 0.02, 0.02), "metal", tint, small=True, longest=5.0)
    if rim:
        for q in ((x0, x1, z0 - 0.02, z0 + 0.02), (x0, x1, z1 - 0.02, z1 + 0.02), (x0 - 0.02, x0 + 0.02, z0, z1), (x1 - 0.02, x1 + 0.02, z0, z1)):
            s.add(cube(q[0], q[1], y - deep, y + 0.012, q[2], q[3], 0.006), "metal", tint, small=True, longest=5.0)
    if solid:
        s.block(x0, x1, y - deep, y, z0, z1, "metal")
    return s


def balcony(s, f, u0, u1, h, r0=0.06, r1=0.98, rails=(), tint=STEEL):
    """A step of open steel on the outside of the mast, on two brackets. rails: which of its edges have one: 'out', 'on', 'back'."""
    A = half(h); a, b = on_face(f, u0, A + r0, h), on_face(f, u1, A + r1, h); lo, hi = np.minimum(a, b), np.maximum(a, b); grate(s, lo[0], hi[0], lo[2], hi[2], h, tint)
    n, t = (np.array(q, float) for q in FACES[f])
    for u in (u0 + 0.12, u1 - 0.12):
        w = float(np.clip(u, -A, A)); s.add(beam(on_face(f, w, half(h - 0.8) - 0.02, h - 0.8), on_face(f, u, A + r1 - 0.08, h - 0.08), 0.05, 0.05, (1, 1, 1), ch=0.006), "metal", tint, small=True)
    e = {"out": ((u0, r1), (u1, r1)), "on": ((u1, r0), (u1, r1)), "back": ((u0, r0), (u0, r1))}
    for k in rails:
        (ua, ra), (ub, rb) = e[k]; rail(s, [on_face(f, ua, A + ra, h), on_face(f, ub, A + rb, h)], 1.0, "iron", 1.3, tint, mid=1)
    return s


def mast(d):
    s = Site(d, MAST); hand = Hand(4); red, white = lin("#c8382a"), lin(WHITE); band = lambda h: red if int(h // 6.6) % 2 == 0 or h > 40 else white
    # the foot: a slab somebody poured in 1961 and wrote the year in, with a bed of what flowers there round it
    s.add(prism([(math.sin(a) * 4.3, math.cos(a) * 4.3) for a in np.arange(24) * TAU / 24], -0.5, 0.12), "flag", "#e8e2d6"); s.hard(prism([(math.sin(a) * 4.3, math.cos(a) * 4.3) for a in np.arange(12) * TAU / 12], -0.5, 0.12), "stone")
    s.box(-2.45, 2.45, -0.5, 0.4, -2.45, 2.45, "concrete", "#ddd8cc", 0.05); s.add(words("1961", 0.3, 0.012).at(1.5, 0.27, 2.452), "concrete", "#a49c8e", small=True)
    for x in (-1, 1):
        for z in (-1, 1):
            s.add(lathe([(0.34, 0.4), (0.34, 0.52), (0.2, 0.56), (0.2, 0.7), (0, 0.7)], 10, (1, 1, 1), crease=30).at(x * half(0.4), 0, z * half(0.4)), "metal", "#8b8781", small=True)
    hs = np.concatenate([np.linspace(0.4, 14, 7), np.linspace(14, 27, 7)[1:], np.linspace(27, 40, 7)[1:], [42.6]])
    for i, (h0, h1) in enumerate(zip(hs[:-1], hs[1:])):
        a0, a1 = half(h0), half(h1); w = 0.17 - 0.07 * h0 / 42; c = band((h0 + h1) / 2)
        for x in (-1, 1):
            for z in (-1, 1):
                s.add(beam((x * a0, h0, z * a0), (x * a1, h1 + 0.02, z * a1), w, w, (1, 1, 1), ch=0.014, up=(0, 0, 1)), "metal", hand.tone(c, 0.03), small=False)
                k = w / 2 + 0.005; s.hard(hexa([(x * a0 - k, h0, z * a0 - k), (x * a0 + k, h0, z * a0 - k), (x * a0 + k, h0, z * a0 + k), (x * a0 - k, h0, z * a0 + k)], [(x * a1 - k, h1, z * a1 - k), (x * a1 + k, h1, z * a1 - k), (x * a1 + k, h1, z * a1 + k), (x * a1 - k, h1, z * a1 + k)]), "metal", SMOOTH)
        for f in FACES:
            up = i % 2 == ("SENW".index(f) % 2); p, q = (on_face(f, -a0 if up else a0, a0, h0), on_face(f, a1 if up else -a1, a1, h1)); s.add(beam(p, q, 0.06, 0.06, (1, 1, 1), ch=0.008, up=FACES[f][0]), "metal", hand.tone(c, 0.04), small=False)
            if h1 < 42:
                e = 0.05 if h1 > 27 else 0.065; s.add(beam(on_face(f, -a1, a1, h1), on_face(f, a1, a1, h1), 2 * e, 2 * e, (1, 1, 1), ch=0.01), "metal", hand.tone(c, 0.04), small=False)
                lo, hi = np.minimum(on_face(f, -a1, a1 - e, h1 - e), on_face(f, a1, a1 + e, h1 + e)), np.maximum(on_face(f, -a1, a1 - e, h1 - e), on_face(f, a1, a1 + e, h1 + e))
                if not ((f == "S" and 14.5 < h1 < 18.3) or (f == "N" and 27.5 < h1 < 31.3)):   # behind the two ladders there is nothing to be led astray by
                    s.block(lo[0], hi[0], lo[1], hi[1], lo[2], hi[2], "metal")
    return s


def wires(d):
    """What holds it up, what goes over to Utsikten, and what listens."""
    s = Site(d, MAST)
    for x, z, r in ((-1, -1, 15.5), (1, -1, 15.0), (1, 1, 19.0), (-1, 1, 21.0)):
        fx, fz = x * r * 0.72, z * r * 0.72; y = s.gy(fx, fz); s.add(boulder(s.hand, (fx, y, fz), 0.75, 0.45), "concrete", "#cfc8ba")
        for h in (26.6, 39.6):
            a = half(h); top = np.array([x * a, h, z * a]); s.add(rope(sag(top, (fx, y + 0.55, fz), 0.35, 14), 0.016, (1, 1, 1), 4), "metal", "#77736c", small=False)
    w = Site(d); w.add(rope([ARM_END, WIRE_END, (120.6, 115.55, -339.3)], 0.017, (1, 1, 1), 5), "metal", "#5b5854", small=False, longest=6.0); d.line("zip", ARM_END, WIRE_END)
    return s


# the way up it, side by side: (side, from, to along it, height, how far out it goes, which edges have a rail)
STEPS = [
    # on the slab stands the cabinet with the fuses; from there the first three wind up round the corners
    ("S", -0.55, 1.35, 4.0, 0.06, 1.0, ("out",)),
    ("E", -2.62, 0.10, 6.25, 0.06, 1.0, ("out",)),
    # here somebody took one away: a jump to the next, over the corner
    ("N", -2.75, 1.0, 6.9, 0.80, 1.75, ("out",)),
    ("W", -3.35, 1.30, 9.3, 0.06, 1.0, ("out",)),
    ("S", -2.70, -0.2, 11.6, 0.06, 1.0, ("out",)),
    # over the first floor
    ("N", -0.6, 1.05, 20.56, 0.06, 1.0, ("out",)),
    ("W", -2.05, 0.95, 22.73, 0.06, 1.0, ("out",)),
    ("S", -2.05, -0.2, 24.9, 0.06, 1.0, ("out",)),
    # over the second
    ("E", -1.0, 0.75, 33.56, 0.06, 0.95, ("out",)),
    ("N", -1.8, 0.70, 35.73, 0.06, 0.95, ("out",)),
    ("W", -1.75, 1.25, 37.9, 0.06, 0.95, ("out",)),
]


def floors(s):
    """The three floors on the mast: a square of open steel round it with a way through."""
    # first, 14 m: all round, a gap at the south-west where one comes up
    A = half(14); R = A + 1.15; grate(s, -A, R, -R, R, 14.0); grate(s, -R, -A, -R, A * 0.2, 14.0)
    rail(s, [(-R, 14, A * 0.2), (-R, 14, -R), (R, 14, -R), (R, 14, R)], 1.0, "iron", 1.4, STEEL, mid=1); rail(s, [(R, 14, R), (-A, 14, R)], 1.0, "iron", 1.4, STEEL, mid=1)
    for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        s.add(beam((x * half(12.6), 12.6, z * half(12.6)), (x * (R - 0.15), 13.93, z * (R - 0.15)), 0.07, 0.07, (1, 1, 1), ch=0.008), "metal", STEEL)
    # second, 27 m
    A = half(27); R = A + 1.05; grate(s, -R, R, -R, A * 0.3, 27.0); grate(s, -A, R, A * 0.3, R, 27.0)
    rail(s, [(-R, 27, A * 0.3), (-R, 27, -R), (R, 27, -R), (R, 27, R), (-A, 27, R)], 1.0, "iron", 1.3, STEEL, mid=1)
    # third, 40 m, with the arm out to the east
    A = half(40); R = A + 0.95; grate(s, -A, R, -R, R, 40.0); grate(s, -R, -A, -R, 0.1, 40.0)
    rail(s, [(-R, 40, 0.1), (-R, 40, -R), (R, 40, -R), (R, 40, -0.32)], 1.0, "iron", 1.2, STEEL, mid=1); rail(s, [(R, 40, 0.42 + 0.32), (R, 40, R), (-A, 40, R)], 1.0, "iron", 1.2, STEEL, mid=1)


def gear(s):
    """What a mast is for: drums that look at other islands, rods, a box or two, and the arm the wire goes from."""
    hand = Hand(6)

    def drum(f, u, h, r, tint, tilt=0.0):
        A = half(h); n = np.array(FACES[f][0], float); at = on_face(f, u, A + 0.42, h); m = turned(n)
        g = [lathe([(0.0, 0.0), (r * 0.55, 0.0), (r, 0.12), (r, 0.42), (r * 0.94, 0.47), (0, 0.5)], 18, (1, 1, 1), crease=32)]; M = np.stack([np.cross(n, (0, 1, 0)), n, (0, 1, 0)], 1); s.add([q.xf(M, at - n * 0.14) for q in g], "metal", tint); s.add(beam(on_face(f, u, A, h - 0.25), on_face(f, u, A + 0.35, h), 0.07, 0.07, (1, 1, 1), ch=0.008), "metal", STEEL); s.add(beam(on_face(f, u, A, h + 0.25), on_face(f, u, A + 0.35, h), 0.07, 0.07, (1, 1, 1), ch=0.008), "metal", STEEL)
    drum("S", 0.25, 17.4, 0.75, "#e9e5da"); drum("W", -0.2, 18.2, 0.55, "#d9d6cd"); drum("E", 0.1, 24.0, 0.6, "#e9e5da"); drum("N", -0.1, 30.6, 0.62, "#dedbd2"); drum("S", 0.0, 31.4, 0.7, "#efece2"); drum("W", 0.1, 33.0, 0.45, "#d9d6cd")
    # the arm: a girder out to the east, its top a plank to walk on, and the hook the wire begins at
    A = half(40); x1 = ARM_END[0] - MAST[0] + 0.55; z = 0.21; y = 40.0
    for q in (-0.24, 0.24):
        s.add(beam((A - 0.1, y - 0.06, z + q), (x1, y - 0.06, z + q), 0.06, 0.09, (1, 1, 1), ch=0.008), "metal", RED); s.add(beam((half(38.4), 38.4, z + q), (x1 - 1.6, y - 0.1, z + q), 0.05, 0.05, (1, 1, 1), ch=0.006), "metal", RED)
    n = 9
    for i in range(n):
        a, b = A + (x1 - A) * i / n, A + (x1 - A) * (i + 1) / n; s.add(beam((a, y - 0.06, z - 0.24 if i % 2 else z + 0.24), (b, y - 0.06, z + 0.24 if i % 2 else z - 0.24), 0.035, 0.035, (1, 1, 1), ch=0.004), "metal", RED, small=True)
    s.box(A + 0.9, x1, y - 0.045, y + 0.01, z - 0.27, z + 0.27, "planks", "#d8c3a0", 0.012, along=(1, 0, 0)); g = np.array(ARM_END) - np.array(MAST)
    for q in (-0.62, 0.62):
        s.add(beam((x1 - 0.12, y - 0.10, z + q), (x1 - 0.12, g[1] + 0.25, z + q * 0.8), 0.055, 0.055, (1, 1, 1), ch=0.006), "metal", RED)
    s.add(beam((x1 - 0.12, y - 0.10, z - 0.65), (x1 - 0.12, y - 0.10, z + 0.65), 0.06, 0.06, (1, 1, 1), ch=0.006), "metal", RED); s.add(beam((x1 - 0.12, g[1] + 0.2, z - 0.55), (x1 - 0.12, g[1] + 0.2, z + 0.55), 0.07, 0.09, (1, 1, 1), ch=0.01), "metal", RED); s.add(beam((0.4, 42.5, 0), (x1 - 0.12, g[1] + 0.24, z), 0.03, 0.03, (1, 1, 1), ch=0.004), "metal", IRON); s.add(torus(0.10, 0.018, 10, 5).at(g[0], g[1], g[2]), "metal", IRON, small=True)
    s.d.cut("sign_entaget", s.w((x1 - 0.19, g[1] + 0.46, z)), s.yaw - math.pi / 2); s.add([cube(x1 - 0.185, x1 - 0.15, g[1] + 0.2, g[1] + 0.58, z + q - 0.015, z + q + 0.015, 0.004) for q in (-0.3, 0.3)], "metal", IRON, small=True)
    # top: a cap, rods, the red lamp
    s.box(-0.72, 0.72, 42.55, 42.65, -0.72, 0.72, "metal", STEEL, 0.02); s.add([pole((x, 42.6, q), (x, 42.6 + l, q), 0.02, (1, 1, 1), sides=5, segs=1, taper=(1, 0.4)) for x, q, l in ((-0.55, -0.5, 3.2), (0.5, 0.55, 2.4), (-0.5, 0.52, 1.7))], "metal", WHITE)
    s.add(pole((0, 42.6, 0), (0, 43.0, 0), 0.05, (1, 1, 1), sides=8, segs=1), "metal", IRON); s.add(lathe([(0.0, 0), (0.17, 0.0), (0.17, 0.07), (0.13, 0.09), (0.15, 0.2), (0.12, 0.34), (0, 0.4)], 12, (1, 1, 1), crease=40).at(0, 43.0, 0), "metal", "#ff3a2a", glow=1.0, gloss=0.7); s.lamp((0, 43.25, 0), "#ff2a1c", 0.9, 0.8)
    for f, h in (("E", 27.6), ("W", 27.6)):
        s.add(ball(0.09, (1, 1, 1), sides=8, rings=5, at=on_face(f, 0, half(h) + 0.12, h)), "metal", "#ff3a2a", glow=1.0, small=True)
    # the cabinet at its foot, and the cable that goes from it to the house
    s.box(-2.15, -0.75, 0.4, 2.0, 1.98, 2.42 + 0.42, "metal", "#8fa79a", 0.03); s.box(-2.2, -0.7, 2.0, 2.06, 1.93, 2.9, "metal", "#7d9488", 0.015); s.box(-2.09, -0.81, 0.02, 0.41, 2.04, 2.78, "concrete", "#cfc7b8", 0.02)
    for x in (-1.45,):
        s.add(cube(x - 0.008, x + 0.008, 0.5, 1.92, 2.835, 2.85, 0.002), "metal", IRON, small=True)
    s.add([cube(-2.02 + 0.10 * i, -1.96 + 0.10 * i, 1.62, 1.80, 2.838, 2.852, 0.002) for i in range(5)], "metal", IRON, small=True); s.add(cube(-1.36, -1.33, 1.05, 1.3, 2.84, 2.885, 0.005), "metal", IRON, small=True)
    s.add(cube(-1.24, -0.96, 1.2, 1.5, 2.838, 2.848, 0.003), "metal", "#e2b93b", small=True)
    # the two sides one climbs past: air for the fuses, a meter under a hood, and what is behind which
    s.add([cube(-0.752, -0.722, 0.62 + 0.085 * i, 0.665 + 0.085 * i, 2.16, 2.68, 0.008) for i in range(7)], "metal", "#7d9488", small=True); s.add([cube(-0.755, -0.735, *q, 0.004) for q in ((0.55, 0.585, 2.10, 2.74), (1.255, 1.29, 2.10, 2.74), (0.55, 1.29, 2.10, 2.135), (0.55, 1.29, 2.705, 2.74))], "metal", "#6d8478", small=True)
    s.add(cube(-0.752, -0.742, 1.40, 1.86, 2.08, 2.76, 0.004), "metal", "#f1ead8", gloss=0.5, small=True)
    for i, t in enumerate(("1 MASTEN", "2 LAMPAN", "3 KAFFET")):
        s.add(words(t, 0.085, 0.006, 2, 0.0).xf(RY(math.pi / 2)).at(-0.741, 1.755 - 0.125 * i, 2.42), "metal", ("#2b4a5a", "#2b4a5a", "#c8382a")[i], small=True)
    s.add(cube(-1.98, -1.52, 1.02, 1.62, 1.90, 1.985, 0.012), "metal", "#5f7369", small=True); s.add(cube(-2.02, -1.48, 1.60, 1.66, 1.84, 1.985, 0.012), "metal", "#5f7369", small=True); s.add(lathe([(0, 0), (0.15, 0), (0.17, 0.02), (0.17, 0.05), (0, 0.05)], 16, (1, 1, 1), crease=35).xf(RX(-math.pi / 2)).at(-1.75, 1.36, 1.905), "metal", "#efe9d8", gloss=0.7, small=True); s.add(cube(-1.757, -1.743, 1.36, 1.47, 1.846, 1.853, 0.001).xf(np.eye(3)), "metal", "#b8322a", small=True)
    s.add([pole((x, 0.35, 1.93), (x, 1.03, 1.93), 0.022, (1, 1, 1), sides=6, segs=1) for x in (-1.86, -1.74, -1.62)], "metal", IRON, small=True); s.add([cube(-1.36, -0.86, 0.62 + 0.085 * i, 0.665 + 0.085 * i, 1.952, 1.985, 0.008) for i in range(7)], "metal", "#7d9488", small=True)
    s.spot("masten-skap", "sign", (0.05, 0.42, 2.45), -math.pi / 2, "The fuses. One is the mast, two is the lamp, three is the coffee. In an emergency: start with three")


def climb(d):
    """The way up the mast, and the route."""
    s = Site(d, MAST)
    for f, u0, u1, h, r0, r1, rails in STEPS:
        balcony(s, f, u0, u1, h, r0, r1, rails)
    floors(s); gear(s)
    # ladders: white, where the steps are not; each leads to a landing inside
    ladder(s, 0.15, 14.0, 18.40, half(14) + 0.30, math.pi, lean=half(14) - half(18.4), over=0.9)
    ladder(s, -0.2, 27.0, 31.40, -half(27) - 0.28, 0.0, lean=half(27) - half(31.4), over=0.9)
    for h in (18.40, 31.40):
        a = half(h) - 0.05; grate(s, -a, a, -a, a, h, rim=False)


def coins_along(line, wires={}, step=3.0, first=2.6, most=60):
    """Coins where he goes: a metre over his way, on the arc of a jump, up a ladder, under a wire (wires: from which point -> its two ends)."""
    P = np.array([q[:3] for q in line], float); H = [q[3] if len(q) > 3 else None for q in line]; way = []; on = lambda q: abs(q[1] - ground(q[0], q[2])) < 0.35
    for i in range(len(P) - 1):
        a, b, h = P[i], P[i + 1], H[i]; n = max(3, int(np.linalg.norm(b - a) / 0.2)); u = np.linspace(0, 1, n, endpoint=False)[:, None]; c = a + (b - a) * u
        if i in wires:
            p, q = (np.array(k, float) for k in wires[i]); c = p + (q - p) * u - [0, 1.15, 0]
        elif h == "climb" and b[1] - a[1] > 1.6:
            m = np.array([a[0], b[1], a[2]]); k = max(1, int((b[1] - a[1]) / 0.2)); c = np.concatenate([np.linspace(a, m, k, endpoint=False), np.linspace(m, b, max(1, int(np.linalg.norm(b - m) / 0.2)), endpoint=False)]) + [0, 1.0, 0]
        elif h in ("jump", "far", "dive"):
            v = 6.0; T = (v + math.sqrt(max(0.0, v * v + 36 * (a[1] - b[1])))) / 18; s = u[:, 0] * T; c[:, 1] = a[1] + v * s - 9 * s * s + 1.0
        else:
            c[:, 1] = (np.array([float(ground(q[0], q[2])) for q in c]) if on(a) and on(b) else c[:, 1]) + (0.7 if h == "slide" else 1.0)
        way.append(c)
    w = np.concatenate(way + [P[-1:] + [0, 1.0, 0]]); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(w, axis=0), axis=1))]); at = np.arange(first, L[-1] - 2.0, step); n = len(at)
    if n > most:   # strings of seven, and a breath between them
        p = max(8, int(math.ceil(7 * n / most))); at = at[np.arange(n) % p < 7]
    return np.stack([np.interp(at, L, w[:, i]) for i in range(3)], 1)


def mast_route(d):
    """Radiomasten: one good way up it, foot by foot, and off."""
    s = Site(d, MAST); D = 0.52
    q = [((-2.6, 0.0, 5.35),), ((-1.5, 0.12, 3.75), "climb"), ((-1.45, 2.06, 2.42), "climb"), ((-0.9, 2.06, 2.3), "climb"), ((-0.1, 4.0, half(4) + D),), ((1.2, 4.0, half(4) + D), "climb"), ((half(6.2) + D, 6.25, 2.1),), ((half(6.2) + D, 6.25, 0.1), "jump"),
         ((half(6.2) + D, 6.9, -half(6.9) - 1.25),), ((-0.85, 6.9, -half(6.9) - 1.25), "climb"), ((-half(9.3) - D, 9.3, -2.7),), ((-half(9.3) - D, 9.3, 1.15), "climb"), ((-half(11.6) - D, 11.6, half(11.6) + D),), ((-1.55, 11.6, half(11.6) + D), "climb"), ((-0.85, 14.0, 1.95),), ((0.15, 14.0, 2.15), "climb"),
         ((0.15, 18.4, 0.55),), ((0.0, 18.4, -0.7), "climb"), ((0.0, 20.56, -half(20.5) - D),), ((-0.85, 20.56, -half(20.5) - D), "climb"), ((-half(22.7) - D, 22.73, -1.6),), ((-half(22.7) - D, 22.73, 0.8), "climb"), ((-half(24.9) - D, 24.9, half(24.9) + D),), ((-1.25, 24.9, half(24.9) + D), "climb"),
         ((-0.55, 27.0, 1.5),), ((1.45, 27.0, 1.4),), ((1.5, 27.0, -1.5),), ((-0.2, 27.0, -1.62), "climb"), ((-0.2, 31.4, -0.35),), ((0.45, 31.4, 0.2), "climb"), ((half(33.5) + D, 33.56, 0.4),), ((half(33.5) + D, 33.56, -0.6), "climb"), ((half(35.7) + 0.3, 35.73, -half(35.7) - D),), ((-0.6, 35.73, -half(35.7) - D), "climb"),
         ((-half(37.9) - D, 37.9, -1.3),), ((-half(37.9) - D, 37.9, 0.75), "climb"), ((-0.35, 40.0, 0.8),), ((1.0, 40.0, 0.3),), ((6.3, 40.0, 0.21), "zip")]
    line = [(*s.w(p[0]), p[1] if len(p) > 1 else None) for p in q]; end = np.array(WIRE_END); line += [(*(end - [0, 2.45, 0]), None), (end[0] + 5.5, 113.55, end[2] + 1.0)]
    coins = coins_along(line, {len(q) - 1: (ARM_END, WIRE_END)}, 3.0)
    gates = [(*s.w((-1.45, 3.0, 2.3)), 1.5), (*s.w((half(6.9) + 0.4, 7.9, -2.9)), 1.6), (*s.w((-0.6, 15.0, 1.9)), 1.6), (*s.w((-half(22.7) - D, 23.7, 0)), 1.6), (*s.w((-0.4, 28.0, 1.5)), 1.6), (*s.w((-half(37.9) - D, 38.9, 0)), 1.6), (*s.w((6.0, 41.0, 0.2)), 1.6), (*(np.array(ARM_END) + (end - ARM_END) * 0.5 - [0, 1.2, 0]), 3.0), (end[0] + 5.5, 114.6, end[2] + 1.0, 1.7)]
    p = s.w((-1.7, 0.0, 6.0)); d.put("route_post", p, 0.35); d.lamp(p + [0, 2.42, 0], power=0.8); d.put("route_bell", (end[0] + 5.5, 113.55, end[2] + 1.0), math.pi / 2 - 0.18); d.lamp((end[0] + 5.5, 115.75, end[2] + 1.0), power=0.8)
    d.route("radiomasten", "Radiomasten", "Forty-two metres of mast, one arm, and a wire that somebody else checked.", 5, (*s.w((-2.6, 0.0, 5.35)), heading((-2.6, 0, 5.35), (-1.5, 0, 3.75))), gates, coins, line)


# ----------------------------------------------------------------------
# the station
# ----------------------------------------------------------------------
HOUSE = (-65.6, YARD + 0.3, -362.0)     # the middle of its floor. Local: x -7.6..7.6, z -4.5 (yard) .. 4.5 (the view)


def opening_wall(s, a, b, y0, y1, thick, holes, layer, tint, inside=None, itint=None, ch=0.02, solid=True):
    """A straight wall from a to b (x, z), with holes (from, to along it, sill, head). `inside`: another surface on its left-hand face."""
    a, b = np.asarray(a, float), np.asarray(b, float); L = float(np.linalg.norm(b - a)); c = s.sub(((a[0] + b[0]) / 2, 0, (a[1] + b[1]) / 2), math.atan2(b[0] - a[0], b[1] - a[1])); h = thick / 2; at = 0.0; parts = []
    for u0, u1, lo, hi in sorted(holes):
        if u0 > at:
            parts.append((at, u0, y0, y1))
        if lo > y0:
            parts.append((u0, u1, y0, lo))
        if hi < y1:
            parts.append((u0, u1, hi, y1))
        at = u1
    if at < L:
        parts.append((at, L, y0, y1))
    for u0, u1, lo, hi in parts:
        g = cube(-h, h, lo, hi, u0 - L / 2, u1 - L / 2, ch)
        if inside:   # the kit colours by the piece: split it by which way it looks
            f = np.cross(g.p[g.t[:, 1]] - g.p[g.t[:, 0]], g.p[g.t[:, 2]] - g.p[g.t[:, 0]]); m = f[:, 0] > 0.7 * np.linalg.norm(f, axis=1); q = g.copy(); q.t = g.t[m]; g.t = g.t[~m]; c.add(q, inside, itint)
        c.add(g, layer, tint)
        if solid:
            c.block(-h, h, lo, hi, u0 - L / 2, u1 - L / 2, LAYERS[layer][1])
    return c


def glazing(s, x0, x1, y0, y1, z, n, frame="#efe9dc", deep=0.07, solid=True, mid=None, along_z=False, glow=0.0):
    """A band of panes in slim posts."""
    P = (lambda x, y, w: (w, y, x)) if along_z else (lambda x, y, w: (x, y, w))
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n; s.add(beam(P(x, y0, z), P(x, y1, z), *((deep, 0.055) if along_z else (0.055, deep)), (1, 1, 1), ch=0.008, up=(0, 0, 1)), "painted", frame, along=(0, 1, 0))
    for y in [y0, y1] + ([mid] if mid else []):
        s.add(beam(P(x0, y, z), P(x1, y, z), deep + 0.02, 0.06, (1, 1, 1), ch=0.008), "painted", frame, along=(0, 0, 1) if along_z else (1, 0, 0))
    a, b, c, e = P(x0, y0, z), P(x1, y0, z), P(x1, y1, z), P(x0, y1, z); s.add(quad(a, b, c, e), "plaster", "#cfe3dc", mat="glass", both=True, cast=False, gloss=1.0, longest=9.0, glow=glow)
    if solid:
        lo, hi = np.minimum(P(x0, y0, z - 0.03), P(x1, y1, z + 0.03)), np.maximum(P(x0, y0, z - 0.03), P(x1, y1, z + 0.03)); s.block(lo[0], hi[0], lo[1], hi[1], lo[2], hi[2], "glass", SMOOTH)
    return s


def plate(x0, x1, z0, z1, holes):
    """A flat thing with square holes, as the pieces between them: (x0, x1, z0, z1) each."""
    cuts = sorted({z0, z1, *(v for h in holes for v in h[2:])}); out = []
    for a, b in zip(cuts[:-1], cuts[1:]):
        x = x0
        for h in sorted(h for h in holes if h[2] < (a + b) / 2 < h[3]):
            out.append((x, h[0], a, b)); x = h[1]
        out.append((x, x1, a, b))
    return out


def station(d):
    s = Site(d, HOUSE); hand = Hand(21); W, D = 7.6, 4.5; H = 2.78
    # floor, out over the slope, on thin legs with their feet in the rock
    s.add(cube(-W - 0.25, W + 0.25, -0.34, -0.02, -D - 0.15, D + 1.55, 0.04), "concrete", "#e6e0d4"); s.block(-W - 0.25, W + 0.25, -0.34, 0.0, -D - 0.15, D + 1.55, "wood")
    s.add(cube(-W + 0.1, W - 0.1, -0.03, 0.0, -D + 0.1, D - 0.1, 0.004), "floor", "#ffffff", along=(1, 0, 0)); s.add([cube(-W - 0.2, W + 0.2, -0.03, 0.012, z, z + 0.135, 0.008) for z in np.arange(D + 0.05, D + 1.45, 0.145)], "planks", OLDWOOD, along=(1, 0, 0), longest=3.4)
    for x in (-6.6, -3.3, 0.0, 3.3, 6.6):
        for z, q in ((D + 0.9, 0.55), (D - 2.4, 0.0)):
            if x in (-3.3, 3.3) and z < D:
                continue
            fx, fz = x + (0.5 if x < 0 else -0.5 if x > 0 else 0) * (z > D), z - q; y = s.gy(fx, fz)
            if y > -0.5:
                continue
            s.add(beam((x, -0.3, z), (fx, y - 0.5, fz), 0.2, 0.2, (1, 1, 1), ch=0.03), "concrete", "#ddd6c8"); s.hard(beam((x, -0.3, z), (fx, y - 0.5, fz), 0.2, 0.2, (1, 1, 1), ch=0.01), "stone"); s.add(cube(fx - 0.34, fx + 0.34, y - 0.7, y + 0.22, fz - 0.34, fz + 0.34, 0.05), "concrete", "#cfc7b8")
    s.add(beam((-W, -0.42, D + 0.9), (W, -0.42, D + 0.9), 0.24, 0.2, (1, 1, 1), ch=0.03), "concrete", "#ddd6c8")
    rail(s, [(-W - 0.1, 0, D + 0.1), (-W - 0.1, 0, D + 1.42), (W + 0.1, 0, D + 1.42), (W + 0.1, 0, D + 0.1)], 0.95, "tube", 1.9, WHITE, mid=3)
    # walls: to the yard they are boards, standing; one end is the colour of the house
    door = (2.55, 3.65, 0.0, 2.2); slits = (6.6, 13.0, 1.75, 2.42)   # inside is on the left hand of whoever walks along a wall
    opening_wall(s, (W, -D), (-W, -D), -0.3, H, 0.22, [door, slits], "painted", "#c9d8cc", "plaster", "#efe8d8"); s.add([cube(x, x + 0.045, -0.28, H, -D - 0.145, -D - 0.10, 0.008) for x in np.arange(-W + 0.12, W, 0.30) if not 3.85 < x < 5.1 and not -5.5 < x < 1.1], "painted", "#b7cabc", along=(0, 1, 0), small=True)
    glazing(s, -W + 2.2, -W + 8.6, 1.75, 2.42, -D, 5)
    opening_wall(s, (W, D), (W, -D), -0.3, H, 0.24, [(1.4, 3.3, 0.75, 2.35)], "plaster", CORAL, "plaster", "#efe8d8"); s.add(words("98,6", 1.55, 0.012, 3, 0.02).xf(RY(math.pi / 2)).at(W + 0.127, 1.36, -1.7), "plaster", "#f7edd4", small=False); glazing(s, D - 3.3, D - 1.4, 0.75, 2.35, W, 2, along_z=True)
    opening_wall(s, (-W, -D), (-W, D), -0.3, H, 0.24, [(4.4, 8.6, 0.45, 2.42)], "plaster", CORAL, "plaster", "#efe8d8"); glazing(s, -D + 4.4, -D + 8.6, 0.45, 2.42, -W, 3, along_z=True)
    # to the view it is glass over a low bench, with a way out on to the balcony
    opening_wall(s, (-W, D), (W, D), -0.05, 0.45, 0.2, [(11.6, 12.8, -0.05, 0.45)], "painted", "#c9d8cc"); glazing(s, -W + 0.1, -W + 11.6, 0.45, 2.5, D, 7, glow=0.35); glazing(s, -W + 12.8, W - 0.1, 0.45, 2.5, D, 2, glow=0.35); opening_wall(s, (-W, D), (W, D), 2.5, H, 0.16, [], "painted", "#efe9dc")
    s.box(-W + 0.12, -W + 11.5, 0.42, 0.47, D - 0.46, D - 0.08, "timber", WARM, 0.012, along=(1, 0, 0)); s.box(-W + 11.55, -W + 11.62, -0.02, 2.5, D - 0.06, D + 0.06, "painted", "#efe9dc", solid=False); s.box(-W + 12.78, -W + 12.85, -0.02, 2.5, D - 0.06, D + 0.06, "painted", "#efe9dc", solid=False)
    # the roof: thin, wide, a white edge, gravel on it, boards under it
    x0, x1, z0, z1 = -W - 0.75, W + 0.75, -D - 0.95, D + 1.5
    sky = [(-4.1, -1.9, -1.7, 0.5), (1.9, 4.1, -0.9, 1.3)]   # two holes in it with glass over them: the rooms are deep
    s.add([slab(a, b, H, H + 0.30, c, e) for a, b, c, e in plate(x0, x1, z0, z1, sky)], "metal", "#efeadd", along=(1, 0, 0)); s.add([slab(a, b, H - 0.02, H + 0.01, c, e) for a, b, c, e in plate(x0 + 0.25, x1 - 0.25, z0 + 0.25, z1 - 0.25, sky)], "planks", "#f0dab4", along=(1, 0, 0)); s.block(x0, x1, H, H + 0.34, z0, z1, "stone")
    s.add([slab(a, b, H + 0.2, H + 0.335, c, e) for a, b, c, e in plate(x0 + 0.2, x1 - 0.2, z0 + 0.2, z1 - 0.2, sky)], "sand", "#cfc9bd")
    for a, b, c, e in sky:
        s.add([cube(*q, 0.012) for q in ((a - 0.09, a, H - 0.03, H + 0.58, c - 0.09, e + 0.09), (b, b + 0.09, H - 0.03, H + 0.58, c - 0.09, e + 0.09), (a, b, H - 0.03, H + 0.58, c - 0.09, c), (a, b, H - 0.03, H + 0.58, e, e + 0.09), ((a + b) / 2 - 0.03, (a + b) / 2 + 0.03, H + 0.50, H + 0.59, c, e))], "metal", "#f3eee2"); s.add(quad((a, H + 0.56, e), (b, H + 0.56, e), (b, H + 0.56, c), (a, H + 0.56, c)), "plaster", "#cfe6e6", mat="glass", both=True, cast=False, gloss=1.0, longest=9.0); s.block(a - 0.09, b + 0.09, H + 0.3, H + 0.58, c - 0.09, e + 0.09, "glass")
    s.add([cube(*q, 0.012) for q in ((x0, x1, H + 0.28, H + 0.40, z0, z0 + 0.16), (x0, x1, H + 0.28, H + 0.40, z1 - 0.16, z1), (x0, x0 + 0.16, H + 0.28, H + 0.40, z0, z1), (x1 - 0.16, x1, H + 0.28, H + 0.40, z0, z1))], "metal", "#dcd8cc")
    # RADIO SALTVIK, so that one can read it from the beach
    y = H + 0.42; zs = z1 - 0.5
    for i, x in enumerate(np.linspace(-6.4, 6.4, 9)):
        s.add(beam((x, H + 0.3, zs - 0.10), (x, y + 1.35, zs - 0.10), 0.04, 0.04, (1, 1, 1), ch=0.005), "metal", IRON, small=True); s.add(beam((x, H + 0.32, zs - 0.95), (x, y + 1.0, zs - 0.12), 0.035, 0.035, (1, 1, 1), ch=0.005), "metal", IRON, small=True)
    for yy in (y + 0.28, y + 1.08):
        s.add(beam((-6.5, yy, zs - 0.08), (6.5, yy, zs - 0.08), 0.04, 0.05, (1, 1, 1), ch=0.005), "metal", IRON)
    g = words("RADIO SALTVIK", 1.62, 0.10, 2, 0.012); w = np.ptp(g.p[:, 0]); g.p[:, 0] *= 12.6 / w; s.add(g.at(0, y + 0.70, zs), "metal", "#e8543c", glow=0.9, small=False); s.block(-6.4, 6.4, y, y + 1.35, zs - 0.14, zs + 0.06, "metal", SMOOTH)
    # a hood over the door, two steps, a scraper for boots
    s.box(3.3, 5.7, 2.32, 2.42, -D - 1.6, -D, "painted", "#e8b54a", 0.02); s.add([pole((x, -0.3, -D - 1.5), (x, 2.33, -D - 1.5), 0.03, (1, 1, 1), sides=8, segs=1) for x in (3.42, 5.58)], "metal", WHITE); s.box(3.6, 5.4, -0.45, -0.14, -D - 0.95, -D - 0.1, "flag", "#efe9dd", 0.03)
    s.put("door_leaf", (3.97, 0.0, -D - 0.05), math.pi / 2 + 0.25, 1.0, "#d9684c")
    s.add(words("RADIO SALTVIK", 0.2, 0.012).xf(RY(math.pi)).at(2.2, 1.55, -D - 0.16), "metal", "#e8543c", small=True); s.add(words("98,6  stig på", 0.12, 0.01).xf(RY(math.pi)).at(2.2, 1.3, -D - 0.16), "metal", IRON, small=True); s.put("letter_box_wall", (1.45, 1.1, -D - 0.13), math.pi)
    s.lamp((4.5, 2.2, -D - 0.8), power=1.0); s.put("lamp_wall", (6.1, 2.35, -D - 0.12), math.pi)
    # inside. The studio in the west behind its own glass, the sofa in the east
    px = 0.9
    s.add(cube(px - 0.05, px + 0.05, 0, 0.95, -D + 2.0, D - 0.05, 0.01), "painted", "#d9c7a4", along=(0, 1, 0)); s.block(px - 0.05, px + 0.05, 0, 0.98, -D + 2.0, D - 0.5, "wood"); glazing(s, -D + 2.0, D - 0.55, 0.98, 2.6, px, 4, "#d9c7a4", along_z=True); s.add(cube(px - 0.05, px + 0.05, 2.2, H, -D + 0.1, -D + 2.0, 0.01), "painted", "#d9c7a4", along=(0, 1, 0)); s.block(px - 0.05, px + 0.05, 2.2, H, -D + 0.1, -D + 2.0, "wood"); s.add(cube(px - 0.05, px + 0.05, 2.6, H, -D + 2.0, D - 0.1, 0.01), "painted", "#d9c7a4", along=(0, 1, 0))
    s.box(px - 0.05, px + 0.05, 0, 2.2, -D + 0.1, -D + 0.75, "painted", "#d9c7a4", along=(0, 1, 0))
    s.add(cube(px + 0.05, px + 0.20, 2.26, 2.52, -D + 0.86, -D + 1.88, 0.02), "metal", "#2f2a28"); s.add(words("SÄNDNING", 0.17, 0.012).xf(RY(math.pi / 2)).at(px + 0.207, 2.39, -D + 1.37), "metal", "#ff4a36", glow=1.0, small=False); s.lamp((px + 0.5, 2.3, -D + 1.37), "#ff3a24", 0.3, 0.35)
    # boards with holes on the back wall of the studio: so that the room says nothing
    for i in range(6):
        x = -W + 0.5 + i * 1.15; s.add(cube(x, x + 1.09, 0.85, 1.68, -D + 0.12, -D + 0.17, 0.008), "timber", hand.tone(lin("#d9b98c"), 0.05), along=(0, 1, 0)); lo = np.array([(x + 0.09 + 0.13 * a, 0.95 + 0.13 * b, -D + 0.168) for a in range(8) for b in range(6)]); s.add(cubes(lo, lo + [0.03, 0.03, 0.006], 0.001, skip=(4,)), "metal", "#4a3a2c", small=True)
    # the desk he talks from, turned to the sea
    q = s.sub((-3.5, 0, 1.35)); q.box(-1.75, 1.75, 0.71, 0.76, -0.45, 0.45, "timber", WARM, 0.014, along=(1, 0, 0)); q.box(-1.75, -1.68, 0, 0.72, -0.42, 0.42, "painted", "#7fb09c", solid=False); q.box(1.68, 1.75, 0, 0.72, -0.42, 0.42, "painted", "#7fb09c", solid=False); q.add(cube(-1.7, 1.7, 0.18, 0.72, 0.36, 0.40, 0.008), "painted", "#7fb09c", along=(1, 0, 0)); q.block(-1.75, 1.75, 0, 0.72, -0.40, 0.45, "wood")
    q.add(hexa([(-0.72, 0.76, -0.33), (0.72, 0.76, -0.33), (0.72, 0.76, 0.22), (-0.72, 0.76, 0.22)], [(-0.72, 0.79, -0.33), (0.72, 0.79, -0.33), (0.72, 0.93, 0.22), (-0.72, 0.93, 0.22)]), "metal", "#5d6468")
    k = np.array([(-0.62 + 0.115 * a, 0.795 + 0.0255 * b * 1.0, -0.28 + 0.1 * b) for a in range(12) for b in range(4)]); q.add(cubes(k + [0, 0.005, 0], k + [0.045, 0.032, 0.045], 0.006, np.array([lin(("#e8543c", "#efe9dc", "#e8b54a", "#3f8f86")[(i // 4) % 4 if i % 4 == 0 else 1]) for i in range(len(k))])), "metal", None, small=True); q.add(cube(-0.55, -0.1, 0.945, 0.952, 0.10, 0.20, 0.001), "metal", "#ffe9a8", glow=0.8, small=True)
    q.put("record_player", (-1.28, 0.76, 0.05), math.pi - 0.1); q.put("record_player", (1.28, 0.76, 0.05), math.pi + 0.12); q.put("mic_desk", (0.05, 0.76, 0.34), math.pi); q.put("cups", (0.95, 0.76, -0.28), 2.4); q.put("books", (-0.95, 0.76, 0.3), 0.6); q.put("chair_wicker", (0.95, 0, -1.55), 0.55); q.put("rug", (0, 0.0, -0.9), math.pi / 2)
    s.put("shelf_records", (-6.4, 0, -D + 0.12)); s.put("shelf_records", (-4.75, 0, -D + 0.12)); s.put("shelf_goods_b", (-7.42, 0, -2.9), math.pi / 2); s.put("guitar", (-7.0, 0, -1.5), 1.2); s.put("radio", (-6.2, 1.0, -D + 0.3), 0.2); s.put("lamp_hang", (-3.5, H, 1.3), 0, 1, "#e8b54a"); s.lamp((-3.5, H - 0.95, 1.3), power=1.6); s.put("pot_palm", (-6.7, 0, 3.4), 0.7, 0.9); s.put("picture_a", (-2.3, 1.35, -D + 0.17), 0)
    s.put("sofa", (3.0, 0, -D + 0.72), 0, 1, "#d9a53a"); s.put("armchair", (1.75, 0, 0.35), 1.3, 1, "#4f8f88"); s.put("table_cafe", (3.0, 0, -1.6), 0.4); s.put("cups", (3.0, 0.74, -1.6), 1.0); s.put("rug_round", (3.0, 0.0, -1.7)); s.put("picture_b", (3.0, 1.62, -D + 0.12)); s.put("coffee_machine", (6.9, 0.92, 1.7), -math.pi / 2); s.box(6.55, 7.45, 0, 0.92, 0.9, 2.5, "painted", "#7fb09c", along=(0, 1, 0)); s.box(6.5, 7.47, 0.9, 0.95, 0.85, 2.55, "timber", WARM, along=(0, 0, 1)); s.put("fridge", (7.05, 0, 3.4), -math.pi / 2, 1, "#efe2c4"); s.put("lamp_hang", (3.0, H, -1.5), 0.3, 1, "#d9684c"); s.lamp((3.0, H - 0.95, -1.5), power=1.3); s.put("pot_fern", (1.5, 0, 3.7), 0.4, 0.8); s.put("bottles", (7.0, 0.95, 2.25), -1.2)
    s.spot("radio", "radio", (-6.2, 0.0, -D + 1.05), math.pi, "Radio Saltvik"); s.spot("radio-prat", "talk", (-3.45, 0.0, 0.4), 0.0, "Radio Saltvik"); s.spot("radio-sofa", "sit", (3.3, 0.42, -D + 0.75), 0.1); s.spot("radio-host", "work", (-3.45, 0.0, 0.4), 0.0); s.spot("radio-balkong", "lean", (2.0, 0.0, D + 1.1), 0.1); s.spot("radio-balkong-2", "photo", (-5.4, 0.0, D + 1.0), 0.0, "The whole town, and what it has hung out to dry")
    # the roof: dishes, a chair that somebody carries up when there is sun
    s.put("deck_chair_sea", (-5.0, H + 0.34, -1.2), 0.3); s.put("cool_box", (-5.9, H + 0.34, -0.7), 0.8, 1, "#e26c50"); s.put("vent", (4.8, H + 0.34, -2.6)); s.put("aerial_a", (6.6, H + 0.34, 2.0), 0.6); s.put("roof_hatch", (5.8, H + 0.34, -0.6)); ladder(s, -6.7, -1.6, H + 0.38, z0 - 0.52, 0.0, lean=0.42, over=0.8, tint="#e8b54a"); s.spot("radio-tak", "lie", (-5.0, H + 0.7, -1.2), 0.3)
    dish(s, (-1.6, H + 0.34, -1.9), 1.15, 0.5, 0.6); dish(s, (1.4, H + 0.34, -2.4), 0.8, -0.6, 0.75)
    tufts(d, [s.w((x, 0, z)) for x, z in ((-W, D), (-W, -D), (W, -D), (W, D))], seed=1, skip=0.42, but=[(*s.w((W - door[0], 0, -D))[[0, 2]], 1.7), (*s.w((W - door[1], 0, -D))[[0, 2]], 1.5)])
    return s


def dish(s, at, r, yaw, up, tint="#ece8dd", post=0.75):
    """A bowl that listens: yaw the way it looks, up how far over the horizon."""
    c = s.sub(at, yaw); a = np.linspace(0, 1, 6); pr = [(r * q, 0.30 * r * q * q) for q in a] + [(r, 0.30 * r + 0.03), (r * 0.98, 0.30 * r + 0.035)] + [(r * q, 0.30 * r * q * q + 0.035) for q in a[::-1][1:]]
    y = post + r * 0.35; M = RX(math.pi / 2 - up); g = lathe(pr, 22, (1, 1, 1), crease=40).xf(M, (0, y, 0.12)); c.add(g, "metal", tint, small=False); ax = M @ np.array([0, 1.0, 0]); f = np.array([0, y, 0.12]) + ax * r * 0.95
    c.add([beam(np.array([0, y, 0.12]) + M @ np.array([math.sin(b) * r * 0.86, 0.26 * r, math.cos(b) * r * 0.86]), f, 0.022, 0.022, (1, 1, 1), ch=0.003) for b in (0.5, 2.6, 4.7)], "metal", STEEL, small=True); c.add(lathe([(0, -0.08), (0.055 + r * 0.02, -0.08), (0.055 + r * 0.02, 0.1), (0, 0.1)], 8, (1, 1, 1)).xf(M, f), "metal", IRON, small=True)
    c.add(pole((0, -0.02, -0.12), (0, y - 0.05, -0.12), 0.05 + 0.02 * r, (1, 1, 1), sides=9, segs=1), "metal", STEEL); c.add(beam((0, y - 0.12, -0.12), (0, y, 0.10), 0.12, 0.12, (1, 1, 1), ch=0.015), "metal", STEEL); c.add([beam((math.sin(b) * r * 0.55, 0.02, math.cos(b) * r * 0.55 - 0.12), (0, post * 0.62, -0.12), 0.035, 0.035, (1, 1, 1), ch=0.004) for b in (0.3, 2.4, 4.5)], "metal", STEEL, small=True)
    c.block(-r * 0.5, r * 0.5, 0, y + r * 0.3, -0.3, 0.3, "metal", SMOOTH)
    return s


def yard(d):
    """What stands round the mast: a rock wall that is held back, the engine that makes the electricity, the dishes, his moped."""
    s = Site(d, MAST); hand = Hand(33)
    # the hill is held back in the north and west by a wall as high as it has to be
    line = [(-69.2, -371.0), (-69.4, -382.6), (-60.0, -383.4), (-50.0, -383.2), (-43.4, -381.6), (-40.0, -378.4)]
    for a, b, h in [((-69.2, -371.0), (-69.28, -377.2), 1.1), ((-69.33, -380.0), (-69.4, -382.6), 1.1)] + list(zip(line[1:-1], line[2:], (2.5, 3.1, 3.3, 3.0))):   # the low one has an opening: there the path to the top begins
        drystone(s, [a, b], h, 0.6, int(-a[0]), level=YARD + h, real=0.5, foot=0.7, piece=3.0, lean=0.09)
        if h < 2:
            continue   # a wall one looks over: nothing behind it to hold
        # what lies behind it, up to where the hill is as high as the wall
        n = unit(np.array([-(b[1] - a[1]), b[0] - a[0]])); n = n if n @ (np.array([-56, -400]) - np.array(a)) > 0 or h < 2 else -n; q = np.linspace(0, 1, 7); m = np.array(a) + (np.array(b) - np.array(a)) * q[:, None]; reach = []
        for c in m:
            t = 0.3
            while t < 5 and ground(*(c + n * t)) < YARD + h - 0.05:
                t += 0.1
            reach.append(t + 0.25)
        reach = np.array(reach)
        lo = np.stack([m[:, 0] + n[0] * 0.25, np.full(7, YARD + h - 0.09), m[:, 1] + n[1] * 0.25], 1); hi = np.stack([m[:, 0] + n[0] * reach, [max(YARD + h - 0.09, ground(*(c + n * r)) + 0.02) for c, r in zip(m, reach)], m[:, 1] + n[1] * reach], 1); W_ = Site(d); f = strip(lo, hi); W_.add(f, "grass", GRASS); W_.hard(f, "earth")
    # the engine house, and the engine that did not fit
    g = Site(d, (-46.6, YARD, -379.6), -0.28); g.box(-1.7, 1.7, -0.4, 0.12, -1.35, 1.35, "concrete", "#ddd6c8", 0.04); opening_wall(g, (-1.6, 1.25), (1.6, 1.25), 0.1, 2.35, 0.2, [(1.0, 2.0, 0.1, 2.25)], "plaster_worn", "#e9dcc0"); opening_wall(g, (1.6, 1.25), (1.6, -1.25), 0.1, 2.35, 0.2, [(0.7, 1.8, 1.3, 1.95)], "plaster_worn", "#e9dcc0"); opening_wall(g, (1.6, -1.25), (-1.6, -1.25), 0.1, 2.35, 0.2, [], "plaster_worn", "#e9dcc0"); opening_wall(g, (-1.6, -1.25), (-1.6, 1.25), 0.1, 2.35, 0.2, [], "plaster_worn", "#e9dcc0")
    g.add([beam((1.52, 1.34 + 0.1 * i, -0.4 + 0.02), (1.52, 1.34 + 0.1 * i, 0.62), 0.09, 0.018, (1, 1, 1), ch=0.003, up=(0.6, 1, 0)) for i in range(7)], "metal", "#8a9a90", small=True); g.put("generator", (0.35, 0.12, -0.25), 0.4); g.put("door_leaf", (-0.6, 0.12, 1.33), -2.2, 1, "#6d8f86")
    roof = np.array([[(x, 2.62 - 0.22 * (z + 1.6) / 3.3, z) for z in np.linspace(-1.65, 1.75, 4)] for x in np.linspace(-1.95, 1.95, 5)]); g.add(sheet(roof, (1, 1, 1)), "tin", "#d9b48f", along=(0, -0.066, 1), both=True); g.hard(hexa([(-1.95, 2.45, -1.65), (1.95, 2.45, -1.65), (1.95, 2.2, 1.75), (-1.95, 2.2, 1.75)], [(-1.95, 2.63, -1.65), (1.95, 2.63, -1.65), (1.95, 2.41, 1.75), (-1.95, 2.41, 1.75)]), "metal")
    g.add([beam((x, 2.44, -1.6), (x, 2.24, 1.7), 0.06, 0.1, (1, 1, 1), ch=0.008) for x in (-1.6, 0, 1.6)], "timber", OLDWOOD, along=(0, 0, 1)); g.add(sweep([(1.72, 1.6, -0.9), (2.0, 1.65, -0.9), (2.05, 2.0, -0.9), (2.05, 3.3, -0.9)], tube_profile(0.06, 8), (1, 1, 1)), "metal", RUST); g.add(lathe([(0.0, 3.52), (0.13, 3.42), (0.13, 3.40), (0, 3.44)], 9, (1, 1, 1)).at(2.05, 0, -0.9), "metal", RUST, small=True)
    g.put("gas_bottle", (2.05, 0, 0.9), 0, 1, "#d9684c"); g.put("gas_bottle", (2.35, 0, 0.55), 1, 1, "#e9e0d0"); g.put("tool_box", (-1.9, 0.0, 1.7), 0.5); g.lamp((0, 2.05, 1.6), power=0.7); g.put("lamp_wall", (0, 2.3, 1.36))
    # the dishes, on their feet in the grass
    for x, z, r, a, u in ((-65.4, -378.9, 1.65, 0.6, 0.55), (-61.2, -381.0, 1.05, -0.35, 0.8), (-66.6, -374.6, 0.95, 1.2, 0.5)):
        b = Site(d, (x, YARD, z)); b.add(lathe([(r * 0.62, -0.4), (r * 0.62, 0.16), (r * 0.56, 0.22), (0, 0.22)], 12, (1, 1, 1), crease=30), "concrete", "#d9d2c4"); b.hard(lathe([(r * 0.62, -0.4), (r * 0.62, 0.22), (0, 0.22)], 10, (1, 1, 1)), "stone"); dish(b, (0, 0.22, 0), r, a, u, post=0.9)
    w = Site(d); y = YARD
    w.put("moped", (-60.8, y, -368.6), 1.9, 1, "#7fb8a8"); w.put("bench", (-62.6, y, -367.6), 0.15, 1, "#e8d2a8"); w.put("bin", (-64.3, y, -367.3), 0.4); w.put("lamp_post", (-49.6, y, -364.6), 0.6); w.lamp((-49.6, y + 3.2, -364.6), power=2.0); w.put("lamp_post", (-66.2, y, -370.4), 0.2); w.lamp((-66.2, y + 3.2, -370.4), power=1.6)
    w.put("barrel", (-43.9, y, -376.8), 0.3); w.put("barrel", (-43.4, y, -376.1), 1.1, 1, "#d8c8b4"); w.put("crate_long", (-50.4, y, -381.9), 0.1); w.put("crate_big", (-51.9, y, -381.8), 0.25); w.put("flag_pole", (-46.0, y, -364.4), 0.5); w.put("table_wood", (-57.0, y, -365.0), 0.05); w.put("bench_wood", (-57.0, y, -364.35), 0.05); w.put("bench_wood", (-57.0, y, -365.65), 0.05); w.put("cups", (-57.2, y + 0.74, -365.0), 0.6); w.put("trail_sign", (-68.0, y, -380.8), 0.75)
    w.spot("radio-bord", "eat", (-57.4, y + 0.45, -365.65), 0.05); w.spot("radio-bord-2", "sit", (-56.6, y + 0.45, -364.35), math.pi); w.spot("radio-moped", "stand", (-61.6, y, -369.5), 0.9); w.spot("radio-ingenjor", "work", (-47.6, y, -377.4), 2.7)
    w.spot("radio-elverk", "sign", (-49.3, y, -378.4), heading((-49.3, 0, -378.4), (-46.6, 0, -379.6)), "The engine. It runs on anything. Do not test this"); w.spot("masten", "sign", tuple(np.array(MAST) + (-2.6, 0, 3.4)), heading((-2.6, 0, 3.4), (0, 0, 0)), "Forty-two metres. Whoever drops a spanner fetches it himself")
    # to the drop in the south, between the house and the road, a wall one sits on
    drystone(w, [(-57.3, -363.4), (-50.6, -363.1), (-46.2, -363.9)], 0.62, 0.55, 7, level=YARD + 0.62, real=0.6, piece=2.6)
    for i, x in enumerate((-55.2, -52.6)):
        w.spot(f"radio-mur-{i}", "sit", (x, y + 0.62, -363.2), 0.1 * i)
    w.walk([(-43.0, y, -372.5), (-49.5, y, -368.6), (-55.6, y, -367.7), (-61.0, y, -368.2)]); w.walk([(-61.0, y, -368.0), (-61.1, y, -366.9), (-61.1, y + 0.3, -365.3), (-62.6, y + 0.3, -364.6)]); w.walk([(-61.0, y, -368.0), (-63.4, y, -372.5), (-66.5, y, -380.0)]); w.walk([(-63.4, y, -376.5), (-67.4, y, -378.6), (-69.3, ground(-69.3, -378.6), -378.6), (-70.7, ground(-70.7, -379.4), -379.4)]); w.walk([(-49.5, y, -368.6), (-49.8, y, -377.5), (-56.0, y, -379.5), (-63.4, y, -376.5), (-63.4, y, -372.5)])
    d.named("radio", "Radio Saltvik", -58, -371, 24, "Ninety-eight point six. The records are older than the wind.")
    return s


# ----------------------------------------------------------------------
# the lookout
# ----------------------------------------------------------------------
WAVES = [("PLASK", 350, 178), ("MORMOR", 620, 1122), ("STRUPEN", -114, 645), ("LÅNGDANS", -556, 200)]
DECK = 113.55
RIM = [(113.2, -348.6), (120.0, -350.6), (127.4, -350.2), (133.2, -346.6), (136.4, -340.6), (136.2, -333.4), (132.4, -327.6), (126.2, -324.4), (119.4, -324.8), (113.4, -328.6)]

HATCH = (130.58, 131.68, -333.2, -332.1)     # x, x, z, z: the way down to what is under it


def lookout(d):
    """Utsikten: a floor hung out over the slope, with the names of the waves cut into its rail."""
    w = Site(d); hand = Hand(41); y = DECK
    # the inner part lies on the hill, in slabs; the outer hangs, in boards
    inner = [(112.6, -347.8), (113.2, -348.6), (120.0, -350.6), (126.95, -350.23), (126.95, -324.79), (126.2, -324.4), (119.4, -324.8), (113.4, -328.6), (112.9, -329.6)]   # out to the rail: short of it one stood on air
    w.add(prism(inner, y - 0.5, y), "flag", "#ffffff"); hx0, hx1, hz0, hz1 = HATCH; w.hard(prism(RIM, y - 0.35, y, holes=[[(hx0, hz0), (hx1, hz0), (hx1, hz1), (hx0, hz1)]]), "wood")
    # up from the road: two broad steps, and what the slabs rest on there
    w.add(beam((112.98, y - 0.72, -347.7), (113.26, y - 0.72, -329.7), 0.62, 0.62, (1, 1, 1), ch=0.0), "stone_wall", "#e4ddd0", along=(0, 0, 1), longest=4.0); w.hard(prism([(112.6, -347.8), (114.2, -347.8), (114.2, -329.6), (112.9, -329.6)], y - 0.9, y), "stone")
    for k, (x, top) in enumerate(((112.62, y - 0.30), (112.37, y - 0.62))):
        z = -343.6 - 0.5 * k; end = -333.6 + 0.5 * k; w.block(x - 0.26, x + 0.30, top - 0.9, top, z, end, "stone")
        while z < end - 0.05:
            l = min(end - z, hand.u(1.15, 1.75)); l = end - z if end - z - l < 0.6 else l; w.add(cubes([(x - 0.26 + hand.g(0.008), top - 0.17, z + 0.006)], [(x + 0.30, top, z + l - 0.006)], 0.028, hand.tone(colour("#efe8da"), 0.07), 0.01, hand), "flag"); w.add(cube(x - 0.22, x + 0.30, top - 0.9, top - 0.15, z + 0.01, z + l - 0.01, 0.0, skip=(2, 3)), "stone_wall", hand.tone(colour("#e4ddd0"), 0.05)); z += l
    # boards, all one way, cut to the shape
    from mathutils.geometry import intersect_line_line_2d
    rim = np.array(RIM); PLANK = 0.185; rows = np.arange(127.0, 136.6, PLANK)
    for i, x in enumerate(rows):
        cut = []
        for a, b in zip(rim, np.roll(rim, -1, 0)):
            if (a[0] - x) * (b[0] - x) < 0:
                cut.append(a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]))
        if len(cut) >= 2:
            z0, z1 = min(cut), max(cut)
            for a, b in ([(z0 - 0.06, z1 + 0.06)] if not hx0 - 0.06 < x < hx1 + 0.06 else [(z0 - 0.06, hz0), (hz1, z1 + 0.06)]):
                w.add(beam((x, y - 0.03 + hand.g(0.003), a), (x, y - 0.03, b), PLANK - 0.008, 0.055, (1, 1, 1), ch=0.008), "planks", hand.tone(lin(OLDWOOD), 0.07), along=(0, 0, 1), longest=5.2)
    hatch(d)
    # a white edge, and what holds it: beams out of the hill, struts down to rock
    for a, b in zip(rim, np.roll(rim, -1, 0)):
        if min(a[0], b[0]) > 118 or a[1] < -340 and b[0] > 115:
            w.add(beam((a[0], y - 0.2, a[1]), (b[0], y - 0.2, b[1]), 0.12, 0.34, (1, 1, 1), ch=0.02), "painted", "#f2ecdf", along=(b[0] - a[0], 0, b[1] - a[1]))
    mid = np.array([124.5, -338.0])
    for x, z in ((133.0, -346.2), (135.8, -340.2), (135.6, -334.0), (131.8, -328.4), (126.2, -325.2), (127.4, -349.4)):
        o = np.array([x, z]) - mid; o /= np.linalg.norm(o); t = np.array([x, z]) - o * 0.3; w.add(beam((mid[0] + o[0] * 3, y - 0.3, mid[1] + o[1] * 3), (t[0], y - 0.3, t[1]), 0.22, 0.32, (1, 1, 1), ch=0.025), "timber", DARKWOOD, along=(o[0], 0, o[1])); r = 0.0; foot = None
        for r in np.arange(np.linalg.norm(np.array([x, z]) - mid), 1.0, -0.25):
            q = mid + o * r; g = ground(*q); u = np.linalg.norm(t - q)
            if y - g < 1.05 * u + 1.2:
                foot = np.array([q[0], g - 0.4, q[1]]); break
        if foot is None:
            continue
        w.add(beam((t[0], y - 0.45, t[1]), foot, 0.26, 0.26, (1, 1, 1), ch=0.03), "timber", DARKWOOD, along=(foot - np.array([t[0], y, t[1]]))); w.hard(beam((t[0], y - 0.45, t[1]), foot, 0.26, 0.26, (1, 1, 1), ch=0.01), "wood"); w.add(boulder(hand, foot + [0, 0.3, 0], 0.62, 0.4), "concrete", "#d6cfc0")
    # the rail: broad enough for elbows. The names look up at whoever stands behind them and point
    out = [(118.6, -350.35), (127.4, -350.0), (133.05, -346.5), (136.2, -340.55), (136.0, -333.5), (132.25, -327.8), (126.15, -324.65), (119.6, -325.0)]; rail(w, [(a, y, b) for a, b in out], 1.02, "wood", 1.55, "#e9ddc6", mid=3)
    for a, b in zip(out[:-1], out[1:]):
        w.add(beam((a[0], y + 1.045, a[1]), (b[0], y + 1.045, b[1]), 0.27, 0.05, (1, 1, 1), ch=0.012), "timber", WARM, along=(b[0] - a[0], 0, b[1] - a[1]))
    eye = np.array([128.6, -337.6])
    for name, x, z in WAVES:
        o = unit(np.array([x, z]) - eye); best = None
        for a, b in zip(np.array(out)[:-1], np.array(out)[1:]):
            e = b - a; k = np.linalg.solve(np.stack([o, -e], 1), a - eye)
            if k[0] > 0 and 0 <= k[1] <= 1:
                best = (eye + o * k[0], math.atan2(o[0], o[1]))
        if best is None:   # behind the hill's shoulder: at the end of the rail, and an arrow that goes round it
            best = (np.array(out[-1]) + (0.6, 0.02), math.atan2(o[0], o[1]))
        p, a = best; l = 0.075 * len(name) + 0.11; tip = lambda g: g.xf(RX(-0.62)).xf(RY(math.pi)); c = Site(d, (p[0], y + 1.16, p[1]), a)   # an enamel plate on two pins, leaning back towards the one who reads it
        c.add(tip(cube(-l, l, -0.105, 0.105, -0.012, 0.0, 0.004)), "painted", "#f4efe2", gloss=0.6, small=True); c.add(tip(cube(-l - 0.012, l + 0.012, -0.117, 0.117, -0.016, -0.006, 0.003)), "metal", "#2f5f73", gloss=0.6, small=True); c.add(tip(words(name, 0.145, 0.014, 2, 0.003).at(-0.055, -0.004, 0.004)), "metal", "#2b4a5a", small=True); c.add(tip(raw([(l - 0.115, -0.03, 0.008), (l - 0.035, -0.03, 0.008), (l - 0.075, 0.055, 0.008)], [(0, 1, 2)], (0, 0, 1), (1, 1, 1))), "metal", "#c8382a", small=True); c.add([cube(q - 0.012, q + 0.012, -0.10, 0.0, -0.012, 0.012, 0.004) for q in (-l * 0.6, l * 0.6)], "metal", "#5b5349", small=True)
    # the wire comes in from the north-west, over a frame, and ends in a heap of old tyres
    a = math.atan2(WIRE_END[0] - ARM_END[0], WIRE_END[2] - ARM_END[2]); f = Site(d, (120.6, y, -339.3), a)
    for q in (-1, 1):
        f.add(beam((q * 1.35, -0.4, 0.2), (q * 0.75, 2.55, 0), 0.16, 0.16, (1, 1, 1), ch=0.02), "timber", "#c8493a"); f.block(q * 1.05 - 0.12, q * 1.05 + 0.12, 0, 2.4, -0.05, 0.25, "wood", SMOOTH); f.add(beam((q * 1.1, -0.3, 1.7), (q * 0.8, 2.3, 0.05), 0.11, 0.11, (1, 1, 1), ch=0.015), "timber", "#c8493a")
    f.add(beam((-1.05, 2.5, 0), (1.05, 2.5, 0), 0.18, 0.2, (1, 1, 1), ch=0.02), "timber", "#c8493a", along=(1, 0, 0)); f.block(-1.05, 1.05, 2.4, 2.6, -0.09, 0.09, "wood"); f.add(words("SE UPP", 0.2, 0.01).at(0, 2.5, 0.093), "metal", WHITE, small=True); f.add(words("SE UPP", 0.2, 0.01).xf(RY(math.pi)).at(0, 2.5, -0.093), "metal", WHITE, small=True); f.put("bunting_6", (-3.8, 2.45, 0.1), 0.0, 0.8)
    # a kiosk that is shut, and a machine that is not
    k = Site(d, (117.0, y, -346.6), 0.12); kiosk(k); k.put("vending_machine", (2.75, 0, -0.35), 0.05, 1, "#d9684c"); k.lamp((2.75, 1.5, 0.35), "#bfe6ff", 0.25, 0.6); k.put("bin", (3.6, 0, -0.2)); k.put("blackboard", (-1.5, 0, 1.9), 0.4)
    w.put("telescope", (133.8, y, -342.4), 1.15); w.put("telescope", (129.9, y, -327.6), 0.35); w.put("bench", (125.2, y, -327.4), math.pi + 2.75, 1, "#d9ecdf"); w.put("bench", (130.6, y, -346.6), 0.72, 1, "#f0dcb4"); w.put("bench_stone", (125.4, y, -346.4), 0.2); w.put("pot_agave", (127.0, y, -348.9), 0.3); w.put("pot_agave", (119.7, y, -326.0), 2.0, 0.9); w.put("lamp_post", (126.9, y, -343.4), 0.4); w.lamp((126.9, y + 3.2, -343.4), power=2.2); w.put("lamp_post", (122.4, y, -327.0), 1.4); w.lamp((122.4, y + 3.2, -327.0), power=1.6)
    # a rose of the winds let into the slabs, where the wire sets one down: which way is what, once and for all
    r = Site(d, (124.4, y + 0.007, -339.2), math.pi); up = (0, 1, 0); ring = lambda r0, r1, q0, q1, n: strip([(math.sin(a) * r0, 0, math.cos(a) * r0) for a in np.linspace(q0, q1, n)], [(math.sin(a) * r1, 0, math.cos(a) * r1) for a in np.linspace(q0, q1, n)])
    for q0, q1, col in ((1.86, 1.94, "#4d5f63"), (1.30, 1.34, "#b5563c")):
        r.add(ring(q0, q1, 0, TAU, 41), "flag", col, small=True)
    for i in range(8):
        a = i * TAU / 8; l = (1.78, 1.18)[i % 2]; tip = (math.sin(a) * l, 0.001 * (1 - i % 2), math.cos(a) * l)
        for s_, col in ((1, "#5a6b6e"), (-1, "#c96a48" if i % 2 == 0 else "#d9c6a2")):
            b = a + s_ * TAU / 16; e = (math.sin(b) * 0.40, tip[1], math.cos(b) * 0.40); r.add(raw([(0, tip[1], 0), e, tip], [(0, 1, 2)], up, (1, 1, 1)), "flag", col, small=True)
    for i, n in enumerate("NVSÖ"):
        a = i * TAU / 4; r.add(words(n, 0.34, 0.006, 3, 0.006).xf(RX(-math.pi / 2)).xf(RY(a + math.pi)).at(math.sin(a) * 2.16, 0, math.cos(a) * 2.16), "metal", "#4a4038", small=True)
    # tables for those who brought something, and for those who only brought themselves
    for i, (x, z, a, col) in enumerate(((120.6, -330.4, 0.4, "parasol_open_coral"), (124.7, -331.4, 1.3, "parasol_open_sea"), (122.4, -345.7, 0.9, None))):
        w.put("table_cafe", (x, y, z), a)
        if col:
            w.put(col, (x + 0.62 * math.sin(a + 1.5), y, z + 0.62 * math.cos(a + 1.5)), a)
        for j, b in enumerate((a, a + 2.5)):
            p = (x + 0.78 * math.sin(b), z + 0.78 * math.cos(b)); f = heading((p[0], 0, p[1]), (x, 0, z)); w.put("chair_bistro", (p[0], y, p[1]), f + hand.g(0.12)); w.spot(f"utsikten-bord-{2 * i + j}", ("sit", "eat")[j], (p[0], y + 0.45, p[1]), f)
        w.put(("cups", "bottles", "fruit_bowl")[i], (x, y + 0.74, z), 0.7 * i)
    for (ax, az), (bx, bz), l in (((117.8, -333.6), (127.3, -330.5), 10), ((122.4, -327.0), (127.3, -330.5), 6)):
        w.put(f"lamp_string_{l}", ((ax + bx) / 2, y + 3.12, (az + bz) / 2), math.atan2(-(bz - az), bx - ax)); w.lamp(((ax + bx) / 2, y + 2.6, (az + bz) / 2), "#ffbf73", 0.5, 1.3)
    for x, z in ((117.8, -333.6), (127.3, -330.5)):
        w.add(pole((x, y - 0.1, z), (x, y + 3.3, z), 0.055, (1, 1, 1), sides=8, segs=2, wob=0.01), "timber", "#e9ddc6", along=(0, 1, 0)); w.block(x - 0.06, x + 0.06, y, y + 3.2, z - 0.06, z + 0.06, "wood", SMOOTH); w.add(cube(x - 0.16, x + 0.16, y - 0.05, y + 0.06, z - 0.16, z + 0.16, 0.02), "concrete", "#d6cfc0")
    w.put("moped", (115.3, y, -344.4), -math.pi / 2 - 0.35, 1, "#e8b54a"); w.put("planter_stone", (113.75, y, -346.2), math.pi / 2 + 0.03); w.put("planter_stone", (113.95, y, -331.4), math.pi / 2 - 0.05); w.put("barrel_flowers", (114.3, y, -329.9), 0.8)
    # a frame to put one's face in
    c = Site(d, (133.9, y, -336.9), math.atan2(100, 170)); [c.add(cube(*q, 0.02), "painted", "#e8b54a", along=(0, 1, 0)) for q in ((-1.15, -0.98, 0.0, 2.2, -0.05, 0.05), (0.98, 1.15, 0.0, 2.2, -0.05, 0.05), (-1.15, 1.15, 2.05, 2.22, -0.05, 0.05), (-1.15, 1.15, 0.62, 0.79, -0.05, 0.05))]; c.add(words("UTSIKTEN 113 M", 0.12, 0.008).xf(RY(math.pi)).at(0, 0.705, -0.056), "metal", TAR, small=True); c.block(-1.15, -0.98, 0, 2.2, -0.05, 0.05, "wood"); c.block(0.98, 1.15, 0, 2.2, -0.05, 0.05, "wood"); c.block(-1.15, 1.15, 2.05, 2.22, -0.05, 0.05, "wood"); c.block(-1.15, 1.15, 0.6, 0.8, -0.05, 0.05, "wood")
    w.spot("utsikten-foto", "photo", (132.4, y, -339.3), heading((132.4, 0, -339.3), (233, 0, -169)), "Utsikten"); w.spot("utsikten-kikare", "stand", (133.1, y, -342.7), 1.15); w.spot("utsikten-bank", "sit", (130.6, y + 0.45, -346.6), 0.72); w.spot("utsikten-bank-2", "sit", (125.2, y + 0.45, -327.4), math.pi + 2.75); w.spot("utsikten-racke", "lean", (135.58, y, -335.2), 1.54); w.spot("utsikten-racke-2", "lean", (128.97, y, -326.56), 0.48); w.spot("utsikten-automat", "stand", (119.9, y, -345.7), math.pi + 0.1)
    w.spot("utsikten-automat-skylt", "sign", (119.2, y, -345.4), math.pi + 0.05, "Four kinds of drink, all of them orange"); w.spot("utsikten-kiosk", "sign", (116.4, y, -344.2), math.pi + 0.1, "Open when he is up. He is not up")
    w.walk([(109.5, ground(109.5, -339.0), -339.0), (113.6, y, -341.5), (119.0, y, -343.5), (126.0, y, -341.0), (131.4, y, -340.4), (131.8, y, -337.4), (129.2, y, -334.9), (128.6, y, -330.2), (126.0, y, -329.2), (119.0, y, -331.0), (113.8, y, -335.0), (109.5, ground(109.5, -339.0), -339.0)])
    d.named("utsikten", "Utsikten", 124, -338, 22, "The view. Some of it is still being looked at.")
    under(d); return w



def hatch(d):
    """A lid in the floor that nobody has closed since they built it. Under it a ladder, and at its foot the best place of all."""
    w = Site(d); y = DECK; x0, x1, z0, z1 = HATCH; red = "#c8493a"
    w.add([cube(x0 - 0.09, x1 + 0.09, y - 0.32, y + 0.035, z0 - 0.09, z0, 0.012), cube(x0 - 0.09, x1 + 0.09, y - 0.32, y + 0.035, z1, z1 + 0.09, 0.012), cube(x0 - 0.09, x0, y - 0.32, y + 0.035, z0, z1, 0.012), cube(x1, x1 + 0.09, y - 0.32, y + 0.035, z0, z1, 0.012)], "timber", DARKWOOD, along=(1, 0, 0))
    # the lid stands against two posts on the north side, a rope goes round the rest of it
    l = Site(d, (0, y, z0 - 0.12), 0.0); n = 6; e = np.linspace(x0 - 0.02, x1 + 0.02, n + 1); l.add([cube(a + 0.005, b - 0.005, 0.03, 1.12, -0.035, 0.0, 0.006) for a, b in zip(e[:-1], e[1:])], "painted", red, along=(0, 1, 0)); l.add([cube(x0 + 0.04, x1 - 0.04, v, v + 0.1, -0.07, -0.035, 0.008) for v in (0.18, 0.88)], "painted", "#a93a2e", along=(1, 0, 0)); l.block(x0, x1, 0, 1.12, -0.07, 0.0, "wood"); l.add(words("NER", 0.24, 0.008).at((x0 + x1) / 2, 0.60, 0.006), "metal", "#f4efe2", small=True); l.add(torus(0.05, 0.011, 10, 5).at((x0 + x1) / 2, 0.98, 0.012), "metal", IRON, small=True)
    P = [(x1 + 0.10, z0 - 0.02), (x1 + 0.10, z1 + 0.10), (x0 + 0.02, z1 + 0.10)]
    for px, pz in P:
        w.add(pole((px, y - 0.1, pz), (px, y + 0.98, pz), 0.026, (1, 1, 1), sides=8, segs=1), "metal", WHITE, small=True); w.add(ball(0.045, (1, 1, 1), sides=8, rings=6, at=(px, y + 1.0, pz)), "metal", red, small=True)
    for (ax, az), (bx, bz) in zip(P[:-1], P[1:]):
        w.add(rope([(ax, y + 0.92, az), ((ax + bx) / 2, y + 0.78, (az + bz) / 2), (bx, y + 0.92, bz)], 0.014, (1, 1, 1), 5), "rope", None, small=True); w.block(min(ax, bx) - 0.03, max(ax, bx) + 0.03, y + 0.72, y + 0.92, min(az, bz) - 0.03, max(az, bz) + 0.03, "wood", SMOOTH)
    ladder(w, x0 + 0.17, 109.35, y + 0.25, (z0 + z1) / 2, -math.pi / 2, wide=0.44, tint=WHITE, over=0.62)


def under(d):
    """Below the lookout: the shelf from which they built it, and what somebody has made of it since."""
    w = Site(d); y = 109.35; c = Site(d, (131.2, y, -336.2), 0.12)
    for i, x in enumerate(np.arange(-1.35, 1.5, 0.21)):
        c.add(beam((x, -0.03, -4.2 + c.hand.g(0.05)), (x, -0.03, 4.2 + c.hand.g(0.05)), 0.19, 0.055, (1, 1, 1), ch=0.008), "planks", c.hand.tone(lin(OLDWOOD), 0.08), along=(0, 0, 1))
    c.block(-1.46, 1.46, -0.2, 0, -4.2, 4.2, "wood")
    for z in (-3.6, 0, 3.6):
        c.add(beam((-1.9, -0.16, z), (1.5, -0.16, z), 0.16, 0.2, (1, 1, 1), ch=0.02), "timber", DARKWOOD, along=(1, 0, 0)); fx = next((q for q in np.arange(-0.6, -5.0, -0.1) if -0.2 - c.gy(q, z) < 1.7 * (1.3 - q)), -1.0); c.add(beam((1.3, -0.2, z), (fx, c.gy(fx, z) - 0.35, z), 0.16, 0.16, (1, 1, 1), ch=0.02), "timber", DARKWOOD); c.add(boulder(c.hand, (fx, c.gy(fx, z) + 0.02, z), 0.42, 0.4), "concrete", "#d6cfc0"); c.add([beam((q, -0.2, z), (q, 3.95, z), 0.05, 0.05, (1, 1, 1), ch=0.008) for q in (1.42,)], "metal", IRON)
    rail(c, [(-1.3, 0, 4.15), (1.42, 0, 4.15), (1.42, 0, -4.15), (-1.3, 0, -4.15)], 0.95, "wood", 2.0, "#cdbb98", mid=1)
    c.put("hammock", (0.1, 1.75, 1.7), 0.15 + math.pi / 2); c.put("lantern_hang", (0.9, 3.6, -0.6)); c.lamp((0.9, 3.1, -0.6), power=0.9); c.put("cool_box", (-0.5, 0, -0.3), 0.4, 1, "#4f8f88"); c.put("crate", (0.2, 0, -3.75), 0.2, 1, "#e8b54a"); c.put("books", (0.2, 0.32, -3.75), 0.6); c.put("pot_empty", (1.0, 0, -3.7), 0, 1, "#d9684c"); c.put("rug", (0.2, 0.0, -1.9), 0.1); c.put("radio", (0.15, 0.0, -2.95), 1.2)
    for i in range(15):   # what grows in from the hill, now that nobody sweeps
        z = -4.3 + 0.62 * i + c.hand.g(0.12); x = -1.62 - c.hand.u(0, 0.5); yaw, size, back = c.yaw + math.pi / 2 + c.hand.g(0.5), c.hand.u(0.8, 1.35), c.hand.u(0.1, 0.45); leafy(d, ("fern", "big_leaf", "fern", "leaves_a", "fern", "moss_hang")[i % 5], c.w((x, c.gy(x, z) - 0.08, z)), yaw, size, c.hand.tone(lin("#cfe0a8"), 0.1), **({} if i % 5 == 1 else {"cells": (3, 3), "lean": -back}))
    c.spot("utsikten-under", "hammock", (0.1, 0.96, 1.7), 0.15, "Somebody has the best view on the island, and does not say so"); c.spot("utsikten-under-kant", "sit", (1.2, 0.02, -2.6), math.pi / 2)


def kiosk(k):
    """Three metres of kiosk: a hatch, a striped roof over it, what it had in 1987."""
    W, D, H = 1.55, 1.25, 2.35; k.box(-W - 0.08, W + 0.08, -0.3, 0.12, -D - 0.08, D + 0.08, "concrete", "#ddd6c8", 0.03)
    opening_wall(k, (-W, D), (W, D), 0.1, H, 0.12, [(0.35, 2.75, 1.05, 2.0)], "painted", SEAGREEN); opening_wall(k, (W, D), (W, -D), 0.1, H, 0.12, [], "painted", SEAGREEN); opening_wall(k, (W, -D), (-W, -D), 0.1, H, 0.12, [(1.0, 1.9, 0.1, 2.1)], "painted", SEAGREEN); opening_wall(k, (-W, -D), (-W, D), 0.1, H, 0.12, [], "painted", SEAGREEN)
    # the hatch, down: slats, a padlock, a note
    k.add([cube(-1.18, 1.18, 1.07 + 0.115 * i, 1.175 + 0.115 * i, D - 0.02, D + 0.025, 0.008) for i in range(8)], "painted", "#efe6d2", along=(1, 0, 0)); k.block(-1.2, 1.2, 1.05, 2.0, D - 0.05, D + 0.03, "wood"); k.add(words("STÄNGT", 0.26, 0.012).at(-0.1, 1.62, D + 0.035), "metal", "#c8382a", small=True); k.add(words("(solen)", 0.12, 0.008).at(0.62, 1.40, D + 0.035), "metal", TAR, small=True); k.box(-1.3, 1.3, 1.0, 1.05, D, D + 0.36, "timber", WARM, 0.012, along=(1, 0, 0)); k.add([beam((x, 0.72, D + 0.03), (x, 1.0, D + 0.3), 0.04, 0.05, (1, 1, 1), ch=0.006) for x in (-1.0, 1.0)], "timber", WARM)
    k.box(-W - 0.35, W + 0.35, H, H + 0.09, -D - 0.3, D + 0.45, "painted", "#efe6d2", 0.02); k.box(-W - 0.25, W + 0.25, H + 0.09, H + 0.13, -D - 0.2, D + 0.35, "tin", "#cfd8cf", 0.01, solid=False); k.put("awning_36_coral", (0, 2.32, D + 0.06), 0, 0.86); k.add(words("GLASS  KORV  UTSIKT", 0.24, 0.02).at(0, H + 0.34, D + 0.3), "metal", "#d9684c"); k.add([beam((x, H + 0.1, D + 0.28), (x, H + 0.5, D + 0.28), 0.03, 0.03, (1, 1, 1), ch=0.004) for x in (-1.2, 0, 1.2)], "metal", IRON, small=True)
    k.put("door_plain_flat", (0.1, 0.1, -D - 0.065), math.pi, 0.95, "#4f8f88"); k.put("crate_bottles", (-1.95, 0, -0.5), 0.3); k.put("crate_bottles", (-1.92, 0.31, -0.52), 0.5); k.put("gas_bottle", (-1.85, 0, 0.35), 0, 1, "#6f93a8"); d_ = k.d; d_.cut("poster_mormor", k.w((-W - 0.075, 1.45, 0.35)), k.yaw - math.pi / 2, turn=0.03); d_.cut("poster_radio", k.w((-W - 0.075, 1.5, -0.35)), k.yaw - math.pi / 2, turn=-0.04, scale=0.9); k.put("pot_herbs", (0.7, 1.05, D + 0.2), 0.1); k.put("bottles", (-0.8, 1.05, D + 0.18), 0.4)


# ----------------------------------------------------------------------
# the short cut, and the steps beside it for people who are carrying something
# ----------------------------------------------------------------------
def over_ground(x, z, half_wide, side, k=0.05, up=0.12):
    """The smoothest line that is nowhere under the ground: heights along points (x, z), `side` the way across them."""
    s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(z)))]); g = np.max([ground(x + side[0] * o, z + side[1] * o) for o in np.linspace(-half_wide, half_wide, 5)], 0) + up; D = (s[:, None] - s[None]) ** 2 * k
    dil = (g[None] - D).max(1); return s, (dil[None] + D).min(1)


def chute(d, a, b, wide=1.9, seed=0, k=0.05, up=0.14, lift=None, side=0.34, layer="planks", tint=OLDWOOD, legs=True):
    """A slide of boards down a slope, from a to b (x, z). Gives its middle line."""
    a, b = np.array(a, float), np.array(b, float); L = np.linalg.norm(b - a); n = max(6, int(L / 0.7)); q = np.linspace(0, 1, n + 1)[:, None]; m = a + (b - a) * q; t = (b - a) / L; r = np.array([-t[1], t[0]]); s, y = over_ground(m[:, 0], m[:, 1], wide / 2 + 0.1, r, k, up); hand = Hand(seed + 71); w = Site(d)
    if lift is not None:
        y = y + np.interp(s / s[-1], *lift)
    p = np.stack([m[:, 0], y, m[:, 1]], 1); R = np.array([r[0], 0, r[1]]); rows = max(4, round(wide / 0.21)); e = np.linspace(-wide / 2, wide / 2, rows + 1)
    for i in range(rows):   # boards that run the way he does
        c = (e[i] + e[i + 1]) / 2; w.add(sweep(p + R * c + [0, -0.03 + hand.g(0.004), 0], box_profile(wide / rows - 0.012, 0.05, 0.008), hand.tone(lin(tint), 0.09), up=(0, 1, 0), carry=False), layer, None, along=p[-1] - p[0], longest=2.4)
    w.hard(strip(p - R * (wide / 2 + 0.05), p + R * (wide / 2 + 0.05)), "wood")
    for q in (-1, 1):
        o = R * q * (wide / 2 + 0.03); w.add(sweep(p + o + [0, side / 2 - 0.06, 0], box_profile(0.055, side, 0.012), hand.tone(lin(tint), 0.06), up=(0, 1, 0), carry=False), layer, None, along=p[-1] - p[0], longest=2.4)
        lo, hi = p + o, p + o + [0, side - 0.06, 0]; f = strip(hi - R * 0.03, hi + R * 0.03); w.hard(f, "wood", SMOOTH); w.hard(strip(lo, hi) if q > 0 else strip(hi, lo), "wood", SMOOTH)
    if legs:
        for i in (range(1, n, 3) if legs is True else legs):
            tall = p[i][1] - min(ground(*(p[i] + R * q * (wide / 2 - 0.1))[[0, 2]]) for q in (-1, 1))
            if tall > 3.0:   # long legs hold each other
                for q in (-1, 1):
                    a_, b_ = p[i] + R * q * (wide / 2 - 0.1) - [0, 0.35, 0], p[i] - R * q * (wide / 2 - 0.1) - [0, tall - 0.5, 0]; o_ = np.array([t[0], 0, t[1]]) * 0.05 * q; w.add(beam(a_ + o_, b_ + o_, 0.09, 0.05, (1, 1, 1), ch=0.01), "timber", hand.tone(lin(OLDWOOD), 0.06), along=b_ - a_)
            for q in (-1, 1):
                c = p[i] + R * q * (wide / 2 - 0.1); g = ground(c[0], c[2])
                if c[1] - g > 0.1:
                    w.add(beam(c - [0, 0.06, 0], (c[0], g - 0.4, c[2]), 0.12, 0.12, (1, 1, 1), ch=0.015), "timber", hand.tone(lin(DARKWOOD), 0.06), along=(0, 1, 0))
            w.add(beam(p[i] - R * (wide / 2 + 0.15) - [0, 0.1, 0], p[i] + R * (wide / 2 + 0.15) - [0, 0.1, 0], 0.12, 0.08, (1, 1, 1), ch=0.012), "timber", hand.tone(lin(DARKWOOD), 0.06), along=R)
    return p


def flume(d, a, b, wide=1.5, seed=0, tint="#c6b698"):
    """A length of an old wooden water channel, high on its legs: dry, and as good a road as any."""
    a, b = np.array(a, float), np.array(b, float); L = np.linalg.norm(b - a); t = (b - a) / L; r = unit(np.cross(t, (0, 1, 0))); hand = Hand(seed); w = Site(d); n = 6
    for i in range(n):
        c = (i + 0.5) / n * wide - wide / 2; u, v = hand.u(-0.12, 0.10), hand.u(-0.10, 0.12); w.add(beam(a + r * c + t * u - [0, 0.03, 0], b + r * c + t * v - [0, 0.03, 0], wide / n - 0.012, 0.055, (1, 1, 1), ch=0.008), "planks", hand.tone(lin(tint), 0.09), along=t, longest=2.4)
    for q in (-1, 1):
        o = r * q * (wide / 2 + 0.03); w.add(beam(a + o + [0, 0.12, 0], b + o + [0, 0.12, 0], 0.055, 0.40, (1, 1, 1), ch=0.012), "planks", hand.tone(lin(tint), 0.07), along=t, longest=2.4)
        k = r * q * 0.04; lo, hi = np.array([a + o - k, a + o + k, b + o + k, b + o - k]), 0; w.hard(hexa(lo - [0, 0.1, 0], lo + [0, 0.30, 0]), "wood", SMOOTH)
    k = r * (wide / 2 + 0.05); lo = np.array([a - k, a + k, b + k, b - k]); w.hard(hexa(lo - [0, 0.14, 0], lo), "wood"); m = max(2, round(L / 3.0))
    for i in range(m + 1):   # a yoke under it, two legs, a brace
        c = a + (b - a) * (0.06 + 0.88 * i / m); w.add(beam(c - r * (wide / 2 + 0.28) - [0, 0.14, 0], c + r * (wide / 2 + 0.28) - [0, 0.14, 0], 0.14, 0.14, (1, 1, 1), ch=0.018), "timber", hand.tone(lin(DARKWOOD), 0.06), along=r); feet = []
        for q in (-1, 1):
            h = c + r * q * (wide / 2 + 0.12); g = ground(h[0], h[2]); s = min(0.22 * (h[1] - g), 1.1); f = h + r * q * s; g = ground(f[0], f[2]); feet.append((h - [0, 0.2, 0], np.array([f[0], g - 0.4, f[2]])))
            if h[1] - g > 0.4:
                w.add(beam(feet[-1][0], feet[-1][1], 0.15, 0.15, (1, 1, 1), ch=0.02), "timber", hand.tone(lin(DARKWOOD), 0.07), along=(0, 1, 0)); w.hard(beam(feet[-1][0], feet[-1][1], 0.15, 0.15, (1, 1, 1), ch=0.01), "wood", SMOOTH)
        if c[1] - ground(c[0], c[2]) > 2.4:
            for (p, q_), (e, f) in (feet, feet[::-1]):
                w.add(beam(p + (q_ - p) * 0.08 + t * 0.09, e + (f - e) * 0.72 + t * 0.09, 0.04, 0.13, (1, 1, 1), ch=0.01), "timber", OLDWOOD, along=f - p, small=True)


def pipe(d, a, b, R=1.05, wall=0.12, seed=0, tint="#cfc8ba", layer="concrete", solid=True, sides=20):
    """A length of concrete pipe with a man's height of room in it."""
    a, b = np.array(a, float), np.array(b, float); t = unit(b - a); w = Site(d); L = np.linalg.norm(b - a); u = unit(np.cross(np.cross(t, (0, 1, 0)), t)); r = np.cross(t, u); M = np.stack([r, t, u], 1)
    pr = [(R - 0.02, 0.0), (R, 0.03), (R, L - 0.03), (R - 0.02, L)]; g = lathe(pr, sides, (1, 1, 1), crease=80); g.n = -g.n; g.t = g.t[:, ::-1]; o = lathe([(R, 0), (R + wall - 0.02, 0), (R + wall, 0.03), (R + wall, 0.32), (R + wall + 0.09, 0.36), (R + wall + 0.09, 0.02 + 0.6), (R + wall, 0.66), (R + wall, L - 0.03), (R + wall - 0.02, L), (R, L)], sides, (1, 1, 1), crease=30)
    for q in (g, o):
        if np.linalg.det(M) < 0:
            q.xf(np.diag([-1.0, 1, 1]))
        w.add(q.xf(M if np.linalg.det(M) > 0 else M @ np.diag([-1.0, 1, 1]), a), layer, tint, along=t)
    if solid:
        k = 10; A = (np.arange(k + 1) - 0.5) * TAU / k; ring = lambda c, q: c + (r * np.sin(A)[:, None] - u * np.cos(A)[:, None]) * q
        for q, inn in ((R, True), (R + wall, False)):
            l, h = ring(a, q), ring(b, q)
            for i in range(k):
                f = np.array([l[i], l[i + 1], h[i + 1], h[i]]); m = f.mean(0); c = (a + b) / 2; n = np.cross(f[1] - f[0], f[3] - f[0]); out = m - c - t * ((m - c) @ t); n = n * (1 if (n @ out > 0) != inn else -1); w.hard(raw(f, [(0, 1, 2), (0, 2, 3)], unit(n), (1, 1, 1)), "stone")
    return w


def trunk(d, a, b, r0=0.6, r1=0.38, seed=0, roots=True, bend=0.25, tint="#ffffff"):
    """A tree that fell and stayed: thick end at a, thin at b (x, y, z of its middle). A clean strip along its back to run on."""
    a, b = np.array(a, float), np.array(b, float); hand = Hand(seed + 51); L = np.linalg.norm(b - a); n = max(8, int(L / 0.9)); q = np.linspace(0, 1, n + 1); t = unit(b - a); side = unit(np.cross((0, 1, 0), t)); w = Site(d)
    path = a + (b - a) * q[:, None] + side * (bend * np.sin(q * math.pi * 1.3) * L / 18)[:, None]; r = r0 + (r1 - r0) * q ** 0.8; sides = 14; an = np.arange(sides) * TAU / sides; T, S_, U = frames(path, carry=False)
    P = np.array([[path[i] + (S_[i] * math.cos(c) + U[i] * math.sin(c)) * r[i] * (1 + 0.07 * math.sin(3 * c + i * 0.4) + 0.05 * hand.g(1)) * (1.0 if math.sin(c) < 0.6 else 0.96) for c in an] for i in range(n + 1)]); g = sheet(P, (1, 1, 1), wrap=True)
    if (g.n[: sides] * (P[0] - path[0])).sum() < 0:
        g.n = -g.n; g.wind_up()
    w.add(g, "bark", tint, along=t); w.add(lathe([(0, 0), (r1, 0), (r1, 0.02), (0, 0.05)], 14, (1, 1, 1)).xf(turned(t) @ RZ(-math.pi / 2), b), "timber", "#caa67a", small=True)
    top = path + [0, 1, 0] * (r * 0.97)[:, None] * 1.0; h = 0.29; w.hard(strip(top - side * h, top + side * h), "wood")
    for s_ in (-1, 1):
        lo = path + side * s_ * (r * 0.95)[:, None]; e = top + side * s_ * h; w.hard(strip(e, lo) if s_ > 0 else strip(lo, e), "wood", 0); m = path - [0, 1, 0] * (r * 0.7)[:, None] + side * s_ * (r * 0.62)[:, None]; w.hard(_facing(lo, m, side * s_), "wood")
    w.hard(_facing(path - [0, 1, 0] * (r * 0.7)[:, None] - side * (r * 0.62)[:, None], path - [0, 1, 0] * (r * 0.7)[:, None] + side * (r * 0.62)[:, None], np.array([0, -1.0, 0])), "wood")
    # moss along its back, in scales
    for i in range(int(L * 2.2)):
        k = hand.u(0.02, 0.98); c = np.array([np.interp(k, q, path[:, j]) for j in range(3)]); o = hand.g(0.8); rr = np.interp(k, q, r); e = c + (np.array([0, 1.0, 0]) * math.cos(o) + side * math.sin(o)) * rr * 0.96; w.add(ball(1, (1, 1, 1), sides=7, rings=3, squash=(hand.u(0.16, 0.42), 0.05, hand.u(0.16, 0.36)), at=(0, 0, 0)).xf(RZ(0) if abs(o) < 0.4 else rot(t, -o), e), "moss", "#c7dba2", small=True)
    for i in range(3):   # stubs of branches, none where one runs
        k = 0.35 + 0.2 * i; c = np.array([np.interp(k, q, path[:, j]) for j in range(3)]); s_ = 1 if i % 2 else -1; v = unit(side * s_ + t * 0.5 + np.array([0, -0.15 + 0.2 * i, 0])); w.add(pole(c + v * 0.3, c + v * hand.u(0.9, 1.9), 0.13, (1, 1, 1), sides=8, segs=3, wob=0.08, seed=i, taper=(1.3, 0.6)), "bark", tint, along=v)
    if roots:
        for i in range(13):
            c = i * TAU / 13 + hand.g(0.12); v = unit(S_[0] * math.cos(c) + U[0] * math.sin(c) - t * 0.35); l = hand.u(0.8, 1.7) * r0 / 0.6; m = path[0] + v * r0 * 0.5; w.add(sweep([m, m + v * l * 0.5 - t * 0.1, m + v * l - t * hand.u(0.0, 0.5) + hand.g(0.1, 3)], tube_profile(0.13 * r0 / 0.6, 7), (1, 1, 1), scale=[1.5, 0.9, 0.3]), "bark", "#b89f84", along=v)
        w.add(ball(1, (1, 1, 1), sides=11, rings=6, squash=(1, 1, 1)).xf(np.stack([S_[0] * r0 * 1.7, U[0] * r0 * 1.7, t * 0.42], 1), path[0] - t * 0.18), "forest", "#c9a98a")
    return path


def _facing(a, b, out):
    g = strip(a, b); f = np.cross(g.p[g.t[:, 1]] - g.p[g.t[:, 0]], g.p[g.t[:, 2]] - g.p[g.t[:, 0]]); out = np.broadcast_to(out, (3,))
    if (f @ out).sum() < 0:
        g.t = g.t[:, ::-1]
    g.n = np.broadcast_to(unit(out), g.p.shape).copy(); return g


def short_cut(d):
    w = Site(d); hand = Hand(61); gy = lambda x, z: ground(float(x), float(z))
    # over the knoll: a log somebody sat on, stones in the grass
    w.put("trunk_fallen", (0.7, gy(0.7, -346.4) - 0.10, -346.4), 0.50); w.put("cairn", (-3.0, gy(-3.0, -347.0), -347.0), 0.4)
    # the first slide, to the road
    one = chute(d, (2.5, -341.2), (0.6, -316.9), 2.0, 1, k=0.11)
    # the rail of the road is there already (see the road). Over it, and into the old water stairs
    two = chute(d, (0.6, -305.6), (0.3, -287.3), 2.0, 2, k=0.11, layer="planks", tint="#b7b3a0")
    # beside it terraces, from when somebody grew something here: the slow way down
    last = None
    for i, z in enumerate((-302.9, -299.9, -297.0, -294.1, -291.2)):
        xs = np.linspace(3.0, 9.2, 9); y = max(ground(xs, np.full(9, z))) + 0.2; drystone(w, [(2.6, z), (9.4 + 0.4 * (i % 2), z)], 1, 0.5, 70 + i, level=y, foot=0.9, real=0.32, tint="#e7ead8", piece=3.4); w.add(prism([(2.5, z - 3.1), (9.6, z - 3.1), (9.6, z - 0.1), (2.5, z - 0.1)], y - 0.8, y - 0.06), "grass", GRASS); w.block(2.5, 9.6, y - 1.6, y - 0.04, z - 3.1, z, "earth")
        for k in range(5):   # what was sown there once and has gone on by itself
            x = 3.3 + 1.35 * k + hand.g(0.25); q = z - hand.u(0.5, 1.5); name = ("big_leaf", "leaves_a", "flowers_a", "fern", "leaves_b", "big_leaf")[(k + 2 * i) % 6]; yaw, size = hand.g(0.6), hand.u(0.8, 1.35)
            leafy(d, name, (x, max(gy(x, q), y - 0.06) - 0.06, q), yaw, size, hand.tone(lin("#d3e2ac"), 0.1), **({} if name == "big_leaf" else {"cells": (2, 2), "lean": -0.15}))
    # what was left over when the road was built: three lengths of pipe, one after the other
    Rp = 1.26; ps = [(0.3, -286.95), (0.5, -281.4), (0.8, -276.0), (1.2, -270.8)]; y = [gy(*p) + Rp + 0.04 for p in ps]; y[0] = min(y[0], two[-1][1] + Rp - 0.04)
    for i in range(3):
        a = np.array([ps[i][0], y[i], ps[i][1]]); b = np.array([ps[i + 1][0], y[i + 1], ps[i + 1][1]]); b = a + (b - a) * (0.90 if i < 2 else 1.0); pipe(d, a, b, Rp, 0.13, i, ("#cfc8ba", "#c3bdae", "#d6d0c2")[i]); s = Site(d, (a + b) / 2, heading(a, b)); s.put("trail_sign", (2.6, s.gy(2.6, 0.4), 0.4), 1.2) if i == 0 else None
        for q in (0.25, 0.8):   # chocks
            c = a + (b - a) * q; s2 = Site(d, c, heading(a, b)); s2.add([boulder(hand, (o, s2.gy(o, 0), 0), 0.55, 0.3) for o in (-1.2, 1.2)], "rock", small=True)
    # the flume: they floated stones down in it, in a year with rain. Two lengths of it are missing
    at_ = lambda z: np.array([1.35 + 2.65 * (z + 270.3) / 31.7, float(np.interp(z, (-270.3, -247.6, -238.6), (y[3] - Rp - 0.03, gy(3.25, -247.6) + 0.80, gy(4.0, -238.6) + 1.12))), z]); fl = [(-270.3, -261.0), (-258.4, -249.4), (-246.4, -238.6)]
    for i, (u, v) in enumerate(fl):
        flume(d, at_(u), at_(v), 1.5, 81 + i)
    # over the dip lies a tree that could not make up its mind which side to stay on
    a = np.array([4.0, gy(4.0, -235.6) + 0.62, -235.6]); b = np.array([4.6, gy(4.6, -214.0) + 0.45, -214.0]); trunk(d, a, b, 0.62, 0.42, 5)
    # and down to the street over boards that were a fence
    four = chute(d, (4.62, -211.6), (4.0, -191.9), 2.2, 3, k=0.12, legs=(1, 4, 7, 10, 13, 16, 19, 22, 27))   # the stairs from the street go through under its end
    # the start, and one way to run it
    y0 = YARD; p = lambda x, z, up=0.0: (x, gy(x, z) + up, z)
    line = [(-46.4, y0, -368.6), *[tuple(ROAD.off(q, -o)) for q, o in ((1306, 0.6), (1296, 1.2), (1286, 1.8), (1277, 2.6), (1271, 5.0))], (-2.2, gy(-2.2, -349.8), -349.8), (*p(0.4, -347.2), "vault"), (*p(1.9, -344.0), None), (*one[0], None), (*one[1], None), (*one[-1], None), (*p(0.6, -311.0), None), (*p(0.6, -308.6), "vault"),
            (*p(0.6, -306.4), None), (*two[1], None), (*two[-1], None), (0.32, y[0] - Rp - 0.4, -286.4, None), (0.5, y[1] - Rp, -281.4, None), (0.8, y[2] - Rp, -276.0, None), (1.2, y[3] - Rp, -270.8, None), (*at_(-269.0), None), (*at_(-261.4), 'jump'), (*at_(-257.2), None), (*at_(-249.8), 'jump'), (*at_(-245.2), None), (*at_(-238.8), None), (4.02, a[1] + 0.62, -234.6, "jump"), (4.5, b[1] + 0.42, -215.0, None), (*four[1], None), (*four[len(four) // 2], None), (*four[-1], None), (4.0, 24.05, -190.5), (4.0, 24.05, -187.0)]
    coins = coins_along(line, step=3.2)
    gates = [(*(ROAD.off(1286, -1.8) + [0, 1.0, 0]), 3.5), (*p(1.7, -344.6, 1.0), 3.0), (0.6, one[-1][1] + 1.0, one[-1][2], 3.0), (0.2, two[-1][1] + 1.0, two[-1][2], 3.0), (0.65, y[2] - 0.1, -278.5, 1.8), (4.25, (a[1] + b[1]) / 2 + 1.4, -225.0, 1.9), (4.0, four[-1][1] + 1.0, four[-1][2], 3.0), (4.0, 25.1, -187.0, 1.7)]
    d.put("route_post", (-46.9, y0, -366.9), 0.6); d.lamp((-46.9, y0 + 2.42, -366.9), power=0.8); d.put("route_bell", (4.0, 24.05, -187.0), 0.0); d.lamp((4.0, 26.2, -187.0), power=0.8)
    d.route("genvagen", "Genvägen", "The road takes a kilometre to say it. This takes a minute.", 2, (-46.4, y0, -368.6, heading(line[0], line[1])), gates, coins, line)
    # the path: from the street up along the ridge, over the road and up between its two bends
    way = [(-3.5, -190.9), (-0.4, -192.0), (4.0, -194.0), (9.6, -195.6), (17.5, -201.2), (15.0, -206.5), (11.0, -212.0), (10.6, -222.0), (12.0, -234.0), (12.6, -246.0), (13.6, -258.0), (13.2, -270.0), (12.6, -282.0), (12.4, -294.0), (11.6, -301.0), (12.6, -306.0), (14.0, -310.0), (16.55, -313.35)]; low = slope_path(d, way, 1.35, 3, tint="#efece0"); up = slope_path(d, [(22.5, -328.8), (21.7, -332.2), (22.4, -338.0), (20.6, -345.0), (20.2, -348.6)], 1.4, 4, tint="#efece0", lead=(False, True))
    for q, s_ in ((low, 1), (up, -1)):
        c = np.array(q); t = unit(np.gradient(c[:, [0, 2]], axis=0)); steep = np.abs(np.gradient(c[:, 1])) / np.maximum(np.linalg.norm(np.gradient(c[:, [0, 2]], axis=0), axis=1), 0.05); i = 0
        while i < len(c):   # chains where it is steep
            j = i
            while j < len(c) and steep[j] > 0.5:
                j += 1
            if j - i > 7:
                chain(w, [c[k] + [-t[k][1] * 0.72 * s_, 0, t[k][0] * 0.72 * s_] for k in range(i, j)], every=2.6, seed=i)
            i = max(j, i + 1)
    d.walk([(4.0, 24.05, -192.0), (3.2, 24.05, -190.6), (-3.4, 24.05, -190.2)] + low[::3] + [low[-1]]); d.walk(up[::3] + [up[-1]])
    w.put("bench", (9.4, gy(9.4, -219.5), -219.5), -0.6 + math.pi / 2, 1, "#e6ddc4"); w.spot("stigen-bank", "sit", (9.4, gy(9.4, -219.5) + 0.45, -219.5), -0.6 + math.pi / 2); w.put("signpost", (7.9, gy(7.9, -193.0) - 0.05, -193.0), 0.3); w.put("signpost", (14.4, gy(14.4, -307.6), -307.6), 2.6)
    return w
# ----------------------------------------------------------------------
# what stands along the road. A side is 1 (the right hand of whoever walks up) or -1 (his left)
# ----------------------------------------------------------------------
# where nothing may stand in the way: the paths, and Genvägen where it crosses
OPEN = {1: ((1036.0, 1041.5),), -1: ((1017.5, 1031), (1047.5, 1055.5), (1240.0, 1246.5), (1250, 1277), (383, 397))}


def road_y(s):
    q = ROAD.p(s)[0]; return ground(float(q[0]), float(q[1]))


def edge(s, side, o, up=0.0):
    """A point beside the road, at the height of its middle."""
    q = ROAD.off(s, side * o); return np.array([q[0], road_y(s) + up, q[2]])


def pieces(a, b, side, step):
    """The stretch from a to b, in lengths of about `step`, without what has to stay open."""
    n = max(1, round((b - a) / step)); e = np.linspace(a, b, n + 1); return [(u, v) for u, v in zip(e[:-1], e[1:]) if not any(u < q1 and v > q0 for q0, q1 in OPEN[side])]


def runs(a, b, side):
    """The same, as whole lengths."""
    out = [(a, b)]
    for q0, q1 in OPEN[side]:
        out = [r for u, v in out for r in ((u, min(v, q0)), (max(u, q1), v)) if r[1] - r[0] > 0.5]
    return out


def slant(d, p, q, x0, x1, y0, y1, ch=0.03, skip=()):
    """A block from p to q, upright, its top and foot as steep as the way between them: (its Site, what is seen, what is felt)."""
    p, q = np.asarray(p, float), np.asarray(q, float); m = (p + q) / 2; l = math.hypot(q[0] - p[0], q[2] - p[2]); k = (q[1] - p[1]) / l; c = Site(d, (m[0], m[1], m[2]), math.atan2(q[0] - p[0], q[2] - p[2]), off=(float(m[0] % 7), float(m[2] % 7)))
    g = cube(x0, x1, y0, y1, -l / 2, l / 2, ch, skip=skip); g.p[:, 1] += g.p[:, 2] * k; h = slab(x0, x1, y0, y1, -l / 2, l / 2); h.p[:, 1] += h.p[:, 2] * k; h.n = np.where(np.abs(h.n[:, 1:2]) > 0.5, unit(np.array([0, 1.0, -k])) * np.sign(h.n[:, 1:2]), h.n); return c, g, h


def white_stones(d, a, b, side, o=4.55, step=2.75):
    """The oldest kind: a stone every few steps, its head limewashed so that one sees it at night."""
    hand = Hand(int(a) + side + 5)
    for u, v in pieces(a, b, side, step):
        s = (u + v) / 2 + hand.g(0.1); q = ROAD.off(s, side * (o + hand.g(0.05))); y = road_y(s); c = Site(d, (q[0], 0, q[2]), ROAD.yaw(s) + hand.g(0.08)); h = y + 0.66 + hand.g(0.05); w = hand.u(0.15, 0.19); f = np.array([hand.g(0.02), 0, hand.g(0.02)])
        g = cube(-w, w, q[1] - 0.5, h - 0.24, -w * 0.85, w * 0.85, 0.03, skip=(2,)); t = cube(-w * 0.9, w * 0.9, h - 0.26, h, -w * 0.76, w * 0.76, 0.05, skip=(2,))
        for r in (g, t):
            r.p += f * (r.p[:, 1:2] - q[1])
        c.add(g, "rock", hand.tone(lin("#efe8dc"), 0.06)); c.add(t, "plaster", "#f6f1e4"); c.block(-w, w, q[1] - 0.5, h, -w * 0.85, w * 0.85, "stone")


def parapet(d, a, b, side, o=4.62, step=3.2, gap=0.42, h=0.8, thick=0.44, tint="#f2ecdf", real=4, pts=None, foot=None):
    """Lengths of low wall with a slit between them for the rain, a lid of flat stones on each. foot: how far it goes down, m (else to the ground)."""
    hand = Hand(int(a) * 3 + side + 5); w = Site(d)
    for u, v in (pieces(a, b, side, step) if pts is None else [(i, i + 1) for i in range(len(pts) - 1)]):
        if pts is None:
            p, q = edge(u + gap / 2, side, o), edge(v - gap / 2, side, o)
        else:
            p, q = np.asarray(pts[u], float), np.asarray(pts[v], float)
        low = min(ground(p[0], p[2]) - p[1], ground(q[0], q[2]) - q[1], ground(*((p + q) / 2)[[0, 2]]) - (p[1] + q[1]) / 2) - 0.45; low = low if foot is None else -foot; e = thick / 2; tone = hand.tone(lin(tint), 0.06)
        c, g, k = slant(d, p, q, -e, e, low, h - 0.09, 0.03, (2,)); c.add(g, "stone_wall", tone); c.hard(slant(d, p, q, -e, e, low, h)[2], "stone")
        c, g, k = slant(d, p, q, -e - 0.05, e + 0.05, h - 0.1, h, 0.028); c.add(g, "flag", hand.tone(lin("#efe8da"), 0.05))
        if real:
            l = math.hypot(q[0] - p[0], q[2] - p[2]); lo, hi = [], []; f = -side if pts is None else 1
            for i in range(real):   # some of its stones stand out, on the side the road is
                y = hand.u(0.05, h - 0.32); z = hand.u(-l / 2 + 0.02, l / 2 - 0.5); r = (q[1] - p[1]) / l * z; x0, x1 = sorted((-side * (e - 0.06), -side * (e + hand.u(0.015, 0.04)))); lo.append((x0, y + r, z)); hi.append((x1, y + r + hand.u(0.12, 0.2), z + hand.u(0.22, 0.42)))
            c.add(cubes(lo, hi, 0.026, np.array([hand.tone(lin(tint), 0.12) for _ in lo]), 0.05, hand, skip=(1 if side > 0 else 0,)), "stone_wall", small=True)


def steel(d, a, b, side, o=4.55, h=0.58, tint="#d5d3c8"):
    """The newest kind, from when there was money: a folded band of steel on posts, gone soft in the sun, ends turned into the ground."""
    hand = Hand(int(a) * 5 + side + 5); w = Site(d)
    for u, v in runs(a, b, side):
        n = max(2, round((v - u) / 2.4)); s = np.linspace(u, v, n + 1); P = np.array([edge(t, side, o, h) for t in s]); T = np.gradient(P, axis=0); r = unit(np.stack([-T[:, 2], 0 * T[:, 0], T[:, 0]], 1)) * -side   # towards the road
        for e, i in ((0, 1), (n, n - 1)):
            P[e, 1] -= 0.42
        prof = [(-0.02, -0.155), (0.04, -0.14), (0.065, -0.075), (0.0, -0.02), (0.0, 0.02), (0.065, 0.075), (0.04, 0.14), (-0.02, 0.155)]
        g = sheet(np.array([[P[i] + r[i] * x + [0, y, 0] for x, y in prof] for i in range(n + 1)]), (1, 1, 1)); w.add(g, "metal", tint, along=P[-1] - P[0], both=True, longest=3.0)
        for i in range(n + 1):
            q = P[i] - r[i] * 0.07; y = ground(float(q[0]), float(q[2])); w.add(beam((q[0], y - 0.4, q[2]), (q[0], P[i, 1] + 0.12, q[2]), 0.08, 0.1, (1, 1, 1), ch=0.008, up=T[i]), "metal", hand.tone(lin("#8d887d"), 0.06), small=True, longest=3.0)
            if i % 4 == 2:
                m = Site(d, P[i] + r[i] * 0.035, math.atan2(r[i][0], r[i][2])); m.add(cube(-0.05, 0.05, -0.035, 0.035, 0, 0.035, 0.008), "metal", "#ffb347", glow=0.35, small=True)
        for i in range(n):
            a_, b_ = P[i], P[i + 1]; lo = [np.array([q[0], min(ground(float(q[0]), float(q[2])), q[1]) - 0.2, q[2]]) for q in (a_, b_)]; z = r[i] * 0.07; y = np.array([0, 0.16, 0]); w.hard(hexa([lo[0] - z, lo[0] + z, lo[1] + z, lo[1] - z], [a_ - z + y, a_ + z + y, b_ + z + y, b_ - z + y]), "metal")


def logs(d, a, b, side, o=4.7, h=0.56, step=3.6):
    """And the cheapest: a tree on two stones."""
    hand = Hand(int(a) * 7 + side + 5); w = Site(d)
    for u, v in pieces(a, b, side, step):
        p, q = edge(u + 0.1, side, o, h), edge(v - 0.1, side, o + 0.02, h); w.add(pole(p, q, 0.16, (1, 1, 1), sides=10, segs=3, wob=0.02, seed=int(u), taper=(1.05, 0.9)), "bark", hand.tone(lin("#e8dcc8"), 0.08), along=q - p)
        for e in (p, q):
            w.add(cube(-0.012, 0.012, -0.15, 0.15, -0.15, 0.15, 0.01).xf(turned(q - p), e), "timber", "#dcc29a", small=True)
        for t in (0.16, 0.84):
            m = p + (q - p) * t; y = ground(float(m[0]), float(m[2])); c = Site(d, (m[0], 0, m[2]), ROAD.yaw(u) + hand.g(0.1)); c.add(cube(-0.24, 0.24, y - 0.4, m[1] - 0.09, -0.19, 0.19, 0.05, skip=(2,)), "rock", hand.tone(lin("#efe8dc"), 0.06))
        c, g, k = slant(d, p, q, -0.15, 0.15, -0.9, 0.16); c.hard(k, "wood")


def hold(d, a, b, side, o=6.0, most=2.5, step=2.7, seed=0, real=0.22, tint="#f2ede1"):
    """Where the hill was cut away: a dry wall as high as it has to be, and grass from its top to where the hill goes on."""
    w = Site(d); hand = Hand(int(a) + 9)
    for u, v in pieces(a, b, side, step):
        s = np.linspace(u, v, 3); foot = [ROAD.off(t, side * (o - 0.45))[1] for t in s]; hill = [ROAD.off(t, side * (o + 1.25))[1] for t in s]; h = min(max(hill) - min(foot) + 0.16, most)
        if h < 0.6:
            continue
        y = min(foot) + h; p, q = ROAD.off(u, side * o), ROAD.off(v, side * o); drystone(w, [(p[0], p[2]), (q[0], q[2])], h, 0.5, int(u), level=y, real=real, foot=0.4, piece=9, lean=0.10, tint=tint, capw=(0.42, 0.8), face=side)
        rows = [[], []]
        for t in (u - 0.05, v + 0.05):
            r = 0.2
            while r < 4.5 and ROAD.off(t, side * (o + r))[1] < y - 0.04:
                r += 0.12
            k = ROAD.off(t, side * (o + 0.18)); e = ROAD.off(t, side * (o + r + 0.3)); rows[0].append((k[0], y - 0.07, k[2])); rows[1].append((e[0], max(y - 0.07, e[1] + 0.02), e[2]))
        f = strip(rows[0], rows[1]) if side > 0 else strip(rows[1], rows[0]); w.add(f, "grass", hand.tone(lin(GRASS), 0.05)); w.hard(f, "earth")
        for i in range(2):   # what grows on top hangs over it, and what grows at its foot stands before it
            t = hand.u(u, v); e = ROAD.off(t, side * (o - 0.1)); n = ROAD.yaw(t) - side * math.pi / 2
            if hand.u() < 0.5:
                d.cut(("grass_a", "grass_b", "fern", "flowers_a", "flowers_b")[int(hand.u(0, 5))], (e[0], y - 0.05, e[2]), n + hand.g(0.4), scale=hand.u(0.7, 1.1), pin="foot", cells=(2, 3), tint=hand.tone(lin("#e2ecc4"), 0.08))
            if hand.u() < 0.6:
                e = ROAD.off(t, side * (o - 0.5)); d.cut(("grass_a", "grass_b", "fern", "flowers_a")[int(hand.u(0, 4))], (e[0], e[1] - 0.04, e[2]), n + hand.g(0.5), scale=hand.u(0.7, 1.15), pin="foot", cells=(2, 3), tint=hand.tone(lin("#dfe8c0"), 0.08))


def gutter(d, a, b, side, o=4.42, wide=0.62):
    """Along the foot of the cut hill the rain has a way of its own: a row of set stones, a dark bed of cobbles, an iron grate now and then."""
    w = Site(d); hand = Hand(int(a) + 41)
    for u, v in runs(a, b, side):
        s = np.linspace(u, v, max(2, round((v - u) / 2.6)) + 1); y = lambda t, k: max(ROAD.off(t, side * k)[1], road_y(t) - 0.02); L = [ROAD.off(t, side * o) for t in s]; R = [ROAD.off(t, side * (o + wide)) for t in s]
        for q, k in ((L, o), (R, o + wide)):
            for t, p in zip(s, q):
                p[1] = max(p[1], y(t, k)) + 0.035
        f = strip(L, R) if side > 0 else strip(R, L); w.add(f, "cobble", "#8f8d86", longest=2.8)
        lo, hi, Y = [], [], []
        for i, (p, q) in enumerate(zip(L[:-1], L[1:])):   # the set stones, a few to every length
            l = math.hypot(q[0] - p[0], q[2] - p[2]); c, g, k = slant(d, p, q, -0.085, 0.085, -0.16, 0.05, 0.022, (2,)); c.add(g, "flag", hand.tone(lin("#e9e2d2"), 0.08), longest=2.8)
        for t in np.arange(u + 9.0, v - 4.0, 46.0):
            p = ROAD.off(t, side * (o + wide / 2 + 0.02)); c = Site(d, (p[0], max(p[1], y(t, o + 0.3)) + 0.05, p[2]), ROAD.yaw(t)); c.add([cube(-0.27, 0.27, -0.03, 0.025, z, z + 0.035, 0.006) for z in np.arange(-0.36, 0.34, 0.075)] + [cube(x - 0.03, x + 0.03, -0.03, 0.03, -0.42, 0.42, 0.006) for x in (-0.28, 0.28)], "metal", "#4d4843", small=True); c.add(cube(-0.26, 0.26, -0.05, -0.02, -0.4, 0.4), "metal", "#16130f", small=True)


def culvert(d, s, side, o=6.9):
    """Where the hill's water comes out on the other side: a small arch in a wall of its own, wet flags under it, ferns that never had it so good."""
    p = ROAD.off(s, side * o); q = ROAD.off(s, side * (o + 0.7)); hand = Hand(int(s) + 43); c = Site(d, (p[0], q[1] + 0.38, p[2]), ROAD.yaw(s) - side * math.pi / 2); a = np.linspace(0, math.pi, 9)
    o_ = np.array([(-1.25, -1.2), (1.25, -1.2), (1.25, 0.86), (-1.25, 0.86)]); h_ = np.array([(math.cos(v) * 0.42, 0.10 + math.sin(v) * 0.42) for v in a] + [(-0.42, -0.35), (0.42, -0.35)])
    f = prism(o_, -0.24, 0.24, holes=[h_]); f.xf(RX(-math.pi / 2)); c.add(f, "stone_wall", "#e4ddcf"); c.add(cube(-1.2, 1.2, -1.2, 0.84, -1.9, -0.22, 0.03), "stone_wall", "#e4ddcf"); c.block(-1.25, 1.25, -1.2, 0.96, -1.9, 0.24, "stone"); c.add(cube(-1.35, 1.35, 0.84, 0.96, -1.95, 0.32, 0.03), "flag", "#efe8da"); c.add(cube(-0.6, 0.6, -0.5, 0.7, -0.215, -0.20), "metal", "#0f0e0c", small=True)
    b = (np.arange(7) + 0.5) * math.pi / 7; c.add(cubes(np.array([(math.cos(q) * 0.5 - 0.09, 0.10 + math.sin(q) * 0.5 - 0.1, 0.18) for q in b]), np.array([(math.cos(q) * 0.5 + 0.09, 0.10 + math.sin(q) * 0.5 + 0.1, 0.29) for q in b]), 0.02, np.array([hand.tone(lin("#efe8da"), 0.08) for _ in b]), 0.03, hand), "flag", small=True)
    z = 0.4
    for i in range(6):   # the wet way down
        y = c.gy(hand.g(0.1), z + 0.3) + 0.03; c.add(cube(-0.5 + hand.g(0.06), 0.5 + hand.g(0.06), y - 0.3, y + 0.04, z, z + 0.58, 0.04), "flag", "#8d897d", gloss=0.5, small=True); z += 0.6
    for x, z in ((-0.8, 0.45), (0.75, 0.5), (-0.7, 1.4), (0.85, 1.9), (-0.9, 2.5)):
        name = "fern" if hand.u() < 0.7 else "big_leaf"; yaw, size = ROAD.yaw(s) - side * math.pi / 2 + hand.g(0.7), hand.u(0.8, 1.2); leafy(d, name, c.w((x, c.gy(x, z) - 0.04, z)), yaw, size, hand.tone(lin("#cfe0a8"), 0.08), **({} if name == "big_leaf" else {"cells": (2, 3)}))


def jut(d, a, b, side, out, o=4.0, layer="flag", tint="#efe9dc", rim=True, h=0.8):
    """A place to stop at: the road's edge goes further out there, held by a wall."""
    n = max(2, round((b - a) / 2.2)); s = np.linspace(a, b, n + 1); I = np.array([edge(t, side, o, 0.02) for t in s]); O = np.array([edge(t, side, o + out, 0.02) for t in s]); w = Site(d)
    f = strip(O, I) if side < 0 else strip(I, O); w.add(f, layer, tint, longest=2.4); w.hard(f, "stone")
    ring = [I[0]] + list(O) + [I[-1]]
    for p, q in zip(I[:-1], I[1:]):   # a kerb where it meets the road, so that nobody looks under it
        c, g, k = slant(d, p, q, -0.16, 0.16, -0.75, 0.0, 0.03, (2,)); c.add(g, layer, tint, longest=2.4)
    for p, q in zip(ring[:-1], ring[1:]):
        low = min(ground(p[0], p[2]) - p[1], ground(q[0], q[2]) - q[1], ground(*((p + q) / 2)[[0, 2]]) - (p[1] + q[1]) / 2) - 0.5; c, g, k = slant(d, p, q, -0.24, 0.24, low, -0.005, 0.03, (2,)); c.add(g, "stone_wall", tint, longest=2.4); c.hard(k, "stone")
    if rim:
        parapet(d, 0, 0, side, h=h, pts=ring, tint=tint)
    return I, O


def board_stone(hand, l, w, broken=0.0):
    """What is left of a board, standing in the ground: its outline in the xy plane, the nose up."""
    k = np.linspace(0, 1, 13); half_ = w / 2 * np.sin(np.pi * np.clip(k * 0.86 + 0.12, 0, 1)) ** 0.62; half_[-1] = 0.02; y = k * l; keep = k >= broken; r = [(half_[i], y[i]) for i in range(13) if keep[i]]; e = [(-x, v) for x, v in r[::-1]]; foot = [] if not broken else [(-r[0][0] * 0.4, r[0][1] + 0.10), (0.0, r[0][1] - 0.06), (r[0][0] * 0.5, r[0][1] + 0.07)]
    o = r + e + foot[:0]; g = prism(np.array(o), -0.032, 0.032); g.xf(RX(-math.pi / 2)); g.p[:, 2] += 0; return g


def road(d):
    w = Site(d); hand = Hand(71)
    # ------------------------------------------------ the outer side: every few hundred metres another year's idea of safety
    white_stones(d, 432, 505, 1); parapet(d, 505, 587, 1); steel(d, 619, 700, 1); parapet(d, 700, 757, 1); steel(d, 781, 812, 1); white_stones(d, 829, 862, 1); parapet(d, 882, 896, 1); parapet(d, 912, 1014, 1, tint="#efe6d6"); steel(d, 1014, 1132, 1)
    parapet(d, 438, 512, -1); white_stones(d, 531, 553, -1); white_stones(d, 572, 604, -1); steel(d, 772, 790, -1); logs(d, 832, 853, -1); parapet(d, 1158, 1238, -1); parapet(d, 1248, 1250, -1); logs(d, 1277.5, 1310, -1)
    # ------------------------------------------------ the inner side: what was cut out of the hill for it
    for a, b, side in ((622, 752, -1), (800, 831, -1), (854, 868, -1), (893, 1017, -1), (1031, 1078, -1), (1090, 1112, -1), (1154, 1309, 1)):
        hold(d, a, b, side); gutter(d, a, b, side)
    for s, side in ((523, 1), (558, 1), (1002, 1), (1186, -1)):
        culvert(d, s, side)
    vault_(d); lost_boards(d); view_point(d); stops(d)
    # ------------------------------------------------ what it says beside it
    for s, side, turn, name in ((470, 1, math.pi, "road_sign_bend"), (735, -1, math.pi, "road_sign_bend"), (1112, 1, math.pi, "road_sign_bend"), (1172, -1, 0.0, "road_sign_bend"), (812, 1, 0.0, "road_sign_bend"), (548, -1, 0.0, "road_sign_bend"), (32, 1, math.pi, "road_sign_wave"), (330, -1, 0.0, "road_sign_wave")):
        o = 5.0; q = ROAD.off(s, side * o); w.put(name, (q[0], q[1] - 0.05, q[2]), ROAD.yaw(s) + turn + hand.g(0.06))
    for s, side, t in ((250, 1, "¼"), (500, -1, "½"), (750, 1, "¾"), (1000, -1, "1")):
        q = ROAD.off(s, side * 4.95); c = Site(d, (q[0], q[1], q[2]), ROAD.yaw(s) - side * math.pi / 2 + hand.g(0.05)); c.put("km_stone", (0, -0.03, 0)); e = edge(s, side, 4.05); w.spot(f"kmsten-{int(s)}", "sign", (e[0], ground(float(e[0]), float(e[2])), e[2]), ROAD.yaw(s) + side * -math.pi / 2, {250: "A quarter. The hill has not started yet", 500: "Half. It has now", 750: "Three quarters. People have been known to sit down here", 1000: "One kilometre. The rest is view"}[s]); c.add(words(t, 0.2, 0.01, 2, 0.004).at(0, 0.42, 0.125), "metal", TAR, small=True)
    for s in np.arange(70, 1300, 47.0):   # posts with glass in them where there is nothing else
        side = 1 if int(s / 47) % 2 else -1
        if not any(a < s < b for a, b in ((428, 1320), (248, 264))):
            q = ROAD.off(s, side * 4.7); w.put("reflector_post", (q[0], q[1] - 0.04, q[2]), ROAD.yaw(s))
    # a lantern where the road turns, and where somebody waits
    for s, side, o in ((22, -1, 5.0), (128, -1, 5.4), (244, 1, 5.4), (396, -1, 5.0), (498, 1, 5.1), (641, 1, 5.2), (895, 1, 5.3), (1145, 1, 5.4), (1236, -1, 5.3)):
        q = ROAD.off(s, side * o); w.put("lamp_post", q, ROAD.yaw(s) + side); w.lamp(q + [0, 3.2, 0], power=1.7)
    # one walks at its edge, on the side with the view
    at = np.arange(2.0, ROAD.long - 2, 8.5); pts = [edge(s, 1 if 420 < s < 1135 else -1, 2.7) for s in at]; pts = [(p[0], ground(float(p[0]), float(p[2])), p[2]) for p in pts]; d.walk([(-46.0, ground(-46.0, -92.0), -92.0)] + pts + [(-43.0, YARD, -372.5)])
    d.walk([(16.55, ground(16.55, -313.35), -313.35), tuple(edge(1038.6, 1, 2.6))]); s = ROAD.near(22.5, -328.8); d.walk([(22.5, ground(22.5, -328.8), -328.8), tuple(edge(s, -1, 2.0)), tuple(edge(s, 1, 2.6))]); s = ROAD.near(20.2, -348.6); d.walk([(20.2, ground(20.2, -348.6), -348.6), tuple(edge(s, -1, 2.6))]); d.walk([(109.5, ground(109.5, -339.0), -339.0), tuple(edge(ROAD.near(109.5, -339.0), 1, 1.0))])
    d.named("serpentinen", "Serpentinen", -262, -300, 26, "Thirteen hundred metres to say what the crow says in three hundred.")


def arch(c, w, top, rise, spring, thick, layer="stone_wall", tint="#efe9dc", ring="flag", n=14, k=0.0, wide=0.0):
    """A wall with a round hole in it, in the place c: the wall is `wide` more than the hole on each side, looks to +z, its middle at z = 0. k: how steep its top is."""
    a = np.linspace(0, math.pi, n + 1); x = np.concatenate([[-w / 2 - wide], -np.cos(a) * w / 2, [w / 2 + wide]]); y = np.concatenate([[spring], spring + np.sin(a) * rise, [spring]]); T = top + x * k; z = thick / 2
    for s_ in (1, -1):
        P = np.stack([np.stack([x, y, 0 * x + z * s_], 1), np.stack([x, T, 0 * x + z * s_], 1)], 1); g = sheet(P, (1, 1, 1)); g.n = np.broadcast_to([0, 0, float(s_)], g.p.shape).copy(); g.wind_up(); c.add(g, layer, tint)
    P = np.stack([np.stack([x, y, 0 * x + z], 1), np.stack([x, y, 0 * x - z], 1)], 1)[1:-1]; g = sheet(P, (1, 1, 1)); m = np.array([0, spring, 0]); g.n = np.where(((m - g.p) * g.n).sum(1, keepdims=True) < 0, -g.n, g.n); g.wind_up(); c.add(g, layer, tint, along=(0, 0, 1))
    m = 15; b = (np.arange(m) + 0.5) * math.pi / m; q = np.stack([-np.cos(b) * (w / 2 + 0.17), spring + np.sin(b) * (rise + 0.17), 0 * b], 1); l = math.pi * (w / 2 + rise) / 2 / m * 0.98; hand = c.hand
    M = np.array([RZ(math.pi / 2 - v) for v in b]); s_ = np.array([l * 1.06, 0.4, thick + 0.12]); big = np.where(np.arange(m) == m // 2, 1.25, 1.0)[:, None] * [0, 1, 0] + [1, 0, 1]; c.add(cubes(q - s_ / 2 * big, q + s_ / 2 * big, 0.03, np.array([hand.tone(lin(tint), 0.08) for _ in b]), 0.02, hand, turn=M), ring)
    e = np.linspace(0, len(x) - 1, 9).round().astype(int)
    for i, j in zip(e[:-1], e[1:]):
        c.hard(hexa([(x[i], y[i], -z), (x[j], y[j], -z), (x[j], y[j], z), (x[i], y[i], z)], [(x[i], T[i], -z), (x[j], T[j], -z), (x[j], T[j], z), (x[i], T[i], z)]), "stone")


def vault_(d):
    """The lay-by over the gully, on four arches. Somebody lives in one of them, now and then."""
    a, b = 587.5, 616.5; o, out = 4.05, 5.45; w = Site(d); hand = Hand(77); s = np.linspace(a, b, 5); O = [edge(t, 1, o + out) for t in s]; fine = np.linspace(a, b, 13); w_ = strip([edge(t, 1, o, 0.02) for t in fine], [edge(t, 1, o + out + 0.3, 0.02) for t in fine]); w.add(w_, "flag", "#efe9dc"); w.hard(w_, "stone"); low_ = w_.copy(); low_.p[:, 1] -= 0.42; low_.n = -low_.n; low_.wind_up(); w.add(low_, "concrete", "#b9b2a4"); w.hard(low_, "stone")
    for p, q in zip(fine[:-1], fine[1:]):
        c, g, k = slant(d, edge(p, 1, o, 0.02), edge(q, 1, o, 0.02), -0.16, 0.16, -0.75, 0.0, 0.03, (2,)); c.add(g, "flag", "#efe9dc", longest=2.4)
    for i, (p, q) in enumerate(zip(O[:-1], O[1:])):   # the arches
        m = (p + q) / 2; l = math.hypot(q[0] - p[0], q[2] - p[2]); face = heading(p, q) - math.pi / 2; c = Site(d, m, face); k = -(q[1] - p[1]) / l; k = k if (c.M @ np.array([1.0, 0, 0])) @ (q - p) < 0 else -k; span = l - 1.1; arch(c, span, 0.0, span * 0.40, -0.75 - span * 0.40, 0.8, k=k, wide=0.55)
    for i, p in enumerate(O):   # and the feet
        t = s[i]; face = ROAD.yaw(t) - math.pi / 2; c = Site(d, p, face); g = min(c.gy(x, z) for x in (-0.6, 0.6) for z in (-0.8, 0.8)); top = -0.75 - 5.9 * 0.40 + 0.35
        c.box(-0.62, 0.62, g - 0.7, top - 0.02, -0.62, 0.62, "stone_wall", "#e8e1d2", 0.05); c.box(-0.72, 0.72, top - 0.04, top + 0.12, -0.72, 0.72, "flag", "#efe8da", 0.03); c.box(-0.8, 0.8, g - 0.8, g + 0.35, -0.8, 0.8, "rock", "#efe8dc", 0.07)
        if i in (0, 4):   # the ends: a wall back to the hill
            q = edge(t, 1, o); h, g_, k = slant(d, p, q, -0.3, 0.3, -5.6, 0.0, 0.03, (2,)); h.add(g_, "stone_wall", "#e8e1d2"); h.hard(k, "stone")
    g0, g1 = 607.72, 608.62; at_ = lambda q: [edge(t, 1, o + out + 0.05, 0.02) for t in q]; mid_ = np.linspace(a, b, 9)[1:-1]   # a gap for the ladder that comes up out of the third arch
    parapet(d, 0, 0, 1, pts=[edge(a, 1, o + out - 0.05, 0.02)] + at_([t for t in mid_ if t < g0 - 0.5] + [g0]), h=0.86, foot=0.4); parapet(d, 3, 0, 1, pts=at_([g1] + [t for t in mid_ if t > g1 + 0.5]) + [edge(b, 1, o + out - 0.05, 0.02)], h=0.86, foot=0.4)
    for t in (590.5, 613.5):   # two benches that look down the gully
        p = edge(t, 1, o + out - 1.0, 0.02); f = heading(p, edge(t, 1, 14)); w.put("bench_stone", p, f); w.spot(f"kulverten-bank-{int(t)}", "sit", p + [0, 0.45, 0], f)
    # the third arch has a floor, and on it what somebody needs for a week
    # the hill behind is as steep as a roof and cannot be dug: the room lies before it, under the arch and out in front, on a wall of its own
    p = (O[2] + O[3]) / 2; c = Site(d, p, ROAD.yaw(605.6) - math.pi / 2); y = -3.2; f = 2.45; h_ = Hand(79)
    c.box(-3.74, 3.74, y - 4.4, y - 0.1, -1.1, f, "stone_wall", "#e8e1d2", 0.05); c.add(cube(-3.76, 3.76, y - 0.1, y, -1.1, f + 0.1, 0.03), "flag", "#e4dccb"); c.block(-3.76, 3.76, y - 0.3, y, -1.1, f + 0.1, "stone"); c.box(-3.74, 3.74, y - 0.3, -0.43, -1.25, -0.72, "plaster", "#f3ead6", 0.02); c.add(cube(-3.74, 3.74, y, y + 0.62, -0.73, -0.70, 0.008), "painted", "#4f9a90", small=True)
    for q in (-1, 1):   # stones that stand out of the front, for whoever would rather climb
        [c.add(cube(q * 2.6 + e - 0.2, q * 2.6 + e + 0.2, y - 0.55 - 0.42 * i, y - 0.42 - 0.42 * i, f - 0.05, f + 0.16, 0.02), "flag", h_.tone(lin("#e4dccb"), 0.07), small=True) for i, e in enumerate((0.0, 0.32, -0.02, 0.3, 0.02, 0.31))]
    c.put("hammock", (-0.5, y + 1.5, 0.12), 0.04); [c.add(pole((-0.5 + x, y + 1.5, 0.12), (3.72 * np.sign(x), y + 1.72, 0.1), 0.012, (1, 1, 1), sides=4, segs=1), "rope", None, small=True) for x in (-1.6, 1.6)]; c.put("rug_round", (1.5, y, -0.05)); c.put("bench_wood", (0.35, y, 1.72), -math.pi / 2 + 0.25); c.put("crate", (-2.6, y, -0.45), 0.1, 1, "#e8b54a"); c.put("books", (-2.6, y + 0.32, -0.45), 0.5); c.put("crate", (-3.15, y, -0.42), -0.1, 1, "#cfe0da"); c.put("radio", (-3.15, y + 0.32, -0.42), 0.35); c.put("lantern_hang", (-1.0, y + 2.1, -0.60)); c.lamp((-1.0, y + 1.8, -0.2), power=0.75)
    c.add([cube(x - 0.45, x + 0.45, y + 1.35, y + 1.39, -0.72, -0.46, 0.006) for x in (0.6, 1.62)], "planks", "#c9a878", along=(1, 0, 0), small=True); c.put("cups", (0.45, y + 1.39, -0.6), 0.3, 0.9); c.put("pot_herbs", (0.85, y + 1.39, -0.6), 0.1, 0.8); c.put("bottles", (1.6, y + 1.39, -0.6), 0.2); c.put("fire_ring", (-1.6, y, 1.7), 0.2, 0.8); c.lamp((-1.6, y + 0.3, 1.7), "#ff9b48", power=0.7); c.put("washing_line_c", (-0.1, y + 2.15, f - 0.35), 0.0, 1.0); [c.add(pole((x, y, f - 0.3), (x * 1.02, y + 2.3, f - 0.3), 0.035, (1, 1, 1), sides=6, segs=2, wob=0.01), "timber", OLDWOOD, along=(0, 1, 0), small=True) for x in (-3.4, 3.3)]; c.put("cat_bowl", (1.0, y, -0.5)); c.put("pot_geranium", (-3.45, y, 1.2), 0.1); c.put("pot_fern", (3.4, y, 1.7), 0.1, 0.9); c.put("broom", (2.15, y, -0.70)); d.cut("creeper", c.w((-3.0, y + 2.1, f - 2.02)), c.yaw, scale=0.9, bow=0.04)
    tufts(d, [c.w((x, 0, f + 0.05)) for x in (3.8, 0, -3.8)], seed=7, skip=0.1, size=(0.7, 1.25), names=("fern", "grass_a", "fern", "big_leaf", "grass_b")); tufts(d, [c.w((-3.78, 0, z)) for z in (f, 0.2)], seed=8, skip=0.2, size=(0.6, 1.1)); tufts(d, [c.w((3.78, 0, z)) for z in (0.2, f)], seed=9, skip=0.2, size=(0.6, 1.1))
    c.spot("kulverten-koj", "hammock", (-0.5, y + 0.78, 0.12), 0.0, "Rent: one good story a week. In advance"); c.spot("kulverten-radio", "radio", (-3.0, y, 0.25), math.pi + 0.3); c.spot("kulverten-eld", "sit", (0.35, y + 0.45, 1.72), -math.pi / 2 + 0.25); c.spot("kulverten-kant", "stand", (1.9, y, 2.05), 0.1); ladder(c, 3.05, y, 0.42, 0.64, math.pi, over=0.75, tint="#c9b79b", layer="timber", lean=0.0, r=0.035); d.named("kulverten", "Kulverten", p[0], p[2], 13, "Built for a gully that has not said a word since.")


def lost_boards(d):
    """At the hairpin: a small house for the boards that did not come back."""
    I, O = jut(d, 752.0, 769.0, -1, 3.3); hand = Hand(81); w = Site(d); s = 760.5; q = edge(s, -1, 6.35, 0.02); face = ROAD.yaw(s) + math.pi / 2; face = heading(q, edge(s, -1, 0)); c = Site(d, q, face)
    # stone, a roof of two flags, a niche with a light in it
    c.box(-0.75, 0.75, -0.3, 0.5, -0.42, 0.42, "stone_wall", "#f0e9dc", 0.04); c.box(-0.82, 0.82, 0.48, 0.56, -0.5, 0.52, "flag", "#efe8da", 0.02)
    c.box(-0.66, -0.42, 0.55, 1.5, -0.38, 0.36, "plaster_worn", LIME, 0.03); c.box(0.42, 0.66, 0.55, 1.5, -0.38, 0.36, "plaster_worn", LIME, 0.03); c.box(-0.5, 0.5, 0.55, 1.5, -0.38, -0.2, "plaster", BLUE, 0.02)
    for q_ in (-1, 1):
        g = cube(-0.03, 0.98, -0.045, 0.045, -0.5, 0.52, 0.02).xf(RZ(-0.62 * q_) if q_ > 0 else RZ(0.62) @ np.diag([-1.0, 1, 1]), (0, 2.03, 0)); g.wind_up() if q_ < 0 else None; c.add(g, "flag", "#e6dccb")
    c.hard(hexa([(-0.8, 1.48, -0.5), (0.8, 1.48, -0.5), (0.8, 1.48, 0.52), (-0.8, 1.48, 0.52)], [(-0.05, 2.08, -0.5), (0.05, 2.08, -0.5), (0.05, 2.08, 0.52), (-0.05, 2.08, 0.52)]), "stone"); g = prism([(-0.62, 0), (0.62, 0), (0, 0.52)], -0.36, 0.33); g.xf(RX(-math.pi / 2), (0, 1.5, 0)); c.add(g, "plaster_worn", LIME)
    c.put("lantern_stand", (0.0, 0.56, -0.02)); c.lamp((0, 0.95, 0.25), power=0.8); c.put("cups", (0.3, 0.56, 0.34), 0.5, 0.8); c.put("bottles", (-0.3, 0.56, 0.3), 1.2, 0.8); c.add(words("KOM TILLBAKA NÄR DU VILL", 0.105, 0.008).at(0, 0.32, 0.425), "metal", TAR, small=True); d.cut("bougain_c", c.w((-0.7, 1.5, 0.3)), c.yaw, scale=0.62, bow=0.12); d.cut("flowers_b", c.w((0.95, 0.0, 0.3)), c.yaw + 0.3, pin="foot", scale=0.9)
    # the boards: noses, tails, one whole one that somebody found the week after
    cols = ("#e8b54a", "#d9684c", "#f1ede4", "#7fa8bf", "#d98fa0", "#7fb09c", "#f1ede4"); xs = (-3.5, -2.75, -2.05, -1.35, 1.4, 2.1, 2.9)
    for i, (x, col) in enumerate(zip(xs, cols)):
        l = (1.15, 0.8, 1.45, 0.95, 1.2, 1.9, 0.85)[i]; g = board_stone(hand, l, 0.5); r = Site(d, c.w((x, -0.12, -0.05 + 0.18 * abs(x) * 0.35)), face + hand.g(0.15)); g.xf(RX(-0.10 + hand.g(0.05)) @ RZ(hand.g(0.08))); r.add(g, "painted", col, gloss=0.25)
        r.add(cube(-0.012, 0.012, 0.1, l * 0.93, 0.028, 0.038, 0.002).xf(RX(-0.1)), "timber", "#b98d5e", small=True)
    w.spot("bradorna", "sign", c.w((0, 0, 1.05)), wrap(face + math.pi), "For the boards that went out and did not come back: one 6'2\", two 5'10\", and Bosse's door")
    for i, k in enumerate((754.6, 766.4)):
        p = edge(k, -1, 5.9, 0.02); w.put("bench_stone", p, heading(p, edge(k, -1, 9.0))); w.spot(f"bradorna-bank-{i}", "sit", p + [0, 0.45, 0], heading(p, edge(k, -1, 9.0)))
    p = edge(753.0, -1, 5.2, 0.02); w.put("lamp_post", p, 0.4); w.lamp(p + [0, 3.2, 0], power=1.5); d.named("bradorna", "Brädorna", c.o[0], c.o[2], 11, "They are not forgotten. They are only not found.")


def view_point(d):
    """Halfway up: a bench, and everything one has walked past."""
    I, O = jut(d, 864.0, 881.0, 1, 3.4); w = Site(d)
    for i, (s, yaw_) in enumerate(((869.0, 0.0), (876.0, 0.0))):
        p = edge(s, 1, 6.1, 0.02); y = heading(p, edge(s, 1, 9.0)); w.put("bench", p, y, 1, ("#e6d3ac", "#bcd3cb")[i]); w.spot(f"serpentinen-bank-{i}", "sit", p + [0, 0.45, 0], y)
    p = edge(872.5, 1, 6.6, 0.02); y = heading(p, (-60, -60)); w.put("telescope", p, y); w.spot("serpentinen-utsikt", "photo", edge(872.5, 1, 5.6, 0.02), y, "The town, from where it looks tidy"); p = edge(865.2, 1, 6.6, 0.02); w.put("lamp_post", p, 0.4); w.lamp(p + [0, 3.2, 0], power=1.8); w.put("bin", edge(880.0, 1, 6.7, 0.02), 0.3); w.put("pot_agave", edge(866.6, 1, 6.7, 0.02), 1.0)
    d.walk([tuple(edge(866.0, 1, 2.7)), tuple(edge(872.5, 1, 5.2)), tuple(edge(879.0, 1, 2.7))])


def stops(d):
    """What the road goes past while it is still flat: the bus, the fruit, and a cart that went faster than whoever had it."""
    w = Site(d); hand = Hand(91)
    # the bus stop: nobody has seen the bus, everybody has an opinion
    s = 256.0; q = ROAD.off(s, 6.3); y = max(ROAD.off(s + k, 5.6)[1] for k in (-2, 0, 2)) + 0.05; f = heading(q, edge(s, 1, 0)); c = Site(d, (q[0], y, q[2]), f); c.box(-2.3, 2.5, -0.9, 0.06, -1.1, 2.2, "flag", "#ece5d7", 0.04); c.put("bus_shelter", (0, 0.06, 0.0), 0, 1, "#bcd6c6"); c.put("bus_stop", (1.95, 0.06, 0.95)); c.put("bin", (-1.9, 0.06, 0.6)); d.cut("poster_radio", c.w((-0.55, 1.45, -0.53)), f, scale=0.9); d.cut("poster_dans", c.w((0.35, 1.5, -0.53)), f, scale=0.8, turn=0.06)
    c.put("moped", (-3.7, c.gy(-3.7, 1.25), 1.25), -math.pi / 2 + 0.2, 1, "#d9684c")   # for whoever has waited long enough
    c.spot("hallplatsen", "sit", (0.5, 0.51, -0.25), 0.0); c.spot("hallplatsen-tid", "sign", (1.9, 0.06, 1.7), math.pi, "Bus: when it comes. Sundays: when it feels like it"); c.spot("hallplatsen-2", "sit", (-0.5, 0.51, -0.25), 0.0); c.lamp((0, 2.2, 0.1), power=0.8)
    # fruit, a jar for the money
    s = 137.0; q = ROAD.off(s, -6.3); y = max(ROAD.off(s + k, -5.4)[1] for k in (-2, 0, 2)); f = heading(q, edge(s, -1, 0)); c = Site(d, (q[0], y, q[2]), f); c.put("market_stall", (0, 0, 0)); c.put("crate_oranges", (-0.75, 0.86, 0.1), 0.05); c.put("crate_lemons", (-0.05, 0.86, 0.12), -0.06); c.put("basket_fruit", (0.62, 0.86, 0.05), 0.4); c.put("crate_greens", (-1.7, 0, 0.2), 0.3); c.put("crate", (-1.75, 0.32, 0.18), 0.1, 1, "#e8c98a"); c.put("sacks", (1.95, 0, -0.2), 0.3); b_ = 0.0; c.box(-2.2, 2.45, -1.15, b_, -2.8, 0.95, "planks", "#c9a878", 0.02, along=(1, 0, 0)); c.put("stool", (0.9, b_, -1.3), 0.2); c.put("parasol_open_sea", (0.75, b_, -2.2), 0.4); c.put("chair_wicker", (-0.1, b_, -1.9), 0.1); c.put("cool_box", (-0.95, b_, -1.5), 0.4, 1, "#4f8f88")
    c.add(lathe([(0, 0), (0.07, 0), (0.08, 0.02), (0.08, 0.15), (0.055, 0.18), (0.055, 0.2), (0, 0.2)], 12, (1, 1, 1)).at(1.02, 0.87, 0.35), "metal", "#cfe0da", gloss=0.8, small=True); c.add(cube(0.86, 1.18, 0.98, 1.2, 0.56, 0.575, 0.004), "painted", "#f3ead2", small=True); c.add(words("TA 1\nGE 1", 0.075, 0.004).at(1.02, 1.09, 0.578), "metal", TAR, small=True)
    c.spot("frukten", "sign", (1.0, 0, 1.2), math.pi, "Take one, give one. The jar counts"); c.spot("frukten-stol", "sit", (-0.1, b_ + 0.42, -1.9), 0.1); c.spot("frukten-kund", "stand", (-0.5, 0, 1.3), math.pi)
    # in the ditch: a handcart, and what it had on it, grown over since
    q = ROAD.off(452.0, 6.1); c = Site(d, (q[0], q[1] - 0.10, q[2]), ROAD.yaw(452) + 2.4); c.put("handcart", (0, 0, 0)); c.put("crate", (1.1, c.gy(1.1, 0.6) - 0.03, 0.6), 0.7, 1, "#d8b98a"); c.put("barrel_half", (-1.2, c.gy(-1.2, 0.9), 0.9), 0.4)
    for i in range(11):
        a = hand.u(0, TAU); r = hand.u(0.3, 1.3); x, z = math.sin(a) * r, math.cos(a) * r; d.cut(("fern", "grass_b", "flowers_a", "leaves_a", "grass_a")[i % 5], c.w((x, c.gy(x, z) - 0.05, z)), a + c.yaw, scale=hand.u(0.7, 1.2), pin="foot", tint=hand.tone(lin("#cfe0a8"), 0.1), cells=(3, 3))
    # the way to the lighthouse leaves the road here
    q = ROAD.off(392.5, -5.2); w.put("signpost", (q[0], q[1], q[2]), -math.pi / 2 + 0.1); w.spot("fyren-skylt", "sign", (q[0] + 1.0, ROAD.off(392.5, -4.2)[1], q[2]), -math.pi / 2, "Fyren, 225 m. Långdans, until dark")


def fields(d):
    """Below the road: three fields, what holds the hill up between them, and the one who watches."""
    w = Site(d); hand = Hand(101)
    top = [(-322.0, -170.5), (-306.0, -163.0), (-290.0, -155.5), (-272.0, -146.5), (-256.0, -138.5), (-240.0, -130.5), (-224.0, -122.5), (-208.0, -114.5)]; low = [(-318.0, -112.0), (-300.0, -105.0), (-280.0, -101.0), (-258.0, -99.0), (-236.0, -97.5), (-214.0, -96.5), (-203.0, -98.0)]
    k = dict(h=0.85, thick=0.46, real=0.16, piece=3.2, capw=(0.5, 0.95), tint="#eee8da")
    drystone(w, top[:3] + [(-283.0, -152.0)], seed=1, **k); drystone(w, [(-279.4, -150.2)] + top[3:6] + [(-234.0, -127.5)], seed=2, **k); drystone(w, [(-230.6, -125.8), (-224.0, -122.5), (-208.0, -114.5)], seed=3, **k)
    k["caps"] = False; k["real"] = 0.3
    drystone(w, low[:4], seed=4, **k); drystone(w, low[3:], seed=5, **k)
    for i, l in enumerate(([(-322.0, -170.5), (-324.0, -150.0), (-321.0, -130.0), (-318.0, -112.0)], [(-272.0, -146.5), (-270.0, -130.0), (-266.0, -115.0), (-264.0, -103.0)], [(-240.0, -130.5), (-237.5, -118.0), (-236.82, -108.7)], [(-236.68, -106.9), (-236.0, -97.5)], [(-208.0, -114.5), (-205.0, -106.0), (-203.0, -98.0)])):
        drystone(w, l, seed=6 + i, **k)
    # gates: one for the cows, one that only the cows know about
    for x, z, yaw_ in ((-281.2, -151.1, 0.46), (-232.3, -126.7, 0.46)):
        y = ground(x, z); w.put("gate_field", (x, y - 0.05, z), yaw_ + math.pi)
    # what grows: rows across the hill, thick and thin
    def rows(x0, x1, z0, z1, step, along, names, lean=0.42, seed=0, tint="#d6e2b0"):
        h = Hand(seed)
        for z in np.arange(z0, z1, step):
            for x in np.arange(x0, x1, along):
                px, pz = x + h.g(0.12), z + (x - x0) * lean + h.g(0.10); d.cut(names[int(h.u(0, len(names)))], (px, ground(px, pz) - 0.05, pz), h.u(0, TAU), scale=h.u(0.75, 1.15), pin="foot", cells=(2, 2), tint=h.tone(lin(tint), 0.1))
    rows(-316.0, -276.0, -146.0 - 14, -128.0 - 14, 2.6, 1.15, ("leaves_a", "leaves_b", "fern"), seed=3); rows(-262.0, -243.0, -128.0, -112.0, 2.2, 0.95, ("grass_b", "grass_a", "grass_b"), seed=4, tint="#e6dd9c")
    for i in range(9):
        x = -231.0 + (i % 3) * 7.2; z = -115.5 + (i // 3) * 5.0; w.put("tomato_bed", (x, ground(x, z) - 0.03, z), 0.04 * (i % 3 - 1))
    for x, z, y_ in ((-297.0, -137.0, 0.3), (-252.0, -116.5, -0.4)):
        w.put("scarecrow", (x, ground(x, z) - 0.05, z), y_, 1.0)
    x, z = -300.0, -118.0; w.put("water_tank_low", (x, ground(x, z), z), 0.3); w.put("bucket", (x + 1.0, ground(x + 1, z), z + 0.3)); x, z = -247.0, -104.5; w.put("sacks", (x, ground(x, z), z), 0.6); w.put("watering_can", (x + 1.2, ground(x + 1.2, z), z), 0.2); w.put("tool_box", (x - 0.9, ground(x - 0.9, z + 0.3), z + 0.3), 0.8)
    w.spot("akern", "work", (-249.0, ground(-249.0, -119.0), -119.0), 0.4); w.spot("akern-2", "work", (-226.5, ground(-226.5, -113.0), -113.0), 1.2); w.spot("akern-mur", "sit", (-262.0, ground(-262.0, -141.4) + 0.93, -141.4), 0.46); w.spot("akern-grind", "lean", (-232.12, ground(-232.12, -127.12), -127.12), 0.46, None)
    d.walk([tuple(edge(ROAD.near(-233.5, -130.0), -1, 2.7)), (-232.0, ground(-232.0, -124.5), -124.5), (-232.5, ground(-232.5, -112.0), -112.0), (-234.0, ground(-234.0, -107.8), -107.8), (-239.6, ground(-239.6, -107.8), -107.8), (-250.0, ground(-250.0, -108.0), -108.0), (-258.0, ground(-258.0, -120.0), -120.0)])
# ----------------------------------------------------------------------
# the top, and the way there
# ----------------------------------------------------------------------
def trail(pts, step=2.0, room=34.0, most=0.82, turn=0.0, dear=6.0):
    """The way a goat would take from point to point (x, z): not the shortest, the least steep. Gives its points, about `step` apart."""
    import heapq
    out = []
    for a, b in zip(pts[:-1], pts[1:]):
        a, b = np.asarray(a, float), np.asarray(b, float); lo, hi = np.minimum(a, b) - room, np.maximum(a, b) + room; n = np.ceil((hi - lo) / step).astype(int) + 1; X, Z = np.meshgrid(lo[0] + np.arange(n[0]) * step, lo[1] + np.arange(n[1]) * step, indexing="ij"); H = ground(X.ravel(), Z.ravel()).reshape(X.shape); gx, gz = np.gradient(H, step)
        i0, i1 = (tuple(np.round((q - lo) / step).astype(int)) for q in (a, b)); D = np.full(X.shape, 1e18); back = {}; D[i0] = 0; heap = [(0.0, i0)]; ways = [(i, j) for i in (-2, -1, 0, 1, 2) for j in (-2, -1, 0, 1, 2) if (i, j) != (0, 0) and not (abs(i) != 1 and abs(j) != 1 and (i % 2 == 0 and j % 2 == 0))]
        while heap:
            c, p = heapq.heappop(heap)
            if p == i1:
                break
            if c > D[p]:
                continue
            for i, j in ways:
                q = (p[0] + i, p[1] + j)
                if not (0 <= q[0] < n[0] and 0 <= q[1] < n[1]):
                    continue
                l = step * math.hypot(i, j); k = abs(H[q] - H[p]) / l; side = abs(gx[q] * -j + gz[q] * i) / math.hypot(i, j); e = c + l * (1 + dear * k * k + (60 * (k - most) if k > most else 0) + 1.6 * max(0, side - 0.5))
                if e < D[q]:
                    D[q] = e; back[q] = p; heapq.heappush(heap, (e, q))
        way = [i1]
        while way[-1] != i0:
            way.append(back[way[-1]])
        w = [(float(X[q]), float(Z[q])) for q in way[::-1]]; w[0], w[-1] = tuple(a), tuple(b); out += w if not out else w[1:]
    return out


def even(pts, step):
    """The same way in steps of one length, its corners rounded."""
    from scipy.ndimage import gaussian_filter1d
    P = np.asarray(pts, float); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); n = max(2, int(L[-1] / 0.5)); s = np.linspace(0, L[-1], n + 1); Q = np.stack([gaussian_filter1d(np.interp(s, L, P[:, i]), 3.2, mode="nearest") for i in (0, 1)], 1); Q[0], Q[-1] = P[0], P[-1]; m = max(1, round(L[-1] / step)); return np.stack([np.interp(np.linspace(0, L[-1], m + 1), s, Q[:, i]) for i in (0, 1)], 1)


def mountain_path(d, pts, wide=1.15, seed=0, steps=0.44, chains=0.72, cairns=26.0, tint="#e9e4d8"):
    """Trodden earth where it is gentle (the ground draws it, along the walk), stone steps where it is not, a chain where it is worse, a cairn now and then."""
    q = even(pts, 1.0); y = ground(q[:, 0], q[:, 1]); from_ = np.convolve(np.pad(np.abs(np.diff(y, append=y[-1])), 3, mode="edge"), np.ones(7) / 7, "valid"); steep = from_ > steps; hold_ = np.maximum.reduce([ground(q[:, 0] + T_ * o, q[:, 1] + U_ * o) for T_, U_ in [np.gradient(q, axis=0)[:, ::-1].T * [[1], [-1]]] for o in (-wide / 2, 0, wide / 2)]); up_ = hold_.copy()
    for a_ in (1, -1):   # where the stairs have to begin before the hill does, so that no step is higher than a step
        for i in (range(1, len(q)) if a_ > 0 else range(len(q) - 2, -1, -1)):
            up_[i] = max(up_[i], up_[i - a_] - 0.95 * float(np.linalg.norm(q[i] - q[i - a_])))
    across = np.abs(np.subtract(*[ground(q[:, 0] + T[:, 1] * o, q[:, 1] - T[:, 0] * o) for T in [unit(np.gradient(q, axis=0))] for o in (wide / 2, -wide / 2)])) / wide
    steep = steep | (up_ - hold_ > 0.12) | (across > 0.5);   # and where the hill falls away to one side it has to be a shelf
    steep = steep | np.roll(steep, 1) | np.roll(steep, -1); w = Site(d); hand = Hand(seed + 7); i = 0; n = len(q); walk = []; T = unit(np.gradient(q, axis=0))
    while i < n - 1:
        j = i
        while j < n - 1 and (steep[j] == steep[i] or (steep[i] and steep[min(n - 1, j + 1):min(n, j + 4)].any()) or (not steep[i] and not steep[j:min(n, j + 4)].all())):
            j += 1
        if steep[i] and j - i >= 3:
            mid = slope_path(d, q[i:j + 1], wide, seed + i, tint=tint, rise=0.30, long=1.3, thick=0.4); walk += mid[::3] + [mid[-1]]
            if from_[i:j].max() > chains and j - i > 6:
                m = np.array(mid); t = unit(np.gradient(m[:, [0, 2]], axis=0)); s_ = 1 if seed % 2 else -1; chain(w, np.stack([m[:, 0] - t[:, 1] * s_ * (wide / 2 + 0.05), m[:, 1], m[:, 2] + t[:, 0] * s_ * (wide / 2 + 0.05)], 1), every=2.8, seed=i)
        else:
            walk += [(float(q[k, 0]), float(y[k]), float(q[k, 1])) for k in range(i, j, 5)]
        i = max(j, i + 1)
    walk.append((float(q[-1, 0]), float(y[-1]), float(q[-1, 1])))
    for k in range(int(cairns * 0.6), n - 4, int(cairns)):
        s_ = 1 if (k // int(cairns)) % 2 else -1; p = q[k] + np.array([-T[k, 1], T[k, 0]]) * s_ * (wide / 2 + 0.75); w.put("cairn", (p[0], ground(*p) - 0.05, p[1]), hand.u(0, TAU), hand.u(0.75, 1.05))
    d.walk(walk); return walk


def top(d):
    w = Site(d); hand = Hand(111); g_ = lambda x, z: ground(float(x), float(z))
    way = mountain_path(d, trail([(-70.7, -379.4), (-70.9, -384.2), (-80.0, -404.0), (-100.0, -447.0), (-129.0, -480.0), (-101.0, -545.0), (-100.0, -572.0), (-118.0, -606.0), (-147.0, -603.0)]), seed=3)
    # half way: the last bench before one wonders why
    k = min(way, key=lambda q: abs(q[2] + 487) + abs(q[0] + 130) * 0.3); x, z = k[0] + 2.2, k[2] - 1.0; w.put("bench_stone", (x, g_(x, z), z), -0.4); w.spot("toppen-halvvags", "sit", (x, g_(x, z) + 0.45, z), -0.4); w.put("trail_sign", (-71.5, g_(-71.5, -377.6), -377.6), math.pi / 2 - 0.2); w.put("cairn", (-69.9, g_(-69.9, -376.4), -376.4), 0.3, 0.9)
    # ------------------------------------------------ the hut: stone, a roof that is held down, one of everything
    hx, hz = -152.0, -598.0; base = max(g_(hx + a, hz + b) for a in (-2.6, 0, 2.6) for b in (-2.2, 0, 2.2)) + 0.12; h = Site(d, (hx, base, hz), 0.22); W, D, H = 2.5, 2.0, 2.15
    h.box(-W - 0.35, W + 0.35, -1.6, 0.0, -D - 0.35, D + 1.5, "flag", "#e2dccf", 0.05)
    door = (2.9, 3.85, 0.0, 1.95); win = (0.7, 1.7, 0.95, 1.65)
    opening_wall(h, (-W, D), (W, D), -0.2, H, 0.5, [door, win], "stone_wall", "#e9e3d6", "plaster", "#ece4d2", 0.04); opening_wall(h, (W, D), (W, -D), -0.2, H, 0.5, [], "stone_wall", "#e9e3d6", "plaster", "#ece4d2", 0.04); opening_wall(h, (W, -D), (-W, -D), -0.2, H, 0.5, [(1.9, 3.1, 0.95, 1.65)], "stone_wall", "#e9e3d6", "plaster", "#ece4d2", 0.04); opening_wall(h, (-W, -D), (-W, D), -0.2, H, 0.5, [], "stone_wall", "#e9e3d6", "plaster", "#ece4d2", 0.04)
    glazing(h, -W + 0.7, -W + 1.7, 0.95, 1.65, D, 2, glow=0.8); glazing(h, W - 3.1, W - 1.9, 0.95, 1.65, -D, 2, glow=0.6); h.add(beam((-0.02 - 0.7 + 0.9, 2.02, D), (1.35 + 0.35, 2.02, D), 0.62, 0.16, (1, 1, 1), ch=0.02), "timber", DARKWOOD, along=(1, 0, 0))
    # stones that stand out of its walls, and big ones at its corners
    for sx in (-1, 1):
        for sz in (-1, 1):
            y = -0.15; i = 0
            while y < H - 0.12:
                t = hand.u(0.22, 0.34); a, b = (0.62, 0.4) if i % 2 else (0.4, 0.62); h.add(cube(sx * (W + 0.29) - (a if sx > 0 else 0), sx * (W + 0.29) + (0 if sx > 0 else a), y, min(H, y + t - 0.015), sz * (D + 0.29) - (b if sz > 0 else 0), sz * (D + 0.29) + (0 if sz > 0 else b), 0.035), "stone_wall", hand.tone(lin("#efe8da"), 0.08)); y += t; i += 1
    # gables and roof: turf on boards, stones along its edge so that it stays
    for z_, s_ in ((D, 1), (-D, -1)):
        g = prism([(-W - 0.25, 0), (W + 0.25, 0), (0, 1.15)], -0.25, 0.25); g.xf(RX(-math.pi / 2), (0, H, z_)); h.add(g, "stone_wall", "#e4ddcf"); h.hard(hexa([(-W - 0.25, H, z_ - 0.25), (W + 0.25, H, z_ - 0.25), (W + 0.25, H, z_ + 0.25), (-W - 0.25, H, z_ + 0.25)], [(-0.02, H + 1.15, z_ - 0.25), (0.02, H + 1.15, z_ - 0.25), (0.02, H + 1.15, z_ + 0.25), (-0.02, H + 1.15, z_ + 0.25)]), "stone")
    ex = W + 0.62; ey = H - (0.62 - 0.25) * 1.15 / (W + 0.25); ry = H + 1.15
    for s_ in (-1, 1):
        q = [(s_ * ex, ey + 0.06, D + 0.5), (0, ry + 0.06, D + 0.5), (0, ry + 0.06, -D - 0.5), (s_ * ex, ey + 0.06, -D - 0.5)]; lo = np.array(q); hi = lo + [0, 0.24, 0]; m = hexa(lo, hi); h.hard(m, "earth")
        n = 5; gr = np.array([[lo[0] + (lo[1] - lo[0]) * a + (lo[3] - lo[0]) * b + [0, 0.24 + 0.05 * math.sin(a * 5 + b * 7) + hand.g(0.02), 0] for b in np.linspace(0, 1, 7)] for a in np.linspace(0, 1, n)]); f = sheet(gr, (1, 1, 1)); f.n = np.where(f.n[:, 1:2] < 0, -f.n, f.n); f.wind_up(); h.add(f, "grass", GRASS); u = quad(*lo); u.n = np.broadcast_to([s_ * 0.38, -0.92, 0.0], u.p.shape).copy(); u.wind_up(); h.add(u, "planks", "#e8cda2", along=lo[1] - lo[0])
        for z_ in (D + 0.5, -D - 0.5):
            h.add(beam((s_ * ex, ey + 0.2, z_), (0, ry + 0.2, z_), 0.06, 0.32, (1, 1, 1), ch=0.012), "timber", OLDWOOD, along=(-s_, 0.42, 0))
        h.add(beam((s_ * ex, ey + 0.2, D + 0.52), (s_ * ex, ey + 0.2, -D - 0.52), 0.06, 0.26, (1, 1, 1), ch=0.012), "timber", OLDWOOD, along=(0, 0, 1)); h.add([boulder(hand, (s_ * (ex - 0.28), ey + 0.36, z_), hand.u(0.13, 0.2), 0.3) for z_ in np.linspace(-D - 0.1, D + 0.1, 6)], "rock", "#efe9dd", small=True)
        for i in range(9):
            a, b = hand.u(0.1, 0.9), hand.u(0.05, 0.95); p_ = lo[0] + (lo[1] - lo[0]) * a + (lo[3] - lo[0]) * b + [0, 0.24, 0]; d.cut(("grass_a", "grass_b", "flowers_a")[i % 3], h.w(p_), hand.u(0, TAU), scale=hand.u(0.45, 0.75), pin="foot", cells=(2, 2), tint=hand.tone(lin("#dbe6b4"), 0.1))
    h.box(-W + 0.2, W - 0.2, -0.02, 0.01, -D + 0.2, D - 0.2, "floor", "#e6d8c2", 0.004, solid=False)
    h.put("bed", (-W + 0.85, 0, -D + 1.4), 0.0); h.put("stove", (W - 0.75, 0, -D + 0.62), 0.0, 0.9); h.put("table_cafe", (1.35, 0, 0.35), 0.3, 1.05); h.put("books", (1.3, 0.78, 0.35), 2.7); h.put("chair_wood", (1.9, 0, 0.35), -1.5, 1, "#7fb09c"); h.put("lamp_hang", (0.9, H + 0.5, 0.2), 0, 0.8, "#d9684c"); h.lamp((0.9, H - 0.25, 0.2), power=1.2); h.put("shelf_goods_b", (W - 0.39, 0.0, 1.22), -math.pi / 2, 0.72); h.put("stool", (0.35, 0, -D + 0.6), 0.2); h.put("pot_herbs", (0.35, 0.46, -D + 0.6), 0.1); h.put("door_leaf", (door[0] - W, 0, D + 0.2), -2.3, 0.92, "#d9684c"); h.put("rug", (0.2, 0.0, 0.5), 1.45, 0.8); h.put("bottles", (1.6, 0.78, 0.2), 0.3); h.put("chimney_c", (W - 0.75, H + 0.75, -D + 0.5), 0, 1); h.put("guitar", (-0.5, 0, -D + 0.55), 0.3, 0.9)
    h.spot("gastboken", "sign", (0.75, 0, 0.75), 2.6, "The guest book. 1974: \"Fog.\" 1975: \"Fog.\" 1976: \"I can see my house.\""); h.spot("toppen-brits", "lie", (-W + 0.85, 0.5, -D + 1.4), 0.0); h.put("bench_wood", (-1.2, 0, D + 0.72), 0.0, 1, "#d8c4a0"); h.spot("toppen-bank", "sit", (-1.2, 0.45, D + 0.72), 0.0); h.put("lantern_hang", (0.35, 1.98, D + 0.45)); h.lamp((0.35, 1.6, D + 0.5), power=0.9); h.put("barrel", (-W - 0.9, h.gy(-W - 0.9, 0.4), 0.4), 0.3); h.put("bucket", (-W - 0.8, h.gy(-W - 0.8, 1.2), 1.2), 0.3); lo = []
    for i in range(3):   # wood for the winter, which is a Tuesday
        for j in range(9 - i):
            lo.append((W + 0.62, 0.1 + 0.19 * i, -1.3 + 0.21 * j + 0.1 * i))
    tufts(d, [h.w((x, 0, z)) for x, z in ((-W - 0.35, D + 1.5), (-W - 0.35, -D - 0.35), (W + 0.35, -D - 0.35), (W + 0.35, D + 1.5), (-W - 0.35, D + 1.5))], seed=3, skip=0.25, every=0.55)
    # somebody sleeps up here, for the sunrise, for the third week
    tx, tz = -164.0, -591.0; c = Site(d, (tx, g_(tx, tz), tz), 0.75); c.put("tent", (0, 0.02, 0)); c.put("fire_ring", (0.3, c.gy(0.3, 2.9), 2.9), 0.4, 0.9); c.lamp((0.3, c.gy(0.3, 2.9) + 0.35, 2.9), "#ff9b48", 0.35, 1.2); c.put("crate", (1.55, c.gy(1.55, 0.9), 0.9), 0.3, 1, "#e8b54a"); c.put("lantern_stand", (1.55, c.gy(1.55, 0.9) + 0.32, 0.9), 0.2); c.put("guitar", (1.75, c.gy(1.75, 0.45), 0.35), -0.4, 0.9); c.put("cool_box", (-1.6, c.gy(-1.6, 1.0), 1.0), 0.5, 1, "#4f8f88")
    for i, (x, z, f) in enumerate(((-1.0, 3.5, 2.0), (1.5, 3.7, -2.1))):   # a log each
        y = c.gy(x, z); a_ = f + math.pi / 2; e = np.array([math.sin(a_), 0, math.cos(a_)]) * 0.62; o = np.array([x, y + 0.20, z]); c.add(pole(o - e, o + e, 0.2, (1, 1, 1), sides=10, segs=2, wob=0.02, seed=i), "bark", "#e0d2bd", along=e); c.hard(pole(o - e, o + e, 0.2, (1, 1, 1), sides=6, segs=1), "wood"); c.spot(f"toppen-eld-{i}", "sit", (x, y + 0.40, z), f)
    h.box(W + 0.4, W + 0.95, -0.9, 0.0, -1.5, 0.7, "flag", "#e2dccf", 0.04); h.add([pole((x - 0.26, y, z), (x + 0.26, y, z), 0.092 * hand.u(0.85, 1.05), (1, 1, 1), sides=7, segs=1) for x, y, z in lo], "bark", "#e0d2bd", along=(1, 0, 0), small=True); h.block(W + 0.36, W + 0.92, 0, 0.6, -1.4, 0.65, "wood")
    d.named("toppen", "Toppen", -156, -590, 34, "Two hundred and fifty metres. The sea is that way. And that way. And that way.")
    # ------------------------------------------------ the harp: nobody plays it, it is never quite silent
    x, z = -175.5, -578.0; y = g_(x, z); c = Site(d, (x, y, z), 0.35)
    for s_ in (-1, 1):
        c.add(pole((s_ * 1.5, -0.5, 0), (s_ * 1.28, 4.6 + 0.3 * s_, 0), 0.13, (1, 1, 1), sides=10, segs=4, wob=0.02, seed=3 + s_, taper=(1.2, 0.8)), "timber", "#d8c4a0", along=(0, 1, 0)); c.block(s_ * 1.4 - 0.12, s_ * 1.4 + 0.12, -0.5, 4.5, -0.12, 0.12, "wood"); c.add([boulder(hand, (s_ * 1.5 + 0.42 * math.sin(a), c.gy(s_ * 1.5, 0) - 0.05, 0.42 * math.cos(a)), 0.3, 0.3) for a in (0.4, 1.9, 3.4, 4.9)], "rock", "#efe9dd", small=True)
    c.add(beam((-1.75, 4.25, 0), (1.8, 4.86, 0), 0.2, 0.24, (1, 1, 1), ch=0.03), "timber", "#caa877", along=(1, 0, 0)); c.add(sweep([(-1.45, 0.75, 0), (-0.7, 0.62, 0), (0, 0.6, 0), (0.7, 0.62, 0), (1.45, 0.75, 0)], box_profile(0.34, 0.3, 0.05), (1, 1, 1)), "timber", "#b98d5e", along=(1, 0, 0)); c.block(-1.4, 1.4, 0.4, 0.85, -0.17, 0.17, "wood")
    for i in range(11):
        u = -1.1 + i * 0.22; c.add(pole((u, 0.76, 0), (u * 1.0, 4.3 + 0.17 * (u + 1.5), 0), 0.008 + 0.0012 * (11 - i), (1, 1, 1), sides=4, segs=1, cap=(False, False)), "metal", "#c9b26a", small=False)
    c.add([ball(0.05, (1, 1, 1), sides=7, rings=4, at=(-1.1 + i * 0.22, 0.79, 0.16)) for i in range(11)], "timber", "#6d4c33", small=True); c.spot("vindharpan", "sign", (0.0, c.gy(0, 1.6), 1.6), math.pi, "The wind harp. It knows eleven notes and is in no hurry"); c.put("lantern_stand", (1.0, c.gy(1.0, 1.0), 1.0)); c.lamp((1.0, c.gy(1, 1) + 0.4, 1.0), power=0.5); d.walk([(-150.0, g_(-150, -593), -593.0), (-157.5, g_(-157.5, -589.5), -589.5), (-165.0, g_(-165, -584), -584.0), tuple(c.w((0.6, c.gy(0.6, 2.2), 2.2)))]); d.walk([(-147.0, g_(-147, -603), -603.0), (-146.4, g_(-146.4, -597), -597.0), (-147.4, g_(-147.4, -593.5), -593.5), (-150.0, g_(-150, -593), -593.0)])
    # ------------------------------------------------ the ramp: somebody had an idea in 1979 and got as far as the boards
    x0 = -160.5; z0, z1 = -574.5, -560.5; y0 = max(g_(x0 + a, z0) for a in (-2, 0, 2)) + 0.12; r = Site(d, (x0, y0, 0)); P = lambda t: y0 * 0 + 0.0 + 0.3 * t + 0.55 * t ** 3; zz = np.linspace(z0, z1, 57)
    for i, z in enumerate(zz[:-1]):
        a, b = P(i / 56), P((i + 1) / 56); e = 2.0 + hand.g(0.05); r.add(beam((-e, a - 0.03 + hand.g(0.003), z + 0.12), (e, a - 0.03, z + 0.12), 0.235, 0.055, (1, 1, 1), ch=0.01, up=(0, 1, -(b - a) / 0.25)), "planks", hand.tone(lin("#d6c6aa"), 0.09), along=(1, 0, 0))
    t_ = np.linspace(0, 1, 8); L_ = np.array([(-2.05, P(t), z0 + (z1 - z0) * t) for t in t_]); f = strip(L_ + [4.1, 0, 0], L_); r.hard(f, "wood"); f2 = f.copy(); f2.p[:, 1] -= 0.3; f2.n = -f2.n; f2.wind_up(); r.hard(f2, "wood")
    for x in (-1.75, 0.0, 1.75):
        r.add(sweep(np.array([(x, P(t) - 0.17, z0 + (z1 - z0) * t) for t in np.linspace(0.02, 0.99, 7)]), box_profile(0.14, 0.24, 0.02), (1, 1, 1), up=(0, 1, 0), carry=False), "timber", DARKWOOD, along=(0, 0, 1))
    for t in (0.28, 0.5, 0.74, 0.97):   # trestles, down to rock
        z = z0 + (z1 - z0) * t; r.add(beam((-2.1, P(t) - 0.36, z), (2.1, P(t) - 0.36, z), 0.16, 0.18, (1, 1, 1), ch=0.02), "timber", DARKWOOD, along=(1, 0, 0)); feet = []
        for x in (-1.75, 1.75):
            fx = x * (1.0 + 0.22 * t); y = r.gy(fx, z); feet.append((fx, y, z)); r.add(beam((x, P(t) - 0.4, z), (fx, y - 0.5, z), 0.2, 0.2, (1, 1, 1), ch=0.025), "timber", DARKWOOD, along=(0, 1, 0)); r.hard(beam((x, P(t) - 0.4, z), (fx, y - 0.5, z), 0.2, 0.2, (1, 1, 1), ch=0.01), "wood"); r.add(boulder(hand, (fx, y, z), 0.5, 0.45), "concrete", "#d6cfc0")
        if P(t) - feet[0][1] > 2.2:
            r.add([beam((-1.75, P(t) - 0.6, z + 0.09), (feet[1][0], feet[1][1] + 0.3, z + 0.09), 0.05, 0.14, (1, 1, 1), ch=0.01), beam((1.75, P(t) - 0.6, z - 0.09), (feet[0][0], feet[0][1] + 0.3, z - 0.09), 0.05, 0.14, (1, 1, 1), ch=0.01)], "timber", OLDWOOD, along=(1, 0.4, 0))
    r.add(cube(-2.05, 2.05, P(1) - 0.09, P(1) + 0.02, z1 - 0.10, z1 + 0.02, 0.012), "painted", "#d9684c", along=(1, 0, 0)); k = P(0.93) + 0.012; r.add(words("HÄR", 0.95, 0.006, 2, 0.02).xf(RX(-math.pi / 2)).xf(RY(math.pi)).at(0, k, z1 - 1.6), "metal", "#f1ede4", small=False)
    sock = r.sub((2.35, P(0.55), z0 + (z1 - z0) * 0.55)); sock.add(pole((0, -1.2, 0), (0, 3.4, 0), 0.035, (1, 1, 1), sides=7, segs=1), "metal", WHITE); n = 9; q = np.linspace(0, 1, n); ce = np.stack([-0.12 - q * 1.5, 3.25 - 0.35 * q ** 1.6, 0.25 * q], 1); a_ = np.arange(10) * TAU / 10; gr = np.array([[ce[i] + (0.19 - 0.09 * q[i]) * np.array([0.12 * math.cos(v), math.cos(v), math.sin(v)]) for v in a_] for i in range(n)])
    for i in range(0, n - 1, 2):
        for j, col in ((i, "#e8543c"), (i + 1, "#f4efe2")):
            if j + 1 < n:
                sock.add(sheet(gr[j:j + 2], (1, 1, 1), wrap=True), "cloth", col, both=True, small=True, sway=0.25 + 0.5 * float(q[j]))
    q = np.array([2.75, r.gy(2.75, z0 - 0.4), z0 - 0.4]); r.add(pole(q - [0, 0.4, 0], q + [0, 1.72, 0], 0.045, (1, 1, 1), sides=7, segs=2, wob=0.01), "timber", OLDWOOD, along=(0, 1, 0)); d.cut("sign_hopp", r.w(q + [0, 1.42, -0.055]), r.yaw + math.pi, turn=0.05); r.block(q[0] - 0.05, q[0] + 0.05, q[1], q[1] + 1.7, q[2] - 0.05, q[2] + 0.05, "wood", SMOOTH)
    r.put("crate_long", (-2.9, r.gy(-2.9, z0 + 1), z0 + 1.0), 1.5); r.put("bench_wood", (3.0, r.gy(3.0, z0 + 2.6), z0 + 2.6), -0.2); w.spot("rampen", "photo", r.w((0, P(0.86), z0 + (z1 - z0) * 0.86)), 0.0, "Saltvik, from the end of an idea"); w.spot("rampen-bank", "sit", r.w((3.0, r.gy(3.0, z0 + 2.6) + 0.45, z0 + 2.6)), -0.2); w.spot("rampen-skylt", "sign", r.w((-2.6, r.gy(-2.6, z0 - 0.6), z0 - 0.6)), 2.4, "Start here. Landing: to be decided"); w.put("trail_sign", r.w((-3.3, r.gy(-3.3, z0 - 0.9), z0 - 0.9)), 0.5); d.walk([(-150.0, g_(-150, -593), -593.0), (-157.0, g_(-157, -584), -584.0), tuple(r.w((0.3, 0.0, z0 + 0.6))), tuple(r.w((0.3, P(0.85), z0 + (z1 - z0) * 0.85)))])
    # ------------------------------------------------ the very top: a heap that everybody has added one to
    X, Z = np.meshgrid(np.arange(-136, -112, 1.0), np.arange(-592, -566, 1.0), indexing="ij"); G = ground(X.ravel(), Z.ravel()); i = int(np.argmax(G)); x, z, y = float(X.ravel()[i]), float(Z.ravel()[i]), float(G[i]); c = Site(d, (x, y, z), 0.3); k = 0
    for r_, h_, n_ in ((1.35, 0.0, 13), (1.1, 0.38, 11), (0.85, 0.74, 9), (0.62, 1.08, 7), (0.4, 1.4, 5), (0.18, 1.7, 3), (0.0, 1.95, 1)):
        c.add([boulder(hand, (r_ * math.sin(a), h_ - 0.05, r_ * math.cos(a)), hand.u(0.26, 0.38), 0.12, squash=(1, 0.72, 1), sides=7, rings=5) for a in np.arange(n_) * TAU / n_ + h_ * 3], "rock", hand.tone(lin("#f3ece0"), 0.08))
    c.hard(lathe([(1.55, -0.3), (1.35, 0.4), (1.05, 0.78), (0.8, 1.15), (0.5, 1.5), (0.3, 2.1), (0, 2.1)], 9, (1, 1, 1)), "stone", HOLDS); c.put("flag", (0.05, 2.0, 0.0), 1.2, 0.9); c.add(pole((0, 1.6, 0), (0.05, 3.1, 0), 0.03, (1, 1, 1), sides=6, segs=1), "timber", OLDWOOD)
    c.spot("hogsta-stenen", "photo", (2.9, c.gy(2.9, 1.9), 1.9), 0.2, "The top of the top"); near = min(way, key=lambda q: math.hypot(q[0] - x, q[2] - z)); mountain_path(d, trail([(near[0], near[2]), (x + 2.2, z + 1.0)], room=16), 1.0, 8, cairns=60)
    return w




# ----------------------------------------------------------------------
# all of it
# ----------------------------------------------------------------------
PARTS = {"mast": lambda d: (mast(d), wires(d), climb(d), mast_route(d)), "station": lambda d: station(d), "yard": lambda d: yard(d), "lookout": lambda d: lookout(d), "short": lambda d: short_cut(d), "top": lambda d: top(d)}
VIEWS = {
    "yard": ((-44.5, YARD + 1.7, -370.5), (-60, YARD + 3.5, -371), 70), "house": ((-55.0, YARD + 1.7, -372.0), (-65, YARD + 1.6, -365), 70), "south": ((-52, 118, -330), (-64, 131, -366), 55), "studio": ((-59.2, YARD + 1.9, -365.6), (-70, YARD + 1.2, -359), 80), "studio2": ((-66.2, YARD + 1.9, -364.6), (-70, YARD + 1.1, -358.5), 80),
    "mastfoot": ((-50.5, YARD + 1.7, -364.0), (-56, YARD + 7, -373), 75), "mast1": ((-48.0, YARD + 13, -362.0), (-56, YARD + 11, -373), 70), "mast2": ((-46.0, YARD + 30, -361.0), (-56, YARD + 29, -373), 70), "arm": ((-57.5, YARD + 41.8, -374.0), (-40, YARD + 38, -368), 75), "far": ((-20, 100, -290), (-56, 148, -373), 55),
    "deck": ((114.0, DECK + 1.7, -345.0), (133, DECK + 0.6, -334), 75), "deck2": ((130.0, DECK + 1.7, -331.0), (117, DECK + 1.4, -344), 75), "below": ((150, 101, -318), (128, 110, -338), 60), "names": ((131.1, DECK + 1.72, -329.9), (132.35, DECK + 0.98, -327.9), 75), "slide1": ((4.6, 128.2, -346.0), (0.6, 104.0, -318.0), 75), "slide2": ((6.0, 101.0, -314.5), (0.0, 80.0, -288.0), 75), "slideup": ((7.0, 64.5, -262.0), (1, 82, -300), 60), "trunk": ((-6.5, 31.6, -231.0), (4.3, 43.0, -224), 65), "stair": ((-7.0, 25.7, -186.0), (5.0, 28.5, -194.5), 65), "stair2": ((13.0, 44.0, -213.0), (4.0, 33.0, -196.0), 65), "over": ((9.0, 95.5, -306.5), (16.0, 97.8, -313.0), 65), "last": ((1.0, 25.8, -181.5), (5, 34, -203), 65),
    "bend": ((-389.0, 31.0, -314.0), (-382.0, 31.5, -337.0), 70), "vault": ((-289.0, 37.0, -247.5), (-301.5, 41.2, -267.0), 65), "vault2": ((-291.6, 43.5, -266.8), (-296.1, 42.8, -267.1), 80), "hatch": ((127.6, DECK + 1.7, -336.0), (131.1, DECK + 0.2, -332.6), 65), "tent": ((-157.0, 252.6, -584.5), (-163.5, 250.8, -590.0), 65), "shrine": ((-197.0, 65.0, -386.0), (-201.5, 63.4, -394.5), 65), "wallroad": ((-244.0, 55.6, -334.5), (-262, 51.5, -311), 65), "view": ((-120.5, 79.2, -316.0), (-131, 77.6, -319), 70), "bus": ((-277.0, 14.0, -152.0), (-283, 13.6, -163), 65), "fruit": ((-178.0, 8.4, -106.5), (-184, 7.4, -104), 70),
    "field": ((-262.0, 13.4, -148.0), (-250, 5.5, -110), 65), "field2": ((-225.0, 8.4, -96.0), (-262, 9.0, -128), 60), "upper": ((-8.0, 125.2, -356.0), (-30, 125.5, -369), 65), "pathup": ((-84.0, 141.0, -398.0), (-100, 158, -447), 60), "pathup2": ((-126.0, 172.0, -466.0), (-128, 190, -500), 60), "hut": ((-145.5, 254.0, -588.0), (-152.5, 253.0, -598), 65), "hutin": ((-150.6, 253.2, -596.4), (-153.5, 252.4, -600), 85), "harp": ((-170.5, 253.6, -570.5), (-175.5, 254.0, -578), 65), "ramp": ((-154.0, 252.8, -578.5), (-161, 251.6, -567), 70), "ramp2": ((-147.0, 243.0, -551.0), (-160.5, 249.0, -566), 60), "cairntop": ((-119, 266.5, -574), (-126, 265.5, -581), 65),
    "gutter": ((-246.0, 55.5, -334.7), (-239.4, 56.2, -347.9), 75), "road1": ((-336.8, 41.0, -289.4), (-303.6, 45.8, -270.3), 75), "road2": ((80.8, 116.1, -358.5), (46.3, 119.1, -360.8), 75), "road3": ((-82.4, 86.6, -307.6), (-53.5, 90.7, -326.6), 75), "road4": ((-108.0, 6.8, -93.0), (-142.9, 6.7, -93.9), 75),
    "under": ((131.0, 111.0, -331.8), (131.2, 110.2, -338), 75), "skap": ((-54.4, YARD + 2.0, -371.7), (-56.9, YARD + 1.35, -370.5), 75), "pathfoot": ((-65.6, YARD + 1.7, -376.2), (-71.0, YARD + 0.9, -381.0), 75), "steps": ((107.6, DECK + 0.2, -335.4), (114.0, DECK - 0.2, -340.5), 75),
}


def dress(d, eyes, file, reach=75.0):
    """For the pictures only: the loose things that stand near these eyes, out of props.raw."""
    if not os.path.exists(file):
        return
    b = open(file, "rb").read(); n = int.from_bytes(b[4:8], "little"); h = json.loads(b[8:8 + n]); A = {k: np.frombuffer(b, np.dtype(ty), int(np.prod(sh)), 8 + n + off).reshape(sh) for k, ty, sh, off in h["arrays"]}; ids = {q: i for i, q in enumerate(h["only"])}; made = {}
    E = np.array(eyes, float)[:, [0, 2]]
    for name, at, yaw, k, tint in d.props:
        if name not in ids or np.linalg.norm(E - [at[0], at[2]], axis=1).min() > reach:
            continue
        if name not in made:
            f = np.nonzero(A["k"] == ids[name])[0]; made[name] = []; t = A["t"][f]; key = np.stack([A["l"][t[:, 0], 0].astype(int), A["m"][f].astype(int), (A["g"][t[:, 0], 3] > 0).astype(int)], 1)
            for u in np.unique(key, axis=0):
                q, inv = np.unique(t[(key == u).all(1)], return_inverse=True); made[name].append((u, q, inv.reshape(-1, 3)))
        c, s = math.cos(yaw), math.sin(yaw); R = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
        for u, q, t in made[name]:
            d.parts.append(dict(p=(A["p"][q] * k) @ R.T + at, t=t, n=unit((A["n"][q] / 127.0) @ R.T), c=(A["c"][q, :3] / 255.0) ** 2 * (1 if tint is None else np.array(tint)), w=np.zeros(len(q)), uv=A["uv"][q].astype(float), layer=int(u[0]), gloss=0.0, glow=float(u[2]), both=False, mat=int(u[1]), small=False, cast=True, group=0))


def settle(d):
    """People go along the walks and stand at the spots: both lie on the floor that is there, not on a line drawn through a hill. Says where a walk climbs over something."""
    off = np.cumsum([0] + [len(q[0]) for q in d.hard]); R = Rays(np.concatenate([q[0] for q in d.hard]), np.concatenate([q[1] + o for q, o in zip(d.hard, off)]))

    def floor(q, up):
        q = np.asarray(q, float).reshape(-1, 3); h = R.far(q + [0, up, 0], np.tile([0.0, -1.0, 0.0], (len(q), 1))); g = ground(q[:, 0], q[:, 2]); return np.maximum(g, np.where(h < up + 2.5, q[:, 1] + up - h, g))

    for i, w in enumerate(d.walks):
        P = np.array(w, float); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P[:, [0, 2]], axis=0), axis=1))]); own = L.copy(); s = np.unique(np.concatenate([own, np.arange(0, L[-1], 0.5)]).round(3)); Q = np.stack([np.interp(s, L, P[:, k]) for k in range(3)], 1); Q[:, 1] = floor(Q, 0.9); Q[:, 1] = floor(np.stack([Q[:, 0], np.maximum(Q[:, 1], np.max([np.roll(Q[:, 1], k) for k in (-2, -1, 1, 2)], 0) * (np.minimum(np.arange(len(Q)), np.arange(len(Q))[::-1]) > 1)), Q[:, 2]], 1), 0.9)   # a second time from where the neighbours stand: the first may have begun inside a step
        up = np.abs(np.diff(Q[:, 1])); j = int(up.argmax())
        if up[j] > 0.62:
            print(f"  walk {i} goes over something {up[j]:.2f} m high at {Q[j].round(1).tolist()}", flush=True)
        keep = {0, len(s) - 1} | {int(np.abs(s - v).argmin()) for v in own}; todo = sorted(keep); todo = list(zip(todo[:-1], todo[1:]))
        while todo:   # only as many points as it takes to stay within a hand of the floor
            a, b = todo.pop()
            if b - a < 2:
                continue
            e = np.abs(Q[a:b + 1, 1] - np.interp(s[a:b + 1], [s[a], s[b]], [Q[a, 1], Q[b, 1]])); k = a + int(e.argmax())
            if e.max() > 0.12:
                keep.add(k); todo += [(a, k), (k, b)]
        d.walks[i] = [r3(Q[k]) for k in sorted(keep)]
    for s in d.spots:
        if s["k"] not in ("sit", "eat", "lie", "hammock", "radio", "bell", "board", "wear"):
            y = float(floor(s["p"], 0.6)[0])
            if abs(y - s["p"][1]) > 0.35:
                print(f"  {s['id']} stood {s['p'][1] - y:.2f} m over the floor", flush=True)
            s["p"][1] = round(y, 3)


def main(name, parts, views, build=None):
    a = [q for q in sys.argv[1:] if q.startswith("--")]; get = lambda k: next((q.split("=", 1)[1].split(",") for q in a if q.startswith(f"--{k}=")), None); d = District(name); only = get("only"); import time; t = time.time()
    for k, f in parts.items():
        if only is None or k in only:
            f(d); print(f"  {k}: {time.time() - t:.1f} s, {sum(len(q['t']) for q in d.parts)} triangles, {sum(len(q[1]) for q in d.hard)} hard", flush=True)
    if only is None:
        settle(d)
    if get("solid"):   # only what one bumps into, for the robot
        keep, d.parts = d.parts, []; d.finish(get("solid")[0]); d.parts = keep
    if "--dry" not in a:
        d.finish(out_dir())
        print(f"  finished {time.time() - t:.1f} s", flush=True)
    os.makedirs(SCRATCH, exist_ok=True)
    if get("look"):
        dress(d, [views[v.partition("@")[0]][0] for v in get("look")], os.path.join(os.environ.get("DYNING_PROPS", ""), "props.raw"))
    for v in get("look") or []:
        v, _, night = v.partition("@"); e, at, fov = views[v]; d.look(e, at, os.path.join(SCRATCH, f"{v}{'_night' if night else ''}.jpg"), (720, 450), 9, fov, night=bool(night)); print(f"  {v} {time.time() - t:.1f} s", flush=True)


if __name__ == "__main__":
    main("mountain", PARTS, VIEWS)
