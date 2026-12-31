"""
Dyning: what swims in the bay, and what flies over it.

    python scripts/dyning/blender/creatures.py [OUT_DIR]      (default public/dyning)

writes creatures.v1.glb: dolphin, turtle, whale, manta, frigatebird, tern,
fish (one of a school) and flying_fish. One mesh and one material each.

They are drawn as curves: how wide, how high and how deep an animal is from
nose to tail, and where a fin's two edges run. The surface is a function of
two numbers, and its normals come from that function and not from the
triangles, so eight hundred triangles shade like a thing cast in one piece.
A fin's first ring lies on the body and borrows the body's normals and
colours there: that is the fillet.

No bones. creatures.ts bends them in the vertex shader by a second UV map,
'swim' (it is written twice, as uv and as uv1, because nothing here has a
texture):
    u  along the animal, 0 at the nose and 1 at the tail
    v  how much this bit flaps: 0 the body, 1 the tip of a wing or a fin.
       Which side it is on is the sign of x.

Axes as everywhere in the game: metres, x east, y up, nose towards +z. The
origin is the middle of the body and not the ground: they never stand.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import places as K  # noqa: E402  (the kit: colours, noise, sheets, occlusion, the file)
import numpy as np  # noqa: E402
from places import TAU, Geo, Piece, fbm, lin, mix, smooth, unit, vnoise  # noqa: E402
from scipy.interpolate import CubicSpline, PchipInterpolator  # noqa: E402

RAD = math.pi / 180


# ======================================================================
# curves and skins
# ======================================================================

def curve(pairs, soft=0.02):
    """A line through (where, how much) pairs, ironed until light runs over it without a catch."""
    x, y = np.array(pairs, float).T; n = 640; s = np.linspace(x[0], x[-1], n); v = PchipInterpolator(x, y)(s)
    r = int(round(soft * n * 2.5)); g = np.exp(-0.5 * (np.arange(-r, r + 1) / max(1e-6, soft * n)) ** 2) if r else np.ones(1); g /= g.sum()
    # carried on past its ends as it was going, so they stay where they were put
    long = np.concatenate([2 * v[0] - v[r:0:-1], v, 2 * v[-1] - v[-2:-r - 2:-1]]) if r else v
    v = np.convolve(long, g, "valid"); f = CubicSpline(s[::9], v[::9])
    return lambda q: f(np.clip(q, x[0], x[-1]))


def bow(*pts):
    """A Bezier curve through space (or a plane): the first and last points are on it, the others pull."""
    P = np.array(pts, float); n = len(P) - 1; C = [math.comb(n, i) for i in range(n + 1)]

    def at(t):
        t = np.atleast_1d(np.asarray(t, float))[:, None]
        return sum(C[i] * t ** i * (1 - t) ** (n - i) * P[i] for i in range(n + 1))
    return at


def thread(*pts, soft=0.03):
    """A smooth curve through points, at even shares of its length."""
    P = np.array(pts, float); d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); d /= d[-1]
    f = [curve(np.stack([d, P[:, i]], 1), soft) for i in range(P.shape[1])]
    return lambda t: np.stack([g(np.atleast_1d(np.asarray(t, float))) for g in f], -1)


def lattice(a, b, wrap):
    """The triangles of an a by b grid, its columns joined round if it wraps."""
    i = np.arange(a - 1)[:, None] * b; j = np.arange(b if wrap else b - 1)[None]; k = (j + 1) % b
    A, B, D, E = i + j, i + k, i + b + k, i + b + j
    return np.concatenate([np.stack([A, B, D], -1).reshape(-1, 3), np.stack([A, D, E], -1).reshape(-1, 3)])


def slope(F, u, v, ulim=(0.0, 1.0), e=2e-3, ev=2e-3):
    """Which way the surface F(u, v) faces: across its two directions."""
    a, b = np.clip(u - e, *ulim), np.clip(u + e, *ulim)
    return unit(np.cross(F(b, v) - F(a, v), F(u, v + ev) - F(u, v - ev)))


class Body:
    """A long smooth animal, from the nose (s = 0) to the tail (s = 1): half its width, how far
    it rises over its own middle line and how far it hangs under it, all in shares of its length."""

    def __init__(self, L, front, wide, high, deep, line=((0, 0), (1, 0)), nose=0.02, tail=0.01, full=((0, 2), (1, 2)), soft=0.02):
        self.L, self.front, self.nose, self.tail = L, front, nose, tail
        self.w, self.h, self.d, self.y, self.e = (curve(c, soft) for c in (wide, high, deep, line, full))

    def z(self, s):
        return self.L * (self.front - np.asarray(s, float))

    def s(self, z):
        return self.front - np.asarray(z, float) / self.L

    def __call__(self, s, a):
        """The point at s, a radians round from the back (towards +x)."""
        s = np.asarray(s, float); a = np.asarray(a, float); L = self.L
        # both ends are rounded off like an egg's
        r = np.sqrt(np.clip(1 - (1 - np.clip(s / self.nose, 0, 1)) ** 2, 0, 1)) * np.sqrt(np.clip(1 - (1 - np.clip((1 - s) / self.tail, 0, 1)) ** 2, 0, 1))
        c, q = np.cos(a), np.sin(a); e = 2 / self.e(s)
        c, q = np.sign(c) * np.abs(c) ** e, np.sign(q) * np.abs(q) ** e
        return np.stack([self.w(s) * r * q * L, (self.y(s) + np.where(c > 0, self.h(s), self.d(s)) * r * c) * L, self.z(s)], -1)

    def facing(self, s, a):
        s = np.clip(s, 0.35 * self.nose, 1 - 0.35 * self.tail)
        return slope(self, s, a) * -1.0

    def under(self, P):
        """Where on the body a point near it belongs: s, a."""
        P = np.asarray(P, float); s = np.clip(self.s(P[:, 2]), 0.004, 0.996); y = P[:, 1] / self.L - self.y(s); h = np.where(y > 0, self.h(s), self.d(s)); e = self.e(s) / 2
        x = P[:, 0] / self.L / self.w(s); y = y / h
        return s, np.arctan2(np.sign(x) * np.abs(x) ** e, np.sign(y) * np.abs(y) ** e)

    def skin(self, S, A, col, m="skin", tips=(True, True), dent=None, weight=None):
        """The body itself: rings at S, points round at A. col(s, a, P, N) -> colours. dent(s, a) -> metres in along the normal."""
        S, A = np.asarray(S, float), np.asarray(A, float); s, a = (q.ravel() for q in np.meshgrid(S, A, indexing="ij")); k = len(A)
        if dent is None:
            P, N = self(s, a), self.facing(s, a)
        else:
            F = lambda u, v: self(u, v) - self.facing(u, v) * dent(u, v)[:, None]
            P, N = F(s, a), -slope(F, np.clip(s, 0.35 * self.nose, 1 - 0.35 * self.tail), a)
        t = lattice(len(S), k, True); ends = []
        for on, ring, end in ((tips[0], 0, 0.0), (tips[1], len(S) - 1, 1.0)):
            if on:
                j = np.arange(k); ends.append(np.stack([np.full(k, len(P) + len(ends)), ring * k + j, ring * k + (j + 1) % k], 1))
        tips_ = [e for on, e in zip(tips, (0.0, 1.0)) if on]
        if tips_:
            s = np.concatenate([s, tips_]); a = np.concatenate([a, np.zeros(len(tips_))])
            P = np.concatenate([P, self(np.array(tips_), np.zeros(len(tips_)))]); N = np.concatenate([N, [[0, 0, 1.0 if e == 0 else -1.0] for e in tips_]]); t = np.concatenate([t] + ends)
        w = np.stack([s, np.zeros(len(s)) if weight is None else weight(s, a)], 1)
        return Geo(P, t, N, np.clip(col(s, a, P, N), 0, 1), m, w)


def foil(c):
    """The thickness of a wing across its chord, 0..1: round in front, sharp behind."""
    c = np.clip(c, 0, 1)
    return np.maximum(0, (2.969 * np.sqrt(c) - 1.26 * c - 3.516 * c * c + 2.843 * c ** 3 - 1.036 * c ** 4))


def fin(lead, trail, thick, face, V, k, col, swim, body=None, skin=None, fair=(1.22, 2.0), m="skin", bend=None, tip=0.0):
    """A fin, a fluke, a wing: a thin thing with a round front edge and a sharp back one.
    lead, trail: its two edges, from the root (0) to the tip (1). thick(v): half its thickness. face: the way its upper side looks.
    col(v, c, side, P) -> colours, c 0 at the front edge and 1 at the back. swim(v, c, P) -> (u, v).
    body, skin: what it grows out of, and that body's colour function."""
    V = np.asarray(V, float); a = np.arange(k) / k; face = unit(face)

    def F(v, a):
        v = np.clip(v, 0, 1); c = 0.5 + 0.5 * np.cos(TAU * a); A, B = lead(v), trail(v); up = np.sin(TAU * a)
        P = A + (B - A) * c[:, None] + face * (thick(v) * foil(c) * np.sign(up) * (np.abs(up) > 1e-9))[:, None]
        return P if bend is None else P + bend(v, c)
    v, q = (x.ravel() for x in np.meshgrid(V, a, indexing="ij")); P = F(v, q)
    # at the very tip the chord is a point and has no direction: read it a little further in
    N = slope(F, np.clip(v, 0.004, 0.965), q, e=4e-3, ev=6e-3); mid = (lead(v) + trail(v)) / 2 + (0 if bend is None else bend(v, np.full(len(v), 0.5)))
    # out, for a point on the upper side, is `face`
    flat = np.abs(np.sin(TAU * q)) > 0.3
    if np.einsum("ij,j,i->", N[flat], face, np.sign(np.sin(TAU * q[flat]))) < 0:
        N = -N
    # along the sharp edge the two sides meet: both look back
    c = 0.5 + 0.5 * np.cos(TAU * q); back = c > 0.999; N[back] = unit((P - mid)[back] + 1e-9)
    C = np.array(col(v, c, np.sign(np.sin(TAU * q)), P), float); W = np.array(swim(v, c, P), float); t = lattice(len(V), k, True)
    if body is not None:
        # the ring it grows out of: a little longer and a good deal thicker than the fin, laid on the body
        R = P[:k]; M = R.mean(0); d = unit((trail(np.array([0.0])) - lead(np.array([0.0])))[0]); x = (R - M) @ d; f = (R - M) @ face; rest = (R - M) - x[:, None] * d - f[:, None] * face
        Q = M + x[:, None] * d * fair[0] + f[:, None] * face * fair[1] + rest; s, r = body.under(Q); Q = body(s, r); n = body.facing(s, r)
        g = C[:k] if skin is None else skin(s, r, Q, n)
        N[:k] = unit(N[:k] * 0.62 + n * 0.38); C[:k] = C[:k] * 0.62 + g * 0.38
        P = np.concatenate([Q - n * 0.004 * body.L * 0.2, P]); N = np.concatenate([n, N]); C = np.concatenate([g, C]); W = np.concatenate([np.stack([s, np.zeros(k)], 1), W]); t = lattice(len(V) + 1, k, True)
    if tip > 0:
        N[-k:] = unit(N[-k:] + unit((mid[-1] - mid[0])) * tip)
    return Geo(P, t, N, np.clip(C, 0, 1), m, W)


