"""The one who lives in the wave: a turned wooden peg on a painted board, wet
through, in yellow shorts with flowers on and a band round his hair. He has
zinc on his nose, for it is bright in there. Not light-mapped, because the rider
moves: the shade is in the tint."""
import sys, os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from kit import *

M = Module("rider", res=256)
SUN_, CREAM, NAVY, SKIN, SHADE, HAIR = "#ffbe1e", "#fff4de", "#1f4f86", "#ffd3a4", "#d99b68", "#4a2a17"


def dark(hexstr, k):
    return tuple(c * k for c in srgb(hexstr))


# ------------------------------------------------------------------ the board
# nose toward the viewer (+z), a little rocker, rounded rails, a stringer
def board():
    L, W, T, n, k = 1.55, 0.42, 0.062, 44, 18
    vs, fs, ts = [], [], []
    for i in range(n + 1):
        t = i / n
        z = (t - 0.5) * L
        # a longboard: a round nose, a squarer tail
        w = W / 2 * max(0.02, 1 - abs((t - 0.5) * 2) ** (4.2 if t > 0.5 else 5.5)) ** 0.5
        lift = 0.10 * max(0.0, (t - 0.5) / 0.5) ** 2.4 + 0.035 * max(0.0, (0.3 - t) / 0.3) ** 2
        th = T * max(0.12, 1 - abs((t - 0.5) * 2) ** 5) ** 0.6
        for j in range(k):
            a = 2 * math.pi * j / k
            c, s = math.cos(a), math.sin(a)
            x = w * math.copysign(abs(c) ** 0.72, c)
            y = th / 2 * math.copysign(abs(s) ** 0.8, s)
            vs.append((x, lift + y, z))
            # painted bands across the nose, a stringer down the middle
            band = 0.78 < t < 0.84 or 0.865 < t < 0.89
            col = NAVY if band else SUN_ if t >= 0.89 else CREAM
            if abs(x) < 0.013 and s > 0 and t < 0.78:
                col = "#9a5a2c"
            shade = 1.0 if s > -0.2 else 0.55
            ts.append(dark(col, shade))
    for i in range(n):
        for j in range(k):
            a, b = i * k + j, i * k + (j + 1) % k
            fs.append((a, a + k, b + k, b))
    M.mesh(vs, fs, "white_gloss", tint=ts, smooth=True)
    for end, face in ((0, tuple(range(k))), (n, tuple(range(k - 1, -1, -1)))):
        M.mesh([vs[end * k + j] for j in range(k)], [face], "white_gloss", tint=dark(SUN_ if end else CREAM, 0.8))
    # one small fin
    M.mesh([(0.006, 0.0, -0.66), (0.006, 0.0, -0.50), (0.006, -0.17, -0.70), (-0.006, 0.0, -0.66), (-0.006, 0.0, -0.50), (-0.006, -0.17, -0.70)],
           [(0, 1, 2), (5, 4, 3), (0, 2, 5, 3), (1, 4, 5, 2), (0, 3, 4, 1)], "black_gloss")


# ------------------------------------------------------------------ he himself
# one turned profile, standing on the board like a peg: (radius, height), feet,
# shorts with a hem and a waistband that stand out a little, and the rest of him
FEET = [(0.0, 0.0), (0.150, 0.0), (0.162, 0.018), (0.166, 0.060), (0.166, 0.112)]
SHORTS = [(0.166, 0.100), (0.181, 0.102), (0.183, 0.116), (0.1815, 0.1300), (0.1813, 0.1305), (0.174, 0.240), (0.165, 0.300), (0.160, 0.3250), (0.163, 0.3255), (0.161, 0.352), (0.152, 0.356)]
TRUNK = [(0.150, 0.345), (0.143, 0.400), (0.133, 0.460), (0.120, 0.520), (0.104, 0.570), (0.076, 0.622), (0.058, 0.645), (0.0, 0.65)]
FOOT = Vector((0, 0.035, 0.02))


def on(profile, a, y, out=0.0):
    """A place on him: a degrees round from the front, y up, `out` off the wood."""
    for (r0, y0), (r1, y1) in zip(profile, profile[1:]):
        if y0 <= y <= y1 and y1 > y0:
            r = r0 + (r1 - r0) * (y - y0) / (y1 - y0) + out
            return FOOT + Vector((math.sin(math.radians(a)) * r, y, math.cos(math.radians(a)) * r))
    raise ValueError(y)


