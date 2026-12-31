"""
The land: the snow the house stands on, the earth it is dug into, and what
people and animals have left on and in it.

    python scripts/house/modules/land.py --preview /tmp/look.png --cam 0,3,16 --look 0,1,0
    python scripts/house/modules/land.py --draft
    (--bare leaves the stand-in house and forest out of a preview)

The house's own ground (x -2.76 .. 2.76) and the cellar window are left open.
Everything is written in house coordinates: y = 0 is the snow by the door.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
from kit import *
from land_ground import *
from mathutils.noise import noise as mnoise

M = Land("land", seed=11)
R = M.rng
M.material("land_soil", c="land_soil", n="land_soil_n", color="#ffffff", tile=(2.0, 2.0))
M.material("land_rock", c="land_rock", n="land_rock_n", color="#ffffff", tile=(3.1, 3.1))
M.material("land_birch", c="land_birch", n="plaster", color="#ffffff", tile=(0.62, 0.9), rough=0.9)

near = lambda x, z, x0, x1, z0, z1: np.hypot(np.maximum(np.maximum(x0 - x, x - x1), 0), np.maximum(np.maximum(z0 - z, z - z1), 0))


# ================================================================ the snow
#
# One function says how high the snow lies; everything that stands in it asks
# it. First the weather's part, then what feet, skis and animals did to it.

HOLE = (-2.70, 2.70, -2.30)  # just inside the outer walls: left, right, back
FRONT = 2.02  # from here the snow rolls over the cut

PATH = curve([(-13.6, -13.4), (-12.1, -9.6), (-10.2, -6.5), (-8.35, -4.3), (-6.5, -2.3), (-5.0, -0.4), (-4.12, 1.0), (-3.5, 2.0), (-2.5, 2.9)], 0.12)
SKI = curve([(17.5, -1.7), (13.5, -2.9), (10.6, -4.3), (8.2, -6.1), (6.2, -8.6), (4.9, -11.8), (4.2, -16)], 0.3)
HARE = curve([(11.4, -9.5), (11.3, -6.4), (10.9, -3.9), (10.85, -2.0), (10.1, -0.4), (9.35, 0.8), (9.02, 1.35)], 0.2)
RUNNERS = curve([(8.9, -1.42), (7.9, -1.34), (6.9, -0.98), (6.30, -0.64)], 0.2)  # the sledge came from the woodpile
ROLLED = [curve(p, 0.15) for p in (  # where the snowman's balls were rolled up
    [(-11.0, -1.3), (-10.1, -0.8), (-9.4, 0.05), (-8.3, 0.05), (-7.4, -0.15), (-6.95, 0.42)],
    [(-7.9, -1.45), (-7.0, -1.15), (-6.45, -0.75), (-6.60, -0.1), (-6.50, 0.35)],
)]
ANGEL = (-8.42, 0.98, math.radians(12))
ICE = (4.55, 0.8)
POOL = (5.28, 1.22)
WELLS = []  # (x, z, radius, depth): the hollow round a trunk or post
TREE_WELLS = []  # the same under the spruces, where nobody looks closely
HEAPS = []  # (x, z, radius, height)
PRINTS = []  # (x, z, yaw, half length, half width, depth, rim, seg)


def boot(x, z, yaw, depth=0.05, size=1.0, deep=False):
    """A boot in the path (sole and heel), or a leg sunk into deep snow."""
    c, s = math.cos(yaw), math.sin(yaw)
    if deep:
        PRINTS.append((x, z, yaw, 0.155 * size, 0.088 * size, depth, 0.022, 9))
        return
    PRINTS.append((x + c * 0.045 * size, z + s * 0.045 * size, yaw, 0.082 * size, 0.050 * size, depth, 0.008, 9))
    PRINTS.append((x - c * 0.082 * size, z - s * 0.082 * size, yaw, 0.040 * size, 0.041 * size, depth * 1.15, 0.006, 7))


def walk(line, start=0.0, end=None, step=0.44, side=0.10, back=False, **k):
    """Left, right, left along a line."""
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])
    end = s[-1] if end is None else min(end, s[-1])
    q, i = start, 0
    while q < end:
        x, z = np.interp(q, s, line[:, 0]), np.interp(q, s, line[:, 1])
        x2, z2 = np.interp(q + 0.1, s, line[:, 0]), np.interp(q + 0.1, s, line[:, 1])
        a = math.atan2(z2 - z, x2 - x)
        o = side * (1 if i % 2 else -1) * R.uniform(0.75, 1.3)
        boot(x - math.sin(a) * o, z + math.cos(a) * o, a + R.gauss(0, 0.13) + (math.pi if back else 0) + (0.12 if i % 2 else -0.12), **k)
        q += step * R.uniform(0.88, 1.12)
        i += 1


def weather(x, z):
    """The snow as the wind left it."""
    dx, dz = np.maximum(np.maximum(-2.76 - x, x - 2.76), 0), np.maximum(-2.4 - z, 0)
    d = np.hypot(dx, dz)
    far = smooth(0.8, 7.0, d)
    y = far * (0.14 * noise(x * 0.17, z * 0.17, 1) + 0.055 * noise(x * 0.47, z * 0.47, 2)) + 0.014 * noise(x * 1.2, z * 1.2, 3)
    # the meadow climbs toward the forest and ends in low hills, lower to the
    # right behind the house, where the last light stands
    y = y + 1.25 * smooth(-3.2, -12.5, z) + 0.60 * smooth(9.5, 15.5, np.abs(x))
    gap = np.exp(-(((x - 4.4) / 3.6) ** 2))
    y = y + np.exp(-(((z + 12.9 - 0.9 * noise(x * 0.13, 0, 4)) / 2.1) ** 2)) * (1.6 + 0.8 * noise(x * 0.21, 0, 5)) * (1 - 0.70 * gap)
    # drifts. The shell brings the first bank against its own stones, and all
    # that leans on its walls counts on level snow there; the wind's work
    # begins where the walls stop breaking it
    n = 0.8 + 0.4 * noise(z * 0.8, x * 0.2, 6)
    side = np.where(np.abs(x) > 2.6, 1.0, 0.0) * smooth(1.6, -0.4, z)
    y = y + 0.022 * smooth(1.4, 0.7, d) + side * n * 0.17 * np.exp(-(((dx - np.where(x > 0, 1.75, 1.62)) / 0.42) ** 2))
    y = y + np.where(z < -2.3, 0.30 * np.exp(-(((dz - 1.5) / 0.7) ** 2)) * np.exp(-((dx / 0.9) ** 2)), 0) * n
    # wind ripples, where nobody has walked
    rip = noise(x * 0.75 + z * 0.35, z * 2.5 - x * 0.75, 7) + 0.5 * noise(x * 1.3 + z * 0.8, z * 4.6 - x * 1.2, 8)
    y = y + 0.021 * rip * smooth(0.9, 2.2, d) * smooth(-0.35, 0.35, noise(x * 0.28, z * 0.28, 9)) * smooth(9.0, 6.0, np.abs(z))
    return y


def angel(x, z):
    """How deep the snow angel is pressed in, 0..1."""
    c, s = math.cos(ANGEL[2]) / 1.12, math.sin(ANGEL[2]) / 1.12
    u, v = (x - ANGEL[0]) * c + (z - ANGEL[1]) * s, (x - ANGEL[0]) * s - (z - ANGEL[1]) * c  # v toward the head
    au = np.abs(u)
    d = 0.115 - np.hypot(u, v - 0.44)
    d = np.maximum(d, 0.15 - np.hypot(u, np.maximum(np.abs(v - 0.03) - 0.26, 0)))
    r, a = np.hypot(au - 0.09, v - 0.24), np.arctan2(v - 0.24, au - 0.09)
    d = np.maximum(d, np.minimum(0.50 + 0.03 * np.cos(a * 9) - r, (0.92 - np.abs(a - 0.02)) * r * 0.8))
    r, a = np.hypot(u, v + 0.18), np.abs(np.arctan2(u, -(v + 0.18)))
    d = np.maximum(d, np.minimum(0.62 + 0.02 * np.cos(a * 11) - r, (0.60 - a) * r * 0.8))
    return smooth(0.0, 0.055, d) + 0.25 * np.exp(-(((d + 0.03) / 0.03) ** 2)) * -1


def snow_y(x, z, tracks=True):
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    y = weather(x, z)
    # the trodden path, its crumbled shoulders
    d, s = along(PATH, x, z)
    w = 0.31 + 0.05 * noise(s * 1.1, 0, 21) + 0.04 * noise(s * 3.1, d * 2, 22)
    deep = 0.150 * smooth(-12, -4, z) + 0.03
    a = np.abs(d)
    floor = smooth(w + 0.12, w - 0.05, a)
    y = y - deep * floor * (1 + 0.18 * noise(x * 4.2, z * 4.2, 23)) + 0.06 * np.exp(-(((a - w - 0.15) / 0.075) ** 2)) * np.clip(0.55 + 0.9 * noise(s * 2.6, d, 24), 0, 1.4)
    for line in ROLLED:
        d, s = along(line, x, z)
        end = s / (np.hypot(*np.diff(line, axis=0).T).sum())
        y = y - smooth(0.16 + 0.10 * end, 0.10 + 0.08 * end, np.abs(d)) * (0.03 + 0.055 * end)
    d, s = along(RUNNERS, x, z)
    y = y - 0.030 * smooth(0.215, 0.185, np.abs(d)) * smooth(0.0, 0.3, s) - 0.018 * smooth(0.10, 0.04, np.abs(np.abs(d) - 0.165)) * smooth(0.0, 0.3, s)
    y = y - 0.115 * angel(x, z)
    # the ice's bed, the pool in it, and the bowl the splashing has melted
    q = np.hypot((x - ICE[0]) / 1.0, (z - ICE[1]) / 0.85)
    y = y - 0.07 * smooth(1.05, 0.7, q)
    q = np.hypot((x - POOL[0]) / 0.44, (z - POOL[1]) / 0.33) * (1 + 0.12 * noise(x * 3, z * 3, 25))
    y = np.where(q < 1.6, y - 0.13 * smooth(1.12, 0.80, q) + 0.02 * np.exp(-(((q - 1.25) / 0.14) ** 2)), y)
    for wx, wz, r, h in WELLS + TREE_WELLS:
        q = np.hypot(x - wx, z - wz) / r
        y = y - h * np.exp(-(q**2) * 1.6) + h * 0.22 * np.exp(-(((q - 1.55) / 0.35) ** 2))
    for hx, hz, r, h in HEAPS:
        y = y + h * np.exp(-((np.hypot(x - hx, z - hz) / r) ** 2.4))
    if tracks:
        d, _ = along(SKI, x, z)
        for o in (-0.115, 0.115):
            g = np.abs(d - o)
            y = y - 0.055 * np.clip((0.041 - g) / 0.010, 0, 1)
        for px, pz, yaw, a, b, dep, rim, _ in PRINTS:
            m = (np.abs(x - px) < a * 1.7) & (np.abs(z - pz) < a * 1.7)
            if not m.any():
                continue
            c, s = math.cos(yaw), math.sin(yaw)
            u, v = (x[m] - px) * c + (z[m] - pz) * s, -(x[m] - px) * s + (z[m] - pz) * c
            q = np.hypot(u / a, v / b)
            y = y.copy()
            y[m] += -dep * np.clip((1.06 - q) / 0.30, 0, 1) + rim * np.exp(-(((q - 1.24) / 0.16) ** 2))
    return y


Y = lambda x, z: float(snow_y(np.array([x]), np.array([z]))[0])


def ground(x):
    """The top of the earth in the cut, under the snow."""
    x = np.asarray(x, float)
    s = weather(x, np.full_like(x, 1.9))
    d = np.exp(-(((x + 3.5) / 0.7) ** 2)) * 0.05
    return 0.75 * s - 0.27 + 0.045 * noise(x * 0.8, 0, 31) - d


def plan_tracks():
    """Who has been here since it last snowed."""
    L = np.hypot(*np.diff(PATH, axis=0).T).sum()
    walk(PATH, 6.5, L, depth=0.045)
    walk(offset(PATH, 0.07 * noise(np.arange(len(PATH)) * 0.13, 3, 41)), 8.6, L, back=True, depth=0.05, step=0.47)
    deep = dict(deep=True, depth=0.10, step=0.46, side=0.10)
    # to the snowman, round him with the scarf, and back
    walk(curve([(-4.95, 0.10), (-5.45, 0.40), (-5.85, 1.12), (-6.50, 1.42), (-7.15, 1.10), (-7.25, 0.40)], 0.1), **deep)
    walk(curve([(-7.42, 1.00), (-7.72, 1.42), (-8.05, 1.75)], 0.1), **deep)
    # to the birds, who are fed every morning
    walk(curve([(-6.35, -1.85), (-7.2, -1.62), (-7.95, -1.20)], 0.1), **deep)
    # right side: the sledge, the snow lantern, the woodpile
    walk(curve([(3.75, -0.75), (4.6, -0.90), (5.45, -0.98)], 0.1), **deep)
    walk(curve([(5.55, 0.10), (5.65, 0.60), (5.85, 0.98)], 0.1), **deep)
    walk(curve([(5.9, -1.15), (6.8, -1.50), (7.8, -1.78), (8.8, -1.72), (9.7, -1.60)], 0.1), **deep)
    # the hare: hind feet side by side ahead of the front ones, in bounds
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(HARE, axis=0).T))])
    q = 0.3
    while q < s[-1] - 0.5:
        x, z = np.interp(q, s, HARE[:, 0]), np.interp(q, s, HARE[:, 1])
        x2, z2 = np.interp(q + 0.2, s, HARE[:, 0]), np.interp(q + 0.2, s, HARE[:, 1])
        a = math.atan2(z2 - z, x2 - x)
        for f, o, big in ((-0.16, 0.012, 0), (-0.02, -0.015, 0), (0.15, 0.062, 1), (0.15, -0.062, 1)):
            f += R.uniform(-0.02, 0.02)
            PRINTS.append((x + math.cos(a) * f - math.sin(a) * o, z + math.sin(a) * f + math.cos(a) * o, a, 0.062 if big else 0.036, 0.030 if big else 0.026, 0.05, 0.006, 6))
        q += R.uniform(0.62, 0.95)


def snow_field():
    """The white sheet, from the hills to the rounded lip over the cut."""
    def spacing(x, z):
        h = 0.215 + 0.078 * near(x, z, -8.8, 9.2, -3.2, 2.2)
        d = np.abs(along(PATH, x, z)[0])
        h = np.minimum(h, 0.120 + 0.20 * np.maximum(d - 0.45, 0) + 0.032 * np.maximum(-1.5 - z, 0))
        wall = np.hypot(np.maximum(np.abs(x) - 2.76, 0), np.maximum(-2.4 - z, 0))
        h = np.minimum(h, 0.13 + 0.12 * np.maximum(wall - 0.6, 0) + 0.3 * np.maximum(-2.4 - z, 0))
        h = np.minimum(h, 0.058 + 0.5 * np.maximum(np.hypot(x - ANGEL[0], z - ANGEL[1]) - 0.88, 0))
        h = np.minimum(h, 0.06 + 0.3 * np.maximum(np.hypot(x - POOL[0], z - POOL[1]) - 0.6, 0))
        for line in ROLLED:
            h = np.minimum(h, 0.12 + 0.2 * np.maximum(np.abs(along(line, x, z)[0]) - 0.25, 0))
        h = np.minimum(h, 0.075 + 0.35 * np.maximum(np.abs(along(RUNNERS, x, z)[0]) - 0.22, 0))
        for wx, wz, r, _ in WELLS + HEAPS:
            h = np.minimum(h, max(0.07, r * 0.42) + 0.4 * np.maximum(np.hypot(x - wx, z - wz) - r * 1.8, 0))
        return np.clip(h, 0.05, 0.80)

    ms = Mesher((-16, 16, -15, FRONT), spacing, seed=4)

    def run(a, b):
        """Points from a to b at the local spacing."""
        out, p, b = [np.array(a, float)], np.array(a, float), np.array(b, float)
        while True:
            left = np.hypot(*(b - p))
            h = float(spacing(p[:1], p[1:])[0])
            if left < h * 1.5:
                return out
            p = p + (b - p) / left * h
            out.append(p)

    # the front edge has its own even beat, because the lip hangs on it
    def beat(x0, x1):
        out = [x0]
        while out[-1] < x1:
            x = out[-1]
            out.append(x + (0.11 if -8.4 < x < 9.0 else 0.32))
        out[-1] = x1
        return out

    left, right = beat(-16, -2.80), beat(2.80, 16)
    l, r, b = HOLE
    ring = [(x, FRONT) for x in left] + run((l, FRONT), (l, b)) + run((l, b), (r, b)) + run((r, b), (r, FRONT)) + [(r, FRONT)] + [(x, FRONT) for x in right]
    ring += run((16, FRONT), (16, -15))[1:] + run((16, -15), (-16, -15)) + run((-16, -15), (-16, FRONT))
    ms.add(ring, line=True, closed=True)
    for o in (-0.115, 0.115):
        for e in (-0.042, -0.030, 0.030, 0.042):
            q = offset(SKI, o + e)
            ms.add(q, line=True, keep=(np.abs(q[:, 0]) < 15.9) & (q[:, 1] > -14.9))
    for x, z, yaw, a, bb, *_, seg in PRINTS:
        if z < FRONT - 0.12 and abs(x) < 15.6:
            if seg > 8:
                ms.rings((x, z), yaw, (a, bb), (1.42, 1.07, 0.74, 0), seg)
            else:
                ms.rings((x, z), yaw, (a, bb), (1.36, 1.05, 0.70, 0) if seg > 6 else (1.3, 0.82, 0), seg)
    poly = [tuple(p) for p in ring]
    v, f = ms.build(lambda x, z: in_poly(poly, x, z))
    used, f = compact(v, f)
    v = v[used]
    y = snow_y(v[:, 0], v[:, 1])

    # how much of the atlas a metre gets: most of it round the house
    gx = np.linspace(-16, 16, 641)
    ux = np.concatenate([[0], np.cumsum(1 / (1 + 0.32 * near(gx, 0, -8.5, 9.0, 0, 0)))[:-1]])
    gz = np.linspace(-15, FRONT, 401)
    uz = np.concatenate([[0], np.cumsum(1 / (1 + 0.34 * np.maximum(-4.0 - gz, 0)))[:-1]]) * (gz[1] - gz[0])
    lip_len = 0.78
    U = lambda x: np.interp(x, gx, ux) / ux[-1]
    V = lambda z: np.interp(z, gz, uz) / (uz[-1] + lip_len)

    verts = [(a, c, b) for (a, b), c in zip(v, y)]
    luv = list(zip(U(v[:, 0]), V(v[:, 1])))
    # trodden snow is a little greyer, the deep prints bluer
    dp = np.abs(along(PATH, v[:, 0], v[:, 1])[0])
    packed = smooth(0.44, 0.16, dp) * smooth(-9, -3, v[:, 1])
    g = 0.985 - 0.10 * smooth(0.42, 0.1, dp) * smooth(-9, -3, v[:, 1]) + 0.02 * noise(v[:, 0] * 2, v[:, 1] * 2, 42)
    g = g * (1 - 2.0 * np.clip(snow_y(v[:, 0], v[:, 1], False) - y, 0, 0.11))
    wet = smooth(0.62, 0.40, np.hypot(v[:, 0] - POOL[0], (v[:, 1] - POOL[1]) * 1.3))
    tint = [(min(1, a * (1 - 0.42 * w)), min(1, a * (1.005 - 0.22 * w - 0.015 * p)), min(1, a * (1.015 - 0.12 * w - 0.065 * p))) for a, w, p in zip(g, wet, packed)]
    faces = [tuple(t[::-1]) for t in f.tolist()]  # (x, z) turns the other way than (x, y)

    # the lip: down the front in a rounded nose and back in under itself
    index = {(round(a, 4)): i for i, (a, b) in enumerate(v) if abs(b - FRONT) < 1e-6}
    for xs in (left, right):
        x = np.array(xs)
        top = snow_y(x, np.full_like(x, FRONT))
        low = ground(x) - 0.015 - 0.03 * np.maximum(0, noise(x * 1.7, 0, 43))
        end = smooth(2.86, 3.25, np.abs(x))
        nose = (0.055 + 0.075 * smooth(-0.5, 0.6, noise(x * 0.62, 0, 44)) + 0.022 * noise(x * 2.7, 0, 45)) * (0.35 + 0.65 * end)
        # here and there a piece of the cornice has dropped off
        bite = smooth(0.35, 0.62, noise(x * 0.83, 0, 46)) * end
        nose = np.clip(nose * (1 - 0.75 * bite), 0.012, 0.145)
        prev = [index[round(a, 4)] for a in xs]
        arc = 0.0
        prof = [(0.36, 0.985), (0.66, 0.90), (0.88, 0.72), (1.0, 0.46), (0.97, 0.24), (0.80, 0.07), (0.45, 0.0), (-0.05, 0.05)]
        for k, (fz, fy) in enumerate(prof):
            h = top - low
            wob = 0.010 * noise(x * 3.3, k * 0.7, 47) + 0.006 * noise(x * 7.1, k * 1.9, 48)
            zz = FRONT + (2.2 + nose - FRONT) * fz + wob * (k > 1)
            yy = low + h * fy + (0.012 * noise(x * 4.0, k * 1.3, 49) if k > 1 else 0) - (0.03 * bite * (0 < fy < 0.8))
            row = []
            arc += (0.1, 0.09, 0.09, 0.08, 0.08, 0.08, 0.09, 0.12)[k]
            shade = (1, 0.995, 0.985, 0.94, 0.985, 0.95, 0.90, 0.80)[k]
            for i in range(len(x)):
                row.append(len(verts))
                verts.append((x[i], yy[i], zz[i]))
                luv.append((float(U(x[i])), (uz[-1] + arc) / (uz[-1] + lip_len)))
                tint.append((shade * 0.985, shade * 0.995, min(1, shade * 1.02)))
            for i in range(len(x) - 1):
                faces.append((prev[i], row[i], row[i + 1], prev[i + 1]))
            prev = row
    M.mesh(verts, faces, "snow", tint=tint, smooth=True, soft=True, luv=luv, jitter=False)
    print(f"  snow: {sum(len(q) - 2 for q in faces)} triangles")


# ================================================================ the earth
#
# The cut is a museum section: beds of different colour and hardness, tilted a
# little to the left, the hard ones standing out, the soft ones worn back.

BOTTOM = -9.0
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
_mole = [room(MOLE[0], MOLE[1], 0.68, 0.66), burrow([(6.75, -1.52), (6.45, -1.50), (6.2, -1.30), (6.02, -1.02), (5.72, -0.92)], 0.085),
         burrow([(7.85, -1.5), (8.15, -1.44), (8.38, -1.12), (8.30, -0.72), (8.42, -0.40), (8.45, -0.1)], 0.10)]
CAVES = [  # inside(x, y), depth, how soon the wall turns into the back
    (lambda x, y: np.maximum.reduce([f(x, y) for f in _mole]), 0.62, 0.17, ("#c0a07a", "#a98a68")),
    (room(NEST[0], NEST[1], 0.30, 0.42), 0.34, 0.16, ("#b39470", "#9c7f60")),
    (room(DIG[0], DIG[1], 0.36, 1.42), 0.62, 0.20, ("#d9ccb0", "#c9bb9d")),
]


def dug(x, y):
    """Which cave a point is in (-1 none), and how deep the floor lies there."""
    k, d = np.full(np.shape(x), -1), np.zeros(np.shape(x))
    for i, (inside, depth, w, _) in enumerate(CAVES):
        s = inside(x, y)
        m = s > 0
        k = np.where(m, i, k)
        e = np.clip(np.minimum(s / w, 1.0), 0, 1)
        shallow = np.clip(s.max() / w, 0.5, 1) if np.size(s) > 1 else 1
        d = np.where(m, depth * np.sqrt(np.clip(1 - (1 - e) ** 2, 0, 1)) * shallow, d)
    return k, d


def bed(depth, tilt, amp, f, seed, follow=0.0, tongue=0.0):
    def y(x):
        x = np.asarray(x, float)
        fault = 0.34 * smooth(9.30, 9.42, x) if depth > 1.5 else 0.0  # the hill has slipped here once
        t = tongue * np.maximum(0, noise(x * 1.55, 0, seed + 60)) ** 1.5
        return -depth + follow * (ground(x) + 0.27) + tilt * x + amp * fbm(x * f, 0, seed) + fault - t
    return y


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


def shade(base, *more, var=0.10, f=1.0, seed=0, band=0.0, bf=4.0, ba=0.0):
    """A bed's colour: blotches between a few tones, and laminae if banded."""
    cols = np.array([srgb(c) for c in (base,) + more])

    def tint(x, y):
        n = np.clip(0.5 + 0.75 * fbm(x * 0.55 * f, y * 1.5 * f, seed, 4), 0, 0.999) * (len(cols) - 1)
        i = n.astype(int)
        t = (n - i)[:, None]
        c = cols[i] * (1 - t) + cols[np.minimum(i + 1, len(cols) - 1)] * t
        k = 1 + var * noise(x * 3.1, y * 3.1, seed + 1) + var * 0.7 * noise(x * 7.3, y * 7.3, seed + 2)
        if band:
            k = k + band * np.sin((y * math.cos(ba) + x * math.sin(ba)) * bf * 6.28 + 2.2 * noise(x * 0.8, y * 0.8, seed + 3))
        return np.clip(c * k[:, None], 0.0, 1.0)
    return tint


