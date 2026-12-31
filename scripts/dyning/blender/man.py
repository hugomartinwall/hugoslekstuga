"""
The hero. See human.py for how a body is made.

    DYNING_HUMAN=... DYNING_ARA=... python man.py [OUT_DIR]

Two files come of it. public/dyning/man.v1.glb is what everybody waits for at
the door: him, his hair, and what he has on the first time. wear.v1.glb is all
the rest of the wardrobe and his skin at twice the fineness, and comes when
play has begun. Both are on one and the same skeleton.
"""
import math
import os
import sys

import numpy as np

from human import *  # noqa: F401,F403

# About 25, lean, strong from paddling, a face one likes to talk to. Nobody in particular.
BODY = dict(
    sex=1, age=25, muscle=0.86, weight=0.36, tall=0.5, ideal=0.7, race=(0.07, 0.05, 0.88),
    face={
        "measure/measure-upperarm-length-incr": 0.42, "measure/measure-lowerleg-height-decr": 0.2,
        "torso/torso-vshape-incr": 0.34, "torso/torso-muscle-dorsi-incr": 0.5, "torso/torso-muscle-pectoral-incr": 0.25,
        "neck/neck-scale-vert-decr": 0.35, "stomach/stomach-tone-incr": 0.4,
        "head/head-oval": 0.4, "head/head-fat-incr": 0.08, "chin/chin-width-incr": 0.25, "chin/chin-bones-incr": 0.2, "chin/chin-prominent-incr": 0.15,
        "eyes/*-eye-scale-incr": 0.25, "eyes/*-eye-corner2-down": 0.25,
        "mouth/mouth-angles-up": 0.3, "mouth/mouth-scale-horiz-incr": 0.2, "expression/units/caucasian/mouth-corner-puller": 0.16,
        "nose/nose-point-up": 0.15, "nose/nose-hump-incr": 0.15, "cheek/*-cheek-bones-incr": 0.2, "ears/*-ear-wing-decr": 0.3,
    },
)
LOOK = dict(
    picture=os.path.join(ARA, "textures", "skin_young_caucasian_male2_bare.jpg"),
    tone=(0.60, 0.372, 0.250), sun=(0.55, 0.392, 0.285), line=0.66, tan=1.0, freckles=0.9, moles=0.45, fuzz=0.35, stubble=0.8, brow="eyebrow012", brow_weight=1.0,
    brow_colour=(0.10, 0.058, 0.028), stubble_colour=(0.19, 0.115, 0.065), eyes="bluegreen", iris=(0.62, 0.74, 0.85), iris_grey=0.55,
    # Dark, plain, and painted on: whatever else he has on or has not yet, he is never without them.
    trunks=(0.020, 0.034, 0.048),
)


def hero():
    return Person(height=1.795, posture=math.radians(4), drop=8, **BODY)


# ------------------------------------------------------------- the wardrobe --
#
# Every piece: how it is cut, and how it is painted. Colours are linear;
# heights are metres.

def edge(t):
    """How far each place is from the nearest edge."""
    return np.minimum.reduce(list(t.g.values()))


def washed(t, c, seed=1, much=0.10):
    """A colour that has been through sun and sea: patchy, paler where the folds stand up."""
    n = fbm(t.B * 11, seed, 3)[:, None] - 0.5
    m = fbm(t.B * 120, seed + 5, 2)[:, None] - 0.5
    c = np.broadcast_to(np.asarray(c, float), (len(t.B), 3))
    return c * (1 + much * 1.6 * n + much * m)


def level(t, y):
    """How high the cloth over the height y of the breastbone hangs: what is printed is laid out on it as it hangs."""
    m = (np.abs(t.B[:, 1] - y) < 0.006 * t.k) & (np.abs(t.B[:, 0]) < 0.03 * t.k) & (t.B[:, 2] > 0)
    return float(t.X[m, 1].mean()) if m.any() else y


def hemmed(t, at=0.018, high=0.0007):
    """The turned-in edge and the stitches that hold it."""
    e = edge(t)
    k = t.k
    round_ = np.arctan2(t.B[:, 0], t.B[:, 2]) * 0.16 * k + t.B[:, 1] * 0.35
    stitch = 0.5 + 0.5 * np.sin(round_ / (0.0032 * k) * 2 * math.pi)
    h = high * k * S(e, (at + 0.0012) * k, (at - 0.0006) * k)
    h = h - 0.0006 * k * seam(e, (at - 0.0022) * k, 0.0007 * k) * (0.4 + 0.6 * stitch)
    return h, seam(e, (at - 0.0022) * k, 0.0007 * k) * S(stitch, 0.35, 0.6)


def folds(t, seed, high=0.0007, long=0.09):
    """Small creases the falling was too coarse for."""
    q = t.B / t.k
    a = value_noise(np.stack([q[:, 0] / 0.022, q[:, 1] / long, q[:, 2] / 0.022], 1), seed)
    b = value_noise(np.stack([q[:, 0] / 0.05, q[:, 1] / 0.016, q[:, 2] / 0.05], 1), seed + 3)
    r = 1 - np.abs(2 * a - 1)
    return high * t.k * (r**4 * 0.8 + 0.3 * (b - 0.5))


def paint_linne(t):
    c = washed(t, srgb("#e9e1cc"), 2, 0.05)
    h, st = hemmed(t, 0.011, 0.0009)
    e = edge(t)
    band = S(e, 0.0115 * t.k, 0.0100 * t.k) * (t.g["hem"] > 0.03 * t.k)
    c = mix(c, srgb("#2f6f74") * (0.9 + 0.2 * fbm(t.B * 60, 3, 2))[:, None], band)
    # Two faded lines over the chest, level as he stands.
    y = t.X[:, 1] - level(t, t.p.points["chest"][1] + 0.105 * t.k)
    wear = S(fbm(t.B * 70, 9, 3), 0.30, 0.52)
    for at, w, col in ((0.0, 0.014, "#d98a4a"), (-0.024, 0.006, "#2f6f74")):
        c = mix(c, srgb(col), 0.82 * wear * S(np.abs(y - at * t.k), (w * 0.5 + 0.0008) * t.k, (w * 0.5 - 0.0004) * t.k))
    # Ribbed cotton.
    rib = np.sin(t.B[:, 0] / t.k * 2 * math.pi / 0.0042) * (np.abs(t.N[:, 2]) > 0.3)
    return mix(c, c * 0.8, st * 0.5), h + folds(t, 5, 0.0006) + 0.00012 * rib, 0.9


def paint_tshirt(t):
    k = t.k
    c = washed(t, srgb("#2b5560"), 3, 0.12)
    h, st = hemmed(t, 0.019, 0.0006)
    # The neck is knitted, the sleeves are set in.
    neck = t.g["neck"]
    rib = S(neck, 0.0195 * k, 0.0180 * k)
    az = np.arctan2(t.B[:, 0], t.B[:, 2])
    h = h + rib * (0.0008 * k + 0.0003 * np.sin(az * 190))
    c = mix(c, c * 0.86, rib)
    # The print: a sun going down into the sea, cream and coral, worn by the washing.
    chest = level(t, t.p.points["chest"][1] + 0.108 * k)
    x, y = t.X[:, 0] / k, (t.X[:, 1] - chest) / k
    front = t.N[:, 2] > 0.05
    r = np.hypot(x, y)
    ink = np.zeros(len(x))
    sun = S(r, 0.0845, 0.0835) * (y > -0.012)
    cuts = np.ones(len(x))
    for i, yy in enumerate((0.004, 0.018, 0.030, 0.0405)):
        cuts *= 1 - S(np.abs(y - yy), 0.0036 - 0.0006 * i, 0.0030 - 0.0006 * i)
    sun = sun * cuts
    wave = np.zeros(len(x))
    for i in range(5):
        yy = -0.024 - 0.0145 * i
        w = 0.088 * math.sqrt(max(0, 1 - ((i + 0.6) / 5.4) ** 2))
        u = 0.0045 * np.abs(np.sin((x + 0.012 * i) * 2 * math.pi / 0.052)) ** 0.8
        wave = np.maximum(wave, S(np.abs(y - yy - u), 0.0027, 0.0020) * S(np.abs(x), w, w - 0.002))
    worn = 0.55 + 0.45 * S(fbm(t.B * 95, 21, 3), 0.33, 0.55)
    up = S(y, -0.02, 0.085)[:, None]
    sc = srgb("#e2673f") * (1 - up) + srgb("#efc063") * up
    c = mix(c, sc, sun * front * worn * 0.92)
    c = mix(c, srgb("#e9dfc4"), wave * front * worn * 0.92)
    ink = np.maximum(sun, wave) * front
    return mix(c, c * 1.35, st * 0.35), h + folds(t, 7, 0.0006) + 0.00010 * ink, 0.88 - 0.12 * ink


def leaf(x, y, long, wide, slits=7):
    """A monstera leaf along +y, its foot at 0: how much of it, its ribs."""
    v = y / long
    w = wide * np.sqrt(np.clip(v, 0, 1)) * (1 - np.clip(v, 0, 1) ** 2.2) * 1.42
    body = S(np.abs(x), w, w * 0.94) * (v > 0) * (v < 1)
    q = (v + 0.55 * np.abs(x) / long) * slits
    gap = np.abs(q - np.round(q))
    cut = S(gap, 0.09, 0.05) * S(np.abs(x), w * 0.42, w * 0.56)
    rib = np.maximum(S(np.abs(x), 0.0022, 0.0012), S(np.abs(q - np.floor(q) - 0.5), 0.05, 0.02) * 0.8) * body
    return body * (1 - cut), rib


def scattered(t, n, seed, reach):
    """Places all over the cloth, evenly, each with a way it points: gives their middles, seen flat."""
    B = t.B
    rng = np.random.default_rng(seed)
    pick = B[rng.choice(len(B), min(len(B), 6000), replace=False)]
    take = [0]
    d = np.linalg.norm(pick - pick[0], axis=1)
    for _ in range(n - 1):
        i = int(d.argmax())
        take.append(i)
        d = np.minimum(d, np.linalg.norm(pick - pick[i], axis=1))
    return pick[take], rng


def flat_round(t, c, turn, far=0.24, lean=0.45):
    """
    Every place as seen from straight above c, turned: metres on the cloth
    there. Those further than `far` are left out, and those that lean away by
    more than `lean` (the cosine): the other side of the leg.
    """
    d = t.B - c
    near = (d**2).sum(1) < (far * t.k) ** 2
    from scipy.spatial import cKDTree

    n = unit(t.N[near][np.argsort((d[near] ** 2).sum(1))[:200]].mean(0))
    a = unit(np.cross([0, 1.0, 0], n))
    b = np.cross(n, a)
    ok = near & ((t.N * n).sum(1) > lean)
    x, y = d[ok] @ a, d[ok] @ b
    s, co = math.sin(turn), math.cos(turn)
    return ok, x * co - y * s, x * s + y * co


