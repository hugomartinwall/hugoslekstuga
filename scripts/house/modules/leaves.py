"""
The four hinged front leaves of the house: what the visitor meets first.

Closed, they are the front of a tall little house in the snow: a Falu red
workshop with a blue-green door and a lamplit window, and on top of it an ochre
storey where the sea stands behind a French door and leaks out over the balcony.
Open, their insides are two more walls of the rooms.

Everything is modelled closed. There are two frames to work in, and in both of
them x runs to the right as you look, y is the house's own height, and z is how
far something stands out from the boards:

    with outside("workshop_l"):   x is the house's x
    with inside("workshop_l"):    x is MINUS the house's x (you stand indoors)

The insides are baked with the leaves standing open, the outsides with them
shut: see the end of the file.

    ... leaves.py --preview out.png [--open | --all]
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from kit import *



# Every material on a part is one more thing for the browser to draw, and most
# of the kit's differ only in colour. So paints, woods and metals share one
# material each here, and the colour goes into the tint: 130 draws become 70.
GLOSS = ("red_gloss", "blue_gloss", "yellow_gloss", "green_gloss", "black_gloss", "leaves_teal", "skin", "stone")
FOLD_IN = {**dict.fromkeys(GLOSS, "white_gloss"), **dict.fromkeys(("iron", "brass", "tin"), "leaves_metal"),
           **dict.fromkeys(("pine_dark", "walnut"), "pine"), "falu_red": "white_wood", "earth": "cloth"}
FOLD_OUT = {**FOLD_IN, **dict.fromkeys(("pine", "pine_dark", "walnut"), "white_wood"), "falu_red": "falu_red"}
SURFACE = {   # the mean colour of the shared surfaces, so that a colour survives the move
    "wood": (0.648, 0.368, 0.158), "boards": (0.536, 0.526, 0.502), "gloss": (0.711, 0.713, 0.696), "metal": (0.605, 0.605, 0.605),
    "stone": (0.438, 0.420, 0.402), "earth": (0.099, 0.053, 0.032), "weave": (0.646, 0.646, 0.646),
}


class Bench(Module):
    """The kit's bench with four habits of our own: it folds materials (see
    above); it turns kit.tube's faces, which are wound inward (black in the
    bake, gone in the browser), unless the kit has been mended meanwhile; it
    stops tints at 1, because they leave Blender as bytes and a preview must
    not promise more; and it gives the back of a two-sided leaf corners of its
    own, a hair behind the front, because Blender keeps only one of two faces
    on the same corners and the bake cannot tell two in one place apart."""

    def mesh(self, v, f, mat, uvs=None, tint=None, **kw):
        seen = set()
        for i, q in enumerate(f):
            key = tuple(sorted(q))
            if key in seen:
                a, b, c = (Vector(v[k]) for k in q[:3])
                off = (b - a).cross(c - b).normalized() * 0.0008
                n, v, f = len(v), list(v) + [tuple(Vector(v[k]) + off) for k in q], list(f)
                f[i] = tuple(range(n, n + len(q)))
                tint = tint + [tint[k] for k in q] if isinstance(tint, list) else tint
            seen.add(key)
        k = (1.0, 1.0, 1.0)
        to = (FOLD_OUT if self._part.name.endswith("_out") else FOLD_IN).get(mat, mat)
        if to != mat:
            a, b = self.specs[mat], self.specs[to]
            k = [p * q / (r * t) for p, q, r, t in zip(srgb(a["color"]), SURFACE[a["c"]], srgb(b["color"]), SURFACE[b["c"]])]
        cap = lambda t: tuple(min(1.0, c * q) for c, q in zip(tint_of(t), k))
        super().mesh(v, f, to, uvs=uvs, tint=[cap(t) for t in tint] if isinstance(tint, list) else cap(tint), **kw)

    def tube(self, pts, r, mat, seg=8, **kw):
        put = self.mesh

        def mesh(v, f, mat, uvs=None, **k):
            mid = sum((Vector(q) for q in v[:seg]), Vector()) / seg
            a, b, c = (Vector(v[i]) for i in f[0][:3])
            if (b - a).cross(c - b).dot((a + b) / 2 - mid) < 0:
                f, uvs = [q[::-1] for q in f], [q[::-1] for q in uvs]
            put(v, f, mat, uvs=uvs, **k)

        self.mesh = mesh
        try:
            super().tube(pts, r, mat, seg, **kw)
        finally:
            del self.mesh


M = Bench("leaves")
R = M.rng

FACE = 2.385    # the outer boards; battens and trims bring it to 2.40 and more
INNER = 2.27
HINGE_Z = 2.30
OPEN = 135

LEAF = {
    # x from, x to, y from, y to, hinge x, which way it turns
    "workshop_l": (-2.74, 0.0, 0.22, 2.74, -2.76, -1),
    "workshop_r": (0.0, 2.74, 0.22, 2.74, 2.76, 1),
    "surf_l": (-3.04, 0.55, 2.78, 6.63, -3.06, -1),
    "surf_r": (0.55, 4.14, 2.78, 6.63, 4.16, 1),
}

M.material("sea_glow", color="#0c2f30", emit="#59e0d0", gain=1.6)
M.material("leaves_amber", color="#6b4018", emit="#ff9a3c", gain=0.95, wake=True)
M.material("leaves_deep", color="#0a2526", emit="#0e6468", gain=0.55)       # what swims in it, seen through water
M.material("leaves_metal", c="metal", n="metal", color="#ffffff", metal=True, rough=0.88)
M.material("leaves_teal", c="gloss", n="gloss", color="#1f6066", rough=0.9)
M.material("leaves_out", c="leaves_out", n="gloss", color="#ffffff", rough=0.6)
M.material("leaves_in", c="leaves_in", n="plaster", color="#ffffff", rough=0.9)
M.material("leaves_star", color="#5a1c0c", emit="#e0501c", gain=0.55, wake=True)
M.material("leaves_check", c="leaves_check", n="weave", color="#ffffff", tile=(0.17, 0.17))


@contextlib.contextmanager
def outside(leaf):
    x0, x1, y0, y1, hinge, turn = LEAF[leaf]
    with M.part(leaf + "_out", origin=(hinge, y0, HINGE_Z)), M.at((0, 0, FACE)):
        yield


@contextlib.contextmanager
def inside(leaf):
    x0, x1, y0, y1, hinge, turn = LEAF[leaf]
    with M.part(leaf + "_in", origin=(hinge, y0, HINGE_Z)), M.at((0, 0, INNER), (0, 180, 0)):
        yield


# ================================================================ helpers


def shade(c, k):
    return tuple(a * k for a in tint_of(c))


def mixc(a, b, t):
    a, b = tint_of(a), tint_of(b)
    return tuple(p + (q - p) * t for p, q in zip(a, b))


def noise1(x, seed=0.0):
    """Smooth noise along a line, about -1..1."""
    return math.sin(x * 2.1 + seed) * 0.5 + math.sin(x * 5.3 + seed * 1.7) * 0.3 + math.sin(x * 11.9 + seed * 3.1) * 0.2


def bar(x0, x1, y0, y1, z0, z1, mat, bevel=0.0, skip="k", **kw):
    """A block given by its sides."""
    M.box((x1 - x0, y1 - y0, z1 - z0), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), mat, bevel=bevel, skip=skip, **kw)


def run_x(profile, x0, x1, mat, tint=None, caps=True, smooth=False):
    """A moulding: a (z, y) outline, from the wall at the bottom round the
    front to the wall at the top, drawn along x."""
    n = len(profile)
    v = [(x0, y, z) for z, y in profile] + [(x1, y, z) for z, y in profile]
    f = [(i, n + i, n + i + 1, i + 1) for i in range(n - 1)]
    if caps:
        f += [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    M.mesh(v, f, mat, tint=tint, grain="x", smooth=smooth)


def run_y(profile, y0, y1, mat, tint=None, top=False, bottom=False, smooth=False):
    """The same standing up: an (x, z) outline from left to right."""
    n = len(profile)
    v = [(x, y0, z) for x, z in profile] + [(x, y1, z) for x, z in profile]
    f = [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)]
    if top:
        f.append(tuple(range(n, 2 * n)))
    if bottom:
        f.append(tuple(range(n - 1, -1, -1)))
    M.mesh(v, f, mat, tint=tint, grain="y", smooth=smooth)


def flat(poly, z, mat, tint=None, grain="y"):
    """A flat piece facing the viewer, whichever way round it was drawn."""
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))
    p = poly if area > 0 else poly[::-1]
    M.mesh([(x, y, z) for x, y in p], [tuple(range(len(p)))], mat, tint=tint, grain=grain)


def plate(poly, z0, z1, mat, tint=None, grain="y"):
    """The same with an edge: a shape sawn from a board."""
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))
    p = poly if area > 0 else poly[::-1]
    n = len(p)
    v = [(x, y, z1) for x, y in p] + [(x, y, z0) for x, y in p]
    M.mesh(v, [tuple(range(n))] + [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)], mat, tint=tint, grain=grain)


def clip(poly, a, b, c):
    """What is left of a convex shape where a*x + b*y <= c."""
    out = []
    for p, q in zip(poly, poly[1:] + poly[:1]):
        dp, dq = a * p[0] + b * p[1] - c, a * q[0] + b * q[1] - c
        if dp <= 0:
            out.append(p)
        if (dp < 0) != (dq < 0) and abs(dp - dq) > 1e-9:
            t = dp / (dp - dq)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def pieces(a0, a1, b0, b1, holes):
    """The strip a0..a1 by b0..b1 with the holes (a0, a1, b0, b1) cut out."""
    cuts = sorted({a0, a1, *[h for q in holes for h in q[:2] if a0 < h < a1]})
    out = []
    for s, e in zip(cuts, cuts[1:]):
        if e - s < 0.003:
            continue
        m, runs = (s + e) / 2, [(b0, b1)]
        for h0, h1, g0, g1 in holes:
            if h0 < m < h1:
                runs = [r for q0, q1 in runs for r in ((q0, min(q1, g0)), (max(q0, g1), q1)) if r[1] - r[0] > 0.004]
        out += [(s, e, q0, q1) for q0, q1 in runs]
    return out


def levels(a, b, marks):
    return [a] + [m for m in marks if a + 0.01 < m < b - 0.01] + [b]


def boardwall(x0, x1, y0, y1, holes, mat, tone, pitch=0.166, batten=0.042, marks=(), fine=(), proud=0.021):
    """Board and batten, standing. tone(i, x, y) gives the paint of board i at
    a place. marks: heights where the paint may change. fine: (x from, x to,
    step, marks) where it changes sideways too."""
    tu, tv = TILE["boards"]
    n = round((x1 - x0) / pitch)
    w = (x1 - x0) / n
    for i in range(n):
        ou, ov = R.random(), R.random()
        for s, e, q0, q1 in pieces(x0 + i * w, x0 + (i + 1) * w, y0, y1, holes):
            xs, ys = [s, e], levels(q0, q1, marks)
            for f0, f1, step, more in fine:
                if e > f0 and s < f1:
                    k = max(1, round((e - s) / step))
                    xs, ys = [s + (e - s) * j / k for j in range(k + 1)], levels(q0, q1, more)
            v = [(x, y, 0.0) for y in ys for x in xs]
            c = len(xs)
            f = [(j * c + k, j * c + k + 1, (j + 1) * c + k + 1, (j + 1) * c + k) for j in range(len(ys) - 1) for k in range(c - 1)]
            uv = [[(v[p][0] / tu + ou, v[p][1] / tv + ov) for p in q] for q in f]
            M.mesh(v, f, mat, uvs=uv, tint=[tone(i, p[0], p[1]) for p in v])
    b, c = batten / 2, 0.004
    for i in range(1, n):
        x = x0 + i * w
        for s, e, q0, q1 in pieces(x - 0.002, x + 0.002, y0, y1, holes):
            ys = levels(q0, q1, marks)
            prof = [(-b, 0), (-b + c, proud), (b - c, proud), (b, 0)]
            v = [(x + px, y, pz) for y in ys for px, pz in prof]
            c6 = len(prof)
            f = [(j * c6 + k, j * c6 + k + 1, (j + 1) * c6 + k + 1, (j + 1) * c6 + k) for j in range(len(ys) - 1) for k in range(c6 - 1)]
            M.mesh(v, f, mat, tint=[shade(tone(i + 50, p[0], p[1]), 0.96) for p in v])


def lapwall(x0, x1, y0, y1, holes, mat, tone, pitch=0.142, fine=(), lap=0.017):
    """Lying weatherboards, each one tucked under the next."""
    tu, tv = TILE["boards"]
    n = round((y1 - y0) / pitch)
    h = (y1 - y0) / n
    for i in range(n):
        ya, yb = y0 + i * h, y0 + (i + 1) * h
        joint = x0 + R.uniform(0.25, 0.75) * (x1 - x0)
        for q0, q1, s, e in pieces(ya, yb, x0, x1, [(h2, h3, h0, h1) for h0, h1, h2, h3 in holes]):
            zs = lambda y: 0.002 + lap * (yb - y) / h
            for a, b in ((s, min(e, joint)), (max(s, joint), e)):
                if b - a < 0.01:
                    continue
                ou, ov, k = R.random(), R.random(), R.random()
                xs = [a, b]
                for f0, f1, step, high in fine:
                    if b > f0 and a < f1 and ya < high:
                        m0, m1 = max(a, f0), min(b, f1)
                        c = max(1, round((m1 - m0) / step))
                        xs = sorted({*xs, *[m0 + (m1 - m0) * j / c for j in range(c + 1)]})
                c = len(xs)
                rows = [(q0, 0.0), (q0, zs(q0)), (q1, zs(q1))] if q0 < ya + 0.001 else [(q0, zs(q0)), (q1, zs(q1))]
                v = [(x, y, z) for y, z in rows for x in xs]
                f = [(j * c + m, j * c + m + 1, (j + 1) * c + m + 1, (j + 1) * c + m) for j in range(len(rows) - 1) for m in range(c - 1)]
                uv = [[((v[p][1] - v[p][2]) / tu + ou, v[p][0] / tv + ov) for p in q] for q in f]
                M.mesh(v, f, mat, uvs=uv, tint=[tone(i + k, p[0], p[1]) for p in v])


DEEP = [(0.0, 1.06), (0.34, 1.0), (0.64, 0.90), (0.84, 0.70), (0.97, 0.38), (1.0, 0.08), (0.96, -0.05)]
THIN = [(0.0, 1.04), (0.52, 0.96), (0.88, 0.62), (1.0, 0.14), (0.95, -0.05)]
LINE = [(0.0, 1.0), (0.66, 0.86), (1.0, 0.24), (0.95, -0.05)]


def snow(x0, x1, z0, z1, y, h, step=0.075, over=0.012, seed=None, left=True, right=True, bite=(), prof=DEEP, lie=lambda x: 0.0, heap=0.0):
    """Snow lying on a ledge: thick at the wall, rolled over the front edge,
    rounded at the ends. bite: (x, width) where a piece has slid off. prof:
    how it rolls over, fewer points for a narrow ledge. lie: how much higher
    the ledge is at x, for a gable. heap: how much thicker it lies at x = 0."""
    seed = R.random() * 50 if seed is None else seed
    r = min(max(h * 1.25, 0.03), (x1 - x0) * 0.48)
    turn = (0, 0.06, 0.24, 0.56, 1.0) if prof is DEEP else (0, 0.10, 0.42, 1.0)
    a = [x0 + r * k for k in turn] if left else [x0]
    b = [x1 - r * k for k in turn[::-1]] if right else [x1]
    m = max(1, round((b[0] - a[-1]) / (step * 1.2)))
    xs = a + [a[-1] + (b[0] - a[-1]) * i / m for i in range(1, m)] + b      # crowded where it rounds off
    nu, v = len(xs) - 1, []
    for x in xs:
        d = min((x - x0) if left else 9, (x1 - x) if right else 9)
        end = math.sqrt(max(0.0, 1 - (1 - min(1, d / r)) ** 2))
        k = (0.86 + 0.24 * noise1(x * 2.2, seed)) * (0.12 + 0.88 * end) * (1 + heap * math.exp(-((x / 0.17) ** 2)))
        for bx, bw in bite:
            k *= 1 - 0.93 * math.exp(-(((x - bx) / bw) ** 4))
        reach = (z1 + over * (0.6 + 0.7 * noise1(x * 3.1, seed + 9)) - z0) * (0.90 + 0.10 * end)
        for a, b in prof:
            v.append((x, y + lie(x) + h * b * k, z0 + reach * a))
    c = len(prof)
    f = [(i * c + j, i * c + j + 1, (i + 1) * c + j + 1, (i + 1) * c + j) for i in range(nu) for j in range(c - 1)]
    M.mesh(v, f, "snow", smooth=True)


def icicles(x0, x1, z, y, n, longest, shortest=0.03, r=0.011, seg=4):
    for i in range(n):
        x = x0 + (x1 - x0) * (i + R.uniform(0.15, 0.85)) / n
        L = shortest + (longest - shortest) * R.random() ** 1.7
        q = r * (0.55 + 0.6 * L / longest)
        M.lathe([(0, -L), (q * 0.34, -L * 0.72), (q * 0.86, -L * 0.24), (q * 1.25, 0.004)], (x, y, z + R.uniform(-0.008, 0.008)),
                "ice", seg=seg, rot=(R.uniform(-2, 2), R.uniform(0, 70), R.uniform(-2, 2)))


def run_of_ice(x, y0, y1, w, z, seed=0.0):
    """Water that froze on its way down a wall: a low bead that swells and
    thins and ends in a drop. z(y): where the wall's face is at that height."""
    n = max(4, round((y0 - y1) / 0.115))
    v = []
    for i in range(n + 1):
        t = i / n
        y = y0 + (y1 - y0) * t
        k = w * (0.62 + 0.30 * noise1(y * 5.0, seed) + 0.25 * t)
        if i == n:
            k *= 0.12
        elif i == n - 1:
            k *= 1.35
        c = x + 0.010 * noise1(y * 3.0, seed + 4)
        for a, b in ((-1, 0), (-0.55, 0.62), (0.55, 0.62), (1, 0)):
            v.append((c + a * k, y, z(y) + b * k))
    M.mesh(v, [(i * 4 + j, (i + 1) * 4 + j, (i + 1) * 4 + j + 1, i * 4 + j + 1) for i in range(n) for j in range(3)], "ice", smooth=True)


class Needles:
    """Many thin spikes in one mesh: spruce, straw, bristles."""

    def __init__(self):
        self.v, self.f, self.t = [], [], []

    def add(self, p, d, length, r, root, tip, round_=False):
        """Two faces with a ridge toward the viewer; round_ closes the back
        as well, for what is also seen through a window from the other side."""
        p, d = Vector(p), Vector(d).normalized()
        n = Vector((0, 0, 1)) - d * d.z
        if n.length < 0.3:
            n = Vector((0, 1, 0)) - d * d.y
        n.normalize()
        w, i = d.cross(n) * r, len(self.v)
        self.v += [p - w, p + n * r * 0.45, p + w, p + d * length]
        self.f += [(i, i + 1, i + 3), (i + 1, i + 2, i + 3)] + ([(i + 2, i, i + 3)] if round_ else [])
        self.t += [root, root, root, tip]

    def twig(self, p, d, length, step=0.011, needle=0.032, frost=0.25, droop=0.25, r=0.0034):
        """A spruce twig: needles raked forward round a bending stem."""
        p, d = Vector(p), Vector(d).normalized()
        n = max(4, int(length / step))
        side = d.cross(Vector((0, 1, 0.3))).normalized()
        for i in range(n):
            k = i / n
            for s in (-1, 1, 0):
                lift = d.cross(side) * (-1 if d.cross(side).y < 0 else 1)
                q = d * 0.8 + side * s * 0.75 + lift * (0.55 if s == 0 else 0.12) + Vector([R.uniform(-0.12, 0.12) for _ in range(3)])
                white = R.random() < frost * (1.4 if s == 0 else 0.7)
                g = mixc("#2f6b3c", "#1c4a30", R.random())
                self.add(p, q, needle * (1.15 - 0.55 * k) * R.uniform(0.8, 1.15), r, shade(g, 0.55), "#e9f1f4" if white else shade(g, R.uniform(1.0, 1.6)))
            p = p + d * (length / n)
            d = (d + Vector((0, -droop * length / n * 6 * 0.25, 0))).normalized()

    def make(self, mat="cloth"):
        M.mesh(self.v, self.f, mat, tint=self.t)


def enamel(w, h, at, px, dome=0.012, power=2.0, seg=36, rings=3, rot=(0, 0, 0), mat="leaves_out", size=1024.0, thick=0.006):
    """A pressed enamel plate, slightly domed. px: its picture's place in the
    atlas (left, top, width, height). power 2 is an oval, 6 a soft square."""
    v, uv = [(0, 0, thick + dome)], [(0.5, 0.5)]
    for k in range(1, rings + 2):
        q = min(k / rings, 1)
        for j in range(seg):
            a = 2 * math.pi * j / seg
            c, s = math.cos(a), math.sin(a)
            r = q * (abs(c) ** power + abs(s) ** power) ** (-1 / power)
            v.append((r * c * w / 2, r * s * h / 2, (thick + dome * (1 - q * q)) if k <= rings else 0))
            uv.append((0.5 + r * c / 2, 0.5 + r * s / 2))
    f = [(0, 1 + j, 1 + (j + 1) % seg) for j in range(seg)]
    for k in range(rings):
        a, b = 1 + k * seg, 1 + (k + 1) * seg
        f += [(a + j, b + j, b + (j + 1) % seg, a + (j + 1) % seg) for j in range(seg)]
    place = lambda q: ((px[0] + q[0] * px[2]) / size, 1 - (px[1] + (1 - q[1]) * px[3]) / size)
    with M.at(at, rot):
        M.mesh(v, f, mat, uvs=[[place(uv[i]) for i in q] for q in f], smooth=True)


