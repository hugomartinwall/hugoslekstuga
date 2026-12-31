"""
Dyning: the island and the sea floor, authored as one height map.

Everything else reads this: the swell solver (scripts/dyning/swell.py)
bends and breaks the waves over it, the game draws it, and the Blender
scripts plant on it. Metres; x east, z south, y up; sea level is 0.

    python scripts/dyning/terrain.py OUT_DIR

writes OUT_DIR/height.f32 (N*N float32, row = z, column = x) and a
picture of it. The swell comes from the south (+z) and runs north.
"""
import sys, os
import numpy as np
from scipy import ndimage as ndi
from scipy.interpolate import splprep, splev
from numba import njit

N = 1024
SIZE = 3072.0
DX = SIZE / N
OUT = sys.argv[1] if len(sys.argv) > 1 else "."
rng = np.random.default_rng(20261)

ax = (np.arange(N) + 0.5) * DX - SIZE / 2
X, Z = np.meshgrid(ax, ax)


# ---------- helpers ----------
def smooth(a, b, t):
    t = np.clip((t - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def fbm(scale, octaves=5, gain=0.5, seed=0, ridged=False):
    """Value-gradient noise by filtered white noise per octave: smooth, tile-free."""
    r = np.random.default_rng(seed)
    out = np.zeros((N, N)); amp = 1.0; tot = 0.0
    for o in range(octaves):
        cell = scale / (2 ** o)
        n = max(4, int(np.ceil(SIZE / cell)) + 4)
        g = r.standard_normal((n, n))
        u = (X + SIZE / 2) / cell + 1.3; v = (Z + SIZE / 2) / cell + 1.3
        s = ndi.map_coordinates(g, [v, u], order=3, mode="reflect")
        if ridged:
            s = 1.0 - np.abs(s) * 1.25
            s = np.clip(s, -1, 1)
            s = s * np.abs(s)
        out += amp * s; tot += amp; amp *= gain
    return out / tot


def outline(points, n=600):
    p = np.array(points, float)
    p = np.vstack([p, p[0]])
    tck, _ = splprep([p[:, 0], p[:, 1]], s=0, per=True)
    u = np.linspace(0, 1, n)
    x, z = splev(u, tck)
    return np.stack([x, z], 1)


def sdf(points, warp=0.0, seed=3, wscale=90):
    """Signed distance to a closed outline, metres, positive inside."""
    from matplotlib.path import Path
    poly = outline(points)
    px, pz = X, Z
    if warp:
        px = X + warp * fbm(wscale, 4, seed=seed); pz = Z + warp * fbm(wscale, 4, seed=seed + 1)
    inside = Path(poly).contains_points(np.stack([px.ravel(), pz.ravel()], 1)).reshape(N, N)
    d = (ndi.distance_transform_edt(inside) - ndi.distance_transform_edt(~inside)) * DX
    return ndi.gaussian_filter(d, 1.2)


def curve(d, pts):
    """Piecewise-linear height by distance, then used through a small blur."""
    xs, ys = zip(*pts)
    return np.interp(d, xs, ys)


def smax(a, b, k):
    h = np.clip(0.5 + 0.5 * (a - b) / k, 0, 1)
    return b + (a - b) * h + k * h * (1 - h)


# ---------- the island ----------
ISLAND = [(-560, -40), (-640, -180), (-600, -360), (-500, -560), (-470, -760), (-340, -930), (-120, -1010),
          (110, -985), (240, -900), (260, -800), (330, -770), (400, -850), (540, -860), (660, -720), (690, -520),
          (650, -330), (560, -190), (420, -110), (250, -60), (60, -30), (-120, -20), (-260, -40), (-380, 10), (-480, 30)]
di = sdf(ISLAND, warp=16, seed=11)

# The sea floor round it: a fringing shelf that falls to the deep.
deep = -62 + 6 * fbm(700, 3, seed=21)
shelf = curve(-di, [(-1e4, 0), (0, 0), (25, -1.2), (70, -3.4), (130, -7.0), (220, -15), (340, -30), (520, -50), (760, -62), (1e4, -62)])
floor = np.where(di < 0, np.maximum(shelf, deep), 0)

# Land: beach, coastal flat, then mountain.
ridge = fbm(620, 6, 0.52, seed=31, ridged=True)
hills = fbm(260, 5, 0.5, seed=41)
peakx, peakz = 70, -520
rp = np.hypot((X - peakx) / 1.0, (Z - peakz) / 0.9)
spire = 330 * np.exp(-(rp / 250) ** 1.35)
spire2 = 190 * np.exp(-(np.hypot(X + 230, Z + 640) / 150) ** 1.5)
spire3 = 170 * np.exp(-(np.hypot(X - 420, Z + 560) / 130) ** 1.5)
inl = smooth(40, 260, di)
land = curve(di, [(0, 0), (14, 0.9), (34, 2.2), (60, 3.4), (110, 6.5), (200, 16), (320, 34), (900, 70)])
mount = (spire + spire2 + spire3) * (0.72 + 0.42 * ridge) + 46 * np.clip(ridge + 0.25, 0, None) + 12 * hills
land = land + inl * np.clip(mount, 0, None)
# North and north-east: the land ends in cliffs, not in sand.
cliff = smooth(-640, -800, Z) * smooth(0, 1, 1) + smooth(520, 640, X) * smooth(-300, -430, Z)
cliff = np.clip(cliff, 0, 1)
land += cliff * smooth(4, 30, di) * (24 + 20 * hills)

h = np.where(di > 0, land, floor)

# The headland that Långdans wraps round: a low rocky point.
POINT = [(-470, 90), (-560, 40), (-600, -60), (-540, -120), (-440, -80), (-400, 20)]
dp = sdf(POINT, warp=10, seed=61)
h = np.maximum(h, np.where(dp > 0, curve(dp, [(0, 0), (12, 3), (40, 13), (90, 22)]) * (0.85 + 0.3 * hills), -1e3))


# ---------- the reefs ----------
def reef(points, prof, warp=6, seed=70, k=1.5, rough=0.35):
    """A reef: depth by signed distance to its outline, unioned with the floor."""
    global h
    d = sdf(points, warp=warp, seed=seed, wscale=70)
    r = curve(d, prof) + rough * fbm(22, 4, seed=seed + 5) * smooth(-10, 10, d)
    h = np.where(h > 1.0, h, smax(h, r, k))
    return d


# The lagoon floor first: sand, 3 to 6 m, between the barrier and the beach.
LAGOON = [(-300, -10), (-330, 90), (-290, 190), (-60, 235), (200, 250), (420, 215), (560, 110), (600, -60), (480, -110), (250, -50), (0, -20), (-150, -10)]
dl = sdf(LAGOON, warp=8, seed=81)
lag = curve(dl, [(-140, -60), (-60, -20), (-10, -6.0), (20, -5.2), (60, -4.6), (110, -4.2)]) + 0.5 * fbm(120, 3, seed=83)
h = np.where(di < 0, smax(np.where(di < 0, h, -99), lag, 1.5), h)
# The beach on the lagoon side still runs down into it.
h = np.where((di < 0) & (di > -60), np.maximum(h, curve(-di, [(0, 0), (30, -1.5), (60, -3.0), (61, -99)])), h)

# Barrier reef: a flat just under the surface, steep on the sea side.
BARRIER = [(-150, 330), (-215, 285), (-205, 250), (-60, 262), (180, 285), (400, 255), (560, 150), (650, 0), (700, 20), (640, 190), (480, 330), (220, 385), (0, 375)]
db = reef(BARRIER, [(-400, -62), (-190, -40), (-95, -22), (-40, -11), (-14, -6.0), (4, -2.6), (18, -1.5), (60, -1.2)], seed=91)

# Strupen ("the throat"): the slab on the east lip of the pass.
STRUPEN = [(-222, 262), (-212, 320), (-188, 420), (-160, 520), (-130, 610), (-80, 640), (-30, 600), (-10, 500), (-15, 400), (-40, 320), (-100, 275), (-170, 250)]
ds = reef(STRUPEN, [(-300, -62), (-150, -34), (-70, -21), (-28, -14), (-8, -7.2), (6, -4.4), (30, -3.0), (70, -2.2)], seed=101, warp=4)

# Långdans: the shelf along the west shore, shallowing evenly for 800 m.
LONG = [(-600, 150), (-520, 170), (-430, 60), (-500, -100), (-560, -260), (-520, -460), (-440, -640), (-430, -800), (-520, -830), (-610, -660), (-690, -430), (-735, -210), (-700, 20)]
dg = reef(LONG, [(-320, -62), (-160, -30), (-80, -15), (-30, -8.6), (0, -6.4), (40, -4.4), (90, -2.8), (140, -1.6)], seed=111, warp=5)

# Mormor: the outer reef, a ridge that rises from the deep.
MORMOR = [(560, 1120), (610, 1140), (690, 1060), (790, 900), (880, 740), (950, 600), (985, 500), (940, 470), (850, 560), (740, 740), (640, 900), (560, 1030)]
dm = reef(MORMOR, [(-520, -62), (-280, -44), (-140, -31), (-60, -23), (0, -17.5), (50, -13), (120, -9.5)], seed=121, warp=5, rough=0.4, k=4)

# Plask: a sand bar in the lagoon, in front of the beach. Its edge lies half
# across the way the waves run, so they peel along it no faster than they go.
PLASK = [(374, 208), (318, 152), (258, 90), (196, 30), (142, -22), (200, -70), (330, -70), (430, -10), (452, 80), (430, 160)]
dk = reef(PLASK, [(-90, -99), (-62, -6.5), (-30, -4.4), (0, -3.15), (26, -2.55), (60, -2.1), (110, -1.7)], seed=131, warp=2, rough=0.06)

# Two motus on the barrier: sand, a few palms.
for (cx, cz, r, top) in [(470, 235, 62, 2.6), (610, 95, 46, 2.2), (150, 330, 34, 1.7)]:
    dd = r - np.hypot(X - cx, (Z - cz) * 1.35) + 7 * fbm(60, 3, seed=int(cx))
    h = np.maximum(h, curve(dd, [(-60, -99), (-40, -3.5), (0, 0), (14, 0.9), (40, top), (80, top + 0.4)]))

# The north-east cove: a drowned crater with a narrow door.
dc = 118 - np.hypot(X - 330, Z + 800)
cove = curve(dc, [(-30, 99), (0, 1.5), (18, -2.2), (60, -7.5), (118, -11)])
h = np.where(dc > -30, np.minimum(h, cove), h)
door = 22 - np.abs(X - 325 - 14 * np.sin(Z / 40)) + 0 * Z
dz = np.where((Z < -840) & (Z > -1100), door, -99)
h = np.where(dz > -20, np.minimum(h, curve(dz, [(-20, 99), (0, 1), (8, -4), (22, -9)])), h)

# Sea stacks off the north shore.
for (cx, cz, r, top) in [(-250, -1080, 24, 46), (-190, -1130, 15, 30), (560, -1010, 20, 40), (760, -620, 18, 34), (800, -560, 12, 22), (-720, -640, 14, 20)]:
    dd = r - np.hypot(X - cx, Z - cz) + 5 * fbm(30, 3, seed=int(abs(cx)))
    h = np.maximum(h, curve(dd, [(-40, -99), (-22, -14), (0, 0), (3, top * 0.55), (r * 0.6, top), (r, top * 1.06)]))


# ---------- weather it ----------
@njit(cache=True)
def erode(h, drops, seed):
    np.random.seed(seed)
    n = h.shape[0]
    for _ in range(drops):
        x = np.random.random() * (n - 4) + 2; y = np.random.random() * (n - 4) + 2
        if h[int(y), int(x)] < 4: continue
        dx = 0.0; dy = 0.0; speed = 1.0; water = 1.0; sed = 0.0
        for _s in range(64):
            ix = int(x); iy = int(y); fx = x - ix; fy = y - iy
            a = h[iy, ix]; b = h[iy, ix + 1]; c = h[iy + 1, ix]; d = h[iy + 1, ix + 1]
            gx = (b - a) * (1 - fy) + (d - c) * fy
            gy = (c - a) * (1 - fx) + (d - b) * fx
            hh = a * (1 - fx) * (1 - fy) + b * fx * (1 - fy) + c * (1 - fx) * fy + d * fx * fy
            if hh < 1.5: break
            dx = dx * 0.06 - gx * 0.94; dy = dy * 0.06 - gy * 0.94
            l = np.sqrt(dx * dx + dy * dy)
            if l < 1e-6: break
            dx /= l; dy /= l
            nx = x + dx; ny = y + dy
            if nx < 2 or ny < 2 or nx > n - 3 or ny > n - 3: break
            jx = int(nx); jy = int(ny); gx2 = nx - jx; gy2 = ny - jy
            h2 = h[jy, jx] * (1 - gx2) * (1 - gy2) + h[jy, jx + 1] * gx2 * (1 - gy2) + h[jy + 1, jx] * (1 - gx2) * gy2 + h[jy + 1, jx + 1] * gx2 * gy2
            dh = h2 - hh
            cap = max(-dh, 0.02) * speed * water * 5.0
            if sed > cap or dh > 0:
                dep = min(dh, sed) if dh > 0 else (sed - cap) * 0.25
                sed -= dep
                h[iy, ix] += dep * (1 - fx) * (1 - fy); h[iy, ix + 1] += dep * fx * (1 - fy)
                h[iy + 1, ix] += dep * (1 - fx) * fy; h[iy + 1, ix + 1] += dep * fx * fy
            else:
                er = min((cap - sed) * 0.28, -dh)
                sed += er
                for oy in range(-2, 3):
                    for ox in range(-2, 3):
                        w = max(0.0, 2.4 - np.sqrt(ox * ox + oy * oy)) / 26.5
                        h[iy + oy, ix + ox] -= er * w
            speed = np.sqrt(max(0.01, speed * speed - dh * 0.6)); speed = min(speed, 6.0)
            water *= 0.985
            x = nx; y = ny


land_before = h.copy()
hh = h.astype(np.float64).copy()
erode(hh, 420000, 5)
w = smooth(3, 14, land_before)
h = land_before * (1 - w) + hh * w

# Soften the water's floor so the waves over it stay clean; keep the land sharp.
soft = ndi.gaussian_filter(h, 2.2)
t = smooth(-1.0, 2.0, h)
h = soft * (1 - t) + h * t
h = np.clip(h, -64, 520)

h.astype(np.float32).tofile(os.path.join(OUT, "height.f32"))
print("height", h.min(), h.max(), "land %.1f%%" % (100 * (h > 0).mean()))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource
fig, a = plt.subplots(1, 2, figsize=(20, 10))
ls = LightSource(225, 40)
a[0].imshow(ls.shade(np.clip(h, -30, 400), plt.cm.gist_earth, vert_exag=1, dx=DX, dy=DX), extent=[-1536, 1536, 1536, -1536])
c = a[1].contourf(ax, ax, np.clip(-h, 0, 60), levels=[0, 1, 2, 3, 4, 5, 6, 8, 10, 13, 17, 22, 30, 40, 50, 60], cmap="viridis_r")
a[1].invert_yaxis(); a[1].set_aspect("equal"); plt.colorbar(c); a[1].grid(alpha=.3)
plt.tight_layout(); plt.savefig(os.path.join(OUT, "height.png"), dpi=60)
