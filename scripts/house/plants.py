"""
What grows in the garden, in life size.

The house is a toy: one metre of it is five and a half centimetres of the
garden. So a blade of grass is as tall as a storey, a daisy looks in through the
sitting room's window, and everything in here is measured in house metres:

    lawn            0.3 .. 1.2      a mown lawn that is due again
    white clover    1 .. 1.5        heads 0.36
    dandelion       2 .. 5          heads 0.7, clocks 0.85
    red clover      3.5 .. 5.5      heads 0.5
    buttercup       5 .. 8          flowers 0.4
    harebell        4.5 .. 7        bells 0.35
    poppy           6 .. 8          flowers 1.2
    ox-eye daisy    5 .. 11         heads 0.9
    timothy         8 .. 12         ears 1.2
    a stem          0.03 .. 0.09 thick, a blade of grass 0.05 .. 0.11 wide

Every maker gives back a Plant, which is only numbers: corners, faces, a colour
for every corner, and for every face whether it is green ("leaf") or a flower
("petal"). `Module.grow(plant, at, turn, scale)` in kit.py puts one down; `put`
puts one on another. Up is +y, and a leaf or a petal lies along +x with its face
up, so that `turn("y", a) @ turn("z", b)` spreads and lifts it.

Some can be had with fine=False, for where nobody gets close: half the corners.

    from plants import daisy, tuft, leaf, turn
    M.grow(daisy(R, 9.0), at=(7, 0, 1), turn=40)
"""

import math

import numpy as np


def paint(h):
    """A colour the way it is written on a tin (#rrggbb), as light."""
    h = h.lstrip("#")
    c = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    return np.array([x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c])


def colour(c):
    return paint(c) if isinstance(c, str) else np.asarray(c, float)


class Plant:
    def __init__(self):
        self.verts, self.faces, self.tints, self.mats = [], [], [], []

    def add(self, verts, faces, tints, mat="leaf"):
        n = len(self.verts)
        self.verts.extend(tuple(map(float, v)) for v in verts)
        self.tints.extend(tuple(map(float, t)) for t in tints)
        self.faces.extend([i + n for i in f] for f in faces)
        self.mats.extend([mat] * len(faces))
        return self

    def put(self, other, at=(0, 0, 0), how=None, scale=1.0):
        """Another plant, or a piece of one, on this one."""
        if not other.verts:
            return self
        v = np.asarray(other.verts) * scale
        if how is not None:
            v = v @ np.asarray(how).T
        n = len(self.verts)
        self.verts.extend(map(tuple, v + np.asarray(at, float)))
        self.tints.extend(other.tints)
        self.faces.extend([i + n for i in f] for f in other.faces)
        self.mats.extend(other.mats)
        return self

    def pieces(self):
        """(material, corners, faces, colours), one for each material."""
        for mat in dict.fromkeys(self.mats):
            faces = [f for f, m in zip(self.faces, self.mats) if m == mat]
            used = sorted({i for f in faces for i in f})
            new = {i: k for k, i in enumerate(used)}
            yield mat, [self.verts[i] for i in used], [[new[i] for i in f] for f in faces], [self.tints[i] for i in used]

    def triangles(self):
        return sum(len(f) - 2 for f in self.faces)


# ---------------------------------------------------------------- turning


def turn(axis, a):
    """A turn about an axis, in radians."""
    c, s = math.cos(a), math.sin(a)
    return np.array({"x": [[1, 0, 0], [0, c, -s], [0, s, c]], "y": [[c, 0, s], [0, 1, 0], [-s, 0, c]], "z": [[c, -s, 0], [s, c, 0], [0, 0, 1]]}[axis], float)


def toward(d):
    """The turn that lays +y along d."""
    d = np.asarray(d, float)
    d = d / np.linalg.norm(d)
    y = np.array([0.0, 1.0, 0.0])
    v, c = np.cross(y, d), y @ d
    if c < -0.9999:
        return turn("x", math.pi)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1 + c)


# ---------------------------------------------------------------- pieces