def atlas(w, h, at, px, mat="leaves_out", rot=(0, 0, 0), size=1024.0):
    """A flat picture from an atlas."""
    u0, u1 = px[0] / size, (px[0] + px[2]) / size
    v1, v0 = 1 - px[1] / size, 1 - (px[1] + px[3]) / size
    with M.at(at, rot):
        M.mesh([(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [(0, 1, 2, 3)], mat,
               uvs=[((u0, v0), (u1, v0), (u1, v1), (u0, v1))])


def curtain(left, right, y0, y1, z, mat, pleats=5, per=6, nv=6, amp=0.012, tint=None, width=None, wave=0.0):
    """Hanging cloth facing the viewer. left(t) and right(t) are its edges at
    t = 0 (hem) .. 1 (rod), so it can be drawn aside and tied."""
    nu = pleats * per
    ph = R.random() * 6
    W = width or abs(right(1) - left(1)) * 1.5

    def fn(s, t):
        a, b = left(t), right(t)
        fold = math.sin(2 * math.pi * pleats * s + ph) * amp * (1.15 - 0.4 * t) + math.sin(2 * math.pi * pleats * 0.5 * s + ph * 2) * amp * 0.35
        return (a + (b - a) * s, y0 + (y1 - y0) * t + (math.sin(s * 9 + ph) * wave * (1 - t)), z + fold)

    tu, tv = TILE.get(M.specs[mat].get("c"), (1, 1))
    M.sheet(fn, nu, nv, mat, tint=tint, uv=lambda s, t: (s * W / tu, t * (y1 - y0) / tv))


def scallop(r, at, mat, ribs=9, spread=78, dome=0.035, rib=0.007, rot=(0, 0, 0), tint=None, per=4, nv=4):
    """A shell, hinge at the bottom."""
    nu = ribs * per

    def fn(s, t):
        a = math.radians(-spread + 2 * spread * s)
        c = math.cos(2 * math.pi * ribs * s)
        q = r * (0.06 + 0.94 * t) * (1 - 0.03 * (1 - c) * t) * (0.90 + 0.10 * math.cos(a))
        return (math.sin(a) * q, math.cos(a) * q, dome * math.sin(math.pi * (0.12 + 0.80 * t)) - rib * c * -t * 0.9)

    with M.at(at, rot):
        M.sheet(fn, nu, nv, mat, tint=tint)
        M.box((r * 0.5, r * 0.16, dome * 0.6), (0, 0.0, dome * 0.3), mat, bevel=0, tint=tint if not callable(tint) else None, skip="k")


def ribbon_bow(at, size, tint, tails=(0.2, 0.26)):
    """A tied ribbon: two puffed loops, a knot, two tails."""
    with M.at(at, (0, 0, 0), size):
        for sx in (-1, 1):
            def loop(s, t, sx=sx):
                q = s if sx > 0 else 1 - s
                w = 0.16 + 0.62 * math.sin(math.pi * min(1, q * 0.93)) ** 0.8
                return (sx * q * 0.95, (t - 0.5) * w * 0.85 + 0.20 * q - 0.12 * q * q, 0.10 + 0.26 * math.sin(math.pi * q) * (1 - (2 * t - 1) ** 2 * 0.6))
            M.sheet(loop, 6, 3, "cloth", tint=lambda s, t: shade(tint, 0.75 + 0.45 * math.sin(math.pi * t)))
        for sx, L in ((-1, tails[0] / 0.2), (1, tails[1] / 0.2)):
            def tail(s, t, sx=sx, L=L):
                return (sx * (0.05 + 0.42 * (1 - t) ** 0.8) + (s - 0.5) * 0.30, -L * (1 - t) + (0.14 * (1 - 2 * abs(s - 0.5)) if t == 0 else 0), 0.10 + 0.07 * math.sin(6 * t + sx))
            M.sheet(tail, 2, 4, "cloth", tint=shade(tint, 0.92))
        M.ball(0.135, (0, 0, 0.19), "cloth", seg=7, rings=4, tint=tint, squash=1.1)


def stud(r, at, mat, tint=None, seg=6, rise=0.55):
    """A nail or screw head: a low dome toward the viewer."""
    x, y, z = at
    v = [(x + r * math.cos(6.2832 * k / seg), y + r * math.sin(6.2832 * k / seg), z) for k in range(seg)] + [(x, y, z + r * rise)]
    M.mesh(v, [(k, (k + 1) % seg, seg) for k in range(seg)], mat, tint=tint, smooth=True)


@contextlib.contextmanager
def own_dice(then=0):
    """Every piece that is made moves the dice (the kit shifts its wood with
    them), so one piece more would deal everything after it anew. What is built
    in here leaves them where they lay, or `then` throws further on."""
    kept = R.getstate()
    yield
    R.setstate(kept)
    for _ in range(then):
        R.random()


def sash_bar(x0, x1, y0, y1, z0, z1, sides):
    """A bar in front of a light. Its sides (letters as in M.box) darken toward
    the back: once the leaf stands open nothing shines behind it, and seen from
    indoors they would still glow by themselves."""
    g = "x" if x1 - x0 > y1 - y0 else "y"
    flat([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z1, "white_wood", grain=g)
    ends = {"l": ((x0, y0), (x0, y1)), "r": ((x1, y1), (x1, y0)), "b": ((x1, y0), (x0, y0)), "t": ((x0, y1), (x1, y1))}
    near, far = (0.50, 0.30, 0.31), (0.12, 0.055, 0.06)
    for q in sides:
        a, b = ends[q]
        M.mesh([(*a, z0), (*a, z1), (*b, z1), (*b, z0)], [(0, 1, 2, 3)], "white_wood", tint=[far, near, near, far], grain=g)


def pane_snow(a, b, y, zb, zf, r=0.11):
    """What the wind left in the lower corners of a pane, from a to b: a hollow
    curve on each side, lying on the bar below (at y, as deep as zf) and
    leaning on the glass (zb)."""
    for x, side, k in ((a, 1, 1.12), (b, -1, 0.86)):
        q = r * k * R.uniform(0.80, 1.20)
        v = [(x, y, zf)]
        for t in range(5):
            u, h = abs(math.cos(t * 0.393)) ** 2.4, math.sin(t * 0.393) ** 2.4
            v.append((x + side * q * u * R.uniform(0.92, 1.08), y + q * 0.9 * h * R.uniform(0.92, 1.08), zf + (zb - zf) * min(1, 0.25 + h * 1.5)))
        M.mesh(v, [(0, i, i + 1) if side > 0 else (0, i + 1, i) for i in range(1, 5)], "snow", smooth=True)


def cord(pts, r, mat, tint=None):
    """A wire or a string too thin to be round: a ribbon that faces the room."""
    v = []
    for i, p in enumerate(pts):
        a, b = Vector(pts[max(i - 1, 0)]), Vector(pts[min(i + 1, len(pts) - 1)])
        d = (b - a).normalized()
        n = Vector((-d.y, d.x, 0))
        n = n.normalized() * r if n.length > 1e-4 else Vector((r, 0, 0))
        v += [tuple(Vector(p) - n), tuple(Vector(p) + n)]
    M.mesh(v, [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(len(pts) - 1)], mat, tint=tint, smooth=True)


def berry(r, at, tint=None, mat="red_gloss"):
    """A berry from the only side one sees it from."""
    stud(r, at, mat, tint, seg=7, rise=0.95)


def latch(x, y, z, side):
    """Hook and eye across the split: this is what holds the front shut. The
    hook rides on the left leaf, the eye on the right."""
    flat([(x + side * 0.052 + 0.017 * math.cos(k * 0.785), y + 0.017 * math.sin(k * 0.785)) for k in range(8)], z + 0.002, "brass", tint=0.8)
    if side > 0:
        M.tube([(x + 0.052, y - 0.012, z + 0.002), (x + 0.052, y - 0.012, z + 0.014), (x + 0.052, y + 0.012, z + 0.014), (x + 0.052, y + 0.012, z + 0.002)], 0.0032, "brass", seg=4, caps=False)
        return
    M.tube([(x - 0.052, y, z), (x - 0.052, y, z + 0.012), (x - 0.036, y + 0.001, z + 0.017), (x + 0.040, y - 0.003, z + 0.018), (x + 0.056, y - 0.003, z + 0.014), (x + 0.060, y - 0.003, z + 0.004)], 0.0046, "brass", seg=4)


def bird(at, lean, rings, paint, wing, beak, eye, size=1.0, turn=0, seg=9, away=(1.0, 1.0, 1.0)):
    """A turned and painted bird, looking left. lean: how far it tips forward.
    rings: (height along the back from tail to crown, radius, how far the body
    is pushed out toward the breast). paint(t, b): the colour at height t, on
    the breast (b = 1) or the back (b = -1). wing: (t, from, to, z, colour).
    away: how light its far side is, for red, green and blue."""
    with M.at(at, (0, turn, 0), size), M.at((0, 0, 0), (0, 0, lean)):      # y runs up the back, -x is the breast
        v, col, n = [], [], len(rings)
        for t, r, push in rings:
            for j in range(seg):
                a = 2 * math.pi * j / seg
                v.append((-push - r * math.cos(a), t, r * 0.94 * math.sin(a)))
                col.append(tuple(c * (k if math.sin(a) < -0.3 else 1.0) for c, k in zip(tint_of(paint(t, math.cos(a))), away)))
        f = [(i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j) for i in range(n - 1) for j in range(seg)]
        M.mesh(v, f + [tuple(range(seg - 1, -1, -1)), tuple((n - 1) * seg + j for j in range(seg))], "white_gloss", tint=col, smooth=True)
        M.mesh([(q, t, z) for t, a, b, z, _ in wing for q in (a, b)], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(wing) - 1)], "white_gloss", tint=[tint_of(w[4]) for w in wing for _ in (0, 1)], smooth=True)
        t, r, push = rings[-3]
        q = math.radians(90 - lean)
        M.cyl(r * 0.36, r * 1.1, (-push - math.sin(q) * r * 1.32, t + math.cos(q) * r * 1.32, 0), "white_gloss", r2=0.001, seg=6, rot=(0, 0, 90 - lean + 6), tint=beak)
        M.ball(r * 0.14, (-push - math.sin(q) * r * 0.42, t + math.cos(q) * r * 0.42 + r * 0.12, r * 0.86), "white_gloss", seg=5, rings=4, tint=eye)


def hinge(x, y, side, flap=0.075, h=0.13, z=0.031):
    """A brass butt hinge at the leaf's outer edge; side -1 is a left leaf."""
    m = x - side * (flap / 2 + 0.012)
    flat([(m - flap / 2, y - h / 2), (m + flap / 2, y - h / 2), (m + flap / 2, y + h / 2), (m - flap / 2, y + h / 2)], z + 0.002, "brass")
    M.cyl(0.011, h, (x + side * 0.004, y, z - 0.002), "brass", seg=6)
    for dy in (-0.045, 0, 0.045):
        flat([(x - side * flap * 0.62 + 0.0075 * math.cos(k), y + dy + 0.0075 * math.sin(k)) for k in (0.3, 1.557, 2.813, 4.07, 5.327)], z + 0.0026, "brass", tint=0.45)


# ---------------------------------------------------------------- paint


def tone_red(i, x, y):
    """Falu red: every board took the paint its own way; splashed and greyed
    at the foot, sheltered and deep under the eaves."""
    k = 0.80 + 0.20 * ((i * 7919) % 17) / 17
    warm = ((i * 104729) % 13) / 13
    c = (k, k * (0.86 + 0.14 * warm), k * (0.84 + 0.16 * warm))
    wet = max(0.0, 1 - (y - 0.22) / 0.55)
    return mixc(c, (0.42, 0.55, 0.62), 0.55 * wet**1.5)


def leak(x, y, top, wet):
    """How far the sea has run down here, 0..1: streaks under the balcony."""
    s = 0.0
    for cx, w, reach in wet:
        d = max(0.0, top - y)
        s = max(s, math.exp(-(((x - cx) / (w * (1 + 0.15 * math.sin(d * 9)))) ** 2)) * max(0.0, 1 - d / reach) ** 0.6)
    return min(1.0, s)


# the runs: x, half width, how far down from the balcony's underside
WET = [(1.62, 0.05, 0.62), (1.83, 0.035, 0.50), (2.02, 0.07, 0.66), (2.30, 0.045, 0.55), (2.47, 0.085, 2.75), (2.63, 0.04, 1.5), (2.86, 0.06, 0.95), (3.08, 0.045, 0.6)]


def tone_ochre(i, x, y):
    k = 0.84 + 0.16 * ((int(i * 97) * 7919) % 19) / 19
    warm = ((int(i * 89) * 104729) % 11) / 11
    return (k, k * (0.92 + 0.08 * warm), k * (0.82 + 0.18 * warm))


# ================================================================ outside: the workshop
# ---------------------------------------------------------------- left leaf: the front door

DOOR_X, DOOR_Y, DOOR_W, DOOR_H = -0.80, 0.40, 0.95, 1.90
WHITE = "white_wood"


def hinge_edge(leaf):
    """The narrow side at the hinge, seen from the side while the leaf is shut."""
    x0, x1, y0, y1, hx, turn = LEAF[leaf]
    x = x0 if turn < 0 else x1
    for z1, z0, mat, t in ((0.0, -0.033, WHITE, 0.95), (-0.033, -0.036, WHITE, 0.25), (-0.036, -0.088, WHITE, 0.88), (-0.088, -0.091, "pine", 0.25), (-0.091, INNER - FACE, "pine", "#e2bd8e")):
        q = [(x, y0, z0), (x, y0, z1), (x, y1, z1), (x, y1, z0)]
        M.mesh(q if turn < 0 else q[::-1], [(0, 1, 2, 3)], mat, tint=t)


def seam(leaf):
    """A dark lip on the left leaf, behind the gap to its mate. The gap is
    thinner than a pixel, and the lit room behind it would glitter through."""
    x1, y0, y1 = LEAF[leaf][1:4]
    with own_dice():
        flat([(x1 - 0.004, y0), (x1 + 0.004, y0), (x1 + 0.004, y1), (x1 - 0.004, y1)], -0.004, "black_gloss")


def white_edge(leaf):
    """Skirting, corner board, top moulding and hinges, the same on both."""
    x0, x1, y0, y1, hx, turn = LEAF[leaf]
    a, b = (x0, x0 + 0.145) if turn < 0 else (x1 - 0.145, x1)
    hinge_edge(leaf)
    bar(a, b, y0, y1, 0, 0.031, WHITE, bevel=0.005, tint=0.97)
    for y in (0.62, 1.48, 2.34):
        hinge(hx, y, turn)


with outside("workshop_l"):
    x0, x1, y0, y1, hx, turn = LEAF["workshop_l"]
    hole = (DOOR_X - 0.49, DOOR_X + 0.49, 0.30, DOOR_Y + DOOR_H + 0.02)
    boardwall(x0 + 0.09, x1 - 0.002, y0, y1, [hole], "falu_red", tone_red, marks=(0.42, 0.80))
    white_edge("workshop_l")
    seam("workshop_l")
    skirt = [(0, y0), (0.024, y0), (0.024, 0.335), (0.043, 0.345), (0.043, 0.358), (0.0, 0.385)]
    run_x(skirt, x0 + 0.145, DOOR_X - 0.60, WHITE, tint="#e9e4da")
    run_x(skirt, DOOR_X + 0.60, x1 - 0.002, WHITE, tint="#e9e4da")
    snow(x0 + 0.150, DOOR_X - 0.62, 0.0, 0.046, 0.350, 0.046, step=0.13, over=0.005, seed=101, prof=LINE)
    snow(DOOR_X + 0.62, x1 - 0.002, 0.0, 0.046, 0.350, 0.042, step=0.13, over=0.005, seed=103, right=False, prof=LINE)
    run_x([(0, 2.655), (0.022, 2.655), (0.022, 2.70), (0.036, 2.71), (0.036, y1), (0, y1)], x0 + 0.145, x1 - 0.002, WHITE)

    # ---- the door
    with M.at((DOOR_X, DOOR_Y, 0)):
        W, H = DOOR_W / 2, DOOR_H
        zp, zf = -0.050, -0.020   # the panels lie deep, stiles and rails stand out
        for sx in (-1, 1):   # frame, plinths, casing
            bar(sx * W - 0.02, sx * W + 0.02, 0, H, -0.075, 0.004, WHITE, skip="ktb")
            c = sx * (W + 0.07)
            run_y([(c - 0.055, 0), (c - 0.055, 0.020), (c - 0.045, 0.028), (c - 0.022, 0.028), (c - 0.018, 0.022), (c + 0.018, 0.022), (c + 0.022, 0.028), (c + 0.045, 0.028), (c + 0.055, 0.020), (c + 0.055, 0)], 0.15, H, WHITE)
            bar(c - 0.063, c + 0.063, -0.06, 0.16, 0, 0.040, WHITE, bevel=0.006)
        bar(-W, W, H - 0.005, H + 0.03, -0.075, 0.004, WHITE, skip="kt")
        bar(-W - 0.14, W + 0.14, H, H + 0.115, 0, 0.034, WHITE, bevel=0.005)
        # back of the panels, dark enough to draw every joint
        flat([(-W, 0), (W, 0), (W, H), (-W, H)], zp, "leaves_teal", tint=0.42)
        st = 0.105
        for sx in (-1, 1):
            bar(sx * (W - st / 2) - st / 2, sx * (W - st / 2) + st / 2, 0, H, zp, zf, "leaves_teal", bevel=0.005)
        for a, b in ((0, 0.19), (0.60, 0.77), (1.79, H)):
            bar(-W + st, W - st, a, b, zp, zf, "leaves_teal", bevel=0.005, grain="x")
        bar(-0.04, 0.04, 0.19, 0.60, zp, zf, "leaves_teal", bevel=0.005)
        for sx in (-1, 1):   # two raised panels below
            M.box((0.29, 0.37, 0.026), (sx * 0.205, 0.395, zp + 0.010), "leaves_teal", bevel=0.012, skip="k", tint=0.92)
            M.box((0.21, 0.29, 0.012), (sx * 0.205, 0.395, zp + 0.026), "leaves_teal", bevel=0.005, skip="k")
        # above: boards laid in diamonds round the little window
        cy, dw, dh = 1.36, 0.118, 0.150
        fx, f0, f1 = W - st, 0.77, 1.79
        step = 0.074 * math.hypot(dw, dh) / (dw * dh)
        for qx in (-1, 1):
            for qy in (-1, 1):
                k = 1.0
                while k < 9:
                    p = [(0, 0), (qx * fx, 0), (qx * fx, (f1 - cy) if qy > 0 else (f0 - cy)), (0, (f1 - cy) if qy > 0 else (f0 - cy))]
                    g = 0.05 * step
                    p = clip(p, qx / dw, qy / dh, k + step - g)
                    p = clip(p, -qx / dw, -qy / dh, -(k + g)) if p else p
                    p = clip(p, -qx, 0, -0.0025) if p else p
                    if len(p) > 2:
                        flat([(x, y + cy) for x, y in p], zp + 0.012, "leaves_teal", tint=R.uniform(0.80, 1.0))
                    k += step
        # the window: a white diamond with a bit of lace behind it, lit from inside
        ring = lambda a, b: [(0, -b), (a, 0), (0, b), (-a, 0)]
        outer, inner = ring(dw + 0.030, dh + 0.038), ring(dw - 0.012, dh - 0.015)
        zw = zf + 0.012
        v = [(x, y + cy, zw - 0.018) for x, y in outer] + [(x * 0.93, y * 0.93 + cy, zw) for x, y in outer] + [(x * 1.06, y * 1.06 + cy, zw) for x, y in inner] + [(x, y + cy, zw - 0.022) for x, y in inner]
        M.mesh(v, [(r * 4 + j, r * 4 + (j + 1) % 4, r * 4 + 4 + (j + 1) % 4, r * 4 + 4 + j) for r in range(3) for j in range(4)], WHITE)
        lace = [(0, cy - 0.030)] + [(x * k + u * (1 - k), y * k + w * (1 - k) + cy) for (x, y), (u, w) in zip(inner, inner[1:] + inner[:1]) for k in (1.0, 0.5)]
        M.mesh([(x, y, zw - 0.021) for x, y in lace], [(0, 1 + j, 1 + (j + 1) % 8) for j in range(8)], "cloth", tint=["#fff0c4"] + [t for t in ("#f0a24a", "#ffc87e", "#e08a34", "#ffc87e", "#d9812f", "#f2aa58", "#e08a34", "#f2aa58")])
        for rot in (38, -38):
            M.box((0.007, 0.20, 0.010), (0, cy, zw - 0.014), WHITE, bevel=0, rot=(0, 0, rot), skip="k")
        M.light("lamp", (0, cy, 0.16), watts=2.7, color="#ffb868", radius=0.05)
        M.anchor("door", (0, cy, zw))

        # ---- a spruce wreath round it, a red bow, berries and a little snow
        N = Needles()
        rm, rt = 0.212, 0.046
        for i in range(405):
            a = 2 * math.pi * (i / 405) + R.uniform(-0.05, 0.05)
            b = R.uniform(-1.25, 1.45)      # round the tube: 0 is toward the viewer
            out = Vector((math.cos(a), math.sin(a), 0))
            tan = Vector((-math.sin(a), math.cos(a), 0))
            nrm = out * math.sin(b) + Vector((0, 0, 1)) * math.cos(b)
            p = Vector((0, cy, zf + 0.035)) + out * rm + nrm * rt * R.uniform(0.55, 0.95)
            g = mixc("#3a7a44", "#1b4a31", R.random())
            white = R.random() < 0.10 + 0.32 * max(0, out.y) * max(0, math.sin(b) + 0.3)
            N.add(p, tan * R.uniform(0.55, 1.1) + nrm * R.uniform(0.35, 0.95) + Vector([R.uniform(-0.3, 0.3) for _ in range(3)]), R.uniform(0.038, 0.064), 0.0040,
                  shade(g, 0.5), "#eef5f7" if white else shade(g, R.uniform(1.0, 1.7)))
        N.make()
        pts = [(math.cos(a) * rm, cy + math.sin(a) * rm, zf + 0.032) for a in [2 * math.pi * k / 15 for k in range(16)]]
        cord([(x, y, z + 0.024) for x, y, z in pts], 0.034, "cloth", tint="#12301f")
        for k in range(7):       # berries, in twos and threes
            a = 0.62 + k * 0.90 + R.uniform(-0.2, 0.2)
            for j in range(3 if k % 2 else 2):
                q, b = rm + R.uniform(-0.030, 0.030), a + (j - 1) * 0.085
                berry(R.uniform(0.0125, 0.0155), (math.cos(b) * q, cy + math.sin(b) * q, zf + 0.080 + R.uniform(0, 0.008)), tint=R.uniform(0.8, 1.0))
        ribbon_bow((0.012, cy - rm - 0.012, zf + 0.055), 0.155, "#b3231b", tails=(0.24, 0.31))

        # ---- brass: letterbox with today's letter, handle, key, kick plate
        M.box((0.27, 0.078, 0.008), (0, 0.685, zf + 0.003), "brass", bevel=0.003, skip="k")
        M.box((0.225, 0.040, 0.010), (0, 0.690, zf + 0.010), "brass", bevel=0.003, rot=(-16, 0, 0), tint=0.82)
        with M.at((0.018, 0.662, zf + 0.040), (-52, 6, -5)):
            atlas(0.165, 0.103, (0, 0, 0.0016), (656, 280, 192, 120))
            M.box((0.165, 0.103, 0.003), (0, 0, 0), "white_gloss", bevel=0, skip="f", tint="#efe2c6")
        hx_ = W - 0.052
        M.box((0.046, 0.215, 0.006), (hx_, 0.93, zf + 0.002), "brass", bevel=0, skip="k")
        M.tube([(hx_, 0.965, zf), (hx_, 0.965, zf + 0.045), (hx_ - 0.018, 0.966, zf + 0.056), (hx_ - 0.075, 0.970, zf + 0.055), (hx_ - 0.118, 0.962, zf + 0.047)], [0.010, 0.009, 0.010, 0.0085, 0.0065], "brass", seg=7)
        M.box((0.010, 0.020, 0.004), (hx_, 0.885, zf + 0.006), "black_gloss", bevel=0, skip="k")
        M.tube([(hx_, 0.889, zf), (hx_, 0.889, zf + 0.030)], 0.004, "brass", seg=5)
        M.tube([(hx_ + 0.012 * math.sin(a), 0.889 - 0.012 + 0.012 * math.cos(a), zf + 0.032) for a in [k * 0.9 for k in range(8)]], 0.0026, "brass", seg=4)
        M.box((DOOR_W - 0.13, 0.105, 0.004), (0, 0.085, zf + 0.001), "brass", bevel=0, skip="k", tint=0.86)
        for sx in (-1, 1):
            for y in (0.045, 0.125):
                stud(0.0055, (sx * (W - 0.085), y, zf + 0.003), "brass", tint=0.5, seg=5)

        # ---- the step, worn hollow in the middle
        n = 12
        v, f = [], []
        for i in range(n + 1):
            x = -0.60 + 1.20 * i / n
            dip = 0.014 * math.exp(-((x / 0.24) ** 2))
            for z, y in ((0.0, -0.075), (0.080, -0.075), (0.088, -0.066), (0.088, -0.014 - dip), (0.078, -0.004 - dip), (-0.075, 0.004 - dip * 0.4)):
                v.append((x, y, z))
        f = [(i * 6 + j, (i + 1) * 6 + j, (i + 1) * 6 + j + 1, i * 6 + j + 1) for i in range(n) for j in range(5)]
        f += [tuple(range(6)), tuple(n * 6 + j for j in range(5, -1, -1))]
        M.mesh(v, f, "pine_dark", grain="x", tint=0.9)
        bar(-0.60, 0.60, -0.18, -0.075, 0, 0.026, WHITE, tint="#e4ded2")
        snow(-0.60, -0.30, 0.005, 0.075, -0.006, 0.055, seed=3, prof=THIN)
        snow(0.36, 0.60, 0.005, 0.070, -0.006, 0.040, seed=8, prof=THIN)

        # ---- a hood on two carved brackets, with its winter hat on
        top = H + 0.115
        for sx in (-1, 1):
            c = sx * (W + 0.055)
            run_x([(0, top - 0.205), (0.028, top - 0.190), (0.050, top - 0.150), (0.058, top - 0.100), (0.080, top - 0.058), (0.125, top - 0.040), (0.135, top - 0.020), (0.130, top), (0, top)], c - 0.026, c + 0.026, WHITE)
        run_x([(0, top), (0.120, top), (0.132, top + 0.014), (0.160, top + 0.022), (0.176, top + 0.042), (0.176, top + 0.058), (0, top + 0.085)], -W - 0.19, W + 0.19, WHITE)
        snow(-W - 0.185, W + 0.185, 0.0, 0.172, top + 0.062, 0.088, step=0.095, seed=21)
        icicles(-W - 0.12, W + 0.17, 0.168, top + 0.022, 7, 0.115)

    # ---- the lantern, between the door and the sign
    LX = -1.565
    with M.at((LX, 0, 0)):
        M.box((0.05, 0.24, 0.010), (0, 2.03, 0.005), "iron", bevel=0.003, skip="k")
        M.tube([(0, 2.09, 0.008), (0, 2.125, 0.05), (0, 2.13, 0.115), (0, 2.105, 0.175), (0, 2.065, 0.185)], 0.0075, "iron", seg=6, smooth_path=2)
        M.tube([(0, 1.955, 0.008), (0, 1.985, 0.055), (0, 2.045, 0.085), (0, 2.095, 0.068), (0, 2.085, 0.040), (0, 2.060, 0.048)], [0.006, 0.006, 0.006, 0.0055, 0.005, 0.004], "iron", seg=5, smooth_path=2)
        with M.at((0, 1.70, 0.185), (0, 9, 0)):
            lo, hi, ht = 0.060, 0.082, 0.215
            M.lathe([(0.0, -0.020), (0.075, -0.018), (0.092, 0.0), (0.0, 0.002)], (0, 0, 0), "iron", seg=4, rot=(0, 45, 0))
            for a in range(4):
                with M.at((0, 0, 0), (0, a * 90, 0)):
                    M.tube([(lo, 0, lo), (hi, ht, hi)], 0.0062, "iron", seg=4, caps=False)
                    M.tube([(-hi, ht, hi), (hi, ht, hi)], 0.0062, "iron", seg=4, caps=False)
                    M.tube([(-(lo + hi) / 2, ht * 0.55, (lo + hi) / 2), ((lo + hi) / 2, ht * 0.55, (lo + hi) / 2)], 0.0032, "iron", seg=4, caps=False)
                    M.mesh([(-lo, 0, lo), (lo, 0, lo), (hi, ht, hi), (-hi, ht, hi)], [(0, 1, 2, 3)], "glass")
            M.lathe([(0, ht), (0.135, ht), (0.142, ht + 0.006), (0.058, ht + 0.080), (0.046, ht + 0.084), (0.046, ht + 0.110), (0.060, ht + 0.114), (0.020, ht + 0.134), (0, ht + 0.136)], (0, 0, 0), "iron", seg=4, rot=(0, 45, 0))
            M.lathe([(0.118, ht + 0.024), (0.124, ht + 0.040), (0.090, ht + 0.072), (0.052, ht + 0.094)], (0, 0, 0), "snow", seg=9, rot=(0, 20, 0))
            M.ball(0.040, (0.004, ht + 0.134, 0), "snow", seg=7, rings=4, squash=0.55)
            M.cyl(0.019, 0.075, (0, 0.040, 0), "white_gloss", seg=8, tint="#fff1d0")
            M.lathe([(0, 0), (0.013, 0.012), (0.0145, 0.024), (0.008, 0.042), (0, 0.060)], (0, 0.082, 0), "bulb", seg=8)
        M.light("lamp", (0, 1.812, 0.185), watts=24, color="#ffbe78", radius=0.022)
        M.anchor("lantern", (0, 1.812, 0.185))
        enamel(0.158, 0.158, (0.0, 1.455, 0.021), (656, 0, 192, 192), dome=0.006, power=6, seg=28, rings=1)

    # ---- the sign
    with M.at((-2.135, 1.80, 0.022), (0, 0, -1.2)):
        enamel(0.88, 0.553, (0, 0, 0), (0, 0, 640, 402), dome=0.030, seg=42, rings=2)
        M.anchor("sign", (0, 0, 0.04))
        for sx in (-1, 1):   # the battens it is screwed to
            bar(sx * 0.25 - 0.02, sx * 0.25 + 0.02, -0.24, 0.24, -0.022, 0.0, "pine_dark", tint=0.6)
        # snow along its upper rim
        pr = []
        for i in range(13):
            a = math.radians(40 + 100 * i / 12)
            pr.append((math.cos(a) * 0.440, math.sin(a) * 0.2765 + 0.004, 0.010))
        M.tube(pr, [0.002, 0.010, 0.015, 0.019, 0.017, 0.019, 0.022, 0.019, 0.018, 0.019, 0.014, 0.009, 0.002], "snow", seg=5, caps=False)

    # ---- a sheaf of oats for the birds, and one who has found it
    with M.at((-2.17, 0.90, 0.045), (0, 0, 4)):
        S = Needles()
        for i in range(35):
            a = max(-0.52, min(0.52, R.gauss(0, 0.27)))
            f = R.uniform(-0.35, 0.8)
            straw = mixc("#e3bf6c", "#b98d3f", R.random())
            up = Vector((math.sin(a), math.cos(a), f * 0.20))
            L = R.uniform(0.34, 0.47)
            root = Vector((R.uniform(-0.030, 0.030), 0, R.uniform(0.0, 0.034)))
            S.add(root, up, L, 0.0034, shade(straw, 0.75), straw)
            S.add(root, Vector((-math.sin(a) * 0.55 + R.uniform(-0.05, 0.05), -1, f * 0.10)), R.uniform(0.18, 0.24), 0.0040, shade(straw, 0.75), shade(straw, 0.9))
            tip = root + up * L * 0.98      # the ear nods
            for k in range(5):
                S.add(tip - up * 0.022 * k, Vector((up.x * 0.4 + R.uniform(-0.8, 0.8), -0.25 + R.uniform(-0.6, 0.7), 0.4 + R.uniform(-0.3, 0.6))), R.uniform(0.026, 0.040), 0.0058, shade(straw, 0.8), "#fbe6ab")
        S.make()
        M.lathe([(0.044, -0.018), (0.050, -0.008), (0.050, 0.010), (0.044, 0.018)], (0, 0, 0.018), "cloth", seg=12, tint="#b3231b")
        ribbon_bow((0.0, -0.004, 0.066), 0.085, "#b3231b", tails=(0.18, 0.22))
        M.tube([(0.0, 0.02, 0.0), (0.0, 0.50, -0.022)], 0.003, "cloth", seg=4, tint="#8a6a3a", caps=False)
        # the bullfinch, on the peg that was put there for him
        M.tube([(0.150, 0.118, -0.045), (0.150, 0.124, 0.088)], [0.0085, 0.0075], "pine", seg=6, tint="#c9a37a")
        breast, back = "#ea5a3c", "#8d9aac"
        bird((0.158, 0.196, 0.052), 34, [(-0.128, 0.008, -0.010), (-0.060, 0.013, -0.006), (-0.044, 0.027, 0.0), (-0.018, 0.043, 0.004), (0.012, 0.048, 0.005), (0.036, 0.042, 0.004), (0.052, 0.034, 0.004), (0.066, 0.032, 0.007), (0.080, 0.028, 0.008), (0.092, 0.017, 0.006)],
             lambda t, b: "#16141a" if t > 0.058 or t < -0.055 else "#efe9de" if t < -0.030 else breast if b > -0.30 else back,
             [(0.040, 0.026, -0.006, 0.036, back), (0.014, 0.036, -0.004, 0.0465, back), (0.006, 0.037, -0.002, 0.0465, "#f2eee6"), (0.000, 0.037, 0.0, 0.0460, "#1a181e"), (-0.034, 0.030, 0.008, 0.036, "#1a181e"), (-0.082, 0.020, 0.012, 0.015, "#1a181e")],
             "#1a181c", "#fff8ea")
        for q in (-0.010, 0.012):
            M.tube([(0.150 + q, 0.160, 0.050 + q), (0.150 + q * 0.6, 0.126, 0.050 + q)], 0.0026, "black_gloss", seg=3, caps=False)
    M.light("lamp", (-2.02, 1.18, 0.55), watts=2.2, color="#ffcf9a", radius=0.10)
    latch(0.0, 1.55, 0.026, -1)


# ---------------------------------------------------------------- right leaf: the window

WIN_X, WIN_Y, WIN_W, WIN_H = 1.38, 1.65, 1.56, 1.14


def heart(r):
    p = []
    for i in range(12):
        a = 2 * math.pi * i / 12
        p.append((r * 0.0625 * 16 * math.sin(a) ** 3, r * 0.0625 * (13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a))))
    return p


