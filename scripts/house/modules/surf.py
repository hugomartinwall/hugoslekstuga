"""
The surfing room: a papered sitting room from another time in which a giant
tropical wave stands and breaks for ever. The browser makes the water and the
rider; this file makes the room they are in, and everything that got wet.

The wave stands from x -2.9 to 2.2 and hides the middle of the back wall. So
the stories sit where they are seen: high on the left, on the right, on the
two side walls, and close behind the cut (z 1.2 .. 2.1), where the water is
thin enough to look through.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from kit import *
from surf_art import CELLS, CHEST, SPINES
from surf_light import better_light

M = Module("surf")
R = M.rng

X0, X1, Y0, Y1 = -2.9, 4.0, 2.95, 6.65
WATER = 3.37          # the calm sea
CEIL = Y1 - 0.02      # underside of the ceiling boards
DADO = Y0 + 0.95      # top of the panelling
SEA = "#ffffff"       # the browser tints the sea's glow

CREAM, IVORY, BONE = "#f2e6cb", "#f8f0dc", "#e6d8b8"
SEAGLASS, PETROL, BOTTLE = "#8fbdb9", "#2c6478", "#1f4a3e"
MUSTARD, CORAL, WINE, TEAL, NAVY = "#d99c2b", "#d4614c", "#7a2a30", "#2f7f80", "#24456b"
WALNUT, OAK, TEAK, EBONY = "#7a4d33", "#c9955c", "#a5673c", "#3a2a22"

# ---------------------------------------------------------------- materials

M.material("surf_paper", c="surf_paper", n="plaster", color="#ffffff", rough=1.0, tile=(1.3, 1.3))
M.material("surf_tiles", c="surf_tiles", n="gloss", color="#ffffff", rough=0.55, tile=(0.48, 0.48))
M.material("surf_prints", c="surf_prints", n="gloss", color="#ffffff", rough=1.5, tile=(1, 1))
M.material("surf_decks", c="surf_decks", n="gloss", color="#ffffff", rough=0.45, tile=(1, 1))
M.material("surf_rug", c="surf_rug", n="weave", color="#ffffff", tile=(1, 1))
M.material("surf_view", c="surf_view", color="#ffffff", tile=(1, 1))
M.material("surf_velvet", c="plaster", n="weave", color="#ffffff", rough=1.05)
# lit paper and silk. The browser adds `emit` flat, so a shade gets its form
# from being made of two of these
M.material("surf_glow", c="weave", n="weave", color="#ffe6bd", emit="#ffc064", gain=2.5, wake=True)
M.material("surf_shade", c="weave", n="weave", color="#ffdca0", emit="#ffa93e", gain=1.35, wake=True)


def right_side_out():
    """Blender draws both sides of a face, the browser only the front, so a
    shape wound the wrong way looks fine here and is black there. Every closed
    shape is weighed on its way in: a negative volume means inside out, and it
    is turned. kit.py winds its tubes inward, and one with open ends cannot be
    weighed, so for tubes a sample decides."""
    mesh, tube = M.mesh, M.tube

    def volume(v, f):
        return sum(v[q[0]].dot(v[q[i]].cross(v[q[i + 1]])) for q in f for i in range(1, len(q) - 1))

    def turned(v, f, mat, uvs=None, **k):
        mesh(v, [q[::-1] for q in f], mat, uvs=uvs and [u[::-1] for u in uvs], **k)

    def weighed(v, f, mat, uvs=None, **k):
        p = [Vector(q) for q in v]
        spot = [tuple(round(c, 5) for c in q) for q in p]
        edges = {}
        for q in f:
            for a, b in zip(q, (*q[1:], q[0])):
                if spot[a] != spot[b]:
                    e = frozenset((spot[a], spot[b]))
                    edges[e] = edges.get(e, 0) + 1
        closed = all(n % 2 == 0 for n in edges.values())
        (turned if closed and volume(p, f) < 0 else mesh)(v, f, mat, uvs=uvs, **k)

    sample = []
    M.mesh = lambda v, f, *a, **k: sample.append(volume(v, f))
    tube([(0, 0, 0), (0, 1, 0)], 0.1, "pine")
    M.mesh = weighed

    def turned_tube(*a, **k):
        M.mesh = turned
        try:
            tube(*a, **k)
        finally:
            M.mesh = weighed

    if sample[0] < 0:
        M.tube = turned_tube


right_side_out()

# ---------------------------------------------------------------- tools


def by_face(verts, faces, mat, tints, uvs=None, smooth=False, grain="y"):
    """A mesh with one tint per face: painted stripes without a seam."""
    M.mesh(verts, faces, mat, uvs=uvs, smooth=smooth, grain=grain)
    got = M._part.tints
    for i, t in enumerate(tints):
        got[len(got) - len(faces) + i] = [tint_of(t)] * len(faces[i])


def ringed(w, h, prof, mat, tint=None, wood=False, centre=True):
    """Mitred mouldings round a rectangle that faces z. prof: [(inset, z)]
    from the outside in; the last ring is closed with a flat field. Each side
    is a piece of its own: a whole ring would block a big empty square of the
    light map."""
    rings = []
    for inset, z in prof:
        a, b = w / 2 - inset, h / 2 - inset
        rings.append([(-a, -b, z), (a, -b, z), (a, b, z), (-a, b, z)])
    n = len(rings)
    for j in range(4):
        v = [r[c] for r in rings for c in (j, (j + 1) % 4)]
        # wood: the grain turns the corner with the frame
        M.mesh(v, [(i * 2, i * 2 + 1, i * 2 + 3, i * 2 + 2) for i in range(n - 1)], mat, tint=tint, grain="x" if wood and j % 2 == 0 else "y", jitter=j <= wood)
    if centre:
        M.mesh(rings[-1], [(0, 1, 2, 3)], mat, tint=tint, jitter=False)


def sweep(prof, path, mat, tint=None, base=0.0, plane="floor", closed=False, smooth=True):
    """A moulding with mitred corners. On the floor plan: path [(x, z)], prof
    [(out, up)] from bottom to top, the room to the right as you walk. On a
    wall that faces z: path [(x, y)], prof [(outward, z)]."""
    n = len(path)
    P = [Vector((*p, 0)) for p in path]
    v, run = [], [0.0]
    tu, tv = TILE.get(M.specs[mat].get("c"), (1, 1))
    around = [0.0]
    for a, b in zip(prof, prof[1:]):
        around.append(around[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    for i in range(n):
        d0 = (P[i] - P[i - 1]).normalized() if i or closed else (P[1] - P[0]).normalized()
        d1 = (P[(i + 1) % n] - P[i]).normalized() if i < n - 1 or closed else d0
        n0, n1 = Vector((-d0.y, d0.x, 0)), Vector((-d1.y, d1.x, 0))
        m = (n0 + n1).normalized()
        m = m / max(m.dot(n0), 0.2)
        if i:
            run.append(run[-1] + (P[i] - P[i - 1]).length)
        for o, u in prof:
            q = P[i] + m * o
            v.append((q.x, base + u, q.y) if plane == "floor" else (q.x, q.y, base + u))
    k = len(prof)
    if closed:
        run.append(run[-1] + (P[0] - P[-1]).length)
    # one piece for each stretch, cut at the mitre: a moulding that went round
    # the room in one piece would block a quarter of the light map
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        a, b = run[i] / tv, run[i + 1] / tv
        f = [(c, k + c, k + c + 1, c + 1) for c in range(k - 1)]
        uv = [((around[c] / tu, a), (around[c] / tu, b), (around[c + 1] / tu, b), (around[c + 1] / tu, a)) for c in range(k - 1)]
        if not closed and i == 0:
            f.append(tuple(range(k)))
            uv.append([(p[0] / tu, p[1] / tv) for p in prof])
        if not closed and i == n - 2:
            f.append(tuple(k + c for c in range(k - 1, -1, -1)))
            uv.append([(p[0] / tu, p[1] / tv) for p in prof[::-1]])
        M.mesh(v[i * k : i * k + k] + v[j * k : j * k + k], f, mat, uvs=uv, tint=tint, smooth=smooth, jitter=not i)


def slab(outline, depth, mat, tint=None, grain="y", bevel=0.0, back=True):
    """A flat shape sawn out of a board, facing z, edges softened."""
    n = len(outline)
    c = [sum(p[k] for p in outline) / n for k in (0, 1)]
    small = [(x + (c[0] - x) * bevel / max(math.hypot(c[0] - x, c[1] - y), 1e-6), y + (c[1] - y) * bevel / max(math.hypot(c[0] - x, c[1] - y), 1e-6)) for x, y in outline]
    z = depth / 2
    rings = [(outline, -z), (outline, z - bevel), (small, z)] if bevel else [(outline, -z), (outline, z)]
    v = [(x, y, zz) for ring, zz in rings for x, y in ring]
    f = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(rings) - 1) for j in range(n)]
    f.append(tuple((len(rings) - 1) * n + j for j in range(n)))
    if back:
        f.append(tuple(range(n - 1, -1, -1)))
    M.mesh(v, f, mat, tint=tint, grain=grain)


def uv_of(cell, flip=False):
    """Where a small print lies in the atlas: u0, v0, u1, v1."""
    x, y, w, h = CELLS[cell]
    e = 0.7
    u0, v0, u1, v1 = (x + e) / 1024, 1 - (y + h - e) / 1024, (x + w - e) / 1024, 1 - (y + e) / 1024
    return (u1, v0, u0, v1) if flip else (u0, v0, u1, v1)


def card(cell, size, at, rot=(0, 0, 0), tint=None, both=False):
    """A small print, flat, facing z. both: written on the back as well."""
    u0, v0, u1, v1 = uv_of(cell)
    w, h = size[0] / 2, size[1] / 2
    v, f, uvs = [(-w, -h, 0), (w, -h, 0), (w, h, 0), (-w, h, 0)], [(0, 1, 2, 3)], [((u0, v0), (u1, v0), (u1, v1), (u0, v1))]
    if both:
        v, f, uvs = v + [(x, y, -0.0012) for x, y, _ in v], f + [(5, 4, 7, 6)], uvs * 2
    with M.at(at, rot):
        M.mesh(v, f, "surf_prints", uvs=uvs, tint=tint)


def framed(cell, size, at, rot=(0, 0, 0), prof=None, mat="pine", tint=WALNUT, mount=0.0, cord=None):
    """A picture in a moulded frame, facing z. cord: how high its nail is."""
    w, h = size
    prof = prof or [(0, 0), (0, 0.020), (0.006, 0.026), (0.018, 0.024), (0.026, 0.016), (0.034, 0.014), (0.036, 0.006)]
    b = prof[-1][0]
    with M.at(at, rot):
        ringed(w + 2 * (b + mount), h + 2 * (b + mount), prof, mat, tint, wood=M.specs[mat]["c"] == "wood", centre=False)
        if mount:
            ringed(w + 2 * mount, h + 2 * mount, [(0, 0.006), (mount - 0.004, 0.006), (mount, 0.003)], "white_gloss", IVORY, centre=False)
        card(cell, (w, h), (0, 0, 0.004 if mount else 0.007))
    if cord:
        a = math.radians(rot[2])
        top = h / 2 + b + mount
        ends = [(at[0] + s * w * 0.32 * math.cos(a) - top * math.sin(a), at[1] + s * w * 0.32 * math.sin(a) + top * math.cos(a), at[2] + 0.004) for s in (-1, 1)]
        nail = (at[0] + 0.01, at[1] + cord, at[2] + 0.006)
        M.tube([ends[0], nail, ends[1]], 0.0022, "cloth", seg=4, tint="#8a7a58", caps=False)
        M.ball(0.008, nail, "brass", seg=8, rings=5)


# The room unrolled: u runs along the left wall from the cut, along the back
# wall and out along the right wall to the cut again; v is the height.
TURN1, TURN2, END = Z_CUT - Z_BACK, Z_CUT - Z_BACK + X1 - X0, 2 * (Z_CUT - Z_BACK) + X1 - X0


def on_wall(u, v, out=0.0, rot=0.0):
    """Work facing a wall: x runs along it, y up, z out into the room."""
    if u < TURN1:
        return M.at((X0 + out, v, Z_CUT - u), (0, 90, rot))
    if u < TURN2:
        return M.at((X0 + u - TURN1, v, Z_BACK + out), (0, 0, rot))
    return M.at((X1 - out, v, Z_BACK + u - TURN2), (0, -90, rot))


def back_u(x):
    return TURN1 + x - X0


def left_u(z):
    return Z_CUT - z


def right_u(z):
    return TURN2 + z - Z_BACK


# ---------------------------------------------------------------- the lining

WINDOW = (3.05, 5.0, 1.05, 1.6)      # centre x, y, width, height
DOOR = (0.35, 1.25, Y0 + 2.0)        # z from, to, top
CHIMNEY = (-1.9, -1.1, -1.75)        # x from, to, front
SHELF = 0.19                         # how far the mantelshelf stands out from it
CASE = (-0.80, 1.00)                 # the bookcase, z from, to


def lining():
    # wallpaper, one long strip round the room so the print turns the corners
    def paper(u0, u1, v0, v1, hole=None):
        us = sorted({u0, u1, *(hole[:2] if hole else ())})
        vs = sorted({v0, v1, *(hole[2:] if hole else ())})
        v, f, uv = [], [], []
        for b in vs:
            for a in us:
                v.append((a - (u0 + u1) / 2, b, 0))
        n = len(us)
        for j in range(len(vs) - 1):
            for i in range(n - 1):
                if hole and hole[0] <= us[i] < hole[1] and hole[2] <= vs[j] < hole[3]:
                    continue
                f.append((j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i))
                uv.append([((us[a] + 0.32) / 1.3, (vs[b] - 0.55) / 1.3) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))])
        with on_wall((u0 + u1) / 2, 0):
            M.mesh(v, f, "surf_paper", uvs=uv)

    lo, hi = DADO - 0.03, CEIL - 0.13
    u0, u1 = left_u(CASE[1]), left_u(CASE[0])
    paper(0, u0 + 0.02, lo, hi)
    paper(u0 + 0.02, u1 - 0.02, Y0 + 2.95, hi)
    paper(u1 - 0.02, TURN1, lo, hi)
    paper(TURN1, back_u(CHIMNEY[0]), lo, hi)
    x, y, w, h = WINDOW
    paper(back_u(CHIMNEY[1]), TURN2, lo, hi, (back_u(x - w / 2), back_u(x + w / 2), y - h / 2, y + h / 2))
    d0, d1 = right_u(DOOR[0]), right_u(DOOR[1])
    paper(TURN2, d0, lo, hi)
    paper(d0, d1, DOOR[2], hi)
    paper(d1, END, lo, hi)

    # the dado: raised and fielded panels, cream paint gone a little yellow
    field = [(0, 0.016), (0.046, 0.016), (0.050, 0.022), (0.062, 0.020), (0.070, 0.004), (0.082, 0.003), (0.112, 0.011)]
    for a, b in ((0, u0), (u1, TURN1), (TURN1, back_u(CHIMNEY[0])), (back_u(CHIMNEY[1]), TURN2), (TURN2, d0 - 0.10), (d1 + 0.10, END)):
        n = max(1, round((b - a) / 0.56))
        for i in range(n):
            with on_wall(a + (i + 0.5) * (b - a) / n, (Y0 + 0.13 + DADO - 0.05) / 2):
                ringed((b - a) / n, DADO - 0.05 - Y0 - 0.13, field, "white_gloss", tint_of(CREAM) if i % 3 else tuple(c * 0.97 for c in tint_of(CREAM)))
    skirting = [(0, 0), (0.026, 0), (0.026, 0.105), (0.020, 0.120), (0.012, 0.128), (0.010, 0.146), (0, 0.150)]
    rail = [(0, 0), (0.014, 0), (0.018, 0.014), (0.032, 0.024), (0.035, 0.040), (0.048, 0.046), (0.048, 0.060), (0.040, 0.067), (0, 0.067)]
    walks = [[(X0, Z_CUT), (X0, CASE[1])], [(X0, CASE[0]), (X0, Z_BACK), (CHIMNEY[0], Z_BACK)],
             [(CHIMNEY[1], Z_BACK), (X1, Z_BACK), (X1, DOOR[0] - 0.10)], [(X1, DOOR[1] + 0.10), (X1, Z_CUT)]]
    for w_ in walks:
        sweep(skirting, w_, "white_gloss", BONE, Y0)
        sweep(rail, w_, "white_gloss", CREAM, DADO - 0.062)

    # the cornice, in one piece, round the chimney too
    crown = [(0, -0.165), (0.012, -0.165), (0.016, -0.150), (0.030, -0.146), (0.035, -0.126), (0.050, -0.100), (0.074, -0.068), (0.102, -0.046),
        (0.124, -0.038), (0.132, -0.018), (0.142, -0.014), (0.142, 0), (0, 0)]
    a, b, z = CHIMNEY
    sweep(crown, [(X0, Z_CUT), (X0, Z_BACK), (a, Z_BACK), (a, z), (b, z), (b, Z_BACK), (X1, Z_BACK), (X1, Z_CUT)], "white_gloss", IVORY, CEIL)

    # the ends of the walls, where the house is sawn open (a hair behind the paper)
    for x in (X0 - 0.031, X1 + 0.031):
        M.box((0.06, Y1 - Y0, 0.03), (x, (Y0 + Y1) / 2, Z_CUT - 0.008), "white_gloss", tint=IVORY, bevel=0.006, skip="kbt")


def ceiling():
    M.boards("xz", X0 - 0.06, X1 + 0.06, Z_BACK, Z_CUT, CEIL, "white_wood", width=0.15, thick=0.02, gap=0.0006, run="u", face=-1, vary=0.05,
        tint=CREAM, lengths=3.4, wobble=0.0008)
    for x in (-0.62, 1.68):  # two beams, a hand's breadth off the thirds
        # (sawn off where the house is: bare wood, or the evening would paint the ends blue)
        M.box((0.17, 0.13, 4.4), (x, CEIL - 0.065, 0), "white_wood", tint=IVORY, bevel=0.016, seg=2, skip="t", grain="z", sawn="#eab384")
        for z in (-1.15, 0.7):
            for s in (-1, 1):
                M.cyl(0.009, 0.006, (x + s * 0.045, CEIL - 0.132, z + s * 0.05), "iron", seg=8, tint="#c9b9a0")


def floor():
    M.boards("xz", X0, X1, Z_BACK, Z_CUT + 0.012, Y0, "pine_floor", width=0.23, thick=0.028, gap=0.003, run="u", lengths=2.3, vary=0.14)
    # two nails where a board meets a joist
    v, f = [], []
    for i in range(19):
        z = Z_BACK + 0.116 + i * 0.2322
        for x in (-2.2, -0.9, 0.5, 1.9, 3.2):
            for s in (-1, 1):
                a, b = x + R.uniform(-0.012, 0.012), z + s * 0.066 + R.uniform(-0.006, 0.006)
                f.append(tuple(len(v) + k for k in range(6)))
                v += [(a + math.sin(k * math.pi / 3) * 0.0062, Y0 + 0.0014, b + math.cos(k * math.pi / 3) * 0.0062) for k in range(6)]
    M.mesh(v, f, "iron")
    # the edge of the floor, painted with a running wave
    w = X1 - X0 + 0.12
    cx = (X0 + X1) / 2
    M.box((w, 0.020, 0.05), (cx, Y0 - 0.039, Z_CUT - 0.012), "white_gloss", tint=IVORY, bevel=0.006, skip="kt")
    M.box((w, 0.150, 0.03), (cx, Y0 - 0.124, Z_CUT - 0.024), "white_gloss", tint=BOTTLE, bevel=0, skip="ktb")
    n = 15
    for i in range(n):
        card("frieze", (w / n, 0.118), (X0 - 0.06 + (i + 0.5) * w / n, Y0 - 0.112, Z_CUT - 0.007))
    M.box((w, 0.030, 0.05), (cx, Y0 - 0.186, Z_CUT - 0.012), "white_gloss", tint=IVORY, bevel=0.008, skip="k")
    # underneath: only where the room sticks out over the grass is it seen
    M.boards("xz", 2.6, X1 + 0.06, Z_BACK, Z_CUT, Y0 - 0.198, "white_wood", width=0.16, thick=0.02, gap=0.001, run="u", face=-1, vary=0.1, tint="#d9ccb0")


# ---------------------------------------------------------------- the fireplace


def chimney():
    a, b, z = CHIMNEY
    cx, w, top = (a + b) / 2, b - a, Y0 + 1.55
    # above the mantel: smooth plaster, limewashed
    M.box((w, CEIL - top, z - Z_BACK), (cx, (CEIL + top) / 2, (z + Z_BACK) / 2), "plaster", tint="#f0e4cc", bevel=0.014, seg=2, skip="kbt")
    # below it: blue sea pictures on glazed tiles, five across
    T = 0.48
    y0, ox0, ox1, oy1 = Y0 + 0.04, a + 0.16, b - 0.16, Y0 + 0.68

    def tiled(corners, uvs):
        M.mesh(corners, [(0, 1, 2, 3)], "surf_tiles", uvs=[uvs])

    for x0, x1, v0, v1 in ((a, ox0, y0, top), (ox1, b, y0, top), (ox0, ox1, oy1, top)):
        tiled([(x0, v0, z), (x1, v0, z), (x1, v1, z), (x0, v1, z)], [((x - a) / T, (v - y0) / T) for x, v in ((x0, v0), (x1, v0), (x1, v1), (x0, v1))])
    d = z - Z_BACK
    tiled([(a, y0, Z_BACK), (a, y0, z), (a, top, z), (a, top, Z_BACK)], [(0.35, 0), (0.35 + d / T, 0), (0.35 + d / T, (top - y0) / T), (0.35, (top - y0) / T)])
    tiled([(b, y0, z), (b, y0, Z_BACK), (b, top, Z_BACK), (b, top, z)], [(0, 0), (d / T, 0), (d / T, (top - y0) / T), (0, (top - y0) / T)])
    # the opening: a brass lip, soot behind it
    ow, oh = ox1 - ox0, oy1 - y0
    with M.at((cx, (y0 + oy1) / 2, z)):
        ringed(ow + 0.012, oh + 0.012, [(0, 0), (0, 0.010), (0.006, 0.014), (0.022, 0.014), (0.028, 0.006), (0.028, -0.03)], "brass", centre=False)
    D = 0.34
    k = [(ox0, y0, z), (ox1, y0, z), (ox1, oy1, z), (ox0, oy1, z), (ox0 + 0.05, y0, z - D), (ox1 - 0.05, y0, z - D), (ox1 - 0.05, oy1, z - D), (ox0 + 0.05, oy1, z - D)]
    M.mesh(k, [(4, 5, 6, 7), (0, 4, 7, 3), (5, 1, 2, 6), (0, 1, 5, 4), (7, 6, 2, 3)], "brick", tint="#8a7468")
    M.box((w + 0.26, 0.045, 0.52), (cx, Y0 + 0.018, z + 0.21), "stone", bevel=0.008, tint="#b8b0a4", skip="b")
    # andirons and two logs that will never burn again
    for s in (-1, 1):
        x = cx + s * 0.13
        M.tube([(x, y0 + 0.05, z - 0.26), (x, y0 + 0.05, z - 0.03), (x, y0 + 0.17, z + 0.0)], 0.009, "iron", seg=6)
        M.ball(0.020, (x, y0 + 0.19, z + 0.002), "brass", seg=12, rings=8)
        M.cyl(0.007, 0.05, (x, y0 + 0.025, z - 0.05), "iron", seg=6)
    for dx, dy, dz, r, ry in ((0, 0.10, -0.15, 0.042, 4), (0.02, 0.10, -0.06, 0.036, -7), (-0.01, 0.165, -0.11, 0.038, 12)):
        M.cyl(r, 0.36, (cx + dx, y0 + dy, z + dz), "old_timber", seg=10, rot=(0, ry, 90), tint="#6d5a48")

    # the mantelpiece: walnut, a dentil course, two scrolled brackets
    out = [(a - 0.0, Z_BACK), (a - 0.0, z), (b + 0.0, z), (b + 0.0, Z_BACK)]
    frieze = [(0, -0.185), (0.024, -0.185), (0.030, -0.172), (0.024, -0.160), (0.024, -0.070), (0.034, -0.062), (0.052, -0.044), (0.066, -0.036),
        (0.066, -0.030), (0, -0.030)]
    sweep(frieze, out, "pine", WALNUT, top + 0.030)
    n = 17
    for i in range(n):
        M.box((0.026, 0.026, 0.022), (a - 0.022 + (i + 0.5) * (w + 0.044) / n, top - 0.052, z + 0.036), "pine", tint=WALNUT, bevel=0, skip="ktb")
    M.box((w + 0.21, 0.036, d + SHELF), (cx, top + 0.018, (Z_BACK + z + SHELF) / 2), "pine", tint=WALNUT, bevel=0.009, seg=2, grain="x", skip="k")
    scroll = [(0, 0), (0.030, 0), (0.044, -0.030), (0.050, -0.062), (0.038, -0.092), (0.046, -0.120), (0.040, -0.150), (0.018, -0.166), (0, -0.170)]
    for x in (a + 0.08, b - 0.08):
        with M.at((x, top - 0.155, z), (0, -90, 0)):
            slab([(p, q) for p, q in scroll][::-1], 0.07, "pine", WALNUT, bevel=0.004)


# ---------------------------------------------------------------- the window


def window():
    x, y, w, h = WINDOW
    with M.at((x, y, Z_BACK)):
        # the garden, and a dark board behind it so no sky leaks in
        M.quad((w, h), (0, 0, -0.050), "surf_view")
        # the evening is light thrown on the picture from right in front of
        # it (8.5 W on this many square metres makes white 1.6), so it is
        # baked like everything else and shines the same in every engine
        M.light("lamp", (0, 0, -0.0455), watts=14.0, color="#ffffff", kind="AREA", size=(w, h), look=(0, 0, -1))
        M.quad((w + 0.1, h + 0.1), (0, 0, -0.056), "white_gloss", tint="#2a2420")
        ringed(w, h, [(0, 0.010), (0, -0.050)], "white_gloss", IVORY, centre=False)
        # sashes: the lower one is pushed up, and the evening comes in
        t = 0.038
        for dz, cy, sh in ((-0.034, h / 4, h / 2), (-0.014, h / 4 - 0.055, h / 2)):
            with M.at((0, cy, dz)):
                ringed(w - 0.02, sh, [(0, -0.008), (0, 0.010), (t - 0.008, 0.010), (t, 0.002), (t, -0.008)], "white_gloss", IVORY, centre=False)
                for i in (1, 2):
                    M.box((0.018, sh - 2 * t, 0.014), ((i / 3 - 0.5) * (w - 2 * t), 0, 0), "white_gloss", tint=IVORY, bevel=0.003, skip="ktb")
                M.box((w - 2 * t, 0.018, 0.014), (0, 0, 0), "white_gloss", tint=IVORY, bevel=0.003, skip="klr")
        for sx in (-0.2, 0.2):  # finger lifts
            M.box((0.05, 0.012, 0.014), (sx, -0.045, 0.006), "brass", bevel=0.003)
        # architrave, head and sill
        arch = [(0, 0), (0, 0.014), (0.010, 0.018), (0.040, 0.020), (0.052, 0.026), (0.074, 0.028), (0.084, 0.034), (0.098, 0.034), (0.104, 0.022), (0.104, 0)]
        sweep(arch, [(-w / 2, -h / 2), (-w / 2, h / 2), (w / 2, h / 2), (w / 2, -h / 2)], "white_gloss", IVORY, 0, "wall")
        hw = w / 2 + 0.12
        head = [(0, 0), (0.036, 0), (0.040, 0.016), (0.052, 0.034), (0.066, 0.042), (0.066, 0.054), (0, 0.056)]
        sweep(head, [(-hw, 0), (hw, 0)], "white_gloss", IVORY, h / 2 + 0.100)
        M.box((w + 0.32, 0.034, 0.200), (0, -h / 2 - 0.017, 0.082), "white_gloss", tint=IVORY, bevel=0.010, seg=2, skip="k")
        M.box((w + 0.18, 0.060, 0.020), (0, -h / 2 - 0.064, 0.008), "white_gloss", tint=IVORY, bevel=0.005, skip="kt")

        # louvred shutters. The left one lies back against the wall; the wall
        # stops the right one half way
        def shutter(pos, turn, sw=0.50, sh=h - 0.02):
            with M.at(pos, (0, turn, 0)):
                with M.at((sw / 2, 0, 0)):
                    st, dp = 0.052, 0.026
                    for sx in (-1, 1):
                        M.box((st, sh, dp), (sx * (sw / 2 - st / 2), 0, 0), "white_gloss", tint=SEAGLASS, bevel=0.004)
                    for yy, hh in ((sh / 2 - 0.035, 0.07), (0.02, 0.06), (-sh / 2 + 0.045, 0.09)):
                        M.box((sw - 2 * st, hh, dp), (0, yy, 0), "white_gloss", tint=SEAGLASS, bevel=0.004, skip="lr", grain="x")
                    yy = -sh / 2 + 0.108
                    while yy < sh / 2 - 0.08:
                        if not -0.030 < yy < 0.068:
                            M.box((sw - 2 * st, 0.044, 0.007), (0, yy, 0), "white_gloss", tint=SEAGLASS if R.random() > 0.2 else "#7fb0ad",
                                rot=(-38 + R.uniform(-2, 2), 0, 0), bevel=0, skip="lr", grain="x")
                        yy += 0.0385
                for yy in (-0.55, 0.55):
                    M.cyl(0.007, 0.07, (0, yy, 0.0), "brass", seg=8)

        shutter((-w / 2 - 0.115, 0, 0.040), 180 + 6)
        shutter((w / 2 + 0.115, 0, 0.040), -62)


# ---------------------------------------------------------------- the door


def door():
    z0, z1, top = DOOR
    w, gap = z1 - z0, 0.07
    leaf = top - Y0 - gap
    with on_wall(right_u((z0 + z1) / 2), 0):
        # through the wall: jambs, head, a brass threshold the sea runs over
        for s in (-1, 1):
            M.box((0.02, top - Y0, 0.068), (s * (w / 2 + 0.0115), (top + Y0) / 2, -0.0245), "white_gloss", tint=IVORY, bevel=0, skip="b" + ("l" if s < 0 else "r"))
        M.box((w + 0.04, 0.02, 0.068), (0, top + 0.0115, -0.0245), "white_gloss", tint=IVORY, bevel=0, skip="tlr")
        M.box((w, 0.006, 0.072), (0, Y0 + 0.002, -0.022), "brass", bevel=0.002, skip="b")
        # the leaf: six panels, deep blue, a hundred years of hands
        with M.at((0, Y0 + gap, -0.034)):
            M.box((w - 0.008, leaf - 0.004, 0.030), (0, leaf / 2, -0.004), "white_gloss", tint=PETROL, bevel=0, skip="f")
            field = [(0, 0.012), (0.052, 0.012), (0.056, 0.018), (0.068, 0.016), (0.076, 0.002), (0.090, 0.001), (0.124, 0.010)]
            y = 0.002
            for hh in (0.58, 0.86, leaf - 1.446):
                for s in (-1, 1):
                    with M.at((s * (w - 0.008) / 4, y + hh / 2, 0)):
                        ringed((w - 0.008) / 2, hh, field, "white_gloss", PETROL if R.random() > 0.5 else "#2a6073")
                y += hh
            M.box((w - 0.10, 0.15, 0.003), (0, 0.092, 0.0135), "brass", bevel=0.001, skip="k")
            for sx in (-0.38, 0.38):
                for sy in (0.032, 0.152):
                    M.ball(0.005, (sx, sy, 0.015), "brass", seg=6, rings=4)
            # letter plate with somebody's letter half way through
            M.box((0.26, 0.075, 0.006), (0, 0.60, 0.016), "brass", bevel=0.003, skip="k")
            M.box((0.20, 0.036, 0.006), (0, 0.600, 0.022), "brass", bevel=0.002, skip="k", tint="#c9b48a", rot=(-24, 0, 0))
            card("letter", (0.115, 0.16), (0.01, 0.556, 0.052), (-28, 0, 90), both=True)
            # knob, rose, lock and a key with a tag
            kx = w / 2 - 0.064
            M.lathe([(0, 0), (0.030, 0), (0.030, 0.004), (0.022, 0.008), (0.011, 0.012), (0.011, 0.030), (0.022, 0.040), (0.029, 0.054),
                (0.026, 0.068), (0.014, 0.076), (0, 0.078)], (kx, 0.98, 0.012), "brass", seg=20, rot=(90, 0, 0))
            M.box((0.036, 0.10, 0.004), (kx, 0.86, 0.014), "brass", bevel=0.002, skip="k")
            M.tube([(kx, 0.865, 0.012), (kx, 0.865, 0.042)], 0.004, "brass", seg=6)
            M.tube([(kx + math.sin(t) * 0.013, 0.865 + math.cos(t) * 0.013, 0.046) for t in np.linspace(0, 6.28, 11)], 0.003, "brass", seg=5, caps=False)
            M.tube([(kx, 0.852, 0.046), (kx + 0.004, 0.83, 0.047), (kx + 0.002, 0.806, 0.045)], 0.0012, "cloth", seg=4, tint=CORAL)
            M.box((0.026, 0.046, 0.003), (kx + 0.003, 0.783, 0.043), "pine", bevel=0.002, rot=(4, 0, -8))
            for yy in (0.20, 0.98, 1.76):
                M.cyl(0.009, 0.11, (-w / 2 + 0.002, yy, 0.016), "brass", seg=8, bevel=0.002)
        arch = [(0, 0), (0, 0.016), (0.010, 0.020), (0.044, 0.022), (0.056, 0.030), (0.078, 0.032), (0.088, 0.038), (0.102, 0.038), (0.108, 0.024), (0.108, 0)]
        sweep(arch, [(-w / 2, Y0 + 0.0), (-w / 2, top), (w / 2, top), (w / 2, Y0 + 0.0)], "white_gloss", IVORY, 0, "wall")
        hw = w / 2 + 0.115
        head = [(0, 0), (0.042, 0), (0.046, 0.018), (0.060, 0.040), (0.078, 0.050), (0.078, 0.064), (0, 0.066)]
        sweep(head, [(-hw, 0), (hw, 0)], "white_gloss", IVORY, top + 0.104)
    M.anchor("door", (X1 - 0.02, Y0 + gap / 2, (z0 + z1) / 2))


# ---------------------------------------------------------------- the bookcase


def book(x, y, t, h, d, front, which, lean=0.0, left=0.0, right=0.0, dye=1.0):
    """One book, its back to the room. left/right: how high the neighbour
    stands, because only what sticks up over it is worth building."""
    cloth = tuple(c * dye for c in tint_of(SPINES[which][1]))
    cx, cy, cw, ch = CELLS["spines"]
    step = cw / len(SPINES)
    u0, u1, v0, v1 = (cx + which * step + 0.6) / 1024, (cx + (which + 1) * step - 0.6) / 1024, 1 - (cy + ch - 1) / 1024, 1 - (cy + 1) / 1024
    with M.at((x, y, front), (0, 0, lean)):
        # the back, gently rounded
        n, v, uv = 3, [], []
        for j in (0, h):
            for i in range(n + 1):
                k = i / n
                v.append(((k - 0.5) * t, j, math.sin(math.pi * k) * min(0.18 * t, 0.007) - 0.004))
        f = [(i, i + 1, n + 2 + i, n + 1 + i) for i in range(n)]
        for i in range(n):
            a, b = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
            uv.append(((a, v0), (b, v0), (b, v1), (a, v1)))
        M.mesh(v, f, "surf_prints", uvs=uv, tint=dye, smooth=True)
        # boards: all of a side that shows, a strip of one that hardly does
        v, f = [], []
        for s, near in ((-1, left), (1, right)):
            for lo, hi, back in ((near, h, d), (0, min(near, h), 0.03)):
                if hi - lo > 0.004:
                    q = [(s * t / 2, lo, -back), (s * t / 2, lo, -0.004), (s * t / 2, hi, -0.004), (s * t / 2, hi, -back)]
                    k = len(v)
                    v += q
                    f.append((k, k + 1, k + 2, k + 3) if s < 0 else (k + 3, k + 2, k + 1, k))
        M.mesh(v, f, "cloth", tint=cloth)
        # the top: boards, and paper a little lower down
        e, i, g = t / 2, max(t / 2 - 0.0035, t * 0.2), 0.006
        v = [(-e, h, -d), (-e, h, -0.004), (e, h, -0.004), (e, h, -d), (-i, h - g, -d), (-i, h - g, -0.012), (i, h - g, -0.012), (i, h - g, -d)]
        by_face(v, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (4, 5, 6, 7)], "cloth", [cloth, cloth, cloth, "#efe3c4"])


def row(x0, x1, y, room, lean_last=True, start=0.0, volumes=False):
    """Books side by side from x0 to about x1, on a shelf at y."""
    x, run, vol = x0, [], 0 if volumes else 3
    while x < x1 - 0.015:
        if vol < 3:
            which, t, h, d = vol, 0.036, min(0.235, room - 0.03), 0.17
            vol += 1
        else:
            which = R.randrange(3, len(SPINES))
            t = R.choice([0.016, 0.020, 0.026, 0.030, 0.036, 0.044, 0.056]) * R.uniform(0.9, 1.1)
            h = min(R.choice([0.165, 0.185, 0.2, 0.21, 0.225, 0.24, 0.265, 0.30]) * R.uniform(0.96, 1.04), room - 0.025)
            d = R.uniform(0.13, 0.20)
        if x + t > x1:
            break
        run.append([x + t / 2, t, h, d, R.uniform(0.225, 0.262), which])
        x += t + 0.0012
    for i, (cx, t, h, d, z, which) in enumerate(run):
        l = run[i - 1][2] - 0.01 if i else start
        r = run[i + 1][2] - 0.01 if i < len(run) - 1 else 0
        if lean_last and i == len(run) - 1 and x1 - x > 0.03:
            a = R.uniform(7, 13)
            book(cx + math.sin(math.radians(a)) * h - 0.002, y + 0.001, t, h, d, z, which, lean=a, dye=R.uniform(0.66, 1.08))
        else:
            book(cx, y, t, h, d, z, which, left=min(l, h), right=min(r, h), dye=R.uniform(0.66, 1.08))
    return x


def pile(x, y, n, turn=0, z=0.16):
    """Books lying down from x and on, not quite square."""
    for i in range(n):
        t, h, d = R.uniform(0.022, 0.042), R.uniform(0.20, 0.27) - i * 0.012, R.uniform(0.14, 0.18)
        which = R.randrange(3, len(SPINES))
        with M.at((x + R.uniform(-0.01, 0.01), y, z), (0, turn + R.uniform(-9, 9), 0)):
            with M.at((h, t / 2, d / 2 - 0.02), (0, 0, 90)):
                book(0, 0, t, h, d, 0, which, dye=R.uniform(0.9, 1.1))
        y += t
    return y


def jar(x, y, z, r, h, fill, label=None, cork=True):
    """Glass with something in it, and a label (one of four) if it has one."""
    with M.at((x, y, z), (0, R.uniform(-14, 14), 0)):
        M.lathe([(0, 0.004), (r * 0.94, 0.004), (r * 0.96, h * 0.62), (0, h * 0.66)], (0, 0, 0), "plaster", seg=14, tint=fill)
        M.lathe([(0, 0), (r * 0.96, 0), (r, 0.006), (r, h * 0.78), (r * 0.62, h * 0.90), (r * 0.62, h), (r * 0.68, h)], (0, 0, 0), "glass", seg=14)
        if cork:
            M.cyl(r * 0.60, h * 0.13, (0, h * 1.0, 0), "pine", seg=10, tint="#d3a877", bevel=0.003)
        if label is not None:
            u0, v0, u1, v1 = uv_of("labels")
            a, b = v1 - (v1 - v0) * (label + 1) / 4, v1 - (v1 - v0) * label / 4
            n, v, f, uv = 6, [], [], []
            for i in range(n + 1):
                g = (i / n - 0.5) * 1.7
                v += [(math.sin(g) * (r + 0.001), h * 0.22, math.cos(g) * (r + 0.001)), (math.sin(g) * (r + 0.001), h * 0.52, math.cos(g) * (r + 0.001))]
            for i in range(n):
                f.append((i * 2, i * 2 + 2, i * 2 + 3, i * 2 + 1))
                p, q = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
                uv.append(((p, a), (q, a), (q, b), (p, b)))
            M.mesh(v, f, "surf_prints", uvs=uv, smooth=True)


# One turn of a conch in section, measured from its tip: (out from the axis,
# down). The shell is this curve carried round the axis while it grows.
CONCH = [(0.30, 0.50), (0.45, 0.57), (0.585, 0.69), (0.580, 0.88), (0.50, 1.10), (0.38, 1.34), (0.24, 1.58), (0.13, 1.80), (0.06, 1.72), (0.08, 1.36),
    (0.11, 1.00), (0.18, 0.68)]


def conch(at, L, turn=0, tint="#ecc9a6"):
    """A conch L long, lying on its belly with the pink mouth toward +z."""
    n, step, K = 70, 2 * math.pi / 16, len(CONCH)
    v, f, t = [], [], []

    def ring_(i, inner=0.0):
        """Section i; `inner` draws it in toward its own middle."""
        a, g = (i - n) * step, 1.75 ** ((i - n) / 16) if i else 0.0
        lip = max(0.0, 1 - (n - i) / 3.5) ** 2
        for k, (r, d) in enumerate(CONCH):
            out = math.sin(math.pi * min(k, 7) / 7)
            r *= 1 + 0.46 * lip * out                      # the lip flares
            if k == 2 and i % 2 == 1 and i > n - 40:       # a crown of knobs
                r, d = r * 1.16, d - 0.05
            r, d = r + (0.30 - r) * inner, d - 0.14 * lip * (1 if k < 4 else 0) + (1.05 - d) * inner
            v.append((r * g * math.cos(a), -d * g, r * g * math.sin(a)))

    def strip(a, b, ks, paint):
        for k in ks:
            f.append((a * K + k, b * K + k, b * K + (k + 1) % K, a * K + (k + 1) % K))
            t.append(paint(k))

    pale = tuple(0.4 * a + 0.6 * b for a, b in zip(tint_of(tint), tint_of("#fff3e2")))
    warm = tuple(c * q for c, q in zip(tint_of(tint), (0.92, 0.78, 0.68)))
    for i in range(n + 1):
        ring_(i)
        if i:      # what the next turn covers is left out
            strip(i - 1, i, range(4 if i < n - 15 else 8), lambda k: (pale, warm, tint, pale, tint, pale, warm, pale)[k])
    for j, c in enumerate(("#ffe0cc", "#f9b8a4", "#f09a86", "#e07f6c", "#bf5f50")):
        ring_(n - j * 0.9 - 0.1, 0.05 + 0.06 * j)
        strip(n + j, n + 1 + j, range(K), lambda k: c)
    f.append(tuple(range(len(v) - K, len(v)))[::-1])
    t.append("#8a3f38")
    # laid down, the mouth turned up a little: it rests on tip and shoulder
    lie = Matrix.Rotation(math.radians(-34), 3, "X") @ Matrix.Rotation(math.radians(74), 3, "Z") * (L / 1.8)
    v = [lie @ Vector(q) for q in v]
    low, mid = min(q.y for q in v), (min(q.x for q in v) + max(q.x for q in v)) / 2
    with M.at(at, (0, turn, 0)):
        by_face([(q.x - mid, q.y - low, q.z) for q in v], f, "white_gloss", t, smooth=True)


def globe(at, r=0.105):
    with M.at(at, (0, 35, 0)):
        M.lathe([(0, 0), (0.065, 0), (0.065, 0.008), (0.05, 0.016), (0.014, 0.026), (0.010, 0.05)], (0, 0, 0), "pine", seg=18, tint=WALNUT)
        c = 0.052 + r + 0.012
        with M.at((0, c, 0), (0, 0, -23)):
            # land is painted on by latitude and chance: islands, mostly
            n, m = 20, 12
            v = [(math.sin(math.pi * j / m) * math.sin(2 * math.pi * i / n) * r, -math.cos(math.pi * j / m) * r,
                math.sin(math.pi * j / m) * math.cos(2 * math.pi * i / n) * r) for j in range(m + 1) for i in range(n)]
            f, t = [], []
            for j in range(m):
                for i in range(n):
                    f.append((j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i))
                    k = math.sin(i * 0.9 + j * 0.5) + math.sin(i * 0.37 - j * 0.9 + 2)
                    t.append("#d8b265" if k > 0.75 else "#a9b06a" if k > 0.5 else "#3f8f96" if j % 2 else "#3a868e")
            by_face(v, f, "white_gloss", t, smooth=True)
            for s in (-1, 1):
                M.ball(0.006, (0, s * (r + 0.006), 0), "brass", seg=8, rings=5)
        M.tube([(math.cos(a) * (r + 0.012), c + math.sin(a) * (r + 0.012), 0) for a in np.linspace(-2.1, 1.25, 15)], 0.0042, "brass", seg=5)


def radio(at):
    """Walnut, cloth front. It is tuned to Honolulu."""
    with M.at(at, (0, 5, 0)):
        w, h, d = 0.36, 0.215, 0.15
        prof = [(-w / 2, 0), (w / 2, 0)] + [(w / 2 - 0.045 + math.cos(a) * 0.045, h - 0.045 + math.sin(a) * 0.045)
            for a in np.linspace(0, math.pi / 2, 5)] + [(-w / 2 + 0.045 - math.sin(a) * 0.045, h - 0.045 + math.cos(a) * 0.045) for a in np.linspace(0, math.pi / 2, 5)]
        with M.at((0, 0.008, 0)):
            slab(prof, d, "pine", WALNUT, bevel=0.006, back=False)
            card("radio", (w - 0.030, h - 0.034), (0, h / 2, d / 2 + 0.001))
            for x in (0.078, 0.146):
                M.cyl(0.0135, 0.012, (x, 0.060, d / 2 + 0.006), "white_gloss", seg=14, rot=(90, 0, 0), tint=CREAM, bevel=0.003)
        M.tube([(0.13, h, -0.05), (0.16, h + 0.10, -0.05)], 0.0018, "tin", seg=5)


def ship_in_bottle(at):
    with M.at(at, (0, -8, 0)):
        for x in (-0.07, 0.07):
            M.box((0.014, 0.034, 0.07), (x, 0.017, 0), "pine", tint=WALNUT, bevel=0.003)
        with M.at((0, 0.070, 0), (0, 0, -90)):
            M.lathe([(0, -0.135), (0.036, -0.135), (0.043, -0.126), (0.043, 0.050), (0.030, 0.085), (0.013, 0.105), (0.013, 0.150), (0.016, 0.152),
                (0.016, 0.160), (0.012, 0.160)], (0, 0, 0), "glass", seg=18)
            M.cyl(0.0115, 0.03, (0, 0.158, 0), "pine", seg=10, tint="#cfa06c")
        M.box((0.17, 0.008, 0.052), (-0.045, 0.043, 0), "white_gloss", tint="#2f7f80", bevel=0.003)
        with M.at((-0.045, 0.036, 0)):
            slab([(-0.05, 0.010), (0.036, 0.010), (0.056, 0.026), (-0.058, 0.026)], 0.018, "pine", TEAK)
            for x, hh in ((-0.030, 0.046), (0.0, 0.049), (0.026, 0.042)):
                M.cyl(0.0012, hh, (x, 0.024 + hh / 2, 0), "pine", seg=5)
                for q in range(2):
                    M.box((0.001, hh * 0.36, 0.030 - q * 0.007), (x + 0.004, 0.036 + q * hh * 0.42, 0), "white_gloss", tint=IVORY, bevel=0)


def bookcase():
    w, h, d = CASE[1] - CASE[0], 3.02, 0.30
    levels = [0.115, 0.50, 0.88, 1.24, 1.58, 1.90, 2.215, 2.52, 2.86]
    with on_wall(left_u((CASE[0] + CASE[1]) / 2), Y0):
        T = 0.028
        for x in (-w / 2 + T / 2, w / 2 - T / 2):
            M.box((T, h - 0.06, d), (x, (h - 0.06) / 2, d / 2), "pine", tint=WALNUT, bevel=0.003, skip="k")
        M.box((0.024, h - 0.2, d - 0.02), (0, h / 2, d / 2 - 0.01), "pine", tint=WALNUT, bevel=0.002, skip="kbt")
        for i in range(12):  # back boards, in the shade
            M.box((w / 12 - 0.001, h - 0.12, 0.008), (-w / 2 + (i + 0.5) * w / 12, h / 2, 0.006), "pine", tint="#5d4433", bevel=0, vary=0.12, skip="kbtlr")
        for y in levels:
            for s in (-1, 1):
                M.box((w / 2 - 0.045, 0.022, d - 0.02), (s * (w / 4 - 0.002), y - 0.011 + R.uniform(-0.003, 0.003), d / 2 - 0.008), "pine",
                    tint=WALNUT, bevel=0.003, grain="x", skip="klr", rot=(0, 0, R.uniform(-0.3, 0.3)))
        M.box((w - 2 * T, 0.09, 0.02), (0, 0.045, d - 0.035), "pine", tint=WALNUT, bevel=0.003, grain="x", skip="k")
        # face moulding and the crown
        out = [(-w / 2, 0), (-w / 2, d), (w / 2, d), (w / 2, 0)]
        sweep([(0, 0), (0.010, 0.004), (0.016, 0.030), (0.034, 0.056), (0.044, 0.062), (0.044, 0.082), (0, 0.084)], out, "pine", WALNUT, h - 0.10)
        M.box((w + 0.07, 0.014, d + 0.036), (0, h - 0.010, d / 2 + 0.016), "pine", tint=WALNUT, bevel=0.003, grain="x", skip="k")
        sweep([(0, 0), (0.016, 0), (0.016, 0.075), (0.008, 0.090), (0, 0.092)], out, "pine", WALNUT, 0)

        a0, a1, b0, b1 = -w / 2 + T + 0.004, -0.018, 0.018, w / 2 - T - 0.004
        gap = [levels[i + 1] - 0.022 - levels[i] for i in range(8)]
        L = levels
        # the drowned shelf: swollen books, a gap where one has floated off
        x = row(a0, a0 + 0.40, L[0], gap[0])
        book(a0 + 0.62, L[0] + 0.02, 0.040, 0.27, 0.19, 0.25, 9, lean=62)
        row(b0, b0 + 0.30, L[0], gap[0], lean_last=False)
        row(b0 + 0.50, b1, L[0], gap[0])
        x = row(a0, a1 - 0.16, L[1], gap[1])
        conch((a1 - 0.095, L[1], 0.17), 0.17, -14)
        row(b0, b1 - 0.05, L[1], gap[1])
        radio((a0 + 0.25, L[2], 0.175))
        row(a0 + 0.50, a1, L[2], gap[2], lean_last=False)
        x = row(b0, b0 + 0.52, L[2], gap[2])
        pile(b1 - 0.29, L[2], 3, 4)
        row(a0, a1 - 0.03, L[3], gap[3])
        globe((b0 + 0.15, L[3], 0.17))
        row(b0 + 0.31, b1, L[3], gap[3], lean_last=False)
        x = row(a0, a0 + 0.36, L[4], gap[4])
        with M.at((a0 + 0.56, L[4], 0.21), (0, -14, 0)):
            framed("summer", (0.18, 0.138), (0, 0.085, 0), (-12, 0, 0), mat="brass", tint=None)
        row(a1 - 0.13, a1, L[4], gap[4], lean_last=False)
        row(b0, b1 - 0.02, L[4], gap[4])
        t = pile(a0 + 0.06, L[5], 4, -3)
        conch((a0 + 0.19, t, 0.17), 0.12, 12, "#f3dcc0")
        ship_in_bottle((a0 + 0.55, L[5], 0.19))
        row(a1 - 0.10, a1, L[5], gap[5], lean_last=False)
        row(b0, b1 - 0.02, L[5], gap[5], volumes=True)
        row(a0, a1 - 0.02, L[6], gap[6])
        for i, (fill, lab, r) in enumerate((("#dcbf86", 0, 0.050), ("#e7cdb6", 1, 0.056), ("#f3f0ea", 2, 0.046))):
            jar(b0 + 0.08 + i * 0.135, L[6], 0.19 + (i % 2) * 0.02, r, 0.165 + (i % 2) * 0.03, fill, lab)
        row(b0 + 0.47, b1, L[6], gap[6])
        # up under the crown: boxes, rolled charts
        M.box((0.36, 0.17, 0.22), (a0 + 0.21, L[7] + 0.085, 0.15), "cloth", tint="#8a5a3a", bevel=0.012, seg=2, rot=(0, 3, 0))
        for sx in (-0.10, 0.10):
            M.box((0.022, 0.174, 0.224), (a0 + 0.21 + sx, L[7] + 0.086, 0.151), "white_gloss", tint="#5a3524", bevel=0.004, rot=(0, 3, 0))
        for i in range(6):
            M.cyl(0.019, 0.30 + i % 3 * 0.05, (a0 + 0.60 + (i % 3) * 0.042 + (i // 3) * 0.02, L[7] + 0.02 + (i // 3) * 0.034, 0.19 + i * 0.004),
                "white_gloss", seg=10, rot=(90, 0, 0), tint=R.choice(["#efe2c0", "#e6d5ac", "#f3ead2"]))
        row(b0, b0 + 0.40, L[7], gap[7])
        pile(b1 - 0.30, L[7], 4, 2)


# ---------------------------------------------------------------- longboards


def longboard(i, L, at, rot, slim=1.0):
    """A sheet of old wood nine feet long. Origin at the tail; the deck looks
    along +z."""
    key = [(0, 0.0), (0.004, 0.090), (0.012, 0.118), (0.03, 0.146), (0.09, 0.196), (0.2, 0.243), (0.36, 0.276), (0.52, 0.285), (0.68, 0.272),
        (0.80, 0.240), (0.89, 0.190), (0.945, 0.138), (0.98, 0.082), (0.994, 0.046), (1, 0.0)]
    S = []
    for (a, _), (b, _) in zip(key, key[1:]):
        n = 5 if b - a > 0.08 else 1
        S += [a + (b - a) * k / n for k in range(n)]
    S.append(1)

    def wide(s):
        for q in range(len(key) - 1):
            if s <= key[q + 1][0]:
                p0, p1, p2, p3 = key[max(q - 1, 0)], key[q], key[q + 1], key[min(q + 2, len(key) - 1)]
                t = (s - p1[0]) / (p2[0] - p1[0])
                m1, m2 = (p2[1] - p0[1]) / max(p2[0] - p0[0], 1e-6) * (p2[0] - p1[0]), (p3[1] - p1[1]) / max(p3[0] - p1[0], 1e-6) * (p2[0] - p1[0])
                if q == 0 or q == len(key) - 2:
                    return p1[1] + (p2[1] - p1[1]) * t
                return (2 * t**3 - 3 * t * t + 1) * p1[1] + (t**3 - 2 * t * t + t) * m1 + (3 * t * t - 2 * t**3) * p2[1] + (t**3 - t * t) * m2
        return 0

    n, v, f, uv = 14, [], [], []
    for s in S:
        b, th = wide(s), 0.010 + 0.030 * (1 - abs(2 * s - 1) ** 5)
        z = 0.13 * max(0, (s - 0.62) / 0.38) ** 2.2 + 0.045 * max(0, (0.26 - s) / 0.26) ** 2
        for k in range(n):
            a = 2 * math.pi * k / n
            c, d = math.cos(a), math.sin(a)
            v.append((b * math.copysign(abs(c) ** 0.72, c), s * L, z + th * math.copysign(abs(d) ** 0.85, d) * (1 if d > 0 else 0.8)))
    side = lambda q: (i + 0.5 + max(-0.5, min(0.5, v[q][0] / 0.60)) * 0.985) / 3
    for r in range(len(S) - 1):
        for k in range(n):
            q = (r * n + k, r * n + (k + 1) % n, (r + 1) * n + (k + 1) % n, (r + 1) * n + k)
            f.append(q)
            uv.append([(side(c), 0.004 + 0.992 * v[c][1] / L) for c in q])
    with M.at(at, rot):
        M.mesh([(x * slim, y, z) for x, y, z in v], f, "surf_decks", uvs=uv, smooth=True)


def longboards():
    # three in the corner: two in front, and the tip of the third between them
    longboard(0, 2.98, (-2.37, Y0 + 0.01, -2.02), (-4.2, 0, 0.6))
    longboard(1, 2.80, (-2.555, Y0 + 0.01, -1.85), (-6.0, 7, 1.1))
    longboard(2, 2.62, (-2.25, Y0 + 0.01, -1.76), (-6.6, -5, 0.4), slim=0.86)


# ---------------------------------------------------------------- upholstery


def armchair():
    """Buttoned mustard velvet, curved round whoever sits in it. It has just
    noticed that it floats."""
    a, arm, th = 0.300, 0.235, 0.095
    total = 2 * arm + math.pi * a
    seat, low = 0.36, 0.165

    def plan(s):
        """Along the inside of the U: point and the way out."""
        q = s * total
        if q < arm:
            return (-a, arm - q), (-1, 0)
        if q > total - arm:
            return (a, q - total + arm), (1, 0)
        g = (q - arm) / a
        return (-a * math.cos(g), -a * math.sin(g)), (-math.cos(g), -math.sin(g))

    def crest(s):
        k = min(max((0.37 - abs(s - 0.5)) / 0.27, 0), 1)
        return 0.615 + 0.445 * k * k * (3 - 2 * k)

    LX, LY = total / 11, 0.112

    def tuft(s, y):
        u, w = s * total / LX, (y - 0.445) / LY
        p, q = u + w / 2, u - w / 2
        fp, fq = p - math.floor(p), q - math.floor(q)
        pillow = (16 * fp * (1 - fp) * fq * (1 - fq)) ** 0.5
        dp, dq = p - round(p), q - round(q)
        r = math.hypot((dp + dq) / 2 * LX, (dp - dq) * LY)
        return 0.034 * pillow + 0.004 - 0.016 * math.exp(-((r / 0.018) ** 2))

    def lean(s, y):
        """How far the back tips away at this height."""
        return (0.020 + 0.085 * max(0, (crest(s) - 0.615) / 0.445)) * max(0, (y - seat) / 0.68) ** 1.25

    NS, NI = 92, 30

    def inside(i, j):
        """Up the inside, puffed between the buttons: (outward, height)."""
        s = i / NS
        y = seat + (crest(s) - 0.045 - seat) * j / NI
        return lean(s, y) - tuft(s, y) * min(1, j / 3) * min(1, (NI - j) / 1.6), y

    rows, puff = [], []
    for i in range(NS + 1):
        s = i / NS
        (px, pz), (nx, nz) = plan(s)
        H = crest(s)
        line = [inside(i, j) for j in range(NI + 1)]
        puff.append([q[0] for q in line])
        top = lean(s, H - 0.045)
        for j in range(1, 7):  # over the roll
            g = math.pi * j / 7
            line.append((top + th / 2 - math.cos(g) * (th / 2 + 0.004), H - 0.045 + math.sin(g) * 0.052))
        for j in range(5):  # and down the back
            k = j / 4
            y = H - 0.055 - (H - 0.055 - low) * k
            line.append((lean(s, y) + th + 0.012 * math.sin(math.pi * k), y))
        rows.append([(px + nx * n, y, pz + nz * n) for n, y in line])
    n = len(rows[0])
    v = [p for r in rows for p in r]
    f = []
    for i in range(NS):
        for j in range(n - 1):
            a_, b_, c_, d_ = i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1
            if j >= NI:
                f.append((a_, b_, c_, d_))
                continue
            # the folds run aslant: cut every square along the fold, not across
            mid = inside(i + 0.5, j + 0.5)[0]
            along = abs(puff[i][j] + puff[i + 1][j + 1] - 2 * mid) < abs(puff[i + 1][j] + puff[i][j + 1] - 2 * mid)
            f += [(a_, b_, c_), (a_, c_, d_)] if along else [(a_, b_, d_), (b_, c_, d_)]
    uv = [[((c // n) * total / NS / 1.6, v[c][1] / 1.6) for c in q] for q in f]

    pos, turn = (-1.92, Y0, 0.86), 33
    with M.part("armchair", origin=(pos[0], WATER, pos[2])):
        with M.at((pos[0], pos[1] + 0.045, pos[2]), (3.5, turn, -5.5)):
            V, gold, dark = "surf_velvet", "#cb8526", "#7d4a12"
            M.mesh(v, f, V, uvs=uv, tint=gold, smooth=True)
            # the fronts of the arms: a padded shield, piped
            for s, r in ((-1, rows[0]), (1, rows[-1])):
                ring = [(r[0][0], low), (r[0][0], 0.27)] + [(p[0], p[1]) for p in r]
                n = len(ring)
                cx, cy = sum(p[0] for p in ring) / n, sum(p[1] for p in ring) / n
                vv = [(x, y, arm) for x, y in ring] + [(cx + (x - cx) * 0.72, cy + (y - cy) * 0.86, arm + 0.018) for x, y in ring] + [(cx, cy, arm + 0.022)]
                ff = [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)] + [(n + k, n + (k + 1) % n, 2 * n) for k in range(n)]
                M.mesh(vv, ff if s < 0 else [q[::-1] for q in ff], V, tint="#bd7a22", smooth=True)
                M.tube([(x, y, arm + 0.003) for x, y in ring[1:]], 0.0055, V, seg=5, tint=dark, caps=False)
            # buttons where the folds meet
            for j in range(6):
                for i in range(12):
                    s = (i + (0.5 if j % 2 else 0)) * LX / total
                    y = 0.445 + j * LY
                    if 0.02 < s < 0.98 and y < crest(s) - 0.065:
                        (px, pz), (nx, nz) = plan(s)
                        k = lean(s, y) - 0.003
                        M.ball(0.0085, (px + nx * k, y, pz + nz * k), V, seg=8, rings=5, tint="#8f5a18")
            # seat, front rail, a cushion that slid
            M.cushion((0.60, 0.170, 0.60), (0, 0.395, 0.0), V, puff=0.42, tint=gold, div=8)
            M.box((0.60, 0.17, 0.05), (0, 0.255, arm - 0.028), V, tint="#bd7a22", bevel=0.014, seg=2, skip="k")
            M.tube([(-0.30, 0.338, arm), (0, 0.341, arm + 0.004), (0.30, 0.338, arm)], 0.006, V, seg=5, tint=dark)
            # bullion fringe round the foot of it, two tones, a bit adrift
            line = [tuple(rows[i][-1][k] for k in (0, 2)) for i in range(NS, -1, -2)] + [(x, arm + 0.006) for x in np.linspace(-0.36, 0.36, 26)[1:-1]]
            m = len(line)
            vv, ff, tt = [], [], []
            for i, (x, z) in enumerate(line):
                q = 0.006 * math.sin(i * 1.9)
                k = math.hypot(x, z) or 1
                vv += [(x, low + 0.010, z), (x + x / k * (0.014 + q), 0.075 + 0.006 * math.sin(i * 2.7), z + z / k * (0.014 + q))]
            for i in range(m):
                j = (i + 1) % m
                ff.append((i * 2 + 1, i * 2, j * 2, j * 2 + 1)[::-1])
                tt.append(dark if i % 2 else "#dc9f3e")
            by_face(vv, ff, V, tt)
            M.tube([(x, low + 0.010, z) for x, z in line + line[:1]], 0.008, V, seg=5, tint=dark, caps=False)
            leg = [(0, 0.030), (0.010, 0.030), (0.013, 0.050), (0.020, 0.066), (0.014, 0.080), (0.022, 0.098), (0.026, 0.130), (0.026, 0.19)]
            for sx, z, r in ((-0.27, arm - 0.04, 0), (0.27, arm - 0.04, 0), (-0.22, -0.24, 0), (0.22, -0.24, 0)):
                M.lathe(leg, (sx, 0, z), "pine", seg=12, tint=WALNUT)
                M.cyl(0.013, 0.012, (sx, 0.034, z), "brass", seg=10)
                M.cyl(0.017, 0.012, (sx + 0.004, 0.017, z), "brass", seg=12, rot=(0, 25, 90), bevel=0.003)
            sitter()
            grip = M._m() @ Vector((0.262, 0.812, 0.158))      # his left hand
        rod(grip)


def floor_lamp():
    pos = (-2.41, Y0, 0.10)
    H, h, r0, r1 = 1.60, 0.29, 0.245, 0.135
    with M.part("floor_lamp", origin=pos):
        with M.at((pos[0], pos[1] + 0.019, pos[2]), (3.0, 0, -7.0)):      # it stands on the edge of its foot
            M.lathe([(0, 0), (0.150, 0), (0.152, 0.010), (0.140, 0.020), (0.128, 0.022), (0.096, 0.034), (0.052, 0.044), (0.030, 0.060),
                (0.018, 0.085), (0.024, 0.100), (0.014, 0.115), (0.0115, 0.20), (0.0115, 0.52), (0.020, 0.54), (0.027, 0.565), (0.020, 0.59),
                (0.0105, 0.61), (0.0105, 1.12), (0.018, 1.135), (0.022, 1.155), (0.016, 1.175), (0.0095, 1.19), (0.0095, H + 0.10)], (0, 0, 0),
                "brass", seg=18)
            # pleated silk, lit from inside: brightest where the bulb is
            n, v, f, uv = 44, [], [], []
            ys = [0, 0.03, 0.12, 0.20, 0.27, h]
            for y in ys:
                k = y / h
                r = r0 + (r1 - r0) * (k**0.88)
                for i in range(2 * n):
                    a = math.pi * i / n
                    q = r + (0.0055 if i % 2 else -0.0025) * (1 - 0.4 * k)
                    v.append((math.sin(a) * q, H - 0.02 + y + (0.004 * math.sin(a * 3) if y == 0 else 0), math.cos(a) * q))
            for j in range(len(ys) - 1):
                for i in range(2 * n):
                    k = (i + 1) % (2 * n)
                    f.append((j * 2 * n + i, j * 2 * n + k, (j + 1) * 2 * n + k, (j + 1) * 2 * n + i))
                    uv.append([(i * 0.05, ys[j] / 0.35), (i * 0.05 + 0.05, ys[j] / 0.35), (i * 0.05 + 0.05, ys[j + 1] / 0.35), (i * 0.05, ys[j + 1] / 0.35)])
            # one side of every pleat is doubled silk, and so are the two hems
            thin = [i % 2 == 1 and 0 < i // (2 * n) < len(ys) - 2 for i in range(len(f))]
            for mat, want in (("surf_glow", True), ("surf_shade", False)):
                some = [i for i in range(len(f)) if thin[i] == want]
                M.mesh(v, [f[i] for i in some], mat, uvs=[uv[i] for i in some])
            M.lathe([(r1 - 0.004, H - 0.02 + h), (r0 - 0.006, H - 0.02)], (0, 0, 0), "surf_shade", seg=24, tint="#ffe9c0")
            for y, r in ((H - 0.022, r0 + 0.003), (H - 0.02 + h, r1 + 0.002)):
                M.tube([(math.sin(g) * r, y, math.cos(g) * r) for g in np.linspace(0, 2 * math.pi, 37)], 0.0055, "cloth", seg=5, tint=WINE, caps=False)
            for i in range(44):  # glass beads along the hem
                g = 2 * math.pi * i / 44
                M.ball(0.0062, (math.sin(g) * (r0 + 0.002), H - 0.038, math.cos(g) * (r0 + 0.002)), "brass", seg=5, rings=4, squash=1.5)
            M.ball(0.038, (0, H + 0.09, 0), "bulb", seg=14, rings=10)
            for g in (0, 2.09, 4.19):
                M.tube([(0, H + h - 0.05, 0), (math.sin(g) * r1, H + h - 0.024, math.cos(g) * r1)], 0.0025, "brass", seg=4)
            M.lathe([(0.0095, 0), (0.0095, 0.05), (0.018, 0.06), (0.020, 0.078), (0.010, 0.094), (0, 0.104)], (0, H + h - 0.07, 0), "brass", seg=12)
            M.tube([(0.05, H + 0.06, 0.03), (0.052, H - 0.10, 0.032), (0.050, H - 0.14, 0.03)], 0.0016, "brass", seg=4)
            M.ball(0.008, (0.050, H - 0.145, 0.03), "brass", seg=8, rings=6)
            M.light("lamp", (0, H + 0.10, 0), watts=25, color="#ffb56a", radius=0.14)      # as soft as its shade


def coffee_table():
    """Tall enough to keep its feet wet and its coffee dry."""
    pos, top = (-2.46, Y0, 1.56), 0.835
    with M.at(pos, (0, 20, 0)):
        with M.at((0, top - 0.011, 0), (-90, 0, 0)):
            slab([(math.cos(g) * 0.244, math.sin(g) * 0.244) for g in np.linspace(0, 2 * math.pi, 41)[:-1]], 0.022, "pine", TEAK, bevel=0.007)
        M.lathe([(0.020, 0.20), (0.034, 0.215), (0.040, 0.25), (0.030, 0.29), (0.018, 0.32), (0.024, 0.36), (0.030, 0.42), (0.022, 0.52),
            (0.016, 0.60), (0.022, 0.64), (0.030, 0.66), (0.018, 0.68), (0.016, 0.74), (0.045, 0.79), (0.10, top - 0.020)], (0, 0, 0), "pine",
            seg=16, tint=TEAK)
        for g in (15, 135, 255):
            with M.at((0, 0, 0), (0, g, 0)):
                M.tube([(0.018, 0.245, 0), (0.07, 0.255, 0), (0.135, 0.175, 0), (0.18, 0.07, 0), (0.225, 0.018, 0), (0.255, 0.014, 0)],
                    [0.017, 0.017, 0.014, 0.012, 0.012, 0.014], "pine", seg=8, smooth_path=3, tint=TEAK)


def rug():
    """One corner has let go of the floor."""
    w, d = 2.55, 1.70
    cx, cz = 0.16, 0.92

    def lay(s, t):
        x, z = (s - 0.5) * w, (0.5 - t) * d
        far = max(0, s - 0.72) / 0.28 * max(0, 0.30 - t) / 0.30
        y = 0.007 + 0.005 * math.sin(s * 9 + t * 4) ** 2 + 0.17 * far**1.5 + 0.018 * math.exp(-(((s - 0.33 - 0.12 * t) / 0.022) ** 2))
        return (cx + x - 0.05 * far, Y0 + y, cz + z - 0.10 * far + 0.02 * math.sin(s * 5))

    e = 0.002
    M.sheet(lay, 40, 16, "surf_rug", uv=lambda s, t: (e + s * (1 - 2 * e), e + t * (1 - 2 * e)))
    # and that corner shows what it looks like underneath
    M.sheet(lambda s, t: Vector(lay(1 - s * 9 / 40, t * 5 / 16)) - Vector((0, 0.003, 0)), 9, 5, "surf_rug", uv=lambda s, t: (1 - e - s * 9 / 40, e + t * 5 / 16), tint="#b7a894")
    # knotted fringe at the two ends, every knot with its face to the room
    v, f, tt = [], [], []
    for end in (0, 1):
        for i in range(58):
            p, q = Vector(lay(end, (i + 0.15) / 58)), Vector(lay(end, (i + 0.85) / 58))
            o = (-1 if end == 0 else 1) * R.uniform(0.055, 0.085)
            m = (p + q) / 2 + Vector((o, 0.0 + 0.3 * max(0, p.y - Y0 - 0.02), R.uniform(-0.02, 0.02)))
            m.y = max(Y0 + 0.003, m.y - 0.008)
            k = len(v)
            v += [p, q, m]
            f.append((k, k + 1, k + 2) if (q - p).cross(m - p).dot(Vector((0, 0.09, 1))) > 0 else (k + 1, k, k + 2))
            tt.append(R.choice(["#eadfc4", "#dfd0ae", "#f2e9d3"]))
    by_face(v, f, "cloth", tt)


def banded(prof, bands):
    """A lathe profile with crisp painted rings. bands: [(up to y, tint), ...]
    from the bottom. Gives the points and a tint for each."""
    def rad(y):
        for (r0, y0), (r1, y1) in zip(prof, prof[1:]):
            if y0 <= y <= y1 and y1 > y0:
                return r0 + (r1 - r0) * (y - y0) / (y1 - y0)
        return prof[-1][0]

    pts, tints, y0 = [], [], prof[0][1]
    for y1, t in bands:
        mids = [p for p in prof if y0 + 0.002 < p[1] < y1 - 0.002]
        for p in [(rad(y0 + 0.0004), y0 + 0.0004)] + mids + [(rad(y1 - 0.0004), y1 - 0.0004)]:
            pts.append(p)
            tints.append(t)
        y0 = y1
    return pts, tints


def sitter():
    """The founder of the painting on the wall, forty years on: same stripes,
    same boater, white moustache. He has an armchair, a rod and all evening.
    Built in the armchair's own space, so he goes where it goes."""
    skin, cream, stripe = "#efc398", "#f7ecd4", "#cf4d38"
    W = "white_gloss"
    with M.at((0.0, 0.452, -0.055), (-7, 0, 3)):
        # turned from one piece: the bathing suit is painted on
        body = [(0.150, 0), (0.158, 0.05), (0.156, 0.14), (0.146, 0.24), (0.138, 0.32), (0.128, 0.385), (0.104, 0.430), (0.070, 0.452), (0.047, 0.462), (0.044, 0.490)]
        ys = [0.030, 0.075, 0.120, 0.165, 0.210, 0.255, 0.300, 0.345, 0.390, 0.430]
        pts, tt = banded(body, [(y, stripe if i % 2 else cream) for i, y in enumerate(ys)] + [(0.490, skin)])
        M.lathe(pts, (0, 0, 0), W, seg=22, tint=tt)
        with M.part("founder_head", origin=(0, 0.480, 0)):
            with M.at((0, 0.588, 0.006), (-3, 0, 0)):
                M.ball(0.112, (0, 0, 0), W, seg=26, rings=18, tint=skin)
                for s in (-1, 1):
                    M.ball(0.0115, (s * 0.038, 0.016, 0.1015), W, seg=10, rings=7, tint="#1d1512")
                    with M.at((0, 0, 0), (12, s * 37, 0)):
                        M.lathe([(0.021, 0), (0.017, 0.0022), (0, 0.0030)], (0, 0, 0.1105), W, seg=14, rot=(90, 0, 0), tint="#e79a80")
                    # half a moustache each side, and an eyebrow that has seen the sea
                    M.tube([(s * 0.004, -0.022, 0.112), (s * 0.030, -0.030, 0.113), (s * 0.058, -0.040, 0.100), (s * 0.080, -0.030, 0.082),
                        (s * 0.090, -0.014, 0.070)], [0.012, 0.0165, 0.0135, 0.0075, 0.002], W, seg=8, smooth_path=2, tint="#fbf7ec")
                    M.tube([(s * 0.020, 0.046, 0.104), (s * 0.040, 0.054, 0.0985), (s * 0.058, 0.046, 0.090)], [0.0045, 0.0062, 0.0030], W, seg=6, tint="#fbf7ec")
                    M.ball(0.018, (s * 0.110, -0.004, 0.0), W, seg=9, rings=7, squash=1.25, tint=skin)
                M.ball(0.0135, (0, -0.004, 0.115), W, seg=10, rings=7, tint="#e9ae86")
                # white hair round the back of the head, then the boater
                M.lathe([(0.086, -0.074), (0.107, -0.046), (0.1155, -0.010), (0.1155, 0.030), (0.108, 0.060)], (0, 0, -0.003), W, seg=18,
                    rot=(0, 100, 0), tint="#f6f1e4", arc=160)
                with M.at((0.0, 0.066, -0.004), (-9, 0, -5)):
                    M.lathe([(0.112, -0.004), (0.186, -0.004), (0.190, 0.002), (0.186, 0.008), (0.122, 0.009), (0.1215, 0.011), (0.120, 0.044),
                        (0.119, 0.045), (0.117, 0.082), (0.108, 0.091), (0, 0.092)],
                            (0, 0, 0), W, seg=28, tint=["#e2bd74"] * 5 + ["#b93c2c"] * 2 + ["#ecca86"] * 4)
        for s, line, hand in ((-1, [(-0.128, 0.375, 0.02), (-0.215, 0.285, 0.10), (-0.292, 0.262, 0.205)], (-0.294, 0.268, 0.220)),
                (1, [(0.128, 0.375, 0.02), (0.200, 0.300, 0.13), (0.262, 0.345, 0.235)], (0.266, 0.352, 0.246))):
            M.ball(0.042, (s * 0.122, 0.372, 0.012), W, seg=12, rings=8, tint=cream)
            M.tube(line, [0.026, 0.024, 0.021], W, seg=9, smooth_path=2, tint=skin)
            M.ball(0.032, hand, W, seg=12, rings=8, tint=skin)
        # coffee, in the hand that is free
        with M.at((-0.286, 0.292, 0.262), (4, 40, 5)):
            M.lathe([(0, -0.030), (0.031, -0.030), (0.034, -0.026), (0.034, 0.012), (0.034, 0.013), (0.034, 0.026), (0.034, 0.027), (0.035, 0.046),
                (0.031, 0.046), (0.030, 0.034)], (0, 0, 0), W, seg=16, tint=["#f8f0dc"] * 4 + ["#3568a0"] * 2 + ["#f8f0dc"] * 4)
            M.lathe([(0.030, 0.036), (0, 0.036)], (0, 0, 0), W, seg=14, tint="#3a2114")
        M.anchor("steam", (-0.286, 0.345, 0.262))
        # peg legs over the edge of the seat; one clog has already sailed
        for s in (-1, 1):
            M.tube([(s * 0.080, 0.050, 0.085), (s * 0.092, 0.082, 0.325), (s * 0.094, 0.060, 0.375), (s * 0.098, -0.110, 0.400),
                (s * 0.100, -0.330, 0.415)], [0.038, 0.034, 0.033, 0.028, 0.025], W, seg=9, smooth_path=2, tint=skin)
            M.tube([(s * 0.080, 0.050, 0.085), (s * 0.088, 0.071, 0.235)], [0.047, 0.045], W, seg=10, tint=stripe)
            if s < 0:
                M.ball(0.040, (s * 0.102, -0.350, 0.445), W, seg=12, rings=8, squash=0.62, tint=skin)
                M.ball(0.034, (s * 0.103, -0.352, 0.485), W, seg=12, rings=8, squash=0.60, tint=skin)
            else:
                with M.at((s * 0.102, -0.402, 0.462), (4, 0, 0)):
                    clog("#e2a33c", 8)