def flower(a, y, r, turn):
    """One of those on his shorts: five petals of paint and a dot."""
    at = lambda q, d: on(SHORTS, a + math.degrees(math.sin(q) * d / 0.175), y + math.cos(q) * d, 0.0016)
    for i in range(5):
        q = math.radians(turn + i * 72)
        M.mesh([at(q, r * 0.12), at(q + 0.52, r * 0.62), at(q + 0.36, r * 0.98), at(q, r * 1.06), at(q - 0.36, r * 0.98), at(q - 0.52, r * 0.62)], [(0, 1, 2, 3, 4, 5)], "white_gloss", tint="#fffaf0", smooth=True)
    M.mesh([on(SHORTS, a + math.degrees(math.sin(q) * r * 0.27 / 0.175), y + math.cos(q) * r * 0.27, 0.0030) for q in np.linspace(0, math.tau, 8)[:-1]], [tuple(range(7))[::-1]], "white_gloss", tint="#f0702a", smooth=True)


with M.part("rider", origin=(0, 0, 0), baked=False):
    board()
    M.lathe(FEET, FOOT, "white_gloss", seg=32, tint=[SHADE, SHADE] + [SKIN] * 2 + [SHADE])
    for s in (-1, 1):
        M.ball(0.052, FOOT + Vector((s * 0.074, 0.016, 0.142)), "white_gloss", seg=12, rings=7, squash=0.62, tint=SKIN)
    M.tube([on(FEET, 0, 0.030, 0.0), on(FEET, 0, 0.110, 0.0)], 0.0042, "white_gloss", seg=5, tint=dark(SHADE, 0.7))
    M.lathe(SHORTS, FOOT, "white_gloss", seg=34, tint=[dark(SUN_, 0.5)] + [CREAM] * 3 + [SUN_] * 4 + [CREAM] * 2 + [dark(CREAM, 0.7)])
    M.lathe(TRUNK, FOOT, "white_gloss", seg=30, tint=[dark(SKIN, 0.62)] + [SKIN] * 5 + [dark(SKIN, 0.8)] * 2)
    for a, y, r, turn in ((-34, 0.215, 0.040, 10), (24, 0.190, 0.034, 40), (8, 0.275, 0.026, 0), (66, 0.255, 0.037, 20), (-78, 0.170, 0.030, 50), (-70, 0.285, 0.026, 5), (-8, 0.160, 0.021, 30), (104, 0.180, 0.034, 0),
            (48, 0.158, 0.018, 12), (-116, 0.240, 0.037, 33), (146, 0.250, 0.035, 8), (-156, 0.185, 0.034, 61), (180, 0.290, 0.024, 20)):
        flower(a, y, r, turn)
    # a cord with a bow on it, or they would stay behind in the wave
    knot = on(SHORTS, 0, 0.339, 0.006)
    for s in (-1, 1):
        M.tube([knot, knot + Vector((s * 0.020, 0.010, 0.006)), knot + Vector((s * 0.032, -0.002, 0.002)), knot + Vector((s * 0.018, -0.010, 0.006)), knot], 0.0032, "white_gloss", seg=5, smooth_path=2, tint=NAVY, caps=False)
        M.tube([knot, knot + Vector((s * 0.010, -0.022, 0.006)), knot + Vector((s * 0.016, -0.048, 0.008))], 0.0032, "white_gloss", seg=5, tint=NAVY)
    M.ball(0.0062, on(TRUNK, 0, 0.405, 0.0), "white_gloss", seg=8, rings=5, tint=SHADE)
    # a shark's tooth on a string. He found it under the sofa
    M.tube([on(TRUNK, q, 0.606 - 0.034 * math.cos(math.radians(q)), 0.0018) for q in range(0, 361, 20)], 0.0036, "black_gloss", seg=5, caps=False)
    a, b = on(TRUNK, -8, 0.569, 0.003), on(TRUNK, 8, 0.569, 0.003)
    M.mesh([a, b, on(TRUNK, 1, 0.530, 0.004), on(TRUNK, 0, 0.562, 0.011)], [(0, 2, 3), (3, 2, 1), (0, 3, 1)], "white_gloss", tint="#ffffff")
    # the leash: whoever falls off keeps his board
    M.lathe([(0.168, 0.040), (0.173, 0.043), (0.173, 0.062), (0.168, 0.065)], FOOT, "white_gloss", seg=28, tint=NAVY)
    M.tube([on(FEET, -152, 0.055, 0.004), (-0.170, 0.075, -0.25), (-0.205, 0.062, -0.37), (-0.135, 0.056, -0.50), (-0.030, 0.052, -0.60), (0.0, 0.040, -0.665)], 0.0062, "white_gloss", seg=6, smooth_path=3, tint=NAVY)