def tone_red_wet(i, x, y):
    c = tone_red(i, x, y)
    w = leak(x, y, 3.05, WET)
    return mixc(c, (0.24, 0.30, 0.34), 0.80 * w)


with outside("workshop_r"):
    x0, x1, y0, y1, hx, turn = LEAF["workshop_r"]
    hole = (WIN_X - WIN_W / 2, WIN_X + WIN_W / 2, WIN_Y - WIN_H / 2 - 0.03, WIN_Y + WIN_H / 2)      # lower than the window: the battens must end under its sill
    boardwall(x0 + 0.002, x1 - 0.09, y0, y1, [hole], "falu_red", tone_red_wet, marks=(0.42, 0.80),
              fine=[(2.30, 2.62, 0.042, (0.42, 0.8, 1.4, 2.1)), (1.50, 2.30, 0.056, (0.42, 0.8, 2.36))])
    white_edge("workshop_r")
    run_x(skirt, x0 + 0.002, x1 - 0.145, WHITE, tint="#e9e4da")
    snow(x0 + 0.002, 0.150, 0.0, 0.046, 0.350, 0.042, step=0.13, over=0.005, seed=103, left=False, prof=LINE)
    snow(0.320, x1 - 0.150, 0.0, 0.046, 0.350, 0.050, step=0.13, over=0.005, seed=107, bite=[(1.02, 0.10)], prof=LINE)
    run_x([(0, 2.655), (0.022, 2.655), (0.022, 2.70), (0.036, 2.71), (0.036, y1), (0, y1)], x0 + 0.002, x1 - 0.145, WHITE)

    with M.at((WIN_X, WIN_Y, 0)):
        W, H = WIN_W / 2, WIN_H / 2
        zg = -0.045
        # the case, two mullions, three casements of two panes each
        for sx in (-1, 1):
            bar(sx * W - 0.022, sx * W + 0.022, -H, H, -0.10, 0.004, WHITE, skip="ktb")
        bar(-W, W, H - 0.022, H + 0.022, -0.10, 0.004, WHITE, skip="kt")
        bar(-W, W, -H - 0.022, -H + 0.022, -0.10, 0.004, WHITE, skip="kb")
        for x in (-W / 3, W / 3):
            bar(x - 0.026, x + 0.026, -H, H, zg, 0.0, WHITE, bevel=0.004)
        for i in (-1, 0, 1):
            c, hw = i * 2 * W / 3, W / 3 - 0.026
            for sx in (-1, 1):
                a = c + sx * (hw - 0.018)
                bar(a - 0.018, a + 0.018, -H + 0.02, H - 0.02, zg, -0.014, WHITE)
            for sy in (-1, 1):
                b = sy * (H - 0.038)
                bar(c - hw + 0.036, c + hw - 0.036, b - 0.020, b + 0.020, zg, -0.014, WHITE)
            bar(c - hw + 0.036, c + hw - 0.036, 0.085, 0.107, zg, -0.018, WHITE)
            for sy in (-1, 1):   # iron corner angles, painted over many times
                for sx in (-1, 1):
                    flat([(c + sx * (hw - 0.030), sy * (H - 0.024)), (c + sx * (hw - 0.012), sy * (H - 0.024)), (c + sx * (hw - 0.012), sy * (H - 0.085)), (c + sx * (hw - 0.022), sy * (H - 0.085)), (c + sx * (hw - 0.022), sy * (H - 0.034))], -0.0125, "tin", tint="#8d8f90")
        M.quad((WIN_W, WIN_H), (0, 0, zg + 0.006), "glass")
        with own_dice():
            for i in (-1, 0, 1):
                c, hw = i * 2 * W / 3, W / 3 - 0.062
                pane_snow(c - hw, c + hw, -H + 0.058, zg + 0.009, -0.015, r=0.125)
        # curtains, seen through the glass: checked, half drawn, with a frill
        zc = -0.070
        aside = lambda t, a, b, c: a + (b - a) * (smooth01((t - 0.30) / 0.70)) + (c - a) * max(0.0, 1 - t / 0.30) ** 1.4
        smooth01 = lambda q: max(0.0, min(1.0, q)) ** 1.3
        curtain(lambda t: -W - 0.01, lambda t: aside(t, -W + 0.20, -W + 0.50, -W + 0.30), -H, H - 0.02, zc, "leaves_check", pleats=5, per=4, nv=6, width=0.85)
        curtain(lambda t: aside(t, W - 0.17, W - 0.44, W - 0.26), lambda t: W + 0.01, -H, H - 0.02, zc, "leaves_check", pleats=5, per=4, nv=6, width=0.80)
        curtain(lambda t: -W, lambda t: W, H - 0.20, H - 0.005, zc + 0.013, "leaves_check", pleats=13, per=4, nv=1, amp=0.006, width=2.6, wave=0.006)

        # casing, a low gable with a carved heart, a sloping sill
        for sx in (-1, 1):
            c = sx * (W + 0.055)
            run_y([(c - 0.052, 0), (c - 0.052, 0.020), (c - 0.044, 0.027), (c - 0.020, 0.027), (c - 0.016, 0.021), (c + 0.016, 0.021), (c + 0.020, 0.027), (c + 0.044, 0.027), (c + 0.052, 0.020), (c + 0.052, 0)], -H, H, WHITE)
        g0, g1, gw = H + 0.085, H + 0.225, W + 0.135
        plate([(-gw, H), (gw, H), (gw, g0), (0, g1), (-gw, g0)], 0, 0.032, WHITE, grain="x")
        plate([(x * 1.0, y + H + 0.118) for x, y in heart(0.044)], 0.032, 0.040, "red_gloss")
        for sx in (-1, 1):
            for k in (0.19, 0.31, 0.43, 0.55, 0.67):
                q = (sx * k, H + 0.055 + (0.67 - k) * 0.055)
                flat([(q[0] + 0.013 * math.cos(j * 0.785), q[1] + 0.013 * math.sin(j * 0.785)) for j in range(8)], 0.0328, "black_gloss")
        ang = math.degrees(math.atan2(g1 - g0, gw))
        L = math.hypot(g1 - g0, gw) + 0.03
        for sx in (-1, 1):
            with M.at((0, g1 + 0.004, 0), (0, 0, -sx * ang)):
                a, b = (0, L) if sx > 0 else (-L, 0)
                run_x([(0, -0.012), (0.042, -0.012), (0.066, 0.006), (0.066, 0.020), (0, 0.030)], a, b, WHITE)
        # one drift over both slopes, thickest on the ridge: two that meet
        # show a scar there, in the middle of the whole front
        e = L * math.cos(math.radians(ang))
        with own_dice(then=6):
            snow(-e, e, 0.0, 0.066, g1 + 0.023, 0.068, step=0.09, seed=32, bite=[(0.61, 0.085)], heap=0.40, lie=lambda x: -(g1 - g0) / gw * math.hypot(x, 0.03))
        run_x([(0, -H - 0.052), (0.070, -H - 0.052), (0.078, -H - 0.040), (0.078, -H - 0.020), (0, -H + 0.004)], -W - 0.14, W + 0.14, WHITE)

        # ---- the flower box: spruce, rowan berries, snow, and someone looking out
        b0, b1 = -H - 0.285, -H - 0.085
        with M.at((0, 0, 0)):
            bw = W - 0.02
            run_x([(0.012, b0), (0.185, b0), (0.232, b1), (0.205, b1), (0.205, b1 - 0.03)], -bw, bw, "leaves_teal")
            flat_side = [(0.012, b0), (0.185, b0), (0.232, b1), (0.012, b1)]
            for sx in (-1, 1):
                v = [(sx * bw, y, z) for z, y in flat_side]
                M.mesh(v, [(0, 1, 2, 3) if sx < 0 else (3, 2, 1, 0)], "leaves_teal", grain="z", tint=0.9)
            for yy, zz, hh in ((b1 - 0.016, 0.226, 0.034), (b0 + 0.014, 0.186, 0.026)):   # white edging
                M.box((2 * bw + 0.02, hh, 0.014), (0, yy, zz + 0.004), WHITE, bevel=0.003, rot=(13.2, 0, 0), skip="k")
            for k in range(7):
                with M.at((-0.60 + k * 0.20, (b0 + b1) / 2 - 0.004, 0.2105), (13.2, 0, 0)):
                    flat([(x, y + 0.006) for x, y in heart(0.034)], 0.0015, "white_gloss", tint="#f6e6c8")
            for x in (-0.52, 0.52):      # wrought brackets
                M.tube([(x, b0 - 0.17, 0.006), (x, b0 - 0.10, 0.05), (x, b0 - 0.03, 0.12), (x, b0 - 0.006, 0.18)], 0.007, "iron", seg=4, caps=False)
                M.tube([(x, b0 - 0.006, 0.006), (x, b0 - 0.006, 0.19)], 0.007, "iron", seg=4)
            snow(-bw + 0.01, bw - 0.01, 0.02, 0.222, b1 - 0.030, 0.070, step=0.066, over=0.004, seed=44, prof=THIN)
            N = Needles()
            # a garland along the front edge, sagging between its nails
            sag = lambda x: b1 - 0.006 - 0.026 * abs(math.sin((x + bw) / (2 * bw) * math.pi * 4)) ** 0.8
            cord([(x, sag(x), 0.231) for x in [-bw + 0.01 + (2 * bw - 0.02) * i / 24 for i in range(25)]], 0.019, "cloth", tint="#163a26")
            for k in range(250):
                x = -bw + 0.02 + (2 * bw - 0.04) * (k + R.random()) / 250
                q = R.uniform(-1.5, 1.3)          # round it: 0 is toward us
                g = mixc("#3a7a44", "#1b4a31", R.random())
                white = R.random() < 0.10 + 0.34 * max(0, math.sin(q))
                N.add((x, sag(x) + 0.014 * math.sin(q), 0.230 + 0.012 * math.cos(q)), (R.choice((-1, 1)) * R.uniform(0.5, 1.2), math.sin(q) * 0.9 + R.uniform(-0.2, 0.2), math.cos(q) * 0.45 + 0.1), R.uniform(0.036, 0.058), 0.0050,
                      shade(g, 0.55), "#eef5f7" if white else shade(g, R.uniform(1.0, 1.7)))
            for k in range(11):      # and a few taller tips behind it
                x = -bw + 0.06 + (2 * bw - 0.12) * (k + R.uniform(0.1, 0.9)) / 11
                if -0.60 < x < -0.40:
                    continue
                N.twig((x, b1 - 0.015, R.uniform(0.07, 0.15)), (R.uniform(-0.6, 0.6), R.uniform(0.5, 1.0), R.uniform(0.1, 0.5)), R.uniform(0.15, 0.24), step=0.0185, needle=0.056, r=0.0056, frost=0.26, droop=0.8)
            N.make()
            for k in range(6):       # rowan
                x = (-0.30, -0.06, 0.13, 0.33, 0.52, 0.66)[k] + R.uniform(-0.03, 0.03)
                p = Vector((x, b1 + R.uniform(0.05, 0.11), 0.17 + R.uniform(-0.02, 0.03)))
                M.tube([(x, b1 - 0.02, 0.11), tuple(p + Vector((0, 0.02, 0)))], 0.003, "pine_dark", seg=3, caps=False, tint=0.5)
                turn, lean = R.uniform(0, 6.28), R.uniform(-0.4, 0.4)
                for j in range(8):       # packed as they grow, hanging a little to one side
                    r, a = 0.0118 * math.sqrt(j + 0.2), turn + j * 2.4
                    x_, y_ = r * math.cos(a) * 1.25, r * math.sin(a) * 0.85 - 0.012
                    berry(R.uniform(0.0098, 0.0128), tuple(p + Vector((x_ + lean * y_, y_, 0.020 - 0.55 * r + R.uniform(0, 0.005)))), tint=R.uniform(0.62, 1.0))
            # the gnome who minds the house: turned, painted, up to his waist in snow
            with M.at((-0.50, b1 - 0.030, 0.135), (0, 14, -3)):
                M.lathe([(0.052, 0), (0.054, 0.03), (0.050, 0.065), (0.040, 0.088)], (0, 0, 0), "white_gloss", seg=10, tint=["#5d6d78", "#66767f", "#6d7d86", "#6d7d86"])
                M.lathe([(0.0, 0.030), (0.022, 0.046), (0.036, 0.072), (0.039, 0.098), (0.030, 0.112)], (0, 0, 0.014), "white_gloss", seg=9, tint="#f4efe4")
                M.ball(0.0365, (0, 0.108, 0.004), "skin", seg=9, rings=6)
                M.ball(0.0100, (0, 0.105, 0.043), "skin", seg=6, rings=4, tint="#ffb79c")
                for sx in (-1, 1):
                    stud(0.0046, (sx * 0.013, 0.1145, 0.0390), "black_gloss", seg=6, rise=0.8)
                M.lathe([(0.045, 0.116), (0.046, 0.124), (0.034, 0.156), (0.020, 0.190), (0.009, 0.222), (0, 0.236)], (0, 0, 0), "red_gloss", seg=10, rot=(-5, 0, 5))
                M.lathe([(0.030, 0.168), (0.026, 0.181), (0.012, 0.222), (0, 0.246)], (0.001, 0.0, -0.002), "snow", seg=8, rot=(-5, 0, 5))

    # ---- the mouse's own front door
    with M.at((0.235, 0.262, 0.026)):
        arch = lambda w, h, n=6: [(-w, 0), (w, 0)] + [(w * math.cos(math.pi * i / n), h - w + w * math.sin(math.pi * i / n)) for i in range(n + 1)]
        plate(arch(0.074, 0.196), 0, 0.022, WHITE)
        plate(arch(0.054, 0.174), 0.022, 0.026, "leaves_teal")
        for x in (-0.018, 0.018):
            bar(x - 0.0015, x + 0.0015, 0.004, 0.150, 0.026, 0.0265, "black_gloss", skip="kltbr")
        flat([(0.017 * math.cos(a * 0.785), 0.128 + 0.017 * math.sin(a * 0.785)) for a in range(8)], 0.0275, "white_gloss", tint="#ffbe6a")
        M.ball(0.0062, (0.036, 0.078, 0.031), "brass", seg=6, rings=4)
        M.box((0.190, 0.016, 0.052), (0, -0.007, 0.026), "stone", bevel=0.004, skip="k")
        M.tube([(0.077 * math.cos(q), 0.122 + 0.079 * math.sin(q), 0.013) for q in [math.radians(24 + 132 * k / 8) for k in range(9)]], [0.003, 0.008, 0.012, 0.015, 0.016, 0.014, 0.013, 0.008, 0.003], "snow", seg=6)
        up = 0.054      # number seven and a half, hung where the snow on the skirting does not reach
        flat([(0.099, up + 0.109), (0.157, up + 0.109), (0.157, up + 0.147), (0.099, up + 0.147)], 0.004, "blue_gloss")
        for q in ([(0.104, 0.139), (0.127, 0.139), (0.127, 0.143), (0.104, 0.143)], [(0.111, 0.113), (0.116, 0.113), (0.127, 0.139), (0.122, 0.139)],
                  [(0.131, 0.129), (0.134, 0.129), (0.134, 0.143), (0.131, 0.143)], [(0.133, 0.113), (0.136, 0.113), (0.149, 0.143), (0.146, 0.143)],
                  [(0.143, 0.125), (0.152, 0.125), (0.152, 0.128), (0.143, 0.128)], [(0.143, 0.113), (0.146, 0.113), (0.152, 0.125), (0.149, 0.125)], [(0.143, 0.113), (0.152, 0.113), (0.152, 0.116), (0.143, 0.116)]):
            flat([(x, up + y) for x, y in q], 0.0046, "white_gloss")
        M.light("lamp", (0, 0.13, 0.055), watts=0.32, color="#ffb868", radius=0.012)

    # ---- what the sea upstairs has let go of, frozen on its way down
    wall = lambda y: 0.037 if y > 2.65 else 0.002
    for x, y, w, sd in ((2.402, 0.47, 0.030, 1), (2.567, 1.36, 0.022, 5), (2.236, 2.45, 0.024, 9), (2.071, 2.50, 0.017, 13), (1.740, 2.53, 0.020, 17)):
        run_of_ice(x, 2.738, y, w, wall, sd)
    icicles(2.385, 2.42, 0.014, 0.50, 2, 0.12, 0.08)

    latch(0.0, 1.55, 0.026, 1)
    M.light("lamp", (WIN_X + 0.1, 1.95, -0.75), watts=26, color="#ffc27e", radius=0.16)
    # cloth with a lamp behind it glows: light it from the glass, evenly
    M.light("lamp", (WIN_X, WIN_Y, -0.048), watts=4.2, color="#ffb870", kind="AREA", size=(WIN_W - 0.06, WIN_H - 0.06), look=(WIN_X, WIN_Y, -1))
    M.light("lamp", (WIN_X - 0.1, 1.50, 0.85), watts=11, color="#ffc998", radius=0.30)
    # what the window throws on the snow comes back up the wall
    M.light("lamp", (0.30, 0.80, 1.10), watts=9, color="#ffb878", radius=0.25)
    # and the sea shines down the wall it is leaking over
    M.light("aux", (2.36, 2.30, 0.42), watts=2.6, color="#ffffff", radius=0.12)


# ================================================================ outside: the surfing storey

BAND0, BAND1 = 2.80, 3.03
FRIEZE = 6.36


def pilaster(a, b, half=0):
    """White, fluted, on a plinth, with a cap. half: -1 / 1 when the other
    half stands on the neighbouring leaf."""
    w = b - a
    e0, e1 = (0.018 if half != 1 else 0), (0.018 if half != -1 else 0)
    y0, y1 = BAND1 + 0.035, FRIEZE - 0.02
    n = 3 if not half else 2
    prof = [(a, 0), (a, 0.036)]
    fw = w / (n * 1.55 + 0.55)
    for k in range(n):
        c = a + fw * (0.55 + 0.5) + k * fw * 1.55
        prof += [(c - fw / 2, 0.036), (c - fw / 4, 0.022), (c + fw / 4, 0.022), (c + fw / 2, 0.036)]
    prof += [(b, 0.036), (b, 0)]
    run_y(prof, y0 + 0.18, y1 - 0.15, WHITE)
    bar(a - e0, b + e1, y0, y0 + 0.15, 0, 0.052, WHITE, bevel=0.005)
    bar(a - e0 * 0.5, b + e1 * 0.5, y0 + 0.15, y0 + 0.182, 0, 0.044, WHITE, bevel=0.005)
    bar(a - e0 * 0.5, b + e1 * 0.5, y1 - 0.152, y1 - 0.125, 0, 0.044, WHITE, bevel=0.004)
    bar(a, b, y1 - 0.125, y1 - 0.05, 0, 0.038, WHITE)
    run_x([(0, y1 - 0.05), (0.042, y1 - 0.05), (0.060, y1 - 0.030), (0.074, y1 - 0.022), (0.074, y1), (0, y1 + 0.012)], a - e0 * 1.4, b + e1 * 1.4, WHITE)


def tone_band_wet(x, y):
    w = leak(x, y, 3.10, WET)
    return mixc((0.97, 0.97, 0.97), (0.30, 0.42, 0.42), 0.85 * w)