def tube(pts, r, seg=5, a="#4f7d2c", b=None):
    """A stem or a twig through points: r one radius or one for each, a and b
    its colour at the root and at the tip."""
    P = np.asarray(pts, float)
    n = len(P)
    r = np.broadcast_to(np.asarray(r, float), (n,))
    ca = colour(a)
    cb = ca if b is None else colour(b)
    v, f, t = [], [], []
    across = np.array([1.0, 0.0, 0.0])
    if abs((P[1] - P[0])[0]) > 0.9 * np.linalg.norm(P[1] - P[0]):
        across = np.array([0.0, 0.0, 1.0])
    for i in range(n):
        d = P[min(i + 1, n - 1)] - P[max(i - 1, 0)]
        d = d / (np.linalg.norm(d) or 1)
        s = np.cross(d, across)
        s = s / (np.linalg.norm(s) or 1)
        across = np.cross(s, d)
        for j in range(seg):
            q = 2 * math.pi * j / seg
            v.append(P[i] + (s * math.cos(q) + across * math.sin(q)) * r[i])
            t.append(ca + (cb - ca) * i / (n - 1))
    for i in range(n - 1):
        for j in range(seg):
            k = (j + 1) % seg
            f.append((i * seg + j, i * seg + k, (i + 1) * seg + k, (i + 1) * seg + j))
    return Plant().add(v, f, t)


def stem(rng, h, bow=0.10, n=7):
    """Where a stem goes: a little crooked, and bowed by what it carries. Its
    points, and the way its top looks."""
    a, q = rng.uniform(-0.06, 0.06), rng.random() * 6.283
    b = bow * h * rng.uniform(0.3, 1.3)
    P = [np.array([math.cos(q) * b * (i / n) ** 2 + a * h * i / n, h * i / n, math.sin(q) * b * (i / n) ** 2]) for i in range(n + 1)]
    d = P[-1] - P[-2]
    return P, d / np.linalg.norm(d)


def blade(h, w, lean, curl, yaw, a, b, seg=5, fold=0.28, twist=0.0):
    """A blade of grass: a folded strip that bends over. lean is where it
    starts from upright, curl how far it has bent at the tip (radians). With
    no fold it is flat and costs half as much, which nobody sees far away."""
    ca, cb = colour(a), colour(b)
    P, ang, x, y = [], lean, 0.0, 0.0
    for i in range(seg + 1):
        P.append((x, y, ang))
        ang += curl / seg * (0.4 + 1.2 * i / seg)
        x += math.sin(ang) * h / seg
        y += math.cos(ang) * h / seg
    v, t = [], []
    for i, (px, py, an) in enumerate(P):
        k = i / seg
        ww = w * (1 - k**2.2) * (0.75 + 0.5 * min(1, k * 4)) * 0.5
        n = np.array([math.cos(an), -math.sin(an), 0])
        side = np.array([n[0] * math.sin(twist * k), n[1] * math.sin(twist * k), math.cos(twist * k)])
        c, col = np.array([px, py, 0]), ca + (cb - ca) * k
        if i == seg:
            v.append(c)
            t.append(col)
        else:
            v += [c - side * ww, c + n * (-fold * ww), c + side * ww] if fold else [c - side * ww, c + side * ww]
            t += [col, col * 0.85, col] if fold else [col, col]
    f, m = [], 3 if fold else 2
    for i in range(seg):
        for q in range(m - 1):
            j, k = i * m + q, i * m + m + q
            f.append((j, j + 1, k + 1, k) if i < seg - 1 else (j, j + 1, seg * m))
    return Plant().add(np.array(v) @ turn("y", yaw).T, f, t)