def paint_skjorta(t):
    k = t.k
    c = washed(t, srgb("#173b41"), 4, 0.10)
    h, st = hemmed(t, 0.016, 0.0006)
    P, rng = scattered(t, 34, 8, 0.2)
    greens = ["#3d8a63", "#7fae6a", "#e6dcc0", "#d9774f", "#2f7468", "#c9b56b"]
    for i, q in enumerate(P):
        ok, x, y = flat_round(t, q, rng.uniform(0, 6.28))
        long = rng.uniform(0.145, 0.205) * k
        m, rib = leaf(x, y + long * 0.5, long, long * (0.40 if i % 3 else 0.16), 7 if i % 3 else 13)
        g = srgb(greens[(i * 5 + (i // 3)) % len(greens)])
        shade = (0.85 + 0.3 * S(x, -0.03 * k, 0.03 * k))[:, None]
        cc = c[ok]
        cc = mix(cc, g * shade, m * 0.96)
        cc = mix(cc, g * 0.55 if i % 2 else np.minimum(g * 1.7, 0.85), rib * m * 0.75)
        c[ok] = cc
    e = t.g["front"]
    placket = S(e, 0.030 * k, 0.0288 * k)
    h = h + 0.0004 * k * placket
    return mix(c, c * 0.7, st * 0.4), h + folds(t, 9, 0.0008), 0.80


def paint_troja(t):
    k = t.k
    n = fbm(t.B * 260, 5, 2)[:, None]
    c = washed(t, srgb("#8d9a86"), 5, 0.07) * (0.78 + 0.44 * n)
    h, st = hemmed(t, 0.0, 0.0)
    arm = t.W("shoulder", "upperarm", "armtwist", "elbow", "forearm", "twist", "hand")
    # Cream sleeves set in slantwise.
    up = (t.B[:, 1] - t.p.points["upperarm_L"][1]) / k
    slant = np.abs(t.B[:, 0]) / k - np.interp(up, [-0.12, 0.10], [0.168, 0.070])
    slant = np.where(up > -0.115, slant, -1.0)
    s = S(np.maximum(slant, 0.2 * (arm - 0.55)), -0.0008, 0.0008)
    c = mix(c, srgb("#ddd3ba") * (0.80 + 0.4 * n), s)
    h = h - 0.0009 * k * seam(np.maximum(slant, 0.2 * (arm - 0.55)), 0, 0.0018)
    # Knitted cuffs and hem.
    rib = np.maximum(S(t.g["sleeve"], 0.062 * k, 0.060 * k), S(t.g["hem"], 0.064 * k, 0.062 * k))
    az = np.arctan2(t.B[:, 0], t.B[:, 2])
    la = np.arctan2(t.N[:, 2], t.N[:, 1] * 0.7 + np.abs(t.N[:, 0]) * 0.7)
    c = mix(c, c * 0.84, rib)
    h = h + rib * 0.0006 * k * np.sin(np.where(arm > 0.5, la * 26, az * 120))
    # The pocket on the belly.
    y = (t.B[:, 1] - t.p.points["hips"][1]) / k
    x = np.abs(t.B[:, 0]) / k
    side = 0.125 - 0.055 * S(y, 0.09, 0.185)
    pocket = np.minimum(np.minimum(side - x, 0.195 - y), y - 0.028)
    pocket = np.where(t.N[:, 2] > 0.0, pocket, -1.0)
    h = h + 0.0011 * k * S(pocket, -0.0008, 0.0008) - 0.0006 * k * seam(pocket, 0.006, 0.0008)
    c = mix(c, c * 0.72, seam(pocket, -0.001, 0.0018) * 0.8)
    return c, h + folds(t, 11, 0.0012, 0.07), 0.95


def paint_vatdrakt(t):
    k = t.k
    black = srgb("#15181b")
    c = np.tile(black, (len(t.B), 1)) * (0.9 + 0.2 * fbm(t.B * 90, 3, 2))[:, None]
    y = (t.B[:, 1] - t.p.points["chest"][1]) / k
    x = np.abs(t.B[:, 0]) / k
    arm = t.W("shoulder", "upperarm", "armtwist", "elbow", "forearm", "twist", "hand")
    # Petrol over the shoulders, a line of mustard under it.
    yoke = y - (0.135 - 0.55 * np.maximum(0, x - 0.06) + 0.03 * (t.N[:, 2] < 0))
    yoke = np.where(arm > 0.5, 0.05, yoke)
    c = mix(c, srgb("#1f5560") * (0.9 + 0.2 * fbm(t.B * 90, 7, 2))[:, None], S(yoke, -0.0008, 0.0008))
    c = mix(c, srgb("#d39a35"), S(np.abs(yoke + 0.006), 0.0046, 0.0036))
    side = np.abs(np.degrees(np.arctan2(t.B[:, 2] + 0.01, np.abs(t.B[:, 0]))))
    under = np.where((arm < 0.3) & (y < 0.10), side - 24, 90.0) * 0.0025
    h = -0.0006 * k * seam(yoke, 0.0, 0.0016) - 0.0006 * k * seam(under, 0, 0.0016)
    c = mix(c, c * 1.5 + 0.01, 0.5 * (seam(yoke, 0, 0.0022) + seam(under, 0, 0.0022)))
    # A zip down the back, a cord on it.
    back = (t.N[:, 2] < -0.2) & (y > -0.10)
    h = h + 0.0012 * k * S(np.abs(t.B[:, 0]) / k, 0.0050, 0.0036) * back - 0.0008 * k * S(np.abs(t.B[:, 0]) / k, 0.0012, 0.0006) * back
    e = edge(t)
    h = h - 0.0005 * k * seam(e, 0.010 * k, 0.0009 * k)
    # Rubber creases where he bends.
    bend = np.maximum(t.W("elbow"), np.maximum(t.W("seat"), S(np.abs(y + 0.10), 0.09, 0.0)))
    q = t.B / k
    cr = value_noise(np.stack([q[:, 0] / 0.05, q[:, 1] / 0.011, q[:, 2] / 0.05], 1), 31)
    h = h + 0.0010 * k * bend * (1 - np.abs(2 * cr - 1)) ** 3
    return c, h, 0.52 + 0.1 * fbm(t.B * 400, 3, 1), 0.5


def boards_base(t):
    """What all three pairs of boardshorts share: waistband, fly, side seam, pocket. Height and thread."""
    k = t.k
    h, st = hemmed(t, 0.020, 0.0006)
    w = t.g["waist"] / k
    band = S(w, 0.0375, 0.0360)
    h = h + 0.0007 * k * band - 0.0008 * k * seam(w, 0.0368, 0.0009)
    x, z = t.B[:, 0] / k, t.N[:, 2]
    fly = (z > 0.2) & (w < 0.15) & (w > 0.036)
    h = h - 0.0009 * k * seam(x - 0.0, 0.0, 0.0012) * fly - 0.0004 * k * seam(np.abs(x - 0.016), 0.0, 0.0008) * fly
    leg = np.abs(t.B[:, 0]) - np.abs(t.p.points["thigh_L"][0]) - 0.03 * k
    side = np.degrees(np.arctan2(t.B[:, 2] + 0.008 * k, np.maximum(leg, 1e-3)))
    side = np.where(np.abs(t.B[:, 0]) > 0.10 * k, side, 90)
    h = h - 0.0007 * k * seam(side, 0.0, 1.1) * (w > 0.036)
    # A pocket with a flap behind on his right.
    py, px = w - 0.17, (t.B[:, 0] / k + 0.095)
    pocket = np.where(t.N[:, 2] < 0, np.minimum(0.055 - np.abs(px), 0.06 - np.abs(py)), -1.0)
    h = h + 0.0006 * k * S(pocket, -0.0006, 0.0006) - 0.0005 * k * seam(pocket, 0.005, 0.0007) - 0.0007 * k * seam(py, -0.028, 0.0010) * (pocket > 0)
    return h + folds(t, 13, 0.0009, 0.07), st, w, side


def paint_shorts(t):
    k = t.k
    h, st, w, side = boards_base(t)
    c = washed(t, srgb("#23415a"), 6, 0.12)
    # Three stripes slant over the side, as on the old ones.
    d = side / 90 * 0.10 + (w - 0.22) * 0.42
    for at, col, wide in ((-0.017, "#d9823f", 0.0072), (0.0, "#e8c871", 0.0072), (0.017, "#ece2c8", 0.0072)):
        c = mix(c, srgb(col) * (0.9 + 0.2 * fbm(t.B * 80, 9, 2))[:, None], S(np.abs(d - at), wide + 0.0006, wide - 0.0006) * (np.abs(side) < 80) * (w > 0.036))
    return mix(c, c * 1.5 + 0.02, st * 0.5), h, 0.80


def paint_korall(t):
    k = t.k
    h, st, w, side = boards_base(t)
    c = washed(t, srgb("#d9654e"), 7, 0.09)
    P, rng = scattered(t, 22, 5, 0.2)
    for i, q in enumerate(P):
        ok, x, y = flat_round(t, q, rng.uniform(0, 6.28), 0.085, -0.5)
        r, a = np.hypot(x, y) / (rng.uniform(0.042, 0.062) * k), np.arctan2(y, x)
        # A hibiscus: five round petals, a long pistil.
        petal = 0.62 + 0.38 * np.abs(np.cos(2.5 * a)) ** 0.7 + 0.03 * np.sin(a * 23)
        m = S(r, petal, petal - 0.05)
        vein = S(np.abs(np.sin(2.5 * a)), 0.06, 0.02) * S(r, 0.15, 0.3) * S(r, 0.95, 0.6)
        pist = S(np.abs(y / k - 0.10 * x / k), 0.0022, 0.0014) * (x > 0) * (r < 0.72)
        cc = c[ok]
        cc = mix(cc, srgb("#f3e7d3") * (0.94 - 0.16 * S(r, 0.35, 0.0))[:, None], m * 0.95)
        cc = mix(cc, srgb("#e08a74"), np.maximum(vein * 0.6, S(r, 0.22, 0.1) * 0.8) * m)
        cc = mix(cc, srgb("#e9b44c"), np.maximum(pist, S(np.hypot(x / k - 0.034, y / k - 0.0034), 0.0058, 0.0046)) * m)
        c[ok] = cc
    return mix(c, c * 0.8, st * 0.5), h, 0.80


def paint_rand(t):
    k = t.k
    h, st, w, side = boards_base(t)
    y = (t.B[:, 1] / k + 0.0015 * np.sin(t.B[:, 0] * 40)) / 0.150
    row = y - np.floor(y)
    c = washed(t, srgb("#e9dfc6"), 8, 0.06)
    for a, b, col in ((0.06, 0.30, "#2c7c7e"), (0.36, 0.44, "#d98a3d"), (0.52, 0.60, "#c14f3c"), (0.66, 0.90, "#1f3f55")):
        m = S(row, a - 0.008, a + 0.004) * S(row, b + 0.008, b - 0.004)
        c = mix(c, washed(t, srgb(col), 9, 0.10), m)
    c = mix(c, washed(t, srgb("#1f3f55"), 9, 0.08), S(w, 0.0375, 0.0360))
    return mix(c, c * 0.8, st * 0.5), h, 0.82


def paint_linnebyxor(t):
    k = t.k
    c = washed(t, srgb("#cbb994"), 10, 0.07)
    h, st = hemmed(t, 0.0, 0.0)
    # Linen has thick threads and thin ones.
    q = t.B / k
    slub = value_noise(np.stack([q[:, 0] / 0.03, q[:, 1] / 0.0012, q[:, 2] / 0.03], 1), 3) + value_noise(np.stack([np.arctan2(q[:, 0], q[:, 2]) * 90, q[:, 1] / 0.05, q[:, 2] * 0], 1), 4)
    c = c * (0.86 + 0.14 * slub)[:, None]
    w = t.g["waist"] / k
    h = h + 0.0007 * k * S(w, 0.0375, 0.0360) - 0.0008 * k * seam(w, 0.0368, 0.0010)
    x = t.B[:, 0] / k
    h = h - 0.0009 * k * seam(x, 0.0, 0.0012) * ((t.N[:, 2] > 0.2) & (w < 0.16))
    return c, h + folds(t, 15, 0.0008, 0.11) + 0.00015 * (slub - 1), 0.92


def paint_jeans(t):
    k = t.k
    q = t.B / k
    n = fbm(t.B * 300, 5, 2)
    white = value_noise(np.stack([np.arctan2(q[:, 0], q[:, 2]) * 160, q[:, 1] / 0.02, q[:, 2] * 0], 1), 9)
    w = t.g["waist"] / k
    # Worn pale on the thighs, behind, and at every seam.
    front = np.exp(-(((w - 0.24) / 0.09) ** 2)) * S(t.N[:, 2], 0.25, 0.9)
    seat = np.exp(-(((w - 0.17) / 0.06) ** 2)) * S(-t.N[:, 2], 0.3, 0.9)
    fade = np.clip(0.62 * front + 0.5 * seat + 0.35 * (fbm(t.B * 16, 4, 3) - 0.4), 0, 1)
    c = mix(np.tile(srgb("#35557a"), (len(n), 1)), srgb("#9db4c8"), fade) * (0.74 + 0.30 * n + 0.22 * white)[:, None]
    h = 0.0009 * k * S(w, 0.0400, 0.0385) - 0.0006 * k * seam(w, 0.0392, 0.0010)
    leg = np.abs(t.B[:, 0]) - np.abs(t.p.points["thigh_L"][0]) - 0.03 * k
    side = np.where(np.abs(t.B[:, 0]) > 0.10 * k, np.degrees(np.arctan2(t.B[:, 2] + 0.008 * k, np.maximum(leg, 1e-3))), 90)
    inner = np.where((np.abs(t.B[:, 0]) < 0.09 * k), t.N[:, 2] * 40, 90)
    x = t.B[:, 0] / k
    F, Bk = t.N[:, 2] > 0.1, t.N[:, 2] < -0.1
    # Yellow thread along everything, two rows of it.
    line = np.zeros(len(n))
    def sew(d, ok, both=True):
        nonlocal line, h
        row = seam(d, 0.0035, 0.0007) + (seam(d, 0.0085, 0.0007) if both else 0)
        dash = S(np.sin((q[:, 1] * 1.0 + q[:, 0] * 0.8 + q[:, 2] * 0.6) / 0.0042 * 2 * math.pi), -0.2, 0.1)
        line = np.maximum(line, row * dash * ok)
        h = h - 0.0008 * k * seam(d, 0.0, 0.0012) * ok - 0.0003 * k * row * ok
    sew(np.abs(side) / 90 * 0.12, w > 0.04)
    sew(0.0385 - w, w < 0.05, False)
    fly = np.where(x > -0.004, np.hypot(np.maximum(0, x - 0.0), np.maximum(0, w - 0.115)), 1)
    sew(np.abs(fly - 0.030), F & (x > 0) & (w > 0.04) & (w < 0.15))
    h = h - 0.0010 * k * seam(x, 0.0, 0.0012) * (F & (w > 0.04) & (w < 0.16))
    # Pockets: a curve in front, a patch behind on each side.
    curve = np.hypot((np.abs(x) - 0.185) / 1.0, (w - 0.040) / 0.95) - 0.078
    sew(curve, F & (w > 0.04))
    c = mix(c, c * 0.62, seam(curve, -0.002, 0.002) * (F & (w > 0.04)))
    px, py = np.abs(np.abs(x) - 0.082), w - 0.165
    patch = np.minimum(0.062 - px, np.minimum(py + 0.062, 0.084 - py - 0.28 * px))
    patch = np.where(Bk, patch, -1.0)
    h = h + 0.0010 * k * S(patch, -0.0008, 0.0008)
    sew(np.abs(patch), patch > -0.0005)
    yoke = w - 0.075 - 0.10 * np.abs(x)
    sew(np.abs(yoke), Bk)
    # Edges rub white; the leg was cut off with whatever was at hand.
    rub = np.maximum(seam(patch, 0.0, 0.0018), seam(w, 0.0385, 0.0018)) * 0.35
    c = mix(c, srgb("#b9c8d6"), np.clip(rub, 0, 1))
    c = mix(c, srgb("#c98f3e"), line * 0.85)
    e = t.g["hem"] / k
    fray = S(e, 0.016 + 0.012 * value_noise(np.stack([np.arctan2(q[:, 0], q[:, 2]) * 70, q[:, 0] * 200, q[:, 2] * 200], 1), 7), 0.001)
    c = mix(c, srgb("#dfe3e2") * (0.7 + 0.5 * white)[:, None], np.clip(fray * 1.1, 0, 0.92))
    h = h + 0.0010 * k * fray * white
    return c, h + folds(t, 17, 0.0010, 0.05) * (1 - fray), 0.88


# How the tops are cut.
LINNE = dict(sleeve=0, scoop=(0.080, 0.145, 0.080), armhole=([-0.3, -0.170, -0.150, -0.125, -0.08, -0.03, 0.02, 0.10], [0.5, 0.5, 0.205, 0.178, 0.160, 0.146, 0.136, 0.128]), room=0.016, wide=1.03, hem=-0.050)
TSHIRT = dict(sleeve=0.215, hem=-0.055, room=0.026, arm=0.020, wide=1.07)
SKJORTA = dict(sleeve=0.235, hem=-0.050, neck=(0.030, 0.004), room=0.036, arm=0.028, wide=1.10, front=(0.026, 0.085))
TROJA = dict(sleeve=0.535, hem=-0.030, neck=(0.012, 0.004), room=0.034, arm=0.024, wide=1.11, thick=0.007, cuffs=0.062, band=0.064, bend=0.2)
SHORTS = dict(down=0.340, room=0.016, flare=0.030, wide=1.06)

# name: how it is cut, how it is painted, and what is asked of the file.
PIECES = {
    "shorts": (lambda sk, _: bottoms(sk, **SHORTS), paint_shorts, dict(target=2100)),
    "linnebyxor": (lambda sk, _: bottoms(sk, below=0.275, room=0.014, flare=0.012, wide=1.10, thick=0.004), paint_linnebyxor, dict(target=3000, roll=("hem", 0.036, 0.0055))),
    "jeans": (lambda sk, _: bottoms(sk, down=0.315, room=0.007, flare=0.013, wide=1.03, bend=0.3), paint_jeans, dict(target=2100, hem=0.003)),
    "linne": (lambda sk, over: top(sk, over=over, **LINNE), paint_linne, dict(target=2100)),
    "tshirt": (lambda sk, over: top(sk, over=over, **TSHIRT), paint_tshirt, dict(target=2500)),
    "skjorta": (lambda sk, over: top(sk, over=over, **SKJORTA), paint_skjorta, dict(target=2800)),
    "troja": (lambda sk, over: top(sk, over=over, **TROJA), paint_troja, dict(target=3200, hem=0.0045)),
    "vatdrakt": (lambda sk, _: suit(sk), paint_vatdrakt, dict(target=3600, hem=0.002, keep=0.5)),
}
# Other prints on the same shorts.
ALSO = {"shorts": {"shorts_korall": paint_korall, "shorts_rand": paint_rand}}
PART = {"linne": "top", "tshirt": "top", "skjorta": "top", "troja": "top", "vatdrakt": "top", "shorts": "legs", "shorts_korall": "legs", "shorts_rand": "legs", "linnebyxor": "legs", "jeans": "legs"}


def sew(sk, to, only=None, size=1024):
    """
    Cuts, drapes, paints and files every garment. to(name): the file it goes
    into, and its rig there. Gives what each covers of the light body: {name:
    yes or no for every point}.
    """
    import time

    B = sk.p.V[sk.src]
    hides = {}
    under = []
    for name, (make, paint, how) in PIECES.items():
        names = [name, *ALSO.get(name, {})]
        if make is None or (only and not set(names) & set(only)):
            continue
        t0 = time.time()
        c = make(sk, under).bake(paint, size=size, **how)
        if name in ("shorts", "linnebyxor"):
            under.append(c)
        if PART[name] == "legs":
            # Their waist goes away under a shirt: it can then not come through when he bends.
            c.below({n: top_edges(sk.p, **q)[1] for n, q in (("linne", LINNE), ("tshirt", TSHIRT), ("skjorta", SKJORTA), ("troja", TROJA))})
        for finish in FINISH.get(name, []):
            finish(c)
        for n in names:
            if n != name:
                c.repaint(ALSO[name][n])
            k = c.put(*to(n), n, extras={"part": PART[n]}, cut=name)
            hides[n] = c.covers(B, sk.W, c.region)
        print(f"{name}: {k} triangles, {len(c.low['V'])} points, {time.time() - t0:.1f} s")
    return hides


def suit(sk):
    """The spring suit: long arms, short legs, close as a skin."""
    p, k = sk.p, sk.p.height / 1.795
    P = p.points
    c = Cloth(sk, soft=5)

    def edges(B, W):
        m = np.where(B[:, 0:1] >= 0, 1.0, -1.0)
        Q = B * np.concatenate([m, np.ones((len(B), 2))], 1)
        aw = share(W, ARMS)
        low = (Q - P["upperarm_L"]) @ ARM
        return {
            "neck": collar_line(p, B, -0.012, -0.010) - B[:, 1],
            "sleeve": np.where(aw > 0.5, 0.530 * k - low, 0.2),
            "hem": np.where(share(W, LEGS) + W[:, BI["hips"]] + share(W, ("seat",)) > 0.3, 0.255 * k - (Q - P["thigh_L"]) @ THIGH, 0.2),
        }

    head = c.A["W"][:, [BI["head"], BI["jaw"]]].sum(1)
    hand = share(c.A["W"], ("fingers", "fingertips", "thumb", "pinky"))
    e = edges(c.B, c.A["W"])
    c.only((head < 0.85) & (hand < 0.5) & (np.minimum.reduce(list(e.values())) > -0.06 * k))
    c.fine(1)
    for n in ("neck", "sleeve", "hem"):
        c.cut(n, edges(c.B, c.A["W"])[n])
    c.blow(0.0042)
    c.hang(3)
    c.region = lambda V, W: np.minimum.reduce(list(edges(V, W).values()) + [np.where(share(W, ("fingers", "fingertips", "thumb", "pinky")) > 0.4, -1.0, 1.0)])
    return c


def cord(c, a, way, long, rgb, r=0.0022, sway=0.0, under=()):
    """A string that hangs out of the cloth."""
    k = c.k
    t = np.linspace(0, 1, 8)[:, None]
    P = np.asarray(a) + np.asarray(way) * t * 0.03 * k * (1 - 0.6 * t) + np.array([sway * k, -1.0, 0]) * (long * k * t)
    P = c.off(P, r * k * 1.3)
    V, N, F = tube(P, np.append(np.full(7, r), r * 1.5) * k, 5)
    c.add(V, N, F, UV=np.tile(c.where(rgb), (len(V), 1)), under=under)


# What hangs down over the waist of whatever he has on below. The shirt is open there.
OVER_WAIST = ("linne", "tshirt", "troja")


def finish_shorts(c):
    """The string that keeps them up, tied once."""
    p, k = c.p, c.k
    y = p.points["hips"][1] + 0.085 * k + 0.25 * (0.11 * k - 0.02) - 0.020 * k
    rgb = "#ece2c8"
    front = np.array([0, y, 0.2])
    i = np.argmin(np.linalg.norm((c.X - front) * [1, 1, 0.1], axis=1) - 0.0 * c.X[:, 2] - (c.X[:, 2] > 0) * 0.05)
    a = c.X[i]
    for s, long in ((1, 0.085), (-1, 0.105)):
        cord(c, a + [0.005 * s * k, 0, 0.004 * k], [0.45 * s, 0, 0.35], long, rgb, sway=0.018 * s, under=OVER_WAIST)
        # The bow.
        t = np.linspace(0, 2 * math.pi, 11)[:, None]
        loop = a + [0, 0, 0.0055 * k] + np.concatenate([s * 0.0155 * (1 - np.cos(t)), 0.0065 * np.sin(t) - 0.0045 * (1 - np.cos(t)), 0.003 * (1 - np.cos(t))], 1) * k
        V, N, F = tube(c.off(loop, 0.003 * k), 0.0021 * k, 5)
        c.add(V, N, F, UV=np.tile(c.where(rgb), (len(V), 1)), under=OVER_WAIST)


def grid(R, flip=False):
    """Rows of points as a surface: V, N, F."""
    m, n, _ = R.shape
    i = np.arange(m * n).reshape(m, n)
    q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
    F = tris(q)
    if flip:
        F = F[:, ::-1]
    V = R.reshape(-1, 3)
    return V, normals(V, F), F


def finish_skjorta(c):
    """The collar, laid open, and what is left of the buttons."""
    k = c.k
    b, t = c.line("neck", 29)
    mid = np.array([0, 0, c.p.points["neck"][2]])
    o = unit((b - mid) * [1, 0, 1])
    u = np.array([0, 1.0, 0])
    s = np.abs(np.linspace(-1, 1, len(b)))[:, None]
    tip = S(s, 0.72, 1.0)
    fwd = np.array([0, 0, 1.0])
    rows = [
        b - o * 0.003 * k - u * 0.004 * k, b + u * 0.016 * k * (1 - 0.6 * tip) - o * 0.001 * k, b + u * 0.023 * k * (1 - 0.7 * tip) + o * 0.007 * k,
        b + u * (0.012 - 0.006 * tip) * k + o * 0.022 * k, b - u * (0.014 + 0.030 * tip) * k + o * (0.040 + 0.012 * tip) * k + fwd * 0.012 * tip * k,
    ]
    R = np.stack(rows)
    R[3:] = c.off(R[3:].reshape(-1, 3), 0.0055 * k).reshape(2, -1, 3)
    V, N, F = grid(R)
    up = (N[len(b) * 3 + 14] * [0, 1, 0]).sum()
    if up < 0:
        V, N, F = grid(R, True)
    c.add(V, N, F)
    # The fold has an underside too, and an edge.
    c.add(V[len(b) * 3:] - N[len(b) * 3:] * 0.0018 * k, -N[len(b) * 3:], tris(np.array([[j, j + 1, j + 1 + len(b), j + len(b)] for j in range(len(b) - 1)]))[:, ::-1])
    front = np.abs(c.A["front"]) < 1e-6
    P = c.X[front & (c.X[:, 0] < 0)]
    P = P[np.argsort(-P[:, 1])]
    y = np.linspace(P[0, 1] - 0.09 * k, P[-1, 1] + 0.07 * k, 5)
    for h in y:
        q = P[np.argmin(np.abs(P[:, 1] - h))] + [-0.014 * k, 0, 0]
        i = np.argmin(np.linalg.norm(c.X - q, axis=1))
        n = c.Nf[i]
        a = unit(np.cross([0, 1.0, 0], n))
        d = np.cross(n, a)
        ang = np.arange(9) * 2 * math.pi / 9
        ring = np.cos(ang)[:, None] * a + np.sin(ang)[:, None] * d
        V = np.concatenate([[c.X[i] + n * 0.0026 * k], c.X[i] + n * 0.0024 * k + ring * 0.0052 * k, c.X[i] + n * 0.0002 * k + ring * 0.0056 * k])
        N = np.concatenate([[n], unit(n + ring * 0.6), ring])
        j = np.arange(9)
        F = np.concatenate([np.stack([np.zeros(9, int), 1 + j, 1 + (j + 1) % 9], 1), tris(np.stack([1 + j, 10 + j, 10 + (j + 1) % 9, 1 + (j + 1) % 9], 1))])
        c.add(V, N, F, UV=np.tile(c.where("#e6dcc0"), (len(V), 1)))


def finish_troja(c):
    """The hood, down on his back, and its strings."""
    k = c.k
    b, t = c.line("neck", 41)
    mid = np.array([0, 0, c.p.points["neck"][2]])
    o = unit((b - mid) * [1, 0, 1])
    u = np.array([0, 1.0, 0])
    behind = S(-np.cos(t), -0.75, 0.75)
    m = 13
    R = []
    for j in range(m):
        v = j / (m - 1)
        wide = 0.020 + 0.075 * behind
        high = 0.022 + 0.030 * behind
        r = wide * (0.5 - 0.5 * math.cos(math.pi * v)) * (1.0 + 0.10 * np.sin(t * 5 + v * 4))
        h = high * math.sin(math.pi * min(1.0, v * 1.15 + 0.05)) ** 0.8 - (0.006 + 0.115 * behind) * v**1.7
        # The mouth of it: a fold just inside the top.
        h = h - 0.014 * behind * math.exp(-(((v - 0.30) / 0.10) ** 2))
        R.append(b - o * 0.004 * k + o * (r * k)[:, None] + u * (h * k)[:, None])
    R = np.stack(R)
    R += 0.004 * k * (value_noise(R.reshape(-1, 3) * 28 / k, 5).reshape(m, -1, 1) - 0.5) * 2 * np.sin(np.pi * np.linspace(0, 1, m))[:, None, None] * o[None]
    lift = np.maximum(0.0035, 0.016 * np.sin(np.pi * np.linspace(0, 1, m)))[:, None] * np.ones((1, len(b))) * k
    flat = R.reshape(-1, 3)
    from scipy.spatial import cKDTree

    _, i = cKDTree(c.X).query(flat)
    d = ((flat - c.X[i]) * c.Nf[i]).sum(1)
    flat = flat + c.Nf[i] * np.maximum(0, lift.ravel() - d)[:, None] * (np.arange(len(flat)) >= len(b))[:, None]
    R = flat.reshape(m, -1, 3)
    V, N, F = grid(R)
    if N[(m // 2 + 1) * len(b) + 20] @ np.array([0, 0.5, -1.0]) < 0:
        V, N, F = grid(R, True)
    W = np.zeros((len(V), len(BONES)))
    base = c.low["W"][cKDTree(c.low["V"]).query(V)[1]]
    W[:] = base
    c.add(V, N, F, UV=np.tile(c.where("#8d9a86"), (len(V), 1)) + (np.stack([(V[:, 0] * 0.12), V[:, 1] * 0.0], 1) * 0.1), W=W, a=np.clip(0.55 + 0.45 * np.sin(np.pi * np.repeat(np.linspace(0, 1, m), len(b)) ** 0.7), 0, 1))
    for s, long in ((1, 0.150), (-1, 0.135)):
        i = np.argmin(np.linalg.norm(b - (np.array([0.030 * s * k, c.p.points["neck"][1] - 0.03 * k, 0.08 * k])), axis=1))
        cord(c, b[i] + [0, -0.004 * k, 0.006 * k], [0.05 * s, 0, 0.3], long, "#ddd3ba", r=0.0030, sway=0.012 * s)


FINISH = {"shorts": [finish_shorts], "skjorta": [finish_skjorta], "troja": [finish_troja]}


# ------------------------------------------------------- hats, glasses, shoes --


# How far it is from the middle of the hero's head to a hat's band, m: hats are drawn for him.
HEAD_SIZE = 0.09684


class HatBlock:
    """
    The head as a hatter sees it: a tilted ring above the ears, and how far
    his head reaches from its middle, hair and all, whichever way one looks.
    """

    def __init__(self, head):
        p, k = head.p, head.k
        self.k, self.head = k, head
        front, back = head.mouth[1] + 1.80 * head.face, head.mouth[1] + 1.22 * head.face
        zf, zb = head.zc + 0.095 * k, head.zc - 0.095 * k
        a = math.atan2(front - back, zf - zb)
        self.o = np.array([0, 0.5 * (front + back), 0.5 * (zf + zb)])
        self.up = np.array([0, math.cos(a), -math.sin(a)])
        self.ahead = np.array([0, math.sin(a), math.cos(a)])
        self.rays = Rays((p.V, head.F))
        t = np.radians(np.arange(0, 360, 5))
        r = np.zeros(len(t))
        for h in (-0.012, 0.0, 0.012, 0.024):
            d = np.sin(t)[:, None] * [1, 0, 0] + np.cos(t)[:, None] * self.ahead
            far = self.rays.far(self.o + self.up * h * k + d * 0.3, -d)
            r = np.maximum(r, np.where(far < 0.3, 0.3 - far, 0))
        r = np.minimum(r, np.median(r) * 1.35)
        # Round, and room for the hair under it.
        f = np.fft.rfft(r)
        f[7:] = 0
        self.t, self.r = t, np.fft.irfft(f, len(t)) + 0.0075 * k
        # A hat is as large as the head is, and a child's is nearly a man's.
        self.k = float(np.median(self.r)) / HEAD_SIZE

    def reversed(self):
        """The same head looking the other way: for a cap that is worn back to front (`twist` in people.py turns it round again)."""
        import copy

        b = copy.copy(self)
        b.r = np.roll(self.r, len(self.r) // 2)
        return b

    def ring(self, t):
        return np.interp(t % (2 * math.pi), np.append(self.t, 2 * math.pi), np.append(self.r, self.r[0]))

    def at(self, t, r, h):
        """The point r from the middle, h over the ring, at t round it (0 ahead)."""
        t, r, h = np.broadcast_arrays(np.asarray(t, float), np.asarray(r, float), np.asarray(h, float))
        return self.o + (r * np.sin(t))[..., None] * np.array([1.0, 0, 0]) + (r * np.cos(t))[..., None] * self.ahead + h[..., None] * self.up


def turned(block, t, rows, uv=None):
    """A surface of rows (r, h), each an array over t. The last column repeats the first, for the picture's sake."""
    R = np.stack([block.at(t, r, h) for r, h in rows])
    V, _, F = grid(R)
    n = len(t)
    P = V.reshape(len(rows), n, 3)
    # Smooth over the join.
    q = np.arange(len(V)).reshape(len(rows), n)
    q[:, -1] = q[:, 0]
    N = normals(V, q.ravel()[F])
    N = N[q.ravel()]
    u = np.linspace(0, 1, n)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=2).mean(1))])
    UV = np.stack([np.tile(u, len(rows)), np.repeat(s / s[-1], n)], 1)
    return V, N, F, UV, s


class Prop:
    """A thing made of several surfaces on one picture: pictures = dict(col, nor, orm), linear colour already turned to sRGB."""

    def __init__(self, name, pictures, weave=(0, 0, 0), seen=False, **extras):
        self.name, self.pictures, self.weave, self.seen, self.extras = name, pictures, weave, seen, extras
        self.parts = []

    def add(self, V, N, F, UV, W, a=1.0, flip=False):
        F = np.asarray(F)
        f = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
        if (f * N[F[:, 0]]).sum() < 0:
            F = F[:, ::-1]
        if flip:
            F, N = F[:, ::-1], -N
        self.parts.append((V, N, F, UV, W, np.broadcast_to(a, len(V))))
        return self

    @property
    def low(self):
        """All of it as one mesh, as a garment has it."""
        n = np.cumsum([0] + [len(q[0]) for q in self.parts])
        V, N, UV, W, a = (np.concatenate([q[i] for q in self.parts]) for i in (0, 1, 3, 4, 5))
        return dict(V=V, N=N, F=np.concatenate([q[2] + i for q, i in zip(self.parts, n)]), UV=np.clip(UV, 0, 1), W=W, a=a)

    def put(self, g, s, q=80):
        L, P = self.low, self.pictures
        a = L["a"]
        # What several things share is kept under the one name.
        as_ = P.get("name", self.name)
        flat = P["col"].shape[0] < 128
        how = dict(kind="png") if flat else dict(quality=q)
        mat = g.material(self.name, rough=1.0, map=g.picture(P["col"], as_, **how), normal=g.picture(P["nor"], as_ + "_n", q) if "nor" in P else None, orm=g.picture(P["orm"], as_ + "_o", **how), both=True, extras={"kind": "cloth", "weave": list(self.weave)})
        if self.seen:
            g.j["materials"][mat]["alphaMode"] = "BLEND"
        g.mesh(self.name, L["V"], L["N"], L["F"], mat, UV=L["UV"], C=np.stack([a**0.95, a, a**1.05], 1), W=four(L["W"]), skin=s, extras=self.extras)
        print(f"{self.name}: {len(L['F'])} triangles, {len(L['V'])} points")


def hung(n, bone):
    W = np.zeros((n, len(BONES)))
    W[:, BI[bone]] = 1
    return W


def relief_of(H, wide, high):
    """A normal picture out of heights on a flat piece `wide` by `high` metres."""
    n, m = H.shape
    gu, gv = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) * 0.5 * m / wide, (np.roll(H, -1, 0) - np.roll(H, 1, 0)) * 0.5 * n / high
    N = unit(np.stack([-gu, gv, np.ones_like(H)], 2))
    return N * 0.5 + 0.5


def painted(col, H, rough, what, wide, high):
    """A flat piece `wide` by `high` metres as pictures: its colour (linear), its bumps (m), how rough and what it is."""
    n = H.shape[0]
    orm = np.zeros((n // 4, n // 4, 3))
    orm[..., 0], orm[..., 1] = what, rough
    return dict(col=to_srgb(np.clip(col, 0, 1)), nor=relief_of(H, wide, high), orm=orm)


def halmhatt(block):
    """Wide, plaited of palm straw, a dark ribbon round it: what the lifeguards wear."""
    k = block.k
    n = 512
    v, u = np.mgrid[0:n, 0:n]
    u, v = (u + 0.5) / n, (v + 0.5) / n
    t = np.linspace(0, 2 * math.pi, 41)
    r = block.ring(t)
    a = np.sin(t) ** 2
    crown = [(r * m + e * k, np.full_like(t, h * k)) for m, e, h in ((0.02, 0, 0.100), (0.36, 0, 0.1045), (0.66, 0, 0.1060), (0.84, 0, 0.1000), (0.94, 0, 0.0850), (0.985, 0, 0.055), (1.0, 0, 0.026), (1.0, 0.001, 0.0))]
    d = np.linspace(0, 1, 7)[1:]
    brim = [(r + (0.003 + 0.118 * q) * k, k * (0.030 * a * q**2.0 - 0.020 * (1 - a) * q**1.6 - 0.004 * q + 0.0035 * np.sin(3 * t + 1) * q)) for q in d]
    V, N, F, UV, S_ = turned(block, t, crown + brim)
    b = S_[7] / S_[-1]
    W = hung(len(V), "head")
    p = Prop("halmhatt", None, part="head").add(V, N, F, UV, W)
    # The underside, and the edge between.
    keep = slice(len(t) * 6, None)
    U = V[keep] - N[keep] * 0.0028 * k
    F2 = grid(U.reshape(-1, len(t), 3))[2]
    p.add(U, -N[keep], F2, UV[keep], W[keep], a=0.62)
    e0, e1 = V[-len(t):], U[-len(t):]
    p.add(np.concatenate([e0, e1]), np.concatenate([unit(e0 - block.o)] * 2), grid(np.stack([e0, e1]))[2], np.tile(UV[-len(t):], (2, 1)), W[: 2 * len(t)], a=0.9)
    # Plaits laid round and round, each a zigzag of straws.
    rows = 30
    x = v * rows
    f = x - np.floor(x)
    z = np.abs(((u * 150 + (np.floor(x) % 2) * 0.5) % 1) * 2 - 1)
    slant = np.sin((u * 150 + np.where(f > 0.5, f, 1 - f) * 1.4) * 2 * math.pi)
    H = 0.0011 * k * (np.sqrt(np.clip(1 - (2 * f - 1) ** 2, 0, 1)) + 0.30 * slant)
    tone = value_noise(np.stack([u.ravel() * 150, np.floor(x).ravel() * 7.7, 0 * u.ravel()], 1), 3).reshape(n, n)
    col = srgb("#d6b478") * (0.62 + 0.38 * np.sqrt(np.clip(1 - (2 * f - 1) ** 2, 0, 1)) + 0.10 * slant + 0.34 * (tone - 0.5))[..., None]
    col = mix(col, col * np.array([0.80, 0.70, 0.55]), S(v, b * 0.4, b * 0.2) * 0.35 + 0.25 * (tone > 0.86))
    band = S(np.abs(v - b * 0.865), b * 0.105, b * 0.098)
    rib = 0.5 + 0.5 * np.sin(v * n * 1.05)
    col = mix(col, srgb("#23464d") * (0.8 + 0.3 * rib)[..., None], band)
    H = H * (1 - band) + band * (0.0024 * k + 0.0001 * rib)
    H = H + 0.0006 * S(v, 0.975, 0.985)
    p.pictures = painted(col, H, 0.72, 0.42, 0.9 * k, S_[-1])
    return p


def keps(block, front="#e8ddc3", back="#22505a", peak=None, badge="wave", puff=0.0, band=None):
    """A cap: cream in front with a wave on it, petrol behind, the peak bent by many hands. puff: how much wider its crown is than his head, as a captain's is."""
    k = block.k
    n = 512
    v, u = np.mgrid[0:n, 0:n]
    u, v = (u + 0.5) / n, (v + 0.5) / n
    t = np.linspace(-math.pi, math.pi, 41)
    r = block.ring(t)
    ahead = S(np.cos(t), -0.3, 0.9)
    rows = []
    for q in np.linspace(0, 1, 9):
        a = q * math.pi / 2
        m = math.cos(a) ** (0.72 - puff) * (1 + puff * S(q, 0.12, 0.5))
        h = (0.100 + 0.012 * ahead) * math.sin(a) ** 0.92 * (1 - puff)
        rows.append((np.maximum(r * m, 0.002), k * (h - 0.004)))
    rows = rows[::-1]
    V, N, F, UV, S_ = turned(block, t, rows)
    UV[:, 1] *= 0.62
    W = hung(len(V), "head")
    p = Prop("keps", None, (520, 340, 0.4), part="head").add(V, N, F, UV, W)
    low = V.reshape(len(rows), len(t), 3)
    rim = np.stack([low[-1], low[-1] - N.reshape(len(rows), len(t), 3)[-1] * 0.002 * k, low[-2] - N.reshape(len(rows), len(t), 3)[-2] * 0.003 * k])
    p.add(rim.reshape(-1, 3), -np.concatenate([N[-len(t):] * 0.2 + block.up * 0.8, N[-len(t):], N[-2 * len(t):-len(t)]]), grid(rim)[2], np.tile(UV[-len(t):], (3, 1)), hung(3 * len(t), "head"), a=0.6)
    # The button.
    top = block.at(0, 0, (0.100 + 0.012 * 0.6) * k)
    bt = np.arange(8) * math.pi / 4
    bv = np.concatenate([[top + block.up * 0.0045 * k], top + block.up * 0.001 * k + (np.sin(bt)[:, None] * [1, 0, 0] + np.cos(bt)[:, None] * block.ahead) * 0.0068 * k])
    j = np.arange(8)
    p.add(bv, unit(np.concatenate([[block.up], bv[1:] - top + block.up * 0.002])), np.stack([0 * j, 1 + j, 1 + (j + 1) % 8], 1), np.tile([0.02, 0.60], (9, 1)), hung(9, "head"))
    # The peak: two skins and an edge.
    x = np.linspace(-1, 1, 15)
    y = np.linspace(0, 1, 6)
    A = np.radians(62) * x
    base = block.at(A, block.ring(A) + 0.0005 * k, np.full_like(A, 0.001 * k))
    long = 0.074 * k * np.sqrt(np.clip(1 - np.abs(x) ** 2.6, 0, 1)) ** 0.75
    side = np.sin(A)[:, None] * [1, 0, 0]
    out = np.stack([base + (block.ahead[None] + side * 0.10) * (long * q)[:, None] - block.up * (k * (0.016 * x**2 * (0.25 + 0.75 * q) + 0.010 * q**1.5))[:, None] for q in y])
    PV, PN, PF = grid(out)
    if (PN @ block.up).sum() < 0:
        PN, PF = -PN, PF[:, ::-1]
    puv = np.stack([np.tile(0.5 + 0.48 * x, len(y)), np.repeat(0.66 + 0.30 * y, len(x))], 1)
    p.add(PV, PN, PF, puv, hung(len(PV), "head"))
    p.add(PV - PN * 0.0030 * k, -PN, PF[:, ::-1], puv, hung(len(PV), "head"), a=0.55)
    e0 = out[-1]
    e1 = (PV - PN * 0.0030 * k).reshape(out.shape)[-1]
    p.add(np.concatenate([e0, e1]), np.concatenate([np.tile(block.ahead, (len(x), 1))] * 2), grid(np.stack([e0, e1]))[2], np.tile(puv[-len(x):], (2, 1)), hung(2 * len(x), "head"), a=0.9)
    # Paint. u runs from behind over his right to behind again: ahead is the middle.
    cream, petrol = srgb(front), srgb(back)
    crown = v < 0.62
    a = np.abs(u - 0.5)
    q = np.where(crown, v / 0.62, 0)
    ahead_ = crown & (a < 1 / 6)
    grain = fbm(np.stack([u.ravel() * 90, v.ravel() * 60, 0 * u.ravel()], 1), 3, 3).reshape(n, n)
    col = np.where(ahead_[..., None], cream, np.where(crown[..., None], petrol, srgb(peak or back))) * (0.86 + 0.28 * grain)[..., None]
    H = np.zeros((n, n))
    for c in (0, 1 / 6, 1 / 3, 1 / 2):
        H -= 0.0009 * k * np.exp(-(((a - c) / 0.0016) ** 2)) * crown
        for d in (0.006, -0.006):
            H -= 0.0004 * k * np.exp(-(((a - c - d) / 0.0009) ** 2)) * crown * (np.sin(v * 520) > -0.3)
    sweat = crown & (q > 0.965)
    col[sweat] *= 0.7
    if band:
        col = np.where((crown & (q > 0.80))[..., None], srgb(band) * (0.9 + 0.2 * grain)[..., None], col)
    # His own badge: a round sea with one wave standing in it.
    bx, by = (u - 0.5) * 0.60, -(q - 0.60) * 0.155
    rr = np.hypot(bx, by) if badge == "wave" else np.full_like(u, 1.0)
    disc = S(rr, 0.0275, 0.0268) * crown
    ring = S(np.abs(rr - 0.0255), 0.0014, 0.0008) * crown
    lip = 0.004 + 0.013 * np.exp(-(((bx + 0.004) / 0.012) ** 2)) - 0.0035 * np.sin(bx * 240)
    curl = np.hypot(bx - 0.003, by - 0.0065)
    sea = disc * (by < lip)
    col = mix(col, srgb("#e9b65a"), disc * 1.0)
    col = mix(col, srgb("#2a7f86"), sea)
    col = mix(col, srgb("#f1e8d2"), np.maximum(sea * (np.abs(by - lip) < 0.0021), disc * (np.abs(curl - 0.0052) < 0.0011) * (by > 0.002)))
    col = mix(col, srgb("#1c3f49"), ring)
    H += 0.0004 * k * disc
    if badge == "anchor":
        # Gold thread: a ring, a shank, two arms.
        bx, by = bx * 1.25, (by + 0.012) * 1.25
        r2 = np.hypot(bx, by + 0.002)
        gold = np.maximum.reduce([S(np.abs(np.hypot(bx, by - 0.016) - 0.0036), 0.0014, 0.0008), S(np.abs(bx), 0.0015, 0.0009) * (by < 0.012) * (by > -0.013), S(np.abs(r2 - 0.0115), 0.0016, 0.0009) * (by < -0.002), S(np.abs(by - 0.008), 0.0014, 0.0008) * (np.abs(bx) < 0.006)]) * crown
        col = mix(col, srgb("#c79a3c"), gold)
        H += 0.0006 * k * gold
    visor = v > 0.64
    for i in range(6):
        yy = 0.69 + 0.045 * i
        H -= 0.0005 * k * np.exp(-(((v - yy - 0.02 * (2 * u - 1) ** 2) / 0.0014) ** 2)) * visor
    # Bleached on top by all those afternoons.
    col = mix(col, col * 1.35 + 0.02, (S(grain, 0.4, 0.7) * 0.35 * S(q, 0.7, 0.1) * crown + 0.25 * visor * S(v, 0.8, 0.96)))
    p.pictures = painted(col, H, 0.85, 0.05, 0.6 * k, 0.24 * k)
    return p


def solhatt(block, rgb="#c9973f"):
    """A bucket of cotton, stitched round and round."""
    k = block.k
    n = 512
    v, u = np.mgrid[0:n, 0:n]
    u, v = (u + 0.5) / n, (v + 0.5) / n
    t = np.linspace(0, 2 * math.pi, 37)
    r = block.ring(t)
    w = 1 + 0.02 * np.sin(5 * t + 0.6) + 0.015 * np.sin(3 * t)
    rows = [(r * m * (1 if m < 0.9 else w), np.full_like(t, h * k) + 0.002 * k * np.sin(4 * t) * (m > 0.5)) for m, h in ((0.02, 0.094), (0.45, 0.0965), (0.80, 0.0940), (0.91, 0.0880), (0.945, 0.0760), (0.975, 0.050), (1.0, 0.022), (1.01, 0.002))]
    rows += [(r * 1.01 + (0.060 * q) * k * (1 + 0.10 * np.sin(4 * t + 1)), k * (0.002 - 0.040 * q**1.12 + 0.006 * np.sin(4 * t + 1) * q)) for q in (0.2, 0.45, 0.72, 1.0)]
    V, N, F, UV, S_ = turned(block, t, rows)
    b = S_[7] / S_[-1]
    W = hung(len(V), "head")
    p = Prop("solhatt", None, (560, 220, 0.4), part="head").add(V, N, F, UV, W)
    keep = slice(len(t) * 6, None)
    U = V[keep] - N[keep] * 0.0024 * k
    p.add(U, -N[keep], grid(U.reshape(-1, len(t), 3))[2], UV[keep], W[keep], a=0.6)
    e0, e1 = V[-len(t):], U[-len(t):]
    p.add(np.concatenate([e0, e1]), np.concatenate([unit(e0 - block.o)] * 2), grid(np.stack([e0, e1]))[2], np.tile(UV[-len(t):], (2, 1)), W[: 2 * len(t)], a=0.9)
    P = np.stack([u.ravel() * 60, v.ravel() * 26, 0 * u.ravel()], 1)
    grain = fbm(P, 3, 4).reshape(n, n)
    crease = fbm(P * [0.5, 0.16, 1], 9, 3).reshape(n, n)
    col = srgb(rgb) * (0.80 + 0.40 * grain)[..., None]
    H = 0.0022 * k * (crease - 0.5) + 0.0002 * k * (grain - 0.5)
    lines = [b * 0.415, b * 0.98] + [b + (1 - b) * q for q in (0.14, 0.28, 0.42, 0.56, 0.70, 0.84, 0.95)]
    for y in lines:
        H -= 0.0008 * k * np.exp(-(((v - y) / 0.0026) ** 2))
        col = mix(col, col * 0.72, 0.6 * np.exp(-(((v - y) / 0.003) ** 2)))
        col = mix(col, srgb("#efe2bd"), 0.7 * np.exp(-(((v - y - 0.006) / 0.0014) ** 2)) * (np.sin(u * 900) > -0.2))
    for x in (0.25, 0.75):
        H -= 0.0008 * k * np.exp(-(((u - x) / 0.0015) ** 2)) * (v < b)
        for y in (0.52, 0.66):
            e = np.hypot((u - x) * 3.4, (v - b * y) * 1.0) / 0.018
            col = mix(col, srgb("#5a4a30"), S(e, 1.0, 0.8))
            H += 0.0006 * k * np.exp(-((e - 1) ** 2) * 6)
    p.pictures = painted(col, H, 0.92, 0.0, 0.6 * k, S_[-1])
    return p


# Little squares of colour for small hard things: (colour, rough, what it is, how much one sees through it).
BITS = {
    "tort": ("#3a2013", 0.20, 0.5, 1), "black": ("#101113", 0.22, 0.5, 1), "smoke": ("#1b1a19", 0.05, 1, 1), "gold": ("#b98d45", 0.30, 0.62, 1), "amber": ("#8a4a14", 0.05, 1, 0.62),
    "orange": ("#c2511c", 0.06, 1, 1), "white": ("#e9e6dd", 0.35, 0.5, 1), "rubber": ("#e6dfce", 0.62, 0.45, 1), "teal": ("#1f6470", 0.55, 0.45, 1), "coral": ("#d5654a", 0.5, 0.45, 1),
    "sole": ("#2b3a42", 0.7, 0.45, 1), "canvas": ("#e4dcc8", 0.92, 0.0, 1), "lace": ("#f0ece0", 0.9, 0.0, 1), "gum": ("#b07a3e", 0.6, 0.45, 1), "ink": ("#1d4450", 0.9, 0.0, 1), "metal": ("#8f9498", 0.35, 0.7, 1),
}


def bits():
    n = 16
    C, O = np.zeros((4 * n, 4 * n, 4)), np.zeros((4 * n, 4 * n, 3))
    for i, (c, r, w, a) in enumerate(BITS.values()):
        y, x = divmod(i, 4)
        C[y * n:(y + 1) * n, x * n:(x + 1) * n] = [*to_srgb(srgb(c)), a]
        O[y * n:(y + 1) * n, x * n:(x + 1) * n] = [w, r, 0]
    return dict(name="bits", col=C, orm=O)


def bit(name, n):
    y, x = divmod(list(BITS).index(name), 4)
    return np.tile([(x + 0.5) / 4, (y + 0.5) / 4], (n, 1))


def frame_of_glasses(head, shape, wrap):
    """The two rims: outlines (n, 3) as they stand before his eyes, and the lens inside."""
    k = head.k
    c = head.eye
    ex = abs(head.p.J["eye_L"][0])
    rays = Rays((head.p.V, head.F))
    # As near as brow and cheek allow.
    q = np.array([[x * k, c[1] + y * k, 0.4] for x in (0.012, 0.022, 0.034, 0.046) for y in (0.016, 0.0, -0.014)])
    z = 0.4 - rays.far(q, np.tile([0, 0, -1.0], (len(q), 1)))
    zf = max(c[2] + 0.017 * k, np.percentile(z, 86) + 0.003 * k)
    out = []
    for s in (1, -1):
        x, y = shape[:, 0] * k, shape[:, 1] * k
        X = ex * 1.02 + x
        Z = zf - wrap * (np.maximum(0, X - 0.012 * k) ** 2) / k
        out.append(np.stack([s * X, c[1] - 0.002 * k + y, Z], 1))
    return out, zf


def swept(P, r_out, r_deep, closed=True):
    """A flat bar bent along a line: V, N, F. It lies square to the way ahead."""
    n = len(P)
    d = unit(np.roll(P, -1, 0) - np.roll(P, 1, 0)) if closed else unit(np.gradient(P, axis=0))
    z = np.array([0, 0, 1.0])
    o = unit(np.cross(d, z))
    if closed and ((P - P.mean(0)) * o).sum() < 0:
        o = -o
    prof = [(-0.5, -0.4), (-0.5, 0.4), (-0.3, 0.5), (0.3, 0.5), (0.5, 0.4), (0.5, -0.4), (0.3, -0.5), (-0.3, -0.5)]
    V = np.stack([P + o * a * np.reshape(r_out, (-1, 1)) + z * b * r_deep for a, b in prof], 1)
    N = np.stack([unit(o * np.sign(a) * (abs(a) > 0.4) + z * np.sign(b) * (abs(b) >= 0.4) * 0.8 + 1e-6) for a, b in prof], 1)
    m = len(prof)
    i = np.arange(n * m).reshape(n, m)
    j = np.roll(i, -1, 0) if closed else i[1:]
    i0 = i if closed else i[:-1]
    q = np.stack([i0, j, np.roll(j, -1, 1), np.roll(i0, -1, 1)], -1).reshape(-1, 4)
    return V.reshape(-1, 3), N.reshape(-1, 3), tris(q)


def glasses(head, name, shape, bar, lens, rim=0.0042, deep=0.0040, wrap=1.6, seen=False):
    k = head.k
    p = Prop(name, bits(), seen=seen, part="eyes")
    (L, R), zf = frame_of_glasses(head, shape, wrap)
    W = lambda V: hung(len(V), "head")
    for P in (L, R):
        V, N, F = swept(P, np.full(len(P), rim * k), deep * k)
        p.add(V, N, F, bit(bar, len(V)), W(V))
        # The glass bulges a little.
        c = P.mean(0) + [0, 0, 0.0022 * k]
        mid = P * 0.55 + c * 0.45 + [0, 0, -0.0004 * k]
        V = np.concatenate([[c], mid, P])
        n = len(P)
        i = np.arange(n)
        F = np.concatenate([np.stack([0 * i, 1 + i, 1 + (i + 1) % n], 1), tris(np.stack([1 + i, 1 + n + i, 1 + n + (i + 1) % n, 1 + (i + 1) % n], 1))])
        N = unit(np.concatenate([[[0, 0, 1.0]], (mid - c) * [6, 6, 0] + [0, 0, 1.0 * 0.1], (P - c) * [9, 9, 0] + [0, 0, 0.12]]) + [0, 0, 0.35])
        p.add(V, N, F, bit(lens, len(V)), W(V))
    # Over the nose.
    y = 0.007 if name != "runda" else 0.004
    inner = L[np.argmin(np.linalg.norm(L[:, :2] - [0.0, head.eye[1] + y * k], axis=1))]
    t = np.linspace(-1, 1, 7)
    B = np.stack([t * inner[0], inner[1] + 0.0025 * k * (1 - t**2), inner[2] + 0.0018 * k * (1 - t**2)], 1)
    V, N, F = swept(B, np.full(7, rim * 0.95 * k), deep * k, closed=False)
    p.add(V, N, F, bit(bar, len(V)), W(V))
    # The bars over the ears.
    for P, sg in ((L, 1), (R, -1)):
        o = P[np.argmax(P[:, 0] * sg - 0.0 * P[:, 1] + (P[:, 1] - head.eye[1]) * 0.6)]
        ear = np.array([sg * 0.0800 * k, head.eye[1] + 0.006 * k, head.zc + 0.004 * k])
        q = [o + [0, 0, -0.001 * k], o + [sg * 0.004 * k, 0.0005 * k, -0.006 * k], [sg * max(abs(o[0]) + 0.004 * k, 0.076 * k), 0.5 * (o[1] + ear[1]) + 0.001 * k, 0.5 * (o[2] + ear[2])], ear, ear + [-sg * 0.001 * k, -0.010 * k, -0.016 * k], ear + [-sg * 0.004 * k, -0.026 * k, -0.026 * k]]
        q = np.array(q)
        # Never through the temple.
        dist, nn, _ = head.near(q[2:])
        q[2:] += nn * np.maximum(0, 0.0026 * k - dist)[:, None]
        bar_r = np.array([0.0042, 0.0042, 0.0036, 0.0032, 0.0032, 0.0026]) * k * (1 if name != "runda" else 0.45)
        d = unit(np.gradient(q, axis=0))
        up = np.array([0, 1.0, 0])
        a = unit(np.cross(d, up))
        b = np.cross(a, d)
        prof = [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]
        th = 0.0026 * k * (1 if name != "runda" else 0.7)
        V = np.stack([q + a * x * th + b * y * bar_r[:, None] for x, y in prof], 1)
        N = np.stack([unit(a * x + b * y) for x, y in prof], 1)
        i = np.arange(24).reshape(6, 4)
        Fq = np.stack([i[:-1], i[1:], np.roll(i, -1, 1)[1:], np.roll(i, -1, 1)[:-1]], -1).reshape(-1, 4)
        p.add(V.reshape(-1, 3), N.reshape(-1, 3), tris(Fq), bit(bar, 24), hung(24, "head"))
    return p


def wayfarer(n=22):
    a = np.arange(n) * 2 * math.pi / n
    c, s_ = np.cos(a), np.sin(a)
    x = 0.0250 * np.sign(c) * np.abs(c) ** 0.70
    y = 0.0195 * np.sign(s_) * np.abs(s_) ** 0.72
    # Wider above, the outer corner lifted.
    x = x * (1 + 0.10 * y / 0.0195)
    y = y + 0.0030 * np.maximum(0, x / 0.025) * (y > 0) + 0.0008
    return np.stack([x + 0.0012, y], 1)


def circle(n=22):
    a = np.arange(n) * 2 * math.pi / n
    return np.stack([0.0215 * np.cos(a) + 0.0008, 0.0215 * np.sin(a) - 0.0015], 1)


def sport(head):
    """One pane from temple to temple, orange as a sunset."""
    k = head.k
    p = Prop("glasogon_sport", bits(), part="eyes")
    a = np.radians(np.linspace(-66, 66, 23))
    c = head.eye
    zf = frame_of_glasses(head, wayfarer(), 1.6)[1]
    r = 0.080 * k
    zc = zf + 0.0045 * k - r
    x = np.degrees(np.abs(a))
    top_ = c[1] + (0.0185 + 0.0015 * S(x, 0, 30)) * k - 0.004 * k * S(x, 40, 66) - 0.002 * k
    low = c[1] - (0.0205 - 0.0185 * np.exp(-((x / 8.5) ** 2)) - 0.0120 * S(x, 36, 66) ** 1.2) * k
    at = lambda y, e: np.stack([np.sin(a) * (r + e), y, zc + np.cos(a) * (r + e) * 1.02], 1)
    rows = np.stack([at(low + (top_ - low) * q, 0.0028 * k * math.sin(math.pi * q)) for q in np.linspace(0, 1, 5)])
    V, N, F = grid(rows)
    o = np.tile(np.stack([np.sin(a), 0 * a, np.cos(a)], 1), (5, 1))
    if (N * o).sum() < 0:
        N, F = -N, F[:, ::-1]
    p.add(V, N, F, bit("orange", len(V)), hung(len(V), "head"))
    p.add(V - o * 0.0016 * k, -N, F[:, ::-1], bit("smoke", len(V)), hung(len(V), "head"), a=0.6)
    for e in (at(top_, 0), at(low, 0)):
        q, n, f = tube(e, np.full(len(a), 0.0021 * k), 6)
        p.add(q, n, f, bit("white", len(q)), hung(len(q), "head"))
    for i, sg in ((0, -1), (-1, 1)):
        e = 0.5 * (at(top_, 0)[i] + at(low, 0)[i])
        ear = np.array([sg * 0.0805 * k, c[1] + 0.006 * k, head.zc + 0.004 * k])
        q = np.array([e, e + [sg * 0.003 * k, 0, -0.014 * k], 0.5 * (e + ear) + [sg * 0.004 * k, 0, 0], ear, ear + [-sg * 0.003 * k, -0.013 * k, -0.022 * k]])
        dist, nn, _ = head.near(q[1:])
        q[1:] += nn * np.maximum(0, 0.0030 * k - dist)[:, None]
        V, N, F = tube(q, np.array([0.0052, 0.0046, 0.0036, 0.0030, 0.0026]) * k, 6)
        p.add(V, N, F, bit("white", len(V)), hung(len(V), "head"))
    return p


class Foot:
    """One foot from above: which way it points, and how wide it is all along."""

    def __init__(self, sk):
        p = sk.p
        self.p, self.k = p, p.height / 1.795
        k = self.k
        w = p.W[:, [BI["foot_L"], BI["toe_L"]]].sum(1)
        used = np.unique(sk.F0)
        m = used[(w[used] > 0.5)]
        V = p.V[m]
        heel, ball = p.points["foot_L"], p.points["toe_L"]
        self.d = unit((ball - heel) * [1, 0, 1])
        self.x = np.cross([0, 1.0, 0], self.d)  # his left
        self.o = heel * [1, 0, 1]
        Q = np.stack([(V - self.o) @ self.x, V[:, 1], (V - self.o) @ self.d], 1)
        self.Q = Q
        self.back, self.front = Q[Q[:, 1] < 0.03 * k, 2].min(), Q[:, 2].max()
        self.long = self.front - self.back

    def world(self, q, side=1):
        q = np.asarray(q, float)
        P = self.o + q[..., 0:1] * self.x + q[..., 1:2] * np.array([0, 1.0, 0]) + q[..., 2:3] * self.d
        return P * [side, 1, 1]

    def outline(self, n=30, room=0.004, below=0.035):
        """The edge of the sole on the floor, heel to toes and back: (n, 2) as x, z."""
        from scipy.spatial import ConvexHull

        k = self.k
        q = self.Q[self.Q[:, 1] < below * k][:, [0, 2]]
        h = q[ConvexHull(q).vertices]
        h = np.concatenate([h, h[:1]])
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(h, axis=0), axis=1))])
        t = np.linspace(0, s[-1], n, endpoint=False)
        o = np.stack([np.interp(t, s, h[:, i]) for i in (0, 1)], 1)
        for _ in range(3):
            o = 0.25 * np.roll(o, 1, 0) + 0.5 * o + 0.25 * np.roll(o, -1, 0)
        c = o.mean(0)
        d = np.roll(o, -1, 0) - np.roll(o, 1, 0)
        nn = unit(np.stack([d[:, 1], -d[:, 0]], 1))
        if (nn * (o - c)).sum() < 0:
            nn = -nn
        # The arch.
        o = o + nn * room * k
        z = (o[:, 1] - self.back) / self.long
        inner = o[:, 0] < c[0]
        o[:, 0] += 0.007 * k * np.exp(-(((z - 0.42) / 0.16) ** 2)) * inner
        return o, nn

    def weights(self, P, side):
        """Foot behind the ball, toes before it."""
        s = "L" if side > 0 else "R"
        z = (P * [side, 1, 1] - self.o) @ self.d
        b = (self.p.points["toe_L"] - self.o) @ self.d
        t = S(z, b - 0.018 * self.k, b + 0.022 * self.k)
        W = np.zeros((len(P), len(BONES)))
        W[:, BI[f"foot_{s}"]] = 1 - t
        W[:, BI[f"toe_{s}"]] = t
        return W