def wave_band(a, b, tone):
    """The carved band at the foot of the storey: a running wave, the oldest
    ornament there is, cut from board and planted on."""
    n = 40 if tone is tone_band_wet else 4
    ground = lambda x, y: tuple(p * q for p, q in zip(tone(x, y), (0.76, 0.81, 0.85)))      # a shade greyer, so that the waves stand out
    xs = [a + (b - a) * i / n for i in range(n + 1)]
    v = [(x, y, 0.016) for y in (BAND0, BAND1) for x in xs]
    c = len(xs)
    M.mesh(v, [(i, i + 1, c + i + 1, c + i) for i in range(c - 1)], WHITE, tint=[ground(*p[:2]) for p in v], grain="x")
    run_x([(0, LEAF["surf_l"][2]), (0.030, LEAF["surf_l"][2]), (0.030, BAND0 + 0.010), (0.016, BAND0 + 0.022)], a, b, WHITE)
    run_x([(0.016, BAND1 - 0.020), (0.030, BAND1 - 0.012), (0.030, BAND1), (0.054, BAND1 + 0.012), (0.054, BAND1 + 0.024), (0, BAND1 + 0.038)], a, b, WHITE)
    units = round((b - a) / 0.315)
    L = (b - a) / units
    base, Hh = BAND0 + 0.030, BAND1 - BAND0 - 0.056
    for u in range(units):
        o = a + u * L
        cx, cy, r0 = o + L * 0.70, base + Hh * 0.545, Hh * 0.43
        pts = []
        P = [(o - L * 0.02, base + 0.008), (o + L * 0.34, base - 0.002), (o + L * 0.36, base + Hh * 0.98), (cx, cy + r0)]
        for i in range(5):
            t = i / 5
            q = [(1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t**3]
            pts.append((sum(k * p[0] for k, p in zip(q, P)), sum(k * p[1] for k, p in zip(q, P)), 0.009 + 0.013 * t))
        for i in range(9):
            t = i / 8
            an = math.pi / 2 - t * math.radians(395)
            r = r0 * (1 - 0.74 * t**0.8)
            pts.append((cx + math.cos(an) * r, cy + math.sin(an) * r, 0.022 - 0.010 * t))
        v = []
        for i, (x, y, w) in enumerate(pts):
            q, p = pts[min(i + 1, len(pts) - 1)], pts[max(i - 1, 0)]
            d = Vector((q[0] - p[0], q[1] - p[1], 0)).normalized()
            nx, ny = -d.y * w / 2, d.x * w / 2
            v += [(x - nx, y - ny, 0.016), (x, y, 0.017 + w * 0.80), (x + nx, y + ny, 0.016)]       # a ridge: one side takes the light
        M.mesh(v, [(i * 3 + j, (i + 1) * 3 + j, (i + 1) * 3 + j + 1, i * 3 + j + 1) for i in range(len(pts) - 1) for j in range(2)], WHITE,
               tint=[tone(p[0], p[1]) for p in v], grain="x")


def frieze(a, b):
    """Carpenter's joy under the eaves: scallops, each with a drilled eye."""
    y1 = LEAF["surf_l"][3]
    run_x([(0, FRIEZE + 0.10), (0.026, FRIEZE + 0.10), (0.026, y1 - 0.075), (0.044, y1 - 0.060), (0.060, y1 - 0.040), (0.060, y1), (0, y1)], a, b, WHITE)
    n = round((b - a) / 0.150)
    w = (b - a) / n
    for i in range(n):
        c = a + (i + 0.5) * w
        arc = [(c - w * 0.47, FRIEZE + 0.105)] + [(c + math.cos(k) * w * 0.47, FRIEZE + 0.075 + math.sin(k) * w * 0.56) for k in [math.pi + math.pi * j / 6 for j in range(7)]] + [(c + w * 0.47, FRIEZE + 0.105)]
        m = len(arc)
        M.mesh([(x, y, 0.022) for x, y in arc] + [(x, y, 0.004) for x, y in arc], [tuple(range(m))] + [(j, m + j, m + j + 1, j + 1) for j in range(1, m - 2)], WHITE)
        flat([(c + 0.017 * math.cos(0.314 + k * 1.2566), FRIEZE + 0.058 + 0.017 * math.sin(0.314 + k * 1.2566)) for k in range(5)], 0.0228, "black_gloss")


def lights(a, b, lamp_every=2):
    """A string of lights that somebody has not taken down."""
    n = round((b - a) / 0.235)
    pts, y = [], FRIEZE - 0.035
    for i in range(n + 1):
        x = a + (b - a) * i / n
        pts.append((x, y + 0.006 * noise1(x * 7), 0.034))
        if i < n:
            pts.append((x + (b - a) / n / 2, y - 0.030 + 0.012 * noise1(x * 5, 2), 0.042))
    cord(pts, 0.0036, "black_gloss")
    for i, (x, y, z) in enumerate(pts[1::2]):
        with M.at((x, y, z + 0.004), (R.uniform(-14, 22), 0, R.uniform(-16, 16))):
            M.cyl(0.0085, 0.024, (0, -0.012, 0), "black_gloss", seg=4, caps=False)
            M.lathe([(0, -0.063), (0.0145, -0.044), (0.0085, -0.024)], (0, 0, 0), "bulb", seg=5)
        if i % lamp_every == lamp_every // 2:
            M.light("lamp", (x, y - 0.045, z + 0.028), watts=1.5, color="#ffbe78", radius=0.02)


def shutter(hx_, y0, h, w, side, ajar, cut):
    """A deep green shutter on its pins. side: -1 hangs left of its window.
    ajar: degrees off the wall. cut: what is sawn out of its top panel."""
    with M.at((hx_, y0, 0.034), (0, ajar if side < 0 else -ajar, 0)):
        a, b = (-w, 0) if side < 0 else (0, w)
        g, t = "green_gloss", "#c3d6ca"
        s = 0.052
        for p, q in ((a, a + s), (b - s, b)):
            bar(p, q, 0, h, 0, 0.030, g, tint=t, skip="b" if ajar > 9 else "kb")
        for p, q in ((0, 0.085), (h * 0.60, h * 0.60 + 0.07), (h - 0.07, h)):
            bar(a + s, b - s, p, q, 0.002, 0.027, g, tint=t, grain="x", skip="lrk")
        n = 13
        y00, y11 = 0.085, h * 0.60
        for k in range(n):       # louvres
            yy = y00 + (y11 - y00) * k / n
            d = (y11 - y00) / n
            M.mesh([(a + s, yy, 0.004), (b - s, yy, 0.004), (b - s, yy, 0.022), (a + s, yy, 0.022), (a + s, yy + d, 0.008), (b - s, yy + d, 0.008)], [(3, 2, 5, 4), (0, 1, 2, 3)], g, tint=shade(t, R.uniform(0.9, 1.05)), grain="x")
        yp0, yp1 = h * 0.60 + 0.07, h - 0.07
        flat([(a + s, yp0), (b - s, yp0), (b - s, yp1), (a + s, yp1)], 0.014, g, tint=shade(t, 0.94))
        m, c = (a + b) / 2, (yp0 + yp1) / 2
        flat([(m + x, c + y) for x, y in cut], 0.0155, "black_gloss", tint=0.6)
        snow(a, b, 0.0, 0.026, h - 0.004, 0.034, step=0.08, over=0.006, prof=THIN)
        for y in (h * 0.16, h * 0.84):       # iron pins
            p, q = (b - 0.12, b + 0.012) if side < 0 else (a - 0.012, a + 0.12)
            flat([(p, y - 0.011), (q, y - 0.011), (q, y + 0.011), (p, y + 0.011)], 0.0335, "iron", tint=0.8)


FISH = [(-0.070, 0.031), (-0.042, 0.0075)] + [(0.012 + 0.056 * math.cos(math.radians(a)), 0.034 * math.sin(math.radians(a)) * (1 - 0.10 * math.cos(math.radians(a)))) for a in range(152, -153, -38)] + [(-0.042, -0.0075), (-0.070, -0.031), (-0.057, 0.0)]


def tall_window(cx, y0, h, w, crown_seed, bite=()):
    """A tall casement: two leaves, four panes each, under a small cornice."""
    with M.at((cx, y0, 0)):
        W, zg = w / 2, -0.045
        for sx in (-1, 1):
            bar(sx * W - 0.020, sx * W + 0.020, 0, h, -0.10, 0.004, WHITE, skip="ktb")
        bar(-W, W, h - 0.020, h + 0.020, -0.10, 0.004, WHITE, skip="kt")
        bar(-W, W, -0.020, 0.020, -0.10, 0.004, WHITE, skip="kb")
        for sx in (-1, 1):
            for x in (sx * (W - 0.036), sx * 0.022):
                bar(x - 0.018, x + 0.018, 0.02, h - 0.02, zg, -0.012, WHITE)
            for y in (0.045, h - 0.038):
                bar(min(sx * 0.04, sx * (W - 0.054)), max(sx * 0.04, sx * (W - 0.054)), y - 0.025, y + 0.018, zg, -0.012, WHITE)
            for k in (1, 2, 3):
                y = 0.05 + (h - 0.10) * k / 4
                bar(min(sx * 0.04, sx * (W - 0.054)), max(sx * 0.04, sx * (W - 0.054)), y - 0.010, y + 0.010, zg, -0.018, WHITE)
        bar(-0.010, 0.010, 0.02, h - 0.02, -0.012, -0.004, WHITE)
        M.quad((w, h), (0, h / 2, zg + 0.006), "glass")
        with own_dice():
            for sx in (-1, 1):
                for y, r in ((0.063, 0.110), (0.060 + (h - 0.10) / 4, 0.080)):
                    pane_snow(min(sx * 0.04, sx * (W - 0.054)), max(sx * 0.04, sx * (W - 0.054)), y, zg + 0.009, -0.019, r=r)
        for sx in (-1, 1):
            c = sx * (W + 0.040)
            run_y([(c - 0.040, 0), (c - 0.040, 0.022), (c - 0.030, 0.030), (c + 0.030, 0.030), (c + 0.040, 0.022), (c + 0.040, 0)], 0, h, WHITE)
        e = W + 0.095
        run_x([(0, h), (0.030, h), (0.030, h + 0.085), (0.046, h + 0.095), (0.046, h + 0.110), (0.082, h + 0.135), (0.098, h + 0.150), (0.098, h + 0.172), (0, h + 0.190)], -e, e, WHITE)
        for k in range(7):       # dentils
            x = -e + 0.045 + (2 * e - 0.09) * k / 6
            bar(x - 0.016, x + 0.016, h + 0.050, h + 0.085, 0.030, 0.044, WHITE, skip="kt")
        snow(-e, e, 0.0, 0.094, h + 0.172, 0.098, step=0.095, seed=crown_seed, bite=bite)
        run_x([(0, -0.050), (0.064, -0.050), (0.074, -0.038), (0.074, -0.018), (0, 0.004)], -e, e, WHITE)
        for sx in (-1, 1):
            run_x([(0, -0.150), (0.016, -0.140), (0.030, -0.100), (0.048, -0.070), (0.050, -0.050), (0, -0.050)], sx * (W - 0.03) - 0.022, sx * (W - 0.03) + 0.022, WHITE)
        snow(-e + 0.01, e - 0.01, 0.0, 0.070, -0.012, 0.058, seed=crown_seed + 4, prof=THIN)
        icicles(-e + 0.05, e - 0.05, 0.090, h + 0.150, 5, 0.12)


TALL_Y, TALL_H, TALL_W = 3.72, 1.80, 0.68
TALL = (-1.975, -0.425)

with outside("surf_l"):
    x0, x1, y0, y1, hx, turn = LEAF["surf_l"]
    holes = [(c - TALL_W / 2, c + TALL_W / 2, TALL_Y, TALL_Y + TALL_H) for c in TALL]
    lapwall(x0 + 0.10, x1 - 0.002, BAND1, FRIEZE + 0.12, holes, "ochre", tone_ochre)
    wave_band(x0, x1 - 0.002, lambda x, y: (0.97, 0.97, 0.97))
    hinge_edge("surf_l")
    seam("surf_l")
    flat([(x0, FRIEZE - 0.012), (x0 + 0.104, FRIEZE - 0.012), (x0 + 0.104, FRIEZE + 0.106), (x0, FRIEZE + 0.106)], 0.003, "ochre", tint=0.9)      # behind the outermost scallop
    snow(x0 + 0.225, x1 - 0.145, 0.0, 0.050, BAND1 + 0.026, 0.042, step=0.13, over=0.005, seed=91, bite=[(-1.02, 0.12)], prof=LINE)
    pilaster(x0, x0 + 0.20)
    pilaster(x1 - 0.122, x1 - 0.002, half=-1)
    frieze(x0, x1 - 0.002)
    lights(x0 + 0.02, x1 - 0.002)
    for y in (3.55, 4.70, 5.85):
        hinge(hx, y, turn, z=0.038)
    for i, c in enumerate(TALL):
        tall_window(c, TALL_Y, TALL_H, TALL_W, 60 + 7 * i, bite=[(-0.16, 0.10)] if i else [])
        for side in (-1, 1):
            ajar = {(0, -1): 3, (0, 1): 1, (1, -1): 5, (1, 1): 24}[(i, side)]
            fish = [(x * (1 if (i + side) % 2 else -1), y) for x, y in FISH]
            shutter(c + side * (TALL_W / 2 + 0.085), TALL_Y - 0.01, TALL_H + 0.02, 0.325, side, ajar, fish)
    # the thermometer: seven below
    with M.at((TALL[0] + TALL_W / 2 + 0.040, TALL_Y + 0.62, 0.032)):
        M.box((0.052, 0.215, 0.010), (0, 0, 0.004), "brass", bevel=0.003, skip="k")
        flat([(-0.020, -0.100), (0.020, -0.100), (0.020, 0.100), (-0.020, 0.100)], 0.0098, "white_gloss", tint="#f6efdf")
        for k in range(10):
            w = 0.0125 if k % 3 == 0 else 0.0075
            for sx in (-1, 1):
                flat([(sx * 0.0050, -0.062 + k * 0.0165), (sx * (0.0050 + w), -0.062 + k * 0.0165), (sx * (0.0050 + w), -0.0595 + k * 0.0165), (sx * 0.0050, -0.0595 + k * 0.0165)], 0.0102, "black_gloss")
        flat([(-0.0028, -0.080), (0.0028, -0.080), (0.0028, 0.092), (-0.0028, 0.092)], 0.0102, "white_gloss", tint="#a9b4ba")
        flat([(-0.0028, -0.080), (0.0028, -0.080), (0.0028, -0.004), (-0.0028, -0.004)], 0.0106, "red_gloss")
        stud(0.0070, (0, -0.083, 0.0100), "red_gloss", seg=7)
    # light curtains, and what stands in the windows
    for i, c in enumerate(TALL):
        W = TALL_W / 2
        for sx in (-1, 1):
            if (i, sx) == (0, 1):
                continue
            k = 0.30 if sx < 0 else 0.26
            e = lambda t, k=k: k * (0.42 + 0.58 * max(0.0, (t - 0.30) / 0.70) ** 1.4) if t > 0.30 else k * (0.42 + 0.30 * (1 - t / 0.30))
            if sx < 0:
                curtain(lambda t: c - W, lambda t: c - W + e(t), TALL_Y, TALL_Y + TALL_H, -0.070, "cloth", pleats=4, per=4, nv=5, tint="#fff2dc")
            else:
                curtain(lambda t: c + W - e(t), lambda t: c + W, TALL_Y, TALL_Y + TALL_H, -0.070, "cloth", pleats=4, per=4, nv=5, tint="#fff2dc")
        M.light("lamp", (c, TALL_Y + 1.15, -0.70), watts=19, color="#ffbf80", radius=0.16)
        M.light("lamp", (c, TALL_Y + TALL_H / 2, -0.048), watts=2.7, color="#ffb870", kind="AREA", size=(TALL_W - 0.06, TALL_H - 0.08), look=(c, TALL_Y + TALL_H / 2, -1))
    M.light("lamp", (-1.2, 4.9, 1.25), watts=10, color="#ffca9a", radius=0.35)
    latch(x1, 4.42, 0.038, -1)


# ---------------------------------------------------------------- right leaf: the French door

FD_X, FD_Y, FD_W = 2.35, 3.16, 1.30
FD_ARCH, FD_R, FD_TOP = 5.24, 0.60, 5.93


def tone_ochre_wet(i, x, y):
    c = tone_ochre(i, x, y)
    # damp creeps out round the foot of the door
    d = math.hypot(max(0.0, abs(x - FD_X) - 0.70), max(0.0, y - 3.25) * 0.7)
    w = max(0.0, 1 - d / (0.34 + 0.10 * math.sin(x * 17 + y * 9)))
    return mixc(c, (0.40, 0.44, 0.44), 0.65 * w)


with outside("surf_r"):
    x0, x1, y0, y1, hx, turn = LEAF["surf_r"]
    holes = [(FD_X - FD_W / 2, FD_X + FD_W / 2, FD_Y - 0.05, FD_TOP)]
    lapwall(x0 + 0.002, x1 - 0.10, BAND1, FRIEZE + 0.12, holes, "ochre", tone_ochre_wet, fine=[(1.33, 1.70, 0.10, 3.75), (3.00, 3.37, 0.10, 3.75)])
    wave_band(x0 + 0.002, x1, tone_band_wet)
    hinge_edge("surf_r")
    flat([(x1 - 0.104, FRIEZE - 0.012), (x1, FRIEZE - 0.012), (x1, FRIEZE + 0.106), (x1 - 0.104, FRIEZE + 0.106)], 0.003, "ochre", tint=0.9)
    snow(x0 + 0.145, FD_X - 0.875, 0.0, 0.050, BAND1 + 0.026, 0.042, step=0.13, over=0.005, seed=94, prof=LINE)
    snow(FD_X + 0.875, x1 - 0.225, 0.0, 0.050, BAND1 + 0.026, 0.040, step=0.13, over=0.005, seed=97, prof=LINE)
    pilaster(x1 - 0.20, x1)
    pilaster(x0 + 0.002, x0 + 0.122, half=1)
    frieze(x0 + 0.002, x1)
    lights(x0 + 0.002, x1 - 0.02)
    for y in (3.55, 4.70, 5.85):
        hinge(hx, y, turn, z=0.038)

    with M.at((FD_X, 0, 0)):
        W, zg = FD_W / 2, -0.045
        with own_dice(then=428):
            # the frame: a square case with an arch let into it
            for sx in (-1, 1):
                sash_bar(sx * W - 0.022, sx * W + 0.022, FD_Y - 0.05, FD_TOP, -0.085, 0.004, "lr")
            n = 20
            arc = [(FD_R * math.cos(math.pi * i / n), FD_ARCH + 0.05 + FD_R * math.sin(math.pi * i / n)) for i in range(n + 1)]
            rim = []
            for x, y in arc:         # push the arch out to the square
                dx, dy = x, y - FD_ARCH - 0.05
                k = min(W / max(abs(dx), 1e-6), (FD_TOP - FD_ARCH - 0.05) / max(dy, 1e-6))
                rim.append((dx * k, FD_ARCH + 0.05 + dy * k))
            v = [(x, y, -0.008) for x, y in arc] + [(x, y, -0.008) for x, y in rim]
            M.mesh(v, [(i, n + 1 + i, n + 2 + i, i + 1) for i in range(n)], WHITE)
            prof = [(-0.040, zg), (-0.040, -0.004), (-0.030, 0.006), (-0.012, 0.006), (0.004, -0.008)]
            v = [((FD_R + r) * math.cos(a), FD_ARCH + 0.05 + (FD_R + r) * math.sin(a), z) for a in [math.pi * i / n for i in range(n + 1)] for r, z in prof]
            c = len(prof)
            M.mesh(v, [(i * c + j, i * c + j + 1, (i + 1) * c + j + 1, (i + 1) * c + j) for i in range(n) for j in range(c - 1)], WHITE, smooth=True, tint=[shade("#ffffff", 1.0 if j else 0.06) for _ in range(n + 1) for j in range(c)])
            for sx in (-1, 1):       # a carved boss in each corner
                M.lathe([(0.052, 0), (0.048, 0.011), (0.029, 0.005), (0.018, 0.015), (0, 0.018)], (sx * (W - 0.085), FD_TOP - 0.095, -0.008), WHITE, seg=9, rot=(90, 0, 0))
            # fan bars
            for a in (36, 72, 108, 144):
                q = math.radians(a)
                with M.at((math.cos(q) * 0.385, FD_ARCH + 0.05 + math.sin(q) * 0.385, zg + 0.013), (0, 0, a)):
                    sash_bar(-0.19, 0.19, -0.009, 0.009, -0.011, 0.011, "bt")
            prof = [(-0.010, zg + 0.002, 0.06), (-0.008, zg + 0.024, 1.0), (0.008, zg + 0.024, 1.0), (0.010, zg + 0.002, 0.06)]
            v = [((0.20 + r) * math.cos(math.pi * i / 10), FD_ARCH + 0.05 + (0.20 + r) * math.sin(math.pi * i / 10), z) for i in range(11) for r, z, _ in prof]
            M.mesh(v, [(i * 4 + j, i * 4 + j + 1, (i + 1) * 4 + j + 1, (i + 1) * 4 + j) for i in range(10) for j in range(3)], WHITE, tint=[shade("#ffffff", k) for _ in range(11) for _, _, k in prof])
            bar(-W, W, FD_ARCH - 0.02, FD_ARCH + 0.062, zg, 0.006, WHITE, bevel=0.005)
            # two leaves: a low panel, eight panes
            for sx in (-1, 1):
                a, b = sorted((sx * 0.006, sx * (W - 0.022)))
                s = 0.058
                for p, q in ((a, a + s), (b - s, b)):
                    sash_bar(p, q, FD_Y, FD_ARCH - 0.02, zg, -0.006, "lr")
                for p, q in ((FD_Y, FD_Y + 0.10), (FD_Y + 0.42, FD_Y + 0.50), (FD_ARCH - 0.085, FD_ARCH - 0.02)):
                    sash_bar(a + s, b - s, p, q, zg, -0.007, "bt")
                M.box((b - a - 2 * s, 0.32, 0.018), ((a + b) / 2, FD_Y + 0.26, zg + 0.012), WHITE, bevel=0.009, skip="k", tint=0.93)
                g0, g1 = FD_Y + 0.50, FD_ARCH - 0.085
                for k in (1, 2, 3):
                    y = g0 + (g1 - g0) * k / 4
                    sash_bar(a + s, b - s, y - 0.009, y + 0.009, zg, -0.016, "bt")
                m = (a + b) / 2
                sash_bar(m - 0.009, m + 0.009, g0, g1, zg, -0.014, "lr")
            bar(-0.013, 0.013, FD_Y, FD_ARCH - 0.02, -0.006, 0.006, WHITE, bevel=0.004)
            M.tube([(0.034, 4.10, -0.006), (0.034, 4.10, 0.030), (0.050, 4.095, 0.036), (0.105, 4.085, 0.034)], 0.007, "brass", seg=6)
            M.box((0.028, 0.13, 0.005), (0.034, 4.08, -0.004), "brass", bevel=0.002, skip="k")
            # behind the glass: the sea, standing as high as the doors
            sea = 5.02
            zb = -0.082
            top = [(-W + 0.02 + (FD_W - 0.04) * i / 16, sea + 0.018 * math.sin(i * 1.15 + 0.4) + 0.010 * math.sin(i * 2.3)) for i in range(17)]
            flat([(W - 0.02, FD_Y + 0.02), (-W + 0.02, FD_Y + 0.02)][::-1] + top[::-1], zb, "sea_glow")
            # above it hangs a pleated blind with a lamp low behind it: from the
            # snow it is the sun going down in that sea
            suny = FD_ARCH + 0.03

            def sunset(x, y, k=1.0):
                q = min(1.0, math.hypot(x, y - suny) / 0.66)
                near, mid, far = tint_of("#fff3cf"), tint_of("#f7b45c"), tint_of("#c4642a")
                c = mixc(near, mid, min(1, q / 0.42)) if q < 0.42 else mixc(mid, far, (q - 0.42) / 0.58)
                return shade(c, k)

            n = 28
            v, t = [], []
            for r in (0.03, 0.22, 0.62):
                for i in range(n + 1):
                    a = math.pi * i / n
                    p = (r * math.cos(a), suny + r * math.sin(a))
                    v.append((*p, zb + (0.006 if i % 2 else -0.004) * min(1, r * 4)))
                    t.append(sunset(*p, 1.0 if i % 2 else 0.80))
            c = n + 1
            M.mesh(v, [(j * c + i, (j + 1) * c + i, (j + 1) * c + i + 1, j * c + i + 1) for j in range(2) for i in range(n)], "cloth", tint=t, smooth=True)
            m = 14
            v = [(-W + FD_W * i / m, y, zb - 0.004) for y in (sea - 0.05, suny + 0.035) for i in range(m + 1)]
            M.mesh(v, [(i, i + 1, m + 2 + i, m + 1 + i) for i in range(m)], "cloth", tint=[sunset(x, y, 0.74) for x, y, _ in v])
            M.mesh([(x, y - 0.006, zb + 0.003) for x, y in top] + [(x, y + 0.010, zb + 0.003) for x, y in top], [(i, i + 1, 18 + i, 17 + i) for i in range(16)], "white_gloss")
            M.quad((FD_W, FD_TOP - FD_Y), (0, (FD_TOP + FD_Y) / 2, zg + 0.006), "glass")
            M.anchor("french_door", (0, 4.4, zg))

            # what swims past, dark against the light
            for x, y, k, a in ((-0.33, 4.62, 1.25, 8), (-0.20, 4.42, 0.8, -4), (0.40, 4.70, -1.0, -10)):
                with M.at((x, y, zb + 0.010), (0, 0, a)):
                    flat([(p * k * 1.15, q * abs(k) * 1.15) for p, q in FISH], 0, "leaves_deep")
            for x, h, ph in ((-0.52, 0.95, 0.3), (-0.44, 0.55, 1.4), (0.16, 0.42, 2.2), (0.50, 1.25, 0.9), (0.57, 0.80, 2.9)):     # weed
                m = 11
                mid = [(x + 0.034 * math.sin(i * 0.78 + ph) * (0.4 + i / m), FD_Y + 0.45 + h * i / m, 0.022 * math.sin(math.pi * (0.22 + 0.76 * i / m)) + 0.001) for i in range(m + 1)]
                v = [(px + q * w, py + 0.006 * q * (-1) ** i, zb + 0.006) for i, (px, py, w) in enumerate(mid) for q in (-1, 1)]
                M.mesh(v, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(m)], "leaves_deep")
            with M.at((0.27, sea + 0.012, zb + 0.012), (0, 0, 5)):       # a paper boat, riding it out
                flat([(-0.045, -0.018), (0.045, -0.018), (0.082, 0.026), (-0.082, 0.026)], 0, "white_gloss")
                flat([(-0.036, 0.026), (0.036, 0.026), (0, 0.088)], -0.001, "white_gloss", tint="#d8cdb8")
            # the panes sweat: beads low down. In their corners lies snow
            for sx in (-1, 1):
                for q in range(2):
                    for k in range(2):
                        a = sx * (0.066 + q * 0.254) + (0.0 if sx > 0 else -0.232)
                        b = FD_Y + 0.51 + k * 0.392
                        c, d = a + 0.232, b + 0.36
                        pane_snow(a - 0.004, c + 0.004, FD_Y + 0.50 if k == 0 else FD_Y + 0.50 + (FD_ARCH - 0.585 - FD_Y) / 4 + 0.009, zg + 0.009, -0.018, r=0.118 - 0.034 * k)
                        for _ in range(3):
                            stud(R.uniform(0.0045, 0.0085), (R.uniform(a + 0.02, c - 0.02), R.uniform(b + 0.05, b + 0.24), zg + 0.009), "ice", seg=5, rise=0.8)

        # casing, cornice, snow, and a shell for a keystone
        for sx in (-1, 1):
            c = sx * (W + 0.055)
            run_y([(c - 0.055, 0), (c - 0.055, 0.022), (c - 0.045, 0.031), (c - 0.022, 0.031), (c - 0.016, 0.023), (c + 0.016, 0.023), (c + 0.022, 0.031), (c + 0.045, 0.031), (c + 0.055, 0.022), (c + 0.055, 0)], FD_Y - 0.03, FD_TOP, WHITE)
        e = W + 0.15
        run_x([(0, FD_TOP), (0.034, FD_TOP), (0.034, FD_TOP + 0.085), (0.060, FD_TOP + 0.100), (0.105, FD_TOP + 0.122), (0.105, FD_TOP + 0.146), (0, FD_TOP + 0.165)], -e, e, WHITE)
        snow(-e, e, 0.0, 0.100, FD_TOP + 0.146, 0.092, step=0.10, seed=77)
        scallop(0.185, (0, FD_TOP - 0.095, 0.004), WHITE, ribs=9, per=3, dome=0.050, rib=0.008, nv=3)

        # ---- the balcony
        by, bz, bw = 3.090, 0.350, 0.86
        run_x([(0, by - 0.045), (bz - 0.020, by - 0.045), (bz, by - 0.032), (bz, by - 0.012), (bz - 0.010, by), (0, by)], -bw, bw, "tin", tint="#5c5e64")
        run_x([(0, FD_Y - 0.075), (0.060, FD_Y - 0.075), (0.070, FD_Y - 0.060), (0.070, FD_Y - 0.030), (0, FD_Y)], -W - 0.03, W + 0.03, WHITE)
        for sx in (-1, 1):       # scrolled consoles
            x = sx * 0.66
            sc = [(x, by - 0.050, 0.30), (x, by - 0.075, 0.22), (x, by - 0.130, 0.12), (x, by - 0.200, 0.060), (x, by - 0.235, 0.070), (x, by - 0.225, 0.105), (x, by - 0.190, 0.100)]
            M.tube(sc, [0.010, 0.010, 0.010, 0.010, 0.009, 0.007, 0.005], "iron", seg=4, smooth_path=2, caps=False)
            M.tube([(x, by - 0.25, 0.045), (x, by - 0.045, 0.040)], 0.010, "iron", seg=4, caps=False)
        zr, r0, r1 = bz - 0.030, by + 0.075, by + 0.860
        belly = lambda t: 0.070 * math.sin(math.pi * min(1.0, t / 0.62)) ** 1.5 if t < 0.62 else 0.0
        n = 14
        for i in range(n + 1):
            x = -bw + 0.03 + (2 * bw - 0.06) * i / n
            end = i in (0, n)
            M.tube([(x, by - 0.01 + (r1 - by) * t, zr + (0 if end else belly(t))) for t in ((0, 1) if end else (0, 0.14, 0.33, 0.52, 1))], 0.0115 if end else 0.0066, "iron", seg=5 if end else 3, caps=False)
            if end:
                M.ball(0.021, (x, r1 + 0.030, zr), "brass", seg=7, rings=5)
        for i in range(n):       # a row of rings under the rail
            x = -bw + 0.03 + (2 * bw - 0.06) * (i + 0.5) / n
            v = [(x + r * math.cos(k * math.pi / 4.5), r1 - 0.063 + r * math.sin(k * math.pi / 4.5), zr + 0.004) for k in range(9) for r in (0.043, 0.053)]
            M.mesh(v, [(2 * k, 2 * k + 1, (2 * k + 3) % 18, (2 * k + 2) % 18) for k in range(9)], "iron")
        for sx in (-1, 1):
            x = sx * (bw - 0.03)
            for z in (0.075, 0.195):
                M.tube([(x, by, z), (x, r1, z)], 0.0062, "iron", seg=4, caps=False)
            for y, r in ((r1, 0.011), (r1 - 0.120, 0.006), (r0, 0.007)):
                M.tube([(x, y, 0.0), (x, y, zr)], r, "iron", seg=4, caps=False)
        for y, r in ((r1 - 0.120, 0.006), (r0, 0.007)):
            M.tube([(-bw + 0.03, y, zr), (bw - 0.03, y, zr)], r, "iron", seg=4, caps=False)
        bar(-bw + 0.01, bw - 0.01, r1 - 0.006, r1 + 0.008, zr - 0.017, zr + 0.017, "iron", skip="lr")
        snow(-bw + 0.05, bw - 0.05, zr - 0.017, zr + 0.017, r1 + 0.006, 0.042, step=0.085, over=0.003, seed=81, bite=[(-0.30, 0.13)], prof=THIN)
        snow(-bw + 0.04, bw - 0.04, 0.065, bz - 0.045, by - 0.004, 0.085, step=0.10, seed=82, over=0.004)
        icicles(-bw + 0.02, bw - 0.02, bz - 0.022, by - 0.040, 16, 0.262, 0.05, r=0.0145)
        icicles(-W + 0.05, W - 0.05, 0.100, FD_TOP + 0.122, 6, 0.10)
        for x, w, sd in ((-0.60, 0.020, 2), (-0.44, 0.016, 4), (-0.27, 0.024, 6), (-0.115, 0.024, 8), (0.055, 0.032, 10), (0.217, 0.022, 12), (0.46, 0.018, 14), (0.70, 0.015, 16)):
            run_of_ice(x, 3.022, 2.778, w, lambda y: 0.0305, sd)
        # frozen fast to the edge: a starfish and a shell
        with M.at((-0.40, by + 0.052, bz - 0.006), (-24, 0, 16), 1.0):
            v, f, t = [(0, 0, 0.022)], [], ["#e8622f"]
            for k in range(5):
                a = math.pi / 2 + k * 1.2566
                c, s, c2, s2 = math.cos(a), math.sin(a), math.cos(a + 0.6283), math.sin(a + 0.6283)
                v += [(c * 0.040, s * 0.040, 0.017), (c * 0.078, s * 0.078, 0.002), (c2 * 0.027, s2 * 0.027, 0.004)]
                t += ["#ef7a3f", "#d9532a", "#b8421f"]
            for k in range(5):
                m, tip, va, vb = 1 + 3 * k, 2 + 3 * k, 3 + 3 * ((k + 4) % 5), 3 + 3 * k
                f += [(0, va, m), (va, tip, m), (m, tip, vb), (0, m, vb)]
            M.mesh(v, f, "white_gloss", tint=t, smooth=True)
        scallop(0.062, (0.30, by + 0.030, bz + 0.004), "white_gloss", ribs=6, per=3, nv=3, dome=0.024, rib=0.004, rot=(-20, 10, -14), tint="#f3b8a2")
        for x, y, r in ((-0.40, by + 0.004, 0.030), (0.30, by + 0.012, 0.024)):
            M.ball(r, (x, y, bz - 0.004), "ice", seg=7, rings=4, squash=0.6)
        # seaweed that came out with it
        for k, (x, L) in enumerate(((0.63, 0.46), (0.665, 0.33), (0.60, 0.25), (-0.72, 0.21))):
            m = 7
            yt = r1 + 0.012 if x > 0 else r1 - 0.10
            pth = [(x + 0.012 * math.sin(i * 1.3 + k), yt - L * i / m, zr + 0.022 + 0.008 * math.sin(i + k) + (0.05 if 1 < i < 6 and x > 0 else 0.02 if i else 0)) for i in range(m + 1)]
            v = [(px + q * (0.017 - 0.0018 * i), py + 0.006 * q * (-1) ** i, pz) for i, (px, py, pz) in enumerate(pth) for q in (-1, 1)]
            M.mesh(v, [(2 * i + 2, 2 * i + 3, 2 * i + 1, 2 * i) for i in range(m)], "green_gloss", tint="#4d5a2e", smooth=True)

        # a wooden gull, who thinks this is the coast; somebody knitted him a scarf
        white, wing = "#fbf6ea", "#9aa8b6"
        gx, gy = -0.30, r1 + 0.112
        bird((gx, gy, zr), 50, [(-0.098, 0.007, -0.012), (-0.058, 0.019, -0.006), (-0.030, 0.038, 0.0), (0.004, 0.047, 0.004), (0.034, 0.040, 0.004), (0.056, 0.028, 0.010), (0.074, 0.028, 0.024), (0.092, 0.029, 0.034), (0.108, 0.024, 0.038), (0.120, 0.013, 0.036)],
             lambda t, b: white if t > -0.05 or b > 0 else "#e6e4dc",
             [(0.040, 0.030, -0.004, 0.034, wing), (0.012, 0.042, -0.008, 0.0465, wing), (-0.026, 0.040, -0.004, 0.041, wing), (-0.060, 0.030, 0.004, 0.026, wing), (-0.074, 0.027, 0.006, 0.022, "#1a1a20"), (-0.132, 0.018, 0.010, 0.010, "#1a1a20")],
             "#f2a92c", "#141216", size=1.22, turn=-14, away=(0.34, 0.085, 0.10))      # seen from indoors he is a dark bird in green light
        with M.at((gx, gy, zr), (0, -14, 0), 1.22), M.at((0, 0, 0), (0, 0, 50)):
            M.lathe([(0.030, -0.014), (0.038, -0.010), (0.040, 0.003), (0.033, 0.012)], (-0.016, 0.062, 0), "cloth", seg=11, rot=(0, 0, 9), tint="#c4321f")
        M.sheet(lambda s, t: (gx - 0.045 + 0.030 * s + 0.016 * (1 - t), gy + 0.030 - 0.085 * (1 - t), zr + 0.054 + 0.010 * math.sin(5 * t)), 1, 4, "cloth", tint=lambda s, t: "#f1e4c8" if 0.3 < t < 0.6 else "#c4321f", two_sided=True)
        for q in (-0.012, 0.014):
            M.tube([(gx + q, gy - 0.050, zr + q), (gx + q, r1 + 0.008, zr + q)], 0.0034, "yellow_gloss", seg=4, tint="#ff9c5a", caps=False)

        # ---- its light: the grey group, tinted sea green by the browser
        M.light("aux", (0, 4.10, -0.060), watts=15, color="#ffffff", kind="AREA", size=(1.16, 1.75), look=(0, 4.10, 1.0))
        M.light("aux", (0, 3.55, 0.20), watts=3.0, color="#ffffff", radius=0.08)
        M.light("aux", (0, 2.92, 0.55), watts=2.0, color="#ffffff", radius=0.15)
        M.light("lamp", (0, 5.46, -0.055), watts=4.5, color="#ffbe78", kind="AREA", size=(1.0, 0.45), look=(0, 5.46, 1.0))
        M.light("lamp", (0, 5.44, -0.050), watts=6.0, color="#ffdca6", kind="AREA", size=(1.16, 0.92), look=(0, 5.44, -1.0))      # on the blind

    # ---- a lifebuoy, in case
    with M.at((1.115, 4.62, 0.050), (0, 0, 7)):
        rM, rm, nu, nv = 0.205, 0.056, 26, 8
        v, uv = [], []
        for i in range(nu):
            a = 2 * math.pi * i / nu
            for j in range(nv):
                b = 2 * math.pi * j / nv
                q = rM + rm * math.cos(b)
                x, y = q * math.cos(a), q * math.sin(a)
                v.append((x, y, rm * 0.86 * math.sin(b)))
                uv.append(((160 + x / 0.268 * 160) / 1024, 1 - (416 + 160 - y / 0.268 * 160) / 1024))
        f = [(i * nv + j, i * nv + (j + 1) % nv, ((i + 1) % nu) * nv + (j + 1) % nv, ((i + 1) % nu) * nv + j)[::-1] for i in range(nu) for j in range(nv) if not 4 < j < 7]
        M.mesh(v, f, "leaves_out", uvs=[[uv[k] for k in q] for q in f], smooth=True)
        for k in range(4):       # the grab line
            a0 = k * math.pi / 2 + math.pi / 4
            pts = []
            for i in range(7):
                a = a0 + (math.pi / 2) * i / 6
                q = rM + rm + 0.004 + 0.022 * math.sin(math.pi * i / 6)
                pts.append((q * math.cos(a), q * math.sin(a), 0.012 - 0.03 * math.sin(math.pi * i / 6)))
            M.tube(pts, 0.0070, "cloth", seg=3, tint="#cdb68a", caps=False)
        for i in range(1):
            M.tube([(0.0, rM + rm + 0.05, -0.045), (0.0, rM + rm + 0.05, 0.028), (0.0, rM + rm - 0.004, 0.052), (0.0, rM + rm - 0.02, 0.070)], 0.006, "iron", seg=5)
        pr = [((rM + rm * 0.86) * math.cos(a), (rM + rm * 0.86) * math.sin(a), 0.014) for a in [math.radians(48 + 84 * i / 10 - 7) for i in range(11)]]
        M.tube(pr, [0.003, 0.016, 0.024, 0.028, 0.030, 0.027, 0.030, 0.028, 0.022, 0.014, 0.003], "snow", seg=6, caps=False)

    # ---- a bathing suit, hung out in the summer and forgotten: frozen stiff
    with M.at((3.545, 4.98, 0.036), (0, 0, -3)):
        M.tube([(0, 0.105, 0.0), (0, 0.105, 0.030)], 0.008, "iron", seg=5)
        M.tube([(0.0, 0.082, 0.020), (0.012, 0.102, 0.020), (0.0, 0.118, 0.020), (-0.012, 0.106, 0.020)], 0.003, "iron", seg=4)
        M.tube([(-0.150, -0.012, 0.018), (-0.060, 0.045, 0.020), (0, 0.082, 0.020), (0.060, 0.045, 0.020), (0.150, -0.012, 0.018)], 0.005, "pine_dark", seg=5)
        red, white = "#bd3a2a", "#f4ecdc"
        outline = [(0.02, 0.150, 0.075), (-0.055, 0.148, 0.055), (-0.115, 0.150, 0.0), (-0.19, 0.172, 0.0), (-0.30, 0.160, 0.0), (-0.42, 0.166, 0.0), (-0.53, 0.186, 0.0), (-0.60, 0.200, 0.016), (-0.73, 0.222, 0.045)]

        def half(y):
            """Outer and inner half width of the suit at a height."""
            for (ya, oa, ia), (yb, ob, ib) in zip(outline, outline[1:]):
                if yb <= y <= ya:
                    t = (ya - y) / (ya - yb)
                    return oa + (ob - oa) * t, ia + (ib - ia) * t
            return outline[-1][1:]

        def puff(x, o, i):
            m = (x - i) / max(o - i, 1e-4)
            return 0.006 + 0.034 * math.sin(math.pi * min(1, max(0, m if i > 0.001 else (m + 1) / 2))) ** 0.6

        y, k = 0.02, 0
        while y > -0.729:
            yn = max(-0.73, y - 0.0375)
            c = red if k % 2 else white
            for sx in (-1, 1):
                v = []
                for yy in (yn, y):
                    o, i = half(yy)
                    for q in range(4):
                        x = i + (o - i) * q / 3
                        m = q / 3
                        z = 0.010 + 0.036 * (math.sin(math.pi * m) ** 0.6 if i > 0.012 else math.cos(math.pi / 2 * m) ** 0.6)
                        v.append((sx * x, yy + 0.006 * math.sin(x * 22 + yy * 15), z + 0.004 * math.sin(yy * 31 + sx)))
                f = [(q, q + 1, q + 5, q + 4) for q in range(3)]
                M.mesh(v, [p if sx > 0 else p[::-1] for p in f], "cloth", tint=shade(c, 0.92 + 0.08 * math.sin(k * 2.3)), smooth=True)
            y, k = yn, k + 1
        for sx in (-1, 1):
            with M.at((sx * 0.112, 0.012, 0.020), (0, 0, 0), (1.0, 0.55, 0.50)):
                M.ball(0.042, (0, 0, 0), "snow", seg=8, rings=4)
            icicles(sx * 0.135 - 0.075, sx * 0.135 + 0.075, 0.026, -0.726, 3, 0.085, 0.02, r=0.0065, seg=3)

    latch(x0, 4.42, 0.038, 1)
    M.light("lamp", (3.35, 4.7, 1.25), watts=9, color="#ffca9a", radius=0.35)