def petal(L, w, cup, droop, a, b, seg=4, tip=0.35, notch=0.06, ruffle=0.0, rng=None, mat="petal"):
    """A petal or a leaf along +x from the middle of its flower, face up. cup
    lifts its middle, droop lowers its end, tip is how much of it narrows."""
    ca, cb = colour(a), colour(b)
    v, t, f = [], [], []
    for i in range(seg + 1):
        k = i / seg
        x, y = L * k, cup * math.sin(k * 1.5) * L - droop * L * k * k
        ww = w * 0.5 * math.sin(min(1, k * 1.25 + 0.12) * 1.45) * (1 - max(0, k - (1 - tip)) ** 2 / tip**2 * 0.75)
        col = ca + (cb - ca) * k
        for s in (-1, 0, 1):
            wave = ruffle * L * k * rng.uniform(-1, 1) if rng and ruffle else 0
            v.append((x - (notch * L if i == seg and s == 0 else 0), y + (0.10 * ww if s else 0) + wave, s * ww))
            t.append(col * (1 if s else 0.93))
    for i in range(seg):
        for j in range(2):
            q = i * 3 + j
            f.append((q, q + 1, q + 4, q + 3))
    return Plant().add(v, f, t, mat)


def leaf(L, w, a="#35611f", b="#6d9a3a", cup=0.15, droop=0.5, seg=6, tip=0.7):
    return petal(L, w, cup, droop, a, b, seg=seg, tip=tip, notch=-0.05, mat="leaf")


def dome(r, h, a, b, rings=4, seg=12, bumps=0.0, rng=None, mat="petal"):
    """The middle of a flower, a bud, half a berry: a at the top, b at the rim."""
    ca, cb = colour(a), colour(b)
    v, t, f = [(0, h, 0)], [ca], []
    rough = lambda: 1 + (rng.uniform(-bumps, bumps) if rng and bumps else 0)
    for i in range(1, rings + 1):
        q = i / rings * math.pi / 2
        for j in range(seg):
            p = 2 * math.pi * (j + 0.5 * (i % 2)) / seg
            rr = r * math.sin(q) * rough()
            v.append((rr * math.cos(p), h * math.cos(q) * rough(), rr * math.sin(p)))
            t.append(ca + (cb - ca) * i / rings)
    for j in range(seg):
        f.append((0, 1 + (j + 1) % seg, 1 + j))
    for i in range(rings - 1):
        for j in range(seg):
            p, q = 1 + i * seg + j, 1 + i * seg + (j + 1) % seg
            f.append((p, q, q + seg, p + seg))
    return Plant().add(v, f, t, mat)


# ---------------------------------------------------------------- grass


def tuft(rng, n=12, h=(0.6, 1.2), w=0.06, spread=0.14, lean=0.25, curl=0.9, a="#3c6b22", b="#8fb33f", seg=5, fold=0.28):
    """A handful of blades from one root."""
    o, ca, cb = Plant(), colour(a), colour(b)
    for _ in range(n):
        r, q, k = spread * math.sqrt(rng.random()), rng.random() * 6.283, rng.uniform(0.75, 1.2)
        g = blade(rng.uniform(*h), w * rng.uniform(0.7, 1.25), rng.gauss(0, lean * 0.5) + lean * 0.4, curl * rng.uniform(0.3, 1.3), q + rng.uniform(-1, 1), ca * k * 0.55, cb * k, seg=seg, fold=fold)
        o.put(g, (r * math.cos(q), 0, r * math.sin(q)))
    return o


def timothy(rng, h=10.0):
    o = Plant()
    P, d = stem(rng, h, 0.12)
    o.put(tube(P, np.linspace(0.026, 0.014, len(P)), 4, "#5b8233", "#9aa95a"))
    L, n, seg = rng.uniform(0.9, 1.5), 12, 7
    a, b = paint("#8fa35e"), paint("#c9c08c")
    v, t, f = [], [], []
    for i in range(n + 1):
        k = i / n
        r = 0.085 * math.sin(k * 2.9 + 0.2) ** 0.5 if 0 < i < n else 0.012
        for j in range(seg):
            q, w = 2 * math.pi * (j + 0.5 * (i % 2)) / seg, r * rng.uniform(0.82, 1.25)
            v.append(P[-1] + d * L * k + np.array([w * math.cos(q), 0, w * math.sin(q)]))
            t.append(a + (b - a) * k)
    for i in range(n):
        for j in range(seg):
            f.append((i * seg + j, (i + 1) * seg + j, (i + 1) * seg + (j + 1) % seg, i * seg + (j + 1) % seg))
    o.add(v, f, t)
    for k in (0.15, 0.35, 0.55):
        o.put(blade(rng.uniform(2, 3.6), 0.11, 0.35, 1.1, rng.random() * 6.28, "#4f7a2a", "#93ad52", 6), P[int(k * (len(P) - 1))])
    return o


