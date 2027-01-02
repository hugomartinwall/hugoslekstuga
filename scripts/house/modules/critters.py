"""
Who flies and crawls in the garden: three butterflies, a bumblebee, a ladybird
and a snail. They are nature, so they are life size, which is large here: the
brimstone is a metre across.

    python scripts/house/modules/critters.py --preview /tmp/look.png --cam 0,1.2,4 --look 0,0,0 --fov 24 --show peacock

Everything is modelled at the origin, its head toward +z and its back up, and
nothing is baked: where they go and how they move is written in
lib/house/engine/critters.ts, and the browser asks the block of light in the air
how bright it is there. `_l` is the wing at -x, `_r` the one at +x; a wing is made
open and flat and turns about its own hinge. An anchor with a creature's name
says how far its feet are below its pivot (`stand`).
"""

import math
import os
import random
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from kit import *  # noqa: E402,F403
import garden  # noqa: E402
from plants import colour, paint  # noqa: E402

A = sys.argv[1:]
M = Module("critters", seed=3)
R = random.Random(21)
# a coat of hair, and what is bare and smooth on a small animal
COAT = M.material("coat", color="#ffffff", rough=1.0)
SHINE = M.material("shine", n="gloss", c="gloss", color="#ffffff", rough=0.8)


def mixed(a, b, k):
    k = max(0.0, min(1.0, k))
    return colour(a) * (1 - k) + colour(b) * k


def through(points, x):
    """A smooth line through [(x, y), ...]."""
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    i = max(0, min(len(xs) - 2, int(np.searchsorted(xs, x) - 1)))
    p = [ys[max(0, min(len(ys) - 1, i + k))] for k in (-1, 0, 1, 2)]
    t = (x - xs[i]) / (xs[i + 1] - xs[i])
    return 0.5 * (2 * p[1] + (p[2] - p[0]) * t + (2 * p[0] - 5 * p[1] + 4 * p[2] - p[3]) * t**2 + (3 * p[1] - p[0] - 3 * p[2] + p[3]) * t**3)


# ---------------------------------------------------------------- butterflies

# Outlines from the hinge: degrees (0 is straight out, 90 straight ahead) and how
# far the edge is, for a wing that is 1 long.
HOOKED = (((50, 0.35), (47, 0.70), (43, 0.95), (40, 1.05), (36.5, 0.98), (30, 0.90), (20, 0.84), (8, 0.79), (-4, 0.75), (-13, 0.69), (-19, 0.52), (-24, 0.28)),
          ((9, 0.35), (2, 0.60), (-9, 0.71), (-21, 0.75), (-32, 0.78), (-41, 0.85), (-49, 0.76), (-62, 0.71), (-75, 0.61), (-86, 0.45), (-95, 0.28)))
ROUND = (((52, 0.35), (48, 0.72), (43, 0.95), (37, 1.00), (29, 0.97), (17, 0.88), (4, 0.80), (-9, 0.72), (-17, 0.58), (-23, 0.30)),
         ((8, 0.35), (0, 0.62), (-13, 0.76), (-29, 0.82), (-45, 0.82), (-61, 0.77), (-75, 0.66), (-88, 0.48), (-96, 0.28)))
CUT = (((51, 0.40), (47.5, 0.76), (43, 0.98), (39, 1.03), (34.5, 0.95), (28.5, 0.90), (22, 0.945), (14, 0.87), (5, 0.82), (-4, 0.785), (-12, 0.72), (-18, 0.55), (-24, 0.28)),
       ((8, 0.35), (1, 0.62), (-10, 0.75), (-22, 0.81), (-33, 0.82), (-41, 0.89), (-47, 0.80), (-58, 0.785), (-70, 0.71), (-82, 0.57), (-94, 0.32)))


