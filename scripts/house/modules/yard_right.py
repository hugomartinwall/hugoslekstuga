"""
The right half of the yard (yard.py): what the children have built out on the
lawn, and the apple tree that hangs over it.
"""

import math
import random

import numpy as np
from mathutils import Matrix, Vector

import garden as G
import pegs
import plants as P
from plants import paint

R = random.Random(31)


def lawn(x, z):
    """How high the ground is."""
    return float(G.height(x, z))


def mixed(a, b, t):
    a, b = paint(a) if isinstance(a, str) else np.asarray(a), paint(b) if isinstance(b, str) else np.asarray(b)
    return a + (b - a) * t


# ---------------------------------------------------------------- cloth


def drape(flat, start, held, floor=None, line=None, wind=(0, 0, 0), steps=900, stiff=0.05, drag=0.010, weight=1.0):
    """Cloth that is really let go of: a net of threads that do not stretch,
    pulled down until it hangs still. flat: the cloth lying down, knot by knot
    (rows, columns, 3); start: where the knots are when it is let go; held: the
    ones somebody holds. floor(x, z) is the height of what it lands on, and
    line(knots) puts right what has gone through something else. The lighter it
    is, the less its threads give."""
    rows, cols = flat.shape[:2]
    k = np.arange(rows * cols).reshape(rows, cols)
    F, X = flat.reshape(-1, 3), start.reshape(-1, 3).astype(float).copy()
    free = np.where(held.ravel(), 0.0, 1.0)
    nets = []

    def tie(a, b, hard, slack=0.0):
        a, b = a.ravel(), b.ravel()
        w = free[a] + free[b]
        keep = w > 0
        a, b, w = a[keep], b[keep], w[keep]
        nets.append((a, b, np.linalg.norm(F[a] - F[b], axis=1), hard * free[a] / w, hard * free[b] / w, slack))

    for o in (0, 1):  # threads both ways, and across so that it keeps its squares
        tie(k[:, o:-1:2], k[:, o + 1 :: 2], 1.0)
        tie(k[o:-1:2], k[o + 1 :: 2], 1.0)
        tie(k[o:-1:2, :-1], k[o + 1 :: 2, 1:], 0.35)
        tie(k[o:-1:2, 1:], k[o + 1 :: 2, :-1], 0.35)
    for o in range(4):  # and it does not like to be folded sharp
        tie(k[:, o:-2:4], k[:, o + 2 :: 4], stiff, 1.0)
        tie(k[o:-2:4], k[o + 2 :: 4], stiff, 1.0)
    V = np.zeros_like(X)
    pull = np.array([0, -9.8 * weight, 0]) + np.asarray(wind, float)
    dt = 1 / 150
    for n in range(steps):
        V = (V + pull * dt) * (1 - drag) * free[:, None]
        old = X.copy()
        X = X + V * dt
        for a, b, rest, wa, wb, slack in nets:
            d = X[b] - X[a]
            long = np.linalg.norm(d, axis=1) + 1e-9
            off = (long - rest) / long
            if slack:
                off = np.minimum(off, 0)
            d = d * off[:, None]
            X[a] += d * wa[:, None]
            X[b] -= d * wb[:, None]
        if line:
            line(X)
        if floor:
            g = floor(X[:, 0], X[:, 2])
            low = (X[:, 1] < g) & (free > 0)
            X[low, 1] = g[low]
            X[low, 0] += (old[low, 0] - X[low, 0]) * 0.6  # it does not slide far
            X[low, 2] += (old[low, 2] - X[low, 2]) * 0.6
        V = (X - old) / dt
    return X.reshape(rows, cols, 3)


def normals(g):
    """Which way a net of knots faces, knot by knot."""
    a = np.zeros_like(g)
    b = np.zeros_like(g)
    a[:, 1:-1], a[:, 0], a[:, -1] = g[:, 2:] - g[:, :-2], g[:, 1] - g[:, 0], g[:, -1] - g[:, -2]
    b[1:-1], b[0], b[-1] = g[2:] - g[:-2], g[1] - g[0], g[-1] - g[-2]
    n = np.cross(a, b)
    return n / (np.linalg.norm(n, axis=2, keepdims=True) + 1e-9)


def lay(M, net, flat, mat, tint=None, thick=0.004, tile=0.36, shift=(0, 0), hole=()):
    """A net of knots as cloth, its right side and its wrong side. The pattern
    lies where it was woven: it follows `flat`. hole: the squares that are gone."""
    rows, cols = net.shape[:2]
    n = normals(net)
    k = lambda j, i: j * cols + i
    faces = [(k(j, i), k(j, i + 1), k(j + 1, i + 1), k(j + 1, i)) for j in range(rows - 1) for i in range(cols - 1) if (j, i) not in hole]
    uv = (flat[..., [0, 2]] / tile + np.asarray(shift)).reshape(-1, 2)
    uvs = [[tuple(uv[q]) for q in f] for f in faces]
    t = None if tint is None else [tuple(c) for c in np.broadcast_to(tint, net.shape).reshape(-1, 3)]
    a, b = (net + n * thick / 2).reshape(-1, 3), (net - n * thick / 2).reshape(-1, 3)
    M.mesh([tuple(v) for v in a], faces, mat, uvs=uvs, tint=t, smooth=True, jitter=False)
    turned = lambda q: [q[0], q[3], q[2], q[1]]  # the same diagonal, or one sheet comes through the other
    M.mesh([tuple(v) for v in b], [turned(f) for f in faces], mat, uvs=[turned(q) for q in uvs], tint=t, smooth=True, jitter=False)


def lit_through(M, *names, k=0.58):
    """Cloth with a lamp behind it. In the bake a part of the light goes through
    these, so that a tent glows; and as cloth here is two sheets, the right side
    and the wrong side, light does not notice the one it meets from behind."""
    plain = M._material

    def material(name):
        m = plain(name)
        if name in names:
            nt = m.node_tree
            new, link = nt.nodes.new, nt.links.new
            cloth = next(n for n in nt.nodes if n.type == "BSDF_DIFFUSE")
            out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
            thin, both, way, clear, geo = new("ShaderNodeBsdfTranslucent"), new("ShaderNodeMixShader"), new("ShaderNodeMixShader"), new("ShaderNodeBsdfTransparent"), new("ShaderNodeNewGeometry")
            link(cloth.inputs[0].links[0].from_socket, thin.inputs[0])
            both.inputs[0].default_value = k
            link(cloth.outputs[0], both.inputs[1])
            link(thin.outputs[0], both.inputs[2])
            link(geo.outputs["Backfacing"], way.inputs[0])
            link(both.outputs[0], way.inputs[1])
            link(clear.outputs[0], way.inputs[2])
            link(way.outputs[0], out.inputs[0])
        return m

    M._material = material


# ---------------------------------------------------------------- small things


def way(M, d):
    """A direction, as the browser will read it: in the axes of the house."""
    v = (M._m().to_3x3() @ Vector(d)).normalized()
    return [round(c, 4) for c in v]


def curve(pts, n):
    """n + 1 points along a soft line through pts, evenly spaced; a fourth number comes along."""
    Q = np.asarray(pts, float)
    Q = np.vstack([2 * Q[0] - Q[1], Q, 2 * Q[-1] - Q[-2]])
    out = []
    for i in range(1, len(Q) - 2):
        a, b, c, d = Q[i - 1 : i + 3]
        for t in np.linspace(0, 1, 24, endpoint=False):
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3))
    out = np.array(out + [Q[-2]])
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(out[:, :3], axis=0), axis=1))])
    at = np.linspace(0, run[-1], n + 1)
    return np.stack([np.interp(at, run, out[:, k]) for k in range(out.shape[1])], -1)


def waves(seed, size, n=5):
    """A smooth, lumpy number for every place: -1 .. 1, lumps about `size` across."""
    r = np.random.default_rng(seed)
    d = r.normal(size=(n * 3, 3))
    d = d / np.linalg.norm(d, axis=1)[:, None] * (2 * np.pi / size) * r.uniform(0.6, 2.2, n * 3)[:, None]
    f, a = r.random(n * 3) * 6.283, 1 / (1 + 0.5 * np.arange(n * 3) / n)
    return lambda p: np.tanh((np.sin(np.asarray(p) @ d.T + f) * a).sum(-1) / np.sqrt((a * a).sum() / 2) * 0.75)


BARK = ("#7d6c59", "#51453a", "#a3937c", "#b9ab8e")


def limb(M, pts, step=0.06, seg=10, skin=BARK, knots=(), rough=0.06, spots=0.10, mat="white_wood", seed=1, cut=None, moss=None, pores=0):
    """A twig or a branch in its bark. pts: x, y, z and how thick it is there.
    skin: its two browns, the pale of its pores, the wood inside. knots: where
    (0 .. 1 along it), which way round (degrees), how much it swells. pores: how
    many of them stand out as small lips across the bark. cut: which of its ends
    was sawn off ("a", "b"), or "" where nobody sees it; left out, it ends in a bud."""
    Q = np.asarray(pts, float)
    long = np.linalg.norm(np.diff(Q[:, :3], axis=0), axis=1).sum()
    n = max(3, int(round(long / step)))
    C = curve(Q, n)
    lump, blot, fine, r = waves(seed, 0.5), waves(seed + 1, 0.35), waves(seed + 2, 0.09), np.random.default_rng(seed)
    a, b, pale = paint(skin[0]), paint(skin[1]), paint(skin[2])
    across = np.array([0.0, 0.0, 1.0]) if abs(C[1, 2] - C[0, 2]) < 0.8 * np.linalg.norm(C[1, :3] - C[0, :3]) else np.array([1.0, 0.0, 0.0])
    V, T = [], []
    for i in range(n + 1):
        d = C[min(i + 1, n), :3] - C[max(i - 1, 0), :3]
        d /= np.linalg.norm(d)
        s = np.cross(d, across)
        s /= np.linalg.norm(s)
        across = np.cross(s, d)
        q = (np.arange(seg) + 0.5 * (i % 2)) * 2 * np.pi / seg
        out = np.cos(q)[:, None] * s + np.sin(q)[:, None] * across
        p = C[i, :3] + out * C[i, 3]
        k = 1 + rough * lump(p) + rough * 0.5 * fine(p)
        for at, round_, big in knots:
            far = ((i / n - at) * long / (C[i, 3] * 1.5)) ** 2 + (((np.degrees(q) - round_ + 180) % 360 - 180) / 48) ** 2
            k = k + big * np.exp(-far)
        V.append(C[i, :3] + out * (C[i, 3] * k)[:, None])
        t = a + (b - a) * np.clip(0.5 + 0.55 * blot(p) + 0.25 * fine(p), 0, 1)[:, None]
        pore = r.random(seg) < spots
        t = np.where(pore[:, None], t * 0.35 + pale * 0.65, t)
        if moss is not None:
            t = moss(p, out, t)
        T.append(t)
    faces = [(i * seg + (j + 1) % seg, i * seg + j, (i + 1) * seg + j, (i + 1) * seg + (j + 1) % seg) for i in range(n) for j in range(seg)]
    around = max(1, round(2 * np.pi * Q[:, 3].max() / 0.6 * 2)) / seg
    uvs = [[((j + 1) * around, i * step / 1.2), (j * around, i * step / 1.2), (j * around, (i + 1) * step / 1.2), ((j + 1) * around, (i + 1) * step / 1.2)] for i in range(n) for j in range(seg)]
    G_ = np.array(V)
    V, T = np.concatenate(V), np.concatenate(T)
    L, lf = [], []
    for _ in range(pores):
        i, j, wide, high = r.integers(1, n - 1), r.integers(0, seg), r.uniform(0.016, 0.036), r.uniform(0.0055, 0.009)
        o, e, u = G_[i, j], G_[i, (j + 1) % seg] - G_[i, j - 1], G_[i + 1, j] - G_[i - 1, j]
        e, u = e / np.linalg.norm(e), u / np.linalg.norm(u)
        up = np.cross(e, u)
        up = up if up @ (o - C[i, :3]) > 0 else -up
        k = len(L)
        L += [o - e * wide + up * 0.001, o - u * high + up * 0.002, o + e * wide + up * 0.001, o + u * high + up * 0.002, o + up * 0.008]
        lf += [(k, k + 1, k + 4), (k + 1, k + 2, k + 4), (k + 2, k + 3, k + 4), (k + 3, k, k + 4)] if np.cross(e, u) @ up > 0 else [(k + 1, k, k + 4), (k + 2, k + 1, k + 4), (k + 3, k + 2, k + 4), (k, k + 3, k + 4)]
    if L:
        M.mesh([tuple(q) for q in L], lf, mat, tint=skin[2], smooth=True)
    M.mesh([tuple(v) for v in V], faces, mat, uvs=uvs, tint=[tuple(c) for c in T], smooth=True)
    if cut is None:
        c, r_ = C[n, :3], C[n, 3]
        d = (c - C[n - 1, :3]) / np.linalg.norm(c - C[n - 1, :3])
        out = V[n * seg :] - c
        rows = [V[n * seg :]] + [c + d * r_ * up + out * k for up, k in ((0.7, 1.12), (1.9, 0.72))] + [(c + d * r_ * 3.1)[None]]
        f = [(i * seg + (j + 1) % seg, i * seg + j, (i + 1) * seg + j, (i + 1) * seg + (j + 1) % seg) for i in range(2) for j in range(seg)] + [(2 * seg + (j + 1) % seg, 2 * seg + j, 3 * seg) for j in range(seg)]
        M.mesh([tuple(v) for v in np.concatenate(rows)], f, mat, tint=[tuple(c_) for c_ in T[-seg:]] + [tuple(paint(t)) for t in ("#8a6a4c", "#a98a66") for _ in range(seg)] + [tuple(paint("#c9b28c"))], smooth=True)
    for end in {"a": (0,), "b": (n,), "ab": (0, n)}.get(cut, ()):  # where it was cut off, the wood shows
        ring = V[end * seg : (end + 1) * seg]
        c = ring.mean(axis=0)
        f = [(j, (j + 1) % seg, seg) for j in range(seg)]
        M.mesh([tuple(v) for v in ring] + [tuple(c)], [q[::-1] for q in f] if end else f, "pine", tint=skin[3])
    return C


PINE = ("#f6dfb6", "#e9cb98", "#fbeaca")


