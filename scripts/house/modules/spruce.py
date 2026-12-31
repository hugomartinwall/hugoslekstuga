"""
Three spruces with the winter on their shoulders.

    python scripts/house/modules/spruce.py --tex                     # the needles, once
    python scripts/house/modules/spruce.py --preview /tmp/look.png --cam 8,5,30 --look 8,4,0
    python scripts/house/modules/spruce.py --draft                   # writes public/house/spruce.glb

The browser plants them many times over (the places are the anchors "tree:<n>"
of modules/land.py) and lights them live, so nothing is baked: the shade a
bough gets from the boughs above it is in the tint.

How a bough is built: an axis that leaves the trunk and gives way under its
load; twigs that hang from it to both sides like the cloth of a tent, each a
folded blade with the needles painted on it; and the snow, thick along the
ridge, with a finger reaching down every twig. A blade is seen from outside
only, so a dark core fills the middle of the tree.
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import numpy as np  # noqa: E402

TEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "public", "house", "tex")

KINDS = {
    # height, reach at the foot, how fast it narrows, metres between whorls (foot, top),
    # boughs in a whorl, how far they give way, snow, seed
    "a": dict(h=8.7, r=1.72, p=0.86, gap=(0.37, 0.185), n=(7.2, 5), droop=0.52, snow=1.00, seed=5),
    "b": dict(h=6.9, r=1.80, p=0.74, gap=(0.34, 0.180), n=(7.6, 5.4), droop=0.44, snow=1.25, seed=14),
    "c": dict(h=5.6, r=1.12, p=0.62, gap=(0.27, 0.165), n=(6.6, 5), droop=0.66, snow=1.15, seed=23),
}


# ---------------------------------------------------------------- the needles, painted


def paint_needles():
    """Four spruce twigs side by side, each 128 wide, the tip at the top."""
    from PIL import Image, ImageDraw

    k = 3  # drawn large, then shrunk
    g = random.Random(2)
    im = Image.new("RGB", (512 * k, 512 * k), "#2a5248")
    d = ImageDraw.Draw(im)
    mix = lambda a, b, t: tuple(round(p + (q - p) * t) for p, q in zip(a, b))
    old, young, tip = (56, 104, 88), (122, 172, 150), (178, 212, 186)
    for s in range(4):
        cx = (s * 128 + 64) * k
        for i in range(330):
            t = i / 330 + g.uniform(-0.02, 0.02)
            y = (512 - 6 - t * 500) * k
            for side in (-1, 1):
                a = math.radians(g.uniform(28, 58)) * side
                n = g.uniform(46, 74) * k * (1 - 0.35 * max(0, t - 0.75) / 0.25)
                x1, y1 = cx + math.sin(a) * n, y - math.cos(a) * n
                c = mix(old, young, min(1, max(0, g.gauss(0.30 + 0.45 * t, 0.22))))
                w = g.uniform(3.0, 4.6) * k
                xm, ym = cx + math.sin(a) * n * 0.55, y - math.cos(a) * n * 0.55
                d.line([(cx, y), (xm, ym)], fill=mix(c, (28, 60, 52), 0.40), width=round(w))
                d.line([(xm, ym), (x1, y1)], fill=mix(c, tip, 0.22), width=round(w * 0.8))
        for j in range(60):  # the twig itself, seen between them
            t = j / 60
            if g.random() < 0.7:
                y = (512 - t * 470) * k
                d.line([(cx + g.uniform(-2, 2) * k, y), (cx + g.uniform(-2, 2) * k, y - 9 * k)], fill=mix((92, 70, 50), (60, 88, 70), t), width=round(4 * k * (1 - 0.6 * t)))
    os.makedirs(TEX, exist_ok=True)
    im.resize((512, 512), Image.LANCZOS).save(os.path.join(TEX, "spruce_needles.webp"), quality=86, method=6)
    print("spruce_needles.webp")


# ---------------------------------------------------------------- growing


class Growth:
    """What one tree is made of: triangles with a colour at every corner."""

    def __init__(self):
        self.v = {"needles": [], "snow": [], "bark": []}
        self.f = {"needles": [], "snow": [], "bark": []}
        self.c = {"needles": [], "snow": [], "bark": []}
        self.uv = []

    def add(self, kind, verts, faces, tint, uv=None):
        n = len(self.v[kind])
        self.v[kind] += [np.asarray(p, float) for p in verts]
        self.c[kind] += [np.asarray(c, float) for c in tint]
        self.f[kind] += [tuple(i + n for i in f) for f in faces]
        if kind == "needles":
            self.uv += uv


UP = np.array([0.0, 1.0, 0.0])
unit = lambda v: v / (np.linalg.norm(v) + 1e-9)


def blade(T, g, base, tip, w, look, dark=0.5):
    """A twig: a folded kite from base to tip that turns its back to `look`
    (the side it is seen from)."""
    d = tip - base
    o = unit(np.cross(d, look))
    n = unit(np.cross(o, d))
    if n.dot(look) < 0:
        n = -n
    m = base + d * g.uniform(0.34, 0.46)
    fold = n * w * -0.30
    l, r = m - o * w / 2 + fold, m + o * w / 2 + fold
    s = g.randrange(4) / 4
    k = g.uniform(0.80, 1.0)
    hue = g.uniform(-0.05, 0.05)
    c = lambda q: (k * q * (0.90 + hue), k * q * 0.97, k * q * (0.93 - hue))
    faces = [(0, 1, 3), (0, 3, 2)] if np.cross(l - base, tip - base).dot(n) > 0 else [(0, 3, 1), (0, 2, 3)]
    T.add("needles", [base, l, r, tip], faces, [c(dark), c(0.5 + dark / 2), c(0.5 + dark / 2), c(1.0)], [(s + 0.125, 0.0), (s + 0.004, 0.40), (s + 0.246, 0.40), (s + 0.125, 1.0)])


def bough(T, g, root, turn, L, rise, droop, load, detail=1.0):
    """One branch with its twigs and its snow. rise: how steeply it leaves the
    trunk; droop: how far it hangs at the end; load: how much snow, 0..1.3."""
    out = np.array([math.cos(turn), 0.0, math.sin(turn)])
    side = np.array([-math.sin(turn), 0.0, math.cos(turn)])
    bend = g.uniform(-0.12, 0.12) * L

    def axis(u):
        y = L * (rise * u - (rise * 0.35 + droop) * u**1.9 + 0.16 * droop * u**5)
        return root + out * L * u * (1 - 0.10 * droop * u) + side * bend * u * u + UP * y

    m = max(3, round((2.4 + 6.6 * L) * detail))
    wide = []
    for j in range(m):
        u = 0.20 + 0.74 * (j + g.uniform(-0.2, 0.2) + 0.5) / m
        p = axis(u)
        along = unit(axis(u + 0.03) - p)
        n = (0.36 * L * (1 - u) ** 0.75 + 0.085 + 0.03 * L) * min(1, 0.45 + u * 1.9)
        wide.append((u, n))
        for s in (-1, 1):
            q = n * g.uniform(0.82, 1.18)
            d = unit(along * g.uniform(0.55, 0.85) + side * s * g.uniform(0.52, 0.74) - UP * g.uniform(0.42, 0.72) * (0.7 + 0.5 * droop))
            look = unit(side * s * 0.75 + UP * 0.45 + out * 0.45)
            blade(T, g, p - UP * 0.012, p + d * q, (0.070 + 0.17 * q) * g.uniform(0.9, 1.15), look, dark=0.42)
    # what hangs straight down under the outer half, and the end itself
    for j in range(round(m * 0.45)):
        u = g.uniform(0.35, 0.98)
        p = axis(u)
        q = g.uniform(0.13, 0.24) * (0.6 + 0.35 * L)
        blade(T, g, p - UP * 0.01, p + unit(-UP + out * g.uniform(0.1, 0.5) + side * g.uniform(-0.35, 0.35)) * q, 0.085, unit(out + UP * 0.2 + side * g.uniform(-0.5, 0.5)), dark=0.35)
    e, t = axis(0.90), axis(1.0)
    blade(T, g, e, t + unit(t - e) * (0.10 + 0.05 * L) + UP * 0.02, 0.095, unit(UP + out * 0.6), dark=0.6)

    # the snow: a ridge, two shoulders, and a finger down every other twig
    if load < 0.12:
        return
    k = max(3, round((1.6 + 3.7 * L) * detail))
    a, b = g.uniform(0.10, 0.24), g.uniform(0.96, 1.03)
    us = [a + (b - a) * i / k for i in range(k + 1)]
    reach = lambda u: float(np.interp(u, [q[0] for q in wide], [q[1] for q in wide]))
    white = (1.0, 1.0, 1.0)
    V, F = [], []
    for i, u in enumerate(us):
        p = axis(min(u, 1.02))
        end = min(1.0, 2.6 * min(i, k - i) / k + 0.22)
        h = (0.062 + 0.075 * math.sqrt(L)) * load * end * g.uniform(0.7, 1.35)
        w = (0.030 + 0.26 * reach(u)) * end * g.uniform(0.85, 1.2) * min(1.15, 0.6 + 0.45 * load)
        V += [p + UP * (h + 0.012), p - side * w + UP * (h * 0.58 - 0.40 * w), p + side * w + UP * (h * 0.58 - 0.40 * w)]
    for i in range(k):
        q = 3 * i
        F += [(q, q + 3, q + 4), (q, q + 4, q + 1), (q, q + 2, q + 5), (q, q + 5, q + 3)]
        u = (us[i] + us[i + 1]) / 2 + 0.03
        p = axis(u)
        along = unit(axis(u + 0.03) - p)
        for s, x, y in ((-1, q + 1, q + 4), (1, q + 5, q + 2)):
            n = reach(u) * g.uniform(0.34, 0.74) * min(1.1, 0.55 + 0.5 * load)
            V.append(p + unit(along * 0.6 + side * s * 0.72 - UP * 0.55) * n + UP * 0.014)
            F.append((x, y, len(V) - 1))
    V.append(axis(min(us[-1], 1.0)) + unit(axis(1.0) - axis(0.93)) * 0.05 - UP * 0.03)
    n = 3 * k
    F += [(n, n + 2, len(V) - 1), (n, len(V) - 1, n + 1)]
    fixed = []
    for f in F:  # every face looks up or out
        A, B, C = V[f[0]], V[f[1]], V[f[2]]
        nn = np.cross(B - A, C - A)
        fixed.append(f if nn.dot(UP + out * 0.35) > 0 else f[::-1])
    T.add("snow", V, fixed, [white] * len(V))


def grow(kind):
    """A whole tree, standing at 0, 0, 0."""
    K = KINDS[kind]
    g = random.Random(K["seed"])
    T = Growth()
    H, R = K["h"], K["r"]
    phase = g.random() * 9
    form = lambda t: R * (1 - t) ** K["p"] * (0.74 + 0.26 * min(1, t / 0.10)) * (1 + 0.07 * math.sin(t * 21 + phase) + 0.05 * math.sin(t * 47))
    # trunk and core
    n = 6
    rows = [(0.0, 0.17), (0.35, 0.125), (H * 0.5, 0.075), (H * 0.97, 0.012)]
    s = H / 8.0
    V = [(math.cos(6.283 * j / n) * r * s, y - (0.25 if i == 0 else 0), math.sin(6.283 * j / n) * r * s) for i, (y, r) in enumerate(rows) for j in range(n)]
    T.add("bark", V, [(i * n + j, (i + 1) * n + j, (i + 1) * n + (j + 1) % n, i * n + (j + 1) % n) for i in range(len(rows) - 1) for j in range(n)], [(0.55, 0.50, 0.50)] * len(V))
    n, V, F, C, uv = 9, [], [], [], []
    ys = [0.055, 0.16, 0.30, 0.45, 0.60, 0.75, 0.88]
    for i, t in enumerate(ys):
        for j in range(n):
            a = 6.283 * (j + 0.5 * (i % 2)) / n
            r = form(t) * (0.50 if j % 2 else 0.34)
            V.append((math.cos(a) * r, t * H - 0.10 * R * (j % 2), math.sin(a) * r))
            C.append((0.22, 0.25, 0.25))
            uv.append((0.06 + 0.1 * (j % 2), 0.1 + 0.12 * i))
    F = [f for i in range(len(ys) - 1) for j in range(n) for f in ((i * n + j, (i + 1) * n + j, (i + 1) * n + (j + 1) % n), (i * n + j, (i + 1) * n + (j + 1) % n, i * n + (j + 1) % n))]
    T.add("needles", V, F, C, uv)
    # whorl on whorl
    y, turn = 0.42 + 0.03 * H, g.random() * 6.283
    while y < H * 0.965:
        t = y / H
        r = form(t)
        many = K["n"][0] + (K["n"][1] - K["n"][0]) * t**1.2
        many = max(3, int(many) + (g.random() < many % 1))
        turn += 2.4
        for i in range(many):
            a = turn + 6.283 * i / many + g.gauss(0, 0.16)
            L = r * g.uniform(0.82, 1.14)
            if g.random() < 0.05:
                L *= 0.55  # broken off some other winter
            rise = 0.05 + 0.55 * t**1.6 + g.gauss(0, 0.05)
            droop = K["droop"] * (1.12 - 0.72 * t**1.3) * g.uniform(0.8, 1.2)
            load = K["snow"] * g.choice((1.0, 1.1, 0.9, 0.7, 1.2, 0.3, 1.0, 0.1)) * (0.80 + 0.35 * t)
            bough(T, g, np.array([0, y + g.uniform(-0.05, 0.05), 0]) + 0.05 * s * np.array([math.cos(a), 0, math.sin(a)]), a, L, rise, droop, load, detail=K.get("detail", 1.0))
        y += K["gap"][0] + (K["gap"][1] - K["gap"][0]) * t**0.8
    # the leader, and the snow that found a seat even there
    top = np.array([0, H * 0.955, 0])
    for i in range(5):
        a = 6.283 * i / 5 + 0.4
        d = np.array([math.cos(a), 0, math.sin(a)])
        blade(T, g, top + UP * 0.02 * i, top + d * 0.10 + UP * (0.22 + 0.03 * i), 0.07, unit(d + UP * 0.3), dark=0.7)
    for i in range(3):
        a = 6.283 * i / 3
        d = np.array([math.cos(a), 0, math.sin(a)])
        blade(T, g, top + UP * 0.12, np.array([0, H, 0]) + d * 0.012, 0.055, d, dark=0.8)
    lean(T, kind, H)
    shade(T, form, H)
    return T


def lean(T, kind, H):
    """No tree is straight. The narrow one has bowed its head to the snow."""
    for part in T.v.values():
        for p in part:
            t = max(0.0, p[1] / H)
            if kind == "a":
                p[0] += 0.10 * math.sin(t * 3.0)
            elif kind == "b":
                p[2] += 0.09 * math.sin(t * 4.0)
                p[0] -= 0.12 * t * t
            else:
                k = max(0.0, t - 0.52) / 0.48
                p[0] += 0.62 * k**2.2 + 0.05 * math.sin(t * 5)
                p[1] -= 0.30 * k**3


def shade(T, form, H):
    """How much of the sky each corner sees, by asking in twenty directions."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    V, F = [], []
    for kind in ("needles", "snow"):
        n = len(V)
        V += [Vector(p) for p in T.v[kind]]
        F += [tuple(i + n for i in f) for f in T.f[kind]]
    tree = BVHTree.FromPolygons(V, F)
    ask = []
    for i in range(20):
        y = 1 - 1.25 * (i + 0.5) / 20  # the whole upper half and a little below it
        r = math.sqrt(1 - y * y)
        ask.append((Vector((math.cos(i * 2.39996) * r, y, math.sin(i * 2.39996) * r)), 0.6 + 0.4 * max(0, y)))
    total = sum(w for _, w in ask)
    for kind in ("needles", "snow"):
        for i, p in enumerate(T.v[kind]):
            t = min(0.99, max(0.0, p[1] / H))
            rr = math.hypot(p[0], p[2]) / max(0.15, form(t))
            o = Vector(p) + Vector((p[0], 0, p[2])).normalized() * 0.03 + Vector((0, 0.035 if kind == "snow" else 0.02, 0))
            see = sum(w for d, w in ask if tree.ray_cast(o, d, 2.6)[0] is None) / total
            if kind == "needles":
                k = (0.34 + 0.95 * see) * (0.46 + 0.54 * min(1, max(0, rr - 0.12) / 0.60))
                T.c[kind][i] = np.clip(T.c[kind][i] * min(1.0, k * 1.15), 0, 1)
            else:  # snow in the shade is blue, never grey
                k = min(1.0, 0.30 + 1.10 * see)
                T.c[kind][i] = np.array([k**1.25, k**1.10, k**0.85])