def rod(hand):
    """Split cane, a brass reel, and a line with a red and white float where
    the water usually is. `hand`: where he holds it, in the house."""
    W = "white_gloss"
    tip = Vector((-0.93, 5.02, 1.47))
    h = Vector(hand)
    d = (tip - h).normalized()
    butt = h - d * 0.17
    L = (tip - butt).length
    sag = lambda k: Vector((0.02, -0.055, 0.02)) * max(0, k - 0.45) ** 2 * 3.3
    P = [butt + d * L * k + sag(k) for k in (0, 0.10, 0.22, 0.24, 0.40, 0.55, 0.70, 0.82, 0.92, 1.0)]
    M.tube(P[:3], [0.0125, 0.0135, 0.0105], W, seg=8, tint="#d2a56c")
    M.tube(P[2:], [0.0072, 0.0068, 0.0060, 0.0052, 0.0044, 0.0036, 0.0028, 0.0020], W, seg=6, tint="#8a4f2a")
    M.ball(0.014, butt, "brass", seg=8, rings=6)
    for k in (0.24, 0.40, 0.55, 0.70, 0.82, 0.92, 1.0):          # whippings and rings
        p = butt + d * L * k + sag(k)
        M.tube([p - d * 0.007, p + d * 0.007], 0.0085 - 0.0052 * k, W, seg=6, tint="#c23c28", caps=False)
    side = d.cross(Vector((0, 0, 1))).normalized()
    reel = butt + d * 0.305 - side * 0.030
    M.tube([reel - Vector((0, 0, 0.016)), reel + Vector((0, 0, 0.016))], 0.026, "brass", seg=14)
    M.tube([reel + Vector((0, 0, 0.020)), reel + Vector((0.014, -0.012, 0.020)), reel + Vector((0.014, -0.012, 0.036))], 0.003, "brass", seg=4)
    end = P[-1]
    bob = Vector((end.x + 0.035, WATER + 0.006, end.z + 0.02))
    M.tube([reel + side * 0.020, butt + d * L * 0.40 - side * 0.009, end], 0.0010, W, seg=3, tint="#e9e2cf", caps=False)
    M.tube([end, (end + bob) / 2 + Vector((0.006, 0, 0.004)), bob], 0.0013, W, seg=3, tint="#f3ecd8", caps=False)
    with M.at(tuple(bob), (6, 0, 9)):
        M.lathe([(0, -0.030), (0.004, -0.029), (0.019, -0.012), (0.024, 0.0), (0.024, 0.001), (0.017, 0.018), (0.005, 0.028), (0.0042, 0.029),
            (0.0036, 0.058), (0, 0.059)], (0, 0, 0), W, seg=14, tint=["#fbf4e2"] * 4 + ["#cf3a26"] * 3 + ["#fbf4e2"] * 3)
    hook = bob + Vector((0.006, -0.155, 0))
    M.tube([bob - Vector((0, 0.028, 0)), hook], 0.0010, W, seg=3, tint="#e9e2cf", caps=False)
    M.tube([hook, hook + Vector((0.001, -0.022, 0)), hook + Vector((0.009, -0.032, 0)), hook + Vector((0.017, -0.024, 0)),
        hook + Vector((0.016, -0.014, 0))], 0.0016, "brass", seg=4)
    M.tube([hook + Vector((-0.006, -0.012, 0.004)), hook + Vector((0.004, -0.022, 0.006)), hook + Vector((0.012, -0.034, 0.002)),
        hook + Vector((0.026, -0.030, 0.004)), hook + Vector((0.034, -0.040, 0))], 0.0042, W, seg=5, tint="#e08a7a")


