"""
The land: the garden the house stands in, cut off in front like a cake, and what
lives in it, lies in it and has been left on it.

    python scripts/house/modules/land.py --keep
    python scripts/house/modules/land.py --preview /tmp/look.png --cam 0,3,16 --look 0,1,0 --with shell,leaves,yard,meadow
    python scripts/house/modules/land.py --draft --with shell,leaves,yard,meadow,letters
    (--with: who stands round it, from build/. --only ground,worms: just those pieces)

The house's own ground (x -2.76 .. 2.76) and the cellar window are left open.
Everything is written in house coordinates: y = 0 is the ground by the door.

Two sizes meet here. What grows, creeps and lies in the earth is as large as it
is: an earthworm is longer than the mole's armchair is high. What people have
made is a toy, and so are the people. Where things stand is in garden.py.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
from kit import *
from land_ground import *
from mathutils.bvhtree import BVHTree
from mathutils.noise import noise as mnoise
import garden as G
import pegs
import plants as P

M = Land("land", seed=11)
R = M.rng
M.material("land_turf", c="land_turf", n="land_turf_n", color="#ffffff", tile=(2.4, 2.4))
M.material("land_felt", c="land_felt", n="land_felt_n", color="#ffffff", tile=(1.3, 1.3))
M.material("land_yard", c="land_yard", n="land_yard_n", color="#ffffff", tile=(2.6, 2.6))
M.material("land_soil", c="land_soil", n="land_soil_n", color="#ffffff", tile=(2.0, 2.0))
M.material("land_rock", c="land_rock", n="land_rock_n", color="#ffffff", tile=(3.1, 3.1))
M.material("land_birch", c="land_birch", n="plaster", color="#ffffff", tile=(0.62, 0.9), rough=0.9)
M.material("land_water", color="#3d5a44", rough=0.12)  # still and dark: what it shows is the sky

near = lambda x, z, x0, x1, z0, z1: np.hypot(np.maximum(np.maximum(x0 - x, x - x1), 0), np.maximum(np.maximum(z0 - z, z - z1), 0))
mixed = lambda a, b, t: np.asarray(a) * (1 - np.asarray(t)[..., None]) + np.asarray(b) * np.asarray(t)[..., None]


# ================================================================ the garden's floor
#
# garden.py says how high the ground is, and everybody's things stand on that.
# What is said here is what it is made of: turf where there is grass, sand where
# people walk, dug earth where something is grown, mud under the spout.

HOLE = G.HOLE  # the house: left, right, back
FRONT = 2.05  # from here the turf rolls over the cut
LEFT, RIGHT = G.LEFT, G.RIGHT  # as far as the meadow grows
ANTS = (10.62, 2.02)  # the door of their nest
Y = lambda x, z: float(G.height(x, z))


def dug_over(x, z):
    """The vegetable patch, 0..1. It runs out to the cut, where the great carrot
    and its neighbours hang."""
    return np.maximum(G.in_plot(x, z, ["patch"]), smooth(1.86, 1.58, np.abs(x + 8.50)) * smooth(0.6, 1.3, z))


def wet(x, z):
    """Round the washtub, and where it runs over toward the path."""
    return np.maximum(G.in_plot(x, z, ["tub"], grow=0.10), smooth(1.18, 0.75, np.hypot((x - 4.26) / 0.66, (z - 1.55) / 0.40)))


def turf_edge(x, z):
    """Above nought the grass is gone. Feet do not draw a line: it wanders, and
    the grass comes back in tongues and tufts."""
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    u = x + 0.20 * noise(x * 1.1, z * 1.1, 3) + 0.12 * noise(x * 3.1, z * 3.1, 4) + 0.055 * noise(x * 8.3, z * 8.3, 5)
    v = z + 0.20 * noise(x * 1.1, z * 1.1, 13) + 0.12 * noise(x * 3.1, z * 3.1, 14) + 0.055 * noise(x * 8.3, z * 8.3, 15)
    ants = np.exp(-(((u - ANTS[0]) / 0.34) ** 2) - ((v - ANTS[1]) / 0.26) ** 2)
    w = np.maximum.reduce([G.trodden(u, v), dug_over(u, v), wet(u, v), ants])
    return w - 0.5 + 0.20 * noise(x * 2.3, z * 2.3, 16) * smooth(0.1, 0.4, w) * smooth(1.0, 0.85, w)


def dark_edge(x, z):
    """Above nought the bare ground is dug earth or mud, below it sand."""
    return np.maximum(dug_over(x, z), wet(x, z)) - 0.5 + 0.22 * noise(x * 2.1, z * 2.1, 6) + 0.14 * noise(x * 6.3, z * 6.3, 7)


XS = np.linspace(LEFT - 0.4, RIGHT + 0.4, round((RIGHT - LEFT + 0.8) * 100) + 1)  # every centimetre


def even(a, n):
    """Averaged over n centimetres, along the cut."""
    k = np.hanning(n + 2)[1:-1]
    return np.convolve(np.pad(a, n // 2, mode="edge"), k / k.sum(), "valid")


BARE = smooth(0.25, 0.75, even(smooth(-0.10, 0.10, turf_edge(XS, 2.10)), 41))
bare = lambda x: np.interp(x, XS, BARE)  # at the cut: 1 where no grass hangs over it
THICK = (0.275 + 0.050 * noise(XS * 0.8, 0, 31) + 0.030 * noise(XS * 2.7, 0, 32)) * (1 - 0.50 * even(BARE, 81))  # of the sod, or of what has been trodden hard
LIE = G.height(XS, 2.2)
lie = lambda x: np.interp(x, XS, LIE)  # how high the garden is where it is cut
ground = lambda x: np.interp(x, XS, LIE - THICK)  # the top of the earth in the cut, under the sod
RIM = ((2.05, 0.0), (2.115, 0.02), (2.170, 0.085), (2.205, 0.20), (2.212, 0.36), (2.192, 0.54), (2.166, 0.72), (2.146, 0.90), (2.150, 1.06))  # the sod from above and round its edge: z, and how far down of its thickness
CRUMBLED = (2.05, 2.112, 2.150, 2.168, 2.175, 2.176, 2.175, 2.172, 2.150)  # the same where no grass holds the edge


def turf_tint(x, z):
    """Green, but not evenly: yellow where it is dry and by the paths, dark under
    the tall grass and in the damp shade of the house."""
    g = np.array([(0.98, 1.0, 0.92)]) * (0.88 + 0.13 * noise(x * 0.6, z * 0.6, 21) + 0.10 * noise(x * 2.3, z * 2.3, 22))[:, None]
    dry = np.clip(0.5 * smooth(-0.50, 0.0, turf_edge(x, z)) + 0.45 * smooth(0.1, 0.9, noise(x * 0.42, z * 0.42, 23)), 0, 1)
    g = g * mixed((1, 1, 1), (1.0, 0.86, 0.62), dry)
    g = g * mixed((1, 1, 1), (0.50, 0.60, 0.42), 0.9 * G.wild(x, z))
    damp = smooth(1.5, 0.3, G.from_house(x, z)) * smooth(0.5, -1.5, x)
    return np.clip(g * mixed((1, 1, 1), (0.66, 0.86, 0.56), 0.8 * damp), 0, 1)


SAND, SAND2, SAND3, HUMUS = (np.array(srgb(c)) for c in ("#d2b88e", "#b99b73", "#e3cda6", "#8d7557"))
DUG, CRUST, MUD, MIRE = (np.array(srgb(c)) for c in ("#5d4737", "#87694d", "#54402f", "#372a20"))


def sand_tint(x, z):
    n = np.clip(0.5 + 0.6 * fbm(x * 0.7, z * 0.7, 24), 0, 1)
    c = mixed(mixed(SAND2, SAND, smooth(0.15, 0.6, n)), SAND3, smooth(0.6, 1.0, n))
    c = mixed(c, HUMUS, 0.85 * smooth(0.16, 0.0, turf_edge(x, z)))  # by the grass it is earthy
    c = mixed(c, MUD, 0.75 * smooth(-0.50, -0.05, dark_edge(x, z)))  # and damp by the mud
    return np.clip(c * (1 + 0.10 * noise(x * 4.1, z * 4.1, 25))[:, None], 0, 1)


def dark_tint(x, z):
    """Dug earth: dry on top, darker in the furrows the rake has left. Mud: the
    wetter the darker."""
    wander = 0.10 * noise(x * 0.9, z * 1.3, 26)
    rake = 0.5 + 0.5 * np.sin((x * 0.16 + z + wander) * 2 * np.pi / 0.115)
    c = mixed(DUG, CRUST, np.clip(0.25 + 0.45 * rake + 0.5 * noise(x * 1.7, z * 1.7, 27), 0, 1))
    w = wet(x, z)
    c = np.where(w[:, None] > 0.02, mixed(MUD, MIRE, smooth(0.3, 0.9, w + 0.35 * noise(x * 2.3, z * 2.3, 28))), c)
    return np.clip(c * (1 + 0.12 * noise(x * 5.3, z * 5.3, 29))[:, None], 0, 1)


FLOORS = (("land_turf", turf_tint), ("land_yard", sand_tint), ("land_soil", dark_tint))

# how much of the light map a metre gets: most of it round the house
_gx = np.linspace(LEFT, RIGHT, 961)
_ux = np.concatenate([[0], np.cumsum(1 / (1 + 0.30 * near(_gx, 0, -10.5, 12.0, 0, 0)))[:-1]])
_gz = np.linspace(-15, FRONT, 401)
_uz = np.concatenate([[0], np.cumsum(1 / (1 + 0.30 * np.maximum(-3.2 - _gz, 0)))[:-1]]) * (_gz[1] - _gz[0])
LIP = 0.62  # and so many metres of it are for the front of the sod
U_ = lambda x: np.interp(x, _gx, _ux) / _ux[-1]
V_ = lambda z: np.interp(z, _gz, _uz) / (_uz[-1] + LIP)


def floor():
    """One sheet from the hedge to the cut, in three materials."""
    def spacing(x, z):
        out = near(x, z, -10.5, 11.5, -2.2, 2.2)
        h = 0.33 + 0.090 * out
        h = np.minimum(h, 0.115 + 0.065 * out + 0.66 * np.maximum(np.abs(turf_edge(x, z)) - 0.14, 0))
        return np.clip(h, 0.09, 1.25)

    ms = Mesher((LEFT, RIGHT, -15, FRONT), spacing, seed=4)
    l, r, b = HOLE
    ring = [(x, FRONT) for x in BEAT[0]] + [(l, z) for z in np.linspace(FRONT, b, 22)] + [(x, b) for x in np.linspace(l, r, 20)[1:-1]] + [(r, z) for z in np.linspace(b, FRONT, 22)]
    ring += [(x, FRONT) for x in BEAT[1]] + [(RIGHT, z) for z in np.linspace(FRONT, -15, 16)[1:]] + [(x, -15) for x in np.linspace(RIGHT, LEFT, 30)[1:]] + [(LEFT, z) for z in np.linspace(-15, FRONT, 16)[1:-1]]
    ms.add(ring, line=True, closed=True)
    inside = lambda q: (q[:, 1] < FRONT - 0.05) & ~((q[:, 0] > l - 0.06) & (q[:, 0] < r + 0.06) & (q[:, 1] > b - 0.06))
    for f, box, apart in ((turf_edge, (-13.9, 13.9, -1.6, 2.1), 0.085), (turf_edge, (-12.5, 9.0, -5.5, -1.6), 0.17), (dark_edge, (-10.8, 6.2, -0.6, 2.1), 0.10)):
        ms.trace(f, box, 0.05, apart, lambda q: inside(q) & ((f is turf_edge) | (turf_edge(q[:, 0], q[:, 1]) > 0.08)))
    v, f = ms.build(lambda x, z: in_poly(ring, x, z))
    used, f = compact(v, f)
    v = v[used]
    x, z = v.T
    y = G.height(x, z)
    c = v[f].mean(1)
    kind = np.where(turf_edge(c[:, 0], c[:, 1]) < 0, 0, np.where(dark_edge(c[:, 0], c[:, 1]) < 0, 1, 2))
    for k, (mat, tint) in enumerate(FLOORS):
        used, g = compact(v, f[kind == k])
        a, b = x[used], z[used]
        t = TILE[M.specs[mat]["c"]][0]
        uv = np.stack([(a + 0.5 * noise(a * 0.19, b * 0.19, 60)) / t, (-b + 0.5 * noise(a * 0.19, b * 0.19, 61)) / t], 1).tolist()
        g = g[:, ::-1].tolist()  # (x, z) turns the other way than (x, y)
        M.mesh(np.stack([a, y[used], b], 1).tolist(), g, mat, uvs=[[uv[i] for i in t] for t in g], tint=[tuple(q) for q in tint(a, b)], smooth=True, soft=True, luv=list(zip(U_(a), V_(b))))


def beat(x0, x1):
    """Where the front edge has its points: close together where one looks."""
    out = [x0]
    while out[-1] < x1:
        x = out[-1]
        out.append(x + (0.12 if abs(x) < 11.4 else 0.22 if abs(x) < 13.5 else 0.40 if abs(x) < 18.5 else 1.2))
    return np.array(out[:-2] + [x1])


BEAT = beat(LEFT, -2.80), -beat(-RIGHT, -2.80)[::-1]


def rim():
    """A slice of lawn: the sod in the cut, its edge rounded above and worn back
    below, and where no grass grows the bare earth going over the edge."""
    for x in BEAT:
        T, b = np.interp(x, XS, THICK), bare(x)
        end = smooth(2.84, 3.15, np.abs(x))  # by the house it stands in line with the stones
        out = (0.030 * noise(x * 0.9, 0, 44) + 0.022 * noise(x * 3.1, 0, 45)) * end
        gone = smooth(0.36, 0.60, noise(x * 0.71, 0, 46)) * end * (1 - b)  # here a piece has dropped off
        door = np.exp(-(((x - ANTS[0]) / 0.10) ** 2))
        rows = []
        for k, (z, d) in enumerate(RIM):
            low = smooth(1, 4, k)
            zz = (z + low * (out - 0.065 * gone)) * (1 - b) + CRUMBLED[k] * b + low * (0.014 * noise(x * 4.3, k * 0.8, 47) + 0.007 * noise(x * 9.7, k * 1.7, 48)) - 0.13 * low * door * (k < 8)
            yy = G.height(x, np.minimum(zz, 2.2)) - T * (d + 0.05 * low * noise(x * 3.7, k * 0.9, 49))
            rows.append(np.stack([x, yy, zz], 1))
        g = np.array(rows)
        arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(g, axis=0), axis=2).mean(1))])
        n, m = len(x), len(rows)
        luv = [(float(U_(q)), float((_uz[-1] + a) / (_uz[-1] + LIP))) for a in arc for q in x]
        felt = np.array([srgb(c) for c in ("#c9c489", "#c9c489", "#c9c489", "#cfc592", "#ead9b6", "#d9c29f", "#b79d7e", "#8a7258", "#5f4d3c")])
        cols = {"land_felt": np.repeat(felt[:, None], n, 1) * (1 + 0.16 * noise(np.tile(x, (m, 1)) * 1.9, np.arange(m)[:, None] * 0.5, 50))[..., None]}
        for mat, tint in FLOORS:
            cols[mat] = tint(np.tile(x, m), np.repeat(np.minimum(g[:, 0, 2], 2.19), n)).reshape(m, n, 3)
            if mat != "land_turf":  # further down it is the earth that lies under it
                under = BEDS[0][3](np.tile(x, m), g[..., 1].ravel()).reshape(m, n, 3)
                cols[mat] = mixed(cols[mat], under * (1.5 if mat == "land_yard" else 1.0), np.repeat(smooth(1.5, 6.5, np.arange(m))[:, None], n, 1))
        mid = (x[1:] + x[:-1]) / 2
        dark = dark_edge(mid, 2.07)
        faces = {}
        for k in range(m - 1):
            sod = bare(mid + 0.16 * noise(mid * 0.9, k * 0.9, 53)) < 0.5  # the one ends in the other raggedly
            for i in range(n - 1):
                mat = ("land_turf" if k < 2 else "land_felt") if sod[i] else "land_yard" if dark[i] < 0 else "land_soil"
                faces.setdefault(mat, []).append((k * n + i, (k + 1) * n + i, (k + 1) * n + i + 1, k * n + i + 1))
        for mat, fs in faces.items():
            t = TILE[M.specs[mat]["c"]][0]
            uv = [(q / t + 0.13 * noise(q * 0.3, 0, 51), -(FRONT + a) / t) for a in arc for q in x]
            used = sorted({i for f in fs for i in f})
            new = {i: k for k, i in enumerate(used)}
            v, c = g.reshape(-1, 3), np.clip(cols[mat].reshape(-1, 3), 0, 1)
            M.mesh([tuple(v[i]) for i in used], [tuple(new[i] for i in f) for f in fs], mat, uvs=[[tuple(map(float, uv[i])) for i in f] for f in fs], tint=[tuple(c[i]) for i in used], smooth=True, soft=True, luv=[luv[i] for i in used])


LAWN = (("#3a6a20", "#8cb33c"), ("#3f7023", "#a2bd48"), ("#31601f", "#77a336"), ("#4a7026", "#b5bd58"))  # as in meadow.py
STRAW = ("#7d6a3c", "#d3be84")


def over_rim(x, z):
    """A place on the sod, or on its rounded edge: how high it is there."""
    return Y(x, min(z, 2.2)) - float(np.interp(x, XS, THICK)) * float(np.interp(z, [q for q, _ in RIM[:5]], [d for _, d in RIM[:5]]))


def grass():
    """What leans out over the edge, so that one never sees where the knife went."""
    g, o = random.Random(31), P.Plant()

    def put(x, z, h, w, lean, curl, yaw, col, seg, fold=0.0):
        k = g.uniform(0.75, 1.15)
        a, b = P.paint(col[0]) * k * 0.55, P.paint(col[1]) * k
        o.put(P.blade(h, w, lean, curl, yaw, a, b, seg=seg, fold=fold, twist=g.gauss(0, 0.35)), (x, over_rim(x, z) - 0.03, z))

    x = LEFT + 4  # further out the garden melts into the picture behind it
    while x < RIGHT - 3:
        if abs(x) < 2.88:
            x = 2.88
        full = (1 - float(bare(x))) * (1.0 if -11.5 < x < 12 else 0.58 if -18 < x < 16 else 0.22) * (0.50 + 0.50 * float(smooth(-0.5, 0.5, noise(x * 1.9, 0, 52))))
        x += 0.0112 / max(full, 0.04) * g.uniform(0.3, 1.7)
        if g.random() > full * 6 or abs(x) < 2.86:
            continue
        col = STRAW if g.random() < 0.17 else g.choice(LAWN)
        q = g.random()
        yaw = -math.pi / 2 + g.gauss(0, 0.62)
        low = 0.5 if G.SNAIL[-1][0] - 0.5 < x < G.SNAIL[0][0] + 0.4 else 1.0  # one wants to see who creeps along here
        if q < 0.50:  # hangs
            put(x, g.uniform(2.09, 2.212), g.uniform(0.28, 0.86), g.uniform(0.026, 0.050), g.uniform(0.55, 1.20), g.uniform(1.3, 2.4), yaw, col, 4)
        elif q < 0.74:  # leans out
            put(x, g.uniform(2.06, 2.20), g.uniform(0.26, 0.66) * low, g.uniform(0.034, 0.058), g.uniform(0.15, 0.65), g.uniform(0.7, 1.5), yaw, col, 3, 0.28 if g.random() < 0.5 else 0.0)
        else:
            put(x, g.uniform(2.05, 2.18), g.uniform(0.12, 0.34) * low, g.uniform(0.026, 0.050), g.uniform(-0.2, 0.5), g.uniform(0.2, 0.9), g.uniform(0, 6.28), col, 2)
    M.grow(o)


def fringe():
    """And along the paths the grass leans over the sand."""
    g, o = random.Random(32), P.Plant()
    q = np.concatenate([border(turf_edge, (-12.9, 12.9, -0.9, 2.06), 0.05, 0.20), border(turf_edge, (-9.5, 7.0, -3.4, -0.9), 0.05, 0.42)])
    l, r, b = HOLE
    e = 1e-3
    for x, z in q.tolist():
        if (l - 0.1 < x < r + 0.1 and z > b - 0.1) or g.random() < 0.15:
            continue
        d = float(turf_edge(x, z))
        nx, nz = float(turf_edge(x + e, z)) - d, float(turf_edge(x, z + e)) - d
        yaw = math.atan2(-nz, nx)
        for _ in range(g.randint(2, 5)):
            c = STRAW if g.random() < 0.2 else g.choice(LAWN)
            k = g.uniform(0.7, 1.1)
            a = yaw + g.gauss(0, 0.8)
            px, pz = x - math.cos(yaw) * g.uniform(0, 0.10) + g.gauss(0, 0.05), z + math.sin(yaw) * g.uniform(0, 0.10) + g.gauss(0, 0.05)
            o.put(P.blade(g.uniform(0.12, 0.36), g.uniform(0.034, 0.056), g.uniform(0.2, 1.0), g.uniform(0.5, 1.5), a, P.paint(c[0]) * k * 0.55, P.paint(c[1]) * k, seg=2, fold=0), (px, Y(px, pz) - 0.015, pz))
    M.grow(o)


def hair(o, pts, w, tint):
    """The finest roots: a ribbon a few millimetres wide, turned to us."""
    n, c = len(pts), P.paint(tint)
    v = []
    for i, p in enumerate(pts[:-1]):
        d = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        s = Vector((d.y, -d.x, 0))
        s = (s.normalized() if s.length > 0.05 else Vector((1, 0, 0))) * w * (1 - 0.55 * i / (n - 1)) / 2
        v += [p - s, p + s]
    v.append(pts[-1])
    f = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n - 2)] + [(2 * n - 4, 2 * n - 3, 2 * n - 2)]
    o.add(v, f, [c * (1.05 - 0.3 * min(1, i / len(v))) for i in range(len(v))], "petal")


def threads():
    """Roots as fine as hair hang out of the sod and feel their way down."""
    g, o = random.Random(33), P.Plant()
    tone = ("#a58c64", "#8d7450", "#6f593e", "#b9a077", "#57452f")
    for _ in range(360):
        x = g.uniform(-10.5, 11.8) if g.random() < 0.80 else g.uniform(-19.5, 16)
        b = float(bare(x))
        if abs(x) < 2.92 or g.random() < b * 0.6:
            continue
        y = float(ground(x)) + g.uniform(-0.03, 0.10)
        long = g.uniform(0.05, 0.16) if g.random() < 0.55 else g.uniform(0.16, 0.48)
        if abs(x) < 4.75:
            long = min(long, y + 0.44)
        z, dx = (2.168 if y > float(ground(x)) + 0.02 else cz(x, y) + 0.006) + g.uniform(0, 0.02), g.gauss(0, 0.14) * long
        pts = [Vector((x + dx * t + 0.05 * long * math.sin(t * 5 + x * 9), y - long * t, max(z + 0.03 * math.sin(t * 2.6), cz(x + dx * t, y - long * t) + 0.005))) for t in (0, 0.35, 0.7, 1)]
        hair(o, pts, g.uniform(0.007, 0.014), g.choice(tone))
    M.grow(o)


# ================================================================ the earth
#
# The cut is a museum section: beds of different colour and hardness, tilted a
# little to the left, the hard ones standing out, the soft ones worn back.

BOTTOM = -9.0
_cx = np.concatenate([[0], np.cumsum(1 / (1 + 0.32 * near(_gx, 0, -8.0, 8.0, 0, 0)))[:-1]])
CU = lambda x: np.interp(x, _gx, _cx) / _cx[-1]  # where a place in the cut finds its light, across and up
CV = lambda y: (np.maximum(y, BOTTOM) - BOTTOM) / (0.6 - BOTTOM)
# a hair inside the bricks and the footing: whoever looks through a gap here sees the sky under the house
CELLAR = [(-4.6, -3.45), (4.6, -3.45), (4.6, -0.506), (2.79, -0.506), (2.79, 0.6), (-2.79, 0.6), (-2.79, -0.506), (-4.6, -0.506)]
DENTS = []  # (x, y, rx, ry, depth): a find is dug free, a stone pushes out (-)
HOLES = []  # polygons left open for something built on its own


# Rooms dug into the cut: how far inside a point is (metres, positive inside),
# and how deep the room goes.
def room(cx, floor, a, height):
    """Straight walls, a flat floor and an arched roof."""
    b = height * 0.55
    return lambda x, y: np.minimum((1 - np.hypot((x - cx) / a, np.maximum(y - (floor + height - b), 0) / b)) * min(a, b), y - floor)


def burrow(line, r):
    line = curve(line, 0.08)
    return lambda x, y: r * (1 + 0.12 * noise(x * 6, y * 6, 61)) - np.abs(along(line, x, y)[0])


MOLE = (7.30, -1.70)  # middle of the floor
NEST = (-6.42, -1.56)
DIG = (-5.12, -6.74)
GRUB = (-11.15, -1.16)
CHAMBERS = {"guard": (10.22, -0.86, 0.40, 0.27), "queen": (11.20, -1.24, 0.47, 0.30), "nursery": (10.22, -1.76, 0.54, 0.32)}  # the ants': middle, floor, half width, height
RUNS = [[(ANTS[0], -0.06), (10.60, -0.30), (10.44, -0.52), (10.30, -0.70)], [(10.50, -0.80), (10.72, -0.90), (10.86, -1.06), (10.98, -1.16)], [(10.04, -0.80), (9.84, -1.02), (9.90, -1.32), (10.06, -1.52)],
        [(11.44, -1.16), (11.74, -1.24), (11.84, -1.50), (11.66, -1.74)], [(10.62, -1.68), (10.92, -1.80), (11.08, -2.00)]]
WORMS = {  # a tunnel each, and the worm in it
    "long": ([(5.94, -0.66), (6.16, -0.50), (6.52, -0.50), (6.90, -0.70), (7.32, -0.78), (7.62, -0.66), (7.80, -0.46), (7.82, -0.28)], 0.090),
    "shy": ([(-6.10, -0.94), (-6.30, -0.78), (-6.56, -0.72), (-6.74, -0.66)], 0.098),
}
CAVES = [  # where it is, inside(x, y), depth, how soon the wall turns into the back, its earth
    ((5.5, 8.6, -1.75, -0.05), [burrow([(6.80, -1.53), (6.45, -1.50), (6.2, -1.34), (6.02, -1.12), (5.74, -1.04)], 0.085), burrow([(7.80, -1.52), (8.15, -1.44), (8.36, -1.12), (8.28, -0.76), (8.30, -0.44), (8.26, -0.12)], 0.10)], 0.17, 0.10, "land_soil", ("#b08c69", "#947150")),
    ((6.5, 8.1, -1.8, -0.9), [room(*MOLE, 0.68, 0.66)], 0.62, 0.17, "land_soil", ("#c0a07a", "#a98a68")),
    ((-6.8, -6.0, -1.7, -1.0), [room(*NEST, 0.30, 0.42)], 0.34, 0.16, "land_soil", ("#b39470", "#9c7f60")),
    ((-5.6, -4.7, -6.9, -5.2), [room(*DIG, 0.36, 1.42)], 0.62, 0.20, "land_rock", ("#d9ccb0", "#c9bb9d")),
    ((9.6, 12.1, -2.2, 0.1), [room(*c) for c in CHAMBERS.values()] + [burrow(r, 0.070) for r in RUNS], 0.30, 0.10, "land_yard", ("#d8b488", "#c9a072", "#b98f66")),
    ((5.7, 8.2, -0.95, -0.1), [burrow(*WORMS["long"])], 0.15, 0.09, "land_soil", ("#8a6a50", "#6f5543")),
    ((-6.95, -5.95, -1.1, -0.5), [burrow(*WORMS["shy"])], 0.19, 0.09, "land_soil", ("#8a6a50", "#6f5543")),
    ((-11.6, -10.7, -1.3, -0.7), [room(*GRUB, 0.30, 0.36)], 0.26, 0.13, "land_soil", ("#a5805e", "#8d6b4e")),
]


def inside(cave, x, y):
    """How far inside a cave a point is: metres, below nought outside."""
    box, rooms = cave[:2]
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    d = -near(x, y, *box) - 0.05
    m = d > -0.5
    if m.any():
        d = d.copy()
        d[m] = np.maximum.reduce([f(x[m], y[m]) for f in rooms])
    return d


def dug(x, y):
    """Which cave a point is in (-1 none), and how deep the floor lies there."""
    k, d = np.full(np.shape(x), -1), np.zeros(np.shape(x))
    for i, cave in enumerate(CAVES):
        s = inside(cave, x, y)
        m = s > 0
        k = np.where(m, i, k)
        e = np.clip(s / cave[3], 0, 1)
        shallow = np.clip(s.max() / cave[3], 0.5, 1)
        d = np.where(m, cave[2] * np.sqrt(np.clip(1 - (1 - e) ** 2, 0, 1)) * shallow, d)
    return k, d


def bed(depth, tilt, amp, f, seed, follow=0.0, tongue=0.0):
    def y(x):
        x = np.asarray(x, float)
        fault = 0.34 * smooth(9.30, 9.42, x) if depth > 1.5 else 0.0  # the hill has slipped here once
        t = tongue * np.maximum(0, noise(x * 1.55, 0, seed + 60)) ** 1.5
        return -depth + follow * lie(x) + tilt * x + amp * fbm(x * f, 0, seed) + fault - t
    return y


def topsoil(x):
    """The dark earth under the sod. Where vegetables are grown it goes as deep
    as a spade does."""
    return bed(0.50, 0, 0.035, 1.3, 1, 1.0)(x) - 0.24 * dug_over(x, np.full(np.shape(x), 2.1))


def dune(i):
    """The foot of one tongue of blown sand: it slopes down and is cut off by
    the next, so the bed is built of long wedges."""
    top, low = bed(2.12, 0.018, 0.08, 0.5, 5, 0.2), bed(2.74, 0.024, 0.06, 0.4, 7)
    def y(x):
        x = np.asarray(x, float)
        p = (x / 4.3 + i * 0.37 + 0.10 * noise(x * 0.3, i * 2.0, 73)) % 1.0
        k = (i + 0.5) / 5.6 + 0.30 * np.where(p < 0.78, p / 0.78 - 0.5, 0.5 - smooth(0.78, 1.0, p))
        return top(x) * (1 - k) + low(x) * k + 0.008 * noise(x * 1.5, i, 74)
    return y


def shade(base, *more, var=0.10, seed=0):
    """A bed's colour: blotches between a few tones."""
    cols = np.array([srgb(c) for c in (base,) + more])

    def tint(x, y):
        n = np.clip(0.5 + 0.75 * fbm(x * 0.55, y * 1.5, seed, 4), 0, 0.999) * (len(cols) - 1)
        i = n.astype(int)
        t = (n - i)[:, None]
        c = cols[i] * (1 - t) + cols[np.minimum(i + 1, len(cols) - 1)] * t
        k = 1 + var * noise(x * 3.1, y * 3.1, seed + 1) + var * 0.7 * noise(x * 7.3, y * 7.3, seed + 2)
        return np.clip(c * k[:, None], 0.0, 1.0)
    return tint