BEDS = [  # name, bottom edge, material, colours, how far it stands out
    ("turf", bed(0.50, 0, 0.035, 1.3, 1, 1.0), "land_soil", shade("#5b493c", "#6f5846", "#4c3e34", seed=1), 0.050),
    ("ash", bed(0.60, 0, 0.03, 1.1, 2, 1.0, 0.20), "land_soil", shade("#cdc5b9", "#b3a99c", seed=2), -0.010),
    ("rust", bed(1.02, 0.004, 0.06, 0.8, 3, 0.8, 0.10), "land_soil", shade("#a86a48", "#c48a5e", "#9a5b40", seed=3), 0.012),
    ("till", bed(1.84, 0.012, 0.09, 0.45, 4, 0.4), "land_soil", shade("#c3a37b", "#ab8c69", "#d0b088", seed=4), -0.005),
    ("gravel", bed(2.12, 0.018, 0.08, 0.5, 5, 0.2), "land_soil", shade("#b0a698", "#bdb09c", "#988d80", seed=5), 0.030),
    *[(f"sand{i}", dune(i), "plaster", shade(*c, seed=6 + i, var=0.06), o) for i, (c, o) in enumerate((
        (("#e6c594", "#dcb680"), -0.058), (("#c99b68", "#d3a873"), -0.040), (("#ead0a4", "#e0bd8a"), -0.066), (("#c2935f", "#d0a26c"), -0.036), (("#e2bf8c", "#d6ad78"), -0.060)))],
    ("sand5", bed(2.74, 0.024, 0.06, 0.4, 7), "plaster", shade("#b98a58", "#cc9f6c", seed=7), -0.045),
]


def varves(n=10):
    """Clay from the ice sheet's lake: one pale summer and one dark winter for
    every year the ice took to leave, no two of them alike."""
    r = random.Random(4)
    top, low = bed(2.74, 0.024, 0.06, 0.4, 7), bed(3.42, 0.030, 0.07, 0.3, 8)
    w = [v for _ in range(n) for v in (r.uniform(0.6, 1.7), r.uniform(0.28, 0.75))]
    cut = np.cumsum(w) / sum(w)
    for i, k in enumerate(cut):
        def edge(x, k=k, i=i):
            return top(x) * (1 - k) + low(x) * k + (0.010 * noise(x * 1.7, i * 3.3, 71) + 0.006 * noise(x * 4.1, i * 1.7, 72)) * (i < 2 * n - 1)
        winter = i % 2
        cols = ("#958d80", "#887f73", "#a0988a") if winter else ("#c8bfab", "#d2c8b2", "#bbb29f")
        yield f"clay{i}", edge, "plaster", shade(*cols, var=0.05, seed=10 + i), r.uniform(0.0, 0.003) if winter else r.uniform(-0.013, -0.009)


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
    ("gneiss", None, "land_rock", shade("#a7a2a4", "#bda69f", "#908f97", "#c6aaa1", f=1.6, seed=38, band=0.10, bf=2.2, ba=0.5), 0.045),
]


def bed_edges(x):
    """All the beds' lower edges at x, top first, never crossing."""
    out, last = [], None
    for _, f, *_ in BEDS[:-1]:
        y = f(x)
        if last is not None:
            y = np.minimum(y, last - 0.022)
        out.append(y)
        last = y
    return np.array(out)


def bed_of(x, y):
    return (bed_edges(x) > np.asarray(y)).sum(0)


def relief(x, y):
    """The cut's surface before a bed's own hardness is added."""
    z = 2.2 + 0.052 * noise(x * 0.5, y * 0.65, 51) + 0.030 * noise(x * 1.6, y * 1.9, 52) + 0.013 * noise(x * 4.7, y * 5.1, 53)
    z = z - 0.20 * smooth(0.13, -0.03, ground(x) - y)  # it draws back under the snow
    for dx, dy, rx, ry, d in DENTS:
        z = z - d * np.exp(-(((x - dx) / rx) ** 2 + ((y - dy) / ry) ** 2) ** 1.5)
    return z


def cut_z(x, y):
    """How far out the cut stands at a point (for things sitting in it)."""
    x, y = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float))
    out = np.array([b[4] for b in BEDS])[bed_of(x, y)]
    return float((np.minimum(relief(x, y) + out, 2.33))[0])


def earth():
    M.zone = "cut"

    def spacing(x, y):
        h = 0.152 + 0.046 * near(x, y, -7.8, 7.8, -7.0, 0.2)
        h = np.minimum(h, 0.128 + 0.05 * near(x, y, -5.0, 5.0, -3.8, 0))
        for dx, dy, rx, ry, _ in DENTS:
            h = np.minimum(h, np.maximum(0.045, 0.55 * min(rx, ry)) + 0.6 * np.maximum(np.hypot((x - dx) / rx, (y - dy) / ry) - 1.6, 0) * min(rx, ry))
        for inside, _, w, _ in CAVES:
            q = inside(x, y)
            h = np.minimum(h, np.where(q > -0.05, np.where(q < 0.06, 0.046, 0.12), 0.07 + 0.6 * np.maximum(-q - 0.05, 0)))
        return np.clip(h, 0.035, 0.34)

    top = lambda x: ground(x) + 0.10
    ms = Mesher((-16, 16, BOTTOM, 1.0), spacing, seed=6)
    xs = [-16.0]
    while xs[-1] < 16:
        xs.append(xs[-1] + (0.168 if -8.2 < xs[-1] < 8.2 else 0.42))
    xs = sorted([x for x in xs[:-1] if not 9.1 < x < 9.6] + [9.12, 9.24, 9.30, 9.33, 9.36, 9.39, 9.42, 9.5, 16.0])  # the fault is a clean break
    xs = np.array(xs)
    ms.add(np.stack([xs, top(xs)], 1), line=True)
    ms.add(np.stack([xs[::2], np.full(len(xs[::2]), BOTTOM)], 1), line=True)
    ms.add([(-16, y) for y in np.arange(BOTTOM + 0.3, 0.1, 0.3)] + [(16, y) for y in np.arange(BOTTOM + 0.3, 0.1, 0.3)])
    holes = [CELLAR] + HOLES
    for p in holes:
        q = np.array(p + p[:1], float)
        ln = np.hypot(*np.diff(q, axis=0).T)
        ring = np.concatenate([np.linspace(q[i], q[i + 1], max(1, round(ln[i] / 0.10)), endpoint=False) for i in range(len(p))])
        ms.add(ring, line=True, closed=True, keep=ring[:, 1] < top(ring[:, 0]) - 0.01)
    E = bed_edges(xs)
    for k in range(len(E)):
        out = np.ones(len(xs), bool)
        for p in holes:
            q = np.array(p, float)
            c = q.mean(0)
            out &= ~in_poly([tuple(c + (a - c) * (1 + 0.05 / max(0.3, np.hypot(*(a - c))))) for a in q], xs, E[k])
        for inside, *_ in CAVES:
            out &= inside(xs, E[k]) < -0.03
        ms.add(np.stack([xs, E[k]], 1), line=True, keep=out)

    def inside(x, y):
        m = (y < top(x) - 1e-6) & (y > BOTTOM)
        for p in holes:
            m &= ~in_poly(p, x, y)
        return m

    # the rim of each cave, walked by marching outward from its lattice
    for ins, *_ in CAVES:
        gx, gy = np.meshgrid(np.arange(-9, 9.5, 0.03), np.arange(-7.2, 0.0, 0.03))
        q = ins(gx, gy)
        m = np.abs(q) < 0.03
        x, y = gx[m], gy[m]
        for _ in range(4):  # slide onto the line where the distance is nought
            e = 1e-3
            d = ins(x, y)
            nx, ny = (ins(x + e, y) - d) / e, (ins(x, y + e) - d) / e
            n = np.maximum(nx * nx + ny * ny, 0.2)
            x, y = x - d * nx / n, y - d * ny / n
        keep, got = [], KDTree(1)
        pts = [(a, b) for a, b in zip(x, y) if abs(float(ins(np.array([a]), np.array([b]))[0])) < 2e-3 and b < float(ground(a)) + 0.05]
        for q in pts:
            if all((q[0] - k[0]) ** 2 + (q[1] - k[1]) ** 2 > 0.034**2 for k in keep):
                keep.append(q)
        ms.add(keep)

    v, f = ms.build(inside)
    mid = v[f].mean(1)
    kind = bed_of(mid[:, 0], mid[:, 1])
    base = relief(v[:, 0], v[:, 1])
    cave, _ = dug(mid[:, 0], mid[:, 1])
    into, sunk = dug(v[:, 0], v[:, 1])
    into = np.where(np.max([c[0](v[:, 0], v[:, 1]) for c in CAVES], axis=0) > 0.012, into, -1)
    cave = np.where(cave < 0, into[f].max(1), cave)  # no scrap of earth hangs over a mouth
    kind = np.where(cave >= 0, len(BEDS) + cave, kind)
    height = lambda i, k: base[i] - sunk[i] if k >= len(BEDS) else np.minimum(base[i] + BEDS[k][4] - 0, 2.33)

    gx = np.linspace(-16, 16, 641)
    ux = np.concatenate([[0], np.cumsum(1 / (1 + 0.30 * near(gx, 0, -7.8, 7.8, 0, 0)))[:-1]])
    U = np.interp(v[:, 0], gx, ux) / ux[-1]
    W = (v[:, 1] - BOTTOM) / (0.6 - BOTTOM)
    total = 0
    for k, (name, _, mat, tint, out) in enumerate(BEDS):
        mine = f[kind == k]
        if not len(mine):
            continue
        used, g = compact(v, mine)
        q = v[used]
        z = np.minimum(base[used] + out, 2.33)
        t = tint(q[:, 0], q[:, 1])
        if name == "turf":  # frozen: rime along the top of it
            rime = smooth(0.10, 0.0, ground(q[:, 0]) - q[:, 1])[:, None] * 0.6
            t = t * (1 - rime) + np.array([0.55, 0.60, 0.68]) * rime
        # the texture lies along the bed, pulled about so that no crack repeats
        tu, tv = TILE[M.specs[mat]["c"]]
        px = (q[:, 0] + 0.45 * noise(q[:, 0] * 0.21, q[:, 1] * 0.3, 80 + k)) / tu + R.random()
        py = (q[:, 1] - 0.04 * q[:, 0] + 0.16 * noise(q[:, 0] * 0.33, q[:, 1] * 0.5, 81 + k)) / tv + R.random()
        uv = list(zip(px, py))
        M.mesh([(a, b, c) for (a, b), c in zip(q, z)], g.tolist(), mat, uvs=[[uv[i] for i in t] for t in g.tolist()], tint=[tuple(c) for c in t],
               smooth=True, soft=True, luv=list(zip(U[used], W[used])))
        total += len(g)
    for k, (_, depth, _, cols) in enumerate(CAVES):
        mine = f[kind == len(BEDS) + k]
        used, g = compact(v, mine)
        q = v[used]
        z = base[used] - sunk[used]
        t = shade(*cols, seed=90 + k)(q[:, 0], q[:, 1]) * (0.80 + 0.2 * smooth(0, 0.1, sunk[used]))[:, None]
        M.zone = "small"
        M.mesh([(a, b, c) for (a, b), c in zip(q, z)], g.tolist(), "land_soil" if k < 2 else "land_rock", tint=[tuple(c) for c in t], smooth=True, soft=True)
        M.zone = "cut"
        total += len(g)
    # where one bed ends and a harder or softer one begins there is a step
    seen, steps = {}, {}
    for t, k in zip(f.tolist(), kind.tolist()):
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            o = seen.pop((b, a), None)
            if o is None:
                seen[(a, b)] = k
            elif o != k:
                steps.setdefault(BEDS[min(o, k)][2], []).append((a, b, k, o))
    for mat, es in steps.items():
        vs, fs, ts, lu = [], [], [], []
        for a, b, k, o in es:
            za, zb = [height(i, k) for i in (a, b)], [height(i, o) for i in (a, b)]
            if abs(za[0] - zb[0]) + abs(za[1] - zb[1]) < 0.008:
                continue
            n = len(vs)
            vs += [(*v[a], za[0]), (*v[b], za[1]), (*v[b], zb[1]), (*v[a], zb[0])]
            fs.append((n + 1, n, n + 3, n + 2))
            c = tuple(BEDS[min(o, k)][3](v[a][:1], v[a][1:])[0] * 0.72)
            ts += [c] * 4
            lu += [(U[a], W[a]), (U[b], W[b]), (U[b], W[b]), (U[a], W[a])]
        if fs:
            M.mesh(vs, fs, mat, tint=ts, luv=lu)
            total += len(fs) * 2
    print(f"  earth: {total} triangles")


# ---------------------------------------------------------------- shapes in the cut

BUSY = []  # (x, y, rx, ry): places already taken, no stone goes there
_table = {}


def cz(x, y):
    """How far out the cut stands here. Looked up, because everything asks."""
    if not _table:
        gx, gy = np.linspace(-16, 16, 1281), np.linspace(BOTTOM, 0.3, 373)
        e = bed_edges(gx)
        X, Q = np.meshgrid(gx, gy)
        k = (e[:, None, :] > Q[None]).sum(0)
        _table["z"] = np.minimum(relief(X, Q) + np.array([b[4] for b in BEDS])[k], 2.33)
    i = int(np.clip(round((x + 16) * 40), 0, 1280))
    j = int(np.clip(round((y - BOTTOM) / (0.3 - BOTTOM) * 372), 0, 372))
    return float(_table["z"][j, i])


def taken(x, y, r=0.0):
    if abs(x) < 4.62 + r and -3.47 - r < y:
        return True
    if any(float(c[0](np.array([x]), np.array([y]))[0]) > -r - 0.03 for c in CAVES):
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
    seg = seg or (6 if r < 0.045 else 8 if r < 0.09 else 10 if r < 0.16 else 14)
    rings = rings or (2 if r < 0.06 else 3 if r < 0.16 else 5)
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
            k = (j + 1) % seg
            p, q = i * seg + j, i * seg + k
            if i == rings - 1:
                fs.append((p, q, rings * seg))
            else:
                u, w = p + seg, q + seg
                fs += [(p, q, w, u)] if i % 2 == 0 else [(p, q, w, u)]
    z = cz(x, y) if z is None else z
    with M.at((x, y, z - r * deep * (0.62 - proud)), (0, 0, turn)):
        M.mesh(vs, fs, mat, tint=tint, smooth=True, grid=(seg, True))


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