def pair(g):
    """The same on the other side."""
    return [g, g.copy().xf(np.diag([-1.0, 1, 1]))]


def dome(at, out, r, col, sides=8, rings=3, high=0.6, m="skin", swim=(0, 0), rim=None):
    """A small bump: an eye, a knob, a barnacle. rim: a second colour round its foot."""
    out = unit(out); x = unit(np.cross([0.0, 1, 0] if abs(out[1]) < 0.9 else [1.0, 0, 0], out)); y = np.cross(out, x); p, n, c = [], [], []; col = np.asarray(col, float); rim = col if rim is None else np.asarray(rim, float)
    for i in range(rings):
        b = (i / rings) * math.pi / 2; q = np.arange(sides) / sides * TAU + i * 0.0
        d = np.cos(q)[:, None] * x + np.sin(q)[:, None] * y
        p.append(np.asarray(at) + d * r * math.cos(b) + out * r * high * math.sin(b)); n.append(unit(d * math.cos(b) * high + out * (math.sin(b) + 0.05))); c.append(np.broadcast_to(rim if i == 0 else col, (sides, 3)))
    p.append([np.asarray(at) + out * r * high]); n.append([out]); c.append([col])
    t = np.concatenate([lattice(rings, sides, True), [[(rings - 1) * sides + j, (rings - 1) * sides + (j + 1) % sides, rings * sides] for j in range(sides)]])
    return Geo(np.concatenate(p), t, np.concatenate(n), np.concatenate(c), m, np.asarray(swim, float))


def line(body, S, A, wide, col, lift=0.0009, m="skin", swim=None, taper=(0.35, 0.35)):
    """A thin line painted on a body: a mouth, a seam. Narrower towards its ends."""
    S, A = np.asarray(S, float), np.asarray(A, float); P = body(S, A); N = body.facing(S, A); T = unit(np.gradient(P, axis=0)); side = unit(np.cross(N, T)); k = len(S); x = np.linspace(0, 1, k)
    w = wide / 2 * np.minimum(1, np.minimum(taper[0] + x * 5, taper[1] + (1 - x) * 5))[:, None]
    p = np.stack([P - side * w, P + side * w], 1).reshape(-1, 3) + np.repeat(N, 2, 0) * lift * body.L
    # laid flat on a round thing its edges would stand out: press them down again
    s, a = body.under(p); p = body(s, a) + body.facing(s, a) * lift * body.L
    return Geo(p, lattice(k, 2, False), np.repeat(N, 2, 0), col, m, np.stack([s, np.zeros(len(s))], 1), whole=True)


