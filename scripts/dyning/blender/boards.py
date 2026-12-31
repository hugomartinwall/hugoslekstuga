"""
The nine boards of Surferdude: what one saves up for.

    python boards.py [OUT_DIR] [--only=sillen,lagom] [--shapes=DIR] [--parts=DIR] [--keep=DIR] [--look=DIR]

Writes a file for each, OUT_DIR/board-ID.v1.glb (public/dyning by default):
nobody should have to wait for nine boards when he has one. `--only` some of
them. `--parts` keeps what was built in DIR, and `--shapes` takes the paint
from there and builds only the shapes again: seconds instead of minutes.
`--keep` leaves the painted sheets as pictures to look at, `--look` has
Blender's path tracer take a portrait of each. Deterministic: the same
script, the same boards.

A board is a real shape first: an outline drawn through a dozen points, a
rocker, a foil, rails that are round in front and hard by the tail, a hollow
under the feet, a tail that may be cut in two. Then it is painted, both
sides of it, in metres and nose up, the way one would paint a board on two
trestles. The paint is measured over the curve of the deck and not straight
down on it, so nothing is stretched on the rails.

A sheet holds the deck, the bottom and the fins side by side. There are two
of them: the colour, and what it is like to the touch (red how high it
stands, green how rough, blue how much of it is metal). render/boards.ts
hangs them on one material.

Axes as everywhere in the game: x to his left, y up, +z the nose. z = 0 lies
between his feet on every board and y = 0 is its bottom there, so a longer
one is longer in front of him. What the game has to know about the sizes is
in lib/dyning/content/boards.ts, and test/dyning/boards.test.ts holds the
two together.
"""
import io
import json
import math
import os
import pickle
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.ndimage import distance_transform_edt, gaussian_filter, zoom

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
TAU = 2 * math.pi

# Texels a metre, how much more finely it is painted than kept, and texels between two pictures on one sheet.
PX = 600
FINE = 3
GAP = 8


def rgb(c):
    return np.array([int(c[i : i + 2], 16) / 255 for i in (1, 3, 5)]) if isinstance(c, str) else np.asarray(c, float)


def mix(a, b, t):
    a, b = rgb(a), rgb(b)
    t = np.asarray(t, float)
    return a + (b - a) * (t[..., None] if t.ndim else t)


def S(x, a, b):
    """0 at a, 1 at b, smooth in between."""
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


# ------------------------------------------------------------------ shapes --


def through(P, n=900, round_ends=(True, True)):
    """A smooth line through points (z, half width). A round end is met at a right angle, as if the line went on on the other side."""
    P = np.asarray(P, float)
    Q = P
    if round_ends[0]:
        Q = np.vstack([P[1] * [1, -1], Q])
    if round_ends[1]:
        Q = np.vstack([Q, P[-2] * [1, -1]])
    t = np.r_[0, np.cumsum(np.sqrt(np.hypot(*np.diff(Q, axis=0).T)))]
    a, b = t[1] if round_ends[0] else t[0], t[-2] if round_ends[1] else t[-1]
    q = CubicSpline(t, Q)(np.linspace(a, b, n))
    q[:, 0] = np.maximum.accumulate(q[:, 0])
    q[:, 1] = np.maximum(q[:, 1], 0)
    return q