# ================================================================ inside, both storeys
#
# Remember: x is minus the house's x here, and z runs out into the room.

GREEN, GREEN_DARK, HONEY, RAIL_TINT = "#7e9a86", "#5b7566", "#ffe6c2", "#c9a37a"     # the workshop's own paints
CREAM, IVORY, BONE, BOTTLE = "#f2e6cb", "#f8f0dc", "#e6d8b8", "#1f4a3e"              # the sitting room's
GLASS_IN = -0.030                      # the inner sashes' glass. They sit at the room's face, so that
                                       # the outer part's curtains and sea hang behind them, not before
THICK = INNER - FACE                   # and the outer face, further back still


def reveal(x0, x1, y0, y1, z0, z1, mat, tint=None, sides="lrbt"):
    """The four faces inside a hole in the wall."""
    q = {
        "l": [(x0, y0, z1), (x0, y0, z0), (x0, y1, z0), (x0, y1, z1)],
        "r": [(x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0)],
        "b": [(x0, y0, z1), (x1, y0, z1), (x1, y0, z0), (x0, y0, z0)],
        "t": [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)],
    }
    for s in sides:
        M.mesh(q[s], [(0, 1, 2, 3)], mat, tint=tint, grain="x" if s in "bt" else "y")


def span(leaf):
    """The leaf's own rectangle, seen from indoors: a hair short of its mate."""
    x0, x1, y0, y1, hx, turn = LEAF[leaf]
    return (-x1, -x0 - 0.002, y0, y1) if turn > 0 else (-x1 + 0.002, -x0, y0, y1)


def edges(leaf, tint, paint):
    """The leaf's own thickness on the sides that show when it stands open, so
    it is baked with the inside: lining, core, and the outer boards in their
    paint. (The fourth side, at the hinge, shows when it is shut: hinge_edge.)"""
    a, b, y0, y1 = span(leaf)
    left = LEAF[leaf][5] < 0           # from in here the free edge of a left leaf is on the left
    for z1, z0, mat, t in ((0.0, -0.030, "pine", tint), (-0.030, -0.034, "pine", shade(tint, 0.35)), (-0.034, -0.078, "pine", shade(tint, 0.86)), (-0.078, -0.082, "pine", shade(tint, 0.35)), (-0.082, THICK, *paint)):
        if left:
            M.mesh([(a, y0, z0), (a, y0, z1), (a, y1, z1), (a, y1, z0)], [(0, 1, 2, 3)], mat, tint=t)
        else:
            M.mesh([(b, y0, z1), (b, y0, z0), (b, y1, z0), (b, y1, z1)], [(0, 1, 2, 3)], mat, tint=t)
        M.mesh([(a, y1, z1), (b, y1, z1), (b, y1, z0), (a, y1, z0)], [(0, 1, 2, 3)], mat, tint=t, grain="x")
        M.mesh([(a, y0, z0), (b, y0, z0), (b, y0, z1), (a, y0, z1)], [(0, 1, 2, 3)], mat, tint=t, grain="x")


def lying_boards(x0, x1, y0, y1, holes, mat, tint, width, vary=0.085):
    """The rooms' own lining: boards laid lengthways, a dark line between."""
    tu, tv = TILE[M.specs[mat]["c"]]
    n = round((y1 - y0) / width)
    h = (y1 - y0) / n
    for i in range(n):
        joint = x0 + R.uniform(0.2, 0.8) * (x1 - x0)
        for q0, q1, s, e in pieces(y0 + i * h, y0 + (i + 1) * h, x0, x1, [(c, d, a, b) for a, b, c, d in holes]):
            for a, b in ((s, min(e, joint) - 0.001), (max(s, joint), e)):
                if b - a < 0.02:
                    continue
                ou, ov, k = R.random(), R.random(), 1 - R.random() * 2 * vary
                v = [(a, q0 + 0.002, 0), (b, q0 + 0.002, 0), (b, q1 - 0.002, 0), (a, q1 - 0.002, 0)]
                M.mesh(v, [(0, 1, 2, 3)], mat, uvs=[[(p[1] / tu + ou, p[0] / tv + ov) for p in v]], tint=shade(tint, k))


