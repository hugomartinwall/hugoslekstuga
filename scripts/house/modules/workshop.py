"""
The workshop, ground floor: where the maker of all this works at night.

It is also the site's About room, so it says one thing: somebody builds these
things because it is fun. The stories, from left to right: he came in from the
snow (sled, shovel, skates, wet boots, puddles on the floor), the fire is lit
and coffee is on, the cat has the chair, and he stands at the bench painting a
model of this very house. In the model's own workshop stands a smaller model.
The wave upstairs leaks through the ceiling into a bucket; a paper boat has
moved in and a railway runs round it. The rocking moose is half painted (the
flower on its back is still a pencil drawing). The finished ducks are sneaking
up the ladder to the beach, with the hammer that is missing from the tool wall.

What a visitor can set going is a part of its own, with an anchor that says
how it moves: chair, cat, moose, train, marble, plane, mouse, gull, yarn, boat,
drip, pendulum, lamp, and the maker's head and arm.

Measures: inside the big `with` at the bottom the floor is y = 0, the ceiling
2.30, x -2.6 .. 2.6 and z -2.2 .. 2.2. The pictures come from workshop_art.py.
To look at one thing at a time: ONLY=stove,cat python .../workshop.py --preview
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
from mathutils import noise
from workshop_art import PAPER

M = Module("workshop")
R = M.rng
rnd = R.uniform

F, H = 0.45, 2.30  # the floor in the house, and the height of the room above it
RAIL = 1.50  # the shelf rail where the green paint stops

# pictures
M.material("workshop_papers", c="workshop_papers", n="plaster", rough=0.95)
M.material("workshop_blueprint", c="workshop_blueprint", n="plaster", rough=0.9)
M.material("workshop_sign", c="workshop_sign", n="gloss", rough=1.2)
M.material("workshop_night", c="workshop_night", n="gloss", rough=0.4)
# stuffs that repeat
M.material("workshop_birch", c="workshop_birch", n="plaster", rough=0.95, tile=(0.34, 0.34))
M.material("workshop_knit", c="workshop_knit", n="weave", tile=(0.15, 0.135))
M.material("workshop_fleece", c="workshop_fleece", n="workshop_fleece", rough=1.0, tile=(0.22, 0.22))
M.material("workshop_rule", c="workshop_rule", n="gloss", rough=1.5, tile=(1.0, 0.25))
# wet floor, and things that glow
M.material("wet", c="wood", n="gloss", color="#c9a87f", rough=0.22)
M.material("fire", color="#ff9a4a", emit="#ff7a22", gain=6.0)
M.material("ember", color="#b03010", emit="#ff4210", gain=2.4)
M.material("flame", color="#fff0c0", emit="#ffc65a", gain=9.0)
M.material("dial", color="#ffcf7a", emit="#ffae45", gain=2.6)

GREEN = "#7e9a86"
HONEY = "#ffe6c2"


def right_side_out():
    """A preview shows both sides of a face, the bake and the browser only the
    front: a shape that is wound inside out looks fine here and is black there.
    So every closed shape is weighed as it comes in, and turned if its volume
    is negative. Something hollow with open ends is weighed if it says so with
    solid=True; every tube does (the kit winds them all inward). Sheets have no
    volume: for those one has to look."""
    straight, tube = M.mesh, M.tube

    def volume(v, faces):
        mid = sum(v, Vector((0, 0, 0))) / len(v)
        return sum((v[f[0]] - mid).dot((v[f[i]] - mid).cross(v[f[i + 1]] - mid)) for f in faces for i in range(1, len(f) - 1))

    def closed(v, faces):
        spot = [(round(p.x, 5), round(p.y, 5), round(p.z, 5)) for p in v]  # seams count as shut
        edges = {}
        for f in faces:
            for a, b in zip(f, (*f[1:], f[0])):
                if spot[a] != spot[b]:
                    e = (spot[a], spot[b]) if spot[a] < spot[b] else (spot[b], spot[a])
                    edges[e] = edges.get(e, 0) + 1
        return len(faces) > 3 and all(n % 2 == 0 for n in edges.values())

    def weigh(verts, faces, mat, uvs=None, solid=False, **k):
        v = [Vector(p) for p in verts]
        if (solid or closed(v, faces)) and volume(v, faces) < 0:
            faces, uvs = [f[::-1] for f in faces], uvs and [q[::-1] for q in uvs]
        straight(v, faces, mat, uvs=uvs, **k)
        kept = SHARE.setdefault(M._part.name, [])
        kept += [CARE.get(making, 1.0) * glare] * (len(M._part.verts) - len(kept))

    def weighed_tube(*a, **k):
        inner = M.mesh  # whatever bends or paints it at the moment
        M.mesh = lambda v, f, m, **q: inner(v, f, m, solid=True, **q)
        try:
            tube(*a, **k)
        finally:
            M.mesh = inner

    M.mesh, M.tube = weigh, weighed_tube


right_side_out()

# How finely the light on a thing is kept, against 1 for a plain crate. The kit
# gives every square metre as many light-map pixels as any other, and then a
# wall gets a hundred times what the maker's face gets.
CARE = dict(lining=0.72, floor=0.9, chimney=0.8, shelves=1.1, stove=1.25, firewood=1.15, drying_line=1.5, for_fun=1.3, on_the_bench=1.7,
            maker=1.8, model=1.7, tool_wall=1.35, toy_shelf=1.7, pinned=1.2, window=1.2, bench_lamp=1.5, pendant=1.4, hooks=1.2,
            rocking_chair=1.35, yarn=1.8, marble_run=1.6, moose=1.4, leak=1.4, railway=2.2, clock=1.5, height_chart=1.3, mouse_door=2.2, gull=1.5)
SHARE = {}  # part -> one such number for every point
making = ""  # what is being made at the moment
glare = 1.0


@contextlib.contextmanager
def beside_a_bulb():
    """The brightest half per cent of the map sets the scale for all of it. The
    inside of a lampshade is white whatever one does: it gets few pixels, so
    that the dark corners keep their steps."""
    global glare
    glare = 0.25
    try:
        yield
    finally:
        glare = 1.0


def share_out():
    """While the kit lays out the map, everything is as large as it matters."""
    lay_out = M._light_uvs

    def by_care():
        real = []
        for o in (o for o in M.objects if o["baked"]):
            co = np.empty(len(o.data.vertices) * 3, np.float32)
            o.data.vertices.foreach_get("co", co)
            real.append((o, co))
            o.data.vertices.foreach_set("co", (co.reshape(-1, 3) * np.array(SHARE[o.name], np.float32)[:, None]).ravel())
        done = lay_out()
        for o, co in real:
            o.data.vertices.foreach_set("co", co)
            o.data.update()
        no_slivers()
        return done

    M._light_uvs = by_care


def no_slivers(least=2.3):
    """An edge a millimetre wide gets no pixel of its own in the map, and then
    it shows the light of whatever lies beside it there. Every piece is pulled
    out until it is `least` pixels across, and the map is packed again."""
    for o in (o for o in M.objects if o["baked"]):
        me = o.data
        at, uv = np.empty(len(me.loops), np.int32), np.empty(len(me.loops) * 2, np.float32)
        me.loops.foreach_get("vertex_index", at)
        me.uv_layers["Light"].uv.foreach_get("vector", uv)
        uv = uv.reshape(-1, 2)
        # faces that share a point on the skin and in the map are one piece
        spots = np.unique(np.column_stack([at, np.round(uv * 2**21).astype(np.int64)]), axis=0, return_inverse=True)[1].ravel().tolist()
        head, first = list(range(len(me.polygons))), {}

        def piece(a):
            while head[a] != a:
                head[a] = head[head[a]]
                a = head[a]
            return a

        for p in me.polygons:
            for i in p.loop_indices:
                head[piece(p.index)] = piece(first.setdefault(spots[i], p.index))
        own = np.repeat([piece(p.index) for p in me.polygons], [p.loop_total for p in me.polygons])
        lo, hi = np.full((len(head), 2), 9.0, np.float32), np.full((len(head), 2), -9.0, np.float32)
        np.minimum.at(lo, own, uv)
        np.maximum.at(hi, own, uv)
        wide = np.maximum(1.0, np.minimum(200.0, least / M.res / np.maximum(hi - lo, 1e-7)))
        me.uv_layers["Light"].uv.foreach_set("vector", (lo[own] + (uv - lo[own]) * wide[own]).astype(np.float32).ravel())
        me.update()
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="FRACTION", margin=1.6 / M.res, shape_method="AABB")
    bpy.ops.object.mode_set(mode="OBJECT")


share_out()


def bake_as_one():
    """The kit bakes part after part into one picture, and the margin it paints
    round each part runs over narrow pieces of the parts before it: the maker's
    hat had a black stripe that belonged to the rocking chair. So one copy of
    everything is baked instead, and the margin only goes where nothing is.
    (Two copies, if some part is ever marked `moves`.)"""
    kit_bake = M.bake

    def bake(**how):
        parts, lay_out = M.objects, M._light_uvs

        def joined():
            if not lay_out():
                return False
            whole = []
            for goes in (False, True):
                some = [o for o in parts if o["baked"] and bool(o.get("moves")) == goes]
                if not some:
                    continue
                bpy.ops.object.select_all(action="DESELECT")
                for o in some:
                    twin = o.copy()
                    twin.data = o.data.copy()
                    bpy.context.scene.collection.objects.link(twin)
                    bpy.context.view_layer.objects.active = twin
                    twin.select_set(True)
                    o.hide_render = True
                bpy.ops.object.join()
                whole.append(bpy.context.view_layer.objects.active)
            M.objects = whole
            return True

        M._light_uvs = joined
        try:
            kit_bake(**how)
        finally:
            for o in M.objects if M.objects is not parts else ():
                bpy.data.objects.remove(o)
            M.objects, M._light_uvs = parts, lay_out
            for o in parts:
                o.hide_render = False

    M.bake = bake


bake_as_one()


# ================================================================== helpers


def curve(pts, n=5, closed=False):
    """A smooth line through the points, n steps to a span."""
    P = [Vector(p) for p in pts]
    N, out = len(P), []
    for i in range(N if closed else N - 1):
        if closed:
            p0, p1, p2, p3 = P[i - 1], P[i], P[(i + 1) % N], P[(i + 2) % N]
        else:
            p0, p1, p2, p3 = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, N - 1)]
        for k in range(n):
            t = k / n
            out.append(0.5 * ((2 * p1) + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t**3))
    return out if closed else out + [P[-1].copy()]


def rrect(w, h, r, n=4):
    """Outline of a rectangle with rounded corners, anticlockwise."""
    out = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        out += [Vector((cx + r * math.cos(math.radians(a0 + 90 * i / n)), cy + r * math.sin(math.radians(a0 + 90 * i / n)))) for i in range(n + 1)]
    return out


def ring(rx, ry=None, n=20, cx=0.0, cy=0.0):
    ry = rx if ry is None else ry
    return [Vector((cx + rx * math.cos(2 * math.pi * i / n), cy + ry * math.sin(2 * math.pi * i / n))) for i in range(n)]


@contextlib.contextmanager
def bent(fn):
    """Whatever is made inside is pushed about by fn(point) -> point: dents,
    worn steps, warped boards. Points are in the shape's own axes."""
    straight = M.mesh
    M.mesh = lambda verts, *a, **k: straight([fn(Vector(v)) for v in verts], *a, **k)
    try:
        yield
    finally:
        M.mesh = straight


@contextlib.contextmanager
def crisp(fn):
    """Paint with a sharp edge: one colour to a face, fn(its middle, which
    face it is) -> tint. limb() makes its faces ring by ring."""
    straight = M.mesh

    def mesh(verts, faces, *a, **k):
        part, base = M._part, len(M._part.tints)
        k["tint"] = None
        straight(verts, faces, *a, **k)
        for i, f in enumerate(faces):
            part.tints[base + i] = [tint_of(fn(sum((Vector(verts[q]) for q in f), Vector((0, 0, 0))) / len(f), i))] * len(f)

    M.mesh = mesh
    try:
        yield
    finally:
        M.mesh = straight


def inset(P, b):
    """The outline P (anticlockwise) moved in by b, or out if b is negative."""
    out, n = [], len(P)
    for i in range(n):
        e0, e1 = (P[i] - P[i - 1]), (P[(i + 1) % n] - P[i])
        n0 = Vector((-e0.y, e0.x)).normalized() if e0.length else Vector((0, 0))
        n1 = Vector((-e1.y, e1.x)).normalized() if e1.length else Vector((0, 0))
        m = n0 + n1
        out.append(P[i] + (m / max(m.dot(m) / 2, 0.55)) * b if m.length > 1e-6 else P[i].copy())
    return out


def ccw(poly):
    P = [Vector((p[0], p[1])) for p in poly]
    if sum(a.x * b.y - b.x * a.y for a, b in zip(P, P[1:] + P[:1])) < 0:
        P.reverse()
    return P


def cut(poly, depth, at, mat, rot=(0, 0, 0), bevel=0.003, tint=None, grain="y", back=True):
    """A shape sawn out of a board. poly: its outline (x, y); it is `depth`
    thick along z, centred on `at`, with its edges broken by a bevel."""
    P = ccw(poly)
    n, z, b = len(P), depth / 2, min(bevel, depth * 0.45)
    inner = inset(P, b)
    rings = [(inner, z), (P, z - b), (P, -z + b), (inner, -z)] if back else [(inner, z), (P, z - b), (P, -z)]
    v = [(q.x, q.y, zz) for pts, zz in rings for q in pts]
    f = [tuple(range(n))]
    for k in range(len(rings) - 1):
        f += [(k * n + i, (k + 1) * n + i, (k + 1) * n + (i + 1) % n, k * n + (i + 1) % n) for i in range(n)]
    if back:
        f.append(tuple((len(rings) - 1) * n + i for i in reversed(range(n))))
    with M.at(at, rot):
        M.mesh(v, f, mat, tint=tint, grain=grain, smooth=True)


def plate(outer, inner, depth, at, mat, rot=(0, 0, 0), tint=None, grain="y"):
    """A flat ring: the frame of a stove door, an arch, a washer. Both outlines
    have the same number of points. Its back lies on `at`, it faces z."""
    n = len(outer)
    if sum(outer[i - 1][0] * outer[i][1] - outer[i][0] * outer[i - 1][1] for i in range(n)) < 0:
        outer, inner = list(outer)[::-1], list(inner)[::-1]
    v = [(q[0], q[1], depth) for q in outer] + [(q[0], q[1], depth) for q in inner] + [(q[0], q[1], 0) for q in outer] + [(q[0], q[1], 0) for q in inner]
    f = []
    for i in range(n):
        j = (i + 1) % n
        f += [(i, j, n + j, n + i), (2 * n + i, 2 * n + j, j, i), (n + i, n + j, 3 * n + j, 3 * n + i)]
    with M.at(at, rot):
        M.mesh(v, f, mat, tint=tint, grain=grain, smooth=True)


def slab(w, h, d, at, mat, rot=(0, 0, 0), bevel=0.003, tint=None, grain="y", vary=0.0):
    """A block whose back is never seen, 18 triangles: bricks, plates, boards
    on a wall. Its back lies on `at` and it faces z."""
    x, y, b = w / 2, h / 2, min(bevel, d * 0.6, w * 0.3, h * 0.3)
    tint = tint_of(tint)
    if vary:
        k = 1 + rnd(-vary, vary)
        tint = tuple(c * k for c in tint)
    v = [(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0), (-x, -y, d - b), (x, -y, d - b), (x, y, d - b), (-x, y, d - b),
         (-x + b, -y + b, d), (x - b, -y + b, d), (x - b, y - b, d), (-x + b, y - b, d)]
    f = [(8, 9, 10, 11)] + [(i + 4, (i + 1) % 4 + 4, (i + 1) % 4 + 8, i + 8) for i in range(4)] + [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)]
    with M.at(at, rot):
        M.mesh(v, f, mat, tint=tint, grain=grain)