def clothes_peg(M, at, rot=(0, 0, 0), long=0.40, tint=None, open_=5.0):
    """A small one, as they are for hanging up drawings. It bites downward, at
    the height of `at`; its arms stand up."""
    k = long / 0.40
    w = 0.062 * k
    side = [(0.000, 0.0), (0.019, 0.006), (0.024, 0.05), (0.030, 0.13), (0.033, 0.19), (0.029, 0.30), (0.020, 0.395), (0.010, 0.400), (0.006, 0.30), (0.006, 0.18), (0.003, 0.165), (0.002, 0.155), (0.001, 0.095), (0.009, 0.078), (0.009, 0.058), (0.001, 0.045)]
    tint = tint or R.choice(PINE)
    with M.at(at, rot, k):
        for s in (1, -1):
            with M.at((0, 0.17, 0), (0, 0, -s * open_)):
                n = len(side)
                v = [(s * x, y - 0.17, z) for z in (-w / 2 / k, w / 2 / k) for x, y in side]
                f = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
                M.mesh(v, f if s < 0 else [q[::-1] for q in f], "pine", tint=tint)
        M.lathe([(0.012, -0.030), (0.021, -0.028), (0.016, -0.019), (0.021, -0.010), (0.016, 0.0), (0.021, 0.010), (0.016, 0.019), (0.021, 0.028), (0.012, 0.030)], (0, 0.17, 0), "iron", seg=8, rot=(90, 0, 0), tint="#b9bcc2")
        for q in (-1, 1):  # the ends of the spring, in their grooves
            M.tube([(q * 0.018, 0.176, -q * 0.027), (q * 0.036, 0.262, -q * 0.027), (q * 0.036, 0.262, q * 0.020)], 0.0042, "iron", seg=4, tint="#b9bcc2")


def pebble(M, at, r, tint, seed, squash=0.66):
    M.rock(r, at, "plaster", rough=0.16, tint=tint, squash=squash, div=2 if r > 0.2 else 1, seed=seed)


PEBBLES = ("#b3aa9b", "#8d8a86", "#c9b496", "#77797d", "#bd9d88", "#a19a88")


def cord(M, pts, r=0.009, tint="#d9c6a0", seg=5, soft=3):
    M.tube([tuple(p) for p in pts], r, "cloth", seg=seg, tint=tint, smooth_path=soft)


def wound(M, at, r, turns=3, axis=(0, 1, 0), thick=0.011, tint="#d9c6a0", gap=1.9):
    """String wound round something, a few turns side by side."""
    q = Vector((0, 1, 0)).rotation_difference(Vector(axis).normalized())
    n = turns * 8
    P_ = [Vector(at) + q @ Vector(((r + thick * 0.7) * math.cos(i / 8 * 6.283), (i / 8 - turns / 2) * thick * gap, (r + thick * 0.7) * math.sin(i / 8 * 6.283))) for i in range(n + 1)]
    M.tube(P_, thick, "cloth", seg=5, tint=tint)


# ---------------------------------------------------------------- the tent

TENT = (7.25, 0.35)
TENT_TURN = -38.0  # its opening looks this way: toward the house, and toward us
HIGH, DEEP = 1.84, 0.74  # the ridge, and half its length


def tent(M):
    """A napkin over a string between two twigs, pinned with clothes-pegs and
    held down with pebbles. Somebody is reading in there."""
    x0, z0 = TENT
    y0 = lawn(x0, z0)
    a = math.radians(TENT_TURN)
    ca, sa = math.cos(a), math.sin(a)
    floor = lambda x, z: G.height(x0 + x * ca + z * sa, z0 - x * sa + z * ca) - y0
    with M.at((x0, y0, z0), (0, TENT_TURN, 0)):
        net = roof(M, floor)
        doors(M, net, floor)
        poles(M, floor)
        reader(M, floor)
    outside(M)


def ridge(z):
    """The string: from the front twig, where it is higher, to the one behind.
    It gives under the napkin."""
    t = (0.84 - z) / 1.68
    return HIGH + 0.05 - 0.12 * t - 0.09 * 4 * t * (1 - t)


PEGS = (0.675, 0.25, -0.23, -0.675)  # where the napkin is pinned to the string
STONES = ((0.94, 0.74), (0.90, 0.36), (0.95, 0.02), (0.90, -0.33), (0.94, -0.72)), ((0.93, 0.74), (0.94, 0.26), (0.90, -0.22), (0.94, -0.72))
WIDE = 4.26  # the napkin, from hem to hem over the ridge


def roof(M, floor):
    L, W = 1.60, WIDE
    u = np.concatenate([[0, 0.05], np.linspace(0.05, L - 0.05, 27)[1:-1], [L - 0.05, L]])
    v = np.concatenate([[0, 0.05], np.linspace(0.05, W - 0.05, 59)[1:-1], [W - 0.05, W]])
    flat = np.stack([np.broadcast_to(u, (len(v), len(u))), np.zeros((len(v), len(u))), np.broadcast_to(v[:, None], (len(v), len(u)))], -1)
    mid = len(v) // 2
    d = v - v[mid]  # how far from the ridge, along the cloth
    z = (L / 2 - u) * (DEEP + 0.02) / (L / 2)  # column 0 is at the opening
    g = np.zeros_like(flat)
    r = np.random.default_rng(5)
    for j in range(len(v)):
        g[j] = np.stack([np.sign(d[j]) * np.minimum(np.abs(d[j]) * 0.46, 0.92) + r.uniform(-0.014, 0.014, len(u)), np.maximum(ridge(z) - np.abs(d[j]) * 0.88, 0.02), z], -1)
    held = np.zeros(g.shape[:2], bool)
    for zp in PEGS:  # a peg takes hold of a pinch of it
        i = int(np.argmin(abs(z - zp)))
        for q in range(max(0, i - 1), min(len(u), i + 2)):
            for p in range(-2, 3):
                held[mid + p, q] = True
                g[mid + p, q] = (0.009 * p, ridge(zp) + 0.014 - 0.070 * abs(p), zp + (i - q) * 0.032)
    low = W / 2 - 0.13
    for side, stones in zip((1, -1), STONES):
        for xs, zs in stones:
            i, j = int(np.argmin(abs(z - zs))), int(np.argmin(abs(d - side * low)))
            held[j, i] = True
            g[j, i] = (side * xs, float(floor(side * xs, zs)) + 0.010, zs)

    def line(X):
        X = X.reshape(g.shape)
        X[mid, :, 0] = 0
        X[mid, :, 1] = np.maximum(X[mid, :, 1], ridge(X[mid, :, 2]) + 0.014)
        X[mid + 1 :, :, 0] = np.maximum(X[mid + 1 :, :, 0], 0.009)  # one side does not go through the other
        X[:mid, :, 0] = np.minimum(X[:mid, :, 0], -0.009)

    net = drape(flat, g, held, lambda x, z: floor(x, z) + 0.006, line, steps=1000, weight=0.12)
    hem = np.ones(net.shape)
    hem[:, [0, 1, -2, -1]] = hem[[0, 1, -2, -1]] = 0.90
    torn = mid + 15, 9
    lay(M, net, flat, "yard_check", tint=hem, hole={(torn[0] + a, torn[1] + b) for a in (1, 2, 3) for b in (1, 2, 3)})
    patch(M, net, flat, *torn)
    for i, zp in enumerate(PEGS):
        clothes_peg(M, (0, ridge(zp) - 0.085, zp), (R.uniform(-9, 9), R.uniform(-10, 10), R.uniform(-4, 4)), long=0.36)
    n = 0
    for side, stones in zip((1, -1), STONES):
        for xs, zs in stones:
            s = R.uniform(0.085, 0.135)
            pebble(M, (side * (xs + 0.02), float(floor(side * xs, zs)) + s * 0.42, zs + R.uniform(-0.02, 0.02)), s, PEBBLES[n % 6], 40 + n)
            n += 1
    return net


def along_edge(net, side, n):
    """n + 1 places down the front edge of the roof, from the ridge, and how far down each is."""
    mid = net.shape[0] // 2
    e = net[mid:, 0] if side > 0 else net[mid::-1, 0]
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(e, axis=0), axis=1))])
    at = np.linspace(0.06, WIDE / 2 - 0.13, n + 1)
    return np.stack([np.interp(at, run, e[:, k]) for k in range(3)], -1), at


def wing(M, net, side, corner, cols, floor, wind=(0, 0, 0), held_corner=False, rows=25):
    """A door: the napkin goes on round the edge of the roof, down to `corner`."""
    e, at = along_edge(net, side, rows)
    c = np.asarray(corner, float)
    k = np.linspace(0, 1, cols + 1)
    top = e[0]
    free = top + (c - top) * ((at - at[0]) / (at[-1] - at[0]))[:, None]
    start = e[:, None] * (1 - k)[None, :, None] + free[:, None] * k[None, :, None]
    # the shape it was cut to: along the edge, and out from it
    h = (e[-1] - e[0]) / np.linalg.norm(e[-1] - e[0])
    arm = free - e
    al, out = arm @ h, np.linalg.norm(arm - (arm @ h)[:, None] * h, axis=1)
    flat = np.stack([-(out[:, None] * k[None]) * 1.04, np.zeros((rows + 1, cols + 1)), WIDE / 2 + side * (at[:, None] + al[:, None] * k[None])], -1)
    held = np.zeros(start.shape[:2], bool)
    held[:, 0] = True
    held[0] = True
    if held_corner:
        held[-1, -1] = True
    r = np.random.default_rng(9)
    start = start + r.uniform(-0.012, 0.012, start.shape) * ~held[..., None]
    g = drape(flat, start, held, lambda x, z: floor(x, z) + 0.008, wind=wind, steps=700, drag=0.02)
    lay(M, g, flat, "yard_check", tint=np.where((k > 0.93)[None, :, None], 0.90, 1.0) * np.ones(g.shape))
    return g


def doors(M, net, floor):
    """The front stands half open, the back is shut."""
    # a corner of it is thrown open, and shows its inside
    e, _ = along_edge(net, -1, 30)
    top, foot = e[0], e[-1]
    with M.part("tent_flap", origin=tuple((top + foot) / 2)):
        g = wing(M, net, -1, (-0.82, 0.05, DEEP + 0.36), 7, floor, wind=(-1.2, 0, 0.9), held_corner=True)
    m = g[15, 4]
    M.anchor("tent_flap", tuple(m), axis=way(M, top - foot), degrees=14)
    # behind it is always shut: the sun comes through
    mid = net.shape[0] // 2
    rows, cols = 12, 9
    V, F = np.zeros((rows + 1, cols + 1, 3)), np.zeros((rows + 1, cols + 1, 3))
    a, b = net[mid:, -1], net[mid::-1, -1]
    for j, q in enumerate(np.linspace(1, 33, rows + 1)):
        l, r_ = [np.array([np.interp(q, range(len(s)), s[:, k]) for k in range(3)]) for s in (b, a)]
        for i in range(cols + 1):
            k = i / cols
            V[j, i] = l + (r_ - l) * k + np.array([0, 0, 0.03 * math.sin(k * 17 + j * 0.3) * j / rows * math.sin(k * math.pi)])
            F[j, i] = (V[j, i, 0], 0, V[j, i, 1])
    lay(M, V, F, "yard_check")


HAZEL = ("#a98862", "#7d6047", "#d2bd94", "#e8cf9f")


def poles(M, floor):
    """Two forked twigs, and the string that runs over them to a stone on either
    side. The one in front stands askew, out of the way of the door."""
    for z, h, s, foot in ((0.84, ridge(0.84), 3, (-0.40, 0.98)), (-0.84, ridge(-0.84), 4, (0.06, -0.92))):
        fx, fz = foot
        g = float(floor(fx, fz))
        at = lambda t, r, dx=0.0, dz=0.0: (fx * (1 - t) + dx, g + (h - 0.055 - g) * t, fz + (z - fz) * t + dz, r)
        limb(M, [at(-0.03, 0.060), at(0.33, 0.053, -0.022), at(0.68, 0.047, 0.014, 0.01), at(1.0, 0.050)], step=0.07, seg=9, skin=HAZEL, knots=((0.42, 90, 0.35), (0.74, 200, 0.30)), seed=s, cut="")
        tip = 1 if z > 0 else -1
        for side, up, r_ in ((1, 0.22, 0.034), (-1, 0.15, 0.030)):  # the fork the string lies in
            lean = 0.06 * side + 0.02 * tip
            limb(M, [(-side * 0.004, h - 0.10, z, r_ * 1.1), (side * 0.035, h - 0.01, z, r_), (lean + side * 0.018, h + up * 0.5, z + 0.01, r_ * 0.9), (lean + side * 0.040, h + up, z - 0.01, r_ * 0.82)], step=0.05, seg=8, skin=HAZEL, seed=s + 9, cut="b")
        p = at(0.62, 0.022)
        limb(M, [p, (p[0] - 0.08 * tip, p[1] + 0.12, p[2] + 0.03, 0.016), (p[0] - 0.11 * tip, p[1] + 0.24, p[2] + 0.05, 0.010)], step=0.04, seg=6, skin=HAZEL, seed=s + 20, cut="b")
    # the string
    a, b = (-0.46, float(floor(-0.46, 1.56)) + 0.01, 1.56), (-0.10, float(floor(-0.10, -1.44)) + 0.01, -1.44)
    top, back = (0, ridge(0.84) + 0.006, 0.86), (0, ridge(-0.84) + 0.006, -0.86)
    run = [(0, ridge(z) + 0.004, z) for z in np.linspace(0.82, -0.82, 9)]
    cord(M, [a, tuple((Vector(a) + Vector(top)) / 2 - Vector((0, 0.03, 0))), top] + run + [back, tuple((Vector(b) + Vector(back)) / 2 - Vector((0, 0.03, 0))), b], soft=2)
    for z in (0.84, -0.84):
        wound(M, (-0.03 if z > 0 else 0.004, ridge(z) - 0.13, z + 0.01), 0.052, 3, thick=0.008)
    for p, s in ((a, 61), (b, 62)):
        pebble(M, (p[0], p[1] + 0.05, p[2]), 0.15, PEBBLES[s % 6], s)


LAMP = (-0.05, 1.02, 0.33)  # the lantern hangs over the book


