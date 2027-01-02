import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from kit import *

M = Module("attic")

# The attic: the next room, half built, and the crane that feeds it.
#
# Whoever builds here is out on the little roof in his vest, waving in the next
# crate. The other one is on a break: she lies on a towel with a book, where the
# sun comes in. The coffee is still warm. On the left the room is nearly a room:
# boards, a chimney of new brick, five wallpapers to choose between, twelve
# colours tried on the wall. To the right it stops being one: open joists, open
# studs, open sky. There the low sun falls in and lays the shadow of every rafter
# over the floor, and there the garden comes in, life-size: a birch leaf that does
# for a carpet, a feather as tall as a palm. A swallow has walked in and has seen
# the bun. Her two sit in the nest under the ridge and have seen it as well.
#
# Pictures: attic_papers.webp is one sheet with everything printed (wallpapers,
# the plan, labels, end grain), attic_sign.webp the painted planks of the sign,
# attic_wood.webp spruce three weeks out of the sawmill.

import mathutils.noise as mn
import pegs
from surf_light import better_light

R = M.rng
uni = R.uniform

# ---------------------------------------------------------------- the numbers

FLOOR, KNEE, RIDGE = 6.85, 2.7, 10.15
RISE, RUN = 3.0, 3.35                       # the roof: ridge to eaves
PITCH = math.atan2(RISE, RUN)
CO, SI = math.cos(PITCH), math.sin(PITCH)
RAFTERS = [-2.15 + i * 0.6086 for i in range(8)]   # the last is the front gable
DEEP = 0.13                                 # a rafter's height
JOISTS = [0.36, 0.90, 1.44, 1.98, 2.52]     # in the half with no floor yet
SUB = 6.70                                  # the rough boards between the joists


def roof_y(x):
    return RIDGE - abs(x) * RISE / RUN


def sn(x, y):
    """House x, y to (down the slope from the ridge, out of the roof)."""
    return x * CO - (y - RIDGE) * SI, x * SI + (y - RIDGE) * CO


# ---------------------------------------------------------------- the surfaces

WOOD = M.material("attic_wood", c="attic_wood", n="attic_wood_n", color="#eeddbf", rough=1.0, tile=(0.55, 1.1))      # the sun has been at it
PAPER = M.material("attic_papers", c="attic_papers", n="plaster", rough=0.95)
SIGN = M.material("attic_sign", c="attic_sign", n="plaster", rough=0.8)
SHADE = M.material("attic_shade", c="weave", n="weave", color="#e8806a", emit="#ff9252", gain=0.55, wake=False)
# the page's metals show what they reflect, and facing the viewer that is the
# dark side of the garden: a saw that hangs there has to have a colour of its own
STEELY = M.material("attic_steel", c="metal", n="metal", rough=0.9)
PAINT, METAL, CLOTH, LIME = "white_gloss", "tin", "cloth", "plaster"

# everything else is a tint, and tints are free. They look pale here: the light
# is warm, and the page's film deepens it
IRON, STEEL, ZINC, BRASS = "#3d3d42", "#c4c7cb", "#a7abb0", "#cf9a3e"
HONEY, USED, WALNUT = "#f3e6d0", "#cdb493", "#7a5a42"
OILED = "#dfc096"                            # the floor, and the sun shows on it
ROPE, SAWDUST = "#d6bd94", "#f2cb88"
YELLOW, RED, GREEN, BLUE, INK, ORANGE = "#ffe566", "#cb4f38", "#3f7a64", "#4a78a8", "#1d1b1c", "#e07c42"
BARE, SKIN = "#fffaf4", "#e8c08c"            # people: the wood itself, and the same colour in paint
CREAM, KRAFT, CLAY = "#f4ead6", "#d3b88c", "#e09a74"

COLOURS = ["#e0674a", "#e9a93a", "#f1dcae", "#8fae7a", "#2f7d78", "#23446f",
           "#7c4a78", "#e8a1a0", "#5b9cc0", "#3b3a3d", "#c7d6c4", "#b5402c"]


def region(x, y, w, h, W=1024, H=1024, inset=1.0):
    """A rectangle of a picture in pixels, as u0, v0, u1, v1."""
    return (x + inset) / W, 1 - (y + h - inset) / H, (x + w - inset) / W, 1 - (y + inset) / H


WALLPAPERS = [region(i * 160, 0, 160, 640) for i in range(5)]
GRAINS = [region(806, 6, 104, 104), region(914, 6, 104, 104), region(806, 114, 104, 104)]
RED_END = region(914, 114, 104, 104)
BAG, DRAWING, PLAN = region(806, 226, 212, 290), region(806, 524, 150, 116), region(4, 648, 564, 372)
CARPET, CALENDAR, TAG = region(576, 648, 180, 200), region(764, 648, 120, 160), region(892, 648, 126, 80)
NEWS, TAPE, RULE = region(576, 912, 260, 108), region(576, 856, 442, 24), region(576, 884, 442, 20)
WOOL = region(842, 912, 178, 108, inset=2)
SIGN_TOP, SIGN_LOW = region(0, 0, 819, 241, 1024, 512), region(0, 254, 1024, 251, 1024, 512)
STENCIL = region(828, 0, 196, 241, 1024, 512)

# ---------------------------------------------------------------- frames


@contextlib.contextmanager
def frame(matrix):
    M.stack.append(M.stack[-1] @ matrix)
    try:
        yield
    finally:
        M.stack.pop()


@contextlib.contextmanager
def along(a, b, up=(0, 1, 0)):
    """Halfway between two points, z pointing from a to b. Gives the length."""
    a, b = Vector(a), Vector(b)
    z = (b - a).normalized()
    x = Vector(up).cross(z)
    x = x.normalized() if x.length > 1e-5 else Vector((1, 0, 0))
    m = Matrix((x, z.cross(x), z)).transposed().to_4x4()
    m.translation = (a + b) / 2
    with frame(m):
        yield (b - a).length


@contextlib.contextmanager
def slope(side):
    """Lying on the roof: x runs down from the ridge, y points out of the roof."""
    with M.at((0, RIDGE, 0), scale=(side, 1, 1)):
        with M.at(rot=(0, 0, -math.degrees(PITCH))):
            yield


# ---------------------------------------------------------------- for the light map
# The bake has about one pixel to a centimetre here. A surface nobody sees takes
# pixels from one that somebody does, and a thing smaller than a pixel turns
# black. So the first are left out, and the second go to a part of their own that
# is lit live by the browser.

with M.part("loose", baked=False):
    pass


def loose():
    """For small things that lie still: nails, shavings, cord, crumbs. In a part
    that moves they stay where they are."""
    return M.part("loose") if M._part.name == "static" else contextlib.nullcontext()


@contextlib.contextmanager
def laid_close(sides):
    """Boards that touch one another: their sides are left out."""
    box = M.box
    M.box = lambda size, at, mat, skip="", **k: box(size, at, mat, skip=skip + sides, **k)
    try:
        yield
    finally:
        del M.box


# ---------------------------------------------------------------- shapes the kit does not have


def tube(pts, r, mat, seg=6, tint=None, smooth_path=0, caps=True):
    """M.tube, turned right side out: the kit's comes with its faces looking
    inward, which the bake would paint black. Checked by volume, so this stays
    right if the kit is mended."""
    if M._part.name == "static" and max(r if isinstance(r, list) else [r]) < 0.0075:
        with M.part("loose"):
            return tube(pts, r, mat, seg, tint, smooth_path, caps)
    p = M._part
    n = len(p.faces)
    M.tube(pts, r, mat, seg=seg, tint=tint, smooth_path=smooth_path, caps=caps)
    o, vol = p.verts[p.faces[n][0]].copy(), 0.0
    for f in p.faces[n:]:
        a = p.verts[f[0]] - o
        vol += sum(a.dot((p.verts[f[i]] - o).cross(p.verts[f[i + 1]] - o)) for i in range(1, len(f) - 1))
    if vol < 0:
        for i in range(n, len(p.faces)):
            p.faces[i], p.uvs[i], p.tints[i] = p.faces[i][::-1], p.uvs[i][::-1], p.tints[i][::-1]