def sheet(outline, L, ink, side, n, y=0.0, flip=False):
    """One half of a wing. ink(x, z, r, k): its colour at a place (the wing 1
    long), r of the way to the edge, k of the way round. n: how fine."""
    nt, nr = n
    a0, a1 = outline[0][0], outline[-1][0]
    pts = sorted((-a, r) for a, r in outline)
    v, t, f = [(side * 0.0, y, 0.0)], [ink(0, 0, 0, 0.5)], []
    for i in range(nt + 1):
        k = i / nt
        a = a0 + (a1 - a0) * k
        far = through(pts, -a)
        for j in range(1, nr + 1):
            r = 0.5 * j / nr + 0.5 * math.sin(math.pi / 2 * j / nr)      # closer together at the edge, where the hems are
            x, z = far * r * math.cos(math.radians(a)), far * r * math.sin(math.radians(a))
            # a wing is not a board: it bulges between its root and its edge, and every vein is a fold
            up = 0.075 * r * (1 - r) + 0.035 * r * r + 0.0022 * math.cos(i * 2 * math.pi / 3) * r
            v.append((side * x * L, y + up * L, z * L))
            t.append(ink(x, z, r, k))
    for i in range(nt):
        a, b = 1 + i * nr, 1 + (i + 1) * nr
        f.append((0, a, b))
        f += [(a + j, a + j + 1, b + j + 1, b + j) for j in range(nr - 1)]
    if (side > 0) == flip:
        f = [q[::-1] for q in f]
    return v, f, t


def spots(c, x, z, *rings):
    """Round marks, the later on top of the earlier: (x, z, radius, colour, how soft)."""
    for px, pz, r, ink, soft in rings:
        d = math.hypot(x - px, z - pz)
        c = mixed(c, ink, (r - d) / soft + 0.5)
    return c


def at(deg, r):
    return r * math.cos(math.radians(deg)), r * math.sin(math.radians(deg))


def lemon(fore):
    dot = at(21, 0.50) if fore else at(-33, 0.43)

    def ink(x, z, r, k):
        c = mixed("#d3e414", "#f3f03c", r)
        c = c * (0.90 if round(k * 24) % 3 == 0 and r > 0.25 else 1.0)      # its veins
        c = mixed(c, "#b4cc28", (0.18 - r) * 5)
        return spots(c, x, z, (*dot, 0.034, "#e8801e", 0.02))

    return ink


def blue(fore):
    def ink(x, z, r, k):
        c = mixed("#2340dc", "#5c86f8", 0.2 + 0.6 * r)
        c = c * (0.80 if round(k * 20) % 3 == 0 and r > 0.3 else 1.0)
        c = mixed(c, "#b9c6ee", (0.22 - r) * 5)
        c = mixed(c, "#1d1f46", (r - 0.875) * 22)
        return mixed(c, "#fbfaf4", (r - 0.965) * 70)                         # and a white fringe

    return ink


def peacock(fore):
    eye = at(35.5, 0.79) if fore else at(-17, 0.56)
    small = [at(a, r) for a, r in ((19, 0.74), (11, 0.70), (3, 0.665))]

    def ink(x, z, r, k):
        c = mixed("#7c2312", "#b84322", 0.2 + 0.8 * r)
        c = c * (0.84 if round(k * 32) % 4 == 0 and r > 0.3 else 1.0)
        c = mixed(c, "#3a2720", (r - 0.86) * 14)                             # a soft dark hem
        c = mixed(c, "#8d7c70", (r - 0.96) * 30)
        if fore:
            c = mixed(c, "#2a1712", (0.055 - k) * 40)                        # the front edge, in short strokes
            c = mixed(c, "#e7c46c", 1.2 * max(0.0, math.sin(r * 34)) * (0.05 - k) * 40)
            c = spots(c, x, z, (*at(45, 0.50), 0.075, "#1b1012", 0.03), (*at(43.5, 0.635), 0.055, "#e9c873", 0.03))
            c = spots(c, x, z, (*eye, 0.180, "#e8c878", 0.02), (eye[0] - 0.022, eye[1] - 0.006, 0.148, "#1a1420", 0.02), (eye[0] + 0.008, eye[1], 0.108, "#4a6fd0", 0.025), (eye[0] - 0.022, eye[1] - 0.012, 0.064, "#6e1d1c", 0.02), (eye[0] - 0.005, eye[1] + 0.004, 0.018, "#e6ecff", 0.014))
            for p in small:
                c = spots(c, x, z, (*p, 0.020, "#dfe6ff", 0.014))
        else:
            c = mixed(c, "#4a3a34", (0.30 - r) * 4)
            c = spots(c, x, z, (*eye, 0.190, "#b8a488", 0.025), (*eye, 0.152, "#15121c", 0.02), (eye[0] + 0.012, eye[1] + 0.01, 0.094, "#3f7fe6", 0.025), (eye[0] - 0.005, eye[1] - 0.02, 0.042, "#15121c", 0.02))
        return c

    return ink


