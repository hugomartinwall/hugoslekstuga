"""
The shell: everything you see when you turn the house, the slim frame round
each room, and what has moved in on the outside of it: moss, a sweet pea, a
child with a jar of soap. The rooms own the inside.

    python scripts/house/modules/shell_tex.py        # its few pictures, once
    python scripts/house/modules/shell.py --preview /tmp/look.png --cam 0,5,20 --look 0,5,0
    SHELL_ONLY=laid_tiles,chimney python ...         # only those sections, for a quick look

Outside walls are worked on as if they faced us, see wall(). The four front
leaves (leaves.py) close just in front of the frame, so nothing on the frame
may stand out past z = 2.262 below y = 6.64. The back of the house is never
seen: it is only as good as the light needs it.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
import mathutils.noise as mn
import pegs
import plants
from plants import Plant, turn
from shell_tex import SIGNS

M = Module("shell")
rng = M.rng


def tube(*a, _tube=M.tube, **kw):
    """The kit's tube comes out with its faces looking inward. The kit turns
    such things before the bake (outward.py), but not what is wider than a room,
    and the cord of the bunting is. So here each tube is right from the start."""
    p = M._part
    f0, v0 = len(p.faces), len(p.verts)
    _tube(*a, **kw)
    seg = kw.get("seg", 8)
    axis = sum(p.verts[v0 : v0 + 2 * seg], Vector()) / (2 * seg)  # the middle of its first stretch
    q = [p.verts[i] for i in p.faces[f0]]
    if (q[1] - q[0]).cross(q[3] - q[0]).dot(sum(q, Vector()) / 4 - axis) < 0:
        for i in range(f0, len(p.faces)):
            p.faces[i], p.uvs[i], p.tints[i] = p.faces[i][::-1], p.uvs[i][::-1], p.tints[i][::-1]


M.tube = tube

# (polished brass would mirror the sky: lit like paint, the names can be read)
M.material("shell_plate", c="shell_signs", n="metal", color="#e2b04e", rough=0.7)
M.material("shell_sign", c="shell_signs", n="gloss", color="#ffffff", rough=0.8)
M.material("shell_paper", c="plaster", n="plaster", color="#f6e6c4")
M.material("shell_paper_1", c="plaster", n="plaster", color="#f4b592")
M.material("shell_moss", c="shell_moss", n="shell_moss", color="#ffffff", tile=(0.5, 0.5))

ZF, ZB = Z_CUT, -2.36  # the cut toward us, and the back face
RED = 2.76  # the workshop storey reaches x = +-RED
OL, OR = -3.06, 4.16  # the surfing storey
PINE = 2.86  # the attic's knee walls
ALPHA = math.degrees(math.atan2(3.0, 3.35))  # pitch of the roof
SLOPE = math.hypot(3.35, 3.0)  # ridge to eave, along the slope
slope_y = lambda x: 10.15 - abs(x) * 3.0 / 3.35  # the underside of the roof
on_roof = lambda s, h: (-(s * 3.35 + h * 3.0) / SLOPE, 10.15 + (h * 3.35 - s * 3.0) / SLOPE)  # x, y of a place s metres down the left slope, h out from it
W = "white_wood"


# ================================================================ the bench


def n1(x, y=0.0, z=0.0):
    """Smooth noise, about -1..1."""
    return mn.noise(Vector((x + 31.7, y + 11.3, z + 5.1)))


def ease(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def mixc(a, b, t):
    a, b = tint_of(a), tint_of(b)
    return tuple(p + (q - p) * t for p, q in zip(a, b))


def dim(c, k):
    return tuple(q * k for q in tint_of(c))


@contextlib.contextmanager
def wall(side, face):
    """Work on an outside wall as if it faced us: x to the right, y up, z out
    of the wall. On the left wall x is the world's z, on the right wall -z, on
    the back -x."""
    pos, rot = {
        "left": ((-face, 0, 0), (0, -90, 0)),
        "right": ((face, 0, 0), (0, 90, 0)),
        "back": ((0, 0, -face), (0, 180, 0)),
        "front": ((0, 0, face), (0, 0, 0)),
    }[side]
    with M.at(pos, rot):
        yield


def uv_scale(mat):
    return TILE.get(M.specs[mat].get("c"), (1.0, 1.0))


def face(pts, mat, toward, tint=1.0, grain="y", **kw):
    """One flat piece, turned to look `toward`."""
    P = [Vector(p) for p in pts]
    n = Vector((0, 0, 0))
    for i in range(1, len(P) - 1):
        n += (P[i] - P[0]).cross(P[i + 1] - P[0])
    k = list(range(len(P)))
    M.mesh(P, [k if n.dot(Vector(toward)) > 0 else k[::-1]], mat, tint=tint, grain=grain, **kw)


def bar(x0, x1, y0, y1, z0, z1, mat, bevel=0.004, skip="k", **kw):
    """A block given by its sides."""
    M.box((x1 - x0, y1 - y0, z1 - z0), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), mat, bevel=bevel, skip=skip, **kw)


def cuts(a, b, c, d, holes):
    """The rectangle a..b by c..d without the holes, in pieces that stay as
    tall as they can."""
    holes = [h for h in holes if h[0] < b and h[1] > a and h[2] < d and h[3] > c]
    xs = [a, *sorted(x for h in holes for x in h[:2] if a + 0.004 < x < b - 0.004), b]  # no slivers, and no gap where one would be
    out = []
    for x0, x1 in zip(xs, xs[1:]):
        runs, m = [(c, d)], (x0 + x1) / 2
        for h in holes:
            if h[0] < m < h[1]:
                runs = [r for q0, q1 in runs for r in ((q0, min(q1, h[2])), (max(q0, h[3]), q1)) if r[1] - r[0] > 0.01]
        out += [(x0, x1, *r) for r in runs]
    return out


def mould(profile, a, b, out, mat, tint=1.0, shade=None, step=0.8, caps="", smooth=False):
    """A strip planed to a profile and laid from a to b. profile is a list of
    (across, out): across runs to the right when the strip stands up and you
    look at its face, and upward when it is laid from right to left.
    shade(point) multiplies the tint. caps: close the ends 'a', 'b', 'ab'."""
    a, b, o = Vector(a), Vector(b), Vector(out).normalized()
    run = b - a
    d = run.normalized()
    A = d.cross(o)
    n = max(1, round(run.length / step)) if shade else 1
    tu, tv = uv_scale(mat)
    ou, ov = rng.random(), rng.random()
    us = [0.0]
    for p, q in zip(profile, profile[1:]):
        us.append(us[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
    t = tint_of(tint)
    m = len(profile)
    verts, tints = [], []
    for i in range(n + 1):
        c = a + run * (i / n)
        for u, v in profile:
            p = c + A * u + o * v
            verts.append(p)
            k = shade(p) if shade else 1.0
            tints.append(tuple(x * k for x in t) if isinstance(k, float) else tuple(x * q for x, q in zip(t, k)))
    faces, uvs = [], []
    for i in range(n):
        v0, v1 = i / n * run.length / tv + ov, (i + 1) / n * run.length / tv + ov
        for j in range(m - 1):
            u0, u1 = us[j] / tu + ou, us[j + 1] / tu + ou
            faces.append((i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j))
            uvs.append(((u0, v0), (u1, v0), (u1, v1), (u0, v1)))
    for c in caps:
        row = [j for j in range(m)] if c == "a" else [n * m + j for j in range(m)]
        fuv = [(profile[j][0] / tu + ou, profile[j][1] / tv + ov) for j in range(m)]
        faces.append(row[::-1] if c == "a" else row)
        uvs.append(fuv[::-1] if c == "a" else fuv)
    M.mesh(verts, faces, mat, uvs=uvs, tint=tints, smooth=smooth)


def plank(w, t, c=0.005):
    """The profile of a plain board with its edges eased."""
    return [(-w / 2, 0), (-w / 2, t - c), (-w / 2 + c, t), (w / 2 - c, t), (w / 2, t - c), (w / 2, 0)]


def sawn(pts, depth, mat, at=(0, 0, 0), rot=(0, 0, 0), soft=0.004, back=False, tint=1.0, grain="y"):
    """A shape sawn from a board: outline (x, y), its face at z = depth with a
    softened edge, its back at z = 0."""
    if sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1])) < 0:
        pts = pts[::-1]
    n = len(pts)
    inner = []
    for i in range(n):
        p, q, r = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % n])
        e1, e2 = (q - p).normalized(), (r - q).normalized()
        m = Vector((-(e1.y + e2.y), e1.x + e2.x))
        m = m.normalized() if m.length > 1e-6 else Vector((-e1.y, e1.x))
        k = max(0.45, m.dot(Vector((-e1.y, e1.x))))
        inner.append(q + m * (soft / k))
    verts = [(p[0], p[1], 0) for p in pts] + [(p[0], p[1], depth - soft) for p in pts] + [(p.x, p.y, depth) for p in inner]
    faces = [tuple(range(2 * n, 3 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces += [(i, j, n + j, n + i), (n + i, n + j, 2 * n + j, 2 * n + i)]
    if back:
        faces.append(tuple(range(n - 1, -1, -1)))
    with M.at(at, rot):
        M.mesh(verts, faces, mat, tint=tint, grain=grain)


def arc(cx, cy, r, a0, a1, n, ry=None):
    """Points on an arc, degrees."""
    ry = r if ry is None else ry
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def spline(P, per):
    """Catmull-Rom through points of any dimension, `per` steps a stretch."""
    P = [Vector(p) for p in P]
    out = []
    for i in range(len(P) - 1):
        p0, p1, p2, p3 = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
        for k in range(per):
            t = k / per
            out.append(0.5 * ((2 * p1) + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t**2 + (3 * p1 - p0 - 3 * p2 + p3) * t**3))
    return out + [P[-1]]


def sign(name, w, at, mat, rot=(0, 0, 0), curl=0.0):
    """A piece of the sign atlas, w metres wide, facing z."""
    x, y, pw, ph = [v / 1024 for v in SIGNS[name]]
    h = w * ph / pw
    with M.at(at, rot):
        M.mesh([(-w / 2, -h / 2, 0), (w / 2, -h / 2, curl), (w / 2, h / 2, curl), (-w / 2, h / 2, 0)], [(0, 1, 2, 3)], mat,
               uvs=[((x, 1 - y - ph), (x + pw, 1 - y - ph), (x + pw, 1 - y), (x, 1 - y))], jitter=False)
    return h


def screw(x, y, z, r=0.006, mat="brass"):
    M.lathe([(r, 0), (0, r * 0.6)], (x, y, z), mat, seg=6, rot=(90, 0, 0), tint=0.85)


def nails(pts, z, r=0.0045, tint="#4a4a4c"):
    """Nail heads, plain dark dots a hair off the wood."""
    V, F = [], []
    for x, y in pts:
        b = len(V)
        V += [(x + r * math.cos(k * 1.5708 + x * 9), y + r * math.sin(k * 1.5708 + x * 9), z) for k in range(4)]
        F.append(tuple(range(b, b + 4)))
    if F:
        M.mesh(V, F, "iron", tint=tint)


def solid(V, F, mat, **kw):
    """A closed (or nearly closed) body: turned so that its faces look out."""
    P = [Vector(v) for v in V]
    c = sum(P, Vector()) / len(P)
    vol = sum((P[f[0]] - c).dot((P[f[i]] - c).cross(P[f[i + 1]] - c)) for f in F for i in range(1, len(f) - 1))
    M.mesh(P, F if vol > 0 else [f[::-1] for f in F], mat, **kw)


def lath(a, b, w, t, mat="raw_timber", across=(0, 0, 1), bevel=0.003, **kw):
    """A straight piece of wood from a to b, w wide along `across`, t thick."""
    a, b = Vector(a), Vector(b)
    y = (b - a).normalized()
    z = y.cross(Vector(across)).normalized()
    with M.at():
        M.stack[-1] = M.stack[-1] @ Matrix.Translation((a + b) / 2) @ Matrix((y.cross(z), y, z)).transposed().to_4x4()
        M.box((w, (b - a).length, t), (0, 0, 0), mat, bevel=bevel, **kw)


def ribbon(P, w, t, across, mat, tint=1.0, grain="y"):
    """A flat strip bent through points: a strap, a sole, a horseshoe. w: its width
    or one for each point; tint: one, or one for each point."""
    P = [Vector(p) for p in P]
    W_ = w if isinstance(w, list) else [w] * len(P)
    a, V, T = Vector(across).normalized(), [], []
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        n = d.cross(a).normalized() * t / 2
        q = a * W_[i] / 2
        V += [p - q - n, p + q - n, p + q + n, p - q + n]
        T += [tint[i] if isinstance(tint, list) else tint] * 4
    F = [(4 * i + j, 4 * i + (j + 1) % 4, 4 * i + 4 + (j + 1) % 4, 4 * i + 4 + j) for i in range(len(P) - 1) for j in range(4)]
    n = 4 * len(P) - 4
    solid(V, F + [(3, 2, 1, 0), (n, n + 1, n + 2, n + 3)], mat, tint=T, grain=grain)


def grid_mesh(rows, mat, up=(0, 1, 0), tint=1.0, **kw):
    """A soft surface through rows of points, turned so that it faces `up`."""
    w = len(rows[0])
    verts = [Vector(p) for r in rows for p in r]
    faces = [(j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i) for j in range(len(rows) - 1) for i in range(w - 1)]
    s, u = 0.0, Vector(up)
    for f in faces:
        s += (verts[f[1]] - verts[f[0]]).cross(verts[f[3]] - verts[f[0]]).dot(u)
    if s < 0:
        faces = [f[::-1] for f in faces]
    M.mesh(verts, faces, mat, tint=tint, smooth=True, **kw)


# ================================================================ foundation


def rockface(x0, x1, y0, y1, bulge=0.034):
    """One rough-hewn block, in wall coordinates: its face swells toward us."""
    g, nx, ny = 0.007, 5, 3
    seed = rng.random() * 90
    t = mixc(rng.choice(("#a9a6a2", "#b9aca4", "#9aa0a6", "#c2beb6")), "#8b8a8a", rng.random() * 0.5)
    rows = []
    for j in range(ny + 1):
        b = j / ny
        row = []
        for i in range(nx + 1):
            a = i / nx
            k = (1 - abs(2 * a - 1) ** 5) * (1 - abs(2 * b - 1) ** 4)
            z = -0.016 + bulge * k * (0.75 + 0.5 * n1(a * 2.2, b * 1.7, seed)) + 0.010 * n1(a * 6, b * 5, seed) * k
            row.append((x0 + g + a * (x1 - x0 - 2 * g), y0 + g + b * (y1 - y0 - 2 * g), z))
        rows.append(row)
    rows.append([(p[0], p[1] + 0.006, -0.07) for p in rows[-1]])
    grid_mesh(rows, "stone", up=(0, 0, 1), tint=t)


def foundation():
    with wall("back", 2.40):
        face([(-2.80, -0.17, 0), (2.80, -0.17, 0), (2.80, 0.20, 0), (-2.80, 0.20, 0)], "stone", (0, 0, 1))
    for side, off, x0, x1 in (("left", 2.80, -2.40, 2.19), ("right", 2.80, -2.19, 2.40)):
        with wall(side, off):
            x = x0
            while x < x1 - 0.1:
                w = rng.uniform(0.55, 1.05)
                if x1 - (x + w) < 0.4:
                    w = x1 - x
                rockface(x, x + w, -0.17, 0.20)
                x += w
            face([(x0, -0.17, -0.02), (x1, -0.17, -0.02), (x1, 0.2, -0.02), (x0, 0.2, -0.02)], "plaster", (0, 0, 1), tint="#55504a")

    # the front is the cut: the same blocks sawn through, dry-laid on two courses
    mid = lambda x: -0.145 + 0.035 * n1(x * 0.9, 3) + 0.012 * n1(x * 3.1, 7)
    # (what is behind them goes on below their feet: else the lit sign in the cellar shines through the joint)
    face([(-2.8, -0.56, 2.15), (2.8, -0.56, 2.15), (2.8, 0.2, 2.15), (-2.8, 0.2, 2.15)], "stone", (0, 0, 1), tint="#3a322c")
    stones = []  # (left, right, foot, head, how far out its face is)
    for course in (0, 1):
        xs = [-2.81]
        while xs[-1] < 2.4:
            xs.append(xs[-1] + rng.uniform(0.52, 1.15))
        xs[-1] = 2.81
        lean = [0.0] + [rng.uniform(-0.05, 0.05) for _ in xs[1:-1]] + [0.0]
        for i in range(len(xs) - 1):
            g = rng.uniform(0.006, 0.012)
            a, b = xs[i], xs[i + 1]
            lo = (lambda x: -0.50) if course == 0 else (lambda x: mid(x) + g)
            hi = (lambda x: mid(x) - g) if course == 0 else (lambda x: 0.198)
            la, lb = lean[i], lean[i + 1]
            xb = [a - la + g + (b - lb - a + la - 2 * g) * k / 4 for k in range(5)]
            xt = [a + la + g + (b + lb - a - la - 2 * g) * k / 4 for k in range(5)]
            c = 0.022
            pts = [(xb[0], lo(xb[0]) + c), (xb[0] + c, lo(xb[0]))] + [(x, lo(x) + rng.uniform(0, 0.006)) for x in xb[1:4]] + [(xb[4] - c, lo(xb[4])), (xb[4], lo(xb[4]) + c)]
            pts += [(xt[4], hi(xt[4]) - c), (xt[4] - c, hi(xt[4]))] + [(x, hi(x) - rng.uniform(0, 0.006)) for x in xt[3:0:-1]] + [(xt[0] + c, hi(xt[0])), (xt[0], hi(xt[0]) - c)]
            t = mixc(rng.choice(("#d8d4cf", "#e0d0c6", "#c6ccd2", "#d9d6cc")), "#b5b2b0", rng.random() * 0.6)
            z = 2.15 + rng.uniform(-0.006, 0.004)
            sawn(pts, 0.05, "stone", at=(0, 0, z), soft=0.007, tint=t, grain="x")
            stones.append((max(xb[0], xt[0]), min(xb[4], xt[4]), lo(a), hi(a), z + 0.05))
        these = stones[1 - len(xs):]
        for i in range(1, len(xs) - 1):  # chinking stones, driven into the joints: they stand out a little from the two beside them
            if rng.random() < 0.7:
                y = mid(xs[i]) + (-0.03 if course == 0 else 0.03)
                s = rng.uniform(0.028, 0.05)
                pts = [(s * math.cos(q) * rng.uniform(0.8, 1.15), 0.7 * s * math.sin(q) * rng.uniform(0.8, 1.15)) for q in [k * math.pi / 3 + 0.3 for k in range(6)]]
                sawn(pts, 0.05, "stone", at=(xs[i], y, max(these[i - 1][4], these[i][4]) - 0.048), soft=0.006, tint=mixc("#a8a29b", "#8a8580", rng.random()), grain="x")
    chalk(stones)
    in_the_joints()


def chalk(stones):
    """Somebody has sat here with a box of chalks: one drawing to a stone. The
    arrow is meant to be of use, it shows the way down to the cellar."""
    ring = lambda x, y, r, n=9, a=80: [(x + r * math.cos(math.radians(a + 375 * i / n)), y + r * math.sin(math.radians(a + 375 * i / n))) for i in range(n + 1)]  # the end goes a little past the beginning
    ray = lambda a, p, q: [(p * math.cos(math.radians(a)), p * math.sin(math.radians(a))), (q * math.cos(math.radians(a)), q * math.sin(math.radians(a)))]
    swell = lambda x0, x1, y, n: [(x0 + (x1 - x0) * i / n, y + 0.07 * (-1) ** i) for i in range(n + 1)]

    def somebody(x, h):
        """a round head, a skirt, two legs"""
        return [ring(x, h * 0.84, h * 0.15, 10), [(x, h * 0.69), (x - h * 0.20, h * 0.24), (x + h * 0.20, h * 0.24), (x, h * 0.69)], [(x - h * 0.08, h * 0.24), (x - h * 0.09, 0)], [(x + h * 0.08, h * 0.24), (x + h * 0.11, 0)]]

    white, rose, sun, blue, green = "#ece8dc", "#f0a3b4", "#f3cf62", "#8cc6e2", "#a4cc86"
    for x, y, s, c, lines in (
        (-2.50, 0.035, 0.105, sun, [ring(0, 0, 0.52, 13)] + [ray(a, 0.70, 1.05) for a in range(10, 360, 45)]),
        (-2.08, 0.015, 0.145, rose, [[(-0.5, -0.66), (0.52, -0.62), (0.50, 0.12), (-0.48, 0.10), (-0.5, -0.66)], [(-0.64, 0.06), (0.02, 0.66), (0.66, 0.08)], [(-0.14, -0.64), (-0.12, -0.22), (0.14, -0.22), (0.15, -0.63)], [(0.34, 0.40), (0.36, 0.78), (0.52, 0.94), (0.68, 0.84)]]),
        (-2.44, -0.330, 0.120, green, [[(0.02, -1.05), (0.08, -0.5), (0.0, -0.02)], [(0.06, -0.62), (0.34, -0.36), (0.44, -0.52), (0.06, -0.62)]]),
        (-2.44, -0.290, 0.120, rose, [[(0.0 + (0.62 if i % 2 else 0.30) * math.cos(math.radians(36 * i)), 0.02 + (0.62 if i % 2 else 0.30) * math.sin(math.radians(36 * i))) for i in range(11)]]),
        (0.96, 0.020, 0.145, white, [[(-0.72, -0.18), (0.74, -0.16), (0.48, -0.52), (-0.46, -0.54), (-0.72, -0.18)], [(-0.04, -0.17), (-0.02, 0.92), (0.58, 0.02), (-0.02, 0.0)]]),
        (0.96, -0.082, 0.145, blue, [swell(-1.25, 1.30, 0.0, 9)]),
        (0.66, -0.335, 0.150, blue, [[(-0.98, -0.10), (-0.92, 0.22), (-0.58, 0.46), (-0.10, 0.46), (0.36, 0.24), (0.72, 0.02), (0.94, 0.20), (1.04, 0.52), (1.20, 0.18), (1.10, -0.08), (0.78, -0.22), (0.30, -0.48), (-0.42, -0.56), (-0.86, -0.40), (-0.98, -0.10)],
                                     [(-0.98, -0.10), (-0.66, -0.20), (-0.44, -0.08)], [(-0.58, 0.16), (-0.52, 0.10)], [(-0.36, 0.58), (-0.38, 0.84), (-0.58, 0.98)], [(-0.36, 0.84), (-0.14, 0.96)]]),
        (1.55, -0.082, 0.245, white, somebody(0, 1.0)),
        (1.71, -0.080, 0.205, rose, somebody(0, 1.0)),
        (1.84, -0.078, 0.135, sun, somebody(0, 1.0)),
        (1.55, 0.030, 1.0, white, [[(0.024, 0.008), (0.080, -0.012), (0.140, 0.000)], [(0.180, -0.005), (0.235, -0.032), (0.276, -0.030)]]),  # hand in hand
        (1.52, -0.320, 0.130, white, [[(-0.55, 0.85), (-0.52, -0.80)], [(-0.86, -0.34), (-0.52, -0.84), (-0.20, -0.36)], [(0.10, 0.60), (0.12, 0.16), (0.46, 0.18), (0.48, -0.26), (0.82, -0.24), (0.84, -0.70)]]),
    ):
        z = next((q[4] for q in stones if q[0] < x < q[1] and q[2] < y < q[3]), 2.204) + 0.0015
        V, F, T = [], [], []
        for L in lines:
            P = [Vector((x + s * u + rng.uniform(-0.003, 0.003), y + s * v + rng.uniform(-0.003, 0.003))) for u, v in L]
            for a, b in zip(P, P[1:]):  # (one stroke lies a hair over the next, or they fight where they cross)
                d = (b - a).normalized()
                n, k, wide, up = Vector((-d.y, d.x)), len(V), rng.uniform(0.0054, 0.0088), z + 0.0007 * (len(F) % 3)
                V += [(*(a - n * wide - d * 0.003), up), (*(b - n * wide * 0.8 + d * 0.003), up), (*(b + n * wide * 0.8 + d * 0.003), up), (*(a + n * wide - d * 0.003), up)]
                F.append((k, k + 1, k + 2, k + 3))
                T += [dim(c, q) for q in (rng.uniform(0.74, 1.15), rng.uniform(0.74, 1.15)) for _ in (0, 1)]
        M.mesh(V, F, "plaster", tint=T, jitter=False)


def in_the_joints():
    """What lives between the stones: moss, and a fern that is only as old as
    the year. Nothing here comes higher than the foot of the front leaves."""
    for x, y, r, l, a in ((-1.722, -0.040, 0.050, 2.1, 90), (-2.620, -0.140, 0.055, 2.2, 0), (0.612, -0.085, 0.085, 1.3, 70), (1.366, -0.085, 0.056, 1.7, 90), (1.205, -0.360, 0.050, 1.9, 90), (2.060, -0.150, 0.056, 2.2, 4), (2.390, -0.110, 0.100, 1.2, 20), (0.050, -0.470, 0.075, 2.0, 0)):
        moss((x, y, 2.186), r, 0.045, turn=a, rot=(90, 0, 0), long=l, tint=mixc("#ffffff", "#dfe0a0", rng.random()))
    for az, el, k in ((-118, 16, 0.38), (-84, 2, 0.46), (-52, 24, 0.50), (-14, 12, 0.42)):
        M.grow(Plant().put(fern_leaf(k, 6), how=turn("y", math.radians(az)) @ turn("z", math.radians(el))), at=(2.395, -0.085, 2.196))


# ================================================================ cladding

# the openings, each in its own wall's coordinates
RED_LEFT = dict(x=0.80, y=1.58, w=0.92, h=1.08)
RED_RIGHT = dict(x=0.95, y=1.62, w=0.92, h=1.08)
RED_BACK = dict(x=-1.17, y=1.47, w=0.90, h=0.90)  # the two at the back are open: the sun comes in to the rooms
SURF_LEFT = dict(x=0.15, y=4.66, w=1.14, h=1.46)
SURF_BACK = dict(x=-3.05, y=5.00, w=1.05, h=1.60)
HIGH_DOOR = dict(x=-0.80, y=3.925, w=0.90, h=1.95)  # on the right wall: z .35 .. 1.25
BURST = dict(x=1.32, y=5.30, w=0.50, h=0.28)  # where the surfboard came through


def hole(o):
    return (o["x"] - o["w"] / 2, o["x"] + o["w"] / 2, o["y"] - o["h"] / 2, o["y"] + o["h"] / 2)


def upright(x0, x1, y0, y1, mat, holes=(), pitch=0.166, shade=None, battens=True, step=0.5, vary=0.10):
    """Board and batten: wide boards on end, a lath over every joint."""
    n = max(1, round((x1 - x0) / pitch))
    w = (x1 - x0) / n
    for i in range(n):
        k, d = 0.97 + rng.uniform(-vary, vary), rng.uniform(-0.004, 0.003)
        for a, b, c, e in cuts(x0 + i * w, x0 + (i + 1) * w, y0, y1, holes):
            m = (a + b) / 2
            mould([(a - m, 0), (b - m, 0)], (m, c, d), (m, e, d), (0, 0, 1), mat, tint=k, shade=shade, step=step)
    if not battens:
        face([(x0, y0, -0.012), (x1, y0, -0.012), (x1, y1, -0.012), (x0, y1, -0.012)], mat, (0, 0, 1), tint=0.12)  # dark in the joints
        return
    for i in range(n + 1):
        x = x0 + i * w + rng.uniform(-0.005, 0.005)
        k = 0.95 + rng.uniform(-vary, vary)
        h = 0.021
        cut = [(x - h, x + h, *q[2:]) for q in holes if q[0] < x + h and q[1] > x - h]  # a lath stops at a window, it is not split by it
        for _, _, c, e in cuts(x - h, x + h, y0 - rng.uniform(0, 0.010), y1, cut):
            mould([(-h, -0.004), (-h + 0.004, 0.021), (h - 0.004, 0.021), (h, -0.004)], (x, c, 0), (x, e, 0), (0, 0, 1), mat, tint=k, shade=shade, step=step, caps="a")


def lapped(x0, x1, y0, y1, courses, mat, holes=(), shade=None, step=0.6, lap=0.018):
    """Weatherboards: each course hangs over the one below and throws a line
    of shade on it. The lip is a 45 degree chamfer, so that a board and its
    lip share one piece of the light map."""
    h = (y1 - y0) / courses
    depth = lambda v: 0.004 + lap * v / 0.017 if v < 0.017 else 0.004 + lap - (lap - 0.001) * (v - 0.017) / (h - 0.017)
    for i in range(courses):
        y = y0 + i * h
        xs, x = [x0], x0
        while True:
            x += rng.uniform(1.1, 2.6)
            if x > x1 - 0.5:
                break
            xs.append(x)
        xs.append(x1)
        for xa, xb in zip(xs, xs[1:]):
            k, dy = rng.uniform(0.87, 1.05), rng.uniform(-0.002, 0.002)
            for a, b, c, e in cuts(xa, xb, y, y + h, holes):
                vs = [c - y] + ([0.017] if c - y < 0.016 and e - y > 0.018 else []) + [e - y + (0.006 if e == y + h else 0)]  # up behind the next one's lip
                mould([(v, depth(v)) for v in vs], (b, y + dy, 0), (a, y + dy, 0), (0, 0, 1), mat, tint=k, shade=shade, step=step)
                if a == xa > x0:  # the joint, a dark hair where two lengths meet
                    face([(a - 0.0016, y + v, depth(v) + 0.0018) for v in (0.017, h)] + [(a + 0.0016, y + v, depth(v) + 0.0018) for v in (h, 0.017)], mat, (0, 0, 1), tint=0.14)


def plain(x0, x1, y0, y1, mat, holes):
    """A wall that nobody sees, round its openings."""
    for a, b, c, d in cuts(x0, x1, y0, y1, holes):
        face([(a, c, 0), (b, c, 0), (b, d, 0), (a, d, 0)], mat, (0, 0, 1))


def flakes(n, x0, x1, y0, y1, holes=()):
    """Where the paint has let go and the grey wood looks out, on a wall that
    has had a hundred summers: narrow, along the grain."""
    for _ in range(n):
        x, y, w, h = rng.uniform(x0, x1), rng.uniform(y0, y1), rng.uniform(0.004, 0.011), rng.uniform(0.03, 0.11)
        if not any(q[0] - 0.2 < x < q[1] + 0.2 and q[2] - 0.2 < y < q[3] + 0.25 for q in holes):
            left = [(x - w * rng.uniform(0.3, 1.2), y - h + 2 * h * i / 4, 0.0052) for i in range(5)]
            right = [(x + w * rng.uniform(0.3, 1.2), y + h - 2 * h * i / 4 + rng.uniform(-0.01, 0.01), 0.0052) for i in range(5)]
            face(left + right, "old_timber", (0, 0, 1), tint=rng.uniform(0.75, 1.1))


def workshop_walls():
    # splashed and a little green near the ground, sheltered at the top; to the
    # right, where the sun stands all day, it has faded to the colour of a rose
    def sh(p, sun=0.0, damp=1.0):
        k = ease(0.22, 0.85, p.y + 0.10 * n1(p.x * 2.2))
        g = 1 + 0.08 * n1(p.x * 1.3, p.y * 0.8)
        f = sun * (0.55 + 0.45 * n1(p.x * 0.8, p.y * 1.1, 5)) * ease(0.4, 1.3, p.y) * ease(2.72, 2.30, p.y)
        return ((0.66 + 0.34 * k) * g * (1 + 0.10 * f), (0.80 + 0.20 * k + 0.35 * damp * (1 - k)) * g * (1 + 0.95 * f), (0.80 + 0.20 * k) * g * (1 + 1.3 * f))

    foot = lambda p: 0.78 + 0.22 * ease(0.2, 0.7, p.y)
    for side, off, x0, x1, holes in (("left", RED - 0.022, ZB, ZF, [hole(RED_LEFT)]), ("right", RED - 0.022, -ZF, -ZB, [hole(RED_RIGHT)]),
                                     ("back", -ZB - 0.022, -RED, RED, [hole(RED_BACK)])):
        with wall(side, off):
            if side == "back":
                plain(x0, x1, 0.20, 2.75, "falu_red", holes)
                continue
            upright(x0, x1, 0.24, 2.75, "falu_red", holes=holes, shade=(lambda p: sh(p, 0.55)) if side == "left" else lambda p: sh(p, 1.0, 0.3), step=0.42)
            # drip board over the stones, corner boards, a slim cornice under the storey above
            mould([(0, 0), (0.004, 0.050), (0.018, 0.056), (0.075, 0.030), (0.08, 0)], (x1 + 0.03, 0.195, 0), (x0 - 0.03, 0.195, 0), (0, 0, 1), W, caps="ab", tint="#e9e4da")
            for x in (x0 + 0.05, x1 - 0.05):
                mould(plank(0.145, 0.034), (x, 0.27, 0), (x, 2.68, 0), (0, 0, 1), W, caps="a", shade=foot)
            mould([(0, 0), (0, 0.030), (0.016, 0.036), (0.030, 0.052), (0.050, 0.060), (0.075, 0.060), (0.078, 0)], (x1 + 0.03, 2.672, 0), (x0 - 0.03, 2.672, 0), (0, 0, 1), W)
            flakes(22, x0 + 0.15, x1 - 0.15, 0.30, 1.0, holes)
            flakes(14, x0 + 0.15, x1 - 0.15, 1.0, 2.5, holes)


BAND = (2.80, 3.03)  # the carved wave at the foot of the storey: the front leaves have the same


def wave_band(a, b, shade=None):
    """A running wave, the oldest ornament there is, cut from board."""
    y0, y1 = BAND
    mould([(0, 0.016), (y1 - y0, 0.016)], (b, y0, 0), (a, y0, 0), (0, 0, 1), W, shade=shade, step=0.12 if shade else 9)
    mould([(-0.02, 0), (-0.02, 0.030), (0.010, 0.030), (0.022, 0.016)], (b, y0, 0), (a, y0, 0), (0, 0, 1), W, caps="ab", shade=shade, step=0.12 if shade else 9)
    mould([(-0.020, 0.016), (-0.012, 0.030), (0.0, 0.030), (0.012, 0.054), (0.024, 0.054), (0.038, 0)], (b, y1, 0), (a, y1, 0), (0, 0, 1), W, caps="ab")
    units = max(1, round((b - a) / 0.315))
    L, base, H = (b - a) / units, y0 + 0.030, y1 - y0 - 0.056
    for u in range(units):
        o = a + u * L
        cx, cy, r0 = o + L * 0.70, base + H * 0.545, H * 0.43
        P = [(o - L * 0.02, base + 0.008), (o + L * 0.34, base - 0.002), (o + L * 0.36, base + H * 0.98), (cx, cy + r0)]
        pts = []
        for i in range(6):  # the back of the wave rises and thickens
            t = i / 6
            q = [(1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t**3]
            pts.append((sum(k * p[0] for k, p in zip(q, P)), sum(k * p[1] for k, p in zip(q, P)), 0.007 + 0.013 * t))
        for i in range(10):  # and rolls in on itself
            t = i / 9
            an, r = math.pi / 2 - t * math.radians(425), r0 * (1 - 0.74 * t**0.8)
            pts.append((cx + math.cos(an) * r, cy + math.sin(an) * r, 0.020 - 0.010 * t))
        V = []
        for i, (x, y, w) in enumerate(pts):
            q, p = pts[min(i + 1, len(pts) - 1)], pts[max(i - 1, 0)]
            d = Vector((q[0] - p[0], q[1] - p[1])).normalized()
            nx, ny = -d.y * w / 2, d.x * w / 2
            V += [(x - nx, y - ny, 0.014), (x - nx * 0.6, y - ny * 0.6, 0.030), (x + nx * 0.6, y + ny * 0.6, 0.030), (x + nx, y + ny, 0.014)]
        M.mesh(V, [(i * 4 + j, (i + 1) * 4 + j, (i + 1) * 4 + j + 1, i * 4 + j + 1) for i in range(len(pts) - 1) for j in range(3)], W, grain="x",
               tint=[shade(Vector(p)) for p in V] if shade else 1.0)


def frieze(a, b, top=6.65):
    """Carpenter's joy under the eaves: scallops on a string, each with a
    drilled eye, under a crown moulding."""
    y = 6.36
    mould([(0, 0), (0, 0.026), (0.095, 0.026), (0.110, 0.044), (0.130, 0.060), (top - y - 0.10, 0.060), (top - y - 0.10, 0)], (b, y + 0.10, 0), (a, y + 0.10, 0), (0, 0, 1), W, caps="ab")
    n = round((b - a) / 0.150)
    w = (b - a) / n
    for i in range(n):
        c, cy, t = a + (i + 0.5) * w, y + 0.058, rng.uniform(0.94, 1.0)
        edge = [(c + dx * w, y + dy) for dx, dy in ((0, 0.105), (-0.49, 0.105), (-0.49, 0.072), (-0.30, 0.008), (0, -0.010), (0.30, 0.008), (0.49, 0.072), (0.49, 0.105))]
        rim = edge[2:7]
        V, F = [(*p, 0.024) for p in rim] + [(*p, 0.004) for p in rim], [(j, 5 + j, 6 + j, 1 + j) for j in range(4)]  # the sawn edge
        # a ring of quads from the eye out to the scalloped edge
        k, o = 8, len(V)
        eye = [(c + 0.018 * math.cos(q), cy + 0.018 * math.sin(q)) for q in [math.radians(90 + 45 * j) for j in range(k)]]
        V += [(*p, 0.024) for p in eye] + [(*p, 0.024) for p in edge] + [(*p, 0.008) for p in eye]
        F += [(o + j, o + k + j, o + k + (j + 1) % k, o + (j + 1) % k) for j in range(k)]
        F += [(o + j, o + (j + 1) % k, o + 2 * k + (j + 1) % k, o + 2 * k + j) for j in range(k)]
        M.mesh(V, F, W, tint=t)
        face([(*p, 0.0085) for p in eye], "old_timber", (0, 0, 1), tint=0.35)


def surf_walls():
    sh = lambda p: (0.90 + 0.10 * ease(2.9, 3.6, p.y)) * (1 + 0.09 * n1(p.x * 0.9, p.y * 0.7, 2))

    def faded(p):
        k = sh(p)
        f = ease(3.3, 4.6, p.y) * (0.6 + 0.4 * n1(p.x * 0.7, p.y * 0.9, 4))
        return (k * (1 + 0.10 * f), k * (1 + 0.22 * f), k * (1 + 0.95 * f))

    d = HIGH_DOOR

    def wet(p, dry=sh):
        """Where the water has run: the boards stay dark."""
        x, y = p.x - d["x"], p.y
        w = 0.50 + 0.12 * n1(p.x * 7, 1) + (3.05 - y) * 0.35
        k = ease(w, w - 0.20, abs(x)) * ease(3.42, 3.02, y + 0.16 * n1(p.x * 9, 2))
        k = max(k, ease(0.9, 0.4, abs(x)) * ease(3.03, 2.85, y))
        g = dry(p)  # and along its edges it is a little green
        a = ease(0.02, 0.35, k) * ease(0.95, 0.5, k)
        return (g * (1 - 0.74 * k) * (1 - 0.20 * a), g * (1 - 0.62 * k), g * (1 - 0.60 * k) * (1 - 0.25 * a))

    white_wet = lambda p: wet(p, lambda q: 1.0)
    for side, off, x0, x1, holes in (("left", -OL - 0.022, ZB, ZF, [hole(SURF_LEFT)]), ("right", OR - 0.022, -ZF, -ZB, [hole(d), hole(BURST)]), ("back", -ZB - 0.022, -OR, -OL, [hole(SURF_BACK)])):
        with wall(side, off):
            if side == "back":
                plain(x0, x1, 2.78, 6.66, "ochre", holes)
                continue
            # the same courses as on the front leaves, so they meet at the corner
            low = 3 if side == "right" else 0
            c = (6.48 - 3.03) / 24
            if low:  # finer pieces where the stain runs
                lapped(x0, x1, 3.03, 3.03 + low * c, low, "ochre", holes=holes, shade=wet, step=0.14)
            lapped(x0, x1, 3.03 + low * c, 6.48, 24 - low, "ochre", holes=holes, shade=faded if side == "right" else sh, step=0.7)
            wave_band(x0, x1, white_wet if side == "right" else None)
            for x in (x0 + 0.05, x1 - 0.05):  # fluted corner boards
                mould([(-0.075, 0), (-0.075, 0.036), (-0.046, 0.040), (-0.036, 0.028), (-0.016, 0.028), (-0.008, 0.040), (0.008, 0.040), (0.016, 0.028), (0.036, 0.028), (0.046, 0.040), (0.075, 0.036), (0.075, 0)],
                      (x, 3.07, 0), (x, 6.40, 0), (0, 0, 1), W)
            frieze(x0, x1)


def attic_walls():
    """Bought in May and nailed up on a Saturday: raw pine."""
    pine = lambda p: 1 + 0.10 * n1(p.x * 1.1, p.y * 0.9, 6)
    top = slope_y(PINE)
    P = "raw_timber"
    with wall("left", PINE):
        upright(ZB, ZF, 6.66, top + 0.03, P, pitch=0.145, battens=False, shade=pine)
        nails([(ZB + 0.145 * i + q, y + rng.uniform(-0.01, 0.01)) for i in range(32) for q in (0.03, 0.115) for y in (6.78, 7.42)], 0.0045)
    with wall("right", PINE):
        # boarded from the back as far as the boards lasted; studs beyond
        for i in range(17):
            a = -ZB - (i + 1) * 0.145
            hi = top - 0.02 + (rng.uniform(-0.01, 0.05) if i > 9 else 0)
            lo = 6.95
            if i in (12, 14, 15):
                hi = {12: 7.31, 14: 7.18, 15: 7.44}[i]
            mould([(0, 0), (0.142, 0)], (a, lo, 0), (a, hi, 0), (0, 0, 1), P, tint=rng.uniform(0.88, 1.06), shade=pine, step=0.4)
            mould([(0, 0), (0.142, 0)], (a + 0.142, lo, -0.02), (a + 0.142, hi, -0.02), (0, 0, -1), P, tint=rng.uniform(0.88, 1.06))
            nails([(a + q, y) for q in (0.03, 0.112) for y in (7.02, 7.42) if y < hi - 0.04], 0.0015)
        for z in (-1.98, -1.40, -0.80, -0.20, 0.42):  # studs, on the coming stretch bare
            bar(z - 0.022, z + 0.022, 6.95, top + 0.02, -0.118, -0.022, P, bevel=0.003, tint=rng.uniform(0.92, 1.04), skip="tb")
    # the back gable, board by board up to the slope; on the unfinished side
    # they are nailed up long and will be sawn along the rafter one day
    with wall("back", -ZB):
        x, i = -PINE, 0
        while x < PINE - 0.02:
            w = min(0.145, PINE - x)
            m = x + w / 2
            k = rng.uniform(0.88, 1.06)
            if m > -0.10:
                yl, yr = slope_y(x) - 0.01, slope_y(x + w) - 0.01
            else:
                yl = yr = min(slope_y(x), slope_y(x + w)) + rng.uniform(-0.02, 0.10)
                gone = {3: 7.35, 6: 8.05, 7: 7.62, 10: 8.75, 11: 8.20, 12: 7.9}
                if i in gone:
                    yl = yr = gone[i] + rng.uniform(0, 0.05)
            for z, o in ((0, 1), (-0.022, -1)):
                if o < 0 and m > 0:  # the attic has boarded and stuffed that half from inside
                    continue
                face([(x + 0.0015, 6.66, z), (x + w - 0.0015, 6.66, z), (x + w - 0.0015, yr, z), (x + 0.0015, yl, z)], P, (0, 0, o), tint=k)
            face([(x + 0.0015, yl, 0), (x + w - 0.0015, yr, 0), (x + w - 0.0015, yr, -0.022), (x + 0.0015, yl, -0.022)], P, (0, 1, 0), tint=k * 1.05)
            x += w
            i += 1


# ================================================================ windows
#
# The rooms own the inside of the walls, so a window seen from outside is a
# little stage of its own, a hand deep: glass, a curtain, what stands on the
# sill, and a warm wall behind.


def stage(o, tone, back=-0.095, watts=5.0, color="#ffb566"):
    """The sides and the lit wall behind the panes. tone(s, t) paints it."""
    x0, x1, y0, y1 = hole(o)
    for a, b, t in (((x0, y0), (x0, y1), (1, 0, 0)), ((x1, y0), (x1, y1), (-1, 0, 0)), ((x0, y0), (x1, y0), (0, 1, 0)), ((x0, y1), (x1, y1), (0, -1, 0))):
        face([(*a, 0.004), (*b, 0.004), (*b, back), (*a, back)], W, t)
    n = 7
    V = [(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * j / n, back) for j in range(n + 1) for i in range(n + 1)]
    M.mesh(V, [(j * 8 + i, j * 8 + i + 1, j * 8 + i + 9, j * 8 + i + 8) for j in range(n) for i in range(n)], "plaster", smooth=True,
           tint=[tone(i / n, j / n) for j in range(n + 1) for i in range(n + 1)])
    M.light("lamp", (o["x"], o["y"], -0.034), watts=watts, color=color, kind="AREA", size=(o["w"] * 0.9, o["h"] * 0.9), look=(o["x"], o["y"], -1))


def sash(o, rows, glass=True):
    """Two casements with glazing bars."""
    x0, x1, y0, y1 = hole(o)
    w = o["w"] / 2
    for sx in (0, 1):
        a = x0 + sx * w
        for p, q in ((a, a + 0.045), (a + w - 0.045, a + w)):
            bar(p, q, y0, y1, -0.046, -0.010, W, bevel=0.003)
        for p, q in ((y0, y0 + 0.055), (y1 - 0.045, y1)):
            bar(a + 0.045, a + w - 0.045, p, q, -0.046, -0.012, W, bevel=0.003, skip="klr")
        for r in range(1, rows):
            y = y0 + 0.055 + (y1 - y0 - 0.10) * r / rows
            bar(a + 0.045, a + w - 0.045, y - 0.011, y + 0.011, -0.044, -0.016, W, bevel=0.003, skip="klr")
    if glass:
        face([(x0, y0, -0.028), (x1, y0, -0.028), (x1, y1, -0.028), (x0, y1, -0.028)], "glass", (0, 0, 1))


def casing(o, crown=False, sill=0.115):
    """The white boards round an opening, a cornice and a sill."""
    x0, x1, y0, y1 = hole(o)
    c = 0.105
    edge = [(-c / 2, 0), (-c / 2, 0.030), (-c / 2 + 0.006, 0.036), (-c / 2 + 0.020, 0.036), (-c / 2 + 0.026, 0.029), (c / 2 - 0.016, 0.029), (c / 2 - 0.004, 0.020), (c / 2, 0.0)]
    mould(edge, (x0 - c / 2 + 0.004, y0 - 0.02, 0), (x0 - c / 2 + 0.004, y1, 0), (0, 0, 1), W)
    mould([(-u, v) for u, v in edge[::-1]], (x1 + c / 2 - 0.004, y0 - 0.02, 0), (x1 + c / 2 - 0.004, y1, 0), (0, 0, 1), W)
    e0, e1 = x0 - c - 0.03, x1 + c + 0.03
    # head: a frieze board, dentils, and a cornice that throws the drip clear
    bar(x0 - c + 0.004, x1 + c - 0.004, y1, y1 + 0.095, 0, 0.032, W, bevel=0.004, skip="kb")
    n = max(5, round((x1 - x0 + 2 * c) / 0.075))
    for i in range(n):
        x = x0 - c + 0.03 + (x1 - x0 + 2 * c - 0.06) * i / (n - 1)
        bar(x - 0.014, x + 0.014, y1 + 0.055, y1 + 0.090, 0.03, 0.048, W, bevel=0, skip="kt")
    mould([(0, 0), (0, 0.050), (0.012, 0.064), (0.026, 0.080), (0.032, 0.098), (0.050, 0.098), (0.062, 0.0)], (e1, y1 + 0.090, 0), (e0, y1 + 0.090, 0), (0, 0, 1), W, caps="ab")
    top = y1 + 0.146
    if crown:  # a carved board stands on the cornice: a sun going down
        R, cx = 0.21, (x0 + x1) / 2
        pts = [(e0 + 0.05, top)] + [(e1 - 0.05, top)] + [(cx + R + 0.10, top + 0.055), (cx + R + 0.02, top + 0.06)] + arc(cx, top + 0.045, R, 4, 176, 14) + [(cx - R - 0.02, top + 0.06), (cx - R - 0.10, top + 0.055)]
        sawn(pts, 0.024, W, at=(0, 0, 0.012), soft=0.004)
        for i in range(9):
            q = math.radians(12 + 19.5 * i)
            a, b = 0.075, R - 0.028
            u = Vector((math.cos(q), math.sin(q)))
            v = Vector((-u.y, u.x))
            o2 = Vector((cx, top + 0.045))
            sawn([tuple(o2 + u * a - v * 0.007), tuple(o2 + u * b - v * 0.017), tuple(o2 + u * (b + 0.014)), tuple(o2 + u * b + v * 0.017), tuple(o2 + u * a + v * 0.007)], 0.010, W, at=(0, 0, 0.034), soft=0.003)
        sawn(arc(cx, top + 0.045, 0.062, 0, 180, 9), 0.014, W, at=(0, 0, 0.034), soft=0.004)
    # sill and apron
    mould([(-0.006, 0), (-0.002, sill), (0.026, sill + 0.004), (0.034, sill - 0.006), (0.044, 0.0), (0.050, -0.01)], (e1, y0 - 0.044, 0), (e0, y0 - 0.044, 0), (0, 0, 1), W, caps="ab")
    mould([(0, 0), (0.006, 0.020), (0.030, 0.026), (0.062, 0.026), (0.062, 0)], (x1 + c - 0.02, y0 - 0.108, 0), (x0 - c + 0.02, y0 - 0.108, 0), (0, 0, 1), W, caps="ab")


def spill(o, watts, color="#ffb766", part=(0, 1)):
    """What a lit window throws on its sill and whatever is near."""
    y0, y1 = hole(o)[2:]
    a, b = y0 + (y1 - y0) * part[0], y0 + (y1 - y0) * part[1]
    M.light("lamp", (o["x"], (a + b) / 2, 0.012), watts=watts, color=color, kind="AREA", size=(o["w"] * 0.86, (b - a) * 0.9), look=(o["x"], (a + b) / 2, 1))


def curtain(x, w, y0, y1, side, z=-0.066, tint="#ffffff", tie=0.40, hem=None):
    """One half of a pair, tied back. side: -1 hangs at the left."""
    seed = rng.random() * 9

    def fn(s, t):
        k = 1 - 0.55 * math.sin(math.pi * min(1, t / (1 - tie) * 0.5)) if t < 1 - tie else 0.45 + 0.16 * (t - 1 + tie) / tie
        u = s * w * k
        return (x - side * u if side < 0 else x - u, y1 + (y0 - y1) * t, z + 0.010 * math.sin(s * 25 + seed) * (0.5 + 0.5 * s) + 0.004 * math.sin(t * 6 + s * 4))

    c = (lambda s, t: dim(hem if hem and t > 0.90 else tint, 0.92 + 0.08 * math.sin(s * 25 + seed)))
    rows = [[fn(i / 9, j / 5) for i in range(10)] for j in range(6)]
    grid_mesh(rows, "cloth", up=(0, 0, 1), tint=[c(i / 9, j / 5) for j in range(6) for i in range(10)])


def cat(x, y, z, s=1.0, tint="#2b2726", look=20, flat=0.5):
    """A turned wooden cat."""
    with M.at((x, y, z), (0, 0, 0), (s, s, s * flat)):
        M.lathe([(0, 0), (0.075, 0.0), (0.088, 0.03), (0.080, 0.08), (0.060, 0.13), (0.042, 0.165), (0, 0.18)], (0, 0, 0), "white_gloss", seg=12, tint=tint)
        M.lathe([(0.018, 0.02), (0.030, 0.05), (0.030, 0.10), (0.018, 0.14)], (0, 0, 0.059), "white_gloss", seg=8, tint="#efe6d8")
        with M.at((0.0, 0.205, 0.012), (0, look, 0)):
            M.ball(0.052, (0, 0, 0), "white_gloss", seg=12, rings=8, tint=tint, squash=0.9)
            for sx in (-1, 1):
                M.lathe([(0.020, 0), (0.0, 0.040)], (sx * 0.029, 0.034, 0), "white_gloss", seg=5, tint=tint, rot=(0, 0, -sx * 14))
                M.ball(0.0085, (sx * 0.019, 0.006, 0.046), "yellow_gloss", seg=6, rings=4)
            M.ball(0.016, (0, -0.016, 0.044), "white_gloss", seg=8, rings=5, tint="#efe6d8", squash=0.7)
        M.tube([(0.06, 0.012, 0.05), (0.11, 0.014, 0.04), (0.125, 0.05, 0.02), (0.105, 0.09, 0.015)], [0.016, 0.015, 0.013, 0.009], "white_gloss", seg=6, tint=tint, smooth_path=3)


def small_daisy():
    """Bellis perennis, as it comes up between the stones: one open, one not."""
    o = Plant()
    for top, r, face_ in (((0.03, 0.44, 0.10), 0.195, (-0.05, 0.35, 1)), ((-0.13, 0.27, 0.07), 0.0, (-0.3, 1, 0.3))):
        P = [(0, 0, 0), (top[0] * 0.3, top[1] * 0.55, top[2] * 0.1), (top[0] * 0.8, top[1] * 0.93, top[2] * 0.45), top]
        o.put(plants.tube([tuple(p) for p in spline(P, 3)], 0.0125, 5, "#6f9a49", "#8fb45c"))
        f = Plant()
        for i in range(21 if r else 9):
            a, w = i * 2.39996, rng.uniform(0.92, 1.06)
            p = plants.petal(r * w * 0.82 if r else 0.095, 0.050 if r else 0.036, 0.12, rng.uniform(-0.12, 0.10) if r else -0.2, "#fffaf0", "#f6c3cf" if i % 3 == 0 or not r else "#fff6f0", 3, 0.35, 0.0)
            how = turn("y", a) @ turn("z", (0.10 + 0.16 * (i % 2)) if r else 1.25)
            f.put(p, how @ np.array([r * 0.20 if r else 0.014, 0, 0]), how)
        if r:
            f.put(plants.dome(r * 0.31, r * 0.20, "#ffd23a", "#e79a1c", 3, 10, 0.06, rng))
        f.put(plants.dome(0.060 if r else 0.036, 0.040, "#56803a", "#7da550", 2, 8, mat="leaf"), (0, -0.004, 0), turn("x", math.pi))
        o.put(f, top, plants.toward(face_))
    for a, L in ((8, 0.20), (172, 0.19), (222, 0.22), (268, 0.17), (316, 0.23)):  # all toward the light, none into the window
        o.put(plants.leaf(L, 0.085, "#3f7433", "#77a84a", 0.15, 0.55, 4, 0.5), (0, 0.015, 0), turn("y", math.radians(a)) @ turn("z", 0.55))
    return o


M.material("gloss_sea", c="gloss", n="gloss", color="#8fe8e0", rough=0.5)


def windows():
    warm = lambda s, t: dim("#ffd79a", (0.62 + 0.38 * ease(0.0, 0.9, t)) * (1 - 0.30 * abs(2 * s - 1) ** 2))
    # ---- the workshop's left window, and a cat who heard something
    with wall("left", RED - 0.022):
        o = RED_LEFT
        stage(o, warm, watts=4.0)
        sash(o, 3)
        casing(o)
        spill(o, 20)
        x0, x1, y0, y1 = hole(o)
        for side, x in ((-1, x0), (1, x1)):
            curtain(x, 0.20, y0, y1, side, tint="#cfd8c0", hem="#6f8a68")
        cat(x1 - 0.22, y0, -0.062, 0.98, look=-24, flat=0.45)
    # ---- the right one, and on its sill one small daisy, which fills half of it
    with wall("right", RED - 0.022):
        o = RED_RIGHT
        stage(o, warm, watts=3.5)
        sash(o, 3)
        casing(o)
        spill(o, 22)
        x0, x1, y0, y1 = hole(o)
        for side, x in ((-1, x0), (1, x1)):
            curtain(x, 0.20, y0, y1, side, tint="#cfd8c0", hem="#6f8a68")
        with M.at((o["x"] + 0.13, y0 - 0.004, 0.082)):
            M.lathe([(0, 0), (0.038, 0), (0.050, 0.072), (0.056, 0.072), (0.057, 0.092), (0.049, 0.092), (0, 0.084)], (0, 0, 0), "plaster", seg=12, tint="#c4714a")
            M.grow(small_daisy(), at=(0, 0.080, 0))
    # ---- the surfing room's: the sea stands half way up the glass
    with wall("left", -OL - 0.022):
        o = SURF_LEFT
        x0, x1, y0, y1 = hole(o)
        level = y0 + 0.60
        stage(o, lambda s, t: dim("#ffc58a", 0.55 + 0.45 * t), watts=4.5)
        sash(o, 3)
        casing(o, crown=True)
        spill(o, 14, part=(0.46, 1))
        spill(o, 12, color="#62e6da", part=(0, 0.42))
        for side, x in ((-1, x0), (1, x1)):
            curtain(x, 0.24, level + 0.02, y1, side, tint="#e2705a", tie=0.12, z=-0.074)
        swell = lambda x: level + 0.020 * math.sin(x * 9 + 0.6) + 0.009 * math.sin(x * 21)
        V, F, T = [], [], []
        for i in range(29):
            x = x0 + (x1 - x0) * i / 28
            for t, c in ((0, "#0b4f63"), (0.5, "#1a93a0"), (0.86, "#4fd6cc"), (1.0, "#c9fff2")):
                V.append((x, y0 + (swell(x) - y0) * t, -0.050 - 0.006 * t))
                T.append(dim(c, 0.9 + 0.16 * n1(x * 9, t * 3)))
            V.append((x, swell(x) + 0.002, -0.094))
            T.append("#a9f4ea")
            if i:
                F += [(5 * i - 5 + j, 5 * i + j, 5 * i + j + 1, 5 * i - 4 + j) for j in range(4)]
        M.mesh(V, F, "gloss_sea", tint=T, smooth=True)
        M.light("lamp", (o["x"], y0 + 0.30, -0.034), watts=3.0, color="#7af0e2", kind="AREA", size=(o["w"] * 0.9, 0.56), look=(o["x"], y0 + 0.3, -1))
        P = [(x0 + (x1 - x0) * i / 30, swell(x0 + (x1 - x0) * i / 30) + 0.002, -0.050) for i in range(31)]
        M.tube(P, [0.004 + 0.005 * abs(n1(i * 0.9, 4)) for i in range(31)], "white_gloss", seg=5, caps=False)
        # someone's duck
        bx = x0 + 0.76
        with M.at((bx, swell(bx) + 0.012, -0.066), (0, 14, 7), (1.25, 1.25, 0.62)):
            M.ball(0.046, (0, 0.012, 0), "yellow_gloss", seg=12, rings=8, squash=0.72)
            M.lathe([(0.026, 0), (0.0, 0.05)], (0.036, 0.022, 0), "yellow_gloss", seg=8, rot=(0, 0, -62))
            M.ball(0.029, (-0.026, 0.056, 0), "yellow_gloss", seg=10, rings=8)
            M.lathe([(0.011, 0), (0.010, 0.010), (0.0, 0.026)], (-0.048, 0.052, 0.002), "yellow_gloss", seg=7, rot=(0, 0, 96), tint="#ff8a3c")
            M.ball(0.0045, (-0.040, 0.066, 0.022), "black_gloss", seg=6, rings=4)


# ================================================================ doors


def high_door():
    """A green door nine feet up. It leads nowhere, it is wet, and the post
    has been."""
    d = HIGH_DOOR
    G, t = "green_gloss", "#b9d8c4"
    with wall("right", OR - 0.022), M.at((d["x"], 2.95, 0)):
        w, h, gap = d["w"] / 2, d["h"], 0.034
        for sx in (-1, 1):
            face([(sx * w, 0, 0.004), (sx * w, h, 0.004), (sx * w, h, -0.08), (sx * w, 0, -0.08)], W, (-sx, 0, 0))
        face([(-w, h, 0.004), (w, h, 0.004), (w, h, -0.08), (-w, h, -0.08)], W, (0, -1, 0))
        face([(-w, 0, 0.02), (w, 0, 0.02), (w, 0, -0.09), (-w, 0, -0.09)], "stone", (0, 1, 0), tint="#4d5558")
        face([(-w, 0, -0.085), (w, 0, -0.085), (w, 0.08, -0.085), (-w, 0.08, -0.085)], "gloss_sea", (0, 0, 1), tint="#46cfc6")
        face([(-w, 0.07, -0.078), (w, 0.07, -0.078), (w, h, -0.078), (-w, h, -0.078)], G, (0, 0, 1), tint=0.10)  # it fits badly, but one cannot see in
        M.light("lamp", (0, 0.016, -0.03), watts=2.2, color="#6fe8dc", kind="AREA", size=(0.8, 0.02), look=(0, -0.01, 1))
        # stiles and rails stand proud of the panels
        wet = lambda p: 0.55 + 0.45 * ease(3.0, 3.5, p.y + 0.1 * n1(p.x * 8))
        z = -0.026
        a, b, c = w - 0.004, w - 0.112, 0.045
        for sx in (-1, 1):
            m = sx * (a + b) / 2
            mould(plank(a - b, 0.036, 0.004), (m, gap, z - 0.036), (m, h - 0.006, z - 0.036), (0, 0, 1), G, tint=t, shade=wet, step=0.3, caps="a")
        rails = [(gap, 0.215), (0.86, 1.00), (1.42, 1.50), (h - 0.115, h - 0.006)]
        for p, q in rails:
            mould(plank(q - p, 0.036, 0.004), (b, (p + q) / 2, z - 0.036), (-b, (p + q) / 2, z - 0.036), (0, 0, 1), G, tint=dim(t, wet(Vector((0, 2.95 + p, 0)))), caps="")
        for p, q in ((0.215, 0.86), (1.00, 1.42)):
            mould(plank(0.09, 0.036, 0.004), (0, p, z - 0.036), (0, q, z - 0.036), (0, 0, 1), G, tint=t)
            for sx in (-1, 1):  # raised fields
                x0, x1 = sorted((sx * c, sx * b))
                k = dim(t, 0.93 * wet(Vector((0, 2.95 + p, 0))))
                m = 0.035
                V = [(x0, p, z - 0.024), (x1, p, z - 0.024), (x1, q, z - 0.024), (x0, q, z - 0.024), (x0 + m, p + m, z - 0.008), (x1 - m, p + m, z - 0.008), (x1 - m, q - m, z - 0.008), (x0 + m, q - m, z - 0.008)]
                M.mesh(V, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], G, tint=k)
        # two panes with the sea's light behind them
        for sx in (-1, 1):
            x0, x1 = sorted((sx * 0.022, sx * b))
            face([(x0, 1.50, z - 0.02), (x1, 1.50, z - 0.02), (x1, h - 0.115, z - 0.02), (x0, h - 0.115, z - 0.02)], "gloss_sea", (0, 0, 1), tint="#7fe6da")
        bar(-0.022, 0.022, 1.50, h - 0.115, z - 0.03, z, G, tint=t, skip="ktb")
        M.light("lamp", (0, 1.67, z - 0.004), watts=1.0, color="#8ff2e6", kind="AREA", size=(0.62, 0.26), look=(0, 1.67, -1))
        M.light("lamp", (0, 1.67, z + 0.02), watts=5, color="#7be6da", kind="AREA", size=(0.62, 0.26), look=(0, 1.67, 1))
        # brass: a knob, a keyhole, hinges, and the letter flap
        with M.at((w - 0.058, 0.93, z), (90, 0, 0)):
            M.lathe([(0.026, 0), (0.026, 0.004), (0.011, 0.008), (0.010, 0.030), (0.024, 0.040), (0.029, 0.054), (0.022, 0.068), (0, 0.072)], (0, 0, 0), "brass", seg=14)
        M.lathe([(0.011, 0), (0.009, 0.003), (0, 0.003)], (w - 0.058, 0.845, z), "brass", seg=8, rot=(90, 0, 0))
        for y in (0.28, 1.66):
            M.cyl(0.011, 0.11, (-w + 0.004, y, z + 0.004), "brass", seg=8)
        bar(-0.14, 0.14, 1.185, 1.255, z - 0.008, z + 0.006, "brass", bevel=0.003)
        bar(-0.115, 0.115, 1.202, 1.236, z + 0.006, z + 0.008, "brass", bevel=0, tint=0.35)
        sign("letter", 0.21, (0.012, 1.262, z + 0.030), "shell_sign", rot=(-62, 4, 3), curl=0.012)
        sign("letter", 0.21, (0.012, 1.2615, z + 0.030), "shell_sign", rot=(118, 4, 3))
        sign("step", 0.30, (0, 0.545, z + 0.0128), "shell_sign", rot=(0, 0, -1.5))
        bar(-0.153, 0.153, 0.467, 0.623, z - 0.004, z + 0.011, "white_gloss", bevel=0.002, tint="#2a4a78", rot=(0, 0, -1.5))
        for sx in (-1, 1):
            screw(sx * 0.132, 0.545 - sx * 0.003, z + 0.0130, 0.007)
        # casing, and a little roof on two carved knees
        c = 0.11
        prof = [(-c / 2, 0), (-c / 2, 0.032), (-c / 2 + 0.022, 0.038), (c / 2 - 0.016, 0.031), (c / 2, 0.018), (c / 2, 0)]
        white_wet = lambda p: 0.45 + 0.55 * ease(2.95, 3.35, p.y + 0.06 * n1(p.x * 9))
        mould(prof, (-w - c / 2 + 0.004, 0, 0), (-w - c / 2 + 0.004, h, 0), (0, 0, 1), W, shade=white_wet, step=0.2)
        mould([(-u, v) for u, v in prof[::-1]], (w + c / 2 - 0.004, 0, 0), (w + c / 2 - 0.004, h, 0), (0, 0, 1), W, shade=white_wet, step=0.2)
        bar(-w - c, w + c, h, h + 0.12, 0, 0.036, W, skip="k")
        for sx in (-1, 1):
            knee = [(0, 0), (0.05, 0.0), (0.06, 0.03)] + arc(0.26, 0.03, 0.20, 180, 100, 6, 0.17)[1:] + [(0.27, 0.205), (0.27, 0.25), (0, 0.25)]
            with M.at((sx * (w + 0.045) + 0.02, h - 0.12, 0.03), (0, -90, 0)):
                sawn(knee, 0.04, W, soft=0.004, back=True)
        slab = [(-w - 0.18, h + 0.13, 0.33), (w + 0.18, h + 0.13, 0.33), (w + 0.18, h + 0.26, 0.0), (-w - 0.18, h + 0.26, 0.0)]
        T = Vector((0, 0.026, 0))
        up = [Vector(p) + T for p in slab]
        face(slab, W, (0, -1, 0.0), grain="x", tint=0.95)
        face([slab[0], slab[1], up[1], up[0]], W, (0, 0, 1), grain="x")
        face(up, W, (0, 1, 0.4), grain="x", jitter=False)
        for i, j, o in ((0, 3, -1), (1, 2, 1)):
            face([slab[i], slab[j], up[j], up[i]], W, (o, 0, 0))
        # one lamp, for whoever comes
        with M.at((0, h + 0.075, 0.036), (90, 0, 0)):
            M.lathe([(0.040, 0), (0.034, 0.012), (0.012, 0.018), (0.012, 0.05)], (0, 0, 0), "iron", seg=10)
        M.lathe([(0.088, -0.005), (0.080, 0.018), (0.045, 0.050), (0.020, 0.062), (0.0, 0.066)], (0, h + 0.045, 0.115), "green_gloss", seg=16, tint=t)
        M.lathe([(0.080, 0.016), (0.044, 0.046), (0.0, 0.056)][::-1], (0, h + 0.045, 0.115), "white_gloss", seg=16)
        M.ball(0.027, (0, h + 0.050, 0.115), "bulb", seg=10, rings=7)
        M.light("lamp", (0, h + 0.020, 0.125), watts=26, color="#ffc27a", radius=0.035)
    M.anchor("door_out", (OR + 0.004, 2.967, 0.80))

    # the doorstep: a granite slab on two timber knees, and what the water made of it
    with wall("right", OR), M.at((d["x"], 2.95, 0)):
        s = 0.62
        rows = []
        for zz, yy in ((0.0, 0.0), (0.12, -0.004), (0.215, -0.008), (0.243, -0.020), (0.250, -0.042), (0.246, -0.085), (0.0, -0.085)):
            rows.append([(-s + 2 * s * i / 10, yy - (0.010 * math.exp(-((2 * i / 10 - 1) / 0.45) ** 2) if yy > -0.05 else 0) + 0.003 * n1(i * 1.3, zz * 9), zz) for i in range(11)])
        wetness = lambda i: dim("#c9ccd0", 0.34 + 0.45 * ease(0.35, 1.0, abs(2 * i / 10 - 1)))
        grid_mesh(rows, "stone", up=(0, 1, 0.3), tint=[wetness(i) for _ in rows for i in range(11)])
        for sx in (-1, 1):
            face([(sx * s, 0, 0), (sx * s, -0.008, 0.215), (sx * s, -0.042, 0.25), (sx * s, -0.085, 0.246), (sx * s, -0.085, 0)], "stone", (sx, 0, 0), tint=0.6)
            with M.at((sx * 0.44 + 0.03, -0.285, 0.0), (0, -90, 0)):
                sawn([(0, 0), (0.045, 0.0)] + arc(0.235, 0.0, 0.19, 180, 95, 6, 0.155)[1:] + [(0.235, 0.20), (0, 0.20)], 0.06, "old_timber", soft=0.005, back=True, tint=0.62)


def surfboard():
    """One got away from them. Its nose came out here."""
    with wall("right", OR), M.at((BURST["x"], BURST["y"], 0)):
        # the hole: splintered at the rim, and the lit sea at the bottom of it
        n, jag = 16, [rng.uniform(0.96, 1.16) for _ in range(16)]
        ring = lambda rx, ry, z, k: [(rx * math.cos(2 * math.pi * i / n) * (jag[i] if k else 1), ry * math.sin(2 * math.pi * i / n) * (jag[i] if k else 1), z) for i in range(n)]
        V = ring(0.37, 0.215, 0.003, 1) + ring(0.245, 0.137, 0.0035, 0) + ring(0.235, 0.130, -0.09, 0) + [(0.03, 0.01, -0.09)]
        F = [(k * n + i, k * n + (i + 1) % n, k * n + n + (i + 1) % n, k * n + n + i) for k in (0, 1) for i in range(n)] + [(2 * n + i, 2 * n + (i + 1) % n, 3 * n) for i in range(n)]
        M.mesh(V, F, "gloss_sea", tint=["#1a1208"] * n + ["#0d1c1c"] * n + ["#1f7c80"] * n + ["#8ff5ea"])
        M.light("lamp", (0.06, -0.02, -0.045), watts=2.0, color="#6fe8dc", radius=0.03)
        for k in range(10):
            # the broken boards: rooted at the rim, once they met in the middle
            a = 2 * math.pi * (k + rng.uniform(-0.2, 0.2)) / 10
            x, y, L, w = 0.35 * math.cos(a), 0.20 * math.sin(a), rng.uniform(0.13, 0.24), rng.uniform(0.07, 0.12)
            pts = [(-0.04, -w / 2), (L * 0.45, -w / 2)] + [(L * rng.uniform(0.55, 1.0), -w / 2 + w * j / 5) for j in range(1, 5)] + [(L * 0.5, w / 2), (-0.04, w / 2)]
            with M.at((x, y, 0.012), (0, 0, math.degrees(math.atan2(-y, -x)))), M.at((0, 0, 0), (0, -rng.uniform(48, 98), 0)):
                sawn(pts, 0.014, "ochre", soft=0.002, back=True, tint=rng.uniform(0.85, 1.05), grain="x")
        nails([(x + rng.uniform(-0.02, 0.02), y) for x in (-0.52, 0.52) for y in (-0.16, 0.0, 0.14)], 0.0225, r=0.006)
        # the board itself
        with M.at((0.02, -0.01, -0.05), (0, -24, 0)), M.at((0, 0, 0), (-15, 0, 0)), M.at((0, 0, 0), (0, 0, 24)):
            L, seg, rows, tints = 0.86, 16, [], []
            for i in range(15):
                s = 1 - (i / 14) ** 1.25  # crowd the rings toward the tip
                rise = 0.075 * s ** 2.2
                th = 0.034 * (1 - s) ** 0.45
                w = 0.255 * max(0.0, 1 - s ** 2.1) ** 0.62
                row = []
                for j in range(seg):
                    a = 2 * math.pi * j / seg
                    c, q = math.cos(a), math.sin(a)
                    row.append((w * math.copysign(abs(c) ** 0.8, c), rise + th * q, s * L))
                    u = abs(c)
                    col = "#f4ead6"
                    if q > 0 and u < 0.16:
                        col = "#8a5a34"
                    elif s > 0.80:
                        col = "#e2604a"
                    elif 0.70 < s < 0.77:
                        col = "#1f8f93"
                    tints.append(col)
                rows.append(row)
            V = [p for r in rows for p in r]
            F = [(i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j) for i in range(14) for j in range(seg)]
            solid(V, F, "white_gloss", tint=tints, smooth=True)


def tide_staff():
    """How high the sea stands indoors, for those who are thinking of opening
    the door. The fish hangs on a wire from a float on the other side of the
    wall: the part "tide", which rides up and down with the swell."""
    with wall("right", OR):
        x, y0, y1, z = 0.40, 3.115, 6.265, 0.0278
        mould(plank(0.135, 0.026, 0.004), (x, y0, 0), (x, y1, 0), (0, 0, 1), W, caps="ab", tint="#f3eee2", shade=lambda p: 0.80 + 0.20 * ease(3.1, 3.9, p.y) + 0.05 * n1(p.y * 3), step=0.3)
        V, F, T = [], [], []
        for i in range(31):  # a step for every decimetre, left and right by turns, red for the whole metre
            y, k, a = y0 + 0.02 + 0.1 * i, len(V), -0.0615 if i % 2 else 0.0
            V += [(x + a, y, z), (x + a + 0.0615, y, z), (x + a + 0.0615, y + 0.1, z), (x + a, y + 0.1, z)]
            F.append((k, k + 1, k + 2, k + 3))
            T += [dim("#c23a24" if i % 10 == 9 else "#2c2f31", rng.uniform(0.85, 1.3))] * 4
        M.mesh(V, F, W, tint=T)
        for m in (1, 2, 3):  # enamel, one numeral each
            y = y0 + 0.02 + m
            bar(x + 0.085, x + 0.235, y - 0.080, y + 0.080, 0.004, 0.018, "white_gloss", bevel=0.004, rot=(0, 0, rng.uniform(-3, 3)))
            M.text(str(m), 0.135, (x + 0.160, y - 0.048, 0.0185), "black_gloss", depth=0.002)
            for sx in (-1, 1):
                screw(x + 0.160 + sx * 0.060, y + 0.062, 0.0185, 0.006, "iron")
        # the wire over its wheel, and the lead that keeps it straight
        w = x - 0.100
        M.tube([(w, y1 + 0.030, -0.01), (w, y1 + 0.030, 0.050), (w, 3.20, 0.040)], 0.0032, "iron", seg=3, caps=False)
        with M.at((w, y1 + 0.012, 0.030), (0, 0, 90)):
            M.lathe([(0.0, -0.010), (0.034, -0.010), (0.024, 0.0), (0.034, 0.010), (0.0, 0.010)], (0, 0, 0), "brass", seg=12)
        bar(w - 0.022, w - 0.014, y1 - 0.05, y1 + 0.045, 0.0, 0.045, "iron", bevel=0, skip="k")
        M.lathe([(0.0, -0.10), (0.020, -0.092), (0.022, -0.03), (0.008, 0.0), (0.0, 0.004)], (w, 3.21, 0.040), "tin", seg=8, tint="#7c8488")
        for y in (4.985, 5.735):  # two storms nobody forgets: how high it stood
            bar(x - 0.345, x - 0.175, y - 0.040, y + 0.040, 0.004, 0.018, "white_gloss", bevel=0.004, rot=(0, 0, rng.uniform(-2, 2)))
            M.tube([(x - 0.330 + 0.0117 * i, y + 0.010 * math.sin(i * 1.35), 0.0185) for i in range(13)], 0.0055, "white_gloss", seg=4, tint="#2a5a9a", caps=False)
            bar(x - 0.170, x - 0.112, y - 0.004, y + 0.004, 0.0, 0.020, "white_gloss", bevel=0, tint="#2a5a9a")
        at = (w, 4.53, 0.040)  # level with the sea in the window on the other side
    p = Vector((OR + at[2], at[1], -at[0]))
    with M.part("tide", origin=tuple(p)):
        with wall("right", OR), M.at(at):
            fish = [(0.092, 0.004), (0.070, 0.030), (0.030, 0.046), (-0.010, 0.046), (-0.018, 0.066), (-0.050, 0.058), (-0.058, 0.032), (-0.092, 0.012), (-0.140, 0.048), (-0.132, 0.0), (-0.146, -0.044), (-0.094, -0.012), (-0.050, -0.032), (-0.006, -0.044), (0.040, -0.038), (0.074, -0.018)]
            sawn(fish, 0.020, "white_gloss", at=(0, 0, 0.004), soft=0.004, back=True, tint="#c8321e", grain="x")
            for a, b, c, d, h, t in ((-0.052, -0.040, -0.024, 0.030, 0.0245, "#f4e8d2"), (-0.028, -0.016, -0.032, 0.036, 0.0245, "#f4e8d2"), (0.050, 0.062, 0.002, 0.016, 0.0245, "#ffffff"), (0.054, 0.060, 0.005, 0.012, 0.025, "#141414")):  # two bands and an eye
                face([(a, c, h), (b, c, h), (b, d, h), (a, d, h)], "white_gloss", (0, 0, 1), tint=t)
    M.anchor("tide", tuple(p))


def yard_lamp(x, y, watts):
    """An enamel shade on a swan neck."""
    with M.at((x, y, 0.22)):
        M.lathe([(0.032, 0), (0.026, 0.008), (0, 0.010)], (0, 0.01, -0.22), "iron", seg=8, rot=(90, 0, 0))
        M.tube([(0, 0.01, -0.22), (0, 0.10, -0.14), (0, 0.09, -0.02), (0, 0.02, 0)], 0.009, "iron", seg=5, smooth_path=3)
        M.lathe([(0.115, -0.045), (0.108, -0.030), (0.055, 0.010), (0.024, 0.030), (0.0, 0.034)], (0, 0, 0), "white_gloss", seg=14, tint="#3f6f62")
        M.lathe([(0.108, -0.034), (0.05, 0.004), (0, 0.022)], (0, 0, 0), "white_gloss", seg=14)
        M.lathe([(0, -0.063), (0.018, -0.056), (0.028, -0.036), (0.020, -0.016), (0.012, 0.0), (0.012, 0.022)], (0, 0, 0), "bulb", seg=8)
        M.light("lamp", (0, -0.065, 0.01), watts=watts, color="#ffc27a", radius=0.03)


# ================================================================ roof

# In roof coordinates x climbs the left slope and is 0 at the ridge (so a place
# s metres down the slope is x = -s), y stands out from it, z is the world's z.


@contextlib.contextmanager
def roof():
    with M.at((0, 10.15, 0), (0, 0, ALPHA)):
        yield


CAP_END = 0.18  # the ridge tiles stop here
SWEEP = -1.24  # where the chimney sweep goes up, wall and roof
EAVE = SLOPE + 0.055  # where the lowest tiles end
GUTTER = (-3.435, 7.115, 0.062)  # x and y of its middle, and its radius
PIPE, BARREL = -0.66, (-3.13, -0.40)  # z of the downpipe; x and z of what it runs into
EXPO, LONG = 0.315, 0.375  # of a tile: how much is seen, how long it is
TZ0, TZ1, COLS = -2.55, 2.30, 24  # the tiles from the back to the front
WAVE = [0.0, 0.008, 0.030, 0.042, 0.036, 0.012, 0.0]  # across one of them
SLID, TINNED = (2, 17), (9, 19)  # (course, column): the one that has slipped, and the one that a tin lid stands in for


def on_tiles(s, z):
    """How far out from the slope the tiles reach, s metres down and at z."""
    low = EAVE - math.floor((EAVE - s) / EXPO) * EXPO
    f = min(5.999, max(0.0, (z - TZ0) / (TZ1 - TZ0) * COLS % 1 * 6))
    i = int(f)
    return 0.020 + 0.030 * (s - low + LONG) / LONG + WAVE[i] + (WAVE[i + 1] - WAVE[i]) * (f - i)


GOLD, GREY = "#e2a637", "#c2c79f"
COLONIES = ((3.72, 2.06, 0.25, 15, GOLD), (2.20, 1.98, 0.19, 10, GOLD), (3.20, 0.98, 0.30, 20, GREY), (1.05, 0.55, 0.32, 22, GREY), (0.78, 1.72, 0.23, 14, GOLD), (2.86, -0.18, 0.32, 20, GREY), (1.86, -0.74, 0.22, 12, GOLD),
            (3.86, -1.45, 0.26, 12, GREY), (0.52, 1.02, 0.17, 9, GOLD), (3.30, 1.62, 0.20, 12, GREY), (0.60, -1.70, 0.24, 12, GREY), (1.70, 1.02, 0.20, 11, GREY), (2.66, 1.22, 0.15, 9, GOLD), (0.45, 2.10, 0.19, 12, GREY))  # of lichen: s, z, how far it has come, how many


def weathered(t, s, z):
    """A clay tile of the colour t after a hundred summers at s and z: the sun
    has bleached it by the ridge, the rain has greened it by the eave."""
    t = mixc(t, "#efc8a6", 0.62 * ease(3.1, 0.2, s + 0.7 * n1(s, z * 0.8, 3)))
    t = mixc(t, "#7b7050", 0.58 * ease(3.0, 4.6, s + 0.8 * n1(s * 1.3, z, 8)))
    t = mixc(t, "#5a473d", 0.55 * ease(0.34, 0.10, abs(z + 1.98)) * ease(1.5, 2.0, s))  # soot, below the chimney
    for s1, z1, r, _, c in COLONIES:
        t = mixc(t, c, 0.30 * math.exp(-2.2 * ((s - s1) ** 2 + (z - z1) ** 2) / r**2))
    return t


def tiles():
    """Clay pantiles made by hand, no two alike, and nine of them new."""
    pitch, m = (TZ1 - TZ0) / COLS, len(WAVE)
    new = {(r, c) for r, a, b in ((5, 14, 16), (6, 13, 16), (7, 14, 15)) for c in range(a, b + 1)}
    for r in range(math.ceil(EAVE / EXPO)):
        low = EAVE - r * EXPO  # the lower end of this course
        up = max(low - LONG, 0.02)
        for c in range(COLS):
            z, s = TZ0 + c * pitch, low - EXPO / 2
            t = weathered(mixc("#d57c54", "#a2563e", min(1, max(0, rng.gauss(0.42, 0.28)))), s, z + pitch / 2)
            if (r, c) in new:
                t = mixc("#ee8a58", "#dd7048", rng.random())
            elif rng.random() < 0.06:
                t = mixc(t, "#826c5a", 0.6)
            dz, lift, turn = rng.uniform(-0.003, 0.003), rng.uniform(0, 0.006), rng.uniform(-0.008, 0.008)
            slip = rng.uniform(-0.004, 0.004)
            if (r, c) == TINNED:
                continue
            chip = rng.choice((0, m - 1)) if rng.random() < 0.05 else None  # a corner is gone
            V = []
            for s, h, k in ((up, 0.020, 1), (low - 0.012, 0.047 + lift, 1), (low, 0.041 + lift, 1), (low - 0.004, 0.026 + lift, 0.92)):
                for i, w in enumerate(WAVE):
                    short = 0.055 * max(0.0, 1 - abs(i - chip) / 2) if chip is not None and s > up else 0
                    V.append(Vector((-s - slip + short, h + w * k, z + dz + i / (m - 1) * (pitch + 0.012) + turn * (s - up) / LONG)))
            if (r, c) == SLID:
                on = Vector((-up, 0, z + pitch / 2))
                V = [Matrix.Translation(on + Vector((-0.150, 0.014, 0.012))) @ Matrix.Rotation(math.radians(9), 4, "Y") @ (v - on) for v in V]
                face([(-up - 0.20, 0.012, z - 0.02), (-up + 0.02, 0.012, z - 0.02), (-up + 0.02, 0.012, z + pitch + 0.02), (-up - 0.20, 0.012, z + pitch + 0.02)], "old_timber", (0, 1, 0), tint=0.35)  # the batten it hung on
            F = [(j * m + i, (j + 1) * m + i, (j + 1) * m + i + 1, j * m + i + 1) for j in range(3) for i in range(m - 1)]
            M.mesh(V, F, "plaster", tint=t, smooth=True, grain="x")
            if r == 0:  # the open ends at the eave are plugged with mortar
                face([(-low + 0.02, 0.02, z), (-low + 0.02, 0.02, z + pitch), (-low + 0.02, 0.055, z + pitch * 0.7), (-low + 0.02, 0.055, z + pitch * 0.3)], "plaster", (-1, 0, 0), tint="#8b857c")
    # the lid of a biscuit tin, hammered half flat. It is the best tile of them all: it has never leaked
    r, c = TINNED
    s0, z0 = EAVE - r * EXPO, TZ0 + c * pitch + pitch / 2
    rows, T = [], []
    for i in range(6):
        for_s = s0 + 0.030 - 0.42 * i / 5
        row = []
        for j in range(6):
            q = (j / 5 - 0.5) * 0.275
            edge = (i in (0, 5)) + (j in (0, 5))
            curl = 0.050 if (i, j) == (0, 0) else 0.014 if (i, j) in ((0, 1), (1, 0)) else 0.0
            row.append((-for_s, 0.070 + 0.010 * n1(i * 0.9, j * 0.8, 4) + 0.030 * (1 - i / 5) + curl, z0 + q + 0.016 * (i / 5 - 0.5)))
            T.append(mixc("#8fb7c4", "#efe3c4", 0.9 if edge == 0 and 0 < (i + j) % 3 else 0.0) if edge < 2 and n1(i * 1.7, j * 1.3, 9) < 0.35 else "#a98d74")
        rows.append(row)
    grid_mesh(rows, "white_gloss", tint=T)
    M.tube([Vector(p) for p in [rows[0][j] for j in range(6)] + [rows[i][5] for i in range(1, 6)]], 0.008, "tin", seg=5, tint="#b9bcb8")
    M.tube([Vector(rows[i][0]) for i in range(6)], 0.008, "tin", seg=5, tint="#b9bcb8")
    for i, j in ((1, 4), (4, 1), (4, 4), (3, 4)):
        M.lathe([(0.011, 0), (0.008, 0.004), (0, 0.005)], tuple(Vector(rows[i][j]) + Vector((0, 0.001, 0))), "tin", seg=6, tint="#6d675f")


# ---- what grows on it


def moss(at, size, high=0.14, turn=0.0, rot=(0, 0, 0), stalks=0, tint=1.0, long=1.0, fuzz=1.0):
    """A cushion of moss, life size: as large as a pillow. Its rim is soft
    with the tips of its shoots. stalks: it is in fruit."""
    seg, rings = (7, 1) if size < 0.06 else (10, 3) if size < 0.14 else (14, 4)
    seed = rng.random() * 60
    with M.at(at, rot), M.at((0, 0, 0), (0, turn, 0)):
        lump = lambda a: 1 + 0.22 * n1(math.cos(a) * 1.1, math.sin(a) * 1.1, seed) + 0.10 * n1(math.cos(a) * 2.6, math.sin(a) * 2.6, seed)

        def place(a, q):
            r = size * lump(a) * q
            x, z = r * math.cos(a) * long, r * math.sin(a)
            h = high * (1 - q**2.4) ** 0.62 * (1 + 0.30 * n1(x / size * 1.7, z / size * 1.7, seed + 3))
            return Vector((x, h - 0.022 * q**6, z))

        V, T = [], []
        for j in range(rings + 1):
            q = math.sin(math.pi / 2 * (1 - j / (rings + 0.55)))
            for i in range(seg):
                V.append(place(2 * math.pi * (i + 0.5 * (j % 2)) / seg, q))
                T.append(dim(tint, (0.52, 0.86, 1.0, 1.1, 1.15)[min(4, j)] * rng.uniform(0.92, 1.08)))
        V.append(place(0, 0))
        T.append(dim(tint, 1.1))
        F = [(j * seg + i, (j + 1) * seg + i, (j + 1) * seg + (i + 1) % seg, j * seg + (i + 1) % seg) for j in range(rings) for i in range(seg)]
        F += [(rings * seg + i, (rings + 1) * seg, rings * seg + (i + 1) % seg) for i in range(seg)]
        solid(V, F, "shell_moss", tint=T, smooth=True)
        # the tips: blades no wider than a hair, and the sun gets into them
        B, G, C = [], [], []
        for _ in range(int(fuzz * 340 * size)):
            a, q = rng.uniform(0, 6.283), math.sqrt(rng.uniform(0.05, 1.0))
            p = place(a, q * 0.97)
            out = Vector((math.cos(a) * q, 0.9 - 0.5 * q, math.sin(a) * q)) + Vector([rng.uniform(-0.35, 0.35) for _ in range(3)])
            side = out.cross(Vector((rng.uniform(-1, 1), 0.3, rng.uniform(-1, 1)))).normalized() * 0.007
            b, l = len(B), rng.uniform(0.026, 0.050)
            B += [p - side, p + side, p + out.normalized() * l]
            G.append((b, b + 1, b + 2))
            k = tint_of(mixc("#6f8a2e", "#a9b548", rng.random()))
            C += [dim(k, 0.55), dim(k, 0.55), k]
        M.mesh(B, G, "leaf", tint=[tuple(u * v for u, v in zip(c, tint_of(tint))) for c in C], smooth=True, jitter=False)
        a, tall = rng.uniform(0, 6.283), rng.uniform(0.145, 0.185)
        for _ in range(stalks):  # in fruit: a crowd of threads, as high as one another, and every head nods the same way
            p = place(rng.uniform(0, 6.283), rng.uniform(0.0, 0.66))
            b, l = a + rng.uniform(-0.6, 0.6), tall * rng.uniform(0.80, 1.12)
            nod = Vector((math.cos(b), 0, math.sin(b)))
            top = p + Vector((rng.uniform(-0.016, 0.016), l, rng.uniform(-0.016, 0.016))) + nod * 0.012
            M.tube([p, top, top + nod * 0.016 + Vector((0, 0.002, 0))], [0.0030, 0.0024, 0.0026], "leaf", seg=3, tint="#8a5a30", caps=False)
            q = top + nod * 0.016
            M.tube([q, q + nod * 0.012 + Vector((0, -0.010, 0)), q + nod * 0.019 + Vector((0, -0.038, 0))], [0.003, 0.0090, 0.0035], "leaf", seg=4, tint="#a39a42", caps=False)


def lichen(s, z, r, n, c):
    """A colony of small round crusts, the largest in the middle. It takes a
    hundred years, and it is in no hurry to get across the edge of a tile."""
    V, F, T = [], [], []
    for k in range(n):
        q = rng.uniform(0.036, 0.046) if k < 3 else rng.uniform(0.012, 0.034)
        d, a = r * (0.16 * k if k < 3 else 0.25 + 0.80 * math.sqrt(rng.random())), rng.uniform(0, 6.283)
        s1, z1 = s + d * math.cos(a), min(TZ1 - q - 0.01, z + d * math.sin(a))
        low = EAVE - math.floor((EAVE - s1) / EXPO) * EXPO
        s1 = min(max(s1, low - EXPO + q + 0.02), low - q - 0.008)
        b, m, t = len(V), 8 if k < 3 else 6, rng.uniform(0.85, 1.1)
        edge = mixc(c, weathered("#bd6b4a", s1, z1), 0.45)
        for i in range(m + 1):  # its middle, and then its rim, which lies close
            u = 2 * math.pi * i / m + k
            w = q * rng.uniform(0.84, 1.12) if i < m else 0
            V.append((-s1 - w * math.cos(u), on_tiles(s1 + w * math.cos(u), z1 + w * math.sin(u)) + (0.0048 if i < m else 0.0092), z1 + w * math.sin(u)))
            T.append(dim(edge if i < m else c, t))
        F += [(b + m, b + i, b + (i + 1) % m) for i in range(m)]
    a, b, c = (Vector(V[k]) for k in F[0])
    M.mesh(V, F if (b - a).cross(c - a).y > 0 else [f[::-1] for f in F], "plaster", tint=T)


def roof_life():
    with roof():
        # in the hollows, low down where it stays damp, and behind whatever holds the rain
        # (no lower than that, or it grows through the ceiling of the attic)
        for s, z, r, h, k in ((4.28, 1.98, 0.155, 0.10, 0), (4.36, 1.55, 0.19, 0.13, 7), (4.10, 0.38, 0.24, 0.15, 9), (4.40, 0.02, 0.13, 0.09, 0), (4.30, -0.55, 0.22, 0.14, 0), (4.18, -1.95, 0.25, 0.15, 0), (4.42, -1.62, 0.13, 0.09, 0),
                              (3.52, 0.66, 0.13, 0.08, 0), (3.46, -0.62, 0.21, 0.12, 6), (3.05, 0.18, 0.11, 0.07, 0), (2.75, -2.10, 0.20, 0.12, 0), (2.40, -0.36, 0.15, 0.09, 0), (1.62, 0.34, 0.12, 0.07, 0), (1.48, -2.30, 0.17, 0.12, 0),
                              (0.98, -0.72, 0.14, 0.08, 0), (1.22, 1.62, 0.10, 0.06, 0)):
            moss((-s, max(0.024, on_tiles(s, z) - 0.030), z), r, h, turn=rng.uniform(0, 360), stalks=k, long=rng.uniform(0.85, 1.25), tint=mixc("#ffffff", "#e6e0a0", rng.random()))
        for colony in COLONIES:
            lichen(*colony)
        # and everywhere a little of it in the foot of a step, where a drop stays hanging
        for r in range(13):
            for c in range(COLS):
                if rng.random() < 0.28 * ease(13.5, 1.0, r):
                    s, z = EAVE - r * EXPO + 0.012, TZ0 + (c + rng.uniform(-0.12, 0.22)) * (TZ1 - TZ0) / COLS
                    if s < EAVE and abs(z - SWEEP) > 0.24 and TZ0 + 0.1 < z < TZ1 - 0.06:
                        moss((-s, max(0.024, on_tiles(s + 0.02, z) - 0.014), z), rng.uniform(0.030, 0.052), rng.uniform(0.026, 0.048), turn=90, long=rng.uniform(1.3, 2.4), fuzz=0.8, tint=mixc("#f2f0c8", "#b9c08a", rng.random()))
    # along the ridge, where the mortar has cracked: this is what one sees against the evening
    for z, x, r, h, k, l in ((2.02, -0.045, 0.125, 0.115, 11, 1.0), (1.79, -0.075, 0.090, 0.075, 0, 0.9), (1.12, -0.040, 0.135, 0.120, 0, 1.1), (0.94, 0.045, 0.085, 0.080, 9, 1.0), (0.42, -0.050, 0.145, 0.130, 14, 1.1), (0.22, -0.020, 0.090, 0.090, 0, 1.0)):
        moss((x, 10.165 + math.sqrt(max(0.0, 0.110**2 - x * x)) - 0.030, z), r, h, turn=rng.uniform(0, 360), stalks=k, long=l, tint=mixc("#ffffff", "#f0e6a8", rng.random()))


def scroll(cx, cy, r, z, turns=1.6, a0=90, mat=W, thick=0.010, hand=1):
    """A carved volute: a ridge that winds in on itself."""
    P, R = [], []
    n = int(turns * 12)
    for i in range(n + 1):
        t = i / n
        a = math.radians(a0) + hand * t * turns * 2 * math.pi
        q = r * (1 - 0.86 * t**0.85)
        P.append((cx + q * math.cos(a), cy + q * math.sin(a), z))
        R.append(thick * (1 - 0.45 * t))
    M.tube(P, R, mat, seg=5, caps=True)


def bargeboard(z, facing):
    """The white board that closes the gable edge, scalloped along its foot and
    ending in a curl like a breaking wave."""
    with roof():
        n, s0, s1 = 27, 0.12, 4.36
        foot = []
        for i in range(n):
            a, b = s1 - (s1 - s0) * i / n, s1 - (s1 - s0) * (i + 1) / n
            foot += [(-(a + (b - a) * t), -0.118 - 0.030 * math.sin(math.pi * t) ** 0.7) for t in (0.0, 0.18, 0.5, 0.82)]
        # the curl: over the top of the disc, round its nose, back under with a hollow
        cx, cy, r = -4.68, 0.035, 0.115
        head = [(-4.30, 0.078), (-4.46, 0.082), (-4.56, 0.105)] + arc(cx, cy, r, 62, 262, 11) + [(-4.60, -0.055), (-4.545, -0.048), (-4.50, -0.075)] + arc(-4.445, -0.105, 0.052, 160, 330, 6)
        pts = [(0.095, 0.078)] + head + foot + [(-s0, -0.118), (-0.105, -0.147)]
        with M.at((0, 0, z), (0, 0 if facing > 0 else 180, 0)):
            q = pts if facing > 0 else [(-x, y) for x, y in pts]
            sawn(q, 0.032, W, soft=0.004, back=True, grain="x")
            k = 1 if facing > 0 else -1
            scroll(cx * k, cy, 0.092, 0.034, turns=1.7, a0=80 if facing > 0 else 100, hand=k)
            # a second, narrower board under the tiles
            mould([(0, 0), (0, 0.016), (0.012, 0.022), (0.050, 0.022), (0.058, 0.0)], *(((-0.08, 0.018, 0.032), (-4.46, 0.018, 0.032)) if facing > 0 else ((4.46, 0.018, 0.032), (0.08, 0.018, 0.032))), (0, 0, 1), W, caps="ab")


def gutter():
    """A half-round gutter on iron hooks, bent where somebody leaned a ladder
    to fetch a ball. Nobody has been up with the bucket for years: whatever the
    roof lets go of stays in it, and some of that has begun to grow."""
    dip = lambda z: -0.030 * math.exp(-(((z - 1.0) / 0.40) ** 2)) - 0.012 * (2.3 - z) / 4.8
    out = lambda z: 0.018 * math.exp(-(((z - 1.0) / 0.42) ** 2))
    X, Y, r = GUTTER
    zs = [2.33 - 4.88 * i / 18 for i in range(19)]
    for rad, toward in ((r, -1), (r - 0.005, 1)):
        rows = [[(X - out(z) + rad * math.cos(a), Y + dip(z) + rad * math.sin(a), z) for a in [math.radians(178 + 184 * j / 8) for j in range(9)]] for z in zs]
        worn = [mixc("#b9bdb8", "#93907f", ease(-0.1, 0.7, n1(z * 1.4, j * 0.5))) for z in zs for j in range(9)]
        grid_mesh(rows, "tin", up=(0, toward, 0), tint=worn)
    M.tube([(X - out(z) - r, Y + dip(z), z) for z in zs], 0.007, "tin", seg=5, tint="#c4c7c2")
    for z, o in ((2.33, 1), (-2.55, -1)):
        face([(X - out(z) + r * math.cos(a), Y + dip(z) + r * math.sin(a), z) for a in [math.radians(180 + 180 * j / 8) for j in range(9)]], "tin", (0, 0, o), tint="#b9bdb8")
    for z in (2.0, 1.35, 0.55, -0.15, -0.85, -1.55, -2.2):  # hooks, one torn loose
        P = [(X - out(z) + (r + 0.004) * math.cos(a), Y + dip(z) + (r + 0.004) * math.sin(a), z) for a in [math.radians(180 + 180 * j / 6) for j in range(7)]]
        M.tube(P + [(X + 0.10, Y + 0.075 + (0.05 if z == 1.35 else 0), z)], 0.0055, "iron", seg=4, caps=False)
    # moss, and behind each of its cushions the leaves that could not get past
    for z, l, h, k in ((1.62, 1.6, 0.105, 3), (0.72, 1.9, 0.12, 5), (-0.28, 1.5, 0.10, 0), (-1.75, 2.0, 0.11, 2)):
        moss((X, Y + dip(z) - 0.035, z), 0.066, h, turn=90, long=l, stalks=k)
    # one lies on the tiles with its stalk in the gutter, one hangs out of it, one is draped along the eave
    for at, along, up, L, c in (((-3.390, 7.240, 1.33), (0.64, 0.77, 0.10), (-0.76, 0.64, 0), 0.52, ("#b08a2a", "#d9b648")), ((X - 0.01, Y + 0.010, 0.36), (-0.95, 0.13, 0.27), (0.10, 0.80, -0.60), 0.45, ("#7f9a34", "#b9bf52")),
                                ((-3.425, 7.200, -1.52), (0.0, 0.03, 1.0), (-0.70, 0.71, 0), 0.49, ("#a2662c", "#cf9a4a"))):
        M.grow(Plant().put(birch_leaf(L, *c), how=framed(along, up)), at=at)
    for z, h in ((1.02, 0.42), (0.90, 0.30), (-0.52, 0.36), (-0.62, 0.50)):  # birches, this year's
        M.grow(seedling(h), at=(X - out(z), Y + dip(z) - 0.02, z), turn=rng.uniform(0, 360))
    # a shuttlecock that was given up for lost
    with M.at((X + 0.02, Y + dip(-0.05) + 0.045, -0.06), (-52, 20, 0)):
        M.lathe([(0, -0.035), (0.020, -0.030), (0.027, -0.014), (0.027, 0.0), (0, 0.002)], (0, 0, 0), "cloth", seg=10, tint="#f0e2c0")
        for i in range(9):
            a = 2 * math.pi * i / 9
            c, s = math.cos(a), math.sin(a)
            M.mesh([(0.018 * c, 0, 0.018 * s), (0.036 * c - 0.014 * s, 0.05, 0.036 * s + 0.014 * c), (0.062 * c - 0.019 * s, 0.115, 0.062 * s + 0.019 * c), (0.062 * c + 0.017 * s, 0.118, 0.062 * s - 0.017 * c), (0.036 * c + 0.014 * s, 0.05, 0.036 * s - 0.014 * c)], [(0, 1, 2, 3, 4), (4, 3, 2, 1, 0)], "petal", tint="#f6f1e2")


def birch_leaf(L=0.5, a="#7f9a34", b="#b9bf52"):
    """Broad at the foot, pointed, its edge sawn. Lies along +x, face up."""
    n, w = 9, L * 0.42
    half = [w * math.sin(min(1, k * 2.2 + 0.05) * math.pi / 2) * (1 - max(0, k - 0.30) / 0.70) ** 0.85 for k in [i / n for i in range(n + 1)]]
    V, T, F = [], [], []
    for i, h in enumerate(half):
        k = i / n
        y = 0.10 * L * math.sin(k * 3.0) - 0.16 * L * k * k
        saw = 0.022 * L * (1 if i % 2 else -1) * (0 < i < n)
        V += [(L * k - saw, y + 0.10 * h, -h * (1 + 0.16 * (i % 2))), (L * k, y, 0), (L * k + saw, y + 0.13 * h, h * (1 + 0.16 * (i % 2)))]
        c = mixc(a, b, k * 0.6 + 0.25 * (i % 2))
        T += [c, dim(mixc(a, b, 1), 1.15), c]
    for i in range(n):
        F += [(3 * i + j, 3 * i + j + 1, 3 * i + j + 4, 3 * i + j + 3) for j in (0, 1)]
    o = Plant().add(V, F, T)
    return o.put(plants.tube([(0, 0, 0), (-0.12 * L, 0.01, 0.02 * L), (-0.30 * L, 0.05 * L, 0.05 * L)], 0.009, 4, a))


def seedling(h):
    """Two round leaves that came out of the seed, and the first real ones."""
    o, top = Plant(), np.array([0.04 * h, h, 0.03 * h])
    o.put(plants.tube([(0, 0, 0), (-0.03 * h, h * 0.5, 0.02 * h), top], [0.008, 0.007, 0.005], 4, "#a5623c", "#7d9a3c"))
    for s in (0, math.pi):
        o.put(plants.leaf(0.10, 0.075, "#5f8a30", "#8fb048", 0.1, 0.3, 3, 0.9), (-0.03 * h, h * 0.52, 0.02 * h), turn("y", s + 0.4) @ turn("z", 0.3))
    for i, s in enumerate((1.3, 3.4, 5.4)):
        o.put(birch_leaf(0.15 + 0.04 * i, "#6d9a34", "#a5c250"), top - np.array([0, 0.04 * i, 0]), turn("y", s) @ turn("z", 0.55))
    return o


def downpipe():
    """From the gutter in under the eave, down the ochre, in again and down the
    red, and out over a rain barrel, which is a thimble. It stands in a button,
    on a toy brick, so that a can goes under it."""
    X, Y, r = GUTTER
    z, high = PIPE, 0.90  # how high the rim of the barrel is
    P = [(X, Y - r, z), (X, Y - 0.16, z), (OL - 0.09, 6.80, z), (OL - 0.085, 6.55, z), (OL - 0.085, 3.10, z), (OL - 0.085, 2.92, z), (-RED - 0.11, 2.62, z), (-RED - 0.075, 2.44, z), (-RED - 0.075, 0.47 + high, z), (-RED - 0.10, 0.31 + high, z + 0.05), (BARREL[0] + 0.045, 0.17 + high, BARREL[1] - 0.10)]
    Q = [Vector(P[0])]
    for a, b, c in zip(P, P[1:], P[2:]):
        a, b, c = Vector(a), Vector(b), Vector(c)
        k = 0.05
        Q += [b + (a - b).normalized() * k, b + ((a - b).normalized() + (c - b).normalized()) * k * 0.35, b + (c - b).normalized() * k]
    Q.append(Vector(P[-1]))
    M.tube(Q, 0.038, "tin", seg=9, tint="#aeb3ae", caps=False)
    for x, y in ((OL - 0.085, 6.2), (OL - 0.085, 4.75), (OL - 0.085, 3.3), (-RED - 0.075, 2.25), (-RED - 0.075, 1.60)):
        M.cyl(0.0425, 0.030, (x, y, z), "tin", seg=9, tint="#8f948f")
        bar(x, x + 0.07, y - 0.008, y + 0.008, z - 0.012, z + 0.012, "iron", bevel=0, skip="lr")
    with M.at((BARREL[0], high - 0.49, BARREL[1]), (0, 9, 0)):
        k = 0.44
        M.box((k, k, k), (0, -k / 2, 0), "raw_timber", tint="#e9cf9f", bevel=0.016, skip="b")
        for turn_y, paint, letter in ((0, "#c8452f", ((-0.095, -0.050, -0.12, 0.12), (0.050, 0.095, -0.12, 0.12), (-0.050, 0.050, -0.022, 0.022))), (-90, "#3f7fb0", ((-0.085, -0.040, -0.12, 0.12), (-0.040, 0.090, -0.12, -0.076)))):
            with M.at((0, -k / 2, 0), (0, turn_y, 0)):
                for x0, x1, y0, y1 in ((-0.185, 0.185, 0.165, 0.185), (-0.185, 0.185, -0.185, -0.165), (-0.185, -0.165, -0.165, 0.165), (0.165, 0.185, -0.165, 0.165), *letter):
                    face([(x0, y0, k / 2 + 0.0018), (x1, y0, k / 2 + 0.0018), (x1, y1, k / 2 + 0.0018), (x0, y1, k / 2 + 0.0018)], "white_gloss", (0, 0, 1), tint=paint)
    with M.at((BARREL[0], high - 0.49, BARREL[1]), (0, 25, 2)):
        M.lathe([(0, 0), (0.215, 0), (0.228, 0.014), (0.228, 0.040), (0.212, 0.056), (0.170, 0.046), (0, 0.044)], (0, 0, 0), "white_gloss", seg=22, tint="#6fa7bb")
        silver = "#d6d2c8"
        M.lathe([(0.060, 0.044), (0.118, 0.052), (0.142, 0.082), (0.152, 0.130), (0.186, 0.420), (0.190, 0.428), (0.196, 0.470), (0.203, 0.480), (0.200, 0.492), (0.186, 0.490), (0.180, 0.440), (0.178, 0.43)], (0, 0, 0), "tin", seg=24, tint=silver)
        V, F = [], []
        for j in range(6):  # the dimples a needle is pushed with
            y = 0.150 + 0.043 * j
            rr, d = 0.1535 + 0.034 * (y - 0.130) / 0.29 + 0.0012, 0.0085
            for i in range(20):
                a = 2 * math.pi * (i + 0.5 * (j % 2)) / 20
                u, o, b = Vector((-math.sin(a), 0, math.cos(a))), Vector((math.cos(a) * rr, y, math.sin(a) * rr)), len(V)
                V += [o - u * d, o + Vector((0, -d, 0)), o + u * d, o + Vector((0, d, 0))]
                F.append((b, b + 3, b + 2, b + 1))
        M.mesh(V, F, "tin", tint=dim(silver, 0.42))
        M.lathe([(0.180, 0.462), (0, 0.462)], (0, 0, 0), "white_gloss", seg=24, tint="#4e6a63")
        with M.at((-0.05, 0.470, 0.06), (0, 140, 0)):  # a petal came down in it
            M.grow(plants.petal(0.30, 0.26, 0.16, 0.30, "#f6d3dc", "#ec8fae", 5, 0.5, 0.03))


# ================================================================ chimney and vane


def chimney():
    x0, x1, z0, z1 = -1.915, -1.085, -2.215, -1.735
    top = 10.52
    B = "brick"
    # the shaft: its foot follows the slope
    lo = lambda x: slope_y(x) + 0.004
    face([(x0, lo(x0), z1), (x1, lo(x1), z1), (x1, top, z1), (x0, top, z1)], B, (0, 0, 1), grain="y")
    face([(x0, lo(x0), z0), (x1, lo(x1), z0), (x1, top, z0), (x0, top, z0)], B, (0, 0, -1), grain="y")
    face([(x0, lo(x0), z0), (x0, lo(x0), z1), (x0, top, z1), (x0, top, z0)], B, (-1, 0, 0), grain="y")
    face([(x1, lo(x1), z0), (x1, lo(x1), z1), (x1, top, z1), (x1, top, z0)], B, (1, 0, 0), grain="y")
    # sheet metal where it goes through the tiles, dressed over them
    for za, zb, o in ((z1, z1 + 0.012, 1), (z0 - 0.012, z0, -1)):
        for i in range(5):  # stepped, as it is cut into the joints
            a, b = x0 + (x1 - x0) * i / 5, x0 + (x1 - x0) * (i + 1) / 5
            face([(a, lo(a) + 0.05, zb if o > 0 else za), (b, lo(b) + 0.05, zb if o > 0 else za), (b, lo(b) + 0.17, zb if o > 0 else za), (a, lo(b) + 0.17, zb if o > 0 else za)], "tin", (0, 0, o), tint="#7f8685")
    face([(x0 - 0.012, lo(x0) + 0.04, z0 - 0.01), (x0 - 0.012, lo(x0) + 0.04, z1 + 0.01), (x0 - 0.012, lo(x0) + 0.20, z1 + 0.01), (x0 - 0.012, lo(x0) + 0.20, z0 - 0.01)], "tin", (-1, 0, 0), tint="#7f8685")

    def course(y, out, h=0.074, gap=0.010, tone=1.0, saw=False):
        """One course of real bricks, standing `out` beyond the shaft."""
        a0, a1, b0, b1 = x0 - out, x1 + out, z0 - out, z1 + out
        for along, lo_, hi_, fixed, o in (("x", a0, a1, b1, 1), ("z", b0 + 0.11, b1 - 0.11, a0, -1), ("z", b0 + 0.11, b1 - 0.11, a1, 1)):
            n = max(1, round((hi_ - lo_) / (0.125 if saw else 0.235)))
            w = (hi_ - lo_) / n
            for i in range(n):
                if saw and i % 2:
                    continue
                c = lo_ + (i + 0.5) * w
                t = dim(mixc(rng.choice(("#a5503a", "#8e4030", "#b8674a", "#7c3a2e")), "#6d3a30", rng.random() * 0.4), tone)
                j = rng.uniform(-0.003, 0.004)
                d = 0.11
                size = (w - gap, h - gap, d) if along == "x" else (d, h - gap, w - gap)
                at = (c, y + h / 2, fixed - o * d / 2 + o * j) if along == "x" else (fixed - o * d / 2 + o * j, y + h / 2, c)
                M.box(size, at, "plaster", tint=t, bevel=0.004, skip=("k" if o > 0 else "f") if along == "x" else ("l" if o > 0 else "r"), rot=(0, rng.uniform(-0.8, 0.8), 0))
        q = out - 0.012
        M.box((x1 - x0 + 2 * q, h, z1 - z0 + 2 * q), ((x0 + x1) / 2, y + h / 2, (z0 + z1) / 2), "plaster", tint="#5f574f", bevel=0, skip="")

    y = top
    for out, saw in ((0.018, False), (0.040, True), (0.045, False), (0.068, False), (0.040, False)):
        course(y, out, saw=saw)
        y += 0.074
    # crown of mortar, sloped to shed water, and two pots
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    ring = [(sx * ((x1 - x0) / 2 + 0.035), sz * ((z1 - z0) / 2 + 0.035)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    inner = [(sx * ((x1 - x0) / 2 - 0.06), sz * ((z1 - z0) / 2 - 0.06)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    V = [(cx + p[0], y, cz + p[1]) for p in ring] + [(cx + p[0], y + 0.055, cz + p[1]) for p in inner]
    M.mesh(V, [(i, 4 + i, 4 + (i + 1) % 4, (i + 1) % 4) for i in range(4)] + [(7, 6, 5, 4)], "plaster", tint="#9a9389")
    y += 0.05
    pots = ((-1.70, 0.105, 0.21), (-1.29, 0.092, 0.155))
    for k, (px, r, h) in enumerate(pots):
        t = ["#b86a48", "#a4573a"][k]
        M.lathe([(r * 1.12, 0), (r * 1.12, 0.03), (r * 0.98, 0.045), (r * 0.90, h * 0.55), (r * 0.88, h * 0.80), (r * 1.08, h * 0.86), (r * 1.10, h), (r * 0.94, h), (r * 0.80, h * 0.75), (r * 0.78, 0.02)], (px, y, cz), "plaster", seg=18,
                tint=[t, t, t, t, dim(t, 0.8), dim(t, 0.72), dim(t, 0.55), "#2c2522", "#1b1715", "#0c0a0a"])
        M.lathe([(0, 0.03), (r * 0.79, 0.03)][::-1], (px, y, cz), "black_gloss", seg=12)
    M.anchor("smoke", (pots[0][0], y + pots[0][2] + 0.01, cz))
    M.anchor("smoke_2", (pots[1][0], y + pots[1][2] + 0.01, cz))
    # iron rungs for the sweep
    for i in range(4):
        yy = 9.28 + i * 0.30
        if yy > lo(x0) + 0.3:
            M.tube([(-1.50 - 0.13, yy, z1 - 0.01), (-1.50 - 0.13, yy, z1 + 0.07), (-1.50 + 0.13, yy, z1 + 0.07), (-1.50 + 0.13, yy, z1 - 0.01)], 0.008, "iron", seg=5)
    # on the side the sun never sees, the mortar has grown a fur
    for x, z, r, h, k in ((x0 + 0.03, z1 + 0.01, 0.105, 0.085, 10), (-1.50, z1 + 0.03, 0.075, 0.060, 0), (x0 - 0.01, z0 + 0.12, 0.085, 0.07, 0)):
        moss((x, y - 0.035, z), r, h, turn=rng.uniform(0, 360), stalks=k)
    moss((x0 - 0.055, top + 0.074, z1 - 0.02), 0.07, 0.055)




def roof_section():
    with roof():
        # what the tiles lie on. Nobody sees it (the attic lines it from below),
        # but it stops the light, so it stays outside the light map
        with M.part("hidden", baked=False):
            face([(-SLOPE - 0.02, 0.004, -2.55), (0, 0.004, -2.55), (0, 0.004, 2.30), (-SLOPE - 0.02, 0.004, 2.30)], "old_timber", (0, 1, 0), tint=0.2)
        # the ridge board stands bare where the cap has not reached
        mould(plank(0.045, 0.16, 0.004), (0.0, 0.0, -2.5), (0.0, 0.0, CAP_END), (0.66, 0.75, 0), "raw_timber", caps="a")
    bargeboard(2.300, 1)
    bargeboard(-2.550, -1)

    # ridge tiles, bedded in new mortar one by one from the front. Then the sun
    # came out, and everybody went for a swim
    def ridge_tile(at, rot=(0, 0, 0), t=1.0):
        P, seg = [(0.092, -0.20), (0.099, -0.16), (0.110, 0.17), (0.113, 0.20), (0.099, 0.205), (0.095, 0.17)], 10
        V, F = [], []
        for r, y in P:
            for j in range(seg + 1):
                a = math.radians(-12 + 204 * j / seg)
                V.append((math.cos(a) * r, math.sin(a) * r, y))
        for i in range(len(P) - 1):
            for j in range(seg):
                F.append((i * (seg + 1) + j, i * (seg + 1) + j + 1, (i + 1) * (seg + 1) + j + 1, (i + 1) * (seg + 1) + j))
        # wind the faces so that they look outward
        a, b, c = (Vector(V[k]) for k in F[seg // 2][:3])
        if (b - a).cross(c - a).y < 0:
            F = [f[::-1] for f in F]
        with M.at(at, rot):
            M.mesh(V, F, "plaster", tint=dim(mixc("#cf8258", "#a5583a", rng.random()), t), smooth=True, grain="z")

    for i in range(6):
        ridge_tile((0.0, 10.165 + rng.uniform(-0.003, 0.003), 2.16 - i * 0.355), (rng.uniform(-0.8, 0.8), rng.uniform(-1, 1), 0))
    face([(0.100 * math.cos(math.radians(-10 + 25 * i)), 10.165 + 0.100 * math.sin(math.radians(-10 + 25 * i)), 2.352) for i in range(9)], "plaster", (0, 0, 1), tint="#aaa294")
    mould([(-0.10, -0.03), (-0.075, 0.018), (-0.03, 0.03), (0.03, 0.03), (0.075, 0.018), (0.10, -0.03)], (0, 10.19, CAP_END - 0.02), (0, 10.19, 2.30), (0, 1, 0), "plaster", tint="#a39c92")
    # the next three wait astride the ridge, with the bucket and the trowel
    for i in range(3):
        ridge_tile((0.012 * i, 10.195 + 0.022 * i, -0.62 + 0.012 * i), (0, 4 + 5 * i, 0), 1.08)
    M.lathe([(0.085, 0), (0.090, 0.004), (0.108, 0.19), (0.114, 0.195), (0.114, 0.205), (0.100, 0.20), (0.090, 0.15), (0.0, 0.155)], (0.015, 10.235, -0.17), "tin", seg=16, tint=0.7, rot=(3, 0, -4))
    M.lathe([(0.098, 0.150), (0.05, 0.168), (0.0, 0.172)], (0.015, 10.235, -0.17), "plaster", seg=12, tint="#b0a99e", rot=(3, 0, -4))
    M.tube([(0.115, 10.43, -0.17), (0.125, 10.33, -0.10), (0.03, 10.30, -0.055), (-0.085, 10.35, -0.10), (-0.098, 10.44, -0.17)], 0.004, "iron", seg=5, smooth_path=4)
    with M.at((0.03, 10.40, -0.16), (0, 20, 62)):  # the trowel stands where it set
        sawn([(-0.045, 0.0), (0.045, 0.0), (0.0, -0.13)], 0.003, "iron", back=True, soft=0.001)
        M.tube([(0, 0, 0.001), (0, 0.03, 0.02), (0, 0.055, 0.02)], 0.005, "iron", seg=5)
        M.lathe([(0.010, 0), (0.014, 0.03), (0.012, 0.09), (0.0, 0.10)], (0, 0.05, 0.02), "raw_timber", seg=8, tint="#c9985c")


def laid_tiles():
    with roof():
        tiles()


def sleeping_cat(tint="#e6bf86"):
    """Curled round itself, nose under tail."""
    P, R = [], []
    for i in range(12):
        t = i / 11
        a = math.radians(-30 + 285 * t)
        q = 0.092 - 0.012 * t
        P.append((q * math.cos(a), 0.045 + 0.018 * math.sin(math.pi * t), q * math.sin(a)))
        R.append(0.028 + 0.036 * math.sin(math.pi * min(1, 0.12 + t * 0.95)) ** 0.8)
    M.tube(P, R, "white_gloss", seg=9, tint=tint)
    M.ball(0.055, (0, 0.045, 0), "white_gloss", seg=10, rings=6, tint=tint, squash=0.8)
    with M.at((0.088, 0.062, -0.066), (0, 60, 10)):
        M.ball(0.043, (0, 0, 0), "white_gloss", seg=10, rings=7, tint=tint, squash=0.86)
        for sx in (-1, 1):
            M.lathe([(0.016, 0), (0.0, 0.032)], (sx * 0.024, 0.028, 0), "white_gloss", seg=5, tint=tint, rot=(0, 0, -sx * 16))
        M.ball(0.014, (0, -0.010, 0.036), "white_gloss", seg=7, rings=5, tint="#f2e6d2", squash=0.7)
    T = [(0.088 * math.cos(math.radians(a)), 0.032, 0.088 * math.sin(math.radians(a)) * 1.0) for a in (250, 285, 315, 345, 372)]
    M.tube([(x * 1.32, y, z * 1.32) for x, y, z in T], [0.020, 0.019, 0.018, 0.016, 0.010], "white_gloss", seg=6, tint=tint, smooth_path=2)


def sweeps_way():
    """Every chimney must have a ladder. This one begins on the roof of the
    shed, goes over the gutter like the rail of a bathing jetty and lies up the
    slope to the ridge. The sweep left his rope: he means to come back."""
    half, grey = 0.17, "#f4e6d4"

    def rung(p, q):
        p, q = Vector(p), Vector(q)
        M.tube([p, q], 0.0135, "raw_timber", seg=5, tint=rng.uniform(0.72, 0.95), caps=False)

    with wall("left", -OL):  # up the wall, on iron arms
        for sx in (-1, 1):
            x = SWEEP + sx * half
            bar(x - 0.015, x + 0.015, 1.50, 6.72, 0.128, 0.186, "old_timber", bevel=0.005, skip="b", tint=grey)
            for y in (3.42, 4.72, 6.02):
                bar(x - 0.004, x + 0.004, y - 0.018, y + 0.018, 0.0, 0.130, "iron", bevel=0, skip="kf")
                bar(x - 0.022, x + 0.022, y - 0.040, y + 0.040, 0.022, 0.030, "iron", bevel=0)
        for i in range(17):
            y = 1.86 + 0.29 * i
            rung((SWEEP - half, y, 0.157), (SWEEP + half, y, 0.157))
        # his line on its hook: a coil, the brush, and the iron ball that pulls it down the flue
        x, y, z, rope = SWEEP + half + 0.13, 3.98, 0.175, "#3d352e"
        M.tube([(SWEEP + half, y + 0.02, z - 0.02), (x - 0.02, y + 0.015, z), (x, y - 0.005, z), (x + 0.012, y + 0.02, z)], 0.006, "iron", seg=4)
        loops = []
        for i in range(37):
            a, k = math.pi / 2 + 2 * math.pi * i / 9, i / 36
            r = 0.108 + 0.014 * math.sin(i * 1.9)
            loops.append((x + r * math.cos(a), y - 0.150 + (r + 0.040) * math.sin(a), z - 0.022 + 0.046 * k + 0.006 * math.sin(i * 2.7)))
        end = loops[-1]
        M.tube(loops + [(end[0] + 0.03, end[1] - 0.16, z + 0.05), (x + 0.045, y - 0.42, z + 0.035), (x + 0.045, y - 0.60, z + 0.03)], 0.0085, "cloth", seg=4, tint=rope, caps=False)
        with M.at((x + 0.045, y - 0.64, z + 0.03), (12, 0, 5)):
            M.cyl(0.017, 0.055, (0, 0, 0), "iron", seg=7)
            V, F = [], []
            for i in range(30):  # bristles of sheet steel, bent by a hundred chimneys
                a, L, w = 2 * math.pi * i / 30 + rng.uniform(-0.06, 0.06), rng.uniform(0.105, 0.132), 0.0065
                c, s, d = math.cos(a), math.sin(a), rng.uniform(-0.016, 0.016)
                b = len(V)
                V += [(0.014 * c - w * s, 0, 0.014 * s + w * c), (0.014 * c + w * s, 0, 0.014 * s - w * c), (L * c + w * s, d, L * s - w * c), (L * c - w * s, d, L * s + w * c)]
                F += [(b, b + 1, b + 2, b + 3), (b + 3, b + 2, b + 1, b)]
            M.mesh(V, F, "iron", tint=0.8)
            M.tube([(0, -0.03, 0), (0, -0.075, 0)], 0.004, "iron", seg=4, caps=False)
            M.ball(0.036, (0, -0.105, 0), "iron", seg=9, rings=6)

    low, top, h = 4.16, 0.36, 0.262
    for sx in (-1, 1):  # two iron handles over the gutter
        z = SWEEP + sx * half
        P = [(*on_roof(low - 0.30, h), z), (*on_roof(low + 0.02, h + 0.004), z), (-3.460, 7.500, z), (-3.590, 7.350, z), (-3.605, 7.140, z), (-3.545, 6.950, z), (-3.380, 6.800, z), (OL - 0.160, 6.690, z), (OL - 0.158, 6.420, z)]
        M.tube(P, 0.0125, "iron", seg=6, smooth_path=2)
    with roof():
        for sx in (-1, 1):
            z = SWEEP + sx * half
            bar(-low, -top, h - 0.052, h, z - 0.015, z + 0.015, "old_timber", bevel=0.005, skip="b", tint=grey, grain="x")
            M.tube([(-top - 0.10, h - 0.02, z), (-top + 0.06, h - 0.015, z), (-0.10, h - 0.045, z), (0.055, 0.150, z), (0.115, 0.035, z)], 0.0105, "iron", seg=5, smooth_path=2)  # hooked over the ridge
        for i in range(13):
            s = top + 0.13 + 0.292 * i
            rung((-s, h - 0.024, SWEEP - half), (-s, h - 0.024, SWEEP + half))
    # a board to stand on while he works, level, and so near the warm chimney
    # that it stays bare. Somebody else has found that out
    x, y = on_roof(2.10, 0.22)
    for i in range(3):
        bar(x - 0.165 + 0.112 * i, x - 0.057 + 0.112 * i, y, y + 0.026, -1.737 + rng.uniform(0, 0.012), SWEEP - half + 0.02, "old_timber", bevel=0.004, skip="", tint=rng.uniform(0.8, 1.0), grain="z")
    for sx in (-1, 1):
        for z in (-1.70, -1.46):
            M.tube([(x + sx * 0.12, y + 0.002, z), (x + sx * 0.12, slope_y(x + sx * 0.12) + 0.05, z)], 0.008, "iron", seg=4, caps=False)
    with M.at((x, y + 0.026, -1.575), (0, 140, 0), 1.08):
        sleeping_cat()


def vane():
    """A rocking horse in sheet iron. It rocks its way round to the wind."""
    x, z, y = 0.0, 1.42, 10.24
    I = "iron"
    # a saddle over the ridge, a rod, the four winds in Swedish
    for sx in (-1, 1):
        M.tube([(x, y + 0.10, z), (x + sx * 0.05, y + 0.06, z), (x + sx * 0.13, y - 0.05, z)], 0.011, I, seg=6)
        M.tube([(x, y + 0.16, z), (x, y + 0.06, z + sx * 0.06), (x, y + 0.02, z + sx * 0.17)], 0.009, I, seg=6)
    M.cyl(0.0095, 0.52, (x, y + 0.26, z), I, seg=8)
    M.lathe([(0, -0.03), (0.022, -0.018), (0.026, 0), (0.018, 0.02), (0, 0.03)], (x, y + 0.20, z), I, seg=10)
    cy = y + 0.30
    for a, ch, far in ((90, "N", 0.242), (0, "\u00d6", 0.238), (-90, "S", 0.256), (180, "V", 0.252)):
        r = math.radians(a)
        d = Vector((math.cos(r), 0, -math.sin(r)))
        p = Vector((x, cy, z)) + d * far
        M.tube([Vector((x, cy, z)) + d * 0.012, p], 0.0055, I, seg=5)
        M.text(ch, 0.098, tuple(Vector((x, cy + 0.012, z)) + d * 0.268), I, rot=(0, a if ch in "NS" else 0, 0), depth=0.010)
    with M.part("vane", origin=(x, y + 0.50, z)):
        with M.at((x, y + 0.455, z), (0, 24, 0), 1.18):
            horse = [(0.150, 0.150), (0.182, 0.066), (0.215, 0.060), (0.222, 0.044), (0.262, 0.052), (0.246, 0.082), (0.216, 0.100), (0.196, 0.185), (0.190, 0.232), (0.212, 0.285),
                     (0.236, 0.318), (0.262, 0.300), (0.292, 0.298), (0.304, 0.318), (0.288, 0.350), (0.246, 0.402), (0.232, 0.440), (0.216, 0.412), (0.192, 0.416), (0.158, 0.388), (0.150, 0.360),
                     (0.118, 0.334), (0.104, 0.296), (0.060, 0.272), (0.0, 0.268), (-0.080, 0.284), (-0.130, 0.296), (-0.176, 0.284), (-0.216, 0.270), (-0.262, 0.222), (-0.296, 0.150), (-0.262, 0.160), (-0.226, 0.206), (-0.196, 0.220),
                     (-0.196, 0.180), (-0.214, 0.110), (-0.250, 0.070), (-0.258, 0.050), (-0.216, 0.044), (-0.208, 0.064), (-0.176, 0.102), (-0.132, 0.150), (-0.060, 0.156), (0.060, 0.150)]
            sawn(horse, 0.011, I, at=(0, 0.018, -0.0055), soft=0.002, back=True)
            r, c = 0.60, 0.625
            rock = arc(0, c, r, 238, 302, 14) + [(0.345, 0.150), (0.330, 0.168)] + arc(0, c, r - 0.030, 302, 238, 14) + [(-0.330, 0.168), (-0.345, 0.150)]
            sawn(rock, 0.018, I, at=(0, 0, -0.009), soft=0.002, back=True)
            # saddle, rein and eye, soldered on in brass
            for s in (-1, 1):
                with M.at((0, 0.018, s * 0.0062), (0, 0 if s > 0 else 180, 0)):
                    k = s
                    sawn([(k * p, q) for p, q in ((-0.070, 0.292), (-0.055, 0.225), (0.000, 0.212), (0.048, 0.228), (0.055, 0.280), (0.020, 0.268), (-0.03, 0.272))], 0.004, "brass", soft=0.001)
                    M.lathe([(0.008, 0), (0.006, 0.003), (0, 0.004)], (k * 0.238, 0.365, 0), "brass", seg=8, rot=(90, 0, 0))
                M.tube([(0.268, 0.348, s * 0.008), (0.19, 0.31, s * 0.012), (0.055, 0.292, s * 0.008)], 0.003, "brass", seg=4)
            M.cyl(0.016, 0.085, (0, 0.035, 0), I, seg=8)
    M.anchor("vane", (x, y + 0.50, z))


# ================================================================ the sweet pea
#
# One plant, life size. Somebody dropped a pea by the corner of the house and was
# given this: up a string to the eave, and from there along the white board to
# the knob on the gable. It must leave the attic's opening free, so whatever it
# has up there grows upward from the board.

unit = lambda v: np.asarray(v, float) / (np.linalg.norm(v) or 1)


def framed(x, y):
    """A turn that lays +x along x, and +y as near to y as it can be."""
    x = unit(x)
    z = unit(np.cross(x, y))
    return np.stack([x, np.cross(z, x), z], axis=1)


def winged(P, r, w, a, b, face=(-0.25, 0.25, 1), twist=0.5):
    """A stem with a narrow green wing on either side."""
    P = np.array([tuple(p) for p in P])
    n = len(P)
    o, V, T = plants.tube(P, r, 5, a, b), [], []
    rs, ca, cb = np.broadcast_to(np.asarray(r, float), (n,)), plants.paint(a), plants.paint(b)
    for i in range(n):
        d = unit(P[min(i + 1, n - 1)] - P[max(i - 1, 0)])
        s = unit(np.cross(d, face))
        u, t = np.cross(s, d), twist * math.sin(i * 0.55)
        s = s * math.cos(t) + u * math.sin(t)
        k = w * (1 + 0.18 * math.sin(i * 2.1)) * min(1, 0.35 + i, 0.35 + n - 1 - i)
        c = (ca + (cb - ca) * i / (n - 1)) * 1.18
        V += [P[i] + s * k, P[i] + s * rs[i] * 0.8, P[i] - s * rs[i] * 0.8, P[i] - s * k]
        T += [c, c * 0.8, c * 0.8, c]
    return o.add(V, [(4 * i + j, 4 * i + j + 1, 4 * i + j + 5, 4 * i + j + 4) for i in range(n - 1) for j in (0, 2)], T)


def coil(p, d, side, R, turns, creep=0.0, n=None, tail=0.25):
    """The free end of a tendril: from p along d, and round and round toward
    `side`, closer and closer. creep: how far each turn moves on."""
    d = unit(d)
    u = unit(np.asarray(side, float) - d * np.dot(side, d))
    b = np.cross(d, u)
    n = n or max(6, int(9 * turns))
    c = np.asarray(p, float) + u * R
    out = []
    for i in range(1, n + 1):
        t = i / n
        q, r = 2 * math.pi * turns * t, R * (1 - (1 - tail) * t)
        out.append(c + (d * math.sin(q) - u * math.cos(q)) * r + b * creep * turns * t)
    return out


def grasp(q, axis, rho, turns, start, n=None):
    """Round and round a thing that is there: a string, a hook, a board's end."""
    a = unit(axis)
    u = unit(np.asarray(start, float) - np.asarray(q, float) - a * np.dot(np.asarray(start, float) - np.asarray(q, float), a))
    v = np.cross(a, u)
    n = n or int(8 * turns)
    return [np.asarray(q, float) + a * (0.030 * turns * i / n) + (u * math.cos(w) + v * math.sin(w)) * rho for i in range(n + 1) for w in (2 * math.pi * turns * i / n,)]


