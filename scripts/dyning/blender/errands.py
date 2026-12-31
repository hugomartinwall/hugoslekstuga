"""
Surferdude: what people want carried, the bag he carries it in, and Skorpan.

    python errands.py [OUT.glb] [--rest=DIR]          writes public/dyning/errands.v1.glb

A sailor's sack of canvas with a rope through its rim, and what sticks out of
it: cones, buns, a record, a parcel, a bottle with a letter in it, a captain's
cap, a cat. What lies about in the wreck. An orange. And the cat herself,
small and grey with a cream front, sitting: her body, and her head and the end
of her tail for themselves, so that she can look at him and be displeased.

The bag is built where it hangs, on the man in his rest pose (x to his left,
y up, +z ahead, m), so that it follows his chest by one matrix; the straps are
laid on his shoulders by asking his own skin and clothes how far out they are
(DIR has them unpacked; without it they are unpacked here, errands-rest.mjs).
Everything else stands at nought on its own ground.

There are no pictures in the file. As with the moped (moped.py) every point
carries its colour, how rough it is, how much of it is metal and how much sky
it sees, and in the colour's fourth place what it is: canvas, fur, an eye, the
skin of an orange. render/errands.ts makes cloth and fur of that. What is fur
has no colour yet: red is how striped it is, green how cream, blue where along
her the stripes have come.
"""
import math
import os
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from human import Glb, thin  # noqa: E402
from moped import TAU, Part, rgb, sky, unit  # noqa: E402

PLAIN, CANVAS, FUR, EYE, PEEL, GLASS = 0.0, 0.2, 0.4, 0.6, 0.8, 1.0

# -------------------------------------------------------------- soft shapes --


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def about(axis, a):
    """The matrix that turns by a, rad."""
    x, y, z = unit(np.asarray(axis, float))
    c, s, t = math.cos(a), math.sin(a), 1 - math.cos(a)
    return np.array([[t * x * x + c, t * x * y - s * z, t * x * z + s * y], [t * x * y + s * z, t * y * y + c, t * y * z - s * x], [t * x * z - s * y, t * y * z + s * x, t * z * z + c]])


def egg(p, c, r, M=None):
    q = p - np.asarray(c, float)
    if M is not None:
        q = q @ M
    r = np.asarray(r, float)
    a = np.linalg.norm(q / r, axis=1)
    b = np.linalg.norm(q / (r * r), axis=1)
    return a * (a - 1) / np.maximum(b, 1e-9)


def limb(p, a, b, ra, rb):
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    t = np.clip((p - a) @ d / (d @ d), 0, 1)
    return np.linalg.norm(p - a - t[:, None] * d, axis=1) - (ra + (rb - ra) * t)