def reader(M, floor):
    """Somebody's grandmother, far from the washing-up. She has her feet up."""
    at, turn, seat = (-0.20, float(floor(-0.20, 0.25)) + 0.155, 0.25), 16, 0.97
    with M.at((0, float(floor(0.0, 0.1)), 0)):
        rug(M, -0.72, 0.72, -0.56, 0.66)
        M.cushion((0.44, 0.17, 0.38), (at[0], 0.085, at[2] - 0.01), "cloth", rot=(0, turn, 0), tint="#e2703a", div=6)
        M.cushion((0.40, 0.34, 0.13), (at[0] - 0.05, 0.30, at[2] - 0.23), "cloth", rot=(-20, turn, 4), tint="#f0c04a", div=6)
    pegs.sitting(M, at, turn=turn, scale=seat, body=("#3aa79c", "#fff1d6", "#f4b82e"), tilt=-7, knees=104, shoes="#f4b82e", apart=0.055)
    heel = cork(M, (-0.045, 1.06), floor)
    home = M._m().inverted()
    with M.at(at, (-7, turn, 0), seat):
        home = home @ M._m()
    for s, x, wool in ((-1, -0.064, "#dd4526"), (1, 0.066, "#2f6cc0")):  # what would be her shoes are her knees: her legs go on, to the cork
        knee, end = home @ Vector((s * 0.063, 0.094, 0.515)), heel + Vector((x, 0.004, -0.030))
        M.tube([tuple(knee), tuple(knee.lerp(end, 0.68))], [0.036, 0.034], "white_gloss", seg=8, tint="#f4b82e")
        M.tube([tuple(knee.lerp(end, 0.64)), tuple(end)], [0.039, 0.037], "cloth", seg=8, tint=wool)
    with M.at(at, (0, turn, 0)):
        pegs.head(M, (0, 0.575 * seat, -0.055), tilt=20, r=0.146, hair="bun", tint="#c3bcb6")
        with M.at((0, 0.575 * seat, -0.055), (20, 0, 0)):  # her glasses
            for s in (-1, 1):
                M.tube([(s * 0.053 + 0.036 * math.cos(q), 0.010 + 0.034 * math.sin(q), 0.151) for q in np.linspace(0, 2 * math.pi, 11)], 0.0045, "brass", seg=4, caps=False)
            M.tube([(-0.018, 0.016, 0.152), (0, 0.022, 0.156), (0.018, 0.016, 0.152)], 0.0045, "brass", seg=4)
        page = (0.01, 0.37, 0.27)
        lies = Matrix.Translation(page) @ Matrix.Rotation(math.pi, 4, "Y") @ Matrix.Rotation(math.radians(-28), 4, "X")
        for s in (-1, 1):
            pegs.arm(M, (s * 0.128, 0.315, -0.02), tuple(lies @ Vector((-s * 0.108, -0.055, 0.013))), tint="#3aa79c", bend=(s * 0.185, 0.235, 0.12))
        book(M, page, (-28, 180, 0), 0.135, 0.185, 128, "#dd4526")
    lantern(M, LAMP)
    M.light("lamp", LAMP, watts=240, color="#ffab50", radius=0.03)
    M.light("lamp", (0.14, 0.52, -0.30), watts=170, color="#ff9b40", radius=0.18)  # what goes from cloth to cloth, until all of it glows
    M.anchor("tent", LAMP, r=0.5)


def rug(M, x0, x1, z0, z1):
    """Woven from worn-out shirts."""
    stripes = ("#f3e6c8", "#3f78bd", "#f3e6c8", "#f4b82e", "#e8d9b6", "#2a9d93", "#f3e6c8", "#ee8429", "#f3e6c8", "#3f78bd", "#f4b82e", "#f3e6c8")
    n = len(stripes)
    for i, c in enumerate(stripes):
        a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
        M.mesh([(a, 0.012, z0), (b, 0.012, z0), (b, 0.012, z1), (a, 0.012, z1), (a, -0.02, z1), (b, -0.02, z1)], [(3, 2, 1, 0), (4, 5, 2, 3)], "cloth", tint=c, grain="z")


def book(M, at, rot, w, h, open_, cover, fat=0.016):
    """An open book, read from its +z. Its spine is at `at`; open_ 180 is flat."""
    with M.at(at, rot):
        for s in (-1, 1):
            with M.at((0, 0, 0), (0, -s * (90 - open_ / 2), 0)):
                M.box((w, h, 0.009), (s * w / 2, 0, -0.0045), "cloth", bevel=0.003, tint=cover)
                M.box((w - 0.012, h - 0.016, fat), (s * (w - 0.012) / 2, 0, fat / 2), "plaster", bevel=0.003, tint="#f6eed8")
                for i in range(6):
                    M.box((w * (0.70 if i < 5 else 0.38), 0.0045, 0.0006), (s * w * (0.47 if i < 5 or s > 0 else 0.62), h * (0.31 - 0.12 * i), fat + 0.0006), "plaster", bevel=0, skip="lrbtk", tint="#8d867a")
                if s < 0:  # its title
                    M.box((w * 0.58, h * 0.20, 0.001), (-w * 0.52, h * 0.20, -0.0095), "plaster", bevel=0, skip="lrbtf", tint="#fff1d6")


def cork(M, at, floor):
    """Half a cork for a footstool, and two feet on it in odd socks. Comes back
    with the place of the heels."""
    x, z = at
    g = float(floor(x, z))
    high = 0.43
    limb(M, [(x, g - 0.03, z, 0.212), (x + 0.005, g + high * 0.5, z, 0.204), (x, g + high, z, 0.200)], step=0.055, seg=20, skin=("#cfa26e", "#cc9f6b", "#7a5234", "#dcb483"), rough=0.016, spots=0.20, seed=77, mat="plaster", cut="b")
    heel = Vector((x - 0.01, g + high + 0.035, z - 0.02))
    with M.part("tent_feet", origin=tuple(heel)):
        sock(M, heel + Vector((-0.064, 0, 0)), (-14, 8, 12), ("#dd4526", "#fff1d6"))
        sock(M, heel + Vector((0.066, 0, 0.01)), (-8, -4, -13), ("#2f6cc0", "#f4b82e"), toe=True)
    M.anchor("tent_feet", tuple(heel), axis=way(M, (0, 0, 1)), degrees=10)
    return heel