class Shape:
    """One board's body: where its deck, rails and bottom are, for any z."""

    def __init__(s, outline, thick, nose_up, tail_up, notch=None, crown=2.5, soft=2.0, apex=0.38, tuck=0.09, hollow=0.004, vee=0.002, thin=(0.22, 0.30), flat_tail=False):
        line = through(outline, round_ends=(notch is None, True))
        s.oz, s.ow = line[:, 0], line[:, 1]
        s.tail, s.nose = float(s.oz[0]), float(s.oz[-1])
        s.t0, s.nose_up, s.tail_up = thick, nose_up, tail_up
        s.crown, s.soft, s.apex, s.tuck, s.hollow, s.vee, s.thin = crown, soft, apex, tuck, hollow, vee, thin
        s.cut = None
        if notch:
            n = through(notch, 300, (False, False))
            s.nz, s.nw = n[:, 0], n[:, 1]
            s.cut = float(s.nz[-1])
        s.half = float(s.ow.max())
        # How far it is round the deck and round the bottom, from the middle to the outermost line of the rail.
        z = np.linspace(s.tail, s.nose, 500)
        s.lz = z
        s.reach = []
        for under in (False, True):
            u = np.linspace(0, 1, 160)[None, :] * np.ones((len(z), 1))
            x = u * s.w(z)[:, None]
            y = s.height(x, z[:, None], under)
            s.reach.append(np.hypot(np.diff(x, axis=1), np.diff(y, axis=1)).sum(1))

    def w(s, z):
        return np.interp(z, s.oz, s.ow)

    def inner(s, z):
        """Where the cut in the tail has its edge; nothing where there is none."""
        return np.zeros_like(np.asarray(z, float)) if s.cut is None else np.where(np.asarray(z) < s.cut, np.interp(z, s.nz, s.nw), 0.0)

    def rocker(s, z):
        z = np.asarray(z, float)
        return np.where(z > 0, s.nose_up * np.abs(z / s.nose) ** 2.6, s.tail_up * np.abs(z / s.tail) ** 2.3)

    def thick(s, z):
        z = np.asarray(z, float)
        n, t = s.thin
        return s.t0 * np.where(z > 0, 1 - (1 - n) * np.abs(z / s.nose) ** 2.5, 1 - (1 - t) * np.abs(z / s.tail) ** 2.8)

    def rail(s, z):
        """The height of its outermost line, as a share of the thickness: lower and harder towards the tail."""
        return s.apex * (1 - 0.5 * S(-np.asarray(z, float) / -s.tail, 0.35, 0.95))

    def height(s, x, z, under):
        x, z = np.broadcast_arrays(np.abs(np.asarray(x, float)), np.asarray(z, float))
        w = np.maximum(s.w(z), 1e-6)
        u = np.clip(x / w, 0, 1)
        t, y0, a = s.thick(z), s.rocker(z), s.rail(z)
        if under:
            tail = S(-z / -s.tail, 0.35, 0.95)
            k = 1 - s.tuck * (1 - 0.75 * tail)
            e = np.clip((u - k) / (1 - k), 0, 1)
            v = a * (1 - (1 - e**2.0) ** 0.5)
            inside = np.clip(u / k, 0, 1)
            feet = S(z, s.tail * 0.75, s.tail * 0.3) * S(z, s.nose * 0.85, s.nose * 0.35)
            y = y0 + t * v + s.hollow * feet * (1 - inside**2) - s.vee * tail * (1 - inside)
        else:
            v = a + (1 - a) * np.clip(1 - u**s.crown, 0, 1) ** (1 / s.soft)
            y = y0 + t * v
        # Where it is no wider than it is thick, at the tips, it rounds off to nothing.
        inn = s.inner(z)
        wide = np.where(inn > 0, (w - inn) / 2, w)
        e = np.clip(wide / (0.5 * t), 0, 1)
        mid = y0 + t * a
        return mid + (y - mid) * np.sqrt(np.clip(1 - (1 - e) ** 2, 0, 1))

    def stations(s, n, dense=0.80):
        """Where it is cut across: by the way along the outline, closer together at both ends."""
        d = np.r_[0, np.cumsum(np.hypot(np.diff(s.oz), np.diff(s.ow)))]
        t = np.linspace(0, 1, n)
        t = t - dense * np.sin(TAU * t) / TAU
        z = np.interp(t * d[-1], d, s.oz)
        if s.cut is not None:
            m = max(4, n // 5)
            z = np.r_[s.tail + (s.cut - s.tail) * (np.linspace(0, 1, m) ** 1.25), z[z > s.cut + 0.012]]
        return np.unique(np.round(z, 6))

    def over(s, x, z, under):
        """From straight across to round the curve: how far a point at x lies from the middle line, along the surface."""
        z = np.asarray(z, float)
        x = np.asarray(x, float)
        u = np.linspace(0, 1, 160)
        out = np.empty(np.broadcast(x, z).shape)
        xx, zz = np.broadcast_arrays(x, z)
        for i in range(zz.shape[0]):
            zi = zz[i, 0]
            wx = u * s.w(zi)
            wy = s.height(wx, zi, under)
            d = np.r_[0, np.cumsum(np.hypot(np.diff(wx), np.diff(wy)))]
            out[i] = np.sign(xx[i]) * np.interp(np.abs(xx[i]), wx, d)
        return out

    def length(s, z, under):
        return np.interp(z, s.lz, s.reach[1 if under else 0])


# ------------------------------------------------------------------- paint --


def noise(shape, cell, seed, octaves=4, stretch=(1.0, 1.0), gain=0.5):
    """Smooth noise, 0..1, mean a half. `cell` texels a lump, `stretch` along (z, x). Blurred grain, so it has no grid in it."""
    out = np.zeros(shape, np.float32)
    amp, total = 1.0, 0.0
    for o in range(octaves):
        fine = 2.6
        cz, cx = max(1.0, cell * stretch[0] / 2**o / fine), max(1.0, cell * stretch[1] / 2**o / fine)
        n = (int(shape[0] / cz) + 6, int(shape[1] / cx) + 6)
        g = np.random.default_rng(seed * 101 + o).random(n, np.float32)
        s_ = (fine * 0.40 * min(1.0, cell * stretch[0] / 2**o / fine), fine * 0.40 * min(1.0, cell * stretch[1] / 2**o / fine))
        g = gaussian_filter(g, s_, mode="wrap")
        g = (g - g.mean()) / max(float(g.std()), 1e-6)
        if cz > 1 or cx > 1:
            g = zoom(g, (shape[0] / (n[0] - 5), shape[1] / (n[1] - 5)), order=1 if max(cz, cx) < 2.5 else 3)
        g = g[: shape[0], : shape[1]]
        out[: g.shape[0], : g.shape[1]] += amp * g
        total += amp * amp
        amp *= gain
    # As wide as before: two thirds of it between .32 and .68.
    return np.clip(0.5 + 0.18 * out / math.sqrt(total), 0, 1)


def smooth_line(P, n=40, closed=False):
    """A curve through points, as many points as one likes."""
    P = np.asarray(P, float)
    if len(P) == 2 and not closed:
        return P[0] + (P[1] - P[0]) * np.linspace(0, 1, n)[:, None]
    if closed:
        P = np.vstack([P, P[:1]])
    t = np.r_[0, np.cumsum(np.sqrt(np.maximum(np.hypot(*np.diff(P, axis=0).T), 1e-9)))]
    return CubicSpline(t, P, bc_type="periodic" if closed else "natural")(np.linspace(0, t[-1], n))


def ribbon(P, w):
    """The outline of a stroke along P, `w` wide (one number, or one for each point). Its ends are round."""
    P = np.asarray(P, float)
    w = np.broadcast_to(np.asarray(w, float), (len(P),)) / 2
    d = np.gradient(P, axis=0)
    n = unit(np.stack([-d[:, 1], d[:, 0]], 1))
    a, b = P + n * w[:, None], P - n * w[:, None]
    out = [a]
    for i, sgn in ((-1, 1), (0, -1)):
        if w[i] > 1e-5:
            t = unit(d[i][None])[0] * sgn
            th = np.linspace(-math.pi / 2, math.pi / 2, 9)[1:-1]
            side = n[i] if i == -1 else -n[i]
            cap = P[i] + w[i] * (np.cos(th)[:, None] * t - np.sin(th)[:, None] * side)
            if i == -1:
                out.append(cap)
                out.append(b[::-1])
            else:
                out.append(cap)
        elif i == -1:
            out.append(b[::-1])
    return np.vstack(out)


def ring(x, z, r, n=48, rz=None, turn=0.0):
    th = np.linspace(0, TAU, n, endpoint=False)
    p = np.stack([np.cos(th) * r, np.sin(th) * (rz or r)], 1)
    c, s = math.cos(turn), math.sin(turn)
    return p @ np.array([[c, s], [-s, c]]) + [x, z]


def turned(P, a, at=(0, 0), k=1.0):
    c, s = math.cos(a), math.sin(a)
    return np.asarray(P, float) * k @ np.array([[c, s], [-s, c]]) + np.asarray(at, float)


class Sheet:
    """Something to paint on, in metres: x to the right, z up. Colour as it is seen (sRGB), and the touch of it."""

    def __init__(s, x0, x1, z0, z1):
        s.x0, s.z1 = x0, z1
        s.k = PX * FINE
        s.n = (int(round((z1 - z0) * PX)) * FINE, int(round((x1 - x0) * PX)) * FINE)
        s.X = (x0 + (np.arange(s.n[1], dtype=np.float32) + 0.5) / s.k)[None, :] * np.ones((s.n[0], 1), np.float32)
        s.Z = (z1 - (np.arange(s.n[0], dtype=np.float32) + 0.5) / s.k)[:, None] * np.ones((1, s.n[1]), np.float32)
        s.C = np.ones((*s.n, 3), np.float32)
        s.rough = np.full(s.n, 0.2, np.float32)
        s.metal = np.zeros(s.n, np.float32)
        # Millimetres over the glass.
        s.high = np.zeros(s.n, np.float32)
        s.edge = np.full(s.n, 9.0, np.float32)

    def base(s, colour, rough=0.16):
        s.C[:] = rgb(colour)
        s.rough[:] = rough

    def fbm(s, cell, seed, octaves=4, stretch=(1.0, 1.0)):
        return noise(s.n, cell * s.k, seed, octaves, stretch)

    def shape(s, polys, holes=()):
        """Which texels lie in any of these outlines: a window of the sheet, and a mask in it."""
        polys = [np.asarray(p, float) for p in ([polys] if np.ndim(polys[0]) == 1 else polys)]
        if not polys:
            return None
        lo = np.min([p.min(0) for p in polys], 0)
        hi = np.max([p.max(0) for p in polys], 0)
        c0, c1 = int((lo[0] - s.x0) * s.k) - 2, int((hi[0] - s.x0) * s.k) + 3
        r0, r1 = int((s.z1 - hi[1]) * s.k) - 2, int((s.z1 - lo[1]) * s.k) + 3
        c0, c1, r0, r1 = max(0, c0), min(s.n[1], c1), max(0, r0), min(s.n[0], r1)
        if c1 <= c0 or r1 <= r0:
            return None
        im = Image.new("L", (c1 - c0, r1 - r0), 0)
        d = ImageDraw.Draw(im)
        for group, v in ((polys, 1), (holes, 0)):
            for p in group:
                p = np.asarray(p, float)
                d.polygon([((x - s.x0) * s.k - c0, (s.z1 - z) * s.k - r0) for x, z in p], fill=v)
        return (slice(r0, r1), slice(c0, c1)), np.asarray(im, np.float32)

    def lay(s, where, colour, a=1.0, rough=None, metal=None, high=None):
        """Paint it on: `where` an outline, several, a mask over the whole sheet, or what `shape` gave. `colour` one, or one for each texel."""
        if where is None:
            return
        if isinstance(where, tuple):
            w, m = where
        elif isinstance(where, np.ndarray) and where.shape == s.n:
            w, m = (slice(None), slice(None)), where
        else:
            got = s.shape(where)
            if got is None:
                return
            w, m = got
        if callable(colour):
            colour = colour(s.X[w], s.Z[w])
        colour = rgb(colour)
        if colour.shape[:2] == s.n:
            colour = colour[w]
        if isinstance(a, np.ndarray) and a.shape == s.n:
            a = a[w]
        m = m * a
        s.C[w] += (colour - s.C[w]) * m[..., None]
        for f, v in ((s.rough, rough), (s.metal, metal), (s.high, high)):
            if v is not None:
                f[w] += (v - f[w]) * m

    def shade(s, k, w=(slice(None), slice(None))):
        """Lighter (over 1) or darker."""
        s.C[w] *= np.asarray(k, np.float32)[..., None]

    def stroke(s, P, w, colour, a=1.0, n=40, **touch):
        s.lay(ribbon(smooth_line(P, n), np.interp(np.linspace(0, 1, n), np.linspace(0, 1, np.size(w)), np.atleast_1d(w)) if np.size(w) > 1 else w), colour, a, **touch)

    def done(s):
        """As it is kept: every texel the mean of what was painted in it."""
        f = FINE
        less = lambda q: q.reshape(q.shape[0] // f, f, q.shape[1] // f, f, *q.shape[2:]).mean((1, 3))
        touch = np.stack([np.clip(0.5 + s.high / 2.4, 0, 1), np.clip(s.rough, 0.02, 1), np.clip(s.metal, 0, 1)], -1)
        return less(np.clip(s.C, 0, 1)), less(touch)


class Side(Sheet):
    """One side of a board, nose up, as one looks at it. `edge`: how far it is in from the outermost line of the rail."""

    def __init__(s, b, under):
        m = 0.012
        reach = max(b.reach[0].max(), b.reach[1].max()) + m
        reach = math.ceil(reach * PX) / PX
        super().__init__(-reach, reach, b.tail - m, b.nose + m)
        s.b, s.under, s.r = b, under, reach
        z = s.Z[:, 0]
        s.out = b.length(np.clip(z, b.tail, b.nose), under)[:, None].astype(np.float32)
        s.edge = s.out - np.abs(s.X)
        if b.cut is not None:
            q = b.over(b.inner(z)[:, None], np.clip(z, b.tail, b.nose)[:, None], under).astype(np.float32)
            s.edge = np.where(z[:, None] < b.cut, np.minimum(s.edge, np.abs(s.X) - q), s.edge)
        # Straight from the outline: how far it is to the nearest rail, any way one goes.
        inside = s.edge > 0
        s.near = np.where(inside, distance_transform_edt(np.pad(inside, 1))[1:-1, 1:-1] / s.k, s.edge).astype(np.float32)

    def line_in(s, at, w, colour, a=1.0, z0=-9, z1=9, **touch):
        """A pinline that runs with the rail, `at` in from it."""
        s.lay((np.abs(s.near - at) < w / 2) & (s.Z > z0) & (s.Z < z1), colour, a, **touch)

    def stringer(s, colour="#8d5f33", w=0.0042, a=0.9, at=0.0):
        g = 0.85 + 0.3 * s.fbm(0.004, 77, 2, (14, 1))
        s.lay(np.abs(s.X - at) < w / 2, rgb(colour) * g[..., None], a)

    def lap(s, w, dark=0.86, seed=5, ragged=0.004):
        """Two layers of tinted glass lie over each other along the rail: it is darker there, and the edge was cut by hand."""
        q = w + ragged * (s.fbm(0.05, seed, 3) - 0.5) * 2
        s.shade(1 - (1 - dark) * S(q - s.near, -0.0012, 0.0012))

    def pools(s, depth=0.1, seed=3, cell=0.16):
        """Tinted resin is never quite even."""
        n = s.fbm(cell, seed, 5, (1.8, 1.0))
        s.shade(1 + depth * (n - 0.5) * 2)

    def wax(s, zones, colour="#ece6d6", a=0.42, seed=11, sand=0.0, worn=(), matt=0.46):
        """Rubbed on in small circles over years: a milky film with lumps in it, matt. `zones` (z from, z to, half width).
        A new board has a thin coat that thins out to nothing: with an edge, and all of it `matt`, it looks like a stain."""
        m = np.zeros(s.n, np.float32)
        for z0, z1, w in zones:
            soft = 0.07 * (s.fbm(0.07, seed + 7, 3) - 0.5)
            run = 0.10 if sand else 0.26
            m = np.maximum(m, S(s.Z + soft, z0, z0 + run) * S(s.Z + soft, z1, z1 - run) * S(np.abs(s.X) + soft, w, w - (0.06 if sand else 0.12)))
        for x, z, rx, rz in worn:
            m *= 1 - 0.6 * np.exp(-(((s.X - x) / rx) ** 2 + ((s.Z - z) / rz) ** 2))
        lump = S(noise(s.n, 0.0085 * s.k, seed, 2), 0.40, 0.70)
        big = s.fbm(0.08, seed + 1, 3)
        film_ = m * (0.35 + 0.65 * S(big, 0.25, 0.7))
        k = film_ * (0.42 + 0.58 * lump)
        s.lay(k, rgb(colour) * (0.95 + 0.07 * lump)[..., None], a)
        s.rough += (matt - s.rough) * np.clip(film_ * 0.8 + k * 0.3, 0, 1)
        s.high += 0.8 * film_ * lump
        if sand:
            r = np.random.default_rng(seed + 3).random(s.n, np.float32)
            g = (zoom(np.random.default_rng(seed + 4).random((s.n[0] // 3 + 1, s.n[1] // 3 + 1), np.float32), 3, order=0)[: s.n[0], : s.n[1]] > 1 - 0.05 * sand) & (r > 0.12)
            s.lay(g * k, mix("#6e5a40", "#c9b48b", r), 0.8)
            s.lay(film_ * (0.55 + 0.45 * S(big, 0.3, 0.8)), "#a39a86", 0.40 * sand)

    def weave(s, k=0.02):
        """The cloth in the glass, only just there."""
        s.shade(1 + k * np.sign(np.sin(s.X * TAU / 0.006) * np.sin(s.Z * TAU / 0.006)) * 0.5)

    def pad(s, z0, z1, wide, dark="#24272e", light="#3a3f49", kick="#24272e", pieces=3, line=None):
        """The grip under his back foot: where the model has it, so the paint on it is the deck's own."""
        w = np.minimum(wide, s.b.w(s.Z[:, :1]) - 0.026) * (1 - 0.16 * S(s.Z[:, :1], z1 - 0.10, z1))
        m = (s.Z > z0) & (s.Z < z1) & (np.abs(s.X) < w)
        rib = 0.5 + 0.5 * np.cos(s.Z * TAU / 0.0125) * np.cos(s.X * TAU / 0.0125)
        speck = noise(s.n, 1.6 * FINE, 91, 1)
        col = mix(dark, light, S(rib, 0.25, 0.8)) * (0.9 + 0.2 * speck)[..., None]
        s.lay(m.astype(np.float32), col, 1.0, rough=0.9, high=0.0)
        s.high += np.where(m, 0.9 * S(rib, 0.25, 0.8), 0)
        if pieces == 3:
            s.lay(m & (np.abs(np.abs(s.X) - w * 0.345) < 0.004), "#0d0e11", 0.85)
        up = m & (s.Z < z0 + 0.075)
        s.lay(up.astype(np.float32), mix(kick, kick, 0.5) * (0.92 + 0.16 * speck)[..., None], 1.0)
        if line:
            s.lay(m & (np.abs(s.Z - (z0 + 0.080)) < 0.003), line, 1.0)
        # What the edge of it keeps from the light.
        d = distance_transform_edt(~m) / s.k
        s.shade(np.where(m, 1.0, 1 - 0.45 * np.exp(-d / 0.0035)))


# ----------------------------------------------------------------- writing --
# Drawn by us, one stroke of the brush after another. x to the right, y up; small letters are 1 high.

LETTERS = {
    "a": (1.02, [[(0.76, 0.86), (0.44, 1.0), (0.12, 0.72), (0.1, 0.3), (0.32, 0.0), (0.62, 0.2), (0.8, 0.66)], [(0.84, 1.0), (0.78, 0.4), (0.86, 0.04), (1.0, 0.08)]]),
    "d": (1.02, [[(0.76, 0.86), (0.44, 1.0), (0.12, 0.72), (0.1, 0.3), (0.32, 0.0), (0.62, 0.2), (0.8, 0.66)], [(0.88, 1.85), (0.81, 0.9), (0.8, 0.3), (0.88, 0.03), (1.0, 0.08)]]),
    "e": (0.86, [[(0.12, 0.48), (0.5, 0.56), (0.72, 0.76), (0.5, 1.0), (0.2, 0.84), (0.09, 0.4), (0.34, 0.0), (0.8, 0.2)]]),
    "f": (0.62, [[(0.78, 1.66), (0.52, 1.82), (0.36, 1.4), (0.3, 0.5), (0.2, -0.45)], [(0.06, 0.95), (0.62, 1.02)]]),
    "g": (0.98, [[(0.76, 0.86), (0.44, 1.0), (0.12, 0.72), (0.1, 0.32), (0.32, 0.02), (0.62, 0.22), (0.8, 0.66)], [(0.84, 1.0), (0.8, 0.2), (0.7, -0.48), (0.38, -0.68), (0.08, -0.5)]]),
    "i": (0.44, [[(0.16, 1.0), (0.12, 0.35), (0.2, 0.02), (0.38, 0.1)], [(0.2, 1.44), (0.23, 1.5)]]),
    "k": (0.84, [[(0.18, 1.85), (0.1, 0.0)], [(0.7, 1.0), (0.38, 0.66), (0.14, 0.5)], [(0.3, 0.6), (0.52, 0.22), (0.82, 0.02)]]),
    "l": (0.46, [[(0.22, 1.85), (0.13, 0.6), (0.2, 0.02), (0.4, 0.1)]]),
    "m": (1.34, [[(0.14, 1.0), (0.1, 0.0)], [(0.11, 0.55), (0.34, 0.98), (0.56, 0.86), (0.54, 0.0)], [(0.55, 0.55), (0.8, 0.98), (1.04, 0.86), (1.02, 0.25), (1.12, 0.02), (1.28, 0.1)]]),
    "n": (0.96, [[(0.14, 1.0), (0.1, 0.0)], [(0.11, 0.55), (0.4, 0.98), (0.66, 0.86), (0.64, 0.25), (0.74, 0.02), (0.9, 0.1)]]),
    "o": (0.94, [[(0.46, 1.0), (0.12, 0.72), (0.12, 0.26), (0.42, 0.0), (0.78, 0.28), (0.78, 0.74), (0.46, 1.0)]]),
    "r": (0.68, [[(0.14, 1.0), (0.1, 0.0)], [(0.11, 0.5), (0.34, 0.92), (0.64, 0.92)]]),
    "s": (0.76, [[(0.66, 0.86), (0.4, 1.0), (0.16, 0.8), (0.4, 0.53), (0.64, 0.26), (0.38, 0.0), (0.08, 0.14)]]),
    "t": (0.68, [[(0.36, 1.5), (0.28, 0.4), (0.38, 0.02), (0.6, 0.12)], [(0.06, 1.0), (0.62, 1.06)]]),
    "u": (0.98, [[(0.12, 1.0), (0.1, 0.38), (0.3, 0.0), (0.6, 0.22), (0.74, 0.62)], [(0.78, 1.0), (0.74, 0.3), (0.84, 0.02), (0.96, 0.1)]]),
    "v": (0.82, [[(0.08, 1.0), (0.2, 0.5), (0.36, 0.0)], [(0.36, 0.0), (0.6, 0.5), (0.74, 1.02)]]),
    "x": (0.84, [[(0.08, 0.98), (0.3, 0.72), (0.52, 0.2), (0.78, 0.04)], [(0.74, 1.0), (0.4, 0.5), (0.06, 0.0)]]),
    "B": (1.0, [[(0.2, 1.7), (0.12, 0.0)], [(0.02, 1.5), (0.46, 1.76), (0.82, 1.46), (0.62, 1.02), (0.22, 0.92)], [(0.4, 0.94), (0.86, 0.78), (0.86, 0.3), (0.5, 0.0), (0.04, 0.1)]]),
    "G": (1.14, [[(0.98, 1.36), (0.7, 1.74), (0.26, 1.5), (0.08, 0.8), (0.3, 0.08), (0.74, 0.06), (1.0, 0.5), (1.02, 0.8)], [(0.6, 0.78), (1.12, 0.84)]]),
    "L": (0.9, [[(0.3, 1.74), (0.2, 0.9), (0.08, 0.08), (0.4, 0.04), (0.88, 0.12)]]),
    "M": (1.46, [[(0.06, 0.0), (0.16, 0.8), (0.24, 1.7)], [(0.24, 1.7), (0.46, 0.9), (0.66, 0.36)], [(0.66, 0.36), (0.96, 1.1), (1.22, 1.72)], [(1.22, 1.72), (1.22, 0.7), (1.3, 0.04), (1.44, 0.1)]]),
    "P": (0.96, [[(0.2, 1.7), (0.12, 0.0)], [(0.02, 1.5), (0.5, 1.76), (0.9, 1.42), (0.7, 0.9), (0.2, 0.8)]]),
    "S": (0.98, [[(0.88, 1.46), (0.56, 1.76), (0.2, 1.46), (0.4, 1.02), (0.78, 0.68), (0.78, 0.2), (0.42, -0.02), (0.02, 0.26)]]),
    "T": (0.98, [[(0.0, 1.56), (0.4, 1.72), (1.04, 1.7)], [(0.56, 1.7), (0.46, 0.8), (0.42, 0.0)]]),
}


def writing(word, at, size, turn=0.0, weight=0.17, lean=0.16):
    """The outlines of a word, its middle at `at`, small letters `size` high."""
    x, strokes = 0.0, []
    for c in word:
        wide, parts = LETTERS[c]
        strokes += [np.asarray(p, float) + [x, 0] for p in parts]
        x += wide + 0.09
    out = []
    for p in strokes:
        q = smooth_line(p, 34)
        q = np.stack([q[:, 0] - x / 2 + lean * q[:, 1], q[:, 1] - 0.5], 1)
        d = np.gradient(q, axis=0)
        # A flat brush: fat down, thin across.
        fat = weight * (0.72 + 0.5 * np.abs(unit(d)[:, 1]))
        taper = np.minimum(1, 0.62 + 2.4 * np.minimum(np.linspace(0, 1, 34), np.linspace(1, 0, 34)))
        out.append(turned(ribbon(q, fat * taper), turn, at, size))
    return out


# ------------------------------------------------------------ things to paint --


def drop(x, z, a, long, wide, bend=0.0, n=22):
    """The stroke folk painters live by: set down fat, lifted off thin. From (x, z) towards `a` (radians, 0 is right)."""
    t = np.linspace(0, 1, n)
    P = np.stack([t * long, bend * long * t**2], 1)
    w = wide * np.sqrt(np.clip(1 - t, 0, 1)) * (0.55 + 0.45 * np.minimum(1, t * 6))
    return turned(ribbon(P, w), a, (x, z))


def leaf(P, wide, n=30, fat=0.45):
    """A leaf along a line, and its two halves: whole, left, right."""
    q = smooth_line(P, n)
    t = np.linspace(0, 1, n)
    w = wide * (t**fat * (1 - t) ** (1 - fat)) / (fat**fat * (1 - fat) ** (1 - fat))
    d = unit(np.gradient(q, axis=0))
    m = np.stack([-d[:, 1], d[:, 0]], 1)
    a, b = q + m * (w / 2)[:, None], q - m * (w / 2)[:, None]
    return np.vstack([a, b[::-1]]), np.vstack([a, q[::-1]]), np.vstack([q, b[::-1]])


def petals(x, z, r, n, deep=0.24, turn=0.0, sharp=1.0, m=240):
    """A flower's outline with n lobes."""
    th = np.linspace(0, TAU, m, endpoint=False)
    k = np.abs(np.cos((th - turn) * n / 2)) ** sharp
    q = r * (1 - deep + deep * k)
    return np.stack([x + q * np.cos(th), z + q * np.sin(th)], 1)


def heart(x, z, r, turn=0.0):
    t = np.linspace(0, TAU, 60, endpoint=False)
    p = np.stack([16 * np.sin(t) ** 3, 13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)], 1) / 17
    return turned(p, turn, (x, z), r)


def both(P):
    """And the same on the other side of the stringer."""
    return [np.asarray(P, float), np.asarray(P, float) * [-1, 1]]


# ------------------------------------------------------------------- Gamla --


def gamla(b, deck, under, fins):
    """His old one: a low sun over swell, once bright, and a coral nose. Yellowed, mended, waxed a thousand times."""
    cream, coral, ink = "#ecdcb0", "#e0785a", "#29626a"
    for s in (deck, under):
        s.base(cream, 0.24)
    s = deck
    X, Z = s.X, s.Z
    # The nose was dipped in coral, with a thin line of it following.
    bow = 0.16 * (X / 0.26) ** 2
    s.lay((Z - bow * 0.9 > 0.655).astype(np.float32), coral)
    s.lay((np.abs(Z - bow * 0.9 - 0.61) < 0.007).astype(np.float32), coral)
    # The sun half down, and the swell coming in under it.
    s.lay(ring(0, -0.055, 0.166, 90), mix("#f0b85c", "#e08a52", S(-Z, -0.12, 0.2)))
    for colour, z, lift, ph, n in (("#9ccabb", -0.14, 0.0125, 0.1, 1.1), ("#5fae a6".replace(" ", ""), -0.26, 0.017, 0.42, 1.25), ("#3b8a8a", -0.405, 0.021, 0.75, 1.1), (ink, -0.59, 0.025, 0.2, 1.2)):
        a = (X / 0.52 * n + ph) * TAU
        top = z + lift * (np.sin(a) + 0.26 * np.sin(2 * a + 0.9))
        s.lay((Z < top).astype(np.float32), colour)
        s.lay((np.abs(Z - top) < 0.0021).astype(np.float32), "#fff3df", 0.5)
    s.stringer("#8a5c30")
    s = under
    X, Z = s.X, s.Z
    s.base(coral, 0.3)
    s.lay(((np.hypot(X, Z - 0.33) < 0.15) & (Z > 0.30)).astype(np.float32), cream)
    for q, th, half in ((0.262, 0.010, 0.15), (0.216, 0.012, 0.128), (0.164, 0.014, 0.094), (0.106, 0.016, 0.05)):
        s.lay(((np.abs(Z - q - 0.0085 * np.cos(X * 52)) < th) & (np.abs(X) < half)).astype(np.float32), cream)
    s.line_in(0.05, 0.008, "#f0c36a", z0=-0.55)
    s.stringer("#8a5c30")
    s.lay(writing("Gamla", (0.0, -0.36), 0.03), "#fff3df", 0.92)

    # Fifteen summers. The sun has bleached the paint and tanned the glass, most where nobody stood.
    for s, seed in ((deck, 21), (under, 51)):
        X, Z = s.X, s.Z
        blotch = s.fbm(0.22, seed, 5)
        s.lay(np.clip(0.2 + 0.36 * blotch, 0, 1), "#e6d2a0", 0.62)
        s.lay(S(0.085 - s.near, 0.0, 0.085) * (0.45 + 0.75 * blotch), "#b98a45", 0.36)
        s.shade(0.985 + 0.03 * s.fbm(0.005, seed + 1, 2, (10, 1)))
        # Scratches: along it, mostly.
        r = np.random.default_rng(seed)
        for i in range(120 if s is under else 46):
            x, z = r.uniform(-0.24, 0.24), r.uniform(b.tail + 0.05, b.nose - 0.05)
            l, a = r.uniform(0.02, 0.22), r.normal(math.pi / 2, 0.16)
            q = np.array([x, z]) + np.linspace(-0.5, 0.5, 6)[:, None] * l * [math.cos(a), math.sin(a)] + r.normal(0, 0.0012, (6, 2))
            s.lay(ribbon(q, r.uniform(0.0005, 0.0013)), "#fbf1d8" if r.random() < 0.6 else "#7d6238", r.uniform(0.12, 0.45), rough=0.55)

    # What was mended: cloth laid over, sanded, never the same colour again.
    def mended(s, x, z, rx, rz, turn, new, seed):
        q = ring(x, z, rx, 40, rz, turn)
        q += np.random.default_rng(seed).normal(0, 0.0022, q.shape)
        q = smooth_line(q[::3], 90, closed=True)
        w, m = s.shape(q)
        soft = gaussian_filter(m, 0.0016 * s.k)
        s.lay((w, soft), new, 0.8, rough=0.42)
        gx = np.sign(np.sin(s.X[w] * TAU / 0.0055 + seed) * np.sin(s.Z[w] * TAU / 0.0055))
        s.shade(1 + 0.035 * gx * soft, w)
        rim = np.abs(soft - 0.5) < 0.24
        s.lay((w, rim.astype(np.float32)), "#a57a3e", 0.42)
        r = np.random.default_rng(seed + 1)
        for _ in range(5):
            a = r.uniform(0, TAU)
            p = np.array([x, z]) + [0.7 * rx * math.cos(a), 0.7 * rz * math.sin(a)]
            path = [p]
            for _ in range(6):
                a += r.normal(0, 0.5)
                path.append(path[-1] + r.uniform(0.004, 0.012) * np.array([math.cos(a), math.sin(a)]))
            s.lay(ribbon(np.array(path), np.linspace(0.0011, 0.0003, 7)), "#4e3a20", 0.62)

    mended(deck, 0.196, 0.36, 0.036, 0.07, 0.25, "#efe6cc", 3)
    mended(deck, -0.215, -0.16, 0.03, 0.055, -0.1, "#d8c48e", 4)
    mended(deck, -0.05, 0.86, 0.04, 0.05, 0.4, "#f3e9d2", 5)
    mended(under, -0.20, 0.42, 0.045, 0.085, 0.3, "#efe3c4", 6)
    mended(under, 0.12, 0.66, 0.05, 0.04, 0.0, "#e9d6a8", 7)
    mended(under, 0.21, -0.22, 0.03, 0.09, 0.1, "#f1e9d6", 8)
    # And once with tape, because the waves were good.
    for s, side in ((deck, 1), (under, -1)):
        t = ((s.X * side > 0.0) & (np.abs(s.Z - 0.60 - 0.28 * (np.abs(s.X) - 0.16)) < 0.024) & (s.near < 0.052 + 0.002 * np.sin(s.Z * 900))).astype(np.float32)
        s.lay(t, mix("#9aa0a4", "#c9cdce", s.fbm(0.006, 61, 2, (1, 6))), 1.0, rough=0.36, metal=0.35, high=0.3)

    s = deck
    feet = ((0.03, 0.30, 0.10, 0.06), (0.0, -0.36, 0.1, 0.05))
    # Where he has stood, the deck has given in a little.
    for x, z, rx, rz in feet:
        s.shade(1 - 0.10 * np.exp(-(((s.X - x) / rx) ** 2 + ((s.Z - z) / rz) ** 2)))
    s.wax(((-0.40, 0.54, 0.20),), "#cfc7b2", 0.62, 31, sand=1.0, worn=feet, matt=0.64)
    s.pad(-0.835, -0.42, 0.150, "#33353a", "#565960", "#4a4c52")
    # One third of the grip came off at Strupen. The new one was what there was.
    w = np.minimum(0.150, b.w(s.Z[:, :1]) - 0.026) * (1 - 0.16 * S(s.Z[:, :1], -0.52, -0.42))
    new = (s.Z > -0.835) & (s.Z < -0.42) & (s.X > w * 0.36) & (s.X < w)
    rib = 0.5 + 0.5 * np.cos(s.Z * TAU / 0.0125) * np.cos(s.X * TAU / 0.0125)
    s.lay(new.astype(np.float32), mix("#2c6f93", "#4b94b5", S(rib, 0.25, 0.8)))
    for f in fins:
        f.base("#e9c06a", 0.35)
        f.lay(S(f.D, 0.25, 0.75), "#d8694a")
        f.shade(0.9 + 0.2 * f.fbm(0.05, 9, 4))


# ------------------------------------------------------------------ Bordet --


def bordet(b, deck, under, fins):
    """The table: a checked cloth with a lace edge, somebody's coffee and a bun. Seen from below it is pine, with what one finds under tables."""
    pine, dark = "#e3b777", "#b57f43"

    def planks(s, seams, seed):
        g = s.fbm(0.012, seed, 4, (26, 1))
        wob = 0.012 * (s.fbm(0.3, seed + 1, 3, (2.5, 1)) - 0.5)
        year = 0.5 + 0.5 * np.sin((s.X + wob * 4) * TAU / 0.021 + 5 * np.round(np.interp(s.X[0], seams, np.arange(len(seams))))[None, :])
        c = mix(pine, dark, np.clip(0.52 * year**3 + 0.42 * (g - 0.35), 0, 1))
        s.C[:] = c
        for q in seams[1:-1]:
            s.shade(1 - 0.55 * np.exp(-(((s.X - q) / 0.0016) ** 2)))
        r = np.random.default_rng(seed)
        for _ in range(9):
            x, z, k = r.uniform(-0.25, 0.25), r.uniform(b.tail + 0.1, b.nose - 0.1), r.uniform(0.007, 0.013)
            d = np.hypot((s.X - x), (s.Z - z) * 0.62)
            s.lay(S(k * 2.4 - d, 0, k * 1.6) * 0.75, mix("#9a6431", "#6d4220", 0.5 + 0.5 * np.sin(d * 1500)))
        s.rough[:] = 0.34

    planks(deck, [-0.3, -0.1, 0.1, 0.3], 41)
    s = deck
    X, Z, near = s.X, s.Z, s.near
    # Lace: a scalloped edge with holes in it.
    along = np.where(np.abs(X) > 0.6 * s.out, Z, X)
    wave = 0.5 + 0.5 * np.abs(np.sin(along * math.pi / 0.034))
    edge = 0.030 + 0.012 * (1 - wave)
    lace = near > edge
    s.shade(1 - 0.35 * np.exp(-np.clip(edge - near, 0, 1) / 0.005) * (~lace))
    s.lay(lace.astype(np.float32), "#fbf7ec", rough=0.9)
    for off, r, k in ((0.0, 0.0044, 0.0545), (0.017, 0.0032, 0.0475)):
        q = (along + off) / 0.034
        hole = np.hypot((q - np.round(q)) * 0.034, near - k) < r
        s.lay(hole.astype(np.float32), mix(pine, dark, 0.4), 0.9)
    s.lay((np.abs(near - 0.0635) < 0.0011).astype(np.float32), "#d9cfb8")
    # The check.
    red = "#d9503f"
    p = 0.050
    cloth = near > 0.0675
    vx = (np.floor(X / (p / 2) + 0.5) % 2 == 0).astype(np.float32)
    vz = (np.floor(Z / (p / 2)) % 2 == 0).astype(np.float32)
    twill = 0.5 + 0.5 * np.sin((X + Z) * TAU / 0.0042)
    s.lay(cloth.astype(np.float32), mix("#fbf5e8", red, 0.5 * (vx + vz) * (0.94 + 0.12 * twill)), rough=0.88)
    s.lay((np.abs(near - 0.0675) < 0.0016).astype(np.float32), red)
    fold = s.fbm(0.16, 44, 3, (1.4, 1))
    s.shade(np.where(lace, 0.95 + 0.1 * fold, 1))
    # Pressed into squares in the cupboard, and it shows.
    for q in (-0.66, -0.1, 0.46, 1.02):
        s.shade(np.where(lace, 1 - 0.09 * np.exp(-(((Z - q) / 0.004) ** 2)) + 0.05 * np.exp(-(((Z - q - 0.007) / 0.005) ** 2)), 1))
    s.high += np.where(lace, 0.5 + 0.25 * twill, 0)

    def shadow(x, z, r, k=0.42):
        d = np.hypot(X - x + 0.008, Z - z + 0.012)
        s.shade(1 - k * S(r + 0.016 - d, 0, 0.03))

    # A plate with a bun on it.
    x0, z0 = -0.03, 0.74
    shadow(x0, z0, 0.118)
    s.lay(ring(x0, z0, 0.118, 120), "#fdfbf4", rough=0.14, high=0.6)
    d = np.hypot(X - x0, Z - z0)
    s.lay((np.abs(d - 0.1145) < 0.0036).astype(np.float32), "#2d5f9e")
    s.lay((np.abs(d - 0.104) < 0.0011).astype(np.float32), "#2d5f9e")
    s.shade(1 - 0.10 * np.exp(-(((d - 0.080) / 0.005) ** 2)) + 0.03 * np.exp(-(((d - 0.087) / 0.004) ** 2)))
    s.shade(1 - 0.30 * S(0.071 - np.hypot(X - x0 + 0.004, Z - z0 + 0.007), 0, 0.014) * (d > 0.0))
    th = np.linspace(0, 5.6 * math.pi, 220)
    r_ = 0.0055 + 0.0555 * (th / th[-1]) ** 0.92
    bun = np.stack([x0 + r_ * np.cos(th), z0 + r_ * np.sin(th)], 1)
    s.lay(ring(x0, z0, 0.0635, 90), mix("#c97f35", "#9c5522", S(d, 0.03, 0.064)), rough=0.5)
    s.lay(ribbon(bun, 0.0165), lambda x, z: mix("#e4a552", "#c67d33", S(np.hypot(x - x0 - 0.012, z - z0 - 0.016), 0.0, 0.075)))
    s.lay(ribbon(bun + [0.0014, 0.0018], 0.006), "#f3c477", 0.65)
    s.lay(ribbon(np.stack([x0 + (r_ + 0.0082) * np.cos(th), z0 + (r_ + 0.0082) * np.sin(th)], 1), 0.0034), "#6d3514", 0.9)
    r = np.random.default_rng(8)
    for _ in range(64):
        a, k = r.uniform(0, TAU), 0.058 * math.sqrt(r.random())
        s.lay(ring(x0 + k * math.cos(a), z0 + k * math.sin(a), r.uniform(0.0016, 0.003), 6, turn=r.random() * 3), "#fffdf6", high=0.8)
    # Coffee, in the blue enamel mug.
    x1, z1 = 0.15, 0.51
    shadow(x1, z1, 0.050)
    s.lay(ribbon(smooth_line([(x1 + 0.036, z1 + 0.018), (x1 + 0.076, z1 + 0.022), (x1 + 0.070, z1 - 0.018), (x1 + 0.034, z1 - 0.022)], 40), 0.011), "#27548f", rough=0.14)
    s.lay(ring(x1, z1, 0.049, 90), "#2d5f9e", rough=0.14, high=0.8)
    s.lay(ring(x1, z1, 0.0445, 90), "#f6f2e6", rough=0.14)
    d = np.hypot(X - x1, Z - z1)
    s.lay(ring(x1, z1, 0.0405, 90), mix("#3b1f10", "#6b3d1e", S(d, 0.022, 0.041)), rough=0.06)
    s.stroke([(x1 - 0.026, z1 + 0.014), (x1 - 0.012, z1 + 0.027), (x1 + 0.008, z1 + 0.029)], (0.001, 0.005, 0.001), "#c99b6b", 0.8)
    # Where the mug stood before.
    for x, z, k in ((0.075, -0.30, 0.55), (-0.13, 0.16, 0.38)):
        d = np.hypot(X - x, Z - z) + 0.0016 * (s.fbm(0.02, 47, 3) - 0.5)
        s.lay(np.exp(-(((d - 0.0465) / 0.0022) ** 2)) * (0.45 + 0.9 * s.fbm(0.05, 48, 2)), "#7a4a22", k)
    # Crumbs.
    for _ in range(40):
        a, k = r.uniform(0, TAU), r.uniform(0.07, 0.22)
        s.lay(ring(x0 + k * math.cos(a), z0 + 0.9 * k * math.sin(a), r.uniform(0.0012, 0.0026), 5, turn=r.random() * 3), "#b87333", 0.9)
    s.shade(1 - 0.30 * S(0.004 - np.maximum(np.abs(X) - 0.076, np.abs(Z + 0.795) - 0.026), 0, 0.006))
    s.lay(((np.abs(X) < 0.076) & (np.abs(Z + 0.795) < 0.026)).astype(np.float32), "#fdf8ea", high=0.9)
    s.lay(((np.abs(np.abs(Z + 0.795) - 0.0215) < 0.0011) & (np.abs(X) < 0.076)).astype(np.float32), "#2d5f9e")
    s.lay(writing("Bordet", (0.0, -0.796), 0.0205), red)

    planks(under, [-0.31, -0.155, 0.0, 0.155, 0.31], 42)
    s = under
    X, Z = s.X, s.Z
    # Two battens hold it together.
    for z in (0.62, -0.32):
        d = np.abs(Z - z)
        bat = ((d < 0.045) & (s.near > 0.05)).astype(np.float32)
        s.shade(1 - 0.45 * np.exp(-np.clip(np.hypot(np.maximum(d - 0.045, 0), np.maximum(0.05 - s.near, 0)), 0, 1) / 0.006) * (1 - bat))
        s.lay(bat, mix("#d7a562", "#a3703a", np.clip(0.5 * (0.5 + 0.5 * np.sin((Z - z) * TAU / 0.013 + 2 * s.fbm(0.2, 5, 2))) ** 2 + 0.5 * s.fbm(0.012, 49, 3, (1, 22)), 0, 1)))
        s.shade(1 + bat * (0.14 * np.exp(-(((Z - z - 0.043) / 0.003) ** 2)) - 0.2 * np.exp(-(((Z - z + 0.043) / 0.003) ** 2))))
        for x in (-0.19, -0.06, 0.06, 0.19):
            s.lay(ring(x, z, 0.0055, 20), "#8b8f8f", metal=0.8, rough=0.35)
            s.lay(ribbon(np.array([(x - 0.0035, z - 0.001), (x + 0.0035, z + 0.001)]), 0.0013), "#35383a")
    # Somebody was here before, and somebody before him.
    s.lay(ribbon(smooth_line(np.vstack([heart(0.115, 0.20, 0.036), heart(0.115, 0.20, 0.036)[:1]]), 90), 0.0034), "#8a5526", 0.85, high=-0.7)
    s.stroke([(0.083, 0.165), (0.12, 0.202), (0.152, 0.238)], 0.0022, "#8a5526", 0.8)
    for x, z, k, c in ((-0.105, 0.35, 0.0125, "#ee8fae"), (-0.085, 0.342, 0.0095, "#e67f9f"), (0.05, -0.02, 0.0115, "#9ed3b8")):
        q = petals(x, z, k, 5, 0.18, turn=x * 40)
        s.shade(1 - 0.35 * S(k + 0.005 - np.hypot(X - x + 0.002, Z - z + 0.003), 0, 0.008))
        s.lay(q, c, rough=0.45, high=1.0)
        s.lay(ring(x - k * 0.25, z + k * 0.3, k * 0.32, 14), "#ffffff", 0.35)
    s.lay(writing("Bordet", (0.0, -0.62), 0.03), "#7d4a20", 0.9)
    s.stringer("#a77339", 0.003)
    for f in fins:
        f.base("#d9503f", 0.5)
        f.shade(0.94 + 0.12 * f.fbm(0.04, 9, 3))


# ------------------------------------------------------------------ Sillen --


def sillen(b, deck, under, fins):
    """The herring. The deck is the fish as a gull sees it, the bottom is what the gull left, on a plate with the trimmings."""
    s = deck
    X, Z = s.X, s.Z
    s.base("#173c4a", 0.13)
    q = np.clip(np.abs(X) / np.maximum(s.out, 0.02), 0, 1)
    hue = s.fbm(0.07, 71, 4, (3.0, 1))
    back = mix("#0e2c3b", "#1d5f6e", S(q, 0.0, 0.55))
    flank = mix("#7fb2bd", "#e6eef0", S(q, 0.6, 0.93))
    s.C[:] = back + (flank - back) * S(q + 0.05 * (hue - 0.5), 0.44, 0.66)[..., None]
    # Mother of pearl: green over the back, rose along the side.
    s.lay(np.exp(-(((q - 0.50) / 0.09) ** 2)) * hue, "#4fb7a0", 0.6)
    s.lay(np.exp(-(((q - 0.68) / 0.07) ** 2)) * (1 - hue), "#e4a9b4", 0.62)
    s.lay(np.exp(-(((q - 0.80) / 0.05) ** 2)) * hue, "#cfe0a8", 0.35)
    silver = S(q, 0.46, 0.7)
    s.metal[:] = 0.75 * silver
    s.rough[:] = 0.13 + 0.12 * silver
    # Scales, each lying over the one behind it. None on the head.
    p = 0.0195
    row = np.floor(Z / (p * 0.62))
    best = np.full(s.n, 9.0, np.float32)
    tone = np.zeros(s.n, np.float32)
    for dr in (0, 1, 2):
        rz = row + dr
        cx = (np.round(X / p + 0.5 * (rz % 2)) - 0.5 * (rz % 2)) * p
        d = np.hypot(X - cx, (Z - rz * p * 0.62) * 1.05) / (p * 0.62)
        hit = (d < 1) & (best > 8)
        best = np.where(hit, d, best)
        tone = np.where(hit, np.modf(np.abs(np.sin(cx * 9127.1 + rz * 311.7)) * 437.5)[0], tone)
    body = S(0.42 - Z, 0, 0.05) * S(Z, -0.75, -0.66)
    rim = S(best, 0.74, 0.98)
    s.shade(1 + body * (0.24 * (tone - 0.5) - 0.42 * rim * (0.4 + 0.6 * S(q, 0.1, 0.5)) + 0.16 * S(0.5 - best, 0, 0.5)))
    s.high += body * (0.45 * (1 - np.clip(best, 0, 1)) - 0.25 * rim)
    s.metal += body * 0.12 * tone
    # The gill covers, the mouth and the eyes.
    for k in (1, -1):
        gill = smooth_line([(0.012 * k, 0.47), (0.10 * k, 0.455), (0.175 * k, 0.40), (0.205 * k, 0.34)], 50)
        s.stroke(gill, (0.002, 0.009, 0.006), "#08202b", 0.75)
        s.stroke(gill + [0.0, 0.009], (0.001, 0.006, 0.003), "#d5e6e6", 0.55)
        s.stroke([(0.035 * k, 0.505), (0.10 * k, 0.495), (0.16 * k, 0.45)], (0.001, 0.004, 0.001), "#08202b", 0.5)
        ex, ez = 0.126 * k, 0.565
        d = np.hypot(X - ex, Z - ez)
        s.lay(ring(ex, ez, 0.034, 70), "#0a2733", 0.7)
        s.lay(ring(ex, ez, 0.030, 70), mix("#fff4cf", "#e3a93c", S(d, 0.012, 0.030)), rough=0.08, metal=0.3)
        s.lay(ring(ex, ez, 0.0165, 60), "#071015", rough=0.05)
        s.lay(ring(ex - 0.006, ez + 0.0075, 0.0052, 24), "#ffffff", metal=0.0)
        s.lay(ring(ex + 0.006, ez - 0.006, 0.0024, 16), "#ffffff", 0.7, metal=0.0)
        s.stroke([(0.0, 0.725), (0.028 * k, 0.712), (0.058 * k, 0.672)], (0.004, 0.0045, 0.001), "#071a22", 0.85)
        s.lay(ring(0.017 * k, 0.668, 0.0036, 14), "#071a22", 0.8)
    # A back fin laid flat, and the rays of the tail.
    fin = np.array([(0, 0.17), (0.026, 0.09), (0.030, 0.0), (0.017, -0.10), (0, -0.16), (-0.017, -0.10), (-0.030, 0.0), (-0.026, 0.09)])
    s.lay(smooth_line(fin, 90, closed=True), "#0a2430", 0.75)
    for i in range(9):
        z = 0.12 - i * 0.029
        for k in (1, -1):
            s.stroke([(0, z), (0.018 * k, z - 0.012), (0.024 * k * (1 - 0.06 * i), z - 0.034)], (0.0022, 0.0014, 0.0006), "#5fa3ad", 0.7)
    fan = S(-0.66 - Z, 0, 0.05)
    s.lay(fan, mix("#12323f", "#2f7483", S(q, 0.2, 0.9)), 0.9, metal=0.1)
    for k in (1, -1):
        for i in range(11):
            t = i / 10
            s.stroke([(0.012 * k, -0.66 + 0.004 * i), ((0.030 + 0.06 * t) * k, -0.75), ((0.050 + 0.155 * t) * k, -0.90 + 0.05 * t)], (0.0012, 0.0026, 0.0016), "#8cc3c6", 0.72)
    s.stringer("#0b2029", 0.003, 0.7)
    s.wax(((-0.42, 0.36, 0.16),), "#dfeeec", 0.13, 73)
    s.lay(writing("Sillen", (0.0, -0.585), 0.021), "#e8f2ee", 0.95, metal=0.0)

    s = under
    X, Z = s.X, s.Z
    s.base("#15506b", 0.15)
    s.pools(0.09, 74)
    s.lay(S(0.05 - s.near, -0.001, 0.001), "#f3efe2")
    s.lay((np.abs(s.near - 0.060) < 0.0016).astype(np.float32), "#f3efe2")
    s.lay((np.abs(s.near - 0.0245 - 0.007 * np.sin(Z * TAU / 0.05)) < 0.0034).astype(np.float32), "#2d6f9e")
    r = np.random.default_rng(12)

    # What it lay in: onion, carrot, dill, allspice, a bay leaf.
    def onion(x, z, k, flat, turn):
        for j, (w, c) in enumerate(((0.0046, "#f4eef5"), (0.0030, "#d9b9df"), (0.0024, "#f7f3f8"))):
            q = ring(x, z, k * (1 - 0.17 * j), 70, k * (1 - 0.17 * j) * flat, turn)
            s.lay(ribbon(np.vstack([q, q[:2]]), w), c, 0.93 - 0.16 * j)
        s.stroke(ring(x, z, k * 1.0, 70, k * flat, turn)[4:22], (0.0004, 0.0018, 0.0004), "#ffffff")

    def carrot(x, z, k):
        s.lay(petals(x, z, k, 9, 0.07, turn=x * 9), "#ef8a35")
        s.lay(petals(x, z, k * 0.80, 9, 0.08, turn=x * 9), "#f59f4a")
        s.lay(petals(x, z, k * 0.40, 6, 0.3, turn=x * 5), "#f7c069")
        for j in range(12):
            a = j * TAU / 12
            s.lay(ribbon(np.array([(x + k * 0.44 * math.cos(a), z + k * 0.44 * math.sin(a)), (x + k * 0.72 * math.cos(a), z + k * 0.72 * math.sin(a))]), (0.0016, 0.0005)), "#e27b28", 0.8)

    def dill(x, z, a, l):
        stem = smooth_line([(0, 0), (l * 0.5, l * 0.05), (l, -l * 0.04)], 30)
        s.lay(turned(ribbon(stem, np.linspace(0.0028, 0.0010, 30)), a, (x, z)), "#6fae4a")
        for i in range(9):
            p = stem[4 + i * 3 if 4 + i * 3 < 30 else 29]
            for k in (1, -1):
                L = l * 0.42 * (1 - 0.075 * i)
                th = k * (0.95 - 0.05 * i)
                tip = p + L * np.array([math.cos(th), math.sin(th)])
                s.lay(turned(ribbon(smooth_line([p, (p + tip) / 2 + [0.002, 0], tip], 12), np.linspace(0.0013, 0.0006, 12)), a, (x, z)), "#7dbb52")
                for f in np.linspace(0.25, 1.0, 6):
                    q = p + (tip - p) * f
                    for g in (th - 0.55, th + 0.55, th):
                        e = q + L * 0.26 * (1.15 - 0.6 * f) * np.array([math.cos(g), math.sin(g)])
                        s.lay(turned(ribbon(np.array([q, e]), (0.0011, 0.0005)), a, (x, z)), "#8dcb5e" if f > 0.5 else "#6fae4a")

    onion(-0.150, 0.20, 0.050, 0.82, 0.4)
    onion(0.150, -0.10, 0.056, 0.75, 2.2)
    onion(0.128, 0.375, 0.037, 0.9, 1.2)
    onion(-0.142, -0.42, 0.044, 0.7, 0.2)
    onion(-0.110, -0.335, 0.030, 0.85, 1.6)
    carrot(0.140, 0.12, 0.030)
    carrot(-0.150, -0.10, 0.033)
    carrot(0.130, -0.40, 0.027)
    dill(-0.150, 0.34, 1.05, 0.13)
    dill(0.165, -0.30, 1.9, 0.12)
    dill(-0.145, -0.29, 1.5, 0.11)
    dill(0.12, 0.22, 1.2, 0.10)
    for _ in range(34):
        x, z = r.uniform(-0.19, 0.19), r.uniform(-0.62, 0.52)
        if abs(x) > 0.055 and b.w(z) - abs(x) > 0.065:
            k = r.uniform(0.0042, 0.0064)
            s.lay(ring(x, z, k, 18), "#2b1a14" if r.random() < 0.5 else "#6b3a22")
            s.lay(ring(x - k * 0.3, z + k * 0.35, k * 0.3, 10), "#c9a58c", 0.7)
    whole, l_, r_ = leaf([(0.075, -0.52), (0.115, -0.565), (0.150, -0.63)], 0.040)
    s.lay(l_, "#5f7a3d")
    s.lay(r_, "#78934c")
    s.stroke([(0.070, -0.515), (0.115, -0.565), (0.150, -0.63)], (0.0026, 0.0008), "#c8d191")

    # The bones.
    bone, shade_ = "#fbf5e4", "#c9bea2"
    skull = [(0, 0.70), (0.030, 0.675), (0.060, 0.605), (0.078, 0.53), (0.070, 0.475), (0.040, 0.450), (0.0, 0.440)]
    sk = np.vstack([smooth_line(skull, 60), smooth_line(skull, 60)[::-1] * [-1, 1]])
    s.shade(1 - 0.3 * S(0.010 - np.abs(X), 0, 0.01) * (np.abs(Z) < 0.5))
    s.lay(sk + [0.003, -0.004], "#0c3245", 0.5)
    s.lay(sk, bone)
    for k in (1, -1):
        s.lay(ring(0.036 * k, 0.560, 0.0175, 50, 0.0195), "#15506b")
        s.lay(ring(0.036 * k, 0.560, 0.0070, 30), bone)
        s.stroke([(0.004 * k, 0.665), (0.026 * k, 0.640), (0.042 * k, 0.600)], (0.0008, 0.0026, 0.0008), "#15506b", 0.9)
        s.stroke([(0.014 * k, 0.470), (0.042 * k, 0.486), (0.066 * k, 0.520)], (0.0008, 0.0040, 0.0012), shade_)
        s.stroke([(0.080 * k, 0.525), (0.090 * k, 0.470), (0.068 * k, 0.420)], (0.0015, 0.008, 0.002), bone)
        s.stroke([(0.094 * k, 0.500), (0.100 * k, 0.450), (0.080 * k, 0.400)], (0.001, 0.005, 0.001), bone)
    n = 25
    for i in range(n):
        t = i / (n - 1)
        z = 0.405 - t * 1.015
        L = 0.150 * math.sin(math.pi * (0.16 + 0.80 * t)) ** 0.8 * (1 - 0.32 * t)
        for k in (1, -1):
            P = [(0.004 * k, z), (L * 0.55 * k, z - 0.012 - 0.010 * t), (L * k, z - 0.048 - 0.018 * t)]
            s.stroke(np.array(P) + [0.002, -0.003], (0.0056, 0.0044, 0.0014), "#0c3245", 0.45)
            s.stroke(P, (0.0058, 0.0046, 0.0012), bone)
        s.lay(petals(0, z, 0.0098 - 0.004 * t, 4, 0.34, turn=math.pi / 4), bone)
        s.lay(ring(0, z, 0.0030 - 0.001 * t, 12), shade_)
    s.stroke([(0, 0.45), (0, -0.62)], (0.0088, 0.0052), bone, n=80)
    for i in range(24):
        z = 0.385 - i * 0.0423
        s.stroke([(-0.0036, z), (0.0036, z)], 0.0016, shade_, 0.9)
    s.lay(np.vstack([smooth_line([(0, -0.60), (0.022, -0.63), (0.034, -0.67), (0, -0.69)], 20), smooth_line([(0, -0.60), (0.022, -0.63), (0.034, -0.67), (0, -0.69)], 20)[::-1] * [-1, 1]]), bone)
    for k in (1, -1):
        for i in range(8):
            t = i / 7
            s.stroke([(0.014 * k, -0.655), ((0.040 + 0.045 * t) * k, -0.735 + 0.012 * t), ((0.075 + 0.105 * t) * k, -0.865 + 0.050 * t)], (0.0030, 0.0038, 0.0010), bone)
    # Two keels of bent plywood.
    for f in fins:
        ply = 0.5 + 0.5 * np.sin((f.D * 0.115 + 0.018 * np.sin(f.Z * 22) + 0.004 * f.fbm(0.05, 6, 3)) * TAU / 0.0088)
        f.C[:] = mix("#c98d4f", "#7f4d25", S(ply, 0.25, 0.85))
        f.shade(0.86 + 0.28 * f.fbm(0.006, 5, 3, (8, 1)))
        f.rough[:] = 0.16
        f.lay(S(0.10 - f.D, 0, 0.02), "#eadfc4", 0.6)


# --------------------------------------------------------------- Potatisen --


def potatisen(b, deck, under, fins):
    """A new potato on holiday. Underneath: where it comes from."""
    s = deck
    X, Z = s.X, s.Z
    s.base("#dda94c", 0.15)
    q = np.clip(np.abs(X) / np.maximum(s.out, 0.02), 0, 1)
    big, fine = s.fbm(0.16, 81, 5), s.fbm(0.013, 82, 4)
    s.C[:] = mix("#edc36a", "#c88a35", np.clip(0.75 * S(q, 0.35, 1.0) + 0.7 * (big - 0.45), 0, 1))
    s.lay(S(big, 0.55, 0.85), "#b67a31", 0.36)
    s.lay(S(fine, 0.52, 0.86) * S(big, 0.25, 0.7), "#a36a2b", 0.42)
    s.shade(0.96 + 0.08 * s.fbm(0.004, 86, 3, (0.7, 1.6)))
    r = np.random.default_rng(5)
    for _ in range(420):
        x, z = r.uniform(-0.28, 0.28), r.uniform(b.tail, b.nose)
        k = r.uniform(0.0008, 0.0026)
        s.lay(ring(x, z, k, 8, k * 0.7), "#8c5722", r.uniform(0.25, 0.75))
    # Its eyes: the other kind.
    for x, z, k, a in ((-0.17, 0.30, 1.0, 0.3), (0.19, 0.12, 0.9, 2.6), (-0.15, -0.30, 1.1, 0.1), (0.14, -0.66, 0.9, 2.8), (-0.11, -0.78, 0.8, 0.4), (0.21, 0.47, 0.8, 2.2), (-0.21, 0.02, 0.8, 0.8)):
        s.lay(turned(ribbon(smooth_line([(-0.024, 0.002), (0, -0.007), (0.024, 0.003)], 24), np.array([0.0006, *([0.006] * 22), 0.0006])), a - 0.3, (x, z), k), "#7b4a1d", 0.8)
        s.lay(turned(ribbon(smooth_line([(-0.021, 0.010), (0, 0.003), (0.021, 0.011)], 24), np.interp(np.linspace(0, 1, 24), [0, 0.5, 1], [0.0006, 0.007, 0.0006])), a - 0.3, (x, z), k), "#f6d68b", 0.85)

    # Sprouts and a flower on its head.
    for P, w in (([(0.0, 0.90), (-0.03, 0.945), (-0.075, 0.965)], 0.032), ([(0.0, 0.90), (0.028, 0.955), (0.066, 0.985)], 0.034), ([(0.0, 0.89), (0.060, 0.915), (0.110, 0.905)], 0.028), ([(0.0, 0.89), (-0.060, 0.905), (-0.120, 0.895)], 0.028)):
        whole, l_, r_ = leaf(P, w)
        s.lay(whole + [0.004, -0.006], "#7b5520", 0.5)
        s.lay(l_, "#4f8a3a")
        s.lay(r_, "#74ad48")
        s.stroke(P, (0.0022, 0.0007), "#c7dc8c")

    def blossom(s, x, z, k, turn=0.0, c="#fbf4ff", c2="#b79ada"):
        for j in range(5):
            a = turn + j * TAU / 5
            tip = np.array([math.cos(a), math.sin(a)]) * k
            side = np.array([-tip[1], tip[0]])
            P = np.array([[0, 0], tip * 0.45 + side * 0.46, tip * 0.88 + side * 0.30, tip * 1.04, tip * 0.88 - side * 0.30, tip * 0.45 - side * 0.46]) + [x, z]
            s.lay(smooth_line(P, 40, closed=True), lambda X_, Z_: mix(c2, c, S(np.hypot(X_ - x, Z_ - z), 0.18 * k, 0.72 * k)))
            s.stroke([np.array([x, z]) + tip * 0.2, np.array([x, z]) + tip * 0.9], (0.05 * k, 0.012 * k), c2, 0.75)
        for j in range(5):
            a = turn + (j + 0.5) * TAU / 5
            s.stroke([(x, z), (x + 0.30 * k * math.cos(a), z + 0.30 * k * math.sin(a))], (0.16 * k, 0.09 * k), "#f3b421")
        s.lay(ring(x, z, 0.085 * k, 16), "#7fa83a")

    blossom(s, 0.004, 0.905, 0.044, 0.3)

    # The sunglasses. In them a beach, at the good time of day.
    gx, gz, gr = 0.122, 0.640, 0.098
    for k in (1, -1):
        s.shade(1 - 0.36 * S(gr + 0.034 - np.hypot(X - gx * k + 0.004, Z - gz + 0.016), 0, 0.030))
    s.stroke([(-0.045, 0.652), (0, 0.678), (0.045, 0.652)], (0.020, 0.016, 0.020), "#14353c")
    s.stroke([(-0.045, 0.656), (0, 0.682), (0.045, 0.656)], (0.004, 0.005, 0.004), "#5fb1b3", 0.8)
    for k in (1, -1):
        s.stroke([(0.205 * k, 0.675), (0.236 * k, 0.690), (0.262 * k, 0.694)], (0.022, 0.018, 0.018), "#14353c")
        s.lay(ring(gx * k, gz, gr + 0.017, 120), mix("#1f5a62", "#0c2a30", S(gz - Z, -0.09, 0.09)), rough=0.09, high=0.9)
        s.lay(ring(gx * k, gz, gr + 0.0055, 120), "#0a2329", rough=0.09)
        w, m = s.shape(ring(gx * k, gz, gr, 120))
        x, z = X[w] - gx * k, Z[w] - gz
        sky = mix("#ffd27a", "#ff7d5e", S(z, 0.0, 0.055))
        sky = np.where((z > 0.04)[..., None], mix("#ff7d5e", "#8c4f9a", S(z, 0.035, 0.100)), sky)
        sea = mix("#ffb067", "#1c7f8a", S(-z, 0.0, 0.05))
        glit = (np.abs(x - 0.012) < 0.010 + 0.30 * np.clip(-z, 0, 1)) & (np.sin(z * 1100 + 3 * np.sin(x * 260)) > 0.1)
        c = np.where((z > -0.012)[..., None], sky, np.where(glit[..., None], rgb("#ffe2a3"), sea))
        sun = np.hypot(x - 0.012, z - 0.010) < 0.024
        c = np.where((sun & (z > -0.012))[..., None], rgb("#fff3c4"), c)
        s.lay((w, m), c, rough=0.05)
        # An island, and a palm that leans out over it.
        s.lay(smooth_line([(gx * k - 0.092, gz - 0.013), (gx * k - 0.072, gz + 0.004), (gx * k - 0.045, gz + 0.006), (gx * k - 0.022, gz - 0.013)], 30), "#432a4c")
        trunk = smooth_line([(gx * k - 0.060, gz - 0.002), (gx * k - 0.052, gz + 0.026), (gx * k - 0.036, gz + 0.050)], 24)
        s.lay(ribbon(trunk, np.linspace(0.0046, 0.0028, 24)), "#2c1a36")
        for a in (0.2, 0.9, 1.7, 2.6, 3.4, -0.5):
            e = trunk[-1]
            s.stroke([e, e + 0.018 * np.array([math.cos(a), math.sin(a) + 0.25]), e + 0.034 * np.array([math.cos(a), math.sin(a) - 0.25])], (0.0020, 0.0046, 0.0004), "#2c1a36")
        # And the sky in the glass itself.
        band = S(np.abs((X - gx * k) * 0.72 + (Z - gz) * 0.70 - 0.032), 0.013, 0.010) * 0.26 + S(np.abs((X - gx * k) * 0.72 + (Z - gz) * 0.70 - 0.052), 0.005, 0.003) * 0.22
        s.lay((w, m * band[w]), "#ffffff")
        s.stroke(ring(gx * k, gz, gr + 0.0115, 120)[28:56], (0.0005, 0.0040, 0.0005), "#9fd8d6", 0.9)
    # It is content.
    s.stroke([(-0.062, 0.455), (-0.034, 0.428), (0.0, 0.419), (0.036, 0.430), (0.066, 0.462)], (0.003, 0.0085, 0.0095, 0.0085, 0.003), "#6b3a16")
    s.stroke([(-0.040, 0.421), (0.0, 0.408), (0.040, 0.422)], (0.0005, 0.0045, 0.0005), "#f8dc98", 0.7)
    for k in (1, -1):
        s.lay(np.exp(-(((X - 0.135 * k) / 0.034) ** 2 + ((Z - 0.478) / 0.022) ** 2)), "#e0704a", 0.42)
        s.stroke([(0.070 * k, 0.475), (0.078 * k, 0.462), (0.076 * k, 0.448)], (0.0005, 0.0036, 0.0005), "#6b3a16", 0.8)
    # Butter, and dill.
    pool = smooth_line(np.array([(-0.075, -0.585), (-0.045, -0.500), (0.030, -0.490), (0.088, -0.530), (0.082, -0.610), (0.105, -0.665), (0.040, -0.690), (-0.030, -0.672), (-0.090, -0.655)]), 120, closed=True)
    s.lay(pool + [0.0, -0.005], "#9a661f", 0.6)
    s.lay(pool, "#f7cf4e", rough=0.06)
    s.stroke(pool[8:40], (0.0004, 0.0042, 0.0004), "#fff0a8", 0.9)
    block = np.array([(-0.047, -0.612), (0.030, -0.632), (0.050, -0.558), (-0.027, -0.538)])
    s.lay(block + [0.004, -0.013], "#d49a2a", 0.95)
    s.lay(block, "#ffe88f", rough=0.2)
    s.lay(np.vstack([block[3], block[2], block[2] - [0.004, 0.008], block[3] - [-0.004, 0.008]]), "#fff6c6")
    for x, z, a, l in ((-0.110, -0.52, 0.9, 0.10), (0.115, -0.545, 2.0, 0.10), (0.055, -0.70, 0.35, 0.085)):
        stem = smooth_line([(0, 0), (l * 0.5, l * 0.05), (l, -l * 0.04)], 30)
        s.lay(turned(ribbon(stem, np.linspace(0.0030, 0.0010, 30)), a, (x, z)), "#4f8a35")
        for i in range(8):
            p = stem[3 + i * 3]
            for k in (1, -1):
                L, th = l * 0.40 * (1 - 0.07 * i), k * (0.95 - 0.05 * i)
                for f in np.linspace(0.3, 1.0, 5):
                    q_ = p + L * f * np.array([math.cos(th), math.sin(th)])
                    s.lay(turned(ribbon(np.array([p, q_]), 0.0011), a, (x, z)), "#5d9c3f")
                    for g in (th - 0.6, th + 0.6, th):
                        s.lay(turned(ribbon(np.array([q_, q_ + L * 0.24 * np.array([math.cos(g), math.sin(g)])]), (0.0012, 0.0006)), a, (x, z)), "#7dbb4d")
    s.wax(((-0.42, 0.34, 0.20),), "#fff3d4", 0.22, 83)
    s.lay(writing("Potatisen", (0.0, -0.800), 0.021), "#5c3312", 0.95)

    s = under
    X, Z = s.X, s.Z
    s.base("#4b2f22", 0.17)
    # The sky over the field, the field, and what goes on below.
    hill = 0.20 + 0.012 * np.sin(X * 17 + 1.0) + 0.006 * np.sin(X * 41)
    s.lay((Z > hill).astype(np.float32), mix("#cfe9e2", "#5fb6c4", S(Z, 0.2, 1.0)))
    s.lay(S(0.052 - np.hypot(X + 0.075, Z - 0.84), -0.001, 0.001), "#ffd769")
    for i in range(18):
        a = i * TAU / 18
        s.lay(drop(-0.075 + 0.062 * math.cos(a), 0.84 + 0.062 * math.sin(a), a, 0.026, 0.008), "#ffd769")
    far = 0.50 + 0.020 * np.sin(X * 12 + 2) + 0.010 * np.sin(X * 29)
    s.lay(((Z < far) & (Z > hill)).astype(np.float32), mix("#8cc081", "#5b9c62", S(far - Z, 0, 0.3)))
    for i in range(9):
        z = 0.47 - i * 0.03
        s.lay(((np.abs(Z - z - 0.02 * np.sin(X * 12 + 2) * (1 - i / 9)) < 0.0024) & (Z > hill) & (Z < far)).astype(np.float32), "#4b8a56", 0.7)
    soil = Z <= hill
    s.lay(soil.astype(np.float32), mix("#5a3826", "#2f1c18", S(hill - Z, 0.0, 0.9)) * (0.84 + 0.32 * s.fbm(0.035, 84, 5))[..., None])
    s.lay((soil & (hill - Z < 0.016)).astype(np.float32), "#38602f")
    for _ in range(150):
        x, z = r.uniform(-0.28, 0.28), r.uniform(b.tail, 0.17)
        k = r.uniform(0.0015, 0.0055)
        s.lay(petals(x, z, k, 5, 0.25, r.random() * 6), "#8d6a50" if r.random() < 0.6 else "#1f1210", 0.75)

    def plant(x, z, k):
        root = [(x, z)]
        for _ in range(3):
            for g in (1, -1):
                a = -math.pi / 2 + g * r.uniform(0.2, 0.9)
                L = k * r.uniform(0.7, 1.3)
                s.stroke([(x, z), (x + 0.5 * L * math.cos(a) + r.normal(0, 0.008), z + 0.5 * L * math.sin(a)), (x + L * math.cos(a), z + L * math.sin(a))], (0.0036, 0.0022, 0.0006), "#d9c39a", 0.85)
        for g, a, l in ((-1, 2.4, 0.9), (1, 0.75, 0.9), (-1, 2.0, 1.15), (1, 1.15, 1.15), (0, 1.57, 1.3)):
            e = np.array([math.cos(a), math.sin(a)]) * k * l * 1.35
            P = [(x, z), (x + e[0] * 0.45, z + e[1] * 0.6), (x + e[0], z + e[1])]
            s.stroke(P, (0.0052, 0.0026), "#2f6b33")
            for t in (0.45, 0.7, 1.0):
                q_ = np.array([x, z]) + e * t
                for h in (-1, 1) if t < 1 else (0,):
                    b_ = a + h * 1.0
                    tip = q_ + k * 0.52 * np.array([math.cos(b_), math.sin(b_)])
                    whole, l_, r_ = leaf([q_, (q_ + tip) / 2 + [0, 0.004], tip], k * 0.27)
                    s.lay(l_, "#2f7a3c")
                    s.lay(r_, "#58a24a")
        blossom(s, x, z + k * 1.78, k * 0.30, x * 7)
        blossom(s, x - k * 0.42, z + k * 1.45, k * 0.22, x * 3)
        blossom(s, x + k * 0.46, z + k * 1.52, k * 0.24, x * 5)

    def spud(x, z, k, a, c="#e2b45c"):
        P = np.array([(-1, 0.05), (-0.75, 0.56), (-0.1, 0.70), (0.62, 0.60), (1, 0.05), (0.72, -0.56), (0.05, -0.66), (-0.7, -0.52)]) * [k, k]
        q_ = turned(smooth_line(P, 70, closed=True), a, (x, z))
        s.lay(q_ + [0.004, -0.006], "#1c100d", 0.55)
        s.lay(q_, lambda X_, Z_: mix("#f2cf83", c, S(np.hypot(X_ - x + 0.35 * k, Z_ - z - 0.35 * k), 0.2 * k, 1.35 * k)))
        for _ in range(9):
            t, e = r.uniform(0, TAU), r.uniform(0, 0.55)
            s.lay(ring(x + k * e * math.cos(t), z + k * e * math.sin(t), r.uniform(0.0008, 0.002), 8), "#9a6a2b", 0.8)
        for t in (0.6, 2.9):
            s.lay(turned(ribbon(smooth_line([(-0.16, 0.02), (0, -0.05), (0.16, 0.03)], 14), np.interp(np.linspace(0, 1, 14), [0, 0.5, 1], [0.004, 0.05, 0.004])), a + 0.2, (x + 0.42 * k * math.cos(t + a), z + 0.36 * k * math.sin(t + a)), k), "#8a5a22", 0.85)
        return q_

    for x, z, k in ((-0.155, 0.205, 0.105), (0.150, 0.20, 0.110), (0.0, 0.195, 0.125)):
        plant(x, z, k)
    for x, z, k, a in ((-0.155, 0.045, 0.050, 0.3), (-0.070, -0.035, 0.044, -0.4), (0.035, 0.050, 0.050, 0.15), (0.150, 0.020, 0.052, -0.2), (0.075, -0.095, 0.052, 0.5), (-0.165, -0.125, 0.056, 0.0), (-0.030, -0.175, 0.048, 0.2), (0.180, -0.165, 0.042, 1.0)):
        s.stroke([(x, z), (x * 0.8, (z + 0.2) / 2 + 0.02), (x * 0.75, 0.19)], (0.0014, 0.003), "#d9c39a", 0.8)
    for x, z, k, a in ((-0.155, 0.045, 0.050, 0.3), (-0.070, -0.035, 0.044, -0.4), (0.035, 0.050, 0.050, 0.15), (0.150, 0.020, 0.052, -0.2), (0.075, -0.095, 0.052, 0.5), (-0.165, -0.125, 0.056, 0.0), (-0.030, -0.175, 0.048, 0.2), (0.180, -0.165, 0.042, 1.0)):
        spud(x, z, k, a)
    # One of them has already been on holiday.
    x, z, k = 0.0, -0.345, 0.088
    spud(x, z, k, 0.0)
    for g in (1, -1):
        s.lay(ring(x + 0.031 * g, z + 0.013, 0.0225, 40), "#0e2a30", rough=0.06)
        s.stroke(ring(x + 0.031 * g, z + 0.013, 0.016, 40)[9:19], (0.0004, 0.0036, 0.0004), "#8fd0cf")
    s.stroke([(x - 0.012, z + 0.018), (x, z + 0.022), (x + 0.012, z + 0.018)], 0.0050, "#0e2a30")
    s.stroke([(x - 0.022, z - 0.022), (x, z - 0.034), (x + 0.024, z - 0.020)], (0.0008, 0.0046, 0.0008), "#6b3a16")
    s.stroke([(0.175, -0.40), (0.140, -0.425), (0.115, -0.405), (0.090, -0.440), (0.060, -0.435)], (0.006, 0.0085, 0.0085, 0.0085, 0.005), "#e79a8c")
    s.stroke([(0.172, -0.399), (0.140, -0.423), (0.115, -0.403), (0.092, -0.436)], (0.0008, 0.0022, 0.0022, 0.0008), "#f7c3b5")
    s.lay(writing("Potatisen", (0.0, -0.50), 0.023), "#f0d9a4", 0.95)
    s.line_in(0.020, 0.0035, "#f0d9a4", 0.9)
    for f in fins:
        f.base("#3f8a47", 0.15)
        f.lay(S(f.D, 0.45, 1.0), "#8cc15a")
        f.shade(0.94 + 0.12 * f.fbm(0.04, 9, 3))


# ------------------------------------------------------------------- Lagom --


def lagom(b, deck, under, fins):
    """A glass of water, exactly half full. Or exactly half empty; it does not mind."""
    s = deck
    X, Z = s.X, s.Z
    s.base("#f4efe3", 0.12)
    s.shade(0.985 + 0.03 * s.fbm(0.25, 91, 4))
    wall = 0.030
    level = 0.012 + 0.0026 * np.sin(X * 21) - 0.010 * np.exp(-((s.near - wall) / 0.006) ** 2) * 0
    bend = 0.018 * np.sqrt(np.clip(1 - (X / (s.out - wall)) ** 2, 0, 1))
    inside = s.near > wall
    water = inside & (Z < level + bend)
    c = mix("#47bdb3", "#0d5f6c", S(level - Z, -0.02, 0.92))
    n = s.fbm(0.20, 92, 4, (0.5, 1.6))
    s.lay(water.astype(np.float32), c * (0.95 + 0.10 * n)[..., None], rough=0.07)
    # Light that has come through the surface and wanders about down there.
    q = s.fbm(0.055, 93, 2, (0.8, 1.5)) - 0.5
    net = np.exp(-((q / 0.022) ** 2))
    s.lay(water * net * S(Z, -0.62, 0.0), "#a9ece0", 0.36)
    # The surface: seen a little from above.
    top = inside & (Z > level - bend) & (Z < level + bend)
    s.lay(top.astype(np.float32), mix("#8fded2", "#d3f4ea", S(Z, -0.01, 0.03)), 0.92)
    s.lay((inside & (np.abs(Z - level + bend) < 0.0014)).astype(np.float32), "#ffffff", 0.9)
    s.lay((inside & (np.abs(Z - level - bend) < 0.0010)).astype(np.float32), "#1b7f86", 0.65)
    r = np.random.default_rng(3)
    for i in range(30):
        x, z = r.normal(0.02, 0.075), -0.03 - 0.60 * r.random() ** 1.6
        k = r.uniform(0.0022, 0.0078)
        if b.w(z) - abs(x) < 0.05:
            continue
        s.lay(ring(x, z, k, 26), "#c5f3ea", 0.32)
        o = ring(x, z, k, 26)
        s.lay(ribbon(np.vstack([o, o[:2]]), 0.0010), "#e9fffa", 0.85)
        s.lay(ring(x - k * 0.35, z + k * 0.38, k * 0.24, 10), "#ffffff")
    # The glass: two lines, a thick foot, and what it mirrors.
    s.line_in(wall, 0.0030, "#0f4f59")
    s.line_in(wall - 0.0095, 0.0012, "#0f4f59", 0.75)
    foot = inside & (s.Z < b.tail + 0.075)
    s.lay(foot.astype(np.float32), "#bfe6df", 0.55)
    for k, x0, w, a in ((1, 0.060, 0.012, 0.50), (1, 0.080, 0.004, 0.45), (-1, 0.066, 0.006, 0.40)):
        d = np.abs(s.near - x0)
        s.lay((d < w / 2) * (X * k < 0) * S(Z, -0.72, -0.66) * S(Z, 0.66, 0.60), "#ffffff", a)
    # How much is enough.
    for i in range(-8, 9):
        if i == 0:
            continue
        z = 0.012 + i * 0.075
        L = 0.030 if i % 2 == 0 else 0.016
        edge = b.w(z) - wall
        if b.w(z) > 0.12:
            s.lay(ribbon(np.array([(edge - 0.010 - L, z), (edge - 0.010, z)]), 0.0020), "#0f4f59" if i > 0 else "#d6f5ee", 0.8)
    e = b.w(0.012) - wall
    s.lay(ribbon(np.array([(e - 0.115, 0.066), (e - 0.010, 0.066)]), 0.0030), "#ef6c4d")
    s.lay(np.array([(e - 0.010, 0.066), (e - 0.028, 0.075), (e - 0.028, 0.057)]), "#ef6c4d")
    s.lay(writing("Lagom", (e - 0.066, 0.094), 0.0185), "#ef6c4d")
    s.stringer("#a9793f", 0.0036, 0.8)
    s.wax(((-0.34, 0.50, 0.17),), "#ffffff", 0.22, 94)
    s.pad(-0.80, -0.42, 0.145, "#8f9a9c", "#aab4b4", "#7b878a", line="#ef6c4d")

    s = under
    X, Z = s.X, s.Z
    s.base("#f4efe3", 0.13)
    s.shade(0.985 + 0.03 * s.fbm(0.25, 95, 4))
    # The same three stripes that everything here has, except that these are the same width.
    lean = Z - 0.42 - X * 0.55
    for i, c in enumerate(("#0f5f6b", "#e7ae3f", "#ef6c4d")):
        d = np.abs(lean + 0.082 * i)
        s.lay(S(0.029 - d, -0.0006, 0.0006), c)
    s.line_in(0.030, 0.0030, "#0f4f59")
    lower = S(-0.30 - lean, -0.0006, 0.0006) * (s.near > 0.030)
    s.lay(lower, mix("#2ea59d", "#0d5f6c", S(-Z, 0.0, 0.95)))
    s.lay(((np.abs(lean + 0.312) < 0.0016) & (s.near > 0.030)).astype(np.float32), "#0f4f59")
    s.stringer("#a9793f", 0.0036, 0.8)
    s.lay(writing("Lagom", (0.0, -0.45), 0.027), "#f4efe3")
    for f in fins:
        f.base("#0f5f6b", 0.12)
        f.lay(S(np.abs(f.D - 0.52), 0.09, 0.088), "#e7ae3f")
        f.lay(S(np.abs(f.D - 0.74), 0.09, 0.088), "#ef6c4d")


# ------------------------------------------------------------ Tvillingarna --


def tvillingarna(b, deck, under, fins):
    """The twins: one of them is the day and the other the night, and neither has ever given in. Sprayed, as it was done in 1979."""
    r = np.random.default_rng(79)

    def halves(s, day_left):
        X, Z = s.X, s.Z
        k = -1 if day_left else 1
        day = X * k > 0
        t = np.clip((Z - b.tail) / (b.nose - b.tail), 0, 1)
        grain = noise(s.n, 1.3 * FINE, 96, 1) - 0.5
        g = np.clip(t + 0.05 * grain, 0, 1)
        warm = np.stack([np.interp(g, [0, 0.28, 0.55, 0.8, 1], [rgb(c)[i] for c in ("#8e1f4f", "#dd4a3b", "#f5893a", "#fbbf4a", "#ffe28a")]) for i in range(3)], -1)
        cold = np.stack([np.interp(g, [0, 0.28, 0.55, 0.8, 1], [rgb(c)[i] for c in ("#0a1330", "#141f58", "#253a86", "#3e6fae", "#79b7c9")]) for i in range(3)], -1)
        s.C[:] = np.where(day[..., None], warm, cold)
        s.rough[:] = 0.10
        # Darker towards the rail: the spray gun held from the side.
        s.lay(S(0.085 + 0.02 * grain - s.near, 0, 0.085), np.where(day[..., None], rgb("#7a1a3c"), rgb("#060b22")), 0.72)
        return k, day, grain

    s = deck
    k, day, grain = halves(s, True)
    X, Z = s.X, s.Z
    cx, cz, R = 0.0, 0.40, 0.108
    d, a = np.hypot(X - cx, Z - cz), np.arctan2(Z - cz, X - cx)
    # Its rays go all the way out, and fade as they go.
    ray = 0.5 + 0.5 * np.cos(a * 22)
    s.lay(day * S(ray, 0.45, 0.62) * np.exp(-np.clip(d - R, 0, 9) / 0.34) * (d > R), "#fff0b0", 0.62)
    s.lay((~day) * np.exp(-np.clip(d - R, 0, 9) / 0.085), "#9fc6ea", 0.55)
    # Stars on one side.
    for _ in range(190):
        x, z = r.uniform(0.006, 0.25), r.uniform(b.tail, b.nose)
        if math.hypot(x - cx, z - cz) < R + 0.018:
            continue
        q = r.random() ** 3
        s.lay(ring(x, z, 0.0009 + 0.0022 * q, 10), "#f3f7ff", 0.45 + 0.5 * q)
        if q > 0.62:
            for L, w in ((0.013 * q + 0.004, 0.0013),):
                s.lay(np.array([(x - L, z), (x, z + w), (x + L, z), (x, z - w)]), "#f3f7ff", 0.85)
                s.lay(np.array([(x, z - L), (x + w, z), (x, z + L), (x - w, z)]), "#f3f7ff", 0.85)
    # Birds on the other.
    for x, z, w in ((-0.135, 0.12, 0.040), (-0.082, 0.165, 0.030), (-0.175, 0.205, 0.026), (-0.115, 0.235, 0.020)):
        for g in (1, -1):
            s.stroke([(x, z), (x + g * w * 0.42, z + w * 0.34), (x + g * w, z + w * 0.05)], (w * 0.10, w * 0.15, w * 0.02), "#6e1536")
    # The face they share.
    pts = []
    for i in range(11):
        a0 = math.pi / 2 + (i + 0.5) * math.pi / 11
        long = 0.062 if i % 2 == 0 else 0.040
        c, sn = math.cos(a0), math.sin(a0)
        n_ = np.array([-sn, c])
        p0 = np.array([cx, cz]) + (R - 0.004) * np.array([c, sn])
        tip = np.array([cx, cz]) + (R + long) * np.array([c, sn])
        if i % 2 == 0:
            s.lay(np.vstack([p0 + n_ * 0.0125, tip, p0 - n_ * 0.0125]), "#fff2b8")
            s.lay(np.vstack([p0, tip, p0 - n_ * 0.0125]), "#f6a02e")
        else:
            P = smooth_line([p0, p0 + (tip - p0) * 0.4 + n_ * 0.008, p0 + (tip - p0) * 0.7 - n_ * 0.006, tip], 24)
            s.lay(ribbon(P, np.linspace(0.013, 0.0006, 24)), "#ffd65e")
    disc = d < R
    lit = S(np.hypot(X - cx + 0.03 * np.where(day, 1, -1), Z - cz - 0.03), R * 1.3, 0.0)
    s.lay((disc & day).astype(np.float32), mix("#f59a2c", "#ffe07a", lit))
    s.lay((disc & ~day).astype(np.float32), mix("#8fb0d8", "#f4f8ff", lit))
    for x, z, q in ((0.062, 0.445, 0.011), (0.078, 0.392, 0.007), (0.040, 0.333, 0.009), (0.030, 0.470, 0.006), (0.085, 0.42, 0.004)):
        s.lay(ring(x, z, q, 24), "#7d9ccb", 0.55)
        s.stroke(ring(x, z, q, 24)[13:23], (0.0003, 0.0016, 0.0003), "#ffffff", 0.8)
    s.lay(((np.abs(d - R) < 0.0022)).astype(np.float32), np.where(day[..., None], rgb("#a43418"), rgb("#16245c")))
    ink = ("#8a2414", "#1b2b66")
    # He is awake. She is not.
    s.lay(smooth_line([(-0.070, 0.418), (-0.050, 0.436), (-0.028, 0.420), (-0.048, 0.408)], 40, closed=True), "#fffdf2")
    s.lay(ring(-0.048, 0.4205, 0.0088, 24), "#2a7f86")
    s.lay(ring(-0.048, 0.4205, 0.0044, 16), "#16110f")
    s.lay(ring(-0.0505, 0.4235, 0.0017, 10), "#ffffff")
    s.stroke([(-0.074, 0.418), (-0.050, 0.438), (-0.026, 0.420)], (0.001, 0.0042, 0.001), ink[0])
    s.stroke([(-0.076, 0.447), (-0.050, 0.462), (-0.024, 0.449)], (0.001, 0.0052, 0.001), ink[0])
    s.stroke([(0.026, 0.424), (0.050, 0.410), (0.074, 0.424)], (0.001, 0.0044, 0.001), ink[1])
    for x, a0 in ((0.034, -2.0), (0.050, -1.57), (0.066, -1.15)):
        s.stroke([(x, 0.413), (x + 0.010 * math.cos(a0), 0.413 + 0.010 * math.sin(a0))], (0.0020, 0.0006), ink[1])
    s.stroke([(0.026, 0.449), (0.050, 0.458), (0.074, 0.447)], (0.001, 0.0040, 0.001), ink[1])
    nose = [(0.0, 0.432), (-0.007, 0.395), (-0.016, 0.372), (-0.006, 0.363), (0.0, 0.365)]
    s.stroke(nose, (0.0006, 0.0034, 0.0030, 0.0010), ink[0])
    s.stroke([(0.0, 0.363), (0.008, 0.362), (0.015, 0.371)], (0.001, 0.0030, 0.0006), ink[1])
    s.stroke([(-0.036, 0.348), (-0.020, 0.334), (0.0, 0.332)], (0.001, 0.0046, 0.0040), ink[0])
    s.stroke([(0.0, 0.332), (0.016, 0.331), (0.028, 0.337)], (0.0040, 0.0040, 0.001), ink[1])
    s.lay((day & disc) * np.exp(-(((X + 0.068) / 0.016) ** 2 + ((Z - 0.372) / 0.012) ** 2)), "#ea5a34", 0.62)
    s.lay((~day & disc) * np.exp(-(((X - 0.068) / 0.016) ** 2 + ((Z - 0.372) / 0.012) ** 2)), "#6f8fce", 0.5)
    # Water below: the same water.
    for i in range(7):
        z0 = -0.24 - i * 0.082
        am = 0.010 + 0.0022 * i
        crest = z0 + am * np.sin(np.abs(X) * TAU / 0.15 - 0.6 * i) + 0.4 * am * np.sin(np.abs(X) * TAU / 0.075 - 1.2 * i + 0.8)
        band = S(crest - Z, 0, 0.002)
        cw = [("#f07a3a", "#26408f"), ("#d9503f", "#1d327a"), ("#bb3546", "#172764"), ("#96274a", "#101d50"), ("#7a1d47", "#0c163f"), ("#5f1640", "#091032"), ("#4a1038", "#070b26")][i]
        s.lay(band * S(Z - crest + 0.11, 0, 0.03), np.where(day[..., None], rgb(cw[0]), rgb(cw[1])), 0.72)
        s.lay((np.abs(Z - crest) < 0.0017).astype(np.float32), np.where(day[..., None], rgb("#ffd98c"), rgb("#a9cdf0")), 0.92)
        s.lay((np.abs(Z - crest + 0.0075) < 0.0007).astype(np.float32), np.where(day[..., None], rgb("#ffd98c"), rgb("#a9cdf0")), 0.6)
    # Pinlines, pulled by a steady hand.
    s.line_in(0.024, 0.0030, "#fff4d8")
    s.line_in(0.0305, 0.0012, "#fff4d8", 0.9)
    s.lay(np.abs(X) < 0.0032, "#fff4d8")
    s.lay(np.abs(X) < 0.0016, "#2a1420")
    s.wax(((-0.40, 0.20, 0.17),), "#fff6ea", 0.14, 97)
    s.lay(writing("Tvillingarna", (0.0, 0.645), 0.0125, weight=0.20), np.where(day[..., None], rgb("#5a1626"), rgb("#f3f7ff")), 0.95)

    s = under
    k, day, grain = halves(s, False)
    X, Z = s.X, s.Z
    s.C[:] = np.where(day[..., None], rgb("#fbeecb"), rgb("#e4eef2"))
    s.lay(S(0.07 + 0.02 * grain - s.near, 0, 0.07), np.where(day[..., None], rgb("#c2502f"), rgb("#1c3a78")), 0.85)
    # Stripes that come down together and part before the fins.
    u = np.abs(X) - 0.016 - 0.105 * S(0.18 - Z, 0.0, 0.62) - 0.010 * np.sin(Z * 5)
    for i, (w, c) in enumerate((("#5a2a1c", "#0c1a45"), ("#b8422a", "#1f4088"), ("#e87a32", "#3a78b0"), ("#f5b344", "#74b6c4"))):
        x0 = i * 0.0215
        s.lay(S(0.0092 - np.abs(u - x0), -0.0005, 0.0005) * (s.near > 0.034), np.where(day[..., None], rgb(w), rgb(c)))
    s.line_in(0.030, 0.0026, "#fffaf0")
    s.lay(np.abs(X) < 0.0030, "#fffaf0")
    s.lay(np.abs(X) < 0.0015, "#2a1420")
    s.lay(writing("Tvillingarna", (0.0, -0.33), 0.0165, weight=0.18), "#2a1420", 0.92)
    for f in fins:
        # Glass fins: one drawn, both dyed; the shader does not know left from right, so they are the colour of dusk.
        f.C[:] = mix("#f5893a", "#3a2a86", S(f.D + 0.10 * (f.fbm(0.08, 6, 3) - 0.5), 0.08, 0.95))
        f.rough[:] = 0.08
        f.lay(S(0.10 - f.D, 0, 0.03), "#fff4d8", 0.8)


# ----------------------------------------------------------------- Blixten --


def blixten(b, deck, under, fins):
    """A thunderstorm, as one sees it from inside it."""

    def bolt(r, a, c, rough=0.24, least=0.006):
        """From a to c, never straight: halve it and push the middle aside, again and again."""
        P = [np.asarray(a, float), np.asarray(c, float)]
        k = rough
        while np.hypot(*(P[1] - P[0])) > least:
            Q = [P[0]]
            for p, q in zip(P[:-1], P[1:]):
                d = q - p
                m = (p + q) / 2 + np.array([-d[1], d[0]]) * r.normal(0, k)
                Q += [m, q]
            P = Q
            k *= 0.92
        return np.array(P)

    s = deck
    X, Z = s.X, s.Z
    s.base("#1a1440", 0.09)
    t = np.clip((Z - b.tail) / (b.nose - b.tail), 0, 1)
    c1, c2 = s.fbm(0.30, 101, 6, (0.9, 1.2)), s.fbm(0.12, 102, 5, (0.8, 1.3))
    sky = np.stack([np.interp(t, [0, 0.3, 0.62, 1], [rgb(c)[i] for c in ("#3a1d6e", "#241a5c", "#141a45", "#0a0f2a")]) for i in range(3)], -1)
    s.C[:] = sky
    # Cloud: dark bellies, and edges that have just been lit.
    body = S(c1 + 0.30 * (t - 0.55), 0.46, 0.72)
    s.lay(body, mix("#1b2150", "#4a4f8e", S(c2, 0.35, 0.75)), 0.85)
    s.lay(np.clip((c1 - np.roll(np.roll(c1, 40, 0), -14, 1)) * 5.0, 0, 1) * body, "#a8a4e6", 0.5)
    # The flash, from the nose to his back foot, by way of these.
    BEND = np.array([(-0.022, 0.615), (0.050, 0.40), (-0.055, 0.14), (0.048, -0.14), (-0.012, -0.44)])
    r = np.random.default_rng(1007)
    main = np.vstack([bolt(r, a, c, 0.15) for a, c in zip(BEND[:-1], BEND[1:])])
    limbs = []
    for i, g in ((0.12, 1), (0.22, -1), (0.33, 1), (0.42, -1), (0.52, 1), (0.63, -1), (0.72, 1), (0.82, -1)):
        p = main[int(i * (len(main) - 1))]
        L = r.uniform(0.13, 0.26) * (1.1 - 0.4 * i)
        e = p + [g * L * 0.62, -L]
        limb = bolt(r, p, e, 0.24)
        limbs.append((limb, 0.42))
        for j in (0.35, 0.6):
            p2 = limb[int(j * (len(limb) - 1))]
            L2 = L * r.uniform(0.3, 0.5)
            limbs.append((bolt(r, p2, p2 + [g * L2 * r.uniform(0.3, 1.2), -L2 * r.uniform(0.5, 1.0)], 0.28), 0.2))
    lit = np.zeros(s.n, np.float32)
    for P, w in [(main, 1.0)] + limbs:
        got = s.shape(ribbon(P, np.linspace(0.0076 * w, 0.0026 * w, len(P))))
        if got:
            lit[got[0]] = np.maximum(lit[got[0]], got[1] * (0.45 + 0.55 * w))
    small = np.clip(lit, 0, 1)
    glow = lambda m: gaussian_filter(small, m * s.k)
    wide = zoom(gaussian_filter(small[::6, ::6], 0.055 * s.k / 6), 6, order=1)[: s.n[0], : s.n[1]]
    wide = np.pad(wide, ((0, s.n[0] - wide.shape[0]), (0, s.n[1] - wide.shape[1])), mode="edge")
    s.C += (wide * (0.55 + 1.1 * c1))[..., None] * rgb("#6a5cff") * 5.2
    s.C += glow(0.014)[..., None] * rgb("#7f8bff") * 2.6
    s.C += glow(0.0042)[..., None] * rgb("#b9d4ff") * 1.7
    s.C[:] = np.minimum(s.C, 1.4)
    for P, w in limbs + [(main, 1.0)]:
        s.lay(ribbon(P, np.linspace(0.0072 * w, 0.0022 * w, len(P))), "#dfe9ff", 0.95)
        s.lay(ribbon(P, np.linspace(0.0040 * w, 0.0010 * w, len(P))), "#ffffff")
    # Rain, hard and slanting.
    for _ in range(420):
        x, z = r.uniform(-0.25, 0.25), r.uniform(b.tail, 0.45)
        L = r.uniform(0.018, 0.06)
        s.lay(ribbon(np.array([(x, z), (x - 0.16 * L, z - L)]), (0.0005, 0.0010)), "#cdd6ff", r.uniform(0.10, 0.34))
    # Carbon along the rails and in the tail: that is where it saves the weight.
    tw = (np.floor((X + Z) / 0.0052) + np.floor((X - Z) / 0.0052)) % 2
    carbon = mix("#0c0d12", "#2b2e39", tw * (0.55 + 0.45 * np.sin((X + Z) * TAU / 0.0052)))
    patch = np.maximum(S(0.017 - s.near, -0.0005, 0.0005), (np.abs(X) < 0.012 + 0.7 * (-0.70 - Z)).astype(np.float32) * (Z < -0.70))
    s.lay(patch, carbon, rough=0.12, metal=0.0)
    s.line_in(0.019, 0.0018, "#ffe14a")
    s.wax(((-0.38, 0.40, 0.15),), "#f1f0ff", 0.10, 103)
    s.pad(-0.79, -0.42, 0.142, "#17171d", "#2c2d36", "#ffd93b", line="#17171d")
    s.lay(writing("Blixten", (0.0, 0.672), 0.0150, weight=0.2), "#ffe14a")

    s = under
    X, Z = s.X, s.Z
    s.base("#ffd93b", 0.10)
    s.shade(0.985 + 0.03 * s.fbm(0.2, 104, 4))
    # What it looks like to those on the beach.
    zig = np.array([(0.030, 0.80), (-0.105, 0.36), (-0.010, 0.375), (-0.130, -0.03), (-0.018, -0.012), (-0.120, -0.50), (0.125, 0.115), (0.018, 0.098), (0.140, 0.49), (0.045, 0.475), (0.115, 0.80)])
    s.lay(zig + [0.020, -0.020], "#ff8b2b")
    s.lay(zig, "#1a1440")
    mid = zig.mean(0)
    s.lay((zig - mid) * [0.76, 0.93] + mid + [-0.001, 0.004], mix("#5b49e0", "#2a1f7a", S(-Z, -0.7, 0.5)))
    for i in range(4):
        z = -0.17 - 0.066 * i
        s.stroke([(0.075 - 0.012 * i, z), (0.200 - 0.012 * i, z)], (0.0074, 0.0010), "#1a1440")
        s.stroke([(-0.200 + 0.010 * i, z - 0.02), (-0.128 + 0.004 * i, z - 0.02)], (0.0010, 0.0074), "#1a1440")
    s.lay(S(0.015 - s.near, -0.0005, 0.0005), carbon if carbon.shape[:2] == s.n else "#15161c", rough=0.12)
    s.line_in(0.0225, 0.0024, "#1a1440")
    s.lay(writing("Blixten", (0.092, -0.452), 0.0200, weight=0.19), "#1a1440")
    for f in fins:
        f.base("#14151b", 0.14)
        tw = (np.floor((f.X + f.Z) / 0.0052) + np.floor((f.X - f.Z) / 0.0052)) % 2
        f.C[:] = mix("#0e0f14", "#2b2e39", tw * 0.8)
        f.lay(S(f.D, 0.80, 0.812), "#ffd93b")


# ----------------------------------------------------------------- Mormors --


def mormors(b, deck, under, fins):
    """Deep red glass, and laid into it a strip of linen that a grandmother has sewn on for two winters."""
    wool = {"red": "#c22f36", "rose": "#e8798a", "blush": "#f6b9b4", "wine": "#7c1626", "green": "#3f7f45", "moss": "#8aa646", "blue": "#2f5f9e", "sky": "#86b7d3", "gold": "#efb23a", "cream": "#fbeed2"}

    def sew(s, polys, colour, way, seed=1, light=1.0):
        """Satin stitch: threads side by side, each with its own light, a little proud of the cloth. `way` along the thread, radians or a function."""
        got = s.shape(polys)
        if got is None:
            return
        w, m = got
        x, z = s.X[w], s.Z[w]
        a = way(x, z) if callable(way) else way
        across = -x * np.sin(a) + z * np.cos(a)
        p = 0.0037
        i = np.floor(across / p)
        f = across / p - i
        own = np.modf(np.abs(np.sin(i * 12.9898 + seed * 78.233)) * 43758.5453)[0]
        round_ = np.sqrt(np.clip(1 - (2 * f - 1) ** 2, 0, 1))
        along = x * np.cos(a) + z * np.sin(a)
        twist = 0.5 + 0.5 * np.sin((along / 0.0030 + f * 1.3 + own * 5) * TAU)
        k = (0.70 + 0.36 * round_ + 0.16 * (own - 0.5) + 0.06 * twist) * light
        # Its shadow on the linen.
        soft = gaussian_filter(np.pad(m, 6), 0.0016 * s.k)[6:-6, 6:-6]
        s.shade(1 - 0.30 * soft * (1 - m), w)
        s.lay((w, m), rgb(colour) * k[..., None], rough=0.62, high=0.6)
        s.high[w] += 0.5 * round_ * m

    def rose(s, x, z, k, turn=0.0, c=("wine", "red", "rose", "blush")):
        round_ = lambda cx, cz: (lambda X_, Z_: np.arctan2(Z_ - cz, X_ - cx))
        for i, (rr, n, col, tw) in enumerate(((1.0, 6, c[1], 0.0), (0.80, 6, c[2], 0.52), (0.58, 5, c[1], 0.2), (0.40, 5, c[3], 0.8), (0.22, 5, c[0], 0.1))):
            sew(s, petals(x, z, k * rr, n, 0.20 if i < 4 else 0.1, turn + tw), wool[col], round_(x, z), seed=i + int(x * 991), light=1.04 - 0.04 * i)
            if i < 3:
                for j in range(n):
                    a = turn + tw + (j + 0.5) * TAU / n
                    p = np.array([x, z]) + k * rr * np.array([math.cos(a), math.sin(a)]) * 0.72
                    e = np.array([x, z]) + k * rr * np.array([math.cos(a), math.sin(a)]) * 0.42
                    s.lay(ribbon(np.array([p, e]), (0.0034, 0.0012)), rgb(wool[c[0]]), 0.7)
        for j in range(7):
            a = turn + j * TAU / 7
            q = k * (0.10 if j else 0)
            s.lay(ring(x + q * math.cos(a), z + q * math.sin(a), 0.0034 + 0.018 * k, 14), rgb(wool["gold"]), high=1.2)

    def sprig(s, P, w=0.0042, colour="green"):
        q = smooth_line(P, 60)
        d = unit(np.gradient(q, axis=0))
        # Stem stitch: a rope of short slanting ones.
        sew(s, ribbon(q, w), wool[colour], math.atan2(P[-1][1] - P[0][1], P[-1][0] - P[0][0]) + 0.5)
        return q, d

    def frond(s, P, w, c=("green", "moss"), seed=1):
        whole, l_, r_ = leaf(P, w)
        a = math.atan2(P[-1][1] - P[0][1], P[-1][0] - P[0][0])
        sew(s, l_, wool[c[0]], a + 0.75, seed)
        sew(s, r_, wool[c[1]], a - 0.75, seed + 3)
        s.lay(ribbon(smooth_line(P, 24), np.linspace(0.0022, 0.0008, 24)), rgb(wool["cream"]), 0.65)

    def tulip(s, x, z, k, a, c=("blue", "sky", "gold")):
        up = lambda P: turned(P, a - math.pi / 2, (x, z), k)
        for g in (1, -1):
            sew(s, up(smooth_line([(0, 0), (0.46 * g, 0.22), (0.52 * g, 0.78), (0.40 * g, 1.10), (0.16 * g, 0.72)], 40, closed=True)), wool[c[0]], a + 0.5 * g, 5 + g)
        sew(s, up(smooth_line([(0, 0.05), (0.24, 0.42), (0.0, 1.18), (-0.24, 0.42)], 40, closed=True)), wool[c[1]], a, 9)
        for g in (-0.10, 0, 0.10):
            s.lay(up(ring(g, 0.52, 0.045, 10)), rgb(wool[c[2]]), high=1.1)

    def bird(s, x, z, k, g=1):
        flip = lambda P: np.asarray(P, float) * [g * k, k] + [x, z]
        sew(s, flip(smooth_line([(-0.42, -0.34), (-1.20, -0.86), (-1.32, -0.50), (-0.96, -0.36), (-1.36, -0.12), (-0.52, 0.02)], 60, closed=True)), wool["blue"], (0.5 if g > 0 else math.pi - 0.5), 4)
        sew(s, flip(smooth_line([(-0.62, 0.02), (-0.10, 0.36), (0.30, 0.62), (0.62, 0.66), (0.86, 0.40), (0.66, 0.02), (0.20, -0.44), (-0.36, -0.40)], 80, closed=True)), wool["red"], (0.9 if g > 0 else math.pi - 0.9), 6)
        sew(s, flip(smooth_line([(-0.46, 0.05), (0.02, 0.26), (0.34, 0.12), (0.10, -0.20), (-0.60, -0.42), (-0.90, -0.30)], 60, closed=True)), wool["gold"], (0.35 if g > 0 else math.pi - 0.35), 8)
        s.lay(flip([(0.82, 0.52), (1.10, 0.40), (0.84, 0.36)]), rgb(wool["gold"]))
        s.lay(flip(ring(0.60, 0.44, 0.085, 16)), rgb(wool["cream"]))
        s.lay(flip(ring(0.61, 0.44, 0.045, 12)), "#1b1220")

    # -------- the deck
    s = deck
    X, Z = s.X, s.Z
    s.base("#a51522", 0.08)
    s.pools(0.15, 111, 0.22)
    s.lay(S(s.fbm(0.35, 112, 5, (3, 1)), 0.55, 0.85), "#c9262f", 0.5)
    s.lap(0.048, 0.70, 113)
    # Three strings of cedar.
    for x in (-0.118, 0.118):
        s.stringer("#5a2214", 0.0034, 0.75, at=x)
    # The linen.
    top, low = 1.36, -0.66
    wide = 0.088 * np.clip(1 - np.abs((Z - (top + low) / 2) / ((top - low) / 2)) ** 3.2, 0, 1) ** 0.5
    d = np.where((Z < top) & (Z > low), wide - np.abs(X), -1.0)
    cloth = d > 0
    s.shade(1 - 0.35 * np.exp(-np.clip(-d, 0, 1) / 0.004) * (~cloth))
    thread = 0.5 + 0.25 * np.sin(X * TAU / 0.0036) + 0.25 * np.sin(Z * TAU / 0.0036)
    s.lay(cloth.astype(np.float32), mix("#e2d3b2", "#f6ecd4", np.clip(0.55 * thread + 0.6 * s.fbm(0.012, 114, 3, (4, 1)), 0, 1)), rough=0.5)
    s.high += np.where(cloth, 0.3 * thread, 0)
    # A border of small red stitches, and a line of gold round it on the glass.
    q = np.where(np.abs(X) > wide * 0.5, Z, X) / 0.0125
    s.lay((np.abs(d - 0.0078) < 0.0017) & (np.abs(q - np.round(q)) < 0.32), rgb(wool["red"]), rough=0.7, high=0.7)
    s.lay((np.abs(d + 0.0045) < 0.0016) & (Z < top + 0.01) & (Z > low - 0.01), "#f0c463", metal=0.55, rough=0.2)

    # What grows on it: one stem from the tail to the nose, and everything she likes.
    zs = np.linspace(-0.585, 1.20, 60)
    stem = np.stack([0.030 * np.sin((zs + 0.585) * 6.2), zs], 1)
    sew(s, ribbon(stem, 0.0056), wool["green"], math.pi / 2 + 0.45)
    at = lambda z: np.array([0.030 * math.sin((z + 0.585) * 6.2), z])
    r = np.random.default_rng(1931)
    for i, z in enumerate(np.arange(-0.52, 1.17, 0.085)):
        g = 1 if i % 2 == 0 else -1
        p = at(z)
        e = np.array([g * 0.062, z + 0.048])
        frond(s, [p, (p + e) / 2 + [0.0, 0.012], e], 0.026, ("green", "moss") if i % 3 else ("moss", "green"), i)
        e2 = np.array([-g * 0.056, z + 0.060])
        sprig(s, [p, (p + e2) / 2 + [0, 0.012], e2], 0.0026)
        for j in range(5):
            a = j * TAU / 5 + i
            s.lay(ring(e2[0] + 0.0062 * math.cos(a), e2[1] + 0.0062 * math.sin(a), 0.0040, 12), rgb(wool[("gold", "red", "sky")[i % 3]]), high=1.1)
        s.lay(ring(e2[0], e2[1], 0.0036, 12), rgb(wool["cream"]), high=1.2)
    for z, k, tw in ((-0.36, 0.052, 0.2), (0.115, 0.060, 0.9), (0.645, 0.064, 0.4)):
        x = at(z)[0]
        rose(s, x, z, k, tw)
    rose(s, at(-0.13)[0], -0.13, 0.036, 0.3, ("gold", "gold", "cream", "gold"))
    rose(s, at(0.40)[0], 0.40, 0.040, 0.6, ("blue", "sky", "cream", "blue"))
    rose(s, at(0.905)[0], 0.905, 0.044, 0.1, ("gold", "gold", "cream", "gold"))
    bird(s, 0.016, 0.268, 0.030, 1)
    bird(s, -0.012, 0.775, 0.032, -1)
    tulip(s, *at(1.12), 0.082, math.pi / 2 - 0.1)
    for g in (1, -1):
        tulip(s, at(1.05)[0], 1.05, 0.050, math.pi / 2 - 0.85 * g, ("red", "rose", "gold"))
    sew(s, heart(0.0, -0.53, 0.026), wool["red"], 0.6)
    for z in (1.285,):
        sew(s, heart(0.0, z, 0.017), wool["red"], 0.6)
    s.stringer("#3d120c", 0.0030, 0.0)
    s.line_in(0.050, 0.0020, "#f0c463", metal=0.55, rough=0.2)
    s.lay(writing("Mormors", (0.0, -0.765), 0.026), "#f6dfa6", metal=0.2)
    s.wax(((-0.55, 0.44, 0.17),), "#fff1ea", 0.11, 115)

    # -------- the bottom: one rose, large, and hearts all the way down
    s = under
    X, Z = s.X, s.Z
    s.base("#8d101c", 0.08)
    s.pools(0.13, 116, 0.24)
    s.lap(0.050, 1.18, 117)
    s.line_in(0.052, 0.0022, "#f0c463", metal=0.55, rough=0.2)
    s.line_in(0.060, 0.0010, "#f0c463", 0.8, metal=0.55, rough=0.2)
    cream, gold = "#f7e6bd", "#f0c463"

    def kurbits(x, z, k, g):
        """A curl with leaves on it, as they have been painted on cupboards for two hundred years."""
        c = smooth_line([(x, z), (x + g * 0.62 * k, z + 0.52 * k), (x + g * 0.95 * k, z + 1.25 * k), (x + g * 0.42 * k, z + 1.62 * k), (x + g * 0.20 * k, z + 1.22 * k), (x + g * 0.52 * k, z + 1.08 * k)], 70)
        s.lay(ribbon(c, np.interp(np.linspace(0, 1, 70), [0, 0.2, 1], [0.0015, 0.0060, 0.0022])), cream)
        for i in range(6, 58, 7):
            p, q_ = c[i], c[i + 1]
            a = math.atan2(*(q_ - p)[::-1])
            for h in (1, -1):
                L = k * (0.38 - 0.0038 * i)
                s.lay(drop(*(p + 0.004 * np.array([math.cos(a + h * 1.0), math.sin(a + h * 1.0)])), a + h * 0.80, L, L * 0.44, 0.32 * h), cream if h > 0 else gold)

    # The rose.
    x, z, k = 0.0, 0.66, 0.118
    for i, (rr, n, col, tw) in enumerate(((1.0, 7, "#f2c9b4", 0.0), (0.93, 7, "#e98a82", 0.0), (0.72, 6, "#f6d9c2", 0.4), (0.66, 6, "#dd5f63", 0.4), (0.47, 5, "#f8e3cd", 0.1), (0.42, 5, "#c93a45", 0.1), (0.24, 5, "#fbeed8", 0.7), (0.19, 5, gold, 0.7))):
        s.lay(petals(x, z, k * rr, n, 0.17, tw), col)
        if i % 2 == 1 and i < 7:
            for j in range(n):
                a = tw + j * TAU / n
                for h in (-0.17, 0.0, 0.17):
                    p = np.array([x, z]) + k * rr * 0.90 * np.array([math.cos(a + h), math.sin(a + h)])
                    s.lay(drop(*p, a + h + math.pi, k * rr * 0.30, k * 0.042), "#fff6e6", 0.8)
    for j in range(9):
        a = j * TAU / 9
        s.lay(ring(x + 0.0125 * math.cos(a), z + 0.0125 * math.sin(a), 0.0028, 12), "#8d101c")
    for g in (1, -1):
        kurbits(0.012 * g, 0.785, 0.150, g)
        for a, L in ((-0.5, 0.115), (-1.05, 0.125)):
            a_ = a if g > 0 else math.pi - a
            p = np.array([x, z]) + k * 0.92 * np.array([math.cos(a_), math.sin(a_)])
            e = p + L * np.array([math.cos(a_ - 0.25 * g), math.sin(a_ - 0.25 * g)])
            whole, l_, r_ = leaf([p, (p + e) / 2 + [0.012 * g, 0.004], e], 0.046)
            s.lay(whole, "#f7e6bd")
            q_ = leaf([p, (p + e) / 2 + [0.012 * g, 0.004], e], 0.037)
            s.lay(q_[1], "#4c8a55")
            s.lay(q_[2], "#77a95c")
            s.stroke([p, (p + e) / 2 + [0.012 * g, 0.004], e], (0.0024, 0.0008), "#f7e6bd")
    for i in range(7):
        z0 = 0.375 - i * 0.118
        k = 0.036 - 0.0016 * i
        s.lay(heart(0, z0, k), cream)
        s.lay(heart(0, z0, k * 0.80), "#c93a45")
        s.lay(heart(0, z0 + 0.001, k * 0.36), gold)
        for g in (1, -1):
            for j, (a, L) in enumerate(((0.10, 0.075), (0.62, 0.062), (-0.42, 0.058))):
                a_ = a if g > 0 else math.pi - a
                s.lay(drop(g * k * 1.18, z0 + 0.012 * (j == 1) - 0.012 * (j == 2), a_, L * (1 - 0.04 * i), 0.0125, 0.18 * g * (1 if j != 2 else -1)), cream if j else gold)
            s.lay(ring(g * (k * 1.18 + 0.092 - 0.004 * i), z0 + 0.012, 0.0042, 14), cream)
    s.lay(writing("Mormors", (0.0, -0.525), 0.027), cream)
    for f in fins:
        f.base("#a51522", 0.08)
        f.shade(0.9 + 0.2 * f.fbm(0.08, 7, 4))
        f.lay(S(np.abs(f.D - 0.12), 0.012, 0.010), gold, metal=0.5, rough=0.2)
        f.lay(S(np.abs(f.D - 0.16), 0.005, 0.003), gold, metal=0.5, rough=0.2)
        for z0, a in ((f.mid + 0.02, 0.35), (f.mid - 0.018, 0.0), (f.mid - 0.05, -0.35)):
            f.lay(drop(f.deep * 0.30, z0, a, f.deep * 0.42, 0.020, 0.1), cream)


# --------------------------------------------------------------- Guldfisken --


def plaque(s):
    """Its name, on a little plate of red lacquer: on the gold itself nobody could read it."""
    a = np.linspace(0, 2 * np.pi, 160, endpoint=False)
    plate = lambda rx, rz: np.stack([rx * np.sign(np.cos(a)) * np.abs(np.cos(a)) ** 0.4, -0.546 + rz * np.sign(np.sin(a)) * np.abs(np.sin(a)) ** 0.4], 1)
    s.lay(plate(0.0846, 0.0236), "#7a2410", 0.55, metal=0.2)
    s.lay(plate(0.0828, 0.0218), "#ffdc86", rough=0.16, metal=1.0, high=0.5)
    s.lay(plate(0.0802, 0.0192), "#58100d", rough=0.05, metal=0.0, high=0.3)
    s.lay(writing("Guldfisken", (0.0, -0.5488), 0.0164, weight=0.19), "#ffe6a8", metal=0.0, high=0.42)


def guldfisken(b, deck, under, fins):
    """Gold leaf under glass, laid scale by scale, and fins of enamel. It is a goldfish and it knows what it costs."""
    leafs = ("#e9b64a", "#f4cf72", "#d9983a", "#f0bf58", "#c98330")

    def gold(s, seed, base="#e6b04a"):
        """Leaf: squares a hand wide that never quite meet, fine cracks, and a grain that takes the light."""
        X, Z = s.X, s.Z
        w = 0.004 * (s.fbm(0.05, seed, 3) - 0.5)
        ix, iz = np.floor((X + w) / 0.085), np.floor((Z + w * 1.5 + 0.03 * (ix_ := np.floor((X + w) / 0.085)) % 0.085) / 0.085)
        own = np.modf(np.abs(np.sin(ix * 127.1 + iz * 311.7)) * 43758.5453)[0]
        fx, fz = np.modf(np.abs((X + w) / 0.085))[0], np.modf(np.abs((Z + w * 1.5 + 0.03 * ix_ % 0.085) / 0.085))[0]
        seam = np.minimum(np.minimum(fx, 1 - fx), np.minimum(fz, 1 - fz)) * 0.085
        wear = s.fbm(0.018, seed + 1, 4)
        c = rgb(base) * (0.93 + 0.12 * own + 0.10 * (s.fbm(0.006, seed + 2, 3) - 0.5))[..., None]
        s.C[:] = c
        s.lay(S(0.0010 - seam, 0, 0.0008) * S(wear, 0.35, 0.6), "#7a3d14", 0.55)
        crack = np.abs(s.fbm(0.022, seed + 3, 4) - 0.5)
        s.lay(S(0.004 - crack, 0, 0.003) * S(wear, 0.52, 0.72), "#8b4a18", 0.6)
        s.metal[:] = 1.0
        s.rough[:] = 0.24 + 0.14 * own + 0.10 * wear

    s = deck
    X, Z = s.X, s.Z
    gold(s, 121)
    # Scales: the size of a thumb, smaller towards head and tail, each cut and laid at its own angle.
    p = 0.0345
    row = np.floor(Z / (p * 0.60))
    best = np.full(s.n, 9.0, np.float32)
    own = np.zeros(s.n, np.float32)
    cx_, cz_ = np.zeros(s.n, np.float32), np.zeros(s.n, np.float32)
    for dr in (0, 1, 2):
        rz = row + dr
        cx = (np.round(X / p + 0.5 * (rz % 2)) - 0.5 * (rz % 2)) * p
        d = np.hypot(X - cx, (Z - rz * p * 0.60) * 1.04) / (p * 0.62)
        hit = (d < 1) & (best > 8)
        best = np.where(hit, d, best)
        own = np.where(hit, np.modf(np.abs(np.sin(cx * 9127.1 + rz * 311.7)) * 4375.5)[0], own)
        cx_, cz_ = np.where(hit, cx, cx_), np.where(hit, rz * p * 0.60, cz_)
    q = np.clip(np.abs(X) / np.maximum(s.out, 0.02), 0, 1)
    body = S(0.44 - Z - 0.10 * (1 - q), 0, 0.004) * S(Z, -0.62, -0.60)
    tone = np.stack([np.choose((own * 5).astype(int).clip(0, 4), [rgb(c)[i] for c in leafs]) for i in range(3)], -1)
    warm = S(q, 0.30, 0.95)
    tone = tone + (rgb("#d2521f") - tone) * (0.72 * warm * (0.5 + 0.5 * own))[..., None]
    s.lay(body, tone * (0.90 + 0.2 * s.fbm(0.006, 125, 3))[..., None])
    s.lay(body * S(best, 0.86, 0.93), "#6b2a0d", 0.9, metal=0.4)
    s.lay(body * S(0.055 - np.abs(best - 0.79), 0, 0.03), "#ffe9a8", 0.75)
    # Engraved: a few lines fan out from the root of each.
    fan = np.abs(np.modf(np.abs(np.arctan2(Z - cz_, X - cx_) * 3.6))[0] - 0.5)
    s.lay(body * S(0.10 - fan, 0, 0.06) * S(best, 0.15, 0.3) * S(0.72 - best, 0, 0.1), "#8f4a16", 0.55)
    s.high += body * (0.9 * (1 - np.clip(best, 0, 1)) - 0.5 * S(best, 0.86, 0.95))
    # Every scale lies a little differently, and the light finds them one at a time.
    s.rough += body * 0.16 * (own - 0.5)

    def cell(P, colour, rim=0.0030, n=90, closed=True, **touch):
        """Enamel in a wall of gold wire."""
        o = smooth_line(P, n, closed=closed)
        s.lay(o, colour, metal=0.0, rough=0.06, high=-0.3)
        s.lay(ribbon(np.vstack([o, o[:3]]), rim), "#f7d683", metal=1.0, rough=0.18, high=0.5)
        return o

    deep = lambda a, c, z0, z1: (lambda X_, Z_: mix(a, c, S(Z_, z0, z1)))
    # The head.
    head = [(0, 0.350), (0.080, 0.392), (0.150, 0.455), (0.176, 0.520), (0.150, 0.640), (0.080, 0.775), (0, 0.840), (-0.080, 0.775), (-0.150, 0.640), (-0.176, 0.520), (-0.150, 0.455), (-0.080, 0.392)]
    s.lay(((q < 1.2) & (Z > 0.340 + 0.10 * np.clip(q, 0, 1) ** 1.6)).astype(np.float32), mix("#e8832c", "#c23a17", S(q, 0.1, 0.95)), metal=0.55, rough=0.20)
    for g in (1, -1):
        gill = smooth_line([(0.0, 0.338), (0.075 * g, 0.362), (0.145 * g, 0.418), (0.190 * g, 0.500)], 60)
        s.lay(ribbon(gill, np.interp(np.linspace(0, 1, 60), [0, 0.5, 1], [0.004, 0.0075, 0.002])), "#f7d683", metal=1.0, rough=0.18)
        s.lay(ribbon(gill + [0, 0.012], np.interp(np.linspace(0, 1, 60), [0, 0.5, 1], [0.0006, 0.0028, 0.0006])), "#7a2410", metal=0.2)
        cell([(0.030 * g, 0.415), (0.082 * g, 0.432), (0.132 * g, 0.490), (0.126 * g, 0.520), (0.070 * g, 0.480), (0.030 * g, 0.455)], deep("#ffd34f", "#ef7a22", 0.41, 0.52))
        ex, ez = 0.098 * g, 0.590
        for k, c, mt in ((0.043, "#f7d683", 1.0), (0.0385, "#0c5a66", 0.0), (0.0345, "#29b3ae", 0.0), (0.0275, "#f7d683", 1.0), (0.0255, "#fff7e2", 0.0), (0.0175, "#10161c", 0.0)):
            s.lay(ring(ex, ez, k, 80), c, metal=mt, rough=0.18 if mt else 0.05)
        s.lay(ring(ex - 0.006, ez + 0.0075, 0.0055, 24), "#ffffff", metal=0.0)
        s.lay(ring(ex + 0.0065, ez - 0.006, 0.0026, 16), "#ffffff", 0.8, metal=0.0)
        for j in range(3):
            s.lay(ring(0.030 * g + 0.012 * g * j, 0.700 - 0.017 * j, 0.0042 - 0.0006 * j, 16), "#f7d683", metal=1.0)
        s.lay(ribbon(smooth_line([(0.0, 0.800), (0.030 * g, 0.785), (0.052 * g, 0.752)], 24), np.linspace(0.0052, 0.0014, 24)), "#6b1c0c", metal=0.1)
        # Fins that lie along its sides, five cells each, from amber to blood.
        for j in range(5):
            t0, t1 = j / 5, (j + 1) / 5
            root = np.array([0.150 * g, 0.330])
            fanp = lambda t, L: root + L * np.array([g * math.sin(0.06 - 0.62 * t), -math.cos(0.06 - 0.62 * t)])
            P = [fanp(t0 + 0.02, 0.040), fanp(t0 + 0.02, 0.150), fanp((t0 + t1) / 2, 0.232 - 0.05 * abs(j - 1.4)), fanp(t1 - 0.02, 0.150), fanp(t1 - 0.02, 0.040)]
            cell(P, (lambda X_, Z_: mix("#ffb52e", "#d1301b", S(0.33 - Z_, 0.04, 0.21))), 0.0026, 60)
    # The back fin, a comb of flame.
    for i in range(8):
        z = 0.235 - i * 0.052
        k = 1 - abs(i - 3.2) / 7
        for g in (1, -1):
            cell([(0.0015 * g, z), (0.024 * g * k, z - 0.006), (0.030 * g * k, z - 0.056 * k - 0.012), (0.0015 * g, z - 0.044)], deep("#d1301b", "#ffb52e", z - 0.07, z), 0.0022, 40)
    # The tail: long cells that run out into both points of it.
    for g in (1, -1):
        for j in range(5):
            t = j / 4
            a0 = np.array([(0.012 + 0.030 * t) * g, -0.598 + 0.016 * t])
            m1 = np.array([(0.020 + 0.080 * t) * g, -0.720 + 0.02 * t])
            e = np.array([(0.052 + 0.150 * t) * g, -0.888 + 0.075 * t])
            w = np.array([0.0085 + 0.005 * t, 0.003])
            cell([a0 - w * [g, 0], m1 - [0.012 * g, 0.0], e, m1 + [0.012 * g, 0.004], a0 + w * [g, 0]], (lambda X_, Z_: mix("#ffb52e", "#c22418", S(-0.60 - Z_, 0.02, 0.22))), 0.0026, 70)
    s.line_in(0.011, 0.0035, "#7a2410", metal=0.2, rough=0.1)
    s.line_in(0.0145, 0.0022, "#fbe3a0", metal=1.0, rough=0.16)
    s.lay(np.abs(X) < 0.0011, "#7a2410", S(0.33 - Z, 0, 0.02) * S(Z, -0.60, -0.58))
    plaque(s)

    # Below: a night pond in lacquer, three small ones of its kind, and the ripples they leave, in gold.
    s = under
    X, Z = s.X, s.Z
    s.base("#06303c", 0.045)
    s.C[:] = mix("#0b4350", "#041c2a", np.clip(S(np.abs(X), 0.02, 0.24) * 0.7 + 0.5 * (s.fbm(0.3, 126, 4) - 0.4), 0, 1))
    line = dict(metal=1.0, rough=0.20)
    spots = ((-0.030, 0.475, 0.108, 2.15), (0.048, 0.150, 0.128, -0.75), (-0.040, -0.175, 0.105, 0.95))
    for n_, (x, z, k, a) in enumerate(spots):
        d = np.hypot(X - x, Z - z)
        for j in range(9):
            rr = k * (1.10 + 0.30 * j)
            own_ = np.ones(s.n, bool)
            for m_, (x2, z2, k2, _) in enumerate(spots):
                if m_ != n_:
                    own_ &= np.hypot(X - x2, Z - z2) / k2 >= d / k
            s.lay((np.abs(d - rr) < 0.0013 * (1 - 0.06 * j)) & own_, "#e9b64a", (0.92 - 0.085 * j) * (0.65 + 0.5 * s.fbm(0.05, 127, 3)), **line)
    dust = np.random.default_rng(6).random(s.n, np.float32) > 0.9975
    s.lay(gaussian_filter(dust.astype(np.float32), 0.7) * 2.2 * S(s.fbm(0.16, 128, 4), 0.45, 0.75), "#ffd97a", **line)

    def small(x, z, k, a):
        up = lambda P: turned(np.asarray(P, float), a - math.pi / 2, (x, z), k)
        for g in (1, -1):
            s.lay(up(smooth_line([(0.0, -0.40), (0.16 * g, -0.62), (0.46 * g, -1.02), (0.40 * g, -1.20), (0.14 * g, -0.98), (0.02 * g, -0.70)], 60, closed=True)), "#d9472a", 0.94, metal=0.35, rough=0.12)
            s.lay(up(smooth_line([(0.16 * g, 0.22), (0.46 * g, 0.10), (0.56 * g, -0.16), (0.34 * g, -0.10), (0.17 * g, 0.02)], 50, closed=True)), "#d9472a", 0.94, metal=0.35, rough=0.12)
            for i in range(4):
                s.lay(up(ribbon(smooth_line([(0.02 * g, -0.45), ((0.07 + 0.07 * i) * g, -0.78), ((0.16 + 0.085 * i) * g, -1.12 + 0.03 * i)], 16), np.linspace(0.018, 0.008, 16))), "#ffd97a", 0.9, **line)
                s.lay(up(ribbon(smooth_line([(0.17 * g, 0.16 - 0.04 * i), (0.32 * g, 0.07 - 0.05 * i), (0.50 * g, -0.03 - 0.045 * i)], 12), np.linspace(0.016, 0.006, 12))), "#ffd97a", 0.9, **line)
        body_ = smooth_line([(0, 0.62), (0.13, 0.50), (0.215, 0.20), (0.17, -0.16), (0.055, -0.48), (-0.055, -0.48), (-0.17, -0.16), (-0.215, 0.20), (-0.13, 0.50)], 90, closed=True)
        s.lay(up(body_), lambda X_, Z_: mix("#ffd97a", "#e2792a", S(np.hypot(X_ - x, Z_ - z), 0.02 * k, 0.34 * k)), metal=0.9, rough=0.2)
        s.lay(up(ribbon(np.vstack([body_, body_[:2]]), 0.022)), "#fbe3a0", **line)
        for i in range(6):
            for j in range(-2, 3):
                v, u = 0.24 - i * 0.105, (j + 0.5 * (i % 2)) * 0.078
                if abs(u) < 0.185 * (1 - 0.13 * i) - 0.02:
                    o = ring(u, v, 0.044, 20)[10:21]
                    s.lay(up(ribbon(o, 0.010)), "#8f3a12", 0.85, metal=0.3)
        for g in (1, -1):
            s.lay(up(ring(0.115 * g, 0.40, 0.040, 20)), "#fff7e2", metal=0.0)
            s.lay(up(ring(0.118 * g, 0.405, 0.024, 16)), "#10161c", metal=0.0)

    for q_ in spots:
        small(*q_)
    # Lily leaves at the edges.
    for x, z, k, a in ((0.150, 0.395, 0.056, 2.6), (-0.180, 0.235, 0.066, 0.3), (0.172, -0.135, 0.058, 2.9), (-0.172, -0.325, 0.050, 0.8), (0.176, -0.52, 0.040, 3.6), (0.085, 0.640, 0.034, 3.9)):
        th = np.linspace(a + 0.22, a + TAU - 0.22, 60)
        P = np.vstack([[x, z], np.stack([x + k * np.cos(th), z + k * np.sin(th)], 1)])
        s.lay(P, "#0f6156", metal=0.0, rough=0.08)
        s.lay(ribbon(np.vstack([P, P[:2]]), 0.0022), "#e9b64a", **line)
        for t in np.linspace(a + 0.5, a + TAU - 0.5, 9):
            s.lay(ribbon(np.array([(x + 0.12 * k * math.cos(t), z + 0.12 * k * math.sin(t)), (x + 0.86 * k * math.cos(t), z + 0.86 * k * math.sin(t))]), (0.0014, 0.0006)), "#e9b64a", 0.85, **line)
    s.line_in(0.013, 0.0060, "#e9b64a", metal=1.0, rough=0.2)
    s.line_in(0.0215, 0.0014, "#e9b64a", 0.9, metal=1.0, rough=0.2)
    s.lay(writing("Guldfisken", (0.012, -0.362), 0.0175, weight=0.19), "#f3c765", metal=0.9)
    for f in fins:
        f.C[:] = mix("#ffb52e", "#c22418", S(f.D, 0.1, 1.0))
        f.rough[:] = 0.06
        rays = np.abs(np.modf(np.abs(np.arctan2(f.X + 0.05, f.Z - f.mid - 0.10) * 5.2))[0] - 0.5)
        f.lay(S(0.085 - rays, 0, 0.03), "#f7d683", metal=1.0, rough=0.18)
        f.lay(S(0.07 - f.D, 0, 0.01), "#f7d683", metal=1.0, rough=0.18)


# --------------------------------------------------------------- the boards --

# Fins: where (x, z), how long at the root, how deep, how far the tip is swept back, how much of the root's length is left up there,
# leaning out and pointing in (degrees), how thick, and which picture on the sheet it wears.
SIDE = dict(base=0.112, deep=0.114, sweep=0.052, tip=0.30, cant=7, toe=2.6, thick=0.0085)

BOARDS = {
    "gamla": dict(
        paint=gamla, plug=-0.88, jet=-1.04, pad=(-0.835, -0.42, 0.150, 0.026),
        shape=dict(
            outline=[(-1.0, 0), (-0.996, 0.05), (-0.978, 0.092), (-0.93, 0.124), (-0.86, 0.152), (-0.74, 0.188), (-0.58, 0.219), (-0.38, 0.243), (-0.16, 0.256), (0.05, 0.259), (0.25, 0.251), (0.43, 0.231), (0.59, 0.198), (0.72, 0.158), (0.83, 0.112), (0.91, 0.070), (0.96, 0.0385), (0.99, 0.0165), (1.0, 0)],
            thick=0.064, nose_up=0.140, tail_up=0.060),
        fins=[dict(x=0.148, z=-0.665, **SIDE), dict(x=-0.148, z=-0.665, **SIDE), dict(x=0, z=-0.855, **{**SIDE, "cant": 0, "toe": 0, "deep": 0.108, "base": 0.104})]),
    "bordet": dict(
        paint=bordet, plug=-0.92, jet=-1.09, pad=None,
        shape=dict(
            outline=[(-1.05, 0), (-1.045, 0.075), (-1.02, 0.122), (-0.95, 0.163), (-0.82, 0.206), (-0.60, 0.248), (-0.30, 0.277), (0.05, 0.290), (0.40, 0.286), (0.70, 0.262), (0.93, 0.220), (1.09, 0.170), (1.21, 0.114), (1.285, 0.056), (1.31, 0)],
            thick=0.084, nose_up=0.150, tail_up=0.045, crown=4.2, soft=2.2, apex=0.46, tuck=0.13, hollow=0.001, vee=0.0, thin=(0.50, 0.52)),
        fins=[dict(x=0.165, z=-0.70, **{**SIDE, "deep": 0.112, "base": 0.118, "thick": 0.012}), dict(x=-0.165, z=-0.70, **{**SIDE, "deep": 0.112, "base": 0.118, "thick": 0.012}), dict(x=0, z=-0.90, **{**SIDE, "cant": 0, "toe": 0, "thick": 0.012})]),
    "sillen": dict(
        paint=sillen, plug=-0.70, jet=-0.86, pad=None,
        shape=dict(
            outline=[(-0.92, 0.132), (-0.905, 0.147), (-0.86, 0.162), (-0.74, 0.191), (-0.56, 0.224), (-0.32, 0.254), (-0.06, 0.270), (0.16, 0.266), (0.35, 0.240), (0.51, 0.195), (0.63, 0.143), (0.71, 0.092), (0.76, 0.046), (0.78, 0)],
            notch=[(-0.92, 0.132), (-0.908, 0.118), (-0.885, 0.092), (-0.850, 0.056), (-0.815, 0.020), (-0.798, 0.0)],
            thick=0.064, nose_up=0.085, tail_up=0.036, crown=3.0, apex=0.40, hollow=0.003, thin=(0.30, 0.30)),
        fins=[dict(x=0.152, z=-0.62, base=0.232, deep=0.122, sweep=0.072, tip=0.26, cant=4, toe=1.2, thick=0.0095, fillet=True), dict(x=-0.152, z=-0.62, base=0.232, deep=0.122, sweep=0.072, tip=0.26, cant=4, toe=1.2, thick=0.0095, fillet=True)]),
    "potatisen": dict(
        paint=potatisen, plug=-0.88, jet=-1.03, pad=None,
        shape=dict(
            outline=[(-0.99, 0), (-0.982, 0.050), (-0.955, 0.098), (-0.89, 0.145), (-0.77, 0.194), (-0.57, 0.240), (-0.30, 0.272), (0.02, 0.280), (0.33, 0.270), (0.58, 0.240), (0.77, 0.195), (0.90, 0.142), (0.985, 0.085), (1.02, 0.042), (1.03, 0)],
            thick=0.070, nose_up=0.105, tail_up=0.042, crown=2.3, soft=2.0, apex=0.48, tuck=0.15, hollow=0.002, vee=0.003, thin=(0.36, 0.38)),
        fins=[dict(x=0, z=-0.80, base=0.162, deep=0.196, sweep=0.118, tip=0.30, cant=0, toe=0, thick=0.0095), dict(x=0.160, z=-0.645, **{**SIDE, "deep": 0.082, "base": 0.092}), dict(x=-0.160, z=-0.645, **{**SIDE, "deep": 0.082, "base": 0.092})]),
    "lagom": dict(
        paint=lagom, plug=-0.855, jet=-1.0, pad=(-0.80, -0.42, 0.145, 0.026),
        shape=dict(
            outline=[(-0.96, 0), (-0.956, 0.045), (-0.94, 0.082), (-0.89, 0.121), (-0.79, 0.164), (-0.62, 0.207), (-0.40, 0.237), (-0.15, 0.249), (0.08, 0.248), (0.30, 0.232), (0.50, 0.199), (0.66, 0.154), (0.78, 0.106), (0.86, 0.063), (0.905, 0.028), (0.92, 0)],
            thick=0.061, nose_up=0.130, tail_up=0.056, crown=2.6, hollow=0.005),
        fins=[dict(x=0.140, z=-0.635, **SIDE), dict(x=-0.140, z=-0.635, **SIDE), dict(x=0, z=-0.82, **{**SIDE, "cant": 0, "toe": 0})]),
    "tvillingarna": dict(
        paint=tvillingarna, plug=-0.735, jet=-0.89, pad=None,
        shape=dict(
            outline=[(-0.94, 0.100), (-0.93, 0.113), (-0.89, 0.128), (-0.80, 0.153), (-0.715, 0.176), (-0.690, 0.196), (-0.655, 0.206), (-0.54, 0.228), (-0.34, 0.251), (-0.10, 0.2625), (0.12, 0.259), (0.33, 0.236), (0.52, 0.194), (0.67, 0.142), (0.77, 0.092), (0.83, 0.048), (0.86, 0)],
            notch=[(-0.94, 0.100), (-0.930, 0.088), (-0.910, 0.066), (-0.880, 0.036), (-0.856, 0.012), (-0.848, 0.0)],
            thick=0.063, nose_up=0.105, tail_up=0.042, crown=2.7, hollow=0.003, vee=0.004),
        fins=[dict(x=0.158, z=-0.655, base=0.142, deep=0.140, sweep=0.060, tip=0.34, cant=6, toe=3, thick=0.0095, fillet=True), dict(x=-0.158, z=-0.655, base=0.142, deep=0.140, sweep=0.060, tip=0.34, cant=6, toe=3, thick=0.0095, fillet=True)]),
    "blixten": dict(
        paint=blixten, plug=-0.825, jet=-0.96, pad=(-0.79, -0.42, 0.142, 0.028),
        shape=dict(
            outline=[(-0.92, 0), (-0.918, 0.058), (-0.905, 0.092), (-0.86, 0.126), (-0.76, 0.164), (-0.60, 0.202), (-0.38, 0.228), (-0.14, 0.236), (0.08, 0.232), (0.28, 0.214), (0.46, 0.178), (0.60, 0.132), (0.70, 0.086), (0.77, 0.046), (0.808, 0.018), (0.82, 0)],
            thick=0.054, nose_up=0.128, tail_up=0.060, crown=2.9, apex=0.34, tuck=0.07, hollow=0.006, thin=(0.20, 0.28)),
        fins=[dict(x=0.136, z=-0.60, **{**SIDE, "sweep": 0.060}), dict(x=-0.136, z=-0.60, **{**SIDE, "sweep": 0.060}), dict(x=0, z=-0.785, **{**SIDE, "cant": 0, "toe": 0, "sweep": 0.060})]),
    "mormors": dict(
        paint=mormors, plug=-0.95, jet=-1.10, pad=None,
        shape=dict(
            outline=[(-1.10, 0), (-1.092, 0.016), (-1.06, 0.040), (-0.98, 0.078), (-0.84, 0.123), (-0.62, 0.170), (-0.34, 0.212), (0.0, 0.241), (0.30, 0.250), (0.62, 0.240), (0.93, 0.210), (1.20, 0.166), (1.43, 0.115), (1.60, 0.068), (1.71, 0.032), (1.76, 0.013), (1.78, 0)],
            thick=0.078, nose_up=0.205, tail_up=0.062, crown=2.3, apex=0.36, tuck=0.08, hollow=0.001, vee=0.005, thin=(0.24, 0.30)),
        fins=[dict(x=0, z=-0.80, base=0.165, deep=0.212, sweep=0.128, tip=0.28, cant=0, toe=0, thick=0.0105), dict(x=0.112, z=-0.62, **{**SIDE, "deep": 0.088, "base": 0.096}), dict(x=-0.112, z=-0.62, **{**SIDE, "deep": 0.088, "base": 0.096})]),
    "guldfisken": dict(
        paint=guldfisken, plug=-0.70, jet=-0.86, pad=None,
        shape=dict(
            outline=[(-0.95, 0.152), (-0.932, 0.164), (-0.88, 0.172), (-0.78, 0.182), (-0.64, 0.206), (-0.44, 0.238), (-0.18, 0.258), (0.06, 0.259), (0.28, 0.243), (0.47, 0.207), (0.62, 0.160), (0.73, 0.110), (0.80, 0.064), (0.84, 0.026), (0.85, 0)],
            notch=[(-0.95, 0.152), (-0.936, 0.138), (-0.905, 0.108), (-0.862, 0.066), (-0.822, 0.030), (-0.796, 0.008), (-0.790, 0.0)],
            thick=0.062, nose_up=0.105, tail_up=0.044, crown=2.7, hollow=0.004, vee=0.003, thin=(0.26, 0.26)),
        fins=[dict(x=0.150, z=-0.60, base=0.150, deep=0.132, sweep=0.098, tip=0.20, cant=7, toe=3, thick=0.0090, fillet=True), dict(x=-0.150, z=-0.60, base=0.150, deep=0.132, sweep=0.098, tip=0.20, cant=7, toe=3, thick=0.0090, fillet=True), dict(x=0.112, z=-0.77, base=0.112, deep=0.100, sweep=0.074, tip=0.20, cant=5, toe=1.5, thick=0.0085, fillet=True), dict(x=-0.112, z=-0.77, base=0.112, deep=0.100, sweep=0.074, tip=0.20, cant=5, toe=1.5, thick=0.0085, fillet=True)]),
}


class Fins(Sheet):
    """The strip beside the board where its fins are painted: x from the root (0) down, z along it. D is 0 at the root and 1 at the tip."""

    def __init__(s, deep, z0, z1):
        super().__init__(-0.008, deep + 0.006, z0, z1)
        s.deep, s.mid = deep, (z0 + z1) / 2
        s.D = np.clip(s.X / deep, 0, 1)


class Mesh:
    """Points with a way they face and a place on the sheet, and triangles."""

    def __init__(s):
        s.V, s.N, s.U, s.F, s.n = [], [], [], [], 0

    def add(s, V, F, U, N=None, same=None):
        V, U, F = np.asarray(V, float), np.asarray(U, float), np.asarray(F, int)
        g = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
        keep = np.linalg.norm(g, axis=1) > 1e-11
        F, g = F[keep], g[keep]
        if N is None:
            # Points that lie in one place share the way they face, so a seam in the paint is not one in the gloss.
            _, at = np.unique(np.round(V * 2e5).astype(np.int64), axis=0, return_inverse=True)
            at = at.ravel()
            acc = np.zeros((at.max() + 1, 3))
            e = V[F]
            for c in range(3):
                a, b_, d = e[:, c], e[:, (c + 1) % 3], e[:, (c + 2) % 3]
                ang = np.arccos(np.clip((unit(b_ - a) * unit(d - a)).sum(1), -1, 1))
                np.add.at(acc, at[F[:, c]], unit(g) * ang[:, None])
            N = unit(acc)[at]
        s.V.append(V)
        s.N.append(N)
        s.U.append(U)
        s.F.append(F + s.n)
        s.n += len(V)

    def arrays(s):
        return np.vstack(s.V), np.vstack(s.N), np.vstack(s.U), np.vstack(s.F)


def grid(m, n, flip=False):
    i, j = np.meshgrid(np.arange(m - 1), np.arange(n - 1), indexing="ij")
    a = (i * n + j).ravel()
    q = np.stack([a, a + 1, a + n + 1, a + n], 1)
    if flip:
        q = q[:, ::-1]
    return np.vstack([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])


class Atlas:
    """Where on the sheet a point of the deck, of the bottom or of a fin has its paint."""

    def __init__(s, deck, under, strip):
        s.deck, s.under, s.strip = deck, under, strip
        px = lambda q: (q.n[1] // FINE, q.n[0] // FINE)
        (wd, hd), (wu, hu) = px(deck), px(under)
        ws = max([px(q)[0] for q in strip] + [40])
        hs = sum(px(q)[1] + GAP for q in strip) + 64
        s.w = wd + GAP + wu + GAP + ws
        s.h = max(hd, hu, hs)
        # Texture sizes a card likes: whole fours.
        s.w, s.h = -(-s.w // 4) * 4, -(-s.h // 4) * 4
        s.at = {"deck": (0, 0), "under": (wd + GAP, 0)}
        y = 0
        for i, q in enumerate(strip):
            s.at[i] = (wd + GAP + wu + GAP, y)
            y += px(q)[1] + GAP
        s.patch = (wd + GAP + wu + GAP, y)
        # Flat colours for what is too small to paint: the jet's housing, its lip, its throat, the leash cup.
        s.flat = {"body": 0, "lip": 1, "throat": 2, "cup": 3}

    def uv(s, which, x, z):
        q = s.deck if which == "deck" else s.under if which == "under" else s.strip[which]
        ox, oy = s.at[which]
        return np.stack([(ox + (np.asarray(x) - q.x0) * PX) / s.w, (oy + (q.z1 - np.asarray(z)) * PX) / s.h], -1)

    def spot(s, name):
        i = s.flat[name]
        return np.array([(s.patch[0] + 5 + (i % 2) * 12 + 4) / s.w, (s.patch[1] + 5 + (i // 2) * 12 + 4) / s.h])

    def sheets(s, body, lip):
        out = []
        for i in (0, 1):
            im = np.zeros((s.h, s.w, 3), np.float32)
            im[:] = (0.5, 0.5, 0.0) if i else (0.5, 0.5, 0.5)
            for k, q in (("deck", s.deck), ("under", s.under), *enumerate(s.strip)):
                a = q.kept[i]
                ox, oy = s.at[k]
                im[oy : oy + a.shape[0], ox : ox + a.shape[1]] = a
                # The nearest paint goes on past the edge, so no smaller copy of it bleeds.
                im[oy : oy + a.shape[0], ox + a.shape[1] : ox + a.shape[1] + GAP] = a[:, -1:][:, :, :][: im[oy : oy + a.shape[0], ox + a.shape[1] : ox + a.shape[1] + GAP].shape[0]] if ox + a.shape[1] < s.w else 0
                if oy + a.shape[0] < s.h:
                    im[oy + a.shape[0] : oy + a.shape[0] + GAP, ox : ox + a.shape[1]] = a[-1:]
            x, y = s.patch
            for name, c, t in (("body", body, (0.5, 0.20, 0.0)), ("lip", lip, (0.5, 0.22, 0.4)), ("throat", "#08090c", (0.5, 0.6, 0.0)), ("cup", "#17191f", (0.5, 0.4, 0.0))):
                k = s.flat[name]
                im[y + 5 + (k // 2) * 12 : y + 17 + (k // 2) * 12, x + 5 + (k % 2) * 12 : x + 17 + (k % 2) * 12] = t if i else rgb(c)
            out.append(im)
        return out


def hull(m, b, atlas, n, ku, kd):
    """The body: both halves, deck and bottom, and the wall in the cut of the tail."""
    z = b.stations(n)
    inn, w = b.inner(z), b.w(z)
    for side in (1, -1):
        rows = {}
        for under in (False, True):
            if under:
                th = np.linspace(0, 1, ku)
                k = 1 - b.tuck
                # Close together round the tuck, wide apart over the flat.
                u = np.r_[1 - (1 - k) * S(np.linspace(0, 1, max(3, ku // 2)), 0, 1), np.linspace(k, 0, ku - max(3, ku // 2) + 1)[1:]]
            else:
                th = np.linspace(0, math.pi / 2, kd)
                u = np.sin(th) ** (2 / b.crown * 1.25)
                u[-1] = 1.0
            a = np.where(w > 1e-9, inn / np.maximum(w, 1e-9), 0)[:, None]
            U = a + (1 - a) * u[None, :]
            X = U * w[:, None]
            Z = z[:, None] * np.ones_like(X)
            Y = b.height(X, Z, under)
            s_ = b.over(X, Z, under)
            rows[under] = (X, Y, Z)
            V = np.stack([X * side, Y, Z], -1)
            # Nose up and looked at from above his left is on the left; from below it is on the right.
            uv = atlas.uv("under" if under else "deck", s_ * side * (1 if under else -1), Z)
            # The deck runs from the middle to the rail and the bottom back again, so both turn the same way.
            m.parts.append((V.reshape(-1, 3), grid(len(z), len(u), flip=side > 0), uv.reshape(-1, 2)))
        if b.cut is not None:
            cut = z <= b.cut + 1e-9
            i = np.nonzero(cut)[0]
            i = np.r_[i, i[-1] + 1] if z[i[-1]] < b.cut - 1e-6 else i
            (X, Y, Z), (X2, Y2, Z2) = rows[False], rows[True]
            top = np.stack([X[i, 0] * side, Y[i, 0], Z[i, 0]], -1)
            low = np.stack([X2[i, -1] * side, Y2[i, -1], Z2[i, -1]], -1)
            V = np.stack([top, low], 1)
            uv = atlas.uv("deck", -b.over(X[i, :1], Z[i, :1], False)[:, 0] * side, Z[i, 0])
            m.wall.append((V.reshape(-1, 3), grid(len(i), 2, flip=side > 0), np.repeat(uv, 2, 0)))


def fin(m, b, atlas, i, f, rows, cols):
    """One fin: a foil, raked back, standing on the curve of the bottom."""
    t = np.linspace(0, 1, rows)
    t = 1 - (1 - t) ** 1.35
    lead = f["base"] / 2 - f["sweep"] * (0.62 * t + 0.38 * t**2.4) - f["base"] * 0.04 * np.sin(math.pi * t)
    chord = f["base"] * (1 - (1 - f["tip"]) * t**1.25) * np.sqrt(np.clip(1 - t**9, 0, 1))
    lead = lead - (f["base"] * (1 - (1 - f["tip"]) * t**1.25) - chord) * 0.35
    s_ = 0.5 - 0.5 * np.cos(np.linspace(0, math.pi, cols))
    side = 1 if f["x"] > 0 else -1 if f["x"] < 0 else 0
    a, toe = math.radians(f["cant"]) * side, math.radians(f["toe"]) * side
    for face in (1, -1):
        foil = 2.6 * np.sqrt(s_) * (1 - s_) ** 0.9 * 0.5
        T = f["thick"] * (1 - 0.68 * t)[:, None] * foil[None, :] * 1.0
        if f.get("fillet"):
            # Glassed on: it runs out into the board.
            T = T + 0.006 * np.exp(-t[:, None] / 0.05) * np.sqrt(np.clip(np.sin(math.pi * np.clip(s_, 0.0, 1.0)), 0, 1))[None, :]
        zl = lead[:, None] - chord[:, None] * s_[None, :]
        d = -f["deep"] * t[:, None] * np.ones((1, cols))
        x = face * T
        X, Y = x * math.cos(a) - d * math.sin(a), x * math.sin(a) + d * math.cos(a)
        X, Zl = X - zl * math.sin(toe), zl * math.cos(toe)
        Z = f["z"] + Zl
        y0 = b.height(np.full(cols, abs(f["x"])), Z[0], True)[None, :] + 0.003
        V = np.stack([f["x"] + X, y0 + Y, Z], -1)
        uv = atlas.uv(i, -d * 0 + f["deep"] * t[:, None] * np.ones((1, cols)), f["zc"] + zl)
        m.add(V.reshape(-1, 3), grid(rows, cols, flip=face > 0), uv.reshape(-1, 2))


def grip(m, b, atlas, z0, z1, wide, kick, rows, cols):
    """The pad: three pieces with a kick to push against. Its paint is the deck's."""
    for a, c in ((-1.0, -0.36), (-0.33, 0.33), (0.36, 1.0)):
        z = np.r_[z0, z0 + 0.0022, np.linspace(z0 + 0.0075, z1 - 0.004, rows), z1 - 0.0018, z1]
        w = np.minimum(wide, b.w(z) - 0.026) * (1 - 0.16 * S(z, z1 - 0.10, z1))
        u = np.r_[a, a + 0.012, np.linspace(a + 0.03, c - 0.03, cols), c - 0.012, c]
        X = w[:, None] * u[None, :]
        Z = z[:, None] * np.ones_like(X)
        h = 0.0052 + kick * S(z0 + 0.080 - Z, 0.0, 0.066)
        h[[0, -1]] = -0.001
        h[:, [0, -1]] = -0.001
        Y = b.height(X, Z, False) + h
        uv = atlas.uv("deck", -b.over(X, Z, False), Z)
        m.add(np.stack([X, Y, Z], -1).reshape(-1, 3), grid(len(z), len(u), flip=True), uv.reshape(-1, 2))


def cup(m, b, atlas, z):
    """What the leash is tied to."""
    n = 12
    y = float(b.height(0.0, z, False))
    th = np.linspace(0, TAU, n + 1)
    rows = [(0.0158, -0.002), (0.0150, 0.0026), (0.0128, 0.0034), (0.0108, 0.0024), (0.0094, -0.004), (0.0002, -0.0045)]
    V = np.stack([np.stack([r * np.cos(th), np.full(n + 1, y + h), z + r * np.sin(th)], -1) for r, h in rows])
    m.add(V.reshape(-1, 3), grid(len(rows), n + 1, flip=True), np.tile(atlas.spot("cup"), (V.shape[0] * V.shape[1], 1)))
    # The bar across it.
    q = np.linspace(-0.0100, 0.0100, 5)
    th = np.linspace(0, TAU, 7)
    V = np.stack([np.stack([np.full(7, x), y + 0.0004 + 0.0017 * np.cos(th), z + 0.0017 * np.sin(th)], -1) for x in q])
    m.add(V.reshape(-1, 3), grid(5, 7), np.tile(atlas.spot("lip"), (35, 1)))


def jet(m, b, atlas, out, n):
    """A slim housing under the tail with its outlet looking backwards: where a tail is cut in two it lies in the cut."""
    # z before the outlet, half width, half height, how far below the bottom its middle sits
    rows = [(0.440, 0.003, 0.001, -0.004), (0.410, 0.021, 0.006, 0.000), (0.345, 0.037, 0.014, 0.004), (0.250, 0.044, 0.020, 0.006), (0.140, 0.042, 0.024, 0.005), (0.058, 0.035, 0.0255, 0.002), (0.022, 0.0305, 0.026, -0.001), (0.003, 0.0290, 0.026, -0.002)]
    if n < 10:
        rows = rows[1::2]
    th = np.linspace(0, TAU, n + 1)

    def tube(rows, name, flip):
        V = []
        for dz, w, h, d in rows:
            z = out + dz
            y = float(b.rocker(max(b.tail, z))) + 0.010 - d
            V.append(np.stack([w * np.cos(th), y + h * np.sin(th), np.full(n + 1, z)], -1))
        V = np.array(V)
        m.add(V.reshape(-1, 3), grid(len(rows), n + 1, flip), np.tile(atlas.spot(name), (V.shape[0] * V.shape[1], 1)))

    tube(rows, "body", True)
    tube([(0.003, 0.0290, 0.0260, -0.002), (0.0, 0.0264, 0.0234, -0.002), (0.0012, 0.0228, 0.0202, -0.002)], "lip", True)
    tube([(0.0012, 0.0228, 0.0202, -0.002), (0.030, 0.0198, 0.0174, -0.002), (0.040, 0.0010, 0.0010, -0.002)], "throat", True)


# The housing of its jet, and the ring round the outlet.
JETS = {
    "gamla": ("#23272e", "#46d3d9"), "bordet": ("#f4ecd9", "#d9503f"), "sillen": ("#c9d6da", "#f0f5f5"), "potatisen": ("#3f8a47", "#8cc15a"), "lagom": ("#0d4f5a", "#ef6c4d"),
    "tvillingarna": ("#23181f", "#f5b344"), "blixten": ("#15161c", "#ffe14a"), "mormors": ("#5c0a14", "#f0c463"), "guldfisken": ("#0a3440", "#f7d683"),
}


def build(name):
    """Everything about one board: two meshes, two sheets, and its measures."""
    spec = BOARDS[name]
    b = Shape(**spec["shape"])
    deck, under = Side(b, False), Side(b, True)
    kinds, strip = [], []
    for f in spec["fins"]:
        key = (f["base"], f["deep"], f["sweep"])
        if key not in kinds:
            kinds.append(key)
            q = Fins(f["deep"], -f["base"] / 2 - f["sweep"] - 0.006, f["base"] / 2 + 0.006)
            strip.append(q)
        f["zc"] = 0.0
        f["i"] = kinds.index(key)

    spec["paint"](b, deck, under, strip)
    # Where the housing of the jet, a fin and the cup meet the board, less light gets in.
    for f in spec["fins"]:
        d = np.hypot((under.X - f["x"]) / 0.010, np.maximum(np.abs(under.Z - f["z"]) - f["base"] * 0.46, 0) / 0.010)
        under.shade(1 - 0.42 * np.exp(-(d**2)))
    d = np.hypot(np.maximum(np.abs(under.X) - 0.040, 0) / 0.010, np.maximum(under.Z - spec["jet"] - 0.40, 0) / 0.030)
    under.shade(1 - 0.34 * np.exp(-(d**2)))
    d = np.hypot(deck.X, deck.Z - spec["plug"])
    deck.shade(1 - 0.40 * np.exp(-((np.maximum(d - 0.0155, 0) / 0.004) ** 2)))
    for q in (deck, under, *strip):
        q.kept = q.done()
    atlas = Atlas(deck, under, strip)
    out = []
    for far in (False, True):
        m = Mesh()
        m.parts, m.wall = [], []
        hull(m, b, atlas, 14 if far else 40, 4 if far else 9, 5 if far else 10)
        # All of the skin at once, so that it is smooth over its seams; the wall in the cut has edges of its own.
        for group in (m.parts, m.wall):
            if not group:
                continue
            o = np.r_[0, np.cumsum([len(p[0]) for p in group])]
            m.add(np.vstack([p[0] for p in group]), np.vstack([p[1] + k for p, k in zip(group, o)]), np.vstack([p[2] for p in group]))
        for f in spec["fins"]:
            fin(m, b, atlas, f["i"], f, 3 if far else 8, 3 if far else 7)
        if not far:
            if spec["pad"]:
                grip(m, b, atlas, *spec["pad"], 7, 3)
            cup(m, b, atlas, spec["plug"])
        jet(m, b, atlas, spec["jet"], 6 if far else 14)
        V, N, U, F = m.arrays()
        # Every triangle turned the way its points face.
        g = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
        out.append((V, N, U, F))
    size = dict(long=round(b.nose - b.tail, 3), wide=round(2 * b.half, 3), thick=b.t0, tail=round(b.tail, 3), nose=round(b.nose, 3), deck=round(float(b.height(0.0, 0.0, False)), 4), plug=spec["plug"], jet=[round(float(b.rocker(max(b.tail, spec["jet"]))) + 0.012, 3), spec["jet"]])
    return dict(name=name, meshes=out, sheets=atlas.sheets(*JETS[name]), size=size)


# -------------------------------------------------------------------- file --


def webp(im, quality):
    q = Image.fromarray(np.clip(np.round(im * 255), 0, 255).astype(np.uint8))
    f = io.BytesIO()
    q.save(f, "WEBP", quality=quality, method=6)
    return f.getvalue()


def half(im):
    """What it is like to the touch needs fewer dots than what colour it is."""
    return im.reshape(im.shape[0] // 2, 2, im.shape[1] // 2, 2, 3).mean((1, 3))


def write(path, boards, quality=(86, 88)):
    """One glb: a material a board with its two sheets, a near and a far mesh. Written by hand, so that its numbers can be small."""
    bin_, views, acc, images, textures, materials, meshes, nodes = bytearray(), [], [], [], [], [], [], []

    def view(data, target=None, stride=None):
        while len(bin_) % 4:
            bin_.append(0)
        v = dict(buffer=0, byteOffset=len(bin_), byteLength=len(data))
        if target:
            v["target"] = target
        if stride:
            v["byteStride"] = stride
        bin_.extend(data)
        views.append(v)
        return len(views) - 1

    def accessor(a, kind, comp, target, stride=None, normalized=False, bounds=False, count=None):
        d = dict(bufferView=view(a.tobytes(), target, stride), componentType=comp, count=count or len(a), type=kind)
        if normalized:
            d["normalized"] = True
        if bounds:
            d["min"], d["max"] = a.min(0).tolist(), a.max(0).tolist()
        acc.append(d)
        return len(acc) - 1

    report = []
    for q in boards:
        t = []
        bytes_ = []
        for im, k in zip((q["sheets"][0], half(q["sheets"][1])), quality):
            data = webp(im, k)
            bytes_.append(len(data))
            images.append(dict(bufferView=view(data), mimeType="image/webp", name=f"{q['name']}_{'paint' if k == quality[0] else 'touch'}"))
            textures.append(dict(sampler=0, extensions=dict(EXT_texture_webp=dict(source=len(images) - 1))))
            t.append(len(textures) - 1)
        materials.append(dict(name=q["name"], pbrMetallicRoughness=dict(baseColorTexture=dict(index=t[0]), metallicRoughnessTexture=dict(index=t[1]), metallicFactor=1.0, roughnessFactor=1.0)))
        tris = []
        for lod, (V, N, U, F) in enumerate(q["meshes"]):
            n8 = np.zeros((len(N), 4), np.int8)
            n8[:, :3] = np.round(np.clip(N, -1, 1) * 127)
            prim = dict(
                attributes=dict(POSITION=accessor(V.astype("<f4"), "VEC3", 5126, 34962, bounds=True), NORMAL=accessor(n8, "VEC3", 5120, 34962, 4, True), TEXCOORD_0=accessor(np.round(np.clip(U, 0, 1) * 65535).astype("<u2"), "VEC2", 5123, 34962, 4, True)),
                indices=accessor(F.astype("<u2").reshape(-1), "SCALAR", 5123, 34963), material=len(materials) - 1)
            meshes.append(dict(name=f"{q['name']}_lod{lod}", primitives=[prim]))
            nodes.append(dict(name=f"{q['name']}_lod{lod}", mesh=len(meshes) - 1, extras=q["size"] if lod == 0 else {}))
            tris.append(len(F))
        report.append(f"{q['name']:13s} {tris[0]:5d} / {tris[1]:4d} triangles, sheet {q['sheets'][0].shape[1]} x {q['sheets'][0].shape[0]}, {bytes_[0] / 1024:.0f} + {bytes_[1] / 1024:.0f} KB  {json.dumps(q['size'])}")
    while len(bin_) % 4:
        bin_.append(0)
    doc = dict(
        asset=dict(version="2.0", generator="scripts/dyning/blender/boards.py"), extensionsUsed=["EXT_texture_webp", "KHR_mesh_quantization"], extensionsRequired=["EXT_texture_webp", "KHR_mesh_quantization"],
        scene=0, scenes=[dict(nodes=list(range(len(nodes))))], nodes=nodes, meshes=meshes, materials=materials, textures=textures, images=images,
        samplers=[dict(magFilter=9729, minFilter=9987, wrapS=33071, wrapT=33071)], accessors=acc, bufferViews=views, buffers=[dict(byteLength=len(bin_))])
    head = json.dumps(doc, separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    body = struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(head) + 8 + len(bin_)) + struct.pack("<I4s", len(head), b"JSON") + head + struct.pack("<I4s", len(bin_), b"BIN\0") + bytes(bin_)
    tmp = path + ".part"
    with open(tmp, "wb") as f:
        f.write(body)
    os.replace(tmp, path)
    print("\n".join(report))
    print(f"{path}: {len(body) / 1e6:.2f} MB")


# -------------------------------------------------------------------- look --


def portrait(q, path, size=(1100, 640)):
    """Deck and bottom side by side, standing, in Blender's path tracer: to see whether the shape and the gloss hold up."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    V, N, U, F = q["meshes"][0]
    imgs = []
    for i, im in enumerate(q["sheets"]):
        f = f"{path}.{i}.png"
        Image.fromarray(np.clip(np.round(im * 255), 0, 255).astype(np.uint8)).save(f)
        imgs.append(bpy.data.images.load(f))
    imgs[1].colorspace_settings.name = "Non-Color"
    me = bpy.data.meshes.new("board")
    me.vertices.add(len(V))
    me.vertices.foreach_set("co", np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1).astype(np.float32).ravel())
    me.loops.add(len(F) * 3)
    me.loops.foreach_set("vertex_index", F.astype(np.int32).ravel())
    me.polygons.add(len(F))
    me.polygons.foreach_set("loop_start", (np.arange(len(F)) * 3).astype(np.int32))
    me.update(calc_edges=True)
    me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
    me.normals_split_custom_set_from_vertices(np.stack([N[:, 0], -N[:, 2], N[:, 1]], 1).astype(np.float32))
    uv = me.uv_layers.new(name="UVMap")
    c = U[F].reshape(-1, 2).copy()
    c[:, 1] = 1 - c[:, 1]
    uv.data.foreach_set("uv", c.astype(np.float32).ravel())
    m = bpy.data.materials.new("board")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    a, t = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeTexImage")
    a.image, t.image = imgs
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.0024
    nt.links.new(a.outputs[0], p.inputs["Base Color"])
    nt.links.new(t.outputs[0], sep.inputs[0])
    nt.links.new(sep.outputs["Green"], p.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], p.inputs["Metallic"])
    nt.links.new(sep.outputs["Red"], bump.inputs["Height"])
    nt.links.new(bump.outputs[0], p.inputs["Normal"])
    p.inputs["Coat Weight"].default_value = 0.7
    p.inputs["Coat Roughness"].default_value = 0.03
    me.materials.append(m)
    from mathutils import Matrix, Vector

    long = V[:, 2].max() - V[:, 2].min()
    mid = (V[:, 2].max() + V[:, 2].min()) / 2
    for i, turn in enumerate((0, 180, 78)):
        o = bpy.data.objects.new(f"b{i}", me)
        sc.collection.objects.link(o)
        # Stand it on its tail: the nose (-y in Blender) up, the deck to the camera (-y).
        up = Matrix(((1, 0, 0), (0, 0, -1), (0, -1, 0))).to_4x4()
        o.matrix_world = Matrix.Translation((-0.70 + i * 0.68, 0, 0)) @ Matrix.Rotation(math.radians(turn + (14 if i < 2 else 0)), 4, "Z") @ up @ Matrix.Translation((0, mid, 0))
    bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 2.2, 0), rotation=(math.pi / 2, 0, 0))
    g = bpy.data.materials.new("wall")
    g.use_nodes = True
    g.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.42, 0.40, 0.36, 1)
    bpy.context.object.data.materials.append(g)
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.68, 0.85, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.7
    for rot, e, col, soft in (((58, 0, -36), 3.4, (1, 0.9, 0.76), 0.06), ((75, 0, 60), 0.8, (0.7, 0.8, 1), 0.5)):
        bpy.ops.object.light_add(type="SUN", rotation=[math.radians(v) for v in rot])
        bpy.context.object.data.energy, bpy.context.object.data.color, bpy.context.object.data.angle = e, col, soft
    bpy.ops.object.light_add(type="AREA", location=(-1.6, -2.4, 1.0), rotation=(math.radians(66), 0, math.radians(-34)))
    bpy.context.object.data.energy, bpy.context.object.data.size, bpy.context.object.data.size_y, bpy.context.object.data.shape = 26, 0.5, 2.6, "RECTANGLE"
    bpy.ops.object.camera_add(location=(0, -6, 0.0), rotation=(math.pi / 2, 0, 0))
    cam = bpy.context.object
    sc.camera = cam
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = (long + 0.12) * size[0] / size[1]
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.view_settings.view_transform = "AgX"
    sc.render.image_settings.file_format = "JPEG"
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    for i in (0, 1):
        os.remove(f"{path}.{i}.png")


def reshaped(n, kept):
    """The paint of a board that has been built before, and its shape anew."""
    global FINE
    with open(kept, "rb") as f:
        old = pickle.load(f)
    BOARDS[n]["paint"] = lambda *a: None
    fine, FINE = FINE, 1
    q = build(n)
    FINE = fine
    assert q["sheets"][0].shape == old["sheets"][0].shape, f"{n}: its measures are others now, it has to be painted again"
    q["sheets"] = old["sheets"]
    return q


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opt = dict(a[2:].split("=", 1) if "=" in a else (a[2:], "") for a in sys.argv[1:] if a.startswith("--"))
    out = args[0] if args else os.path.join(REPO, "public", "dyning")
    os.makedirs(out, exist_ok=True)
    names = opt["only"].split(",") if opt.get("only") else list(BOARDS)
    for n in names:
        if opt.get("shapes"):
            q = reshaped(n, os.path.join(opt["shapes"], f"{n}.pickle"))
        else:
            q = build(n)
        if opt.get("parts"):
            os.makedirs(opt["parts"], exist_ok=True)
            with open(os.path.join(opt["parts"], f"{n}.pickle"), "wb") as f:
                pickle.dump(q, f)
        if "keep" in opt:
            os.makedirs(opt["keep"], exist_ok=True)
            for im, k in zip(q["sheets"], ("paint", "touch")):
                Image.fromarray(np.clip(np.round(im * 255), 0, 255).astype(np.uint8)).save(os.path.join(opt["keep"], f"{n}_{k}.png"))
        if "look" in opt:
            os.makedirs(opt["look"], exist_ok=True)
            portrait(q, os.path.join(opt["look"], f"{n}.jpg"))
        write(os.path.join(out, f"board-{n}.v1.glb"), [q])


if __name__ == "__main__":
    main()