def net(f, lo, hi, h):
    """The skin where f is nought: one point in every cell it goes through, moved on to it, and the way it faces there."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    n = np.ceil((hi - lo) / h).astype(int) + 1
    ax = [lo[i] + h * np.arange(n[i]) for i in range(3)]
    P = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3)
    D = np.concatenate([f(P[i:i + 200000]) for i in range(0, len(P), 200000)]).reshape(n)
    s = D < 0
    corners = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    cut = lambda A, c: A[c[0]:n[0] - 1 + c[0], c[1]:n[1] - 1 + c[1], c[2]:n[2] - 1 + c[2]]
    inside = sum(cut(s, c).astype(int) for c in corners)
    live = (inside > 0) & (inside < 8)
    cell = np.full(live.shape, -1)
    cell[live] = np.arange(live.sum())
    where = np.argwhere(live)
    acc, cnt = np.zeros((len(where), 3)), np.zeros(len(where))
    for a in corners:
        for d in range(3):
            if a[d]:
                continue
            b = tuple(1 if i == d else a[i] for i in range(3))
            va, vb = cut(D, a)[live], cut(D, b)[live]
            x = (va < 0) != (vb < 0)
            t = np.where(x, va / np.where(x, va - vb, 1), 0)
            q = np.tile(np.array(a, float), (len(where), 1))
            q[:, d] += t
            acc[x] += q[x]
            cnt[x] += 1
    V = lo + h * (where + acc / cnt[:, None])
    F = []
    for d in range(3):
        e, g = (d + 1) % 3, (d + 2) % 3
        a = s
        b = np.roll(s, -1, d)
        x = a != b
        sl = [slice(None)] * 3
        sl[d] = slice(0, n[d] - 1)
        keep = np.zeros_like(x)
        keep[tuple(sl)] = x[tuple(sl)]
        idx = np.argwhere(keep)
        idx = idx[(idx[:, e] > 0) & (idx[:, g] > 0) & (idx[:, e] < n[e] - 1) & (idx[:, g] < n[g] - 1)]
        o = np.zeros(3, int)
        q = []
        for de, dg in ((0, 0), (1, 0), (1, 1), (0, 1)):
            o = np.zeros(3, int); o[e], o[g] = -de, -dg
            q.append(cell[tuple((idx + o).T)])
        q = np.stack(q, 1)
        flip = ~s[tuple(idx.T)]
        q[flip] = q[flip][:, ::-1]
        F.append(q)
    F = np.concatenate(F)
    F = np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]])

    def slope(p):
        e = h * 0.2
        return np.stack([(f(p + np.eye(3)[i] * e) - f(p - np.eye(3)[i] * e)) / (2 * e) for i in range(3)], 1)

    for _ in range(3):
        g = slope(V)
        step = (f(V) / np.maximum((g * g).sum(1), 1e-3))[:, None] * g
        V = V - np.clip(step, -h, h)
    N = unit(slope(V))
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    if (fn * N[F[:, 0]]).sum() < 0:
        F = F[:, ::-1]
    big = np.linalg.norm(fn, axis=1) > 1e-12
    return V, N, F[big]


def put(s, V, N, F, C, what, rough=0.8, metal=0.0):
    """A piece whose points, ways and colours are known already."""
    n = len(V)
    s.V.append(V); s.N.append(N); s.F.append(np.asarray(F) + s.n); s.C.append(np.concatenate([C, np.full((n, 1), what)], 1))
    s.L.append(np.stack([np.full(n, rough), np.full(n, metal), np.zeros(n)], 1)); s.K.append(np.zeros(n, bool)); s.n += n


def soft(s, f, lo, hi, h, col, what=PLAIN, rough=0.6, metal=0.0):
    V, N, F = net(f, lo, hi, h)
    put(s, V, N, F, np.broadcast_to(rgb(col), (len(V), 3)) if isinstance(col, str) else col(V, N), what, rough, metal)


def ball(s, c, r, col, n=(12, 8), what=PLAIN, **k):
    a = np.linspace(-math.pi / 2, math.pi / 2, n[1] + 1)
    s.lathe([(math.cos(x) * r if abs(math.cos(x)) > 1e-6 else 0.0, math.sin(x) * r) for x in a], c, (0, 1, 0), col, sides=n[0], what=what, crease=80, **k)


def step(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ Skorpan --

NECK = np.array([0, 0.292, 0.040])      # her head turns about this
SKULL = np.array([0, 0.052, 0.034])     # and its middle is here, from there
TIP = np.array([0.125, 0.020, -0.010])  # the end of the tail begins here


def her_body(p):
    q = np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], 1)
    d = egg(p, (0, 0.082, -0.080), (0.076, 0.082, 0.086))
    d = smin(d, limb(p, (0, 0.108, -0.066), (0, 0.212, 0.024), 0.076, 0.056), 0.045)
    d = smin(d, egg(p, (0, 0.200, 0.042), (0.052, 0.074, 0.046)), 0.030)
    d = smin(d, limb(p, (0, 0.232, 0.032), (0, 0.312, 0.050), 0.050, 0.038), 0.030)
    d = smin(d, egg(q, (0.036, 0.222, 0.012), (0.024, 0.050, 0.038)), 0.022)
    thigh = egg(q, (0.064, 0.072, -0.030), (0.034, 0.066, 0.076), about((1, 0, 0), 0.30))
    d = smin(d, thigh, 0.012)
    d = smin(d, limb(q, (0.074, 0.016, -0.015), (0.069, 0.0150, 0.058), 0.0165, 0.0160), 0.010)
    d = smin(d, limb(q, (0.034, 0.188, 0.050), (0.0335, 0.105, 0.066), 0.029, 0.0195), 0.020)
    d = smin(d, limb(q, (0.0335, 0.105, 0.066), (0.0310, 0.030, 0.077), 0.0190, 0.0145), 0.006)
    d = smin(d, egg(q, (0.0310, 0.0150, 0.089), (0.0185, 0.0150, 0.0240)), 0.008)
    d = smin(d, limb(p, (0.010, 0.036, -0.155), (0.075, 0.023, -0.142), 0.022, 0.0185), 0.020)
    d = smin(d, limb(p, (0.075, 0.023, -0.142), (0.122, 0.020, -0.080), 0.0185, 0.0175), 0.008)
    d = smin(d, limb(p, (0.122, 0.020, -0.080), TIP, 0.0175, 0.0165), 0.006)
    # She sits on the ground, not in it.
    return smax(d, 0.0008 - p[:, 1], 0.004)


def coat_body(V, N):
    x, y, z = np.abs(V[:, 0]), V[:, 1], V[:, 2]
    front = step(z, 0.030, 0.062) * (1 - step(x, 0.020, 0.040)) * step(y, 0.075, 0.12)
    socks = (1 - step(y, 0.030, 0.052)) * step(z, 0.030, 0.050)
    under = step(-N[:, 1], 0.35, 0.8) * step(z, -0.05, 0.03)
    cream = np.maximum(np.maximum(front, socks), under * 0.8)
    # Along her back from the neck to the tail, a little slower at the flanks; round the legs and the tail.
    along = np.clip((0.335 - y) * 0.95 + (0.06 - z) * 0.55, 0, 1) * 1.25
    leg = step(z, 0.045, 0.06) * (1 - step(y, 0.14, 0.19))
    along = along * (1 - leg) + (0.35 - y) * 1.6 * leg
    tail = step(V[:, 0], 0.092, 0.105) * (1 - step(y, 0.040, 0.050))
    along = along * (1 - tail) + (0.45 - z * 1.5) * tail
    stripes = (0.55 + 0.45 * step(N[:, 1] * 0.5 + 0.5 * step(-z, -0.02, 0.10), 0.1, 0.7)) * (1 - 0.6 * step(x, 0.0, 0.004) * leg)
    return np.stack([np.clip(stripes, 0, 1), np.clip(cream, 0, 1), np.clip(along, 0, 1)], 1)


def her_tail(p):
    a = [(0.0, 0.0, 0.0), (-0.004, 0.001, 0.045), (-0.026, 0.002, 0.086), (-0.062, 0.003, 0.113), (-0.098, 0.003, 0.118)]
    r = [0.0165, 0.0160, 0.0150, 0.0135, 0.0110]
    d = limb(p, a[0], a[1], r[0], r[1])
    for i in range(1, 4):
        d = smin(d, limb(p, a[i], a[i + 1], r[i], r[i + 1]), 0.004)
    return d


def coat_tail(V, N):
    s = np.clip((V[:, 2] + np.maximum(0, -V[:, 0]) * 0.8) / 0.2, 0, 1)
    return np.stack([0.7 + 0.3 * s, np.zeros(len(V)), np.clip(0.465 + s * 0.32, 0, 1)], 1)


EARS = [(np.array([s * 0.0272, 0.0270, -0.010]), np.array([s * 0.0410, 0.0700, -0.006])) for s in (1, -1)]


def ear(p, k, r0, r1, thick, fwd):
    """Its own axes: across, up along it, and the way it listens."""
    a, b = EARS[k]
    side = 1 if k == 0 else -1
    up = unit(b - a)
    out = unit(np.array([side * 0.42, 0.10, 1.0]))
    out = unit(out - up * (out @ up))
    q = p - a
    v, w = q @ up, q @ out - fwd
    u = q @ np.cross(up, out)
    flat = np.stack([u, v, w * thick], 1)
    return limb(flat, (0, 0, 0), (0, np.linalg.norm(b - a), 0), r0, r1) / thick ** 0.5


def her_head(p):
    q = np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], 1)
    d = egg(p, (0, 0.004, -0.010), (0.0435, 0.0385, 0.044))
    d = smin(d, egg(q, (0.0215, -0.013, 0.008), (0.0245, 0.0240, 0.0280)), 0.016)
    d = smin(d, egg(p, (0, 0.014, 0.014), (0.029, 0.021, 0.028)), 0.014)
    d = smin(d, egg(p, (0, -0.0135, 0.038), (0.0205, 0.0160, 0.0170)), 0.012)
    d = smin(d, egg(q, (0.0090, -0.0175, 0.0500), (0.0115, 0.0095, 0.0098)), 0.005)
    d = smin(d, egg(p, (0, -0.0280, 0.0440), (0.0110, 0.0080, 0.0095)), 0.006)
    d = smin(d, limb(p, (0, 0.011, 0.032), (0, -0.0055, 0.0540), 0.0110, 0.0068), 0.007)
    for k in (0, 1):
        d = smin(d, ear(p, k, 0.0222, 0.0028, 2.3, 0.0), 0.010)
        d = smax(d, -ear(p, k, 0.0176, 0.0008, 2.1, 0.0075), 0.004)
    # The eyes lie a little in. Over them there is a ridge, which makes her look the way she looks.
    d = smax(d, -(np.linalg.norm(q - np.array([0.0205, 0.0010, 0.0420]), axis=1) - 0.0100), 0.005)
    d = smin(d, limb(q, (0.0095, 0.0125, 0.0335), (0.0310, 0.0110, 0.0235), 0.0040, 0.0040), 0.007)
    # And the neck, inside the other neck.
    return smin(d, limb(p, (0, -0.024, -0.018), -SKULL + (0, 0.008, -0.002), 0.031, 0.036), 0.020)


def coat_head(V, N):
    x, y, z = np.abs(V[:, 0]), V[:, 1], V[:, 2]
    muzzle = step(z, 0.030, 0.043) * (1 - step(y, -0.012, 0.002)) * (1 - step(x, 0.019, 0.029))
    blaze = step(z, 0.036, 0.046) * (1 - step(x, 0.0035, 0.0085)) * (1 - step(y, 0.006, 0.016)) * 0.55
    throat = (1 - step(y, -0.040, -0.026)) * step(z, -0.010, 0.014)
    pits = np.zeros(len(V))
    for k in (0, 1):
        inner = ear(V, k, 0.0176, 0.0008, 2.1, 0.0075)
        pits = np.maximum(pits, (1 - step(np.abs(inner), 0.0004, 0.0022)) * step(y, 0.034, 0.042))
    cream = np.clip(np.maximum(np.maximum(muzzle, blaze), np.maximum(throat, pits * 0.85)), 0, 1)
    # Over the forehead they run lengthwise, on the cheeks backwards from the eye.
    top = step(y, 0.010, 0.024)
    along = (0.10 + x * 6.2) * top + (0.36 + y * 4.6 - (x - 0.03) * 1.2) * (1 - top)
    stripes = np.maximum(top * step(z, -0.045, 0.0), (1 - top) * step(x, 0.026, 0.040) * 0.9) * (1 - pits)
    return np.stack([np.clip(stripes, 0, 1), cream, np.clip(along, 0, 1)], 1)


def face(s):
    """What is not fur: her eyes, her nose, and whiskers."""
    for e in (1, -1):
        c, r = np.array([e * 0.0198, 0.0010, 0.0298]), 0.0113
        way = unit(np.array([e * 0.24, 0.02, 1.0]))
        side = unit(np.cross((0, 1, 0), way))
        up = np.cross(way, side)
        a, b = np.meshgrid(np.linspace(0, 1.45, 7), np.arange(16) / 16 * TAU, indexing="ij")
        d = np.sin(a)[..., None] * (np.cos(b)[..., None] * side + np.sin(b)[..., None] * up) + np.cos(a)[..., None] * way
        P = c + d * r
        local = np.stack([np.sin(a) * np.cos(b) * e, np.sin(a) * np.sin(b), np.cos(a)], -1) * 0.5 + 0.5
        s.grid(P, local.reshape(-1, 3), wrap=(True, False), away=c, what=EYE, rough=0.08, crease=80)
    soft(s, lambda p: egg(np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], 1), (0.0014, -0.0082, 0.0595), (0.0050, 0.0036, 0.0036)), (-0.009, -0.014, 0.053), (0.009, -0.002, 0.066), 0.0018, "#b9716a", rough=0.35)
    # The mouth: a line under the nose, and one to each side.
    for e in (1, -1):
        s.tube([(0, -0.0125, 0.0612), (0, -0.0165, 0.0606), (e * 0.0050, -0.0205, 0.0590), (e * 0.0105, -0.0212, 0.0560), (e * 0.0150, -0.0195, 0.0510)], 0.0007, "#4a3b38", sides=4, caps=False, rough=0.9)
        for i, (dy, dz) in enumerate(((0.012, 0.020), (0.001, 0.012), (-0.011, 0.006))):
            a = np.array([e * 0.0150, -0.0150 - 0.003 * i, 0.0535])
            b = a + np.array([e * 0.046, dy, dz - 0.016])
            m = (a + b) / 2 + (0, 0.004, 0.004)
            s.tube([a, m, b], [0.00055, 0.00045, 0.0001], "#f4efe4", sides=3, caps=False, rough=0.5)


def in_bag(p):
    """What shows of her over the rim: a chest, and two paws that hold on. She looks out along +z, nought is the rim."""
    q = np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], 1)
    d = limb(p, (0, -0.06, -0.012), (0, 0.040, -0.004), 0.058, 0.044)
    d = smin(d, limb(p, (0, 0.03, -0.006), (0, 0.085, 0.004), 0.044, 0.037), 0.02)
    d = smin(d, limb(q, (0.040, -0.020, 0.012), (0.038, 0.018, 0.060), 0.020, 0.0150), 0.012)
    d = smin(d, limb(q, (0.038, 0.018, 0.060), (0.037, 0.004, 0.090), 0.0150, 0.0140), 0.005)
    return smin(d, egg(q, (0.037, -0.004, 0.096), (0.0175, 0.0190, 0.0140)), 0.007)


def coat_bag(V, N):
    x, y, z = np.abs(V[:, 0]), V[:, 1], V[:, 2]
    cream = np.maximum(step(z, 0.012, 0.030) * (1 - step(x, 0.018, 0.034)), step(z, 0.068, 0.084))
    return np.stack([np.full(len(V), 0.8), cream, np.clip(0.3 - y * 1.6 + z * 0.8 * step(z, 0.03, 0.05), 0, 1)], 1)


# ------------------------------------------------------------------ the sack --

MOUTH = np.array([0, 1.462, -0.232])  # the middle of its rim


def sack(s):
    """Rows from the bottom up, round and round: canvas, gathered under the rim by a rope through eight eyelets."""
    m, n = 26, 48
    v = np.r_[np.linspace(0, 1, 21), [1.0, 0.985, 0.95, 0.90, 0.86]]
    th = np.arange(n) / n * TAU
    y0, y1 = 1.085, MOUTH[1]
    #        bottom ............................ gathered . rim
    at = [0.0, 0.03, 0.10, 0.30, 0.55, 0.75, 0.86, 0.92, 1.0]
    rx = np.interp(v, at, [0.070, 0.108, 0.132, 0.142, 0.138, 0.126, 0.106, 0.096, 0.108])
    rz = np.interp(v, at, [0.040, 0.070, 0.088, 0.096, 0.092, 0.084, 0.072, 0.066, 0.076])
    inner = np.arange(m) >= 21
    rx = np.where(inner, rx - 0.006, rx); rz = np.where(inner, rz - 0.006, rz)
    y = y0 + (y1 - y0) * v
    y[0] -= 0.004
    # It leans away from him at the bottom, where it is heavy, and lies against his back.
    zc = np.interp(v, [0, 0.4, 1], [-0.236, -0.238, MOUTH[2]])
    P = np.zeros((m, n, 3))
    for i in range(m):
        c, k = np.cos(th), np.sin(th)
        flat = 2 / 2.7
        px, pz = np.sign(c) * np.abs(c) ** flat * rx[i], np.sign(k) * np.abs(k) ** flat * rz[i]
        pleat = step(v[i], 0.60, 0.93)
        w = 0.0075 * pleat * np.cos(th * 11 + 0.6 * np.sin(th * 3)) + 0.004 * np.sin(th * 3 + v[i] * 5) * (1 - pleat) * step(v[i], 0.02, 0.2)
        # Sagging folds low down.
        w += 0.0045 * np.exp(-((v[i] - 0.16 - 0.03 * np.sin(th * 2)) / 0.035) ** 2) - 0.0040 * np.exp(-((v[i] - 0.235 - 0.03 * np.sin(th * 2)) / 0.03) ** 2)
        g = 1 + w / np.maximum(np.hypot(px, pz), 1e-6)
        P[i, :, 0], P[i, :, 1], P[i, :, 2] = px * g, y[i], zc[i] + pz * g
        # The side against him is flatter than the other.
        P[i, :, 2] = np.minimum(P[i, :, 2], -0.146 + 0.012 * np.cos(np.clip(P[i, :, 0] / 0.14, -1, 1) * 1.5))
    cloth, hide, dark = rgb("#c9b58c"), rgb("#7a4e30"), rgb("#4a4132")
    C = np.where((v < 0.115)[:, None], hide, cloth)[:, None] * np.ones((1, n, 1))
    C[21:] = np.linspace(cloth * 0.8, dark, m - 21)[:, None]
    s.grid(P, C.reshape(-1, 3), wrap=(True, False), caps=(True, True), away=(0, 1.28, -0.235), what=CANVAS, rough=0.92, crease=60)
    # The seam between leather and canvas.
    ring = lambda q, out: np.stack([np.interp(q, v[:21], rx[:21]) * 1.0 * np.cos(th[::2]) * out, np.full(n // 2, y0 + (y1 - y0) * q), np.interp(q, v[:21], zc[:21]) + np.interp(q, v[:21], rz[:21]) * np.sin(th[::2]) * out], 1)
    # The rope: round the neck of it, a knot, and two ends.
    rope = "#e6dcc4"
    r = np.array([P[18, j] + unit(P[18, j] - np.array([0, P[18, j][1], zc[18]])) * 0.0035 for j in range(0, n, 2)])
    s.tube(r, 0.0052, rope, sides=6, loop=True, rough=0.85)
    k = P[18, 36] + np.array([0.0, 0, -0.008])
    ball(s, k, 0.0115, rope, n=(8, 6), rough=0.85)
    s.tube([k, k + (0.012, -0.012, -0.010), k + (0.018, -0.050, -0.012), k + (0.016, -0.095, -0.013)], 0.0048, rope, sides=6, rough=0.85)
    s.tube([k, k + (-0.012, -0.010, -0.010), k + (-0.022, -0.036, -0.012), k + (-0.026, -0.070, -0.014)], 0.0048, rope, sides=6, rough=0.85)
    # An outer pocket with a leather tongue and a brass button.
    f = lambda p: np.maximum(smax(smax(np.abs(p[:, 0]) - 0.074, np.abs(p[:, 1] - 1.215) - 0.072, 0.03), np.abs(p[:, 2] + 0.325) - 0.026, 0.02), -1)
    soft(s, f, (-0.09, 1.13, -0.37), (0.09, 1.30, -0.285), 0.0085, "#bda87d", what=CANVAS, rough=0.92)
    s.box((0, 1.268, -0.3445), (0.158, 0.046, 0.012), "#c2ad82", bevel=0.005, what=CANVAS, rough=0.92)
    s.box((0, 1.243, -0.3525), (0.024, 0.052, 0.005), "#7a4e30", bevel=0.002, rough=0.6)
    s.lathe([(0.0075, 0), (0.0075, 0.002), (0.004, 0.0035)], (0, 1.226, -0.3548), (0, 0, -1), "#d8b45a", sides=10, rough=0.3, metal=1.0)


def reach_out(rest, names):
    """How far out from a point inside him his skin and these clothes go."""
    from embreex import rtcore_scene
    from embreex.mesh_construction import TriangleMesh
    scenes = []
    for k in names:
        V = np.fromfile(os.path.join(rest, k + ".v"), np.float32).reshape(-1, 3)
        F = np.fromfile(os.path.join(rest, k + ".f"), np.uint32).reshape(-1, 3).astype(np.int32)
        sc = rtcore_scene.EmbreeScene()
        TriangleMesh(sc, V, F)
        scenes.append((sc, V, F))

    def out(p, d):
        far = []
        for sc, _, _ in scenes:
            t = float(sc.run(np.asarray([p], np.float32), np.asarray([unit(np.asarray(d, float))], np.float32), query="DISTANCE")[0])
            if t < 0.26:
                far.append(t)
        return max(far) if far else 0.12
    return out, scenes


def straps(s, out, lift):
    from scipy.interpolate import CubicSpline
    for e in (1, -1):
        asks = [((0.070, 1.400, -0.030), (0.0, 0.62, -0.78)), ((0.086, 1.390, -0.020), (0.02, 1, -0.30)), ((0.096, 1.385, -0.012), (0.03, 1, 0.12)), ((0.104, 1.375, -0.006), (0.03, 0.72, 0.70)), ((0.110, 1.345, 0.0), (0.03, 0.22, 1)),
                ((0.116, 1.290, 0.0), (0.12, 0.0, 1)), ((0.112, 1.235, 0.0), (0.42, -0.04, 1)), ((0.096, 1.190, 0.0), (0.95, -0.05, 0.75)), ((0.080, 1.160, -0.010), (1, -0.02, 0.05)), ((0.075, 1.130, -0.030), (1, 0.0, -0.75))]
        P, U = [], []
        for c, d in asks:
            c, d = np.array(c, float), unit(np.array(d, float))
            P.append(c + d * (out(c, d) + lift)); U.append(d)
        P = [np.array([0.050, 1.425, -0.158])] + P + [np.array([0.112, 1.108, -0.172])]
        U = [unit(np.array([0, 0.5, -0.8]))] + U + [unit(np.array([0.9, 0, -0.5]))]
        P, U = np.array(P) * (e, 1, 1), np.array(U) * (e, 1, 1)
        t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        f, g = CubicSpline(t, P), CubicSpline(t, U)
        u = np.linspace(0, t[-1], 30)
        Q, W = f(u), unit(g(u))
        T = unit(np.gradient(Q, axis=0))
        W = unit(W - T * (W * T).sum(1)[:, None])
        A = np.cross(T, W)
        wide = np.interp(u / t[-1], [0, 0.08, 0.55, 0.72, 1], [0.030, 0.044, 0.044, 0.026, 0.026]) / 2
        th = 0.0032
        prof = [(-1, 0), (-0.9, 1), (0.9, 1), (1, 0), (0.9, -1), (-0.9, -1)]
        rows = np.stack([Q + A * (a * wide)[:, None] + W * (b * th) for a, b in prof], 1)
        col = np.where((u / t[-1] < 0.60)[:, None], rgb("#c2ad82"), rgb("#7a4e30"))
        s.grid(rows, np.repeat(col[:, None], len(prof), 1).reshape(-1, 3), wrap=(True, False), caps=(True, True), away=np.array([e * 0.07, 1.27, -0.03]), what=CANVAS, rough=0.88, crease=50)
        # A brass buckle where the one becomes the other.
        i = int(np.argmin(np.abs(u / t[-1] - 0.60)))
        M = np.array([A[i], T[i], W[i]])
        for a, b, w, h in ((0, 0.017, 0.052, 0.006), (0, -0.017, 0.052, 0.006), (0.024, 0, 0.006, 0.034), (-0.024, 0, 0.006, 0.034)):
            s.box(Q[i] + A[i] * a + T[i] * b + W[i] * 0.0045, (w, h, 0.0045), "#d8b45a", M=M, bevel=0.0012, rough=0.3, metal=1.0)


# ------------------------------------------------------------- what sticks out --


def tilted(s0, at, M):
    """What was built round nought, put there."""
    for i in range(len(s0.V)):
        s0.V[i] = np.asarray(at, float) + s0.V[i] @ np.asarray(M, float).T
        s0.N[i] = s0.N[i] @ np.asarray(M, float).T


def cone(s, at, lean, scoops):
    q = Part(True)
    waffle = rgb("#c98d4a")
    a = np.linspace(0, 1, 6)
    prof = [(0.0012, 0.0)] + [(0.004 + 0.0225 * t, 0.118 * t) for t in a[1:]] + [(0.0285, 0.120), (0.0290, 0.128), (0.0240, 0.128)]
    q.lathe(prof, (0, -0.128, 0), (0, 1, 0), waffle, sides=14, rough=0.8, crease=50, what=0.1)
    y = 0.012
    for i, c in enumerate(scoops):
        r = 0.0335 - 0.0035 * i
        f = lambda p, y=y, r=r, i=i: smin(np.linalg.norm(p - (0, y, 0), axis=1) - r - 0.0011 * np.sin(p[:, 0] * 260 + i) * np.sin(p[:, 1] * 230) * np.sin(p[:, 2] * 250 + 1), np.maximum(np.hypot(np.hypot(p[:, 0], p[:, 2]) - r * 0.90, (p[:, 1] - y + r * 0.62) * 1.3) - 0.0062, -1), 0.006)
        soft(q, f, (-0.042, y - 0.036, -0.042), (0.042, y + 0.037, 0.042), 0.0068, c, rough=0.42)
        y += 0.040
    tilted(q, at, about((1, 0, 0), lean[0]) @ about((0, 0, 1), lean[1]))
    for k in "VNFCLK":
        for a in getattr(q, k):
            getattr(s, k).append(a + s.n if k == "F" else a)
    s.n += q.n


def bun(s, at, r, turn, lean=(0, 0)):
    """A cinnamon bun: rolled up, so what one sees is where it goes round."""
    m, n = 9, 30
    q = Part(True)
    a = np.arange(n) / n * TAU
    P, C = np.zeros((m, n, 3)), np.zeros((m, n, 3))
    for i, k in enumerate(np.linspace(0, 1, m)):
        rr = r * min(1, k * 1.22) if i < m - 2 else r * (1.02 if i == m - 2 else 0.90)
        coil = (rr / r * 2.6 - a / TAU + turn) % 1
        groove = np.exp(-((coil - 0.5) / 0.13) ** 2) * (i < m - 2) * (i > 0)
        dome = r * 0.52 * (1 - (min(1, k * 1.15)) ** 3.2)
        P[i] = np.stack([rr * np.cos(a), np.full(n, 0.0) + dome - groove * r * 0.13 - (0.014 if i == m - 1 else 0.0), rr * np.sin(a)], 1)
        gold = rgb("#c67f38") * (1 - 0.35 * k) + rgb("#e6b06a") * 0.35 * k
        C[i] = gold * (1 - groove[:, None] * 0.62) if np.ndim(groove) else gold
    q.grid(P, C.reshape(-1, 3), wrap=(True, False), caps=(False, True), away=(0, -0.01, 0), rough=0.5, crease=70)
    rng = np.random.default_rng(int(turn * 1000) + 3)
    for _ in range(9):
        k, b = rng.uniform(0.1, 0.62), rng.uniform(0, TAU)
        y = r * 0.52 * (1 - k ** 3.2)
        q.box((r * k * math.cos(b), y + 0.0005, r * k * math.sin(b)), (0.0045, 0.0035, 0.0045), "#fbf7ee", M=about((0, 1, 0.2), b), bevel=0.001, rough=0.5)
    tilted(q, at, about((1, 0, 0), lean[0]) @ about((0, 0, 1), lean[1]))
    for k in "VNFCLK":
        for x in getattr(q, k):
            getattr(s, k).append(x + s.n if k == "F" else x)
    s.n += q.n


def paper(s, y0, y1, rx, rz, col):
    """The mouth of a paper bag, cut with a zigzag."""
    n = 40
    a = np.arange(n) / n * TAU
    rows = []
    for k in (0, 0.5, 1):
        w = 1 + 0.05 * np.sin(a * 7 + k * 2) + 0.03 * np.sin(a * 13 + 1)
        y = y0 + (y1 - y0) * k + (0.006 * (np.arange(n) % 2) if k == 1 else 0)
        rows.append(np.stack([rx * (1 + 0.08 * k) * w * np.cos(a), np.full(n, 0.0) + y, rz * (1 + 0.08 * k) * w * np.sin(a)], 1) + (0, 0, MOUTH[2]))
    s.grid(np.array(rows), col, wrap=(True, False), away=(0, (y0 + y1) / 2, MOUTH[2]), both=0.0012, rough=0.8, crease=40)


def record(s):
    """A sleeve: a sun going down into stripes. The edge of the record itself looks out."""
    q = Part(True)
    w = 0.312
    q.box((0, 0, 0), (w, w, 0.0055), "#e2724e", bevel=0.0012, rough=0.55)
    q.box((0, w / 2 - 0.0022, 0), (w * 0.985, 0.006, 0.0035), "#f3e9d2", rough=0.8)
    for e in (1, -1):
        z = e * 0.0031
        a = np.linspace(0, math.pi, 22)
        top = np.stack([0.098 * np.cos(a), 0.012 + 0.098 * np.sin(a), np.full(22, z)], 1)
        q.add(np.vstack([[(0, 0.012, z)], top]), [(0, i, i + 1)[::e] for i in range(1, 22)], "#f4c65a", rough=0.5)
        for i in range(6):
            y, h = -0.004 - i * 0.021, 0.0125 - i * 0.0013
            half = [0.098, 0.112, 0.122, 0.128, 0.131, 0.132][i]
            q.box((0, y, z), (half * 2, h, 0.0006), ["#f4c65a", "#efe2c4", "#efe2c4", "#8fc0b4", "#4d8f96", "#2f6277"][i], rough=0.5)
        q.box((0, 0.134, z), (0.20, 0.014, 0.0006), "#3b2a33", rough=0.5)
    n = 30
    a = np.linspace(0.25, math.pi - 0.25, n)
    q.grid(np.array([np.stack([0.149 * np.cos(a), 0.030 + 0.149 * np.sin(a), np.full(n, d)], 1) for d in (-0.0009, 0.0009)]), "#16151a", face=(0, 1, 0), rough=0.25)
    for d in (0.0009, -0.0009):
        q.add(np.vstack([[(0, 0.03, d)], np.stack([0.149 * np.cos(a), 0.030 + 0.149 * np.sin(a), np.full(n, d)], 1)]), [(0, i, i + 1)[::1 if d > 0 else -1] for i in range(1, n)], "#16151a", rough=0.25)
    return q


def parcel(s):
    q = Part(True)
    q.box((0, 0, 0), (0.215, 0.175, 0.105), "#b98a58", bevel=0.006, rough=0.85)
    for x in (0.002,):
        q.tube([(x, 0.0885, -0.0535), (x, 0.0885, 0.0535), (x, -0.0885, 0.0535), (x, -0.0885, -0.0535)], 0.0019, "#efe4c8", sides=5, loop=True, rough=0.9)
        q.tube([(-0.1085, 0.004, -0.0535), (0.1085, 0.004, -0.0535), (0.1085, 0.004, 0.0535), (-0.1085, 0.004, 0.0535)], 0.0019, "#efe4c8", sides=5, loop=True, rough=0.9)
    for e in (1, -1):
        q.tube([(0.002, 0.004, -0.0545), (0.002 + e * 0.016, 0.018, -0.060), (0.002 + e * 0.030, 0.008, -0.058), (0.002 + e * 0.012, 0.000, -0.056)], 0.0017, "#efe4c8", sides=5, rough=0.9)
    q.box((-0.072, 0.058, -0.0530), (0.034, 0.040, 0.0008), "#f6efdd", rough=0.7)
    q.box((-0.072, 0.058, -0.0535), (0.026, 0.031, 0.0008), "#2f6f9f", rough=0.7)
    q.box((-0.072, 0.051, -0.0539), (0.026, 0.009, 0.0008), "#e8c23a", rough=0.7)
    q.box((0.050, -0.045, -0.0530), (0.080, 0.045, 0.0008), "#f6efdd", rough=0.7)
    for i in range(3):
        q.box((0.046 - 0.004 * i, -0.034 - i * 0.011, -0.0536), (0.060 - 0.012 * i, 0.0022, 0.0006), "#33343c", rough=0.7)
    return q


def bottle(s):
    q = Part(True)
    prof = [(0.0, 0.004), (0.030, 0.0), (0.0365, 0.006), (0.0370, 0.10), (0.0365, 0.155), (0.0300, 0.182), (0.0170, 0.205), (0.0135, 0.222), (0.0135, 0.262), (0.0165, 0.264), (0.0165, 0.274), (0.0120, 0.275)]
    y = np.array([p[1] for p in prof])
    # What is rolled up in it shows through the glass.
    col = np.where(((y > 0.02) & (y < 0.19))[:, None], rgb("#a9bd8a"), rgb("#4f7d58"))
    q.lathe(prof, (0, 0, 0), (0, 1, 0), col, sides=20, rough=0.06, what=GLASS, crease=50)
    q.lathe([(0.0122, 0.262), (0.0128, 0.292), (0.0110, 0.296)], (0, 0, 0), (0, 1, 0), "#c79a66", sides=12, rough=0.9)
    q.tube([(0.0375 * math.cos(a), 0.10, 0.0375 * math.sin(a)) for a in np.arange(14) / 14 * TAU], 0.0014, "#c23a34", sides=4, loop=True, rough=0.8)
    return q


def wax(s):
    """A round cake of it in a twist of paper, in the outer pocket."""
    s.lathe([(0.034, 0), (0.037, 0.004), (0.037, 0.020), (0.034, 0.024)], (0.018, 1.305, -0.334), (0.12, 0.25, -1), "#f0b9b0", sides=20, rough=0.35)
    s.lathe([(0.0385, 0.003), (0.0385, 0.021)], (0.018, 1.305, -0.334), (0.12, 0.25, -1), "#f6efdd", sides=20, open_=True, rough=0.8)


# -------------------------------------------------------- out of the wheelhouse --


def cap(s):
    """A captain's: white on top, a dark band, a shiny peak, an anchor of brass. It stands on its band at nought, the peak ahead."""
    n = 28
    a = np.arange(n) / n * TAU
    rows, C = [], []
    white, navy = rgb("#f2ede0"), rgb("#20283a")
    for r, y, tilt, c in ((0.088, 0.0, 0, navy), (0.090, 0.020, 0, navy), (0.091, 0.038, 0, navy), (0.093, 0.040, 0, white), (0.112, 0.056, 0.10, white), (0.128, 0.068, 0.16, white), (0.127, 0.076, 0.17, white), (0.110, 0.080, 0.17, white), (0.060, 0.078, 0.17, white), (0.012, 0.074, 0.17, white)):
        w = 1 + (0.012 * np.sin(a * 5 + 1) if y > 0.05 else 0)
        rows.append(np.stack([r * w * np.cos(a), np.full(n, y) + tilt * r * np.sin(a) * 0.9 + 0.004 * np.sin(a * 3) * (y > 0.05), r * w * np.sin(a) * 1.08], 1)); C.append(np.broadcast_to(c, (n, 3)))
    s.grid(np.array(rows), np.array(C).reshape(-1, 3), wrap=(True, False), caps=(False, True), away=(0, 0.035, 0), both=0.0, rough=0.85, crease=50)
    s.grid(np.array(rows[:2])[::-1] * (0.97, 1, 0.97), navy * 0.6, wrap=(True, False), face=None, away=(0, 3, 0), rough=0.9)
    # The peak.
    b = np.linspace(math.radians(18), math.radians(162), 15)
    inner = np.stack([0.090 * np.cos(b), np.full(15, 0.006), 0.097 * np.sin(b)], 1)
    outer = np.stack([0.104 * np.cos(b), 0.004 - 0.026 * np.sin((b - b[0]) / (b[-1] - b[0]) * math.pi) ** 0.8, 0.097 * np.sin(b) + 0.050 * np.sin((b - b[0]) / (b[-1] - b[0]) * math.pi) ** 0.8], 1)
    s.grid(np.array([inner, (inner + outer) / 2 + (0, 0.003, 0), outer]), "#15161c", face=(0, 1, 0.3), both=0.003, rough=0.12, crease=60)
    s.tube(np.stack([0.0935 * np.cos(b), np.full(15, 0.016), 0.1005 * np.sin(b)], 1), 0.0032, "#d8b45a", sides=6, rough=0.35, metal=0.8)
    # An anchor.
    at = np.array([0, 0.040, 0.104])
    s.tube([at + (0, 0.016, 0.003), at + (0, -0.012, 0)], 0.0018, "#e0bd62", sides=5, rough=0.3, metal=1.0)
    s.tube([at + (-0.006, 0.010, 0.002), at + (0.006, 0.010, 0.002)], 0.0016, "#e0bd62", sides=5, rough=0.3, metal=1.0)
    s.tube([at + (0.011 * math.cos(x), -0.001 + 0.011 * math.sin(x), 0) for x in np.linspace(math.pi, TAU, 8)], 0.0018, "#e0bd62", sides=5, rough=0.3, metal=1.0)


