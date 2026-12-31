"""The one who lives in the wave: a turned wooden peg on a painted board, in a
striped bathing suit and a winter hat. Not light-mapped, because the rider
moves: the shade is in the tint."""
import sys, os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from kit import *

M = Module("rider", res=256)
RED, CREAM, SKIN, INK = "#d23a22", "#fff1d6", "#ffd9b0", "#241a18"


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
            col = RED if band else CREAM
            if abs(x) < 0.013 and s > 0:
                col = "#9a5a2c"
            shade = 1.0 if s > -0.2 else 0.55
            ts.append(dark(col, shade))
    for i in range(n):
        for j in range(k):
            a, b = i * k + j, i * k + (j + 1) % k
            fs.append((a, a + k, b + k, b))
    M.mesh(vs, fs, "white_gloss", tint=ts, smooth=True)
    for end, face in ((0, tuple(range(k))), (n, tuple(range(k - 1, -1, -1)))):
        M.mesh([vs[end * k + j] for j in range(k)], [face], "white_gloss", tint=dark(CREAM, 0.8))
    # one small fin
    M.mesh([(0.006, 0.0, -0.66), (0.006, 0.0, -0.50), (0.006, -0.17, -0.70), (-0.006, 0.0, -0.66), (-0.006, 0.0, -0.50), (-0.006, -0.17, -0.70)],
           [(0, 1, 2), (5, 4, 3), (0, 2, 5, 3), (1, 4, 5, 2), (0, 3, 4, 1)], "black_gloss")


with M.part("rider", origin=(0, 0, 0), baked=False):
    board()
    # the body: one turned profile, standing in the board like a peg
    prof = [(0.0, 0.0), (0.150, 0.0), (0.168, 0.02), (0.172, 0.10), (0.166, 0.22), (0.150, 0.36), (0.128, 0.48), (0.105, 0.57), (0.074, 0.625), (0.058, 0.645), (0.0, 0.65)]
    M.lathe(prof, (0, 0.035, 0.02), "white_gloss", seg=32, tint=CREAM)
    for i in range(6):
        y0 = 0.10 + i * 0.082
        def rad(y):
            for (r0, a), (r1, b) in zip(prof[1:], prof[2:]):
                if a <= y <= b and b > a:
                    return r0 + (r1 - r0) * (y - a) / (b - a)
            return 0.1
        ring = [(rad(y0) + 0.0035, y0), (rad(y0 + 0.02) + 0.0045, y0 + 0.02), (rad(y0 + 0.041) + 0.0035, y0 + 0.041)]
        M.lathe(ring, (0, 0.035, 0.02), "red_gloss", seg=32)
    M.lathe([(0.1525, 0.0), (0.1705, 0.02), (0.175, 0.075), (0.175, 0.088)], (0, 0.036, 0.02), "white_gloss", seg=32, tint=SKIN)

with M.part("rider_head", origin=(0, 0.70, 0.02), baked=False):
    M.ball(0.150, (0, 0.80, 0.02), "white_gloss", seg=36, rings=22, tint=SKIN)
    for s in (-1, 1):
        M.ball(0.0165, (s * 0.052, 0.822, 0.160), "black_gloss", seg=12, rings=8)
        M.ball(0.027, (s * 0.088, 0.777, 0.120), "white_gloss", seg=16, rings=10, tint="#f29a7c")
    M.ball(0.018, (0, 0.795, 0.170), "white_gloss", seg=14, rings=10, tint="#f7bd8d")
    # the hat, knitted, with a turned-up edge and a bobble
    M.lathe([(0.153, 0.845), (0.166, 0.850), (0.169, 0.878), (0.163, 0.900), (0.156, 0.902)], (0, 0, 0.02), "cloth", seg=36, tint=dark(RED, 1.15))
    M.lathe([(0.157, 0.895), (0.150, 0.935), (0.122, 0.980), (0.075, 1.012), (0.022, 1.026), (0.0, 1.027)], (0, 0, 0.02), "cloth", seg=36, tint=dark(RED, 0.92))
    for i in range(70):
        a, b = M.rng.random() * math.tau, math.acos(1 - 2 * M.rng.random())
        d = Vector((math.sin(b) * math.cos(a), math.cos(b), math.sin(b) * math.sin(a)))
        M.ball(0.017, Vector((0, 1.062, 0.02)) + d * 0.036, "cloth", seg=6, rings=5, tint=CREAM)

for side, x in (("l", -1), ("r", 1)):
    with M.part("rider_arm_" + side, origin=(x * 0.115, 0.555, 0.02), baked=False):
        a = Vector((x * 0.10, 0.555, 0.02))
        b = a + Vector((x * 0.30, 0.02, 0.0))
        M.tube([a, a.lerp(b, 0.5), b], 0.026, "red_gloss", seg=12, tint=1.0)
        M.tube([a.lerp(b, 0.62), b], 0.0285, "white_gloss", seg=12, tint=CREAM)
        M.ball(0.043, b + Vector((x * 0.02, 0, 0)), "white_gloss", seg=16, rings=10, tint=SKIN)

M.light("lamp", (2.0, 2.4, -1.5), watts=60, color="#ffc690", radius=0.3)
M.light("lamp", (-1.0, 1.6, 2.5), watts=16, color="#bfefff", radius=0.3)
M.finish()
