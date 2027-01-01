"""
Surferdude: what the island's buildings are made of, close up.

    python scripts/dyning/blender/surfaces.py layers [NAME ...]    the 25 surfaces of kit.LAYERS
    python scripts/dyning/blender/cutouts.py                       the picture everything cut out comes from
    python scripts/dyning/blender/surfaces.py pack                 the game's files of both: public/dyning/surfaces-1024.v3.bin and -512, and cut-2048.v1.avif and -1024 (and .webp)

Each surface is a square that repeats without a seam: its colour as it is in
flat light (no sun and no shadow in it), and its relief (which way it leans,
how rough it is, how deep in it one is). About half of them begin as
photographs, all CC0 (Poly Haven and ambientCG: public/dyning/credits.txt has
their names); the others are built here, stone by stone and straw by straw,
as heights, and coloured by hand. All of them are brought to one light: a
wall in the shade next to a street in the sun is the renderer's business.

    $DYNING_LAYERS/NAME.jpg, NAME_n.png    colour and normals at 1024, for the pictures Blender makes (look.py)
    $DYNING_LAYERS/full/NAME_c.png, _r.png  what `pack` reads: colour; slope x, slope y, roughness, depth

In the pictures v grows upwards and u to the right. Where a surface has a
grain it runs along v; on a roof v grows the way the water runs.
Everything here is worked out twice as fine as it is kept.

Needs numpy, scipy, numba and pillow; the photographs from $DYNING_PHOTOS.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
OUT = os.environ.get("DYNING_LAYERS") or os.path.join(REPO, "..", "dyning-layers")
PHOTOS = os.environ.get("DYNING_PHOTOS") or os.path.join(OUT, "photos")
os.environ.setdefault("NUMBA_CACHE_DIR", os.path.join(OUT, "numba"))

import numpy as np
from numba import njit
from PIL import Image
from scipy import fft as sfft
from scipy.ndimage import gaussian_filter, map_coordinates

F = np.float32
W = 2048
N = 1024
TAU = 2 * math.pi

# metres one repeat covers: the same list, in the same order, as LAYERS in kit.py
SIZE = dict(plaster=2.4, plaster_worn=3.0, stone_wall=2.0, cobble=2.0, flag=3.0, concrete=3.0, planks=2.0, painted=2.0, timber=1.5, thatch=2.0, rooftile=2.0, tin=2.0, metal=1.5, cloth=1.0, rope=0.5, rock=4.0,
            moss=3.0, sand=3.0, grass=3.0, forest=3.0, road=4.0, azulejo=1.2, bark=1.5, brick=2.0, floor=2.0)

yy, xx = np.mgrid[0:W, 0:W].astype(F)
U = (xx + 0.5) / W                 # to the right, 0..1
V = 1 - (yy + 0.5) / W             # upwards, 0..1


# ---------------------------------------------------------------------- tools

def lin(c):
    """'#c9a562' as linear light."""
    v = np.array([int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]); return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4).astype(F)


def srgb(a):
    a = np.clip(a, 0, 1); return np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(np.maximum(a, 1e-6), 1 / 2.4) - 0.055)


def unsrgb(v):
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4).astype(F)


def rng(seed):
    return np.random.default_rng(seed)


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def mix(a, b, t):
    return a + (b - a) * t


def blur(a, px):
    """px: at the working size. Goes round the edges."""
    if a.ndim == 3:
        return np.stack([blur(a[..., i], px) for i in range(a.shape[2])], -1)
    if px > 24:   # wide ones by the frequencies: quick, and just as round
        k2 = _K2; f = sfft.rfft2(a.astype(F), workers=3); return sfft.irfft2(f * np.exp(-2 * (math.pi * px / W) ** 2 * k2), s=a.shape, workers=3).astype(F)
    return gaussian_filter(a.astype(F), px, mode="wrap")


_kx = np.fft.rfftfreq(W, 1 / W)[None].astype(F)
_ky = np.fft.fftfreq(W, 1 / W)[:, None].astype(F)
_K2 = _kx * _kx + _ky * _ky


def field(seed, lo, hi, beta=1.0, stretch=(1, 1), turn=0.0):
    """Noise that repeats: from `lo` to `hi` waves across the tile, the finer the fainter by `beta`. Mean 0, spread 1. stretch: how long its spots are along u and v."""
    g = rng(seed).standard_normal((W, W), F); f = sfft.rfft2(g, workers=3); kx, ky = _kx, _ky
    if turn:
        c, s = math.cos(turn), math.sin(turn); kx, ky = c * _kx - s * _ky, s * _kx + c * _ky
    k = np.sqrt((kx * stretch[0]) ** 2 + (ky * stretch[1]) ** 2)
    a = np.where(k > 0, np.maximum(k, 1e-3) ** -beta, 0) * np.exp(-(k / hi) ** 4) * (1 - np.exp(-(k / lo) ** 4)); a[0, 0] = 0
    r = sfft.irfft2(f * a, s=(W, W), workers=3); return ((r - r.mean()) / max(r.std(), 1e-9)).astype(F)


def bumps(h, metres, k=1.0):
    """From heights in metres, how far it leans to the right and upwards."""
    d = metres / W
    return -(np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * d) * k, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * d) * k


def deep(h, metres, wide=(0.006, 0.03), k=(260.0, 60.0)):
    """0..1: how far out of a hollow each point stands. 0.5 is flat ground."""
    out = np.full(h.shape, 0.5, F)
    for w, q in zip(wide, k):
        out += np.clip((h - blur(h, w / metres * W)) * q, -0.5, 0.35)
    return np.clip(out, 0, 1)


@njit(cache=True, fastmath=True)
def _cells(w, gx, gy, px, py, sx, sy, square, wx, wy, soft):
    f1 = np.empty((w, w), np.float32); f2 = np.empty((w, w), np.float32); who = np.empty((w, w), np.int32); dx = np.empty((w, w), np.float32); dy = np.empty((w, w), np.float32); edge = np.empty((w, w), np.float32)
    for y in range(w):
        for x in range(w):
            u = (x + 0.5) / w + wx[y, x]; v = 1.0 - (y + 0.5) / w + wy[y, x]
            cu = int(np.floor(u * gx)); cv = int(np.floor(v * gy)); a = 1e9; b = 1e9; k = 0; ax = 0.0; ay = 0.0
            for j in range(-2, 3):
                for i in range(-2, 3):
                    q = ((cv + j) % gy) * gx + (cu + i) % gx
                    ex = ((cu + i + px[q]) / gx - u) * sx; ey = ((cv + j + py[q]) / gy - v) * sy
                    d = np.sqrt(np.sqrt(ex ** 4 + ey ** 4)) if square else np.sqrt(ex * ex + ey * ey)
                    if d < a:
                        b = a; a = d; k = q; ax = ex; ay = ey
                    elif d < b:
                        b = d
            e = 1e9; near = 0.0; asp = sx / sy
            if not square:   # the true way to the border; soft: how round a corner is, for there two borders count together
                for j in range(-2, 3):
                    for i in range(-2, 3):
                        q = ((cv + j) % gy) * gx + (cu + i) % gx
                        if q == k:
                            continue
                        ex = ((cu + i + px[q]) / gx - u) * sx; ey = ((cv + j + py[q]) / gy - v) * sy
                        lx = ex - ax; ly = ey - ay; l = np.sqrt(lx * lx + ly * ly)
                        if l > 1e-9:
                            q1 = ((ax + ex) * 0.5 * lx + (ay + ey) * 0.5 * ly) / np.sqrt((lx * asp) ** 2 + ly * ly)
                            e = min(e, q1)
                            if soft > 0.0:
                                near += np.exp(-min(q1 / soft, 60.0))
                if soft > 0.0:
                    e = -soft * np.log(near)
            else:
                e = (b - a) * 0.5
            f1[y, x] = a; f2[y, x] = b; who[y, x] = k; dx[y, x] = -ax; dy[y, x] = -ay; edge[y, x] = e
    return f1, f2, who, dx, dy, edge


def cells(seed, gx, gy, metres, jitter=0.8, aspect=1.0, square=False, warp=0.0, brick=0.0, warp_at=(3, 24), soft=0.0):
    """
    Stones: gx by gy of them. Gives (which, x, y from its middle in m, metres to its edge). brick: how far every other row is shifted.
    aspect: over 1, a stone is that much wider than high. soft: how round its corners are, m.
    """
    r = rng(seed); n = gx * gy; px = 0.5 + (r.random(n) - 0.5) * jitter; py = 0.5 + (r.random(n) - 0.5) * jitter
    px = px + brick * (np.arange(n) // gx % 2)
    z = np.zeros((W, W), F)
    wx, wy = (field(seed + 1, *warp_at, 1.4) * warp / metres, field(seed + 2, *warp_at, 1.4) * warp / metres) if warp else (z, z)
    f1, f2, who, dx, dy, e = _cells(W, gx, gy, px, py, metres / aspect, metres, square, wx, wy, float(soft))
    return who, dx, dy, e * 1.0


@njit(cache=True, fastmath=True)
def _strokes(w, x, y, ang, long, wide, z0, z1, bend, shape, crown):
    """Straws, blades and leaves, laid one on the other. x, y from the lower left, all in tile widths but z (m)."""
    H = np.full((w, w), -1e9, np.float32); who = np.full((w, w), -1, np.int32); S = np.zeros((w, w), np.float32); T = np.zeros((w, w), np.float32)
    for k in range(len(x)):
        steps = 1 + int(abs(bend[k]) * 9); steps = min(steps, 8); px = x[k]; py = y[k]; a = ang[k]
        for s in range(steps):
            l = long[k] / steps; dx = np.cos(a); dy = np.sin(a); qx = px + dx * l; qy = py + dy * l; r = wide[k] * 0.5
            x0 = int(np.floor((min(px, qx) - r) * w)); x1 = int(np.ceil((max(px, qx) + r) * w)); y0 = int(np.floor((min(py, qy) - r) * w)); y1 = int(np.ceil((max(py, qy) + r) * w))
            for j in range(y0, y1 + 1):
                for i in range(x0, x1 + 1):
                    ex = (i + 0.5) / w - px; ey = (j + 0.5) / w - py; t = (ex * dx + ey * dy) / l
                    if t < 0.0 or t > 1.0:
                        continue
                    tt = (s + t) / steps; c = -ex * dy + ey * dx
                    if shape[k] == 1:
                        half = r * (np.sin(3.14159 * min(1.0, tt ** 0.8)) ** 0.75 + 0.02)
                    elif shape[k] == 2:
                        half = r * (1.0 - tt ** 2.2 * 0.92)
                    else:
                        half = r
                    if abs(c) > half:
                        continue
                    q = c / half; z = z0[k] + (z1[k] - z0[k]) * tt + crown[k] * (1 - q * q); row = w - 1 - j % w; col = i % w
                    if z > H[row, col]:
                        H[row, col] = z; who[row, col] = k; S[row, col] = q; T[row, col] = tt
            px = qx; py = qy; a += bend[k] / steps
    return H, who, S, T


def strokes(x, y, ang, long, wide, z0, z1, bend=0.0, shape=0, crown=0.001):
    n = len(x); f = lambda q: np.broadcast_to(np.asarray(q, np.float64), (n,)).copy()
    return _strokes(W, f(x), f(y), f(ang), f(long), f(wide), f(z0), f(z1), f(bend), np.broadcast_to(np.asarray(shape, np.int64), (n,)).copy(), f(crown))


def palette(r, n, colours, spread=0.12, weights=None):
    """n colours, each near one of those given."""
    P = np.stack([lin(c) for c in colours]); w = None if weights is None else np.asarray(weights, float) / np.sum(weights)
    c = P[r.choice(len(P), n, p=w)] * np.exp(r.normal(0, spread, (n, 1))) * np.exp(r.normal(0, spread * 0.11, (n, 3))); return c.astype(F)


# ---------------------------------------------------------------------- photographs

def photo(path, n=W, kind="colour"):
    im = Image.open(os.path.join(PHOTOS, path)).convert("RGB")
    if im.size != (n, n):
        im = im.resize((n, n), Image.LANCZOS)
    a = np.asarray(im, F) / 255; return unsrgb(a) if kind == "colour" else a


def slopes(a, k=1.0):
    """From a normal picture (green upwards) to how far it leans."""
    n = a * 2 - 1; z = np.maximum(np.sqrt(np.clip(1 - n[..., 0] ** 2 - n[..., 1] ** 2, 0, 1)), 0.25); return -n[..., 0] / z * -k, -n[..., 1] / z * -k


def risen(sx, sy, metres):
    """The heights a pair of slopes belongs to, m (sx, sy as `bumps` gives them)."""
    gx, gy = -sx, sy     # back to rise along the rows of the picture
    fx, fy = sfft.rfft2(gx, workers=3), sfft.rfft2(gy, workers=3); kx, ky = _kx * TAU / metres, _ky * TAU / metres; d = kx * kx + ky * ky; d[0, 0] = 1
    h = (-1j * kx * fx - 1j * ky * fy) / d; h[0, 0] = 0; return sfft.irfft2(h, s=(W, W), workers=3).astype(F)


def turned(a, k=1):
    """A quarter turn against the clock, k times."""
    return np.rot90(a, k)


def turned_slopes(sx, sy):
    """The same quarter turn for slopes: what leaned right leans up."""
    return -np.rot90(sy), np.rot90(sx)


def even(c, px, k=1.0, hue=0.0):
    """Take the big light and dark out of a photograph (k) and its big changes of colour (hue): what one would recognise when it repeats."""
    l = c.mean(2); b = blur(l, px); out = c * (l.mean() / np.maximum(b, 1e-4))[..., None] ** k
    if hue:
        t = np.stack([blur(out[..., i], px) for i in range(3)], -1); m = out.mean((0, 1)); r = (m / m.mean()) / np.maximum(t / t.mean(2, keepdims=True), 1e-3); out = out * r ** hue
    return out


def tone(c, want, contrast=1.0, most=0.85, least=0.03):
    """Bring it to a mean colour (linear or '#hex'), with that much of its own contrast."""
    want = lin(want) if isinstance(want, str) else np.asarray(want, F); m = np.maximum(c.mean((0, 1)), 1e-4); out = np.power(np.maximum(c, 1e-4) / m, contrast); out = out * want / np.maximum(out.mean((0, 1)), 1e-4)
    return np.clip(soft(out, most), least * 0.6, most)


def soft(c, most):
    """Lets nothing be brighter than paint, without a hard stop."""
    a = most * 0.8; return np.where(c > a, a + (most - a) * (1 - np.exp(-(c - a) / (most - a))), c)


def heal(arrs, spots, by):
    """Covers places one would recognise (u, v, radius) with another part of the same picture, `by` (du, dv) away."""
    m = np.zeros((W, W), F)
    for u, v, r in spots:
        dx = np.abs(U - u); dx = np.minimum(dx, 1 - dx); dy = np.abs(V - v); dy = np.minimum(dy, 1 - dy); m = np.maximum(m, 1 - ss(0.55, 1.0, np.sqrt(dx * dx + dy * dy) / r))
    m = np.clip(m + 0.25 * field(5, 6, 60, 1.0) * (m > 0.02) * (m < 0.98), 0, 1); s = (int(round(by[1] * W)), int(round(-by[0] * W)))
    return [mix(a, np.roll(a, s, (0, 1)), m[..., None] if a.ndim == 3 else m) for a in arrs]


FIT = "fitout/"
ENV = "enviro/"


def fine_stone(k=1.0):
    """The grain of real stone: a photograph's light and dark with its big shapes taken out (about -1..1), and its slopes."""
    if "stone" not in _kept:
        c = photo(ENV + "rock_05_2k_jpg/rock_05_diff_2k.jpg"); l = np.log(np.maximum(c.mean(2), 0.01)); l = l - blur(l, 40); l /= l.std() * 2.2
        sx, sy = slopes(photo(ENV + "rock_05_2k_jpg/rock_05_nor_2k.jpg", kind="data")); _kept["stone"] = (np.clip(l, -1.6, 1.6), sx - blur(sx, 60), sy - blur(sy, 60))
    return _kept["stone"]