def mug(s):
    prof = [(0.036, 0.0), (0.040, 0.003), (0.041, 0.078), (0.0435, 0.082), (0.0415, 0.085), (0.0385, 0.081), (0.0375, 0.010), (0.0, 0.009)]
    s.lathe(prof, (0, 0, 0), (0, 1, 0), [rgb("#e9e6da")] * 3 + [rgb("#2d5f8a")] * 2 + [rgb("#e9e6da")] + [rgb("#6b4a30")] * 2, sides=22, rough=0.28, crease=50)
    s.tube([(0.040, 0.066, 0), (0.064, 0.066, 0), (0.070, 0.044, 0), (0.060, 0.022, 0), (0.040, 0.018, 0)], 0.0045, "#2d5f8a", sides=7, rough=0.28)


def log(s):
    s.box((0, 0.017, 0), (0.165, 0.030, 0.225), "#efe5cc", bevel=0.001, rough=0.9)
    for y in (0.0015, 0.0325):
        s.box((0.002, y, 0), (0.176, 0.0035, 0.236), "#2f4a45", bevel=0.001, rough=0.75)
    s.box((-0.087, 0.017, 0), (0.006, 0.034, 0.236), "#25403b", bevel=0.002, rough=0.75)
    s.box((0.004, 0.0346, 0.012), (0.090, 0.0010, 0.060), "#efe5cc", rough=0.9)
    for i in range(2):
        s.box((0.004, 0.0353, 0.0 + 0.020 * i), (0.060 - 0.02 * i, 0.0006, 0.004), "#33343c", rough=0.9)
    s.tube([(0.01, 0.034, 0.110), (0.012, 0.030, 0.128), (0.016, 0.012, 0.140)], 0.002, "#c23a34", sides=4, squash=0.3, rough=0.7)


