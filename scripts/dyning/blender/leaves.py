"""
Surferdude: the picture everything green close by is cut out of.

One square metre of leaves, painted leaf by leaf with numbers: outline,
midrib, side veins, the swell between them, age, holes. Two pictures come
of it, side by side in one file (near.v1.glb): colour with its outline, and
a relief (the slope of the leaf in rg, how much light comes through it in b).

TILES says where each thing lies in it, in parts of the whole.
"""
import math

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

W, H, SS = 2048, 2048, 2
TAU = math.tau

# name: x, y, wide, high in pixels of the finished picture
BOX = {
    "broad": (0, 0, 512, 512), "slim": (512, 0, 512, 512), "bloom": (1024, 0, 512, 512), "fern": (1536, 0, 192, 512), "dense": (1728, 0, 320, 320),
    "crab": (1728, 320, 192, 192), "blade": (1920, 320, 64, 192), "plain": (1984, 320, 64, 192),
    "monstera": (0, 512, 384, 512), "taro": (384, 512, 320, 512), "strap": (704, 512, 256, 512), "vine": (960, 512, 256, 256), "cover": (960, 768, 256, 256),
    "dead0": (1216, 512, 128, 128), "dead1": (1344, 512, 128, 128), "dead2": (1216, 640, 128, 128), "dead3": (1344, 640, 128, 128),
    "daisy": (1216, 768, 128, 128), "star": (1344, 768, 128, 128), "pink": (1216, 896, 128, 128), "shell": (1344, 896, 128, 128),
    "liana": (1472, 512, 256, 512), "weed": (1728, 512, 128, 512), "frond": (1856, 512, 192, 512),
    "palm": (0, 1024, 256, 1024), "flame": (256, 1024, 512, 512), "grass": (768, 1024, 512, 512), "meadow": (1280, 1024, 384, 512), "dune": (1664, 1024, 384, 512),
    "croton": (256, 1536, 512, 512), "claw": (768, 1536, 256, 512), "sun": (1024, 1536, 256, 256), "bells": (1024, 1792, 256, 256),
    "litter": (1280, 1536, 256, 256), "sticks": (1536, 1536, 256, 256), "bits": (1792, 1536, 256, 256), "wrack": (1280, 1792, 512, 256), "roots": (1792, 1792, 256, 256),
}
TILES = {k: (x / W, y / H, w / W, h / H) for k, (x, y, w, h) in BOX.items()}