def chest():
    """Painted in 1787 for somebody's wedding linen."""
    w, h, d = 0.96, 0.36, 0.46
    with M.at((3.18, Y0, -1.90), (0, -4, 0)):
        for sx in (-1, 1):
            for sz in (-1, 1):
                M.ball(0.045, (sx * (w / 2 - 0.07), 0.040, sz * (d / 2 - 0.07)), "white_gloss", seg=14, rings=8, squash=0.9, tint=WINE)
        M.box((w, h, d), (0, 0.075 + h / 2, 0), "white_gloss", tint=CHEST, bevel=0.006, skip="tk")
        card("chest", (w - 0.03, h - 0.03), (0, 0.075 + h / 2, d / 2 + 0.0015))
        # a coffered lid
        prof = [(math.sin(g) * (d / 2 + 0.016), math.cos(g) * 0.105) for g in np.linspace(-math.pi / 2, math.pi / 2, 11)]
        with M.at((0, 0.075 + h + 0.022, 0), (0, 90, 0)):
            slab(prof[::-1], w + 0.030, "white_gloss", CHEST)
        M.box((w + 0.036, 0.026, d + 0.036), (0, 0.075 + h + 0.013, 0), "white_gloss", tint="#294f6e", bevel=0.005, skip="k")
        for x in (-0.30, 0.30):  # iron straps over the lid and down the front
            v, f = [], []
            for i, (z, y) in enumerate(prof):
                k = 1.022
                v += [(x - 0.018, 0.075 + h + 0.022 + y * k + 0.002, z * k), (x + 0.018, 0.075 + h + 0.022 + y * k + 0.002, z * k)]
            f = [(i * 2, i * 2 + 2, i * 2 + 3, i * 2 + 1) for i in range(len(prof) - 1)]
            M.mesh(v, f, "iron", tint="#d8d2c8", smooth=True)
            M.box((0.036, 0.09, 0.005), (x, 0.075 + h - 0.018, d / 2 + 0.021), "iron", tint="#d8d2c8", bevel=0.0015)
        M.box((0.085, 0.105, 0.006), (0, 0.075 + h - 0.045, d / 2 + 0.004), "iron", tint="#e8e0d2", bevel=0.002)
        M.cyl(0.008, 0.004, (0, 0.075 + h - 0.045, d / 2 + 0.008), "iron", seg=8, rot=(90, 0, 0), tint="#555555")
        for s in (-1, 1):
            M.tube([(s * (w / 2 + 0.006), 0.30, -0.06), (s * (w / 2 + 0.03), 0.285, -0.055), (s * (w / 2 + 0.034), 0.24, 0),
                (s * (w / 2 + 0.03), 0.285, 0.055), (s * (w / 2 + 0.006), 0.30, 0.06)], 0.007, "iron", seg=6, smooth_path=3, tint="#d8d2c8")