def bark(x, z, r, k):
    """The other side of a peacock: a dead leaf, or a piece of bark."""
    c = mixed("#1d1614", "#3b2d27", 0.5 + 0.5 * math.sin(r * 40 + math.sin(k * 25) * 1.5))
    return c * (0.8 + 0.4 * r)


def hair(profile, n, length, width, inks, squash=1.0, part=(0, 1)):
    """Short hairs all over a body made by along(): each one blade, standing out a little every way. part: from
    where to where along it."""
    z = [p[0] for p in profile]
    weight = np.interp(np.linspace(0, 1, 200), np.linspace(0, 1, len(z)), [p[1] for p in profile])
    v, f, t = [], [], []
    while len(f) < n:
        k = R.randrange(200)
        if R.random() * max(weight) > weight[k]:
            continue
        at_ = part[0] + (part[1] - part[0]) * (k + R.random()) / 200
        place = z[0] + (z[-1] - z[0]) * at_
        r, lift = (np.interp(place, z, [p[i] for p in profile]) for i in (1, 2))
        slope = (np.interp(place + 0.01, z, [p[1] for p in profile]) - np.interp(place - 0.01, z, [p[1] for p in profile])) / 0.02
        a = R.uniform(0, 2 * math.pi)
        p = np.array([math.cos(a) * r, lift + math.sin(a) * r * squash, place])
        q = np.array([math.cos(a), math.sin(a), -slope])
        q = q / np.linalg.norm(q) + np.array([R.gauss(0, 0.28) for _ in range(3)]) + np.array([0, 0, -0.35])      # combed back
        q /= np.linalg.norm(q)
        s = np.cross(q, [R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-1, 1)])
        s /= np.linalg.norm(s) or 1
        L = length * R.uniform(0.6, 1.3)
        b, c = len(v), np.asarray(inks(p), float) * R.uniform(0.8, 1.2)
        v += [p - s * width / 2, p + s * width / 2, p + q * L]
        t += [tuple(c * 0.7), tuple(c * 0.7), tuple(c * 1.15)]
        f.append((b, b + 1, b + 2))
    M.mesh([tuple(x) for x in v], f, "petal", tint=t, smooth=True, jitter=False)


def along(profile, seg, mat, ink, squash=1.0, y=0.0):
    """A body: rings along z, [(z, radius, lift), ...] from behind to the front."""
    v, f, t = [], [], []
    for z, r, lift in profile:
        for j in range(seg):
            a = 2 * math.pi * j / seg
            p = (math.cos(a) * r, y + lift + math.sin(a) * r * squash, z)
            v.append(p)
            t.append(tuple(ink(np.array(p))))
    for i in range(len(profile) - 1):
        for j in range(seg):
            k = (j + 1) % seg
            f.append((i * seg + j, i * seg + k, (i + 1) * seg + k, (i + 1) * seg + j))
    f.append(tuple(range(seg - 1, -1, -1)))
    f.append(tuple((len(profile) - 1) * seg + j for j in range(seg)))
    M.mesh(v, f, mat, tint=t, smooth=True, jitter=False)