HEAD = Vector((0, 0.80, 0.02))


def skull(az, el, r):
    """A place round his head: az degrees from the front, el up."""
    a, e = math.radians(az), math.radians(el)
    return HEAD + Vector((math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e))) * r


with M.part("rider_head", origin=(0, 0.70, 0.02), baked=False):
    M.ball(0.150, HEAD, "white_gloss", seg=32, rings=19, tint=SKIN)
    for s in (-1, 1):
        M.ball(0.0170, (s * 0.052, 0.822, 0.160), "black_gloss", seg=12, rings=8)
        M.ball(0.0050, (s * 0.052 - 0.005, 0.829, 0.1755), "white_gloss", seg=7, rings=5, tint="#ffffff")
        M.ball(0.025, (s * 0.090, 0.768, 0.119), "white_gloss", seg=16, rings=10, tint="#f4936f")
        M.ball(0.026, skull(s * 92, -4, 0.150), "white_gloss", seg=10, rings=6, tint=SKIN)
    # zinc, from cheek to cheek across the nose, put on with one finger
    swipe = lambda s, t: -7.6 + 0.9 * math.sin(s * 9) + (t - 0.5) * (10.5 + 0.9 * math.sin(s * 23)) * (1 - 0.97 * abs(2 * s - 1) ** 5) ** 0.5
    M.sheet(lambda s, t: skull((s - 0.5) * 70, swipe(s, t), 0.1518), 18, 2, "white_gloss", tint="#ffffff")
    M.ball(0.0195, (0, 0.786, 0.168), "white_gloss", seg=14, rings=10, tint="#ffffff")
    grin = [skull(a, -25 - 7 * math.cos(math.radians(a * 4.4)), 0.1500) for a in range(-18, 19, 6)]
    M.tube(grin, 0.0042, "white_gloss", seg=5, smooth_path=2, tint="#8a3a24")

    # his hair: wet, and combed by the wave
    def edge(az):
        """How far down it reaches: high on the forehead, low in the neck."""
        k = (1 - math.cos(math.radians(az))) / 2
        return 46 - 92 * k ** 0.8

    def wet(s, t):
        az = s * 360
        el = edge(az) + (90 - edge(az)) * t
        rough = 0.0045 * math.sin(math.radians(az * 13 + 110 * t)) + 0.0025 * math.sin(math.radians(az * 29 - 60 * t))
        return skull(az + 22 * t, el, 0.1490 + 0.0125 * min(1, t * 5) + rough * math.sqrt(max(0, math.cos(math.radians(el)))) * min(1, t * 4))

    M.sheet(wet, 44, 7, "white_gloss", tint=lambda s, t: dark(HAIR, 0.75 + 0.5 * (0.5 + 0.5 * math.sin(math.radians(s * 360 * 13 + 110 * t))) + 0.25 * t))
    # locks that got away: over the forehead, and out behind in the draught
    for az, az1, el, el1, out, r in ((-17, -33, 48, 13, 0.020, 0.0135), (1, -13, 50, 5, 0.023, 0.0145), (17, 5, 48, 14, 0.019, 0.0130), (36, 30, 42, 17, 0.016, 0.0110)):
        M.tube([skull(az, el, 0.153), skull(az + (az1 - az) * 0.3, el - 11, 0.160 + out * 0.7), skull(az + (az1 - az) * 0.7, el1 + (el - el1) * 0.35, 0.152 + out), skull(az1, el1, 0.157)], [r, r * 0.95, r * 0.70, r * 0.14], "white_gloss",
            seg=5, smooth_path=2, tint=dark(HAIR, 1.15))
    for az, el, out, side, up, r in ((-128, 4, 0.050, -0.074, -0.020, 0.0150), (-150, -8, 0.044, -0.082, -0.038, 0.0140), (-106, 26, 0.046, -0.060, 0.012, 0.0120), (122, -2, 0.040, 0.016, -0.046, 0.0130)):
        p, q = skull(az, el, 0.148), skull(az, el, 1.0) - HEAD
        M.tube([p, p + q * out * 0.6 + Vector((side * 0.3, up * 0.1, 0)), p + q * out * 0.8 + Vector((side * 0.7, up * 0.5, 0)), p + q * out * 0.7 + Vector((side, up, 0))], [r, r * 0.95, r * 0.62, r * 0.12], "white_gloss",
            seg=5, smooth_path=2, tint=dark(HAIR, 1.15))
    # and a band round it, tied at the side, with two ends that fly
    with M.at(HEAD + Vector((0, 0.046, -0.002)), (-13, 0, 4)):
        M.lathe([(0.1480, -0.017), (0.1560, -0.014), (0.1590, 0.000), (0.1560, 0.014), (0.1470, 0.017)], (0, 0, 0), "cloth", seg=32, tint=[dark(SUN_, 0.8), SUN_, SUN_, SUN_, dark(SUN_, 0.8)])
        for g in range(-154, 155, 28):     # white dots on it
            M.ball(0.0058, (math.sin(math.radians(g)) * 0.1578, 0.0, math.cos(math.radians(g)) * 0.1578), "white_gloss", seg=6, rings=3, tint="#fffaf0")
        k = Vector((-0.151, 0.0, -0.058))
        M.ball(0.021, k, "cloth", seg=12, rings=8, squash=0.9, tint=SUN_)
        for turn, long, fall in ((-12, 0.205, -0.030), (16, 0.170, -0.085)):
            M.sheet(lambda s, t: k + Vector((-t * long, t * fall + 0.020 * math.sin(t * 5.2 + turn) * t + 0.024 * (s - 0.5) * (0.5 + 1.1 * t), 0.030 * math.sin(t * 4.0 + turn * 0.3) * t - 0.02 * t)), 2, 9, "cloth", tint=lambda s, t: dark(SUN_, 1.0 - 0.18 * math.sin(t * 9 + turn) ** 2), two_sided=True, thick=0.0035)