def raw(kind):
    """For land.py's previews: (verts, faces, colour) of a tree."""
    T = grow(kind)
    return [(T.v["needles"], T.f["needles"], (0.030, 0.062, 0.050)), (T.v["snow"], T.f["snow"], (0.80, 0.84, 0.90)), (T.v["bark"], T.f["bark"], (0.05, 0.035, 0.03))]


# ---------------------------------------------------------------- the module


def main():
    from kit import Module

    class Forest(Module):
        def build(self):
            """The kit creases every steep edge. Snow has none."""
            super().build()
            for o in self.objects:
                me = o.data
                snow = [i for i, m in enumerate(me.materials) if m.name.startswith("snow")]
                if "sharp_edge" in me.attributes:
                    data = me.attributes["sharp_edge"].data
                    for f in me.polygons:
                        if f.material_index in snow:
                            for k in f.loop_indices:
                                data[me.loops[k].edge_index].value = False
                me.update()

    M = Forest("spruce", seed=5)
    M.material("spruce_needles", c="spruce_needles", color="#ffffff", rough=1.5)
    for i, kind in enumerate("abc"):
        at = (i * 5.0, 0, 0)
        T = grow(kind)
        with M.part(f"tree_{kind}", origin=at, baked=False):
            with M.at(at):
                N = T.v["needles"]
                M.mesh([tuple(p) for p in N], T.f["needles"], "spruce_needles", uvs=[[T.uv[j] for j in f] for f in T.f["needles"]], tint=[tuple(c) for c in T.c["needles"]], smooth=False, jitter=False)
                M.mesh([tuple(p) for p in T.v["snow"]], T.f["snow"], "snow", tint=[tuple(c) for c in T.c["snow"]], smooth=True, jitter=False)
                M.mesh([tuple(p) for p in T.v["bark"]], T.f["bark"], "old_timber", tint=[tuple(c) for c in T.c["bark"]], smooth=True, jitter=False)
        n = {k: sum(len(f) - 2 for f in fs) for k, fs in T.f.items()}
        print(f"  tree_{kind}: {sum(n.values())} triangles {n}")

    a = sys.argv[1:]
    if "--preview" in a:  # against a paler sky than the kit's
        opt = lambda n, d: a[a.index(n) + 1] if n in a else d
        vec = lambda s: tuple(float(c) for c in s.split(","))
        M.build()
        views = [(opt("--preview", ""), opt("--cam", "5,4,30"), opt("--look", "5,4,0"), opt("--fov", "20"))]
        if "--views" in a:  # several from one build: "name:cam:look:fov;..." beside the --preview file
            views = [(os.path.join(os.path.dirname(opt("--preview", "")), v.split(":")[0] + ".png"), *v.split(":")[1:]) for v in opt("--views", "").split(";")]
        for path, cam, look, fov in views:
            M.preview(path, cam=vec(cam), look=vec(look), fov=float(fov), spp=int(opt("--spp", "12")), size=tuple(int(c) for c in opt("--size", "900x620").split("x")), mixv=(1.0, 0.34, 0.42, 0.8))
        return
    M.finish()


if __name__ == "__main__":
    paint_needles() if "--tex" in sys.argv else main()