def ash(x, y):
    """What the rain has washed pale. Under the patch the spade has mixed it in."""
    k = smooth(0.1, 0.7, dug_over(x, np.full(np.shape(x), 2.1)))
    return mixed(shade("#cdc5b9", "#b3a99c", seed=2)(x, y), shade("#6a4a38", "#7c563e", seed=2)(x, y), k)


def folds(x, y):
    """The oldest rock was soft once. Its bands dip steeply and lie in folds:
    how far along them a point is, and how far across."""
    a = 0.55
    u, v = x * math.cos(a) + y * math.sin(a), y * math.cos(a) - x * math.sin(a)
    return u, v + 0.55 * np.sin(u * 0.62 + 0.8) + 0.25 * np.sin(u * 1.27 + 2.0)


def gneiss(x, y):
    """Its colour: grey and pale red by turns, along the bands."""
    u, v = folds(x, y)
    k = 0.5 + 0.5 * np.sin(v * 1.5 + 1.1 * noise(u * 0.17, v * 0.4, 38))
    c = mixed(mixed(srgb("#8f8a89"), srgb("#b5a59c"), smooth(0.0, 0.6, k)), srgb("#d0b2a2"), smooth(0.6, 1.0, k))
    return np.clip(c * (1 + 0.08 * noise(u * 0.9, v * 2.1, 39))[:, None], 0, 1)


def gneiss_uv(x, y):
    """And the surface of bedded stone, drawn out and laid the same way."""
    u, v = folds(x, y)
    return np.stack([u / 4.6, v / 1.9], 1)


BEDS = [  # name, bottom edge, material, colours, how far it stands out
    ("topsoil", topsoil, "land_soil", shade("#624730", "#77573c", "#523b2a", seed=1), 0.030),
    ("ash", bed(0.60, 0, 0.03, 1.1, 2, 1.0, 0.20), "land_soil", ash, -0.010),
    ("rust", bed(1.02, 0.004, 0.06, 0.8, 3, 0.8, 0.10), "land_soil", shade("#a86a48", "#c48a5e", "#9a5b40", seed=3), 0.012),
    ("till", bed(1.84, 0.012, 0.09, 0.45, 4, 0.4), "land_soil", shade("#c3a37b", "#ab8c69", "#d0b088", seed=4), -0.005),
    ("gravel", bed(2.12, 0.018, 0.08, 0.5, 5, 0.2), "land_soil", shade("#b0a698", "#bdb09c", "#988d80", seed=5), 0.030),
    *[(f"sand{i}", dune(i), "plaster", shade(*c, seed=6 + i, var=0.06), o) for i, (c, o) in enumerate((
        (("#e3c290", "#dcb783"), -0.058), (("#d3aa78", "#dab383"), -0.040), (("#e6cb9e", "#dfbd8b"), -0.066), (("#cfa472", "#d8b07e"), -0.036), (("#e0be8d", "#d8b180"), -0.060)))],
    ("sand5", bed(2.74, 0.024, 0.06, 0.4, 7), "plaster", shade("#c89a66", "#d2a672", seed=7), -0.045),
]


def varves(n=8):
    """Clay from the lake the ice sheet left: one pale layer for every thaw and
    a dark one for the quiet half of the year, no two of them alike."""
    r = random.Random(4)
    top, low = bed(2.74, 0.024, 0.06, 0.4, 7), bed(3.42, 0.030, 0.07, 0.3, 8)
    w = [v for _ in range(n) for v in (r.uniform(0.6, 1.7), r.uniform(0.28, 0.75))]
    cut = np.cumsum(w) / sum(w)
    for i, k in enumerate(cut):
        def edge(x, k=k, i=i):
            return top(x) * (1 - k) + low(x) * k + (0.010 * noise(x * 1.7, i * 3.3, 71) + 0.006 * noise(x * 4.1, i * 1.7, 72)) * (i < 2 * n - 1)
        quiet = i % 2
        cols = ("#958d80", "#887f73", "#a0988a") if quiet else ("#c8bfab", "#d2c8b2", "#bbb29f")
        yield f"clay{i}", edge, "plaster", shade(*cols, var=0.05, seed=10 + i), -0.006


BEDS += [
    *varves(),
    ("boulder clay", bed(4.40, 0.036, 0.12, 0.35, 9), "land_soil", shade("#a09a90", "#8a837a", "#ada497", seed=30), 0.015),
    ("red lime", bed(4.62, 0.040, 0.05, 0.4, 10), "land_rock", shade("#bd8468", "#cb9678", seed=31), 0.085),
    ("red lime 2", bed(4.88, 0.042, 0.06, 0.35, 11), "land_rock", shade("#a87460", "#bd8a70", seed=32), 0.055),
    ("lime", bed(5.42, 0.044, 0.05, 0.3, 12), "land_rock", shade("#dfd3b6", "#d2c4a6", seed=33), 0.065),
    ("lime 2", bed(5.60, 0.045, 0.045, 0.5, 13), "land_rock", shade("#c0b59d", "#cfc2a6", seed=34), 0.020),
    ("lime 3", bed(6.45, 0.047, 0.06, 0.3, 14), "land_rock", shade("#e6dbc0", "#d9ccad", "#d2c6a8", seed=35), 0.050),
    ("lime 4", bed(6.88, 0.048, 0.06, 0.3, 15), "land_rock", shade("#cdc0a4", "#dacdaf", seed=36), 0.075),
    ("shale", bed(7.14, 0.050, 0.05, 0.5, 16), "land_rock", shade("#66656d", "#757178", seed=37), -0.055),
    ("gneiss", None, "land_rock", gneiss, 0.045),
]
OUT = np.array([b[4] for b in BEDS])
EDGES = np.array([b[1](XS) for b in BEDS[:-1]])  # every bed's lower edge, top first: looked up, because everything asks
for _k in range(1, len(EDGES)):
    EDGES[_k] = np.minimum(EDGES[_k], EDGES[_k - 1] - 0.022)  # they never cross


def bed_edges(x):
    q = np.clip((np.asarray(x, float) - XS[0]) * 100, 0, len(XS) - 1.001)
    i = q.astype(int)
    return EDGES[:, i] * (1 - (q - i)) + EDGES[:, i + 1] * (q - i)


def bed_of(x, y):
    return (bed_edges(x) > np.asarray(y)).sum(0)


def quiet(x, y):
    """1 where the vegetables hang: behind them the cut is flat."""
    k = np.zeros(np.broadcast(np.asarray(x, float), np.asarray(y, float)).shape)
    for n, (rx, w, top, low) in G.ROOTS.items():
        if n != "dandelion":
            k = np.maximum(k, smooth(0.34, 0.06, near(x, y, rx - w, rx + w, low, top)))
    return k


def relief(x, y):
    """The cut's surface before a bed's own hardness is added."""
    d = ground(x) - y  # how far under the sod
    k = smooth(-0.02, 0.45, d)
    z = 2.2 + (0.052 * noise(x * 0.5, y * 0.65, 51) + 0.030 * noise(x * 1.6, y * 1.9, 52)) * k + 0.013 * noise(x * 4.7, y * 5.1, 53)
    z = z - 0.055 * (1 - k) - 0.17 * smooth(0.0, -0.06, d)  # the sod leans out over it
    for dx, dy, rx, ry, e in DENTS:
        z = z - e * np.exp(-(((x - dx) / rx) ** 2 + ((y - dy) / ry) ** 2) ** 1.5)
    q = quiet(x, y) * smooth(-0.05, 0.05, d)
    return z * (1 - q) + 2.165 * q


def stands(z, x, y, k):
    """The relief z where bed k is: the hard ones stand out of it."""
    return np.minimum(z + OUT[k] * (1 - 0.9 * quiet(x, y)), 2.33)


def earth():
    def spacing(x, y):
        h = 0.235 + 0.060 * near(x, y, -7.4, 7.4, -6.9, 0.2) + 0.035 * np.maximum(-7.0 - y, 0)
        h = np.minimum(h, 0.190 + 0.05 * near(x, y, -5.0, 5.0, -3.8, 0))
        for dx, dy, rx, ry, _ in DENTS:
            m = near(x, y, dx - 2 * rx, dx + 2 * rx, dy - 2 * ry, dy + 2 * ry) < 0.4
            if m.any():
                h[m] = np.minimum(h[m], np.maximum(0.050, 0.55 * min(rx, ry)) + 0.6 * np.maximum(np.hypot((x[m] - dx) / rx, (y[m] - dy) / ry) - 1.6, 0) * min(rx, ry))
        for cave in CAVES:
            q = inside(cave, x, y)
            fine = 0.050 if cave[2] > 0.2 else 0.060
            h = np.minimum(h, np.where(q > -0.05, np.where(q < 0.06, fine, 0.12), fine + 0.03 + 0.6 * np.maximum(-q - 0.05, 0)))
        return np.clip(h, 0.042, 0.52) * (1 + 1.4 * smooth(14.5, 21.0, np.abs(x)))

    top = lambda x: ground(x) + 0.12
    ms = Mesher((LEFT, RIGHT, BOTTOM, 1.0), spacing, seed=6)
    xs = [LEFT]
    while xs[-1] < RIGHT:
        xs.append(xs[-1] + (0.33 if abs(xs[-1]) < 8.2 else 0.40 if abs(xs[-1]) < 12 else 0.62 if abs(xs[-1]) < 15.5 else 0.9 if abs(xs[-1]) < 19.5 else 2.0))
    xs = np.array(sorted([x for x in xs[:-1] if not 9.1 < x < 9.6] + [9.12, 9.24, 9.30, 9.33, 9.36, 9.39, 9.42, 9.5, RIGHT]))  # the fault is a clean break
    ms.add(np.stack([xs, top(xs)], 1), line=True)
    ms.add(np.stack([xs[::2], np.full(len(xs[::2]), BOTTOM)], 1), line=True)
    ms.add([(x, y) for x in (LEFT, RIGHT) for y in np.arange(BOTTOM + 0.5, 0.1, 0.5)])
    holes = [CELLAR] + HOLES
    for p in holes:
        q = np.array(p + p[:1], float)
        ln = np.hypot(*np.diff(q, axis=0).T)
        ring = np.concatenate([np.linspace(q[i], q[i + 1], max(1, round(ln[i] / 0.10)), endpoint=False) for i in range(len(p))])
        ms.add(ring, line=True, closed=True, keep=ring[:, 1] < top(ring[:, 0]) - 0.01)
    fine = np.unique(np.concatenate([xs, np.arange(-12, 12.5, 0.07)]))
    coarse, other = np.isin(fine, xs), np.arange(len(fine)) % 2 == 0
    for E in bed_edges(fine):
        in_ = np.max([inside(cave, fine, E) for cave in CAVES], axis=0)
        bent = (np.abs(E - np.interp(fine, xs, E[coarse])) > 0.010) & other
        x, e, in_ = (q[coarse | bent | (in_ > -0.16)] for q in (fine, E, in_))  # close together where it bends, or a cave cuts it off
        out = in_ < -0.022
        for p in holes:
            q = np.array(p, float)
            c = q.mean(0)
            out &= ~in_poly([tuple(c + (a - c) * (1 + 0.05 / max(0.3, np.hypot(*(a - c))))) for a in q], x, e)
        ms.add(np.stack([x, e], 1), line=True, keep=out)

    def within(x, y):
        m = (y < top(x) - 1e-6) & (y > BOTTOM)
        for p in holes:
            m &= ~in_poly(p, x, y)
        return m

    for cave in CAVES:  # each has a crisp mouth
        ms.trace(lambda x, y: inside(cave, x, y), cave[0], 0.03, 0.045 if cave[2] > 0.2 else 0.055, lambda q: q[:, 1] < ground(q[:, 0]) + 0.05)

    v, f = ms.build(within)
    mid = v[f].mean(1)
    kind = bed_of(mid[:, 0], mid[:, 1])
    base = relief(v[:, 0], v[:, 1])
    cave, _ = dug(mid[:, 0], mid[:, 1])
    into, sunk = dug(v[:, 0], v[:, 1])
    into = np.where(np.max([inside(c, v[:, 0], v[:, 1]) for c in CAVES], axis=0) > 0.012, into, -1)
    cave = np.where(cave < 0, into[f].max(1), cave)  # no scrap of earth hangs over a mouth
    kind = np.where(cave >= 0, len(BEDS) + cave, kind)
    height = lambda i, k: base[i] - sunk[i] if k >= len(BEDS) else float(stands(base[i], *v[i], k))

    U, W = CU(v[:, 0]), CV(v[:, 1])
    for k, (name, _, mat, tint, _) in enumerate(BEDS):
        mine = f[kind == k]
        if not len(mine):
            continue
        used, g = compact(v, mine)
        q = v[used]
        z = stands(base[used], q[:, 0], q[:, 1], k)
        t = tint(q[:, 0], q[:, 1])
        # the texture lies along the bed, pulled about so that no crack repeats
        tu, tv = TILE[M.specs[mat]["c"]]
        px = (q[:, 0] + 0.45 * noise(q[:, 0] * 0.21, q[:, 1] * 0.3, 80 + k)) / tu + R.random()
        py = (q[:, 1] - 0.04 * q[:, 0] + 0.16 * noise(q[:, 0] * 0.33, q[:, 1] * 0.5, 81 + k)) / tv + R.random()
        uv = list(zip(px, py)) if name != "gneiss" else gneiss_uv(*q.T).tolist()
        M.mesh([(a, b, c) for (a, b), c in zip(q, z)], g.tolist(), mat, uvs=[[uv[i] for i in t] for t in g.tolist()], tint=[tuple(c) for c in t],
               smooth=True, soft=True, luv=list(zip(U[used], W[used])))
    for k, (_, _, _, _, mat, cols) in enumerate(CAVES):
        mine = f[kind == len(BEDS) + k]
        used, g = compact(v, mine)
        q = v[used]
        t = shade(*cols, seed=90 + k)(q[:, 0], q[:, 1]) * (0.80 + 0.2 * smooth(0, 0.1, sunk[used]))[:, None]
        M.zone = "small"
        M.mesh([(a, b, c) for (a, b), c in zip(q, base[used] - sunk[used])], g.tolist(), mat, tint=[tuple(c) for c in t], smooth=True, soft=True)
        M.zone = "cut"
    # where one bed ends and a harder or softer one begins there is a step
    seen, steps = {}, {}
    for t, k in zip(f.tolist(), kind.tolist()):
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            o = seen.pop((b, a), None)
            if o is None:
                seen[(a, b)] = k
            elif o != k and min(o, k) < len(BEDS):
                steps.setdefault(BEDS[min(o, k)][2], []).append((a, b, k, o))
    for mat, es in steps.items():
        vs, fs, ts, lu = [], [], [], []
        for a, b, k, o in es:
            za, zb = [height(i, k) for i in (a, b)], [height(i, o) for i in (a, b)]
            if abs(za[0] - zb[0]) + abs(za[1] - zb[1]) < 0.010:
                continue
            n = len(vs)
            vs += [(*v[a], za[0]), (*v[b], za[1]), (*v[b], zb[1]), (*v[a], zb[0])]
            fs.append((n + 1, n, n + 3, n + 2))
            ts += [tuple(BEDS[min(o, k)][3](v[a][:1], v[a][1:])[0] * 0.72)] * 4
            lu += [(U[a], W[a]), (U[b], W[b]), (U[b], W[b]), (U[a], W[a])]
        if fs:
            M.mesh(vs, fs, mat, tint=ts, luv=lu)


BELOW = -26.0  # as far down as a phone sees, and whoever looks along the cut from the side


def beyond():
    """The meadow ends, the garden does not. Whoever turns the house looks along
    the cut, and a tall window looks far down below the cellar. There the earth
    goes on in a few large pieces that nobody ever sees sharp. They begin just
    behind the last of the real ones and have no light of their own: they take
    what falls on those, so that nobody sees where the one becomes the other.
    (What of it melts into the picture behind the garden is for gone() to say,
    in lib/house/engine/glsl.ts.)"""
    plain = {"sand5": shade("#dcb886", "#d3ac7a", seed=7), "clay15": shade("#b8af9e", "#a69e8f", seed=10)}
    rows = [k for k, b in enumerate(BEDS) if b[0] in plain or not b[0].startswith(("sand", "clay"))]  # many thin beds are one here

    def sheet(x, y, z, mat, tint, size, light, look=(0, 0, 1), old=False):
        """y: a row of heights for every z, from the back to the front or from above down."""
        y, z = np.array(y, float), np.array(z, float)
        m, n = y.shape
        q = np.stack([np.tile(x, m), y.ravel(), np.repeat(z, n)], 1)
        down = np.concatenate([[0], np.cumsum(np.hypot(np.diff(y[:, 0]), np.diff(z)))])
        uv = [(i / size, -j / size) for j in down for i in x] if not old else gneiss_uv(q[:, 0], q[:, 1]).tolist()
        fs = [(k * n + i, (k + 1) * n + i, (k + 1) * n + i + 1, k * n + i + 1) for k in range(m - 1) for i in range(n - 1)]
        t = np.clip(tint(*q.T) * (1 - 0.5 * smooth(BOTTOM, BELOW, q[:, 1]))[:, None], 0, 1)
        M.mesh(q.tolist(), fs, mat, uvs=[[uv[i] for i in f] for f in fs], tint=[tuple(c) for c in t], smooth=True, soft=True, grid=(n, False), luv=[(float(a), float(b)) for a, b in light], look=look)

    size = lambda mat: TILE[M.specs[mat]["c"]][0]
    green = lambda x, y, z: turf_tint(x, z) * np.where(near(x, 0, LEFT, RIGHT, 0, 0) > 1, 1.5, 1.0)[:, None]  # no tall grass shades it
    felt = lambda x, y, z: mixed(srgb("#8a7258"), srgb("#cfc592"), smooth(2.15, 2.20, z))
    for end, out in ((LEFT, (-54, -22, -8, 0.3)), (RIGHT, (-0.3, 8, 24))):
        x = end + np.array(out, float)
        n, last = len(x), -1 if end < 0 else 0  # where it meets the real one
        up = 0.05 * np.maximum(near(x, 0, LEFT, RIGHT, 0, 0), 0)  # the garden climbs on
        lip = RIM[1:8:2]
        z = [-15, -7, -2, FRONT] + [q for q, _ in lip]
        y = np.array([G.height(end, min(q, 2.2)) for q in z]) - 0.05 - float(lie(end) - ground(end)) * np.array([0, 0, 0, 0] + [d for _, d in lip])
        over = np.concatenate([[0, 0, 0, 0], np.cumsum(np.hypot(np.diff(y[3:]), np.diff(z[3:])))])  # how far round the edge
        light = [(U_(end * 0.98), (_uz[-1] + min(d, LIP)) / (_uz[-1] + LIP)) for d in over for _ in x]
        y = y[:, None] + up
        M.zone = "ground"
        sheet(x, y[:6], z[:6], "land_turf", green, size("land_turf"), light[: 6 * n], look=(0, 1, 0.1))
        sheet(x, y[5:], z[5:], "land_felt", felt, size("land_felt"), light[5 * n :])
        M.zone = "cut"
        top = float(ground(end)) + 0.05 + up
        for k in rows:
            name, edge, mat, tint, _ = BEDS[k]
            low = np.minimum(edge(x) + up * smooth(-6, 0, edge(np.array([end]))), top - 0.04) if edge else np.full(n, BELOW)
            z = [float(relief(end, max(float(q[last]), BOTTOM))) - 0.06 for q in (top, low)]
            light = [(CU(end * 0.98), CV(float(q[last]))) for q in (top, low) for _ in x]
            tint = plain.get(name, tint)
            sheet(x, (top, low), z, mat, lambda x, y, z: tint(x, y), size(mat), light, old=not edge)
            top = low
    x = np.array([LEFT - 0.5, -22, -16, -12, *range(-9, 10), 12, 15, RIGHT + 0.5])
    y = (BOTTOM + 0.15, -10, -11.3, -12.8, -15, -19, BELOW)
    sheet(x, [[q] * len(x) for q in y], [2.06] * len(y), "land_rock", lambda x, y, z: gneiss(x, y), 1, [(CU(q), CV(BOTTOM + 0.35)) for _ in y for q in x], old=True)


# ---------------------------------------------------------------- shapes in the cut

BUSY = []  # (x, y, rx, ry): places already taken, no stone goes there
_table = {}


def cz(x, y):
    """How far out the cut stands here. Looked up, because everything asks."""
    n = round((RIGHT - LEFT) * 40)
    if not _table:
        X, Q = np.meshgrid(np.linspace(LEFT, RIGHT, n + 1), np.linspace(BOTTOM, 0.3, 373))
        _table["z"] = stands(relief(X, Q), X, Q, bed_of(X, Q))
    i = int(np.clip(round((x - LEFT) * 40), 0, n))
    j = int(np.clip(round((y - BOTTOM) / (0.3 - BOTTOM) * 372), 0, 372))
    return float(_table["z"][j, i])


def on_earth(x, y):
    """The same, asked of the earth as it was made: its pieces are larger than
    what cz knows of, and small things notice."""
    if "earth" not in _table:
        p = M.parts["static"]
        faces = [f for q in M.made.get("static", ()) if q["who"] == "earth" for f in p.faces[q["a"]:q["b"]]]
        _table["earth"] = BVHTree.FromPolygons([tuple(v) for v in p.verts], faces) if faces else None
    at = _table["earth"] and _table["earth"].ray_cast(Vector((x, y, 4)), Vector((0, 0, -1)))[0]
    return at.z if at else cz(x, y)


def taken(x, y, r=0.0, roots=True):
    """Whether something of our own lies here, or the house, or the yard's
    vegetables. roots: the great roots count as well."""
    if abs(x) < 4.62 + r and -3.47 - r < y:
        return True
    if any(abs(x - a) < w + 0.07 + r and low - 0.10 - r < y for n, (a, w, _, low) in G.ROOTS.items() if n != "dandelion"):
        return True
    for cave in CAVES:
        x0, x1, y0, y1 = cave[0]
        if x0 - r < x < x1 + r and y0 - r < y < y1 + r and float(inside(cave, np.array([x]), np.array([y]))[0]) > -r - 0.03:
            return True
    if roots and any(math.hypot(x - a, y - b) < w + r for a, b, w in THICKETS):
        return True
    return any(((x - a) / (rx + r)) ** 2 + ((y - b) / (ry + r)) ** 2 < 1 for a, b, rx, ry in BUSY)


GRANITE = ["#ffffff", "#ffe9e0", "#f6f2ec", "#ffdccf", "#e8e6e6", "#fff6ea"]
ROCK = ["#c9b3a8", "#b9b4ac", "#a7a5a6", "#d8cfbf", "#c4a79a", "#9d9a9f", "#e4dccb", "#b99c8c", "#8f9298", "#cdbb9e"]