def tendril(o, P, r=0.0115):
    n = len(P)
    o.put(plants.tube([tuple(p) for p in P], [r * (1 - 0.55 * i / (n - 1)) for i in range(n)], 3, "#93b65a", "#c6d98a"))


def leaflet(L, k):
    """One of a pair: along +x, face up, folded a little along its rib. k: how old."""
    nu, V, T = 7, [], []
    a, b = plants.paint(mixc_hex("#5f9440", "#3f7433", k)), plants.paint(mixc_hex("#a8cb63", "#6fa048", k))
    wob = rng.uniform(0, 6)
    for i in range(nu + 1):
        t = i / nu
        w = 0.255 * L * (math.sin(math.pi * min(1, t * 0.985 + 0.015) ** 0.82) ** 0.72 if t < 1 else 0)
        y = -0.20 * L * t * t + 0.05 * L * math.sin(t * 3)
        for s, k in ((-1, 1.14), (-0.52, 0.86), (-0.07, 1.0), (0, 1.75), (0.07, 1.0), (0.52, 0.86), (1, 1.14)):
            V.append((L * t, y + 0.16 * abs(s) * w * 1.6 + 0.028 * L * s * s * math.sin(t * 8 + wob + 2 * s), s * w))
            T.append((a + (b - a) * (0.25 + 0.6 * t)) * k)
    return Plant().add(V, [(7 * i + j, 7 * i + j + 1, 7 * i + j + 8, 7 * i + j + 7) for i in range(nu) for j in range(6)], T)