def duck(s):
    def f(p):
        q = np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], 1)
        d = egg(p, (0, 0.036, -0.006), (0.036, 0.034, 0.048))
        d = smin(d, egg(p, (0, 0.060, -0.052), (0.014, 0.012, 0.018), about((1, 0, 0), 0.6)), 0.02)
        d = smin(d, np.linalg.norm(p - (0, 0.087, 0.020), axis=1) - 0.0285, 0.012)
        d = smin(d, egg(q, (0.033, 0.042, -0.012), (0.010, 0.018, 0.028)), 0.006)
        return smax(d, 0.003 - p[:, 1], 0.004)
    soft(s, f, (-0.055, -0.004, -0.085), (0.055, 0.125, 0.06), 0.006, "#f2c530", rough=0.32)
    soft(s, lambda p: smin(egg(p, (0, 0.0835, 0.050), (0.0130, 0.0040, 0.0140)), egg(p, (0, 0.0785, 0.048), (0.0110, 0.0032, 0.0110)), 0.002), (-0.018, 0.07, 0.03), (0.018, 0.092, 0.069), 0.0035, "#e2712e", rough=0.32)
    for e in (1, -1):
        ball(s, (e * 0.0165, 0.0945, 0.0425), 0.0042, "#17181b", n=(8, 6), rough=0.15)