def frames(P, up):
    """For every point of a line: its two directions sideways. They follow each
    other, also where the line runs along `up` or leans past it."""
    D = [(P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized() for i in range(len(P))]
    side = [d.cross(up) for d in D]
    last = next((q.normalized() for q in side if q.length > 1e-4), D[0].orthogonal().normalized())
    out = []
    for d, q in zip(D, side):
        q = q.normalized() if q.length > 1e-4 else last
        last = -q if q.dot(last) < 0 else q
        out.append((last, last.cross(d).normalized()))
    return out


def limb(pts, radii, mat, seg=14, flat=1.0, n=4, tint=None, up=(0, 1, 0)):
    """A carved, rounded form along a line: bodies, necks, tails, sleeves.
    flat squashes it across `up`; tint may be a function of (t, point)."""
    P = curve(pts, n)
    rad = [v.x for v in curve([(r, 0) for r in radii], n)]
    up = Vector(up)
    spec = M.specs[mat]
    tu, tv = TILE.get(spec.get("c"), (1.0, 1.0))
    verts, uvs, faces, run, runs = [], [], [], 0.0, []
    ou, ov = R.random(), R.random()
    rmax = max(rad)
    circ = max(1, round(2 * math.pi * rmax / tu))
    side = frames(P, up)
    for i, p in enumerate(P):
        s, u = side[i]
        if i:
            run += (p - P[i - 1]).length
        runs.append(run)
        for j in range(seg):
            a = 2 * math.pi * j / seg
            verts.append(p + (s * math.cos(a) * flat + u * math.sin(a)) * max(rad[i], 0.0004))
    for i in range(len(P) - 1):
        for j in range(seg):
            k = (j + 1) % seg
            faces.append((i * seg + j, i * seg + k, (i + 1) * seg + k, (i + 1) * seg + j))
            uvs.append(tuple((ou + q / seg * circ, ov + w / tv) for q, w in ((j, runs[i]), (j + 1, runs[i]), (j + 1, runs[i + 1]), (j, runs[i + 1]))))
    last = (len(P) - 1) * seg
    faces += [tuple(range(seg - 1, -1, -1)), tuple(last + j for j in range(seg))]
    uvs += [[(ou, ov)] * seg, [(ou, ov)] * seg]
    if callable(tint):
        tint = [tint(i // seg / (len(P) - 1), v) for i, v in enumerate(verts)]
    M.mesh(verts, faces, mat, uvs=uvs, tint=tint, smooth=True)


def skin_of(pts, radii, flat=1.0, up=(0, 1, 0), n=4):
    """The surface that limb() makes of the same line, as fn(t, a, lift) ->
    point, so that it can be painted on. t runs 0..1 evenly along it, a goes
    round it."""
    P, rad = curve(pts, n), [v.x for v in curve([(r, 0) for r in radii], n)]
    side, last = frames(P, Vector(up)), len(P) - 1
    run = [0.0]
    for p, q in zip(P, P[1:]):
        run.append(run[-1] + (q - p).length)

    def at(t, a, lift=0.0):
        d = max(0.0, min(0.9999, t)) * run[-1]
        i = next(k for k in range(last) if run[k + 1] >= d)
        q = i + (d - run[i]) / max(1e-9, run[i + 1] - run[i])
        out = []
        for k in (i, i + 1):
            s, u = side[k]
            out.append((s * math.cos(a) * flat + u * math.sin(a)) * rad[k])
        o = out[0].lerp(out[1], q - i)
        return P[i].lerp(P[i + 1], q - i) + o + o.normalized() * lift

    return at


def patch(skin, t0, a0, L, r):
    """A flat drawing laid on such a surface: fn(x, y, lift), in metres from
    the place (t0, a0). L is the length of the limb; r is how thick it is
    there, negative on its far side so that the drawing is not mirrored."""
    return lambda x, y, lift: skin(t0 + x / L, a0 + y / r, lift)


def daub(put, poly, tint, lift=0.0014, mat="white_gloss"):
    """A dab of paint with the outline poly, on a patch()."""
    n = len(poly)
    c = (sum(p[0] for p in poly) / n, sum(p[1] for p in poly) / n)
    v = [put(c[0], c[1], lift)] + [put(p[0], p[1], lift) for p in poly]
    f = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    a, b = v[1] - v[0], v[2] - v[0]
    if a.cross(b).dot(v[0] - put(c[0], c[1], lift - 0.01)) < 0:
        f = [q[::-1] for q in f]
    M.mesh(v, f, mat, tint=tint, smooth=True)


def ribbon(pts, width, thick, mat, across=(1, 0, 0), tint=None, n=1, taper=None, grain=None):
    """A flat strip bent along a line: skis, runners, straps, splint."""
    P = curve(pts, n) if n > 1 else [Vector(p) for p in pts]
    A = Vector(across).normalized()
    verts, faces, uvs = [], [], []
    tu, tv = TILE.get(M.specs[mat].get("c"), (1.0, 1.0))
    run, ou, ov = 0.0, R.random(), R.random()
    rows = []
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        nn = A.cross(d).normalized()
        w = width * (taper(i / (len(P) - 1)) if taper else 1) / 2
        if i:
            run += (p - P[i - 1]).length
        rows.append((run, w))
        verts += [p - A * w + nn * thick / 2, p + A * w + nn * thick / 2, p + A * w - nn * thick / 2, p - A * w - nn * thick / 2]
    for i in range(len(P) - 1):
        (r0, w0), (r1, w1) = rows[i], rows[i + 1]
        for j in range(4):
            k = (j + 1) % 4
            faces.append((i * 4 + j, i * 4 + k, i * 4 + 4 + k, i * 4 + 4 + j))
            a, b = (0, 2 * w0) if j in (0, 2) else (0, thick)
            uvs.append([(ou + a / tu, ov + r0 / tv), (ou + b / tu, ov + r0 / tv), (ou + b / tu, ov + r1 / tv), (ou + a / tu, ov + r1 / tv)])
    e = len(verts) - 4
    faces += [(3, 2, 1, 0), (e, e + 1, e + 2, e + 3)]
    uvs += [[(ou, ov)] * 4] * 2
    M.mesh(verts, faces, mat, uvs=uvs, tint=tint, smooth=True)


def tinted_ball(r, at, mat, fn, seg=32, rings=20, squash=1.0, rot=(0, 0, 0), grain=1):
    """A turned ball, painted: fn(point on the unit ball) -> tint."""
    v, f, uv, tints = [], [], [], []
    tu, tv = TILE.get(M.specs[mat].get("c"), (1, 1))
    for i in range(rings + 1):
        b = math.pi * i / rings
        for j in range(seg):
            a = 2 * math.pi * j / seg
            q = Vector((math.sin(b) * math.sin(a), -math.cos(b), math.sin(b) * math.cos(a)))
            v.append((q.x * r, q.y * r * squash, q.z * r))
            tints.append(tint_of(fn(q)))
    c = max(1, round(2 * math.pi * r / tu))
    for i in range(rings):
        for j in range(seg):
            k = (j + 1) % seg
            q = [(i * seg + j, j, i), (i * seg + k, j + 1, i), ((i + 1) * seg + k, j + 1, i + 1), ((i + 1) * seg + j, j, i + 1)]
            if i == 0:
                q = [q[0], q[2], q[3]]
            elif i == rings - 1:
                q = [q[0], q[1], q[3]]
            f.append(tuple(w[0] for w in q))
            uv.append([(w[1] / seg * c * grain, math.pi * r * w[2] / rings / tv * grain) for w in q])
    with M.at(at, rot):
        M.mesh(v, f, mat, uvs=uv, tint=tints, smooth=True)


def mixc(a, b, t):
    a, b = tint_of(a), tint_of(b)
    return tuple(x + (y - x) * max(0.0, min(1.0, t)) for x, y in zip(a, b))


def dot(r, at, mat, rot=(0, 0, 0), tint=None, seg=8):
    """A flat round spot facing y (nail heads, sugar, buttons)."""
    with M.at(at, rot):
        M.mesh([(math.sin(2 * math.pi * i / seg) * r, 0, math.cos(2 * math.pi * i / seg) * r) for i in range(seg)], [tuple(range(seg))], mat, tint=tint)


def blob(at, r, mat, tint=None, n=13, lift=0.003, stretch=1.0, rough=0.35, rot=(0, 0, 0), arms=0.0):
    """Something spilt: a flat, slightly domed puddle, facing y."""
    o, q = rnd(0, 50), rnd(0, 6)
    P = []
    for i in range(n):
        a = 2 * math.pi * i / n
        k = 1 + rough * noise.noise((math.cos(a) * 1.3 + o, math.sin(a) * 1.3, o)) + arms * max(0, math.sin(a * 5 + q)) ** 3
        P.append((math.sin(a) * r * k * stretch, math.cos(a) * r * k))
    v = [(0, lift, 0)] + [(x * 0.72, lift * 0.85, z * 0.72) for x, z in P] + [(x, 0.0, z) for x, z in P]
    f = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)] + [(1 + i, 1 + n + i, 1 + n + (i + 1) % n, 1 + (i + 1) % n) for i in range(n)]
    with M.at(at, rot):
        M.mesh(v, f, mat, tint=tint, smooth=True)


def atlas(name, box=(0, 0, 1, 1)):
    """The corners of one paper in the atlas, as (u0, v0, u1, v1)."""
    x, y, w, h = PAPER[name]
    b = 2.0
    u0, u1, v0, v1 = (x + b) / 1024, (x + w - b) / 1024, 1 - (y + h - b) / 1024, 1 - (y + b) / 1024
    return u0 + (u1 - u0) * box[0], v0 + (v1 - v0) * box[1], u0 + (u1 - u0) * box[2], v0 + (v1 - v0) * box[3]


def paper(name, w, at, rot=(0, 0, 0), curl=0.012, pin="#b8321f", mat="workshop_papers", h=None, uv=None, tint=None, nx=3, ny=4):
    """A sheet pinned up by its top: its lower corners have come forward."""
    h = h or w * PAPER[name][3] / PAPER[name][2]
    u0, v0, u1, v1 = uv or atlas(name)
    s0 = R.choice((-1, 1))
    lift = lambda s, t: 0.002 + curl * (1 - t) ** 2 * (0.35 + 0.65 * (s if s0 > 0 else 1 - s)) + 0.25 * curl * (2 * s - 1) ** 2
    with M.at(at, rot):
        M.sheet(lambda s, t: ((s - 0.5) * w, (t - 0.5) * h, lift(s, t)), nx, ny, mat, uv=lambda s, t: (u0 + (u1 - u0) * s, v0 + (v1 - v0) * t), tint=tint)
        if pin:
            M.ball(0.0075, (rnd(-0.01, 0.01), h / 2 - 0.012, 0.008), "white_gloss", seg=8, rings=5, tint=pin)


def label(name, w, h, at, rot=(0, 0, 0)):
    """A paper label pasted flat on a box."""
    u0, v0, u1, v1 = atlas(name)
    with M.at(at, rot):
        M.mesh([(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [(0, 1, 2, 3)], "workshop_papers", uvs=[((u0, v0), (u1, v0), (u1, v1), (u0, v1))])


def shaving(at, r=0.02, w=0.012, turns=1.8, rot=None, seg=11, tint=None):
    """One curl off the plane: a thin ribbon wound like a spring."""
    rot = rot or (rnd(-25, 25), rnd(0, 360), rnd(65, 115))
    k, th, pitch = rnd(0.15, 0.45), turns * 2 * math.pi, rnd(1.0, 1.9) * w
    tint = tint or mixc("#ffffff", "#e9c89a", R.random())
    tu, tv = TILE[M.specs["raw_timber"]["c"]]
    L, v, uv = r * (1 - k / 2) * th, [], []
    for side in (0, 1):  # outside, inside; they meet at both ends
        for i in range(seg + 1):
            s = i / seg
            q = r * (1 - k * s) - side * 0.0012 * (0 < i < seg)
            for t in (0, 1):
                v.append((q * math.cos(s * th), (t - 0.5) * w * (1 - 0.5 * (2 * s - 1) ** 6) + (s - 0.5) * pitch * turns, q * math.sin(s * th)))
                uv.append((s * L / tu, t * w / tv))
    f = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(seg)]
    f += [tuple(2 * seg + 2 + c for c in q[::-1]) for q in f]
    with M.at(at, rot):
        M.mesh(v, f, "raw_timber", tint=tint, uvs=[[uv[c] for c in q] for q in f], smooth=True)


# ================================================================== the room

WIN = (1.17, 1.47, 0.90, 0.90)  # window: middle x, middle y, width, height
HATCH = (1.74, 2.42, -1.95, -0.92)  # the hole the ladder goes up through
JOISTS = (-2.42, -1.74, -1.05, -0.34, 0.36, 1.05, 1.70, 2.46)


def wear(x, z):
    """How light the floor is: walked pale from the door to the bench, dark in
    the corners, sooty before the stove."""
    path = [(-1.7, 2.2), (-0.9, 1.3), (0.2, -0.3), (0.5, -1.1), (1.3, -1.1)]
    d = 9.0
    for (x0, z0), (x1, z1) in zip(path, path[1:]):
        dx, dz = x1 - x0, z1 - z0
        t = max(0, min(1, ((x - x0) * dx + (z - z0) * dz) / (dx * dx + dz * dz)))
        d = min(d, math.hypot(x - x0 - dx * t, z - z0 - dz * t))
    k = 0.78 + 0.26 * math.exp(-((d / 0.42) ** 2))
    k -= 0.20 * math.exp(-(2.6 - abs(x)) / 0.16) + 0.20 * math.exp(-(z + 2.2) / 0.2)
    k -= 0.22 * math.exp(-(((x + 1.45) / 0.5) ** 2 + ((z + 0.62) / 0.3) ** 2))
    return k + 0.07 * noise.noise((x * 2.1, z * 1.3, 3))


def floor():
    # wide boards running in from the front, each one its own shade
    n = 25
    w = 5.2 / n
    for i in range(n):
        x0, x1, b = -2.6 + i * w, -2.6 + (i + 1) * w, 0.0055
        z, cuts = -2.2, [-2.2]
        while z < 2.2:
            z += rnd(1.3, 2.9)
            cuts.append(min(z, 2.2) if z < 1.8 else 2.2)
            if cuts[-1] == 2.2:
                break
        for z in cuts[1:-1]:
            M.mesh([(x0, -0.0052, z + 0.005), (x1, -0.0052, z + 0.005), (x1, -0.0052, z - 0.002), (x0, -0.0052, z - 0.002)], [(0, 1, 2, 3)], "pine_dark", tint=0.25)
        for z0, z1 in zip(cuts, cuts[1:]):
            z0 += 0.0018 if z0 > -2.2 else 0
            shade, dy = rnd(0.86, 1.08), rnd(-0.0015, 0.0015)
            m = max(2, round((z1 - z0) / 0.4))
            v, uv, f, t = [], [], [], []
            ou, ov = R.random(), R.random()
            for j in range(m + 1):
                zz = z0 + (z1 - z0) * j / m
                k = shade * wear((x0 + x1) / 2, zz)
                for x, y, dirt in ((x0, -0.0046, 0.2), (x0 + b, dy, 1), (x1 - b, dy, 1), (x1, -0.0046, 0.2)):
                    v.append((x, y, zz))
                    t.append((k * dirt, k * 0.985 * dirt, k * 0.96 * dirt))
            for j in range(m):
                for q in range(3):
                    a = j * 4 + q
                    f.append((a + 4, a + 5, a + 1, a))
                    uv.append([(ou + v[c][0] / 0.55, ov + v[c][2] / 1.1) for c in f[-1]])
            M.mesh(v, f, "pine_floor", uvs=uv, tint=t)
            for zz in {round(z0 + 0.05, 2), round(z1 - 0.05, 2)} | {round(q, 2) for q in (-1.2, 0.1, 1.4) if z0 + 0.15 < q < z1 - 0.15}:
                for sx in (0.2, 0.8):
                    dot(0.0048, (x0 + (x1 - x0) * sx + rnd(-0.004, 0.004), dy + 0.0013, zz + rnd(-0.006, 0.006)), "iron", seg=5)
    # the cut edge of the slab: a folding rule, brass hinges at every metre
    M.box((5.32, 0.03, 0.05), (0, -0.017, 2.172), "pine_dark", tint="#c9b08c", skip="tkb", bevel=0.003)
    v = [(-2.66, -0.25, 2.196), (2.66, -0.25, 2.196), (2.66, -0.034, 2.196), (-2.66, -0.034, 2.196)]
    M.mesh(v, [(0, 1, 2, 3)], "workshop_rule", uvs=[((-0.06, 0.06), (5.26, 0.06), (5.26, 0.94), (-0.06, 0.94))], jitter=False)
    for x in (-1.6, -0.6, 0.4, 1.4, 2.4):
        M.lathe([(0.046, 0), (0.046, 0.006), (0.043, 0.008), (0, 0.008)], (x, -0.142, 2.196), "brass", rot=(90, 0, 0), seg=18)
        M.lathe([(0.013, 0), (0.011, 0.004), (0, 0.004)], (x, -0.142, 2.204), "tin", rot=(90, 0, 0), seg=9)


def planks(u0, u1, v0, v1, put, mat, width, tint, holes=(), lengths=3.0, vary=0.09, flip=False):
    """Tongue and groove, seen from one side only: a face and two chamfers to a
    board. The boards run along u; put(u, v, d) sets a point d proud of the wall."""
    n = max(1, round((v1 - v0) / width))
    w, b, g = (v1 - v0) / n, 0.0050, -0.0042  # board, chamfer, bottom of the groove
    tu, tv = TILE[M.specs[mat]["c"]]
    base = tint_of(tint)
    for i in range(n):
        a0, a1 = v0 + i * w, v0 + (i + 1) * w
        runs = [(u0, u1)]
        for hu0, hu1, hv0, hv1 in holes:
            if a1 > hv0 + 0.004 and a0 < hv1 - 0.004:
                runs = [r for q0, q1 in runs for r in ((q0, min(q1, hu0)), (max(q0, hu1), q1)) if r[1] - r[0] > 0.01]
        cuts = []
        for q0, q1 in runs:
            p = q0
            while p < q1:
                e = p + rnd(0.6, 1.3) * lengths
                e = q1 if q1 - e < 0.5 else e
                cuts.append((p, e))
                p = e
        for p0, p1 in cuts:
            k, d, ou, ov = 1 + rnd(-vary, vary), rnd(-0.0010, 0.0010), R.random(), R.random()
            rows = [(a0, g), (a0 + b, d), (a1 - b, d), (a1, g)]
            v = [put(p, r, q) for r, q in rows for p in (p0, p1)]
            uv = [(ou + r / tu, ov + p / tv) for r, q in rows for p in (p0, p1)]
            f = [(j * 2, j * 2 + 1, j * 2 + 3, j * 2 + 2) for j in range(3)]
            f = [q[::-1] for q in f] if flip else f
            # the dirt of years in the grooves; it also draws the boards where the light is flat
            M.mesh(v, f, mat, uvs=[[uv[c] for c in q] for q in f], tint=[tuple(c * k * dirt for c in base) for dirt in (0.22, 1, 1, 0.22) for _ in (p0, p1)])


def lining():
    cx, cy, w, h = WIN
    holes = [(cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2), (-1.9, -1.1, 0, H)]
    top = H - 0.015
    for lo, hi, mat, tint, wd in ((0.0, RAIL, "white_wood", GREEN, 0.137), (RAIL, top, "pine", HONEY, 0.131)):
        planks(-2.6, 2.6, lo, hi, lambda u, v, d: (u, v, -2.2 + d), mat, wd, tint, holes=holes)
        planks(-2.2, 2.2, lo, hi, lambda u, v, d: (-2.6 + d, v, u), mat, wd, tint, flip=True)
        planks(-2.2, 2.2, lo, hi, lambda u, v, d: (2.6 - d, v, u), mat, wd, tint)
    dark = "#5b7566"
    # skirting
    for x0, x1 in ((-2.6, -1.9), (-1.1, 2.6)):
        M.box((x1 - x0, 0.11, 0.018), ((x0 + x1) / 2, 0.055, -2.191), "white_wood", tint=dark, skip="kb")
    for sx in (-1, 1):
        M.box((0.018, 0.11, 4.4), (sx * 2.591, 0.055, 0), "white_wood", tint=dark, skip="b")
        # the lining's own edge, closed toward the viewer, a hair proud of the boards
        M.box((0.0625, H, 0.05), (sx * 2.62875, H / 2, 2.175), "white_wood", tint=dark, skip="tbk", bevel=0.006)
        M.box((0.03, H, 0.03), (sx * 2.585, H / 2, -2.185), "pine_dark", tint="#d8b48c", skip="tbk")
    # the shelf rail
    rail = dict(tint="#c9a37a", bevel=0.005)
    M.box((0.70, 0.024, 0.12), (-2.25, RAIL, -2.14), "pine", **rail)
    M.box((0.86, 0.024, 0.12), (2.17, RAIL, -2.14), "pine", **rail)
    M.box((0.12, 0.024, 4.38), (-2.54, RAIL, 0), "pine", **rail)
    M.box((0.17, 0.024, 4.38), (2.515, RAIL, 0), "pine", **rail)
    br = [(0, 0), (0.085, 0), (0.084, -0.018), (0.066, -0.036), (0.040, -0.044), (0.026, -0.062), (0.020, -0.098), (0.012, -0.116), (0, -0.120)]
    for z in (-1.9, -0.95, 0.1, 1.15, 2.05):
        cut(br, 0.02, (-2.6, RAIL - 0.012, z), "pine", tint="#b98f64")
        cut(br, 0.02, (2.6, RAIL - 0.012, z), "pine", rot=(0, 180, 0), tint="#b98f64")
    # ceiling and joists
    planks(-2.6, 2.6, -2.2, 2.2, lambda u, v, d: (u, top - d, v), "pine", 0.15, "#e6bd8a", holes=[HATCH], lengths=2.6, vary=0.1)
    M.mesh([(-2.6, H, 2.2), (2.6, H, 2.2), (2.6, H - 0.013, 2.2), (-2.6, H - 0.013, 2.2)], [(3, 2, 1, 0)], "pine", tint="#c99a68", grain="x")
    for x in JOISTS:
        M.box((0.075, 0.118, 4.4), (x, top - 0.059, 0), "pine", tint="#b98a5c", skip="tk", bevel=0.009, vary=0.08, sawn="#f0b67c")
    for z in HATCH[2:]:
        M.box((0.70, 0.112, 0.05), (2.08, top - 0.056, z), "pine", tint="#b98a5c", skip="tlr", bevel=0.006)


# ================================================================== the fire


def chimney():
    # mortar first, then the bricks standing proud of it, one by one
    M.box((0.79, H, 0.44), (-1.5, H / 2, -1.978), "plaster", tint="#9c8d79", skip="kbt", bevel=0)
    n = 30
    ch = H / n
    reds = ("#a24d33", "#8b3d29", "#b9694a", "#96452f", "#7a3426", "#a85a3c")

    def clay(x, y):
        soot = 1 - 0.55 * math.exp(-(((x + 1.5) / 0.26) ** 2) - ((y - 1.15) / 0.55) ** 2)
        k = rnd(0.82, 1.08) * soot
        return tuple(c * k for c in srgb(R.choice(reds)))

    for i in range(n):
        y = (i + 0.5) * ch
        odd = i % 2
        xs = [-1.905, -1.6333, -1.3667, -1.095] if odd else [-1.905, -1.7667, -1.5, -1.2333, -1.095]
        tones = [clay((p + q) / 2, y) for p, q in zip(xs, xs[1:])]
        for (p, q), t in zip(zip(xs, xs[1:]), tones):
            slab(q - p - (0.0055 if p < -1.9 or q > -1.1 else 0.011), ch - 0.011, 0.012 + rnd(0, 0.004), ((p + q) / 2 + (0.0028 if p < -1.9 else -0.0028 if q > -1.1 else 0), y, -1.758), "plaster", tint=t, bevel=0.004)
        # round the corners: the same brick shows its end or its side
        d0 = 0.125 if odd else 0.255
        for sx, t in ((-1, tones[0]), (1, tones[-1])):
            slab(d0 - 0.008, ch - 0.011, 0.010, (-1.5 + sx * 0.395, y, -1.7475 - d0 / 2), "plaster", rot=(0, sx * 90, 0), tint=t, bevel=0.004)
            slab(0.45 - d0 - 0.008, ch - 0.011, 0.010, (-1.5 + sx * 0.395, y, -2.2 + (0.45 - d0) / 2), "plaster", rot=(0, sx * 90, 0), tint=clay(-1.1, y), bevel=0.004)
    # the hearth: three slabs of granite, one of them cracked long ago
    for x0, x1 in ((-2.04, -1.66), (-1.655, -1.24), (-1.235, -0.96)):
        M.box((x1 - x0, 0.05, 0.93), ((x0 + x1) / 2, 0.025, -1.285), "stone", tint=rnd(0.72, 0.92), skip="bk", bevel=0.008, seg=2)
    for _ in range(7):
        blob((-1.5 + rnd(-0.35, 0.35), 0.0508, -0.98 + rnd(-0.08, 0.12)), rnd(0.02, 0.06), "plaster", tint="#57483c", lift=0.0015)


def arch(w, h, n=8, foot=0.02):
    """A door outline: straight sides, a round top. 2 n + 5 points."""
    r = w / 2
    side = h - r * 0.62
    pts = [(-r + foot, 0), (r - foot, 0), (r, foot)] + [(r * math.cos(math.pi * i / n), side + r * 0.62 * math.sin(math.pi * i / n)) for i in range(n + 1)] + [(-r, foot)]
    return pts


def stove():
    iron, w, d = "iron", 0.46, 0.40
    with M.at((-1.5, 0.05, -1.42)):
        for sx in (-1, 1):
            for sz in (-1, 1):
                limb([(sx * 0.19, 0.185, sz * 0.16), (sx * 0.222, 0.14, sz * 0.19), (sx * 0.215, 0.07, sz * 0.182), (sx * 0.222, 0.02, sz * 0.19), (sx * 0.226, 0.0, sz * 0.194)], [0.040, 0.034, 0.020, 0.022, 0.029], iron, seg=8, n=2)
        cut(rrect(0.53, 0.47, 0.03, 3), 0.028, (0, 0.188, 0), iron, rot=(90, 0, 0), bevel=0.008)
        # the box: sides, and a front in pieces round the fire's window
        for sx in (-1, 1):
            M.box((0.022, 0.51, d), (sx * (w / 2 - 0.011), 0.457, 0), iron, bevel=0.004, skip="tb")
            for y, hh in ((0.27, 0.02), (0.645, 0.02)):
                M.box((0.012, hh, d - 0.07), (sx * (w / 2 + 0.004), y, 0), iron, bevel=0.004)
            for z in (-0.155, 0.155):
                M.box((0.012, 0.355, 0.02), (sx * (w / 2 + 0.004), 0.457, z), iron, bevel=0.004)
            with M.at((sx * (w / 2 + 0.003), 0.457, 0), (0, sx * 90, 0)):  # a cast sun on each side
                M.lathe([(0.042, 0.0), (0.034, 0.006), (0, 0.007)], (0, 0, 0), iron, rot=(90, 0, 0), seg=14)
                for k in range(12):
                    with M.at((0, 0, 0), (0, 0, k * 30)):
                        M.box((0.009, 0.045 if k % 2 else 0.03, 0.008), (0, 0.078 if k % 2 else 0.07, 0.003), iron, bevel=0, skip="kb")
        z0 = d / 2 - 0.03
        M.box((w - 0.04, 0.155, 0.05), (0, 0.278, z0), iron, skip="kb", bevel=0.003)
        M.box((w - 0.04, 0.125, 0.05), (0, 0.65, z0), iron, skip="kt", bevel=0.003)
        for sx in (-1, 1):
            M.box((0.095, 0.24, 0.05), (sx * 0.165, 0.47, z0), iron, skip="ktb", bevel=0.003)
        # inside: the back of the fire, two logs burnt half through, embers
        with M.part("fire", origin=(0, 0.36, z0 - 0.02)):
            M.quad((0.25, 0.235), (0, 0.47, z0 - 0.02), "fire")
        for x, y, r, a in ((-0.03, 0.378, 0.020, 4), (0.035, 0.40, 0.017, -9)):
            M.cyl(r, 0.20, (x, y, z0 + 0.006), "black_gloss", rot=(0, 0, 90 + a), seg=9)
        for _ in range(10):
            M.ball(rnd(0.009, 0.017), (rnd(-0.1, 0.1), rnd(0.358, 0.372), z0 + rnd(0.0, 0.016)), "ember", seg=6, rings=4)
        # the door, its bars, hinges and the coil handle that never gets hot
        zf = d / 2 - 0.004
        o = [(x * 1.0, 0.335 + y) for x, y in arch(0.33, 0.29)]
        i = [(x, 0.368 + y) for x, y in arch(0.215, 0.205, foot=0.012)]
        plate(o, i, 0.020, (0, 0, zf), iron)
        plate([(x * 1.0, 0.359 + y) for x, y in arch(0.245, 0.228)], i, 0.028, (0, 0, zf), iron)
        for x in (-0.054, 0, 0.054):
            M.cyl(0.0042, 0.215, (x, 0.467, zf + 0.008), iron, seg=6, caps=False)
        for y in (0.40, 0.55):
            M.cyl(0.011, 0.05, (-0.178, y, zf + 0.014), iron, seg=8, bevel=0.002)
        M.tube([(0.142, 0.47, zf + 0.02), (0.150, 0.47, zf + 0.05), (0.192, 0.47, zf + 0.052)], 0.005, iron, seg=6)
        M.tube([(0.192 + 0.004 * k / 2, 0.47 + 0.010 * math.cos(k * 1.3), zf + 0.052 + 0.010 * math.sin(k * 1.3)) for k in range(20)], 0.0032, "brass", seg=5)
        # the ash door with its air wheel
        slab(0.29, 0.085, 0.016, (0, 0.268, zf), iron, bevel=0.005)
        M.lathe([(0.042, 0), (0.042, 0.006), (0.036, 0.009), (0.012, 0.009), (0.010, 0.022), (0, 0.024)], (0, 0.268, zf + 0.015), "brass", rot=(90, 0, 0), seg=18, tint=0.8)
        for k in range(5):
            a = 2 * math.pi * k / 5
            dot(0.0062, (0.024 * math.cos(a), 0.268 + 0.024 * math.sin(a), zf + 0.0255), "black_gloss", rot=(90, 0, 0), seg=7)
        with M.at((0, 0.654, zf + 0.003)):  # its name, cast in the lid: ember
            for x, line in ((-0.052, [(0.011, 0.009), (0.003, 0.015), (-0.007, 0.012), (-0.011, 0.0), (-0.007, -0.012), (0.003, -0.015), (0.011, -0.010), (0.011, -0.001), (0.002, -0.001)]), (-0.018, [(-0.008, 0.015), (-0.008, -0.015), (0.009, -0.015)]),
                            (0.018, [(0.011 * math.sin(q), 0.015 * math.cos(q)) for q in np.linspace(0, 2 * math.pi, 9)]), (0.054, [(-0.009, 0.015), (-0.009, -0.015), (0.002, -0.014), (0.010, -0.005), (0.010, 0.005), (0.002, 0.014), (-0.009, 0.015)])):
                M.tube([(x + p[0], p[1], 0) for p in line], 0.0028, "brass", seg=4, tint=0.75)
            for x in (0.012, 0.024):
                M.ball(0.0032, (x, 0.0215, 0), "brass", seg=6, rings=4, tint=0.75)
        # hob: a plate, two rings and a lid, a brass rail along the front
        cut(rrect(0.55, 0.49, 0.045, 4), 0.028, (0, 0.726, 0.005), iron, rot=(90, 0, 0), bevel=0.007)
        M.lathe([(0.135, 0), (0.135, 0.003), (0.122, 0.004), (0.120, 0.001), (0.080, 0.001), (0.078, 0.004), (0.0, 0.005)], (0.075, 0.740, 0.05), iron, seg=24)
        M.tube([(-0.25, 0.722, 0.245), (-0.25, 0.722, 0.285), (0.25, 0.722, 0.285), (0.25, 0.722, 0.245)], 0.0065, "brass", seg=8)
        # pipe: up, a stiff elbow, into the brick
        pipe = dict(tint="#6b6462")
        M.tube([(0, 0.735, -0.11), (0, 1.36, -0.11), (0, 1.455, -0.135), (0, 1.52, -0.20), (0, 1.545, -0.29), (0, 1.545, -0.345)], 0.058, "tin", seg=16, **pipe)
        for y, r in ((0.752, 0.068), (1.02, 0.0615), (1.352, 0.0625)):
            M.lathe([(r - 0.006, -0.014), (r, -0.010), (r, 0.010), (r - 0.006, 0.014)], (0, y, -0.11), "tin", seg=16, **pipe)
        M.lathe([(0.098, 0.0), (0.085, 0.012), (0.055, 0.02)], (0, 1.545, -0.336), "tin", rot=(90, 0, 0), seg=18, tint="#7d7674")
        M.tube([(0.05, 1.16, -0.11), (0.095, 1.16, -0.11), (0.112, 1.175, -0.11), (0.118, 1.155, -0.11), (0.108, 1.145, -0.11)], 0.005, "brass", seg=6)

        # coffee: a copper pot that has been dropped a few times
        with M.at((0.085, 0.746, 0.055), (0, -28, 0)):
            cop = "#ffa678"
            dents = lambda v: v * (1 - 0.10 * math.exp(-((v - Vector((0.05, 0.05, 0.06))).length / 0.032) ** 2) - 0.09 * math.exp(-((v - Vector((-0.04, 0.09, 0.05))).length / 0.024) ** 2))
            with bent(dents):
                M.lathe([(0, 0), (0.080, 0), (0.087, 0.006), (0.085, 0.022), (0.074, 0.060), (0.060, 0.105), (0.053, 0.130), (0.056, 0.136), (0.056, 0.141), (0.047, 0.147), (0.020, 0.158), (0.008, 0.162)], (0, 0, 0), "brass", seg=24, tint=cop)
            M.lathe([(0.006, 0), (0.008, 0.008), (0.014, 0.014), (0.012, 0.022), (0, 0.025)], (0, 0.160, 0), "walnut", seg=10)
            limb([(0.066, 0.042, 0), (0.090, 0.075, 0), (0.106, 0.118, 0), (0.122, 0.140, 0)], [0.022, 0.017, 0.0115, 0.009], "brass", seg=9, n=3, tint=cop)
            M.tube([(-0.052, 0.128, 0), (-0.048, 0.190, 0), (0, 0.232, 0), (0.048, 0.190, 0), (0.052, 0.128, 0)], 0.0042, "brass", seg=6, tint=cop, smooth_path=4)
            limb([(-0.028, 0.224, 0), (0, 0.233, 0), (0.028, 0.224, 0)], [0.007, 0.010, 0.007], "walnut", seg=8, n=3)
            M.anchor("steam", (0.128, 0.150, 0))
        # and the glue, which must be kept warm too
        with M.at((-0.15, 0.741, 0.02)):
            M.lathe([(0, 0), (0.046, 0), (0.048, 0.004), (0.048, 0.062), (0.051, 0.066), (0.047, 0.066), (0.045, 0.050), (0, 0.050)], (0, 0, 0), "tin", seg=16, tint="#8c8f94")
            brush_tool((0.006, 0.045, 0), (18, 0, 24), 0.20, "#c9a26a")
        M.anchor("fire", (0, 0.45, d / 2))


def brush_tool(at, rot, L, col="#b5562f", w=0.012, hair="#e9d2a6", dip=None, seg=7):
    """A paint brush standing on its bristles; `dip` colours the tip."""
    with M.at(at, rot):
        b = w * 1.9
        M.lathe([(w * 0.35, 0), (w * 0.95, b * 0.45), (w * 0.85, b)], (0, 0, 0), "raw_timber", seg=seg, tint=[dip or hair, dip or hair, hair])
        M.lathe([(w * 0.9, 0), (w * 0.92, w * 1.6), (w * 0.62, w * 2.2)], (0, b, 0), "tin", seg=seg)
        y = b + w * 2.0
        M.lathe([(w * 0.55, 0), (w * 0.72, L * 0.12), (w * 0.42, L * 0.45), (w * 0.52, L * 0.8), (0, L)], (0, y, 0), "white_gloss", seg=seg, tint=col)


def birch_log(r, L, at, rot, split=0):
    """A stick of birch for the fire, round or split in half or quarters."""
    with M.at(at, rot):
        if not split:
            M.lathe([(r * 0.97, -L / 2), (r, -L / 2 + 0.01), (r * 0.98, L / 2 - 0.01), (r * 0.95, L / 2)], (0, 0, 0), "workshop_birch", seg=12)
            for sg in (-1, 1):
                M.lathe([(r * 0.95, 0), (r * 0.6, 0.001), (r * 0.2, 0.0015), (0, 0.0015)], (0, sg * L / 2, 0), "raw_timber", seg=12, rot=(0 if sg > 0 else 180, 0, 0), tint=["#c79a68", "#f3dcb4", "#e4c08c", "#c8955c"])
            return
        a1 = math.radians(split)
        m = 7
        arc = [(r * math.sin(a1 * i / (m - 1)), r * math.cos(a1 * i / (m - 1))) for i in range(m)]
        v = [(x, y, z) for y in (-L / 2, L / 2) for x, z in arc + [(0, 0)]]
        k = m + 1
        tu = TILE["workshop_birch"][0]
        M.mesh(v, [(i, i + 1, k + i + 1, k + i) for i in range(m - 1)], "workshop_birch", smooth=True,
               uvs=[[(i / 6 * r * a1 / tu + r, 0), ((i + 1) / 6 * r * a1 / tu + r, 0), ((i + 1) / 6 * r * a1 / tu + r, L / tu), (i / 6 * r * a1 / tu + r, L / tu)] for i in range(m - 1)])
        M.mesh(v, [(m - 1, m, k + m, k + m - 1), (m, 0, k, k + m)], "raw_timber", tint="#f0d3a0")
        M.mesh(v, [tuple(reversed(range(k))), tuple(k + i for i in range(k))], "raw_timber", tint="#dcb47e", grain="x")


def firewood():
    with M.at((-2.24, 0, -1.26), (0, 14, 0)):
        # a splint basket: rows go in and out between the stakes
        n, rows = 32, 8
        g = lambda i, j: (0.165 + 0.045 * (j / rows) ** 0.8 + 0.006 * math.sin(math.pi * i + math.pi * j)) if 0 < j < rows else 0.165 + 0.045 * j / rows
        v = [(g(i, j) * math.sin(2 * math.pi * i / n) * 1.12, 0.01 + 0.24 * j / rows, g(i, j) * math.cos(2 * math.pi * i / n)) for j in range(rows + 1) for i in range(n)]
        f, t = [], []
        for j in range(rows):
            for i in range(n):
                f.append((j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i))
        for j in range(rows + 1):
            for i in range(n):
                t.append(mixc("#d8a869", "#9c6c3a", 0.5 + 0.5 * math.cos(math.pi * (i + j)) * 0.8 + rnd(-0.15, 0.15)))
        M.mesh(v, f, "raw_timber", tint=t, smooth=True)
        with bent(lambda v: Vector((v.x * 1.12, v.y, v.z))):  # the inside of it
            M.lathe([(0.202, 0.250), (0.154, 0.020)], (0, 0, 0), "raw_timber", seg=16, tint=["#a87a46", "#5a3d22"])
        rim = [(0.212 * math.sin(2 * math.pi * i / 24) * 1.12, 0.252, 0.212 * math.cos(2 * math.pi * i / 24)) for i in range(25)]
        M.tube(rim, 0.011, "raw_timber", seg=6, tint="#b98850", caps=False)
        ribbon([(-0.235, 0.20, 0), (-0.245, 0.30, 0), (-0.18, 0.46, 0), (0, 0.525, 0), (0.18, 0.46, 0), (0.245, 0.30, 0), (0.235, 0.20, 0)], 0.03, 0.007, "raw_timber", across=(0, 0, 1), n=4, tint="#b98850")
        for x, z, r, L, sp, tx, tz in ((-0.10, 0.06, 0.044, 0.40, 0, 6, 9), (0.02, 0.09, 0.075, 0.36, 90, -5, 2), (0.11, 0.05, 0.040, 0.42, 0, 4, -10), (-0.05, -0.07, 0.080, 0.41, 80, -9, 8), (0.07, -0.08, 0.046, 0.37, 0, -10, -8), (-0.15, -0.02, 0.07, 0.37, 95, 2, 14), (0.15, -0.03, 0.07, 0.35, 100, -4, -13)):
            birch_log(r, L, (x, L / 2 + 0.06, z), (tx, rnd(0, 360), tz), sp)
    # one that got away, and the bark that always comes with it
    birch_log(0.045, 0.36, (-1.98, 0.045, -0.66), (0, 24, 90))
    birch_log(0.075, 0.33, (-2.16, 0.02, -0.72), (0, -50, 90), 85)
    for _ in range(12):
        x, z = rnd(-2.45, -1.75), rnd(-0.85, -0.45)
        M.box((rnd(0.012, 0.03), 0.003, rnd(0.008, 0.016)), (x, 0.004, z), "workshop_birch" if R.random() < 0.6 else "raw_timber", rot=(rnd(-8, 8), rnd(0, 180), 0), bevel=0, skip="b")
    # poker and shovel, leaning where the soot is
    M.tube([(-1.985, 0.052, -1.60), (-1.955, 0.40, -1.68), (-1.93, 0.70, -1.735)], 0.0065, "iron", seg=6)
    M.tube([(-1.985, 0.052, -1.60), (-1.99, 0.056, -1.565), (-1.985, 0.082, -1.555)], [0.0065, 0.006, 0.002], "iron", seg=6)
    M.ball(0.017, (-1.929, 0.712, -1.738), "brass", seg=10, rings=6)
    M.tube([(-2.06, 0.10, -1.60), (-2.02, 0.66, -1.735)], 0.006, "iron", seg=6)
    M.tube([(-2.02, 0.66, -1.735), (-2.028, 0.70, -1.745), (-2.008, 0.70, -1.745), (-2.016, 0.655, -1.735)], 0.0045, "iron", seg=5)
    with M.at((-2.062, 0.07, -1.592), (-70, 8, 0)):
        M.sheet(lambda s, t: ((s - 0.5) * 0.09, 0.012 * (2 * s - 1) ** 2, (t - 0.5) * 0.12), 6, 3, "iron", two_sided=True, thick=0.003)


def mitten(at, rot, col, cuff, side=1):
    p = curve([(-0.030, 0), (0.030, 0), (0.036, 0.045), (0.056, 0.036), (0.066, 0.052), (0.058, 0.074), (0.036, 0.086), (0.033, 0.112), (0.014, 0.136), (-0.014, 0.136), (-0.034, 0.110), (-0.036, 0.05)], 2, closed=True)
    with M.at(at, rot, (side, 1, 1)):
        cut(p, 0.026, (0, 0, 0), "workshop_knit", bevel=0.010, tint=col)
        cut(rrect(0.066, 0.036, 0.008, 2), 0.030, (0, -0.012, 0), "workshop_knit", bevel=0.008, tint=cuff)


def drying_line():
    """Whoever came in from the snow has hung his mittens over the stove."""
    y, z = 1.40, -1.715
    P = [(-1.935 + 0.87 * i / 12, y - 0.055 * math.sin(math.pi * i / 12), z) for i in range(13)]
    M.tube(P, 0.0028, "cloth", seg=5, tint="#d9cbb0")
    for x in (-1.935, -1.065):
        M.cyl(0.005, 0.05, (x, y, z - 0.012), "iron", rot=(90, 0, 0), seg=6)
    line = lambda x: y - 0.055 * math.sin(math.pi * (x + 1.935) / 0.87)
    for x, side, a in ((-1.845, 1, 6), (-1.735, -1, -5)):
        mitten((x, line(x) - 0.028, z + 0.004), (180, 0, a), "#c03a28", "#f1e6d2", side)
    for x, a, dz in ((-1.275, 74, 0.0), (-1.165, 66, 0.016)):
        with M.at((x, line(x) - 0.004, z + 0.006 + dz), (0, a, rnd(-3, 3))):
            with crisp(lambda p, i: "#c03a28" if i // 8 in (0, 9, 10, 11) or i // 8 > 17 else "#f3e8d4" if (i // 8) % 2 else "#3d6b7d"):
                limb([(0, 0.006, 0), (0, -0.060, 0), (0, -0.125, 0), (0, -0.165, 0.004), (0, -0.190, 0.022), (0, -0.200, 0.055), (0, -0.203, 0.092), (0, -0.198, 0.112)], [0.031, 0.031, 0.032, 0.036, 0.034, 0.029, 0.027, 0.010], "workshop_knit", seg=8, flat=0.40, n=3, up=(0, 0, 1))
    for x in (-1.87, -1.82, -1.76, -1.71, -1.290, -1.260, -1.180, -1.150):
        M.box((0.008, 0.042, 0.012), (x, line(x) - 0.004, z + 0.012), "raw_timber", rot=(0, 0, rnd(-7, 7)), bevel=0.002, tint="#e6c590")


def for_fun():
    with M.at((-1.5, 1.955, -1.741), (0, 0, -1.6)):
        M.picture((0.50, 0.30), (0, 0, 0.016), "workshop_sign", frame="walnut", border=0.030, depth=0.028)
        M.tube([(-0.17, 0.178, 0.004), (0.004, 0.262, 0.012), (0.17, 0.178, 0.004)], 0.0024, "cloth", seg=4, tint="#cbb68c")
    M.cyl(0.0055, 0.03, (-1.502, 2.216, -1.735), "brass", rot=(90, 0, 0), seg=8)
    M.anchor("sign", (-1.5, 1.955, -1.71))


# ================================================================== the bench

BENCH = 0.88
SKIN = "#ffffff"


def face(r, at, rot=(0, 0, 0), seg=36, rings=24, eyes=1.0, grain=1):
    """A turned wooden head: two dots for eyes, and a blush rubbed into the
    grain. Used for the maker and for everyone who is waiting in the drawer."""
    cheeks = [Vector((sx * 0.50, -0.16, 0.85)).normalized() for sx in (-1, 1)]

    def paint(q):
        k = max(max(0.0, 1 - q.angle(c) / 0.38) for c in cheeks)
        return mixc(SKIN, "#f0705f", 0.72 * k * k * (3 - 2 * k))

    with M.at(at, rot):
        tinted_ball(r, (0, 0, 0), "skin", paint, seg=seg, rings=rings, grain=grain)
        for sx in (-1, 1):
            q = Vector((sx * 0.30, 0.10, 0.95)).normalized()
            hi = seg > 20
            M.ball(r * 0.092 * eyes, q * r * 0.975, "black_gloss", seg=12 if hi else 6, rings=7 if hi else 4, squash=1.12)


def crate(w, h, d, at, rot=(0, 0, 0), tint="#e3c190", name=None, slats=3, size=0.62):
    """A slatted box, open at the top, with its contents written on the end."""
    with M.at(at, rot):
        k = dict(vary=0.09, tint=tint)
        t, g = 0.010, h / slats
        for i in range(slats):
            y = g * (i + 0.5)
            slab(w, g - 0.007, t, (0, y, d / 2 - t), "pine", bevel=0.003, grain="x", **k)
            slab(w - 0.004, g - 0.007, 0.0004, (0, y, d / 2 - t), "pine", rot=(0, 180, 0), bevel=0, grain="x", **k)
            M.box((w, g - 0.007, t), (0, y, -d / 2 + t / 2), "pine", bevel=0, **k)
            for sx in (-1, 1):
                M.box((t, g - 0.007, d - 2 * t), (sx * (w / 2 - t / 2), y, 0), "pine", skip="fk", bevel=0, **k)
        for sx in (-1, 1):
            for sz in (-1, 1):
                M.box((0.02, h - 0.004, 0.02), (sx * (w / 2 - 0.02), h / 2, sz * (d / 2 - 0.02)), "pine", bevel=0, tint=tint, skip="b")
        M.box((w - 0.02, 0.008, d - 0.02), (0, 0.006, 0), "pine", bevel=0, tint=0.6, skip="bfklr")
        if name:
            lw = w * size
            label(name, lw, lw * PAPER[name][3] / PAPER[name][2], (rnd(-0.01, 0.01), h * 0.52, d / 2 + 0.0022), (0, 0, rnd(-3, 3)))


def tin(r, h, at, name=None, col="#2fa3a8", lid=True, turn=0.0, drip=True, handle=True, full=None):
    """A paint tin. Its label goes half way round; paint has run over the rim."""
    big = r > 0.062
    n = 16 if big else 12
    with M.at(at, (0, turn, 0)):
        M.lathe([(r, 0), (r * 0.975, 0.008), (r * 0.975, h - 0.010), (r * 1.01, h - 0.006), (r * 1.01, h), (r * 0.92, h + 0.001)] + ([] if lid else [(r * 0.90, h * 0.82)]), (0, 0, 0), "tin", seg=n)
        if lid:
            M.lathe([(r * 0.94, 0), (r * 0.91, 0.003)] + ([(r * 0.80, 0.003), (r * 0.78, 0.0003)] if big else []) + [(0, 0.0012)], (0, h, 0), "tin", seg=n, tint=mixc(col, "#ffffff", 0.1))
        else:
            dot(r * 0.91, (0, h * 0.84, 0), "white_gloss", tint=full or col, seg=n)
        if name:
            u0, v0, u1, v1 = atlas(name)
            m, a = 9 if big else 6, math.radians(150)
            rr = r * (0.985 if big else 1.0)
            v = [(rr * math.sin(a * (i / m - 0.5)), y, rr * math.cos(a * (i / m - 0.5))) for y in (h * 0.13, h * 0.86) for i in range(m + 1)]
            M.mesh(v, [(i, i + 1, m + 2 + i, m + 1 + i) for i in range(m)], "workshop_papers", smooth=True,
                   uvs=[[(u0 + (u1 - u0) * i / m, v0), (u0 + (u1 - u0) * (i + 1) / m, v0), (u0 + (u1 - u0) * (i + 1) / m, v1), (u0 + (u1 - u0) * i / m, v1)] for i in range(m)])
        if drip:
            for a, L in ((rnd(-0.9, -0.3), rnd(0.25, 0.7)), (rnd(0.0, 0.8), rnd(0.15, 0.45)), (rnd(0.9, 1.5), rnd(0.1, 0.3))):
                w = rnd(0.0045, 0.0075)
                rows = ((h + 0.0022, 0.8, 0.90), (h - 0.003, 1.0, 1.045), (h - h * L * 0.6, 0.55, 1.035), (h - h * L * 0.92, 0.85, 1.055), (h - h * L - 0.004, 0.25, 1.02))
                v = [((r * k + 0.0008 - (0.0016 if e else 0)) * math.sin(a + e * w * q / r), y, (r * k + 0.0008 - (0.0016 if e else 0)) * math.cos(a + e * w * q / r)) for y, q, k in rows for e in (-1, 0, 1)]
                M.mesh(v, [(i * 3 + j + 3, i * 3 + j + 4, i * 3 + j + 1, i * 3 + j) for i in range(4) for j in range(2)], "white_gloss", tint=col, smooth=True)
        if handle:
            up = R.random() < 0.3
            b = [(r * 1.03 * math.cos(math.pi * k / 6), h * 0.86 + (0.9 if up else -0.35) * r * math.sin(math.pi * k / 6), r * (0.1 if up else 1.06) * math.sin(math.pi * k / 6)) for k in range(7)]
            M.tube(b, 0.0016, "tin", seg=3, caps=False)


def jar(r, h, at, lid=None):
    with M.at(at):
        M.lathe([(0, 0.004), (r, 0.008), (r, h * 0.80), (r * 0.80, h * 0.90), (r * 0.82, h)], (0, 0, 0), "glass", seg=13)
        M.lathe([(r * 0.86, 0), (r * 0.86, 0.004)], (0, h - 0.004, 0), "tin", seg=13)
        if lid:
            M.lathe([(r * 0.88, 0), (r * 0.86, 0.014), (0, 0.016)], (0, h, 0), "white_gloss", seg=13, tint=lid)


def scar(x, z, L, a, w=0.0022, tint="#5a3d26"):
    with M.at((x, BENCH + 0.0034, z), (0, a, 0)):
        M.mesh([(-L / 2, 0, 0), (0, 0, w), (L / 2, 0, 0), (0, 0, -w)], [(0, 1, 2, 3)], "pine_dark", tint=tint)


def bench():
    x0, x1 = -0.95, 1.68
    cx, L = (x0 + x1) / 2, x1 - x0
    top = "#e2bd8e"
    for z, w, dy, t in ((-2.088, 0.184, -0.002, 0.07), (-1.893, 0.200, 0.0, 0.07), (-1.655, 0.268, 0.002, 0.086)):
        M.box((L + rnd(-0.03, 0.03), t, w - 0.004), (cx, BENCH + dy - t / 2, z), "pine", tint=top, bevel=0.009, seg=2, vary=0.06, skip="k")
    # its history: saw cuts, burns, and every colour that was ever used here
    for _ in range(34):
        scar(rnd(-0.6, 1.55), rnd(-1.98, -1.55), rnd(0.03, 0.16), rnd(-70, 70) + 90 * R.randint(0, 1), rnd(0.0012, 0.0026))
    for x, z in ((0.10, -1.62), (0.86, -1.60), (1.42, -1.75)):
        blob((x, BENCH + 0.0026, z), 0.022, "pine_dark", tint="#4a3220", lift=0.0008)
    for col in ("#a8361f", "#a8361f", "#e0a63e", "#e0a63e", "#e0a63e", "#2fa3a8", "#2fa3a8", "#f5efe0", "#f5efe0", "#7e9480", "#2a4674", "#2fa3a8", "#d98a86"):
        blob((rnd(0.15, 1.45), BENCH + 0.0028, rnd(-1.76, -1.54)), rnd(0.006, 0.026), "white_gloss", tint=col, lift=0.0016, n=11, arms=rnd(0, 0.8))
    # runs down the front edge
    for x, col, d in ((0.72, "#e0a63e", 0.05), (0.755, "#e0a63e", 0.026), (0.98, "#2fa3a8", 0.07), (1.12, "#f5efe0", 0.035), (0.20, "#a8361f", 0.045)):
        limb([(x, BENCH + 0.003, -1.527), (x, BENCH - 0.012, -1.519), (x + 0.002, BENCH - d * 0.7, -1.519), (x + 0.001, BENCH - d, -1.519)], [0.007, 0.007, 0.004, 0.006], "white_gloss", seg=6, n=3, tint=col)

    # frame
    wood = "#b98e60"
    for x in (-0.86, 1.59):
        for z in (-2.08, -1.62):
            M.box((0.115, 0.80, 0.115), (x, 0.40, z), "pine", tint=wood, bevel=0.010, vary=0.07, skip="bt")
        M.box((0.07, 0.09, 0.36), (x, 0.17, -1.85), "pine", tint=wood, bevel=0.005, skip="fk")
    M.box((L - 0.16, 0.10, 0.045), (cx, 0.17, -1.62), "pine", tint=wood, bevel=0.006, vary=0.05, skip="lr")
    # apron, with one drawer shut and one that never shuts
    for a, b in ((-0.80, -0.30), (0.12, 0.86), (1.24, 1.53)):
        M.box((b - a, 0.145, 0.03), ((a + b) / 2, 0.725, -1.592), "pine", tint=wood, bevel=0.004, vary=0.06, skip="t")
    for a, b in ((-0.30, 0.12), (0.86, 1.24)):
        M.box((b - a, 0.018, 0.03), ((a + b) / 2, 0.661, -1.592), "pine", tint=wood, bevel=0.003, skip="lr")
    M.box((0.372, 0.116, 0.02), (1.05, 0.732, -1.577), "pine", tint="#d8b080", bevel=0.005)
    knob = [(0.008, 0), (0.007, 0.010), (0.015, 0.018), (0.014, 0.026), (0, 0.030)]
    M.lathe(knob, (1.05, 0.732, -1.567), "white_gloss", rot=(90, 0, 0), seg=12, tint="#f3ead6")
    label("wheels", 0.085, 0.042, (0.945, 0.735, -1.5655), (0, 0, 1.5))
    out = 0.20  # how far the other one has been left out
    with M.at((-0.09, 0.67, -1.577 + out), (1.2, 1.5, 0)):
        M.box((0.405, 0.116, 0.020), (0, 0.060, 0), "pine", tint="#d8b080", bevel=0.005)
        for sx in (-1, 1):
            M.box((0.012, 0.092, 0.30), (sx * 0.186, 0.052, -0.155), "pine", tint="#c9a173", bevel=0.002, skip="k")
        M.box((0.37, 0.008, 0.30), (0, 0.010, -0.155), "pine", tint="#a98458", bevel=0, skip="b")
        M.lathe(knob, (0, 0.060, 0.010), "white_gloss", rot=(90, 0, 0), seg=12, tint="#f3ead6")
        label("eyes", 0.075, 0.033, (-0.12, 0.062, 0.0125), (0, 0, -2))
        # the others, waiting for bodies
        for x, y, z, r, yaw, roll in ((-0.128, 0.094, -0.050, 0.040, 8, 5), (-0.040, 0.102, -0.058, 0.041, -16, -8), (0.052, 0.092, -0.048, 0.039, 20, 12), (0.136, 0.100, -0.060, 0.040, -8, -5), (-0.085, 0.104, -0.140, 0.039, 4, 18), (0.010, 0.114, -0.146, 0.040, -24, -10), (0.100, 0.106, -0.142, 0.039, 14, 6)):
            face(r, (x, y, z), (-6, yaw, roll), seg=13, rings=9, eyes=1.25)

    # the vise: a jaw of beech, a wooden screw as thick as a wrist
    with M.at((1.33, 0.80, -1.50)):
        M.box((0.36, 0.20, 0.055), (0, -0.02, 0.055), "pine", tint="#d9a86c", bevel=0.010, seg=2)
        M.box((0.36, 0.17, 0.030), (0, -0.02, -0.032), "pine", tint="#c5945c", bevel=0.005)
        M.lathe([(0.027, 0), (0.027, 0.02), (0.030, 0.026), (0.050, 0.032), (0.052, 0.040), (0.052, 0.070), (0.046, 0.080), (0.020, 0.084), (0, 0.085)], (0, -0.045, 0.082), "pine", rot=(90, 0, 0), seg=18, tint="#c89058")
        with M.at((0, -0.045, 0.138), (0, 0, 24)):
            M.cyl(0.0105, 0.30, (0, 0.01, 0), "walnut", seg=9)
            for y in (-0.145, 0.165):
                M.ball(0.018, (0, y, 0), "walnut", seg=10, rings=7)
        for sx in (-1, 1):
            M.cyl(0.011, 0.09, (sx * 0.13, -0.05, 0.02), "walnut", rot=(90, 0, 0), seg=8, caps=False)
        # held in it: a new roof ridge, half carved
        cut(curve([(-0.10, -0.03), (0.10, -0.03), (0.105, 0.06), (0.05, 0.085), (0.02, 0.135), (-0.02, 0.135), (-0.05, 0.085), (-0.105, 0.06)], 2, closed=True), 0.022, (-0.02, 0.05, 0.005), "raw_timber", bevel=0.004)
    M.anchor("vise", (1.33, 0.76, -1.36))
    # a bench stop, dog holes
    for x in (-0.55, -0.35, -0.15, 0.05, 0.25, 0.45):
        dot(0.0105, (x, BENCH + 0.0032, -1.585), "black_gloss", seg=10, tint=0.6)


def plane(at, rot, L=0.27, tint="#d3a066"):
    """A wooden plane with a shaving still in its throat."""
    with M.at(at, rot):
        side = [(-L / 2, 0), (L / 2, 0), (L / 2, 0.055), (L * 0.40, 0.062), (L * 0.13, 0.062), (L * 0.045, 0.030), (-L * 0.02, 0.030), (-L * 0.07, 0.062), (-L * 0.42, 0.062), (-L / 2, 0.05)]
        cut(side, 0.062, (0, 0, 0), "pine", bevel=0.004, tint=tint, grain="x")
        cut(curve([(-0.020, 0), (0.016, 0), (0.012, 0.030), (0.020, 0.055), (0.004, 0.072), (-0.020, 0.062), (-0.012, 0.030)], 2, closed=True), 0.022, (-L * 0.30, 0.058, 0), "walnut", bevel=0.005)
        M.ball(0.018, (L * 0.36, 0.076, 0), "walnut", seg=10, rings=7)
        M.box((0.004, 0.105, 0.046), (-L * 0.075, 0.068, 0), "tin", rot=(0, 0, 38), bevel=0.001)
        M.box((0.012, 0.075, 0.050), (-L * 0.048, 0.062, 0), "walnut", rot=(0, 0, 38), bevel=0.003)
        shaving((L * 0.05, 0.078, 0.0), 0.022, 0.040, 1.4, rot=(90, 0, 200), seg=12)


def clamp(at, rot, L=0.30):
    """A joiner's F-clamp: iron bar, two jaws, a wooden grip. Bar along y."""
    with M.at(at, rot):
        M.box((0.016, L, 0.007), (0, L / 2, 0), "iron", bevel=0.001)
        M.box((0.085, 0.020, 0.013), (0.036, L - 0.012, 0), "iron", bevel=0.003)
        M.box((0.090, 0.024, 0.016), (0.036, L * 0.38, 0), "iron", bevel=0.003)
        M.cyl(0.0055, L * 0.42, (0.070, L * 0.38, 0), "tin", seg=7)
        M.cyl(0.011, 0.006, (0.070, L * 0.59, 0), "iron", seg=10)
        M.lathe([(0.009, 0), (0.014, 0.006), (0.0125, 0.045), (0.015, 0.085), (0.009, 0.092)], (0.070, L * 0.17 - 0.092, 0), "pine", seg=10, tint="#c8803c")


def pencil(at, rot, L=0.13, col="#e5ae2c"):
    """Lies along x."""
    with M.at(at, rot):
        M.lathe([(0.0008, 0), (0.0016, 0.006), (0.0038, 0.016), (0.0040, 0.017), (0.0040, L), (0.0040, L + 0.001), (0.0036, L + 0.012), (0, L + 0.013)], (-L / 2, 0.0038, 0), "white_gloss", rot=(0, 0, -90), seg=6,
                tint=["#2a2624", "#2a2624", "#e9c795", col, col, "#d98a86", "#d98a86", "#d98a86"])


def on_the_bench():
    y = BENCH + 0.002
    # the radio
    with M.at((-0.265, y, -2.00), (0, -7, 0)):
        w, h, d = 0.36, 0.235, 0.15
        cut([(-w / 2, 0), (w / 2, 0)] + [(w / 2 - 0.05 + 0.05 * math.cos(a), h - 0.05 + 0.05 * math.sin(a)) for a in np.linspace(0, math.pi / 2, 5)] + [(-w / 2 + 0.05 - 0.05 * math.sin(a), h - 0.05 + 0.05 * math.cos(a)) for a in np.linspace(0, math.pi / 2, 5)],
            d, (0, 0.012, 0), "walnut", bevel=0.006, grain="x")
        z = d / 2 + 0.0005
        cut(rrect(0.176, 0.150, 0.02, 3), 0.006, (-0.070, 0.135, z), "cloth", bevel=0.002, tint="#c9ad78", back=False)
        plate(rrect(0.188, 0.162, 0.024, 3), rrect(0.172, 0.146, 0.018, 3), 0.007, (-0.070, 0.135, z), "brass")
        for x in (-0.115, -0.070, -0.025):
            M.box((0.004, 0.15, 0.004), (x, 0.135, z + 0.005), "walnut", bevel=0.001)
        with M.part("radio_dial", origin=(0.097, 0.158, z)):
            M.quad((0.118, 0.066), (0.097, 0.158, z + 0.002), "dial")
        plate(rrect(0.130, 0.078, 0.008, 2), rrect(0.116, 0.064, 0.005, 2), 0.007, (0.097, 0.158, z), "brass")
        for k in range(13):
            L = 0.020 if k % 3 == 0 else 0.011
            M.quad((0.0016, L), (0.047 + k * 0.0083, 0.176 - L / 2, z + 0.0035), "black_gloss")
        M.quad((0.100, 0.0014), (0.097, 0.150, z + 0.0035), "black_gloss")
        M.quad((0.0022, 0.054), (0.113, 0.158, z + 0.0045), "white_gloss", tint="#c9301c")
        for x, r in ((0.062, 0.018), (0.132, 0.018)):
            M.lathe([(r, 0), (r, 0.010), (r * 0.85, 0.016), (0, 0.017)], (x, 0.072, z), "walnut", rot=(90, 0, 0), seg=14, tint=0.75)
            M.quad((0.002, 0.012), (x + 0.003, 0.080, z + 0.0178), "white_gloss", rot=(0, 0, -20))
        for sx in (-1, 1):
            M.cyl(0.012, 0.012, (sx * 0.14, 0.006, 0.05), "black_gloss", seg=8)
        M.tube([(0.150, h, -0.05), (0.18, 0.40, -0.06), (0.20, 0.62, -0.08)], 0.0022, "brass", seg=5)
        M.anchor("radio", (0.0, 0.16, d / 2))
        # somebody small listens on top of it
        with M.at((-0.085, h + 0.012, 0.0), (0, 14, 0)):
            M.lathe([(0, 0), (0.020, 0), (0.021, 0.004), (0.018, 0.030), (0.012, 0.045), (0, 0.047)], (0, 0, 0), "white_gloss", seg=12, tint=["#3d6b7d"] * 4 + ["#f3e8d4"] * 2)
            face(0.017, (0, 0.060, 0), (0, 0, -8), seg=12, rings=8, eyes=1.2)
    # coffee, and a bun with one bite gone
    with M.at((-0.405, y, -1.665), (0, 35, 0)):
        M.lathe([(0, 0), (0.036, 0), (0.040, 0.004), (0.041, 0.078), (0.043, 0.081), (0.040, 0.081), (0.038, 0.064), (0, 0.064)], (0, 0, 0), "white_gloss", seg=18, tint=["#f6f0e2"] * 4 + ["#2c5c9e"] * 2 + ["#f6f0e2", "#3a2212"])
        dot(0.0375, (0, 0.0645, 0), "black_gloss", tint="#5a3520", seg=16)
        M.tube([(0.040, 0.066, 0), (0.062, 0.062, 0), (0.068, 0.040, 0), (0.055, 0.020, 0), (0.040, 0.018, 0)], 0.0048, "white_gloss", seg=7, tint="#f6f0e2", smooth_path=3)
    with M.at((-0.620, y, -1.700), (0, 0, 0)):
        M.lathe([(0, 0.002), (0.045, 0.002), (0.066, 0.010), (0.068, 0.012), (0.045, 0.006), (0, 0.005)], (0, 0, 0), "white_gloss", seg=20, tint=["#f6f0e2"] * 2 + ["#c0553f"] * 2 + ["#f6f0e2"] * 2)
        spiral = [(0.034 * (1 - k / 34) * math.cos(k * 0.52), 0.020 + 0.013 * (k / 34), 0.034 * (1 - k / 34) * math.sin(k * 0.52)) for k in range(33)]
        limb(spiral, [0.013] * 32 + [0.008], "skin", seg=7, n=1, tint=lambda t, p: mixc("#c8813f", "#8a4a20", (p.y - 0.018) * 40 % 1))
        for _ in range(16):
            a, r = rnd(0, 6.28), rnd(0, 0.036)
            M.box((0.0032, 0.0028, 0.0032), (r * math.cos(a), 0.037 + 0.010 * (1 - r / 0.036), r * math.sin(a)), "white_gloss", bevel=0, rot=(rnd(0, 90), rnd(0, 90), 0))
    # what he was doing before this: planing, and gluing two boards together
    plane((-0.02, y, -1.80), (0, 24, 0))
    for _ in range(20):
        x, z, r = rnd(-0.26, 0.34), rnd(-1.93, -1.57), rnd(0.009, 0.017)
        shaving((x, y + r * 0.9, z), r, rnd(0.007, 0.013), rnd(1.0, 2.4), seg=11)
    for x, z, a in ((0.21, -1.99, 4), (0.21, -1.965, 4)):
        M.box((0.42, 0.024, 0.06), (x, y + 0.012 + (0.024 if z > -1.98 else 0), z), "raw_timber", rot=(0, a, 0), bevel=0.002, vary=0.05)
    clamp((0.34, y + 0.074, -2.00), (90, 0, 90), 0.24)
    clamp((0.10, y + 0.074, -2.02), (90, 0, 90), 0.24)
    pencil((0.19, y, -1.60), (0, 28, 0))
    M.box((0.30, 0.003, 0.026), (0.02, y + 0.0015, -1.572), "pine", tint="#f5dca8", rot=(0, -7, 0), bevel=0.0008)
    # paint for today: red is done, ochre is on, wave is next
    for x, z, nm, col, lid in ((0.735, -1.965, "t0", "#a8361f", True), (0.655, -1.650, "t1", "#dca03a", False), (1.30, -1.70, "t2", "#2fa3a8", False), (1.405, -1.79, "t4", "#efe8d8", True)):
        tin(0.036, 0.070, (x, y, z), nm, col, lid=lid, turn=rnd(-25, 25), handle=False)
    with M.at((0.785, y, -1.585), (0, 62, 0)):  # a lid put down wet side up
        M.lathe([(0.034, 0.006), (0.030, 0.001), (0, 0.001)], (0, 0, 0), "tin", seg=16)
        dot(0.027, (0, 0.0035, 0), "white_gloss", tint="#dca03a", seg=12)
    jar(0.034, 0.095, (1.50, y, -1.66))
    for a, b, c, L in ((8, 6, "#b5562f", 0.15), (-9, 5, "#3d6b7d", 0.17), (3, -10, "#e0b04a", 0.14), (-4, -7, "#5f7f57", 0.16)):
        brush_tool((1.50 + b * 0.0012, y + 0.010, -1.66 - a * 0.0012), (-a, 0, -b), L, c, w=0.007)
    # little windows still to be fitted, laid out in a row to dry
    for i in range(4):
        with M.at((1.24 + i * 0.052, y + 0.003, -1.585 + rnd(-0.006, 0.006)), (-90, rnd(-12, 12), 0)):
            plate([(-0.017, -0.021), (0.017, -0.021), (0.017, 0.021), (-0.017, 0.021)], [(-0.012, -0.016), (0.012, -0.016), (0.012, 0.016), (-0.012, 0.016)], 0.005, (0, 0, 0), "white_gloss")
            M.box((0.003, 0.034, 0.003), (0, 0, 0.002), "white_gloss", bevel=0)
            M.box((0.026, 0.003, 0.003), (0, 0.004, 0.002), "white_gloss", bevel=0)


def under_the_bench():
    # a shelf for things that will certainly be needed again
    M.boards("xz", -0.80, 0.80, -2.12, -1.66, 0.205, "pine", width=0.115, run="u", thick=0.018, tint="#b08a5e", vary=0.12)
    crate(0.40, 0.21, 0.30, (-0.52, 0.206, -1.86), (0, 4, 0), name="misc", size=0.42)
    for _ in range(9):
        L = rnd(0.12, 0.30)
        M.box((rnd(0.02, 0.05), L, rnd(0.015, 0.03)), (-0.52 + rnd(-0.13, 0.13), 0.22 + L * 0.42 + 0.02, -1.86 + rnd(-0.09, 0.09)), R.choice(("pine", "raw_timber", "walnut")), rot=(rnd(-16, 16), rnd(0, 90), rnd(-20, 20)), bevel=0.002, vary=0.1)
    crate(0.34, 0.17, 0.28, (-0.09, 0.206, -1.90), (0, -7, 0), tint="#cfa877", name="more", size=0.5)
    for k in range(6):  # wheels, all sizes, no wagon yet
        r = rnd(0.032, 0.055)
        M.lathe([(0, -0.009), (r * 0.8, -0.009), (r, -0.007), (r, 0.007), (r * 0.8, 0.009), (r * 0.25, 0.009), (r * 0.22, 0.014), (0, 0.014)], (-0.21 + k * 0.048, 0.33 + rnd(0, 0.03), -1.88 + rnd(-0.05, 0.05)), "white_gloss", rot=(rnd(60, 110), rnd(-30, 30), rnd(-20, 20)), seg=16,
                tint=[R.choice(("#a8361f", "#e0a63e", "#3d6b7d", "#7e9480"))] * 5 + ["#e9c795"] * 3)
    tin(0.085, 0.17, (0.26, 0.206, -1.80), "t3", "#7d9380", turn=-8)
    tin(0.075, 0.14, (0.44, 0.206, -1.90), "t5", "#2a4674", turn=14)
    tin(0.070, 0.12, (0.43, 0.349, -1.90), "t6", "#b9793c", turn=-20, handle=False)
    tin(0.060, 0.11, (0.60, 0.206, -1.78), "t7", "#d98a86", turn=4)
    # the pencil he has been looking for since Tuesday
    pencil((0.30, 0.004, -1.72), (0, -18, 0), col="#c0392b")
    # shavings swept half way, then something more fun came up
    for _ in range(42):
        a, d = rnd(0, 6.28), abs(R.gauss(0, 0.17))
        x, z, r = 0.98 + d * math.cos(a) * 1.3, -1.50 + d * math.sin(a) * 0.8, rnd(0.012, 0.024)
        shaving((x, r * 0.9 + rnd(0, 1) * 0.075 * math.exp(-((d / 0.13) ** 2)), z), r, rnd(0.009, 0.017), rnd(0.9, 2.3), seg=11)


# ================================================================== the maker


def knitted(profile, at, cols, colour, rot=(0, 0, 0), row=0.0169):
    """A tube of stocking stitch about y, one quad to a stitch, so that
    colour(col, row) can knit a pattern into it like anybody else would."""
    P = [Vector(p) for p in profile]
    L = [0.0]
    for p, q in zip(P, P[1:]):
        L.append(L[-1] + (q - p).length)
    rows = max(1, round(L[-1] / row))
    pts = []
    for k in range(rows + 1):
        s, i = L[-1] * k / rows, 0
        while i < len(P) - 2 and L[i + 1] < s:
            i += 1
        pts.append(P[i].lerp(P[i + 1], (s - L[i]) / max(1e-6, L[i + 1] - L[i])))
    v = [(p.x * math.sin(2 * math.pi * c / cols), p.y, p.x * math.cos(2 * math.pi * c / cols)) for p in pts for c in range(cols)]
    f = [(k * cols + c, k * cols + (c + 1) % cols, (k + 1) * cols + (c + 1) % cols, (k + 1) * cols + c) for k in range(rows) for c in range(cols)]
    uv = [[(c / 8, k / 8), ((c + 1) / 8, k / 8), ((c + 1) / 8, (k + 1) / 8), (c / 8, (k + 1) / 8)] for k in range(rows) for c in range(cols)]
    with M.at(at, rot):
        M.mesh(v, f, "workshop_knit", uvs=uv, smooth=True)
    part = M._part  # one colour to a stitch, with a little life in the wool
    base = len(part.tints) - len(f)
    for k in range(rows):
        for c in range(cols):
            w = rnd(0.90, 1.0)
            part.tints[base + k * cols + c] = [tuple(q * w for q in tint_of(colour(c, k)))] * 4


ZIGZAG = ("...X....", "..XXX...", ".XX.XX..", "XX...XX.", "X.....XX", "........", "..X...X.")
MUSTARD, CREAM, RED = "#e0a02c", "#f4ead4", "#c4372a"
MAKER, TURN = (0.44, 0.15, -1.27), 46  # where he stands, and how far he is turned
WET = (0.878, 1.232, -1.706)  # the wet edge of the paint, where his brush is


def maker():
    # an old crate to reach; it was never very good at reading its own label
    with M.at((MAKER[0], 0, MAKER[2]), (0, 7, 0)):
        for i in range(4):
            M.box((0.50, 0.018, 0.092), (rnd(-0.005, 0.005), 0.141, -0.141 + i * 0.094), "pine", tint="#d9b588", vary=0.1, bevel=0.003)
        for sz in (-1, 1):
            for y in (0.036, 0.100):
                M.box((0.48, 0.060, 0.014), (0, y, sz * 0.180), "pine", tint="#cfa878", vary=0.1, bevel=0.003, skip="k")
        for sx in (-1, 1):
            M.box((0.014, 0.125, 0.345), (sx * 0.233, 0.066, 0), "pine", tint="#c9a070", bevel=0.003)
        label("kraft", 0.092, 0.104, (0.13, 0.066, 0.1885), (0, 0, 181))
        for x in (-0.21, 0.21):
            for y in (0.022, 0.050, 0.086, 0.114):
                dot(0.004, (x + rnd(-0.004, 0.004), y, 0.1882), "iron", rot=(90, 0, 0), seg=6)
        for _ in range(9):
            blob((rnd(-0.22, 0.22), 0.1512, rnd(-0.16, 0.16)), rnd(0.005, 0.014), "white_gloss", tint=R.choice((MUSTARD, "#a8361f", "#2fa3a8", CREAM)), lift=0.001, n=9)

    frame = Matrix.Translation(Vector(MAKER)) @ Euler((0, math.radians(TURN), 0)).to_matrix().to_4x4()
    with M.at(MAKER, (0, TURN, 0)):
        with M.part("maker", origin=(0, 0, 0)):
            # turned from one piece, trousers painted on; bare wood at the foot
            M.lathe([(0, 0), (0.146, 0), (0.158, 0.008), (0.163, 0.022), (0.163, 0.030), (0.160, 0.034), (0.153, 0.12), (0.149, 0.24), (0.150, 0.345)], (0, 0, 0), "white_gloss", seg=36,
                    tint=["#caa070", "#caa070", "#d9b080", "#d9b080", "#33475a", "#3f5870", "#46617b", "#46617b", "#33475a"])

            def wool(c, k):
                if k < 3:
                    return mixc(MUSTARD, "#8a5a10", 0.45 if c % 2 else 0.0)  # ribbing at the hem
                if 13 <= k < 20:
                    return CREAM if ZIGZAG[19 - k][c % 8] == "X" else MUSTARD
                return RED if k in (11, 21) else MUSTARD

            knitted([(0.148, 0.312), (0.168, 0.314), (0.173, 0.335), (0.171, 0.356), (0.178, 0.385), (0.1785, 0.46), (0.174, 0.54), (0.162, 0.62), (0.140, 0.69), (0.108, 0.738), (0.080, 0.757)], (0, 0, 0), 56, wool)
            knitted([(0.076, 0.752), (0.091, 0.754), (0.099, 0.768), (0.096, 0.786), (0.082, 0.797), (0.066, 0.796)], (0, 0, 0), 32, lambda c, k: mixc(MUSTARD, "#8a5a10", 0.4 if c % 2 else 0.0))
            # a day's work on the jumper
            for a, y, r, col in ((0.5, 0.47, 0.012, "#a8361f"), (-0.25, 0.42, 0.016, CREAM), (0.95, 0.50, 0.010, "#2fa3a8"), (-0.9, 0.55, 0.009, CREAM)):
                with M.at((0, 0, 0), (0, math.degrees(a), 0)):
                    blob((0, y, 0.1785 - max(0, y - 0.5) * 0.10), r, "white_gloss", tint=col, rot=(90, 0, 0), lift=0.002, n=10, stretch=0.8)
            # the resting arm carries the tin
            sleeve([(-0.128, 0.672, 0.0), (-0.185, 0.60, 0.012), (-0.212, 0.50, 0.045), (-0.214, 0.415, 0.085)])
            with M.at((-0.214, 0.392, 0.096)):
                M.ball(0.032, (0, 0, 0), "skin", seg=14, rings=10)
                M.tube([(-0.046, -0.052, 0), (-0.040, -0.020, 0), (0, -0.004, 0), (0.040, -0.020, 0), (0.046, -0.052, 0)], 0.0022, "tin", seg=5, smooth_path=2)
            tin(0.046, 0.082, (-0.214, 0.255, 0.096), "t1", "#dca03a", lid=False, turn=-22, handle=False)
            M.anchor("maker", (0, 0.60, 0.20))
        with M.part("maker_head", origin=(0, 0.79, 0)):
            with M.at((0, 0.788, 0), (4, -36, 5)):
                face(0.168, (0, 0.152, 0), seg=32, rings=22, grain=3)
                # hat, pushed back; the bobble was two old jumpers once
                with M.at((0, 0.152, -0.004), (-11, 0, 4)):
                    def hat(c, k):
                        if k < 4:
                            return CREAM if k in (0, 3) else mixc(CREAM, "#c9b48c", 0.6 if c % 2 else 0)
                        return RED
                    knitted([(0.152, 0.046), (0.173, 0.048), (0.180, 0.066), (0.179, 0.092), (0.171, 0.108), (0.172, 0.122), (0.164, 0.160), (0.140, 0.202), (0.100, 0.232), (0.050, 0.249), (0.010, 0.254)], (0, 0, 0), 56, hat)
                    fluff((0, 0.284, 0), 0.048, "#fff6e6", seg=20, rings=14)
                # hair: what else, shavings, rolled up and glued on under the brim
                for a, y, r, w in ((-66, 0.186, 0.022, 1), (-47, 0.196, 0.021, -1), (-28, 0.203, 0.020, 1), (-10, 0.210, 0.017, -1), (46, 0.200, 0.018, 1), (64, 0.190, 0.022, -1), (118, 0.166, 0.024, 1), (142, 0.160, 0.024, -1), (166, 0.156, 0.025, 1), (190, 0.156, 0.025, -1), (214, 0.160, 0.024, 1), (240, 0.168, 0.023, -1)):
                    up = math.asin((y - 0.152) / 0.168)
                    out = 0.168 + 0.004
                    with M.at((out * math.cos(up) * math.sin(math.radians(a)), y, out * math.cos(up) * math.cos(math.radians(a))), (-math.degrees(up), a, rnd(20, 60))):
                        roll = lambda s, t: (w * r * (1 - 0.82 * s) * math.cos(s * 8.8), r * (1 - 0.82 * s) * math.sin(s * 8.8), (t - 0.5) * 0.011 + 0.006 * s)
                        M.sheet(roll, 15, 1, "raw_timber", tint=mixc("#fff0c4", "#ffd287", R.random()), two_sided=True, thick=0.0020)
                pencil((0.163, 0.176, 0.030), (0, 96, 14), 0.12)
        with M.part("maker_arm", origin=(0.128, 0.668, 0)):
            tip = frame.inverted() @ Vector(WET)
            sh = Vector((0.128, 0.668, 0.0))
            d = (tip - sh).normalized()
            hand = tip - d * 0.205 + Vector((0, -0.012, 0.0))
            sleeve([sh, sh + (hand - sh) * 0.30 + Vector((0.012, -0.012, 0)), sh + (hand - sh) * 0.65 + Vector((0.008, -0.010, 0)), hand - d * 0.022])
            M.ball(0.032, hand, "skin", seg=14, rings=10)
            # brush: from inside the fist to the wet paint
            q = (tip - hand).normalized()
            M.tube([hand - q * 0.060, hand - q * 0.02, hand + q * 0.06, hand + q * 0.13], [0.0035, 0.0055, 0.0065, 0.0045], "white_gloss", seg=8, tint="#7a2f24")
            M.tube([hand + q * 0.128, hand + q * 0.158], 0.0058, "tin", seg=8)
            L = (tip - hand).length
            M.tube([hand + q * 0.156, hand + q * 0.172, tip - q * 0.004, tip + q * 0.002], [0.0056, 0.0078, 0.0050, 0.0012], "white_gloss", seg=8, tint="#dca03a")
            # both tried against everything round him: a stroke to and fro keeps
            # the brush on the wall, and a hand held up this way misses the hat
            M.anchor("maker_arm", sh, turn=[0.12, 0.142, 0], wave=[0.62, 0.73, 0.28])


def sleeve(pts):
    n = lambda t, p: mixc(MUSTARD, "#9a6714", 0.55 if t > 0.90 else 0.08)
    limb(pts, [0.050, 0.047, 0.042, 0.040], "workshop_knit", seg=12, n=4, tint=n)
    a, b = Vector(pts[-2]), Vector(pts[-1])
    d = (b - a).normalized()
    M.tube([b - d * 0.030, b - d * 0.026, b + d * 0.004, b + d * 0.008], [0.040, 0.0445, 0.0445, 0.036], "workshop_knit", seg=12, tint="#b87f1c")


def fluff(at, r, col, mat="workshop_fleece", seg=10, rings=7):
    """A bobble, or a puff of cotton: a ball of short ends."""
    with M.at(at):
        with bent(lambda v: v * (1 + 0.16 * noise.noise(v * 1.6 / r) + 0.10 * noise.noise(v * 4.0 / r))):
            M.ball(r, (0, 0, 0), mat, seg=seg, rings=rings, tint=col)


# ================================================================== the model of this very house

K = 0.0688  # its scale
MODEL = (1.0, BENCH + 0.0205, -1.868)
M.material("pale_pine", c="boards", n="boards", color="#f6dfb8", rough=0.95)
M.material("glow", color="#ffe0a0", emit="#ffb055", gain=2.2, wake=True)


def tiny_window(x, y, w, h, z, lit=True, rot=(0, 0, 0)):
    with M.at((x, y, z), rot):
        o, i = w / 2 + 0.004, w / 2 - 0.0015
        p, q = h / 2 + 0.004, h / 2 - 0.0015
        M.quad((w, h), (0, 0, 0.0012), "glow" if lit else "black_gloss")
        plate([(-o, -p), (o, -p), (o, p), (-o, p)], [(-i, -q), (i, -q), (i, q), (-i, q)], 0.0042, (0, 0, 0), "white_gloss")
        slab(0.0022, h, 0.0030, (0, 0, 0), "white_gloss", bevel=0.0005)
        slab(w, 0.0022, 0.0030, (0, h * 0.12, 0), "white_gloss", bevel=0.0005, grain="x")
        slab(w + 0.014, 0.0034, 0.0075, (0, -h / 2 - 0.0055, 0), "white_gloss", bevel=0.001, grain="x")


def tiny_peg(at, h, body, hat=None, rot=(0, 0, 0)):
    """The same people, a thumbnail high."""
    with M.at(at, rot, h):
        M.lathe([(0, 0), (0.15, 0), (0.165, 0.03), (0.15, 0.30), (0.17, 0.42), (0.14, 0.62), (0.06, 0.70)], (0, 0, 0), "white_gloss", seg=10, tint=["#46617b"] * 4 + [body] * 3)
        M.ball(0.165, (0, 0.82, 0), "skin", seg=10, rings=7)
        for sx in (-1, 1):
            M.ball(0.022, (sx * 0.055, 0.84, 0.158), "black_gloss", seg=5, rings=3)
        if hat:
            M.lathe([(0.172, 0), (0.175, 0.04), (0.12, 0.14), (0, 0.18)], (0, 0.87, -0.01), "white_gloss", seg=10, tint=hat)


WAVE = curve([(0, 0.0), (0.0, 0.13), (0.16, 0.17), (0.32, 0.27), (0.46, 0.46), (0.58, 0.69), (0.74, 0.87), (0.92, 0.93), (1.07, 0.85), (1.14, 0.69), (1.11, 0.53), (1.05, 0.45),
              (1.045, 0.57), (0.97, 0.69), (0.87, 0.71), (0.77, 0.62), (0.715, 0.47), (0.73, 0.31), (0.82, 0.18), (0.98, 0.115), (1.18, 0.10), (1.42, 0.13), (1.42, 0.0)], 3)


def model():
    k = K
    # yesterday's paper, then a board with cotton snow
    with M.at((0.95, BENCH + 0.0032, -1.80), (-90, 9, 0)):
        for nm, x, z, a in (("news", 0.10, 0.0004, 0), ("news2", -0.17, 0.0012, 16)):
            u0, v0, u1, v1 = atlas(nm)
            with M.at((x, 0.02, z), (0, 0, a)):
                M.sheet(lambda s, t: ((s - 0.5) * 0.36, (t - 0.5) * 0.44, 0.0008 + 0.010 * (abs(2 * s - 1) ** 6) * (t < 0.3) + 0.0012 * math.sin(s * 9)), 8, 5, "workshop_papers", uv=lambda s, t: (u0 + (u1 - u0) * s, v0 + (v1 - v0) * t))
    with M.at((MODEL[0], 0, MODEL[2])):
        cut(rrect(0.66, 0.42, 0.012, 2), 0.016, (0.035, BENCH + 0.0125, 0.0), "pine", rot=(90, 0, 0), bevel=0.004, tint="#d9b384", grain="x")
    with M.at(MODEL):
        with bent(lambda v: Vector((v.x, v.y + 0.006 * noise.noise((v.x * 16, 0, v.z * 16)) * (1 - max(abs(v.x - 0.035) / 0.32, abs(v.z) / 0.205) ** 6), v.z))):
            M.sheet(lambda s, t: (0.035 + (s - 0.5) * 0.635 + 0.004 * math.sin(t * 25), 0.0015 + 0.004 * min(1, 9 * min(s, 1 - s, t, 1 - t)), (0.5 - t) * 0.40 + 0.004 * math.sin(s * 31)), 22, 14, "snow", tint="#f6f8ff")
        d = 4.4 * k
        zf = d / 2
        t = 0.006
        # foundation
        M.box((5.6 * k, 0.026, d + 0.004), (0, 0.004, 0), "stone", tint=0.8, skip="bt", bevel=0.002)

        def storey(x0, x1, y0, y1, out, inn, back, floor_tint):
            """Three walls and a floor; the front is somebody else's job."""
            h, c = y1 - y0, (x0 + x1) / 2
            M.box((x1 - x0, t, d), (c, y0 + t / 2, 0), "pine", tint=floor_tint, bevel=0.001)
            for x, sg in ((x0, -1), (x1, 1)):
                M.box((t, h, d), (x - sg * t / 2, (y0 + y1) / 2, 0), "white_gloss", tint=out, bevel=0.0012, skip="b")
                for i in range(15):  # board and batten
                    M.box((0.0022, h - 0.004, 0.0034), (x + sg * 0.0008, (y0 + y1) / 2, -zf + 0.012 + i * (d - 0.024) / 14), "white_gloss", tint=mixc(out, "#000000", 0.08), bevel=0, skip="tbr" if sg < 0 else "tbl")
                M.quad((d - 0.002, h - 0.004), (x - sg * (t + 0.0008), (y0 + y1) / 2, 0), "white_gloss", rot=(0, -sg * 90, 0), tint=inn)
            M.quad((x1 - x0 - 0.004, h), (c, (y0 + y1) / 2, -zf + 0.004), "white_gloss", tint=back)

        # 1. the workshop, Falu red
        ax0, ax1, ay0, ay1 = -2.76 * k, 2.76 * k, 0.2 * k, 2.75 * k
        storey(ax0, ax1, ay0, ay1, "#a5341f", GREEN, "#8aa58f", "#d9b080")
        m = 9
        for i in range(m):  # its closed half
            w = (ax1 * 0.93) / m
            slab(w - 0.0008, ay1 - ay0 - 0.001, 0.006, (ax0 + (i + 0.5) * w, (ay0 + ay1) / 2, zf), "white_gloss", tint=mixc("#a5341f", "#8a2a18", R.random()), bevel=0.0014)
        z = zf + 0.0062
        door = -1.78 * k
        slab(0.062, 0.130, 0.004, (door, 0.079, z), "white_gloss", bevel=0.001)
        slab(0.050, 0.122, 0.005, (door, 0.076, z), "white_gloss", tint="#4b6b5a", bevel=0.001)
        for y in (0.050, 0.096):
            slab(0.034, 0.034, 0.007, (door, y, z), "white_gloss", tint="#5b7d6a", bevel=0.002)
        M.ball(0.0026, (door + 0.018, 0.074, z + 0.007), "brass", seg=6, rings=4)
        M.box((0.074, 0.008, 0.026), (door, 0.010, z + 0.012), "stone", tint=0.85, bevel=0.002, skip="bk")
        M.lathe([(0.0055, 0), (0.0020, 0.0055), (0, 0.006)], (door, 0.156, z + 0.007), "iron", seg=8)
        M.ball(0.0024, (door, 0.154, z + 0.007), "glow", seg=6, rings=4)
        tiny_window(-0.62 * k, 0.098, 0.046, 0.058, z)

        # inside: his bench, himself, and on the bench...
        with M.at((0, ay0 + t, 0)):
            M.box((0.120, 0.006, 0.034), (0.092, 0.058, -zf + 0.026), "pine", tint="#c99a66", bevel=0.001)
            for x in (0.040, 0.144):
                M.box((0.006, 0.056, 0.006), (x, 0.028, -zf + 0.036), "pine", tint="#a87a4c", bevel=0)
            s2 = K * K * 1.15  # ...the model of the house he lives in
            with M.at((0.106, 0.061, -zf + 0.028)):
                M.box((5.5 * s2, 2.5 * s2, 4.4 * s2), (0, 1.25 * s2, 0), "white_gloss", tint="#a5341f", bevel=0.0004)
                M.box((7.2 * s2, 3.9 * s2, 4.4 * s2), (0.5 * s2, 4.4 * s2, 0), "white_gloss", tint="#dca03a", bevel=0.0004)
                M.box((2.6 * s2, 2.0 * s2, 0.3 * s2), (1.4 * s2, 4.5 * s2, 2.2 * s2), "white_gloss", tint="#35b3b5", bevel=0)
                cut([(-3.3 * s2, 6.3 * s2), (3.3 * s2, 6.3 * s2), (0, 9.8 * s2)], 4.4 * s2, (0, 0, 0), "pale_pine", bevel=0.0003)
            tiny_peg((0.062, 0.008, -0.092), 0.078, MUSTARD, RED, rot=(0, 40, 0))
            M.quad((0.030, 0.040), (0.050, 0.108, -zf + 0.0055), "white_gloss", tint="#2a5796")
            M.quad((0.040, 0.040), (0.108, 0.112, -zf + 0.0055), "white_gloss", tint="#3f73b5")
            plate(rrect(0.046, 0.046, 0.002, 1), rrect(0.038, 0.038, 0.002, 1), 0.003, (0.108, 0.112, -zf + 0.005), "white_gloss")
            for sx in (-1, 1):
                M.box((0.0026, 0.182, 0.008), (0.165 + sx * 0.012, 0.083, -0.075), "pine", rot=(-20, 0, 0), bevel=0, tint="#e0b888")
            for i in range(7):
                M.box((0.023, 0.0022, 0.009), (0.165, 0.018 + i * 0.0235, -0.052 - i * 0.0082), "pine", bevel=0, tint="#e0b888")
            M.cyl(0.030, 0.0018, (0.055, 0.001, 0.070), "white_gloss", seg=18, tint="#b5563f")
            M.lathe([(0.012, 0), (0.004, 0.008), (0, 0.009)], (0.070, 0.128, 0.02), "white_gloss", seg=12, tint=GREEN)
            M.ball(0.005, (0.070, 0.127, 0.02), "glow", seg=8, rings=5)

        # 2. the surfing room, ochre, as far as the paint has got
        bx0, bx1, by0, by1 = -3.06 * k, 4.16 * k, 2.75 * k, 6.65 * k
        raw = "#ffffff"
        storey(bx0, bx1, by0, by1, "#efae28", "#e58f73", "#ee9d80", "#c98f5c")
        M.quad((d - 0.004, by1 - by0 - 0.004), (bx1 + 0.0026, (by0 + by1) / 2, 0), "pale_pine", rot=(0, 90, 0), tint=raw)  # not painted yet
        n = 10
        w = 0.166 / n
        edge = WET[0] - MODEL[0]
        for i in range(n):
            x = bx0 + (i + 0.5) * w
            done = x + w / 2 < edge
            slab(w - 0.0008, by1 - by0 - 0.001, 0.006, (x, (by0 + by1) / 2, zf), "white_gloss" if done else "pale_pine", tint=mixc("#efae28", "#e29c1c", R.random() * 0.7) if done else raw, bevel=0.0014, vary=0 if done else 0.06)
        # the board he is on: wet from the top down to his brush
        i = int((edge - bx0) / w)
        x = bx0 + (i + 0.5) * w
        yb = WET[1] - MODEL[1]
        top = by1 - 0.003
        P = [(x - w * 0.42, top), (x - w * 0.42, yb - 0.012), (x - w * 0.24, yb - 0.004), (x - w * 0.1, yb - 0.018), (x + w * 0.05, yb - 0.002), (x + w * 0.2, yb - 0.010), (x + w * 0.40, yb + 0.006), (x + w * 0.42, top)]
        cut(P, 0.0012, (0, 0, zf + 0.0068), "white_gloss", tint="#f4b630", bevel=0.0004, back=False)
        z = zf + 0.0062
        tiny_window(-2.05 * k, 0.345, 0.050, 0.070, z)
        tiny_window(-2.05 * k, 0.250, 0.050, 0.052, z, lit=True)
        M.quad((0.036, 0.056), (-0.066, 0.345, z + 0.0008), "black_gloss")  # sawn out: the next window goes here
        M.quad((0.036, 0.0042), (-0.066, 0.3191, z + 0.0009), "pale_pine", tint=1.15)  # and that is how thick the wall is
        M.quad((0.0030, 0.0518), (-0.0825, 0.3471, z + 0.0009), "pale_pine", tint=0.42)
        for a, b in (((-0.092, 0.376), (-0.040, 0.376)), ((-0.092, 0.314), (-0.040, 0.314))):
            M.quad((0.052, 0.0012), ((a[0] + b[0]) / 2, a[1], z + 0.0010), "black_gloss", tint=0.9)
        # the wave: five boards sawn out one behind the other, like a theatre
        with M.at((-0.030, by0 + t, 0)):
            for i, (z, sx, sy, dx, col) in enumerate(((-0.105, 0.225, 0.232, 0.028, "#14586f"), (-0.062, 0.225, 0.222, 0.020, "#1b7f92"), (-0.020, 0.222, 0.208, 0.012, "#26a0a8"), (0.024, 0.218, 0.190, 0.006, "#46bdb9"))):
                poly = [(dx + p.x * sx * 0.98, p.y * sy) for p in WAVE]
                cut(poly, 0.012, (0, 0, z), "white_gloss", bevel=0.002, tint=col, back=False)
                crest = [(dx + p.x * sx * 0.98, p.y * sy, z + 0.004) for p in WAVE[12:33]]  # foam along the lip
                M.tube(crest, [0.0016 + 0.0034 * math.sin(math.pi * min(1, j / 20 + 0.12)) for j in range(len(crest))], "white_gloss", seg=4)
                for _ in range(5):
                    M.ball(rnd(0.0022, 0.0042), (dx + sx * rnd(0.98, 1.22), sy * rnd(0.26, 0.48), z + 0.006), "white_gloss", seg=5, rings=3)
            low = curve([(0, 0), (0, 0.030), (0.05, 0.040), (0.10, 0.026), (0.15, 0.036), (0.20, 0.022), (0.25, 0.034), (0.308, 0.020), (0.308, 0)], 3)
            cut(low, 0.012, (0, 0, 0.082), "white_gloss", bevel=0.002, tint="#7fd3cb")
            cut([(p[0], p[1] * 0.62) for p in low], 0.012, (0, 0, 0.122), "white_gloss", bevel=0.002, tint="#c4ece2")
            # someone is already out there
            with M.at((0.196, 0.050, 0.050), (8, 60, 10)):
                cut(ring(0.034, 0.0085, 14), 0.0032, (0, 0, 0), "white_gloss", rot=(90, 0, 0), bevel=0.001, tint=CREAM)
                tiny_peg((0, 0.0016, 0), 0.050, "#c4372a", rot=(0, 90, 0))
            cut(ring(0.024, n=18), 0.003, (0.262, 0.205, -zf + 0.012), "white_gloss", tint="#f7c04a", bevel=0.0006)
        for x in (3.0 * k, 3.7 * k):  # timber brackets under the part that sticks out
            for z in (-0.10, 0.12):
                M.tube([(2.76 * k, 1.95 * k, z), (x + 0.012, by0 + 0.001, z)], 0.0036, "pine", seg=4, tint="#b98a5c")
        M.box((1.34 * k, 0.012, d + 0.010), (3.55 * k, by1 + 0.004, 0), "pale_pine", bevel=0.002, tint=raw)

        # 3. the attic: raw pine, and only one side of a roof
        cx0, cx1, cy0 = -2.7 * k, 2.7 * k, by1
        ridge, eave, ex = 10.15 * k, 7.15 * k, 3.35 * k
        roof = lambda x: ridge - (ridge - eave) * abs(x) / ex
        M.box((cx1 - cx0, t, d), (0, cy0 + t / 2, 0), "pale_pine", tint=raw, bevel=0.001)
        n = 9
        w = -cx0 / n
        for i in range(n):  # gable: the left half is boarded, front and back
            x = cx0 + i * w
            for z, fr in ((zf, 1), (-zf, 0)):
                q = [(x + 0.0004, cy0), (x + w - 0.0004, cy0), (x + w - 0.0004, roof(x + w) - 0.004), (x + 0.0004, roof(x) - 0.004)]
                cut(q, 0.005, (0, 0, z), "pale_pine", bevel=0.0012, tint=mixc(raw, "#e3c497", R.random()), back=not fr)
        for i in range(n):
            x = i * w
            cut([(x + 0.0004, cy0), (x + w - 0.0004, cy0), (x + w - 0.0004, roof(x + w) - 0.004), (x + 0.0004, roof(x) - 0.004)], 0.005, (0, 0, -zf), "pale_pine", bevel=0, tint=mixc(raw, "#e3c497", R.random()))
        with M.at((-0.078, 0.552, zf + 0.0027)):
            M.lathe([(0.019, 0.0012), (0, 0.0012)], (0, 0, 0), "glow", rot=(90, 0, 0), seg=16)
            plate(ring(0.024, n=16), ring(0.0175, n=16), 0.004, (0, 0, 0), "white_gloss")
            slab(0.0022, 0.036, 0.003, (0, 0, 0), "white_gloss", bevel=0)
            slab(0.036, 0.0022, 0.003, (0, 0, 0), "white_gloss", bevel=0)
        a = math.degrees(math.atan2(ridge - eave, ex))
        Ls = math.hypot(ex, ridge - eave)
        for i in range(6):  # rafters on the open side
            z = -zf + 0.004 + i * (d - 0.008) / 5
            with M.at((ex / 2, (ridge + eave) / 2, z), (0, 0, -a)):
                M.box((Ls, 0.010, 0.005), (0, -0.004, 0), "pale_pine", bevel=0.0008, tint=raw, vary=0.06)
        with M.at((ex / 2, (ridge + eave) / 2, 0), (0, 0, -a)):
            for j in range(3):
                M.box((0.007, 0.0035, d * (1.0, 1.0, 0.62)[j]), (-Ls / 2 + 0.030 + j * 0.040, 0.003, (0, 0, -0.055)[j]), "pale_pine", bevel=0.0006, tint=raw)
        with M.at((-ex / 2, (ridge + eave) / 2, 0), (0, 0, a)):  # the finished side
            M.box((Ls + 0.004, 0.005, d + 0.020), (0, 0.001, 0), "pale_pine", bevel=0.001, tint="#c99a66")
            rows, cols = 9, 13
            for r_ in range(rows):
                for c_ in range(cols):
                    zc = -d / 2 - 0.008 + (c_ + 0.5 + 0.5 * (r_ % 2) * 0) * (d + 0.016) / cols
                    M.box((Ls / rows + 0.006, 0.0032, (d + 0.016) / cols - 0.0008), (-Ls / 2 + (r_ + 0.5) * Ls / rows, 0.0062 + 0.0004 * R.random(), zc), "white_gloss", rot=(0, 0, -5), tint=mixc("#8e3a28", "#5e2a22", R.random()), bevel=0, skip="br")
            with bent(lambda v: Vector((v.x, v.y + 0.004 * noise.noise((v.x * 30, v.z * 30, 2)), v.z))):  # cotton snow, sliding a little
                edge_ = lambda t_: -Ls * (0.02 + 0.16 * noise.noise((t_ * 5.2, 1.7, 0)) + 0.05 * math.sin(t_ * 19))
                M.sheet(lambda s, t_: (edge_(t_) + (Ls / 2 + 0.004 - edge_(t_)) * s, 0.0095 + 0.011 * min(1, 5 * s) ** 0.5 * min(1, 8 * min(t_, 1 - t_) + 0.25) - 0.004 * (s < 0.01), (0.5 - t_) * (d + 0.018)), 9, 20, "snow", tint="#f8faff")
        with M.at((-1.5 * k, 0, -zf + 0.055)):
            M.box((0.050, 0.150, 0.034), (0, 0.670, 0), "white_gloss", tint="#9a4a34", bevel=0.0015, skip="b")
            for y in (0.690, 0.706, 0.722):
                M.box((0.0508, 0.0012, 0.0348), (0, y, 0), "plaster", tint="#b9a892", bevel=0, skip="tb")
            M.box((0.058, 0.008, 0.042), (0, 0.746, 0), "white_gloss", tint="#8a3f2c", bevel=0.002)
            for x, y, r in ((0.002, 0.758, 0.011), (0.010, 0.774, 0.014), (0.024, 0.790, 0.017), (0.043, 0.800, 0.013)):  # cotton smoke
                fluff((x, y, 0), r, "#ffffff")
        # white boards round every storey, like the real one
        for x0, x1, y in ((ax0, 0.004, ay1), (bx0, -0.040, by1)):
            slab(x1 - x0, 0.009, 0.0095, ((x0 + x1) / 2, y - 0.001, zf), "white_gloss", bevel=0.0015, grain="x")
        for x, y0, y1 in ((ax0 + 0.004, ay0, ay1), (bx0 + 0.004, by0, by1)):
            slab(0.009, y1 - y0, 0.0085, (x, (y0 + y1) / 2, zf), "white_gloss", bevel=0.0015)
        for x, y0, y1 in ((ax1 - 0.003, ay0, ay1), (bx1 - 0.003, by0, by1)):
            slab(0.007, y1 - y0, 0.004, (x, (y0 + y1) / 2, zf), "white_gloss", bevel=0.001)
        slab(bx1 - ax1, 0.007, 0.004, ((ax1 + bx1) / 2, by0 + 0.003, zf), "white_gloss", bevel=0.001, grain="x")
        # the garden: bottle-brush spruces and a small person of snow
        for x, z, h in ((-0.262, 0.120, 0.120), (-0.255, -0.06, 0.150), (0.315, 0.130, 0.095)):
            M.cyl(0.004, 0.02, (x, 0.012, z), "walnut", seg=6, caps=False)
            for i in range(4):
                r = h * 0.30 * (1 - i * 0.21)
                y = 0.018 + i * h * 0.20
                n = 14
                v = [(0, h * 0.34, 0)] + [(r * (1 if j % 2 else 0.74) * math.sin(2 * math.pi * j / n), 0, r * (1 if j % 2 else 0.74) * math.cos(2 * math.pi * j / n)) for j in range(n)]
                with M.at((x, y, z), (0, i * 17, 0)):
                    M.mesh(v, [(0, 1 + j, 1 + (j + 1) % n) for j in range(n)] + [tuple(n - j for j in range(n))], "white_gloss", tint=["#dfe9e6"] + ["#2f5b43", "#d5e3de"] * (n // 2))
        for y, r in ((0.014, 0.015), (0.036, 0.011), (0.053, 0.008)):
            M.ball(r, (0.255, y, 0.165), "snow", seg=10, rings=7)
        M.cyl(0.0007, 0.010, (0.255, 0.053, 0.177), "white_gloss", r2=0.0016, rot=(-90, 0, 0), seg=5, tint="#e0762a")
        M.anchor("model", (0.03, 0.33, zf))
    # the other half of the front is still loose, propped where there is room
    with M.at((1.585, BENCH + 0.004, -2.03), (-13, -8, 0)):
        w_, h_ = 0.160, 0.150
        for i in range(9):
            slab(w_ / 9 - 0.001, h_, 0.007, (-w_ / 2 + (i + 0.5) * w_ / 9, h_ / 2, 0), "white_gloss", tint=mixc("#a5341f", "#8a2a18", R.random()), bevel=0.0014)
        for sx in (-1, 1):
            tiny_window(sx * w_ * 0.24, h_ * 0.56, w_ * 0.27, h_ * 0.36, 0.0072, lit=False)


# ================================================================== the back wall


def traced(poly, at, rot=(0, 0, 0), grow=0.007, w=0.0042, tint="#b8452f", fill=None):
    """The painted outline that tells a tool where it lives."""
    P = ccw(poly)
    a, b = inset(P, -grow), inset(P, -grow - w)
    n = len(P)
    with M.at(at, rot):
        M.mesh([(q.x, q.y, 0) for q in b + a], [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], "white_gloss", tint=tint)
        if fill:
            M.mesh([(q.x, q.y, -0.0006) for q in a], [tuple(range(n))], "white_gloss", tint=fill)


def peg_nail(x, y, z=0.0):
    M.cyl(0.0030, 0.026, (x, y, z + 0.011), "iron", rot=(90, 0, 0), seg=6)


def handle(L, r, at, mat="walnut", rot=(0, 0, 0), tint=None, seg=10):
    """A turned grip, L long, hanging down from `at`."""
    M.lathe([(0, -L), (r * 0.75, -L + 0.003), (r * 1.05, -L * 0.82), (r * 0.80, -L * 0.45), (r * 1.0, -L * 0.18), (r * 0.62, 0)], at, mat, rot=rot, seg=seg, tint=tint)


def hand_saw(x, y, a=0):
    teeth = []
    for i in range(33):
        t = i / 32
        teeth += [(0.055 - 0.385 * t, -0.058 + 0.050 * t), (0.049 - 0.385 * t, -0.0645 + 0.050 * t)]
    blade = [(-0.335, 0.030), (0.060, 0.046), (0.060, -0.055)] + teeth[:-1]
    body = [(-0.338, 0.030), (-0.338, -0.012), (0.055, -0.066), (0.10, -0.070), (0.172, -0.040), (0.166, 0.055), (0.10, 0.062), (0.055, 0.048)]
    with M.at((x, y, 0), (0, 0, a)):
        traced(body, (0, 0, 0.001))
        cut(blade, 0.0024, (0, 0, 0.018), "tin", bevel=0.0006, grain="x", back=False)
        o = curve([(0.040, 0.030), (0.075, 0.052), (0.120, 0.050), (0.165, 0.058), (0.158, 0.030), (0.150, 0.0), (0.168, -0.040), (0.120, -0.044), (0.080, -0.062), (0.045, -0.046), (0.062, -0.008)], 2, closed=True)
        i = curve([(0.088, 0.018), (0.098, 0.028), (0.112, 0.030), (0.124, 0.028), (0.128, 0.016), (0.126, 0.0), (0.126, -0.014), (0.114, -0.022), (0.102, -0.024), (0.090, -0.018), (0.088, 0.0)], 2, closed=True)
        plate(o, i, 0.018, (0, 0, 0.010), "walnut")
        for px, py in ((0.056, 0.022), (0.060, -0.026), (0.078, -0.044)):
            dot(0.0045, (px, py, 0.0288), "brass", rot=(90, 0, 0))
        peg_nail(0.108, 0.032)


HAMMER = [(-0.011, -0.20), (0.011, -0.20), (0.010, 0.022), (0.052, 0.020), (0.058, 0.026), (0.058, 0.054), (0.050, 0.060), (0.014, 0.056), (-0.010, 0.060), (-0.034, 0.052), (-0.066, 0.026), (-0.060, 0.020), (-0.010, 0.022)]


def hammer(at, rot=(0, 0, 0), col=None):
    """Claw hammer: the one shape everybody knows."""
    with M.at(at, rot):
        limb([(0, -0.20, 0), (0, -0.19, 0), (0, -0.10, 0), (0, 0.0, 0), (0, 0.055, 0)], [0.008, 0.0135, 0.0105, 0.0095, 0.0100], "white_gloss" if col else "pine", seg=9, n=2, flat=0.72, tint=col or "#e0a868")
        cut(curve([(0.050, 0.018), (0.058, 0.024), (0.058, 0.056), (0.050, 0.062), (0.030, 0.056), (0.0, 0.062), (-0.034, 0.053), (-0.068, 0.024), (-0.062, 0.021), (-0.030, 0.034), (0.0, 0.020), (0.030, 0.026)], 2, closed=True), 0.026, (0, 0, 0), "iron", bevel=0.005)
        M.cyl(0.0175, 0.016, (0.060, 0.040, 0), "tin", rot=(0, 0, 90), seg=12, bevel=0.003)


def tool_wall():
    x0, x1, y0, y1 = -0.27, 0.63, 1.005, 1.875
    cx, cy, w, h = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0
    n = 6
    for i in range(n):
        slab(w, h / n - 0.002, 0.014, (cx, y0 + (i + 0.5) * h / n, -2.2), "white_wood", tint="#f4e6c6", vary=0.05, grain="x", bevel=0.003)
    for y in (y0, y1):
        slab(w + 0.05, 0.030, 0.026, (cx, y, -2.2), "white_wood", tint="#5b7566", grain="x")
    for x in (x0, x1):
        slab(0.030, h, 0.024, (x, cy, -2.2), "white_wood", tint="#5b7566")
    with M.at((cx, cy, -2.1855)):
        hand_saw(-0.055, 0.335, -2)
        # brace: a crank with a wooden pad and grip, and a bit
        with M.at((-0.375, 0.100, 0)):
            traced([(-0.022, 0.150), (0.022, 0.150), (0.022, 0.105), (0.074, 0.088), (0.074, -0.020), (0.018, -0.040), (0.016, -0.085), (0.006, -0.190), (-0.006, -0.190), (-0.016, -0.085), (-0.016, 0.105)], (0, 0, 0.001))
            with M.at((0, 0, 0.022)):
                M.lathe([(0.008, 0), (0.022, 0.010), (0.024, 0.020), (0.012, 0.030), (0, 0.031)], (0, 0.115, 0), "walnut", seg=12)
                M.tube([(0, 0.118, 0), (0, 0.092, 0), (0.012, 0.080, 0), (0.044, 0.076, 0), (0.056, 0.066, 0), (0.056, 0.0, 0), (0.044, -0.012, 0), (0.012, -0.016, 0), (0, -0.026, 0), (0, -0.05, 0)], 0.0055, "iron", seg=7)
                M.lathe([(0.008, 0), (0.014, 0.012), (0.012, 0.030), (0.014, 0.046), (0.008, 0.056)], (0.056, 0.005, 0), "walnut", seg=10)
                M.lathe([(0.006, 0), (0.011, 0.012), (0.012, 0.030), (0.007, 0.036)], (0, -0.080, 0), "tin", seg=10)
                M.tube([(0.004 * math.cos(k * 1.25), -0.080 - k * 0.0060, 0.004 * math.sin(k * 1.25)) for k in range(18)], [0.0030] * 17 + [0.0006], "tin", seg=5)
            peg_nail(0.012, 0.085)
        # square
        with M.at((-0.215, 0.115, 0)):
            traced([(-0.013, 0.082), (0.150, 0.082), (0.150, 0.054), (0.013, 0.054), (0.013, -0.095), (-0.013, -0.095)], (0, 0, 0.001), grow=0.008)
            slab(0.158, 0.026, 0.0024, (0.070, 0.068, 0.012), "tin", grain="x", bevel=0.0006)
            M.box((0.026, 0.174, 0.015), (0, -0.007, 0.016), "walnut", bevel=0.003)
            for yy in (0.060, 0.076):
                dot(0.0030, (0, yy, 0.0238), "brass", rot=(90, 0, 0), seg=6)
            peg_nail(0.0, -0.075, 0.008)
        # mallet
        with M.at((0.030, 0.120, 0)):
            traced([(-0.062, 0.022), (-0.016, 0.022), (-0.013, -0.125), (0.013, -0.125), (0.016, 0.022), (0.062, 0.022), (0.068, 0.096), (-0.068, 0.096)], (0, 0, 0.001))
            cut([(-0.056, 0.024), (0.056, 0.024), (0.062, 0.094), (-0.062, 0.094)], 0.060, (0, 0, 0.034), "pine", bevel=0.007, tint="#dca468", grain="x")
            M.box((0.026, 0.150, 0.018), (0, -0.048, 0.034), "pine", bevel=0.006, tint="#c68e54")
            peg_nail(0.030, 0.014)
            peg_nail(-0.030, 0.014)
        # the one that is out on an adventure: only its outline is home
        with M.at((0.270, 0.170, 0), (0, 0, 4)):
            traced(HAMMER, (0, 0, 0.0012), grow=0.004, w=0.0055, tint="#c23a24", fill="#dccba6")
            peg_nail(0.024, 0.014)
            peg_nail(-0.024, 0.014)
        paper("wrong", 0.058, (0.292, 0.070, 0.0016), (0, 0, -7), curl=0.010, pin="#2f527e")
        # coping saw
        with M.at((0.385, 0.130, 0)):
            traced([(-0.036, 0.105), (0.036, 0.105), (0.036, -0.030), (0.014, -0.036), (0.014, -0.125), (-0.014, -0.125), (-0.014, -0.036), (-0.036, -0.030)], (0, 0, 0.001), grow=0.006)
            M.tube([(-0.028, -0.026, 0.016), (-0.034, 0.090, 0.016), (-0.026, 0.100, 0.016), (0.026, 0.100, 0.016), (0.034, 0.090, 0.016), (0.028, -0.026, 0.016)], 0.0040, "iron", seg=6)
            M.quad((0.058, 0.0035), (0, -0.026, 0.016), "tin")
            handle(0.095, 0.0135, (0, -0.030, 0.016), "white_gloss", tint="#c9301c")
        # chisels, narrow to wide, in the rack he made first of all
        with M.at((-0.215, -0.165, 0)):
            M.box((0.36, 0.022, 0.050), (0, 0, 0.026), "pine", bevel=0.004, tint="#b98a5c", skip="k")
            for i, wd in enumerate((0.006, 0.010, 0.014, 0.020, 0.026, 0.032)):
                xx = -0.150 + i * 0.058
                L = 0.075 + i * 0.006
                M.lathe([(0.008, 0.008), (0.0125, 0.020), (0.0110, 0.050), (0.0135, 0.078), (0.0125, 0.092), (0, 0.094)], (xx, 0.006, 0.028), "pine", seg=9, tint=("#d08a3e", "#d08a3e", "#b5562f", "#d08a3e", "#d08a3e", "#7a4a2a")[i])
                M.cyl(0.0085, 0.010, (xx, 0.014, 0.028), "brass", seg=9)
                cut([(-wd / 2, -L), (wd / 2, -L), (wd / 2, -0.030), (0.004, -0.012), (-0.004, -0.012), (-wd / 2, -0.030)], 0.004, (xx, 0, 0.028), "tin", bevel=0.001)
        # screwdrivers in the colours of the paint that was left over
        for i, (col, L) in enumerate((("#c9301c", 0.13), ("#e5ae2c", 0.10), ("#2c5c9e", 0.115), ("#2f7a55", 0.08))):
            xx = 0.065 + i * 0.042
            M.lathe([(0.006, 0), (0.0115, 0.010), (0.0095, 0.036), (0.0125, 0.062), (0.008, 0.074), (0, 0.075)], (xx, -0.180, 0.016), "white_gloss", seg=8, tint=col)
            M.cyl(0.0030, L, (xx, -0.180 - L / 2, 0.016), "tin", seg=6)
        slab(0.19, 0.016, 0.030, (0.128, -0.186, 0), "pine", tint="#b98a5c", grain="x")
        # pliers
        with M.at((0.300, -0.120, 0.012)):
            for sg in (-1, 1):
                limb([(sg * -0.012, 0.062, 0), (sg * -0.012, 0.035, 0), (0, 0.010, 0.002 * sg), (sg * 0.017, -0.030, 0), (sg * 0.024, -0.072, 0), (sg * 0.017, -0.110, 0)], [0.006, 0.0095, 0.0100, 0.0075, 0.0072, 0.0050], "white_gloss", seg=7, n=2, tint=lambda t, p: "#4a4b50" if p.y > -0.012 else "#c9301c")
            peg_nail(0, 0.022)
        # spokeshave
        with M.at((0.330, -0.290, 0.016)):
            M.box((0.070, 0.030, 0.016), (0, 0, 0), "iron", bevel=0.004)
            for sg in (-1, 1):
                handle(0.080, 0.0115, (sg * 0.034, 0, 0), "pine", rot=(0, 0, sg * 84), tint="#d08a3e")
            for sg in (-1, 1):
                peg_nail(sg * 0.055, -0.014, -0.012)
        # folding rule on a nail, and string
        for a, px, py in ((-8, -0.395, -0.300), (9, -0.392, -0.302)):
            slab(0.016, 0.200, 0.005, (px, py, 0.006 + (0.005 if a > 0 else 0)), "white_gloss", rot=(0, 0, a), tint="#e9c23f")
        peg_nail(-0.393, -0.208, 0.008)
        M.anchor("tools", (0, 0.1, 0.05))


# ------------------------------------------------------------------ toys


def wheel(r, at, col, rot=(90, 0, 0), w=0.012, seg=10):
    """A turned wheel; it rolls along x."""
    M.lathe([(r * 0.8, -w / 2), (r, -w * 0.3), (r, w * 0.3), (r * 0.34, w / 2), (0, w * 0.8)], at, "white_gloss", rot=rot, seg=seg, tint=[col] * 4 + ["#e9c795"])


def duck(at, rot=(0, 0, 0), size=1.0, col="#f0b429", swim=False):
    """A wooden duck; swim=True for the careful one."""
    with M.at(at, rot, size):
        limb([(-0.052, 0.040, 0), (-0.038, 0.032, 0), (-0.008, 0.028, 0), (0.024, 0.032, 0), (0.044, 0.040, 0)], [0.003, 0.018, 0.028, 0.024, 0.004], "white_gloss", seg=10, n=2, flat=0.86, tint=col)
        M.ball(0.021, (0.030, 0.070, 0), "white_gloss", seg=10, rings=7, tint=col)
        limb([(0.044, 0.068, 0), (0.056, 0.066, 0), (0.068, 0.067, 0)], [0.008, 0.007, 0.003], "white_gloss", seg=7, n=2, flat=1.3, tint="#e0662a")
        for sz in (-1, 1):
            M.ball(0.0030, (0.040, 0.076, sz * 0.0155), "black_gloss", seg=6, rings=4)
            limb([(0.014, 0.040, sz * 0.022), (-0.012, 0.040, sz * 0.0275), (-0.036, 0.045, sz * 0.016)], [0.006, 0.011, 0.002], "white_gloss", seg=7, n=2, flat=0.4, tint=mixc(col, "#a86a10", 0.35), up=(0, 1, 0))
        if swim:
            for k in range(8):
                a0, a1 = k * math.pi / 4, (k + 1) * math.pi / 4
                M.tube([(0.002 + 0.040 * math.cos(q), 0.027, 0.036 * math.sin(q)) for q in np.linspace(a0, a1, 3)], 0.0095, "white_gloss", seg=6, caps=False, tint="#c9301c" if k % 2 else "#f8f2e2")


def toy_shelf():
    """Finished: everything that works, or at least rolls."""
    y0 = 1.945
    x0, x1 = -1.075, 0.655
    M.box((x1 - x0, 0.024, 0.165), ((x0 + x1) / 2, y0 - 0.012, -2.118), "pine", tint="#d3ab7c", bevel=0.005, skip="k")
    br = curve([(0, 0), (0.13, 0), (0.12, -0.022), (0.05, -0.035), (0.018, -0.09), (0, -0.10)], 3)
    for x in (-1.02, 0.60):
        cut(br, 0.02, (x, y0 - 0.024, -2.2), "pine", rot=(0, -90, 0), tint="#b98a5c")
    z = -2.115
    # a boat
    with M.at((-0.955, y0, z), (0, 16, 0)):
        limb([(-0.085, 0.040, 0), (-0.070, 0.028, 0), (-0.02, 0.022, 0), (0.04, 0.025, 0), (0.092, 0.044, 0)], [0.012, 0.024, 0.028, 0.024, 0.003], "white_gloss", seg=10, n=3, flat=0.95, tint=lambda t, p: "#f5efe0" if p.y > 0.030 else "#2c5c9e")
        M.box((0.145, 0.006, 0.040), (0, 0.044, 0), "pine", bevel=0.002)
        M.cyl(0.0036, 0.165, (0.010, 0.125, 0), "pine", seg=7)
        M.sheet(lambda s, t: (0.006 - 0.080 * s * (1 - t * 0.92), 0.062 + 0.130 * t, 0.014 * math.sin(math.pi * s) * (1 - t)), 4, 4, "cloth", tint=lambda s, t: "#f6eedd" if not 0.35 < t < 0.6 else "#c9301c", two_sided=True)
        M.sheet(lambda s, t: (0.014 + 0.060 * s * (1 - t * 0.95), 0.062 + 0.100 * t, 0.010 * math.sin(math.pi * s) * (1 - t)), 3, 3, "cloth", tint="#f6eedd", two_sided=True)
        for sx in (-0.05, 0.05):
            M.box((0.012, 0.018, 0.05), (sx, 0.009, 0), "walnut", bevel=0.002)
    # a whale on wheels; the wheels were an afterthought and the best part
    with M.at((-0.735, y0, z + 0.006), (0, -10, 0)):
        limb([(-0.110, 0.092, 0), (-0.092, 0.072, 0), (-0.050, 0.058, 0), (0.005, 0.062, 0), (0.055, 0.066, 0), (0.082, 0.062, 0)], [0.006, 0.013, 0.034, 0.046, 0.042, 0.008], "white_gloss", seg=12, n=3, flat=0.86, tint=lambda t, p: "#eef0ea" if p.y < 0.044 else "#3b6f8f")
        for sz in (-1, 1):
            limb([(-0.108, 0.094, 0), (-0.128, 0.104, sz * 0.022), (-0.140, 0.108, sz * 0.040)], [0.008, 0.011, 0.002], "white_gloss", seg=7, n=2, flat=1.0, tint="#3b6f8f", up=(0, 1, 0))
            M.ball(0.0038, (0.050, 0.070, sz * 0.0365), "black_gloss", seg=7, rings=5)
            for sx in (-0.040, 0.044):
                wheel(0.018, (sx, 0.018, sz * 0.040), "#e0a63e", rot=(90 if sz > 0 else -90, 0, 0))
        M.tube([(0.012, 0.106, 0), (0.012, 0.124, 0), (0.004, 0.138, 0), (-0.008, 0.136, 0)], 0.0022, "white_gloss", seg=5, tint="#bfe3ea", smooth_path=2)
        M.tube([(0.012, 0.124, 0), (0.020, 0.138, 0), (0.032, 0.136, 0)], 0.0022, "white_gloss", seg=5, tint="#bfe3ea", smooth_path=2)
    # the night train
    with M.at((-0.395, y0, z + 0.010), (0, 4, 0)):
        for x, col, kind in ((0.115, "#c9301c", "loco"), (0.012, "#e5ae2c", "coal"), (-0.086, "#2f7a55", "van")):
            M.box((0.086, 0.012, 0.044), (x, 0.022, 0), "white_gloss", tint="#3a3230", bevel=0.002)
            for sx in (-0.026, 0.026):
                for sz in (-1, 1):
                    wheel(0.0145, (x + sx, 0.0145, sz * 0.023), "#f3ead4", rot=(90 if sz > 0 else -90, 0, 0), w=0.007, seg=8)
            if kind == "loco":
                M.cyl(0.019, 0.056, (x + 0.014, 0.048, 0), "white_gloss", rot=(0, 0, 90), seg=12, tint=col, bevel=0.003)
                M.box((0.030, 0.052, 0.042), (x - 0.028, 0.054, 0), "white_gloss", tint=col, bevel=0.003)
                M.box((0.040, 0.007, 0.050), (x - 0.028, 0.083, 0), "white_gloss", tint="#3a3230", bevel=0.003)
                M.lathe([(0.006, 0), (0.006, 0.018), (0.010, 0.026), (0.008, 0.026)], (x + 0.030, 0.066, 0), "brass", seg=9)
                M.ball(0.007, (x + 0.008, 0.068, 0), "brass", seg=8, rings=5)
                M.ball(0.0045, (x + 0.043, 0.050, 0), "glow", seg=7, rings=5)
            else:
                M.box((0.078, 0.034 if kind == "coal" else 0.046, 0.042), (x, 0.045 if kind == "coal" else 0.051, 0), "white_gloss", tint=col, bevel=0.003)
                if kind == "coal":
                    for _ in range(9):
                        M.ball(rnd(0.006, 0.010), (x + rnd(-0.03, 0.03), 0.064, rnd(-0.014, 0.014)), "white_gloss", seg=6, rings=4, tint=R.choice(("#c9301c", "#2c5c9e", "#f3ead4", "#7e9480")))
                else:
                    M.box((0.088, 0.006, 0.050), (x, 0.077, 0), "white_gloss", tint="#f3ead4", bevel=0.002)
                    for sx in (-0.02, 0.02):
                        M.quad((0.018, 0.016), (x + sx, 0.058, 0.0216), "glow")
    # rocket: goes to the kitchen and back
    with M.at((-0.115, y0, z)):
        M.lathe([(0.016, 0.022), (0.022, 0.030), (0.030, 0.060), (0.031, 0.095), (0.026, 0.130), (0.014, 0.165), (0.004, 0.184), (0, 0.186)], (0, 0, 0), "white_gloss", seg=16, tint=["#3a3230", "#f3ead4", "#f3ead4", "#f3ead4", "#c9301c", "#c9301c", "#c9301c", "#c9301c"])
        for k in range(3):
            with M.at((0, 0, 0), (0, 30 + k * 120, 0)):
                cut([(0.022, 0.028), (0.052, 0.0), (0.056, 0.030), (0.030, 0.076)], 0.007, (0, 0, 0), "white_gloss", bevel=0.002, tint="#c9301c")
        with M.at((0, 0.098, 0.029)):
            M.lathe([(0.0115, 0), (0.0125, 0.004), (0.009, 0.005)], (0, 0, 0), "brass", rot=(90, 0, 0), seg=12)
            dot(0.0092, (0, 0, 0.0028), "white_gloss", rot=(90, 0, 0), seg=10, tint="#2c5c9e")
    # rings on a stick, top one missing; a spinning top asleep on its side
    with M.at((0.045, y0, z - 0.004)):
        M.cyl(0.040, 0.012, (0, 0.006, 0), "pine", seg=16, bevel=0.003)
        M.cyl(0.006, 0.125, (0, 0.070, 0), "pine", seg=8)
        for i, (r, col) in enumerate(((0.038, "#c9301c"), (0.033, "#e5ae2c"), (0.028, "#2f7a55"), (0.023, "#2c5c9e"))):
            M.lathe([(r * 0.6, 0), (r, 0.007), (r, 0.015), (r * 0.6, 0.022)], (rnd(-0.001, 0.001), 0.013 + i * 0.0225, 0), "white_gloss", seg=14, tint=col, rot=(rnd(-2, 2), 0, rnd(-2, 2)))
    with M.at((0.150, y0 + 0.026, z + 0.022), (0, 30, 62)):
        M.lathe([(0, -0.030), (0.004, -0.024), (0.030, 0.000), (0.032, 0.006), (0.012, 0.014), (0.005, 0.020), (0.0045, 0.040), (0.006, 0.042), (0, 0.044)], (0, 0, 0), "white_gloss", seg=14, tint=["#e9c795", "#c9301c", "#c9301c", "#f3ead4", "#2c5c9e", "#e9c795", "#e9c795", "#c9301c", "#c9301c"])
    # a crocodile: three blocks, hinged, all teeth
    with M.at((0.300, y0, z + 0.012), (0, -7, 0)):
        g = "#5f8a4e"
        for x, L, hh, a in ((-0.080, 0.055, 0.022, 14), (-0.022, 0.055, 0.032, -6), (0.040, 0.060, 0.034, 5)):
            with M.at((x, 0.016 + hh / 2, 0), (0, a, 0)):
                cut([(-L / 2, -hh / 2), (L / 2, -hh / 2), (L / 2, hh * 0.38)] + [(L / 2 - L * (i + 0.5) / 4, hh * (0.62 if i % 2 == 0 else 0.38)) for i in range(4)] + [(-L / 2, hh * 0.38)], 0.040, (0, 0, 0), "white_gloss", bevel=0.003, tint=g)
                for sz in (-1, 1):
                    wheel(0.013, (0, -hh / 2 - 0.003, sz * 0.024), "#e5ae2c", rot=(90 if sz > 0 else -90, 0, 0), w=0.007, seg=9)
        with M.at((0.100, 0.034, 0), (0, 8, 0)):
            cut([(-0.030, -0.014), (0.045, -0.012), (0.045, -0.004), (-0.030, 0.0)], 0.036, (0, 0, 0), "white_gloss", bevel=0.003, tint=g)
            cut([(-0.030, 0.004), (0.045, 0.012), (0.044, 0.022), (-0.004, 0.026), (-0.030, 0.022)], 0.036, (0, 0, 0), "white_gloss", bevel=0.003, tint=g)
            cut([(-0.012, 0.0)] + [(-0.012 + 0.056 * i / 12, 0.0065 if i % 2 else -0.002) for i in range(13)], 0.032, (0, 0.002, 0), "white_gloss", bevel=0.0006, tint="#fbf6ea")
            for sz in (-1, 1):
                M.ball(0.0055, (-0.010, 0.029, sz * 0.012), "white_gloss", seg=7, rings=5)
                M.ball(0.0030, (-0.0065, 0.0305, sz * 0.0135), "black_gloss", seg=5, rings=3)
    # three who are dressed and ready to go out
    for x, h, col, hat, a in ((0.455, 0.120, "#c9301c", "#f3ead4", 12), (0.523, 0.098, "#e5ae2c", "#2c5c9e", -8), (0.583, 0.080, "#3d6b7d", "#c9301c", 20)):
        tiny_peg((x, y0, z + rnd(-0.01, 0.015)), h, col, hat, rot=(0, a, 0))


def pinned():
    # the big plan, held by what was at hand
    with M.at((-0.685, 1.440, -2.192), (0, 0, 0.8)):
        u0 = lambda s, t: (s, t)
        lift = lambda s, t: 0.003 + 0.005 * abs(math.sin(math.pi * 2 * s)) * (1 - abs(2 * t - 1)) + 0.075 * max(0, s - t * 1.6 - 0.62) ** 1.5 * 2
        M.sheet(lambda s, t: ((s - 0.5) * 0.60, (t - 0.5) * 0.80, lift(s, t)), 12, 16, "workshop_blueprint", uv=u0)
        for x, y, c in ((-0.285, 0.385, "#b8321f"), (0.285, 0.386, "#e5ae2c"), (-0.284, -0.383, "#f3ead4")):
            M.ball(0.0085, (x, y, 0.011), "white_gloss", seg=9, rings=6, tint=c)
    M.anchor("blueprint", (-0.685, 1.44, -2.18))
    # notes, in the order they were thought of
    paper("todo", 0.128, (-0.322, 1.735, -2.166), (0, 0, -3), curl=0.022)
    paper("swatch", 0.062, (-0.333, 1.120, -2.180), (0, 0, 4), curl=0.008, pin="#e5ae2c")
    with M.at((1.525, 2.092, -2.194), (0, 0, 1.2)):  # over the window, for anyone who asks
        slab(0.262, 0.136, 0.010, (0, 0, 0), "pine", tint="#c9955c", grain="x")
        label("hours", 0.246, 0.122, (0, 0, 0.0112))
        for sx in (-1, 1):
            dot(0.004, (sx * 0.118, 0.055, 0.0116), "brass", rot=(90, 0, 0))
    # beside the ladder: drawings, his and other people's
    for nm, w, x, y, a, c in (("crayon", 0.175, 1.905, 1.340, -3, "#2f527e"), ("wave", 0.170, 2.135, 1.255, 4, "#b8321f"), ("moose", 0.185, 2.335, 1.365, -2, "#e5ae2c"),
                              ("card", 0.120, 1.815, 1.150, 6, "#b8321f"), ("gull", 0.155, 2.060, 1.055, -4, "#f3ead4"), ("ruled", 0.110, 2.300, 1.130, 7, "#b8321f"), ("tiny", 0.075, 1.760, 1.440, -8, "#2f527e")):
        paper(nm, w, (x, y, -2.198), (0, 0, a), curl=0.018, pin=c)


# ------------------------------------------------------------------ window, candles, lamps


def window():
    x, y, w, h = WIN
    white = "white_wood"
    M.quad((w - 0.05, h - 0.05), (x, y, -2.2275), "workshop_night")
    for sx in (-1, 1):
        M.box((0.045, h, 0.09), (x + sx * (w / 2 - 0.0225), y, -2.215), white, skip="kl" if sx < 0 else "kr")
        slab(0.078, h + 0.02, 0.024, (x + sx * (w / 2 + 0.037), y, -2.170), white, bevel=0.004)
    for sy in (-1, 1):
        M.box((w - 0.09, 0.045, 0.084), (x, y + sy * (h / 2 - 0.0225), -2.215), white, skip="klr")
    M.box((0.050, h - 0.09, 0.040), (x, y, -2.206), white, skip="ktb", bevel=0.006)
    for sx in (-1, 1):
        for k in (-1, 1):
            M.box(((w - 0.14) / 2, 0.022, 0.030), (x + sx * (w - 0.04) / 4, y + k * h / 6, -2.208), white, skip="klr", bevel=0.004)
        with M.at((x + sx * 0.012, y - 0.06, -2.184)):  # a brass catch on each half
            slab(0.014, 0.050, 0.003, (0, 0, 0), "brass", bevel=0.001)
            M.tube([(0, 0.004, 0.003), (0, 0.004, 0.014), (sx * 0.004, -0.030, 0.016)], 0.0032, "brass", seg=5)
    cut([(-w / 2 - 0.105, 0), (w / 2 + 0.105, 0), (w / 2 + 0.105, 0.062), (0.12, 0.086), (0, 0.098), (-0.12, 0.086), (-w / 2 - 0.105, 0.062)], 0.030, (x, y + h / 2 + 0.008, -2.157), white, bevel=0.005, grain="x")
    M.box((w + 0.24, 0.028, 0.160), (x, y - h / 2 + 0.002, -2.115), white, bevel=0.006, skip="k")
    slab(w + 0.16, 0.050, 0.020, (x, y - h / 2 - 0.036, -2.190), white, bevel=0.004, grain="x")
    # a short curtain on a string
    W = 0.98
    M.tube([(x - W / 2 - 0.03, y + h / 2 - 0.012, -2.124), (x, y + h / 2 - 0.020, -2.120), (x + W / 2 + 0.03, y + h / 2 - 0.012, -2.124)], 0.004, "brass", seg=6)
    fold = lambda s, t: 0.013 * math.sin(s * 74 + 0.7 * math.sin(s * 9)) * (0.45 + 0.75 * (1 - t))
    M.sheet(lambda s, t: (x + (s - 0.5) * W * (1 + 0.015 * (1 - t)), y + h / 2 - 0.020 - 0.155 * (1 - t) + 0.010 * (t > 0.97) + 0.004 * math.sin(s * 37), -2.116 + fold(s, t)), 60, 5, "cloth",
            tint=lambda s, t: "#c5321f" if 0.15 < t < 0.45 else "#f4ead6")
    # seven electric candles: every window in the country has them in December
    with M.at((1.465, y - h / 2 + 0.016, -2.110), (0, -5, 0)):
        step = [(-0.150, 0.0)]
        hs = [0.040, 0.072, 0.104, 0.136, 0.104, 0.072, 0.040]
        for i in range(7):
            step += [(-0.150 + i * 0.300 / 7, hs[i]), (-0.150 + (i + 1) * 0.300 / 7, hs[i])]
        step += [(0.150, 0.0), (0.112, 0.0), (0.0, 0.088), (-0.112, 0.0)]
        cut(step, 0.014, (0, 0, 0), "white_gloss", bevel=0.002, tint="#b8321f")
        M.box((0.320, 0.012, 0.050), (0, -0.002, 0), "white_gloss", tint="#b8321f", bevel=0.003)
        for i in range(7):
            cx = -0.150 + (i + 0.5) * 0.300 / 7
            M.lathe([(0.006, 0), (0.013, 0.003), (0.013, 0.006), (0.008, 0.007)], (cx, hs[i], 0), "brass", seg=10)
            M.cyl(0.0062, 0.036, (cx, hs[i] + 0.024, 0), "white_gloss", seg=8)
            M.lathe([(0.0030, 0), (0.0062, 0.008), (0.0036, 0.020), (0, 0.030)], (cx, hs[i] + 0.042, 0), "flame", seg=8)
    M.anchor("candles", (1.465, y - h / 2 + 0.20, -2.110))


def spring(a, b, r, turns, mat="tin"):
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    s = d.cross(Vector((0, 0, 1))).normalized()
    u = s.cross(d)
    n = turns * 5
    M.tube([a + (b - a) * (k / n) + (s * math.cos(k * math.pi / 2.5) + u * math.sin(k * math.pi / 2.5)) * r for k in range(n + 1)], 0.0017, mat, seg=3)


LAMP_HEAD, LAMP_AIM = Vector((1.165, 1.915, -1.345)), Vector((1.005, 1.28, -1.72))


def bench_lamp():
    foot, elbow = Vector((1.700, BENCH + 0.055, -1.800)), Vector((1.735, 1.500, -1.740))
    M.box((0.060, 0.012, 0.070), (1.672, BENCH + 0.008, -1.800), "brass", bevel=0.003)
    M.box((0.012, 0.110, 0.070), (1.703, BENCH - 0.042, -1.800), "brass", bevel=0.003)
    M.box((0.060, 0.012, 0.050), (1.672, BENCH - 0.096, -1.800), "brass", bevel=0.003)
    M.cyl(0.006, 0.05, (1.660, BENCH - 0.122, -1.800), "brass", seg=8)
    M.lathe([(0.022, 0), (0.022, 0.012), (0.012, 0.020), (0.012, 0.045), (0.016, 0.050), (0.0, 0.054)], (1.700, BENCH + 0.012, -1.800), "brass", seg=14)
    for a, b, gap in ((foot, elbow, 0.022), (elbow, LAMP_HEAD, 0.018)):
        d = (b - a).normalized()
        side = d.cross(Vector((0, 0, 1))).normalized() * gap
        for sg in (-1, 1):
            M.tube([a + side * sg, b + side * sg * 0.7], 0.0050, "brass", seg=7)
        spring(a + d * 0.04, a + d * 0.21, 0.0080, 8)
    for p, r in ((foot, 0.020), (elbow, 0.026), (LAMP_HEAD, 0.018)):
        M.cyl(r, 0.022, p, "brass", rot=(90, 0, 0), seg=14, bevel=0.003)
        M.cyl(r * 0.4, 0.034, p, "tin", rot=(90, 0, 0), seg=8, bevel=0.002)
    d = (LAMP_AIM - LAMP_HEAD).normalized()
    q = Vector((0, -1, 0)).rotation_difference(d).to_euler()
    with M.at(LAMP_HEAD + d * 0.012, tuple(math.degrees(v) for v in q)):
        M.lathe([(0.088, -0.150), (0.082, -0.135), (0.050, -0.072), (0.042, -0.040), (0.026, -0.012), (0.020, 0.0), (0, 0.002)], (0, 0, 0), "brass", seg=24)
        with beside_a_bulb():
            M.lathe([(0, -0.030), (0.036, -0.044), (0.046, -0.074), (0.078, -0.136), (0.086, -0.150)], (0, 0, 0), "white_gloss", seg=24)
        M.ball(0.024, (0, -0.110, 0), "bulb", seg=12, rings=8)
        M.tube([(0, 0.0, 0), (0, 0.018, 0), (0.012, 0.028, 0)], 0.005, "brass", seg=6)
    M.anchor("bench_lamp", LAMP_HEAD + d * 0.16)
    # its flex sags back to the wall
    M.tube([LAMP_HEAD + Vector((0.01, 0.02, 0)), (1.40, 1.700, -1.52), elbow + Vector((0.01, -0.03, 0.02)), (1.745, 1.20, -1.80), (1.735, 0.98, -1.98), (1.730, 1.02, -2.19)], 0.0032, "black_gloss", seg=5, smooth_path=5, tint="#6a4a30")


PEND = Vector((0.60, H - 0.015, 0.30))  # where the big lamp hangs from
RIM = 1.885


def pendant():
    x, y, z = PEND
    with M.part("lamp", origin=PEND):
        M.lathe([(0.0, -0.030), (0.020, -0.028), (0.045, -0.006), (0.048, 0.0)], (x, y, z), "white_gloss", seg=18)
        M.tube([(x, y - 0.02, z), (x, RIM + 0.17, z)], 0.0042, "cloth", seg=6, tint="#7a3a2a")
        with M.at((x, RIM, z)):
            M.lathe([(0.016, 0.140), (0.024, 0.146), (0.024, 0.176), (0.012, 0.186), (0, 0.187)], (0, 0, 0), "brass", seg=16)
            green = "#2f6a55"
            M.lathe([(0.212, 0.0), (0.214, 0.004), (0.206, 0.014), (0.150, 0.052), (0.085, 0.082), (0.048, 0.104), (0.036, 0.128), (0.026, 0.144), (0.0, 0.146)], (0, 0, 0), "white_gloss", seg=34, tint=["#f6f0e0", "#f6f0e0"] + [green] * 7)
            with beside_a_bulb():
                M.lathe([(0, 0.110), (0.040, 0.098), (0.082, 0.076), (0.147, 0.046), (0.203, 0.009), (0.212, 0.0)], (0, 0, 0), "white_gloss", seg=34)
            M.lathe([(0, -0.012), (0.022, -0.006), (0.036, 0.014), (0.036, 0.030), (0.020, 0.056), (0.016, 0.080)], (0, 0, 0), "bulb", seg=16)
            for k in range(5):  # chips in the enamel, from the time with the ladder
                a = rnd(0, 6.28)
                blob((0.198 * math.cos(a), 0.0205, 0.198 * math.sin(a)), rnd(0.004, 0.008), "iron", lift=0.0012, n=7)
        M.anchor("lamp", (x, RIM - 0.005, z))
    # the flex runs along a joist on porcelain, and droops where a clip gave up
    xs = JOISTS[4] + 0.046
    pts = [(x, y - 0.008, z), (xs + 0.02, y - 0.018, z - 0.10), (xs, y - 0.045, z - 0.35), (xs, y - 0.115, z - 0.85), (xs, y - 0.045, z - 1.45), (xs, y - 0.045, -2.12), (xs, y - 0.10, -2.19)]
    M.tube(pts, 0.0036, "cloth", seg=5, smooth_path=4, tint="#7a3a2a")
    for zz in (z - 0.35, z - 1.45, -2.10):
        M.cyl(0.010, 0.016, (xs - 0.002, y - 0.045, zz), "white_gloss", rot=(0, 0, 90), seg=9, bevel=0.002)


# ================================================================== in from the snow


def sheet_folds(at, rot, wide, deep, L, folds, col, mat="cloth", nu=26, nv=9, seed=0.0, hem=None):
    """Cloth hanging from a hook against a wall: narrow at the top, folds
    opening toward the hem. Its back stays flat."""
    def f(s, t):
        a = math.pi * (s - 0.5)
        open_ = min(1, t / 0.13) ** 0.6
        r = 1 + (0.02 + 0.13 * t) * math.sin(a * folds + seed + 1.5 * t) + 0.05 * t * math.sin(a * 3 + seed)
        return ((wide(t) * open_ + 0.018) * math.sin(a) * r, -L * t - 0.02 * t * abs(math.sin(a)) ** 3, (deep(t) * open_ + 0.010) * math.cos(a) * r)

    with M.at(at, rot):
        M.sheet(lambda s, t: f(s, 1 - t), nu, nv, mat, tint=(lambda s, t: hem if (1 - t) > 0.955 else col) if hem else col)


def coat(z, col, L=0.66, mat="cloth", lining="#d9c39a", toggles=True):
    with M.at((-2.545, 1.345, z), (0, 90, 0)):
        wide = lambda t: 0.150 + 0.035 * t
        deep = lambda t: 0.070 + 0.035 * t
        sheet_folds((0, 0, -0.045), (0, 0, 0), wide, deep, L, 9, col, mat, seed=z * 7)
        for sx in (-1, 1):
            limb([(sx * 0.095, -0.060, 0.0), (sx * 0.160, -0.125, 0.018), (sx * 0.186, -0.28, 0.022), (sx * 0.190, -0.44, 0.040)], [0.050, 0.050, 0.043, 0.041], mat, seg=9, n=3, tint=lambda t, p: mixc(col, "#000000", 0.18) if t > 0.93 else col)
        # hood, fallen open
        with M.at((0, -0.035, 0.030), (24, 0, 0)):
            M.lathe([(0.0, -0.050), (0.050, -0.045), (0.082, -0.010), (0.075, 0.030), (0.056, 0.036), (0.050, 0.010), (0.0, -0.012)], (0, 0, 0), mat, seg=14, tint=[col] * 5 + [lining] * 2)
        if toggles:
            M.box((0.004, L * 0.80, 0.004), (0.012, -L * 0.52, 0.078), mat, bevel=0, tint=mixc(col, "#000000", 0.4), rot=(-3.5, 0, 0))
            for i in range(4):
                y = -0.16 - i * 0.105
                zz = 0.066 + 0.010 * i
                M.cyl(0.0060, 0.036, (0.012, y, zz), "walnut", rot=(0, 0, 90 + rnd(-6, 6)), seg=7, bevel=0.002)
                M.tube([(-0.032, y + 0.003, zz - 0.012), (0.012, y + 0.002, zz + 0.004), (0.054, y + 0.003, zz - 0.012)], 0.0024, "cloth", seg=4, tint="#e9d9b6")


def knit_strip(at, rot, w, L, colour, wave=0.012, fringe=None):
    """A length of knitting hanging down from `at` against a wall, coloured
    row by row. Its edges curl back, as knitting does; nobody sees its back."""
    st = 0.150 / 8
    nu, nv = max(2, round(w / st)), max(2, round(L / 0.0169))
    f = lambda s, t: ((s - 0.5) * w, -L * (1 - t), wave * math.sin((1 - t) * 6 + s * 1.5) + 0.006 * math.sin(s * 5) - 0.013 * abs(2 * s - 1) ** 4)
    with M.at(at, rot):
        M.sheet(f, nu, nv, "workshop_knit", uv=lambda s, t: (s * nu / 8, t * nv / 8))
        base = len(M._part.tints) - nu * nv
        for j in range(nv):
            for i in range(nu):
                k = rnd(0.9, 1.0)
                M._part.tints[base + j * nu + i] = [tuple(c * k for c in tint_of(colour(nv - 1 - j)))] * 4
        if fringe:
            for i in range(nu + 1):
                x, _, z = f(i / nu, 0)
                M.tube([(x, -L + 0.004, z), (x + rnd(-0.004, 0.004), -L - 0.022, z + 0.002), (x + rnd(-0.007, 0.007), -L - 0.045, z + rnd(-0.004, 0.004))], 0.0030, "cloth", seg=3, tint=fringe)


def boot(at, rot, col, h=0.20, sole="#3a2c22", cuff=None, snow=False, mat="white_gloss", skate=False):
    with M.at(at, rot):
        limb([(0, h, 0), (0, h * 0.72, 0.002), (0, 0.075, 0.0), (0, 0.050, 0.030), (0, 0.047, 0.080), (0, 0.040, 0.122), (0, 0.036, 0.138)], [0.041, 0.040, 0.040, 0.044, 0.038, 0.029, 0.006], mat, seg=8, n=2, flat=0.92, tint=col, up=(0, 0, 1))
        cut(curve([(-0.030, -0.045), (0.030, -0.045), (0.032, 0.02), (0.040, 0.085), (0.026, 0.138), (0, 0.149), (-0.026, 0.138), (-0.040, 0.085), (-0.032, 0.02)], 1, closed=True), 0.016, (0, 0.012, 0), "white_gloss", rot=(90, 0, 0), bevel=0.003, tint=sole)
        M.lathe([(0.042, -0.030), (0.0460, -0.026), (0.0460, -0.003), (0.038, 0.0), (0.034, -0.034), (0, -0.036)], (0, h + 0.004, 0), "workshop_fleece" if cuff else mat, seg=10, tint=[cuff or col] * 4 + ["#241a14"] * 2)
        if skate:
            M.box((0.004, 0.020, 0.215), (0, -0.018, 0.055), "tin", bevel=0.001)
            M.tube([(0, -0.012, 0.160), (0, -0.004, 0.176), (0, 0.014, 0.180)], 0.0030, "tin", seg=5)
            for z in (-0.02, 0.10):
                M.box((0.018, 0.016, 0.022), (0, -0.002, z), "tin", bevel=0.002)
        if snow:
            for x, y, z, r in ((0.01, 0.070, 0.095, 0.024), (-0.012, 0.034, 0.140, 0.018)):
                with bent(lambda v: v * (1 + 0.5 * noise.noise(v * 60.0 + Vector((z * 90, 0, 0))))):
                    M.ball(r, (x, y, z), "snow", seg=7, rings=5, squash=0.6)


def hooks():
    M.box((0.020, 0.078, 2.02), (-2.588, 1.375, 0.50), "pine", tint="#b98a5c", bevel=0.005, skip="l")
    zs = (-0.36, -0.02, 0.32, 0.68, 1.02, 1.36)
    for z in zs:
        M.lathe([(0.013, 0), (0.0085, 0.012), (0.0075, 0.050), (0.0135, 0.062), (0.0130, 0.074), (0, 0.078)], (-2.578, 1.372, z), "pine", rot=(0, 0, -78), seg=7, tint="#8f5f38")
    coat(0.32, "#35587c", 0.66)
    coat(0.685, "#e9b322", 0.54, mat="white_gloss", lining="#4a6f86")
    # a scarf as long as the winter
    stripe = lambda k: ("#c4372a", "#f4ead4", "#35587c", "#f4ead4", "#e0a02c", "#f4ead4")[(k // 4) % 6]
    knit_strip((-2.522, 1.392, -0.055), (0, 84, 0), 0.105, 0.72, stripe, fringe="#c4372a")
    knit_strip((-2.530, 1.392, 0.020), (0, 97, 0), 0.105, 0.52, stripe, fringe="#c4372a")
    with M.at((-2.522, 1.396, -0.018), (0, 90, 0)):
        limb([(-0.062, -0.012, 0), (-0.030, 0.010, 0.004), (0.020, 0.012, 0.004), (0.058, -0.012, 0)], [0.018, 0.024, 0.024, 0.018], "workshop_knit", seg=8, n=2, tint="#c4372a")
    # a felt hat with a feather, for best
    with M.at((-2.535, 1.355, 1.035), (0, 0, -72)):
        M.lathe([(0.130, 0.006), (0.134, 0.002), (0.128, 0.004), (0.078, 0.010), (0.076, 0.026), (0.075, 0.046), (0.068, 0.078), (0.040, 0.090), (0, 0.082)], (0, 0, 0), "cloth", seg=18, tint=["#6a4a34"] * 4 + ["#2f3b34"] * 2 + ["#6a4a34"] * 3)
        limb([(0.070, 0.022, 0.030), (0.082, 0.060, 0.045), (0.078, 0.120, 0.070)], [0.004, 0.012, 0.001], "white_gloss", seg=6, n=3, flat=0.25, tint=lambda t, p: mixc("#2f7a68", "#e9b322", t))
    # skates, tied together by their laces, waiting for the lake
    for z0, z1, y1 in ((1.350, 1.315, 1.190), (1.370, 1.425, 1.155)):
        M.tube([(-2.512, 1.394, (z0 + z1) / 2 - (z1 - z0) * 0.2), (-2.505, 1.375, z0 + (z1 - z0) * 0.4), (-2.462, y1 + 0.01, z1)], 0.0026, "cloth", seg=4, tint="#e9d9b6", smooth_path=2)
        boot((-2.543, y1 - 0.122, z1), (35, 90 - (z1 - 1.37) * 260, 0), "#7a4a30", 0.150, sole="#2c211a", cuff="#e9d9b6", skate=True)

    # boot rack over a drip tray; the snow is losing
    with M.at((-2.420, 0, 0.17)):
        for x in (-0.105, -0.035, 0.035, 0.105):
            M.box((0.042, 0.016, 0.90), (x, 0.128, 0), "pine", bevel=0.004, vary=0.1, tint="#d3ab7c")
        for z in (-0.40, 0.40):
            M.box((0.28, 0.020, 0.030), (0, 0.110, z), "pine", bevel=0.003, tint="#b98a5c")
            for x in (-0.12, 0.12):
                M.box((0.026, 0.110, 0.030), (x, 0.055, z), "pine", bevel=0.003, tint="#b98a5c", skip="b")
        for z, c, sn, cf in ((-0.305, "#c9301c", True, "#f4ead4"), (-0.195, "#c9301c", True, "#f4ead4"), (0.040, "#7a5236", False, None), (0.165, "#7a5236", True, None)):
            boot((rnd(-0.03, 0.0), 0.136, z), (0, 90 + rnd(-10, 10), 0), c, 0.215 if cf else 0.17, cuff=cf, snow=sn, sole="#e9dcc0" if cf else "#3a2c22")
        blob((0.13, 0.0020, 0.12), 0.115, "wet", stretch=0.8, lift=0.0014, n=16)
        blob((0.17, 0.0022, -0.26), 0.075, "wet", stretch=1.2, lift=0.0014, n=12)
        for x, y, z, r in ((0.10, 0.018, 0.06, 0.036), (0.145, 0.012, 0.10, 0.022), (0.085, 0.010, 0.13, 0.016), (0.15, 0.012, -0.28, 0.020)):
            with bent(lambda v: Vector((v.x, max(v.y, -r * 0.42), v.z)) * (1 + 0.35 * noise.noise(v * 34.0 + Vector((x * 90, z * 40, 0))))):
                M.ball(r, (x, y, z), "snow", seg=9, rings=6, squash=0.62)


def sole_print(x, z, a, left, k=1.0):
    p = curve([(-0.024, -0.050), (0.0, -0.060), (0.024, -0.050), (0.022, -0.010), (0.034, 0.040), (0.026, 0.085), (0.004, 0.098), (-0.022, 0.082), (-0.028, 0.035), (-0.020, -0.010)], 1, closed=True)
    sx = -1 if left else 1
    q = [(px * sx * k, py * k) for px, py in p]
    for part_ in ([v for v in q if v[1] < 0.02 * k], [v for v in q if v[1] > -0.02 * k]):
        P = ccw(part_)
        with M.at((x, 0.0021, z), (-90, a, 0)):
            M.mesh([(v.x, v.y, 0) for v in P], [tuple(range(len(P)))], "wet", grain="y")


def came_in():
    # mat by the door, with half the garden on it
    with M.at((-1.42, 0, 1.86), (0, -4, 0)):
        M.box((0.66, 0.016, 0.38), (0, 0.009, 0), "cloth", tint="#8a6a45", bevel=0.004, skip="b")
        for z in (-0.155, 0.155):
            M.box((0.62, 0.002, 0.018), (0, 0.0175, z), "cloth", tint="#4b3626", bevel=0, skip="b")
        for sx in (-1, 1):
            M.box((0.018, 0.002, 0.33), (sx * 0.30, 0.0175, 0), "cloth", tint="#4b3626", bevel=0, skip="b")
        for _ in range(9):
            r = rnd(0.012, 0.030)
            x, z = rnd(-0.26, 0.26), rnd(-0.13, 0.13)
            with bent(lambda v: Vector((v.x, max(v.y, -r * 0.2), v.z)) * (1 + 0.4 * noise.noise(v * 45.0 + Vector((x * 70, z * 70, 0))))):
                M.ball(r, (x, 0.018 + r * 0.12, z), "snow", seg=7, rings=5, squash=0.5)
    # wet steps: door, boots, and then in stockinged feet to the stove
    for i, (x, z, a) in enumerate(((-1.52, 1.55, 200), (-1.36, 1.33, 205), (-1.62, 1.12, 215), (-1.58, 0.86, 232), (-1.86, 0.74, 245), (-1.94, 0.50, 262), (-2.14, 0.40, 268))):
        sole_print(x, z, a + rnd(-6, 6), i % 2, 1.0 if i < 5 else 0.95)
        if i % 2 == 0:
            blob((x + rnd(-0.08, 0.08), 0.0019, z + rnd(-0.08, 0.08)), rnd(0.012, 0.026), "wet", lift=0.001, n=8)

    # the kick-sled he rode home on, with something in brown paper
    with M.at((-2.13, 0, 1.12), (0, 9, 0)):
        red = "#b3301e"
        for sx in (-1, 1):
            x = sx * 0.185
            ribbon([(x, 0.006, -0.74), (x, 0.006, -0.30), (x, 0.006, 0.20), (x, 0.014, 0.42), (x, 0.060, 0.56), (x, 0.150, 0.615), (x, 0.235, 0.575), (x, 0.262, 0.500)], 0.024, 0.007, "tin", n=3, tint="#b9bcc2")
            M.box((0.040, 0.012, 0.150), (x, 0.016, -0.42), "black_gloss", bevel=0.002)
            limb([(x * 0.98, 0.012, -0.115), (x * 0.98, 0.30, -0.125), (x * 1.0, 0.60, -0.150), (x * 1.0, 0.835, -0.185)], [0.013, 0.015, 0.014, 0.012], "white_gloss", seg=8, n=2, tint=red)
            limb([(x * 0.96, 0.012, 0.300), (x * 0.94, 0.365, 0.285)], [0.013, 0.014], "white_gloss", seg=8, n=2, tint=red)
            M.tube([(x, 0.255, 0.505), (x * 0.95, 0.345, 0.330)], 0.009, "white_gloss", seg=6, tint=red)
            M.box((0.022, 0.026, 0.44), (x * 0.92, 0.345, 0.090), "white_gloss", tint=red, bevel=0.003)
        for i in range(6):
            M.box((0.385, 0.014, 0.056), (rnd(-0.003, 0.003), 0.366, -0.095 + i * 0.074), "pine", bevel=0.004, tint="#dcb688", vary=0.09)
        for y in (0.49, 0.60):
            M.box((0.36, 0.052, 0.013), (0, y, -0.142 - (y - 0.49) * 0.12), "pine", bevel=0.004, tint="#dcb688", vary=0.06)
        M.cyl(0.0125, 0.50, (0, 0.838, -0.186), "pine", rot=(0, 0, 90), seg=10, tint="#a8703e", bevel=0.003)
        M.tube([(-0.17, 0.10, -0.115), (0.17, 0.10, -0.115)], 0.008, "white_gloss", seg=6, tint=red)
        with M.at((0.015, 0.375, 0.110), (0, -11, 0)):
            M.box((0.250, 0.150, 0.190), (0, 0.075, 0), "plaster", tint="#b08654", bevel=0.007)
            for q in ([(0, 0.0, 0.0975), (0, 0.1525, 0.0975), (0, 0.1525, -0.0975)], [(-0.127, 0.0, 0.0), (-0.127, 0.1525, 0.0), (0.127, 0.1525, 0.0), (0.127, 0.0, 0.0)]):
                M.tube(q, 0.0028, "cloth", seg=4, tint="#f0e6d0")
            M.tube([(0, 0.154, 0), (-0.030, 0.172, 0.012), (-0.042, 0.160, 0.018), (0, 0.154, 0), (0.030, 0.174, -0.008), (0.044, 0.160, -0.014), (0, 0.154, 0)], 0.0026, "cloth", seg=4, tint="#f0e6d0", smooth_path=2)
            label("nails", 0.070, 0.031, (0.066, 0.046, 0.0962), (0, 0, 4))
            for x, z, r in ((-0.085, 0.05, 0.026), (-0.055, 0.066, 0.017), (0.10, -0.05, 0.022)):
                M.ball(r, (x, 0.154, z), "snow", seg=9, rings=6, squash=0.45)
        for sx in (-1, 1):  # snow packed into the bend of the runners
            M.ball(0.022, (sx * 0.185, 0.085, 0.555), "snow", seg=9, rings=6, squash=1.4)
        blob((0.10, 0.0019, 0.46), 0.085, "wet", lift=0.0012, n=13, stretch=1.5)

    # skis and poles, older than the house
    with M.at((-2.475, 0, -1.70), (0, 0, 0)):
        for x, z, a, b in ((0.0, 0.0, -11, 1.5), (0.105, 0.035, -12, -1.2)):
            with M.at((x, 0.004, z), (a, 0, b)):
                tp = lambda t: 1.0 - 0.10 * math.sin(math.pi * min(1, t / 0.85)) if t < 0.88 else max(0.05, 1 - ((t - 0.88) / 0.12) ** 2.2)
                ribbon([(0, 0, 0), (0, 0.5, 0.004), (0, 1.0, 0.007), (0, 1.45, 0.004), (0, 1.66, 0.012), (0, 1.78, 0.050), (0, 1.86, 0.115)], 0.074, 0.013, "pine", n=4, taper=tp, tint="#a86a38")
                M.box((0.0745, 0.030, 0.0145), (0, 1.52, 0.006), "white_gloss", tint=RED, bevel=0)
                M.box((0.0745, 0.012, 0.0145), (0, 1.565, 0.0065), "white_gloss", tint=CREAM, bevel=0)
                M.box((0.066, 0.110, 0.004), (0, 0.86, 0.015), "black_gloss", bevel=0.001)
                M.tube([(-0.036, 0.90, 0.012), (-0.030, 0.90, 0.042), (0, 0.90, 0.056), (0.030, 0.90, 0.042), (0.036, 0.90, 0.012)], 0.0065, "walnut", seg=6, smooth_path=2)
        for x, z, b in ((0.200, -0.050, -3.0), (0.245, 0.02, -1.2)):
            with M.at((x, 0.0, z), (-13, 0, b)):
                M.tube([(0, 0.02, 0), (0, 1.38, 0)], 0.0075, "pine", seg=7, tint="#e0b468")
                for y in (0.30, 0.58, 0.86, 1.12):
                    M.cyl(0.0088, 0.006, (0, y, 0), "pine", seg=7, tint="#a8783e")
                M.tube([(0.052 * math.cos(q), 0.105, 0.052 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 13)], 0.0045, "pine", seg=5, tint="#8a5a30", caps=False)
                for q in (0, 90):
                    M.box((0.100, 0.004, 0.008), (0, 0.105, 0), "walnut", rot=(0, q, 0), bevel=0)
                M.tube([(0, 1.36, 0.006), (0.012, 1.30, 0.030), (0, 1.22, 0.022), (-0.010, 1.30, 0.016), (0, 1.36, 0.006)], 0.0032, "walnut", seg=5, smooth_path=2)

    # the snow shovel lives by the door from November to April
    with M.at((-2.385, 0.0, 1.975), (3, 35, 8.5)):
        limb([(0, 0.36, 0), (0, 0.80, 0.004), (0, 1.28, 0)], [0.015, 0.0145, 0.014], "pine", seg=8, n=2, tint="#c79358")
        M.cyl(0.012, 0.130, (0, 1.285, 0), "pine", rot=(0, 0, 90), seg=8, tint="#c79358", bevel=0.003)
        with M.at((0, 0.215, 0)):
            M.sheet(lambda s, t: ((s - 0.5) * 0.30, (t - 0.5) * 0.36, 0.030 * (2 * s - 1) ** 2 + 0.03 * (t - 0.3) ** 2), 8, 4, "pine", tint="#d3a66e", two_sided=True, thick=0.006)
            M.tube([(x, 0.180, 0.0117 + 0.03 * (x / 0.15) ** 2) for x in (-0.15, -0.075, 0, 0.075, 0.15)], 0.0046, "pine", seg=4, tint="#d3a66e")
            M.box((0.310, 0.028, 0.006), (0, -0.172, 0.010), "tin", bevel=0.001)
            with bent(lambda v: v * (1 + 0.4 * noise.noise(v * 22.0))):
                M.ball(0.060, (0.025, -0.120, 0.022), "snow", seg=12, rings=8, squash=0.55)

    # and the lantern that lit the way, still burning
    lantern((-1.885, 0, 1.50), 20)


def lantern(at, turn):
    with M.at(at, (0, turn, 0)):
        k = dict(tint="#8e4a30")
        M.lathe([(0, 0.004), (0.058, 0.004), (0.062, 0.010), (0.060, 0.030), (0.046, 0.044), (0.030, 0.050), (0, 0.050)], (0, 0, 0), "tin", seg=18, **k)
        M.lathe([(0.030, 0.050), (0.046, 0.080), (0.048, 0.105), (0.036, 0.145), (0.028, 0.158)], (0, 0, 0), "glass", seg=16)
        M.lathe([(0.030, 0.158), (0.044, 0.162), (0.042, 0.172), (0.026, 0.186), (0.026, 0.200), (0.034, 0.204), (0.018, 0.222), (0, 0.226)], (0, 0, 0), "tin", seg=16, **k)
        for a in (0, 90, 180, 270):
            q = math.radians(a + 45)
            M.tube([(0.056 * math.cos(q), 0.024, 0.056 * math.sin(q)), (0.056 * math.cos(q), 0.150, 0.056 * math.sin(q)), (0.040 * math.cos(q), 0.170, 0.040 * math.sin(q))], 0.0028, "tin", seg=5, **k)
        M.tube([(0.054 * math.cos(q), 0.105, 0.054 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 15)], 0.0022, "tin", seg=4, caps=False, **k)
        M.tube([(-0.058, 0.150, 0), (-0.062, 0.215, 0.018), (0, 0.275, 0.040), (0.062, 0.215, 0.018), (0.058, 0.150, 0)], 0.0026, "tin", seg=5, smooth_path=3, **k)
        M.lathe([(0.004, 0.056), (0.011, 0.070), (0.008, 0.092), (0, 0.120)], (0, 0, 0), "flame", seg=10)
        M.anchor("lantern", (0, 0.085, 0))


# ================================================================== the warm corner

CHAIR, SWAY = (-0.735, 0, 0.10), -38  # where the rocker stands, and its turn
ROCK = 1.02  # radius of its runners: it rocks about a point this high


def axis_of(turn):
    """The sideways axis of something turned about y, for the browser."""
    return [round(math.cos(math.radians(turn)), 4), 0, round(-math.sin(math.radians(turn)), 4)]


def rocking_chair():
    blue = "#5b86a3"
    with M.at(CHAIR, (0, SWAY, 0)):
        with M.part("chair", origin=(0, ROCK, 0)):
            seat = curve([(-0.235, 0.05), (-0.225, -0.170), (-0.12, -0.215), (0.12, -0.215), (0.225, -0.170), (0.235, 0.05), (0.205, 0.215), (0.0, 0.235), (-0.205, 0.215)], 3, closed=True)
            with bent(lambda v: Vector((v.x, v.y, v.z - 0.012 * max(0, 1 - (v.x / 0.2) ** 2) * max(0, 1 - (v.y / 0.2) ** 2)))):
                cut(seat, 0.036, (0, 0.405, 0), "white_gloss", rot=(-90, 0, 0), bevel=0.010, tint=blue)
            for sx in (-1, 1):
                # runners, sawn from one wide board
                a = [math.radians(q) for q in np.linspace(-29, 25, 15)]
                run = [(ROCK * math.sin(q), ROCK - ROCK * math.cos(q)) for q in a] + [((ROCK - 0.042) * math.sin(q), ROCK - (ROCK - 0.042) * math.cos(q)) for q in reversed(a)]
                cut(run, 0.028, (sx * 0.205, 0.0025, 0), "white_gloss", rot=(0, -90, 0), bevel=0.006, tint=blue)
                turned = [0.011, 0.0165, 0.0125, 0.019, 0.0125, 0.0165, 0.011]
                paint = lambda t, p: CREAM if 0.44 < t < 0.50 or 0.55 < t < 0.60 else blue
                for z0, z1 in ((0.150, 0.205), (-0.150, -0.225)):
                    A, B = Vector((sx * 0.168, 0.395, z0)), Vector((sx * 0.205, 0.058, z1))
                    limb([A.lerp(B, q / 6) for q in range(7)], turned, "white_gloss", seg=8, n=2, tint=paint)
                M.tube([(sx * 0.190, 0.200, 0.178), (sx * 0.190, 0.200, -0.190)], 0.0085, "white_gloss", seg=7, tint=blue)
                A, B = Vector((sx * 0.185, 0.410, -0.170)), Vector((sx * 0.215, 1.035, -0.365))
                limb([A.lerp(B, q / 6) for q in range(7)], [0.013, 0.018, 0.0135, 0.0175, 0.0135, 0.018, 0.012], "white_gloss", seg=8, n=2, tint=blue)
            M.tube([(-0.19, 0.215, 0.020), (0.19, 0.215, 0.020)], 0.0085, "white_gloss", seg=7, tint=blue)
            for i in range(6):
                x = -0.125 + i * 0.05
                A, B = Vector((x, 0.415, -0.185)), Vector((x * 1.15, 0.985, -0.362))
                limb([A, A.lerp(B, 0.35), A.lerp(B, 0.6), B], [0.0065, 0.0095, 0.0085, 0.0060], "white_gloss", seg=6, n=2, tint=blue)
            crest = curve([(-0.250, -0.030), (-0.262, 0.018), (-0.215, 0.050), (-0.120, 0.052), (0.0, 0.082), (0.120, 0.052), (0.215, 0.050), (0.262, 0.018), (0.250, -0.030), (0.120, -0.018), (0.0, -0.028), (-0.120, -0.018)], 2, closed=True)
            with M.at((0, 1.015, -0.366), (-17, 0, 0)):
                with bent(lambda v: Vector((v.x, v.y, v.z + 0.28 * v.x * v.x))):
                    cut(crest, 0.024, (0, 0, 0), "white_gloss", bevel=0.006, tint=blue)
                # a rose painted by somebody's grandmother
                for x, y, r, c in ((0, 0.022, 0.017, "#c4372a"), (0, 0.022, 0.008, "#e98a6a"), (-0.045, 0.018, 0.008, "#e0a02c"), (0.045, 0.018, 0.008, "#e0a02c")):
                    dot(r, (x, y, 0.0135 + 0.0012 * (r < 0.01) + 0.28 * x * x), "white_gloss", rot=(90, 0, 0), tint=c, seg=10)
                for sx in (-1, 1):
                    M.mesh([(sx * 0.018, 0.020, 0.0135), (sx * 0.030, 0.030, 0.0140), (sx * 0.040, 0.019, 0.0145), (sx * 0.029, 0.012, 0.0140)], [(0, 1, 2, 3) if sx < 0 else (3, 2, 1, 0)], "white_gloss", tint=CREAM)
            sheepskin()
        M.anchor("chair", (0, ROCK, 0), axis=axis_of(SWAY), degrees=4)
        cat()


def sheepskin():
    """Thrown over the seat and up the back; it never lies quite straight."""
    path = curve([(0.268, 0.318), (0.256, 0.398), (0.200, 0.426), (0.080, 0.424), (-0.060, 0.424), (-0.150, 0.446), (-0.190, 0.530), (-0.240, 0.700), (-0.300, 0.890), (-0.345, 1.030), (-0.374, 1.108), (-0.410, 1.092), (-0.418, 1.000), (-0.404, 0.880)], 5)
    N = len(path) - 1

    def f(s, t, leather=False):
        q = t * N
        i = min(int(q), N - 1)
        p = path[i].lerp(path[i + 1], q - i)
        d = (path[min(i + 2, N)] - path[max(i - 1, 0)]).normalized()
        n = Vector((d.y, -d.x))  # out of the seat, toward whoever sits
        if n.y < 0 and t < 0.4:
            n = -n
        side = math.sin((s - 0.5) * math.pi)  # more columns where it rounds off
        w = 0.208 + 0.020 * math.sin(t * 21) + 0.018 * math.sin(t * 9 + side) + 0.026 * noise.noise((t * 24, 3 * round(side), 0)) - 0.030 * max(0, 1 - abs(t - 0.62) / 0.2)
        w *= 1 - 0.35 * max(0, (t - 0.9) / 0.1) - 0.22 * max(0, (0.05 - t) / 0.05)
        x = side * w + 0.012 * math.sin(t * 7)
        plump = (1 - side**4) ** 0.5 * min(1, t * 16 + 0.1) ** 0.5 * min(1, (1 - t) * 16 + 0.1) ** 0.5
        h = 0.001 if leather else 0.005 + 0.034 * plump * (1 + 0.55 * noise.noise((x * 17, t * 24, 1)))
        return (x, p.y + n.y * h, p.x + n.x * h)

    M.sheet(f, 16, 60, "workshop_fleece", tint=lambda s, t: mixc("#ffffff", "#efdcb8", 0.45 + 0.9 * noise.noise((s * 5, t * 13, 7))))
    M.sheet(lambda s, t: f(1 - s, 0.74 + 0.26 * t, True), 6, 12, "plaster", tint="#dcbf98")  # where it hangs behind the chair one sees the leather


def cat():
    """Asleep since four o'clock. A carved cat, but only just."""
    fur, dark, pale = "#f3a348", "#c4621c", "#fff6e6"
    with M.at((0.000, 0.448, 0.022), (0, 24, 0)):
        with M.part("cat", origin=(0, 0, 0)):
            def coat_(p, i):
                k = (i // 16) % 5  # stripes go round, and thin out down the sides
                if p.y < 0.026:
                    return pale
                return dark if p.y > (0.048, 0.082, 9, 9, 0.105)[k] else fur

            with crisp(coat_):
                limb([(0.096, 0.050, 0.078), (0.124, 0.060, 0.020), (0.090, 0.071, -0.062), (0.0, 0.078, -0.096), (-0.090, 0.071, -0.064), (-0.122, 0.056, 0.010), (-0.106, 0.046, 0.060)],
                     [0.030, 0.066, 0.080, 0.082, 0.076, 0.060, 0.036], "white_gloss", seg=16, n=5, flat=0.92)
            with bent(lambda v: Vector((v.x * 1.15, v.y * 0.72, v.z))):
                M.ball(0.075, (0.0, 0.052, 0.006), "white_gloss", seg=12, rings=8, tint=fur)
            # haunch, and a paw tucked under the chin
            with M.at((0.086, 0.052, 0.054), (0, 0, -8)):
                with crisp(lambda p, i: dark if i // 16 in (5, 8) and p.z > -0.02 else fur):
                    M.ball(0.057, (0, 0, 0), "white_gloss", seg=16, rings=13, squash=0.86, rot=(0, 0, -50))
            limb([(-0.080, 0.018, 0.080), (-0.030, 0.015, 0.122), (0.018, 0.015, 0.134)], [0.019, 0.019, 0.015], "white_gloss", seg=8, n=3, tint=lambda t, p: pale if t > 0.45 else fur)
            # tail round the front, its tip under his nose
            with crisp(lambda p, i: pale if i // 9 > 20 else dark if (i // 9) % 5 in (2, 3) else fur):
                limb([(0.112, 0.030, 0.068), (0.102, 0.022, 0.120), (0.045, 0.019, 0.156), (-0.030, 0.019, 0.164), (-0.085, 0.020, 0.150)], [0.018, 0.0190, 0.0190, 0.018, 0.010], "white_gloss", seg=9, n=6)
            # head, down on the paw
            with M.at((-0.050, 0.072, 0.092), (10, 10, 11)):
                def mask(p, i):
                    q = p / 0.060
                    if q.z > 0.35 and q.y < 0.02 and abs(q.x) < 0.30 + 0.55 * max(0, -q.y) or q.y < -0.42:
                        return pale
                    if q.y > 0.30 and (abs(q.x) < 0.10 or 0.26 < abs(q.x) < 0.44):
                        return dark
                    if q.y < 0.15 and abs(q.x) > 0.72 and math.sin(q.y * 14) > 0.2:
                        return dark
                    return fur

                with crisp(mask):
                    M.ball(0.060, (0, 0, 0), "white_gloss", seg=26, rings=18, squash=0.86)
                for sx in (-1, 1):
                    limb([(sx * 0.031, 0.026, -0.006), (sx * 0.041, 0.056, -0.008), (sx * 0.047, 0.082, -0.008)], [0.028, 0.017, 0.001], "white_gloss", seg=8, n=2, flat=0.45, tint=lambda t, p: dark if t > 0.7 else fur, up=(0, 0, 1))
                    M.mesh([(sx * 0.026, 0.038, 0.0060), (sx * 0.046, 0.042, 0.0045), (sx * 0.0435, 0.070, -0.0005)], [(0, 1, 2) if sx > 0 else (0, 2, 1)], "white_gloss", tint="#e9a08e")
                    M.ball(0.0155, (sx * 0.0120, -0.017, 0.051), "white_gloss", seg=9, rings=6, tint=pale)
                    # closed eyes: two contented arcs
                    M.tube([(sx * 0.037, 0.008, 0.0470), (sx * 0.028, 0.0005, 0.0535), (sx * 0.017, 0.0030, 0.0580)], 0.0021, "black_gloss", seg=5, smooth_path=2)
                    for k in range(2):
                        M.tube([(sx * 0.020, -0.017 - k * 0.005, 0.063), (sx * 0.066, -0.013 - k * 0.011, 0.058)], 0.0007, "white_gloss", seg=3, caps=False)
                M.ball(0.0050, (0, -0.0060, 0.0655), "white_gloss", seg=7, rings=5, tint="#e07a78")
            M.anchor("cat", (0, 0.10, 0))


def rug():
    """Braided from everybody's old shirts. Each ring is a braid of its own."""
    cx, cz, n = -0.52, 0.46, 78
    pal = [("#a8402e", "#d3bf98"), ("#d3bf98", "#46647f"), ("#46647f", "#b98a3a"), ("#5b7560", "#d3bf98"), ("#a8402e", "#74392c"), ("#d3bf98", "#b98a3a"), ("#46647f", "#304355"), ("#b98a3a", "#a8402e"), ("#5b7560", "#32493c"), ("#d3bf98", "#a8402e")]
    rings, w = 15, 0.060
    with M.at((cx, 0.0015, cz)):
        for r_ in range(rings):
            r0, r1 = r_ * w, (r_ + 1) * w
            m = max(10, round(n * (r_ + 0.7) / rings / 2) * 2)
            col = pal[(r_ * 7 + r_ // 3) % len(pal)]
            v, f, c = [], [], []
            off, wob = R.random(), rnd(0, 6)
            for r, y, sh in ((r0, 0.005, 0.55), ((r0 + r1) / 2, 0.0160, 0.0), (r1, 0.004, 0.55)):
                for j in range(m):
                    a = 2 * math.pi * (j + off + sh) / m
                    rr = r * (1 + 0.008 * math.sin(a * 2 + 1) + 0.006 * math.sin(a * 5 + 0.4))
                    v.append((rr * math.sin(a), y + 0.002 * math.sin(a * 3 + wob), rr * math.cos(a)))
            for k in range(2):
                for j in range(m):
                    f.append((k * m + j, k * m + (j + 1) % m, (k + 1) * m + (j + 1) % m, (k + 1) * m + j)[::-1])
                    c.append(col[(j + (r_ % 2)) % 2])
            M.mesh(v, f, "cloth", smooth=True)
            P = M._part
            base = len(P.tints) - len(f)
            for i, q in enumerate(c):
                k = rnd(0.86, 1.0)
                P.tints[base + i] = [tuple(z * k for z in tint_of(q))] * 4


# ================================================================== the right wall and the ladder


def paper_roll(r, L, at, rot, col, band=None, seg=9):
    with M.at(at, rot):
        M.lathe([(r * 0.72, -L / 2 + 0.004), (r, -L / 2), (r, L / 2), (r * 0.72, L / 2 - 0.004)], (0, 0, 0), "plaster", seg=seg, tint=[mixc(col, "#000000", 0.25), col, col, mixc(col, "#000000", 0.25)])
        dot(r * 0.74, (0, L / 2 - 0.004, 0), "plaster", tint=mixc(col, "#000000", 0.62), seg=seg)
        if band:
            M.lathe([(r + 0.0012, -0.012), (r + 0.0012, 0.012)], (0, rnd(-0.1, 0.1) * L, 0), "white_gloss", seg=seg, tint=band)


def book(at, t, h, d, name, lean=0.0, col=None):
    """Stands on a shelf with its back to the room (z)."""
    with M.at(at, (0, 0, lean)):
        M.box((t, h, d), (0, h / 2, 0), "cloth", tint=col, bevel=0.003, skip="k")
        M.box((t - 0.008, 0.004, d - 0.008), (0, h + 0.0005, -0.002), "plaster", tint="#efe4c8", bevel=0, skip="b")
        u0, v0, u1, v1 = atlas(name)
        z = d / 2 + 0.0012
        w2 = t / 2 - 0.0025
        M.mesh([(-w2, h * 0.06, z), (w2, h * 0.06, z), (w2, h * 0.94, z), (-w2, h * 0.94, z)], [(0, 1, 2, 3)], "workshop_papers", uvs=[((u1, v0), (u1, v1), (u0, v1), (u0, v0))])


def shelves():
    def pot(*a, turn=0.0, **k):  # visitors stand at the open front, so that is where the labels look
        tin(*a, turn=turn + 34, **k)

    # here the wall is drawn as if it faced us: x is the house's z, z comes out into the room
    with M.at((2.6, 0, 0), (0, -90, 0)):
        for y, d in ((0.58, 0.265), (1.02, 0.235)):
            M.box((2.26, 0.024, d), (0.82, y, d / 2), "pine", tint="#d3ab7c", bevel=0.005, vary=0.04, skip="k")
            for x in (-0.18, 0.80, 1.80):
                cut([(0, 0), (d * 0.9, 0), (d * 0.9, -0.010), (0.030, -0.012), (0.012, -0.035), (0.012, -0.150), (0, -0.150)], 0.018, (x, y - 0.012, 0), "iron", rot=(0, -90, 0), bevel=0.002)
        # bottom: the big tins, and a crate that says what it is
        y = 0.592
        pot(0.088, 0.175, (-0.165, y, 0.125), "t0", "#a8361f", turn=12)
        pot(0.058, 0.100, (-0.160, y + 0.176, 0.120), "t4", "#efe8d8", turn=-14, handle=False)
        pot(0.088, 0.175, (0.045, y, 0.130), "t1", "#dca03a", turn=-10)
        pot(0.080, 0.150, (0.245, y, 0.135), "t3", "#7d9380", turn=8, lid=False)
        brush_tool((0.262, y + 0.118, 0.130), (12, 0, -20), 0.20, "#7a3a2a", w=0.017, dip="#7d9380")
        crate(0.46, 0.250, 0.235, (0.655, y, 0.124), (0, 3, 0), name="ideas", size=0.60)
        for x, zz, L, r, c, tx, tz, bd in ((0.50, 0.09, 0.50, 0.022, "#efe4c8", -6, 9, "#a8361f"), (0.55, 0.15, 0.42, 0.018, "#c9d6df", 5, 4, None), (0.61, 0.08, 0.55, 0.024, "#f3ead4", -9, -3, "#2c5c9e"), (0.80, 0.10, 0.46, 0.020, "#e8cfa0", -4, -12, None), (0.84, 0.16, 0.38, 0.019, "#efe4c8", 6, -8, "#2f7a55")):
            paper_roll(r, L, (x, y + 0.02 + L / 2, zz), (tx, 0, tz), c, bd)
        with M.at((0.705, y + 0.315, 0.150), (0, 20, 24)):  # a propeller for something
            for k in (0, 180):
                with M.at((0, 0, 0), (0, 0, k)):
                    with bent(lambda v: Vector((v.x, v.y, v.z + v.y * v.x * 4.5))):
                        cut(curve([(0.010, 0.0), (0.022, 0.060), (0.017, 0.140), (0.0, 0.165), (-0.017, 0.140), (-0.020, 0.060), (-0.010, 0.0)], 2), 0.010, (0, 0, 0), "pine", bevel=0.003, tint="#c9803e")
            M.ball(0.020, (0, 0, 0.004), "brass", seg=10, rings=7)
        # and right next to it, considerably smaller
        with M.at((0.985, y, 0.150), (0, -9, 0)):
            M.box((0.110, 0.058, 0.075), (0, 0.029, 0), "pine", tint="#f0d3a4", bevel=0.003, skip="b")
            M.box((0.116, 0.014, 0.081), (0, 0.062, 0), "pine", tint="#d9b080", bevel=0.003)
            label("good", 0.096, 0.040, (0, 0.028, 0.0386))
        for x, zz, r, h, nm, col, t in ((1.180, 0.120, 0.075, 0.145, "t2", "#2fa3a8", 10), (1.370, 0.135, 0.085, 0.170, "t5", "#2a4674", -12), (1.555, 0.120, 0.066, 0.120, "t6", "#b9793c", 6), (1.735, 0.130, 0.080, 0.160, "t0", "#a8361f", 16)):
            pot(r, h, (x, y, zz), nm, col, turn=t)
        pot(0.055, 0.095, (1.375, y + 0.171, 0.130), "t7", "#d98a86", turn=22, handle=False)

        # middle: brushes, eyes, nails, string, and the library
        y = 1.032
        for x, n, seed in ((-0.200, 4, 1), (-0.070, 4, 2)):
            jar(0.044, 0.110, (x, y, 0.115))
            for k in range(n):
                a = 2 * math.pi * k / n + seed
                q = (0.016 * math.cos(a), 0.016 * math.sin(a))
                with M.at((x + q[0], y + 0.200, 0.115 + q[1]), (q[1] * 700, 0, -q[0] * 700)):  # heads up, as they should dry
                    brush_tool((0, 0, 0), (180, 0, 0), 0.155, R.choice(("#b5562f", "#3d6b7d", "#e0b04a", "#5f7f57", "#7a3a2a")), w=rnd(0.007, 0.012), dip=R.choice((None, "#2fa3a8", "#a8361f", None)))
        jar(0.052, 0.120, (0.075, y, 0.125), lid="#c9301c")
        for k in range(9):  # spare eyes, sorted by nothing
            a, r_, h_ = rnd(0, 6.28), rnd(0, 0.034), 0.016 + (k // 4) * 0.022
            c = Vector((0.075 + r_ * math.cos(a), y + h_, 0.125 + r_ * math.sin(a)))
            M.ball(0.0125, c, "white_gloss", seg=7, rings=5)
            q = Vector((rnd(-0.6, 0.6), rnd(-0.3, 0.6), 1)).normalized()
            M.ball(0.0060, c + q * 0.0082, "black_gloss", seg=5, rings=3)
        crate(0.200, 0.085, 0.150, (0.270, y, 0.110), (0, -5, 0), tint="#cfa877", slats=2, name="nails", size=0.5)
        for _ in range(14):
            M.box((0.0045, 0.065, 0.0045), (0.270 + rnd(-0.07, 0.07), y + rnd(0.055, 0.080), 0.110 + rnd(-0.045, 0.045)), "tin", rot=(rnd(-80, 80), rnd(0, 180), rnd(-80, 80)), bevel=0)
        with M.at((0.455, y + 0.046, 0.120)):
            M.ball(0.045, (0, 0, 0), "cloth", seg=14, rings=9, tint="#c9a25e")
            for k in range(5):
                with M.at((0, 0, 0), (rnd(0, 180), rnd(0, 180), 0)):
                    M.tube([(0.0455 * math.cos(q), 0, 0.0455 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 13)], 0.0026, "cloth", seg=3, caps=False, tint="#e0bd7a")
            M.tube([(0.03, -0.034, 0.02), (0.05, -0.043, 0.06), (0.03, -0.044, 0.095), (0.02, -0.06, 0.118), (0.022, -0.16, 0.120), (0.030, -0.21, 0.121)], 0.0022, "cloth", seg=4, tint="#e0bd7a", smooth_path=3)
        x = 0.560
        for nm, t, h, col, lean in (("b0", 0.040, 0.215, "#7c2f22", 0), ("b1", 0.034, 0.190, "#2b4a53", 0), ("b3", 0.044, 0.225, "#46613f", 0), ("b4", 0.030, 0.180, "#d9c9a2", 0), ("b5", 0.036, 0.205, "#3b3a55", -9), ("b2", 0.038, 0.200, "#c98f34", -14)):
            book((x + t / 2 + (0.022 if lean else 0), y, 0.105), t, h, 0.150, nm, lean, col)
            x += t + 0.003 + (0.010 if lean else 0)
        for x, r, h, nm, col, t in ((1.015, 0.050, 0.090, "t7", "#d98a86", 8), (1.140, 0.056, 0.100, "t2", "#2fa3a8", -14), (1.275, 0.050, 0.085, "t4", "#efe8d8", 20), (1.400, 0.058, 0.105, "t1", "#dca03a", -6)):
            pot(r, h, (x, y, 0.115 + rnd(-0.01, 0.015)), nm, col, turn=t, handle=False)
        # a cactus: low effort, high loyalty
        with M.at((1.620, y, 0.125)):
            pot(0.050, 0.085, (0, 0, 0), "t3", "#7d9380", lid=False, full="#4a3526", turn=9, drip=False, handle=False)
            g = lambda t, p: mixc("#5f8f5a", "#3f6d43", 0.5 + 0.5 * math.sin(math.atan2(p.z, p.x) * 9))
            limb([(0, 0.065, 0), (0, 0.11, 0), (0, 0.18, 0), (0, 0.225, 0), (0, 0.243, 0)], [0.022, 0.028, 0.029, 0.021, 0.003], "white_gloss", seg=18, n=2, tint=g, up=(0, 0, 1))
            for sx, y0, y1 in ((1, 0.120, 0.195), (-1, 0.145, 0.205)):
                limb([(sx * 0.022, y0, 0), (sx * 0.052, y0 + 0.004, 0), (sx * 0.062, y0 + 0.030, 0), (sx * 0.062, y1, 0), (sx * 0.062, y1 + 0.012, 0)], [0.011, 0.013, 0.014, 0.012, 0.002], "white_gloss", seg=8, n=2, tint="#548450", up=(0, 0, 1))
            for k in range(5):
                a = k * 2 * math.pi / 5
                M.ball(0.0075, (0.010 * math.cos(a), 0.246, 0.010 * math.sin(a)), "white_gloss", seg=6, rings=4, tint="#e4587a", squash=0.7)
            M.ball(0.005, (0, 0.250, 0), "white_gloss", seg=6, rings=4, tint="#f6c945")

        # top rail: plans rolled up, and something green that only wants to go down
        y = RAIL + 0.012
        for i, (dy, dz, L, c, bd) in enumerate(((0, 0.040, 0.74, "#efe4c8", "#a8361f"), (0, 0.098, 0.68, "#2d5a96", None), (0, 0.148, 0.62, "#f3ead4", None), (0.049, 0.070, 0.70, "#e9dcc0", "#2f7a55"), (0.049, 0.124, 0.58, "#c9d6df", "#c9301c"))):
            paper_roll(0.028, L, (0.08 + rnd(-0.03, 0.03), y + 0.028 + dy, dz), (0, rnd(-2, 2), -90), c, bd)
        with M.at((0.930, y, 0.090)):
            M.lathe([(0.040, 0), (0.054, 0.075), (0.060, 0.078), (0.060, 0.092), (0.052, 0.092), (0.049, 0.074), (0, 0.074)], (0, 0, 0), "plaster", seg=16, tint=["#b5613f"] * 6 + ["#4a3526"])
            for k in range(8):
                a = -0.4 + k * (math.pi + 0.8) / 7
                L = rnd(0.16, 0.52)
                ox, oz = math.cos(a), math.sin(a)
                P = curve([(0.02 * ox, 0.075, 0.02 * oz), (0.055 * ox, 0.105, 0.055 * oz), (0.085 * ox, 0.070, 0.02 + 0.075 * oz), (0.095 * ox, -0.06, 0.05 + 0.060 * oz), (0.105 * ox + rnd(-0.03, 0.03), 0.06 - L, 0.06 + 0.050 * oz)], 4)
                M.tube(P[::2], 0.0018, "white_gloss", seg=3, tint="#4f7a3e", caps=False)
                for j in range(2, len(P)):
                    s_ = rnd(0.017, 0.027)
                    with M.at(P[j], (rnd(20, 80), math.degrees(math.pi / 2 - a) + (70 if j % 2 else -70), 0)):
                        seen = (M._m().to_3x3() @ Vector((0, 0, 1))).dot(Vector((-0.75, 0.15, 0.6))) > 0  # a leaf has one side here
                        M.mesh([(0, 0, 0), (s_ * 0.5, s_ * 0.45, 0.004), (0, s_ * 1.25, 0), (-s_ * 0.5, s_ * 0.45, 0.004)], [(0, 1, 2), (0, 2, 3)] if seen else [(2, 1, 0), (3, 2, 0)], "white_gloss", tint=mixc("#6f9f4e", "#3f6f3a", R.random()))
        for x, r, h, nm, col in ((1.300, 0.045, 0.080, "t5", "#2a4674"), (1.410, 0.040, 0.072, "t6", "#b9793c"), (1.402, 0.036, 0.062, "t0", "#a8361f")):
            pot(r, h, (x, y + (0.081 if h == 0.062 else 0), 0.080), nm, col, turn=rnd(-20, 20), handle=False)
        # a ukulele, for when glue is drying
        with M.at((1.330, 1.985, 0.030), (0, 0, 76)):
            body = curve([(0, -0.115), (0.070, -0.095), (0.085, -0.040), (0.055, 0.012), (0.062, 0.060), (0.030, 0.092), (0, 0.096), (-0.030, 0.092), (-0.062, 0.060), (-0.055, 0.012), (-0.085, -0.040), (-0.070, -0.095)], 3, closed=True)
            cut(body, 0.046, (0, 0, 0.012), "pine", bevel=0.005, tint="#c9763a")
            dot(0.021, (0, 0.032, 0.0362), "black_gloss", rot=(90, 0, 0), seg=14)
            plate(ring(0.026, n=14, cy=0.032), ring(0.021, n=14, cy=0.032), 0.001, (0, 0, 0.0352), "white_gloss", tint=CREAM)
            M.box((0.024, 0.200, 0.014), (0, 0.185, 0.034), "walnut", bevel=0.003)
            cut([(-0.014, 0.280), (0.014, 0.280), (0.022, 0.345), (0, 0.352), (-0.022, 0.345)], 0.012, (0, 0, 0.028), "walnut", bevel=0.003)
            M.box((0.046, 0.008, 0.006), (0, -0.052, 0.038), "walnut", bevel=0.001)
            for k in range(4):
                xx = -0.0075 + k * 0.005
                M.box((0.0009, 0.335, 0.0009), (xx, 0.115, 0.0435), "white_gloss", bevel=0)
            for sx in (-1, 1):
                for yy in (0.305, 0.327):
                    M.ball(0.0048, (sx * 0.024, yy, 0.028), "brass", seg=6, rings=4)
        # on the floor: a crate of wallpapers, each one a room that might be
        crate(0.36, 0.33, 0.29, (0.03, 0.0, 0.170), (0, -5, 0), tint="#c9a070", slats=4)
        for x, zz, L, r, c, tx, tz in ((-0.09, 0.10, 0.72, 0.034, "#d9795c", 4, 7), (-0.03, 0.20, 0.60, 0.030, "#3f6b58", -5, 5), (0.04, 0.10, 0.80, 0.032, "#e9dcc0", 3, -2), (0.10, 0.21, 0.66, 0.031, "#e0a63e", -6, -5), (0.15, 0.12, 0.56, 0.028, "#6f93ad", 5, -9), (-0.10, 0.23, 0.50, 0.026, "#efe4d4", -4, 10)):
            paper_roll(r, L, (x, 0.02 + L / 2, zz), (tx, 0, tz), c, R.choice((None, CREAM)))
        # and his toolbox, never where he left it
        with M.at((0.93, 0, 0.220), (0, 12, 0)):
            t_ = "#4f7685"
            M.box((0.42, 0.012, 0.19), (0, 0.010, 0), "white_gloss", tint=t_, bevel=0.002)
            for sz in (-1, 1):
                M.box((0.42, 0.105, 0.012), (0, 0.065, sz * 0.092), "white_gloss", tint=t_, bevel=0.003)
            for sx in (-1, 1):
                cut([(-0.095, 0.004), (0.095, 0.004), (0.095, 0.118), (0.030, 0.205), (0.018, 0.225), (-0.018, 0.225), (-0.030, 0.205), (-0.095, 0.118)], 0.013, (sx * 0.208, 0, 0), "white_gloss", rot=(0, 90, 0), bevel=0.003, tint=t_)
            M.cyl(0.011, 0.44, (0, 0.200, 0), "pine", rot=(0, 0, 90), seg=9, tint="#d3a066")
            M.box((0.30, 0.040, 0.030), (0.02, 0.115, -0.050), "tin", rot=(0, 3, 9), bevel=0.002)
            M.cyl(0.012, 0.26, (-0.03, 0.118, 0.045), "pine", rot=(0, 8, 84), seg=8, tint="#d08a3e")
            clamp((0.17, 0.05, 0.02), (0, 30, 22), 0.24)
    M.anchor("shelves", (2.48, 1.05, 0.9))


FOOT, RUN = -0.70, 0.95  # the ladder's foot, and how far back it has gone at the ceiling


def tread_z(y):
    return FOOT - RUN * y / H


def ladder():
    lean = math.degrees(math.atan2(RUN, H))
    L = math.hypot(RUN, H) - 0.02
    x = 2.08
    for sx in (-1, 1):
        M.box((0.036, L, 0.150), (x + sx * 0.270, H / 2 - 0.004, FOOT - RUN / 2), "pine", rot=(-lean, 0, 0), tint="#dcb283", bevel=0.007, vary=0.05, skip="t")
    for i in range(1, 10):
        y = i * H / 10
        dip = lambda v: Vector((v.x, v.y - 0.011 * math.exp(-((v.x / 0.13) ** 2)) * (v.y > 0) * (0.4 + 6 * max(0, v.z + 0.02)), v.z))
        with bent(dip):  # worn hollow by feet, most at the front edge
            cut([(-0.252, -0.082), (-0.126, -0.086), (0, -0.087), (0.126, -0.086), (0.252, -0.082), (0.252, 0.075), (0.126, 0.075), (0, 0.075), (-0.126, 0.075), (-0.252, 0.075)], 0.032, (x, y, tread_z(y)), "pine", rot=(-90, 0, 0), bevel=0.006,
                tint=mixc("#dcb283", "#f3d2a2", 0.5 * R.random()), grain="x")
    # a rope to hold on to
    pts = [(x - 0.300, 0.98 * k / 1.0 + 0.55, tread_z(0.98 * k + 0.35) + 0.055 + 0.020 * math.sin(k * math.pi)) for k in (0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5)]
    M.tube(pts, 0.0095, "cloth", seg=7, tint="#cdb285", smooth_path=3)
    for k in (0, 0.75, 1.5):
        p = (x - 0.300, 0.98 * k + 0.55, tread_z(0.98 * k + 0.35) + 0.055)
        M.ball(0.018, p, "brass", seg=9, rings=6)
        M.tube([p, (x - 0.285, p[1], p[2] - 0.045)], 0.006, "brass", seg=6)
    # the hatch: boarded sides, and up there the light of another climate
    x0, x1, z0, z1 = HATCH
    with beside_a_bulb():
        M.mesh([(x0, H, z0), (x1, H, z0), (x1, H, z1), (x0, H, z1)], [(0, 1, 2, 3)], "plaster", tint="#58b8b4")
    M.anchor("hatch", (x, H - 0.05, (z0 + z1) / 2))
    # the finished toys have heard about the beach
    for i, (sz, dx, yaw, swim) in enumerate(((1.25, 0.07, 52, False), (1.0, -0.06, 60, False), (0.92, 0.05, 48, True))):
        y = (6 - i) * H / 10 + 0.0165
        duck((x + dx, y, tread_z(y) + 0.020), (0, yaw, 0), sz * 0.95, ("#f0b429", "#f3c64f", "#f3c64f")[i], swim)
    # the missing hammer went with them as far as the second step
    hammer((x - 0.085, 2 * H / 10 + 0.030, tread_z(2 * H / 10) + 0.006), (-90, 74, 0), "#c4372a")
    # a broom that has been leaning here since the shavings were a smaller heap
    with M.at((1.655, 0.0, -1.02), (-4, 24, -6.5)):
        limb([(0, 0.17, 0), (0, 0.70, 0.003), (0, 1.34, 0)], [0.0125, 0.0120, 0.0115], "pine", seg=8, n=2, tint="#e0b880")
        M.box((0.26, 0.032, 0.050), (0, 0.155, 0), "white_gloss", tint="#a8361f", bevel=0.006)
        def splay(v):  # worn: they spread, and lean the way they are pushed
            k = max(0.0, 1 - v.y / 0.142)
            return Vector((v.x * (1 + 0.12 * k * k), v.y + 0.006 * math.sin(v.x * 160) * k, v.z * (1 + 0.45 * k) - 0.012 * k * k))
        with bent(splay):
            for k in range(11):
                x0, x1, low = -0.125 + k * 0.0227, -0.125 + (k + 0.94) * 0.0227, 0.006 - rnd(0, 0.007)
                M.mesh([(x, y, z) for y, d in ((0.142, 0.018), (0.070, 0.019), (low, 0.022)) for x, z in ((x0, -d), (x1, -d), (x1, d), (x0, d))],
                       [(r + i, r + (i + 1) % 4, r + 4 + (i + 1) % 4, r + 4 + i) for r in (0, 4) for i in range(4)], "raw_timber", tint=mixc("#d9a94e", "#94682a", R.random()), solid=True)
    with M.at((1.60, 0, -0.86), (0, 32, 0)):  # and its pan
        M.sheet(lambda s, t: ((s - 0.5) * 0.24, 0.004 + 0.050 * max(0, t - 0.55) ** 1.4 * 4 * 0.5 + 0.030 * abs(2 * s - 1) ** 5, (0.5 - t) * 0.22), 8, 6, "tin", tint="#7f9aa6", two_sided=True, thick=0.003)
        M.tube([(0, 0.040, -0.105), (0, 0.052, -0.17), (0, 0.048, -0.23)], 0.010, "white_gloss", seg=7, tint="#a8361f")
        for _ in range(7):
            shaving((rnd(-0.08, 0.08), 0.022, rnd(-0.04, 0.07)), rnd(0.011, 0.018), 0.011, rnd(1.0, 2.0), seg=9)


# ================================================================== things on the floor

MOOSE, MTURN, MROCK = (1.40, 0, 1.02), -132, 0.82


def rose(put, r, pencil=False):
    """A painted rose in the old way, or only the pencil lines of one."""
    if pencil:
        k = r / 0.060
        for x, y, q in [(0, 0, 0.017)] + [(0.034 * math.cos(i * math.pi / 3), 0.034 * math.sin(i * math.pi / 3), 0.0155) for i in range(6)]:
            n, w = 11, 0.0011
            v = [put((x + (q + e * w) * math.cos(2 * math.pi * i / n)) * k, (y + (q + e * w) * math.sin(2 * math.pi * i / n)) * k, 0.0012) for i in range(n) for e in (-1, 1)]
            f = [(2 * i, 2 * i + 1, 2 * ((i + 1) % n) + 1, 2 * ((i + 1) % n)) for i in range(n)]
            up = put(x * k, y * k, 0.01) - put(x * k, y * k, 0)
            if (v[1] - v[0]).cross(v[3] - v[0]).dot(up) < 0:
                f = [c[::-1] for c in f]
            M.mesh(v, f, "black_gloss", tint="#6a5a4c")
        return
    for i in range(8):
        a = i * math.pi / 4
        daub(put, [(r * (0.66 * math.cos(a) + 0.34 * math.cos(q) * math.cos(a) - 0.24 * math.sin(q) * math.sin(a)), r * (0.66 * math.sin(a) + 0.34 * math.cos(q) * math.sin(a) + 0.24 * math.sin(q) * math.cos(a))) for q in np.linspace(0, 2 * math.pi, 9)[:-1]], CREAM if i % 2 else "#f0b52e", 0.0014 + 0.0005 * (i % 2))
    daub(put, ring(r * 0.46, n=12), "#2f6fa8", 0.0028)
    daub(put, ring(r * 0.28, n=10), CREAM, 0.0038)
    daub(put, ring(r * 0.13, n=8), "#cf3a20", 0.0048)


def moose():
    """A Dala horse, but why not a moose? Painted as far as the saddle: the
    rest is still raw wood with the pattern pencilled on it."""
    paint_, bare = "#cf3a20", "#fbe3bd"
    with M.at((MOOSE[0], 0.004, MOOSE[2]), (-90, MTURN + 14, 0)):
        for nm, x, y, a in (("news2", -0.18, -0.03, 8), ("news", 0.20, 0.11, -17)):
            u0, v0, u1, v1 = atlas(nm)
            with M.at((x, y, 0.0 if x < 0 else 0.0012), (0, 0, a)):
                M.sheet(lambda s, t: ((s - 0.5) * 0.44, (t - 0.5) * 0.56, 0.0006 + 0.012 * abs(2 * s - 1) ** 8 * abs(2 * t - 1) ** 2), 7, 6, "workshop_papers", uv=lambda s, t: (u0 + (u1 - u0) * s, v0 + (v1 - v0) * t))
    trunk = [(-0.285, 0.480, 0), (-0.255, 0.500, 0), (-0.150, 0.515, 0), (0.0, 0.520, 0), (0.120, 0.548, 0), (0.205, 0.545, 0), (0.248, 0.515, 0)], [0.012, 0.088, 0.122, 0.118, 0.142, 0.126, 0.030]
    throat = [(0.140, 0.570, 0), (0.235, 0.640, 0), (0.310, 0.730, 0), (0.340, 0.775, 0)], [0.105, 0.084, 0.064, 0.040]
    skull = [(0.278, 0.775, 0), (0.300, 0.786, 0), (0.360, 0.770, 0), (0.430, 0.730, 0), (0.490, 0.692, 0), (0.535, 0.662, 0), (0.552, 0.640, 0)], [0.012, 0.050, 0.060, 0.050, 0.050, 0.055, 0.014]
    with M.at(MOOSE, (0, MTURN, 0)):
        with M.part("moose", origin=(0, MROCK, 0)):
            limb(*trunk, "skin", seg=20, n=4, flat=0.80, tint=lambda t, p: paint_ if p.x > 0.02 else bare)
            flank = skin_of(*trunk, flat=0.80)
            # the coat of paint, and how far the brush has come
            n, m = 44, 9
            edge = [0.40 + 0.055 * noise.noise((j * 0.9, 1.0, 0)) + 0.035 * noise.noise((j * 2.3, 5.0, 0)) for j in range(n)]
            v = [flank(edge[j] + (0.997 - edge[j]) * i / m, 2 * math.pi * j / n, 0.0014) for i in range(m + 1) for j in range(n)]
            M.mesh(v, [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(m) for j in range(n)], "white_gloss", tint=paint_, smooth=True, solid=True)
            limb(*throat, "white_gloss", seg=16, n=3, flat=0.80, tint=paint_)
            with crisp(lambda p, i: "#f1d2a6" if i // 16 > 16 else paint_):
                limb(*skull, "white_gloss", seg=16, n=4, flat=0.86)
            limb([(0.375, 0.705, 0), (0.368, 0.655, 0), (0.374, 0.610, 0)], [0.022, 0.018, 0.003], "white_gloss", seg=8, n=3, tint=paint_, up=(0, 0, 1))

            # the flowers: painted on his chest, only drawn on his rump
            neck, nose = skin_of(*throat, flat=0.80, n=3), skin_of(*skull, flat=0.86)
            for sz in (-1, 1):
                a0 = math.pi if sz < 0 else 0.0
                rose(patch(flank, 0.665, a0 - sz * 0.16, 0.55, 0.125 * sz), 0.056)
                rose(patch(flank, 0.225, a0 + sz * 0.05, 0.55, 0.115 * sz), 0.066, pencil=True)
                p = patch(neck, 0.42, a0 + sz * 0.15, 0.30, 0.076 * sz)
                for q, r, c in (((0, 0), 0.020, CREAM), ((0, 0), 0.010, "#2f6fa8"), ((0.036, 0.004), 0.008, "#f0b52e"), ((-0.034, 0.002), 0.008, "#f0b52e"), ((0.0, 0.032), 0.007, CREAM), ((0.0, -0.032), 0.007, CREAM)):
                    daub(p, ring(r, n=10, cx=q[0], cy=q[1]), c, 0.0014 + (0.0010 if r == 0.010 else 0))
                for x, y, a, L in ((0.074, 0.034, 30, 0.056), (0.078, -0.020, -30, 0.050), (-0.066, -0.040, 215, 0.050)):  # leaves
                    c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
                    leaf = [(-0.5, 0.0), (-0.1, 0.20), (0.5, 0.05), (-0.1, -0.12)]
                    daub(patch(flank, 0.665, a0 - sz * 0.16, 0.55, 0.125 * sz), [(x + (u * c - w * s_) * L, y + (u * s_ + w * c) * L) for u, w in leaf], "#3f8a5c", 0.0030)
                # bridle
                for t0, t1 in ((0.700, 0.735), (0.250, 0.285)):
                    strip = [nose(t, (a0 - sz * 1.5) + sz * 3.1 * i / 8, 0.0014) for i in range(9) for t in (t0, t1)]
                    M.mesh(strip, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) if sz > 0 else (2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(8)], "white_gloss", tint="#f0b52e", smooth=True)
                dot(0.0165, (0.388, 0.7885, sz * 0.0452), "white_gloss", rot=(90 * sz, -4 * sz, 0), tint=CREAM, seg=12)
                M.ball(0.0100, (0.389, 0.789, sz * 0.0425), "black_gloss", seg=9, rings=6)
                M.ball(0.0070, (0.548, 0.668, sz * 0.026), "black_gloss", seg=6, rings=4)
                limb([(0.300, 0.812, sz * 0.040), (0.278, 0.838, sz * 0.085), (0.262, 0.842, sz * 0.125)], [0.012, 0.024, 0.003], "white_gloss", seg=8, n=3, flat=0.45, tint=paint_, up=(0, 0, 1))
                horn = [(0, -0.013), (0.055, -0.016), (0.100, -0.034), (0.170, -0.044), (0.235, -0.034), (0.288, 0.004), (0.250, 0.006), (0.272, 0.056), (0.228, 0.034), (0.240, 0.102), (0.196, 0.054), (0.192, 0.130), (0.156, 0.064), (0.140, 0.134), (0.116, 0.060), (0.086, 0.106), (0.078, 0.040), (0.048, 0.016), (0, 0.014)]
                with M.at((0.318, 0.828, sz * 0.012), (0, -90 * sz, 0)):
                    with M.at((0, 0, 0), (-24, 0, 20)):
                        with bent(lambda v: Vector((v.x, v.y + 0.9 * v.x * v.x, v.z - sz * 0.48 * v.x * v.x))):
                            cut(horn, 0.020, (0, 0, 0), "raw_timber", bevel=0.005, tint="#f6dfb4")
                for x0, x1 in ((0.150, 0.215), (-0.185, -0.235)):
                    pts = [(x0, 0.480, sz * 0.055), (x0 + (x1 - x0) * 0.4, 0.300, sz * 0.088), (x1, 0.090, sz * 0.122), (x1, 0.058, sz * 0.124)]
                    with crisp(lambda p, i: bare if x0 < 0 else "#2f2623" if p.y < 0.120 else CREAM if p.y < 0.145 else paint_):
                        limb(pts, [0.052, 0.027, 0.0215, 0.027], "white_gloss" if x0 > 0 else "skin", seg=9, n=5)
                a = [math.radians(q) for q in np.linspace(-30, 33, 17)]
                run = [(MROCK * math.sin(q), MROCK - MROCK * math.cos(q)) for q in a] + [((MROCK - 0.044) * math.sin(q), MROCK - (MROCK - 0.044) * math.cos(q)) for q in reversed(a)]
                cut(run, 0.030, (0, 0.007, sz * 0.124), "white_gloss", bevel=0.006, tint="#3f7f8c")
            for x, y in ((-0.300, 0.080), (0.330, 0.092), (0.02, 0.028)):
                M.cyl(0.0125 if x != 0.02 else 0.016, 0.250, (x, y, 0), "pine", rot=(90, 0, 0), seg=9, tint="#e2b47c", caps=False)
            M.cyl(0.0125, 0.300, (0.250, 0.705, 0), "pine", rot=(90, 0, 0), seg=10, tint="#e2b47c", bevel=0.003)
            for sz in (-1, 1):
                M.ball(0.019, (0.250, 0.705, sz * 0.150), "white_gloss", seg=10, rings=7, tint="#f0b52e")
            M.ball(0.024, (-0.292, 0.520, 0), "skin", seg=10, rings=7, tint=bare)

            # saddle cloth
            def cloth_(s_, t):
                a = (s_ - 0.5) * 2.3
                r = 0.130 + 0.010 * t
                return (-0.045 + 0.160 * t, 0.527 + 0.012 * t + r * math.cos(a), 0.87 * r * math.sin(a) + 0.004 * math.sin(a * 6))

            with crisp(lambda p, i: CREAM if p.y < 0.605 or not -0.032 < p.x < 0.102 else ("#e5ae2c" if abs(p.x - 0.035) < 0.012 else "#2f5f8a")):
                M.sheet(lambda s_, t: cloth_(1 - s_, t), 16, 8, "cloth", two_sided=True, thick=0.004)
            # do not touch
            with M.at((0.256, 0.690, -0.166), (0, 128, 0)):
                M.tube([(0, 0.014, 0), (-0.034, -0.038, 0.012), (0.034, -0.038, 0.012), (0, 0.014, 0)], 0.0013, "cloth", seg=3, tint="#f0e6d0", caps=False)
                paper("wet", 0.115, (0, -0.074, 0.012), (4, 0, -3), curl=0.006, pin=None)
        M.anchor("moose", (0, MROCK, 0), axis=[round(math.sin(math.radians(MTURN)), 4), 0, round(math.cos(math.radians(MTURN)), 4)], degrees=5)
    # today's red, and the brush he put down when he had a better idea; clear
    # of the rockers and of the train
    tin(0.050, 0.092, (1.360, 0.006, 1.430), "t0", paint_, lid=False, turn=6)
    with M.at((1.360, 0.105, 1.430), (0, 28, 0)):
        brush_tool((-0.105, 0.006, 0), (0, 0, -88), 0.175, "#e0b04a", w=0.013, dip=paint_)
    for _ in range(6):
        blob((1.33 + rnd(-0.13, 0.13), 0.0072, 1.33 + rnd(-0.13, 0.08)), rnd(0.005, 0.014), "white_gloss", tint=paint_, lift=0.001, n=9)


DRIP = (0.735, 1.32)


def leak():
    """There is an ocean upstairs. Some of it is not upstairs any more."""
    x, z = DRIP
    zinc = "#aeb9c0"
    with M.at((x, 0, z), (0, 24, 0)):
        M.lathe([(0, 0.006), (0.105, 0.006), (0.110, 0.0), (0.113, 0.004), (0.122, 0.070), (0.1255, 0.074), (0.1255, 0.082), (0.123, 0.086), (0.140, 0.205), (0.1445, 0.208), (0.1465, 0.214), (0.1445, 0.220), (0.139, 0.219), (0.134, 0.170)], (0, 0, 0), "tin", seg=28, tint=zinc)
        with bent(lambda v: Vector((v.x, v.y + 0.0016 * math.cos(math.hypot(v.x, v.z) * 210) * math.exp(-math.hypot(v.x, v.z) * 16), v.z))):
            M.lathe([(0.1355, 0.0), (0.118, 0.0), (0.100, 0.0), (0.082, 0.0), (0.064, 0.0), (0.048, 0.0), (0.032, 0.0), (0.016, 0.0), (0, 0.0)], (0, 0.178, 0), "white_gloss", seg=24, tint=["#1d7f8c", "#2a9ba4", "#2a9ba4", "#39adb2", "#39adb2", "#4bbdbd", "#4bbdbd", "#6ccfca", "#8fdcd4"])
        for sx in (-1, 1):
            M.lathe([(0.017, 0), (0.015, 0.006), (0, 0.007)], (sx * 0.142, 0.196, 0), "tin", rot=(0, 0, -sx * 90), seg=9, tint=zinc)
        M.tube([(-0.150, 0.198, 0), (-0.140, 0.200, 0.070), (-0.080, 0.170, 0.140), (0, 0.150, 0.166), (0.080, 0.170, 0.140), (0.140, 0.200, 0.070), (0.150, 0.198, 0)], 0.0036, "tin", seg=6, smooth_path=3, tint=zinc)
        limb([(-0.032, 0.153, 0.163), (0, 0.150, 0.167), (0.032, 0.153, 0.163)], [0.008, 0.0105, 0.008], "pine", seg=8, n=2, tint="#a8703e")
        # paper boat, yesterday's news
        with M.part("boat", origin=(-0.045, 0.178, 0.030)):
            with M.at((-0.045, 0.177, 0.030), (0, 38, 3)):
                u0, v0, u1, v1 = atlas("news", (0.0, 0.0, 0.42, 0.40))
                v = [(-0.056, 0.036, 0), (0.056, 0.036, 0), (0, 0.012, 0.021), (0, 0.012, -0.021), (-0.032, 0.0, 0), (0.032, 0.0, 0), (0, 0.056, 0), (-0.018, 0.012, 0.012), (0.018, 0.012, 0.012), (0.018, 0.012, -0.012), (-0.018, 0.012, -0.012), (0, 0.030, 0.021), (0, 0.030, -0.021)]
                f = [(0, 4, 11), (4, 5, 11), (5, 1, 11), (4, 0, 12), (5, 4, 12), (1, 5, 12), (0, 11, 12), (11, 1, 12), (7, 8, 6), (8, 9, 6), (9, 10, 6), (10, 7, 6)]
                uv = lambda q: (u0 + (u1 - u0) * (v[q][0] + 0.056) / 0.112, v0 + (v1 - v0) * (v[q][1] + v[q][2] + 0.021) / 0.09)
                M.mesh(v, f, "workshop_papers", uvs=[[uv(q) for q in t] for t in f])
                M.cyl(0.0011, 0.05, (0, 0.076, 0), "pine", seg=5)
                M.mesh([(0.001, 0.100, 0), (0.030, 0.091, 0.003), (0.001, 0.082, 0), (0.001, 0.0825, -0.0008), (0.030, 0.0905, 0.0022), (0.001, 0.0995, -0.0008)], [(0, 2, 1), (5, 4, 3)], "white_gloss", tint="#c9301c")
        M.anchor("bucket", (0, 0.178, 0), drop_from=round(F + H - 0.03, 2))
    # where it comes from: a stain with a tide line, and the next drop
    with M.at((x, H - 0.0145, z), (180, 0, 0)):
        blob((0, 0.001, 0), 0.20, "wet", tint="#9a7a5a", lift=0.0010, n=22, rough=0.5)
        blob((0.015, 0.0022, 0.01), 0.125, "wet", tint="#5f4630", lift=0.0010, n=18, rough=0.5)
    with M.part("drip", origin=(x, H - 0.017, z)):
        limb([(x, H - 0.017, z), (x, H - 0.026, z), (x, H - 0.040, z), (x, H - 0.052, z), (x, H - 0.058, z)], [0.004, 0.006, 0.0115, 0.0115, 0.002], "white_gloss", seg=10, n=3, tint="#8fe0da", up=(0, 0, 1))
    for dx, dz, r in ((0.17, 0.08, 0.030), (0.19, -0.05, 0.014), (-0.18, 0.06, 0.018), (0.02, 0.21, 0.024), (-0.07, 0.20, 0.010)):
        blob((x + dx, 0.0020, z + dz), r, "wet", lift=0.0012, n=11)


def clock():
    """Five already, and dark. The pendulum is a part of its own."""
    with M.at((-2.205, 1.865, -2.195)):
        body = [(-0.115, -0.150), (0.115, -0.150), (0.115, 0.085), (0.135, 0.085), (0.0, 0.205), (-0.135, 0.085), (-0.115, 0.085)]
        cut(body, 0.070, (0, 0, 0.036), "white_gloss", bevel=0.006, tint="#4f8a86", back=False)
        for sg in (-1, 1):
            with M.at((sg * 0.074, 0.152, 0.042), (0, 0, -sg * 41.6)):
                M.box((0.200, 0.014, 0.090), (0, 0, 0), "white_gloss", tint="#a8361f", bevel=0.003)
        M.lathe([(0.098, 0), (0.098, 0.010), (0.088, 0.012), (0.086, 0.006), (0, 0.006)], (0, -0.010, 0.071), "white_gloss", rot=(90, 0, 0), seg=28, tint=["#b98a3c"] * 3 + [CREAM] * 2)
        for k in range(12):
            a = math.radians(k * 30)
            M.quad((0.0050 if k % 3 == 0 else 0.0028, 0.016 if k % 3 == 0 else 0.011), (0.070 * math.sin(a), -0.010 + 0.070 * math.cos(a), 0.0782), "black_gloss", rot=(0, 0, -k * 30))
        for ang, L, w in ((152, 0.044, 0.0058), (26, 0.064, 0.0040)):
            with M.at((0, -0.010, 0.0800 + (0.001 if L > 0.05 else 0)), (0, 0, -ang)):
                M.quad((w, L), (0, L * 0.42, 0), "black_gloss")
        M.ball(0.0050, (0, -0.010, 0.081), "brass", seg=8, rings=5)
        for x, y, r, c in ((0, 0.128, 0.020, "#c4372a"), (0, 0.128, 0.010, "#e5ae2c"), (-0.034, 0.112, 0.009, "#5f8a5a"), (0.034, 0.112, 0.009, "#5f8a5a")):
            dot(r, (x, y, 0.0715 + (0.0012 if r == 0.010 else 0)), "white_gloss", rot=(90, 0, 0), tint=c, seg=9)
        with M.part("pendulum", origin=(0, -0.120, 0.036)):
            M.tube([(0, -0.140, 0.036), (0, -0.330, 0.036)], 0.0024, "brass", seg=6)
            M.lathe([(0, -0.006), (0.024, -0.005), (0.030, 0.0), (0.024, 0.006), (0, 0.008)], (0, -0.345, 0.036), "brass", rot=(90, 0, 0), seg=18)
        for sx, L in ((-0.055, 0.30), (0.055, 0.42)):  # weights are pine cones, naturally
            M.tube([(sx, -0.150, 0.050), (sx, -0.150 - L, 0.050)], 0.0013, "brass", seg=4, caps=False)
            with M.at((sx, -0.150 - L - 0.040, 0.050)):
                for k in range(6):
                    y, r = 0.034 - k * 0.0125, 0.008 + 0.014 * math.sin(math.pi * (k + 1.2) / 7)
                    M.lathe([(r * 1.15, -0.004), (r * 0.4, 0.010)], (0, y, 0), "pine", seg=9, rot=(0, k * 20, 0), tint=["#7a4e2c", "#5a3820"])
                M.ball(0.008, (0, -0.042, 0), "pine", seg=6, rings=4, tint="#5a3820")
        M.anchor("clock", (0, 0, 0.09))


MOUSE = -0.825  # on the far side of the ruler: the boot bench would hide him


def mouse_door():
    """Somebody rents the space behind the skirting board."""
    with M.at((-2.581, 0.0, MOUSE), (0, 90, 0)):
        o, i = arch(0.112, 0.118, 6, 0.004), arch(0.080, 0.100, 6, 0.004)
        plate(o, i, 0.012, (0, 0.002, 0), "white_gloss", tint=CREAM)
        cut(i, 0.002, (0, 0.002, 0.001), "glow", bevel=0, back=False)
        with M.at((-0.042, 0.002, 0.012), (0, -104, 0)):  # the door stands wide open
            cut([(x + 0.040, y) for x, y in arch(0.078, 0.098, 6, 0.004)], 0.005, (0, 0, 0), "white_gloss", bevel=0.0012, tint="#c4372a")
            M.ball(0.0034, (0.066, 0.048, 0.005), "brass", seg=6, rings=4)
        M.box((0.074, 0.004, 0.034), (0.006, 0.003, 0.036), "cloth", tint="#8a6a45", bevel=0.001, skip="b")
        for x, a in ((0.070, -7), (0.079, -4)):  # his skis
            with M.at((x, 0.002, 0.018), (-8, 0, a)):
                ribbon([(0, 0, 0), (0, 0.05, 0.0004), (0, 0.092, 0.001), (0, 0.108, 0.007)], 0.0066, 0.0018, "pine", n=2, tint="#a86a38")
        with M.at((-0.076, 0.094, 0.006)):  # his lamp
            M.tube([(0, 0.010, 0), (0, 0.014, 0.012), (0, 0.006, 0.014)], 0.0012, "iron", seg=4)
            M.ball(0.0062, (0, 0.000, 0.014), "glow", seg=8, rings=6)
        with M.part("mouse", origin=(0.012, 0.004, 0.030)):
            with M.at((0.014, 0.004, 0.044), (0, 18, 0), 1.35):
                g = "#b9b2aa"
                limb([(0, 0.014, -0.026), (0, 0.017, -0.012), (0, 0.016, 0.006), (0, 0.014, 0.020), (0, 0.012, 0.029)], [0.005, 0.0145, 0.0140, 0.0090, 0.0018], "white_gloss", seg=10, n=3, tint=g)
                for sx in (-1, 1):
                    M.lathe([(0, 0.0012), (0.0074, 0.0012), (0.0078, 0.0), (0.0074, -0.0012), (0, -0.0012)], (sx * 0.0082, 0.0305, 0.004), "white_gloss", rot=(80, sx * 20, 0), seg=9, tint=["#e3a9a2"] * 2 + [g] * 3)
                    M.ball(0.0017, (sx * 0.0052, 0.0195, 0.0185), "black_gloss", seg=5, rings=4)
                M.ball(0.0021, (0, 0.0125, 0.0300), "white_gloss", seg=5, rings=4, tint="#e07a78")
                M.tube([(0, 0.010, -0.028), (0.006, 0.006, -0.042), (-0.004, 0.004, -0.054)], 0.0011, "white_gloss", seg=4, tint="#e3a9a2", smooth_path=2)
        M.anchor("mouse", (0.012, 0.02, 0.05), axis=[1, 0, 0], out=0.05)


GULL, GTURN = (-1.930, 1.790, 0.80), -30


def gull():
    """Pull the string and it flies. The two wings are parts of their own."""
    lift = 34  # how high the wings are held at rest
    with M.at(GULL, (-9, GTURN, 11)):
        with M.part("gull", origin=(0, 0, 0)):
            limb([(-0.150, 0.010, 0), (-0.110, 0.004, 0), (-0.030, -0.006, 0), (0.050, 0.0, 0), (0.095, 0.022, 0), (0.125, 0.024, 0)], [0.004, 0.019, 0.036, 0.036, 0.027, 0.010], "white_gloss", seg=12, n=3, flat=0.92, tint="#fffbf0")
            cut([(-0.105, -0.026), (-0.180, -0.050), (-0.187, 0.0), (-0.180, 0.050), (-0.105, 0.026)], 0.006, (0, 0.008, 0), "white_gloss", rot=(90, 0, 0), bevel=0.002, tint="#fffbf0")
            limb([(0.120, 0.022, 0), (0.146, 0.020, 0), (0.164, 0.011, 0)], [0.0090, 0.0076, 0.0015], "white_gloss", seg=7, n=2, tint="#f0a02c")
            for sz in (-1, 1):
                M.ball(0.0048, (0.103, 0.033, sz * 0.0210), "black_gloss", seg=6, rings=4)
            for x in (-0.075, 0.070):
                M.tube([(x, 0.024, 0), (x * 0.55, 0.36, 0)], 0.0011, "cloth", seg=3, caps=False, tint="#e9dcc0")
            M.cyl(0.0060, 0.12, (0, 0.362, 0), "pine", rot=(0, 0, 90), seg=7)
            M.tube([(0, 0.362, 0), (0, 0.480, 0)], 0.0014, "cloth", seg=3, caps=False, tint="#e9dcc0")
            M.tube([(0, -0.032, 0), (0, -0.215, 0)], 0.0013, "cloth", seg=3, caps=False, tint="#e9dcc0")
            M.ball(0.0165, (0, -0.225, 0), "white_gloss", seg=10, rings=7, tint="#c9301c")
        for sz, nm in ((1, "gull_wing_a"), (-1, "gull_wing_b")):
            with M.part(nm, origin=(0, 0.014, sz * 0.026)):
                with M.at((0, 0.014, sz * 0.026), (-lift * sz, 0, 0)):
                    lay = (90, 0, 0)  # the outline's y runs along the wing
                    w = curve([(0.066, 0.0), (0.070, 0.080), (0.054, 0.170), (0.018, 0.236), (-0.026, 0.250), (-0.046, 0.170), (-0.064, 0.080), (-0.070, 0.0)], 2)
                    cut([(p.x, p.y * sz) for p in w], 0.008, (0, 0, 0), "white_gloss", rot=lay, bevel=0.002, tint="#d7dee2")
                    t = curve([(0.019, 0.236), (-0.006, 0.290), (-0.056, 0.330), (-0.040, 0.286), (-0.026, 0.250)], 2)
                    cut([(p.x, p.y * sz) for p in t], 0.008, (0, 0, 0), "white_gloss", rot=lay, bevel=0.002, tint="#3a3f45")
        fwd = [round(math.cos(math.radians(GTURN)), 4), 0, round(-math.sin(math.radians(GTURN)), 4)]
        M.anchor("gull", (0, 0, 0), axis=fwd, degrees=22)


def height_chart():
    """Everyone who lives here has been measured. Some have asked to be
    measured again, with their hat on."""
    z0, w = -0.66, 0.125
    with M.at((-2.6, 0, z0), (0, 90, 0)):
        lo, hi = 0.114, 1.455  # a metre rule stood on end, its numbers lying down
        M.box((w + 0.012, hi - lo, 0.014), (0, (lo + hi) / 2, 0.007), "pine", tint="#d9b588", skip="k", bevel=0.003)
        M.mesh([(w / 2, lo, 0.0152), (w / 2, hi, 0.0152), (-w / 2, hi, 0.0152), (-w / 2, lo, 0.0152)], [(0, 1, 2, 3)], "workshop_rule", jitter=False,
               uvs=[((lo, 0.30), (hi, 0.30), (hi, 0.84), (lo, 0.84))])

        def mark(y, col, shape, size, side=1):
            slab(0.120, 0.0060, 0.0040, (side * 0.045, y, 0.0142), "white_gloss", tint=col, bevel=0.001, grain="x")
            cut([(side * p[0] * size, p[1] * size) for p in shape], 0.007, (side * (0.098 + 0.35 * size), y - 0.5 * size, 0.016), "white_gloss", bevel=0.0018, tint=col, back=False)

        duck_ = [(-0.50, 0.42), (-0.30, 0.08), (0.10, 0.0), (0.34, 0.14), (0.36, 0.42), (0.60, 0.62), (0.40, 0.72), (0.34, 0.92), (0.12, 1.0), (-0.04, 0.84), (0.02, 0.56), (-0.18, 0.48)]
        cat_ = [(-0.34, 0.0), (0.30, 0.0), (0.34, 0.30), (0.20, 0.52), (0.30, 0.70), (0.28, 1.0), (0.14, 0.86), (-0.04, 0.88), (-0.14, 1.02), (-0.20, 0.70), (-0.12, 0.54), (-0.34, 0.34), (-0.52, 0.40), (-0.56, 0.60), (-0.66, 0.56), (-0.60, 0.26)]
        moose_ = [(0.10, 0.0), (0.44, 0.0), (0.40, 0.34), (0.22, 0.52), (0.36, 0.62), (0.58, 0.86), (0.40, 0.82), (0.34, 1.0), (0.24, 0.80), (0.12, 0.98), (0.08, 0.70), (-0.02, 0.60), (-0.12, 0.72), (-0.26, 0.98), (-0.32, 0.78), (-0.48, 0.90), (-0.42, 0.62), (-0.20, 0.50), (-0.52, 0.24), (-0.50, 0.10), (-0.24, 0.16)]
        peg_ = [(-0.24, 0.0), (0.24, 0.0), (0.26, 0.42), (0.12, 0.58), (0.24, 0.72), (0.18, 0.92), (0.0, 1.0), (-0.18, 0.92), (-0.24, 0.72), (-0.12, 0.58), (-0.26, 0.42)]
        mark(0.235, "#e8b22c", duck_, 0.058)
        mark(0.375, "#e08a35", cat_, 0.072, -1)
        mark(1.075, "#c4372a", moose_, 0.105, -1)
        mark(1.215, "#3d6b8d", peg_, 0.085)
        mark(1.345, "#c4372a", ring(0.32, n=9, cy=0.4), 0.045)  # with the bobble
        for y in (0.20, 0.78, 1.38):
            dot(0.0045, (rnd(-0.003, 0.003), y, 0.0160), "iron", rot=(90, 0, 0), seg=6)


# ------------------------------------------------------------------ toys that go


LOOP = 0.285  # the railway round the bucket


def railway():
    """One loop, one train, no timetable. It turns about the bucket."""
    x, z = DRIP
    with M.at((x, 0, z)):
        n = 32
        rows = [(-0.026, 0.0), (-0.026, 0.0105), (-0.0240, 0.012), (-0.0195, 0.012), (-0.0190, 0.0085), (-0.0112, 0.0085), (-0.0107, 0.012), (0.0107, 0.012), (0.0112, 0.0085), (0.0190, 0.0085), (0.0195, 0.012), (0.0240, 0.012), (0.026, 0.0105), (0.026, 0.0)]
        v = [((LOOP + r) * math.sin(2 * math.pi * j / n), y, (LOOP + r) * math.cos(2 * math.pi * j / n)) for r, y in rows for j in range(n)]
        # eight curved pieces of beech, each with its own idea of the colour
        shade = [rnd(0.86, 1.0) for _ in range(8)]
        with crisp(lambda p, i: tuple(c * shade[(i % n) // 4] * (0.45 if i // n in (3, 4, 5, 7, 8, 9) else 1.0) for c in srgb("#f0cd98"))):
            M.mesh(v, [(k * n + j, (k + 1) * n + j, (k + 1) * n + (j + 1) % n, k * n + (j + 1) % n) for k in range(len(rows) - 1) for j in range(n)], "pine")
        for k in range(8):
            with M.at((0, 0, 0), (0, k * 45, 0)):
                M.box((0.0016, 0.0012, 0.046), (0, 0.0122, LOOP), "black_gloss", bevel=0, skip="b", tint="#7a5a38")
        with M.part("train", origin=(0, 0, 0)):
            for a, kind, col in ((0, "loco", "#2f7a55"), (19.5, "tub", "#e0a63e"), (37.5, "tub", "#3d6b8d"), (55.5, "van", "#c4372a")):
                with M.at((0, 0.0085, 0), (0, 30 - a, 0)):  # it waits where it can be seen
                    with M.at((0, 0, LOOP)):  # x is forward
                        M.box((0.076, 0.010, 0.040), (0, 0.022, 0), "white_gloss", tint="#3a3230", bevel=0.002)
                        for sx in (-0.022, 0.022):
                            for sz in (-1, 1):
                                M.lathe([(0.0135, -0.003), (0.0135, 0.0025), (0, 0.0045)], (sx, 0.0135, sz * 0.0150), "white_gloss", rot=(sz * 90, 0, 0), seg=9, tint=["#f0d3a4", "#f0d3a4", "#c9301c"])
                        if kind != "van":
                            M.cyl(0.0028, 0.020, (-0.046, 0.022, 0), "brass", rot=(0, 0, 90), seg=6)
                        if kind == "loco":
                            M.cyl(0.0175, 0.052, (0.012, 0.045, 0), "white_gloss", rot=(0, 0, 90), seg=12, tint=col, bevel=0.003)
                            M.box((0.030, 0.050, 0.038), (-0.024, 0.052, 0), "white_gloss", tint=col, bevel=0.003)
                            M.box((0.042, 0.007, 0.050), (-0.024, 0.080, 0), "white_gloss", tint="#c9301c", bevel=0.003)
                            M.lathe([(0.0055, 0), (0.0050, 0.016), (0.0095, 0.026), (0.0070, 0.027), (0, 0.024)], (0.028, 0.060, 0), "white_gloss", seg=9, tint="#c9301c")
                            M.ball(0.0070, (0.006, 0.063, 0), "brass", seg=8, rings=5)
                            M.ball(0.0055, (0.040, 0.047, 0), "glow", seg=8, rings=5)
                            for sz in (-1, 1):
                                M.quad((0.016, 0.018), (-0.024, 0.060, sz * 0.0196), "glow", rot=(0, 0 if sz > 0 else 180, 0))
                            M.anchor("whistle", (0.028, 0.09, 0))
                        elif kind == "tub":
                            for sz in (-1, 1):
                                M.box((0.074, 0.026, 0.005), (0, 0.039, sz * 0.0175), "white_gloss", tint=col, bevel=0.0015, skip="b")
                            for sx in (-1, 1):
                                M.box((0.005, 0.026, 0.030), (sx * 0.0345, 0.039, 0), "white_gloss", tint=col, bevel=0, skip="bfk")
                            if a < 30:  # shavings for the mouse
                                for _ in range(5):
                                    shaving((rnd(-0.022, 0.022), 0.047, rnd(-0.007, 0.007)), 0.010, 0.008, rnd(1.2, 2.2), seg=8)
                            else:
                                for dx, c in ((-0.021, "#c9301c"), (0.002, "#f4ead4"), (0.023, "#2f7a55")):
                                    M.ball(0.0125, (dx, 0.049, rnd(-0.003, 0.003)), "white_gloss", seg=9, rings=6, tint=c)
                        else:
                            M.box((0.070, 0.040, 0.036), (0, 0.047, 0), "white_gloss", tint=col, bevel=0.003)
                            M.box((0.082, 0.006, 0.047), (0, 0.070, 0), "white_gloss", tint=CREAM, bevel=0.002)
                            for sx in (-0.018, 0.018):
                                for sz in (-1, 1):
                                    M.quad((0.017, 0.016), (sx, 0.051, sz * 0.0186), "glow", rot=(0, 0 if sz > 0 else 180, 0))
        M.anchor("train", (0, 0.05, 0), radius=LOOP, turn="counter-clockwise from above")


def marble_run():
    """On the wall beside the ladder. Let one go at the top; the bell at the
    end is the whole point. The browser gets the marble's way as [x, y, z, t]."""
    r, zc = 0.0150, 0.048
    way = []  # the marble's middle, and when it is there

    def go(p, dt):
        t = (way[-1][1] if way else 0.0) + dt
        way.append((Vector(p), t))

    with M.at((2.6, 0, 0), (0, -90, 0)):  # x is the house's z, z comes out of the wall
        section = [(-0.022, 0), (0.022, 0), (0.022, 0.017), (0.0165, 0.017), (0.009, 0.0085), (0.0, 0.0055), (-0.009, 0.0085), (-0.0165, 0.017), (-0.022, 0.017)]
        sit = 0.0055 + r + 0.001  # how high over the board's underside it rides
        runs = [((-0.500, 2.150), (0.520, 2.078), "#c9301c"), ((0.610, 2.010), (-0.420, 1.936), "#e5ae2c"), ((-0.505, 1.868), (0.300, 1.812), "#2f7a55")]
        x_in = runs[0][0][0] + 0.030  # where it lands on each slope

        def slope(x0, y0, x1, y1, z, col):
            L = math.hypot(x1 - x0, y1 - y0)
            with M.at(((x0 + x1) / 2, (y0 + y1) / 2, z), (0, 90, 0)):
                with crisp(lambda p, i: CREAM if abs(p.x) < 0.0168 and p.y > 0.005 and abs(p.z) < L * 0.4 else col):
                    cut(section, L, (0, 0, 0), "white_gloss", rot=(-math.degrees(math.atan((y1 - y0) / (x1 - x0))), 0, 0), bevel=0.0015)

        def roll(x, x0, y0, x1, y1, z, T, n=8):
            for i in range(n + 1):
                xx = x + (x1 - x) * (i / n) ** 2
                go((xx, y0 + (y1 - y0) * (xx - x0) / (x1 - x0) + sit, z), T / n if i else 0.09 if way else 0)

        for k, ((x0, y0), (x1, y1), col) in enumerate(runs):
            sg = 1 if x1 > x0 else -1
            slope(x0, y0, x1, y1, zc, col)
            for q in (0.12, 0.88):  # pegs in the wall
                px, py = x0 + (x1 - x0) * q, y0 + (y1 - y0) * q - 0.008
                M.cyl(0.0075, 0.078, (px, py, 0.036), "pine", rot=(90, 0, 0), seg=7, tint="#b98a5c", caps=False)
                M.ball(0.0115, (px, py, 0.078), "white_gloss", seg=7, rings=5, tint=col)
            # a block at the low end stops it, and it drops through the gap
            tall = 0.085 if k < 2 else 0.055  # there is a bowl under the last one
            M.box((0.014, tall, 0.046), (x1 + sg * 0.042, y1 + 0.0465 - tall / 2, zc), "white_gloss", tint=col, bevel=0.003)
            roll(x_in, x0, y0, x1, y1, zc, 1.9 * math.sqrt(abs(x1 - x_in)))
            x_in = x1 + sg * 0.0175
            go((x_in, y1 + sit - 0.006, zc), 0.03)
        M.box((0.012, 0.050, 0.046), (runs[0][0][0] - 0.004, runs[0][0][1] + 0.016, zc), "white_gloss", tint="#c9301c", bevel=0.003)
        # a turned bowl: round and round, and out through the hole
        bx, by, bz = 0.385, 1.752, 0.092
        M.lathe([(0.017, -0.040), (0.022, -0.042), (0.050, -0.030), (0.080, -0.004), (0.086, 0.016), (0.083, 0.021), (0.076, 0.016), (0.060, -0.006), (0.036, -0.022), (0.017, -0.030), (0.017, -0.040)], (bx, by, bz), "pine", seg=18, tint=["#c98a4e"] * 5 + ["#efc68e"] * 6)
        M.box((0.016, 0.014, 0.030), (bx, by - 0.012, 0.012), "pine", tint="#b98a5c", bevel=0.002)
        inner = [(0.076, 0.016), (0.060, -0.006), (0.036, -0.022), (0.017, -0.030)]

        def rides(d):
            """How high the marble's middle is when it rolls d from the bowl's."""
            out = []
            for (x0, y0), (x1, y1) in zip(inner, inner[1:]):
                k = (y1 - y0) / (x1 - x0)
                out.append(y0 + k * (d - x0) + (r + 0.0008) * math.sqrt(1 + k * k))
            return max(out)

        m = 40
        for i in range(m + 1):
            f = i / m
            rr, a = 0.058 * (1 - f) ** 0.7 + 0.003, 3.72 + 3.6 * 2 * math.pi * f**1.15
            go((bx + rr * math.cos(a), by + rides(rr), bz + rr * math.sin(a)), 0.05 if i else 0.07)
        # the last slope, the bell, and an old tin to rest in
        ax0, ay0, ax1, ay1 = 0.350, 1.668, 0.640, 1.640
        slope(ax0, ay0, ax1, ay1, bz, "#3d6b8d")
        for px in (ax0 + 0.03, ax1 - 0.03):
            M.cyl(0.0075, 0.110, (px, 1.650, 0.055), "pine", rot=(90, 0, 0), seg=7, tint="#b98a5c", caps=False)
        roll(bx, ax0, ay0, ax1, ay1, bz, 0.85, 5)
        bell = (ax1 + 0.066, ay1 + 0.030, bz)
        M.tube([(bell[0], bell[1] + 0.045, 0.002), (bell[0], bell[1] + 0.052, 0.050), (bell[0], bell[1] + 0.046, bz), (bell[0], bell[1] + 0.030, bz)], 0.0030, "iron", seg=5, smooth_path=2)
        M.lathe([(0.030, -0.030), (0.028, -0.026), (0.020, -0.012), (0.016, 0.010), (0.009, 0.022), (0, 0.025)], bell, "brass", seg=16)
        M.lathe([(0, 0.020), (0.014, 0.008), (0.018, -0.012), (0.030, -0.030)], bell, "brass", seg=16, tint=0.45)
        M.ball(0.0070, (bell[0], bell[1] - 0.026, bz), "brass", seg=7, rings=5)
        go((bell[0] - 0.0345, ay1 + sit - 0.004, bz), 0.06)
        ring_at = way[-1][1]
        cup = (0.658, RAIL + 0.012, bz)
        tin(0.040, 0.072, cup, "t6", "#b9793c", lid=False, turn=10, handle=False, full="#5a4a3c", drip=False)
        go((cup[0], cup[1] + 0.110, bz), 0.07)
        go((cup[0], cup[1] + 0.061 + r, bz), 0.09)
        go((cup[0], cup[1] + 0.085 + r, bz), 0.09)
        go((cup[0], cup[1] + 0.061 + r, bz), 0.09)
        start = way[0][0]
        with M.part("marble", origin=start):
            M.ball(r, start, "white_gloss", seg=12, rings=8, tint="#1f86a8")
        to_house = M._m()
        path = [[*(round(c, 4) for c in to_house @ p), round(t, 2)] for p, t in way]
        M.anchor("marble", start, path=path, bell=round(ring_at, 2))
        M.anchor("bell", bell)


def kite():
    """Hung up for the winter. It has been told about April."""
    wide, high, low, y0, bow = 0.205, 0.170, 0.380, 0.045, 0.048
    edge = 0.016

    def on(x, y, lift=0.0):  # the four panels are flat, stretched from the cross to the corners
        q = y - y0
        return (x, y, bow - (bow - edge) * (abs(x) / wide + (q / high if q > 0 else -q / low)) + lift)

    with M.at((2.6, 0, 0), (0, -90, 0)):  # x is the house's z, z comes out of the wall
        with M.at((1.860, 1.935, 0), (0, 0, -13)):
            corners = [(0, y0 + high), (-wide, y0), (0, y0 - low), (wide, y0)]
            for i, col in enumerate(("#d9543a", CREAM, "#e5ae2c", "#2f8f93")):
                a, b = Vector(corners[i]), Vector(corners[(i + 1) % 4])
                m = (a + b) * 0.48 + Vector((0, y0)) * 0.04  # the hem is drawn in between them
                M.mesh([on(0, y0), on(*a), on(*m), on(*b)], [(0, 1, 2), (0, 2, 3)], "cloth", tint=col)
            for x, y, r, col in ((-0.040, 0.030, 0.0115, None), (0.040, 0.030, 0.0115, None), (-0.074, 0.004, 0.015, "#ef8f7c"), (0.074, 0.004, 0.015, "#ef8f7c")):
                ring_ = [on(x + r * math.cos(k * math.pi / 4), y + r * math.sin(k * math.pi / 4), 0.0016) for k in range(8)]
                M.mesh(ring_, [tuple(range(8))], "white_gloss" if col else "black_gloss", tint=col)
            M.cyl(0.0042, 0.030, (0, y0 + high - 0.010, 0.012), "iron", rot=(90, 0, 0), seg=5)
        # the tail takes the long way down, over the edge of the shelf
        tail = [(1.785, 1.609, 0.015), (1.758, 1.565, 0.045), (1.802, 1.531, 0.085), (1.768, 1.5165, 0.135), (1.756, 1.5140, 0.172), (1.752, 1.450, 0.184), (1.775, 1.360, 0.180), (1.745, 1.260, 0.181), (1.768, 1.165, 0.180)]
        M.tube(tail, 0.0019, "cloth", seg=3, tint=CREAM, smooth_path=2)
        for (x, y, z), a, col in ((tail[1], 30, "#2f8f93"), (tail[5], -8, "#d9543a"), (tail[6], 14, "#e5ae2c"), (tail[7], -12, "#2f8f93"), (tail[8], 8, "#d9543a")):
            with M.at((x, y, z + 0.004), (0, 0, a)):
                M.mesh([(-0.030, 0.013, 0.004), (-0.030, -0.013, 0.004), (0, 0, 0), (0.030, -0.013, 0.004), (0.030, 0.013, 0.004)], [(0, 1, 2), (2, 3, 4)], "cloth", tint=col)


def planes():
    """Paper darts. The best one so far is a part: it can fly round the lamp."""
    def dart(col, belly):
        L, w = 0.135, 0.082
        nose, keel = (0, 0.026, L), (0, -0.016, -L * 0.86)
        for y, sign, c in ((0, 1, col), (-0.0009, -1, belly)):  # paper has two sides
            v = [(p[0], p[1] + y, p[2]) for p in (nose, (-0.005, 0.026, -L), (0.005, 0.026, -L), (-w, 0.036, -L * 0.94), (w, 0.036, -L * 0.94), keel)]
            f = [(0, 1, 3), (0, 4, 2), (0, 5, 1), (0, 2, 5)]
            M.mesh(v, [q[::sign] for q in f], "plaster", tint=c)

    # its nose points along the circle it will fly, and past the moose
    at, yaw = (1.720, 0.0185, 1.930), -111.7
    a = math.radians(yaw)
    with M.part("plane", origin=(at[0], at[1] + 0.02, at[2])):
        with M.at(at, (0, yaw, 9)):
            dart("#fbf3e0", "#d8ccb4")
    M.anchor("plane", (at[0], at[1] + 0.02, at[2]), nose=[round(math.sin(a), 3), 0, round(math.cos(a), 3)], around=[PEND.x, round(F + 1.72, 2), PEND.z], radius=1.1)
    with M.at((JOISTS[5] - 0.155, 2.170, 1.180), (-12, 76, 24)):  # this one flew too well
        dart("#fff8e6", "#f6e9cc")
    with M.at((-0.560, 0.0185, 1.560), (0, 64, -9)):
        dart("#5b87c4", "#3d6296")


def yarn():
    """The hat had a sister. She got away under the chair."""
    red = "#c4372a"
    with M.at((-0.180, 0.0145, 0.880)):
        with M.part("yarn", origin=(0, 0.045, 0)):
            M.ball(0.045, (0, 0.045, 0), "cloth", seg=14, rings=9, tint=red)
            for k in range(6):
                with M.at((0, 0.045, 0), (rnd(0, 180), rnd(0, 180), rnd(0, 90))):
                    M.tube([(0.0452 * math.cos(q), rnd(-0.001, 0.001), 0.0452 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 12)], 0.0030, "cloth", seg=3, caps=False, tint=mixc(red, "#e8705c", R.random() * 0.6))
        M.anchor("yarn", (0, 0.045, 0))
    pts = [(-0.180, 0.018, 0.918), (-0.245, 0.0185, 0.940), (-0.330, 0.0185, 0.850), (-0.300, 0.0185, 0.700), (-0.420, 0.0185, 0.610), (-0.560, 0.0185, 0.660), (-0.640, 0.0190, 0.560), (-0.600, 0.0190, 0.450)]
    M.tube(pts, 0.0026, "cloth", seg=4, tint=red, smooth_path=3)
    with M.at((-0.600, 0.019, 0.425), (0, 28, 0)):  # one row more, then bed
        M.sheet(lambda s, t: ((s - 0.5) * 0.105, 0.006 + 0.010 * math.sin(s * 5 + t * 3), (0.5 - t) * 0.085), 6, 5, "workshop_knit", uv=lambda s, t: (s * 6 / 8, t * 5 / 8), tint=red)
        for a, x in ((-62, 0.010), (40, -0.012)):
            with M.at((x, 0.020, -0.040), (0, a, 6 if a > 0 else -4)):
                M.tube([(-0.105, 0, 0), (0.095, 0, 0), (0.110, 0, 0)], [0.0026, 0.0026, 0.0004], "pine", seg=5, tint="#f0cd98")
                M.ball(0.0065, (-0.107, 0, 0), "white_gloss", seg=7, rings=5, tint="#e5ae2c")


def crumbs():
    """Paint that missed, and the anchor for whoever just looks around."""
    for x, z, r, col in ((0.12, -0.92, 0.016, MUSTARD), (0.20, -0.84, 0.007, MUSTARD), (0.72, -0.95, 0.011, "#a8361f"), (0.86, -0.78, 0.006, "#2fa3a8"), (0.55, -0.62, 0.009, CREAM), (0.98, -0.55, 0.013, "#2fa3a8"), (-0.05, -0.55, 0.006, "#a8361f"), (1.02, 0.55, 0.012, "#cf3a20"), (0.88, 0.70, 0.006, "#cf3a20"), (1.75, 0.42, 0.010, "#3f8a5c"), (1.98, 1.35, 0.015, CREAM), (0.25, 1.95, 0.007, "#e0a63e")):
        blob((x, 0.0022, z), r, "white_gloss", tint=col, lift=0.0012, n=9)
    M.anchor("focus", (0, 1.15, 0))


def lights():
    # a candle's worth inside the model
    M.light("lamp", (MODEL[0] + 0.12, MODEL[1] + 0.40, MODEL[2] + 0.10), watts=0.5, color="#ffd9a0", radius=0.012)
    M.light("lamp", (MODEL[0] + 0.07, MODEL[1] + 0.135, MODEL[2] + 0.02), watts=0.22, color="#ffcf8a", radius=0.006)
    M.light("lamp", (PEND.x, RIM - 0.045, PEND.z), watts=125, color="#ffd9b0", radius=0.05)
    M.light("lamp", (PEND.x, RIM + 0.215, PEND.z), watts=9, color="#ffd9b0", radius=0.03)  # what escapes past the socket
    d = (LAMP_AIM - LAMP_HEAD).normalized()
    M.light("lamp", LAMP_HEAD + d * 0.175, watts=26, color="#ffe2bc", radius=0.028)
    M.light("lamp", (1.465, WIN[1] - WIN[3] / 2 + 0.17, -2.04), watts=3.5, color="#ffc277", radius=0.03)
    M.light("lamp", (-1.885, 0.095, 1.50), watts=9, color="#ffb765", radius=0.012)
    M.light("lamp", (-2.515, 0.055, MOUSE), watts=0.16, color="#ffc277", radius=0.008)
    # another climate, falling through the hatch
    M.light("lamp", (2.08, H - 0.07, -1.42), watts=7, color="#7fe6dc", radius=0.05)
    M.light("aux", (-1.5, 0.50, -1.13), watts=45, color="#ff8a3c", radius=0.05)
    # the night comes in through the panes, just enough to turn the sill blue
    M.light("lamp", (WIN[0], WIN[1] + 0.1, -2.02), watts=9, color="#7fb2ff", kind="AREA", size=(0.7, 0.7), look=(WIN[0], WIN[1], -2.3))
    # and what any stage has: a row of soft light above the opening, so that
    # whoever stands with his back to the lamp still has a face
    M.light("lamp", (-0.5, H - 0.10, 2.12), watts=26, color="#ffe3c4", kind="AREA", size=(3.8, 0.25), look=(-0.7, 0.45, 0.0))


def in_the_wall():
    # the head of the window is lower at its ends than the hole in the boards is
    # high. What shows there is the dark inside of the wall, not the evening.
    x, y, w, h = WIN
    with M.part("in_the_wall", baked=False):
        M.quad((w + 0.06, 0.14), (x, y + h / 2 + 0.07, -2.2135), "pine_dark", tint="#2a1a10")


ORDER = [floor, lining, chimney, stove, firewood, drying_line, for_fun, bench, on_the_bench, under_the_bench, maker, model, tool_wall, toy_shelf, pinned, window, bench_lamp, pendant, hooks, came_in, rocking_chair, rug, yarn, shelves, marble_run, ladder, moose, leak, railway, clock, height_chart, mouse_door, gull, crumbs, kite, planes, lights, in_the_wall]

with M.at((0, F, 0)):
    only = os.environ.get("ONLY", "").split(",")
    for make in ORDER:
        if only == [""] or make.__name__ in only:
            before = sum(len(f) - 2 for p in M.parts.values() for f in p.faces)
            making = make.__name__
            make()
            if "COUNT" in os.environ:
                print(f"  {make.__name__:16}{sum(len(f) - 2 for p in M.parts.values() for f in p.faces) - before:7} triangles")
M.finish()
