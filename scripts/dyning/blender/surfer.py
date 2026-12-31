"""
The surfer and the board for Dyning.

    python surfer.py [OUT_DIR]          writes surfer.v1.glb (default: public/dyning)

The body is sculpted as a distance field: lofted limbs with real profile
curves, muscles and face planes melted together, all in metres and in the
GLB's own axes (x the surfer's left, y up, z forward). The field is meshed
fine, cut at the clothes' hems, thinned out to game size and given the
field's own gradient as normals, so a light mesh shades like the sculpt.
Weights, paint and occlusion are computed from the same field.

The hair is the exception: locks, each drawn by a few points on the head and
built as a leaf with a ridge down its back and a real point at its end, laid
over each other like shingles (sculpt_hair, lock_meshes). The field knows
them too, for what they shade and what they hide.

Runs in Blender's Python (bpy) with numpy, scipy, PIL and numba.
Everything is seeded: the same script gives the same file.
"""
import math
import os
import sys

import numpy as np
from numba import njit, prange

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))

# ------------------------------------------------------------------ field --
#
# A field is a list of parts, each melted into what came before it. Rows of
# floats, because numba likes them: see PART.

ELL, CONE, LOFT = 0, 1, 2
ADD, CUT = 0, 1
# How a part uses the body's symmetry: once in the middle, once per side
# (|x|), or both sides melted together where they meet at the middle.
MID, SIDE, BOTH = 0, 1, 2

PART = 24  # type, op, sym, k, group, then the shape's own numbers
LOFT_ROW = 15  # centre 3, u axis 3, v axis 3, +u, -u, +v, -v, exponent, spare


@njit(cache=True, fastmath=True)
def smin(a, b, k):
    if k <= 0.0:
        return min(a, b)
    h = max(k - abs(a - b), 0.0) / k
    return min(a, b) - h * h * h * k / 6.0


@njit(cache=True, fastmath=True)
def smax(a, b, k):
    return -smin(-a, -b, k)


@njit(cache=True, fastmath=True)
def d_ellipsoid(px, py, pz, q):
    x = px - q[5]
    y = py - q[6]
    z = pz - q[7]
    lx = q[11] * x + q[12] * y + q[13] * z
    ly = q[14] * x + q[15] * y + q[16] * z
    lz = q[17] * x + q[18] * y + q[19] * z
    ax = lx / q[8]
    ay = ly / q[9]
    az = lz / q[10]
    k0 = math.sqrt(ax * ax + ay * ay + az * az)
    bx = ax / q[8]
    by = ay / q[9]
    bz = az / q[10]
    k1 = math.sqrt(bx * bx + by * by + bz * bz)
    if k1 < 1e-9:
        return -min(q[8], min(q[9], q[10]))
    return k0 * (k0 - 1.0) / k1


@njit(cache=True, fastmath=True)
def d_cone(px, py, pz, q):
    bx = q[8] - q[5]
    by = q[9] - q[6]
    bz = q[10] - q[7]
    x = px - q[5]
    y = py - q[6]
    z = pz - q[7]
    l2 = bx * bx + by * by + bz * bz
    t = (x * bx + y * by + z * bz) / l2
    # The slant of the cone moves the nearest point along the axis.
    rr = q[11] - q[12]
    ll = math.sqrt(l2)
    perp2 = max(0.0, x * x + y * y + z * z - t * t * l2)
    t -= math.sqrt(perp2) * rr / (ll * math.sqrt(max(1e-12, l2 - rr * rr)))
    t = min(1.0, max(0.0, t))
    dx = x - bx * t
    dy = y - by * t
    dz = z - bz * t
    return math.sqrt(dx * dx + dy * dy + dz * dz) - (q[11] - rr * t)


@njit(cache=True, fastmath=True)
def d_loft(px, py, pz, q, L):
    n = int(q[6])
    A = L[int(q[5])]
    best = 1e18
    bi = 0
    bt = 0.0
    bw = 0.0
    for i in range(n - 1):
        ax = A[i, 0]
        ay = A[i, 1]
        az = A[i, 2]
        bx = A[i + 1, 0] - ax
        by = A[i + 1, 1] - ay
        bz = A[i + 1, 2] - az
        l2 = bx * bx + by * by + bz * bz
        t = ((px - ax) * bx + (py - ay) * by + (pz - az) * bz) / l2
        over = 0.0
        if t < 0.0:
            if i == 0:
                over = t * math.sqrt(l2)
            t = 0.0
        elif t > 1.0:
            if i == n - 2:
                over = (t - 1.0) * math.sqrt(l2)
            t = 1.0
        dx = px - ax - bx * t
        dy = py - ay - by * t
        dz = pz - az - bz * t
        d2 = dx * dx + dy * dy + dz * dz
        if d2 < best:
            best = d2
            bi = i
            bt = t
            bw = over
    a = A[bi]
    b = A[bi + 1]
    s = 1.0 - bt
    cx = a[0] * s + b[0] * bt
    cy = a[1] * s + b[1] * bt
    cz = a[2] * s + b[2] * bt
    dx = px - cx
    dy = py - cy
    dz = pz - cz
    u = dx * (a[3] * s + b[3] * bt) + dy * (a[4] * s + b[4] * bt) + dz * (a[5] * s + b[5] * bt)
    v = dx * (a[6] * s + b[6] * bt) + dy * (a[7] * s + b[7] * bt) + dz * (a[8] * s + b[8] * bt)
    ru = (a[9] * s + b[9] * bt) if u > 0 else (a[10] * s + b[10] * bt)
    rv = (a[11] * s + b[11] * bt) if v > 0 else (a[12] * s + b[12] * bt)
    e = a[13] * s + b[13] * bt
    cap = q[7] if bw < 0 else q[8]
    w = abs(bw)
    f = (abs(u / ru) ** e + abs(v / rv) ** e + (w / cap) ** e) ** (1.0 / e)
    r = math.sqrt(u * u + v * v + w * w)
    if f < 1e-6:
        return -min(ru, rv)
    return r * (1.0 - 1.0 / f)


@njit(cache=True, fastmath=True)
def d_part(x, y, z, q, L):
    t = int(q[0])
    if t == ELL:
        return d_ellipsoid(x, y, z, q)
    if t == CONE:
        return d_cone(x, y, z, q)
    return d_loft(x, y, z, q, L)


@njit(cache=True, fastmath=True)
def field(px, py, pz, P, L, flat, off):
    """Signed distance, m. Groups melt their own parts first, then join."""
    out = 1e9
    g = -1.0
    d = 1e9
    gk = 0.0
    for i in range(P.shape[0]):
        q = P[i]
        if q[4] != g:
            if g >= 0:
                out = smin(out, d, gk)
            g = q[4]
            d = 1e9
            gk = q[20]
        sym = int(q[2])
        if sym == MID:
            e = d_part(px, py, pz, q, L)
        elif sym == SIDE:
            e = d_part(abs(px), py, pz, q, L)
        else:
            e = smin(d_part(px, py, pz, q, L), d_part(-px, py, pz, q, L), q[21])
        k = q[3]
        if q[1] == ADD:
            d = smin(d, e, k)
        else:
            d = smax(d, -e, k)
    out = smin(out, d, gk)
    if flat > 0.0:
        # Feet stand on something: the soles are cut flat, edges rolled.
        out = smax(out, -py, flat)
    return out - off


@njit(cache=True, fastmath=True, parallel=True)
def field_many(X, P, L, flat, off):
    n = X.shape[0]
    D = np.empty(n)
    for i in prange(n):
        D[i] = field(X[i, 0], X[i, 1], X[i, 2], P, L, flat, off)
    return D


@njit(cache=True, fastmath=True, parallel=True)
def grad_many(X, P, L, flat, off, h):
    n = X.shape[0]
    G = np.empty((n, 3))
    for i in prange(n):
        x, y, z = X[i, 0], X[i, 1], X[i, 2]
        # Tetrahedral differences: four samples, no axis favoured.
        a = field(x + h, y - h, z - h, P, L, flat, off)
        b = field(x - h, y - h, z + h, P, L, flat, off)
        c = field(x - h, y + h, z - h, P, L, flat, off)
        d = field(x + h, y + h, z + h, P, L, flat, off)
        G[i, 0] = (a - b - c + d) / (4 * h)
        G[i, 1] = (-a - b + c + d) / (4 * h)
        G[i, 2] = (-a + b - c + d) / (4 * h)
    return G


class Field:
    """Collects parts. Everything is given for the surfer's left (x > 0)."""

    def __init__(self, flat=0.0, off=0.0):
        self.parts = []
        self.lofts = []
        self.flat = flat
        self.off = off
        self.g = 0
        self.gk = 0.0
        self._P = None

    def group(self, k):
        """Parts from here on melt with each other first, then join the rest by k."""
        self.g += 1
        self.gk = k

    def _row(self, t, op, sym, k, k2):
        q = np.zeros(PART)
        q[0], q[1], q[2], q[3], q[4], q[20] = t, op, sym, k, self.g, self.gk
        q[21] = k if k2 is None else k2
        self.parts.append(q)
        self._P = None
        return q

    def ell(self, c, r, k, sym=SIDE, op=ADD, R=None, k2=None):
        q = self._row(ELL, op, sym, k, k2)
        q[5:8] = c
        q[8:11] = r
        q[11:20] = (np.eye(3) if R is None else np.asarray(R)).ravel()

    def cone(self, a, b, ra, rb, k, sym=SIDE, op=ADD, k2=None):
        q = self._row(CONE, op, sym, k, k2)
        q[5:8] = a
        q[8:11] = b
        q[11], q[12] = ra, rb

    def loft(self, stations, k, u, v, sym=SIDE, op=ADD, caps=(0.03, 0.03), steps=5, k2=None):
        """stations: rows of (centre xyz, +u, -u, +v, -v, exponent). u, v: axes, one or one per station."""
        S = np.array(stations, float)
        n = len(S)
        U = np.broadcast_to(np.asarray(u, float), (n, 3)).copy()
        V = np.broadcast_to(np.asarray(v, float), (n, 3)).copy()
        full = np.hstack([S[:, :3], U, V, S[:, 3:8]])
        dense = spline(full, steps)
        dense[:, 3:6] /= np.linalg.norm(dense[:, 3:6], axis=1, keepdims=True)
        dense[:, 6:9] /= np.linalg.norm(dense[:, 6:9], axis=1, keepdims=True)
        q = self._row(LOFT, op, sym, k, k2)
        q[5] = len(self.lofts)
        q[6] = len(dense)
        q[7], q[8] = caps
        self.lofts.append(dense)

    def arrays(self):
        if self._P is None:
            m = max((len(a) for a in self.lofts), default=2)
            L = np.zeros((max(1, len(self.lofts)), m, LOFT_ROW))
            for i, a in enumerate(self.lofts):
                L[i, : len(a), : a.shape[1]] = a
                L[i, len(a):, : a.shape[1]] = a[-1]
            self._P = np.array(self.parts)
            self._L = L
        return self._P, self._L

    def dist(self, X):
        P, L = self.arrays()
        return field_many(np.ascontiguousarray(X, float), P, L, self.flat, self.off)

    def grad(self, X, h=0.0008):
        P, L = self.arrays()
        return grad_many(np.ascontiguousarray(X, float), P, L, self.flat, self.off, h)

    def normals(self, X, h=0.0008):
        G = self.grad(X, h)
        return G / np.maximum(1e-9, np.linalg.norm(G, axis=1, keepdims=True))

    def project(self, X, n=4, level=0.0, h=0.0008):
        """Newton steps onto the surface: vertices end up on the sculpt, not near it."""
        X = np.array(X, float)
        for _ in range(n):
            D = self.dist(X) - level
            G = self.grad(X, h)
            X -= G * (D / np.maximum(0.05, (G * G).sum(1)))[:, None] * 0.95
        return X


def spline(A, steps):
    """Catmull-Rom through every row, monotone enough for profiles because stations are close."""
    A = np.asarray(A, float)
    n = len(A)
    out = []
    for i in range(n - 1):
        p0 = A[max(0, i - 1)]
        p1 = A[i]
        p2 = A[i + 1]
        p3 = A[min(n - 1, i + 2)]
        for s in range(steps):
            t = s / steps
            # Finite-difference tangents weighted by chord, so uneven stations do not overshoot.
            h1 = np.linalg.norm(p2[:3] - p1[:3]) + 1e-9
            h0 = np.linalg.norm(p1[:3] - p0[:3]) + 1e-9 if i > 0 else h1
            h2 = np.linalg.norm(p3[:3] - p2[:3]) + 1e-9 if i < n - 2 else h1
            m1 = (p2 - p1) / h1 if i == 0 else ((p1 - p0) / h0 * h1 + (p2 - p1) / h1 * h0) / (h0 + h1)
            m2 = (p2 - p1) / h1 if i == n - 2 else ((p2 - p1) / h1 * h2 + (p3 - p2) / h2 * h1) / (h1 + h2)
            t2, t3 = t * t, t * t * t
            out.append(
                (2 * t3 - 3 * t2 + 1) * p1 + (t3 - 2 * t2 + t) * m1 * h1 + (-2 * t3 + 3 * t2) * p2 + (t3 - t2) * m2 * h1
            )
    out.append(A[-1])
    return np.array(out)


# ----------------------------------------------------------------- meshing --


@njit(cache=True, fastmath=True, parallel=True)
def fill_blocks(D, lo, h, blocks, bs, P, L, flat, off):
    for b in prange(blocks.shape[0]):
        i0, j0, k0 = blocks[b, 0], blocks[b, 1], blocks[b, 2]
        for i in range(i0, min(i0 + bs, D.shape[0])):
            for j in range(j0, min(j0 + bs, D.shape[1])):
                for k in range(k0, min(k0 + bs, D.shape[2])):
                    D[i, j, k] = field(lo[0] + i * h, lo[1] + j * h, lo[2] + k * h, P, L, flat, off)


@njit(cache=True)
def nets(D, lo, h):
    """Surface nets: one vertex in every cell the surface passes, one quad for every crossed edge."""
    nx, ny, nz = D.shape
    idx = np.full((nx, ny, nz), -1, np.int32)
    count = 0
    for i in range(nx - 1):
        for j in range(ny - 1):
            for k in range(nz - 1):
                s = 0
                for c in range(8):
                    if D[i + (c & 1), j + ((c >> 1) & 1), k + ((c >> 2) & 1)] < 0:
                        s += 1
                if s != 0 and s != 8:
                    idx[i, j, k] = count
                    count += 1
    V = np.empty((count, 3))
    for i in range(nx - 1):
        for j in range(ny - 1):
            for k in range(nz - 1):
                m = idx[i, j, k]
                if m < 0:
                    continue
                sx = sy = sz = 0.0
                w = 0
                for a in range(8):
                    for ax in range(3):
                        b = a | (1 << ax)
                        if b == a:
                            continue
                        da = D[i + (a & 1), j + ((a >> 1) & 1), k + ((a >> 2) & 1)]
                        db = D[i + (b & 1), j + ((b >> 1) & 1), k + ((b >> 2) & 1)]
                        if (da < 0) != (db < 0):
                            t = da / (da - db)
                            sx += (a & 1) + (t if ax == 0 else 0.0)
                            sy += ((a >> 1) & 1) + (t if ax == 1 else 0.0)
                            sz += ((a >> 2) & 1) + (t if ax == 2 else 0.0)
                            w += 1
                V[m, 0] = lo[0] + (i + sx / w) * h
                V[m, 1] = lo[1] + (j + sy / w) * h
                V[m, 2] = lo[2] + (k + sz / w) * h
    F = np.empty((count * 3, 4), np.int32)
    nf = 0
    for i in range(1, nx - 1):
        for j in range(1, ny - 1):
            for k in range(1, nz - 1):
                a = D[i, j, k] < 0
                if a != (D[i + 1, j, k] < 0):
                    q = (idx[i, j - 1, k - 1], idx[i, j, k - 1], idx[i, j, k], idx[i, j - 1, k])
                    F[nf] = q if a else q[::-1]
                    nf += 1
                if a != (D[i, j + 1, k] < 0):
                    q = (idx[i - 1, j, k - 1], idx[i - 1, j, k], idx[i, j, k], idx[i, j, k - 1])
                    F[nf] = q if a else q[::-1]
                    nf += 1
                if a != (D[i, j, k + 1] < 0):
                    q = (idx[i - 1, j - 1, k], idx[i, j - 1, k], idx[i, j, k], idx[i - 1, j, k])
                    F[nf] = q if a else q[::-1]
                    nf += 1
    return V, F[:nf]


def mesh_field(f, lo, hi, h, bs=8, slack=2.2):
    """Mesh a field inside a box. Only the blocks near the surface are worked out."""
    P, L = f.arrays()
    lo = np.array(lo, float)
    n = np.ceil((np.array(hi, float) - lo) / h).astype(int) + 1
    n = (n + bs - 1) // bs * bs
    nb = n // bs
    g = np.stack(np.meshgrid(*[np.arange(m) for m in nb], indexing="ij"), -1).reshape(-1, 3)
    mid = lo + (g * bs + (bs - 1) / 2) * h
    d = field_many(mid, P, L, f.flat, f.off)
    near = np.abs(d) < bs * h * slack
    D = np.repeat(np.repeat(np.repeat(d.reshape(nb), bs, 0), bs, 1), bs, 2)
    fill_blocks(D, lo, h, (g[near] * bs).astype(np.int64), bs, P, L, f.flat, f.off)
    V, F = nets(D, lo, h)
    return V, F


# ------------------------------------------------------------------ joints --
#
# The skeleton, in the GLB's axes. Left side only; the right is its mirror.
# An A-pose: arms halfway down, elbows and knees just off straight, so every
# joint already knows which way it folds.

J = {
    "hips": (0.0, 0.945, 0.000),
    "spine": (0.0, 1.055, -0.004),
    "chest": (0.0, 1.205, -0.016),
    "neck": (0.0, 1.462, -0.026),
    "head": (0.0, 1.548, -0.006),
    "head_end": (0.0, 1.775, 0.0),
    "clavicle_L": (0.022, 1.418, 0.018),
    "upperarm_L": (0.188, 1.400, -0.018),
    "forearm_L": (0.3970, 1.1910, -0.0300),
    "hand_L": (0.5710, 1.0140, 0.0230),
    "hand_L_end": (0.7020, 0.8810, 0.0420),
    "thigh_L": (0.092, 0.918, 0.000),
    "shin_L": (0.116, 0.500, 0.014),
    "foot_L": (0.130, 0.083, -0.012),
    "toe_L": (0.142, 0.022, 0.118),
    "toe_L_end": (0.150, 0.014, 0.205),
}
J = {k: np.array(v, float) for k, v in J.items()}


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def frame(x, y):
    """Rows x, y, z: an orthonormal frame with x kept and y made square to it."""
    x = unit(x)
    y = np.asarray(y, float)
    y = unit(y - x * np.dot(x, y))
    return np.array([x, y, np.cross(x, y)])