def leaf(fn, nu, nv, mat, tint=None, back=None, gap=0.0006, rolled=False):
    """M.sheet for thin things seen from both sides. The two sides lie so close
    that nobody sees between them. `back` gives the other side its own colour.
    `rolled` ties them together with one stitch: the bench turns every closed
    skin that faces inwards, and the inside of a curl would pass for one."""
    g = [[Vector(fn(i / nu, j / nv)) for i in range(nu + 1)] for j in range(nv + 1)]
    tu, tv = TILE.get(M.specs[mat].get("c"), (1.0, 1.0))
    lu = sum((g[nv // 2][i + 1] - g[nv // 2][i]).length for i in range(nu)) / tu
    lv = sum((g[j + 1][nu // 2] - g[j][nu // 2]).length for j in range(nv)) / tv
    w, V, B = nu + 1, [], []
    for j in range(nv + 1):
        for i in range(nu + 1):
            n = (g[j][min(i + 1, nu)] - g[j][max(i - 1, 0)]).cross(g[min(j + 1, nv)][i] - g[max(j - 1, 0)][i])
            V.append(g[j][i])
            B.append(g[j][i] - (n.normalized() if n.length > 1e-12 else Vector((0, 0, 1))) * gap)
    # in triangles, so that both sides fold along the same diagonals
    F = [t for j in range(nv) for i in range(nu) for a in (j * w + i,) for t in ((a, a + 1, a + w + 1), (a, a + w + 1, a + w))]
    U = [[(k % w / nu * lu, k // w / nv * lv) for k in f] for f in F]
    ts = [[t(i / nu, j / nv) for j in range(nv + 1) for i in range(nu + 1)] if callable(t) else t for t in (tint, back or tint)]
    M.mesh(V, F, mat, uvs=U, tint=ts[0], smooth=True)
    M.mesh(B, [f[::-1] for f in F], mat, uvs=[u[::-1] for u in U], tint=ts[1], smooth=True)
    if rolled:
        M.mesh([V[0], V[1], B[0]], [(0, 2, 1)], mat, tint=tint if not callable(tint) else None)


def loop(pts, r, mat, seg=5, tint=None):
    """A closed ring of wire lying in its own x-y plane."""
    n, verts, faces = len(pts), [], []
    for i, (x, y) in enumerate(pts):
        a, b = pts[i - 1], pts[(i + 1) % n]
        t = Vector((b[0] - a[0], b[1] - a[1])).normalized()
        for j in range(seg):
            k = 2 * math.pi * j / seg
            verts.append((x + t.y * math.cos(k) * r, y - t.x * math.cos(k) * r, math.sin(k) * r))
    for i in range(n):
        q = (i + 1) % n
        for j in range(seg):
            k = (j + 1) % seg
            faces.append((i * seg + j, q * seg + j, q * seg + k, i * seg + k))
    M.mesh(verts, faces, mat, tint=tint, smooth=True)


def ellipse(a, b, n=12, turn=0.0):
    return [(math.cos(turn + i * 2 * math.pi / n) * a, math.sin(turn + i * 2 * math.pi / n) * b) for i in range(n)]


def chain(a, b, link=0.030, r=0.0028, tint=IRON):
    with along(a, b) as L:
        n = max(1, round(L / (link * 0.78)))
        for i in range(n):
            with M.at((0, 0, -L / 2 + (i + 0.5) * L / n), (90, 0, 90 * (i % 2) + 20)):
                loop(ellipse(link * 0.34, link * 0.56, 10), r, METAL, seg=5, tint=tint)


def prism(poly, z0, z1, mat, bevel=0.003, tint=None, grain="x", smooth=False, vary=0.0, skip=""):
    """An outline in x-y (counter-clockwise) pulled from z0 to z1, edges eased.
    skip: as in M.box."""
    bm = bmesh.new()
    lo = [bm.verts.new((x, y, z0)) for x, y in poly]
    hi = [bm.verts.new((x, y, z1)) for x, y in poly]
    n = len(poly)
    bm.faces.new(hi)
    bm.faces.new(lo[::-1])
    for i in range(n):
        bm.faces.new((lo[i], lo[(i + 1) % n], hi[(i + 1) % n], hi[i]))
    if bevel:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, profile=0.5, affect="EDGES", clamp_overlap=True)
    bm.normal_update()
    bm.verts.index_update()
    way = {"k": Vector((0, 0, -1)), "f": Vector((0, 0, 1)), "t": Vector((0, 1, 0)), "b": Vector((0, -1, 0))}
    faces = [[v.index for v in f.verts] for f in bm.faces if not any(f.normal.dot(way[s]) > 0.98 for s in skip)]
    verts = [v.co.copy() for v in bm.verts]
    bm.free()
    t = tint_of(tint)
    if vary:
        k = 1 + uni(-vary, vary)
        t = tuple(min(1.0, c * k) for c in t)
    M.mesh(verts, faces, mat, tint=t, grain=grain, smooth=smooth)


def ring_prism(outer, inner, z0, z1, mat, tint=None):
    """A flat shape with one hole: outer and inner outline, point for point."""
    n = len(outer)
    v = [(x, y, z) for z in (z0, z1) for q in (outer, inner) for x, y in q]
    O0, I0, O1, I1 = 0, n, 2 * n, 3 * n
    f = []
    for i in range(n):
        k = (i + 1) % n
        f += [(O1 + i, O1 + k, I1 + k, I1 + i), (O0 + k, O0 + i, I0 + i, I0 + k), (O0 + i, O0 + k, O1 + k, O1 + i), (I0 + k, I0 + i, I1 + i, I1 + k)]
    M.mesh(v, f, mat, tint=tint)


def turned(profile, at, mat, paint, seg=22, rot=(0, 0, 0)):
    """Lathe work painted by hand: paint(y, angle) tints it; angle 0 faces z."""
    verts, tints = [], []
    for r, y in profile:
        for j in range(seg):
            a = 2 * math.pi * j / seg
            verts.append((math.sin(a) * r, y, math.cos(a) * r))
            tints.append(tint_of(paint(y, (math.degrees(a) + 180) % 360 - 180)))
    faces = []
    for i in range(len(profile) - 1):
        for j in range(seg):
            k = (j + 1) % seg
            q = (i * seg + j, i * seg + k, (i + 1) * seg + k, (i + 1) * seg + j)
            if profile[i][0] < 1e-6:
                q = (q[0], q[2], q[3])
            elif profile[i + 1][0] < 1e-6:
                q = (q[0], q[1], q[3])
            faces.append(q)
    with M.at(at, rot):
        M.mesh(verts, faces, mat, tint=tints, smooth=True)


def wood_ball(r, at, tint, seg=26, rings=18, squash=1.0, cut=(0.36, 0.62)):
    """A ball turned from one block: from the front one sees the grain of a
    plank, not a pattern wrapped round it."""
    V, T, F = [], [], []
    for i in range(rings + 1):
        b = math.pi * i / rings
        for j in range(seg):
            a = 2 * math.pi * j / seg
            p = (math.sin(b) * math.sin(a) * r, -math.cos(b) * r * squash, math.sin(b) * math.cos(a) * r)
            V.append(p)
            T.append((cut[0] + p[0] * 0.9, cut[1] + p[1] * 0.45))
    for i in range(rings):
        for j in range(seg):
            k = (j + 1) % seg
            q = (i * seg + j, i * seg + k, (i + 1) * seg + k, (i + 1) * seg + j)
            F.append(q if 0 < i < rings - 1 else ((q[0], q[2], q[3]) if i == 0 else (q[0], q[1], q[3])))
    with M.at(at):
        M.mesh(V, F, WOOD, uvs=[[T[k] for k in f] for f in F], tint=tint, smooth=True, jitter=False)


def dot_on(R0, direction, angle, mat, tint, n=10):
    """A round spot of paint on a ball of radius R0: an eye, a cheek."""
    d = Vector(direction).normalized()
    u = d.orthogonal().normalized()
    w = d.cross(u)
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    v = [d * R0] + [(d * c + (u * math.cos(k * 2 * math.pi / n) + w * math.sin(k * 2 * math.pi / n)) * s) * R0 for k in range(n)]
    M.mesh(v, [(0, 1 + k, 1 + (k + 1) % n) for k in range(n)], mat, tint=tint, smooth=True)


def printed(w, h, reg, at=(0, 0, 0), rot=(0, 0, 0), mat=PAPER, tint=None, curl=0.0, nu=1, nv=1, back=False):
    """A flat print facing z; curl lifts its free lower edge."""
    u0, v0, u1, v1 = reg
    with M.at(at, rot):
        M.sheet(lambda s, t: ((s - 0.5) * w, (t - 0.5) * h, curl * (1 - t) ** 2.2 + curl * 0.35 * (2 * s - 1) ** 2 * (1 - t)),
                nu, nv if not curl else max(nv, 5), mat, tint=tint, two_sided=back,
                uv=lambda s, t: (u0 + (u1 - u0) * s, v0 + (v1 - v0) * t))


def end_grain(w, h, red=False):
    """The sawn end of a timber, facing z. The mill dips some of them in red."""
    u0, v0, u1, v1 = RED_END if red else R.choice(GRAINS)
    su, sv = min(1, w / 0.17), min(1, h / 0.17)
    a, b = R.random() * (1 - su), R.random() * (1 - sv)
    U, V = (u0 + (u1 - u0) * a, u0 + (u1 - u0) * (a + su)), (v0 + (v1 - v0) * b, v0 + (v1 - v0) * (b + sv))
    x, y = w / 2, h / 2
    M.mesh([(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0)], [(0, 1, 2, 3)], PAPER, uvs=[[(U[0], V[0]), (U[1], V[0]), (U[1], V[1]), (U[0], V[1])]])


TURN = {"f": (0, 0, 0), "k": (0, 180, 0), "r": (0, 90, 0), "l": (0, -90, 0), "t": (-90, 0, 0), "b": (90, 0, 0)}


def timber(size, at, rot=(0, 0, 0), ends="", red="", tint=None, vary=0.05, bevel=0.004, skip="", grain=None):
    """M.box in fresh wood; the faces named in `ends` show their rings."""
    w, h, d = size
    t = tint_of(tint)
    k = 1 - uni(0, 2 * vary)
    M.box(size, at, WOOD, rot, bevel=bevel, tint=tuple(c * k for c in t), skip=skip + ends, grain=grain)
    b = min(bevel, min(size) * 0.45)
    with M.at(at, rot):
        for e in ends:
            fw, fh, off = {"f": (w, h, d), "k": (w, h, d), "r": (d, h, w), "l": (d, h, w), "t": (w, d, h), "b": (w, d, h)}[e]
            with M.at(rot=TURN[e]):
                with M.at((0, 0, off / 2)):
                    end_grain(fw - 2 * b, fh - 2 * b, e in red)


def stick(a, b, w, h, up=(0, 1, 0), roll=0, **k):
    """A timber from a to b, w by h."""
    with along(a, b, up) as L:
        with M.at(rot=(0, 0, roll)):
            timber((w, h, L), (0, 0, 0), grain="z", **k)


FACING = {"t": ((0, 0, 1), (1, 0, 0), (0, 1, 0)), "b": ((1, 0, 0), (0, 0, 1), (0, -1, 0)), "f": ((1, 0, 0), (0, 1, 0), (0, 0, 1)),
          "r": ((0, 1, 0), (0, 0, 1), (1, 0, 0)), "l": ((0, 0, 1), (0, 1, 0), (-1, 0, 0))}


def nails(spots, facing="t", r=0.0036, tint="#55524f"):
    """Nail heads, one small face each, all in one go."""
    u, w, n = (Vector(q) for q in FACING[facing])
    verts, faces = [], []
    for s in spots:
        faces.append(tuple(range(len(verts), len(verts) + 6)))
        c = Vector(s) + n * 0.0009
        verts += [c + (u * math.cos(k * math.pi / 3) + w * math.sin(k * math.pi / 3)) * r for k in range(6)]
    if faces:
        with loose():
            M.mesh(verts, faces, METAL, tint=tint)


def bolt(at, axis=(0, 0, 1), r=0.013, tint=IRON):
    """A washer and a six-sided nut."""
    a = Vector(at)
    with along(a, a + Vector(axis)):
        with M.at((0, 0, -0.5), (90, 0, 0)):
            M.cyl(r * 1.55, 0.004, (0, 0.002, 0), METAL, seg=12, tint=tint)
            M.cyl(r, 0.012, (0, 0.009, 0), METAL, seg=6, tint=tint)


def noise(x, z, f=1.0, k=0.0):
    return mn.noise(Vector((x * f + 3.1 * k, 7.7 * k, z * f)))


def ground(fn, x0, x1, nx, z0, z1, nz, mat, tint=None, keep=lambda x, z, y: True):
    """A surface y = fn(x, z) over a grid; keep() leaves out what lies under."""
    xs, zs = [x0 + (x1 - x0) * i / nx for i in range(nx + 1)], [z0 + (z1 - z0) * i / nz for i in range(nz + 1)]
    P = [(x, fn(x, z), z) for z in zs for x in xs]
    ok = [keep(*[p[0], p[2], p[1]]) for p in P]
    used, faces = {}, []
    for j in range(nz):
        for i in range(nx):
            q = (j * (nx + 1) + i, (j + 1) * (nx + 1) + i, (j + 1) * (nx + 1) + i + 1, j * (nx + 1) + i + 1)
            if any(ok[k] for k in q):
                faces.append(tuple(used.setdefault(k, len(used)) for k in q))
    V = [None] * len(used)
    for k, i in used.items():
        V[i] = P[k]
    tu, tv = TILE[M.specs[mat]["c"]]
    tints = [tint(*v) for v in V] if callable(tint) else tint
    M.mesh(V, faces, mat, tint=tints, smooth=True, uvs=[[(V[k][0] / tu, V[k][2] / tv) for k in f] for f in faces])


def heap(x, z, r, h, y=FLOOR, stretch=1.0, k=0.0, turn=0.0, seg=26, rings=7):
    """Sawdust, poured. Its foot ends just above what it lies on: a rim that
    goes down into the floor bakes black."""
    V, F = [(0, h, 0)], []
    for i in range(1, rings + 1):
        q = i / rings
        for j in range(seg):
            c, d = math.cos(2 * math.pi * j / seg), math.sin(2 * math.pi * j / seg)
            f = r * q * (1 + 0.34 * noise(c, d, 1.2, k) + 0.20 * q * noise(c, d, 4.0, k + 3))
            V.append((c * f, 0.0016 + h * (1 - q) ** 1.3 * (1 + 0.5 * noise(c * f, d * f, 9, k)), d * f * stretch))
            o, p = 1 + (i - 1) * seg + j, 1 + (i - 1) * seg + (j + 1) % seg
            F.append((0, p, o) if i == 1 else (o - seg, p - seg, p, o))
    dust = [tuple(q * (0.93 + 0.12 * noise(v[0], v[2], 24, k)) for q in srgb(SAWDUST)) for v in V]
    with M.at((x, y, z), (0, turn, 0)):
        M.mesh(V, F, LIME, tint=dust, smooth=True)


def flecks(x, z, r, n, y=FLOOR, stretch=1.0, turn=0.0, size=0.0050):
    """What the saw has thrown further: loose grains, thinner the further out."""
    V, F, T = [], [], []
    for _ in range(n):
        a, d = uni(0, 2 * math.pi), abs(R.gauss(0, 0.5)) * r
        c, w, q = Vector((math.cos(a) * d, uni(0.0014, 0.0030), math.sin(a) * d * stretch)), size * uni(0.5, 1.5), uni(0, math.pi)
        u, v = Vector((math.cos(q), uni(-0.25, 0.25), math.sin(q))) * w, Vector((math.sin(q), uni(-0.25, 0.25), -math.cos(q))) * w * uni(0.4, 0.9)
        k = len(V)
        V += [c + u, c + v, c - u, c - v]
        F.append((k, k + 1, k + 2, k + 3))
        T += [uni(0.80, 1.0)] * 4
    with loose(), M.at((x, y, z), (0, turn, 0)):
        M.mesh(V, F, LIME, tint=[tuple(c * t for c in srgb(SAWDUST)) for t in T])


# ---------------------------------------------------------------- the floor
# Boards on the left, laid from the wall outward and stopped where the last one
# ran out. To the right one looks between the joists: rough boards, sawdust.

BOARD = 4.4 / 31


def floor_end(z):
    """Where the finished floor stops, on the middle of a joist."""
    i = int((2.2 - z) / BOARD)
    steps = [0, 0, 1, 0, 1, 0, 0, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 2, 2, 2, 1, 2, 1, 0, 1, 0, 1, 1, 0, 1]
    return JOISTS[steps[min(i, 30)]]


def floor():
    hidden = [-2.34, -1.80, -1.26, -0.72, -0.18] + JOISTS
    heads = []
    for i in range(31):
        z = 2.2 - BOARD * (i + 0.5)
        x, end = -2.76, floor_end(z)
        while x < end - 0.01:
            stops = [j for j in hidden if x + 0.9 < j <= min(end, x + 2.8)]
            nxt = R.choice(stops) if stops and end - x > 2.2 else end
            timber((nxt - x - 0.0015, 0.025, BOARD), ((x + nxt) / 2, FLOOR - 0.0125 + uni(-0.0012, 0.0008), z), tint=OILED, vary=0.09, bevel=0.003,
                   skip="b" if nxt == end else "bk" if i == 0 else "bfk", ends="r" if nxt == end else "")
            heads += [(j + uni(-0.006, 0.006), FLOOR, z + s) for j in hidden if x < j <= nxt + 0.01 for s in (-0.045, 0.045) if j > -2.7]
            x = nxt
    nails([(x - 0.012, y + 0.0004, z) for x, y, z in heads])
    # the slab's edge, finished to the left ...
    for y, h, end in ((6.7825, 0.083, 0.325), (6.6955, 0.083, 0.31)):
        timber((end + 2.76, h, 0.022), ((end - 2.76) / 2, y, 2.189), ends="r", bevel=0.003)
    nails([(x, y, 2.2) for x in hidden[:5] for y in (6.76, 6.805, 6.672, 6.718)], "f")
    # ... and to the right the joists themselves
    for i, x in enumerate(JOISTS):
        timber((0.07, FLOOR - 0.025 - 6.668, 4.37), (x, (FLOOR - 0.025 + 6.668) / 2, -0.005), ends="f", red="f" if i in (1, 4) else "", skip="bk")
    timber((2.43, 0.034, 0.03), (1.545, 6.668, 2.163), bevel=0.003, skip="kb")
    with laid_close("lrfk"):        # and between them rough boards, where the sawdust leaves them bare
        for i, z0 in enumerate((1.86, 0.24, -2.2, -2.2, -2.2)):
            M.boards("xz", JOISTS[i] + 0.035, (JOISTS + [2.835])[i + 1] - 0.035, z0, 2.17, SUB, WOOD, width=0.15, thick=0.016, run="u", gap=0.0, vary=0.09, tint="#d5b990")


floor()


def loose_board(a, b, w=0.142, y=None, tip=0.0, **k):
    """One that lies where someone needed to walk."""
    (x0, z0), (x1, z1) = a, b
    y = FLOOR - 0.0125 if y is None else y
    stick((x0, y, z0), (x1, y + tip, z1), w, 0.025, ends="fk", tint=k.pop("tint", HONEY), bevel=0.003, **k)


loose_board((0.86, -1.98), (2.60, -1.93))          # the window stands on it
loose_board((0.96, 0.745), (2.33, 0.76))           # the lamp stands on these two
loose_board((0.48, 1.405), (2.20, 1.34), w=0.16)   # and the cable drum on this one
loose_board((0.94, -0.86), (2.30, -1.12), y=FLOOR + 0.001)

# sawdust between the joists keeps the room below warm: two bays are filled


def fill(x0, x1, z0, z1, top, k):
    def f(x, z):
        e = min(1.0, (z - z0 + 0.02) * 9 if z0 > -2.1 else 1.0, (z1 - z) * 3.2)
        return SUB + (top + 0.018 * noise(x, z, 7, k) + 0.012 * noise(x, z, 19, k)) * max(0.0, e) ** 0.7 - 0.002
    ground(f, x0 + 0.035, x1 - 0.035, 9, z0, z1, round((z1 - z0) / 0.055), LIME, keep=lambda x, z, y: y > SUB,
           tint=lambda x, y, z: tuple(c * (0.86 + 0.22 * noise(x, z, 24, k)) for c in srgb(SAWDUST)))


fill(JOISTS[0], JOISTS[1], -2.2, 1.95, 0.088, 1)
fill(JOISTS[1], JOISTS[2], -2.2, 0.35, 0.075, 2)

# ---------------------------------------------------------------- the roof


def rafter(z, w=0.05, deep=DEEP, x0=0.03, x1=3.30, tint=None, skip=""):
    """One rafter in slope() coordinates, plumb-cut at the ridge and the eaves."""
    top, low = -0.026, -0.026 - deep
    cut = lambda x, n: ((x - n * SI) / CO, n)
    y_soffit = roof_y(x1) - 0.115
    x_soffit = (RIDGE + low / CO - y_soffit) * RUN / RISE
    poly = [cut(x0, low), sn(x_soffit, y_soffit), sn(x1, y_soffit), cut(x1, top), cut(x0, top)]
    prism(poly, z - w / 2, z + w / 2, WOOD, bevel=0.004, tint=tint, vary=0.05, skip=skip)


def roof():
    # the ridge beam, and purlins that carry the middle of the rafters
    timber((0.056, 0.24, 4.38), (0, 9.965, 0), ends="f", skip="k", red="f")
    for side in (-1, 1):
        timber((0.09, 0.145, 4.36), (side * 1.02, 8.94, 0), ends="f", skip="k")
    for i, z in enumerate(RAFTERS):
        front = i == 7
        for side in (-1, 1):
            with slope(side):
                if side < 0 and i == 0:   # the chimney stands in its way
                    s0, s1 = 1.36, 2.70
                    for a, b in ((0.18, s0), (s1, 4.45)):
                        timber((b - a, DEEP, 0.05), ((a + b) / 2, -0.026 - DEEP / 2, z))
                    for s in (s0 + 0.025, s1 - 0.025):
                        timber((0.05, DEEP, 0.5586), (s, -0.026 - DEEP / 2, z + 0.3043), grain="z")
                else:
                    rafter(z, deep=0.105 if front else DEEP, skip="t" if side < 0 else "")
        # collar ties, nailed to the rafters' sides
        y0, y1 = 9.40, 9.505
        a, b = (RIDGE - y0) * RUN / RISE - 0.05, (RIDGE - y1) * RUN / RISE - 0.05
        dz = -0.047 if front else 0.047
        prism([(-a, y0), (a, y0), (b, y1), (-b, y1)], z + dz - 0.021, z + dz + 0.021, WOOD, bevel=0.004, vary=0.06)
        nails([(sx * (y0 + 0.05 - RIDGE) * RUN / RISE + sx * (0.12 + 0.03 * q), y0 + 0.035 + 0.034 * q, z + dz + 0.021) for sx in (-1, 1) for q in (0, 1)], "f")

    # left: closed. No gaps, or the sun would draw lines on the floor
    with slope(-1), laid_close("lr"):
        M.boards("xz", 0.03, 4.44, -2.2, 2.2, -0.0245, WOOD, width=0.135, thick=0.022, gap=0.0, run="v", face=-1, vary=0.07, lengths=2.6,
                 holes=[(1.50, 2.53, -2.2, -1.75)])
    # its knee wall, boarded along
    with laid_close("tbk"):
        M.boards("zy", -2.2, 2.2, FLOOR, 7.70, -KNEE, WOOD, width=0.122, thick=0.02, gap=0.0, run="u", lengths=1.9, vary=0.07)
    # right: posts and a plate, and the weather
    for z in RAFTERS:
        timber((0.056, 0.565, 0.05), (KNEE + 0.028, 7.1525, z), skip="b")
    timber((0.056, 0.05, 4.36), (KNEE + 0.028, 7.46, 0), ends="f")
    timber((0.056, 0.045, 4.36), (KNEE + 0.028, 6.8475, 0), ends="f")


roof()

# the right slope: battens, first boards, underlay, tiles

BATTENS = [0.40 + 0.33 * i for i in range(12)] + [4.33]


def open_slope():
    heads, runs = [], []
    # by the ridge the boarding has begun and the battens are still missing here
    # and there; the lowest ones are in two lengths, the back ones over the felt
    odd = {0: [(-2.18, 2.18)], 1: [(0.55, 2.18)], 2: [(-0.98, 1.62)], 3: [(-2.18, -1.60), (-0.92, 2.18)], 4: [(-2.18, 1.05)]}
    for i, s in enumerate(BATTENS):
        for a, b in odd.get(i, [(-2.18, 2.18)] if s < 3.0 else [(-2.18, uni(-0.62, -0.54)), (-0.31, 2.18)]):
            runs.append((s + uni(-0.007, 0.007), a, b))
    with slope(1):
        for s, a, b in runs:
            timber((0.042, 0.026, b - a), (s, -0.013, (a + b) / 2), rot=(0, uni(-0.25, 0.25), 0), ends="f", tint="#f8edda", bevel=0.0025)
            heads += [(s, 0.0, z) for z in RAFTERS if a < z < b]
        # the first boards by the ridge; the third is only held by its first nail
        timber((0.142, 0.022, 4.3), (0.115, -0.013, 0.02), ends="f")
        timber((0.142, 0.022, 2.35), (0.262, -0.013, 0.98), ends="fk")
        nails(heads, "t")


open_slope()

TILE_LINE = [(-0.5, 0.004), (-0.40, 0.015), (-0.28, 0.021), (-0.16, 0.013), (-0.05, -0.002), (0.08, -0.012), (0.22, -0.016), (0.36, -0.012), (0.46, -0.002), (0.52, 0.006)]


TILE_W, TILE_L, TILE_T = 0.205, 0.385, 0.013


def roof_tile(at, rot=(0, 0, 0), tint=None):
    """A clay pantile, its length along x, its hollow side down."""
    w, L, th = TILE_W, TILE_L, TILE_T
    top = [(-u * w, y + th) for u, y in TILE_LINE]
    low = [(-u * w, y) for u, y in TILE_LINE]
    k = uni(0.80, 1.0)
    t = tint or tuple(c * k * uni(0.96, 1.0) for c in srgb(R.choice([CLAY, "#da9270", "#e8aa8a", "#d0886a"])))
    with M.at(at, rot), M.at(rot=(0, 90, 0)):
        prism(top + low[::-1], -L / 2, L / 2, LIME, bevel=0, tint=t, smooth=True, grain="z")


def tiles():
    with slope(1):
        # rows begun at the eaves, each hooked over its batten
        for row, n in enumerate((8, 7, 5, 2)):
            for c in range(n):
                askew = 5 if row == 2 and c == n - 1 else 0
                roof_tile((4.285 - row * 0.33 + 0.0016 * (c % 2), 0.031, 2.085 - c * 0.196), (uni(-0.5, 0.5), uni(-0.8, 0.8) + askew, 3.4))
        # and three piles waiting where a hand can reach them
        for s, z, n, turn in ((2.55, 1.86, 6, 3), (2.55, 1.30, 7, -5), (1.90, 1.60, 4, 7)):
            for i in range(n):
                roof_tile((s + uni(-0.01, 0.01), 0.020 + i * 0.0185, z + uni(-0.008, 0.008)), (0, turn + uni(-2, 2), 0))


tiles()

# the tarpaulin: nobody thinks of rain today, so its lower half is turned back

TARP = 0.44, 3.02, -0.90, 0.84      # down the slope from .. to when it is spread, and in z
FOLD, BEND = 1.80, 0.030            # how far down it turns, and how tightly
EYES = [(a, b) for b in (0.0, 1.0) for a in (0.0, 0.34, 0.67, 1.0)] + [(0.0, 0.5), (1.0, 0.5)]


def tarp_rows(t):
    """Its rows lie closer where it turns: t over the grid, b down the cloth."""
    whole = TARP[1] - TARP[0]
    marks = (0, 0), (0.60, FOLD / whole), (0.76, (FOLD + math.pi * BEND) / whole), (1, 1)
    for (a, b), (c, d) in zip(marks, marks[1:]):
        if t <= c:
            return b + (d - b) * (t - a) / (c - a)


def tarp_at(a, b):
    """Where the cloth is: a along the house, b down the cloth."""
    s0, s1, z0, z1 = TARP
    z, run = z0 + (z1 - z0) * a, (s1 - s0) * b
    # where it turns is not a ruled line
    fold = FOLD + 0.075 * (a - 0.5) + 0.020 * math.sin(a * 7.0)
    over = max(0.0, run - fold)
    turn = min(math.pi, over / BEND)
    back = max(0.0, over - math.pi * BEND)
    s = s0 + min(run, fold) + BEND * math.sin(turn) - back
    c = (s - s0) / (s1 - s0)
    # carried by the battens, sinking between them
    n = 0.016 + 0.009 * math.cos((s - 0.40) / 0.33 * 2 * math.pi)
    # folds that start at the knots above and run down
    u = a * 4.6 + 0.35 * math.sin(c * 5.0) + 0.5 * noise(a * 3, c * 3, 1, 4)
    n += (0.030 + 0.036 * c) * (1 - abs(math.sin(math.pi * u))) ** 2.2
    # every eye pulls the cloth into a fan
    for i, (ea, eb) in enumerate(EYES):
        dz, ds = (a - ea) * (z1 - z0), (b - eb) * (s1 - s0)
        d = math.hypot(dz, ds)
        if d > 0.02:
            n += 0.034 * math.exp(-d / 0.30) * min(1, d / 0.10) * math.sin(math.atan2(dz, ds) * 8 + i)
    # it was folded in its packet for a year
    crease = lambda t: max(0.0, 1 - abs((t % 1.0) - 0.5) * 2 / 0.16)
    n += 0.009 * (crease(a * 4 + 0.5) + crease(b * 6 + 0.5))
    n = max(n, 0.004)
    # the turned half lies on the other, with air in it, and its front corner stands up
    n += BEND * (1 - math.cos(turn)) + 0.016 * min(1.0, back * 4) * (0.5 + 0.9 * abs(noise(a * 4, b * 9, 1, 12)))
    q = max(0.0, (a - 0.58) / 0.42) ** 1.8 * min(1.0, back / 0.68) ** 1.9
    z += 0.05 * q - 0.014 * math.sin(c * 9) * a
    return s + 0.12 * q, n + 0.17 * q + 0.020 * q * math.sin(a * 13 + b * 4), z


def tarp():
    s0, s1, z0, z1 = TARP
    f = lambda a, t: tarp_at(a, tarp_rows(t))
    deep, pale, under = srgb("#78b6df"), srgb("#dceaf2"), srgb("#b4d3e0")

    def tone(c0):
        def at(a, t):
            b = tarp_rows(t)
            worn = 0.55 * max(0.0, 1 - min(abs(a * 4 - round(a * 4)), abs(b * 6 - round(b * 6))) * 9) + 0.18 * noise(a * 8, b * 12, 1, 8)
            k = min(1.0, max(0.0, worn))
            # the shade in its folds, which nothing bakes for it
            _, n, _ = tarp_at(a, b)
            near = [tarp_at(a + da, b + db)[1] for da, db in ((-0.03, 0), (0.03, 0), (0, -0.02), (0, 0.02))]
            shade = min(1.0, max(0.62, 0.92 + 14 * (n - sum(near) / 4)))
            return tuple((p * (1 - k) + q * k) * (0.94 + 0.12 * noise(a * 20, b * 30, 1, 9)) * shade for p, q in zip(c0, pale))
        return at
    top = Vector((s0 * CO + 0.03 * SI, RIDGE - s0 * SI + 0.03 * CO, (z0 + z1) / 2))
    with M.part("tarp", origin=top, baked=False):
        with slope(1):
            leaf(f, 32, 44, CLOTH, tint=tone(deep), back=tone(under), gap=0.0015)
            # brass eyes along the edges, rope at the corners
            for a, b in EYES:
                p = Vector(tarp_at(min(0.975, max(0.025, a)), min(0.982, max(0.018, b))))
                with M.at(p + Vector((0, 0.004, 0)), (90, 0, 0)):
                    loop(ellipse(0.014, 0.014, 9), 0.0045, METAL, tint=BRASS)
            # the rope of the back corner lies down over the battens, the other one over the cloth
            p = Vector(tarp_at(0.03, 0.98))
            tube([p, p + Vector((0.20, 0.035, -0.05)), (2.36, 0.045, z0 - 0.05), (2.70, 0.008, z0 + 0.02), (3.05, 0.010, z0 - 0.06), (3.35, 0.008, z0 + 0.01)], 0.007, CLOTH, seg=5, tint=ROPE, smooth_path=4)
            p = Vector(tarp_at(0.97, 0.985))
            tube([p, p + Vector((0.05, 0.02, 0.03)), p + Vector((0.16, -0.10, 0.05)), p + Vector((0.34, -0.22, 0.02)), p + Vector((0.52, -0.27, 0.07))], 0.007, CLOTH, seg=5, tint=ROPE, smooth_path=4)
    # the upper corners are knotted to the ridge
    with slope(1):
        for a in (0.025, 0.34, 0.67, 0.975):
            p = Vector(tarp_at(a, 0.018))
            tube([p, p + Vector((-0.12, 0.012, uni(-0.03, 0.03))), p + Vector((-0.30, -0.004, uni(-0.04, 0.04))), p + Vector((-0.37, -0.02, 0))], 0.007, CLOTH, seg=5, tint=ROPE, smooth_path=3)


tarp()

# ---------------------------------------------------------------- the back gable
# From the left: wool between the studs, the chimney, boards, wool again, and
# then nothing but studs with the garden behind them.

BACK = -2.2


def studs():
    top = lambda x: roof_y(abs(x) + 0.026) - 0.03
    for x in (-2.68, -2.02, 0.46, 0.98, 1.24, 1.86, 2.30, 2.68):
        foot = FLOOR if x < 0.6 else 6.87       # to the right on a sill, laid on the joists
        timber((0.048, top(x) - foot, 0.058), (x, (top(x) + foot) / 2, BACK - 0.031), skip="bt")
    # the hole the new window is waiting for
    for y in (7.62, 8.30):
        timber((0.57, 0.048, 0.058), (1.55, y, BACK - 0.031))
    timber((0.048, 0.726, 0.058), (1.55, 7.233, BACK - 0.031), skip="b")
    timber((0.21, 0.048, 0.056), (1.11, 7.90, BACK - 0.031))
    timber((0.39, 0.048, 0.056), (2.08, 7.40, BACK - 0.031))
    timber((0.33, 0.048, 0.056), (2.49, 7.12, BACK - 0.031))
    timber((2.1, 0.045, 0.058), (1.70, FLOOR - 0.0025, BACK - 0.031), skip="b")
    # a brace, let in across them, still with its clamp marks
    stick((1.02, 9.02, BACK - 0.008), (2.69, 7.17, BACK - 0.008), 0.09, 0.02, tint=HONEY)
    # pencil crosses where the next ones go
    for x in (1.40, 1.70):
        for q in (45, -45):
            M.box((0.030, 0.0025, 0.001), (x, 8.30, BACK - 0.0015 + 0.0004 * (q < 0)), PAINT, rot=(0, 0, q), bevel=0, tint="#3c4a63")


studs()


def batt(x0, x1, y0, y1, k, slab=0.50):
    """Slabs of mineral wool pressed in between two studs, one on the other."""
    top = lambda s: min(y1, roof_y(abs(x0 + (x1 - x0) * s)) - 0.06)
    n = max(1, round((y1 - y0) / slab))

    def f(s, t):
        x, y = x0 + (x1 - x0) * s, y0 + (top(s) - y0) * t
        full = 1 - abs(2 * ((t * n) % 1.0) - 1) ** 6 if 0 < t < 1 else 0.0
        edge = 1 - abs(2 * s - 1) ** 5
        z = 0.066 * edge * (0.16 + 0.84 * full) + 0.020 * noise(x, y, 7, k) + 0.012 * noise(x, y, 21, k)
        return x - (2 * s - 1) * 0.008 * (1 - full), y, BACK - 0.056 + z
    print_wool(f, 10, 8 * n, n)


def print_wool(f, nu, nv, n=1):
    """The printed fibres, once per slab and never the same way round."""
    u0, v0, u1, v1 = WOOL
    ways = [(R.random() < 0.5, R.random() < 0.5) for _ in range(n)]
    V, F, U, T = [], [], [], []
    for j in range(nv + 1):
        for i in range(nu + 1):
            V.append(f(i / nu, j / nv))
            T.append(1 - uni(0.0, 0.10))
    for j in range(nv):
        slab = min(n - 1, int((j + 0.5) / nv * n))
        for i in range(nu):
            w = nu + 1
            F.append((j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i))
            uv = []
            for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                p, q = a / nu, b / nv * n - slab
                p, q = 1 - p if ways[slab][0] else p, 1 - q if ways[slab][1] else q
                uv.append((u0 + (u1 - u0) * p, v0 + (v1 - v0) * q))
            U.append(uv)
    M.mesh(V, F, PAPER, uvs=U, tint=T, smooth=True)


def tired_batt(x0, x1, y0, h, k):
    """The top one: nothing holds it yet, so it has folded over."""
    N = 14
    P = [(0.0, 0.0)]
    for i in range(N):
        a = 2.15 * ((i + 0.5) / N) ** 1.6
        P.append((P[-1][0] + math.cos(a) * h / N, P[-1][1] + math.sin(a) * h / N))

    def f(s, t, sign):
        i = min(N - 1, int(t * N))
        q = t * N - i
        y, z = P[i][0] + (P[i + 1][0] - P[i][0]) * q, P[i][1] + (P[i + 1][1] - P[i][1]) * q
        a = 2.15 * t ** 1.6
        fat = sign * 0.036 * (1 - abs(2 * s - 1) ** 5) * (1 - abs(2 * t - 1) ** 9) + 0.012 * noise(s * 4, t * 5, 1, k) + 0.007 * noise(s * 11, t * 13, 1, k)
        return x0 + (x1 - x0) * s, y0 + y - math.sin(a) * fat, BACK - 0.030 + z + math.cos(a) * fat
    print_wool(lambda s, t: f(s, t, 1), 9, N)
    print_wool(lambda s, t: f(1 - s, t, -1), 9, N)


batt(-2.655, -2.045, FLOOR, 8.6, 1)
batt(-1.995, -1.90, FLOOR, 8.6, 2)
batt(0.485, 0.955, FLOOR, 8.35, 3)
tired_batt(0.490, 0.950, 8.345, 0.52, 4)
# two boards already hide the wool in the left corner
for i, (y, b) in enumerate(((FLOOR + 0.065, -1.90), (FLOOR + 0.192, -1.90), (FLOOR + 0.319, -1.98))):
    timber((b + 2.70, 0.124, 0.02), ((b - 2.70) / 2, y, BACK - 0.006), bevel=0.003, skip="k")


def boarded_wall():
    """Upright boards from the chimney to the middle of the room. The last ones
    are shorter: one stopped for the day here."""
    x, w = -1.10, 0.1223
    heads = []
    for i in range(13):
        a, b = x + i * w, x + (i + 1) * w
        top = min(roof_y(a), roof_y(b)) - 0.04
        if i >= 9:
            top = min(top, [9.52, 9.05, 9.21, 8.36][i - 9])
        timber((w, top - FLOOR, 0.02), ((a + b) / 2, (top + FLOOR) / 2, BACK - 0.010 + uni(-0.0012, 0.0012)), bevel=0.0035, skip="kb" + ("lr" if i < 8 else ""), vary=0.06, ends="t" if i >= 9 else "")
        heads += [((a + b) / 2 + s, y + uni(-0.006, 0.006), BACK + 0.0006) for y in (7.02, 7.62, 8.22, 8.82, 9.42) if y < top - 0.05 for s in (-0.035, 0.035)]
    nails(heads, "f")
    # the studs they are nailed to show above the short ones
    timber((0.048, 2.2, 0.036), (0.02, 8.95, BACK - 0.042))


boarded_wall()

# ---------------------------------------------------------------- the chimney, new brick


def chimney():
    x0, x1, z0, z1 = -1.9, -1.1, BACK, -1.75
    course, joint = 0.0765, 0.0115
    # mortar, set back behind the bricks' faces
    e = 0.009
    M.mesh([(x0 + e, FLOOR, z0), (x1 - e, FLOOR, z0), (x1 - e, roof_y(x1) - 0.03, z0), (x0 + e, roof_y(x0) - 0.03, z0),
            (x0 + e, FLOOR, z1 - e), (x1 - e, FLOOR, z1 - e), (x1 - e, roof_y(x1) - 0.03, z1 - e), (x0 + e, roof_y(x0) - 0.03, z1 - e)],
           [(4, 5, 6, 7), (0, 4, 7, 3), (5, 1, 2, 6)], LIME, tint="#cfc4b2")

    def brick(a, b, y, za, zb, skip):
        top = min(y + course - joint, roof_y(max(abs(a), abs(b))) - 0.03)
        if top - y < 0.018:
            return
        base = srgb(R.choice(["#c08a6c", "#c98f74", "#b97a5c", "#bd8063", "#b06f58", "#cf9a80"]))
        k = uni(0.80, 1.0)
        M.box((b - a, top - y, zb - za), ((a + b) / 2 + uni(-0.0015, 0.0015), (y + top) / 2, (za + zb) / 2 + uni(-0.0015, 0.0025)), LIME,
              rot=(0, uni(-0.4, 0.4), uni(-0.35, 0.35)), bevel=0.0045, tint=tuple(c * k for c in base), skip=skip)

    full = (x1 - x0 - 2 * joint) / 3
    half = (x1 - x0 - 3 * joint - 2 * full) / 2
    y, row = FLOOR + 0.004, 0
    while y < roof_y(x1):
        x = x0
        for w in ((full,) * 3 if row % 2 else (half, full, full, half)):
            corner = x == x0 or x + w > x1 - 0.01      # only there one sees how deep they are
            brick(x, x + w, y, z1 - (0.115 if corner else 0.022), z1, "k")
            x += w + joint
        for a, b, hide in ((x0, x0 + 0.022, "r"), (x1 - 0.022, x1, "l")):
            z = z1 - 0.115 - joint
            for w in ((full, 1) if row % 2 else (half, 1)):
                zz = max(z0, z - w)
                brick(a, b, y, zz, z, hide + ("k" if zz == z0 else ""))
                z = zz - joint
                if z < z0 + 0.01:
                    break
        y += course
        row += 1
    # mortar that was never struck off
    for _ in range(16):
        r = round((uni(7.0, 8.7) - FLOOR) / course)
        M.rock(uni(0.008, 0.015), (uni(-1.85, -1.15), FLOOR + r * course - 0.004, z1 - 0.004), LIME, tint="#d8cdbb", squash=0.5, div=1)
    # the sweep's little iron door
    with M.at((-1.36, 7.30, z1 + 0.006)):
        M.box((0.19, 0.25, 0.014), (0, 0, 0), METAL, tint=IRON, bevel=0.003, skip="k")
        M.box((0.15, 0.21, 0.012), (0, 0, 0.012), METAL, tint="#4c4b50", bevel=0.004, skip="k")
        tube([(0.055, -0.015, 0.018), (0.055, -0.015, 0.034), (0.055, 0.03, 0.034), (0.055, 0.03, 0.018)], 0.004, METAL, tint=BRASS)
        for s in (-1, 1):
            M.cyl(0.007, 0.035, (-0.085, s * 0.07, 0.014), METAL, seg=8, tint=IRON)


chimney()

# the plan of this house, taped to the bricks: the dotted parts are not built yet
with M.at((-1.545, 8.03, -1.739), (0, 0, 1.6)):
    printed(0.60, 0.396, PLAN, curl=0.018, nu=6, nv=6)
    for sx, sy, t in ((-1, 1, 40), (1, 1, -44), (-1, -1, -38)):
        M.box((0.075, 0.024, 0.001), (sx * 0.292, sy * 0.188, 0.003 if sy > 0 else 0.024), CLOTH, rot=(0, 0, t), bevel=0, tint="#e6d9b4", skip="k")

# ---------------------------------------------------------------- choosing: papers and paint


def wallpaper(reg, x, top, drop, tilt):
    """A sample on two tacks, the rest of its roll hanging in the end of it."""
    w, r = 0.25, 0.030
    u0, v0, u1, v1 = reg
    with M.at((x, top, BACK + 0.004), (0, 0, tilt)):
        lean = 0.034
        M.sheet(lambda s, t: ((s - 0.5) * w, -(1 - t) * drop, 0.002 + lean * (1 - t) ** 1.4 + 0.004 * math.sin(s * 5 + x * 9) * (1 - t)), 4, 12, PAPER,
                uv=lambda s, t: (u0 + (u1 - u0) * s, v1 - (v1 - v0) * drop * (1 - t)))
        for sx in (-1, 1):
            M.ball(0.0075, (sx * (w / 2 - 0.018), -0.014, 0.006), PAINT, seg=8, rings=5, squash=0.7, rot=(90, 0, 0), tint=RED if x < 0 else BLUE)
        with M.at((0, -drop - 0.004, lean + r * 0.9), (0, 0, 90)):
            a = w / 2 + 0.002
            M.lathe([(0, -a + 0.03), (0.010, -a + 0.03), (0.010, -a), (r, -a), (r, a), (0.010, a), (0.010, a - 0.03), (0, a - 0.03)], (0, 0, 0), LIME, seg=18, tint=CREAM)


for i, (dy, drop, tilt) in enumerate(((0.0, 0.80, 0.7), (0.03, 0.93, -0.5), (-0.01, 0.74, 0.4), (0.02, 0.98, -0.8), (-0.02, 0.84, 1.0))):
    wallpaper(WALLPAPERS[i], -0.895 + i * 0.272, 8.84 + dy, drop, tilt)


def stroke(x, y0, y1, w, color):
    """One colour tried on the boards with a wide brush, and what ran down."""
    n, c = 7, srgb(color)
    cols = [x - w / 2 + w * i / n for i in range(n + 1)]
    hi = [y1 + uni(-0.010, 0.010) for _ in cols]
    lo = [y0 + uni(-0.022, 0.012) for _ in cols]
    verts, tints, faces = [], [], []
    for i, cx in enumerate(cols):
        for k, t in enumerate((0, 0.35, 0.7, 1)):
            verts.append((cx + 0.002 * math.sin(i * 9 + k * 5), hi[i] + (lo[i] - hi[i]) * t, BACK + 0.0036))
            tints.append(tuple(min(1, q * uni(0.90, 1.0)) for q in c))
    for i in range(n):
        for k in range(3):
            a = i * 4 + k
            faces.append((a, a + 1, a + 5, a + 4))
    for i in R.sample(range(1, n), R.choice((1, 2, 2, 3))):
        L, b, r = uni(0.03, 0.15), len(verts), uni(0.0028, 0.0042)
        X, Y = cols[i], lo[i] + 0.006
        verts += [(X - r * 1.6, Y, BACK + 0.0036), (X - r, Y - L, BACK + 0.005), (X, Y - L - 0.007, BACK + 0.0055), (X + r, Y - L, BACK + 0.005), (X + r * 1.6, Y, BACK + 0.0036)]
        tints += [c] * 5
        faces.append((b, b + 1, b + 2, b + 3, b + 4))
    M.mesh(verts, faces, PAINT, tint=tints)


for i, c in enumerate(COLOURS):
    stroke(-1.015 + i * 0.1195 + uni(-0.005, 0.005), 7.27 + uni(-0.03, 0.05), 7.64 + uni(-0.03, 0.02), 0.092, c)


def paint_tin(x, z, color, y=FLOOR, r=0.075, h=0.155, lid=False, turn=0):
    c = tuple(srgb(color))
    with M.at((x, y, z), (0, turn, 0)):
        M.lathe([(0, 0.003), (r - 0.004, 0.003), (r, 0), (r + 0.002, 0.004), (r, 0.009), (r, h - 0.010), (r + 0.003, h - 0.006), (r + 0.003, h), (r - 0.004, h)] +
                ([(r - 0.007, h - 0.004), (0, h - 0.004)] if lid else [(r - 0.005, h - 0.03), (0, h - 0.028)]), (0, 0, 0), PAINT, seg=16,
                tint=[ZINC] * 9 + ([ZINC, ZINC] if lid else [c, c]))
        M.lathe([(r + 0.0012, 0.028), (r + 0.0012, h - 0.030)], (0, 0, 0), PAINT, seg=16, tint=CREAM)
        M.lathe([(r + 0.0024, 0.045), (r + 0.0024, h - 0.055)], (0, 0, 0), PAINT, seg=16, tint=c)
        if not lid:     # it always runs over at one side
            for _ in range(3):
                a = math.radians(uni(-70, 70))
                L = uni(0.03, 0.10)
                with M.at((math.sin(a) * (r + 0.003), h - 0.002, math.cos(a) * (r + 0.003)), (0, math.degrees(a), 0)):
                    tube([(0, 0.002, -0.004), (0, 0, 0.001), (0, -L * 0.6, 0.0005), (0, -L, 0.001)], [0.005, 0.0055, 0.0036, 0.0048], PAINT, seg=5, tint=c)
        tube([(math.cos(q) * (r + 0.004), h * 0.70 - math.sin(q) * 0.085, 0.012 + math.sin(q) * (r * 0.55)) for q in [i * math.pi / 9 for i in range(10)]], 0.0016, METAL, seg=4, tint=STEEL)


def brush(at, rot, color, handle=RED):
    """A flat brush, handle along y, bristles down."""
    with M.at(at, rot):
        M.lathe([(0.011, 0.02), (0.013, 0.03), (0.011, 0.05), (0.006, 0.10), (0.008, 0.14), (0.006, 0.172), (0, 0.175)], (0, 0, 0), PAINT, seg=9, tint=handle)
        M.box((0.052, 0.034, 0.015), (0, 0.008, 0), METAL, bevel=0.003, tint=BRASS)
        M.box((0.050, 0.030, 0.013), (0, -0.022, 0), CLOTH, bevel=0.002, tint="#5d4a35")
        M.box((0.047, 0.026, 0.012), (0, -0.048, 0), PAINT, bevel=0.004, tint=color)


spots = [(-0.93, -1.98, 0), (-0.74, -2.05, 1), (-0.56, -1.96, 3), (-0.37, -2.06, 4), (-0.16, -1.97, 5), (0.05, -2.05, 7), (0.23, -1.95, 11)]
for i, (x, z, c) in enumerate(spots):
    paint_tin(x, z, COLOURS[c], lid=i in (1, 5), turn=uni(-30, 30), h=0.155 if i % 3 else 0.19, r=0.075 if i % 3 else 0.088)
paint_tin(-0.755, -2.05, COLOURS[2], y=FLOOR + 0.158, lid=True, r=0.062, h=0.11)
brush((-0.56, FLOOR + 0.185, -1.955), (12, 20, 74), COLOURS[3])
brush((-0.12, FLOOR + 0.19, -1.90), (70, -35, 10), COLOURS[5], handle="#e8d6ae")
printed(0.62, 0.26, NEWS, (-0.42, FLOOR + 0.0025, -1.72), (-90, 6, 0), nu=1, nv=1)
paint_tin(-0.30, -1.70, COLOURS[4], turn=30)
brush((-0.52, FLOOR + 0.009, -1.66), (90, 0, 62), COLOURS[4], handle="#e8d6ae")
for i in range(16):     # drops
    c = R.choice(spots)[2]
    a = uni(0, 6.28)
    x, z, r = uni(-1.0, 0.3), uni(-1.95, -1.45), uni(0.004, 0.011)
    with loose():
        M.mesh([(x + math.sin(k * math.pi / 4) * r, FLOOR + 0.0015 + i * 0.0001, z + math.cos(k * math.pi / 4) * r * 0.9) for k in range(8)], [tuple(range(8))], PAINT, tint=COLOURS[c])

# rolls that did not make the wall
for x, z, h, tx, tz, c in ((0.335, -2.09, 0.53, -6, 3, "#c9566b"), (0.40, -2.03, 0.50, -9, -4, "#3f7f86"), (0.345, -1.995, 0.55, -10, 6, CREAM)):
    with M.at((x, FLOOR, z), (tx, uni(0, 90), tz)):
        M.lathe([(0.012, 0.02), (0.012, 0), (0.030, 0), (0.030, h), (0.012, h), (0.012, h - 0.04), (0, h - 0.04)], (0, 0, 0), LIME, seg=16, tint=[INK, CREAM, c, c, CREAM, INK, INK])

# ---------------------------------------------------------------- the work: a board, half sawn

BENCH = FLOOR + 0.73


def sawhorse(x, z, turn, tint=USED):
    with M.at((x, FLOOR, z), (0, turn, 0)):
        timber((0.075, 0.09, 0.84), (0, 0.685, 0), ends="fk", tint=tint)
        for sz in (-1, 1):
            for sx in (-1, 1):
                stick((sx * 0.205, 0.0, sz * 0.375), (sx * 0.050, 0.70, sz * 0.300), 0.036, 0.078, up=(0, 0, 1), tint=tint, ends="k", bevel=0.004)
            timber((0.335, 0.075, 0.02), (0, 0.26, sz * 0.392), rot=(sz * 6, 0, uni(-1.5, 1.5)), ends="lr", tint=tint)
            timber((0.20, 0.13, 0.014), (0, 0.61, sz * 0.352), rot=(sz * 6, 0, 0), tint=HONEY)
        nails([(sx * 0.07, y, 0.3665) for sx in (-1, 1) for y in (0.57, 0.64)], "f")
        # years of other people's cuts and colours
        for i in range(7):
            M.box((0.078, 0.002, uni(0.003, 0.005)), (0, 0.7302 + i * 0.0001, uni(-0.36, 0.36)), WOOD, bevel=0, tint="#7a5a3c", rot=(0, uni(-20, 20), 0), skip="b")
        for _ in range(4):
            c = R.choice(COLOURS)
            M.box((0.0015, uni(0.02, 0.05), uni(0.008, 0.02)), (0.038, uni(0.66, 0.71), uni(-0.36, 0.36)), PAINT, bevel=0, tint=c, skip="l")


WZ = 0.10               # the board lies along x here

sawhorse(-0.70, WZ + 0.01, 4)
sawhorse(0.53, WZ - 0.01, -5, tint="#d9c09b")


def half_sawn():
    y, z = BENCH + 0.015, WZ
    cut = -0.12
    timber((0.95 - cut, 0.030, 0.262), ((0.95 + cut) / 2, y, z), ends="r", vary=0.02)
    # two halves, sprung apart a little
    for s in (-1, 1):
        L = cut + 1.24
        with M.at((cut, y, z + s * 0.0668), (0, s * 0.22, 0)):
            timber((L, 0.030, 0.1286), (-L / 2, 0, 0), ends="l", vary=0.02)
    # the pencil line it still has to follow
    M.box((1.02, 0.0008, 0.0022), (cut + 0.54, y + 0.0153, z), PAINT, bevel=0, tint="#4a5268", skip="b")
    with M.at((cut + 0.012, y + 0.015, z), (0, 0.4, 57)):
        teeth = []
        for i in range(44):
            x = -0.235 + i * 0.0136
            teeth += [(x, 0.0), (x + 0.0105, -0.0052)]
        prism(teeth + [(0.365, 0.0), (0.365, 0.125), (0.30, 0.125), (-0.225, 0.055), (-0.238, 0.045)], -0.0008, 0.0008, STEELY, bevel=0, tint="#dfe3e8")
        with M.at((0.405, 0.055, 0), (0, 0, -14)):
            outer, inner = [], []
            for k in range(22):
                a = k * 2 * math.pi / 22
                horn = 1 + 0.17 * math.exp(-((a - 1.95) / 0.22) ** 2) + 0.20 * math.exp(-((a - 4.35) / 0.22) ** 2)
                outer.append((0.062 * math.cos(a) * horn, 0.082 * math.sin(a) * horn))
                inner.append((0.026 * math.cos(a) + 0.008, 0.045 * math.sin(a)))
            ring_prism(outer, inner, -0.011, 0.011, WOOD, tint=WALNUT)
        for q in ((0.350, 0.032), (0.352, 0.078)):
            M.cyl(0.0075, 0.026, (*q, 0), METAL, seg=10, rot=(90, 0, 0), tint=BRASS)


half_sawn()

heap(-0.26, 0.15, 0.25, 0.095, k=1)
heap(-0.60, 0.38, 0.14, 0.036, k=2)
heap(0.10, -0.06, 0.15, 0.024, k=3, stretch=1.3, turn=40)
heap(-0.15, WZ + 0.01, 0.055, 0.014, y=BENCH + 0.031, k=7, seg=16, rings=3)
flecks(-0.26, 0.16, 0.62, 620, stretch=0.9)
flecks(-1.35, 0.20, 0.26, 90)
flecks(-0.12, WZ, 0.20, 60, y=BENCH + 0.031, stretch=0.45, size=0.004)


def shaving(x, y, z, big=1.0):
    """A curl from the plane, as thin as paper."""
    r, w, turns, pull = uni(0.007, 0.015) * big, uni(0.013, 0.026) * big, uni(1.0, 2.3), uni(0.004, 0.040) * big
    a0, n = uni(0, 6.28), 12
    with loose(), M.at((x, y + r * 0.9, z), (uni(-20, 20), uni(0, 360), uni(-16, 16))):
        leaf(lambda s, t: (r * (0.7 + 0.4 * t) * math.cos(a0 + t * turns * 6.28), r * (0.7 + 0.4 * t) * math.sin(a0 + t * turns * 6.28), (s - 0.5) * w + pull * t),
             1, n, WOOD, tint=(1, uni(0.90, 0.98), uni(0.76, 0.90)), rolled=True)


for _ in range(46):
    a, d = uni(0, 6.28), abs(R.gauss(0, 0.42))
    shaving(-0.35 + math.cos(a) * d * 1.35, FLOOR, 0.30 + math.sin(a) * d * 0.95)
for _ in range(7):
    shaving(uni(0.45, 0.85), SUB + 0.08, uni(-0.9, 1.2))
for x, z in ((-0.02, -0.06), (0.14, 0.08), (-0.42, 0.07)):
    shaving(x, BENCH + 0.030, z + WZ)

# offcuts, and a pencil that has rolled as far as it could
for x, z, a, b, c, t in ((0.00, 1.90, 0.21, 0.045, 0.09, 12), (0.13, 1.75, 0.13, 0.045, 0.09, 64), (-0.98, 0.42, 0.12, 0.03, 0.10, 33), (0.25, 1.95, 0.09, 0.09, 0.045, 80)):
    timber((a, b, c), (x, FLOOR + b / 2, z), (0, t, 0), ends="lr", red="r" if a > 0.2 else "", tint="#ecd3a6")
timber((0.15, 0.045, 0.09), (0.015, FLOOR + 0.0675, 1.915), (0, -28, 0), ends="lr", tint="#ecd3a6")
with loose(), M.at((-0.06, FLOOR + 0.0045, 2.07), (0, 11, 0)):
    M.lathe([(0, -0.072), (0.0050, -0.070), (0.0050, 0.058), (0.0014, 0.073), (0, 0.075)], (0, 0, 0), PAINT, seg=6, rot=(0, 0, 90), tint=[RED, RED, YELLOW, "#ecd3a6", INK])


def plane(at, turn):
    """A joiner's plane with a curl still in its mouth."""
    beech = "#b98a5c"
    with M.at(at, (0, turn, 0)):
        M.box((0.066, 0.058, 0.25), (0, 0.029, 0), WOOD, tint=beech, bevel=0.005)
        M.box((0.050, 0.0045, 0.125), (0, 0.082, -0.008), STEELY, rot=(-46, 0, 0), tint=STEEL, bevel=0.001)
        M.box((0.047, 0.013, 0.085), (0, 0.076, 0.004), WOOD, rot=(-52, 0, 0), tint=HONEY, bevel=0.003)
        M.lathe([(0.013, 0), (0.017, 0.012), (0.011, 0.028), (0.018, 0.046), (0.013, 0.058), (0, 0.060)], (0, 0.056, 0.092), WOOD, seg=12, tint=WALNUT)
        with M.at((0, 0.056, -0.085), (0, 90, 0)):
            prism([(-0.024, 0.0), (0.020, 0.0), (0.012, 0.030), (0.020, 0.062), (0.040, 0.076), (0.020, 0.080), (-0.004, 0.070), (-0.012, 0.036)], -0.010, 0.010, WOOD, bevel=0.003, tint=WALNUT)
        leaf(lambda a, b: ((a - 0.5) * 0.040 + 0.030 * b, 0.066 + 0.030 * math.sin(b * 11) * (0.4 + 0.6 * b) + 0.030 * b, 0.018 + 0.026 * math.cos(b * 11) * (0.4 + 0.6 * b) + 0.035 * b), 1, 26, WOOD, tint="#fff2da")


plane((0.66, BENCH + 0.0305, WZ + 0.005), 96)
for x, z in ((0.34, 0.03), (0.42, -0.05), (0.50, 0.06), (0.84, -0.04), (0.88, 0.05)):
    shaving(x, BENCH + 0.030, WZ + z)

# ---------------------------------------------------------------- planks in stick, along the low wall


def plank_stack():
    y, x0 = FLOOR, -2.655
    for z in (-1.02, -0.20, 0.62, 1.42):
        timber((0.68, 0.05, 0.05), (-2.33, y + 0.025, z), ends="r", tint=USED)
    y += 0.05
    for layer in range(6):
        for k in range(4):
            L, z = uni(2.72, 3.0), 0.22 + uni(-0.05, 0.07)
            if layer < 5 and k < 3:     # only its end is seen: the first stick hides the rest
                L, z = 0.30, z + L / 2 - 0.15
            timber((0.150, 0.030, L), (x0 + 0.082 + k * 0.158, y + 0.015, z), (0, uni(-0.3, 0.3), 0), ends="f", red="f" if R.random() < 0.3 else "", vary=0.07, bevel=0.003, skip="bkl" + ("r" if k < 3 else ""))
        y += 0.030
        if layer < 5:
            for z in (-1.00, -0.19, 0.62, 1.44):
                w, x = 0.66 + uni(-0.02, 0.03), -2.33 + uni(-0.01, 0.02)
                if z < 1:               # and of these the outer end
                    w, x = 0.17, x + w / 2 - 0.085
                timber((w, 0.020, 0.028), (x, y + 0.010, z + uni(-0.02, 0.02)), ends="r", tint=HONEY, bevel=0.002, skip="tbkl")
            y += 0.020
    return y


STACK = plank_stack()

# on the stack: a wooden mallet, and the helmet nobody puts on to go and wave
with M.at((-2.50, STACK, 1.33), (0, 72, 0)):
    M.lathe([(0, -0.075), (0.040, -0.075), (0.046, -0.066), (0.049, 0), (0.046, 0.066), (0.040, 0.075), (0, 0.075)], (0, 0.049, 0), WOOD, seg=18, rot=(0, 0, 90), tint=USED)
    M.lathe([(0, -0.02), (0.012, -0.015), (0.014, 0.10), (0.012, 0.18), (0.015, 0.25), (0.012, 0.262), (0, 0.264)], (0, 0.040, 0.045), WOOD, seg=10, rot=(94, 0, 0), tint=HONEY)


def helmet(at, turn, tint):
    """A builder's helmet, peak forward along z. The crown is drawn in lines from
    neck to brow, so its three ribs are part of one skin and not laid on it."""
    wide, long, high, low = 0.112, 0.138, 0.112, 0.018
    across = [-1, -0.985, -0.93, -0.82, -0.68, -0.56, -0.53, -0.37, -0.34, -0.21, -0.17]
    across += [0.0] + [-x for x in across[::-1]]
    ribs = [(0, 0.19, 0.0085, 44), (-0.45, 0.095, 0.0060, 38), (0.45, 0.095, 0.0060, 38)]
    V, m = [], 18
    for j in range(m + 1):
        q = -90 + 180 * j / m
        for x in across:
            fit = math.sqrt(max(0.0, 1 - x * x))
            h = sum(up for c, half, up, brow in ribs if abs(x - c) < half and -72 < q < brow)
            V.append((wide * x * (1 + 0.4 * h), low + (high * fit + h) * math.cos(math.radians(q)), (long * fit + h) * math.sin(math.radians(q))))
    n = len(across)

    def brim(s, t):
        a = 2 * math.pi * s
        x, z, peak = math.sin(a), math.cos(a), max(0.0, math.cos(a)) ** 3
        out = -0.006 + (0.020 + 0.046 * peak) * t
        return (wide + out) * x, low + 0.004 - (0.008 + 0.012 * peak) * t, (long + out) * z

    with M.at(at, (0, turn, 0)):
        M.mesh(V, [(j * n + i, (j + 1) * n + i, (j + 1) * n + i + 1, j * n + i + 1) for j in range(m) for i in range(n - 1)], PAINT, tint=tint, smooth=True)
        leaf(brim, 36, 3, PAINT, tint=tint, gap=0.003)
        with loose(), M.at((0, 0.0625, 0.1310), (62, 0, 0)):      # whoever it belongs to has put a heart on it
            M.cyl(0.022, 0.003, (0, 0, 0), PAINT, seg=18, tint=CREAM)
            heart = [(16 * math.sin(a) ** 3, 13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a) + 1.5) for a in (i * math.pi / 11 for i in range(22))]
            M.mesh([(0, 0.0021, 0)] + [(x * 0.00095, 0.0021, -y * 0.00095) for x, y in heart], [(0, (i + 1) % 22 + 1, i + 1) for i in range(22)], PAINT, tint=RED)
        tube([(0.108, 0.020, 0.020), (0.150, 0.006, 0.060), (0.168, 0.0045, 0.125), (0.120, 0.0045, 0.185), (0.060, 0.0045, 0.222)], 0.0036, CLOTH, seg=5, tint=INK, smooth_path=4)


helmet((-2.12, STACK, 0.72), 38, "#4a9cff")

# ---------------------------------------------------------------- bags, bucket, trowel


def bag(at, rot, plump=0.13):
    """A paper sack: a printed face, a plain one, two sewn ends."""
    w, h, k = 0.36, 0.50, uni(0, 50)
    u0, v0, u1, v1 = BAG

    def f(s, t, sign):
        b = max(0.0, 1 - abs(2 * s - 1) ** 2.8) ** 0.5 * max(0.0, 1 - abs(2 * t - 1) ** 3.4) ** 0.55
        z = sign * (0.0004 + b * plump / 2 * (1 + 0.14 * noise(s * 3, t * 4, 1, k))) + 0.007 * b * noise(s * 9, t * 9, 1, k + sign)
        return (s - 0.5) * w * (1 - 0.05 * b), (t - 0.5) * h * (1 - 0.03 * b), z
    with M.at(at, rot):
        M.sheet(lambda s, t: f(s, t, 1), 12, 14, PAPER, uv=lambda s, t: (u0 + (u1 - u0) * s, v0 + (v1 - v0) * t))
        M.sheet(lambda s, t: f(1 - s, t, -1), 10, 12, LIME, tint=KRAFT)
        for sy in (-1, 1):
            M.box((w * 0.98, 0.030, 0.008), (0, sy * (h / 2 - 0.012), 0), LIME, tint="#e4cfa6", bevel=0.002)


bag((-1.62, FLOOR + 0.068, -1.33), (-90, 97, 0))
bag((-1.57, FLOOR + 0.188, -1.36), (-88, 82, 0))
bag((-1.17, FLOOR + 0.225, -1.60), (-14, 17, 3), plump=0.15)       # stands against the chimney
bag((-2.18, FLOOR + 0.23, -1.84), (-11, -9, -2), plump=0.15)


def bucket(at, turn, load="#a9a294"):
    r0, r1, h = 0.098, 0.135, 0.235
    with M.at(at, (0, turn, 0)):
        M.lathe([(0, 0.012), (r0 - 0.004, 0.012), (r0 - 0.004, 0), (r0, 0), (r0 + 0.012, 0.075), (r0 + 0.0145, 0.080), (r0 + 0.013, 0.085), (r1 - 0.006, h - 0.02), (r1, h - 0.006), (r1 + 0.004, h),
                 (r1 - 0.002, h + 0.002), (r1 - 0.008, h - 0.01), (r1 - 0.016, h - 0.065), (r1 * 0.5, h - 0.045), (0, h - 0.050)], (0, 0, 0), STEELY, seg=26,
                tint=[ZINC] * 12 + [load] * 3)
        for s in (-1, 1):
            M.box((0.012, 0.035, 0.03), (s * (r1 + 0.002), h - 0.025, 0), METAL, tint=ZINC, bevel=0.003)
        tube([(r1 * 1.04 * math.cos(q), h - 0.02 + 0.10 * math.sin(q) * 0.35, r1 * 1.12 * math.sin(q)) for q in [i * math.pi / 12 for i in range(13)]], 0.003, METAL, seg=5, tint=STEEL)
        for _ in range(9):      # it has been used
            a, y = uni(0, 6.28), uni(0.03, h - 0.03)
            r = r0 + (r1 - r0) * y / h + 0.001
            M.rock(uni(0.006, 0.016), (math.sin(a) * r, y, math.cos(a) * r), LIME, tint="#c9c1b2", squash=0.9, div=1, rough=0.4)


def trowel(at, rot):
    with M.at(at, rot):
        prism([(0, -0.16), (0.052, -0.035), (0.036, 0.0), (-0.036, 0.0), (-0.052, -0.035)], -0.0012, 0.0012, STEELY, bevel=0, tint="#d3d6da")
        tube([(0, -0.012, 0.002), (0, 0.030, 0.010), (0, 0.045, 0.045), (0, 0.060, 0.055)], 0.005, METAL, tint=STEEL, smooth_path=3)
        M.lathe([(0, 0), (0.011, 0.002), (0.013, 0.03), (0.012, 0.075), (0.015, 0.10), (0.010, 0.112), (0, 0.114)], (0, 0.055, 0.055), WOOD, seg=10, tint="#b98a58")


bucket((-1.02, FLOOR, -1.33), 25)
trowel((-0.985, FLOOR + 0.27, -1.345), (12, -70, 22))

# ---------------------------------------------------------------- a break: thermos, mug, bun, and who is after it


def tea_crate(x, z, turn):
    """A slatted box on its head. The bottom boards make a good table."""
    w, h, d = 0.47, 0.35, 0.36
    with M.at((x, FLOOR, z), (0, turn, 0)):
        for sx in (-1, 1):
            for sz in (-1, 1):
                timber((0.034, h - 0.016, 0.034), (sx * (w / 2 - 0.030), h / 2 - 0.008, sz * (d / 2 - 0.030)), tint=HONEY, skip="b")
        for i in range(3):
            y = 0.055 + i * 0.112
            for sz in (-1, 1):
                timber((w, 0.088, 0.013), (0, y, sz * (d / 2 - 0.0065)), rot=(0, 0, uni(-0.5, 0.5)), tint=HONEY, ends="lr", vary=0.08, bevel=0.0025)
            nails([(sx * (w / 2 - 0.03), y + q, d / 2) for sx in (-1, 1) for q in (-0.022, 0.022)], "f")
            for sx in (-1, 1):
                timber((0.013, 0.088, d - 0.027), (sx * (w / 2 - 0.0065), y, 0), tint=HONEY, vary=0.08, bevel=0.0025)
        for i in range(4):
            timber((w, 0.015, 0.084), (0, h - 0.0085, -d / 2 + 0.045 + i * 0.090), rot=(0, uni(-0.6, 0.6), 0), tint=HONEY, ends="lr", vary=0.08, bevel=0.003)
        nails([(sx * (w / 2 - 0.03), h - 0.001, -d / 2 + 0.045 + i * 0.09 + q) for sx in (-1, 1) for i in range(4) for q in (-0.02, 0.02)])
    return h - 0.001


FX, FZ, FT = -1.24, 0.60, 20
TOP = FLOOR + tea_crate(FX, FZ, FT)


def bun(at):
    """A cinnamon bun: one rope of dough rolled up, pearl sugar on top."""
    with M.at(at, (0, 40, 0)):
        n, pts, rad, crust = 46, [], [], []
        for i in range(n):
            t = i / (n - 1)
            a, r = t * 2 * math.pi * 2.25, 0.047 * (1 - t) + 0.002
            pts.append((r * math.cos(a), 0.017 + 0.019 * t, r * math.sin(a)))
            rad.append(0.0135 - 0.003 * t)
            # golden on top, cinnamon where one turn meets the next
            crust += [srgb("#e2a65c") if math.sin(j * math.pi / 4 + 0.4) > 0.3 else srgb("#8a4a20") for j in range(8)]
        tube(pts, rad, CLOTH, seg=8, tint=crust)
        M.cyl(0.050, 0.012, (0, 0.007, 0), CLOTH, seg=18, tint="#9a5c2a")
        with loose():
            for _ in range(20):
                a, r = uni(0, 6.28), uni(0.004, 0.047)
                M.box((0.005, 0.004, 0.004), (r * math.cos(a), 0.0325 + 0.020 * (1 - r / 0.047), r * math.sin(a)), PAINT, rot=(uni(0, 90), uni(0, 90), 0), bevel=0, tint="#ffffff")


def fika():
    with M.at((FX, TOP, FZ), (0, FT, 0)):
        printed(0.20, 0.16, NEWS, (0.085, 0.002, 0.045), (-90, 0, 12))
        bun((0.085, 0.003, 0.045))
        with loose():
            for _ in range(9):  # crumbs
                M.box((0.004, 0.003, 0.003), (uni(0.13, 0.20), 0.003, uni(-0.02, 0.11)), CLOTH, rot=(0, uni(0, 90), 0), bevel=0, tint="#b0743a")
        # the thermos, its stopper in and its own cup gone
        g, c = "#6fb2d2", CREAM
        M.lathe([(0, 0), (0.038, 0), (0.041, 0.005), (0.041, 0.020), (0.0415, 0.022), (0.0415, 0.205), (0.041, 0.207), (0.036, 0.226), (0.033, 0.232), (0.033, 0.252), (0.022, 0.253), (0.024, 0.272), (0.021, 0.276), (0, 0.277)],
                (-0.135, 0, -0.055), PAINT, seg=22, tint=[STEEL, STEEL, STEEL, STEEL, g, g, STEEL, STEEL, STEEL, STEEL, "#c89a66", "#c89a66", "#c89a66", "#c89a66"])
        for y in (0.055, 0.170):
            M.lathe([(0.0424, y), (0.0424, y + 0.012)], (-0.135, 0, -0.055), PAINT, seg=22, tint=c)
        with M.at((-0.065, 0, 0.085), (0, -35, 0)):
            M.lathe([(0, 0), (0.032, 0), (0.037, 0.006), (0.0385, 0.074), (0.0405, 0.078), (0.0380, 0.079), (0.0355, 0.062), (0, 0.062)], (0, 0, 0), PAINT, seg=20,
                    tint=[CREAM, CREAM, CREAM, CREAM, BLUE, BLUE, "#3b2213", "#3b2213"])
            tube([(0.037, 0.062, 0), (0.060, 0.060, 0), (0.063, 0.036, 0), (0.054, 0.020, 0), (0.037, 0.020, 0)], 0.0042, PAINT, tint=CREAM, smooth_path=3)
        M.anchor("steam", (-0.065, 0.085, 0.085))


fika()


def swallow(fine=True, lean=12, look=0, nod=0):
    """Turned from birch and painted in three colours. Origin between its feet,
    its front to z. lean: from bolt upright (0) to lying (90); the head is level
    all the same. look: where the head turns, nod: how far down."""
    blue, rust, pale = "#2b3c70", "#c2602f", "#fbeeda"
    A, B = (18, 10) if fine else (12, 7)
    body = [(0, -0.070), (0.015, -0.064), (0.030, -0.044), (0.040, -0.016), (0.0425, 0.010), (0.0395, 0.034), (0.0370, 0.044), (0.0365, 0.046), (0.0345, 0.055), (0.0340, 0.057), (0.0300, 0.066), (0.0200, 0.078), (0, 0.084)]

    def coat(y, a):     # a white front, a blue band, and the throat as red as the brow
        if abs(a) < 62 and y > 0.056:
            return rust
        return pale if abs(a) < 88 and y < 0.045 else blue

    def mask(y, a):
        return rust if (y < 0.001 and abs(a) < 70) or (y < 0.012 and abs(a) < 25) else blue
    with M.at((0, 0.0645, 0), (lean, 0, 0)):
        turned(body, (0, 0, 0), PAINT, coat, seg=A)
        for s in (-1, 1):
            # the wings are long, and cross over the tail
            with M.at((s * 0.037, 0.036, -0.012), (14 + s * 2, 0, s * -14), (0.55, 1, 1.15)):
                turned([(0, -0.165), (0.006, -0.140), (0.014, -0.080), (0.019, -0.030), (0.018, -0.006), (0.010, 0.010), (0, 0.014)], (0, 0, 0), PAINT, lambda y, a: blue, seg=B)
            # and the tail is a fork, held level when the bird leans
            with M.at((0, -0.050, -0.010), (lean * 0.23, 0, 0)):
                tube([(s * 0.006, 0.012, 0), (s * 0.016, -0.055, s * 0.004), (s * 0.034, -0.118, s * 0.010), (s * 0.050, -0.170, s * 0.017)], [0.0095, 0.0075, 0.0038, 0.0015], PAINT, seg=5, tint=blue)
        with M.at((0, 0.082, 0.006), (-lean, 0, 0)), M.at(rot=(nod, look, 0)):
            r, n = 0.0335, 10 if fine else 7
            turned([(r * math.sin(math.pi * i / n), -r * math.cos(math.pi * i / n)) for i in range(n + 1)], (0, 0, 0), PAINT, mask, seg=A)
            for s in (-1, 1):
                M.ball(0.0052, (s * 0.0235, 0.0060, 0.0215), PAINT, seg=8 if fine else 6, rings=6 if fine else 4, tint="#070708")
                if fine:
                    M.ball(0.0015, (s * 0.0262, 0.0086, 0.0253), PAINT, seg=5, rings=4, tint="#ffffff")
            M.lathe([(0.0090, 0), (0.0060, 0.007), (0, 0.015)], (0, -0.0015, 0.0310), PAINT, seg=8, rot=(88, 0, 0), tint="#2b2a30")
    for s in (-1, 1):
        tube([(s * 0.013, 0.030, 0.003), (s * 0.014, 0.002, 0.008)], 0.0022, METAL, seg=5, tint="#5a3d2c")
        for a in (-28, 0, 28, 180) if fine else ():
            q = math.radians(a)
            tube([(s * 0.014, 0.002, 0.008), (s * 0.014 + math.sin(q) * 0.015, 0.0018, 0.008 + math.cos(q) * 0.015)], 0.0019, METAL, seg=4, tint="#5a3d2c")


# its own part: it can hop, look round, and think better of it. It stands where
# its tail has room, and has turned its head to the bun
BIRD = (-1.095, BENCH + 0.0305, WZ + 0.075)
with M.part("bird", origin=BIRD):
    with M.at(BIRD, (0, -50, 0), 1.30):
        swallow(lean=66, look=38, nod=20)


def nest(at, turn):
    """A cup of mud, built one beakful after the other, and two who wait."""
    with M.at(at, (0, turn, 0)):
        prof = [(0.030, 0), (0.058, 0.006), (0.076, 0.028), (0.084, 0.052), (0.086, 0.074), (0.080, 0.083), (0.071, 0.080), (0.060, 0.062), (0, 0.050)]
        seg, V, T, Q = 30, [], [], []
        for i, (r, y) in enumerate(prof):
            for j in range(seg):
                a = 2 * math.pi * (j + 0.5 * (i % 2)) / seg
                lump = 1 + (0.085 * math.sin(j * 2.1 + i * 1.7) + 0.05 * math.sin(j * 3.7 + i * 2.9)) * (i < 7)
                V.append((math.sin(a) * r * lump, y + 0.004 * math.sin(j * 1.9 + i), math.cos(a) * r * lump))
                k = 0.80 + 0.26 * noise(j * 0.9, i * 1.7, 1, 5)
                T.append(tuple(c * k for c in srgb("#cfb08a" if i < 7 else "#e2cb9c")))
        for i in range(len(prof) - 1):
            for j in range(seg):
                k = (j + 1) % seg
                Q.append((i * seg + j, i * seg + k, (i + 1) * seg + k, (i + 1) * seg + j))
        M.mesh(V, Q, LIME, tint=T, smooth=True)
        with loose():
            for i in range(16):       # straw in the mud, and hanging out of it
                a, y = uni(-2.2, 2.2), uni(0.020, 0.078)
                p = Vector((math.sin(a) * 0.082, y, math.cos(a) * 0.082))
                M.tube([p, p + Vector((uni(-0.02, 0.02), uni(-0.035, 0.006), 0.010)), p + Vector((uni(-0.04, 0.04), uni(-0.06, 0.0), 0.012))], 0.0013, WOOD, seg=3, tint="#ffe9b0")
            for x, turn_, back in ((-0.033, -12, -14), (0.034, 24, -6)):
                with M.at((x, 0.100, 0.014), (back, turn_, 0), 1.12):
                    M.ball(0.027, (0, 0, 0), PAINT, seg=12, rings=8, tint="#3a4a78")
                    # a beak is four fifths of a young swallow, and it is open
                    rim = [(-0.0255, 0.004, 0.019), (0, -0.0205, 0.047), (0.0255, 0.004, 0.019), (0, 0.0330, 0.043)]
                    gape = [srgb("#c93a22")] + [srgb("#ff9a35")] * 4
                    M.mesh([(0, 0.005, 0.0290)] + rim, [(0, k + 1, (k + 1) % 4 + 1) for k in range(4)], PAINT, tint=gape)
                    M.mesh([(0, 0.005, 0.0240)] + rim, [(0, (k + 1) % 4 + 1, k + 1) for k in range(4)], PAINT, tint="#e8b32c")
                    for k in range(4):
                        M.tube([rim[k], rim[(k + 1) % 4]], 0.0036, PAINT, seg=5, tint="#ffdc45")
                    for q in (-0.9, -0.2, 0.5, 1.1):      # and down that has not come off yet
                        a = Vector((0.020 * math.sin(q), 0.0235, -0.008))
                        M.tube([a, a * 1.35 + Vector((0, 0.004, -0.004)), a * 1.55 + Vector((0.006, 0.006, -0.012))], 0.0012, PAINT, seg=3, tint="#e9e4d8")


NEST = (-0.232, 9.503, 2.058)
with M.at(NEST, scale=1.42):
    nest((0, 0, 0), 14)
# what falls out of a nest, on the beam below it
with loose():
    for x, y, r, L in ((-0.222, 9.462, 0.0070, 0.036), (-0.188, 9.480, 0.0052, 0.018), (-0.268, 9.472, 0.0046, 0.014)):
        M.mesh([(x + math.cos(k * math.pi / 5) * r, y + math.sin(k * math.pi / 5) * r - (L if 5 < k < 10 else 0) * (1 - abs(k - 7.5) / 3), RAFTERS[7] - 0.0253) for k in range(10)], [tuple(range(10))], PAINT, tint="#f6f2e6")

# ---------------------------------------------------------------- on nails and on the stack: a coat, a broom, a wireless


def raincoat(at, turn):
    """Yellow oilskin on a nail, still a little in the shape of its owner."""
    yellow, dark, inside = "#ffd250", "#d09a3a", "#8a6230"
    L = 0.62
    with M.at(at, (0, turn, 0)):
        def f(s, t):
            gap = 0.03 + 0.17 * t ** 1.5                     # it hangs open further down
            a = math.pi / 2 + gap + (2 * math.pi - 2 * gap) * s
            wide = 0.034 + 0.112 * min(1.0, t / 0.30) ** 0.62 + 0.040 * t
            deep = 0.030 + 0.056 * t
            fold = 1 + (0.02 + 0.24 * t) * math.sin(a * 7 + 1.6 * math.sin(t * 3.5)) * min(1, t * 4)
            return math.cos(a) * wide * (1 + 0.45 * (fold - 1)), -0.030 - L * t - 0.012 * t * math.cos(a * 2), math.sin(a) * deep * fold + (0.006 if s > 0.97 else 0)

        def tone(s, t):
            a = math.pi / 2 + 0.1 + 6.0 * s
            return tuple(c * (1 - 0.34 * t * max(0.0, -math.sin(a * 7 + 1.6 * math.sin(t * 3.5)))) for c in srgb(yellow))
        leaf(f, 44, 12, PAINT, tint=tone, back=inside, gap=0.0015)
        for t in (0.13, 0.29, 0.45, 0.61):
            x, y, z = f(0.985, t)
            M.cyl(0.0095, 0.005, (x + 0.010, y, z + 0.004), PAINT, seg=10, rot=(84, 0, 0), tint="#2b2622")
        for sx in (-1, 1):      # pockets, and sleeves with a turned-back cuff
            x, y, z = f(0.115 if sx < 0 else 0.885, 0.70)
            M.box((0.074, 0.020, 0.007), (x, y, z + 0.007), PAINT, rot=(6, sx * 24, 0), tint=dark, bevel=0.002)
            tube([(sx * 0.070, -0.090, 0.000), (sx * 0.132, -0.165, 0.012), (sx * 0.176, -0.290, 0.026), (sx * 0.186, -0.420, 0.050)], [0.030, 0.036, 0.031, 0.035], PAINT, seg=9, tint=yellow, smooth_path=3)
            M.lathe([(0, -0.006), (0.032, -0.006), (0.033, -0.014), (0.039, -0.014), (0.040, 0.012), (0.034, 0.016)], (sx * 0.186, -0.412, 0.048), PAINT, seg=12, rot=(-10, 0, sx * 3), tint=[INK, INK, dark, dark, dark, dark])
        # the hood, fallen forward, and the loop it all hangs by
        leaf(lambda s, t: ((s - 0.5) * (0.055 + 0.085 * math.sin(t * 2.6)), -0.012 - 0.115 * t, 0.012 + 0.052 * math.sin(math.pi * min(1, t * 1.02)) * (1 - (2 * s - 1) ** 2 * 0.7)), 8, 7, PAINT, tint=inside, back=yellow)
        tube([(-0.012, -0.018, 0.010), (-0.006, 0.010, 0.002), (0.006, 0.010, 0.002), (0.012, -0.018, 0.010)], 0.0028, CLOTH, seg=5, tint=INK)
        M.cyl(0.0035, 0.07, (0, 0.008, -0.014), METAL, seg=6, rot=(82, 0, 0), tint=IRON)


raincoat((-2.17, 8.070, RAFTERS[3] + 0.060), 12)


def broom(at, turn):
    with M.at(at, (0, turn, 2.2)):
        M.cyl(0.0125, 1.10, (0, -0.55, 0), WOOD, seg=10, tint=HONEY)
        tube([(0, -0.020, 0.012), (0.004, 0.012, 0.006), (0, 0.030, -0.004), (-0.004, 0.012, -0.012), (0, -0.020, -0.012)], 0.0024, CLOTH, seg=4, tint=RED)
        timber((0.30, 0.040, 0.062), (0, -1.115, 0), ends="lr", tint=USED, bevel=0.008)
        for i in range(15):     # bristles, a tuft at a time
            for z in (-0.016, 0.016):
                M.cyl(0.0125, 0.085, (-0.135 + i * 0.0193, -1.172, z * 1.25), CLOTH, r2=0.0085, seg=6, rot=(z * -260, 0, (i - 7) * 1.5), tint=R.choice(["#c99a55", "#b98746", "#d8ad69"]))


broom((-1.62, 8.560, RAFTERS[4] + 0.036), 24)


def wireless(at, turn):
    """A small radio in a walnut case. Somebody forgot to turn it off."""
    with M.at(at, (0, turn, 0)):
        M.box((0.31, 0.19, 0.105), (0, 0.105, 0), WOOD, tint=WALNUT, bevel=0.014, seg=2)
        for sx in (-1, 1):
            M.box((0.05, 0.014, 0.09), (sx * 0.11, 0.007, 0), PAINT, tint=INK, bevel=0.003, skip="b")
        M.box((0.275, 0.155, 0.004), (0, 0.105, 0.0530), PAINT, tint=CREAM, bevel=0.0015)
        M.box((0.145, 0.120, 0.002), (-0.055, 0.105, 0.0555), CLOTH, tint="#b0894e", bevel=0, skip="k")
        for i in range(6):
            M.box((0.147, 0.0055, 0.006), (-0.055, 0.056 + i * 0.0196, 0.0580), WOOD, tint=USED, bevel=0.0015, skip="k")
        M.quad((0.088, 0.026), (0.076, 0.146, 0.0558), "bulb")
        for i in range(9):      # the scale, and where it is tuned
            M.box((0.0016, 0.011 if i % 2 else 0.017, 0.001), (0.040 + i * 0.009, 0.148, 0.0568), PAINT, tint=INK, bevel=0, skip="k")
        M.box((0.0026, 0.026, 0.0014), (0.0885, 0.146, 0.0572), PAINT, tint=RED, bevel=0, skip="k")
        for x, r in ((0.051, 0.0165), (0.101, 0.0165), (0.076, 0.010)):
            M.cyl(r, 0.018, (x, 0.088 if r > 0.012 else 0.058, 0.063), PAINT, seg=14, rot=(90, 0, 0), tint="#3a2a20", bevel=0.003)
        tube([(-0.105, 0.203, 0), (-0.100, 0.207, -0.036), (0, 0.207, -0.040), (0.100, 0.207, -0.036), (0.105, 0.203, 0)], 0.0065, PAINT, seg=6, tint="#6b3f2a", smooth_path=3)
        # its aerial, drawn out as far as it goes: there is a football match on
        a, b = Vector((0.140, 0.190, -0.040)), Vector((0.300, 0.930, -0.095))
        for p, q, r in ((0, 0.36, 0.0044), (0.35, 0.70, 0.0034), (0.69, 1, 0.0024)):
            tube([a.lerp(b, p), a.lerp(b, q)], r, METAL, seg=6, tint="#eef1f4")
        M.ball(0.0075, b, METAL, seg=7, rings=5, tint="#eef1f4")


wireless((-2.30, STACK, -0.32), 48)
printed(0.125, 0.167, CALENDAR, (-KNEE + 0.0022, 7.475, 1.02), (0, 90, 1.5), curl=0.012, nu=2)
nails([(-KNEE + 0.003, 7.552, 1.02)], "r", r=0.005, tint=RED)
# a drawing somebody small has made of it all
printed(0.155, 0.120, DRAWING, (0.403, 8.060, BACK + 0.0045), (0, 0, -3), curl=0.010, nu=2)
for sx in (-1, 1):
    M.ball(0.0062, (0.403 + sx * 0.066, 8.109 - sx * 0.003, BACK + 0.007), PAINT, seg=8, rings=5, squash=0.7, rot=(90, 0, 0), tint=YELLOW)

# ---------------------------------------------------------------- meanwhile, on the floor: another builder
# Somebody lives here already, and has been watching how it is done.

SITE = -1.60, 1.80


def match(a, b, r=0.0022, head=RED):
    a, b = Vector(a), Vector(b)
    with loose(), along(a, b) as L:
        M.box((r * 2, r * 2, L), (0, 0, 0), WOOD, tint="#fff0d4", bevel=0, grain="z")
        if head:
            M.ball(r * 1.9, (0, 0, L / 2), PAINT, seg=6, rings=5, squash=1.5, rot=(90, 0, 0), tint=head)


def lolly(a, b, w=0.0135, up=(0, 1, 0)):
    """An ice-lolly stick makes a good plank."""
    with along(a, b, up) as L:
        k = [(math.cos(q) * w / 2, math.sin(q) * w / 2) for q in [i * math.pi / 5 for i in range(6)]]
        with M.at(rot=(-90, 0, 0)):
            prism([(x, y + L / 2 - w / 2) for x, y in k] + [(-x, -y - L / 2 + w / 2) for x, y in k], -0.0013, 0.0013, WOOD, bevel=0, tint=R.choice(["#fff0d4", "#f3dcb4", "#fbe6c4"]), grain="y")


def small_house():
    w, y0, y1, z0, z1 = 0.130, 0.060, 0.190, -0.090, 0.090        # half width, eaves, ridge, back, front
    timber((0.32, 0.024, 0.215), (0, 0.012, 0), ends="lr", tint=HONEY)
    y0, y1 = y0 + 0.024, y1 + 0.024
    # posts of offcut, matches for rafters, a pencil for a ridge
    for sx in (-1, 1):
        for z in (z0, 0.0, z1):
            M.box((0.013, y0 - 0.024, 0.013), (sx * (w - 0.012), (y0 + 0.024) / 2, z), WOOD, tint=USED, bevel=0.001)
        match((sx * (w - 0.012), y0 + 0.002, z0 - 0.010), (sx * (w - 0.012), y0 + 0.002, z1 + 0.014), r=0.0030, head=None)
        for i in range(6):
            z = z0 + (z1 - z0) * i / 5
            match((sx * 0.004, y1 - 0.006, z), (sx * (w + 0.012), y0 - 0.004, z), r=0.0026)
    with M.at((0, y1 + 0.001, 0.010), (90, 0, 0)):
        M.lathe([(0, -0.118), (0.0052, -0.116), (0.0052, 0.086), (0.0014, 0.103), (0, 0.105)], (0, 0, 0), PAINT, seg=6, tint=[BLUE, BLUE, BLUE, "#ecd3a6", INK])
    # the left side of the roof is laid, the right one waits; the back wall is begun
    run = math.hypot(w + 0.012, y1 - y0 - 0.002)
    dx, dy = (w + 0.012) / run, (y1 - y0 - 0.002) / run
    for i in range(8):
        d = 0.018 + i * 0.0205
        x, y = -d * dx - 0.0045 * dy, y1 - d * dy + 0.0045 * dx
        lolly((x, y, z0 - 0.022 + uni(-0.004, 0.004)), (x, y, z1 + 0.014 + uni(-0.006, 0.004)), w=0.0185, up=(-dy, dx, 0))
    for i in range(3):
        d = 0.045 + i * 0.047
        x, y = d * dx + 0.0045 * dy, y1 - d * dy + 0.0045 * dx
        match((x, y, z0 - 0.006), (x, y, z1 + 0.012), r=0.0020)
    for i in range(7):
        x = -w + 0.026 + i * 0.0185
        top = y1 - (y1 - y0) * abs(x) / w - 0.008
        lolly((x, 0.024, z0 - 0.004), (x, min(top, [9, 9, 9, 9, 0.150, 0.110, 0.125][i]), z0 - 0.004), w=0.0175, up=(0, 0, 1))
    # a rag for a tarpaulin
    def rag(a, b):
        d = 0.020 + 0.105 * b
        x, y = d * dx + 0.0085 * dy, y1 - d * dy + 0.0085 * dx
        q = 0.004 * math.sin(a * 15 + b * 3) + 0.03 * max(0.0, a - 0.5) * max(0.0, b - 0.4)
        return x + q * dy, y + q * dx, z0 - 0.004 + 0.098 * a
    leaf(rag, 10, 8, CLOTH, tint="#7fb4da")
    # a flat battery and the bulb out of a torch: one harsh work lamp
    with loose(), M.at((0.085, 0.024, 0.045), (0, -20, 0)):
        M.box((0.050, 0.048, 0.019), (0, 0.024, 0), PAINT, tint="#2c5f9e", bevel=0.002, skip="b")
        M.box((0.0516, 0.016, 0.0206), (0, 0.024, 0), PAINT, tint=YELLOW, bevel=0.001, skip="b")
        for sx, L in ((-1, 0.014), (1, 0.024)):
            M.box((0.007, L, 0.0012), (sx * 0.013, 0.048 + L / 2, 0), METAL, rot=(0, 0, sx * -12), tint=BRASS, bevel=0)
        tube([(-0.011, 0.060, 0), (-0.030, 0.080, 0.004), (-0.044, 0.078, 0.0), (-0.050, 0.070, 0)], 0.0011, PAINT, seg=4, tint=RED, smooth_path=3)
        tube([(0.010, 0.070, 0), (-0.012, 0.096, 0.003), (-0.040, 0.092, 0.002), (-0.050, 0.076, 0)], 0.0011, PAINT, seg=4, tint=INK, smooth_path=3)
        M.cyl(0.0052, 0.012, (-0.050, 0.069, 0), METAL, seg=10, tint=BRASS)
        M.ball(0.0078, (-0.050, 0.055, 0), "bulb", seg=10, rings=8)
        M.anchor("mouse_lamp", (-0.050, 0.052, 0.0))
    # a thimble for a bucket, a cotton reel, matches in stick
    with loose():
        M.lathe([(0.0082, 0), (0.0095, 0.0006), (0.0098, 0.003), (0.0080, 0.020), (0.0050, 0.0225), (0, 0.0228)], (0.010, 0.024, 0.076), METAL, seg=12, tint=STEEL)
    with loose(), M.at((-0.205, 0.0, 0.070), (0, 30, 0)):
        M.lathe([(0, 0), (0.017, 0), (0.017, 0.004), (0.011, 0.007), (0.0125, 0.009), (0.0125, 0.029), (0.011, 0.031), (0.017, 0.034), (0.017, 0.038), (0.004, 0.038), (0, 0.030)], (0, 0, 0), WOOD, seg=16, tint=[HONEY] * 4 + [RED] * 2 + [HONEY] * 5)
    for layer in range(4):
        for i in range(5):
            c = -0.020 + i * 0.010
            y = 0.0024 + layer * 0.0046
            a, b = ((-0.034, y, c), (0.034, y, c)) if layer % 2 else ((c, y, -0.034), (c, y, 0.034))
            with M.at((-0.215, 0, -0.020), (0, -12, 0)):
                match(a, b, r=0.0022)


with M.at((SITE[0], FLOOR, SITE[1]), (0, 14, 0), 1.12):
    small_house()
TINY = M.anchors["mouse_lamp"]["at"]


def mouse():
    """Upright, a match on the shoulder, half an acorn for a hard hat."""
    fur, belly, pink = "#c9b5a2", "#fff4e2", "#f2b8a8"
    turned([(0, 0), (0.0125, 0.001), (0.0180, 0.009), (0.0185, 0.020), (0.0150, 0.032), (0.0098, 0.041), (0, 0.045)], (0, 0, 0), PAINT, lambda y, a: belly if abs(a) < 42 else fur, seg=16)
    with M.at((0, 0.051, 0.002), (-6, 10, 0)):
        M.ball(0.0130, (0, 0, 0), PAINT, seg=14, rings=10, tint=fur)
        M.lathe([(0.0105, 0), (0.0078, 0.0075), (0.0032, 0.0150), (0, 0.0165)], (0, -0.002, 0.0045), PAINT, seg=12, rot=(84, 0, 0), tint=[fur, fur, belly, belly])
        M.ball(0.0026, (0, -0.0008, 0.0215), PAINT, seg=7, rings=5, tint=pink)
        for s in (-1, 1):
            M.ball(0.0024, (s * 0.0070, 0.0030, 0.0114), PAINT, seg=8, rings=6, tint="#0b0b0c")
            M.ball(0.0007, (s * 0.0074, 0.0043, 0.0134), PAINT, seg=5, rings=4, tint="#ffffff")
            with M.at((s * 0.0125, 0.0085, -0.003), (0, s * 24, s * -24)):
                M.cyl(0.0088, 0.0022, (0, 0, 0), PAINT, seg=12, rot=(90, 0, 0), tint=fur)
                M.cyl(0.0062, 0.0008, (0, 0, 0.0014), PAINT, seg=10, rot=(90, 0, 0), tint=pink)
            for q in (-14, 4):
                tube([(s * 0.004, -0.002, 0.017), (s * 0.017, -0.002 + q * 0.0003, 0.018)], 0.0003, PAINT, seg=3, tint=INK)
        M.lathe([(0.0125, 0), (0.0136, 0.0016), (0.0118, 0.0070), (0.0062, 0.0108), (0.0016, 0.0118), (0.0014, 0.0155), (0, 0.0158)], (0, 0.0072, -0.001), WOOD, seg=14, tint="#8a5a32")
    for s in (-1, 1):
        M.ball(0.0052, (s * 0.0085, 0.0022, 0.0125), PAINT, seg=8, rings=5, squash=0.5, tint=pink)
    # one paw holds the match, the other points
    tube([(0.0125, 0.0335, 0.004), (0.0195, 0.0285, 0.0105), (0.0150, 0.0330, 0.0165)], 0.0030, PAINT, seg=6, tint=fur, smooth_path=2)
    tube([(-0.0125, 0.0335, 0.004), (-0.0225, 0.0330, 0.0110), (-0.0300, 0.0375, 0.0150)], 0.0030, PAINT, seg=6, tint=fur, smooth_path=2)
    match((0.0130, 0.0270, 0.0270), (0.0190, 0.0590, -0.0330), r=0.0019)
    tube([(0, 0.006, -0.015), (0.004, 0.004, -0.030), (0.018, 0.003, -0.042), (0.032, 0.006, -0.040), (0.040, 0.016, -0.034)], [0.0028, 0.0024, 0.0019, 0.0014, 0.0008], PAINT, seg=6, tint=pink, smooth_path=4)


MOUSE = (-1.315, FLOOR, 1.965)
with M.part("mouse", origin=MOUSE, baked=False):
    with M.at(MOUSE, (0, -34, 0), 1.42):
        mouse()

# ---------------------------------------------------------------- a plumb line, to see what is upright

PLUMB = (1.0745, 8.905, 1.66)
with M.part("plumb", origin=PLUMB):
    with M.at(PLUMB):
        tube([(0, 0, 0), (0, -1.705, 0)], 0.0028, CLOTH, seg=5, tint=CREAM)
        M.lathe([(0, -1.850), (0.0050, -1.832), (0.0205, -1.775), (0.0215, -1.752), (0.0190, -1.742), (0.0190, -1.730), (0.0090, -1.722), (0.0080, -1.704), (0, -1.702)], (0, 0, 0), METAL, seg=16, tint=BRASS)
M.cyl(0.004, 0.045, (PLUMB[0] - 0.006, PLUMB[1] + 0.003, PLUMB[2]), METAL, seg=6, rot=(0, 0, 78), tint=IRON)

# ---------------------------------------------------------------- the toolbox, open


def toolbox(x, z, turn):
    w, d, h, t = 0.46, 0.20, 0.17, 0.005
    tin = "#4f8fb0"
    with M.at((x, FLOOR, z), (0, turn, 0)):
        M.box((w, t, d), (0, 0.010, 0), PAINT, tint=tin, bevel=0)
        for s in (-1, 1):
            M.box((w, h, t), (0, h / 2 + 0.008, s * (d / 2)), PAINT, tint=tin, bevel=0.0015)
            M.box((t, h, d), (s * (w / 2), h / 2 + 0.008, 0), PAINT, tint=tin, bevel=0.0015)
            # a tray swung out on two arms to each side
            ty, tz = h + 0.055, s * (d / 2 + 0.055)
            M.box((w - 0.02, t, 0.10), (0, ty, tz), PAINT, tint=tin, bevel=0)
            for q in (-1, 1):
                M.box((w - 0.02, 0.045, 0.004), (0, ty + 0.022, tz + q * 0.05), PAINT, tint=tin, bevel=0.001)
                M.box((0.004, 0.044, 0.10), (q * (w / 2 - 0.01), ty + 0.0215, tz), PAINT, tint=tin, bevel=0.001)
                a, b = Vector((q * (w / 2 + 0.006), h * 0.60, s * 0.040)), Vector((q * (w / 2 + 0.006), ty + 0.020, tz))
                with along(a, b, up=(1, 0, 0)) as L:
                    M.box((0.016, 0.003, L), (0, 0, 0), METAL, tint=STEEL, bevel=0)
            for q in (-0.12, 0.02, 0.13):
                M.box((0.003, 0.034, 0.094), (q, ty + 0.018, tz), PAINT, tint=tin, bevel=0)
        # screws in one tray, a rule and pencils in the other
        with loose():
            for _ in range(26):
                M.box((0.018, 0.004, 0.004), (uni(-0.20, -0.13), h + 0.062 + uni(0, 0.008), d / 2 + 0.055 + uni(-0.035, 0.035)), METAL, rot=(0, uni(0, 180), uni(-15, 15)), bevel=0, tint=R.choice([BRASS, STEEL, "#8d8f93"]))
            for i, c in enumerate((RED, YELLOW, BLUE)):
                M.cyl(0.0042, 0.15, (0.075, h + 0.064, d / 2 + 0.030 + i * 0.013), PAINT, seg=6, rot=(0, uni(-6, 6), 90), tint=c)
        printed(0.17, 0.016, RULE, (0.06, h + 0.068, -d / 2 - 0.055), (-90, 0, 5))
        # what stands in the middle, handles up
        for x_, z_, L, c, lean in ((-0.17, 0.03, 0.12, YELLOW, 9), (-0.13, -0.045, 0.14, RED, -8), (-0.085, 0.02, 0.11, YELLOW, 4), (-0.045, -0.03, 0.13, BLUE, -14), (0.17, -0.05, 0.13, GREEN, 12)):
            with M.at((x_, 0.05, z_), (uni(-8, 8), 0, lean)):
                M.cyl(0.0035, L, (0, L / 2, 0), METAL, seg=6, tint=STEEL)
                M.lathe([(0, 0), (0.009, 0.002), (0.0135, 0.020), (0.0115, 0.055), (0.0145, 0.080), (0.011, 0.094), (0, 0.096)], (0, L, 0), PAINT, seg=9, tint=c)
        # a hammer leaning out over the side
        with M.at((0.115, 0.03, 0.02), (9, 20, -24)):
            M.lathe([(0, 0), (0.011, 0.002), (0.014, 0.06), (0.010, 0.15), (0.011, 0.27), (0, 0.272)], (0, 0, 0), WOOD, seg=10, tint=HONEY)
            M.lathe([(0, -0.050), (0.012, -0.050), (0.014, -0.044), (0.012, -0.026), (0.012, 0.018), (0.004, 0.062), (0, 0.063)], (0, 0.272, 0), METAL, seg=10, rot=(0, 0, 90), tint="#7f8287")


toolbox(-0.06, -0.72, 14)

# ---------------------------------------------------------------- out on the joists


def spirit_level(at, rot, L=0.86):
    with M.at(at, rot):
        M.box((L, 0.052, 0.026), (0, 0.026, 0), PAINT, tint=RED, bevel=0.003)
        for s in (-1, 1):
            M.box((0.014, 0.055, 0.029), (s * L / 2, 0.026, 0), PAINT, tint=INK, bevel=0.002)
        for x, q in ((0, 90), (-0.32, 0), (0.32, 45)):
            M.box((0.074, 0.030, 0.0285), (x, 0.030, 0), PAINT, tint="#f3efe2", bevel=0.002)
            M.cyl(0.0105, 0.055, (x, 0.032, 0.0055), PAINT, seg=10, rot=(0, 0, q), tint="#b9dc3c")
            M.cyl(0.0112, 0.010, (x + (0.004 if q == 90 else 0), 0.032, 0.0055), PAINT, seg=10, rot=(0, 0, q), tint="#e9f7a6")


spirit_level((1.66, FLOOR - 0.0245, 1.905), (0, 7, 0))


def cable_drum(x, z, turn, y=FLOOR):
    """Orange cable on a wooden drum, standing on its rims."""
    r = 0.165
    with M.at((x, y + r, z), (0, turn, 0)):
        for s in (-1, 1):
            with M.at(rot=(0, 0, 24 * s)):
                for i in range(4):
                    lo, hi = -r + r * i / 2 + 0.0012, -r + r * (i + 1) / 2 - 0.0012
                    side = [(math.sqrt(max(4e-6, r * r - y * y)), y) for y in (lo + (hi - lo) * q / 5 for q in range(6))]
                    prism(side + [(-a, b) for a, b in side[::-1]], s * 0.075 - 0.009, s * 0.075 + 0.009, WOOD, bevel=0.0018, tint=HONEY, vary=0.06)
                with M.at((0, 0, s * 0.0845), (90, 0, 0)):
                    M.cyl(0.030, 0.003, (0, 0, 0), METAL, seg=16, tint=IRON)
                    M.cyl(0.017, 0.0042, (0, 0, 0), PAINT, seg=12, tint="#0c0a0a")
                for q in range(4):
                    a = q * math.pi / 2 + 0.55
                    bolt((math.cos(a) * 0.088, math.sin(a) * 0.088, s * 0.084), (0, 0, s), r=0.0065, tint=ZINC)
        rows = []
        for i in range(9):
            y0 = -0.064 + i * 0.0142
            rows += [(0.106, y0), (0.113, y0 + 0.0045), (0.113, y0 + 0.0097), (0.106, y0 + 0.0142)]
        M.lathe(rows, (0, 0, 0), PAINT, seg=22, rot=(90, 0, 0), tint=ORANGE)


cable_drum(0.80, 1.44, 9)
timber((0.075, 0.032, 0.06), (0.672, FLOOR + 0.016, 1.455), (0, 6, 0), ends="lr")      # so that it stays

# the ladder: up through the hole, out of the picture
LADDER = 3.62
with M.at((0.885, FLOOR, -0.87), (-15, 2.0, 0)):
    for s in (-1, 1):
        timber((0.030, LADDER, 0.068), (s * 0.182, LADDER / 2, 0), (0, 0, s * 0.45), ends="t", tint="#f0d7ae", skip="b", grain="y")
    for i in range(12):
        y = 0.27 + i * 0.283
        M.cyl(0.0145, 0.40 - i * 0.004, (0, y, 0), WOOD, seg=10, rot=(0, uni(0, 90), 90), tint=HONEY)
    for i in range(12):     # it has been to other jobs
        s, y = R.choice((-1, 1)), uni(0.3, 2.4)
        M.box((0.012, uni(0.01, 0.05), 0.001), (s * 0.182 + uni(-0.006, 0.006), y, 0.0346 + i * 0.0001), PAINT, bevel=0, tint=R.choice(COLOURS), skip="k")


# the new window, taped up, waiting under its hole


def new_window():
    # turned a little from the wall: square to it, it would throw the lamp straight
    # at the page's camera, a white hole instead of a window
    w, h, t = 0.60, 0.80, 0.052
    with M.at((1.55, FLOOR + h / 2 - 0.004, BACK + 0.205), (-13.5, -10, 0)):
        for s in (-1, 1):
            M.box((t, h, 0.058), (s * (w / 2 - t / 2), 0, 0), PAINT, tint="#fffdf6")
            M.box((w - 2 * t, t, 0.058), (0, s * (h / 2 - t / 2), 0), PAINT, tint="#fffdf6")
            M.box((0.012, h - 2 * t, 0.016), (s * (w / 2 - t - 0.006), 0, 0.012), PAINT, tint="#e6e1d2", bevel=0.003)
        M.box((0.034, h - 2 * t, 0.044), (0, 0, 0), PAINT, tint="#fffdf6")
        M.box((w - 2 * t, 0.026, 0.036), (0, 0.11, 0), PAINT, tint="#fffdf6")
        M.quad((w - 2 * t, h - 2 * t), (0, 0, -0.004), "glass")
        # tape round the frame, two crosses on the panes
        u0, v0, u1, v1 = TAPE
        for a, b, z in (((-w / 2 + 0.026, -0.36), (-w / 2 + 0.026, 0.30), 0.0300), ((w / 2 - 0.026, -0.24), (w / 2 - 0.026, 0.385), 0.0300), ((-0.20, -h / 2 + 0.026), (0.285, -h / 2 + 0.026), 0.0302)):
            L = math.dist(a, b)
            printed(L, 0.034, (u0, v0, u0 + (u1 - u0) * min(1, L / 0.70), v1), ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, z), (0, 0, math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))))
        for x, y, q in ((-0.125, -0.13, 58), (-0.125, -0.13, -57), (0.13, -0.13, 57), (0.13, -0.13, -59)):
            M.box((0.44, 0.026, 0.0012), (x, y, 0.0005 + 0.0006 * (q < 0)), CLOTH, rot=(0, 0, q), bevel=0, tint="#ecdba8", skip="k")
        printed(0.115, 0.073, TAG, (0.135, 0.235, 0.002), (0, 0, -4))
        # cardboard on the corners
        for sx, sy in ((-1, 1), (1, 1), (1, -1), (-1, -1)):
            M.box((0.115, 0.012, 0.078), (sx * (w / 2 - 0.048), sy * (h / 2 + 0.005), 0), LIME, tint="#b98f5c", bevel=0.002)
            M.box((0.012, 0.115, 0.0765), (sx * (w / 2 + 0.005), sy * (h / 2 - 0.048), 0), LIME, tint="#b98f5c", bevel=0.002)
            M.box((0.100, 0.100, 0.003), (sx * (w / 2 - 0.045), sy * (h / 2 - 0.045), 0.0385), LIME, tint="#c49a66", bevel=0.001)


new_window()


def cable_coil(at, rot, r=0.15):
    pts = []
    for i in range(6 * 18 + 1):
        a = i / 18 * 2 * math.pi
        q = r * (1 + 0.05 * math.sin(i * 0.23) + 0.03 * math.sin(i * 0.61))
        pts.append((q * 0.82 * math.sin(a), q * 1.12 * math.cos(a), 0.018 + 0.010 * math.sin(i * 0.37)))
    with M.at(at, rot):
        tube(pts, 0.0058, PAINT, seg=5, tint=ORANGE)
        tube([(0.0, r * 1.04, 0.0), (0, r * 1.14, 0.028), (0.0, r * 1.24, 0.022), (0, r * 1.22, 0.002), (0, r * 1.06, 0.0)], 0.0065, CLOTH, seg=5, tint="#2b2b30")
        M.cyl(0.005, 0.07, (0, r * 1.09, 0.02), METAL, seg=6, rot=(90, 0, 0), tint=IRON)


cable_coil((2.30, 7.66, BACK), (0, 0, 3))

# ---------------------------------------------------------------- the work lamp

LX, LZ = 1.45, 0.98
HEADS = 7.98
LAMP_YELLOW = "#ffc844"


def work_lamp():
    legs = [(LX + 0.02, LZ + 0.395), (LX - 0.375, LZ - 0.225), (LX + 0.385, LZ - 0.225)]
    y = LAMP_YELLOW
    tube([(LX, FLOOR + 0.22, LZ), (LX, HEADS - 0.05, LZ)], 0.0155, PAINT, seg=10, tint=y)
    tube([(LX, FLOOR + 0.75, LZ), (LX, FLOOR + 1.02, LZ)], 0.0205, PAINT, seg=10, tint=y)
    M.cyl(0.027, 0.045, (LX, FLOOR + 0.80, LZ), PAINT, seg=12, tint=INK)
    M.cyl(0.025, 0.040, (LX, FLOOR + 1.03, LZ), PAINT, seg=12, tint=INK)
    tube([(LX + 0.02, FLOOR + 1.03, LZ), (LX + 0.065, FLOOR + 1.03, LZ + 0.01)], 0.006, PAINT, seg=6, tint=INK)
    M.ball(0.013, (LX + 0.07, FLOOR + 1.03, LZ + 0.01), PAINT, seg=8, rings=6, tint=INK)
    for lx, lz in legs:
        d = Vector((lx - LX, 0, lz - LZ))
        n = d.normalized()
        top, foot = Vector((LX, FLOOR + 0.80, LZ)) + n * 0.024, Vector((lx, FLOOR + 0.012, lz))
        tube([top, foot], 0.0115, PAINT, seg=8, tint=y)
        mid = top.lerp(foot, 0.52)
        tube([Vector((LX, FLOOR + 0.30, LZ)), mid], 0.007, PAINT, seg=6, tint=y)
        M.cyl(0.016, 0.026, (lx, FLOOR + 0.013, lz), PAINT, seg=10, tint=INK)
    # the yoke
    a = Vector((-0.42, 0, 0.91)).normalized()
    p = Vector((LX, HEADS - 0.05, LZ))
    tube([p - a * 0.23, p + a * 0.23], 0.012, PAINT, seg=8, tint=y)
    return p - a * 0.18, p + a * 0.18


def lamp_head(at, look):
    """A flood lamp: yellow housing, black rim, wires over the glass."""
    d = (Vector(look) - Vector(at)).normalized()
    c = Vector(at) + Vector((0, 0.085, 0))
    with along(c, c + d):
        with M.at((0, 0, -0.5)):
            y = LAMP_YELLOW
            prism([(-0.115, -0.085), (0.115, -0.085), (0.115, 0.085), (-0.115, 0.085)], -0.030, 0.045, PAINT, bevel=0.010, tint=y)
            prism([(-0.085, -0.060), (0.085, -0.060), (0.085, 0.060), (-0.085, 0.060)], -0.075, -0.028, PAINT, bevel=0.008, tint=y)
            for i in range(5):
                M.box((0.15, 0.006, 0.030), (0, -0.044 + i * 0.022, -0.080), PAINT, tint=INK, bevel=0.001)
            ring_prism([(-0.124, -0.094), (0.124, -0.094), (0.124, 0.094), (-0.124, 0.094)], [(-0.100, -0.070), (0.100, -0.070), (0.100, 0.070), (-0.100, 0.070)], 0.040, 0.058, PAINT, tint=INK)
            M.quad((0.200, 0.140), (0, 0, 0.0475), "bulb")
            for x in (-0.055, 0, 0.055):
                tube([(x, -0.076, 0.058), (x, -0.050, 0.074), (x, 0.050, 0.074), (x, 0.076, 0.058)], 0.0022, METAL, seg=5, tint=IRON)
            tube([(-0.098, 0, 0.074), (0.098, 0, 0.074)], 0.0022, METAL, seg=5, tint=IRON)
            # its handle, and the bow it turns in
            tube([(-0.05, 0.085, -0.01), (-0.05, 0.125, -0.012), (0.05, 0.125, -0.012), (0.05, 0.085, -0.01)], 0.0065, PAINT, seg=6, tint=INK, smooth_path=3)
            tube([(-0.126, 0, 0.0), (-0.128, -0.095, 0.0), (0, -0.103, 0), (0.128, -0.095, 0.0), (0.126, 0, 0.0)], 0.0055, METAL, seg=6, tint=IRON)
            for s in (-1, 1):
                M.cyl(0.015, 0.014, (s * 0.128, 0, 0), PAINT, seg=10, rot=(0, 0, 90), tint=INK)
    return c + d * 0.13, d


hb, hf = work_lamp()
AIM_BACK, AIM_FRONT = (-0.75, 8.05, -2.2), (-1.35, 7.15, 3.20)
LAMP_A, _ = lamp_head(hb, AIM_BACK)
LAMP_B, _ = lamp_head(hf, AIM_FRONT)

# its cable: down the mast, over the open joists, up on the drum
tube([hb + Vector((0.05, 0.05, 0.02)), (LX + 0.05, HEADS - 0.12, LZ - 0.02), (LX + 0.030, 7.65, LZ + 0.02), (LX - 0.026, 7.43, LZ + 0.012), (LX + 0.026, 7.22, LZ + 0.02), (LX - 0.02, 7.04, LZ + 0.05),
      (1.36, 6.90, 1.12), (1.29, 6.812, 1.21), (1.22, 6.818, 1.29), (1.15, 6.862, 1.375), (1.06, 6.858, 1.44), (0.985, 6.875, 1.455), (0.922, 6.935, 1.44)],
     0.0056, PAINT, seg=6, tint=ORANGE, smooth_path=6)

# a bare bulb from the ridge: its own part, it can swing
CORD = (0.035, 9.845, -0.62)
BULB = (0.035, 8.28, -0.62)
with M.part("lamp", origin=CORD):
    x, y, z = BULB
    tube([CORD, (x, 9.2, z), (x, y + 0.115, z)], 0.0045, PAINT, seg=6, tint=INK)
    M.lathe([(0.013, 0.044), (0.021, 0.046), (0.021, 0.052), (0.019, 0.055), (0.019, 0.100), (0.016, 0.112), (0.006, 0.120)], (x, y, z), PAINT, seg=14, tint=["#3a2f28"] * 4 + [INK] * 3)
    M.lathe([(0, -0.048), (0.016, -0.044), (0.029, -0.030), (0.034, -0.010), (0.031, 0.010), (0.021, 0.030), (0.014, 0.046)], (x, y, z), "bulb", seg=16)
M.box((0.05, 0.05, 0.05), (0.035, 9.862, -0.62), PAINT, tint=INK, bevel=0.006)
tube([(0.036, 9.88, -0.62), (0.036, 9.93, -0.60), (0.034, 9.95, -0.3), (0.034, 9.93, 0.5), (0.034, 9.96, 1.4), (0.034, 9.94, 2.1)], 0.0045, PAINT, seg=5, tint=INK, smooth_path=4)

# ---------------------------------------------------------------- what comes in from the garden
# The roof is open to it, and the garden is life-size.


def dust(x, z):
    """How high the sawdust lies over the rough boards to the right: the wind
    has swept it up against the low wall."""
    q = max(0.0, (x - 1.58 - 0.20 * math.sin(z * 2.1 + 0.6)) / 1.13)
    a = 0.30 * math.exp(-((z - 0.42) / 0.62) ** 2) + 0.20 * math.exp(-((z + 1.45) / 0.42) ** 2) + 0.05
    h = a * q ** 1.45 * max(0.0, min(1.0, (1.95 - z) * 1.6)) * max(0.0, min(1.0, (z + 2.20) * 5))
    return SUB - 0.006 + h + (0.016 * noise(x, z, 4.2, 2) + 0.006 * noise(x, z, 13, 3)) * min(1, h * 14)


ground(dust, 1.50, 2.695, 17, -2.17, 1.95, 56, LIME, keep=lambda x, z, y: y > SUB - 0.004,
       tint=lambda x, y, z: tuple(c * (0.88 + 0.20 * noise(x, z, 24, 4) - 0.10 * (y < SUB + 0.03)) for c in srgb(SAWDUST)))
flecks(1.95, 0.55, 0.55, 260, y=SUB, stretch=1.3)
flecks(2.05, -1.30, 0.40, 120, y=SUB, stretch=1.2)
for x, z, s in ((2.05, 0.95, 1.5), (2.24, 0.10, 2.0), (2.36, 0.86, 1.4), (2.12, -1.20, 1.6), (2.58, 0.62, 1.7), (1.72, 1.50, 1.3), (2.30, 1.45, 1.5)):
    shaving(x, max(SUB, dust(x, z)), z, big=s)


def feather(at, turn, L=1.66):
    """What a gull has let go of. Somebody has planted it like a palm."""
    n, P, D, p = 40, [], [], Vector((0, 0, 0))
    for i in range(n + 1):
        t = i / n
        a = math.radians(-7 + 22 * t + 66 * t ** 2.6)
        d = Vector((-math.sin(a), math.cos(a), 0.16 * math.sin(t * 3.4))).normalized()
        P.append(p.copy())
        D.append(d)
        p = p + d * L / n

    def on(t):
        k = min(n - 1e-6, max(0.0, t * n))
        i = int(k)
        return P[i].lerp(P[i + 1], k - i), D[i].lerp(D[i + 1], k - i).normalized()

    def under_roof(c):
        """The tips of the barbs give way where they meet the boards."""
        p = M.stack[-1] @ c
        over = -p.x * SI + (p.y - RIDGE) * CO + 0.0285
        return c - M.stack[-1].to_3x3().inverted() @ Vector((-SI, CO, 0)) * over if over > 0 else c

    white, grey = srgb("#fffaf0"), srgb("#c9c2b8")
    V, F, T = [], [], []
    m, steps = 32, 3
    with loose(), M.at(at, (0, turn, 0)):
        for s in (-1, 1):
            gap = 0.0
            for i in range(m):
                u = (i + 0.5) / m
                q, t = on(0.17 + 0.82 * u)
                face = Vector((0.20 * s, 0, 1)).normalized()
                out = t.cross(face).normalized() * s
                # the barbs cling to one another, and here and there they have let go
                if R.random() < 0.20:
                    gap = uni(4, 13)
                gap *= 0.72
                a = math.radians(44 - 16 * u - gap)
                way = t * math.cos(a) + out * math.sin(a)
                wide = L * (0.118 if s > 0 else 0.092) * min(1, (u / 0.16) ** 0.6) * (1 - max(0, (u - 0.66) / 0.34) ** 2.3) + 0.012
                long, half = wide / math.sin(a), 0.82 * L / m * 0.56
                tone = 0.10 + 0.55 * max(0.0, u - 0.62) + 0.06 * (i % 2) + uni(0, 0.06)
                k0 = len(V)
                for j in range(steps + 1):
                    e = j / steps
                    c = q + way * long * e - face * (0.20 * long * e * e) - Vector((0, 1, 0)) * 0.10 * long * e * e
                    w = half * (1 - 0.30 * e ** 3)
                    for h in (-1, 1):
                        V.append(c + t * (h * w + (h > 0) * 0.3 * half * e ** 3))
                        T.append(tuple(x + (y - x) * min(1, tone * (0.5 + e)) for x, y in zip(white, grey)))
                for j in range(steps):
                    F.append((k0 + 2 * j, k0 + 2 * j + 2, k0 + 2 * j + 3, k0 + 2 * j + 1))
        M.mesh([under_roof(c) for c in V], F, "petal", tint=T, smooth=True, jitter=False)
        # down, low on the quill
        V, F = [], []
        for i in range(22):
            q, t = on(uni(0.115, 0.20))
            a, r = uni(0, 2 * math.pi), uni(0.05, 0.12)
            d = Vector((math.cos(a), uni(-0.1, 0.5), math.sin(a) * 0.7))
            k0 = len(V)
            for j in range(4):
                e = j / 3
                c = q + d * r * e + Vector((0, -0.05 * e * e, 0)) + Vector((math.sin(e * 5 + i), 0, math.cos(e * 4 + i))) * 0.012 * e
                V += [c + Vector((0, 0.0045 * (1 - 0.7 * e), 0)), c - Vector((0, 0.0045 * (1 - 0.7 * e), 0))]
            F += [(k0 + 2 * j, k0 + 2 * j + 2, k0 + 2 * j + 3, k0 + 2 * j + 1) for j in range(3)]
        M.mesh(V, F, "petal", tint="#fffaf2", smooth=True, jitter=False)
        M.tube(P[::2], [0.017 - 0.014 * (i / 20) ** 0.8 for i in range(21)], "petal", seg=7, tint=[c for i in range(21) for c in [srgb("#f3dfb8" if i < 4 else "#fff4dc")] * 7])


heap(-2.20, 1.95, 0.21, 0.060, k=9, stretch=0.8)
flecks(-2.10, 1.96, 0.34, 150, stretch=0.6)
feather((-2.20, FLOOR + 0.012, 1.945), 172)


def birch_leaf(at, turn, L=0.92):
    """One leaf, a little early in its autumn. It came in through the roof and
    was the right size for a carpet. Its stalk lies along -x."""
    rows, cols = 42, 10
    notch = lambda v, k: (v * k) % 1.0

    def half(v, s):
        w = 0.405 * (v / 0.20) ** 0.62 if v < 0.20 else 0.405 * (1 - ((v - 0.20) / 0.80) ** 1.35) ** 1.12 + 0.012 * (1 - v)
        w *= 1 + 0.115 * (notch(v + 0.02 * s, 9) - 0.5) + 0.05 * (notch(v, 27) - 0.5)
        if s > 0 and abs(v - 0.47) < 0.062:       # a caterpillar has been here
            w -= 0.075 * (1 - ((v - 0.47) / 0.062) ** 2) ** 0.5
        return max(0.0, w)

    def place(u, v):
        s = 1 if u >= 0 else -1
        z = u * half(v, s) * L
        vein = abs(math.sin((v + 0.55 * abs(u) * 0.4) * math.pi * 8))
        y = 0.011 + 0.007 * vein * (1 - abs(u)) * min(1, abs(u) * 4)
        y += (0.085 + 0.07 * math.sin(v * 7 + s * 1.1)) * max(0.0, abs(u) - 0.35) ** 2.2 * (1.5 if s < 0 else 1.0) * min(1, 6 * v)
        y += 0.30 * max(0.0, v - 0.74) ** 1.5 + 0.02 * max(0.0, 0.10 - v) * 10 * abs(u)
        return Vector(((v - 0.42) * L - 0.10 * max(0.0, v - 0.80), y, z))

    green, gold, rust = srgb("#86a83c"), srgb("#e0c24a"), srgb("#a9752f")
    V, T, F = [], [], []
    for j in range(rows + 1):
        for i in range(cols + 1):
            u, v = 2 * i / cols - 1, 0.004 + 0.994 * j / rows
            V.append(place(u, v))
            g = min(1.0, max(0.0, 1.15 * abs(u) ** 3 + 0.9 * max(0, v - 0.62) + 0.9 * noise(u * 1.3, v * 3.1, 1, 6) - 0.05))
            r = max(0.0, 2.6 * noise(u * 3, v * 9, 1, 9) - 0.95)
            T.append(tuple((a + (b - a) * g) * (1 - r) + c * r for a, b, c in zip(green, gold, rust)))
    for j in range(rows):
        for i in range(cols):
            a = j * (cols + 1) + i
            F.append((a, a + cols + 1, a + cols + 2, a + 1))
    with loose(), M.at(at, (0, turn, 0)):
        M.mesh(V, F, "leaf", tint=T, smooth=True, jitter=False)
        # midrib, eight pairs of veins, and the stalk it let go with
        V, F = [], []
        for s in (-1, 1):
            for k in range(8):
                v0 = 0.03 + k * 0.094
                n0 = len(V)
                for e in (0, 0.33, 0.66, 1):
                    u, v = s * e * 0.94, v0 + 0.155 * e * (1 - 0.35 * v0)
                    w = 0.0055 * (1 - 0.65 * e)
                    for q in (-1, 1):
                        V.append(place(u, min(0.97, v + q * w / L)) + Vector((0, 0.0035, 0)))
                F += [(n0 + 2 * i, n0 + 2 * i + 1, n0 + 2 * i + 3, n0 + 2 * i + 2)[::s] for i in range(3)]
        M.mesh(V, F, "leaf", tint="#d3dd8c", smooth=True, jitter=False)
        M.tube([place(0, v) + Vector((0, 0.004, 0)) for v in (0.01, 0.25, 0.5, 0.75, 0.97)], [0.0105, 0.009, 0.007, 0.0045, 0.002], "leaf", seg=6, tint="#dfe29a", smooth_path=2)
        a = place(0, 0.01)
        M.tube([a + Vector((0, 0.004, 0)), a + Vector((-0.10, 0.030, 0.015)), a + Vector((-0.22, 0.095, 0.05)), a + Vector((-0.31, 0.175, 0.055)), a + Vector((-0.335, 0.190, 0.056))], [0.0105, 0.0098, 0.0098, 0.0115, 0.0150], "leaf", seg=6, tint="#c9a75a", smooth_path=3)


birch_leaf((-0.80, FLOOR, 1.70), 166)


def ant(at, rot, load=None):
    """Life-size too: as long as the bun it has come for."""
    with loose(), M.at(at, rot):
        dark = "#3a2018"
        for z, y, r, q in ((-0.026, 0.0200, 0.0135, 1.35), (0.000, 0.0175, 0.0070, 1.5), (0.0215, 0.0190, 0.0095, 1.1)):
            with M.at((0, y, z), (90, 0, 0)):
                M.ball(r, (0, 0, 0), PAINT, seg=8, rings=6, squash=q, tint=dark)
        for s in (-1, 1):
            for z0, z1 in ((0.006, 0.030), (0.0, -0.002), (-0.005, -0.036)):
                M.tube([(s * 0.004, 0.017, z0), (s * 0.019, 0.029, (z0 + z1) / 2), (s * 0.031, 0.001, z1)], 0.0014, PAINT, seg=4, tint=dark)
            M.tube([(s * 0.003, 0.024, 0.028), (s * 0.012, 0.036, 0.040), (s * 0.016, 0.026, 0.053)], 0.0010, PAINT, seg=4, tint=dark)
        if load:
            M.box((0.017, 0.014, 0.016), (0, 0.030, 0.040), CLOTH, rot=(20, 30, 10), bevel=0.002, tint=load)


# three of them have heard about the sugar
with M.at((FX, FLOOR, FZ), (0, FT, 0)):
    ant((0.172, TOP - FLOOR, 0.102), (0, -132, 0))
    ant((0.2375, 0.205, 0.060), (-90, 90, 0))
ant((-1.20, FLOOR + 0.001, 1.33), (0, 64, 0), load="#fffdf6")

# ---------------------------------------------------------------- the one who takes the sun


@contextlib.contextmanager
def our_paint():
    """The people of pegs.py, in the materials this room has anyway: each one
    more is a draw call."""
    mesh, swap = M.mesh, dict(skin=(WOOD, BARE), black_gloss=(PAINT, INK))

    def other(verts, faces, mat, *a, **k):
        if mat in swap:
            mat, k["tint"] = swap[mat]
        mesh(verts, faces, mat, *a, **k)
    M.mesh = other
    try:
        yield
    finally:
        del M.mesh


def towel(long, wide, stripes):
    """It lies as it fell, x along it: striped across, fringed at both ends."""
    wave = lambda x, z: 0.012 + 0.006 * noise(x, z, 5, 3) + 0.010 * max(0.0, noise(x, z, 2.2, 8))
    edges, x = [], -long / 2
    while x < long / 2 - 1e-6:
        w, c = stripes[len(edges) % len(stripes)]
        edges.append((x, min(long / 2, x + w), c))
        x += w
    for a, b, c in edges:
        M.sheet(lambda s, t: (a + (b - a) * s, wave(a + (b - a) * s, (0.5 - t) * wide) - 0.009 * abs(2 * t - 1) ** 8, (0.5 - t) * wide * (1 + 0.03 * math.sin(a * 6))), 1, 12, CLOTH, tint=c)
    with loose():
        V, F = [], []
        for s in (-1, 1):
            for i in range(26):
                z, k = (i / 25 - 0.5) * wide * 0.98, len(V)
                x, L, q = s * (long / 2 - 0.004), uni(0.030, 0.045), uni(-0.010, 0.010)
                V += [(x, 0.012, z - 0.0045), (x, 0.012, z + 0.0045), (x + s * L, 0.003, z + q + 0.003), (x + s * L, 0.003, z + q - 0.003)]
                F.append((k, k + 1, k + 2, k + 3)[::s])
        M.mesh(V, F, CLOTH, tint="#fff4da")


def book(at, rot, lean=16, part=25):
    """Held up in both hands by its outer edges, its back on the floor: from where
    we stand one sees a cover with a sun on it. And she is well into it."""
    blue, sun = "#2d6fae", "#ffd069"
    with M.at(at, rot), M.at((0, 0, 0), (lean, 0, 0)):
        M.cyl(0.0050, 0.140, (0, 0.070, -0.0022), PAINT, seg=8, tint=blue)
        for s in (-1, 1):             # each half is made lying down, and raised
            with M.at((0, 0.070, 0), (0, s * part, 0)), M.at((0, 0, 0), (-90, 0, 0)):
                M.box((0.100, 0.0045, 0.140), (s * 0.0530, 0.0030, 0), PAINT, tint=blue, bevel=0.001)
                page = lambda a, b: (s * (0.0068 + 0.089 * a), 0.0062 + (0.013 if s < 0 else 0.019) * (math.sin(math.pi * min(1, a * 1.15 + 0.10)) ** 0.7) * (1 - 0.35 * a), (0.5 - b) * 0.130 * s)
                M.sheet(page, 5, 1, LIME, tint="#fff8e6")
                top = [page(k / 5, 0) for k in range(6)]
                M.mesh([(x, y, 0.065) for x, h, _ in top for y in (0.0050, h)], [(2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 1)[::s] for k in range(5)], LIME, tint="#efe4c8")
                with loose():
                    for i in range(7):     # there are words in it
                        L = uni(0.045, 0.066) if i < 6 else 0.03
                        z, a = 0.046 - i * 0.0145, 0.14 if s < 0 else 0.86 - L / 0.089
                        y = [page(a + e * L / 0.089, 0.5)[1] + 0.0008 for e in (0, 0.5, 1)]
                        x = [page(a + e * L / 0.089, 0.5)[0] for e in (0, 0.5, 1)]
                        M.mesh([(x[j], y[j], z + q) for j in range(3) for q in (-0.0016, 0.0016)], [(0, 1, 3, 2)[::s], (2, 3, 5, 4)[::s]], LIME, tint="#8d8679")
                    round_it = [(s * 0.055 + 0.027 * math.cos(q), 0.0002, 0.016 + 0.027 * math.sin(q)) for q in [k * math.pi / 6 for k in range(12)]]
                    M.mesh(round_it, [tuple(range(12))], PAINT, tint=sun)
                    M.mesh([(s * 0.055 + x, 0.0002, z) for z in (-0.044, -0.034) for x in (-0.030, 0.030)], [(0, 1, 3, 2)], PAINT, tint="#fff6e2")


SUNNY = (-0.52, FLOOR, 0.96)        # her hip on the towel
LIES = -18                          # the way she lies: her head to the right, nearer to us


def reader():
    """On her front, up on her elbows, with a straw hat and dark glasses."""
    dress, cream = "#f2775a", "#fff3d6"
    # from the hem by her knees to the top of her neck, and narrow at the waist
    cut = [(0, -0.044), (0.126, -0.050), (0.1400, -0.063), (0.1450, -0.058), (0.1440, -0.046), (0.1430, -0.044), (0.1370, 0.010), (0.1320, 0.060), (0.1190, 0.125), (0.1060, 0.176), (0.1085, 0.178), (0.1085, 0.202), (0.1055, 0.204),
           (0.1120, 0.245), (0.1205, 0.292), (0.1195, 0.302), (0.1185, 0.306), (0.1150, 0.330), (0.0920, 0.380), (0.0620, 0.412), (0.0570, 0.440), (0, 0.445)]

    def cloth(y, a):
        if y < -0.045 or 0.177 < y < 0.203 or 0.300 < y < 0.304:
            return cream                 # the hem, the ribbon, and the edge at the top
        bare = y > 0.304 and not (16 < abs(abs(a) - 90) < 54 and y < 0.390)
        return SKIN if bare else dress

    def on(y, a, out=0.0012):
        """A place on the dress: so far up it, and this way round."""
        r = next(r0 + (r1 - r0) * (y - y0) / (y1 - y0) for (r0, y0), (r1, y1) in zip(cut[3:], cut[4:]) if y0 <= y <= y1) + out
        return Vector((r * math.sin(math.radians(a)), y, r * math.cos(math.radians(a))))
    with M.at((0, 0.170, 0), (0, 0, 15 - 90)):
        turned(cut, (0, 0, 0), PAINT, cloth, seg=22)
        with loose():
            # dots, where they can be seen: she lies on the others
            for i, y in enumerate((-0.016, 0.034, 0.084, 0.134, 0.250)):
                for k in range(7):
                    a, r, n = -190 + 42 * (k + 0.5 * (i % 2)), 0.0135, 8
                    wide = math.degrees(r / on(y, 0).z)
                    M.mesh([on(y, a)] + [on(y + r * math.sin(q), a + wide * math.cos(q)) for q in [j * 2 * math.pi / n for j in range(n)]], [(0, 1 + j, 1 + (j + 1) % n) for j in range(n)], PAINT, tint=cream)
            # and the ribbon is tied on her back
            knot = on(0.190, -90, 0.008)
            M.ball(0.0105, knot, CLOTH, seg=8, rings=6, tint=cream)
            for s in (-1, 1):
                M.tube([knot, knot + Vector((-0.021, 0.010, s * 0.024)), knot + Vector((-0.014, 0.006, s * 0.056)), knot + Vector((0.002, -0.008, s * 0.034)), knot], 0.0058, CLOTH, seg=5, tint=cream, smooth_path=3)
                M.tube([knot, on(0.165, -90 + s * 9, 0.005), on(0.130, -90 + s * 17, 0.004), on(0.098, -90 + s * 20, 0.004)], 0.0054, CLOTH, seg=5, tint=cream, smooth_path=2)
    with our_paint():
        with M.at((0.548, 0.366, 0.0), (0, 90 + 20, 0)):
            pegs.head(M, (0, 0, 0), tilt=17, hair="plaits", tint="#b5703a")
            with M.at((0, 0, 0), (17, 0, 0)):
                for s in (-1, 1):     # the glasses, over the eyes
                    with M.at((s * 0.050, 0.014, 0.1445), (90 - 2, s * 17, 0)):
                        M.cyl(0.037, 0.008, (0, 0.006, 0), PAINT, seg=14, tint="#1c2436", bevel=0.002)
                    M.tube([(s * 0.082, 0.020, 0.136), (s * 0.128, 0.024, 0.085), (s * 0.150, 0.022, 0.020)], 0.0042, PAINT, seg=5, tint="#1c2436", smooth_path=2)
                M.tube([(-0.020, 0.020, 0.156), (0, 0.025, 0.158), (0.020, 0.020, 0.156)], 0.0042, PAINT, seg=5, tint="#1c2436")
                r, on_head, straw = 0.150, dict(at=(0, 0.030, -0.008), rot=(-13, 0, 6)), ("#ecc873", "#d3a955", "#f5d88c")
                pegs.straw_hat(M, **on_head, r=r, band=straw[2], straw=straw, wide=1.62)
                M.lathe([(r * 1.02, 0.073), (r * 1.06, 0.078), (r * 1.03, 0.104), (r * 0.98, 0.108)], mat=CLOTH, seg=22, tint="#4a98cc", **on_head)
        for s in (-1, 1):             # up on her elbows
            pegs.arm(M, (0.335, 0.240, s * 0.104), (0.660, 0.040, s * 0.088), r=0.023, tint=SKIN, bend=(0.430, 0.038, s * 0.165))
    for s in (-1, 1):                 # and as far as the knees
        M.tube([(0.02, 0.105, s * 0.062), (-0.10, 0.075, s * 0.070), (-0.235, 0.046, s * 0.072)], [0.043, 0.041, 0.037], WOOD, seg=10, tint=BARE, smooth_path=2)


def reader_legs():
    """From the knees, in canvas shoes: they swing while she reads."""
    for s, x, z in ((-1, -0.045, 0.012), (1, 0.030, -0.018)):
        knee, foot = Vector((0, 0, s * 0.072)), Vector((x, 0.235, z + s * 0.018))
        M.tube([knee, knee.lerp(foot, 0.5), foot], [0.037, 0.035, 0.029], WOOD, seg=10, tint=BARE)
        with M.at(foot + Vector((-0.016, 0.020, 0)), (0, 0, 62)):
            M.ball(0.042, (0, 0, 0), PAINT, seg=12, rings=8, squash=1.45, tint="#3f86c6")
            M.ball(0.036, (0.0110, 0, 0), PAINT, seg=12, rings=8, squash=1.52, tint=CREAM)      # the soles


with M.at(SUNNY, (0, LIES, 0)):
    with M.at((0.12, 0, 0.0), (0, 2.5, 0)):
        towel(1.10, 0.52, ((0.085, "#5fa9cf"), (0.030, "#fff6e2"), (0.030, "#5fa9cf"), (0.085, "#fff6e2"), (0.030, "#f2a65a"), (0.085, "#fff6e2")))
    with M.at((0, 0.008, 0)):
        reader()
        book((0.722, -0.0075, 0.0), (0, 92, 0))
        with M.part("reader_legs", origin=(-0.235, 0.046, 0), moves=True):
            with M.at((-0.235, 0.046, 0)):
                reader_legs()
        side = M._m().to_3x3() @ Vector((0, 0, 1))
        M.anchor("reader_legs", (-0.235, 0.150, 0), axis=[round(c, 3) for c in side], degrees=24)
    # the flask's own cup is hers
    with M.at((0.30, 0.0, 0.400), (0, 40, 0)):
        M.lathe([(0, 0), (0.031, 0), (0.033, 0.003), (0.036, 0.052), (0.0375, 0.055), (0.0350, 0.056), (0.0320, 0.030), (0, 0.030)], (0, 0, 0), PAINT, seg=18, tint=[CREAM, CREAM, CREAM, CREAM, CREAM, CREAM, "#3b2213", "#3b2213"])

# ---------------------------------------------------------------- the sign on the front tie

TIE = RAFTERS[7] - 0.047        # the front tie's middle


def sign():
    y0 = 9.40
    z = TIE
    with M.part("sign", origin=(0, y0, z)):
        with M.at((0, y0, z), (0, 0, -1.1)):
            top, low = (0.80, 0.235), (1.00, 0.245)
            for sx in (-1, 1):
                chain((sx * 0.315, 0.0, 0), (sx * 0.315, -0.118, 0))
            for (w, h), y, reg, tilt in ((top, -0.245, SIGN_TOP, 0.5), (low, -0.494, SIGN_LOW, -0.35)):
                with M.at((0, y, 0), (0, 0, tilt)):
                    printed(w, h, reg, (0, 0, 0.0112), mat=SIGN)
                    M.box((w, h, 0.022), (0, 0, 0), WOOD, tint=USED, bevel=0.002, skip="f")
            # two battens hold the planks together behind; screw eyes on top
            for sx in (-1, 1):
                M.box((0.05, 0.47, 0.018), (sx * 0.315, -0.37, -0.020), WOOD, tint=USED)
                with M.at((sx * 0.315, -0.119, 0)):
                    loop(ellipse(0.009, 0.009, 9), 0.0025, METAL, tint=IRON)
                for y in (-0.19, -0.30, -0.44, -0.55):
                    M.cyl(0.006, 0.003, (sx * 0.315, y, 0.0125), METAL, seg=8, rot=(90, 0, 0), tint="#8d8a84")
    for sx in (-1, 1):      # hooks in the tie
        with M.at((sx * 0.315, y0 + 0.002, z), (0, 90, 0)):
            loop(ellipse(0.010, 0.012, 9), 0.0028, METAL, tint=IRON)


sign()

PEAK = (0.0, 9.700, 2.090)


def peak_lamp():
    """An enamel lamp in the very top of the gable, for whoever reads the sign."""
    with M.at(PEAK):
        tube([(0, 0.150, 0), (0, 0.075, 0)], 0.006, METAL, tint=IRON)
        M.cyl(0.022, 0.008, (0, 0.143, 0), METAL, seg=12, tint=IRON)
        M.lathe([(0, -0.001), (0.060, -0.006), (0.098, -0.022), (0.104, -0.022), (0.106, -0.018), (0.066, 0.004), (0.040, 0.022), (0.026, 0.040), (0.024, 0.078), (0.012, 0.086), (0, 0.086)], (0, 0, 0), PAINT, seg=24,
                tint=[CREAM] * 4 + [GREEN] * 7)
        M.ball(0.026, (0, -0.014, 0), "bulb", seg=12, rings=9)


peak_lamp()

# ---------------------------------------------------------------- the crane, out on the small roof

DECK = 6.95
MX, MZ = 3.62, -0.62
HEEL, TIP = Vector((3.745, 7.70, -0.59)), Vector((5.35, 9.20, 0.0))
HEAD = Vector((MX, 9.60, MZ))
SAG = 0.05


def sheave(at, axis, r=0.055, tint=IRON):
    """A grooved wheel in an iron fork."""
    a = Vector(at)
    with along(a, a + Vector(axis)):
        with M.at((0, 0, -0.5), (90, 0, 0)):
            M.lathe([(0, -0.012), (r, -0.012), (r, -0.008), (r - 0.012, 0), (r, 0.008), (r, 0.012), (0, 0.012)], (0, 0, 0), METAL, seg=20, tint=[tint, tint, tint, STEEL, tint, tint, tint])
            M.cyl(0.009, 0.05, (0, 0, 0), METAL, seg=8, tint=BRASS)
            for s in (-1, 1):
                M.box((0.030, 0.004, r * 2.5), (0, s * 0.018, 0), METAL, tint=tint, bevel=0.001)


STAY = HEAD + Vector((-0.08, -0.05, 0)), Vector((0.26, 9.955, -0.93))


def crane():
    pine = "#f6e7c9"
    # two sills on the roof
    timber((0.12, 0.12, 1.80), (MX, DECK + 0.06, -0.50), ends="fk", tint=pine, skip="b")
    timber((1.06, 0.115, 0.12), (3.555, DECK + 0.058, MZ), ends="lr", tint=pine, skip="b")
    # mast, iron cap, straps
    timber((0.13, HEAD.y - DECK - 0.10, 0.13), (MX, (HEAD.y + DECK + 0.10) / 2, MZ), tint=pine, skip="b", bevel=0.007)
    M.lathe([(0.098, -0.05), (0.098, 0.012), (0.085, 0.022), (0.020, 0.060), (0.012, 0.075), (0, 0.078)], (MX, HEAD.y, MZ), METAL, seg=20, tint=IRON)
    for y in (7.62, 8.85, 9.38):
        M.box((0.142, 0.045, 0.142), (MX, y, MZ), METAL, tint=IRON, bevel=0.002)
        for s in (-1, 1):
            bolt((MX + s * 0.035, y, MZ + 0.071))
    # a stiff leg back, and two short knees
    stick((MX, DECK + 0.13, -1.33), (MX, 8.92, MZ - 0.05), 0.085, 0.085, up=(1, 0, 0), tint=pine)
    stick((4.03, DECK + 0.115, MZ), (MX + 0.05, 7.45, MZ), 0.07, 0.07, up=(0, 0, 1), tint=pine)
    stick((3.18, DECK + 0.115, MZ), (MX - 0.05, 7.40, MZ), 0.07, 0.07, up=(0, 0, 1), tint=pine)
    # the jib: two planks with blocks between them, so the rope can run inside
    d = (TIP - HEEL).normalized()
    side = d.cross(Vector((0, 1, 0))).normalized()
    up = side.cross(d)
    for s in (-1, 1):
        stick(HEEL + side * s * 0.042, TIP + d * 0.06 + side * s * 0.036, 0.028, 0.105, tint=pine, ends="f")
    for t in (0.10, 0.36, 0.62, 0.86):
        p = HEEL.lerp(TIP, t)
        with along(p - d * 0.05, p + d * 0.05) as L:
            timber((0.056, 0.085, 0.10), (0, 0, 0), tint=HONEY)
        for s in (-1, 1):
            bolt(p + side * s * 0.056, side * s, r=0.012)
    with along(HEEL - d * 0.05, HEEL + d * 0.09):
        M.box((0.122, 0.112, 0.12), (0, 0, 0), METAL, tint=IRON, bevel=0.003)
    bolt(HEEL + side * 0.062, side, r=0.018)
    bolt(HEEL - side * 0.062, -side, r=0.018)
    sheave(TIP, side)
    # the mast's head carries two blocks: one for the jib's stay, one for the load
    pa, pb = HEAD + Vector((0.085, -0.06, 0.01)), HEAD + Vector((0.090, -0.24, 0.03))
    for p in (pa, pb):
        sheave(p, side, r=0.042)
    tip_eye = TIP + d * 0.02 + up * 0.075
    M.ball(0.018, tip_eye, METAL, seg=8, rings=6, tint=IRON)
    for k in (-1, 1):
        tube([pa + up * 0.03 * k + side * 0.006 * k, tip_eye + up * 0.012 * k], 0.0055, CLOTH, seg=5, tint=ROPE)
    # load line: drum, mast head, jib tip
    tube([(MX + 0.082, 7.50, -0.27), (MX + 0.092, 8.4, -0.42), pb + Vector((0.040, -0.02, 0.0)), pb + Vector((0.030, 0.030, 0.01)), pb.lerp(TIP, 0.5) + Vector((0, 0.02, 0)), TIP - d * 0.02 + up * 0.050], 0.0065, CLOTH, seg=6, tint=ROPE)
    # stays: one to the house's own ridge, one to the back of the roof
    for a, b in (STAY, (HEAD + Vector((0.02, -0.05, -0.08)), Vector((4.02, DECK + 0.03, -1.36)))):
        sag = Vector((0, -SAG, 0))
        tube([a, a.lerp(b, 0.25) + sag * 0.75, a.lerp(b, 0.5) + sag, a.lerp(b, 0.75) + sag * 0.75, b], 0.0055, CLOTH, seg=5, tint="#b79a70")
        with along(b.lerp(a, 0.06), b.lerp(a, 0.16)) as L:      # a turnbuckle
            for s in (-1, 1):
                M.box((0.006, 0.006, L), (s * 0.013, 0, 0), METAL, tint=IRON, bevel=0)
        M.ball(0.017, b, METAL, seg=8, rings=6, tint=IRON)
    # the drum's stand
    for z in (-0.44, -0.10):
        timber((0.075, 0.55, 0.045), (MX, DECK + 0.385, z), tint=pine, ends="t")
        M.box((0.080, 0.070, 0.050), (MX, 7.50, z), METAL, tint=IRON, bevel=0.003)
        stick((MX - 0.17, DECK + 0.125, z), (MX - 0.02, 7.34, z), 0.045, 0.05, up=(0, 0, 1), tint=pine)


crane()

for t, turn, lean, size, look in ((0.335, -22, 12, 1.05, 38), (0.382, 34, 8, 1.0, -44), (0.505, 12, 14, 1.02, 30)):
    p = STAY[0].lerp(STAY[1], t) + Vector((0, -SAG * 4 * t * (1 - t) + 0.004, -0.008))
    with M.at(p, (0, turn, 0), size):
        swallow(fine=False, lean=lean, look=look, nod=6)

# ---------------------------------------------------------------- and on the jib's own stay the wash
# The crane stands still most of the day, and no line hangs better in the sun.

D = (TIP - HEEL).normalized()
WASH = HEAD + Vector((0.085, -0.06, 0.01)), TIP + D * 0.02 + D.cross(Vector((0, 1, 0))).normalized().cross(D) * 0.075


def panel(fn, bands, nu=6, rows=2):
    """A piece of cloth, lit through: one band of colour under the other.
    bands: where each one ends, 0 .. 1, and its colour."""
    v0 = 0.0
    for v1, c in bands:
        k = max(1, round(rows * (v1 - v0) * 6))
        V = [Vector(fn(i / nu, v0 + (v1 - v0) * j / k)) for j in range(k + 1) for i in range(nu + 1)]
        M.mesh(V, [(j * (nu + 1) + i, (j + 1) * (nu + 1) + i, (j + 1) * (nu + 1) + i + 1, j * (nu + 1) + i + 1) for j in range(k) for i in range(nu)], "petal", tint=c, smooth=True, jitter=False)
        v0 = v1


def stripes(n, a, b, edge=None):
    """n bands, a and b by turns, the last one a hem."""
    return [((i + 1) / n, edge if edge and i == n - 1 else (a, b)[i % 2]) for i in range(n)]


@contextlib.contextmanager
def hung(t, *pegs_at):
    """Somewhere on the line: x along it, hanging down from y = 0."""
    a, b = WASH
    yaw, fall = math.degrees(math.atan2(-(b.z - a.z), b.x - a.x)), math.degrees(math.atan2(b.y - a.y, math.hypot(b.x - a.x, b.z - a.z)))
    with loose(), M.at(a.lerp(b, t) + Vector((0.006, -0.004, 0.018)), (0, yaw, 0)):
        slope_ = math.tan(math.radians(fall))
        for x in pegs_at:
            with M.at((x, x * slope_, 0.0), (0, uni(-12, 12), uni(-6, 6))):
                for s in (-1, 1):
                    M.box((0.014, 0.062, 0.007), (0, -0.004, s * 0.0062), WOOD, rot=(s * -3, 0, 0), bevel=0.001, tint="#ffe2b0")
        yield lambda x: x * slope_


def breeze(x, y, k):
    """What the evening does with it: out at the hem, and a fold or two."""
    return 0.010 + 0.16 * y * y * 1.6 + 0.020 * math.sin(x * 21 + k + y * 5) * min(1, y * 6)


def wash():
    # the shirt he had on until dinner
    with hung(0.235, -0.125, 0.125) as line:
        w, h, blue, cream, cuff = 0.29, 0.36, "#5d9fce", "#fff7e6", "#3f7fb4"
        collar = lambda x: 0.040 * math.exp(-(x / 0.050) ** 2)

        def front(s, v):
            x = (s - 0.5) * w * (1 + 0.10 * v)
            y = h * v + collar(x) * (1 - v) ** 4
            return x, line(x) * (1 - v) - y, breeze(x, y, 0.4)
        panel(front, stripes(13, blue, cream, cuff), nu=10, rows=1)
        for s in (-1, 1):
            def sleeve(u, v, s=s):
                u = u if s > 0 else 1 - u         # across the sleeve, v along it
                top, low = Vector((s * w / 2, -0.004)), Vector((s * w * 0.515, -0.130))
                end, cuff_ = Vector((s * (w / 2 + 0.105), -0.190)), Vector((s * (w / 2 + 0.028), -0.232))
                p = (low.lerp(cuff_, v)).lerp(top.lerp(end, v), u)
                return p.x, p.y + line(p.x) * (1 - v), breeze(p.x, -p.y, 1.7) + 0.022 * math.sin(math.pi * u)
            panel(sleeve, stripes(7, blue, cream, cuff), nu=4, rows=1)
    # his other trousers, cut off at the knee last week
    with hung(0.535, -0.085, 0.085) as line:
        w, h = 0.215, 0.30
        for s in (-1, 1):
            def leg(u, v, s=s):
                x = s * (0.002 + 0.020 * max(0, v - 0.34)) + s * (u if s > 0 else 1 - u) * w / 2 * (1 + 0.24 * v)
                return x, line(x) * (1 - v) - h * v, breeze(x, h * v, 2.6 + s * 0.5) + 0.018 * math.sin(math.pi * u)
            panel(leg, [(0.10, "#c98a2e"), (0.90, "#f2b544"), (1.0, "#ffd98a")], nu=5, rows=1)
    # and two socks that have never met before
    for t, k, bands in ((0.715, 3.1, [(0.16, "#fff1dc"), (1.0, "#ffbe3c")]), (0.785, 4.4, [(0.14, "#3f6fae"), (0.30, "#fff1dc"), (0.44, "#3f6fae"), (0.58, "#fff1dc"), (1.0, "#3f6fae")])):
        with hung(t, 0.0) as line:
            way = [(0.0, 0.0), (0.0, -0.075), (0.004, -0.128), (0.036, -0.158), (0.072, -0.166)]

            def sock(u, v):
                q = v * (len(way) - 1)
                i = min(len(way) - 2, int(q))
                a, b = Vector(way[i]), Vector(way[i + 1])
                d = (b - a).normalized()
                p = a.lerp(b, q - i) + Vector((d.y, -d.x)) * -(u - 0.5) * 0.050 * (1 - 0.35 * max(0, v - 0.8) / 0.2)
                return p.x, p.y, breeze(p.x, -p.y, k) + 0.012 * math.sin(math.pi * u)
            panel(sock, bands, nu=3, rows=2)


wash()


def ladybird(at, rot, r=0.062):
    """Life-size. He cannot hoist before she has flown."""
    with M.at(at, rot):
        red, ink = "#e8481f", "#17100f"
        spots = [Vector(p).normalized() for p in ((0, 0.9, 0.52), (0.50, 0.72, 0.30), (-0.50, 0.72, 0.30), (0.34, 0.90, -0.28), (-0.34, 0.90, -0.28), (0.74, 0.46, -0.28), (-0.74, 0.46, -0.28), (0.36, 0.62, -0.66), (-0.36, 0.62, -0.66))]
        V, T, Q, seg, rings = [], [], [], 20, 8
        for i in range(rings + 1):
            b = math.pi / 2 * i / rings
            for j in range(seg):
                a = 2 * math.pi * j / seg
                d = Vector((math.cos(b) * math.sin(a), math.sin(b), math.cos(b) * math.cos(a)))
                V.append(Vector((d.x * 0.90, d.y * 0.80 + 0.14, d.z * 1.08)) * r)
                black = any((d - s).length < 0.20 for s in spots) or abs(d.x) < 0.03 and d.y < 0.98
                T.append(srgb(ink if black else red))
        for i in range(rings):
            for j in range(seg):
                k = (j + 1) % seg
                Q.append((i * seg + j, i * seg + k, (i + 1) * seg + k, (i + 1) * seg + j))
        M.mesh(V, Q, PAINT, tint=T, smooth=True)
        with M.at((0, 0.20 * r, 0)):
            M.ball(0.92 * r, (0, 0, 0), PAINT, seg=14, rings=6, squash=0.20, tint=ink)
            M.ball(0.50 * r, (0, 0.18 * r, 0.96 * r), PAINT, seg=12, rings=8, squash=0.78, tint=ink)
            with loose():
                for s in (-1, 1):
                    M.ball(0.15 * r, (s * 0.33 * r, 0.34 * r, 1.22 * r), PAINT, seg=7, rings=5, tint="#fff6e6")
                    M.tube([(s * 0.14 * r, 0.28 * r, 1.36 * r), (s * 0.30 * r, 0.46 * r, 1.66 * r), (s * 0.42 * r, 0.44 * r, 1.84 * r)], 0.022 * r, PAINT, seg=4, tint=ink)
                    for z, q in ((0.55, 0.28), (0.0, 0.0), (-0.5, -0.30)):
                        M.tube([(s * 0.66 * r, 0.02 * r, z * r), (s * 1.08 * r, 0.10 * r, (z + q * 0.6) * r), (s * 1.24 * r, -0.19 * r, (z + q) * r)], 0.050 * r, PAINT, seg=5, tint=ink)


with along(HEEL.lerp(TIP, 0.665), HEEL.lerp(TIP, 0.70)):
    ladybird((0, 0.0545, 0), (0, 14, 0))

AXLE = (MX, 7.50, -0.27)
with M.part("winch", origin=AXLE):
    with M.at(AXLE, (90, 0, 0)):        # the lathe's y now runs along the axle, towards us
        turns = [(0.020, -0.145), (0.105, -0.145), (0.108, -0.132), (0.070, -0.130)]
        for i in range(13):
            y = -0.127 + i * 0.0198
            turns += [(0.073, y), (0.082, y + 0.0066), (0.082, y + 0.0132)]
        turns += [(0.070, 0.132), (0.108, 0.134), (0.105, 0.147), (0.020, 0.147)]
        M.lathe(turns, (0, 0, 0), CLOTH, seg=18, tint=[WALNUT] * 4 + [ROPE] * 39 + [WALNUT] * 4)
        M.cyl(0.016, 0.50, (0, 0.03, 0), METAL, seg=10, tint=STEEL)
    # a crank with a turned grip
    with M.at((MX, 7.50, -0.005), (0, 0, 38)):
        M.box((0.034, 0.25, 0.012), (0, 0.105, 0), METAL, tint=IRON, bevel=0.003)
        M.cyl(0.026, 0.022, (0, 0, 0), METAL, seg=12, rot=(90, 0, 0), tint=IRON)
        M.cyl(0.007, 0.13, (0, 0.21, 0.06), METAL, seg=8, rot=(90, 0, 0), tint=STEEL)
        M.lathe([(0, 0), (0.015, 0.001), (0.018, 0.03), (0.016, 0.07), (0.019, 0.092), (0.013, 0.100), (0, 0.101)], (0, 0.21, 0.018), WOOD, seg=12, rot=(90, 0, 0), tint=RED)

# a storm lantern under the jib, lit in good time: the sun will not wait

LANTERN_HOOK = HEEL.lerp(TIP, 0.50) + Vector((0, -0.055, 0))
LANTERN = LANTERN_HOOK + Vector((0, -0.29, 0))
with M.part("lantern", origin=LANTERN_HOOK):
    x, y, z = LANTERN
    tube([LANTERN_HOOK, (x, y + 0.20, z)], 0.003, METAL, seg=5, tint=IRON)
    tube([(x - 0.052, y + 0.06, z), (x - 0.050, y + 0.15, z), (x, y + 0.205, z), (x + 0.050, y + 0.15, z), (x + 0.052, y + 0.06, z)], 0.003, METAL, seg=5, tint=IRON, smooth_path=3)
    M.lathe([(0, -0.085), (0.056, -0.085), (0.060, -0.080), (0.060, -0.050), (0.040, -0.042), (0, -0.040)], (x, y, z), PAINT, seg=18, tint="#86b4c4")
    M.lathe([(0, 0.050), (0.052, 0.056), (0.055, 0.062), (0.040, 0.078), (0.024, 0.090), (0.022, 0.108), (0.028, 0.112), (0.014, 0.124), (0, 0.126)], (x, y, z), PAINT, seg=18, tint="#86b4c4")
    M.lathe([(0.033, -0.040), (0.045, -0.015), (0.045, 0.015), (0.034, 0.050)], (x, y, z), "glass", seg=18)
    M.lathe([(0, -0.036), (0.010, -0.030), (0.015, -0.012), (0.012, 0.010), (0.004, 0.030), (0, 0.036)], (x, y, z), "bulb", seg=10)
    for k in range(4):
        a = k * math.pi / 2 + 0.6
        tube([(x + 0.050 * math.sin(a), y - 0.052, z + 0.050 * math.cos(a)), (x + 0.050 * math.sin(a), y + 0.058, z + 0.050 * math.cos(a))], 0.0022, METAL, seg=4, tint=IRON)

# ---------------------------------------------------------------- the crate: things for the next room

BOX = Vector((5.35, 7.40, 0.0))
HOOK = 8.32


def cactus(at, turn):
    with M.at(at, (0, turn, 0)):
        M.lathe([(0, 0), (0.058, 0), (0.080, 0.115), (0.090, 0.118), (0.092, 0.142), (0.082, 0.144), (0.078, 0.128), (0, 0.130)], (0, 0, 0), PAINT, seg=20, tint=[CLAY] * 6 + ["#5a4030"] * 2)
        g = "#4c8a4e"

        def ribbed(h, r, at, rot=(0, 0, 0)):
            seg, V, F = 20, [], []
            prof = [(0.75, 0), (1.0, 0.18), (1.06, 0.5), (0.95, 0.8), (0.62, 0.95), (0.0, 1.0)]
            for q, t in prof:
                for j in range(seg):
                    a = 2 * math.pi * j / seg
                    k = r * q * (1.0 if j % 2 else 0.82)
                    V.append((math.sin(a) * k, t * h, math.cos(a) * k))
            for i in range(len(prof) - 1):
                for j in range(seg):
                    k = (j + 1) % seg
                    F.append((i * seg + j, i * seg + k, (i + 1) * seg + k, (i + 1) * seg + j) if i < len(prof) - 2 else (i * seg + j, i * seg + k, (i + 1) * seg + j))
            with M.at(at, rot):
                M.mesh(V, F, PAINT, tint=[srgb(g) if n % 2 else srgb("#356b3e") for n in range(len(V))], smooth=True)
        ribbed(0.30, 0.056, (0, 0.120, 0))
        ribbed(0.13, 0.030, (0.075, 0.250, 0), (0, 0, -8))
        M.cushion((0.09, 0.05, 0.045), (0.055, 0.250, 0), PAINT, tint=g, div=4)
        ribbed(0.10, 0.028, (-0.072, 0.205, 0.01), (0, 0, 9))
        M.cushion((0.08, 0.045, 0.042), (-0.052, 0.210, 0.01), PAINT, tint=g, div=4)
        for a in range(6):
            M.ball(0.014, (0.014 * math.sin(a * 1.047), 0.425, 0.014 * math.cos(a * 1.047)), PAINT, seg=6, rings=5, tint="#ef7fa0")
        M.ball(0.010, (0, 0.434, 0), PAINT, seg=6, rings=5, tint=YELLOW)


def crate():
    w, h, d = 0.72, 0.48, 0.50
    with M.part("crate", origin=TIP):
        # rope, block and hook
        x, _, z = TIP
        tube([(x + 0.050, TIP.y - 0.01, z), (x + 0.030, TIP.y - 0.20, z), (x, HOOK + 0.20, z), (x, HOOK + 0.13, z)], 0.0065, CLOTH, seg=6, tint=ROPE)
        M.box((0.060, 0.10, 0.034), (x, HOOK + 0.085, z), WOOD, tint=USED, bevel=0.008)
        sheave((x, HOOK + 0.085, z), (0, 0, 1), r=0.030)
        tube([(x, HOOK + 0.036, z), (x, HOOK + 0.010, z), (x + 0.022, HOOK - 0.012, z), (x + 0.012, HOOK - 0.038, z), (x - 0.014, HOOK - 0.034, z), (x - 0.020, HOOK - 0.016, z)], 0.0055, METAL, tint=IRON, smooth_path=3)
        with M.at((BOX.x, BOX.y, BOX.z), (1.2, 17, -1.6)):
            pine = "#e9cda3"
            for sx in (-1, 1):
                for sz in (-1, 1):
                    timber((0.042, h, 0.042), (sx * (w / 2 - 0.037), 0, sz * (d / 2 - 0.037)), tint=pine)
            for i in range(4):
                y = -h / 2 + 0.050 + i * 0.122
                for sz in (-1, 1):
                    timber((w, 0.092, 0.015), (0, y, sz * (d / 2 - 0.0075)), rot=(0, 0, uni(-0.4, 0.4)), tint=pine, ends="lr", vary=0.08, bevel=0.003)
                    if sz > 0:
                        nails([(sx * (w / 2 - 0.036), y + q, d / 2) for sx in (-1, 1) for q in (-0.024, 0.024)], "f")
                for sx in (-1, 1):
                    timber((0.015, 0.092, d - 0.031), (sx * (w / 2 - 0.0075), y, 0), tint=pine, vary=0.08, bevel=0.003)
            timber((w - 0.03, 0.018, d - 0.03), (0, -h / 2 + 0.012, 0), tint=pine, skip="lrfk")
            for sx in (-1, 1):
                timber((0.07, 0.05, d + 0.02), (sx * 0.24, -h / 2 - 0.022, 0), ends="fk", tint=USED)
            # nobody has said what it is for
            printed(0.300, 0.368, STENCIL, (0.03, 0.006, d / 2 + 0.0092), mat=SIGN)
            M.box((0.300, 0.368, 0.008), (0.03, 0.006, d / 2 + 0.005), WOOD, tint=HONEY, bevel=0.001, skip="fk")
            # wood wool to keep it all from rattling
            for _ in range(22):
                shaving(uni(-0.31, 0.31), h / 2 - 0.045 + uni(-0.02, 0.02), uni(-0.19, 0.19), big=2.2)
            M.cushion((w - 0.08, 0.12, d - 0.08), (0, h / 2 - 0.085, 0), LIME, tint=SAWDUST, div=6)
            # a carpet
            with M.at((-0.13, -0.10, -0.10), (-9, 0, 24)):
                u0, v0, u1, v1 = CARPET
                r, L = 0.072, 1.06
                M.lathe([(0, L), (r * 0.25, L), (r * 0.25, L - 0.002), (r * 0.45, L), (r * 0.45, L - 0.004), (r * 0.72, L), (r * 0.72, L - 0.004), (r, L)][::-1], (0, 0, 0), CLOTH, seg=20, tint=["#e8b24a", "#a0602c", "#e8b24a", "#f6e6c0", "#a0602c", "#e8b24a", "#a0602c", "#e8b24a"])
                n = 20
                M.sheet(lambda s, t: (r * math.sin(s * 2 * math.pi), t * L, r * math.cos(s * 2 * math.pi)), n, 1, PAPER, uv=lambda s, t: (u0 + (u1 - u0) * s, v0 + (v1 - v0) * t))
                for y in (0.46, 0.86):
                    M.lathe([(r + 0.001, y), (r + 0.006, y + 0.005), (r + 0.001, y + 0.010)], (0, 0, 0), CLOTH, seg=20, tint=ROPE)
            # a standard lamp with its shade on. It was lit when it was packed
            with M.at((0.10, -0.12, -0.13), (-3, 0, -7)):
                M.lathe([(0, 0), (0.013, 0), (0.013, 0.20), (0.020, 0.215), (0.013, 0.23), (0.012, 0.52), (0.022, 0.54), (0.012, 0.56), (0.010, 0.70), (0, 0.70)], (0, 0, 0), PAINT, seg=12, tint=BRASS)
                M.lathe([(0.152, 0.592), (0.088, 0.790), (0.086, 0.790), (0.146, 0.590), (0.152, 0.592)], (0, 0, 0), SHADE, seg=26)
                # the wires inside show through the cloth
                for k in range(8):
                    a = (k + 0.4) * math.pi / 4
                    c, q = math.cos(a), math.sin(a)
                    M.mesh([(r * q + e * c, y, r * c - e * q) for r, y, e in ((0.1532, 0.594, -0.0024), (0.1532, 0.594, 0.0024), (0.0892, 0.788, 0.0024), (0.0892, 0.788, -0.0024))], [(0, 1, 2, 3)], CLOTH, tint="#d8765a")
                for r, y in ((0.153, 0.588), (0.0885, 0.790)):
                    M.lathe([(r, y - 0.005), (r + 0.002, y), (r, y + 0.005)], (0, 0, 0), CLOTH, seg=26, tint="#f0d9a0")
                M.ball(0.026, (0, 0.665, 0), "bulb", seg=10, rings=8)
                M.light("aux", (0, 0.665, 0), watts=14, color="#ffb765", radius=0.03)
                for k in range(26):
                    a = k * 2 * math.pi / 26
                    M.box((0.006, 0.026, 0.003), (0.149 * math.sin(a), 0.573, 0.149 * math.cos(a)), CLOTH, rot=(0, math.degrees(a), 0), bevel=0, tint="#f0d9a0")
            # a telescope
            with M.at((0.24, 0.10, 0.06), (16, 0, -36)):
                b, w_ = BRASS, "#6b3f2a"
                M.lathe([(0, -0.05), (0.038, -0.05), (0.040, 0.0), (0.040, 0.02), (0.036, 0.022), (0.036, 0.25), (0.040, 0.252), (0.040, 0.268), (0.029, 0.270), (0.029, 0.40), (0.032, 0.402), (0.032, 0.414), (0.021, 0.416), (0.021, 0.50), (0.027, 0.504), (0.027, 0.522), (0.012, 0.524), (0, 0.518)],
                        (0, 0, 0), PAINT, seg=18, tint=[b, b, b, b, w_, w_, b, b, b, b, b, b, b, b, INK, INK, INK, INK])
            cactus((-0.17, 0.09, 0.13), 20)
            # a globe hides behind the rest
            M.ball(0.105, (0.27, 0.245, -0.12), PAINT, seg=20, rings=14, tint=[tint_of("#3f7fa8" if i % 4 else "#c9b26a") for i in range(15)])
        # four ropes up to the hook
        m = Matrix.Translation(BOX) @ Euler((math.radians(1.2), math.radians(17), math.radians(-1.6))).to_matrix().to_4x4()
        for sx in (-1, 1):
            for sz in (-1, 1):
                c = m @ Vector((sx * w / 2, h / 2 - 0.04, sz * d / 2))
                e = Vector((x + 0.002, HOOK - 0.034, z))
                tube([m @ Vector((sx * (w / 2 + 0.004), -h / 2 - 0.02, sz * (d / 2 + 0.004))), m @ Vector((sx * (w / 2 + 0.006), h / 2 - 0.04, sz * (d / 2 + 0.006))), e], 0.0055, CLOTH, seg=5, tint=ROPE)


crate()

# ---------------------------------------------------------------- the one who waves it in


# He has turned to the crate, and leans back to see it. So he looks out past the
# pole on the terrace, which would stand right in his face.
TURNS, LEANS = 34, Matrix.Identity(4)
LEANS[0][1], LEANS[2][1] = (-0.165 * f(math.radians(TURNS)) for f in (math.cos, math.sin))


def builder():
    """Turned and painted, about 1.15 tall with the hat on. Origin: the feet."""
    overall, vest, belt = "#7199b4", "#fff6e4", "#6b4a34"
    body = [(0, 0), (0.128, 0), (0.142, 0.012), (0.148, 0.05), (0.146, 0.20), (0.138, 0.36), (0.137, 0.375), (0.139, 0.380), (0.139, 0.410), (0.136, 0.415), (0.126, 0.53), (0.1125, 0.615), (0.1100, 0.630), (0.085, 0.70), (0.058, 0.735), (0.050, 0.76), (0, 0.77)]

    def paint(y, a):
        if y < 0.03:
            return "#3a2a20"
        if y < 0.374:
            return overall
        if y < 0.413:
            return belt
        if y < 0.60 and abs(a) < 50:
            return overall
        # a vest: bare above it, but for the two straps
        return vest if y < 0.62 or (y < 0.71 and (24 < abs(a) < 62 or 118 < abs(a) < 156)) else SKIN
    turned(body, (0, 0, 0), PAINT, paint, seg=30)
    for s in (-1, 1):       # braces
        tube([(s * 0.062, 0.56, 0.106), (s * 0.068, 0.66, 0.080), (s * 0.060, 0.715, 0.0), (s * 0.055, 0.64, -0.090), (s * 0.050, 0.42, -0.130)], 0.009, PAINT, seg=5, tint=overall, smooth_path=4)
        M.cyl(0.010, 0.006, (s * 0.062, 0.562, 0.114), METAL, seg=8, rot=(80, 0, 0), tint=BRASS)
    M.box((0.085, 0.07, 0.010), (0, 0.50, 0.127), PAINT, tint="#5f86a2", rot=(-6, 0, 0), bevel=0.003)
    M.lathe([(0.0035, 0), (0.0035, 0.09), (0, 0.105)], (0.020, 0.47, 0.135), PAINT, seg=6, tint=YELLOW)
    # head, turned to the crate and up
    with M.at((0, 0.885, 0)), frame(LEANS.inverted()), M.at(rot=(-11, 12, 4)):
        wood_ball(0.142, (0, 0, 0), BARE, squash=0.98)
        for s in (-1, 1):
            M.ball(0.0135, (s * 0.046, 0.010, 0.1325), PAINT, seg=10, rings=8, tint=INK)
            dot_on(0.1430, (s * 0.60, -0.26, 0.80), 10.5, PAINT, "#f2a08c")
        # his hair, and a hat folded from yesterday's paper
        with M.at(rot=(-26, 0, 0)):
            r, n = 0.142, 7
            M.lathe([(r * 1.035 * math.cos(q), r * 1.035 * math.sin(q)) for q in [0.06 + (math.pi / 2 - 0.06) * i / n for i in range(n)]] + [(0, r * 1.035)], (0, 0, 0), PAINT, seg=20, tint="#c98b45")
        pegs.paper_hat(M, (0, 0.012, -0.004), r=0.149, rot=(-4, 78, 5), tint="#f5eedd", print_tint="#c3bcab")
    # one hand rests on the hip
    tube([(-0.105, 0.640, 0.0), (-0.215, 0.545, 0.02), (-0.165, 0.440, 0.075)], [0.031, 0.029, 0.027], WOOD, seg=10, tint=BARE, smooth_path=4)
    wood_ball(0.040, (-0.150, 0.420, 0.090), BARE, seg=14, rings=10)


def bat(at, rot):
    """What one waves a crane in with: a round board on a stick, one colour on
    each side. It has been used for table tennis as well."""
    with M.at(at, rot):
        M.lathe([(0, -0.085), (0.013, -0.083), (0.0145, -0.060), (0.0105, -0.030), (0.0125, 0.004)], (0, 0, 0), WOOD, seg=10, tint=HONEY)
        with M.at((0, 0.082, 0), (90, 0, 0)):
            M.lathe([(0, -0.0070), (0.078, -0.0070), (0.084, -0.0055), (0.084, 0.0055), (0.078, 0.0070), (0.050, 0.0071), (0.0495, 0.0072), (0, 0.0072)], (0, 0, 0), PAINT, seg=24, tint=[ORANGE, ORANGE, HONEY, HONEY, ORANGE, ORANGE, CREAM, CREAM])


def waving_arm():
    """The other one waves the crate in. Its own part, about the shoulder."""
    tube([(0.090, 0.630, 0.0), (0.235, 0.745, 0.035), (0.295, 0.930, 0.060)], [0.031, 0.029, 0.027], WOOD, seg=10, tint=BARE, smooth_path=4)
    wood_ball(0.041, (0.303, 0.965, 0.063), BARE, seg=14, rings=10)
    bat((0.312, 1.035, 0.070), (6, -14, -12))


BUILDER = (3.89, DECK, 0.205)
with M.at(BUILDER, (0, TURNS, 0)), frame(LEANS):
    with M.part("builder"):
        builder()
    with M.part("builder_arm", origin=(0.105, 0.640, 0.0)):
        waving_arm()

# ---------------------------------------------------------------- light

# The sun does most of it. The lamps were lit this morning, under a tarpaulin, and
# nobody has thought of them since: they reach the back wall, and not much more.
M.light("lamp", LAMP_A, watts=66, color="#ffe3b8", radius=0.055, kind="SPOT", look=AIM_BACK, angle=128)
M.light("lamp", LAMP_B, watts=11, color="#ffe3b8", radius=0.055, kind="SPOT", look=AIM_FRONT, angle=118)
M.light("lamp", BULB, watts=10, color="#ffc98a", radius=0.035)
# the lamp in the peak: a little on the sign, past the tie; and its glow on the
# front of the floor, which comes from a place out in front where nothing is in
# its way (nobody can see that it is cheating)
M.light("lamp", (0, PEAK[1] - 0.030, PEAK[2] + 0.085), watts=7, color="#ffdcae", radius=0.025, kind="SPOT", look=(0, 9.20, 2.55), angle=112)
M.light("lamp", (0.15, 9.72, 3.10), watts=8, color="#ffdcae", radius=0.32, kind="SPOT", look=(0.05, FLOOR, 1.05), angle=74)
# a lamp never lights itself: this is what the room throws back at it
M.light("lamp", (0.95, 8.45, 2.75), watts=36, color="#ffe9c8", radius=0.22, kind="SPOT", look=(LX + 0.02, 7.62, LZ), angle=35)
M.light("lamp", TINY, watts=0.3, color="#ffc98a", radius=0.006)
M.light("aux", LANTERN, watts=26, color="#ffb765", radius=0.03)
# and what the lanterns out there do to the tiles
M.light("aux", (4.15, 8.95, 2.55), watts=12, color="#ffb765", radius=0.14, kind="SPOT", look=(2.72, 7.80, 1.40), angle=56)

M.anchor("lamp", LAMP_A, look=list(AIM_BACK))
M.anchor("lamp2", LAMP_B, look=list(AIM_FRONT))
M.anchor("peak", PEAK)
M.anchor("bulb", BULB)
M.anchor("lantern", tuple(LANTERN))
M.anchor("crane", tuple(TIP))
M.anchor("crate", tuple(BOX))
M.anchor("focus", (0, 8.15, -0.3))


# Baked with the others round it (--with), the attic has the outer boards of the
# house nailed up behind its studs, and they would keep two thirds of the sun off
# this floor. The bars of light are what the room is about, so for the sun, and
# for nothing else, those boards are not there.
def the_sun_finds_its_way(names):
    company(names)
    outer = [o for o in M.others if o.get("module") == "shell"]
    if not outer:
        return
    boards = bpy.data.collections.new("the sun does not see these")
    for o in outer:
        boards.objects.link(o)
    M.key.light_linking.blocker_collection = boards
    for o in boards.collection_objects:
        o.light_linking.link_state = "EXCLUDE"


company, M.company = M.company, the_sun_finds_its_way
# in here it is the sun that draws the lines, so the sun gets the big map
better_light(M, finer=dict.fromkeys(("reader_legs", "builder", "builder_arm", "bird"), 1.6), sharp="key")
M.finish()
