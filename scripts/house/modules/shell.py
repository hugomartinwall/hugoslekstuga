"""
The shell: everything you see when you turn the house, the slim frame round
each room, and all the snow that has settled on it. The rooms own the inside.

    python scripts/house/modules/shell_tex.py        # its few pictures, once
    python scripts/house/modules/shell.py --preview /tmp/look.png --cam 0,5,20 --look 0,5,0
    SHELL_ONLY=roof_section,chimney python ...       # only those sections, for a quick look

Outside walls are worked on as if they faced us, see wall(). The four front
leaves (leaves.py) close just in front of the frame, so nothing on the frame
may stand out past z = 2.262 below y = 6.64.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
import mathutils.noise as mn
from mathutils.geometry import delaunay_2d_cdt
from shell_tex import SIGNS

M = Module("shell")
rng = M.rng


def tube(*a, _tube=M.tube, **kw):
    """The kit's tube comes out with its faces looking inward. The kit turns
    such things before the bake (outward.py), but not what is wider than a room,
    and the wire of bulbs is. So here each tube is right from the start."""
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

if "--preview" in sys.argv:  # Cycles shows the kit's ice as empty air: give the preview something to judge
    M.specs["ice"] = dict(c="gloss", color="#c4e4f0")

# (polished brass would mirror the night: lit like paint, the names can be read)
M.material("shell_plate", c="shell_signs", n="metal", color="#e2b04e", rough=0.7)
M.material("shell_sign", c="shell_signs", n="gloss", color="#ffffff", rough=0.8)
M.material("shell_log", c="shell_log", n="wood", color="#ffffff", rough=1.2)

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


def face(pts, mat, toward, tint=1.0, grain="y"):
    """One flat piece, turned to look `toward`."""
    P = [Vector(p) for p in pts]
    n = Vector((0, 0, 0))
    for i in range(1, len(P) - 1):
        n += (P[i] - P[0]).cross(P[i + 1] - P[0])
    k = list(range(len(P)))
    M.mesh(P, [k if n.dot(Vector(toward)) > 0 else k[::-1]], mat, tint=tint, grain=grain)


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
    M.lathe([(r, 0), (r * 0.8, r * 0.45), (0, r * 0.6)], (x, y, z), mat, seg=6, rot=(90, 0, 0), tint=0.85)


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


def ribbon(P, w, t, across, mat, tint=1.0, grain="y"):
    """A flat strip bent through points: a ski, a runner, a strap. w: its width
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


# ---------------------------------------------------------------- snow


WHOLE = {}  # part: {vertex: where it lies on the light map, in metres}


def snow(V, F, flat, tint=1.0):
    """A piece of snow. Where a light map is cut, something this soft shows the
    cut. So each piece says how it lies flat, and is laid out whole (whole_snow)."""
    first = len(M._part.verts)
    WHOLE.setdefault(M._part.name, {}).update({first + i: q for i, q in enumerate(flat)})
    M.mesh(V, F, "snow", smooth=True, tint=tint)