def tapered(x, y, r, length, lean=0.0, tint="#e6c09c", kids=2, seg=6, step=0.12, wild=0.24, sink=0.25, stop=None):
    """A root that feels its way down the cut, in and out of the earth."""
    a = -math.pi / 2 + lean
    pts, rad, n = [], [], max(3, int(length / step))
    forks = sorted(R.sample(range(2, n), min(kids, n - 2))) if kids else []
    for i in range(n + 1):
        t = i / n
        if (stop and stop(x, y)) or (i > 2 and taken(x, y, 0.02)):
            break
        pts.append((x, y, cz(x, y) + r * (1 - t) * (0.5 - sink) + 0.022 * math.sin(i * 1.3 + r * 90)))
        rad.append(max(r * (1 - t) ** 0.75, 0.0032))
        if i in forks:
            tapered(x, y, rad[-1] * R.uniform(0.45, 0.7), length * (1 - t) * R.uniform(0.5, 0.95), a + math.pi / 2 + R.choice((-1, 1)) * R.uniform(0.4, 0.95), tint, max(0, kids - 1), max(4, seg - 1), step, wild)
        a += R.gauss(0, wild) - 0.16 * (a + math.pi / 2 - lean * (1 - t))
        x, y = x + math.cos(a) * step, y + math.sin(a) * step
    if len(pts) > 2:
        M.tube(pts, rad, "old_timber", seg=seg, tint=tint, caps=False)


# ---------------------------------------------------------------- stones and roots


def rubble():
    """The edge of the hole the cellar was built in: field stones, old brick
    and lime, stacked by someone who had more patience than skill."""
    old = ["#c08468", "#b06f55", "#cf9a7c", "#a96a54", "#d8ab90", "#9f6f60"]

    def brick(x, y, w, h, turn, z=2.17, d=0.13):
        M.box((w, h, d), (x, y, z + R.uniform(-0.012, 0.02)), "plaster", rot=(R.gauss(0, 3), R.gauss(0, 5), turn), bevel=0.008, tint=R.choice(old), skip="k", vary=0.1)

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
                r = R.uniform(0.085, 0.15)
                sq = R.uniform(0.6, 0.8)
                stone(s * (4.595 + r * 0.93), y + r * sq, r, squash=sq, proud=0.55, facets=4, turn=R.gauss(0, 8), z=2.19, seg=10, rings=3)
                if r < 0.115:
                    q = R.uniform(0.04, 0.065)
                    stone(s * (4.60 + r * 1.9 + q), y + R.uniform(0.02, 0.10), q, proud=0.4)
                y += r * sq * 1.94
    # the footing: broad flat stones, wedged with small ones and broken brick
    x = -4.72
    while x < 4.7:
        r = R.uniform(0.15, 0.26)
        sq = R.uniform(0.38, 0.55)
        stone(x + r, -3.455 - r * sq * 0.92, r, squash=sq, proud=0.52, facets=5, turn=R.gauss(0, 4), z=2.18, seg=11, rings=3)
        x += r * 1.93
        if R.random() < 0.6:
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
            x = r.uniform(x0, x1) if r.random() < 0.8 else r.uniform(-15.5, 15.5)
            e = bed_edges(np.array([x]))[:, 0]
            hi, lo = e[i - 1] if i else float(ground(x)), e[i] if i < len(e) else BOTTOM
            rad = r0 + (r1 - r0) * r.random() ** power
            y = r.uniform(lo + rad * 0.5, hi - rad * 0.5) if hi - lo > rad else (hi + lo) / 2
            if taken(x, y, rad * 0.8) or any(math.hypot(x - a, y - b) < (rad + c) * 0.86 for a, b, c, _ in out):
                continue
            out.append((x, y, rad, k))
            got += 1
    strew(3, "boulder clay", 0.26, 0.36, 1.0, facets=5)
    strew(16, "boulder clay", 0.09, 0.2, 1.6, facets=4)
    strew(8, "till", 0.12, 0.21, 1.4, facets=4)
    strew(48, "till", 0.030, 0.10, 1.7)
    strew(20, "rust", 0.022, 0.075, 1.8)
    strew(125, "gravel", 0.020, 0.064, 1.4, facets=0, proud=0.62)
    strew(9, "turf", 0.02, 0.05, 1.5)
    strew(48, "boulder clay", 0.024, 0.085, 1.5)
    strew(9, "sand5", 0.018, 0.04, 1.2, facets=0)
    STONES.extend(out)
    for x, y, rad, _ in out:
        if rad > 0.085:
            DENTS.append((x, y, rad * 1.5, rad * 1.25, -0.16 * rad))


STONES = []


def stones():
    for x, y, r, k in STONES:
        stone(x, y, r, **k)
    # a lens of beach pebbles under the cellar: once there was a shore here
    for _ in range(74):
        a, q = R.random() * 6.28, R.random() ** 0.6
        x, y = 2.55 + math.cos(a) * q * 0.86, -3.98 + math.sin(a) * q * 0.12 + 0.03 * math.cos(a) * q
        stone(x, y, R.uniform(0.020, 0.048), proud=0.7, facets=0, seg=6, rings=2, mat="land_rock", tint=R.choice(ROCK + ["#efe6d2", "#b98270"]), z=cz(x, y) - 0.006)


def roots():
    """What the trees above hold on to."""
    bark = ["#f0c9a4", "#d9b18e", "#ffdcb8"]
    for x, r, n, lean in ((-10.55, 0.050, 1.9, 0.25), (-10.2, 0.034, 1.5, 0.7), (-10.85, 0.036, 1.6, -0.4), (9.05, 0.056, 2.3, -0.30), (9.3, 0.036, 1.7, 0.3), (8.75, 0.032, 1.3, -0.95),
                          (-7.4, 0.020, 0.9, 0.1), (-5.05, 0.018, 0.95, -0.15), (5.35, 0.020, 1.0, 0.25), (6.35, 0.013, 0.6, 0.0), (-12.6, 0.055, 1.9, 0.3), (13.1, 0.055, 2.0, -0.25), (12.0, 0.040, 1.6, 0.3)):
        tapered(x, float(ground(x)) + 0.02, r, n, lean, R.choice(bark), kids=2 if r > 0.03 else 1)
    # the mat of the grass
    for _ in range(118):
        x = R.uniform(-9.3, 9.3) if R.random() < 0.86 else R.uniform(-15, 15)
        if abs(x) < 2.95:
            continue
        g = float(ground(x))
        y0, n = g - R.uniform(0.0, 0.13), R.uniform(0.05, 0.19)
        if abs(x) < 4.7 and y0 - n < -0.40:
            n = 0.03
        dx = R.gauss(0, 0.035)
        z = cz(x, y0)
        M.tube([(x, y0, z + 0.004), (x + dx * 0.5, y0 - n * 0.5, cz(x, y0 - n * 0.5) + 0.010), (x + dx, y0 - n, cz(x, y0 - n) + 0.002)],
               [0.0042, 0.0032, 0.0012], "plaster", seg=3, caps=False, smooth_path=2, tint=R.choice(("#c9b591", "#ad9874", "#9c8465", "#d6c8a8")))


# ================================================================ what the earth has kept
#
# The deeper, the older. Each thing lies in a shallow scoop, the way a dig
# leaves it, and has an anchor "find:<name>" for whoever wants to point at it.