def lithic(r):
    """What the ice sheet carried here: speckled granite, and everything else."""
    return ("stone", R.choice(GRANITE)) if R.random() < (0.55 if r > 0.05 else 0.2) else ("land_rock", R.choice(ROCK))


def stone(x, y, r, mat=None, tint=None, squash=None, proud=0.45, facets=3, seg=None, rings=None, turn=None, z=None, deep=0.75):
    """A stone in the cut. Only the half that shows is made: a dome with a few
    flat breaks, its rim sunk into the earth."""
    if mat is None:
        mat, own = lithic(r)
        tint = tint or own
    seg = seg or (5 if r < 0.040 else 6 if r < 0.075 else 8 if r < 0.16 else 12)
    rings = rings or (2 if r < 0.075 else 3 if r < 0.16 else 5)
    squash = squash or R.uniform(0.58, 0.92)
    turn = R.gauss(0, 14) if turn is None else turn
    o = Vector((R.random() * 90, R.random() * 90, R.random() * 90))
    cuts = []
    for _ in range(facets):
        a, b = R.random() * 6.28, R.uniform(0.15, 1.35)
        cuts.append((Vector((math.sin(b) * math.cos(a), math.sin(b) * math.sin(a), math.cos(b))), R.uniform(0.72, 0.93)))
    vs, fs = [], []
    for i in range(rings + 1):
        f = math.radians(112) * (1 - i / rings)
        for j in range(seg if i < rings else 1):
            a = 2 * math.pi * (j + 0.5 * (i % 2)) / seg
            d = Vector((math.sin(f) * math.cos(a), math.sin(f) * math.sin(a), math.cos(f)))
            v = d * (1 + 0.30 * mnoise(d * 1.15 + o) + 0.08 * mnoise(d * 3.0 + o))
            for n, k in cuts:
                over = v.dot(n) - k
                if over > 0:
                    v -= n * over
            vs.append((v.x * r, v.y * r * squash, v.z * r * deep))
    for i in range(rings):
        for j in range(seg):
            p, q = i * seg + j, i * seg + (j + 1) % seg
            fs.append((p, q, rings * seg) if i == rings - 1 else (p, q, q + seg, p + seg))
    z = cz(x, y) if z is None else z
    with M.at((x, y, z - r * deep * (0.62 - proud)), (0, 0, turn)):
        M.mesh(vs, fs, mat, tint=tint, smooth=True, grid=(seg, True))


def pebble(x, z, r, turn, tint, mat="stone", squash=0.42, sink=0.35, seg=12, flat=False):
    """A stone the sea once rolled round, lying where it was trodden into the
    ground: life size, so the children can sit on it. flat: one to stand on.
    Returns how high its top is."""
    o = Vector((R.random() * 90, R.random() * 90, R.random() * 90))
    h, long = r * squash, R.uniform(0.66, 0.92)
    vs, fs, prof = [], [], ((1.0, -0.45), (1.02, 0.02), (0.93, 0.50), (0.74, 0.85), (0.46, 0.98), (0, 1.0)) if flat else ((1.02, -0.45), (1.0, 0.05), (0.86, 0.55), (0.56, 0.88), (0, 1.0)) if r > 0.05 else ((1.0, -0.2), (0.80, 0.6), (0, 1.0))
    for i, (q, y) in enumerate(prof):
        for j in range(seg if q else 1):
            a = 2 * math.pi * (j + 0.5 * (i % 2)) / seg
            d = Vector((math.cos(a) * q, y, math.sin(a) * q))
            k = 1 + 0.16 * mnoise(d * 1.2 + o)
            vs.append((d.x * r * k, y * h * (1 + 0.18 * mnoise(d * 1.5 + o)), d.z * r * long * k))
    for i in range(len(prof) - 1):
        for j in range(seg):
            p, q = i * seg + j, i * seg + (j + 1) % seg
            fs.append((p, (i + 1) * seg, q) if i == len(prof) - 2 else (p, p + seg, q + seg, q))
    with M.at((x, Y(x, z) + h * (0.45 - sink), z), (R.gauss(0, 5), turn, R.gauss(0, 5))):
        M.mesh(vs, fs, mat, tint=tint, smooth=True, grid=(seg, True))
        return (M.stack[-1] @ Vector(vs[-1])).y


def poly_offset(pts, d):
    """A closed outline (anticlockwise) moved inward by d."""
    n, out = len(pts), []
    for i in range(n):
        a, b, c = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % n])
        u, v = (b - a).normalized(), (c - b).normalized()
        m = Vector((-u.y - v.y, u.x + v.x))
        m = m.normalized() if m.length > 1e-6 else Vector((-u.y, u.x))
        k = d / max(0.45, m.dot(Vector((-u.y, u.x))))
        out.append((b.x + m.x * k, b.y + m.y * k))
    return out


def cutout(pts, thick, mat, bevel=0.006, tint=None, back=True, edge=None, at=(0, 0, 0), rot=(0, 0, 0)):
    """A shape sawn from a board: outline in x, y; the edges are eased.
    edge: another tint for the sides."""
    n, h = len(pts), thick / 2
    if sum(pts[i - 1][0] * pts[i][1] - pts[i][0] * pts[i - 1][1] for i in range(n)) < 0:
        pts = pts[::-1]
    inner = poly_offset(pts, bevel)
    rows = [(inner, h), (pts, h - bevel)] + ([(pts, -h + bevel), (inner, -h)] if back else [(pts, -h)])
    vs = [(x, y, z) for row, z in rows for x, y in row]
    fs = [tuple(range(n))]
    side = []
    for r in range(len(rows) - 1):
        for i in range(n):
            j = (i + 1) % n
            side.append((r * n + j, r * n + i, (r + 1) * n + i, (r + 1) * n + j))
    if back:
        fs.append(tuple((len(rows) - 1) * n + i for i in range(n - 1, -1, -1)))
    with M.at(at, rot):
        M.mesh(vs, fs, mat, tint=tint)
        M.mesh(vs, side, mat, tint=edge or tint)


def tapered(x, y, r, length, lean=0.0, tint="#e6c09c", kids=2, seg=6, step=0.12, wild=0.24, sink=0.25, z=0.0, mat="old_timber"):
    """A root that feels its way down the cut, in and out of the earth."""
    a = -math.pi / 2 + lean
    pts, rad, n = [], [], max(3, int(length / step))
    forks = sorted(R.sample(range(2, n), min(kids, n - 2))) if kids else []
    for i in range(n + 1):
        t = i / n
        if i > 2 and taken(x, y, 0.02, roots=False):
            break
        pts.append((x, y, cz(x, y) + z * (1 - t) ** 3 + r * (1 - t) * (0.5 - sink) + 0.022 * math.sin(i * 1.3 + r * 90)))
        rad.append(max(r * (1 - t) ** 0.75, 0.0032))
        if i in forks:
            tapered(x, y, rad[-1] * R.uniform(0.45, 0.7), length * (1 - t) * R.uniform(0.5, 0.95), a + math.pi / 2 + R.choice((-1, 1)) * R.uniform(0.4, 0.95), tint, max(0, kids - 1), max(4, seg - 1), step, wild, mat=mat)
        a += R.gauss(0, wild) - 0.16 * (a + math.pi / 2 - lean * (1 - t))
        x, y = x + math.cos(a) * step, y + math.sin(a) * step
    if len(pts) > 2:
        M.tube(pts, rad, mat, seg=seg, tint=tint, caps=False)


# ---------------------------------------------------------------- stones and roots


def rubble():
    """The edge of the hole the cellar was built in: field stones, old brick
    and lime, stacked by someone who had more patience than skill."""
    old = ["#c08468", "#b06f55", "#cf9a7c", "#a96a54", "#d8ab90", "#9f6f60"]

    def brick(x, y, w, h, turn, z=2.17, d=0.13):
        M.box((w, h, d), (x, y, z + R.uniform(-0.012, 0.02)), "plaster", rot=(R.gauss(0, 3), R.gauss(0, 5), turn), bevel=0, tint=R.choice(old), skip="k", vary=0.1)

    for s in (-1, 1):
        y = -3.40
        while y < -0.50:
            if R.random() < 0.42:  # a few courses of brick
                for _ in range(R.randint(1, 3)):
                    if y > -0.52:
                        break
                    w = R.choice((0.24, 0.24, 0.115))
                    brick(s * (4.60 + w / 2 + R.uniform(-0.012, 0.02)), y + 0.035, w, 0.066, R.gauss(0, 2.5))
                    if w < 0.2:
                        brick(s * (4.60 + w + 0.13), y + 0.035, 0.24, 0.066, R.gauss(0, 4), z=2.15)
                    y += 0.078
            else:
                r = R.uniform(0.095, 0.16)
                sq = R.uniform(0.6, 0.8)
                stone(s * (4.595 + r * 0.93), y + r * sq, r, squash=sq, proud=0.55, facets=4, turn=R.gauss(0, 8), z=2.19, seg=9, rings=3)
                if r < 0.115:
                    q = R.uniform(0.04, 0.065)
                    stone(s * (4.60 + r * 1.9 + q), y + R.uniform(0.02, 0.10), q, proud=0.4)
                y += r * sq * 1.94
    # the footing: broad flat stones, wedged with small ones and broken brick
    x = -4.72
    while x < 4.7:
        r = R.uniform(0.17, 0.27)
        sq = R.uniform(0.38, 0.55)
        stone(x + r, -3.455 - r * sq * 0.92, r, squash=sq, proud=0.52, facets=5, turn=R.gauss(0, 4), z=2.18, seg=9, rings=3)
        x += r * 1.93
        if R.random() < 0.5 and x < 4.7:
            stone(x + R.uniform(-0.03, 0.03), -3.52 - R.uniform(0.05, 0.14), R.uniform(0.035, 0.06), proud=0.4, z=2.19)
        if R.random() < 0.28:
            brick(x + 0.12, -3.50, 0.24, 0.066, R.gauss(0, 5), z=2.18)
            x += 0.25
    # over the shoulders of the vault: slate laid flat
    for s in (-1, 1):
        for x, w in ((3.18, 0.52), (3.72, 0.60), (4.32, 0.66)):
            M.box((w, 0.055, 0.16), (s * x, -0.468 + R.uniform(-0.006, 0.012), 2.15), "land_rock", rot=(0, R.gauss(0, 3), R.gauss(0, 1.6)), bevel=0.012, tint=R.choice(("#8f8d92", "#a19c98", "#7f7f88")), skip="k")


def plan_stones():
    """Where the stones lie, bed by bed. Planned first, so that the earth can
    bulge round the big ones."""
    r, out = random.Random(21), []

    def strew(n, bed_name, r0, r1, power, x0=-9.5, x1=9.5, **k):
        i = [b[0] for b in BEDS].index(bed_name)
        got = tries = 0
        while got < n and tries < n * 14:
            tries += 1
            x = r.uniform(x0, x1) if r.random() < 0.72 else r.uniform(LEFT + 2, RIGHT - 1)
            e = bed_edges(x)
            hi, lo = e[i - 1] if i else float(ground(x)), e[i] if i < len(e) else BOTTOM
            rad = r0 + (r1 - r0) * r.random() ** power
            y = r.uniform(lo + rad * 0.5, hi - rad * 0.5) if hi - lo > rad else (hi + lo) / 2
            if any(math.hypot(x - a, y - b) < (rad + c) * 0.86 for a, b, c, _ in out) or taken(x, y, rad * 0.8):
                continue
            out.append((x, y, rad, k))
            got += 1
    strew(3, "boulder clay", 0.26, 0.36, 1.0, facets=5)
    strew(15, "boulder clay", 0.09, 0.2, 1.6, facets=4)
    strew(8, "till", 0.12, 0.21, 1.4, facets=4)
    strew(36, "till", 0.032, 0.10, 1.7)
    strew(17, "rust", 0.024, 0.075, 1.8)
    strew(72, "gravel", 0.022, 0.066, 1.4, facets=0, proud=0.62)
    strew(9, "topsoil", 0.02, 0.05, 1.5)
    strew(30, "boulder clay", 0.026, 0.085, 1.5)
    strew(7, "sand5", 0.020, 0.04, 1.2, facets=0)
    STONES.extend(out)
    for x, y, rad, _ in out:
        if rad > 0.085:
            DENTS.append((x, y, rad * 1.5, rad * 1.25, -0.16 * rad))


STONES = []


def stones():
    for x, y, r, k in STONES:
        stone(x, y, r, z=on_earth(x, y), **k)
    # a lens of beach pebbles under the cellar: once there was a shore here
    for _ in range(52):
        a, q = R.random() * 6.28, R.random() ** 0.6
        x, y = 2.55 + math.cos(a) * q * 0.86, -3.98 + math.sin(a) * q * 0.12 + 0.03 * math.cos(a) * q
        stone(x, y, R.uniform(0.022, 0.050), proud=0.7, facets=0, seg=5, rings=2, mat="land_rock", tint=R.choice(ROCK + ["#efe6d2", "#b98270"]), z=cz(x, y) - 0.006)


# The old apple tree stands just outside the picture, to the right. These are
# its roots: a line in the cut, how thick it begins and how it ends.
APPLE = (
    ([(19.0, -0.42), (17.7, -0.50), (16.4, -0.62), (15.2, -0.82), (14.2, -1.30), (13.3, -1.98), (12.4, -2.46), (11.4, -2.66), (10.4, -3.00), (9.5, -3.22), (8.75, -3.16), (8.1, -3.38)], 0.34, 0.035),
    ([(14.5, -1.16), (14.0, -2.1), (13.55, -3.1), (13.05, -3.9), (12.75, -4.8), (12.1, -5.5)], 0.19, 0.03),
    ([(15.3, -0.80), (14.5, -0.58), (13.7, -0.72), (13.0, -0.56), (12.45, -0.68)], 0.12, 0.022),
    ([(12.7, -2.34), (12.2, -3.0), (11.9, -3.7), (11.2, -4.25), (10.9, -4.9)], 0.115, 0.02),
    ([(10.7, -2.90), (10.3, -3.55), (9.7, -3.95), (9.35, -4.6)], 0.070, 0.014),
)
TAP = [(-12.38, 0.04), (-12.37, -0.5), (-12.46, -1.1), (-12.41, -1.8), (-12.52, -2.5), (-12.42, -3.10)]  # the dandelion's
THICKETS = []  # points along them with their thickness: nothing else lies there
for _line, _a, _b in (*APPLE, (TAP, 0.17, 0.02)):
    _q = curve(_line, 0.16)
    THICKETS += [(x, y, _a + (_b - _a) * (i / (len(_q) - 1)) ** 0.8) for i, (x, y) in enumerate(_q.tolist())]


def limb(line, r0, r1, tint, seg=8, step=0.15, out=0.25, seed=0, rings=0.0, top=None, rise=0.0, mat="old_timber"):
    """A root as thick as an arm or a leg. Only the side that shows is made;
    the rest of it is in the earth. out: how much of it stands before the cut.
    rings: the wrinkles round a tap root. rise: it begins inside the earth, and
    takes so many metres to come out."""
    line = curve(line, step)
    n, tu, tv = len(line), *TILE["boards"]
    way = np.gradient(line, axis=0)
    way /= np.hypot(*way.T)[:, None]
    dark, pale = np.array(srgb(tint)) * 0.72, np.array(srgb(tint))
    vs, ts, uv, run = [], [], [], 0.0
    for i, ((x, y), (dx, dy)) in enumerate(zip(line.tolist(), way.tolist())):
        t = i / (n - 1)
        r = r0 + (r1 - r0) * t**0.8
        r *= 1 + 0.10 * float(noise(i * step * 1.1, 0, seed + 40)) + rings * (i % 2)
        z = cz(x, y) - r * (1 - 2 * out) if top is None or y < float(ground(x)) else top
        if run < rise:
            z -= (2 * r * out + 0.02) * (1 - run / rise)
        run += step if i else 0
        for j in range(seg + 1):
            a = math.radians(-122 + 244 * j / seg)
            k = 1 + 0.15 * float(noise(j * 0.8, i * step * 0.9, seed + 41)) + 0.08 * float(noise(j * 1.7, i * step * 2.6, seed + 42))
            vs.append((x - dy * math.sin(a) * r * k, y + dx * math.sin(a) * r * k, z + math.cos(a) * r * k))
            ts.append(tuple(np.clip((dark + (pale - dark) * np.clip(0.55 + 2.6 * (k - 1), 0, 1)) * (1 - 0.25 * rings * 8 * (i % 2)), 0, 1)))
            uv.append((a * r / tu, run / tv))
    m = seg + 1
    fs = [(i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j) for i in range(n - 1) for j in range(seg)]
    M.mesh(vs, fs, mat, uvs=[[uv[i] for i in f] for f in fs], tint=ts, smooth=True, soft=True, grid=(m, False), look=(0, 0, 1))
    return line


def apple_roots():
    for k, (line, a, b) in enumerate(APPLE):
        L = limb(line, a, b, ("#d9a67e", "#cf9c78", "#c9946c")[k % 3], seg=8 if a > 0.3 else 6 if a > 0.1 else 5, step=0.19 if a > 0.1 else 0.15, seed=k * 3, out=0.27, rise=2.6 if k == 0 else 0)
        n = len(L)
        for i in range(3, n - 1, 8 if a > 0.3 else 6):  # and what they feel their way with
            t = i / n
            r = (a + (b - a) * t) * R.uniform(0.16, 0.30)
            x, y = L[i]
            tapered(x, y - (a + (b - a) * t) * 0.5, max(0.014, min(r, 0.05)), R.uniform(0.5, 1.3), R.uniform(-0.7, 0.7), "#d3a27c", kids=1, seg=4, z=-0.02)


def small_roots():
    """What the grass and the clover hold on to, further down than one thinks."""
    for x, r, n, lean in ((-10.55, 0.022, 1.1, 0.25), (-10.2, 0.016, 0.8, 0.6), (9.15, 0.020, 1.1, -0.30), (-5.05, 0.015, 0.8, -0.15), (5.36, 0.018, 0.9, 0.25), (8.72, 0.014, 0.7, 0.1), (-13.9, 0.024, 1.1, 0.3), (-11.9, 0.018, 0.9, -0.2)):
        tapered(x, float(ground(x)) + 0.01, r, n, lean, R.choice(("#dcb68e", "#cba178")), kids=1, seg=4)


def tap_root():
    """A dandelion goes as far down as it is high, and a little further."""
    line = limb(TAP, 0.150, 0.014, "#b58a5c", seg=8, step=0.105, out=0.36, seed=20, rings=0.045, top=2.10, mat="plaster")
    for i in (7, 11, 15, 20, 24):
        x, y = line[min(i, len(line) - 1)]
        s = 1 if i % 2 else -1
        tapered(x + s * 0.05, y, R.uniform(0.016, 0.026), R.uniform(0.5, 1.0), s * R.uniform(0.6, 1.1), "#b08a60", kids=1, seg=5, mat="plaster")


ACORN = (-14.72, -0.72)


def acorn():
    """A jay put it there for later and forgot. It has plans of its own."""
    x, y = ACORN
    a = Vector((math.cos(0.38), math.sin(0.38), 0))  # where its point is
    with M.at((x, y, cz(x, y) + 0.030)):
        rows = ((0.0, -0.200, "#f2dcb0"), (0.078, -0.196, "#ecd2a0"), (0.088, -0.184, "#a8703a"), (0.131, -0.120, "#c98d4a"), (0.147, -0.025, "#dca05a"), (0.138, 0.070, "#d2964e"), (0.104, 0.145, "#bb7f3e"), (0.050, 0.196, "#8f5c2c"), (0.0, 0.226, "#6b431f"))
        n, vs, ts = 14, [], []
        for r, q, c in rows:
            for j in range(n if r else 1):
                b = math.tau * j / n
                vs.append(a * q + Vector((-a.y, a.x, 0)) * math.cos(b) * r + Vector((0, 0, 1)) * math.sin(b) * r)
                ts.append(tuple(np.array(srgb(c)) * (1.0 if j % 2 or abs(q) > 0.19 else 0.80)))  # its stripes
        m = len(rows) - 2
        ring_ = lambda i, j: 1 + (i - 1) * n + j % n
        fs = [(0, ring_(1, j), ring_(1, j + 1)) for j in range(n)] + [(ring_(i, j), ring_(i + 1, j), ring_(i + 1, j + 1), ring_(i, j + 1)) for i in range(1, m) for j in range(n)] + [(ring_(m, j), len(vs) - 1, ring_(m, j + 1)) for j in range(n)]
        M.mesh(vs, fs, "white_gloss", tint=ts, smooth=True)
        tip = a * 0.20
        root = [tip - a * 0.035, tip + a * 0.050, tip + Vector((0.105, -0.015, 0.010)), tip + Vector((0.130, -0.130, 0.006)), tip + Vector((0.095, -0.290, 0)), tip + Vector((0.135, -0.450, -0.006)), tip + Vector((0.100, -0.620, -0.012))]
        M.tube(root, [0.026, 0.034, 0.033, 0.026, 0.019, 0.012, 0.004], "plaster", seg=7, tint="#f0dcb2", smooth_path=1, caps=False)
        for k, d in ((4, 1), (5, -1), (5, 1)):
            M.tube([root[k], root[k] + Vector((d * 0.050, -0.030, 0.012)), root[k] + Vector((d * 0.115, -0.095, 0))], [0.008, 0.006, 0.002], "plaster", seg=4, tint="#e6cfa2", caps=False)
        shoot = [tip + a * 0.020, tip + Vector((0.030, 0.075, 0.012)), tip + Vector((0.018, 0.165, 0.012)), tip + Vector((0.034, 0.235, 0.016))]
        M.tube(shoot, [0.016, 0.018, 0.014, 0.011], "plaster", seg=6, tint="#c98a72", smooth_path=1, caps=False)
        for dx, t, h in ((0.0, -14, 1.0), (-0.012, 30, 0.72)):  # its leaves, folded for the way up
            M.lathe([(0.008, -0.012), (0.019, 0.022 * h), (0.016, 0.060 * h), (0, 0.100 * h)], tuple(shoot[-1] + Vector((dx, 0, 0))), "plaster", seg=6, rot=(8, 0, t), tint=["#c98a72", "#b9714f", "#a98a4a", "#8f9a48"])


def dandelion():
    """It stands on the very edge, above its root and hard by the stone of the
    shell house: a few leaves hang over, the others lie in the grass away from it.
    Its stalks keep low, as they do where the grass is cut. The flower wanted the
    evening sun and had to go round the stone for it."""
    g, o = random.Random(35), P.Plant()
    x, z = TAP[0][0], 2.10
    for i, (way, long, rise, fall, n) in enumerate(((-34, 1.20, 0.24, 0.66, 7), (-140, 1.25, 0.26, 0.64, 7), (-84, 0.80, 0.30, 0.90, 5), (4, 1.45, 0.22, 0.22, 7), (22, 1.15, 0.32, 0.20, 5), (-14, 0.95, 0.42, 0.34, 5), (-112, 0.90, 0.34, 0.80, 5), (74, 0.50, 0.66, 0.05, 4), (38, 0.60, 0.62, 0.05, 4))):
        o.put(P.toothed(long, 0.36 * min(1, 0.4 + 0.5 * long), rise, fall, n), (0, 0.01 * i, 0), P.turn("y", math.radians(way)))

    def stalk(line, r=0.042, n=9):
        line = np.array(line, float)
        q = np.linspace(0, len(line) - 1, n)
        line = np.stack([np.interp(q, range(len(line)), c) for c in line.T], 1)
        line[1:-1] = (line[:-2] + 2 * line[1:-1] + line[2:]) / 4
        o.put(P.tube(line, np.linspace(r, 0.8 * r, n), 6, "#a2937a", "#9db163"))
        return line[-1]

    cup = lambda r, h: P.dome(r, h, "#4f7a2e", "#6b9a42", 3, 8, mat="leaf")
    top, head = stalk([(-0.02, 0.02, 0.01), (-0.14, 0.12, 0.17), (-0.42, 0.13, 0.35), (-0.80, 0.11, 0.38), (-1.10, 0.16, 0.22), (-1.27, 0.46, 0.05), (-1.34, 0.98, 0.0)], n=13), P.Plant()
    for ring, (n, long, up) in enumerate(((21, 0.36, 0.05), (17, 0.28, 0.40), (13, 0.20, 0.8), (7, 0.12, 1.15))):
        for i in range(n):
            head.put(P.petal(long * g.uniform(0.9, 1.05), 0.056, 0.05, 0.1, "#e89a08", "#ffd21c", 2, 0.2, 0.0), (0, 0.02 * ring, 0), P.turn("y", 2 * math.pi * i / n + ring) @ P.turn("z", up))
    head.put(cup(0.10, 0.16), how=P.turn("x", math.pi))
    o.put(head, top, P.toward((-0.15, 1, 0.75)))
    bud = stalk([(0.04, 0.02, 0), (0.30, 0.14, 0.02), (0.52, 0.22, 0.03), (0.66, 0.44, 0.04)], 0.036)
    o.put(cup(0.095, 0.22), bud, P.toward((0.25, 1, 0.2)))
    o.put(cup(0.095, 0.08), bud, P.toward((-0.25, -1, -0.2)))
    for i in range(8):
        o.put(P.leaf(0.15, 0.05, "#5f8a3a", "#86a95a", 0.1, 0.9, 2), bud, P.turn("y", 0.785 * i) @ P.turn("z", -0.5))
    for i in range(6):
        o.put(P.petal(0.13, 0.05, 0.0, 0.0, "#e89a08", "#ffd21c", 1, 0.2, 0.0), bud + np.array([0.035, 0.15, 0.03]), P.turn("y", 1.05 * i) @ P.turn("z", 1.2))
    M.grow(o, at=(x, Y(x, z) + 0.01, z))


# ================================================================ what the earth has kept
#
# The deeper, the older. Each thing lies in a shallow scoop, the way a dig
# leaves it, and has an anchor "find:<name>" for whoever wants to point at it.

FINDS = {  # name: x, y, half width and height of its scoop, depth of the scoop
    "sandal": (-5.62, -0.49, 0.22, 0.17, 0.05),
    "marble": (5.62, -0.96, 0.10, 0.10, 0.03),
    "car": (7.42, -2.44, 0.27, 0.18, 0.06),
    "key": (-5.42, -1.36, 0.10, 0.22, 0.04),
    "horse": (5.62, -2.36, 0.27, 0.27, 0.05),
    "bottle": (-5.78, -2.38, 0.28, 0.17, 0.05),
    "pipe": (-6.36, -2.98, 0.30, 0.09, 0.02),
    "comb": (-1.95, -4.02, 0.30, 0.17, 0.05),
    "ammonite": (-1.70, -5.20, 0.28, 0.27, 0.05),
    "geode": (1.05, -5.98, 0.36, 0.34, 0.0),
    "mascot": (-6.62, -6.02, 0.84, 0.76, 0.02),
    "swimmer": (6.40, -5.72, 1.45, 0.50, 0.05),
}
for _n, (_x, _y, _a, _b, _d) in FINDS.items():
    BUSY.append((_x, _y, _a * 1.08, _b * 1.12))
    if _d:
        DENTS.append((_x, _y, _a, _b, _d))