def unroll(V, seg):
    """A dome of rings lies flat from its top, as the world does from the pole."""
    flat, top = [(0.0, 0.0)] * len(V), Vector(V[-1])
    for i in range(seg):
        p, s = top, 0.0
        for j in range(len(V) // seg - 1, -1, -1):
            q = Vector(V[j * seg + i])
            s, p, d = s + (q - p).length, q, q - top
            k = s / max(1e-6, math.hypot(d.x, d.z))
            flat[j * seg + i] = (d.x * k, d.z * k)
    return flat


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
    if mat != "snow":
        return M.mesh(verts, faces, mat, tint=tint, smooth=True, **kw)
    flat, run = [], 0.0  # a strip: as long as it runs, as wide as it bends
    for j in range(len(rows)):
        r = verts[j * w : (j + 1) * w]
        run += sum((p - q).length for p, q in zip(r, verts[(j - 1) * w : j * w])) / w if j else 0
        s = [sum((q - p).length for p, q in zip(r[:i], r[1 : i + 1])) for i in range(w)]
        flat += [(run, x - s[-1] / 2) for x in s]
    snow(verts, faces, flat, tint)


def snow_line(a, b, out, w, h, lip=0.014, wall=True, droop=0.010, bump=1.0):
    """Snow that has settled on a ledge from a to b. out: away from the wall;
    w: how deep the ledge is. With wall=False both long sides are free and the
    line a-b is the middle. It swells and thins along the way, hangs a little
    over the edge and ends in round shoulders. Thin lines get few triangles."""
    a, b, o = Vector(a), Vector(b), Vector(out).normalized()
    run = b - a
    L = run.length
    d = run / L
    up = d.cross(o)
    if up.y < 0:
        up = -up
    seed = rng.random() * 50
    r = min(h * 1.3, L * 0.3)
    thin = h < 0.045
    stops = [0, r * 0.12, r * 0.5, r] if thin else [0, r * 0.06, r * 0.28, r]
    n = max(1, round((L - 2 * r) / (0.19 if thin else 0.12)))
    s = stops + [r + (L - 2 * r) * i / n for i in range(1, n)] + [L - x for x in stops[::-1]]
    full = w + lip
    rows = []
    for q in s:
        e = min(q, L - q) / r
        e = math.sqrt(max(0.0, 1 - (1 - min(1.0, e)) ** 2))
        k = h * (0.86 + bump * (0.30 * n1(q * 2.3, seed) + 0.16 * n1(q * 7.1, seed, 3))) * e
        f = full + lip * 0.9 * n1(q * 4.0, seed, 8) - (1 - e) * min(w * 0.25, r * 0.4)
        if wall:
            ro = min(f * 0.55, h * 1.15)
            if thin:
                sec = [(f - lip * 0.5, -droop), (f, k * 0.35), (f - ro * 0.5, k * 0.93), (0, k * 1.06)]
            else:
                sec = [(f - lip * 0.5, -droop), (f, k * 0.30), (f - ro * 0.25, k * 0.74), (f - ro * 0.8, k * 0.98), (0, k * 1.06)]
        else:
            f = f / 2 + lip / 2
            ro = min(f * 0.8, h * 1.15)
            half = [(f - lip * 0.5, -droop), (f, k * 0.35), (f - ro * 0.45, k * 0.86)]
            sec = half + [(0, k * 1.03)] + [(-x, y) for x, y in half[::-1]]
        rows.append([a + d * q + o * x + up * y for x, y in sec])
    grid_mesh(rows, "snow", up=up)


def snow_cap(at, rx, rz, h, power=2.6, rot=(0, 0, 0), seg=16, droop=0.012, rough=0.16, tint=1.0):
    """A pillow of snow on top of something: round at power 2, nearly square
    at 6."""
    seed = rng.random() * 50
    rings = [(0.96, -droop), (1.0, 0.18), (0.97, 0.45), (0.88, 0.74), (0.70, 0.93), (0.40, 1.02)]
    verts = []
    for k, y in rings:
        for i in range(seg):
            a = 2 * math.pi * i / seg
            c, s = math.cos(a), math.sin(a)
            q = (abs(c) ** power + abs(s) ** power) ** (-1 / power) * (1 + rough * 0.35 * n1(c * 1.4, s * 1.4, seed))
            x, z = c * q * k * rx, s * q * k * rz
            verts.append((x, y if y < 0 else h * y * (1 + rough * 1.4 * n1(x / rx * 1.3, z / rz * 1.3, seed + 4)), z))
    verts.append((0, h * (1.03 + rough * n1(0, 0, seed + 4)), 0))
    faces = []
    for j in range(len(rings)):
        for i in range(seg):
            k = (i + 1) % seg
            if j == len(rings) - 1:
                faces.append((j * seg + i, len(verts) - 1, j * seg + k))
            else:
                faces.append((j * seg + i, (j + 1) * seg + i, (j + 1) * seg + k, j * seg + k))
    with M.at(at, rot):
        snow(verts, faces, unroll(verts, seg), tint)


def clod(at, size, rot=(0, 0, 0), hard=3.2, rough=0.22, n=3):
    """A lump of snow the size of a fist: a block gone soft, open below."""
    seed, V, F, known = rng.random() * 50, [], [], {}
    for ax in range(3):
        for sg in (-1, 1) if ax != 1 else (1,):
            for i in range(n):
                for j in range(n):
                    f = []
                    for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                        q = [0.0, 0.0, 0.0]
                        q[ax], q[(ax + 1) % 3], q[(ax + 2) % 3] = sg, round(2 * a / n - 1, 4), round(2 * b / n - 1, 4)
                        key = tuple(q)
                        if key not in known:
                            k = sum(abs(c) ** hard for c in q) ** (-1 / hard) * (1 + rough * n1(q[0] * 1.2, q[1] * 1.2 + seed, q[2] * 1.2))
                            known[key] = len(V)
                            V.append(tuple(c * k * w for c, w in zip(q, size)))
                        f.append(known[key])
                    F.append(f if sg > 0 else f[::-1])
    flat = []
    for x, y, z in V:
        k = math.acos(y / math.hypot(x, y, z)) * sum(size) / 3 / max(1e-6, math.hypot(x, z))
        flat.append((x * k, z * k))
    with M.at(at, rot):
        snow(V, F, flat)


def slab(at, size, rot=(0, 0, 0), seg=18, power=3.4):
    """A piece of a sheet of snow, broken off and gone soft at the rim: a flat
    pillow with real thickness, open below where it lies."""
    seed, (rx, h, rz) = rng.random() * 50, size
    rings = [(0.84, -1.0), (0.965, -0.70), (1.01, -0.18), (1.0, 0.34), (0.945, 0.74), (0.83, 0.97), (0.45, 1.06)]
    V = []
    for k, y in rings:
        for i in range(seg):
            a = 2 * math.pi * i / seg
            c, s = math.cos(a), math.sin(a)
            q = (abs(c) ** power + abs(s) ** power) ** (-1 / power) * (1 + 0.16 * n1(c * 1.3, s * 1.3, seed) + 0.03 * n1(c * 3, s * 3, seed + y))
            inset = (1 - k) * h / min(rx, rz) * 1.6 if k > 0.8 else 1 - k  # the rim is as round as the sheet is thick
            V.append((c * q * rx * (1 - inset), h * y * (1 + 0.22 * n1(c * k * 1.2, s * k * 1.2, seed + 7)), s * q * rz * (1 - inset)))
    V.append((0, h * 1.08, 0))
    F = [(j * seg + i, (j + 1) * seg + i, (j + 1) * seg + (i + 1) % seg, j * seg + (i + 1) % seg) for j in range(len(rings) - 1) for i in range(seg)]
    F += [((len(rings) - 1) * seg + i, len(V) - 1, (len(rings) - 1) * seg + (i + 1) % seg) for i in range(seg)]
    with M.at(at, rot):
        snow(V, F, unroll(V, seg))


def inside_poly(poly, x, y):
    c = False
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            c = not c
    return c


def resample(loop, step, wob=0.0, seed=0.0):
    """A closed outline walked in even steps, with a little of the weather's
    own mind in it."""
    P = [Vector(p) for p in loop] + [Vector(loop[0])]
    at = [0.0]
    for p, q in zip(P, P[1:]):
        at.append(at[-1] + (q - p).length)
    n = max(8, round(at[-1] / step))
    out, j = [], 0
    for i in range(n):
        s = at[-1] * i / n
        while at[j + 1] < s:
            j += 1
        out.append(P[j].lerp(P[j + 1], (s - at[j]) / max(1e-9, at[j + 1] - at[j])))
    if wob:
        out = [p + Vector((n1(p.x * 2.4, p.y * 2.4, seed), n1(p.x * 2.4, p.y * 2.4, seed + 9))) * wob for p in out]
    return out


def snow_on(outline, thick, radius=0.15, grid=0.10, base=0.0, holes=(), wob=0.02, place=None, up=(0, 1, 0)):
    """A blanket of snow of any outline. thick: its height, a number or
    f(p, q); radius: how round its edge is; holes: outlines it leaves bare.
    place(p, q, h) puts it on the plane it lies on."""
    T = thick if callable(thick) else (lambda p, q: thick)
    place = place or (lambda p, q, h: (p, h, q))
    lip = [(-0.20, -0.02), (0.06, 0.06), (0.13, 0.36), (-0.04, 0.70), (-0.42, 0.92), (-1.0, 1.0)]
    seed = rng.random() * 50
    V, faces, cons, rim_flat, loops = [], [], [], {}, []
    for li, loop in enumerate([outline, *holes]):
        L = resample(loop, min(grid * 0.85, radius * 0.72), wob, seed)
        area = sum(p.x * q.y - q.x * p.y for p, q in zip(L, L[1:] + L[:1]))
        turn = (1 if area > 0 else -1) * (1 if li == 0 else -1)  # always out of the snow
        n = len(L)
        N = []
        for i in range(n):
            t = L[(i + 1) % n] - L[i - 1]
            N.append(Vector((t.y, -t.x)).normalized() * turn)
        first = len(V)
        for r, (off, k) in enumerate(lip):
            R = [p + m * (off * radius) for p, m in zip(L, N)]
            for _ in range(max(0, r - 2) * 2):  # tight turns must not fold
                R = [(R[i - 1] + R[i] * 2 + R[(i + 1) % n]) / 4 for i in range(n)]
            for p in R:
                h = base - 0.012 if k < 0 else base + T(p.x, p.y) * k
                V.append((p.x, p.y, h))
        for r in range(len(lip) - 1):
            for i in range(n):
                j = (i + 1) % n
                faces.append((first + r * n + i, first + r * n + j, first + (r + 1) * n + j, first + (r + 1) * n + i))
        last = first + (len(lip) - 1) * n
        for i in range(n):  # the rim lies folded out round the top, closer where a bay has no room for it
            s, t = 0.0, L[(i + 1) % n] - L[i - 1]
            bend = max(0.01, -(N[(i + 1) % n] - N[i - 1]).dot(t) / t.length_squared)
            for r in range(len(lip) - 2, -1, -1):
                s += math.dist(V[first + r * n + i], V[first + (r + 1) * n + i])
                k = (1 - math.exp(-s * bend)) / bend
                rim_flat[first + r * n + i] = (V[last + i][0] + N[i].x * k, V[last + i][1] + N[i].y * k)
        cons.append([last + i for i in range(n)])
        loops.append([(V[last + i][0], V[last + i][1]) for i in range(n)])
    big = loops[0]
    x0, x1 = min(p[0] for p in big), max(p[0] for p in big)
    y0, y1 = min(p[1] for p in big), max(p[1] for p in big)
    rim = np.array([p for l in loops for p in l])
    idx = [i for c in cons for i in c]
    pts = [Vector((V[i][0], V[i][1])) for i in idx]
    j = 0
    y = y0
    while y < y1:
        x = x0 + (j % 2) * grid / 2
        while x < x1:
            p, q = x + rng.uniform(-0.15, 0.15) * grid, y + rng.uniform(-0.15, 0.15) * grid
            if inside_poly(big, p, q) and not any(inside_poly(l, p, q) for l in loops[1:]) and np.min(np.hypot(rim[:, 0] - p, rim[:, 1] - q)) > grid * 0.55:
                idx.append(len(V))
                V.append((p, q, base + T(p, q)))
                pts.append(Vector((p, q)))
            x += grid
        y += grid * 0.866
        j += 1
    edges, at = [], 0
    for c in cons:
        edges += [(at + i, at + (i + 1) % len(c)) for i in range(len(c))]
        at += len(c)
    v2, _, tris, orig, _, _ = delaunay_2d_cdt(pts, edges, [], 0, 1e-6, True)
    name = {}
    for i, o in enumerate(orig):
        if o:
            name[i] = idx[o[0]]
        else:
            name[i] = len(V)
            V.append((v2[i].x, v2[i].y, base + T(v2[i].x, v2[i].y)))
    for t in tris:
        cx, cy = sum(v2[i].x for i in t) / 3, sum(v2[i].y for i in t) / 3
        if inside_poly(big, cx, cy) and not any(inside_poly(l, cx, cy) for l in loops[1:]):
            faces.append(tuple(name[i] for i in t))
    P = [Vector(place(*p)) for p in V]
    u = Vector(up)
    s = sum((P[f[1]] - P[f[0]]).cross(P[f[2]] - P[f[0]]).dot(u) for f in faces if len(f) == 3)
    tri = [f if s > 0 else f[::-1] for f in faces if len(f) == 3]
    rimf = [f for f in faces if len(f) == 4]
    first_loop = len(loops[0]) * (len(lip) - 1)
    s = sum((P[f[1]] - P[f[0]]).cross(P[f[3]] - P[f[0]]).dot(u) for f in rimf[:first_loop])
    A = [f if s > 0 else f[::-1] for f in rimf[:first_loop]]
    B = rimf[first_loop:]
    if B:
        s = sum((P[f[1]] - P[f[0]]).cross(P[f[3]] - P[f[0]]).dot(u) for f in B)
        B = [f if s > 0 else f[::-1] for f in B]
    snow(P, tri + A + B, [rim_flat.get(i, v[:2]) for i, v in enumerate(V)])


def drift(path, height, reach, step=0.2, sink=0.10):
    """Snow blown up against a wall. path: [(point at the wall's foot, outward
    direction in degrees)]; between two entries both turn smoothly, which is
    how a drift goes round a corner. height, reach: numbers or f(metres). It
    dies away at both ends."""
    total = sum((Vector(q) - Vector(p)).length + abs(a1 - a0) * 0.004 for (p, a0), (q, a1) in zip(path, path[1:]))
    H = height if callable(height) else (lambda s: height)
    D = reach if callable(reach) else (lambda s: reach)
    seed = rng.random() * 50
    rows, walked, corners = [], 0.0, [0]
    for i in range(len(path) - 1):
        (p, a0), (q, a1) = path[i], path[i + 1]
        p, q = Vector(p), Vector(q)
        L = (q - p).length
        n = max(1, round(max(L, abs(math.radians(a1 - a0)) * 0.8) / step))
        for k in range(n + (i == len(path) - 2)):
            t = k / n
            c, a = p.lerp(q, t), math.radians(a0 + (a1 - a0) * t)
            o = Vector((math.cos(a), 0, math.sin(a)))
            s = walked + L * t + abs(a1 - a0) * t * 0.004
            e = ease(0, 0.55, min(s, total - s))
            h, r = H(s) * e, D(s) * (1 + 0.22 * n1(s * 0.9, seed)) * (0.35 + 0.65 * e)
            row = []
            for g in (0, 0.10, 0.22, 0.36, 0.52, 0.70, 0.86, 1.0):
                y = h * (1 - ease(-0.10, 0.92, g)) * 1.03 + 0.05 * n1(s * 1.7, g * 2.2, seed + 2) * math.sin(math.pi * g) + 0.018 * n1(s * 5, g * 6, seed)
                row.append(c + o * (r * g) + Vector((0, y - sink * g ** 1.5 - 0.06 * (1 - e), 0)))
            rows.append(row)
        walked += L + abs(a1 - a0) * 0.004
        if a1 != a0:
            corners.append(len(rows))
    for a, b in zip(corners, corners[1:] + [len(rows) - 1]):  # a piece for each wall: one of fifteen metres packs badly
        grid_mesh(rows[a : b + 1], "snow")


# ---------------------------------------------------------------- ice

TIPS = []  # where water can drip: (length, world point)


def icicle(at, length, r, lean=(0.0, 0.0)):
    """One icicle, ribbed and a little bent, hanging from `at`."""
    n = max(2, min(7, int(length / 0.075)))
    seg = 4 if length < 0.11 else 5 if length < 0.45 else 6
    seed = rng.random() * 50
    verts = []
    for i in range(n + 1):
        t = i / n
        rad = r * ((1 - t) ** 0.85 * (1 + 0.16 * math.sin(length * t * 55 + seed) + 0.25 * n1(t * 5, seed)) + 0.05)
        if i == 0:
            rad *= 1.5
        x = lean[0] * t * t * length + 0.6 * r * n1(t * 3, seed, 1) * t
        z = lean[1] * t * t * length + 0.6 * r * n1(t * 3, seed, 2) * t
        for j in range(seg):
            a = 2 * math.pi * j / seg
            verts.append((at[0] + x + math.cos(a) * rad, at[1] - length * t, at[2] + z + math.sin(a) * rad))
    faces = []
    for i in range(n):
        for j in range(seg):
            k = (j + 1) % seg
            faces.append((i * seg + j, i * seg + k, (i + 1) * seg + k, (i + 1) * seg + j))
    faces.append(tuple(n * seg + j for j in range(seg)))
    M.mesh(verts, faces, "ice", smooth=True)
    TIPS.append((length, M._m() @ Vector((at[0] + lean[0] * length, at[1] - length, at[2] + lean[1] * length))))


def ice_edge(a, b, count, lo, hi, r=0.016, power=2.2, lean=(0, 0), crust=0.014, bare=None):
    """A row of icicles along an edge: many short, a few long, in families,
    under a crust of ice. bare: (from, to) in 0..1 where none grow."""
    a, b = Vector(a), Vector(b)
    if crust:
        k = max(3, int((b - a).length / 0.14))
        M.tube([a.lerp(b, i / k) + Vector((0, 0.004 * n1(i * 1.7, 3), 0)) for i in range(k + 1)],
               [crust * (0.7 + 0.6 * rng.random()) for _ in range(k + 1)], "ice", seg=5)
    seed = rng.random() * 50
    for i in range(count):
        t = (i + rng.uniform(0.1, 0.9)) / count
        if bare and bare[0] < t < bare[1]:
            continue
        fam = 0.55 + 0.45 * n1(t * (b - a).length * 1.6, seed)
        L = lo + (hi - lo) * min(1.0, max(0.0, rng.random() ** power * (0.5 + fam)))
        icicle(a.lerp(b, t), L, r * (0.55 + 0.9 * L / hi), lean)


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
    for side, off, x0, x1 in (("left", 2.80, -2.40, 2.19), ("right", 2.80, -2.19, 2.40), ("back", 2.40, -2.80, 2.80)):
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
    face([(-2.8, -0.5, 2.15), (2.8, -0.5, 2.15), (2.8, 0.2, 2.15), (-2.8, 0.2, 2.15)], "stone", (0, 0, 1), tint="#3a322c")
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
            sawn(pts, 0.05, "stone", at=(0, 0, 2.15 + rng.uniform(-0.006, 0.004)), soft=0.007, tint=t, grain="x")
        for i in range(1, len(xs) - 1):  # chinking stones driven into the joints
            if rng.random() < 0.7:
                y = mid(xs[i]) + (-0.03 if course == 0 else 0.03)
                s = rng.uniform(0.028, 0.05)
                pts = [(s * math.cos(q) * rng.uniform(0.8, 1.15), 0.7 * s * math.sin(q) * rng.uniform(0.8, 1.15)) for q in [k * math.pi / 3 + 0.3 for k in range(6)]]
                sawn(pts, 0.05, "stone", at=(xs[i], y, 2.153), soft=0.006, tint=mixc("#a8a29b", "#8a8580", rng.random()), grain="x")

    # the wind has banked snow against the stones
    drift([((-2.79, 0, 2.05), 180), ((-2.79, 0, -2.39), 180), ((-2.79, 0, -2.39), 270), ((2.79, 0, -2.39), 270), ((2.79, 0, -2.39), 360), ((2.79, 0, 1.9), 360)],
          lambda s: (0.27 + 0.09 * n1(s * 0.55, 2)) * (1 - 0.72 * ease(12.4, 13.6, s)), lambda s: 0.75 + 0.2 * n1(s * 0.6, 7))


# ================================================================ cladding

# the openings, each in its own wall's coordinates
RED_LEFT = dict(x=0.80, y=1.58, w=0.92, h=1.08)
RED_RIGHT = dict(x=0.95, y=1.62, w=0.92, h=1.08)
RED_BACK = dict(x=-0.25, y=1.58, w=0.92, h=1.08)
BACK_DOOR = dict(x=-1.80, y=1.27, w=0.84, h=1.86)
SURF_LEFT = dict(x=0.15, y=4.66, w=1.14, h=1.46)
SURF_BACK = dict(x=2.42, y=4.66, w=0.66, h=1.30)
PORT_1 = dict(x=-0.70, y=4.75, r=0.31)
PORT_2 = dict(x=-2.75, y=4.55, r=0.25)
HIGH_DOOR = dict(x=-0.80, y=3.925, w=0.90, h=1.95)  # on the right wall: z .35 .. 1.25
BURST = dict(x=1.32, y=5.30, w=0.50, h=0.28)  # where the surfboard came through


def hole(o):
    if "r" in o:
        return (o["x"] - o["r"], o["x"] + o["r"], o["y"] - o["r"], o["y"] + o["r"])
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
                    face([(a - 0.0016, y + v, depth(v) + 0.0008) for v in (0.017, h)] + [(a + 0.0016, y + v, depth(v) + 0.0008) for v in (h, 0.017)], mat, (0, 0, 1), tint=0.14)


def workshop_walls():
    # splashed and faded near the ground, sheltered at the top
    def sh(p):
        k = ease(0.22, 0.85, p.y + 0.10 * n1(p.x * 2.2))
        g = 1 + 0.08 * n1(p.x * 1.3, p.y * 0.8)
        return ((0.66 + 0.34 * k) * g, (0.76 + 0.24 * k) * g, (0.80 + 0.20 * k) * g)

    foot = lambda p: 0.78 + 0.22 * ease(0.2, 0.7, p.y)
    for side, off, x0, x1, holes in (("left", RED - 0.022, ZB, ZF, [hole(RED_LEFT)]), ("right", RED - 0.022, -ZF, -ZB, [hole(RED_RIGHT)]),
                                     ("back", -ZB - 0.022, -RED, RED, [hole(RED_BACK), hole(BACK_DOOR)])):
        with wall(side, off):
            upright(x0, x1, 0.24, 2.75, "falu_red", holes=holes, shade=sh, step=0.42)
            # drip board over the stones, corner boards, a slim cornice under the storey above
            mould([(0, 0), (0.004, 0.050), (0.018, 0.056), (0.075, 0.030), (0.08, 0)], (x1 + 0.03, 0.195, 0), (x0 - 0.03, 0.195, 0), (0, 0, 1), W, caps="ab", tint="#e9e4da")
            for x in (x0 + 0.05, x1 - 0.05):
                mould(plank(0.145, 0.034), (x, 0.27, 0), (x, 2.68, 0), (0, 0, 1), W, caps="a", shade=foot)
            mould([(0, 0), (0, 0.030), (0.016, 0.036), (0.030, 0.052), (0.050, 0.060), (0.075, 0.060), (0.078, 0)], (x1 + 0.03, 2.672, 0), (x0 - 0.03, 2.672, 0), (0, 0, 1), W)
            snow_line((x0 + 0.02, 0.262, 0.028), (x1 - 0.02, 0.262, 0.028), (0, 0, 1), 0.028, 0.030, lip=0.006, bump=1.8)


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


def frieze(a, b, top=6.65, fine=True):
    """Carpenter's joy under the eaves: scallops on a string, each with a
    drilled eye, under a crown moulding. fine=False: the back's, sawn from the
    same board but never drilled."""
    y = 6.36
    mould([(0, 0), (0, 0.026), (0.095, 0.026), (0.110, 0.044), (0.130, 0.060), (top - y - 0.10, 0.060), (top - y - 0.10, 0)], (b, y + 0.10, 0), (a, y + 0.10, 0), (0, 0, 1), W, caps="ab")
    n = round((b - a) / 0.150)
    w = (b - a) / n
    for i in range(n):
        c, cy, t = a + (i + 0.5) * w, y + 0.058, rng.uniform(0.94, 1.0)
        edge = [(c + dx * w, y + dy) for dx, dy in ((0, 0.105), (-0.49, 0.105), (-0.49, 0.072), (-0.30, 0.008), (0, -0.010), (0.30, 0.008), (0.49, 0.072), (0.49, 0.105))]
        rim = edge[2:7]
        V, F = [(*p, 0.024) for p in rim] + [(*p, 0.004) for p in rim], [(j, 5 + j, 6 + j, 1 + j) for j in range(4)]  # the sawn edge
        if not fine:
            M.mesh(V, F, W, tint=t)
            face([(*p, 0.024) for p in edge], W, (0, 0, 1), tint=t)
            continue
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
    d = HIGH_DOOR

    def wet(p, dry=sh):
        """Where the water has run: the boards stay dark."""
        x, y = p.x - d["x"], p.y
        w = 0.50 + 0.12 * n1(p.x * 7, 1) + (3.05 - y) * 0.35
        k = ease(w, w - 0.20, abs(x)) * ease(3.42, 3.02, y + 0.16 * n1(p.x * 9, 2))
        k = max(k, ease(0.9, 0.4, abs(x)) * ease(3.03, 2.85, y))
        g = dry(p)
        return (g * (1 - 0.74 * k), g * (1 - 0.66 * k), g * (1 - 0.52 * k))

    white_wet = lambda p: wet(p, lambda q: 1.0)
    for side, off, x0, x1, holes in (("left", -OL - 0.022, ZB, ZF, [hole(SURF_LEFT)]), ("right", OR - 0.022, -ZF, -ZB, [hole(d), hole(BURST)]), ("back", -ZB - 0.022, -OR, -OL, [hole(SURF_BACK), hole(PORT_1), hole(PORT_2)])):
        with wall(side, off):
            # the same courses as on the front leaves, so they meet at the corner
            low = 3 if side == "right" else 0
            c = (6.48 - 3.03) / 24
            if low:  # finer pieces where the stain runs
                lapped(x0, x1, 3.03, 3.03 + low * c, low, "ochre", holes=holes, shade=wet, step=0.14)
            lapped(x0, x1, 3.03 + low * c, 6.48, 24 - low, "ochre", holes=holes, shade=sh, step=0.7)
            if side == "right":
                wave_band(x0, x1, white_wet)
            elif side == "left":
                wave_band(x0, x1)
            else:
                mould([(0, 0), (0, 0.032), (0.23, 0.032), (0.24, 0.05), (0.262, 0.05), (0.275, 0)], (x1, 2.78, 0), (x0, 2.78, 0), (0, 0, 1), W)
            snow_line((x0 + 0.03, 3.056, 0.020), (-1.62 if side == "right" else x1 - 0.03, 3.056, 0.020), (0, 0, 1), 0.034, 0.034, lip=0.006, bump=1.8)
            if side == "right":
                snow_line((-0.05, 3.056, 0.020), (x1 - 0.03, 3.056, 0.020), (0, 0, 1), 0.034, 0.032, lip=0.006, bump=1.8)
            for x in (x0 + 0.05, x1 - 0.05):  # fluted corner boards
                mould([(-0.075, 0), (-0.075, 0.036), (-0.046, 0.040), (-0.036, 0.028), (-0.016, 0.028), (-0.008, 0.040), (0.008, 0.040), (0.016, 0.028), (0.036, 0.028), (0.046, 0.040), (0.075, 0.036), (0.075, 0)],
                      (x, 3.07, 0), (x, 6.40, 0), (0, 0, 1), W)
            frieze(x0, x1, fine=side != "back")


def attic_walls():
    """Bought this autumn and nailed up last week: raw pine."""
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
            nails([(x + q, y) for q in (0.03, w - 0.03) for y in (6.78, 7.55, 8.35, 9.1) if y < min(yl, yr) - 0.05], 0.0015)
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
    """Two casements with glazing bars, and the snow that sits in them."""
    x0, x1, y0, y1 = hole(o)
    w = o["w"] / 2
    for sx in (0, 1):
        a = x0 + sx * w
        for p, q in ((a, a + 0.045), (a + w - 0.045, a + w)):
            bar(p, q, y0, y1, -0.046, -0.010, W, bevel=0.003)
        for p, q in ((y0, y0 + 0.055), (y1 - 0.045, y1)):
            bar(a + 0.045, a + w - 0.045, p, q, -0.046, -0.012, W, bevel=0.003, skip="klr")
        snow_line((a + 0.045, y0 + 0.055, -0.028), (a + w - 0.045, y0 + 0.055, -0.028), (0, 0, 1), 0.018, rng.uniform(0.018, 0.034), lip=0.004)
        for r in range(1, rows):
            y = y0 + 0.055 + (y1 - y0 - 0.10) * r / rows
            bar(a + 0.045, a + w - 0.045, y - 0.011, y + 0.011, -0.044, -0.016, W, bevel=0.003, skip="klr")
            if rng.random() < 0.8:
                p = a + 0.045 + rng.uniform(0, 0.05)
                snow_line((p, y + 0.011, -0.028), (a + w - 0.045 - rng.uniform(0, 0.08), y + 0.011, -0.028), (0, 0, 1), 0.013, rng.uniform(0.010, 0.022), lip=0.003)
    if glass:
        face([(x0, y0, -0.028), (x1, y0, -0.028), (x1, y1, -0.028), (x0, y1, -0.028)], "glass", (0, 0, 1))


def casing(o, crown=False, sill=0.115, deep=0.05):
    """The white boards round an opening, a cornice, a sill, and their snow."""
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
        snow_line((e0, top, 0.036), (e1, top, 0.036), (0, 0, 1), 0.060, 0.050)
        for a0, a1 in ((22, 158),):
            P = arc(cx, top + 0.045, R + 0.001, a0, a1, 8)
            rows = []
            for i, (x, y) in enumerate(P):
                e = math.sqrt(max(0.0, 1 - (2 * i / 8 - 1) ** 4))
                h = 0.055 * e * (0.85 + 0.3 * n1(i * 0.7, 3))
                rows.append([(x, y - 0.004, 0.044), (x, y + h * 0.35, 0.050), (x, y + h * 0.8, 0.043), (x, y + h, 0.026), (x, y + h * 0.75, 0.008), (x, y - 0.004, 0.004)])
            grid_mesh(rows, "snow", up=(0, 1, 0))
    else:
        snow_line((e0, top, 0.0), (e1, top, 0.0), (0, 0, 1), 0.096, 0.085)
    # sill and apron
    mould([(-0.006, 0), (-0.002, sill), (0.026, sill + 0.004), (0.034, sill - 0.006), (0.044, 0.0), (0.050, -0.01)], (e1, y0 - 0.044, 0), (e0, y0 - 0.044, 0), (0, 0, 1), W, caps="ab")
    mould([(0, 0), (0.006, 0.020), (0.030, 0.026), (0.062, 0.026), (0.062, 0)], (x1 + c - 0.02, y0 - 0.108, 0), (x0 - c + 0.02, y0 - 0.108, 0), (0, 0, 1), W, caps="ab")
    snow_line((e0 + 0.01, y0 - 0.006, -0.008), (e1 - 0.01, y0 - 0.006, -0.008), (0, 0, 1), sill + 0.004, deep)


def spill(o, watts, color="#ffb766", part=(0, 1)):
    """What a lit window throws on its sill, the snow and whatever is near."""
    x0, x1, y0, y1 = hole(o)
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


def star(x, y, z, r, tint="#ffa050"):
    """The paper star that hangs in every window up here in December."""
    V, F, T = [(0, 0, 0.028)], [], ["#ffe2b0"]
    n = 7
    for i in range(n):
        for k, q in ((0, r), (0.5, r * 0.40)):
            a = math.radians(90 + 360 * (i + k) / n)
            V.append((q * math.cos(a), q * math.sin(a), 0.0 if k == 0 else 0.006))
            T.append(mixc(tint, "#d2481c", 0.55) if k == 0 else tint)
    for i in range(2 * n):
        F.append((0, 1 + i, 1 + (i + 1) % (2 * n)))
    with M.at((x, y, z), (0, 0, 6)):
        M.mesh(V, F, "cloth", tint=T)
    M.tube([(x, y + r * 0.9, z), (x + 0.004, y + 0.36, z)], 0.0025, "iron", seg=4, caps=False)
    M.light("lamp", (x, y, -0.036), watts=1.6, color="#ffa14a", kind="AREA", size=(r * 1.5, r * 1.5), look=(x, y, -1))


def candle_arch(x, y, z, w):
    """Seven electric candles on a wooden arch, the other December window."""
    h = w * 0.42
    sawn([(x - w / 2, y), (x + w / 2, y), (x + w / 2, y + 0.022), (x + 0.02, y + h), (x - 0.02, y + h), (x - w / 2, y + 0.022)][:3] + [(x + w / 2 - 0.03, y + 0.026)] + [(x + 0.0, y + h - 0.02)] + [(x - w / 2 + 0.03, y + 0.026), (x - w / 2, y + 0.022)], 0.012, W, at=(0, 0, z - 0.006))
    for i in range(7):
        t = abs(i - 3) / 3
        cx, cy = x + (i - 3) / 3 * (w / 2 - 0.02), y + 0.022 + (h - 0.03) * (1 - t)
        M.box((0.034, 0.008, 0.024), (cx, cy + 0.004, z), W, bevel=0.002)
        M.cyl(0.0065, 0.058, (cx, cy + 0.037, z), "white_gloss", seg=6, caps=False)
        M.lathe([(0.005, 0), (0.008, 0.010), (0.004, 0.022), (0, 0.030)], (cx, cy + 0.066, z), "bulb", seg=6)


def cat(x, y, z, s=1.0, tint="#2b2726", look=20, flat=0.5):
    """A turned wooden cat that watches the snow."""
    with M.at((x, y, z), (0, 0, 0), (s, s, s * flat)):
        M.lathe([(0, 0), (0.075, 0.0), (0.088, 0.03), (0.080, 0.08), (0.060, 0.13), (0.042, 0.165), (0, 0.18)], (0, 0, 0), "white_gloss", seg=12, tint=tint)
        M.lathe([(0.018, 0.02), (0.030, 0.05), (0.030, 0.10), (0.018, 0.14)], (0, 0, 0.055), "white_gloss", seg=8, tint="#efe6d8")
        with M.at((0.0, 0.205, 0.012), (0, look, 0)):
            M.ball(0.052, (0, 0, 0), "white_gloss", seg=12, rings=8, tint=tint, squash=0.9)
            for sx in (-1, 1):
                M.lathe([(0.020, 0), (0.0, 0.040)], (sx * 0.029, 0.034, 0), "white_gloss", seg=5, tint=tint, rot=(0, 0, -sx * 14))
                M.ball(0.0085, (sx * 0.019, 0.006, 0.046), "yellow_gloss", seg=6, rings=4)
            M.ball(0.016, (0, -0.016, 0.044), "white_gloss", seg=8, rings=5, tint="#efe6d8", squash=0.7)
        M.tube([(0.06, 0.012, 0.05), (0.11, 0.014, 0.04), (0.125, 0.05, 0.02), (0.105, 0.09, 0.015)], [0.016, 0.015, 0.013, 0.009], "white_gloss", seg=6, tint=tint, smooth_path=3)


def geranium(x, y, z, s=1.0):
    M.lathe([(0, 0), (0.036, 0), (0.046, 0.066), (0.052, 0.068), (0.052, 0.084), (0.044, 0.084), (0, 0.074)], (x, y, z), "plaster", seg=12, tint="#b8603c")
    for i in range(13):
        a, r, h = rng.uniform(0, 6.28), rng.uniform(0.02, 0.085), rng.uniform(0.09, 0.19)
        c = (x + r * math.cos(a), y + h, z + r * 0.35 * math.sin(a))
        q = rng.uniform(0.020, 0.032)
        pts = [(q * math.cos(k) * (1 if k else 0.4), q * math.sin(k), 0) for k in [j * 0.898 for j in range(7)]]
        with M.at(c, (rng.uniform(-50, 20), rng.uniform(-40, 40), rng.uniform(0, 360))):
            M.mesh(pts, [tuple(range(7))], "cloth", tint=mixc("#3f7a3c", "#79a34e", rng.random()))
    for dx, h in ((-0.045, 0.235), (0.030, 0.26), (0.065, 0.20)):
        M.tube([(x, y + 0.08, z), (x + dx * 0.7, y + h - 0.03, z), (x + dx, y + h, z)], 0.0022, "cloth", seg=4, tint="#4f8242", caps=False)
        for _ in range(6):
            M.ball(rng.uniform(0.009, 0.014), (x + dx + rng.uniform(-0.018, 0.018), y + h + rng.uniform(-0.012, 0.016), z + rng.uniform(-0.01, 0.014)), "red_gloss", seg=6, rings=4, tint=rng.uniform(0.8, 1.0))


def porthole(o):
    """Bolted brass, and behind the glass the lit sea."""
    x, y, r = o["x"], o["y"], o["r"]
    with M.at((x, y, 0), (90, 0, 0)):
        M.lathe([(r * 0.86, -0.02), (r * 0.86, 0.030), (r * 0.93, 0.044), (r * 1.04, 0.044), (r * 1.10, 0.034), (r * 1.22, 0.032), (r * 1.26, 0.022), (r * 1.26, 0.0)][::-1], (0, 0, 0), "brass", seg=20, tint=0.8)
        for k in range(6):
            a = math.radians(60 * k + 30)
            M.lathe([(0.017, 0), (0.017, 0.008), (0.010, 0.014), (0, 0.015)], (r * 1.16 * math.cos(a), 0.033, r * 1.16 * math.sin(a)), "brass", seg=5, tint=0.65)
    for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):  # the corners of the square opening
        face([(x + sx * r * 1.02, y + sy * r * 1.02, 0.002), (x + sx * r * 1.02, y + sy * r * 0.42, 0.002), (x + sx * r * 0.42, y + sy * r * 1.02, 0.002)], "ochre", (0, 0, 1), tint=0.5)
    k = 20
    V = [(x, y, -0.07)]
    T = ["#6fe0d6"]
    for q, m in ((0.5, 0.35), (1.0, 1.0)):
        for i in range(k):
            a = 2 * math.pi * i / k
            V.append((x + q * r * 0.9 * math.cos(a), y + q * r * 0.9 * math.sin(a), -0.06 if q < 1 else -0.03))
            T.append(mixc("#4fd0c8", "#0f5a68", m * (0.6 - 0.4 * math.sin(a))))
    F = [(0, 1 + i, 1 + (i + 1) % k) for i in range(k)] + [(1 + i, 1 + k + i, 1 + k + (i + 1) % k, 1 + (i + 1) % k) for i in range(k)]
    M.mesh(V, F, "gloss_sea", tint=T, smooth=True)
    for _ in range(5):  # bubbles against the pane
        a, q = rng.uniform(0, 6.28), rng.uniform(0.1, 0.75) * r
        M.ball(rng.uniform(0.008, 0.02), (x + q * math.cos(a), y + q * math.sin(a), -0.035), "gloss_sea", seg=6, rings=4, tint="#e8fffb")
    face([(x + 0.88 * r * math.cos(a), y + 0.88 * r * math.sin(a), 0.012) for a in [2 * math.pi * i / 16 for i in range(16)]], "glass", (0, 0, 1))
    M.light("lamp", (x, y, 0.004), watts=1.6, color="#7ff0e4", kind="AREA", size=(r * 1.2, r * 1.2), look=(x, y, -1))
    M.light("lamp", (x, y, 0.03), watts=9, color="#6fe8dc", kind="AREA", size=(r * 1.2, r * 1.2), look=(x, y, 1))
    rows = []  # snow on the upper rim
    for i in range(9):
        a = math.radians(38 + 104 * i / 8)
        e = math.sqrt(max(0.0, 1 - (2 * i / 8 - 1) ** 4))
        h, c, s = 0.055 * e * (0.9 + 0.3 * n1(i * 0.8, x)), math.cos(a), math.sin(a)
        R = r * 1.25
        rows.append([(x + (R - 0.01) * c, y + (R - 0.01) * s, 0.050), (x + R * c, y + R * s + h * 0.4, 0.058), (x + R * c, y + R * s + h * 0.9, 0.040), (x + R * c, y + R * s + h, 0.0)])
    grid_mesh(rows, "snow", up=(0, 1, 0))
    ice_edge((x - 0.10, y - r * 1.24, 0.024), (x + 0.12, y - r * 1.24, 0.024), 5, 0.05, 0.28, r=0.012, crust=0.010)


