"""
The workshop, ground floor: where the maker of all this works in the evenings.

It is also the site's About room, so it says one thing: somebody builds these
things because it is fun. The stories, from left to right: he was out barefoot
in the grass a moment ago (wet feet over the floor, his boots stand in the rack
with a flower in one of them), the fire is lit for the coffee and the glue, the
cat has the chair and the chair has the sun, and he stands at the bench in a
newspaper hat, painting a model of this very house. In the model's own workshop
stands a smaller model. The windows are open and the garden looks in; by the
low one at the side the last sun comes in over the whole floor. The wave
upstairs leaks through the ceiling into a bucket; a paper boat has moved in and
a railway runs round it. The rocking moose is half painted (the flower on its
back is still a pencil drawing). The finished ducks are sneaking up the ladder
to the beach, with the hammer that is missing from the tool wall, and ants are
on their way out with the bite that is missing from his strawberry.

What a visitor can set going is a part of its own, with an anchor that says
how it moves: chair, cat, moose, train, marble, plane, mouse, gull, yarn, boat,
drip, pendulum, lamp, and the maker's head and arm.

Measures: inside the big `with` at the bottom the floor is y = 0, the ceiling
2.30, x -2.6 .. 2.6 and z -2.2 .. 2.2. The pictures come from workshop_art.py.
What grew outdoors is life size in here too: a daisy is as wide as the window.
To look at one thing at a time: ONLY=stove,cat python .../workshop.py --preview
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
from mathutils import noise
import pegs
import plants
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
# stuffs that repeat
M.material("workshop_birch", c="workshop_birch", n="plaster", rough=0.95, tile=(0.34, 0.34))
M.material("workshop_rule", c="workshop_rule", n="gloss", rough=1.5, tile=(1.0, 0.25))
# scrubbed floorboards and new wood, the floor where it is wet, and things that glow
M.material("pale_pine", c="boards", n="boards", color="#f0d2a4", rough=0.95)
M.material("wet", c="boards", n="gloss", color="#b5a180", rough=0.22)
M.material("fire", color="#ff8a3a", emit="#ff6a16", gain=1.7)
M.material("ember", color="#b03010", emit="#ff4210", gain=2.4)
M.material("flame", color="#ffd890", emit="#ffac34", gain=2.4)
M.material("dial", color="#ffcf7a", emit="#ffae45", gain=2.6)
M.material("glow", color="#ffe0a0", emit="#ffb055", gain=2.2, wake=True)

GREEN = "#98b19c"
# what is in the tins, by the names on their labels
PAINT = dict(t0="#5aa7c9", t1="#e6a935", t2="#2fa3a8", t3="#8a9f4e", t4="#efe8d8", t5="#2a4674", t6="#b9793c", t7="#d98a86", t8="#a8361f")
HONEY = "#f5f3d8"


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
CARE = dict(lining=0.72, floor=0.9, chimney=0.75, shelves=1.1, stove=1.25, firewood=1.15, drying_line=1.5, for_fun=1.3, on_the_bench=1.7,
            maker=1.8, model=1.7, the_name=1.4, tool_wall=1.35, toy_shelf=1.7, pinned=1.2, window=1.2, wasp_trap=1.6, bench_lamp=1.5,
            pendant=1.4, hooks=1.2, boots=1.5, came_in=1.35, timber=1.4, out_of_the_bucket=1.2, rocking_chair=1.35, yarn=1.8,
            marble_run=1.6, moose=1.4, leak=1.4, railway=2.2, station=2.2, clock=1.5, height_chart=1.3, wall_chart=1.3, mouse_door=2.2, gull=1.5, ants=2.0, crumbs=1.5)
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
    out until it is `least` pixels across, and the map is packed again. A leaf
    has no place in the map (the browser lights it) and is left out of this."""
    thin = {}
    for o in (o for o in M.objects if o["baked"]):
        me = o.data
        thin[o.name] = np.array(M._thin(o))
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
        me.polygons.foreach_set("hide", thin[o.name])
        me.update()
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="FRACTION", margin=1.6 / M.res, shape_method="AABB")
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in (o for o in M.objects if o["baked"] and thin[o.name].any()):
        me = o.data
        for some in (me.polygons, me.edges, me.vertices):
            some.foreach_set("hide", np.zeros(len(some), bool))
        uv = np.empty(len(me.loops) * 2, np.float32)
        me.uv_layers["Light"].uv.foreach_get("vector", uv)
        uv.reshape(-1, 2)[np.repeat(thin[o.name], [q.loop_total for q in me.polygons])] = 0
        me.uv_layers["Light"].uv.foreach_set("vector", uv)


share_out()


WIN = (1.17, 1.47, 0.90, 0.90)  # the window over the bench: middle x, middle y, width, height
NEXT = (2.09, 1.47, 0.60, 0.90)  # its neighbour, behind the ladder
SIDE = (-0.90, 0.80, 1.00, 1.24)  # the one in the right wall: middle z, middle y, width, height
DAISY = (0.905, 1.700, -2.545)  # the face that looks in at the first one
CLOVER = (1.945, 1.420, -2.660)  # and the head in the second
# Where the sun has to come: the axis that goes through the opening, where that is,
# and from .. to along it and in height, in the house.
SUNNY = [(k, wall, (m - w / 2, m + w / 2), (F + y - h / 2, F + y + h / 2)) for k, wall, (m, y, w, h) in
         ((2, -2.2, WIN), (2, -2.2, NEXT), (0, 2.6, SIDE), (2, DAISY[2], (*DAISY[:2], 0.90, 0.90)), (2, CLOVER[2], (*CLOVER[:2], 0.70, 0.90)))]


def let_the_sun_in():
    """The shell has its boards where my windows are, and behind the house the
    grass stands as high as a storey. So in the bake everything of the others'
    that is on the way from the sun to one of my windows, or to the daisy and
    the clover in them, steps aside. What does throw a shadow on this floor is
    what I put outside the window myself."""
    ask = M.company

    def company(names):
        ask(names)
        bpy.context.view_layer.update()
        sun = np.array(SUN)
        for o in list(M.others):
            me = o.data
            co, at, n = np.empty(len(me.vertices) * 3, np.float32), np.empty(len(me.loops), np.int32), np.empty(len(me.polygons), np.int32)
            me.vertices.foreach_get("co", co)
            me.loops.foreach_get("vertex_index", at)
            me.polygons.foreach_get("loop_total", n)
            if not len(n):
                continue
            W = np.array(o.matrix_world)
            p = (co.reshape(-1, 3) @ W[:3, :3].T + W[:3, 3])[:, (0, 2, 1)] * (1, 1, -1)
            first, hit = np.concatenate([[0], np.cumsum(n)[:-1]]), np.zeros(len(n), bool)
            least, most = (lambda q: np.minimum.reduceat(q[at], first)), (lambda q: np.maximum.reduceat(q[at], first))
            for axis, wall, (a0, a1), (y0, y1) in SUNNY:
                far = (wall - p[:, axis]) / sun[axis]  # how much further the light goes before it is in
                q = p + far[:, None] * sun
                a = q[:, 2 - axis]
                hit |= (most(far) > 0.02) & (most(a) > a0) & (least(a) < a1) & (most(q[:, 1]) > y0) & (least(q[:, 1]) < y1)
            if hit.any():
                b = bmesh.new()
                b.from_mesh(me)
                b.faces.ensure_lookup_table()
                bmesh.ops.delete(b, geom=[b.faces[i] for i in np.nonzero(hit)[0]], context="FACES_ONLY")
                b.to_mesh(me)
                b.free()

    M.company = company


let_the_sun_in()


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
    """A flat strip bent along a line: straps, runners, splint."""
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


def paper(name, w, at, rot=(0, 0, 0), curl=0.012, pin="#e0664a", mat="workshop_papers", h=None, uv=None, tint=None, nx=3, ny=4):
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
    # wide boards running in from the front, scrubbed pale, each one its own shade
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
                    uv.append([(ou + v[c][0] / 0.6, ov + v[c][2] / 1.2) for c in f[-1]])
            M.mesh(v, f, "pale_pine", uvs=uv, tint=t)
            for zz in {round(z0 + 0.05, 2), round(z1 - 0.05, 2)} | {round(q, 2) for q in (-1.2, 0.1, 1.4) if z0 + 0.15 < q < z1 - 0.15}:
                for sx in (0.2, 0.8)[R.randint(0, 1) :: 2] if -1.1 < zz < 1.3 else (0.2, 0.8):
                    dot(0.0048, (x0 + (x1 - x0) * sx + rnd(-0.004, 0.004), dy + 0.0013, zz + rnd(-0.006, 0.006)), "iron", seg=5)
    # the cut edge of the slab: a folding rule, brass hinges at every metre
    M.box((5.32, 0.03, 0.05), (0, -0.017, 2.172), "pale_pine", tint="#c8b08a", skip="tkb", bevel=0.003)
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
    holes = [(x - w / 2, x + w / 2, y - h / 2, y + h / 2) for x, y, w, h in (WIN, NEXT)] + [(-1.88, -1.12, 0, H)]  # (the last: the chimney)
    beside = (SIDE[0] - SIDE[2] / 2, SIDE[0] + SIDE[2] / 2, SIDE[1] - SIDE[3] / 2, SIDE[1] + SIDE[3] / 2)
    top = H - 0.015
    for lo, hi, mat, tint, wd in ((0.0, RAIL, "white_wood", GREEN, 0.137), (RAIL, top, "pine", HONEY, 0.131)):
        planks(-2.6, 2.6, lo, hi, lambda u, v, d: (u, v, -2.2 + d), mat, wd, tint, holes=holes)
        planks(-2.2, 2.2, lo, hi, lambda u, v, d: (-2.6 + d, v, u), mat, wd, tint, flip=True)
        planks(-2.2, 2.2, lo, hi, lambda u, v, d: (2.6 - d, v, u), mat, wd, tint, holes=[beside])
    dark = "#6b8875"
    # skirting
    for x0, x1 in ((-2.6, -1.9), (-1.1, 2.6)):
        M.box((x1 - x0, 0.11, 0.018), ((x0 + x1) / 2, 0.055, -2.191), "white_wood", tint=dark, skip="kb")
    for sx in (-1, 1):
        M.box((0.018, 0.11, 4.4), (sx * 2.591, 0.055, 0), "white_wood", tint=dark, skip="b")
        # the lining's own edge, closed toward the viewer, a hair proud of the boards
        M.box((0.0625, H, 0.05), (sx * 2.62875, H / 2, 2.175), "white_wood", tint=dark, skip="tbk", bevel=0.006)
        M.box((0.03, RAIL, 0.03), (sx * 2.585, RAIL / 2, -2.185), "white_wood", tint=dark, skip="tbk")
        M.box((0.03, H - RAIL, 0.03), (sx * 2.585, (RAIL + H) / 2, -2.185), "pine", tint="#d9c29a", skip="tbk")
    # the shelf rail
    rail = dict(tint="#c9a37a", bevel=0.005)
    for x0, x1 in ((-2.6, -2.300), (-2.110, -1.9)):  # it lets the clock's pendulum through
        M.box((x1 - x0, 0.024, 0.12), ((x0 + x1) / 2, RAIL, -2.14), "pine", **rail)
    M.box((0.12, 0.024, 4.38), (-2.54, RAIL, 0), "pine", **rail)
    M.box((0.17, 0.024, 4.38), (2.515, RAIL, 0), "pine", **rail)
    br = [(0, 0), (0.085, 0), (0.084, -0.018), (0.066, -0.036), (0.040, -0.044), (0.026, -0.062), (0.020, -0.098), (0.012, -0.116), (0, -0.120)]
    for z in (-1.9, -0.95, 0.1, 1.15, 2.05):
        cut(br, 0.02, (-2.6, RAIL - 0.012, z), "pine", tint="#b98f64")
    for z in (-2.0, -1.56, -0.285, 0.43, 1.24, 2.05):
        cut(br, 0.02, (2.6, RAIL - 0.012, z), "pine", rot=(0, 180, 0), tint="#b98f64")
    # ceiling and joists
    planks(-2.6, 2.6, -2.2, 2.2, lambda u, v, d: (u, top - d, v), "pine", 0.15, "#ecdfb8", holes=[HATCH], lengths=2.6, vary=0.1)
    M.mesh([(-2.6, H, 2.2), (2.6, H, 2.2), (2.6, H - 0.013, 2.2), (-2.6, H - 0.013, 2.2)], [(3, 2, 1, 0)], "pine", tint="#dcb486", grain="x")
    for x in JOISTS:
        M.box((0.075, 0.118, 4.4), (x, top - 0.059, 0), "pine", tint="#d0b184", skip="tk", bevel=0.009, vary=0.08, sawn="#f0b67c")
    for z in HATCH[2:]:
        M.box((0.70, 0.112, 0.05), (2.08, top - 0.056, z), "pine", tint="#d0b184", skip="tlr", bevel=0.006)


# ================================================================== the fire


def chimney():
    n = 30
    ch = H / n
    reds = ("#a86a4e", "#96523a", "#b97a5a", "#8c4a36")

    def clay(x, y):
        """Limewashed every other summer. It wears off at the corners, by the
        stove, and wherever somebody always puts a hand."""
        soot = 1 - 0.52 * math.exp(-(((x + 1.5) / 0.22) ** 2) - ((y - 1.10) / 0.48) ** 2)
        worn = 0.10 + 1.5 * max(0.0, noise.noise((x * 2.9, y * 2.3, 5.5)) + 0.16 * (abs(x + 1.5) > 0.33) + 0.14 * (y < 0.55) - 0.14)
        k = rnd(0.93, 1.04) * soot
        lime = mixc("#f1e7d3", R.choice(reds), min(0.9, worn * rnd(0.3, 1.6)))
        return tuple(c * k for c in lime), tuple(c * soot for c in mixc("#bba98b", lime, 0.35))

    def brick(a, b, y, out, tones, turn=0, corner=0):
        """A brick from a to b along the wall, and its half of every joint round
        it, in one piece. (Mortar that goes on under the bricks lies in the dark,
        and a light map draws that dark along every joint.) corner: the end
        where it goes round the corner of the chimney, -1 or 1."""
        x, h, s = (b - a) / 2, ch / 2, 0.0075
        lo, hi = -x - out if corner < 0 else -x + s, x + out if corner > 0 else x - s
        v = [(-x, -h, 0), (x, -h, 0), (x, h, 0), (-x, h, 0), (lo, -h + s, out), (hi, -h + s, out), (hi, h - s, out), (lo, h - s, out)]
        f = [(4, 5, 6, 7)] + [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4) if i != {1: 1, -1: 3}.get(corner)]
        mid = (a + b) / 2
        with M.at((mid, y, -1.758) if not turn else (-1.5 + math.copysign(0.395, turn), y, -mid if turn > 0 else mid), (0, turn, 0)):
            M.mesh(v, f, "plaster", tint=[tones[1]] * 4 + [tones[0]] * 4)

    for i in range(n):
        y = (i + 0.5) * ch
        odd = i % 2
        xs = [-1.895, -1.6333, -1.3667, -1.105] if odd else [-1.895, -1.7667, -1.5, -1.2333, -1.105]
        row = [(clay((p + q) / 2, y), 0.010 + rnd(0, 0.003)) for p, q in zip(xs, xs[1:])]
        for k, ((p, q), (t, out)) in enumerate(zip(zip(xs, xs[1:]), row)):
            brick(p, q, y, out, t, corner=-1 if k == 0 else 1 if k == len(row) - 1 else 0)
        # round the corners: the same brick shows its end or its side
        z = 1.873 if odd else 2.003
        for turn, x, (t, out) in ((90, -1.1, row[-1]), (-90, -1.9, row[0])):
            m = math.copysign(1, turn)
            brick(*sorted((m * 1.758, m * z)), y, out, t, turn, -m)
            brick(*sorted((m * z, m * 2.2)), y, 0.010 + rnd(0, 0.003), clay(x, y), turn)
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
            if sx < 0:
                continue
            with M.at((sx * (w / 2 + 0.003), 0.457, 0), (0, sx * 90, 0)):  # a cast sun on the side one sees
                M.lathe([(0.042, 0.0), (0.034, 0.006), (0, 0.007)], (0, 0, 0), iron, rot=(90, 0, 0), seg=14)
                for k in range(12):
                    with M.at((0, 0, 0), (0, 0, k * 30)):
                        M.box((0.009, 0.045 if k % 2 else 0.03, 0.008), (0, 0.078 if k % 2 else 0.07, 0.003), iron, bevel=0, skip="kb")
        z0 = d / 2 - 0.03
        M.box((w - 0.04, 0.155, 0.05), (0, 0.278, z0), iron, skip="kb", bevel=0.003)
        M.box((w - 0.04, 0.125, 0.05), (0, 0.65, z0), iron, skip="kt", bevel=0.003)
        for sx in (-1, 1):
            M.box((0.095, 0.24, 0.05), (sx * 0.165, 0.47, z0), iron, skip="ktb", bevel=0.003)
        # inside: the fire, two logs burnt half through, embers
        M.quad((0.25, 0.235), (0, 0.47, z0 - 0.024), "black_gloss", tint="#5a2c18")
        with M.part("fire", origin=(0, 0.36, z0 - 0.02)):
            for x, h_, w_, lean, dz, mat in ((-0.088, 0.105, 0.060, 0.016, 0.000, "fire"), (-0.046, 0.185, 0.074, -0.012, 0.003, "fire"), (0.004, 0.150, 0.066, 0.018, 0.000, "fire"), (0.046, 0.200, 0.078, 0.014, 0.003, "fire"), (0.088, 0.120, 0.060, -0.018, 0.000, "fire"),
                                             (-0.050, 0.104, 0.038, -0.008, 0.006, "flame"), (0.002, 0.074, 0.032, 0.010, 0.005, "flame"), (0.044, 0.118, 0.042, 0.010, 0.006, "flame")):
                M.sheet(lambda s, t: (x + (s - 0.5) * w_ * (1 - t) ** 0.8 * (1 + 0.5 * math.sin(math.pi * t)) + lean * math.sin(t * 4.2), 0.356 + h_ * t, z0 - 0.021 + dz), 1, 5, mat)
        for x, y, r, a in ((-0.03, 0.378, 0.020, 4), (0.035, 0.40, 0.017, -9)):
            M.cyl(r, 0.20, (x, y, z0 + 0.006), "black_gloss", rot=(0, 0, 90 + a), seg=9)
        for _ in range(8):
            M.ball(rnd(0.010, 0.018), (rnd(-0.1, 0.1), rnd(0.358, 0.372), z0 + rnd(0.0, 0.016)), "ember", seg=6, rings=3)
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


def brush_tool(at, rot, L, col="#b5562f", w=0.012, hair="#e9d2a6", dip=None, seg=6):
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
        match((-0.03, 0.03, 0.015), (-5, 20, 11))  # and something to light them with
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


def match(at, rot, L=0.78, head="#8a4a34"):
    """A real match. In here it is a beam."""
    with M.at(at, rot):
        M.box((0.040, L, 0.040), (0, L / 2, 0), "raw_timber", bevel=0.004, skip="b", tint="#f2dcb6")
        M.lathe([(0.021, L - 0.075), (0.031, L - 0.055), (0.033, L - 0.010), (0.024, L + 0.016), (0, L + 0.024)], (0, 0, 0), "plaster", seg=10, tint=[mixc(head, "#f2dcb6", 0.5)] + [head] * 4)