BUSY += [(2.55, -3.98, 0.9, 0.16), (-5.0, -5.0, 0.26, 1.7), (ACORN[0] + 0.12, ACORN[1] - 0.12, 0.38, 0.52)]  # the beach, the rope ladder, and somebody's acorn
DENTS.append((*ACORN, 0.26, 0.22, 0.05))
geode_lump = lambda t: 1 + 0.10 * math.sin(2 * t + 1) + 0.06 * math.sin(3 * t + 2.2)
_x, _y, _a, _b, _ = FINDS["geode"]
HOLES.append([(_x + math.cos(t + 0.209) * _a * 0.80 * geode_lump(t), _y + math.sin(t + 0.209) * _b * 0.80 * geode_lump(t)) for t in [k * 6.2832 / 18 for k in range(18)]])  # it is hollow


@contextlib.contextmanager
def found(name, dz=0.0, turn=0.0, tilt=0.0, lean=0.0, scale=1.0):
    """Work in a find's own place: x right, y up, z out of the cut."""
    x, y, *_ = FINDS[name]
    z = cz(x, y) + dz
    M.anchor(f"find:{name}", (x, y, z), r=round(max(FINDS[name][2:4]), 3))
    with M.at((x, y, z), (tilt, lean, turn), scale):
        yield


def ring(r, w, at, mat, tint=None, seg=20, thick=6, rot=(0, 0, 0), squash=1.0, arc=360):
    """A round bar bent to a ring, facing z."""
    n = max(4, round(seg * arc / 360))
    line = [(math.cos(math.radians(arc * i / n)) * r, math.sin(math.radians(arc * i / n)) * r * squash, 0) for i in range(n + 1)]
    with M.at(at, rot):
        M.tube(line, w, mat, seg=thick, tint=tint, caps=arc < 360)


SOLE = [(-0.046, -0.108), (-0.026, -0.128), (0.004, -0.130), (0.028, -0.116), (0.036, -0.086), (0.032, -0.046), (0.030, -0.006), (0.040, 0.040), (0.054, 0.080), (0.052, 0.116), (0.034, 0.140), (0.006, 0.148), (-0.022, 0.138), (-0.042, 0.110), (-0.050, 0.070), (-0.046, 0.026), (-0.042, -0.016), (-0.048, -0.060)]


def strap(a, b, high, w, tint, n=7, lean=0.0):
    """A band of leather from one edge of the sole over the foot to the other."""
    a, b = Vector(a), Vector(b)
    along_ = Vector((-(b - a).y, (b - a).x, 0)).normalized()
    vs = []
    for i in range(n + 1):
        t = i / n
        p = a.lerp(b, t) + Vector((0, lean * math.sin(math.pi * t), high * math.sin(math.pi * t) ** 0.7))
        out = Vector(((b - a).normalized().x * (t - 0.5) * 1.6, (b - a).normalized().y * (t - 0.5) * 1.6, 0.6)).normalized() * 0.004
        vs += [p - along_ * w / 2, p - along_ * w * 0.42 + out, p + along_ * w * 0.42 + out, p + along_ * w / 2, p + along_ * w * 0.42 - out, p - along_ * w * 0.42 - out]
    M.mesh(vs, [(i * 6 + j, i * 6 + (j + 1) % 6, (i + 1) * 6 + (j + 1) % 6, (i + 1) * 6 + j) for i in range(n) for j in range(6)], "cloth", tint=tint, smooth=True, grid=(6, True))


def sandal_shape(leather="#a8642f", worn="#dcae78"):
    """One sandal, seen from above: the sole with the print of a foot in it,
    two straps over the toes and one round the heel."""
    cutout(SOLE, 0.020, "plaster", bevel=0.005, tint=worn, edge="#6b4226")
    for x, y, r in ((-0.030, 0.112, 0.0145), (-0.006, 0.124, 0.0105), (0.013, 0.120, 0.0095), (0.028, 0.109, 0.0085), (0.038, 0.094, 0.0075)):  # who has worn it all summer
        M.mesh([(x + math.cos(k * 0.785) * r, y + math.sin(k * 0.785) * r * 1.25, 0.0108) for k in range(8)], [tuple(range(8))], "plaster", tint="#a87a4c")
    M.mesh([(x * 0.62 - 0.004, y * 0.30 - 0.084, 0.0108) for x, y in SOLE], [tuple(range(len(SOLE)))[::-1]], "plaster", tint="#b0804f", look=(0, 0, 1))
    strap((-0.050, 0.060, 0.002), (0.052, 0.088, 0.002), 0.052, 0.026, leather)
    strap((-0.047, 0.014, 0.002), (0.038, 0.030, 0.002), 0.058, 0.026, leather)
    M.tube([(-0.046, -0.050, 0.004), (-0.048, -0.074, 0.050), (-0.030, -0.122, 0.058), (0.006, -0.132, 0.058), (0.034, -0.100, 0.055), (0.038, -0.050, 0.044), (0.010, -0.018, 0.062), (-0.026, -0.022, 0.060), (-0.046, -0.050, 0.046)], 0.0065, "cloth", seg=5, tint=leather, smooth_path=2)
    ring(0.0125, 0.0028, (0.030, -0.030, 0.056), "brass", seg=9, thick=5, rot=(10, 30, 20))


def sandal():
    """Somebody small ran home on one foot. The other one has been found too:
    ask the ants."""
    with found("sandal", 0.016, turn=-62, lean=-10, tilt=8):
        sandal_shape()


def marble():
    with found("marble", 0.012):
        n, r = 20, 0.056
        rings = 12
        prof = [(math.sin(math.pi * i / rings) * r, -math.cos(math.pi * i / rings) * r) for i in range(rings + 1)]
        vs, ts, fs = [], [], []
        for i, (q, y) in enumerate(prof):
            for j in range(n):
                a = 2 * math.pi * j / n
                vs.append((math.sin(a) * q, y, math.cos(a) * q))
                k = 0.5 + 0.5 * math.sin(2 * a + i * 0.62)
                w = smooth(0.62, 0.86, k)
                e = smooth(0.80, 0.97, 0.5 + 0.5 * math.sin(2 * a + i * 0.62 + 2.4))
                ts.append(tuple(np.array(srgb("#2f7fb4")) * (1 - w) * (1 - e) + np.array(srgb("#fff1cf")) * w + np.array(srgb("#e2552f")) * e * (1 - w)))
        for i in range(rings):
            for j in range(n):
                k = (j + 1) % n
                q = (i * n + j, i * n + k, (i + 1) * n + k, (i + 1) * n + j)
                fs.append(q[:1] + q[2:] if i == 0 else q[:3] if i == rings - 1 else q)
        with M.at(rot=(60, 20, 25)):
            M.mesh(vs, fs, "white_gloss", tint=ts, smooth=True)


def toy_car():
    body, trim = "#5fa39a", "#f3e3bf"
    with found("car", 0.045, turn=-13, lean=22, tilt=6):
        w = 0.125
        low = [(-0.185, -0.028), (0.178, -0.028), (0.186, 0.010), (0.170, 0.034), (0.088, 0.042), (-0.120, 0.046), (-0.178, 0.036), (-0.190, 0.008)]
        cutout(low, w, "white_gloss", bevel=0.012, tint=body)
        cab = [(-0.112, 0.040), (0.074, 0.038), (0.040, 0.096), (0.020, 0.104), (-0.066, 0.104), (-0.086, 0.096)]
        cutout(cab, w * 0.82, "white_gloss", bevel=0.010, tint=trim)
        for x0, x1 in ((-0.082, -0.018), (-0.006, 0.050)):
            for z in (w * 0.41 + 0.003,):
                M.mesh([(x0, 0.050, z), (x1, 0.050, z), (x1 - 0.018 * (x1 > 0), 0.088, z), (x0 + 0.012 * (x0 < -0.05), 0.088, z)], [(0, 1, 2, 3)], "white_gloss", tint="#28343c")
        M.box((0.012, 0.018, w * 0.96), (0.184, -0.012, 0), "tin", bevel=0.004)
        for z in (-0.036, 0.036):
            M.cyl(0.013, 0.010, (0.186, 0.014, z), "yellow_gloss", rot=(0, 0, 90), seg=10, tint="#ffffff")
        for x in (-0.115, 0.112):
            for z in (w / 2 + 0.004, -w / 2 - 0.004):
                if x > 0 and z > 0:
                    continue  # one wheel lies a little way off
                M.lathe([(0, 0.013), (0.014, 0.014), (0.017, 0.010), (0.036, 0.011), (0.040, 0.006), (0.040, -0.010), (0, -0.010)][::-1], (x, -0.032, z), "white_gloss", seg=14, rot=(90, 0, 0), tint=["#2a2a2c"] * 4 + ["#f0c24a"] * 3)
        # rust where the paint has gone
        for x, y, q in ((-0.150, 0.012, 0.022), (0.05, -0.012, 0.028), (0.135, 0.020, 0.018), (-0.03, 0.024, 0.016)):
            pts = [(x + q * math.cos(k * 0.9) * R.uniform(0.6, 1.2), y + q * 0.6 * math.sin(k * 0.9) * R.uniform(0.6, 1.2), w / 2 + 0.0008) for k in range(7)]
            M.mesh(pts, [tuple(range(7))], "plaster", tint=R.choice(("#8a4a2a", "#a35c33")))
    x, y = 7.645, -2.585  # and here it is
    M.lathe([(0, -0.012), (0.040, -0.010), (0.040, 0.006), (0.036, 0.011), (0.017, 0.010), (0.014, 0.014), (0, 0.013)], (x, y, cz(x, y) + 0.012), "white_gloss", seg=14, rot=(76, 14, 0), tint=["#2a2a2c"] * 4 + ["#f0c24a"] * 3)


def rusty_key():
    rust = ["#e58a4e", "#cf7440", "#f0a066"]
    with found("key", 0.012, turn=-78, lean=6, tilt=4):
        ring(0.040, 0.0105, (-0.155, 0, 0), "plaster", rust[0], seg=20, thick=7, squash=1.18)
        M.lathe([(0.014, -0.012), (0.017, 0), (0.014, 0.012)], (-0.106, 0, 0), "plaster", seg=10, rot=(0, 0, 90), tint=rust[2])
        M.lathe([(0.0105, 0), (0.0100, 0.05), (0.0112, 0.12), (0.0095, 0.19), (0.0105, 0.235), (0, 0.24)][::-1], (0.128, 0, 0), "plaster", seg=8, rot=(0, 0, 90), tint=rust[1])
        for x, h in ((0.118, 0.052), (0.096, 0.040), (0.072, 0.050)):
            M.box((0.015, h, 0.012), (x, -h / 2 - 0.006, 0), "plaster", bevel=0.003, tint=R.choice(rust))
        M.box((0.066, 0.014, 0.012), (0.095, -0.014, 0), "plaster", bevel=0.003, tint=rust[0])


def wooden_horse():
    """Somebody's first horse: sawn, not carved, with a mane of paint."""
    blue, cream, red = "#5f86a8", "#fbeed3", "#d2553c"
    with found("horse", 0.022, turn=9, lean=-10):
        out = [(-0.128, -0.150), (-0.082, -0.150), (-0.074, -0.075), (-0.030, -0.052), (0.040, -0.052), (0.066, -0.080), (0.074, -0.150), (0.120, -0.150), (0.118, -0.050), (0.126, 0.030),
               (0.150, 0.066), (0.196, 0.058), (0.210, 0.078), (0.202, 0.102), (0.160, 0.140), (0.148, 0.172), (0.132, 0.150), (0.110, 0.140), (0.074, 0.098), (0.040, 0.050), (-0.040, 0.042), (-0.100, 0.050), (-0.134, 0.020), (-0.136, -0.060)]
        cutout(out, 0.062, "white_gloss", bevel=0.010, tint=blue)
        z = 0.0318
        mane = [(0.050, 0.048), (0.066, 0.040), (0.098, 0.074), (0.128, 0.112), (0.136, 0.142), (0.128, 0.148), (0.108, 0.136), (0.074, 0.096)]
        M.mesh([(x, y, z) for x, y in mane], [tuple(range(len(mane)))], "white_gloss", tint=cream)
        saddle = [(-0.052, 0.036), (-0.044, -0.012), (-0.010, -0.026), (0.022, -0.012), (0.030, 0.038)]
        M.mesh([(x, y, z) for x, y in saddle], [tuple(range(5))], "white_gloss", tint=red)
        saddle2 = [(x * 0.62 - 0.004, y * 0.55 + 0.006) for x, y in saddle]
        M.mesh([(x, y, z + 0.0006) for x, y in saddle2], [tuple(range(5))], "white_gloss", tint=cream)
        for x, y, r in ((0.168, 0.106, 0.0075), (-0.092, 0.010, 0.011), (-0.108, -0.018, 0.009), (-0.080, -0.022, 0.007), (0.090, 0.010, 0.009), (0.082, -0.022, 0.007)):
            M.mesh([(x + math.cos(k * 0.785) * r, y + math.sin(k * 0.785) * r, z) for k in range(8)], [tuple(range(8))], "white_gloss", tint="#1d2530" if x > 0.15 else cream)
        M.tube([(-0.128, 0.030, 0), (-0.158, 0.026, 0.004), (-0.176, -0.010, 0.006), (-0.172, -0.058, 0.002)], [0.010, 0.013, 0.011, 0.004], "cloth", seg=6, tint=cream, smooth_path=3)


def bottle():
    """Green glass, and in it a letter nobody has read."""
    g = "#5d9a76"
    with found("bottle", 0.018, turn=68, lean=0, tilt=-5):
        M.lathe([(0, -0.16), (0.034, -0.165), (0.050, -0.158), (0.054, -0.14), (0.054, 0.03), (0.050, 0.052), (0.030, 0.082), (0.020, 0.10), (0.0185, 0.158), (0.024, 0.160), (0.024, 0.174), (0.018, 0.176)], (0, 0, 0), "white_gloss", seg=18, tint=g)
        M.cyl(0.0165, 0.034, (0, 0.184, 0), "plaster", seg=10, tint="#c69a6a", r2=0.018)
        # the label the damp has left
        M.lathe([(0.0548, -0.112), (0.0548, -0.008)], (0, 0, 0), "plaster", seg=10, tint="#e8dcc0", rot=(0, -70, 0), arc=150)
        for y, w in ((-0.036, 0.030), (-0.052, 0.042), (-0.066, 0.036), (-0.080, 0.022)):
            M.box((w, 0.0045, 0.001), (0.002, y, 0.0556), "plaster", bevel=0, tint="#6d5a48")


def clay_pipe():
    w = "#f7efe0"
    with found("pipe", 0.014, turn=-7):
        M.tube([(-0.105, -0.006, 0), (-0.03, 0.002, 0.004), (0.060, 0.004, 0.0), (0.115, 0.000, 0), (0.150, 0.010, 0.0)], [0.0085, 0.0090, 0.0100, 0.0115, 0.014], "plaster", seg=8, tint=w, smooth_path=2)
        M.lathe([(0.012, -0.028), (0.020, -0.012), (0.026, 0.018), (0.025, 0.044), (0.021, 0.056), (0.017, 0.056), (0.015, 0.03), (0, 0.022)], (0.166, 0.028, 0.0), "plaster", seg=14, rot=(12, 0, -14), tint=[w] * 5 + ["#5a4a3e"] * 3)
        for x, a in ((-0.145, 14), (-0.215, -9)):  # it broke, as they all did
            M.cyl(0.0082, 0.056, (x, -0.016 + 0.0004 * a, 0.002), "plaster", rot=(0, 0, 90 + a), seg=8, tint=w)


def comb():
    """A comb of antler with ring-and-dot carving. Its owner was particular."""
    bone, dark = "#f0dcb6", "#5a4330"
    with found("comb", 0.012, turn=-11, tilt=6):
        back = [(-0.165, -0.006), (0.165, -0.006), (0.172, 0.020), (0.120, 0.050), (0.0, 0.068), (-0.120, 0.050), (-0.172, 0.020)]
        cutout(back, 0.030, "plaster", bevel=0.006, tint=bone)
        for i, x in enumerate(np.linspace(-0.150, 0.150, 27)):
            h = 0.088 if i not in (6, 7, 19) else (0.03, 0.045, 0.022)[(6, 7, 19).index(i)]
            if i in (0, 26):
                h = 0.082
            M.box((0.0072 if 0 < i < 26 else 0.016, h, 0.010), (x, -0.004 - h / 2, 0), "plaster", bevel=0.0, tint=bone, vary=0.08, skip="t")
        for x, y in ((-0.120, 0.022), (-0.072, 0.030), (-0.024, 0.036), (0.024, 0.036), (0.072, 0.030), (0.120, 0.022)):
            for r0, r1 in ((0.0105, 0.0078), (0.0032, 0.0)):
                n = 12
                vs = [(x + math.cos(6.283 * k / n) * q, y + math.sin(6.283 * k / n) * q, 0.0156) for q in (r0, r1) for k in range(n)]
                M.mesh(vs, [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)] if r1 else [tuple(range(n))], "plaster", tint=dark)
        for y0, y1 in ((0.004, 0.0065), (0.047, 0.0495)):
            M.box((0.30 if y0 < 0.02 else 0.19, 0.0026, 0.001), (0, (y0 + y1) / 2, 0.0157), "plaster", bevel=0, tint=dark)


def ammonite(r, at, turns=3.1, tint=("#a8774c", "#6f4a32"), steps=22, turn=0, seg=7):
    """A coiled shell, ribbed, half out of the rock."""
    vs, fs, ts = [], [], []
    n = int(turns * steps)
    a_, b_ = np.array(srgb(tint[0])), np.array(srgb(tint[1]))
    for i in range(n + 1):
        t = i / n
        a = t * turns * 2 * math.pi
        k = math.exp((t - 1) * turns * 0.62)
        rr = r * 0.72 * k
        w = r * 0.29 * k * (1 + 0.10 * math.cos(a * 11))
        for j in range(seg):
            q = 2 * math.pi * j / seg
            d = rr + math.cos(q) * w
            vs.append((math.cos(a) * d, math.sin(a) * d, math.sin(q) * w * 0.85))
            g = 0.5 - 0.5 * math.cos(a * 11)
            ts.append(tuple((a_ * (1 - g) + b_ * g) * (1.0 if math.sin(q) > -0.2 else 0.6)))
    for i in range(n):
        for j in range(seg):
            k = (j + 1) % seg
            if (vs[i * seg + j][2] + vs[(i + 1) * seg + k][2]) < -r * 0.06:
                continue  # the side in the rock
            fs.append((i * seg + j, (i + 1) * seg + j, (i + 1) * seg + k, i * seg + k))
    fs.append(tuple(n * seg + j for j in range(seg)))
    with M.at(at, (0, 0, turn)):
        M.mesh(vs, fs, "plaster", tint=ts, smooth=True)


def straight_shell(x, y, n, r, turn):
    """The chambered cousin of the ammonite, as in every red limestone floor."""
    prof, tint = [], []
    for i in range(10):
        t = i / 9
        q = r * (0.12 + 0.88 * t)
        prof += [(q, -n / 2 + n * t), (q * 0.93, -n / 2 + n * t + n * 0.010)]
        tint += ["#efe2c4", "#8d6f58"]
    with M.at((x, y, cz(x, y) - r * 0.25), (0, 0, turn), (1, 1, 0.8)):
        M.lathe([(0, prof[0][1])] + prof + [(0, prof[-1][1])], (0, 0, 0), "plaster", seg=6, tint=[tint[0]] + tint + ["#bfa98a"], rot=(0, -90, 0), arc=180)


def geode():
    """An ordinary round stone, until it was cut in half."""
    x, y, a, b, _ = FINDS["geode"]
    n, rg = 30, random.Random(5)
    lump = [geode_lump(k * 6.283 / n) + rg.uniform(-0.015, 0.015) for k in range(n)]
    z = cz(x, y)
    M.anchor("find:geode", (x, y, z), r=0.36)
    bands = [(1.0, -0.03, "#8d8580"), (0.985, 0.055, "#a09892"), (0.90, 0.062, "#6f6560"), (0.885, 0.058, "#e9d6c4"), (0.845, 0.054, "#c98f78"), (0.83, 0.052, "#f3e9dd"), (0.79, 0.046, "#8f7fb0"),
             (0.76, 0.040, "#dcd3ee"), (0.70, 0.0, "#8a6fc0"), (0.60, -0.10, "#6a4fa6"), (0.42, -0.20, "#523a88"), (0.0, -0.25, "#3f2c70")]
    vs, ts, fs = [], [], []
    for q, dz, c in bands:
        for k in range(n):
            t = 6.283 * k / n
            vs.append((math.cos(t) * a * 0.94 * q * lump[k], math.sin(t) * b * 0.94 * q * lump[k], dz))
            ts.append(srgb(c))
    for i in range(len(bands) - 1):
        for k in range(n):
            j = (k + 1) % n
            f = (i * n + k, i * n + j, (i + 1) * n + j, (i + 1) * n + k)
            fs.append(f if i < len(bands) - 2 else f[:3])
    with M.at((x, y, z), (0, 0, 12)):
        M.mesh(vs, fs, "white_gloss", tint=ts, smooth=True)
        M.light("lamp", (0.05, 0.10, 0.50), watts=3.5, color="#ffd2a0", radius=0.03)
        for i in range(46):  # crystals grow in from the wall, all toward the middle
            t, q = rg.random() * 6.283, 0.80 * math.sqrt(rg.uniform(0.05, 0.80))
            u, v = math.cos(t) * a * q * 0.9, math.sin(t) * b * q * 0.9
            d = -0.26 * math.sqrt(max(0.02, 1 - (q / 0.76) ** 2)) if q < 0.75 else 0.03
            aim = Vector((-u * rg.uniform(0.6, 1.3) + rg.gauss(0, 0.03), -v * rg.uniform(0.6, 1.3) + rg.gauss(0, 0.03), 0.24))
            e = aim.to_track_quat("Y", "Z").to_euler()
            r, h = rg.uniform(0.012, 0.030), rg.uniform(0.05, 0.12)
            c = rg.choice(("#b9a2ea", "#d9ccf7", "#9d82dc", "#efe8ff", "#8569c9"))
            with M.at((u, v, d), [math.degrees(w) for w in e]):
                M.lathe([(r * 0.9, -0.02), (r, h * 0.66), (0, h)], (0, 0, 0), "white_gloss", seg=5, tint=[c, c, "#ffffff"])


# The old site was made of pixels and had one inhabitant. Same rows as
# SPRITE_ROWS in lib/hugo/sprite.ts.
MASCOT = """
......bbbb......
....bhhbbbbb....
...bhbbbbbbbb...
..bhbwwbbwwbbb..
.bbbbwwbbwwbbbb.
.bbbbwwbbwwbbss.
.bbbbbbbbbbbbss.
.bbbbbbssbbbbss.
.bbbbbbbbbbbsss.
..bbbbbbbbbbss..
..sbbbbbbbbbbs..
...ssssssssss...
""".split()


def mascot():
    """Homo pixelensis, late Internet age. Found while digging for more room."""
    pale = "#fff4dc"
    with found("mascot", 0.0, turn=-5):
        rg = random.Random(12)
        # the slab, freed on all sides
        out = [(-0.80, -0.44), (-0.66, -0.52), (-0.60, -0.68), (-0.34, -0.71), (-0.10, -0.66), (0.16, -0.74), (0.60, -0.76), (0.78, -0.70), (0.80, -0.46), (0.90, -0.26), (0.84, 0.02), (0.87, 0.26),
               (0.74, 0.40), (0.70, 0.60), (0.44, 0.66), (0.30, 0.60), (0.02, 0.69), (-0.28, 0.72), (-0.40, 0.63), (-0.66, 0.60), (-0.76, 0.40), (-0.72, 0.18), (-0.86, 0.02), (-0.84, -0.22)]
        out = [(x + rg.uniform(-0.015, 0.015), y + rg.uniform(-0.015, 0.015)) for x, y in out]
        with M.at((0, 0, 0.0)):
            cutout(out, 0.20, "land_rock", bevel=0.026, tint=pale, edge="#d6c6a4", back=False)
        # a hollow round the body, as if it had sunk into soft mud
        cell, z0 = 1.10 / 14, 0.100
        rows, x0, y0 = len(MASCOT), -8 * cell, 6 * cell
        at = lambda r, c: MASCOT[r][c] if 0 <= r < rows and 0 <= c < 16 else "."
        halo = {(r, c) for r in range(-1, rows + 1) for c in range(16) if at(r, c) == "." and any(at(r + a, c + b) != "." for a in (-1, 0, 1) for b in (-1, 0, 1))}
        flat = [[], []]
        for r, c in sorted(halo):
            n = len(flat[0])
            flat[0] += [(x0 + (c + a) * cell, y0 - (r + b) * cell, z0 + 0.004) for a, b in ((0, 1), (1, 1), (1, 0), (0, 0))]
            flat[1].append((n, n + 1, n + 2, n + 3))
        M.mesh(*flat, "land_rock", tint="#c9b48e")
        # bone turned to stone: umber, here greyer, there rusty where iron got in
        tone = {"b": ("#bb9871", 0.040), "h": ("#dcc098", 0.052), "s": ("#8c6e55", 0.030), "w": ("#fff6dc", 0.020)}
        pupils = {(3, 5), (4, 5), (3, 9), (4, 9)}
        bone = lambda r, c: at(r, c) in "bhs" or (r, c) in pupils
        vs, fs, ts = [], [], []
        fill = [[], [], []]
        for r in range(rows):
            for c in range(16):
                k = at(r, c)
                if k == ".":
                    continue
                col, h = tone[k]
                if (r, c) in pupils:
                    col, h = "#3c2d24", 0.030
                h *= rg.uniform(0.86, 1.12)
                e = 0.010 if k != "w" else 0.004
                j = [rg.uniform(-0.003, 0.003) for _ in range(8)]
                x, y = x0 + c * cell, y0 - (r + 1) * cell
                n = len(vs)
                g = 0.0022
                vs += [(x + g, y + g, z0), (x + cell - g, y + g, z0), (x + cell - g, y + cell - g, z0), (x + g, y + cell - g, z0)]
                worn = 0.022 if rg.random() < 0.10 else 0.0  # a corner gone
                vs += [(x + e + j[0] + worn, y + e + j[1] + worn, z0 + h), (x + cell - e + j[2], y + e + j[3], z0 + h), (x + cell - e + j[4], y + cell - e + j[5], z0 + h), (x + e + j[6], y + cell - e + j[7], z0 + h)]
                cc = np.array(srgb(col)) * rg.uniform(0.86, 1.12) * [rg.uniform(0.95, 1.06), 1, rg.uniform(0.90, 1.10)]
                q = rg.random()
                if k == "b" and q < 0.20:
                    cc = cc * 0.55 + np.array(srgb("#b8a990" if q < 0.12 else "#a4562c")) * 0.45
                ts += [tuple(cc * 0.62)] * 4 + [tuple(np.minimum(cc, 1))] * 4
                if bone(r, c):  # the mud between the bones, now stone as well
                    l, t, w, b = (0.0 if bone(r + dr, c + dc) else 0.012 for dr, dc in ((0, -1), (-1, 0), (0, 1), (1, 0)))
                    m, deep = len(fill[0]), z0 + 0.021
                    fill[0] += [(x + l, y + b, deep), (x + cell - w, y + b, deep), (x + cell - w, y + cell - t, deep), (x + l, y + cell - t, deep)]
                    fill[1].append((m, m + 1, m + 2, m + 3))
                    fill[2] += [tuple(np.array(srgb("#e6d3ac")) * rg.uniform(0.9, 1.04))] * 4
                fs += [(n + 4, n + 5, n + 6, n + 7)] + [(n + a, n + b, n + 4 + b, n + 4 + a) for a, b in ((0, 1), (1, 2), (2, 3), (3, 0))]
        M.mesh(vs, fs, "plaster", tint=ts)
        M.mesh(fill[0], fill[1], "land_rock", tint=fill[2])
        # cracks that ran through slab and beast alike
        for line in ([(-0.80, 0.30), (-0.62, 0.22), (-0.50, 0.26), (-0.40, 0.17)], [(0.30, -0.72), (0.24, -0.60), (0.31, -0.50), (0.26, -0.44)], [(0.84, 0.12), (0.72, 0.16), (0.63, 0.10)]):
            M.tube([(x, y, z0 + 0.001) for x, y in line], [0.006, 0.005, 0.004, 0.002][: len(line)], "land_soil", seg=3, tint="#5b4c3c", caps=False)
        # the measure every dig photograph has
        for i in range(5):
            M.box((0.08, 0.026, 0.008), (0.30 + i * 0.08, -0.655 - 0.006 * i, z0 + 0.004), "white_gloss", rot=(0, 0, -4), bevel=0.0015, tint="#fff8ea" if i % 2 else "#26262a", skip="k")