M.material("gloss_sea", c="gloss", n="gloss", color="#8fe8e0", rough=0.5)


def windows():
    warm = lambda s, t: dim("#ffd79a", (0.62 + 0.38 * ease(0.0, 0.9, t)) * (1 - 0.30 * abs(2 * s - 1) ** 2))
    # ---- the workshop's left window: a star, and a cat who heard something
    with wall("left", RED - 0.022):
        o = RED_LEFT
        stage(o, warm, watts=4.0)
        sash(o, 3)
        casing(o)
        spill(o, 20)
        x0, x1, y0, y1 = hole(o)
        for side, x in ((-1, x0), (1, x1)):
            curtain(x, 0.20, y0, y1, side, tint="#cfd8c0", hem="#6f8a68")
        star(o["x"] - 0.02, o["y"] + 0.17, -0.062, 0.165)
        cat(x1 - 0.22, y0, -0.062, 0.98, look=-24, flat=0.45)
    # ---- the right one: candles
    with wall("right", RED - 0.022):
        o = RED_RIGHT
        stage(o, warm, watts=3.5)
        sash(o, 3)
        casing(o)
        spill(o, 22)
        x0, x1, y0, y1 = hole(o)
        for side, x in ((-1, x0), (1, x1)):
            curtain(x, 0.20, y0, y1, side, tint="#cfd8c0", hem="#6f8a68")
        candle_arch(o["x"], y0 + 0.004, -0.062, 0.52)
    # ---- the back one: a geranium that lives through every winter
    with wall("back", -ZB - 0.022):
        o = RED_BACK
        stage(o, warm, watts=3.5)
        sash(o, 3)
        casing(o)
        spill(o, 16)
        x0, x1, y0, y1 = hole(o)
        for side, x in ((-1, x0), (1, x1)):
            curtain(x, 0.20, y0, y1, side, tint="#cfd8c0", hem="#6f8a68")
        geranium(o["x"] + 0.16, y0, -0.060)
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
        M.tube(P, [0.004 + 0.005 * abs(n1(i * 0.9, 4)) for i in range(31)], "snow", seg=5, caps=False)
        # someone's duck
        bx = x0 + 0.76
        with M.at((bx, swell(bx) + 0.012, -0.066), (0, 14, 7), (1.25, 1.25, 0.62)):
            M.ball(0.046, (0, 0.012, 0), "yellow_gloss", seg=12, rings=8, squash=0.72)
            M.lathe([(0.026, 0), (0.0, 0.05)], (0.036, 0.022, 0), "yellow_gloss", seg=8, rot=(0, 0, -62))
            M.ball(0.029, (-0.026, 0.056, 0), "yellow_gloss", seg=10, rings=8)
            M.lathe([(0.011, 0), (0.010, 0.010), (0.0, 0.026)], (-0.048, 0.052, 0.002), "yellow_gloss", seg=7, rot=(0, 0, 96), tint="#ff8a3c")
            M.ball(0.0045, (-0.040, 0.066, 0.022), "black_gloss", seg=6, rings=4)
    # ---- the back of the surfing room: a narrow window and two portholes
    with wall("back", -ZB - 0.022):
        o = SURF_BACK
        stage(o, lambda s, t: dim("#ffb98a", 0.55 + 0.45 * t), watts=2.6)
        sash(o, 4)
        casing(o)
        spill(o, 12)
        x0, x1, y0, y1 = hole(o)
        for side, x in ((-1, x0), (1, x1)):
            curtain(x, 0.15, y0, y1, side, tint="#e2705a")
        porthole(PORT_1)
        porthole(PORT_2)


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
        snow_line((-b, 1.50, z - 0.012), (-0.03, 1.50, z - 0.012), (0, 0, 1), 0.012, 0.018, lip=0.003)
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
        sign("step", 0.30, (0, 0.545, z + 0.012), "shell_sign", rot=(0, 0, -1.5))
        bar(-0.153, 0.153, 0.467, 0.623, z - 0.004, z + 0.011, "white_gloss", bevel=0.002, tint="#2a4a78", rot=(0, 0, -1.5))
        for sx in (-1, 1):
            screw(sx * 0.132, 0.545 - sx * 0.003, z + 0.0125, 0.007)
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
        for i, j, o in ((0, 3, -1), (1, 2, 1)):
            face([slab[i], slab[j], up[j], up[i]], W, (o, 0, 0))
        snow_on([(-w - 0.18, 0.0), (w + 0.18, 0.0), (w + 0.18, 0.345), (-w - 0.18, 0.345)], lambda p, q: 0.105 + 0.03 * n1(p * 3, q * 3) - 0.05 * ease(0.12, 0, abs(p + 0.25)), radius=0.085, grid=0.085, wob=0.012,
                place=lambda p, q, k: (p, h + 0.286 - 0.394 * q + k * 0.93, q + k * 0.36))
        ice_edge((-w - 0.15, h + 0.132, 0.335), (w + 0.15, h + 0.132, 0.335), 9, 0.03, 0.20, r=0.011, crust=0.009)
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
        # it freezes in lobes on either side of where it runs
        for x0, x1 in ((-s - 0.02, -0.17), (0.19, s + 0.02)):
            rows = []
            for i in range(11):
                t = i / 10
                e = math.sin(math.pi * t) ** 0.6
                hh = (0.018 + 0.040 * abs(n1(t * 5.1, x0 * 7)) + 0.012 * n1(t * 13, 3)) * e
                row = []
                for k, (y, z) in enumerate(((-0.004, 0.02), (hh * 0.8, 0.075), (hh, 0.150), (hh * 0.85, 0.215), (hh * 0.35 - 0.012, 0.258 + 0.014 * e), (-0.048, 0.268 + 0.020 * e), (-0.095 - 0.02 * e, 0.258 + 0.012 * e), (-0.10, 0.225))):
                    row.append((x0 + (x1 - x0) * t + 0.035 * n1(k * 1.3, t * 2, x0 * 5) * (1 if 0 < i < 10 else 0.6), y, z + 0.010 * n1(t * 6, k * 0.9, 2)))
                rows.append(row)
            grid_mesh(rows, "ice", up=(0, 1, 0.4))
        ice_edge((-s + 0.01, -0.080, 0.244), (-0.20, -0.080, 0.246), 8, 0.14, 0.95, r=0.026, power=1.3, crust=0.020)
        ice_edge((0.20, -0.080, 0.246), (s - 0.01, -0.080, 0.244), 8, 0.12, 0.78, r=0.026, power=1.3, crust=0.020)
        ice_edge((-0.20, -0.082, 0.236), (0.20, -0.082, 0.236), 4, 0.05, 0.20, r=0.013, power=1.2, crust=0.012)
        for sx in (-1, 1):
            ice_edge((sx * s, -0.085, 0.05), (sx * s, -0.085, 0.22), 3, 0.08, 0.40, r=0.018, power=1.4, crust=0.012)
    # and along the foot of the storey, downwind of the drip
    with wall("right", OR + 0.012):
        ice_edge((-2.15, 2.782, 0), (-1.45, 2.782, 0), 9, 0.05, 0.40, r=0.018, power=1.9)
        ice_edge((-1.45, 2.782, 0), (-0.15, 2.782, 0), 18, 0.08, 0.62, r=0.022, power=1.6)
        ice_edge((-0.15, 2.782, 0), (1.55, 2.782, 0), 19, 0.03, 0.40, r=0.016, power=2.4)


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
            snow_line((0, 0.045, 0.24), (0, 0.082, 0.70), (1, 0, 0), 0.20, 0.034, wall=False, lip=0.0, droop=0.004)
            icicle((0.0, 0.055, L * 0.965), 0.30, 0.016)
            icicle((0.05, 0.035, L * 0.86), 0.12, 0.012)
            icicle((-0.06, 0.035, L * 0.80), 0.16, 0.012)


def tide_staff():
    """How high the sea stands indoors, for those who are thinking of opening
    the door. The fish hangs on a wire from a float on the other side of the
    wall: the part "tide", which rides up and down with the swell."""
    with wall("right", OR):
        x, y0, y1, z = 0.40, 3.115, 6.265, 0.0262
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
        for y in (4.985, 5.735):  # two winters nobody forgets: how high it stood
            bar(x - 0.345, x - 0.175, y - 0.040, y + 0.040, 0.004, 0.018, "white_gloss", bevel=0.004, rot=(0, 0, rng.uniform(-2, 2)))
            M.tube([(x - 0.330 + 0.0117 * i, y + 0.010 * math.sin(i * 1.35), 0.0185) for i in range(13)], 0.0055, "white_gloss", seg=4, tint="#2a5a9a", caps=False)
            bar(x - 0.170, x - 0.112, y - 0.004, y + 0.004, 0.0, 0.020, "white_gloss", bevel=0, tint="#2a5a9a")
        snow_line((x - 0.066, y1, 0), (x + 0.066, y1, 0), (0, 0, 1), 0.026, 0.040, lip=0.008)
        at = (w, 4.53, 0.040)  # level with the sea in the window on the other side
    p = Vector((OR + at[2], at[1], -at[0]))
    with M.part("tide", origin=tuple(p)):
        with wall("right", OR), M.at(at):
            fish = [(0.092, 0.004), (0.070, 0.030), (0.030, 0.046), (-0.010, 0.046), (-0.018, 0.066), (-0.050, 0.058), (-0.058, 0.032), (-0.092, 0.012), (-0.140, 0.048), (-0.132, 0.0), (-0.146, -0.044), (-0.094, -0.012), (-0.050, -0.032), (-0.006, -0.044), (0.040, -0.038), (0.074, -0.018)]
            sawn(fish, 0.020, "white_gloss", at=(0, 0, 0.004), soft=0.004, back=True, tint="#c8321e", grain="x")
            for a, b, c, d, h, t in ((-0.052, -0.040, -0.024, 0.030, 0.0245, "#f4e8d2"), (-0.028, -0.016, -0.032, 0.036, 0.0245, "#f4e8d2"), (0.050, 0.062, 0.002, 0.016, 0.0245, "#ffffff"), (0.054, 0.060, 0.005, 0.012, 0.025, "#141414")):  # two bands and an eye
                face([(a, c, h), (b, c, h), (b, d, h), (a, d, h)], "white_gloss", (0, 0, 1), tint=t)
    M.anchor("tide", tuple(p))


def heart(r, n=7):
    """A heart, the oldest window on a small house."""
    P = []
    for i in range(2 * n):
        t = 2 * math.pi * i / (2 * n)
        P.append((r * 0.0625 * 16 * math.sin(t) ** 3, r * 0.0625 * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))))
    return P