# ---------------------------------------------------------------- flowers


def daisy_head(rng, r=0.44, petals=None, seg=4):
    """Lying down, its face up, its middle at the origin."""
    o = Plant()
    n, dr = petals or rng.randint(17, 23), rng.uniform(-0.10, 0.25)
    for i in range(n):
        p = petal(r * rng.uniform(0.9, 1.05), r * 0.36 * 20 / n, 0.10, dr + rng.uniform(-0.05, 0.12), "#e9ecd0", "#fdfbf2", seg=seg)
        c = turn("y", 2 * math.pi * (i + rng.uniform(-0.2, 0.2)) / n)
        o.put(p, c @ np.array([r * 0.24, 0, 0]), c)
    o.put(dome(r * 0.33, r * 0.17, "#ffcf2e", "#e08a10", seg, seg * 3, 0.05, rng))
    o.put(dome(r * 0.36, r * 0.22, "#466f2a", "#5f8a3a", seg - 1, seg * 2 + 2, mat="leaf"), (0, -0.01, 0), turn("x", math.pi))
    return o


def daisy(rng, h=9.0, r=0.44, face=None, fine=True):
    """An ox-eye daisy. face: where it looks; left out, up and a little toward
    the one who looks at the house."""
    o = Plant()
    P, d = stem(rng, h)
    o.put(tube(P, np.linspace(0.040, 0.026, len(P)), 5, "#3f6a25", "#6b9a3c"))
    for _ in range(rng.randint(3, 6)):
        i = int(rng.uniform(0.03, 0.55) * (len(P) - 1))
        o.put(leaf(rng.uniform(0.5, 1.1), 0.22), P[i], turn("y", rng.random() * 6.28) @ turn("z", 0.7))
    look = d * 0.5 + (np.asarray(face, float) if face is not None else np.array([rng.uniform(-0.4, 0.4), 1, rng.uniform(-0.2, 0.7)]))
    return o.put(daisy_head(rng, r) if fine else daisy_head(rng, r, 13, 2), P[-1], toward(look))


def buttercup(rng, h=7.0, fine=True):
    o = Plant()
    P, d = stem(rng, h, 0.12)
    o.put(tube(P, np.linspace(0.026, 0.016, len(P)), 4, "#4a7a2c", "#7fa845"))
    heads = [(P[-1], d)]
    for k in (rng.uniform(0.55, 0.7), rng.uniform(0.7, 0.85)):
        i, q = int(k * (len(P) - 1)), rng.random() * 6.28
        e = P[i] + np.array([math.cos(q) * 0.9, h * (1 - k) * rng.uniform(0.5, 0.95), math.sin(q) * 0.9])
        o.put(tube([P[i], (P[i] + e) / 2 + np.array([math.cos(q) * 0.2, -0.1, math.sin(q) * 0.2]), e], [0.018, 0.015, 0.013], 4, "#5f8d36", "#7fa845"))
        heads.append((e, np.array([math.cos(q) * 0.3, 1, math.sin(q) * 0.3])))
    for e, look in heads:
        f = Plant()
        for i in range(5):
            f.put(petal(0.20, 0.22, 0.25, 0, "#d9a300", "#ffdd1f", 3, 0.5, 0.02), how=turn("y", 1.2566 * i + rng.uniform(-0.1, 0.1)) @ turn("z", 0.45))
        f.put(dome(0.06, 0.07, "#a8a21a", "#f0c020", *((3, 8) if fine else (2, 6)), 0.1, rng))
        o.put(f, e, toward(look + np.array([0, 0.6, 0.3])))
    for _ in range(4):
        q = rng.random() * 6.28
        for s in (-0.5, 0, 0.5):
            o.put(leaf(rng.uniform(0.5, 0.8), 0.20, "#38641f", "#73a03e", seg=6 if fine else 3), P[1] * rng.uniform(0, 1.5), turn("y", q + s) @ turn("z", 0.9))
    return o


