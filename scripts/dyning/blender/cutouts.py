"""
Surferdude: the picture everything thin is cut out of. Bougainvillea,
creepers and ferns, nets and paper lanterns, and all that is written on the
island: signs, street names, posters.

    python scripts/dyning/blender/cutouts.py        (surfaces.py has to have made its layers first)

writes $DYNING_LAYERS/cut.png (colour with alpha, 2048 wide and 2560 high)
and cut.json (where each thing lies in it and how big it is in the world), and
copies that table into kit.py as CUT. A place in it is told in widths of the
picture from the lower edge of its first square: what came later lies under
that, below 0 (render/land.ts and look.py know). What has a place keeps it, or
every house that wears it would have to be built again. Nothing here is anybody's: the plants are drawn leaf by
leaf, and the letters are a sign painter's one-stroke capitals of our own
(GLYPHS), laid on with a flat brush.
"""
import json
import math
import os
import re

from surfaces import HERE, OUT, TAU, lin, rng, srgb, ss, unsrgb

import numpy as np
from numba import njit
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SIDE = 2048
HIGH = 2560
FINE = 2        # drawn so many times finer than it is kept
F = np.float32

# name: (pixels wide, pixels high, metres wide, metres high)
THINGS = {
    "bougain_a": (376, 376, 1.4, 1.4), "bougain_b": (376, 376, 1.4, 1.4), "bougain_c": (376, 376, 1.4, 1.4),
    "leaves_a": (340, 340, 1.2, 1.2), "leaves_b": (340, 340, 1.2, 1.2),
    "creeper": (290, 464, 1.0, 1.6), "moss_hang": (168, 336, 0.6, 1.2), "fern": (350, 280, 1.0, 0.8),
    "palm_leaf": (208, 654, 0.9, 2.83), "big_leaf": (176, 480, 0.55, 1.5),
    "grass_a": (256, 192, 0.7, 0.525), "grass_b": (256, 224, 0.7, 0.61), "flowers_a": (240, 240, 0.6, 0.6), "flowers_b": (240, 240, 0.6, 0.6),
    "net": (352, 352, 2.0, 2.0), "net_fish": (280, 280, 1.0, 1.0), "chain_link": (280, 280, 1.0, 1.0),
    "lanterns": (640, 168, 2.4, 0.63), "bunting": (768, 100, 3.2, 0.417),
    "sign_bradgarden": (1024, 256, 3.6, 0.9), "sign_glass": (448, 168, 1.6, 0.6), "sign_fisk": (400, 168, 1.43, 0.6), "sign_bageri": (512, 168, 1.83, 0.6), "sign_tvatt": (448, 168, 1.6, 0.6),
    "sign_hotell": (784, 152, 3.1, 0.6), "sign_radio": (640, 154, 2.5, 0.6), "sign_oppet": (192, 116, 0.5, 0.302), "sign_stangt": (192, 116, 0.5, 0.302), "sign_hyr": (512, 160, 1.6, 0.5), "sign_lugn": (512, 144, 1.6, 0.45),
    "street_storgatan": (256, 80, 0.72, 0.225), "street_trappgrand": (256, 80, 0.72, 0.225), "street_klockgatan": (256, 80, 0.72, 0.225), "street_skolgatan": (256, 80, 0.72, 0.225), "street_kajen": (256, 80, 0.72, 0.225),
    "sign_krukor": (400, 134, 1.5, 0.5), "sign_skradd": (480, 126, 1.9, 0.5), "sign_skola": (336, 96, 1.4, 0.4), "sign_badet": (416, 208, 1.6, 0.8), "sign_hopp": (280, 112, 1.0, 0.4), "sign_ring": (200, 100, 0.6, 0.3), "mural_sill": (540, 288, 3.0, 1.6), "lemon_a": (256, 256, 0.9, 0.9),
    "sign_tradtopp": (400, 90, 1.6, 0.36), "sign_akvedukt": (376, 90, 1.5, 0.36), "sign_duschen": (300, 90, 1.2, 0.36), "sign_kok": (286, 130, 1.1, 0.5), "sign_bibliotek": (312, 117, 1.2, 0.45), "sign_entaget": (224, 84, 0.8, 0.3), "sign_djup": (308, 112, 1.1, 0.4), "sign_verkstad": (312, 117, 1.2, 0.45),
    "poster_mormor": (244, 344, 0.5, 0.705), "poster_sill": (244, 344, 0.5, 0.705), "poster_dans": (244, 344, 0.5, 0.705), "poster_radio": (244, 344, 0.5, 0.705), "poster_glass": (244, 344, 0.5, 0.705), "poster_katt": (244, 344, 0.5, 0.705),
}


# ---------------------------------------------------------------------- leaves, laid one on the other

@njit(cache=True, fastmath=True)
def _lay(H, who, S, T, X, x, y, ang, long, wide, z0, z1, bend, shape, crown, first):
    """In pixels, y downwards. shape: 0 ribbon, 1 leaf, 2 blade, 3 bract, 4 round, 5 ivy."""
    hh, ww = H.shape
    for k in range(len(x)):
        steps = min(1 + int(abs(bend[k]) * 8), 10); px = x[k]; py = y[k]; a = ang[k]; l = long[k] / steps
        for s in range(steps):
            dx = np.cos(a); dy = np.sin(a); qx = px + dx * l; qy = py + dy * l; r = wide[k] * 0.5
            x0 = max(0, int(np.floor(min(px, qx) - r))); x1 = min(ww - 1, int(np.ceil(max(px, qx) + r))); y0 = max(0, int(np.floor(min(py, qy) - r))); y1 = min(hh - 1, int(np.ceil(max(py, qy) + r)))
            for j in range(y0, y1 + 1):
                for i in range(x0, x1 + 1):
                    ex = i + 0.5 - px; ey = j + 0.5 - py; t = (ex * dx + ey * dy) / l
                    if t < -0.02 or t > 1.02:
                        continue
                    tt = min(1.0, max(0.0, (s + t) / steps)); c = -ex * dy + ey * dx; q = shape[k]
                    if q == 1:
                        half = r * (np.sin(3.14159 * tt ** 0.78) ** 0.8 + 0.015)
                    elif q == 2:
                        half = r * (1.0 - 0.93 * tt ** 2.0)
                    elif q == 3:
                        half = r * np.sin(3.14159 * min(1.0, tt ** 0.62 + 0.03)) ** 0.62
                    elif q == 4:
                        half = r * np.sqrt(max(0.0, 1.0 - (2.0 * tt - 1.0) ** 2))
                    elif q == 5:
                        half = r * (0.98 - 0.30 * np.cos(tt * 12.5) * (1.0 - tt) - 0.98 * tt ** 1.7) * min(1.0, tt * 9.0 + 0.25)
                    else:
                        half = r
                    if abs(c) > half or half <= 0.0:
                        continue
                    v = c / half; z = z0[k] + (z1[k] - z0[k]) * tt + crown[k] * (1.0 - v * v)
                    if z > H[j, i]:
                        H[j, i] = z; who[j, i] = first + k; S[j, i] = v; T[j, i] = tt; X[j, i] = shape[k]
            px = qx; py = qy; a += bend[k] / steps