# ---------------------------------------------------------------- on the mantel


def disc_card(cell, r, at, rot=(0, 0, 0), seg=30, dome=0.0):
    """A round print: a dial, a label."""
    u0, v0, u1, v1 = uv_of(cell)
    v, f, uv = [(0, 0, dome)], [], []
    for i in range(seg):
        g = 2 * math.pi * i / seg
        v.append((math.sin(g) * r, math.cos(g) * r, 0))
    at_ = lambda x, y: (u0 + (u1 - u0) * (x / r * 0.5 + 0.5), v0 + (v1 - v0) * (y / r * 0.5 + 0.5))
    for i in range(seg):
        j = (i + 1) % seg
        f.append((0, j + 1, i + 1))
        uv.append([at_(*v[k][:2]) for k in (0, j + 1, i + 1)])
    with M.at(at, rot):
        M.mesh(v, f, "surf_prints", uvs=uv)


def trophy(at, h, metal="brass", turn=0, lid=False, tint=None):
    k = 0.74 if lid else 1.0                       # the big one has a small foot
    base = [(0, 0), (0.30 * k, 0), (0.30 * k, 0.07), (0.25 * k, 0.10), (0.22 * k, 0.155), (0, 0.16)]
    cup = [(0.12, 0.155), (0.07, 0.19), (0.045, 0.26), (0.072, 0.30), (0.045, 0.34), (0.10, 0.39), (0.20, 0.46), (0.265, 0.58), (0.280, 0.74),
        (0.315, 0.78), (0.300, 0.79), (0.262, 0.75), (0.22, 0.58), (0, 0.48)]
    with M.at(at, (0, turn, 0)):
        M.lathe([(r * h, y * h) for r, y in base], (0, 0, 0), "pine", seg=16, tint=EBONY)
        M.lathe([(r * h, y * h) for r, y in cup], (0, 0, 0), metal, seg=18, tint=tint)
        for s in (-1, 1):
            M.tube([(s * r * h, y * h, 0) for r, y in ((0.27, 0.72), (0.36, 0.77), (0.43, 0.70), (0.40, 0.58), (0.30, 0.50), (0.215, 0.49))],
                0.017 * h, metal, seg=5, smooth_path=2, tint=tint)
        M.box((0.17 * h, 0.05 * h, 0.004), (0, 0.045 * h, 0.298 * k * h), "brass", bevel=0.001, skip="k")
        if lid:  # on top, somebody very small who won it
            M.lathe([(0.29 * h, 0.77 * h), (0.24 * h, 0.83 * h), (0.10 * h, 0.87 * h), (0.045 * h, 0.90 * h), (0.03 * h, 0.93 * h)], (0, 0, 0), metal, seg=18)
            with M.at((0, 0.945 * h, 0), (0, 20, -12)):
                M.ball(0.17 * h, (0, 0, 0), metal, seg=12, rings=6, squash=0.12)
                M.lathe([(0.052 * h, 0.01 * h), (0.034 * h, 0.17 * h), (0, 0.185 * h)], (0, 0, 0), metal, seg=8)
                M.ball(0.052 * h, (0, 0.225 * h, 0), metal, seg=10, rings=7)
                M.tube([(-0.13 * h, 0.17 * h, 0.02 * h), (0, 0.14 * h, 0), (0.13 * h, 0.12 * h, 0.02 * h)], 0.013 * h, metal, seg=5)


def mantel():
    top, z = Y0 + 1.55 + 0.036, CHIMNEY[2]
    # the clock. Its hands are parts of their own: it can tell the real time
    with M.at((-1.50, top, -1.668), (0, 7, 0)):
        w, sh = 0.225, 0.155
        for sx in (-1, 1):
            for sz in (-1, 1):
                M.ball(0.012, (sx * 0.10, 0.010, sz * 0.042), "brass", seg=10, rings=6)
        M.box((w + 0.040, 0.026, 0.125), (0, 0.033, 0), "pine", tint=WALNUT, bevel=0.007, seg=2, grain="x")
        arch = [(-w / 2, 0), (w / 2, 0)] + [(math.cos(g) * w / 2, sh + math.sin(g) * w / 2) for g in np.linspace(0, math.pi, 17)]
        with M.at((0, 0.046, 0)):
            slab(arch, 0.10, "pine", WALNUT, bevel=0.006)
            disc_card("dial", 0.083, (0, sh - 0.004, 0.0515))
            M.lathe([(0.098, 0), (0.094, 0.010), (0.086, 0.012), (0.080, 0.007), (0.080, 0)], (0, sh - 0.004, 0.050), "brass", seg=30, rot=(90, 0, 0))
            M.box((0.12, 0.020, 0.003), (0, 0.024, 0.0515), "brass", bevel=0.001, skip="k")
            for n, l, t in (("clock_hour", 0.040, 0.0058), ("clock_minute", 0.062, 0.0042)):
                with M.part(n, origin=(0, sh - 0.004, 0.0535 if n == "clock_hour" else 0.0560)):
                    zz = 0.0535 if n == "clock_hour" else 0.0560
                    with M.at((0, 0, zz)):
                        slab([(-t, sh - 0.018), (t, sh - 0.018), (t * 0.55, sh - 0.004 + l * 0.7), (0, sh - 0.004 + l),
                            (-t * 0.55, sh - 0.004 + l * 0.7)], 0.0016, "iron", "#6a6a70", back=False)
            M.lathe([(0.020, 0), (0.008, 0.012), (0.012, 0.026), (0.006, 0.036), (0, 0.046)], (0, sh + w / 2 - 0.003, 0), "brass", seg=12)
        M.anchor("clock", (0, 0.046 + sh, 0.05))
    # what the family won, year by year
    trophy((-1.93, top, -1.672), 0.235, "tin", 12)
    trophy((-1.085, top, -1.636), 0.360, "brass", -10, lid=True)
    trophy((-1.255, top, -1.690), 0.165, "tin", 25)
    conch((-1.785, top, -1.625), 0.135, 10)
    M.box((0.052, 0.016, 0.034), (-1.665, top + 0.008, -1.635), "white_gloss", tint="#b8452f", bevel=0.001, rot=(0, 24, 0))
    # postcards from people who chose the other kind of holiday
    card("card1", (0.135, 0.0945), (-1.33, top + 0.050, -1.742), (-7, 0, 5))
    card("card2", (0.135, 0.0945), (-1.675, top + 0.049, -1.738), (-7, 0, -7))
    # the founder, in his bathing suit. Nobody can hang him straight
    gilt = [(0, 0), (0, 0.020), (0.005, 0.030), (0.016, 0.035), (0.027, 0.030), (0.033, 0.021), (0.046, 0.018), (0.052, 0.022), (0.058, 0.019), (0.062, 0.008)]
    with M.part("portrait", origin=(-1.505, 5.73, z + 0.010)):        # it turns about its nail
        framed("founder", (0.405, 0.513), (-1.515, 5.27, z + 0.004), (-2, 0, -5.2), gilt, "brass", None, cord=0.46)
        M.box((0.10, 0.022, 0.004), (-1.54, 4.958, z + 0.034), "brass", bevel=0.001, rot=(-2, 0, -5.2), skip="k")
    M.anchor("portrait", (-1.515, 5.27, z + 0.03))


def pictures():
    z = Z_BACK + 0.005
    gilt = [(0, 0), (0, 0.018), (0.008, 0.026), (0.020, 0.024), (0.030, 0.014), (0.038, 0.016), (0.042, 0.006)]
    with M.part("skerry", origin=(-0.59, 5.945, z + 0.006)):          # this one too
        framed("skerry", (0.50, 0.360), (-0.60, 5.585, z), (-2, 0, 2.2), gilt, "pine", WALNUT, cord=0.36)
    slim = [(0, 0), (0, 0.014), (0.004, 0.018), (0.014, 0.018), (0.018, 0.006)]
    framed("ananas", (0.185, 0.255), (0.055, 6.03, z), (-1, 0, -2.5), slim, "pine", EBONY, mount=0.035, cord=0.24)
    # the left wall, by the table: a chart of this very room, and moths
    with on_wall(left_u(1.62), 5.06, 0.005):
        framed("chart", (0.56, 0.412), (0, 0, 0), (-1.5, 0, -1.4), None, "pine", TEAK, mount=0.03, cord=0.36)
    with on_wall(left_u(1.40), 5.78, 0.005):
        framed("moths", (0.225, 0.30), (0, 0, 0), (-1, 0, 1.8), slim, "pine", EBONY, mount=0.012, cord=0.27)
    with on_wall(left_u(1.86), 5.72, 0.005):
        framed("summer", (0.21, 0.161), (0, 0, 0), (-1, 0, -2.6), gilt, "brass", None, cord=0.20)


# ---------------------------------------------------------------- the breeze


def curtains():
    """Linen, and a warm wind from the other side of the glass."""
    x, y, w, h = WINDOW
    ry, rz = y + h / 2 + 0.205, Z_BACK + 0.150
    M.tube([(x - 0.80, ry, rz), (x + 0.80, ry, rz)], 0.0115, "brass", seg=10)
    for s in (-1, 1):
        M.lathe([(0.0115, 0), (0.020, 0.008), (0.014, 0.018), (0.028, 0.034), (0.031, 0.050), (0.022, 0.066), (0, 0.074)], (x + s * 0.795, ry, rz),
            "brass", seg=14, rot=(0, 0, -90 * s))
        M.tube([(x + s * 0.765, ry, rz), (x + s * 0.765, ry - 0.005, Z_BACK + 0.03), (x + s * 0.765, ry - 0.035, Z_BACK + 0.012)], 0.007, "brass", seg=6)

    def curtain(name, wall, free, blow, lift, reach, ph):
        """From its end by the wall to its free edge, which flies furthest.
        blow: how far into the room, lift: how high the hem goes, reach: how
        far sideways, across the window."""
        width, side = free - wall, 1 if free > wall else -1

        def cloth(s, t):
            k = t**1.65
            lee = 0.35 + 0.65 * s**1.3
            soft = min(1, t * 1.5)
            a = 2 * math.pi * (6.4 * s + ph)
            # crisp pleats under the rings; further down they run together
            run = 0.62 * math.sin(a * 0.47 + 2.4 * t + 3 * ph) + 0.22 * math.sin(a * 1.6 - 3 * t)
            fold = (1 - 0.45 * soft) * math.sin(a + 0.8 * soft * math.sin(4 * s + ph)) + soft * run
            billow = 1 + 0.22 * math.sin(4.6 * t + 1.9 * s + ph)
            return (wall + width * s * (1 + 0.10 * k) + side * reach * k * lee + 0.022 * math.sin(6.5 * t + 3 * s + ph) * soft,
                    ry - 0.028 - 1.80 * t + lift * k * lee + 0.020 * fold * t * t,
                    rz + (0.019 + 0.021 * soft) * fold + blow * k * lee * billow)

        def dye(s, t):
            if 0.900 < t < 0.93 or 0.958 < t < 0.972:
                return CORAL if t > 0.95 else MUSTARD
            q = 0.84 + 0.16 * s          # the evening shines through the free half
            return tuple(c * k for c, k in zip(tint_of(IVORY), (q * (1 + 0.04 * s), q, q * (1 - 0.22 * s))))

        with M.part(name, origin=(wall, ry, rz)):
            ts = [0, 0.03, 0.09, 0.17, 0.26, 0.35, 0.44, 0.53, 0.62, 0.70, 0.78, 0.85, 0.899, 0.901, 0.929, 0.931, 0.957, 0.959, 0.971, 0.973, 1.0]
            n = len(ts) - 1
            row = lambda t: ts[int(round(t * n))]
            M.sheet(lambda s, t: cloth(s, row(t)), 44, n, "cloth", tint=lambda s, t: dye(s, row(t)), uv=lambda s, t: (s * 2.2, row(t) * 5.1), two_sided=True, thick=0.003)
            for i in range(7):
                g = wall + width * (i + 0.5) / 7
                M.tube([(g, ry + math.cos(q) * 0.019, rz + math.sin(q) * 0.019) for q in np.linspace(0, 2 * math.pi, 9)], 0.0028, "cloth", seg=4,
                    tint="#b98a3c", caps=False)

    curtain("curtain_l", x - 0.745, x - 0.33, 0.44, 0.20, 0.13, 0.10)
    curtain("curtain_r", x + 0.745, x + 0.30, 0.72, 0.46, 0.24, 0.45)


def leaf(at, rot, L, W, tint):
    """A small leaf, folded a little along its rib, growing along +y."""
    v, f = [(0, 0, 0)], []
    for k, g in ((0.25, 0.8), (0.5, 1.0), (0.78, 0.62)):
        v += [(-W / 2 * g, L * k, 0.10 * L * k), (0, L * k, -0.02 * L + 0.10 * L * k), (W / 2 * g, L * k, 0.10 * L * k)]
    v.append((0, L, 0.02 * L))
    f = [(0, 2, 1), (0, 3, 2)]
    for i in (1, 4):
        f += [(i, i + 1, i + 4, i + 3), (i + 1, i + 2, i + 5, i + 4)]
    f += [(7, 8, 10), (8, 9, 10)]
    with M.at(at, rot):
        M.mesh(v, f, "white_gloss", tint=tint, smooth=True)
        M.mesh([(x, y, z - 0.0008) for x, y, z in v], [q[::-1] for q in f], "white_gloss", tint=tint, smooth=True)


def beach():
    """A day at the sea, as large as an egg: sand and water, a parasol, and
    somebody the size of a grain of rice who is not going home yet."""
    W = "white_gloss"
    M.lathe([(0, 0.038), (0.022, 0.040), (0.036, 0.051), (0.0438, 0.0610), (0.030, 0.0620), (0, 0.0622)], (0, 0, 0), W, seg=20, tint=["#d9bd84"] * 3 + ["#2f9fa8"] * 2 + ["#45b7b4"])
    M.ball(0.0275, (-0.013, 0.0585, 0.004), W, seg=16, rings=6, squash=0.36, tint="#f2dca6")
    foam = [(-0.013 + math.cos(g) * 0.0262, 0.0624, 0.004 + math.sin(g) * 0.0262 + 0.0008 * math.sin(g * 9)) for g in np.linspace(-1.75, 1.75, 12)]
    M.tube(foam, 0.0011, W, seg=3, tint="#fffaf0")
    with M.at((-0.022, 0.066, -0.006), (8, 0, 13)):
        M.cyl(0.0008, 0.036, (0, 0.017, 0), W, seg=5, tint="#f7efdc")
        rim = [(math.sin(k * math.pi / 5) * 0.0175, 0.027, math.cos(k * math.pi / 5) * 0.0175) for k in range(10)]
        for k in range(10):
            M.mesh([(0, 0.036, 0), rim[k], rim[(k + 1) % 10]], [(0, 1, 2), (2, 1, 0)], W, tint="#f6efd9" if k % 2 else "#f0b02c")
    with M.at((-0.002, 0.0672, 0.010), (6, 38, -8)):
        M.box((0.0110, 0.0008, 0.0230), (0, 0, 0), W, tint="#3d84b5", bevel=0)
        M.tube([(0, 0.0026, 0.0045), (0, 0.0030, -0.0050)], [0.0026, 0.0031], W, seg=7, tint="#f5efe0")
        for s in (-1, 1):
            M.tube([(s * 0.0014, 0.0024, 0.0045), (s * 0.0017, 0.0020, 0.0118)], 0.0011, W, seg=5, tint="#eebc8c")
        M.ball(0.0031, (0, 0.0034, -0.0092), W, seg=9, rings=6, tint="#eebc8c")
    M.ball(0.0030, (0.0075, 0.0665, -0.006), W, seg=9, rings=6, tint="#e0563c")