def yard_lamp(x, y, watts):
    """An enamel shade on a swan neck, with a bonnet of snow."""
    with M.at((x, y, 0.22)):
        M.lathe([(0.032, 0), (0.026, 0.008), (0, 0.010)], (0, 0.01, -0.22), "iron", seg=8, rot=(90, 0, 0))
        M.tube([(0, 0.01, -0.22), (0, 0.10, -0.14), (0, 0.09, -0.02), (0, 0.02, 0)], 0.009, "iron", seg=5, smooth_path=3)
        M.lathe([(0.115, -0.045), (0.108, -0.030), (0.055, 0.010), (0.024, 0.030), (0.0, 0.034)], (0, 0, 0), "white_gloss", seg=14, tint="#3f6f62")
        M.lathe([(0.108, -0.034), (0.05, 0.004), (0, 0.022)], (0, 0, 0), "white_gloss", seg=14)
        M.ball(0.028, (0, -0.035, 0), "bulb", seg=8, rings=6)
        M.light("lamp", (0, -0.065, 0.01), watts=watts, color="#ffc27a", radius=0.03)
        snow_cap((0, 0.022, 0), 0.075, 0.075, 0.045, power=2, seg=12)


def back_door():
    d = BACK_DOOR
    with wall("back", -ZB - 0.022), M.at((d["x"], d["y"] - d["h"] / 2, 0)):
        w, h = d["w"] / 2, d["h"]
        for sx in (-1, 1):
            face([(sx * w, 0, 0.004), (sx * w, h, 0.004), (sx * w, h, -0.08), (sx * w, 0, -0.08)], W, (-sx, 0, 0))
        face([(-w, h, 0.004), (w, h, 0.004), (w, h, -0.08), (-w, h, -0.08)], W, (0, -1, 0))
        face([(-w, 0, -0.056), (w, 0, -0.056), (w, h, -0.056), (-w, h, -0.056)], "green_gloss", (0, 0, 1), tint=0.10)
        n, t = 6, "#8fb4a6"
        for i in range(n):  # planks, with a ledge and brace planted on them
            a = -w + 0.006 + (2 * w - 0.012) * i / n
            b = (2 * w - 0.012) / n
            mould(plank(b - 0.003, 0.02, 0.003), (a + b / 2, 0.01, -0.05), (a + b / 2, h - 0.006, -0.05), (0, 0, 1), "green_gloss", tint=dim(t, rng.uniform(0.88, 1.05)))
        for y in (0.24, h - 0.30):
            mould(plank(0.12, 0.024), (w - 0.03, y, -0.03), (-w + 0.03, y, -0.03), (0, 0, 1), "green_gloss", tint=t, caps="ab")
            bar(-w + 0.01, 0.12, y - 0.018, y + 0.018, -0.006, 0.000, "iron", bevel=0.002)
            for q in (-0.32, -0.18, -0.02):
                screw(q, y, 0.0, 0.007, "iron")
        a, b = Vector((-w + 0.06, 0.30)), Vector((w - 0.06, h - 0.36))
        v = (b - a).normalized()
        q = Vector((-v.y, v.x)) * 0.055
        sawn([tuple(a - q), tuple(b - q), tuple(b + q), tuple(a + q)], 0.022, "green_gloss", at=(0, 0, -0.03), tint=t)
        H = heart(0.075)
        cy = h - 0.52
        face([(x, cy + y, -0.0285) for x, y in H], "plaster", (0, 0, 1), tint="#ffcf8a")
        M.light("lamp", (0, cy, -0.018), watts=0.10, color="#ffb45a", kind="AREA", size=(0.10, 0.10), look=(0, cy, -1))
        M.light("lamp", (0, cy, -0.012), watts=3, color="#ffb45a", kind="AREA", size=(0.10, 0.10), look=(0, cy, 1))
        M.tube([(w - 0.075, 0.86, -0.028), (w - 0.075, 0.875, 0.012), (w - 0.075, 0.99, 0.012), (w - 0.075, 1.005, -0.028)], 0.007, "iron", seg=6)
        c = 0.105
        for sx in (-1, 1):
            mould(plank(c, 0.032), (sx * (w + c / 2 - 0.004), -0.05, 0), (sx * (w + c / 2 - 0.004), h, 0), (0, 0, 1), W)
        bar(-w - c - 0.02, w + c + 0.02, h, h + 0.11, 0, 0.040, W)
        snow_line((-w - c - 0.02, h + 0.11, 0), (w + c + 0.02, h + 0.11, 0), (0, 0, 1), 0.04, 0.055, lip=0.010)
        yard_lamp(0.10, h + 0.24, 22)
        # two granite steps, swept yesterday
        bar(-0.62, 0.62, -0.17, -0.01, 0.0, 0.42, "stone", bevel=0.012, tint="#b9b8b8", skip="kb")
        bar(-0.72, 0.70, -0.40, -0.17, 0.0, 0.76, "stone", bevel=0.012, tint="#a9abb0", skip="kb")
        snow_cap((-0.50, -0.012, 0.22), 0.13, 0.19, 0.09, power=3)
        snow_cap((0.52, -0.012, 0.20), 0.10, 0.20, 0.07, power=3)
        snow_cap((-0.52, -0.172, 0.60), 0.20, 0.15, 0.12, power=3)
        snow_cap((0.50, -0.172, 0.60), 0.19, 0.14, 0.08, power=3)


# ================================================================ roof

# In roof coordinates x climbs the left slope and is 0 at the ridge (so a place
# s metres down the slope is x = -s), y stands out from it, z is the world's z.


@contextlib.contextmanager
def roof():
    with M.at((0, 10.15, 0), (0, 0, ALPHA)):
        yield


# where the snow ends, from the back to the front: (metres down, z). In the bay
# a sheet of it has let go and bared the tiles.
SNOW_EDGE = [(3.95, -2.56), (4.16, -2.40), (4.22, -2.00), (4.27, -1.55), (4.12, -1.0), (4.24, -0.45), (4.20, 0.02), (3.98, 0.26), (3.45, 0.37), (2.85, 0.45), (2.48, 0.66), (2.36, 0.98),
             (2.44, 1.28), (2.78, 1.50), (3.30, 1.60), (3.78, 1.70), (4.02, 1.88), (4.06, 2.08), (3.96, 2.28), (3.70, 2.37)]
# the chimney is warm: it has melted a bay for itself, from the back edge in,
# and a run where the water goes
MELT = [(1.06, -2.60), (1.20, -2.38), (1.25, -2.02), (1.31, -1.72), (1.56, -1.545), (2.02, -1.50), (2.46, -1.53), (2.76, -1.70), (3.02, -1.86), (3.30, -1.96), (3.38, -2.04), (3.26, -2.13), (3.00, -2.17), (2.84, -2.30), (2.82, -2.46), (2.94, -2.60)]
SNOW = [(-p.x, p.y) for p in spline([(s, z, 0) for s, z in SNOW_EDGE], 4)] + [(-2.6, 2.385), (-1.4, 2.37), (-0.30, 2.375), (-0.13, 2.30), (-0.125, 1.4), (-0.13, 0.42), (-0.06, 0.16), (0.02, 0.02), (0.03, -1.2), (0.03, -2.5), (-0.1, -2.62)]
SNOW += [(-p.x, p.y) for p in spline([(s, z, 0) for s, z in MELT], 3)] + [(-3.2, -2.62)]
CAP_END = 0.18  # the ridge tiles stop here
SWEEP = -1.24  # where the chimney sweep goes up, wall and roof


def roof_snow(x, z):
    """How thick the snow lies at a place on the slope."""
    s = -x
    H = 0.20 + 0.055 * n1(s * 0.75, z * 0.8) + 0.018 * n1(s * 2.6, z * 2.4, 5)
    H += 0.06 * ease(2.6, 4.1, s)  # it creeps down and piles up
    H -= 0.05 * ease(0.45, 0.0, abs(z + 0.9 + 0.2 * math.sin(s))) * ease(0.5, 1.6, s)  # it sags between two rafters
    H -= 0.04 * ease(0.35, 0.0, abs(z - 1.9)) * ease(0.3, 1.0, s)
    H -= (0.055 + 0.05 * ease(2.9, 4.0, s)) * ease(0.40, 0.17, abs(z - SWEEP)) * ease(0.1, 0.5, s)  # and he has kicked it off his ladder
    c = math.hypot(max(1.476 - s, s - 2.55, 0), max(-2.2 - z, z + 1.75, 0))
    return H * (0.62 + 0.38 * ease(0.12, 0.65, c))  # thinner toward the chimney


def tiles():
    """Hand-made clay pantiles, no two alike. Those deep under the snow are
    left out."""
    expo, long, z0, z1, cols = 0.315, 0.375, -2.55, 2.30, 24
    pitch = (z1 - z0) / cols
    wave = [0.0, 0.008, 0.030, 0.042, 0.036, 0.012, 0.0]
    m = len(wave)

    def buried(s, z):
        if z < -2.62 or z > 2.36:
            return False
        return all(inside_poly(SNOW, -s + a, z + b) for a, b in ((0.20, 0), (-0.20, 0), (0, 0.14), (0, -0.14))) and roof_snow(-s, z) > 0.07

    for r in range(math.ceil((SLOPE + 0.05) / expo)):
        low = SLOPE + 0.055 - r * expo  # the lower end of this course
        for c in range(cols):
            z = z0 + c * pitch
            zm = z + pitch / 2
            up = max(low - long, 0.02)
            if buried(low - 0.02, zm) and buried(low - expo / 2, zm) and buried(max(low - expo, 0.1), zm):
                continue
            t = mixc("#c2643f", "#8e4430", min(1, max(0, rng.gauss(0.45, 0.28))))
            if rng.random() < 0.07:
                t = mixc(t, "#6e5a4a", 0.6)
            dz, lift, turn = rng.uniform(-0.003, 0.003), rng.uniform(0, 0.006), rng.uniform(-0.008, 0.008)
            slip = 0.045 if (r, c) == (2, 16) else rng.uniform(-0.004, 0.004)
            V = []
            for s, h, k in ((up, 0.020, 1), (low - 0.012, 0.047 + lift, 1), (low, 0.041 + lift, 1), (low - 0.004, 0.026 + lift, 0.92)):
                for i, w in enumerate(wave):
                    V.append((-s - slip, h + w * k, z + dz + i / (m - 1) * (pitch + 0.012) + turn * (s - up) / long))
            F = [(j * m + i, (j + 1) * m + i, (j + 1) * m + i + 1, j * m + i + 1) for j in range(3) for i in range(m - 1)]
            M.mesh(V, F, "plaster", tint=t, smooth=True, grain="x")
            if r == 0:  # the open ends at the eave are plugged with mortar
                face([(-low + 0.02, 0.02, z), (-low + 0.02, 0.02, z + pitch), (-low + 0.02, 0.055, z + pitch * 0.7), (-low + 0.02, 0.055, z + pitch * 0.3)], "plaster", (-1, 0, 0), tint="#8b857c")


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


def roof_section():
    with roof():
        # what the tiles lie on. Nobody sees it (the attic lines it from below),
        # but it stops the light, so it stays outside the light map
        with M.part("hidden", baked=False):
            face([(-SLOPE - 0.02, 0.004, -2.55), (0, 0.004, -2.55), (0, 0.004, 2.30), (-SLOPE - 0.02, 0.004, 2.30)], "old_timber", (0, 1, 0), tint=0.2)
        tiles()
        snow_on(SNOW, roof_snow, radius=0.16, grid=0.135, base=0.062, wob=0.022)
        # what is left where the sheet let go: thin tongues in the troughs
        for s, z, a, b in ((2.95, 0.92, 0.16, 0.05), (3.35, 1.13, 0.22, 0.05), (3.70, 0.72, 0.14, 0.045), (4.32, 0.62, 0.10, 0.20), (4.36, 1.30, 0.09, 0.26), (3.95, 1.42, 0.12, 0.05)):
            snow_cap((-s, 0.066, z), a, b, 0.062, power=2.0, rough=0.35, seg=12)  # clear of the crests: what dips under a tile bakes black
        # the ridge board stands bare where the cap has not reached
        mould(plank(0.045, 0.16, 0.004), (0.0, 0.0, -2.5), (0.0, 0.0, CAP_END), (0.66, 0.75, 0), "raw_timber", caps="a")
    bargeboard(2.300, 1)
    bargeboard(-2.550, -1)

    # ridge tiles, bedded in mortar one by one from the front; then came winter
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
            M.mesh(V, F, "plaster", tint=dim(mixc("#bf6440", "#94482f", rng.random()), t), smooth=True, grain="z")

    n = 6
    for i in range(n):
        z = 2.16 - i * 0.355
        ridge_tile((0.0, 10.165 + rng.uniform(-0.003, 0.003), z), (rng.uniform(-0.8, 0.8), rng.uniform(-1, 1), 0))
    mould([(-0.10, -0.03), (-0.075, 0.018), (-0.03, 0.03), (0.03, 0.03), (0.075, 0.018), (0.10, -0.03)], (0, 10.19, CAP_END - 0.02), (0, 10.19, 2.30), (0, 1, 0), "plaster", tint="#a39c92")
    # the next three wait astride the ridge, with the bucket and the trowel
    for i in range(3):
        ridge_tile((0.012 * i, 10.195 + 0.022 * i, -0.62 + 0.012 * i), (0, 4 + 5 * i, 0))
    snow_cap((0.02, 10.345, -0.62), 0.085, 0.17, 0.055, power=3)
    M.lathe([(0.085, 0), (0.090, 0.004), (0.108, 0.19), (0.114, 0.195), (0.114, 0.205), (0.100, 0.20), (0.090, 0.15), (0.0, 0.155)], (0.015, 10.235, -0.17), "tin", seg=16, tint=0.7, rot=(3, 0, -4))
    M.lathe([(0.098, 0.150), (0.05, 0.168), (0.0, 0.172)], (0.015, 10.235, -0.17), "plaster", seg=12, tint="#b0a99e", rot=(3, 0, -4))
    M.tube([(0.115, 10.43, -0.17), (0.125, 10.33, -0.10), (0.03, 10.30, -0.055), (-0.085, 10.35, -0.10), (-0.098, 10.44, -0.17)], 0.004, "iron", seg=5, smooth_path=4)
    with M.at((0.03, 10.40, -0.16), (0, 20, 62)):  # trowel, standing where it froze
        sawn([(-0.045, 0.0), (0.045, 0.0), (0.0, -0.13)], 0.003, "iron", back=True, soft=0.001)
        M.tube([(0, 0, 0.001), (0, 0.03, 0.02), (0, 0.055, 0.02)], 0.005, "iron", seg=5)
        M.lathe([(0.010, 0), (0.014, 0.03), (0.012, 0.09), (0.0, 0.10)], (0, 0.05, 0.02), "raw_timber", seg=8, tint="#c9985c")
    # snow on the finished ridge
    for z, l in ((1.95, 0.32), (1.05, 0.42), (0.48, 0.16)):
        snow_line((0, 10.262, z - l), (0, 10.262, z + l), (1, 0, 0), 0.15, 0.075, wall=False, lip=0.02, droop=0.028)