def flipflops(sk):
    """A sole and a strap: what the island walks in."""
    foot = Foot(sk)
    k = foot.k
    thick = 0.016
    p = Prop("flipflops", bits(), part="feet", sole=thick * k)
    o, nn = foot.outline(34, 0.0055)
    n = len(o)
    i = np.arange(n)
    for side in (1, -1):
        def put(q, N, F, name, a=1.0):
            P = foot.world(q, side)
            M = foot.world(N) - foot.o
            M = M * [side, 1, 1]
            p.add(P, unit(M), F, bit(name, len(P)), foot.weights(P, side), a)
        z = (o[:, 1] - foot.back) / foot.long
        # Turned up a little at the toes and round the heel.
        lift = 0.004 * S(z, 0.8, 1.0) + 0.0015 * S(z, 0.12, 0.0)
        ring = lambda e, y: np.stack([o[:, 0] + nn[:, 0] * e * k, (y + lift) * k, o[:, 1] + nn[:, 1] * e * k], 1)
        up = np.stack([nn[:, 0], 0 * z, nn[:, 1]], 1)
        # Top, a coloured line round the middle, and the tread.
        top_ = ring(-0.002, 0.0006)
        c = top_.mean(0) * [1, 0, 1] + [0, 0.0002 * k, 0]
        inner = c + (top_ - c) * [0.6, 0, 0.6] + [0, 0.0002 * k, 0]
        put(np.concatenate([[c], inner, top_]), np.tile([0, 1.0, 0], (2 * n + 1, 1)), np.concatenate([np.stack([0 * i, 1 + i, 1 + (i + 1) % n], 1), tris(np.stack([1 + i, 1 + n + i, 1 + n + (i + 1) % n, 1 + (i + 1) % n], 1))]), "sole", 0.9)
        for y0, y1, e0, e1, name in ((0.0006, -0.0008, -0.002, 0.0, "sole"), (-0.0008, -0.0060, 0.0, 0.0008, "sole"), (-0.0060, -0.0098, 0.0008, 0.0008, "coral"), (-0.0098, -thick, 0.0008, -0.0008, "rubber")):
            put(np.concatenate([ring(e0, y0), ring(e1, y1)]), np.concatenate([up + [0, 0.6 if y0 > 0 else 0, 0], up]), tris(np.stack([i, (i + 1) % n, n + (i + 1) % n, n + i], 1)), name)
        b = ring(-0.0008, -thick)
        c = b.mean(0)
        put(np.concatenate([[c], b]), np.tile([0, -1.0, 0], (n + 1, 1)), np.stack([0 * i, 1 + i, 1 + (i + 1) % n], 1), "rubber", 0.6)
        # The strap: from between the toes over the foot to both sides.
        J = foot.p.J
        big = 0.5 * (foot.p.points["toe_L"] + foot.world([0, 0, 0]))
        toe = np.array([-0.020 * k, 0, foot.back + foot.long * 0.80])
        # Where the gap between the first two toes is: the lowest place across there.
        q = foot.Q
        row = q[(np.abs(q[:, 2] - toe[2]) < 0.012 * k) & (q[:, 1] > 0.006 * k)]
        if len(row):
            xs = np.linspace(-0.030, 0.0, 13) * k
            h = [row[np.abs(row[:, 0] - x) < 0.005 * k, 1].max(initial=0.0) for x in xs]
            toe[0] = xs[int(np.argmin(h))]
        rays = Rays((foot.p.V, sk.F0))
        def on(x, z_, over=0.0035):
            P = foot.world(np.array([[x, 0.2, z_]]))
            y = 0.2 - rays.far(P, np.array([[0, -1.0, 0]]))[0]
            return np.array([x, (y if 0 < y < 0.12 * k else 0.0) + over * k, z_])
        knot = on(toe[0] + 0.001 * k, toe[2] - 0.012 * k, 0.004)
        for sx, zz in ((-1, 0.40), (1, 0.46)):
            zb = foot.back + foot.long * zz
            j = np.argmin(np.abs(o[:, 1] - zb) + 10 * (np.sign(o[:, 0] - o[:, 0].mean()) != sx))
            a = np.array([o[j, 0] - sx * 0.006 * k, 0.001 * k, zb])
            line = [np.array([toe[0], 0.0, toe[2]]), knot * [1, 0.7, 1] + [0, 0, 0.006 * k], knot]
            for t in np.linspace(0.18, 0.86, 6):
                x, z_ = knot[0] + (a[0] - knot[0]) * t, knot[2] + (zb - knot[2]) * t**0.9
                q1 = on(x, z_, 0.0032)
                fall = np.array([x, max(a[1], q1[1] * 1.0), z_])
                line.append(fall)
            line.append(a)
            L = np.array(line)
            L[2:-1, 1] = 0.25 * np.roll(L[:, 1], 1)[2:-1] + 0.5 * L[2:-1, 1] + 0.25 * np.roll(L[:, 1], -1)[2:-1] + 0.001 * k
            wide = np.array([0.0030, 0.0034, 0.0046, 0.0056, 0.0064, 0.0068, 0.0068, 0.0062, 0.0050, 0.0040]) * k
            d = unit(np.gradient(L, axis=0))
            c2 = np.array([0, -0.02 * k, 0]) + L * [0.0, 0, 1.0] + [L[:, 0].mean() * 0, 0, 0]
            out = unit((L - np.stack([0 * L[:, 0] + 0.002 * k, 0 * L[:, 0], L[:, 2]], 1)) + [0, 1e-4, 0])
            acr = unit(np.cross(d, out))
            out = np.cross(acr, d)
            prof = [(-1, -0.12), (-0.9, 0.35), (0.9, 0.35), (1, -0.12)]
            V = np.stack([L + acr * x * wide[:, None] + out * y * 0.0036 * k for x, y in prof], 1)
            N = np.stack([unit(acr * x * 0.5 + out * (1 if y > 0 else -0.2)) for x, y in prof], 1)
            ii = np.arange(len(L) * 4).reshape(-1, 4)
            F = tris(np.stack([ii[:-1], ii[1:], np.roll(ii, -1, 1)[1:], np.roll(ii, -1, 1)[:-1]], -1).reshape(-1, 4))
            put(V.reshape(-1, 3), N.reshape(-1, 3), F, "teal")
    return p