def clover_head(rng, r=0.27, pink=True, n=70, seg=2, full=False):
    """A ball of small narrow flowers. `full`: fewer and wider ones round a middle,
    for the ones that are seen from afar. There the narrow ones look like sparks."""
    o = Plant()
    a, b = (paint("#f3d3e0"), paint("#c8417f")) if pink else (paint("#e7efcf"), paint("#fffdf2"))
    if full:
        o.put(dome(r * 0.70, r * 0.70, *(("#f3d3e0", "#b06a86") if pink else ("#f4f5e6", "#a9bd84")), 3, 8))
        o.put(dome(r * 0.70, r * 0.56, "#8aa35c", "#b06a86" if pink else "#a9bd84", 2, 8), (0, 0, 0), turn("x", math.pi))
    long, wide, tip, out, roll = (0.44, 0.40, 0.6, 0.52, 1.1) if full else (0.62, 0.20, 0.4, 0.42, 0)
    for i in range(n):
        y = 1 - 1.55 * (i + 0.5) / n
        s, q = math.sqrt(max(0, 1 - y * y)), i * 2.39996
        d = np.array([s * math.cos(q), y, s * math.sin(q)])
        o.put(petal(r * long, r * wide, 0.25, -0.1, a, b * rng.uniform(0.8, 1.15), seg, tip, 0), d * r * out, toward(d) @ turn("y", i * roll) @ turn("z", math.pi / 2))
    return o


def clover_leaf(size=0.5, a="#3c6e28", b="#79a646", seg=6):
    """Three leaflets; four is for whoever finds it."""
    o = Plant()
    for s in (-2.094, 0, 2.094):
        o.put(leaf(size, size * 0.64, a, b, 0.1, 0.25, seg), how=turn("y", s) @ turn("z", 0.15))
    return o


def clover(rng, h=4.6, r=0.27, pink=True, fine=True):
    o = Plant()
    P, d = stem(rng, h)
    o.put(tube(P, np.linspace(0.032, 0.024, len(P)), 5, "#46752b", "#74a044"))
    o.put(clover_head(rng, r, pink) if fine else clover_head(rng, r, pink, 48, 2, True), P[-1] + d * r * 0.5, toward(d))
    for k in (rng.uniform(0.2, 0.4), rng.uniform(0.5, 0.7), 0.97):
        i, q = int(k * (len(P) - 1)), rng.random() * 6.28
        e = P[i] + np.array([math.cos(q), 0.45, math.sin(q)]) * (0.6 if k < 0.9 else 0.25)
        if k < 0.9:
            o.put(tube([P[i], e], 0.014, 4, "#5f8d36"))
        o.put(clover_leaf(seg=6 if fine else 3), e, turn("y", -q))
    return o