class Card:
    """Something drawn of many leaves, FINE times as fine as it is kept."""

    def __init__(self, name):
        w, h, self.wide, self.high = THINGS[name]; self.w, self.h = w * FINE, h * FINE; self.k = self.w / self.wide     # pixels a metre
        z = (self.h, self.w); self.H = np.full(z, -1e9, F); self.who = np.full(z, -1, np.int32); self.S = np.zeros(z, F); self.T = np.zeros(z, F); self.X = np.zeros(z, np.int8); self.colours = []; self.n = 0

    def lay(self, x, y, ang, long, wide, z, colour, dz=0.0, bend=0.0, shape=1, crown=0.004):
        """x to the right from the left edge and y up from the lower edge, m; ang from +x towards up, radians."""
        x = np.atleast_1d(np.asarray(x, float)); n = len(x); f = lambda q: np.broadcast_to(np.asarray(q, float), (n,)).copy(); k = self.k
        if n:
            _lay(self.H, self.who, self.S, self.T, self.X, f(x) * k, self.h - f(y) * k, -f(ang), f(long) * k, f(wide) * k, f(z), f(z) + f(dz), -f(bend), np.broadcast_to(np.asarray(shape, np.int64), (n,)).copy(), f(crown), self.n)
            self.colours.append(np.broadcast_to(np.asarray(colour, F), (n, 3)).copy()); self.n += n
        return self

    def done(self, vein=0.10, deep=0.02, dark=0.45):
        """Colour with straight alpha, at the size it is kept."""
        from scipy.ndimage import gaussian_filter
        on = self.who >= 0; pal = np.concatenate(self.colours); c = pal[np.maximum(self.who, 0)]; S, T = self.S, self.T; leafy = (self.X == 1) | (self.X == 5)
        rib = np.exp(-(S / 0.10) ** 2) * (1 - T * 0.6); side = 0.5 + 0.5 * np.cos((T * 9 - np.abs(S) * 2.6) * TAU); k = 1 + leafy * (vein * 1.6 * rib - vein * 0.8 * side * np.abs(S)) + 0.10 * S * (self.X != 0)      # one half of a leaf turns more to the light
        k = np.where(self.X == 3, 1 + 0.16 * (T - 0.5) - 0.14 * np.exp(-(S / 0.12) ** 2) + 0.07 * np.cos(S * 9), k); H = np.where(on, self.H, 0); w = gaussian_filter(on.astype(F), 9); near = gaussian_filter(H.astype(F), 9) / np.maximum(w, 1e-3); k = k * (1 - dark * ss(0.0, 1.0, (near - self.H) / deep) * on)
        c = np.clip(c * k[..., None], 0, 0.9) * on[..., None]; a = on.astype(F); s = (self.h // FINE, FINE, self.w // FINE, FINE); A = a.reshape(s).mean((1, 3)); C = c.reshape(s + (3,)).mean((1, 3)) / np.maximum(A, 1e-3)[..., None]
        return C, A


def tones(r, n, colours, spread=0.10, hue=0.03):
    P = np.stack([lin(c) for c in colours]); return P[r.integers(0, len(P), n)] * np.exp(r.normal(0, spread, (n, 1))) * np.exp(r.normal(0, hue, (n, 3)))


GREENS = ["#4f7a2f", "#5d8a37", "#6f9a42", "#446b2c", "#7ca64c", "#3b5f28"]


def twig(r, x, y, a, long, wander=0.35, step=0.02):
    """A thin branch: its points and which way it goes at each."""
    n = max(2, int(long / step)); turn = np.cumsum(r.normal(0, wander / math.sqrt(n), n)) + np.linspace(0, r.normal(0, wander), n); aa = a + turn; px = x + np.concatenate([[0], np.cumsum(np.cos(aa) * step)])[:-1]; py = y + np.concatenate([[0], np.cumsum(np.sin(aa) * step)])[:-1]; return px, py, aa


def bougain(name, seed, bracts, heart):
    c = Card(name); r = rng(seed); W, H = c.wide, c.high
    for i in range(64):
        a = r.uniform(0, TAU); d = r.uniform(0, 0.20); x, y = W / 2 + math.cos(a) * d, H / 2 + math.sin(a) * d; long = min(0.62, abs(r.normal(0.36, 0.13)) + 0.08); b = a + r.normal(0, 0.45); px, py, aa = twig(r, x, y, b, long, 0.5); n = len(px); z = 0.05 * r.random() + np.linspace(0, 0.03, n)
        c.lay(px, py, aa, 0.024, 0.0045, z, lin("#6f5a40"), shape=0, crown=0.001); m = max(1, n)
        for s in (-1, 1):
            j = r.integers(0, n, m); c.lay(px[j] , py[j], aa[j] + s * r.uniform(0.5, 1.3, m), r.uniform(0.035, 0.068, m), r.uniform(0.022, 0.036, m), z[j] + r.uniform(-0.01, 0.012, m), tones(r, m, GREENS), dz=r.normal(0, 0.008, m), bend=r.normal(0, 0.3, m), shape=1)
        far = np.nonzero(np.arange(n) > n * 0.30)[0]; m = int(len(far) * 2.4)
        if not m:
            continue
        j = r.choice(far, m); jx, jy = px[j] + r.normal(0, 0.020, m), py[j] + r.normal(0, 0.020, m); q0 = r.uniform(0, TAU, m); t = tones(r, m, bracts, 0.10, 0.035); zz = z[j] + 0.012 + r.uniform(0, 0.025, m)
        for q in range(3):
            c.lay(jx, jy, q0 + q * TAU / 3 + r.normal(0, 0.2, m), r.uniform(0.026, 0.037, m), r.uniform(0.022, 0.031, m), zz + 0.003 * q, t * r.uniform(0.86, 1.1, (m, 1)), dz=0.006, shape=3, crown=0.003)
        k = r.random(m) < 0.55; c.lay(jx[k] - 0.003, jy[k], 0.0, 0.0065, 0.0065, zz[k] + 0.02, lin(heart), shape=4)
    return c.done(deep=0.030, dark=0.55)


def leaves(name, seed, n, long, wide, droop, spread):
    """A spray on a twig that comes in at the middle of the lower edge. Near white: the tint makes it the tree's."""
    c = Card(name); r = rng(seed); px, py, aa = twig(r, c.wide / 2, 0.0, math.pi / 2, 0.92, 0.35, 0.02); m = len(px); c.lay(px, py, aa, 0.026, np.linspace(0.016, 0.005, m), np.linspace(0.02, 0.05, m), lin("#a89a7c"), shape=0)
    pale = ["#dfeac0", "#cfe0ac", "#e9f0cf", "#c3d69c"]
    for i in range(n):
        f = (i + 0.7) / n; j = min(m - 1, int((0.10 + 0.88 * f) * (m - 1))); s = 1 if i % 2 else -1; a = aa[j] + s * (spread * (1 - 0.55 * f) + r.normal(0, 0.12)); l = long * r.uniform(0.8, 1.12) * (1 - 0.30 * f ** 2); q = 0.05
        c.lay(px[j], py[j], a, q, 0.007, 0.03 + 0.03 * f, lin("#b9ab88"), shape=0); c.lay(px[j] + math.cos(a) * q, py[j] + math.sin(a) * q, a, l, wide * r.uniform(0.85, 1.12), 0.03 + 0.04 * r.random(), tones(r, 1, pale, 0.07), bend=-s * droop * r.uniform(0.6, 1.3) * (1 if math.cos(a) * s < 0 else 1), shape=1, crown=0.010)
    c.lay(px[-1], py[-1], aa[-1], long * 0.8, wide * 0.8, 0.08, tones(r, 1, pale, 0.07), shape=1, crown=0.01); return c.done(vein=0.14, deep=0.05, dark=0.35)


def creeper():
    """Strands that begin where each found something to hold on to. With all of them on one line the card was a green carpet, cut straight."""
    c = Card("creeper"); r = rng(31)
    for i in range(46):
        u = (i + r.random()) / 46 * 2 - 1; side = abs(u); x = c.wide * (0.5 + 0.44 * u); f = r.random(); top = c.high - 0.015 - 0.34 * side ** 2.6 * r.uniform(0.45, 1.0) - 0.10 * r.random() ** 2
        long = min(top - 0.06, c.high * (0.30 + 0.62 * f ** 1.3) * (0.80 + 0.20 * math.sin(x * 9 + 1)) * (1 - 0.42 * side ** 1.7)); px, py, aa = twig(r, x, top, -math.pi / 2, long, 0.30, 0.02); px = np.clip(px, 0.05, c.wide - 0.05); n = len(px); z = 0.06 * r.random(); c.lay(px, py, aa, 0.024, 0.005, z, lin("#6d6046"), shape=0, crown=0.001); m = int(n * 1.3); j = np.sort(r.integers(0, n, m)); s = np.where(r.random(m) < 0.5, -1, 1); size = r.uniform(0.040, 0.082, m) * (1 - 0.45 * (j / n) ** 2)
        a = aa[j] + s * r.uniform(0.35, 1.25, m); c.lay(px[j] + np.cos(a) * 0.012, py[j] + np.sin(a) * 0.012, a, size, size * r.uniform(0.72, 0.95, m), z + r.uniform(0, 0.03, m), tones(r, m, GREENS + ["#8a9a46"], 0.13), dz=r.normal(0, 0.01, m), bend=-s * 0.25, shape=5, crown=0.004)
    return c.done(vein=0.16, deep=0.030, dark=0.55)


def moss_hang():
    """A beard: thickest in the middle, and no two hairs hang from the same height."""
    c = Card("moss_hang"); r = rng(41)
    for i in range(420):
        u = np.clip(r.normal(0, 0.42), -0.93, 0.93); x = c.wide * (0.5 + 0.5 * u); e = 1 - abs(u) ** 2.2; top = c.high - 0.01 - 0.16 * abs(u) ** 1.8 * r.uniform(0.3, 1.0) - 0.05 * r.random() ** 2
        long = c.high * (0.15 + 0.80 * r.random() ** 1.4) * (0.35 + 0.65 * e) * (0.7 + 0.3 * math.sin(x * 23)); px, py, aa = twig(r, x, top, -math.pi / 2 + 0.25 * u, long, 0.45, 0.03); n = len(px); z = 0.05 * r.random(); c.lay(px, py, aa, 0.034, np.linspace(0.0055, 0.0022, n), z, tones(r, 1, ["#8d9470", "#7b8560", "#a3a583", "#6c7550", "#988f6c"], 0.12), shape=0, crown=0.002)
    return c.done(deep=0.03, dark=0.5)


def fern():
    c = Card("fern"); r = rng(51); x0 = c.wide / 2
    for i in range(12):
        s = -1 if i % 2 else 1; q = (i // 2 + 0.5) / 6; a = math.pi / 2 - s * (0.12 + 1.15 * q) + r.normal(0, 0.06); long = r.uniform(0.60, 0.76) * (1 - 0.12 * q); n = 30; bend = -s * (0.35 + 0.75 * q); aa = a + np.linspace(0, bend, n); st = long / n; px = x0 + s * 0.015 + np.concatenate([[0], np.cumsum(np.cos(aa) * st)])[:-1]; py = 0.0 + np.concatenate([[0], np.cumsum(np.sin(aa) * st)])[:-1]; z = 0.02 + 0.06 * r.random(); t = tones(r, 1, GREENS + ["#86a94e"], 0.08)
        c.lay(px, py, aa, st * 1.2, np.linspace(0.008, 0.003, n), z, t * 0.8, shape=0); f = np.arange(n) / n; l = 0.135 * np.sin(np.pi * np.clip(f * 0.92 + 0.06, 0, 1)) ** 0.8 * (1 - 0.35 * f)
        for e in (-1, 1):
            k = f > 0.10; c.lay(px[k], py[k], aa[k] + e * (1.15 - 0.35 * f[k]), l[k], 0.022 * (1 - 0.45 * f[k]) + 0.004, z + 0.004 + 0.008 * f[k], t * r.uniform(0.88, 1.12, (k.sum(), 1)), bend=-e * 0.35, shape=1, crown=0.003)
    return c.done(vein=0.10, deep=0.04, dark=0.45)


def palm_leaf():
    c = Card("palm_leaf"); r = rng(61); n = 110; f = np.arange(n) / n; long = c.high * 0.90; aa = math.pi / 2 + np.linspace(-0.05, 0.10, n); st = long / n; px = c.wide / 2 + 0.02 + np.concatenate([[0], np.cumsum(np.cos(aa) * st)])[:-1]; py = np.concatenate([[0], np.cumsum(np.sin(aa) * st)])[:-1]; c.lay(px, py, aa, st * 1.3, np.linspace(0.030, 0.006, n), 0.06, lin("#a5a358"), shape=0, crown=0.006)
    for e in (-1, 1):
        k = f > 0.12; m = k.sum(); l = 0.46 * np.sin(np.pi * np.clip(0.18 + 0.80 * f[k], 0, 1)) ** 0.7 * r.uniform(0.86, 1.06, m) * (r.random(m) > 0.03); c.lay(px[k], py[k], aa[k] - e * (1.15 - 0.62 * f[k] + r.normal(0, 0.045, m)), np.maximum(l, 0.02), r.uniform(0.019, 0.027, m), 0.03 + 0.03 * r.random(m), tones(r, m, ["#5c8a34", "#6f9c40", "#4d7a2e", "#85a94c", "#93a552"], 0.08), dz=-0.02, bend=-e * r.uniform(-0.05, 0.45, m), shape=1, crown=0.004)
    return c.done(vein=0.12, deep=0.035, dark=0.45)


def big_leaf():
    c = Card("big_leaf"); r = rng(71); c.lay(c.wide / 2, 0.0, math.pi / 2, c.high * 0.30, 0.030, 0.05, lin("#8aa04c"), shape=0, crown=0.01); c.lay(c.wide / 2, c.high * 0.18, math.pi / 2, c.high * 0.80, c.wide * 0.86, 0.04, lin("#6b9a3e"), shape=1, crown=0.02); C, A = c.done(vein=0.20, deep=0.05, dark=0.2); h, w = A.shape; y, x = np.mgrid[0:h, 0:w]; u = np.abs(x / w - 0.5) * 2; v = 1 - y / h
    # torn by the wind along its veins, as they all are
    for i in range(9):
        q = 0.28 + 0.62 * r.random(); s = 1 if r.random() < 0.5 else -1; k = (np.sign(x / w - 0.5) == s) & (np.abs(v - (q + u * 0.10)) < 0.0035 * (u - 0.35) / 0.5 + 0.001) & (u > 0.35 + 0.3 * r.random()); A = np.where(k, 0, A)
    fine = 0.5 + 0.5 * np.cos((v - u * 0.10) * 260); C = C * (0.93 + 0.09 * fine)[..., None] * (1 + 0.25 * np.exp(-(u / 0.04) ** 2))[..., None]; return np.clip(C, 0, 0.9), A


def tuft(name, seed, n, tall, colours, flowers=None, lean=0.55):
    c = Card(name); r = rng(seed); x = c.wide / 2 + r.normal(0, c.wide * 0.10, n); a = math.pi / 2 - (x - c.wide / 2) / c.wide * 2.6 + r.normal(0, 0.26, n); l = tall * r.uniform(0.45, 1.0, n); c.lay(x, -0.01, a, l, r.uniform(0.006, 0.012, n), 0.05 * r.random(n), tones(r, n, colours, 0.14), dz=0.01, bend=-(x - c.wide / 2) / c.wide * 2.2 * lean + r.normal(0, 0.28, n), shape=2, crown=0.003)
    if flowers:
        m = 17; fx = c.wide / 2 + r.normal(0, c.wide * 0.19, m); fy = np.clip(tall * r.uniform(0.55, 1.05, m), 0, c.high - 0.045); b = np.arctan2(fy, fx - (c.wide / 2 + (fx - c.wide / 2) * 0.3)); d = np.hypot(fy, (fx - c.wide / 2) * 0.7); c.lay(c.wide / 2 + (fx - c.wide / 2) * 0.3, 0.0, b, d, 0.0045, 0.045, lin("#6d8a3c"), shape=0, crown=0.001); petals, heart, k, size = flowers; t = tones(r, m, petals, 0.07)
        for q in range(k):
            c.lay(fx, fy, q * TAU / k + r.random(m) * 0.4, size, size * (2.3 / k + 0.15), 0.08 + 0.001 * q, t * r.uniform(0.92, 1.05, (m, 1)), shape=3, crown=0.002)
        c.lay(fx - size * 0.27, fy, 0.0, size * 0.55, size * 0.55, 0.1, lin(heart), shape=4)
    return c.done(deep=0.03, dark=0.45)


# ---------------------------------------------------------------------- what is knotted

def mesh_of(name, seed, cell, thick, twist, colours, slack=0.0, turn=0.0, knots=1.6):
    """A net whose edges meet: square meshes, or stood on their points."""
    c = Card(name); r = rng(seed); W, H = c.wide, c.high; n = round(W / cell); st = 24; pal = tones(r, 4096, colours, 0.05, 0.01); i = 0
    if not turn:
        for k in range(n + 1):
            for way in (0, 1):
                t = np.linspace(-0.02, 1.02, n * st + 1); off = slack * np.sin(t * n * math.pi * 2 + k * 1.7) * 0.35 + slack * np.sin(t * TAU + k * 2.1) * (0 if k in (0, n) else 1); a, b = t * W, k * cell + off; px, py = (a, b) if way else (b, a); d = np.arctan2(np.gradient(py), np.gradient(px)); z = 0.02 + 0.006 * np.sin(t * n * math.pi + (k + way) * math.pi); c.lay(px, py, d, W / (n * st) * 1.25, thick, z, pal[(np.arange(len(t)) + i) % 4096] * (1 - twist * 0.5 + twist * (np.arange(len(t)) % 3 == 0))[:, None], shape=0, crown=thick * 0.5); i += len(t)
        X, Y = np.meshgrid(np.arange(n + 1) * cell, np.arange(n + 1) * cell); c.lay(X.ravel() - thick * knots / 2, Y.ravel(), 0.0, thick * knots, thick * knots * 1.05, 0.04, pal[:X.size] * 0.92, shape=4, crown=thick)
    else:
        q = W / n; st = 14
        for s in (-1, 1):
            for k in range(-n, 2 * n + 1):
                t = np.linspace(0, 1, n * st + 1); x = t * W; y = (k * q + s * x) if s > 0 else (k * q + W - x) * 1.0 - 0.0; y = y + slack * np.sin(t * n * TAU + k); d = np.full(len(t), math.atan2(s, 1)); c.lay(x, y, d, W / (n * st) * 1.8, thick, 0.02 + 0.004 * np.sin(t * n * TAU + s), pal[(np.arange(len(t)) + i) % 4096], shape=0, crown=thick * 0.5); i += len(t)
        if knots:
            X, Y = np.meshgrid(np.arange(2 * n + 1) * q / 2, np.arange(2 * n + 1) * q / 2); on = ((np.arange(2 * n + 1)[None] + np.arange(2 * n + 1)[:, None]) % 2 == 0).ravel(); c.lay(X.ravel()[on] - thick * knots / 2, Y.ravel()[on], 0.0, thick * knots, thick * knots, 0.04, pal[:on.sum()] * 0.9, shape=4, crown=thick)
    return c.done(deep=0.02, dark=0.3)


# ---------------------------------------------------------------------- the sign painter

GLYPHS = {   # width, then strokes; a letter is 1 high. Curves go through their points.
    "A": (0.66, [(0, 0), (0.32, 1)], [(0.32, 1), (0.66, 0)], [(0.11, 0.33), (0.55, 0.33)]),
    "B": (0.60, [(0.07, 1), (0.07, 0)], [(0.0, 1), (0.30, 1.0), (0.49, 0.80), (0.34, 0.57), (0.08, 0.54)], [(0.28, 0.55), (0.55, 0.43), (0.57, 0.18), (0.36, 0.0), (0.0, 0.0)]),
    "C": (0.62, [(0.60, 0.84), (0.42, 1.0), (0.15, 0.88), (0.02, 0.5), (0.14, 0.12), (0.40, 0.0), (0.61, 0.15)]),
    "D": (0.66, [(0.07, 1), (0.07, 0)], [(0.0, 1), (0.34, 0.98), (0.61, 0.70), (0.62, 0.32), (0.36, 0.02), (0.0, 0.0)]),
    "E": (0.53, [(0.07, 1), (0.07, 0)], [(0.02, 1), (0.50, 1.0)], [(0.07, 0.53), (0.42, 0.54)], [(0.02, 0.0), (0.53, 0.0)]),
    "F": (0.50, [(0.07, 1), (0.07, 0)], [(0.02, 1), (0.50, 1.0)], [(0.07, 0.52), (0.42, 0.53)]),
    "G": (0.68, [(0.60, 0.85), (0.42, 1.0), (0.15, 0.88), (0.02, 0.5), (0.14, 0.12), (0.38, 0.0), (0.60, 0.10), (0.63, 0.43)], [(0.38, 0.43), (0.70, 0.43)]),
    "H": (0.62, [(0.07, 1), (0.07, 0)], [(0.55, 1), (0.55, 0)], [(0.07, 0.51), (0.55, 0.52)]),
    "I": (0.14, [(0.07, 1), (0.07, 0)]),
    "J": (0.42, [(0.36, 1), (0.36, 0.25), (0.24, 0.02), (0.0, 0.08)]),
    "K": (0.60, [(0.07, 1), (0.07, 0)], [(0.54, 1), (0.10, 0.45)], [(0.22, 0.58), (0.60, 0)]),
    "L": (0.48, [(0.07, 1), (0.07, 0)], [(0.02, 0.0), (0.48, 0.0)]),
    "M": (0.80, [(0.05, 0), (0.11, 1)], [(0.11, 1), (0.40, 0.28)], [(0.40, 0.28), (0.69, 1)], [(0.69, 1), (0.76, 0)]),
    "N": (0.64, [(0.07, 0), (0.07, 1)], [(0.07, 1), (0.57, 0)], [(0.57, 0), (0.57, 1)]),
    "O": (0.70, [(0.36, 1.0), (0.10, 0.84), (0.01, 0.5), (0.10, 0.15), (0.35, 0.0), (0.60, 0.15), (0.69, 0.5), (0.60, 0.85), (0.33, 1.0)]),
    "P": (0.55, [(0.07, 1), (0.07, 0)], [(0.0, 1), (0.34, 0.99), (0.54, 0.75), (0.38, 0.48), (0.08, 0.45)]),
    "R": (0.60, [(0.07, 1), (0.07, 0)], [(0.0, 1), (0.34, 0.99), (0.53, 0.76), (0.38, 0.50), (0.08, 0.48)], [(0.30, 0.49), (0.60, 0)]),
    "S": (0.54, [(0.50, 0.86), (0.31, 1.0), (0.07, 0.86), (0.10, 0.62), (0.40, 0.44), (0.51, 0.22), (0.30, 0.0), (0.02, 0.13)]),
    "T": (0.58, [(0.0, 1), (0.58, 1.0)], [(0.29, 1), (0.29, 0)]),
    "U": (0.62, [(0.07, 1), (0.06, 0.32), (0.16, 0.05), (0.33, 0.0), (0.49, 0.06), (0.57, 0.34), (0.56, 1)]),
    "V": (0.62, [(0, 1), (0.30, 0)], [(0.30, 0), (0.62, 1)]),
    "Y": (0.60, [(0, 1), (0.30, 0.48)], [(0.60, 1), (0.30, 0.48)], [(0.30, 0.5), (0.30, 0)]),
    "0": (0.60, [(0.31, 1.0), (0.09, 0.84), (0.01, 0.5), (0.09, 0.15), (0.30, 0.0), (0.51, 0.15), (0.59, 0.5), (0.51, 0.85), (0.28, 1.0)]),
    "1": (0.28, [(0.0, 0.80), (0.20, 1)], [(0.20, 1), (0.20, 0)]), "3": (0.52, [(0.03, 0.88), (0.26, 1.0), (0.47, 0.80), (0.22, 0.54)], [(0.22, 0.54), (0.52, 0.30), (0.28, 0.0), (0.0, 0.12)]),
    "6": (0.56, [(0.46, 0.95), (0.14, 0.72), (0.02, 0.30), (0.26, 0.0), (0.54, 0.28), (0.30, 0.56), (0.05, 0.36)]), "8": (0.54, [(0.46, 0.84), (0.27, 1.0), (0.07, 0.80), (0.27, 0.56), (0.52, 0.24), (0.27, 0.0), (0.02, 0.24), (0.27, 0.56), (0.47, 0.82)]), "9": (0.56, [(0.52, 0.66), (0.28, 0.44), (0.03, 0.70), (0.28, 1.0), (0.54, 0.72), (0.44, 0.28), (0.12, 0.03)]),
    "j": (0.30, [(0.22, 0.62), (0.20, -0.10), (0.02, -0.22)], [(0.24, 0.86), (0.245, 0.87)]), "o": (0.44, [(0.24, 0.60), (0.04, 0.44), (0.06, 0.12), (0.26, 0.0), (0.42, 0.20), (0.38, 0.50), (0.20, 0.60)]),
    "7": (0.52, [(0.0, 1.0), (0.52, 1.0)], [(0.52, 1.0), (0.16, 0.0)]), "-": (0.34, [(0.02, 0.46), (0.32, 0.46)]), ",": (0.12, [(0.08, 0.06), (0.0, -0.16)]), ".": (0.10, [(0.05, 0.03), (0.051, 0.0)]), "!": (0.12, [(0.06, 1), (0.06, 0.34)], [(0.06, 0.04), (0.061, 0.0)]), "?": (0.46, [(0.0, 0.84), (0.22, 1.0), (0.44, 0.78), (0.24, 0.52), (0.22, 0.32)], [(0.22, 0.04), (0.221, 0.0)]), "&": (0.72, [(0.70, 0.0), (0.16, 0.76), (0.32, 1.0), (0.46, 0.78), (0.06, 0.34), (0.22, 0.0), (0.66, 0.42)]),
}
MARKS = {"Å": ("A", "ring"), "Ä": ("A", "dots"), "Ö": ("O", "dots")}


def through(P, n=14):
    """A curve that goes through its points (Catmull-Rom)."""
    P = np.asarray(P, float)
    if len(P) == 2:
        return P[0] + (P[1] - P[0]) * np.linspace(0, 1, 26)[:, None]
    Q = np.concatenate([[2 * P[0] - P[1]], P, [2 * P[-1] - P[-2]]]); out = []
    for i in range(len(P) - 1):
        a, b, c, d = Q[i:i + 4]; t = np.linspace(0, 1, n, endpoint=i == len(P) - 2)[:, None]; out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.concatenate(out)


def width_of(text, gap=0.20, space=0.42):
    return sum((space if ch == " " else GLYPHS[MARKS.get(ch, (ch,))[0]][0] + gap) for ch in text) - gap


def paint(size, text, box, seed=1, fat=0.165, gap=0.20, slant=0.05, wild=1.0, most=9.0):
    """One line of brush letters that fills `box` (x0, y0, x1, y1, pixels from the top left). A picture of where the paint is, 0..255, four times as fine inside."""
    k = 4; im = Image.new("L", (size[0] * k, size[1] * k), 0); d = ImageDraw.Draw(im); r = rng(seed); x0, y0, x1, y1 = [v * k for v in box]; top = 1.30 if any(c in MARKS for c in text) else 1.0; h = (y1 - y0) / top; w = width_of(text, gap); sx = min((x1 - x0) / (w * h), most) ; sx = min(sx, 1.35)
    if sx < 0.72:
        h *= sx / 0.72; sx = 0.72
    x = (x0 + x1) / 2 - w * h * sx / 2; base = (y0 + y1) / 2 + h * top / 2 - (0 if top == 1 else 0.0); a = math.radians(24); ca, sa = math.cos(a), math.sin(a); f = fat * h; e = [(math.cos(t), math.sin(t)) for t in np.linspace(0, TAU, 20, endpoint=False)]; e = [(math.copysign(abs(c) ** 0.75, c), math.copysign(abs(s) ** 0.75, s)) for c, s in e]
    def dab(P, big=1.0):
        for px, py in P:
            q = [(px + (u * ca - v * sa * 0.60) * f * 0.5 * big, py + (u * sa + v * ca * 0.60) * f * 0.5 * big) for u, v in e]; d.polygon(q, fill=255)
    for ch in text:
        if ch == " ":
            x += 0.42 * h * sx; continue
        g, mark = MARKS.get(ch, (ch, None)); w1, *lines = GLYPHS[g]; up, rot, big = r.normal(0, 0.012) * wild, r.normal(0, 0.014) * wild, 1 + r.normal(0, 0.018) * wild
        place = lambda P: np.stack([x + ((P[:, 0] - w1 / 2) * math.cos(rot) - (P[:, 1] - 0.5) * math.sin(rot) + w1 / 2 + slant * P[:, 1]) * h * sx * big, base - ((P[:, 0] - w1 / 2) * math.sin(rot) + (P[:, 1] - 0.5) * math.cos(rot) + 0.5 + up) * h * big], 1)
        for L in lines:
            P = through(L); P = P * [1, 1 - fat * 0.72] + [0, fat * 0.36]; dab(place(P), 1 + r.normal(0, 0.03) * wild)
        if mark == "dots":
            for q in (-0.13, 0.13):
                dab(place(np.array([[w1 / 2 + q, 1.17], [w1 / 2 + q + 0.004, 1.17]])), 1.0)
        elif mark == "ring":
            t = np.linspace(0, TAU, 30); dab(place(np.stack([w1 / 2 + 0.085 * np.cos(t), 1.165 + 0.085 * np.sin(t)], 1)), 0.55)
        x += (w1 + gap) * h * sx
    return np.asarray(im.resize(size, Image.LANCZOS), F) / 255


def type_(size, text, box, font="InterDisplay-SemiBold.otf", squeeze=1.0, track=0.0):
    """Printed letters, for the enamel plates and the small print."""
    k = 4; path = next(p for p in (f"/usr/share/fonts/opentype/inter/{font}", f"/usr/share/fonts/truetype/crosextra/{font}", f"/usr/share/fonts/truetype/dejavu/{font}") if os.path.exists(p)); x0, y0, x1, y1 = box; px = 200; f = ImageFont.truetype(path, px); w = sum(f.getlength(c) + track * px for c in text) - track * px; a, b, c, d = f.getbbox("ÅHg" if any(q in "gjpqy" for q in text) else "ÅH"); im = Image.new("L", (int(w) + 40, d - b + 40), 0); dr = ImageDraw.Draw(im); x = 20
    for ch in text:
        dr.text((x, 20 - b), ch, font=f, fill=255); x += f.getlength(ch) + track * px
    s = min((x1 - x0) / (im.width * squeeze), (y1 - y0) / im.height); q = im.resize((max(1, int(im.width * squeeze * s)), max(1, int(im.height * s))), Image.LANCZOS); o = Image.new("L", size, 0); o.paste(q, (int((x0 + x1) / 2 - q.width / 2), int((y0 + y1) / 2 - q.height / 2))); return np.asarray(o, F) / 255


_wood = {}


def board(size, colour, seed, edge=5, worn=1.0, shape="plain", across=True):
    """A painted sign board with nothing on it yet: colour (linear) and alpha."""
    w, h = size; r = rng(seed)
    if "p" not in _wood:
        _wood["p"] = unsrgb(np.asarray(Image.open(os.path.join(OUT, "full", "painted_c.png")).convert("RGB"), F) / 255); _wood["w"] = unsrgb(np.asarray(Image.open(os.path.join(OUT, "full", "timber_c.png")).convert("RGB"), F) / 255)
    grain = np.rot90(_wood["w"]) if across else _wood["w"]; ox, oy = r.integers(0, 1024, 2); g = np.roll(grain, (ox, oy), (0, 1)); g = np.tile(g, (1 + h // 1024, 1 + w // 1024, 1))[:h, :w]; l = g.mean(2); l = l / l.mean(); noise = lambda s, k: np.asarray(Image.fromarray(r.standard_normal((max(2, h // s[1]), max(2, w // s[0]))).astype(F)).resize((w, h), Image.BICUBIC)) * k
    y, x = np.mgrid[0:h, 0:w]; e = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y)).astype(F); cr = 9.0 if shape == "plain" else h * 0.5 - 1; cx, cy = np.maximum(cr - np.minimum(x, w - 1 - x), 0), np.maximum(cr - np.minimum(y, h - 1 - y), 0); q = cr - np.sqrt(cx * cx + cy * cy); e = np.where((cx > 0) & (cy > 0), q, e); A = np.clip(e - 0.5, 0, 1)
    c = lin(colour)[None, None] * (1 + noise((90, 40), 0.045) + noise((9, 3), 0.02) + 0.10 * (l - 1))[..., None]; fade = 0.10 * ss(0, 1, 1 - y / h); c = c * (1 - fade[..., None]) + fade[..., None] * (c.mean(2, keepdims=True) * 0.6 + 0.30)
    chip = noise((7, 3), 1.0) + noise((22, 6), 0.8) + 1.9 * np.exp(-e / 5.0) - 0.35; k = ss(1.95, 2.10, chip * worn + (worn - 1) * 0.3); wood = g * lin("#c9bba6")[None, None] * 0.95; return c, A, k, wood, e


def lay_on(c, m, colour, k=1.0):
    return c * (1 - np.clip(m * k, 0, 1)[..., None]) + lin(colour)[None, None] * np.clip(m * k, 0, 1)[..., None]


def moved(m, dx, dy):
    o = np.zeros_like(m); h, w = m.shape; o[max(0, dy):h + min(0, dy), max(0, dx):w + min(0, dx)] = m[max(0, -dy):h + min(0, -dy), max(0, -dx):w + min(0, -dx)]; return o


def line_round(e, a, b):
    return np.clip(np.minimum(e - a, b - e) + 0.5, 0, 1)


def shape_px(size, f):
    """Something drawn four times as fine with PIL: f(draw, scale)."""
    k = 4; im = Image.new("L", (size[0] * k, size[1] * k), 0); f(ImageDraw.Draw(im), k); return np.asarray(im.resize(size, Image.LANCZOS), F) / 255


def sign(name, text, base, ink, shade=None, seed=1, fat=0.165, line=None, art=None, inset=(0.09, 0.20), worn=1.0, shape="plain", room=(0, 0), gap=0.20):
    w, h = THINGS[name][:2]; size = (w, h); c, A, chip, wood, e = board(size, base, seed, worn=worn, shape=shape)
    if line:
        c = lay_on(c, line_round(e, h * 0.045, h * 0.045 + max(2.2, h * 0.017)), line)
    low = 0.36 if getattr(art, "__qualname__", "").startswith("under") else 0.0      # room for a second line
    m = paint(size, text, (w * inset[0] + room[0], h * inset[1], w * (1 - inset[0]) - room[1], h * (1 - inset[1] - low + (0.08 if low else 0))), seed + 3, fat, gap)
    if shade:
        d = max(2, round(h * 0.028)); s = np.maximum.reduce([moved(m, i, i) for i in range(1, d + 1)]); c = lay_on(c, s, shade, 0.95)
    thin = 0.90 + 0.10 * np.clip(rng(seed + 9).standard_normal((h, 1)) * 0.5 + 0.8, 0, 1); c = lay_on(c, m * thin, ink)
    if art:
        c = art(c, size)
    c = c * (1 - chip[..., None]) + wood * chip[..., None]; rim = np.clip(1 - e / 3.0, 0, 1); c = c * (1 - 0.35 * rim[..., None])
    for sx in ((0.035, 0.5), (0.965, 0.5)) if shape == "plain" else ():
        y, x = np.mgrid[0:h, 0:w]; d = np.hypot(x - w * sx[0], y - h * sx[1]); c = np.where((d < 2.6)[..., None], lin("#55504a"), c)
    return np.clip(c, 0.01, 0.86), A


def surfboards(c, size):
    w, h = size
    for s in (-1, 1):
        cx = w * (0.5 + s * 0.445)
        def out(d, k, g=0.0):
            t = np.linspace(-1, 1, 60); half = (np.sqrt(np.clip(1 - np.abs(t) ** 2.6, 0, 1)) * (0.80 - 0.18 * t)) * h * 0.105 - g; y = h * 0.5 + t * (h * 0.40 - g); half = np.maximum(half, 0); d.polygon([((cx + a) * k, b * k) for a, b in zip(half, y)] + [((cx - a) * k, b * k) for a, b in zip(half[::-1], y[::-1])], fill=255)
        m = shape_px(size, lambda d, k: out(d, k)); inner = shape_px(size, lambda d, k: out(d, k, h * 0.016)); stripe = shape_px(size, lambda d, k: d.rectangle([(cx - h * 0.010) * k, 0, (cx + h * 0.010) * k, h * k], fill=255)); band = shape_px(size, lambda d, k: d.polygon([(0, h * 0.56 * k), (w * k, h * 0.56 * k), (w * k, h * 0.70 * k), (0, h * 0.70 * k)], fill=255))
        c = lay_on(c, m, "#f4ead4"); c = lay_on(c, inner, "#e2654a"); c = lay_on(c, inner * band, "#f1c64f"); c = lay_on(c, inner * stripe, "#f4ead4")
    return c


def cone(c, size):
    w, h = size; x = w * 0.105; r = h * 0.17
    c = lay_on(c, shape_px(size, lambda d, k: d.polygon([((x - r * 0.86) * k, h * 0.46 * k), ((x + r * 0.86) * k, h * 0.46 * k), (x * k, h * 0.90 * k)], fill=255)), "#c98b45")
    for dx, dy, q in ((-0.42, 0.40, "#f5b7c0"), (0.42, 0.40, "#fff3df"), (0.0, 0.22, "#8cc7b8")):
        c = lay_on(c, shape_px(size, lambda d, k: d.ellipse([(x + dx * r - r * 0.68) * k, (h * dy - r * 0.62) * k, (x + dx * r + r * 0.68) * k, (h * dy + r * 0.74) * k], fill=255)), q)
    return c


def fish_px(size, cx, cy, l, tall=0.36, way=1):
    def f(d, k):
        t = np.linspace(0, 1, 50); up = np.sin(np.pi * t ** 0.80) * tall * l * 0.5; x = cx + way * (0.5 - t) * l * 0.82 + way * l * 0.09; d.polygon([(a * k, (cy - b) * k) for a, b in zip(x, up)] + [(a * k, (cy + b) * k) for a, b in zip(x[::-1], up[::-1])], fill=255); tx = cx - way * l * 0.30; d.polygon([(tx * k, cy * k), ((tx - way * l * 0.22) * k, (cy - l * tall * 0.48) * k), ((tx - way * l * 0.15) * k, cy * k), ((tx - way * l * 0.22) * k, (cy + l * tall * 0.48) * k)], fill=255)
    m = shape_px(size, f); eye = shape_px(size, lambda d, k: d.ellipse([(cx + way * l * 0.34 - l * 0.022) * k, (cy - l * 0.055 - l * 0.022) * k, (cx + way * l * 0.34 + l * 0.022) * k, (cy - l * 0.055 + l * 0.022) * k], fill=255)); gill = shape_px(size, lambda d, k: d.arc([(cx + way * l * 0.19 - l * 0.10) * k, (cy - l * 0.13) * k, (cx + way * l * 0.19 + l * 0.10) * k, (cy + l * 0.13) * k], 90 if way > 0 else -90, 270 if way > 0 else 90, fill=255, width=int(l * 0.012 * k) + 1)); return m, eye, gill


def fish(c, size):
    w, h = size; m, eye, gill = fish_px(size, w * 0.80, h * 0.5, w * 0.27, 0.40, 1); c = lay_on(c, m, "#f6eedd"); return lay_on(lay_on(c, eye, "#1e3a5c"), gill, "#7fa6b8")


def bun(c, size):
    w, h = size; x, y = w * 0.115, h * 0.5; r = h * 0.27; c = lay_on(c, shape_px(size, lambda d, k: d.ellipse([(x - r) * k, (y - r * 0.92) * k, (x + r) * k, (y + r * 0.92) * k], fill=255)), "#8f5427")
    def spiral(d, k):
        t = np.linspace(0, 1, 220); a = t * TAU * 2.6; q = r * (0.10 + 0.76 * t); d.line([((x + math.cos(b) * s) * k, (y + math.sin(b) * s * 0.92) * k) for b, s in zip(a, q)], fill=255, width=int(r * 0.15 * k), joint="curve")
    c = lay_on(c, shape_px(size, spiral), "#e8b877"); g = rng(4); return lay_on(c, shape_px(size, lambda d, k: [d.rectangle([(x + a * r) * k, (y + b * r) * k, (x + a * r + r * 0.07) * k, (y + b * r + r * 0.07) * k], fill=255) for a, b in g.uniform(-0.62, 0.55, (26, 2))]), "#fff8ea")


def bubbles(c, size):
    w, h = size
    for x, y, q in ((0.07, 0.60, 0.13), (0.115, 0.34, 0.09), (0.045, 0.27, 0.05), (0.93, 0.36, 0.12), (0.885, 0.64, 0.08), (0.955, 0.70, 0.05)):
        ring = shape_px(size, lambda d, k: d.ellipse([(x * w - q * h) * k, (y * h - q * h) * k, (x * w + q * h) * k, (y * h + q * h) * k], outline=255, width=int(h * 0.018 * k))); glint = shape_px(size, lambda d, k: d.arc([(x * w - q * h * 0.6) * k, (y * h - q * h * 0.6) * k, (x * w + q * h * 0.6) * k, (y * h + q * h * 0.6) * k], 190, 260, fill=255, width=int(h * 0.018 * k))); c = lay_on(lay_on(c, ring, "#3f86a8"), glint, "#3f86a8")
    return c


def on_air(c, size):
    w, h = size
    for s in (-1, 1):
        x = w * (0.5 + s * 0.44)
        for q in (0.10, 0.19, 0.28):
            a0 = 180 - 42 if s < 0 else -42; c = lay_on(c, shape_px(size, lambda d, k: d.arc([(x - s * 0.10 * h - q * h) * k, (h * 0.5 - q * h) * k, (x - s * 0.10 * h + q * h) * k, (h * 0.5 + q * h) * k], a0, a0 + 84, fill=255, width=int(h * 0.030 * k))), "#e2654a")
    return c


def plate(name, text, seed):
    """An enamel street plate: blue, white letters, a chip or two at its screws."""
    w, h = THINGS[name][:2]; size = (w, h); r = rng(seed); y, x = np.mgrid[0:h, 0:w]; e = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y)).astype(F); cr = 9.0; cx, cy = np.maximum(cr - np.minimum(x, w - 1 - x), 0), np.maximum(cr - np.minimum(y, h - 1 - y), 0); e = np.where((cx > 0) & (cy > 0), cr - np.sqrt(cx * cx + cy * cy), e); A = np.clip(e, 0, 1); c = np.ones((h, w, 3), F) * lin("#1f4f8f"); c = c * (1 + 0.10 * np.asarray(Image.fromarray(r.standard_normal((5, 14)).astype(F)).resize((w, h), Image.BICUBIC)))[..., None]; c = lay_on(c, line_round(e, 3.0, 5.6), "#f3f1e8"); c = lay_on(c, type_(size, text, (w * 0.09, h * 0.20, w * 0.91, h * 0.82), "InterDisplay-SemiBold.otf", 0.88, 0.01), "#f6f4ec")
    for px, py in ((0.045, 0.5), (0.955, 0.5)):
        d = np.hypot(x - w * px, y - h * py) + r.normal(0, 0.9, (h, w)); q = 5.0 + 2.5 * r.random(); c = np.where((d < q)[..., None], lin("#5a3a28"), c); c = np.where((np.hypot(x - w * px, y - h * py) < 2.4)[..., None], lin("#9a9890"), c)
    chip = np.asarray(Image.fromarray(r.standard_normal((h // 5, w // 5)).astype(F)).resize((w, h), Image.BICUBIC)) + 2.0 * np.exp(-e / 4.0); c = np.where((chip > 2.65)[..., None], lin("#4b3025"), c); return np.clip(c, 0.01, 0.86), A


def enamel(name, text, base, ink, seed, rust=1.0, box=(0.08, 0.20, 0.92, 0.80), hand=True, then=None):
    """Enamel on iron, larger than a street plate: a rim, four screws, rust where it has been knocked."""
    w, h = THINGS[name][:2]; size = (w, h); r = rng(seed); y, x = np.mgrid[0:h, 0:w]; e = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y)).astype(F); cr = h * 0.10; cx, cy = np.maximum(cr - np.minimum(x, w - 1 - x), 0), np.maximum(cr - np.minimum(y, h - 1 - y), 0); e = np.where((cx > 0) & (cy > 0), cr - np.sqrt(cx * cx + cy * cy), e); A = np.clip(e, 0, 1)
    rough = lambda n, m: np.asarray(Image.fromarray(r.standard_normal((max(2, n), max(2, m))).astype(F)).resize((w, h), Image.BICUBIC)); c = np.ones((h, w, 3), F) * lin(base) * (1 + 0.05 * rough(4, 11))[..., None]; c = lay_on(c, line_round(e, h * 0.035, h * 0.062), ink)
    b = (w * box[0], h * box[1], w * box[2], h * box[3]); c = lay_on(c, paint(size, text, b, seed + 3, 0.15, 0.20, 0.0, 0.5) if hand else type_(size, text, b, "InterDisplay-SemiBold.otf", 0.9, 0.01), ink)
    if then:
        c = then(c, size)
    for px, py in ((0.035, 0.13), (0.965, 0.13), (0.035, 0.87), (0.965, 0.87)):
        d = np.hypot(x - w * px, y - h * py) + r.normal(0, 0.8, (h, w)); q = (2.6 + 3.4 * r.random()) * rust; run = np.exp(-((x - w * px) / 2.4) ** 2) * (y > h * py) * np.exp(-(y - h * py) / (h * 0.16)) * 0.55 * min(rust, 1.0); c = lay_on(c, run, "#8a5230"); c = np.where((d < q)[..., None], lin("#5a3a28"), c); c = np.where((np.hypot(x - w * px, y - h * py) < 2.0)[..., None], lin("#a3a198"), c)
    chip = rough(h // 5, w // 5) + 1.8 * np.exp(-e / 4.0) + 0.9 * rust; k = ss(3.3, 3.5, chip)[..., None]; halo = ss(2.7, 3.4, chip)[..., None] * 0.55; c = c * (1 - halo) + lin("#a5673c") * halo; c = c * (1 - k) + lin("#4b3025") * k; return np.clip(c, 0.01, 0.86), A


def under(text, box, colour, seed=1, fat=0.15):
    """A second line, small, by the same hand."""
    return lambda c, size: lay_on(c, paint(size, text, (size[0] * box[0], size[1] * box[1], size[0] * box[2], size[1] * box[3]), seed, fat, 0.24, 0.04, 0.8), colour)


def pot(c, size):
    w, h = size; x, y = w * 0.115, h * 0.53; r = h * 0.30
    def body(d, k):
        t = np.linspace(0, 1, 40); half = r * (0.50 + 0.52 * np.sin(np.pi * np.clip(t * 0.92 + 0.10, 0, 1)) ** 1.2 - 0.10 * t); yy = y - r * 0.92 + t * r * 1.90; d.polygon([((x + a) * k, b * k) for a, b in zip(half, yy)] + [((x - a) * k, b * k) for a, b in zip(half[::-1], yy[::-1])], fill=255)
    m = shape_px(size, body); rim = shape_px(size, lambda d, k: d.rounded_rectangle([(x - r * 0.74) * k, (y - r * 1.14) * k, (x + r * 0.74) * k, (y - r * 0.84) * k], 3 * k, fill=255)); lit = shape_px(size, lambda d, k: d.rectangle([(x - r * 0.52) * k, 0, (x - r * 0.30) * k, h * k], fill=255)); band = shape_px(size, lambda d, k: d.line([((x - r * 1.2 + i * r * 0.2) * k, (y + (0.04 if i % 2 else -0.14) * r) * k) for i in range(13)], fill=255, width=int(r * 0.09 * k)))
    c = lay_on(c, m, "#b8552b"); c = lay_on(c, rim, "#a3461f"); c = lay_on(c, m * lit, "#d2784a"); return lay_on(c, m * band, "#f4ead6")


def scissors(c, size):
    w, h = size; x, y = w * 0.085, h * 0.5; q = h * 0.36; m = np.zeros((h, w), F)
    for s in (-1, 1):
        a = s * 0.30; far = lambda t, o=0.0: (x + math.sin(a) * t + math.cos(a) * o, y - math.cos(a) * t + math.sin(a) * o); m = np.maximum(m, shape_px(size, lambda d, k: d.polygon([(far(-q * 0.20, -s * q * 0.10)[0] * k, far(-q * 0.20, -s * q * 0.10)[1] * k), (far(q, 0)[0] * k, far(q, 0)[1] * k), (far(-q * 0.20, s * q * 0.10)[0] * k, far(-q * 0.20, s * q * 0.10)[1] * k)], fill=255)))
        cx, cy = far(-q * 0.62, 0); m = np.maximum(m, shape_px(size, lambda d, k: d.ellipse([(cx - q * 0.26) * k, (cy - q * 0.34) * k, (cx + q * 0.26) * k, (cy + q * 0.34) * k], outline=255, width=int(q * 0.115 * k)))); ax, ay = far(-q * 0.30, 0); bx, by = far(0, 0); m = np.maximum(m, shape_px(size, lambda d, k: d.line([(ax * k, ay * k), (bx * k, by * k)], fill=255, width=int(q * 0.13 * k))))
    c = lay_on(c, moved(m, 2, 2), "#143326"); c = lay_on(c, m, "#f4ead6"); return lay_on(c, shape_px(size, lambda d, k: d.ellipse([(x - q * 0.055) * k, (y - q * 0.055) * k, (x + q * 0.055) * k, (y + q * 0.055) * k], fill=255)), "#1f4a38")


def crown(c, size):
    w, h = size; x, y = w * 0.075, h * 0.5; r = rng(6); c = lay_on(c, shape_px(size, lambda d, k: d.polygon([((x - h * 0.028) * k, h * 0.84 * k), ((x + h * 0.028) * k, h * 0.84 * k), ((x + h * 0.018) * k, h * 0.45 * k), ((x - h * 0.018) * k, h * 0.45 * k)], fill=255)), "#f4ead6"); return lay_on(c, shape_px(size, lambda d, k: [d.ellipse([(x + a * h - b * h) * k, (y - 0.08 * h + e * h - b * h * 0.86) * k, (x + a * h + b * h) * k, (y - 0.08 * h + e * h + b * h * 0.86) * k], fill=255) for a, e, b in ((0, -0.10, 0.17), (-0.16, 0.0, 0.14), (0.16, 0.0, 0.14), (0.02, 0.05, 0.15))]), "#a9c46a")


def arches(c, size):
    w, h = size; x, y, q = w * 0.105, h * 0.72, h * 0.20; m = shape_px(size, lambda d, k: d.rectangle([(x - 1.72 * q) * k, h * 0.24 * k, (x + 1.72 * q) * k, y * k], fill=255)); hole = shape_px(size, lambda d, k: [(d.rectangle([(x + i * 1.12 * q - q * 0.40) * k, h * 0.50 * k, (x + i * 1.12 * q + q * 0.40) * k, h * k], fill=255), d.ellipse([(x + i * 1.12 * q - q * 0.40) * k, (h * 0.50 - q * 0.42) * k, (x + i * 1.12 * q + q * 0.40) * k, (h * 0.50 + q * 0.42) * k], fill=255)) for i in (-1, 0, 1)]); return lay_on(c, m * (1 - hole), "#f4ead6")


def drops(c, size):
    w, h = size; m = np.zeros((h, w), F)
    for i, (dx, dy, q) in enumerate(((0.050, 0.40, 0.13), (0.100, 0.62, 0.16), (0.150, 0.36, 0.115))):
        x, y, r = w * dx, h * dy, h * q; t = np.linspace(0, 1, 40); half = r * np.sqrt(np.clip(1 - (2 * t - 1) ** 2, 0, 1)) * t ** 0.75 * 1.15; yy = y - r * 1.35 + t * r * 2.35; m = np.maximum(m, shape_px(size, lambda d, k: d.polygon([((x + a) * k, b * k) for a, b in zip(half, yy)] + [((x - a) * k, b * k) for a, b in zip(half[::-1], yy[::-1])], fill=255)))
    return lay_on(c, m, "#f4f1e2")


def mural():
    """A herring that has seen it all, twice as long as a man, flat colours on the plaster and coming off it."""
    w, h = THINGS["mural_sill"][:2]; size = (w, h); r = rng(151); y, x = np.mgrid[0:h, 0:w]; e = np.minimum(np.minimum(x, w - 1 - x) * 0.9, np.minimum(y, h - 1 - y)).astype(F); rough = lambda n, m: np.asarray(Image.fromarray(r.standard_normal((max(2, n), max(2, m))).astype(F)).resize((w, h), Image.BICUBIC)); c = np.ones((h, w, 3), F) * lin("#7fb4bd")
    for i, col in enumerate(("#72a8b4", "#659cab", "#5a90a1")):
        yy = h * (0.60 + 0.13 * i); c = lay_on(c, shape_px(size, lambda d, k: d.polygon([(0, h * k)] + [(q * k, (yy + h * 0.030 * math.sin(q / w * TAU * (2.2 + i * 0.7) + i)) * k) for q in range(0, w + 6, 6)] + [(w * k, h * k)], fill=255)), col)
    X, Y, L = w * 0.47, h * 0.56, w * 0.74; t = np.linspace(0, 1, 90); up = np.sin(np.pi * t ** 0.74) ** 0.92 * L * 0.165; dn = np.sin(np.pi * t ** 0.66) ** 0.90 * L * 0.150; fx = X + (t - 0.5) * L * 0.80 - L * 0.05       # looks to the left, the tail to the right
    body = shape_px(size, lambda d, k: d.polygon([(a * k, (Y - b) * k) for a, b in zip(fx, up)] + [(a * k, (Y + b) * k) for a, b in zip(fx[::-1], dn[::-1])], fill=255)); tx = fx[-1] - L * 0.035
    tail = shape_px(size, lambda d, k: d.polygon([(tx * k, (Y - L * 0.018) * k), ((tx + L * 0.165) * k, (Y - L * 0.125) * k), ((tx + L * 0.115) * k, Y * k), ((tx + L * 0.170) * k, (Y + L * 0.120) * k), (tx * k, (Y + L * 0.018) * k)], fill=255)); fin = shape_px(size, lambda d, k: [d.polygon([((X + a * L) * k, (Y + b * L) * k) for a, b in q], fill=255) for q in (((-0.02, -0.150), (0.115, -0.215), (0.125, -0.120)), ((0.05, 0.120), (0.150, 0.190), (0.155, 0.095)), ((-0.17, 0.105), (-0.075, 0.185), (-0.075, 0.100)))])
    back = shape_px(size, lambda d, k: d.polygon([(0, 0), (w * k, 0)] + [(q * k, (Y - L * 0.035 + L * 0.018 * math.sin((q - X) / L * 5.5)) * k) for q in range(w, -7, -6)], fill=255)); c = lay_on(c, np.maximum(tail, fin), "#2c5a78"); c = lay_on(c, body, "#e9e6d6"); c = lay_on(c, body * back, "#34678a"); row = shape_px(size, lambda d, k: [d.ellipse([(X + (i * 0.052 - 0.16) * L - L * 0.010) * k, (Y - L * 0.012 - L * 0.010) * k, (X + (i * 0.052 - 0.16) * L + L * 0.010) * k, (Y - L * 0.012 + L * 0.010) * k], fill=255) for i in range(9)]); c = lay_on(c, row, "#d9a441")
    gx = X - L * 0.255; c = lay_on(c, shape_px(size, lambda d, k: d.arc([(gx - L * 0.075) * k, (Y - L * 0.125) * k, (gx + L * 0.075) * k, (Y + L * 0.120) * k], -72, 72, fill=255, width=int(L * 0.010 * k))) * body, "#24506e"); ex, ey, er = X - L * 0.335, Y - L * 0.030, L * 0.036
    c = lay_on(c, shape_px(size, lambda d, k: d.ellipse([(ex - er) * k, (ey - er) * k, (ex + er) * k, (ey + er) * k], fill=255)), "#f7f1de"); c = lay_on(c, shape_px(size, lambda d, k: d.ellipse([(ex - er * 0.62) * k, (ey - er * 0.22) * k, (ex + er * 0.30) * k, (ey + er * 0.72) * k], fill=255)), "#1d2f3c"); c = lay_on(c, shape_px(size, lambda d, k: d.pieslice([(ex - er * 1.12) * k, (ey - er * 1.12) * k, (ex + er * 1.12) * k, (ey + er * 1.12) * k], 172, 368, fill=255)), "#284f6b")
    for q in (1.35, 1.70):
        c = lay_on(c, shape_px(size, lambda d, k: d.arc([(ex - er * q) * k, (ey - er * q) * k, (ex + er * q) * k, (ey + er * q) * k], 50, 128, fill=255, width=int(L * 0.0052 * k))), "#8ba0a4")
    mx, my = fx[0] + L * 0.022, Y + L * 0.030; c = lay_on(c, shape_px(size, lambda d, k: d.arc([(mx - L * 0.020) * k, (my - L * 0.012) * k, (mx + L * 0.075) * k, (my + L * 0.055) * k], 188, 300, fill=255, width=int(L * 0.009 * k))), "#24506e")
    for bx, by, q in ((0.085, 0.36, 0.115), (0.150, 0.17, 0.052), (0.055, 0.14, 0.030)):
        c = lay_on(c, shape_px(size, lambda d, k: d.ellipse([(w * bx - q * h) * k, (h * by - q * h) * k, (w * bx + q * h) * k, (h * by + q * h) * k], fill=255)) * 0.35, "#e8f2ee"); c = lay_on(c, shape_px(size, lambda d, k: d.ellipse([(w * bx - q * h) * k, (h * by - q * h) * k, (w * bx + q * h) * k, (h * by + q * h) * k], outline=255, width=int(h * 0.013 * k))), "#f4f4ea"); c = lay_on(c, shape_px(size, lambda d, k: d.arc([(w * bx - q * h * 0.62) * k, (h * by - q * h * 0.62) * k, (w * bx + q * h * 0.62) * k, (h * by + q * h * 0.62) * k], 195, 262, fill=255, width=int(h * 0.013 * k))), "#ffffff")
    c = c * (1 + 0.05 * rough(5, 9) + 0.035 * rough(h // 3, w // 3))[..., None]; off = 0.55 * rough(h // 34, w // 34) + 0.55 * rough(h // 11, w // 11) + 0.35 * rough(h // 4, w // 4); A = ss(-0.10, 0.10, e / (h * 0.085) - 0.75 + off * 0.55) * ss(-0.05, 0.12, 1.62 - off); return np.clip(c, 0.01, 0.86), A


def lemon():
    c = Card("lemon_a"); r = rng(161); W, H = c.wide, c.high
    for i in range(15):
        a = r.uniform(-0.5, math.pi + 0.5) if i > 2 else (0.6, 1.6, 2.5)[i]; x, y = W * 0.5 + r.normal(0, 0.06), H * 0.42 + r.normal(0, 0.06); px, py, aa = twig(r, x, y, a, r.uniform(0.22, 0.40), 0.5); n = len(px); z = 0.03 * r.random() + np.linspace(0, 0.02, n); c.lay(px, py, aa, 0.024, 0.008, z, lin("#6d6a3f"), shape=0, crown=0.002); m = 15
        for s in (-1, 1):
            j = r.integers(0, n, m // 2 + 1); q = len(j); c.lay(px[j], py[j], aa[j] + s * r.uniform(0.3, 1.2, q), r.uniform(0.080, 0.130, q), r.uniform(0.038, 0.056, q), z[j] + r.uniform(-0.01, 0.03, q), tones(r, q, ["#3f6b2a", "#4d7c30", "#5e8f3a", "#36602a", "#6fa045"], 0.10), dz=r.normal(-0.004, 0.012, q), bend=r.normal(0, 0.35, q), shape=1, crown=0.006)
    for x, y, a, q in ((0.30, 0.36, -1.35, 1.0), (0.58, 0.27, -1.75, 1.08), (0.62, 0.56, -1.2, 0.94)):
        long = 0.150 * q; c.lay(x, y, a, long, 0.098 * q, 0.10, lin("#f0c22c"), shape=4, crown=0.05); c.lay(x + math.cos(a) * long * 0.93, y + math.sin(a) * long * 0.93, a, 0.020, 0.026, 0.115, lin("#e2ac22"), shape=4, crown=0.01); c.lay(x - 0.020, y - 0.020, a, long * 0.42, 0.022, 0.155, lin("#fbe27a"), shape=4, crown=0.004)
        for s in (-1, 1):
            c.lay(x, y + 0.004, a + s * 1.2, 0.095, 0.042, 0.16, tones(r, 1, ["#4d7c30", "#5e8f3a"]), dz=0.01, bend=s * 0.3, shape=1)
    for i in range(7):
        x, y = W * 0.5 + r.normal(0, 0.17), H * 0.5 + r.normal(0, 0.15); q = r.uniform(0, TAU); c.lay(np.full(5, x), np.full(5, y), q + np.arange(5) * TAU / 5, 0.022, 0.012, 0.13, lin("#f8f3e4"), shape=1); c.lay(x - 0.004, y, 0.0, 0.009, 0.009, 0.14, lin("#ecc84a"), shape=4)
    return c.done(deep=0.05, dark=0.5)


# ---------------------------------------------------------------------- posters

def poster(name, seed, f):
    """Printed on cheap paper, some summers ago."""
    w, h = THINGS[name][:2]; size = (w, h); r = rng(seed); paper = np.ones((h, w, 3), F) * lin("#efe6d2"); c = f(paper, size); big = lambda k, a: np.asarray(Image.fromarray(r.standard_normal((max(2, h // k), max(2, w // k))).astype(F)).resize((w, h), Image.BICUBIC)) * a; c = c * (1 + big(60, 0.03) + big(5, 0.012))[..., None]; pale = ss(-0.5, 1.8, big(90, 1.0)) * 0.22; c = c * (1 - pale[..., None]) + lin("#efe6d2") * pale[..., None]
    y, x = np.mgrid[0:h, 0:w]
    for q in (0.5,):   # it was folded once each way
        for d in (np.abs(y - h * q), np.abs(x - w * q)):
            c = c * (1 - 0.07 * np.exp(-(d / 1.1) ** 2))[..., None]
    e = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y)) + big(7, 1.3) - 1.5; corner = r.integers(0, 4); X, Y = (x if corner % 2 else w - 1 - x), (y if corner < 2 else h - 1 - y); e = np.minimum(e, (X + Y) * 0.7 - 17 + big(9, 2.0)); A = np.clip(e, 0, 1); c = c * (1 - 0.25 * np.clip(1 - e / 2.5, 0, 1))[..., None]; stain = ss(1.5, 2.4, big(40, 1.0)); c = c * (1 - 0.18 * stain[..., None] * [0.6, 0.8, 1.0])
    return np.clip(c, 0.015, 0.84), A


def fill(size, f, c, colour, k=1.0):
    return lay_on(c, shape_px(size, f), colour, k)


def p_mormor(c, size):
    w, h = size; c = c * 0 + lin("#e9a23b"); c = fill(size, lambda d, k: d.ellipse([w * 0.52 * k, h * 0.10 * k, w * 0.86 * k, (h * 0.10 + w * 0.34) * k], fill=255), c, "#f6ead2")
    def wave(a, g):
        def f(d, k):
            t = np.linspace(0, 1, 90); x = t * w * 1.02 - 2; y = h * (0.80 - a * np.exp(-((t - 0.36) / 0.20) ** 2) + 0.03 * np.sin(t * 9 + g)); lip = [(w * (0.36 + 0.24 * math.sin(q)), h * (0.80 - a + 0.15 * (1 - math.cos(q)))) for q in np.linspace(0, 2.1, 24)]; back = [(w * (0.40 + 0.13 * math.sin(q)), h * (0.80 - a + 0.075 + 0.085 * (1 - math.cos(q)))) for q in np.linspace(2.2, 0, 24)]; d.polygon([(p * k, q * k) for p, q in zip(x, y)] + [(w * 1.02 * k, h * k), (-2 * k, h * k)], fill=255); d.polygon([(p * k, q * k) for p, q in lip + back], fill=255)
        return f
    c = fill(size, wave(0.50, 0), c, "#1f6f73"); c = fill(size, wave(0.40, 1.4), c, "#17474f"); c = fill(size, lambda d, k: d.polygon([(w * 0.655 * k, h * 0.675 * k), (w * 0.675 * k, h * 0.655 * k), (w * 0.735 * k, h * 0.70 * k), (w * 0.725 * k, h * 0.712 * k)], fill=255), c, "#f6ead2"); c = fill(size, lambda d, k: d.line([(w * 0.695 * k, h * 0.675 * k), (w * 0.70 * k, h * 0.645 * k), (w * 0.712 * k, h * 0.625 * k)], fill=255, width=int(3.2 * k)), c, "#f6ead2"); c = fill(size, lambda d, k: d.ellipse([w * 0.70 * k, h * 0.602 * k, w * 0.727 * k, h * 0.621 * k], fill=255), c, "#f6ead2")
    c = lay_on(c, paint(size, "MORMOR", (w * 0.08, h * 0.045, w * 0.92, h * 0.17), 5, 0.17), "#17474f"); c = lay_on(c, type_(size, "13 meter. Hon väntar inte.", (w * 0.08, h * 0.875, w * 0.92, h * 0.935), "InterDisplay-SemiBold.otf"), "#f6ead2"); return c


def p_sill(c, size):
    w, h = size; c = c * 0 + lin("#7fb3c4"); c = fill(size, lambda d, k: d.ellipse([w * 0.09 * k, h * 0.30 * k, w * 0.91 * k, (h * 0.30 + w * 0.52) * k], fill=255), c, "#f6eedd"); c = fill(size, lambda d, k: d.ellipse([w * 0.15 * k, (h * 0.30 + w * 0.045) * k, w * 0.85 * k, (h * 0.30 + w * 0.475) * k], outline=255, width=int(2.4 * k)), c, "#1e3a5c")
    for i, (y, s) in enumerate(((0.415, 1), (0.482, -1), (0.548, 1))):
        m, eye, gill = fish_px(size, w * 0.5, h * y, w * 0.50, 0.24, s); c = lay_on(c, m, ["#1e3a5c", "#e2654a", "#1f6f73"][i]); c = lay_on(lay_on(c, eye, "#f6eedd"), gill, "#f6eedd")
    c = lay_on(c, paint(size, "SILLFEST", (w * 0.07, h * 0.07, w * 0.93, h * 0.23), 8, 0.17), "#1e3a5c"); c = lay_on(c, paint(size, "PÅ TORGET", (w * 0.20, h * 0.73, w * 0.80, h * 0.82), 9, 0.16), "#e2654a"); return lay_on(c, type_(size, "Lördag. Ta med en stol.", (w * 0.12, h * 0.87, w * 0.88, h * 0.925), "InterDisplay-Medium.otf"), "#1e3a5c")


def p_dans(c, size):
    w, h = size; c = c * 0 + lin("#1e2f52"); r = rng(12)
    for i in range(7):
        t = i / 6; x = w * (0.10 + 0.80 * t); y = h * (0.17 + 0.075 * math.sin(math.pi * t)); q = 0.035 * w; c = fill(size, lambda d, k: d.ellipse([(x - q) * k, (y - q) * k, (x + q) * k, (y + q) * k], fill=255), c, ["#f1c64f", "#e2654a", "#f6eedd"][i % 3])
    c = fill(size, lambda d, k: d.line([(w * q * k, h * (0.125 + 0.085 * math.sin(math.pi * (q - 0.02) / 0.96)) * k) for q in np.linspace(0.02, 0.98, 40)], fill=255, width=int(1.6 * k)), c, "#f6eedd")
    for i in range(5):   # a row of dancers holding hands
        x = w * (0.16 + 0.17 * i); y = h * (0.62 + 0.012 * (-1) ** i); s = h * 0.060; col = ["#e2654a", "#f1c64f", "#8cc7b8", "#f6eedd", "#e2654a"][i]; lean = 0.25 * (-1) ** i
        c = fill(size, lambda d, k: d.ellipse([(x - s * 0.24 + lean * s * 0.6) * k, (y - s * 1.72) * k, (x + s * 0.24 + lean * s * 0.6) * k, (y - s * 1.24) * k], fill=255), c, col); c = fill(size, lambda d, k: d.polygon([((x - s * 0.16 + lean * s * 0.5) * k, (y - s * 1.22) * k), ((x + s * 0.16 + lean * s * 0.5) * k, (y - s * 1.22) * k), ((x + s * 0.55) * k, (y + s * 0.15) * k), ((x - s * 0.55) * k, (y + s * 0.15) * k)] if i % 2 else [((x - s * 0.27 + lean * s * 0.5) * k, (y - s * 1.22) * k), ((x + s * 0.27 + lean * s * 0.5) * k, (y - s * 1.22) * k), ((x + s * 0.20) * k, (y + s * 0.1) * k), ((x - s * 0.20) * k, (y + s * 0.1) * k)], fill=255), c, col)
        for e in (-1, 1):
            c = fill(size, lambda d, k: d.line([((x + e * s * 0.10) * k, y * k), ((x + e * s * (0.34 if e == (-1) ** i else 0.12)) * k, (y + s * 0.95) * k)], fill=255, width=int(s * 0.17 * k)), c, col); c = fill(size, lambda d, k: d.line([((x + e * s * 0.15 + lean * s * 0.45) * k, (y - s * 1.08) * k), ((x + e * w * 0.085) * k, (y - s * (0.62 + 0.25 * math.sin(i * 2))) * k)], fill=255, width=int(s * 0.14 * k)), c, col)
    c = lay_on(c, paint(size, "DANS", (w * 0.12, h * 0.275, w * 0.88, h * 0.455), 14, 0.18), "#f1c64f"); c = lay_on(c, paint(size, "PÅ BRYGGAN", (w * 0.12, h * 0.755, w * 0.88, h * 0.85), 15, 0.16), "#f6eedd"); return lay_on(c, type_(size, "Varje kväll tills bandet tröttnar", (w * 0.08, h * 0.89, w * 0.92, h * 0.94), "InterDisplay-Medium.otf"), "#8cc7b8")


def p_radio(c, size):
    w, h = size; c = c * 0 + lin("#e2654a")
    for i in range(5):
        q = w * (0.80 - 0.15 * i); c = fill(size, lambda d, k: d.ellipse([(w * 0.5 - q / 2) * k, (h * 0.56 - q / 2) * k, (w * 0.5 + q / 2) * k, (h * 0.56 + q / 2) * k], fill=255), c, ["#e98b5c", "#f0b56f", "#f6dba0", "#f6ead2", "#1e3a5c"][i])
    c = fill(size, lambda d, k: d.polygon([(w * 0.47 * k, h * 0.56 * k), (w * 0.53 * k, h * 0.56 * k), (w * 0.60 * k, h * 0.83 * k), (w * 0.40 * k, h * 0.83 * k)], outline=255, width=int(3 * k)), c, "#1e3a5c"); c = lay_on(c, paint(size, "RADIO SALTVIK", (w * 0.07, h * 0.055, w * 0.93, h * 0.15), 17, 0.17), "#f6ead2"); c = lay_on(c, paint(size, "98,6", (w * 0.26, h * 0.165, w * 0.74, h * 0.28), 18, 0.17), "#1e3a5c"); return lay_on(c, type_(size, "Lugn och fin. Mest vågor.", (w * 0.10, h * 0.875, w * 0.90, h * 0.935), "InterDisplay-SemiBold.otf"), "#f6ead2")


def p_glass(c, size):
    w, h = size; c = c * 0 + lin("#f5c9c4"); c = fill(size, lambda d, k: d.polygon([(w * 0.33 * k, h * 0.52 * k), (w * 0.67 * k, h * 0.52 * k), (w * 0.50 * k, h * 0.84 * k)], fill=255), c, "#c98b45")
    for i in range(6):
        c = fill(size, lambda d, k: d.line([((w * 0.33 + w * 0.34 * i / 6) * k, h * 0.52 * k), ((w * 0.50 + w * 0.02 * (i - 3)) * k, h * 0.84 * k)], fill=150, width=int(1.4 * k)), c, "#9a6428")
    for x, y, q, col in ((0.385, 0.475, 0.115, "#e2654a"), (0.615, 0.475, 0.115, "#f6eedd"), (0.50, 0.44, 0.12, "#8cc7b8"), (0.43, 0.365, 0.105, "#f1c64f"), (0.575, 0.36, 0.105, "#b86b8f"), (0.50, 0.295, 0.10, "#7a4a30"), (0.505, 0.235, 0.075, "#7fb3c4")):
        c = fill(size, lambda d, k: d.ellipse([(x - q) * w * k, (y * h - q * w) * k, (x + q) * w * k, (y * h + q * w) * k], fill=255), c, col); c = fill(size, lambda d, k: d.arc([(x - q * 0.7) * w * k, (y * h - q * 0.7 * w) * k, (x + q * 0.7) * w * k, (y * h + q * 0.7 * w) * k], 200, 260, fill=170, width=int(3 * k)), c, "#ffffff", 0.8)
    c = lay_on(c, paint(size, "GLASS", (w * 0.13, h * 0.03, w * 0.87, h * 0.16), 21, 0.18), "#a8323a"); return lay_on(c, type_(size, "Sju sorter. Alla goda.", (w * 0.10, h * 0.885, w * 0.90, h * 0.945), "InterDisplay-SemiBold.otf"), "#a8323a")


def p_katt(c, size):
    w, h = size; ink = "#2b2a2c"; c = fill(size, lambda d, k: d.rectangle([w * 0.10 * k, h * 0.215 * k, w * 0.90 * k, h * 0.655 * k], outline=255, width=int(2 * k)), c, ink)   # the frame of a photograph with nobody in it
    c = fill(size, lambda d, k: d.rectangle([w * 0.11 * k, h * 0.222 * k, w * 0.89 * k, h * 0.648 * k], fill=255), c, "#c9c2b2"); c = fill(size, lambda d, k: d.rectangle([w * 0.11 * k, h * 0.53 * k, w * 0.89 * k, h * 0.648 * k], fill=255), c, "#a39a88"); c = fill(size, lambda d, k: d.polygon([(w * 0.40 * k, h * 0.555 * k), (w * 0.60 * k, h * 0.555 * k), (w * 0.64 * k, h * 0.612 * k), (w * 0.36 * k, h * 0.612 * k)], fill=255), c, "#5f7f94"); c = fill(size, lambda d, k: d.ellipse([w * 0.40 * k, h * 0.543 * k, w * 0.60 * k, h * 0.567 * k], fill=255), c, "#3c3b3a")
    c = fill(size, lambda d, k: d.line([(w * (0.66 + 0.09 * q) * k, h * (0.53 - 0.20 * q + 0.03 * math.sin(q * 5)) * k) for q in np.linspace(0, 1, 30)], fill=255, width=int(6 * k), joint="curve"), c, "#6d665c"); c = lay_on(c, paint(size, "SETT KATTERNA?", (w * 0.07, h * 0.055, w * 0.93, h * 0.165), 23, 0.16), "#b13a2f"); c = lay_on(c, type_(size, "Alla sju är borta. Igen.", (w * 0.10, h * 0.69, w * 0.90, h * 0.755), "InterDisplay-SemiBold.otf"), ink); c = lay_on(c, type_(size, "De lyder inte sina namn.", (w * 0.10, h * 0.765, w * 0.90, h * 0.825), "InterDisplay-Medium.otf"), ink)
    for i in range(1, 9):   # slips to tear off, and somebody has
        c = fill(size, lambda d, k: d.line([(w * i / 9 * k, h * 0.875 * k), (w * i / 9 * k, h * k)], fill=255, width=int(1.2 * k)), c, ink)
    return fill(size, lambda d, k: d.line([(0, h * 0.875 * k), (w * k, h * 0.875 * k)], fill=255, width=int(1.2 * k)), c, ink)


# ---------------------------------------------------------------------- what hangs over a street

def lanterns():
    w, h = THINGS["lanterns"][:2]; size = (w, h); c = np.zeros((h, w, 3), F); a = np.zeros((h, w), F); line = lambda q: 5 + h * 0.20 * (1 - (2 * q - 1) ** 2)
    m = shape_px(size, lambda d, k: d.line([(q * w * k, line(q) * k) for q in np.linspace(0, 1, 80)], fill=255, width=int(2.3 * k))); c = lay_on(c, m, "#5b4b3a"); a = np.maximum(a, m)
    for i, col in enumerate(["#e86a4b", "#f3c552", "#f4ead6", "#6fb7ab", "#e98aa0"]):
        q = (i + 0.5) / 5; x = q * w; y = line(q) + h * 0.075; r = h * (0.245 if i % 2 else 0.275); body = shape_px(size, lambda d, k: d.ellipse([(x - r) * k, y * k, (x + r) * k, (y + r * 1.72) * k], fill=255)); hook = shape_px(size, lambda d, k: d.line([(x * k, line(q) * k), (x * k, (y + 2) * k)], fill=255, width=int(1.8 * k))); c = lay_on(c, hook, "#5b4b3a"); Y, X = np.mgrid[0:h, 0:w]; v = np.clip((Y - y) / (r * 1.72), 0, 1); u = (X - x) / np.maximum(r * np.sqrt(np.clip(1 - (2 * v - 1) ** 2, 1e-3, 1)), 1); paper = lin(col)[None, None] * (0.80 + 0.25 * np.exp(-((v - 0.55) / 0.35) ** 2) - 0.10 * np.abs(u))[..., None] * (1 - 0.13 * (np.cos(v * TAU * 8.5) > 0.80))[..., None]; c = c * (1 - body[..., None]) + np.clip(paper, 0, 0.86) * body[..., None]
        for e in (0.0, 1.0):
            cap = shape_px(size, lambda d, k: d.rounded_rectangle([(x - r * 0.36) * k, (y + e * r * 1.72 - 2.4) * k, (x + r * 0.36) * k, (y + e * r * 1.72 + 2.6) * k], 2 * k, fill=255)); c = lay_on(c, cap, "#3a3531"); a = np.maximum(a, cap)
        tail = shape_px(size, lambda d, k: d.line([(x * k, (y + r * 1.72) * k), (x * k, min(h - 2, y + r * 1.72 + h * 0.09) * k)], fill=255, width=int(3.0 * k))); c = lay_on(c, tail, "#c94f38"); a = np.maximum.reduce([a, body, hook, tail])
    return c, a


def bunting():
    w, h = THINGS["bunting"][:2]; size = (w, h); c = np.zeros((h, w, 3), F); a = np.zeros((h, w), F); r = rng(77); n = 14; Y, X = np.mgrid[0:h, 0:w]
    for i in range(n):
        x0, x1 = (i + 0.06) / n * w, (i + 0.94) / n * w; tip = h * r.uniform(0.86, 0.97); lean = r.normal(0, 3); m = shape_px(size, lambda d, k: d.polygon([(x0 * k, 5 * k), (x1 * k, 5 * k), (((x0 + x1) / 2 + lean) * k, tip * k)], fill=255)); col = ["#e2654a", "#f4ead6", "#2f7f86", "#f1c04b", "#8fb9d0", "#f4ead6", "#d9558a"][i % 7]; f = 0.94 + 0.09 * np.sin((X - x0) / (x1 - x0) * 5 + i) - 0.10 * (Y < 11); c = c * (1 - m[..., None]) + np.clip(lin(col)[None, None] * f[..., None], 0, 0.86) * m[..., None]; a = np.maximum(a, m)
    m = shape_px(size, lambda d, k: d.rectangle([0, 2.6 * k, w * k, 6.4 * k], fill=255)); return lay_on(c, m, "#e9dfc9"), np.maximum(a, m)


DRAW = {
    "bougain_a": lambda: bougain("bougain_a", 11, ["#d11f78", "#e23f95", "#c01a66", "#ea5aa6", "#d8307f"], "#f7f0dc"), "bougain_b": lambda: bougain("bougain_b", 12, ["#e8633a", "#f0824e", "#d94a2e", "#f39a63", "#e4553c"], "#f9efd2"), "bougain_c": lambda: bougain("bougain_c", 13, ["#f5eee4", "#efe2d6", "#f8f3ea", "#efd9da", "#e9e2d0"], "#e9d79a"),
    "leaves_a": lambda: leaves("leaves_a", 21, 15, 0.36, 0.17, 0.35, 1.25), "leaves_b": lambda: leaves("leaves_b", 22, 21, 0.40, 0.105, 0.55, 1.05), "creeper": creeper, "moss_hang": moss_hang, "fern": fern, "palm_leaf": palm_leaf, "big_leaf": big_leaf,
    "grass_a": lambda: tuft("grass_a", 81, 150, 0.50, ["#6f9438", "#83a544", "#5d8030", "#97ad54", "#b3b066"]), "grass_b": lambda: tuft("grass_b", 82, 120, 0.58, ["#a9a25c", "#c0b06a", "#8f9a4c", "#d0bf80", "#7d8f42"], None, 0.9),
    "flowers_a": lambda: tuft("flowers_a", 83, 110, 0.46, ["#6f9438", "#5d8030", "#83a544"], (["#f7f3e6", "#f3ecd6"], "#e9b233", 9, 0.022)), "flowers_b": lambda: tuft("flowers_b", 84, 110, 0.46, ["#5f8a34", "#4f7a2f", "#78a042"], (["#e4553c", "#e8703f", "#d93f56"], "#f1c64f", 5, 0.030)),
    "net": lambda: mesh_of("net", 91, 0.20, 0.017, 0.30, ["#d8c295", "#cbb283", "#e0cea6"], 0.012), "net_fish": lambda: mesh_of("net_fish", 92, 0.0667, 0.0045, 0.0, ["#cfe0da", "#b9d2ca", "#e3ece6"], 0.0025, 1.0, 2.6), "chain_link": lambda: mesh_of("chain_link", 93, 0.0625, 0.0042, 0.0, ["#c9ccc9", "#b7bbb9", "#d8dad6"], 0.0, 1.0, 0.0),
    "lanterns": lanterns, "bunting": bunting,
    "sign_bradgarden": lambda: sign("sign_bradgarden", "BRÄDGÅRDEN", "#1c6a70", "#f6ead2", "#e39a35", 101, 0.175, "#f6ead2", surfboards, (0.10, 0.17)), "sign_glass": lambda: sign("sign_glass", "GLASS", "#f4ead6", "#d9483c", "#f0b7ae", 102, 0.175, "#d9483c", cone, (0.06, 0.19), room=(66, 0)), "sign_fisk": lambda: sign("sign_fisk", "FISK", "#4f94ad", "#f7f0df", "#235a78", 103, 0.175, "#f7f0df", fish, (0.08, 0.19), room=(0, 128)),
    "sign_bageri": lambda: sign("sign_bageri", "BAGERI", "#e2a838", "#6d2f22", "#f6dd9a", 104, 0.170, "#6d2f22", bun, (0.05, 0.19), room=(84, 0)), "sign_tvatt": lambda: sign("sign_tvatt", "TVÄTT", "#eef1ea", "#2a6e96", "#b4d3dc", 105, 0.170, "#2a6e96", bubbles, (0.14, 0.15)), "sign_hotell": lambda: sign("sign_hotell", "HOTELL UTSIKTEN", "#d8604a", "#f8eed8", "#8f2f2c", 106, 0.165, "#f8eed8", None, (0.055, 0.22)),
    "sign_radio": lambda: sign("sign_radio", "RADIO SALTVIK", "#1e3557", "#f3c65a", "#0e1c33", 107, 0.165, "#f3c65a", on_air, (0.13, 0.22)), "sign_oppet": lambda: sign("sign_oppet", "ÖPPET", "#f4ead6", "#2f7d5a", None, 108, 0.17, "#2f7d5a", None, (0.10, 0.17), 0.8), "sign_stangt": lambda: sign("sign_stangt", "STÄNGT", "#f4ead6", "#b8433a", None, 109, 0.17, "#b8433a", None, (0.10, 0.17), 0.8),
    "sign_hyr": lambda: sign("sign_hyr", "HYR EN BRÄDA", "#f1c04b", "#1c5d66", "#fae6ae", 110, 0.165, "#1c5d66", None, (0.055, 0.19)), "sign_lugn": lambda: sign("sign_lugn", "LUGN OCH FIN", "#7fb8b0", "#fbf4e2", "#2f6f70", 111, 0.165, None, None, (0.06, 0.20), 1.05),
    "sign_krukor": lambda: sign("sign_krukor", "KRUKOR", "#f3e6cb", "#bf5a2a", "#efc3a0", 141, 0.170, "#bf5a2a", pot, (0.05, 0.19), room=(66, 0)), "sign_skradd": lambda: sign("sign_skradd", "SKRÄDDERI", "#1f4a38", "#f4ead6", "#0f2c20", 142, 0.160, "#f4ead6", scissors, (0.05, 0.17), room=(52, 0)),
    "sign_skola": lambda: enamel("sign_skola", "SKOLA", "#23538f", "#f5f3ea", 143, 0.9), "sign_badet": lambda: sign("sign_badet", "BADET", "#eceadd", "#3f7fa6", "#b9cfd6", 144, 0.170, "#6f9fb8", under("STÄNGT FÖR SÄSONGEN SEDAN 1986", (0.07, 0.72, 0.93, 0.87), "#5d8ca6", 5, 0.16), (0.10, 0.11), 1.12, room=(0, 0)),
    "sign_hopp": lambda: enamel("sign_hopp", "HOPP FÖRBJUDET", "#efede2", "#c23a30", 145, 1.2), "sign_ring": lambda: enamel("sign_ring", "RING INTE", "#efede2", "#c23a30", 146, 1.0, (0.09, 0.16, 0.91, 0.60), True, lambda c, size: lay_on(c, paint(size, "jo", (size[0] * 0.60, size[1] * 0.62, size[0] * 0.80, size[1] * 0.90), 9, 0.12, 0.22, 0.28, 2.5), "#28406e")),
    "mural_sill": mural, "lemon_a": lemon,
    "sign_tradtopp": lambda: sign("sign_tradtopp", "TRÄDTOPPARNA", "#234a30", "#f4ead6", "#12301d", 151, 0.160, None, crown, (0.045, 0.15), 1.08, room=(42, 0)), "sign_akvedukt": lambda: sign("sign_akvedukt", "AKVEDUKTEN", "#234a30", "#f4ead6", "#12301d", 152, 0.160, None, arches, (0.045, 0.19), 1.08, room=(64, 0)), "sign_duschen": lambda: sign("sign_duschen", "DUSCHEN", "#2f7f9a", "#f4f1e2", "#1b5468", 153, 0.165, None, drops, (0.05, 0.19), 1.08, room=(46, 0)),
    "sign_kok": lambda: sign("sign_kok", "KÖKET", "#dba637", "#40291b", "#f0d089", 154, 0.170, None, under("DEN SOM ÄTER DISKAR", (0.09, 0.70, 0.91, 0.88), "#40291b", 6, 0.15), (0.16, 0.08), 1.08), "sign_bibliotek": lambda: sign("sign_bibliotek", "BIBLIOTEK", "#7a2f35", "#f4ead6", "#4d1a20", 155, 0.165, None, under("TA EN, LÄMNA EN", (0.20, 0.72, 0.80, 0.89), "#f0d9b4", 7, 0.15), (0.07, 0.13), 1.08),
    "sign_entaget": lambda: enamel("sign_entaget", "EN I TAGET", "#efede2", "#c23a30", 156, 1.7), "sign_djup": lambda: enamel("sign_djup", "DJUPT. KALLT. KOM.", "#23538f", "#f5f3ea", 157, 1.1, (0.07, 0.22, 0.93, 0.78)), "sign_verkstad": lambda: sign("sign_verkstad", "KANOTER", "#2a7d7c", "#f4ead6", "#17504f", 158, 0.170, None, under("KLAR TILL SOMMAREN", (0.12, 0.71, 0.88, 0.88), "#f3dfae", 8, 0.15), (0.11, 0.11), 1.08),
    "street_storgatan": lambda: plate("street_storgatan", "Storgatan", 121), "street_trappgrand": lambda: plate("street_trappgrand", "Trappgränd", 122), "street_klockgatan": lambda: plate("street_klockgatan", "Klockgatan", 123), "street_skolgatan": lambda: plate("street_skolgatan", "Skolgatan", 124), "street_kajen": lambda: plate("street_kajen", "Kajen", 125),
    "poster_mormor": lambda: poster("poster_mormor", 131, p_mormor), "poster_sill": lambda: poster("poster_sill", 132, p_sill), "poster_dans": lambda: poster("poster_dans", 133, p_dans), "poster_radio": lambda: poster("poster_radio", 134, p_radio), "poster_glass": lambda: poster("poster_glass", 135, p_glass), "poster_katt": lambda: poster("poster_katt", 136, p_katt),
}


def lie(gap=6):
    """Where each thing lies in the picture. Those that have a place keep it; the new ones go where they fit best, the big ones first."""
    old = os.path.join(OUT, "cut.json"); at = {}
    if os.path.exists(old):
        with open(old) as f:
            for n, (u0, v0, u1, v1, _, _) in json.load(f).items():
                if n in THINGS and round((u1 - u0) * SIDE + 1) == THINGS[n][0]:
                    at[n] = (round(u0 * SIDE - 0.5), round((1 - v1) * SIDE - 0.5))
    def without(free, x, y, X, Y):
        new = []
        for a, b, c, d in free:
            if X <= a or x >= c or Y <= b or y >= d:
                new.append((a, b, c, d)); continue
            new += [q for q in ((a, b, x, d), (X, b, c, d), (a, b, c, y), (a, Y, c, d)) if q[2] - q[0] > 24 and q[3] - q[1] > 24]
        new = sorted(set(new)); return [q for q in new if not any(o != q and o[0] <= q[0] and o[1] <= q[1] and o[2] >= q[2] and o[3] >= q[3] for o in new)]
    room = [(gap, gap, SIDE, HIGH)]
    for n, (x, y) in at.items():
        room = without(room, x, y, x + THINGS[n][0] + gap, y + THINGS[n][1] + gap)
    late = [n for n in THINGS if n not in at]
    for go in range(600):
        r = rng(go); wild = 0.0 if go == 0 else 0.35; key = {n: -max(THINGS[n][:2]) * THINGS[n][go % 2] ** 0.25 * math.exp(r.normal(0, wild)) for n in late}; free = room; mine = {}
        for n in sorted(late, key=lambda n: (key[n], n)):
            w, h = THINGS[n][0] + gap, THINGS[n][1] + gap; fit = [f for f in free if f[2] - f[0] >= w and f[3] - f[1] >= h]
            if not fit:
                break
            f = min(fit, key=lambda f: (min(f[2] - f[0] - w, f[3] - f[1] - h), max(f[2] - f[0] - w, f[3] - f[1] - h), f[1], f[0])); mine[n] = f[:2]; free = without(free, f[0], f[1], f[0] + w, f[1] + h)
        if len(mine) == len(late):
            at.update(mine); print("filled:", round(100 * sum(THINGS[n][0] * THINGS[n][1] for n in at) / SIDE / HIGH), "%, try", go, len(late), "new"); return at
    raise SystemExit("the picture is full")


def main():
    at = lie(); C = np.zeros((HIGH, SIDE, 3), F); A = np.zeros((HIGH, SIDE), F); table = {}
    for n, (x, y) in at.items():
        w, h, wm, hm = THINGS[n]; c, a = DRAW[n](); C[y:y + h, x:x + w] = c * (a > 0.004)[..., None]; A[y:y + h, x:x + w] = a; e = 0.5 / SIDE
        table[n] = (round(x / SIDE + e, 5), round(1 - (y + h) / SIDE + e, 5), round((x + w) / SIDE - e, 5), round(1 - y / SIDE - e, 5), wm, hm)
    # the colour runs on under what is clear, or every edge would have a dark line in it
    from scipy.ndimage import gaussian_filter
    full, k = C * A[..., None], A.copy(); out = np.where(A[..., None] > 0.5, C, 0); done = A > 0.5
    for s in (1.0, 2.0, 4.0, 9.0, 24.0):
        q = np.stack([gaussian_filter(full[..., i], s) for i in range(3)], -1); w = gaussian_filter(k, s); new = (~done) & (w > 0.01); out[new] = (q / np.maximum(w, 1e-4)[..., None])[new]; done |= new
    im = Image.fromarray(np.concatenate([np.round(srgb(out) * 255), np.round(np.clip(A, 0, 1) * 255)[..., None]], -1).astype(np.uint8), "RGBA"); p = os.path.join(OUT, "cut.png"); im.save(p + ".new", format="PNG", compress_level=4); os.replace(p + ".new", p)
    with open(os.path.join(OUT, "cut.json"), "w") as f:
        json.dump(table, f, indent=0)
    into_kit(table); print(len(table), "things")


def into_kit(table):
    """Writes the table into kit.py, between its two marks."""
    p = os.path.join(HERE, "kit.py"); s = open(p, encoding="utf8").read(); a, b = "# CUT begins", "# CUT ends"
    if a not in s:
        return print("kit.py has no place for the table yet")
    rows = "".join(f'    "{n}": ({", ".join(str(v) for v in table[n])}),\n' for n in THINGS); new = re.sub(re.escape(a) + r".*?\n.*?" + re.escape(b), lambda m: f"{a}: written by cutouts.py\nCUT = {{\n{rows}}}\n{b}", s, flags=re.S)
    if new != s:
        with open(p + ".new", "w", encoding="utf8") as f:
            f.write(new)
        os.replace(p + ".new", p)


if __name__ == "__main__":
    main()