def swimmer():
    """A real one, for comparison: a long-necked thing from the warm sea that
    lay here long before the garden. It swims left, as if it had somewhere to be."""
    bone = ["#8f6646", "#7c5539", "#a1764f", "#6e4a33"]
    with found("swimmer", 0.0, turn=3, scale=1.16):
        spine = curve([(-1.10, 0.20), (-0.98, 0.16), (-0.86, 0.02), (-0.66, -0.08), (-0.42, -0.02), (-0.16, 0.06), (0.16, 0.05), (0.42, -0.04), (0.68, -0.13), (0.94, -0.10), (1.14, 0.0)], 0.070)
        n = len(spine)
        hx, hy, *_ = FINDS["swimmer"]
        zz = lambda x, y: (cz(hx + x * 1.16, hy + y * 1.16) - cz(hx, hy)) / 1.16
        for i, (x, y) in enumerate(spine):
            t = i / (n - 1)
            r = 0.013 + 0.024 * math.exp(-(((t - 0.52) / 0.20) ** 2)) - 0.006 * max(0, t - 0.8) / 0.2
            d = spine[min(i + 1, n - 1)] - spine[max(i - 1, 0)]
            a = math.degrees(math.atan2(d[1], d[0]))
            with M.at((x, y, zz(x, y) + 0.004), (0, 0, a)):
                M.lathe([(r * 1.06, -0.022), (r * 0.76, 0), (r * 1.06, 0.022)], (0, 0, 0), "plaster", seg=6, rot=(0, 0, 90), tint=R.choice(bone))
                if 0.16 < t < 0.92:  # the spine's thorns
                    M.box((0.012, r * 1.5, 0.012), (0.004, r * 1.5, 0), "plaster", rot=(0, 0, 12), bevel=0, tint=R.choice(bone), skip="bk")
        for i, t in enumerate(np.linspace(0.36, 0.68, 13)):
            k = int(t * (n - 1))
            x, y = spine[k]
            ln = 0.27 * math.sin(math.pi * (0.14 + 0.80 * i / 12)) ** 0.8
            rib = [(x, y - 0.02), (x + 0.030, y - ln * 0.36), (x + 0.052, y - ln * 0.72), (x + 0.034, y - ln)]
            M.tube([(a, b, zz(a, b) + 0.012) for a, b in rib], [0.0095, 0.0085, 0.0075, 0.004], "plaster", seg=4, tint=R.choice(bone), smooth_path=1, caps=False)

        def paddle(x, y, a, size):
            c, s = math.cos(a), math.sin(a)
            for row in range(6):
                u = 0.05 + row * 0.062
                w = 0.105 * math.sin(math.pi * min(1, 0.30 + row / 8 * 0.72)) + 0.012
                m = 1 if row == 0 else 2 if row == 1 else 5
                for j in range(m):
                    v = (j - (m - 1) / 2) * w * 1.7 / m - 0.05 * (row / 8) ** 2
                    px, py = x + (u * c - v * s) * size, y + (u * s + v * c) * size
                    q = (0.036 if row == 0 else 0.026 if row == 1 else 0.0155 - row * 0.0009) * size
                    stone(hx + px * 1.16, hy + py * 1.16, q * 1.36, "plaster", R.choice(bone), squash=0.72, proud=0.7, facets=0, seg=5, rings=2, turn=math.degrees(a) + R.gauss(0, 7), deep=0.6)
        with M.at():
            M.stack.append(Matrix.Identity(4))
            for px, py, a, q in ((-0.26, -0.06, math.radians(-112), 0.92), (-0.30, 0.09, math.radians(118), 0.80), (0.46, -0.10, math.radians(-68), 0.85), (0.44, 0.02, math.radians(66), 0.70)):
                paddle(px, py, a, q)
            M.stack.pop()
        # the head: small, long-jawed, pleased with itself
        x, y = spine[0]
        with M.at((x - 0.03, y + 0.015, zz(x, y) + 0.014), (0, 0, 152)):
            top = [(-0.045, -0.012), (0.01, -0.020), (0.075, -0.010), (0.135, 0.000), (0.130, 0.012), (0.07, 0.024), (0.015, 0.046), (-0.040, 0.036)]
            with M.at(rot=(0, 0, 0), scale=(1, -1, 1)):
                cutout(top, 0.034, "plaster", bevel=0.008, tint="#9a7049", back=False)
                jaw = [(-0.040, -0.036), (0.03, -0.040), (0.118, -0.018), (0.112, -0.009), (0.03, -0.022), (-0.040, -0.018)]
                cutout(jaw, 0.026, "plaster", bevel=0.005, tint="#855d3e", back=False)
                M.lathe([(0.010, 0), (0.007, 0.003), (0, 0.003)], (0.018, 0.014, 0.0165), "plaster", seg=8, rot=(90, 0, 0), tint="#4a3426")
                for i in range(6):
                    M.box((0.004, 0.012, 0.004), (0.036 + i * 0.014, -0.016, 0.008), "plaster", bevel=0, tint="#fff1d6", skip="t")


def ammonites():
    with found("ammonite", 0.0):
        ammonite(0.21, (0, 0, 0.012), turn=40)
    ammonite(0.10, (-1.24, -5.42, cz(-1.24, -5.42)), turns=2.6, tint=("#c79a6a", "#8c6446"), steps=18, turn=190, seg=6)
    ammonite(0.13, (3.62, -5.18, cz(3.62, -5.18)), turns=2.8, tint=("#b98a5c", "#7c573c"), steps=18, turn=-60, seg=6)


def shells():
    for q in ((-3.05, -4.83, 0.62, 0.036, 97), (2.25, -4.60, 0.50, 0.030, 82), (4.35, -4.55, 0.44, 0.028, -84), (-0.35, -4.78, 0.36, 0.024, 101)):
        straight_shell(*q)


# ================================================================ who lives and works down there


def storm_lantern(x, y, z, turn=0.0, watts=5):
    """A small paraffin lamp in its cage, as the diggers carry them."""
    pale = "#c9b8a0"
    with M.at((x, y, z), (0, turn, -4)):
        ring(0.034, 0.0030, (0, 0.074, 0), "iron", seg=8, thick=3, tint="#ffffff")
        M.lathe([(0, -0.070), (0.036, -0.070), (0.040, -0.062), (0.038, -0.046), (0.020, -0.038), (0, -0.038)], (0, 0, 0), "tin", seg=9, tint=pale)
        M.lathe([(0.032, 0.036), (0.034, 0.042), (0.016, 0.060), (0.014, 0.070), (0, 0.072)], (0, 0, 0), "tin", seg=9, tint=pale)
        M.lathe([(0.019, -0.039), (0.029, -0.008), (0.028, 0.012), (0.019, 0.037)], (0, 0, 0), "glass", seg=9)
        M.lathe([(0, -0.036), (0.008, -0.026), (0.011, -0.012), (0.006, 0.008), (0, 0.022)], (0, 0, 0), "bulb", seg=7)
        for q in (-1, 1):
            M.tube([(q * 0.030, -0.050, 0), (q * 0.044, -0.030, 0), (q * 0.044, 0.030, 0), (q * 0.028, 0.044, 0)], 0.0032, "tin", seg=3, tint=pale, caps=False)
    M.light("lamp", (x, y - 0.005, z + 0.060), watts=watts, color="#ffb35c", radius=0.02)


def digger():
    """Someone small with a brush and all the time in the world."""
    x, floor = DIG[0] + 0.03, DIG[1] + 0.012
    z = 2.02
    coat = ("#4f7fa6", "#f0dfb4", "#5a4632")
    with M.at((x, floor, z), (0, -34, 0)):
        pegs.peg(M, body=coat)
        with M.at((0, 0.885, 0), (6, -14, 0)):
            pegs.head(M, (0, 0, 0))
            pegs.straw_hat(M, band="#8b5e3c")  # for a place that has never seen the sun
        M.lathe([(0.082, 0.695), (0.112, 0.672), (0.108, 0.640), (0.140, 0.612)], (0, 0, 0), "cloth", seg=12, tint="#e8b23c")  # a neckerchief
        pegs.arm(M, (0.135, 0.58, 0.02), (0.20, 0.36, 0.10), tint=coat[0])
        with M.at((0.20, 0.35, 0.10), (12, 0, -8)):  # a lens, in case it is a very small dinosaur
            ring(0.045, 0.007, (0, -0.085, 0.0), "brass", seg=12, thick=4)
            M.cyl(0.008, 0.07, (0, -0.012, 0), "walnut", seg=7)
            M.lathe([(0.042, -0.002), (0.030, 0.003), (0, 0.004)], (0, -0.085, 0), "glass", seg=12, rot=(90, 0, 0))
    with M.part("digger_arm", origin=(x - 0.14, floor + 0.59, z + 0.07)):
        sh, ha = (x - 0.13, floor + 0.585, z + 0.07), (x - 0.40, floor + 0.60, z + 0.27)
        pegs.arm(M, sh, ha, tint=coat[0])
        d = Vector((-0.94, 0.20, 0.12)).normalized()
        p = Vector(ha)
        M.tube([p - d * 0.05, p + d * 0.10], [0.009, 0.007], "pine", seg=7)
        M.tube([p + d * 0.095, p + d * 0.125], 0.0125, "tin", seg=8)
        M.tube([p + d * 0.12, p + d * 0.15, p + d * 0.20], [0.012, 0.018, 0.010], "cloth", seg=8, tint="#e8d3a2")
    # his own small light, hung on the rock where he works
    lx, ly = DIG[0] - 0.475, floor + 0.86
    lz = cz(lx, ly) + 0.062
    M.tube([(lx, ly + 0.112, lz - 0.10), (lx, ly + 0.106, lz), (lx, ly + 0.122, lz + 0.012)], 0.006, "iron", seg=5, tint="#ffffff")
    storm_lantern(lx, ly, lz, 16)
    # a bucket of sand and a small spade
    with M.at((DIG[0] - 0.22, floor, 2.16), (0, 20, 3)):
        M.lathe([(0.058, 0), (0.074, 0.12), (0.078, 0.122), (0.070, 0.118), (0.066, 0.095), (0, 0.112)], (0, 0, 0), "tin", seg=11, tint=["#ffffff"] * 4 + ["#a08a62"] * 2)
    with M.at((DIG[0] + 0.285, floor + 0.005, 2.12), (-9, 14, 7)):
        M.cyl(0.011, 0.44, (0, 0.34, 0), "pine", seg=7)
        M.box((0.085, 0.13, 0.008), (0, 0.075, 0), "tin", bevel=0.003)
        M.cyl(0.012, 0.09, (0, 0.565, 0), "pine", seg=7, rot=(0, 0, 90))


def rope_ladder():
    """The quick way down from the cellar."""
    x, z = -4.93, 2.335
    top, low = -3.60, -5.62
    n = 16
    swing = lambda t: (0.03 * math.sin(t * 2.6) - 0.05 * t, 0.02 * math.sin(t * 5))
    for s in (-1, 1):
        pts = []
        for i in range(n + 1):
            t = i / n
            a, b = swing(t)
            pts.append((x + s * 0.125 + a, top + (low - top) * t, z + b))
        pts[0] = (pts[0][0], top + 0.018, z - 0.022)
        M.tube(pts, 0.0085, "cloth", seg=5, tint="#d8bd8c")
        M.ball(0.0165, (x + s * 0.125, top - 0.016, z - 0.008), "cloth", seg=6, rings=4, tint="#d8bd8c")
        with M.at((x + s * 0.125, top + 0.03, z - 0.05)):  # tied to an iron ring in the wall
            ring(0.028, 0.006, (0, 0, 0.03), "iron", seg=10, thick=4, tint="#ffffff")
            M.tube([(0, 0.026, 0.045), (0, 0.030, cz(x + s * 0.125, top + 0.06) - z - 0.02)], 0.0065, "iron", seg=4, tint="#ffffff")
    for i in range(10):
        t = (i + 0.6) / 10
        a, b = swing(t)
        M.lathe([(0, -0.15), (0.0135, -0.15), (0.0145, 0), (0.0135, 0.15), (0, 0.15)], (x + a, top + (low - top) * t, z + b), "pine", seg=6, rot=(0, R.gauss(0, 4), 90 + R.gauss(0, 2.4)))


DIG_LAMPS = [(-5.08, -0.98, 16), (-5.22, -2.02, 16), (-6.86, -1.98, 16), (-5.30, -3.20, 16), (-7.05, -4.72, 24), (-5.62, -4.98, 24), (-3.1, -4.22, 18), (-0.75, -4.55, 20), (1.75, -5.05, 22), (4.30, -4.10, 17), (6.10, -4.72, 28), (5.10, -1.86, 16), (5.12, -0.62, 12), (6.58, -2.06, 15)]  # x, y, watts
BUSY += [(x, y - 0.12, 0.11, 0.10) for x, y, _ in DIG_LAMPS]  # each hangs free


def dig_lamps():
    """A string of small lamps on a cloth-covered cable, pegged down the cut.
    They keep the diggers company and let us see what they have found."""
    cable = "#6b3b30"

    def sag(a, b, drop):
        n = max(4, int(math.dist(a, b) / 0.32))
        line = []
        for i in range(n + 1):
            t = i / n
            line.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t - drop * 4 * t * (1 - t), a[2] + (b[2] - a[2]) * t + 0.012 * math.sin(math.pi * t)))
        M.tube(line, 0.0078, "cloth", seg=3, tint=cable, caps=False)

    hooks = []
    for i, (x, y, w) in enumerate(DIG_LAMPS):
        z = cz(x, y)
        M.tube([(x, y + 0.012, z - 0.04), (x, y + 0.004, z + 0.10), (x, y + 0.020, z + 0.115)], 0.0070, "iron", seg=3, tint="#ffffff", caps=False)
        hooks.append((x, y, z + 0.10))
        with M.at((x, y - 0.045, z + 0.10), (R.gauss(0, 4), 0, R.gauss(0, 5))):
            M.cyl(0.0060, 0.05, (0, 0.022, 0), "cloth", seg=3, tint=cable, caps=False)
            M.lathe([(0.013, -0.006), (0.017, -0.044), (0.089, -0.078), (0.090, -0.084), (0.018, -0.052)][::-1], (0, 0, 0), "white_gloss", seg=9, tint=["#fdf6e6"] * 2 + ["#3a6f9a"] * 3)
            M.ball(0.030, (0, -0.082, 0), "bulb", seg=6, rings=3, squash=1.15)
        M.light("lamp", (x, y - 0.15, z + 0.19), watts=w, color="#ffb765", radius=0.05)
        M.anchor(f"diglamp:{i}", (x, y - 0.127, z + 0.10))
    order = [(0, 1, 0.05), (1, 2, 0.16), (1, 3, 0.03), (3, 4, 0.20), (3, 5, 0.04), (3, 6, 0.24), (6, 7, 0.22), (7, 8, 0.24), (8, 9, 0.22), (9, 10, 0.16), (9, 11, -0.03), (11, 12, 0.03), (11, 13, 0.10)]
    for a, b, d in order:
        if (a, b) == (9, 11):
            sag(hooks[9], (4.93, -3.62, cz(4.93, -3.62) + 0.09), 0.05)
            sag((4.93, -3.62, cz(4.93, -3.62) + 0.09), hooks[11], 0.0)
        else:
            sag(hooks[a], hooks[b], d)
    # it comes from the house
    g = float(ground(-5.0))
    M.tube([(-4.84, g + 0.30, 2.10), (-4.90, g + 0.16, 2.235), (-4.97, g - 0.10, 2.24), (-5.06, -0.75, cz(-5.06, -0.75) + 0.05), hooks[0]], 0.0075, "cloth", seg=5, tint=cable, smooth_path=4)


def mole():
    """The best address in the hill: dry, quiet, and no windows to clean."""
    cx, floor = MOLE
    velvet, pink = "#4b414f", "#f2a99a"
    back = 2.2 - 0.52
    # a floor of odd boards
    x = cx - 0.60
    while x < cx + 0.60:
        w = R.uniform(0.10, 0.15)
        M.box((w - 0.004, 0.018, 0.56), (x + w / 2, floor + 0.012, 1.93), "pine", vary=0.12, skip="bk", tint="#e8c79c")
        x += w
    with M.at((cx - 0.06, floor + 0.0225, 2.02), (0, 6, 0)):  # a rag rug
        for i, c in enumerate(("#c86a3a", "#e8d2a4", "#4f7a98", "#e8d2a4", "#d9a23f", "#4f7a98", "#c86a3a")):
            M.box((0.066, 0.008, 0.27), (-0.20 + i * 0.066, 0.003, R.uniform(-0.006, 0.006)), "cloth", tint=c, bevel=0.003, skip="b")
    # the armchair
    with M.at((cx + 0.235, floor + 0.02, 1.95), (0, -30, 0)):
        blue = "#5f8aa8"
        M.cushion((0.27, 0.10, 0.24), (0, 0.105, 0.01), "cloth", tint=blue, div=3)
        M.cushion((0.29, 0.34, 0.085), (0, 0.235, -0.115), "cloth", tint=blue, rot=(-9, 0, 0), div=3)
        for s in (-1, 1):
            M.cushion((0.075, 0.15, 0.26), (s * 0.150, 0.150, 0.005), "cloth", tint=blue, div=3)
            M.cyl(0.013, 0.06, (s * 0.11, 0.03, 0.09), "walnut", seg=7)
        M.cushion((0.13, 0.11, 0.04), (0.055, 0.215, -0.06), "cloth", tint="#f0d9a0", rot=(-12, 8, 14), div=3)
        # its owner, feet up
        M.lathe([(0, 0), (0.075, 0.004), (0.092, 0.05), (0.088, 0.11), (0.070, 0.17), (0.046, 0.205), (0, 0.21)], (0, 0.145, -0.005), "white_gloss", seg=10, tint=[velvet] * 7, rot=(-8, 0, 0))
        M.lathe([(0.084, 0.062), (0.092, 0.10), (0.084, 0.135)], (0, 0.145, -0.004), "cloth", seg=10, tint="#e0a63c", rot=(-8, 0, 0))  # a waistcoat
        for s in (-1, 1):
            M.tube([(s * 0.045, 0.165, 0.06), (s * 0.052, 0.172, 0.13), (s * 0.055, 0.170, 0.155)], [0.026, 0.022, 0.018], "white_gloss", seg=6, tint=velvet)
            M.ball(0.024, (s * 0.056, 0.180, 0.168), "white_gloss", seg=7, rings=4, tint=pink, squash=1.25)
            M.tube([(s * 0.072, 0.300, 0.02), (s * 0.095, 0.262, 0.075), (s * 0.052, 0.258, 0.112)], [0.021, 0.019, 0.016], "white_gloss", seg=6, tint=velvet, smooth_path=1)
            M.ball(0.021, (s * 0.050, 0.262, 0.118), "white_gloss", seg=7, rings=4, tint=pink)
        # the book
        with M.at((0, 0.276, 0.128), (-38, 0, 0)):
            for s in (-1, 1):
                with M.at((0, 0, 0), (0, s * 16, 0)):
                    M.box((0.074, 0.096, 0.004), (s * 0.037, 0, -0.005), "white_gloss", tint="#b8553a", bevel=0)
                    M.box((0.069, 0.090, 0.008), (s * 0.036, 0, 0.001), "plaster", tint="#fff6e2", bevel=0)
                    for k in range(5):
                        M.box((0.050, 0.004, 0.0006), (s * 0.037, 0.030 - k * 0.014, 0.0055), "plaster", tint="#8d8478", bevel=0, skip="k")
        M.anchor("mole", (0, 0.40, 0.03))
        with M.part("mole_head", origin=(0, 0.345, -0.012)):
            with M.at((0, 0.385, 0.0), (18, 0, 0)):
                M.lathe([(0, -0.070), (0.045, -0.056), (0.066, -0.020), (0.066, 0.020), (0.050, 0.060), (0.028, 0.092), (0.016, 0.108)], (0, 0, 0.0), "white_gloss", seg=11, rot=(90, 0, 0), tint=velvet)
                M.ball(0.018, (0, 0, 0.113), "white_gloss", seg=7, rings=5, tint=pink)
                for s in (-1, 1):
                    ring(0.0195, 0.0028, (s * 0.0245, 0.047, 0.069), "brass", seg=10, thick=3, rot=(-38, s * 14, 0))
                    M.ball(0.0062, (s * 0.024, 0.044, 0.058), "black_gloss", seg=6, rings=5)
                    M.tube([(s * 0.012, -0.004, 0.105), (s * 0.055, 0.004, 0.100)], 0.0012, "plaster", seg=3, tint="#d8cfc6", caps=False)
    # a shelf made of a root and full of whatever moles read
    with M.at((cx - 0.40, floor + 0.02, back + 0.10), (0, 14, 0)):
        for y in (0.005, 0.155, 0.300):
            M.box((0.26, 0.014, 0.10), (0, y + 0.007, 0), "walnut", tint="#ffffff", bevel=0)
        for s in (-1, 1):
            M.box((0.014, 0.34, 0.10), (s * 0.132, 0.17, 0), "walnut", tint="#ffffff", bevel=0)
        cols = ["#b85a3a", "#2f5f8f", "#d9a23f", "#5f8a98", "#e8d2a4", "#7a4a68", "#3f7f7a", "#c96f3a"]
        for y, n in ((0.020, 9), (0.170, 7)):
            x = -0.118
            for i in range(n):
                w, h = R.uniform(0.014, 0.026), R.uniform(0.085, 0.120)
                if x + w > 0.115:
                    break
                M.box((w, h, 0.07), (x + w / 2, y + h / 2, 0.005), "white_gloss", tint=R.choice(cols), bevel=0, skip="bk", rot=(0, 0, -13 if i == n - 1 else R.gauss(0, 1)))
                x += w + 0.002
        M.lathe([(0.020, 0), (0.028, 0.02), (0.024, 0.045), (0.016, 0.055), (0.019, 0.062)], (0.075, 0.314, 0), "white_gloss", seg=10, tint="#4f8f9a")
        M.tube([(0.075, 0.37, 0), (0.079, 0.42, 0.006), (0.092, 0.45, 0.012)], 0.003, "plaster", seg=4, tint="#9ab87a")
        M.ball(0.020, (0.096, 0.462, 0.014), "white_gloss", seg=8, rings=5, squash=0.6, tint="#f0c94a")
    # an ancestor, and the lamp
    M.picture((0.105, 0.13), (cx - 0.05, floor + 0.43, back - 0.010), "plaster", frame="brass", border=0.014, depth=0.014, rot=(0, 0, -4))
    with M.at((cx - 0.05, floor + 0.43, back - 0.002), (0, 0, -4)):
        M.lathe([(0.040, -0.06), (0.036, -0.02), (0.020, 0.0)], (0, 0, -0.03), "white_gloss", seg=10, tint=velvet)
        M.ball(0.026, (0, 0.018, 0.0), "white_gloss", seg=8, rings=5, tint=velvet)
        M.ball(0.008, (0, 0.010, 0.026), "white_gloss", seg=5, rings=4, tint=pink)
    with M.part("mole_lamp", origin=(cx + 0.02, floor + 0.655, 2.03)):
        M.tube([(cx + 0.02, floor + 0.66, 2.03), (cx + 0.02, floor + 0.535, 2.03)], 0.004, "cloth", seg=4, tint="#6b3b30")
        M.lathe([(0.012, 0.045), (0.020, 0.030), (0.070, -0.012), (0.074, -0.018), (0.066, -0.013), (0.014, 0.024)][::-1], (cx + 0.02, floor + 0.505, 2.03), "white_gloss", seg=12, tint=["#fff4dc"] * 2 + ["#c8553a"] * 4)
        M.ball(0.021, (cx + 0.02, floor + 0.497, 2.03), "bulb", seg=8, rings=5)
    M.light("lamp", (cx + 0.02, floor + 0.445, 2.04), watts=6, color="#ffbe74", radius=0.03)
    M.anchor("mole_lamp", (cx + 0.02, floor + 0.49, 2.03))
    # boots by the way out, a jar of worms, a bucket for the leak
    for s in (0, 1):
        with M.at((cx + 0.50 + s * 0.055, floor + 0.02, 1.98 + s * 0.02), (0, 24 + s * 9, 0), 0.8):
            M.lathe([(0.026, 0), (0.027, 0.05), (0.030, 0.11), (0.026, 0.108), (0, 0.10)], (0, 0, 0), "white_gloss", seg=7, tint="#e0a030")
            M.ball(0.027, (0, 0.016, 0.026), "white_gloss", seg=7, rings=4, squash=0.62, tint="#e0a030")
    with M.at((cx - 0.02, floor + 0.022, 1.80)):
        M.cyl(0.055, 0.008, (0, 0.10, 0), "pine", seg=10)
        M.cyl(0.010, 0.10, (0, 0.05, 0), "pine", seg=7)
        M.lathe([(0.013, 0), (0.017, 0.030), (0.0145, 0.030), (0, 0.024)], (0.012, 0.104, 0.012), "white_gloss", seg=10, tint=["#fff6e6", "#fff6e6", "#fff6e6", "#6b3f28"])
        ring(0.008, 0.0024, (0.031, 0.119, 0.012), "white_gloss", seg=8, thick=4, tint="#fff6e6")