def around(n, gather=0.0, at=math.pi / 2):
    """Angles round a body, both sides alike, drawn towards `at` where the colours change."""
    half = np.linspace(0, math.pi, n // 2 + 1); half = half - gather * np.sin(2 * half) / 2 if at == math.pi / 2 else half
    return np.concatenate([half, -half[-2:0:-1]])


def speck(P, size, seed=0, oct_=3):
    return fbm(np.asarray(P) / size, oct_, seed)


# ======================================================================
# the dolphin
# ======================================================================

def dolphin():
    """A bottlenose, 2.6 m. Blue-grey where the sea is under it, pale where the sky is over it."""
    L = 2.6; P = Piece()
    b = Body(L, 0.42,
             wide=[(0, .0135), (.02, .0165), (.045, .0205), (.062, .031), (.085, .0445), (.12, .0535), (.16, .0615), (.22, .0735), (.30, .083), (.38, .0865), (.46, .084), (.55, .0735), (.65, .0555), (.75, .0365), (.83, .0225), (.90, .0145), (.95, .012), (1, .010)],
             high=[(0, .0095), (.02, .0112), (.043, .0135), (.055, .027), (.072, .0455), (.09, .0555), (.115, .0605), (.15, .0635), (.20, .0715), (.28, .0835), (.38, .0905), (.46, .0895), (.55, .0815), (.65, .0655), (.75, .0465), (.83, .0325), (.90, .0215), (.95, .0125), (1, .006)],
             deep=[(0, .0095), (.02, .0125), (.045, .0165), (.07, .0265), (.10, .0405), (.14, .0555), (.20, .0755), (.28, .093), (.36, .1005), (.45, .0985), (.55, .0855), (.65, .0665), (.75, .0465), (.83, .0315), (.90, .0205), (.95, .0125), (1, .006)],
             line=[(0, -.021), (.045, -.0195), (.09, -.0125), (.15, -.006), (.25, 0), (.55, 0), (.75, .002), (.9, .0035), (1, .0035)],
             full=[(0, 2.2), (.05, 2.3), (.12, 2.12), (.4, 2.05), (.7, 1.9), (.86, 1.75), (1, 2)], nose=.018, tail=.02, soft=.0095)
    CAPE, BACK, SIDE, PALE, BLUSH = lin("#38536c"), lin("#4a6c88"), lin("#7fa3b8"), lin("#f3f1ea"), lin("#f0d6c8")

    def coat(s, a, p, n):
        up = np.cos(a); wob = 0.10 * vnoise(np.stack([s * 9, np.abs(np.sin(a)) * 1.2, s * 0], 1), 3)
        # the pale belly runs up behind the flipper in a flame, and narrows to the tail
        low = curve([(0, -.05), (.05, .02), (.10, -.18), (.16, -.42), (.24, -.60), (.36, -.52), (.50, -.36), (.62, -.42), (.74, -.70), (.86, -.95), (1, -1.1)], .02)(s)
        cape = curve([(0, .62), (.05, .55), (.10, .30), (.2, .42), (.32, .50), (.44, .28), (.56, .18), (.66, .42), (.8, .34), (1, .1)], .02)(s)
        c = mix(PALE, SIDE, smooth(low - .11, low + .20, up + wob)); c = mix(c, BACK, smooth(cape - .34, cape + .06, up + wob * .6)); c = mix(c, CAPE, smooth(cape - .02, cape + .5, up))
        c = mix(c, BLUSH, .5 * smooth(-.55, -.9, up) * smooth(.12, .22, s) * smooth(.62, .45, s))
        # a dark bridle from the beak to the eye, and a shadow round the eye itself
        bridle = np.exp(-((up - np.interp(s, [.05, .13, .2], [.42, .05, -.12])) / .15) ** 2) * smooth(.045, .07, s) * smooth(.19, .13, s)
        c = mix(c, CAPE * .85, .62 * bridle)
        c = mix(c, CAPE, .55 * smooth(.032, 0, s) * smooth(-.1, .35, up)); return c * (1 + .045 * speck(p, .22, 5))[:, None]

    S = [.0025, .009, .02, .034, .044, .052, .061, .072, .087, .104, .124, .148, .176, .21, .25, .295, .34, .385, .43, .475, .52, .565, .61, .655, .70, .745, .79, .835, .875, .91, .94, .965, .985]
    P.add(b.skin(S, around(18, .16), coat))
    # the smile
    q = np.linspace(0, 1, 9); s = .004 + q * .108; a = np.interp(s, [.004, .02, .045, .07, .09, .112], [1.60, 1.62, 1.66, 1.72, 1.70, 1.56])
    P.add(pair(line(b, s, a, .0085, lin("#2c4051"))))
    # eyes, just over the corner of it
    for sx in (1, -1):
        s, a = np.array([.1335]), np.array([1.545 * sx]); at = b(s, a)[0]; n = b.facing(s, a)[0]
        own = coat(s, a, b(s, a), b.facing(s, a))[0]; P.add(dome(at - n * .005, n, .026, own * .80, 8, 2, .32, swim=(.1335, 0), rim=own * .95), dome(at - n * .0022, n, .0140, lin("#0b1116"), 8, 2, .72, swim=(.1335, 0)))
    P.add(dome(b(np.array([.142]), np.array([0.0]))[0] - [0, .003, 0], (0, 1, .1), .021, lin("#22333f"), 7, 2, .18, swim=(.142, 0)))  # the blowhole

    z = b.z
    # pectorals: low on the shoulder, out and back like a plane's
    r0 = b(np.array([.206, .268]), np.array([1.98, 2.04])) * [.93, .93, 1]
    lead = bow(r0[0], r0[0] + [.10, -.045, -.02], r0[0] + [.235, -.125, -.15], r0[0] + [.300, -.165, -.335]); trail = bow(r0[1], r0[1] + [.075, -.04, .0], r0[1] + [.165, -.09, -.05], r0[0] + [.300, -.165, -.335])
    P.add(pair(fin(lead, trail, lambda v: .0165 * np.sqrt(np.clip(1 - v, 0, 1)) + .0012, (.42, .90, 0), [.03, .16, .34, .54, .74, .90, 1], 8,
                   lambda v, c, sd, p: mix(mix(BACK, SIDE, .35), CAPE, smooth(0, .5, v) * .9) * np.where(sd > 0, 1.0, 1.16)[:, None], lambda v, c, p: np.stack([b.s(p[:, 2]), v ** 1.3], 1), b, coat, (1.25, 2.4))))
    # the dorsal: leaning back, hollow behind
    y0 = b(np.array([.425, .552]), np.zeros(2)); f, r = y0[0] - [0, .012, 0], y0[1] - [0, .010, 0]; t = np.array([0, y0[0][1] + .232, z(.582)])
    P.add(fin(bow(f, f + [0, .085, -.085], f + [0, .222, -.245], t), bow(r, r + [0, .045, .055], r + [0, .13, .015], t), lambda v: .021 * (1 - v) ** .75 + .0012, (1, 0, 0), [.04, .2, .4, .6, .78, .92, 1], 8,
              lambda v, c, sd, p: mix(BACK, CAPE, .4 + .6 * smooth(0, .6, v)), lambda v, c, p: np.stack([b.s(p[:, 2]), v * 0], 1), b, coat, (1.2, 2.8)))
    # flukes: lying flat, a notch between them
    f, r = np.array([.0, .008, z(.918)]), np.array([.0, .008, z(.988)]); t = np.array([.318, -.004, z(1.012)])
    P.add(pair(fin(bow(f, f + [.10, .0, -.020], f + [.245, -.004, -.085], t), bow(r, r + [.05, 0, -.052], r + [.175, -.002, .018], t), lambda v: .0165 * (1 - v) ** .7 + .0012, (0, 1, 0), [.0, .12, .28, .46, .64, .80, .92, 1], 8,
                   lambda v, c, sd, p: mix(BACK, CAPE, .3 + .5 * smooth(0, .5, v)) * np.where(sd > 0, 1.0, 1.22)[:, None], lambda v, c, p: np.stack([np.clip(b.s(p[:, 2]), 0, 1), .8 * smooth(.05, 1, v)], 1))))
    return K.bake(P, far=.5, strength=.62, rays=40, soft=(), cull=False)


# ======================================================================
# the whale
# ======================================================================

def whale():
    """A humpback, 13 m. The wings of it are a third as long as the rest."""
    L = 13.0; P = Piece(); h = K.Hand(77)
    b = Body(L, 0.40,
             wide=[(0, .026), (.03, .044), (.07, .0585), (.13, .072), (.20, .084), (.28, .0945), (.36, .1005), (.45, .098), (.54, .087), (.62, .0705), (.70, .051), (.78, .0335), (.85, .0215), (.91, .0145), (.96, .0125), (1, .010)],
             high=[(0, .012), (.03, .0165), (.08, .0235), (.14, .034), (.19, .0465), (.24, .0565), (.32, .0695), (.42, .0785), (.52, .0785), (.60, .0725), (.655, .0665), (.72, .0525), (.80, .0365), (.87, .0245), (.93, .0155), (1, .007)],
             deep=[(0, .017), (.02, .034), (.05, .0525), (.10, .0725), (.17, .0905), (.25, .1055), (.34, .1175), (.43, .117), (.52, .1025), (.62, .0785), (.70, .058), (.78, .0415), (.86, .0275), (.93, .0165), (1, .007)],
             line=[(0, -.012), (.1, -.008), (.3, 0), (1, .003)], full=[(0, 2.5), (.12, 2.45), (.3, 2.2), (.6, 2.0), (.85, 1.75), (1, 2)], nose=.028, tail=.02, soft=.012)
    INK, SLATE, SHEEN, PALE, PLEAT = lin("#22384c"), lin("#2f4c64"), lin("#54758c"), lin("#eceee8"), lin("#5f7c8e")
    # the throat is folded like a fan: ridges and grooves from the chin to the navel
    low = 13; A_low = np.linspace(-1.36, 1.36, 2 * low + 1) + math.pi; A_up = np.linspace(-1.60, 1.60, 11)[1:-1]
    A = np.concatenate([A_up, A_low]); groove = np.concatenate([np.zeros(len(A_up)), np.tile([0, 1], low + 1)[:2 * low + 1]])
    fold = lambda s: smooth(.012, .05, s) * smooth(.60, .47, s)

    def dent(s, a):
        r = np.mod(a, TAU) - math.pi; on = smooth(1.42, 1.28, np.abs(r)); return on * fold(s) * (.5 - .5 * np.cos((r + 1.36) / 2.72 * TAU * low)) * .048

    def coat(s, a, p, n):
        up = np.cos(a); r = np.mod(a, TAU) - math.pi; wob = .16 * speck(p, 1.3, 3) + .05 * speck(p, .35, 8)
        jaw = curve([(0, .30), (.05, .22), (.12, .02), (.2, -.12), (.3, -.30), (.42, -.42), (.54, -.60), (.7, -.92), (.8, -1.1), (1, -1.2)], .02)(s)
        c = mix(PALE, SLATE, smooth(jaw - .26, jaw + .10, up + wob)); c = mix(c, INK, smooth(.05, .75, up + wob * .5)); c = mix(c, SHEEN, .35 * np.exp(-((up - .25) / .3) ** 2) * smooth(.2, .4, s))
        on = smooth(1.42, 1.30, np.abs(r)) * fold(s); g = .5 - .5 * np.cos((r + 1.36) / 2.72 * TAU * low)
        c = mix(c, mix(PLEAT, INK, smooth(jaw - .1, jaw + .3, up)) * .62, on * g * .86)
        # old scars and salt
        scar = smooth(.50, .62, np.abs(vnoise(p * [1.1, 1.6, .55], 12))); return mix(c, PALE * .9, .10 * scar * smooth(-.2, .5, up)) * (1 + .07 * speck(p, .5, 5))[:, None]

    front = np.array([.004, .013, .028, .052, .085, .125, .17, .22, .275, .335, .395, .455, .515, .57]); back = np.array([.61, .65, .70, .75, .80, .85, .895, .93, .96, .985])
    P.add(b.skin(front, A, coat, tips=(True, False), dent=dent))
    # behind the navel there is nothing left to fold: half the points, sewn to the last full ring
    A2 = np.concatenate([A_up, A_low[::3]]) if (2 * low + 1) % 3 == 0 else np.concatenate([A_up, np.linspace(-1.36, 1.36, 9) + math.pi]); P.add(b.skin(back, A2, coat, tips=(False, True)))
    P.add(seam(b, front[-1], A, back[0], A2, coat))

    # the mouth: along the jaw, then down to a corner under the eye
    q = np.linspace(0, 1, 12); s = .006 + q * .205; a = np.interp(s, [.006, .05, .10, .15, .185, .211], [1.36, 1.33, 1.38, 1.50, 1.72, 1.98]); P.add(pair(line(b, s, a, .052, INK * .45, lift=.0006)))
    # knobs, each with one hair in it: along both lips and down the middle of the head
    knobs = [(.02 + .034 * i, 1.12 - .02 * i) for i in range(5)] + [(.03 + .036 * i, .80) for i in range(4)] + [(.035, 1.62), (.075, 1.66), (.115, 1.74), (.05, 1.95), (.095, 2.02)]
    for s_, a_ in knobs:
        for sx in (1, -1):
            s, a = np.array([s_ + h.g(.003)]), np.array([(a_ + h.g(.05)) * sx]); at = b(s, a)[0]; n = b.facing(s, a)[0]; own = coat(s, a, b(s, a), b.facing(s, a))[0]; P.add(dome(at - n * .012, n, h.u(.06, .10), mix(own * .74, INK, .25), 6, 1, .55, swim=(s_, 0), rim=own))
    for s_ in (.05, .09, .13, .165):
        at = b(np.array([s_]), np.array([0.0]))[0]; P.add(dome(at - [0, .02, 0], (0, 1, .15), .085, INK * .9, 6, 1, .55, swim=(s_, 0), rim=SLATE))
    # barnacles where the chin meets the world
    for i in range(12):
        s_, a_ = (h.u(.008, .05), h.u(2.0, 4.3)) if i < 8 else (h.u(.06, .16), h.pick([1.75, -1.75]) + h.g(.1)); at = b(np.array([s_]), np.array([a_]))[0]; n = b.facing(np.array([s_]), np.array([a_]))[0]
        P.add(dome(at - n * .01, n, h.u(.035, .06), lin("#e9e1cd"), 5, 1, .8, swim=(s_, 0)))
    # two nostrils behind a splash guard, on the highest point of the head
    at = b(np.array([.195]), np.array([0.0]))[0]; P.add(dome(at - [0, .05, .16], (0, 1, 0), .20, SLATE, 7, 2, .75, swim=(.18, 0)), *pair(dome(at + [.075, -.012, .02], (.25, 1, 0), .075, INK * .3, 6, 1, .35, swim=(.195, 0))))
    for sx in (1, -1):
        s, a = np.array([.222]), np.array([1.80 * sx]); at = b(s, a)[0]; n = b.facing(s, a)[0]; own = coat(s, a, b(s, a), b.facing(s, a))[0]; P.add(dome(at - n * .03, n, .15, own * .7, 8, 2, .36, swim=(.222, 0), rim=own * .92), dome(at - n * .012, n, .058, lin("#0a1016"), 7, 2, .8, swim=(.222, 0)))

    z = b.z
    # the wings: four metres, white below and dark above as in this ocean, scalloped along the front
    r0 = b(np.array([.272, .338]), np.array([1.92, 2.02])) * [.93, .93, 1]; T = r0[0] + [3.35, -1.15, -2.35]
    base = bow(r0[0], r0[0] + [.95, -.28, -.10], r0[0] + [2.35, -.78, -.80], T); rear = bow(r0[1], r0[1] + [.85, -.26, -.05], r0[1] + [2.10, -.72, -.55], T)
    ripple = lambda v: (.075 * np.sin(np.clip(v, 0, 1) * TAU * 3.7 - .6) * smooth(.08, .2, v) * smooth(1.0, .9, v))[:, None] * np.array([.35, 0, 1.0])
    V = np.array([.02, .10, .18, .255, .325, .395, .46, .525, .59, .655, .72, .785, .85, .92, 1])
    face = (.30, .95, 0)
    P.add(pair(fin(lambda v: base(v) + ripple(v), rear, lambda v: .17 * (1 - v) ** .62 + .006, face, V, 6,
                   lambda v, c, sd, p: mix(mix(PALE, SLATE, np.where(sd > 0, np.clip(1.02 - .42 * smooth(.25, 1.0, v) + .60 * speck(p, .6, 9) - .30 * smooth(.22, 0, c), 0, 1), .06)), PALE, .55 * (c < .02)),
                   lambda v, c, p: np.stack([b.s(p[:, 2]), v], 1), b, coat, (1.2, 2.2))))
    # not much of a fin: a step on a hump
    y0 = b(np.array([.600, .672]), np.zeros(2)); f, r = y0[0] - [0, .06, 0], y0[1] - [0, .05, 0]; t = np.array([0, y0[0][1] + .30, z(.672)])
    P.add(fin(bow(f, f + [0, .17, -.45], t + [0, .05, .22], t), bow(r, r + [0, .10, .12], t + [0, -.10, .06], t), lambda v: .15 * (1 - v) ** .6 + .008, (1, 0, 0), [.05, .3, .55, .8, 1], 8,
              lambda v, c, sd, p: np.broadcast_to(INK, (len(v), 3)), lambda v, c, p: np.stack([b.s(p[:, 2]), v * 0], 1), b, coat, (1.25, 2.6)))
    # flukes, wide as a room, white underneath, frayed along the back
    f, r = np.array([.0, .05, z(.917)]), np.array([.0, .05, z(.990)]); t = np.array([2.22, .0, z(1.024)]); fray = lambda v: (.055 * np.sin(np.clip(v, 0, 1) * TAU * 5.0) * smooth(.12, .3, v) * smooth(1, .85, v))[:, None] * np.array([0, 0, 1.0])
    lf = bow(f, f + [.62, 0, .04], f + [1.72, 0, -.42], t); tr = bow(r, r + [.30, 0, -.42], r + [1.20, 0, .10], t)
    P.add(pair(fin(lf, lambda v: tr(v) + fray(v), lambda v: .125 * (1 - v) ** .7 + .006, (0, 1, 0), [.0, .09, .19, .29, .39, .49, .59, .69, .79, .88, .955, 1], 6,
                   lambda v, c, sd, p: np.where((sd < 0)[:, None], mix(PALE, INK, np.clip(smooth(.82, 1, c) + smooth(.10, 0, c) * .8 + smooth(.86, 1, v) * .7 + smooth(.14, .02, v) + .35 * speck(p, .5, 4), 0, 1)), mix(SLATE, INK, .6)),
                   lambda v, c, p: np.stack([np.clip(b.s(p[:, 2]), 0, 1), .8 * smooth(.05, 1, v)], 1))))
    return K.bake(P, far=2.2, strength=.6, rays=40, soft=(), cull=False)


def seam(b, s0, A0, s1, A1, coat, m="skin"):
    """Sew two rings of a body together that do not have the same number of points."""
    A0, A1 = np.sort(np.mod(A0, TAU)), np.sort(np.mod(A1, TAU)); n0, n1 = len(A0), len(A1); s = np.concatenate([np.full(n0, s0), np.full(n1, s1)]); a = np.concatenate([A0, A1]); P = b(s, a); N = b.facing(s, a); t = []; i = j = 0
    while i < n0 or j < n1:
        u = A0[(i + 1) % n0] + (TAU if i + 1 >= n0 else 0); v = A1[(j + 1) % n1] + (TAU if j + 1 >= n1 else 0)
        if j >= n1 or (i < n0 and u <= v):
            t.append((i % n0, (i + 1) % n0, n0 + j % n1)); i += 1
        else:
            t.append((i % n0, n0 + (j + 1) % n1, n0 + j % n1)); j += 1
    return Geo(P, t, N, np.clip(coat(s, a, P, N), 0, 1), m, np.stack([s, s * 0], 1))


# ======================================================================
# the turtle
# ======================================================================

# The plates of the shell, each a ring of corners (t, q): t from the front of the shell to the back,
# q across it, 1 at the rim. The right half; the left is its mirror. This is how a green turtle is tiled.
SPINE = [[(.052, .30), (.232, .225)], [(.232, .225), (.325, .40), (.418, .225)], [(.418, .225), (.505, .405), (.592, .225)], [(.592, .225), (.678, .43), (.764, .25)], [(.764, .25), (.858, .56), (.935, .40)]]
RIBS = [[(.052, .30), (.232, .225), (.325, .40), (.345, .815), (.205, .81), (.10, .76)], [(.325, .40), (.418, .225), (.505, .405), (.525, .815), (.345, .815)],
        [(.505, .405), (.592, .225), (.678, .43), (.705, .805), (.525, .815)], [(.678, .43), (.764, .25), (.858, .56), (.868, .775), (.705, .805)]]
# The brim: from the middle of the neck round to the tail, its inner corners and its outer ones.
RIM_IN = [(.052, .30), (.10, .76), (.205, .81), (.275, .8125), (.345, .815), (.435, .815), (.525, .815), (.615, .81), (.705, .805), (.787, .79), (.868, .775), (.90, .59), (.935, .40), (.935, 0)]
RIM_OUT = [(.0, .75), (.038, .995), (.13, .995), (.225, .995), (.315, .995), (.41, .995), (.505, .995), (.60, .995), (.695, .995), (.785, .995), (.865, .995), (.925, .995), (.975, .995), (1.0, 0)]


def turtle():
    """A green turtle, a metre of shell. Not green: the name is from the fat."""
    P = Piece(); h = K.Hand(31); LONG, FRONT = 1.04, .47
    half = curve([(0, .10), (.04, .205), (.10, .29), (.18, .357), (.28, .402), (.40, .418), (.52, .405), (.64, .362), (.75, .296), (.85, .214), (.93, .128), (.975, .068), (1, .03)], .018)
    crown = curve([(0, .062), (.05, .098), (.13, .152), (.25, .205), (.38, .228), (.50, .224), (.62, .194), (.75, .142), (.87, .084), (1, .028)], .03)

    def shell(t, q):
        t = np.asarray(t, float); q = np.asarray(q, float); a = np.abs(q)
        # a dome that ends in a brim
        y = crown(t) * (np.clip(1 - np.clip(a, 0, 1) ** 2.5, 0, 1) ** .74) * (1 - .16 * smooth(.72, .92, a)) - .012 * smooth(.8, 1, a)
        return np.stack([half(t) * q, y, LONG * (FRONT - t) + .035 * (1 - a) * smooth(.12, 0, t) - .0 * t], -1)
    face = lambda t, q: slope(shell, np.clip(t, .012, .988), np.clip(q, -.965, .965), e=4e-3, ev=8e-3) * [1, 1, 1]
    up = lambda t, q: (lambda n: np.where(n[:, 1:2] < 0, -n, n))(face(t, q))
    SEAM, DARK, BROWN, AMBER, HONEY, OLIVE = lin("#33271a"), lin("#4c3a22"), lin("#7d5c31"), lin("#c48f45"), lin("#e3b768"), lin("#6f6a37")

    def plate(corners, heart, cuts=.12, rays=.9, tone=1.0, soft=.11):
        """One plate: a dark seam, an edge of rays, a dark heart they all come from. It swells a little, so each catches the light by itself."""
        E = []
        for i, a in enumerate(corners):
            b = corners[(i + 1) % len(corners)]; k = max(1, int(round(np.linalg.norm((shell(*np.array(a)[:, None]) - shell(*np.array(b)[:, None]))[0]) / cuts))); E += [np.array(a) + (np.array(b) - np.array(a)) * j / k for j in range(k)]
        E = np.array(E); k = len(E); mid = np.array(heart); I = E + (mid - E) * .115; J = E + (mid - E) * .62; Q = np.concatenate([E, I, J, [mid]]); p = shell(Q[:, 0], Q[:, 1]); n = up(Q[:, 0], Q[:, 1]); out = p - p[-1]
        swell = np.concatenate([np.full(k, .30), np.full(k, .17), np.full(k, .05), [0]]); n = unit(n + unit(out + 1e-9) * swell[:, None] * soft / .11)
        p = p + n * np.concatenate([np.zeros(k), np.full(k, .0035), np.full(k, .006), [.006]])[:, None]
        ray = np.array([h.u(.0, .35) if j % 2 else h.u(.62, 1.0) for j in range(k)]) * rays; edge = mix(mix(BROWN, OLIVE, h.u(0, .5)), mix(AMBER, HONEY, h.u(0, 1, k)[:, None]), ray) * tone; near = mix(mix(DARK, BROWN, .5), AMBER, np.roll(ray, 1) * .55) * tone
        c = np.concatenate([np.broadcast_to(SEAM, (k, 3)), edge, near, [mix(DARK, BROWN, .35) * tone]]); j = np.arange(k); m = (j + 1) % k
        t = np.concatenate([np.stack([j, m, k + m], 1), np.stack([j, k + m, k + j], 1), np.stack([k + j, k + m, 2 * k + m], 1), np.stack([k + j, 2 * k + m, 2 * k + j], 1), np.stack([2 * k + j, 2 * k + m, np.full(k, 3 * k)], 1)])
        return Geo(p, t, n, c, "shell", np.stack([.15 + .7 * Q[:, 0], Q[:, 0] * 0], 1), whole=True)
    flip = lambda c: [(t, -q) for t, q in c][::-1]
    for i, side in enumerate(SPINE):
        c = side + [(t, -q) for t, q in side[::-1]]; ts = [t for t, _ in side]; P.add(plate(c, (ts[0] + (ts[-1] - ts[0]) * .62, 0.0)))
    for c in RIBS:
        q = np.array(c); heart = (q[:, 0].mean() + .012, q[:, 1].mean() * .92); P.add(plate(c, heart), plate(flip(c), (heart[0], -heart[1])))
    # the brim: small plates from the neck round to the tail, and one over the neck itself
    for a in range(len(RIM_IN) - 1):
        for sx in (1, -1):
            c = [RIM_OUT[a], RIM_OUT[a + 1], RIM_IN[a + 1], RIM_IN[a]]; c = [(t, q * sx) for t, q in c]; c = c if sx > 0 else c[::-1]
            P.add(rimplate(shell, up, c, h, SEAM, mix(DARK, OLIVE, h.u(.2, .8)), mix(BROWN, AMBER, h.u(.2, .7)), mix(AMBER, HONEY, h.u(0, .8))))
    P.add(plate([(.0, .75), (.052, .30), (.052, -.30), (.0, -.75)][::-1], (.03, 0), .2, .4))
    # one dark dome under them all, so that a gap is a seam and not a window
    R, C = np.meshgrid([.004, .05, .14, .26, .40, .54, .68, .82, .93, .996], [-.985, -.80, -.45, 0, .45, .80, .985], indexing="ij"); B = shell(R.ravel(), C.ravel()) - up(R.ravel(), C.ravel()) * .006; P.add(sheet_out(B.reshape(R.shape + (3,)), np.tile(SEAM, (R.size, 1)), "shell", np.stack([.15 + .7 * R, R * 0], -1), (0, 1, 0)))

    # underneath: the breastplate, cream, tucked up under the brim
    PLATE, WARM = lin("#f1e2b6"), lin("#dcb978"); rows = np.array([.0, .05, .12, .22, .34, .46, .58, .70, .81, .90, .96, 1.0]); q = np.linspace(-1, 1, 9)
    R, C = np.meshgrid(rows, q, indexing="ij"); drop = curve([(0, .0), (.06, .062), (.18, .098), (.4, .112), (.62, .100), (.82, .064), (1, .0)], .03); Y = -drop(R) * np.clip(1 - np.abs(C) ** 3.0, 0, 1) ** .8 - .013
    B = np.stack([half(R) * C * .985, Y, LONG * (FRONT - R) + .035 * (1 - np.abs(C)) * smooth(.12, 0, R)], -1); tone = mix(PLATE, WARM, np.clip(.25 + .5 * speck(B.reshape(-1, 3), .16, 2) + .8 * smooth(.75, 1, np.abs(C.ravel())), 0, 1)) * (1 - .22 * np.exp(-(C.ravel() / .05) ** 2))[:, None]
    P.add(sheet_out(B, tone, "shell", np.stack([.15 + .7 * R, R * 0], -1), (0, -1, 0)))

    # skin: dark plates with pale seams between them
    HIDE, HIDE2, CREAM, CHEEK = lin("#5a5130"), lin("#3f3a26"), lin("#ead9a0"), lin("#8d7440")
    b = Body(.46, .0, wide=[(0, .055), (.05, .10), (.13, .148), (.26, .176), (.38, .172), (.50, .150), (.62, .150), (.8, .19), (1, .22)], high=[(0, .06), (.05, .088), (.14, .125), (.26, .150), (.38, .148), (.5, .12), (.62, .11), (.8, .13), (1, .14)],
             deep=[(0, .055), (.06, .085), (.16, .112), (.28, .120), (.4, .112), (.52, .11), (.65, .125), (.8, .14), (1, .15)], line=[(0, -.03), (.12, -.01), (.3, .0), (.55, -.03), (.8, -.09), (1, -.13)], full=[(0, 2.2), (.3, 2.3), (1, 2)], nose=.07, tail=.001, soft=.014)
    HZ = .80

    def face_coat(s, a, p, n):
        u = np.cos(a); cell = vnoise(p * 21.0, 5); net = smooth(.16, .02, np.abs(cell)); c = mix(HIDE2, HIDE, .5 + .5 * cell); c = mix(c, CHEEK, .55 * smooth(.35, -.1, np.abs(u)) * smooth(.45, .3, s)); c = mix(c, CREAM * .92, net * .62 * smooth(.62, .3, s))
        c = mix(c, CREAM, smooth(-.38, -.70, u + .1 * cell)); return mix(c, CREAM * .9, .55 * smooth(.05, .0, s) + .5 * smooth(.12, .05, s) * smooth(.1, -.4, u))
    g = b.skin([.006, .03, .065, .11, .16, .215, .275, .34, .41, .49, .58, .68, .80, .97], around(12), face_coat, "shell", tips=(True, False)); g.w[:, 0] = .02 + .16 * g.w[:, 0]; g.at(0, .035, HZ); P.add(g)
    q = np.linspace(0, 1, 7); m_ = line(b, .008 + q * .215, 1.72 + .10 * np.sin(q * 3) - .16 * q ** 2, .0055, SEAM, .003, "shell"); m_.at(0, .035, HZ); m_.w[:, 0] = .04; P.add(pair(m_))
    for sx in (1, -1):
        s, a = np.array([.165]), np.array([1.20 * sx]); at = b(s, a)[0] + [0, .035, HZ]; n = b.facing(s, a)[0]; P.add(dome(at - n * .007, n, .029, HIDE2 * .75, 8, 2, .42, "shell", (.04, 0), rim=mix(HIDE, CREAM, .30)), dome(at - n * .003 + [0, -.001, .001], n, .0150, lin("#0c0d0c"), 7, 2, .85, "shell", (.04, 0)))

    def limb(v, c, sd, p):
        cell = vnoise(p * [17, 5, 15], 9); net = smooth(.17, .03, np.abs(cell)); k = mix(HIDE2, HIDE, .5 + .5 * cell); k = mix(k, CREAM * .85, net * .5); edge = np.maximum(smooth(.10, .0, c), smooth(.86, 1, c)); k = mix(k, CREAM * .9, .72 * edge)
        return np.where((sd < 0)[:, None], mix(CREAM, WARM, .3 + .25 * cell) * mix(np.ones(3), HIDE / HIDE.max() * .8, .55 * smooth(.35, .9, v) * smooth(.1, .5, c)), k)
    # the front flippers are wings, with an elbow
    lead = thread((.17, -.012, .405), (.29, -.016, .475), (.415, -.02, .475), (.545, -.024, .405), (.665, -.028, .285), (.765, -.031, .130), (.825, -.033, -.035)); trail = thread((.20, -.012, .175), (.30, -.016, .235), (.405, -.02, .262), (.505, -.024, .215), (.60, -.028, .115), (.705, -.031, .015), (.825, -.033, -.035))
    P.add(pair(fin(lead, trail, lambda v: .030 * np.clip(1 - v, 0, 1) ** .55 + .002, (0, 1, 0), [0, .10, .21, .32, .43, .54, .65, .76, .86, .94, 1], 8, limb, lambda v, c, p: np.stack([np.full(len(v), .28), smooth(.0, 1, v) * .85 + .15 * v], 1), m="shell")))
    # the back ones steer
    lead = thread((.125, -.022, -.355), (.205, -.026, -.385), (.285, -.03, -.465), (.325, -.033, -.560), (.318, -.034, -.640)); trail = thread((.06, -.022, -.445), (.115, -.026, -.500), (.175, -.03, -.590), (.235, -.033, -.650), (.318, -.034, -.640))
    P.add(pair(fin(lead, trail, lambda v: .021 * np.clip(1 - v, 0, 1) ** .5 + .002, (0, 1, 0), [0, .2, .4, .6, .8, .93, 1], 6, limb, lambda v, c, p: np.stack([np.full(len(v), .9), v * .8], 1), m="shell")))
    t = K.sweep([(0, -.03, -.50), (0, -.033, -.565), (0, -.036, -.625)], K.tube_profile(.026, 6, .8), HIDE, "shell", [1, .62, .08], w=(.98, 0)); P.add(t)
    return K.bake(P, far=.3, strength=.55, rays=36, soft=(), cull=False)


def rimplate(shell, up, c, h, seam_, dark, col, tip):
    """A plate of the brim: a dark seam where it meets its neighbours, a dark corner behind, bright along its outer edge."""
    c = np.array(c); mid = c.mean(0); I = c + (mid - c) * .20; Q = np.concatenate([c, I]); p = shell(Q[:, 0], Q[:, 1]); n = up(Q[:, 0], Q[:, 1]); n = unit(n + unit(p - p.mean(0)) * np.repeat([.22, .1], 4)[:, None]); p[4:] += n[4:] * .003
    k = np.arange(4); out = np.isin(k, np.argsort(np.linalg.norm(p[:4, [0, 2]], axis=1))[2:]); late = c[:, 0] > mid[0]
    col_ = np.concatenate([np.where(out[:, None], mix(seam_, tip, .45), seam_), np.where(out[:, None], np.where(late[:, None], mix(tip, col, .55), tip), np.where(late[:, None], dark, col))]); m = (k + 1) % 4
    t = np.concatenate([np.stack([k, m, 4 + m], 1), np.stack([k, 4 + m, 4 + k], 1), [[4, 5, 6], [4, 6, 7]]]); return Geo(p, t, n, col_, "shell", np.stack([.15 + .7 * Q[:, 0], Q[:, 0] * 0], 1), whole=True)


def sheet_out(P, col, m, w, out):
    """A grid of points as a surface that looks towards `out`."""
    g = K.sheet(P, np.asarray(col).reshape(-1, 3), m, w)
    if (g.n @ np.asarray(out, float)).sum() < 0:
        g.n = -g.n; g.wind_up()
    return g


# ======================================================================
# the manta
# ======================================================================

def manta():
    """A reef manta, 4.2 m from tip to tip. All wing, with a mouth in front."""
    P = Piece(); SPAN = 2.1; h = K.Hand(5)
    lead = curve([(0, .640), (.05, .640), (.105, .625), (.15, .565), (.20, .490), (.27, .425), (.36, .350), (.47, .235), (.58, .085), (.69, -.095), (.80, -.300), (.89, -.485), (.95, -.625), (1, -.765)], .014)
    trail = curve([(0, -.905), (.05, -.895), (.10, -.870), (.17, -.830), (.27, -.755), (.38, -.660), (.50, -.560), (.62, -.490), (.74, -.475), (.84, -.535), (.92, -.635), (.97, -.715), (1, -.765)], .02)
    thick = curve([(0, .158), (.06, .155), (.11, .140), (.17, .112), (.25, .086), (.36, .062), (.5, .042), (.65, .027), (.8, .015), (.92, .007), (1, .002)], .02)
    lift = curve([(0, .02), (.12, .018), (.25, .0), (.6, -.012), (1, 0)], .03)
    NIGHT, INK, GHOST, WHITE, SMOKE = lin("#22384a"), lin("#132330"), lin("#b9cdd3"), lin("#f4f3ec"), lin("#7d929c")

    def F(v, a):
        x = np.abs(v); c = .5 + .5 * np.cos(TAU * a); s = np.sin(TAU * a); z = lead(x) + (trail(x) - lead(x)) * c; blunt = foil(c)
        # the head is a box with a slot in it, not a wing: keep it thick right up to the lips
        blunt = blunt + (np.clip(1 - (1 - np.clip(c / .10, 0, 1)) ** 2, 0, 1) ** .5 * smooth(1.0, .45, c) - blunt) * smooth(.16, .07, x) * .82
        y = lift(x) + thick(x) * blunt * np.where(s > 0, 1.05, .80) * np.sign(s) * (np.abs(s) > 1e-9)
        return np.stack([v * SPAN, y, z], -1)
    V = np.array([0, .045, .085, .12, .155, .20, .25, .31, .37, .44, .51, .58, .65, .72, .79, .85, .905, .955, 1]); V = np.concatenate([-V[:0:-1], V]); k = 16; a = np.arange(k) / k
    v, q = (g.ravel() for g in np.meshgrid(V, a, indexing="ij")); p = F(v, q); n = slope(F, np.clip(v, -.975, .975), q, ulim=(-1, 1), e=6e-3, ev=6e-3); s = np.sin(TAU * q); c = .5 + .5 * np.cos(TAU * q)
    if (n[:, 1] * np.sign(s)).sum() < 0:
        n = -n
    back = c > .999; n[back] = unit(np.stack([v[back] * 0, v[back] * 0, -np.ones(back.sum())], 1)); x = np.abs(v); X, Z = np.abs(p[:, 0]), p[:, 2]; mot = speck(p * [1, .3, 1], .5, 21)
    # over the shoulders two pale hooks, the way each of them is told from the next
    hook = smooth(.125, .20, x) * smooth(.60, .34, x + .10 * mot) * smooth(.035, .075, c) * smooth(.40, .20, c + .22 * np.maximum(0, x - .2)); inner = smooth(.115, .155, x) * smooth(.29, .20, x) * smooth(.62, .34, c) * smooth(.04, .10, c)
    top = mix(NIGHT, INK, np.clip(.35 + .6 * mot + .4 * smooth(.6, 1, x), 0, 1)); top = mix(top, GHOST, np.clip(np.maximum(hook, inner * .75) * (.86 + .25 * mot), 0, .9)); top = mix(top, SMOKE, .55 * smooth(.93, 1, x)); top = mix(top, GHOST, .22 * smooth(.88, 1, c) * smooth(.15, .3, x))
    low = mix(WHITE, SMOKE, np.clip(smooth(.72, 1.0, c) * smooth(.22, .5, x) * .95 + smooth(.80, 1, x) * .7 + .10 * mot, 0, 1)); low = mix(low, INK, .8 * smooth(.08, .0, c) * smooth(.15, .11, x)); low = mix(low, INK, .55 * smooth(.42, .62, vnoise(p * [6.5, 0, 6.5] + 3, 8)) * smooth(-.25, -.5, Z) * smooth(.62, .4, X))
    col = np.where((s > 1e-6)[:, None], top, np.where((s < -1e-6)[:, None], low, mix(top, low, .35))); lips = (c < .001) & (x < .135); col[lips] = INK * .5
    P.add(Geo(p, lattice(len(V), k, True), n, np.clip(col, 0, 1), "hide", np.stack([np.clip((.64 - Z) / 1.55, 0, 1), x], 1)))
    # the two paddles that steer food in: rolled a little, held apart
    f = np.array([[.262, .01, .615], [.300, .0, .455]]); T = np.array([.225, -.085, .985]); cl = lambda v, c, sd, p: np.where((sd > 0)[:, None], mix(NIGHT, INK, v), mix(WHITE, SMOKE, .15 + .6 * v))
    P.add(pair(fin(bow(f[0], f[0] + [.00, .015, .17], T + [-.045, .045, -.03], T), bow(f[1], f[1] + [.085, -.02, .20], T + [.075, -.05, -.10], T), lambda v: .034 * np.clip(1 - v, 0, 1) ** .5 + .004, (.86, .5, 0), [0, .22, .44, .64, .82, .94, 1], 8, cl, lambda v, c, p: np.stack([np.zeros(len(v)), np.full(len(v), .11)], 1), m="hide")))
    for sx in (1, -1):
        P.add(dome((sx * .345, .018, .47), (sx, .1, .25), .042, INK * 1.2, 7, 2, .55, "hide", (.08, .16)), dome((sx * .364, .018, .476), (sx, .1, .25), .022, lin("#070b0f"), 6, 2, .7, "hide", (.08, .17)))
    # gills: five slits a side, on the white
    for i in range(5):
        z = .245 - .098 * i; x0, x1 = .085 + .012 * i, .285 - .022 * i; e = np.linspace(0, 1, 4); X_ = x0 + (x1 - x0) * e; Z_ = z + .035 * np.sin(e * 2.4); w_ = .0105 * np.array([.4, 1, 1, .4])
        q0 = np.stack([X_, Z_ + w_], 1); q1 = np.stack([X_, Z_ - w_], 1)

        def on(Q):
            cc = np.clip((lead(Q[:, 0] / SPAN) - Q[:, 1]) / (lead(Q[:, 0] / SPAN) - trail(Q[:, 0] / SPAN)), 0, 1); return F(Q[:, 0] / SPAN, 1 - np.arccos(2 * cc - 1) / TAU) - [0, .0035, 0]
        g = np.stack([on(q0), on(q1)], 1); P.add(pair(sheet_out(g, np.tile(INK, (8, 1)), "hide", np.stack([np.full(8, .35), np.repeat(X_ / SPAN, 2)], 1), (0, -1, 0))))
    # a whip, and a fin too small to do anything
    path = np.array([[0, .02, -.80], [0, .02, -.98], [0, .012, -1.25], [0, .0, -1.6], [0, -.01, -2.0], [0, -.01, -2.42]]); g = K.sweep(path, K.tube_profile(.03, 5), np.array([NIGHT, INK, INK, INK, INK, INK]), "hide", [1.25, .85, .55, .38, .24, .08]); g.w = np.stack([np.clip((.64 - g.p[:, 2]) / 1.55, 0, 1), g.p[:, 2] * 0], 1); P.add(g)
    f, r = np.array([0, .03, -.72]), np.array([0, .035, -.90]); t = np.array([0, .165, -.935]); P.add(fin(bow(f, f + [0, .06, -.08], t + [0, .0, .04], t), bow(r, r + [0, .05, .02], t), lambda v: .014 * (1 - v) ** .6 + .002, (1, 0, 0), [0, .4, .75, 1], 6, lambda v, c, sd, p: np.broadcast_to(INK, (len(v), 3)), lambda v, c, p: np.stack([np.full(len(v), .93), v * 0], 1), m="hide"))
    return K.bake(P, far=.4, strength=.5, rays=36, soft=(), cull=False)


# ======================================================================
# birds
# ======================================================================

def feather_lines(v, c, k, deep=.12):
    """The faint combing of a wing: lines that run from the bone to the edge behind."""
    return 1 - deep * smooth(.25, .8, c) * (.5 + .5 * np.sin(v * k * TAU)) ** 3


def frigatebird():
    """All wing and no weight: 2.2 m across, a kilo and a half. A male, with a hint of the red balloon."""
    P = Piece(); L = .86
    BLACK, SHEEN, BROWN, RED, BILL = lin("#1d232b"), lin("#2c4a52"), lin("#7a6450"), lin("#d8351f"), lin("#b9c0bd")
    b = Body(L, .53, wide=[(0, .006), (.06, .0085), (.115, .0125), (.15, .034), (.19, .041), (.24, .037), (.30, .045), (.38, .066), (.48, .073), (.60, .060), (.72, .040), (.85, .024), (1, .010)], high=[(0, .005), (.03, .009), (.115, .014), (.15, .030), (.19, .039), (.24, .036), (.32, .043), (.44, .055), (.58, .048), (.72, .034), (.86, .02), (1, .007)],
             deep=[(0, .013), (.025, .010), (.10, .0105), (.14, .021), (.19, .034), (.24, .040), (.32, .054), (.44, .066), (.58, .056), (.72, .036), (.86, .02), (1, .007)], line=[(0, -.021), (.03, -.012), (.12, -.006), (.2, .004), (.3, .003), (.5, 0), (1, .004)], full=[(0, 2), (1, 2)], nose=.012, tail=.02, soft=.010)

    def coat(s, a, p, n):
        u = np.cos(a); c = mix(BLACK, SHEEN, .55 * smooth(.2, .9, u) * smooth(.2, .35, s) * smooth(.8, .6, s)); c = mix(c, BILL, smooth(.135, .118, s)); c = mix(c, BILL * .45, .7 * smooth(.02, .0, s)); return mix(c, RED, smooth(-.05, -.45, u) * smooth(.128, .15, s) * smooth(.30, .22, s))
    P.add(b.skin([.004, .02, .05, .09, .122, .14, .16, .19, .225, .27, .33, .40, .48, .57, .67, .78, .90, .985], around(10), coat, "feather"))
    for sx in (1, -1):
        s, a = np.array([.176]), np.array([1.35 * sx]); at = b(s, a)[0]; n = b.facing(s, a)[0]; P.add(dome(at - n * .001, n, .0085, lin("#06080a"), 6, 2, .7, "feather", (.176, 0)))
    # forward to the wrist, then one long sweep back
    lead = thread((.035, .018, .135), (.16, .022, .190), (.30, .022, .248), (.405, .02, .258), (.52, .017, .205), (.70, .012, .078), (.90, .005, -.085), (1.10, -.004, -.262), soft=.022); trail = thread((.035, .010, -.125), (.15, .016, -.075), (.27, .018, -.012), (.38, .017, .018), (.52, .014, -.022), (.70, .010, -.098), (.90, .004, -.180), (1.10, -.004, -.262), soft=.03)

    def wing(v, c, sd, p):
        k = mix(BLACK, SHEEN, .35 * smooth(.5, .1, c)); k = np.where((sd > 0)[:, None], mix(k, BROWN, .85 * smooth(.16, .28, c) * smooth(.62, .46, c) * smooth(.03, .10, v) * smooth(.52, .36, v)), mix(k, BROWN * .8, .10)); return k * feather_lines(v, c, 15, .28)[:, None]
    P.add(pair(fin(lead, trail, lambda v: .0145 * np.clip(1 - v, 0, 1) ** .7 + .0016, (0, 1, 0), [0, .07, .14, .21, .28, .34, .40, .47, .55, .63, .71, .79, .87, .94, 1], 6, wing, lambda v, c, p: np.stack([b.s(p[:, 2]), np.clip((p[:, 0] - .035) / 1.065, 0, 1)], 1), m="feather")))
    # the scissors
    f = np.array([[.022, .004, -.20], [.004, .004, -.245]]); t = np.array([.098, -.002, -.625]); P.add(pair(fin(bow(f[0], f[0] + [.045, 0, -.08], t + [.012, 0, .14], t), bow(f[1], f[1] + [.014, 0, -.10], t + [-.022, 0, .12], t), lambda v: .006 * np.clip(1 - v, 0, 1) ** .6 + .0012, (0, 1, 0), [0, .2, .4, .6, .8, .93, 1], 6, lambda v, c, sd, p: np.broadcast_to(BLACK * 1.1, (len(v), 3)), lambda v, c, p: np.stack([np.clip(b.s(p[:, 2]), 0, 1), v * 0], 1), m="feather")))
    return K.bake(P, far=.12, strength=.4, rays=28, soft=(), cull=False)


def tern():
    """A white tern: 78 cm of paper, with two black eyes."""
    P = Piece(); L = .31
    # The whitest feather gives back three quarters of the light. Painted whiter than that it is a hole in the picture at noon.
    SNOW, SHADE, INK, BLUE = lin("#fdfbf4") * .74, lin("#c3d3de") * .62, lin("#12161c"), lin("#3f6d9e")
    b = Body(L, .52, wide=[(0, .006), (.10, .014), (.145, .030), (.175, .066), (.23, .083), (.29, .076), (.36, .078), (.45, .098), (.55, .099), (.66, .078), (.78, .050), (.9, .028), (1, .014)], high=[(0, .006), (.08, .014), (.14, .026), (.175, .060), (.23, .081), (.29, .073), (.38, .068), (.5, .073), (.62, .062), (.76, .042), (.9, .022), (1, .010)],
             deep=[(0, .005), (.08, .012), (.14, .022), (.18, .045), (.23, .064), (.30, .072), (.40, .092), (.5, .096), (.62, .078), (.76, .050), (.9, .024), (1, .010)], line=[(0, .010), (.14, .012), (.23, .018), (.34, .010), (.5, 0), (1, .012)], full=[(0, 2), (1, 2)], nose=.012, tail=.02, soft=.012)

    def coat(s, a, p, n):
        c = mix(SNOW, SHADE, .75 * smooth(.45, -.8, np.cos(a)) + .18 * smooth(.55, .95, s)); c = mix(c, BLUE, smooth(.165, .140, s)); return mix(c, INK, smooth(.115, .075, s))
    P.add(b.skin([.005, .04, .09, .135, .158, .185, .22, .26, .31, .38, .46, .55, .65, .76, .88, .98], around(10), coat, "feather"))
    for sx in (1, -1):
        s, a = np.array([.212]), np.array([1.33 * sx]); at = b(s, a)[0]; n = b.facing(s, a)[0]; P.add(dome(at - n * .0008, n, .0066, INK * .6, 8, 2, .6, "feather", (.212, 0)))
    lead = thread((.018, .008, .052), (.075, .010, .078), (.135, .011, .096), (.185, .010, .088), (.25, .008, .052), (.32, .004, -.010), (.39, -.001, -.088), soft=.022); trail = thread((.018, .004, -.052), (.075, .007, -.046), (.135, .008, -.030), (.19, .008, -.030), (.25, .006, -.042), (.32, .003, -.066), (.39, -.001, -.088), soft=.03)
    P.add(pair(fin(lead, trail, lambda v: .0062 * np.clip(1 - v, 0, 1) ** .7 + .0008, (0, 1, 0), [0, .09, .18, .27, .36, .45, .54, .64, .74, .84, .93, 1], 6, lambda v, c, sd, p: mix(SNOW, SHADE * (.94 - .16 * smooth(.45, 1, v))[:, None], np.clip(.80 * (1 - feather_lines(v, c, 13, .9)) + .30 * (sd < 0) + .55 * smooth(.38, .75, v) * smooth(.05, .30, c) + .25 * smooth(.55, 1, c), 0, 1)), lambda v, c, p: np.stack([b.s(p[:, 2]), np.clip((p[:, 0] - .018) / .372, 0, 1)], 1), m="feather")))
    f = np.array([[.012, .004, -.095], [.0015, .004, -.125]]); t = np.array([.040, .004, -.198]); P.add(pair(fin(bow(f[0], f[0] + [.018, 0, -.03], t + [.004, 0, .03], t), bow(f[1], f[1] + [.010, 0, -.022], t + [-.012, 0, .026], t), lambda v: .0026 * np.clip(1 - v, 0, 1) ** .6 + .0007, (0, 1, 0), [0, .3, .6, .85, 1], 6, lambda v, c, sd, p: mix(SNOW, SHADE, .25 + .3 * v), lambda v, c, p: np.stack([np.clip(b.s(p[:, 2]), 0, 1), v * 0], 1), m="feather")))
    return K.bake(P, far=.05, strength=.35, rays=28, soft=(), cull=False)


# ======================================================================
# fish
# ======================================================================

def fish():
    """One of a school: a fusilier, 26 cm, blue with a lemon back and tail."""
    P = Piece(); L = .225; b = Body(L, .46, wide=[(0, .014), (.06, .040), (.16, .068), (.30, .082), (.45, .080), (.62, .060), (.78, .033), (.9, .017), (1, .011)], high=[(0, .014), (.06, .055), (.16, .098), (.30, .132), (.45, .136), (.62, .105), (.78, .060), (.9, .036), (1, .034)], deep=[(0, .014), (.06, .048), (.16, .090), (.30, .124), (.45, .130), (.62, .102), (.78, .058), (.9, .036), (1, .034)], line=[(0, -.01), (.3, 0), (1, .004)], full=[(0, 2), (1, 1.9)], nose=.05, tail=.01, soft=.018)
    LEMON, SEA, SILVER, ROSE = lin("#ffd23c"), lin("#2f8fd0"), lin("#d8eef2"), lin("#e9c9c4")

    def coat(s, a, p, n):
        u = np.cos(a); c = mix(SILVER, SEA, smooth(-.55, -.10, u)); c = mix(c, SEA * .66, smooth(.35, .8, u) * smooth(.5, .2, s)); c = mix(c, LEMON, smooth(.10, .30, u - .82 + 1.25 * s)); c = mix(c, LEMON, smooth(.80, .93, s)); return mix(c, ROSE, .35 * smooth(-.5, -.8, u))
    P.add(b.skin([.012, .05, .11, .19, .29, .40, .52, .64, .76, .87, .97], around(10), coat, "scale"))
    for sx in (1, -1):
        s, a = np.array([.105]), np.array([1.28 * sx]); at = b(s, a)[0]; n = b.facing(s, a)[0]; P.add(dome(at - n * .001, n, .0092, SILVER, 6, 1, .25, "scale", (.105, 0)), dome(at + n * .0006, n, .0056, lin("#0a0f16"), 6, 1, .4, "scale", (.105, 0)))
    z = b.z; blade = lambda lead, trail, col, th=.0024, V=(0, .35, .7, 1): fin(lead, trail, lambda v: th * (1 - v) ** .6 + .0006, (1, 0, 0), V, 4, lambda v, c, sd, p: np.broadcast_to(col, (len(v), 3)), lambda v, c, p: np.stack([np.clip((b.z(0) - p[:, 2]) / (L * 1.22), 0, 1), v * 0], 1), m="scale")
    for sy, le in ((1, 1.0), (-1, .96)):
        P.add(blade(bow((0, sy * .006, z(.945)), (0, sy * .036, z(.985)), (0, sy * .064 * le, z(1.21))), bow((0, sy * .0002, z(1.02)), (0, sy * .018, z(1.10)), (0, sy * .064 * le, z(1.21))), LEMON, .0018))
    y = b(np.array([.26, .42, .62, .80]), np.zeros(4)); P.add(blade(bow(y[0] - [0, .003, 0], y[0] + [0, .020, -.012], y[1] + [0, .016, -.010]), bow(y[3] - [0, .002, 0], y[2] + [0, .004, 0], y[1] + [0, .016, -.010]), LEMON * .95))
    y = b(np.array([.58, .66, .80]), np.full(3, math.pi)); P.add(blade(bow(y[0] + [0, .003, 0], y[0] - [0, .014, .006], y[1] - [0, .013, .010]), bow(y[2] + [0, .002, 0], y[2] - [0, .002, -.006], y[1] - [0, .013, .010]), SILVER, .002, (0, .5, 1)))
    f = b(np.array([.255, .30]), np.array([1.75, 1.95])); t = f[0] + [.026, -.012, -.040]; P.add(pair(fin(bow(f[0], f[0] + [.016, 0, -.010], t), bow(f[1], f[1] + [.006, -.004, -.010], t), lambda v: .0014 * (1 - v) + .0004, (.55, .8, 0), [0, .5, 1], 4, lambda v, c, sd, p: np.broadcast_to(mix(SILVER, LEMON, .4), (len(v), 3)), lambda v, c, p: np.stack([np.full(len(v), .3), v], 1), m="scale")))
    return P.merged()


def flying_fish():
    """28 cm of blue steel and four wings of wet glass."""
    P = Piece(); L = .25; b = Body(L, .42, wide=[(0, .018), (.05, .040), (.14, .060), (.28, .072), (.45, .070), (.62, .054), (.78, .032), (.9, .017), (1, .010)], high=[(0, .012), (.05, .034), (.14, .056), (.28, .074), (.45, .074), (.62, .060), (.78, .038), (.9, .024), (1, .020)], deep=[(0, .012), (.05, .036), (.14, .060), (.28, .080), (.45, .082), (.62, .066), (.78, .042), (.9, .024), (1, .020)], line=[(0, 0), (1, .004)], full=[(0, 2.2), (.4, 2.4), (1, 2)], nose=.04, tail=.01, soft=.016)
    STEEL, DEEP, SILVER, GLASS = lin("#2b6fb4"), lin("#173f77"), lin("#e6f2f3"), lin("#a5d6e6")

    def coat(s, a, p, n):
        u = np.cos(a); return mix(mix(SILVER, STEEL, smooth(-.12, .22, u)), DEEP, smooth(.4, .9, u))
    P.add(b.skin([.012, .045, .10, .18, .28, .40, .53, .66, .78, .88, .97], around(10), coat, "scale"))
    for sx in (1, -1):
        s, a = np.array([.088]), np.array([1.30 * sx]); at = b(s, a)[0]; n = b.facing(s, a)[0]; P.add(dome(at - n * .001, n, .0100, SILVER, 6, 1, .25, "scale", (.088, 0)), dome(at + n * .0006, n, .0064, lin("#0a0f16"), 6, 1, .4, "scale", (.088, 0)))
    z = b.z; ray = lambda v, c: .5 + .5 * np.cos(c * TAU * 3)
    # wings: ribs of blue, panes between them that let the light through
    lead = thread((.012, .006, z(.215)), (.060, .010, z(.20)), (.110, .013, z(.27)), (.150, .014, z(.40)), (.166, .014, z(.52)), soft=.03); trail = thread((.012, .004, z(.30)), (.045, .007, z(.44)), (.085, .010, z(.56)), (.125, .012, z(.60)), (.166, .014, z(.52)), soft=.03)
    P.add(pair(fin(lead, trail, lambda v: .0014 * (1 - v) + .0005, (0, 1, 0), [0, .16, .32, .5, .68, .85, 1], 8, lambda v, c, sd, p: mix(mix(GLASS, STEEL, .30 + .45 * ray(v, c)), DEEP, .5 * smooth(.12, 0, c)), lambda v, c, p: np.stack([np.full(len(v), .3), np.clip(p[:, 0] / .166, 0, 1)], 1), m="scale")))
    lead = bow((.008, -.004, z(.60)), (.040, -.004, z(.60)), (.058, -.003, z(.74))); trail = bow((.007, -.004, z(.67)), (.022, -.004, z(.78)), (.058, -.003, z(.74))); P.add(pair(fin(lead, trail, lambda v: .0012 * (1 - v) + .0004, (0, 1, 0), [0, .35, .7, 1], 4, lambda v, c, sd, p: mix(GLASS, STEEL, .3 + .3 * v), lambda v, c, p: np.stack([np.full(len(v), .7), np.clip(p[:, 0] / .166, 0, 1)], 1), m="scale")))
    # the tail is a paddle on a stick: the lower half is what it taxies with
    for sy, tip in ((1, (0, .036, z(1.12))), (-1, (0, -.056, z(1.17)))):
        P.add(fin(bow((0, sy * .004, z(.95)), (0, sy * .016, z(1.0)), tip), bow((0, sy * .0005, z(.995)), (0, sy * .008, z(1.05)), tip), lambda v: .0020 * (1 - v) ** .6 + .0005, (1, 0, 0), [0, .35, .7, 1], 4, lambda v, c, sd, p: mix(STEEL, GLASS, .25 + .4 * v), lambda v, c, p: np.stack([np.clip((z(0) - p[:, 2]) / (L * 1.18), 0, 1), v * 0], 1), m="scale"))
    y = b(np.array([.66, .74, .86]), np.zeros(3)); P.add(fin(bow(y[0] - [0, .002, 0], y[0] + [0, .012, -.006], y[1] + [0, .014, -.008]), bow(y[2] - [0, .001, 0], y[2] + [0, .002, .006], y[1] + [0, .014, -.008]), lambda v: .0016 * (1 - v) + .0004, (1, 0, 0), [0, .5, 1], 4, lambda v, c, sd, p: np.broadcast_to(mix(STEEL, GLASS, .3), (len(v), 3)), lambda v, c, p: np.stack([b.s(p[:, 2]), v * 0], 1), m="scale"))
    return P.merged()


# ======================================================================
# the file
# ======================================================================

SURFACE = {
    # name: roughness, metallic, both sides, extra
    "skin": (0.34, 0.0, False, {}),
    "shell": (0.5, 0.0, False, {}),
    "hide": (0.55, 0.0, False, {}),
    "feather": (0.8, 0.0, False, {}),
    "scale": (0.3, 0.0, False, {}),
}
def painter(piece, rays=30):
    """Put the triangles in the order a painter would: what is under something else first, then belly before back.
    creatures.ts draws what is under water without a depth to sort it by (the sea has already filled that in), from this order as it is."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    H = K.hemisphere(rays); bary = np.array([(1 / 3, 1 / 3, 1 / 3), (.7, .15, .15), (.15, .7, .15), (.15, .15, .7)])
    for q in piece.g:
        tree = BVHTree.FromPolygons(q.p.tolist(), q.t.tolist(), all_triangles=True); P = q.p[q.t]; f = unit(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])); ref = np.where(np.abs(f[:, 1:2]) < .9, [[0., 1, 0]], [[1., 0, 0]]); a = unit(np.cross(ref, f)); b = np.cross(f, a)
        eps = 2e-4 * np.ptp(q.p[:, 2]); out = np.zeros(len(P))
        for i in range(len(P)):
            o = [Vector(x) for x in bary @ P[i] + f[i] * eps]; D = [Vector(d) for d in H[:, :1] * a[i] + H[:, 1:2] * b[i] + H[:, 2:] * f[i]]
            out[i] = np.mean([tree.ray_cast(x, d)[3] is None for x in o for d in D])
        q.t = q.t[np.lexsort((P[:, :, 1].mean(1), out > .1))]; print(f"  {len(P)} triangles, {int((out <= .1).sum())} of them under others")
    return piece


PIECES = [("dolphin", dolphin), ("turtle", turtle), ("whale", whale), ("manta", manta), ("frigatebird", frigatebird), ("tern", tern), ("fish", fish), ("flying_fish", flying_fish)]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]; out = args[0] if args else K.PUBLIC; only = set(args[1:])
    os.makedirs(out, exist_ok=True)
    K.write_glb(os.path.join(out, "creatures.v1.glb"), {n: painter(f()) for n, f in PIECES if not only or n in only}, SURFACE, True, set(SURFACE), "dyning creatures")


if __name__ == "__main__":
    main()