def sneakers(sk, canvas="#215061", heel_="#c8573c", cap_="#e9e1cd"):
    """Low canvas shoes with a rubber edge, laced, never tied properly."""
    foot = Foot(sk)
    k = foot.k
    thick = 0.022
    o, nn = foot.outline(36, 0.0060)
    n = len(o)
    i = np.arange(n)
    rays = Rays((foot.p.V, sk.F0))

    def foot_top(x, z):
        """How high the foot is over each place on the floor; 0 beside it."""
        P = foot.world(np.stack([x, np.full(np.shape(x), 0.13 * k), z], -1).reshape(-1, 3))
        h = 0.13 * k - rays.far(P, np.tile([0, -1.0, 0], (len(P), 1)))
        return np.where((h > 0) & (h < 0.129 * k), h, 0).reshape(np.shape(x))

    at = lambda q: foot.back + q * foot.long
    # The hole one puts the foot in lies round the ankle; every point of the sole's edge has its own on that ring.
    ankle = (foot.p.points["foot_L"] - foot.o) @ foot.x
    za, rx, rz = at(0.235), 0.0385 * k, 0.060 * k
    a = np.arctan2((o[:, 0] - ankle) / 1.0, (o[:, 1] - at(0.30)) / 1.9)
    a = np.unwrap(a)
    ox, oz = ankle + rx * np.sin(a), za + rz * np.cos(a)
    ahead = np.clip(np.cos(a), 0, 1) ** 1.5
    top_y = (0.060 + 0.016 * np.clip(-np.cos(a), 0, 1) ** 2) * k
    top_y = np.where(np.cos(a) > 0, top_y * (1 - ahead) + ahead * (foot_top(np.full(n, ankle), np.full(n, za + rz)) + 0.006 * k), top_y)
    m = 11
    R = np.zeros((m, n, 3))
    for r, q in enumerate(np.linspace(0, 1, m)):
        t = q ** (1.0 + 0.35 * ahead)
        x, z = o[:, 0] + (ox - o[:, 0]) * t, o[:, 1] + (oz - o[:, 1]) * t
        # The sides stand up straight first and lean in later; over the toes there is a box.
        up = top_y * np.sin(q * math.pi / 2) ** 0.85
        box = 0.031 * k * np.sqrt(np.clip(1 - (1 - np.minimum(1, q / 0.22)) ** 2, 0, 1)) + (top_y - 0.031 * k) * S(q, 0.2, 1.0)
        R[r] = np.stack([x, up * (1 - ahead) + box * ahead, z], 1)
    for turn in range(4):
        # Over the instep and the toes; beside the ankle what lies above is his leg.
        h = np.minimum(foot_top(R[1:-1, :, 0], R[1:-1, :, 2]), top_y) * S(np.cos(a), 0.15, 0.5)
        R[1:-1, :, 1] = np.maximum(R[1:-1, :, 1], h + 0.0042 * k * (h > 0))
        if turn < 3:
            R[1:-1] = 0.5 * R[1:-1] + 0.125 * (R[:-2] + R[2:] + np.roll(R[1:-1], 1, 1) + np.roll(R[1:-1], -1, 1))
    # Beside the foot: never nearer to it than the cloth is thick.
    from scipy.spatial import cKDTree

    used = np.unique(sk.F0)
    Q = foot.world(R[1:].reshape(-1, 3))
    j = used[cKDTree(foot.p.V[used]).query(Q)[1]]
    d = ((Q - foot.p.V[j]) * sk.N0[j]).sum(1)
    push = sk.N0[j] * np.clip(0.0035 * k - d, 0, 0.012 * k)[:, None]
    push = (push * [1, 0.3, 1]).reshape(m - 1, n, 3)
    push = (np.roll(push, 1, 1) + 2 * push + np.roll(push, -1, 1)) / 4
    q = Q + push.reshape(-1, 3) - foot.o
    R[1:] = np.stack([q @ foot.x, q[:, 1], q @ foot.d], 1).reshape(m - 1, n, 3)

    # ---- its picture: round it and up, painted by where each texel lies on the shoe; below that a few plain fields
    size, tall = 256, 200
    vv, uu = np.mgrid[0:tall, 0:size]
    fu, fv = (uu + 0.5) / size * n, (vv + 0.5) / tall * (m - 1)
    c0, r0 = np.floor(fu).astype(int) % n, np.minimum(np.floor(fv).astype(int), m - 2)
    tu, tv = (fu % 1)[..., None], (fv - r0)[..., None]
    P = (R[r0, c0] * (1 - tu) + R[r0, (c0 + 1) % n] * tu) * (1 - tv) + (R[r0 + 1, c0] * (1 - tu) + R[r0 + 1, (c0 + 1) % n] * tu) * tv
    zz, side, up = (P[..., 2] - foot.back) / foot.long, P[..., 0] - ankle, P[..., 1] / k
    weave = value_noise(np.stack([uu.ravel() * 0.9, vv.ravel() * 0.9, 0 * uu.ravel()], 1), 3).reshape(tall, size)
    fade = fbm(np.stack([uu.ravel() * 0.05, vv.ravel() * 0.05, 0 * uu.ravel() + 5], 1), 3, 3).reshape(tall, size)
    ink, white = srgb(canvas), srgb("#e9e1cd")
    col = ink * (0.72 + 0.35 * weave + 0.45 * fade)[..., None]
    H = 0.00012 * weave * k
    dist = lambda e: e * foot.long  # to metres
    cap = dist(zz - 0.815 - 0.05 * (np.abs(side) / (0.045 * k)) ** 2)
    heel = dist(0.135 - zz)
    col = mix(col, srgb(cap_) * (0.86 + 0.14 * fade)[..., None], S(cap, -0.0006, 0.0006))
    col = mix(col, srgb(heel_) * (0.85 + 0.3 * fade)[..., None], S(heel, -0.0006, 0.0006) * (up > 0.012))
    rough = 0.92 - 0.35 * S(cap, -0.0006, 0.0006)
    H += 0.0009 * k * (S(cap, -0.0008, 0.0006) + S(heel, -0.0008, 0.0006))
    for e in (cap + 0.0035, heel + 0.0035, dist(np.abs(zz - 0.47) - 0.012) + 9 * (up > 0.055)):
        col = mix(col, white * 0.9, np.exp(-((e / 0.0007) ** 2)) * (np.sin(P[..., 0] * 2200 + P[..., 1] * 2600) > -0.3) * 0.8)
    # The bound edge round the opening.
    rim = S(fv / (m - 1), 0.955, 0.965)
    col = mix(col, white * 0.8, rim)
    # Eyelets.
    img = np.zeros((size, size, 3))
    img[:tall] = np.clip(col, 0, 1)
    orm = np.zeros((size, size, 3))
    orm[:tall, :, 1], orm[:tall, :, 0] = rough, 0.45 * S(cap, -0.0006, 0.0006)
    fields = {"rubber": ("#e6dfce", 0.60, 0.45), "coral": ("#d5654a", 0.55, 0.45), "canvas": ("#cfc7b2", 0.92, 0.0), "lace": ("#f0ece0", 0.9, 0.0), "gum": ("#b07a3e", 0.6, 0.45), "eye": ("#8f9498", 0.35, 0.7)}
    spot = {}
    w = size // len(fields)
    for f, (name, (rgb, ro, wh)) in enumerate(fields.items()):
        img[tall:, f * w:(f + 1) * w] = srgb(rgb)
        orm[tall:, f * w:(f + 1) * w] = [wh, ro, 0]
        spot[name] = ((f + 0.5) * w / size, (tall + size) / 2 / size)
    flat = np.zeros((size, size))
    flat[:tall] = H
    # Round the outline and up over the instep, m.
    p = Prop("sneakers", dict(col=to_srgb(img), nor=relief_of(flat, 0.68 * k, 0.12 * k), orm=orm), part="feet", sole=thick * k)

    order = np.argsort(o[:, 1])
    mid = lambda q: np.interp(at(q), at(np.linspace(0, 1, 21)), [0.5 * (o[np.abs(o[:, 1] - at(v)) < 0.03 * k, 0].min() + o[np.abs(o[:, 1] - at(v)) < 0.03 * k, 0].max()) for v in np.linspace(0, 1, 21)])
    skin_ = Rays((R.reshape(-1, 3), tris(np.stack([np.arange((m - 1) * n), np.roll(np.arange((m - 1) * n).reshape(m - 1, n), -1, 1).ravel(), np.roll(np.arange((m - 1) * n).reshape(m - 1, n), -1, 1).ravel() + n, np.arange((m - 1) * n) + n], 1))))

    def over(q, x):
        """The height of the shoe's own top."""
        h = 0.2 - skin_.far(np.array([[x, 0.2, at(q)]]), np.array([[0, -1.0, 0]]))[0]
        return h if h > 0 else 0.05 * k

    for side in (1, -1):
        def put(q, N, F, name, a=1.0, uv=None):
            P = foot.world(q, side)
            M = (foot.world(N) - foot.o) * [side, 1, 1]
            p.add(P, unit(M), F, np.tile(spot[name], (len(P), 1)) if uv is None else uv, foot.weights(P, side), a)
        # The upper, its first column once more at the end: the picture goes round.
        G = np.concatenate([R, R[:, :1]], 1)
        V, N, F = grid(G)
        N = N.reshape(m, n + 1, 3)
        N[:, 0] = N[:, -1] = unit(N[:, 0] + N[:, -1])
        N = N.reshape(-1, 3)
        c = np.array([ankle, 0.02 * k, 0])
        if (N * (V - c * [1, 1, 0] - V * [0, 0, 0.9])).sum() < 0:
            N = -N
        uv = np.stack([np.tile(np.arange(n + 1) / n, m), np.repeat(np.arange(m) / (m - 1), n + 1) * (tall - 1) / size + 0.5 / size], 1)
        put(V, N, F, None, 0.95, uv)
        # Down inside the opening.
        inn = R[-1] + (np.stack([np.full(n, ankle), R[-1][:, 1], np.full(n, za)], 1) - R[-1]) * 0.05
        low = R[-1] + (np.stack([np.full(n, ankle), R[-1][:, 1], np.full(n, za)], 1) - R[-1]) * 0.14 - [0, 0.009 * k, 0]
        face = unit(np.stack([np.full(n, ankle), R[-1][:, 1], np.full(n, za)], 1) - R[-1])
        put(np.concatenate([R[-1], inn, low]), np.concatenate([face * 0.3 + [0, 1, 0], face + [0, 0.4, 0], face]), tris(np.concatenate([np.stack([i + b, (i + 1) % n + b, n + b + (i + 1) % n, n + b + i], 1) for b in (0, n)])), "canvas", 0.55)
        # The rubber edge and the sole.
        ring = lambda e, y: np.stack([o[:, 0] + nn[:, 0] * e * k, np.full(n, y * k), o[:, 1] + nn[:, 1] * e * k], 1)
        up_ = np.stack([nn[:, 0], 0 * i, nn[:, 1]], 1)
        for y0, y1, e0, e1, name in ((0.0085, 0.0070, 0.0004, 0.0036, "rubber"), (0.0070, -0.0050, 0.0036, 0.0040, "rubber"), (-0.0050, -0.0080, 0.0040, 0.0040, "coral"), (-0.0080, -thick, 0.0040, 0.0020, "rubber")):
            put(np.concatenate([ring(e0, y0), ring(e1, y1)]), np.concatenate([up_ + [0, 1.0 if y0 > 0.008 else 0, 0], up_]), tris(np.stack([i, (i + 1) % n, n + (i + 1) % n, n + i], 1)), name)
        b = ring(0.0020, -thick)
        put(np.concatenate([[b.mean(0)], b]), np.tile([0, -1.0, 0], (n + 1, 1)), np.stack([0 * i, 1 + i, 1 + (i + 1) % n], 1), "gum", 0.6)
        # Laces, over and under.
        rows = np.linspace(0.70, 0.45, 6)
        w = 0.0165 * k
        for q, q2 in zip(rows, rows[1:]):
            for d in (1, -1):
                L = np.array([[mid(q + (q2 - q) * t) - d * w * (1 - 2 * t), 0, at(q + (q2 - q) * t)] for t in np.linspace(0, 1, 5)])
                L[:, 1] = [over(q + (q2 - q) * t, x) + (0.0022 + (0.0014 if d > 0 else 0) * math.sin(math.pi * t) - (0.0026 if t in (0.0, 1.0) else 0)) * k for t, x in zip(np.linspace(0, 1, 5), L[:, 0])]
                put(*tube(L, 0.0020 * k, 4), "lace")
        q = rows[-1]
        c = np.array([mid(q), over(q, mid(q)) + 0.0045 * k, at(q)])
        for d in (1, -1):
            t = np.linspace(0, 2 * math.pi, 9)
            L = c + np.stack([d * 0.0165 * (1 - np.cos(t)), 0.003 * np.sin(t) - 0.0075 * (1 - np.cos(t)), 0.008 * np.sin(t) + 0.004 * (1 - np.cos(t))], 1) * k
            put(*tube(L, 0.0020 * k, 4), "lace")
            t = np.linspace(0, 1, 5)
            L = c + np.stack([d * (0.004 + 0.022 * t), 0.002 - 0.020 * t**1.4, 0.006 + 0.020 * t], 1) * k
            put(*tube(L, 0.0018 * k, 4), "lace")
    # The foot itself is not drawn in them.
    V = sk.p.V[sk.src]
    w = share(sk.W, ("foot", "toe"))
    p.hides = (w > 0.35) & (V[:, 1] < 0.055 * k)
    return p