def frame_around(w, h, at, profile, mat, tint=None, rot=(0, 0, 0)):
    """A mitred frame round w by h. profile: (outward, z) from the inside edge."""
    v = [(sx * (w / 2 + o), sy * (h / 2 + o), z) for o, z in profile for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    with M.at(at, rot):
        for j in range(4):
            f = [(4 * i + j, 4 * (i + 1) + j, 4 * (i + 1) + (j + 1) % 4, 4 * i + (j + 1) % 4) for i in range(len(profile) - 1)]
            used = sorted({k for q in f for k in q})
            M.mesh([v[k] for k in used], [tuple(used.index(k) for k in q) for q in f], mat, tint=tint, grain="x" if j % 2 == 0 else "y")


def framed(w, h, at, px, mat="walnut", tint=None, b=0.038, tilt=0.0, mount=0.0):
    """An old photograph in its frame, hung on a nail and a hair crooked."""
    x, y, z = at
    with M.at((x, y, z + 0.004), (-1.2, 0, tilt)):
        if mount:
            flat([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], 0.007, "white_gloss", tint="#efe3c8")
        atlas(w - 2 * mount, h - 2 * mount, (0, 0, 0.0085 if mount else 0.007), px, mat="leaves_in")
        frame_around(w, h, (0, 0, 0), [(-0.004, 0.006), (-0.002, 0.014), (0.006, 0.018), (0.010, 0.026), (b * 0.7, 0.030), (b, 0.020), (b, 0.0)], mat, tint)
        M.quad((w, h), (0, 0, 0.011), "glass")


def pinned(w, h, at, px, tilt=0.0, curl=0.016, pin="#b3231b"):
    """Paper on a pin: the free corners come forward."""
    u0, u1, v1, v0 = px[0] / 1024, (px[0] + px[2]) / 1024, 1 - px[1] / 1024, 1 - (px[1] + px[3]) / 1024
    with M.at(at, (0, 0, tilt)):
        v, uv = [], []
        for t in (0, 0.45, 1):
            for s in (0, 0.5, 1):
                v.append(((s - 0.5) * w, (t - 1) * h + 0.012, 0.003 + curl * (1 - t) ** 2 * (0.45 + 1.1 * abs(s - 0.42))))
                uv.append((u0 + (u1 - u0) * s, v0 + (v1 - v0) * t))
        f = [(j * 3 + i, j * 3 + i + 1, (j + 1) * 3 + i + 1, (j + 1) * 3 + i) for j in range(2) for i in range(2)]
        M.mesh(v, f, "leaves_in", uvs=[[uv[k] for k in q] for q in f], smooth=True)
        M.ball(0.0065, (0, 0.0, 0.008), "red_gloss" if pin == "#b3231b" else "brass", seg=6, rings=4)


def sash_in(x0, x1, y0, y1, mat, tint, cols, rows, stile=0.036, bar_=0.018):
    """The room side of a casement: a frame and its glazing bars."""
    zb, zf = GLASS_IN + 0.002, GLASS_IN + 0.028
    k = dict(tint=tint)
    bar(x0, x0 + stile, y0, y1, zb, zf, mat, skip="ktb", **k)
    bar(x1 - stile, x1, y0, y1, zb, zf, mat, skip="ktb", **k)
    for a, b in ((y0, y0 + stile), (y1 - stile, y1)):
        bar(x0 + stile, x1 - stile, a, b, zb, zf, mat, skip="klr", **k)
    for i in range(1, cols):
        x = x0 + stile + (x1 - x0 - 2 * stile) * i / cols
        bar(x - bar_ / 2, x + bar_ / 2, y0 + stile, y1 - stile, zb, zf - 0.008, mat, skip="ktb", **k)
    for i in range(1, rows):
        y = y0 + stile + (y1 - y0 - 2 * stile) * i / rows
        bar(x0 + stile, x1 - stile, y - bar_ / 2, y + bar_ / 2, zb, zf - 0.010, mat, skip="klr", **k)


# ---------------------------------------------------------------- small plants


def pot(at, r=0.050, h=0.085, tint="#c4643c", soil=True):
    with M.at(at):
        M.lathe([(r * 0.70, 0), (r * 0.92, h * 0.74), (r * 1.07, h * 0.75), (r * 1.07, h), (r * 0.92, h)] + ([(0, h * 0.88)] if soil else []), (0, 0, 0), "plaster", seg=9, tint=[tint] * 5 + (["#3a261a"] if soil else []))


def blades(N, at, n, length, r, lean=0.6, green=("#6aae62", "#357845"), round_=False):
    for _ in range(n):
        a = R.uniform(0, 6.283)
        k = R.uniform(0.1, 1) * lean
        g = mixc(green[0], green[1], R.random())
        N.add(Vector(at) + Vector((math.cos(a), 0, math.sin(a))) * r * 1.2, (math.cos(a) * k, 1, math.sin(a) * k), length * R.uniform(0.65, 1.1), r, shade(g, 0.6), shade(g, 1.35), round_)


def leaflet(p, d, w, L, tint):
    """One leaf with two sides."""
    p, d = Vector(p), Vector(d).normalized()
    s = d.cross(Vector((0.15, 0.3, 1))).normalized() * w
    q = [p, p + d * L * 0.45 + s, p + d * L, p + d * L * 0.45 - s]
    M.mesh(q, [(0, 1, 2, 3), (3, 2, 1, 0)], "cloth", tint=[shade(tint, 0.7), tint, shade(tint, 1.25), tint])


# ================================================================ inside: the workshop

def workshop_wall(leaf, holes, rail, foot=(0.014, 0.026, 0.018), clear=0.0):
    """Green to breast height, honey pine above, and the coat rail between.
    foot: how thick the edge of the floor, the line above it and the skirting
    are. clear: how far the skirting stops from a hole, for the casing's feet."""
    x0, x1, _, _ = span(leaf)
    for a, b, c, d in pieces(x0, x1, 0.22, 2.74, holes):
        flat([(a, c), (b, c), (b, d), (a, d)], -0.005, "white_wood", tint="#26302a")
    lying_boards(x0, x1, 0.45, 1.95, holes, "white_wood", GREEN, 0.137)
    lying_boards(x0, x1, 1.95, 2.74, holes, "pine", HONEY, 0.131)
    for a, b in rail:
        run_x([(0, 1.862), (0.018, 1.862), (0.018, 1.944), (0.072, 1.944), (0.076, 1.952), (0.072, 1.968), (0, 1.968)], a, b, "pine", tint=RAIL_TINT)
    lo, line, up = foot
    for a, b, c, d in pieces(x0, x1, 0.22, 0.60, [(h[0] - clear, h[1] + clear, h[2], h[3]) for h in holes]):
        if d < 0.59:         # under the door only the edge of the floor
            run_x([(0, 0.22), (lo, 0.22), (lo, d)], a, b, "white_wood", tint=GREEN_DARK)
            continue
        run_x([(0, 0.22), (lo, 0.22), (lo, 0.425), (line, 0.434), (line, 0.446), (up, 0.450), (up, 0.552), (up - 0.008, 0.562), (0, 0.562)], a, b, "white_wood", tint=GREEN_DARK)
    edges(leaf, "#e2bd8e", ("falu_red", 0.9))


def peg(x, y=1.903):
    M.tube([(x, y - 0.004, 0.016), (x, y + 0.010, 0.078)], 0.0085, "pine", seg=4, tint="#b98f64", caps=False)
    M.ball(0.0160, (x, y + 0.012, 0.084), "pine", seg=6, rings=3, tint="#d8b080")


with inside("workshop_l"):
    dx, dw, d0, d1 = -DOOR_X, DOOR_W / 2, DOOR_Y, DOOR_Y + DOOR_H
    # A stout foot: the porch outside (part "porch" of the shell) reaches 18 mm
    # into this room with its deck and 30 mm with its snow, and shows indoors
    # when it swings out with the leaf.
    workshop_wall("workshop_l", [(dx - dw, dx + dw, d0, d1)], [(0.002, dx - dw - 0.105), (dx + dw + 0.105, 2.74)], foot=(0.024, 0.042, 0.034), clear=0.108)

    # ---- the front door from indoors: planks, ledges, a brace, honest iron
    with M.at((dx, d0, 0)):
        reveal(-dw, dw, 0, DOOR_H, -0.034, 0, "pine", tint=RAIL_TINT, sides="lrt")
        blue = "#5c9fae"         # the same door, but indoors it got the paler paint
        for sx in (-1, 1):       # dark behind the joints, but open where the pane is
            for sy in (-1, 1):
                edge = DOOR_H if sy > 0 else 0
                flat([(sx * 0.118, 1.36), (sx * dw, 1.36), (sx * dw, edge), (0, edge), (0, 1.36 + sy * 0.150)], -0.036, "white_wood", tint="#1a2c30")
        dia = lambda a, b: [(0, -b), (a, 0), (0, b), (-a, 0)]
        n = 6
        w = 2 * dw / n
        cy, wa, wb = 1.36, 0.118, 0.150
        for i in range(n):       # planks, cut round the diamond
            a, b = -dw + i * w + 0.0025, -dw + (i + 1) * w - 0.0025
            k = R.uniform(0.88, 1.0)
            full = [(a, 0), (b, 0), (b, DOOR_H), (a, DOOR_H)]
            if b < -wa - 0.03 or a > wa + 0.03:
                flat(full, -0.028, "white_wood", tint=shade(blue, k))
            else:                # above and below the slanted edges of the hole
                up, lo = [(a, cy), (b, cy), (b, DOOR_H), (a, DOOR_H)], [(a, 0), (b, 0), (b, cy), (a, cy)]
                for part, sy in ((up, 1), (lo, -1)):
                    for sx in (-1, 1):
                        p = clip(part, -sx, 0, 0)
                        p = clip(p, -sx / (wa + 0.012), -sy / (wb + 0.015), -1 - sy * cy / (wb + 0.015)) if p else p
                        if len(p) > 2:
                            flat(p, -0.028, "white_wood", tint=shade(blue, k))
        frame = [dia(wa + 0.040, wb + 0.050), dia(wa + 0.036, wb + 0.046), dia(wa + 0.002, wb + 0.003), dia(wa - 0.004, wb - 0.005)]
        v = [(x, y + cy, z) for q, z in zip(frame, (-0.028, -0.006, -0.006, GLASS_IN)) for x, y in q]
        M.mesh(v, [(r * 4 + j, r * 4 + (j + 1) % 4, r * 4 + 4 + (j + 1) % 4, r * 4 + 4 + j) for r in range(3) for j in range(4)], "white_wood")
        flat([(x, y + cy) for x, y in frame[3]], GLASS_IN + 0.004, "glass")
        for y in (0.20, 1.02, 1.74):
            bar(-dw + 0.03, dw - 0.03, y - 0.055, y + 0.055, -0.028, -0.004, "white_wood", bevel=0.005, grain="x", tint=blue)
        L, a = math.hypot(0.80, 0.71), math.degrees(math.atan2(0.71, 0.80))
        M.box((L - 0.02, 0.10, 0.020), (0, 0.61, -0.018), "white_wood", bevel=0.004, rot=(0, 0, -a), grain="x", tint=shade(blue, 0.93), skip="k")
        for y in (0.20, 1.74):   # strap hinges with leaf ends, on the hinge side
            p = [(dw + 0.004, 0.016), (dw - 0.26, 0.013), (dw - 0.40, 0.010), (dw - 0.43, 0.022), (dw - 0.49, 0.0)]
            plate([(q[0], y - q[1]) for q in p] + [(q[0], y + q[1]) for q in p[-2::-1]], -0.004, 0.002, "iron", grain="x")
            M.cyl(0.012, 0.062, (dw + 0.012, y, 0.004), "iron", seg=8)
            for q in (0.06, 0.17, 0.29):
                stud(0.0095, (dw - q, y, 0.002), "tin", tint="#6a6b70")
        # the bolt, shot home for the night; the lever and the key
        with M.at((-dw + 0.105, 1.155, -0.026)):
            M.box((0.185, 0.062, 0.005), (0, 0, 0.003), "tin", bevel=0, skip="k", tint="#5e5f66")
            M.tube([(-0.150, 0, 0.018), (0.075, 0, 0.018)], 0.0095, "tin", seg=8)
            for x in (-0.060, 0.060):
                M.box((0.018, 0.034, 0.030), (x, 0, 0.018), "tin", bevel=0, skip="k", tint="#5e5f66")
            M.tube([(0.018, 0, 0.018), (0.018, -0.010, 0.046)], 0.006, "tin", seg=6)
            M.ball(0.011, (0.018, -0.012, 0.052), "tin", seg=6, rings=4)
            M.box((0.034, 0.070, 0.034), (-0.148, 0, 0.030), "tin", bevel=0, skip="k", tint="#5e5f66")
        M.box((0.046, 0.165, 0.006), (-dw + 0.046, 0.868, -0.025), "brass", bevel=0, skip="k", tint=0.9)
        M.tube([(-dw + 0.046, 0.912, -0.025), (-dw + 0.046, 0.912, 0.018), (-dw + 0.068, 0.913, 0.028), (-dw + 0.150, 0.905, 0.026)], [0.009, 0.009, 0.0095, 0.007], "brass", seg=6)
        flat([(-dw + 0.046 + 0.006 * math.cos(k * 1.047), 0.828 + 0.006 * math.sin(k * 1.047)) for k in range(6)], -0.0215, "black_gloss")
        # plain casing, each side standing on a block
        for sx in (-1, 1):
            c = sx * (dw + 0.050)
            bar(c - 0.050, c + 0.050, 0.20, DOOR_H, 0, 0.024, "pine", tint=RAIL_TINT, bevel=0.004, skip="kb")
            bar(c - 0.057, c + 0.057, 0.05, 0.20, 0, 0.042, "pine", tint=RAIL_TINT, bevel=0.005, skip="kb")
        run_x([(0, DOOR_H), (0.028, DOOR_H), (0.028, DOOR_H + 0.105), (0.044, DOOR_H + 0.112), (0.044, DOOR_H + 0.128), (0, DOOR_H + 0.128)], -dw - 0.125, dw + 0.125, "pine", tint=RAIL_TINT)
        bar(-dw - 0.112, dw + 0.112, -0.03, 0.050, -0.03, 0.048, "pine_dark", tint=0.9, bevel=0.004)

        # a dog against the draught
        spine = [(-0.36, 0.105, 0.070), (-0.24, 0.103, 0.076), (-0.08, 0.099, 0.066), (0.10, 0.100, 0.074), (0.27, 0.104, 0.070), (0.36, 0.108, 0.064)]
        M.tube([(-0.415, 0.107, 0.067)] + spine + [(0.40, 0.112, 0.060)], [0.012, 0.050, 0.057, 0.055, 0.058, 0.056, 0.046, 0.012], "leaves_check", seg=10, tint="#e7c79c")
        M.tube([(0.39, 0.118, 0.060), (0.43, 0.150, 0.062), (0.445, 0.195, 0.066)], [0.014, 0.010, 0.004], "leaves_check", seg=6, tint="#e7c79c")
        with M.at((-0.40, 0.135, 0.078), (0, 6, 9)):
            M.ball(0.056, (0, 0, 0), "leaves_check", seg=9, rings=6, squash=0.92, tint="#e7c79c")
            M.lathe([(0, -0.090), (0.020, -0.084), (0.030, -0.060), (0.038, -0.020), (0.040, 0.0)], (-0.034, -0.012, 0.012), "leaves_check", seg=9, rot=(0, 0, -76), tint="#e7c79c")
            M.ball(0.0135, (-0.122, 0.006, 0.014), "black_gloss", seg=7, rings=5)
            for z in (-0.012, 0.046):
                M.ball(0.0075, (-0.038, 0.030, z), "black_gloss", seg=6, rings=4)
            for z, r in ((0.050, 14), (-0.046, -14)):
                with M.at((0.014, -0.022, z), (r, 0, 10), (0.027, 0.052, 0.010)):
                    M.ball(1, (0, 0, 0), "cloth", seg=7, rings=4, tint="#7a3d28")

    # ---- over the door: a horseshoe, points up so the luck stays in
    with M.at((dx + 0.03, 2.590, 0.006), (0, 0, 7)):
        arc = [math.radians(-242 + 304 * i / 12) for i in range(13)]
        v = []
        for a in arc:
            for r, z in ((0.052, 0), (0.054, 0.012), (0.080, 0.014), (0.084, 0.0)):
                v.append((math.cos(a) * r * 0.92, math.sin(a) * r * 1.08, z))
        M.mesh(v, [(i * 4 + j, i * 4 + j + 1, i * 4 + j + 5, i * 4 + j + 4) for i in range(12) for j in range(3)], "tin", tint="#8c8a8c")
        for k in (1.5, 3.2, 4.9, 7.1, 8.8, 10.5):
            a = math.radians(-242 + 304 * k / 12)
            M.box((0.007, 0.007, 0.004), (math.cos(a) * 0.063, math.sin(a) * 0.073, 0.0145), "black_gloss", bevel=0, rot=(0, 0, math.degrees(a)), skip="k")

    # ---- a big key by the door
    with M.at((0.122, 1.62, 0.012), (0, 0, -4)):
        M.cyl(0.004, 0.022, (0, 0.088, 0), "iron", seg=5, rot=(90, 0, 0))
        M.tube([(0.024 * math.sin(a), 0.066 + 0.024 * math.cos(a), 0.004) for a in [k * 0.7854 for k in range(9)]], 0.0048, "tin", seg=4, caps=False, tint="#6f6d6e")
        M.tube([(0, 0.044, 0.004), (0, -0.100, 0.004)], 0.0056, "tin", seg=5, tint="#6f6d6e")
        for y in (-0.092, -0.070):
            bar(0.002, 0.030, y - 0.006, y + 0.006, 0.001, 0.007, "tin", tint="#6f6d6e")

    # ---- the coat rail: cap, scarf, satchel
    for x in (1.62, 1.92, 2.22, 2.52):
        peg(x)
    with M.at((1.92, 1.835, 0.094), (62, 0, 6)):       # grandfather's cap, hung by its back
        n, prof = 8, ((0.010, 0.050), (0.062, 0.046), (0.108, 0.026), (0.116, 0.002), (0.094, -0.016))
        for k in range(n):       # eight wedges of tweed, and a button
            v = []
            for r, y in prof:
                for j in range(3):
                    a = 2 * math.pi * (k + j / 2) / n
                    puff = 1.045 if j == 1 else 1.0
                    v.append((math.sin(a) * r * puff, y + (0.004 if j == 1 else 0), math.cos(a) * r * puff * 1.06))
            M.mesh(v, [(i * 3 + j, i * 3 + j + 1, i * 3 + j + 4, i * 3 + j + 3)[::-1] for i in range(4) for j in range(2)], "cloth", tint="#b3a284" if k % 2 else "#94826a", smooth=True)
        M.ball(0.012, (0, 0.053, 0), "cloth", seg=7, rings=4, tint="#7a6a52", squash=0.7)
        M.sheet(lambda s, t: ((s - 0.5) * 0.205 * (1 - 0.38 * t), -0.012 - 0.022 * t - 0.012 * (2 * s - 1) ** 2, 0.090 + 0.082 * t - 0.070 * (2 * s - 1) ** 2), 6, 2, "cloth", tint="#5a4a38", two_sided=True, thick=0.006)
    stripes = ["#b8402a", "#f1e4c8", "#2f6a5a", "#f1e4c8", "#d99c2b", "#f1e4c8"]     # a scarf, doubled over its peg
    for x, L, z, lean in ((2.196, 0.80, 0.052, -0.02), (2.262, 0.66, 0.066, 0.03)):
        m = 14
        for i in range(m):
            t0, t1 = i / m, (i + 1) / m
            v = []
            for t in (t1, t0):
                wv = 0.050 + 0.014 * min(1, t * 4)
                for s in (-1, -0.3, 0.4, 1):
                    v.append((x + lean * t + s * wv, 1.925 - L * t, z - 0.006 + 0.012 * math.cos(s * 2.6 + t * 5) - 0.018 * t + (0.022 if t < 0.05 else 0)))
            M.mesh(v, [(k, k + 1, k + 5, k + 4) for k in range(3)], "cloth", tint=stripes[(i // 2) % 6], smooth=True)
        F = Needles()
        for k in range(9):
            F.add((x + lean + (k - 4) * 0.014, 1.927 - L, z - 0.018), (R.uniform(-0.12, 0.12), -1, 0.05), 0.050, 0.0042, "#e8d8b6", "#f1e4c8")
        F.make()
    with M.at((2.515, 1.585, 0.052), (0, 0, -3)):      # a canvas satchel
        M.tube([(-0.105, 0.085, 0), (-0.060, 0.230, 0.012), (0.004, 0.330, 0.030), (0.066, 0.230, 0.012), (0.105, 0.085, 0)], 0.0075, "cloth", seg=5, tint="#7a4a28", smooth_path=2, caps=False)
        M.cushion((0.25, 0.23, 0.085), (0, -0.02, 0), "cloth", puff=0.30, tint="#9a8f62", div=3)
        M.sheet(lambda s, t: ((s - 0.5) * 0.262, 0.094 - 0.135 * t - 0.018 * math.sin(math.pi * s), 0.040 + 0.012 * math.sin(math.pi * min(1, t * 0.9)) + 0.004 * math.sin(math.pi * s)), 6, 3, "cloth", tint="#8a7e52", two_sided=True, thick=0.004)
        for x in (-0.062, 0.062):
            bar(x - 0.011, x + 0.011, -0.085, 0.02, 0.046, 0.060, "cloth", tint="#7a4a28", bevel=0.003)
            M.box((0.026, 0.020, 0.005), (x, -0.050, 0.0615), "brass", bevel=0, skip="k")

    # ---- paper: how the house has grown, the month, the seeds, a drawing
    with M.at((1.505, 1.216, 0.006), (0, 0, 0.5)):       # it stands on the skirting: the first house of all is one room, right at the bottom
        M.box((0.151, 1.280, 0.008), (0, 0, 0), "white_wood", bevel=0, skip="kf", tint="#d8c69c")
        atlas(0.151, 1.280, (0, 0, 0.0042), (4, 4, 120, 1016), mat="leaves_in")
    M.tube([(1.600, 1.835, 0.014), (1.612, 1.70, 0.020), (1.606, 1.55, 0.016), (1.611, 1.486, 0.016)], 0.0018, "cloth", seg=3, tint="#e8d8b6", caps=False)     # the pencil on its string
    M.tube([(1.611, 1.490, 0.016), (1.617, 1.395, 0.018)], [0.0052, 0.0050], "yellow_gloss", seg=6)
    M.lathe([(0, -0.016), (0.005, 0)], (1.617, 1.395, 0.018), "pine", seg=6, tint=1.0)
    pinned(0.30, 0.42, (1.845, 1.725, 0.002), (132, 273, 200, 280), tilt=-0.8, curl=0.022)
    pinned(0.108, 0.155, (1.80, 1.235, 0.002), (340, 273, 100, 144), tilt=4, pin="brass")
    pinned(0.205, 0.144, (2.02, 1.225, 0.002), (340, 425, 196, 138), tilt=-3.5)
    pinned(0.118, 0.080, (1.995, 1.005, 0.002), (706, 424, 118, 80), tilt=2, pin="brass", curl=0.008)

    # ---- skates on a nail, waiting for the lake to carry
    stud(0.009, (2.44, 1.315, 0.004), "tin", tint="#77777c")
    for sx, y, tip in ((-1, 0.93, 13), (1, 0.885, -7)):
        x, z = 2.44 + sx * 0.068, 0.030 if sx < 0 else 0.052
        with M.at((x, y, z), (0, 0, -sx * 74 + tip)):
            boot = [(-0.052, 0.0), (0.066, 0.0), (0.086, 0.014), (0.080, 0.036), (0.046, 0.050), (0.016, 0.068), (0.012, 0.124), (-0.050, 0.130), (-0.056, 0.060)]
            leather = "#6b4028" if sx < 0 else "#75482e"
            plate(boot, -0.017, 0.017, "cloth", tint=leather)
            plate([(-0.056, -0.010), (0.080, -0.010), (0.086, 0.002), (-0.058, 0.002)], -0.013, 0.021, "walnut")
            plate([(-0.060, -0.040), (0.082, -0.040), (0.108, -0.030), (0.116, -0.012), (0.106, -0.014), (0.094, -0.026), (0.060, -0.028), (0.052, -0.010), (0.034, -0.010), (0.028, -0.028), (-0.020, -0.028), (-0.026, -0.010), (-0.046, -0.010), (-0.052, -0.028), (-0.062, -0.030)], 0.001, 0.005, "tin")
            for y_, e in ((0.113, 0.0128), (0.097, 0.0139), (0.081, 0.0150), (0.0655, 0.0205)):      # laced over the front edge of the boot
                bar(e - 0.021, e + 0.0025, y_ - 0.0022, y_ + 0.0022, -0.0195, 0.0195, "cloth", tint="#f1e4c8")
        M.tube([(2.44 + sx * 0.004, 1.316, 0.012), (2.44 + sx * 0.022, 1.20, 0.016), (x - sx * 0.030, y + 0.10, z + 0.014), (x - sx * 0.052, y + 0.030, z + 0.018)], 0.0026, "cloth", seg=3, tint="#f1e4c8", caps=False, smooth_path=2)

    # ---- on the rail: jam jars of nails, a toy boat, a candle end
    for x, k in ((1.50, 1.0), (1.585, 0.82)):
        M.cyl(0.026 * k, 0.062 * k, (x, 1.968 + 0.031 * k, 0.040), "tin", seg=9, tint="#a8b4b2", caps=False)
        M.cyl(0.027 * k, 0.012, (x, 1.968 + 0.066 * k, 0.040), "brass" if k == 1 else "red_gloss", seg=9)
    with M.at((2.36, 1.970, 0.040), (0, -14, 0)):
        M.mesh([(-0.090, 0.034, 0), (-0.058, 0.0, 0.014), (0.070, 0.0, 0.016), (0.082, 0.032, 0.024), (-0.02, 0.034, 0.028), (-0.058, 0.0, -0.014), (0.070, 0.0, -0.016), (0.082, 0.032, -0.024), (-0.02, 0.034, -0.028)],
               [(0, 1, 2, 3, 4), (0, 8, 7, 6, 5), (3, 2, 6, 7), (0, 4, 3, 7, 8)], "red_gloss", grain="x")
        M.tube([(0, 0.03, 0), (0.004, 0.170, 0)], [0.004, 0.003], "pine", seg=5)
        for q in ([(0.006, 0.045), (0.074, 0.050), (0.008, 0.160)], [(-0.004, 0.050), (-0.062, 0.050), (0.0, 0.140)]):
            flat(q, 0.001, "white_gloss", tint="#f4ead4")
            M.mesh([(x, y, -0.001) for x, y in q][::-1] if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, q[1:] + q[:1])) > 0 else [(x, y, -0.001) for x, y in q], [(0, 1, 2)], "white_gloss", tint="#f4ead4")


with inside("workshop_r"):
    cx, cy, W, H = -WIN_X, WIN_Y, WIN_W / 2, WIN_H / 2
    workshop_wall("workshop_r", [(cx - W, cx + W, cy - H, cy + H)], [(-2.74, cx - W - 0.10), (cx + W + 0.10, -0.002)])
    with M.at((cx, cy, 0)):
        reveal(-W, W, -H, H, GLASS_IN, 0, "white_wood", tint="#efe4cc")
        for i in (-1, 0, 1):
            c = i * 2 * W / 3
            sash_in(c - W / 3 + 0.008, c + W / 3 - 0.008, -H + 0.008, H - 0.008, "white_wood", None, 1, 1, stile=0.042)
            bar(c - W / 3 + 0.05, c + W / 3 - 0.05, 0.085, 0.107, GLASS_IN + 0.002, GLASS_IN + 0.022, "white_wood", skip="klr")
            M.tube([(c + W / 3 - 0.030, -0.08, GLASS_IN + 0.030), (c + W / 3 - 0.030, -0.075, GLASS_IN + 0.042), (c + W / 3 - 0.075, -0.082, GLASS_IN + 0.042)], 0.0045, "brass", seg=5)
        M.quad((WIN_W, WIN_H), (0, 0, GLASS_IN + 0.004), "glass")
        for sx in (-1, 1):
            bar(sx * (W + 0.050) - 0.050, sx * (W + 0.050) + 0.050, -H, H, 0, 0.024, "pine", tint=RAIL_TINT, bevel=0.004)
        run_x([(0, H), (0.028, H), (0.028, H + 0.100), (0.044, H + 0.108), (0.044, H + 0.122), (0, H + 0.122)], -W - 0.125, W + 0.125, "pine", tint=RAIL_TINT)
        # the deep sill
        run_x([(0, -H - 0.028), (0.112, -H - 0.028), (0.120, -H - 0.018), (0.120, -H - 0.006), (0.112, -H), (-0.03, -H + 0.001)], -W - 0.13, W + 0.13, "white_wood", tint="#efe4cc")
        run_x([(0, -H - 0.115), (0.018, -H - 0.115), (0.018, -H - 0.028), (0, -H - 0.028)], -W - 0.10, W + 0.10, "pine", tint=RAIL_TINT)
        # curtains on a rod with wooden rings
        M.tube([(-W - 0.15, H + 0.062, 0.066), (W + 0.15, H + 0.056, 0.066)], 0.0095, "pine", seg=7, tint="#a9764a")
        for sx in (-1, 1):
            M.ball(0.021, (sx * (W + 0.155), H + 0.059, 0.066), "pine", seg=7, rings=4, tint="#a9764a")
        zc = 0.062
        curtain(lambda t: -W - 0.105, lambda t: aside(t, -W + 0.155, -W + 0.44, -W + 0.25), -H - 0.075, H + 0.050, zc, "leaves_check", pleats=5, per=4, nv=6, width=0.90, amp=0.014)
        curtain(lambda t: aside(t, W - 0.185, W - 0.50, W - 0.29), lambda t: W + 0.105, -H - 0.085, H + 0.050, zc, "leaves_check", pleats=5, per=4, nv=6, width=0.95, amp=0.014)
        for sx, w in ((-1, 0.155), (1, 0.185)):         # tie-backs
            y = -H - 0.075 + (WIN_H + 0.125) * 0.30
            M.tube([(sx * (W + 0.10), y + 0.035, 0.030), (sx * (W + 0.02), y - 0.012, zc + 0.026), (sx * (W - w - 0.012), y + 0.004, zc + 0.012), (sx * (W - w + 0.01), y + 0.03, 0.030)], 0.0085, "cloth", seg=4, tint="#a92a1c", smooth_path=2, caps=False)
        # the sampler
        with M.at((0.01, H + 0.335, 0.010), (0, 0, -0.5)):
            atlas(1.335, 0.2365, (0, 0, 0.004), (132, 700, 880, 156), mat="leaves_in")
            for sy in (-1, 1):
                M.tube([(-0.69, sy * 0.124, 0.006), (0.69, sy * 0.124, 0.006)], 0.0085, "pine_dark", seg=6)
            M.tube([(-0.55, 0.128, 0.004), (0, 0.158, 0.004), (0.55, 0.128, 0.004)], 0.0022, "cloth", seg=3, tint="#8a6a3a", caps=False)

        # ---- seven small lights in the window: they are seen from the snow, too
        with M.at((0.02, -H, 0.055)):
            red = "#f4ecdc"
            M.box((0.62, 0.022, 0.070), (0, 0.011, 0), "white_gloss", bevel=0.004, tint=red, skip="b")
            for sx in (-1, 1):
                M.box((0.40, 0.024, 0.030), (sx * 0.145, 0.150, 0), "white_gloss", bevel=0.003, rot=(0, 0, -sx * 41), tint=red, grain="x")
            for k in range(-3, 4):
                x, y = k * 0.088, 0.278 - abs(k) * 0.0765
                M.lathe([(0.0165, 0.008), (0.019, 0.020), (0, 0.020)], (x, y, 0), "white_gloss", seg=6, tint=red)
                M.cyl(0.0085, 0.056, (x, y + 0.046, 0), "white_gloss", seg=6, tint="#fff4d8", caps=False)
                M.lathe([(0.0055, 0), (0.0110, 0.015), (0, 0.044)], (x, y + 0.074, 0), "bulb", seg=6)
            for sx in (-1, 1):
                M.lathe([(0.030, 0), (0.030, 0.008), (0, 0.008)], (sx * 0.16, 0.022, 0), "white_gloss", seg=8, tint=red)
        M.light("lamp", (0.02, -H + 0.26, 0.10), watts=2.6, color="#ffb868", radius=0.05)
        M.lights[-1].update(state="open", leaf="workshop_r")
        # and two plants that like the cold
        N = Needles()
        pot((-0.50, -H, 0.058), 0.044, 0.075)
        blades(N, (-0.50, -H + 0.066, 0.058), 17, 0.150, 0.0075, lean=0.55, round_=True)
        pot((0.545, -H, 0.056), 0.046, 0.080, tint="#d8cdb8")
        for k in range(6):
            a = k * 1.05 + 0.3
            top = Vector((0.545 + 0.045 * math.cos(a), -H + 0.135 + 0.022 * (k % 3), 0.056 + 0.034 * math.sin(a)))
            M.tube([(0.545, -H + 0.070, 0.056), tuple(top)], 0.0026, "cloth", seg=3, tint="#4d8a4c", caps=False)
            g = mixc("#5a9a58", "#2f6a3c", R.random())      # a round leaf, cupped, with two sides
            with M.at(tuple(top), (R.uniform(20, 70), R.uniform(-40, 40), R.uniform(-30, 30))):
                q = [(0, -0.004, 0)] + [(0.027 * math.cos(j * 1.0472), 0.004 * (j % 2), 0.027 * math.sin(j * 1.0472)) for j in range(6)]
                M.mesh(q, [f for j in range(6) for f in ((0, 1 + (j + 1) % 6, 1 + j), (0, 1 + j, 1 + (j + 1) % 6))], "cloth", tint=[shade(g, 0.6)] + [shade(g, 1.15)] * 6)
        for x, y, z in ((0.535, 0.215, 0.062), (0.575, 0.185, 0.075)):
            M.tube([(0.545, -H + 0.08, 0.056), (x, -H + y - 0.01, z)], 0.0026, "cloth", seg=3, tint="#6aa05c", caps=False)
            for _ in range(5):
                M.ball(0.0130, (x + R.uniform(-0.016, 0.016), -H + y + R.uniform(-0.010, 0.012), z + R.uniform(-0.012, 0.014)), "red_gloss", seg=5, rings=3, tint=R.uniform(0.75, 1.0))

        # ---- the plant shelf under the window
        sy = -H - 0.340
        run_x([(0, sy - 0.022), (0.135, sy - 0.022), (0.140, sy - 0.016), (0.140, sy - 0.004), (0.135, sy), (0, sy)], -W - 0.02, W - 0.02, "pine", tint=RAIL_TINT)
        for x in (-0.66, 0.02, 0.66):
            run_x([(0, sy - 0.140), (0.014, sy - 0.132), (0.020, sy - 0.085), (0.050, sy - 0.050), (0.105, sy - 0.036), (0.112, sy - 0.022), (0, sy - 0.022)], x - 0.011, x + 0.011, "pine", tint="#b98f64")
        pot((-0.66, sy, 0.070), 0.050, 0.082)             # a cactus with a flower
        M.lathe([(0.026, 0), (0.041, 0.030), (0.040, 0.075), (0.026, 0.108), (0, 0.118)], (-0.66, sy + 0.070, 0.070), "cloth", seg=9, tint="#4f8a58")
        for k in range(26):
            a, y = R.uniform(-1.6, 1.6), R.uniform(0.01, 0.10)
            r = 0.041 * math.sin(math.pi * (0.25 + 0.62 * y / 0.11))
            N.add((-0.66 + math.sin(a) * r, sy + 0.070 + y, 0.070 + math.cos(a) * r), (math.sin(a), 0.25, math.cos(a)), 0.012, 0.0009, "#f3ead0", "#f3ead0")
        for k in range(6):
            a = k * 1.047
            N.add((-0.66, sy + 0.186, 0.072), (math.cos(a), 0.7, math.sin(a)), 0.026, 0.006, "#e0556a", "#ffb0b8")
        with M.at((-0.50, sy, 0.068)):                     # seedlings in a tin
            M.lathe([(0.034, 0), (0.034, 0.080), (0.031, 0.080), (0.0305, 0.074)], (0, 0, 0), "tin", seg=9)
            M.cyl(0.0345, 0.044, (0, 0.040, 0), "white_gloss", seg=9, tint="#2f6a48", caps=False)
            M.lathe([(0.031, 0.074), (0, 0.077)], (0, 0, 0), "earth", seg=9)
        for k in range(6):
            x, z = -0.50 + R.uniform(-0.022, 0.022), 0.068 + R.uniform(-0.020, 0.020)
            h = R.uniform(0.035, 0.070)
            N.add((x, sy + 0.078, z), (R.uniform(-0.2, 0.2), 1, R.uniform(-0.1, 0.2)), h, 0.0018, "#9ac070", "#9ac070")
            for s in (-1, 1):
                leaflet((x, sy + 0.078 + h * 0.92, z), (s, 0.45, 0.2), 0.007, 0.024, "#7cb860")
        pot((-0.31, sy, 0.070), 0.056, 0.092, tint="#b65a36")      # mother-in-law's tongue
        blades(N, (-0.31, sy + 0.08, 0.070), 13, 0.24, 0.0105, lean=0.22, green=("#6a9a62", "#2c5a40"))
        with M.at((-0.115, sy, 0.070), (0, -24, 0)):        # a green watering can
            M.cyl(0.050, 0.092, (0, 0.046, 0), "green_gloss", r2=0.043, seg=11)
            M.tube([(0.040, 0.024, 0), (0.085, 0.060, 0), (0.118, 0.112, 0)], [0.012, 0.009, 0.007], "green_gloss", seg=6)
            M.lathe([(0.007, 0), (0.019, 0.016), (0, 0.019)], (0.117, 0.110, 0), "brass", seg=8, rot=(0, 0, -36))
            M.tube([(-0.044, 0.024, 0), (-0.088, 0.046, 0), (-0.082, 0.098, 0), (-0.040, 0.086, 0)], 0.0055, "green_gloss", seg=5, smooth_path=2)
            M.tube([(-0.034, 0.090, 0), (0.0, 0.130, 0), (0.034, 0.090, 0)], 0.0055, "green_gloss", seg=5, smooth_path=2)
        pot((0.17, sy, 0.068), 0.046, 0.078, tint="#d8cdb8")       # ivy, on its way down
        for q, (sx, L) in enumerate(((-1, 0.17), (0.6, 0.29), (1.3, 0.22))):
            p = Vector((0.17, sy + 0.084, 0.085))
            pts = [tuple(p)]
            m = int(L / 0.032)
            for i in range(m):
                p = p + Vector((sx * 0.022 * (1 if i < 2 else 0.35), 0.010 if i < 1 else -0.030, 0.030 if i < 2 else 0.001 * (-1) ** i))
                pts.append(tuple(p))
                leaflet(p, (R.uniform(-1, 1), R.uniform(-0.7, 0.3), 0.55), 0.013, 0.036, mixc("#4d8a4c", "#2a5a3c", R.random()))
            cord(pts, 0.0026, "cloth", tint="#6a5a34")
        for k in range(8):
            a = k * 0.8
            leaflet((0.17 + 0.02 * math.cos(a), sy + 0.085, 0.068 + 0.02 * math.sin(a)), (math.cos(a), 0.8, math.sin(a)), 0.014, 0.042, mixc("#4d8a4c", "#2a5a3c", R.random()))
        with M.at((0.36, sy, 0.070)):                      # a hyacinth in its glass
            M.lathe([(0.030, 0), (0.036, 0.010), (0.036, 0.052), (0.020, 0.072), (0.030, 0.092)], (0, 0, 0), "blue_gloss", seg=10)
            M.ball(0.025, (0, 0.096, 0), "cloth", seg=7, rings=5, tint="#8a4a5a")
            M.tube([(0, 0.10, 0), (0.004, 0.19, 0)], 0.005, "cloth", seg=5, tint="#5a9a58", caps=False)
            for k in range(26):
                a, y = k * 2.4, 0.145 + k * 0.0032
                r = 0.022 * (1 - 0.45 * k / 26)
                N.add((0.363 + math.cos(a) * r * 0.4, sy + y, 0.070 + math.sin(a) * r * 0.4), (math.cos(a), 0.35, math.sin(a)), r * 1.15, 0.0085, "#e8c8e0", "#fff2fa")
        blades(N, (0.36, sy + 0.105, 0.070), 6, 0.10, 0.006, lean=0.5)
        N.make()
        with M.at((0.53, sy + 0.038, 0.066), (0, 20, 0)):   # a ball of twine and a trowel
            M.ball(0.038, (0, 0, 0), "cloth", seg=8, rings=6, tint="#c9a35c")
            for k in range(2):
                M.tube([(0.0385 * math.cos(a), 0.0385 * math.sin(a) * math.cos(k), 0.0385 * math.sin(a) * math.sin(k)) for a in [q * 0.785 for q in range(9)]], 0.0022, "cloth", seg=3, tint="#a8803c", caps=False)
        for x, kind in ((-0.36, 0), (0.33, 1)):            # under the shelf, on nails
            M.tube([(x, sy - 0.040, 0.0), (x, sy - 0.036, 0.034)], 0.0035, "iron", seg=5)
            if kind == 0:
                M.tube([(x, sy - 0.036, 0.024), (x + 0.003, sy - 0.130, 0.018)], [0.009, 0.0075], "red_gloss", seg=6)
                M.tube([(x + 0.003, sy - 0.130, 0.018), (x + 0.004, sy - 0.160, 0.020)], 0.004, "tin", seg=5)
                plate([(x - 0.022, sy - 0.160), (x - 0.026, sy - 0.215), (x + 0.004, sy - 0.262), (x + 0.034, sy - 0.215), (x + 0.030, sy - 0.160)], 0.014, 0.018, "tin")
            else:
                for s in (-1, 1):                          # garden scissors
                    M.tube([(x + s * 0.004, sy - 0.036, 0.022), (x + s * 0.026, sy - 0.062, 0.020), (x + s * 0.022, sy - 0.096, 0.020), (x, sy - 0.118, 0.020)], 0.0044, "black_gloss", seg=4, smooth_path=2)
                    M.mesh([(x - s * 0.002, sy - 0.112, 0.021), (x - s * 0.016, sy - 0.125, 0.021), (x - s * 0.004, sy - 0.205, 0.021)], [(0, 1, 2) if s > 0 else (2, 1, 0)], "tin")

    # ---- a birch broom behind the hinge side, and a mirror by the door
    with M.at((-2.545, 0.66, 0.050), (0, 0, -2.2)):
        M.tube([(0, 0.20, 0), (0.004, 1.22, -0.008)], [0.0125, 0.0105], "pine", seg=7, tint="#d8b080")
        M.tube([(0.004, 1.06, -0.007), (0.004, 1.17, -0.008)], 0.0132, "red_gloss", seg=7, caps=False)
        B = Needles()
        for k in range(46):
            a = R.uniform(0, 6.283)
            q = R.uniform(0.15, 1)
            B.add((0.016 * math.cos(a) * q, 0.31, 0.016 * math.sin(a) * q), (math.cos(a) * 0.24 * q, -1, math.sin(a) * 0.15 * q), R.uniform(0.27, 0.36), 0.0038, "#6a4a30", "#a8805a")
        B.make()
        for y in (0.270, 0.292):
            M.tube([(0.030 * math.cos(a), y, 0.028 * math.sin(a)) for a in [k * 0.785 for k in range(9)]], 0.0044, "cloth", seg=3, tint="#d8c08a", caps=False)
        M.tube([(0.0045, 1.20, 0.004), (0.016, 1.262, 0.006), (0.0, 1.272, 0.0), (-0.008, 1.255, 0.006), (0.0045, 1.20, 0.006)], 0.0024, "cloth", seg=3, tint="#a92a1c", caps=False)
    peg(-2.545), peg(-2.36)
    with M.at((-0.245, 1.52, 0.012), (0, 0, 1.5)):          # a round mirror, a little blind
        M.lathe([(0.132, 0), (0.130, 0.012), (0.114, 0.025), (0.098, 0.014)], (0, 0, 0), "pine_dark", seg=20, rot=(90, 0, 0))
        M.lathe([(0.099, 0.012), (0, 0.012)], (0, 0, 0), "tin", seg=20, rot=(90, 0, 0), tint="#eef4f4")
    # ---- the mouse's side of its front door
    with M.at((-0.235, 0.452, 0.018)):
        hole = [(-0.040, 0), (0.040, 0)] + [(0.040 * math.cos(math.pi * i / 6), 0.050 + 0.040 * math.sin(math.pi * i / 6)) for i in range(7)]
        flat(hole, 0.0012, "black_gloss", tint=0.35)
        with M.at((0.052, 0.0, 0.020), (0, -38, 0)):        # she is just coming home
            M.lathe([(0.017, 0), (0.0185, 0.010), (0.015, 0.030), (0.008, 0.043), (0, 0.046)], (0, 0, 0), "cloth", seg=9, tint="#9a948c")
            M.lathe([(0, -0.016), (0.0115, -0.008), (0.0125, 0.002), (0.008, 0.014), (0.0, 0.024)], (0, 0.049, 0.004), "cloth", seg=8, rot=(80, 0, 0), tint="#a8a29a")
            for s in (-1, 1):
                M.ball(0.0085, (s * 0.0105, 0.061, -0.001), "cloth", seg=7, rings=4, squash=0.35, rot=(90, 0, 0), tint="#e0a8a0")
                M.ball(0.0018, (s * 0.0055, 0.053, 0.0155), "black_gloss", seg=5, rings=3)
            M.ball(0.0022, (0, 0.0485, 0.028), "red_gloss", seg=5, rings=3)
            M.lathe([(0.0175, 0.022), (0.0185, 0.027), (0.0155, 0.031)], (0, 0, 0), "red_gloss", seg=9)
            M.tube([(0, 0.004, -0.014), (0.018, 0.006, -0.026), (0.042, 0.010, -0.022), (0.058, 0.004, -0.030)], [0.0026, 0.0022, 0.0018, 0.0010], "cloth", seg=4, tint="#e0a8a0")


# ================================================================ inside: the surfing room

if os.path.exists(os.path.join(TEX, "surf_paper.webp")):
    PAPER = M.material("surf_paper", c="surf_paper", n="plaster", color="#ffffff", rough=1.0, tile=(1.3, 1.3))      # the room's own
    PAPER_TINT = None
else:
    PAPER, PAPER_TINT = "plaster", "#d9705c"
DADO = 3.90


def surf_wall(leaf, holes, sills):
    """The sitting room's wall, carried on: skirting, panels, rail, paper, crown."""
    x0, x1, _, _ = span(leaf)
    for a, b, c, d in pieces(x0, x1, DADO - 0.03, 6.50, holes):
        v = [(a, c, 0), (b, c, 0), (b, d, 0), (a, d, 0)]
        M.mesh(v, [(0, 1, 2, 3)], PAPER, uvs=[[((p[0] + 0.71) / 1.3, (p[1] - 0.55) / 1.3) for p in v]] if PAPER_TINT is None else None, tint=PAPER_TINT)
    # the sawn edge of the floor below, bottle green under an ivory bead
    run_x([(0, 2.78), (0.012, 2.78), (0.012, 2.915), (0.024, 2.920), (0.024, 2.940), (0.010, 2.950), (0, 2.950)], x0, x1, "white_gloss", tint=BOTTLE)
    low = [(a, b, 0, 3.95) for a, b in sills]
    for a, b, c, d in pieces(x0, x1, 2.95, DADO, low):
        flat([(a, 2.95), (b, 2.95), (b, DADO), (a, DADO)], 0.001, "white_gloss", tint=CREAM)
        run_x([(0, 2.95), (0.026, 2.95), (0.026, 3.055), (0.020, 3.070), (0.012, 3.078), (0.010, 3.096), (0, 3.100)], a, b, "white_gloss", tint=BONE)
        n = max(1, round((b - a) / 0.56))
        for i in range(n):
            w = (b - a) / n
            frame_around(w - 0.20, 0.54, (a + (i + 0.5) * w, 3.475, 0.001), [(0.0, 0.010), (0.028, 0.003), (0.034, 0.018), (0.046, 0.020), (0.052, 0.014), (0.052, 0.0)], "white_gloss", CREAM)
            flat([(a + (i + 0.5) * w - (w - 0.20) / 2, 3.205), (a + (i + 0.5) * w + (w - 0.20) / 2, 3.205), (a + (i + 0.5) * w + (w - 0.20) / 2, 3.745), (a + (i + 0.5) * w - (w - 0.20) / 2, 3.745)], 0.011, "white_gloss", tint=shade(CREAM, 0.98))
        o = DADO - 0.062
        run_x([(0, o), (0.014, o), (0.018, o + 0.014), (0.032, o + 0.024), (0.035, o + 0.040), (0.048, o + 0.046), (0.048, o + 0.060), (0.040, o + 0.067), (0, o + 0.067)], a, b, "white_gloss", tint=CREAM)
    c = 6.63
    run_x([(0, c - 0.165), (0.012, c - 0.165), (0.016, c - 0.150), (0.030, c - 0.146), (0.035, c - 0.126), (0.050, c - 0.100), (0.074, c - 0.068), (0.102, c - 0.046), (0.112, c - 0.018), (0.112, c), (0, c)], x0, x1, "white_gloss", tint=IVORY)
    edges(leaf, "#e9cda2", ("white_gloss", shade(IVORY, 0.8)))


def shell_spiral(at, r, tint, rot=(0, 0, 0)):
    """A sea snail: a cone in turns."""
    prof, t = [(0, 0)], []
    for k in range(5):
        q = 1 - k / 5.2
        prof += [(r * q, r * 2.3 * (k + 0.35) / 5), (r * q * 0.78, r * 2.3 * (k + 1) / 5)]
    prof += [(0, r * 2.42)]
    M.lathe(prof, at, "white_gloss", seg=8, rot=rot, tint=[shade(tint, 0.75 + 0.35 * (i % 2)) for i in range(len(prof))])


with inside("surf_l"):
    x0, x1 = -0.548, 3.04
    y0, y1 = TALL_Y, TALL_Y + TALL_H
    wins = [(-c, TALL_W / 2) for c in TALL]
    surf_wall("surf_l", [(c - w, c + w, y0, y1) for c, w in wins], [(c - w - 0.085, c + w + 0.085) for c, w in wins])
    for i, (c, w) in enumerate(wins):
        with M.at((c, 0, 0)):
            # below the sill: a panel of its own
            flat([(-w - 0.085, 2.95), (w + 0.085, 2.95), (w + 0.085, y0), (-w - 0.085, y0)], 0.001, "white_gloss", tint=CREAM)
            run_x([(0, 2.95), (0.026, 2.95), (0.026, 3.055), (0.020, 3.070), (0.012, 3.078), (0.010, 3.096), (0, 3.100)], -w - 0.085, w + 0.085, "white_gloss", tint=BONE)
            frame_around(2 * w - 0.10, 0.36, (0, 3.375, 0.001), [(0.0, 0.010), (0.028, 0.003), (0.034, 0.018), (0.046, 0.020), (0.052, 0.0)], "white_gloss", CREAM)
            reveal(-w, w, y0, y1, GLASS_IN, 0, "white_gloss", tint=IVORY)
            for sx in (-1, 1):
                a, b = sorted((sx * 0.004, sx * (w - 0.006)))
                sash_in(a, b, y0 + 0.006, y1 - 0.006, "white_gloss", IVORY, 1, 4, stile=0.034)
            M.quad((2 * w, TALL_H), (0, (y0 + y1) / 2, GLASS_IN + 0.004), "glass")
            M.tube([(0.018, y0 + 0.80, GLASS_IN + 0.030), (0.018, y0 + 0.80, GLASS_IN + 0.046), (0.018, y0 + 0.74, GLASS_IN + 0.046)], 0.005, "brass", seg=5)
            for sx in (-1, 1):   # casing
                q = sx * (w + 0.043)
                run_y([(q - 0.043, 0), (q - 0.043, 0.016), (q - 0.034, 0.024), (q - 0.014, 0.024), (q - 0.010, 0.018), (q + 0.010, 0.018), (q + 0.014, 0.024), (q + 0.034, 0.024), (q + 0.043, 0.016), (q + 0.043, 0)], y0, y1, "white_gloss", tint=CREAM)
            run_x([(0, y1), (0.024, y1), (0.024, y1 + 0.075), (0.044, y1 + 0.090), (0.052, y1 + 0.108), (0.052, y1 + 0.120), (0, y1 + 0.120)], -w - 0.115, w + 0.115, "white_gloss", tint=CREAM)
            run_x([(0, y0 - 0.026), (0.100, y0 - 0.026), (0.108, y0 - 0.016), (0.108, y0 - 0.006), (0.100, y0), (-0.03, y0 + 0.001)], -w - 0.12, w + 0.12, "white_gloss", tint=IVORY)
            run_x([(0, y0 - 0.085), (0.016, y0 - 0.085), (0.016, y0 - 0.026), (0, y0 - 0.026)], -w - 0.085, w + 0.085, "white_gloss", tint=CREAM)
            # light curtains on a brass rod
            yr = y1 + 0.165
            M.tube([(-w - 0.20, yr, 0.066), (w + 0.20, yr, 0.066)], 0.0075, "brass", seg=7)
            for sx in (-1, 1):
                M.ball(0.0175, (sx * (w + 0.205), yr, 0.066), "brass", seg=6, rings=3)
                M.tube([(sx * (w + 0.165), yr, 0.0), (sx * (w + 0.165), yr, 0.066)], 0.005, "brass", seg=5)
            for sx in (-1, 1):
                if (i, sx) == (0, -1):
                    continue
                k = 0.46 if sx > 0 else 0.40
                e = lambda t, k=k: k * (0.30 + 0.70 * max(0.0, (t - 0.34) / 0.66) ** 1.5) if t > 0.34 else k * (0.30 + 0.34 * (1 - t / 0.34))
                L_, R_ = (lambda t, e=e: w + 0.17 - e(t), lambda t: w + 0.17) if sx > 0 else (lambda t: -w - 0.17, lambda t, e=e: -w - 0.17 + e(t))
                curtain(L_, R_, 3.60, yr - 0.004, 0.062, "cloth", pleats=5, per=4, nv=6, tint="#fffaf0", width=0.8, amp=0.012)
                y = 3.60 + (yr - 3.60) * 0.34
                M.tube([(sx * (w + 0.18), y + 0.05, 0.02), (sx * (w + 0.12), y + 0.004, 0.092), (sx * (w + 0.17 - k * 0.30), y + 0.012, 0.084), (sx * (w + 0.19 - k * 0.30), y + 0.04, 0.03)], 0.0090, "cloth", seg=4, tint="#d4614c", smooth_path=2, caps=False)

    # ---- a paper star in the one window ...
    c = wins[0][0]
    with M.at((c - 0.085, y0 + 1.22, -0.004), (0, 9, 6)):
        n = 7
        tri = lambda a, b, c_, m: M.mesh([a, b, c_], [(0, 1, 2)], m)
        for k in range(n):
            a, b0, b1 = (2 * math.pi * k / n, 2 * math.pi * (k - 0.5) / n, 2 * math.pi * (k + 0.5) / n)
            tip = (0.185 * math.sin(a), 0.185 * math.cos(a), 0)
            v0, v1 = [(0.070 * math.sin(q), 0.070 * math.cos(q), 0) for q in (b0, b1)]
            for s in (1, -1):
                hub = (0, 0, s * 0.052)
                p = [(hub, v0, tip, "leaves_star"), (hub, tip, v1, "leaves_amber")]
                for A, B, C_, m in p:
                    tri(*((A, C_, B) if s > 0 else (A, B, C_)), m)
        M.tube([(0, 0.18, 0), (0.004, 0.52, 0)], 0.0025, "cloth", seg=3, tint="#5a4030", caps=False)
    M.light("lamp", (c - 0.085, y0 + 1.22, 0.19), watts=1.1, color="#ff9a50", radius=0.10)
    M.lights[-1].update(state="open", leaf="surf_l")
    # ---- ... and a palm in the other, with its nose against the frost
    c = wins[1][0]
    with M.at((c + 0.03, y0, 0.045)):
        M.lathe([(0.052, 0), (0.064, 0.050), (0.070, 0.095), (0.078, 0.098), (0.080, 0.118), (0.070, 0.118), (0.066, 0.104), (0, 0.104)], (0, 0, 0), "blue_gloss", seg=10, tint=["#ffffff"] * 6 + ["#3a261a"] * 2)
        P = Needles()
        for k, (lean, length, fall) in enumerate(((-64, 0.52, 0.30), (-40, 0.74, 0.34), (-19, 0.92, 0.36), (8, 1.00, 0.40), (27, 0.84, 0.36), (49, 0.66, 0.34), (70, 0.46, 0.26))):
            q, m = math.radians(lean), 6
            pts = [Vector((math.sin(q) * length * t * (0.55 + 0.45 * t), 0.10 + math.cos(q) * length * t - fall * t**2.6, 0.016 * ((k * 3) % 5) * t)) for t in [i / m for i in range(m + 1)]]
            cord([tuple(p) for p in pts], 0.0045, "cloth", tint="#7aa45a")
            for i in range(4, 17):
                t = i / 16
                f = min(m - 0.001, t * m)
                p = pts[int(f)].lerp(pts[int(f) + 1], f - int(f))
                d = (pts[int(f) + 1] - pts[int(f)]).normalized()
                w = Vector((-d.y, d.x, 0))
                L = 0.215 * math.sin(math.pi * (0.16 + 0.70 * (t - 0.25) / 0.75)) * (0.75 + 0.3 * length)
                for sgn in (-1, 1):
                    g = mixc("#7cc268", "#2f7d4a", R.random())
                    P.add(p, d * 0.70 + w * sgn * 0.62 + Vector((0, -0.42, R.uniform(-0.10, 0.20))), L * R.uniform(0.85, 1.1), 0.0105, shade(g, 0.6), shade(g, 1.25), round_=True)
        P.make()

    # ---- the telephone between the windows
    with M.at((1.165, 4.60, 0), (0, 0, 0)):
        M.box((0.215, 0.315, 0.018), (0, 0, 0.009), "walnut", bevel=0.005, skip="k", tint=1.0)
        M.box((0.165, 0.225, 0.070), (0, -0.018, 0.050), "black_gloss", bevel=0.016, seg=2, skip="k", tint=1.0)
        M.lathe([(0.055, 0), (0.055, 0.007), (0.051, 0.010)], (0, -0.030, 0.084), "brass", seg=18, rot=(90, 0, 0))
        with M.at((0, -0.030, 0.0945)):
            n, r = 18, 0.0515
            u = lambda x, y: ((864 + 50 + x / r * 49) / 1024, 1 - (180 + 50 - y / r * 49) / 1024)
            p = [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n)]
            M.mesh([(x, y, 0) for x, y in p], [tuple(range(n))], "leaves_in", uvs=[[u(x, y) for x, y in p]])
        for sx in (-1, 1):       # cradle
            M.tube([(sx * 0.052, 0.085, 0.060), (sx * 0.056, 0.118, 0.070), (sx * 0.056, 0.126, 0.092)], 0.007, "brass", seg=6)
            M.ball(0.024, (sx * 0.048, 0.137, 0.022), "brass", seg=8, rings=4, squash=0.8)        # bells
        M.tube([(-0.105, 0.116, 0.086), (-0.070, 0.141, 0.086), (0, 0.150, 0.086), (0.070, 0.141, 0.086), (0.105, 0.116, 0.086)], [0.013, 0.0125, 0.0115, 0.0125, 0.013], "black_gloss", seg=8, smooth_path=2)
        for sx in (-1, 1):
            M.lathe([(0, -0.030), (0.029, -0.028), (0.031, -0.018), (0.018, 0.002), (0, 0.008)], (sx * 0.106, 0.112, 0.086), "black_gloss", seg=10, rot=(0, 0, sx * 22))
        coil = []                # the cord has been pulled by many hands
        for i in range(37):
            t = i / 36
            bx = -0.106 - 0.055 * math.sin(math.pi * t) + 0.050 * t
            by = 0.088 - 0.40 * math.sin(math.pi * t * 0.92) ** 0.9 - 0.13 * t
            a = i * 1.62
            coil.append((bx + 0.0095 * math.cos(a), by, 0.060 - 0.02 * t + 0.0095 * math.sin(a)))
        cord(coil, 0.0032, "cloth", tint="#8a5630")
    pinned(0.100, 0.136, (1.385, 4.72, 0.002), (448, 273, 88, 120), tilt=-3, curl=0.018)
    pinned(0.142, 0.096, (1.06, 5.18, 0.002), (706, 338, 118, 80), tilt=-5, pin="brass", curl=0.010)
    pinned(0.142, 0.096, (1.235, 5.275, 0.002), (830, 338, 118, 80), tilt=4, curl=0.010)
    pinned(0.142, 0.096, (1.23, 5.105, 0.0035), (548, 424, 118, 80), tilt=-1.5, pin="brass", curl=0.010)
    pinned(0.142, 0.096, (1.085, 5.045, 0.003), (548, 338, 118, 80), tilt=7, curl=0.010)
    pinned(0.142, 0.096, (1.165, 4.955, 0.004), (830, 424, 118, 80), tilt=-4, pin="brass", curl=0.012)
    # ---- photographs
    framed(0.350, 0.252, (-0.304, 5.06, 0), (788, 4, 232, 167), "walnut", b=0.034, tilt=-1.4)
    framed(0.205, 0.205, (-0.300, 4.62, 0), (548, 180, 150, 150), "brass", b=0.018, tilt=1.8, mount=0.018)
    framed(0.372, 0.270, (2.735, 4.92, 0), (548, 4, 232, 168), "walnut", b=0.030, tilt=1.1, tint="#c9a37a", mount=0.022)
    # ---- signal flags under the cornice. Read by a sailor, they say LEKSTUGA
    y_, b_, r_, w_, k_ = "#f2b632", "#2456a0", "#c9301c", "#fbf4e2", "#1d1b1c"
    quarter = lambda a, b: [(0, 0.5, 0, 0.5, b), (0.5, 1, 0, 0.5, a), (0, 0.5, 0.5, 1, a), (0.5, 1, 0.5, 1, b)]
    bars = lambda *c: [(i / len(c), (i + 1) / len(c), 0, 1, q) for i, q in enumerate(c)]
    code = [quarter(y_, k_), [(0, 1, 0, 0.5, r_), (0, 1, 0.5, 1, b_)], bars(y_, b_),
            [(0, 1, 0, 0.3, w_), (0, 1, 0.7, 1, w_), (0, 0.3, 0.3, 0.7, w_), (0.7, 1, 0.3, 0.7, w_), (0.3, 0.7, 0.3, 0.7, b_)],
            bars(r_, w_, b_), quarter(r_, w_), bars(y_, b_, y_, b_, y_, b_), bars(w_, b_)]
    sag = lambda x: 6.375 - 0.115 * math.sin(math.pi * ((x + 0.50) / 1.74 % 1.0))
    cord([(-0.50 + 3.48 * i / 16, sag(-0.50 + 3.48 * i / 16 + 1e-6), 0.030) for i in range(17)], 0.0048, "cloth", tint="#efe4c4")
    for i, flag in enumerate(code):
        fx, W_, H_ = -0.36 + 0.415 * i, 0.185, 0.150
        slope = math.degrees(math.atan2(sag(fx + W_) - sag(fx), W_))
        with M.at((fx, sag(fx), 0.031), (0, 0, slope * 0.8)):
            for a, b, c0, d0, col in flag:
                pt = lambda s, t: (s * W_ - (0.030 * (1 - abs(2 * t - 1)) * (s > 0.99) if i == 7 else 0), -H_ + t * H_ - 0.002, 0.010 * math.sin(s * 5 + i) * (1.2 - t))
                M.mesh([pt(a, c0), pt(b, c0), pt(b, (c0 + d0) / 2), pt(b, d0), pt(a, d0), pt(a, (c0 + d0) / 2)], [(0, 1, 2, 5), (5, 2, 3, 4)], "cloth", tint=col)
    for x in (-0.50, 1.24, 2.98):
        stud(0.010, (x, 6.376, 0.030), "brass")


with inside("surf_r"):
    x0, x1 = -4.14, -0.552
    c, W = -FD_X, FD_W / 2
    surf_wall("surf_r", [(c - W, c + W, 2.95, FD_TOP)], [(c - W - 0.10, c + W + 0.10)])
    with M.at((c, 0, 0)):
        reveal(-W, W, FD_Y - 0.05, FD_TOP, GLASS_IN, 0, "white_gloss", tint=IVORY, sides="lrt")
        # a step up over the threshold, wet
        run_x([(0, 2.95), (0.060, 2.95), (0.060, FD_Y - 0.035), (0.070, FD_Y - 0.026), (0.070, FD_Y - 0.008), (0.060, FD_Y), (GLASS_IN, FD_Y + 0.004)], -W - 0.10, W + 0.10, "white_gloss", tint=BONE)
        # the arch, from this side
        n = 20
        ya = FD_ARCH + 0.05
        arc = [(FD_R * math.cos(math.pi * i / n), ya + FD_R * math.sin(math.pi * i / n)) for i in range(n + 1)]
        rim = []
        for x, y in arc:
            k = min(W / max(abs(x), 1e-6), (FD_TOP - ya) / max(y - ya, 1e-6))
            rim.append((x * k, ya + (y - ya) * k))
        z = GLASS_IN + 0.028
        v = [(x, y, z) for x, y in arc] + [(x, y, z) for x, y in rim]
        M.mesh(v, [(i, n + 1 + i, n + 2 + i, i + 1) for i in range(n)], "white_gloss", tint=IVORY)
        prof = [(-0.030, GLASS_IN + 0.004), (-0.030, z - 0.004), (-0.020, z + 0.006), (0.0, z + 0.006), (0.006, z)]
        v = [((FD_R + r) * math.cos(a), ya + (FD_R + r) * math.sin(a), zz) for a in [math.pi * i / n for i in range(n + 1)] for r, zz in prof]
        q = len(prof)
        M.mesh(v, [(i * q + j, i * q + j + 1, (i + 1) * q + j + 1, (i + 1) * q + j) for i in range(n) for j in range(q - 1)], "white_gloss", tint=IVORY, smooth=True)
        for a in (36, 72, 108, 144):
            q = math.radians(a)
            M.box((0.38, 0.018, 0.020), (math.cos(q) * 0.385, ya + math.sin(q) * 0.385, GLASS_IN + 0.014), "white_gloss", bevel=0, rot=(0, 0, a), skip="k", tint=IVORY)
        M.tube([(0.20 * math.cos(math.pi * i / 10), ya + 0.20 * math.sin(math.pi * i / 10), GLASS_IN + 0.014) for i in range(11)], 0.011, "white_gloss", seg=4, caps=False, tint=IVORY)
        bar(-W, W, FD_ARCH - 0.02, ya + 0.012, GLASS_IN, 0.008, "white_gloss", bevel=0.004, tint=IVORY)
        for sx in (-1, 1):
            a, b = sorted((sx * 0.004, sx * (W - 0.006)))
            sash_in(a, b, FD_Y + 0.50, FD_ARCH - 0.02, "white_gloss", IVORY, 2, 4, stile=0.056)
            bar(a, b, FD_Y + 0.004, FD_Y + 0.50, GLASS_IN, GLASS_IN + 0.030, "white_gloss", tint=IVORY, skip="klr")
            frame_around(b - a - 0.19, 0.30, ((a + b) / 2, FD_Y + 0.25, GLASS_IN + 0.030), [(0.0, 0.004), (0.022, -0.004), (0.028, 0.010), (0.040, 0.010), (0.044, 0.0)], "white_gloss", CREAM)
        M.quad((FD_W, FD_TOP - FD_Y - 0.5), (0, (FD_TOP + FD_Y + 0.5) / 2, GLASS_IN + 0.004), "glass")
        # an old espagnolette: one long bolt from top to bottom
        M.tube([(-0.020, FD_Y + 0.05, GLASS_IN + 0.037), (-0.020, FD_ARCH - 0.05, GLASS_IN + 0.037)], 0.0065, "brass", seg=6)
        for y in (FD_Y + 0.12, 3.78, 4.48, FD_ARCH - 0.14):
            M.box((0.034, 0.022, 0.018), (-0.020, y, GLASS_IN + 0.037), "brass", bevel=0, skip="k")
        M.tube([(-0.020, 4.08, GLASS_IN + 0.046), (-0.020, 4.08, GLASS_IN + 0.064), (0.080, 4.070, GLASS_IN + 0.066)], [0.009, 0.008, 0.007], "brass", seg=6)
        # casing and a shell for the keystone, on this side too
        for sx in (-1, 1):
            q = sx * (W + 0.050)
            run_y([(q - 0.050, 0), (q - 0.050, 0.018), (q - 0.040, 0.027), (q - 0.018, 0.027), (q - 0.013, 0.020), (q + 0.013, 0.020), (q + 0.018, 0.027), (q + 0.040, 0.027), (q + 0.050, 0.018), (q + 0.050, 0)], FD_Y, FD_TOP, "white_gloss", tint=CREAM)
        run_x([(0, FD_TOP), (0.027, FD_TOP), (0.027, FD_TOP + 0.085), (0.050, FD_TOP + 0.102), (0.060, FD_TOP + 0.122), (0.060, FD_TOP + 0.136), (0, FD_TOP + 0.136)], -W - 0.135, W + 0.135, "white_gloss", tint=CREAM)
        # an oar over the door
        with M.at((0.02, 6.285, 0.040), (0, 0, 1.6)):
            M.tube([(-0.92, 0, 0), (0.46, 0, 0)], [0.017, 0.0145], "pine", seg=8, tint="#d8a878")
            M.ball(0.024, (-0.93, 0, 0), "pine", seg=8, rings=6, tint="#c9955c")
            bl = [(0.44, -0.015), (0.52, -0.046), (0.66, -0.066), (0.90, -0.070), (0.965, -0.052), (0.985, 0.0), (0.965, 0.052), (0.90, 0.070), (0.66, 0.066), (0.52, 0.046), (0.44, 0.015)]
            plate(bl, -0.008, 0.008, "white_gloss", tint="#f4ecdc", grain="x")
            for a, b, col in ((0.60, 0.665, "#2f7f80"), (0.70, 0.765, "#d4614c"), (0.80, 0.865, "#2f7f80")):
                p = clip(clip(bl, -1, 0, -a), 1, 0, b)
                flat(p, 0.0088, "white_gloss", tint=col)
            M.tube([(-0.30, -0.0, 0), (-0.22, 0, 0)], 0.0195, "cloth", seg=8, tint="#7a4a28", caps=False)
            for x in (-0.62, 0.30):
                M.tube([(x, -0.05, -0.036), (x, -0.030, 0.006), (x, -0.005, 0.026), (x, 0.012, 0.020)], 0.0055, "brass", seg=4)

    # ---- the great wave, in the good frame, and the shells under it
    framed(0.700, 0.448, (-1.075, 5.235, 0), (132, 4, 408, 261), "walnut", b=0.052, tilt=-0.7, tint="#b98a5c")
    M.box((0.17, 0.034, 0.004), (-1.075, 4.945, 0.030), "brass", bevel=0, skip="k")
    with M.at((-1.075, 4.44, 0)):
        run_x([(0, -0.022), (0.128, -0.022), (0.134, -0.016), (0.134, -0.004), (0.128, 0.0), (0, 0.0)], -0.40, 0.40, "white_gloss", tint=IVORY)
        for x in (-0.30, 0.30):
            run_x([(0, -0.130), (0.012, -0.122), (0.018, -0.080), (0.048, -0.048), (0.098, -0.036), (0.104, -0.022), (0, -0.022)], x - 0.011, x + 0.011, "white_gloss", tint=CREAM)
        plate([(-0.385, 0.0), (0.385, 0.0)] + [(0.385 - 0.77 * i / 18, 0.150 + 0.042 * abs(math.sin(3 * math.pi * i / 18)) ** 0.7) for i in range(19)], 0.0, 0.010, "white_gloss", tint="#bcd8d2", grain="x")
        scallop(0.112, (-0.295, 0.004, 0.044), "white_gloss", ribs=8, per=3, nv=3, dome=0.036, rib=0.005, rot=(-12, 8, 4), tint="#ee8f76")
        shell_spiral((-0.165, 0.034, 0.070), 0.036, "#e8b070", rot=(0, 0, 78))
        scallop(0.066, (-0.118, 0.003, 0.082), "white_gloss", ribs=6, per=3, nv=3, dome=0.024, rib=0.004, rot=(-14, -16, -8), tint="#fbe9c8")
        with M.at((0.075, 0.046, 0.066)):                  # a ship in a bottle
            M.lathe([(0, -0.118), (0.036, -0.116), (0.042, -0.106), (0.042, 0.030), (0.034, 0.056), (0.015, 0.078), (0.013, 0.118), (0.017, 0.122)], (0, 0, 0), "glass", seg=12, rot=(0, 0, -90))
            M.cyl(0.0125, 0.022, (0.124, 0, 0), "pine", seg=8, rot=(0, 0, 90), tint="#c9955c")
            M.box((0.150, 0.010, 0.050), (-0.034, -0.032, 0), "blue_gloss", bevel=0.003, tint="#a8e0e0")
            plate([(-0.075, -0.026), (0.005, -0.026), (0.018, -0.012), (-0.082, -0.012)], -0.007, 0.007, "red_gloss", grain="x")
            for q in ([(-0.066, -0.008), (-0.036, -0.008), (-0.040, 0.026), (-0.062, 0.026)], [(-0.032, -0.008), (0.0, -0.008), (-0.006, 0.030), (-0.028, 0.030)]):
                flat(q, 0.002, "white_gloss", tint="#f4ead4")
            for x in (-0.085, 0.030):
                M.box((0.012, 0.026, 0.060), (x, -0.036, 0), "walnut", bevel=0.002, skip="b")
        with M.at((0.235, 0.034, 0.064)):                  # a sea urchin
            M.ball(0.043, (0, 0, 0), "white_gloss", seg=11, rings=6, squash=0.78, tint="#a86f9e")
            for k in range(-1, 2):
                with M.at((0, 0, 0), (0, k * 52, 0)):
                    for y in (-0.012, 0.004, 0.018):
                        stud(0.0038, (0, y, 0.0428 * math.sqrt(max(0, 1 - (y / 0.0335) ** 2))), "white_gloss", tint="#f8e4ee", seg=5)
        shell_spiral((0.318, 0.022, 0.092), 0.024, "#c9785a", rot=(0, 40, 70))
        with M.at((0.330, 0.074, 0.020), (-12, 0, 12), 0.95):          # and a starfish drying
            v, f, t = [(0, 0, 0.022)], [], ["#e8622f"]
            for k in range(5):
                a = math.pi / 2 + k * 1.2566
                q, s, q2, s2 = math.cos(a), math.sin(a), math.cos(a + 0.6283), math.sin(a + 0.6283)
                v += [(q * 0.040, s * 0.040, 0.017), (q * 0.078, s * 0.078, 0.002), (q2 * 0.027, s2 * 0.027, 0.004)]
                t += ["#ef7a3f", "#d9532a", "#b8421f"]
            for k in range(5):
                m, tip, va, vb = 1 + 3 * k, 2 + 3 * k, 3 + 3 * ((k + 4) % 5), 3 + 3 * k
                f += [(0, va, m), (va, tip, m), (m, tip, vb), (0, m, vb)]
            M.mesh(v, f, "white_gloss", tint=t, smooth=True)

    # ---- the barometer says SURF
    with M.at((-3.60, 5.12, 0), (0, 0, 0.6)):
        pl = [(0.0, -0.215), (0.050, -0.195), (0.075, -0.150), (0.128, -0.080), (0.136, 0.0), (0.120, 0.070), (0.070, 0.120), (0.058, 0.170), (0.032, 0.200), (0.0, 0.215)]
        plate(pl + [(-x, y) for x, y in pl[-2:0:-1]], 0, 0.018, "walnut", tint="#c08a5c")
        M.lathe([(0.104, 0.0), (0.104, 0.022), (0.096, 0.030), (0.088, 0.026), (0.086, 0.016)], (0, 0, 0.018), "brass", seg=18, rot=(90, 0, 0))
        n, r = 20, 0.087
        u = lambda x, y: ((706 + 75 + x / r * 64) / 1024, 1 - (180 + 75 - y / r * 64) / 1024)
        p = [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n)]
        M.mesh([(x, y, 0.034) for x, y in p], [tuple(range(n))], "leaves_in", uvs=[[u(x, y) for x, y in p]])
        M.lathe([(0.086, 0), (0.05, 0.007), (0, 0.010)], (0, 0, 0.036), "glass", seg=16, rot=(90, 0, 0))
        M.tube([(0.018 * math.cos(a), 0.226 + 0.018 * math.sin(a), 0.010) for a in [k * 0.785 for k in range(9)]], 0.0036, "brass", seg=4, caps=False)
        M.box((0.024, 0.120, 0.004), (0, -0.140, 0.020), "white_gloss", bevel=0, skip="k", tint="#f4ecdc")
        M.box((0.004, 0.070, 0.002), (0, -0.155, 0.0225), "red_gloss", bevel=0, skip="k")
    framed(0.300, 0.218, (-3.610, 4.500, 0), (788, 4, 232, 167), "brass", b=0.020, tilt=-1.6, mount=0.020)
    pinned(0.142, 0.096, (-3.34, 4.84, 0.002), (706, 424, 118, 80), tilt=6, curl=0.010)
    # a towel that never dries, on a brass hook
    with M.at((-3.93, 4.62, 0)):
        M.lathe([(0.018, 0), (0.018, 0.005), (0, 0.006)], (0, 0, 0), "brass", seg=9, rot=(90, 0, 0))
        M.tube([(0, 0, 0.004), (0, -0.004, 0.046), (0, 0.016, 0.060)], [0.006, 0.006, 0.008], "brass", seg=6)
        cols = ["#f4ecdc", "#2f7f80", "#f4ecdc", "#f4ecdc", "#2f7f80", "#f4ecdc"]
        for k in range(6):
            s0, s1 = k / 6, (k + 1) / 6

            def fall(s, t, s0=s0, s1=s1):
                q = s0 + (s1 - s0) * s - 0.5
                f = (1 - t) ** 0.55
                return (q * (0.035 + 0.17 * f) + 0.01 * math.sin(t * 5), 0.006 - 0.62 * (1 - t) - 0.05 * abs(q) * (1 - t), 0.050 - 0.022 * f + 0.020 * math.cos(q * 26) * (0.5 + 0.5 * f))
            M.sheet(fall, 3, 5, "cloth", tint=cols[k])