def dormouse():
    """It is nocturnal, and it is still evening. Do not knock."""
    x, y = NEST
    leaves = ["#d9c07a", "#b9a45e", "#8fa04e", "#cdb676", "#a8b45c", "#e6d49a", "#7d8f45"]
    base = y + 0.03
    for i in range(74):
        a = math.pi * (0.02 + 0.96 * R.random()) + math.pi
        q = R.uniform(0.62, 1.05)
        px, py = x + math.cos(a) * 0.245 * q, base + 0.095 + math.sin(a) * 0.105 * q
        pz = 2.115 + R.uniform(-0.13, 0.065)
        L, w = R.uniform(0.045, 0.078), R.uniform(0.018, 0.030)
        with M.at((px, py, pz), (R.uniform(-38, 38), R.uniform(-38, 38), math.degrees(a) + R.uniform(-60, 60))):
            c = R.choice(leaves)
            M.mesh([(-L, 0, 0), (-L * 0.3, -w, 0.008), (L * 0.5, -w * 0.8, 0.006), (L, 0, -0.004), (L * 0.5, w * 0.8, 0.006), (-L * 0.3, w, 0.008), (0, 0, -0.004)],
                   [(0, 1, 6), (1, 2, 6), (2, 3, 6), (3, 4, 6), (4, 5, 6), (5, 0, 6)], "plaster", tint=c, look=(0, 0.3, 1))
    fur, cream = "#e0a062", "#fbe8c8"
    with M.part("dormouse", origin=(x, base + 0.03, 2.12)):
        with M.at((x, base + 0.115, 2.125), (0, 0, -8)):
            M.ball(0.105, (0.012, 0, 0), "white_gloss", seg=18, rings=12, squash=0.86, tint=fur)
            with M.at((-0.066, -0.030, 0.052), (8, -18, 24)):  # the head, tucked in
                M.lathe([(0, -0.056), (0.040, -0.042), (0.052, -0.008), (0.044, 0.028), (0.022, 0.056), (0.008, 0.066), (0, 0.068)], (0, 0, 0), "white_gloss", seg=14, rot=(90, 0, 0), tint=[fur, fur, fur, fur, cream, cream, cream])
                M.ball(0.008, (0, 0.002, 0.069), "white_gloss", seg=6, rings=5, tint="#d8776a")
                for s in (-1, 1):
                    M.lathe([(0.021, -0.003), (0.023, 0.001), (0.015, 0.005), (0, 0.004)], (s * 0.036, 0.040, -0.012), "white_gloss", seg=9, rot=(70, s * 24, 0), tint=[fur, fur, "#e9b49a", "#e9b49a"])
                    M.tube([(s * 0.018, 0.022, 0.044), (s * 0.026, 0.016, 0.040), (s * 0.034, 0.020, 0.030)], 0.0022, "black_gloss", seg=4, caps=False)
            # and the tail for a blanket
            tail, fat = [], []
            for i in range(11):
                a = math.radians(-28 - i * 17)
                tail.append((0.020 + math.cos(a) * 0.098, -0.012 + math.sin(a) * 0.080, 0.058 + 0.022 * math.sin(i * 0.31)))
                fat.append(0.020 + 0.014 * math.sin(math.pi * (0.12 + i / 13)))
            M.tube(tail, fat, "white_gloss", seg=8, tint="#eab27a", smooth_path=2)
            for s in (0, 1):
                M.ball(0.014, (-0.030 + s * 0.030, -0.066, 0.092), "white_gloss", seg=7, rings=5, tint=cream)
    # for when it wakes up: a wild strawberry, as large as itself, and two nuts
    M.grow(P.berry(random.Random(3), 0.066), (x + 0.205, y + 0.160, 2.165), turn=20, lean=(8, 10), mat="white_gloss")
    for dx, dz, t in ((0.145, 0.055, 20), (0.118, 0.092, -50)):
        with M.at((x + dx, y + 0.034, 2.13 + dz), (20, 0, t)):
            M.lathe([(0, -0.034), (0.020, -0.026), (0.030, -0.004), (0.026, 0.016), (0, 0.034)], (0, 0, 0), "white_gloss", seg=9, tint=["#e0c08a", "#d9b074", "#b9793c", "#a8682f", "#8f5626"])
    M.anchor("dormouse", (x - 0.02, base + 0.2, 2.15))
    # somebody hung up a night light: a thimble on a thread, with a spark in it
    lx, ly, lz = x + 0.105, y + 0.300, 2.135
    M.tube([(lx, ly + 0.10, lz - 0.02), (lx, ly + 0.030, lz)], 0.0022, "cloth", seg=3, tint="#d9bf94", caps=False)
    M.lathe([(0.020, -0.004), (0.0185, 0.004), (0.014, 0.030), (0.010, 0.036), (0, 0.037)], (lx, ly, lz), "brass", seg=10)
    M.ball(0.0125, (lx, ly - 0.004, lz), "bulb", seg=7, rings=5)
    M.light("lamp", (lx - 0.01, ly - 0.035, lz + 0.02), watts=1.6, color="#ffb765", radius=0.015)


# ---------------------------------------------------------------- and those who were here first


def worm(line, r, tail=0.55, seed=0):
    """An earthworm, in life size: ringed from end to end, with a pale saddle a
    third of the way down. line: where its middle goes, the head first."""
    L = [Vector(p) for p in line]
    s = [0.0]
    for a, b in zip(L[:-1], L[1:]):
        s.append(s[-1] + (b - a).length)
    n, seg = round(s[-1] / 0.040), 8
    at = [Vector([float(np.interp(q, s, [p[k] for p in L])) for k in range(3)]) for q in np.linspace(0, s[-1], n + 1)]
    for _ in range(3):  # no elbows
        at = [at[0]] + [(at[i - 1] + at[i] * 2 + at[i + 1]) / 4 for i in range(1, n)] + [at[-1]]
    back, belly, band, old = (np.array(srgb(c)) for c in ("#a8604f", "#e2a68f", "#e8b08a", "#c98272"))
    vs, ts, fs = [], [], []
    for i, p in enumerate(at):
        t = i / n
        d = (at[min(i + 1, n)] - at[max(i - 1, 0)]).normalized()
        up = Vector((0, 1, 0)) if abs(d.y) < 0.9 else Vector((1, 0, 0))
        a = d.cross(up).normalized()
        up = a.cross(d).normalized()
        q = r * min(1, (0.16 + 9 * t) ** 0.6) * (1 if t < tail else 1 - 0.55 * ((t - tail) / (1 - tail)) ** 2)
        saddle = 0.25 < t < 0.335
        q *= 1.16 if saddle else 1.035 if i % 2 else 0.965
        for j in range(seg):
            b = 2 * math.pi * j / seg
            vs.append(p + (a * math.cos(b) + up * math.sin(b)) * max(q, 0.006))
            k = 0.5 + 0.5 * math.sin(b)
            c = (back + (old - back) * t) * k + belly * (1 - k)
            ts.append(tuple((band if saddle else c) * (1.0 if i % 2 or saddle else 0.80)))
    for i in range(n):
        for j in range(seg):
            k = (j + 1) % seg
            fs.append((i * seg + j, i * seg + k, (i + 1) * seg + k, (i + 1) * seg + j))
    fs += [tuple(range(seg - 1, -1, -1)), tuple(n * seg + j for j in range(seg))]
    M.mesh(vs, fs, "white_gloss", tint=ts, smooth=True, soft=True, grid=(seg, True))


def worms():
    """One on its way, and one that only wants to know who is knocking."""
    def lie_in(name, t0, t1, n=30):  # a worm's middle, on the floor of its tunnel
        q = curve(WORMS[name][0], 0.05)
        out = []
        for i in range(n + 1):
            x, y = q[int(round((t0 + (t1 - t0) * i / n) * (len(q) - 1)))]
            out.append((x, y + 0.016 * math.sin(i * 0.9), float(relief(x, y)) - (0.15 if name == "long" else 0.19) + 0.068 + 0.012 * math.sin(i * 0.55)))
        return out
    worm(lie_in("long", 0.93, 0.05), 0.050)
    x, y = WORMS["shy"][0][-1]
    worm([(x - 0.24, y + 0.145, 2.345), (x - 0.205, y + 0.085, 2.352), (x - 0.145, y + 0.045, 2.325), (x - 0.060, y + 0.020, 2.255), (x + 0.03, y + 0.0, 2.15)] + lie_in("shy", 0.80, 0.0, 12), 0.050, tail=0.9)
    M.anchor("earthworm", (x - 0.16, y + 0.08, 2.36))


def ant(at, rot=(0, 0, 0), scale=1.0, queen=False, seed=0):
    """As large as it is: longer than a digger's hand. Walks along +x."""
    red, dark = "#9a4a2e", "#3a2622"
    g = random.Random(seed)
    with M.at(at, rot, scale):
        for p, r, squash, long, c in (((0.047, 0.034, 0), 0.0185, 0.95, 1.05, dark), ((0.012, 0.032, 0), 0.0135, 1.0, 1.9, red), ((-0.045, 0.034, 0) if not queen else (-0.068, 0.038, 0), 0.0245 if not queen else 0.033, 0.92, 1.45 if not queen else 1.9, dark)):
            with M.at(p, (0, 0, 0), (long, squash, 1)):
                M.ball(r, (0, 0, 0), "white_gloss", seg=6, rings=4 if not queen else 6, tint=c)
        for s in (-1, 1):
            for k, (x0, x1) in enumerate(((0.022, 0.058), (0.010, 0.006), (0.000, -0.052))):
                lift = 0.010 if (k + (s > 0)) % 2 else 0.0
                x1 += g.uniform(-0.008, 0.008)
                M.tube([(x0, 0.030, s * 0.010), ((x0 * 2 + x1) / 3, 0.050 + lift, s * 0.034), (x1, lift, s * 0.060)], 0.0036, "white_gloss", seg=3, tint=dark, caps=False)
            M.tube([(0.058, 0.042, s * 0.008), (0.098, 0.048 + 0.012 * g.random(), s * 0.026)], 0.0034, "white_gloss", seg=3, tint=dark, caps=False)


def pupa(at, rot, scale=1.0):
    """What people call ants' eggs."""
    with M.at(at, rot, scale):
        M.lathe([(0, -0.044), (0.019, -0.024), (0.0215, 0.010), (0, 0.044)], (0, 0, 0), "white_gloss", seg=6, tint=["#e9d9b4", "#fff6e2", "#fffaf0", "#f3e6c6"])