def fine_wood():
    """Grain along v: light and dark, slopes across it, roughness."""
    if "wood" not in _kept:
        c = turned(photo(ENV + "Wood027_2K-JPG/Wood027_2K_Color.jpg")); l = np.log(np.maximum(c.mean(2), 0.002)); l = l - blur(l, 90); l /= l.std() * 2.2
        sx, sy = turned_slopes(*slopes(photo(ENV + "Wood027_2K-JPG/Wood027_2K_Normal.jpg", kind="data"))); _kept["wood"] = (np.clip(l, -1.8, 1.8), sx, sy)
    return _kept["wood"]


_kept = {}


def pick(a, u, v, order=1):
    """What a tile has at (u, v), both arrays, going round its edges."""
    y = ((1 - v) % 1) * W - 0.5; x = (u % 1) * W - 0.5
    if a.ndim == 3:
        return np.stack([map_coordinates(a[..., i], [y, x], order=order, mode="grid-wrap") for i in range(a.shape[2])], -1).astype(F)
    return map_coordinates(a, [y, x], order=order, mode="grid-wrap").astype(F)


def boards(seed, n, least=0.55, most=1.0, gap=0.004, metres=2.0, warp=0.0):
    """
    n boards side by side along v, each in one or two lengths: (which, across -1..1, m to its long edge, m to its end, a number 0..1 for each,
    v from its own start in m).
    """
    r = rng(seed); u = U + (field(seed + 3, 1, 6, 2.0, (1, 5)) * warp / metres if warp else 0); b = np.floor(u * n).astype(int); s = (u * n - b) * 2 - 1; b %= n
    cut1 = r.random(n); share = r.uniform(0.38, 0.62, n); q = (V - cut1[b]) % 1; second = q > share[b]; which = b * 2 + second; long = np.where(second, 1 - share[b], share[b]); q = np.where(second, q - share[b], q)
    end = np.minimum(q, long - q) * metres; edge = (1 - np.abs(s)) * metres / n / 2
    return which, s.astype(F), edge.astype(F), end.astype(F), r.random(2 * n).astype(F)[which], (q * metres).astype(F)


# ---------------------------------------------------------------------- the surfaces
# each gives: colour (linear), heights (m) or slopes, roughness

def out(name, c, h=None, sl=None, rough=0.9, cav=None, k=1.0, shade=0.35):
    """shade: how much of the dark in the hollows is in the colour itself: a real wall's joints are dark in any light."""
    m = SIZE[name]; sx, sy = np.zeros((W, W), F), np.zeros((W, W), F)
    if h is not None:
        a, b = bumps(h, m, k); sx, sy = sx + a, sy + b
    if sl is not None:
        sx, sy = sx + sl[0], sy + sl[1]
    if cav is None:
        cav = deep(h if h is not None else risen(sx - sx.mean(), sy - sy.mean(), m), m)
    c = c * (1 - shade * np.clip((0.5 - cav) * 2, 0, 1))[..., None]
    return dict(c=np.clip(c, 0.012, 0.87), sx=sx, sy=sy, rough=np.broadcast_to(np.asarray(rough, F), (W, W)), cav=cav)


def crack_lines(seed, gx, gy, metres, wide, some=0.5, warp=0.05):
    """0..1 on thin cracks, here and there."""
    _, _, _, e = cells(seed, gx, gy, metres, 0.95, warp=warp, warp_at=(3, 90)); where = ss(some - 0.25, some + 0.35, field(seed + 7, 1.5, 9, 1.2)); return (1 - ss(wide * 0.35, wide, e)) * where


def plaster_height(seed):
    trowel = field(seed, 3, 40, 1.5, (1, 2.4), 0.5) * ss(-0.6, 0.8, field(seed + 1, 1.5, 6)) + field(seed + 2, 3, 40, 1.5, (2.6, 1), 0.35) * ss(-0.6, 0.8, -field(seed + 1, 1.5, 6))
    return trowel * 0.0017 + field(seed + 4, 2, 9, 1.4) * 0.0020 + field(seed + 3, 40, 420, 0.7) * 0.00026