def press_under(head, block, d):
    """
    A hat on a head of hair: what would stand through the crown is pressed on
    to the skull, below the band the hair comes out again. Three numbers and a
    mark (well up in the crown: not drawn at all) for every point.
    """
    k = head.k
    V = d["V"]
    q = V - block.o
    h = q @ block.up / k
    x, z = q[:, 0], q @ block.ahead
    r, t = np.hypot(x, z), np.arctan2(x, z)
    room = block.ring(t) - 0.0060 * k
    # Above the band nothing is wider than the hat; under it that wears off over a hand's breadth.
    tight = S(h, -0.065, -0.004)
    want = np.where(r > room, room, r)
    to = r + (want - r) * tight
    dome = 0.085 * k
    P = block.o + (np.sin(t) * to)[:, None] * [1, 0, 0] + (np.cos(t) * to)[:, None] * block.ahead + ((np.minimum(h * k, dome * np.sqrt(np.clip(1 - (to / np.maximum(room, 1e-3)) ** 2 * 0.72, 0.02, 1)))))[:, None] * block.up
    out = np.zeros((len(V), 4), np.float32)
    move = P - V
    move[d["lash"]] = 0
    out[:, :3] = move
    out[:, 3] = (h > 0.012) & ~d["lash"]
    # In a byte each, as parts of the furthest.
    far = float(np.abs(out[:, :3]).max())
    out[:, :3] /= max(far, 1e-6)
    return np.round(out * 127).astype(np.int8), far