def gutter():
    """A half-round gutter, full of ice, bent where the sheet of snow went
    over it; and its long downpipe."""
    dip = lambda z: -0.075 * math.exp(-(((z - 1.0) / 0.42) ** 2)) - 0.012 * (2.3 - z) / 4.8
    out = lambda z: 0.030 * math.exp(-(((z - 1.0) / 0.45) ** 2))
    X, Y, r = -3.435, 7.115, 0.062
    zs = [2.33 - (4.88) * i / 26 for i in range(27)]
    for rad, toward in ((r, -1), (r - 0.005, 1)):
        rows = []
        for z in zs:
            row = []
            for j in range(9):
                a = math.radians(178 + 184 * j / 8)
                row.append((X - out(z) + rad * math.cos(a), Y + dip(z) + rad * math.sin(a), z))
            rows.append(row)
        grid_mesh(rows, "tin", up=(0, toward, 0), tint="#b9bdb8")
    M.tube([(X - out(z) - r, Y + dip(z), z) for z in zs], 0.007, "tin", seg=5, tint="#c4c7c2")
    for z, o in ((2.33, 1), (-2.55, -1)):
        face([(X - out(z) + r * math.cos(a), Y + dip(z) + r * math.sin(a), z) for a in [math.radians(180 + 180 * j / 8) for j in range(9)]], "tin", (0, 0, o), tint="#b9bdb8")
    for z in (2.0, 1.35, 0.55, -0.15, -0.85, -1.55, -2.2):  # brackets, one torn loose
        P = [(X - out(z) + (r + 0.004) * math.cos(a), Y + dip(z) + (r + 0.004) * math.sin(a), z) for a in [math.radians(180 + 180 * j / 6) for j in range(7)]]
        M.tube(P + [(X + 0.10, Y + 0.075 + (0.05 if z == 1.35 else 0), z)], 0.0055, "iron", seg=4, caps=False)
    # the snow and ice in it
    for a, b in ((-2.45, 0.28), (1.62, 2.28)):
        for k in range(4 if a < 0 else 1):
            m = (b - a) / (4 if a < 0 else 1)
            p, q = a + k * m, a + (k + 1) * m
            snow_line((X, Y - 0.006 + dip(p), p + 0.02), (X, Y - 0.006 + dip(q), q - 0.02), (-1, 0, 0), 0.10, 0.060, wall=False, lip=0.02, droop=0.006)
    for a, b, k, hi in ((-2.45, -0.9, 14, 0.42), (-0.9, 0.45, 14, 0.62), (0.45, 1.55, 13, 0.95), (1.55, 2.3, 9, 0.45)):
        ice_edge((X - out((a + b) / 2) - 0.012, Y - r + dip(a) + 0.004, a), (X - out((a + b) / 2) - 0.012, Y - r + dip(b) + 0.004, b), k, 0.05, hi, r=0.018, power=1.9, crust=0.012)
    # downpipe at the back corner: in under the eave, down the ochre, in again, down the red
    z = -2.16
    P = [(X, Y - r + dip(z), z), (X, Y - 0.16, z), (OL - 0.09, 6.80, z), (OL - 0.085, 6.55, z), (OL - 0.085, 3.10, z), (OL - 0.085, 2.92, z), (-RED - 0.11, 2.62, z), (-RED - 0.075, 2.44, z), (-RED - 0.075, 0.62, z), (-RED - 0.09, 0.52, z), (-RED - 0.24, 0.42, z + 0.02)]
    Q = [P[0]]
    for a, b, c in zip(P, P[1:], P[2:]):
        a, b, c = Vector(a), Vector(b), Vector(c)
        k = 0.05
        Q += [b + (a - b).normalized() * k, b + ((a - b).normalized() + (c - b).normalized()) * k * 0.35, b + (c - b).normalized() * k]
    Q.append(Vector(P[-1]))
    M.tube(Q, 0.040, "tin", seg=10, tint="#aeb3ae", caps=False)
    for x, y in ((OL - 0.085, 6.2), (OL - 0.085, 4.75), (OL - 0.085, 3.3), (-RED - 0.075, 2.2), (-RED - 0.075, 0.9)):
        M.cyl(0.0445, 0.030, (x, y, z), "tin", seg=10, tint="#8f948f")
        bar(x, x + 0.07, y - 0.008, y + 0.008, z - 0.012, z + 0.012, "iron", bevel=0, skip="lr")
    snow_cap((-RED - 0.17, 0.485, z + 0.01), 0.07, 0.045, 0.035, power=2)
    # what came out of it froze
    icicle((-RED - 0.245, 0.40, z + 0.02), 0.30, 0.036)
    icicle((-RED - 0.225, 0.395, z + 0.045), 0.17, 0.022)
    icicle((-RED - 0.215, 0.39, z - 0.015), 0.20, 0.020)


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
        for along, lo_, hi_, fixed, o in (("x", a0, a1, b1, 1), ("x", a0, a1, b0, -1), ("z", b0 + 0.11, b1 - 0.11, a0, -1), ("z", b0 + 0.11, b1 - 0.11, a1, 1)):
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
    # snow on the crown, melted back from the warm pots, and on the shoulders
    circ = lambda px, r: [(px + r * math.cos(a), cz + r * math.sin(a)) for a in [2 * math.pi * i / 14 for i in range(14)]]
    snow_on([(x0 - 0.05, z0 - 0.05), (x1 + 0.05, z0 - 0.05), (x1 + 0.05, z1 + 0.05), (x0 - 0.05, z1 + 0.05)], lambda p, q: 0.085 + 0.03 * n1(p * 4, q * 4), radius=0.055, grid=0.06, base=y - 0.045, wob=0.012,
            holes=[circ(pots[0][0], 0.155), circ(pots[1][0], 0.135)])
    snow_line((x0 - 0.05, top + 0.074, z1 + 0.012), (x1 + 0.05, top + 0.074, z1 + 0.012), (0, 0, 1), 0.028, 0.022, lip=0.004, bump=2)
    # iron rungs for the sweep
    for i in range(4):
        yy = 9.28 + i * 0.30
        if yy > lo(x0) + 0.3:
            zc = z1 + 0.02
            M.tube([(-1.50 - 0.13, yy, z1 - 0.01), (-1.50 - 0.13, yy, z1 + 0.07), (-1.50 + 0.13, yy, z1 + 0.07), (-1.50 + 0.13, yy, z1 - 0.01)], 0.008, "iron", seg=5)
            snow_line((-1.60, yy + 0.007, z1 + 0.07), (-1.40, yy + 0.007, z1 + 0.07), (0, 0, 1), 0.018, 0.016, wall=False, lip=0.004, droop=0.004)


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
    """Every chimney must have a ladder. This one climbs out of the snow on the
    woodshed, goes over the gutter like the rail of a bathing jetty and lies
    half buried up the slope. The sweep left his rope: he means to come back."""
    half, tar = 0.17, "#b09a84"

    def rung(p, q, up, snow):
        p, q = Vector(p), Vector(q)
        M.tube([p, q], 0.0135, "raw_timber", seg=5, tint=rng.uniform(0.72, 0.95), caps=False)
        if snow:
            a, b = sorted((rng.uniform(0.04, 0.30), rng.uniform(0.70, 0.96)))
            P = [p.lerp(q, a + (b - a) * t) + Vector(up) * k for t, k in ((0, 0.012), (0.12, 0.017), (0.55, 0.021), (0.88, 0.016), (1, 0.012))]
            M.tube(P, [0.004, 0.013, rng.uniform(0.015, 0.022), 0.013, 0.004], "snow", seg=6, caps=False)

    with wall("left", -OL):  # up the wall, on iron arms
        for sx in (-1, 1):
            x = SWEEP + sx * half
            bar(x - 0.015, x + 0.015, 1.50, 6.72, 0.128, 0.186, "old_timber", bevel=0.005, skip="b", tint=tar)
            for y in (3.42, 4.72, 6.02):
                bar(x - 0.004, x + 0.004, y - 0.018, y + 0.018, 0.0, 0.130, "iron", bevel=0, skip="kf")
                bar(x - 0.022, x + 0.022, y - 0.040, y + 0.040, 0.022, 0.030, "iron", bevel=0)
        for i in range(17):
            y = 1.86 + 0.29 * i
            rung((SWEEP - half, y, 0.157), (SWEEP + half, y, 0.157), (0, 1, 0), rng.random() < 0.62)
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
            snow_cap((0, 0.004, 0), 0.075, 0.070, 0.020, power=2, seg=9, droop=0.0, rough=0.5)

    low, top, h = 4.16, 0.36, 0.262
    for sx in (-1, 1):  # two iron handles over the gutter
        z = SWEEP + sx * half
        P = [(*on_roof(low - 0.30, h), z), (*on_roof(low + 0.02, h + 0.004), z), (-3.460, 7.500, z), (-3.590, 7.350, z), (-3.605, 7.140, z), (-3.545, 6.950, z), (-3.380, 6.800, z), (OL - 0.160, 6.690, z), (OL - 0.158, 6.420, z)]
        M.tube(P, 0.0125, "iron", seg=6, smooth_path=2)
    with roof():
        for sx in (-1, 1):
            z = SWEEP + sx * half
            bar(-low, -top, h - 0.052, h, z - 0.015, z + 0.015, "old_timber", bevel=0.005, skip="b", tint=tar, grain="x")
            M.tube([(-top - 0.10, h - 0.02, z), (-top + 0.06, h - 0.015, z), (-0.10, h - 0.045, z), (0.055, 0.150, z), (0.115, 0.035, z)], 0.0105, "iron", seg=5, smooth_path=2)  # hooked over the ridge
        up = (math.sin(math.radians(ALPHA)), math.cos(math.radians(ALPHA)), 0)
        for i in range(13):
            s = top + 0.13 + 0.292 * i
            rung((-s, h - 0.024, SWEEP - half), (-s, h - 0.024, SWEEP + half), up, rng.random() < 0.7)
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
    for a, ch in ((90, "N"), (0, "\u00d6"), (-90, "S"), (180, "V")):
        r = math.radians(a)
        d = Vector((math.cos(r), 0, -math.sin(r)))
        p = Vector((x, cy, z)) + d * 0.225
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
            snow_line((-0.13, 0.300, 0), (-0.075, 0.300, 0), (0, 0, 1), 0.012, 0.014, wall=False, lip=0.003, droop=0.003)
    M.anchor("vane", (x, y + 0.50, z))


# ================================================================ the small flat roof


def flat_roof():
    """The builders' yard on top of the jutting storey. x 2.95 .. 4.1 by z -1.4
    .. 0.4 is swept and level at y = 6.95: a crane stands there."""
    x0, x1, z0, z1, y = 2.86, 4.10, -2.34, 2.10, 6.95
    felt = "#43464b"
    n = 8
    for i in range(n):  # tarred felt in lengths, each lapped over the last
        a, b = z0 + (z1 - z0) * i / n, z0 + (z1 - z0) * (i + 1) / n
        k = rng.uniform(0.85, 1.1)
        face([(x0, y, a), (x1, y, a), (x1, y, b), (x0, y, b)], "plaster", (0, 1, 0), tint=dim(felt, k))
    # fascia: the same crown as the storey's other eaves, and one board more
    prof = [(0, 0), (0, 0.030), (0.05, 0.036), (0.13, 0.036), (0.14, 0.050), (0.19, 0.064), (0.22, 0.078), (0.255, 0.082), (0.275, 0.082), (0.28, 0.0)]
    with wall("right", OR - 0.022):
        mould(prof, (-ZB, 6.655, 0), (-ZF - 0.05, 6.655, 0), (0, 0, 1), W, caps="ab")
    with wall("back", -ZB - 0.022):
        mould(prof, (-PINE, 6.655, 0), (-OR - 0.03, 6.655, 0), (0, 0, 1), W, caps="ab")
    bar(x0, OR + 0.02, 6.77, 6.95, 2.10, 2.225, W, skip="k")
    mould([(0, 0), (0, 0.030), (0.012, 0.034), (0.030, 0.034), (0.042, 0.020), (0.045, 0)], (OR + 0.02, 6.90, 2.225), (x0, 6.90, 2.225), (0, 0, 1), W)
    # parapet: a low kerb under a bent tin capping
    runs = [((4.16, z0 - 0.02), (4.16, 2.17)), ((x0 + 0.02, 2.155), (4.21, 2.155)), ((x0 + 0.02, z0 + 0.01), (4.21, z0 + 0.01))]
    for k, ((ax, az), (bx, bz)) in enumerate(runs):
        L = math.hypot(bx - ax, bz - az)
        dx, dz = (bx - ax) / L, (bz - az) / L
        with M.at(((ax + bx) / 2, 0, (az + bz) / 2), (0, 90 if k == 0 else 0, 0)):
            h = L / 2 - (0.001 if k else 0)
            bar(-h, h, 6.94, 7.06, -0.045, 0.045, W, bevel=0.003, skip="b", grain="x")
            mould([(-0.062, -0.022), (-0.058, 0.004), (-0.052, 0.008), (0.052, 0.008), (0.058, 0.004), (0.062, -0.022)], (-h - 0.01, 7.058, 0), (h + 0.01, 7.058, 0), (0, 1, 0), "tin", tint="#8f9694")
            q = -h
            while q < h - 0.2:  # snow all along, broken where someone has leaned
                l = min(rng.uniform(0.7, 1.7), h - q)
                snow_line((q + 0.01, 7.064, 0), (q + l - 0.02, 7.064, 0), (0, 0, 1), 0.105, rng.uniform(0.075, 0.115), wall=False, lip=0.026, droop=0.014)
                q += l + (rng.uniform(0.05, 0.22) if rng.random() < 0.6 else 0)
    # shovelled to both ends to make room for the crane
    snow_on([(x0 + 0.01, 0.50), (3.3, 0.44), (3.75, 0.52), (4.09, 0.47), (4.10, 2.10), (x0 + 0.01, 2.10)], lambda p, q: 0.10 + 0.12 * ease(0.45, 1.3, q) + 0.05 * n1(p * 1.7, q * 1.7) - 0.03 * ease(1.6, 2.1, q), radius=0.11, grid=0.13, base=y, wob=0.02)
    snow_on([(x0 + 0.01, -2.33), (4.10, -2.33), (4.09, -1.49), (3.6, -1.44), (3.2, -1.52), (x0 + 0.01, -1.46)], lambda p, q: 0.12 + 0.14 * ease(-1.5, -2.1, q) + 0.05 * n1(p * 1.7, q * 1.7, 4), radius=0.11, grid=0.13, base=y, wob=0.02)
    for sx, z, k in ((3.05, 0.42, 0.05), (3.92, 0.45, 0.06), (3.5, -1.47, 0.05), (4.02, -1.42, 0.04)):
        snow_cap((sx, y, z), k * 1.6, k, k * 0.8, power=2.2, rough=0.5, seg=10)
    # the ledge on the other side, where the attic steps in from the storey below
    face([(OL - 0.05, 6.655, ZB), (-PINE, 6.70, ZB), (-PINE, 6.70, ZF), (OL - 0.05, 6.655, ZF)], "tin", (0, 1, 0), tint="#8f9694")
    for a, b, h in ((-2.32, -0.6, 0.075), (-0.55, 0.42, 0.09), (0.50, 1.6, 0.17), (1.66, 2.18, 0.08)):
        snow_line((-PINE, 6.695, a), (-PINE, 6.695, b), (-1, 0, 0), 0.235, h, lip=0.03, droop=0.03)
    with wall("back", -ZB):
        face([(-PINE, 6.655, 0.05), (-OL, 6.655, 0.05), (-OL, 6.70, 0), (-PINE, 6.70, 0)], "tin", (0, 1, 0.5), tint="#8f9694")
        snow_line((-PINE + 0.02, 6.69, 0), (0.6, 6.69, 0), (0, 0, 1), 0.055, 0.06, lip=0.012)
        snow_line((0.75, 6.69, 0), (PINE + 0.15, 6.69, 0), (0, 0, 1), 0.055, 0.06, lip=0.012)


# ================================================================ the frame


def rosette(x, y, r=0.056):
    """A turned bull's eye where stile and rail meet."""
    M.lathe([(r, 0), (r, 0.004), (r * 0.88, 0.010), (r * 0.74, 0.004), (r * 0.52, 0.003), (r * 0.43, 0.009), (r * 0.2, 0.011), (0, 0.0115)], (x, y, 2.2495), W, seg=20, rot=(90, 0, 0), tint="#fff9ec")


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
    for name, x, y, w, tilt in (("workshop", 0.86, 0.325, 0.66, 0.0), ("surf", 0.55, 2.850, 0.60, 0.0)):
        h = w * SIGNS[name][3] / SIGNS[name][2]
        bar(x - w / 2 - 0.006, x + w / 2 + 0.006, y - h / 2 - 0.006, y + h / 2 + 0.006, 2.232, 2.2385, "brass", bevel=0.0025, skip="k")
        sign(name, w, (x, y, 2.2388), "shell_plate")
        for sx in (-1, 1):
            screw(x + sx * (w / 2 - 0.018), y, 2.2388, 0.0065)
    # hinges: the half that stays on the house
    for x, ys in ((-RED, (0.60, 2.40)), (RED, (0.60, 2.40)), (OL, (3.30, 6.20)), (OR, (3.30, 6.20))):
        s = -1 if x < 0 else 1
        for y in ys:
            X = x + s * 0.007
            bar(*sorted((x, x + s * 0.004)), y - 0.07, y + 0.07, 2.160, 2.292, "brass", bevel=0.0015, skip="r" if s < 0 else "l")
            for dy in (-0.046, 0.0, 0.046):
                M.cyl(0.011, 0.043, (X, y + dy, 2.300), "brass", seg=10)
            for sy in (-1, 1):
                M.lathe([(0.011, 0), (0.007, 0.004), (0.010, 0.012), (0, 0.020)], (X, y + sy * 0.069, 2.300), "brass", seg=8, rot=(0, 0, 0 if sy > 0 else 180))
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
        nails([(s * (a + 0.05), y) for y in (6.93, 7.0)] + [(s * (b - 0.05), y) for y in (6.94, 7.02)], z + 0.0405)
    pencil([[(2.72, 6.99), (2.84, 6.99)], [(2.72, 7.40), (2.835, 7.395)], [(2.75, 7.03), (2.81, 7.12)], [(2.81, 7.03), (2.75, 7.12)]], z + 0.041)
    with M.at((-0.24, 6.846, 2.2402), (0, 0, -4.2)):
        w = 0.42
        h = w * SIGNS["attic"][3] / SIGNS["attic"][2]
        with M.at((w / 2 - 0.02, -h / 2 + 0.025, 0)):
            bar(-w / 2 - 0.005, w / 2 + 0.005, -h / 2 - 0.005, h / 2 + 0.005, 0.0, 0.0055, "brass", bevel=0.002, skip="")
            sign("attic", w, (0, 0, 0.0058), "shell_plate")
            screw(-w / 2 + 0.015, 0, 0.0058, 0.0065)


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
        z = 0.0025
        pencil(write("142 x 32", -1.72, 7.12, 0.075) + write("= 4544", -1.70, 7.00, 0.075) + [[(-1.70, 6.985), (-1.28, 6.99)]], z)
        pencil([[(0.62 + 0.035 * i, 7.02 + 0.004 * (i % 2)), (0.63 + 0.035 * i, 7.13)] for i in range(4)] + [[(0.59, 7.03), (0.78, 7.12)]] + [[(0.86 + 0.035 * i, 7.02), (0.87 + 0.035 * i, 7.13)] for i in range(3)], z)
        pencil([[(1.52, 6.86), (1.52, 7.24)], [(1.46, 7.16), (1.52, 7.25), (1.58, 7.16)]] + write("UPP", 1.62, 7.06, 0.08), z)
        pencil([[(-0.62, 6.72), (-0.60, 7.50)]] + [[(-0.68, 7.44), (-0.54, 7.30)], [(-0.54, 7.44), (-0.68, 7.30)]], z)
    with wall("back", -ZB):
        z = 0.0025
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
            y = 0.0
            for hh, r in ((0.10, 4), (0.075, -9), (0.075, 7), (0.05, -3)):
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
        # snow blown in under the storey
        snow_line((0.98, 2.652 - drop * 1.0, 0.055), (1.34, 2.652 - drop * 1.36, 0.055), (0, 0, 1), 0.035, 0.022, lip=0.008) if mend != "prop" else None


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
    """It hangs from the first bracket and lights the bench and the sledge."""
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
            snow_cap((0, -0.103, 0), 0.085, 0.085, 0.058, power=2, droop=0.020, seg=12)
    M.light("lamp", (x, y - 0.29, z), watts=26, color="#ffb765", radius=0.03)
    M.anchor("lantern", (x, y - 0.285, z))


# ================================================================ the right side: a bench, a kick-sled, skis (and laundry, further down)