def lin(h):
    c = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def ss(a, b, t):
    t = np.clip((t - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Paint:
    """A piece of the picture, twice as fine as it will be."""

    def __init__(self, w, h, seed):
        self.w, self.h = w * SS, h * SS
        self.c = np.zeros((self.h, self.w, 3), np.float32)
        self.a = np.zeros((self.h, self.w), np.float32)
        self.n = np.zeros((self.h, self.w, 2), np.float32)
        self.t = np.full((self.h, self.w), 0.5, np.float32)
        self.r = np.random.default_rng(seed)
        g = np.random.default_rng(seed + 1).normal(size=(self.h, self.w)).astype(np.float32)
        self.fine = ndi.gaussian_filter(g, 1.6, mode="wrap") * 5
        self.slow = ndi.gaussian_filter(g, 14, mode="wrap") * 45

    def box(self, x, y, r):
        i0, i1 = max(0, int(x - r)), min(self.w, int(x + r) + 2)
        j0, j1 = max(0, int(y - r)), min(self.h, int(y + r) + 2)
        if i1 <= i0 or j1 <= j0:
            return None
        Y, X = np.mgrid[j0:j1, i0:i1].astype(np.float32)
        return slice(j0, j1), slice(i0, i1), X, Y

    def leaf(self, x, y, ang, L, wide, col, *, a=0.62, b=0.85, veins=7, slant=0.55, bend=0.0, saw=0.0, teeth=16, tilt=(0, 0), split=0.0, holes=0.0, vein=None, puff=0.5, fold=0.35, dull=0.0, tip=0.0, old=0.0, shade=0.5):
        """x, y: where it is held, pixels of the finished picture; ang: 0 to the right, grows downwards; L: long; wide: over L."""
        x, y, L = x * SS, y * SS, L * SS
        got = self.box(x, y, L * 1.08)
        if got is None:
            return
        J, I, X, Y = got
        ca, sa = math.cos(ang), math.sin(ang)
        u = ((X - x) * ca + (Y - y) * sa) / L
        v = (-(X - x) * sa + (Y - y) * ca) / L - bend * (u * (1 - u) * 1.6)
        uc = np.clip(u, 0, 1)
        half = 0.5 * wide * np.clip(np.sin(math.pi * uc ** a), 0, 1) ** b * (1 - tip * uc ** 6)
        if saw:
            k = uc * teeth
            half = half * (1 - saw * (k - np.floor(k)) * ss(0.05, 0.2, uc))
        av = np.abs(v)
        q = av / np.maximum(half, 1e-4)
        inside = (u > 0) & (u < 1) & (av < half)
        side = np.sign(v)
        # Side veins run out and forward; the two halves are not quite opposite each other.
        run = uc * veins - q ** 0.85 * slant * veins * 0.32 + 0.23 * (side > 0)
        f = run - np.floor(run)
        near = np.minimum(f, 1 - f)
        if split:
            # Torn between the veins, from the edge in.
            deep = split * (0.65 + 0.35 * np.sin(np.floor(run) * 2.7 + side))
            inside &= ~((np.abs(f - 0.5) < 0.17 * ss(1 - deep, 1.0, q) + 0.015) & (q > 1 - deep) & (uc > 0.1) & (uc < 0.93))
            # And a row of windows by the rib.
            inside &= ~((np.abs(f - 0.5) < 0.12) & (np.abs(q - 0.24) < 0.07) & (uc > 0.2) & (uc < 0.8) & (split > 0.5))
        if holes:
            inside &= self.slow[J, I] * 0.6 + self.fine[J, I] * 0.4 < 1.9 - holes
        if not inside.any():
            return
        rib = np.exp(-(v * L / (SS * (1.7 - 1.1 * uc) * max(1.0, L / 330))) ** 2)
        line = ss(0.085, 0.0, near) * (1 - 0.55 * q) * ss(0.02, 0.12, uc) * (1 - rib)
        high = puff * 0.055 * L * wide * np.sin(math.pi * f) ** 0.7 * (1 - q ** 3) * 0.33 + fold * L * half * q ** 1.5 * 0.55 + 0.5 * self.fine[J, I] * SS * 0.25
        gy, gx = np.gradient(high)
        nx, ny = -gx + tilt[0], -gy + tilt[1]
        # A leaf throws a soft shadow on those under it.
        if shade:
            under = np.clip(1.6 - av / np.maximum(half + 0.03, 1e-4) * 1.1, 0, 1) * ((u > -0.03) & (u < 1.03)) * ~inside
            self.c[J, I] *= (1 - shade * under)[..., None]
            self.t[J, I] *= 1 - 0.4 * under
        lo, mid, hi = col
        tone = np.clip(0.5 + 0.16 * self.slow[J, I] + 0.10 * self.fine[J, I] + 0.28 * (uc - 0.5) + 0.12 * np.sin(math.pi * f) - 0.10 * q, 0, 1)[..., None]
        c = np.where(tone < 0.5, lo + (mid - lo) * tone * 2, mid + (hi - mid) * (tone * 2 - 1))
        vc = hi * 1.25 + 0.02 if vein is None else vein
        c = c + (vc - c) * np.clip(rib * 0.85 + line * 0.42, 0, 1)[..., None]
        # The edge catches the light, and goes first when it gets old.
        c = c * (1 + 0.22 * ss(0.86, 0.98, q) - 0.10 * ss(0.5, 0.86, q))[..., None]
        if old:
            burn = ss(0.75, 1.1, q * 0.55 + 0.45 * uc + 0.16 * self.slow[J, I] + 0.12 * self.fine[J, I] + 0.5 * old - 0.25)
            c = c + (lin("#a67f3a") * (0.7 + 0.2 * self.fine[J, I][..., None]) - c) * np.clip(burn, 0, 1)[..., None]
        if dull:
            c = c + (c.mean(-1, keepdims=True) - c) * dull
        self.c[J, I] = np.where(inside[..., None], np.clip(c, 0.002, 1), self.c[J, I])
        self.a[J, I] = np.where(inside, 1, self.a[J, I])
        self.n[J, I, 0] = np.where(inside, nx, self.n[J, I, 0])
        self.n[J, I, 1] = np.where(inside, ny, self.n[J, I, 1])
        self.t[J, I] = np.where(inside, 0.92 - 0.55 * rib - 0.22 * line - 0.1 * self.fine[J, I] * 0.3, self.t[J, I])

    def blade(self, x0, y0, out, bow, high, w, col, tone=1.0, tip=0.0):
        """One blade of grass from (x0, y0) up: how far its tip is to the side, how much of that it does at the end, how high, how wide at the foot. tip: how dry its end is."""
        x0, y0, out, bow, high, w = (v * SS for v in (x0, y0, out, bow, high, w))
        lo, hi = min(0, out + min(bow, 0)) - w - 2, max(0, out + max(bow, 0)) + w + 2
        i0, i1, j0, j1 = max(0, int(x0 + lo)), min(self.w, int(x0 + hi) + 1), max(0, int(y0 - high)), min(self.h, int(y0) + 1)
        if i1 <= i0 or j1 <= j0:
            return
        Y, X = np.mgrid[j0:j1, i0:i1].astype(np.float32)
        t = np.clip((y0 - Y) / high, 0, 1)
        half = 0.5 * w * (0.62 + 0.75 * t) * (1 - t ** 2.6) + 0.35 * SS * (1 - t)
        v = (X - x0 - out * t - bow * t ** 3) / np.maximum(half, 0.3)
        m = np.abs(v) < 1
        if not m.any():
            return
        J, I = slice(j0, j1), slice(i0, i1)
        near = np.clip(1.9 - np.abs(v) * 0.75, 0, 1) * ~m * (1 - t) ** 0.5
        self.c[J, I] *= (1 - 0.42 * near)[..., None]
        lo_, mid, hi_ = col
        k = t[..., None]
        c = np.where(k < 0.5, lo_ + (mid - lo_) * k * 2, mid + (hi_ - mid) * (k * 2 - 1)) * tone
        c = c * (1 + 0.20 * np.sign(v) + 0.34 * np.exp(-(v / 0.16) ** 2) + 0.05 * self.fine[J, I])[..., None]
        if tip:
            c = c + (lin("#c9ad66") * tone - c) * (ss(1 - tip, 1.0, t))[..., None]
        self.c[J, I] = np.where(m[..., None], np.clip(c, 0.002, 1), self.c[J, I])
        self.a[J, I] = np.where(m, 1, self.a[J, I])
        self.n[J, I, 0] = np.where(m, v * 0.55, self.n[J, I, 0])
        self.n[J, I, 1] = np.where(m, -0.1, self.n[J, I, 1])
        self.t[J, I] = np.where(m, 0.35 + 0.6 * t, self.t[J, I])

    def twig(self, pts, r0, r1, col):
        """A line of wood or stalk through those points."""
        p = np.array(pts, float) * SS
        seg = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        s = np.linspace(0, seg[-1], max(3, int(seg[-1] / 3)))
        px, py = np.interp(s, seg, p[:, 0]), np.interp(s, seg, p[:, 1])
        for i, (x, y) in enumerate(zip(px, py)):
            r = (r0 + (r1 - r0) * i / len(px)) * SS
            got = self.box(x, y, r + 1)
            if got is None:
                continue
            J, I, X, Y = got
            d = np.hypot(X - x, Y - y) / r
            m = d < 1
            self.c[J, I] = np.where(m[..., None], col * (1.05 - 0.55 * d[..., None] ** 2) * (1 + 0.12 * self.fine[J, I][..., None]), self.c[J, I])
            self.a[J, I] = np.where(m, 1, self.a[J, I])
            self.n[J, I, 0] = np.where(m, (X - x) / r * 0.8, self.n[J, I, 0])
            self.n[J, I, 1] = np.where(m, (Y - y) / r * 0.8, self.n[J, I, 1])
            self.t[J, I] = np.where(m, 0.0, self.t[J, I])

    def dot(self, x, y, r, c, t=0.3):
        got = self.box(x * SS, y * SS, r * SS + 1)
        if got is None:
            return
        J, I, X, Y = got
        d = np.hypot(X - x * SS, Y - y * SS) / (r * SS)
        m = d < 1
        self.c[J, I] = np.where(m[..., None], c * (1.1 - 0.5 * d[..., None] ** 2), self.c[J, I])
        self.a[J, I] = np.where(m, 1, self.a[J, I])
        self.n[J, I, 0] = np.where(m, (X - x * SS) / (r * SS) * 0.7, self.n[J, I, 0])
        self.n[J, I, 1] = np.where(m, (Y - y * SS) / (r * SS) * 0.7, self.n[J, I, 1])
        self.t[J, I] = np.where(m, t, self.t[J, I])


GREEN = dict(
    broad=(lin("#1f4a22"), lin("#3f7a2c"), lin("#86ab3e")), slim=(lin("#17402b"), lin("#2f6b38"), lin("#7ea54b")), young=(lin("#3f7a24"), lin("#79a934"), lin("#c3d65a")),
    fern=(lin("#1f5226"), lin("#4a8b30"), lin("#a2c54a")), wax=(lin("#123a22"), lin("#256034"), lin("#5d9446")), beach=(lin("#2f6a34"), lin("#5a9440"), lin("#a3c25c")),
)


def cluster(P, col, *, twigs, leaf, slim, wood, seed, a=0.62, b=0.85, veins=7, saw=0.0, per=7, young=None, coats=None, rib=None):
    """Twigs that come out of the bottom middle and end in rosettes: the way a branch looks when one stands before it."""
    r = np.random.default_rng(seed)
    w, h = P.w / SS, P.h / SS
    ends = []
    for x1, y1, k in twigs:
        x0, y0 = w * 0.5 + (x1 - 0.5) * w * 0.12, h * 1.02
        cx, cy = w * (0.5 + (x1 - 0.5) * 0.45), h * (y1 + (1 - y1) * 0.42)
        t = np.linspace(0, 1, 9)[:, None]
        q = (1 - t) ** 2 * np.array([x0, y0]) + 2 * t * (1 - t) * np.array([cx, cy]) + t ** 2 * np.array([x1 * w, y1 * h])
        ends.append((q, k))
    order = []
    for q, k in ends:
        P.twig(q, 4.2 * k, 1.6, wood)
        d = np.gradient(q, axis=0)
        # Down the twig in pairs, then the rosette at its end: the old and dark ones first, the young ones on top.
        for i in np.linspace(1.2, 7.4, per):
            j = int(i)
            p = q[j] + (q[j + 1] - q[j]) * (i - j)
            th = math.atan2(d[j][1], d[j][0])
            for s in (-1, 1):
                order.append((r.uniform(0, 1) + 0.1 * i, p, th + s * r.uniform(0.6, 1.25), r.uniform(0.78, 1.1), 0.25 + 0.06 * i))
        th = math.atan2(d[-1][1], d[-1][0])
        for m in range(per):
            g = 1 - m / max(per - 1, 1)
            order.append((1.5 + (1 - g) * 1.2 + r.uniform(0, 0.2), q[-1], th + (m % 2 * 2 - 1) * g * 2.3 + r.uniform(-0.25, 0.25), 0.72 + 0.4 * g * r.uniform(0.8, 1.1), 0.95 - 0.35 * g))
    order.sort(key=lambda o: o[0])
    lo, mid, hi = col
    for z, p, th, k, lit in order:
        tone = r.uniform(0.80, 1.18) * (0.62 + 0.5 * lit)
        coat = (lo, mid, hi) if coats is None else coats[int(r.integers(0, len(coats)))]
        c = [q * tone * np.array([r.uniform(0.92, 1.12), 1, r.uniform(0.85, 1.1)]) for q in coat]
        if young is not None and lit > 0.8 and r.uniform() < 0.5:
            c = [q * tone for q in young]
        L = leaf * k
        P.leaf(p[0], p[1], th, L, slim * r.uniform(0.85, 1.15), c, a=a, b=b, veins=veins, bend=r.uniform(-0.14, 0.14), saw=saw, tilt=(r.uniform(-0.35, 0.35), r.uniform(-0.45, 0.2)), tip=0.3, old=max(0, r.uniform(-0.6, 0.35)) if coats is None else 0, puff=0.7, vein=rib)
    return ends


def bloom5(P, x, y, r0, petals, heart, r, round_=0.62, n=5, throat=None):
    spin = r.uniform(0, TAU)
    for i in range(n):
        th = spin + i / n * TAU + r.uniform(-0.06, 0.06)
        P.leaf(x, y, th, r0, round_ * r.uniform(0.92, 1.08), petals, a=1.35, b=0.6, veins=3, slant=0.2, bend=0.12, puff=0.25, fold=0.5, vein=petals[1] * 0.92, tilt=(0.25 * math.cos(th), 0.25 * math.sin(th)), shade=0.28)
    if throat is not None:
        for i in range(n):
            P.leaf(x, y, spin + i / n * TAU, r0 * 0.36, 0.5, throat, a=1.0, b=0.6, veins=2, puff=0.1, fold=0.1, shade=0)
    P.dot(x, y, r0 * 0.13, heart, 0.2)


def paint():
    out = {}
    r = np.random.default_rng(77)
    G = GREEN
    wood = lin("#6b5238")

    P = Paint(512, 512, 1)
    cluster(P, G["broad"], twigs=[(0.16, 0.42, 0.8), (0.86, 0.38, 0.8), (0.32, 0.17, 1), (0.68, 0.14, 1), (0.5, 0.36, 1)], leaf=112, slim=0.52, wood=wood, seed=4, per=6, young=G["young"])
    out["broad"] = P
    P = Paint(512, 512, 2)
    cluster(P, G["slim"], twigs=[(0.12, 0.5, 0.8), (0.9, 0.46, 0.8), (0.24, 0.2, 1), (0.76, 0.2, 1), (0.5, 0.12, 1), (0.5, 0.45, 1)], leaf=104, slim=0.33, wood=lin("#7d6a50"), seed=9, a=0.72, b=1.0, veins=11, per=7, young=G["young"])
    out["slim"] = P
    P = Paint(512, 512, 3)
    cluster(P, G["wax"], twigs=[(0.15, 0.44, 0.8), (0.85, 0.42, 0.8), (0.3, 0.2, 1), (0.7, 0.17, 1), (0.5, 0.4, 1)], leaf=108, slim=0.62, wood=lin("#6d5a40"), seed=14, a=0.6, b=0.9, veins=5, saw=0.16, per=6, young=G["broad"])
    red = (lin("#8e0f16"), lin("#d3242a"), lin("#f0584a"))
    for x, y, k in ((160, 128, 60), (352, 100, 66), (258, 214, 56), (80, 236, 48), (430, 226, 52)):
        bloom5(P, x, y, k, red, lin("#ffd34d"), r, 0.72, throat=(lin("#4a0710"),) * 3)
        P.twig([(x, y), (x + 14, y + 20), (x + 20, y + 34)], 2.2, 1.6, lin("#f3b83a"))
        for q in range(7):
            P.dot(x + 14 + 1.2 * q, y + 20 + 2.6 * q + r.uniform(-2, 2), 2.4, lin("#ffd85a"))
    out["bloom"] = P

    # One frond of a fern, its foot at the bottom, long as the tile is high.
    P = Paint(192, 512, 4)
    n = 25
    P.twig([(96, 511), (92, 380), (94, 250), (98, 120), (100, 14)], 3.2, 1.0, lin("#6f7a34"))
    for i in range(n):
        t = i / (n - 1)
        y = 478 - 462 * t ** 0.93
        L = 92 * (0.42 + 0.58 * ss(0, 0.2, np.array(t))) * (1 - t) ** 0.72 + 7
        for s in (-1, 1):
            c = [q * r.uniform(0.85, 1.12) * (0.82 + 0.3 * t) for q in G["fern"]]
            P.leaf(95 + 3 * math.sin(3 * t), y + s * 2, (0 if s > 0 else math.pi) - s * (0.32 + 0.35 * t), L, 0.27, c, a=0.5, b=0.75, veins=9, saw=0.42, teeth=9, bend=-0.16 * s, puff=0.6, fold=0.2, tip=0.3, tilt=(0.2 * s, 0), shade=0.35)
    out["fern"] = P

    # A wall of leaves with no gap in it, dark: what is inside of a crown.
    P = Paint(320, 320, 5)
    P.c[:] = lin("#10260f"); P.a[:] = 1; P.t[:] = 0.1
    for i in range(210):
        x, y, th = r.uniform(-30, 350), r.uniform(-30, 350), r.uniform(0, TAU)
        k = 0.45 + 0.55 * i / 210
        for ox in (-320, 0, 320):
            for oy in (-320, 0, 320):
                if -80 < x + ox < 400 and -80 < y + oy < 400:
                    P.leaf(x + ox, y + oy, th, 74, 0.5, [q * k for q in G["broad"]], tilt=(0.3 * math.cos(th * 3), 0.3 * math.sin(th * 5)), old=0)
    out["dense"] = P

    # Where a crab lives: a hole, and the balls of sand it has thrown out.
    P = Paint(192, 192, 6)
    sand = lin("#d9bd8c")
    for i in range(420):
        a = r.uniform(0, TAU); arm = r.integers(0, 9) / 9 * TAU + r.normal(0, 0.12)
        a = arm if r.uniform() < 0.75 else a
        d = 15 + 74 * r.uniform() ** 0.8
        P.dot(96 + math.cos(a) * d, 96 + math.sin(a) * d, r.uniform(1.8, 4.2) * (1.15 - d / 180), sand * r.uniform(0.62, 1.05), 0)
    P.dot(96, 96, 17, sand * 0.62, 0); P.dot(97, 97, 12.5, lin("#2a1d10"), 0); P.dot(98, 99, 8, lin("#0d0805"), 0)
    out["crab"] = P

    P = Paint(64, 192, 7)
    v = (np.arange(P.h) / P.h)[:, None]; u = (np.arange(P.w) / P.w)[None]
    P.a[:] = 1
    k = 0.86 + 0.10 * np.cos(u * TAU * 5) * np.ones_like(v) + 0.16 * np.exp(-((u - 0.5) / 0.05) ** 2) + 0.05 * P.fine
    P.c[:] = (k * 0.92)[..., None]; P.n[..., 0] = (u - 0.5) * 1.1; P.t[:] = 0.85
    out["blade"] = P
    P = Paint(64, 192, 8)
    P.a[:] = 1; P.c[:] = np.clip(0.82 + 0.07 * P.fine + 0.05 * P.slow, 0, 1)[..., None]; P.t[:] = 0
    P.n[..., 0] = P.fine * 0.06; P.n[..., 1] = np.roll(P.fine, 7, 0) * 0.06
    out["plain"] = P

    # Two leaves as big as a child: one torn into windows, one whole.
    P = Paint(384, 512, 9)
    P.leaf(192, 470, -math.pi / 2, 462, 0.80, G["wax"], a=0.55, b=0.62, veins=8, slant=0.9, split=0.86, puff=1.0, fold=0.10, tip=0.2, vein=lin("#8fae62"), old=0.1, shade=0)
    P.twig([(192, 511), (192, 470)], 5, 4, lin("#4f7a3a"))
    out["monstera"] = P
    P = Paint(320, 512, 10)
    for s in (-1, 1):
        P.leaf(160 + s * 6, 330, math.pi / 2 - s * 0.42, 150, 0.72, G["broad"], a=0.8, b=0.7, veins=4, slant=0.5, puff=0.8, fold=0.1, shade=0, vein=lin("#a9c070"))
    P.leaf(160, 346, -math.pi / 2, 338, 0.86, G["broad"], a=0.42, b=0.72, veins=7, slant=0.9, puff=1.0, fold=0.12, tip=0.4, vein=lin("#b3c878"), old=0.05, shade=0)
    out["taro"] = P
    P = Paint(256, 512, 11)
    P.leaf(128, 508, -math.pi / 2, 500, 0.44, [q * np.array([1.1, 1.08, 0.9]) for q in G["young"]], a=0.72, b=0.5, veins=42, slant=0.35, split=0.0, puff=0.55, fold=0.25, tip=0.1, vein=lin("#c9dc86"), old=0.18, holes=0.0, shade=0)
    # The wind has torn it here and there.
    for y, s in ((120, 1), (190, -1), (232, 1), (300, -1), (356, 1)):
        yy, xx = np.mgrid[0:P.h, 0:P.w].astype(np.float32) / SS
        q = (xx - 128) * s
        P.a[(np.abs(yy - y + q * 0.42) < 1.0 + q * 0.035) & (q > 34)] = 0
    out["strap"] = P

    # What creeps over the sand: round leaves in twos, and a pink trumpet that is open until noon.
    P = Paint(256, 256, 12)
    for pts in ([(4, 210), (70, 168), (140, 150), (252, 96)], [(60, 255), (98, 190), (150, 110), (170, 4)], [(8, 60), (80, 86), (150, 110), (244, 190)]):
        P.twig(pts, 2.4, 1.6, lin("#8a5a44"))
        q = np.array(pts, float)
        for t in np.linspace(0.06, 0.96, 7):
            s = t * (len(q) - 1); j = min(int(s), len(q) - 2); p = q[j] + (q[j + 1] - q[j]) * (s - j)
            th = math.atan2(*(q[j + 1] - q[j])[::-1]) + r.choice([-1, 1]) * r.uniform(0.9, 1.6)
            L = r.uniform(34, 50)
            for f in (-0.34, 0.34):
                P.leaf(p[0], p[1], th + f, L, 0.62, [z * r.uniform(0.85, 1.15) for z in G["beach"]], a=1.1, b=0.55, veins=5, slant=0.4, puff=0.6, fold=0.2, tilt=(r.uniform(-0.2, 0.2), r.uniform(-0.3, 0.1)), shade=0.4)
    for x, y in ((176, 66), (64, 140)):
        bloom5(P, x, y, 27, (lin("#b0559a"), lin("#e07cc0"), lin("#f7b6e0")), lin("#fff0f8"), r, 0.95, throat=(lin("#8c2f78"),) * 3)
    out["vine"] = P
    P = Paint(256, 256, 13)
    for i in range(64):
        a_, d = r.uniform(0, TAU), 104 * math.sqrt(r.uniform())
        x, y, th = 128 + math.cos(a_) * d, 128 + math.sin(a_) * d, r.uniform(0, TAU)
        c = [q * r.uniform(0.75, 1.2) for q in (G["broad"] if i < 40 else G["young"])]
        for m in range(3):
            P.leaf(x, y, th + m / 3 * TAU, r.uniform(17, 24), 0.82, c, a=1.3, b=0.55, veins=3, puff=0.5, fold=0.3, shade=0.3, tilt=(r.uniform(-0.2, 0.2), r.uniform(-0.2, 0.2)))
    out["cover"] = P

    for i, c in enumerate(((lin("#5b3216"), lin("#8d5426"), lin("#b9803e")), (lin("#6f4a1c"), lin("#b07b2a"), lin("#dcae4a")), (lin("#46301d"), lin("#6e4e31"), lin("#94714a")), (lin("#5a2413"), lin("#a04a22"), lin("#cf7a36")))):
        P = Paint(128, 128, 20 + i)
        P.leaf(10, 118, -math.pi / 4 + 0.1 * (i - 1), 150, (0.5, 0.42, 0.58, 0.46)[i], c, a=(0.62, 0.7, 0.55, 0.66)[i], b=0.85, veins=(7, 10, 6, 8)[i], bend=(0.16, -0.12, 0.1, -0.2)[i], puff=1.5, fold=0.5, holes=(0.5, 0.0, 0.75, 0.25)[i], vein=c[0] * 1.6, tip=0.3, shade=0)
        out[f"dead{i}"] = P

    P = Paint(128, 128, 30)
    bloom5(P, 64, 64, 56, (lin("#d99a10"), lin("#f6c526"), lin("#ffe169")), lin("#8a5a12"), r, 0.34, n=11)
    P.dot(64, 64, 14, lin("#a06a14"))
    out["daisy"] = P
    P = Paint(128, 128, 31)
    bloom5(P, 64, 64, 60, (lin("#e8dfc4"), lin("#fbf7ea"), lin("#ffffff")), lin("#f0b52e"), r, 0.66, throat=(lin("#f4c648"),) * 3)
    out["star"] = P
    P = Paint(128, 128, 32)
    bloom5(P, 64, 64, 60, (lin("#a83a72"), lin("#dd5f98"), lin("#f6a3c4")), lin("#ffe9a0"), r, 0.8, throat=(lin("#7d1f4e"),) * 3)
    out["pink"] = P
    P = Paint(128, 128, 33)
    yy, xx = np.mgrid[0:P.h, 0:P.w].astype(np.float32) / SS
    dx, dy = xx - 64, 112 - yy
    d, th = np.hypot(dx, dy), np.arctan2(dx, dy)
    m = (np.abs(th) < 1.12) & (d < 98 * (0.86 + 0.14 * np.cos(th * 1.2)) + 2.2 * np.cos(th * 26))
    ribs = np.cos(th * 26)
    P.a = m.astype(np.float32); band = 0.5 + 0.5 * np.sin(d * 0.21 + 0.8)
    P.c[:] = ((lin("#f6e3cf")[None, None] + (lin("#d98a62") - lin("#f6e3cf"))[None, None] * (band * ss(20, 95, d))[..., None] * 0.7) * (0.82 + 0.18 * ribs)[..., None])
    P.n[..., 0] = ribs * 0 + np.sin(th * 26) * 0.7 * np.cos(th) + np.sin(th) * 0.4; P.n[..., 1] = -np.cos(th) * 0.3; P.t[:] = 0.1
    out["shell"] = P

    # A creeper as it hangs, one length of it; the next begins where this one ends.
    P = Paint(256, 512, 34)
    for x0, k in ((108, 1.0), (152, 0.75)):
        y = np.linspace(-8, 520, 23)
        x = x0 + 16 * np.sin(y / 512 * TAU + x0) + 7 * np.sin(y / 512 * TAU * 3)
        P.twig(np.stack([x, y], 1), 3.4 * k, 3.4 * k, lin("#6e5a3c"))
        for i in range(30):
            t = (i + r.uniform(0.1, 0.9)) / 30
            yy_ = t * 512; xx_ = float(np.interp(yy_, y, x)); s = r.choice([-1, 1]); L = r.uniform(46, 78) * k
            c = [q * r.uniform(0.8, 1.2) for q in (G["broad"] if r.uniform() < 0.7 else G["young"])]
            th = math.pi / 2 - s * r.uniform(0.5, 1.2); tl = (r.uniform(-0.3, 0.3), r.uniform(-0.3, 0.1))
            for oy in (-512, 0, 512):
                for f in (-0.3, 0.3):
                    P.leaf(xx_, yy_ + oy, th + f * 0.8, L, 0.55, c, a=0.85, b=0.6, veins=5, puff=0.6, fold=0.2, tilt=tl, shade=0.4)
    out["liana"] = P

    P = Paint(128, 512, 35)
    for i, x in enumerate((40, 66, 92)):
        pts = [(x + 12 * math.sin(y / 70 + i * 2), y) for y in np.linspace(505, 20 + 40 * i, 14)]
        c = lin(("#4a3315", "#6a4a1a", "#3a2c14")[i])
        P.twig(pts, 4, 2, c)
        for j, (px, py) in enumerate(pts[1:]):
            for s in (-1, 1):
                P.leaf(px, py, -math.pi / 2 + s * r.uniform(0.5, 1.0), r.uniform(32, 50), 0.34, (c * 0.6, c, c * 1.9), a=0.9, b=0.6, veins=2, puff=0.5, saw=0.2, teeth=6, shade=0.4)
                if r.uniform() < 0.4:
                    P.dot(px + s * r.uniform(6, 14), py - r.uniform(0, 12), 3.2, c * 1.7, 0.5)
    out["weed"] = P

    # A palm frond that has come down: brown, with a last trace of green.
    P = Paint(192, 512, 36)
    dry = [(lin("#4f3a1f"), lin("#8b6a38"), lin("#c2a062")), (lin("#5a4a24"), lin("#94803f"), lin("#bfb06a")), (lin("#43301c"), lin("#6f5231"), lin("#a07f50"))]
    for i in range(46):
        t = i / 45
        y = 484 - 470 * t ** 0.95
        L = 96 * (0.5 + 0.5 * ss(0, 0.18, np.array(t))) * (1 - t) ** 0.55 + 10
        for s in (-1, 1):
            if r.uniform() < 0.08:
                continue
            P.leaf(96, y, (0 if s > 0 else math.pi) - s * (0.62 + 0.42 * t + r.uniform(-0.14, 0.14)), L * r.uniform(0.75, 1.05), 0.105, dry[int(r.integers(0, 3))], a=0.6, b=0.7, veins=1, bend=-0.3 * s + r.uniform(-0.15, 0.15), puff=0.2, fold=0.9, tilt=(r.uniform(-0.3, 0.3), 0), shade=0.35)
    P.twig([(96, 511), (95, 300), (97, 120), (98, 14)], 4.4, 1.2, lin("#a58a56"))
    out["frond"] = P

    # A palm frond as it grows, foot at the bottom: sixty-odd leaflets a side, each folded along its own rib.
    P = Paint(256, 1024, 40)
    ripe = [(lin("#2c5c2a"), lin("#578c35"), lin("#a3bb55")), (lin("#35682c"), lin("#6b9c3a"), lin("#bccb62")), (lin("#28532b"), lin("#4b7f35"), lin("#93b152"))]
    n = 66
    for i in range(n):
        t = i / (n - 1)
        y = 1000 - 800 * t ** 0.96 * 1.0 - 170 * t ** 3
        L = 118 * (0.42 + 0.58 * ss(0, 0.24, np.array(t))) * (1 - 0.72 * ss(0.5, 1.02, np.array(t)) ** 1.15) + 8
        for s in (-1, 1):
            if r.uniform() < 0.03:
                continue
            th = (0 if s > 0 else math.pi) - s * (0.52 + 0.55 * t + r.uniform(-0.07, 0.07))
            c = [q * r.uniform(0.82, 1.18) for q in ripe[int(r.integers(0, 3))]]
            P.leaf(128 + 3 * math.sin(4 * t), y, th, min(L / max(0.35, math.cos(0.52 + 0.55 * t)) * 0.92, 126), 0.092, c, a=0.55, b=0.62, veins=1, bend=-0.10 * s + r.uniform(-0.05, 0.05), puff=0.1, fold=1.1, tilt=(0.25 * s * r.uniform(-1, 1), 0), shade=0.4, tip=0.2, vein=c[2] * 1.15, old=max(0, r.uniform(-1.2, 0.3)))
    P.twig([(128, 1023), (128, 760), (130, 480), (127, 200), (128, 34)], 5.4, 1.4, lin("#a9ab52"))
    out["palm"] = P

    # The flame tree: leaves like feathers, and on top of them the fire.
    P = Paint(512, 512, 41)
    q = np.random.default_rng(411)
    feather = (lin("#23512a"), lin("#4c8634"), lin("#95b54a"))
    stems = [(0.10, 0.62), (0.90, 0.60), (0.2, 0.36), (0.8, 0.34), (0.5, 0.42), (0.34, 0.2), (0.66, 0.18), (0.5, 0.08)]
    for x1, y1 in stems:
        pts = [(256 + (x1 - 0.5) * 60, 520), (256 + (x1 - 0.5) * 300, 512 * (0.4 + 0.6 * y1)), (x1 * 512, y1 * 512)]
        P.twig(pts, 4, 1.5, lin("#7a6a50"))
        for k in range(5):
            u = 0.4 + 0.15 * k
            bx = pts[1][0] + (pts[2][0] - pts[1][0]) * (u - 0.3) / 0.7; by = pts[1][1] + (pts[2][1] - pts[1][1]) * (u - 0.3) / 0.7
            for sd in (-1, 1):
                th = math.atan2(pts[2][1] - pts[1][1], pts[2][0] - pts[1][0]) + sd * q.uniform(0.5, 1.1)
                L = q.uniform(92, 128); tone = q.uniform(0.75, 1.2)
                P.twig([(bx, by), (bx + math.cos(th) * L, by + math.sin(th) * L)], 1.2, 0.7, lin("#86963f"))
                for m in range(13):
                    v = (m + 1) / 13.5
                    for s2 in (-1, 1):
                        P.leaf(bx + math.cos(th) * L * v, by + math.sin(th) * L * v, th + s2 * 1.05, 25 * (1 - 0.5 * v ** 2), 0.42, [z * tone * q.uniform(0.85, 1.15) for z in feather], a=0.7, b=0.7, veins=2, puff=0.2, fold=0.3, shade=0.25)
    fire = [(lin("#a3180c"), lin("#e0321a"), lin("#ff7a3a")), (lin("#b8260e"), lin("#ee4b1c"), lin("#ffa24a")), (lin("#8f1410"), lin("#cf2a1c"), lin("#f7633c"))]
    for x, y, n_ in ((130, 176, 9), (380, 168, 9), (256, 92, 9), (256, 230, 7), (70, 300, 6), (440, 296, 6)):
        for k in range(n_):
            a_ = q.uniform(0, TAU); d_ = 52 * math.sqrt(q.uniform())
            bloom5(P, x + math.cos(a_) * d_ * 1.25, y + math.sin(a_) * d_, q.uniform(26, 36), fire[int(q.integers(0, 3))], lin("#ffd98a"), q, 0.56)
    out["flame"] = P

    # A tuft of grass as one sees it from the side. Lawn it is not: some of it is last year's.
    P = Paint(512, 512, 42)
    q = np.random.default_rng(421)
    fresh = [(lin("#1f4218"), lin("#4e7e26"), lin("#a9c24c")), (lin("#263f16"), lin("#648a2b"), lin("#c2cc5c")), (lin("#1b3d1c"), lin("#3f7429"), lin("#86ac45"))]
    straw = (lin("#4d4620"), lin("#a39144"), lin("#dccb84"))
    for i in range(150):
        z = i / 150
        x = 256 + q.normal(0, 1) * 62; x = float(np.clip(x, 90, 422)); side = (x - 256) / 166
        P.blade(x, 511, side * q.uniform(60, 150) + q.normal(0, 26), side * q.uniform(0, 110) + q.normal(0, 40), (500 - 300 * z ** 1.2) * q.uniform(0.72, 1.0) * (1 - 0.25 * abs(side)), q.uniform(9, 16), straw if q.uniform() < 0.13 else fresh[int(q.integers(0, 3))], (0.55 + 0.6 * z) * q.uniform(0.85, 1.15), tip=q.uniform(0.0, 0.35) if q.uniform() < 0.4 else 0)
    out["grass"] = P

    # Meadow: thin grass gone to seed.
    P = Paint(384, 512, 43)
    q = np.random.default_rng(431)
    for i in range(70):
        z = i / 70
        x = 192 + q.normal(0, 1) * 44; side = (x - 192) / 130
        P.blade(x, 511, side * 90 + q.normal(0, 24), side * 60 + q.normal(0, 30), (330 - 150 * z) * q.uniform(0.8, 1.1), q.uniform(7, 12), straw if q.uniform() < 0.25 else fresh[int(q.integers(0, 3))], (0.6 + 0.55 * z) * q.uniform(0.85, 1.15), tip=0.2)
    for i in range(15):
        x0 = 192 + q.normal(0, 34); x1 = 192 + (i - 7) * 23 + q.normal(0, 9); y1 = q.uniform(14, 150)
        t = np.linspace(0, 1, 12)[:, None]
        pts = (1 - t) ** 2 * np.array([x0, 511]) + 2 * t * (1 - t) * np.array([x0 + (x1 - x0) * 0.25, y1 + 170]) + t ** 2 * np.array([x1, y1])
        gold = [z * q.uniform(0.8, 1.15) for z in ((lin("#7d5f34"), lin("#c4a05c"), lin("#f0dba0")) if i % 3 else (lin("#6d4038"), lin("#b07a66"), lin("#e6bfa4")))]
        P.twig(pts, 1.7, 1.0, gold[1] * 0.8)
        th = math.atan2(*(pts[-1] - pts[-3])[::-1])
        for m in range(22):
            v = m / 22; c_ = pts[-1] - np.array([math.cos(th), math.sin(th)]) * 88 * (1 - v)
            for s2 in (-1, 1):
                P.leaf(c_[0], c_[1], th + s2 * q.uniform(0.25, 0.6), 24 * (1 - 0.55 * v) + 5, 0.24, gold, a=0.7, b=0.8, veins=1, puff=0.2, fold=0.4, shade=0.2)
    out["meadow"] = P

    # What holds the sand: stiff, pale, bent over by the wind.
    P = Paint(384, 512, 44)
    q = np.random.default_rng(441)
    stiff = [(lin("#4c5a34"), lin("#8b9a5a"), lin("#cfd096")), (lin("#5a5a34"), lin("#a5a060"), lin("#e0d6a0")), (lin("#3f5638"), lin("#75905c"), lin("#b6c48c"))]
    for i in range(86):
        z = i / 86
        x = 192 + q.normal(0, 1) * 22; side = (x - 192) / 46
        P.blade(x, 511, side * q.uniform(20, 78) + 12, side * q.uniform(20, 90) + 26, (505 - 250 * z) * q.uniform(0.7, 1.0), q.uniform(5, 8.5), stiff[int(q.integers(0, 3))], (0.62 + 0.5 * z) * q.uniform(0.85, 1.15), tip=0.3 if q.uniform() < 0.5 else 0)
    out["dune"] = P

    # A bush somebody once planted by a door and that has got away: every leaf another colour.
    P = Paint(512, 512, 45)
    coats = [(lin("#1d4a22"), lin("#3f7c2c"), lin("#d2c53e")), (lin("#5a1418"), lin("#a82a22"), lin("#e8893a")), (lin("#7a4a10"), lin("#d69a22"), lin("#f7d95c")), (lin("#3a1420"), lin("#7a2030"), lin("#c8503a")), (lin("#24481c"), lin("#6a8c2a"), lin("#e6cf48"))]
    cluster(P, G["broad"], twigs=[(0.14, 0.46, 0.8), (0.87, 0.42, 0.8), (0.3, 0.18, 1), (0.7, 0.16, 1), (0.5, 0.4, 1), (0.5, 0.12, 1)], leaf=116, slim=0.34, wood=lin("#6a5a44"), seed=45, a=0.7, b=0.8, veins=8, per=6, coats=coats, rib=lin("#f2d860"))
    out["croton"] = P

    # A lobster's claws, red and yellow, one over the other up a stalk.
    P = Paint(256, 512, 46)
    P.twig([(128, 511), (124, 330), (132, 160), (128, 40)], 6, 3, lin("#7d9a3a"))
    claw = (lin("#8e1210"), lin("#dd2a1c"), lin("#ff7a3c"))
    for i in range(8):
        t = i / 7; y = 380 - 330 * t; s_ = 1 if i % 2 else -1
        L = 128 * (1 - 0.55 * t)
        P.leaf(128, y + 16, (0 if s_ > 0 else math.pi) - s_ * (0.62 + 0.35 * t), L, 0.42 - 0.08 * t, claw, a=0.42, b=0.8, veins=2, slant=0.2, bend=-0.32 * s_, puff=0.2, fold=0.8, vein=lin("#ffb347"), shade=0.45)
        P.leaf(128, y + 13, (0 if s_ > 0 else math.pi) - s_ * (0.80 + 0.35 * t), L * 0.8, 0.13, (lin("#8a9a20"), lin("#e8c832"), lin("#fff07a")), a=0.5, b=0.8, veins=1, bend=-0.3 * s_, puff=0, fold=0.3, shade=0.1)
    out["claw"] = P

    for name, seed, petals, heart, k_, wide_ in (("sun", 47, (lin("#d99a10"), lin("#f8cb2c"), lin("#fff07a")), lin("#9a5a10"), 9, 0.36), ("bells", 48, None, lin("#ffe27a"), 5, 0.8)):
        P = Paint(256, 256, seed)
        q = np.random.default_rng(seed * 10)
        for i in range(16):
            x = 128 + q.normal(0, 24)
            P.blade(x, 255, (x - 128) * 1.1 + q.normal(0, 14), (x - 128) * 0.5, q.uniform(70, 150), q.uniform(7, 12), fresh[int(q.integers(0, 3))], q.uniform(0.7, 1.05))
        for i in range(7):
            x1 = 128 + (i - 3) * 30 + q.normal(0, 6); y1 = 40 + 90 * q.uniform() + 5 * abs(i - 3)
            P.twig([(128 + (i - 3) * 9, 255), (128 + (i - 3) * 17, 170), (x1, y1)], 1.8, 1.1, lin("#5d8a34"))
            for m in range(4):
                v = 0.15 + 0.2 * m + r.uniform(-0.06, 0.06)
                px, py = 128 + (i - 3) * (9 + 8 * v), 255 - 85 * v * 1.15
                P.leaf(px, py, -math.pi / 2 + (-1) ** m * r.uniform(0.6, 1.1), r.uniform(26, 42), 0.36, [z * r.uniform(0.8, 1.15) for z in fresh[int(r.integers(0, 3))]], veins=3, shade=0.3)
        q = np.random.default_rng(seed * 10)
        for i in range(16):
            q.normal(0, 24); q.normal(0, 14); q.uniform(70, 150); q.uniform(7, 12); q.integers(0, 3); q.uniform(0.7, 1.05)
        for i in range(7):
            x1 = 128 + (i - 3) * 30 + q.normal(0, 6); y1 = 40 + 90 * q.uniform() + 5 * abs(i - 3)
            c = petals or ((lin("#a83a80"), lin("#e065ac"), lin("#ffb0da")) if i % 2 else (lin("#d9d2e8"), lin("#f6f2fb"), lin("#ffffff")))
            bloom5(P, x1, y1, r.uniform(20, 26), c, heart, r, wide_, n=k_)
        out[name] = P

    # Seen from above: what has come down in the wood.
    P = Paint(256, 256, 49)
    q = np.random.default_rng(491)
    dead = [(lin("#5b3216"), lin("#8d5426"), lin("#b9803e")), (lin("#6f4a1c"), lin("#b07b2a"), lin("#dcae4a")), (lin("#46301d"), lin("#6e4e31"), lin("#94714a")), (lin("#5a2413"), lin("#9a4622"), lin("#c87434")), (lin("#4a4a1c"), lin("#7d7a30"), lin("#aeae52"))]
    for i in range(26):
        a_, d_ = q.uniform(0, TAU), 96 * math.sqrt(q.uniform()); L = q.uniform(34, 62)
        x, y, th = 128 + math.cos(a_) * d_, 128 + math.sin(a_) * d_, q.uniform(0, TAU)
        P.leaf(x - math.cos(th) * L / 2, y - math.sin(th) * L / 2, th, L, q.uniform(0.36, 0.56), [z * q.uniform(0.75, 1.2) for z in dead[int(q.integers(0, 5))]], veins=6, bend=q.uniform(-0.25, 0.25), puff=1.2, fold=0.5, holes=0.7 if q.uniform() < 0.3 else 0, tilt=(q.uniform(-0.4, 0.4), q.uniform(-0.4, 0.4)), shade=0.5)
    out["litter"] = P
    P = Paint(256, 256, 50)
    q = np.random.default_rng(501)
    for i in range(11):
        a_, d_ = q.uniform(0, TAU), 70 * math.sqrt(q.uniform()); th = q.uniform(0, TAU); L = q.uniform(50, 105)
        x, y = 128 + math.cos(a_) * d_, 128 + math.sin(a_) * d_
        p0 = np.array([x - math.cos(th) * L / 2, y - math.sin(th) * L / 2]); p2 = 2 * np.array([x, y]) - p0; p1 = np.array([x, y]) + q.normal(0, 9, 2)
        c = lin(("#6b5238", "#8a745a", "#4d3a28")[i % 3])
        P.twig([p0, p1, p2], q.uniform(2.2, 4.2), 1.2, c)
        P.twig([p1, p1 + np.array([math.cos(th + 0.7), math.sin(th + 0.7)]) * L * 0.36], 1.6, 0.8, c)
        if i % 2:
            P.leaf(p2[0], p2[1], th + q.uniform(-0.5, 0.5), 34, 0.45, dead[int(q.integers(0, 5))], shade=0.4)
    out["sticks"] = P

    # What the sea has left: little shells, bits of coral, a pebble or two.
    P = Paint(256, 256, 51)
    q = np.random.default_rng(511)
    for i in range(34):
        a_, d_ = q.uniform(0, TAU), 108 * math.sqrt(q.uniform()); x, y = 128 + math.cos(a_) * d_, 128 + math.sin(a_) * d_
        k = i % 5
        if k == 0:
            th = q.uniform(0, TAU)
            for m in range(7):
                P.leaf(x, y, th + (m - 3) * 0.24, q.uniform(13, 16), 0.3, (lin("#c99a80"), lin("#efd2bc"), lin("#fff4e6")), a=1.4, b=0.6, veins=1, shade=0.2, puff=0.2)
        elif k in (1, 2):
            c = lin(("#e9e2d2", "#d8c8b4", "#f0d6cc")[i % 3]); th = q.uniform(0, TAU)
            v = np.array([math.cos(th), math.sin(th)]); L = q.uniform(8, 15)
            P.twig([(x, y), np.array([x, y]) + v * L], 2.6, 1.8, c)
            P.twig([np.array([x, y]) + v * L * 0.5, np.array([x, y]) + v * L * 0.5 + np.array([-v[1], v[0]]) * 6], 2.0, 1.4, c)
        else:
            P.dot(x, y, q.uniform(2.5, 6.5), lin(("#8d8478", "#b8a894", "#6d675f", "#cdbfa8")[i % 4]) * q.uniform(0.8, 1.1), 0)
    out["bits"] = P

    P = Paint(512, 256, 52)
    q = np.random.default_rng(521)
    kelp = [(lin("#1f1608"), lin("#4a3413"), lin("#85652a")), (lin("#2a1a0c"), lin("#5c3a18"), lin("#9a6a34")), (lin("#1c1f0c"), lin("#474a1c"), lin("#83843c"))]
    for i in range(170):
        x = q.uniform(10, 502); y = 128 + 26 * math.sin(x / 512 * TAU) + q.normal(0, 26) * (0.5 + 0.8 * math.sin(x / 512 * math.pi)); th = q.normal(0, 0.8) + (math.pi if q.uniform() < 0.5 else 0)
        P.leaf(x, y, th, q.uniform(26, 78), q.uniform(0.09, 0.2), [z * q.uniform(0.7, 1.3) for z in kelp[int(q.integers(0, 3))]], a=0.8, b=0.7, veins=2, bend=q.uniform(-0.6, 0.6), puff=0.5, fold=0.6, saw=0.15, teeth=8, shade=0.5)
        if q.uniform() < 0.2:
            P.dot(x, y, q.uniform(2, 3.6), lin("#8f6f30"), 0.4)
    out["wrack"] = P

    # Roots that hang out of a bank or down from a bough.
    P = Paint(256, 256, 53)
    q = np.random.default_rng(531)
    for i in range(26):
        x = q.uniform(14, 242); L = q.uniform(90, 250)
        y = np.linspace(-6, L, 14); xs = x + 7 * np.sin(y / 34 + i) + (y / 250) * q.uniform(-26, 26)
        P.twig(np.stack([xs, y], 1), q.uniform(1.4, 3.6), 0.7, lin(("#6e553a", "#8c7452", "#4f3d2a", "#5f6b30")[i % 4]) * q.uniform(0.8, 1.15))
        if i % 3 == 0:
            for m in range(6):
                P.leaf(float(np.interp(L * (0.2 + 0.13 * m), y, xs)), L * (0.2 + 0.13 * m), math.pi / 2 + (-1) ** m * 0.9, 22, 0.55, fresh[0], veins=2, shade=0.3)
    out["roots"] = P
    return out


def compose(folder=None):
    """The two pictures, as arrays of bytes: colour with alpha, relief with how much light comes through."""
    col = np.zeros((H, W, 4), np.float32)
    rel = np.zeros((H, W, 3), np.float32); rel[..., :2] = 0.5
    for name, P in paint().items():
        x, y, w, h = BOX[name]
        a = P.a
        # What is cut away takes the colour of the leaf beside it, or every leaf gets a dark hem when the picture is made smaller.
        if a.min() < 0.5:
            i = ndi.distance_transform_edt(a < 0.5, return_distances=False, return_indices=True)
            c, n, t = P.c[i[0], i[1]], P.n[i[0], i[1]], P.t[i[0], i[1]]
        else:
            c, n, t = P.c, P.n, P.t
        half = lambda q: q.reshape(h, SS, w, SS, -1).mean((1, 3))
        c, n, t, a = half(c), half(n), half(t[..., None]), half(a[..., None])
        l = 1 / np.sqrt((n ** 2).sum(-1, keepdims=True) + 1)
        col[y:y + h, x:x + w, :3] = np.clip(c, 0, 1)
        col[y:y + h, x:x + w, 3:] = a
        rel[y:y + h, x:x + w, :2] = 0.5 + 0.5 * n * l
        rel[y:y + h, x:x + w, 2:] = np.clip(t, 0, 1)
    c = col[..., :3]
    s = np.where(c <= 0.0031308, c * 12.92, 1.055 * np.clip(c, 1e-6, 1) ** (1 / 2.4) - 0.055)
    A = np.concatenate([s, col[..., 3:]], -1)
    A, B = (np.clip(np.round(q * 255), 0, 255).astype(np.uint8) for q in (A, rel))
    if folder:
        Image.fromarray(A).save(folder + "/leaves.png"); Image.fromarray(B).save(folder + "/leaves_n.png")
        bg = np.full((H, W, 3), (150, 140, 170), np.float32); k = A[..., 3:] / 255
        Image.fromarray((A[..., :3] * k + bg * (1 - k)).astype(np.uint8)).save(folder + "/leaves_view.jpg", quality=90)
    return A, B


if __name__ == "__main__":
    import sys, time
    t0 = time.time(); compose(sys.argv[1]); print("painted in", round(time.time() - t0, 1), "s")