def orange(s):
    n, m = 14, 10
    a = np.linspace(-math.pi / 2, math.pi / 2, m + 1)
    s.lathe([(max(0, math.cos(x)) * 0.040 if abs(math.cos(x)) > 1e-6 else 0.0, math.sin(x) * 0.0385 - 0.003 * math.exp(-((x - math.pi / 2) / 0.22) ** 2)) for x in a], (0, 0, 0), (0, 1, 0), "#ee8420", sides=n, what=PEEL, rough=0.45, crease=80)
    s.lathe([(0.0055, 0), (0.0040, 0.0022), (0.0, 0.0026)], (0, 0.0352, 0), (0, 1, 0), "#6f7d38", sides=6, rough=0.8)


def crate(s):
    """A crate that has carried oranges for twenty years. It stands on nought, open at the top."""
    w, h, d = 0.50, 0.28, 0.36
    wood = ("#c79a62", "#b98a55", "#d2a970", "#bf9159")
    for i, (x, z) in enumerate(((1, 1), (1, -1), (-1, 1), (-1, -1))):
        s.box((x * (w / 2 - 0.022), h / 2, z * (d / 2 - 0.022)), (0.030, h, 0.030), wood[i % 2 + 1], rough=0.9)
    for i in range(3):
        y = 0.050 + i * 0.092
        # One board has come loose: that is how it began.
        lean = about((0, 0, 1), 0.10) if i == 2 else about((0, 0, 1), 0.012 * (i - 1))
        s.box((0.004 * i, y - (0.012 if i == 2 else 0), d / 2), (w, 0.066, 0.010), wood[i], M=lean, rough=0.88)
        s.box((0, y, -d / 2), (w, 0.066, 0.010), wood[(i + 2) % 4], M=about((0, 0, 1), 0.014 * (1 - i)), rough=0.88)
        for e in (1, -1):
            s.box((e * w / 2, y, 0), (0.010, 0.066, d), wood[(i + (e > 0)) % 4], rough=0.88)
    for i in range(4):
        s.box((-0.180 + i * 0.120, 0.008, 0), (0.094, 0.010, d - 0.02), wood[(i * 3) % 4], rough=0.9)
    # A label that was orange once, on the short side.
    s.box((w / 2 + 0.0062, 0.142, 0), (0.0012, 0.058, 0.150), "#e9dcc0", rough=0.8)
    s.box((w / 2 + 0.0070, 0.142, 0), (0.0012, 0.044, 0.044), "#e2832e", rough=0.8)