def butterfly(name, L, shape, inks, body, hairs, horns, fine, under=None, stand=0.10):
    """L: the length of a front wing. inks: what its wings look like, body: (behind, middle) of its back."""
    s = L / 0.52
    with M.part(name, origin=(0, 0, 0), baked=False):
        prof = [(-0.27, 0.004, -0.02), (-0.25, 0.018, -0.02), (-0.19, 0.026, -0.018), (-0.12, 0.030, -0.012), (-0.065, 0.026, -0.004), (-0.04, 0.036, 0), (0.0, 0.046, 0.004), (0.045, 0.040, 0.004),
                (0.065, 0.024, 0.002), (0.085, 0.029, 0.002), (0.105, 0.024, 0), (0.118, 0.008, 0)]
        ink = lambda p: mixed(body[0], body[1], (p[2] / s + 0.07) * 14) * (0.86 if math.sin(p[2] / s * 190) > 0.3 and p[2] < -0.06 * s else 1.0)
        prof = [(z * s, r * s, y * s) for z, r, y in prof]
        along(prof, 8, COAT, ink)
        hair(prof, 320, 0.040 * s, 0.0055 * s, lambda p: colour(hairs), part=(0.52, 0.94))
        for q in (-1, 1):
            M.ball(0.014 * s, (q * 0.021 * s, 0.008 * s, 0.096 * s), SHINE, seg=7, rings=5, tint="#2a1c18")
            # its horns, each with a small club
            M.tube([(q * 0.010 * s, 0.016 * s, 0.112 * s), (q * 0.05 * s, 0.06 * s, 0.20 * s), (q * 0.095 * s, 0.085 * s, 0.285 * s)], [0.0045 * s, 0.0035 * s, 0.0035 * s], COAT, seg=4, tint=horns, smooth_path=2)
            M.ball(0.009 * s, (q * 0.098 * s, 0.087 * s, 0.292 * s), COAT, seg=5, rings=4, tint=horns)
            for z0, z1, out in ((0.035, 0.085, 0.085), (0.005, -0.01, 0.105), (-0.02, -0.085, 0.095)):
                M.tube([(q * 0.02 * s, -0.03 * s, z0 * s), (q * out * 0.72 * s, -0.045 * s, (z0 + z1) / 2 * s), (q * out * s, -stand * s, z1 * s)], 0.0045 * s, COAT, seg=3, tint=hairs, caps=False)
    hinge = (0.022 * s, 0.020 * s, 0.012 * s)
    for side, tag in ((-1, "l"), (1, "r")):
        with M.part(f"{name}_wing_{tag}", origin=(side * hinge[0], hinge[1], hinge[2]), baked=False):
            with M.at((side * hinge[0], hinge[1], hinge[2])):
                for i, (o, k) in enumerate(zip(shape, (1.0, 1.0))):
                    v, f, t = sheet(o, L * k, inks[i], side, fine[i], y=0.004 * (1 - i))
                    M.mesh(v, f, "petal", tint=[tuple(c) for c in t], smooth=True, jitter=False)
                    if under:
                        v, f, t = sheet(o, L * k, under, side, (fine[i][0] // 2, fine[i][1] // 2), y=0.004 * (1 - i) - 0.008, flip=True)
                        M.mesh(v, f, "petal", tint=[tuple(c) for c in t], smooth=True, jitter=False)
    M.anchor(name, (0, 0, 0), stand=round(stand * s, 3), span=round(L * 2 * 0.78, 2))


# ---------------------------------------------------------------- the bumblebee


def bee():
    black, gold, white = "#221a15", "#f2b21c", "#f5ecd8"

    def ink(p):
        z = p[2]
        c = mixed(gold, black, (0.155 - z) * 60)                # a collar
        c = mixed(c, gold, 3 - abs(z + 0.075) * 130)            # a belt
        return mixed(c, white, (-0.175 - z) * 60)               # and a white tail

    with M.part("bee", origin=(0, 0, 0), baked=False):
        thorax = [(-0.03, 0.055, 0), (-0.01, 0.088, 0.004), (0.03, 0.108, 0.008), (0.075, 0.110, 0.008), (0.115, 0.094, 0.004), (0.14, 0.066, 0), (0.15, 0.03, -0.004)]
        belly = [(-0.245, 0.008, -0.030), (-0.235, 0.040, -0.026), (-0.20, 0.080, -0.018), (-0.15, 0.108, -0.010), (-0.09, 0.118, -0.004), (-0.04, 0.104, 0), (0.0, 0.066, 0)]
        along(belly, 12, COAT, ink, 0.92)
        along(thorax, 12, COAT, ink, 0.94)
        hair(belly, 1200, 0.037, 0.0068, ink, 0.92)
        hair(thorax, 1200, 0.041, 0.0068, ink, 0.94)
        # its face with a moustache, its eyes and its elbows
        face = [(0.125, 0.045, -0.026), (0.155, 0.061, -0.030), (0.185, 0.060, -0.034), (0.212, 0.046, -0.038), (0.230, 0.022, -0.042)]
        along(face, 12, COAT, lambda p: colour(black), 1.1)
        hair(face, 260, 0.030, 0.0055, lambda p: mixed(black, gold, (-0.045 - p[1]) * 50 + (p[2] - 0.2) * 20), 1.1)
        for q in (-1, 1):
            M.ball(0.026, (q * 0.048, -0.026, 0.192), SHINE, seg=10, rings=8, squash=1.6, tint="#0e0b0b")
            M.tube([(q * 0.018, 0.005, 0.222), (q * 0.055, 0.035, 0.262), (q * 0.090, 0.005, 0.315)], 0.0065, COAT, seg=4, tint=black)
            for z0, z1, out in ((0.09, 0.13, 0.135), (0.035, 0.02, 0.165), (-0.02, -0.12, 0.155)):
                M.tube([(q * 0.05, -0.085, z0), (q * out * 0.85, -0.085, (z0 + z1) / 2), (q * out, -0.165, z1)], [0.014, 0.012, 0.006], COAT, seg=5, tint=black)
            # what it has gathered so far
            M.ball(0.026, (q * 0.138, -0.112, -0.060), COAT, seg=8, rings=6, squash=1.4, tint="#f0961c")
    for side, tag in ((-1, "l"), (1, "r")):
        h = (side * 0.045, 0.085, 0.060)
        with M.part(f"bee_wing_{tag}", origin=h, baked=False):
            with M.at(h):
                for k, (o, L, y) in enumerate((((( -2, 0.25), (-8, 0.70), (-15, 1.0), (-24, 1.02), (-34, 0.92), (-46, 0.66), (-58, 0.35), (-66, 0.18)), 0.34, 0.004),
                                               (((-40, 0.22), (-46, 0.62), (-54, 0.82), (-64, 0.80), (-76, 0.55), (-86, 0.25)), 0.26, 0.0))):
                    film = lambda x, z, r, a: mixed("#d8d2c0", "#a8a08c", r) * (0.62 if round(a * 12) % 3 == 0 or a < 0.07 else 1.0)
                    v, f, t = sheet(tuple((a, r) for a, r in o), L, film, side, (12, 6), y=y)
                    M.mesh(v, f, "petal", tint=[tuple(c) for c in t], smooth=True, jitter=False)
    M.anchor("bee", (0, 0, 0), stand=0.165, span=0.62)


# ---------------------------------------------------------------- the ladybird


def ladybird():
    red, black, white = "#f2452a", "#15100f", "#f4ecd8"     # lighter than paint: it climbs in the shade
    a, b, c = 0.056, 0.058, 0.066        # half its width, its height, half its length
    marks = [(0.0, 0.047, 0.0125), (0.029, 0.020, 0.0115), (0.037, -0.014, 0.0130), (0.017, -0.041, 0.0110)]

    with M.part("ladybird", origin=(0, 0, 0), baked=False):
        belly = [(-0.062, 0.006, 0.014), (-0.050, 0.030, 0.014), (-0.02, 0.044, 0.014), (0.02, 0.044, 0.014), (0.048, 0.030, 0.014), (0.056, 0.01, 0.014)]
        along(belly, 9, SHINE, lambda p: colour(black), 0.35)
        # folded away under its cases: what it flies with
        for q in (-1, 1):
            film = lambda x, z, r, k: mixed("#7d6a50", "#b5a180", r) * (0.6 if round(k * 9) % 3 == 0 else 1.0)
            v, f, t = sheet(((-62, 0.3), (-70, 0.8), (-80, 1.0), (-92, 1.0), (-104, 0.8), (-112, 0.4)), 0.112, film, q, (9, 4))
            M.mesh([(x + q * 0.012, y + 0.026, z + 0.045) for x, y, z in v], f, "petal", tint=[tuple(c) for c in t], smooth=True, jitter=False)
        # its back, which is the dark line between the two cases
        ridge = [(0.008 + b * 0.985 * math.sin(p) ** 0.8, -c * math.cos(p) - 0.004) for p in (math.pi * (0.06 + 0.83 * i / 12) for i in range(13))]
        M.mesh([(x, y, z) for y, z in ridge for x in (-0.004, 0.004)], [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(12)], SHINE, tint=black, smooth=True, jitter=False)
        # its shield, with a white corner on each side, and its head
        cap = lambda p: mixed(black, white, 3.0 - math.hypot(abs(p[0]) - 0.030, p[2] - 0.062, p[1] - 0.030) * 210)
        shield = [(0.040, 0.046, 0.016), (0.046, 0.0445, 0.016), (0.052, 0.0415, 0.016), (0.058, 0.0375, 0.0155), (0.064, 0.032, 0.015), (0.070, 0.0235, 0.014), (0.0735, 0.015, 0.014), (0.075, 0.006, 0.014)]
        along(shield, 26, SHINE, cap, 0.72)
        M.ball(0.017, (0, 0.018, 0.078), SHINE, seg=8, rings=6, squash=0.8, tint=black)
        for q in (-1, 1):
            M.ball(0.0042, (q * 0.0125, 0.0235, 0.0855), SHINE, seg=7, rings=5, tint=white)
            M.tube([(q * 0.007, 0.018, 0.092), (q * 0.014, 0.022, 0.101), (q * 0.022, 0.018, 0.107)], [0.0016, 0.0016, 0.0026], COAT, seg=5, tint=black)
            for z0, z1 in ((0.034, 0.052), (0.004, 0.004), (-0.026, -0.044)):
                M.tube([(q * 0.032, 0.014, z0), (q * 0.058, 0.016, (z0 + z1) / 2), (q * 0.068, 0.005, (z0 + 3 * z1) / 4), (q * 0.074, 0.001, z1)], [0.0045, 0.0042, 0.0032, 0.0018], COAT, seg=5, tint=black, caps=False)
    for side, tag in ((-1, "l"), (1, "r")):
        h = (side * 0.006, 0.058, 0.044)
        with M.part(f"ladybird_case_{tag}", origin=h, baked=False):
            v, f, t = [], [], []
            nu, nv = 14, 12
            for i in range(nu + 1):                 # from behind to the front
                p = math.pi * (0.04 + 0.86 * i / nu)
                for j in range(nv + 1):             # from the seam down the side
                    q = math.pi / 2 * (1.06 * j / nv)
                    x, y, z = a * math.sin(p) * math.sin(q), 0.008 + b * math.sin(p) ** 0.8 * math.cos(q), -c * math.cos(p) - 0.004
                    v.append((side * (x + 0.0008), y, z))
                    k = colour(red) * (0.9 if j == 0 else 1.0)
                    if i == nu and j < 3:
                        k = mixed(k, white, 0.5)
                    t.append(tuple(k))
            w = nv + 1
            for i in range(nu):
                for j in range(nv):
                    q = (i * w + j, (i + 1) * w + j, (i + 1) * w + j + 1, i * w + j + 1)
                    f.append(q if side > 0 else q[::-1])
            M.mesh(v, f, SHINE, tint=t, smooth=True, jitter=False)
            # its spots: round pieces of skin of their own, a hair outside the red
            for mx, mz, mr in marks:
                ring = [(mx, mz)] + [(max(0.0, mx + mr * math.cos(n * math.pi / 8)), mz + mr * math.sin(n * math.pi / 8)) for n in range(16)]
                spot = []
                for x, z in ring:
                    p = math.acos(-(z + 0.004) / c)
                    spot.append((side * (x * 1.03 + 0.0008), 0.008 + b * 1.03 * math.sin(p) ** 0.8 * math.sqrt(1 - (x / a / math.sin(p)) ** 2), z))
                M.mesh(spot, [(0, n, n % 16 + 1)[::-side] for n in range(1, 17)], SHINE, tint=black, smooth=True, jitter=False)
            # its inside, which one sees when it is open
            inner = [(i * w + j, i * w + j + 4, (i + 3) * w + j + 4, (i + 3) * w + j) for i in range(0, nu - 2, 3) for j in range(0, nv, 4)]
            M.mesh([(x * 0.95, y - 0.003, z * 0.98) for x, y, z in v], [q if side > 0 else q[::-1] for q in inner], SHINE, tint="#3a1410", smooth=True, jitter=False)
    M.anchor("ladybird", (0, 0, 0), stand=0.0, span=0.14)


# ---------------------------------------------------------------- the snail


def snail():
    skin = lambda p: mixed("#6f604c", "#b09c7c", 0.35 + p[1] * 3.2 + 0.22 * math.sin(p[2] * 95) * math.sin(p[0] * 110 + p[1] * 70))
    with M.part("snail", origin=(0, 0, 0), baked=False):
        # the foot: flat below, with a frill along its edge, and a neck that looks where it goes
        rows = [(-0.50, 0.012, 0.010, 0), (-0.42, 0.045, 0.030, 0), (-0.28, 0.085, 0.055, 0), (-0.10, 0.105, 0.085, 0), (0.06, 0.105, 0.105, 0), (0.18, 0.092, 0.100, 0.015), (0.27, 0.075, 0.085, 0.050), (0.345, 0.062, 0.070, 0.085), (0.40, 0.046, 0.052, 0.105), (0.425, 0.018, 0.022, 0.112)]
        zs = [r[0] for r in rows]
        rows = [(z, *(through([(r[0], r[i]) for r in rows], z) for i in (1, 2, 3))) for z in np.linspace(zs[0], zs[-1], 26)]
        seg, v, f, t = 18, [], [], []
        for k, (z, w, h, lift) in enumerate(rows):
            for j in range(seg):
                a = 2 * math.pi * j / seg
                x, y = math.cos(a) * w, math.sin(a)
                flat = lift < 0.03
                y = lift + (max(y, 0) * h + (0.004 if flat else min(y, 0) * h * 0.7))
                if flat and abs(math.sin(a)) < 0.3:
                    x *= 1.13 + 0.05 * math.sin(k * 1.9 + j)
                v.append((x, y, z))
                t.append(tuple(skin((x, y, z))))
        for i in range(len(rows) - 1):
            for j in range(seg):
                q = (j + 1) % seg
                f.append((i * seg + j, i * seg + q, (i + 1) * seg + q, (i + 1) * seg + j))
        f += [tuple(range(seg - 1, -1, -1)), tuple((len(rows) - 1) * seg + j for j in range(seg))]
        M.mesh(v, f, SHINE, tint=t, smooth=True, jitter=False)
        # two short feelers, which smell where the strawberries are
        for q in (-1, 1):
            M.tube([(q * 0.022, 0.115, 0.415), (q * 0.030, 0.088, 0.465)], [0.011, 0.008], SHINE, seg=5, tint="#a08c6c")
        # its house: a tube that winds round and round and grows all the time
        turns, per, ring = 4.4, 17, 16
        n = int(turns * per)
        v, f, t = [], [], []
        for i in range(n + 1):
            k = i / n
            a = k * turns * 2 * math.pi + 1.25 * math.pi     # so that its door ends up at the neck
            g = math.exp(-(1 - k) * turns * 0.56)            # how large it is by now
            out, r = 0.150 * g, 0.118 * g + 0.002
            if i > n - 4:
                r *= 1 + 0.05 * (i - n + 4)                  # a lip at its door
            c = (math.cos(a) * out, -0.135 * g + 0.10, math.sin(a) * out)
            for j in range(ring):
                q = 2 * math.pi * j / ring
                e = math.cos(q) * r
                p = (c[0] + math.cos(a) * e, c[1] + math.sin(q) * r * 1.06, c[2] + math.sin(a) * e)
                v.append(p)
                belt = math.sin(q)
                tone = mixed("#e9c65c", "#d79f3e", 0.5 + 0.5 * math.sin(i * 1.9))
                for at_, wide in ((0.05, 0.16), (0.52, 0.12), (-0.48, 0.15)):
                    if math.cos(q) > -0.35:
                        tone = mixed(tone, "#53291a", (wide * 0.8 - abs(belt - at_)) * 22 + 0.5)
                if i > n - 3:
                    tone = mixed(tone, "#3a1c14", 0.8)
                t.append(tuple(tone * (0.72 + 0.28 * min(1, g * 1.6))))
        for i in range(n):
            for j in range(ring):
                q = (j + 1) % ring
                f.append((i * ring + j, (i + 1) * ring + j, (i + 1) * ring + q, i * ring + q))
        f.append(tuple(range(ring)))
        f.append(tuple(n * ring + j for j in range(ring - 1, -1, -1)))
        with M.at((0.005, 0.27, -0.045), (0, -25, -78)):
            M.mesh(v, f, SHINE, tint=t, smooth=True, jitter=False)
    # the two it looks with. They go in when one comes too near
    with M.part("snail_horns", origin=(0, 0.155, 0.385), baked=False):
        for q in (-1, 1):
            M.tube([(q * 0.020, 0.145, 0.380), (q * 0.040, 0.225, 0.425), (q * 0.062, 0.300, 0.470)], [0.013, 0.009, 0.008], SHINE, seg=6, tint="#a08c6c", smooth_path=2)
            M.ball(0.013, (q * 0.063, 0.306, 0.474), SHINE, seg=7, rings=5, tint="#2a211b")
    M.anchor("snail", (0, 0, 0), stand=0.0, span=0.9)


# ---------------------------------------------------------------- all of them

WHO = {
    "brimstone": lambda: butterfly("butterfly_a", 0.64, HOOKED, (lemon(True), lemon(False)), ("#b9b48a", "#d9d6b0"), "#e6e2c2", "#b4544a", ((24, 8), (22, 7))),
    "blue": lambda: butterfly("butterfly_b", 0.38, ROUND, (blue(True), blue(False)), ("#5b6484", "#8b97c2"), "#c5cdea", "#3d3a44", ((20, 8), (20, 8))),
    "peacock": lambda: butterfly("butterfly_c", 0.70, CUT, (peacock(True), peacock(False)), ("#33221c", "#5a3424"), "#8a4a2c", "#2c201c", ((33, 18), (27, 16)), under=bark),
    "bee": bee,
    "ladybird": ladybird,
    "snail": snail,
}
for who, make in WHO.items():
    if "--show" not in A or who in A[A.index("--show") + 1].split(","):
        make()

# ----------------------------------------------------------- where they go

# What people built and what grows on it, as far as one can sit on it: the place, which
# way is out into the open, and who is there when somebody comes. (The flowers of the
# meadow say themselves where they are. And nobody sits on the chimney or the ridge:
# a wide window ends there, and in a tall one the name hangs right above.)
PERCHES = {
    "eaves": ((-4.08, 8.86, 2.40), (-0.5, 0.25, 1.0), "butterfly_c"),   # a sweet pea that leans out
    "tent": ((7.156, 2.020, 0.492), (0.2, 0.5, 1.0), None),              # the end of a tent pole
    "apple": ((12.30, 9.61, 0.55), (0.0, 0.4, 1.0), None),
    "pole": ((-9.50, 4.38, 0.50), (0.0, 0.5, 1.0), None),
}
for name, (at, out, first) in PERCHES.items():
    M.anchor("perch:" + name, at, out=list(out), **(dict(first=first) if first else {}))

# The ladybird has the corner of the sitting room to climb, which is white and goes
# straight up. The snail has the edge of the children's way.
CLIMB = [(4.02, 2.90, 2.25), (4.03, 4.40, 2.25), (4.01, 6.45, 2.25)]
WALK = [(x, float(garden.height(x, z)), z) for x, z in garden.SNAIL]
for anchor, path in (("ladybird", CLIMB), ("snail", WALK)):
    if anchor in M.anchors:
        M.anchors[anchor]["path"] = [[round(v, 3) for v in p] for p in path]
if "ladybird" in M.anchors:
    M.anchors["ladybird"]["up"] = [0, 0, 1]

M.finish()