def forget_me_not(at, rot, r):
    """Five round petals, a white star and a yellow eye, seen from both sides."""
    rim = [(0, 0.06, 0), (0.36, 0.34, 0.05), (0.40, 0.72, 0.12), (0.17, 0.98, 0.14), (-0.17, 0.98, 0.14), (-0.40, 0.72, 0.12), (-0.36, 0.34, 0.05)]
    with M.at(at, rot):
        for i in range(5):
            with M.at((0, 0, 0), (0, 0, i * 72)):
                v = [(a * r, b * r, c * r) for a, b, c in rim]
                blue = [srgb("#cfe2f4")] + [srgb("#8fc0ee")] + [srgb("#5f9fe0")] * 4 + [srgb("#8fc0ee")]
                M.mesh(v, [tuple(range(7))], "white_gloss", tint=blue, smooth=True)
                M.mesh([(a, b, c - 0.0015) for a, b, c in v], [tuple(range(7))[::-1]], "white_gloss", tint="#a9c8e8", smooth=True)
                M.box((0.16 * r, 0.20 * r, 0.05 * r), (0, 0.20 * r, 0.05 * r), "white_gloss", tint="#fffaf0", bevel=0, skip="k")
        M.ball(0.13 * r, (0, 0, 0.05 * r), "white_gloss", seg=8, rings=5, tint="#f3b824")


def vetch_leaf(at, rot, L, pairs, size, Q):
    """Leaflets two by two along a rib that grows along +y, and a tendril at
    the end that is looking for something to hold."""
    rib = lambda t: (0.05 * L * math.sin(t * 2.2), L * t, -0.16 * L * t * t)
    with M.at(at, rot):
        M.tube([rib(k / 5) for k in range(6)], [0.0062, 0.0058, 0.0054, 0.0050, 0.0046, 0.0042], "white_gloss", seg=5, tint="#7f9a4c", caps=False)
        for i in range(pairs):
            t = 0.16 + 0.80 * i / (pairs - 1)
            for s in (-1, 1):
                leaf(rib(t), (Q.uniform(-16, 10), s * 14, -s * Q.uniform(54, 66)), size * (1.04 - 0.34 * t) * Q.uniform(0.92, 1.08), size * 0.34, Q.choice(["#6f9c45", "#83b04f", "#5f8f40", "#96bb5c"]))
        end, turns = Vector(rib(1)), []
        for k in range(14):
            g, q = 0.6 * k, size * (0.52 - 0.024 * k)
            turns.append(end + Vector((q * (1 - math.cos(g)) * 0.55, size * 0.055 * k if k < 5 else size * 0.24 + q * math.sin(g) * 0.42, 0.004 * k)))
        M.tube([end] + turns[1:], [0.0042] * 7 + [0.0034] * 6 + [0.0022], "white_gloss", seg=3, tint="#8dab58", caps=False)


def windowsill():
    x, y, w, h = WINDOW
    sy, sz, Q = y - h / 2, Z_BACK + 0.10, random.Random(12)
    with M.at((x - 0.13, sy, sz + 0.01)):
        M.lathe([(0, 0), (0.058, 0), (0.060, 0.010), (0.052, 0.018), (0.046, 0.036), (0, 0.038)], (0, 0, 0), "pine", seg=20, tint=WALNUT)
        beach()
        M.ball(0.052, (0, 0.088, 0), "glass", seg=20, rings=12)
        M.anchor("glass_ball", (0, 0.088, 0))
    # forget-me-nots. Three flowers fill a pot, in a house of this size
    with M.at((x + 0.235, sy, sz + 0.005)):
        M.lathe([(0, 0.001), (0.056, 0.001), (0.060, 0.008), (0.050, 0.010), (0, 0.010)], (0, 0, 0), "plaster", seg=16, tint="#f0e2c4")
        M.lathe([(0, 0.010), (0.040, 0.010), (0.056, 0.088), (0.062, 0.090), (0.062, 0.108), (0.054, 0.108), (0.050, 0.096), (0, 0.096)], (0, 0, 0),
            "plaster", seg=16, tint=["#f0e2c4"] * 3 + ["#3f7f9c"] * 2 + ["#f0e2c4"] * 2 + ["#5b4636"])
        for i in range(8):
            g = i * 137.5 + 20
            leaf((0.016 * math.sin(math.radians(g)), 0.098, 0.016 * math.cos(math.radians(g))), (38 + 5 * (i % 3) + Q.uniform(-6, 6), g, Q.uniform(-10, 10)), Q.uniform(0.13, 0.19), 0.056,
                Q.choice(["#5d8f4a", "#6ea052", "#4f8143"]))
        for (a, b, c), look, r, n in (((-0.060, 0.335, 0.045), (-14, -16, 8), 0.064, 0), ((0.062, 0.300, 0.060), (-20, 22, -20), 0.060, 1), ((-0.010, 0.235, 0.105), (-34, -4, 40), 0.056, 2), ((0.020, 0.405, 0.000), (-8, 8, 30), 0.050, 3)):
            M.tube([(a * 0.12, 0.096, c * 0.12), (a * 0.35, 0.10 + (b - 0.1) * 0.5, c * 0.30), (a * 0.85, b - 0.045, c * 0.72), (a, b, c - 0.004)], [0.0058, 0.0050, 0.0042, 0.0040], "white_gloss", seg=5,
                smooth_path=2, tint="#6f9a52", caps=False)
            forget_me_not((a, b, c), look, r)
            for k in range(2):      # the next ones, still pink and rolled up
                g = 2.1 * k + n
                p = (a * 0.85 + math.sin(g) * 0.030, b - 0.020 + 0.018 * k, c * 0.72 - 0.018 + math.cos(g) * 0.016)
                M.tube([(a * 0.80, b - 0.055, c * 0.66), p], 0.0022, "white_gloss", seg=3, tint="#6f9a52", caps=False)
                M.ball(0.0125 - 0.0015 * k, p, "white_gloss", seg=6, rings=4, squash=1.3, tint="#e6a0c2" if k else "#a9a4e0")
    conch((x + 0.050, sy, sz + 0.03), 0.12, -16, "#f3dcc0")
    # a vetch has found the window open. It came for the company
    line = [Vector(p) for p in ((x + 0.43, sy + 0.17, Z_BACK - 0.042), (x + 0.455, sy + 0.075, Z_BACK + 0.03), (x + 0.475, sy + 0.022, Z_BACK + 0.12), (x + 0.490, sy + 0.010, Z_BACK + 0.19),
        (x + 0.500, sy - 0.07, Z_BACK + 0.235), (x + 0.480, sy - 0.24, Z_BACK + 0.225), (x + 0.445, sy - 0.40, Z_BACK + 0.255), (x + 0.395, sy - 0.49, Z_BACK + 0.330), (x + 0.345, sy - 0.475, Z_BACK + 0.405))]
    M.tube(line, [0.0125, 0.0125, 0.0120, 0.0115, 0.0110, 0.0100, 0.0088, 0.0070, 0.0050], "white_gloss", seg=6, smooth_path=2, tint="#86a24e")
    vetch_leaf(line[1], (4, 20, 26), 0.40, 5, 0.155, Q)
    vetch_leaf(line[4], (30, 30, -112), 0.34, 5, 0.140, Q)
    vetch_leaf(line[6], (34, -16, 106), 0.34, 5, 0.130, Q)
    vetch_leaf(line[6].lerp(line[7], 0.6), (34, 20, -107), 0.24, 4, 0.105, Q)
    vetch_leaf(line[8], (52, -60, 40), 0.20, 4, 0.085, Q)
    # its flowers hang on one side of the stalk, like washing
    stalk = [line[6] + Vector(q) for q in ((0, 0, 0), (-0.045, 0.085, 0.045), (-0.135, 0.115, 0.085), (-0.245, 0.070, 0.110), (-0.325, -0.030, 0.115))]
    M.tube(stalk, [0.0068, 0.0060, 0.0052, 0.0044, 0.0030], "white_gloss", seg=5, smooth_path=3, tint="#8aa65a")
    for i in range(15):
        t = i / 14
        k = 1.75 + 2.2 * t
        p = stalk[int(k)].lerp(stalk[min(int(k) + 1, 4)], k - int(k))
        L = 0.094 * (1 - 0.42 * t)
        side = Vector((math.sin(i * 2.1) * 0.40 - 0.20, -0.90 + 0.35 * t, 0.50 + 0.25 * math.cos(i * 2.1))).normalized()
        hue = ("#7a6ddc", "#665ac8", "#9184ea")[i % 3] if t < 0.75 else "#b0a5ea"
        M.tube([p, p + side * L * 0.30, p + side * L * 0.62 + Vector((0, 0.002, 0)), p + side * L + Vector((-0.006, 0.012, 0.004))], [0.0070, 0.0140, 0.0180, 0.0070], "white_gloss", seg=6, tint=hue)
        M.ball(0.0112, p + side * L * 0.82 + Vector((0, -0.006, 0.006)), "white_gloss", seg=5, rings=3, tint="#f1e9fb")


def gauge():
    """How deep is the sitting room today? In the corner stands a harbour's
    staff gauge. Calm water is at 4."""
    with on_wall(back_u(3.855), Y0 + 0.605):
        M.box((0.106, 1.21, 0.016), (0, 0, 0.0565), "white_gloss", tint=IVORY, bevel=0.003, skip="k")
        card("gauge", (1.2, 0.092), (0, 0, 0.0650), (0, 0, 90))
        for y in (-0.52, 0.30):
            M.box((0.150, 0.020, 0.052), (0, y, 0.026), "iron", tint="#8a8a8a", bevel=0.002, skip="k")
            for s in (-1, 1):
                M.ball(0.006, (s * 0.064, y, 0.053), "iron", seg=6, rings=4, tint="#b0a898")


# ---------------------------------------------------------------- the right wall