def turn(v, axis, deg):
    a = unit(axis)
    r = math.radians(deg)
    v = np.asarray(v, float)
    return v * math.cos(r) + np.cross(a, v) * math.sin(r) + a * np.dot(a, v) * (1 - math.cos(r))


# The hand's own axes: along the fingers, out of its back, towards the thumb.
HAND_X = unit(J["hand_L_end"] - J["hand_L"])
HAND_Z = unit(np.array([0.10, 0.10, 1.0]) - HAND_X * np.dot(HAND_X, [0.10, 0.10, 1.0]))
HAND_Y = np.cross(HAND_Z, HAND_X)


# ------------------------------------------------------------------ sculpt --


def sculpt_torso(f):
    """Ribcage, waist and pelvis as one loft, muscles sunk into it."""
    X, Z = (1, 0, 0), (0, 0, 1)
    #        y      half    front  back   box
    rows = [
        (0.800, 0.112, 0.076, 0.084, 2.2),
        (0.850, 0.146, 0.088, 0.104, 2.3),
        (0.900, 0.162, 0.094, 0.116, 2.35),
        (0.950, 0.162, 0.095, 0.112, 2.35),
        (1.000, 0.150, 0.094, 0.097, 2.3),
        (1.050, 0.1410, 0.092, 0.084, 2.3),
        (1.090, 0.1400, 0.093, 0.081, 2.3),
        (1.140, 0.1445, 0.099, 0.086, 2.3),
        (1.200, 0.1540, 0.108, 0.097, 2.3),
        (1.260, 0.1680, 0.115, 0.111, 2.3),
        (1.320, 0.1765, 0.112, 0.121, 2.3),
        (1.370, 0.1670, 0.093, 0.119, 2.2),
        (1.410, 0.1330, 0.068, 0.103, 2.1),
        (1.445, 0.086, 0.050, 0.081, 2.0),
        (1.480, 0.058, 0.042, 0.062, 2.0),
    ]
    f.group(0.0)
    f.loft([(0, y, 0, w, w, a, b, e) for y, w, a, b, e in rows], 0.02, X, Z, sym=MID, caps=(0.05, 0.04), steps=8)
    # Chest: two flat plates, squared at the lower edge, hung from the arms.
    f.ell((0.078, 1.312, 0.060), (0.092, 0.058, 0.044), 0.085, sym=BOTH, R=frame((0.94, 0.24, -0.28), (-0.1, 1, 0.16)), k2=0.030)
    # Lats: the V from behind.
    f.ell((0.104, 1.232, -0.040), (0.056, 0.190, 0.054), 0.100, R=frame((0.97, -0.22, 0.10), (0.24, 1, 0)))
    # Shoulder blades, and the long muscles either side of the spine.
    f.ell((0.086, 1.338, -0.088), (0.052, 0.070, 0.030), 0.085, R=frame((0.95, -0.12, -0.25), (0.16, 1, 0.1)))
    f.cone((0.034, 0.990, -0.062), (0.036, 1.220, -0.076), 0.030, 0.030, 0.050, sym=BOTH, k2=0.02)
    # Trapezius: neck to shoulder in one slope.
    f.cone((0.022, 1.496, -0.034), (0.150, 1.424, -0.030), 0.034, 0.030, 0.07, sym=BOTH, k2=0.03)
    # Collar bones, felt more than seen.
    f.cone((0.024, 1.424, 0.034), (0.155, 1.434, -0.004), 0.0105, 0.0100, 0.040, sym=SIDE)
    # Seat. The shorts hide it, but they hang from it.
    f.ell((0.070, 0.892, -0.060), (0.082, 0.082, 0.066), 0.060, sym=BOTH, k2=0.022)
    # The groove down the back, and the one down the front.
    f.cone((0, 1.00, -0.112), (0, 1.40, -0.146), 0.016, 0.012, 0.060, sym=MID, op=CUT)
    f.cone((0, 1.06, 0.114), (0, 1.33, 0.134), 0.011, 0.011, 0.050, sym=MID, op=CUT)
    # Neck: leans forward, hollow at the nape.
    f.loft(
        [
            (0, 1.420, -0.030, 0.068, 0.068, 0.060, 0.056, 2.0),
            (0, 1.465, -0.026, 0.0570, 0.0570, 0.0540, 0.0540, 2.0),
            (0, 1.510, -0.018, 0.0525, 0.0525, 0.0510, 0.0510, 2.0),
            (0, 1.560, -0.008, 0.0530, 0.0530, 0.0480, 0.0540, 2.0),
            (0, 1.600, -0.004, 0.0540, 0.0540, 0.0460, 0.0580, 2.0),
        ],
        0.045, X, (0, 0.18, 0.98), sym=MID, steps=8,
    )
    f.cone((0.014, 1.440, 0.028), (0.052, 1.598, -0.020), 0.0100, 0.0115, 0.028, sym=BOTH, k2=0.01)
    f.ell((0, 1.528, 0.030), (0.011, 0.015, 0.014), 0.022, sym=MID)


def sculpt_head(f):
    """Simple, calm planes: brow, cheek, jaw, a straight nose, a closed mouth."""
    X, Z = (1, 0, 0), (0, 0, 1)
    f.group(0.026)
    f.ell((0, 1.662, -0.012), (0.0770, 0.0990, 0.0985), 0.01, sym=MID)
    # The mask of the face, brow to chin. Its top sinks into the skull.
    rows = [
        (1.512, 0.018, 0.058, 0.030, 2.1),
        (1.525, 0.0330, 0.0655, 0.045, 2.3),
        (1.545, 0.0470, 0.0685, 0.055, 2.4),
        (1.570, 0.0555, 0.0690, 0.062, 2.4),
        (1.600, 0.0630, 0.0685, 0.062, 2.35),
        (1.630, 0.0675, 0.0670, 0.060, 2.3),
        (1.660, 0.0690, 0.0665, 0.060, 2.3),
        (1.690, 0.0640, 0.0560, 0.060, 2.2),
        (1.715, 0.0520, 0.0400, 0.050, 2.1),
    ]
    f.loft([(0, y, 0.020, w, w, a, b, e) for y, w, a, b, e in rows], 0.030, X, Z, sym=MID, caps=(0.010, 0.02), steps=7)
    # Jaw line and chin.
    f.cone((0.0490, 1.563, 0.002), (0.0160, 1.5215, 0.0730), 0.0125, 0.0110, 0.026, sym=SIDE)
    f.ell((0, 1.5260, 0.0780), (0.0190, 0.0130, 0.0130), 0.022, sym=MID)
    # Cheek bones.
    f.ell((0.0440, 1.6120, 0.0560), (0.0230, 0.0130, 0.0220), 0.045, R=frame((0.82, 0.12, -0.56), (0, 1, 0)))
    # Brow: one soft bar.
    f.cone((0.0090, 1.6545, 0.0800), (0.0470, 1.6570, 0.0625), 0.0080, 0.0066, 0.022, sym=BOTH, k2=0.012)
    # Sockets, then the lids closed down to a squint.
    f.ell((0.0310, 1.6375, 0.0935), (0.0190, 0.0110, 0.0135), 0.018, op=CUT)
    f.ell((0.0315, 1.6365, 0.0700), (0.0160, 0.0110, 0.0130), 0.007)
    # Nose: a straight bridge, a definite tip, small wings, and what holds the tip up.
    f.cone((0, 1.6460, 0.0815), (0, 1.6015, 0.0985), 0.0068, 0.0090, 0.017, sym=MID)
    f.ell((0, 1.5990, 0.1002), (0.0096, 0.0086, 0.0104), 0.010, sym=MID)
    f.ell((0.0102, 1.5970, 0.0910), (0.0072, 0.0068, 0.0110), 0.009, sym=BOTH, k2=0.006)
    f.ell((0, 1.5905, 0.0900), (0.0070, 0.0060, 0.0110), 0.010, sym=MID)
    # Mouth.
    f.ell((0, 1.5700, 0.0848), (0.0235, 0.0050, 0.0080), 0.009, sym=MID)
    f.ell((0, 1.5580, 0.0842), (0.0185, 0.0064, 0.0088), 0.009, sym=MID)
    # Ears.
    R = frame((0.95, 0.05, 0.30), (0.10, 0.97, -0.18))
    f.ell((0.0780, 1.6240, -0.0080), (0.0085, 0.0300, 0.0190), 0.010, R=R)
    f.ell((0.0870, 1.6270, -0.0050), (0.0065, 0.0180, 0.0100), 0.007, op=CUT, R=R)


def sculpt_arm(f):
    a, b, c = J["upperarm_L"], J["forearm_L"], J["hand_L"]
    fwd = np.array([0, 0, 1.0])
    d1, d2 = unit(b - a), unit(c - b)

    def side(d):
        return unit(np.cross(fwd, d))  # up and out: the elbow's own axis

    def fr(d):
        s = side(d)
        return s, unit(np.cross(d, s))

    s1, z1 = fr(d1)
    s2, z2 = fr(d2)
    rows, U, V = [], [], []
    #   along upper arm: t, out(+u), in(-u), front(+v), back(-v)
    for t, o, i, fr_, bk in [
        (-0.06, 0.046, 0.044, 0.048, 0.048),
        (0.16, 0.047, 0.044, 0.050, 0.050),
        (0.34, 0.0440, 0.0420, 0.0510, 0.0500),
        (0.52, 0.0415, 0.0410, 0.0520, 0.0490),
        (0.70, 0.0390, 0.0390, 0.0465, 0.0440),
        (0.86, 0.0385, 0.0385, 0.0385, 0.0390),
        (1.00, 0.0405, 0.0400, 0.0350, 0.0385),
    ]:
        rows.append((*(a + (b - a) * t), o, i, fr_, bk, 2.1))
        U.append(s1)
        V.append(z1)
    U[-1] = unit(s1 + s2)
    V[-1] = unit(z1 + z2)
    for t, o, i, fr_, bk in [
        (0.12, 0.0455, 0.0410, 0.0375, 0.0375),
        (0.26, 0.0470, 0.0420, 0.0380, 0.0365),
        (0.42, 0.0430, 0.0390, 0.0365, 0.0345),
        (0.60, 0.0355, 0.0335, 0.0340, 0.0315),
        (0.80, 0.0265, 0.0260, 0.0300, 0.0285),
        (0.95, 0.0222, 0.0215, 0.0290, 0.0280),
        (1.05, 0.0215, 0.0205, 0.0295, 0.0285),
    ]:
        rows.append((*(b + (c - b) * t), o, i, fr_, bk, 2.15))
        U.append(s2)
        V.append(z2)
    f.group(0.034)
    f.loft(rows, 0.02, np.array(U), np.array(V), sym=SIDE, caps=(0.04, 0.02), steps=4)
    # Deltoid: the cap that makes the shoulder.
    p = a + d1 * 0.042 + s1 * 0.008
    f.ell(p, (0.092, 0.054, 0.060), 0.045, R=np.array([d1, s1, z1]))
    # Biceps and triceps, off centre so the arm has a rhythm.
    f.ell(a + d1 * 0.168 + z1 * 0.018, (0.075, 0.035, 0.036), 0.040, R=np.array([d1, s1, z1]))
    f.ell(a + d1 * 0.142 - z1 * 0.017 + s1 * 0.006, (0.085, 0.038, 0.036), 0.040, R=np.array([d1, s1, z1]))
    # Elbow point.
    f.ell(b - z1 * 0.026 - d1 * 0.004, (0.018, 0.016, 0.014), 0.016, R=np.array([d1, s1, z1]))
    # Forearm: the outer bellies.
    f.ell(b + d2 * 0.070 + s2 * 0.018 + z2 * 0.004, (0.064, 0.029, 0.032), 0.035, R=np.array([d2, s2, z2]))


# Hands a touch larger than life: they talk from nine metres away.
HAND = 1.07


def hand_at(x, y, z):
    return J["hand_L"] + (HAND_X * x + HAND_Y * y + HAND_Z * z) * HAND


def finger(f, base, spread, curl, lens, rads, k=0.006):
    """A chain of bones bent towards the palm. base in hand space; angles in degrees."""
    p = np.array(base, float)
    ang = 0.0
    s = math.radians(spread)
    for i, l in enumerate(lens):
        ang += math.radians(curl[i])
        d = np.array([math.cos(ang) * math.cos(s), -math.sin(ang), math.cos(ang) * math.sin(s)])
        q = p + d * l
        f.cone(hand_at(*p), hand_at(*q), rads[i] * HAND, rads[i + 1] * HAND, k if i == 0 else 0.004)
        p = q
    return hand_at(*p)


def sculpt_hand(f):
    f.group(0.016)
    rows = []
    #   x, thumb side, little side, back, palm
    for x, zt, zl, up, dn, box in [
        (-0.020, 0.0285, 0.0275, 0.0205, 0.0200, 2.2),
        (0.006, 0.0300, 0.0290, 0.0190, 0.0195, 2.3),
        (0.030, 0.0360, 0.0350, 0.0170, 0.0190, 2.5),
        (0.056, 0.0415, 0.0400, 0.0150, 0.0175, 2.6),
        (0.080, 0.0430, 0.0405, 0.0135, 0.0150, 2.6),
        (0.096, 0.0410, 0.0370, 0.0115, 0.0120, 2.5),
    ]:
        rows.append((*hand_at(x, -0.0045 * (x / 0.09) ** 2, 0), zt, zl, up, dn, box))
    f.loft(rows, 0.01, HAND_Z, HAND_Y, sym=SIDE, caps=(0.012, 0.012), steps=4)
    # The ball of the thumb and the heel of the hand.
    f.ell(hand_at(0.034, -0.0105, 0.0255), (0.034, 0.0130, 0.0165), 0.014, R=np.array([unit(HAND_X * 0.9 + HAND_Z * 0.42), HAND_Y, unit(HAND_Z * 0.9 - HAND_X * 0.42)]))
    f.ell(hand_at(0.040, -0.0105, -0.0230), (0.036, 0.0110, 0.0140), 0.014, R=np.array([HAND_X, HAND_Y, HAND_Z]))
    f.group(0.007)
    f.tips = [finger(f, (0.086, -0.0035, 0.0320), 7, (10, 16, 12), (0.040, 0.026, 0.020), (0.0112, 0.0102, 0.0094, 0.0082))]
    f.group(0.007)
    f.tips.append(finger(f, (0.090, -0.0030, 0.0110), 1.5, (12, 18, 14), (0.044, 0.029, 0.021), (0.0114, 0.0104, 0.0096, 0.0084)))
    f.group(0.007)
    f.tips.append(finger(f, (0.087, -0.0035, -0.0098), -4, (15, 20, 15), (0.040, 0.027, 0.020), (0.0110, 0.0100, 0.0092, 0.0080)))
    f.group(0.007)
    f.tips.append(finger(f, (0.079, -0.0045, -0.0285), -11, (18, 22, 16), (0.032, 0.020, 0.018), (0.0100, 0.0090, 0.0084, 0.0074)))
    f.group(0.010)
    # Thumb: out to the side and a little under.
    p = np.array([0.022, -0.0100, 0.0270])
    for d, l, r0, r1 in [((0.66, -0.24, 0.72), 0.042, 0.0145, 0.0122), ((0.83, -0.24, 0.50), 0.030, 0.0120, 0.0110), ((0.92, -0.22, 0.32), 0.024, 0.0108, 0.0088)]:
        q = p + unit(d) * l
        f.cone(hand_at(*p), hand_at(*q), r0 * HAND, r1 * HAND, 0.005)
        p = q
    f.tips.append(hand_at(*p))


def sculpt_leg(f):
    a, b, c = J["thigh_L"], J["shin_L"], J["foot_L"]
    X = unit([1, 0.0, 0.0])
    rows = []
    #    t, outer(+x), inner(-x), front, back
    for t, o, i, fr_, bk, e in [
        (-0.06, 0.074, 0.074, 0.076, 0.084, 2.2),
        (0.08, 0.082, 0.080, 0.085, 0.092, 2.2),
        (0.20, 0.083, 0.077, 0.088, 0.090, 2.2),
        (0.36, 0.0780, 0.0700, 0.0870, 0.0800, 2.15),
        (0.52, 0.0690, 0.0615, 0.0800, 0.0690, 2.15),
        (0.70, 0.0585, 0.0550, 0.0680, 0.0580, 2.1),
        (0.86, 0.0505, 0.0510, 0.0550, 0.0510, 2.1),
        (1.00, 0.0495, 0.0510, 0.0500, 0.0470, 2.2),
    ]:
        rows.append((*(a + (b - a) * t), o, i, fr_, bk, e))
    for t, o, i, fr_, bk, e in [
        (0.10, 0.0480, 0.0490, 0.0465, 0.0500, 2.2),
        (0.22, 0.0505, 0.0500, 0.0435, 0.0620, 2.1),
        (0.34, 0.0510, 0.0495, 0.0415, 0.0670, 2.1),
        (0.48, 0.0455, 0.0435, 0.0390, 0.0590, 2.1),
        (0.62, 0.0375, 0.0355, 0.0350, 0.0455, 2.1),
        (0.78, 0.0300, 0.0290, 0.0320, 0.0375, 2.1),
        (0.92, 0.0285, 0.0285, 0.0325, 0.0370, 2.1),
        (1.02, 0.0305, 0.0315, 0.0360, 0.0400, 2.1),
    ]:
        rows.append((*(b + (c - b) * t), o, i, fr_, bk, e))
    f.group(0.040)
    f.loft(rows, 0.02, X, (0, 0, 1), sym=SIDE, caps=(0.07, 0.03), steps=6)
    # Teardrop muscle inside the knee, and the longer one outside.
    f.ell((0.082, 0.578, 0.034), (0.030, 0.056, 0.032), 0.050)
    f.ell((0.142, 0.615, 0.022), (0.028, 0.080, 0.036), 0.050)
    # Knee cap and the bump under it.
    f.ell((0.116, 0.507, 0.046), (0.0270, 0.0310, 0.0190), 0.026)
    f.ell((0.117, 0.450, 0.044), (0.0140, 0.0220, 0.0120), 0.026)
    # Calf: the inner head lower and rounder, the outer higher.
    f.ell((0.100, 0.364, -0.032), (0.030, 0.084, 0.036), 0.040, R=frame((1, 0.0, 0.1), (0.03, 1, 0.06)))
    f.ell((0.142, 0.382, -0.026), (0.028, 0.080, 0.036), 0.040)
    # Shin bone's edge.
    f.cone((0.113, 0.430, 0.035), (0.122, 0.160, 0.013), 0.0140, 0.0120, 0.030)
    # The tendons that make the hollow behind the knee.
    f.cone((0.084, 0.620, -0.034), (0.082, 0.450, -0.026), 0.0150, 0.0120, 0.036)
    f.cone((0.150, 0.620, -0.030), (0.150, 0.450, -0.020), 0.0140, 0.0120, 0.036)
    # Ankle bones; the outer one sits lower and further back.
    f.ell((0.1035, 0.0930, -0.0070), (0.0110, 0.0145, 0.0150), 0.014)
    f.ell((0.1580, 0.0810, -0.0160), (0.0105, 0.0145, 0.0140), 0.014)
    # Achilles.
    f.cone((0.129, 0.200, -0.036), (0.129, 0.050, -0.050), 0.0120, 0.0130, 0.034)