def bench():
    """Under the window. Somebody sat here until a moment ago."""
    paint = "#8fb1b4"
    with M.at((2.80, 0, -0.98)):
        for s in (-1, 1):
            with M.at((0, 0, s * 0.52 - 0.0225)):
                sawn([(0.05, -0.08), (0.15, -0.08)] + arc(0.25, 0.10, 0.09, 180, 0, 6, 0.13) + [(0.35, -0.08), (0.45, -0.08), (0.42, 0.44), (0.08, 0.44)], 0.045, W, back=True, tint=paint)
        for i in range(3):
            bar(0.06 + i * 0.132, 0.185 + i * 0.132, 0.44, 0.474, -0.68, 0.68, W, bevel=0.006, skip="", tint=dim(paint, rng.uniform(0.9, 1.0)), grain="z")
        for x in (0.10, 0.37):
            bar(x, x + 0.03, 0.385, 0.44, -0.50, 0.50, W, bevel=0.003, skip="t", tint=dim(paint, 0.9), grain="z")
        # the snow keeps the shape of the visit
        snow_on([(0.05, -0.69), (0.455, -0.69), (0.455, -0.26), (0.30, -0.20), (0.05, -0.23)], lambda p, q: 0.13 + 0.03 * n1(p * 5, q * 5), radius=0.07, grid=0.10, base=0.474, wob=0.014)
        snow_on([(0.05, 0.16), (0.27, 0.13), (0.455, 0.20), (0.455, 0.69), (0.05, 0.69)], lambda p, q: 0.12 + 0.03 * n1(p * 5, q * 5, 4), radius=0.07, grid=0.10, base=0.474, wob=0.014)
        snow_line((0.07, 0.474, -0.24), (0.07, 0.474, 0.17), (1, 0, 0), 0.04, 0.05, lip=0.0)
        # an enamel mug, still warm
        with M.at((0.30, 0.476, 0.03), (0, 30, 0)):
            M.lathe([(0, 0), (0.036, 0), (0.040, 0.004), (0.042, 0.076), (0.045, 0.080), (0.041, 0.080), (0.037, 0.066), (0, 0.064)], (0, 0, 0), "white_gloss", seg=14, tint=["#c9301c"] * 4 + ["#1f1b1a", "#f4efe4", "#3a2015", "#3a2015"])
            M.tube([(0.040, 0.064, 0), (0.066, 0.060, 0), (0.068, 0.030, 0), (0.041, 0.018, 0)], 0.0045, "white_gloss", seg=5, tint="#c9301c", smooth_path=2)
    # mittens, forgotten on the snow
    for k, (x, z, a) in enumerate(((3.10, -0.62, 28), (3.03, -0.54, 74))):
        with M.at((x, 0.612 + 0.016 * k, z), (4, a, 3)):
            M.lathe([(0.026, 0), (0.030, 0.012), (0.033, 0.05), (0.034, 0.085), (0.024, 0.112), (0, 0.122)], (0, 0.018, 0), "cloth", seg=10, rot=(90, 0, 0), tint=["#f3ead8", "#c9301c", "#b52a1c", "#f3ead8", "#b52a1c", "#b52a1c"])
            M.lathe([(0.012, 0), (0.013, 0.03), (0, 0.046)], (0.022, 0.016, 0.040), "cloth", seg=6, rot=(90, 40, 0), tint="#b52a1c")


def kick_sled():
    """A spark: a chair on two long steel runners. You stand on one and kick."""
    B, tb = "raw_timber", "#d99a5a"
    with M.at((3.30, 0.045, 1.02), (0, -7, 0)):
        for s in (-1, 1):
            x = s * 0.205
            ribbon([(x, 0.0, -0.98), (x, 0.0, -0.40), (x, 0.0, 0.30), (x, 0.012, 0.62), (x, 0.055, 0.80), (x, 0.13, 0.90), (x, 0.20, 0.905)], 0.012, 0.034, (1, 0, 0), "tin", tint="#8f969c")
            M.tube([(x, 0.0, 0.42), (x * 0.98, 0.42, 0.33)], 0.015, B, seg=6, tint=tb)  # front leg
            M.tube([(x, 0.0, -0.10), (x * 0.98, 0.42, -0.06), (x * 0.98, 0.70, -0.10), (x * 0.98, 0.90, -0.20), (x * 0.98, 0.93, -0.27)], [0.016, 0.017, 0.015, 0.014, 0.012], B, seg=6, tint=tb, smooth_path=2)
            M.tube([(x, 0.06, 0.40), (x * 0.98, 0.40, -0.05)], 0.010, B, seg=5, tint=tb)
            bar(x - 0.014, x + 0.014, 0.40, 0.43, -0.07, 0.36, B, bevel=0.003, skip="", tint=tb, grain="z")
            M.tube([(x, 0.19, 0.906), (x * 0.98, 0.43, 0.36)], 0.006, "iron", seg=5)  # stay to the curl of the runner
            ribbon([(x, 0.022, -0.62), (x, 0.022, -0.34)], 0.055, 0.010, (1, 0, 0), B, tint="#6d4a30")  # where you stand
        M.tube([(-0.225, 0.415, 0.33), (0.225, 0.415, 0.33)], 0.013, B, seg=6, tint=tb)
        M.tube([(-0.30, 0.935, -0.275), (0.30, 0.935, -0.275)], 0.0145, B, seg=8, tint=tb)
        for s in (-1, 1):
            M.lathe([(0.018, 0), (0.019, 0.004), (0.019, 0.095), (0.015, 0.100), (0, 0.100)], (s * 0.205, 0.935, -0.275), "white_gloss", seg=8, rot=(0, 0, -s * 90), tint="#a8281c")
        M.tube([(-0.205, 0.68, -0.095), (0.205, 0.68, -0.095)], 0.011, B, seg=6, tint=tb)
        for i in range(5):  # the seat, red once a year
            z = -0.045 + i * 0.082
            bar(-0.21, 0.21, 0.43, 0.446, z, z + 0.066, "white_gloss", bevel=0.004, skip="", tint=dim("#c9301c", rng.uniform(0.85, 1.0)))
        for i in range(4):
            M.tube([(-0.12 + 0.08 * i, 0.44, -0.055), (-0.12 + 0.08 * i, 0.68, -0.095)], 0.0065, B, seg=5, tint=tb, caps=False)
        # a brass bell, and a parcel on the seat: that is why someone came
        M.lathe([(0.026, 0), (0.024, 0.008), (0.018, 0.024), (0.006, 0.032), (0, 0.032)], (0.10, 0.948, -0.275), "brass", seg=10)
        with M.at((-0.01, 0.448, 0.15), (0, 9, 0)):
            M.box((0.27, 0.17, 0.21), (0, 0.085, 0), "plaster", tint="#b98d5c", bevel=0.004, skip="b")
            for size, at in (((0.274, 0.174, 0.022), (0, 0.086, 0.01)), ((0.022, 0.174, 0.214), (0.03, 0.086, 0))):
                M.box(size, at, "white_gloss", tint="#c22a1e", bevel=0.002, skip="b")
            for s in (-1, 1):
                M.tube([(0.03, 0.176, 0.01), (0.03 + s * 0.045, 0.215, 0.02), (0.03 + s * 0.075, 0.195, 0.015), (0.03 + s * 0.045, 0.178, 0.01), (0.03, 0.176, 0.01)], 0.006, "white_gloss", seg=4, tint="#c22a1e", smooth_path=2)
            snow_line((-0.10, 0.171, -0.06), (0.11, 0.171, -0.06), (0, 0, 1), 0.05, 0.020, wall=False, lip=0.0)
        snow_line((-0.27, 0.948, -0.275), (-0.04, 0.948, -0.275), (0, 0, 1), 0.018, 0.018, wall=False, lip=0.003, droop=0.004)


def skis():
    """Pine tar and red tips, set against the wall to dry."""
    for k, (z, lean) in enumerate(((1.40, 0.0), (1.52, 0.035))):
        # tail in the snow, tip on the boards, curling out from the wall
        P = [(3.02 + lean, 0.03, z), (2.97 + lean * 0.8, 0.50, z + 0.01), (2.915 + lean * 0.5, 1.00, z + 0.02), (2.865 + lean * 0.3, 1.40, z + 0.03), (2.862, 1.52, z + 0.034), (2.885, 1.60, z + 0.036), (2.925, 1.66, z + 0.037)]
        ribbon(P, [0.052, 0.056, 0.060, 0.064, 0.058, 0.040, 0.012], 0.013, (0, 0, 1), "raw_timber", tint=["#d79c62", "#d79c62", "#d79c62", "#e6cda0", "#c2321f", "#c2321f", "#c2321f"])
        M.tube([(2.985 + lean * 0.75, 0.58, z - 0.028), (3.03 + lean * 0.75, 0.60, z - 0.02), (3.035 + lean * 0.75, 0.605, z + 0.035), (2.98 + lean * 0.75, 0.59, z + 0.045)], 0.008, "cloth", seg=4, tint="#4a2f20", smooth_path=2)
    for z, dz in ((1.24, 0.05), (1.64, -0.02)):
        a, b = Vector((3.07, 0.02, z)), Vector((2.86, 1.33, z + dz))
        M.tube([a, b], 0.0085, "raw_timber", seg=6, tint="#d8b070")
        M.tube([b + (b - a).normalized() * -0.13, b + (b - a).normalized() * 0.004], 0.012, "cloth", seg=6, tint="#3a2a22")
        c, v = a.lerp(b, 0.10), (b - a).normalized()
        q = v.orthogonal().normalized()
        r = v.cross(q)
        M.tube([c + (q * math.cos(t) + r * math.sin(t)) * 0.055 for t in [2 * math.pi * i / 10 for i in range(11)]], 0.0055, "raw_timber", seg=4, tint="#b98d5c", caps=False)
        for t in (0.4, 1.97):
            M.tube([c + (q * math.cos(t) + r * math.sin(t)) * 0.055, c - (q * math.cos(t) + r * math.sin(t)) * 0.055], 0.0035, "cloth", seg=4, tint="#4a2f20", caps=False)
    snow_cap((3.05, 0.02, 1.45), 0.17, 0.26, 0.085, power=2.2, rough=0.4)


# ================================================================ the left side: firewood, a frozen tap, skates


def cells(P, box, gap):
    """Every point's own patch of the ground between the points, shrunk by half
    a gap: how logs of all sizes share a pile."""
    x0, x1, y0, y1 = box
    out = []
    for i, p in enumerate(P):
        poly = [Vector((x0, y0)), Vector((x1, y0)), Vector((x1, y1)), Vector((x0, y1))]
        for j, q in enumerate(P):
            if i == j or (q - p).length > 0.5:
                continue
            n = (q - p).normalized()
            d = (p + q).dot(n) / 2 - gap / 2
            new = []
            for a, b in zip(poly, poly[1:] + poly[:1]):
                da, db = a.dot(n) - d, b.dot(n) - d
                if da <= 0:
                    new.append(a)
                if (da < 0) != (db < 0):
                    new.append(a.lerp(b, da / (da - db)))
            poly = new
        out.append(poly)
    return out


def firewood(x0, x1, y0, top, z, nest=None):
    """A pile of birch, seen from the ends. top(x): how high it is stacked.
    nest: (x, y, r), a hollow that someone moved into."""
    face([(x0, y0, z - 0.09), (x1, y0, z - 0.09), (x1, 1.5, z - 0.09), (x0, 1.5, z - 0.09)], "old_timber", (0, 0, 1), tint=0.16)
    P, y, row = [], y0 + 0.05, 0
    while y < 1.6:
        x = x0 + (0.055 if row % 2 else 0.11)
        while x < x1 - 0.03:
            p = Vector((x + rng.uniform(-0.024, 0.024), y + rng.uniform(-0.020, 0.020)))
            if p.y < top(p.x) - 0.04 and not (nest and (p - Vector(nest[:2])).length < nest[2] + 0.02):
                P.append(p)
            x += 0.118
        y += 0.100
        row += 1
    ghosts = [Vector((x, top(x) + 0.05)) for x in [x0 + 0.03 + 0.11 * i for i in range(int((x1 - x0) / 0.11) + 1)]]  # they only hold the top row down
    if nest:
        ghosts += [Vector((nest[0] + nest[2] * 0.75 * math.cos(a), nest[1] + nest[2] * 0.75 * math.sin(a))) for a in [k * math.pi / 3 for k in range(6)]]
    for p, poly in list(zip(P + ghosts, cells(P + ghosts, (x0, x1, y0, 1.6), 0.005)))[: len(P)]:
        if len(poly) < 3:
            continue
        d = z + rng.uniform(-0.025, 0.02)
        near = min(abs((b - a).x * (a - p).y - (b - a).y * (a - p).x) / max(1e-6, (b - a).length) for a, b in zip(poly, poly[1:] + poly[:1]))
        c = mixc("#ffffff", "#b9a184", rng.random() ** 1.5 * 0.8)
        turn = rng.uniform(0, 6.28)
        if rng.random() < 0.55 and near > 0.030:  # a round one, bark all round
            n, r = 8, near * 1.16
            ring = [p + Vector((math.cos(q), math.sin(q))) * r * rng.uniform(0.94, 1.04) for q in [2 * math.pi * k / n for k in range(n)]]
            uv = [(0.75 + 0.238 * math.cos(turn + 2 * math.pi * k / n), 0.75 + 0.238 * math.sin(turn + 2 * math.pi * k / n)) for k in range(n)]
            side = lambda k, t: (0.02 + 0.44 * k / n, 0.1 + 0.12 * t)
        else:  # a split one: a wedge of the end grain, its corners knocked off
            ring = []
            for a, b, e in zip(poly[-1:] + poly[:-1], poly, poly[1:] + poly[:1]):
                k1, k2 = min(0.012, (a - b).length * 0.4), min(0.012, (e - b).length * 0.4)
                ring += [b + (a - b).normalized() * k1, b + (e - b).normalized() * k2]
            n = len(ring)
            pith = max(ring, key=lambda q: (q - p).length)
            far = max((q - pith).length for q in ring)
            rot = Matrix.Rotation(turn, 2)
            uv = [tuple(Vector((0.75, 0.75)) + rot @ (q - pith) / far * 0.236) for q in ring]
            side = lambda k, t: (0.55 + 0.4 * k / n, 0.05 + 0.10 * t)
        V = [(q.x, q.y, d) for q in ring] + [(q.x, q.y, d - 0.075) for q in ring]
        F, U = [tuple(range(n))], [uv]
        for k in range(n):
            j = (k + 1) % n
            F.append((k, n + k, n + j, j))
            U.append((side(k, 0), side(k, 1), side(k + 1, 1), side(k + 1, 0)))
        M.mesh(V, F, "shell_log", uvs=U, tint=c, jitter=False)