def sock(M, at, rot, wool, toe=False):
    """A foot, heel down and toes up, its sole toward us."""
    line = [(0, -0.020, -0.03), (0, 0.000, 0.000), (0, 0.045, 0.012), (0, 0.095, 0.006), (0, 0.140, 0.010), (0, 0.172, 0.006), (0, 0.190, 0.000)]
    fat = [0.030, 0.046, 0.043, 0.043, 0.050, 0.040, 0.010]
    C = curve([(*p, r) for p, r in zip(line, fat)], 15)
    with M.at(at, rot, (1.0, 1.0, 0.86)):
        V, T, F, seg = [], [], [], 12
        for i, c in enumerate(C):
            d = Vector(C[min(i + 1, 15), :3] - C[max(i - 1, 0), :3]).normalized()
            u = Vector((1, 0, 0))
            w = u.cross(d)
            shade = paint(wool[0] if i < 4 or i > 12 else wool[i // 2 % 2])
            for j in range(seg):
                q = j / seg * 2 * math.pi
                V.append(tuple(Vector(c[:3]) + (u * math.cos(q) + w * math.sin(q)) * float(c[3])))
                T.append(tuple(shade))
        for i in range(15):
            F += [(i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j) for j in range(seg)]
        F += [tuple(range(seg - 1, -1, -1)), tuple(15 * seg + j for j in range(seg))]
        M.mesh(V, F, "cloth", tint=T, smooth=True)
        if toe:  # which has come through
            M.ball(0.026, (-0.016, 0.190, 0.010), "skin", seg=10, rings=7)


def lantern(M, at):
    """It hangs on the string, over the book."""
    x, y, z = at
    up = ridge(z) - y - 0.01
    with M.at(at):
        M.lathe([(0, -0.088), (0.052, -0.088), (0.056, -0.080), (0.050, -0.066), (0.030, -0.062), (0, -0.062)], (0, 0, 0), "brass", seg=12)
        M.ball(0.040, (0, -0.012, 0), "bulb", seg=10, rings=8, squash=1.2)
        M.lathe([(0.046, 0.046), (0.050, 0.050), (0.026, 0.078), (0.012, 0.086), (0, 0.090)], (0, 0, 0), "brass", seg=12)
        for i in range(4):
            q = i * math.pi / 2 + 0.5
            M.tube([(0.047 * math.cos(q), -0.07, 0.047 * math.sin(q)), (0.050 * math.cos(q), -0.01, 0.050 * math.sin(q)), (0.043 * math.cos(q), 0.052, 0.043 * math.sin(q))], 0.0032, "brass", seg=4, caps=False)
        M.tube([(0, 0.088, 0), (-x * 0.5, up * 0.5, 0), (-x, up, 0)], 0.0038, "iron", seg=4)


def patch(M, net, flat, j, i, rows=5, cols=5, tint="#f4b82e"):
    """Where the napkin has a hole: a piece of another one, sewn on. It is dyed,
    and cut from between the blue, so that the light in the tent comes through."""
    n = -normals(net)  # outward
    g = (net + n * 0.007)[j : j + rows + 1, i : i + cols + 1]
    f = flat[j : j + rows + 1, i : i + cols + 1]
    k = 0.42 / max(np.ptp(f[..., 0]), np.ptp(f[..., 2]))  # all of it lies within the cream square of the pattern
    lay(M, g, f, "yard_check", tint=paint(tint), thick=0.003, tile=1 / k, shift=(0.54 - f[..., 0].min() * k, 0.04 - f[..., 2].min() * k))
    ring = [(0, q) for q in range(cols)] + [(q, cols) for q in range(rows)] + [(rows, cols - q) for q in range(cols)] + [(rows - q, 0) for q in range(rows)]
    mid = g.mean(axis=(0, 1))
    for (a, b), (c, d) in zip(ring, ring[1:] + ring[:1]):
        p = (g[a, b] + g[c, d]) / 2
        out = p - mid
        out = out / np.linalg.norm(out)
        m = n[j + a, i + b] * 0.006
        M.tube([tuple(p - out * 0.018 + m * 0.5), tuple(p - out * 0.002 + m * 1.5), tuple(p + out * 0.015 + m * 0.2)], 0.0044, "cloth", seg=4, tint="#dd4526")


def outside(M):
    """What she took off, put down and will come back for."""
    # the boots got wet in the tub: they dry upside down, on two sticks
    x, z = 8.17, 1.22
    for s, (dx, dz, turn, lean) in enumerate(((-0.13, 0.05, 78, 5), (0.13, -0.04, 97, -6))):
        a = Vector((x + dx, lawn(x + dx, z + dz), z + dz))
        b = a + Vector((math.sin(math.radians(-lean)) * 0.5, 0.51 + 0.04 * s, 0.02))
        limb(M, [(*(a - Vector((0, 0.05, 0))), 0.016), (*(a * 0.5 + b * 0.5 + Vector((0.008, 0, 0))), 0.014), (*b, 0.013)], step=0.06, seg=6, skin=HAZEL, seed=80 + s, cut="")
        with M.at(tuple(b), (180 - 4, turn, lean)):
            boot(M)
    # a thimble for a table; on it a wild strawberry, in slices
    x, z = 7.11, 1.42
    with M.at((x, lawn(x, z), z)):
        thimble(M)
        with M.at((0, 0.392, 0)):
            strawberry(M)
    # a book left face down, and the torch, on a stone
    x, z = 7.80, 1.46
    g = lawn(x, z)
    pebble(M, (x, g + 0.13, z), 0.27, "#b7b0a5", 90, squash=0.72)
    with M.at((x - 0.03, g + 0.305, z + 0.02), (0, 24, 0)):
        book(M, (0, 0.092, 0), (-90, 0, 90), 0.125, 0.18, 86, "#6fb7e2")
    with M.at((x + 0.13, g + 0.315, z + 0.05), (0, -38, 86)):
        M.lathe([(0, -0.08), (0.018, -0.08), (0.020, -0.07), (0.020, 0.035), (0.021, 0.036), (0.032, 0.062), (0.033, 0.080), (0.029, 0.082), (0.027, 0.076), (0, 0.072)], (0, 0, 0), "white_gloss", seg=12, tint=["#2f6cc0"] * 4 + ["#c9ccd0"] * 4 + ["#fff6da"] * 2)


def boot(M, tint="#f4b82e"):
    """A rubber boot, standing on its sole: its top is at y 0.27."""
    line = [(0, 0.262, -0.006, 0.046), (0, 0.190, -0.006, 0.041), (0, 0.105, -0.004, 0.037), (0, 0.054, 0.004, 0.039), (0, 0.037, 0.040, 0.035), (0, 0.032, 0.078, 0.034), (0, 0.029, 0.110, 0.024), (0, 0.028, 0.122, 0.006)]
    M.tube([p[:3] for p in line], [p[3] for p in line], "white_gloss", seg=9, tint=tint, smooth_path=2, caps=False)
    M.lathe([(0.049, 0.256), (0.049, 0.270)], (0, 0, -0.006), "white_gloss", seg=12, tint="#fff1d6")
    M.cyl(0.045, 0.004, (0, 0.264, -0.006), "black_gloss", seg=12)
    with M.at((0, 0.007, 0.040), (0, 0, 0), (1, 1, 1.95)):
        M.cyl(0.043, 0.015, (0, 0, 0), "white_gloss", seg=14, tint="#fff1d6", bevel=0.003)
    with M.at((0, -0.003, 0.040)):
        for i in range(5):
            M.box((0.068 - 0.016 * abs(i - 2) / 2, 0.006, 0.010), (0, 0, -0.052 + 0.026 * i), "white_gloss", bevel=0, tint="#d8c79c")


def thimble(M):
    """A life-size one, standing on its rim. It is pricked all over."""
    prof = [(0.168, 0.0), (0.176, 0.010), (0.170, 0.026), (0.158, 0.040)] + [(0.156 - 0.030 * t, 0.055 + 0.265 * t) for t in np.linspace(0, 1, 11)] + [(0.121, 0.348), (0.106, 0.372), (0.080, 0.384), (0, 0.388)]
    seg = 18
    V, T = [], []
    for i, (r, y) in enumerate(prof):
        for j in range(seg):
            q = (j + 0.5 * (i // 2 % 2)) / seg * 2 * math.pi
            hole = 4 <= i < 15 and i % 2 and j % 2 == 0
            k = 0.95 if hole else 1.0
            V.append((r * k * math.sin(q), y, r * k * math.cos(q)))
            T.append((0.34,) * 3 if hole else (1.05,) * 3)
    F = [(i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j) for i in range(len(prof) - 2) for j in range(seg)]
    top = len(prof) - 2
    M.mesh(V[: (top + 1) * seg] + [(0, prof[-1][1], 0)], F + [(top * seg + j, top * seg + (j + 1) % seg, (top + 1) * seg) for j in range(seg)], "tin", tint=T[: (top + 1) * seg] + [(1.1,) * 3], smooth=True)


def strawberry(M):
    """Wild, life size: one is supper for three. It is cut in slices, like a loaf."""
    M.lathe([(0, 0), (0.075, 0), (0.170, 0.016), (0.172, 0.020), (0.150, 0.018), (0.072, 0.007), (0, 0.007)], (0, 0, 0), "white_gloss", seg=18, tint=["#ffffff", "#ffffff", "#2f6cc0", "#2f6cc0", "#ffffff", "#ffffff", "#ffffff"])
    form = lambda t: 0.098 * math.sin(math.pi * min(1, t) ** 0.62) ** 0.62 if 0 < t < 1 else 0.0  # how thick it is, from the stalk to the tip
    flesh, core, skin_ = paint("#ef6a5a"), paint("#ffe3cf"), paint("#cf1f2c")
    with M.at((-0.07, 0.105, -0.005), (0, 14, 0)):  # what is left of it, on its side
        M.lathe([(0, 0)] + [(form(t), 0.215 * t) for t in np.linspace(0.05, 0.52, 8)] + [(form(0.52) * 0.93, 0.113), (form(0.52) * 0.5, 0.113), (0, 0.113)], (0, 0, 0), "white_gloss", seg=16, rot=(0, 0, -94),
                tint=[tuple(skin_)] * 9 + [tuple(flesh), tuple(core), tuple(core)])
        seeds = random.Random(4)
        for i in range(21):
            t, q = 0.07 + 0.43 * ((i + 0.5) / 21), i * 2.39996
            r = form(t) * 0.985
            if math.sin(q) + math.cos(q) < -0.3:
                continue  # under it, and behind
            M.ball(0.0085, (0.215 * t, r * math.cos(q), r * math.sin(q)), "white_gloss", seg=5, rings=3, tint="#f2c94c")
        for i in range(7):  # its green collar
            q = i / 7 * 2 * math.pi + seeds.uniform(-0.2, 0.2)
            c, d = math.cos(q), math.sin(q)
            M.mesh([(0.004, 0.012 * d, -0.012 * c), (0.020, 0.060 * c + 0.020 * d, 0.060 * d - 0.020 * c), (0.020, 0.060 * c - 0.020 * d, 0.060 * d + 0.020 * c), (-0.018, 0.115 * c, 0.115 * d), (0.004, -0.012 * d, 0.012 * c)],
                   [(0, 1, 2, 4), (1, 3, 2), (4, 2, 1, 0), (2, 3, 1)], "white_gloss", tint="#5d8a35", smooth=True)
        M.tube([(0, 0, 0), (-0.05, 0.02, 0), (-0.09, 0.055, 0.01)], 0.007, "white_gloss", seg=5, tint="#8a9a4a", smooth_path=2)
    for i, (x, z, lean, r) in enumerate(((0.065, 0.02, 62, 0.086), (0.098, 0.035, 68, 0.070), (0.128, 0.05, 74, 0.050))):  # and the slices, fallen over one another
        M.lathe([(0, -0.009), (r * 0.93, -0.009), (r, -0.003), (r, 0.004), (r * 0.93, 0.009), (r * 0.45, 0.009), (0, 0.009)], (x, 0.022 + r * math.cos(math.radians(lean)) * 0.55 + 0.012, z), "white_gloss", seg=12, rot=(0, 24, -(90 - lean)),
                tint=[tuple(core), tuple(flesh), tuple(skin_), tuple(skin_), tuple(flesh), tuple(core), tuple(core)])


# ---------------------------------------------------------------- the apple tree

EYE = np.array([0.6, 6.3, 45.8])  # where the front page is seen from
# the outline of a leaf: how far along it, and how wide it is there
OUTLINE = np.array([(0, 0), (0.015, 0.12), (0.05, 0.36), (0.10, 0.60), (0.18, 0.83), (0.28, 0.96), (0.38, 1.0), (0.50, 0.97), (0.62, 0.86), (0.74, 0.67), (0.84, 0.45), (0.91, 0.26), (0.96, 0.12), (1, 0)])


def blade(r, long, wide, veins=8, half=3, bend=0.6, fold=0.25, twist=0.0, wave=0.05, bitten=False):
    """One leaf of an apple tree, its stalk at 0, pointing along z, its upper
    side up. Its rows run along its veins: on a vein the leaf lies a little
    lower, between two it swells. Comes back as points, faces, and for each
    point how far along it is, how far from the middle, whether on a vein."""
    fine, k = half == 3, long / 1.3
    side = [0.09, 0.52, 1.0] if fine else [0.45, 1.0]
    rows = np.array([(i + q) / veins for i in range(veins) for q in ((0.0, 0.16, 0.80) if fine else (0.0, 0.5))] + [1.0])
    m = len(rows) - 1
    T, S = np.meshgrid(rows, np.array([-q for q in side[::-1]] + [0.0] + side), indexing="ij")
    A = np.abs(S)
    t = T + 0.20 * np.sin(np.pi * T) ** 0.8 * (1 - 0.35 * T) * A**1.15
    x = S * wide / 2 * np.interp(t, OUTLINE[:, 0], OUTLINE[:, 1])
    vein = np.broadcast_to((np.arange(m + 1) % (3 if fine else 2) == 0)[:, None], T.shape).astype(float)
    y = fold * np.abs(x) ** 1.1 + (0.014 - 0.026 * vein) * np.sin(np.pi * np.clip(A, 0, 0.94)) ** 0.6 * k
    y += wave * A**2 * np.sin(t * 2 * np.pi * 2.3 + r.uniform(0, 6) + S * 1.1) * np.sin(np.pi * np.clip(t, 0, 1)) ** 0.5
    # the line down its middle, drooping more and more
    q = np.linspace(0, 1, 41)
    th = bend * (q**1.25)
    down, along = -np.concatenate([[0], np.cumsum(np.sin((th[1:] + th[:-1]) / 2))]) / 40 * long, np.concatenate([[0], np.cumsum(np.cos((th[1:] + th[:-1]) / 2))]) / 40 * long

    def put(t, x, y):
        a, w = np.interp(t, q, th), twist * t
        u = np.stack([np.cos(w), np.sin(w) * np.cos(a), np.sin(w) * np.sin(a)], -1)
        n = np.stack([-np.sin(w), np.cos(w) * np.cos(a), np.cos(w) * np.sin(a)], -1)
        return np.stack([np.zeros_like(t), np.interp(t, q, down), np.interp(t, q, along)], -1) + u * x[..., None] + n * y[..., None]

    V = put(t, x, y)
    c = 2 * half + 1
    gone = set()
    if bitten:  # somebody has been here before us
        side, i = r.choice((0, 2 * half - 1)), r.randrange(m // 3, m * 3 // 4)
        gone = {(i + q, side) for q in range(4)} | {(i + q, 1 if side == 0 else side - 1) for q in (1, 2)}
    F = [((i * c + j), ((i + 1) * c + j), ((i + 1) * c + j + 1), (i * c + j + 1)) for i in range(m) for j in range(2 * half) if (i, j) not in gone]
    P_, a, b, v = V.reshape(-1, 3), t.ravel(), A.ravel(), vein.ravel()
    extra = []
    for j, i2 in ((0, 1), (2 * half, 2 * half - 1)):  # its teeth point forward
        for i in range(1, m - 1):
            if (i, 0 if j == 0 else 2 * half - 1) in gone or (fine and i % 3 == 0):
                continue
            p, q_ = V[i, j], V[i + 1, j]
            out = V[i, j] - V[i, i2]
            out = out / (np.linalg.norm(out) + 1e-9)
            extra.append(p + (q_ - p) * 0.80 + out * 0.030 * k)
            o = len(P_) + len(extra) - 1
            F.append((i * c + j, o, (i + 1) * c + j) if j == 0 else ((i + 1) * c + j, o, i * c + j))
            a, b, v = np.append(a, t[i, j]), np.append(b, 1.06), np.append(v, 0.5)
    return np.vstack([P_, np.array(extra)]), F, a, b, v


GREENS = (("#3c7020", "#649630"), ("#366820", "#5b8b2c"), ("#467c24", "#72a036"), ("#315f1e", "#528128"))


class Crown:
    """The leaves of a branch. Each looks for a place of its own: clear of the
    wood, the fruit, the ropes and the others, and turned so that one sees it."""

    def __init__(self, M, seed):
        self.M, self.r = M, random.Random(seed)
        self.wood, self.fruit, self.held, self.mids = [], [], np.zeros((0, 3)), []

    def free(self, V, a):
        if (V[:, 0] < 8.85).any() or ((V[:, 0] < 10.0) & (V[:, 1] < 10.05)).any():
            return False  # the middle of the picture is the house's
        if ((np.abs(V[:, 0] - 11.45) < 0.40) & (V[:, 1] < 11.5) & (np.abs(V[:, 2] - 0.3) < 0.5)).any():
            return False  # the swing hangs here
        for c, rad in self.fruit:
            if (np.linalg.norm(V - c, axis=1) < rad * 1.05).any():
                return False
        far = V[a > 0.12]
        for C in self.wood:
            d = np.linalg.norm(far[:, None] - C[None, :, :3], axis=2)
            if (d < C[None, :, 3] + 0.02).any():
                return False
        if len(self.held):
            d = np.linalg.norm(far[:, None] - self.held[None], axis=2)
            if (d < 0.085).any():
                return False
        return True

    def leaf(self, p, out, size=1.0, fine=True, young=False, tries=40):
        r, best = self.r, None
        p, out = np.asarray(p, float), np.asarray(out, float)
        out = out / np.linalg.norm(out)
        for _ in range(tries):
            d = out * r.uniform(0.5, 1.1) + np.array([r.gauss(0, 0.75), r.gauss(-0.30, 0.55), r.gauss(0, 0.40)])
            d /= np.linalg.norm(d)
            m = np.array([r.gauss(0, 0.35), 0.45 + r.gauss(0, 0.25), (1 if r.random() < 0.62 else -1) * r.uniform(0.45, 1.1)])
            n = m - d * (m @ d)
            if np.linalg.norm(n) < 0.2:
                continue
            n /= np.linalg.norm(n)
            long = 1.34 * size * r.uniform(0.88, 1.12)
            V, F, a, b, v = blade(r, long, long * r.uniform(0.58, 0.66), veins=8 if fine else 5, half=3 if fine else 2, bend=r.uniform(0.15, 1.0), fold=r.uniform(0.10, 0.42), twist=r.uniform(-0.5, 0.5), wave=r.uniform(0.02, 0.07), bitten=fine and r.random() < 0.12)
            stalk = r.uniform(0.34, 0.52) * size
            base = p + out * stalk * 0.35 + d * stalk * 0.65
            W = base + V[:, [0]] * np.cross(n, d) + V[:, [1]] * n + V[:, [2]] * d
            if not self.free(W, a):
                continue
            mid = W[a > 0.3].mean(axis=0)
            look = (EYE - mid) / np.linalg.norm(EYE - mid)
            room = min([np.hypot(*(mid - q)[:2]) for q in self.mids] or [1.0])
            good = abs(n @ look) + 0.9 * min(room, 0.9) + r.uniform(0, 0.25)
            for c, rad in self.fruit:  # and it leaves the fruit in sight
                good -= 16 * ((W[:, 2] > c[2]) & (np.hypot(W[:, 0] - c[0], W[:, 1] - c[1]) < rad)).mean()
            if best is None or good > best[0]:
                best = (good, W, F, a, b, v, n, d, base, stalk, mid)
        if best is None or best[0] < -2:  # better none than one right before the fruit
            return False
        _, W, F, a, b, v, n, d, base, stalk, mid = best
        self.held = np.vstack([self.held, W[a > 0.12]])
        self.mids.append(mid)
        self.M.mesh([tuple(q) for q in W], F, "leaf", tint=self.colour(W, F, a, b, v, young), smooth=True, jitter=False)
        q0 = p
        pts = [tuple(q0), tuple(q0 + out * stalk * 0.38 + d * stalk * 0.06), tuple(base - d * stalk * 0.12), tuple(base + d * 0.05)]
        self.M.tube(pts, [0.024 * size, 0.017 * size, 0.016 * size, 0.012 * size], "leaf", seg=4, tint="#9a9f4e" if not young else "#b0a257", caps=False)
        return True

    def colour(self, W, F, a, b, v, young):
        r = self.r
        # which side does one see? the upper one is darker
        n = np.zeros_like(W)
        for f in F:
            k = np.cross(W[f[1]] - W[f[0]], W[f[2]] - W[f[0]])
            for i in f:
                n[i] += k
        n /= np.linalg.norm(n, axis=1)[:, None] + 1e-9
        look = EYE - W
        up = np.clip(0.5 + (n * look).sum(1) / np.linalg.norm(look, axis=1) * 4, 0, 1)[:, None]
        g0, g1 = r.choice(GREENS)
        if young:
            g0, g1 = "#587f27", "#7c9e38"
        own = r.uniform(0.66, 0.84)
        blot = waves(r.randrange(999), 0.5)(W)
        k = np.clip(0.30 + 0.35 * b + 0.25 * blot, 0, 1)[:, None]
        top = paint(g0) * (1 - k) + paint(g1) * k
        rib = np.clip(np.where(b < 0.01, 0.80, v * 0.44 * (1 - 0.5 * b)), 0, 1)[:, None]
        top = top * (1 - rib) + paint("#a9bd62") * rib
        under = paint("#62873b") * (1 - 0.15 * blot[:, None]) * (1 - rib) + paint("#adbd7c") * rib
        t = (top * up + under * (1 - up)) * own
        if r.random() < 0.22:  # a dry tip
            dry = np.clip((a - 0.86 - 0.05 * blot) * 9, 0, 1)[:, None] * 0.85
            t = t * (1 - dry) + paint("#8a5a2c") * dry
        return [tuple(c) for c in np.clip(t, 0, 1)]


APPLE = [(0.0, -0.74), (0.05, -0.75), (0.12, -0.80), (0.21, -0.855), (0.34, -0.872), (0.51, -0.825), (0.72, -0.69), (0.89, -0.47), (0.98, -0.19), (1.0, 0.10), (0.935, 0.39), (0.80, 0.64), (0.62, 0.80), (0.43, 0.865), (0.28, 0.84), (0.155, 0.75), (0.07, 0.65), (0.0, 0.61)]


def apple_skin(seg, rings, seed, lumps=0.012):
    """The points of an apple one metre in radius, row by row from its eye up to
    its stalk, with where each lies on the picture of its skin (half of it)."""
    line = curve([(x, y, 0) for x, y in APPLE], rings)
    line[0, 0] = line[-1, 0] = 0
    q = np.arange(seg + 1) / seg * 2 * np.pi
    X = np.stack([line[:, [0]] * np.sin(q), np.broadcast_to(line[:, [1]], (rings + 1, seg + 1)), line[:, [0]] * np.cos(q)], -1)
    low = np.clip(-line[:, 1] - 0.15, 0, 1)[:, None]
    X[..., 1] += 0.04 * low * np.cos(5 * q)[None] * np.sin(np.pi * np.clip(line[:, [0]] * 1.1, 0, 1))  # five bumps round the eye
    k = 1 + lumps * waves(seed, 1.6)(X)
    X[..., [0, 2]] *= k[..., None]
    return X, np.broadcast_to(q / (2 * np.pi), (rings + 1, seg + 1)), np.broadcast_to((np.arange(rings + 1) / rings)[:, None], (rings + 1, seg + 1))


def young_apple(M, at, r, lean, seed, seg, rings):
    """A green one, no larger than a walnut, with a blush where the sun has been."""
    X, u, v = apple_skin(seg, rings, seed)
    r_ = random.Random(seed)
    turn = r_.uniform(195, 265)  # the blush is half way round its skin: this brings it to the right, where the sun is, and toward us
    tint = np.array([0.90, 0.90, 0.72]) * r_.uniform(0.92, 1.0) * (1 - 0.35 * np.exp(-((v[..., None] - 1.0) / 0.10) ** 2))
    w = seg + 1
    F = [(i * w + j, i * w + j + 1, (i + 1) * w + j + 1, (i + 1) * w + j) for i in range(rings) for j in range(seg)]
    U = [[(float(u.flat[q]), 0.012 + float(v.flat[q]) * 0.476) for q in f] for f in F]
    with M.at(at, (lean[0], turn, lean[1]), r):
        M.mesh([tuple(p) for p in X.reshape(-1, 3)], F, "yard_apple", uvs=U, tint=[tuple(c) for c in tint.reshape(-1, 3)], smooth=True, jitter=False)
        for i in range(5):  # what is left of the flower
            q = i / 5 * 2 * math.pi
            c, d = math.cos(q), math.sin(q)
            M.mesh([(0.07 * c - 0.05 * d, -0.79, 0.07 * d + 0.05 * c), (0.07 * c + 0.05 * d, -0.79, 0.07 * d - 0.05 * c), (0.17 * c, -0.98, 0.17 * d)], [(0, 1, 2), (2, 1, 0)], "cloth", tint="#6b5638")


def branch(M):
    """An old apple tree reaches in over the yard. This is the end of one bough."""
    crown = Crown(M, 5)
    grey = ("#a39b8b", "#736c61", "#d6cdb6", "#dcc9a2")
    patch_ = waves(70, 0.9)
    gold = waves(71, 0.5)

    def lichen(p, out, t):
        k = np.clip((patch_(p) - 0.15) * 2.2, 0, 1) * np.clip(out[:, 1] * 0.8 + 0.5, 0, 1)
        t = t * (1 - 0.75 * k[:, None]) + paint("#c3caa4") * 0.75 * k[:, None]
        g = np.clip((gold(p) - 0.55) * 4, 0, 1) * np.clip(out[:, 1] + 0.2, 0, 1)
        return t * (1 - 0.8 * g[:, None]) + paint("#c9a63a") * 0.8 * g[:, None]

    line = curve([(16.5, 13.26, -1.03, 0.175), (15.2, 12.78, -0.80, 0.165), (14.1, 12.34, -0.60, 0.155), (13.2, 12.14, -0.36, 0.148), (12.35, 11.86, -0.10, 0.142), (11.75, 11.73, 0.16, 0.128), (11.15, 11.56, 0.32, 0.118), (10.6, 11.43, 0.46, 0.104), (10.12, 11.41, 0.56, 0.088), (9.72, 11.30, 0.63, 0.070), (9.48, 11.33, 0.66, 0.058)], 80)

    def bough(a, b, knots, **how):
        """A stretch of it, from x = a to b. knots: at which x, which way round, how much."""
        q = line[(line[:, 0] <= a) & (line[:, 0] >= b)]
        share = lambda x: float(np.interp(-x, -q[:, 0], np.linspace(0, 1, len(q))))
        C = limb(M, q, skin=grey, rough=0.07, spots=0.09, seed=33, moss=lichen, knots=[(share(x), round_, big) for x, round_, big in knots], **how)
        crown.wood.append(C)
        return C

    main = bough(13.4, 9.4, ((12.43, 60, 0.35), (11.37, 250, 0.35), (10.66, 200, 0.35), (10.02, 240, 0.35)), step=0.085, seg=14, pores=85)
    thick = bough(16.5, 13.2, ((15.3, 120, 0.3), (13.87, 250, 0.32)), step=0.17, seg=10, pores=20, cut="")  # from here on one seldom sees it
    on = lambda x: min((*main, *thick), key=lambda c: abs(c[0] - x))

    def spur(x, way_, long, seed, r=0.046):
        """A short gnarled side shoot: here the fruit sits, year after year."""
        c = on(x)
        d = np.asarray(way_, float)
        d /= np.linalg.norm(d)
        a = c[:3] + d * c[3] * 0.6
        side = np.cross(d, (0.3, 0.2, 1.0))
        pts = [(*a, r * 1.25), (*(a + d * long * 0.45 + side * 0.03), r), (*(a + d * long * 0.8 - side * 0.02), r * 1.12), (*(a + d * long), r * 0.95), (*(a + d * (long + 0.05)), r * 0.35)]
        C = limb(M, pts, step=0.042, seg=9, skin=grey, rough=0.13, spots=0.16, seed=seed, knots=((0.35, 30, 0.3), (0.62, 200, 0.35), (0.86, 90, 0.3)))
        crown.wood.append(C)
        return a + d * long, d

    def shoot(pts, seed):
        C = limb(M, pts, step=0.07, seg=8, pores=26, skin=("#a98e6c", "#85694f", "#d6c8a6", "#dcc9a2"), rough=0.05, spots=0.13, seed=seed, knots=tuple(((i + 0.5) / 7, i * 137 % 360, 0.35) for i in range(7)))
        crown.wood.append(C)
        return C

    def fruit(p, c, r, seed, fine=True):
        """Hangs by its stalk from p, on the wood. c: its middle."""
        p, c = Vector(p), Vector(c)
        side = Vector((c.x - p.x, 0, c.z - p.z))
        lean = (Vector((0, -1, 0)) + side * 0.3).normalized()
        end = c - lean * r * 0.60
        drop = Vector((0, end.y - p.y, 0))
        young_apple(M, tuple(c), r, (math.degrees(math.atan2(-side.z * 0.3, 1)), math.degrees(math.atan2(side.x * 0.3, 1))), seed, *((17, 11) if fine else (13, 9)))
        M.tube([tuple(p - side * 0.06), tuple(p + side * 0.50 + drop * 0.20), tuple(p + side * 0.88 + drop * 0.58), tuple(end + lean * 0.05)], [0.028, 0.019, 0.019, 0.026], "white_gloss", seg=6, tint="#8d8a45", smooth_path=3)
        crown.fruit.append((np.array(c), r))

    # the wood first, then the fruit, and the leaves where there is room
    a1, d1 = spur(10.02, (-0.25, -1.0, 0.45), 0.17, 51)
    b1, e1 = spur(10.58, (0.15, -1.0, 0.55), 0.20, 52)
    c1, f1 = spur(10.92, (-0.25, 1.0, 0.25), 0.16, 53)
    up = shoot([(11.00, 11.56, 0.36, 0.050), (10.88, 11.80, 0.62, 0.043), (10.56, 11.97, 0.92, 0.035), (10.16, 11.98, 1.14, 0.026), (9.80, 11.88, 1.26, 0.016)], 54)
    low = shoot([(12.18, 11.82, -0.02, 0.062), (12.40, 11.56, 0.26, 0.054), (12.66, 11.10, 0.44, 0.047), (12.78, 10.55, 0.50, 0.040), (12.74, 10.12, 0.52, 0.030), (12.70, 9.92, 0.51, 0.022)], 55)
    far = shoot([(13.35, 12.12, -0.34, 0.064), (13.70, 11.75, -0.05, 0.056), (13.98, 11.20, 0.12, 0.048), (14.06, 10.60, 0.16, 0.040), (14.00, 10.05, 0.14, 0.028), (13.9, 9.75, 0.10, 0.018)], 56)
    g1, h1 = spur(12.95, (-0.2, 1.0, 0.5), 0.18, 57)
    g2, h2 = spur(14.55, (0.1, -1.0, 0.5), 0.22, 58)
    g3, h3 = spur(15.5, (-0.1, -0.8, 0.8), 0.22, 59)
    at = lambda C, y: C[int(np.argmin(abs(C[:, 1] - y))), :3]
    fruit(a1, (9.71, 10.73, 0.74), 0.37, 3)  # three that touch, and no more
    fruit(b1, (10.42, 10.34, 0.86), 0.44, 4)
    fruit((10.88, 11.41, 0.47), (10.98, 10.92, 0.80), 0.35, 5)
    fruit(at(low, 10.9), (12.60, 10.40, 0.98), 0.42, 6)
    fruit(at(low, 10.0), (12.54, 9.31, 0.58), 0.38, 7)
    fruit(at(far, 10.5), (13.84, 10.05, 0.68), 0.42, 8, fine=False)
    fruit(g2, (14.63, 11.63, -0.43), 0.40, 9, fine=False)
    for p, d, n in ((main[-1, :3], (-1, 0.15, 0.1), 5), (a1, d1, 4), (b1, e1, 4), (c1, f1, 4)):
        for i in range(n):
            crown.leaf(p, d, size=crown.r.uniform(0.85, 1.05))
    for C, n, fine in ((up, 7, True), (low, 11, True), (far, 9, False)):
        for i in range(n):
            k = 2 + int((len(C) - 3) * (i + 0.6) / n)
            d = C[min(k + 1, len(C) - 1), :3] - C[k - 1, :3]
            q = i * 2.4
            out = np.array([math.cos(q), 0.0, math.sin(q)]) + d / np.linalg.norm(d) * 0.5
            crown.leaf(C[k, :3], out, size=0.96 - 0.25 * (i / n) ** 2, fine=fine or C[k, 0] < 13.95, young=i > n - 3)
    for p, d, n in ((g1, h1, 4), (g2, h2, 4), (g3, h3, 4)):
        for i in range(n):
            crown.leaf(p, d, size=crown.r.uniform(0.85, 1.05), fine=False)
    swing(M, main)


SWING = (11.45, 0.33)
SEAT = 1.48  # how high one sits


def swing(M, wood):
    """Two long ropes, a broken lolly stick for a seat, and somebody on it who is
    nearly flying. wood: the bough, point by point."""
    on = lambda x: wood[int(np.argmin(abs(wood[:, 0] - x)))]
    x, z = SWING
    hemp = "#d6bd8c"
    ties = []
    for q in (-0.21, 0.21):
        c = on(x + q)
        k = int(np.argmin(abs(wood[:, 0] - x - q)))
        d = wood[k + 1, :3] - wood[k - 1, :3]
        wound(M, tuple(c[:3]), c[3] * 1.04, 3, axis=tuple(d), thick=0.018, tint=hemp, gap=1.8)
        M.tube([tuple(c[:3] + np.array([0.02, -c[3] - 0.02, 0.05])), tuple(c[:3] + np.array([0.05, -c[3] - 0.10, 0.07])), tuple(c[:3] + np.array([0.045, -c[3] - 0.24, 0.06]))], [0.017, 0.015, 0.019], "cloth", seg=5, tint=hemp, smooth_path=2)
        ties.append(Vector(c[:3]) - Vector((0, c[3] + 0.012, 0)))
    top = on(x)[:3]
    turn = -50
    a = math.radians(turn)
    with M.part("swing", origin=tuple(top)):
        seat = Vector((x, SEAT, z))
        ends = [seat + Vector((q * math.cos(a), 0, -q * math.sin(a))) for q in (-0.25, 0.25)]
        for t, e in zip(ties, ends):
            M.tube([tuple(t), tuple(t.lerp(e, 0.5)), tuple(e + Vector((0, -0.03, 0)))], 0.0165, "cloth", seg=5, tint=hemp)
            M.ball(0.034, tuple(t - Vector((0, 0.015, 0))), "cloth", seg=8, rings=6, tint=hemp)
            M.ball(0.032, tuple(e - Vector((0, 0.045, 0))), "cloth", seg=8, rings=6, tint=hemp)
            M.tube([tuple(e - Vector((0, 0.06, 0))), tuple(e - Vector((0.008, 0.13, 0.004)))], [0.014, 0.022], "cloth", seg=5, tint=hemp)
        with M.at(tuple(seat), (0, turn, 0)):
            n = 14  # its one end is round, the other broke off
            edge = [(-0.20 - 0.11 * math.sin(math.pi * i / n), 0.095 * math.cos(math.pi * i / n)) for i in range(n + 1)] + [(0.30, -0.095), (0.325, -0.05), (0.298, -0.02), (0.335, 0.02), (0.305, 0.06), (0.318, 0.095)]
            m = len(edge)
            M.mesh([(u, h, w) for h in (-0.016, 0.016) for u, w in edge], [tuple(range(m, 2 * m)), tuple(range(m - 1, -1, -1))] + [(i, (i + 1) % m, m + (i + 1) % m, m + i) for i in range(m)], "pine", tint="#f6e2ba", grain="x")
            flyer(M)
    M.anchor("swing", tuple(top), length=round(top[1] - SEAT, 2), toward=[round(math.sin(a), 3), 0, round(math.cos(a), 3)], reach=0.045)


def flyer(M):
    """She leans back as far as she dares, and her plaits lag behind."""
    k = 0.74
    with M.at((0, 0.016, -0.01), (-13, 0, 0)):
        pegs.sitting(M, (0, 0, 0), scale=k, body=("#f0603f", "#fff1d6", "#f4b82e"), knees=52, shoes="#f0c9a0", apart=0.06)
        top = 0.585 * k
        pegs.head(M, (0, top + 0.012, 0.005), tilt=-6, turn=6, r=0.128, hair="bowl", tint="#f2cf7a")
        for s in (-1, 1):
            line = [Vector((s * 0.112, top - 0.01, -0.045)), Vector((s * 0.150, top + 0.005, -0.105)), Vector((s * 0.172, top + 0.045, -0.165)), Vector((s * 0.180, top + 0.10, -0.215)), Vector((s * 0.176, top + 0.16, -0.25))]
            for i, p in enumerate(curve(line, 6)):
                M.ball(0.035 - 0.0018 * i, tuple(p), "white_gloss", seg=7, rings=5, tint="#f2cf7a" if i % 2 else "#e9c266")
            M.ball(0.020, tuple(line[-1] + Vector((0, 0.022, -0.016))), "cloth", seg=7, rings=5, tint="#2f6cc0")
            M.tube([tuple(line[-1] + Vector((0, 0.03, -0.02))), tuple(line[-1] + Vector((s * 0.008, 0.085, -0.045)))], [0.016, 0.030], "white_gloss", seg=6, tint="#f2cf7a")
            pegs.arm(M, (s * 0.096, 0.245, 0.0), (s * 0.246, 0.335, 0.075), r=0.018, tint="#f0603f", bend=(s * 0.185, 0.205, 0.055))
        # her skirt is full of wind
        seg, V, T = 20, [], []
        for i, (r, y) in enumerate(((0.108, 0.085), (0.140, 0.050), (0.178, 0.022), (0.200, 0.012))):
            for j in range(seg):
                q = j / seg * 2 * math.pi
                f = 1 + 0.05 * i * math.sin(5 * q + 0.6)
                V.append((r * f * math.sin(q), y + 0.004 * i * math.sin(5 * q), r * f * math.cos(q) * (1.0 if math.cos(q) < 0 else 1.12)))
                T.append(tuple(paint("#fff1d6" if i == 3 else "#f4b82e")))
        F = [(i * seg + j, (i + 1) * seg + j, (i + 1) * seg + (j + 1) % seg, i * seg + (j + 1) % seg) for i in range(3) for j in range(seg)]
        M.mesh(V, F, "cloth", tint=T, smooth=True)
        M.mesh([(x, y - 0.006, z) for x, y, z in V], [(a, d, c, b) for a, b, c, d in F], "cloth", tint=T, smooth=True)


# ---------------------------------------------------------------- the soapbox car

CAR = (10.04, 0.64)  # the middle of its run: in front of it sits the hare
CAR_TURN = -64.0  # it is on its way to the left, and a little toward us
RUN = 0.33  # how far it may roll, each way
AXLES, REEL = (0.48, -0.62), 0.32  # the axles, before and behind its middle; how large the wheels are
HANDS = (-0.115, 0.655, 0.262), (0.115, 0.655, 0.262)  # where he holds the steering string


def car(M):
    """A plank, half a crate and four cotton reels. It came down the ruler, and
    the finish is at the handkerchief."""
    x, z = CAR
    a = math.radians(CAR_TURN)
    ahead = Vector((math.sin(a), 0, math.cos(a)))
    ends = [Vector((x, 0, z)) + ahead * (RUN * s) for s in (-1, 1)]
    path = [[round(e.x, 3), round(lawn(e.x, e.z), 3), round(e.z, 3)] for e in ends]
    with M.at((x, lawn(x, z), z), (0, CAR_TURN, 0)):
        with M.part("car", origin=(0, 0, 0), moves=True):
            body(M)
            driver(M)
        M.anchor("car", (0, 0, 0), path=path)
        for name, zz, paint_ in (("car_wheel_a", AXLES[0], ("#dd4526", "#f4b82e")), ("car_wheel_b", AXLES[1], ("#2a9d93", "#2f6cc0"))):
            with M.part(name, origin=(0, REEL, zz), moves=True):
                axle(M, zz, paint_, name == "car_wheel_b")
            M.anchor(name, (0, REEL, zz), axis=way(M, (1, 0, 0)), r=REEL)
    ramp(M)
    finish(M)


def turned(M, prof, at, tint, seg=16):
    """Turned from a block, its axis along x: the grain runs straight through it."""
    x, y, z = at
    V = [(x + h, y + r * math.cos(j / seg * 2 * math.pi), z + r * math.sin(j / seg * 2 * math.pi)) for r, h in prof for j in range(seg)]
    F = [(i * seg + (j + 1) % seg, i * seg + j, (i + 1) * seg + j, (i + 1) * seg + (j + 1) % seg) for i in range(len(prof) - 1) for j in range(seg)]
    M.mesh(V, F, "pine", tint=[tuple(paint(t)) for t in tint for _ in range(seg)], smooth=True, grain="y")


def reel(M, at, side, thread):
    """A wooden cotton reel, lying on its side, with some of its thread left."""
    r, w = REEL, 0.135
    wood = [(0.030, w), (r * 0.91, w), (r * 0.985, w - 0.008), (r, w - 0.020), (r, w - 0.034), (r * 0.975, w - 0.044), (r * 0.80, w - 0.060), (r * 0.66, w - 0.076)]
    pale = ["#f1d8a8", "#f4ddb0", "#d9b47c", "#f1d8a8", "#f1d8a8", "#d9b47c", "#e9cb98", "#d9b47c"]
    turned(M, wood, at, pale)
    turned(M, [(q, -h) for q, h in wood[::-1]], at, pale[::-1])
    M.lathe([(r * 0.74, 0.064 - w), (r * 0.82, 0.074 - w), (r * 0.80, -0.022), (r * 0.835, 0.004), (r * 0.80, 0.030), (r * 0.815, w - 0.074), (r * 0.74, w - 0.064)], at, "cloth", seg=16, rot=(0, 0, 90), tint=thread)
    x, y, z = at
    for a, b, t in ((0, 290, thread), (290, 70, "#f6ecd2")):  # its paper label: one sees on it how the wheel turns
        M.lathe([(r * 0.52, 0), (0.032, 0)], (x + side * (w + 0.0015), y, z), "plaster", seg=13 if b > 90 else 4, rot=(0, a, -90 * side), tint=t, arc=b)


def axle(M, z, threads, blue):
    """A pencil through two reels."""
    paint_ = "#6fb7e2" if blue else "#f4b82e"
    for s, c in zip((1, -1), threads):
        reel(M, (s * 0.40, REEL, z), s, c)
    M.cyl(0.033, 1.06, (0, REEL, z), "white_gloss", seg=6, rot=(0, 0, 90), tint=paint_)
    M.lathe([(0.033, 0), (0.009, 0.085), (0.0, 0.11)], (0.53, REEL, z), "pine", seg=6, rot=(0, 0, -90), tint=["#f6dfb6", "#f0d09c", "#3a3a3d"])
    M.lathe([(0.034, 0), (0.035, 0.03), (0.034, 0.034), (0.030, 0.034), (0.028, 0.065), (0, 0.068)], (-0.53, REEL, z), "white_gloss", seg=10, rot=(0, 0, 90), tint=["#c9ccd0", "#c9ccd0", "#c9ccd0", "#e88f86", "#e88f86", "#e88f86"])


def body(M):
    deck = REEL + 0.072
    M.box((0.36, 0.055, 1.56), (0, deck, -0.02), "pine", bevel=0.008, tint="#e8c48e", vary=0.02)
    M.lathe([(0, 0), (0.036, 0), (0.030, 0.018), (0, 0.024)], (0, deck + 0.027, AXLES[0]), "iron", seg=8, tint="#a9abb0")  # the bolt it steers by
    for z in AXLES:
        M.box((0.46, 0.070, 0.085), (0, REEL + 0.012, z), "raw_timber", bevel=0.006, tint="#d9b98a")
    # half a crate, slat by slat
    w, h, d, z0, y0 = 0.47, 0.245, 0.60, -0.25, deck + 0.028
    for s in (-1, 1):
        for zz in (z0 - d / 2 + 0.022, z0 + d / 2 - 0.022):
            M.box((0.036, h, 0.040), (s * (w / 2 - 0.03), y0 + h / 2, zz), "pine", bevel=0.004, tint="#dcb67e")
        for i, t in enumerate(("#e9c48a", "#f0d09c")):
            M.box((0.017, 0.100, d), (s * (w / 2 - 0.004), y0 + 0.058 + i * 0.118, z0), "pine", bevel=0.003, tint=t, grain="z")
    for i, t in enumerate(("#f0d09c", "#e2bb80")):
        M.box((w, 0.100, 0.017), (0, y0 + 0.058 + i * 0.118, z0 - d / 2 + 0.002), "pine", bevel=0.003, tint=t, grain="x")
    # the number, painted by whoever could reach
    for s in (-1, 1):
        with M.at((s * (w / 2 + 0.006), y0 + 0.128, z0 + 0.10), (0, s * 90, 0)):
            M.lathe([(0.124, 0), (0.118, 0.0045), (0.0, 0.0045)], (0, 0, 0), "white_gloss", seg=20, rot=(90, 0, 0), tint="#fff6df")
            with M.at((0, 0, 0.0065)):
                write(M, "7", 0.155, 0.0105, "#c8331d")
    # a tin for a lamp, tied on
    with M.at((0, deck + 0.125, 0.62), (4, 0, 0)):
        M.lathe([(0, -0.10), (0.082, -0.10), (0.088, -0.096), (0.088, -0.086), (0.083, -0.080), (0.083, -0.030), (0.086, -0.022), (0.083, -0.014), (0.083, 0.010), (0.086, 0.018), (0.083, 0.026), (0.083, 0.080), (0.090, 0.090), (0.086, 0.094), (0.078, 0.088), (0.076, -0.06), (0, -0.06)], (0, 0, 0), "tin", seg=18, rot=(90, 0, 0), tint=["#ffffff"] * 15 + ["#ffd48a"] * 2)
        M.ball(0.040, (0, 0, 0.030), "bulb", seg=10, rings=7)
        M.lathe([(0.026, -0.060), (0.026, -0.020), (0.032, 0.008)], (0, 0, 0), "brass", seg=9, rot=(90, 0, 0))
        M.light("lamp", (0, 0, 0.13), watts=7, color="#ffbf75", radius=0.05)
        M.light("lamp", (0, 0.24, -0.20), watts=3, color="#ffbf75", radius=0.06)  # and what the grass ahead gives back: one sees who is driving
        M.lathe([(0.0845, -0.065), (0.0845, 0.065)], (0, 0, 0), "plaster", seg=18, rot=(90, 0, 0), tint="#f4b82e", arc=210)
        for zz in (-0.05, 0.045):
            M.tube([(0.088 * math.sin(q), 0.088 * math.cos(q) - 0.004, zz) for q in np.linspace(-2.2, 2.2, 11)] + [(0.05, -0.105, zz), (-0.05, -0.105, zz), (0.088 * math.sin(-2.2), 0.088 * math.cos(2.2) - 0.004, zz)], 0.006, "cloth", seg=4, tint="#d6bd8c", caps=False)
    # the brake
    clothes_peg(M, (w / 2 + 0.050, REEL + 0.050, 0.200), (22, 90, 0), long=0.44, tint="#f6dfb6")
    M.tube([(w / 2 - 0.02, y0 + 0.10, 0.255), (w / 2 + 0.085, y0 + 0.10, 0.255)], 0.011, "iron", seg=6, tint="#a9abb0")
    # the steering: a string from hand to hand, by way of the axle
    for s, hand in zip((-1, 1), HANDS):
        end = Vector((s * 0.205, REEL + 0.05, AXLES[0]))
        M.tube([tuple(hand), tuple((Vector(hand) + end) / 2 - Vector((0, 0.022, 0))), tuple(end), (s * 0.205, REEL - 0.03, AXLES[0] + 0.01)], 0.0095, "cloth", seg=5, tint="#dd4526")
    a, b = HANDS
    M.tube([a, (a[0] - 0.02, a[1] - 0.05, a[2] - 0.03), (0, a[1] - 0.16, a[2] - 0.07), (b[0] + 0.02, b[1] - 0.05, b[2] - 0.03), b], 0.0095, "cloth", seg=5, tint="#dd4526", smooth_path=3)
    # what is left on one reel has come loose, and trails behind
    b = AXLES[1]
    M.tube([(0.40, 0.105, b - 0.150), (0.405, 0.050, b - 0.190), (0.42, 0.019, b - 0.29), (0.37, 0.018, b - 0.50), (0.46, 0.022, b - 0.66), (0.34, 0.018, b - 0.78), (0.40, 0.020, b - 0.92)], 0.0085, "cloth", seg=5, tint="#2a9d93", smooth_path=4)


LETTERS = {  # how a brush goes, in a box one high: small letters are half of it
    "n": (0.36, [(0.02, 0.50), (0.02, 0.0)], [(0.03, 0.34), (0.14, 0.49), (0.28, 0.47), (0.33, 0.32), (0.33, 0.0)]),
    "o": (0.42, [(0.21, 0.50), (0.06, 0.42), (0.02, 0.22), (0.12, 0.03), (0.28, 0.03), (0.38, 0.22), (0.34, 0.42), (0.20, 0.50)]),
    "t": (0.32, [(0.13, 0.84), (0.12, 0.40), (0.14, 0.08), (0.22, 0.0), (0.31, 0.06)], [(0.0, 0.52), (0.29, 0.55)]),
    "f": (0.32, [(0.35, 0.90), (0.24, 1.0), (0.13, 0.88), (0.11, 0.45), (0.11, 0.0)], [(0.0, 0.50), (0.28, 0.53)]),
    "d": (0.42, [(0.36, 0.42), (0.20, 0.50), (0.05, 0.38), (0.03, 0.14), (0.15, 0.0), (0.36, 0.12)], [(0.37, 1.0), (0.37, 0.0)]),
    "1": (0.34, [(0.06, 0.74), (0.22, 1.0), (0.22, 0.0)]),
    "2": (0.50, [(0.04, 0.76), (0.16, 0.98), (0.36, 0.94), (0.40, 0.68), (0.20, 0.34), (0.02, 0.02)], [(0.02, 0.02), (0.44, 0.03)]),
    "3": (0.50, [(0.05, 0.90), (0.24, 1.0), (0.40, 0.82), (0.32, 0.58), (0.18, 0.52)], [(0.18, 0.52), (0.38, 0.44), (0.42, 0.20), (0.24, 0.0), (0.03, 0.10)]),
    "7": (0.50, [(0.02, 0.93), (0.22, 0.98), (0.45, 0.92), (0.33, 0.52), (0.22, 0.22), (0.17, 0.0)], [(0.12, 0.47), (0.38, 0.53)]),
    " ": (0.26,),
}


def write(M, words, high, fat, tint, mat="white_gloss"):
    """Painted by hand on something flat that faces z, round its middle."""
    gap = 0.14
    wide = sum(LETTERS[c][0] + gap for c in words) - gap
    x = -wide / 2
    for c in words:
        w, *strokes = LETTERS[c]
        for i, line in enumerate(strokes):
            stroke(M, [((x + a) * high, (b - 0.5 + (0.22 if words.islower() else 0)) * high) for a, b in line], fat, tint, mat, 0.0012 * i)
        x += w + gap


def stroke(M, pts, fat, tint, mat="white_gloss", up=0.0):
    """One pull of a brush: thick where it is put down, thin where it is lifted.
    It lies over what it crosses, and over its own beginning. up: how far."""
    C = curve([(x, y, 0) for x, y in pts], 3 * len(pts)) if len(pts) > 2 else np.array([(x, y, 0) for x, y in pts])
    n, V = len(C), []
    for i, p in enumerate(C):
        d = C[min(i + 1, n - 1)] - C[max(i - 1, 0)]
        d = d / np.linalg.norm(d)
        k = fat * (1.3 - 0.5 * i / (n - 1))
        z = up + 0.0008 * i / (n - 1)
        V += [(p[0] - d[1] * k, p[1] + d[0] * k, z), (p[0] + d[1] * k, p[1] - d[0] * k, z)]
    M.mesh(V, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n - 1)], mat, tint=tint)


def driver(M):
    """Nose down, scarf out: every ounce counts."""
    k, deck, lean = 0.74, REEL + 0.10, 21
    M.cushion((0.34, 0.16, 0.34), (0, deck + 0.066, -0.27), "cloth", tint="#dd4526", div=5)
    seat = Vector((0, deck + 0.138, -0.27))
    grip = [Matrix.Rotation(math.radians(-lean), 3, "X") @ (Vector(h) - seat) for h in HANDS]
    with M.at(tuple(seat), (lean, 0, 0)):
        pegs.sitting(M, (0, 0, 0), scale=k, body=("#2f6cc0", "#fff1d6", "#6b4a34"), knees=86, shoes="#f4b82e", tilt=-6)
        top = 0.585 * k
        with M.at((0, top + 0.012, 0.012), (-10, 8, 0)):
            pegs.head(M, (0, 0, 0), r=0.128)
            r = 0.134  # the cap, cut from an old glove
            M.lathe([(r * 1.00, -0.030), (r * 1.03, 0.012), (r * 0.99, 0.052), (r * 0.80, 0.100), (r * 0.45, 0.130), (0, 0.139)], (0, 0, -0.010), "cloth", seg=18, rot=(-17, 0, 0), tint="#8a5532")
            M.ball(0.020, (0, 0.134, 0.030), "cloth", seg=8, rings=5, tint="#6a3f25", squash=0.5, rot=(-10, 0, 0))
            for s in (-1, 1):
                M.tube([(s * 0.126, 0.015, -0.020), (s * 0.133, -0.045, -0.006), (s * 0.118, -0.100, 0.010)], [0.034, 0.036, 0.020], "cloth", seg=7, tint="#7c4a2b", smooth_path=2)
                # goggles
                M.tube([(s * 0.053 + 0.040 * math.cos(q), 0.012 + 0.038 * math.sin(q), 0.127 - 0.010 * abs(math.cos(q)) * (1 if s * math.cos(q) > 0 else 0)) for q in np.linspace(0, 2 * math.pi, 13)], 0.0105, "brass", seg=5, caps=False)
                M.tube([(s * 0.090, 0.014, 0.112), (s * 0.122, 0.018, 0.060), (s * 0.139, 0.022, -0.01)], 0.010, "black_gloss", seg=4)
            M.tube([(-0.016, 0.018, 0.134), (0.016, 0.018, 0.134)], 0.008, "brass", seg=5)
        for s, g in zip((-1, 1), grip):
            pegs.arm(M, (s * 0.098, 0.245, 0.01), tuple(g), r=0.019, tint="#2f6cc0", bend=(s * 0.185, 0.135, 0.245))
        # his scarf
        M.tube([(0.060 * math.sin(q), 0.312 + 0.004 * math.cos(2 * q), 0.060 * math.cos(q)) for q in np.linspace(0, 2 * math.pi, 15)], 0.021, "cloth", seg=6, tint="#f4b82e", caps=False)
        rows, cols = 15, 3
        V, T, F = [], [], []
        for i in range(rows):
            t = i / (rows - 1)
            for j in range(cols + 1):
                q = j / cols - 0.5
                V.append((0.02 + q * 0.085 + 0.035 * math.sin(t * 5.0), 0.315 + 0.13 * t + 0.045 * math.sin(t * 8.5 + q * 0.9) * t**0.5, -0.055 - 0.50 * t))
                T.append(tuple(paint("#f4b82e" if i // 2 % 2 == 0 else "#dd4526")))
        for i in range(rows - 1):
            F += [(i * 4 + j, (i + 1) * 4 + j, (i + 1) * 4 + j + 1, i * 4 + j + 1) for j in range(cols)]
        M.mesh(V, [f[::-1] for f in F], "cloth", tint=T, smooth=True)
        M.mesh([(x, y - 0.005, z) for x, y, z in V], F, "cloth", tint=T, smooth=True)


def ramp(M):
    """A ruler against a stone: this is where he came from."""
    long, wide, thick = 1.62, 0.44, 0.045
    foot, head = Vector((9.99, 0, -0.24)), Vector((10.97, 0, -1.14))
    foot.y, head.y = lawn(foot.x, foot.z) + 0.02, lawn(head.x, head.z) + 0.60
    d = (head - foot).normalized()
    side = Vector((0, 1, 0)).cross(d).normalized()
    up = d.cross(side)
    m = Matrix((side, up, d)).transposed().to_euler()
    with M.at(tuple(foot), [math.degrees(c) for c in m]):
        M.box((wide, thick, long), (0, 0, long / 2), "pine", bevel=0.008, tint="#f2cf86")
        M.box((0.018, thick * 0.7, long - 0.02), (-wide / 2 - 0.006, -0.002, long / 2), "tin", bevel=0)  # its steel edge
        y = thick / 2 + 0.0015
        n = 30
        V, F = [], []
        for i in range(1, n):
            z, w = long * i / n, 0.17 if i % 10 == 0 else 0.125 if i % 5 == 0 else 0.080
            a = -wide / 2 + 0.012
            V += [(a, y, z - 0.004), (a + w, y, z - 0.004), (a + w, y, z + 0.004), (a, y, z + 0.004)]
            F.append(tuple(range(4 * len(F) + 3, 4 * len(F) - 1, -1)))
        M.mesh(V, F, "black_gloss", tint="#ffffff")
        for i, t in enumerate("123", 1):
            with M.at((0.060, y, long * i / 3 - (0.02 if i < 3 else 0.11)), (-90, 180, 0)):
                write(M, t, 0.135, 0.0075, "#ffffff", "black_gloss")
        M.cyl(0.034, 0.001, (0, y, long - 0.045), "black_gloss", seg=12)
    p = head - d * 0.20
    pebble(M, (p.x, lawn(p.x, p.z) + 0.17, p.z), 0.34, "#a39c90", 92, squash=0.86)


def finish(M):
    """A handkerchief, chequered with shoe polish, on a stick."""
    x, z = 8.83, 0.42
    g = lawn(x, z)
    limb(M, [(x + 0.02, g - 0.05, z, 0.024), (x - 0.01, g + 0.5, z, 0.021), (x + 0.008, g + 1.1, z + 0.005, 0.019), (x, g + 1.66, z, 0.015)], step=0.07, seg=7, skin=HAZEL, seed=95, cut="b", knots=((0.3, 90, 0.4), (0.62, 260, 0.4)))
    L, W, nu, nv = 0.66, 0.50, 16, 12
    flat = np.stack(np.meshgrid(np.linspace(0, L, nu + 1), [0.0], np.linspace(0, W, nv + 1), indexing="ij"), -1)[:, 0].transpose(1, 0, 2)
    start = np.stack([x + 0.018 + flat[..., 0] * 0.95, g + 1.60 - flat[..., 2], z + 0.06 * flat[..., 0] + 0.02 * np.sin(flat[..., 0] * 11)], -1)
    held = np.zeros(start.shape[:2], bool)
    held[[0, nv // 2, nv], 0] = True
    net = drape(flat, start, held, wind=(11.5, 0.0, 1.2), steps=520, stiff=0.03, drag=0.012)
    net = net + np.array([0.25, 0, 1.0]) * (0.085 * np.sin(flat[..., [0]] * 12 - flat[..., [2]] * 5) * (flat[..., [0]] / L) ** 0.7)
    n = normals(net)
    for s in (1, -1):
        V, T, F = [], [], []
        for j in range(nv):
            for i in range(nu):
                c = tuple(paint("#2c2b31" if (i // 2 + j // 2) % 2 else "#fff4de"))
                q = [(j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)][::s]
                F.append(tuple(range(len(V), len(V) + 4)))
                V += [tuple(net[a] + n[a] * 0.003 * s) for a in q]
                T += [c] * 4
        M.mesh(V, F, "cloth", tint=T, smooth=True)
    for y in (1.59, 1.34, 1.10):
        M.tube([(x + 0.022 * math.cos(q), g + y, z + 0.022 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 9)], 0.006, "cloth", seg=4, tint="#d6bd8c", caps=False)


# ---------------------------------------------------------------- the apple that fell

FALLEN = (12.78, 1.15)
BIG = 0.675  # its radius: a ripe one, seven centimetres of garden


def carved(M, V, F, UV, cutters, flesh, tint):
    """An apple with pieces cut out of it. What is still skin keeps its picture;
    what was cut is white inside, and tinted by flesh(point)."""
    import bpy
    from mathutils.bvhtree import BVHTree

    def solid(name, V, F):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(v) for v in V], [], [list(f) for f in F])
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        return o

    o = solid("fallen", V, F)
    uv = o.data.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", [c for f in UV for q in f for c in q])
    tools = [solid("cut", *c) for c in cutters]
    for c in tools:
        m = o.modifiers.new("cut", "BOOLEAN")
        m.operation, m.solver, m.object = "DIFFERENCE", "EXACT", c
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    skin = BVHTree.FromPolygons([tuple(v) for v in V], [list(f) for f in F])
    at = [v.co.copy() for v in me.vertices]
    off = [skin.find_nearest(p)[3] for p in at]
    layer = me.uv_layers[0].data
    out = {True: ([], []), False: ([], [])}
    for p in me.polygons:
        q = list(p.vertices)
        mid = skin.find_nearest(p.center)[3]
        is_skin = mid < 0.004 and max(off[i] for i in q) < 0.002
        out[is_skin][0].append(q)
        out[is_skin][1].append([tuple(layer[i].uv) for i in p.loop_indices])
    for c in [o] + tools:
        bpy.data.objects.remove(c, do_unlink=True)
    for is_skin, (faces, uvs) in out.items():
        used = sorted({i for f in faces for i in f})
        new = {i: n for n, i in enumerate(used)}
        pts = [tuple(at[i]) for i in used]
        fs = [[new[i] for i in f] for f in faces]
        if is_skin:
            M.mesh(pts, fs, "yard_apple", uvs=uvs, tint=[tuple(tint(Vector(p))) for p in pts], smooth=True, jitter=False)
        else:
            M.mesh(pts, fs, "plaster", tint=[tuple(flesh(Vector(p))) for p in pts], smooth=True)


def round_cut(mid, d, r, deep, seg=18, out=0.25):
    """A round hole, from outside the skin at mid, along -d."""
    q = Vector((0, 0, 1)).rotation_difference(Vector(d).normalized())
    V = [Vector(mid) + q @ Vector((r * math.cos(i / seg * 2 * math.pi), r * math.sin(i / seg * 2 * math.pi), h)) for h in (-deep, out) for i in range(seg)]
    return V, [tuple(range(seg - 1, -1, -1)), tuple(range(seg, 2 * seg))] + [(i, (i + 1) % seg, seg + (i + 1) % seg, seg + i) for i in range(seg)]


def ball_cut(c, r, seg=12, rings=8):
    V = [Vector(c) + Vector((0, -r, 0))] + [Vector(c) + r * Vector((math.sin(math.pi * i / rings) * math.cos(j / seg * 2 * math.pi), -math.cos(math.pi * i / rings), math.sin(math.pi * i / rings) * math.sin(j / seg * 2 * math.pi))) for i in range(1, rings) for j in range(seg)] + [Vector(c) + Vector((0, r, 0))]
    F = [(0, 1 + j, 1 + (j + 1) % seg) for j in range(seg)] + [(1 + i * seg + j, 1 + (i + 1) * seg + j, 1 + (i + 1) * seg + (j + 1) % seg, 1 + i * seg + (j + 1) % seg) for i in range(rings - 2) for j in range(seg)]
    F += [(len(V) - 1, 1 + (rings - 2) * seg + (j + 1) % seg, 1 + (rings - 2) * seg + j) for j in range(seg)]
    return V, F


def arch(w, h, n=10):
    """The outline of a door with a round top, from its lower right corner up and over."""
    return [(w / 2, 0)] + [(w / 2 * math.cos(math.pi * i / n), h - w / 2 + w / 2 * math.sin(math.pi * i / n)) for i in range(n + 1)] + [(-w / 2, 0)]


def fallen(M):
    """A ripe one, and it is let: a worm lives in it. Now somebody is eating his
    house, from the roof down."""
    x, z = FALLEN
    seg, rings = 36, 22
    X, u, v = apple_skin(seg, rings, 9, lumps=0.02)
    tilt = (Matrix.Rotation(math.radians(-13), 3, "Z") @ Matrix.Rotation(math.radians(-7), 3, "X") @ Matrix.Rotation(math.radians(150), 3, "Y"))
    P_ = np.einsum("ij,abj->abi", np.array(tilt), X) * BIG
    lift = -P_[..., 1].min() - 0.035  # it lies a little way into the lawn
    P_[..., 1] += lift
    # as one closed skin
    V = [P_[0, 0]] + [P_[i, j] for i in range(1, rings) for j in range(seg)] + [P_[rings, 0]]
    at = lambda i, j: 0 if i == 0 else len(V) - 1 if i == rings else 1 + (i - 1) * seg + j % seg
    F, U = [], []
    for i in range(rings):
        for j in range(seg):
            c = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
            if i == 0:
                c = [c[0], c[2], c[3]]
            elif i == rings - 1:
                c = c[:3]
            F.append(tuple(at(*q) for q in c))
            U.append([(float(u[q]), 0.512 + 0.476 * float(v[q])) for q in c])
    mid = Vector((0, lift, 0))

    def on_skin(az, el):
        """A place on it: degrees to the right of the front, degrees up."""
        d = Vector((math.sin(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el)), math.cos(math.radians(az)) * math.cos(math.radians(el))))
        best = max((Vector(p) for p in V), key=lambda p: (p - mid).normalized().dot(d))
        return mid + d * (best - mid).length, d

    door_x, sill, dw, dh = 0.02, 0.255, 0.25, 0.41  # so high up that it looks out over the grass
    front = on_skin(1, (sill + dh * 0.5 - lift) / BIG * 57)[0].z
    back = front - 0.075
    win, wd = on_skin(33, 4)
    hole, hd = on_skin(30, 44)
    bite, bd = on_skin(-26, 43)
    out = [(door_x + a, sill + b) for a, b in arch(dw, dh)]
    n = len(out)
    cuts = [([Vector((a, b, c)) for c in (back, 1.2) for a, b in out], [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)])]
    cuts += [round_cut(win, wd, 0.098, 0.11), round_cut(hole, hd, 0.083, 0.50, seg=14)]
    side = bd.cross(Vector((0, 1, 0))).normalized()
    down = bd.cross(side).normalized()
    down = -down if down.y > 0 else down
    scoop, wide = bite + bd * 0.010, 0.165
    cuts.append(ball_cut(scoop, wide, seg=16, rings=10))
    for q in (-62, -22, 20, 60):  # the marks of four teeth
        r = math.radians(q)
        cuts.append(ball_cut(bite + bd * 0.005 + (side * math.sin(r) + down * math.cos(r)) * 0.130, 0.066, seg=10, rings=7))
    sore = on_skin(58, -22)[0]
    spots = waves(8, 0.35)

    def tint(p):
        k = max(0.0, 1 - ((p - sore).length / 0.25) ** 2 + 0.25 * float(spots(p)))
        k = min(1.0, k * 1.3) if k > 0 else 0.0
        return [1 + (c - 1) * k for c in (0.62, 0.42, 0.34)]

    def flesh(p):
        if (p - hole).length < 0.60 and (p - hole).cross(hd).length < 0.10 and (p - bite).length > 0.25:
            return [c * (0.35 if (p - hole).dot(hd) < -0.05 else 0.8) for c in paint("#c98f4e")]
        if (p - bite).length > 0.26:
            return paint("#f1e3ae")
        up = (p - bite).dot(bd)  # brown along the edge, where it has been lying; fresh and wet at the bottom
        return mixed(mixed("#ffeda6", "#dfae4c", min(1.0, max(0.0, -up / 0.15)) ** 1.5), "#b9813e", min(1.0, max(0.0, (up + 0.02) / 0.05)) * 0.6)

    with M.at((x, lawn(x, z), z), (0, -9, 0)):
        carved(M, V, F, U, cuts, flesh, tint)
        its_door(M, door_x, sill, dw, dh, back, lawn(x - 0.12, z + 0.80) - lawn(x, z))
        its_window(M, win, wd)
        stalk = mid + tilt @ Vector((0, 0.60 * BIG, 0))
        up = tilt @ Vector((0, 1, 0))
        tip = stalk + up * 0.36 + Vector((0.13, 0, -0.03))
        M.tube([tuple(stalk - up * 0.03), tuple(stalk + up * 0.14), tuple(stalk + up * 0.27 + Vector((0.04, 0, -0.01))), tuple(tip)], [0.030, 0.021, 0.021, 0.034], "white_wood", seg=8, tint="#7a5f42", smooth_path=3)
        r = random.Random(5)
        W, lf, a, b, vein = blade(r, 1.12, 0.68, bend=0.75, fold=0.30, twist=0.25, wave=0.05)
        d = Vector((0.93, 0.34, -0.14)).normalized()
        nn = Vector((-0.25, 0.72, 0.65))
        nn = (nn - d * nn.dot(d)).normalized()
        base = stalk + up * 0.20 + d * 0.13
        W = np.array(base) + W[:, [0]] * np.array(nn.cross(d)) + W[:, [1]] * np.array(nn) + W[:, [2]] * np.array(d)
        crown = Crown(M, 3)
        M.mesh([tuple(q) for q in W], lf, "leaf", tint=crown.colour(W + np.array([x, 0, z]), lf, a, b, vein, False), smooth=True, jitter=False)
        M.tube([tuple(stalk + up * 0.15), tuple(stalk + up * 0.19 + d * 0.05), tuple(base + d * 0.04)], [0.018, 0.014, 0.012], "leaf", seg=5, tint="#8d9a4a", caps=False, smooth_path=2)
        worm(M, hole, hd)
        M.anchor("apple", tuple(win + wd * 0.05), r=0.35)
        M.light("lamp", tuple(win - wd * 0.012), watts=5, color="#ffb35e", radius=0.03)
        guest(M, scoop + (down - side * 0.5 - bd * 0.3).normalized() * wide, on_skin(-66, 38)[0])
    # what the worm thinks of it
    sx, sz = 12.31, 1.84
    g = lawn(sx, sz)
    with M.at((sx, g, sz), (0, -4, 5)):
        M.box((0.034, 0.76, 0.020), (0, 0.35, -0.014), "pine", bevel=0.004, tint="#d9b98a")
        M.box((0.50, 0.165, 0.018), (0, 0.675, 0.004), "plaster", bevel=0.006, tint="#fff6df")
        with M.at((0, 0.667, 0.0140)):
            write(M, "not food", 0.112, 0.0074, "#2f6cc0")


def its_door(M, x, y, w, h, back, ground):
    inner = arch(w - 0.030, h - 0.016)
    n = len(inner)
    with M.at((x, y, back)):
        M.mesh([(a, b, c) for c in (0.0, 0.030) for a, b in inner], [tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], "white_gloss", tint="#2a9d93", grain="y")
        for a in (-0.052, 0.0, 0.052):  # planks
            M.box((0.006, h - 0.05 - abs(a) * 0.7, 0.002), (a, (h - 0.05 - abs(a) * 0.7) / 2 + 0.004, 0.031), "black_gloss", bevel=0, skip="k", tint="#5a7a74")
        # its frame goes into the apple, which curves away under it, and stands on a threshold
        rim = [[(a, b, c) for a, b in arch(w + 2 * o, h + o)] for o, c in ((-0.006, 0.030), (-0.006, 0.084), (0.001, 0.092), (0.023, 0.092), (0.030, 0.084), (0.030, -0.025))]
        m = len(rim[0])
        M.mesh([q for row in rim for q in row], [(j * m + i, (j + 1) * m + i, (j + 1) * m + i + 1, j * m + i + 1) for j in range(5) for i in range(m - 1)], "pine", tint="#f6dfb6", smooth=True)
        M.box((w + 0.096, 0.026, 0.150), (0, -0.013, 0.040), "pine", bevel=0.005, tint="#e9cb98", grain="x")
        M.ball(0.015, (0.082, 0.17, 0.042), "brass", seg=8, rings=6)
        for b in (0.09, 0.27):
            M.box((0.085, 0.016, 0.004), (-0.066, b, 0.032), "iron", bevel=0, skip="k", tint="#8d9095")
        M.lathe([(0, 0), (0.030, 0), (0.030, 0.003), (0, 0.004)], (0, 0.285, 0.032), "bulb", seg=12, rot=(90, 0, 0))  # a pane, lit as well
        # a flight of buttons
        for k, (r, c) in enumerate(((0.222, "#2f6cc0"), (0.194, "#f4e6c8"), (0.166, "#dd4526"), (0.139, "#6fb7e2"), (0.114, "#f4b82e"))):
            yy, zz = ground + 0.022 + 0.049 * k - y, 0.168 - 0.019 * k
            M.lathe([(0, -0.024), (r, -0.024), (r + 0.006, -0.002), (r, 0.020), (r * 0.84, 0.025), (r * 0.78, 0.014), (0, 0.014)], (0.006 * (-1) ** k, yy, zz), "white_gloss", seg=18, tint=c)
        for i in range(4):
            q = math.pi / 4 + i * math.pi / 2
            M.cyl(0.013, 0.002, (0.033 * math.cos(q) - 0.006, yy + 0.0155, zz + 0.033 * math.sin(q)), "black_gloss", seg=8)


def its_window(M, at, d):
    """Round, like a porthole. He has a pot plant."""
    a = math.degrees(math.atan2(d.x, d.z))
    with M.at(tuple(at), (-math.degrees(math.asin(d.y)), a, 0)):
        M.lathe([(0.097, 0), (0, 0)], (0, 0, -0.060), "bulb", seg=18, rot=(90, 0, 0))
        M.tube([(0.101 * math.cos(q), 0.101 * math.sin(q), 0.004) for q in np.linspace(0, 2 * math.pi, 21)], 0.015, "pine", seg=6, tint="#f6dfb6", caps=False)
        M.box((0.200, 0.014, 0.014), (0, 0.012, -0.012), "pine", bevel=0, tint="#f6dfb6")
        M.box((0.014, 0.200, 0.014), (0, 0, -0.012), "pine", bevel=0, tint="#f6dfb6")
        M.box((0.150, 0.014, 0.060), (0, -0.108, 0.016), "pine", bevel=0.003, tint="#f6dfb6")
        M.lathe([(0, 0), (0.018, 0), (0.026, 0.034), (0.029, 0.034), (0.029, 0.042), (0, 0.042)], (0.036, -0.092, -0.036), "white_gloss", seg=9, tint="#b5502c")
        for q, h in ((-0.5, 0.052), (0.0, 0.070), (0.55, 0.050)):
            e = (0.036 + h * math.sin(q) * 0.9, -0.050 + h * math.cos(q), -0.036)
            M.mesh([(0.036, -0.052, -0.036), (e[0] - 0.014 * math.cos(q) - 0.02 * math.sin(q), e[1] - 0.022, -0.036), e, (e[0] + 0.014 * math.cos(q) - 0.02 * math.sin(q), e[1] - 0.022, -0.036)], [(0, 3, 2, 1)], "white_gloss", tint="#3f6f24")


def worm(M, at, d):
    """Turned and painted, in his top hat. He goes in as far as his collar."""
    d = d.normalized()
    with M.part("worm", origin=tuple(at - d * 0.05)):
        look = Vector((-0.80, 0.10, 0.62)).normalized()
        line = [at - d * 0.42, at - d * 0.20, at + d * 0.02, at + d * 0.17 + Vector((0.005, 0.02, 0)), at + d * 0.27 + Vector((-0.02, 0.10, 0.01)), at + d * 0.29 + Vector((-0.055, 0.20, 0.03))]
        C = curve([tuple(p) for p in line], 27)
        V, T, F, seg = [], [], [], 10
        across = Vector((0, 0, 1))
        for i, c in enumerate(C):
            t = Vector(C[min(i + 1, 27)] - C[max(i - 1, 0)]).normalized()
            s = t.cross(across).normalized()
            across = s.cross(t)
            r = 0.066 * (1 + 0.13 * abs(math.sin(i * math.pi / 3)) - 0.10) * (1 - 0.10 * i / 27)
            shade = paint("#f2919f" if i // 3 % 2 else "#fff1d6")
            for j in range(seg):
                q = j / seg * 2 * math.pi
                V.append(tuple(Vector(c) + (s * math.cos(q) + across * math.sin(q)) * r))
                T.append(tuple(shade))
        for i in range(27):
            F += [(i * seg + (j + 1) % seg, i * seg + j, (i + 1) * seg + j, (i + 1) * seg + (j + 1) % seg) for j in range(seg)]
        M.mesh(V, F, "white_gloss", tint=T, smooth=True)
        h = Vector(C[-1]) + Vector((-0.012, 0.055, 0.012))
        turn = math.degrees(math.atan2(look.x, look.z))
        with M.at(tuple(h), (4, turn, 0)):
            M.ball(0.094, (0, 0, 0), "white_gloss", seg=16, rings=11, tint="#f2919f", squash=1.03)
            for s in (-1, 1):
                M.ball(0.0135, (s * 0.034, 0.016, 0.0875), "black_gloss", seg=8, rings=6)
                with M.at((0, 0, 0), (12, s * 44, 0)):
                    M.lathe([(0.018, 0.0925), (0.010, 0.0945), (0, 0.0950)], (0, 0, 0), "plaster", seg=9, rot=(90, 0, 0), tint=["#ee9aa2", "#e5717c", "#e0646f"])
            M.tube([(0.034 + 0.026 * math.cos(q), 0.016 + 0.026 * math.sin(q), 0.0905) for q in np.linspace(0, 2 * math.pi, 13)], 0.0042, "brass", seg=4, caps=False)  # his eyeglass
            M.tube([(0.060, 0.012, 0.088), (0.072, -0.040, 0.070), (0.060, -0.085, 0.050)], 0.0022, "brass", seg=3, smooth_path=2)
            with M.at((0.004, 0.072, -0.008), (-9, 0, -8)):
                M.lathe([(0, 0), (0.100, 0), (0.104, 0.006), (0.098, 0.011), (0.066, 0.012), (0.064, 0.045), (0.066, 0.046), (0.070, 0.128), (0.066, 0.133), (0, 0.134)], (0, 0, 0), "white_gloss", seg=18, tint=["#f4b82e"] * 4 + ["#2f6cc0", "#2f6cc0"] + ["#f4b82e"] * 4)
            for s in (-1, 1):  # a bow tie
                M.mesh([(0, -0.090, 0.057), (s * 0.052, -0.064, 0.050), (s * 0.052, -0.114, 0.050), (0, -0.090, 0.040)], [(0, 1, 2), (3, 2, 1)] if s < 0 else [(0, 2, 1), (3, 1, 2)], "cloth", tint="#2f6cc0")
            M.ball(0.013, (0, -0.090, 0.055), "cloth", seg=7, rings=5, tint="#1f4f94")
    M.anchor("worm", tuple(at), toward=way(M, d), rise=0.20)


def guest(M, bite, rest):
    """On a ladder of matches, with the largest spoon there is. bite: where his
    spoon digs in; rest: where on the skin the ladder leans."""
    lean = Vector((rest.x, 0, rest.z)).normalized()
    top = rest + lean * 0.045 + Vector((0, 0.06, 0))
    foot = Vector((lean.x * 1.00, 0.0, lean.z * 1.00))
    side = Vector((0, 1, 0)).cross(lean).normalized()
    up = (top - foot).normalized()
    for s in (-1, 1):
        a, b = foot + side * (s * 0.155) - up * 0.06, top + side * (s * 0.135) + up * 0.05
        M.tube([tuple(a), tuple(b)], 0.0185, "pine", seg=4, tint="#f6e2ba")
        M.ball(0.029, tuple(b + up * 0.018), "plaster", seg=8, rings=6, tint="#b8402a", squash=1.3)
    n = 6
    for i in range(n):
        p = foot.lerp(top, (i + 0.9) / (n + 0.4))
        M.tube([tuple(p - side * 0.178), tuple(p + side * 0.178)], 0.0135, "pine", seg=4, tint="#eccf9c")
    k = 0.66
    at = foot.lerp(top, 3.9 / (n + 0.4)) + lean * 0.060 + Vector((0, 0.013, 0))  # his weight is on the fourth
    to = bite - at
    turn = math.degrees(math.atan2(to.x, to.z))
    with M.at(tuple(at), (0, turn, 0)):
        far = math.hypot(to.x, to.z)
        pegs.peg(M, scale=k, body=("#fff1d6", "#6fb7e2", "#2a9d93"), tilt=3)
        h = Vector((0, 0.885 * k, 0.885 * k * math.sin(math.radians(3)) + 0.012))
        pegs.head(M, tuple(h), tilt=13, r=0.120, hair="tuft", tint="#a8502a")
        e = Vector((0.0, to.y + 0.022, far - 0.038))  # the middle of its bowl
        hand = Vector((-0.020, to.y + 0.18, far - 0.275))
        pegs.arm(M, (0.088, 0.385, 0.040), tuple(hand), r=0.016, tint="#fff1d6", bend=(0.100, 0.440, 0.150))
        pegs.arm(M, (-0.088, 0.385, 0.040), tuple(hand.lerp(e, 0.30)), r=0.016, tint="#fff1d6", bend=(-0.120, 0.400, 0.135))  # it takes both
        d = (e - hand).normalized()
        M.tube([tuple(hand - d * 0.13), tuple(hand), tuple(e - d * 0.02)], [0.013, 0.008, 0.007], "tin", seg=6)
        with M.at(tuple(e), (30, 0, 0), (1, 0.45, 1.45)):
            M.ball(0.037, (0, 0, 0), "tin", seg=10, rings=7)
        M.mesh([(-0.060, 0.452, 0.072), (0.060, 0.452, 0.072), (0.0, 0.330, 0.114), (0.0, 0.445, 0.096)], [(0, 3, 2), (3, 1, 2)], "cloth", tint="#ffffff", smooth=True)  # his bib


def start(M):
    """The two surfaces that only this half has."""
    M.material("yard_check", c="yard_check", n="weave", color="#ffffff", tile=(0.36, 0.36))
    M.material("yard_apple", c="yard_apple", n="gloss", color="#ffffff", rough=1.8, tile=(1.0, 1.0))
    lit_through(M, "yard_check")


def build(M):
    start(M)
    tent(M)
    branch(M)
    car(M)
    fallen(M)