# ================================================================ light, passes, export
#
# Shut, the outsides must not see the lamps that stand in the open rooms; open,
# the insides must not see the lights that belong to the closed front. So every
# light map is baked twice, into two pictures that share one layout:
#   shut   the outer parts, closed. The inner parts are hidden.
#   open   the inner parts, turned 135 degrees on their hinges, with the outer
#          parts turned behind them so that they still keep the sky out.
# Then the two are laid together. Every island belongs to one of them only.

# What spills out of an open storey: two wide soft lights in its opening, each
# turned toward one leaf. An open leaf is only grazed from in there, so this
# takes more watts than one would think: with 45 a leaf they were a fifth as
# bright as the walls of the rooms they belong to.
SPILL = {"workshop": 125, "surf": 165}      # watts for each leaf

for side in (-1, 1):
    for room, x, y, w, h, to, col in (("workshop", 0.0, 1.65, 2.8, 1.7, 3.9, "#ffcb96"), ("surf", 0.55, 4.90, 3.6, 2.8, 5.0, "#ffd2a4")):
        M.light("lamp", (x - side * 0.35, y, 1.95), watts=SPILL[room], color=col, kind="AREA", size=(w, h), look=(x + side * to, y - 0.10, 3.75))
        M.lights[-1].update(state="open")