def props(sk, to, head, only=None):
    """All that is not cut from cloth. Gives what covers the body."""
    block = HatBlock(head)
    make = {
        "halmhatt": lambda: halmhatt(block), "keps": lambda: keps(block), "solhatt": lambda: solhatt(block),
        "solglasogon": lambda: glasses(head, "solglasogon", wayfarer(), "tort", "smoke", rim=0.0056, deep=0.0046),
        "runda": lambda: glasses(head, "runda", circle(), "gold", "amber", rim=0.0021, deep=0.0021, wrap=1.1, seen=True),
        "glasogon_sport": lambda: sport(head), "flipflops": lambda: flipflops(sk), "sneakers": lambda: sneakers(sk),
    }
    hides = {}
    for name, f in make.items():
        if only is None or name in only:
            p = f()
            p.put(*to(name))
            if hasattr(p, "hides"):
                hides[name] = p.hides
    return hides


# ------------------------------------------------------------ the whole man --

HAIR = ("surf", "langt", "kort", "knut", "buzz")


def heads_of_hair(to, head, sk, styles=HAIR):
    """
    Every haircut as a mesh of its own, each knowing how it lies under a hat.
    The picture of the strands is in the first one's file only: whoever comes
    later in another file borrows it (render/skin.ts, `more`).
    """
    block = HatBlock(head)
    has = to("hair_" + styles[0])[0]
    pic = has.picture(strands(), "strands", 78)
    for style in styles:
        name = "hair_" + style
        g, s = to(name)
        d = haircut(head, sk, style)
        press, far = press_under(head, block, d)
        mat = g.material(name, rough=1, map=pic if g is has else None, cut=0.36, both=True, extras={"kind": "hair"})
        g.mesh(name, d["V"], d["N"], d["F"], mat, UV=d["UV"], C=d["C"], W=four(d["W"]), skin=s, extras={"part": "hair", "press": far}, more={"_PRESS": press})
        print(f"{name}: {len(d['F'])} triangles, {len(d['V'])} points")