for side, x in (("l", -1), ("r", 1)):
    with M.part("rider_arm_" + side, origin=(x * 0.115, 0.555, 0.02), baked=False):
        a = Vector((x * 0.10, 0.555, 0.02))
        b = a + Vector((x * 0.30, 0.02, 0.0))
        M.ball(0.0330, a + Vector((x * 0.008, 0, 0)), "white_gloss", seg=12, rings=7, tint=SKIN)
        M.tube([a, a.lerp(b, 0.5) + Vector((0, -0.006, 0.004)), b], [0.0275, 0.0250, 0.0215], "white_gloss", seg=12, smooth_path=2, tint=SKIN)
        h = b + Vector((x * 0.02, 0, 0))
        M.ball(0.040, h, "white_gloss", seg=16, rings=10, tint=SKIN)
        if x > 0:                         # a thumb and a little finger say all is well
            M.tube([h, h + Vector((0.030, 0.046, 0.010)), h + Vector((0.034, 0.064, 0.012))], [0.0150, 0.0125, 0.0085], "white_gloss", seg=8, tint=SKIN)
            M.tube([h, h + Vector((0.050, -0.022, 0.010)), h + Vector((0.066, -0.026, 0.012))], [0.0135, 0.0110, 0.0075], "white_gloss", seg=8, tint=SKIN)
        else:
            M.tube([h, h + Vector((-0.022, 0.044, 0.018)), h + Vector((-0.020, 0.058, 0.022))], [0.0150, 0.0125, 0.0085], "white_gloss", seg=8, tint=SKIN)
            M.lathe([(0.0235, -0.007), (0.0265, -0.004), (0.0265, 0.004), (0.0235, 0.007)], a.lerp(b, 0.80), "cloth", seg=14, rot=(0, 0, 90), tint=SUN_)

M.light("lamp", (2.0, 2.4, -1.5), watts=60, color="#ffc690", radius=0.3)
M.light("lamp", (-1.0, 1.6, 2.5), watts=16, color="#bfefff", radius=0.3)
M.finish()