# ----------------------------------------------------------------- the file --


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    rest = next((a[7:] for a in sys.argv[1:] if a.startswith("--rest=")), None)
    out = args[0] if args else os.path.join(HERE, "..", "..", "..", "public", "dyning", "errands.v1.glb")
    only = next((a[7:].split(",") for a in sys.argv[1:] if a.startswith("--only=")), None)
    g = Glb()
    g.exts.add("KHR_mesh_quantization")
    mat = g.material("errands", rough=0.7, metal=0.0)
    total = 0
    back = []

    def add(name, build, most=None, near=(), far=0.25, at=None, rays=64, own=True):
        """One node: built, its shade worked out, thinned. near: what else stands in its light."""
        nonlocal total
        if only and name not in only:
            return
        s = build if isinstance(build, Part) else Part(True)
        if not isinstance(build, Part):
            build(s)
        V, N, F, C, L, _ = s.done()
        ao = sky(V, N, F, ([(V, F)] if own else []) + list(near), rays=rays, far=far)
        if most and len(F) > most:
            A = np.concatenate([N * 0.25, C[:, :3] * 0.8, C[:, 3:] * 3.0, L[:, :2] * 0.6, ao[:, None] * 0.3], 1)
            F = thin(V, F, most, attrs=A, weights=[0.006] * A.shape[1], error=0.02, flags=("ErrorAbsolute",))
        look = np.round(np.clip(np.concatenate([L, ao[:, None]], 1), 0, 1) * 127).astype(np.int8)
        i = g.mesh(name, V, N, F, mat, C=C, more={"_LOOK": look})
        if at is not None:
            g.j["nodes"][i]["translation"] = [float(x) for x in at]
        total += len(F)
        print(f"{name:12} {len(F):6} triangles", flush=True)

    floor = (np.array([(-2, 0, -2), (2, 0, -2), (2, 0, 2), (-2, 0, 2)], float), np.array([(0, 2, 1), (0, 3, 2)]))

    # ---------- the cat
    fur = lambda f, coat, lo, hi, h: (lambda s: soft(s, f, lo, hi, h, coat, what=FUR, rough=0.9))
    add("cat", fur(her_body, coat_body, (-0.125, -0.012, -0.200), (0.160, 0.370, 0.130), 0.0056), 1500, near=[floor], far=0.16)
    add("cat_tail", fur(her_tail, coat_tail, (-0.125, -0.022, -0.022), (0.022, 0.026, 0.140), 0.0056), 170, near=[(floor[0] - TIP, floor[1])], far=0.10, at=TIP)

    def head(s):
        V, N, F = net(her_head, (-0.062, -0.075, -0.070), (0.062, 0.094, 0.072), 0.0027)
        put(s, V, N, F, coat_head(V, N), FUR, rough=0.9)
        face(s)
        for i in range(len(s.V)):
            s.V[i] = s.V[i] + SKULL
    add("cat_head", head, 2100, far=0.10, at=NECK)
    add("cat_bag", fur(in_bag, coat_bag, (-0.080, -0.125, -0.078), (0.080, 0.130, 0.118), 0.0056), 420, far=0.12)

    # ---------- the sack and what is in it
    if not only or {"sack", "straps", "straps_over"} & set(only):
        if rest is None:
            rest = tempfile.mkdtemp()
            subprocess.run(["node", os.path.join(HERE, "..", "errands-rest.mjs"), rest], check=True)
        thin_, sc = reach_out(rest, ["man-body", "man-linne", "wear-tshirt"])
        thick_, _ = reach_out(rest, ["man-body", "wear-skjorta", "wear-troja", "wear-vatdrakt"])
        back = [(sc[0][1], sc[0][2])]
        add("sack", sack, 2300, near=back, far=0.22)
        add("straps", lambda s: straps(s, thin_, 0.0062), None, near=back, far=0.10, rays=48)
        add("straps_over", lambda s: straps(s, thick_, 0.0040), None, near=back, far=0.10, rays=48)
    M = MOUTH
    for i, (x, z, l, c) in enumerate(((-0.062, 0.006, (-0.10, 0.20), ("#f3a9b4",)), (-0.021, -0.016, (-0.22, 0.05), ("#f6ecc9", "#b9d39a")), (0.022, 0.010, (-0.06, -0.08), ("#7f9fd6",)), (0.063, -0.010, (-0.20, -0.24), ("#8a5a3c", "#f6ecc9")))):
        add(f"cones_{i + 1}", lambda s, x=x, z=z, l=l, c=c: cone(s, M + (x, 0.078 + 0.010 * (i % 2), z), l, c), 900, far=0.12)
    y = M[1]
    piles = (((-0.040, 0.030, 0.012, 0.12), (0.042, 0.026, -0.010, 0.55)), ((0.000, 0.052, -0.030, 0.31), (-0.052, 0.058, -0.022, 0.80)), ((0.044, 0.066, 0.014, 0.05), (-0.006, 0.088, 0.006, 0.67)))
    for i, pile in enumerate(piles):
        def heap(s, pile=pile, i=i):
            for x, h, z, t in pile:
                bun(s, (x, y + h, M[2] + z), 0.044, t, (-0.35 + t * 0.6, 0.5 - t))
            if i == 0:
                paper(s, y - 0.03, y + 0.052, 0.090, 0.062, "#d8b98c")
        add(f"buns_{i + 1}", heap, 1500, far=0.12)

    def stood(q, at, R):
        def b(s):
            p = q(s)
            tilted(p, at, R)
            for k in "VNFCLK":
                for x in getattr(p, k):
                    getattr(s, k).append(x + s.n if k == "F" else x)
            s.n += p.n
        return b
    add("record", stood(record, M + (0.012, 0.055, 0.0), about((1, 0, 0), -0.10) @ about((0, 0, 1), 0.16)), 700, far=0.2)
    add("parcel", stood(parcel, M + (-0.004, 0.030, -0.004), about((1, 0, 0), -0.14) @ about((0, 0, 1), -0.20)), 900, far=0.2)
    add("letter", stood(bottle, M + (0.030, -0.105, 0.0), about((1, 0, 0), -0.12) @ about((0, 0, 1), -0.26)), 700, far=0.2)
    add("wax", wax, None, far=0.1)

    # ---------- what lies in the wreck, and what rolls
    add("cap", cap, 1000, far=0.12)
    add("mug", mug, 600, near=[floor], far=0.12)
    add("log", log, None, near=[floor], far=0.12)
    add("duck", duck, 900, near=[floor], far=0.12)
    add("orange", orange, None, far=0.05)
    add("crate", crate, None, near=[floor], far=0.25)
    for name, at in (("neck", NECK), ("mouth", MOUTH)):
        g.node(name, translation=[float(x) for x in at])
    size = g.save(out, pack=True)
    print(f"{out}: {total} triangles, {size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