def harebell(rng, h=5.5, r=0.19):
    o = Plant()
    P, d = stem(rng, h, 0.2)
    o.put(tube(P, np.linspace(0.020, 0.012, len(P)), 4, "#4c7a35", "#7ea65a"))
    a, b, seg = paint("#5b63c9"), paint("#8f93ee"), 10
    form = [(0.02, 0), (0.45, -0.10), (0.62, -0.55), (0.72, -1.0), (1.12, -1.40)]
    for m in range(rng.randint(2, 4)):
        i, q = max(1, int((1 - m * 0.13) * (len(P) - 1))), rng.random() * 6.28
        e = P[i] + np.array([math.cos(q) * 0.28, 0.10, math.sin(q) * 0.28])
        o.put(tube([P[i], P[i] * 0.4 + e * 0.6 + np.array([0, 0.10, 0]), e], 0.010, 4, "#6f9a4c"))
        v, t, f = [], [], []
        for k, (pr, py) in enumerate(form):
            for j in range(seg):
                lobe = 1 + (0.10 if j % 2 else -0.05) * (k == 4)
                v.append((pr * r * lobe * math.cos(2 * math.pi * j / seg), (py - (0.28 if k == 4 and j % 2 == 0 else 0)) * r, pr * r * lobe * math.sin(2 * math.pi * j / seg)))
                t.append(a + (b - a) * k / 4)
        for k in range(4):
            for j in range(seg):
                f.append((k * seg + j, (k + 1) * seg + j, (k + 1) * seg + (j + 1) % seg, k * seg + (j + 1) % seg))
        o.put(Plant().add(v, f, t, "petal"), e, turn("z", rng.uniform(-0.35, 0.35)) @ turn("x", rng.uniform(-0.35, 0.35)))
    return o


def poppy(rng, h=7.0, r=0.62):
    o = Plant()
    P, d = stem(rng, h, 0.16)
    o.put(tube(P, np.linspace(0.034, 0.022, len(P)), 5, "#4b7638", "#7f9c5a"))
    f = Plant()
    for ring, (up, s) in enumerate(((0.75, 1.0), (0.95, 0.9))):
        for i in range(2):
            c = turn("y", math.pi * i + math.pi / 2 * ring + rng.uniform(-0.2, 0.2)) @ turn("z", up)
            f.put(petal(r * s, r * 1.65, 0.22, -0.05, "#3a0505", "#ef2f12", 5, 0.55, 0.0, 0.035, rng), how=c)
    f.put(dome(0.09, 0.15, "#6f7c3a", "#4d5d2a", 3, 8))
    o.put(f, P[-1], toward(d + np.array([rng.uniform(-0.3, 0.3), 0.2, 0.4])))
    for _ in range(4):
        o.put(leaf(rng.uniform(0.9, 1.5), 0.3, "#4a7440", "#86a561"), how=turn("y", rng.random() * 6.28) @ turn("z", 0.8))
    return o


def toothed(long, w, rise, fall, lobes=6):
    """A dandelion's leaf along +x: deep teeth that point back, and a broad one
    for its end. rise: how high it arches, fall: how far its end hangs."""
    v, t, f, a, b = [], [], [], paint("#35631f"), paint("#82aa42")
    row = [(0.0, 0.05, 0), (0.07, 0.05, 0)]  # how far along, how wide, how far back: first the stalk
    for i in range(lobes):
        x0, d = 0.12 + 0.66 * i / lobes, 0.66 / lobes
        big = 0.42 + 0.58 * math.sin(1.15 * (i + 1) / lobes + 0.35)
        row += [(x0 + 0.30 * d, big, 0.45 * d), (x0 + 0.78 * d, 0.24, 0.0)]
    row += [(0.84, 0.92, 0.05), (0.94, 0.50, 0.0), (1.0, 0.0, 0.0)]
    for x, half, back in row:
        y = long * (rise * math.sin(min(1, x * 1.3) * 1.9) - fall * x * x)
        for s in (-1, 0, 1):
            v.append(((x - (back if s else 0)) * long * (1 - 0.25 * fall), y + (0.07 * w * half if s else 0), s * half * w / 2))
            t.append((a + (b - a) * x) * (1.0 if s else 1.45))
    f = [(3 * k + j, 3 * k + j + 1, 3 * k + j + 4, 3 * k + j + 3) for k in range(len(row) - 1) for j in (0, 1)]
    return Plant().add(v, f, t)


def rosette(rng, n=7, L=(1.5, 2.5), w=0.44):
    """The leaves of a dandelion, flat on the ground, with their teeth."""
    o = Plant()
    for i in range(n):
        q, long = 2 * math.pi * (i + rng.uniform(-0.3, 0.3)) / n, rng.uniform(*L)
        o.put(toothed(long, w * min(1.1, 0.4 + 0.4 * long), 0.28, 0.30, 5 + i % 2), (0, 0.02 + 0.015 * i, 0), turn("y", q))
    return o