def ants():
    """A town of its own under the lawn: a guard room, the queen, and a nursery
    with a cradle in it that somebody small ran out of."""
    g = random.Random(5)
    for n, spots in {"guard": ((-0.55, 20), (0.35, 200)), "queen": ((-0.66, -20), (0.72, 190)), "nursery": ((-0.74, 10), (0.16, 150), (0.80, 215))}.items():
        cx, fl, a, _ = CHAMBERS[n]
        for i, (q, t) in enumerate(spots):
            ant((cx + a * q, fl + 0.012, 2.10 + g.uniform(-0.03, 0.04)), (0, t, 0), g.uniform(1.25, 1.45), seed=i)
    cx, fl, a, _ = CHAMBERS["queen"]
    ant((cx + 0.13, fl + 0.014, 2.03), (0, 168, 0), 2.1, queen=True, seed=9)
    for i in range(7):
        pupa((cx - 0.20 + 0.030 * (i % 4) + g.uniform(-0.01, 0.01), fl + 0.018 + 0.020 * (i // 4), 2.06 + g.uniform(-0.03, 0.03)), (g.uniform(-30, 30), 0, 90 + g.uniform(-50, 50)), 0.55)
    # on the run, up and down the walls
    for i, (k, t) in enumerate(((0, 0.50), (1, 0.45), (2, 0.55), (3, 0.40), (4, 0.55))):
        q = curve(RUNS[k], 0.03)
        j = int(t * (len(q) - 1))
        (x, y), d = q[j], q[min(j + 1, len(q) - 1)] - q[j - 1]
        ant((x, y, on_earth(x, y) + 0.010), (90, 0, math.degrees(math.atan2(d[1], d[0])) + (180 if i % 2 else 0)), 1.25, seed=20 + i)
    # the nursery
    cx, fl, a, _ = CHAMBERS["nursery"]
    with M.at((cx - 0.13, fl + 0.024, 2.075), (-62, 0, 0)):
        with M.at((0, 0, 0), (0, 0, 78), 1.12):
            sandal_shape()
            for x, y, t in ((-0.012, -0.066, 70), (0.012, -0.090, 20), (0.002, 0.100, 84), (0.016, 0.116, 60), (-0.018, 0.120, 110)):
                pupa((x, y, 0.026), (0, 0, t), 0.82)
    for i in range(11):
        row, k = (0, i) if i < 5 else (1, i - 5) if i < 9 else (2, i - 9)
        pupa((cx + 0.16 + 0.044 * k + 0.021 * row, fl + 0.022 + 0.036 * row, 2.06 + 0.03 * (k % 2) + g.uniform(-0.01, 0.01)), (90 + g.uniform(-25, 25), g.uniform(-25, 25), 0), 1.0)
    # the door: what they have carried up, grain by grain
    dx, dz = ANTS
    heap = ((0.045, 0.004), (0.060, 0.014), (0.095, 0.042), (0.165, 0.030), (0.265, -0.012))  # how far from the hole, and how high

    def spot(b, q):
        x, z = dx + math.cos(b) * q * 1.15, min(dz + math.sin(b) * q * 0.75, 2.13)
        return x, over_rim(x, z) + float(np.interp(q, *zip(*heap))), z

    n = 11
    vs = [spot(math.tau * (k + 0.5 * (i % 2)) / n, q * (1 + 0.10 * math.sin(k * 2.3 + i))) for i, (q, _) in enumerate(heap) for k in range(n)]
    M.mesh(vs, [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(len(heap) - 1) for k in range(n)], "land_soil", tint=["#4a382a"] * n + ["#c9a474"] * (3 * n) + ["#a98a5e"] * n, smooth=True, soft=True, grid=(n, True), look=(0, 1, 0))
    M.mesh(vs[:n], [tuple(range(n))], "land_soil", tint="#1d140d", look=(0, 1, 0))  # and down there it is dark
    for i in range(30):
        x, y, z = spot(g.random() * math.tau, 0.07 + 0.20 * g.random() ** 0.8)
        r = g.uniform(0.012, 0.024)
        M.lathe([(0, -r), (r, 0), (0, r)], (x, y + 0.3 * r, z), "land_soil", seg=5, tint=g.choice(("#e0c090", "#c9a474", "#b8895c", "#f0d8ac")), rot=(g.uniform(-50, 50), g.uniform(0, 360), 0))
    for x, z, t in ((dx - 0.30, 2.03, 20), (dx + 0.34, 1.98, 200)):
        ant((x, over_rim(x, z) + 0.012, z), (0, t, 0), 1.3, seed=int(x * 100))
    M.anchor("ants", (CHAMBERS["guard"][0] + 0.4, CHAMBERS["guard"][1] - 0.2, 2.2))
    # the children have let down a light to see how they live
    x, y = 10.80, -1.44
    zl = max(cz(x, y + 0.3 * k) for k in range(4)) + 0.085
    yt = over_rim(x - 0.10, 2.12)
    storm_lantern(x, y, zl, -12, watts=12)
    M.light("lamp", (x, y + 0.15, 3.15), watts=34, color="#ffbd70", radius=0.12)  # what it looks like to them
    M.tube([(x, y + 0.105, zl), (x - 0.006, y + 0.6, zl - 0.01), (x - 0.03, yt - 0.10, 2.262), (x - 0.06, yt + 0.025, 2.165), (x - 0.10, yt + 0.045, 2.05)], 0.0042, "cloth", seg=4, tint="#e8d9b8", caps=False)
    M.tube([(x - 0.10, yt - 0.10, 2.045), (x - 0.115, yt + 0.16, 2.03)], [0.014, 0.012], "pine", seg=6)


def grub():
    """The cockchafer's child: four years in the dark for three weeks in May."""
    x, y = GRUB[0], GRUB[1] + 0.150
    n, seg = 15, 9
    white, head_, end = np.array(srgb("#f4e6c8")), "#b9682f", np.array(srgb("#b9a68c"))
    vs, ts, fs = [], [], []
    for i in range(n + 1):
        t = i / n
        a = math.radians(-58 + 262 * t)
        r = 0.054 * (0.72 + 0.50 * math.sin(math.pi * (0.10 + 0.84 * t))) * (1.05 if i % 2 else 0.94) * (1 if t < 0.97 else 0.6)
        c, out = Vector((x + math.cos(a) * 0.098, y + math.sin(a) * 0.092, 2.095)), Vector((math.cos(a), math.sin(a), 0))
        for j in range(seg):
            b = 2 * math.pi * j / seg
            vs.append(c + out * math.cos(b) * r + Vector((0, 0, math.sin(b) * r)))
            ts.append(tuple((white + (end - white) * max(0, t - 0.72) * 2.6) * (1 if i % 2 else 0.86)))
    for i in range(n):
        for j in range(seg):
            k = (j + 1) % seg
            fs.append((i * seg + j, (i + 1) * seg + j, (i + 1) * seg + k, i * seg + k))
    fs += [tuple(range(seg)), tuple(n * seg + j for j in range(seg - 1, -1, -1))]
    M.mesh(vs, fs, "white_gloss", tint=ts, smooth=True, soft=True, grid=(seg, True))
    a = math.radians(-66)
    h = Vector((x + math.cos(a) * 0.098, y + math.sin(a) * 0.092, 2.100))
    M.ball(0.036, h, "white_gloss", seg=10, rings=7, tint=head_)
    for s in (-1, 1):
        M.ball(0.006, h + Vector((-0.014 + s * 0.011, -0.006, 0.033)), "black_gloss", seg=5, rings=4)
        M.tube([h + Vector((-0.022, -0.018, s * 0.014)), h + Vector((-0.044, -0.020, s * 0.006))], [0.007, 0.002], "white_gloss", seg=4, tint="#6b3a1e")
    for k in range(3):  # six small legs it has little use for
        b = math.radians(-42 + k * 17)
        p = Vector((x + math.cos(b) * 0.058, y + math.sin(b) * 0.055, 2.115))
        for s in (0, 1):
            M.tube([p + Vector((0, 0, 0.016 * s)), p + Vector((-0.030, 0.012, 0.022 + 0.014 * s)), p + Vector((-0.048, -0.006, 0.030 + 0.016 * s))], 0.0042, "white_gloss", seg=4, tint="#cf9a5c", caps=False)


# ================================================================ round the house


def post(x, z, h, r=0.045, sink=0.25, seg=6, mat="old_timber", tint="#ffffff", lean=(0, 0)):
    """A stake in the ground. Returns its top."""
    y = Y(x, z)
    dx, dz = lean
    a, b = (x - dx * sink, y - sink, z - dz * sink), (x + dx * h, y + h, z + dz * h)
    M.tube([a, b], [r, r * 0.92], mat, seg=seg, tint=tint)
    return Vector(b)


def fence_run(line):
    """A roundpole fence: split rails leaning between pairs of stakes, bound
    with spruce withes. Not one nail, and it will outlive us."""
    line = curve(line, 0.05)
    L = np.hypot(*np.diff(line, axis=0).T).sum()
    s = np.linspace(0, L, len(line))
    at = lambda q: (float(np.interp(q, s, line[:, 0])), float(np.interp(q, s, line[:, 1])))
    grey = ["#ffffff", "#f0e6da", "#e2d8cc", "#fff0dc"]
    n = max(1, round(L / 1.10))
    for q in [L * i / n for i in range(n + 1)]:
        x, z = at(q)
        x2, z2 = at(min(q + 0.1, L))
        x1, z1 = at(max(q - 0.1, 0))
        t = Vector((x2 - x1, 0, z2 - z1)).normalized()
        m = Vector((-t.z, 0, t.x))
        for o in (-1, 1):
            post(x + m.x * 0.055 * o, z + m.z * 0.055 * o, R.uniform(1.12, 1.36), 0.026, lean=(R.uniform(-0.05, 0.05), R.uniform(-0.03, 0.03)), seg=4, tint=R.choice(grey))
        for h in (0.43, 0.80):  # the withes
            with M.at((x, Y(x, z) + h, z), (0, math.degrees(math.atan2(-t.z, t.x)), 0)):
                M.tube([(0.02, 0.03, 0.085), (-0.03, 0.0, 0.088), (0.0, -0.01, -0.088), (0.03, 0.02, -0.085), (0.02, 0.03, 0.085)], 0.0085, "old_timber", seg=3, tint="#c08a5a", caps=False)
    q = -1.35
    while q < L - 0.2:  # every rail leans on the one before
        a, b = max(q, 0.02), min(q + 2.25, L + 0.06)
        ha = 0.02 + 0.98 * (a - q) / 2.25 + R.uniform(-0.03, 0.03)
        hb = 0.02 + 0.98 * (b - q) / 2.25 + R.uniform(-0.03, 0.03)
        (xa, za), (xb, zb) = at(a), at(b)
        ya, yb = Y(xa, za) + ha, Y(xb, zb) + hb
        r = R.uniform(0.024, 0.034)
        o = R.uniform(-0.012, 0.012)
        M.tube([(xa, ya, za + o), (xb, yb, zb + o)], [r, r * 0.75], "old_timber", seg=4, tint=R.choice(grey))
        q += R.uniform(0.30, 0.42)


def fences():
    fence_run([(-13.8, -5.0), (-11.6, -4.35), (-9.7, -3.80), (-8.33, -3.58)])
    fence_run([(-6.90, -3.46), (-5.4, -3.45), (-3.6, -3.95)])
    fence_run([(3.9, -4.15), (5.6, -3.75), (7.8, -3.50), (10.4, -3.80)])
    # the gate, left ajar by someone with both arms full
    gx, gz = G.PLOTS["gate"][:2]
    y0 = Y(gx, gz)
    for x, z in ((gx - 0.62, gz - 0.03), (gx + 0.62, gz + 0.03)):
        post(x, z, 1.36, 0.058, seg=8, tint="#fff0dc", sink=0.3)
    hinge = (gx - 0.55, y0, gz - 0.02)
    with M.part("gate", origin=(hinge[0], y0 + 0.55, hinge[2])):
        with M.at((hinge[0], y0 + 0.13, hinge[2]), (0, -52, 0)):
            w = 1.02
            for i, h in enumerate((0.0, 0.20, 0.40, 0.60, 0.82)):
                M.box((w, 0.085 if i < 4 else 0.10, 0.024), (w / 2 + 0.01, h + 0.05, 0.0), "old_timber", tint=("#fff6e8", "#ece2d6")[i % 2], bevel=0.004, grain="x", vary=0)
            for x in (0.05, w - 0.03):
                M.box((0.085, 0.98, 0.026), (x, 0.44, -0.025), "old_timber", tint="#fff0dc", bevel=0.004)
            L = math.hypot(w - 0.1, 0.78)
            M.box((L, 0.075, 0.022), (w / 2, 0.45, 0.024), "old_timber", rot=(0, 0, math.degrees(math.atan2(0.78, w - 0.1))), tint="#f4eadc", bevel=0.004, grain="x")
            for h in (0.24, 0.64):
                M.box((0.30, 0.030, 0.006), (0.10, h + 0.01, 0.0385), "iron", tint="#ffffff", bevel=0.002)
            ring(0.032, 0.006, (w - 0.05, 0.66, 0.04), "iron", seg=12, thick=5, tint="#ffffff")


def lantern():
    """It is lit before it is needed, because that is the nicest part."""
    x, z = G.PLOTS["lantern"][:2]
    y = Y(x, z)
    M.box((0.115, 2.05, 0.115), (x, y + 0.80, z), "old_timber", rot=(1.0, 14, -1.6), tint="#ffe2be", bevel=0.010)
    top = y + 1.62
    hook = (x + 0.42, top - 0.01, z + 0.10)
    d = Vector((hook[0] - x, 0, hook[2] - z)).normalized()
    f = lambda u, v: (x + d.x * u, top + v, z + d.z * u)
    M.tube([f(0.03, 0.02), f(0.20, 0.035), f(0.40, 0.03), f(0.455, 0.055), f(0.44, 0.085), f(0.41, 0.07)], 0.0095, "iron", seg=6, tint="#ffffff", smooth_path=2)
    M.tube([f(0.05, -0.26), f(0.13, -0.20), f(0.20, -0.08), f(0.27, 0.025)], 0.0080, "iron", seg=6, tint="#ffffff", smooth_path=2)
    cx, cz_ = f(0.425, 0)[0], f(0.425, 0)[2]
    hang = top + 0.022
    base = hang - 0.44
    with M.part("lantern", origin=(cx, hang, cz_)):
        with M.at((cx, 0, cz_), (0, 20, 0)):
            ring(0.026, 0.0048, (0, hang - 0.024, 0), "iron", seg=12, thick=5, tint="#ffffff")
            M.lathe([(0.105, 0), (0.112, 0.008), (0.040, 0.075), (0.036, 0.095), (0.020, 0.105), (0, 0.106)], (0, base + 0.285, 0), "iron", seg=4, rot=(0, 45, 0), tint="#ffffff")
            M.box((0.150, 0.016, 0.150), (0, base + 0.014, 0), "iron", tint="#ffffff", bevel=0.004)
            M.box((0.160, 0.012, 0.160), (0, base + 0.284, 0), "iron", tint="#ffffff", bevel=0.003)
            for a in (-1, 1):
                for b in (-1, 1):
                    M.box((0.012, 0.262, 0.012), (a * 0.066, base + 0.150, b * 0.066), "iron", tint="#ffffff", bevel=0.002, skip="tb")
            for k in range(4):
                with M.at((0, base + 0.150, 0), (0, 90 * k, 0)):
                    M.quad((0.122, 0.256), (0, 0, 0.066), "glass")
                    M.box((0.122, 0.006, 0.006), (0, -0.030, 0.0675), "iron", tint="#ffffff", bevel=0, skip="lr")
            M.cyl(0.030, 0.075, (0, base + 0.060, 0), "plaster", seg=10, tint="#fff2d6", bevel=0.006)
            M.lathe([(0, -0.030), (0.0135, -0.018), (0.0170, 0.0), (0.0095, 0.030), (0, 0.056)], (0, base + 0.140, 0), "bulb", seg=8)
    M.light("lamp", (cx, base + 0.150, cz_), watts=40, color="#ffb45e", radius=0.03)
    M.anchor("lantern", (cx, base + 0.145, cz_))


# ---------------------------------------------------------------- the letterbox and the bird bath


def blue_tit(scale=1.0):
    """Turned, carved and painted: blue cap, white cheeks, yellow waistcoat.
    It stands at the origin and faces +x."""
    blue, sky, yellow, moss, white, ink = "#2f6db4", "#5f9fd6", "#f4cf3e", "#7f9a58", "#fffaf0", "#22303f"
    with M.at(scale=scale):
        # the body, back up: the front of the turned piece is its breast
        n, prof = 12, [(0, -0.078), (0.022, -0.066), (0.040, -0.034), (0.046, 0.004), (0.040, 0.040), (0.026, 0.064), (0, 0.074)]
        ring_ = [[moss if math.sin(math.tau * j / n + 0.3) > 0.45 else yellow for j in range(n)] for _ in prof]
        vs = [(r * math.cos(math.tau * j / n) * 0.94, y, r * math.sin(math.tau * j / n)) for r, y in prof for j in range(n)]
        fs = [(i * n + j, (i + 1) * n + j, (i + 1) * n + (j + 1) % n, i * n + (j + 1) % n) for i in range(len(prof) - 1) for j in range(n)]
        with M.at((0, 0.056, 0), (0, 90, 0)):
            with M.at((0, 0, 0), (58, 0, 0)):
                M.mesh(vs, fs, "white_gloss", tint=[srgb(c) for row in ring_ for c in row], smooth=True, grid=(n, True))
        M.ball(0.0355, (0.042, 0.103, 0), "white_gloss", seg=12, rings=9, tint=white)
        with M.at((0.042, 0.103, 0), (0, 0, 14)):  # the cap, and the line through the eye
            M.lathe([(0.0345, 0.0130), (0.0300, 0.0225), (0.0190, 0.0325), (0, 0.0378)], (0, 0, 0), "white_gloss", seg=12, tint=sky)
            M.lathe([(0.0364, 0.0015), (0.0372, 0.0055), (0.0360, 0.0095)], (0, 0, 0), "white_gloss", seg=12, tint=ink)
        M.ball(0.014, (0.066, 0.083, 0), "white_gloss", seg=7, rings=5, tint=ink, squash=0.8)
        M.lathe([(0.0085, 0), (0.006, 0.010), (0, 0.019)], (0.074, 0.101, 0), "white_gloss", seg=6, rot=(0, 0, -98), tint=ink)
        for s in (-1, 1):
            M.ball(0.0052, (0.064, 0.108, s * 0.0265), "black_gloss", seg=6, rings=5)
            wing = [(-0.082, 0.000), (-0.030, -0.020), (0.022, -0.012), (0.030, 0.006), (0.010, 0.020), (-0.030, 0.018)]
            with M.at((-0.014, 0.066, s * 0.041), (s * 12, 0, 22), (1, 1, s)):
                cutout(wing, 0.009, "white_gloss", bevel=0.003, tint=blue, back=False)
                M.box((0.004, 0.032, 0.002), (0.004, 0.002, 0.0055), "white_gloss", rot=(0, 0, 20), tint=white, bevel=0, skip="k")
            M.tube([(0.006, 0.018, s * 0.013), (0.008, 0.000, s * 0.014)], 0.0030, "white_gloss", seg=4, tint=ink, caps=False)
            M.tube([(-0.006, 0.0015, s * 0.014), (0.024, 0.0015, s * 0.016)], 0.0026, "white_gloss", seg=4, tint=ink, caps=False)
        M.box((0.082, 0.007, 0.026), (-0.094, 0.030, 0), "white_gloss", rot=(0, 0, 22), tint=blue, bevel=0.002)


def letterbox():
    x, z = G.PLOTS["letterbox"][:2]
    y = Y(x, z)
    M.box((0.085, 1.44, 0.085), (x, y + 0.46, z), "old_timber", rot=(0, 18, 3.0), tint="#ffe9cc", bevel=0.006)
    yellow, blue = "#f0b43c", "#2f6fae"
    with M.at((x - 0.042, y + 1.175, z + 0.06), (0, 20, 3)):
        w, h, d = 0.235, 0.150, 0.40
        n = 9
        prof = [(-w / 2, 0), (w / 2, 0)] + [(math.cos(math.pi * i / n) * w / 2, h + math.sin(math.pi * i / n) * w / 2 * 0.86) for i in range(n + 1)]
        cutout(prof, d, "white_gloss", bevel=0.008, tint=yellow)
        door = [(px * 0.86, 0.016 + py * 0.90) for px, py in prof]
        cutout(door, 0.014, "white_gloss", bevel=0.004, tint="#fff3d8", at=(0, 0, d / 2 + 0.006), back=False)
        M.box((0.125, 0.012, 0.006), (0, h + 0.052, d / 2 + 0.015), "iron", tint="#ffffff", bevel=0.001)
        M.text("HUGO", 0.074, (0, h - 0.045, d / 2 + 0.0155), "white_gloss", depth=0.005, tint=blue)
        with M.at((0.016, h + 0.083, d / 2 + 0.018), (12, 0, 11)):  # a letter that did not fit
            M.box((0.115, 0.080, 0.003), (0, 0, 0), "plaster", tint="#e9c48a", bevel=0)
            M.box((0.022, 0.026, 0.002), (0.040, 0.021, 0.0022), "plaster", tint=blue, bevel=0, skip="k")
            for q in (0.0, -0.014):
                M.box((0.050, 0.004, 0.001), (-0.010, q, 0.0020), "plaster", tint="#5b4a3a", bevel=0, skip="k")
        M.box((0.012, 0.19, 0.006), (w / 2 + 0.010, h + 0.10, 0.02), "white_gloss", tint=blue, bevel=0.001)
        M.box((0.006, 0.060, 0.085), (w / 2 + 0.010, h + 0.170, 0.055), "white_gloss", tint=blue, bevel=0.001)
        top = M.stack[-1] @ Vector((-0.012, h + w / 2 * 0.86, -0.02))
    M.anchor("letterbox", (x, y + 1.4, z + 0.2))
    # somebody is knocking, to hear whether there is anything in it
    with M.part("bird", origin=top):
        with M.at(top, (0, -20, 0)):
            blue_tit(1.28)
    M.anchor("bird", top + Vector((0, 0.12, 0)), axis=[0.342, 0, -0.94])


def cockle(r, deep, water, ribs=13):
    """Half a cockle, its hollow up, and what it holds. The ribs run from the
    hinge behind to the rim, so all of it is a fan from there. The inside and the
    outside are two sheets that meet at the edge. The shell may lean, the water
    does not."""
    lean = M.stack[-1].to_3x3()[1]
    level = lambda a, b: water - (a * lean[0] + b * lean[2]) / lean[1]
    n = 2 * ribs + 1  # a rib, a groove, a rib
    lie = [math.radians(80) * (2 * j / (n - 1) - 1) for j in range(n)]

    def at(j, t):
        """On the inside, along line j: 0 is at the hinge, 1 at the rim."""
        rib = 1 - j % 2
        far = 2 * r * math.cos(lie[j]) * t * (1 + 0.045 * rib * t**4)
        a, b = far * math.sin(lie[j]), far * math.cos(lie[j]) - r
        return a, -deep * (1 - ((a * a + b * b) / r**2) ** 1.25) + 0.05 * max(0.0, -b / r) ** 3 - 0.020 * rib * t, b * 0.94

    rows = (0.16, 0.34, 0.52, 0.68, 0.83, 0.93, 1.0)
    years = ("#dca488", "#f6dcc0", "#e2ae8c", "#fff0dc", "#d99f80", "#fbe6ce", "#eab892")  # it grew a little every summer
    for side in (1, -1):
        vs, ts = [(0, at(0, 0)[1], -r * 0.94)], [srgb("#e8c4a8")]
        for t, year in zip(rows, years):
            for j in range(n):
                a, h, b = at(j, t)
                thick = 0.016 * (1 - t**6) * (0 < j < n - 1) * (side < 0)
                vs.append((a, h - thick, b))
                ts.append(tuple(np.array(srgb(year if side < 0 else "#fff6ea")) * (1.0 - 0.20 * (j % 2 == (side < 0)))))
        fs = [(0, 1 + j, 2 + j) for j in range(n - 1)]
        fs += [(1 + i * n + j, 1 + (i + 1) * n + j, 2 + (i + 1) * n + j, 2 + i * n + j) for i in range(len(rows) - 1) for j in range(n - 1)]
        M.mesh(vs, fs, "white_gloss", tint=ts, smooth=True, soft=True, luv=None, look=(0, side, 0))
    # the water goes as far along every rib as the rib lies under it
    under = lambda a, h, b: h < level(a, b)
    wet_ = [(j, [t for t in np.linspace(0, 1, 201) if under(*at(j, t))]) for j in range(n)]
    wet_ = [(j, w[0], w[-1]) for j, w in wet_ if len(w) > 3]
    vs = [at(j, a + (b - a) * k) for j, a, b in wet_ for k in (0, 0.55, 1)]
    vs = [(a, level(a, b), b) for a, _, b in vs]
    fs = [(3 * i + k, 3 * i + k + 1, 3 * i + k + 4, 3 * i + k + 3) for i in range(len(wet_) - 1) for k in (0, 1)]
    M.mesh(vs, fs, "white_gloss", tint=["#a9cdc2", "#84b5ad", "#cfe3d6"] * len(wet_), look=(0, 1, 0))  # so clear that the shell shines through
    return level


def bird_bath():
    """A cockle from the beach on a forked stick. The water is changed on
    Saturdays. Somebody has been in it already, and lost a feather."""
    x, z = G.PLOTS["birdtable"][:2]
    y = Y(x, z)
    top = y + 1.02
    M.tube([(x + 0.03, y - 0.2, z), (x + 0.012, y + 0.35, z + 0.01), (x - 0.01, y + 0.66, z), (x, top - 0.20, z)], [0.050, 0.044, 0.040, 0.044], "old_timber", seg=8, tint="#f0d9bd", caps=False, smooth_path=2)
    for a, l, h in ((0.5, 0.25, -0.017), (2.7, 0.24, -0.003), (4.6, 0.23, 0.008)):
        M.tube([(x, top - 0.23, z), (x + math.cos(a) * 0.10, top - 0.14, z + math.sin(a) * 0.10), (x + math.cos(a) * l, top + h, z + math.sin(a) * l)], [0.030, 0.024, 0.016], "old_timber", seg=6, tint="#e6cdb0", smooth_path=2)
    M.tube([(x - 0.016, y + 0.50, z + 0.04), (x - 0.10, y + 0.60, z + 0.07), (x - 0.13, y + 0.72, z + 0.06)], [0.016, 0.011, 0.005], "old_timber", seg=5, tint="#e6cdb0", caps=False)
    o = P.Plant()  # a twig that did not notice it was cut
    o.put(P.leaf(0.20, 0.11, "#5d8a35", "#9cc055", 0.1, 0.3, 3), (x - 0.13, y + 0.72, z + 0.06), P.turn("y", -2.5) @ P.turn("z", 0.5))
    o.put(P.leaf(0.16, 0.09, "#5d8a35", "#a8c85f", 0.1, 0.3, 3), (x - 0.12, y + 0.68, z + 0.065), P.turn("y", -1.2) @ P.turn("z", 0.4))
    M.grow(o)
    with M.at((x, top + 0.10, z), (3, 24, -2)):
        level = cockle(0.34, 0.125, -0.050)
        o = P.Plant()
        o.put(P.petal(0.15, 0.042, 0.10, 0.02, "#dfe9f2", "#4f8fce", 4, 0.5, 0.0), (0.02, level(0.02, 0.13) + 0.004, 0.13), P.turn("y", 0.5))
        M.grow(o)
    M.anchor("birdtable", (x, top + 0.25, z))


# ---------------------------------------------------------------- wood for the stove


BARK = ["#ffffff", "#fff8ee", "#f4efe8"]


def log(at, r, L, rot=(0, 0, 0), seg=8):
    """A birch log along z, its sawn end toward us: bark, pale wood, a heart."""
    e = [(r, "#fff8ee"), (r * 0.93, "#6f5a4c"), (r * 0.90, "#f3cf9c"), (r * 0.50, "#e0ae72"), (0, "#b87d48")]
    with M.at(at, rot):
        with M.at((0, 0, 0), (90, 0, 0)):
            M.lathe([(r * 1.02, -L / 2), (r, L / 2 - 0.004)], (0, 0, 0), "land_birch", seg=seg, tint=R.choice(BARK))
            M.lathe([(q, L / 2 - (0.004 if i == 0 else 0)) for i, (q, _) in enumerate(e)], (0, 0, 0), "plaster", seg=seg, tint=[c for _, c in e])


def split_log(at, r, L, rot=(0, 0, 0)):
    """A quarter of a log: bark on the round, pale wood on the two clean faces."""
    n = 4
    arc = [(math.cos(math.radians(-45 + 90 * i / n)) * r, math.sin(math.radians(-45 + 90 * i / n)) * r) for i in range(n + 1)]
    ring_ = [(-r * 0.12, 0)] + arc
    m = len(ring_)
    vs = [(a - r * 0.45, b, s * L / 2) for s in (-1, 1) for a, b in ring_]
    with M.at(at, rot):
        M.mesh(vs, [(i, i + 1, m + i + 1, m + i) for i in range(1, m - 1)], "land_birch", tint="#ffffff", grain="z")
        M.mesh(vs, [(0, 1, m + 1, m), (m - 1, 0, m, 2 * m - 1), tuple(range(m, 2 * m)), tuple(range(m - 1, -1, -1))], "pine", tint="#ffe2b8", grain="z")


def woodpile():
    """Stacked by a person with a system, and given a roof."""
    x0, z0 = G.PLOTS["woodpile"][:2]
    y = Y(x0, z0) - 0.03
    with M.at((x0 - 0.16, y, z0), (0, -7, 0)):
        W = 1.14
        for sx in (-1, 1):
            for q in (-1, 1):
                M.tube([(sx * (W / 2 + 0.05), -0.2, q * 0.13), (sx * (W / 2 + 0.05) + sx * 0.03, 0.86 + 0.05 * q, q * 0.13)], [0.030, 0.026], "old_timber", seg=6, tint="#fff0dc")
        for q in (-1, 1):
            M.tube([(-W / 2 - 0.12, 0.035, q * 0.13), (W / 2 + 0.12, 0.035, q * 0.13)], 0.040, "old_timber", seg=5, tint="#e8dccb")
        # logs settle into the gaps of the row below
        tops = np.full(60, 0.075)
        xs = np.linspace(-W / 2, W / 2, 60)
        for _ in range(38):
            r = R.uniform(0.056, 0.094)
            best = None
            for k in range(16):
                c = R.uniform(-W / 2 + r, W / 2 - r)
                m = np.abs(xs - c) < r
                yc = float((tops[m] + np.sqrt(np.maximum(r * r - (xs[m] - c) ** 2, 0))).max())
                if best is None or yc < best[0]:
                    best = (yc, c, m)
            yc, c, m = best
            if yc + r > 0.74:
                continue
            tops[m] = np.maximum(tops[m], yc + np.sqrt(np.maximum(r * r - (xs[m] - c) ** 2, 0)))
            dz = R.uniform(-0.025, 0.030)
            if R.random() < 0.70:
                log((c, yc, dz), r, 0.42, (0, R.gauss(0, 1.5), R.random() * 360), seg=7)
            else:
                split_log((c, yc, dz), r * 1.22, 0.42, (0, 0, R.choice((90, 200, -30, 60))))
        for i, (q, t) in enumerate(((-0.155, "#e8dccb"), (0.0, "#fff0dc"), (0.155, "#d8ccbc"))):  # three boards for a roof
            M.box((W + 0.36, 0.022, 0.168), (0.02 * (i - 1), 0.835 - 0.055 * (i - 1), q), "old_timber", rot=(17, 0, R.gauss(0, 0.8)), tint=t, bevel=0.004, grain="x")
    # the block, with the axe in it, and what was meant to be finished today
    bx, bz = x0 + 0.72, z0 + 0.16
    yb = Y(bx, bz)
    M.lathe([(0.165, -0.05), (0.150, 0.06), (0.146, 0.285), (0.140, 0.295), (0.120, 0.297), (0.05, 0.296), (0, 0.296)], (bx, yb, bz), "old_timber", seg=12, tint=["#d8c8b4"] * 3 + ["#e8c898", "#f0d2a0", "#dcb47c", "#c89860"])
    with M.at((bx - 0.02, yb + 0.35, bz + 0.01), (8, 34, 24)):
        cutout([(-0.085, -0.075), (-0.010, -0.024), (0.045, -0.024), (0.045, 0.022), (-0.010, 0.024), (-0.085, 0.050)], 0.020, "tin", bevel=0.007, tint="#dfe3e6", rot=(0, 0, 78))
        M.tube([(-0.02, 0.012, 0), (0.16, 0.055, 0), (0.31, 0.050, 0.004), (0.43, 0.075, 0)], [0.013, 0.012, 0.012, 0.015], "pine", seg=6, tint="#ffd9a8", smooth_path=2)
    for dx, dz, t, ti in ((-0.26, 0.20, 25, 8), (0.20, 0.13, -40, 5)):
        split_log((bx + dx, Y(bx + dx, bz + dz) + 0.030, bz + dz), 0.085, 0.34, (ti, t, R.uniform(-40, 40)))
    M.anchor("woodpile", (x0, y + 0.9, z0))


# ---------------------------------------------------------------- small company


HILL = (8.57, 0.92)  # between the tent and the place where the soapbox car comes to a stop


def hare():
    """It has found the molehill, and a stone to see over the grass from. Now it
    is waiting for an explanation."""
    x, z = G.PLOTS["hare"][0] + 0.18, G.PLOTS["hare"][1] - 0.10
    y = pebble(x + 0.01, z, 0.310, 8, "#f6f2ec", squash=0.74, sink=0.10, seg=16, flat=True) - 0.014
    brown, pale, dark = "#b98655", "#f2e0c2", "#6e4a2e"
    with M.part("hare", origin=(x, y, z)):
        with M.at((x, y, z), (0, 160, 0), 1.35):
            M.lathe([(0, -0.13), (0.060, -0.115), (0.090, -0.05), (0.088, 0.02), (0.066, 0.09), (0.040, 0.125), (0, 0.135)], (-0.02, 0.115, 0), "white_gloss", seg=12, rot=(0, 0, -52), tint=[brown, brown, brown, brown, brown, pale, pale])
            M.ball(0.074, (-0.075, 0.082, 0), "white_gloss", seg=12, rings=8, squash=1.0, tint=brown)
            M.lathe([(0, -0.052), (0.036, -0.036), (0.046, -0.004), (0.036, 0.032), (0.020, 0.052), (0, 0.058)], (0.092, 0.236, 0), "white_gloss", seg=11, rot=(0, 0, -78), tint=[brown, brown, brown, brown, pale, pale])
            for s in (-1, 1):
                ear = [(0, 0), (0.012, 0.018), (0.015, 0.060), (0.010, 0.108), (0, 0.128), (-0.010, 0.108), (-0.014, 0.060), (-0.011, 0.018)]
                with M.at((0.066, 0.262, s * 0.018), (s * 9, s * 58, 14)):
                    cutout(ear, 0.012, "white_gloss", bevel=0.004, tint=brown)
                    M.mesh([(q * 0.55, 0.012 + w * 0.80, 0.0065) for q, w in ear], [tuple(range(8))], "white_gloss", tint="#e8b4a4")
                    M.lathe([(0.009, 0), (0.006, 0.010), (0, 0.014)], (0, 0.118, 0), "white_gloss", seg=6, tint="#2c2a2c")
                M.ball(0.0075, (0.108, 0.250, s * 0.0335), "black_gloss", seg=6, rings=5)
                M.tube([(0.058, 0.130, s * 0.034), (0.072, 0.060, s * 0.036), (0.082, 0.010, s * 0.034)], [0.022, 0.016, 0.014], "white_gloss", seg=7, tint=[brown] * 14 + [pale] * 7)
                M.ball(0.030, (-0.020, 0.022, s * 0.058), "white_gloss", seg=8, rings=6, squash=0.62, tint=brown)
            M.ball(0.026, (-0.148, 0.075, 0), "white_gloss", seg=8, rings=6, tint="#fff8ea")
            M.ball(0.008, (0.149, 0.228, 0), "white_gloss", seg=6, rings=5, tint=dark)
    M.anchor("hare", (x, y + 0.32, z))


def molehill():
    """What the neighbours see of him: this evening's earth, still damp."""
    x, z = HILL
    dark = ("#7b6350", "#6a5444", "#8c725c")

    def spot(a, q):  # q 0..1 on the heap, more is beside it
        px, pz = x + math.cos(a) * q * 0.35, z + math.sin(a) * q * 0.30
        up = max(0.0, 1 - q * q)
        return px, Y(px, pz) + 0.40 * up + 0.050 * mnoise((px * 8, pz * 8, 2)) * min(1, up * 3), pz

    seg, vs, ts = 16, [], []
    for q in (1.16, 0.98, 0.78, 0.56, 0.30):
        for j in range(seg):
            px, py, pz = spot(6.2832 * (j + 0.5 * (q < 0.9)) / seg, q * (1 + 0.10 * math.sin(j * 2.1)))
            vs.append((px, py - (0.03 if q > 1.1 else 0), pz))
            ts.append(tuple(np.array(srgb(dark[0])) * (0.95 + 0.35 * mnoise((px * 14, pz * 14, 6)))))
    vs.append(spot(0, 0))
    ts.append(srgb(dark[1]))
    k = len(vs) // seg
    M.mesh(vs, [(i * seg + j, (i + 1) * seg + j, (i + 1) * seg + (j + 1) % seg, i * seg + (j + 1) % seg) for i in range(k - 1) for j in range(seg)] + [((k - 1) * seg + j, len(vs) - 1, (k - 1) * seg + (j + 1) % seg) for j in range(seg)],
           "land_soil", tint=ts, smooth=True, soft=True, grid=(seg, True), look=(0, 1, 0))
    for i in range(24):
        a, q = R.random() * 6.283, R.random() ** 0.7 * 1.02 if i < 16 else R.uniform(1.12, 1.9)
        px, py, pz = spot(a, q)
        if px > 8.30:
            clod(px, py, pz, R.uniform(0.035, 0.078) * (1.1 - 0.5 * min(q, 1.3)), R.choice(dark))


def clod(x, y, z, r, tint, mat="land_soil"):
    """A crumb of earth lying on y."""
    with M.at((x, y + 0.12 * r, z), (R.uniform(-60, 60), R.uniform(0, 360), 0)):
        M.lathe([(0, -0.6 * r), (r, -0.25 * r), (r * R.uniform(0.6, 0.9), 0.45 * r), (0, 0.62 * r)], (0, 0, 0), mat, seg=5, tint=tint)


def strewn():
    """What lies about on bare ground: a few pebbles the size of a footstool,
    grit, and crumbs along the edge of what has been dug."""
    for x, z, r, t, c, low in ((-3.98, 0.42, 0.29, -30, "#ffe9e0", 0.27), (-4.72, -0.62, 0.36, 40, "#e8e6e6", 0.24), (-5.62, -1.70, 0.30, 10, "#ffffff", 0.26), (-6.72, -2.72, 0.38, 0, "#ffe9e0", 0.24), (3.24, 0.82, 0.28, -15, "#e8e6e6", 0.28),  # to step on, from the gate to the door
                                (-3.04, 0.58, 0.085, 70, "#ffdccf", 0.42), (-4.16, 1.84, 0.105, 10, "#ffe9e0", 0.42), (3.90, 1.90, 0.095, 40, "#e8e6e6", 0.42), (6.02, 1.56, 0.085, 15, "#ffdccf", 0.42), (9.18, 1.86, 0.155, -20, "#f6f2ec", 0.42), (9.42, 1.60, 0.075, 60, "#ffe9e0", 0.42), (3.15, -1.5, 0.16, 10, "#ffe9e0", 0.42)):
        pebble(x, z, r, t, c, "stone" if r > 0.1 else "land_rock", squash=low, seg=14 if r > 0.2 else 12, flat=r > 0.2)
    n = 0
    while n < 42:  # grit
        x, z = R.uniform(-13, 13), R.uniform(-1.0, 2.04)
        if abs(x) < 2.95 or (6.1 < x < 8.3 and z < 1.2) or float(turf_edge(x, z)) < 0.12 or float(dark_edge(x, z)) > 0:
            continue
        r = R.uniform(0.016, 0.040)
        pebble(x, z, r, R.uniform(0, 360), R.choice(ROCK), "land_rock", squash=0.6, seg=6, sink=0.2)
        n += 1
    q = border(dark_edge, (-10.4, 5.9, -0.3, 2.06), 0.05, 0.16)
    for x, z in q[turf_edge(q[:, 0], q[:, 1]) > 0.0].tolist():
        if R.random() < 0.55:
            px, pz = x + R.gauss(0, 0.06), min(z + R.gauss(0, 0.06), 2.05)
            clod(px, Y(px, pz), pz, R.uniform(0.018, 0.045), R.choice(("#9a7c5e", "#a88a69", "#86694f")))
    for _ in range(20):  # and where the patch is cut, it crumbles
        x = R.uniform(-10.0, -7.05)
        z = R.uniform(2.0, 2.15)
        clod(x, over_rim(x, z), z, R.uniform(0.018, 0.046), R.choice(("#9a7c5e", "#a88a69", "#86694f")))


# ================================================================ under the spout
#
# The sitting room is full of sea, and what it has too much of runs out through
# a spout at x 4.4, y 2.945. Somebody has put a washtub there. Then the children
# came by.

TUB = (4.87, 0.99)
RIM_R, DEEP, WATER = 0.655, 0.47, 0.405  # its rim, how high it is, how high the water stands in it
STAND = float(G.height(*TUB)) + 0.20  # it stands on two beams, clear of the grass
WHEEL = (4.985, STAND + 0.80, 0.80)  # the axle
WHEEL_R = 0.45


def fall(y):
    """Where the falling water is at this height: its x, and how wide it is."""
    t = math.sqrt(max(0.0, 2.945 - y) / 4.905)
    return 4.4 + 0.3 * t, 0.40 * (1 - 0.54 * min(1.0, (2.945 - y) / 2.945))


def tub():
    """Zinc, dented, and older than the house. It has washed four generations
    and a dog."""
    x, z = TUB
    y = STAND
    for q, t in ((-0.34, "#f0dfc8"), (0.30, "#ffe9cc")):
        M.box((1.16, 0.145, 0.150), (x + 0.03 * q, y - 0.0725, z + q), "old_timber", rot=(0, 3 * q, 0), tint=t, bevel=0.010, grain="x")
        for s in (-1, 1):  # a brick under each end
            M.box((0.24, 0.085, 0.125), (x + s * 0.44, y - 0.182, z + q), "plaster", rot=(0, 90 + R.gauss(0, 7), 0), tint=R.choice(("#b8735a", "#c68a6c", "#a9654f")), bevel=0)
    seg = 30
    outer = [(0.560, 0.0), (0.575, 0.018), (0.602, 0.150), (0.616, 0.160), (0.616, 0.176), (0.607, 0.186), (0.630, 0.310), (0.643, 0.320), (0.643, 0.336), (0.634, 0.346), (0.646, 0.440), (0.664, 0.452), (0.668, 0.466), (0.658, 0.476), (0.646, 0.468)]
    inner = [(0.637, 0.445), (0.615, 0.330), (0.590, 0.165), (0.566, 0.055), (0.0, 0.050)]
    dents = ((2.10, 0.26, 0.24, 0.10, 0.060), (1.25, 0.13, 0.20, 0.09, 0.045), (0.45, 0.34, 0.16, 0.10, 0.038), (5.3, 0.30, 0.3, 0.12, 0.05), (2.75, 0.42, 0.20, 0.07, 0.026))  # where round it, how high, how large, how deep

    def dent(a, h):
        return sum(k * math.exp(-((((a - b + math.pi) % math.tau - math.pi) / w) ** 2) - ((h - m) / e) ** 2) for b, m, w, e, k in dents)

    def skin(rows):
        vs, ts = [], []
        for i, (r, h) in enumerate(rows):
            for j in range(seg):
                a = math.tau * j / seg
                # there are few rows inside: pushed in a little further there, it never comes out through the outside
                q = r - dent(a, h) * (r > 0.1) * (1.0 if i < len(outer) else 1.6) + 0.006 * math.sin(a * 2 + 1)
                vs.append((x + math.cos(a) * q, y + h, z + math.sin(a) * q))
                low = 1 - float(smooth(0.0, 0.16, h))
                n = 0.90 + 0.10 * mnoise((math.cos(a) * 2.2, h * 5, math.sin(a) * 2.2))
                ts.append(tuple(np.clip(mixed(srgb("#f4f7f8"), srgb("#a89478"), np.array(0.55 * low)) * n, 0, 1)))  # earth has splashed up on it
        fs = [(i * seg + j, (i + 1) * seg + j, (i + 1) * seg + (j + 1) % seg, i * seg + (j + 1) % seg) for i in range(len(rows) - 1) for j in range(seg)]
        M.mesh(vs, fs, "tin", tint=ts, smooth=True, grid=(seg, True))

    skin(outer + inner)
    for s in (-1, 1):  # two ears to carry it by
        with M.at((x + s * 0.641, y + 0.375, z), (0, 90 - 90 * s, 0)):
            M.box((0.012, 0.050, 0.150), (0.002, 0, 0), "tin", bevel=0.003, tint="#dfe4e6")
            M.tube([(0.010, 0.006, -0.055), (0.030, 0.000, -0.064), (0.046, -0.050, -0.055), (0.046, -0.058, 0.055), (0.030, 0.000, 0.064), (0.010, 0.006, 0.055)], 0.0085, "tin", seg=6, smooth_path=2, tint="#e6eaec")
    # the water: a little of the pond, a little of the sky
    rows, vs, ts = (0.0, 0.26, 0.47, 0.626), [], []
    for q in rows:
        for j in range(seg if q else 1):
            a = math.tau * j / seg
            r = q - 1.6 * dent(a, WATER) * (q > 0.6)
            vs.append((x + math.cos(a) * r, y + WATER, z + math.sin(a) * r))
            ts.append(tuple(mixed(srgb("#c6dccb"), srgb("#ffffff"), np.array(q / 0.63))))
    fs = [(0, 1 + (j + 1) % seg, 1 + j) for j in range(seg)]
    fs += [(1 + i * seg + j, 1 + i * seg + (j + 1) % seg, 1 + (i + 1) * seg + (j + 1) % seg, 1 + (i + 1) * seg + j) for i in range(len(rows) - 2) for j in range(seg)]
    M.mesh(vs, fs, "land_water", tint=ts, smooth=True, look=(0, 1, 0))
    M.anchor("pool", (x, y + WATER + 0.002, z), rx=0.60, rz=0.60)
    for a, q, t in ((2.3, 0.50, 20), (2.0, 0.40, 80), (0.05, 0.50, 140)):  # what has blown in
        px, pz = x + math.cos(a) * q, z + math.sin(a) * q
        M.grow(P.leaf(0.085, 0.050, "#8a9a45", "#cfc46a", 0.05, 0.05, 3), (px, y + WATER + 0.004, pz), turn=t)


def spoon(a, r0, r1, tint, wide=0.082):
    """A wooden spoon whose handle is in the hub: it points away at the angle a,
    and its hollow looks back the way the wheel has come from."""
    with M.at((0, 0, 0), (0, 0, math.degrees(a))):
        M.tube([(r0, 0, 0), ((r0 + r1) / 2, 0.006, 0), (r1 - 0.145, 0.0, 0)], [0.0125, 0.0115, 0.0135], "pine", seg=6, tint=tint, caps=False)
        long, seg, rings = 0.078, 10, 3
        for side in (1, -1):  # its back, and its hollow
            vs, k = [], 1.0 if side > 0 else 0.86
            for i in range(rings + 1):
                q = math.pi / 2 * i / rings
                for j in range(seg if i < rings else 1):
                    b = math.tau * j / seg
                    vs.append((r1 - 0.078 + math.cos(b) * math.cos(q) * long * k, math.sin(q) * 0.046 * k + (0.0015 if side < 0 else 0), math.sin(b) * math.cos(q) * wide * k))
            fs = [(i * seg + j, rings * seg, i * seg + (j + 1) % seg) if i == rings - 1 else (i * seg + j, (i + 1) * seg + j, (i + 1) * seg + (j + 1) % seg, i * seg + (j + 1) % seg) for i in range(rings) for j in range(seg)]
            M.mesh(vs, fs if side > 0 else [f[::-1] for f in fs], "pine", tint=tint if side > 0 else "#f0cd9c", smooth=True, luv=None)
        ring_ = [(r1 - 0.078 + math.cos(math.tau * j / seg) * long * k, 0.0008 * (k < 1), math.sin(math.tau * j / seg) * wide * k) for k in (1.0, 0.86) for j in range(seg)]
        M.mesh(ring_, [(j, (j + 1) % seg, seg + (j + 1) % seg, seg + j) for j in range(seg)], "pine", tint=tint, look=None)


def water_wheel():
    """Eight wooden spoons, a cotton reel and a whole afternoon. The sea comes
    down on the left of it and off it goes."""
    gx, gz = TUB
    y0, (wx, wy, wz) = STAND, WHEEL
    # two boards across the tub, and a pair of sticks on each, tied at the top
    for z, dx, t in ((wz - 0.25, 0.01, "#e8cda6"), (wz + 0.25, -0.02, "#f4dcb6")):
        half = math.sqrt(max(0.05, RIM_R**2 - (z - gz) ** 2)) + 0.10
        M.box((2 * half, 0.024, 0.088), (gx + dx, y0 + DEEP + 0.016, z), "raw_timber", rot=(0, R.gauss(0, 1.2), R.gauss(0, 0.5)), tint=t, bevel=0.004, grain="x")
        s = 1 if z > wz else -1
        for q in (-1, 1):
            a = Vector((wx + q * 0.235, y0 + DEEP + 0.020, z + s * 0.006 * q))
            b = Vector((wx, wy - 0.020, z + s * 0.006 * q))
            M.tube([a, b + (b - a).normalized() * 0.085], [0.0175, 0.0150], "old_timber", seg=6, tint="#f0d3b0")
            M.ball(0.020, a + Vector((0, 0.004, 0)), "cloth", seg=6, rings=4, tint="#e8c24a", squash=0.7)  # string holds the foot
        for k in range(2):
            ring(0.029, 0.0062, (wx, wy - 0.044 + k * 0.012, z), "cloth", tint="#e8c24a", seg=9, thick=4, rot=(84, 0, k * 22 - 20), squash=1.15)
        M.tube([(wx - 0.012, wy - 0.040, z + s * 0.026), (wx - 0.030, wy - 0.085, z + s * 0.034), (wx - 0.022, wy - 0.125, z + s * 0.036)], 0.0036, "cloth", seg=4, tint="#e8c24a", caps=False)
    with M.part("wheel", origin=(wx, wy, wz)):
        with M.at((wx, wy, wz)):
            M.cyl(0.0125, 0.64, (0, 0, 0), "pine", seg=8, rot=(90, 0, 0), tint="#ffe2b8")
            reel = [(0.012, -0.125), (0.082, -0.125), (0.084, -0.110), (0.050, -0.082), (0.050, 0.082), (0.084, 0.110), (0.082, 0.125), (0.012, 0.125)]
            M.lathe(reel, (0, 0, 0), "pine", seg=16, rot=(90, 0, 0), tint="#f0c890")
            M.lathe([(0.052, -0.072), (0.060, -0.060), (0.0605, 0.060), (0.052, 0.072)], (0, 0, 0), "cloth", seg=16, rot=(90, 0, 0), tint="#3f86bd")  # there is thread left on it
            for k in range(8):
                spoon(math.radians(45 * k + 12), 0.052, WHEEL_R, ("#f3d3a4", "#e6bd86", "#f7dcb4", "#dcae78")[k % 4])
            ring(0.262, 0.0080, (0, 0, 0.014), "old_timber", seg=26, thick=4, tint="#f0c494")  # a willow twig keeps them apart
            for k in range(8):
                a = math.radians(45 * k + 12)
                M.ball(0.019, (math.cos(a) * 0.262, math.sin(a) * 0.262, 0), "cloth", seg=5, rings=4, tint="#e8c24a")
            # one of them has a red dot, so that one can count how often it goes round
            a = math.radians(45 * 1 + 12)
            M.ball(0.017, (math.cos(a) * (WHEEL_R - 0.078) - math.sin(a) * 0.046, math.sin(a) * (WHEEL_R - 0.078) + math.cos(a) * 0.046, 0), "white_gloss", seg=7, rings=5, tint="#f0704e", squash=0.8)
    M.anchor("wheel", (wx, wy, wz), axis=[0, 0, 1], r=WHEEL_R)
    # where the sheet of water meets the rim
    y = wy
    while math.hypot(fall(y)[0] - wx, y - wy) < WHEEL_R - 0.02:
        y += 0.005
    M.anchor("splash", (round(fall(y)[0], 4), round(y, 4), 0.80))


def duck():
    """Painted, and proud of it. It has the water between the boat and her feet
    to itself: as far as r goes it can turn and drift and touches nobody."""
    x, z = TUB[0] + 0.140, TUB[1] + 0.380
    y = STAND + WATER
    yellow, blue, orange = "#f6c63c", "#3f86bd", "#ee8a35"
    with M.part("duck", origin=(x, y, z)):
        with M.at((x, y, z), (0, -170, 0), 0.9):
            # the body: a boat of a bird, its tail in the air
            rows, seg = 9, 12
            vs, ts = [], []
            for i in range(rows):
                t = i / (rows - 1)
                px = -0.150 + 0.262 * t
                w = 0.074 * math.sin(math.pi * (0.06 + 0.88 * t**0.85)) ** 0.75
                mid = 0.016 + 0.072 * (1 - t) ** 3.2 + 0.010 * t
                for j in range(seg):
                    a = math.tau * j / seg
                    vs.append((px, mid + math.sin(a) * w * (0.78 if math.sin(a) < 0 else 0.84), math.cos(a) * w))
                    ts.append(srgb(yellow))
            n = len(vs)
            vs += [(-0.168, 0.106, 0), (0.118, 0.026, 0)]
            ts += [srgb("#ffe9a8"), srgb(yellow)]
            fs = [(i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j) for i in range(rows - 1) for j in range(seg)]
            fs += [(n, (j + 1) % seg, j) for j in range(seg)] + [(n + 1, (rows - 1) * seg + j, (rows - 1) * seg + (j + 1) % seg) for j in range(seg)]
            M.mesh(vs, fs, "white_gloss", tint=ts, smooth=True)
            M.lathe([(0.046, 0), (0.036, 0.030), (0.032, 0.050)], (0.066, 0.056, 0), "white_gloss", seg=10, rot=(0, 0, -12), tint=yellow)
            M.lathe([(0.0395, -0.004), (0.0400, 0.006), (0.0365, 0.014)], (0.069, 0.077, 0), "white_gloss", seg=10, rot=(0, 0, -12), tint="#fff6e0")  # its collar
            M.ball(0.050, (0.084, 0.142, 0), "white_gloss", seg=13, rings=9, tint=yellow)
            M.lathe([(0.0230, 0), (0.0185, 0.018), (0.0165, 0.032), (0, 0.040)], (0.124, 0.134, 0), "white_gloss", seg=9, rot=(0, 0, -94), tint=orange)
            for s in (-1, 1):
                M.ball(0.0075, (0.113, 0.157, s * 0.033), "black_gloss", seg=6, rings=5)
                wing = [(-0.090, 0.028), (-0.060, -0.006), (-0.010, -0.022), (0.034, -0.012), (0.044, 0.010), (0.020, 0.028), (-0.030, 0.026)]
                with M.at((-0.020, 0.040, s * 0.068), (s * -6, s * 4, 0), (1, 1, s)):
                    cutout(wing, 0.012, "white_gloss", bevel=0.004, tint=blue, back=False)
                    for k in range(3):
                        M.tube([(-0.066 + k * 0.022, 0.014 - 0.004 * k, 0.0072), (-0.044 + k * 0.022, 0.000 - 0.004 * k, 0.0072)], 0.0022, "white_gloss", seg=3, tint="#fff6e0", caps=False)
    M.anchor("duck", (x, y, z), r=0.07)


def bather():
    """She was told to wash her feet before bed. Nobody said how long it takes."""
    seat = (TUB[0] + 0.515, STAND + DEEP + 0.028, WHEEL[2] + 0.25)
    pink, white, blue = "#f0899a", "#fff3e0", "#3f78b8"
    s = 0.72
    pegs.sitting(M, seat, turn=-38, scale=s, body=(pink, white, blue), lean=2, tilt=4, knees=10, shoes="#ffe0bc")
    with M.at(seat, (4, -38, 2), s):
        pegs.head(M, (0, 0.585, 0.012), turn=-10, tilt=9, hair="bun", tint="#8a5230")
        pegs.arm(M, (-0.125, 0.29, 0.03), (-0.165, 0.10, 0.17), tint=pink, bend=(-0.185, 0.19, 0.07))
        pegs.arm(M, (0.125, 0.29, 0.03), (0.155, 0.085, 0.13), tint=pink, bend=(0.19, 0.18, 0.05))
    # she climbed up by a stump, and there her shoes wait, side by side, as they were taught
    sx, sz = 5.57, 1.47
    log((sx, Y(sx, sz) + 0.13, sz), 0.118, 0.34, (-90, 0, 0), seg=10)
    for k, (dx, t) in enumerate(((-0.05, 12), (0.05, -6))):
        with M.at((sx + dx, Y(sx, sz) + 0.301, sz - 0.02 + 0.015 * k), (0, t, 0)):
            M.lathe([(0, 0), (0.030, 0), (0.033, 0.010), (0.030, 0.030), (0.024, 0.032), (0.020, 0.012), (0, 0.010)], (0, 0, 0), "white_gloss", seg=10, tint=["#6b4226", "#6b4226", "#e8b23c", "#e8b23c", "#e8b23c", "#8a5a34", "#8a5a34"])
            M.ball(0.030, (0, 0.017, 0.038), "white_gloss", seg=10, rings=7, squash=0.62, tint="#e8b23c")


def watering_can():
    """Enamel, with a chip for every summer."""
    x, z = 5.74, 0.90
    y = Y(x, z) - 0.004
    sky, white = "#6fb0d6", "#fff8ec"
    with M.at((x, y, z), (0, -28, 0)):
        M.lathe([(0, 0), (0.108, 0), (0.113, 0.006), (0.113, 0.014), (0.109, 0.020), (0.104, 0.150), (0.100, 0.192), (0.104, 0.198), (0.102, 0.204), (0.094, 0.200), (0.096, 0.150), (0, 0.140)], (0, 0, 0), "white_gloss", seg=20, tint=[white, white, "#2f5f8f", "#2f5f8f", sky, sky, sky, "#2f5f8f", "#2f5f8f", white, white, "#2a3a34"])
        M.tube([(0.095, 0.045, 0), (0.150, 0.075, 0), (0.205, 0.160, 0), (0.262, 0.238, 0)], [0.026, 0.021, 0.016, 0.0145], "white_gloss", seg=8, tint=sky, smooth_path=3)
        M.lathe([(0.014, 0), (0.040, 0.036), (0.042, 0.040), (0, 0.047)], (0.258, 0.232, 0), "white_gloss", seg=14, rot=(0, 0, -40), tint=[sky, sky, "#2f5f8f", white])
        for k in range(7):
            a = k * 1.047 if k else 0
            q = 0.024 if k else 0
            with M.at((0.258, 0.232, 0), (0, 0, -40)):
                M.ball(0.0034, (math.cos(a) * q, 0.0465 - 0.10 * q, math.sin(a) * q), "black_gloss", seg=5, rings=3, squash=0.4)
        M.tube([(-0.104, 0.165, 0), (-0.168, 0.168, 0), (-0.176, 0.090, 0), (-0.109, 0.040, 0)], 0.0105, "white_gloss", seg=7, tint=sky, smooth_path=4)
        M.tube([(-0.070, 0.200, 0), (-0.055, 0.285, 0), (0.030, 0.300, 0), (0.088, 0.200, 0)], 0.0105, "white_gloss", seg=7, tint=sky, smooth_path=4)
        for a, h, q in ((0.9, 0.055, 0.015), (1.9, 0.120, 0.010), (2.4, 0.030, 0.012), (1.35, 0.165, 0.008)):  # the chips
            r = 0.1085 - 0.03 * h
            with M.at((math.cos(a) * r, h, math.sin(a) * r), (0, 90 - math.degrees(a), 0)):
                M.mesh([(math.cos(k * 1.047) * q * (1 + 0.3 * (k % 2)), math.sin(k * 1.047) * q, 0.0016) for k in range(6)], [tuple(range(6))], "iron", tint="#8a6a58")


def puddle():
    """What the tub could not hold. The sky is in it."""
    for cx, cz_, rx, rz, seed in ((4.24, 1.60, 0.42, 0.20, 3), (3.74, 1.42, 0.12, 0.07, 8)):
        n, vs = 24, [(cx, Y(cx, cz_) + 0.006, cz_)]
        for q in (0.6, 1.0):
            for i in range(n):
                a = math.tau * i / n
                k = q * (1 + 0.34 * mnoise((math.cos(a) * 1.5, math.sin(a) * 1.5, seed)) + 0.12 * mnoise((math.cos(a) * 4, math.sin(a) * 4, seed)))
                px, pz = cx + math.cos(a) * rx * k, cz_ + math.sin(a) * rz * k
                vs.append((px, Y(px, pz) + (0.006 if q < 1 else -0.001), pz))
        fs = [(0, 1 + (i + 1) % n, 1 + i) for i in range(n)] + [(1 + i, 1 + (i + 1) % n, 1 + n + (i + 1) % n, 1 + n + i) for i in range(n)]
        M.mesh(vs, fs, "land_water", tint=["#c9b9a2"] * (1 + n) + ["#7a6247"] * n, smooth=True, look=(0, 1, 0))


def bark_boat():
    """Pine bark, a stick and a piece of a shirt. It has been to the other side
    and back."""
    x, z = TUB[0] - 0.27, TUB[1] + 0.335
    with M.at((x, STAND + WATER, z), (3, 14, -2)):
        # from above: a point in front, blunt behind. Three times: below, along the edge, and on deck
        line = [(0.215, 0), (0.150, 0.042), (0.060, 0.070), (-0.060, 0.076), (-0.150, 0.062), (-0.185, 0.040)]
        line += [(a, -b) for a, b in line[:0:-1]]
        n, rows = len(line), ((0.74, -0.030), (1.0, 0.020), (0.97, 0.048), (0.84, 0.052))
        vs = [(a * k * (1 + 0.03 * mnoise((a * 30, b * 30, i))), y + 0.10 * max(0, a) ** 2, b * k) for i, (k, y) in enumerate(rows) for a, b in line]
        fs = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(3) for j in range(n)] + [tuple(range(3 * n, 4 * n))]
        M.mesh(vs, [f[::-1] for f in fs[:-1]] + [fs[-1][::-1]], "old_timber", tint="#d08a5a", look=None)
        M.tube([(0.030, 0.045, 0), (0.034, 0.250, 0), (0.030, 0.455, 0.004)], [0.0085, 0.0075, 0.0055], "pine", seg=5, tint="#f0cf9c")
        # the wind comes over the house
        sail = lambda s, t: (0.036 + 0.052 * math.sin(math.pi * s) * (0.6 + 0.4 * t), 0.120 + 0.275 * t, (s - 0.5) * (0.27 - 0.05 * t))
        with M.at((0, 0, 0), (0, -38, 0)):
            for t in (0, 1):  # tied at its corners to a stick above and a stick below
                M.tube([(0.034, 0.120 + 0.275 * t, s * (0.155 - 0.025 * t)) for s in (-1, 1)], 0.0055, "pine", seg=4, tint="#f0cf9c")
            for t0, t1, c in ((0.0, 0.34, "#fff6e2"), (0.34, 0.64, "#3f86bd"), (0.64, 1.0, "#fff6e2")):
                M.sheet(lambda s, t: sail(s, t0 + (t1 - t0) * t), 5, 1, "cloth", tint=c, two_sided=True)
        flag = [(0.034, 0.452, 0.004), (0.034, 0.400, 0.004), (0.150, 0.428, 0.034)]
        M.mesh(flag + [(a + 0.0006, b, c - 0.0020) for a, b, c in flag], [(0, 1, 2), (5, 4, 3)], "cloth", tint="#f2b53a")


# ================================================================ light


WINDOWS = ((-1, 0.80, 1.58), (1, -0.95, 1.62))  # the shell's side windows: side, z, y; 0.92 x 1.08


def lights():
    # the workshop's side windows, from a lamp inside: the bars of the window
    # lie on the grass
    for side, wz, wy in WINDOWS:
        M.light("lamp", (side * 1.25, 2.62, wz), watts=170, color="#ffc27a", radius=0.045, kind="SPOT", look=(side * 4.6, 0, wz), angle=88)
        M.light("lamp", (side * 2.80, wy, wz), watts=16, color="#ffb766", kind="AREA", size=(0.8, 1.0), look=(side * 6, wy - 1.2, wz))
    # what the shell hangs on its walls: the lamp over the lean-to, the one by the
    # green door, and the lantern under the storey that sticks out
    M.light("lamp", (-2.968, 2.275, -1.38), watts=24, color="#ffc27a", radius=0.05)
    M.light("lamp", (4.265, 4.93, 0.80), watts=26, color="#ffc27a", radius=0.035)
    M.light("lamp", (3.63, 2.07, 1.93), watts=26, color="#ffb765", radius=0.05)
    # the open rooms, on the edge below them
    M.light("lamp", (0, 3.0, 3.2), watts=60, color="#ffb870", kind="AREA", size=(5.4, 1.2), look=(0, 0, 2.0))
    # and as in any museum, the best find has a lamp of its own
    x, y, *_ = FINDS["mascot"]
    M.light("lamp", (x + 0.75, y + 0.95, 3.3), watts=70, color="#ffc98a", radius=0.06, kind="SPOT", look=(x, y - 0.02, 2.3), angle=56)
    # the sea behind the green door
    M.light("aux", (4.6, 3.2, 0.8), watts=25, color="#7fe9e4", radius=0.15)


# ================================================================ finish


def finish():
    """The kit's finish, and several pictures from one build:
    --preview dir/x.png --views "front:0,3,20:0,1,0:30;edge:5,1,7:6,0,2:25"."""
    a = sys.argv[1:]
    if "--views" not in a or "--keep" in a:
        return M.finish()
    opt = lambda n, d=None: a[a.index(n) + 1] if n in a else d
    vec = lambda s: tuple(float(c) for c in s.split(","))
    M.build()
    if "--with" in a:
        M.company(opt("--with").split(","))
    for v in opt("--views").split(";"):
        name, cam, look, fov, *size = v.split(":")
        M.preview(os.path.join(os.path.dirname(opt("--preview")), name + ".png"), cam=vec(cam), look=vec(look), fov=float(fov), spp=int(opt("--spp", "14")), size=tuple(int(c) for c in (size[0] if size else opt("--size", "900x620")).split("x")))


# --only ground,worms: just those pieces (or zones), for a quick look
PLAN = (
    ("ground", (floor, rim)),
    ("cut", (earth,)),
    ("far", (beyond,)),
    ("finds", (rubble, stones, sandal, marble, toy_car, rusty_key, wooden_horse, bottle, clay_pipe, comb, geode, mascot, swimmer, ammonites, shells)),
    ("below", (digger, rope_ladder, dig_lamps, mole, dormouse, worms, ants, grub)),
    ("near", (lantern, letterbox, bird_bath, hare, molehill, strewn)),
    ("wet", (tub, water_wheel, duck, bather, watering_can, puddle, bark_boat)),
    ("behind", (fences, woodpile)),
    ("thin", (apple_roots, small_roots, tap_root, acorn, dandelion, threads, fringe, grass)),
)
only = set(sys.argv[sys.argv.index("--only") + 1].split(",")) if "--only" in sys.argv else None
M.indoors = {"mole", "dormouse", "digger", "geode", "ants"}
M.outdoors = {f.__name__ for _, makers in PLAN for f in makers} - {"earth"} - M.indoors
M.fine = dict(mole=1.7, dormouse=1.8, digger=1.5, sandal=1.6, marble=1.8, toy_car=1.6, rusty_key=1.6, wooden_horse=1.6, bottle=1.6, clay_pipe=1.6, comb=1.5, geode=1.4, mascot=1.3, ammonites=1.2, stones=0.7, rubble=0.8, rope_ladder=0.7,
              worms=1.3, ants=1.5, grub=1.5, lantern=1.4, letterbox=1.5, bird_bath=1.5, hare=1.5, tub=1.2, water_wheel=1.5, duck=1.8, bather=1.6, watering_can=1.5, bark_boat=1.5, fences=0.6, woodpile=0.9, acorn=1.5, apple_roots=0.7, small_roots=0.5)
plan_stones()
for part, makers in PLAN:
    for make in makers:
        if only and part not in only and make.__name__ not in only:
            continue
        M.zone, M.maker = part if part in M.ZONES else "small", make.__name__
        R.seed(make.__name__)
        make()
        tally(M, make.__name__)
if M.turned:
    print("  turned the right side out:", M.turned)
lights()
finish()