ROOMS = {   # stand-ins for the rooms, to stop the sky and send the light back
    "workshop": (-2.6, 2.6, 0.45, 2.75, (0.50, 0.36, 0.20)),
    "surf": (-2.9, 4.0, 2.95, 6.65, (0.62, 0.30, 0.22)),
}


def stage():
    """Two plain rooms behind the leaves. Never baked, never exported, and not
    needed when the picture has other modules in it."""
    if len([o for o in bpy.data.objects if o.type == "MESH"]) > len(M.objects):
        return
    for name, (x0, x1, y0, y1, col) in ROOMS.items():
        m = bpy.data.materials.new("stage_" + name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        d, o = nt.nodes.new("ShaderNodeBsdfDiffuse"), nt.nodes.new("ShaderNodeOutputMaterial")
        d.inputs[0].default_value = (*col, 1)
        nt.links.new(d.outputs[0], o.inputs[0])
        t, zb, zf = 0.16, -2.2, 2.2
        for a, b, c, d_, e, f in ((x0 - t, x0, y0, y1, zb, zf), (x1, x1 + t, y0, y1, zb, zf), (x0 - t, x1 + t, y0 - 0.2, y0, zb, zf), (x0 - t, x1 + t, y1, y1 + 0.12, zb, zf), (x0 - t, x1 + t, y0, y1, zb - t, zb)):
            v = [(x, y, z) for x in (a, b) for y in (c, d_) for z in (e, f)]
            me = bpy.data.meshes.new("stage")
            me.from_pydata([to_blender(p) for p in v], [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
            me.materials.append(m)
            bpy.context.scene.collection.objects.link(bpy.data.objects.new("stage", me))


def swing(faces, on):
    """Turn the outer ("out") or inner ("in") parts to their open place, or home.
    Left leaves go toward -x and +z, right leaves toward +x and +z."""
    for o in M.objects:
        leaf, face = o.name.rsplit("_", 1)
        if face in faces:
            o.rotation_euler = (0, 0, math.radians(OPEN * LEAF[leaf][5]) if on else 0)
    bpy.context.view_layer.update()


def state(which):
    """shut or open: who stands where, who is seen, which lights burn."""
    swing(("in", "out"), which == "open")
    for o in M.objects:
        o.hide_render = which == "shut" and o.name.endswith("_in")
    for L in M.lights:
        o = L["ob"]
        o["group"] = L["group"] if L.get("state", "shut") == which else "off"
        if L.get("leaf"):        # a light that rides on its leaf
            x0, x1, y0, y1, hx, turn = LEAF[L["leaf"]]
            p = L["at"] - Vector((hx, 0, HINGE_Z))
            a = math.radians(OPEN * turn)
            o.location = to_blender(Vector((hx + p.x * math.cos(a) + p.z * math.sin(a), p.y, HINGE_Z - p.x * math.sin(a) + p.z * math.cos(a))))


def spread(a, mask, n):
    """Let the baked colours run n pixels out over the edge of their islands."""
    a, m = a * mask[..., None], mask.astype(np.float32)
    for _ in range(n):
        s, w = np.zeros_like(a), np.zeros_like(m)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            s += np.roll(a, (dy, dx), (0, 1))
            w += np.roll(m, (dy, dx), (0, 1))
        new = (m == 0) & (w > 0)
        a[new] = s[new] / w[new][:, None]
        m[new] = 1
    return a


def bake(self, draft=False, groups=None):
    """Module.bake, twice over: see above."""
    t0 = time.time()
    stage()
    swing(("in", "out"), False)
    M._light_uvs()
    print(f"[leaves] light uvs in {time.time() - t0:.0f}s")
    have = {L["group"] for L in M.lights}
    M.maps = {}
    for group, res, spp in (("lamp", M.res, 40), ("aux", M.res // 2, 48), ("sky", M.res // 2, 48), ("key", M.res // 2, 32)):
        if (group in ("lamp", "aux") and group not in have) or (groups and group not in groups):
            continue
        if draft:
            res, spp = res // 2, max(8, spp // 4)
        t = time.time()
        M._cycles(spp)
        total, seen = np.zeros((res, res, 3), np.float32), np.zeros((res, res), bool)
        for which, face in (("shut", "_out"), ("open", "_in")):
            state(which)
            M._show((group,))
            img = bpy.data.images.new("bake", res, res, alpha=True, float_buffer=True)
            img.colorspace_settings.name = "Non-Color"
            nodes = []
            for m in M.mat_objs.values():
                n = m.node_tree.nodes.new("ShaderNodeTexImage")
                n.image = img
                m.node_tree.nodes.active = n
                nodes.append((m, n))
            b = bpy.context.scene.render.bake
            b.use_pass_direct = b.use_pass_indirect = True
            b.use_pass_color, b.margin = False, 0
            bpy.ops.object.select_all(action="DESELECT")
            obs = [o for o in M.objects if o.name.endswith(face)]
            for o in obs:
                o.select_set(True)
            bpy.context.view_layer.objects.active = obs[0]
            bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, uv_layer="Light")
            px = np.empty(res * res * 4, np.float32)
            img.pixels.foreach_get(px)
            px = px.reshape(res, res, 4)[::-1]
            on = (px[..., 3] > 0.5) & ~seen
            total[on] = np.nan_to_num(np.clip(px[..., :3], 0, 1e3))[on]
            seen |= on
            for m, n in nodes:
                m.node_tree.nodes.remove(n)
            bpy.data.images.remove(img)
        M._save_map(group, denoise(spread(total, seen, 3 if draft else 6)))
        print(f"[leaves] {group} {res} @{spp} in {time.time() - t:.0f}s, peak {M.maps[group]:.2f}, {seen.mean() * 100:.0f}% used")
    state("shut")


def as_browser():
    """For previews: back faces vanish and ice shows, as in the browser."""
    for name, m in M.mat_objs.items():
        nt = m.node_tree
        out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        last = out.inputs[0].links[0].from_socket
        if M.specs[name].get("kind") == "ice":
            d, g = nt.nodes.new("ShaderNodeBsdfDiffuse"), nt.nodes.new("ShaderNodeBsdfTransparent")
            d.inputs[0].default_value = (0.72, 0.90, 1.0, 1)
            mix = nt.nodes.new("ShaderNodeMixShader")
            mix.inputs[0].default_value = 0.55
            nt.links.new(g.outputs[0], mix.inputs[1])
            nt.links.new(d.outputs[0], mix.inputs[2])
            last = mix.outputs[0]
        geo, path, both, mix, tr = (nt.nodes.new(n) for n in ("ShaderNodeNewGeometry", "ShaderNodeLightPath", "ShaderNodeMath", "ShaderNodeMixShader", "ShaderNodeBsdfTransparent"))
        both.operation = "MULTIPLY"
        nt.links.new(geo.outputs["Backfacing"], both.inputs[0])
        nt.links.new(path.outputs["Is Camera Ray"], both.inputs[1])
        nt.links.new(both.outputs[0], mix.inputs[0])
        nt.links.new(last, mix.inputs[1])
        nt.links.new(tr.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs[0])


def build(self):
    Module.build(self)
    print("[leaves]", {o.name: sum(len(q.vertices) - 2 for q in o.data.polygons) for o in M.objects})
    state("shut")
    for o in M.objects:          # whoever only wants to look sees both sides
        o.hide_render = False


def preview(self, path, **view):
    """--open: all leaves at 135 degrees. --all: shut, with the insides showing
    through the panes. Neither: shut, the outsides alone."""
    stage()
    as_browser()
    if "--open" in sys.argv:
        state("open")
    elif "--all" not in sys.argv:
        state("shut")
    for L in M.lights:           # the browser tints this group: do the same
        if L["group"] == "aux":
            L["ob"].data.color = srgb("#6fe6d8")
    Module.preview(self, path, **view)


def export(self):
    state("shut")
    Module.export(self)


# The kit's own finish() runs these, with its own options: --preview, --draft,
# --no-bake, --groups. So a script that gathers all modules can gather this one.
Bench.build, Bench.preview, Bench.bake, Bench.export = build, preview, bake, export
M.finish()