def ring_buoy(R0, r, bands=None, cell=None, seg=44, rope=True):
    """A life ring facing z, printed or painted, with its line."""
    n, v = 12, []
    for i in range(seg):
        g = 2 * math.pi * i / seg
        for k in range(n):
            q = 2 * math.pi * k / n
            d = R0 + r * math.cos(q)
            v.append((math.sin(g) * d, math.cos(g) * d, r * 0.82 * math.sin(q)))
    f = [(i * n + k, i * n + (k + 1) % n, ((i + 1) % seg) * n + (k + 1) % n, ((i + 1) % seg) * n + k)[::-1] for i in range(seg) for k in range(n)]
    if cell:
        u0, v0, u1, v1 = uv_of(cell)
        o = (R0 + r) * 1.01
        M.mesh(v, f, "surf_prints", uvs=[[(u0 + (u1 - u0) * (v[c][0] / o * 0.5 + 0.5), v0 + (v1 - v0) * (v[c][1] / o * 0.5 + 0.5)) for c in q] for q in f], smooth=True)
    else:
        by_face(v, f, "white_gloss", [bands[0] if (i * 8 // seg) % 2 else bands[1] for i in range(seg) for k in range(n)], smooth=True)
    if rope:
        P = []
        for i in range(4):
            for k in range(8):
                g = math.pi / 2 * (i + k / 8) + math.pi / 4
                P.append((math.sin(g) * (R0 + r + 0.012 + 0.030 * math.sin(math.pi * k / 8)),
                    math.cos(g) * (R0 + r + 0.012 + 0.030 * math.sin(math.pi * k / 8)), 0.004 * (k % 2)))
        M.tube(P + P[:1], 0.0075, "white_gloss", seg=5, tint="#d8c08a", caps=False)
        for i in range(4):
            g = math.pi / 2 * i + math.pi / 4
            with M.at((math.sin(g) * R0, math.cos(g) * R0, 0), (0, 0, -math.degrees(g))):
                M.tube([(0, math.cos(q) * (r + 0.004), math.sin(q) * (r * 0.82 + 0.004)) for q in np.linspace(0, 2 * math.pi, 13)], 0.0075,
                    "white_gloss", seg=4, tint="#d8c08a", caps=False)


def diving_helmet(at, s=1.0):
    """Copper and brass, three windows. It has seen worse."""
    with M.at(at, (0, -24, 0), s):
        M.lathe([(0.150, 0), (0.152, 0.010), (0.140, 0.030), (0.118, 0.050), (0.112, 0.062), (0.122, 0.066), (0.124, 0.080), (0.114, 0.086)],
            (0, 0, 0), "brass", seg=26, tint="#e9a878")
        M.lathe([(0.112, 0.082), (0.128, 0.115), (0.135, 0.160), (0.128, 0.205), (0.104, 0.245), (0.064, 0.270), (0, 0.280)], (0, 0, 0), "brass", seg=26, tint="#e09468")
        for g, y, r in ((0, 0.165, 0.056), (78, 0.165, 0.046), (-78, 0.165, 0.046)):
            with M.at((0, y, 0), (0, g, 0)):
                with M.at((0, 0, 0.118), (90, 0, 0)):
                    M.lathe([(r * 1.04, -0.02), (r * 1.04, 0.014), (r, 0.024), (r * 0.74, 0.022), (r * 0.70, 0.004)], (0, 0, 0), "brass", seg=20)
                    M.lathe([(r * 0.73, 0.0190), (0, 0.0215)], (0, 0, 0), "white_gloss", seg=20, tint="#20343a")
                for i in range(8):
                    q = math.pi / 4 * i + 0.39
                    M.ball(0.0055, (math.sin(q) * r * 0.87, math.cos(q) * r * 0.87, 0.142), "brass", seg=6, rings=4)
                for i in (-1, 0, 1):
                    M.tube([(i * r * 0.36, -r * 0.66, 0.1425), (i * r * 0.36, r * 0.66, 0.1425)], 0.0026, "brass", seg=4)
        for i in range(12):
            g = 2 * math.pi * i / 12
            M.ball(0.007, (math.sin(g) * 0.142, 0.022, math.cos(g) * 0.142), "brass", seg=6, rings=4)
        M.tube([(0.0, 0.215, -0.10), (0.0, 0.235, -0.15), (0.03, 0.22, -0.17)], 0.014, "brass", seg=8, smooth_path=3)
        M.tube([(-0.045, 0.272, 0), (-0.03, 0.300, 0), (0.03, 0.300, 0), (0.045, 0.272, 0)], 0.006, "brass", seg=6, smooth_path=3)


def coil(at, r, turns, thick, rot=(0, 0, 0)):
    """Rope hung up by a sailor: gathered at the peg, heavy at the foot, the
    last turns taken round the neck of it."""
    H, P = r * 2.5, []
    for i in range(turns * 26 + 1):
        g, k = 2 * math.pi * i / 26, i / 26
        u = (1 - math.cos(g)) / 2
        wide = r * (0.30 + 0.70 * u**0.75) * (1 + 0.07 * math.sin(k * 2.3))
        P.append((math.sin(g) * wide + 0.010 * math.sin(k * 1.7) * u, -H * u * (1 + 0.055 * math.sin(k * 3.1 + 1)),
            0.014 + 0.011 * (int(k) % 3) + 0.006 * math.sin(g * 2 + k)))
    with M.at(at, rot):
        rope(P, thick)
        y0 = -H * 0.30
        for i in range(4):
            q = r * 0.60 - i * 0.001
            rope([(math.sin(g) * q, y0 + i * thick * 1.95 + 0.006 * math.sin(g), 0.024 + math.cos(g) * 0.030) for g in np.linspace(0, 2 * math.pi, 15)], thick)
        rope([(r * 0.40, y0, 0.050), (r * 0.46, y0 - 0.04, 0.060), (r * 0.38, y0 - 0.12, 0.062), (r * 0.44, y0 - 0.19, 0.058)], thick)
        M.cyl(thick * 1.15, 0.018, (r * 0.44, y0 - 0.193, 0.058), "white_gloss", seg=7, tint=CORAL)


def bent(points, n):
    """A soft curve through the points, n steps from each to the next."""
    P, out = [Vector(p) for p in points], []
    for i in range(len(P) - 1):
        a, b, c, d = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
        for t in (k / n for k in range(n)):
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3))
    return out + [P[-1]]


def rope(P, r, seg=5, a="#d3b06c", b="#a98448"):
    """Laid rope: two tones that wind round it."""
    pts = [Vector(p) for p in P]
    M.tube(pts, r, "cloth", seg=seg, tint=[a if (i + j) % seg < (seg + 1) // 2 else b for i in range(len(pts)) for j in range(seg)])


def starfish(at, r, rot=(0, 0, 0), tint="#d9683f"):
    v, f = [(0, 0, r * 0.20)], []
    for i in range(10):
        g = math.pi * i / 5
        q = r if i % 2 == 0 else r * 0.40
        v += [(math.sin(g) * q * 0.55, math.cos(g) * q * 0.55, r * (0.17 if i % 2 == 0 else 0.10)), (math.sin(g) * q, math.cos(g) * q, 0.0)]
    for i in range(10):
        j = (i + 1) % 10
        f += [(0, 1 + j * 2, 1 + i * 2), (1 + i * 2, 1 + j * 2, 2 + j * 2, 2 + i * 2)]
    with M.at(at, rot):
        M.mesh(v, f, "white_gloss", tint=tint, smooth=True)
        for i in range(5):
            g = 2 * math.pi * i / 5
            for k in (0.28, 0.48, 0.68):
                M.ball(r * 0.045, (math.sin(g) * r * k, math.cos(g) * r * k, r * (0.185 - 0.10 * k)), "white_gloss", seg=5, rings=3, tint="#f3cfa0")


def trophy_fish():
    """Over the door: the one that did not get away. Painted, of course."""
    with on_wall(right_u((DOOR[0] + DOOR[1]) / 2), 5.55, 0.0):
        shield = [(math.sin(g) * 0.30, math.cos(g) * (0.155 if math.cos(g) > 0 else 0.20)) for g in np.linspace(0, 2 * math.pi, 25)[:-1]]
        with M.at((0, 0, 0.012)):
            slab(shield[::-1], 0.024, "pine", WALNUT, bevel=0.010, back=False, grain="x")
        L, n, m = 0.80, 22, 14
        prof = [(0, 0.012), (0.05, 0.036), (0.14, 0.066), (0.28, 0.094), (0.42, 0.100), (0.58, 0.082), (0.74, 0.050), (0.86, 0.030), (0.92, 0.026)]

        def fat(t):
            for (a, p), (b, q) in zip(prof, prof[1:]):
                if t <= b:
                    k = (t - a) / (b - a)
                    k = k * k * (3 - 2 * k)
                    return p + (q - p) * k
            return prof[-1][1]

        v, f, tt = [], [], []
        for i in range(n + 1):
            t = 0.92 * i / n
            for k in range(m):
                g = 2 * math.pi * k / m
                bend = 0.05 * math.sin(t * 3.4)
                v.append((L / 2 - t * L, math.sin(g) * fat(t) + 0.02 * math.sin(t * 5), 0.105 + bend + math.cos(g) * fat(t) * 0.52))
        for i in range(n):
            for k in range(m):
                f.append((i * m + k, i * m + (k + 1) % m, (i + 1) * m + (k + 1) % m, (i + 1) * m + k))
                g = (k + 0.5) / m
                back = 0.10 < g < 0.40
                tt.append("#1f5c62" if back and (i % 3) else "#e0a53a" if back else "#f0dcae" if g > 0.55 and g < 0.95 else "#2f8583" if i % 2 else "#3a9690")
        by_face(v, f, "white_gloss", tt, smooth=True)
        c = lambda t: 0.105 + 0.05 * math.sin(t * 3.4)
        with M.at((L / 2 - 0.95 * L, 0.02 * math.sin(4.7), c(0.95)), (0, -14, 0)):
            slab([(0.03, 0.022), (-0.03, 0.060), (-0.105, 0.130), (-0.075, 0.020), (-0.070, -0.010), (-0.11, -0.115), (-0.03, -0.050),
                (0.03, -0.022)], 0.008, "white_gloss", CORAL, bevel=0.002)
        with M.at((0.02, 0.085, c(0.45))):
            slab([(0.11, 0.0), (0.075, 0.075), (0.02, 0.095), (-0.05, 0.075), (-0.12, 0.030), (-0.14, -0.012)], 0.007, "white_gloss", CORAL, bevel=0.002)
        with M.at((0.03, -0.085, c(0.45))):
            slab([(0.03, 0.01), (-0.02, -0.055), (-0.07, -0.045), (-0.075, 0.015)][::-1], 0.007, "white_gloss", CORAL, bevel=0.002)
        with M.at((0.15, -0.015, c(0.3) + 0.048), (0, -32, -28)):
            slab([(0.0, 0.018), (-0.075, 0.035), (-0.095, 0.0), (-0.07, -0.028), (0.0, -0.014)], 0.006, "white_gloss", "#e0a53a", bevel=0.002)
        for z, r, t in ((0.030, 0.0165, IVORY), (0.0408, 0.0092, "#17120f")):
            M.ball(r, (L / 2 - 0.115 * L, 0.024, c(0.115) + z), "white_gloss", seg=12, rings=8, squash=1, tint=t)
        M.tube([(L / 2 - 0.004, -0.004, c(0) + 0.004), (L / 2 - 0.03, -0.010, c(0.04) + 0.017), (L / 2 - 0.066, -0.012, c(0.08) + 0.027)], 0.0026,
            "white_gloss", seg=4, tint="#17120f")
        M.box((0.12, 0.030, 0.004), (0, -0.160, 0.0255), "brass", bevel=0.001, skip="k")


def right_wall():
    # a peg rail with a shelf, made by whoever built the dado
    z0, z1, y = -1.50, 0.10, 4.98
    w = z1 - z0
    with on_wall(right_u((z0 + z1) / 2), y):
        M.box((w, 0.10, 0.020), (0, 0, 0.010), "white_gloss", tint=IVORY, bevel=0.006, skip="k")
        M.box((w + 0.05, 0.022, 0.200), (0, 0.062, 0.100), "white_gloss", tint=IVORY, bevel=0.006, seg=2, skip="k")
        cove = [(0, 0), (0.012, 0), (0.030, 0.018), (0.036, 0.034), (0, 0.034)]
        sweep([(0.020 + a, b) for a, b in cove], [(-w / 2, 0), (w / 2, 0)], "white_gloss", IVORY, 0.018)
        pegs = [-0.70, -0.23, 0.20, 0.44, 0.68]
        for x in pegs:
            M.lathe([(0.013, 0), (0.011, 0.012), (0.0075, 0.035), (0.008, 0.055), (0.0135, 0.066), (0.014, 0.076), (0.008, 0.084), (0, 0.086)],
                (x, -0.010, 0.018), "pine", seg=10, rot=(82, 0, 0), tint=OAK)
        # a straw hat, a life ring that says who it belongs to
        M.tube([(pegs[0] - 0.035, -0.064, 0.030), (pegs[0], 0.006, 0.055), (pegs[0] + 0.035, -0.064, 0.030)], 0.003, "white_gloss", seg=4, tint=CORAL)
        with M.at((pegs[0], -0.213, 0.048), (6, 0, 6)):
            brim = lambda s, t: (math.sin(s * 6.2832) * (0.085 + 0.095 * t) * 1.05, math.cos(s * 6.2832) * (0.085 + 0.095 * t),
                0.006 * math.sin(s * 6.2832 * 2) * t - 0.022 * t * t)
            M.sheet(lambda s, t: brim(1 - s, t), 26, 3, "cloth", tint="#e3c078", two_sided=True)
            M.lathe([(0.088, 0), (0.084, 0.050), (0.074, 0.076), (0.050, 0.086), (0, 0.082)], (0, 0, -0.002), "cloth", seg=22, rot=(90, 0, 0), tint="#e3c078")
            M.lathe([(0.0895, 0.001), (0.0865, 0.026)], (0, 0, -0.002), "white_gloss", seg=22, rot=(90, 0, 0), tint=CORAL)
        with M.part("lifering", origin=(pegs[1], -0.010, 0.060)):
            with M.at((pegs[1], -0.3055, 0.062), (1.5, 0, -4)):        # by its line, over the peg
                ring_buoy(0.215, 0.062, cell="ring")
        # the towel: hung by its middle, still dry at the top
        def towel(s, t):
            u = (s - 0.5) * 2
            pinch = 0.20 + 0.80 * min(1, t * 1.5) ** 0.8
            wave = 0.018 * math.sin(s * 19 + t * 2) * min(1, t * 2.4)
            return (pegs[2] + u * 0.155 * pinch + 0.02 * math.sin(t * 3),
                -0.005 - 0.70 * t - 0.10 * (1 - abs(u)) * (1 - t) * 0.4 - 0.05 * abs(u) ** 2 * (1 - t),
                0.046 + wave + 0.030 * (1 - abs(u)) * (1 - t * 0.6))
        u0, v0, u1, v1 = uv_of("blind")
        M.sheet(towel, 26, 18, "surf_prints", uv=lambda s, t: (u0 + (u1 - u0) * t, v0 + (v1 - v0) * s), two_sided=True, thick=0.004)
        coil((pegs[3], 0.004, 0.026), 0.118, 5, 0.0085)
        # a string bag with green glass floats
        with M.at((pegs[4], -0.20, 0.080)):
            for dx, dy, dz, r in ((-0.030, -0.03, 0, 0.051), (0.038, -0.055, 0.010, 0.045), (0.004, 0.036, 0.010, 0.042), (0.008, -0.112, 0.0, 0.042)):
                M.ball(r, (dx, dy, dz), "white_gloss", seg=14, rings=9, tint=R.choice(["#4f9d86", "#3f8a7c", "#6ab09a"]))
            for i in range(9):
                g = 2 * math.pi * i / 9
                M.tube([(0, 0.185, -0.02), (math.sin(g) * 0.040, 0.095, math.cos(g) * 0.040),
                    (math.sin(g + 0.3) * 0.090, 0.0, math.cos(g + 0.3) * 0.072), (math.sin(g + 0.5) * 0.078, -0.10, math.cos(g + 0.5) * 0.066),
                    (0, -0.172, 0)], 0.0024, "white_gloss", seg=3, smooth_path=2, tint="#e2cf9f", caps=False)
        # on the shelf
        sy = 0.073
        diving_helmet((-0.46, sy, 0.118), 0.74)
        with M.at((-0.06, sy, 0.085), (0, 16, 0)):  # a lighthouse with a red band
            M.lathe([(0, 0), (0.046, 0), (0.046, 0.012), (0.040, 0.014), (0.036, 0.070), (0.033, 0.072), (0.029, 0.130), (0.027, 0.132),
                (0.023, 0.190), (0.032, 0.194), (0.032, 0.202), (0, 0.202)], (0, 0, 0), "white_gloss", seg=16,
                tint=["#8f8577"] * 3 + [IVORY] * 2 + ["#c23c28"] * 2 + [IVORY] * 5)
            M.cyl(0.014, 0.034, (0, 0.218, 0), "white_gloss", seg=10, tint="#f7d98a")
            M.lathe([(0.021, 0.234), (0.010, 0.252), (0, 0.266)], (0, 0, 0), "white_gloss", seg=10, tint="#c23c28")
        conch((0.13, sy, 0.095), 0.15, -12)
        starfish((0.30, sy + 0.070, 0.030), 0.072, (-12, 0, 14), "#d9683f")
        for i, (c, z) in enumerate((("cover2", 4), ("cover1", -9))):
            with M.at((0.585, sy + 0.016 + i * 0.031, 0.085), (0, z, 0)):
                M.box((0.20 - i * 0.02, 0.028, 0.140 - i * 0.01), (0, 0, 0), "cloth", tint="#ece0c2", bevel=0, skip="b")
                M.box((0.206 - i * 0.02, 0.003, 0.146 - i * 0.01), (0, 0.0145, 0), "cloth", tint="#b9492f" if i == 0 else "#24507a", bevel=0)
                card(c, (0.140 - i * 0.01, 0.198 - i * 0.02), (0, 0.0165, 0), (-90, 90, 0))
        jar(0.745, sy, 0.080, 0.036, 0.115, "#d9c7a0", 3)
    trophy_fish()
    # by the cut: what the weather says, and what the house rules say
    with on_wall(right_u(1.79), 5.05, 0.0):
        M.lathe([(0, 0), (0.128, 0), (0.132, 0.010), (0.122, 0.024), (0.108, 0.030), (0.100, 0.022), (0.098, 0.018)], (0, 0, 0), "pine", seg=32,
            rot=(90, 0, 0), tint=TEAK)
        M.lathe([(0.105, 0.022), (0.101, 0.029), (0.095, 0.026), (0.094, 0.018)], (0, 0, 0), "brass", seg=32, rot=(90, 0, 0))
        disc_card("barometer", 0.096, (0, 0, 0.0195))
        with M.at((0, 0, 0.026), (0, 0, -99)):
            slab([(-0.004, -0.030), (0.004, -0.030), (0.0022, 0.050), (0.006, 0.052), (0, 0.070), (-0.006, 0.052), (-0.0022, 0.050)], 0.0016, "iron",
                "#50505a", back=False)
        M.ball(0.006, (0, 0, 0.027), "brass", seg=10, rings=6)
        M.box((0.030, 0.050, 0.012), (0, 0.145, 0.006), "pine", tint=TEAK, bevel=0.004, skip="k")
        M.tube([(0, 0.168, 0.012), (0, 0.186, 0.012)], 0.005, "brass", seg=6)
        M.anchor("barometer", (0, 0, 0.03))
    with on_wall(right_u(1.775), 5.55, 0.006):
        with M.at((0, 0, 0), (0, 0, 1.8)):
            M.box((0.46, 0.236, 0.006), (0, 0, 0), "white_gloss", tint="#e9e0c8", bevel=0.002, skip="kf")
            card("sign", (0.46, 0.236), (0, 0, 0.0034))
            for sx in (-1, 1):
                for sy in (-1, 1):
                    M.ball(0.006, (sx * 0.204, sy * 0.092, 0.004), "brass", seg=8, rings=5, squash=0.7)
    # a china switch by the door. It is not clear what it turns off
    with on_wall(right_u(0.165), 4.12, 0.0):
        M.lathe([(0, 0), (0.036, 0), (0.038, 0.006), (0.030, 0.020), (0.014, 0.028), (0, 0.029)], (0, 0, 0), "white_gloss", seg=18, rot=(90, 0, 0), tint=IVORY)
        M.box((0.008, 0.026, 0.012), (0, 0, 0.032), "brass", bevel=0.002, rot=(0, 0, 34))


# ---------------------------------------------------------------- who lives here


def cat():
    """Went up the bookcase when the sea came in, and is not coming down."""
    top = Y0 + 3.02
    fur, dark, chest_ = "#e08a3c", "#b8621f", "#f8ecd6"
    with M.at((X0 + 0.185, top, 0.60), (0, 62, 0)):
        def body(prof, tints, sq=0.86, seg=18):
            v, f, tt = [], [], []
            for r, y, z in prof:
                for i in range(seg):
                    g = 2 * math.pi * i / seg
                    v.append((math.sin(g) * r * sq, y, z + math.cos(g) * r))
            for j in range(len(prof) - 1):
                for i in range(seg):
                    k = (i + 1) % seg
                    f.append((j * seg + i, j * seg + k, (j + 1) * seg + k, (j + 1) * seg + i))
                    front = min(i, seg - 1 - i) < 2
                    tt.append(chest_ if front and tints[j] != "x" else tints[j] if tints[j] != "x" else fur)
            by_face(v, f, "white_gloss", tt, smooth=True)
        rings_ = [(0.0, 0.0, 0), (0.088, 0.0, -0.012), (0.106, 0.024, -0.016), (0.110, 0.055, -0.016), (0.102, 0.090, -0.008), (0.090, 0.120, 0.0),
            (0.080, 0.145, 0.006), (0.066, 0.175, 0.014), (0.054, 0.200, 0.020), (0.040, 0.222, 0.024), (0, 0.228, 0.026)]
        body(rings_, ["x", fur, dark, fur, fur, dark, fur, dark, fur, fur])
        for s in (-1, 1):
            M.ball(0.028, (s * 0.034, 0.018, 0.092), "white_gloss", seg=12, rings=8, squash=0.68, tint=chest_)
            M.ball(0.046, (s * 0.078, 0.038, 0.012), "white_gloss", seg=12, rings=8, squash=0.86, tint=fur)
        M.tube([(math.sin(g) * 0.054, 0.206, 0.020 + math.cos(g) * 0.060) for g in np.linspace(0, 2 * math.pi, 19)], 0.0055, "white_gloss", seg=5, tint=TEAL, caps=False)
        M.ball(0.010, (0, 0.194, 0.086), "brass", seg=10, rings=7)
        with M.part("cat_head", origin=(0, 0.225, 0.022)):
            with M.at((0, 0.262, 0.034), (20, 0, 0)):
                M.ball(0.066, (0, 0, 0), "white_gloss", seg=20, rings=14, squash=0.88, tint=fur)
                M.ball(0.027, (-0.015, -0.017, 0.050), "white_gloss", seg=10, rings=7, squash=0.8, tint=chest_)
                M.ball(0.027, (0.015, -0.017, 0.050), "white_gloss", seg=10, rings=7, squash=0.8, tint=chest_)
                M.ball(0.0068, (0, -0.004, 0.0745), "white_gloss", seg=8, rings=5, tint="#d8705c")
                for s in (-1, 1):
                    M.ball(0.0145, (s * 0.027, 0.012, 0.054), "white_gloss", seg=12, rings=8, tint="#d9cf6a")
                    M.ball(0.0086, (s * 0.0285, 0.012, 0.0622), "white_gloss", seg=8, rings=6, squash=1.5, tint="#16110e")
                    with M.at((s * 0.040, 0.044, 0.0), (-6, s * 14, -s * 20)):
                        M.lathe([(0.026, 0), (0.021, 0.018), (0.010, 0.040), (0, 0.052)], (0, 0, 0), "white_gloss", seg=8, tint=fur)
                        M.lathe([(0.016, 0.004), (0.006, 0.030), (0, 0.040)], (0, 0, 0.011), "white_gloss", seg=6, tint="#f0b096")
                    for q in (-1, 0, 1):
                        M.tube([(s * 0.026, -0.014 + q * 0.004, 0.066), (s * 0.075, -0.012 + q * 0.014, 0.062)], 0.0009, "white_gloss", seg=3, tint=chest_, caps=False)
                for x in (-0.018, 0, 0.018):
                    M.tube([(x, 0.036, 0.051), (x * 0.8, 0.056, 0.026)], 0.0034, "white_gloss", seg=4, tint=dark)
        M.anchor("cat", (0, 0.26, 0.06))
        P = [(0.04, 0.030, -0.080), (0.085, 0.022, -0.100), (0.150, 0.020, -0.060), (0.200, 0.020, 0.008), (0.2365, -0.012, 0.0764)]
        M.tube(P, [0.021, 0.021, 0.020, 0.019, 0.018], "white_gloss", seg=9, smooth_path=3, tint=fur)
        with M.part("cat_tail", origin=P[-1]):
            Q = [P[-1], (0.2445, -0.070, 0.0864), (0.2425, -0.135, 0.0864), (0.2365, -0.195, 0.0924), (0.2465, -0.245, 0.1064), (0.2645, -0.276, 0.1224)]
            M.ball(0.0182, Q[0], "white_gloss", seg=9, rings=6, tint=fur)
            M.tube(Q[:3], [0.018, 0.0178, 0.0174], "white_gloss", seg=9, smooth_path=3, tint=fur)
            M.tube(Q[2:], [0.0174, 0.0170, 0.0160, 0.0125], "white_gloss", seg=9, smooth_path=3, tint=dark)
            M.ball(0.0128, Q[-1], "white_gloss", seg=9, rings=6, tint=dark)


def springboard():
    """The sign on the other wall says no diving in the sitting room. This is
    the answer: a plank, a suitcase to hold it down, and somebody's grandchild."""
    W = "white_gloss"
    y, z, x0, x1, edge = Y0 + 3.019, -0.26, -2.83, -1.80, X0 + 0.355
    dip = lambda x: -0.070 * max(0, (x - edge) / (x1 - edge)) ** 2          # it gives under him
    with M.part("springboard", origin=(edge, y, z)):
        v, f, t, n = [], [], [], 10
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n
            v += [(x, y + dy + dip(x), z + dz) for dz, dy in ((-0.10, 0), (0.10, 0), (0.10, 0.022), (-0.10, 0.022))]
        for i in range(n):
            a, b = i * 4, i * 4 + 4
            for q, c in (((a, b, b + 1, a + 1), "#e6cf9d"), ((a + 1, b + 1, b + 2, a + 2), "#e6cf9d"),
                    ((a + 2, b + 2, b + 3, a + 3), CORAL if i >= n - 1 else TEAL if i >= n - 4 else "#a5cdbf"), ((a + 3, b + 3, b, a), "#e6cf9d")):
                f.append(q)
                t.append(c)
        f += [(0, 1, 2, 3), (n * 4 + 3, n * 4 + 2, n * 4 + 1, n * 4)]
        t += ["#e6cf9d"] * 2
        by_face(v, f, W, t)
    # his sign, on two bits of string
    for s in (-1, 1):
        M.tube([(-2.27 + s * 0.128, y + 0.004, z + 0.104), (-2.27 + s * 0.130, y - 0.064, z + 0.108)], 0.0016, W, seg=4, tint="#e9e2cf", caps=False)
    with M.at((-2.27, y - 0.092, z + 0.108), (0, 0, -2.5)):
        M.box((0.300, 0.0725, 0.010), (0, 0, 0), W, tint="#d9b87f", bevel=0.002, skip="f")
        card("hopptorn", (0.300, 0.0725), (0, 0, 0.0052))
    # the suitcase: it has been further than any of them
    with M.at((-2.725, y + 0.0225, z + 0.01), (0, 4, 0)):
        M.box((0.27, 0.150, 0.46), (0, 0.075, 0), W, tint="#8a5230", bevel=0.014, seg=2, skip="b")
        for dz in (-0.125, 0.125):
            M.box((0.276, 0.154, 0.026), (0, 0.0765, dz), W, tint="#5d3420", bevel=0.004, skip="b")
            M.box((0.006, 0.030, 0.034), (0.138, 0.095, dz), "brass", bevel=0.002)
        M.tube([(0.134, 0.092, -0.050), (0.158, 0.090, -0.042), (0.160, 0.090, 0.042), (0.134, 0.092, 0.050)], 0.0065, W, seg=6, smooth_path=2, tint="#5d3420")
        for cell, w, h, dy, dz, r in (("card2", 0.074, 0.052, 0.050, 0.185, 8), ("stamp", 0.040, 0.048, 0.112, -0.188, -10), ("card1", 0.066, 0.046, 0.047, -0.190, 5)):
            card(cell, (w, h), (0.1356, dy, dz), (0, 90, r))
    # the grandchild, with a duck for a life belt
    px = x1 - 0.095
    skin, suit = "#f3c9a0", "#2f7f80"
    with M.part("jumper", origin=(px, y + 0.022 + dip(px), z)):
        with M.at((px, y + 0.022 + dip(px), z), (0, 52, 0), 1.12):
            body = [(0.050, 0), (0.054, 0.006), (0.058, 0.05), (0.057, 0.11), (0.052, 0.16), (0.045, 0.195), (0.030, 0.214), (0.020, 0.220), (0.0195, 0.236)]
            pts, tt = banded(body, [(0.045, skin), (0.075, suit), (0.093, "#f8f0dc"), (0.111, suit), (0.129, "#f8f0dc"), (0.147, suit),
                (0.165, "#f8f0dc"), (0.190, suit), (0.236, skin)])
            M.lathe([(0, 0)] + pts, (0, 0, 0), W, seg=18, tint=[skin] + tt)
            for s in (-1, 1):                                                # both arms in the air
                M.tube([(s * 0.044, 0.186, 0.004), (s * 0.082, 0.226, 0.012), (s * 0.104, 0.290, 0.016)], [0.0125, 0.0115, 0.0100], W, seg=8, smooth_path=2, tint=skin)
                M.ball(0.0145, (s * 0.106, 0.300, 0.017), W, seg=10, rings=7, tint=skin)
            with M.at((0, 0.288, 0.002), (-8, 0, 0)):
                M.ball(0.058, (0, 0, 0), W, seg=22, rings=15, tint=skin)
                for s in (-1, 1):
                    M.ball(0.0066, (s * 0.0205, 0.004, 0.0525), W, seg=8, rings=6, tint="#1d1512")
                    with M.at((0, 0, 0), (13, s * 38, 0)):
                        M.lathe([(0.0115, 0), (0.0092, 0.0013), (0, 0.0018)], (0, 0, 0.0572), W, seg=12, rot=(90, 0, 0), tint="#e88f78")
                # bathing cap, goggles pushed up on it
                M.lathe([(0.0592, 0.010), (0.0612, 0.012), (0.0600, 0.020), (0.0560, 0.033), (0.0420, 0.049), (0.0220, 0.0590), (0, 0.0615)],
                    (0, 0, -0.001), W, seg=20, rot=(-16, 0, 0), tint=CORAL)
                M.tube([(math.sin(g) * 0.0602, 0.031 - math.cos(g) * 0.004, math.cos(g) * 0.0602 - 0.004) for g in np.linspace(0, 2 * math.pi, 19)],
                    0.0024, W, seg=4, tint="#1c3b45", caps=False)
                for s in (-1, 1):
                    with M.at((s * 0.0190, 0.030, 0.0520), (-24, s * 18, 0)):
                        M.lathe([(0.0145, 0), (0.0145, 0.0055), (0.0110, 0.0070), (0, 0.0058)], (0, 0, 0), W, seg=12, rot=(90, 0, 0), tint=["#1c3b45"] * 3 + ["#8fd0cf"])
            # the duck
            with M.at((0, 0.088, 0), (6, 0, 0)):
                R0, r, k = 0.074, 0.0245, 9
                P = [(math.sin(g) * R0, 0, math.cos(g) * R0) for g in np.linspace(0, 2 * math.pi, 23)]
                M.tube(P, r, W, seg=k, tint="#f0b62f", caps=False)
                M.tube([(0, 0.012, 0.086), (0, 0.040, 0.103), (0, 0.058, 0.108)], [0.0190, 0.0150, 0.0165], W, seg=10, smooth_path=2, tint="#f0b62f")
                M.ball(0.0235, (0, 0.068, 0.110), W, seg=14, rings=10, tint="#f0b62f")
                M.lathe([(0.0100, 0), (0.0088, 0.010), (0.0050, 0.017), (0, 0.018)], (0, 0.064, 0.130), W, seg=10, rot=(96, 0, 0), tint="#e2662a")
                for s in (-1, 1):
                    M.ball(0.0034, (s * 0.0135, 0.075, 0.1265), W, seg=6, rings=5, tint="#1d1512")
                M.lathe([(0.0150, 0), (0.0080, 0.022), (0, 0.030)], (0, 0.008, -0.092), W, seg=8, rot=(-50, 0, 0), tint="#f0b62f")
    M.anchor("jumper", (px, y + 0.25, z))


def table_things():
    """Breakfast, more or less."""
    x, y, z = -2.46, Y0 + 0.835, 1.56
    # a goldfish in its own small sea, looking at the big one
    with M.at((x + 0.055, y, z - 0.075)):
        M.lathe([(0, 0.004), (0.058, 0.004), (0.082, 0.026), (0, 0.030)], (0, 0, 0), "plaster", seg=16, tint="#e3c999")
        for i in range(5):
            M.rock(R.uniform(0.007, 0.013), (R.uniform(-0.04, 0.04), 0.032, R.uniform(-0.04, 0.04)), "white_gloss", div=0,
                tint=R.choice(["#7fb7a8", "#c9a08a", "#efe2c4"]))
        for g in (0.4, 2.2, 3.0):
            M.tube([(math.sin(g) * 0.030, 0.026, math.cos(g) * 0.030), (math.sin(g) * 0.036, 0.060, math.cos(g) * 0.03),
                (math.sin(g) * 0.028, 0.095, math.cos(g) * 0.036)], [0.003, 0.0035, 0.001], "white_gloss", seg=4, smooth_path=2, tint="#4f8a4a")
        M.lathe([(0, 0), (0.056, 0), (0.084, 0.024), (0.098, 0.062), (0.094, 0.100), (0.074, 0.132), (0.062, 0.142), (0.066, 0.150), (0.070, 0.152)],
            (0, 0, 0), "glass", seg=24)
        with M.part("goldfish", origin=(0, 0.075, 0)):
            fish((0, 0.075, -0.045), 0.058, ("#f07a2a", "#f9a24a", "#fbe3c0"), (0, 90, 0))     # nose along the ring it swims in, clockwise
        M.anchor("goldfish", (0, 0.075, 0))
    # coffee, and the cinnamon bun one needs with it
    with M.at((x - 0.085, y, z + 0.075), (0, -35, 0)):
        M.lathe([(0, 0.002), (0.040, 0.002), (0.072, 0.012), (0.074, 0.015), (0.040, 0.007), (0, 0.007)], (0, 0, 0), "white_gloss", seg=22,
            tint=[IVORY] * 3 + [TEAL] + [IVORY] * 2)
        M.lathe([(0, 0.008), (0.024, 0.008), (0.030, 0.016), (0.042, 0.050), (0.044, 0.064), (0.041, 0.064), (0.038, 0.050), (0.034, 0.046)],
            (0, 0, 0), "white_gloss", seg=20, tint=[IVORY] * 4 + [TEAL] * 2 + [IVORY] * 2)
        M.lathe([(0.039, 0.052), (0, 0.052)], (0, 0, 0), "white_gloss", seg=16, tint="#3a2114")
        M.tube([(0.041, 0.054, 0), (0.060, 0.052, 0), (0.062, 0.034, 0), (0.036, 0.026, 0)], 0.0042, "white_gloss", seg=6, smooth_path=3, tint=IVORY)
        M.tube([(-0.04, 0.012, 0.046), (0.0, 0.013, 0.056), (0.03, 0.016, 0.054)], [0.003, 0.0018, 0.0018], "tin", seg=5)
        M.ball(0.009, (-0.046, 0.013, 0.044), "tin", seg=8, rings=5, squash=0.4)
        M.anchor("coffee", (0, 0.06, 0))
    with M.at((x + 0.098, y, z + 0.120)):
        M.lathe([(0, 0.002), (0.045, 0.002), (0.066, 0.010), (0.068, 0.013), (0.044, 0.006), (0, 0.006)], (0, 0, 0), "white_gloss", seg=20,
            tint=[IVORY] * 3 + [CORAL] + [IVORY] * 2)
        P = [(math.sin(g) * (0.006 + g * 0.0036), 0.022 + 0.010 * (1 - g / 11), math.cos(g) * (0.006 + g * 0.0036)) for g in np.linspace(0, 10.6, 34)]
        M.tube(P, [0.0130] * 30 + [0.012, 0.010, 0.008, 0.005], "white_gloss", seg=6, tint="#b9702f")
        for i in range(16):
            g, q = R.uniform(0, 6.28), R.uniform(0.004, 0.038)
            M.box((0.0034, 0.0034, 0.0034), (math.sin(g) * q, 0.0375 + 0.004 * (1 - q / 0.04), math.cos(g) * q), "white_gloss", tint="#fffaf0",
                bevel=0, rot=(R.uniform(0, 90), R.uniform(0, 90), 0))
    # this morning's paper, folded over the edge
    with M.at((x - 0.045, y + 0.004, z - 0.120), (0, -52, 0)):
        u0, v0, u1, v1 = uv_of("news")
        def sheet_(s, t):
            q = t * 0.33 - 0.10
            drop = max(0, q - 0.115)
            a = min(1.35, drop * 15)
            return (s - 0.5) * 0.225, 0.003 + 0.003 * math.sin(s * 7) - drop * math.sin(a), min(q, 0.115) + drop * math.cos(a)
        M.sheet(lambda s, t: sheet_(s, 1 - t), 6, 18, "surf_prints", uv=lambda s, t: (u0 + (u1 - u0) * s, v0 + (v1 - v0) * t), two_sided=True, thick=0.004)


# ---------------------------------------------------------------- under water


def fish(at, L, paint, rot=(0, 0, 0)):
    """A little turned and painted fish, nose along +z."""
    back, side, belly = paint
    prof = [(0, 0.0), (0.06, 0.075), (0.16, 0.135), (0.32, 0.175), (0.50, 0.160), (0.68, 0.100), (0.80, 0.055)]
    n, v, f, tt = 10, [], [], []
    with M.at(at, rot, L):
        for t, r in prof:
            for k in range(n):
                g = 2 * math.pi * k / n
                v.append((math.cos(g) * r * 0.58, math.sin(g) * r, 0.5 - t))
        for i in range(len(prof) - 1):
            for k in range(n):
                f.append((i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k)[::-1])
                up = math.sin(2 * math.pi * (k + 0.5) / n)
                tt.append(belly if up < -0.5 else back if up > 0.6 or i in (2, 4) else side)
        f.append(tuple((len(prof) - 1) * n + k for k in range(n)))
        tt.append(side)
        by_face(v, f, "white_gloss", tt, smooth=True)
        with M.at((0, 0, -0.30), (0, 90, 0)):
            slab([(-0.03, 0.045), (0.17, 0.155), (0.13, 0.0), (0.17, -0.155), (-0.03, -0.045)][::-1], 0.030, "white_gloss", back)
        with M.at((0, 0.155, 0.10), (0, 90, 0)):
            slab([(-0.10, 0), (0.00, 0.095), (0.12, 0.075), (0.15, -0.01)][::-1], 0.026, "white_gloss", back)
        for s in (-1, 1):
            M.ball(0.034, (s * 0.062, 0.035, 0.360), "white_gloss", seg=8, rings=6, tint="#1a1411")
            with M.at((s * 0.095, -0.02, 0.14), (0, s * 40, 0)):
                slab([(-0.012, 0.03), (0.012, 0.03), (0.012, -0.05), (-0.012, -0.05)], 0.12, "white_gloss", belly)


def coral(at, h, tint, seed, forks=3):
    """Branching coral: forks that thin as they climb, pale at the tips."""
    rg = random.Random(seed)
    pale = tuple(0.35 * a + 0.65 * b for a, b in zip(tint_of(tint), tint_of("#fbe6cf")))

    def grow(p, d, l, r, n):
        q = p + d * l
        mid = (p + q) / 2 + Vector((rg.uniform(-1, 1), 0, rg.uniform(-1, 1))) * l * 0.12
        if n:
            M.tube([p, mid, q], [r, r * 0.86, r * 0.76], "plaster", seg=5 if n > 1 else 4, tint=tint, caps=False)
        else:  # a tip: it closes on itself
            M.tube([p, q, q + d * r * 0.7], [r, r * 0.80, r * 0.12], "plaster", seg=4, tint=[tint_of(tint)] * 4 + [pale] * 8, caps=False)
            return
        for k in range(2 if rg.random() < 0.72 else 3):
            e = (d + Vector((rg.uniform(-0.9, 0.9), rg.uniform(0.1, 0.5), rg.uniform(-0.9, 0.9)))).normalized()
            grow(q, e, l * rg.uniform(0.66, 0.86), r * 0.76, n - 1)

    with M.at(at):
        for k in range(3):
            grow(Vector((rg.uniform(-0.02, 0.02), 0, rg.uniform(-0.02, 0.02))),
                Vector((rg.uniform(-0.5, 0.5), 1, rg.uniform(-0.5, 0.5))).normalized(), h * 0.34, h * 0.058, forks)


def weed(at, h, n, seed, tints=("#4f7d3f", "#6a9447", "#3c6a45")):
    """Ribbons of eelgrass between the floor boards."""
    rg = random.Random(seed)
    for i in range(n):
        g, l, w = rg.uniform(0, 360), h * rg.uniform(0.55, 1.0), rg.uniform(0.010, 0.017)
        ph, sway = rg.uniform(0, 6), rg.uniform(0.02, 0.06)
        with M.at((at[0] + rg.uniform(-0.05, 0.05), at[1], at[2] + rg.uniform(-0.04, 0.04)), (0, g, 0)):
            M.sheet(lambda s, t: ((s - 0.5) * w * (1 - t**3), l * t, sway * math.sin(ph + t * 4.5) * t + 0.03 * t), 1, 6, "white_gloss",
                tint=rg.choice(tints), two_sided=True, thick=0.001)


def scallop(at, r, rot, tint):
    with M.at(at, rot):
        n = 12
        v, f, tt = [(0, -r * 0.55, 0)], [], []
        for q, z in ((0.45, 0.26), (0.8, 0.24), (1.0, 0.06)):
            for i in range(n + 1):
                g = math.radians(-74 + 148 * i / n)
                k = 1 + (0.035 if i % 2 else -0.02) * q
                v.append((math.sin(g) * r * q * k, -r * 0.55 + math.cos(g) * r * 1.28 * q * k, r * z * math.cos(g * 0.8) * (1 if i % 2 else 0.86)))
        for i in range(n):
            f.append((0, 2 + i, 1 + i))
            tt.append(tint)
            for k in (0, 1):
                a = 1 + k * (n + 1) + i
                f.append((a, a + 1, a + n + 2, a + n + 1))
                tt.append(tint if k else "#f6e3cf")
        by_face(v, f, "white_gloss", tt, smooth=True)


def diver(at, turn):
    """A toy diver of turned wood, down to look at the carpet."""
    suit, lead = "#e9d8b0", "#6f6f72"
    with M.at(at, (0, turn, 0)):
        for s in (-1, 1):
            M.lathe([(0.017, 0.012), (0.020, 0.05), (0.024, 0.105)], (s * 0.026, 0, 0), "white_gloss", seg=10, tint=suit)
            M.box((0.034, 0.022, 0.056), (s * 0.027, 0.011, 0.007), "white_gloss", tint=lead, bevel=0.006)
        M.lathe([(0.020, 0.095), (0.047, 0.105), (0.052, 0.135), (0.050, 0.17), (0.044, 0.196), (0.030, 0.206)], (0, 0, 0), "white_gloss", seg=16,
            tint=[suit, suit, "#7a4d33", suit, suit, suit])
        M.box((0.046, 0.030, 0.012), (0, 0.166, 0.048), "white_gloss", tint=lead, bevel=0.004)
        for s, e in ((-1, (-0.080, 0.120, 0.045)), (1, (0.096, 0.205, 0.050))):
            M.tube([(s * 0.040, 0.186, 0), ((s * 0.040 + e[0]) / 2 + s * 0.012, (0.186 + e[1]) / 2, 0.018), e], [0.015, 0.014, 0.012], "white_gloss", seg=7, tint=suit)
            M.ball(0.015, e, "white_gloss", seg=8, rings=6, tint="#e8bd8a")
        M.lathe([(0.052, 0.198), (0.050, 0.208), (0.036, 0.214), (0.036, 0.222), (0.044, 0.236), (0.047, 0.256), (0.042, 0.278), (0.026, 0.294),
            (0, 0.299)], (0, 0, 0), "brass", seg=18, tint="#e8a87a")
        with M.at((0, 0.256, 0.038), (90, 0, 0)):
            M.lathe([(0.027, 0.0), (0.026, 0.014), (0.020, 0.014), (0.019, 0.004)], (0, 0, 0), "brass", seg=16)
            M.lathe([(0.0195, 0.006), (0, 0.0075)], (0, 0, 0), "white_gloss", seg=14, tint="#2a4a50")
        for s in (-1, 1):
            with M.at((s * 0.040, 0.256, 0.0), (90, 0, -s * 90)):
                M.lathe([(0.016, 0), (0.016, 0.004), (0.012, 0.006), (0, 0.006)], (0, 0, 0), "brass", seg=10)
        return M._m() @ Vector((0, 0.285, -0.036))


def under_water():
    f = Y0
    coral((-1.60, f + 0.06, -1.92), 0.40, "#e0694c", 3, 2)   # it moved into the fireplace
    coral((-1.40, f + 0.06, -1.88), 0.28, "#e8a24a", 8, 2)
    fish((-1.44, f + 0.30, -1.72), 0.12, ("#e0a53a", "#f0c867", "#fbf0d8"), (0, 60, 0))
    coral((-2.76, f, 2.02), 0.30, "#d9614a", 5)
    coral((3.86, f, 1.98), 0.34, "#e59a48", 11)
    coral((3.70, f, 2.06), 0.20, "#d9614a", 12)
    for p, h, n, s_ in (((-2.80, f, 1.78), 0.36, 9, 1), ((3.90, f, 1.62), 0.38, 8, 2), ((1.62, f, 2.06), 0.26, 8, 3), ((-1.05, f, 2.07), 0.34, 9, 4),
            ((2.40, f, -1.98), 0.36, 9, 5), ((-0.92, f, -1.96), 0.40, 8, 6), ((3.92, f, -0.4), 0.34, 8, 7), ((0.2, f, 2.10), 0.22, 6, 8)):
        weed(p, h, n, s_)
    starfish((3.30, f + 0.002, 2.00), 0.085, (-90, 20, 0), "#d9563a")
    starfish((-0.62, f + 0.010, 1.93), 0.070, (-90, 50, 0), "#e0a53a")
    starfish((2.72, f + 0.30, -1.655), 0.070, (0, 0, 12), "#d9563a")
    starfish((X0 + 0.02, f + 0.30, 1.66), 0.065, (0, 90, 40), "#c94f63")
    for p, r, rot, t in (((2.10, f + 0.022, 2.02), 0.050, (-60, 20, 0), "#eda08a"), ((2.22, f + 0.016, 2.10), 0.034, (-78, 70, 0), "#f2d3a8"),
            ((0.92, f + 0.020, 2.10), 0.045, (-65, -30, 0), "#e7b48e"), ((-1.75, f + 0.018, 2.10), 0.040, (-66, 40, 0), "#eda08a"),
            ((3.52, f + 0.018, 1.86), 0.042, (-64, -20, 0), "#f2d3a8")):
        scallop(p, r, rot, t)
    conch((0.56, f, 2.05), 0.20, 14)
    # things that were not meant to be down here
    with M.at((-0.22, f + 0.055, 2.02), (74, 20, 0)):  # the alarm clock, still set for seven
        M.lathe([(0, -0.024), (0.050, -0.024), (0.056, -0.018), (0.056, 0.020), (0.050, 0.025), (0.047, 0.020)], (0, 0, 0), "white_gloss", seg=24,
            rot=(90, 0, 0), tint="#c23c28")
        disc_card("dial", 0.048, (0, 0, 0.0205), rot=(0, 0, 40))
        for s in (-1, 1):
            M.ball(0.022, (s * 0.032, 0.060, 0), "brass", seg=10, rings=6, squash=0.7, rot=(0, 0, -s * 32))
            M.cyl(0.004, 0.03, (s * 0.034, -0.060, 0), "brass", seg=6, rot=(0, 0, s * 25))
    for x, z in ((2.55, 2.06), (2.61, 2.10), (2.49, 2.12), (2.58, 2.00), (-2.20, 2.08)):
        M.cyl(0.013, 0.0024, (x, f + 0.003, z), "brass", seg=12, rot=(R.uniform(-6, 6), 0, R.uniform(-6, 6)), bevel=0.0006)
    with M.at((-2.30, f + 0.008, 2.02), (0, 40, 0)):  # somebody's reading glasses
        for s in (-1, 1):
            M.tube([(s * 0.030 + math.cos(g) * 0.022, 0.004, math.sin(g) * 0.019) for g in np.linspace(0, 2 * math.pi, 15)], 0.0022, "brass", seg=4, caps=False)
            M.tube([(s * 0.052, 0.004, 0), (s * 0.056, 0.004, -0.02), (s * 0.050, 0.003, -0.10)], 0.0018, "brass", seg=4)
        M.tube([(-0.009, 0.004, 0), (0, 0.007, 0), (0.009, 0.004, 0)], 0.002, "brass", seg=4)
    # the expedition: a line runs from the diver to the pump on the chest
    head = diver((2.86, f, 1.80), 24)
    # long lazy bends: seen this low, short ones turn into kinks
    hose = [tuple(head), (head.x - 0.03, head.y + 0.05, head.z - 0.06), (2.72, f + 0.16, 1.60), (2.58, f + 0.02, 1.25), (2.47, f + 0.014, 0.85),
        (2.49, f + 0.014, 0.42), (2.60, f + 0.014, -0.02), (2.67, f + 0.014, -0.45), (2.64, f + 0.014, -0.88), (2.58, f + 0.05, -1.24),
        (2.66, f + 0.22, -1.50), (2.86, f + 0.47, -1.64), (3.00, f + 0.60, -1.74), (3.07, f + 0.62, -1.80)]
    line = bent(hose, 5)
    for i in range(0, len(line) - 1, 9):                   # in lengths, which pack better in the light map
        M.tube(line[i : i + 10], 0.0075, "white_gloss", seg=6, tint="#a5432f", caps=False)
    pals = (("fish_a", (1.36, 3.14, 1.80), 0.135, ("#c94a30", "#f3e6c8", "#fbf4e2"), 90),
        ("fish_b", (2.36, 3.20, 1.66), 0.115, ("#1f6f73", "#e9b540", "#fbf0d8"), -70),
        ("fish_c", (-0.72, 3.22, 1.84), 0.125, ("#e0a53a", "#f0c867", "#fbf0d8"), 80),
        ("fish_d", (-0.95, 3.13, 1.70), 0.090, ("#e0a53a", "#f0c867", "#fbf0d8"), 95))
    for name, p, L, paint, turn in pals:
        with M.part(name, origin=p):
            fish(p, L, paint, (0, turn, 0))


def chest_things():
    """The pump for the diver's air, a towel, a snorkel."""
    y = Y0 + 0.075 + 0.36 + 0.022 + 0.105
    with M.at((3.18, y, -1.90), (0, -4, 0)):
        M.box((0.17, 0.018, 0.12), (-0.10, 0.006, 0.02), "pine", tint=TEAK, bevel=0.004)
        for x in (-0.145, -0.065):
            M.lathe([(0.024, 0), (0.024, 0.085), (0.027, 0.088), (0.027, 0.096), (0.006, 0.098), (0.005, 0.15 if x < -0.1 else 0.118)], (x, 0.015, 0.02), "brass", seg=14)
        M.tube([(-0.145, 0.165, 0.02), (-0.065, 0.133, 0.02), (0.04, 0.092, 0.02)], 0.006, "pine", seg=6, tint=WALNUT)
        M.cyl(0.006, 0.12, (-0.105, 0.075, -0.02), "brass", seg=6)
        for i, (t, w) in enumerate(((CORAL, 0.25), (IVORY, 0.245), (TEAL, 0.24), ("#e3b14e", 0.232))):
            M.box((w, 0.026, 0.19), (0.235 + R.uniform(-0.006, 0.006), 0.010 + i * 0.027, 0.0), "cloth", tint=t, bevel=0.011, seg=2,
                rot=(0, R.uniform(-4, 4), 0), skip="b" if i else "")


# ---------------------------------------------------------------- afloat


@contextlib.contextmanager
def floating(name, x, z, turn=0.0, pitch=0.0, roll=0.0):
    """A thing on the water: its own part, its origin on the waterline."""
    at = (x, WATER, z)
    M.anchor("float:" + name, at)
    with M.part(name, origin=at):
        with M.at(at, (pitch, turn, roll)):
            yield


def stool():
    with floating("stool", 3.32, 0.50, 28, 8, 0):
        with M.at((0, 0.035, 0), (0, 0, 80)):  # on its side, half its seat under
            M.lathe([(0, -0.018), (0.150, -0.018), (0.163, -0.010), (0.166, 0.004), (0.160, 0.014), (0.148, 0.018)], (0, 0.16, 0), "white_gloss", seg=26, tint=[TEAL] * 6)
            with M.at((0, 0.1785, 0), (-90, 0, 0)):
                slab([(math.cos(g) * 0.149, math.sin(g) * 0.149) for g in np.linspace(0, 2 * math.pi, 27)[:-1]], 0.003, "pine", OAK, back=False)
            for g in (30, 150, 270):
                q = math.radians(g)
                a, b = (math.sin(q) * 0.095, 0.145, math.cos(q) * 0.095), (math.sin(q) * 0.165, -0.24, math.cos(q) * 0.165)
                M.tube([a, tuple((a[k] * 0.45 + b[k] * 0.55) for k in range(3)), b], [0.0135, 0.0175, 0.0120], "white_gloss", seg=10, tint=TEAL, smooth_path=2)
            for g0, g1 in ((30, 150), (150, 270), (270, 30)):
                p = [(math.sin(math.radians(g)) * 0.137, -0.085, math.cos(math.radians(g)) * 0.137) for g in (g0, g1)]
                M.tube(p, 0.008, "white_gloss", seg=7, tint=TEAL)


def swim_ring():
    with floating("ring", 2.80, 0.02, 20, 0, 0):
        with M.at((0, 0.016, 0), (-84, 0, 0)):
            ring_buoy(0.205, 0.072, bands=("#cf3a26", "#f8f0dc"))


def toy_boat():
    with floating("boat", 2.62, 1.42, 62, 0, -5):
        L, n, m = 0.40, 14, 5
        v, f, tt = [], [], []
        beam = lambda t: 0.066 * math.sin(math.pi * min(1, 0.10 + t * 0.90)) ** 0.62 * (1 if t < 0.55 else 1 - 0.55 * ((t - 0.55) / 0.45) ** 1.7)
        for i in range(n + 1):
            t = i / n
            b, keel, rim = max(beam(t), 0.0015), -0.046 * math.sin(math.pi * (0.16 + 0.74 * t)) ** 0.5, 0.034 + 0.026 * (2 * t - 0.9) ** 2
            for s in range(-m, m + 1):
                q = s / m
                v.append((b * math.copysign(abs(q) ** 0.62, q), keel + (rim - keel) * abs(q) ** 2.2, (t - 0.5) * L))
        w = 2 * m + 1
        for i in range(n):
            for k in range(w - 1):
                f.append((i * w + k, i * w + k + 1, (i + 1) * w + k + 1, (i + 1) * w + k))
                r = abs(k + 0.5 - m) / m
                tt.append("#a63a28" if r < 0.55 else IVORY if r < 0.88 else TEAL)
        f.append(tuple(range(w - 1, -1, -1)))
        tt.append(IVORY)
        by_face(v, f, "white_gloss", tt, smooth=True)
        dv = [p for i in range(n + 1) for p in ((-max(beam(i / n), 0.001) * 0.96, 0.026 + 0.022 * (2 * i / n - 0.9) ** 2, (i / n - 0.5) * L),
            (max(beam(i / n), 0.001) * 0.96, 0.026 + 0.022 * (2 * i / n - 0.9) ** 2, (i / n - 0.5) * L))]
        M.mesh(dv, [(i * 2, i * 2 + 1, i * 2 + 3, i * 2 + 2)[::-1] for i in range(n)], "pine", grain="z", tint="#f3d8ae")
        M.box((0.052, 0.024, 0.085), (0, 0.040, -0.025), "white_gloss", tint=IVORY, bevel=0.005)
        M.box((0.058, 0.006, 0.092), (0, 0.054, -0.025), "pine", tint=TEAK, bevel=0.002)
        M.cyl(0.0048, 0.46, (0, 0.255, 0.035), "pine", r2=0.0030, seg=8, tint=OAK)
        M.tube([(0, 0.088, 0.036), (0.045, 0.092, -0.150)], 0.0034, "pine", seg=6, tint=OAK)

        def main(s, t):
            foot, head = Vector((0, 0.098, 0.030)), Vector((0, 0.462, 0.034))
            clew = Vector((0.045, 0.102, -0.146))
            a = foot.lerp(head, t)
            b = clew.lerp(head, t)
            p = a.lerp(b, s)
            p.x += 0.030 * math.sin(math.pi * s) * (1 - t) * (0.4 + t)
            return p

        def jib(s, t):
            tack, head = Vector((0, 0.050, 0.192)), Vector((0, 0.400, 0.038))
            clew = Vector((0.040, 0.075, 0.048))
            p = tack.lerp(head, t).lerp(clew.lerp(head, t), s)
            p.x += 0.024 * math.sin(math.pi * s) * (1 - t)
            return p

        # a red band is sewn into it: three pieces of cloth, so that its edges are sharp
        for low, high, n, c in ((0, 0.42, 4, "#fbf3de"), (0.42, 0.56, 2, CORAL), (0.56, 1, 4, "#fbf3de")):
            M.sheet(lambda s, t: main(s, low + (high - low) * t), 7, n, "white_gloss", tint=c, two_sided=True)
        M.sheet(jib, 6, 8, "white_gloss", tint="#fbf3de", two_sided=True)
        with M.at((0, 0.482, 0.034), (0, 90, 0)):
            slab([(0, 0.004), (0, -0.024), (0.060, -0.008)], 0.0018, "white_gloss", "#e0a53a")
        # the crew: one peg, very sure of himself
        with M.at((0.004, 0.030, -0.120), (0, 0, 4)):
            M.lathe([(0.013, 0), (0.0105, 0.036), (0.006, 0.041)], (0, 0, 0), "white_gloss", seg=10, tint=[NAVY, "#f8f0dc", "#f8f0dc"])
            M.ball(0.0125, (0, 0.051, 0), "white_gloss", seg=12, rings=8, tint="#e8bd8a")
            M.lathe([(0.0128, 0.0545), (0.0132, 0.060), (0.009, 0.066), (0, 0.066)], (0, 0, 0), "white_gloss", seg=10, tint="#f8f0dc")
            for s in (-1, 1):
                M.ball(0.0017, (s * 0.0046, 0.0515, 0.0118), "white_gloss", seg=5, rings=4, tint="#1a1411")
                M.tube([(s * 0.010, 0.033, 0), (s * 0.018, 0.022, 0.008)], 0.003, "white_gloss", seg=5, tint="#e8bd8a")


def open_book():
    """The one missing from the lowest shelf. Page 12, of course."""
    with floating("book", -1.70, 1.66, -24, 2, 4):
        u0, v0, u1, v1 = uv_of("book")
        W, H = 0.315, 0.214

        def page(s, t):
            q = abs(2 * s - 1)
            swell = 0.024 * math.sin(math.pi * min(1, q * 0.93 + 0.02)) ** 0.8 + 0.010 * q * q * (1 + 0.5 * math.sin(3 * t))
            return ((s - 0.5) * W * (1 - 0.02 * q), 0.013 + swell, (0.5 - t) * H)

        M.sheet(page, 20, 3, "surf_prints", uv=lambda s, t: (u0 + (u1 - u0) * s, v0 + (v1 - v0) * t))
        edge = lambda s, t: Vector(page(s, t))
        n = 20
        for t, sg in ((0, 1), (1, -1)):  # the paper's thickness, front and back
            v = [p for i in range(n + 1) for p in (edge(i / n, t), Vector((edge(i / n, t).x, 0.004, edge(i / n, t).z)))]
            q = [(i * 2 + 1, i * 2 + 3, i * 2 + 2, i * 2) for i in range(n)]
            M.mesh(v, q if sg > 0 else [c[::-1] for c in q], "white_gloss", tint="#efe2c4")
        for s, sg in ((0, -1), (1, 1)):
            a, b = edge(s, 0), edge(s, 1)
            v = [a, b, Vector((b.x, 0.004, b.z)), Vector((a.x, 0.004, a.z))]
            M.mesh(v, [(0, 1, 2, 3)] if sg < 0 else [(3, 2, 1, 0)], "white_gloss", tint="#efe2c4")
        # one page is thinking of turning
        def loose(s, t):
            k = s * 1.45
            return (0.002 + math.sin(k) * 0.118 * (0.35 + 0.65 * s) , 0.030 + (1 - math.cos(k)) * 0.085 + 0.020 * s, (0.5 - t) * (H - 0.004) + 0.012 * s * s)
        M.sheet(loose, 8, 3, "surf_prints", uv=lambda s, t: (u0 + (u1 - u0) * (0.5 + 0.5 * s), v0 + (v1 - v0) * t), two_sided=True, thick=0.001)
        for sx in (-1, 1):
            M.box((W / 2 + 0.006, 0.0045, H + 0.014), (sx * (W / 4 + 0.003), 0.0015, 0), "white_gloss", tint="#a8432e", bevel=0.001)


def bottle():
    with floating("bottle", 3.66, 1.10, 118, 0, 0):
        with M.at((0, 0.010, 0), (62, 0, 0)):  # neck up, looking where it goes
            M.lathe([(0, -0.135), (0.036, -0.135), (0.041, -0.128), (0.041, 0.020), (0.036, 0.046), (0.020, 0.074), (0.0145, 0.092), (0.0145, 0.140),
                (0.018, 0.142), (0.018, 0.152), (0.013, 0.153)], (0, 0, 0), "glass", seg=20)
            M.lathe([(0, 0.128), (0.0115, 0.128), (0.0125, 0.168), (0, 0.169)], (0, 0, 0), "white_gloss", seg=10, tint="#c79a63")
            u0, v0, u1, v1 = uv_of("letter")
            with M.at((0.004, -0.020, -0.004), (4, 30, 8)):
                M.sheet(lambda s, t: (math.sin(s * 9.4) * (0.0135 + s * 0.006), (t - 0.5) * 0.165, math.cos(s * 9.4) * (0.0135 + s * 0.006)), 26, 1,
                    "surf_prints", uv=lambda s, t: (u0 + (u1 - u0) * s, v0 + (v1 - v0) * t), two_sided=True, thick=0.001)
                M.tube([(math.sin(g) * 0.0205, 0.002, math.cos(g) * 0.0205) for g in np.linspace(0, 2 * math.pi, 15)], 0.003, "white_gloss", seg=4,
                    tint="#c23c28", caps=False)


def clog(leather, n=12):
    """A wooden clog, its toe along +z, standing on y = 0. n: how round."""
    W, wood = "white_gloss", "#ecd0a0"
    out = [(0.000, 0.142), (0.030, 0.136), (0.049, 0.112), (0.053, 0.074), (0.044, 0.020), (0.037, -0.040), (0.040, -0.096), (0.028, -0.130),
        (0.000, -0.140), (-0.028, -0.130), (-0.038, -0.096), (-0.034, -0.040), (-0.040, 0.020), (-0.047, 0.074), (-0.043, 0.112), (-0.027, 0.136)]
    flat = lambda pts, k=1.0: [(x * k, -z * k) for x, z in pts][::-1]
    with M.at((0, 0, 0), (-90, 0, 0)):
        with M.at((0, 0, 0.031)):
            slab(flat(out), 0.022, W, wood, bevel=0.004)
        with M.at((0, 0, 0.011)):        # a heel, and a block under the ball of the foot
            slab(flat([p for p in out if p[1] < -0.03], 0.94), 0.022, W, "#d9b883")
            slab(flat([(0.040, 0.020), (-0.036, 0.020)] + [p for p in out[-3:]] + out[:4], 0.94), 0.022, W, "#d9b883")

    def upper(s, t):
        z = 0.134 - 0.138 * t
        w = 0.052 * math.sin(math.pi * min(0.5, 0.10 + t * 0.58)) ** 0.62
        h = 0.014 + 0.052 * math.sin(math.pi * min(0.5, 0.05 + t * 0.45)) ** 0.8
        g = math.pi * (1 - s)
        return (math.cos(g) * w, 0.040 + math.sin(g) ** 0.8 * h, z - 0.030 * (1 - math.sin(g)) * t)

    M.sheet(upper, n, n // 2, W, tint=leather, two_sided=True, thick=0.005)
    M.tube([upper(i / n, 1) for i in range(n + 1)], 0.0042, W, seg=4, tint="#7a4d2a")
    for s in (0, 1):                      # brass tacks all round the edge of it
        for i in range(5):
            p = upper(s, 0.12 + i * 0.20)
            M.ball(0.0046, (p[0] * 1.06, 0.046, p[2]), "brass", seg=5, rings=3)


def slipper():
    """The left clog. It floats, as a clog will, and it has been boarded: a
    ladybird, life size, looks out over the bow."""
    with floating("slipper", -2.03, 1.90, -52, 3, -7):
        with M.at((0, -0.020, 0)):
            clog("#e2a33c")
            r, ink, spots = 0.049, srgb("#17100f"), [Vector(p).normalized() for p in ((0, 0.9, 0.5), (0.5, 0.7, 0.28), (-0.5, 0.7, 0.28), (0.36, 0.9, -0.3), (-0.36, 0.9, -0.3), (0.72, 0.42, -0.3), (-0.72, 0.42, -0.3))]
            with M.at((0, 0.056, -0.060), (-10, 7, 0)):
                V, T, n = [], [], 20
                for i in range(9):
                    for j in range(n):
                        b, a = math.pi / 2 * i / 8, 2 * math.pi * j / n
                        d = Vector((math.cos(b) * math.sin(a), math.sin(b), math.cos(b) * math.cos(a)))
                        V.append((d.x * 0.86 * r, d.y * 0.80 * r, d.z * 1.08 * r))
                        T.append(ink if any((d - s).length < 0.23 for s in spots) or abs(d.x) < 0.03 and d.y < 0.98 else srgb("#e8481f"))
                M.mesh(V, [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(8) for j in range(n)], "white_gloss", tint=T, smooth=True)
                M.ball(0.52 * r, (0, 0.10 * r, 0.96 * r), "white_gloss", seg=14, rings=9, squash=0.8, tint="#17100f")
                for s in (-1, 1):
                    M.ball(0.16 * r, (s * 0.33 * r, 0.28 * r, 1.24 * r), "white_gloss", seg=7, rings=5, tint="#fff6e6")
                    M.tube([(s * 0.14 * r, 0.28 * r, 1.36 * r), (s * 0.30 * r, 0.50 * r, 1.66 * r), (s * 0.44 * r, 0.48 * r, 1.84 * r)], 0.026 * r, "white_gloss", seg=4, tint="#17100f")
                    M.tube([(s * 0.5 * r, 0.0, 0.7 * r), (s * 0.62 * r, 0.22 * r, 1.10 * r), (s * 0.56 * r, 0.02 * r, 1.40 * r)], 0.055 * r, "white_gloss", seg=5, tint="#17100f")


def teacup():
    """Not on anybody's list: a mouse has put to sea."""
    with floating("teacup", 3.40, 1.88, -38, 3, 5):
        with M.at((0, -0.034, 0)):
            M.lathe([(0, 0), (0.030, 0), (0.032, 0.006), (0.046, 0.018), (0.066, 0.046), (0.074, 0.078), (0.078, 0.086), (0.074, 0.086),
                (0.068, 0.076), (0.058, 0.044), (0.036, 0.020), (0, 0.016)], (0, 0, 0), "white_gloss", seg=26,
                tint=[IVORY] * 4 + ["#3568a0"] * 1 + [IVORY] * 1 + ["#3568a0"] * 1 + [IVORY] * 5)
            M.tube([(-0.072, 0.074, 0), (-0.100, 0.076, 0), (-0.106, 0.050, 0), (-0.086, 0.030, 0), (-0.060, 0.034, 0)], 0.0058, "white_gloss", seg=7,
                smooth_path=3, tint=IVORY)
            grey, pink = "#a08c7d", "#eeb4a4"
            with M.at((0.006, 0.022, 0), (0, 90, 0)):
                M.lathe([(0, 0), (0.026, 0.002), (0.030, 0.020), (0.026, 0.044), (0.017, 0.062), (0, 0.066)], (0, 0, 0), "white_gloss", seg=14,
                    tint=["#c0452f"] * 2 + ["#f8f0dc"] + ["#c0452f"] + ["#f8f0dc"] * 2)
                with M.at((0, 0.080, 0.004), (8, 0, 0)):
                    M.lathe([(0, -0.022), (0.014, -0.018), (0.0215, -0.004), (0.019, 0.010), (0.009, 0.026), (0.0035, 0.032), (0, 0.033)], (0, 0, 0),
                        "white_gloss", seg=14, rot=(90, 0, 0), tint=grey)
                    M.ball(0.0042, (0, 0, 0.033), "white_gloss", seg=7, rings=5, tint="#2a1c18")
                    for s in (-1, 1):
                        M.ball(0.0032, (s * 0.0095, 0.0075, 0.015), "white_gloss", seg=6, rings=5, tint="#1a1411")
                        with M.at((s * 0.0155, 0.018, -0.006), (0, s * 18, 0)):
                            M.ball(0.0135, (0, 0, 0), "white_gloss", seg=12, rings=8, squash=1, tint=grey)
                            M.ball(0.0100, (0, 0, 0.006), "white_gloss", seg=10, rings=6, tint=pink)
                    M.lathe([(0.0175, 0), (0.018, 0.007), (0.010, 0.014), (0, 0.015)], (0, 0.0145, -0.002), "white_gloss", seg=12, tint="#24456b")
                for s in (-1, 1):
                    M.tube([(s * 0.020, 0.048, 0.004), (s * 0.034, 0.044, 0.016), (s * 0.030 + 0.012, 0.046, 0.034)], 0.0042, "white_gloss", seg=5, tint=grey)
            # a teaspoon makes a very good oar
            M.tube([(0.030, 0.118, -0.012), (0.044, 0.070, -0.052), (0.066, 0.006, -0.118)], [0.0036, 0.0026, 0.0024], "tin", seg=6)
            M.ball(0.017, (0.072, -0.012, -0.136), "tin", seg=10, rings=6, squash=0.36, rot=(24, 0, 60))


# ---------------------------------------------------------------- light


LAMP = (2.45, 5.55, -0.75)            # behind the falling lip


def light():
    M.light("lamp", LAMP, watts=190, color="#ffc690", radius=0.3)
    M.anchor("lamp", LAMP)
    M.light("lamp", (WINDOW[0], WINDOW[1], Z_BACK + 0.06), watts=14, color="#ffb365", kind="AREA", size=(0.95, 1.4), look=(WINDOW[0] - 0.2, WINDOW[1] - 0.5, 0))
    # the sun comes in where the window is open, touches what stands on the sill
    # and lies down on the floor. It is a beam: it starts where nothing is in its
    # way, as wide as the opening looks from the sun, and hardly spreads
    sun, at = Vector(SUN), Vector((WINDOW[0], WINDOW[1] - 0.42, Z_BACK))
    M.light("lamp", at + Vector((0.49, 0.30, -0.030)), watts=46, color="#ffae45", kind="SPOT", look=at + Vector((-0.50, -0.34, 0.16)), angle=100, radius=0.02)
    M.light("lamp", at + sun * 1.05, watts=26, color="#ffae45", kind="AREA", size=(0.68, 0.70), look=at + sun * 3)
    M.lights[-1]["spread"] = 2.6
    # the lantern hangs behind everybody, so a little warm light comes from where
    # we stand: enough that the man in the chair has skin and not a grey face
    M.light("lamp", (-0.75, 4.35, 2.15), watts=11, color="#ffc48a", radius=0.12, kind="SPOT", look=(-1.95, 3.85, 0.9), angle=62)
    M.light("lamp", (1.9, 4.6, 2.18), watts=9, color="#ffcf9c", kind="AREA", size=(3.2, 0.9), look=(1.6, 4.0, -1))
    # the sea lights the room from below: two lights inside the wave, a sheet on
    # the calm water to the right (its plane cuts a hard line across whatever
    # it meets, so it lies exactly on the waterline, where a line belongs), and
    # two small ones at the feet of the man in the chair, whom it must not cut
    M.light("aux", (1.0, 4.35, 0.2), watts=32, color=SEA, radius=0.35)
    M.light("aux", (-0.55, 4.15, 0.3), watts=16, color=SEA, radius=0.30)
    M.light("aux", (3.05, WATER + 0.01, 0.1), watts=26, color=SEA, kind="AREA", size=(1.5, 3.4), look=(3.05, Y1, 0.1))
    M.light("aux", (-1.05, WATER - 0.06, 1.62), watts=10, color=SEA, radius=0.22)
    M.light("aux", (-2.28, WATER - 0.04, 1.80), watts=6, color=SEA, radius=0.16)
    M.anchor("window", (WINDOW[0], WINDOW[1], Z_BACK))
    M.anchor("focus", ((X0 + X1) / 2, (Y0 + Y1) / 2, 0))


def lantern():
    """A big round paper lantern on a long cord: the small sun of the room."""
    r, (lx, ly, lz) = 0.33, LAMP
    # the rose stays on the ceiling when the lantern swings
    M.lathe([(0, -0.052), (0.010, -0.052), (0.014, -0.040), (0.040, -0.030), (0.060, -0.016), (0.074, -0.012), (0.076, 0)], (lx, CEIL, lz),
        "white_gloss", seg=24, tint=IVORY)
    with M.part("lamp", origin=(lx, CEIL, lz)):
        with M.at((lx, ly, lz)):
            ribs, seg = 12, 36
            ang = lambda i: math.radians(12 + 156 * i / ribs)          # from the lower mouth to the upper
            at_ = lambda i, q: (math.sin(ang(i)) * r * q, -math.cos(ang(i)) * r * q * 0.95)
            mouth = at_(0, 0.988)
            for i in range(ribs):
                # paper, a little slack between the hoops: white where the bulb
                # is near, amber toward the mouths. The hoops hide the steps
                far = abs(i - (ribs - 1) / 2)
                M.lathe([at_(i, 0.988), at_(i + 0.5, 1.0), at_(i + 1, 0.988)], (0, 0, 0), "bulb" if far < 2 else "surf_glow" if far < 4 else "surf_shade", seg=seg)
            M.lathe([(mouth[0] - 0.002, mouth[1] + 0.10), (0, mouth[1] + 0.11)], (0, 0, 0), "bulb", seg=20)      # what shines in the mouth
            for i in range(ribs + 1):                                   # split bamboo hoops, only their outside
                g = ang(i)
                R0, y, t = math.sin(g) * r * 0.990, -math.cos(g) * r * 0.990 * 0.95, 0.0026 if 0 < i < ribs else 0.0055
                v, f = [], []
                for a in range(seg):
                    s, c = math.sin(2 * math.pi * a / seg), math.cos(2 * math.pi * a / seg)
                    for dr, dy in ((0, -t), (t * 1.1, 0), (0, t)):
                        v.append((s * (R0 + dr * math.sin(g)), y + dy * math.sin(g) - dr * math.cos(g), c * (R0 + dr * math.sin(g))))
                for a in range(seg):
                    b = (a + 1) % seg
                    for k in (0, 1):
                        f.append((a * 3 + k, b * 3 + k, b * 3 + k + 1, a * 3 + k + 1))
                M.mesh(v, f, "white_gloss", tint="#c98f55" if 0 < i < ribs else "#5a3a28", smooth=True)
            top = -mouth[1] + 0.002
            for a in (0, 90):                                          # the wire that keeps it open, and the cord
                with M.at((0, top, 0), (0, a, 0)):
                    M.tube([(-mouth[0], 0, 0), (-0.02, 0.024, 0), (0.02, 0.024, 0), (mouth[0], 0, 0)], 0.0022, "white_gloss", seg=4, tint="#5a3a28")
            M.lathe([(0, 0.010), (0.016, 0.010), (0.018, 0.030), (0.010, 0.050), (0.004, 0.060)], (0, top, 0), "white_gloss", seg=10, tint="#3a2a22")
            M.tube([(0, top + 0.055, 0), (0.003, (CEIL - ly) * 0.55, 0.002), (0, CEIL - ly - 0.045, 0)], 0.0042, "white_gloss", seg=6, tint="#4a3428")
    # somebody has found the sun. It flies round the lantern's middle
    with M.part("moth", origin=LAMP):
        with M.at((lx + 0.18, ly - 0.17, lz + 0.42), (-12, 106, 10)):
            M.lathe([(0, -0.016), (0.0040, -0.010), (0.0044, 0.004), (0.0030, 0.012), (0, 0.014)], (0, 0, 0), "white_gloss", seg=6, rot=(90, 0, 0), tint="#6b4a34")
            for s in (-1, 1):
                for pts, c in (([(0.003, 0.010), (0.034, 0.024), (0.040, 0.010), (0.024, -0.006), (0.003, -0.004)], "#e9d2a6"),
                        ([(0.003, 0.000), (0.024, -0.004), (0.026, -0.020), (0.010, -0.022)], "#cfa66c")):
                    v = [(s * a, 0.42 * a, b) for a, b in pts]
                    q = tuple(range(len(v)))
                    M.mesh(v, [q], "white_gloss", tint=c)
                    M.mesh([(a, b - 0.0006, c_) for a, b, c_ in v], [q[::-1]], "white_gloss", tint=c)


def ship_lamp():
    """A paraffin lamp off some boat, hung over the back of the wave. It lights
    the dark corner: the diver on his plank, the cat, the old man's float."""
    x, y, z = -1.12, 5.93, 0.90
    hook = CEIL
    M.lathe([(0, -0.024), (0.010, -0.024), (0.020, -0.012), (0.026, 0)], (x, hook, z), "brass", seg=12)
    with M.part("ship_lamp", origin=(x, hook, z)):
        with M.at((x, y, z)):
            # tank, burner, a chimney of glass in a cage, a hat with vents
            M.lathe([(0, 0), (0.050, 0), (0.060, 0.006), (0.063, 0.020), (0.058, 0.036), (0.034, 0.046), (0.026, 0.056), (0.030, 0.060),
                (0.030, 0.066), (0, 0.068)], (0, 0, 0), "brass", seg=22)
            M.lathe([(0.026, 0.066), (0.040, 0.086), (0.043, 0.106), (0.034, 0.138), (0.028, 0.166)], (0, 0, 0), "glass", seg=20)
            M.lathe([(0.004, 0.068), (0.0105, 0.080), (0.0115, 0.092), (0.0060, 0.112), (0, 0.128)], (0, 0, 0), "bulb", seg=10)
            M.lathe([(0.026, 0.162), (0.070, 0.166), (0.072, 0.172), (0.040, 0.188), (0.036, 0.190), (0.036, 0.204), (0.044, 0.207), (0.030, 0.222),
                (0, 0.228)], (0, 0, 0), "brass", seg=22)
            for i in range(4):
                g = math.radians(45 + 90 * i)
                s, c = math.sin(g), math.cos(g)
                M.tube([(s * 0.056, 0.030, c * 0.056), (s * 0.063, 0.060, c * 0.063), (s * 0.064, 0.140, c * 0.064), (s * 0.058, 0.169, c * 0.058)],
                    0.0028, "brass", seg=5)
            M.tube([(math.sin(g) * 0.0655, 0.100, math.cos(g) * 0.0655) for g in np.linspace(0, 2 * math.pi, 21)], 0.0022, "brass", seg=4, caps=False)
            M.tube([(-0.040, 0.186, 0), (-0.046, 0.236, 0), (-0.024, 0.276, 0), (0, 0.286, 0), (0.024, 0.276, 0), (0.046, 0.236, 0),
                (0.040, 0.186, 0)], 0.0030, "brass", seg=5, smooth_path=2)
            # chain, link by link, each a quarter turn on from the last
            n = int((hook - 0.020 - (y + 0.284)) / 0.026)
            step = (hook - 0.020 - (y + 0.284)) / n
            for i in range(n):
                with M.at((0, 0.284 + (i + 0.5) * step, 0), (0, 90 * (i % 2), 0)):
                    M.tube([(math.sin(g) * 0.0075, math.cos(g) * (step * 0.62), 0) for g in np.linspace(0, 2 * math.pi, 9)], 0.0020, "brass", seg=4, caps=False)
            M.light("lamp", (0, 0.112, 0), watts=17, color="#ffb163", radius=0.022)
            M.anchor("ship_lamp", (0, 0.10, 0))


def gulls():
    """Wooden gulls on a wire, right above the crest. They turn with whatever
    wind the wave makes."""
    x, z, hub = -0.10, 0.62, 6.36

    def gull(at, turn, bank):
        with M.at(at, (0, turn, bank)):
            M.lathe([(0, -0.106), (0.0045, -0.092), (0.0105, -0.082), (0.0105, -0.081), (0.017, -0.068), (0.017, -0.050), (0.026, -0.020),
                (0.026, 0.020), (0.018, 0.058), (0.0178, 0.060), (0.008, 0.090), (0, 0.092)],
                    (0, 0, 0), "white_gloss", seg=10, rot=(-90, 0, 0), tint=["#e58a2c"] * 3 + ["#fbf6e8"] * 6 + ["#8f9aa3"] * 3)
            for s in (-1, 1):
                M.ball(0.0032, (s * 0.0128, 0.007, 0.071), "white_gloss", seg=5, rings=4, tint="#1a1411")
                with M.at((s * 0.018, 0.010, 0.0), (0, 0, s * 24)):
                    wing(s, 0.092, (0.040, -0.034), (0.036, -0.022), "#dfe5e6", "#eef0ec")
                    with M.at((s * 0.092, 0, 0), (0, 0, -s * 34)):
                        wing(s, 0.100, (0.036, -0.022), (0.004, -0.020), "#dfe5e6", "#eef0ec", tip="#33343a")
            with M.at((0, 0.002, -0.088)):
                M.mesh([(-0.010, 0.004, 0.016), (0.010, 0.004, 0.016), (0.022, 0.004, -0.030), (-0.022, 0.004, -0.030), (-0.010, -0.002, 0.016),
                    (0.010, -0.002, 0.016), (0.022, 0.001, -0.030), (-0.022, 0.001, -0.030)],
                       [(0, 1, 2, 3), (7, 6, 5, 4), (3, 2, 6, 7), (1, 5, 6, 2), (0, 3, 7, 4)], "white_gloss", tint="#fbf6e8")

    def wing(s, L, root, end, top, under, tip=None):
        """A flat bit of wood from x 0 to L; root and end: front and back edge."""
        cuts = [0, 1] if not tip else [0, 0.62, 1]
        v = []
        for k in cuts:
            a, b = root[0] + (end[0] - root[0]) * k, root[1] + (end[1] - root[1]) * k
            v += [(s * L * k, 0.004, a), (s * L * k, 0.004, b), (s * L * k, -0.003, a), (s * L * k, -0.003, b)]
        f, t = [], []
        for i in range(len(cuts) - 1):
            a, b = i * 4, i * 4 + 4
            c = tip if tip and i == 1 else None
            for q, col in (((a, b, b + 1, a + 1), top), ((a + 2, a + 3, b + 3, b + 2), under), ((a + 2, b + 2, b, a), top), ((a + 1, b + 1, b + 3, a + 3), top)):
                f.append(q if s > 0 else q[::-1])
                t.append(c or col)
        e = len(v) - 4
        f.append((e, e + 2, e + 3, e + 1) if s > 0 else (e, e + 1, e + 3, e + 2))
        t.append(tip or top)
        by_face(v, f, "white_gloss", t)

    M.lathe([(0, -0.022), (0.012, -0.022), (0.022, -0.010), (0.026, 0)], (x, CEIL, z), "white_gloss", seg=12, tint=IVORY)
    with M.part("gulls", origin=(x, CEIL, z)):
        with M.at((x, hub, z)):
            M.tube([(0, 0.02, 0), (0, CEIL - hub - 0.018, 0)], 0.0016, "white_gloss", seg=4, tint="#4a3428", caps=False)
            M.ball(0.017, (0, 0.006, 0), "white_gloss", seg=10, rings=7, tint=CORAL)
            for a, rad, drops in ((18, 0.43, (0.135, 0.255)), (104, 0.36, (0.200, 0.085))):
                g = math.radians(a)
                dx, dz = math.cos(g), math.sin(g)
                M.tube([(dx * rad * q, -0.052 * q * q + 0.003, dz * rad * q) for q in (-1, -0.66, -0.33, 0, 0.33, 0.66, 1)], 0.0024, "white_gloss", seg=5, tint="#6b4a34")
                for s, d in zip((-1, 1), drops):
                    px, pz = dx * rad * s, dz * rad * s
                    M.tube([(px, -0.050, pz), (px, -0.050 - d, pz)], 0.0010, "white_gloss", seg=3, tint="#8a6a4c", caps=False)
                    M.ball(0.0055, (px, -0.052, pz), "white_gloss", seg=6, rings=4, tint=TEAL)
                    # beak first round the ring, clockwise, leaning into the turn
                    gull((px, -0.064 - d, pz), math.degrees(math.atan2(-pz, px)) + 8 * s, 11)


def ways():
    """How each part moves, for whoever moves it: written on the anchor that has
    the part's name. axis: what it turns about, the right-hand way round, and
    degrees: how far to either side, or turns: how many degrees a second. on:
    it rides on another part. swims: which way its nose points."""
    how = dict(
        # hinged at the outer ends of the rod; this way round is into the room
        curtain_l=dict(axis=(0, -1, 0), degrees=20), curtain_r=dict(axis=(0, 1, 0), degrees=18),
        armchair=dict(floats=0.8, rolls=0.3), founder_head=dict(on="armchair", axis=(0, 1, 0), degrees=30),
        cat_head=dict(axis=(0, 1, 0), degrees=35), cat_tail=dict(axis=(1, 0, 0), degrees=12),
        springboard=dict(axis=(0, 0, 1), degrees=1.5), jumper=dict(on="springboard"),
        clock_hour=dict(axis=(0, 0, -1)), clock_minute=dict(axis=(0, 0, -1)),
        portrait=dict(axis=(0, 0, 1), degrees=2.5), skerry=dict(axis=(0, 0, 1), degrees=2), lifering=dict(axis=(1, 0, 0), degrees=3),
        floor_lamp=dict(axis=(0, 0, 1), degrees=0.5), ship_lamp=dict(length=0.6), gulls=dict(axis=(0, -1, 0), turns=10, length=0.3),
        moth=dict(on="lamp", axis=(0, 1, 0), turns=80), goldfish=dict(axis=(0, -1, 0), turns=30),
        fish_a=dict(swims=(1, 0, 0)), fish_b=dict(swims=(-0.94, 0, 0.34)), fish_c=dict(swims=(0.98, 0, 0.17)), fish_d=dict(swims=(1, 0, -0.09)),
    )
    for name, way in how.items():
        if name not in M.anchors:      # the middle of it, for a finger; what it turns about is the part's own origin
            v = np.array(M.parts[name].verts)
            M.anchor(name, (v.min(axis=0) + v.max(axis=0)) / 2 + np.array(M.parts[name].origin))
        M.anchors[name].update(way)


for build in (lining, ceiling, floor, chimney, window, door, bookcase, longboards, armchair, floor_lamp, coffee_table, rug, chest,
              mantel, pictures, curtains, windowsill, gauge, right_wall, cat, springboard, table_things, under_water, chest_things,
              stool, swim_ring, toy_boat, open_book, bottle, slipper, teacup, lantern, ship_lamp, gulls, light, ways):
    build()


def beams():
    """The lights, as kit.py puts them up, and a beam is a beam."""
    lights()
    for L in M.lights:
        if "spread" in L:
            L["ob"].data.spread = math.radians(L["spread"])


lights, M._lights = M._lights, beams
# who is looked at closely gets more light-map than the walls
better_light(M, finer={"founder_head": 2.2, "cat_head": 2, "jumper": 2, "armchair": 1.4} |
             dict.fromkeys(("stool", "ring", "boat", "book", "bottle", "slipper", "teacup"), 1.4))
M.finish()