FOOT_Z = unit((J["toe_L"] - J["foot_L"]) * [1, 0, 1])
FOOT_X = np.array([FOOT_Z[2], 0, -FOOT_Z[0]])


def foot_at(x, y, z):
    """x outwards, y up from the ground, z towards the toes, from under the ankle."""
    p = J["foot_L"] * [1, 0, 1] + FOOT_X * x + FOOT_Z * z
    p[1] = y
    return p


def sculpt_foot(f):
    f.group(0.022)
    rows = []
    #   z, height of the axis, outer, inner, up, down, box
    for z, y, o, i, up, dn, e in [
        (-0.036, 0.034, 0.0305, 0.0305, 0.030, 0.036, 2.2),
        (-0.010, 0.040, 0.0325, 0.0320, 0.040, 0.042, 2.2),
        (0.025, 0.044, 0.0340, 0.0330, 0.040, 0.046, 2.2),
        (0.060, 0.037, 0.0390, 0.0370, 0.033, 0.040, 2.25),
        (0.095, 0.027, 0.0440, 0.0420, 0.0250, 0.031, 2.3),
        (0.122, 0.0190, 0.0465, 0.0455, 0.0190, 0.024, 2.4),
        (0.146, 0.0145, 0.0450, 0.0450, 0.0135, 0.019, 2.4),
    ]:
        rows.append((*foot_at(0, y, z), o, i, up, dn, e))
    f.loft(rows, 0.015, FOOT_X, (0, 1, 0), sym=SIDE, caps=(0.028, 0.014), steps=4)
    f.ell(foot_at(0, 0.030, -0.038), (0.0305, 0.034, 0.030), 0.012, R=np.array([FOOT_X, [0, 1, 0], FOOT_Z]))
    # Ball of the big toe.
    f.ell(foot_at(-0.0330, 0.0175, 0.118), (0.0170, 0.0175, 0.0240), 0.014, R=np.array([FOOT_X, [0, 1, 0], FOOT_Z]))
    toes = [
        (-0.0310, 0.0165, 0.140, -0.0285, 0.0125, 0.194, 0.0150, 0.0132),
        (-0.0080, 0.0150, 0.146, -0.0050, 0.0110, 0.192, 0.0112, 0.0098),
        (0.0095, 0.0140, 0.142, 0.0120, 0.0100, 0.182, 0.0106, 0.0094),
        (0.0245, 0.0130, 0.134, 0.0270, 0.0095, 0.169, 0.0102, 0.0090),
        (0.0385, 0.0120, 0.121, 0.0405, 0.0090, 0.152, 0.0100, 0.0088),
    ]
    for x0, y0, z0, x1, y1, z1, r0, r1 in toes:
        f.group(0.007)
        f.cone(foot_at(x0, y0, z0), foot_at(x1, y1, z1), r0, r1, 0.004)


def sculpt_body():
    f = Field(flat=0.010)
    sculpt_torso(f)
    sculpt_head(f)
    sculpt_arm(f)
    sculpt_hand(f)
    sculpt_leg(f)
    sculpt_foot(f)
    return f


# ----------------------------------------------------------------- clothes --


def fold(f, base, a, b, depth, r, k, n=4):
    """A groove pressed into the cloth from a to b: laid along the surface, never through it."""
    a, b = np.array(a, float), np.array(b, float)
    P = np.array([a + (b - a) * t for t in np.linspace(0, 1, n + 1)])
    P = base.project(P, 8)
    N = base.normals(P, 0.004)
    t = np.linspace(0, 1, n + 1)
    # Deepest at a third of the way, gone at both ends.
    d = depth * np.sin(np.pi * np.clip(t * 0.86 + 0.10, 0, 1)) ** 0.8
    C = P + N * (r - d)[:, None]
    for i in range(n):
        f.cone(C[i], C[i + 1], r, r, k if i == 0 else k, op=CUT)


def sculpt_vest():
    """Rash vest: the body's own shape a few millimetres out, with a collar and a loose hem."""
    f = Field(off=0.0042)
    sculpt_torso(f)
    sculpt_arm(f)
    X, Z = (1, 0, 0), (0, 0, 1)
    f.group(0.06)
    # Below the ribs it hangs free of the waist and over the shorts.
    rows = [
        (1.130, 0.124, 0.084, 0.070, 2.3),
        (1.080, 0.140, 0.094, 0.082, 2.3),
        (1.030, 0.1500, 0.098, 0.099, 2.3),
        (0.985, 0.1605, 0.102, 0.116, 2.35),
        (0.940, 0.1690, 0.106, 0.128, 2.4),
        (0.900, 0.1725, 0.109, 0.133, 2.4),
        (0.860, 0.1740, 0.111, 0.135, 2.4),
    ]
    f.loft([(0, y, 0, w, w, a, b, e) for y, w, a, b, e in rows], 0.02, X, Z, sym=MID, caps=(0.04, 0.03), steps=8)
    # A short stand-up collar.
    f.group(0.018)
    f.loft(
        [
            (0, 1.440, -0.028, 0.0660, 0.0660, 0.0600, 0.0620, 2.0),
            (0, 1.462, -0.0265, 0.0600, 0.0600, 0.0565, 0.0575, 2.0),
            (0, 1.490, -0.0225, 0.0560, 0.0560, 0.0540, 0.0550, 2.0),
        ],
        0.01, X, unit((0, 0.18, 0.98)), sym=MID,
    )
    return f


def fold_vest(f):
    # Slack above the hem, pulled towards the hip bones; a little at the arm holes.
    base = Field(off=f.off)
    base.parts, base.lofts = list(f.parts), list(f.lofts)
    f.gk = 0.0
    for a, b, d, r in [
        ((0.140, 1.090, 0.050), (0.040, 1.030, 0.110), 0.0045, 0.013),
        ((0.150, 1.050, 0.020), (0.090, 0.985, 0.104), 0.0050, 0.013),
        ((0.150, 1.080, -0.030), (0.040, 1.050, -0.100), 0.0045, 0.013),
        ((0.158, 1.035, -0.030), (0.060, 1.000, -0.120), 0.0055, 0.014),
        ((0.168, 0.990, -0.010), (0.110, 0.955, -0.110), 0.0045, 0.013),
        ((0.168, 1.300, 0.050), (0.100, 1.240, 0.100), 0.0030, 0.012),
        ((0.150, 1.290, -0.080), (0.080, 1.230, -0.110), 0.0035, 0.012),
    ]:
        fold(f, base, a, b, d, r, 0.020)
    return f


def sculpt_shorts():
    """Board shorts to just above the knee: stiff cloth, room in the leg, a square hem."""
    f = Field()
    X, Z = (1, 0, 0), (0, 0, 1)
    f.group(0.0)
    rows = [
        (0.812, 0.052, 0.060, 0.070, 2.1),
        (0.835, 0.096, 0.084, 0.096, 2.2),
        (0.862, 0.138, 0.096, 0.113, 2.2),
        (0.892, 0.160, 0.100, 0.122, 2.3),
        (0.930, 0.163, 0.099, 0.121, 2.35),
        (0.970, 0.155, 0.0960, 0.109, 2.3),
        (1.005, 0.145, 0.0940, 0.096, 2.3),
        (1.040, 0.137, 0.0920, 0.086, 2.3),
    ]
    f.loft([(0, y, 0, w, w, a, b, e) for y, w, a, b, e in rows], 0.02, X, Z, sym=MID, caps=(0.030, 0.02), steps=8)
    f.ell((0.071, 0.886, -0.058), (0.084, 0.084, 0.070), 0.07, sym=BOTH, k2=0.04)
    a, b = np.array([0.090, 0.935, 0.002]), np.array([0.118, 0.520, 0.006])
    legs = []
    for t, o, i, fr_, bk, e in [
        (0.00, 0.070, 0.080, 0.080, 0.088, 2.2),
        (0.16, 0.084, 0.082, 0.092, 0.099, 2.25),
        (0.34, 0.0885, 0.080, 0.0975, 0.100, 2.25),
        (0.52, 0.0865, 0.0770, 0.0960, 0.0930, 2.3),
        (0.70, 0.0850, 0.0765, 0.0950, 0.0890, 2.35),
        (0.86, 0.0860, 0.0780, 0.0965, 0.0895, 2.4),
        (1.00, 0.0870, 0.0790, 0.0980, 0.0905, 2.4),
    ]:
        legs.append((*(a + (b - a) * t), o, i, fr_, bk, e))
    f.group(0.060)
    f.loft(legs, 0.03, X, Z, sym=BOTH, caps=(0.06, 0.03), steps=7, k2=0.012)
    base = Field()
    base.parts, base.lofts = list(f.parts), list(f.lofts)
    # Folds: from the crotch outwards in front, under the seat behind, and
    # long soft ones falling to the hem.
    for p, q, d, r in [
        ((0.030, 0.872, 0.100), (0.150, 0.818, 0.086), 0.0065, 0.016),
        ((0.030, 0.838, 0.092), (0.128, 0.748, 0.096), 0.0070, 0.017),
        ((0.060, 0.905, 0.106), (0.165, 0.885, 0.050), 0.0050, 0.015),
        ((0.034, 0.806, -0.100), (0.150, 0.826, -0.094), 0.0085, 0.018),
        ((0.046, 0.768, -0.100), (0.150, 0.776, -0.086), 0.0060, 0.016),
        ((0.186, 0.800, 0.026), (0.206, 0.560, 0.036), 0.0065, 0.018),
        ((0.190, 0.760, -0.036), (0.200, 0.560, -0.052), 0.0065, 0.018),
        ((0.096, 0.720, 0.100), (0.080, 0.560, 0.104), 0.0065, 0.018),
        ((0.128, 0.710, -0.098), (0.144, 0.560, -0.090), 0.0065, 0.018),
        ((0.060, 0.700, -0.076), (0.056, 0.560, -0.070), 0.0055, 0.016),
        ((0.150, 0.690, 0.090), (0.166, 0.560, 0.086), 0.0050, 0.016),
    ]:
        fold(f, base, p, q, d, r, 0.022)
    return f


# -------------------------------------------------------------------- hair --

SKULL = (np.array([0, 1.662, -0.012]), np.array([0.0785, 0.1010, 0.1005]))


def hair_ring(phi, y):
    """Where the head of hair lies at a height: on the skull, then falling free past the ears."""
    c, r = SKULL
    s, k = math.sin(phi), math.cos(phi)
    t = (y - c[1]) / r[1]
    ys = max(-0.12, t)
    m = math.sqrt(max(0.0, 1 - min(0.999, ys) ** 2)) if ys > 0 else 1.0
    R = m / math.sqrt((s / r[0]) ** 2 + (k / r[2]) ** 2)
    if t < -0.12:
        # Below the ears: hangs, drawn in a little at the neck, out again on the shoulders.
        d = (-0.12 - t) * r[1]
        R = R - 0.010 * smooth(0.0, 0.07, d) + 0.016 * smooth(0.10, 0.19, d)
    return np.array([s * R, y, c[2] + k * R]), R


def smooth(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


# A lock across, ridge outwards: (across, out), in shares of its half width and its thickness.
BROAD = np.array([(-1.0, 0.0), (-0.62, 0.64), (0.0, 1.0), (0.62, 0.64), (1.0, 0.0), (0.0, -0.45)])
SLIM = np.array([(-1.0, 0.0), (-0.42, 0.86), (0.42, 0.86), (1.0, 0.0), (0.0, -0.45)])


def leaf(t, lead):
    """How wide a lock is along itself: drawn in at the root, broad early, a real point at the end."""
    return (lead + (1 - lead) * smooth(0, 0.34, t)) * (1 - max(0.0, (t - 0.46) / 0.54) ** 1.85)


def lock(f, pts, width, thick, roll=0.0, lead=0.55, tone=0.0, layer=0, k=0.004, slim=False):
    """
    One lock of hair. pts: (azimuth deg from the face, 90 = his left; height;
    distance off the head). `roll` turns it about its own length, so that one
    edge is lifted over its neighbour, the way shingles lie.
    """
    P = []
    for az, y, off in pts:
        phi = math.radians(az)
        p, _ = hair_ring(phi, y)
        out = p - np.array([0, p[1], SKULL[0][2]])
        if y > SKULL[0][1]:
            out = (p - SKULL[0]) / SKULL[1] ** 2
        # In front it lies on his forehead and his temples; behind, on a rounder head than his own.
        brow = 1 - smooth(52, 84, abs((az + 180) % 360 - 180))
        if brow > 0:
            d = unit(p - SKULL[0])
            r = np.linspace(0.05, 0.13, 161)
            skin = r[np.nonzero(f.skin.dist(SKULL[0] + d * r[:, None]) < 0)[0][-1]]
            p = p + (SKULL[0] + d * skin - p) * brow
        P.append(p + unit(out) * off)
    dense = spline(np.hstack([np.array(P), np.zeros((len(P), 1))]), 8)[:, :3]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(dense, axis=0), axis=1))]
    long_ = s[-1]
    want = np.linspace(0, 1, 25)
    C = np.stack([np.interp(want, s / long_, dense[:, i]) for i in range(3)], 1)
    # The path is drawn by a few points; a lock has no corners.
    for _ in range(3):
        C[1:-1] = 0.25 * C[:-2] + 0.5 * C[1:-1] + 0.25 * C[2:]
    T = unit_rows(np.gradient(C, axis=0))
    U, V = np.empty_like(C), np.empty_like(C)
    for i, t in enumerate(want):
        o = C[i] - np.array([0, min(C[i][1], SKULL[0][1] + 0.02), SKULL[0][2]])
        n = unit(o - T[i] * np.dot(o, T[i]))
        u = np.cross(T[i], n)
        r = math.radians(roll * (0.30 + 0.70 * math.sin(math.pi * min(1.0, t * 1.15))))
        U[i], V[i] = u * math.cos(r) + n * math.sin(r), n * math.cos(r) - u * math.sin(r)
    w = np.array([width * leaf(t, lead) for t in want])
    # It comes out of the skin as a wedge, and ends as one.
    h = np.array([thick * (0.12 + 0.88 * smooth(0, 0.20, t)) * (1 - 0.88 * max(0.0, (t - 0.50) / 0.50) ** 1.6) for t in want])
    # The same lock as a part of the field, for what it shades and what it hides.
    q = slice(None, None, 2)
    rows = [(*C[i], max(0.0016, w[i]), max(0.0016, w[i]), max(0.0014, h[i]), max(0.0012, h[i] * 0.5), 1.6) for i in range(len(want))]
    f.loft(rows[q], k, U[q], V[q], sym=MID, caps=(0.006, 0.003), steps=2)
    f.locks.append((C, U, V, w, h, long_, tone, layer, slim))