def hung(at, rot, w, h, paint, hem=lambda s: 1.0, nu=14, nv=4, wave=0.010, flare=0.0):
    """Something washed, hanging by its upper edge. paint(i, j) is the tint of
    strip i, row j from below; hem(s) is how far down it reaches, 1 is all of h."""
    o = rnd(0, 6)
    with M.at(at, rot), crisp(lambda p, i: paint(i % nu, i // nu)):
        M.sheet(lambda s, t: ((s - 0.5) * w * (1 + flare * (1 - t)), -h * hem(s) * (1 - t), wave * math.sin(s * 9 + o) * (1 - 0.7 * t)), nu, nv, "cloth", two_sided=True, thick=0.004)


def trunks(at, rot, k, paint, nu=14):
    """Swimming trunks, k wide, still wet."""
    hung(at, rot, k, k * 0.80, paint, lambda s: 1 - 0.46 * max(0.0, 1 - abs(s - 0.5) / 0.09), nu=nu, wave=k * 0.05, flare=0.16)


def drying_line():
    """They have all been in the bucket: the maker, somebody smaller, and the mouse."""
    y, z = 1.40, -1.700
    sag = lambda x: y - 0.055 * math.sin(math.pi * (x + 1.935) / 0.87)
    M.tube([(x, sag(x), z) for x in (-1.935 + 0.87 * i / 12 for i in range(13))], 0.0028, "cloth", seg=5, tint="#d9cbb0")
    for x in (-1.935, -1.065):
        M.cyl(0.005, 0.07, (x, y, z - 0.018), "iron", rot=(90, 0, 0), seg=6)
    for x, k, a, paint in ((-1.738, 0.250, 2.5, lambda i, j: "#3f86a8" if j == 3 else ("#f6edda", "#5ba6c4")[i % 2]),
                           (-1.338, 0.150, -4, lambda i, j: "#f3ead6" if j == 3 else "#f0b93a"),
                           (-1.180, 0.074, -5, lambda i, j: "#f3ead6" if (i + j) % 2 else "#ef8f92")):
        trunks((x, sag(x) + 0.002, z + 0.004), (0, rnd(-5, 5), a), k, paint, nu=14 if k > 0.2 else 8)
        for sx in (-1, 1):
            px = x + sx * k * 0.40
            M.box((0.008, 0.042, 0.014), (px, sag(px) - 0.004, z + 0.005), "raw_timber", rot=(0, 0, rnd(-7, 7)), bevel=0.002, tint="#e6c590")
    for dx, r in ((-0.07, 0.030), (0.05, 0.045), (0.015, 0.016)):  # what they have dripped on the warm stone
        blob((-1.738 + dx, 0.0508, -1.66 + 0.5 * abs(dx)), r, "wet", tint="#6f6a66", lift=0.0010, n=11)


def for_fun():
    with M.at((-1.5, 1.955, -1.741), (0, 0, -1.6)):
        M.picture((0.50, 0.30), (0, 0, 0.016), "workshop_sign", frame="walnut", border=0.030, depth=0.028)
        M.tube([(-0.17, 0.178, 0.004), (0.004, 0.262, 0.012), (0.17, 0.178, 0.004)], 0.0024, "cloth", seg=4, tint="#cbb68c")
    M.cyl(0.0055, 0.03, (-1.502, 2.216, -1.735), "brass", rot=(90, 0, 0), seg=8)
    M.anchor("sign", (-1.5, 1.955, -1.71))


# ================================================================== the bench

BENCH = 0.88
VISE = 1.46  # where along it the vise sits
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


def tin(r, h, at, name=None, col=None, lid=True, turn=0.0, drip=True, handle=True, full=None):
    """A paint tin. Its label goes half way round; paint has run over the rim."""
    col = col or PAINT.get(name, "#2fa3a8")
    big = r > 0.062
    n = 13 if big else 10
    with M.at(at, (0, turn, 0)):
        M.lathe([(r, 0), (r * 0.975, 0.008), (r * 0.975, h - 0.010), (r * 1.01, h - 0.006), (r * 1.01, h), (r * 0.92, h + 0.001)] + ([] if lid else [(r * 0.90, h * 0.82)]), (0, 0, 0), "tin", seg=n)
        if lid:
            M.lathe([(r * 0.94, 0), (r * 0.91, 0.003)] + ([(r * 0.80, 0.003), (r * 0.78, 0.0003)] if big else []) + [(0, 0.0012)], (0, h, 0), "tin", seg=n, tint=mixc(col, "#ffffff", 0.1))
        else:
            dot(r * 0.91, (0, h * 0.84, 0), "white_gloss", tint=full or col, seg=n)
        if name:
            u0, v0, u1, v1 = atlas(name)
            m, a = 7, math.radians(150)  # (with fewer, the tin's own corners stand out through the paper)
            v = [(r * math.sin(a * (i / m - 0.5)), y, r * math.cos(a * (i / m - 0.5))) for y in (h * 0.13, h * 0.86) for i in range(m + 1)]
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


def wing_case(at, rot, L=0.105, spots=((0.30, 0.10), (0.62, -0.14), (0.78, 0.16))):
    """Half of what a ladybird wears on its back: a red bowl, as long as a shoe
    here. It lies with its hollow down, and its tip toward x."""
    def f(s, t):
        a, x = math.pi * (0.06 + 0.88 * s), -math.cos(math.pi * t)
        w = math.sqrt(max(0.0, 1 - x * x)) ** 0.9
        return (x * L / 2, math.sin(a) * w * L * 0.33, -math.cos(a) * w * L * 0.30 * (1.0 if s < 0.5 else 0.72))

    with M.at(at, rot):
        M.sheet(f, 6, 7, "white_gloss", tint=lambda s, t: "#c42a1c" if 0.02 < s < 0.98 else "#7c1a12", two_sided=True, thick=0.003)
        for u, v in spots:
            p, q, e = Vector(f(0.5 + v, 1 - u)), Vector(f(0.5 + v + 0.02, 1 - u)), Vector(f(0.5 + v, 1 - u - 0.02))
            n = (q - p).cross(e - p).normalized()
            n = n if n.y > 0 else -n
            a = n.orthogonal().normalized()
            b = n.cross(a)
            ring_ = [p + n * 0.0026 + (a * math.cos(k * 1.047) + b * math.sin(k * 1.047)) * L * 0.100 for k in range(6)]
            M.mesh(ring_, [tuple(range(6))], "black_gloss")


def daisy_petal(at, rot, L=0.38, W=0.15, tint="#fdf9ee", droop=0.03, singed=0.0):
    """One petal of a daisy, as long as an arm: two folds along it, and three
    teeth at its end. Its root is at the origin, its tip toward x."""
    def f(s, t):
        q = 2 * s - 1
        w = (0.30 + 0.70 * math.sin(min(1.0, t / 0.62) * math.pi / 2) ** 1.3) * (1 if t < 0.80 else math.sqrt(1 - 0.62 * ((t - 0.80) / 0.20) ** 2))
        teeth = (0.050 * (0.5 - 0.5 * math.cos(3 * math.pi * q)) + 0.050 * q * q) * max(0.0, (t - 0.8) / 0.2)
        fold = 0.0055 * math.cos(3 * math.pi * q) * math.sin(math.pi * min(1.0, 0.1 + t)) ** 0.5
        return L * (t - teeth), 0.055 * W * q * q * 4 - fold - droop * t * t, -q * w * W / 2

    def white(s, t):
        q = 2 * s - 1
        c = mixc(mixc("#dfe3a0", tint, t * 3.5), "#cfcdbd", 0.55 * (0.5 - 0.5 * math.cos(3 * math.pi * q + math.pi)) * (abs(q) < 0.9))
        return mixc(c, "#6b4426", max(0.0, (t - 1 + singed) / max(singed, 1e-6)) * 1.1 - 0.35 * abs(math.sin(q * 5 + 1))) if singed else c

    with M.at(at, rot):
        M.sheet(f, 6, 7, "white_gloss", tint=white, two_sided=True, thick=0.004)


def wild_strawberry(at, rot, r=0.105, bite=None, seeds=70):
    """Life size, so it is as big as a head. It stands on its leaves with its
    tip in the air. bite: the middle and the radius of the mouthful that is gone."""
    form = curve([(0.0, 0.0), (0.62, 0.02), (0.98, 0.42), (0.97, 0.88), (0.76, 1.42), (0.42, 1.90), (0.0, 2.08)], 2)
    O, seg = Vector((0, r * 0.85, 0)), 20

    def skin(a, k):
        i = min(int(k), len(form) - 2)
        p = form[i].lerp(form[i + 1], k - i)
        w = 1 + 0.03 * math.sin(a * 3 + 1) + 0.02 * math.sin(a * 5)
        return Vector((p.x * r * w * math.sin(a), p.y * r, p.x * r * w * math.cos(a)))

    def gone(p):
        """How far out from the middle the berry goes here, and if it is eaten."""
        d = p - O
        far = d.length
        if not bite:
            return p, False
        d.normalize()
        c, rb = Vector(bite[0]) * r - O, bite[1] * r
        b = d.dot(c)
        h = b * b - c.length_squared + rb * rb
        if h <= 0 or b - math.sqrt(h) > far or b + math.sqrt(h) < far:
            return p, False
        return O + d * (b - math.sqrt(h)) * (1 + 0.02 * math.sin(p.x * 700) * math.cos(p.y * 600)), True

    v, tints = [], []
    for k in range(len(form)):
        for j in range(seg):
            p, eaten = gone(skin(2 * math.pi * (j + 0.5 * (k % 2)) / seg, k))
            v.append(p)
            t = k / (len(form) - 1)
            tints.append(mixc("#f8d9c0", "#f2a08a", noise.noise(p * 60) * 0.5 + 0.3) if eaten else mixc("#e65a3c", "#c4160f", t * 3.2))
    f = [(k * seg + j, k * seg + (j + 1) % seg, (k + 1) * seg + (j + 1) % seg, (k + 1) * seg + j) for k in range(len(form) - 1) for j in range(seg)]
    with M.at(at, rot):
        M.mesh(v, f, "white_gloss", tint=[tint_of(t) for t in tints], smooth=True)
        for i in range(seeds):  # its seeds sit on the outside
            a, k = i * 2.39996, 1.6 + (len(form) - 3.4) * ((i + 0.5) / seeds) ** 1.15
            p, eaten = gone(skin(a, k))
            if eaten:
                continue
            n = (skin(a + 0.05, k) - skin(a, k)).cross(skin(a, k + 0.05) - skin(a, k)).normalized()
            s = Vector((0, 1, 0)).cross(n).normalized()
            u = n.cross(s)
            q = [p + s * r * 0.032, p + u * r * 0.055, p - s * r * 0.032, p - u * r * 0.055]
            M.mesh([p + n * r * 0.035] + q, [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1)], "white_gloss", tint="#f0c14c", smooth=True)
        for i in range(6):  # and it is still wearing its collar
            a = i * 1.047 + 0.2
            d, s = Vector((math.sin(a), 0, math.cos(a))), Vector((math.cos(a), 0, -math.sin(a)))
            M.mesh([d * r * 0.3 - s * r * 0.20 + Vector((0, 0.004, 0)), d * r * 0.3 + s * r * 0.20 + Vector((0, 0.004, 0)), d * r * 0.95 + s * r * 0.22 + Vector((0, 0.010, 0)), d * r * 1.35 + Vector((0, 0.004, 0)), d * r * 0.95 - s * r * 0.22 + Vector((0, 0.010, 0))],
                   [(2, 1, 0, 4), (3, 2, 4)], "white_gloss", tint="#86a04a", smooth=True)


def mallet(at, rot, col, L=0.62):
    """A croquet mallet hanging by its head, the handle straight down."""
    wood = "#d9b27e"
    with M.at(at, rot):
        with crisp(lambda p, i: col if 0.050 < abs(p.x) < 0.068 else wood):
            M.lathe([(0, -0.088), (0.030, -0.088), (0.034, -0.083), (0.034, -0.068), (0.034, -0.050), (0.034, 0.050), (0.034, 0.068), (0.034, 0.083), (0.030, 0.088), (0, 0.088)], (0, 0, 0), "white_gloss", rot=(0, 0, 90), seg=11)
        with crisp(lambda p, i: col if L - 0.190 < -p.y < L - 0.150 else wood):
            M.lathe([(0.0075, -L), (0.0105, -L + 0.006), (0.0105, -L + 0.150), (0.0105, -L + 0.190), (0.0090, -L * 0.45), (0.0100, -0.028)], (0, 0, 0), "white_gloss", seg=6)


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
    for col in ("#a8361f", "#e6a935", "#e6a935", "#e6a935", "#2fa3a8", "#2fa3a8", "#f5efe0", "#f5efe0", SKY, SKY, SKY, "#2a4674", "#d98a86", "#d98a86"):
        blob((rnd(0.15, 1.45), BENCH + 0.0028, rnd(-1.76, -1.54)), rnd(0.006, 0.026), "white_gloss", tint=col, lift=0.0016, n=9, arms=rnd(0, 0.8))
    # runs down the front edge
    for x, col, d in ((0.72, "#e6a935", 0.05), (0.755, "#e6a935", 0.026), (0.98, "#2fa3a8", 0.07), (1.12, "#f5efe0", 0.035), (0.20, SKY, 0.045), (1.22, "#d98a86", 0.05)):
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
        # the others, waiting for bodies; one of them is ready for the beach
        for i, (x, y, z, r, yaw, roll) in enumerate(((-0.128, 0.094, -0.050, 0.040, 8, 5), (-0.040, 0.102, -0.058, 0.041, -16, -8), (0.052, 0.092, -0.048, 0.039, 20, 12), (0.136, 0.100, -0.060, 0.040, -8, -5), (-0.085, 0.104, -0.140, 0.039, 4, 18), (0.010, 0.114, -0.146, 0.040, -24, -10), (0.100, 0.106, -0.142, 0.039, 14, 6))):
            face(r, (x, y, z), (-6, yaw, roll), seg=11, rings=7, eyes=1.25)
            if i == 1:
                with M.at((x, y, z), (-6, yaw, roll)):
                    for sx in (-1, 1):
                        M.cyl(0.0125, 0.004, (sx * 0.0145, 0.008, 0.0395), "black_gloss", rot=(90, sx * 18, 0), seg=10)
                        M.tube([(sx * 0.026, 0.009, 0.036), (sx * 0.041, 0.010, 0.006)], 0.0016, "black_gloss", seg=4)
                    M.tube([(-0.005, 0.010, 0.042), (0.005, 0.010, 0.042)], 0.0016, "black_gloss", seg=4)

    # the vise: a jaw of beech, a wooden screw as thick as a wrist
    with M.at((VISE, 0.80, -1.50)):
        M.box((0.30, 0.20, 0.055), (0, -0.02, 0.055), "pine", tint="#d9a86c", bevel=0.010, seg=2)
        M.box((0.30, 0.17, 0.030), (0, -0.02, -0.032), "pine", tint="#c5945c", bevel=0.005)
        M.lathe([(0.027, 0), (0.027, 0.02), (0.030, 0.026), (0.050, 0.032), (0.052, 0.040), (0.052, 0.070), (0.046, 0.080), (0.020, 0.084), (0, 0.085)], (0, -0.045, 0.082), "pine", rot=(90, 0, 0), seg=18, tint="#c89058")
        with M.at((0, -0.045, 0.138), (0, 0, 24)):
            M.cyl(0.0105, 0.30, (0, 0.01, 0), "walnut", seg=9)
            for y in (-0.145, 0.165):
                M.ball(0.018, (0, y, 0), "walnut", seg=10, rings=7)
        for sx in (-1, 1):
            M.cyl(0.011, 0.09, (sx * 0.11, -0.05, 0.02), "walnut", rot=(90, 0, 0), seg=8, caps=False)
        # held in it, between two bits of felt: a croquet mallet that lost an argument with a stone
        for z in (-0.0125, 0.0215):
            M.box((0.060, 0.070, 0.012), (-0.045, 0.060, z), "cloth", tint="#8a8f98", bevel=0.002)
        mallet((-0.045, 0.300, 0.0045), (0, 9, 2.5), "#d9808f")
        with M.at((-0.045, 0.300, 0.0045), (0, 9, 2.5)):
            for i in range(9):  # string round it until the glue is dry
                q = 0.0362
                M.tube([(-0.018 + i * 0.0045 + 0.002 * math.sin(k * 2.2 + i), q * math.cos(k * 1.047), q * math.sin(k * 1.047)) for k in range(7)], 0.0019, "cloth", seg=3, tint="#efe0bd", caps=False)
            M.tube([(0.012, -0.034, 0.014), (0.020, -0.052, 0.020), (0.012, -0.085, 0.022), (0.022, -0.120, 0.020)], 0.0017, "cloth", seg=3, tint="#efe0bd", smooth_path=2)
            limb([(-0.030, -0.030, 0.018), (-0.032, -0.040, 0.021), (-0.031, -0.055, 0.0215)], [0.005, 0.004, 0.0058], "white_gloss", seg=6, n=2, tint="#f2dfae")
    M.anchor("vise", (VISE, 0.76, -1.36))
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
        # somebody small listens on top of it, out of the sun
        with M.at((-0.085, h + 0.012, 0.0), (0, 14, 0)):
            M.lathe([(0, 0), (0.020, 0), (0.021, 0.004), (0.018, 0.030), (0.012, 0.045), (0, 0.047)], (0, 0, 0), "white_gloss", seg=12, tint=["#d9776a"] * 4 + ["#f3e8d4"] * 2)
            face(0.017, (0, 0.060, 0), (0, 0, -8), seg=12, rings=8, eyes=1.2)
            M.lathe([(0.0165, 0.066), (0.031, 0.062), (0.031, 0.064), (0.0165, 0.070), (0.0140, 0.080), (0, 0.083)], (0, 0, 0), "cloth", seg=12, rot=(-6, 0, -8), tint="#e9d3a0")
    # coffee, and a wild strawberry with one bite gone; the plate did its best
    with M.at((-0.405, y, -1.665), (0, 35, 0)):
        M.lathe([(0, 0), (0.036, 0), (0.040, 0.004), (0.041, 0.078), (0.043, 0.081), (0.040, 0.081), (0.038, 0.064), (0, 0.064)], (0, 0, 0), "white_gloss", seg=18, tint=["#f6f0e2"] * 4 + ["#2c5c9e"] * 2 + ["#f6f0e2", "#3a2212"])
        dot(0.0375, (0, 0.0645, 0), "black_gloss", tint="#5a3520", seg=16)
        M.tube([(0.040, 0.066, 0), (0.062, 0.062, 0), (0.068, 0.040, 0), (0.055, 0.020, 0), (0.040, 0.018, 0)], 0.0048, "white_gloss", seg=7, tint="#f6f0e2", smooth_path=3)
    with M.at((-0.620, y, -1.700)):
        M.lathe([(0, 0.002), (0.045, 0.002), (0.066, 0.010), (0.068, 0.012), (0.045, 0.006), (0, 0.005)], (0, 0, 0), "white_gloss", seg=20, tint=["#f6f0e2"] * 2 + ["#2c5c9e"] * 2 + ["#f6f0e2"] * 2)
        wild_strawberry((0, 0.008, 0), (4, 0, -7), 0.100, bite=((-0.55, 1.75, 0.75), 0.62))
    # what he was doing before this: planing, and gluing two boards together
    plane((-0.02, y, -1.80), (0, 24, 0))
    for _ in range(15):
        x, z, r = rnd(-0.26, 0.34), rnd(-1.93, -1.57), rnd(0.009, 0.017)
        shaving((x, y + r * 0.9, z), r, rnd(0.007, 0.013), rnd(1.0, 2.4), seg=9)
    for x, z, a in ((0.21, -1.99, 4), (0.21, -1.965, 4)):
        M.box((0.42, 0.024, 0.06), (x, y + 0.012 + (0.024 if z > -1.98 else 0), z), "raw_timber", rot=(0, a, 0), bevel=0.002, vary=0.05)
    clamp((0.34, y + 0.074, -2.00), (90, 0, 90), 0.24)
    clamp((0.10, y + 0.074, -2.02), (90, 0, 90), 0.24)
    pencil((0.19, y, -1.60), (0, 28, 0))
    M.box((0.30, 0.003, 0.026), (0.02, y + 0.0015, -1.572), "pine", tint="#f5dca8", rot=(0, -7, 0), bevel=0.0008)
    # in the sun: a jar of roofs for cars that are not built yet, one of them
    # in use as a bowl for tacks, and something cold to drink
    with M.at((0.118, y, -1.655)):
        jar(0.060, 0.150, (0, 0, 0))
        for x, yy, z, a, b, c in ((0.004, 0.018, 0.000, 12, 12, 2), (-0.012, 0.062, 0.006, 28, 24, 58), (0.018, 0.092, 0.000, 34, 196, -34)):
            wing_case((x, yy, z), (a, b, c), 0.088)
        label("wings", 0.056, 0.029, (0.0, 0.026, 0.0606), (0, 0, 2))
    wing_case((0.262, y + 0.030, -1.690), (180, 24, 0), 0.100)
    for _ in range(9):
        M.tube([(0.262 + rnd(-0.026, 0.026), y + rnd(0.007, 0.013), -1.690 + rnd(-0.008, 0.008)), (0.262 + rnd(-0.034, 0.034), y + rnd(0.014, 0.022), -1.690 + rnd(-0.014, 0.014))], 0.0013, "brass", seg=3)
    with M.at((0.322, y, -1.590)):
        M.lathe([(0, 0.003), (0.0225, 0.003), (0.0265, 0.080)], (0, 0, 0), "glass", seg=14)
        M.lathe([(0, 0.006), (0.0212, 0.006), (0.0240, 0.058), (0, 0.058)], (0, 0, 0), "white_gloss", seg=14, tint=["#e0506a", "#e0506a", "#ec7f92", "#ec7f92"])
        with crisp(lambda q, i: "#fbf6ea" if int(q.y * 90) % 2 else "#e6a935"):
            M.tube([Vector((-0.010, 0.010, 0.004)).lerp(Vector((0.024, 0.128, -0.006)), k / 9) for k in range(10)], 0.0030, "white_gloss", seg=5)
    # paint for today: red is done, gold is on, wave is next
    for x, z, nm, lid in ((0.735, -1.965, "t8", True), (0.655, -1.650, "t1", False), (1.575, -1.690, "t2", False), (1.632, -1.612, "t4", True)):
        tin(0.036, 0.070, (x, y, z), nm, lid=lid, turn=rnd(-25, 25), handle=False)
    with M.at((0.785, y, -1.585), (0, 62, 0)):  # a lid put down wet side up
        M.lathe([(0.034, 0.006), (0.030, 0.001), (0, 0.001)], (0, 0, 0), "tin", seg=16)
        dot(0.027, (0, 0.0035, 0), "white_gloss", tint=PAINT["t1"], seg=12)
    jar(0.034, 0.095, (1.545, y, -1.590))
    for a, b, c, L in ((8, 6, "#b5562f", 0.15), (-9, 5, "#3d6b7d", 0.17), (3, -10, "#e0b04a", 0.14), (-4, -7, "#d9808f", 0.16)):
        brush_tool((1.545 + b * 0.0012, y + 0.010, -1.590 - a * 0.0012), (-a, 0, -b), L, c, w=0.007)
    # little windows still to be fitted, laid out in a row to dry
    for i in range(4):
        with M.at((1.015 + i * 0.052, y + 0.003, -1.553 + rnd(-0.004, 0.004)), (-90, rnd(-12, 12), 0)):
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
        at, lean, col = (-0.21 + k * 0.048, 0.33 + rnd(0, 0.03), -1.88 + rnd(-0.05, 0.05)), (rnd(60, 110), rnd(-30, 30), rnd(-20, 20)), R.choice((SKY, MUSTARD, "#d9776a", "#2f6f86"))
        with crisp(lambda p, i: col if i < 40 else "#e9c795"):  # painted rims
            M.lathe([(0, -0.009), (r * 0.8, -0.009), (r, -0.007), (r, 0.007), (r * 0.8, 0.009), (r * 0.25, 0.009), (r * 0.22, 0.014), (0, 0.014)], at, "white_gloss", rot=lean, seg=10)
    tin(0.085, 0.17, (0.26, 0.206, -1.80), "t3", turn=-8)
    tin(0.075, 0.14, (0.44, 0.206, -1.90), "t5", turn=14)
    tin(0.070, 0.12, (0.43, 0.349, -1.90), "t6", turn=-20, handle=False)
    tin(0.060, 0.11, (0.60, 0.206, -1.78), "t7", turn=4)
    # the pencil he has been looking for since Tuesday
    pencil((0.30, 0.004, -1.72), (0, -18, 0), col="#3f86b0")
    # shavings swept half way, then something more fun came up
    for _ in range(30):
        a, d = rnd(0, 6.28), abs(R.gauss(0, 0.17))
        x, z, r = max(0.905, 0.98 + d * math.cos(a) * 1.3), -1.50 + d * math.sin(a) * 0.8, rnd(0.012, 0.024)  # his crate is in the way
        shaving((x, r * 0.9 + rnd(0, 1) * 0.075 * math.exp(-((d / 0.13) ** 2)), z), r, rnd(0.009, 0.017), rnd(0.9, 2.3), seg=7)
    hammock()


def hammock():
    """The coolest place in the house is under the bench. It is taken."""
    A, B, z0 = Vector((0.895, 0.700, -1.800)), Vector((1.532, 0.655, -1.800)), -1.800
    a, b = Vector((1.005, 0.545, z0)), Vector((1.445, 0.520, z0))

    def f(s, t):
        q = 2 * t - 1
        p = a.lerp(b, s)
        w = 0.105 + 0.030 * math.sin(math.pi * s)
        return (p.x, p.y - 0.150 * math.sin(math.pi * s) ** 0.8 * (1 - 0.34 * q * q) - 0.030 * (1 - q * q), z0 + q * w)

    with crisp(lambda p, i: ("#f6eedb", MUSTARD, "#f6eedb", "#d9776a")[(i % 36) // 2 % 4 if i < 720 else 0]):
        M.sheet(f, 18, 6, "cloth", two_sided=True, thick=0.005)
    for P, s in ((A, 0), (B, 1)):  # the cords, and what they hang on
        for t in (0, 0.25, 0.5, 0.75, 1):
            M.tube([P, f(s, t)], 0.0024, "cloth", seg=3, tint="#e9dcba", caps=False)
        M.tube([P, P + Vector((0, 0.10, 0) if s == 0 else (0.02, 0.004, 0))], 0.0042, "iron", seg=5)
    # a child, half size: a hat over the face, one hand over the side
    with M.at((0, 0, 0)):
        low = lambda s: f(s, 0.5)[1]
        with crisp(lambda p, i: (SKY, "#f7f1e2")[i // 12 % 2]):
            limb([(1.345, low(0.77) + 0.070, z0), (1.27, low(0.6) + 0.072, z0), (1.19, low(0.42) + 0.066, z0), (1.13, low(0.28) + 0.058, z0)], [0.045, 0.068, 0.066, 0.050], "white_gloss", seg=12, n=3)
        for sz in (-1, 1):  # bare feet, one on top of the other
            limb([(1.14, low(0.3) + 0.062, z0 + sz * 0.030), (1.07, low(0.15) + 0.085, z0 + sz * 0.020), (1.020, low(0.05) + 0.100, z0 + sz * 0.012), (1.008, low(0.03) + 0.135, z0 + sz * 0.012)], [0.026, 0.021, 0.016, 0.013], "skin", seg=8, n=2)
        face(0.066, (1.405, low(0.9) + 0.085, z0 + 0.008), (-62, 90, 0), seg=14, rings=10)
        with M.at((1.392, low(0.87) + 0.108, z0 + 0.012), (8, 20, 62)), crisp(lambda p, i: ("#dcc893", "#d3bd86", "#e6d6ad", "#d9776a", "#e6d6ad", "#dfcd9e")[i // 16]):
            M.lathe([(0.064, 0.0), (0.118, -0.008), (0.119, -0.004), (0.065, 0.008), (0.061, 0.034), (0.044, 0.052), (0, 0.056)], (0, 0, 0), "cloth", seg=16)
        limb([(1.315, low(0.7) + 0.085, z0 + 0.050), (1.290, low(0.65) + 0.110, z0 + 0.125), (1.285, low(0.65) + 0.030, z0 + 0.150), (1.288, low(0.65) - 0.035, z0 + 0.148)], [0.019, 0.019, 0.016, 0.014], "skin", seg=7, n=3)
        M.ball(0.021, (1.288, low(0.65) - 0.050, z0 + 0.148), "skin", seg=9, rings=6)


def woven(profile, cols, colour, at=(0, 0, 0), rot=(0, 0, 0), row=0.030, mat="cloth"):
    """A tube of cloth about y, in squares, so that colour(col, row) can weave a
    stripe or a check into it."""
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
    uv = [[(c / 8, k / 4), ((c + 1) / 8, k / 4), ((c + 1) / 8, (k + 1) / 4), (c / 8, (k + 1) / 4)] for k in range(rows) for c in range(cols)]
    with M.at(at, rot), crisp(lambda p, i: colour(i % cols, i // cols)):
        M.mesh(v, f, mat, uvs=uv, smooth=True)


def news_hat(r):
    """Folded from yesterday's paper: two sides that meet in the ridge, and the
    brim turned up round them. Put it on at the middle of the head."""
    w, h, y0 = r * 1.36, r * 1.26, r * 0.34
    u0, v0, u1, v1 = atlas("news", (0.02, 0.02, 0.98, 0.72))
    n, m = 10, 4
    for s in (-1, 1):
        side = lambda a, t, k: s * (k * max(0.0, 1 - a * a) ** 0.55) * (1 - t) ** 0.85
        M.sheet(lambda q, t: (s * (2 * q - 1) * w * (1 - t) ** 1.02, y0 + h * t - 0.016 * t * (1 - abs(2 * q - 1)), side(2 * q - 1, t, r * 1.03)), n, m, "workshop_papers", uv=lambda q, t: (u0 + (u1 - u0) * (0.5 + (q - 0.5) * (1 - t)), v0 + (v1 - v0) * t))
        # the brim, its print the other way up
        M.sheet(lambda q, t: (s * (2 * q - 1) * w * (1.05 + 0.02 * t), y0 - 0.012 + 0.066 * t + 0.012 * abs(2 * q - 1) ** 3, s * (r * 1.07 * max(0.0, 1 - (2 * q - 1) ** 2) ** 0.55 + 0.004 + 0.010 * t)), n, 1, "workshop_papers", two_sided=True, thick=0.0025,
                uv=lambda q, t: (u1 - (u1 - u0) * q, v0 + (v1 - v0) * (0.34 - 0.30 * t)))


def sleeve(pts, cuff):
    """A striped sleeve along pts, rolled up at its end: cuff is the way on."""
    with crisp(lambda p, i: STRIPE(i % 12, 0)):
        limb(pts, [0.050, 0.049, 0.045], "cloth", seg=12, n=3)
    b, d = Vector(pts[-1]), Vector(cuff).normalized()
    for k, r in ((-0.018, 0.0455), (0.002, 0.0475)):  # turned over twice
        M.tube([b + d * k, b + d * (k + 0.006), b + d * (k + 0.018), b + d * (k + 0.024)], [r * 0.90, r, r, r * 0.84], "cloth", seg=12, tint="#e9e2cf" if k < 0 else "#f7f1e2")


def apron(colour):
    """Linen, and every colour he has used since it was last washed."""
    P = [(0.155, 0.12), (0.150, 0.24), (0.166, 0.305)] + SHIRT[2:]

    def body(y):
        i = next((k for k in range(len(P) - 2) if P[k + 1][1] >= y), len(P) - 2)
        (r0, y0), (r1, y1) = P[i], P[i + 1]
        return r0 + (r1 - r0) * max(0, min(1, (y - y0) / (y1 - y0)))

    def on(a, y, lift=0.0):
        r = body(y) + 0.007 + lift
        return r * math.sin(a), y, r * math.cos(a)

    fold = lambda s, t: 0.016 * (1 - t) ** 2 * (0.5 + 0.5 * math.sin(s * 21))
    M.sheet(lambda s, t: on((s - 0.5) * (2.9 - 0.2 * t), 0.150 + 0.335 * t, fold(s, t) + 0.006 * (1 - t)), 22, 6, "cloth", tint=lambda s, t: colour if t > 0.04 else mixc(colour, "#5a4630", 0.35))
    M.sheet(lambda s, t: on((s - 0.5) * (1.62 - 0.50 * t), 0.485 + 0.175 * t, 0.001), 9, 3, "cloth", tint=colour)
    ties = mixc(colour, "#6a5236", 0.25)
    for sx in (-1, 1):  # up over the shoulders, and crossed behind
        M.tube([on(sx * 0.54, 0.655, 0.002), on(sx * 0.62, 0.700, 0.004), on(sx * 1.30, 0.742, 0.006), on(sx * 2.3, 0.690, 0.004), on(sx * 2.9, 0.560, 0.003), on(-sx * 2.7, 0.487, 0.003)], 0.0062, "cloth", seg=5, smooth_path=3, tint=ties)
    M.tube([on(-1.40 + 2 * math.pi * k / 20 * 1.0, 0.487, 0.003) for k in range(21)], 0.0060, "cloth", seg=5, tint=ties)
    # a pocket, and what a pocket is for
    pocket = lambda s, t, lift: on(0.20 + (s - 0.5) * 0.62, 0.330 + 0.098 * t, 0.010 + lift * t)
    for a, dy, rot, tone in ((0.06, 0.050, 6, "#f0c040"), (0.10, 0.058, 2, "#f0c040"), (0.34, 0.040, -9, "#c8553a")):
        x, y, z = on(a, 0.400 + dy, 0.012)
        M.box((0.011, 0.120, 0.006), (x, y, z), "white_gloss", rot=(0, math.degrees(a), rot), bevel=0.0015, tint=tone)
    M.sheet(lambda s, t: pocket(s, t, 0.006 + 0.008 * math.sin(s * math.pi)), 6, 2, "cloth", tint=lambda s, t: mixc(colour, "#6a5236", 0.10 if t < 0.9 else 0.30), two_sided=True, thick=0.003)
    for a, y, r, col in ((-0.50, 0.40, 0.017, SKY), (-0.72, 0.30, 0.011, MUSTARD), (-0.30, 0.235, 0.014, "#ef8f92"), (0.75, 0.43, 0.012, CREAM), (0.62, 0.27, 0.018, SKY), (-0.22, 0.585, 0.011, MUSTARD), (0.16, 0.560, 0.008, "#2fa3a8")):
        p, q = Vector(on(a, y, 0.0095)), math.degrees(a)
        with M.at(p, (0, q, 0)):
            blob((0, 0, 0), r, "white_gloss", tint=col, rot=(90, 0, 0), lift=0.002, n=9, stretch=0.8)


# ================================================================== the maker


SKY, MUSTARD, CREAM = "#5aa7c9", "#e3a42e", "#f4ead4"
MAKER, TURN = (0.61, 0.15, -1.27), 46  # where he stands, and how far he is turned
WET = (1.048, 1.232, -1.706)  # the wet edge of the paint, where his brush is
STRIPE = lambda c, k: SKY if c % 3 == 0 else "#f7f1e2"
# his outline: the turned body, the shirt over it, and what an apron lies on
SHIRT = [(0.150, 0.318), (0.170, 0.316), (0.176, 0.340), (0.1785, 0.400), (0.1785, 0.470), (0.173, 0.550), (0.160, 0.625), (0.137, 0.690), (0.104, 0.738), (0.076, 0.760)]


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
            blob((rnd(-0.22, 0.22), 0.1512, rnd(-0.16, 0.16)), rnd(0.005, 0.014), "white_gloss", tint=R.choice((MUSTARD, SKY, "#2fa3a8", CREAM)), lift=0.001, n=9)

    frame = Matrix.Translation(Vector(MAKER)) @ Euler((0, math.radians(TURN), 0)).to_matrix().to_4x4()
    with M.at(MAKER, (0, TURN, 0)):
        with M.part("maker", origin=(0, 0, 0)):
            # turned from one piece, trousers painted on; he paints barefoot
            M.lathe([(0, 0), (0.146, 0), (0.158, 0.008), (0.163, 0.022), (0.163, 0.030), (0.160, 0.034), (0.153, 0.12), (0.149, 0.24), (0.150, 0.345)], (0, 0, 0), "white_gloss", seg=30,
                    tint=["#caa070", "#caa070", "#d9b080", "#d9b080", "#33475a", "#3f5870", "#46617b", "#46617b", "#33475a"])
            woven(SHIRT, 36, STRIPE, row=0.036)
            M.lathe([(0.074, 0.750), (0.092, 0.742), (0.104, 0.748), (0.094, 0.772), (0.078, 0.786), (0.066, 0.784)], (0, 0, 0), "cloth", seg=24, tint="#f7f1e2")  # the collar
            apron("#d9a653")
            # the resting arm carries the tin
            hand = Vector((-0.214, 0.392, 0.096))
            elbow = Vector((-0.204, 0.548, 0.026))
            sleeve([(-0.128, 0.672, 0.0), (-0.176, 0.620, 0.008), elbow], hand - elbow)
            limb([elbow, elbow.lerp(hand, 0.5) + Vector((-0.004, 0, 0.004)), hand], [0.031, 0.028, 0.024], "skin", seg=10, n=2)
            with M.at(hand):
                M.ball(0.032, (0, 0, 0), "skin", seg=14, rings=10)
                M.tube([(-0.046, -0.052, 0), (-0.040, -0.020, 0), (0, -0.004, 0), (0.040, -0.020, 0), (0.046, -0.052, 0)], 0.0022, "tin", seg=5, smooth_path=2)
            tin(0.046, 0.082, (-0.214, 0.255, 0.096), "t1", "#f0b62c", lid=False, turn=-22, handle=False)
            M.anchor("maker", (0, 0.60, 0.20))
        with M.part("maker_head", origin=(0, 0.79, 0)):
            with M.at((0, 0.788, 0), (4, -36, 5)):
                face(0.168, (0, 0.152, 0), seg=26, rings=18, grain=3)
                with M.at((0, 0.152, -0.002), (-9, 10, -4)):
                    news_hat(0.170)
                # hair: what else, shavings, rolled up and glued on under the brim
                for a, y, r, w in ((-66, 0.186, 0.022, 1), (-47, 0.196, 0.021, -1), (-28, 0.203, 0.020, 1), (-10, 0.210, 0.017, -1), (46, 0.200, 0.018, 1), (64, 0.190, 0.022, -1), (118, 0.166, 0.024, 1), (142, 0.160, 0.024, -1), (166, 0.156, 0.025, 1), (190, 0.156, 0.025, -1), (214, 0.160, 0.024, 1), (240, 0.168, 0.023, -1)):
                    up = math.asin((y - 0.152) / 0.168)
                    out = 0.168 + 0.004
                    with M.at((out * math.cos(up) * math.sin(math.radians(a)), y, out * math.cos(up) * math.cos(math.radians(a))), (-math.degrees(up), a, rnd(20, 60))):
                        roll = lambda s, t: (w * r * (1 - 0.82 * s) * math.cos(s * 8.8), r * (1 - 0.82 * s) * math.sin(s * 8.8), (t - 0.5) * 0.011 + 0.006 * s)
                        M.sheet(roll, 11, 1, "raw_timber", tint=mixc("#fff0c4", "#ffd287", R.random()), two_sided=True, thick=0.0020)
                pencil((0.163, 0.176, 0.030), (0, 96, 14), 0.12)
        with M.part("maker_arm", origin=(0.128, 0.668, 0)):
            tip = frame.inverted() @ Vector(WET)
            sh = Vector((0.128, 0.668, 0.0))
            d = (tip - sh).normalized()
            hand = tip - d * 0.205 + Vector((0, -0.012, 0.0))
            elbow = sh + (hand - sh) * 0.50 + Vector((0.010, -0.014, 0))
            sleeve([sh, sh + (hand - sh) * 0.26 + Vector((0.010, -0.012, 0)), elbow], hand - elbow)
            limb([elbow, elbow.lerp(hand, 0.5) + Vector((0.002, -0.003, 0)), hand], [0.031, 0.028, 0.024], "skin", seg=10, n=2)
            M.ball(0.032, hand, "skin", seg=14, rings=10)
            # brush: from inside the fist to the wet paint
            q = (tip - hand).normalized()
            M.tube([hand - q * 0.060, hand - q * 0.02, hand + q * 0.06, hand + q * 0.13], [0.0035, 0.0055, 0.0065, 0.0045], "white_gloss", seg=8, tint="#2c5c9e")
            M.tube([hand + q * 0.128, hand + q * 0.158], 0.0058, "tin", seg=8)
            M.tube([hand + q * 0.156, hand + q * 0.172, tip - q * 0.004, tip + q * 0.002], [0.0056, 0.0078, 0.0050, 0.0012], "white_gloss", seg=8, tint="#f0b62c")
            # both tried against everything round him: a stroke to and fro keeps
            # the brush on the wall, and a hand held up this way misses the hat
            M.anchor("maker_arm", sh, turn=[0.12, 0.142, 0], wave=[0.62, 0.73, 0.28])


# ================================================================== the model of this very house

K = 0.0688  # its scale
MODEL = (1.17, BENCH + 0.0205, -1.868)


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
        M.lathe([(0, 0), (0.15, 0), (0.165, 0.03), (0.15, 0.30), (0.17, 0.42), (0.14, 0.62), (0.06, 0.70)], (0, 0, 0), "white_gloss", seg=8, tint=["#46617b"] * 4 + [body] * 3)
        M.ball(0.165, (0, 0.82, 0), "skin", seg=9, rings=6)
        for sx in (-1, 1):
            M.ball(0.022, (sx * 0.055, 0.84, 0.158), "black_gloss", seg=5, rings=3)
        if hat:
            M.lathe([(0.172, 0), (0.175, 0.04), (0.12, 0.14), (0, 0.18)], (0, 0.87, -0.01), "white_gloss", seg=9, tint=hat)


def paper_flower(at, r, col, eye="#f2b21c", n=9, rot=(0, 0, 0)):
    """A flower for the model, cut out of paper. It looks along z."""
    with M.at(at, rot):
        cut([(r * k * math.sin(math.pi * i / n), r * k * math.cos(math.pi * i / n)) for i in range(2 * n) for k in ((1.0,) if i % 2 == 0 else (0.52,))], 0.0016, (0, 0, 0), "white_gloss", bevel=0.0004, tint=col, back=False)
        M.ball(r * 0.30, (0, 0, 0.0012), "white_gloss", seg=6, rings=3, squash=0.8, tint=eye)


WAVE = curve([(0, 0.0), (0.0, 0.13), (0.16, 0.17), (0.32, 0.27), (0.46, 0.46), (0.58, 0.69), (0.74, 0.87), (0.92, 0.93), (1.07, 0.85), (1.14, 0.69), (1.11, 0.53), (1.05, 0.45),
              (1.045, 0.57), (0.97, 0.69), (0.87, 0.71), (0.77, 0.62), (0.715, 0.47), (0.73, 0.31), (0.82, 0.18), (0.98, 0.115), (1.18, 0.10), (1.42, 0.13), (1.42, 0.0)], 3)


def model():
    k = K
    # yesterday's paper, then a board with a lawn of green sawdust
    with M.at((1.12, BENCH + 0.0032, -1.80), (-90, 9, 0)):
        for nm, x, z, a in (("news", 0.10, 0.0004, 0), ("news2", -0.17, 0.0012, 16)):
            u0, v0, u1, v1 = atlas(nm)
            with M.at((x, 0.02, z), (0, 0, a)):
                M.sheet(lambda s, t: ((s - 0.5) * 0.36, (t - 0.5) * 0.44, 0.0008 + 0.010 * (abs(2 * s - 1) ** 6) * (t < 0.3) + 0.0012 * math.sin(s * 9)), 8, 5, "workshop_papers", uv=lambda s, t: (u0 + (u1 - u0) * s, v0 + (v1 - v0) * t))
    with M.at((MODEL[0], 0, MODEL[2])):
        cut(rrect(0.66, 0.42, 0.012, 2), 0.016, (0.035, BENCH + 0.0125, 0.0), "pine", rot=(90, 0, 0), bevel=0.004, tint="#d9b384", grain="x")
    with M.at(MODEL):
        path = [(-0.19, 0.20), (-0.135, 0.165), (-0.122, 0.150)]  # trodden, from the door to the edge

        def lawn(s, t):
            x, z = 0.035 + (s - 0.5) * 0.635, (0.5 - t) * 0.40
            d_ = min((Vector((x, z)) - Vector(a).lerp(Vector(b), q / 4)).length for a, b in zip(path, path[1:]) for q in range(5))
            return mixc(mixc("#4f7f2a", "#a3bd4c", 0.5 + 1.1 * noise.noise((x * 24, z * 24, 4))), "#e9d6a6", 1.3 - d_ / 0.022)

        with bent(lambda v: Vector((v.x, v.y + 0.007 * abs(noise.noise((v.x * 21, 0, v.z * 21))) * (1 - max(abs(v.x - 0.035) / 0.32, abs(v.z) / 0.205) ** 6), v.z))):
            M.sheet(lambda s, t: (0.035 + (s - 0.5) * 0.635 + 0.004 * math.sin(t * 25), 0.0015 + 0.003 * min(1, 9 * min(s, 1 - s, t, 1 - t)), (0.5 - t) * 0.40 + 0.004 * math.sin(s * 31)), 20, 12, "plaster", tint=lawn)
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
        slab(0.050, 0.122, 0.005, (door, 0.076, z), "white_gloss", tint="#5b97b5", bevel=0.001)
        for y in (0.050, 0.096):
            slab(0.034, 0.034, 0.007, (door, y, z), "white_gloss", tint="#78b0ca", bevel=0.002)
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
            tiny_peg((0.062, 0.008, -0.092), 0.078, SKY, CREAM, rot=(0, 40, 0))
            M.quad((0.030, 0.040), (0.050, 0.108, -zf + 0.0055), "white_gloss", tint="#2a5796")
            M.quad((0.040, 0.040), (0.108, 0.112, -zf + 0.0055), "white_gloss", tint="#3f73b5")
            plate(rrect(0.046, 0.046, 0.002, 1), rrect(0.038, 0.038, 0.002, 1), 0.003, (0.108, 0.112, -zf + 0.005), "white_gloss")
            for sx in (-1, 1):
                M.box((0.0026, 0.182, 0.008), (0.165 + sx * 0.012, 0.083, -0.075), "pine", rot=(-20, 0, 0), bevel=0, tint="#e0b888")
            for i in range(7):
                M.box((0.023, 0.0022, 0.009), (0.165, 0.018 + i * 0.0235, -0.052 - i * 0.0082), "pine", bevel=0, tint="#e0b888")
            M.cyl(0.030, 0.0018, (0.055, 0.001, 0.070), "white_gloss", seg=18, tint="#e7b044")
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
                poly = [(dx + p.x * sx * 0.98, p.y * sy) for p in (WAVE if i == 3 else WAVE[::2])]
                cut(poly, 0.012, (0, 0, z), "white_gloss", bevel=0.002, tint=col, back=False)
                crest = [(dx + p.x * sx * 0.98, p.y * sy, z + 0.004) for p in WAVE[12:33:2]]  # foam along the lip
                M.tube(crest, [0.0016 + 0.0034 * math.sin(math.pi * min(1, j / 10 + 0.12)) for j in range(len(crest))], "white_gloss", seg=4)
                for _ in range(5):
                    M.ball(rnd(0.0022, 0.0042), (dx + sx * rnd(0.98, 1.22), sy * rnd(0.26, 0.48), z + 0.006), "white_gloss", seg=5, rings=3)
            low = curve([(0, 0), (0, 0.030), (0.05, 0.040), (0.10, 0.026), (0.15, 0.036), (0.20, 0.022), (0.25, 0.034), (0.308, 0.020), (0.308, 0)], 3)
            cut(low, 0.012, (0, 0, 0.082), "white_gloss", bevel=0.002, tint="#7fd3cb")
            cut([(p[0], p[1] * 0.62) for p in low], 0.012, (0, 0, 0.122), "white_gloss", bevel=0.002, tint="#c4ece2")
            # someone is already out there
            with M.at((0.196, 0.050, 0.050), (8, 60, 10)):
                cut(ring(0.034, 0.0085, 14), 0.0032, (0, 0, 0), "white_gloss", rot=(90, 0, 0), bevel=0.001, tint=CREAM)
                tiny_peg((0, 0.0016, 0), 0.050, "#f0b93a", rot=(0, 90, 0))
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
            rows, cols = 9, 11
            for r_ in range(rows):
                for c_ in range(cols):
                    zc = -d / 2 - 0.008 + (c_ + 0.5 + 0.5 * (r_ % 2) * 0) * (d + 0.016) / cols
                    M.box((Ls / rows + 0.006, 0.0032, (d + 0.016) / cols - 0.0008), (-Ls / 2 + (r_ + 0.5) * Ls / rows, 0.0062 + 0.0004 * R.random(), zc), "white_gloss", rot=(0, 0, -5), tint=mixc("#b9684c", "#8a4836", R.random()), bevel=0, skip="br")
            for _ in range(9):  # moss in the hollows, more of it further down
                u_ = abs(R.gauss(0, 0.45))
                M.ball(rnd(0.005, 0.011), (Ls * (0.47 - min(0.9, u_)), 0.0085, rnd(-0.46, 0.30) * d), "plaster", seg=7, rings=4, squash=0.55, tint=mixc("#6d8f38", "#a9b950", R.random()))
        with M.at((-1.5 * k, 0, -zf + 0.055)):
            M.box((0.050, 0.150, 0.034), (0, 0.670, 0), "white_gloss", tint="#9a4a34", bevel=0.0015, skip="b")
            for y in (0.690, 0.706, 0.722):
                M.box((0.0508, 0.0012, 0.0348), (0, y, 0), "plaster", tint="#b9a892", bevel=0, skip="tb")
            M.box((0.058, 0.008, 0.042), (0, 0.746, 0), "white_gloss", tint="#8a3f2c", bevel=0.002)
        # white boards round every storey, like the real one
        for x0, x1, y in ((ax0, 0.004, ay1), (bx0, -0.040, by1)):
            slab(x1 - x0, 0.009, 0.0095, ((x0 + x1) / 2, y - 0.001, zf), "white_gloss", bevel=0.0015, grain="x")
        for x, y0, y1 in ((ax0 + 0.004, ay0, ay1), (bx0 + 0.004, by0, by1)):
            slab(0.009, y1 - y0, 0.0085, (x, (y0 + y1) / 2, zf), "white_gloss", bevel=0.0015)
        for x, y0, y1 in ((ax1 - 0.003, ay0, ay1), (bx1 - 0.003, by0, by1)):
            slab(0.007, y1 - y0, 0.004, (x, (y0 + y1) / 2, zf), "white_gloss", bevel=0.001)
        slab(bx1 - ax1, 0.007, 0.004, ((ax1 + bx1) / 2, by0 + 0.003, zf), "white_gloss", bevel=0.001, grain="x")
        # the garden, true to scale: broom bristles for grass, and flowers of
        # paper that look in at the attic
        for x, z, n, h in ((-0.258, -0.120, 13, 0.36), (-0.262, 0.045, 8, 0.24), (0.322, -0.120, 11, 0.40), (0.318, 0.060, 7, 0.20), (-0.245, 0.170, 5, 0.10), (0.300, 0.165, 5, 0.12)):
            for _ in range(n):
                bx, bz, L, lx, lz = x + rnd(-0.022, 0.022), max(-0.138, z + rnd(-0.055, 0.055)), h * rnd(0.55, 1.15), rnd(-0.30, 0.30), rnd(-0.16, 0.16)
                lz = abs(lz) if bz < -0.07 else lz  # the window board is right behind them
                M.tube([(bx, 0.002, bz), (bx + lx * L * 0.22, L * 0.55, bz + lz * L * 0.2), (bx + lx * L, L * 0.96, bz + lz * L)], [0.0034, 0.0026, 0.0004], "white_gloss", seg=3, caps=False, tint=mixc("#3f7a2c", "#9cb84a", R.random()))
        for x, z, h, r, col, lean in ((-0.268, -0.060, 0.560, 0.031, "#fbf7ea", 0.05), (0.330, -0.060, 0.830, 0.035, "#fbf7ea", -0.11), (0.312, -0.132, 0.600, 0.029, "#fbf7ea", 0.03), (-0.245, -0.136, 0.430, 0.015, "#f3c21e", -0.05), (-0.275, 0.020, 0.300, 0.016, "#5d79c9", -0.03),
                                      (0.335, 0.030, 0.360, 0.016, "#5d79c9", 0.05), (0.300, 0.100, 0.200, 0.014, "#f3c21e", -0.02), (-0.266, 0.130, 0.140, 0.015, "#ef8fa4", 0.02), (0.330, 0.150, 0.095, 0.013, "#ef8fa4", 0.01)):
            M.tube([(x, 0.002, z), (x - lean * 0.2, h * 0.5, z), (x + lean, h, z + 0.004)], 0.0017, "white_gloss", seg=3, caps=False, tint="#5a8a34", smooth_path=2)
            paper_flower((x + lean, h, z + 0.007), r, col, eye="#f2b21c" if r > 0.02 else col, n=11 if r > 0.02 else 6, rot=(-16, lean * 240, 0))
        # the sweet pea has found this house as well: green thread and pink beads
        up = [(-0.216, 0.004, 0.100), (-0.222, 0.22, 0.118), (-0.226, 0.40, 0.126), (-0.221, 0.505, 0.140), (-0.150, 0.566, 0.154), (-0.080, 0.630, 0.156), (-0.022, 0.690, 0.150)]
        M.tube(up, 0.0016, "white_gloss", seg=4, caps=False, tint="#5f9138", smooth_path=2)
        line_ = curve(up, 4)
        for i, p in enumerate(line_[3:]):
            M.ball(rnd(0.0042, 0.0068), p + Vector((rnd(-0.008, 0.008), rnd(-0.002, 0.008), rnd(0, 0.006))), "white_gloss", seg=5, rings=3, squash=0.8, tint=("#6a9a3c", "#f19ab5", "#c9a2dc", "#6a9a3c", "#fbe9dc")[i % 5])
        M.anchor("model", (0.03, 0.33, zf))
    # the other half of the front is still loose, propped where there is room
    with M.at((1.618, BENCH + 0.0005, -1.962), (-13, -12, 0)):
        w_, h_ = 0.160, 0.150
        for i in range(9):
            slab(w_ / 9 - 0.001, h_, 0.007, (-w_ / 2 + (i + 0.5) * w_ / 9, h_ / 2, 0), "white_gloss", tint=mixc("#a5341f", "#8a2a18", R.random()), bevel=0.0014)
        for sx in (-1, 1):
            tiny_window(sx * w_ * 0.24, h_ * 0.56, w_ * 0.27, h_ * 0.36, 0.0072, lit=False)


def the_name():
    """Five letters are ready. They hang in the window to dry, in the order
    they will have."""
    y, z, size = 1.628, -2.098, 0.142
    for ch, x, a, col in (("H", 1.176, -3, "#ffc53a"), ("u", 1.271, 2, "#dd4526"), ("g", 1.354, -4, "#2f6cc0"), ("o", 1.439, 3, "#f2919f"), ("s", 1.520, -2, "#2a9d93")):
        cu = bpy.data.curves.new("t", "FONT")
        cu.body, cu.size, cu.extrude, cu.resolution_u, cu.fill_mode = ch, size, 0.010, 1, "BOTH"
        cu.font = bpy.data.fonts.load(os.path.join(HERE, "fonts", "GasoekOne-Regular.ttf"), check_existing=True)
        ob = bpy.data.objects.new("t", cu)
        bpy.context.scene.collection.objects.link(ob)
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        v, f = [q.co.copy() for q in me.vertices], [list(p.vertices) for p in me.polygons]
        bpy.data.objects.remove(ob)
        mid, top = (min(q.x for q in v) + max(q.x for q in v)) / 2, max(q.y for q in v)
        with M.at((x, y, z), (0, rnd(-9, 9), a)):
            M.mesh([(q.x - mid, q.y, q.z) for q in v], f, "white_gloss", tint=col)
        M.tube([(x, y + top * 0.97, z), (x + rnd(-0.003, 0.003), WIN[1] + WIN[3] / 2 - 0.016, -2.143)], 0.0013, "cloth", seg=3, tint="#d6c69c", caps=False)


# ================================================================== the back wall


def traced(poly, at, rot=(0, 0, 0), grow=0.007, w=0.0042, tint="#3b7fa3", fill=None):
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
        slab(w + 0.05, 0.030, 0.026, (cx, y, -2.2), "white_wood", tint="#4f7f92", grain="x")
    for x in (x0, x1):
        slab(0.030, h, 0.024, (x, cy, -2.2), "white_wood", tint="#4f7f92")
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
            traced(HAMMER, (0, 0, 0.0012), grow=0.004, w=0.0055, tint="#d9583b", fill="#e6d8b4")
            peg_nail(0.024, 0.014)
            peg_nail(-0.024, 0.014)
        paper("wrong", 0.058, (0.292, 0.070, 0.0016), (0, 0, -7), curl=0.010, pin="#2f527e")
        # coping saw
        with M.at((0.385, 0.130, 0)):
            traced([(-0.036, 0.105), (0.036, 0.105), (0.036, -0.030), (0.014, -0.036), (0.014, -0.125), (-0.014, -0.125), (-0.014, -0.036), (-0.036, -0.030)], (0, 0, 0.001), grow=0.006)
            M.tube([(-0.028, -0.026, 0.016), (-0.034, 0.090, 0.016), (-0.026, 0.100, 0.016), (0.026, 0.100, 0.016), (0.034, 0.090, 0.016), (0.028, -0.026, 0.016)], 0.0040, "iron", seg=6)
            M.quad((0.058, 0.0035), (0, -0.026, 0.016), "tin")
            handle(0.095, 0.0135, (0, -0.030, 0.016), "white_gloss", tint="#d9583b")
        # chisels, narrow to wide, in the rack he made first of all
        with M.at((-0.215, -0.165, 0)):
            M.box((0.36, 0.022, 0.050), (0, 0, 0.026), "pine", bevel=0.004, tint="#b98a5c", skip="k")
            for i, wd in enumerate((0.006, 0.010, 0.014, 0.020, 0.026, 0.032)):
                xx = -0.150 + i * 0.058
                L = 0.075 + i * 0.006
                M.lathe([(0.008, 0.008), (0.0125, 0.020), (0.0110, 0.050), (0.0135, 0.078), (0.0125, 0.092), (0, 0.094)], (xx, 0.006, 0.028), "pine", seg=7, tint=("#d08a3e", "#d08a3e", "#b5562f", "#d08a3e", "#d08a3e", "#7a4a2a")[i])
                M.cyl(0.0085, 0.010, (xx, 0.014, 0.028), "brass", seg=9)
                cut([(-wd / 2, -L), (wd / 2, -L), (wd / 2, -0.030), (0.004, -0.012), (-0.004, -0.012), (-wd / 2, -0.030)], 0.004, (xx, 0, 0.028), "tin", bevel=0.001)
        # screwdrivers in the colours of the paint that was left over
        for i, (col, L) in enumerate((("#d9583b", 0.13), ("#e5ae2c", 0.10), ("#3f86b0", 0.115), ("#d98a86", 0.08))):
            xx = 0.065 + i * 0.042
            M.lathe([(0.006, 0), (0.0115, 0.010), (0.0095, 0.036), (0.0125, 0.062), (0.008, 0.074), (0, 0.075)], (xx, -0.180, 0.016), "white_gloss", seg=8, tint=col)
            M.cyl(0.0030, L, (xx, -0.180 - L / 2, 0.016), "tin", seg=6)
        slab(0.19, 0.016, 0.030, (0.128, -0.186, 0), "pine", tint="#b98a5c", grain="x")
        # pliers
        with M.at((0.300, -0.120, 0.012)):
            for sg in (-1, 1):
                with crisp(lambda p, i: "#4a4b50" if i // 7 < 5 or i == 70 else "#e5ae2c"):
                    limb([(sg * -0.012, 0.062, 0), (sg * -0.012, 0.035, 0), (0, 0.010, 0.002 * sg), (sg * 0.017, -0.030, 0), (sg * 0.024, -0.072, 0), (sg * 0.017, -0.110, 0)], [0.006, 0.0095, 0.0100, 0.0075, 0.0072, 0.0050], "white_gloss", seg=7, n=2)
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


def wheel(r, at, col, rot=(90, 0, 0), w=0.012, seg=8):
    """A turned wheel; it rolls along x."""
    M.lathe([(r * 0.8, -w / 2), (r, -w * 0.3), (r, w * 0.3), (r * 0.34, w / 2), (0, w * 0.8)], at, "white_gloss", rot=rot, seg=seg, tint=[col] * 4 + ["#e9c795"])


def duck(at, rot=(0, 0, 0), size=1.0, col="#f0b429", swim=False):
    """A wooden duck; swim=True for the careful one."""
    with M.at(at, rot, size):
        limb([(-0.052, 0.040, 0), (-0.038, 0.032, 0), (-0.008, 0.028, 0), (0.024, 0.032, 0), (0.044, 0.040, 0)], [0.003, 0.018, 0.028, 0.024, 0.004], "white_gloss", seg=9, n=2, flat=0.86, tint=col)
        M.ball(0.021, (0.030, 0.070, 0), "white_gloss", seg=9, rings=6, tint=col)
        limb([(0.044, 0.068, 0), (0.056, 0.066, 0), (0.068, 0.067, 0)], [0.008, 0.007, 0.003], "white_gloss", seg=7, n=2, flat=1.3, tint="#e0662a")
        for sz in (-1, 1):
            M.ball(0.0030, (0.040, 0.076, sz * 0.0155), "black_gloss", seg=6, rings=4)
            limb([(0.014, 0.040, sz * 0.022), (-0.012, 0.040, sz * 0.0275), (-0.036, 0.045, sz * 0.016)], [0.006, 0.011, 0.002], "white_gloss", seg=7, n=2, flat=0.4, tint=mixc(col, "#a86a10", 0.35), up=(0, 1, 0))
        if swim:
            for k in range(8):
                a0, a1 = k * math.pi / 4, (k + 1) * math.pi / 4
                M.tube([(0.002 + 0.040 * math.cos(q), 0.027, 0.036 * math.sin(q)) for q in np.linspace(a0, a1, 3)], 0.0095, "white_gloss", seg=6, caps=False, tint="#d9684f" if k % 2 else "#f8f2e2")


def toy_shelf():
    """Finished: everything that works, or at least rolls."""
    y0 = 1.945
    x0, x1 = -1.075, 0.655
    M.box((x1 - x0, 0.024, 0.165), ((x0 + x1) / 2, y0 - 0.012, -2.118), "pine", tint="#d3ab7c", bevel=0.005, skip="k")
    br = curve([(0, 0), (0.13, 0), (0.12, -0.022), (0.05, -0.035), (0.018, -0.09), (0, -0.10)], 3)
    for x in (-1.02, 0.60):
        cut(br, 0.02, (x, y0 - 0.024, -2.2), "pine", rot=(0, -90, 0), tint="#b98a5c")
    z = -2.115
    # the best boat so far. It was measured everywhere but upward
    with M.at((-0.925, y0, z + 0.006), (0, 7, 0)):
        limb([(-0.118, 0.056, 0), (-0.096, 0.040, 0), (-0.027, 0.031, 0), (0.054, 0.035, 0), (0.126, 0.062, 0)], [0.016, 0.033, 0.039, 0.033, 0.004], "white_gloss", seg=12, n=3, flat=0.95, tint=lambda t, p: "#f5efe0" if p.y > 0.043 else "#d9684f")
        M.box((0.200, 0.006, 0.056), (0, 0.062, 0), "pine", bevel=0.002)
        up = H - y0
        mast = curve([(0.016, 0.060, 0), (0.016, 0.200, 0), (0.019, up - 0.062, 0), (0.038, up - 0.018, 0), (0.084, up - 0.0065, 0), (0.158, up - 0.0060, 0)], 3)
        M.tube(mast, [0.0062 - 0.0022 * k / (len(mast) - 1) for k in range(len(mast))], "pine", seg=7, tint="#e9c58e")
        M.ball(0.0085, (0.162, up - 0.0095, 0), "white_gloss", seg=7, rings=5, tint="#efb534")
        M.tube([(0.012, 0.082, 0), (-0.122, 0.090, 0.004)], 0.0040, "pine", seg=5, tint="#e9c58e")
        with crisp(lambda p, i: SKY if (i // 5) % 2 else "#f6eedd"):
            M.sheet(lambda s, t: (0.010 - 0.126 * s * (1 - t * 0.94), 0.088 + 0.185 * t, 0.026 * math.sin(math.pi * s) * (1 - t) + 0.004), 5, 6, "cloth", two_sided=True)
        M.sheet(lambda s, t: (0.022 + 0.098 * s * (1 - t * 0.95), 0.076 + 0.155 * t, 0.018 * math.sin(math.pi * s) * (1 - t)), 4, 4, "cloth", tint="#f6eedd", two_sided=True)
        for sx in (-0.06, 0.06):
            M.box((0.014, 0.022, 0.066), (sx, 0.010, 0), "walnut", bevel=0.002)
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
    # the slow train
    with M.at((-0.395, y0, z + 0.010), (0, 4, 0)):
        for x, col, kind in ((0.115, "#3f8fb8", "loco"), (0.012, "#e5ae2c", "coal"), (-0.086, "#d98a86", "van")):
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
                        M.ball(rnd(0.006, 0.010), (x + rnd(-0.03, 0.03), 0.064, rnd(-0.014, 0.014)), "white_gloss", seg=6, rings=4, tint=R.choice(("#d9684f", "#2c5c9e", "#f3ead4", "#2fa3a8")))
                else:
                    M.box((0.088, 0.006, 0.050), (x, 0.077, 0), "white_gloss", tint="#f3ead4", bevel=0.002)
                    for sx in (-0.02, 0.02):
                        M.quad((0.018, 0.016), (x + sx, 0.058, 0.0216), "glow")
    # rocket: goes to the kitchen and back
    with M.at((-0.115, y0, z)):
        with crisp(lambda p, i: "#3a3230" if i < 12 else "#f3ead4" if i < 48 else "#efb534"):
            M.lathe([(0.016, 0.022), (0.022, 0.030), (0.030, 0.060), (0.031, 0.095), (0.026, 0.130), (0.014, 0.165), (0.004, 0.184), (0, 0.186)], (0, 0, 0), "white_gloss", seg=12)
        for k in range(3):
            with M.at((0, 0, 0), (0, 30 + k * 120, 0)):
                cut([(0.022, 0.028), (0.052, 0.0), (0.056, 0.030), (0.030, 0.076)], 0.007, (0, 0, 0), "white_gloss", bevel=0.002, tint="#efb534")
        with M.at((0, 0.098, 0.029)):
            M.lathe([(0.0115, 0), (0.0125, 0.004), (0.009, 0.005)], (0, 0, 0), "brass", rot=(90, 0, 0), seg=12)
            dot(0.0092, (0, 0, 0.0028), "white_gloss", rot=(90, 0, 0), seg=10, tint="#2c5c9e")
    # rings on a stick, top one missing; a spinning top asleep on its side
    with M.at((0.045, y0, z - 0.004)):
        M.cyl(0.040, 0.012, (0, 0.006, 0), "pine", seg=16, bevel=0.003)
        M.cyl(0.006, 0.125, (0, 0.070, 0), "pine", seg=8)
        for i, (r, col) in enumerate(((0.038, "#d9684f"), (0.033, "#efb534"), (0.028, "#2fa3a8"), (0.023, "#2c5c9e"))):
            M.lathe([(r * 0.6, 0), (r, 0.007), (r, 0.015), (r * 0.6, 0.022)], (rnd(-0.001, 0.001), 0.013 + i * 0.0225, 0), "white_gloss", seg=11, tint=col, rot=(rnd(-2, 2), 0, rnd(-2, 2)))
    with M.at((0.150, y0 + 0.026, z + 0.022), (0, 30, 62)):
        with crisp(lambda p, i: ("#e9c795", "#d98a86", "#f3ead4", "#2c5c9e", "#e9c795", "#e9c795", "#d98a86", "#d98a86")[i // 14]):
            M.lathe([(0, -0.030), (0.004, -0.024), (0.030, 0.000), (0.032, 0.006), (0.012, 0.014), (0.005, 0.020), (0.0045, 0.040), (0.006, 0.042), (0, 0.044)], (0, 0, 0), "white_gloss", seg=14)
    # a crocodile: three blocks, hinged, all teeth
    with M.at((0.300, y0, z + 0.012), (0, -7, 0)):
        g = "#3fa39a"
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
    for x, h, col, hat, a in ((0.455, 0.120, "#d9776a", "#f3ead4", 12), (0.523, 0.098, "#e5ae2c", "#3f86b0", -8), (0.583, 0.080, "#3f86b0", "#efb534", 20)):
        tiny_peg((x, y0, z + rnd(-0.01, 0.015)), h, col, hat, rot=(0, a, 0))


def pinned():
    # the big plan, held by what was at hand
    with M.at((-0.685, 1.440, -2.192), (0, 0, 0.8)):
        u0 = lambda s, t: (s, t)
        lift = lambda s, t: 0.003 + 0.005 * abs(math.sin(math.pi * 2 * s)) * (1 - abs(2 * t - 1)) + 0.075 * max(0, s - t * 1.6 - 0.62) ** 1.5 * 2
        M.sheet(lambda s, t: ((s - 0.5) * 0.60, (t - 0.5) * 0.80, lift(s, t)), 12, 16, "workshop_blueprint", uv=u0)
        for x, y, c in ((-0.285, 0.385, "#d9684f"), (0.285, 0.386, "#efb534"), (-0.284, -0.383, "#f3ead4")):
            M.ball(0.0085, (x, y, 0.011), "white_gloss", seg=9, rings=6, tint=c)
    M.anchor("blueprint", (-0.685, 1.44, -2.18))
    # notes, in the order they were thought of
    paper("todo", 0.128, (-0.322, 1.735, -2.166), (0, 0, -3), curl=0.022)
    paper("swatch", 0.062, (-0.333, 1.120, -2.180), (0, 0, 4), curl=0.008, pin=SKY)
    with M.at((1.525, 2.092, -2.194), (0, 0, 1.2)):  # over the window, for anyone who asks
        slab(0.262, 0.136, 0.010, (0, 0, 0), "pine", tint="#c9955c", grain="x")
        label("hours", 0.246, 0.122, (0, 0, 0.0112))
        for sx in (-1, 1):
            dot(0.004, (sx * 0.118, 0.055, 0.0116), "brass", rot=(90, 0, 0))
    # drawings, his and other people's: behind the ladder, under the window
    for nm, w, x, y, a, c in (("moose", 0.200, 2.300, 0.800, -2, "#efb534"), ("gull", 0.165, 2.045, 0.740, 4, "#f3ead4"), ("card", 0.125, 1.865, 0.640, -5, SKY), ("ruled", 0.115, 2.225, 0.560, 6, "#d98a86"), ("tiny", 0.075, 1.820, 0.820, -8, SKY)):
        paper(nm, w, (x, y, -2.198), (0, 0, a), curl=0.018, pin=c)
    with M.at((2.6, 0, 0), (0, -90, 0)):  # and over the other one
        for nm, w, x, y, a, c in (("crayon", 0.270, -0.800, 1.860, -3, SKY), ("wave", 0.240, -1.130, 1.790, 3, "#d98a86"), ("pressed", 0.140, -1.420, 1.880, -4, "#efb534")):
            paper(nm, w, (x, y, 0.002), (0, 0, a), curl=0.020, pin=c)


# ------------------------------------------------------------------ window, garden, lamps


def grass(pts, w, a="#4a7a26", b="#b3c455", across=(1, 0, 0), n=4):
    """One blade, along pts: folded down its middle, and going to a point."""
    P = curve(pts, n)
    A, v, t, last = Vector(across), [], [], len(P) - 1
    for i, p in enumerate(P):
        d, k = (P[min(i + 1, last)] - P[max(i - 1, 0)]).normalized(), i / last
        s = (A - d * A.dot(d)).normalized()
        q, ww = s.cross(d), 0.5 * w * (1 - k**2.4) * (0.7 + 0.3 * min(1, 3 * k))
        v += [p - s * ww, p - q * 0.3 * ww, p + s * ww]
        c = mixc(a, b, k)
        t += [c, tuple(0.85 * x for x in c), c]
    f = [(3 * i + j, 3 * i + j + 1, 3 * i + j + 4, 3 * i + j + 3) for i in range(last) for j in (0, 1)]
    M.mesh(v, f, "leaf", tint=t, smooth=True, jitter=False)


def ladybird(at, rot, r=0.058):
    """As it is out there: in here it is the size of a clog."""
    with M.at(at, rot):
        M.ball(r, (0, r * 0.45, 0), "white_gloss", seg=16, rings=9, squash=0.80, tint="#e2461f")
        shell = lambda a, b, k=1.0: Vector((math.sin(a) * math.cos(b), 0.80 * math.sin(b), math.cos(a) * math.cos(b))) * r * k
        for a, b, k in ((0.75, 0.70, 0.22), (-0.75, 0.70, 0.22), (1.75, 0.62, 0.24), (-1.75, 0.62, 0.24), (2.62, 0.45, 0.20), (-2.62, 0.45, 0.20), (0.0, 1.05, 0.20)):
            p = shell(a, b, 1.012)
            q = Vector((p.x, p.y / 0.64, p.z)).normalized()
            dot(r * k, p + Vector((0, r * 0.45, 0)), "black_gloss", rot=tuple(math.degrees(c) for c in Vector((0, 1, 0)).rotation_difference(q).to_euler()), seg=8)
        M.tube([shell(0, b, 1.006) + Vector((0, r * 0.45, 0)) for b in (1.0, 1.57, 2.2, 2.9)], 0.0011, "black_gloss", seg=3, caps=False)
        M.ball(r * 0.46, (0, r * 0.42, r * 0.86), "black_gloss", seg=10, rings=6)
        for sx in (-1, 1):
            M.ball(r * 0.13, (sx * r * 0.27, r * 0.60, r * 1.16), "white_gloss", seg=6, rings=4)
            M.tube([(sx * r * 0.14, r * 0.55, r * 1.24), (sx * r * 0.30, r * 0.66, r * 1.48)], 0.0018, "black_gloss", seg=3)
            for z in (0.45, 0.0, -0.45):
                M.tube([(sx * r * 0.72, r * 0.30, z * r), (sx * r * 1.12, r * 0.26, z * r * 1.25), (sx * r * 1.20, 0.001, z * r * 1.35)], 0.0026, "black_gloss", seg=3, caps=False)


def wasp(at, rot, L=0.26):
    """It has read the label."""
    with M.at(at, rot, L):
        with crisp(lambda p, i: ("#f6c11c", "#1d1713")[(i // 10) % 3 == 2] if i // 10 < 11 else "#1d1713"):
            limb([(0, 0.13, -0.07), (0, 0.14, -0.16), (0, 0.115, -0.32), (0, 0.055, -0.46), (0, 0.005, -0.545)], [0.018, 0.088, 0.100, 0.064, 0.004], "white_gloss", seg=10, n=3)
        M.ball(0.088, (0, 0.145, 0.045), "black_gloss", seg=12, rings=7, squash=0.92, tint="#2a211b")
        M.ball(0.064, (0, 0.120, 0.170), "white_gloss", seg=10, rings=6, squash=1.1, tint="#f6c11c")
        for sx in (-1, 1):
            M.ball(0.030, (sx * 0.045, 0.142, 0.190), "black_gloss", seg=7, rings=5, squash=1.5)
            M.tube([(sx * 0.018, 0.165, 0.218), (sx * 0.055, 0.215, 0.270), (sx * 0.085, 0.190, 0.345)], 0.0075, "black_gloss", seg=4, smooth_path=2)
            dot(0.028, (sx * 0.050, 0.212, 0.060), "white_gloss", rot=(0, 0, -sx * 30), tint="#f6c11c", seg=6)
            for z0, x1, z1 in ((0.085, 0.16, 0.20), (0.040, 0.20, 0.03), (-0.005, 0.18, -0.17)):
                M.tube([(sx * 0.05, 0.095, z0), (sx * x1 * 0.72, 0.135, z0 + (z1 - z0) * 0.5), (sx * x1, 0.0, z1)], 0.0085, "white_gloss", seg=4, caps=False, tint="#d99a18")
            wing = [(0.03, 0.06), (0.10, -0.02), (0.135, -0.16), (0.120, -0.33), (0.075, -0.43), (0.035, -0.38), (0.018, -0.18)]
            M.mesh([(sx * x, 0.205 + 0.05 * (x - 0.03) - 0.10 * z * (z < 0) * 0.5, z) for x, z in wing], [tuple(range(7))[:: -sx]], "glass")
            M.tube([(sx * x, 0.206 + 0.05 * (x - 0.03) - 0.10 * z * (z < 0) * 0.5, z) for x, z in wing[:5]], 0.0045, "walnut", seg=3, caps=False)


OUTDOORS = "casements"  # a part of their own: see what lights() says about the sun


def casement(w, h, panes=3, mat="white_wood"):
    """One half of a window. It hangs at x = 0 and reaches to x = w."""
    t, d = 0.044, 0.030
    for x in (t / 2, w - t / 2):
        M.box((t, h, d), (x, h / 2, 0), mat, bevel=0.004)
    for y in (t / 2, h - t / 2):
        M.box((w - 2 * t, t, d), (w / 2, y, 0), mat, bevel=0.004, skip="lr")
    for k in range(1, panes):
        M.box((w - 2 * t, 0.020, 0.022), (w / 2, t + (h - 2 * t) * k / panes, 0), mat, bevel=0, skip="lr")
    M.quad((w - 2 * t, h - 2 * t), (w / 2, h / 2, 0), "glass")


def niche(w, h, deep):
    """The boards that line a window's hole, from the room to the far side of
    the wall. x and y are in the opening, z = 0 is the face of the wall."""
    white = "white_wood"
    for sx in (-1, 1):
        M.box((0.024, h, deep), (sx * (w / 2 + 0.010), 0, -deep / 2), white, skip="tbk" + ("l" if sx < 0 else "r"), bevel=0.003)
    for sy in (-1, 1):
        M.box((w, 0.024, deep), (0, sy * (h / 2 + 0.010), -deep / 2), white, skip="lrk" + ("b" if sy < 0 else "t"), bevel=0.003)
    for sx in (-1, 1):  # what the casements shut against
        M.box((0.018, h, 0.020), (sx * (w / 2 - 0.009), 0, -deep + 0.050), white, skip="tb" + ("l" if sx < 0 else "r"), bevel=0.003)
    M.box((w - 0.036, 0.018, 0.020), (0, h / 2 - 0.009, -deep + 0.050), white, skip="tlr", bevel=0.003)


def window():
    """Two of them over the bench, wide open, each half swung out into the grass."""
    white, deep = "white_wood", 0.205
    # both are open. The big one has two leaves: the other lies back against the
    # boards outside, where nobody sees it
    for (x, y, w, h), leaves, a in ((WIN, 2, 98), (NEXT, 1, 106)):
        with M.at((x, y, -2.2)):
            niche(w, h, deep)
            with M.at((w / 2 - 0.004, -h / 2 + 0.006, -deep - 0.006), (0, a, 0)), M.part(OUTDOORS):
                casement(w / leaves - 0.006, h - 0.012)
                M.lathe([(0.011, 0), (0.011, 0.004), (0.006, 0.008), (0, 0.009)], (w / leaves - 0.028, h * 0.44, -0.015), "brass", rot=(-90, 0, 0), seg=8)
            # the hook that holds it against the breeze
            a, r = math.radians(a), w / leaves * 0.55
            far = Vector((w / 2 + r * math.cos(a), -h / 2 + 0.030, -deep - 0.006 - r * math.sin(a)))
            M.tube([far, far.lerp(Vector((w / 2 - 0.20, -h / 2 + 0.008, -deep + 0.040)), 0.5) + Vector((0, 0.004, 0)), (w / 2 - 0.20, -h / 2 + 0.008, -deep + 0.040)], 0.0034, "brass", seg=5)
            for sx in (-1, 1):
                slab(0.072, h + 0.02, 0.024, (sx * (w / 2 + 0.034), 0, 0), white, bevel=0.004)
        cut([(-w / 2 - 0.090, 0), (w / 2 + 0.090, 0), (w / 2 + 0.090, 0.062), (0.12, 0.086), (0, 0.098), (-0.12, 0.086), (-w / 2 - 0.090, 0.062)], 0.030, (x, y + h / 2 + 0.008, -2.185), white, bevel=0.005, grain="x")
        M.box((w + 0.20, 0.028, 0.190), (x, y - h / 2 + 0.002, -2.115), white, bevel=0.006, skip="k")
        slab(w + 0.14, 0.050, 0.020, (x, y - h / 2 - 0.036, -2.190), white, bevel=0.004, grain="x")
        # a strip of an old summer dress along the top; the breeze has it
        W, top = w + 0.07, y + h / 2 - 0.020
        M.tube([(x - W / 2 - 0.02, top + 0.006, -2.146), (x, top, -2.143), (x + W / 2 + 0.02, top + 0.006, -2.146)], 0.0040, "brass", seg=5)
        nu, nv = round(W / 0.0235), 4
        o = rnd(0, 6)
        with crisp(lambda p, i: ("#fbf3df", "#f3cf63", "#e8ae2e")[((i % nu) // 2 % 2) + ((i // nu) % 2)]):
            M.sheet(lambda s, t: (x + (s - 0.5) * W, top - (0.098 + 0.012 * abs(math.sin(s * nu * math.pi / 4))) * (1 - t) + 0.006 * (t > 0.99), -2.138 + (1 - t) * (0.022 + 0.030 * math.sin(s * 5 + o) ** 2) + 0.009 * math.sin(s * 62 + o) * (1.1 - 0.6 * t)), nu, nv, "cloth", two_sided=True, thick=0.002)


def outside():
    """What grows right under the windows. One daisy has come up past the sill,
    and looks over the maker's shoulder to see how he does it."""
    P = plants
    g = P.Plant()
    at = np.array(DAISY)
    look = P.toward((0.34, 0.06, 0.94))
    g.put(P.daisy_head(R, 0.44, 21, seg=3), at, look)
    back = at - look @ np.array([0, 0.06, 0])
    g.put(P.tube(curve([(0.70, -0.46, -2.92), (0.72, 0.60, -2.93), (0.80, 1.34, -2.86), tuple(back * 0.6 + np.array([0.80, 1.52, -2.78]) * 0.4), tuple(back)], 3), np.linspace(0.042, 0.030, 13), 6, "#3f6a25", "#7ba445"))
    # a clover by the other window, and what is left of it lower down
    c = np.array(CLOVER)
    g.put(P.clover_head(R, 0.26, True, 60), c, P.toward((-0.15, 0.8, 0.55)))
    g.put(P.tube(curve([(1.88, -0.46, -2.84), (1.84, 0.60, -2.82), (1.925, 1.30, -2.71)], 4), np.linspace(0.034, 0.026, 9), 5, "#46752b", "#74a044"))
    g.put(P.clover_leaf(0.40, seg=4), (1.915, 1.170, -2.720), P.turn("y", 0.7))
    M.grow(g)
    for pts, w in (([(1.40, -0.46, -2.72), (1.42, 0.9, -2.74), (1.455, 1.75, -2.78), (1.54, 2.45, -2.90)], 0.085),
                   ([(1.30, -0.46, -2.98), (1.26, 0.9, -2.95), (1.14, 1.9, -3.00), (0.92, 2.60, -3.12)], 0.095),
                   ([(1.70, -0.46, -3.04), (1.68, 0.7, -3.05), (1.59, 1.35, -3.09), (1.42, 1.86, -3.17), (1.22, 2.00, -3.28)], 0.070),
                   ([(2.52, -0.46, -2.86), (2.46, 0.9, -2.90), (2.34, 1.8, -2.98), (2.14, 2.5, -3.14)], 0.090),
                   ([(2.02, -0.46, -3.05), (2.08, 0.9, -3.06), (2.20, 1.7, -3.14), (2.46, 2.4, -3.30)], 0.080)):
        grass(pts, w)
    # and a blade that has come in, with somebody on it
    way = [(2.30, -0.46, -2.66), (2.26, 0.62, -2.62), (2.20, 1.17, -2.44), (2.13, 1.335, -2.20), (2.05, 1.235, -1.96), (2.00, 1.060, -1.84)]
    grass(way, 0.100, n=5)
    ladybird((2.118, 1.337, -2.158), (18, 196, 4))


def wasp_trap():
    """A jam jar with something sweet in it. Whoever made it had never seen a wasp."""
    with M.at((2.005, WIN[1] - WIN[3] / 2 + 0.017, -2.095)):
        r, h = 0.040, 0.100
        M.lathe([(0, 0.004), (r * 0.9, 0.004), (r * 0.9, 0.040), (0, 0.041)], (0, 0, 0), "white_gloss", seg=12, tint="#d9702a")
        M.lathe([(0, 0.002), (r, 0.006), (r, h * 0.80), (r * 0.80, h * 0.90), (r * 0.84, h)], (0, 0, 0), "glass", seg=14)
        M.tube([(r * 0.86 * math.cos(2 * math.pi * k / 14), h, r * 0.86 * math.sin(2 * math.pi * k / 14)) for k in range(15)], 0.0032, "glass", seg=4, caps=False)
        label("wasps", 0.058, 0.030, (0.004, 0.054, r + 0.0008), (0, 0, -3))
        wasp((0.150, 0, 0.020), (0, -74, 0))


def side_window():
    """The one behind the ladder. It goes down to one's knees, so whoever is in a
    hurry to get out takes it for a door. The evening comes in the same way, low
    and long, right across the floor."""
    z, y, w, h = SIDE
    white, deep = "white_wood", 0.205
    with M.at((2.6, y, z), (0, -90, 0)):
        niche(w, h, deep)
        for sx, a in ((-1, 100), (1, -100)):
            with M.at((sx * (w / 2 - 0.004), -h / 2 + 0.006, -deep - 0.004), (0, a if sx < 0 else 180 + a, 0)), M.part(OUTDOORS):
                casement(w / 2 - 0.006, h - 0.012, panes=4)
        for sx in (-1, 1):
            slab(0.066, h + 0.02, 0.022, (sx * (w / 2 + 0.031), 0, 0), white, bevel=0.004)
        slab(w + 0.16, 0.040, 0.026, (0, h / 2 + 0.028, 0), white, bevel=0.004, grain="x")
        M.box((w + 0.18, 0.026, 0.120), (0, -h / 2 + 0.001, 0.040), white, bevel=0.006, skip="k")
        slab(w + 0.10, 0.044, 0.018, (0, -h / 2 - 0.034, 0), white, bevel=0.004, grain="x")


def spring(a, b, r, turns, mat="tin"):
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    s = d.cross(Vector((0, 0, 1))).normalized()
    u = s.cross(d)
    n = turns * 5
    M.tube([a + (b - a) * (k / n) + (s * math.cos(k * math.pi / 2.5) + u * math.sin(k * math.pi / 2.5)) * r for k in range(n + 1)], 0.0017, mat, seg=3)


LAMP_HEAD, LAMP_AIM = Vector((1.475, 1.700, -1.360)), Vector((1.190, 1.20, -1.68))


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
        spring(a + d * 0.04, a + d * 0.21, 0.0080, 6)
    for p, r in ((foot, 0.020), (elbow, 0.026), (LAMP_HEAD, 0.018)):
        M.cyl(r, 0.022, p, "brass", rot=(90, 0, 0), seg=14, bevel=0.003)
        M.cyl(r * 0.4, 0.034, p, "tin", rot=(90, 0, 0), seg=8, bevel=0.002)
    d = (LAMP_AIM - LAMP_HEAD).normalized()
    q = Vector((0, -1, 0)).rotation_difference(d).to_euler()
    with M.at(LAMP_HEAD + d * 0.012, tuple(math.degrees(v) for v in q)):
        M.lathe([(0.088, -0.150), (0.082, -0.135), (0.050, -0.072), (0.042, -0.040), (0.026, -0.012), (0.020, 0.0), (0, 0.002)], (0, 0, 0), "brass", seg=18)
        with beside_a_bulb():
            M.lathe([(0, -0.030), (0.036, -0.044), (0.046, -0.074), (0.078, -0.136), (0.086, -0.150)], (0, 0, 0), "white_gloss", seg=18)
        M.ball(0.024, (0, -0.110, 0), "bulb", seg=12, rings=8)
        M.tube([(0, 0.0, 0), (0, 0.018, 0), (0.012, 0.028, 0)], 0.005, "brass", seg=6)
    M.anchor("bench_lamp", LAMP_HEAD + d * 0.16)
    # its flex sags back to the wall
    M.tube([LAMP_HEAD + Vector((0.01, 0.02, 0)), (1.60, 1.560, -1.50), elbow + Vector((0.01, -0.03, 0.02)), (1.745, 1.20, -1.80), (1.735, 0.98, -1.98), (1.730, 1.02, -2.19)], 0.0032, "black_gloss", seg=5, smooth_path=5, tint="#6a4a30")


PEND = Vector((0.60, H - 0.015, 0.30))  # where the big lamp hangs from
RIM = 1.885


def pendant():
    x, y, z = PEND
    with M.part("lamp", origin=PEND):
        M.lathe([(0.0, -0.030), (0.020, -0.028), (0.045, -0.006), (0.048, 0.0)], (x, y, z), "white_gloss", seg=18)
        M.tube([(x, y - 0.02, z), (x, RIM + 0.17, z)], 0.0042, "cloth", seg=6, tint="#7a3a2a")
        with M.at((x, RIM, z)):
            M.lathe([(0.016, 0.140), (0.024, 0.146), (0.024, 0.176), (0.012, 0.186), (0, 0.187)], (0, 0, 0), "brass", seg=16)
            shade = "#eab43a"
            M.lathe([(0.212, 0.0), (0.214, 0.004), (0.206, 0.014), (0.150, 0.052), (0.085, 0.082), (0.048, 0.104), (0.036, 0.128), (0.026, 0.144), (0.0, 0.146)], (0, 0, 0), "white_gloss", seg=28, tint=["#f6f0e0", "#f6f0e0"] + [shade] * 7)
            with beside_a_bulb():
                M.lathe([(0, 0.110), (0.040, 0.098), (0.082, 0.076), (0.147, 0.046), (0.203, 0.009), (0.212, 0.0)], (0, 0, 0), "white_gloss", seg=28)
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


# ================================================================== in from the garden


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
        sheet_folds((0, 0, -0.045), (0, 0, 0), wide, deep, L, 9, col, mat, nv=7, seed=z * 7)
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


def sun_hat(z, r=0.130, band="#3f86b0", tip=-72, y=1.245, wide=1.62):
    """Straw, and older than whoever wears it."""
    with M.at((-2.526, y, z), (0, 0, tip)):
        a, b = "#e2cd97", "#cbb378"
        with crisp(lambda p, i: {2: b, 3: mixc(a, b, 0.4), 5: band, 8: mixc(a, b, 0.3)}.get(i // 22, a)):
            M.lathe([(r * 0.96, 0.010), (r * 1.3, 0.004), (r * wide, 0.010), (r * wide, 0.016), (r * 1.3, 0.012), (r * 1.00, 0.020), (r * 0.985, 0.050), (r * 0.98, 0.0505), (r * 0.94, 0.090), (r * 0.72, 0.126), (r * 0.35, 0.138), (0, 0.139)], (0, 0, 0), "cloth", seg=22)
        for k in range(3):  # the edge has begun to go
            q = rnd(-1.0, 1.0) + math.pi / 2
            p = Vector((r * wide * math.sin(q), 0.012, r * wide * math.cos(q)))
            M.tube([p * 0.97, p * 1.06 + Vector((0, 0.006, 0)), p * 1.10 + Vector((0, -0.004, 0.010))], 0.0014, "cloth", seg=3, tint=a)


def harebell_hat(z):
    """Life size a harebell is as wide as a hat, so that is what it is."""
    def f(s, t):
        a = 2 * math.pi * s
        lobe = max(0.0, math.cos(a * 2.5) ** 2) ** 0.7
        k = max(0.0, (t - 0.62) / 0.38)
        r = 0.118 * math.sin(min(1.0, t * 1.9) * math.pi / 2) ** 0.75 + 0.070 * k**1.6 + 0.010 * lobe * k
        return (r * math.sin(a), 0.205 - 0.170 * t - (0.050 * lobe - 0.018) * k, r * math.cos(a))

    with M.at((-2.520, 1.245, z), (0, 0, -70)):
        M.sheet(f, 20, 7, "white_gloss", tint=lambda s, t: mixc(mixc("#6a78cc", "#9fb0ee", t), "#5563b8", 0.55 * max(0.0, math.cos(10 * math.pi * s)) ** 6), two_sided=True, thick=0.003)
        for i in range(5):
            a = i * 2 * math.pi / 5
            M.tube([(0.012 * math.sin(a), 0.206, 0.012 * math.cos(a)), (0.060 * math.sin(a), 0.205, 0.060 * math.cos(a)), (0.100 * math.sin(a), 0.172, 0.100 * math.cos(a))], [0.006, 0.0042, 0.0012], "white_gloss", seg=3, tint="#8a9c58")
        M.tube([(0, 0.200, 0), (0.004, 0.240, 0.004), (0.022, 0.268, 0.010)], 0.0060, "white_gloss", seg=5, tint="#8a9c58", smooth_path=2)


def satchel(z):
    """Bread, a towel, and a stone that looked like a duck."""
    with M.at((-2.548, 0.925, z), (0, 90, 0)):
        hide, dark = "#b9793c", "#7d4b24"
        M.box((0.185, 0.150, 0.062), (0, 0, 0), "white_gloss", bevel=0.014, seg=2, tint=hide)
        cut(curve([(-0.096, 0.082), (0.096, 0.082), (0.094, 0.0), (0.060, -0.040), (0, -0.050), (-0.060, -0.040), (-0.094, 0.0)], 2, closed=True), 0.006, (0, 0, 0.0345), "white_gloss", bevel=0.002, tint=mixc(hide, "#ffffff", 0.08))
        for sx in (-1, 1):
            M.box((0.014, 0.070, 0.005), (sx * 0.048, -0.030, 0.0390), "white_gloss", bevel=0.001, tint=dark)
            M.box((0.020, 0.014, 0.004), (sx * 0.048, -0.040, 0.0420), "brass", bevel=0.001)
            ribbon([(sx * 0.090, 0.045, 0.0), (sx * 0.085, 0.120, 0.002), (sx * 0.040, 0.330, 0.010), (sx * 0.004, 0.462, 0.040)], 0.014, 0.004, "white_gloss", across=(0, 0, 1), n=3, tint=dark)
        # the towel, rolled, on its way out
        with crisp(lambda p, i: ("#f3ead6", "#d9776a")[int((p.x + 0.2) * 34) % 2]):
            M.tube([(-0.080 + 0.016 * k, 0.088, -0.004) for k in range(12)], 0.026, "cloth", seg=9)


def swim_ring(z):
    with M.at((-2.522, 1.302, z), (0, 90, 4)):
        R_, r, n = 0.138, 0.047, 24
        with crisp(lambda p, i: ("#d9684f", "#f6efdc")[(i // 12) // 3 % 2]):
            M.tube([(R_ * math.sin(2 * math.pi * k / n), R_ * math.cos(2 * math.pi * k / n), 0) for k in range(n + 1)], r, "white_gloss", seg=12, caps=False)
        M.lathe([(0.008, 0), (0.008, 0.012), (0.010, 0.013), (0.010, 0.020), (0, 0.021)], (0.094, 0.064, 0.026), "white_gloss", rot=(60, 40, 0), seg=8, tint="#f0c14c")


def boot(at, rot, col, h=0.215, sole="#e9dcc0", band="#f6efdc"):
    """A rubber boot, toe toward z."""
    with M.at(at, rot):
        limb([(0, h, 0), (0, h * 0.72, 0.002), (0, 0.075, 0.0), (0, 0.050, 0.030), (0, 0.047, 0.080), (0, 0.040, 0.122), (0, 0.036, 0.138)], [0.041, 0.040, 0.040, 0.044, 0.038, 0.029, 0.006], "white_gloss", seg=10, n=2, flat=0.92, tint=col, up=(0, 0, 1))
        cut(curve([(-0.030, -0.045), (0.030, -0.045), (0.032, 0.02), (0.040, 0.085), (0.026, 0.138), (0, 0.149), (-0.026, 0.138), (-0.040, 0.085), (-0.032, 0.02)], 1, closed=True), 0.016, (0, 0.012, 0), "white_gloss", rot=(90, 0, 0), bevel=0.003, tint=sole)
        M.lathe([(0.0415, -0.022), (0.0440, -0.020), (0.0440, -0.002), (0.0415, 0.0), (0.0365, -0.001), (0.034, -0.050), (0, -0.052)], (0, h + 0.004, 0), "white_gloss", seg=12, tint=[band] * 4 + [mixc(col, "#000000", 0.35), "#2a221a", "#2a221a"])
        M.tube([(0, h - 0.004, -0.043), (0, h + 0.022, -0.050), (0, h + 0.022, -0.040), (0, h - 0.004, -0.037)], 0.0030, "white_gloss", seg=4, tint=col)


def clog(at, rot, col="#a8642f"):
    """Leather over a wooden sole, toe toward z. They are quick to step out of."""
    with M.at(at, rot):
        sole = curve([(-0.026, -0.060), (0.026, -0.060), (0.029, 0.00), (0.037, 0.055), (0.026, 0.104), (0, 0.115), (-0.024, 0.104), (-0.037, 0.055), (-0.029, 0.00)], 1, closed=True)
        cut(sole, 0.018, (0, 0.021, 0), "pine", rot=(90, 0, 0), bevel=0.004, tint="#dfb98a")
        M.box((0.050, 0.014, 0.046), (0, 0.007, -0.034), "pine", bevel=0, skip="t", tint="#c99f6c")
        M.box((0.056, 0.012, 0.050), (0, 0.007, 0.056), "pine", bevel=0, skip="t", tint="#c99f6c")
        # the upper: half a cone from the instep to the toe
        def f(s, t):
            a = math.pi * s
            r = (0.034 + 0.004 * math.sin(math.pi * t)) * math.sqrt(max(0.0, 1 - max(0.0, (t - 0.45) / 0.56) ** 2.2))
            return (-math.cos(a) * r, 0.030 + math.sin(a) ** 0.8 * r * (1.30 - 0.35 * t), 0.008 + 0.102 * t)
        M.sheet(f, 7, 5, "white_gloss", tint=lambda s, t: mixc(col, "#000000", 0.3 if t < 0.05 or s in (0, 1) else 0.0), two_sided=True, thick=0.004)


def hooks():
    M.box((0.020, 0.078, 1.98), (-2.588, 1.375, 0.52), "pine", tint="#b98a5c", bevel=0.005, skip="l")
    for z in (-0.36, -0.02, 0.32, 0.68, 1.02, 1.42):
        M.lathe([(0.013, 0), (0.0085, 0.012), (0.0075, 0.050), (0.0135, 0.062), (0.0130, 0.074), (0, 0.078)], (-2.578, 1.372, z), "pine", rot=(0, 0, -78), seg=7, tint="#8f5f38")
    sun_hat(-0.36)
    satchel(-0.02)
    # it is June: one raincoat is enough
    coat(0.32, "#efe3c6", 0.54, mat="white_gloss", lining="#d98a86")
    # a towel that has been to the lake and back
    with crisp(lambda p, i: ("#f4ead6", "#f4ead6", "#3c6f9c", "#f4ead6", "#d9776a", "#f4ead6", "#3c6f9c", "#f4ead6", "#f4ead6", "#3c6f9c")[(i // 26) % 10]):
        sheet_folds((-2.545, 1.392, 0.680), (0, 90, 0), lambda t: 0.090 + 0.030 * t, lambda t: 0.050 + 0.020 * t, 0.50, 7, "#f4ead6", nv=8, seed=2.0)
    harebell_hat(1.02)
    swim_ring(1.42)


def boots():
    """One of them has been standing out in the rain, and something has come up in it."""
    with M.at((-2.420, 0, 0.410)):
        for x in (-0.105, -0.035, 0.035, 0.105):
            M.box((0.042, 0.016, 0.50), (x, 0.128, 0), "pine", bevel=0.004, vary=0.1, tint="#d3ab7c")
        for z in (-0.20, 0.20):
            M.box((0.28, 0.020, 0.030), (0, 0.110, z), "pine", bevel=0.003, tint="#b98a5c")
            for x in (-0.12, 0.12):
                M.box((0.026, 0.110, 0.030), (x, 0.055, z), "pine", bevel=0.003, tint="#b98a5c", skip="b")
        for z, a in ((-0.185, 84), (-0.100, 97)):
            clog((-0.01 + rnd(-0.01, 0.01), 0.136, z), (0, a, 0), "#3f7fa6")
        for z, a, x in ((0.045, 80, -0.035), (0.170, 96, -0.020)):
            boot((x, 0.136, z), (0, a, 0), "#e9ab26")
        # a clover, life size, in the right one: nobody has the heart
        P = plants
        g = P.Plant()
        c = np.array([0.085, 0.760, 0.215])
        look = P.toward((0.55, 0.75, 0.40))
        foot = np.array([-0.020, 0.300, 0.170])
        g.put(P.clover_head(R, 0.185, True, 54), c, look)
        g.put(P.tube(curve([tuple(foot), (-0.010, 0.440, 0.172), (0.030, 0.580, 0.190), tuple(c - look @ np.array([0, 0.06, 0]))], 3), np.linspace(0.021, 0.016, 10), 5, "#55802f", "#8cae4e"))
        g.put(P.clover_leaf(0.200, seg=3), (0.000, 0.480, 0.175), P.turn("y", 1.1) @ P.turn("z", -0.35))
        M.grow(g)
        # and somebody has gone to sleep on it
        up, ahead = Vector((0.30, 0.92, 0.26)).normalized(), Vector((1.0, -0.30, 0.35))
        ahead = (ahead - up * ahead.dot(up)).normalized()
        bed = Matrix((up.cross(ahead), up, ahead)).transposed().to_euler()
        bumblebee(Vector(c) + up * 0.172, tuple(math.degrees(q) for q in bed), 0.95)


def bumblebee(at, rot, k=1.0):
    """Gone to sleep where it was working. In the evening one finds them everywhere."""
    with M.at(at, rot, k):
        with crisp(lambda p, i: ("#f3ecd8", "#f3ecd8", "#2b2420", "#2b2420", "#e9b02c", "#2b2420", "#2b2420", "#e9b02c", "#e9b02c", "#2b2420")[min(i // 10, 9)]):
            limb([(0, 0.060, -0.150), (0, 0.078, -0.105), (0, 0.088, -0.040), (0, 0.094, 0.020), (0, 0.092, 0.070), (0, 0.084, 0.108)], [0.012, 0.062, 0.084, 0.068, 0.070, 0.030], "cloth", seg=10, n=2)
        M.ball(0.036, (0, 0.066, 0.120), "cloth", seg=9, rings=6, tint="#2b2420")
        for sx in (-1, 1):
            M.tube([(sx * 0.014, 0.088, 0.142), (sx * 0.034, 0.100, 0.166), (sx * 0.050, 0.074, 0.184)], 0.0030, "black_gloss", seg=3)
            for z0, z1 in ((0.060, 0.090), (0.015, 0.005), (-0.030, -0.080)):
                M.tube([(sx * 0.040, 0.050, z0), (sx * 0.092, 0.060, (z0 + z1) / 2), (sx * 0.104, 0.004, z1)], 0.0055, "black_gloss", seg=3, caps=False)
            wing = [(0.014, 0.060), (0.050, 0.030), (0.092, -0.060), (0.096, -0.130), (0.066, -0.165), (0.030, -0.120), (0.010, 0.0)]
            M.mesh([(sx * x, 0.166 + 0.10 * (z - 0.06) * 0.35 - 0.25 * x, z) for x, z in wing], [tuple(range(7))[::sx]], "white_gloss", tint="#d9dcd2")


def bare_print(at, way, left, k=1.0):
    """A wet foot, all five toes of it. way: where it is going."""
    f = Vector((way[0], 0, way[1])).normalized()
    s = Vector((-f.z, 0, f.x)) * (-1 if left else 1)
    put = lambda px, py: Vector((at[0], 0.0022, at[1])) + (s * px + f * py) * k

    def spot(P):
        q = [put(*p) for p in P]
        if (q[1] - q[0]).cross(q[2] - q[0]).y < 0:
            q.reverse()
        M.mesh(q, [tuple(range(len(q)))], "wet")

    oval = lambda x, y, a, b, n: [(x + a * math.cos(2 * math.pi * i / n), y + b * math.sin(2 * math.pi * i / n)) for i in range(n)]
    spot(oval(0.003, -0.042, 0.018, 0.023, 7))
    spot([(0.000, -0.030), (0.021, -0.040), (0.026, 0.025), (0.006, 0.025)])
    spot(oval(-0.001, 0.034, 0.027, 0.021, 7))
    for x, y, r in ((-0.021, 0.066, 0.0095), (-0.005, 0.073, 0.0070), (0.007, 0.071, 0.0062), (0.017, 0.065, 0.0056), (0.026, 0.056, 0.0050)):
        spot(oval(x, y, r, r * 1.15, 5))


def out_of_the_bucket():
    """They have been swimming, all three, and ran to the stove without a towel."""
    def steps(path, stride, apart, k, late=0.0):
        P = curve(path, 8)
        run, want, n = 0.0, late, 0
        for a, b in zip(P, P[1:]):
            L = (b - a).length
            while run + L >= want:
                p, d = a.lerp(b, (want - run) / L), (b - a).normalized()
                side = -1 if n % 2 else 1
                yield p.x - d.y * apart * side, p.y + d.x * apart * side, (d.x + rnd(-0.12, 0.12), d.y + rnd(-0.12, 0.12)), n % 2 == 1, k
                want += stride * rnd(0.94, 1.06)
                n += 1
            run += L

    for q in steps([(0.33, 1.56), (0.02, 1.68), (-0.42, 1.60), (-0.95, 1.50), (-1.30, 1.22), (-1.50, 0.80), (-1.56, 0.30), (-1.52, -0.20), (-1.60, -0.72)], 0.235, 0.040, 1.0):
        bare_print(q[:2], q[2], q[3], q[4])
    for q in steps([(0.42, 1.68), (0.05, 1.84), (-0.45, 1.80), (-0.90, 1.68), (-1.16, 1.36), (-1.34, 1.02), (-1.44, 0.62), (-1.43, 0.10), (-1.37, -0.30), (-1.34, -0.70)], 0.165, 0.030, 0.68):
        bare_print(q[:2], q[2], q[3], q[4])
    for x, z, _, _, _ in steps([(0.46, 1.78), (0.10, 1.93), (-0.30, 1.72), (-0.72, 1.75), (-1.02, 1.62), (-1.22, 1.16), (-1.50, 1.00), (-1.52, 0.52), (-1.40, 0.20), (-1.44, -0.35), (-1.20, -0.74)], 0.052, 0.013, 1.0):
        M.mesh([(x + 0.0062 * math.sin(i * 1.2566), 0.0021, z + 0.0062 * math.cos(i * 1.2566)) for i in range(5)], [tuple(range(5))], "wet")
    for x, z, r in ((0.44, 1.60, 0.060), (0.36, 1.74, 0.034), (0.20, 1.60, 0.022), (-0.02, 1.76, 0.014), (-1.46, -0.60, 0.030), (-1.62, -0.66, 0.040)):
        blob((x, 0.0019, z), r, "wet", lift=0.0012, n=12, stretch=rnd(0.8, 1.4))


def croquet():
    """Five balls, five places, four mallets."""
    with M.at((1.930, 0, 1.420), (0, -27, 0)):
        k = dict(tint="#d9b07c", vary=0.05)
        M.box((0.470, 0.020, 0.150), (0, 0.034, 0), "pine", bevel=0.005, **k)
        for sx in (-1, 1):
            M.box((0.030, 0.024, 0.170), (sx * 0.190, 0.012, 0), "pine", bevel=0.004, skip="b", **k)
            M.box((0.022, 0.520, 0.056), (sx * 0.222, 0.300, -0.010), "pine", bevel=0.005, **k)
        for z in (-0.0225, 0.0225):
            M.box((0.424, 0.024, 0.022), (0, 0.540, z - 0.010), "pine", bevel=0.004, skip="lr", **k)
        for i, c in enumerate((SKY, MUSTARD, "#d9808f", "#f4ead4", "#2f4f86")):
            x = -0.160 + i * 0.080
            M.ball(0.0335, (x, 0.076, 0.030), "white_gloss", seg=12, rings=8, tint=c)
            if c != "#d9808f":  # that one is in the vise
                mallet((x, 0.587, -0.010), (0, 90 + rnd(-7, 7), rnd(-1, 1)), c, 0.500)
        # the hoops, and the post that everybody aims at
        for i in range(4):
            with M.at((0.250 + i * 0.007, 0.445 - i * 0.012, 0.018 - i * 0.012), (0, 82 + i * 5, 180 + rnd(-4, 4))):
                M.tube([(-0.036, 0.0, 0), (-0.036, 0.160, 0), (-0.030, 0.178, 0), (0.030, 0.178, 0), (0.036, 0.160, 0), (0.036, 0.0, 0)], 0.0030, "white_gloss", seg=4, tint="#f4efe2")
        M.cyl(0.0035, 0.060, (0.256, 0.272, 0.004), "iron", rot=(0, 0, 90), seg=6)


def deck_chair():
    """Somebody heavier than it looked. The patch is from a dress."""
    with M.at((-1.870, 0, 0.990), (0, 40, 0)):
        rail = lambda x, a, b, t=0.019, w=0.032: ribbon([(x, a[1], a[0]), (x, (a[1] + b[1]) / 2, (a[0] + b[0]) / 2), (x, b[1], b[0])], t, w, "pine", tint="#e3c296")
        F, B, S0, S1 = (0.370, 0.012), (-0.365, 0.680), (-0.320, 0.012), (0.305, 0.372)
        for sx in (-1, 1):
            rail(sx * 0.206, F, B)
            rail(sx * 0.180, S0, S1)
            rail(sx * 0.230, (-0.205, 0.535), (-0.262, 0.062), 0.016, 0.024)
            M.cyl(0.0085, 0.052, (sx * 0.206, 0.262, 0.098), "brass", rot=(0, 0, 90), seg=8)
            M.cyl(0.0070, 0.050, (sx * 0.217, 0.535, -0.205), "brass", rot=(0, 0, 90), seg=8)
        for w, (z, y), r in ((0.440, (B[0] + 0.012, B[1] - 0.012), 0.013), (0.386, (S1[0] - 0.010, S1[1] - 0.006), 0.013), (0.440, (F[0] - 0.060, F[1] + 0.055), 0.011), (0.386, (S0[0] + 0.050, S0[1] + 0.030), 0.011), (0.480, (-0.262, 0.064), 0.010)):
            M.cyl(r, w, (0, y, z), "pine", rot=(0, 0, 90), seg=8, tint="#e3c296")
        a, b = Vector((0, B[1] + 0.003, B[0] + 0.012)), Vector((0, S1[1] + 0.009, S1[0] - 0.010))

        def f(s, t, up=0.0):
            p = a.lerp(b, t)
            return Vector(((s - 0.5) * 0.335, p.y - 0.190 * math.sin(math.pi * t) ** 0.9 - 0.006 * math.cos((s - 0.5) * 2 * math.pi) * math.sin(math.pi * t), p.z)) + Vector((0, 0.90, 0.42)) * up

        stripes = ("#f6eedb", "#4b9cc2", "#f6eedb", "#2f6f96", "#f6eedb")
        with crisp(lambda p, i: stripes[i % 15 % 5]):
            M.sheet(f, 15, 9, "cloth", two_sided=True, thick=0.004)
        for z, y, r in ((a.z, a.y - 0.015, 0.0165), (b.z, b.y - 0.015, 0.0165)):  # it goes round both bars
            with crisp(lambda p, i: stripes[i // 6 % 5]):
                M.tube([(-0.1675 + 0.335 * k / 15, y, z) for k in range(16)], r, "cloth", seg=6, caps=False)
        # the patch: sewn on three sides, and the fourth has the needle in it
        g = lambda s, t: f(0.36 + 0.40 * s + 0.03 * t, 0.36 + 0.20 * t - 0.03 * s, 0.006 + 0.045 * max(0.0, s + (1 - t) - 1.35) ** 1.5)
        M.sheet(g, 6, 5, "cloth", tint="#efb534", two_sided=True, thick=0.002)
        for s, t in ((0.2, 0.25), (0.5, 0.18), (0.35, 0.55), (0.68, 0.48), (0.18, 0.80), (0.52, 0.84), (0.84, 0.76)):
            p, n = g(s, t), (g(s + 0.02, t) - g(s, t)).cross(g(s, t + 0.02) - g(s, t)).normalized()
            n = n if n.y > 0 else -n
            u = n.orthogonal().normalized()
            w = n.cross(u)
            M.mesh([p + n * 0.0040 + (u * math.cos(k * 1.2566) + w * math.sin(k * 1.2566)) * 0.0085 for k in range(5)], [tuple(range(5))], "cloth", tint="#fff8e6")
        for k in range(13):
            for P, Q in (((0.0, k / 13), (-0.055, k / 13 + 0.03)), ((k / 13, 1.0), (k / 13 + 0.03, 1.075))):
                M.tube([g(*P) + Vector((0, 0.002, 0.001)), g(*Q) + Vector((0, 0.001, 0.0))], 0.0013, "cloth", seg=3, tint="#c8455c", caps=False)
        q = g(0.62, 0.0)
        eye = q + Vector((0.040, 0.060, 0.045))
        M.tube([q + Vector((-0.016, -0.016, -0.012)), eye], [0.0006, 0.0020], "tin", seg=5)
        thread = curve([eye, eye + Vector((0.05, -0.02, 0.05)), eye + Vector((0.12, -0.16, 0.12)), (0.300, 0.050, 0.420), (0.318, 0.012, 0.452)], 4)
        M.tube(thread, 0.0013, "cloth", seg=3, tint="#c8455c", caps=False)
        with M.at((0.325, 0.016, 0.462), (0, 30, 0)):  # the reel it comes from
            M.lathe([(0, -0.030), (0.016, -0.030), (0.016, -0.025), (0.0095, -0.022), (0.0145, -0.018), (0.0145, 0.018), (0.0095, 0.022), (0.016, 0.025), (0.016, 0.030), (0, 0.030)], (0, 0, 0), "pine", rot=(0, 0, 90), seg=10, tint=["#e3c296"] * 4 + ["#c8455c"] * 2 + ["#e3c296"] * 4)


def little_blue(at, rot, k=1.0):
    """A common blue, which out there is a small butterfly."""
    fore = [(0.010, 0.030), (0.120, 0.150), (0.215, 0.185), (0.250, 0.150), (0.235, 0.060), (0.150, 0.000), (0.012, -0.012)]
    hind = [(0.012, -0.004), (0.110, -0.006), (0.190, -0.050), (0.200, -0.120), (0.150, -0.185), (0.070, -0.170), (0.012, -0.060)]
    with M.at(at, rot, k):
        limb([(0, 0, 0.060), (0, 0.006, 0.030), (0, 0.004, -0.030), (0, -0.004, -0.120)], [0.010, 0.016, 0.014, 0.004], "cloth", seg=7, n=2, tint="#6f7fb4")
        M.ball(0.015, (0, 0.004, 0.068), "cloth", seg=8, rings=6, tint="#5c6590")
        for sx in (-1, 1):
            M.tube([(sx * 0.006, 0.012, 0.078), (sx * 0.030, 0.050, 0.120), (sx * 0.048, 0.074, 0.168)], 0.0020, "black_gloss", seg=3)
            M.ball(0.0042, (sx * 0.049, 0.076, 0.171), "black_gloss", seg=5, rings=4)
            for wing, up, lift in ((hind, 50, 0.000), (fore, 44, 0.004)):
                c = (sum(p[0] for p in wing) / 7, sum(p[1] for p in wing) / 7)
                at3 = lambda p, d: (sx * (p[0] * math.cos(math.radians(up)) - d * math.sin(math.radians(up))), 0.006 + lift + p[0] * math.sin(math.radians(up)) + d * math.cos(math.radians(up)) - 0.10 * p[0] * p[0], p[1])
                ring_ = lambda k: [(c[0] + (p[0] - c[0]) * k, c[1] + (p[1] - c[1]) * k) for p in wing]
                for side, d in ((1, 0.0008), (-1, -0.0008)):
                    v = [at3(c, d)] + [at3(p, d) for k in (0.84, 0.91, 1.0) for p in ring_(k)]
                    fc = [(0, 1 + i, 1 + (i + 1) % 7) for i in range(7)] + [(q + i, q + 7 + i, q + 7 + (i + 1) % 7, q + (i + 1) % 7) for q in (1, 8) for i in range(7)]
                    inn, mid, edge, out = ("#c3d2fa", "#7f9aee", "#434f8c", "#fbf7ee") if side > 0 else ("#e0d5c0", "#c9b89b", "#b09c7c", "#fbf7ee")
                    flip = (Vector(v[2]) - Vector(v[0])).cross(Vector(v[1]) - Vector(v[0])).dot(Vector((-sx * math.sin(math.radians(up)), math.cos(math.radians(up)), 0))) * side > 0
                    M.mesh(v, [q[::-1] for q in fc] if flip else fc, "cloth", tint=[inn] + [mid] * 7 + [edge] * 7 + [out] * 7)


def gone_fishing():
    """A rod, a line that will be sorted out tomorrow, and a net that is a
    little small for what there is to catch."""
    a, b = Vector((-2.300, 0.0, -1.640)), Vector((-2.475, 1.980, -2.110))
    pts, rad = [], []
    for i in range(7):  # bamboo: thicker at every joint
        t = i / 7
        for dt, k in ((0.0, 1.35), (0.012, 1.0), (0.125, 0.94)):
            pts.append(a.lerp(b, t + dt))
            rad.append((0.0125 - 0.0085 * (t + dt)) * k)
    with crisp(lambda p, i: "#8f6a34" if (i // 6) % 3 == 0 else "#dcb768"):
        M.tube(pts + [b], rad + [0.0035], "white_gloss", seg=6)
    M.tube([a.lerp(b, 0.02), a.lerp(b, 0.16)], 0.0155, "cloth", seg=8, tint="#2f6f96")
    # the line: a turn from the tip into the knot of the year, and the float below it
    line = dict(seg=3, tint="#eef3f0", caps=False)
    o = a.lerp(b, 0.87) + Vector((0.040, -0.010, 0.075))
    M.tube([b, b.lerp(o, 0.4) + Vector((0.045, 0.045, 0.045)), o + Vector((0.01, 0.05, 0))], 0.0013, "cloth", smooth_path=3, **line)
    knot = []
    for i in range(54):
        q = Vector((math.sin(i * 1.9 + 0.4 * math.sin(i * 0.7)), math.cos(i * 1.37), math.sin(i * 2.53 + 1))) * (0.030 + 0.030 * noise.noise((i * 0.37, 2.0, 0.5)) + 0.014)
        knot.append(o + Vector((q.x * 1.1, q.y * 0.85, q.z * 0.8)))
    M.tube(knot, 0.0015, "cloth", smooth_path=2, **line)
    fl = o + Vector((0.018, -0.185, 0.030))
    M.tube([o + Vector((0, -0.03, 0)), o + Vector((0.016, -0.09, 0.016)), fl + Vector((0, 0.05, 0))], 0.0013, "cloth", **line)
    M.lathe([(0, -0.055), (0.0035, -0.050), (0.0035, -0.032), (0.014, -0.022), (0.021, -0.002), (0.021, 0.000), (0.014, 0.022), (0.0035, 0.032), (0.0035, 0.055), (0, 0.056)], fl, "white_gloss", seg=10, rot=(6, 0, 10), tint=["#f4ead4"] * 5 + ["#d9684f"] * 3 + ["#f4ead4"] * 2)
    h0 = fl + Vector((0.008, -0.058, 0.004))
    M.tube([h0, h0 + Vector((0.002, -0.050, 0)), h0 + Vector((0.010, -0.064, 0.004)), h0 + Vector((0.020, -0.054, 0.006)), h0 + Vector((0.019, -0.042, 0.005))], 0.0016, "tin", seg=4, smooth_path=2)
    # what the net is for. It has understood that, and sits on the rod
    d = (b - a).normalized()
    n = Vector((0.22, 0.10, 1.0))
    n = (n - d * n.dot(d)).normalized()
    sit = Matrix((n.cross(d), n, d)).transposed().to_euler()
    little_blue(a.lerp(b, 0.535) + n * 0.014, tuple(math.degrees(q) for q in sit), 0.90)

    # the net
    a, b = Vector((-2.150, 0.0, -1.930)), Vector((-2.385, 0.780, -2.095))
    M.tube([a, b], 0.0095, "pine", seg=7, tint="#d9ae74")
    up = (b - a).normalized()
    side = up.cross(Vector((0.10, 0.05, 1))).normalized()
    out = side.cross(up)
    out = -out if out.z < 0 else out
    r = 0.130
    c = b + up * r
    hoop = [c + (side * math.cos(q) + up * math.sin(q)) * r for q in np.linspace(-math.pi / 2, 1.5 * math.pi, 21)]
    M.tube(hoop, 0.0045, "tin", seg=5, caps=False)

    def bag(s, t):
        q = 2 * math.pi * s
        p = c + (side * math.cos(q) + up * math.sin(q)) * r * (1 - t) ** 0.55
        return p + out * 0.135 * math.sin(min(1.0, t * 1.15) * math.pi / 2) + Vector((0, -0.255 * t**1.5, 0)) + out * 0.010 * math.sin(q * 6) * t

    with crisp(lambda p, i: ("#eef3ea", "#cfdccd")[(i % 24 + i // 24) % 2]):
        M.sheet(bag, 24, 7, "cloth", two_sided=True, thick=0.0016)


def came_in():
    # mat by the door, with half the garden on it
    with M.at((-1.42, 0, 1.88), (0, -4, 0)):
        M.box((0.66, 0.016, 0.36), (0, 0.009, 0), "cloth", tint="#a98355", bevel=0.004, skip="b")
        for z in (-0.145, 0.145):
            M.box((0.62, 0.002, 0.018), (0, 0.0175, z), "cloth", tint="#3c6f8f", bevel=0, skip="b")
        for sx in (-1, 1):
            M.box((0.018, 0.002, 0.31), (sx * 0.30, 0.0175, 0), "cloth", tint="#3c6f8f", bevel=0, skip="b")
        for _ in range(16):  # cut grass
            x, z, a, L = rnd(-0.27, 0.27), rnd(-0.14, 0.14), rnd(0, 6.28), rnd(0.03, 0.075)
            d, s = Vector((math.cos(a), 0, math.sin(a))), Vector((-math.sin(a), 0, math.cos(a))) * rnd(0.004, 0.007)
            p, h = Vector((x, 0.0195, z)), Vector((0, rnd(0.003, 0.012), 0))
            M.mesh([p - s, p + s, p + d * L * 0.5 + s + h, p + d * L * 0.5 - s + h, p + d * L], [(0, 1, 2, 3), (3, 2, 4)], "white_gloss", tint=R.choice(("#8aa846", "#6f9438", "#b0bd5e")), smooth=True)
        for x, z, r in ((-0.12, 0.05, 0.030), (0.16, -0.06, 0.024), (0.05, 0.10, 0.018), (-0.22, -0.08, 0.016)):  # and sand, from the beach by the tub
            blob((x, 0.0176, z), r, "plaster", tint="#dcc08e", lift=0.006, n=9)
    deck_chair()
    croquet()
    gone_fishing()
    # and the lantern. It is lit every evening, needed or not
    lantern((-1.960, 0, 1.640), 20)


RUG = (-0.52, 0.46)  # the middle of it
SAWN = (0.460, 0.820)  # in the sun, and clear of the rug and the railway


def timber():
    """A match makes two good beams, if one has the patience. The evening sun
    comes in over it, and every grain of sawdust has a shadow."""
    with M.at((SAWN[0], 0, SAWN[1]), (0, 24, 0)):
        for x in (-0.125, 0.125):  # a horse: two crosses and a rail
            for s in (-1, 1):
                M.box((0.022, 0.300, 0.030), (x + s * 0.0112, 0.1365, 0), "pine", rot=(s * 31, 0, 0), tint="#d3a873", bevel=0.003, vary=0.06, skip="b")
        M.cyl(0.0080, 0.300, (0, 0.1365, 0), "pine", rot=(0, 0, 90), seg=7, tint="#b98a5c")
        match((0.395, 0.219, 0), (0, 0, 90), 0.740)
        # the saw has come half way through, and then it was time for a swim
        with M.at((0.032, 0.230, 0.028), (-7, 0, 0)):
            M.box((0.0016, 0.020, 0.330), (0, 0, 0), "tin", bevel=0)
            for z in (-0.160, 0.160):
                M.box((0.012, 0.150, 0.016), (0, 0.050, z), "white_gloss", tint="#e0664a", bevel=0.003)
            M.box((0.010, 0.014, 0.316), (0, 0.052, 0), "white_gloss", tint="#e0664a", bevel=0.002, skip="fk")
            M.tube([(0, 0.118, -0.160), (0.003, 0.114, 0), (0, 0.118, 0.160)], 0.0026, "cloth", seg=4, tint="#efe0bd", caps=False)
            M.box((0.018, 0.005, 0.004), (0.006, 0.100, 0), "pine", rot=(0, 0, 70), bevel=0, tint="#b98a5c")
        # what has come out of it so far
        for x, z, r, h in ((0.030, 0.010, 0.075, 0.020), (0.055, 0.060, 0.045, 0.010), (-0.035, -0.045, 0.040, 0.008)):
            blob((x, 0.0012, z), r, "raw_timber", tint="#ffe9bd", lift=h, n=12, rough=0.5)
    for _ in range(44):  # and how far it flies
        q, d = rnd(0, 6.28), abs(R.gauss(0, 0.17)) + 0.05
        x, z, r = SAWN[0] + d * math.cos(q) * 1.25, SAWN[1] + d * math.sin(q), rnd(0.005, 0.011)
        if abs(math.hypot(x - DRIP[0], z - DRIP[1]) - LOOP) < 0.045:
            continue  # the railway keeps its line swept
        ring = math.hypot(x - RUG[0], z - RUG[1]) / 0.060
        y = 0.0024 if ring > 15 else 0.0155 - 0.011 * abs(ring % 1 * 2 - 1)  # some of it lands on the rug
        M.mesh([(x + r * math.cos(k * 2.1 + q), y, z + r * math.sin(k * 2.1 + q)) for k in range(3)] + [(x, y + r * 0.9, z)], [(1, 0, 3), (2, 1, 3), (0, 2, 3)], "raw_timber", tint="#ffecc6")


def lantern(at, turn):
    with M.at(at, (0, turn, 0)):
        k = dict(tint="#8e4a30")
        M.lathe([(0, 0.004), (0.058, 0.004), (0.062, 0.010), (0.060, 0.030), (0.046, 0.044), (0.030, 0.050), (0, 0.050)], (0, 0, 0), "tin", seg=14, **k)
        M.lathe([(0.030, 0.050), (0.046, 0.080), (0.048, 0.105), (0.036, 0.145), (0.028, 0.158)], (0, 0, 0), "glass", seg=12)
        M.lathe([(0.030, 0.158), (0.044, 0.162), (0.042, 0.172), (0.026, 0.186), (0.026, 0.200), (0.034, 0.204), (0.018, 0.222), (0, 0.226)], (0, 0, 0), "tin", seg=12, **k)
        for a in (0, 90, 180, 270):
            q = math.radians(a + 45)
            M.tube([(0.056 * math.cos(q), 0.024, 0.056 * math.sin(q)), (0.056 * math.cos(q), 0.150, 0.056 * math.sin(q)), (0.040 * math.cos(q), 0.170, 0.040 * math.sin(q))], 0.0028, "tin", seg=5, **k)
        M.tube([(0.054 * math.cos(q), 0.105, 0.054 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 15)], 0.0022, "tin", seg=4, caps=False, **k)
        M.tube([(-0.058, 0.150, 0), (-0.062, 0.215, 0.018), (0, 0.275, 0.040), (0.062, 0.215, 0.018), (0.058, 0.150, 0)], 0.0026, "tin", seg=5, smooth_path=3, **k)
        M.lathe([(0.004, 0.056), (0.011, 0.070), (0.008, 0.092), (0, 0.120)], (0, 0, 0), "flame", seg=8)
        M.anchor("lantern", (0, 0.085, 0))


# ================================================================== the warm corner

CHAIR, SWAY = (-0.760, 0, 0.16), 40  # where the rocker stands, and its turn: out of its own shade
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
                for z0, z1 in ((0.150, 0.205), (-0.150, -0.225)):
                    A, B = Vector((sx * 0.168, 0.395, z0)), Vector((sx * 0.205, 0.058, z1))
                    with crisp(lambda p, i: CREAM if i // 7 in (5, 7) else blue):
                        limb([A.lerp(B, q / 6) for q in range(7)], turned, "white_gloss", seg=7, n=2)
                M.tube([(sx * 0.190, 0.200, 0.178), (sx * 0.190, 0.200, -0.190)], 0.0085, "white_gloss", seg=7, tint=blue)
                A, B = Vector((sx * 0.185, 0.410, -0.170)), Vector((sx * 0.215, 1.035, -0.365))
                limb([A.lerp(B, q / 6) for q in range(7)], [0.013, 0.018, 0.0135, 0.0175, 0.0135, 0.018, 0.012], "white_gloss", seg=7, n=2, tint=blue)
            M.tube([(-0.19, 0.215, 0.020), (0.19, 0.215, 0.020)], 0.0085, "white_gloss", seg=7, tint=blue)
            for i in range(6):
                x = -0.125 + i * 0.05
                A, B = Vector((x, 0.415, -0.185)), Vector((x * 1.15, 0.985, -0.362))
                limb([A, A.lerp(B, 0.35), A.lerp(B, 0.6), B], [0.0065, 0.0095, 0.0085, 0.0060], "white_gloss", seg=6, n=2, tint=blue)
            crest = curve([(-0.250, -0.030), (-0.262, 0.018), (-0.215, 0.050), (-0.120, 0.052), (0.0, 0.082), (0.120, 0.052), (0.215, 0.050), (0.262, 0.018), (0.250, -0.030), (0.120, -0.018), (0.0, -0.028), (-0.120, -0.018)], 2, closed=True)
            with M.at((0, 1.015, -0.366), (-17, 0, 0)):
                with bent(lambda v: Vector((v.x, v.y, v.z + 0.28 * v.x * v.x))):
                    cut(crest, 0.024, (0, 0, 0), "white_gloss", bevel=0.006, tint=blue)
                # a daisy painted by somebody's grandmother
                for k in range(8):
                    a = math.pi * k / 4
                    dot(0.0072, (0.0125 * math.cos(a), 0.022 + 0.0125 * math.sin(a), 0.0135), "white_gloss", rot=(90, 0, 0), tint=CREAM, seg=6)
                for x, y, r, c in ((0, 0.022, 0.0080, "#f0b62c"), (-0.056, 0.018, 0.008, "#f0b62c"), (0.056, 0.018, 0.008, "#f0b62c")):
                    dot(r, (x, y, 0.0147 + 0.28 * x * x), "white_gloss", rot=(90, 0, 0), tint=c, seg=8)
                for sx in (-1, 1):
                    M.mesh([(sx * 0.018, 0.020, 0.0135), (sx * 0.030, 0.030, 0.0140), (sx * 0.040, 0.019, 0.0145), (sx * 0.029, 0.012, 0.0140)], [(0, 1, 2, 3) if sx < 0 else (3, 2, 1, 0)], "white_gloss", tint=CREAM)
            towel()
        M.anchor("chair", (0, ROCK, 0), axis=axis_of(SWAY), degrees=4)
        cat()


def towel():
    """Somebody has been in the bucket. It was thrown over the seat and up the
    back to dry, and then the cat saw it."""
    path = curve([(0.262, 0.300), (0.252, 0.396), (0.200, 0.426), (0.080, 0.424), (-0.060, 0.424), (-0.150, 0.446), (-0.190, 0.530), (-0.240, 0.700), (-0.300, 0.890), (-0.345, 1.030), (-0.374, 1.096), (-0.408, 1.080), (-0.418, 1.000), (-0.408, 0.860)], 4)
    N = len(path) - 1

    def f(s, t, back=False):
        i = min(int(t * N), N - 1)
        p, d = path[i].lerp(path[i + 1], t * N - i), (path[min(i + 2, N)] - path[max(i - 1, 0)]).normalized()
        n = Vector((d.y, -d.x))  # out of the seat, toward whoever sits
        if n.y < 0 and t < 0.4:
            n = -n
        w = 0.186 + 0.010 * math.sin(t * 13) + 0.016 * max(0.0, t - 0.55)
        x = (2 * s - 1) * w + 0.016 * math.sin(t * 6) + 0.02 * (t - 0.5)
        h = 0.004 + 0.006 * (0.5 + 0.5 * math.sin(s * 15 + t * 9)) * (0.35 + abs(t - 0.35)) - (0.007 if back else 0)
        return x, p.y + n.y * h, p.x + n.x * h

    rows = 46
    bands = lambda j: "#fdf6e6" if (j + 2) % 6 < 3 else "#f0a7a0" if (j + 2) % 6 != 4 else "#e2746b"
    with crisp(lambda p, i: bands(i // 8)):
        M.sheet(f, 8, rows, "cloth")
    with crisp(lambda p, i: bands(rows - 1 - i // 4) if i // 4 < 14 else "#e9d3c0"):
        M.sheet(lambda s, t: f(s, 1 - t, True), 4, rows, "cloth")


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
                     [0.030, 0.066, 0.080, 0.082, 0.076, 0.060, 0.036], "white_gloss", seg=16, n=4, flat=0.92)
            with bent(lambda v: Vector((v.x * 1.15, v.y * 0.72, v.z))):
                M.ball(0.075, (0.0, 0.052, 0.006), "white_gloss", seg=12, rings=8, tint=fur)
            # haunch, and a paw tucked under the chin
            with M.at((0.086, 0.052, 0.054), (0, 0, -8)):
                with crisp(lambda p, i: dark if i // 16 in (5, 8) and p.z > -0.02 else fur):
                    M.ball(0.057, (0, 0, 0), "white_gloss", seg=16, rings=13, squash=0.86, rot=(0, 0, -50))
            limb([(-0.080, 0.018, 0.080), (-0.030, 0.015, 0.122), (0.018, 0.015, 0.134)], [0.019, 0.019, 0.015], "white_gloss", seg=8, n=3, tint=lambda t, p: pale if t > 0.45 else fur)
            # tail round the front, its tip under his nose
            with crisp(lambda p, i: pale if i // 9 > 16 else dark if (i // 9) % 5 in (2, 3) else fur):
                limb([(0.112, 0.030, 0.068), (0.102, 0.022, 0.120), (0.045, 0.019, 0.156), (-0.030, 0.019, 0.164), (-0.085, 0.020, 0.150)], [0.018, 0.0190, 0.0190, 0.018, 0.010], "white_gloss", seg=9, n=5)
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
                    M.ball(0.060, (0, 0, 0), "white_gloss", seg=22, rings=15, squash=0.86)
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
    (cx, cz), n = RUG, 70
    pal = [("#e0a83c", "#f1e4c3"), ("#f1e4c3", "#5f9dbb"), ("#5f9dbb", "#e0a83c"), ("#e58f86", "#f1e4c3"), ("#3f6784", "#5f9dbb"), ("#f1e4c3", "#e0a83c"), ("#e58f86", "#c9665c"), ("#f1e4c3", "#3f6784"), ("#e0a83c", "#e58f86"), ("#f1e4c3", "#e58f86")]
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


def paper_roll(r, L, at, rot, col, band=None, seg=8):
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
        pot(0.088, 0.175, (-0.165, y, 0.125), "t0", turn=12)
        pot(0.088, 0.175, (0.045, y, 0.130), "t1", turn=-10)
        pot(0.080, 0.150, (0.245, y, 0.135), "t3", turn=8, lid=False)
        brush_tool((0.262, y + 0.118, 0.130), (12, 0, -20), 0.20, "#7a3a2a", w=0.017, dip=PAINT["t3"])
        crate(0.46, 0.250, 0.235, (0.655, y, 0.124), (0, 3, 0), name="ideas", size=0.60)
        for x, zz, L, r, c, tx, tz, bd in ((0.50, 0.09, 0.50, 0.022, "#efe4c8", -6, 9, SKY), (0.55, 0.15, 0.42, 0.018, "#c9d6df", 5, 4, None), (0.61, 0.08, 0.55, 0.024, "#f3ead4", -9, -3, "#2c5c9e"), (0.80, 0.10, 0.46, 0.020, "#e8cfa0", -4, -12, None), (0.84, 0.16, 0.38, 0.019, "#efe4c8", 6, -8, "#d98a86")):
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
        for x, zz, r, h, nm, t in ((1.180, 0.120, 0.075, 0.145, "t2", 10), (1.370, 0.135, 0.085, 0.170, "t5", -12), (1.555, 0.120, 0.066, 0.120, "t6", 6), (1.735, 0.130, 0.080, 0.160, "t0", 16)):
            pot(r, h, (x, y, zz), nm, turn=t)
        pot(0.055, 0.095, (1.375, y + 0.171, 0.130), "t7", turn=22, handle=False)

        # middle: brushes, eyes, nails, string, and the library
        y = 1.032
        for x, n, seed in ((-0.200, 4, 1), (-0.070, 4, 2)):
            jar(0.044, 0.110, (x, y, 0.115))
            for k in range(n):
                a = 2 * math.pi * k / n + seed
                q = (0.016 * math.cos(a), 0.016 * math.sin(a))
                with M.at((x + q[0], y + 0.200, 0.115 + q[1]), (q[1] * 700, 0, -q[0] * 700)):  # heads up, as they should dry
                    brush_tool((0, 0, 0), (180, 0, 0), 0.155, R.choice(("#b5562f", "#3d6b7d", "#e0b04a", "#d98a86", "#7a3a2a")), w=rnd(0.007, 0.012), dip=R.choice((None, "#2fa3a8", SKY, None)))
        jar(0.052, 0.120, (0.075, y, 0.125), lid="#efb534")
        for k in range(7):  # spare eyes, sorted by nothing
            a, r_, h_ = rnd(0, 6.28), rnd(0, 0.034), 0.016 + (k // 3) * 0.022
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
        for nm, t, h, col, lean in (("b0", 0.040, 0.215, "#2f7f9e", 0), ("b1", 0.034, 0.190, "#e0b04a", 0), ("b3", 0.044, 0.225, "#77905a", 0), ("b4", 0.030, 0.180, "#e4d7b6", 0), ("b5", 0.036, 0.205, "#3b3a55", -9), ("b2", 0.038, 0.200, "#d9776a", -14)):
            book((x + t / 2 + (0.022 if lean else 0), y, 0.105), t, h, 0.150, nm, lean, col)
            x += t + 0.003 + (0.010 if lean else 0)
        for x, r, h, nm, t in ((1.015, 0.050, 0.090, "t7", 8), (1.140, 0.056, 0.100, "t2", -14), (1.400, 0.058, 0.105, "t1", -6)):
            pot(r, h, (x, y, 0.115 + rnd(-0.01, 0.015)), nm, turn=t, handle=False)
        pot(0.046, 0.078, (1.272, y, 0.125), None, "#e9dfc8", lid=False, drip=False, handle=False)
        with M.at((1.272, y, 0.125), (0, 34, 0)):
            label("string", 0.074, 0.040, (0, 0.038, 0.0462), (0, 0, -2))
            for k in range(9):
                a, q = rnd(0, 6.28), rnd(0.2, 1.0)
                M.tube([(0.026 * math.cos(a), 0.060, 0.026 * math.sin(a)), (0.030 * math.cos(a), 0.088 + 0.016 * q, 0.030 * math.sin(a)), (0.046 * math.cos(a + 0.5), 0.090 + 0.008 * q, 0.046 * math.sin(a + 0.5)), (0.056 * math.cos(a + 0.8), 0.072 - 0.018 * q, 0.056 * math.sin(a + 0.8))], 0.0020, "cloth", seg=3, caps=False, tint=R.choice(("#d9684f", "#efe0bd", "#5aa7c9", "#e5ae2c", "#efe0bd")))
        # a cactus: low effort, high loyalty
        with M.at((1.620, y, 0.125)):
            pot(0.050, 0.085, (0, 0, 0), "t3", lid=False, full="#4a3526", turn=9, drip=False, handle=False)
            g = lambda t, p: mixc("#5f8f5a", "#3f6d43", 0.5 + 0.5 * math.sin(math.atan2(p.z, p.x) * 7))
            limb([(0, 0.065, 0), (0, 0.11, 0), (0, 0.18, 0), (0, 0.225, 0), (0, 0.243, 0)], [0.022, 0.028, 0.029, 0.021, 0.003], "white_gloss", seg=14, n=2, tint=g, up=(0, 0, 1))
            for sx, y0, y1 in ((1, 0.120, 0.195), (-1, 0.145, 0.205)):
                limb([(sx * 0.022, y0, 0), (sx * 0.052, y0 + 0.004, 0), (sx * 0.062, y0 + 0.030, 0), (sx * 0.062, y1, 0), (sx * 0.062, y1 + 0.012, 0)], [0.011, 0.013, 0.014, 0.012, 0.002], "white_gloss", seg=8, n=2, tint="#548450", up=(0, 0, 1))
            for k in range(5):
                a = k * 2 * math.pi / 5
                M.ball(0.0075, (0.010 * math.cos(a), 0.246, 0.010 * math.sin(a)), "white_gloss", seg=6, rings=4, tint="#e4587a", squash=0.7)
            M.ball(0.005, (0, 0.250, 0), "white_gloss", seg=6, rings=4, tint="#f6c945")

        # top rail: plans rolled up, and something green that only wants to go down
        y = RAIL + 0.012
        for i, (dy, dz, L, c, bd) in enumerate(((0, 0.040, 0.74, "#efe4c8", "#e5ae2c"), (0, 0.098, 0.68, "#2d5a96", None), (0, 0.148, 0.62, "#f3ead4", None), (0.049, 0.070, 0.70, "#e9dcc0", SKY), (0.049, 0.124, 0.58, "#c9d6df", "#d98a86"))):
            paper_roll(0.028, L, (0.08 + rnd(-0.03, 0.03), y + 0.028 + dy, dz), (0, rnd(-2, 2), -90), c, bd)
        with M.at((0.930, y, 0.090)):
            M.lathe([(0.040, 0), (0.054, 0.075), (0.060, 0.078), (0.060, 0.092), (0.052, 0.092), (0.049, 0.074), (0, 0.074)], (0, 0, 0), "plaster", seg=16, tint=["#b5613f"] * 5 + ["#4a3526"] * 2)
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
        for x, r, h, nm in ((1.300, 0.045, 0.080, "t5"), (1.410, 0.040, 0.072, "t6"), (1.402, 0.036, 0.062, "t0")):
            pot(r, h, (x, y + (0.081 if h == 0.062 else 0), 0.080), nm, turn=rnd(-20, 20), handle=False)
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
        for x, zz, L, r, c, tx, tz in ((-0.09, 0.10, 0.72, 0.034, "#e58a7c", 4, 7), (-0.03, 0.20, 0.60, 0.030, "#4f8fa8", -5, 5), (0.04, 0.10, 0.80, 0.032, "#e9dcc0", 3, -2), (0.10, 0.21, 0.66, 0.031, "#e0a63e", -6, -5), (0.15, 0.12, 0.56, 0.028, "#6f93ad", 5, -9), (-0.10, 0.23, 0.50, 0.026, "#efe4d4", -4, 10)):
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


def lolly_tread(y):
    """This one broke. What they found in the grass is a better plank than any
    they had, and nobody wanted to saw more off it than they had to."""
    L, w, d = 0.630, 0.086, 0.034
    half = lambda x: w * math.sqrt(max(0.0, 1 - max(0.0, 1 - (L - x) / w) ** 2))
    xs = [0, 0.20, 0.27, 0.31, 0.35, 0.44, 0.545, 0.580, 0.606, 0.622, L]
    stain = lambda x, z: 0.86 * max(0.0, min(1.0, (x - 0.285 - 0.07 * noise.noise((z * 14, 1.0, 0.0))) / 0.035)) * (0.90 + 0.2 * noise.noise((x * 9, z * 20, 3.0)))
    with M.at((2.08 - 0.252, y, tread_z(y))):
        n = 3
        v = [(x, d / 2, (2 * i / n - 1) * half(x)) for x in xs for i in range(n + 1)]
        M.mesh(v, [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(len(xs) - 1) for i in range(n)], "raw_timber", tint=[tint_of(mixc("#f3dcb2", "#e0476b", stain(p[0], p[2]))) for p in v], smooth=True)
        for s in (-1, 1):
            e = [(x, q, s * half(x)) for x in xs for q in (d / 2, -d / 2)]
            f = [(2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2) for j in range(len(xs) - 1)]
            M.mesh(e, f if s > 0 else [q[::-1] for q in f], "raw_timber", tint=[tint_of(mixc("#dcc08f", "#c23a5c", stain(p[0], p[2]))) for p in e], smooth=True)
        M.mesh([(0, d / 2, w), (0, d / 2, -w), (0, -d / 2, -w), (0, -d / 2, w)], [(0, 1, 2, 3)], "raw_timber", tint="#c9a873")


def ladder():
    lean = math.degrees(math.atan2(RUN, H))
    L = math.hypot(RUN, H) - 0.02
    x = 2.08
    for sx in (-1, 1):
        M.box((0.036, L, 0.150), (x + sx * 0.270, H / 2 - 0.004, FOOT - RUN / 2), "pine", rot=(-lean, 0, 0), tint="#dcb283", bevel=0.007, vary=0.05, skip="t")
    for i in range(1, 10):
        y = i * H / 10
        if i == 3:
            lolly_tread(y)
            continue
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
    hammer((x - 0.085, 2 * H / 10 + 0.030, tread_z(2 * H / 10) + 0.006), (-90, 74, 0), "#d9583b")
    # a broom that has been leaning here since the shavings were a smaller heap
    with M.at((1.655, 0.0, -1.02), (-4, 24, -6.5)):
        limb([(0, 0.17, 0), (0, 0.70, 0.003), (0, 1.34, 0)], [0.0125, 0.0120, 0.0115], "pine", seg=8, n=2, tint="#e0b880")
        M.box((0.26, 0.032, 0.050), (0, 0.155, 0), "white_gloss", tint="#e6a935", bevel=0.006)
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
        M.tube([(0, 0.040, -0.105), (0, 0.052, -0.17), (0, 0.048, -0.23)], 0.010, "white_gloss", seg=7, tint=SKY)
        for _ in range(7):
            shaving((rnd(-0.08, 0.08), 0.022, rnd(-0.04, 0.07)), rnd(0.011, 0.018), 0.011, rnd(1.0, 2.0), seg=9)


# ================================================================== things on the floor

MOOSE, MTURN, MROCK = (1.70, 0, 0.37), -132, 0.82  # at the edge of the sun: it gets some, and leaves the floor the rest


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
        daub(put, [(r * (0.66 * math.cos(a) + 0.34 * math.cos(q) * math.cos(a) - 0.24 * math.sin(q) * math.sin(a)), r * (0.66 * math.sin(a) + 0.34 * math.cos(q) * math.sin(a) + 0.24 * math.sin(q) * math.cos(a))) for q in np.linspace(0, 2 * math.pi, 9)[:-1]], CREAM if i % 2 else "#f4c03c", 0.0014 + 0.0005 * (i % 2))
    daub(put, ring(r * 0.46, n=12), "#e0664a", 0.0028)
    daub(put, ring(r * 0.28, n=10), CREAM, 0.0038)
    daub(put, ring(r * 0.13, n=8), "#e0664a", 0.0048)


def moose():
    """A Dala horse, but why not a moose? Painted as far as the saddle: the
    rest is still raw wood with the pattern pencilled on it."""
    paint_, bare = "#4fa3cf", "#fbe3bd"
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
            flank = skin_of(*trunk, flat=0.80, n=3)
            # the coat of paint, and how far the brush has come; the bare wood ends just under it
            n, m = 36, 9
            edge = [0.40 + 0.055 * noise.noise((j * 0.9, 1.0, 0)) + 0.035 * noise.noise((j * 2.3, 5.0, 0)) for j in range(n)]
            v = [flank(edge[j] + (0.997 - edge[j]) * i / m, 2 * math.pi * j / n, 0.0014) for i in range(m + 1) for j in range(n)] + [Vector((0.256, 0.511, 0))]
            f = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(m) for j in range(n)] + [(m * n + j, m * n + (j + 1) % n, (m + 1) * n) for j in range(n)]
            M.mesh(v, f, "white_gloss", tint=paint_, smooth=True, solid=True)
            last = [max(edge[(j + q) % n] for q in (-2, -1, 0, 1, 2)) + 0.012 for j in range(0, n, 2)]
            v = [flank(last[j] * i / 6, 4 * math.pi * j / n, 0.0) for i in range(7) for j in range(n // 2)] + [flank(0.0, 0.0, 0.0).lerp(flank(0.0, math.pi, 0.0), 0.5)]
            f = [(i * 18 + j, i * 18 + (j + 1) % 18, (i + 1) * 18 + (j + 1) % 18, (i + 1) * 18 + j) for i in range(6) for j in range(18)]
            M.mesh(v, f + [((j + 1) % 18, j, 126) for j in range(18)], "skin", tint=bare, smooth=True, solid=True)
            limb(*throat, "white_gloss", seg=16, n=3, flat=0.80, tint=paint_)
            with crisp(lambda p, i: "#f1d2a6" if i // 14 > 12 else paint_):
                limb(*skull, "white_gloss", seg=14, n=3, flat=0.86)
            limb([(0.375, 0.705, 0), (0.368, 0.655, 0), (0.374, 0.610, 0)], [0.022, 0.018, 0.003], "white_gloss", seg=8, n=3, tint=paint_, up=(0, 0, 1))

            # the flowers: painted on his chest, only drawn on his rump
            neck, nose = skin_of(*throat, flat=0.80, n=3), skin_of(*skull, flat=0.86, n=3)
            for sz in (-1, 1):
                a0 = math.pi if sz < 0 else 0.0
                rose(patch(flank, 0.665, a0 - sz * 0.16, 0.55, 0.125 * sz), 0.056)
                rose(patch(flank, 0.225, a0 + sz * 0.05, 0.55, 0.115 * sz), 0.066, pencil=True)
                p = patch(neck, 0.42, a0 + sz * 0.15, 0.30, 0.076 * sz)
                for q, r, c in (((0, 0), 0.020, CREAM), ((0, 0), 0.010, "#e0664a"), ((0.036, 0.004), 0.008, "#f4c03c"), ((-0.034, 0.002), 0.008, "#f4c03c"), ((0.0, 0.032), 0.007, CREAM), ((0.0, -0.032), 0.007, CREAM)):
                    daub(p, ring(r, n=10, cx=q[0], cy=q[1]), c, 0.0014 + (0.0010 if r == 0.010 else 0))
                for x, y, a, L in ((0.074, 0.034, 30, 0.056), (0.078, -0.020, -30, 0.050), (-0.066, -0.040, 215, 0.050)):  # leaves
                    c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
                    leaf = [(-0.5, 0.0), (-0.1, 0.20), (0.5, 0.05), (-0.1, -0.12)]
                    daub(patch(flank, 0.665, a0 - sz * 0.16, 0.55, 0.125 * sz), [(x + (u * c - w * s_) * L, y + (u * s_ + w * c) * L) for u, w in leaf], "#cfd66a", 0.0030)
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
                        limb(pts, [0.052, 0.027, 0.0215, 0.027], "white_gloss" if x0 > 0 else "skin", seg=9, n=4)
                a = [math.radians(q) for q in np.linspace(-30, 33, 14)]
                run = [(MROCK * math.sin(q), MROCK - MROCK * math.cos(q)) for q in a] + [((MROCK - 0.044) * math.sin(q), MROCK - (MROCK - 0.044) * math.cos(q)) for q in reversed(a)]
                cut(run, 0.030, (0, 0.007, sz * 0.124), "white_gloss", bevel=0.006, tint="#efb534")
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

            with crisp(lambda p, i: CREAM if p.y < 0.600 or not -0.036 < p.x < 0.106 else ("#e0664a" if abs(p.x - 0.035) < 0.012 else "#f4bd33")):
                M.sheet(lambda s_, t: cloth_(1 - s_, t), 12, 8, "cloth", two_sided=True, thick=0.004)
            # do not touch
            with M.at((0.256, 0.690, -0.166), (0, 128, 0)):
                M.tube([(0, 0.014, 0), (-0.034, -0.038, 0.012), (0.034, -0.038, 0.012), (0, 0.014, 0)], 0.0013, "cloth", seg=3, tint="#f0e6d0", caps=False)
                paper("wet", 0.115, (0, -0.074, 0.012), (4, 0, -3), curl=0.006, pin=None)
        M.anchor("moose", (0, MROCK, 0), axis=[round(math.sin(math.radians(MTURN)), 4), 0, round(math.cos(math.radians(MTURN)), 4)], degrees=5)
    # today's blue, and the brush he put down when he had a better idea; clear
    # of the rockers and of the train
    px, pz = MOOSE[0] - 0.200, MOOSE[2] + 0.520
    tin(0.050, 0.092, (px, 0.006, pz), "t0", paint_, lid=False, turn=6)
    with M.at((px, 0.105, pz), (0, 28, 0)):
        brush_tool((-0.105, 0.006, 0), (0, 0, -88), 0.175, "#e0b04a", w=0.013, dip=paint_)
    for _ in range(6):
        blob((px - 0.03 + rnd(-0.13, 0.13), 0.0072, pz - 0.10 + rnd(-0.13, 0.08)), rnd(0.005, 0.014), "white_gloss", tint=paint_, lift=0.001, n=9)


DRIP = (0.735, 1.32)


def leak():
    """There is an ocean upstairs. Some of it is not upstairs any more."""
    x, z = DRIP
    zinc = "#aeb9c0"
    with M.at((x, 0, z), (0, 24, 0)):
        M.lathe([(0, 0.006), (0.105, 0.006), (0.110, 0.0), (0.113, 0.004), (0.122, 0.070), (0.1255, 0.074), (0.1255, 0.082), (0.123, 0.086), (0.140, 0.205), (0.1445, 0.208), (0.1465, 0.214), (0.1445, 0.220), (0.139, 0.219), (0.134, 0.170)], (0, 0, 0), "tin", seg=24, tint=zinc)
        with bent(lambda v: Vector((v.x, v.y + 0.0016 * math.cos(math.hypot(v.x, v.z) * 210) * math.exp(-math.hypot(v.x, v.z) * 16), v.z))):
            M.lathe([(0.1355, 0.0), (0.118, 0.0), (0.100, 0.0), (0.082, 0.0), (0.064, 0.0), (0.048, 0.0), (0.032, 0.0), (0.016, 0.0), (0, 0.0)], (0, 0.178, 0), "white_gloss", seg=18, tint=["#1d7f8c", "#2a9ba4", "#2a9ba4", "#39adb2", "#39adb2", "#4bbdbd", "#4bbdbd", "#6ccfca", "#8fdcd4"])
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
                M.mesh([(0.001, 0.100, 0), (0.030, 0.091, 0.003), (0.001, 0.082, 0), (0.001, 0.0825, -0.0008), (0.030, 0.0905, 0.0022), (0.001, 0.0995, -0.0008)], [(0, 2, 1), (5, 4, 3)], "white_gloss", tint="#f0b93a")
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
    """Nine already, and still light. The pendulum is a part of its own."""
    with M.at((-2.205, 1.865, -2.195)):
        body = [(-0.115, -0.150), (0.115, -0.150), (0.115, 0.085), (0.135, 0.085), (0.0, 0.205), (-0.135, 0.085), (-0.115, 0.085)]
        cut(body, 0.070, (0, 0, 0.036), "white_gloss", bevel=0.006, tint="#4b93a8", back=False)
        for sg in (-1, 1):
            with M.at((sg * 0.074, 0.152, 0.042), (0, 0, -sg * 41.6)):
                M.box((0.200, 0.014, 0.090), (0, 0, 0), "white_gloss", tint="#e9ab2e", bevel=0.003)
        M.lathe([(0.098, 0), (0.098, 0.010), (0.088, 0.012), (0.086, 0.006), (0, 0.006)], (0, -0.010, 0.071), "white_gloss", rot=(90, 0, 0), seg=28, tint=["#b98a3c"] * 3 + [CREAM] * 2)
        for k in range(12):
            a = math.radians(k * 30)
            M.quad((0.0050 if k % 3 == 0 else 0.0028, 0.016 if k % 3 == 0 else 0.011), (0.070 * math.sin(a), -0.010 + 0.070 * math.cos(a), 0.0782), "black_gloss", rot=(0, 0, -k * 30))
        for ang, L, w in ((273, 0.044, 0.0058), (36, 0.064, 0.0040)):
            with M.at((0, -0.010, 0.0800 + (0.001 if L > 0.05 else 0)), (0, 0, -ang)):
                M.quad((w, L), (0, L * 0.42, 0), "black_gloss")
        M.ball(0.0050, (0, -0.010, 0.081), "brass", seg=8, rings=5)
        for i in range(7):  # a daisy in the gable
            a = i * 0.8976
            dot(0.0085, (0.0155 * math.sin(a), 0.126 + 0.0155 * math.cos(a), 0.0715), "white_gloss", rot=(90, 0, 0), tint="#fbf7ea", seg=7)
        dot(0.0085, (0, 0.126, 0.0727), "white_gloss", rot=(90, 0, 0), tint="#f0b52e", seg=8)
        with M.part("pendulum", origin=(0, -0.120, 0.036)):
            M.tube([(0, -0.140, 0.036), (0, -0.330, 0.036)], 0.0024, "brass", seg=6)
            M.lathe([(0, -0.006), (0.024, -0.005), (0.030, 0.0), (0.024, 0.006), (0, 0.008)], (0, -0.345, 0.036), "brass", rot=(90, 0, 0), seg=18)
        for sx, L in ((-0.055, 0.330), (0.055, 0.470)):  # its weights are cherry stones. They were lovely cherries
            M.tube([(sx, -0.150, 0.052), (sx, -0.150 - L, 0.060)], 0.0013, "brass", seg=4, caps=False)
            M.cyl(0.010, 0.012, (sx, -0.154 - L, 0.060), "brass", seg=8)
            cherry_stone((sx, -0.226 - L, 0.060), (90, 20, 0), 0.94)
        M.anchor("clock", (0, 0, 0.09))


def cherry_stone(at, rot=(0, 0, 0), k=1.0):
    """Life size, so it weighs about as much as the cat. Its seam goes round
    along x and z."""
    def worn(q):
        return mixc("#dcb58a", "#b06048", 0.35 + 0.9 * noise.noise(q * 2.3 + Vector((at[0] * 9, 3.0, 1.0))))

    with M.at(at, rot, k):
        with bent(lambda v: Vector((v.x * 1.05, v.y * 0.86, v.z * 1.20))):
            tinted_ball(0.066, (0, 0, 0), "plaster", worn, seg=10, rings=7)
            M.tube([(0.0650 * math.cos(q), 0, 0.0650 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 15)], 0.0062, "plaster", seg=4, caps=False, tint="#caa075")


MOUSE = -0.825  # beyond the ruler on the wall, out of everybody's way


def mouse_door():
    """Somebody rents the space behind the skirting board, and sits outside on
    evenings like this one."""
    with M.at((-2.581, 0.0, MOUSE), (0, 90, 0)):
        o, i = arch(0.112, 0.118, 6, 0.004), arch(0.080, 0.100, 6, 0.004)
        plate(o, i, 0.012, (0, 0.002, 0), "white_gloss", tint=CREAM)
        cut(i, 0.002, (0, 0.002, 0.001), "glow", bevel=0, back=False)
        with M.at((-0.042, 0.002, 0.012), (0, -104, 0)):  # the door stands wide open
            cut([(x + 0.040, y) for x, y in arch(0.078, 0.098, 6, 0.004)], 0.005, (0, 0, 0), "white_gloss", bevel=0.0012, tint="#4fa3cf")
            M.ball(0.0034, (0.066, 0.048, 0.005), "brass", seg=6, rings=4)
        M.box((0.074, 0.004, 0.034), (0.006, 0.003, 0.036), "cloth", tint="#8a6a45", bevel=0.001, skip="b")
        with M.at((0.118, 0.002, 0.070), (-9, 0, -11)):  # his parasol, and his towel in the shade of it
            M.cyl(0.0016, 0.112, (0, 0.056, 0), "pine", seg=5, tint="#e3c296", caps=False)
            with crisp(lambda p, i: (CREAM, "#e0664a")[i % 12 // 1 % 2]):
                M.lathe([(0.050, 0.094), (0.046, 0.095), (0.026, 0.108), (0, 0.117)], (0, 0, 0), "cloth", seg=12)
                M.lathe([(0, 0.114), (0.026, 0.106), (0.050, 0.094)], (0, 0, 0), "cloth", seg=12)
            M.ball(0.0030, (0, 0.118, 0), "white_gloss", seg=5, rings=4, tint="#efb534")
        with crisp(lambda p, i: ("#f4ead4", "#3f8fb8")[i % 6 % 2]):
            M.sheet(lambda s, t: (0.066 + 0.072 * s, 0.0034 + 0.0016 * math.sin(s * 9 + t * 4), 0.104 - 0.040 * t), 6, 2, "cloth")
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
            M.ball(0.0165, (0, -0.225, 0), "white_gloss", seg=10, rings=7, tint="#f0b93a")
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
    measured again, with their hat on. The clover outside grew past them all."""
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
        hat_ = [(-0.60, 0.20), (-0.50, 0.04), (0.50, 0.04), (0.60, 0.20), (0.36, 0.26), (0.0, 0.84), (-0.36, 0.26)]
        bloom = [((0.50 if i % 2 else 0.34) * math.sin(i * math.pi / 7), 0.5 + (0.50 if i % 2 else 0.34) * math.cos(i * math.pi / 7)) for i in range(14)]
        mark(0.235, "#e8b22c", duck_, 0.058)
        mark(0.375, "#e08a35", cat_, 0.072, -1)
        mark(0.610, "#d9808f", bloom, 0.052)
        mark(0.930, "#d9808f", bloom, 0.060)
        mark(1.075, "#4fa3cf", moose_, 0.105, -1)
        mark(1.190, "#3d6b8d", peg_, 0.085)
        mark(1.300, "#f4ead4", hat_, 0.075)
        mark(1.418, "#d9808f", bloom, 0.078, -1)
        for y in (0.20, 0.78, 1.38):
            dot(0.0045, (rnd(-0.003, 0.003), y, 0.0160), "iron", rot=(90, 0, 0), seg=6)


def wall_chart():
    """A school chart of a daisy, life size. It took four sheets. This is the
    first of them, and nobody has seen the others."""
    w, h = 0.46, 0.60
    with M.at((-2.586, 0.965, 1.885), (0, 90, 0)):
        M.mesh([(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [(0, 1, 2, 3)], "plaster", tint="#a9cbd8")
        x0, y0 = -w / 2, -h / 2 + 0.010
        for i in range(6):
            c, s_ = math.cos(math.radians(8 + i * 14.6)), math.sin(math.radians(8 + i * 14.6))
            out = [(0.09, -0.028), (0.24, -0.052), (0.37, -0.054), (0.425, -0.032), (0.416, 0.0), (0.428, 0.030), (0.37, 0.054), (0.24, 0.052), (0.09, 0.028)]
            M.mesh([(max(x0, x0 + r * c - q * s_), max(y0, y0 + r * s_ + q * c), 0.0012 + 0.0008 * (i % 2)) for r, q in out], [tuple(range(9))], "plaster", tint=("#fdfaf0", "#e9ece4")[i % 2])
        for r, z, col in ((0.130, 0.0028, "#f0b62e"), (0.075, 0.0036, "#dc9a22")):
            M.mesh([(x0, y0, z)] + [(x0 + r * math.cos(k * math.pi / 10), y0 + r * math.sin(k * math.pi / 10), z) for k in range(6)], [tuple(range(7))], "plaster", tint=col)
        label("part", 0.400, 0.154, (0, h / 2 - 0.084, 0.0012))
        for y in (-h / 2, h / 2):
            M.cyl(0.011, w + 0.05, (0, y, 0.004), "walnut", rot=(0, 0, 90), seg=6, tint="#8a6a55")
        for sx in (-1, 1):
            M.tube([(sx * 0.19, h / 2 + 0.008, 0.006), (0, h / 2 + 0.112, -0.004)], 0.0022, "cloth", seg=3, caps=False, tint="#e9dcba")
        dot(0.0060, (0, h / 2 + 0.112, 0.000), "iron", rot=(90, 0, 0), seg=6)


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
            for a, kind, col in ((0, "loco", "#3f8fb8"), (19.5, "tub", "#efb534"), (37.5, "tub", "#d98a86"), (55.5, "van", "#3b6f96")):
                with M.at((0, 0.0085, 0), (0, 30 - a, 0)):  # it waits where it can be seen
                    with M.at((0, 0, LOOP)):  # x is forward
                        M.box((0.076, 0.010, 0.040), (0, 0.022, 0), "white_gloss", tint="#3a3230", bevel=0.002)
                        for sx in (-0.022, 0.022):
                            for sz in (-1, 1):
                                M.lathe([(0.0135, -0.003), (0.0135, 0.0025), (0, 0.0045)], (sx, 0.0135, sz * 0.0150), "white_gloss", rot=(sz * 90, 0, 0), seg=8, tint=["#f0d3a4", "#f0d3a4", "#d9684f"])
                        if kind != "van":
                            M.cyl(0.0028, 0.020, (-0.046, 0.022, 0), "brass", rot=(0, 0, 90), seg=6)
                        if kind == "loco":
                            M.cyl(0.0175, 0.052, (0.012, 0.045, 0), "white_gloss", rot=(0, 0, 90), seg=12, tint=col, bevel=0.003)
                            M.box((0.030, 0.050, 0.038), (-0.024, 0.052, 0), "white_gloss", tint=col, bevel=0.003)
                            M.box((0.042, 0.007, 0.050), (-0.024, 0.080, 0), "white_gloss", tint="#efb534", bevel=0.003)
                            M.lathe([(0.0055, 0), (0.0050, 0.016), (0.0095, 0.026), (0.0070, 0.027), (0, 0.024)], (0.028, 0.060, 0), "white_gloss", seg=9, tint="#efb534")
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
                                for dx, c in ((-0.021, "#d9684f"), (0.002, "#f4ead4"), (0.023, "#2f7f9e")):
                                    M.ball(0.0125, (dx, 0.049, rnd(-0.003, 0.003)), "white_gloss", seg=9, rings=6, tint=c)
                        else:
                            M.box((0.070, 0.040, 0.036), (0, 0.047, 0), "white_gloss", tint=col, bevel=0.003)
                            M.box((0.082, 0.006, 0.047), (0, 0.070, 0), "white_gloss", tint=CREAM, bevel=0.002)
                            for sx in (-0.018, 0.018):
                                for sz in (-1, 1):
                                    M.quad((0.017, 0.016), (sx, 0.051, sz * 0.0186), "glow", rot=(0, 0 if sz > 0 else 180, 0))
        M.anchor("train", (0, 0.05, 0), radius=LOOP, turn="counter-clockwise from above")


def station():
    """There is one station. It is called Here, and the train calls at it every
    time. The roof is a clover leaf, and it is one with four parts: whoever
    waits here is in luck. Somebody has been doing so since lunch, and now there
    is a queue."""
    a = math.radians(-41)
    with M.at((DRIP[0] + 0.405 * math.cos(a), 0, DRIP[1] + 0.405 * math.sin(a)), (0, -49, 0)):  # z is toward the track
        M.box((0.250, 0.020, 0.096), (0, 0.016, 0), "pine", tint="#dcb884", bevel=0.003, skip="b")
        for sx in (-1, 1):
            M.box((0.020, 0.008, 0.088), (sx * 0.095, 0.004, 0), "pine", tint="#a87f52", bevel=0, skip="tb")
        P = plants
        g, top = P.Plant(), np.array([-0.030, 0.226, -0.030])
        for k in range(4):
            g.put(P.petal(0.172, 0.172, 0.16, 0.26, "#3f7a2c", "#8fbd52", 6, tip=0.34, notch=0.16, mat="leaf"), top, P.turn("x", 0.46) @ P.turn("y", 0.55 + k * math.pi / 2))
        g.put(P.tube([(-0.026, 0.022, -0.038), (-0.040, 0.130, -0.042), tuple(top)], (0.0085, 0.0070, 0.0060), 5, "#5f8c34", "#9cc060"))
        M.grow(g)
        # its name, where nobody can miss it
        M.tube([(0.108, 0.026, 0.022), (0.108, 0.150, 0.022)], 0.0034, "iron", seg=5)
        slab(0.088, 0.040, 0.006, (0.108, 0.132, 0.024), "white_gloss", tint="#3b6f8f", grain="x", bevel=0.0015)
        label("here", 0.081, 0.033, (0.108, 0.132, 0.0304))
        tiny_peg((-0.040, 0.026, 0.008), 0.088, "#e0a63e", "#f3ead4", rot=(0, 24, 0))
        M.box((0.032, 0.022, 0.013), (0.008, 0.037, 0.018), "white_gloss", tint="#a8643a", bevel=0.002, rot=(0, -12, 0), skip="b")
        M.tube([(0.002, 0.047, 0.018), (0.004, 0.055, 0.018), (0.013, 0.055, 0.019), (0.015, 0.047, 0.020)], 0.0014, "walnut", seg=3, caps=False)
        ant((0.064, 0.026, -0.016), -90, 0.80, up=0.2)  # next in the queue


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
        runs = [((-0.500, 2.150), (0.520, 2.078), "#3f8fb8"), ((0.610, 2.010), (-0.420, 1.936), "#e5ae2c"), ((-0.505, 1.868), (0.300, 1.812), "#e07a5f")]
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
        M.box((0.012, 0.050, 0.046), (runs[0][0][0] - 0.004, runs[0][0][1] + 0.016, zc), "white_gloss", tint="#3f8fb8", bevel=0.003)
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
        slope(ax0, ay0, ax1, ay1, bz, "#e5ae2c")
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
        tin(0.040, 0.072, cup, "t6", lid=False, turn=10, handle=False, full="#5a4a3c", drip=False)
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
    """Nearly ready. There was not cloth enough for all of it, so one quarter
    is the newspaper."""
    wide, high, low, y0, bow = 0.205, 0.170, 0.380, 0.045, 0.048
    edge = 0.016

    def on(x, y, lift=0.0):  # the four panels are flat, stretched from the cross to the corners
        q = y - y0
        return (x, y, bow - (bow - edge) * (abs(x) / wide + (q / high if q > 0 else -q / low)) + lift)

    with M.at((2.6, 0, 0), (0, -90, 0)):  # x is the house's z, z comes out of the wall
        with M.at((1.860, 1.935, 0), (0, 0, -13)):
            corners = [(0, y0 + high), (-wide, y0), (0, y0 - low), (wide, y0)]
            for i, col in enumerate((SKY, None, "#efb534", "#d9776a")):
                a, b = Vector(corners[i]), Vector(corners[(i + 1) % 4])
                m = (a + b) * 0.48 + Vector((0, y0)) * 0.04  # the hem is drawn in between them
                pts = [(0, y0), tuple(a), tuple(m), tuple(b)]
                if col:
                    M.mesh([on(*p) for p in pts], [(0, 1, 2), (0, 2, 3)], "cloth", tint=col)
                else:
                    u0, v0, u1, v1 = atlas("news", (0.0, 0.0, 0.9, 1.0))
                    uv = [(u0 + (u1 - u0) * (p[0] + wide) / wide, v0 + (v1 - v0) * (p[1] - y0 + low) / low) for p in pts]
                    M.mesh([on(*p) for p in pts], [(0, 1, 2), (0, 2, 3)], "workshop_papers", uvs=[[uv[0], uv[1], uv[2]], [uv[0], uv[2], uv[3]]])
            for x, y, r, col in ((-0.040, 0.030, 0.0115, None), (0.040, 0.030, 0.0115, None), (-0.074, 0.004, 0.015, "#ef8f7c"), (0.074, 0.004, 0.015, "#ef8f7c")):
                ring_ = [on(x + r * math.cos(k * math.pi / 4), y + r * math.sin(k * math.pi / 4), 0.0016) for k in range(8)]
                M.mesh(ring_, [tuple(range(8))], "white_gloss" if col else "black_gloss", tint=col)
            M.cyl(0.0042, 0.030, (0, y0 + high - 0.010, 0.012), "iron", rot=(90, 0, 0), seg=5)
        # the tail takes the long way down, over the edge of the shelf
        tail = [(1.785, 1.609, 0.015), (1.758, 1.565, 0.045), (1.802, 1.531, 0.085), (1.768, 1.5165, 0.135), (1.756, 1.5140, 0.172), (1.752, 1.450, 0.184), (1.775, 1.360, 0.180), (1.745, 1.260, 0.181), (1.768, 1.165, 0.180)]
        M.tube(tail, 0.0019, "cloth", seg=3, tint=CREAM, smooth_path=2)
        for (x, y, z), a, col in ((tail[1], 30, SKY), (tail[5], -8, "#d9776a"), (tail[6], 14, "#efb534"), (tail[7], -12, SKY), (tail[8], 8, "#d9776a")):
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
    """String for the kite. It got away under the chair, and the cat has seen nothing."""
    col = "#e0664a"
    with M.at((-0.180, 0.0145, 0.880)):
        with M.part("yarn", origin=(0, 0.045, 0)):
            M.ball(0.045, (0, 0.045, 0), "cloth", seg=14, rings=9, tint=col)
            for k in range(6):
                with M.at((0, 0.045, 0), (rnd(0, 180), rnd(0, 180), rnd(0, 90))):
                    M.tube([(0.0452 * math.cos(q), rnd(-0.001, 0.001), 0.0452 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 12)], 0.0030, "cloth", seg=3, caps=False, tint=mixc(col, "#f6b08c", R.random() * 0.7))
        M.anchor("yarn", (0, 0.045, 0))
    pts = [(-0.180, 0.018, 0.918), (-0.265, 0.0185, 0.965), (-0.410, 0.0185, 0.930), (-0.505, 0.0185, 0.850), (-0.480, 0.0185, 0.750), (-0.515, 0.0185, 0.640), (-0.595, 0.0190, 0.540), (-0.600, 0.0190, 0.450)]
    M.tube(pts, 0.0026, "cloth", seg=4, tint=col, smooth_path=3)
    with M.at((-0.600, 0.0245, 0.425), (-90, 0, 28)):  # the stick it is wound on, when it is
        cut([(-0.058, -0.030), (-0.040, -0.030), (-0.034, -0.012), (0.034, -0.012), (0.040, -0.030), (0.058, -0.030), (0.058, 0.030), (0.040, 0.030), (0.034, 0.012), (-0.034, 0.012), (-0.040, 0.030), (-0.058, 0.030)], 0.008, (0, 0, 0), "pine", bevel=0.002, tint="#e3c296", grain="x")
        for k in range(6):
            x = -0.022 + k * 0.009
            M.tube([(x + 0.003 * math.sin(k + q), 0.0145 * math.cos(q), 0.0075 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 7)], 0.0024, "cloth", seg=3, caps=False, tint=mixc(col, "#f6b08c", 0.3 * (k % 2)))


def ant(at, turn, k=1.0, up=0.0):
    """Six millimetres, so in here it is as long as a ladle. up: how high it
    holds its head. Its legs are thin strips that face whoever looks in."""
    with M.at(at, (0, turn, 0), k):
        a = math.radians(turn)
        us = Vector((-math.sin(a), 0.30, math.cos(a))).normalized()

        def strip(pts, widths):
            P, v = [Vector(p) for p in pts], []
            for i, (p, w) in enumerate(zip(P, widths)):
                d = P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]
                q = us.cross(d).normalized() * w / 2
                v += [p - q, p + q]
            M.mesh(v, [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(len(P) - 1)], "white_gloss", tint="#2b1a12")

        lift = lambda z: 0.030 + up * max(0.0, z + 0.010)
        for r, z, sx, sz, seg, rings, tint in ((0.0170, -0.036, 1.0, 1.45, 6, 4, "#241610"), (0.0090, 0.001, 1.0, 1.90, 5, 3, "#96481f"), (0.0120, 0.030, 1.1, 1.20, 6, 3, "#743719")):
            with M.at((0, lift(z), z), (-math.degrees(math.atan(up)), 0, 0), (sx, 0.92, sz)):
                M.ball(r, (0, 0, 0), "white_gloss", seg=seg, rings=rings, tint=tint)
        for sx in (-1, 1):
            for z0, z1 in ((0.010, 0.040), (0.002, 0.004), (-0.007, -0.042)):
                z1 += rnd(-0.007, 0.007)  # no two in step
                strip([(sx * 0.006, lift(z0), z0), (sx * 0.026, lift(z0) + 0.016, (z0 + z1) / 2), (sx * 0.041, 0.001, z1)], (0.0065, 0.0055, 0.0030))
            strip([(sx * 0.005, lift(0.042), 0.040), (sx * 0.015, lift(0.055) + 0.018, 0.053), (sx * 0.022, lift(0.075), 0.075)], (0.0042, 0.0038, 0.0028))


def ants():
    """The bite that is missing from the strawberry on the bench. They have been
    at it all afternoon, and now it is downhill and the sun is in their backs."""
    x, z = -0.330, 1.880
    with M.at((x, 0.082, z), (17, 30, -13)):
        tinted_ball(0.060, (0, 0, 0), "white_gloss", lambda q: mixc("#d8321c", "#c4160f", q.y) if q.y > -0.12 else "#f6bfa4", seg=9, rings=6, squash=0.58)
        for a, r in ((0.3, 0.030), (1.9, 0.022), (3.2, 0.034), (4.4, 0.026), (5.4, 0.040)):
            n = Vector((r * math.cos(a), 0.0348 * math.sqrt(1 - (r / 0.060) ** 2) * 2.6, r * math.sin(a))).normalized()
            dot(0.0042, (r * math.cos(a), 0.0354 * math.sqrt(1 - (r / 0.060) ** 2), r * math.sin(a)), "white_gloss", rot=tuple(math.degrees(c) for c in Vector((0, 1, 0)).rotation_difference(n).to_euler()), tint="#f3cf5a", seg=4)
    ant((x - 0.112, 0, z + 0.012), 84, up=0.45)  # this one pulls, and walks backwards
    ant((x - 0.030, 0, z + 0.066), -96, up=0.40)
    ant((x + 0.052, 0, z + 0.058), -82, up=0.45)
    ant((x + 0.118, 0, z - 0.006), -92, up=0.50)  # and this one pushes
    ant((-0.720, 0, 2.010), -58, 1.06, up=0.25)  # the one who knows the way
    ant((-0.045, 0, 1.845), -95, up=0.20)
    M.ball(0.0135, (-0.110, 0.047, 1.839), "raw_timber", seg=6, rings=3, tint="#ffe2ac")  # sawdust. Nobody has told her
    ant((0.165, 0, 1.775), 78, up=0.15)  # two who have to talk about it
    ant((0.335, 0, 1.806), -84, 0.95, up=0.15)


def crumbs():
    """What the day has left on the floor, and the anchor for whoever just looks around."""
    for x, z, r, col in ((0.12, -0.92, 0.016, MUSTARD), (0.20, -0.84, 0.007, MUSTARD), (0.72, -0.95, 0.011, SKY), (0.86, -0.78, 0.006, "#2fa3a8"), (0.55, -0.62, 0.009, CREAM), (0.98, -0.55, 0.013, "#2fa3a8"), (-0.05, -0.55, 0.006, SKY), (0.92, 0.40, 0.012, SKY), (0.84, 0.62, 0.006, SKY), (1.75, 0.92, 0.010, MUSTARD), (1.98, 1.15, 0.015, CREAM), (0.25, 1.95, 0.007, "#e0a63e")):
        blob((x, 0.0022, z), r, "white_gloss", tint=col, lift=0.0012, n=9)
    # he stepped out of these to get up on his crate
    clog((0.990, 0, -1.020), (0, 199, 0))
    clog((1.105, 0, -1.000), (0, 151, 0))
    # a cherry stone makes a good footstool
    cherry_stone((-0.355, 0.076, 0.590), (0, 34, 6), 1.05)
    # and with a petal on a stick one fans the fire. It has been a little too close
    foot, tip = Vector((-1.880, 0.056, -1.105)), Vector((-1.788, 0.430, -1.190))
    x = (tip - foot).normalized()
    n = Vector((0.15, 0.10, 1.0))
    n = (n - x * n.dot(x)).normalized()
    turn = Matrix((x, n, x.cross(n))).transposed()
    daisy_petal(foot + x * 0.105, tuple(math.degrees(q) for q in turn.to_euler()), 0.345, 0.170, droop=0.0, singed=0.12)
    M.tube([foot, foot + x * 0.008, foot + x * 0.100, foot + x * 0.155], [0.0070, 0.0115, 0.0095, 0.0070], "pine", seg=7, tint="#d9a566")
    for i in range(4):
        M.tube([foot + turn @ Vector((0.116 + i * 0.0085, 0.013 * math.sin(q), 0.030 * math.cos(q))) for q in np.linspace(0, 2 * math.pi, 9)], 0.0045, "cloth", seg=3, caps=False, tint="#5b93b5" if i % 2 else "#4a7f9f")
    M.anchor("focus", (0, 1.15, 0))


def lights():
    # a candle's worth inside the model
    M.light("lamp", (MODEL[0] + 0.12, MODEL[1] + 0.40, MODEL[2] + 0.10), watts=0.5, color="#ffd9a0", radius=0.012)
    M.light("lamp", (MODEL[0] + 0.07, MODEL[1] + 0.135, MODEL[2] + 0.02), watts=0.22, color="#ffcf8a", radius=0.006)
    # the big lamp; it is still light outside, so it does not have to do it all
    M.light("lamp", (PEND.x, RIM - 0.045, PEND.z), watts=60, color="#ffcf88", radius=0.05)
    M.light("lamp", (PEND.x, RIM + 0.215, PEND.z), watts=7, color="#ffcf88", radius=0.03)  # what escapes past the socket
    d = (LAMP_AIM - LAMP_HEAD).normalized()
    M.light("lamp", LAMP_HEAD + d * 0.175, watts=36, color="#ffd492", radius=0.028)
    M.light("lamp", (-1.960, 0.095, 1.640), watts=15, color="#ffb765", radius=0.012)
    M.light("lamp", (-2.515, 0.055, MOUSE), watts=0.3, color="#ffc277", radius=0.008)
    # another climate, falling through the hatch
    M.light("lamp", (2.08, H - 0.07, -1.42), watts=7, color="#7fe6dc", radius=0.05)
    M.light("aux", (-1.5, 0.50, -1.13), watts=90, color="#ff8a3c", radius=0.05)
    # the evening sky in the windows
    for (x, y, w, h), watts in ((WIN, 20), (NEXT, 13)):
        M.light("lamp", (x, y, -2.16), watts=watts, color="#ffe8c4", kind="AREA", size=(w - 0.06, h - 0.06), look=(x - 0.2, y - 0.57, 0.0))
    z, y, w, h = SIDE
    M.light("lamp", (2.56, y, z), watts=16, color="#ffe8c4", kind="AREA", size=(w - 0.06, h - 0.06), look=(0.0, 0.5, -0.2))
    # an eye gets used to the shade in a room, and then the sun on its floor is
    # dazzling. So the sun has help in here: two lamps a long way off behind the
    # garden, in line with it, and baked in one with it. Each is as strong as
    # almost three suns (one sun, from there, is 142 thousand watts), and spares
    # the open windows: what is outdoors gets the one sun there is
    for at in ((1.56, 1.47, -2.2), (2.6, SIDE[1], SIDE[0])):
        M.light("key", Vector(at) - Vector(SUN).normalized() * 60, watts=2.8 * 142e3, color="#ffffff", radius=1.3, kind="SPOT", look=at, angle=4, spares=[OUTDOORS])
    # what any stage has: a little soft light from where the visitor stands, so
    # that whoever turns his back to the lamp still has a face. The open sky in
    # front does most of that by itself
    M.light("lamp", (-0.5, H - 0.10, 2.12), watts=3, color="#fff0de", kind="AREA", size=(3.8, 0.25), look=(-0.7, 0.45, 0.0))
    M.light("lamp", (0.0, 1.35, 3.4), watts=9, color="#ffeede", kind="AREA", size=(5.4, 2.4), look=(0.0, 0.9, 0.0))


def in_the_wall():
    # the boards are whole boards, so a hole in them is higher than its window.
    # What shows above and below the casing is the dark inside of the wall.
    with M.part("in_the_wall", baked=False):
        for (m, y, w, h), put in ((WIN, lambda m, y: ((m, y, -2.2135), (0, 0, 0))), (NEXT, lambda m, y: ((m, y, -2.2135), (0, 0, 0))), (SIDE, lambda m, y: ((2.6135, y, m), (0, -90, 0)))):
            for sy in (-1, 1):
                at, rot = put(m, y + sy * (h / 2 + 0.082))
                M.quad((w + 0.06, 0.140), at, "pine_dark", rot=rot, tint="#2a1a10")


ORDER = [floor, lining, chimney, stove, firewood, drying_line, for_fun, bench, on_the_bench, under_the_bench, maker, model, the_name, tool_wall, toy_shelf, pinned, window, outside, wasp_trap, side_window, bench_lamp, pendant, hooks, boots, came_in, timber, out_of_the_bucket, rocking_chair, rug, yarn, shelves, marble_run, ladder, moose, leak, railway, station, clock, height_chart, wall_chart, mouse_door, gull, ants, crumbs, kite, planes, lights, in_the_wall]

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