def dandelion(rng, h=3.4):
    o = Plant()
    P, d = stem(rng, h, 0.1)
    o.put(tube(P, np.linspace(0.045, 0.034, len(P)), 6, "#8aa35c", "#a9b06c"))
    f = Plant()
    for ring, (n, L, up) in enumerate(((22, 0.36, 0.12), (18, 0.28, 0.45), (14, 0.20, 0.8), (8, 0.12, 1.15))):
        for i in range(n):
            f.put(petal(L * rng.uniform(0.9, 1.05), 0.055, 0.05, 0.1, "#e89a08", "#ffd21c", 2, 0.2, 0.0), (0, 0.02 * ring, 0), turn("y", 2 * math.pi * i / n + ring) @ turn("z", up))
    f.put(dome(0.10, 0.16, "#4f7a2e", "#6b9a42", 3, 8, mat="leaf"), how=turn("x", math.pi))
    o.put(f, P[-1], toward(d + np.array([0, 0, 0.25])))
    return o.put(rosette(rng))


def cornflower(rng, h=8.5, r=0.34):
    o = Plant()
    P, d = stem(rng, h, 0.14)
    o.put(tube(P, np.linspace(0.026, 0.018, len(P)), 4, "#5f7f5a", "#8fa98a"))
    for k in (0.2, 0.4, 0.6):
        o.put(blade(rng.uniform(1.2, 2.2), 0.09, 0.4, 0.8, rng.random() * 6.28, "#5f7f5a", "#9db59a", 4), P[int(k * (len(P) - 1))])
    f = Plant()
    for i in range(9):  # the ring of trumpets, each split into fingers
        c = turn("y", 0.698 * i + rng.uniform(-0.15, 0.15)) @ turn("z", 0.45 + rng.uniform(-0.1, 0.1))
        for s in (-0.34, 0, 0.34):
            f.put(petal(r * (1.0 - 0.25 * abs(s)), r * 0.26, 0.1, 0.05, "#2b3fb4", "#4f7bff", 2, 0.5, 0.0), c @ np.array([r * 0.28, 0, 0]), c @ turn("y", s))
    for i in range(12):
        f.put(petal(r * 0.5, r * 0.12, 0.1, 0.0, "#5a2aa0", "#8a58d8", 2, 0.5, 0.0), how=turn("y", 0.52 * i) @ turn("z", 1.15))
    f.put(dome(r * 0.34, r * 0.75, "#5d7a4a", "#3e5a34", 3, 8, mat="leaf"), how=turn("x", math.pi))
    return o.put(f, P[-1] + d * r * 0.6, toward(d + np.array([rng.uniform(-0.2, 0.2), 0.2, 0.35])))