def halved(a):
    """A picture at half its size."""
    n = a.shape[0] // 2
    return a.reshape(n, 2, n, 2, -1).mean((1, 3))


def body(g, s, sk, hides, fine=None):
    """
    His skin, eyes and teeth. hides: what each garment covers of it. With
    fine, a second file, the pictures go into the first at half their size and
    whole into that one, on a scrap that carries them and is thrown away.
    """
    col, nor, orm = sk.paint()
    m = sk.whole()
    small = halved(orm)
    if fine is not None:
        scrap = fine.material("skin_fine", rough=1.0, map=fine.picture(col, "skin_fine", 80, whole=True), normal=fine.picture(nor, "skin_fine_n", 76, whole=True), orm=fine.picture(small, "skin_fine_o", 76, whole=True), extras={"kind": "skin"})
        fine.mesh("skin_fine", np.eye(3) * 0.001, np.tile([0, 0, 1.0], (3, 1)), [[0, 1, 2]], scrap, UV=np.zeros((3, 2)))
        n = halved(nor) * 2 - 1
        col, nor, small = halved(col), unit(n) * 0.5 + 0.5, halved(small)
    mat = g.material("skin", rough=1.0, map=g.picture(col, "skin", 84), normal=g.picture(nor, "skin_normal", 80), orm=g.picture(small, "skin_orm", 78), extras={"kind": "skin"})
    names, bits = cover(hides, len(m["V"]))
    g.mesh("body", m["V"], m["N"], m["F"], mat, UV=m["UV"], C=m["C"], W=four(m["W"]), skin=s, extras={"cover": names}, more={"_COVER": bits})
    print(f"body: {len(m['F'])} triangles, {len(m['V'])} points")