def mixc_hex(a, b, t):
    A, B = [int(a[i : i + 2], 16) for i in (1, 3, 5)], [int(b[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(p + (q - p) * t):02x}" for p, q in zip(A, B))


def pea_leaf(o, at, d, up, size=0.8, k=0.5, reach=None, arms=2, spread=60):
    """A winged stalk, a pair of leaves, and the tendril the stalk ends in.
    reach: where the tendril goes, a list of points; left out, it curls in the air."""
    at, d = np.asarray(at, float), unit(d)
    R = framed(d, up)
    up = R[:, 1]
    side = R[:, 2]
    bend = at + d * 0.30 * size + up * 0.03
    end = at + d * 0.56 * size + up * 0.085
    o.put(winged([at, at + d * 0.14 * size + up * 0.008, bend, (bend + end) / 2 + up * 0.006, end], [0.015, 0.014, 0.013, 0.012, 0.011], 0.032, "#6f9a49", "#93b868", face=up, twist=0.15))
    out = unit(end - bend)
    for s in (-1, 1):
        a = math.radians(spread + rng.uniform(-8, 8))
        dl = out * math.cos(a) + side * s * math.sin(a)
        tip = unit(up + side * s * rng.uniform(-0.05, 0.25) + out * rng.uniform(-0.1, 0.2))
        o.put(leaflet(size * rng.uniform(0.92, 1.06), k), end, framed(dl, tip))
        # and where the stalk leaves the stem, two small ones like arrowheads
        q = unit(d * 0.5 + side * s * 0.8 + up * 0.1)
        o.put(plants.leaf(size * 0.30, size * 0.11, "#6fa048", "#a8cb63", 0.1, 0.25, 3, 0.9), at, framed(q, up))
    if reach is not None:
        p = [np.asarray(x, float) for x in reach]
        mid = end + out * np.linalg.norm(p[0] - end) * 0.45
        tendril(o, [end, end + out * 0.08, mid] + p)
        root = mid
    else:
        L = size * rng.uniform(0.55, 0.8)
        root = end + out * L * 0.45 + up * 0.02
        s = rng.choice((-1, 1))
        tendril(o, [end, end + out * L * 0.2, root, end + out * L * 0.8 + up * 0.05] + coil(end + out * L * 0.8 + up * 0.05, out + up * 0.25, up * 0.7 + side * s, 0.070 * size, rng.uniform(1.4, 2.3), 0.035 * s))
    for i in range(arms):
        s = -1 if i % 2 else 1
        q = end + (root - end) * (0.55 + 0.45 * (i // 2 + 1) / max(1, (arms + 1) // 2)) * (0.9 if i % 2 else 1.0)
        e = unit(out * 0.8 + side * s * 0.75 + up * rng.uniform(-0.1, 0.4))
        l = size * rng.uniform(0.22, 0.36)
        tendril(o, [q, q + e * l * 0.5, q + e * l] + coil(q + e * l, e, up * rng.uniform(0.2, 1) - side * s * 0.8, 0.045 * size, rng.uniform(1.1, 1.9), 0.03 * s), 0.0095)


def bloom(tone, lobe, size=0.8, opened=1.0):
    """A flower that looks along +z: the standard upright behind, in front of it
    two wings like the halves of a shell, and what they hold, just to be seen."""
    o, wob = Plant(), rng.uniform(0, 6)

    def fan(c, hue, n, m, a0, a1, reach, rise):
        """A petal spread out from c: angles from straight up, n across, m out."""
        ca, cb, cc = plants.paint(mixc_hex(hue, "#fff3d8", 0.66)), plants.paint(mixc_hex(hue, "#fff3d8", 0.10)), plants.paint(hue) * 0.90
        V, T, F = [c], [ca], [(0, 2 + i, 1 + i) for i in range(n)]
        for j in range(1, m + 1):
            k = j / m
            for i in range(n + 1):
                a = a0 + (a1 - a0) * i / n
                R = reach(a) * k
                x, y = R * math.sin(a), R * math.cos(a)
                V.append((c[0] + x, c[1] + y, c[2] + rise(a, k, x, y)))
                t = ca + (cb - ca) * ease(0.0, 0.50, k) + (cc - cb) * ease(0.55, 1.0, k)
                T.append(t * (1 + (0.09 if i % 2 else -0.05) * math.sin(k * 3.0)))
        F += [(1 + j * (n + 1) + i, 2 + j * (n + 1) + i, 3 + (j + 1) * (n + 1) + i - 1, 1 + (j + 1) * (n + 1) + i) for j in range(m - 1) for i in range(n)]
        o.add(V, F, T, "petal")

    wide = math.radians(114) * (0.50 + 0.50 * opened)
    frill = lambda a: math.sin(a * 6.3 + wob) + 0.5 * math.sin(a * 10.7 + 2.3 * wob)
    fan((0, 0.02, 0.085), tone, 26, 5, -wide, wide,
        lambda a: 0.60 * (1 - 0.15 * math.exp(-((a / 0.17) ** 2))) * (1 - 0.46 * abs(a / wide) ** 5) * (1 + 0.020 * frill(a)),
        lambda a, k, x, y: 0.085 * math.sin(k * 2.2) - opened * (0.30 * abs(x) ** 1.5 + 0.10 * k**3) + (1 - opened) * 0.9 * x * x + 0.060 * math.exp(-((a / 0.15) ** 2)) * (1 - 0.7 * k) + 0.034 * k**3 * frill(a + 0.25))
    for s in (-1, 1):  # the wings bulge toward us, and their rims curl back
        fan((s * 0.012, -0.045, 0.10), lobe, 9, 4, s * math.radians(5), s * math.radians(162),
            lambda a: 0.345 * (1 - 0.66 * ease(1.55, 2.83, abs(a)) ** 1.4 - 0.16 * ease(0.5, 0.0, abs(a))) * (0.80 + 0.20 * opened) * (1 + 0.025 * frill(a)),
            lambda a, k, x, y: 0.235 * math.sin(min(1, k * 1.25) * 1.5708) * (1 - 0.30 * ease(0.8, 2.6, abs(a))) - opened * 0.13 * max(0, k - 0.45) ** 2 / 0.30 * (0.5 + 1.2 * math.sin(abs(a))) + 0.014 * k**3 * frill(a))
    o.put(plants.tube([(0, 0.00, 0.09), (0, -0.030, 0.20), (0, -0.005, 0.315), (0, 0.050, 0.345)], [0.030, 0.040, 0.030, 0.008], 4, "#e6ecc4", mixc_hex(lobe, "#f2f0cc", 0.75)))
    # the green cup it sits in, with five points
    V, F, T = [], [], []
    for i in range(10):
        a = 2 * math.pi * i / 10
        r = 0.072 if i % 2 else 0.060
        V += [(0.030 * math.cos(a), 0.030 * math.sin(a), -0.01), (0.062 * math.cos(a), 0.062 * math.sin(a), 0.075), (r * math.cos(a), r * math.sin(a), 0.150 if i % 2 else 0.095)]
        T += [plants.paint("#7da550")] * 2 + [plants.paint("#a6c56e")]
    for i in range(10):
        p, q = 3 * i, 3 * ((i + 1) % 10)
        F += [(p, q, q + 1, p + 1), (p + 1, q + 1, q + 2, p + 2)]
    o.add(V, F, T)
    return Plant().put(o, scale=size)


def bud(tone, L=0.34):
    """Shut, and bent like a claw, along +z."""
    P = [(0, 0, -0.01), (0, 0.004, 0.10 * L), (0, 0.02 * L, 0.36 * L), (0, 0.06 * L, 0.66 * L), (0, 0.15 * L, 0.90 * L), (0, 0.22 * L, 1.0 * L)]
    o = plants.tube(P, [0.030, 0.055, 0.075, 0.070, 0.040, 0.008], 7, "#8fb45c", tone)
    for i in range(3):
        a = 2.1 * i + 0.5
        o.put(plants.leaf(0.17, 0.060, "#7da550", "#a6c56e", 0.2, 0.1, 2, 0.8), (0.035 * math.cos(a), 0.035 * math.sin(a), 0.02), framed((0.35 * math.cos(a), 0.35 * math.sin(a), 1), (math.cos(a), math.sin(a), 0)))
    return o


def looking(az, el=0, roll=0):
    """Turned toward az degrees to the right of straight at us, el up."""
    return turn("y", math.radians(az)) @ turn("x", math.radians(-el)) @ turn("z", math.radians(roll))


def spray(o, P, tone, lobe, heads):
    """A flower stalk through P, and what it carries: (how far from the top, to
    the right or left, where it looks, size, opened); opened 0 is a bud."""
    Q = [np.array(tuple(p)) for p in spline(P, 4)]
    n = len(Q)
    o.put(plants.tube(Q, [0.021 - 0.009 * i / (n - 1) for i in range(n)], 5, "#8fb45c", "#b3cc78"))
    far = [0.0]
    for a, b in zip(Q[::-1], Q[-2::-1]):
        far.append(far[-1] + np.linalg.norm(a - b))
    for down, s, az, size, opened in heads:
        k = next(i for i in range(1, n) if far[i] >= down - 1e-6)
        f = (down - far[k - 1]) / (far[k] - far[k - 1])
        q = Q[n - k] * (1 - f) + Q[n - 1 - k] * f
        R = looking(az, rng.uniform(-6, 12), rng.uniform(-10, 10) - 7 * s)
        ahead = R @ np.array([0.0, 0.0, 1.0])
        out = np.array([s * 0.155, 0.055, 0.02]) * size + ahead * 0.06
        p = q + out
        o.put(plants.tube([q, q + out * 0.5 + np.array([0, 0.030, 0]), p + np.array([0, 0.012, 0]) - ahead * 0.030, p], [0.011, 0.010, 0.012, 0.020], 4, "#a3c26c", "#8fb45c"))
        o.put(bloom(tone, lobe, size, opened) if opened else bud(tone, size), p, R)


def pod(L, k=0.0):
    """Hanging from the origin, flat, with its peas showing."""
    V, T, n, seg = [], [], 12, 6
    a, b = plants.paint(mixc_hex("#86ad52", "#b59a5a", k)), plants.paint(mixc_hex("#b6d07c", "#d3bd82", k))
    for i in range(n + 1):
        t = i / n
        w = 0.078 * (math.sin(math.pi * min(1, t * 1.02 + 0.02) ** 0.8) ** 0.5 if 0 < i < n else 0.05)
        h = 0.026 * (1 + 0.55 * math.sin(t * 2 * math.pi * 5) ** 2) * (1 if 0 < i < n else 0.1)
        for j in range(seg):
            q = 2 * math.pi * j / seg
            V.append((w * math.cos(q) + 0.10 * L * t * t, -L * t, h * math.sin(q)))
            T.append(a + (b - a) * (0.5 + 0.5 * math.sin(q)))
    o = Plant().add(V, [(i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j) for i in range(n) for j in range(seg)], T)
    return o.put(plants.tube([(0.10 * L, -L, 0), (0.10 * L + 0.02, -L - 0.05, 0), (0.10 * L + 0.07, -L - 0.07, 0)], [0.008, 0.006, 0.003], 3, "#a8b070"))


STRING = (Vector((-3.350, 0.02, 1.02)), Vector((-3.475, 7.040, 2.000)))  # from a peg in the ground to the hook at the eave
board = lambda x, up=0.0, z=2.335: (x, 10.255 - 0.8955 * abs(x) + up, z)  # on the top edge of the white board


def sweet_pea():
    o = Plant()
    a, b = STRING
    on = lambda y: a.lerp(b, (y - a.y) / (b.y - a.y))
    # where it has leaves; between them it sways a little from side to side
    N = [(-3.330, -0.04, 1.00), (-3.385, 0.46, 1.10), (-3.300, 1.22, 1.17), (-3.440, 2.14, 1.34), (-3.335, 3.12, 1.44), (-3.500, 4.12, 1.60), (-3.380, 5.10, 1.72), (-3.545, 6.06, 1.90), (-3.585, 6.84, 2.12),
         (-3.560, 7.24, 2.335), board(-3.15, 0.050), board(-2.02, 0.040), board(-1.32, 0.050), board(-0.72, 0.045), (-0.235, 10.215, 2.345), (-0.105, 10.440, 2.380)]
    P = spline(N, 5)
    n = len(P)
    o.put(winged(P, [0.026 - 0.013 * (i / (n - 1)) ** 1.5 for i in range(n)], 0.052, "#6c9647", "#a9c96a"))
    at = lambda i: np.array(tuple(N[i]))
    hold = lambda y, start, turns=2.2: grasp(on(y), b - a, 0.017, turns, start)
    # up the string
    pea_leaf(o, at(1), (-0.86, 0.49, -0.16), (0.26, 0.35, 0.90), 0.46, 1.0, hold(0.90, (-3.5, 0.9, 1.2)), 0)
    pea_leaf(o, at(2), (-0.25, 0.60, -0.70), (-0.5, 0.45, 0.70), 0.62, 1.0, hold(1.80, (-3.3, 1.8, 1.0)), 1)
    pea_leaf(o, at(3), (-0.80, 0.45, 0.40), (-0.2, 0.6, 0.8), 0.80, 0.9, hold(2.86, (-3.6, 2.8, 1.4)), 2)
    pea_leaf(o, at(4), (-0.45, 0.60, -0.62), (-0.5, 0.45, 0.70), 0.78, 0.8, hold(3.80, (-3.5, 3.8, 1.3)), 2)
    pea_leaf(o, at(5), (-0.71, 0.58, -0.40), (-0.2, 0.58, 0.79), 0.84, 0.7, hold(4.84, (-3.6, 4.8, 1.6)), 2)
    pea_leaf(o, at(6), (-0.30, 0.60, -0.70), (-0.5, 0.45, 0.70), 0.80, 0.6, hold(5.78, (-3.5, 5.8, 1.6)), 1)
    pea_leaf(o, at(7), (-0.78, 0.44, -0.44), (-0.45, 0.57, 0.68), 0.82, 0.55, hold(6.66, (-3.6, 6.7, 1.9)), 2)
    pea_leaf(o, at(8), (-0.50, 0.25, -0.75), (-0.4, 0.60, 0.65), 0.80, 0.5, None, 2)
    # over the eave, and along the board
    pea_leaf(o, at(9), (-0.25, 0.65, -0.72), (-0.16, 0.83, 0.54), 0.76, 0.45, None, 2)
    pea_leaf(o, at(10), (-0.16, 0.78, -0.61), (-0.48, 0.17, 0.86), 0.72, 0.4, None, 2)
    pea_leaf(o, at(11), (0.30, 0.95, 0.05), (-0.1, 0.25, 0.97), 0.56, 0.35, None, 1, 54)
    pea_leaf(o, at(12), (-0.27, 0.81, -0.52), (0.1, 0.5, 0.86), 0.62, 0.3, None, 2)
    pea_leaf(o, at(13), (-0.55, 0.80, 0.10), (-0.35, 0.40, 0.85), 0.54, 0.2, None, 2)
    pea_leaf(o, at(14), (-0.32, 0.78, -0.54), (-0.34, 0.35, 0.87), 0.38, 0.1, None, 1)
    # the last one has reached the knob, and holds it
    k = np.array([0.012, 10.315, 2.353])
    tendril(o, [at(15), at(15) + np.array([0.02, 0.05, 0.03]), (-0.050, 10.425, 2.415)] + grasp(k, (0, 1, 0), 0.024, 2.4, (-0.1, 10.33, 2.45)), 0.0095)
    for q, L, t in ((at(15), 0.17, "#c9d98c"), (at(15) + np.array([-0.045, -0.03, 0.02]), 0.13, "#b9d07c")):
        o.put(bud(t, L), q, framed((1, 0.2, 0.3), (0, 0, 1)) @ turn("x", -1.3))
    # flowers: three stalks on the way up, two at the eave, three near the ridge
    spray(o, [N[3], (-3.66, 2.60, 1.58), (-3.94, 3.28, 1.82), (-4.02, 3.94, 1.94)], "#e8688f", "#f8c4d2", ((0.02, 1, -16, 0.70, 1), (0.56, -1, -44, 0.76, 1), (1.10, 1, 20, 0.66, 1)))
    spray(o, [N[5], (-3.72, 4.70, 1.78), (-4.06, 5.34, 1.96), (-4.22, 5.94, 2.02)], "#a685d4", "#cfb9ee", ((0.0, 1, -14, 0.66, 0.9), (0.54, -1, -40, 0.76, 1)))
    spray(o, [N[7], (-3.84, 6.48, 2.00), (-4.22, 7.08, 2.06), (-4.42, 7.70, 2.10)], "#ff957c", "#ffd8c4", ((0.02, 1, -18, 0.70, 1), (0.58, -1, -40, 0.76, 1)))
    spray(o, [N[9], (-3.66, 7.90, 2.36), (-3.78, 8.74, 2.34), (-3.72, 9.50, 2.30)], "#e65685", "#f7b0c4", ((0.0, 1, 4, 0.70, 1), (0.54, -1, -32, 0.76, 1), (1.08, 1, -8, 0.70, 1)))
    spray(o, [N[10], (-3.21, 7.60, 2.39), (-3.28, 7.79, 2.42), (-3.33, 7.95, 2.45)], "#4d2a72", "#67408f", ((0.0, 1, -20, 0.62, 1),))
    spray(o, [N[12], (-1.40, 9.36, 2.35), (-1.50, 9.72, 2.34), (-1.48, 10.00, 2.33)], "#fce2a4", "#fff3cc", ((0.0, -1, -22, 0.64, 1), (0.40, 1, 20, 0.26, 0)))
    spray(o, [N[13], (-0.80, 9.98, 2.35), (-0.94, 10.42, 2.34), (-0.92, 10.76, 2.32)], "#ed7799", "#facdd7", ((0.0, 1, -2, 0.60, 1), (0.54, -1, -36, 0.68, 1)))
    spray(o, [N[14], (-0.34, 10.30, 2.40), (-0.44, 10.45, 2.45)], "#b196dc", "#d6c4f0", ((0.0, -1, -12, 0.46, 0.7), (0.18, 1, 10, 0.20, 0)))
    # pods, where it flowered first
    for q, to, L, c, t in ((N[2], (-3.60, 1.34, 1.52), 0.86, 0.55, 30), (N[2], (-3.66, 1.46, 1.46), 0.98, 0.25, -20), (N[4], (-3.66, 3.22, 1.72), 0.92, 0.0, 15)):
        q, to = np.array(tuple(q)), np.array(to)
        o.put(plants.tube([q, q + (to - q) * 0.5 + np.array([0, 0.10, 0]), to + np.array([0, 0.03, 0]), to], [0.015, 0.014, 0.014, 0.018], 4, "#8fb45c", "#9dbd68"))
        o.put(pod(L, c), to, looking(t - 20, 0, -8))
    print(f"[shell] the sweet pea has {o.triangles()} triangles")
    low = [v for v in o.verts if -3.45 < v[0] < 0.2 and v[2] > 2.2 and 6.7 < v[1] < 9.965 - 0.8955 * abs(v[0])]
    if low:
        print(f"[shell] {len(low)} of its corners hang in front of the attic, the lowest by {min(v[1] - 9.965 + 0.8955 * abs(v[0]) for v in low):.2f}")
    near = [v for v in o.verts if v[1] < 6.7 and v[2] > (2.26 if v[0] > -3.45 else 2.6)]
    if near:
        print(f"[shell] {len(near)} of its corners are in the way of the front, the nearest at z {max(v[2] for v in near):.2f}")
    M.grow(o)
    # the string, from a peg to the last hook of the gutter
    M.tube([tuple(a), tuple(b)], 0.0065, "cloth", seg=4, tint="#d9c79c", caps=False)
    M.tube([(a.x + 0.055, -0.03, a.z - 0.03), (a.x - 0.012, 0.155, a.z + 0.006)], [0.016, 0.020], "raw_timber", seg=6, tint="#b08a62")
    M.lathe([(0.021, -0.014), (0.026, 0), (0.021, 0.014)], (a.x + 0.014, 0.085, a.z - 0.008), "cloth", seg=8, rot=(0, 0, 18), tint="#d9c79c")
    M.ball(0.018, b, "cloth", seg=7, rings=5, tint="#d9c79c")
    for s in (-1, 1):
        M.tube([b, b + Vector((-0.020, -0.05, 0.030 * s)), b + Vector((-0.012, -0.11, 0.022 * s))], 0.005, "cloth", seg=4, tint="#d9c79c", caps=False)
    # the packet it came in, on a stick, so that one knows
    with M.at((-3.060, 0.0, 1.270), (-7, -26, 4)):
        M.box((0.024, 0.98, 0.012), (0, 0.40, 0), "raw_timber", tint="#e2c49a", bevel=0.002)
        M.box((0.160, 0.214, 0.006), (0, 0.785, 0.0095), "plaster", tint="#f6edd4", bevel=0.001)
        sign("seeds", 0.152, (0, 0.785, 0.0142), "shell_sign")
    # and three bits of blue wool, where somebody helped
    for x in (-2.62, -1.66, -0.46):
        x0, y0, z0 = board(x, 0.006)
        with M.at((x0, y0, z0), (0, 0, ALPHA)):
            M.tube([(0, 0.055, 0.020), (0, 0.030, 0.050), (0, -0.030, 0.030), (0, -0.080, 0.004), (0, -0.030, -0.020), (0, 0.040, -0.034), (0, 0.062, 0.0), (0, 0.055, 0.020)], 0.0085, "cloth", seg=5, tint="#5fa3cf", caps=False, smooth_path=2)
            for s in (-1, 1):
                M.tube([(0, 0.058, 0.022), (0.034 * s, 0.072, 0.044), (0.050 * s, 0.040, 0.050), (0.012 * s, 0.050, 0.034)], 0.0065, "cloth", seg=4, tint="#5fa3cf", caps=False, smooth_path=2)


# ================================================================ somebody on the roof


def tile_y(x, z):
    """How high the tiles of the left slope are at x and z."""
    a, s = math.radians(ALPHA), -x / 0.745
    for _ in range(4):
        h = on_tiles(s, z)
        s = (-x - h * math.sin(a)) / math.cos(a)
    return 10.15 - s * math.sin(a) + h * math.cos(a)


def blower():
    """She has found the roofers' seat, and a jar of soap. Her mother has tied
    her to the weather vane."""
    z, up, low = 1.75, -2.235, -2.515  # the seat, from its upper to its lower edge
    seat = tile_y(up, z) + 0.050
    for dz in (-0.165, 0.165):  # two brackets that hang on the tiles by their hooks
        zz = z + dz
        P = [(up + 0.045, seat - 0.026), (low + 0.02, seat - 0.026), (low + 0.02, seat - 0.060), (low + 0.030, tile_y(low + 0.02, zz) + 0.012), (up + 0.045, tile_y(up + 0.045, zz) + 0.006)]
        sawn(P[::-1], 0.030, "old_timber", at=(0, 0, zz - 0.015), soft=0.003, back=True, tint="#d9c4a4")
        M.tube([(up + 0.03, tile_y(up + 0.03, zz) + 0.014, zz), (up + 0.20, tile_y(up + 0.20, zz) + 0.014, zz), (up + 0.34, tile_y(up + 0.34, zz) + 0.018, zz)], 0.008, "iron", seg=5)
    for i in range(3):
        x = up + 0.035 - 0.105 * i
        M.box((0.095, 0.022, 0.46), (x - 0.045, seat - 0.013 - 0.002 * (i % 2), z + 0.008 * (i - 1)), "old_timber", tint=("#dcc7a8", "#c9b394", "#e2cfb2")[i], grain="z", bevel=0.004)
    M.mesh([(up - 0.02 + 0.045 * math.cos(a) * (1 + 0.3 * math.sin(3 * a)), seat + 0.0018, z - 0.155 + 0.036 * math.sin(a)) for a in [math.pi * i / 6 for i in range(12)]], [tuple(range(12))[::-1]], "plaster", tint="#c9c6bd")
    a, k = -58.0, 0.84
    at = Vector(((up + low) / 2 + 0.005, seat, z + 0.01))
    lean = 5
    with M.part("blower", origin=tuple(at)):
        with M.at(tuple(at), (0, a, 0), k):
            with M.at((0, 0, 0), (lean, 0, 0)):
                pegs.sitting(M, (0, 0, 0), body=("#6db5da", "#fbf1dc", "#f0b02e"), knees=14, shoes="#f6cfa8", apart=0.070)
                for y in (0.118, 0.222):
                    M.lathe([(0.1475 - 0.03 * (y - 0.1), y), (0.1480 - 0.03 * (y - 0.1), y + 0.004), (0.1480 - 0.03 * (y - 0.1), y + 0.022), (0.1470 - 0.03 * (y - 0.1), y + 0.026)], (0, 0, 0), "white_gloss", seg=18, tint="#fbf1dc")
                M.lathe([(0.140, 0.158), (0.152, 0.163), (0.152, 0.175), (0.140, 0.180)], (0, 0, 0), "white_gloss", seg=18, tint="#e8d9b4")
                pegs.head(M, (0, 0.585, 0.005), tilt=-20, hair="plaits", tint="#eeb955")
                way = Vector((0.0, math.sin(math.radians(24)), math.cos(math.radians(24))))
                high, side = Vector((0, way.z, -way.y)), Vector((1, 0, 0))
                ring = Vector((0.0, 0.575, 0.150)) + way * 0.185
                r = 0.150
                round_ = [ring + side * r * math.cos(t) + high * r * math.sin(t) for t in [2 * math.pi * i / 20 for i in range(21)]]
                M.tube(round_, 0.0125, "white_gloss", seg=6, tint="#f2c12e", caps=False)
                down = side * 0.62 - high * 0.78
                for i in range(4):  # the thread that is wound round it, to hold more soap
                    p = ring + (side * math.cos(-2.4 + i * 1.1) + high * math.sin(-2.4 + i * 1.1)) * r
                    M.ball(0.0165, p, "white_gloss", seg=6, rings=4, tint="#e2892c")
                hand = ring + down * (r + 0.125)
                M.tube([ring + down * r, hand + down * 0.050], 0.0115, "white_gloss", seg=6, tint="#f2c12e")
                pegs.arm(M, (0.118, 0.335, 0.030), tuple(hand), tint="#6db5da", bend=(0.215, 0.335, 0.200))
                # the soap bulges before it lets go
                M.lathe([(r - 0.004, 0.0), (r * 0.80, 0.034), (r * 0.45, 0.058), (0, 0.066)], tuple(ring), "glass", seg=16, rot=(66, 0, 0))
                # the jar in her lap
                with M.at((-0.012, 0.088, 0.232), (-lean, 20, 0)):
                    M.lathe([(0, 0.004), (0.046, 0.004), (0.050, 0.012), (0.050, 0.070), (0, 0.072)], (0, 0, 0), "white_gloss", seg=12, tint=["#bfe4e0", "#a9dcdc", "#a9dcdc", "#c9eeea", "#f2fbf7"])
                    M.lathe([(0, 0), (0.052, 0), (0.056, 0.008), (0.056, 0.088), (0.044, 0.104), (0.047, 0.122)], (0, 0, 0), "glass", seg=12)
                    for i in range(7):
                        q = i * 2.4
                        M.ball(rng.uniform(0.012, 0.019), (0.030 * math.cos(q), 0.082 + 0.010 * (i % 3), 0.030 * math.sin(q)), "white_gloss", seg=6, rings=5, tint="#f4fbfa")
                pegs.arm(M, (-0.118, 0.335, 0.030), (-0.070, 0.140, 0.215), tint="#6db5da", bend=(-0.165, 0.215, 0.140))
            turn_, tip = Matrix.Rotation(math.radians(a), 3, "Y"), Matrix.Rotation(math.radians(lean), 3, "X")
            there, blow = at + turn_ @ (tip @ ring * k), turn_ @ (tip @ way)
    ahead = turn_ @ Vector((0, 0, 1))
    M.anchor("blower", tuple(at), axis=[round(ahead.z, 4), 0, round(-ahead.x, 4)], degrees=5)
    M.anchor("wand", tuple(there), r=round((r - 0.006) * k, 3), toward=[round(c, 4) for c in blow])
    # the line goes up over the tiles, and twice round the foot of the vane
    back = at + turn_ @ Vector((0, 0.165 * k, -0.150 * k))
    P = [back, back + Vector((0.07, -0.045, -0.02))]
    for x, zz in ((-2.02, 1.70), (-1.70, 1.60), (-1.30, 1.66), (-0.90, 1.52), (-0.50, 1.50), (-0.22, 1.44)):
        P.append(Vector((x, tile_y(x, zz) + 0.016, zz)))
    P += [Vector((-0.06, 10.33, 1.445))] + [Vector((0.022 * math.cos(t), 10.335 + 0.004 * i, 1.42 + 0.022 * math.sin(t))) for i in range(13) for t in (2.6 - i * 1.05,)]
    M.tube(spline(P[:9], 3) + P[9:], 0.0095, "cloth", seg=4, tint="#e8d9b4", caps=False)
    for s in (-1, 1):  # a bow
        M.tube([(0.0, 10.36, 1.446), (0.050 * s, 10.395, 1.462), (0.085 * s, 10.355, 1.462), (0.0, 10.355, 1.446), (0.040 * s, 10.290, 1.462)], 0.0075, "cloth", seg=4, tint="#e8d9b4", caps=False, smooth_path=2)


# ================================================================ the small flat roof


def flat_roof():
    """The builders' yard on top of the jutting storey: x 2.95 .. 4.1 by z -1.4
    .. 0.4 is theirs, a crane stands there. In front of it, x 3.4 .. 4.1 by z
    0.5 .. 2.1, somebody has made a terrace."""
    x0, x1, z0, z1, y = 2.86, 4.10, -2.34, 2.10, 6.95
    felt = "#55575a"
    n = 8
    for i in range(n):  # tarred felt in lengths, each lapped over the last
        a, b = z0 + (z1 - z0) * i / n, z0 + (z1 - z0) * (i + 1) / n
        face([(x0, y, a), (x1, y, a), (x1, y, b), (x0, y, b)], "plaster", (0, 1, 0), tint=dim(felt, rng.uniform(0.85, 1.1)))
    # its edge toward the attic, whose floor lies a step lower and stops short of it
    face([(x0, y, z0), (x0, y, z1), (x0, 6.64, z1), (x0, 6.64, z0)], "raw_timber", (-1, 0, 0), grain="z", tint=0.8, jitter=False)
    # fascia: the same crown as the storey's other eaves, and one board more
    prof = [(0, 0), (0, 0.030), (0.05, 0.036), (0.13, 0.036), (0.14, 0.050), (0.19, 0.064), (0.22, 0.078), (0.255, 0.082), (0.275, 0.082), (0.28, 0.0)]
    with wall("right", OR - 0.022):
        mould(prof, (-ZB, 6.655, 0), (-ZF - 0.05, 6.655, 0), (0, 0, 1), W, caps="ab")
    with wall("back", -ZB - 0.022):
        mould([(0, 0), (0, 0.03), (0.28, 0.03), (0.28, 0)], (-PINE, 6.655, 0), (-OR - 0.03, 6.655, 0), (0, 0, 1), W)
    bar(x0, OR + 0.02, 6.77, 6.95, 2.10, 2.225, W, skip="k")
    mould([(0, 0), (0, 0.030), (0.012, 0.034), (0.030, 0.034), (0.042, 0.020), (0.045, 0)], (OR + 0.02, 6.90, 2.225), (x0, 6.90, 2.225), (0, 0, 1), W)
    # parapet: a low kerb under a bent tin capping
    runs = [((4.16, z0 - 0.02), (4.16, 2.17)), ((x0 + 0.02, 2.155), (4.21, 2.155)), ((x0 + 0.02, z0 + 0.01), (4.21, z0 + 0.01))]
    for k, ((ax, az), (bx, bz)) in enumerate(runs):
        L = math.hypot(bx - ax, bz - az)
        with M.at(((ax + bx) / 2, 0, (az + bz) / 2), (0, 90 if k == 0 else 0, 0)):
            h = L / 2 - (0.001 if k else 0)
            bar(-h, h, 6.94, 7.06, -0.045, 0.045, W, bevel=0.003, skip="b", grain="x")
            mould([(-0.062, -0.022), (-0.058, 0.004), (-0.052, 0.008), (0.052, 0.008), (0.058, 0.004), (0.062, -0.022)], (-h - 0.01, 7.058, 0), (h + 0.01, 7.058, 0), (0, 1, 0), "tin", tint="#a3a9a4")
    # the ledge on the other side, where the attic steps in from the storey below
    face([(OL - 0.05, 6.655, ZB), (-PINE, 6.70, ZB), (-PINE, 6.70, ZF), (OL - 0.05, 6.655, ZF)], "white_gloss", (0, 1, 0), tint="#8f9694")
    with wall("back", -ZB):
        face([(-PINE, 6.655, 0.05), (-OL, 6.655, 0.05), (-OL, 6.70, 0), (-PINE, 6.70, 0)], "white_gloss", (0, 1, 0.5), tint="#8f9694")


def deck_chair():
    """Foot to the left, back to the right, 0.95 long. Two frames that lean on
    each other and a length of striped cloth, with the hollow of whoever sat in
    it. Somebody else has the book now: it lies open on its face."""
    B, t, w = "white_gloss", "#d9b67f", 0.235
    foot, head, heel, knee = Vector((-0.43, 0.014)), Vector((0.46, 0.70)), Vector((0.36, 0.014)), Vector((-0.40, 0.325))
    for s in (-1, 1):
        lath((*foot, s * w), (*head, s * w), 0.030, 0.022, B, tint=t)
        lath((*heel, s * (w - 0.032)), (*knee, s * (w - 0.032)), 0.030, 0.022, B, tint=dim(t, 0.93))
        a, b = foot.lerp(head, 0.70), heel.lerp(knee, 0.10)
        lath((*a, s * (w - 0.016)), (*b, s * (w - 0.016)), 0.024, 0.016, B, tint=dim(t, 0.88))
        p = foot.lerp(head, 0.40)
        M.lathe([(0.010, 0), (0.008, 0.006), (0, 0.007)], (p.x, p.y, s * (w + 0.015)), "brass", seg=8, rot=(s * 90, 0, 0))
    for p, u in ((head, w), (knee, w - 0.032), (foot.lerp(head, 0.03), w), (heel.lerp(knee, 0.05), w - 0.032)):
        M.tube([(p.x, p.y, -u), (p.x, p.y, u)], 0.013, B, seg=7, tint=t)
    P = spline([(knee.x - 0.010, knee.y + 0.012, 0), (-0.30, 0.225, 0), (-0.12, 0.150, 0), (0.08, 0.190, 0), (0.25, 0.385, 0), (head.x + 0.004, head.y + 0.016, 0)], 3)
    stripes = ["#f6ecd6", "#3f8f9c", "#f6ecd6", "#f0b04a", "#f6ecd6", "#f0b04a", "#f6ecd6", "#3f8f9c", "#f6ecd6"]
    m, c = len(stripes), 0.185
    for up in (1, -1):
        V, F, T = [], [], []
        for i, p in enumerate(P):
            q = P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]
            n = Vector((-q.y, q.x, 0)).normalized() * 0.0022 * up
            sag = 0.018 * math.sin(math.pi * i / (len(P) - 1))
            for j in range(m):
                for k in (j, j + 1):
                    u = k / m * 2 - 1
                    V.append(p + n + Vector((0, sag * u * u - 0.004 * (1 - u * u), u * c)))
                    T.append(dim(stripes[j], 0.80 if up < 0 else 1.0))
        for i in range(len(P) - 1):
            for j in range(m):
                a, b = i * 2 * m + 2 * j, (i + 1) * 2 * m + 2 * j
                F.append((a, a + 1, b + 1, b) if up > 0 else (a, b, b + 1, a + 1))
        M.mesh(V, F, "cloth", tint=T, smooth=True)
    with M.at((-0.13, 0.178, 0.03), (3, 24, -6)):  # the book
        for s in (-1, 1):
            with M.at((s * 0.045, 0.012, 0), (0, 0, -s * 14)):
                M.box((0.092, 0.006, 0.130), (0, 0.006, 0), "white_gloss", tint="#d9663f", bevel=0.001)
                M.box((0.084, 0.010, 0.120), (0, -0.002, 0), "plaster", tint="#f6efdc", bevel=0.001)


def terrace():
    y = 6.95
    with M.at((3.765, y, 1.20), (0, -27, 0), 0.94):
        deck_chair()
    # a cotton reel for a table, with some of its thread still on
    with M.at((3.79, y, 1.84)):
        M.lathe([(0, 0), (0.150, 0), (0.156, 0.008), (0.154, 0.036), (0.090, 0.060), (0.098, 0.062), (0.104, 0.095), (0.106, 0.150), (0.101, 0.198), (0.090, 0.204), (0.154, 0.226), (0.156, 0.254), (0.150, 0.262), (0, 0.262)], (0, 0, 0), "white_gloss", seg=16,
                tint=["#e3b981"] * 5 + ["#5aa3c4", "#4d93b6", "#68b0cf", "#4d93b6", "#e3b981"] + ["#e9c38d"] * 4)
        with M.at((0.045, 0.262, 0.03)):  # lemonade, a straw, and the ring the glass left last time
            M.lathe([(0, 0.004), (0.031, 0.004), (0.036, 0.095), (0, 0.097)], (0, 0, 0), "white_gloss", seg=12, tint=["#f2a33a", "#f2a33a", "#f6c65a", "#fbe08a"])
            M.lathe([(0, 0.0), (0.034, 0.0), (0.041, 0.128), (0.037, 0.128)], (0, 0, 0), "glass", seg=12)
            a, b = Vector((-0.020, 0.010, 0.0)), Vector((0.045, 0.235, 0.012))
            M.tube([a.lerp(b, i / 6) for i in range(7)] + [b + Vector((0.050, 0.020, 0.01))], 0.0065, "white_gloss", seg=6, tint="#f2f0e6")
            for i in range(5):
                p = a.lerp(b, 0.50 + 0.10 * i)
                M.tube([p, p + (b - a) * 0.045], 0.0086, "white_gloss", seg=6, tint="#d8486a", caps=False)
            with M.at((0.037, 0.128, 0.008), (90, 62, 0)):
                M.cyl(0.032, 0.008, (0, 0, 0), "white_gloss", seg=12, tint="#f7d548")
                M.cyl(0.026, 0.0116, (0, 0, 0), "white_gloss", seg=12, tint="#fbeea0")
        M.lathe([(0.038, 0.2636), (0.034, 0.2642), (0.030, 0.2636)], (-0.060, 0, -0.045), "white_gloss", seg=12, tint="#a5743f")
    # the towel, folded by somebody who was told to, and the sandals he forgot
    with M.at((3.16, y, 1.62), (0, 16, 0)):
        for i, (c, d) in enumerate((("#f0a0b0", 0.0), ("#fbf0de", 0.006), ("#f0a0b0", -0.004))):
            M.box((0.300 - 0.008 * i, 0.030, 0.215), (d, 0.016 + 0.030 * i, 0.004 * i), "cloth", tint=c, bevel=0.011, seg=2, skip="b" if i == 0 else "")
        for x in (-0.105, -0.075, 0.110):
            M.box((0.014, 0.0320, 0.2190), (x, 0.077, 0.008), "cloth", tint="#4d93b6", bevel=0.010, seg=2, skip="b")
        M.ball(0.052, (0.03, 0.142, -0.02), "white_gloss", seg=14, rings=9, tint="#f4c13c")
        M.lathe([(0.0535, -0.010), (0.0548, 0), (0.0535, 0.010)], (0.03, 0.142, -0.02), "white_gloss", seg=14, rot=(20, 0, 70), tint="#f6f0de")
    for x, z, a in ((3.47, 1.93, 24), (3.57, 1.96, 58)):
        with M.at((x, y, z), (0, a, 0)):
            ribbon([(0, 0.008, -0.060), (0, 0.007, 0), (0, 0.007, 0.040), (0, 0.010, 0.066)], [0.036, 0.040, 0.050, 0.030], 0.012, (1, 0, 0), "white_gloss", tint="#c98a52")
            for z1 in (0.010, 0.040):
                M.tube([(-0.023, 0.012, z1), (-0.014, 0.034, z1 + 0.004), (0.014, 0.034, z1 + 0.004), (0.023, 0.012, z1)], 0.006, "white_gloss", seg=5, tint="#3f8f9c", smooth_path=2)
    # a feather came down here this morning. It is longer than the chair
    with M.at((3.24, y + 0.03, -1.78), (4, 62, 11)):
        M.grow(feather(1.15))


def feather(L):
    """One gull's feather, along +x, a little curled."""
    o, n = Plant(), 14
    mid = lambda k: np.array([L * k, 0.16 * L * k * k, 0.05 * L * math.sin(k * 2.2)])
    o.put(plants.tube([mid(i / 8) for i in range(9)], [0.012 * (1 - 0.85 * i / 8) for i in range(9)], 4, "#e9e2cf", "#b9b3a6"))
    for s in (-1, 1):
        V, T = [], []
        for i in range(n + 1):
            k = 0.16 + 0.84 * i / n
            w = L * (0.105 if s > 0 else 0.065) * math.sin(min(1, (k - 0.12) * 4) * math.pi / 2) * (1 - max(0, k - 0.72) / 0.28) ** 0.55
            notch = 0.55 if i in (5, 9) and s > 0 else 1.0
            p = mid(k)
            V += [p, p + np.array([0.06 * L * (1 - k * 0.5), 0.10 * w, s * w * notch])]
            T += ["#f4f1e8", mixc("#fbf9f2", "#8f949b", ease(0.55, 0.95, k))]
        o.add(V, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)], [tint_of(t) for t in T], "petal")
    return o


# ---- and what hangs up there for the evening

PEAK = Vector((0.030, 10.405, 2.372))  # the knob over the gable
POLE = Vector((3.050, 8.860, 2.080))  # the tip of the pole on the terrace


def peak():
    """A turned knob on top of the barge board: the plant on one side of it is
    on its way there, the bunting on the other begins there."""
    sawn([(-0.045, 9.97), (0.045, 9.97), (0.045, 10.20), (0.030, 10.235), (-0.030, 10.235), (-0.045, 10.20)], 0.040, W, at=(0.012, 0, 2.333), soft=0.005, back=True)
    M.lathe([(0.026, 0), (0.034, 0.012), (0.034, 0.022), (0.018, 0.036), (0.015, 0.075), (0.022, 0.092), (0.046, 0.110), (0.056, 0.138), (0.050, 0.166), (0.028, 0.188), (0.010, 0.200), (0.007, 0.226), (0, 0.236)], (0.012, 10.228, 2.353), W, seg=14)


def bunting():
    """Small flags, each from another old dress. The part's pivot is where its
    cord begins; the anchor's `to` is where it ends."""
    a, b = PEAK, POLE
    n = 30
    at = lambda t: a.lerp(b, t) - Vector((0, 0.34 * 4 * t * (1 - t), 0))
    with M.part("bunting", origin=tuple(a)):
        M.tube([at(i / n) for i in range(n + 1)], 0.0055, "petal", seg=4, tint="#e6d7b4", caps=False)
        for p, s in ((a, 1), (b, -1)):  # a knot at either end, with its loose ends
            M.ball(0.014, p, "petal", seg=7, rings=5, tint="#e6d7b4")
            M.tube([p, p + Vector((0.020 * s, -0.045, 0.014)), p + Vector((0.012 * s, -0.095, 0.020))], 0.0045, "petal", seg=4, tint="#e6d7b4", caps=False)
        dresses = (("#f5ead2", "#e9a13a"), ("#dd9a34", "#f6e6c0"), ("#7db7d3", "#f3f1e6"), ("#ec8ea2", "#fbe4dc"), ("#4f9f90", "#e3efd8"), ("#f5ead2", "#6fa9c9"), ("#e8745a", "#fbe3c4"))
        m = 15
        for i in range(m):
            t = 0.060 + 0.855 * (i + 0.5) / m
            p, d = at(t), (at(t + 0.01) - at(t - 0.01)).normalized()
            c, dots = dresses[(i * 3 + i // 7) % len(dresses)]
            w, h, blow = 0.094, rng.uniform(0.235, 0.265), rng.uniform(-0.030, 0.045)
            down = Vector((-0.10 * d.y, -1, 0)).normalized()
            out = d.cross(down).normalized()
            V, F, T = [], [], []
            rows = ((0.0, 1.0), (0.22, 0.79), (0.48, 0.53), (0.74, 0.27), (1.0, 0.015))
            for q, half in rows:
                bend = out * (blow * q * q + 0.010 * math.sin(q * 7 + i))
                for s in (-1, 0, 1):
                    V.append(p + d * (w * half * s) + down * (h * q + 0.004) + bend + out * (0.010 * (1 - abs(s)) * math.sin(i * 1.7)))
                    T.append(dim(c, 0.94 if q == 0 else 1.0))
            for j in range(4):
                for k in (0, 1):
                    F.append((3 * j + k, 3 * j + k + 1, 3 * j + k + 4, 3 * j + k + 3))
            M.mesh(V, F, "petal", tint=T, smooth=True, jitter=False)
            # its print: dots, or stripes that follow the hem
            V, F = [], []
            for q, s in ((0.13, -0.58), (0.13, 0.0), (0.13, 0.58), (0.33, -0.30), (0.33, 0.30), (0.53, 0.0), (0.74, 0.0)) if i % 2 == 0 else ((0.20, None), (0.44, None)):
                half = 1 - q
                mid = lambda q, s: p + d * (w * (1 - q) * s) + down * (h * q + 0.004) + out * (blow * q * q + 0.010 * math.sin(q * 7 + i) + 0.010 * (1 - abs(s)) * math.sin(i * 1.7))
                for o in (1, -1):
                    k = len(V)
                    if s is None:
                        V += [mid(q, -0.96) + out * 0.0025 * o, mid(q, 0) + out * 0.0025 * o, mid(q, 0.96) + out * 0.0025 * o, mid(q + 0.085, 0.96) + out * 0.0025 * o, mid(q + 0.085, 0) + out * 0.0025 * o, mid(q + 0.085, -0.96) + out * 0.0025 * o]
                        F += [(k, k + 1, k + 4, k + 5), (k + 1, k + 2, k + 3, k + 4)]
                    else:
                        V += [mid(q, s) + d * 0.014 * math.cos(u) + down * 0.014 * math.sin(u) + out * 0.0025 * o for u in [math.pi * v / 3 for v in range(6)]]
                        F.append(tuple(range(k, k + 6)))
            M.mesh(V, F, "petal", tint=dots, jitter=False)
    M.anchor("bunting", tuple(a), to=[round(c, 4) for c in b])


def paper_lantern(name, hook, drop, r, paper, rib, light):
    """A round one of paper on hoops, with a lamp in it."""
    x, y, z = hook
    with M.part(name, origin=hook):
        M.tube([(x, y, z), (x, y - drop, z)], 0.0035, "white_gloss", seg=4, tint="#4a453f", caps=False)
        with M.at((x, y - drop - r * 0.94, z), (0, 20, 0)):
            n = 9
            ring = lambda k, out=0.0: ((r + out) * math.sin(math.radians(k)), (r * 0.94 + out) * math.cos(math.radians(k)))
            P = []
            for i in range(n):  # between two hoops the paper falls in a little
                a = 164 - 148 * i / n
                P += [ring(a), ring(a - 148 / n / 2, -0.010)]
            M.lathe(P + [ring(16)], (0, 0, 0), paper, seg=18)
            for i in range(n + 1):
                a = 164 - 148 * i / n
                M.lathe([ring(a + 1.5, 0.0012), ring(a, 0.0045), ring(a - 1.5, 0.0012)], (0, 0, 0), "white_gloss", seg=18, tint=rib)
            M.lathe([(0.058 * r / 0.2, r * 0.895), (0.064 * r / 0.2, r * 0.93), (0.052 * r / 0.2, r * 0.945), (0.040 * r / 0.2, r * 0.91)], (0, 0, 0), "white_gloss", seg=14, tint="#5a4632")
            M.tube([(-0.055 * r / 0.2, r * 0.93, 0), (0, r * 0.94 + 0.022, 0), (0.055 * r / 0.2, r * 0.93, 0)], 0.003, "white_gloss", seg=4, tint="#4a453f", smooth_path=2)
            M.lathe([(0.040 * r / 0.2, -r * 0.91), (0.052 * r / 0.2, -r * 0.945), (0.064 * r / 0.2, -r * 0.93), (0.058 * r / 0.2, -r * 0.895)], (0, 0, 0), "white_gloss", seg=14, tint="#5a4632")
            M.lathe([(0, -r * 0.90), (0.050 * r / 0.2, -r * 0.90)], (0, 0, 0), paper, seg=10)
            for i in range(5):  # a tassel
                a = i * 1.2566
                M.tube([(0.010 * math.cos(a), -r * 0.94, 0.010 * math.sin(a)), (0.013 * math.cos(a), -r * 0.94 - 0.05, 0.013 * math.sin(a)), (0.021 * math.cos(a), -r * 0.94 - 0.105, 0.021 * math.sin(a))], 0.0055, "white_gloss", seg=3, tint=rib)
    M.light("lamp", (x, y - drop - r * 2.05 - 0.02, z), watts=9, color=light, radius=0.05)
    for a in (-52, 0, 52):  # the flame behind the paper: brightest in the middle, from wherever one looks
        a = math.radians(a)
        M.light("lamp", (x + (r + 0.30) * math.sin(a), y - drop - r * 1.05, z + (r + 0.30) * math.cos(a)), watts=3.2, color=light, radius=0.06)
    M.anchor(name, hook, length=round(drop + r * 0.94, 3))


def papers():
    # a hazel rod, tied to the corner post. It bends over the terrace, and the
    # bunting pulls at it
    x, z = 4.160, 2.085
    P = spline([(4.105, 6.95, z), (4.104, 7.75, z), (4.075, 8.25, z), (3.900, 8.66, z), (3.540, 8.885, z), tuple(POLE)], 3)
    M.tube(P, [0.027 - 0.015 * i / (len(P) - 1) for i in range(len(P))], "white_gloss", seg=7, tint="#a98f6e")
    for i, a in ((5, 150), (8, 20), (11, 240)):  # where its twigs were cut off
        p = P[i]
        M.tube([p, p + Vector((math.cos(math.radians(a)) * 0.045, 0.030, 0.01))], [0.013, 0.010], "white_gloss", seg=6, tint="#e0c79c")
    for y in (7.16, 7.66):
        for d in (-0.011, 0.011):
            M.tube([(x + 0.034, y + d, z + 0.034), (4.080, y + d, z + 0.034), (4.070, y + d, z), (4.080, y + d, z - 0.034), (x + 0.034, y + d, z - 0.034)], 0.007, "cloth", seg=5, tint="#d9c08a", caps=False)
    M.tube([tuple(POLE + Vector((0, 0.004, 0))), tuple(POLE + Vector((-0.012, -0.018, 0))), tuple(POLE + Vector((0.004, -0.030, 0))), tuple(POLE + Vector((0.014, -0.014, 0)))], 0.0035, "iron", seg=4, caps=False)
    paper_lantern("paper_0", tuple(POLE + Vector((0, -0.028, 0))), 0.150, 0.215, "shell_paper", "#d8b27a", "#ffd79a")
    # and a bracket on the other side of the post
    bar(x - 0.030, x + 0.030, 6.96, 7.84, z - 0.030, z + 0.030, W, bevel=0.005, skip="b")
    M.lathe([(0.042, 0), (0.046, 0.010), (0.040, 0.020), (0.018, 0.034), (0.030, 0.056), (0.026, 0.078), (0, 0.090)], (x, 7.838, z), W, seg=12)
    M.tube([(x + 0.028, 7.74, z), (x + 0.20, 7.785, z), (4.58, 7.80, z), (4.668, 7.812, z), (4.690, 7.850, z), (4.660, 7.872, z), (4.636, 7.850, z)], 0.0085, "iron", seg=6, smooth_path=2)
    M.tube([(x + 0.028, 7.46, z), (x + 0.10, 7.54, z), (x + 0.24, 7.70, z), (x + 0.34, 7.775, z), (x + 0.30, 7.700, z), (x + 0.245, 7.735, z)], 0.007, "iron", seg=5, smooth_path=2)
    paper_lantern("paper_1", (4.640, 7.807, z), 0.137, 0.190, "shell_paper_1", "#b9624a", "#ffb98a")


# ================================================================ the frame


def rosette(x, y, r=0.056):
    """A turned bull's eye where stile and rail meet."""
    M.lathe([(r, 0), (r, 0.004), (r * 0.88, 0.010), (r * 0.74, 0.004), (r * 0.52, 0.003), (r * 0.43, 0.009), (r * 0.2, 0.011), (0, 0.0115)], (x, y, 2.2495), W, seg=16, rot=(90, 0, 0), tint="#fff9ec")


def frame():
    """The slim white edge round the two furnished rooms: it covers the cut
    through the walls and the floors, a finger's width over each opening."""
    T = "#fff9ec"
    z = ZF
    # across the stile, from the outside to the opening: bead, three flutes, ovolo
    st = [(0, 0), (0, 0.034), (0.006, 0.042), (0.018, 0.042), (0.024, 0.034), (0.036, 0.034), (0.041, 0.025), (0.053, 0.025), (0.058, 0.034), (0.070, 0.034), (0.075, 0.025), (0.087, 0.025), (0.092, 0.034),
          (0.104, 0.034), (0.109, 0.025), (0.119, 0.025), (0.124, 0.036), (0.132, 0.047), (0.146, 0.050), (0.158, 0.043), (0.167, 0.028), (0.171, 0.0)]
    ts = [(0.171 - u, v) for u, v in st[::-1]]
    sill = [(0, 0), (0, 0.047), (0.028, 0.047), (0.036, 0.038), (0.044, 0.034), (0.214, 0.034), (0.222, 0.042), (0.232, 0.049), (0.246, 0.050), (0.256, 0.040), (0.261, 0.022), (0.262, 0)]
    floor = [(0, 0), (0.001, 0.022), (0.007, 0.040), (0.017, 0.049), (0.031, 0.049), (0.041, 0.042), (0.049, 0.034), (0.175, 0.034), (0.183, 0.042), (0.193, 0.049), (0.207, 0.049), (0.217, 0.040), (0.223, 0.022), (0.224, 0)]
    head = [(0, 0), (0.001, 0.022), (0.007, 0.040), (0.017, 0.049), (0.031, 0.049), (0.041, 0.042), (0.049, 0.034), (0.094, 0.034), (0.100, 0.046), (0.110, 0.058), (0.132, 0.058), (0.136, 0)]
    for x0, x1, y0, y1 in ((-RED, RED, 0.462, 2.738), (OL, OR, 2.962, 6.638)):
        mould(st, (x0, y0, z), (x0, y1, z), (0, 0, 1), W, tint=T, shade=lambda p: 1.0, step=1.2)
        mould(ts, (x1 - 0.171, y0, z), (x1 - 0.171, y1, z), (0, 0, 1), W, tint=T, shade=lambda p: 1.0, step=1.2)
    mould(sill, (RED - 0.17, 0.20, z), (-RED + 0.17, 0.20, z), (0, 0, 1), W, tint=T)
    mould(floor, (OR - 0.17, 2.738, z), (OL + 0.17, 2.738, z), (0, 0, 1), W, tint=T)
    mould(head, (OR + 0.012, 6.638, z), (OL - 0.012, 6.638, z), (0, 0, 1), W, tint=T, caps="ab")
    for x, y0, y1 in ((-RED, 0.195, 0.470), (RED, 0.195, 0.470), (OL, 2.732, 2.968), (OR, 2.732, 2.968)):
        s = 1 if x < 0 else -1
        a, b = sorted((x - s * 0.004, x + s * 0.176))
        bar(a, b, y0, y1, z, 2.25, W, bevel=0.006, tint=T, skip="k")
        rosette((a + b) / 2, (y0 + y1) / 2, 0.062)
    for x in (OL, OR):  # small capitals under the head
        s = 1 if x < 0 else -1
        a, b = sorted((x - s * 0.006, x + s * 0.178))
        bar(a, b, 6.545, 6.575, z, 2.256, W, bevel=0.004, tint=T, skip="k")
        bar(a, b, 6.60, 6.638, z, 2.258, W, bevel=0.005, tint=T, skip="k")
    # brass name plates, on the edge of the floor each room stands on
    for name, x, y, w in (("workshop", 0.86, 0.325, 0.66), ("surf", 0.55, 2.850, 0.60)):
        h = w * SIGNS[name][3] / SIGNS[name][2]
        bar(x - w / 2 - 0.006, x + w / 2 + 0.006, y - h / 2 - 0.006, y + h / 2 + 0.006, 2.232, 2.2385, "brass", bevel=0.0025, skip="k")
        sign(name, w, (x, y, 2.2403), "shell_plate")
        for sx in (-1, 1):
            screw(x + sx * (w / 2 - 0.018), y, 2.2403, 0.0065)
    # hinges: the half that stays on the house
    for x, ys in ((-RED, (0.60, 2.40)), (RED, (0.60, 2.40)), (OL, (3.30, 6.20)), (OR, (3.30, 6.20))):
        s = -1 if x < 0 else 1
        for y in ys:
            X = x + s * 0.007
            bar(*sorted((x, x + s * 0.004)), y - 0.07, y + 0.07, 2.160, 2.292, "brass", bevel=0.0015, skip="")
            for dy in (-0.046, 0.0, 0.046):
                M.cyl(0.011, 0.043, (X, y + dy, 2.300), "brass", seg=7)
            for sy in (-1, 1):
                M.lathe([(0.011, 0), (0.007, 0.004), (0.010, 0.012), (0, 0.020)], (X, y + sy * 0.069, 2.300), "brass", seg=6, rot=(0, 0, 0 if sy > 0 else 180))
            for dy, dz in ((-0.045, 2.18), (0.0, 2.235), (0.045, 2.18)):
                with M.at((x + s * 0.004, y + dy, dz), (0, s * 90, 0)):
                    screw(0, 0, 0, 0.007)

    # the attic is not finished, and does not pretend: a raw beam, raw posts,
    # and its plate already up, by one screw
    P = "raw_timber"
    bar(-PINE, PINE, 6.774, 6.866, z, 2.240, P, bevel=0.006, tint=0.98, skip="kb", grain="x")
    for s in (-1, 1):
        a, b = 2.690, 2.862
        pts = [(s * a, 6.866), (s * b, 6.866), (s * b, slope_y(b) + (0.0 if s < 0 else -0.004)), (s * a, slope_y(a) + (0.0 if s < 0 else -0.004))]
        sawn(pts, 0.045, P, at=(0, 0, z - 0.005), soft=0.005, tint=[1.0, 0.94][s > 0])
        nails([(s * (a + 0.05), y) for y in (6.93, 7.0)] + [(s * (b - 0.05), y) for y in (6.94, 7.02)], z + 0.0417)
    pencil([[(2.72, 6.99), (2.84, 6.99)], [(2.72, 7.40), (2.835, 7.395)], [(2.75, 7.03), (2.81, 7.12)], [(2.81, 7.03), (2.75, 7.12)]], z + 0.0418)
    with M.at((-0.24, 6.846, 2.2402), (0, 0, -4.2)):
        w = 0.42
        h = w * SIGNS["attic"][3] / SIGNS["attic"][2]
        with M.at((w / 2 - 0.02, -h / 2 + 0.025, 0)):
            bar(-w / 2 - 0.005, w / 2 + 0.005, -h / 2 - 0.005, h / 2 + 0.005, 0.0, 0.0055, "brass", bevel=0.002, skip="")
            sign("attic", w, (0, 0, 0.0073), "shell_plate")
            screw(-w / 2 + 0.015, 0, 0.0073, 0.0065)


def pencil(lines, z, w=0.0045):
    """A builder's pencil: thin dark strokes on raw boards, in wall
    coordinates."""
    V, F = [], []
    for L in lines:
        P = [Vector(p) for p in L]
        for a, b in zip(P, P[1:]):
            d = (b - a).normalized()
            q = Vector((-d.y, d.x)) * w / 2
            k = len(V)
            V += [(*(a - q), z), (*(b - q * 0.7), z), (*(b + q * 0.7), z), (*(a + q), z)]
            F.append((k, k + 1, k + 2, k + 3))
    M.mesh(V, F, "iron", tint="#8a8a90")


def pencil_marks():
    """What the builders worked out where they stood."""
    digits = {  # strokes on a 4 by 6 grid
        "0": [[(0, 1), (1, 0), (3, 0), (4, 1.5), (4, 4.5), (3, 6), (1, 6), (0, 4.5), (0, 1)]], "1": [[(1, 4.6), (2.4, 6), (2.2, 0)]],
        "2": [[(0, 4.8), (1, 6), (3, 6), (4, 4.6), (3.4, 3), (0, 0), (4.2, 0.1)]], "3": [[(0, 5.4), (2, 6), (3.7, 5), (3, 3.4), (1.5, 3.1), (3.4, 2.7), (4, 1.4), (2.6, 0), (0, 0.4)]],
        "4": [[(3, 0), (3, 6), (0, 2), (4.3, 2)]], "5": [[(3.8, 6), (0.6, 6), (0.3, 3.4), (2.6, 3.7), (4, 2.2), (3.2, 0.3), (0, 0.2)]], "6": [[(3.4, 6), (1, 4), (0, 1.6), (1.4, 0), (3.4, 0.4), (3.8, 2), (2.2, 3), (0.3, 2.2)]],
        "7": [[(0, 6), (4, 6), (1.4, 0)], [(0.8, 3), (3.4, 3.2)]], "8": [[(2, 3.2), (0.4, 4.6), (2, 6), (3.6, 4.7), (2, 3.2), (0, 1.5), (2, 0), (4, 1.5), (2, 3.2)]], "9": [[(3.8, 4), (2, 3), (0.3, 4.4), (1.6, 6), (3.6, 5.4), (3.8, 3.6), (2.6, 0)]],
        "x": [[(0, 0), (4, 4)], [(0, 4), (4, 0)]], "=": [[(0, 2), (4, 2.2)], [(0, 3.6), (4, 3.8)]], "+": [[(0, 2.8), (4, 3)], [(2, 1), (2.1, 5)]], "-": [[(0.4, 3), (3.4, 3.1)]], "?": [[(0, 4.8), (1.2, 6), (3.2, 5.6), (3.4, 4), (1.8, 3), (1.8, 1.6)], [(1.8, 0.3), (1.9, 0)]], ".": [[(0.5, 0), (0.9, 0.3)]],
        "U": [[(0, 6), (0.2, 1), (2, 0), (3.8, 1), (4, 6)]], "P": [[(0, 0), (0, 6), (3, 5.8), (3.8, 4.4), (2.6, 3), (0, 2.8)]],
    }

    def write(text, x, y, h, slant=0.18):
        out, k = [], h / 6
        for c in text:
            for L in digits.get(c, []):
                out.append([(x + (p + q * slant) * k + rng.uniform(-0.1, 0.1) * k, y + q * k + rng.uniform(-0.1, 0.1) * k) for p, q in L])
            x += k * (5.6 if c != " " else 3.5)
        return out

    with wall("left", PINE):
        z = 0.0042
        pencil(write("142 x 32", -1.72, 7.12, 0.075) + write("= 4544", -1.70, 7.00, 0.075) + [[(-1.70, 6.985), (-1.28, 6.99)]], z)
        pencil([[(0.62 + 0.035 * i, 7.02 + 0.004 * (i % 2)), (0.63 + 0.035 * i, 7.13)] for i in range(4)] + [[(0.59, 7.03), (0.78, 7.12)]] + [[(0.86 + 0.035 * i, 7.02), (0.87 + 0.035 * i, 7.13)] for i in range(3)], z)
        pencil([[(1.52, 6.86), (1.52, 7.24)], [(1.46, 7.16), (1.52, 7.25), (1.58, 7.16)]] + write("UPP", 1.62, 7.06, 0.08), z)
        pencil([[(-0.62, 6.72), (-0.60, 7.50)]] + [[(-0.68, 7.44), (-0.54, 7.30)], [(-0.54, 7.44), (-0.68, 7.30)]], z)
    with wall("back", -ZB):
        z = 0.0042
        # a small house with a crane on its roof: what this is going to be
        o = Vector((1.05, 7.35))
        s = 0.42
        q = lambda L: [tuple(o + Vector(p) * s) for p in L]
        pencil([q([(0, 0), (1.3, 0.02), (1.29, 0.75), (0.0, 0.74), (0, 0)]), q([(-0.12, 0.70), (0.63, 1.34), (1.42, 0.69)]), q([(0.12, 0.74), (0.14, 1.42), (1.2, 1.43), (1.19, 0.80)]), q([(0.02, 1.38), (0.68, 1.95), (1.33, 1.38)]),
                q([(0.5, 0.0), (0.5, 0.42), (0.78, 0.42), (0.78, 0.0)]), q([(0.32, 0.9), (0.32, 1.2), (0.62, 1.2), (0.62, 0.9), (0.32, 0.9)]), q([(1.5, 0.0), (1.62, 0.95), (1.98, 0.30)]), q([(1.98, 0.30), (1.98, 0.12)])], z, w=0.006)
        pencil(write("?", 1.55, 7.72, 0.13), z)
        pencil(write("2.34 + 2.34", -1.05, 7.10, 0.075), z)
        pencil([[(-2.60 + 0.0, 6.98), (-1.02, 6.985)]], z)


# ================================================================ under the jetty


def bracket(z, mend):
    """One of the three knees that carry the surfing room. They were cut for a
    smaller room. mend: what was done about it."""
    O = "old_timber"
    t = rng.uniform(0.92, 1.06)
    sag = {"straps": 1.6, "sister": 1.0, "prop": 2.2}[mend]
    with M.at((RED, 0, z)):
        # wall post, on a stone corbel
        bar(0.0, 0.135, 1.00, 2.56, -0.085, 0.085, O, bevel=0.012, tint=t, skip="l")
        with M.at((0, 0, -0.085)):
            sawn([(0.0, 1.0), (0.135, 1.0), (0.120, 0.93), (0.07, 0.90), (0.045, 0.84), (0.0, 0.82)], 0.17, O, soft=0.006, back=True, tint=t)
        with M.at((0, 2.56, 0), (0, 0, -sag)):
            # arm, its nose carved
            arm = [(0.0, -0.09), (1.18, -0.09), (1.24, -0.075), (1.27, -0.045), (1.33, -0.035), (1.38, 0.0), (1.38, 0.09), (0.0, 0.09)]
            with M.at((0, 0, -0.08)):
                sawn(arm, 0.16, O, soft=0.008, back=True, tint=t * 1.03, grain="x")
            # the knee, sawn from a grown crook: thick, and curved like a rib
            cx, cy, R0, R1 = 1.30, -1.36, 1.14, 1.31
            outer = arc(cx, cy, R1, 172, 98, 12)
            inner = arc(cx, cy, R0, 98, 172, 12)
            knee = [(max(x, 0.10), min(y, -0.085)) for x, y in outer] + [(max(x, 0.10), min(y, -0.085)) for x, y in inner]
            with M.at((0, 0, -0.072)):
                sawn(knee, 0.144, O, soft=0.010, back=True, tint=t * 0.97, grain="y")
            on = lambda a, r: (cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
            for a in (163, 158, 108, 103):  # trenails
                x, y = on(a, 1.225)
                for s in (-1, 1):
                    M.lathe([(0.013, 0), (0.012, 0.007), (0, 0.009)], (x, y, s * 0.072), "raw_timber", seg=7, rot=(s * 90, 0, 0), tint=0.7)

            def strap(a, tilt=0.0, w=0.05):
                """An iron band round the knee, drawn up with a bolt."""
                x, y = on(a, 1.225)
                with M.at((x, y, 0), (0, 0, a - 90 + tilt)):
                    hh, d = 0.092, 0.079
                    ring = [(-w / 2, hh, -d), (-w / 2, hh, d), (-w / 2, -hh, d), (-w / 2, -hh, -d)]
                    V = ring + [(p[0] + w, p[1], p[2]) for p in ring]
                    M.mesh(V, [((i + 1) % 4, 4 + (i + 1) % 4, 4 + i, i) for i in range(4)], "iron", tint=0.9)
                    for s in (-1, 1):
                        face([(-w / 2, hh, s * d), (w / 2, hh, s * d), (w / 2, hh - 0.012, s * (d - 0.006)), (-w / 2, hh - 0.012, s * (d - 0.006))], "iron", (0, 0, s))
                        M.cyl(0.013, 0.014, (0, 0.035, s * (d + 0.005)), "iron", seg=6, rot=(90, 0, 0))
                        M.cyl(0.013, 0.014, (0, -0.035, s * (d + 0.005)), "iron", seg=6, rot=(90, 0, 0))

            def crack(a0, a1, r, s, wide=0.011):
                """It opened along the grain."""
                n = 9
                V = []
                for i in range(n + 1):
                    a = a0 + (a1 - a0) * i / n
                    w = wide * math.sin(math.pi * i / n) ** 0.7
                    j = r + 0.012 * n1(i * 0.9, a0)
                    V += [(*on(a, j - w), s * 0.0735), (*on(a, j + w), s * 0.0735)]
                F = [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n)]
                a, b, c = (Vector(V[k]) for k in F[4][:3])
                if (b - a).cross(c - a).z * s < 0:
                    F = [f[::-1] for f in F]
                M.mesh(V, F, "old_timber", tint=0.10)

            if mend == "straps":
                for s in (-1, 1):
                    crack(152, 118, 1.22, s)
                strap(149)
                strap(135, 3)
                strap(121, -2)
                # a wedge driven in where it had opened widest
                x, y = on(128, 1.225)
                with M.at((x, y, 0.074), (0, 0, 40)):
                    M.box((0.085, 0.028, 0.03), (0, 0, 0.004), "raw_timber", bevel=0.003)
            elif mend == "sister":
                # a new plank bolted along the old one, and rope before that
                for s, k in ((1, 1.0), (-1, 0.95)):
                    pts = arc(cx, cy, 1.292, 160, 110, 7) + arc(cx, cy, 1.165, 110, 160, 7)
                    with M.at((0, 0, s * 0.072), (0, 0 if s > 0 else 180, 0)):
                        sawn([(p[0] * s, p[1]) for p in pts], 0.034, "raw_timber", soft=0.005, tint=k)
                        for a in (155, 141, 129, 115):
                            x, y = on(a, 1.23)
                            M.cyl(0.020, 0.004, (x * s, y, 0.036), "iron", seg=10, rot=(90, 0, 0), tint=0.8)
                            M.cyl(0.011, 0.014, (x * s, y, 0.043), "iron", seg=6, rot=(90, 0, 0))
                x, y = on(147, 1.228)
                with M.at((x, y, 0), (0, 0, 147 - 90)):
                    P = []
                    for i in range(6 * 8 + 1):
                        a = 2 * math.pi * i / 8
                        c, s = math.cos(a), math.sin(a)
                        P.append((-0.045 + 0.09 * i / 48, 0.088 * math.copysign(abs(c) ** 0.45, c), 0.120 * math.copysign(abs(s) ** 0.45, s)))
                    M.tube(P, 0.0085, "cloth", seg=5, tint="#c2a874", caps=False)
                    M.tube([P[-1], (0.06, -0.02, 0.128), (0.05, -0.10, 0.130), (0.062, -0.17, 0.126)], [0.0085, 0.0085, 0.008, 0.011], "cloth", seg=5, tint="#c2a874")
            else:
                for s in (-1, 1):
                    crack(146, 104, 1.21, s, 0.014)
                strap(125)
        if mend == "prop":
            # an honest pole under the tip, on a pile of offcuts
            top = 2.56 - 0.09 - math.tan(math.radians(sag)) * 1.10
            M.tube([(1.13, 0.30, 0.02), (1.115, 1.2, 0.012), (1.10, top - 0.03, 0.0)], [0.062, 0.057, 0.052], "raw_timber", seg=10)
            M.box((0.20, 0.035, 0.17), (1.10, top - 0.018, 0), "raw_timber", bevel=0.004, tint=0.9, rot=(0, 0, -sag))
            y = -0.05
            for hh, r in ((0.15, 4), (0.075, -9), (0.075, 7), (0.05, -3)):
                M.box((0.30 - y * 0.25, hh, 0.26), (1.13, y + hh / 2, 0.02), rng.choice(("old_timber", "raw_timber")), bevel=0.006, rot=(0, r, 0), tint=rng.uniform(0.85, 1.05))
                y += hh
            for s in (-1, 1):  # folding wedges
                sawn([(-0.09, 0), (0.09, 0), (0.09, 0.034), (-0.09, 0.006)], 0.06, "raw_timber", at=(1.13 + s * 0.012, y + (0 if s > 0 else 0.036), -0.01), rot=(0, 0, 0 if s > 0 else 180), soft=0.003, back=True, tint=0.92)
        # shims between the arm and the beam: the storey is level, the arms are not
        drop = math.tan(math.radians(sag))
        for x in (0.72, 1.18):
            y0 = 2.65 - drop * x
            n = max(1, round((2.668 - y0) / 0.013))
            for i in range(n):
                hh = (2.668 - y0) / n
                M.box((0.11 + 0.03 * rng.random(), hh, 0.15 + 0.03 * rng.random()), (x + rng.uniform(-0.02, 0.02), y0 + hh * (i + 0.5), rng.uniform(-0.01, 0.01)), "raw_timber" if i % 2 else "old_timber", bevel=0.001, rot=(0, rng.uniform(-9, 9), 0), tint=rng.uniform(0.8, 1.1))


def jetty():
    """The underside of the surfing room, where it reaches out past the storey
    that carries it."""
    O = "old_timber"
    for x0, x1 in ((RED - 0.03, OR), (OL, -RED + 0.03)):
        n = 26
        for i in range(n):  # soffit boards, running out from the wall
            a, b = ZB + (ZF - ZB) * i / n, ZB + (ZF - ZB) * (i + 1) / n
            face([(x0, 2.762, a + 0.002), (x1, 2.762, a + 0.002), (x1, 2.762, b - 0.002), (x0, 2.762, b - 0.002)], O, (0, -1, 0), tint=mixc("#c9b27a", "#8d7f63", rng.random()), grain="x")
    # a long beam gathers the floor and hands it to the brackets
    with M.at((3.90, 0, 0)):
        bar(-0.09, 0.09, 2.665, 2.762, ZB + 0.05, ZF - 0.03, O, bevel=0.010, skip="t", tint=0.92, grain="z")
    for z in (-1.98, -0.60, 0.62, 2.02):  # joist ends peep out under the skirt on the left
        bar(OL + 0.02, -RED + 0.02, 2.665, 2.762, z - 0.05, z + 0.05, O, bevel=0.006, skip="tr", tint=0.95, grain="x")
    bracket(1.93, "straps")
    bracket(0.05, "sister")
    bracket(-1.92, "prop")


def lantern():
    """It hangs from the first bracket, over the tricycle."""
    x, y, z = 3.63, 2.385, 1.93
    with M.at((x, y, z)):
        M.tube([(0, 0.06, 0), (0, 0.0, 0), (0.018, -0.022, 0), (0, -0.040, 0), (-0.018, -0.022, 0)], 0.006, "iron", seg=5, smooth_path=2)
    with M.part("lantern", origin=(x, y - 0.022, z)):
        with M.at((x, y - 0.055, z), (0, 22, 0)):
            I = "iron"
            M.tube([(0.034 * math.cos(a), 0.012 + 0.034 * math.sin(a) - 0.012, 0) for a in [2 * math.pi * i / 10 for i in range(11)]], 0.0045, I, seg=5, caps=False)
            M.lathe([(0.020, -0.052), (0.028, -0.048), (0.020, -0.034), (0.0, -0.030)], (0, 0, 0), I, seg=10)
            M.lathe([(0.112, -0.135), (0.118, -0.128), (0.100, -0.112), (0.050, -0.070), (0.026, -0.056), (0.018, -0.046)], (0, 0, 0), I, seg=6)
            M.lathe([(0.0, -0.110), (0.106, -0.132)][::-1], (0, 0, 0), I, seg=6)
            for i in range(6):
                a = math.radians(60 * i)
                M.tube([(0.097 * math.sin(a), -0.13, 0.097 * math.cos(a)), (0.080 * math.sin(a), -0.355, 0.080 * math.cos(a))], 0.0055, I, seg=4, caps=False)
            M.lathe([(0.0, -0.392), (0.050, -0.392), (0.082, -0.378), (0.094, -0.366), (0.094, -0.352), (0.0, -0.350)], (0, 0, 0), I, seg=6)
            M.lathe([(0.079, -0.353), (0.095, -0.134)], (0, 0, 0), "glass", seg=6)
            M.lathe([(0.026, -0.350), (0.026, -0.275), (0.020, -0.268), (0, -0.271)], (0, 0, 0), "white_gloss", seg=10, tint="#f4e6c8")
            M.lathe([(0.0, -0.268), (0.012, -0.252), (0.014, -0.236), (0.007, -0.212), (0.0, -0.190)], (0, 0, 0), "bulb", seg=8)
    M.light("lamp", (x, y - 0.29, z), watts=26, color="#ffb765", radius=0.03)
    M.anchor("lantern", (x, y - 0.285, z))


# ================================================================ the left side: what lives out of doors from May to September


def rounds(r, seg=12):
    """A circle round the origin, closed."""
    return [(r * math.cos(t), r * math.sin(t)) for t in [2 * math.pi * i / seg for i in range(seg + 1)]]


def shed():
    """A lean-to against the storey's left side. In it: croquet, badminton, a
    pair of stilts, pots inside pots, and the can they are watered from."""
    O, G = "old_timber", "white_gloss"
    with wall("left", RED):
        x0, x1, d = -1.98, -0.90, 0.56
        for x in (x0, x1):
            bar(x - 0.045, x + 0.045, -0.15, 1.40, d - 0.05, d + 0.04, O, bevel=0.006, skip="", tint=rng.uniform(0.9, 1.05))
            bar(x - 0.035, x + 0.035, 0.2, 1.62, 0.0, 0.06, O, bevel=0.004, tint=0.9)
            for y in (0.42, 1.06):
                s = 1 if x < -1.5 else -1
                bar(*sorted((x + s * 0.045, x + s * 0.020)), y - 0.040, y + 0.040, 0.03, d + 0.02, O, bevel=0.003, skip="", tint=rng.uniform(0.85, 1.1), grain="z")
            with M.at((x, 1.615, 0.0), (24.4, 0, 0)):
                bar(-0.03, 0.03, -0.075, 0.0, 0.0, 0.72, O, bevel=0.004, tint=0.9, grain="z")
        bar(x0 - 0.12, x1 + 0.12, 1.325, 1.40, d - 0.025, d + 0.035, O, bevel=0.005, skip="", tint=1.0, grain="x")
        # roof boards, a lath over every joint, and what has settled on them
        with M.at((0, 1.625, -0.02), (24.4, 0, 0)):
            a, b, n = x0 - 0.14, x1 + 0.14, 7
            for i in range(n):
                w = (b - a) / n
                bar(a + i * w + 0.002, a + (i + 1) * w - 0.002, 0.0, 0.022, 0.0, 0.78 + rng.uniform(-0.016, 0.016), O, bevel=0.003, skip="k", tint=rng.uniform(0.85, 1.15), grain="z")
                if i:
                    bar(a + i * w - 0.017, a + i * w + 0.017, 0.021, 0.036, 0.0, 0.775, O, bevel=0.003, skip="kb", tint=rng.uniform(0.8, 1.0), grain="z")
            for x, z, r, h, k in ((-1.97, 0.62, 0.15, 0.10, 3), (-1.05, 0.10, 0.13, 0.09, 0), (-0.84, 0.66, 0.10, 0.07, 0)):
                moss((x, 0.012, z), r, h, turn=rng.uniform(0, 360), stalks=k)
            with M.at((-1.40, 0.032, 0.43), (0, 35, 0)):
                snail_shell(0.165)
        # croquet: mallets on their heads, and the balls in a row in front of them
        bands = ("#f2c12e", "#3f8fbf", "#ee8fa4", "#f5ead2")
        for i, c in enumerate(bands[:3]):
            x = -1.85 + 0.120 * i
            a, b = Vector((x, 0.028, 0.30)), Vector((x + 0.05 - 0.03 * i, 0.90 - 0.03 * i, 0.055))
            M.tube([a, b], 0.0105, "raw_timber", seg=6, tint="#e2bd88")
            M.tube([b - (b - a) * 0.20, b + (b - a) * 0.01], 0.0150, G, seg=6, tint=c)
            with M.at(tuple(a), (0, 16 * (i - 1), 0)):
                M.lathe([(0, -0.095), (0.036, -0.095), (0.041, -0.088), (0.041, -0.056), (0.041, -0.055), (0.041, -0.034), (0.041, -0.033), (0.041, 0.088), (0.036, 0.095), (0, 0.095)], (0, 0, 0), G, seg=10, rot=(90, 0, 0), tint=["#e2bd88", "#e2bd88", "#e2bd88", "#e2bd88", c, c, "#e2bd88", "#e2bd88", "#e2bd88", "#e2bd88"])
        for i, c in enumerate(bands):
            M.ball(0.050, (-1.88 + 0.105 * i, 0.035, 0.475 + 0.016 * (i % 2)), G, seg=10, rings=7, tint=c)
        for i in range(3):  # hoops over a nail
            M.tube([(-0.985 - 0.012 * i, 1.04 - 0.01 * i, 0.10 + 0.035 * i), (-0.985 - 0.012 * i, 1.30, 0.14 + 0.035 * i), (-0.985 - 0.012 * i, 1.04 - 0.02 * i, 0.22 + 0.035 * i)], 0.006, G, seg=4, tint="#f5ead2", smooth_path=3, caps=False)
        # badminton, hung on the front post
        for x, turn_ in ((x0, 0), (x0 + 0.005, 24)):
            with M.at((x, 1.20, d + 0.048 + 0.018 * (turn_ > 0)), (0, 0, -8 + turn_)):
                P = [(0.088 * math.sin(t), -0.58 - 0.112 * math.cos(t), 0) for t in [2 * math.pi * i / 14 for i in range(15)]]
                M.tube(P, 0.0075, G, seg=4, tint="#e9c48c", caps=False)
                M.tube([(0, -0.47, 0), (0, -0.20, 0)], 0.0070, G, seg=5, tint="#e9c48c")
                M.tube([(0, -0.20, 0), (0, -0.01, 0)], 0.0125, G, seg=6, tint="#3f8fbf" if turn_ else "#ee8fa4")
                for k in (-0.055, -0.0275, 0, 0.0275, 0.055):
                    h = 0.112 * math.sqrt(1 - (k / 0.088) ** 2)
                    M.tube([(k, -0.58 - h, 0), (k, -0.58 + h, 0)], 0.0016, "cloth", seg=3, tint="#fbf3dd", caps=False)
                    w = 0.088 * math.sqrt(1 - (k * 1.4 / 0.112) ** 2)
                    M.tube([(-w, -0.58 + k * 1.4, 0.002), (w, -0.58 + k * 1.4, 0.002)], 0.0016, "cloth", seg=3, tint="#fbf3dd", caps=False)
        # pots, one inside the other, and one that somebody has begun on
        clay = lambda: mixc("#c9764a", "#a85a38", rng.random())
        pot = [(0, 0), (0.046, 0), (0.062, 0.088), (0.070, 0.088), (0.071, 0.112), (0.062, 0.112), (0.054, 0.060)]
        for i in range(3):
            with M.at((-1.24 + 0.046 * i, 0.058, 0.20), (0, 90, 0)), M.at((0, 0, 0), (88, 0, 0)):
                M.lathe(pot, (0, 0, 0), "plaster", seg=11, tint=clay())
        with M.at((-1.19, -0.014, 0.485)):
            M.lathe(pot, (0, 0, 0), "plaster", seg=11, tint=clay())
            M.lathe([(0.058, 0.096), (0, 0.101)], (0, 0, 0), "plaster", seg=11, tint="#4a3a2c")
            M.grow(seedling(0.34), at=(0, 0.095, 0), turn=70)
        # the can: zinc, with a brass rose, and a dent
        with M.at((-1.03, -0.012, 0.365), (0, 170, 0), 1.25):
            M.lathe([(0, 0), (0.072, 0), (0.075, 0.006), (0.072, 0.012), (0.071, 0.080), (0.074, 0.084), (0.071, 0.088), (0.068, 0.140), (0.060, 0.150), (0.056, 0.150), (0.060, 0.120), (0, 0.118)], (0, 0, 0), "tin", seg=14, tint=["#a8b0ae"] * 11 + ["#3f6a72"])
            M.tube([(0.060, 0.030, 0), (0.118, 0.085, 0), (0.175, 0.178, 0)], [0.018, 0.013, 0.010], "tin", seg=7, tint="#a8b0ae")
            M.lathe([(0.010, 0), (0.030, 0.026), (0, 0.032)], (0.172, 0.172, 0), "brass", seg=9, rot=(0, 0, -34))
            M.tube([(-0.058, 0.142, 0), (-0.045, 0.205, 0), (0.030, 0.205, 0), (0.058, 0.146, 0)], 0.007, "tin", seg=5, tint="#8f9896", smooth_path=2)
            M.tube([(-0.070, 0.126, 0), (-0.118, 0.112, 0), (-0.116, 0.050, 0), (-0.070, 0.030, 0)], 0.007, "tin", seg=5, tint="#8f9896", smooth_path=2)
        # the stilts
        for i, (x, c) in enumerate(((-0.775, "#f2c12e"), (-0.700, "#58a9cf"))):
            a, b = Vector((x, 0.0, 0.40 - 0.05 * i)), Vector((x - 0.02, 1.50 + 0.05 * i, 0.045))
            lath(a, b, 0.034, 0.034, G, tint=c)
            p = a.lerp(b, 0.24)
            lath(p + Vector((0, 0.0, 0.03)), p + Vector((0, 0.062, 0.018)), 0.040, 0.075, G, tint="#f5ead2", across=(1, 0, 0))
    with wall("left", RED - 0.022):
        yard_lamp(-1.38, 2.34, 24)


def snail_shell(r):
    """Empty, and older than the shed. Yellow with brown bands, as they are in
    gardens. It lies on its side, its mouth toward +x."""
    V, F, T, seg, n, turns = [], [], [], 9, 32, 3.1
    bands = ["#efcf6c", "#efcf6c", "#5d3a22", "#efcf6c", "#5d3a22", "#f2d77c", "#6d4526", "#f3dc90", "#efcf6c"]
    for i in range(n + 1):
        t = i / n
        a, k = -2 * math.pi * turns * (1 - t), 2.0 ** (-(1 - t) * turns * 1.15)
        R, q = r * 0.58 * k, r * 0.46 * k
        for j in range(seg):
            b = 2 * math.pi * j / seg
            d = R + q * math.cos(b)
            V.append((d * math.cos(a), q * math.sin(b) * 0.92 + r * 0.62 * (1 - k), d * math.sin(a)))
            T.append(dim(bands[j], 0.80 + 0.20 * (0.5 + 0.5 * math.sin(i * 2.2)) if i < n else 1.1))
    for i in range(n):
        for j in range(seg):
            F.append((i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j))
    with M.at((0, r * 0.42, 0), (14, 0, 6)):
        M.mesh(V, F, "white_gloss", tint=T, smooth=True, jitter=False)
        M.mesh(V[-seg:], [tuple(range(seg))], "white_gloss", tint="#3a2418", jitter=False)


def tap():
    """With a hose that has been promised a holder since spring, a thermometer
    that can be read from indoors, and a horseshoe, the right way up."""
    with wall("left", RED), M.at((1.62, 0.78, 0)):
        M.lathe([(0.030, 0), (0.028, 0.008), (0.012, 0.012), (0.012, 0.055)], (0, 0, 0), "brass", seg=9, rot=(90, 0, 0))
        M.tube([(0, 0, 0.05), (0, 0.004, 0.085), (0, -0.010, 0.112), (0, -0.055, 0.118)], [0.014, 0.018, 0.013, 0.012], "brass", seg=7, smooth_path=2)
        M.cyl(0.006, 0.05, (0, 0.032, 0.080), "brass", seg=6)
        M.tube([(x, 0.058, 0.080 + z) for x, z in rounds(0.028, 10)], 0.0055, "white_gloss", seg=5, tint="#3f8fbf", caps=False)
        M.tube([(-0.028, 0.058, 0.080), (0.028, 0.058, 0.080)], 0.004, "white_gloss", seg=4, tint="#3f8fbf")
        M.tube([(0.018 * math.cos(1.2), -0.040, 0.118), (0, -0.075, 0.118), (-0.03, -0.40, 0.14), (-0.06, -0.70, 0.19), (-0.16, -0.755, 0.30), (-0.05, -0.765, 0.42), (0.12, -0.765, 0.36), (0.10, -0.765, 0.22), (-0.06, -0.750, 0.20), (-0.20, -0.740, 0.34), (-0.10, -0.752, 0.50), (0.12, -0.765, 0.47), (0.24, -0.765, 0.30)], 0.0135, "white_gloss", seg=6, tint="#f0b93c", smooth_path=3)
        M.lathe([(0.015, 0), (0.017, 0.01), (0.011, 0.05), (0.008, 0.055)], (0.24, -0.765, 0.30), "brass", seg=7, rot=(90, 145, 0))
    with wall("left", RED), M.at((1.60, 1.72, 0)):
        h = 0.092 * SIGNS["thermometer"][3] / SIGNS["thermometer"][2]
        bar(-0.056, 0.056, -h / 2 - 0.012, h / 2 + 0.012, 0.0, 0.018, W, bevel=0.004, tint="#f4efe2")
        sign("thermometer", 0.092, (0, 0, 0.0197), "shell_sign")
        bar(-0.070, 0.070, h / 2 + 0.012, h / 2 + 0.024, 0.0, 0.050, W, bevel=0.003)
    with wall("left", RED), M.at((1.84, 2.30, 0.030), (0, 0, 4)):
        P = [(0.088 * math.sin(t), -0.020 - 0.105 * math.cos(t), 0.006) for t in [-2.45 + 4.90 * i / 14 for i in range(15)]]
        ribbon(P, 0.012, 0.030, (0, 0, 1), "iron", tint=1.5)
        for i in (1, 3, 5, 9, 11, 13):
            M.lathe([(0.0055, 0), (0, 0.004)], (P[i][0] * 0.99, P[i][1], 0.012), "tin", seg=5, rot=(90, 0, 0))


def birdhouse():
    """A very small house on the wall of a small one. It is let to somebody who
    cannot fly well when it rains, hence the ladder."""
    B, G = "#7fbdd8", "white_gloss"
    with wall("left", -OL), M.at((1.86, 5.50, 0.022), (0, 0, 0)):
        bar(-0.095, 0.095, -0.14, 0.16, 0.0, 0.016, W, bevel=0.003, tint="#e6dcc6")
        front = [(-0.085, -0.10), (0.085, -0.10), (0.085, 0.070), (0, 0.150), (-0.085, 0.070)]
        sawn(front, 0.150, G, at=(0, 0, 0.014), soft=0.004, tint=B)
        for s in (-1, 1):
            lath((s * 0.112, 0.038, 0.094), (-s * 0.006, 0.166 if s < 0 else 0.158, 0.094), 0.195, 0.012, W, tint="#f3ead4", across=(0, 0, 1))
        M.lathe([(0.036, 0), (0.040, 0.004), (0.036, 0.009), (0.031, 0.009)], (0, 0.030, 0.163), G, seg=14, rot=(90, 0, 0), tint="#f6efdc")
        M.lathe([(0.034, 0.0015), (0, 0.0015)], (0, 0.030, 0.1645), "black_gloss", seg=12, rot=(90, 0, 0))
        M.tube([(0, -0.034, 0.160), (0, -0.034, 0.215)], 0.0065, W, seg=6, tint="#f3ead4")
        # the tenant, half out
        with M.at((0.0, 0.026, 0.165), (20, 0, 0)):
            M.ball(0.026, (0, 0, 0.004), G, seg=10, rings=6, tint="#1d1a1a", squash=0.8)
            for s in (-1, 1):
                M.ball(0.0070, (s * 0.014, 0.010, 0.022), G, seg=6, rings=4, tint="#fbf6e6")
                M.tube([(s * 0.008, 0.016, 0.018), (s * 0.018, 0.038, 0.030), (s * 0.028, 0.040, 0.040)], 0.0022, G, seg=3, tint="#1d1a1a", caps=False)
        # the ladder: string, and matches for rungs
        sway = lambda y: (0.018 * math.sin(y * 3.1), 0.165 + 0.020 * math.sin(y * 2.2 + 0.4))
        for s in (-1, 1):
            M.tube([(s * 0.032 + sway(y)[0], -0.040 - y, sway(y)[1]) for y in [0.16 * i for i in range(8)]], 0.0028, "cloth", seg=3, tint="#e6d7b4", caps=False)
        for i in range(12):
            y = 0.055 + 0.088 * i
            x, z = sway(y)
            M.tube([(x - 0.042, -0.040 - y, z), (x + 0.042, -0.040 - y, z)], 0.0052, "raw_timber", seg=4, tint="#ecd2a0")


def wheelbarrow():
    """Home from the wood with one wild strawberry. There was no room for two."""
    B, G = "#6fb3d2", "white_gloss"
    with M.at((-3.20, -0.014, 1.98), (-0.6, 88, 0)):  # on the path, where no grass is in the way
        M.box((0.200, 0.014, 0.300), (0, 0.150, 0.0), G, tint=dim(B, 0.8), bevel=0.003)
        for s in (-1, 1):
            M.box((0.014, 0.120, 0.345), (s * 0.122, 0.205, 0.0), G, tint=dim(B, rng.uniform(0.92, 1.05)), rot=(0, 0, -s * 18), bevel=0.004, grain="z")
            lath((s * 0.050, 0.085, 0.300), (s * 0.165, 0.268, -0.440), 0.024, 0.028, W, tint="#e9d2a6", across=(1, 0, 0))
            M.tube([(s * 0.158, 0.257, -0.395), (s * 0.168, 0.272, -0.455)], 0.0195, G, seg=7, tint="#f2c12e")
            lath((s * 0.118, 0.190, -0.165), (s * 0.128, 0.0, -0.205), 0.026, 0.024, W, tint="#e9d2a6", across=(0, 0, 1))
        for z, r in ((0.158, 20), (-0.158, -20)):
            M.box((0.232, 0.120, 0.014), (0, 0.205, z), G, tint=dim(B, rng.uniform(0.92, 1.05)), rot=(r, 0, 0), bevel=0.004, grain="x")
        with M.at((0, 0.085, 0.302), (0, 90, 0)):
            wheel(0.085, 0.020, "#f2c12e", 5)
        M.tube([(-0.058, 0.085, 0.302), (0.058, 0.085, 0.302)], 0.008, "iron", seg=5)
        # the berry, on its side, seeds and all
        with M.at((0, 0.292, -0.150), (-82, 0, 0)):
            r = 0.132
            M.grow(plants.berry(rng, r), turn=20)
            form = [(0.0, 0.0), (0.75, -0.25), (1.0, -0.8), (0.86, -1.4), (0.5, -1.95)]
            for i in range(40):
                k = 0.9 + 3.0 * (i + 0.5) / 40
                j = int(k)
                f = k - j
                pr, py = form[j][0] * (1 - f) + form[j + 1][0] * f, form[j][1] * (1 - f) + form[j + 1][1] * f
                a = i * 2.39996
                n = Vector((math.cos(a), 0.25 - 0.28 * k / 2, math.sin(a))).normalized()
                p = Vector((pr * r * math.cos(a), py * r, pr * r * math.sin(a))) + n * 0.001
                u = n.orthogonal().normalized()
                v = n.cross(u)
                M.mesh([p + u * 0.0065, p + v * 0.0050, p - u * 0.0065, p - v * 0.0050, p + n * 0.0065], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], "petal", tint="#f2c95a", smooth=True, jitter=False)
            M.tube([(0, 0, 0), (0.01, 0.07, -0.02), (0.05, 0.15, -0.05)], [0.011, 0.009, 0.012], "leaf", seg=5, tint="#8fb45c")


def wheel(r, w, hub, spokes=6, tyre="#f3ead4"):
    """A wheel in the plane of x and y, its axle along z."""
    M.lathe([(r - 0.022, -w / 2), (r - 0.004, -w / 2), (r, 0), (r - 0.004, w / 2), (r - 0.022, w / 2), (r - 0.022, -w / 2)], (0, 0, 0), "white_gloss", seg=18, rot=(90, 0, 0), tint=tyre)
    for i in range(spokes):
        a = 2 * math.pi * (i + 0.25) / spokes
        M.tube([(0, 0, 0), ((r - 0.018) * math.cos(a), (r - 0.018) * math.sin(a), 0)], 0.0060, "white_gloss", seg=4, tint=hub, caps=False)
    M.lathe([(0, -w * 0.9), (0.020, -w * 0.8), (0.020, w * 0.8), (0, w * 0.9)], (0, 0, 0), "white_gloss", seg=8, rot=(90, 0, 0), tint=hub)


# ================================================================ the right side: the sunny one


def tricycle():
    """Parked at a run."""
    G, blue = "white_gloss", "#4f9fcb"
    with M.at((3.27, 0.002, 1.94), (0, -84, 0), 1.25):
        with M.at((0, 0.125, 0.185), (0, 18, 0)):  # the front wheel, turned in
            with M.at((0, 0, 0), (0, 90, 0)):
                wheel(0.125, 0.026, "#f2c12e", 8)
            for s in (-1, 1):
                M.tube([(s * 0.026, 0.0, 0.0), (s * 0.026, 0.150, -0.020), (0, 0.172, -0.026)], 0.0085, G, seg=6, tint=blue, smooth_path=2)
                M.tube([(s * 0.020, 0, 0), (s * 0.050, s * 0.045, 0.020 * s), (s * 0.095, s * 0.045, 0.020 * s)], 0.0060, "iron", seg=5)
                M.box((0.052, 0.014, 0.034), (s * 0.075, s * 0.045, 0.020 * s), G, tint="#3a3a40", bevel=0.003)
            M.tube([(0, 0.165, -0.026), (0, 0.255, -0.040)], 0.0095, G, seg=7, tint=blue)
            M.tube([(-0.135, 0.285, -0.095), (-0.070, 0.275, -0.050), (0, 0.255, -0.040), (0.070, 0.275, -0.050), (0.135, 0.285, -0.095)], 0.0080, "tin", seg=6, tint="#d5dad8", smooth_path=2)
            for s in (-1, 1):
                M.tube([(s * 0.100, 0.281, -0.072), (s * 0.142, 0.286, -0.101)], 0.0135, G, seg=7, tint="#f5ead2")
                for i in range(6):  # streamers
                    a = rng.uniform(-0.5, 0.5)
                    M.tube([(s * 0.142, 0.286, -0.101), (s * (0.175 + 0.01 * i), 0.262 + 0.04 * a, -0.125 + 0.05 * a), (s * (0.190 + 0.008 * i), 0.190 + 0.05 * a, -0.140 + 0.09 * a)], 0.0042, "petal", seg=3, tint=("#ee8fa4", "#f2c12e", "#f5ead2")[i % 3], caps=False, smooth_path=2)
            M.lathe([(0.020, 0), (0.019, 0.010), (0, 0.016)], (0.045, 0.282, -0.048), "brass", seg=10)
        M.tube([(0, 0.285, 0.155), (0, 0.205, 0.060), (0, 0.165, -0.080), (0, 0.095, -0.190)], 0.0125, G, seg=7, tint=blue, smooth_path=3)
        M.tube([(-0.150, 0.082, -0.190), (0.150, 0.082, -0.190)], 0.0080, "iron", seg=6)
        for s in (-1, 1):
            with M.at((s * 0.142, 0.082, -0.190), (0, 90, 0)):
                wheel(0.082, 0.024, "#f2c12e", 6)
        M.box((0.190, 0.012, 0.105), (0, 0.115, -0.195), W, tint="#e9d2a6", bevel=0.003, grain="x")  # where a friend can stand
        M.tube([(0, 0.170, -0.060), (0, 0.225, -0.078)], 0.0080, "iron", seg=5)
        M.lathe([(0, 0), (0.052, 0.002), (0.066, 0.016), (0.060, 0.030), (0.030, 0.034), (0, 0.032)], (0, 0.222, -0.085), G, seg=12, tint="#a8643c")


def bench():
    """Under the window. Somebody sat here until a moment ago."""
    paint = "#8fb9bd"
    with M.at((2.80, 0, -0.82)):
        for s in (-1, 1):
            with M.at((0, 0, s * 0.50 - 0.0225)):
                sawn([(0.05, -0.08), (0.15, -0.08)] + arc(0.25, 0.10, 0.09, 180, 0, 6, 0.13) + [(0.35, -0.08), (0.45, -0.08), (0.42, 0.44), (0.08, 0.44)], 0.045, W, back=True, tint=paint)
        for i in range(3):
            bar(0.06 + i * 0.132, 0.185 + i * 0.132, 0.44, 0.474, -0.68, 0.68, W, bevel=0.006, skip="", tint=dim(paint, rng.uniform(0.9, 1.05)), grain="z")
        for x in (0.10, 0.37):
            bar(x, x + 0.03, 0.385, 0.44, -0.50, 0.50, W, bevel=0.003, skip="t", tint=dim(paint, 0.9), grain="z")
        pegs.straw_hat(M, (0.245, 0.461, 0.36), r=0.110, rot=(4, 0, -3), band="#ee8fa4")
        with M.at((0.27, 0.476, -0.16), (0, 30, 0)):  # an enamel mug with one daisy's worth of tea
            M.lathe([(0, 0), (0.036, 0), (0.040, 0.004), (0.042, 0.076), (0.045, 0.080), (0.041, 0.080), (0.037, 0.066), (0, 0.064)], (0, 0, 0), "white_gloss", seg=12, tint=["#3f8fbf"] * 4 + ["#1f2b3a", "#f4efe4", "#a8703a", "#a8703a"])
            M.tube([(0.040, 0.064, 0), (0.066, 0.060, 0), (0.068, 0.030, 0), (0.041, 0.018, 0)], 0.0045, "white_gloss", seg=5, tint="#3f8fbf", smooth_path=2)


def washing():
    """Sea bathing makes a lot of it: a bathing suit of the old kind, a towel,
    socks that are not quite a pair, and a petal that somebody uses as a sheet."""

    def cloth(rows, t, x=0.0, z=0.0, blow=0.0):
        """Rows from the top down: (y, [(left, right), ...], colour). Between two
        rows with as many pieces there is cloth."""
        V, F, T = [], [], []
        bow = lambda u, y: z + blow * y * y + 0.012 * math.sin(u * 17 + y * 7)
        for (ya, A, c), (yb, B, _) in zip(rows, rows[1:]):
            for (a0, a1), (b0, b1) in zip(A, B):
                n, k = max(1, round((a1 - a0) / 0.09)), len(V)
                for i in range(n + 1):
                    for y, p, q in ((ya, a0, a1), (yb, b0, b1)):
                        u = p + (q - p) * i / n
                        V += [(x + u, y, bow(u, y) + t / 2), (x + u, y, bow(u, y) - t / 2)]
                        T += [c, c]
                for i in range(n):
                    a, b = k + 4 * i, k + 4 * i + 4
                    F += [(a, a + 2, b + 2, b), (a + 1, b + 1, b + 3, a + 3)]
                F += [(k, k + 1, k + 3, k + 2), (k + 4 * n, k + 4 * n + 2, k + 4 * n + 3, k + 4 * n + 1)]
        M.mesh(V, F, "cloth", tint=T, jitter=False)

    with wall("right", RED):
        a, b = Vector((-1.90, 2.22, 0.20)), Vector((-0.10, 2.26, 0.20))
        at = lambda t: a.lerp(b, t) - Vector((0, 0.085 * 4 * t * (1 - t), 0))
        M.tube([at(i / 10) for i in range(11)], 0.0050, "cloth", seg=4, tint="#e6d7b4", caps=False)
        for p in (a, b):
            M.tube([p - Vector((0, 0, 0.20)), p, p + Vector((0, 0.024, 0.004))], 0.006, "iron", seg=5)

        def peg(p):
            for s in (-1, 1):
                bar(p.x - 0.008, p.x + 0.008, p.y - 0.034, p.y + 0.024, p.z + s * 0.009 - 0.005, p.z + s * 0.009 + 0.005, "raw_timber", bevel=0.002, skip="")

        # the bathing suit, from its straps to its knees
        navy, cream = "#2f5d86", "#f7eed8"
        c = at(0.17)
        hang = lambda rows, t: cloth([(c.y - y, A, k) for y, A, k in rows], t, c.x, c.z)
        hang([(0.0, ((-0.090, -0.050), (0.050, 0.090)), navy), (0.078, ((-0.100, -0.040), (0.040, 0.100)), navy)], 0.012)
        hang([(0.075 + 0.055 * i, ((-w, w),), (navy, cream)[i % 2]) for i, w in enumerate((0.118, 0.118, 0.112, 0.106, 0.108, 0.116, 0.126))], 0.014)
        hang([(0.405, ((-0.126, -0.004), (0.004, 0.126)), navy), (0.450, ((-0.130, -0.016), (0.016, 0.130)), cream), (0.495, ((-0.134, -0.026), (0.026, 0.134)), navy), (0.535, ((-0.137, -0.034), (0.034, 0.137)), navy)], 0.014)
        for s in (-1, 1):
            peg(c + Vector((0.07 * s, 0.004, 0)))
        # the towel, over the line and down on both sides
        c, w = at(0.46), 0.20
        band = lambda i: "#f7eed8" if i in (1, 2, 8) else "#f0a24a" if i in (0, 9) else "#f7c98a"
        cloth([(c.y + 0.006 - 0.052 * i, ((-w, w),), band(i)) for i in range(11)], 0.010, c.x, c.z + 0.012, 0.0)
        cloth([(c.y + 0.006 - 0.052 * i, ((-w, w),), dim(band(i), 0.9)) for i in range(8)], 0.010, c.x, c.z - 0.014, 0.0)
        # socks
        for t, stripe in ((0.612, "#3f8fbf"), (0.698, "#e9877a")):
            q = at(t)
            with M.at(tuple(q + Vector((0, 0.002, -0.013))), (4, 5, rng.uniform(-5, 5))):
                foot = [(-0.038, 0.0), (0.038, 0.0), (0.036, -0.17), (0.050, -0.215), (0.105, -0.245), (0.112, -0.285), (0.085, -0.305), (0.0, -0.290), (-0.036, -0.245), (-0.040, -0.17)]
                sawn(foot, 0.022, "cloth", soft=0.009, back=True, tint="#f3ead6")
                for y in (-0.020, -0.060, -0.100, -0.140):
                    bar(-0.0405, 0.0400, y - 0.009, y + 0.009, -0.0020, 0.0240, "cloth", bevel=0, skip="tb", tint=stripe)
            peg(q)
        # the petal
        c = at(0.856)
        o = plants.petal(0.50, 0.34, 0.05, 0.10, "#fbdfe2", "#ee93a9", seg=6, tip=0.55, notch=0.10, ruffle=0.02, rng=rng)
        with M.at(tuple(c + Vector((0, 0.012, 0.004)))):
            M.grow(Plant().put(o, how=framed((0.02, -1, 0.05), (0, 0.05, 1))))
        for s in (-1, 1):
            peg(c + Vector((0.035 * s, 0.006, 0)))


def fern_leaf(L, n=9):
    """One frond of the small kind that lives in walls: along +x, face up."""
    o = Plant()
    mid = lambda t: np.array([L * (t - 0.18 * t**3), L * (0.34 * t - 0.62 * t * t), 0.0])
    o.put(plants.tube([mid(i / 7) for i in range(8)], [0.0085 * (1 - 0.7 * i / 7) for i in range(8)], 3, "#3a2a1c", "#6f8a34"))
    for i in range(n):
        t = 0.12 + 0.86 * (i + 0.5) / n
        l = L * 0.185 * math.sin(math.pi * min(1, 0.16 + 0.84 * t) ** 0.85) ** 0.7 + 0.012
        for s in (-1, 1):
            d = np.array([0.35, -0.25 - 0.5 * t, s * 1.0])
            o.put(plants.petal(l, l * 0.62, 0.10, 0.15, "#4f8a2f", "#9cc455", 2, 0.5, 0.0, mat="leaf"), mid(t + 0.018 * s), framed(d, (0.25, 1, 0)))
    return o


def damp():
    """What has moved in where the sea runs out: a fern in the crack under the
    doorstep, hair-weed at the lip, moss on the little roof."""
    z = -HIGH_DOOR["x"]
    for at, az, k in (((OR + 0.03, 2.84, z - 0.60), 8, 0.92), ((OR + 0.02, 2.82, z - 0.58), 42, 1.0), ((OR + 0.02, 2.85, z - 0.63), 74, 0.80), ((OR + 0.02, 2.80, z - 0.62), -30, 0.72), ((OR + 0.02, 2.87, z - 0.60), 28, 0.58), ((OR + 0.02, 2.84, z + 0.60), -22, 0.74), ((OR + 0.02, 2.82, z + 0.62), 18, 0.66), ((OR + 0.02, 2.85, z + 0.60), -58, 0.55)):
        M.grow(Plant().put(fern_leaf(k), how=turn("y", math.radians(az)) @ turn("z", 0.28)), at=at)
    for i in range(26):  # long green hair that the water combs
        q = (i + 0.5) / 26
        zz = z - 0.50 + 1.0 * q
        if abs(zz - z) < 0.12 and i % 2:
            continue
        L = rng.uniform(0.12, 0.34) * (1.25 - 0.6 * abs(q - 0.5) * 2)
        o = plants.blade(L, 0.030, 2.6, 0.5, 0.0, "#4f7f26", "#9dbf45", 3, 0.0)
        M.grow(Plant().put(o, how=turn("y", rng.uniform(-0.5, 0.5))), at=(OR + 0.246, 2.905, zz))
    with wall("right", OR), M.at((HIGH_DOOR["x"], 2.95 + HIGH_DOOR["h"], 0)):
        w, tilt = HIGH_DOOR["w"] / 2, math.degrees(math.atan2(0.13, 0.33))
        for x, zz, r, h, k in ((-w - 0.02, 0.20, 0.125, 0.085, 8), (w + 0.02, 0.10, 0.105, 0.075, 0), (0.10, 0.22, 0.085, 0.060, 0), (-0.20, 0.07, 0.075, 0.050, 0)):
            moss((x, 0.286 - 0.394 * zz - 0.014, zz), r, h, turn=rng.uniform(0, 360), rot=(tilt, 0, 0), stalks=k)
    M.anchor("spill_lip", (OR + 0.255, 2.935, 0.80))  # where the water leaves the doorstep


# ================================================================ the porch


def clog(tint):
    """A wooden shoe, its toe toward z and its tip a little up."""
    # z, half its width, the sole, the top
    form = [(-0.057, 0.011, 0.006, 0.034), (-0.050, 0.019, 0.0, 0.041), (-0.026, 0.0230, 0.0, 0.041), (0.002, 0.0220, 0.003, 0.037), (0.012, 0.0240, 0.003, 0.043), (0.034, 0.0265, 0.0, 0.037), (0.054, 0.0210, 0.002, 0.027), (0.067, 0.0110, 0.009, 0.024), (0.073, 0.0030, 0.017, 0.023)]
    n, V = 8, []
    for z, w, lo, hi in form:
        for i in range(n):
            a = 2 * math.pi * (i + 0.5) / n
            c, s = math.cos(a), math.sin(a)
            V.append((w * math.copysign(abs(c) ** 0.8, c), (lo + hi) / 2 + (hi - lo) / 2 * math.copysign(abs(s) ** 0.6, s), z))
    F = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(len(form) - 1) for i in range(n)]
    solid(V, F + [tuple(range(n)), tuple(range(len(V) - n, len(V)))], "white_gloss", tint=tint, smooth=True, jitter=False)
    # where the foot goes in, and the bare wood round it
    hole = lambda k, up: [(0.0190 * k * math.cos(a), 0.0395 - 0.045 * max(0.0, -0.022 + 0.024 * k * math.sin(a) + 0.026) + up, -0.022 + 0.024 * k * math.sin(a)) for a in [2 * math.pi * i / 10 for i in range(10)]]
    for k, up, t in ((1.0, 0.0016, "#ecd5a8"), (0.78, 0.0024, "#33231a")):
        M.mesh(hole(k, up), [tuple(range(10))[::-1]], "white_gloss", tint=t, jitter=False)


def violet():
    """One of them is all a jam jar can hold. Life size, from the mouth of the
    jar: a flower that hangs its head, a bud and two leaves."""
    o = Plant()
    hue, deep, pale = "#7a5cc4", "#4b348f", "#efe6fb"
    P = [(0.0, -0.10, 0.0), (0.02, 0.18, 0.0), (0.03, 0.46, 0.02), (0.015, 0.62, 0.055), (0.0, 0.645, 0.120), (0.0, 0.605, 0.155)]
    o.put(plants.tube([tuple(p) for p in spline(P, 3)], 0.0125, 5, "#6f9a49", "#8a6a8f"))
    f = Plant()
    for a, L, w, tone, tip in ((24, 0.170, 0.135, hue, 0.5), (-24, 0.170, 0.135, hue, 0.5), (100, 0.165, 0.120, hue, 0.5), (-100, 0.165, 0.120, hue, 0.5), (180, 0.190, 0.190, deep, 0.45)):
        t = math.radians(a)
        d = (math.sin(t), math.cos(t), 0.10 if abs(a) > 90 else -0.12)
        f.put(plants.petal(L, w, 0.10, 0.10, pale if abs(a) > 90 else tone, tone, seg=5, tip=tip, notch=0.05, ruffle=0.02, rng=rng), (0.02 * d[0], 0.02 * d[1], 0.0), framed(d, (0, 0, 1)))
    for i in range(5):  # the dark lines that show the way in
        t = math.radians(180 + (i - 2) * 13)
        d = np.array([math.sin(t), math.cos(t), 0.10])
        f.put(plants.tube([d * 0.035 + [0, 0, 0.014], d * 0.085 + [0, 0, 0.018], d * 0.125 + [0, 0, 0.012]], [0.0035, 0.003, 0.001], 3, "#2a1650"))
    f.put(plants.dome(0.020, 0.030, "#f2a92e", "#f6d27a", 2, 6), (0, 0.004, 0.006), turn("x", math.pi / 2))
    f.put(plants.tube([(0, 0, 0), (0, 0.012, -0.06), (0, 0.045, -0.105)], [0.022, 0.018, 0.010], 5, deep, "#b9a6dc"))
    o.put(f, (0.0, 0.590, 0.200), looking(-12, -8, 4))
    for x, y, az, L in ((-0.10, 0.20, -60, 0.26), (0.13, 0.24, 48, 0.24)):
        o.put(plants.tube([(0, -0.08, 0), (x * 0.5, y * 0.6, 0.02), (x, y, 0.05)], 0.009, 4, "#6f9a49", "#7fae45"))
        for s in (-1, 1):  # a heart is two halves and a fold
            q = plants.petal(L, L * 0.62, 0.05, 0.22, "#3f7433", "#77a84a", seg=5, tip=0.75, notch=0.0, mat="leaf")
            o.put(q, (x, y, 0.05), looking(az, 0, 0) @ turn("x", 0.42) @ turn("y", -math.pi / 2 + s * 0.42) @ turn("x", s * 0.10))
    return o


def porch():
    """A platform and one step before the front door. It is cut off with the
    ground, so it stands on two knees out of the foundation. All of it is the
    part "porch", with its pivot in the hinge of the left leaf (leaves.py): when
    the front opens it turns away with it."""
    O, G = "old_timber", "white_gloss"
    x0, x1, z0, z1, top = -1.52, -0.08, 2.252, 2.80, 0.40
    with M.part("porch", origin=(-RED, 0.22, 2.30), moves=True):
        for x in (x0 + 0.13, x1 - 0.13):  # the knees, sawn from oak and curved like a ship's
            side = [(2.252, 0.355), (2.80, 0.355), (2.80, 0.160), (3.07, 0.160), (3.07, 0.105), (3.055, 0.085), (2.86, 0.070)] + arc(2.90, -0.42, 0.50, 104, 158, 7, 0.49) + [(2.36, -0.29), (2.33, -0.31), (2.252, -0.31)]
            with M.at((x + 0.05, 0, 0), (0, -90, 0)):
                sawn(side, 0.10, O, soft=0.007, back=True, tint=rng.uniform(0.92, 1.04), grain="x")
            for y in (0.24, -0.20):  # bolted through
                for sx in (-1, 1):
                    M.cyl(0.013, 0.012, (x + sx * 0.056, y, 2.33), "iron", seg=6, rot=(0, 0, 90))
        n = 5
        worn = lambda p: 0.72 + 0.62 * math.exp(-(((p.x + 0.80) / 0.40) ** 2)) + 0.10 * n1(p.x * 3, p.z * 3)
        for i in range(n):  # deck: swept, worn pale where one walks
            w = (z1 + 0.03 - z0) / n
            z = z0 + (i + 0.5) * w
            mould(plank(w - 0.006, 0.040, 0.004), (x0 - rng.uniform(0, 0.012), top - 0.040, z), (x1 + rng.uniform(0, 0.012), top - 0.040, z), (0, 1, 0), O, tint=mixc("#fff6e4", "#d2c3aa", rng.random()), shade=worn, step=0.24, caps="ab")
        for z in (z0 + 0.06, z1 - 0.07):
            bar(x0 + 0.03, x1 - 0.03, 0.285, 0.36, z - 0.035, z + 0.035, O, bevel=0.004, skip="t", tint=0.86, grain="x")
        # the step: one block of granite, hollowed by feet
        s0, s1 = x0 + 0.10, x1 - 0.10
        rows = []
        for zz, yy in ((2.80, 0.232), (2.90, 0.230), (3.035, 0.226), (3.066, 0.212), (3.075, 0.190), (3.072, 0.16), (2.80, 0.16)):
            rows.append([(s0 + (s1 - s0) * i / 8, yy - (0.008 * math.exp(-((i / 8 - 0.5) / 0.22) ** 2) if yy > 0.2 else 0) + 0.003 * n1(i * 1.3, zz * 9), zz) for i in range(9)])
        grid_mesh(rows, "stone", up=(0, 1, 0.3), tint=[mixc("#b4b7ba", "#e6e4e0", math.exp(-((i / 8 - 0.5) / 0.25) ** 2)) for _ in rows for i in range(9)])
        for x, o in ((s0, -1), (s1, 1)):
            face([(x, 0.232, 2.80), (x, 0.226, 3.035), (x, 0.190, 3.075), (x, 0.16, 3.072), (x, 0.16, 2.80)], "stone", (o, 0, 0), tint="#b4b7ba")
        moss((s1 - 0.09, 0.226, 2.91), 0.085, 0.060, turn=20, stalks=6)
        moss((s0 + 0.06, 0.222, 2.95), 0.060, 0.045, turn=90)
        moss((x0 + 0.02, 0.335, z1 + 0.03), 0.050, 0.060, turn=0)
        # a mat with a border, up against the sill of the door (that reaches out to z = 2.473)
        for size, y, t in (((0.56, 0.010, 0.24), 0.005, "#4d8fb0"), ((0.50, 0.011, 0.18), 0.006, "#d9bf8e"), ((0.44, 0.0112, 0.018), 0.0062, "#4d8fb0")):
            M.box(size, (-0.80, top + y, 2.606), "cloth", tint=t, bevel=0.003, skip="b", rot=(0, 1.5, 0))
        # clogs: father's, and the smallest one's
        for x, z, a, k, c in ((-1.212, 2.545, 10, 1.20, "#f2c12e"), (-1.140, 2.565, -16, 1.20, "#f2c12e"), (-0.462, 2.540, 164, 0.78, "#5fa9cc"), (-0.408, 2.580, 203, 0.78, "#5fa9cc")):
            with M.at((x, top, z), (0, a, 0), k):
                clog(c)
        # the cat's saucer, licked clean on one side
        M.lathe([(0, 0.004), (0.026, 0.004), (0.030, 0), (0.034, 0.004), (0.062, 0.017), (0.064, 0.020), (0.060, 0.020), (0.040, 0.010), (0, 0.009)], (-1.190, top, 2.738), G, seg=16, tint=["#6fb3d2"] * 4 + ["#3f8fbf", "#3f8fbf", "#f6efdc", "#fffaf0", "#fffaf0"])
        # the violet in its jar
        with M.at((-1.345, top, 2.640)):
            M.lathe([(0, 0), (0.058, 0), (0.064, 0.008), (0.064, 0.112), (0.052, 0.128), (0.052, 0.138), (0.056, 0.140), (0.056, 0.150)], (0, 0, 0), "glass", seg=14)
            M.lathe([(0, 0.006), (0.056, 0.006), (0.058, 0.014), (0.058, 0.084), (0, 0.086)], (0, 0, 0), "glass", seg=12)
            M.lathe([(0.0665, 0.030), (0.0668, 0.075)], (0, 0, 0), G, seg=10, rot=(0, 30, 0), tint="#f6efdc", arc=150)
            M.tube([(0.060 * math.cos(t), 0.128, 0.060 * math.sin(t)) for t in [2 * math.pi * i / 12 for i in range(13)]], 0.0050, "cloth", seg=4, tint="#ee8fa4", caps=False)
            M.grow(violet(), at=(0, 0.100, 0))
        # he caught one. A pail for it was all there was
        with M.at((-0.293, top, 2.660), (0, -16, 0)):
            M.lathe([(0, 0), (0.062, 0), (0.066, 0.006), (0.083, 0.140), (0.088, 0.144), (0.088, 0.152), (0.080, 0.152), (0.076, 0.110), (0, 0.108)], (0, 0, 0), "tin", seg=14, tint=["#b7bebb"] * 7 + ["#4d7f86", "#4d7f86"])
            M.tube([(-0.084, 0.142, 0), (-0.060, 0.070, 0.085), (0, 0.045, 0.100), (0.060, 0.070, 0.085), (0.084, 0.142, 0)], 0.0045, "iron", seg=4, smooth_path=2)
            with M.at((0.0, 0.09, 0), (0, 0, -11)):
                light, dark = "#a3ad6c", "#405a3e"  # a perch has bars
                with M.at((0, 0, 0), (0, 0, 0), (1, 1, 0.62)):
                    M.lathe([(0.050, 0.0), (0.050, 0.046), (0.048, 0.054), (0.046, 0.078), (0.044, 0.086), (0.039, 0.116), (0.037, 0.124), (0.031, 0.148), (0.029, 0.156), (0.021, 0.190), (0.016, 0.218), (0.016, 0.250)], (0, 0, 0), G, seg=9,
                            tint=[light, light, dark, dark, light, light, dark, dark, light, light, dark, light])
                for s in (-1, 1):
                    sawn([(0.000, 0.235), (0.028, 0.235), (0.085, 0.335), (0.080, 0.362), (0.016, 0.300), (-0.046, 0.372), (-0.056, 0.345)][:: s], 0.0035, "petal", at=(0, 0, 0 if s > 0 else -0.0035), soft=0.001, back=True, tint="#e4653a")
                sawn([(0.030, 0.110), (0.070, 0.140), (0.060, 0.168), (0.022, 0.180)], 0.004, "petal", at=(0, 0, -0.002), soft=0.001, back=True, tint="#e4653a")
                sawn([(-0.046, 0.050), (-0.084, 0.072), (-0.078, 0.088), (-0.080, 0.104), (-0.066, 0.118), (-0.064, 0.134), (-0.034, 0.140)], 0.004, "petal", at=(0, 0, -0.002), soft=0.001, back=True, tint="#7f8a5c")
        # the rod it was caught with, and the net for butterflies. They are
        # always let go again
        a, b = Vector((-0.120, top, 2.765)), Vector((-0.055, 2.42, 2.391))
        M.tube([a.lerp(b, i / 5) + Vector((0, 0, 0.018 * math.sin(math.pi * i / 5))) for i in range(6)], [0.0135, 0.012, 0.010, 0.0085, 0.0065, 0.004], G, seg=6, tint="#dcc384")
        for i in range(1, 6):
            p = a.lerp(b, i / 5.6) + Vector((0, 0, 0.018 * math.sin(math.pi * i / 5.6)))
            M.lathe([(0.0145 - 0.0017 * i, -0.005), (0.0160 - 0.0017 * i, 0), (0.0145 - 0.0017 * i, 0.005)], tuple(p), G, seg=6, tint="#8a5a34")
        line = [b, b + Vector((0.02, -0.55, 0.05)), a + Vector((0.055, 0.62, 0.04)), a + Vector((0.012, 0.36, 0.014))]
        M.tube(line, 0.0026, "cloth", seg=3, tint="#f3ead6", caps=False, smooth_path=3)
        M.lathe([(0, -0.030), (0.013, -0.014), (0.0165, 0.0), (0.0165, 0.001), (0.011, 0.018), (0.003, 0.036), (0, 0.040)], tuple(line[2] + Vector((-0.004, 0.02, 0))), G, seg=8, tint=["#f5ead2", "#f5ead2", "#f5ead2", "#e8745a", "#e8745a", "#e8745a", "#f2c12e"])
        a, b = Vector((-0.215, top, 2.765)), Vector((-0.178, 1.34, 2.492))
        M.tube([a, b], 0.0105, G, seg=6, tint="#e3c697")
        up, side = (b - a).normalized(), Vector((1, 0, 0))
        c = b + up * 0.128
        ring = [c + side * 0.128 * math.cos(t) + up * 0.128 * math.sin(t) for t in [2 * math.pi * i / 16 for i in range(17)]]
        M.tube(ring, 0.0060, "iron", seg=5, caps=False)
        V, T, seg, rows_ = [], [], 12, 5
        for j in range(rows_ + 1):
            k = j / rows_
            for i in range(seg):
                t = 2 * math.pi * i / seg
                r = 0.126 * (1 - k**1.7) + 0.006
                hang = c + Vector((0.015 * k, -0.34 * k * k, 0.12 * math.sin(k * 2.2)))
                V.append(hang + side * r * math.cos(t) * (1 + 0.10 * k * math.sin(3 * t)) + (up * (1 - k) + Vector((0, 0.35, -1)).normalized() * k) * r * math.sin(t))
                T.append(dim("#f6efdc", 1.0 - 0.08 * (i % 2)))
        M.mesh(V, [(j * seg + i, j * seg + (i + 1) % seg, (j + 1) * seg + (i + 1) % seg, (j + 1) * seg + i) for j in range(rows_) for i in range(seg)], "petal", tint=T, smooth=True, jitter=False)


# ================================================================ light from the open rooms


def spills():
    """What each open room throws on its frame and the porch, and what the
    front leaves and the grass give back of it: very little, but without it the
    side in the shade has no colour."""
    for x0, x1, y0, y1, c in ((-2.55, 2.55, 0.50, 2.70, "#ffc07a"), (-2.85, 3.95, 3.00, 6.60, "#ffbf86"), (-1.5, 1.5, 6.95, 8.55, "#ffc27c")):
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
        M.light("lamp", (x, y, 2.05), watts=25, color=c, kind="AREA", size=(x1 - x0, y1 - y0), look=(x, y, 9))
    for at, size, look, watts in (((0.6, 4.4, 7.5), (8, 8), (0.6, 4.4, 0), 130), ((-8.5, 3.6, 0.6), (6, 6), (0, 3.6, 0), 75), ((9.6, 3.6, 0.6), (6, 6), (0, 3.6, 0), 75)):
        M.light("lamp", at, watts=watts, color="#ffcb96", kind="AREA", size=size, look=look)


# ================================================================ put it together

SECTIONS = [foundation, workshop_walls, surf_walls, attic_walls, windows, high_door, surfboard, tide_staff, roof_section, laid_tiles, roof_life, gutter, downpipe, chimney, sweeps_way, vane, sweet_pea, blower, flat_roof, terrace, peak, bunting, papers, frame, pencil_marks, jetty, lantern, shed, tap, birdhouse, wheelbarrow, tricycle, bench, washing, damp, porch, spills]
only = [s for s in os.environ.get("SHELL_ONLY", "").split(",") if s]
for section in SECTIONS:
    if not only or section.__name__ in only:
        rng.seed(section.__name__)  # so that a change in one section leaves the others as they were
        section()


def one_pot():
    """Every gloss is the same enamel in another colour, every painted board the
    same board, and iron is dark tin: folded together they are drawn in one go."""
    into = {n: "white_gloss" for n in ("red_gloss", "yellow_gloss", "green_gloss", "black_gloss", "gloss_sea")}
    into.update({n: "white_wood" for n in ("falu_red", "ochre", "old_timber")}, iron="tin")
    k = {n: [a / b for a, b in zip(srgb(M.specs[n]["color"]), srgb(M.specs[to]["color"]))] for n, to in into.items()}
    for p in M.parts.values():
        for i, m in enumerate(p.mats):
            if m in into:
                p.tints[i] = [tuple(a * b for a, b in zip(t, k[m])) for t in p.tints[i]]
                p.mats[i] = into[m]
    M.used = {into.get(m, m) for m in M.used}


def no_slivers(least=3.3):
    """A rung, a wire, the lip of a board: on the light map they are narrower
    than one dot. Then no dot is theirs and they wear their neighbour's light,
    glowing where it should be dark. So when the kit has laid the map out, every
    such piece is stretched to three dots across, and all of it packed again.
    The back of the house, which no camera reaches, gets by with half."""
    for o in [o for o in M.objects if o["baked"]]:
        me = o.data
        light, n = me.uv_layers["Light"].uv, len(me.loops)
        uv, vert = np.empty(2 * n, np.float32), np.empty(n, np.int32)
        light.foreach_get("vector", uv)
        me.loops.foreach_get("vertex_index", vert)
        uv = uv.reshape(-1, 2).astype(np.float64)
        # corners with the same vertex in the same place on the map belong together
        node = np.unique(np.column_stack([vert, np.round(uv * 2**20)]).astype(np.int64), axis=0, return_inverse=True)[1].ravel()
        parent = list(range(node.max() + 1))

        def top(a):
            while parent[a] != a:
                parent[a] = a = parent[parent[a]]
            return a

        for f in me.polygons:
            a, *rest = node[f.loop_start : f.loop_start + f.loop_total]
            for b in rest:
                parent[top(b)] = top(a)
        piece = np.unique([top(i) for i in range(len(parent))], return_inverse=True)[1].ravel()[node]
        first = piece[[f.loop_start for f in me.polygons]]
        back = np.bincount(first, [o.location.y + f.center.y > 2.3 and f.normal.y > 0.5 for f in me.polygons]) / np.bincount(first)  # Blender's y is our -z
        size = np.where(back > 0.99, 0.5, 1.0)[piece]
        # each is stretched about its middle, along and across its longer way
        mean = lambda v: np.bincount(piece, v) / np.bincount(piece)
        mid = np.column_stack([mean(uv[:, 0]), mean(uv[:, 1])])[piece]
        x, y = (uv - mid).T
        a = (0.5 * np.arctan2(2 * mean(x * y), mean(x * x) - mean(y * y)))[piece]
        c, s = np.cos(a), np.sin(a)
        ways = []
        for q in (x * c + y * s, y * c - x * s):
            q = q * size
            lo, hi = np.full(piece.max() + 1, np.inf), np.full(piece.max() + 1, -np.inf)
            np.minimum.at(lo, piece, q)
            np.maximum.at(hi, piece, q)
            ways.append(q * np.maximum(1, least / np.maximum(1e-3, (hi - lo) * M.res))[piece])
        u, v = ways
        light.foreach_set("vector", (mid + np.column_stack([u * c - v * s, u * s + v * c])).astype(np.float32).ravel())
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="FRACTION", margin=1.6 / M.res, shape_method="AABB")
    bpy.ops.object.mode_set(mode="OBJECT")


def lay_out(_kits=M._light_uvs):
    if not _kits():
        return False
    no_slivers()
    return True


def travel_light(_export=M.export):
    """What is left to do when the light is baked. The sheet under the tiles has
    done its work, and the two paper lanterns are lit: what glows gets no light
    from anything else in a bake, and these should have the sun on them too."""
    M.specs["shell_paper"].update(emit="#ffa640", gain=2.7, wake=True)
    M.specs["shell_paper_1"].update(emit="#ff6a30", gain=2.7, wake=True)
    M.parts.pop("hidden", None)
    for o in [o for o in M.objects if o.name == "hidden"]:
        M.objects.remove(o)
        bpy.data.objects.remove(o)
    _export()


M._light_uvs, M.export = lay_out, travel_light
one_pot()
M.finish()