def lock_meshes(f):
    """Every lock as it is seen: a few points round, a ridge down its back, a point at the end."""
    want = np.linspace(0, 1, 25)
    Vs, Fs, Ns, Qs, UVs = [], [], [], [], []
    base = 0
    lane = 0.0
    for i, (C, U, V, w, h, long_, tone, layer, slim) in enumerate(f.locks):
        cross = SLIM if slim else BROAD
        n = len(cross)
        G = C[:, None] + U[:, None] * (w[:, None] * cross[:, 0])[..., None] + V[:, None] * (h[:, None] * cross[:, 1])[..., None]
        # The way each point faces is read off the fine shape, so few rings still shade as one curve.
        along = np.gradient(G, axis=0)
        around = np.roll(G, -1, 1) - np.roll(G, 1, 1)
        N = np.cross(along, around)
        N *= np.sign((N[:, n // 2 - (n == 5)] * V).sum(1))[:, None, None]
        N = unit_rows(N.reshape(-1, 3)).reshape(N.shape)
        # Half of it is the lock's own roundness, half the head it lies on: or it is a bundle of ropes in the light.
        N = np.where((cross[:, 1] >= 0)[None, :, None], N * 0.58 + V[:, None] * 0.42, N)
        # Rings where it bends, not where it runs straight.
        T = unit_rows(np.gradient(C, axis=0))
        bend = np.linalg.norm(np.gradient(T, axis=0), axis=1)
        pace = np.r_[0, np.cumsum(1 / 24 + 0.16 * (bend[1:] + bend[:-1]) / 2)]
        m = int(np.clip(round(long_ / (0.032 if layer else 0.040)), 5, 10))
        ring = np.interp(np.linspace(0, 1, m + 1)[:-1] ** 0.94, pace / pace[-1], want)
        pick = lambda A: np.stack([np.interp(ring, want, A.reshape(len(want), -1)[:, c]) for c in range(A[0].size)], 1).reshape(m, *A.shape[1:])
        X = np.vstack([pick(G).reshape(-1, 3), C[-1]])
        M = np.vstack([unit_rows(pick(N).reshape(-1, 3)), unit(V[-1] + T[-1])])
        tip = m * n
        quads = [(r * n + j, r * n + (j + 1) % n, (r + 1) * n + (j + 1) % n, (r + 1) * n + j) for j in range(n) for r in range(m - 1)]
        F = [t for a, b, c, d in quads for t in ((a, b, c), (a, c, d))]
        F = np.array(F + [((m - 1) * n + j, (m - 1) * n + (j + 1) % n, tip) for j in range(n)])
        g = np.cross(X[F[:, 1]] - X[F[:, 0]], X[F[:, 2]] - X[F[:, 0]])
        flip = (g * M[F].mean(1)).sum(1) < 0
        F[flip] = F[flip][:, ::-1]
        ww = np.interp(ring, want, w)
        across = np.where(cross[:, 1] < 0, 0.0, cross[:, 0])
        Q = np.stack([np.repeat(ring, n), np.tile(across, m), np.full(m * n, float(i)), np.full(m * n, float(layer))], 1)
        # Both faces of a lock wear one strip of the picture; it is laid out flat, in metres.
        wide = float(ww.max())
        UV = np.stack([(ww[:, None] * across + lane + wide).ravel(), np.repeat(ring * long_, n)], 1)
        Vs.append(X)
        Fs.append(F + base)
        Ns.append(M)
        Qs.append(np.vstack([Q, [1.0, 0.0, float(i), float(layer)]]))
        UVs.append(np.vstack([UV, [lane + wide, long_]]))
        lane += 2 * wide + 0.004
        base += len(X)
    return np.vstack(Vs), np.vstack(Fs), np.vstack(Ns), np.vstack(Qs), np.vstack(UVs)


def sculpt_cap(f):
    """The mass under the locks, open at the face: where two locks part one sees hair, not skin."""
    c, r = SKULL
    f.group(0.0)
    f.ell(c + [0, 0.002, -0.004], r + 0.0050, 0.01, sym=MID)
    f.ell(c + [0, 0.006, -0.012], r + [0.0060, 0.0060, 0.0045], 0.01, sym=MID)
    f.ell(*FACE[0], 0.004, sym=MID, op=CUT)
    f.ell(*FACE[1], 0.006, sym=MID, op=CUT)
    f.loft([(0, 1.625, -0.050, 0.066, 0.066, 0.030, 0.062, 2.2), (0, 1.570, -0.050, 0.060, 0.060, 0.022, 0.056, 2.2), (0, 1.510, -0.056, 0.052, 0.052, 0.014, 0.046, 2.2)], 0.02, (1, 0, 0), (0, 0, 1), sym=MID, caps=(0.02, 0.03))


# What the cap leaves open: his face, and the front of his ears.
FACE = ((0, 1.632, 0.124), (0.0860, 0.1130, 0.1020)), ((0, 1.560, 0.050), (0.0990, 0.0920, 0.0840))


def hairline(X):
    """How far behind his hairline, m."""
    return np.minimum(*((np.linalg.norm((X - np.array(c)) / np.array(r), axis=1) - 1) * 0.095 for c, r in FACE))


def sculpt_hair():
    """
    To the shoulders, salt and sun. He is always going fast, so it is thrown
    back from the brow, over the crown and down behind in broad locks that lie
    over each other; a few have got away.
    """
    f = Field(off=-0.0006)
    f.locks = []
    f.skin = Field()
    sculpt_head(f.skin)
    rng = np.random.default_rng(7)
    sculpt_cap(f)

    def j(a):
        return rng.uniform(-a, a)

    # The longest, from the middle of the skull to the shoulders. They swing
    # one way and back again, and flick away from his neck at the end: most
    # of them, or it would look combed.
    for i, az in enumerate(np.linspace(100, 260, 9)):
        s = (az - 180) / 80
        w = 1 if i % 2 else -1
        flick = (1 if s >= 0 else -1) * (-0.7 if i % 3 == 1 else 1)
        L = 1.436 + 0.026 * abs(s) + (0.018 if i % 3 == 1 else 0.0) + j(0.006)
        lock(f, [
            (az, 1.678, 0.001), (az - flick * 3, 1.630, 0.006), (az - flick * 5 + j(2), 1.574, 0.007), (az - flick * 2, 1.522, 0.010),
            (az + flick * 5, 1.478, 0.018), (az + flick * 14 + j(3), L, 0.034 + 0.008 * (i % 2)),
        ], 0.0276 + j(0.0022), 0.0098, roll=11 * w, tone=j(0.10) - 0.05, layer=0, slim=True)
    # Over them, from the crown to the nape.
    for i, az in enumerate((96, 119, 142, 164, 187, 209, 231, 252, 268)):
        s = (az - 180) / 80
        w = -1 if i % 2 else 1
        flick = (1 if s >= 0 else -1) * (-0.8 if i % 3 == 2 else 1)
        L = 1.500 + 0.016 * (i % 3) + j(0.006)
        lock(f, [
            (az * 0.6 + 72, 1.748, 0.002), (az - flick * 1, 1.708, 0.011), (az - flick * 4, 1.652, 0.016), (az - flick * 3 + j(2), 1.598, 0.017),
            (az + flick * 3, 1.548, 0.023), (az + flick * 12 + j(3), L, 0.040 + 0.007 * (i % 2)),
        ], 0.0282 + j(0.0022), 0.0102, roll=-12 * w, tone=j(0.10) - 0.01, layer=1, slim=True)
    # From the brow, over, and down behind. Told for his left; his right is the
    # same thing gone a little differently. Each lies over the one below it.
    for side in (1, -1):
        o = 0 if side > 0 else 1
        for i, (pts, wide) in enumerate([
            ([(71, 1.6540, -0.004), (79, 1.6660, 0.006), (90, 1.6560, 0.012), (96, 1.6220, 0.014), (95, 1.5720, 0.014), (90, 1.5220, 0.018), (96, 1.4740, 0.032)], 0.0205),
            ([(57, 1.6880, -0.004), (67, 1.7020, 0.008), (84, 1.7030, 0.015), (100, 1.6800, 0.018), (107, 1.6340, 0.018), (107, 1.5780, 0.020), (103, 1.5250, 0.025), (113, 1.4800, 0.041)], 0.0245),
            ([(41, 1.7080, -0.004), (52, 1.7250, 0.009), (76, 1.7330, 0.017), (103, 1.7180, 0.020), (118, 1.6790, 0.021), (123, 1.6200, 0.023), (123, 1.5620, 0.027), (134, 1.5100, 0.045)], 0.0270),
            ([(25, 1.7190, -0.004), (34, 1.7390, 0.010), (64, 1.7510, 0.018), (106, 1.7440, 0.022), (132, 1.7100, 0.025), (141, 1.6500, 0.027), (143, 1.5900, 0.031), (154, 1.5380, 0.049)], 0.0280),
            ([(8, 1.7240, -0.004), (14, 1.7460, 0.010), (44, 1.7610, 0.018), (108, 1.7610, 0.023), (147, 1.7300, 0.027), (158, 1.6700, 0.029), (162, 1.6120, 0.033), (171, 1.5600, 0.050)], 0.0275),
        ]):
            m = len(pts) - 1
            P = [(side * (az + (5 * o + j(3)) * q / m), y + (0.010 * o * (-1) ** i + j(0.005)) * q / m, off + (0.0035 * (i % 2) + j(0.0015)) * min(1, q)) for q, (az, y, off) in enumerate(pts)]
            lock(f, P, wide * 1.28 + j(0.0014), 0.0100, roll=9 * side, lead=0.70, tone=j(0.09) + 0.02, layer=2)
    # The crown: what grows from the top of his head and falls straight back, over the place where the two sides meet.
    lock(f, [(140, 1.7620, 0.006), (168, 1.7560, 0.020), (177, 1.7230, 0.030), (178, 1.6680, 0.034), (174, 1.6120, 0.038), (166, 1.5580, 0.054)], 0.0315, 0.0100, roll=8, tone=0.05, layer=2)
    lock(f, [(222, 1.7600, 0.006), (200, 1.7520, 0.018), (193, 1.7160, 0.027), (192, 1.6640, 0.031), (196, 1.6080, 0.036), (206, 1.5600, 0.052)], 0.0300, 0.0100, roll=-8, tone=-0.02, layer=2)
    # The fringe: from a parting on his left, across the brow to the other temple; and what falls on this side of it.
    lock(f, [(22, 1.7330, -0.003), (8, 1.7360, 0.009), (352, 1.7270, 0.013), (335, 1.7060, 0.013), (320, 1.6760, 0.012), (309, 1.6390, 0.012), (303, 1.5980, 0.015), (305, 1.5600, 0.027)], 0.0220, 0.0092, roll=-9, lead=0.5, tone=-0.04, layer=3)
    lock(f, [(29, 1.7380, -0.003), (15, 1.7430, 0.012), (358, 1.7350, 0.018), (342, 1.7130, 0.018), (330, 1.6820, 0.016), (322, 1.6480, 0.015), (319, 1.6160, 0.021)], 0.0175, 0.0085, roll=-11, lead=0.5, tone=0.03, layer=3)
    lock(f, [(27, 1.7340, -0.003), (41, 1.7300, 0.010), (56, 1.7080, 0.013), (68, 1.6760, 0.013), (75, 1.6360, 0.014), (78, 1.5920, 0.017), (74, 1.5540, 0.028)], 0.0200, 0.0092, roll=10, lead=0.5, tone=0.00, layer=3)
    # And a few that stand off it, for the wind and the light to find.
    lock(f, [(118, 1.7000, 0.020), (128, 1.6500, 0.034), (124, 1.6000, 0.038), (134, 1.5500, 0.055)], 0.0100, 0.0055, roll=-10, lead=0.5, tone=0.14, layer=3, slim=True)
    lock(f, [(238, 1.6900, 0.022), (228, 1.6400, 0.035), (234, 1.5900, 0.039), (222, 1.5380, 0.056)], 0.0100, 0.0055, roll=10, lead=0.5, tone=0.12, layer=3, slim=True)
    lock(f, [(178, 1.5700, 0.022), (186, 1.5200, 0.030), (180, 1.4750, 0.036), (190, 1.4300, 0.056)], 0.0110, 0.0055, roll=8, lead=0.5, tone=0.10, layer=3, slim=True)
    return f


# --------------------------------------------------------------- game mesh --


def bm_of(V, F):
    import bmesh
    import bpy

    me = bpy.data.meshes.new("tmp")
    V = np.asarray(V, np.float32)
    F = np.asarray(F, np.int32)
    n, k = F.shape
    me.vertices.add(len(V))
    me.vertices.foreach_set("co", V.ravel())
    me.loops.add(n * k)
    me.loops.foreach_set("vertex_index", F.ravel())
    me.polygons.add(n)
    me.polygons.foreach_set("loop_start", (np.arange(n) * k).astype(np.int32))
    me.update(calc_edges=True)
    bm = bmesh.new()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)
    return bm


def arrays_of(bm):
    import bmesh

    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.verts.index_update()
    V = np.array([v.co[:] for v in bm.verts], float)
    F = np.array([[v.index for v in f.verts] for f in bm.faces], int)
    return V, F


def clip(V, F, planes):
    """Cut a mesh by planes. Each: (point, normal, where or None, bow or nothing). What lies behind a normal goes."""
    import bmesh

    bm = bm_of(V, F)
    for p, n, where, *bow in planes:
        for v in bm.verts if bow else ():
            v.co.y -= bow[0] * min(abs(v.co.x), 0.1) ** 2
        faces = [f for f in bm.faces if where is None or where(f.calc_center_median())]
        # Each once, in the mesh's own order. A set would hand them over in the
        # order they lie in memory, which is another one every time this is run.
        geom = dict.fromkeys(x for f in faces for x in (f, *f.edges, *f.verts))
        bmesh.ops.bisect_plane(bm, geom=list(geom), dist=1e-6, plane_co=p, plane_no=n, clear_inner=True)
        for v in bm.verts if bow else ():
            v.co.y += bow[0] * min(abs(v.co.x), 0.1) ** 2
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    V, F = arrays_of(bm)
    bm.free()
    return biggest(V, F)


def biggest(V, F):
    """Keep the largest connected piece."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    n = len(V)
    a = np.r_[F[:, 0], F[:, 1], F[:, 2]]
    b = np.r_[F[:, 1], F[:, 2], F[:, 0]]
    _, lab = connected_components(coo_matrix((np.ones(len(a)), (a, b)), shape=(n, n)), directed=False)
    big = np.argmax(np.bincount(lab[F[:, 0]]))
    return compact(V, F[lab[F[:, 0]] == big])


def sound(V, F):
    """Without triangles that are lines, and without the same one twice."""
    a = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
    F = F[a > 1e-11]
    _, i = np.unique(np.sort(F, 1), axis=0, return_index=True)
    return F[np.sort(i)]


def compact(V, F):
    used = np.unique(F)
    m = np.full(len(V), -1)
    m[used] = np.arange(len(used))
    return V[used], m[F]


def borders(F, n):
    """Mask of the vertices on an open edge, and those edges, wound as their faces are."""
    e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    k = np.sort(e, 1)
    _, inv, cnt = np.unique(k, axis=0, return_inverse=True, return_counts=True)
    open_ = e[cnt[inv.ravel()] == 1]
    m = np.zeros(n, bool)
    m[open_.ravel()] = True
    return m, open_


def thin(V, F, target, size, grip=0.004):
    """
    Down to about `target` triangles. `size` is the edge length wanted at
    each vertex, m; `grip` says how much that counts against keeping the shape.
    """
    import bpy

    bm = bm_of(V, F)
    me = bpy.data.meshes.new("thin")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("thin", me)
    bpy.context.scene.collection.objects.link(ob)
    g = ob.vertex_groups.new(name="free")
    # The decimator adds length * (1 - weight) to an edge's cost, so a weight
    # that falls as 1 / size makes edges of the wanted length cost the same.
    w = 1.0 - np.clip(size.min() / size, 0.02, 1.0)
    q = np.round(w * 60).astype(int)
    for i in range(61):
        idx = np.nonzero(q == i)[0]
        if len(idx):
            g.add(idx.tolist(), max(0.001, i / 60), "REPLACE")
    m = ob.modifiers.new("d", "DECIMATE")
    m.ratio = min(1.0, target / len(F))
    m.use_collapse_triangulate = True
    m.vertex_group = "free"
    m.vertex_group_factor = grip
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    em = ev.to_mesh()
    V = np.array([v.co[:] for v in em.vertices], float)
    F = np.array([p.vertices[:] for p in em.polygons], int)
    ev.to_mesh_clear()
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    return compact(V, sound(V, F))


def rings(F, n):
    """Neighbour lists as one flat pair of arrays."""
    e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    e = np.unique(np.vstack([e, e[:, ::-1]]), axis=0)
    return e[:, 0], e[:, 1]


def relax(V, F, f, rounds, planes=(), mirror=True, strength=0.5):
    """Even out the triangles along the surface, then put every vertex back on the sculpt."""
    n = len(V)
    a, b = rings(F, n)
    seam = np.abs(V[:, 0]) < 1e-5 if mirror else np.zeros(n, bool)
    _, open_ = borders(F, n)
    open_ = open_[~(seam[open_[:, 0]] & seam[open_[:, 1]])]
    edge = np.zeros(n, bool)
    edge[open_.ravel()] = True
    deg = np.bincount(a, minlength=n).astype(float)
    # Along a hem, only the hem counts.
    oa = np.r_[open_[:, 0], open_[:, 1]]
    ob = np.r_[open_[:, 1], open_[:, 0]]
    od = np.maximum(1, np.bincount(oa, minlength=n))
    on = []
    for p, nrm, where, *bow in planes:
        ride = bow[0] if bow else 0.0
        d = np.abs((bent(V, ride) - np.array(p)) @ np.array(nrm)) < 2e-4
        on.append((d & edge, np.array(p, float), np.array(nrm, float) / np.linalg.norm(nrm), ride))
    for _ in range(rounds):
        M = np.stack([np.bincount(a, V[b, i], minlength=n) for i in range(3)], 1) / deg[:, None]
        E = np.stack([np.bincount(oa, V[ob, i], minlength=n) for i in range(3)], 1) / od[:, None]
        T = np.where(edge[:, None], E, M)
        N = f.normals(V, 0.002)
        d = T - V
        d -= N * (d * N).sum(1, keepdims=True)
        # Corners where the mirror line meets a hem stay put.
        d[seam & edge] = 0.0
        V = V + d * strength
        for _ in range(3):
            V = f.project(V, 1)
            for m, p, nrm, ride in on:
                W = bent(V[m], ride)
                V[m] = bent(W - ((W - p) @ nrm)[:, None] * nrm, ride, True)
            V[seam, 0] = 0.0
    return V


# ------------------------------------------------------------------ pieces --

ARM = unit(J["forearm_L"] - J["upperarm_L"])
SLEEVE = 0.168  # m down the upper arm
HEM_Y = 0.622  # board shorts end here
VEST_Y = 0.932
# The neck opening is no flat cut: it rides up beside the neck, on the slope of the shoulders.
BOW = 7.8


def bent(V, bow, back=False):
    """The same points with that ride taken out (or put back), so that the opening can be cut flat."""
    V = np.array(V, float)
    V[:, 1] += (bow if back else -bow) * np.minimum(np.abs(V[:, 0]), 0.1) ** 2
    return V


def neckline(X):
    """How high on the neck, m, counted along the opening."""
    return bent(X, BOW)[:, 1] + 0.25 * X[:, 2]


def down_arm(X):
    """How far down the upper arm, m, and how far from its middle. Both sides."""
    p = np.abs(X * [1, 0, 0]) + X * [0, 1, 1] - J["upperarm_L"]
    s = p @ ARM
    return s, np.linalg.norm(p - s[:, None] * ARM, axis=1)


def near(X, p, r0, r1):
    """1 inside r0 of a point, 0 outside r1."""
    d = np.linalg.norm(X - np.asarray(p, float), axis=1)
    return 1 - np.clip((d - r0) / (r1 - r0), 0, 1)


def blend_size(X, base, spots):
    """Edge length over a piece: a base, pulled towards other sizes near given points."""
    L = np.full(len(X), base)
    for p, r0, r1, l in spots:
        w = near(X, p, r0, r1)
        L = L * (l / L) ** w
    return L


def halves(f, box, h, planes, target, size, grip=0.004, rounds=6, cull=None):
    V, F = mesh_field(f, box[0], box[1], h)
    V, F = clip(V, F, [((0, 0, 0), (1, 0, 0), None)] + planes)
    V[np.abs(V[:, 0]) < 1e-5, 0] = 0.0
    if cull is not None:
        F = F[~cull(V)[F].all(1)]
        V, F = biggest(V, F)
    V, F = thin(V, F, target, size(V), grip)
    V[np.abs(V[:, 0]) < 2e-5, 0] = 0.0
    V = relax(V, F, f, rounds, planes)
    return compact(V, sound(V, F))


class Piece:
    """One surface of the figure: its triangles, normals, and where they came from."""

    def __init__(self, name, f, V, F, planes=(), h=0.002):
        self.name = name
        self.f = f
        self.V = V
        self.F = F
        self.N = f.normals(V, h)
        self.Q = self.UV = None
        seam = np.abs(V[:, 0]) < 1e-5
        if name != "cap":
            self.N[seam, 0] = 0.0
            self.N /= np.linalg.norm(self.N, axis=1, keepdims=True)
        # The rolled hems, kept apart: they borrow their paint from the edge they turn over.
        self.lip_of = []
        self.main = len(F)
        self.twin = False
        for p, n, where, lip, *bow in planes:
            if lip:
                self.roll(np.array(p, float), unit(n), where, *lip, *bow)

    def roll(self, p, n, where, thick, depth, bow=0.0):
        """Give a cut edge thickness: over the rim and a little way back up inside."""
        V, F, N = self.V, self.F, self.N
        _, e = borders(F[: self.main], len(V))
        on = np.abs((bent(V, bow) - p) @ n) < 4e-4
        e = e[on[e[:, 0]] & on[e[:, 1]]]
        if where is not None:
            e = e[[where(V[a]) for a in e[:, 0]]]
        ring = np.unique(e)
        m = {int(v): i for i, v in enumerate(ring)}
        k = len(ring)
        out = N[ring] - (N[ring] @ n)[:, None] * n
        out /= np.linalg.norm(out, axis=1, keepdims=True)
        rim = V[ring] - out * thick * 0.55 - n * thick * 0.35
        # Inside, it follows the cloth: a lip that goes straight up comes out through a fold.
        up = self.f.project(V[ring] + n * depth)
        up = up - self.f.normals(up) * thick * 1.35
        base = len(V)
        self.V = np.vstack([V, rim, up])
        self.N = np.vstack([N, unit_rows(-n + out * 0.15), -out])
        new = []
        for a, b in e:
            ia, ib = m[int(a)], m[int(b)]
            ra, rb, ua, ub = base + ia, base + ib, base + k + ia, base + k + ib
            new += [(b, a, ra), (b, ra, rb), (rb, ra, ua), (rb, ua, ub)]
            self.lip_of += [(b, a, a), (b, a, b), (b, a, a), (b, a, b)]
        self.F = np.vstack([F, np.array(new, int)])

    def mirror(self, joined):
        """Both sides. `joined` pieces meet on the middle line; limbs become two."""
        V, F, N = self.V, self.F, self.N
        n = len(V)
        same = (np.abs(V[:, 0]) < 1e-5) & joined
        m = np.arange(n)
        m[~same] = n + np.arange((~same).sum())
        flip = [-1, 1, 1]
        self.V = np.vstack([V, V[~same] * flip])
        self.N = np.vstack([N, N[~same] * flip])
        a, b = F[: self.main], F[self.main :]
        self.F = np.vstack([a, m[a][:, ::-1], b, m[b][:, ::-1]])
        lip = np.array(self.lip_of, int).reshape(-1, 3)
        # For each corner of a rolled triangle: the vertex of the cut edge it borrows its paint from.
        self.lip_of = np.vstack([lip, m[lip][:, ::-1]]) if len(lip) else lip
        self.main *= 2
        # Both sides are cut from one pattern: they share their place in the atlas.
        self.twin = True
        return self


def unit_rows(A):
    return A / np.maximum(1e-9, np.linalg.norm(A, axis=1, keepdims=True))


def build_pieces(q=0.003, scale=1.0):
    body, vest, shorts, hair = sculpt_body(), fold_vest(sculpt_vest()), sculpt_shorts(), sculpt_hair()
    a = J["upperarm_L"]
    far = lambda c: c[0] > 0.2
    P = {}
    t = lambda n: int(n * scale)

    def cut(name, f, box, h, planes, target, size, nh=0.002, **kw):
        V, F = halves(f, box, h, [(*p[:3], *p[4:]) for p in planes], t(target), size, **kw)
        P[name] = Piece(name, f, V, F, planes, nh).mirror(name in ("head", "vest", "shorts"))

    # Head and neck: down inside the collar.
    size = lambda X: blend_size(X, 0.021, [((0, 1.60, 0.10), 0.045, 0.10, 0.0068), ((0.080, 1.625, -0.005), 0.030, 0.05, 0.0080), ((0, 1.53, 0.07), 0.02, 0.06, 0.009)])
    cut("head", body, ((-0.01, 1.42, -0.16), (0.13, 1.80, 0.15)), 0.002, [((0, 1.447, 0), (0, 1, 0.25), None, None, BOW)], 900, size, 0.0012, cull=lambda X: hair.dist(X) < -0.0045)

    # Under the collar the neck draws in a hair's breadth, so cloth lies on it however it bends.
    h = P["head"]
    h.V = h.V - h.N * (0.0034 * (1 - S(neckline(h.V), 1.460, 1.476)))[:, None]

    # Arm: from inside the sleeve to the fingertips.
    size = lambda X: blend_size(X, 0.021, [(J["forearm_L"], 0.03, 0.08, 0.015), (hand_at(0.07, 0, 0), 0.09, 0.15, 0.0078), *((p, 0.011, 0.024, 0.0054) for p in body.tips)])
    cut("arm", body, ((0.20, 0.80, -0.14), (0.80, 1.37, 0.16)), 0.002, [(tuple(a + ARM * (SLEEVE - 0.030)), tuple(ARM), None, None)], 1480, size, 0.0014)

    # So does the arm up its sleeve: the cloth is one hand's turn from it, and thin.
    h = P["arm"]
    h.V = h.V - h.N * (0.0034 * (1 - S(down_arm(h.V)[0], SLEEVE - 0.014, SLEEVE - 0.002)))[:, None]

    # Vest.
    size = lambda X: blend_size(X, 0.028, [(a + [0.02, -0.02, 0], 0.07, 0.14, 0.018), ((0, 1.480, -0.020), 0.085, 0.120, 0.016)])
    cut("vest", vest, ((-0.012, 0.84, -0.20), (0.44, 1.54, 0.18)), q, [
        ((0, VEST_Y, 0), (0, 1, -0.10), None, (0.0034, 0.013)),
        ((0, 1.470, 0), (0, -1, -0.25), None, (0.0032, 0.010), BOW),
        (tuple(a + ARM * SLEEVE), tuple(-ARM), far, (0.0034, 0.012)),
    ], 860, size, 0.0025)

    # Shorts.
    size = lambda X: blend_size(X, 0.026, [])
    cut("shorts", shorts, ((-0.012, 0.50, -0.18), (0.26, 1.06, 0.18)), q, [
        ((0, 0.972, 0), (0, -1, 0), None, None),
        ((0.115, HEM_Y, 0), (-0.10, 1, 0.05), None, (0.0040, 0.016)),
    ], 650, size, 0.0025)

    # Leg: from inside the shorts to the toes.
    size = lambda X: blend_size(X, 0.023, [((0.116, 0.50, 0.01), 0.05, 0.10, 0.016), (foot_at(0, 0.02, 0.15), 0.05, 0.10, 0.0095), (foot_at(0, 0.05, 0.0), 0.05, 0.10, 0.015)])
    cut("leg", body, ((0.02, -0.02, -0.12), (0.24, 0.72, 0.24)), 0.0025, [((0, HEM_Y + 0.052, 0), (0, -1, 0), None, None)], 1130, size, 0.0016)

    h = P["leg"]
    h.V = h.V - h.N * (0.0030 * S(h.V[:, 1], HEM_Y + 0.004, HEM_Y + 0.018))[:, None]

    # Hair: what lies under the locks, and the locks.
    cap = Field()
    sculpt_cap(cap)
    V, F = mesh_field(cap, (-0.12, 1.44, -0.16), (0.12, 1.80, 0.12), 0.003)
    F = F[~(body.dist(V) < -0.003)[F].all(1)]
    V, F = biggest(V, F)
    # A ragged edge holds the thinning up: more than one go.
    for _ in range(3):
        V, F = thin(V, F, t(230), blend_size(V, 0.026, []), 0.0006)
    # Its front edge lies down on the skin.
    V = V - cap.normals(V, 0.003) * (np.clip(body.dist(V) - 0.0008, 0, None) * (1 - S(hairline(V), 0.001, 0.020)))[:, None]
    P["cap"] = Piece("cap", cap, V, F, (), 0.003)
    P["hair"] = plain("hair", hair, *lock_meshes(hair))
    fields = dict(body=body, vest=vest, shorts=shorts, hair=hair)
    P["cuff"], P["band"] = strap(body, "cuff"), strap(body, "band")
    return P, fields


def strap(body, name):
    """Leash cuff on the back ankle (his right), a woven band on the left wrist."""
    if name == "cuff":
        c = (J["foot_L"] * [-1, 1, 1]) + [0, 0.052, 0.0]
        ax, ref = unit((J["shin_L"] - J["foot_L"]) * [-1, 1, 1]), np.array([0, 0, 1.0])
        rows = [(-0.0170, 0.0005), (-0.0160, 0.0052), (0.0, 0.0066), (0.0160, 0.0052), (0.0170, 0.0005)]
        n = 14
    else:
        ax = unit(J["forearm_L"] - J["hand_L"])
        c, ref = J["hand_L"] + ax * 0.016, HAND_Z
        rows = [(-0.0050, 0.0002), (-0.0036, 0.0030), (0.0036, 0.0030), (0.0050, 0.0002)]
        n = 14
    u = unit(ref - ax * np.dot(ref, ax))
    v = np.cross(ax, u)
    V, N = [], []
    for off, out in rows:
        for i in range(n):
            th = 2 * math.pi * i / n
            d = u * math.cos(th) + v * math.sin(th)
            o = c + ax * off
            r = np.linspace(0.012, 0.075, 90)
            D = body.dist(o + d * r[:, None])
            j = int(np.argmax(D > 0))
            rr = r[j - 1] + (r[j] - r[j - 1]) * (-D[j - 1]) / (D[j] - D[j - 1])
            V.append(o + d * (rr + out))
            N.append(unit(d + ax * (off / 0.017 * 0.9 if name == "cuff" else off / 0.005 * 0.7)))
    F = []
    m = len(rows)
    for i in range(m - 1):
        for j in range(n):
            a, b = i * n + j, i * n + (j + 1) % n
            F += [(a, b, b + n), (a, b + n, a + n)]
    if name == "cuff":
        # The swivel the leash hangs from, behind and outside.
        d = unit(-u * 0.80 - v * 0.6)
        p = c + d * 0.044
        base = len(V)
        w, h, l = 0.007, 0.010, 0.016
        s = np.cross(ax, d)
        box = [p + s * a * w + ax * b * h + d * e * l for e in (0, 1) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        V += box
        N += [unit(s * a + ax * b + d * (2 * e - 1) * 0.8) for e in (0, 1) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for q in [(4, 5, 6, 7), (0, 4, 7, 3), (1, 2, 6, 5), (3, 7, 6, 2), (0, 1, 5, 4)]:
            F += [(base + q[0], base + q[1], base + q[2]), (base + q[0], base + q[2], base + q[3])]
    F = np.array(F)
    V, N = np.array(V), np.array(N)
    g = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    flip = (g * N[F].mean(1)).sum(1) < 0
    F[flip] = F[flip][:, ::-1]
    return plain(name, body, V, F, N)


def plain(name, f, V, F, N, Q=None, UV=None):
    """A piece that was built and not cut out of a field. Q: what its paint wants to know; UV: how it lies flat, m."""
    p = Piece.__new__(Piece)
    p.name, p.f, p.V, p.F, p.N, p.main, p.lip_of, p.twin = name, f, V, F, N, len(F), np.zeros((0, 3), int), False
    p.Q, p.UV = Q, UV
    return p


# --------------------------------------------------------------- occlusion --


@njit(cache=True, fastmath=True, parallel=True)
def ao_rays(X, N, P0, L0, f0, o0, P1, L1, o1, P2, L2, o2, P3, L3, o3, dirs, reach):
    """How much of the sky each point sees within `reach`, walking rays through all four fields."""
    n = X.shape[0]
    out = np.empty(n)
    for i in prange(n):
        nx, ny, nz = N[i, 0], N[i, 1], N[i, 2]
        # Any frame round the normal will do.
        if abs(ny) < 0.9:
            tx, ty, tz = nz, 0.0, -nx
        else:
            tx, ty, tz = 0.0, -nz, ny
        l = math.sqrt(tx * tx + ty * ty + tz * tz)
        tx /= l
        ty /= l
        tz /= l
        bx, by, bz = ny * tz - nz * ty, nz * tx - nx * tz, nx * ty - ny * tx
        seen = 0.0
        for j in range(dirs.shape[0]):
            a, b, c = dirs[j, 0], dirs[j, 1], dirs[j, 2]
            dx = tx * a + bx * b + nx * c
            dy = ty * a + by * b + ny * c
            dz = tz * a + bz * b + nz * c
            t = 0.006
            hit = 1.0
            for _ in range(28):
                x = X[i, 0] + dx * t
                y = X[i, 1] + dy * t
                z = X[i, 2] + dz * t
                d = field(x, y, z, P0, L0, f0, o0)
                if y > 0.80:
                    d = min(d, field(x, y, z, P1, L1, 0.0, o1)) if in_vest(x, y, z) else d
                if y > 1.36:
                    d = min(d, field(x, y, z, P3, L3, 0.0, o3))
                if 0.59 < y < 0.98:
                    d = min(d, field(x, y, z, P2, L2, 0.0, o2))
                if d < 0.0012:
                    # Near things shade more than far ones.
                    hit = min(1.0, t / reach)
                    break
                t += max(0.003, d * 0.9)
                if t > reach:
                    break
            seen += hit
        out[i] = seen / dirs.shape[0]
    return out


@njit(cache=True, fastmath=True)
def in_vest(x, y, z):
    ax = abs(x) - 0.188
    s = ax * 0.7071 - (y - 1.400) * 0.7071
    return y - 0.10 * z > 0.932 and y - BOW * min(abs(x), 0.1) ** 2 + 0.25 * z < 1.470 and (abs(x) < 0.2 or s < 0.168)


def occlusion(X, N, fields, rays=48, reach=0.16):
    g = (1 + 5 ** 0.5) / 2
    i = np.arange(rays) + 0.5
    r = np.sqrt(i / rays)
    th = 2 * np.pi * i / g
    dirs = np.stack([r * np.cos(th), r * np.sin(th), np.sqrt(np.maximum(0, 1 - r * r))], 1)
    b, v, s, h = (fields[k] for k in ("body", "vest", "shorts", "hair"))
    return ao_rays(X + N * 0.002, N, *b.arrays(), b.flat, b.off, *v.arrays(), v.off, *s.arrays(), s.off, *h.arrays(), h.off, dirs, reach)


def cavity(X, N, f, steps=(0.003, 0.007, 0.014)):
    """Cheap close-up shading for the paint: how fast the space opens up along the normal."""
    o = np.zeros(len(X))
    w = 0.0
    for i, d in enumerate(steps):
        k = 0.6 ** i
        o += k * np.clip(f.dist(X + N * d) / d, -0.2, 1.0)
        w += k
    return np.clip(o / w, 0, 1)


# ----------------------------------------------------------------- weights --
#
# Every fold gets a bone of its own that turns half as far as the limb
# beyond it (seat, knee, shoulder, elbow). A joint is then two small bends
# instead of one big one, and a knee folded double keeps its roundness.

SIDES = ("L", "R")
BONES = ["hips", "spine", "chest", "neck", "head", "hair_1", "hair_2", "hair_3"] + [
    f"{b}_{s}"
    for s in SIDES
    for b in ("clavicle", "shoulder", "upperarm", "elbow", "forearm", "twist", "hand", "fingers", "seat", "thigh", "cuff", "knee", "shin", "foot", "toe")
]
BI = {b: i for i, b in enumerate(BONES)}


def S(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def fold3(s, w0, w1):
    """Before, in and past a joint: the middle share belongs to the half-way bone."""
    a = 1 - S(s, -w0, 0.0)
    c = S(s, 0.0, w1)
    return a, 1 - a - c, c


def collar(x, y, z):
    """How much the neck carries: the same for skin and cloth, or one comes through the other."""
    return S(y + 0.25 * z, 1.440, 1.526) * (1 - S(x, 0.070, 0.105) * (y < 1.50))


def lap(x, y, z):
    """Where the lap folds. Distance below the crease, and how much still belongs to the pelvis; vest and shorts share it."""
    s = 0.880 + 0.45 * z + 0.55 * (x - 0.09) - y
    return s, np.maximum(1 - S(s, -0.070, 0.015), S(y, 0.900, 0.948))


def weigh(name, V):
    n = len(V)
    W = np.zeros((n, len(BONES)))
    left = V[:, 0] >= 0
    X = V.copy()
    X[:, 0] = np.abs(X[:, 0])
    x, y, z = X.T

    def put(b, w):
        """b without its side: goes to the side the vertex is on."""
        if b + "_L" in BI:
            W[left, BI[b + "_L"]] += w[left]
            W[~left, BI[b + "_R"]] += w[~left]
        else:
            W[:, BI[b]] += w

    # The middle belongs to both legs.
    m = 0.5 + 0.5 * S(x, 0.0, 0.035)

    def both(w, b):
        W[:, BI[b + "_L"]] += w * np.where(left, m, 1 - m)
        W[:, BI[b + "_R"]] += w * np.where(left, 1 - m, m)

    if name in ("leg", "cuff"):
        up, lo = unit(J["shin_L"] - J["thigh_L"]), unit(J["foot_L"] - J["shin_L"])
        a, h, c = fold3((X - J["shin_L"]) @ unit(up + lo), 0.062, 0.062)
        put("thigh", a)
        put("knee", h)
        zl = (X - J["foot_L"]) @ FOOT_Z
        foot = S(0.094 + 0.16 * zl - y, -0.030, 0.026)
        toe = S(zl, 0.104, 0.140) * foot
        put("shin", c * (1 - foot))
        put("foot", c * foot * (1 - toe))
        put("toe", c * foot * toe)
    elif name in ("arm", "band"):
        up, lo = unit(J["forearm_L"] - J["upperarm_L"]), unit(J["hand_L"] - J["forearm_L"])
        a, h, c = fold3((X - J["forearm_L"]) @ unit(up + lo), 0.050, 0.050)
        put("upperarm", a)
        put("elbow", h)
        L = np.linalg.norm(J["hand_L"] - J["forearm_L"])
        t = (X - J["forearm_L"]) @ lo / L
        q = (X - J["hand_L"]) / HAND
        hx, hz = q @ HAND_X, q @ HAND_Z
        hand = S(hx, -0.020, 0.016)
        tw = S(t, 0.22, 0.86)
        # The thumb stays with the palm; the four fingers curl together.
        fing = S(hx, 0.074, 0.098) * (1 - S(hz, 0.044, 0.056))
        put("forearm", c * (1 - hand) * (1 - tw))
        put("twist", c * (1 - hand) * tw)
        put("hand", c * hand * (1 - fing))
        put("fingers", c * hand * fing)
    elif name == "vest":
        hips = 1 - S(y, 0.985, 1.095)
        chest = S(y, 1.135, 1.265)
        p = X - J["upperarm_L"]
        along = p @ ARM
        perp = np.linalg.norm(p - along[:, None] * ARM, axis=1)
        # In the armpit the ribs keep their cloth a little further out, or a raised arm lifts a sail off his side.
        pit = S((p - along[:, None] * ARM) @ np.array([ARM[1], -ARM[0], 0.0]), 0.0, 0.055)
        s = p @ unit((0.90, -0.42, 0.0)) - 0.034 * pit
        near_arm = 1 - S(perp - 0.020 * S(along, 0.095, 0.145) * (x > 0.2), 0.064, 0.104)
        arm = S(s, 0.000, 0.078) * near_arm
        half = S(s, -0.060, 0.006) * near_arm - arm
        half = np.maximum(0, half)
        rest = 1 - arm - half
        clav = rest * S(x, 0.030, 0.140) * S(y, 1.285, 1.385) * 0.85
        rest = rest - clav
        neck = collar(x, y, z)
        put("upperarm", arm)
        put("shoulder", half)
        put("clavicle", clav)
        put("neck", rest * neck)
        put("chest", rest * (1 - neck) * chest)
        # Over a folded lap the front of the hem rides up with the shorts under it.
        lap_ = 1 - lap(x, y, z)[1]
        both(rest * (1 - neck) * hips * lap_, "seat")
        put("hips", rest * (1 - neck) * hips * (1 - lap_))
        put("spine", rest * (1 - neck) * (1 - chest) * (1 - hips))
    elif name == "shorts":
        s, hips = lap(x, y, z)
        leg = S(s, 0.0, 0.105) * (1 - hips)
        seat = 1 - hips - leg
        cuff = S(HEM_Y + 0.170 - y, 0.0, 0.160) * 0.9
        put("hips", hips)
        both(seat, "seat")
        both(leg * (1 - cuff), "thigh")
        both(leg * cuff, "cuff")
    elif name == "head":
        head = S(y + 0.55 * z - 1.538, -0.036, 0.012)
        # From here down it is the vest's own sum, or a raised shoulder pulls the cloth off him.
        clav = (1 - head) * S(x, 0.030, 0.140) * S(y, 1.285, 1.385) * 0.85
        rest = 1 - head - clav
        neck = collar(x, y, z)
        put("head", head)
        put("clavicle", clav)
        put("neck", rest * neck)
        put("chest", rest * (1 - neck))
    elif name in ("hair", "cap"):
        az = np.degrees(np.arctan2(x, z - SKULL[0][2]))
        b = 0.30 + 0.70 * S(az, 50, 105)
        h1, h2, h3 = S(1.672 - y, 0, 0.075), S(1.598 - y, 0, 0.070), S(1.530 - y, 0, 0.060)
        put("hair_1", b * (h1 - h2 * h1))
        put("hair_2", b * h1 * (h2 - h3 * h2))
        put("hair_3", b * h1 * h2 * h3)
        put("head", 1 - b * h1)
    return W


def rims(name, V):
    """Where cloth ends on skin the two must move as one: there the weights stay what weigh() says, 0..1."""
    if name == "vest":
        along, off = down_arm(V)
        return np.maximum(S(neckline(V), 1.432, 1.458), S(along, 0.095, 0.145) * (off < 0.085) * (np.abs(V[:, 0]) > 0.2))
    if name == "head":
        return 1 - S(neckline(V), 1.476, 1.496)
    return None


def settle(W, F, rounds, keep=None):
    """Let weights bleed a little along the surface, then keep the four that matter."""
    n = len(W)
    W0 = W
    a, b = rings(F, n)
    deg = np.maximum(1, np.bincount(a, minlength=n))
    for _ in range(rounds):
        M = np.stack([np.bincount(a, W[b, i], minlength=n) for i in range(W.shape[1])], 1) / deg[:, None]
        W = W * 0.5 + M * 0.5
        if keep is not None:
            W = W + (W0 - W) * keep[:, None]
    k = np.argsort(-W, 1)[:, 4:]
    np.put_along_axis(W, k, 0.0, 1)
    W[W < 0.004] = 0
    return W / W.sum(1, keepdims=True)


# ------------------------------------------------------------------- paint --


def srgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)])


# No brighter than the real things: the game's sun is strong, and paint that
# starts out near white has nowhere to go but to pastel.
SKIN = srgb("#c18a64")
SKIN_WARM = srgb("#ba6146")
SKIN_PALE = srgb("#cea37f")
CORAL = srgb("#da4630")
CREAM = srgb("#e0d4bc")
NAVY = srgb("#1f3354")
SUN = srgb("#e6a030")
CHAR = srgb("#2a2c33")


def mix(a, b, t):
    t = np.asarray(t)[:, None] if np.ndim(t) == 1 else t
    return a * (1 - t) + b * t


def step(x, w):
    """A painted edge, w soft."""
    return S(x, -w, w)


@njit(cache=True)
def value_noise(P, seed):
    """Smooth noise, 0..1, on a hashed grid."""
    n = P.shape[0]
    out = np.empty(n)
    for i in range(n):
        x, y, z = P[i, 0], P[i, 1], P[i, 2]
        xi, yi, zi = math.floor(x), math.floor(y), math.floor(z)
        fx, fy, fz = x - xi, y - yi, z - zi
        fx = fx * fx * (3 - 2 * fx)
        fy = fy * fy * (3 - 2 * fy)
        fz = fz * fz * (3 - 2 * fz)
        t = 0.0
        for c in range(8):
            a, b, d = c & 1, (c >> 1) & 1, (c >> 2) & 1
            h = (int(xi) + a) * 374761393 + (int(yi) + b) * 668265263 + (int(zi) + d) * 2147483647 + seed * 974711
            h = (h ^ (h >> 13)) * 1274126177
            h = h ^ (h >> 16)
            v = (h & 0xFFFF) / 65535.0
            t += v * (fx if a else 1 - fx) * (fy if b else 1 - fy) * (fz if d else 1 - fz)
        out[i] = t
    return out


def paint_skin(X, N, name):
    x, y, z = X.T
    ax = np.abs(x)
    C = np.tile(SKIN, (len(X), 1))
    C = mix(C, SKIN * 0.93, value_noise(X * 28, 3) * 0.5)
    if name == "head":
        g = lambda p, r: np.exp(-((ax - p[0]) ** 2 + (y - p[1]) ** 2 + (z - p[2]) ** 2) / r**2)
        C = mix(C, SKIN_WARM, 0.42 * g((0.043, 1.606, 0.066), 0.024) + 0.5 * g((0, 1.602, 0.106), 0.016) + 0.45 * g((0.082, 1.624, -0.006), 0.026))
        # Under the jaw and round the mouth: a day without shaving.
        beard = S(1.590 - y + 0.25 * (ax - 0.02), 0.0, 0.022) * S(y + 0.35 * z, 1.522, 1.545) * S(z, -0.010, 0.030)
        C = mix(C, srgb("#9a6646"), 0.38 * beard)
        front = z > 0.05
        # Lips.
        lx = ax / 0.0240
        part = 1.5636 - 0.0006 * np.exp(-((ax / 0.0050) ** 2)) + 0.0040 * lx**2
        top = part + 0.0060 * (1 - lx**2) - 0.0014 * np.exp(-((ax / 0.0045) ** 2))
        bot = part - 0.0076 * (1 - lx**2)
        lip = step(top - y, 0.0012) * step(y - bot, 0.0016) * (lx < 1) * front
        C = mix(C, srgb("#ae604d"), 0.62 * lip)
        C = mix(C, srgb("#7d4234"), 0.70 * np.exp(-(((y - part) / 0.0011) ** 2)) * S(0.0262 - ax, 0, 0.009) * front)
        # Eyes, narrowed against the light.
        ex, ey = (ax - 0.0315) / 0.0135, y - 1.6362
        lid_t = 0.0031 * (1 - ex**2) + 0.0006 + 0.0006 * ex
        lid_b = -0.0027 * (1 - ex**2) + 0.0004 * ex
        eye = step(lid_t - ey, 0.0005) * step(ey - lid_b, 0.0005) * (np.abs(ex) < 1.0) * front
        C = mix(C, srgb("#d9cbbb"), eye)
        look = (ax - 0.0312) ** 2 + (ey - 0.0002) ** 2
        C = mix(C, srgb("#2b6076"), eye * step(0.0049**2 - look, 4e-6))
        C = mix(C, srgb("#0d1a22"), eye * step(0.0026**2 - look, 3e-6))
        line = np.exp(-(((ey - lid_t) / 0.0012) ** 2)) * S(1.16 - np.abs(ex), 0, 0.2) * front
        C = mix(C, srgb("#3c2415"), 0.90 * line)
        C = mix(C, srgb("#9a5e44"), 0.35 * np.exp(-(((ey - lid_b + 0.0012) / 0.0012) ** 2)) * (np.abs(ex) < 1.0) * front)
        C = mix(C, srgb("#9a5e44"), 0.45 * np.exp(-(((ey - lid_t - 0.0040) / 0.0012) ** 2)) * (np.abs(ex) < 1.0) * front)
        # Brows: straight, a little bleached.
        bx = (ax - 0.0315) / 0.0185
        by = 1.6545 + 0.0022 * (1 - (bx - 0.35) ** 2)
        th = 0.0034 * (1.05 - 0.55 * np.clip(bx, 0, 1))
        C = mix(C, srgb("#7d5530"), 0.85 * step(th - np.abs(y - by), 0.0010) * step(1 - np.abs(bx), 0.08) * front)
        # The skin the hair grows from.
        C = mix(C, srgb("#8d633a"), 0.6 * S(y - 0.55 * z, 1.655, 1.690))
    elif name == "arm":
        q = (np.stack([ax, y, z], 1) - J["hand_L"]) / HAND
        hx, hy, hz = q @ HAND_X, q @ HAND_Y, q @ HAND_Z
        e = np.linalg.norm(np.stack([ax, y, z], 1) - (J["forearm_L"] + [0, 0, -0.03]), axis=1)
        C = mix(C, SKIN_WARM, 0.34 * np.exp(-((e / 0.026) ** 2)))
        # Palms lighter, knuckles and tips warmer.
        palm = S(-hy, 0.002, 0.012) * S(hx, 0.0, 0.03)
        C = mix(C, SKIN_PALE, 0.45 * palm)
        for a, b in ((0.088, 0.007), (0.124, 0.006)):
            C = mix(C, SKIN_WARM, 0.32 * np.exp(-(((hx - a) / b) ** 2)) * (1 - palm))
        C = mix(C, SKIN_WARM, 0.30 * S(hx, 0.150, 0.175))
        # Where the sleeve has kept the sun off.
        s = (np.stack([ax, y, z], 1) - J["upperarm_L"]) @ ARM
        C = mix(C, SKIN_PALE, 0.65 * (1 - S(s, SLEEVE + 0.004, SLEEVE + 0.020)))
    elif name == "leg":
        P = np.stack([ax, y, z], 1)
        k = np.linalg.norm((P - (0.116, 0.500, 0.055)) / (0.036, 0.040, 0.030), axis=1)
        C = mix(C, SKIN_WARM, 0.36 * np.exp(-(k**2)))
        zl = (P - J["foot_L"]) @ FOOT_Z
        C = mix(C, SKIN_WARM, 0.34 * S(zl, 0.130, 0.185) * (y < 0.05))
        C = mix(C, SKIN_WARM, 0.36 * np.exp(-((zl + 0.066) ** 2 + (y - 0.03) ** 2) / 0.030**2))
        C = mix(C, SKIN_PALE, 0.55 * S(0.012 - y, 0.0, 0.010))
        C = mix(C, SKIN_PALE, 0.65 * S(y, HEM_Y - 0.010, HEM_Y + 0.010))
    return C


def paint_vest(X, N):
    """Colour block: cream over the shoulders, a sun stripe and a navy line, coral below."""
    x, y, z = X.T
    ax = np.abs(x)
    p = np.stack([ax, y, z], 1) - J["upperarm_L"]
    s = p @ ARM
    w = 0.0011
    # Beside the ribs the same distance down the arm is not a sleeve.
    sleeve = np.linalg.norm(p - s[:, None] * ARM, axis=1) < 0.082
    # The yoke dips to a point in the middle of the back and less in front.
    dip = np.where(z < 0, 0.62, 0.34)
    line = y - (1.300 + 0.02 * (z < 0) + dip * (ax - 0.0) * 0.55 - 0.045 * (z < 0))
    arm = (ax > 0.2) & sleeve
    C = np.tile(CORAL, (len(X), 1))
    top = np.where(arm, 1.0, step(line, w))
    C = mix(C, CREAM, top)
    C = mix(C, SUN, np.where(arm, 0, step(line + 0.052, w) * (1 - step(line + 0.012, w))))
    C = mix(C, NAVY, np.where(arm, 0, step(line + 0.012, w) * (1 - step(line, w))))
    # Sleeve: a navy band and a sun one at the hem.
    C = mix(C, SUN, step(s - (SLEEVE - 0.050), w) * arm)
    C = mix(C, NAVY, step(s - (SLEEVE - 0.024), w) * arm)
    # Between the shoulder blades: the sun going down behind a swell, like on his board.
    bx, by = ax / 0.036, (y - 1.352) / 0.036
    back = z < 0
    sun = step(1 - np.hypot(bx, by), 0.03) * step(by + 0.02, 0.03) * back
    C = mix(C, CORAL, sun)
    for i, (dy, half) in enumerate(((-0.20, 1.02), (-0.44, 0.74), (-0.66, 0.44))):
        wave = by - dy - 0.055 * np.cos(bx * 7.0)
        C = mix(C, (CORAL, SUN, NAVY)[i], step(0.055 - np.abs(wave), 0.03) * step(half - bx, 0.03) * back)
    # Collar.
    C = mix(C, NAVY, step(neckline(X) - 1.4535, w))
    # Flat seams: down the sides and round the arm holes.
    seam = np.exp(-((z + 0.004 + 0.12 * (y - 1.15)) / 0.0011) ** 2) * (ax > 0.10) * (y < 1.29) * (1 - top)
    C = C * (1 - 0.22 * seam[:, None])
    hem = np.exp(-(((y - 0.10 * z - VEST_Y - 0.017) / 0.0010) ** 2))
    C = C * (1 - 0.20 * hem[:, None])
    return C


def paint_shorts(X, N):
    x, y, z = X.T
    ax = np.abs(x)
    w = 0.0011
    C = np.tile(SUN, (len(X), 1))
    hem = y - 0.10 * (ax - 0.115) + 0.05 * z - HEM_Y
    # A side panel, wide at the hem, in navy with a cream edge. It is measured
    # round the leg: a width in z smears where the cloth turns to face back.
    t = np.clip((0.935 - y) / 0.415, 0, 1)
    e = 0.040 + 0.036 * S(0.90 - y, 0.0, 0.34) - 0.088 * np.abs(np.arctan2(z - 0.002 - 0.004 * t, ax - 0.090 - 0.028 * t))
    panel = step(e, w)
    edge = step(e + 0.0070, w)
    C = mix(C, CREAM, edge)
    C = mix(C, NAVY, panel)
    C = mix(C, CORAL, (1 - step(hem - 0.030, w)))
    C = mix(C, CREAM, step(hem - 0.030, w) * (1 - step(hem - 0.0375, w)))
    # Stitching.
    C = C * (1 - 0.16 * np.exp(-(((hem - 0.022) / 0.0010) ** 2))[:, None])
    fly = np.exp(-((x / 0.0010) ** 2)) * (z > 0.03) * (y > 0.845)
    back = np.exp(-((x / 0.0010) ** 2)) * (z < -0.03)
    C = C * (1 - 0.20 * (fly + back)[:, None])
    # Lace.
    for sx in (-1, 1):
        lx = sx * (0.010 + 0.35 * (0.925 - y))
        lace = step(0.0022 - np.abs(x - lx), 0.0008) * (z > 0.05) * (y < 0.928) * (y > 0.872 + 0.008 * sx)
        C = mix(C, CREAM, lace)
    # Faded by salt, a little darker in the cloth's grain.
    C = C * (0.97 + 0.05 * value_noise(X * 45, 5))[:, None]
    return C


# Dark honey where it grows, bleached where the sun has had it longest.
HAIR = [srgb("#6e4a26"), srgb("#b3854a"), srgb("#dcbf86"), srgb("#eddcb6")]


def honey(k):
    """Hair by how long the sun has been at it, 0..1."""
    C = mix(np.tile(HAIR[0], (len(k), 1)), HAIR[1], S(k, 0.02, 0.36))
    C = mix(C, HAIR[2], S(k, 0.32, 0.72))
    return mix(C, HAIR[3], S(k, 0.70, 1.0))


def paint_hair(X, Q, f):
    """Each lock for itself. Q: how far along (0 root, 1 tip), how far across (-1..1), which lock, which layer."""
    t, u, i, layer = Q.T
    i, layer = np.round(i), np.round(layer)
    tone = np.array([l[6] for l in f.locks])[i.astype(int)]
    k = np.clip(0.13 + 0.57 * t + 0.07 * np.minimum(layer, 2) + tone, 0, 1)
    # Strands: they run with the lock, a few together, and drift a little on the way.
    wob = 0.5 * value_noise(np.stack([t * 3.0, i * 3.1, i * 0], 1), 21)
    a = value_noise(np.stack([u * 2.3 + wob + i * 9.7, t * 0.9, i], 1), 22)
    b = value_noise(np.stack([u * 6.5 + wob * 2.2 + i * 5.3, t * 1.5, i * 2], 1), 23)
    c = value_noise(np.stack([u * 15.0 + wob * 4 + i * 2.9, t * 2.4, i * 3], 1), 24)
    C = honey(np.clip(k + 0.30 * (a - 0.5) + 0.26 * (b - 0.5) + 0.14 * (c - 0.5), 0, 1))
    # A bleached strand here and there, all the way down.
    C = mix(C, HAIR[3], 0.42 * S(b, 0.66, 0.92) * S(t, 0.05, 0.40))
    # Darker where it dives under its neighbour, and at the root.
    edge = np.clip(np.abs(u), 0, 1) ** 3
    return np.clip(C * (1.04 - 0.24 * edge * (1 - 0.55 * t))[:, None] * (0.80 + 0.20 * S(t, 0.0, 0.16))[:, None], 0, 1)


def paint_cap(X, N):
    """In the partings: dark, and combed back like the rest. At the hairline it thins out to skin."""
    d = unit_rows((X - SKULL[0]) / SKULL[1])
    a = np.arctan2(d[:, 0], d[:, 1] + 1e-6)
    v = value_noise(np.stack([a * 22, X[:, 2] * 9, X[:, 1] * 4], 1), 26)
    C = honey(np.clip(0.24 + 0.34 * v, 0, 1)) * 0.92
    return mix(paint_skin(X, N, "head"), C, S(hairline(X) + 0.012 * (v - 0.5), 0.009, 0.027))


def paint(name, X, N, fields, Q=None):
    if name in ("head", "arm", "leg"):
        C = paint_skin(X, N, name)
        c = cavity(X, N, fields["body"], (0.002, 0.005, 0.010))
        shade = 1 - (1 - S(c, 0.25, 0.92)) * 0.42
        return np.clip(C * np.stack([shade**0.75, shade, shade**1.12], 1), 0, 1)
    if name == "vest":
        C = paint_vest(X, N)
        return np.clip(C * (1 - (1 - S(cavity(X, N, fields["vest"], (0.004, 0.010, 0.020)), 0.45, 0.95)) * 0.25)[:, None], 0, 1)
    if name == "shorts":
        C = paint_shorts(X, N)
        return np.clip(C * (1 - (1 - S(cavity(X, N, fields["shorts"], (0.004, 0.010, 0.020)), 0.45, 0.95)) * 0.28)[:, None], 0, 1)
    if name == "hair":
        return paint_hair(X, Q, fields["hair"])
    if name == "cap":
        return paint_cap(X, N)
    if name == "cuff":
        ax = unit((J["shin_L"] - J["foot_L"]) * [-1, 1, 1])
        s = (X - (J["foot_L"] * [-1, 1, 1] + [0, 0.052, 0])) @ ax
        return mix(np.tile(CHAR, (len(X), 1)), CORAL, step(0.0032 - np.abs(s), 0.0008))
    if name == "band":
        s = (X - J["hand_L"]) @ unit(J["forearm_L"] - J["hand_L"])
        return mix(np.tile(CREAM, (len(X), 1)), CORAL, step(0.0011 - np.abs(s - 0.016), 0.0005))
    raise ValueError(name)


ROUGH = dict(head=0.54, arm=0.52, leg=0.52, vest=0.80, shorts=0.86, hair=0.58, cap=0.8, cuff=0.7, band=0.85)
# What it is made of, for the game's shader (surfer.ts), in the red of the same
# map: skin and hair let light in, cloth does not shine.
KIND = dict(head=0.0, arm=0.0, leg=0.0, vest=0.5, shorts=0.5, hair=1.0, cap=1.0, cuff=0.5, band=0.5)
# Texture room each surface deserves, next to its true size.
ROOM = dict(head=1.7, arm=1.05, leg=0.90, vest=1.0, shorts=0.95, hair=0.80, cap=0.45, cuff=0.7, band=0.7)


@njit(cache=True)
def raster(T, size, pad):
    """T: per triangle 3 corners of (u, v) in pixels. Gives, per pixel, the triangle and its barycentrics."""
    who = np.full((size, size), -1, np.int32)
    bary = np.zeros((size, size, 3), np.float32)
    best = np.full((size, size), 1e9)
    for i in range(T.shape[0]):
        x0, y0, x1, y1, x2, y2 = T[i, 0, 0], T[i, 0, 1], T[i, 1, 0], T[i, 1, 1], T[i, 2, 0], T[i, 2, 1]
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(area) < 1e-9:
            continue
        for py in range(max(0, int(min(y0, y1, y2) - pad)), min(size - 1, int(max(y0, y1, y2) + pad)) + 1):
            for px in range(max(0, int(min(x0, x1, x2) - pad)), min(size - 1, int(max(x0, x1, x2) + pad)) + 1):
                cx, cy = px + 0.5, py + 0.5
                b = ((cx - x0) * (y2 - y0) - (x2 - x0) * (cy - y0)) / area
                c = ((x1 - x0) * (cy - y0) - (cx - x0) * (y1 - y0)) / area
                a = 1 - b - c
                # How far outside, in the triangle's own measure: 0 inside.
                out = max(0.0, -min(a, min(b, c)))
                if out < best[py, px] and out * math.sqrt(abs(area)) < pad:
                    best[py, px] = out
                    who[py, px] = i
                    s = max(a, 0) + max(b, 0) + max(c, 0)
                    bary[py, px, 0] = max(a, 0) / s
                    bary[py, px, 1] = max(b, 0) / s
                    bary[py, px, 2] = max(c, 0) / s
    return who, bary


# ---------------------------------------------------------------- assembly --


def assemble(P, fields):
    """All pieces in one mesh: positions, normals, weights, occlusion, and which piece each face is."""
    order = ["head", "arm", "vest", "shorts", "leg", "cap", "hair", "cuff", "band"]
    V, N, F, W, A, who, lips, twin, Q, own = [], [], [], [], [], [], [], [], [], []
    base = 0
    first = 0
    rounds = dict(head=2, arm=2, vest=7, shorts=6, leg=2, cap=2, hair=1, cuff=0, band=0)
    for i, name in enumerate(order):
        p = P[name]
        w = weigh(name, p.V)
        if rounds[name]:
            w = settle(w, p.F, rounds[name], rims(name, p.V))
        else:
            w = settle(w, p.F, 0)
        a = occlusion(p.V, p.N, fields)
        # The inside of a hem is a dark place.
        used = np.zeros(len(p.V), bool)
        used[p.F[: p.main].ravel()] = True
        a[~used] *= 0.45
        V.append(p.V)
        N.append(p.N)
        W.append(w)
        A.append(a)
        F.append(p.F + base)
        k = np.full(len(p.F), i)
        who.append(k)
        l = np.full((len(p.F), 3), -1)
        if len(p.lip_of):
            l[p.main :] = p.lip_of + base
        lips.append(l)
        if len(sound(p.V, p.F)) != len(p.F):
            print(f"  {name}: {len(p.F) - len(sound(p.V, p.F))} bad triangles")
        # Which face each is the mirror image of; -1 for one that stands for itself.
        o = np.full(len(p.F), -1)
        if p.twin:
            half = p.main // 2
            o[half : p.main] = first + np.arange(half)
        twin.append(o)
        Q.append(np.zeros((len(p.V), 4)) if p.Q is None else p.Q)
        own.append(np.full((len(p.V), 2), np.nan) if p.UV is None else p.UV)
        first += len(p.F)
        base += len(p.V)
    return order, np.vstack(V), np.vstack(N), np.vstack(F), np.vstack(W), np.concatenate(A), np.concatenate(who), np.vstack(lips), np.concatenate(twin), np.vstack(Q), np.vstack(own)


def to_blender(V):
    return np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1)


def new_mesh(name, V, F, N=None):
    import bpy

    me = bpy.data.meshes.new(name)
    F = np.asarray(F, np.int32)
    me.vertices.add(len(V))
    me.vertices.foreach_set("co", to_blender(np.asarray(V)).astype(np.float32).ravel())
    me.loops.add(len(F) * 3)
    me.loops.foreach_set("vertex_index", F.ravel())
    me.polygons.add(len(F))
    me.polygons.foreach_set("loop_start", (np.arange(len(F)) * 3).astype(np.int32))
    me.update(calc_edges=True)
    me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
    if N is not None:
        me.normals_split_custom_set_from_vertices(to_blender(np.asarray(N)).astype(np.float32))
    return me


def unwrap(V, F, who, order, lips, twin, own, size):
    """Flatten the lot, give faces and hands more room than backs of knees, pack. Per corner, 0..1."""
    import bpy

    main = (lips[:, 0] < 0) & (twin < 0)
    me = new_mesh("uv", V, F[main])
    ob = bpy.data.objects.new("uv", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    me.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=0.0, area_weight=0.6, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    n = main.sum()
    uv = np.empty(n * 6, np.float32)
    me.uv_layers[0].data.foreach_get("uv", uv)
    uv = uv.reshape(n, 3, 2)
    # The locks bring their own layout, in metres: one strip each, brought to the scale of the rest.
    mine = np.isfinite(own[F[main]]).all((1, 2))
    if mine.any():
        T = V[F[main][~mine]]
        true = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1).sum()
        a, b = uv[~mine, 1] - uv[~mine, 0], uv[~mine, 2] - uv[~mine, 0]
        flat = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum()
        uv[mine] = own[F[main][mine]] * math.sqrt(flat / true)
    room = np.array([ROOM[o] for o in order])[who[main]]
    uv = uv * room[:, None, None]
    me.uv_layers[0].data.foreach_set("uv", uv.ravel().astype(np.float32))
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="FRACTION", margin=4.0 / size, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")
    out = np.empty(n * 6, np.float32)
    me.uv_layers[0].data.foreach_get("uv", out)
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    UV = np.zeros((len(F), 3, 2))
    UV[main] = out.reshape(n, 3, 2)
    # The mirrored side is wound the other way round.
    t = np.nonzero(twin >= 0)[0]
    UV[t] = UV[twin[t]][:, ::-1]
    main = lips[:, 0] < 0
    # Rolled hems: each corner takes the paint of the edge it hangs from.
    corner = {}
    for i in np.nonzero(main)[0]:
        for c in range(3):
            corner[(int(F[i, c]), int(F[i, (c + 1) % 3]))] = (i, c)
    for i in np.nonzero(~main)[0]:
        a, b = np.unique(lips[i]).tolist()
        f, c = corner.get((a, b)) or corner[(b, a)]
        ends = {int(F[f, c]): UV[f, c], int(F[f, (c + 1) % 3]): UV[f, (c + 1) % 3]}
        UV[i] = [ends[int(v)] for v in lips[i]]
    return UV


def bake_paint(V, N, F, UV, who, order, twin, Q, fields, size, over=2):
    """
    The atlas: every texel knows where on the body it is, and asks the
    paint there. Asked `over` times as finely as it is kept, so an edge
    between two colours is a line and not a staircase.
    """
    from scipy.ndimage import distance_transform_edt

    size *= over
    own = twin < 0
    F, who, UV = F[own], who[own], UV[own]
    T = np.empty_like(UV)
    T[..., 0] = UV[..., 0] * size
    T[..., 1] = (1 - UV[..., 1]) * size
    tri, bary = raster(T, size, 1.5 * over)
    ok = tri >= 0
    f, b = tri[ok], bary[ok].astype(float)
    X = (V[F[f]] * b[:, :, None]).sum(1)
    M = unit_rows((N[F[f]] * b[:, :, None]).sum(1))
    Q = (Q[F[f]] * b[:, :, None]).sum(1)
    C = np.zeros((len(f), 3))
    R = np.zeros((len(f), 2))
    for i, name in enumerate(order):
        m = who[f] == i
        if not m.any():
            continue
        x = X[m]
        # Back onto the sculpt: the flat triangle cut the corner.
        fld = {"vest": "vest", "shorts": "shorts"}.get(name, "body")
        if name not in ("cuff", "band", "hair", "cap"):
            x = fields[fld].project(x, 2)
        C[m] = paint(name, x, M[m], fields, Q[m])
        R[m] = KIND[name], ROUGH[name]
    img = np.zeros((size, size, 3))
    rough = np.zeros((size, size, 2))
    img[ok], rough[ok] = C, R
    # Outside the islands: the nearest paint, so no mip level ever bleeds dark.
    idx = tuple(distance_transform_edt(~ok, return_distances=False, return_indices=True))
    less = lambda a: a.reshape(size // over, over, size // over, over, *a.shape[2:]).mean((1, 3))
    return less(img[idx]), less(rough[idx]), ok.mean()


def rig():
    """The armature: the bones the game asks for, and the half-way bones between them."""
    import bpy

    j = dict(J)
    mid_arm = J["forearm_L"] + (J["hand_L"] - J["forearm_L"]) * 0.5
    pts = {
        "hips": (J["hips"], J["spine"], None),
        "spine": (J["spine"], J["chest"], "hips"),
        "chest": (J["chest"], J["neck"], "spine"),
        "neck": (J["neck"], J["head"], "chest"),
        "head": (J["head"], J["head_end"], "neck"),
        "hair_1": ((0, 1.655, -0.100), (0, 1.588, -0.116), "head"),
        "hair_2": ((0, 1.588, -0.116), (0, 1.522, -0.116), "hair_1"),
        "hair_3": ((0, 1.522, -0.116), (0, 1.446, -0.122), "hair_2"),
    }
    for s in SIDES:
        m = np.array([1 if s == "L" else -1, 1, 1])
        q = {k[:-2] if k.endswith("_L") else k: v * m for k, v in j.items()}
        end = lambda a, d, l: a + unit(d) * l
        arm = q["forearm"] - q["upperarm"]
        fore = q["hand"] - q["forearm"]
        leg = q["shin"] - q["thigh"]
        pts |= {
            f"clavicle_{s}": (q["clavicle"], q["upperarm"], "chest"),
            f"shoulder_{s}": (q["upperarm"], end(q["upperarm"], arm, 0.06), f"clavicle_{s}"),
            f"upperarm_{s}": (q["upperarm"], q["forearm"], f"clavicle_{s}"),
            f"elbow_{s}": (q["forearm"], end(q["forearm"], arm + fore, 0.05), f"upperarm_{s}"),
            f"forearm_{s}": (q["forearm"], q["hand"], f"upperarm_{s}"),
            f"twist_{s}": (mid_arm * m, q["hand"], f"forearm_{s}"),
            f"hand_{s}": (q["hand"], hand_at(0.084, -0.004, 0) * m, f"forearm_{s}"),
            f"fingers_{s}": (hand_at(0.084, -0.004, 0) * m, hand_at(0.165, -0.026, 0) * m, f"hand_{s}"),
            f"seat_{s}": (q["thigh"], end(q["thigh"], leg, 0.08), "hips"),
            f"thigh_{s}": (q["thigh"], q["shin"], "hips"),
            f"cuff_{s}": (np.array([0.100, 0.765, 0.002]) * m, np.array([0.114, 0.595, 0.004]) * m, f"thigh_{s}"),
            f"knee_{s}": (q["shin"], end(q["shin"], leg, 0.05), f"thigh_{s}"),
            f"shin_{s}": (q["shin"], q["foot"], f"thigh_{s}"),
            f"foot_{s}": (q["foot"], q["toe"], f"shin_{s}"),
            f"toe_{s}": (q["toe"], J["toe_L_end"] * m, f"foot_{s}"),
        }
    arm_data = bpy.data.armatures.new("rig")
    ob = bpy.data.objects.new("rig", arm_data)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    for b in BONES:
        h, t, parent = pts[b]
        e = arm_data.edit_bones.new(b)
        e.head = to_blender(np.array([h], float))[0]
        e.tail = to_blender(np.array([t], float))[0]
        if parent:
            e.parent = arm_data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def material(name, rough=0.5, image=None, rough_image=None, color=(1, 1, 1), metal=0.0):
    import bpy

    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    b = t.nodes.get("Principled BSDF")
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Base Color"].default_value = (*color, 1)
    if image is not None:
        n = t.nodes.new("ShaderNodeTexImage")
        n.image = image
        t.links.new(n.outputs[0], b.inputs["Base Color"])
    if rough_image is not None:
        n = t.nodes.new("ShaderNodeTexImage")
        n.image = rough_image
        rough_image.colorspace_settings.name = "Non-Color"
        s = t.nodes.new("ShaderNodeSeparateColor")
        t.links.new(n.outputs[0], s.inputs[0])
        t.links.new(s.outputs["Green"], b.inputs["Roughness"])
        t.links.new(s.outputs["Blue"], b.inputs["Metallic"])
    # Cloth is one sheet: into a sleeve or up a trouser leg one sees its other side. The board is solid.
    m.use_backface_culling = name != "surfer"
    return m


def save_image(arr, path, quality=90):
    """arr 0..1 sRGB, row 0 at the top. JPEG written once, by us, so the exporter only copies it."""
    import bpy
    from PIL import Image

    im = Image.fromarray(np.clip(np.round(arr * 255), 0, 255).astype(np.uint8))
    if path.endswith(".jpg"):
        im.save(path, quality=quality, subsampling=0, optimize=True)
    else:
        im.save(path, optimize=True)
    return bpy.data.images.load(path)


def color_layer(me, C):
    """Linear vertex colour, one per corner or one per vertex."""
    n = len(C)
    dom = "POINT" if n == len(me.vertices) else "CORNER"
    a = me.color_attributes.new("Color", "FLOAT_COLOR", dom)
    a.data.foreach_set("color", np.hstack([C, np.ones((n, 1))]).astype(np.float32).ravel())
    me.color_attributes.active_color = a
    me.color_attributes.render_color_index = 0


def build_body(tmp, size=1024, pieces=None):
    import bpy

    P, fields = pieces or build_pieces()
    order, V, N, F, W, A, who, lips, twin, Q, own = assemble(P, fields)
    UV = unwrap(V, F, who, order, lips, twin, own, size)
    img, rough, fill = bake_paint(V, N, F, UV, who, order, twin, Q, fields, size)
    print(f"body: {len(V)} vertices, {len(F)} triangles, atlas {fill:.0%} used")
    me = new_mesh("body", V, F, N)
    me.uv_layers.new(name="UVMap")
    me.uv_layers[0].data.foreach_set("uv", UV.reshape(-1, 2).astype(np.float32).ravel())
    # Occlusion as colour: what is shut in goes warm before it goes dark.
    a = np.clip(A, 0, 1)
    skin, hair = np.zeros(len(V), bool), np.zeros(len(V), bool)
    for i, name in enumerate(order):
        if name in ("head", "arm", "leg"):
            skin[F[who == i].ravel()] = True
        if name in ("hair", "cap"):
            hair[F[who == i].ravel()] = True
    s, c = 0.30 + 0.70 * a**1.1, np.where(hair, 0.72 + 0.28 * a, 0.40 + 0.60 * a)
    C = np.where(skin[:, None], np.stack([s**0.80, s**1.05, s**1.15], 1), np.stack([c**0.78, c, c**1.05], 1))
    color_layer(me, C)
    r = np.zeros((*rough.shape[:2], 3))
    r[..., :2] = rough
    small = r[2::4, 2::4]
    m = material("surfer", 1.0, save_image(img, os.path.join(tmp, "surfer.jpg"), 90), save_image(small, os.path.join(tmp, "surfer_rough.png")))
    me.materials.append(m)
    ob = bpy.data.objects.new("body", me)
    bpy.context.scene.collection.objects.link(ob)
    arm = rig()
    for i, b in enumerate(BONES):
        g = ob.vertex_groups.new(name=b)
        idx = np.nonzero(W[:, i] > 0)[0]
        for v in idx:
            g.add([int(v)], float(W[v, i]), "REPLACE")
    ob.parent = arm
    mod = ob.modifiers.new("rig", "ARMATURE")
    mod.object = arm
    return ob, arm, dict(V=V, N=N, F=F, W=W, A=A, who=who, order=order, UV=UV, C=C)


# ------------------------------------------------------------------- board --

LENGTH = 2.0
OUTLINE = np.array([
    # z, half width
    (-1.000, 0.0700), (-0.992, 0.0850), (-0.975, 0.0985), (-0.930, 0.1240), (-0.860, 0.1520), (-0.740, 0.1880), (-0.580, 0.2190),
    (-0.380, 0.2430), (-0.160, 0.2560), (0.050, 0.2590), (0.250, 0.2510), (0.430, 0.2310), (0.590, 0.1980), (0.720, 0.1580),
    (0.830, 0.1120), (0.910, 0.0700), (0.960, 0.0385), (0.985, 0.0190), (1.000, 0.0060),
])
HALF = 0.2592


def curve(P, x):
    from scipy.interpolate import PchipInterpolator

    return PchipInterpolator(P[:, 0], P[:, 1])(x)


def outline(z):
    return curve(OUTLINE, np.clip(z, -1, 1))


def rocker(z):
    """The bottom's height along the middle: flat underfoot, a lifted nose, a kick in the tail."""
    z = np.asarray(z, float)
    return np.where(z > 0, 0.140 * np.abs(z) ** 2.7, 0.060 * np.abs(z) ** 2.3)


def thickness(z):
    z = np.asarray(z, float)
    return np.where(z > 0, 0.064 - 0.050 * np.abs(z) ** 2.6, 0.064 - 0.044 * np.abs(z) ** 2.8)


# Half a section, deck middle to bottom middle: u across, v up, both in shares.
SECTION = np.array([
    (0.000, 1.000), (0.260, 0.988), (0.500, 0.945), (0.700, 0.865), (0.840, 0.760), (0.925, 0.645), (0.978, 0.505), (1.000, 0.350),
    (0.988, 0.205), (0.945, 0.085), (0.870, 0.012), (0.680, 0.000), (0.400, 0.030), (0.000, 0.055),
])
DECK_N = 8  # points of the half section that belong to the deck


def board_point(z, k):
    """Point k of the half section at z (x > 0)."""
    z = np.asarray(z, float)
    w, t, y = outline(z), thickness(z), rocker(z)
    u, v = SECTION[k]
    # Towards the tail the rail drops and hardens: it is what lets go of the water.
    tail = S(-z, 0.35, 0.95)
    if 5 <= k <= 9:
        v = v * (1 - 0.45 * tail)
        u = u + (1 - u) * 0.35 * tail * (k >= 8)
    return np.stack([w * u, y + t * v, z], -1)


def deck_height(x, z):
    """Where the deck is, for everything that stands on it."""
    u = np.clip(np.abs(x) / outline(z), 0, 1)
    v = np.interp(u, SECTION[:DECK_N, 0], SECTION[:DECK_N, 1])
    return rocker(z) + thickness(z) * v


def grid_faces(m, n, base=0, flip=False):
    F = []
    for i in range(m - 1):
        for j in range(n - 1):
            a = base + i * n + j
            q = (a, a + 1, a + n + 1, a + n)
            if flip:
                q = q[::-1]
            F += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
    return F


def grid_normals(G, flip=False):
    du = np.gradient(G, axis=0)
    dv = np.gradient(G, axis=1)
    N = np.cross(dv, du)
    l = np.linalg.norm(N, axis=2, keepdims=True)
    N = N / np.maximum(l, 1e-12)
    return -N if flip else N


def build_board(tmp):
    import bpy

    z = np.r_[-1.0075, -1.0055, -1.0, np.linspace(-0.985, -0.80, 5), np.linspace(-0.70, 0.70, 15), 0.78, 0.85, 0.91, 0.955, 0.985, 1.0, 1.0035]
    zc = np.clip(z, -1, 1)
    half = np.stack([board_point(zc, k) for k in range(len(SECTION))], 1)  # stations, points, 3
    half[:, :, 2] = z[:, None]
    # Close the tail and the nose: the last rings shrink onto the middle of the edge.
    for i, s, w in ((0, 0.0, 0.93), (1, 0.55, 0.975), (-1, 0.0, 0.0)):
        m = half[i, :, 1].min() * 0.5 + half[i, :, 1].max() * 0.5
        half[i, :, 1] = m + (half[i, :, 1] - m) * s
        half[i, :, 0] *= w
    other = half[:, ::-1] * [-1, 1, 1]
    ring = np.concatenate([half, other[:, 1:]], 1)  # deck middle, right round, back to deck middle
    N = grid_normals(ring)
    # The seam at the deck's middle line meets itself.
    N[:, 0] = N[:, -1] = unit_rows((N[:, 0] + N[:, -1]) * [0, 1, 1])
    n = ring.shape[1]
    if N[len(z) // 2, 0, 1] < 0:
        N = -N
    parts = []

    def add(V, F, N, mat, C, uv=None):
        F = np.asarray(F, int)
        V, N = np.asarray(V, float), np.asarray(N, float)
        g = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
        keep = np.linalg.norm(g, axis=1) > 1e-10
        F, g = F[keep], g[keep]
        fl = (g * N[F].mean(1)).sum(1) < 0
        F[fl] = F[fl][:, ::-1]
        parts.append((V, F, N, mat, np.broadcast_to(np.asarray(C, float), (len(V), 3)), np.zeros((len(V), 2)) if uv is None else uv))

    k = DECK_N
    deck = np.r_[np.arange(n - k, n - 1), np.arange(0, k)]
    under = np.arange(k - 1, n - k + 1)
    G, M = ring[:, deck], N[:, deck]
    zlo, zhi = z[0], z[-1]
    uv = np.stack([0.5 - G[..., 0] / (2 * HALF), (G[..., 2] - zlo) / (zhi - zlo)], -1)
    # The nose is v = 1 in the finished file; the exporter turns v over, so it is 0 here.
    uv[..., 1] = 1 - uv[..., 1]
    add(G.reshape(-1, 3), grid_faces(len(z), len(deck)), M.reshape(-1, 3), "deck", (1, 1, 1), uv.reshape(-1, 2))
    G, M = ring[:, under], N[:, under]
    uv = np.stack([0.5 - G[..., 0] / (2 * HALF), 1 - (G[..., 2] - zlo) / (zhi - zlo)], -1)
    add(G.reshape(-1, 3), grid_faces(len(z), len(under)), M.reshape(-1, 3), "board_bottom", (1, 1, 1), uv.reshape(-1, 2))
    lin = lambda c: srgb(c) ** 2.2 if isinstance(c, str) else c**2.2
    fins(add, lin)
    pad(add, lin)
    plug(add, lin)
    jet(add, lin)
    names = ["deck", "board_bottom", "fins"]
    V = np.vstack([p[0] for p in parts])
    N_ = np.vstack([p[2] for p in parts])
    C = np.vstack([p[4] for p in parts])
    U = np.vstack([p[5] for p in parts])
    off = np.r_[0, np.cumsum([len(p[0]) for p in parts])]
    F = np.vstack([p[1] + o for p, o in zip(parts, off)])
    mi = np.concatenate([np.full(len(p[1]), names.index(p[3])) for p in parts])
    me = new_mesh("board", V, F, N_)
    me.uv_layers.new(name="UVMap")
    me.uv_layers[0].data.foreach_set("uv", U[F].reshape(-1, 2).astype(np.float32).ravel())
    color_layer(me, C)
    me.materials.append(material("deck", 0.38, save_image(deck_art(), os.path.join(tmp, "deck.jpg"), 88)))
    me.materials.append(material("board_bottom", 0.26, save_image(bottom_art(), os.path.join(tmp, "bottom.jpg"), 88)))
    me.materials.append(material("fins", 0.45))
    me.polygons.foreach_set("material_index", mi.astype(np.int32))
    ob = bpy.data.objects.new("board", me)
    bpy.context.scene.collection.objects.link(ob)
    print(f"board: {len(V)} vertices, {len(F)} triangles")
    return ob


def fins(add, lin):
    """Two side fins toed in and canted out, one behind on the middle line."""
    def fin(x, z0, base, depth, cant, toe, thick, y0=None):
        m, n = 6, 5
        side = 1 if x >= 0 else -1
        for face in (1, -1):
            G = np.zeros((m, n, 3))
            for i in range(m):
                t = i / (m - 1)
                # Raked back, tip narrow.
                lead = z0 + base * 0.5 - depth * (0.62 * t + 0.42 * t**2.2)
                chord = base * (1 - 0.30 * t - 0.62 * t**4)
                for j in range(n):
                    s = j / (n - 1)
                    foil = thick * (1 - 0.72 * t) * (math.sin(math.pi * min(1, s**0.62)) if j not in (0, n - 1) else 0)
                    G[i, j] = (face * foil * 0.5, -depth * t, lead - chord * s)
            # Cant, toe-in, then down from the bottom of the board.
            a, b = math.radians(cant) * side, math.radians(toe) * side
            X, Y, Z = G[..., 0].copy(), G[..., 1].copy(), G[..., 2].copy()
            X, Y = X * math.cos(a) - Y * math.sin(a), X * math.sin(a) + Y * math.cos(a)
            zc = z0
            dz = Z - zc
            X, Z = X - dz * math.sin(b) * 1.0, zc + dz * math.cos(b)
            yb = rocker(Z[:1]) + 0.004 if y0 is None else np.full((1, n), y0)
            G = np.stack([X + x, Y + yb, Z], -1)
            N = grid_normals(G)
            if (N[2, 2, 0] * face) < 0:
                N = -N
            t = np.linspace(0, 1, m)[:, None] * np.ones((1, n))
            C = lin(SUN) * (1 - S(t, 0.25, 0.75))[..., None] + lin(CORAL) * S(t, 0.25, 0.75)[..., None]
            C = C * (0.55 + 0.45 * S(t, 0.0, 0.25))[..., None]
            add(G.reshape(-1, 3), grid_faces(m, n), N.reshape(-1, 3), "fins", C.reshape(-1, 3))

    fin(0.148, -0.665, 0.116, 0.116, 7, 2.5, 0.009)
    fin(-0.148, -0.665, 0.116, 0.116, 7, 2.5, 0.009)
    fin(0.0, -0.845, 0.108, 0.108, 0, 0, 0.009, y0=0.022)


def pad(add, lin):
    """The grip under the back foot: three pieces, ribbed, with a kick to push against."""
    z0, z1 = -0.835, -0.405
    dark, light = lin(srgb("#23262d")), lin(srgb("#3b4049"))
    for a, b in ((-1.0, -0.36), (-0.33, 0.33), (0.36, 1.0)):
        m, n = 23, 6
        G = np.zeros((m + 2, n + 2, 3))
        for i in range(m):
            z = z0 + (z1 - z0) * i / (m - 1)
            w = min(0.150, float(outline(z)) - 0.030) * (1 - 0.16 * float(S(np.array(z), -0.50, -0.40)))
            for j in range(n):
                x = w * (a + (b - a) * j / (n - 1))
                kick = 0.026 * float(S(np.array(-z), 0.755, 0.822))
                h = 0.0052 + kick + (0.0010 if i % 2 else 0.0)
                G[i + 1, j + 1] = (x, float(deck_height(x, z)) + h, z)
        G[0], G[-1] = G[1], G[-2]
        G[:, 0], G[:, -1] = G[:, 1], G[:, -2]
        for e in (0, -1):
            G[e, :, 1] = deck_height(G[e, :, 0], G[e, :, 2]) - 0.002
            G[:, e, 1] = deck_height(G[:, e, 0], G[:, e, 2]) - 0.002
        G[0, :, 2] -= 0.0022
        G[-1, :, 2] += 0.0022
        N = grid_normals(G)
        if N[m // 2, n // 2, 1] < 0:
            N = -N
        rib = (np.arange(m + 2) % 2)[:, None]
        C = np.where(rib[..., None] == 1, dark, light) * np.ones((1, n + 2, 1))
        kick = S(-G[..., 2], 0.752, 0.775)[..., None]
        C = C * (1 - kick) + (lin(CORAL) * 0.9) * kick
        C[0] = C[-1] = dark * 0.6
        C[:, 0] = C[:, -1] = dark * 0.6
        add(G.reshape(-1, 3), grid_faces(m + 2, n + 2), N.reshape(-1, 3), "fins", C.reshape(-1, 3))


def plug(add, lin):
    """What the leash is tied to: a small dark cup between the grip and the outlet."""
    n, z = 14, -0.880
    y = float(deck_height(0.0, z))
    th = np.linspace(0, 2 * math.pi, n + 1)
    rows = [(0.0150, -0.002), (0.0142, 0.0030), (0.0100, 0.0036), (0.0060, 0.0016), (0.0004, 0.0014)]
    G = np.stack([np.stack([r * np.cos(th), np.full(n + 1, y + h), z + r * np.sin(th)], -1) for r, h in rows])
    N = grid_normals(G)
    N[:, 0] = N[:, -1] = unit_rows(N[:, 0] + N[:, -1])
    if N[2, 3, 1] < 0:
        N = -N
    add(G.reshape(-1, 3), grid_faces(len(rows), n + 1), N.reshape(-1, 3), "fins", lin(srgb("#1b1e25")))


def jet(add, lin):
    """A slim housing under the tail with its outlet looking backwards."""
    n = 16
    body = lin(srgb("#1b1e25"))
    rows = [
        # z, half width, half height, how far below the bottom its middle sits
        (-0.560, 0.004, 0.001, 0.000), (-0.590, 0.026, 0.008, 0.002), (-0.660, 0.047, 0.018, 0.007), (-0.760, 0.055, 0.025, 0.010),
        (-0.880, 0.052, 0.029, 0.010), (-0.970, 0.042, 0.031, 0.006), (-1.010, 0.0365, 0.0315, 0.003), (-1.034, 0.0350, 0.0315, 0.002),
    ]
    def tube(rows, col, mid=None):
        G = np.zeros((len(rows), n + 1, 3))
        for i, (z, w, h, d) in enumerate(rows):
            y = float(rocker(max(-1.0, z))) + 0.012 - d
            for j in range(n + 1):
                th = 2 * math.pi * j / n
                G[i, j] = (w * math.cos(th), y + h * math.sin(th), z)
        N = grid_normals(G)
        N[:, 0] = N[:, -1] = unit_rows(N[:, 0] + N[:, -1])
        return G, N

    G, N = tube(rows, body)
    c = G.mean(1, keepdims=True)
    if ((G - c) * N).sum() < 0:
        N = -N
    add(G.reshape(-1, 3), grid_faces(len(rows), n + 1), N.reshape(-1, 3), "fins", body)
    # The lip of the outlet: a bright ring, then the dark throat.
    ring = [(-1.034, 0.0350, 0.0315, 0.002), (-1.0375, 0.0320, 0.0285, 0.002), (-1.0365, 0.0275, 0.0245, 0.002)]
    G, N = tube(ring, body)
    N = unit_rows((N * 0 + [0, 0, -1.0]).reshape(-1, 3)).reshape(N.shape)
    add(G.reshape(-1, 3), grid_faces(3, n + 1), N.reshape(-1, 3), "fins", lin(srgb("#46d3d9")))
    throat = [(-1.0365, 0.0275, 0.0245, 0.002), (-1.000, 0.0240, 0.0210, 0.002), (-0.985, 0.0010, 0.0010, 0.002)]
    G, N = tube(throat, body)
    c = G.mean(1, keepdims=True)
    if ((G - c) * N).sum() > 0:
        N = -N
    add(G.reshape(-1, 3), grid_faces(3, n + 1), N.reshape(-1, 3), "fins", lin(srgb("#0a0c10")))


def deck_art(w=512, h=1024):
    """What the board wears until someone paints it: a sun going down into swell lines. Row 0 is the tail."""
    ss = 3
    X, Y = np.meshgrid((np.arange(w * ss) + 0.5) / (w * ss), (np.arange(h * ss) + 0.5) / (h * ss))
    x = (0.5 - X) * 2 * HALF
    z = -1.0075 + Y * 2.011
    d = outline(np.clip(z, -1, 1)) - np.abs(x)
    px = 0.0011
    E = lambda v: np.clip(v / px + 0.5, 0, 1)[..., None]
    C = np.tile(CREAM, (*x.shape, 1)).astype(float)
    # Bands curving round the nose, like swell round a headland.
    r = np.hypot(x * 0.92, z - 1.06)
    for a, b, c in ((0.500, 0.570, CORAL), (0.585, 0.640, SUN), (0.655, 0.695, srgb("#2f8f9d")), (0.708, 0.732, NAVY)):
        C = C * (1 - E(r - a) * E(b - r)) + c * (E(r - a) * E(b - r))
    # The sun in the nose, cut by three swells.
    s = np.hypot(x, z - 0.690)
    cut_ = np.ones_like(x)
    for q, th in ((0.668, 0.0050), (0.644, 0.0065), (0.617, 0.0080)):
        cut_ *= 1 - np.clip((th - np.abs(z - q - 0.0045 * np.sin(x * 62))) / px + 0.5, 0, 1)
    a = E(0.082 - s) * cut_[..., None]
    C = C * (1 - a) + SUN * a
    # Stringer, pinline, and the colour of the bottom lapped over the rail.
    a = E(0.0021 - np.abs(x)) * 0.55
    C = C * (1 - a) + srgb("#b9894f") * a
    lap = 0.030 + 0.004 * np.sin(z * 9.0)
    a = E(lap - d)
    C = C * (1 - a) + CORAL * a
    a = E(0.0030 - np.abs(d - lap))
    C = C * (1 - a) + NAVY * a
    # Wax where the front foot goes: a little cloudy.
    P = np.stack([x.ravel() * 55, z.ravel() * 55, np.zeros(x.size)], 1)
    v = value_noise(P, 31).reshape(x.shape) * 0.6 + value_noise(P * 2.7, 32).reshape(x.shape) * 0.4
    m = S(0.19 - np.abs(x), 0, 0.05) * S(z, -0.38, -0.25) * S(0.50 - z, 0, 0.12)
    C = C * (1 - (0.10 * m * S(v, 0.35, 0.8))[..., None])
    C = C.reshape(h, ss, w, ss, 3).mean((1, 3))
    return C


def bottom_art(w=256, h=512):
    """What the photographer in the channel sees when he is in the air: the same sun, large, on coral. Row 0 is the tail."""
    ss = 4
    X, Y = np.meshgrid((np.arange(w * ss) + 0.5) / (w * ss), (np.arange(h * ss) + 0.5) / (h * ss))
    x = np.abs(0.5 - X) * 2 * HALF
    z = -1.0075 + Y * 2.011
    px = 0.0020
    E = lambda v: np.clip(v / px + 0.5, 0, 1)[..., None]
    C = np.tile(CORAL, (*x.shape, 1)).astype(float)
    # The sun stands on the horizon; under it the swell comes in, each line lower and wider apart.
    sun = E(0.150 - np.hypot(x, z - 0.330)) * E(z - 0.300)
    C = C * (1 - sun) + CREAM * sun
    for q, th, half in ((0.262, 0.0100, 0.150), (0.216, 0.0120, 0.128), (0.164, 0.0140, 0.094), (0.106, 0.0160, 0.050)):
        a = E(th - np.abs(z - q - 0.0085 * np.cos(x * 52))) * E(half - x)
        C = C * (1 - a) + CREAM * a
    # A line that runs with the rail.
    d = outline(np.clip(z, -1, 1)) - x
    a = E(0.0042 - np.abs(d - 0.052)) * E(z + 0.55)
    C = C * (1 - a) + SUN * a
    return C.reshape(h, ss, w, ss, 3).mean((1, 3))


# -------------------------------------------------------------------- main --


def export(path):
    import bpy

    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        export_apply=False,
        export_yup=True,
        export_normals=True,
        export_tangents=False,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_vertex_color="ACTIVE",
        export_all_vertex_colors=False,
        export_skins=True,
        export_all_influences=False,
        export_def_bones=False,
        export_animations=False,
        export_morph=False,
        export_cameras=False,
        export_lights=False,
        export_extras=False,
    )


def main(out):
    import tempfile

    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    os.makedirs(out, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        build_body(tmp)
        build_board(tmp)
        path = os.path.join(out, "surfer.v1.glb")
        export(path)
        print(f"{path}: {os.path.getsize(path) / 1e6:.2f} MB")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "public", "dyning"))