def cover(hides, n):
    """The bits of `_COVER`: one for each garment, for each point of the body."""
    names = list(hides)
    bits = np.zeros(n, np.int64)
    for i, k in enumerate(names):
        bits[: len(hides[k])] |= hides[k].astype(np.int64) << i
    return names, np.stack([bits & 0xFFFF, bits >> 16], 1).astype(np.uint16)


# What he has on the first time (content/wardrobe.ts, FIRST_LOOK).
FIRST = ("hair_surf", "linne", "shorts")


def main(out, size=2048, pack=True):
    sk = Skin(hero(), target=10200, size=size, **LOOK)
    head = Head(sk.p, sk)
    # Everything in the second file is unpacked at once and lies in the memory: no larger than one sees from two metres.
    door, rest = Glb(), Glb(widest=768)
    rigs = [g.rig(sk.p.points, extras={f"lid_{k}": {"shut": 30} for k in "LR"}) for g in (door, rest)]
    to = lambda name: (door, rigs[0]) if name in FIRST else (rest, rigs[1])
    heads_of_hair(to, head, sk)
    hides = sew(sk, to, size=size // 2)
    hides.update(props(sk, to, head))
    body(door, rigs[0], sk, hides, fine=rest)
    for g, name in ((rest, "wear"), (door, "man")):
        path = os.path.join(out, name + ".v1.glb")
        n = g.save(path, pack=pack)
        print(f"{path}: {n / 1e6:.2f} MB", {k: v // 1000 for k, v in g.sizes.items()})


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "public", "dyning"), int(os.environ.get("SIZE", 2048)), not os.environ.get("LOOSE"))