FINDS = {  # name: x, y, half width and height of its scoop, depth of the scoop
    "mitten": (-5.62, -0.43, 0.20, 0.17, 0.05),
    "marble": (5.62, -0.86, 0.10, 0.10, 0.03),
    "car": (-7.62, -1.36, 0.27, 0.18, 0.06),
    "key": (-5.42, -1.36, 0.10, 0.22, 0.04),
    "horse": (5.62, -2.36, 0.27, 0.27, 0.05),
    "bottle": (-5.78, -2.38, 0.28, 0.17, 0.05),
    "pipe": (-7.20, -2.56, 0.30, 0.09, 0.02),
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
BUSY += [(2.55, -3.98, 0.9, 0.16), (-5.0, -5.0, 0.26, 1.7), (-8.85, -0.98, 0.80, 0.16)]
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
    P = [(math.cos(math.radians(arc * i / n)) * r, math.sin(math.radians(arc * i / n)) * r * squash, 0) for i in range(n + 1)]
    with M.at(at, rot):
        M.tube(P, w, mat, seg=thick, tint=tint, caps=arc < 360)


def mitten():
    red, cream = "#d8412f", "#fff4e2"
    with found("mitten", 0.0, turn=158, lean=-8):
        # knitted: bands of pattern round the hand, a ribbed cuff
        prof, tint = [], []
        for y, r, c in ((-0.094, 0.0, "#8f7f6c"), (-0.098, 0.046, "#b9a78e"), (-0.115, 0.052, cream), (-0.112, 0.056, cream), (-0.088, 0.054, cream), (-0.086, 0.057, red), (-0.062, 0.055, red), (-0.058, 0.060, cream), (-0.050, 0.061, cream), (-0.046, 0.062, red),
                        (-0.02, 0.066, red), (-0.014, 0.0665, cream), (0.004, 0.0670, cream), (0.010, 0.0672, red), (0.034, 0.067, red), (0.040, 0.0665, cream), (0.054, 0.0655, cream), (0.060, 0.064, red),
                        (0.10, 0.054, red), (0.125, 0.036, red), (0.137, 0.016, red), (0.140, 0.0, red)):
            prof.append((r, y)); tint.append(c)
        with M.at(scale=(1, 1, 0.42)):
            M.lathe(prof, (0, 0, 0), "cloth", seg=20, tint=tint)
        with M.at((0.060, -0.012, 0.004), (0, 0, -34), (1, 1, 0.75)):
            M.lathe([(0.024, -0.02), (0.027, 0.01), (0.027, 0.045), (0.019, 0.066), (0, 0.073)], (0, 0, 0), "cloth", seg=10, tint=red)
        M.tube([(0, -0.112, 0.0), (0.012, -0.135, 0.004), (0.002, -0.150, 0.004), (-0.012, -0.136, 0.0), (0, -0.112, 0)], 0.0045, "cloth", seg=5, tint=cream, smooth_path=2)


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
    with found("car", 0.02, turn=-13, lean=22, tilt=6):
        w = 0.125
        low = [(-0.185, -0.028), (0.178, -0.028), (0.186, 0.010), (0.170, 0.034), (0.088, 0.042), (-0.120, 0.046), (-0.178, 0.036), (-0.190, 0.008)]
        cutout(low, w, "white_gloss", bevel=0.012, tint=body)
        cab = [(-0.112, 0.040), (0.074, 0.038), (0.040, 0.096), (0.020, 0.104), (-0.066, 0.104), (-0.086, 0.096)]
        cutout(cab, w * 0.82, "white_gloss", bevel=0.010, tint=trim)
        for x0, x1 in ((-0.082, -0.018), (-0.006, 0.050)):
            for z in (w * 0.41 + 0.001,):
                M.mesh([(x0, 0.050, z), (x1, 0.050, z), (x1 - 0.018 * (x1 > 0), 0.088, z), (x0 + 0.012 * (x0 < -0.05), 0.088, z)], [(0, 1, 2, 3)], "white_gloss", tint="#28343c")
        M.box((0.012, 0.018, w * 0.96), (0.184, -0.012, 0), "tin", bevel=0.004)
        for z in (-0.036, 0.036):
            M.cyl(0.013, 0.010, (0.186, 0.014, z), "yellow_gloss", rot=(0, 0, 90), seg=10, tint="#ffffff")
        for x in (-0.115, 0.112):
            for z in (w / 2 + 0.004, -w / 2 - 0.004):
                if x > 0 and z > 0:
                    continue  # one wheel lies a little way off
                M.lathe([(0, 0.013), (0.014, 0.014), (0.017, 0.010), (0.036, 0.011), (0.040, 0.006), (0.040, -0.010), (0, -0.010)][::-1], (x, -0.032, z), "white_gloss", seg=14, rot=(90, 0, 0), tint=["#2a2a2c"] * 4 + ["#c94a34"] * 3)
        # rust where the paint has gone
        for x, y, q in ((-0.150, 0.012, 0.022), (0.05, -0.012, 0.028), (0.135, 0.020, 0.018), (-0.03, 0.024, 0.016)):
            pts = [(x + q * math.cos(k * 0.9) * R.uniform(0.6, 1.2), y + q * 0.6 * math.sin(k * 0.9) * R.uniform(0.6, 1.2), w / 2 + 0.0008) for k in range(7)]
            M.mesh(pts, [tuple(range(7))], "plaster", tint=R.choice(("#8a4a2a", "#a35c33")))
        M.lathe([(0, -0.012), (0.040, -0.010), (0.040, 0.006), (0.036, 0.011), (0.017, 0.010), (0.014, 0.014), (0, 0.013)], (0.215, -0.085, 0.045), "white_gloss", seg=14, rot=(76, 24, 0), tint=["#2a2a2c"] * 4 + ["#c94a34"] * 3)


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


def ammonite(r, at, turns=3.1, tint=("#a8774c", "#6f4a32"), steps=30, turn=0, seg=8):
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
    for i in range(13):
        t = i / 12
        q = r * (0.12 + 0.88 * t)
        prof += [(q, -n / 2 + n * t), (q * 0.93, -n / 2 + n * t + n * 0.010)]
        tint += ["#efe2c4", "#8d6f58"]
    with M.at((x, y, cz(x, y) - r * 0.25), (0, 0, turn), (1, 1, 0.8)):
        M.lathe([(0, prof[0][1])] + prof + [(0, prof[-1][1])], (0, 0, 0), "plaster", seg=8, tint=[tint[0]] + tint + ["#bfa98a"], rot=(0, -90, 0), arc=180)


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
        for i in range(64):  # crystals grow in from the wall, all toward the middle
            t, q = rg.random() * 6.283, 0.80 * math.sqrt(rg.uniform(0.05, 0.80))
            u, v = math.cos(t) * a * q * 0.9, math.sin(t) * b * q * 0.9
            d = -0.26 * math.sqrt(max(0.02, 1 - (q / 0.76) ** 2)) if q < 0.75 else 0.03
            aim = Vector((-u * rg.uniform(0.6, 1.3) + rg.gauss(0, 0.03), -v * rg.uniform(0.6, 1.3) + rg.gauss(0, 0.03), 0.24))
            e = aim.to_track_quat("Y", "Z").to_euler()
            r, h = rg.uniform(0.012, 0.030), rg.uniform(0.05, 0.12)
            c = rg.choice(("#b9a2ea", "#d9ccf7", "#9d82dc", "#efe8ff", "#8569c9"))
            with M.at((u, v, d), [math.degrees(w) for w in e]):
                M.lathe([(r * 0.9, -0.02), (r, h * 0.66), (0, h)], (0, 0, 0), "white_gloss", seg=6, tint=[c, c, "#ffffff"])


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
            flat[0] += [(x0 + (c + a) * cell, y0 - (r + b) * cell, z0 + 0.0012) for a, b in ((0, 1), (1, 1), (1, 0), (0, 0))]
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
    lay here before the snow. It swims left, as if it had somewhere to be."""
    bone = ["#8f6646", "#7c5539", "#a1764f", "#6e4a33"]
    with found("swimmer", 0.0, turn=3, scale=1.16):
        spine = curve([(-1.10, 0.20), (-0.98, 0.16), (-0.86, 0.02), (-0.66, -0.08), (-0.42, -0.02), (-0.16, 0.06), (0.16, 0.05), (0.42, -0.04), (0.68, -0.13), (0.94, -0.10), (1.14, 0.0)], 0.062)
        n = len(spine)
        hx, hy, *_ = FINDS["swimmer"]
        zz = lambda x, y: (cz(hx + x * 1.16, hy + y * 1.16) - cz(hx, hy)) / 1.16
        for i, (x, y) in enumerate(spine):
            t = i / (n - 1)
            r = 0.013 + 0.024 * math.exp(-(((t - 0.52) / 0.20) ** 2)) - 0.006 * max(0, t - 0.8) / 0.2
            d = spine[min(i + 1, n - 1)] - spine[max(i - 1, 0)]
            a = math.degrees(math.atan2(d[1], d[0]))
            with M.at((x, y, zz(x, y) + 0.004), (0, 0, a)):
                M.lathe([(r * 0.80, -0.024), (r * 1.08, -0.019), (r * 0.78, 0), (r * 1.08, 0.019), (r * 0.80, 0.024)], (0, 0, 0), "plaster", seg=7, rot=(0, 0, 90), tint=R.choice(bone))
                if 0.16 < t < 0.92:  # the spine's thorns
                    M.box((0.012, r * 1.5, 0.012), (0.004, r * 1.5, 0), "plaster", rot=(0, 0, 12), bevel=0, tint=R.choice(bone), skip="bk")
        for i, t in enumerate(np.linspace(0.36, 0.68, 13)):
            k = int(t * (n - 1))
            x, y = spine[k]
            ln = 0.27 * math.sin(math.pi * (0.14 + 0.80 * i / 12)) ** 0.8
            P = [(x, y - 0.02), (x + 0.030, y - ln * 0.36), (x + 0.052, y - ln * 0.72), (x + 0.034, y - ln)]
            M.tube([(a, b, zz(a, b) + 0.012) for a, b in P], [0.0095, 0.0085, 0.0075, 0.004], "plaster", seg=5, tint=R.choice(bone), smooth_path=2, caps=False)
        def paddle(x, y, a, size):
            c, s = math.cos(a), math.sin(a)
            for row in range(8):
                u = 0.05 + row * 0.052
                w = 0.105 * math.sin(math.pi * min(1, 0.30 + row / 8 * 0.72)) + 0.012
                m = 1 if row == 0 else 2 if row == 1 else 5 if row < 6 else 4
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
                cutout(top[::1], 0.034, "plaster", bevel=0.008, tint="#9a7049", back=False)
                jaw = [(-0.040, -0.036), (0.03, -0.040), (0.118, -0.018), (0.112, -0.009), (0.03, -0.022), (-0.040, -0.018)]
                cutout(jaw, 0.026, "plaster", bevel=0.005, tint="#855d3e", back=False)
                M.lathe([(0.010, 0), (0.007, 0.003), (0, 0.003)], (0.018, 0.014, 0.0165), "plaster", seg=8, rot=(90, 0, 0), tint="#4a3426")
                for i in range(6):
                    M.box((0.004, 0.012, 0.004), (0.036 + i * 0.014, -0.016, 0.008), "plaster", bevel=0, tint="#fff1d6", skip="t")


# ================================================================ who lives and works down there


def peg(at, turn=0, scale=1.0, body=("#c9883e", "#f2dfb8", "#b5472f"), lean=0, face=(0, 0), skin="#ffffff", bands=None):
    """A peg person: one turned body in painted bands and a round head. Draws
    the body and leaves the bench standing at the neck, for hat and head."""
    a, b, c = body
    prof = [(0, 0), (0.160, 0), (0.172, 0.012), (0.174, 0.05), (0.168, 0.10), (0.166, 0.104), (0.150, 0.26), (0.1495, 0.264), (0.1475, 0.30), (0.147, 0.304), (0.137, 0.46), (0.139, 0.56), (0.128, 0.63), (0.092, 0.69), (0.062, 0.715), (0.058, 0.74), (0, 0.745)]
    tint = [c, c, c, c, c, a, a, b, b, a, a, a, a, a, a, skin, skin]
    with M.at(at, (0, turn, lean), scale):
        M.lathe(prof, (0, 0, 0), "white_gloss", seg=20, tint=bands or tint)


def head(at, turn=0, tilt=0, r=0.150, skin="#ffffff", asleep=False, z=0):
    """Two dots for eyes, a breath of pink on the cheeks."""
    with M.at(at, (tilt, turn, z)):
        M.ball(r, (0, 0, 0), "skin", seg=18, rings=12, squash=0.97, tint=skin)
        for s in (-1, 1):
            if not asleep:
                M.ball(0.0165, (s * 0.052, 0.012, r * 0.93), "black_gloss", seg=8, rings=6)
            with M.at((0, 0, 0), (8, s * 40, 0)):
                M.lathe([(0.029, r * 0.968), (0.021, r * 0.991), (0.011, r * 0.999), (0, r * 1.002)], (0, 0, 0), "plaster", seg=10, rot=(90, 0, 0), tint=["#ecc49c", "#eeaa92", "#ea9288", "#e88a84"])


def arm(a, b, r=0.021, tint="#c9883e", hand="#ffffff", bend=None):
    """A dowel from shoulder to hand."""
    pts = [a, bend, b] if bend else [a, b]
    M.tube(pts, r, "white_gloss", seg=7, tint=tint, smooth_path=3 if bend else 0)
    M.ball(r * 1.7, b, "skin", seg=8, rings=6, tint=hand)


def digger():
    """Someone small with a brush and all the time in the world."""
    x, floor = DIG[0] + 0.03, DIG[1] + 0.012
    z = 2.02
    coat = ("#6f8f6a", "#e9d8ae", "#5a4632")
    with M.at((x, floor, z), (0, -34, 0)):
        peg((0, 0, 0), body=coat)
        with M.at((0, 0.885, 0), (6, -14, 0)):
            head((0, 0, 0))
            # a sun hat, for a place that has never seen the sun
            M.lathe([(0.152, 0.055), (0.262, 0.030), (0.268, 0.038), (0.158, 0.075), (0.150, 0.120), (0.110, 0.170), (0.050, 0.188), (0, 0.190)], (0, 0, 0), "cloth", seg=22, rot=(-7, 0, 5), tint=["#d8c79c", "#cbb88b", "#e6d6ad", "#8b5e3c", "#e6d6ad", "#e6d6ad", "#e6d6ad", "#e6d6ad"])
        M.lathe([(0.082, 0.695), (0.112, 0.672), (0.108, 0.640), (0.140, 0.612)], (0, 0, 0), "cloth", seg=16, tint="#c8553a")  # a neckerchief
        arm((0.135, 0.58, 0.02), (0.20, 0.36, 0.10), tint=coat[0])
        with M.at((0.20, 0.35, 0.10), (12, 0, -8)):  # a lens, in case it is a very small dinosaur
            ring(0.045, 0.007, (0, -0.085, 0.0), "brass", seg=16, thick=6)
            M.cyl(0.008, 0.07, (0, -0.012, 0), "walnut", seg=7)
            M.lathe([(0.042, -0.002), (0.030, 0.003), (0, 0.004)], (0, -0.085, 0), "glass", seg=14, rot=(90, 0, 0))
    with M.part("digger_arm", origin=(x - 0.14, floor + 0.59, z + 0.07)):
        sh, ha = (x - 0.13, floor + 0.585, z + 0.07), (x - 0.40, floor + 0.60, z + 0.27)
        arm(sh, ha, tint=coat[0])
        d = Vector((-0.94, 0.20, 0.12)).normalized()
        p = Vector(ha)
        M.tube([p - d * 0.05, p + d * 0.10], [0.009, 0.007], "pine", seg=7)
        M.tube([p + d * 0.095, p + d * 0.125], 0.0125, "tin", seg=8)
        M.tube([p + d * 0.12, p + d * 0.15, p + d * 0.20], [0.012, 0.018, 0.010], "cloth", seg=8, tint="#e8d3a2")
    # his own small light, hung on the rock where he works
    lx, ly = DIG[0] - 0.475, floor + 0.86
    lz = cz(lx, ly) + 0.062
    M.tube([(lx, ly + 0.112, lz - 0.10), (lx, ly + 0.106, lz), (lx, ly + 0.122, lz + 0.012)], 0.006, "iron", seg=5, tint="#ffffff")
    with M.at((lx, ly, lz), (0, 16, -4)):
        ring(0.034, 0.0030, (0, 0.074, 0), "iron", seg=12, thick=4, tint="#ffffff")
        M.lathe([(0, -0.070), (0.036, -0.070), (0.040, -0.062), (0.038, -0.046), (0.020, -0.038), (0, -0.038)], (0, 0, 0), "tin", seg=12, tint="#c9b8a0")
        M.lathe([(0.032, 0.036), (0.034, 0.042), (0.016, 0.060), (0.014, 0.070), (0, 0.072)], (0, 0, 0), "tin", seg=12, tint="#c9b8a0")
        M.lathe([(0.019, -0.039), (0.029, -0.008), (0.028, 0.012), (0.019, 0.037)], (0, 0, 0), "glass", seg=12)
        M.lathe([(0, -0.036), (0.008, -0.026), (0.011, -0.012), (0.006, 0.008), (0, 0.022)], (0, 0, 0), "bulb", seg=7)
        for q in (-1, 1):
            M.tube([(q * 0.030, -0.050, 0), (q * 0.044, -0.030, 0), (q * 0.044, 0.030, 0), (q * 0.028, 0.044, 0)], 0.0032, "tin", seg=4, tint="#c9b8a0", caps=False)
    M.light("lamp", (lx, ly - 0.005, lz + 0.060), watts=5, color="#ffb35c", radius=0.02)
    # a bucket of sand and a small spade
    with M.at((DIG[0] - 0.22, floor, 2.16), (0, 20, 3)):
        M.lathe([(0.058, 0), (0.074, 0.12), (0.078, 0.122), (0.070, 0.118), (0.066, 0.095), (0, 0.112)], (0, 0, 0), "tin", seg=14, tint=["#ffffff"] * 4 + ["#a08a62"] * 2)
    with M.at((DIG[0] + 0.285, floor + 0.005, 2.12), (-9, 14, 7)):
        M.cyl(0.011, 0.44, (0, 0.34, 0), "pine", seg=7)
        M.box((0.085, 0.13, 0.008), (0, 0.075, 0), "tin", bevel=0.003)
        M.cyl(0.012, 0.09, (0, 0.565, 0), "pine", seg=7, rot=(0, 0, 90))


def rope_ladder():
    """The quick way down from the cellar."""
    x, z = -4.93, 2.335
    top, low = -3.60, -5.62
    n = 24
    swing = lambda t: (0.03 * math.sin(t * 2.6) - 0.05 * t, 0.02 * math.sin(t * 5))
    for s in (-1, 1):
        pts = []
        for i in range(n + 1):
            t = i / n
            a, b = swing(t)
            pts.append((x + s * 0.125 + a, top + (low - top) * t, z + b))
        M.tube(pts, 0.0085, "cloth", seg=5, tint="#d8bd8c")
        with M.at((x + s * 0.125, top + 0.03, z - 0.05)):  # tied to an iron ring in the wall
            ring(0.028, 0.006, (0, 0, 0.03), "iron", seg=12, thick=5, tint="#ffffff")
    for i in range(10):
        t = (i + 0.6) / 10
        a, b = swing(t)
        M.lathe([(0, -0.15), (0.0135, -0.15), (0.0145, 0), (0.0135, 0.15), (0, 0.15)], (x + a, top + (low - top) * t, z + b), "pine", seg=8, rot=(0, R.gauss(0, 4), 90 + R.gauss(0, 2.4)))


LAMPS = []


def dig_lamps():
    """A string of small lamps on a cloth-covered cable, pegged down the cut.
    They keep the diggers company and let us see what they have found."""
    #        x      y      watts  peg above
    spots = [(-5.08, -0.98, 16), (-5.22, -2.02, 16), (-6.86, -1.98, 16), (-5.30, -3.20, 16), (-7.05, -4.72, 24), (-5.62, -4.98, 24), (-3.1, -4.22, 18), (-0.75, -4.55, 20), (1.75, -5.05, 22), (4.30, -4.10, 17), (6.10, -4.72, 28), (5.10, -1.86, 16), (5.12, -0.62, 12)]
    cable = "#6b3b30"

    def sag(a, b, drop):
        n = max(4, int(math.dist(a, b) / 0.22))
        P = []
        for i in range(n + 1):
            t = i / n
            P.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t - drop * 4 * t * (1 - t), a[2] + (b[2] - a[2]) * t + 0.012 * math.sin(math.pi * t)))
        M.tube(P, 0.0078, "cloth", seg=4, tint=cable, caps=False)

    pegs = []
    for i, (x, y, w) in enumerate(spots):
        z = cz(x, y)
        M.tube([(x, y + 0.012, z - 0.04), (x, y + 0.004, z + 0.10), (x, y + 0.020, z + 0.115)], 0.0070, "iron", seg=5, tint="#ffffff")
        pegs.append((x, y, z + 0.10))
        with M.at((x, y - 0.045, z + 0.10), (R.gauss(0, 4), 0, R.gauss(0, 5))):
            M.cyl(0.0060, 0.05, (0, 0.022, 0), "cloth", seg=5, tint=cable, caps=False)
            M.lathe([(0.013, -0.006), (0.017, -0.044), (0.089, -0.078), (0.090, -0.084), (0.018, -0.052)][::-1], (0, 0, 0), "white_gloss", seg=11, tint=["#fdf6e6"] * 2 + ["#2f6f63"] * 3)
            M.ball(0.030, (0, -0.082, 0), "bulb", seg=7, rings=4, squash=1.15)
        M.light("lamp", (x, y - 0.15, z + 0.19), watts=w, color="#ffb765", radius=0.05)
        LAMPS.append((x, y - 0.13, z + 0.10))
        M.anchor(f"diglamp:{i}", (x, y - 0.127, z + 0.10))
    order = [(0, 1, 0.05), (1, 2, 0.16), (1, 3, 0.03), (3, 4, 0.20), (3, 5, 0.04), (3, 6, 0.24), (6, 7, 0.22), (7, 8, 0.24), (8, 9, 0.22), (9, 10, 0.16), (9, 11, -0.03), (11, 12, 0.03)]
    for a, b, d in order:
        if (a, b) == (9, 11):
            sag(pegs[9], (4.93, -3.62, cz(4.93, -3.62) + 0.09), 0.05)
            sag((4.93, -3.62, cz(4.93, -3.62) + 0.09), pegs[11], 0.0)
        else:
            sag(pegs[a], pegs[b], d)
    # it comes from the house
    g = float(ground(-5.0))
    M.tube([(-4.86, g + 0.02, 2.12), (-4.95, g - 0.10, 2.26), (-5.06, -0.75, cz(-5.06, -0.75) + 0.05), pegs[0]], 0.0075, "cloth", seg=5, tint=cable, smooth_path=4)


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
        for i, c in enumerate(("#b8483a", "#e8d2a4", "#4f7a78", "#e8d2a4", "#b8483a", "#d9a23f", "#4f7a78")):
            M.box((0.066, 0.008, 0.27), (-0.20 + i * 0.066, 0.003, R.uniform(-0.006, 0.006)), "cloth", tint=c, bevel=0.003, skip="b")
    # the armchair
    with M.at((cx + 0.235, floor + 0.02, 1.95), (0, -30, 0)):
        green = "#6f9a72"
        M.cushion((0.27, 0.10, 0.24), (0, 0.105, 0.01), "cloth", tint=green, div=3)
        M.cushion((0.29, 0.34, 0.085), (0, 0.235, -0.115), "cloth", tint=green, rot=(-9, 0, 0), div=3)
        for s in (-1, 1):
            M.cushion((0.075, 0.15, 0.26), (s * 0.150, 0.150, 0.005), "cloth", tint=green, div=3)
            M.cyl(0.013, 0.06, (s * 0.11, 0.03, 0.09), "walnut", seg=7)
        M.cushion((0.13, 0.11, 0.04), (0.055, 0.215, -0.06), "cloth", tint="#e3b04b", rot=(-12, 8, 14), div=3)
        # its owner, feet up
        M.lathe([(0, 0), (0.075, 0.004), (0.092, 0.05), (0.088, 0.11), (0.070, 0.17), (0.046, 0.205), (0, 0.21)], (0, 0.145, -0.005), "white_gloss", seg=14, tint=[velvet] * 7, rot=(-8, 0, 0))
        M.lathe([(0.084, 0.062), (0.092, 0.10), (0.084, 0.135)], (0, 0.145, -0.004), "cloth", seg=14, tint="#b8483a", rot=(-8, 0, 0))  # a waistcoat
        for s in (-1, 1):
            M.tube([(s * 0.045, 0.165, 0.06), (s * 0.052, 0.172, 0.13), (s * 0.055, 0.170, 0.155)], [0.026, 0.022, 0.018], "white_gloss", seg=7, tint=velvet)
            M.ball(0.024, (s * 0.056, 0.180, 0.168), "white_gloss", seg=8, rings=6, tint=pink, squash=1.25)
            M.tube([(s * 0.072, 0.300, 0.02), (s * 0.095, 0.262, 0.075), (s * 0.052, 0.258, 0.112)], [0.021, 0.019, 0.016], "white_gloss", seg=7, tint=velvet, smooth_path=2)
            M.ball(0.021, (s * 0.050, 0.262, 0.118), "white_gloss", seg=8, rings=6, tint=pink)
        # the book
        with M.at((0, 0.276, 0.128), (-38, 0, 0)):
            for s in (-1, 1):
                with M.at((0, 0, 0), (0, s * 16, 0)):
                    M.box((0.074, 0.096, 0.004), (s * 0.037, 0, -0.005), "white_gloss", tint="#2f5f8f", bevel=0.001)
                    M.box((0.069, 0.090, 0.008), (s * 0.036, 0, 0.001), "plaster", tint="#fff6e2", bevel=0.002)
                    for k in range(5):
                        M.box((0.050, 0.004, 0.0006), (s * 0.037, 0.030 - k * 0.014, 0.0055), "plaster", tint="#8d8478", bevel=0, skip="k")
        M.anchor("mole", (0, 0.40, 0.03))
        with M.part("mole_head", origin=(0, 0.345, -0.012)):
            with M.at((0, 0.385, 0.0), (18, 0, 0)):
                M.lathe([(0, -0.070), (0.045, -0.056), (0.066, -0.020), (0.066, 0.020), (0.050, 0.060), (0.028, 0.092), (0.016, 0.108)], (0, 0, 0.0), "white_gloss", seg=14, rot=(90, 0, 0), tint=velvet)
                M.ball(0.018, (0, 0, 0.113), "white_gloss", seg=9, rings=7, tint=pink)
                for s in (-1, 1):
                    ring(0.0195, 0.0028, (s * 0.0245, 0.047, 0.069), "brass", seg=14, thick=5, rot=(-38, s * 14, 0))
                    M.ball(0.0062, (s * 0.024, 0.044, 0.058), "black_gloss", seg=6, rings=5)
                    M.tube([(s * 0.012, -0.004, 0.105), (s * 0.055, 0.004, 0.100)], 0.0012, "plaster", seg=3, tint="#d8cfc6", caps=False)
    # a shelf made of a root and full of whatever moles read
    with M.at((cx - 0.40, floor + 0.02, back + 0.10), (0, 14, 0)):
        for y in (0.005, 0.155, 0.300):
            M.box((0.26, 0.014, 0.10), (0, y + 0.007, 0), "walnut", tint="#ffffff", bevel=0.003)
        for s in (-1, 1):
            M.box((0.014, 0.34, 0.10), (s * 0.132, 0.17, 0), "walnut", tint="#ffffff", bevel=0.003)
        cols = ["#b8483a", "#2f5f8f", "#d9a23f", "#4f7a58", "#e8d2a4", "#7a4a68", "#3f7f7a", "#c96f3a"]
        for y, n in ((0.020, 9), (0.170, 7)):
            x = -0.118
            for i in range(n):
                w, h = R.uniform(0.014, 0.026), R.uniform(0.085, 0.120)
                if x + w > 0.115:
                    break
                M.box((w, h, 0.07), (x + w / 2, y + h / 2, 0.005), "white_gloss", tint=R.choice(cols), bevel=0.002, skip="bk", rot=(0, 0, -13 if i == n - 1 else R.gauss(0, 1)))
                x += w + 0.002
        M.lathe([(0.020, 0), (0.028, 0.02), (0.024, 0.045), (0.016, 0.055), (0.019, 0.062)], (0.075, 0.314, 0), "white_gloss", seg=10, tint="#4f8f9a")
        M.tube([(0.075, 0.37, 0), (0.079, 0.42, 0.006), (0.092, 0.45, 0.012)], 0.003, "plaster", seg=4, tint="#9ab87a")
        M.ball(0.020, (0.096, 0.462, 0.014), "white_gloss", seg=8, rings=5, squash=0.6, tint="#f0c94a")
    # an ancestor, and the lamp
    M.picture((0.105, 0.13), (cx - 0.05, floor + 0.43, back + 0.045), "plaster", frame="brass", border=0.014, depth=0.014, rot=(0, 0, -4))
    with M.at((cx - 0.05, floor + 0.43, back + 0.053), (0, 0, -4)):
        M.lathe([(0.040, -0.06), (0.036, -0.02), (0.020, 0.0)], (0, 0, -0.03), "white_gloss", seg=10, tint=velvet)
        M.ball(0.026, (0, 0.018, 0.0), "white_gloss", seg=10, rings=7, tint=velvet)
        M.ball(0.008, (0, 0.010, 0.026), "white_gloss", seg=6, rings=5, tint=pink)
    with M.part("mole_lamp", origin=(cx + 0.02, floor + 0.655, 2.03)):
        M.tube([(cx + 0.02, floor + 0.66, 2.03), (cx + 0.02, floor + 0.535, 2.03)], 0.004, "cloth", seg=4, tint="#6b3b30")
        M.lathe([(0.012, 0.045), (0.020, 0.030), (0.070, -0.012), (0.074, -0.018), (0.066, -0.013), (0.014, 0.024)][::-1], (cx + 0.02, floor + 0.505, 2.03), "white_gloss", seg=16, tint=["#fff4dc"] * 2 + ["#c8553a"] * 4)
        M.ball(0.021, (cx + 0.02, floor + 0.497, 2.03), "bulb", seg=10, rings=7)
    M.light("lamp", (cx + 0.02, floor + 0.445, 2.04), watts=6, color="#ffbe74", radius=0.03)
    M.anchor("mole_lamp", (cx + 0.02, floor + 0.49, 2.03))
    # boots by the way out, a jar of worms, a bucket for the leak
    for s in (0, 1):
        with M.at((cx + 0.50 + s * 0.055, floor + 0.02, 1.98 + s * 0.02), (0, 24 + s * 9, 0), 0.8):
            M.lathe([(0.026, 0), (0.027, 0.05), (0.030, 0.11), (0.026, 0.108), (0, 0.10)], (0, 0, 0), "white_gloss", seg=9, tint="#e0a030")
            M.ball(0.027, (0, 0.016, 0.026), "white_gloss", seg=9, rings=6, squash=0.62, tint="#e0a030")
    with M.at((cx - 0.02, floor + 0.022, 1.80)):
        M.cyl(0.055, 0.008, (0, 0.10, 0), "pine", seg=14)
        M.cyl(0.010, 0.10, (0, 0.05, 0), "pine", seg=7)
        M.lathe([(0.013, 0), (0.017, 0.030), (0.0145, 0.030), (0, 0.024)], (0.012, 0.104, 0.012), "white_gloss", seg=10, tint=["#fff6e6", "#fff6e6", "#fff6e6", "#6b3f28"])
        ring(0.008, 0.0024, (0.031, 0.119, 0.012), "white_gloss", seg=8, thick=4, tint="#fff6e6")


def molehill():
    """What the neighbours see of him: this morning's earth on top of the snow."""
    x, z = HILL
    dark = ("#7b6350", "#6a5444", "#8c725c")

    def spot(a, q):  # q 0..1 on the heap, more is beside it
        px, pz = x + math.cos(a) * q * 0.27, z + math.sin(a) * q * 0.21
        up = max(0.0, 1 - q**1.7)
        return px, Y(px, pz) + 0.165 * up + 0.030 * mnoise((px * 11, pz * 11, 2)) * min(1, up * 3), pz

    seg, vs, ts = 18, [], []
    for q in (1.16, 0.98, 0.80, 0.60, 0.38, 0.17):
        for j in range(seg):
            px, py, pz = spot(6.2832 * (j + 0.5 * (q < 0.9)) / seg, q * (1 + 0.10 * math.sin(j * 2.1)))
            vs.append((px, py - (0.03 if q > 1.1 else 0), pz))
            ts.append(tuple(np.array(srgb(dark[0])) * (0.95 + 0.35 * mnoise((px * 14, pz * 14, 6)))))
    vs.append(spot(0, 0))
    ts.append(srgb(dark[1]))
    M.mesh(vs, [(k * seg + j, (k + 1) * seg + j, (k + 1) * seg + (j + 1) % seg, k * seg + (j + 1) % seg) for k in range(5) for j in range(seg)] + [(5 * seg + j, len(vs) - 1, 5 * seg + (j + 1) % seg) for j in range(seg)],
           "land_soil", tint=ts, smooth=True, soft=True, grid=(seg, True), look=(0, 1, 0))
    for i in range(36):
        a, q = R.random() * 6.283, R.random() ** 0.7 * 1.02 if i < 26 else R.uniform(1.12, 1.9)
        r = R.uniform(0.026, 0.056) * (1.1 - 0.5 * min(q, 1.3))
        px, py, pz = spot(a, q)
        with M.at((px, py + 0.12 * r, pz), (R.uniform(-60, 60), R.uniform(0, 360), 0)):
            M.lathe([(0, -0.7 * r), (0.8 * r, -0.35 * r), (r * R.uniform(0.85, 1.1), 0.1 * r), (0.6 * r, 0.6 * r), (0, 0.72 * r)], (0, 0, 0), "land_soil", seg=6, tint=R.choice(dark))


HILL = (8.42, 1.72)


def dormouse():
    """Asleep since September. Do not knock."""
    x, y = NEST
    leaves = ["#f0a050", "#ffc765", "#e07a45", "#cfa05a", "#f7cf7a", "#d9623f", "#ffe09a"]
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
            P, W = [], []
            for i in range(11):
                a = math.radians(-28 - i * 17)
                P.append((0.020 + math.cos(a) * 0.098, -0.012 + math.sin(a) * 0.080, 0.058 + 0.022 * math.sin(i * 0.31)))
                W.append(0.020 + 0.014 * math.sin(math.pi * (0.12 + i / 13)))
            M.tube(P, W, "white_gloss", seg=8, tint="#eab27a", smooth_path=2)
            for s in (0, 1):
                M.ball(0.014, (-0.030 + s * 0.030, -0.066, 0.092), "white_gloss", seg=7, rings=5, tint=cream)
    # stores for spring
    for i, (dx, dy) in enumerate(((0.165, 0.018), (0.200, 0.022), (0.182, 0.052), (0.215, 0.055))):
        with M.at((x + dx, y + 0.012 + dy, 2.13 + 0.02 * (i % 2)), (20, 0, R.uniform(-60, 60))):
            M.lathe([(0, -0.024), (0.010, -0.018), (0.0145, 0), (0.0135, 0.010)], (0, 0, 0), "white_gloss", seg=8, tint="#b9823f")
            M.lathe([(0.0165, 0.008), (0.0165, 0.013), (0.009, 0.022), (0.002, 0.024), (0.002, 0.030)], (0, 0, 0), "plaster", seg=8, tint="#7a5a38")
    M.anchor("dormouse", (x - 0.02, base + 0.2, 2.15))
    # somebody hung up a night light: a thimble on a thread, with a spark in it
    lx, ly, lz = x + 0.105, y + 0.300, 2.135
    M.tube([(lx, ly + 0.10, lz - 0.02), (lx, ly + 0.030, lz)], 0.0022, "cloth", seg=3, tint="#d9bf94", caps=False)
    M.lathe([(0.020, -0.004), (0.0185, 0.004), (0.014, 0.030), (0.010, 0.036), (0, 0.037)], (lx, ly, lz), "brass", seg=10)
    M.ball(0.0125, (lx, ly - 0.004, lz), "bulb", seg=7, rings=5)
    M.light("lamp", (lx - 0.01, ly - 0.035, lz + 0.02), watts=1.6, color="#ffb765", radius=0.015)


def ice_lenses():
    """Where water stood in the ground when the frost came down to it: dull
    blue lenses, with the white in the middle where the last air was caught."""
    for x, y, w, h, tip in ((-8.85, -0.98, 1.30, 0.105, -1.5), (-8.50, -0.83, 0.66, 0.050, -2.0), (10.55, -1.02, 1.10, 0.090, 1.0), (10.80, -1.15, 0.55, 0.045, 1.5)):
        n, m = 18, 5
        vs, ts = [], []
        for i in range(n + 1):
            s = i / n * 2 - 1
            px = x + s * w / 2
            py = y + math.sin(math.radians(tip)) * s * w / 2 + 0.012 * mnoise((px * 3, y, 1))
            k = max(0.0, 1 - abs(s) ** 2.2) ** 0.7 * (1 + 0.35 * mnoise((px * 4.3, y * 3, 5)))
            for j in range(m + 1):
                a = math.pi * (j / m - 0.5)
                vs.append((px, py + math.sin(a) * k * h / 2, cz(px, py) - 0.010 + math.cos(a) * (0.010 + 0.026 * k)))
                air = max(0.0, 1 - abs(j / m - 0.5) * 3.4) * (0.55 + 0.45 * mnoise((px * 9, y, 3))) * k
                ts.append(tuple(p + (q - p) * air for p, q in zip((0.16, 0.25, 0.31), (0.50, 0.60, 0.66))))
        M.mesh(vs, [(i * (m + 1) + j, (i + 1) * (m + 1) + j, (i + 1) * (m + 1) + j + 1, i * (m + 1) + j + 1) for i in range(n) for j in range(m)], "plaster", tint=ts, smooth=True, soft=True, grid=(m + 1, False))


# ================================================================ on the snow


def pillow(at, rx, rz, h, seg=12, power=2.6, rot=(0, 0, 0), droop=0.010, rings=4, rough=0.16):
    """Snow that has settled on something: round at power 2, square at 6."""
    o = R.random() * 90
    prof = [(0.95, -droop), (1.0, 0.24 * h), (0.90, 0.74 * h), (0.55, 1.0 * h)] if rings == 4 else [(0.95, -droop), (1.0, 0.22 * h), (0.94, 0.58 * h), (0.76, 0.90 * h), (0.42, 1.03 * h)]
    vs = []
    for k, y in prof:
        for i in range(seg):
            a = 2 * math.pi * i / seg
            c, s = math.cos(a), math.sin(a)
            q = (abs(c) ** power + abs(s) ** power) ** (-1 / power) * (1 + rough * 0.4 * mnoise((c * 1.3, s * 1.3, o)))
            vs.append((c * q * k * rx, y * (1 + rough * 1.3 * mnoise((c * k * 1.5, s * k * 1.5, o + 5))) if y > 0 else y, s * q * k * rz))
    vs.append((0, h * (1.04 + rough * mnoise((0, 0, o + 5))), 0))
    fs = []
    for j in range(len(prof)):
        for i in range(seg):
            k = (i + 1) % seg
            fs.append((j * seg + i, len(vs) - 1, j * seg + k) if j == len(prof) - 1 else (j * seg + i, (j + 1) * seg + i, (j + 1) * seg + k, j * seg + k))
    with M.at(at, rot):
        M.mesh(vs, fs, "snow", smooth=True, soft=True, grid=(seg, True))


def ridge(a, b, w, h, n=None, end=0.06, gaps=0.0):
    """Snow along a rail or a branch, thinner at the ends, here and there
    shaken off."""
    a, b = Vector(a), Vector(b)
    L = (b - a).length
    d = (b - a) / L
    side = d.cross(Vector((0, 1, 0))).normalized()
    up = side.cross(d).normalized()
    n = n or max(3, round(L / 0.16))
    o = R.random() * 90
    vs, fs = [], []
    on = [gaps == 0 or mnoise((i / n * L * 1.7, o, 9)) > gaps - 1 for i in range(n + 1)]
    for i in range(n + 1):
        t = i / n
        q = min(t, 1 - t) * L
        e = math.sqrt(max(0.0, 1 - (1 - q / end) ** 2)) if q < end else 1
        if not all(on[max(i - 1, 0) : i + 2]):
            e *= 0.3
        k = h * (0.75 + 0.5 * mnoise((t * L * 2.6, o, 0))) * e
        ww = w * (0.35 + 0.65 * e) * (1 + 0.2 * mnoise((t * L * 3, o, 4)))
        p = a + (b - a) * t
        vs += [p + side * u * ww + up * v * k for u, v in ((-0.44, -0.42), (-0.42, 0.62), (0.34, 0.74), (0.44, -0.42))]
    for i in range(n):
        if on[i] and on[i + 1]:
            fs += [(i * 4 + j, i * 4 + j + 1, i * 4 + j + 5, i * 4 + j + 4) for j in range(3)]
            if i == 0 or not on[i - 1]:
                fs.append((i * 4 + 3, i * 4 + 2, i * 4 + 1, i * 4))
            if i == n - 1 or not on[min(n, i + 2)]:
                fs.append(tuple(i * 4 + 4 + j for j in range(4)))
    if fs:
        M.mesh(vs, fs, "snow", smooth=True, soft=True, grid=(4, False), look=(0, 1, 0))


def post(x, z, h, r=0.045, sink=0.25, seg=6, mat="old_timber", tint="#ffffff", lean=(0, 0), top="cut", cap=True):
    """A stake in the snow, wearing its hat. Returns its top."""
    y = Y(x, z)
    dx, dz = lean
    a, b = (x - dx * sink, y - sink, z - dz * sink), (x + dx * h, y + h, z + dz * h)
    M.tube([a, b], [r, r * 0.92], mat, seg=seg, tint=tint)
    if cap:
        pillow((b[0], b[1] - 0.004, b[2]), r * 1.25, r * 1.25, r * 1.5, seg=8, power=2)
    return Vector(b)


# ---------------------------------------------------------------- birches

BARK = ["#ffffff", "#fff8ee", "#f4efe8"]


def hair(P, w, tint, mat="old_timber"):
    """The finest twigs: a ribbon a few millimetres wide, turned to us."""
    n = len(P)
    vs = []
    for i, p in enumerate(P[:-1]):
        d = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized()
        o = Vector((d.y, -d.x, 0))
        o = (o.normalized() if o.length > 0.05 else Vector((1, 0, 0))) * w * (1 - 0.55 * i / (n - 1)) / 2
        vs += [p - o, p + o]
    vs.append(P[-1])
    fs = [(2 * i + 1, 2 * i, 2 * i + 2, 2 * i + 3) for i in range(n - 2)] + [(2 * n - 3, 2 * n - 4, 2 * n - 2)]
    M.mesh(vs, [f if (vs[f[1]] - vs[f[0]]).cross(vs[f[2]] - vs[f[0]]).z > 0 else f[::-1] for f in fs], mat, tint=tint, smooth=False, grid=(2, False))


def tresses(Q, turn, count, g, long=1.0):
    """What makes a birch a birch: thin twigs that hang straight down from the
    outer half of every limb."""
    n = len(Q) - 1
    for j in range(count):
        u = 0.30 + 0.70 * ((j + g.random()) / count) ** 0.8
        i = min(n - 1, int(u * n))
        q = Q[i].lerp(Q[i + 1], u * n - i)
        a = turn + g.gauss(0, 0.7)
        e = Vector((math.cos(a), 0, math.sin(a)))
        l = g.uniform(0.28, 0.62) * long * (0.75 + 0.5 * u)
        sway = Vector((g.gauss(0, 0.05), 0, g.gauss(0, 0.05))) * l
        hair([q, q + e * l * 0.16 + Vector((0, -l * 0.10, 0)), q + e * l * 0.24 + Vector((0, -l * 0.48, 0)) + sway, q + e * l * 0.25 + Vector((0, -l, 0)) + sway * 2.5], 0.0082, g.choice(("#8a5f56", "#7a5048", "#9c7064")))


def birch(x, z, h, r, lean=(0.0, 0.0), seed=0, limbs=13, bare=0.32, twigs=10):
    """A young birch: a thin white trunk that cannot quite keep straight, dark
    at the foot; limbs that rise and then hang."""
    g = random.Random(seed)
    y = Y(x, z)
    n = max(7, round(h / 0.42))
    P, W = [], []
    for i in range(n + 1):
        t = i / n
        P.append(Vector((x + lean[0] * h * t**1.5 + 0.06 * h * 0.25 * math.sin(t * 5 + seed), y - 0.15 + (h + 0.15) * t, z + lean[1] * h * t**1.5 + 0.05 * h * 0.25 * math.sin(t * 4.1 + seed * 2))))
        W.append(r * (1 - t) ** 0.85 + 0.004)
    foot, bark = Vector(srgb("#75685f")), Vector(srgb(g.choice(BARK)))
    M.tube(P, W, "land_birch", seg=8, tint=[tuple(foot.lerp(bark, float(smooth(0.03, 0.30, i / n + 0.05 * math.sin(j * 2.4 + seed))))) for i in range(n + 1) for j in range(8)], caps=False)
    at = lambda t: P[int(t * n)].lerp(P[min(n, int(t * n) + 1)], t * n - int(t * n))
    turn = g.random() * 6.28
    for k in range(limbs):
        t = bare + (0.97 - bare) * (k + g.random() * 0.6) / limbs
        turn += 2.4 + g.uniform(-0.5, 0.5)
        L = h * 0.33 * (1 - t) ** 0.5 * g.uniform(0.75, 1.15) + 0.14
        d = Vector((math.cos(turn), 0, math.sin(turn)))
        p = at(t)
        rise = g.uniform(1.0, 1.5)  # up first, then over
        Q = [p + d * (L * u) + Vector((0, L * (rise * u - 0.85 * u**2.2), 0)) + Vector((g.gauss(0, 0.012), 0, g.gauss(0, 0.012))) for u in (0, 0.28, 0.60, 1.0)]
        w = min(r * (1 - t) * 0.7 + 0.0035, 0.020)
        thick = w > 0.011
        M.tube(Q, [w, w * 0.74, w * 0.46, w * 0.22], "land_birch" if thick else "old_timber", seg=5 if thick else 3, tint="#d8cfc6" if thick else "#94695f", caps=False)
        tresses(Q, turn, max(4, round(twigs * (0.6 + 0.6 * (1 - t)))), g, 0.75 + 0.09 * h)
        if thick and g.random() < 0.6:
            ridge(Q[0] + Vector((0, w, 0)), Q[1] + Vector((0, w * 0.8, 0)), w * 2.3, w * 1.9, n=3)
    return P, W, at


def birches():
    for x, z, h, r, lean, seed, n in ((-9.75, -2.35, 4.6, 0.064, (0.05, 0.0), 3, 12), (-10.55, 0.75, 3.7, 0.050, (-0.07, 0.02), 5, 10), (-11.6, -0.6, 5.1, 0.068, (0.0, 0.0), 8, 12), (11.35, -1.7, 4.7, 0.060, (0.06, 0.0), 13, 11), (12.0, 0.45, 3.7, 0.050, (0.03, 0.03), 17, 10)):
        birch(x, z, h, r, lean, seed, limbs=n)


SWING = (7.05, 2.42, 0.10)  # where the ropes are tied, between the two


def swing_tree():
    """The old birch with the good branch. Every child who has lived here has
    been told not to stand on the swing."""
    P, W, at = birch(8.15, -0.62, 6.2, 0.135, (0.02, 0.0), 23, limbs=14, bare=0.46, twigs=12)
    hook = Vector(SWING)
    a = at(0.352)
    d = Vector((hook.x - a.x, 0, hook.z - a.z)).normalized()
    end = hook + d * 0.62
    Q = [a, a.lerp(hook, 0.45) + Vector((0, 0.09, 0)), hook + Vector((0, 0.052, 0)), end + Vector((0, 0.10, 0)), end + d * 0.42 + Vector((0, 0.0, 0.05))]
    M.tube(Q, [0.066, 0.055, 0.046, 0.030, 0.010], "land_birch", seg=8, tint="#f4efe8", smooth_path=2, caps=False)
    ridge(Q[1] + Vector((0, 0.052, 0)), Q[2] + Vector((0, 0.044, 0)), 0.085, 0.055, n=5)
    g = random.Random(8)
    tresses(Q[2:], math.atan2(d.z, d.x), 13, g, 1.0)
    half = 0.215
    seat = 2.42 - 1.90
    with M.part("swing", origin=SWING):
        turn = math.degrees(math.atan2(-d.z, d.x))
        with M.at((hook.x, 0, hook.z), (0, turn, 0)):
            for q in (-1, 1):
                M.tube([(q * half, 2.40, 0), (q * (half - 0.006), 1.5, 0.004), (q * (half - 0.002), seat + 0.02, 0)], 0.0095, "cloth", seg=5, tint="#cdb084", caps=False)
                ring(0.056, 0.0105, (q * half, 2.455, 0), "cloth", tint="#cdb084", seg=12, thick=5, rot=(0, 90, 0))
                M.ball(0.021, (q * half, seat - 0.030, 0), "cloth", seg=7, rings=5, tint="#cdb084")
            M.box((0.56, 0.030, 0.185), (0, seat, 0), "old_timber", tint="#ffd9ae", bevel=0.006)
            pillow((0.0, seat + 0.013, 0), 0.265, 0.088, 0.105, seg=14, power=3.6, rings=5)
        # its hollow in the snow was dug by feet, last summer and the one before


# ---------------------------------------------------------------- fence and gate

GATE = (-7.62, -3.52)


def fence_run(line):
    """A roundpole fence: split rails leaning between pairs of stakes, bound
    with spruce withes. Not one nail, and it will outlive us."""
    line = curve(line, 0.05)
    L = np.hypot(*np.diff(line, axis=0).T).sum()
    s = np.linspace(0, L, len(line))
    at = lambda q: (float(np.interp(q, s, line[:, 0])), float(np.interp(q, s, line[:, 1])))
    grey = ["#ffffff", "#f0e6da", "#e2d8cc", "#fff0dc"]
    n = max(1, round(L / 1.02))
    pairs = [L * i / n for i in range(n + 1)]
    for q in pairs:
        x, z = at(q)
        x2, z2 = at(min(q + 0.1, L)) if q < L - 0.05 else at(L)
        x1, z1 = at(max(q - 0.1, 0))
        t = Vector((x2 - x1, 0, z2 - z1)).normalized()
        m = Vector((-t.z, 0, t.x))
        for o in (-1, 1):
            lean = R.uniform(-0.05, 0.05), R.uniform(-0.03, 0.03)
            post(x + m.x * 0.055 * o, z + m.z * 0.055 * o, R.uniform(1.12, 1.36), 0.026, lean=lean, seg=6, tint=R.choice(grey), cap=False)
        y = Y(x, z)
        for h in (0.40, 0.82):  # the withes
            with M.at((x, y + h, z), (0, math.degrees(math.atan2(-t.z, t.x)), 0)):
                M.tube([(0.02, 0.03, 0.085), (-0.03, 0.0, 0.088), (-0.02, -0.02, 0.0), (0.0, -0.01, -0.088), (0.03, 0.02, -0.085), (0.02, 0.04, 0.0), (0.02, 0.03, 0.085)], 0.0085, "old_timber", seg=4, tint="#c08a5a")
    q = -1.35
    while q < L - 0.2:  # every rail leans on the one before
        a, b = max(q, 0.02), min(q + 2.25, L + 0.06)
        ha = 0.02 + 0.98 * (a - q) / 2.25 + R.uniform(-0.03, 0.03)
        hb = 0.02 + 0.98 * (b - q) / 2.25 + R.uniform(-0.03, 0.03)
        (xa, za), (xb, zb) = at(a), at(b)
        ya, yb = Y(xa, za) + ha, Y(xb, zb) + hb
        r = R.uniform(0.024, 0.034)
        o = R.uniform(-0.012, 0.012)
        M.tube([(xa, ya, za + o), ((xa + xb) / 2, (ya + yb) / 2 - 0.012, (za + zb) / 2 + o), (xb, yb, zb + o)], [r, r * 0.95, r * 0.75], "old_timber", seg=5, tint=R.choice(grey))
        t0 = 0.10 if ha < 0.12 else 0.0
        A, B = Vector((xa, ya + r * 0.8, za + o)), Vector((xb, yb + r * 0.8, zb + o))
        if hb > 0.45:
            ridge(A.lerp(B, max(t0, 0.30)), A.lerp(B, 0.985), r * 2.0, r * 1.45, n=4, gaps=0.72)
        q += R.uniform(0.25, 0.36)


def fences():
    fence_run([(-13.8, -5.0), (-11.6, -4.35), (-9.7, -3.80), (-8.33, -3.58)])
    fence_run([(-6.90, -3.46), (-5.4, -3.45), (-3.6, -3.95)])
    fence_run([(3.9, -4.15), (5.6, -3.75), (7.8, -3.50), (10.4, -3.80)])
    # the gate, left ajar by someone with both arms full
    gx, gz = GATE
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
            ridge((0.0, 0.918, -0.008), (w + 0.03, 0.918, -0.008), 0.062, 0.060, n=8)
            for h in (0.24, 0.64):
                M.box((0.30, 0.030, 0.006), (0.10, h + 0.01, 0.0385), "iron", tint="#ffffff", bevel=0.002)
            ring(0.032, 0.006, (w - 0.05, 0.66, 0.04), "iron", seg=12, thick=5, tint="#ffffff")


# ---------------------------------------------------------------- the lantern by the path

LANTERN = (-4.86, 1.18)


def lantern():
    x, z = LANTERN
    y = Y(x, z)
    M.box((0.115, 2.05, 0.115), (x, y + 0.80, z), "old_timber", rot=(1.0, 14, -1.6), tint="#ffe2be", bevel=0.010)
    pillow((x + 0.028, y + 1.815, z - 0.018), 0.080, 0.080, 0.085, seg=12, power=3.2, rings=5)
    top = y + 1.62
    hook = (x + 0.42, top - 0.01, z + 0.10)
    d = Vector((hook[0] - x, 0, hook[2] - z)).normalized()
    f = lambda u, v: (x + d.x * u, top + v, z + d.z * u)
    M.tube([f(0.03, 0.02), f(0.20, 0.035), f(0.40, 0.03), f(0.455, 0.055), f(0.44, 0.085), f(0.41, 0.07)], 0.0095, "iron", seg=6, tint="#ffffff", smooth_path=2)
    M.tube([f(0.05, -0.26), f(0.13, -0.20), f(0.20, -0.08), f(0.27, 0.025)], 0.0080, "iron", seg=6, tint="#ffffff", smooth_path=2)
    ridge(f(0.07, 0.036), f(0.38, 0.042), 0.030, 0.026, n=5)
    cx, cz_ = f(0.425, 0)[0], f(0.425, 0)[2]
    hang = top + 0.022
    base = hang - 0.44
    with M.part("lantern", origin=(cx, hang, cz_)):
        with M.at((cx, 0, cz_), (0, 20, 0)):
            ring(0.026, 0.0048, (0, hang - 0.024, 0), "iron", seg=12, thick=5, tint="#ffffff")
            M.lathe([(0.105, 0), (0.112, 0.008), (0.040, 0.075), (0.036, 0.095), (0.020, 0.105), (0, 0.106)], (0, base + 0.285, 0), "iron", seg=4, rot=(0, 45, 0), tint="#ffffff")
            pillow((0, base + 0.318, 0), 0.066, 0.066, 0.060, seg=10, power=3.0, droop=0.018)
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


# ---------------------------------------------------------------- the snowman

SNOWMAN = (-6.50, 0.62)


def snowball(x, y, z, r, squash=0.94, seg=20, rings=12, seed=1.0):
    """A rolled ball: not round, with a few leaves of its own."""
    vs, fs = [], []
    for i in range(rings + 1):
        f = math.pi * i / rings
        for j in range(seg):
            a = math.pi + math.tau * j / seg  # the slit is behind it
            d = Vector((math.sin(f) * math.sin(a), -math.cos(f), math.sin(f) * math.cos(a)))
            k = 1 + 0.045 * mnoise(d * 1.6 + Vector((seed, 0, 0))) + 0.022 * mnoise(d * 4.2 + Vector((0, seed, 0)))
            vs.append((x + d.x * r * k, y + d.y * r * k * squash, z + d.z * r * k))
    for i in range(rings):
        for j in range(seg):
            k = (j + 1) % seg
            q = (i * seg + j, i * seg + k, (i + 1) * seg + k, (i + 1) * seg + j)
            fs.append(q[:1] + q[2:] if i == 0 else q[:3] if i == rings - 1 else q)
    M.mesh(vs, fs, "snow", smooth=True, soft=True, grid=(seg, True))


def board_shape(L, W, thick, tint, mat="white_gloss", nu=8, nv=16, rocker=0.05):
    """A surfboard standing on its tail, deck toward us; tint(s, t) with s
    across -1..1 and t from tail to nose 0..1."""
    for side in (1, -1):
        vs, ts, fs = [], [], []
        for j in range(nv + 1):
            t = j / nv
            w = W / 2 * (max(0.0, math.sin(math.pi * (0.10 + 0.90 * t) ** 0.92)) ** 0.62 if 0 < j < nv else 0.10 if j == 0 else 0.0)
            if j == 0:
                w = W * 0.20
            for i in range(nu + 1):
                s = i / nu * 2 - 1
                e = math.sqrt(max(0.0, 1 - s * s))
                h = thick / 2 * e * (0.55 + 0.45 * math.sin(math.pi * min(1, t + 0.12)))
                z = rocker * (2.0 * t - 0.8) ** 2 * (1 if t > 0.4 else 0.35)
                vs.append((s * w, L * t, z + side * h))
                ts.append(tint_of(tint(s, t) if side > 0 else "#fff3dc"))
        for j in range(nv):
            for i in range(nu):
                q = (j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i)
                fs.append(q if side > 0 else q[::-1])
        M.mesh(vs, fs, mat, tint=ts, smooth=True, grid=(nu + 1, False))


def snowman():
    """He was asked what he would do if it never thawed. He bought a board."""
    x, z = SNOWMAN
    y = Y(x, z) - 0.03
    snowball(x, y + 0.30, z, 0.375, 0.90, seed=2)
    snowball(x + 0.015, y + 0.795, z - 0.005, 0.268, 0.95, seg=18, rings=11, seed=5)
    hx, hy, hz = x + 0.045, y + 1.165, z + 0.005
    snowball(hx, hy, hz, 0.186, 0.97, seg=16, rings=10, seed=9)
    for i in range(9):  # lumps where he stands
        a = R.random() * 6.283
        r = R.uniform(0.04, 0.085)
        px, pz = x + math.cos(a) * 0.55, z + math.sin(a) * 0.50
        pillow((px, Y(px, pz) - 0.012, pz), r, r * 0.9, r * 0.8, seg=7, power=2)
    with M.at((hx, hy, hz), (4, -10, -5)):
        coal = "#ffffff"
        for s in (-1, 1):
            stone_ball((s * 0.062, 0.030, 0.168), 0.021, coal)
        for k in range(6):  # a small, dry smile
            a = math.radians(-128 + k * 15.5)
            stone_ball((math.cos(a) * 0.098, 0.030 + math.sin(a) * 0.105, 0.176 - 0.022 * abs(k - 2.5) / 2.5 - 0.004), 0.0095, coal)
        M.lathe([(0.026, 0), (0.027, 0.012), (0.021, 0.060), (0.0145, 0.115), (0.008, 0.160), (0, 0.172)], (0, -0.006, 0.170), "plaster", seg=9, rot=(82, 0, 8), tint=["#f08a3c", "#f08a3c", "#ea7a2e", "#f08a3c", "#e2702a", "#c9601f"])
    with M.part("snowman_hat", origin=(hx, hy + 0.10, hz)):
        with M.at((hx + 0.006, hy + 0.082, hz - 0.004), (-8, 0, -13)):
            coral, band = "#e8694f", "#f7e6c4"
            M.lathe([(0.176, 0.030), (0.262, -0.030), (0.268, -0.026), (0.264, -0.018), (0.183, 0.046), (0.180, 0.052), (0.176, 0.082), (0.174, 0.088), (0.156, 0.148), (0.146, 0.158), (0, 0.166)], (0, 0, 0), "cloth", seg=22, tint=[coral, coral, coral, coral, coral, band, band, coral, coral, coral, coral])
            pillow((0.01, 0.158, 0), 0.115, 0.115, 0.036, seg=11, power=2)
    # a scarf from somebody's grandmother
    green, cream = "#2f7a68", "#fff0d2"
    with M.at((x + 0.030, y + 1.012, z), (5, 0, -5)):
        n = 26
        P = [(-math.sin(math.tau * i / n) * 0.182, 0.012 * math.sin(math.tau * i / n * 2), -math.cos(math.tau * i / n) * 0.178) for i in range(n + 1)]
        vs, fs, ts = [], [], []
        for i, p in enumerate(P):
            for j in range(7):
                a = 6.283 * j / 7
                o = Vector((p[0], 0, p[2])).normalized()
                vs.append(Vector(p) + o * math.cos(a) * 0.042 + Vector((0, math.sin(a) * 0.060, 0)))
                ts.append(srgb(green if (i // 2) % 2 else cream))
        for i in range(n):
            for j in range(7):
                k = (j + 1) % 7
                fs.append((i * 7 + j, i * 7 + k, (i + 1) * 7 + k, (i + 1) * 7 + j))
        M.mesh(vs, fs, "cloth", tint=ts, smooth=True, grid=(7, True))
    def belly(px, py):  # how far forward the snow is there
        out = 0.0
        for bx, by, bz, r, q in ((x, y + 0.30, z, 0.375, 0.90), (x + 0.015, y + 0.795, z - 0.005, 0.268, 0.95)):
            out = max(out, bz - z + math.sqrt(max(0.0, r * r - (px - bx) ** 2 - ((py - by) / q) ** 2)))
        return out
    for k, (ox, sway, ln) in enumerate(((-0.075, -0.05, 0.44), (-0.135, -0.27, 0.36))):
        way = lambda s, t: (x + 0.03 + ox + sway * t**1.4 + (s - 0.5) * 0.105, y + 0.985 - ln * t + 0.05 * k * math.sin(t * 5))
        # it hangs straight down from wherever the belly holds it out
        drop = [max([0.205 + 0.028 * min(1, i / 2)] + [belly(*way(s, j / 12)) + 0.013 for j in range(i + 1) for s in (0, 0.5, 1)]) for i in range(13)]
        f = lambda s, t: (*way(s, t), z + float(np.interp(t * 12, range(13), drop)) + (0.004 + 0.005 * t) * (1 + math.sin(s * 5 + t * 7)) + 0.010 * k * t)
        rim = ((0, 0), (0.33, 1), (0.67, 1), (1, 0), (0.67, -1), (0.33, -1))  # thin at its edges, so it has no open side
        vs = [Vector(f(s, i / 12)) + Vector((0, 0, 0.0065 * o)) for i in range(13) for s, o in rim]
        M.mesh(vs, [(i * 6 + j, (i + 1) * 6 + j, (i + 1) * 6 + (j + 1) % 6, i * 6 + (j + 1) % 6) for i in range(12) for j in range(6)] + [tuple(range(72, 78))], "cloth",
               tint=[srgb(green if int(i / 12 * 7.99) % 2 else cream) for i in range(13) for _ in rim], smooth=True, grid=(6, True))
        for q in range(5):
            a = f(0.1 + q * 0.2, 1.0)
            M.tube([a, (a[0] + R.gauss(0, 0.006), a[1] - 0.045, a[2])], 0.0045, "cloth", seg=3, tint=cream, caps=False)
    for q in (0.10, -0.03, -0.15):
        stone_ball((x + 0.018, y + 0.795 + q, z + 0.262 - abs(q) * 0.12), 0.019, "#ffffff")
    # the arm that waves, and the arm that holds
    twig = dict(mat="old_timber", tint="#c79a7a")
    a = Vector((x - 0.24, y + 0.87, z + 0.02))
    P = [a, a + Vector((-0.17, 0.07, 0.03)), a + Vector((-0.30, 0.24, 0.05)), a + Vector((-0.37, 0.41, 0.05))]
    M.tube(P, [0.015, 0.013, 0.010, 0.005], seg=6, smooth_path=2, **twig)
    M.tube([P[2], P[2] + Vector((-0.11, 0.07, 0.02))], [0.008, 0.003], seg=4, **twig)
    M.tube([P[2].lerp(P[3], 0.5), P[2].lerp(P[3], 0.5) + Vector((0.07, 0.10, 0.02))], [0.007, 0.003], seg=4, **twig)
    b = Vector((x + 0.25, y + 0.90, z + 0.05))
    M.tube([b, b + Vector((0.12, -0.06, 0.10)), b + Vector((0.20, -0.20, 0.20)), b + Vector((0.115, -0.25, 0.265))], [0.015, 0.013, 0.010, 0.006], seg=6, smooth_path=2, **twig)
    M.tube([b + Vector((0.19, -0.20, 0.20)), b + Vector((0.21, -0.28, 0.25))], [0.008, 0.003], seg=4, **twig)

    def deco(s, t):
        if abs(s) < 0.10:
            return "#8a5a34"  # the stringer
        if 0.62 < t < 0.70 or 0.76 < t < 0.80:
            return "#e8694f"
        if t < 0.20:
            return "#2f8f8a"
        return "#fff0cf"
    with M.at((x + 0.375, y + 0.16, z + 0.155), (6, -16, -17)):
        board_shape(1.22, 0.30, 0.042, deco, nu=10, nv=20)
        M.box((0.010, 0.07, 0.085), (0, 0.13, -0.050), "white_gloss", tint="#2f8f8a", bevel=0.003)
    M.anchor("snowman", (hx, hy, hz))


def stone_ball(at, r, tint):
    """Coal: a small black many-sided thing."""
    with M.at(at, (R.random() * 90, R.random() * 90, 0)):
        M.lathe([(0, -r), (r * 0.85, -r * 0.45), (r, r * 0.25), (r * 0.55, r * 0.85), (0, r)], (0, 0, 0), "black_gloss", seg=6, tint=tint)


# ---------------------------------------------------------------- letterbox, birds, wood, sledge


def letterbox():
    x, z = -5.36, 0.98
    y = Y(x, z)
    M.box((0.085, 1.24, 0.085), (x, y + 0.36, z), "old_timber", rot=(0, 18, 3.0), tint="#ffe9cc", bevel=0.006)
    yellow = "#f0b43c"
    with M.at((x - 0.032, y + 0.975, z + 0.06), (0, 20, 3)):
        w, h, d = 0.235, 0.150, 0.40
        n = 9
        prof = [(-w / 2, 0), (w / 2, 0)] + [(math.cos(math.pi * i / n) * w / 2, h + math.sin(math.pi * i / n) * w / 2 * 0.86) for i in range(n + 1)]
        cutout(prof, d, "white_gloss", bevel=0.008, tint=yellow)
        door = [(px * 0.86, 0.016 + py * 0.90) for px, py in prof]
        cutout(door, 0.014, "white_gloss", bevel=0.004, tint="#fff3d8", at=(0, 0, d / 2 + 0.006), back=False)
        M.box((0.125, 0.012, 0.006), (0, h + 0.052, d / 2 + 0.015), "iron", tint="#ffffff", bevel=0.001)
        M.text("HUGO", 0.074, (0, h - 0.045, d / 2 + 0.0155), "white_gloss", depth=0.005, tint="#c93f2c")
        with M.at((0.016, h + 0.083, d / 2 + 0.018), (12, 0, 11)):  # a letter that did not fit
            M.box((0.115, 0.080, 0.003), (0, 0, 0), "plaster", tint="#e9c48a", bevel=0)
            M.box((0.022, 0.026, 0.002), (0.040, 0.021, 0.0022), "plaster", tint="#c93f2c", bevel=0, skip="k")
            for q in (0.0, -0.014):
                M.box((0.050, 0.004, 0.001), (-0.010, q, 0.0020), "plaster", tint="#5b4a3a", bevel=0, skip="k")
        M.box((0.012, 0.19, 0.006), (w / 2 + 0.010, h + 0.10, 0.02), "white_gloss", tint="#c93f2c", bevel=0.001)
        M.box((0.006, 0.060, 0.085), (w / 2 + 0.010, h + 0.170, 0.055), "white_gloss", tint="#c93f2c", bevel=0.001)
        pillow((0, h + 0.085, -0.005), 0.108, 0.205, 0.120, seg=16, power=4.0, rings=5, droop=0.02)
    M.anchor("letterbox", (x, y + 1.2, z + 0.2))


def small_bird(body, breast, cap, scale=1.0, beak="#3a3634"):
    """Turned and carved, 14 cm, facing +x."""
    with M.at(scale=scale):
        M.lathe([(0, -0.072), (0.026, -0.060), (0.045, -0.026), (0.050, 0.012), (0.040, 0.048), (0.020, 0.070), (0, 0.076)], (0, 0.050, 0), "white_gloss", seg=12, rot=(0, 0, -62), tint=[body, body, body, breast, breast, breast, breast])
        M.ball(0.034, (0.040, 0.094, 0), "white_gloss", seg=12, rings=8, tint=cap)
        M.lathe([(0.012, 0), (0.007, 0.012), (0, 0.022)], (0.070, 0.092, 0), "white_gloss", seg=6, rot=(0, 0, -96), tint=beak)
        M.box((0.085, 0.007, 0.028), (-0.088, 0.022, 0), "white_gloss", rot=(0, 0, 20), tint=cap, bevel=0.002)
        for s in (-1, 1):
            M.ball(0.0052, (0.052, 0.102, s * 0.028), "black_gloss" if cap != "#22252c" else "white_gloss", seg=5, rings=4)
            wing = [(-0.075, 0.0), (-0.020, -0.020), (0.030, -0.006), (0.026, 0.016), (-0.020, 0.018)]
            with M.at((-0.012, 0.056, s * 0.043), (s * 14, 0, 24), (1, 1, s)):
                cutout(wing, 0.008, "white_gloss", bevel=0.002, tint="#5b6670", back=False)
            M.tube([(0.004, 0.012, s * 0.012), (0.006, -0.010, s * 0.013)], 0.003, "white_gloss", seg=4, tint=beak, caps=False)


def bird_table():
    """The only restaurant for miles. Open all winter."""
    x, z = -8.36, -0.72
    y = Y(x, z)
    M.tube([(x + 0.01, y - 0.2, z), (x, y + 0.6, z), (x - 0.012, y + 1.16, z)], [0.040, 0.036, 0.034], "land_birch", seg=8, tint="#ffffff", caps=False)
    with M.at((x - 0.012, y + 1.16, z), (0, 18, -1.5)):
        W, D = 0.50, 0.36
        for i in range(4):
            M.box((W, 0.016, D / 4 - 0.004), (0, 0.008, -D / 2 + (i + 0.5) * D / 4), "pine", tint="#d8b48c", bevel=0.002, vary=0.08)
        for sx in (-1, 1):
            M.box((0.014, 0.036, D + 0.02), (sx * W / 2, 0.022, 0), "pine", tint="#e8c49c", bevel=0.002)
        for sz in (-1, 1):
            M.box((W + 0.02, 0.036, 0.014), (0, 0.022, sz * D / 2), "pine", tint="#e8c49c", bevel=0.002)
        for sx in (-1, 1):
            for sz in (-1, 1):
                M.box((0.022, 0.25, 0.022), (sx * (W / 2 - 0.035), 0.135, sz * (D / 2 - 0.03)), "pine", tint="#c99f74", bevel=0.002, skip="tb")
        for s in (-1, 1):  # the roof, two boards a side
            for k in range(2):
                M.box((W + 0.14, 0.012, 0.165), (0, 0.375 - 0.060 - k * 0.090, s * (0.068 + k * 0.135)), "falu_red", rot=(s * 34, 0, 0), bevel=0.002, grain="x", tint="#ffffff", vary=0.08)
        for sx in (-1, 1):
            M.mesh([(sx * (W / 2 - 0.02), 0.262, -0.155), (sx * (W / 2 - 0.02), 0.262, 0.155), (sx * (W / 2 - 0.02), 0.365, 0)], [(0, 1, 2) if sx < 0 else (2, 1, 0)], "falu_red", tint="#ffffff")
        # snow on it, thick as a duvet, slipping a little on this side
        n, m = 9, 8
        g = []
        for i in range(n + 1):
            u = i / n * 2 - 1
            e = math.sqrt(max(0, 1 - abs(u) ** 7))
            for j in range(m + 1):
                v = j / m * 2 - 1
                zz = v * (0.222 + 0.03 * (v > 0))
                roof = 0.368 - abs(zz) * 0.675
                t = 0.112 * e * math.sqrt(max(0, 1 - abs(v) ** 5)) * (1 + 0.25 * mnoise((u * 2, v * 2, 3)))
                g.append((u * (W / 2 + 0.066), roof - 0.005 + t + 0.018 * (abs(zz) < 0.03) * e, zz))
        M.mesh(g, [(i * (m + 1) + j, i * (m + 1) + j + 1, (i + 1) * (m + 1) + j + 1, (i + 1) * (m + 1) + j) for i in range(n) for j in range(m)], "snow", smooth=True, soft=True, grid=(m + 1, False))
        for i in range(26):  # seed
            M.box((0.007, 0.004, 0.005), (R.uniform(-0.18, 0.2), 0.019, R.uniform(-0.12, 0.14)), "plaster", rot=(0, R.uniform(0, 90), 0), tint=R.choice(("#c79a5a", "#4a3a2c", "#e3c080")), bevel=0, skip="b")
        for q in (-0.12, 0.10):  # tallow balls in a net
            M.tube([(q, 0.29, 0.17), (q, 0.20, 0.17)], 0.0018, "cloth", seg=3, tint="#d84f3a", caps=False)
            M.ball(0.028, (q, 0.172, 0.17), "plaster", seg=9, rings=6, tint="#d9bd8c")
        with M.part("bird", origin=(0.155, 0.040, D / 2)):  # the bullfinch, who thinks he owns it
            with M.at((0.155, 0.045, D / 2), (0, -200, 0)):
                small_bird("#6f7a84", "#e2523a", "#22252c")
        M.anchor("bird", (0.155, 0.12, D / 2))
        with M.at((-0.135, 0.018, -0.02), (0, 28, 0), 0.78):
            small_bird("#7f9a5a", "#f0d24a", "#3f7fb8")
    M.anchor("birdtable", (x, y + 1.35, z))


def log_end(r, seg=9):
    """The face of a sawn birch: bark, pale wood, a darker heart."""
    return [(r, "#fff8ee"), (r * 0.93, "#6f5a4c"), (r * 0.90, "#f3cf9c"), (r * 0.55, "#e6b67c"), (r * 0.22, "#c98f58"), (0, "#b87d48")]


def log(at, r, L, rot=(0, 0, 0), seg=9, both=False, tint=None):
    """A birch log along z, its sawn end toward us."""
    M.lathe([(r * 1.02, -L / 2), (r * 0.98, L / 2 - 0.003)], at, "land_birch", seg=seg, rot=(90 + rot[0], rot[1], rot[2]), tint=tint or R.choice(BARK)) if False else None
    with M.at(at, rot):
        with M.at((0, 0, 0), (90, 0, 0)):
            M.lathe([(r * 1.02, -L / 2), (r, L / 2 - 0.004)], (0, 0, 0), "land_birch", seg=seg, tint=tint or R.choice(BARK))
            e = log_end(r)
            M.lathe([(q, L / 2 - (0.004 if i == 0 else 0)) for i, (q, _) in enumerate(e)], (0, 0, 0), "plaster", seg=seg, tint=[c for _, c in e])
            if both:
                M.lathe([(0, -L / 2), (r * 1.02, -L / 2)], (0, 0, 0), "plaster", seg=seg, tint=["#b87d48", "#f3cf9c"])


def split_log(at, r, L, rot=(0, 0, 0)):
    """A quarter of a log: bark on the round, pale wood on the two clean faces."""
    n = 5
    arc = [(math.cos(math.radians(-45 + 90 * i / n)) * r, math.sin(math.radians(-45 + 90 * i / n)) * r) for i in range(n + 1)]
    ring_ = [(-r * 0.12, 0)] + arc
    m = len(ring_)
    vs = [(a - r * 0.45, b, s * L / 2) for s in (-1, 1) for a, b in ring_]
    with M.at(at, rot):
        M.mesh(vs, [(i, i + 1, m + i + 1, m + i) for i in range(1, m - 1)], "land_birch", tint="#ffffff", grain="z")
        M.mesh(vs, [(0, 1, m + 1, m), (m - 1, 0, m, 2 * m - 1), tuple(range(m, 2 * m)), tuple(range(m - 1, -1, -1))], "pine", tint="#ffe2b8", grain="z")


def woodpile():
    """Next winter's warmth, stacked by a person with a system."""
    x0, z0 = 9.35, -2.25
    y = Y(x0, z0) - 0.03
    with M.at((x0, y, z0), (0, -11, 0)):
        W = 1.62
        for sx in (-1, 1):
            for q in (-1, 1):
                M.tube([(sx * (W / 2 + 0.05), -0.2, q * 0.13), (sx * (W / 2 + 0.05) + sx * 0.03, 1.04, q * 0.13)], [0.030, 0.026], "old_timber", seg=6, tint="#fff0dc")
        for q in (-1, 1):
            M.tube([(-W / 2 - 0.12, 0.035, q * 0.13), (W / 2 + 0.12, 0.035, q * 0.13)], 0.040, "old_timber", seg=6, tint="#e8dccb")
        # logs settle into the gaps of the row below
        tops = np.full(60, 0.075)
        xs = np.linspace(-W / 2, W / 2, 60)
        for _ in range(58):
            r = R.uniform(0.046, 0.088)
            best = None
            for k in range(16):
                c = R.uniform(-W / 2 + r, W / 2 - r)
                m = np.abs(xs - c) < r
                yc = float((tops[m] + np.sqrt(np.maximum(r * r - (xs[m] - c) ** 2, 0))).max())
                if best is None or yc < best[0]:
                    best = (yc, c, m)
            yc, c, m = best
            if yc + r > 0.98:
                continue
            tops[m] = np.maximum(tops[m], yc + np.sqrt(np.maximum(r * r - (xs[m] - c) ** 2, 0)))
            dz = R.uniform(-0.025, 0.030)
            if R.random() < 0.72:
                log((c, yc, dz), r, 0.42, (0, R.gauss(0, 1.5), R.random() * 360), seg=8 if r < 0.065 else 9)
            else:
                split_log((c, yc, dz), r * 1.22, 0.42, (0, 0, R.choice((90, 200, -30, 60))))
        # its snow follows the logs' tops
        n = 16
        g = []
        for i in range(n + 1):
            u = i / n * 2 - 1
            h = np.interp(u * W / 2, xs, blur1(tops, 5))
            h = max(h, np.interp(math.copysign(0.86, u) * W / 2, xs, blur1(tops, 5)) - 0.05)  # it does not run down the end
            e = math.sqrt(max(0, 1 - abs(u) ** 8))
            for j, (vz, vy) in enumerate(((-0.235, -0.02), (-0.24, 0.06), (-0.17, 0.125), (0.0, 0.15), (0.16, 0.13), (0.238, 0.07), (0.246, 0.02), (0.228, -0.022))):
                g.append((u * (W / 2 + 0.05), h - 0.015 + vy * e * (1 + 0.22 * mnoise((u * 3.1, j * 0.6, 7))) , vz * (1 + 0.06 * mnoise((u * 4, j, 2)))))
        m = 8
        M.mesh(g, [(i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j) for i in range(n) for j in range(m)], "snow", smooth=True, soft=True, grid=(m, True))
    for x, z, t, ti in ((8.15, -1.95, 25, 8), (10.45, -1.75, -40, 5)):  # two that rolled away
        split_log((x, Y(x, z) + 0.030, z), 0.085, 0.36, (ti, t, R.uniform(-40, 40)))
    M.anchor("woodpile", (x0, y + 1.0, z0))


def blur1(a, r):
    k = np.exp(-np.linspace(-2, 2, 2 * r + 1) ** 2)
    return np.convolve(np.pad(a, r, mode="edge"), k / k.sum(), "valid")


def sledge():
    """On its way in with an armful of birch. It has stopped to look at the
    snow lantern."""
    x, z = 5.88, -0.45
    y = Y(x, z)
    with M.at((x, y, z), (0, -157, 0)):
        side = [(-0.42, 0.0), (0.36, 0.0), (0.47, 0.045), (0.53, 0.13), (0.52, 0.215), (0.485, 0.235), (0.475, 0.205), (0.475, 0.13), (0.42, 0.075), (0.33, 0.045), (0.24, 0.05), (0.22, 0.20), (0.16, 0.20), (0.15, 0.05), (-0.20, 0.05), (-0.22, 0.20), (-0.28, 0.20), (-0.30, 0.05), (-0.42, 0.045)]
        for s in (-1, 1):
            cutout(side, 0.026, "pine", bevel=0.004, tint="#ffd7a4", at=(0, 0, s * 0.165))
            M.box((0.80, 0.006, 0.020), (-0.03, -0.002, s * 0.165), "tin", bevel=0.001)
        for q in (0.19, -0.25):
            M.box((0.034, 0.026, 0.36), (q, 0.205, 0), "pine", tint="#e8bf8c", bevel=0.004)
        for k in range(5):
            M.box((0.86, 0.016, 0.052), (-0.02, 0.227, -0.132 + k * 0.066), "white_gloss" if k in (0, 4) else "pine", tint="#c93f2c" if k in (0, 4) else "#ffdcb0", bevel=0.003, grain="x")
        M.tube([(0.485, 0.22, -0.165), (0.60, 0.12, -0.10), (0.74, 0.02, 0.02), (0.72, 0.015, 0.14), (0.60, 0.10, 0.17), (0.485, 0.22, 0.165)], 0.0075, "cloth", seg=5, tint="#d9bf94", smooth_path=3, caps=False)
        for i, (q, h, r) in enumerate(((-0.10, 0.285, 0.056), (0.02, 0.288, 0.060), (0.13, 0.282, 0.052), (-0.04, 0.378, 0.055), (0.075, 0.376, 0.052), (0.015, 0.462, 0.047))):
            with M.at((-0.03, h, q - 0.015), (0, 90, 0)):
                log((0, 0, R.uniform(-0.03, 0.03)), r, 0.40, (0, R.gauss(0, 3), R.random() * 360), seg=8, both=True)
        for q in (-0.13, 0.10):
            M.tube([(q, 0.235, -0.175), (q, 0.36, -0.165), (q + 0.01, 0.485, -0.02), (q, 0.40, 0.125), (q, 0.235, 0.165)], 0.0065, "cloth", seg=4, tint="#d9bf94", smooth_path=2, caps=False)
    M.anchor("sledge", (x, y + 0.4, z))


GLOW = M.material("land_glow", c="snow", n="snow", color="#ffffff", emit="#ffa04a", gain=0.13, wake=True, lit=True)


def snow_lantern():
    """A pile of snowballs with a candle inside: every child's first building."""
    x, z = 6.30, 1.32
    y = Y(x, z) - 0.01
    r = 0.074
    a0 = 0.3
    for k, (q, n) in enumerate(((0.300, 12), (0.262, 11), (0.212, 9), (0.156, 7), (0.092, 4), (0.0, 1))):
        for i in range(n):
            a = a0 + 6.283 * i / n + R.gauss(0, 0.03)
            rr = r * R.uniform(0.93, 1.07)
            M.ball(rr, (x + math.cos(a) * q, y + 0.06 + k * 0.108 + R.gauss(0, 0.004), z + math.sin(a) * q), GLOW if k < 5 else "snow", seg=8, rings=5, squash=R.uniform(0.90, 1.0), rot=(R.uniform(-40, 40), R.uniform(0, 40), R.uniform(-40, 40)))
        a0 += 3.1416 / n + 0.12
    M.lathe([(0.022, 0), (0.021, 0.075), (0, 0.078)], (x, y + 0.01, z), "plaster", seg=8, tint="#fff2d6")
    M.lathe([(0, -0.02), (0.010, -0.010), (0.0125, 0.004), (0, 0.045)], (x, y + 0.12, z), "bulb", seg=7)
    M.light("lamp", (x, y + 0.16, z), watts=26, color="#ffac55", radius=0.035)
    M.anchor("snowlantern", (x, y + 0.14, z))
    for _ in range(5):  # snowballs left over
        a, q = R.uniform(-0.6, 3.6), R.uniform(0.5, 0.75)
        px, pz = x + math.cos(a) * q, min(z + math.sin(a) * q * 0.7, 1.86)
        M.ball(0.062, (px, Y(px, pz) + 0.035, pz), "snow", seg=8, rings=6)


# ---------------------------------------------------------------- the ice


def ice():
    """Where the sea drips out of the first floor it freezes, all winter long:
    a mound like candle wax, and a pool the falling water keeps open."""
    g = random.Random(6)
    x0, z0 = ICE
    y0 = Y(x0, z0) - 0.03
    rx, rz = 0.68, 0.56
    base = lambda t: 0.50 * (1 - t) ** 0.80 + 0.02 * (1 - t)
    # it has grown by running over and stopping, a tongue at a time
    tongues = []
    for i in range(46):
        t = 0.10 + 0.90 * ((i + 0.5) / 46) ** 0.62
        a = i * 2.39996 + g.uniform(-0.25, 0.25)
        long = g.uniform(0.17, 0.30) * (0.65 + 0.5 * t)
        tongues.append((t, a, long, g.uniform(0.070, 0.125), g.uniform(0.085, 0.165)))
    nr, na = 17, 46
    P = np.zeros((nr + 1, na, 3))
    for i in range(nr + 1):
        t = i / nr
        for j in range(na):
            a = 6.2832 * (j + 0.5 * (i % 2)) / na
            q = t * (1 + 0.09 * math.sin(3 * a + 1.0) + 0.06 * math.sin(5 * a + 2.0) + 0.03 * math.sin(11 * a))
            x, z = math.cos(a) * q * rx, math.sin(a) * q * rz
            hs = [base(min(t, 1))]
            for tt, ta, long, wide, up in tongues:
                cx, cz_ = math.cos(ta) * tt * rx * 0.92, math.sin(ta) * tt * rz * 0.92
                u = ((x - cx) * math.cos(ta) + (z - cz_) * math.sin(ta)) / long
                v = (-(x - cx) * math.sin(ta) + (z - cz_) * math.cos(ta)) / wide
                k = 1 - u * u - v * v
                if k > 0:
                    hs.append(base(tt) + up * math.sqrt(k) - 0.055 - 0.16 * u * long * 2)
            m = max(hs)
            h = m + math.log(sum(math.exp((e - m) * 120) for e in hs)) / 120 - 0.005
            h -= 0.085 * math.exp(-((t / 0.13) ** 2))  # the bowl the drops have made
            P[i, j] = (x0 + x, y0 + (h if i < nr else -0.04), z0 + z)
    fs = [(i * na + j, i * na + (j + 1) % na, (i + 1) * na + (j + 1) % na, (i + 1) * na + j) for i in range(1, nr) for j in range(na)]
    fs += [(na + j, 0, na + (j + 1) % na) for j in range(na)]
    fs = [f if (Vector(P.reshape(-1, 3)[f[1]]) - Vector(P.reshape(-1, 3)[f[0]])).cross(Vector(P.reshape(-1, 3)[f[2]]) - Vector(P.reshape(-1, 3)[f[0]])).y > 0 else f[::-1] for f in fs]
    M.mesh([tuple(q) for q in P.reshape(-1, 3)], fs, "ice", smooth=True, soft=True)
    for i in range(9):  # drops that froze where they were thrown, one on another
        a, q = i * 0.75 + g.uniform(-0.2, 0.2), g.uniform(0.98, 1.22)
        px, pz = x0 + math.cos(a) * q * rx, z0 + math.sin(a) * q * rz
        if pz < FRONT - 0.1:
            r, h = g.uniform(0.028, 0.050), g.uniform(0.05, 0.16)
            M.lathe([(r * 1.5, -0.02), (r, 0.02), (r * 0.72, h * 0.45), (r * 0.86, h * 0.62), (r * 0.55, h * 0.9), (0, h)], (px, Y(px, pz), pz), "ice", seg=8)
    for _ in range(20):  # where it spits
        a, q = g.random() * 6.283, g.uniform(1.1, 1.8)
        px, pz = x0 + math.cos(a) * q * rx, z0 + math.sin(a) * q * rz
        if pz < FRONT - 0.05 and px > 3.7:
            r = g.uniform(0.014, 0.040)
            M.lathe([(r, -0.01), (r * 0.8, r * 0.5), (0, r * 0.75)], (px, Y(px, pz) - 0.002, pz), "ice", seg=6)
    M.anchor("splash", (x0 + 0.02, float(P[1, :, 1].mean()) + 0.03, z0))
    # the pool
    px, pz = POOL
    n = 22
    yy = Y(px, pz) + 0.062
    rim = [(px + math.cos(6.283 * k / n) * 0.40 * (1 + 0.08 * math.sin(3 * k * 6.283 / n + 1)), yy, pz + math.sin(6.283 * k / n) * 0.30 * (1 + 0.08 * math.sin(2 * k * 6.283 / n))) for k in range(n)]
    M.mesh([(px, yy, pz)] + rim, [(0, 1 + (k + 1) % n, 1 + k) for k in range(n)], "ice", smooth=True)
    M.anchor("pool", (px, yy, pz), rx=0.40, rz=0.30)
    overflow(g)


def overflow(g):
    """And one night, at minus twenty, it went over the edge."""
    cx = 5.07
    drips = []  # x, how far the sheet reaches down there, length, thickness
    x = cx - 0.56
    while x < cx + 0.60:
        k = max(math.exp(-(((x - c) / w) ** 2)) * q for c, w, q in ((cx - 0.10, 0.13, 1.0), (cx + 0.25, 0.09, 0.72), (cx - 0.40, 0.07, 0.40), (cx + 0.47, 0.06, 0.30)))
        big = g.random() < 0.40
        drips.append((x, (0.03 + 0.16 * k) * g.uniform(0.6, 1.2), (0.07 + 0.80 * k * (1 if big else 0.55)) * g.uniform(0.6, 1.1), (0.024 if big else 0.012) + 0.016 * k * (1 if big else 0.4)))
        x += (0.052 if big else 0.030) + g.uniform(0.0, 0.035)
    n = 40
    rows = []
    prof = ((0.0, 1.66), (0.30, 1.86), (0.62, 2.05), (0.86, 2.17), (1.0, 2.285), (1.0, 2.352), (1.0, 2.372), (1.0, 2.345))
    for k, (grow, dz) in enumerate(prof):
        for i in range(n + 1):
            u = i / n * 2 - 1
            wide = (0.30, 0.42, 0.52, 0.58, 0.61, 0.60, 0.56, 0.50)[k]
            x = cx + (0.12 if k < 2 else 0.05 * (1 - grow)) + u * wide * (1 + 0.05 * mnoise((k * 0.8, u, 2)))
            top = float(snow_y(np.array([x]), np.array([min(dz, FRONT)]))[0])
            edge = 1 - abs(u) ** 6
            thin = 1 - 0.75 * abs(u) ** 3  # it wears out toward the ends
            if k < 4:
                y = top + 0.020 * edge + 0.012 * mnoise((x * 7, dz * 6, 1)) - 0.012 * (1 - edge)
            else:
                y = top + 0.012 * edge + (0, -0.016, -0.066, -0.145)[k - 4] * (0.35 + 0.65 * thin) + 0.010 * mnoise((x * 6, k, 1))
                if k == 7:
                    y -= max(d * math.exp(-(((x - q) / (w * 1.2)) ** 2)) for q, d, _, w in drips)
            z = dz + (0.016 * mnoise((x * 9, k * 0.6, 4)) - 0.030 * abs(u) ** 5) * (k > 3)
            rows.append((x, y, z))
    fs = [(k * (n + 1) + i, (k + 1) * (n + 1) + i, (k + 1) * (n + 1) + i + 1, k * (n + 1) + i + 1) for k in range(len(prof) - 1) for i in range(n)]
    M.mesh(rows, fs, "ice", smooth=True, soft=True)
    for x, d, L, w in drips:
        u = abs(x - cx) / 0.50
        if u > 0.93:
            continue  # nothing there to hang from
        top = float(snow_y(np.array([x]), np.array([FRONT]))[0]) + max(-0.105 - d * 0.55, 0.035 - 0.145 * (1 - 0.49 * u**3) - d)
        q = [(0.0, 1.05), (0.12, 1.0), (0.30, 0.78), (0.42, 0.84), (0.62, 0.55), (0.80, 0.36), (1.0, 0.05)]
        dx, dz = g.gauss(0, 0.004), g.uniform(-0.006, 0.004)
        M.tube([(x + dx * t, top - L * t, 2.336 + dz - 0.012 * t) for t, _ in q], [w * k for _, k in q], "ice", seg=6, caps=False)


def smooth_(t):
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- small company


def hare():
    """It has found the molehill and is waiting for an explanation."""
    x, z = 8.93, 1.50
    y = Y(x, z) - 0.015
    white, grey = "#fff6ec", "#d8c8ba"
    with M.part("hare", origin=(x, y, z)):
        with M.at((x, y, z), (0, 196, 0), 1.12):
            M.lathe([(0, -0.13), (0.060, -0.115), (0.090, -0.05), (0.088, 0.02), (0.066, 0.09), (0.040, 0.125), (0, 0.135)], (-0.02, 0.115, 0), "white_gloss", seg=12, rot=(0, 0, -52), tint=white)
            M.ball(0.074, (-0.075, 0.082, 0), "white_gloss", seg=12, rings=8, squash=1.0, tint=white)
            M.lathe([(0, -0.052), (0.036, -0.036), (0.046, -0.004), (0.036, 0.032), (0.020, 0.052), (0, 0.058)], (0.092, 0.236, 0), "white_gloss", seg=11, rot=(0, 0, -78), tint=[white, white, white, white, grey, grey])
            for s in (-1, 1):
                ear = [(0, 0), (0.012, 0.018), (0.015, 0.060), (0.010, 0.108), (0, 0.128), (-0.010, 0.108), (-0.014, 0.060), (-0.011, 0.018)]
                with M.at((0.066, 0.262, s * 0.018), (s * 9, s * 58, 14)):
                    cutout(ear, 0.012, "white_gloss", bevel=0.004, tint=white)
                    M.mesh([(q * 0.55, 0.012 + w * 0.80, 0.0065) for q, w in ear], [tuple(range(8))], "white_gloss", tint="#e8b4a4")
                    M.lathe([(0.009, 0), (0.006, 0.010), (0, 0.014)], (0, 0.118, 0), "white_gloss", seg=6, tint="#2c2a2c")
                M.ball(0.0075, (0.108, 0.250, s * 0.0335), "black_gloss", seg=6, rings=5)
                M.tube([(0.058, 0.130, s * 0.034), (0.072, 0.060, s * 0.036), (0.082, 0.010, s * 0.034)], [0.022, 0.016, 0.014], "white_gloss", seg=7, tint=white)
                M.ball(0.030, (-0.020, 0.022, s * 0.058), "white_gloss", seg=8, rings=6, squash=0.62, tint=white)
            M.ball(0.026, (-0.148, 0.075, 0), "white_gloss", seg=8, rings=6, tint=white)
    M.anchor("hare", (x, y + 0.25, z))


def weeds():
    """Last summer, standing up through the snow."""
    for x, z, h in ((-10.6, 0.95, 0.95), (-10.15, 1.35, 0.72), (9.75, 0.35, 0.90), (-3.42, -2.15, 0.62), (7.95, -2.75, 1.00), (3.95, -2.2, 0.85), (-9.0, -3.05, 0.9)):
        y = Y(x, z)
        lx = R.uniform(-0.09, 0.09)
        top = Vector((x + lx, y + h, z))
        M.tube([(x, y - 0.05, z), (x + lx * 0.35, y + h * 0.55, z), top], [0.0085, 0.007, 0.005], "plaster", seg=4, tint="#a58764", caps=False)
        for k in range(9):
            a = 6.283 * k / 9 + R.random()
            q = R.uniform(0.075, 0.12)
            e = top + Vector((math.cos(a) * q, 0.055 + R.uniform(-0.01, 0.015), math.sin(a) * q))
            M.tube([top, e], [0.0035, 0.0022], "plaster", seg=3, tint="#a58764", caps=False)
            M.lathe([(0.020, 0), (0.021, 0.008), (0, 0.026)], e, "snow", seg=5)
        for s in (0.5, 0.72):
            a = R.random() * 6.283
            p = Vector((x + lx * s, y + h * s, z))
            e = p + Vector((math.cos(a) * 0.13, 0.11, math.sin(a) * 0.13))
            M.tube([p, e], [0.005, 0.003], "plaster", seg=3, tint="#a58764", caps=False)
            M.lathe([(0.026, 0), (0.027, 0.008), (0, 0.028)], e, "snow", seg=5)
    for _ in range(13):  # tufts of grass by the edge and under the fence
        x = R.choice((R.uniform(-10.5, -4.6), R.uniform(5.9, 10.8)))
        z = R.choice((R.uniform(1.3, 1.95), R.uniform(-3.9, -3.3)))
        if abs(x - POOL[0]) < 0.7 or near(x, z, -6.6, -5.3, 0.2, 1.4) < 0.2 or abs(float(along(PATH, np.array([x]), np.array([z]))[0][0])) < 0.5:
            continue
        y = Y(x, z)
        for _ in range(9):
            a, h = R.random() * 6.283, R.uniform(0.14, 0.32)
            dx, dz = math.cos(a) * h * 0.55, math.sin(a) * h * 0.4
            w = 0.0045
            P = [(x + dx * 0.05, y - 0.02, z), (x + dx * 0.35, y + h * 0.62, z + dz * 0.35), (x + dx, y + h * 0.86, z + dz)]
            M.mesh([(P[0][0] - w, P[0][1], P[0][2]), (P[0][0] + w, P[0][1], P[0][2]), (P[1][0] + w * 0.8, P[1][1], P[1][2]), (P[1][0] - w * 0.8, P[1][1], P[1][2]), P[2]], [(0, 1, 2, 3), (3, 2, 4)], "plaster", look=(0, 0, 1), tint=R.choice(("#d9bd84", "#c4a468", "#e6cf9a")))


# ================================================================ stand-ins


WINDOWS = ((-1, 0.80, 1.58), (1, -0.95, 1.62))  # the shell's side windows: side, z, y; 0.92 x 1.08


def standins():
    """The house as a plain box, so that it shades the snow in the bake. Its
    side windows are cut out and barred, to throw their pattern on the snow."""
    red, ochre, grey = (0.30, 0.06, 0.03), (0.62, 0.36, 0.08), (0.35, 0.34, 0.33)
    M.standin(*block(-2.9, 2.9, -0.5, 0.2, -2.4, 2.19), grey)
    M.standin(*block(-2.76, 2.76, 0.2, 2.75, -2.36, 2.2, skip="flr"), red)
    for side, wz, wy in WINDOWS:
        x, z0, z1, y0, y1 = side * 2.76, wz - 0.46, wz + 0.46, wy - 0.54, wy + 0.54
        rects = [(-2.36, z0, 0.2, 2.75), (z1, 2.2, 0.2, 2.75), (z0, z1, 0.2, y0), (z0, z1, y1, 2.75), (wz - 0.045, wz + 0.045, y0, y1)]
        rects += [(z0, z1, y - 0.016, y + 0.016) for y in (y0 + 0.37, y0 + 0.72)]
        for a, b, c, d in rects:
            M.standin([(x, c, a), (x, c, b), (x, d, b), (x, d, a)], [(0, 1, 2, 3)], red)
    M.standin(*block(-3.06, 4.16, 2.75, 6.65, -2.36, 2.2, skip="f"), ochre)
    roof = [(-3.35, 7.15, 2.35), (0, 10.15, 2.35), (3.35, 7.15, 2.35), (-3.35, 7.15, -2.5), (0, 10.15, -2.5), (3.35, 7.15, -2.5), (-2.8, 6.65, 2.2), (2.8, 6.65, 2.2), (-2.8, 6.65, -2.4), (2.8, 6.65, -2.4)]
    M.standin(roof, [(0, 1, 4, 3), (1, 2, 5, 4), (3, 4, 5), (6, 0, 3, 8), (2, 7, 9, 5), (3, 5, 9, 8)], (0.6, 0.62, 0.66))
    M.standin(*block(-4.6, 4.6, -3.45, -0.46, -2.7, 2.1, skip="f"), (0.10, 0.05, 0.035))
    grown_trees() if "--trees" in sys.argv or "--preview" not in sys.argv else plain_trees()


def plain_trees():
    """Trees as three stacked cones: enough for a quick look."""
    tall, wide = {"a": 8.6, "b": 6.8, "c": 5.2}, {"a": 1.75, "b": 1.75, "c": 1.35}
    for x, y, z, kind, scale, turn in TREES:
        vs, fs = [], []
        for k, (lo, hi, w) in enumerate(((0.05, 0.50, 1.0), (0.32, 0.76, 0.72), (0.60, 1.0, 0.42))):
            n = len(vs)
            vs += [(math.cos(a * 0.6283) * wide[kind] * w * (0.86 if a % 2 else 1.06), tall[kind] * lo, math.sin(a * 0.6283) * wide[kind] * w * (0.86 if a % 2 else 1.06)) for a in range(10)] + [(0, tall[kind] * hi, 0)]
            fs += [(n + a, n + 10, n + (a + 1) % 10) for a in range(10)]
        M.standin(vs, fs, (0.16, 0.19, 0.19), at=(x, y, z), scale=scale)


def grown_trees():
    """The real ones: for the bake, and with --trees to look at."""
    import spruce

    kinds = {k: spruce.raw(k) for k in "abc"}
    for x, y, z, kind, scale, turn in TREES:
        for i, (verts, faces, color) in enumerate(kinds[kind]):
            M.standin(verts, faces, color, at=(x, y, z), turn=math.degrees(turn), scale=scale, share=f"tree {kind}{i}")


# ================================================================ the forest


def forest():
    """Where the spruces of modules/spruce.py stand: a loose wood to the left
    and right and along the hills, and a gap behind the house to the right,
    where the last of the light comes through."""
    g = random.Random(12)
    chosen = [  # the ones that make the picture
        (-13.0, -1.8, "a", 0.92), (-14.6, 0.55, "b", 0.95), (-11.7, -5.9, "b", 1.02), (-9.9, -9.0, "a", 1.00), (-14.9, -4.6, "c", 1.05),
        (13.6, -3.9, "a", 1.00), (14.5, 0.10, "b", 0.98), (11.9, -6.9, "b", 0.96), (15.2, -2.1, "c", 0.95), (9.0, -9.7, "c", 1.08),
        (-6.2, -10.4, "b", 1.06), (-3.7, -11.6, "a", 0.98), (-1.6, -10.3, "c", 0.94), (-12.7, 1.25, "c", 0.62), (13.2, 1.35, "c", 0.55),
        (-7.6, -8.7, "c", 0.70), (10.7, -10.9, "a", 1.04), (-0.2, -12.6, "b", 0.92)]
    spots = [(x, z, k, s) for x, z, k, s in chosen]
    tries = 0
    while len(spots) < 45 and tries < 6000:
        tries += 1
        x, z = g.uniform(-15.7, 15.7), g.uniform(-14.6, 1.2)
        out = max(abs(x) - 11.3, -8.6 - z)  # how far into the wood
        if out < 0 or g.random() > 0.35 + 0.4 * out:
            continue
        if 0.9 - 0.12 * (z + 8) < x < 8.2 - 0.25 * (z + 9):  # the gap
            continue
        p = np.array([x]), np.array([z])
        if abs(along(PATH, *p)[0][0]) < 1.25 or abs(along(SKI, *p)[0][0]) < 1.35 or abs(along(HARE, *p)[0][0]) < 0.6:
            continue
        if min(math.hypot(x - a, z - b) for a, b, *_ in spots) < 1.75:
            continue
        spots.append((x, z, g.choice("aabbbc"), g.uniform(0.72, 1.12)))
    for i, (x, z, kind, scale) in enumerate(spots):
        turn = g.uniform(0, 6.283)
        y = float(weather(np.array([x]), np.array([z]))[0]) - 0.06
        TREES.append((x, y, z, kind, scale, turn))
        TREE_WELLS.append((x, z, 0.75 * scale, 0.20 * scale))
        M.anchor(f"tree:{i}", (x, y, z), kind=kind, scale=round(scale, 3), turn=round(turn, 3))
    print(f"  forest: {len(spots)} trees")


TREES = []  # x, y, z, kind, scale, turn in radians


# ================================================================ light


def lights():
    # the workshop's side windows, from a lamp inside: the bars of the window
    # lie on the snow
    for side, wz, wy in WINDOWS:
        M.light("lamp", (side * 1.25, 2.62, wz), watts=170, color="#ffc27a", radius=0.045, kind="SPOT", look=(side * 4.6, 0, wz), angle=88)
        M.light("lamp", (side * 2.80, wy, wz), watts=16, color="#ffb766", kind="AREA", size=(0.8, 1.0), look=(side * 6, wy - 1.2, wz))
    # what the shell hangs on its walls: the lamp over the firewood, and the
    # lantern under the storey that sticks out
    M.light("lamp", (-3.0, 2.22, -1.16), watts=24, color="#ffc27a", radius=0.05)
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
    """The kit's finish, with the stand-ins put up before and taken down after."""
    a = sys.argv[1:]
    opt = lambda n, d=None: a[a.index(n) + 1] if n in a else d
    vec = lambda s: tuple(float(c) for c in s.split(","))
    M.build()
    if "--bare" not in a:
        standins()
    if "--preview" in a:
        views = [(opt("--preview"), opt("--cam", "0,3.5,17"), opt("--look", "0,1.5,0"), opt("--fov", "30"))]
        if "--views" in a:  # several from one build: "name:cam:look:fov;..." beside the --preview file
            views = [(os.path.join(os.path.dirname(opt("--preview")), v.split(":")[0] + ".png"), *v.split(":")[1:]) for v in opt("--views").split(";")]
        for path, cam, look, fov in views:
            M.preview(path, cam=vec(cam), look=vec(look), fov=float(fov), spp=int(opt("--spp", "14")), size=tuple(int(c) for c in opt("--size", "900x620").split("x")))
        return
    if "--no-bake" in a:
        M._light_uvs()
    else:
        M.bake(draft="--draft" in a, groups=opt("--groups", "").split(",") if "--groups" in a else None)
    M.drop_standins()
    M.export()


def ammonites():
    with found("ammonite", 0.0):
        ammonite(0.21, (0, 0, 0.012), turn=40)
    ammonite(0.10, (-1.24, -5.42, cz(-1.24, -5.42)), turns=2.6, tint=("#c79a6a", "#8c6446"), steps=22, turn=190, seg=6)
    ammonite(0.13, (3.62, -5.18, cz(3.62, -5.18)), turns=2.8, tint=("#b98a5c", "#7c573c"), steps=22, turn=-60, seg=6)


def shells():
    for q in ((-3.05, -4.83, 0.62, 0.036, 97), (2.25, -4.60, 0.50, 0.030, 82), (4.35, -4.55, 0.44, 0.028, -84), (-0.35, -4.78, 0.36, 0.024, 101)):
        straight_shell(*q)


HEAPS += [(HILL[0], HILL[1], 0.40, 0.045), (SNOWMAN[0], SNOWMAN[1], 0.50, 0.05)]
WELLS += [(LANTERN[0], LANTERN[1], 0.20, 0.05), (8.15, -0.62, 0.36, 0.14), (-8.36, -0.72, 0.17, 0.04), (7.05, 0.10, 0.55, 0.10), (-5.36, 0.98, 0.17, 0.04)]

# --only snow,ice,fences: just those pieces (or zones), for a quick look
PLAN = (
    ("snow", (forest, plan_tracks, plan_stones, snow_field)),
    ("cut", (earth,)),
    ("finds", (rubble, stones, mitten, marble, toy_car, rusty_key, wooden_horse, bottle, clay_pipe, comb, geode, mascot, swimmer, ammonites, shells, mole, molehill, dormouse, ice_lenses, digger, rope_ladder, dig_lamps)),
    ("near", (snowman, lantern, snow_lantern, ice, bird_table, letterbox, woodpile, sledge, hare)),
    ("thin", (roots, fences, birches, swing_tree, weeds)),
)
only = set(sys.argv[sys.argv.index("--only") + 1].split(",")) if "--only" in sys.argv else None
M.indoors = {"mole", "dormouse", "digger", "geode"}
M.outdoors = {f.__name__ for _, makers in PLAN for f in makers} - {"earth", "mole", "dormouse", "digger", "geode"}
M.fine = dict(mole=1.7, dormouse=1.8, digger=1.5, snowman=1.5, letterbox=1.5, hare=1.5, lantern=1.4, bird_table=1.4, sledge=1.3, snow_lantern=1.3, mitten=1.6, marble=1.8, toy_car=1.6, rusty_key=1.6,
              wooden_horse=1.6, bottle=1.6, clay_pipe=1.6, comb=1.5, geode=1.4, mascot=1.3, ammonites=1.2, stones=0.7, rubble=0.8, roots=0.5, fences=0.65, birches=0.6, swing_tree=0.8, weeds=0.5, rope_ladder=0.7)
for part, makers in PLAN:
    for make in makers:
        if only and part != "snow" and part not in only and make.__name__ not in only:
            continue
        M.zone, M.maker = part if part in M.ZONES else "small", make.__name__
        R.seed(make.__name__)
        make()
        tally(M, make.__name__)
if M.turned:
    print("  turned the right side out:", M.turned)
lights()
finish()