def parsley(rng, h=14.0, fine=True):
    """Cow parsley: the lace along every Swedish road in June."""
    o = Plant()
    P, d = stem(rng, h, 0.06, 8)
    o.put(tube(P, np.linspace(0.085, 0.035, len(P)), 5, "#557a3a", "#8aa860"))

    def umbel(at, look, size):
        u = Plant()
        rays, heads = (9, 7) if fine else (8, 5)
        for i in range(rays):
            q, out = i * 2.39996, size * math.sqrt((i + 0.4) / rays)
            e = np.array([math.cos(q) * out, size * 0.75 - out * out * 0.22 / size, math.sin(q) * out])
            u.put(tube([(0, 0, 0), e * 0.5 + np.array([0, -0.03, 0]), e], 0.012, 3, "#7d9b55"))
            for j in range(heads):
                a, rr = j * 6.283 / heads + i, size * 0.17 * (1 if j else 0)
                at2 = e + np.array([math.cos(a) * rr, 0.05 - rr * 0.1, math.sin(a) * rr])
                u.put(dome(size * (0.085 if fine else 0.10), size * 0.04, "#fffef4", "#eef1d8", 1, 5 if fine else 4), at2)
        o.put(u, at, toward(look))

    umbel(P[-1], d, 0.95)
    for k in (0.62, 0.76, 0.88):
        i, q = int(k * (len(P) - 1)), rng.random() * 6.28
        e = P[i] + np.array([math.cos(q) * 1.5, h * (1 - k) * rng.uniform(0.7, 1.0), math.sin(q) * 1.5])
        o.put(tube([P[i], (P[i] * 2 + e) / 3 + np.array([math.cos(q) * 0.4, 0.1, math.sin(q) * 0.4]), e], [0.04, 0.03, 0.025], 4, "#6d9148", "#8aa860"))
        umbel(e, np.array([math.cos(q) * 0.25, 1, math.sin(q) * 0.25]), rng.uniform(0.6, 0.8))
    for k in (0.12, 0.3, 0.48):  # its leaves are like a fern's
        q = rng.random() * 6.28
        for s in np.linspace(0.15, 1, 7 if fine else 5):
            for side in (-1, 1):
                e = np.array([s * 2.3, 0.9 * math.sin(s * 2.2), 0])
                o.put(leaf(0.75 * (1.15 - s), 0.24, "#3d6b24", "#7fa843", 0.1, 0.3, 3 if fine else 2), P[int(k * (len(P) - 1))] + turn("y", q) @ e, turn("y", q + side * 0.95) @ turn("z", 0.2))
    return o


def berry(rng, r=0.11):
    """A wild strawberry, hanging from the origin."""
    o = Plant()
    v, t, f, seg = [], [], [], 9
    form = [(0.0, 0.0), (0.75, -0.25), (1.0, -0.8), (0.86, -1.4), (0.5, -1.95), (0.0, -2.2)]
    for k, (pr, py) in enumerate(form):
        for j in range(seg):
            q = 2 * math.pi * (j + 0.5 * (k % 2)) / seg
            b = r * (1 + rng.uniform(-0.05, 0.05))
            v.append((pr * b * math.cos(q), py * r, pr * b * math.sin(q)))
            t.append(paint("#e8402a" if k < 2 else "#c9150f") * rng.uniform(0.85, 1.15))
    for k in range(len(form) - 1):
        for j in range(seg):
            f.append((k * seg + j, k * seg + (j + 1) % seg, (k + 1) * seg + (j + 1) % seg, (k + 1) * seg + j))
    o.add(v, f, t, "petal")
    for i in range(6):
        o.put(leaf(r * 1.1, r * 0.5, "#4f7d2c", "#7fae45", 0.0, 0.35, 2), (0, 0.01, 0), turn("y", i * 1.047))
    return o


def strawberry(rng, h=2.6):
    """Wild strawberries: what a summer is for."""
    o = Plant()
    for i in range(5):
        q = i * 1.2566 + rng.uniform(-0.3, 0.3)
        e = np.array([math.cos(q) * rng.uniform(0.5, 1.0), h * rng.uniform(0.5, 0.85), math.sin(q) * rng.uniform(0.5, 1.0)])
        o.put(tube([(0, 0, 0), e * np.array([0.35, 0.6, 0.35]), e], 0.018, 4, "#6f8f45", "#8aa85a"))
        o.put(clover_leaf(0.62, "#3a6d26", "#74a53d"), e, turn("y", -q) @ turn("z", 0.1))
    P, d = stem(rng, h, 0.3, 6)
    o.put(tube(P, 0.016, 4, "#6f8f45", "#93a860"))
    for i in range(3):
        q = i * 2.1 + rng.random()
        e = P[-1 - i] + np.array([math.cos(q) * 0.28, 0.05, math.sin(q) * 0.28])
        o.put(tube([P[-1 - i], (P[-1 - i] + e) / 2 + np.array([0, 0.09, 0]), e], 0.010, 3, "#7d9b4f"))
        o.put(berry(rng, rng.uniform(0.095, 0.125)), e)
    return o