def plaster():
    h = plaster_height(11); sx, sy = slopes(photo(FIT + "wall.plaster-white__nor.png", W // 2, "data"), 0.5); sl = (np.tile(sx, (2, 2)), np.tile(sy, (2, 2)))
    cr = crack_lines(31, 5, 5, 2.4, 0.0016, 0.75); h = h - cr * 0.0010
    old = ss(0.4, 2.2, field(33, 2, 30, 1.3)); spots = ss(1.9, 3.0, field(34, 8, 90, 0.8))
    c = np.ones((W, W, 3), F) * lin("#ece9e2") * (1 + 0.035 * field(32, 1.5, 14, 1.0) + 0.02 * field(35, 60, 500, 0.4))[..., None]
    c = mix(c, c * np.array([0.93, 0.88, 0.79], F), (old * 0.7)[..., None]); c = mix(c, c * np.array([0.80, 0.76, 0.70], F), (spots * 0.6)[..., None]); c = c * (1 - 0.45 * cr)[..., None]
    return out("plaster", c, h, sl, 0.90 - 0.06 * old, shade=0.20)


def brickwork(seed, nu, nv, metres):
    """Running bond: colour, height, roughness, and 1 where there is brick."""
    r = rng(seed); wob = 0.0015 / metres; u = U + field(seed + 1, 6, 60, 1.3) * wob; v = V + field(seed + 2, 6, 60, 1.3) * wob * 0.8
    row = np.floor(v * nv).astype(int); shift = (r.random(nv) * 0.16 + 0.5 * (np.arange(nv) % 2))[row % nv]; q = u * nu + shift; col = np.floor(q).astype(int); fu, fv = q - col, v * nv - row; row %= nv; col %= nu
    k = row * nu + col; half = r.random(nu * nv)[k] < 0.0; bw, bh = metres / nu, metres / nv
    # the corners knocked off a little, and here and there more than a little
    cx, cy = np.minimum(fu, 1 - fu) * bw - 0.0050, np.minimum(fv, 1 - fv) * bh - 0.0050; rr = 0.0065 + 0.0045 * ss(0.8, 2.2, field(seed + 10, 12, 60, 0.6)); corner = (cx < rr) & (cy < rr); e = np.where(corner, rr - np.sqrt((rr - cx) ** 2 + (rr - cy) ** 2), np.minimum(cx, cy))
    e = e + 0.00045 * field(seed + 3, 60, 400, 0.9); on = ss(-0.0006, 0.0014, e); n = nu * nv
    tilt = r.normal(0, 0.012, (n, 2)); g, gx, gy = fine_stone(); dent = field(seed + 4, 30, 300, 0.9)
    h = on * (0.0070 + r.normal(0, 0.0011, n)[k] + tilt[k, 0] * (fu - 0.5) * bw + tilt[k, 1] * (fv - 0.5) * bh * 2 - 0.0006 * dent - 0.0022 * (1 - ss(0, 0.006, e))) + (1 - on) * (0.0012 * field(seed + 5, 20, 300, 0.8) * 0.5 + 0.0018)
    pal = palette(r, n, ["#a3583f", "#ae674c", "#935240", "#9f654d", "#84503f", "#b57a5c"], 0.09, [5, 4, 4, 3, 1.5, 1.5]); c = pal[k] * (1 + 0.14 * g + 0.06 * dent)[..., None]
    soot = ss(0.6, 2.4, field(seed + 6, 3, 60, 1.0) + 0.6 * r.normal(0, 1, n)[k]); c = mix(c, c * 0.66, soot[..., None] * 0.45); lime = ss(1.0, 3.2, field(seed + 7, 5, 90, 1.1)); c = mix(c, lin("#d2c3ae"), lime[..., None] * 0.26)
    m = lin("#b9ab97") * (1 + 0.10 * field(seed + 8, 40, 500, 0.4) + 0.08 * field(seed + 9, 3, 30))[..., None]; c = mix(m, c, on[..., None])
    return c, h, 0.90 - 0.04 * on, on


def brick():
    c, h, rough, _ = brickwork(210, 8, 26, 2.0); return out("brick", c, h, None, rough, shade=0.30)


def plaster_worn():
    bc, bh, _, _ = brickwork(240, 12, 39, 3.0); f = field(41, 1.3, 90, 1.75) + 0.10 * field(42, 40, 300, 0.8); a, b = 0.62, 1.05
    coat = 1 - ss(a, a + 0.045, f); base = 1 - ss(b, b + 0.05, f); near = ss(a - 0.35, a, f) * coat
    ph = plaster_height(43); h = bh + base * (0.009 - bh * 0.85 + 0.0008 * field(44, 20, 300, 0.7)); h = mix(h, 0.0150 + ph - 0.0010 * near * field(45, 20, 160, 0.8), coat); cr = crack_lines(46, 7, 7, 3.0, 0.0022, 0.2) * coat; h = h - cr * 0.0025
    white = np.ones((W, W, 3), F) * lin("#ebe7de") * (1 + 0.04 * field(47, 1.5, 14) + 0.02 * field(48, 60, 500, 0.4))[..., None]; white = mix(white, white * np.array([0.86, 0.79, 0.68], F), (near * 0.75 + 0.35 * ss(0.2, 1.6, field(49, 2, 24)))[..., None]); white *= (1 - 0.5 * cr)[..., None]
    grey = lin("#b5a58e") * (1 + 0.09 * field(50, 40, 500, 0.4) + 0.07 * field(51, 3, 30))[..., None]; c = mix(mix(bc, grey, base[..., None]), white, coat[..., None]); return out("plaster_worn", c, h, None, 0.92, shade=0.34)


def stone_wall():
    who, dx, dy, e = cells(61, 8, 11, 2.0, 0.74, 1.45, warp=0.010, brick=0.5, warp_at=(4, 26), soft=0.011); r = rng(62); n = 88; g, gx, gy = fine_stone()
    e = e - 0.0065 + 0.0011 * field(63, 24, 200, 1.0); on = ss(-0.001, 0.004, e); round_ = 1 - (1 - np.clip(e / 0.034, 0, 1)) ** 2.4; t = r.normal(0, 0.055, (n, 2)); lump = field(64, 8, 90, 1.3)
    h = on * (0.004 + 0.017 * round_ + (t[who, 0] * dx + t[who, 1] * dy) * 0.9 + r.normal(0, 0.003, n)[who] + 0.0022 * lump * round_) + (1 - on) * (0.0015 * field(65, 20, 300, 0.8) * 0.6)
    pal = palette(r, n, ["#95897a", "#a59885", "#857b6f", "#9c8a72", "#b0a38e", "#7d756c", "#a3927d"], 0.11); c = pal[who] * (1 + 0.19 * g + 0.08 * lump)[..., None]
    lich = ss(1.5, 3.0, field(66, 8, 60, 1.1)); c = mix(c, lin("#b5b29c"), lich[..., None] * 0.38); rust = ss(0.8, 2.2, field(67, 4, 60) + 0.6 * r.normal(0, 1, n)[who]); c = mix(c, c * np.array([1.25, 0.98, 0.72], F), rust[..., None] * 0.35)
    m = lin("#b9ac97") * (1 + 0.10 * field(68, 40, 500, 0.4) + 0.08 * field(69, 3, 30))[..., None]; c = mix(m, c, on[..., None]); return out("stone_wall", c, h, (gx * 0.55 * on, gy * 0.55 * on), 0.90, shade=0.42)


def cobble():
    who, dx, dy, e = cells(71, 17, 16, 2.0, 0.30, 1.6, warp=0.0045, brick=0.5, warp_at=(4, 26), soft=0.0085); r = rng(72); n = 17 * 16; g, gx, gy = fine_stone(); d = np.sqrt(dx * dx + dy * dy)
    e = e + 0.0008 + 0.0008 * field(73, 30, 220, 1.0); dome = 1 - (1 - np.clip(e / 0.040, 0, 1)) ** 2.6; t = r.normal(0, 0.05, (n, 2)); h = -0.006 + 0.021 * dome + (t[who, 0] * dx + t[who, 1] * dy) + r.normal(0, 0.0022, n)[who] + 0.0008 * field(74, 14, 120, 1.0)
    fill = 0.0015 + 0.0030 * field(75, 2, 16, 1.2) + 0.0007 * field(76, 60, 600, 0.3); on = ss(-0.0012, 0.0012, h - fill); h = np.maximum(h, fill)
    pal = palette(r, n, ["#8d867b", "#998f82", "#7f7a72", "#a29480", "#8a8178", "#75716b", "#a08d79", "#949087"], 0.12); worn = dome ** 3
    c = pal[who] * (1 + 0.20 * g)[..., None] * (0.86 + 0.22 * worn)[..., None]; sand = lin("#a8987e") * (1 + 0.13 * field(77, 90, 700, 0.2) + 0.10 * field(78, 3, 30))[..., None]
    dust = ss(0.3, 2.0, field(79, 2, 18, 1.2)) * (1 - 0.55 * worn); c = mix(c, sand, dust[..., None] * 0.34); c = mix(sand * 0.84, c, on[..., None]); return out("cobble", c, h, (gx * 0.35 * on, gy * 0.35 * on), mix(0.95, 0.80 - 0.22 * worn, on), shade=0.40)


def slabs(seed, n, sizes):
    """An n by n board filled with rectangles that go round its edges: (which) for each square, and each rectangle's place."""
    r = rng(seed); b = np.full((n, n), -1); rect = []
    for y in range(n):
        for x in range(n):
            if b[y, x] >= 0:
                continue
            for k in r.permutation(len(sizes)):
                w, h = sizes[k]; ys, xs = [(y + j) % n for j in range(h)], [(x + i) % n for i in range(w)]
                if (b[np.ix_(ys, xs)] < 0).all():
                    b[np.ix_(ys, xs)] = len(rect); rect.append((x, y, w, h)); break
    return b, np.array(rect, float)


def flag():
    n = 8; m = 3.0; b, R = slabs(81, n, [(2, 1), (1, 2), (2, 2), (1, 1), (2, 2), (2, 1)]); g, gx, gy = fine_stone(); r = rng(82); wob = 0.0022 / m; u = (U + field(83, 6, 120, 1.2) * wob) % 1 * n; v = (V + field(84, 6, 120, 1.2) * wob) % 1 * n
    k = b[np.floor(v).astype(int) % n, np.floor(u).astype(int) % n]; q = R[k]; lu = (u - q[..., 0]) % n; lv = (v - q[..., 1]) % n; s = m / n; e = np.minimum(np.minimum(lu, q[..., 2] - lu), np.minimum(lv, q[..., 3] - lv)) * s
    # corners worn round
    cx, cy = np.minimum(lu, q[..., 2] - lu) * s, np.minimum(lv, q[..., 3] - lv) * s; rr = 0.018; corner = (cx < rr) & (cy < rr); e = np.where(corner, rr - np.sqrt((rr - cx) ** 2 + (rr - cy) ** 2), e)
    e = e - 0.0045 + 0.0010 * field(85, 40, 300, 0.7); on = ss(-0.0012, 0.0012, e); c0 = R.shape[0]; t = r.normal(0, 0.006, (c0, 2)); wear = field(86, 3, 40, 1.4)
    h = on * (0.006 - 0.0045 * (1 - ss(0, 0.012, e)) + (t[k, 0] * lu + t[k, 1] * lv) * s + r.normal(0, 0.0010, c0)[k] + 0.0007 * wear) + (1 - on) * (0.0010 + 0.0006 * field(87, 60, 600, 0.3)); h = h.astype(F)
    pal = palette(r, c0, ["#c3b8a4", "#b7ad9c", "#cdc0a8", "#aea695", "#c9b79b", "#bcb3a6"], 0.07); c = pal[k] * (1 + 0.13 * g + 0.05 * wear)[..., None]; dirt = ss(0.4, 2.2, field(88, 2, 40, 1.2)); c = mix(c, c * np.array([0.80, 0.74, 0.64], F), dirt[..., None] * 0.6)
    edge = 1 - ss(0.0, 0.03, e); c = mix(c, c * 0.86, (edge * 0.7)[..., None]); cr = crack_lines(89, 5, 5, m, 0.002, 0.95) * on; h = h - 0.002 * cr; c = c * (1 - 0.45 * cr)[..., None]
    joint = lin("#a8936e") * (1 + 0.12 * field(90, 90, 700, 0.2))[..., None]; c = mix(joint * 0.85, c, on[..., None]); return out("flag", c, h, (gx * 0.28 * on, gy * 0.28 * on), mix(0.95, 0.82, on), shade=0.36)


def concrete():
    m = 3.0; nb = 15; r = rng(91); v = V + field(92, 1, 8, 1.5) * 0.0006; b = np.floor(v * nb).astype(int) % nb; f = v * nb - np.floor(v * nb); e = np.minimum(f, 1 - f) * m / nb; ridge = np.exp(-(e / 0.0022) ** 2)
    grain = field(93, 40, 500, 0.6, (14, 1)); h = r.normal(0, 0.0007, nb)[b] + 0.0019 * ridge * (0.5 + 0.5 * ss(-1, 1, field(94, 2, 12))) + 0.00022 * grain * ss(-0.8, 1.2, field(95, 2, 8)) + 0.0007 * field(96, 2, 30, 1.3)
    who, dx, dy, _ = cells(97, 40, 40, m, 0.95); d = np.sqrt(dx * dx + dy * dy); size = np.where(rng(98).random(1600) < 0.34, rng(99).uniform(0.0015, 0.0055, 1600), 0)[who]; pore = 1 - ss(0.6, 1.0, d / np.maximum(size, 1e-5)); h = h - 0.0028 * pore * (size > 0)
    c = np.ones((W, W, 3), F) * lin("#a39c90") * (1 + 0.07 * field(100, 1.5, 30, 1.0) + 0.03 * field(101, 80, 700, 0.2) + 0.06 * r.normal(0, 1, nb)[b] + 0.012 * grain - 0.16 * ridge)[..., None]
    tx, ty = (np.floor(U * 3) + 0.5) / 3, (np.floor(V * 5) + 0.5) / 5; hole = 1 - ss(0.0085, 0.0115, np.sqrt(((U - tx) * m) ** 2 + ((V - ty) * m) ** 2)); h = h - 0.010 * hole; c = c * (1 - 0.45 * hole)[..., None]
    drip = ss(0.5, 2.4, field(102, 5, 90, 0.9, (1, 9)) * 0.8 + field(103, 1.5, 6) * 0.7); c = mix(c, c * np.array([0.68, 0.64, 0.58], F), drip[..., None] * 0.34); pale = ss(0.8, 2.6, field(104, 3, 24, 1.1, (1, 3))); c = mix(c, lin("#c6bfb1"), pale[..., None] * 0.22)
    cr = crack_lines(105, 4, 4, m, 0.0018, 0.7); h = h - 0.0016 * cr; c = c * (1 - 0.5 * cr)[..., None] * (1 - 0.35 * pore * (size > 0))[..., None]; return out("concrete", c, h, None, 0.88, shade=0.3)


def nails(which, s, end, q, n, metres, every=0.0):
    """Two nails near each end of every board: (m to the nearest)."""
    half = metres / n / 2; du = np.abs(np.abs(s) * half - half * 0.55); return np.sqrt(du ** 2 + (end - 0.028) ** 2)


def plank_photo():
    """The six boards of the photograph, each by itself: (colour, slope across, slope along) with the grain along v."""
    if "plank" not in _kept:
        d = ENV + "brown_planks_04_2k_jpg/brown_planks_04_"; c = turned(photo(d + "diff_2k.jpg")); a, b = turned_slopes(*slopes(photo(d + "nor_2k.jpg", kind="data"))); _kept["plank"] = (even(c, 260, 0.6), a, b)
    return _kept["plank"]


PLANK_LINES = [84, 426, 771, 1102, 1435, 1782, 2132]     # where one board of it begins and the last ends, in its rows


def planks():
    n = 12; m = 2.0; which, s, edge, end, luck, q = boards(111, n, metres=m, warp=0.0012); r = rng(112); C, A, B = plank_photo(); k = 2 * n; strip = r.permutation(np.arange(k) % 6); off = r.random(k); flip = np.where(r.random(k) < 0.5, -1.0, 1.0)
    lo = np.array(PLANK_LINES[:6]) + 52; hi = np.array(PLANK_LINES[1:]) - 30; f = 0.5 + 0.5 * s * flip[which]; col = lo[strip[which]] + f * (hi - lo)[strip[which]]
    # a quarter turn against the clock put its rows where the columns are: row r became column r
    pu = (col % W) / W; pv = V * 1.6 * 0 + (V * 2.0 / 1.25 * 0 + (V * flip[which] + off[which])); c = pick(C, pu, pv); sx = pick(A, pu, pv) * flip[which]; sy = pick(B, pu, pv) * flip[which]
    e = edge - 0.0032 + 0.0006 * field(113, 20, 200, 0.8, (1, 6)); en = end - 0.0020; ee = np.minimum(e, en); on = ss(-0.0008, 0.0008, ee); cup = r.normal(0, 0.0016, k)[which]
    h = on * (0.010 + r.normal(0, 0.0012, k)[which] + cup * s * s - 0.0030 * (1 - ss(0, 0.0055, ee)) ** 2) - (1 - on) * 0.004; d = nails(which, s, end, q, n, m); nail = 1 - ss(0.0030, 0.0042, d); h = h - nail * 0.0014
    c = c / c.mean((0, 1)); tint = palette(r, k, ["#8f7457", "#9a8063", "#86705a", "#a2886a", "#7f6a57", "#94785a"], 0.10); c = tint[which] * np.power(np.maximum(c, 0.02), 0.95); weep = np.exp(-np.maximum(d - 0.003, 0) / 0.010) * (d < 0.05); c = mix(c, c * np.array([0.52, 0.42, 0.36], F), (weep * 0.55)[..., None]); c = mix(c, lin("#4a4541") * np.ones(3, F), nail[..., None] * 0.9)
    grey = ss(-0.2, 1.8, field(114, 2, 20, 1.0, (1, 3))); l = c.mean(2, keepdims=True); c = mix(c, l * np.array([1.06, 1.0, 0.93], F) * 1.08, grey[..., None] * 0.45); c = c * (0.10 + 0.90 * on)[..., None]; c = c * (0.80 + 0.20 * ss(0, 0.010, ee))[..., None]
    return out("planks", c, h, (sx * 0.85 * on, sy * 0.85 * on), 0.84 - 0.06 * on, shade=0.30)


def painted():
    n = 12; m = 2.0; which, s, edge, end, luck, q = boards(121, n, metres=m, warp=0.0006); r = rng(122); g, gx, gy = fine_wood(); k = 2 * n; ou, ov = r.random(k), r.random(k); G = pick(g, U * 0.62 + ou[which], V + ov[which]); GX = pick(gx, U * 0.62 + ou[which], V + ov[which])
    e = np.minimum(edge - 0.0018, end - 0.0010); on = ss(-0.0007, 0.0007, e); d = nails(which, s, end, q, n, m)
    # the paint lets go along the grain, at the ends first, where the sun is worst
    f = field(123, 6, 200, 0.95, (1, 7)) + 0.55 * field(124, 2, 12, 1.1) + 0.8 * (1 - ss(0.0, 0.10, end)) + 0.45 * (1 - ss(0, 0.010, edge)) + 0.7 * (1 - ss(0.004, 0.016, d)); chip = ss(2.55, 2.63, f); lift = ss(1.75, 2.55, f) * (1 - chip)
    brush = field(125, 60, 500, 0.5, (1, 22)); h = on * (0.006 + r.normal(0, 0.0006, k)[which] - 0.0028 * (1 - ss(0, 0.004, e)) ** 2 + (1 - chip) * 0.00055 + 0.0003 * lift * field(126, 60, 400, 0.4) + 0.00006 * brush * (1 - chip) + 0.00016 * G) - (1 - on) * 0.003
    white = lin("#ebe8e1") * (1 + 0.025 * brush + 0.03 * field(127, 1.5, 12, 1.0, (1, 3)) + 0.035 * r.normal(0, 1, k)[which])[..., None]; white = mix(white, white * np.array([0.88, 0.83, 0.74], F), (lift * 0.75 + 0.30 * ss(0.4, 2, field(128, 2, 30, 1.0, (1, 4))))[..., None])
    wood = palette(r, k, ["#8a7a68", "#7d6f61", "#968470"], 0.08)[which] * (1 + 0.30 * G)[..., None]; c = mix(white, wood, chip[..., None]); c = c * (0.16 + 0.84 * on)[..., None] * (0.86 + 0.14 * ss(0, 0.007, e))[..., None]
    return out("painted", c, h, (GX * 0.10 * on, 0), mix(0.52, 0.88, chip), shade=0.30)


def timber():
    g, gx, gy = fine_wood(); r = rng(131); c = np.ones((W, W, 3), F) * lin("#b48d62") * np.exp(0.30 * g + 0.10 * field(132, 1.5, 9, 1.0, (1, 6)))[..., None]; band = field(133, 3, 22, 1.0, (1, 16)); c = mix(c, c * np.array([0.80, 0.70, 0.58], F), (0.5 * ss(0.0, 1.8, band))[..., None])
    saw = field(134, 90, 260, 0.2, (10, 1)) * ss(0.0, 1.6, field(135, 1.5, 6)); chk = ss(2.0, 2.9, field(136, 14, 160, 0.55, (1, 30))) ; knots, kx, ky, _ = cells(137, 3, 3, 1.5, 0.9); on = (rng(138).random(9) < 0.45)[knots]; kd = np.sqrt(kx ** 2 + (ky * 0.62) ** 2); kn = (1 - ss(0.008, 0.017, kd)) * on; ring = np.exp(-((kd - 0.018) / 0.010) ** 2) * on
    c = mix(c, lin("#5f3f27") * np.ones(3, F), (0.80 * kn + 0.32 * ring)[..., None]); c = c * (1 - 0.52 * chk)[..., None]; h = -0.0030 * chk + 0.00010 * saw + 0.00030 * g - 0.0006 * ring
    return out("timber", c, h, (gx * 0.55, gy * 0.55), 0.82, shade=0.25)


def floor():
    n = 16; m = 2.0; which, s, edge, end, luck, q = boards(141, n, metres=m, warp=0.0004); r = rng(142); g, gx, gy = fine_wood(); k = 2 * n; ou, ov = r.random(k), r.random(k); G = pick(g, U * 0.8 + ou[which], V + ov[which]); GX = pick(gx, U * 0.8 + ou[which], V + ov[which])
    fig = field(143, 3, 30, 1.1, (1, 14)); fig = pick(fig, U + ou[which], V + ov[which]); e = np.minimum(edge - 0.0011, end - 0.0007); on = ss(-0.0005, 0.0005, e); pal = palette(r, k, ["#b5803f", "#a87238", "#c08c4b", "#9b6732", "#b98a52", "#ad7a43"], 0.11)
    c = pal[which] * np.exp(0.20 * G + 0.12 * fig)[..., None]; worn = ss(0.2, 2.0, field(144, 1.5, 24, 1.1)); c = mix(c, c * np.array([0.90, 0.92, 0.95], F) + 0.012, worn[..., None] * 0.6); c = c * (0.14 + 0.86 * on)[..., None]; h = on * (0.003 - 0.0011 * (1 - ss(0, 0.0025, e)) ** 2 + r.normal(0, 0.0002, k)[which] + 0.00008 * G) - (1 - on) * 0.002
    scr = ss(2.4, 3.0, field(145, 40, 400, 0.3, (1, 18), 0.5)) + ss(2.4, 3.0, field(146, 40, 400, 0.3, (1, 18), -0.7)); c = c * (1 + 0.10 * np.clip(scr, 0, 1))[..., None]; return out("floor", c, h, (GX * 0.10 * on, 0), 0.36 + 0.26 * worn + 0.10 * np.clip(scr, 0, 1), shade=0.25)


def thatch():
    r = rng(151); m = 2.0; n = 15000; y = r.random(n) * 1.0; long = r.uniform(0.35, 0.8, n) / m; course = np.round(y * 5) / 5 + r.normal(0, 0.035, n); order = r.random(n)
    H, who, S, T = strokes(r.random(n), course % 1, math.pi / 2 + r.normal(0, 0.085, n), long, r.uniform(0.0035, 0.0095, n) / m, 0.010 * order, 0.026 + 0.012 * order, r.normal(0, 0.10, n), 2, 0.0022)
    pal = palette(r, n, ["#b59a68", "#a58a5b", "#c7ae7c", "#92794f", "#85735a", "#b3a07c", "#776044"], 0.17, [5, 5, 3, 4, 3, 3, 2]); c = pal[who] * (0.90 + 0.16 * T - 0.10 * S * S)[..., None]; c = np.where((who < 0)[..., None], lin("#4b3b26"), c)
    H = np.where(H < -1, 0.0, H); old = ss(0.2, 2.0, field(152, 1.5, 14, 1.0, (1, 2))); l = c.mean(2, keepdims=True); c = mix(c, l * np.array([1.0, 0.98, 0.90], F), old[..., None] * 0.55); moss = ss(1.6, 2.7, field(153, 3, 50, 1.0)); c = mix(c, lin("#6f7440") * l / l.mean(), moss[..., None] * 0.4)
    cav = deep(blur(H, 1.0), m, (0.008, 0.03), (75.0, 30.0)); return out("thatch", c, blur(H, 0.8), None, 0.90, cav, 0.8, 0.60)


def rooftile():
    """Clay pantiles, eight across and six down. v grows the way the water runs, so each tile's foot is at the top of its square."""
    m = 2.0; nu, nv = 8, 6; r = rng(161); wob = field(162, 3, 30, 1.2); row = np.floor(V * nv + 1e-6).astype(int) % nv; jog = r.normal(0, 0.012, (nv, nu)); u = U * nu; col = np.floor(u).astype(int) % nu; f = u - np.floor(u); k = row * nu + col; t = V * nv - np.floor(V * nv); t = t + jog[row, col] + 0.006 * wob; t = np.clip(t, 0, 1)
    a = 0.66; pan = 0.013 - 0.021 * np.maximum(np.sin(np.pi * np.clip(f / a, 0, 1)), 0) ** 0.9; roll = 0.013 + 0.027 * np.maximum(np.sin(np.pi * np.clip((f - a) / (1 - a), 0, 1)), 0) ** 0.85; prof = np.where(f < a, pan, roll); lap = (1 - ss(0.0, 0.035, f)) * 0.004
    lift = 0.020 * t; foot = ss(0.965, 0.995, t); n = nu * nv; tilt = r.normal(0, 0.010, n); h = prof + lap + lift + r.normal(0, 0.0018, n)[k] + tilt[k] * (f - 0.5) * 0.25 - foot * 0.026 - 0.004 * ss(0.93, 0.975, t) ** 2; g, gx, gy = fine_stone(); h = h + 0.0004 * field(163, 30, 300, 0.7)
    pal = palette(r, n, ["#c0693f", "#b65f3a", "#cc7a4c", "#a85636", "#c98a5e", "#9a5238", "#bd7350"], 0.13); c = pal[k] * (1 + 0.11 * g + 0.06 * field(164, 20, 300, 0.6))[..., None]; age = ss(0.0, 2.0, field(165, 2, 40, 1.0, (1, 2)) + 0.5 * r.normal(0, 1, n)[k]); low = 1 - ss(-0.006, 0.014, prof)
    c = mix(c, c * np.array([0.55, 0.52, 0.50], F), (age * (0.35 + 0.45 * low))[..., None]); lich = ss(1.7, 2.6, field(166, 14, 180, 0.6)); c = mix(c, lin("#c3bd9d"), lich[..., None] * 0.50); chalk = ss(0.7, 2.4, field(167, 6, 120, 0.9, (1, 3))) * ss(0.01, 0.03, prof); c = mix(c, lin("#dcb294"), chalk[..., None] * 0.35); c = c * (1 - 0.55 * foot)[..., None]
    return out("rooftile", c, blur(h, 1.0), (gx * 0.16, gy * 0.16), 0.80 - 0.05 * (1 - age), deep(h, m, (0.012, 0.05), (75.0, 14.0)), 1.0, 0.45)


def tin():
    """Corrugated iron: 26 waves across, two sheets side by side."""
    m = 2.0; w = 26; r = rng(171); a = U * w * TAU; dent = field(172, 2, 14, 1.4); h = 0.0088 * np.cos(a) + 0.0016 * dent; seam = np.minimum(np.abs(U - 0.5 * 0.0), np.abs(((U * 2) % 1) - 0) / 2); s = (U * 2) % 1; lap = (1 - ss(0.010, 0.013, s)); h = h + lap * 0.0014; v2 = (V + np.where(U < 0.5, 0.18, 0.67)) % 1; cross = 1 - ss(0.0, 0.0016, v2); step = (v2 < 0.045) * (1 - v2 / 0.045); h = h + 0.0013 * step
    hu = (np.round(U * w / 2) * 2) / w; rows = (np.round(V * 3 + 0.12) - 0.12) / 3; d = np.sqrt(((U - hu) * m) ** 2 + ((V - rows) * m) ** 2); head = 1 - ss(0.0048, 0.0062, d); wash = (1 - ss(0.0100, 0.0112, d)); h = h + 0.0022 * head + 0.0009 * wash
    M = photo(ENV + "Metal035_2K-JPG/Metal035_2K_Color.jpg"); run = field(173, 6, 160, 0.95, (1, 8)); bad = field(174, 1.5, 9, 1.2); near = np.exp(-np.maximum(np.where(V < rows, rows - V, 0.02 + (V - rows) * 5), 0) * m / 0.16) * np.exp(-((U - hu) * m / 0.010) ** 2); rust = ss(1.35, 2.15, 0.75 * run + 0.75 * bad + 1.5 * near + 0.8 * lap + 0.6 * step + 0.25 * field(175, 60, 500, 0.5)); stain = ss(0.5, 1.9, 0.6 * run + 0.7 * bad + 1.3 * near) * (1 - rust)
    zinc = lin("#c6c8c6") * (1 + 0.05 * field(176, 14, 90, 0.4) + 0.05 * field(177, 2, 12) + 0.03 * run)[..., None]; r1 = lin("#8a4a26") * np.exp(0.26 * field(178, 20, 500, 0.5))[..., None]; r1 = mix(r1, lin("#5a3323") * np.ones(3, F), ss(0.3, 1.8, field(179, 10, 200, 0.8))[..., None] * 0.7); r1 = mix(r1, lin("#b26a35") * np.ones(3, F), ss(0.8, 2.0, field(180, 14, 260, 0.6))[..., None] * 0.6)
    c = mix(zinc, zinc * np.array([0.86, 0.70, 0.54], F), stain[..., None] * 0.75); c = mix(c, r1, rust[..., None]); c = c * (1 - 0.60 * cross)[..., None] * (1 - 0.35 * (1 - ss(0.0, 0.0012, np.abs(s - 0.0125)))) [..., None]; c = c * (0.93 + 0.07 * np.cos(a))[..., None]; h = h + rust * 0.00025 * field(181, 60, 600, 0.4)
    return out("tin", c, h, None, mix(0.46, 0.92, np.clip(rust + 0.4 * stain, 0, 1)), deep(h, m, (0.02,), (32.0,)), 1.0, 0.30)


def metal():
    m = 1.5; f = field(191, 3, 260, 1.15); chip = ss(2.05, 2.12, f); halo = ss(1.55, 2.05, f) * (1 - chip); core = ss(2.35, 2.6, f); peel = field(192, 60, 300, 0.4); drip = ss(1.5, 2.6, blur(np.roll(chip, 40, 0), 10) * 6 + 0.35 * field(193, 20, 200, 0.6, (1, 12)))
    h = (1 - chip) * 0.00045 + 0.00005 * peel + chip * 0.00022 * field(194, 60, 700, 0.3) + 0.0004 * field(195, 2, 12, 1.4); c = np.ones((W, W, 3), F) * lin("#e9e8e4") * (1 + 0.02 * field(196, 2, 20) + 0.008 * peel)[..., None]; c = mix(c, c * np.array([0.88, 0.76, 0.62], F), (0.75 * halo + 0.45 * np.clip(drip, 0, 1))[..., None])
    rust = lin("#7d4527") * np.exp(0.25 * field(197, 20, 500, 0.5))[..., None]; steel = lin("#74716d") * np.ones(3, F); c = mix(c, mix(rust, steel, (1 - core)[..., None] * 0.25), chip[..., None]); return out("metal", c, h, None, mix(0.38, 0.88, np.clip(chip + 0.5 * halo, 0, 1)) + 0.03 * field(198, 2, 20), shade=0.2)


def cloth():
    m = 1.0; n = 220; warp1 = field(201, 2, 60, 1.0) * 0.0016; warp2 = field(202, 2, 60, 1.0) * 0.0016; a = (U + warp1) * n; b = (V + warp2) * n; ia, ib = np.floor(a).astype(int) % n, np.floor(b).astype(int) % n; fa, fb = a - np.floor(a), b - np.floor(b); r = rng(203); over = (ia + ib) % 2 == 0
    ta, tb = r.normal(0, 1, n)[ia], r.normal(0, 1, n)[ib]; pa, pb = np.sin(np.pi * fa), np.sin(np.pi * fb); up = np.where(over, pa * (0.55 + 0.45 * pb), pb * (0.55 + 0.45 * pa)); fold = field(204, 1.5, 9, 1.6); slub = np.where(over, field(205, 8, 200, 0.6, (1, 14)), field(206, 8, 200, 0.6, (14, 1)))
    h = up * 0.00055 + fold * 0.0022 + 0.00010 * slub; c = np.ones((W, W, 3), F) * lin("#e8e5de") * (0.84 + 0.19 * up + 0.022 * np.where(over, ta, tb) + 0.035 * slub)[..., None]; c = c * (1 + 0.025 * field(207, 1.5, 14))[..., None]; return out("cloth", c, h, None, 0.95, deep(h - fold * 0.0022, m, (0.004,), (420.0,)), 0.8, 0.25)


def rope():
    """Laid rope: strands climb round it, each of them twisted the other way."""
    m = 0.5; n = 16; q = (U + V) * n + 0.06 * field(211, 3, 30); k = np.floor(q).astype(int) % n; f = q - np.floor(q); s = f * 2 - 1; body = np.sqrt(np.clip(1 - (s * 0.98) ** 2, 0, 1)); r = rng(212); yarn = np.sin((U * 1.0 - V * 0.35 + 0 * s) * TAU * 60 + 0) * 0 + field(213, 30, 420, 0.55, (1, 16), 1.12)
    h = 0.0062 * body + 0.00055 * yarn; c = lin("#c3a878") * (1 + 0.16 * yarn + 0.05 * r.normal(0, 1, n)[k] + 0.06 * field(214, 2, 20))[..., None]; hair = ss(1.9, 2.8, field(215, 60, 500, 0.3, (1, 20), 0.5)); c = mix(c, lin("#e0cda4") * np.ones(3, F), hair[..., None] * 0.6); c = c * (0.42 + 0.58 * body ** 0.8)[..., None]
    return out("rope", c, h, None, 0.92, np.clip(0.12 + 0.62 * body, 0, 1), 0.9, 0.35)


def rock():
    d = ENV + "rock_05_2k_jpg/rock_05_"; c = photo(d + "diff_2k.jpg"); sx, sy = slopes(photo(d + "nor_2k.jpg", kind="data")); rough = photo(d + "rough_2k.jpg", kind="data").mean(2); ao = photo(d + "ao_2k.jpg", kind="data").mean(2)
    c, sx, sy, rough, ao = heal([c, sx, sy, rough, ao], [(0.955, 0.415, 0.09), (0.20, 0.19, 0.20), (0.44, 0.19, 0.10), (0.66, 0.27, 0.07), (0.64, 0.60, 0.10)], (0.37, 0.31)); c = even(c, 150, 0.75, 0.85)
    who, dx, dy, e = cells(221, 5, 7, 4.0, 0.95, 1.7, warp=0.07, warp_at=(2, 16)); r = rng(222); t = r.normal(0, 0.10, (36, 2)); big = (t[who, 0] * dx + t[who, 1] * dy) + 0.022 * field(223, 2, 60, 1.7); joint = (1 - ss(0.001, 0.034, e)) * ss(0.1, 1.5, field(224, 2, 10)); big = big - 0.020 * joint
    l = np.log(np.maximum(c.mean(2), 0.01)); l = (l - l.mean()); c = mix(c, c.mean(2, keepdims=True) * np.array([1.06, 1.0, 0.92], F), 0.45); c = tone(c, "#73695d", 0.95); c = c * (1 - 0.26 * joint)[..., None] * (1 + 0.10 * field(225, 2, 30))[..., None]; pale = ss(1.0, 2.4, field(226, 4, 90, 0.9)); c = mix(c, lin("#8e8674") * (1 + 0.3 * l)[..., None], pale[..., None] * 0.35)
    return out("rock", c, big, (sx, sy), 0.80 + 0.16 * rough, np.clip(deep(big, 4.0, (0.03, 0.12), (12.0, 5.0)) - 0.5 + 0.5 * ao ** 0.7 + 0.06, 0, 1), 0.8, 0.35)


def moss():
    d = ENV + "mossy_rock_2k_jpg/mossy_rock_"; c = photo(d + "diff_2k.jpg"); sx, sy = slopes(photo(d + "nor_2k.jpg", kind="data")); rough = photo(d + "rough_2k.jpg", kind="data").mean(2); ao = photo(d + "ao_2k.jpg", kind="data").mean(2)
    c, sx, sy, rough, ao = heal([c, sx, sy, rough, ao], [(0.55, 0.20, 0.12), (0.63, 0.13, 0.12), (0.72, 0.06, 0.12), (0.80, 0.0, 0.12), (0.66, 0.46, 0.11), (0.74, 0.43, 0.09), (0.95, 0.97, 0.10), (0.11, 0.70, 0.08), (0.47, 0.81, 0.06)], (0.40, 0.44)); c = even(c, 200, 0.6, 0.5)
    who, dx, dy, e = cells(231, 7, 8, 3.0, 0.9, 1.3, warp=0.04, warp_at=(3, 18)); r = rng(232); n = 56; t = r.normal(0, 0.05, (n, 2)); joint = (1 - ss(0.002, 0.026, e)) * ss(-0.1, 1.4, field(237, 2, 9)); big = (t[who, 0] * dx + t[who, 1] * dy) + 0.004 * field(233, 3, 60, 1.4) - 0.020 * joint; pad = ss(0.1, 1.5, field(234, 3, 90, 1.1) + 1.3 * joint); fuzz = field(235, 120, 700, 0.1)
    c = tone(c, "#7b7d63", 0.95); green = lin("#66722f") * np.exp(0.22 * fuzz + 0.22 * field(236, 6, 80, 0.8))[..., None]; c = mix(c * (1 - 0.30 * joint)[..., None], green, (pad * 0.82)[..., None]); big = big + pad * (0.007 + 0.0012 * fuzz); return out("moss", c, big, (sx * (1 - 0.7 * pad), sy * (1 - 0.7 * pad)), 0.95, np.clip(deep(big, 3.0, (0.012, 0.05), (45.0, 15.0)), 0, 1), 0.85, 0.40)


def sand():
    m = 3.0; g = rng(241).standard_normal((W, W), F); f = sfft.rfft2(g, workers=3); k = np.sqrt(_K2); ang = np.arctan2(_ky, _kx + 1e-9); a = np.exp(-((k - 25) / 5.0) ** 2) * (np.exp(-((ang - 1.15) / 0.30) ** 2) + np.exp(-((ang + math.pi - 1.15) / 0.30) ** 2)); w = sfft.irfft2(f * a, s=(W, W), workers=3); w = (w / w.std()).astype(F)
    sharp = np.tanh(w * 0.9) + 0.25 * w; amp = 0.35 + 0.65 * ss(-1.0, 1.0, field(242, 1.2, 5, 1.2)); h = 0.0040 * sharp * amp + 0.006 * field(243, 1, 7, 1.8) + 0.00035 * field(244, 150, 900, 0.0); c = lin("#dcc79f") * (1 + 0.075 * field(245, 200, 1000, 0.0) + 0.04 * field(246, 2, 20) + 0.045 * sharp * amp)[..., None]; dark = ss(2.0, 3.2, field(247, 200, 900, 0.0)); c = mix(c, lin("#7d6a4e") * np.ones(3, F), dark[..., None] * 0.75)
    r = rng(248); n = 210; who, dx, dy, _ = cells(249, 15, 15, m, 0.95); size = np.where(r.random(225) < 0.30, r.uniform(0.004, 0.013, 225), 0)[who]; t = r.random(225)[who] * TAU; ex, ey = np.cos(t) * dx + np.sin(t) * dy, -np.sin(t) * dx + np.cos(t) * dy; d = np.sqrt(ex ** 2 + (ey * r.uniform(1.0, 1.9, 225)[who]) ** 2) / np.maximum(size, 1e-5); on = (1 - ss(0.86, 1.0, d)) * (size > 0)
    pal = palette(r, 225, ["#efe6d6", "#e6cdb6", "#d8b7a0", "#a89c8c", "#f2ece0", "#8d8579"], 0.08); rib = 1 + 0.10 * np.sin(np.arctan2(ey, ex + size * 0.8) * 26); c = mix(c, pal[who] * rib[..., None], on[..., None]); h = h + on * size * 0.36 * np.sqrt(np.clip(1 - d * d, 0, 1)); return out("sand", c, h, None, 0.95, deep(h, m, (0.03,), (55.0,)), 1.0, 0.22)


def grass():
    r = rng(251); m = 3.0; n = 120000; tall = field(252, 4, 20, 0.8); x, y = r.random(n), r.random(n); lush = pick(tall, x, y); keep = r.random(n) < 0.86 + 0.10 * lush; x, y, lush = x[keep], y[keep], lush[keep]; n = len(x); lay = 0.9 + 0.5 * pick(field(253, 1, 5, 1.4), x, y); long = r.uniform(0.035, 0.105, n) * (1 + 0.18 * lush); z = r.random(n)
    H, who, S, T = strokes(x, y, lay + r.normal(0, 1.35, n), long / m, r.uniform(0.0026, 0.0058, n) / m, 0.002 + 0.008 * z, 0.018 + 0.030 * z, r.normal(0, 0.9, n), 2, 0.0008)
    pal = palette(r, n, ["#617531", "#6e843a", "#7b8f46", "#556830", "#8a954c", "#a29a5c", "#bba873", "#4e602c"], 0.16, [6, 6, 5, 5, 3.5, 2.2, 1.6, 4]); c = pal[who] * (0.62 + 0.55 * T)[..., None] * (1 + 0.08 * S)[..., None]; earth = lin("#5d4a33") * (1 + 0.16 * field(254, 40, 500, 0.4))[..., None]; bare = who < 0; c = np.where(bare[..., None], earth, c); H = np.where(bare, 0.001 * field(255, 30, 400, 0.7), H)
    k = 260; fx, fy = r.random(k), r.random(k); far = np.minimum.reduce([np.full((W, W), 9.0, F)] ) ; who2, dx, dy, _ = cells(256, 20, 20, m, 0.95); has = (r.random(400) < 0.13)[who2]; d = np.sqrt(dx * dx + dy * dy); pet = (np.cos(np.arctan2(dy, dx) * 5 + who2) * 0.18 + 0.82) * 0.0085; on = (d < pet) & has; fc = palette(r, 400, ["#efe9dc", "#f0d44c", "#e9e2f0", "#d98cb0"], 0.05); c = np.where(on[..., None], fc[who2], c); c = np.where(((d < 0.0025) & has)[..., None], lin("#e0a92c"), c); H = np.where(on, 0.046, H)
    H = H.astype(F); return out("grass", c, blur(H, 1.0), None, 0.90, deep(H, m, (0.012, 0.05), (22.0, 12.0)), 0.42, 0.62)


def forest():
    d = ENV + "forrest_ground_03_2k_jpg/forrest_ground_03_"; base = photo(d + "diff_2k.jpg"); sx, sy = slopes(photo(d + "nor_2k.jpg", kind="data")); base = tone(even(base, 200, 0.7, 0.4), "#6a5240", 1.0); r = rng(261); m = 3.0
    n1, n2, n3 = 2600, 900, 5; x = r.random(n1 + n2 + n3); y = r.random(n1 + n2 + n3); size = np.concatenate([r.uniform(0.045, 0.15, n1), r.uniform(0.06, 0.30, n2), r.uniform(0.9, 1.7, n3)]); wide = np.concatenate([size[:n1] * r.uniform(0.26, 0.46, n1), r.uniform(0.003, 0.008, n2), r.uniform(0.022, 0.05, n3)]); z = r.random(n1 + n2 + n3); curl = np.concatenate([r.uniform(0.0005, 0.006, n1), wide[n1:] * 0.45]); z0 = np.concatenate([0.004 + 0.018 * z[:n1], 0.010 + 0.016 * z[n1:n1 + n2], np.full(n3, -0.010)]); z1 = np.concatenate([z0[:n1] + r.uniform(-0.004, 0.010, n1), z0[n1:n1 + n2] + r.normal(0, 0.005, n2), np.full(n3, -0.012)])
    sh = np.concatenate([np.ones(n1), np.full(n2, 0), np.zeros(n3)]); H, who, S, T = strokes(x, y, r.random(n1 + n2 + n3) * TAU, size / m, wide / m, z0, z1, np.concatenate([r.normal(0, 0.5, n1), r.normal(0, 0.35, n2), r.normal(0, 0.9, n3)]), sh, curl)
    pal = np.concatenate([palette(r, n1, ["#73573b", "#856843", "#5f4731", "#8f764c", "#6d5d3d", "#523f2d", "#74673d", "#7b5239"], 0.20), palette(r, n2, ["#6b5441", "#7d6650", "#54422f"], 0.12), palette(r, n3, ["#6d5a47"], 0.05)]); rib = np.exp(-(S / 0.07) ** 2); vein = 0.5 + 0.5 * np.cos((T * 26 - np.abs(S) * 6) * TAU / 2); leaf = who < n1; c = pal[who] * np.where(leaf, 1 + 0.18 * rib - 0.09 * vein * (np.abs(S) > 0.1), 1 + 0.10 * field(262, 60, 500, 0.4, (3, 3)))[..., None]; on = (who >= 0) & (H > 0.0015 * field(263, 4, 60, 1.0) + 0.0015); c = np.where(on[..., None], c, base); g = field(264, 2, 24, 1.0); c = c * (1 + 0.10 * g)[..., None]
    gr = ss(1.5, 2.6, field(265, 4, 60, 0.9)); c = mix(c, lin("#5e6a2e") * np.ones(3, F), gr[..., None] * 0.45); H = np.where(on, np.maximum(H, 0) * 0.6, 0.0006 * field(263, 4, 60, 1.0)).astype(F); k = np.where(on, 0.15, 1.0).astype(F); return out("forest", c, blur(H, 0.9), (sx * k, sy * k), 0.90, deep(H, m, (0.012, 0.05), (30.0, 12.0)), 0.7, 0.55)


def road():
    m = 4.0; who, dx, dy, e = cells(271, 330, 330, m, 0.9); r = rng(272); n = 330 * 330; ab = np.where(r.random(n) < 0.62, r.normal(0, 1, n), -0.4)[who]; stone = ss(0.0004, 0.0022, e); worn = field(273, 1.2, 9, 1.1); h = 0.0011 * stone * (0.7 + 0.3 * np.tanh(ab)) + 0.0045 * field(274, 1, 14, 1.7)
    c = lin("#6f6b65") * (1 + 0.15 * ab * stone + 0.05 * field(275, 200, 900, 0.0) + 0.07 * worn)[..., None]; c = c * (0.80 + 0.20 * stone)[..., None]
    # mended here and there, with a darker mix and a lip round it
    px = [(0.23, 0.70, 0.155, 0.105, 0.04), (0.71, 0.27, 0.115, 0.185, -0.07), (0.60, 0.80, 0.075, 0.06, 0.10)]; edge = field(276, 3, 20, 1.3) * 0.0011
    for u, v, a, b, t in px:
        x, y = (U - u + 0.5) % 1 - 0.5, (V - v + 0.5) % 1 - 0.5; x, y = math.cos(t) * x + math.sin(t) * y, -math.sin(t) * x + math.cos(t) * y; q = np.maximum(np.abs(x) - a, np.abs(y) - b) + edge; on = 1 - ss(-0.0012, 0.0012, q); lip = np.exp(-(q / 0.0022) ** 2); c = mix(c, c * np.array([0.70, 0.71, 0.74], F), on[..., None] * 0.9); h = h + on * 0.0030; c = c * (1 - 0.42 * lip)[..., None]; h = h - lip * 0.0025
    cr = crack_lines(277, 5, 5, m, 0.0055, 0.15, 0.09); fine = crack_lines(278, 22, 22, m, 0.0034, 1.7, 0.03); q = np.clip(cr + fine, 0, 1); h = h - 0.006 * q; c = c * (1 - 0.58 * q)[..., None]; sand_ = ss(0.2, 3.4, field(279, 1.5, 14, 1.0) + 0.5 * q - 0.8 * stone + 0.35 * field(281, 60, 500, 0.3)); c = mix(c, lin("#a89a80") * (1 + 0.08 * field(280, 200, 900, 0.0))[..., None], sand_[..., None] * 0.55); return out("road", c, h, None, 0.92, deep(h, m, (0.006, 0.03), (190.0, 40.0)), 0.9, 0.30)


def azulejo():
    """Our own tiles: a wave that curls in each corner of a star. Six by six, 20 cm each."""
    m = 1.2; n = 6; r = rng(281); u, v = U * n, V * n; i, j = np.floor(u).astype(int) % n, np.floor(v).astype(int) % n; f, g = u - np.floor(u), v - np.floor(v); k = j * n + i; wob = 0.004; f2, g2 = f + field(282, 10, 120, 1.0) * wob, g + field(283, 10, 120, 1.0) * wob; x, y = f2 * 2 - 1, g2 * 2 - 1; rad = np.sqrt(x * x + y * y); a = np.arctan2(y, x)
    ink = np.zeros((W, W), F); pen = lambda q, w: 1 - ss(w * 0.72, w * 1.05, np.abs(q))
    # corner quarter circles meet over four tiles as rings; in them a curling wave
    cx, cy = 1 - np.abs(x), 1 - np.abs(y); cr = np.sqrt(cx * cx + cy * cy); ink = np.maximum(ink, pen(cr - 0.62, 0.045)); ink = np.maximum(ink, pen(cr - 0.50, 0.018)); ca = np.arctan2(cy, cx) / (math.pi / 2); lobes = 0.30 + 0.085 * np.cos(ca * TAU * 1.5 * 2); ink = np.maximum(ink, (1 - ss(lobes - 0.015, lobes + 0.015, cr)) * ss(0.115, 0.145, cr)); 
    star = 0.36 + 0.15 * np.cos(a * 4); ink = np.maximum(ink, pen(rad - star, 0.030)); petal = 0.20 + 0.10 * np.cos(a * 4 + math.pi); ink = np.maximum(ink, 1 - ss(petal - 0.015, petal + 0.015, rad)); ink = ink * (1 - (1 - ss(0.055, 0.075, rad)))
    side = np.maximum(np.abs(x), np.abs(y)); ink = np.maximum(ink, pen(side - 0.945, 0.016) * (cr > 0.66)); drop = np.minimum(np.sqrt((np.abs(x) - 0.76) ** 2 * 2.2 + (y * 3.2) ** 2), np.sqrt((np.abs(y) - 0.76) ** 2 * 2.2 + (x * 3.2) ** 2)); ink = np.maximum(ink, 1 - ss(0.17, 0.20, drop))
    wash_ = 0.80 + 0.20 * ss(-1.2, 1.2, field(284, 8, 140, 0.8)) + 0.08 * r.normal(0, 1, n * n)[k]; blue = mix(lin("#2c5f9e"), lin("#174079"), ss(-1, 1, field(285, 6, 90, 0.8))[..., None]); pale = lin("#e9ece8") * (1 + 0.012 * field(286, 2, 30) + 0.022 * r.normal(0, 1, n * n)[k])[..., None]; c = mix(pale, blue, np.clip(blur(ink, 1.2) * wash_, 0, 1)[..., None])
    e = np.minimum(np.minimum(f, 1 - f), np.minimum(g, 1 - g)) * 0.2 - 0.0016 + 0.0004 * field(287, 40, 300, 0.7); nick = ss(2.2, 2.9, field(288, 20, 200, 0.7)) * (1 - ss(0.002, 0.016, e)); on = ss(-0.0005, 0.0005, e); t = r.normal(0, 0.012, (36, 2)); h = on * (0.0032 - 0.0016 * (1 - ss(0, 0.0045, e)) ** 2 + (t[k, 0] * (f - 0.5) + t[k, 1] * (g - 0.5)) * 0.2 + 0.00016 * field(289, 5, 40, 1.2) - 0.0014 * nick); crz = crack_lines(290, 60, 60, m, 0.0005, 0.9, 0.004) * on
    c = c * (1 - 0.22 * crz)[..., None]; c = mix(c, lin("#c9a98a") * np.ones(3, F), nick[..., None] * 0.9); c = mix(lin("#a79f90") * (1 + 0.08 * field(291, 60, 600, 0.3))[..., None], c, on[..., None]); return out("azulejo", c, h, None, mix(0.90, 0.16 + 0.05 * ss(0, 2, field(292, 3, 60)) + 0.6 * nick, on), shade=0.25)


def bark():
    d = ENV + "bark_brown_02_2k_jpg/bark_brown_02_"; c = photo(d + "diff_2k.jpg"); sx, sy = slopes(photo(d + "nor_2k.jpg", kind="data")); ao = photo(d + "ao_2k.jpg", kind="data").mean(2); rough = photo(d + "rough_2k.jpg", kind="data").mean(2)
    c, sx, sy, ao, rough = heal([c, sx, sy, ao, rough], [(0.83, 0.53, 0.12), (0.64, 0.41, 0.11), (0.17, 0.58, 0.08), (0.08, 0.25, 0.10), (0.18, 0.46, 0.06), (0.47, 0.24, 0.07), (0.78, 0.30, 0.10)], (0.45, 0.37)); c = even(c, 90, 0.85, 0.9)
    c = tone(c, "#7d6650", 1.0); g = ss(0.8, 2.4, field(301, 2, 30, 1.0)); c = mix(c, c * np.array([0.92, 1.06, 0.72], F), g[..., None] * 0.55); return out("bark", c, None, (sx, sy), 0.80 + 0.15 * rough, np.clip(ao ** 1.2 * 0.62, 0, 1), 1.0, 0.45)


MAKERS = dict(plaster=plaster, plaster_worn=plaster_worn, stone_wall=stone_wall, cobble=cobble, flag=flag, concrete=concrete, planks=planks, painted=painted, timber=timber, thatch=thatch, rooftile=rooftile, tin=tin, metal=metal, cloth=cloth, rope=rope, rock=rock, moss=moss,
              sand=sand, grass=grass, forest=forest, road=road, azulejo=azulejo, bark=bark, brick=brick, floor=floor)


def half(a):
    """Twice as fine to as it is kept."""
    return (a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) / 4


def save(name, s):
    os.makedirs(os.path.join(OUT, "full"), exist_ok=True); c = half(s["c"]); sx, sy = half(s["sx"]), half(s["sy"]); rough, cav = half(s["rough"]), half(s["cav"])
    pic = Image.fromarray(np.round(srgb(c) * 255).astype(np.uint8)); l = 1 / np.sqrt(1 + sx * sx + sy * sy); nx, ny = sx * l, sy * l
    n8 = np.stack([nx * 127.5 + 127.5, ny * 127.5 + 127.5, l * 127.5 + 127.5], -1); r8 = np.stack([nx * 127.5 + 127.5, ny * 127.5 + 127.5, rough * 255, cav * 255], -1)
    put = lambda im, path, **k: (im.save(path + ".new", **k), os.replace(path + ".new", path))   # whole at every moment
    put(pic, os.path.join(OUT, f"{name}.jpg"), format="JPEG", quality=93, subsampling=0); put(Image.fromarray(np.clip(np.round(n8), 0, 255).astype(np.uint8)), os.path.join(OUT, f"{name}_n.png"), format="PNG", compress_level=3)
    put(pic, os.path.join(OUT, "full", f"{name}_c.png"), format="PNG", compress_level=3); put(Image.fromarray(np.clip(np.round(r8), 0, 255).astype(np.uint8), "RGBA"), os.path.join(OUT, "full", f"{name}_r.png"), format="PNG", compress_level=3)
    a = c.mean((0, 1)); print(f"{name}: mean {a[0]:.3f} {a[1]:.3f} {a[2]:.3f}, darkest {np.percentile(c, 0.5):.3f}, brightest {np.percentile(c, 99.5):.3f}, leans {np.sqrt((sx**2+sy**2).mean()):.2f}, rough {rough.mean():.2f}, depth {cav.mean():.2f}", flush=True)


def layers(names):
    import time
    for name in names or list(MAKERS):
        t = time.time(); save(name, MAKERS[name]()); print(f"  {time.time() - t:.1f} s", flush=True)


def squeeze(im, most, **k):
    """As good as fits in `most` bytes, near enough: a point of quality is some four per cent of them."""
    import io
    q, best = 50, None
    for _ in range(3):
        b = io.BytesIO(); im.save(b, "AVIF", quality=q, speed=7, **k); b = b.getvalue()
        if best is None or len(b) <= most * 1.04 and (len(best[0]) > most * 1.04 or q > best[1]) or len(best[0]) > most * 1.04 and len(b) < len(best[0]): best = (b, q)
        want = int(np.clip(round(q + math.log(most / len(b)) / 0.040), 16, 76))
        if want == q or 0.93 * most < len(b) <= most * 1.04: break
        q = want
    return best


def lifted(r):
    """
    The depth in the upper half of alpha. Safari lays a picture out of a file on a canvas, which holds colours times their
    alpha: where that is little, the slopes and the roughness beside it are gone, and the joint between two stones glitters.
    From half of it on nothing is lost. The shaders take it down again (RELIEF_GLSL in render/surfaces.ts).
    """
    r = r.copy(); r[..., 3] = 128 + (r[..., 3] >> 1); return r


def pack():
    """
    One file a size: "DYS1", the length of what follows, a head in JSON, and pictures. A picture's first row is v = 0, so
    a graphics card reads it the way the models mean it. Relief: slope x, slope y, roughness, and depth as its alpha (`lifted`).
    What is cut out (leaves, signs, nets) is a picture by itself: the game fetches that one before anybody is let in.
    """
    import json
    from concurrent.futures import ThreadPoolExecutor
    out = os.path.join(REPO, "public", "dyning"); names = list(MAKERS)

    # what has not changed since the last time is kept beside the layers: squeezing them is slow
    kept = os.path.join(OUT, "packed"); os.makedirs(kept, exist_ok=True)

    def one(args):
        name, n, a, b = args; old = os.path.join(kept, f"{name}-{n}.v3.npz"); src = [os.path.join(OUT, "full", f"{name}_{q}.png") for q in "cr"]
        # straws, bricks and setts lean every way at once: their relief needs more than plaster's
        b = b * 1.42 if name in ("cobble", "brick", "grass", "forest", "thatch", "plaster_worn", "stone_wall") else b
        z = np.load(old) if os.path.exists(old) and os.path.getmtime(old) > max(map(os.path.getmtime, src)) else None
        if z is not None and ("most" not in z and b < 1.2 * len(z["L"]) or "most" in z and abs(float(z["most"]) - b) < 1):
            return name, z["C"].tobytes(), z["L"].tobytes(), z["mean"].tolist(), float(z["rough"]), int(z["q"][0]), int(z["q"][1])
        c = np.asarray(Image.open(os.path.join(OUT, "full", f"{name}_c.png")).convert("RGB"))[::-1]; r = np.asarray(Image.open(os.path.join(OUT, "full", f"{name}_r.png")))[::-1]
        mean = unsrgb(c / 255.0).mean((0, 1)); rough = float(r[..., 2].mean() / 255)
        if n < N:
            box = lambda q: (q[0::2, 0::2] + q[1::2, 0::2] + q[0::2, 1::2] + q[1::2, 1::2]) / 4
            c = np.round(srgb(box(unsrgb(c / 255.0))) * 255).astype(np.uint8); f = box(r.astype(F)); x, y = f[..., 0] / 127.5 - 1, f[..., 1] / 127.5 - 1
            # what leans every way at once below a pixel is rough
            r2 = (r[..., 0] / 127.5 - 1) ** 2 + (r[..., 1] / 127.5 - 1) ** 2; lost = np.maximum(box(r2.astype(F)) - x * x - y * y, 0); f[..., 2] = 255 * np.sqrt(np.clip((f[..., 2] / 255) ** 2 + 0.5 * lost, 0, 1)); r = np.clip(np.round(f), 0, 255).astype(np.uint8)
        C, qc = squeeze(Image.fromarray(c.copy()), a); L, qr = squeeze(Image.fromarray(lifted(r), "RGBA"), b, subsampling="4:4:4"); mean = [round(float(v), 4) for v in mean]
        with open(old + ".new", "wb") as f: np.savez(f, C=np.frombuffer(C, np.uint8), L=np.frombuffer(L, np.uint8), mean=mean, rough=round(rough, 3), q=[qc, qr], most=b)
        os.replace(old + ".new", old); return name, C, L, mean, round(rough, 3), qc, qr

    for n, a, b, cut, most in ((1024, 118_000, 142_000, 2048, 560_000), (512, 34_000, 40_000, 1024, 190_000)):
        with ThreadPoolExecutor(3) as pool: got = list(pool.map(one, [(k, n, a, b) for k in names]))
        blobs, at = [], 0
        def put(b):
            nonlocal at
            blobs.append(b); at += len(b); return [at - len(b), len(b)]
        head = dict(v=1, size=n, layers=[dict(name=k, repeat=SIZE[k], mean=m, rough=q, colour=put(C), relief=put(L)) for k, C, L, m, q, _, _ in got])
        im = Image.open(os.path.join(OUT, "cut.png")).convert("RGBA").transpose(Image.FLIP_TOP_BOTTOM)
        high = cut * im.size[1] // im.size[0]
        if im.size[0] != cut: im = im.resize((cut, high), Image.BOX)
        A, q = squeeze(im, most, subsampling="4:4:4"); j = json.dumps(head, separators=(",", ":")).encode(); path = os.path.join(out, f"surfaces-{n}.v3.bin"); alone = os.path.join(out, f"cut-{cut}.v1.avif")
        with open(alone + ".new", "wb") as f: f.write(A)
        os.replace(alone + ".new", alone)
        # for browsers that do not know AVIF: one size is enough
        if cut == 1024: im.save(alone[:-4] + "webp", "WEBP", quality=80, method=6, alpha_quality=90, exact=True)
        with open(path + ".new", "wb") as f: f.write(b"DYS1" + len(j).to_bytes(4, "little") + j + b"".join(blobs))
        os.replace(path + ".new", path); print(f"{os.path.basename(path)}: {(8 + len(j) + at) / 1e6:.2f} MB; colours at", " ".join(f"{k}:{c}/{r}" for k, _, _, _, _, c, r in got), "cut", q, len(A), flush=True)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "layers"
    if what == "layers":
        layers(sys.argv[2:])
    elif what == "pack":
        pack()
    else:
        sys.exit(__doc__)