def split_log(at, rot, L=0.36, r=0.075):
    """One piece of birch, split in four: bark behind, pale faces in front."""
    a = arc(0, 0, r, -8, 98, 4)
    ring = [(0, 0)] + a
    n = len(ring)
    V = [(x, y, -L / 2) for x, y in ring] + [(x, y, L / 2) for x, y in ring]
    F, U = [], []
    for k in range(n):
        j = (k + 1) % n
        F.append((k, j, n + j, n + k))
        bark = 0 < k < n - 1
        u0, u1 = (0.05 + 0.1 * k, 0.05 + 0.1 * (k + 1)) if bark else (0.55, 0.75)
        U.append(((u0, 0.02), (u1, 0.02), (u1, 0.40), (u0, 0.40)))
    e = [(0.75 + x / r * 0.236, 0.75 + y / r * 0.236) for x, y in ring]
    F += [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    U += [e[::-1], e]
    with M.at(at, rot):
        M.mesh(V, F, "shell_log", uvs=U, jitter=False, tint=rng.uniform(0.85, 1.0))


def hedgehog():
    """Asleep until April. He was here before the wood was."""
    M.lathe([(0, 0), (0.060, 0.004), (0.074, 0.030), (0.060, 0.066), (0.030, 0.084), (0, 0.088)], (0, 0, 0), "cloth", seg=10, tint="#4a3a2e")
    for i in range(46):  # spines
        a, e = rng.uniform(0, 6.28), rng.uniform(0.25, 1.5)
        n = Vector((math.cos(a) * math.cos(e), math.sin(e), math.sin(a) * math.cos(e)))
        if n.z > 0.55 and n.y < 0.62:
            continue
        c = Vector((0, 0.030, 0)) + Vector((n.x * 0.070, n.y * 0.055, n.z * 0.070))
        t = n.orthogonal().normalized() * 0.0045
        b = n.cross(t)
        M.mesh([c + t, c - t * 0.5 + b * 0.8, c - t * 0.5 - b * 0.8, c + n * 0.024 + Vector((0, 0, -0.006))], [(0, 1, 3), (1, 2, 3), (2, 0, 3)], "cloth", tint=[mixc("#5d4a3a", "#8b765e", rng.random())] * 3 + ["#e9dcc4"])
    M.lathe([(0.038, 0), (0.030, 0.022), (0.012, 0.050), (0, 0.054)], (0.0, 0.034, 0.052), "cloth", seg=9, rot=(100, 0, 0), tint=["#8a7058", "#a98d6e", "#b99c7c", "#b99c7c"])
    M.ball(0.0085, (0, 0.026, 0.107), "white_gloss", seg=6, rings=4, tint="#17120f")
    for s in (-1, 1):
        M.tube([(s * 0.016, 0.047, 0.083), (s * 0.022, 0.044, 0.080), (s * 0.026, 0.045, 0.074)], 0.0022, "white_gloss", seg=4, tint="#17120f")
        M.ball(0.011, (s * 0.030, 0.056, 0.056), "cloth", seg=6, rings=4, tint="#8a7058")


def woodshed():
    """A lean-to for the birch, built against the storey's left side."""
    O = "old_timber"
    with wall("left", RED):
        x0, x1, d = -1.98, -0.40, 0.56
        for x in (x0, x1):
            bar(x - 0.045, x + 0.045, -0.15, 1.40, d - 0.05, d + 0.04, O, bevel=0.006, skip="", tint=rng.uniform(0.9, 1.05))
            bar(x - 0.035, x + 0.035, 0.2, 1.62, 0.0, 0.06, O, bevel=0.004, tint=0.9)
            for y in (0.34, 0.72, 1.10):  # rails that keep the ends of the pile in
                s = 1 if x < -1 else -1
                bar(*sorted((x + s * 0.045, x + s * 0.020)), y - 0.045, y + 0.045, 0.03, d + 0.02, O, bevel=0.003, skip="", tint=rng.uniform(0.85, 1.1), grain="z")
            with M.at((x, 1.615, 0.0), (24.4, 0, 0)):
                bar(-0.03, 0.03, -0.075, 0.0, 0.0, 0.72, O, bevel=0.004, tint=0.9, grain="z")
        bar(x0 - 0.12, x1 + 0.12, 1.325, 1.40, d - 0.025, d + 0.035, O, bevel=0.005, skip="", tint=1.0, grain="x")
        top = lambda x: 1.19 + 0.10 * n1(x * 2.1, 3) - 0.16 * ease(-0.75, -0.42, x)
        firewood(x0 + 0.05, x1 - 0.05, -0.02, top, d - 0.055, nest=(-0.80, 0.66, 0.085))
        with M.at((-0.80, 0.595, d - 0.105)):
            face([(0.09 * math.cos(a), 0.065 + 0.085 * math.sin(a), 0.018) for a in [k * math.pi / 5 for k in range(10)]], O, (0, 0, 1), tint=0.12)
            for _ in range(20):  # leaves he carried in
                a, r, q = rng.uniform(0, 6.28), rng.uniform(0.03, 0.09), rng.uniform(0.016, 0.028)
                with M.at((r * math.cos(a), 0.008 + abs(r * math.sin(a)) * 0.35, 0.055 + rng.uniform(-0.02, 0.05)), (rng.uniform(-30, 80), rng.uniform(0, 360), rng.uniform(-40, 40))):
                    M.mesh([(0, 0, -q), (q * 0.6, 0.004, 0), (0, 0, q), (-q * 0.6, 0.004, 0)], [(3, 2, 1, 0)], "cloth", tint=mixc("#a8642c", "#d9a04a", rng.random()))
            with M.at((0.004, 0.006, 0.055), (0, 24, 0), 0.94):
                hedgehog()
        # roof boards, a lath over every joint
        with M.at((0, 1.625, -0.02), (24.4, 0, 0)):
            a, b, n = x0 - 0.14, x1 + 0.14, 9
            for i in range(n):
                w = (b - a) / n
                bar(a + i * w + 0.002, a + (i + 1) * w - 0.002, 0.0, 0.022, 0.0, 0.78 + rng.uniform(-0.012, 0.012), O, bevel=0.003, skip="k", tint=rng.uniform(0.85, 1.1), grain="z")
            snow_on([(a - 0.01, 0.0), (b + 0.01, 0.0), (b + 0.01, 0.775), (a - 0.01, 0.775)], lambda p, q: 0.155 + 0.035 * n1(p * 1.6, q * 2.0) + 0.03 * ease(0.3, 0.7, q) - 0.035 * ease(0.25, 0, abs(p + 1.35)), radius=0.105, grid=0.13, base=0.022, wob=0.016)
        ice_edge((x0 - 0.10, 1.300, d + 0.155), (x1 + 0.10, 1.300, d + 0.155), 17, 0.04, 0.34, r=0.015, power=1.8, crust=0.012)
        # three pieces that would not fit
        split_log((-0.62, 1.19, d - 0.22), (0, 78, 20))
        split_log((-1.42, 1.29, d - 0.22), (0, 12, -40))
        split_log((-1.20, 1.285, d - 0.20), (0, -9, -95), r=0.065)
    with wall("left", RED - 0.022):
        yard_lamp(-0.74, 2.30, 24)


def chopping_block():
    """The axe rests where the last blow left it."""
    with M.at((-3.30, -0.02, -0.02), (0, 24, 2)):
        n, r, h = 14, 0.165, 0.36
        R = [r * (1 + 0.05 * math.sin(3 * a + 1) + 0.03 * math.sin(5 * a)) for a in [2 * math.pi * k / n for k in range(n)]]
        P = [(R[k] * math.cos(2 * math.pi * k / n), R[k] * math.sin(2 * math.pi * k / n)) for k in range(n)]
        V = [(x * 1.06, 0, z * 1.06) for x, z in P] + [(x, h - 0.012, z) for x, z in P] + [(x * 0.95, h, z * 0.95) for x, z in P] + [(0, h, 0)]
        F, U = [], []
        for k in range(n):
            j = (k + 1) % n
            F.append((k, n + k, n + j, j))
            U.append(((0.46 * k / n, 0.1), (0.46 * k / n, 0.55), (0.46 * (k + 1) / n, 0.55), (0.46 * (k + 1) / n, 0.1)))
            uv = lambda i, q: (0.75 + 0.236 * q * math.cos(2 * math.pi * i / n), 0.75 + 0.236 * q * math.sin(2 * math.pi * i / n))
            F.append((n + k, 2 * n + k, 2 * n + j, n + j))
            U.append((uv(k, 1), uv(k, 0.93), uv(k + 1, 0.93), uv(k + 1, 1)))
            F.append((2 * n + k, 3 * n, 2 * n + j))
            U.append((uv(k, 0.93), (0.75, 0.75), uv(k + 1, 0.93)))
        M.mesh(V, F, "shell_log", uvs=U, tint="#e8d8c0", jitter=False)
        # the axe
        with M.at((0.02, h, 0.01), (0, 35, 0)), M.at((0, 0, 0), (0, 0, 24)):
            head = [(-0.034, 0.112), (0.034, 0.105), (0.026, 0.055), (0.058, -0.030), (0.0, -0.040), (-0.052, -0.026), (-0.028, 0.055)]
            with M.at((0, 0.0, -0.012)):
                sawn(head, 0.024, "tin", soft=0.008, back=True, tint="#8d949a")
            M.tube([(0.0, 0.088, 0), (0.12, 0.112, 0), (0.30, 0.120, 0), (0.44, 0.095, 0), (0.50, 0.085, 0)], [0.013, 0.012, 0.012, 0.014, 0.018], "raw_timber", seg=7, tint="#c98f55", smooth_path=2)
    split_log((-3.42, 0.055, 0.30), (0, 40, 8), L=0.34)
    split_log((-3.16, 0.060, 0.28), (0, -25, 100), L=0.34)
    split_log((-3.52, 0.050, -0.16), (0, 95, -30), L=0.34)
    for _ in range(14):  # chips
        x, z = -3.30 + rng.gauss(0, 0.17), 0.02 + rng.gauss(0, 0.16)
        with M.at((x, 0.05 + rng.uniform(0, 0.012), z), (rng.uniform(-14, 14), rng.uniform(0, 360), rng.uniform(-14, 14))):
            q = rng.uniform(0.014, 0.034)
            M.mesh([(-q, 0, -q * 0.4), (q, 0, -q * 0.5), (q * 0.8, 0.004, q * 0.4), (-q * 0.7, 0.004, q * 0.5)], [(3, 2, 1, 0)], "raw_timber", tint=rng.uniform(0.9, 1.05))


def skates():
    """Hung on a nail by their laces, sharpened, waiting for the lake."""
    L = "#a4643a"
    with wall("left", RED), M.at((2.00, 1.80, 0.03)):
        M.tube([(0, 0, -0.03), (0, 0.004, 0.03)], 0.005, "iron", seg=5)
        for s, drop, turn, tip in ((-1, 0.30, 62, 8), (1, 0.36, 84, -12)):
            x = s * 0.052
            M.tube([(0, 0.008, 0.012 + 0.006 * s), (x * 0.5, -drop * 0.45, 0.026), (x, -drop + 0.155, 0.030)], 0.0028, "cloth", seg=4, tint="#e9dcc0", smooth_path=2, caps=False)
            M.tube([(x, -drop + 0.150, 0.030), (x + s * 0.026, -drop + 0.09, 0.052), (x + s * 0.020, -drop + 0.02, 0.060)], 0.0024, "cloth", seg=4, tint="#e9dcc0", smooth_path=2)
            with M.at((x, -drop, 0.034), (tip, turn, 0)):
                boot(L, cuff=dim(L, 0.7), sole="#3a2417")
                for i in range(4):  # lacing
                    M.tube([(-0.013, 0.050 + 0.022 * i, 0.021 - 0.002 * i), (0.013, 0.058 + 0.022 * i, 0.021 - 0.002 * i)], 0.0022, "cloth", seg=3, tint="#e9dcc0", caps=False)
                for z in (-0.028, 0.044):
                    bar(-0.004, 0.004, -0.022, 0.004, z - 0.010, z + 0.010, "tin", bevel=0, skip="t")
                ribbon([(0, -0.024, -0.062), (0, -0.026, 0.0), (0, -0.025, 0.070), (0, -0.016, 0.098), (0, 0.006, 0.114), (0, 0.022, 0.104), (0, 0.020, 0.090)], 0.0045, 0.011, (1, 0, 0), "tin", tint="#c9d2d8")
        snow_cap((0, 0.008, 0.012), 0.022, 0.020, 0.018, power=2, seg=8, droop=0.0)


def laundry():
    """Washed on Tuesday. By Wednesday it could stand up by itself."""
    with wall("right", RED):
        a, b = Vector((-1.86, 2.20, 0.20)), Vector((-0.12, 2.24, 0.20))
        at = lambda t: a.lerp(b, t) - Vector((0, 0.075 * 4 * t * (1 - t), 0))
        M.tube([at(i / 12) for i in range(13)], 0.0045, "cloth", seg=4, tint="#cdbb93", caps=False)

        def peg(p):
            for s in (-1, 1):
                bar(p.x - 0.008, p.x + 0.008, p.y - 0.034, p.y + 0.024, p.z + s * 0.009 - 0.005, p.z + s * 0.009 + 0.005, "raw_timber", bevel=0.002, skip="")

        # long underwear, all in one piece, caught by the frost in mid wave
        c = at(0.60)
        shape = [(-0.045, 0.0), (0.0, -0.022), (0.045, 0.0), (0.125, -0.010), (0.21, -0.055), (0.330, -0.020), (0.352, -0.082), (0.215, -0.135), (0.128, -0.112), (0.118, -0.26), (0.135, -0.36), (0.165, -0.52), (0.215, -0.69), (0.140, -0.715), (0.060, -0.55), (0.004, -0.40),
                 (-0.035, -0.56), (-0.055, -0.725), (-0.130, -0.715), (-0.130, -0.53), (-0.138, -0.36), (-0.118, -0.26), (-0.128, -0.115), (-0.185, -0.205), (-0.265, -0.31), (-0.318, -0.27), (-0.225, -0.10), (-0.125, -0.010)]
        with M.at(tuple(c + Vector((0, -0.004, -0.024))), (5, 6, 0)):
            sawn(shape, 0.048, "cloth", soft=0.016, back=True, tint="#f1e6cc")
            for i in range(5):
                M.lathe([(0.0085, 0), (0.007, 0.004), (0, 0.0045)], (0.002 - 0.002 * i, -0.055 - 0.062 * i, 0.048), "white_gloss", seg=6, rot=(90, 0, 0), tint="#b8392a")
            for p, q in (((0.330, -0.020), (0.352, -0.082)), ((-0.265, -0.31), (-0.318, -0.27)), ((0.215, -0.69), (0.140, -0.715)), ((-0.055, -0.725), (-0.130, -0.715))):  # red cuffs
                p, q = Vector(p), Vector(q)
                n = Vector((q.y - p.y, p.x - q.x)).normalized()
                n = n if n.dot((p + q) / 2 - Vector((0, -0.3))) > 0 else -n
                sawn([tuple(p - n * 0.030), tuple(q - n * 0.030), tuple(q + n * 0.004), tuple(p + n * 0.004)], 0.054, "cloth", at=(0, 0, -0.003), soft=0.014, back=True, tint="#b8392a")
            for x, y, l in ((0.18, -0.705, 0.13), (0.155, -0.712, 0.07), (-0.09, -0.722, 0.16), (-0.112, -0.72, 0.09), (0.349, -0.085, 0.09), (-0.30, -0.30, 0.11)):
                icicle((x, y, 0.024), l, 0.009)
            snow_line((0.13, -0.014, 0.024), (0.205, -0.056, 0.024), (0, 0, 1), 0.036, 0.016, wall=False, lip=0.0)
        for x in (-0.10, 0.10):
            peg(c + Vector((x, 0.004, 0)))
        # and one pair of socks, not quite a pair
        for t, stripe, turn in ((0.26, "#2f6f8f", 4), (0.37, "#b8392a", -5)):
            q = at(t)
            with M.at(tuple(q + Vector((0, 0.002, -0.013))), (4, turn, turn)):
                foot = [(-0.038, 0.0), (0.038, 0.0), (0.036, -0.17), (0.050, -0.215), (0.105, -0.245), (0.112, -0.285), (0.085, -0.305), (0.0, -0.290), (-0.036, -0.245), (-0.040, -0.17)]
                sawn(foot, 0.026, "cloth", soft=0.010, back=True, tint="#ece2cd")
                for y in (-0.020, -0.060, -0.100, -0.140):
                    bar(-0.0405, 0.0400, y - 0.009, y + 0.009, -0.0008, 0.0268, "cloth", bevel=0, skip="tb", tint=stripe)
                icicle((0.095, -0.300, 0.013), 0.08, 0.007)
            peg(q)


def frozen_tap():
    """Somebody forgot to drain it."""
    with wall("left", RED), M.at((1.62, 0.78, 0)):
        M.lathe([(0.030, 0), (0.028, 0.008), (0.012, 0.012), (0.012, 0.055)], (0, 0, 0), "brass", seg=9, rot=(90, 0, 0))
        M.tube([(0, 0, 0.05), (0, 0.004, 0.085), (0, -0.010, 0.112), (0, -0.055, 0.118)], [0.014, 0.018, 0.013, 0.012], "brass", seg=8, smooth_path=2)
        M.cyl(0.006, 0.05, (0, 0.032, 0.080), "brass", seg=6)
        M.tube([(0.028 * math.cos(a), 0.058, 0.080 + 0.028 * math.sin(a)) for a in [2 * math.pi * i / 10 for i in range(11)]], 0.0055, "white_gloss", seg=5, tint="#c22a1e", caps=False)
        M.tube([(-0.028, 0.058, 0.080), (0.028, 0.058, 0.080)], 0.004, "white_gloss", seg=4, tint="#c22a1e")
        snow_cap((0, 0.062, 0.080), 0.036, 0.036, 0.024, power=2, seg=10, droop=0.004)
        icicle((0, -0.052, 0.118), 0.38, 0.021)
        icicle((0.010, -0.05, 0.110), 0.16, 0.012)
        # the hose, stiff as a pretzel, on its hook
        with M.at((0.285, -0.10, 0.03)):
            P = []
            for i in range(43):
                a = math.pi / 2 + 2 * math.pi * i / 12
                k = i / 42
                r = 0.125 + 0.018 * math.sin(i * 1.7) + 0.02 * k
                P.append((r * math.cos(a), 0.045 + (r + 0.035) * math.sin(a), 0.030 + 0.052 * k + 0.008 * math.sin(i * 2.3)))
            M.tube(P + [(P[-1][0] - 0.05, P[-1][1] - 0.12, 0.10), (P[-1][0] - 0.02, P[-1][1] - 0.30, 0.13), (P[-1][0] + 0.10, P[-1][1] - 0.36, 0.17)], 0.0125, "white_gloss", seg=5, tint="#3f7a50", smooth_path=1)
            M.tube([(0, 0.19, -0.01), (0, 0.175, 0.10), (0, 0.205, 0.12)], 0.009, "iron", seg=5)
            snow_line((-0.10, 0.205, 0.05), (0.10, 0.205, 0.05), (0, 0, 1), 0.060, 0.026, wall=False, lip=0.004)
        # the thermometer, by the window where it can be read from indoors
    with wall("left", RED), M.at((1.60, 1.72, 0)):
        h = 0.092 * SIGNS["thermometer"][3] / SIGNS["thermometer"][2]
        bar(-0.056, 0.056, -h / 2 - 0.012, h / 2 + 0.012, 0.0, 0.018, W, bevel=0.004, tint="#f4efe2")
        sign("thermometer", 0.092, (0, 0, 0.0185), "shell_sign")
        bar(-0.070, 0.070, h / 2 + 0.012, h / 2 + 0.024, 0.0, 0.050, W, bevel=0.003)
        snow_line((-0.068, h / 2 + 0.024, 0), (0.068, h / 2 + 0.024, 0), (0, 0, 1), 0.048, 0.042, lip=0.006)


def slide():
    """What came off the bay in the roof, and the sign that saw it coming."""
    with M.at((-3.36, 0, 0.98)):
        snow_on([(-0.20, -0.62), (0.10, -0.70), (0.34, -0.45), (0.38, 0.40), (0.20, 0.62), (-0.10, 0.60), (-0.30, 0.30), (-0.34, -0.25)], lambda p, q: 0.21 + 0.09 * n1(p * 3, q * 2.2) + 0.13 * ease(-0.2, 0.3, p), radius=0.16, grid=0.13, base=-0.03, wob=0.04)
        for x, y, z, a, b, c, r in ((0.10, 0.28, -0.36, 0.19, 0.075, 0.15, (8, 30, -24)), (-0.12, 0.21, 0.12, 0.17, 0.070, 0.13, (-16, 75, 14)), (0.16, 0.33, 0.24, 0.18, 0.080, 0.15, (14, -20, -18)), (-0.27, 0.09, -0.16, 0.12, 0.065, 0.10, (0, 50, -26)),
                                    (-0.24, 0.10, 0.40, 0.10, 0.065, 0.09, (16, 10, 24)), (0.02, 0.16, 0.58, 0.11, 0.070, 0.10, (0, 70, 18)), (0.24, 0.36, -0.06, 0.14, 0.070, 0.12, (0, 12, -30))):
            slab((x, y, z), (a, b, c), r)  # the sheet broke into pieces, as thick as it lay
        for x, y, z, k in ((-0.41, 0.03, 0.10, 0.050), (-0.33, 0.04, -0.52, 0.058), (-0.44, 0.02, -0.12, 0.030), (-0.37, 0.03, 0.55, 0.036), (-0.12, 0.05, 0.72, 0.042), (-0.50, 0.02, 0.30, 0.022)):
            clod((x, y, z), (k * 1.1, k * 0.9, k), (rng.uniform(0, 18), rng.uniform(0, 90), 0))  # and rolled
        # the stake has been knocked askew, and stands in it to the chin
        with M.at((-0.06, 0.18, -0.10), (0, -62, 0)), M.at((0, 0, 0), (0, 0, 13)), M.at((0, 0, 0), (-9, 0, 0)):
            bar(-0.018, 0.018, -0.12, 0.50, -0.018, 0.0, "raw_timber", bevel=0.003, skip="")
            w = 0.27
            h = w * SIGNS["slide"][3] / SIGNS["slide"][2]
            bar(-w / 2 - 0.004, w / 2 + 0.004, 0.36 - h / 2 - 0.004, 0.36 + h / 2 + 0.004, 0.0, 0.010, "tin", bevel=0.002, skip="", tint="#3a3a3c")
            sign("slide", w, (0, 0.36, 0.0105), "shell_sign")
            for y in (0.29, 0.44):
                screw(0, y, 0.0106, 0.006, "tin")
            snow_line((-w / 2, 0.36 + h / 2 + 0.004, 0.003), (w / 2 - 0.05, 0.36 + h / 2 + 0.004, 0.003), (0, 0, 1), 0.016, 0.036, wall=False, lip=0.008)
        # and the shovel is still waiting
        with M.at((0.13, 0.20, 0.44), (-7, -70, 9)):
            M.tube([(0, -0.02, 0), (0, 0.78, 0)], 0.0125, "raw_timber", seg=7, tint="#c98f55")
            M.tube([(-0.05, 0.80, 0), (0.05, 0.80, 0)], 0.0125, "raw_timber", seg=6, tint="#c98f55")
            grid_mesh([[(x, y, 0.016 - 5.0 * x * x + 0.02 * (0.1 - y) ** 2) for x in (-0.115, -0.06, 0, 0.06, 0.115)] for y in (0.13, 0.05, -0.06, -0.16)], "tin", up=(0, 0, 1), tint="#9aa3a8")
            grid_mesh([[(x, y, 0.013 - 5.0 * x * x + 0.02 * (0.1 - y) ** 2) for x in (-0.115, -0.06, 0, 0.06, 0.115)] for y in (0.13, 0.05, -0.06, -0.16)], "tin", up=(0, 0, -1), tint="#9aa3a8")


# ================================================================ the porch


def broom(L=0.95):
    """A bundle of birch twigs on a stick, lying along x."""
    M.tube([(0.0, 0.026, 0), (L * 0.5, 0.030, 0.004), (L, 0.034, 0)], [0.0115, 0.012, 0.0105], "raw_timber", seg=7, tint="#cf9a62")
    for i in range(34):
        a, k = rng.uniform(0, 6.28), rng.random() ** 0.5
        c, q = math.cos(a) * k, math.sin(a) * k
        l = rng.uniform(0.27, 0.36)
        M.tube([(0.05, 0.026 + 0.017 * c, 0.017 * q), (-0.06, 0.028 + 0.030 * c, 0.040 * q), (-l, max(0.004, 0.026 + 0.045 * c), 0.105 * q + rng.uniform(-0.01, 0.01))], [0.0035, 0.0032, 0.0016], "cloth", seg=3, tint=mixc("#6b4630", "#9a7048", rng.random()), caps=False)
    for x in (-0.015, -0.055):
        M.lathe([(0.029, -0.006), (0.032, 0.0), (0.029, 0.006)], (x, 0.027, 0), "cloth", seg=9, rot=(0, 0, 90), tint="#d9b98a")


def boot(tint="#b52a1c", cuff="#f0e6d2", sole="#2a2422"):
    """A small boot, toe toward z."""
    shaft = [(0.0, 0.004), (0.030, 0.004), (0.031, 0.02), (0.029, 0.05), (0.030, 0.10), (0.034, 0.135), (0.036, 0.138), (0.036, 0.146), (0.031, 0.146), (0.028, 0.10), (0, 0.09)]
    M.lathe(shaft, (0, 0, -0.01), "white_gloss", seg=10, tint=[tint] * 5 + [cuff] * 3 + [dim(tint, 0.25)] * 3)
    M.tube([(0, 0.024, -0.030), (0, 0.030, 0.012), (0, 0.027, 0.048), (0, 0.022, 0.070)], [0.024, 0.030, 0.027, 0.014], "white_gloss", seg=9, tint=tint)
    ribbon([(0, 0.004, -0.046), (0, 0.004, 0.0), (0, 0.004, 0.050), (0, 0.006, 0.084)], [0.042, 0.050, 0.054, 0.026], 0.010, (1, 0, 0), "white_gloss", tint=sole)


def porch():
    """A platform and one step before the front door. It is cut off with the
    ground, so it stands on two knees out of the foundation. All of it is the
    part "porch", with its pivot in the hinge of the left leaf (leaves.py): the
    leaf's lower edge has to get past, so either the porch swings out with it,
    as the steps of a doll's house do, or it sinks and comes up again."""
    O = "old_timber"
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
            mould(plank(w - 0.006, 0.040, 0.004), (x0 - rng.uniform(0, 0.012), top - 0.040, z), (x1 + rng.uniform(0, 0.012), top - 0.040, z), (0, 1, 0), O, tint=mixc("#ffffff", "#c8bba8", rng.random()), shade=worn, step=0.16, caps="ab")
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
        # snow, pushed to both ends
        snow_on([(x0 + 0.01, z0 + 0.01), (x0 + 0.27, z0 + 0.01), (x0 + 0.33, z0 + 0.26), (x0 + 0.22, z1 + 0.02), (x0 + 0.01, z1 + 0.02)], lambda p, q: 0.15 + 0.06 * n1(p * 4, q * 4), radius=0.115, grid=0.06, base=top, wob=0.02)
        snow_on([(x1 - 0.17, z0 + 0.01), (x1 - 0.01, z0 + 0.01), (x1 - 0.01, z1 + 0.02), (x1 - 0.20, z1 + 0.02), (x1 - 0.24, z0 + 0.30)], lambda p, q: 0.12 + 0.05 * n1(p * 4, q * 4, 3), radius=0.090, grid=0.055, base=top, wob=0.02)
        snow_cap((s0 + 0.12, 0.226, 2.94), 0.15, 0.115, 0.095, seg=26)
        snow_cap((s1 - 0.10, 0.226, 2.93), 0.12, 0.105, 0.075, seg=24)
        for x, z, k in ((-1.14, 2.42, 0.020), (-1.10, 2.62, 0.015), (-0.42, 2.44, 0.016), (-0.47, 2.70, 0.020), (-0.95, 2.75, 0.011), (-1.02, 2.93, 0.014)):
            clod((x, (top if z < 2.82 else 0.228) + k * 0.6, z), (k, k * 0.75, k * 0.9), (0, x * 300, 0), n=2)
        # a woven mat with a border
        for size, y, t in (((0.56, 0.010, 0.30), 0.005, "#a8472e"), ((0.50, 0.011, 0.24), 0.006, "#c9ab7a")):
            M.box(size, (-0.80, top + y, 2.44), "cloth", tint=t, bevel=0.003, skip="b", rot=(0, 1.5, 0))
        # boot scraper: two iron curls and a blade
        with M.at((-0.375, top, 2.52), (0, 90, 0)):
            for s in (-1, 1):
                M.tube([(s * 0.085, 0.0, 0), (s * 0.085, 0.085, 0), (s * 0.090, 0.125, 0), (s * 0.115, 0.140, 0), (s * 0.130, 0.120, 0), (s * 0.115, 0.106, 0)], [0.008, 0.008, 0.008, 0.007, 0.006, 0.006], "iron", seg=6, smooth_path=2)
                M.cyl(0.018, 0.008, (s * 0.085, 0.004, 0), "iron", seg=8)
            bar(-0.085, 0.085, 0.050, 0.092, -0.003, 0.003, "iron", bevel=0.0, skip="lr")
            snow_line((-0.07, 0.092, 0), (0.07, 0.092, 0), (0, 0, 1), 0.010, 0.012, wall=False, lip=0.003, droop=0.003)
        # small boots: one stands, one gave up
        with M.at((-1.115, top, 2.36), (0, 12, 0)):
            boot()
            snow_cap((0, 0.146, -0.01), 0.032, 0.032, 0.022, power=2, seg=8, droop=0.0)
        with M.at((-1.03, top + 0.030, 2.37), (0, -20, 0)), M.at((0, 0, 0), (0, 0, -88)):
            boot()
        # the broom, dropped where the sweeping ended
        with M.at((-1.02, top + 0.002, 2.68), (0, 9, 0)):
            broom(0.74)
        # a churn, for whoever delivers
        with M.at((-0.235, top + 0.035, 2.64), (0, 40, 1.5)):
            M.lathe([(0, 0), (0.092, 0), (0.096, 0.008), (0.096, 0.016), (0.092, 0.020), (0.092, 0.150), (0.095, 0.154), (0.095, 0.162), (0.091, 0.166), (0.086, 0.190), (0.056, 0.225), (0.052, 0.238), (0.052, 0.262), (0.066, 0.268), (0.068, 0.284), (0.040, 0.296), (0, 0.300)], (0, 0, 0), "tin", seg=20, tint="#c3c8c8")
            for s in (-1, 1):
                M.tube([(s * 0.060, 0.224, 0.0), (s * 0.098, 0.232, 0.0), (s * 0.108, 0.200, 0.0), (s * 0.094, 0.172, 0.0)], 0.006, "tin", seg=5, smooth_path=2, tint="#aab0b0")
            M.tube([(-0.025, 0.296, 0), (-0.02, 0.318, 0), (0.02, 0.318, 0), (0.025, 0.296, 0)], 0.005, "tin", seg=5)
            snow_cap((0, 0.292, 0), 0.066, 0.066, 0.050, power=2, seg=14)
        # what dripped from it
        ice_edge((x0 + 0.03, 0.358, z1 + 0.028), (s0 - 0.02, 0.358, z1 + 0.028), 3, 0.06, 0.22, r=0.013, crust=0.010)
        ice_edge((s0 + 0.03, 0.160, 3.066), (s1 - 0.03, 0.160, 3.066), 17, 0.04, 0.33, r=0.014, power=2.0, crust=0.011)


# ================================================================ a string of warm bulbs


def string_of_lights():
    """From hook to hook along the gable, over the open rooms and round both
    eaves. One bulb is out; everybody knows which one."""
    B, wires = [], []  # every bulb: where its socket hangs; every hook

    def run(hooks, sag, gap=0.30, hook=(0, 0, -1)):
        P = [Vector(h) for h in hooks]
        for a, b in zip(P, P[1:]):
            L = (b - a).length
            dip = sag * (L / 0.95) ** 2 * rng.uniform(0.85, 1.15)
            at = lambda t: a.lerp(b, t) - Vector((0, dip * 4 * t * (1 - t), 0))
            n = max(3, round(L / 0.16))
            M.tube([at(i / n) for i in range(n + 1)], 0.0042, "white_gloss", seg=3, tint="#20302a", caps=False)
            m = max(1, round(L / gap))
            B.extend(at((i + 0.5 + rng.uniform(-0.08, 0.08)) / m) for i in range(m))
        for p in P:
            wires.append((p, Vector(hook)))

    # hooks along the gable, 0.10 below the slope and clear of the bargeboard
    gable = [(*on_roof(s, -0.10), ZF + 0.150) for s in (0.22, 1.12, 2.02, 2.92, 3.80, 4.40)]
    with M.part("bulbs", origin=(0, 6.8, 2.3)):
        run(gable, 0.085, hook=(0, 0, -0.03))
        # over the surfing room, taut, so that it clears the leaves
        front = [(-3.12, 6.785, 2.285), (-2.40, 6.755, 2.278), (-1.65, 6.755, 2.278), (-0.90, 6.755, 2.278), (-0.15, 6.755, 2.278), (0.60, 6.755, 2.278), (1.35, 6.755, 2.278), (2.10, 6.755, 2.278), (2.86, 6.755, 2.278), (3.55, 6.755, 2.278), (4.235, 6.765, 2.278)]
        run([gable[-1], front[0]], 0.05, hook=(0, 0, -0.03))
        run(front, 0.040, hook=(0, 0, -0.03))
        right = [(4.262, 6.62, z) for z in (2.24, 1.36, 0.46, -0.44, -1.34, -2.24)]
        run([front[-1], right[0]], 0.03, hook=(-0.03, 0, 0))
        run(right, 0.085, gap=0.36, hook=(-0.03, 0, 0))
        left = [(OL - 0.045, 6.60, z) for z in (2.16, 1.26, 0.36, -0.54, -1.44, -2.02)]
        run([front[0], left[0]], 0.04, hook=(0.03, 0, 0))
        run(left, 0.085, gap=0.36, hook=(0.03, 0, 0))
        # the spare end by the ridge, with its plug, swinging in the wind
        e = Vector(gable[0])
        M.tube([e, e + Vector((0.05, -0.12, 0.01)), e + Vector((0.03, -0.27, 0.0)), e + Vector((0.055, -0.36, 0.01))], 0.0042, "white_gloss", seg=4, tint="#20302a", smooth_path=2)
        M.lathe([(0, 0), (0.012, 0.004), (0.015, 0.03), (0.006, 0.042), (0, 0.044)], tuple(e + Vector((0.055, -0.40, 0.01))), "white_gloss", seg=7, tint="#20302a")
        dead = min(range(len(B)), key=lambda i: (B[i] - Vector((1.0, 6.72, 2.28))).length)
        for i, p in enumerate(B):
            with M.at(p, (rng.uniform(-7, 7), 0, rng.uniform(-9, 9))):
                M.lathe([(0.0125, -0.020), (0.0125, 0.002), (0.005, 0.008)], (0, 0, 0), "white_gloss", seg=5, tint="#20302a")
                M.lathe([(0, -0.076), (0.013, -0.071), (0.0245, -0.054), (0.0225, -0.036), (0.011, -0.019)], (0, 0, 0), "white_gloss" if i == dead else "bulb", seg=6, tint="#5a4a3a" if i == dead else 1.0)
            if i % 3 == 1 and i != dead:
                M.light("lamp", tuple(p + Vector((0, -0.05, 0.06 if p.z > 2.25 else 0)) + (Vector((0.05, 0, 0)) if p.x > 4.2 else Vector((-0.05, 0, 0)) if p.x < -3.0 and p.z < 2.2 else Vector())), watts=3.0, color="#ffb35c", radius=0.025)
    for p, d in wires:  # the hooks stay with the house
        M.tube([p + d, p, p + Vector((0, 0.010, 0)) - d * 0.25], 0.0035, "iron", seg=4)


# ================================================================ light from the open rooms, and where it drips


def spills():
    """What each open room throws on its frame and the porch, and what the
    leaves, the snow and the trees give back of it: very little, but without
    it the paint has no colour at night."""
    for x0, x1, y0, y1, c in ((-2.55, 2.55, 0.50, 2.70, "#ffc07a"), (-2.85, 3.95, 3.00, 6.60, "#ffbf86"), (-1.5, 1.5, 6.95, 8.55, "#ffc27c")):
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
        M.light("lamp", (x, y, 2.05), watts=25, color=c, kind="AREA", size=(x1 - x0, y1 - y0), look=(x, y, 9))
    for at, size, look, watts in (((0.6, 4.4, 7.5), (8, 8), (0.6, 4.4, 0), 130), ((-8.5, 3.6, 0.6), (6, 6), (0, 3.6, 0), 75), ((9.6, 3.6, 0.6), (6, 6), (0, 3.6, 0), 75)):
        M.light("lamp", at, watts=watts, color="#ffcb96", kind="AREA", size=size, look=look)


def drips(n=12):
    """Of all the icicles, a dozen long ones that are far from each other."""
    left = sorted(TIPS, key=lambda t: -t[0])[:140]
    left = [t for t in left if t[1].z > -1.7]
    chosen = [left[0]]
    while len(chosen) < n:
        far = lambda t: min((t[1] - c[1]).length for c in chosen)
        chosen.append(max(left, key=lambda t: min(far(t), 1.6) * (0.3 + t[0])))
    for i, (_, p) in enumerate(chosen):
        M.anchor(f"drip:{i}", M._m().inverted() @ p)
    M.anchor("spill_lip", (OR + 0.255, 2.935, 0.80))  # where the water leaves the doorstep


# ================================================================ put it together

SECTIONS = [foundation, workshop_walls, surf_walls, attic_walls, windows, high_door, surfboard, tide_staff, back_door, roof_section, gutter, chimney, sweeps_way, vane, flat_roof, frame, pencil_marks, jetty, lantern,
            bench, kick_sled, skis, woodshed, chopping_block, skates, laundry, frozen_tap, slide, porch, string_of_lights, spills, drips]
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


def soft_snow(_build=M.build):
    """The kit keeps every edge sharper than 38 degrees. Snow has none."""
    _build()
    for o in M.objects:
        me, snow = o.data, M.mat_objs["snow"]
        if snow not in list(me.materials):
            continue
        mat, corners = np.empty((2, len(me.polygons)), np.int32)
        me.polygons.foreach_get("material_index", mat)
        me.polygons.foreach_get("loop_total", corners)
        edge = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("edge_index", edge)
        sharp, other = np.zeros((2, len(me.edges)), bool)
        me.edges.foreach_get("use_edge_sharp", sharp)
        other[edge[np.repeat(mat != list(me.materials).index(snow), corners)]] = True
        me.edges.foreach_set("use_edge_sharp", sharp & other)


def whole_snow():
    """The kit cuts a lump of snow into five pieces of light map. Here each is
    laid out in one, with as many dots to the metre as everything else."""
    for o in [o for o in M.objects if o["baked"] and o.name in WHOLE]:
        me, known = o.data, WHOLE[o.name]
        light, n = me.uv_layers["Light"].uv, len(me.loops)
        uv, vert = np.empty(2 * n, np.float32), np.empty(n, np.int32)
        light.foreach_get("vector", uv)
        me.loops.foreach_get("vertex_index", vert)
        uv = uv.reshape(-1, 2)
        at = np.full((len(me.vertices), 2), np.nan)
        at[list(known)] = list(known.values())
        ours = ~np.isnan(at[vert, 0])
        start, corners = np.empty((2, len(me.polygons)), np.int32)
        area = np.empty(len(me.polygons), np.float32)
        me.polygons.foreach_get("loop_start", start)
        me.polygons.foreach_get("loop_total", corners)
        me.polygons.foreach_get("area", area)
        after = np.arange(1, n + 1)
        after[start + corners - 1] = start
        on_map = np.abs(np.add.reduceat(uv[:, 0] * uv[after, 1] - uv[after, 0] * uv[:, 1], start)) / 2
        rest = ~ours[start]
        uv[ours] = at[vert[ours]] * math.sqrt(on_map[rest].sum() / area[rest].sum())
        light.foreach_set("vector", uv.ravel())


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
    whole_snow()
    no_slivers()
    return True


def travel_light(_export=M.export):
    """The sheet under the tiles has done its work when the light is baked."""
    M.parts.pop("hidden", None)
    for o in [o for o in M.objects if o.name == "hidden"]:
        M.objects.remove(o)
        bpy.data.objects.remove(o)
    _export()


M.build, M._light_uvs, M.export = soft_snow, lay_out, travel_light
one_pot()
M.finish()
