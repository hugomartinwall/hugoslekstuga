"""
Surferdude: Saltvik, the lower town. The beach steps, the promenade Kajen,
Storgatan and the square, the board shop Braedgaarden, the bar, and the
shack on the beach that is his.

    python scripts/dyning/blender/town_low.py [OUT_DIR]

Three levels: Kajen at 2.75 m, Storgatan at 4.65, and at 9.65 the edge of
the street above, which is town_high.py's from z = -110 on. The slope
between Kajen and Storgatan is hidden under a terrace with a wall in front
(z -77); the one behind the houses on Storgatan's north side is held by a
wall at z -109.6, and those houses' roofs lie level with the street on top
of it: from up there one just walks out on them.

What he touches is told apart from what is seen: blocks, slabs and prisms
with clean edges under the tiles, the boards and the flowers.
"""
from kit import *



class Town(District):
    """Thin things (beams, rails, ropes) need no more corners than they have to carry their light; walls and floors do, but not so many."""
    def add(self, what, layer, tint=None, *, longest=None, **k):
        if longest is None:
            longest = 2.2
            if isinstance(what, Geo) and len(what.p) > 3 and np.linalg.eigvalsh(np.cov(np.asarray(what.p, float).T))[1] < 0.03:
                longest = 5.2
            elif isinstance(what, (list, tuple)):
                for g in what:
                    self.add(g, layer, tint, **k)
                return self
        return super().add(what, layer, tint, longest=longest, **k)


d = Town("town_low", 23); d.inward = 0.05; d.glare = 2.6
H = Hand(2301)
Y1, YD, Y2, Y3 = 2.75, 2.82, 4.65, 9.65          # Kajen, its boardwalk, Storgatan, the street above
NZ0, NZ1 = -109.6, -102.0                        # the north row: its backs, its fronts
SZ0, SZ1 = -93.0, -84.0                          # the south row: its fronts (they look north), its backs
TERR, SEA = -77.0, -52.4                         # the terrace's edge over Kajen; the sea wall

CHALK, BONE, OCHRE, SAND_, CORALW, ROSEW = "#f4ecdc", "#ece0c8", "#e3b264", "#e6cfa2", "#e08d6d", "#e8b8a4"
SEAW, MINT, FADED, SKYW, TERRA = "#93bfa4", "#b9d2bd", "#a5bfd0", "#c3d6de", "#c9704e"
TEAL_, MUSTARD, WHITE_, FALU, BLUE_, NAVY, GREEN_ = "#2f8a84", "#d99f36", "#f6f1e4", "#98402f", "#4d86ad", "#2f4f6b", "#5d8a5a"
OAK, TAR, WORN, STONE, CONC, IRON_ = "#b08a5e", "#55443a", "#cbb491", "#d9cfbd", "#d2cdc2", "#3c3a38"


# ======================================================================
# walls
# ======================================================================

def side(a, b):
    """A wall's length, the way along it and the way out of it (x, z). Out is to the right hand of one who walks from a to b with the sea on his right."""
    a, b = np.asarray(a, float), np.asarray(b, float); L = float(np.linalg.norm(b - a)); u = (b - a) / L
    return a, b, L, u, np.array([-u[1], u[0]])


def cuts(xs, most):
    """The numbers, sorted, with more between them where the way is long."""
    xs = sorted(set(round(float(x), 4) for x in xs)); out = [xs[0]]
    for x in xs[1:]:
        k = max(1, math.ceil((x - out[-1]) / most - 1e-6)); a = out[-1]; out += [a + (x - a) * i / k for i in range(1, k + 1)]
    return np.array(out)


def aged(p, tint, foot, seed=0, damp=0.5, blotch=0.09):
    """Limewash as it is after some winters: darker and greener near the ground, washed out higher up."""
    c = np.broadcast_to(colour(tint), (len(p), 3)).copy(); n = fbm(p * 0.45, 3, seed) * blotch + fbm(p * 1.7, 2, seed + 5) * blotch * 0.5
    c = c * (1 + n)[:, None]
    k = damp * smooth(0.75, 0.05, p[:, 1] - foot + 0.25 * fbm(p * 1.3, 2, seed + 9))
    return np.clip(c * (1 - k[:, None] * np.array([0.30, 0.31, 0.38])), 0, 1)


def wall(a, b, y0, y1, holes=(), layer="plaster", tint=CHALK, thick=0.32, inside=None, foot=None, damp=0.5, reveal=None, most=1.5, inlayer=None, both_ends=False, more=((), ())):
    """
    A wall from a to b (x, z), its outside to the right. `more`: lines of corners besides (metres along it, heights), so that the dark under a frame stays there. holes: (from, to, low, high[, rise of its arch]), metres along the wall and heights in the world.
    `inside`: the tint of its other face, if anybody gets to see it.
    """
    a, b, L, u, o = side(a, b); foot = y0 if foot is None else foot; seed = int(abs(a[0] * 7 + a[1] * 13 + b[0])) % 997
    X = cuts([0, L] + [q for h in holes for q in h[:2]] + [q for q in more[0] if 0.05 < q < L - 0.05], most); Y = cuts([y0, y1] + ([foot + 0.45] if y0 < foot + 0.45 < y1 else []) + [q for h in holes for q in h[2:4]] + [q for q in more[1] if y0 + 0.05 < q < y1 - 0.05], most)
    at = lambda s, y, q: np.stack([a[0] + u[0] * s - o[0] * q, y, a[1] + u[1] * s - o[1] * q], -1)
    S, V = np.meshgrid(X, Y); ids = np.arange(S.size).reshape(S.shape); cs, cy = (X[1:] + X[:-1]) / 2, (Y[1:] + Y[:-1]) / 2; ok = np.ones((len(cy), len(cs)), bool)
    for h in holes:
        ok &= ~((cs[None] > h[0]) & (cs[None] < h[1]) & (cy[:, None] > h[2]) & (cy[:, None] < h[3]))
    j, i = np.nonzero(ok); A, B, C, D = ids[j, i], ids[j, i + 1], ids[j + 1, i + 1], ids[j + 1, i]; T = np.concatenate([np.stack([A, B, C], 1), np.stack([A, C, D], 1)]); used, inv = np.unique(T, return_inverse=True); T = inv.reshape(-1, 3)
    o3 = np.array([o[0], 0, o[1]])
    for q, n, t, on, lay in ((0.0, o3, tint, True, layer), (thick, -o3, inside, inside is not None, inlayer or layer)):
        if on:
            P = at(S.ravel()[used], V.ravel()[used], np.full(len(used), q)); d.add(Geo(P, T, n, aged(P, t, foot, seed, damp)), lay)
    for h in holes:
        s0, s1, h0, h1 = h[:4]; r = h[4] if len(h) > 4 else 0.0; rt = reveal or tint; top = h1 - r; q = [0.0, thick]
        us = lambda s, y0_, y1_, n: Geo([at(s, y0_, q[0]), at(s, y0_, q[1]), at(s, y1_, q[1]), at(s, y1_, q[0])], [(0, 1, 2), (0, 2, 3)], n, colour(rt) * 0.97)
        u3 = np.array([u[0], 0, u[1]]); parts = [us(s0, h0, top, u3), us(s1, h0, top, -u3)]
        if h0 > y0 + 0.02:
            parts.append(Geo([at(s0, h0, 0), at(s1, h0, 0), at(s1, h0, thick), at(s0, h0, thick)], [(0, 1, 2), (0, 2, 3)], (0, 1, 0), colour(rt) * 0.97))
        if r:
            k = 12; e = np.linspace(0, math.pi, k + 1); m, w = (s0 + s1) / 2, (s1 - s0) / 2; cx, cyy = m - np.cos(e) * w, top + np.sin(e) * r
            n = -unit(np.stack([-np.cos(e) / w, np.sin(e) / r], 1)); N = u3[None] * n[:, :1] + np.array([[0.0, 1, 0]]) * n[:, 1:]
            P = np.concatenate([at(cx, cyy, 0.0 * cx), at(cx, cyy, thick + 0 * cx)]); i = np.arange(k); parts.append(Geo(P, np.concatenate([np.stack([i, i + 1, i + k + 2], 1), np.stack([i, i + k + 2, i + k + 1], 1)]), np.concatenate([N, N]), colour(rt) * 0.95))
            for q_, n_, t_ in ((0.0, o3, tint), (thick, -o3, inside)):
                if t_ is not None:
                    P = np.concatenate([at(cx, cyy, q_ + 0 * cx), at(cx, h1 + 0 * cx, q_ + 0 * cx)]); d.add(Geo(P, np.concatenate([np.stack([i, i + 1, i + k + 2], 1), np.stack([i, i + k + 2, i + k + 1], 1)]), n_, aged(P, t_, foot, seed, damp)), layer)
        else:
            parts.append(Geo([at(s0, h1, 0), at(s1, h1, 0), at(s1, h1, thick), at(s0, h1, thick)], [(0, 1, 2), (0, 2, 3)], (0, -1, 0), colour(rt) * 0.9))
        d.add(parts, layer, small=False)
    return lambda s, y, q=0.0: tuple(float(v) for v in at(s, y, -q))      # a place on it, q metres out from it


def box(x0, x1, y0, y1, z0, z1, layer, tint, ch=0.02, **k):
    """A block with its edges off, seen; solid if told."""
    return d.add(slab(x0, x1, y0, y1, z0, z1, (1, 1, 1), ch), layer, tint, **k)


def floor(x0, x1, z0, z1, y, layer, tint, cell=1.5, vary=0.08, seed=0, thick=0.4, hard=True, along=None, edge=False, holes=()):
    """A paved surface: seen from above, each metre a little different; under it a block with a flat top."""
    X, Z = cuts([x0, x1] + [q for h in holes for q in h[:2]], cell), cuts([z0, z1] + [q for h in holes for q in h[2:]], cell); S, V = np.meshgrid(X, Z); P = np.stack([S.ravel(), np.full(S.size, y), V.ravel()], 1); n = len(X); j, i = np.meshgrid(np.arange(len(Z) - 1), np.arange(n - 1), indexing="ij"); a = (j * n + i).ravel()
    cx, cz = (X[i] + X[i + 1]).ravel() / 2, (Z[j] + Z[j + 1]).ravel() / 2; ok = np.ones(len(a), bool)
    for h in holes:
        ok &= ~((cx > h[0]) & (cx < h[1]) & (cz > h[2]) & (cz < h[3]))
    a = a[ok]; T = np.concatenate([np.stack([a, a + n, a + n + 1], 1), np.stack([a, a + n + 1, a + 1], 1)])
    c = colour(tint) * (1 + vary * fbm(P * [0.35, 1, 0.35], 3, seed)[:, None] + vary * 0.6 * fbm(P * 1.3, 2, seed + 3)[:, None])
    d.add(Geo(P, T, (0, 1, 0), np.clip(c, 0, 1)), layer, along=along, small=False)
    if hard:
        if holes:
            for h in holes:   # one hole is enough for what is built here: four blocks round it
                fab = LAYERS[layer][1]; d.block(x0, h[0], y - thick, y, z0, z1, fab); d.block(h[1], x1, y - thick, y, z0, z1, fab); d.block(h[0], h[1], y - thick, y, z0, h[2], fab); d.block(h[0], h[1], y - thick, y, h[3], z1, fab)
        else:
            d.block(x0, x1, y - thick, y, z0, z1, LAYERS[layer][1])
    if edge:
        box(x0, x1, y - thick, y - 0.002, z0, z1, layer, tint, 0.015)


def coping(a, b, y, wide=0.42, high=0.12, layer="flag", tint=STONE, piece=1.2, hard=False):
    """Slabs laid end to end on top of a wall, none quite level with the next."""
    a, b = np.asarray(a, float), np.asarray(b, float); L = np.linalg.norm(b - a); n = max(1, round(L / piece)); u = (b - a) / L
    for i in range(n):
        p, q = a + u * (L * i / n + 0.006), a + u * (L * (i + 1) / n - 0.006); e = H.g(0.004); d.add(beam((p[0], y + high / 2 + e, p[1]), (q[0], y + high / 2 + e, q[1]), wide, high, H.tone(colour(tint), 0.07), ch=0.022, cap=(i == 0, i == n - 1)), layer, small=False)
    if hard:
        hard_beam(a, b, y, y + high, wide, LAYERS[layer][1])


def hard_beam(a, b, y0, y1, wide, fabric="stone", hold=0):
    """An unseen block that runs from a to b (x, z)."""
    a, b, L, u, o = side(a, b); w = wide / 2
    P = [(q[0] + o[0] * s, y, q[1] + o[1] * s) for y in (y0, y1) for q in (a, b) for s in (-w, w)]
    d.solid(Geo(P, [(0, 1, 3), (0, 3, 2), (4, 7, 5), (4, 6, 7), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)], np.array([(q - np.mean(P, 0)) for q in np.array(P)]), (1, 1, 1)), fabric, hold)


def parapet(a, b, y, high=0.55, wide=0.4, tint=CHALK, layer="plaster", cop=True, foot=None):
    """A low wall one can sit on, stand on and run along."""
    A, B, L, u, o = side(a, b); w = wide / 2; f = y - 0.05 if foot is None else foot
    wall(A + o * w, B + o * w, f, y + high, layer=layer, tint=tint, foot=y); wall(B - o * w, A - o * w, f, y + high, layer=layer, tint=tint, foot=y)
    for q, n in ((A, -u), (B, u)):
        P = [(q[0] + o[0] * s, yy, q[1] + o[1] * s) for yy in (f, y + high) for s in (-w, w)]; d.add(Geo(P, [(0, 1, 3), (0, 3, 2)], (n[0], 0, n[1]), colour(tint)), layer)
    if cop:
        coping(A, B, y + high, wide + 0.1, 0.1)
    hard_beam(A, B, f, y + high + (0.1 if cop else 0), wide + (0.1 if cop else 0), "stone")


# ======================================================================
# roofs
# ======================================================================
TILES = ("#ffffff", "#f3dccb", "#e9d2c4")


def pitch(at, out, t0, t1, r0, r1, ridge, k, sgn, layer, tint, pitch_=0.25, amp=0.03, thick=0.12, rows=2, under="planks", undertint=OAK, clip=None, seed=0, most_t=None):
    """
    One slope of a roof, waves and all. at(t, y, r): the world's place for t along the ridge and r across it. It runs from r0 to r1 (metres from the ridge, to the side sgn),
    falling k for every metre. clip(t): how near the ridge this column begins (a hip), m.
    """
    n3 = unit(np.array(out) * sgn * k + np.array([0.0, 1, 0]))
    w = pitch_ / (4 if amp > 0.02 else 2) if amp else (most_t or 1.4)   # a tile's wave wants four points, that of tin two
    m0, m1 = math.ceil(t0 / w - 1e-6), math.floor(t1 / w + 1e-6); T = np.unique(np.round(np.concatenate([[t0], np.arange(m0, m1 + 1) * w, [t1]]), 4))
    a = r0 * np.ones(len(T)) if clip is None else np.clip(np.array([clip(t) for t in T]), r0, r1); v = np.linspace(0, 1, rows + 1); R = a[:, None] + (r1 - a)[:, None] * v[None]
    lift = amp * np.cos(T / pitch_ * TAU)[:, None] if amp else 0.0
    base = np.stack([at(t, ridge - k * R[i], sgn * R[i]) for i, t in enumerate(T)]); top = base + n3 * (thick + np.broadcast_to(lift, R.shape))[..., None]
    P = top.reshape(-1, 3); c = colour(tint) * (1 + 0.10 * fbm(P * 0.6, 3, seed)[:, None] + 0.07 * fbm(P * 3.1, 2, seed + 4)[:, None]); c = c * (1 - 0.18 * smooth(0.75, 1.0, np.broadcast_to(v[None], R.shape)).reshape(-1, 1))
    g = sheet(top, np.clip(c, 0, 1).reshape(top.shape)); up = g.n[:, 1].mean() < 0
    if up:
        g.n = -g.n
    g.wind_up(); way = unit(np.array(at(0, -k * sgn * 0 - k, sgn)) - np.array(at(0, 0, 0))); d.add(g, layer, along=way, longest=2.6, small=False)
    # the edge one sees from below, and the boards the tiles lie on
    edge = np.stack([top[:, -1], base[:, -1] + n3 * 0.02], 1); e = sheet(edge, colour(tint) * 0.75); f = unit(np.array(out) * sgn + [0, -0.2, 0])
    e.n = np.broadcast_to(f, e.n.shape).copy(); e.wind_up(); d.add(e, layer, along=way, small=False)
    sub = np.unique(np.concatenate([np.arange(0, len(T), max(1, len(T) // max(1, int((t1 - t0) / 1.3)))), [len(T) - 1]])); b = base[sub] ; g = sheet(b, colour(undertint)); g.n = np.broadcast_to(-n3, g.n.shape).copy(); g.whole = False; g.wind_up(); d.add(g, under, along=np.array(at(1, 0, 0)) - np.array(at(0, 0, 0)), small=False)
    return n3


def ends(at, t, ridge, k, half, over, thick, tint, layer="painted", out=1):
    """Barge boards up a gable."""
    for s in (-1, 1):
        R = half + over; a, b = np.array(at(t, ridge + 0.03, 0)), np.array(at(t, ridge - k * R + 0.03, s * R)); d.add(beam(a, b, 0.05, 0.24, H.tone(colour(tint), 0.05), up=(0, 1, 0)), layer, along=b - a, small=False)


def ridge_cap(a, b, layer="rooftile", tint="#ffffff", r=0.14, each=0.40):
    """Half round tiles over the ridge, each a finger over the next."""
    a, b = np.asarray(a, float), np.asarray(b, float); L = np.linalg.norm(b - a); n = max(1, round(L / each)); u = (b - a) / L; e = np.linspace(-0.12, math.pi + 0.12, 7); s = unit(np.cross(u, (0, 1, 0))); v = np.cross(s, u)
    for i in range(n):
        p, q = a + u * (L * i / n - 0.03), a + u * (L * (i + 1) / n); c = H.tone(colour(tint), 0.08)
        ring = lambda o, k: o + s * (np.cos(e) * r * k)[:, None] + v * (np.sin(e) * r * k * 0.8)[:, None]
        g = sheet(np.stack([ring(p, 1.08), ring(q, 0.94)]), c); m = g.p.mean(0) - v * r
        if ((g.p - m) * g.n).sum() < 0:
            g.n = -g.n
        g.wind_up(); d.add(g, layer, along=np.cross(u, v), small=False)


def gable(x0, x1, z0, z1, eave, rise, axis="x", over=0.45, verge=0.28, layer="rooftile", tint="#ffffff", wall_tint=CHALK, wall_layer="plaster", barge=WHITE_, rafters=True, gutter=True, hard=True, pitch_=0.25, amp=0.032, ends_=(True, True), seed=0, hole=None):
    """A roof with two slopes on walls that end at `eave`. axis: which way its ridge runs."""
    alongx = axis == "x"; c = (z0 + z1) / 2 if alongx else (x0 + x1) / 2; half = (z1 - z0) / 2 if alongx else (x1 - x0) / 2; T0, T1 = (x0, x1) if alongx else (z0, z1); k = rise / half; ridge = eave + rise
    at = (lambda t, y, r: np.stack(np.broadcast_arrays(np.asarray(t, float), np.asarray(y, float), c + np.asarray(r, float)), -1)) if alongx else (lambda t, y, r: np.stack(np.broadcast_arrays(c + np.asarray(r, float), np.asarray(y, float), np.asarray(t, float)), -1))
    out = (0, 0, 1) if alongx else (1, 0, 0); v0, v1 = T0 - (verge if ends_[0] else 0), T1 + (verge if ends_[1] else 0)
    for s in (-1, 1):
        pitch(at, out, v0, v1, 0.0, half + over, ridge, k, s, layer, tint, pitch_, amp, seed=seed + (s > 0))
        if rafters:
            n = max(2, round((T1 - T0) / 0.75))
            for t in np.linspace(T0 + 0.1, T1 - 0.1, n):
                a, b = at(t, ridge - k * (half - 0.05) - 0.075, s * (half - 0.05)), at(t, ridge - k * (half + over - 0.05) - 0.075, s * (half + over - 0.05)); d.add(beam(a, b, 0.07, 0.12, H.tone(colour(OAK), 0.12), cap=(False, True)), "timber", along=b - a, small=True)
        if gutter:
            y = ridge - k * (half + over) + 0.02; r = half + over + 0.05; e = np.linspace(math.pi, TAU, 6); L = [at(v0, y, s * r), at(v1, y, s * r)]; prof = np.stack([np.cos(e), np.sin(e)], 1) * 0.065
            d.add(sweep(L, (prof, -unit(prof)), colour("#c9c4b8"), open_=True, cap=(False, False), carry=False), "metal", both=True, small=False)
    ridge_cap(at(v0, ridge + 0.10, 0), at(v1, ridge + 0.10, 0), layer if layer == "rooftile" else "metal", tint if layer == "rooftile" else "#cfcabd")
    for e, (t, on) in enumerate(((T0, ends_[0]), (T1, ends_[1]))):
        if not on:
            continue
        ends(at, (v0, v1)[e], ridge, k, half, over, 0.1, barge)
        s = np.linspace(-half, half, 9); P = np.concatenate([at(t, eave, s), at(t, ridge - k * np.abs(s), s)]); i = np.arange(8); n = np.array(at(1, 0, 0)) - np.array(at(0, 0, 0)); d.add(Geo(P, np.concatenate([np.stack([i, i + 1, i + 10], 1), np.stack([i, i + 10, i + 9], 1)]), n * (1 if e else -1), aged(P, wall_tint, eave - 5)), wall_layer, small=False)
    if hard:
        R = half + over; y = ridge - k * R; h = 0.13; P = np.concatenate([at(np.array([v0, v1]), y + q, r * R) for q in (0.0, h) for r in (-1, 1)] + [at(np.array([v0, v1]), ridge + h, 0)])
        # corners: 0,1 low left; 2,3 low right; 4,5 eave left; 6,7 eave right; 8,9 ridge
        F = [(0, 2, 1), (1, 2, 3), (0, 1, 5), (0, 5, 4), (2, 7, 3), (2, 6, 7), (4, 5, 9), (4, 9, 8), (6, 9, 7), (6, 8, 9), (0, 4, 8), (0, 8, 6), (0, 6, 2), (1, 9, 5), (1, 7, 9), (1, 3, 7)]
        solid_faces(P, F, LAYERS[layer][1])
    return dict(ridge=ridge + 0.13, k=k, half=half, c=c, over=over)


def solid_faces(P, F, fabric, hold=0):
    """A closed shape by its faces: turned so that all look outwards."""
    P = np.asarray(P, float); F = np.asarray(F, int); m = P.mean(0); n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); bad = (n * (P[F].mean(1) - m)).sum(1) < 0; F[bad] = F[bad][:, ::-1]
    g = Geo.__new__(Geo); g.p, g.t = P, F; d.solid(g, fabric, hold)


def hip(x0, x1, z0, z1, eave, rise, over=0.45, layer="rooftile", tint="#ffffff", rafters=True, gutter=True, hard=True, pitch_=0.25, amp=0.032, seed=0, flat=0.0):
    """A roof with four slopes. Its ridge runs along the longer side. flat: half the width of a level place on top."""
    W, D = x1 - x0, z1 - z0; alongx = W >= D; half = min(W, D) / 2; k = rise / half; ridge = eave + rise; cx, cz = (x0 + x1) / 2, (z0 + z1) / 2; hl = max(W, D) / 2; R = half + over
    ax = lambda t, y, r: np.stack(np.broadcast_arrays(cx + np.asarray(t, float), np.asarray(y, float), cz + np.asarray(r, float)), -1)
    az = lambda t, y, r: np.stack(np.broadcast_arrays(cx + np.asarray(r, float), np.asarray(y, float), cz + np.asarray(t, float)), -1)
    L = hl - half                                 # half the ridge
    for s in (-1, 1):
        A, O = (ax, (0, 0, 1)) if alongx else (az, (1, 0, 0)); pitch(A, O, -(hl + over), hl + over, flat, R, ridge, k, s, layer, tint, pitch_, amp, clip=lambda t: max(0.0, abs(t) - L), seed=seed + 2 + (s > 0))
        # the ends: seen from there, the ridge is a point L further off
        B, O2 = (az, (1, 0, 0)) if alongx else (ax, (0, 0, 1)); BB = (lambda t, y, r, B=B: B(t, y, np.asarray(r, float) + np.sign(np.asarray(r, float) + 1e-9 * s) * L)); pitch(BB, O2, -R, R, flat, R, ridge, k, s, layer, tint, pitch_, amp, clip=lambda t: abs(t), seed=seed + 5 + (s > 0))
    y = ridge - k * R; h = 0.13; e = np.array([[-hl - over, -R], [hl + over, -R], [hl + over, R], [-hl - over, R]]); r = np.array([[-L, 0], [L, 0]])
    if not alongx:
        e = e[:, ::-1]; r = r[:, ::-1]
    e3 = lambda yy: np.stack([cx + e[:, 0], np.full(4, yy), cz + e[:, 1]], 1); r3_ = np.stack([cx + r[:, 0], np.full(2, ridge + h), cz + r[:, 1]], 1)
    for i in range(4):
        j = 0 if i in (0, 3) else 1; a, b = e3(y + 0.13)[i], r3_[j] + [0, -0.02, 0]; ridge_cap(b, a, layer, tint, 0.12)
    if L > 0.1:
        ridge_cap(r3_[0] - [0, 0.03, 0], r3_[1] - [0, 0.03, 0], layer, tint)
    if rafters:
        for i in range(4):
            a, b = e3(y)[i], e3(y)[(i + 1) % 4]; m = np.array([cx, y, cz]); inn = np.cross(unit(b - a), (0, 1, 0)); inn = inn if ((m - a) * inn).sum() > 0 else -inn; ln = np.linalg.norm(b - a); n = max(2, round(ln / 0.8))
            for t in np.linspace(over + 0.1, ln - over - 0.1, n):
                p = a + unit(b - a) * t + inn * 0.05 - [0, 0.06, 0]; q = p + inn * (over - 0.02) + [0, k * (over - 0.02), 0]; d.add(beam(p, q, 0.07, 0.12, H.tone(colour(OAK), 0.12), cap=(True, False)), "timber", along=q - p, small=True)
    if gutter:
        a = e3(y + 0.02); g = np.linspace(math.pi, TAU, 6); prof = np.stack([np.cos(g), np.sin(g)], 1) * 0.065
        for i in range(4):
            p, q = a[i], a[(i + 1) % 4]; o = unit(np.cross((0, 1, 0), q - p)); o = o if ((np.array([cx, y, cz]) - p) * o).sum() < 0 else -o; d.add(sweep([p + o * 0.05, q + o * 0.05], (prof, -unit(prof)), colour("#c9c4b8"), open_=True, cap=(False, False), carry=False), "metal", both=True, small=False)
    if hard:
        P = np.concatenate([e3(y), e3(y + h), r3_]); F = [(0, 1, 2), (0, 2, 3)] + [f for i in range(4) for f in ((i, (i + 1) % 4, 4 + (i + 1) % 4), (i, 4 + (i + 1) % 4, 4 + i))] + [(4, 5, 9), (4, 9, 8), (6, 7, 8), (6, 8, 9), (5, 6, 9), (7, 4, 8)]
        solid_faces(P, F, LAYERS[layer][1])
    return dict(ridge=ridge + h, k=k, half=half)


def flat_roof(x0, x1, z0, z1, y, rail=0.45, tint=CHALK, floor_tint="#dcb79c", layer="flag", open_=(), wide=0.28, seed=0, spouts=1):
    """A roof one lives on: paved, a low wall round it, holes in the wall for the rain. open_: the sides without a wall, of 'nsew'."""
    floor(x0, x1, z0, z1, y, layer, floor_tint, seed=seed, hard=False); d.block(x0, x1, y - 0.3, y, z0, z1, "stone"); w = wide / 2
    for q, a, b in (("s", (x0, z1 - w), (x1, z1 - w)), ("e", (x1 - w, z1), (x1 - w, z0)), ("n", (x1, z0 + w), (x0, z0 + w)), ("w", (x0 + w, z0), (x0 + w, z1))):
        if q not in open_:
            A, B, L, u, o = side(a, b); wall(B - o * w, A - o * w, y - 0.02, y + rail, tint=tint, foot=y); coping(a, b, y + rail, wide + 0.08, 0.07, "concrete", "#e6ddcc", 1.6); hard_beam(a, b, y - 0.2, y + rail + 0.07, wide + 0.08, "plaster")
            if q == "s" and spouts:
                for t in np.linspace(0.18, 0.82, spouts + 1) if spouts > 1 else (0.12,):
                    p = np.asarray(a) + (np.asarray(b) - np.asarray(a)) * t; d.add(rope([(p[0], y + 0.06, p[1]), (p[0], y - 0.02, p[1] + 0.5)], 0.06, colour("#c98a68"), 7, cap=(True, True)), "rooftile", small=True)


def chimney(x, z, y0, y1, w=0.7, dp=0.55, layer="brick", tint="#ffffff", pots=2, cap=True):
    box(x - w / 2, x + w / 2, y0, y1, z - dp / 2, z + dp / 2, layer, tint, 0.015); d.block(x - w / 2 - 0.05, x + w / 2 + 0.05, y0, y1 + 0.12, z - dp / 2 - 0.05, z + dp / 2 + 0.05, "stone")
    if cap:
        box(x - w / 2 - 0.07, x + w / 2 + 0.07, y1, y1 + 0.12, z - dp / 2 - 0.07, z + dp / 2 + 0.07, "concrete", CONC, 0.03)
    for i in range(pots):
        d.add(lathe([(0.11, 0), (0.12, 0.05), (0.09, 0.3), (0.11, 0.34), (0.085, 0.34), (0.07, 0.1)], 9, H.tone(colour("#c9714e"), 0.08)).at(x + (i - (pots - 1) / 2) * 0.32, y1 + 0.12, z), "rooftile", None, small=True)


# ======================================================================
# stairs, rails, balconies, cloth
# ======================================================================

def flight(a, b, y0, y1, wide, n=None, tread="flag", tint=STONE, riser="stone_wall", rtint="#ffffff", hard=True, foot=None, nose=0.03):
    """
    Stone steps from (x, z) a up to b, `wide` across. The first step rises at a, the last ends level at b.
    foot: how far down their sides go.
    """
    a, b, L, u, o = side(a, b); n = n or max(1, round((y1 - y0) / 0.17)); h = (y1 - y0) / n; t = L / n; w = wide / 2; foot = y0 - 0.5 if foot is None else foot; u3, o3 = np.array([u[0], 0, u[1]]), np.array([o[0], 0, o[1]])
    for i in range(n):
        y = y0 + h * (i + 1); p, q = a + u * (t * i), a + u * (t * (i + 1) + 0.02); m = p - u * nose
        P = lambda s, yy, r: (s[0] + o[0] * r, yy, s[1] + o[1] * r)
        c = H.tone(colour(tint), 0.06); k = 0.035 if n < 40 else 0.03
        # the tread, worn a little in the middle, its nose rounded off; then the riser under it
        R = np.linspace(-w, w, 4 if wide < 4 else 7); dip = 0.012 * np.cos(R / w * math.pi / 2) if wide < 4 else R * 0
        rows = [[P(m, y - k - 0.02 - dp, r) for r, dp in zip(R, dip)], [P(m + u * 0.004, y - 0.022 - dp, r) for r, dp in zip(R, dip)], [P(m + u * 0.028, y - dp * 0.8, r) for r, dp in zip(R, dip)], [P(q, y, r) for r in R]]
        g = sheet(rows, c)
        if g.n[:, 1].mean() < 0:
            g.n = -g.n
        g.wind_up(); d.add(g, tread, along=u3 if wide < 4 else o3, small=False)
        lo = foot if i == 0 else y - h - 0.03
        d.add(Geo([P(p, lo, -w), P(p, lo, w), P(p, y - 0.05, w), P(p, y - 0.05, -w)], [(0, 1, 2), (0, 2, 3)], -u3, H.tone(colour(rtint), 0.04)), riser, small=False)
        for s in (-1, 1):
            d.add(Geo([P(p, foot, w * s), P(q, foot, w * s), P(q, y - 0.01, w * s), P(p, y - 0.01, w * s)], [(0, 1, 2), (0, 2, 3)], o3 * s, colour(tint) * 0.9), "stone_wall", small=False)
        if hard:
            hard_beam(p, q, max(foot, y - 0.8), y, wide, LAYERS[tread][1])
    return n


def iron_rail(pts, high=1.0, each=0.12, tint=IRON_, knob=True, hard=True, bars=True):
    """An iron railing along points on a floor (x, y, z)."""
    pts = np.asarray(pts, float); c = colour(tint)
    for a, b in zip(pts[:-1], pts[1:]):
        L = np.linalg.norm(b - a); up = np.array([0, high, 0]); d.add([beam(a + up, b + up, 0.045, 0.03, c, ch=0.01), beam(a + [0, 0.09, 0], b + [0, 0.09, 0], 0.03, 0.02, c, ch=0.006)], "metal", small=True)
        n = max(1, round(L / each))
        if bars:
            d.add([rope([a + (b - a) * (i + 0.5) / n + [0, 0.09, 0], a + (b - a) * (i + 0.5) / n + up], 0.009, c, 4) for i in range(n)], "metal", small=True)
        if hard:
            hard_beam(a[[0, 2]], b[[0, 2]], min(a[1], b[1]), max(a[1], b[1]) + high + 0.02, 0.06, "metal")
    for p in pts:
        d.add(beam(p, p + [0, high + 0.03, 0], 0.045, 0.045, c, ch=0.008), "metal", small=True)
        if knob:
            d.add(ball(0.035, c, sides=7, rings=4, at=p + [0, high + 0.06, 0]), "metal", small=True)


def wood_rail(pts, high=0.95, tint=WHITE_, layer="painted", each=1.7, mids=(0.5,), hard=True, thick=0.09):
    pts = np.asarray(pts, float)
    for a, b in zip(pts[:-1], pts[1:]):
        L = np.linalg.norm(b - a); n = max(1, round(L / each)); up = np.array([0, high, 0]); d.add(beam(a + up, b + up, 0.11, 0.045, H.tone(colour(tint), 0.05)), layer, along=b - a, small=False)
        for m in mids:
            d.add(beam(a + up * m, b + up * m, 0.035, 0.08, H.tone(colour(tint), 0.06)), layer, along=b - a, small=True)
        for i in range(n + 1):
            p = a + (b - a) * i / n; d.add(beam(p - [0, 0.1, 0], p + up, thick, thick, H.tone(colour(tint), 0.06)), layer, along=(0, 1, 0), small=True)
        if hard:
            hard_beam(a[[0, 2]], b[[0, 2]], min(a[1], b[1]), max(a[1], b[1]) + high + 0.02, 0.1, "wood")


def balcony(x, y, zf, w=2.4, deep=0.95, face=1, kind="iron", tint=IRON_, slab_tint=STONE):
    """A balcony on a front that looks along z: a slab on two brackets, a railing. He stands on it and hangs from its edge."""
    z0, z1 = sorted((zf, zf + face * deep)); d.add(slab(x - w / 2, x + w / 2, y - 0.14, y, z0 - 0.05, z1, (1, 1, 1), 0.02), "flag", slab_tint, small=False); d.block(x - w / 2, x + w / 2, y - 0.14, y, z0 - 0.05, z1, "stone")
    for s in (-1, 1):
        q = x + s * (w / 2 - 0.22); prof = np.array([(0, -0.75), (0.10, -0.74), (0.16, -0.5), (0.32, -0.3), (0.62, -0.2), (0.8, -0.14), (0, -0.14)]) * [deep / 0.95, 1]; P = [(q + e * 0.06, y + b, zf + face * a) for e in (-1, 1) for a, b in prof]
        k = len(prof); T = [(0, i, i + 1) for i in range(1, k - 1)] + [(k, k + i, k + i + 1) for i in range(1, k - 1)]; n = [(-1, 0, 0)] * k + [(1, 0, 0)] * k; d.add(Geo(P, T, n, colour(slab_tint)), "flag", small=True); sd = sheet([[(q - 0.06, y + b, zf + face * a) for a, b in prof[:-1]], [(q + 0.06, y + b, zf + face * a) for a, b in prof[:-1]]], colour(slab_tint) * 0.9)
        if (sd.n * [0, -1, face * 0.5]).sum() < 0:
            sd.n = -sd.n
        sd.wind_up(); d.add(sd, "flag", small=True)
    e = zf + face * (deep - 0.06); P = [(x - w / 2 + 0.05, y, zf), (x - w / 2 + 0.05, y, e), (x + w / 2 - 0.05, y, e), (x + w / 2 - 0.05, y, zf)]
    (iron_rail(P, 0.95, tint=tint) if kind == "iron" else wood_rail(P, 0.95, tint=tint, mids=(0.25, 0.5, 0.75), each=1.0))


def awning(x0, x1, zf, y, reach=1.5, drop=0.55, cols=("#e26c50", WHITE_), face=1, stripes=None, bounce=True, frame=True, valance=0.2):
    """Striped cloth on iron arms, its front edge in scallops. Taut: it throws one up again."""
    w = x1 - x0; stripes = stripes or max(4, round(w / 0.3)); n = unit(np.array([0, reach, face * drop])); m = 5
    for i in range(stripes):
        c = colour(cols[i % len(cols)]); a, b = x0 + w * i / stripes, x0 + w * (i + 1) / stripes; T = np.linspace(0, 1, 5)
        P = np.array([[(q, y - drop * t - 0.07 * math.sin(math.pi * t), zf + face * reach * t) for t in T] for q in (a, (a + b) / 2, b)]); g = sheet(P, c)
        if g.n[:, 1].mean() < 0:
            g.n = -g.n
        g.wind_up(); d.add(g, "cloth", both=True, sway=np.tile(0.12 * np.sin(np.pi * T), 3), along=(0, -drop, face * reach), small=False)
        s = np.linspace(0, 1, m); xs = a + (b - a) * s; hh = valance * (0.45 + 0.55 * np.sin(np.pi * s) ** 0.6); ze = zf + face * reach
        P = np.stack([np.stack([xs, np.full(m, y - drop), np.full(m, ze)], 1), np.stack([xs, y - drop - hh, np.full(m, ze + face * 0.02)], 1)]); g = sheet(P, c * 0.95); g.n = np.broadcast_to([0, 0, float(face)], g.n.shape).copy(); g.wind_up()
        d.add(g, "cloth", both=True, sway=np.concatenate([np.zeros(m), np.full(m, 0.5)]), small=True)
    if frame:
        for q in (x0 + 0.05, x1 - 0.05):
            d.add([rope([(q, y - drop - 0.03, zf + face * (reach - 0.02)), (q, y - drop - 0.75, zf)], 0.014, colour(IRON_), 5), rope([(q, y - 0.03, zf), (q, y - drop - 0.03, zf + face * (reach - 0.02))], 0.014, colour(IRON_), 5)], "metal", small=True)
        d.add(rope([(x0, y - drop - 0.02, zf + face * (reach - 0.02)), (x1, y - drop - 0.02, zf + face * (reach - 0.02))], 0.018, colour(IRON_), 6, cap=(True, True)), "metal", small=True)
    P = [(q, yy, zz) for q in (x0, x1) for yy, zz in ((y, zf), (y - drop, zf + face * reach), (y - drop - 0.12, zf + face * reach), (y - 0.12, zf))]
    solid_faces(P, [(0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7), (0, 3, 2), (0, 2, 1), (4, 5, 6), (4, 6, 7)], "cloth", BOUNCE if bounce else 0)


def bulbs(a, b, drop=0.5, each=0.7, tint="#ffdf9e", lamps=0, power=0.5, r=0.045):
    """A string of lights between two hooks."""
    a, b = np.asarray(a, float), np.asarray(b, float); L = np.linalg.norm(b - a); k = max(6, int(L / 1.2)); q = sag(a, b, drop, k); d.add(rope(q, 0.012, colour("#2d2b2a"), 4), "rope", small=True); n = max(1, int(L / each)); s = np.linspace(0, 1, k + 1)
    for i in range(n):
        t = (i + 0.5) / n; p = np.array([np.interp(t, s, q[:, j]) for j in range(3)]); d.add(lathe([(0.018, 0.02), (0.02, -0.03)], 4, colour("#2d2b2a")).at(*p), "metal", small=True, cast=False); d.add(ball(r, colour(tint), sides=5, rings=3, at=p - [0, 0.03 + r, 0]), "plaster", glow=1.0, small=True, cast=False)
    for i in range(lamps):
        t = (i + 0.5) / lamps; p = np.array([np.interp(t, s, q[:, j]) for j in range(3)]); d.lamp(p - [0, 0.25, 0], "#ffb766", 0.25, power)


def flags(a, b, drop=0.4, n=None, size=0.3, cols=("#e26c50", MUSTARD, WHITE_, TEAL_, "#7fbcd2")):
    """Little flags on a line."""
    a, b = np.asarray(a, float), np.asarray(b, float); L = np.linalg.norm(b - a); n = n or int(L / 0.42); k = max(6, int(L / 1.2)); path = sag(a, b, drop, k); s = np.linspace(0, 1, k + 1); u = unit(b - a); f = unit(np.cross(u, (0, 1, 0))); d.add(rope(path, 0.012, colour("#d8bd8a"), 4), "rope", small=True)
    for i in range(n):
        t = (i + 0.5) / n; w = size / 2 / L; l, r, m = (np.array([np.interp(q, s, path[:, j]) for j in range(3)]) for q in (t - w, t + w, t)); e = f * H.g(0.05); d.add(Geo([l, r, m + [0, -size * 1.15, 0] + e], [(0, 1, 2)], unit(f + [0, 0.2, 0]), H.tone(colour(cols[i % len(cols)]), 0.06)), "cloth", both=True, sway=np.array([0, 0, 0.8]), small=True)


def washing(a, b, y_drop=0.18, items=None, seed=0):
    """A line with somebody's washing on it."""
    h = Hand(900 + seed); a, b = np.asarray(a, float), np.asarray(b, float); L = np.linalg.norm(b - a); q = sag(a, b, y_drop, 8); s = np.linspace(0, 1, 9); u = unit(b - a); f = unit(np.cross(u, (0, 1, 0))); d.add(rope(q, 0.008, colour("#e8e0cc"), 4), "rope", small=True); at = 0.25
    P = lambda t: np.array([np.interp(t / L, s, q[:, j]) for j in range(3)])
    while at < L - 0.4:
        k = h.pick(["sheet", "shirt", "towel", "shorts", "towel", "shirt"]); w = {"sheet": 1.7, "shirt": 0.62, "towel": 0.62, "shorts": 0.5}[k] * h.u(0.9, 1.1); hh = {"sheet": 1.35, "shirt": 0.7, "towel": 1.0, "shorts": 0.42}[k] * h.u(0.9, 1.1); c = h.tone(colour(h.pick([WHITE_, WHITE_, "#e9dcc0", "#7fb0c4", "#dd7d63", "#e3bb62", "#86b79a", "#c98aa0", "#5a7fa0"])), 0.07)
        if at + w > L - 0.2:
            break
        n, m = (7, 5) if k == "sheet" else (4, 4); ph = h.u(0, 6)
        G = np.array([[P(at + w * i / n) + np.array([0, -hh * j / m, 0]) + f * (0.05 * math.sin(i * 1.7 + ph) * (j / m) + 0.03 * math.sin(j * 1.3 + ph)) for i in range(n + 1)] for j in range(m + 1)]); W = np.repeat(np.linspace(0, 0.7, m + 1), n + 1)
        if k == "shirt":   # sleeves: the upper third is wider
            for j in (1, 2):
                G[j, 0] = G[j, 0] - u * 0.16 + [0, -0.03, 0]; G[j, -1] = G[j, -1] + u * 0.16 + [0, -0.03, 0]
        if k == "shorts":
            G[-1, n // 2] += [0, 0.16, 0]
        cc = c if k != "towel" else np.where((np.arange(m + 1) % 2)[:, None, None], c, mix(c, colour(WHITE_), 0.55)) * np.ones((m + 1, n + 1, 1)); d.add(sheet(G, cc), "cloth", both=True, sway=W, small=True)
        for e in (0.06, w - 0.06):
            d.add(beam(P(at + e) + [0, 0.03, 0], P(at + e) - [0, 0.05, 0], 0.012, 0.02, colour("#c99b5e"), ch=0.003), "timber", small=True)
        at += w + h.u(0.05, 0.3)


# ======================================================================
# letters
# ======================================================================
FONTS = {"serif": "/usr/share/fonts/X11/Type1/c0632bt_.pfb", "italic": "/usr/share/fonts/X11/Type1/c0633bt_.pfb", "sans": "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"}
_faces = {}


def letters(text, size, at, yaw=0.0, tint=WHITE_, face="serif", thick=0.0, layer="painted", spread=1.0, align="CENTER", gloss=0.2, **k):
    """Cut letters, standing out from what they are nailed to. at: the middle of their foot line, on the wall."""
    if face not in _faces:
        try:
            _faces[face] = bpy.data.fonts.load(FONTS[face])
        except RuntimeError:
            _faces[face] = None   # another machine: Blender's own face
    c = bpy.data.curves.new("letters", "FONT"); c.body = text; c.size = size; c.extrude = thick / 2 if thick > 0.02 else 0.0; c.bevel_depth = 0.0; c.resolution_u = 2; c.align_x = align; c.space_character = spread
    if _faces[face]:
        c.font = _faces[face]
    o = bpy.data.objects.new("letters", c); bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.update(); g = from_object(o); bpy.data.objects.remove(o)
    if thick <= 0.02:   # painted on, not cut out: a face and no sides
        up = np.cross(g.p[g.t[:, 1]] - g.p[g.t[:, 0]], g.p[g.t[:, 2]] - g.p[g.t[:, 0]])[:, 2]; g.t[up < 0] = g.t[up < 0][:, ::-1]; g.n = np.broadcast_to([0.0, 0, 1], g.n.shape).copy(); g.p[:, 2] = 0.004
    g.p = g.p + [0, 0, thick / 2]; g.xf(RY(yaw), at); return d.add(g, layer, tint, gloss=gloss, small=True, **k)


def sign(text, at, w, h, yaw=0.0, board=NAVY, tint=WHITE_, size=None, face="serif", frame=None, arms=False, both=False, glow=0.0):
    """A painted board with letters on it. at: its middle, on the wall."""
    M = RY(yaw); at = np.asarray(at, float); g = slab(-w / 2, w / 2, -h / 2, h / 2, 0.0, 0.045, (1, 1, 1), 0.012); d.add(g.xf(M, at), "painted", board, along=M @ np.array([1.0, 0, 0]), small=False)
    if frame:
        for a, b in (((-w / 2, h / 2), (w / 2, h / 2)), ((-w / 2, -h / 2), (w / 2, -h / 2)), ((-w / 2, -h / 2), (-w / 2, h / 2)), ((w / 2, -h / 2), (w / 2, h / 2))):
            d.add(beam((*a, 0.035), (*b, 0.035), 0.05, 0.05, colour(frame), up=(0, 0, 1), ch=0.01).xf(M, at), "painted", small=True)
    s = size or min(h * 0.62, w / max(1, len(text)) * 1.55); letters(text, s, at + M @ np.array([0, -s * 0.34, 0.045]), yaw, tint, face, 0.0, glow=glow)
    if both:
        letters(text, s, at + M @ np.array([0, -s * 0.34, 0.0]), yaw + math.pi, tint, face, 0.0, glow=glow)
    return at


def hanging_sign(text, at, yaw, w=0.9, h=0.5, board=TEAL_, tint=WHITE_, reach=1.15, face="italic"):
    """A sign on an iron arm, square to the wall. yaw: the way the wall looks. at: where the arm leaves it."""
    M = RY(yaw); at = np.asarray(at, float); q = lambda x, y, z: at + M @ np.array([x, y, z], float); d.add([rope([q(0, 0, 0), q(0, 0, reach)], 0.016, colour(IRON_), 6, cap=(True, True)), rope([q(0, -0.45, 0), q(0, -0.22, 0.28), q(0, -0.02, 0.62)], 0.012, colour(IRON_), 5)], "metal", small=True)
    m = reach - w / 2 - 0.05
    for e in (-1, 1):
        d.add(rope([q(0, 0, m + e * w * 0.36), q(0, -0.12, m + e * w * 0.36)], 0.006, colour(IRON_), 4), "metal", small=True)
    sign(text, q(-0.0225, -0.12 - h / 2, m), w, h, yaw + math.pi / 2, board, tint, None, face, None, both=True)


# ======================================================================
# what grows
# ======================================================================

def palm(x, z, y=None, high=7.0, lean=(0.6, 0.2), seed=0, ring=True):
    """A coconut palm that somebody planted in a ring of stone."""
    h = Hand(4000 + seed); y = ground(x, z) if y is None else y; s = np.linspace(0, 1, 9); path = np.stack([x + lean[0] * s ** 1.6, y - 0.4 + (high + 0.4) * s, z + lean[1] * s ** 1.6], 1); r = 0.15 - 0.055 * s; r[0] = 0.24; r[1] = 0.175
    c = colour("#b9a48a"); d.add(sweep(path, tube_profile(1.0, 9), c, scale=r), "bark", along=(0, 1, 0), small=False); d.block(x - 0.15, x + 0.15, y - 0.3, y + high * 0.5, z - 0.15, z + 0.15, "wood", HOLDS); top = path[-1]
    n = 14
    for i in range(n):   # three tiers: the young stand up, the old hang
        a = i / n * TAU + h.g(0.12); tier = (i % 3) / 2; L = h.u(2.7, 3.4); rise = 0.95 - 1.0 * tier + h.g(0.1); u = np.array([math.sin(a), 0, math.cos(a)]); t = np.linspace(0, 1, 7)
        spine = top + u * (L * t * (1 - 0.18 * t))[:, None] + np.array([0, 1.0, 0]) * ((rise * t - 2.1 * t ** 2 * (0.75 + 0.35 * tier)) * L / 2.6)[:, None]
        frond(spine, 1.05 * L / 3.0, mix(colour("#ffffff"), colour("#e9dca0"), h.u(0, 0.5) + 0.4 * (tier == 1)) * h.u(0.85, 1.0), 0.3)
    for i in range(3):   # one or two that are done
        a = i * 2.2 + seed; u = np.array([math.sin(a), 0, math.cos(a)]); t = np.linspace(0, 1, 5); frond(top - [0, 0.1, 0] + u * (0.55 * np.sin(t * 1.6))[:, None] - np.array([0, 1.0, 0]) * (1.9 * t ** 1.3)[:, None], 0.7, colour("#b58a55"), 0.2)
    for i in range(3):
        a = i * 2.1; d.add(ball(0.13, h.tone(colour("#7a8a3f" if i % 2 else "#8a6a3f"), 0.1), sides=6, rings=4, at=top + np.array([math.sin(a) * 0.17, -0.2, math.cos(a) * 0.17]), squash=(1, 1.15, 1)), "bark", small=True)
    if ring:
        g = ground(x, z); R = 0.95; d.add(lathe([(R + 0.16, -0.35), (R + 0.16, 0.36), (R + 0.13, 0.42), (R - 0.10, 0.42), (R - 0.13, 0.38), (R - 0.13, 0.1)], 14, colour(STONE)).at(x, y, z), "stone_wall", small=False); e = np.arange(14) / 14 * TAU; P = np.stack([x + np.sin(e) * (R - 0.1), np.full(14, y + 0.30), z + np.cos(e) * (R - 0.1)], 1); d.add(Geo(np.concatenate([P, [(x, y + 0.36, z)]]), [(i, (i + 1) % 14, 14) for i in range(14)], (0, 1, 0), colour("#8a6d4e")), "forest", small=False)
        drum(x, z, R + 0.14, y - 0.3, y + 0.42)


def drum(x, z, r, y0, y1, fabric="stone", n=10, hold=0):
    """An upright round block, unseen."""
    e = np.arange(n) / n * TAU; P = np.concatenate([np.stack([x + np.sin(e) * r, np.full(n, y), z + np.cos(e) * r], 1) for y in (y0, y1)]); F = [f for i in range(n) for f in ((i, (i + 1) % n, n + (i + 1) % n), (i, n + (i + 1) % n, n + i))] + [(0, i, i + 1) for i in range(1, n - 1)] + [(n, n + i, n + i + 1) for i in range(1, n - 1)]
    solid_faces(P, F, fabric, hold)


def leaves(at, size, n, cols=("#5f8a3a", "#7ba648", "#46702f"), leaf=0.24, flower=None, share=0.3, seed=0, sway=0.35, flat=(1, 1, 1), shell=0.55):
    """A clump of leaves: small bent blades round a middle, each looking outwards. flower: a colour for some of them."""
    h = Hand(7000 + seed); at = np.asarray(at, float); size = np.broadcast_to(np.asarray(size, float), (3,)); P, T, N, C, W = [], [], [], [], []
    for i in range(n):
        v = unit(h.g(1.0, 3) + [0, 0.15, 0]); r = h.u(shell, 1.0); p = at + v * size * r * flat; f = unit(v + h.g(0.45, 3) + [0, 0.35, 0]); a = unit(np.cross(f, h.g(1.0, 3))); b = np.cross(f, a); fl = flower is not None and h.u() < share; L = leaf * h.u(0.7, 1.25) * (0.55 if fl else 1); w = L * (0.8 if fl else 0.42); k = len(P); c = h.tone(colour(flower if not isinstance(flower, (list, tuple)) else h.pick(flower)) if fl else colour(h.pick(cols)), 0.10) * (0.62 + 0.42 * r)
        P += [p - a * L * 0.5, p - b * w * 0.5 + f * 0.02 * L, p + a * L * 0.5 - f * L * 0.12, p + b * w * 0.5 + f * 0.02 * L]; T += [(k, k + 1, k + 2), (k, k + 2, k + 3)]; N += [unit(f + v * 0.8)] * 4; C += [c * 0.85, c, c * 1.08, c]; W += [sway * r] * 4
    d.add(Geo(P, T, N, np.clip(C, 0, 1)), "cloth", both=True, sway=np.array(W), small=bool(size.max() < 0.8))


def crown(at, size, n, cols, leaf=1.2, seed=0, sway=0.35, shell=0.35, flower=None, share=0.0, lie=0.0):
    """
    Leaves by the spray, out of the cut-out picture. A single leaf is let go of thirty metres away, and a tree made of those stands
    bare from across the square; a spray stays. lie: 0 they face outwards, 1 they lie on something (a pergola). flower, share: how many of them bloom.
    """
    h = Hand(7600 + seed); at = np.asarray(at, float); size = np.broadcast_to(np.asarray(size, float), (3,))
    for i in range(n):
        v = unit(h.g(1.0, 3) + [0, 0.25, 0]); q = at + v * size * h.u(shell, 1.0); fl = flower is not None and h.u() < share; up = math.asin(float(np.clip(v[1] * 0.78, -1, 1)))
        d.cut(h.pick(flower) if fl else ("leaves_a", "leaves_b")[i % 2], q, math.atan2(v[0], v[2]) + h.g(0.3), scale=leaf * h.u(0.8, 1.2) * (0.8 if fl else 1), tint=(np.ones(3) if fl else colour(h.pick(cols))) * h.u(0.82, 1.05),
              lean=up + (1.35 - up) * lie + h.g(0.2), turn=h.u(0, TAU), bow=0.2, cells=(3, 3), sway=sway, cast=i % 2 == 0)


def frond(spine, wide, tint, sway=0.3, name="palm_leaf", hang=0.35):
    """A leaf out of the cut-out picture, bent along its rib; its halves hang from the rib like a roof."""
    u0, v0, u1, v1, _, _ = CUT[name]; n = len(spine); t = np.linspace(0, 1, n); way = unit(np.gradient(spine, axis=0)); sd = np.cross(way, (0, 1, 0)); sd = unit(sd + 1e-6); up = np.cross(sd, way); P = np.stack([spine + sd * (e * wide / 2) - up * (abs(e) * wide * hang) for e in (-1, 0, 1)])
    UV = np.stack([np.stack([np.full(n, u0 + (u1 - u0) * (e + 1) / 2), v0 + (v1 - v0) * t], 1) for e in (-1, 0, 1)]); g = sheet(P, (1, 1, 1), uv=UV); g.n = np.where((g.n[:, 1] < 0)[:, None], -g.n, g.n); g.wind_up()
    d.add(g, "cloth", tint, uv="own", mat="cut", both=True, small=False, sway=np.tile(sway * t ** 1.4, 3), longest=99.0)


def bougainvillea(pts, wide=0.8, n=170, col=("#d8447c",), seed=0, trunk=None, thick=0.28, yaw=0.0):
    """It climbs along points on a wall that looks the way `yaw` and hangs over. n: how full it is."""
    pts = np.asarray(pts, float); h = Hand(5200 + seed); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]); kind = "bougain_b" if col[0] in ("#e8834a",) else "bougain_c" if col[0] == "#ffffff" else "bougain_a"; o = np.array([math.sin(yaw), 0, math.cos(yaw)]); s = np.array([math.cos(yaw), 0, -math.sin(yaw)])
    if trunk is not None:
        q0, q1 = np.asarray(trunk, float), pts[min(1, len(pts) - 1)]
        for e in (-1, 1):
            path = np.linspace(q0 + s * 0.05 * e, q1 + s * 0.16 * e + o * 0.03, 8); path += (s * 0.07)[None] * np.sin(np.linspace(0, 7, 8) + seed + e)[:, None]; d.add(sweep(path, tube_profile(1.0, 6), colour("#8a7358"), scale=np.linspace(0.045, 0.02, 8)), "bark", along=(0, 1, 0), small=False)
    m = max(3, int(L[-1] / 0.42) + 1)
    for i in range(m):
        t = L[-1] * (i + h.u(0.1, 0.9)) / m; p = np.array([np.interp(t, L, pts[:, j]) for j in range(3)])
        for k in range(2 if n > 180 else 1 + (i % 2)):
            q = p + s * h.g(0.16) + np.array([0, h.g(0.14), 0]) + o * (0.06 + 0.12 * k + h.u(0, 0.1)); d.cut("leaves_a" if k == 0 and i % 3 == 0 else kind, q, yaw + h.g(0.3), scale=wide * h.u(0.85, 1.25), turn=h.u(0, TAU), lean=h.g(0.2), bow=0.16, cells=(3, 3), tint=(colour("#6f9a48") if k == 0 and i % 3 == 0 else np.ones(3) * h.u(0.85, 1.0)), sway=0.25)


# ======================================================================
# houses
# ======================================================================
# what an opening is: how wide and high its hole, and the loose things that fill it (props.py; their origin is the middle of the sill, their front +z)
KIND = {
    "win": (0.9, 1.3, "window_tall"), "small": (0.6, 0.9, "window_small"), "shop": (2.4, 1.8, "window_shop"), "arch": (0.9, 1.7, "window_arch"),
    "door": (1.0, 2.15, "door_panel"), "plain": (1.0, 2.15, "door_plain"), "half": (1.0, 2.15, "door_half"), "double": (1.6, 2.3, "door_double"), "garage": (2.6, 2.3, "door_garage"), "way": (1.0, 2.15, "door_frame"),
    "french": (1.1, 2.15, None),        # two leaves of glass out to a balcony: panes() builds it
}


def facade(a, b, y0, y1, opens=(), tint=CHALK, band=WHITE_, layer="plaster", foot=None, shut=TEAL_, base=None, inside=None, proud=0.03, sill=STONE, bandw=0.13):
    """A house's front with its windows and doors in it. opens: (kind, metres along, height of its sill, options)."""
    holes = []; A, B, L, u, o = side(a, b); yaw = math.atan2(o[0], o[1]); full = []
    for q in opens:
        k, s, y = q[:3]; opt = dict(q[3]) if len(q) > 3 else {}; w, h = (opt.get("w"), opt.get("h")) if k == "hole" else KIND[k][:2]; holes.append((s - w / 2, s + w / 2, y, y + h) + ((opt["arch"],) if opt.get("arch") else (0.45,) if k == "arch" else ())); full.append((k, s, y, w, h, opt))
    P = wall(a, b, y0, y1, holes, layer, tint, foot=foot, inside=inside, reveal=band if band else None); up = (o[0], 0, o[1]); f = y0 if foot is None else foot
    for k, s, y, w, h, opt in full:
        door = y - f < 0.4; bw = opt.get("band", bandw)
        if band and opt.get("frame", k == "hole") and bw and not opt.get("arch"):
            for p, q in (((s - w / 2 - bw / 2, y - (0 if door else 0.02)), (s - w / 2 - bw / 2, y + h + bw)), ((s + w / 2 + bw / 2, y - (0 if door else 0.02)), (s + w / 2 + bw / 2, y + h + bw)), ((s - w / 2, y + h + bw / 2), (s + w / 2, y + h + bw / 2))):
                d.add(beam(P(*p, proud / 2 - 0.01), P(*q, proud / 2 - 0.01), bw if p[0] == q[0] else bw, proud + 0.02, H.tone(colour(band), 0.03), up=up, ch=0.01), "plaster", small=True)
        if not door and k == "hole":
            d.add(beam(P(s - w / 2 - 0.12, y - 0.035, 0.03), P(s + w / 2 + 0.12, y - 0.035, 0.03), 0.16, 0.07, H.tone(colour(sill), 0.05), ch=0.015), "flag", small=True)
        if k == "hole":
            continue
        if k == "french":
            panes(P, s - w / 2, s + w / 2, y, y + h, 2, 4, -0.10, opt.get("tint", WHITE_), 0.0 if H.u() < 0.4 else 0.5); continue
        if k in ("door", "plain", "half", "double", "garage", "way"):
            d.put(opt.get("prop", KIND[k][2]), P(s, y, 0.0), yaw, tint=H.tone(colour(opt.get("tint", shut or TEAL_)), 0.05))
            if opt.get("lamp", k in ("plain", "double", "half")):
                at = P(s + opt.get("side", w / 2 + 0.45), y + 2.45, 0.0); d.put("lamp_wall", at, yaw); d.lamp(P(s + opt.get("side", w / 2 + 0.45), y + 2.33, 0.42), power=opt.get("power", 0.8), size=0.25)
            elif k == "door":
                d.lamp(P(s, y + 2.35, 0.35), power=0.6, size=0.2)
        else:
            d.put(opt.get("prop", KIND[k][2] + ("_dark" if k != "shop" and H.u() < 0.38 else "")), P(s, y, 0.0), yaw, tint=opt.get("tint"))
        sh = opt.get("shut", shut)
        if k in ("win", "small") and sh:
            how = opt.get("how") or H.pick(["open", "open", "open", "half", "shut"]); d.put(f"shutters_{'tall' if k == 'win' else 'small'}_{how}", P(s, y, 0.0), yaw, tint=H.tone(colour(sh), 0.05))
        if opt.get("box"):
            d.put("window_box", P(s, y - 0.28, 0.0), yaw)
    if base:   # the foot of the wall: painted, or of stone, and broken off at the doors
        cutsx = sorted([(s - w / 2 - bandw, s + w / 2 + bandw) for k, s, y, w, h, opt in full if y - f < 0.4]); at = 0.0; high = base[1]
        for q0, q1 in cutsx + [(L, L)]:
            if q0 - at > 0.05:
                lay = base[2] if len(base) > 2 else "plaster"; q_ = 0.045; Q = [P(at, f - 0.1, q_), P(q0, f - 0.1, q_), P(q0, f + high, q_), P(at, f + high, q_)]; d.add(Geo(Q, [(0, 1, 2), (0, 2, 3)], up, np.array([colour(base[0]) * v for v in (0.78, 0.78, 1, 1)])), lay, small=False)
                d.add(Geo([Q[3], Q[2], P(q0, f + high + 0.02, 0), P(at, f + high + 0.02, 0)], [(0, 1, 2), (0, 2, 3)], (0, 1, 0), colour(base[0]) * 1.05), lay, small=False)
                for v in (at, q0):   # its ends at a door
                    d.add(Geo([P(v, f - 0.1, 0), P(v, f - 0.1, q_), P(v, f + high, q_), P(v, f + high, 0)], [(0, 1, 2), (0, 2, 3)], np.subtract(P(1, 0, 0), P(0, 0, 0)) * (1 if v == q0 else -1), colour(base[0])), lay, small=False)
            at = q1
    return P


def house(x0, x1, top, tint=CHALK, z0=NZ0, z1=NZ1, y=Y2, s=(), n=(), e=(), w=(), walls="sew", band=WHITE_, shut=TEAL_, base=("#cfc6b4", 0.55), layer="plaster", corners=None, course=(), cornice=True, hard=True, foot=None, ledge=False):
    """The walls of a house, its front to the sea. Openings a side: (kind, x or z of its middle, height of the sill over the floor, options)."""
    foot = y if foot is None else foot
    conv = lambda L, f: [(q[0], f(q[1]), y + q[2], *q[3:]) for q in L]
    for q, a, b, L in (("s", (x0, z1), (x1, z1), conv(s, lambda v: v - x0)), ("e", (x1, z1), (x1, z0), conv(e, lambda v: z1 - v)), ("n", (x1, z0), (x0, z0), conv(n, lambda v: x1 - v)), ("w", (x0, z0), (x0, z1), conv(w, lambda v: v - z0))):
        if q in walls:
            facade(a, b, y - 0.6, top, L, tint, band, layer, foot, shut, base)
    if corners:
        for cx, cz in ((x0, z1), (x1, z1)) + (((x0, z0), (x1, z0)) if "n" in walls else ()):
            d.add(beam((cx, y - 0.1, cz), (cx, top - 0.02, cz), 0.34, 0.34, colour(corners), ch=0.02, up=(0, 0, 1)), layer, small=False)
    if cornice:
        for q, a, b in (("s", (x0 - 0.06, z1), (x1 + 0.06, z1)), ("n", (x1 + 0.06, z0), (x0 - 0.06, z0))):
            if q in walls:
                d.add(beam((a[0], top - 0.10, a[1]), (b[0], top - 0.10, b[1]), 0.16, 0.18, colour(band or CHALK), ch=0.045), "plaster", small=False)
    for c in course:   # a ledge between two storeys: fingers fit on it
        for q, a, b in (("s", (x0 - 0.05, z1), (x1 + 0.05, z1)), ("n", (x1 + 0.05, z0), (x0 - 0.05, z0))):
            if q in walls:
                k = 1 if q == "s" else -1; d.add(beam((a[0], y + c - 0.06, a[1] + k * 0.04), (b[0], y + c - 0.06, b[1] + k * 0.04), 0.24 if ledge else 0.16, 0.12, colour(band or CHALK), ch=0.03), "plaster", small=False)
                if ledge:
                    zz = sorted((z1 - 0.02, z1 + 0.16)) if q == "s" else sorted((z0 + 0.02, z0 - 0.16)); d.block(x0 - 0.05, x1 + 0.05, y + c - 0.12, y + c, *zz, "stone")
    if hard:
        d.block(x0, x1, y - 1.0, top, z0, z1, LAYERS[layer][1])


def hard_wall(a, b, y0, y1, holes=(), thick=0.32, fabric="plaster"):
    """The same wall to his hands and feet: clean blocks round its holes."""
    a, b, L, u, o = side(a, b); X = sorted({0.0, L, *[max(0, min(L, q)) for h in holes for q in h[:2]]}); P = lambda s: a + u * s - o * (thick / 2)
    for s0, s1 in zip(X[:-1], X[1:]):
        m = (s0 + s1) / 2; gaps = sorted((h[2], h[3]) for h in holes if h[0] < m < h[1]); y = y0
        for g0, g1 in gaps + [(y1, y1)]:
            if g0 - y > 0.02:
                hard_beam(P(s0), P(s1), y, g0, thick, fabric)
            y = g1


def room(x0, x1, z0, z1, y, high, wall_tint="#e9dcc2", floor_layer="flag", floor_tint=STONE, ceil=True, layer="plaster", skip=""):
    """The inside of a house: seen from within, all but the sides in `skip`."""
    floor(x0, x1, z0, z1, y, floor_layer, floor_tint, hard=False); d.block(x0, x1, y - 0.4, y, z0, z1, LAYERS[floor_layer][1])
    for q, a, b in (("n", (x0, z0), (x1, z0)), ("s", (x1, z1), (x0, z1)), ("w", (x0, z1), (x0, z0)), ("e", (x1, z0), (x1, z1))):
        if q not in skip:
            wall(a, b, y - 0.02, y + high, tint=wall_tint, layer=layer, damp=0.25)
    if ceil:
        X, Z = np.linspace(x0, x1, max(2, int((x1 - x0) / 1.4) + 1)), np.linspace(z0, z1, max(2, int((z1 - z0) / 1.4) + 1)); P = np.array([[(p, y + high, q) for p in X] for q in Z]); g = sheet(P, colour("#d9c8a8")); g.n = np.broadcast_to([0.0, -1, 0], g.n.shape).copy(); g.whole = False; g.wind_up(); d.add(g, "planks", along=(1, 0, 0), small=False)
        for p in np.arange(x0 + 0.5, x1 - 0.2, 1.1):
            d.add(beam((p, y + high - 0.08, z0), (p, y + high - 0.08, z1), 0.12, 0.16, H.tone(colour(OAK), 0.1), cap=(False, False)), "timber", along=(0, 0, 1), small=False)


def downpipe(x, y0, y1, z, face=1, tint="#c9c4b8"):
    """Rain comes down it. The bend at the top meets the gutter."""
    d.add(rope([(x, y1, z + face * 0.45), (x, y1 - 0.10, z + face * 0.40), (x, y1 - 0.42, z + face * 0.09), (x, y0 + 0.35, z + face * 0.09), (x, y0 + 0.18, z + face * 0.12), (x, y0 + 0.10, z + face * 0.30)], 0.045, colour(tint), 7, cap=(False, True)), "metal", small=False)
    for y in np.arange(y0 + 0.9, y1 - 0.5, 1.6):
        d.add(lathe([(0.055, -0.03), (0.055, 0.03)], 8, colour(tint) * 0.8).at(x, y, z + face * 0.09), "metal", small=True)


# ======================================================================
# the ground: streets, terraces, the walls that hold them, the stairs between them
# ======================================================================
LANES = (-20.0, 38.0, 78.0, 130.0, 172.0)                       # stairs from Storgatan to the street above
DOWN = ((-32, 2.6), (6, 3.0), (48, 3.0), (72, 3.0), (102, 9.0), (130.2, 2.4))   # stairs from Storgatan's terrace to Kajen
OPEN = ((17.4, 22.6), (150.8, 153.2))                            # where its edge is open: the boat house's slip, the stair to the cove
BEACH = (-40, -10, 20, 50, 80, 110)                             # and from Kajen to the sand


def kerb(x0, x1, z, y, tint="#b9b0a2"):
    n = max(1, round((x1 - x0) / 2.4))
    for i in range(n):
        a, b = x0 + (x1 - x0) * i / n + 0.008, x0 + (x1 - x0) * (i + 1) / n - 0.008; d.add(beam((a, y - 0.09, z), (b, y - 0.09, z), 0.17, 0.2 + H.g(0.006), H.tone(colour(tint), 0.09), ch=0.025, cap=(i == 0, i == n - 1)), "flag", small=False, longest=2.6)


def grounds():
    floor(-47, 185, -100.8, -94.2, Y2, "cobble", "#f4efe6", seed=1, vary=0.16, thick=0.6)
    floor(-47, 185, -103.4, -100.8, Y2 + 0.06, "flag", "#dcd2c0", seed=2, vary=0.12)
    floor(-47, 185, -94.2, -92.2, Y2 + 0.06, "flag", "#dcd2c0", seed=3, vary=0.12)
    kerb(-47, 185, -100.8, Y2 + 0.065); kerb(-47, 185, -94.2, Y2 + 0.065)
    # the terrace: another ground every so often, as it was paved
    for x0, x1, lay, t in ((-47, -16, "cobble", "#d8d0c0"), (-16, 13, "flag", "#e6dcc8"), (13, 27, "flag", "#d3cabb"), (27, 54, "cobble", "#e0d6c4"), (54, 87, "flag", "#e2d8c6"), (87, 117, "flag", "#ece2ce"), (117, 185, "cobble", "#d9d0c0")):
        floor(x0, x1, -92.2, -80.4, Y2, lay, t, seed=int(x0) + 50, vary=0.13)
    edge = [-47] + [q for x, w in DOWN for q in (x - w / 2, x + w / 2)] + [185]
    for a, b in zip(edge[::2], edge[1::2]):
        floor(a, b, -80.4, TERR - 0.1, Y2, "flag", "#ded4c2", seed=int(a) + 9, vary=0.12, thick=0.5)
        m = [a] + [q for g in OPEN if a < g[0] < b for q in g] + ([133] if a < 133 < b else []) + [b]; m = sorted(m)
        for p, q in zip(m[:-1], m[1:]):
            gap = (p, q) in OPEN; quay = q <= 133.5; holes = []; lo = 2.2 if quay else -0.4
            if quay and not gap:   # blind arches in the wall that holds it, some with a seat in them
                n = max(1, int((q - p - 1.5) / 3.6)); s0 = (q - p) / n; holes = [(s0 * (i + 0.5) - 1.05, s0 * (i + 0.5) + 1.05, Y1 - 0.02, Y1 + 1.42, 0.5) for i in range(n)] if q - p > 2.6 else []
            wall((p, TERR), (q, TERR), lo, Y2 - 0.02, holes, "plaster" if quay else "stone_wall", "#efe6d4" if quay else "#ffffff", 0.34, foot=Y1 if quay else 1.0, damp=0.8)
            for h in holes:
                wall((p + h[0] - 0.05, TERR - 0.34), (p + h[1] + 0.05, TERR - 0.34), Y1 - 0.1, Y1 + 1.5, (), "stone_wall", "#e9e2d6", damp=0.8)
                if H.u() < 0.6:
                    box(p + h[0], p + h[1], Y1 + 0.36, Y1 + 0.44, TERR - 0.36, TERR + 0.08, "flag", STONE, 0.02)
                box(p + h[0], p + h[1], Y1 - 0.12, Y1 + 0.012, TERR - 0.35, TERR + 0.01, "flag", STONE, 0.0)   # the paving goes on into the arch
            d.block(p, q, lo, Y2, TERR - 0.45, TERR, "stone")
            if not gap:
                parapet((p, TERR - 0.22), (q, TERR - 0.22), Y2, 0.5, 0.36, "#f1e8d6")
    # down to the cove where the fishermen keep their boats
    g0 = float(ground(152, TERR + 6.7)); n = math.ceil((Y2 - g0 + 0.1) / 0.172); flight((152, TERR + n * 0.3 - 0.1), (152, TERR - 0.1), Y2 - n * 0.172, Y2, 2.4, n, tint="#d8ccb6", riser="stone_wall", foot=-0.4)
    for s in (-1, 1):
        wood_rail([(152 + s * 1.12, Y2 - (n - 1) * 0.172, TERR + n * 0.3 - 0.4), (152 + s * 1.12, Y2, TERR - 0.1)], 0.9, "#e9dcc0", "painted")
    # west and east ends
    wall((-47, -87.5), (-47, TERR), 2.6, Y2 - 0.02, layer="stone_wall", tint="#ffffff"); d.block(-47.02, -46.6, 2.6, Y2, -87.5, TERR); parapet((-46.8, -87.4), (-46.8, TERR - 0.4), Y2, 0.5, 0.36, "#f1e8d6")
    wall((185, TERR), (185, -110), 1.6, Y2 - 0.02, layer="stone_wall", tint="#ffffff"); d.block(184.6, 185, 1.6, Y2, -110, TERR); parapet((184.8, TERR - 0.4), (184.8, -100.9), Y2, 0.5, 0.36, "#f1e8d6")
    # Storgatan's stairs down to Kajen, cut into the terrace
    for x, w in DOWN:
        flight((x, TERR + 0.35), (x, -80.42), Y1, Y2, w, 11, riser="azulejo" if w > 5 else "stone_wall")
        for s in (-1, 1):
            e = x + s * w / 2; a, b = ((e, -80.4), (e, TERR)) if s < 0 else ((e, TERR), (e, -80.4)); wall(b, a, 2.4, Y2, layer="plaster", tint="#efe6d4", foot=Y1); parapet((e + s * 0.18, -80.35), (e + s * 0.18, TERR - 0.45), Y2, 0.5, 0.34, "#f1e8d6"); d.block(min(e, e + s * 0.3), max(e, e + s * 0.3), 2.4, Y2, -80.4, TERR)
        if w > 5:
            for q in (-w / 6, w / 6):
                iron_rail([(x + q, Y1 + 0.02, TERR + 0.3), (x + q, Y2, -80.45)], 0.9, bars=False)
    # the stairs up: two flights and a place to breathe. Each lane has its own
    for i, x in enumerate(LANES):
        w = 2.4; rs = ("stone_wall", "azulejo", "azulejo", "stone_wall", "brick")[i]; t = ("#dcd3c3", "#e4dccb", "#efe6d5", "#cfc8bb", "#e2d5c0")[i]
        flight((x, -101.1), (x, -104.95), Y2, Y2 + 2.55, w, 15, tint=t, riser=rs, foot=Y2 - 0.3); floor(x - w / 2, x + w / 2, -106.05, -104.93, Y2 + 2.55, "flag", t, seed=i, thick=2.4); flight((x, -106.0), (x, -110.0), Y2 + 2.55, Y3, w, 14, tint=t, riser=rs, foot=Y2 + 0.4)
        d.add(beam((x - w / 2, Y2 + 2.45, -104.93), (x + w / 2, Y2 + 2.45, -104.93), 0.02, 0.2, colour(t), ch=0.004), "flag")
    # the wall that holds the street above, where one sees it
    for a, b in ((-46, -43.5), (-0.4, 8), (88, 96), (108, 116), (150, 150.2), (184, 185)):
        wall((a, NZ0), (b, NZ0), 4.0, Y3 - 0.05, layer="stone_wall", tint="#ffffff", foot=Y2); coping((a, NZ0 - 0.2), (b, NZ0 - 0.2), Y3 - 0.05, 0.5, 0.1)
    e = [-46] + [q for x in LANES[:3] for q in (x - 1.2, x + 1.2)] + [96, 108] + [q for x in LANES[3:] for q in (x - 1.2, x + 1.2)] + [185]
    for a, b in zip(e[::2], e[1::2]):
        d.block(a, b, 3.6, Y3 - 0.02, -110.0, NZ0, "stone")


def kajen():
    """The promenade and its boardwalk, the wall towards the sand, the steps down."""
    floor(-48, 118, TERR, -58.2, Y1, "flag", "#e8dcc4", seed=20, vary=0.12, thick=0.6)
    for z in (-71.0, -59.6):   # two lines of dark stones all the way
        floor(-48, 118, z - 0.22, z + 0.22, Y1 + 0.006, "cobble", "#c9b79c", hard=False, seed=int(-z))
    for i in range(14):   # and across, every twelve metres: what a mason does with a long day
        x = -42 + i * 12; floor(x - 0.2, x + 0.2, -70.78, -59.82, Y1 + 0.006, "cobble", "#cdbca2", hard=False, seed=i)
    floor(-48, 118, -58.2, SEA - 0.1, YD, "planks", "#e6d3b6", seed=30, vary=0.16, along=(0, 0, 1), thick=0.5)
    # boards that were changed, and one that has come up a little
    for i in range(70):
        x = -47 + 163 * (i + H.u(0.1, 0.9)) / 70; a = H.u(-58.1, -55); L = H.u(1.2, 2.6); d.add(beam((x, YD + 0.004 + H.u(0, 0.012), a), (x, YD + 0.004, min(a + L, SEA - 0.12)), 0.165, 0.03, H.tone(colour(H.pick(["#ead2a4", "#c9a26e", "#a58a68", "#f0dcb4"])), 0.08), ch=0.008), "timber", along=(0, 0, 1), small=True)
    kerb(-48, 118, -58.2, Y1 + 0.075, "#cbbfa8")
    # the sea wall: big stones, a timber on top, openings for the steps
    x0 = [-48.0] + [q for x in BEACH for q in (x - 2.1, x + 2.1)] + [118.0]
    for a, b in zip(x0[::2], x0[1::2]):
        wall((a, SEA), (b, SEA), 0.2, YD - 0.12, layer="stone_wall", tint="#efe6d8", foot=1.4, damp=1.0); d.block(a, b, 0.2, YD - 0.02, SEA - 0.5, SEA, "stone")
        n = max(1, round((b - a) / 4.5))
        for i in range(n):
            p, q = a + (b - a) * i / n + 0.01, a + (b - a) * (i + 1) / n - 0.01; d.add(beam((p, YD - 0.10, SEA - 0.06), (q, YD - 0.10, SEA - 0.06), 0.3, 0.24, H.tone(colour("#b99a70"), 0.09), ch=0.03), "timber", along=(1, 0, 0), small=False)
        for x in np.arange(a + 1.2, b - 0.5, 4.0):   # fender piles against the wall
            d.add(pole((x, 0.4, SEA + 0.12), (x, YD + 0.12, SEA + 0.10), 0.11, H.tone(colour("#8d7354"), 0.1), wob=0.02, seed=int(x)), "bark", along=(0, 1, 0), small=False)
    for x in BEACH:
        y0 = ground(x, SEA + 2.6) - 0.25; n = max(6, math.ceil((YD - y0) / 0.17)); flight((x, SEA + (n - 1) * 0.30 + 0.12), (x, SEA - 0.1), YD - n * 0.17, YD, 4.2, n, tint="#d8ccb6", riser="stone_wall", foot=y0 - 0.6)
        for s in (-1, 1):
            e = x + s * 2.25; Pz = SEA + (n - 1) * 0.30 - 0.3; d.add(prism([(e - 0.16, SEA - 0.1), (e + 0.16, SEA - 0.1), (e + 0.16, Pz), (e - 0.16, Pz)], y0 - 0.6, 1.5 + 0.35), "stone_wall", "#efe6d8", small=False); d.block(e - 0.16, e + 0.16, y0 - 0.6, 1.85, SEA - 0.1, Pz); coping((e, SEA), (e, Pz), 1.85, 0.42, 0.1)
            box(e - 0.2, e + 0.2, 0.6, YD + 0.72, SEA - 0.35, SEA + 0.05, "plaster", "#f1e8d6", 0.03, solid=True); box(e - 0.26, e + 0.26, YD + 0.72, YD + 0.82, SEA - 0.41, SEA + 0.11, "flag", STONE, 0.03, solid=True)
    # the east end: a round nose of quay, where the bar is
    q = [(118, TERR), (133, TERR), (133, -61.5), (126.5, -55.2), (118, SEA)]; d.add(prism(q, 0.0, Y1 - 0.02), "stone_wall", "#efe6d8", solid=True, small=False)
    c = np.mean(q, 0); d.add(prism([(p[0] + np.sign(p[0] - c[0]) * 0.06 if p[0] > 118 else p[0], p[1] + (0.06 if p[1] > -70 else 0)) for p in q], Y1 - 0.10, Y1 + 0.005), "flag", "#e4d8c0", solid=True, small=False)
    parapet((132.75, TERR - 0.3), (132.75, -61.6), Y1, 0.5, 0.36, "#f1e8d6"); parapet((132.6, -61.55), (126.5, -55.5), Y1, 0.5, 0.36, "#f1e8d6")
    wall((-48, TERR), (-48, SEA), 1.2, Y1 - 0.02, layer="stone_wall", tint="#efe6d8", foot=2.3); d.block(-48.02, -47.6, 1.2, Y1, TERR, SEA)


def grand_stair():
    """From the square up to the street above: twelve metres wide, a landing with a bench and a basin half way, gardens in steps on both sides."""
    flight((102, -98.4), (102, -102.6), Y2, Y2 + 2.5, 12, 15, tint="#efe7d6", riser="azulejo", foot=Y2 - 0.3); floor(96, 108, -105.2, -102.58, Y2 + 2.5, "flag", "#efe7d6", thick=2.4, seed=71); flight((102, -105.15), (102, -110.0), Y2 + 2.5, Y3, 12, 15, tint="#efe7d6", riser="azulejo", foot=Y2 + 0.4)
    for s in (-1, 1):
        e = 102 + s * 6.3   # the cheeks: slopes one can run up, or slide down
        for z0, z1, y0, y1 in ((-98.3, -102.7, Y2 + 0.45, Y2 + 2.95), (-105.1, -110.0, Y2 + 2.95, Y3 + 0.45)):
            w = 0.34; P = [(e + a, y, z) for a in (-w, w) for z, y in ((z0, Y2 - 0.5), (z1, Y2 - 0.5), (z1, y1), (z0, y0))]; F = [(0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6), (3, 2, 6), (3, 6, 7), (0, 3, 7), (0, 7, 4), (1, 5, 6), (1, 6, 2), (0, 4, 5), (0, 5, 1)]; solid_faces(P, F, "stone")
            d.add(Geo([P[i] for i in (0, 1, 2, 3)], [(0, 1, 2), (0, 2, 3)], (-1, 0, 0), colour("#efe6d4")), "plaster", small=False); d.add(Geo([P[i] for i in (4, 5, 6, 7)], [(0, 1, 2), (0, 2, 3)], (1, 0, 0), colour("#efe6d4")), "plaster", small=False); d.add(Geo([P[i] for i in (0, 3, 7, 4)], [(0, 1, 2), (0, 2, 3)], (0, 0, 1), colour("#efe6d4")), "plaster", small=False)
            n = 3
            for i in range(n):
                a, b = np.array([e, y0 + (y1 - y0) * i / n + 0.03, z0 + (z1 - z0) * i / n]), np.array([e, y0 + (y1 - y0) * (i + 1) / n + 0.03, z0 + (z1 - z0) * (i + 1) / n]); d.add(beam(a, b, 0.78, 0.09, H.tone(colour(STONE), 0.05), ch=0.025), "flag", small=False)
        box(e - 0.4, e + 0.4, Y2 - 0.3, Y2 + 0.75, -98.35, -97.55, "plaster", "#f3ead8", 0.03, solid=True); box(e - 0.47, e + 0.47, Y2 + 0.75, Y2 + 0.87, -98.42, -97.48, "flag", STONE, 0.03, solid=True)
        box(e - 0.34, e + 0.34, Y2 + 0.3, Y2 + 2.95, -105.1, -102.7, "plaster", "#efe6d4", 0.0); box(e - 0.39, e + 0.39, Y2 + 2.95, Y2 + 3.05, -105.12, -102.68, "flag", STONE, 0.02); d.block(e - 0.39, e + 0.39, Y2 - 0.3, Y2 + 3.05, -105.12, -102.68, "stone")
        # the gardens
        x0, x1 = (88.0, 95.36) if s < 0 else (108.64, 116.0)
        wall((x0, -103.4), (x1, -103.4), Y2 - 0.2, Y2 + 2.3, layer="plaster_worn", tint="#f6efe0", foot=Y2); coping((x0, -103.6), (x1, -103.6), Y2 + 2.3, 0.5, 0.1); d.block(x0, x1, Y2 - 0.2, Y2 + 2.4, -104.0, -103.35, "stone"); floor(x0, x1, -106.9, -103.8, Y2 + 2.22, "forest", "#b79a78", seed=80 + s, thick=2.0)
        wall((x0, -106.9), (x1, -106.9), Y2 + 2.0, Y3 - 0.1, layer="stone_wall", tint="#ffffff", foot=Y2 + 2.3); coping((x0, -107.1), (x1, -107.1), Y3 - 0.1, 0.5, 0.1); d.block(x0, x1, Y2 + 2, Y3, -107.5, -106.85, "stone"); floor(x0, x1, -110, -107.3, Y3 - 0.04, "flag", "#e2d8c6", seed=90 + s, thick=2.0)
        bougainvillea([(x0 + 0.8, Y2 + 2.5, -103.2), (x0 + 3.2, Y2 + 2.3, -103.15), (x0 + 5.2, Y2 + 1.7, -103.15)], 0.8, 220, seed=30 + s, col=("#d8447c", "#e25a8d", "#c23a86") if s < 0 else ("#e8834a", "#f0a25a", "#d9663a"))
        d.put("bench_stone", ((x0 + x1) / 2, Y2 + 0.06, -102.9), 0.0); d.put("pot_lemon", ((x0 + x1) / 2 + s * 2.4, Y3, -108.4)); d.put("pot_agave", (e, Y2 + 0.87, -97.95), 0.4 * s)
    d.put("fountain_wall", (102, Y2 + 2.5, -105.15), 0.0); d.put("bench_stone", (98.6, Y2 + 2.5, -104.75)); d.put("bench_stone", (105.4, Y2 + 2.5, -104.75))
    for x in (95.7, 108.3):
        d.put("lamp_post", (x, Y2 + 3.05, -103.9)); d.lamp((x, Y2 + 6.2, -103.9), power=1.4)


# ======================================================================
# Storgatan, the north side: from the gate to the last house
# ======================================================================
ROOF = Y3                # the flat ones lie level with the street behind them


def north():
    y = Y2; up = 2.92      # a storey
    # --- the garage: an old smithy where the moped and the handcart live
    door = (1.0, 4.0, y - 0.6, y + 2.9)
    P = facade((-43.5, NZ1), (-34, NZ1), y - 0.6, 8.7, [("hole", 2.5, y - 0.6, dict(w=3.0, h=3.5, arch=0.35)), ("win", 7.1, y + 1.1)], "#efe3cc", WHITE_, "plaster_worn", y, FALU, ("#ffffff", 0.7, "stone_wall"))
    wall((-43.5, NZ0), (-43.5, NZ1), y - 0.6, 8.7, layer="plaster_worn", tint="#efe3cc", foot=y); wall((-34, NZ1), (-34, NZ0), y - 0.6, 8.7, layer="plaster_worn", tint="#efe3cc", foot=y)
    hard_wall((-43.5, NZ1), (-34, NZ1), y - 1, 8.7, [(1.0, 4.0, y - 1, y + 2.9)]); d.block(-43.5, -43.1, y - 1, 8.7, NZ0, NZ1); d.block(-34.4, -34, y - 1, 8.7, NZ0, NZ1); d.block(-38.2, -34, y - 1, 8.7, NZ0, NZ1)
    room(-43.15, -38.3, NZ0 + 0.3, NZ1 - 0.32, y + 0.03, 3.6, "#e6d9be", "concrete", CONC, skip="s"); gable(-43.5, -34, NZ0, NZ1, 8.7, 1.7, layer="tin", tint="#c8d0cd", pitch_=0.2, amp=0.018, wall_tint="#efe3cc", wall_layer="plaster_worn", seed=3)
    d.put("moped", (-41.2, y + 0.03, -103.9), 0.5, tint=TEAL_); d.put("handcart", (-39.4, y + 0.03, -104.9), 0.15); d.put("desk", (-42.6, y + 0.03, -107.4), math.pi / 2); d.put("tool_box", (-42.6, y + 0.78, -107.1), 1.2); d.put("shelf_goods_a", (-40.2, y + 0.03, -109.25)); d.put("gas_bottle", (-38.7, y + 0.03, -108.7), tint="#3b7fa5"); d.put("generator", (-42.3, y + 0.03, -105.4), 1.6); d.put("lamp_hang", (-40.8, y + 3.5, -105.4), tint="#3a5a52"); d.lamp((-40.8, y + 2.5, -105.4), power=1.2)
    for s, a in ((-1, 0.35), (1, -0.5)):   # the doors, folded back
        x = -41.0 + s * 1.5; M = RY(a); g = [beam((s * (0.14 + 0.28 * i), 0.05, 0.03), (s * (0.14 + 0.28 * i), 2.75, 0.03), 0.27, 0.04, H.tone(colour(FALU), 0.08), up=(0, 0, 1)) for i in range(5)] + [beam((s * 0.05, yy, 0.07), (s * 1.38, yy, 0.07), 0.12, 0.03, colour(FALU) * 0.9, up=(0, 0, 1)) for yy in (0.4, 2.3)]; d.add([q.xf(M, (x + s * 0.02, y + 0.06, NZ1 + 0.04)) for q in g], "painted", along=(0, 1, 0), small=False)
    sign("VERKSTAD", (-37.0, y + 3.35, NZ1 + 0.03), 3.6, 0.5, board="#7a3226", tint="#f2dfb8"); d.put("bicycle_lean", (-36.6, y + 0.06, NZ1), tint="#d9a13b"); d.put("lamp_wall", (-39.2, y + 3.3, NZ1)); d.lamp((-39.2, y + 3.2, NZ1 + 0.42)); d.put("barrel", (-34.7, y + 0.06, -101.6)); d.put("fuel_pump", (-43.0, y + 0.06, -101.5), tint="#d3472f"); downpipe(-34.3, y + 0.06, 8.6, NZ1)

    # --- ochre, two storeys, a balcony over its door
    house(-33.8, -26.4, y + 5.75, OCHRE, s=[("door", -30.1, 0.07, dict(tint=TEAL_)), ("win", -32.3, 1.0), ("win", -27.9, 1.0, dict(box=1)), ("win", -32.3, up + 0.9), ("french", -30.1, up + 0.1, dict(tint=TEAL_)), ("win", -27.9, up + 0.9)], walls="sew", course=(up,), corners=WHITE_, base=("#b9c7c4", 0.6))
    gable(-33.8, -26.4, NZ0, NZ1, y + 5.75, 2.05, wall_tint=OCHRE, seed=5); d.put("balcony_iron_26", (-30.1, y + up + 0.08, NZ1)); chimney(-28.2, -107.2, y + 6.6, y + 8.6); downpipe(-26.7, y + 0.06, y + 5.6, NZ1); d.put("doorstep", (-30.1, y + 0.06, NZ1)); d.put("pot_geranium", (-31.2, y + 0.06, -101.55)); d.put("pot_fern", (-28.9, y + 0.06, -101.5), 0.7); d.put("aerial_a", (-32.6, y + 7.75, -105.8), 0.6)

    # --- coral, small, its roof level with the street behind: washing
    house(-26.2, -21.4, ROOF, CORALW, s=[("plain", -24.9, 0.07, dict(tint="#3d6f8e")), ("win", -22.8, 1.0), ("win", -23.8, up + 0.7, dict(box=1))], e=[("small", -104.2, 1.5)], base=("#5f8aa8", 0.7), shut="#3d6f8e")
    flat_roof(-26.2, -21.4, -110, NZ1, ROOF, open_="n", seed=2); washing((-25.8, ROOF + 1.9, -108.2), (-21.8, ROOF + 1.9, -108.2), seed=1); washing((-25.8, ROOF + 1.9, -106.4), (-21.8, ROOF + 1.9, -106.4), seed=2)
    for x in (-25.8, -21.8):
        d.add(beam((x, ROOF, -108.4), (x, ROOF + 2.0, -108.4), 0.08, 0.08, colour(OAK)), "timber", along=(0, 1, 0)); d.add(beam((x, ROOF, -106.2), (x, ROOF + 2.0, -106.2), 0.08, 0.08, colour(OAK)), "timber", along=(0, 1, 0)); d.add(beam((x, ROOF + 1.95, -108.8), (x, ROOF + 1.95, -105.8), 0.06, 0.06, colour(OAK)), "timber", along=(0, 0, 1))
    d.put("chair_wood", (-24.6, ROOF, -103.4), 0.2, tint="#d8a24a"); d.put("basket", (-23.4, ROOF, -107.3)); d.put("vent", (-22.2, ROOF, -103.2)); d.put("bench_wood", (-23.2, y + 0.06, -101.6), tint="#88b0a4")

    # --- the laundry
    house(-18.6, -9, ROOF, SEAW, s=[("shop", -15.9, 0.75), ("half", -13.4, 0.07, dict(tint=WHITE_)), ("win", -11.0, 1.0), ("win", -16.9, up + 0.7), ("win", -13.8, up + 0.7), ("win", -10.8, up + 0.7, dict(box=1))], w=[("small", -104.6, 1.6), ("small", -104.6, up + 1.4)], base=("#f0e8d8", 0.7), shut=WHITE_)
    flat_roof(-18.6, -9, -110, NZ1, ROOF, open_="n", floor_tint="#d9c4aa", seed=4); d.put("awning_36_sea", (-15.2, y + 2.95, NZ1)); sign("Tvätt", (-11.3, y + 2.72, NZ1 + 0.03), 2.2, 0.62, board="#f3ead6", tint="#2f6f8a", face="italic", frame="#2f6f8a")
    for i, (a, b) in enumerate((((-18.2, -108.9), (-9.4, -108.9)), ((-18.2, -106.9), (-9.4, -106.9)), ((-18.2, -104.9), (-9.4, -104.9)))):
        washing((a[0], ROOF + 1.95, a[1]), ((a[0] + b[0]) / 2, ROOF + 1.95, a[1]), seed=10 + i); washing(((a[0] + b[0]) / 2, ROOF + 1.95, a[1]), (b[0], ROOF + 1.95, b[1]), seed=20 + i)
        for x in (a[0], (a[0] + b[0]) / 2, b[0]):
            d.add(beam((x, ROOF, a[1]), (x, ROOF + 2.05, a[1]), 0.08, 0.08, H.tone(colour(OAK), 0.1)), "timber", along=(0, 1, 0)); d.block(x - 0.05, x + 0.05, ROOF, ROOF + 2.05, a[1] - 0.05, a[1] + 0.05, "wood")
    d.put("basket", (-15.4, ROOF, -106.0), 0.5); d.put("basket", (-12.2, ROOF, -108.0), 1.5); d.put("water_tank_low", (-10.2, ROOF, -103.3)); d.put("barrel_half", (-17.7, y + 0.06, -101.4)); d.put("bucket", (-17.0, y + 0.06, -101.3)); d.put("broom", (-12.6, y + 0.06, NZ1), 0.0); d.put("bench", (-10.7, y + 0.06, -101.6), tint="#7fae9c"); downpipe(-9.25, y + 0.06, ROOF + 0.1, NZ1)

    # --- white with a blue foot, a hipped roof
    house(-8.8, -0.4, y + 5.5, CHALK, s=[("win", -7.3, 1.0), ("door", -4.6, 0.07, dict(tint=BLUE_)), ("win", -1.9, 1.0), ("win", -7.3, up + 0.85), ("win", -4.6, up + 0.85), ("win", -1.9, up + 0.85, dict(box=1))], e=[("win", -105.6, up + 0.85)], base=(BLUE_, 0.75), shut=BLUE_, course=(up,), band=BLUE_)
    hip(-8.8, -0.4, NZ0, NZ1, y + 5.5, 2.1, seed=8); d.put("doorstep", (-4.6, y + 0.06, NZ1)); d.put("pot_agave", (-5.9, y + 0.06, -101.4)); d.put("pot_geranium", (-3.4, y + 0.06, -101.5)); chimney(-6.6, -107.4, y + 6.0, y + 8.0, layer="plaster", tint=CHALK); downpipe(-0.7, y + 0.06, y + 5.35, NZ1)

    # --- a courtyard behind a wall: lemon trees, a well, a stair of pots up to the street behind
    wall((-0.4, -101.9), (8, -101.9), y - 0.5, y + 2.5, [(3.0, 5.0, y - 0.5, y + 2.35, 0.9)], "plaster_worn", "#f1e6cf", foot=y, inside="#f1e6cf"); hard_wall((-0.4, -101.9), (8, -101.9), y - 0.5, y + 2.6, [(3.0, 5.0, y - 0.5, y + 1.9)]); coping((-0.4, -102.06), (8, -102.06), y + 2.5, 0.46, 0.1, "rooftile", "#ffffff", 0.5)
    floor(-0.4, 8, NZ0, -102.2, y + 0.03, "flag", "#dfd3bd", seed=33); d.put("pot_lemon", (0.9, y + 0.03, -104)); d.put("pot_lemon", (6.9, y + 0.03, -103.6), 1.0, 0.95); d.put("water_pump", (6.8, y + 0.03, -107.5), -0.8); d.put("bench_stone", (1.0, y + 0.03, -107.4), math.pi / 2); d.put("table_cafe", (2.2, y + 0.03, -107.2)); d.put("cat_bowl", (3.1, y + 0.03, -109.2)); d.put("ladder_5", (5.6, y + 0.03, NZ0)); d.line("ladder", (5.6, y + 0.1, NZ0 + 0.16), (5.6, Y3 + 0.05, NZ0 + 0.16), yaw=math.pi)
    bougainvillea([(0.1, y + 2.5, -101.8), (1.6, y + 2.75, -101.9), (2.9, y + 2.5, -101.8)], 0.85, 260, seed=3, trunk=(0.1, y, -101.7)); bougainvillea([(7.6, y + 2.4, -101.8), (6.4, y + 2.7, -101.9), (5.2, y + 2.6, -101.8)], 0.7, 150, seed=4)
    for i, (x, h) in enumerate(((7.4, 0.9), (7.4, 1.8), (6.2, 2.7))):   # three ledges with herbs: a way up for cats and surfers
        box(x - 0.6, min(8.0, x + 0.6), y + 0.0, y + h, NZ0, NZ0 + 1.7 - i * 0.45, "stone_wall", "#ffffff", 0.03, solid=True); d.put("pot_herbs", (x - 0.1, y + h, NZ0 + 0.3), 0.2)
    d.lamp((4.0, y + 2.6, -102.6), power=0.8); d.put("lantern_hang", (4.0, y + 2.9, -102.6))

    # --- rose, its gable to the street
    house(8, 16.6, y + 5.5, ROSEW, s=[("win", 9.7, 1.0), ("double", 12.3, 0.07, dict(tint="#8a4f43")), ("win", 14.9, 1.0), ("win", 9.7, up + 0.85), ("french", 12.3, up + 0.1, dict(tint="#8a4f43")), ("win", 14.9, up + 0.85)], w=[("win", -104.6, up + 0.8)], base=("#dcd1be", 0.6), shut="#8a4f43", course=(up,), cornice=False, corners="#f3e7d6")
    gable(8, 16.6, NZ0, NZ1, y + 5.5, 2.5, axis="z", wall_tint=ROSEW, seed=9, ends_=(False, True)); d.put("window_round_flat", (12.3, y + 6.5, NZ1)); d.put("balcony_iron_16", (12.3, y + up + 0.08, NZ1)); d.put("pot_palm", (10.9, y + 0.06, -101.4)); d.put("pot_fern", (13.6, y + 0.06, -101.4), 0.3); d.put("letter_box_wall", (13.55, y + 1.4, NZ1)); downpipe(8.25, y + 0.06, y + 5.2, NZ1)

    # --- Magasinet: the old warehouse, three storeys, a loading door over the other, and the beam across the street to the boat house
    T = y + 7.45
    house(16.8, 27, T, "#e9dcc6", s=[("garage", 20, 0.07, dict(tint=TEAL_)), ("win", 17.9, up + 0.7), ("win", 23.3, 1.1), ("win", 25.6, 1.1), ("win", 23.3, up + 0.8), ("win", 25.6, up + 0.8), ("double", 20, 5.7, dict(tint=TEAL_, prop="door_double", lamp=False)), ("small", 23.3, 5.9), ("small", 25.6, 5.9), ("small", 17.8, 5.9), ("double", 20.3, up + 0.1, dict(tint=TEAL_, lamp=False))], layer="plaster_worn", w=[("small", -106, 5.9)], shut=TEAL_, base=("#ffffff", 0.9, "stone_wall"), corners="#d9b89a", cornice=False)
    flat_roof(16.8, 27, -110, NZ1, T, rail=0.4, open_="e", floor_tint="#cdbfae", seed=6, spouts=2)
    box(18.4, 21.6, y + 5.55, y + 5.70, -102.05, -100.3, "timber", "#b48d62", 0.03, solid=True, along=(0, 0, 1))
    for x in (18.7, 21.3):
        d.add(beam((x, y + 4.4, NZ1), (x, y + 5.55, -100.5), 0.12, 0.12, colour(OAK) * 0.8), "timber", along=(0, 1, 0.8)); d.add(rope([(x, y + 7.3, NZ1 + 0.02), (x, y + 5.7, -100.4)], 0.018, colour(IRON_), 5), "metal")
    letters("MAGASINET", 0.46, (25.2, y + 5.14, NZ1 + 0.01), tint=NAVY, spread=1.2); d.put("pigeon_loft", (24.9, T, -107.6), 0.3, tint="#dfe6da"); d.put("chimney_c", (17.6, T, -108.7)); d.put("roof_hatch", (19.0, T, -106.4)); d.put("sacks", (22.4, y + 0.06, -101.4)); d.put("crate_big", (17.7, y + 0.06, -101.35), 0.1); d.put("crate_stack", (21.9, T, -104.0), 0.4); d.put("barrel", (24.1, y + 0.06, -101.5)); d.put("barrel_lying", (25.1, y + 0.06, -101.5), 1.5)

    # --- turquoise, a row of balconies
    house(27.2, 36.6, y + 5.45, "#9cc9c0", s=[("double", 31.9, 0.07, dict(tint="#c4622f")), ("win", 29.2, 1.0), ("win", 34.6, 1.0), ("french", 29.2, up + 0.1, dict(tint=WHITE_)), ("french", 31.9, up + 0.1, dict(tint=WHITE_)), ("french", 34.6, up + 0.1, dict(tint=WHITE_))], e=[("win", -105.8, up + 0.8), ("small", -104.4, 1.6)], base=("#ece2cf", 0.65), shut="#c4622f", corners=WHITE_)
    gable(27.2, 36.6, NZ0, NZ1, y + 5.45, 2.1, wall_tint="#9cc9c0", seed=12, ends_=(True, True))
    for x, p in ((29.2, "balcony_wood_16"), (31.9, "balcony_wood_16"), (34.6, "balcony_wood_16")):
        d.put(p, (x, y + up + 0.08, NZ1), tint=WHITE_)
    d.put("pot_herbs", (28.7, y + up + 0.08, NZ1 + 0.6)); d.put("chair_bistro", (32.3, y + up + 0.08, NZ1 + 0.4), 0.3, tint="#d9a13b"); d.put("bicycle", (28.0, y + 0.06, -101.3), 1.5, tint="#c4622f"); chimney(35.2, -107.0, y + 6.4, y + 8.3); downpipe(36.3, y + 0.06, y + 5.3, NZ1); d.put("dish", (28.4, y + 7.5, -105.8), 0.4)
    lane_arch(38.0, 2.8, -103.3, -102.1, y + 2.9, y + 3.95, y + 4.75, ROSEW, win=False)


def lane_arch(x, w, z0, z1, y0, crown, top, tint, win=True):
    """A room that spans a lane, on an arch. y0: where the arch springs, crown: its highest point, top: the wall's end."""
    a, b = x - w / 2, x + w / 2
    for (p, q), zz in ((((a, z1), (b, z1)), z1), (((b, z0), (a, z0)), z0)):
        wall(p, q, y0, top, [(0.0, w, y0, crown, crown - y0)], "plaster", tint, (z1 - z0) / 2 + 0.02, foot=y0 - 5)
    d.block(a, b, crown, top, z0, z1, "plaster"); d.block(a - 0.02, a + 0.12, y0, crown, z0, z1, "plaster"); d.block(b - 0.12, b + 0.02, y0, crown, z0, z1, "plaster")
    if win:
        d.put("window_small_flat", (x, crown + 0.35, z1), 0.0); d.put("shutters_small_open", (x, crown + 0.35, z1 + 0.03), tint=TEAL_)


def north2():
    y = Y2; up = 2.92
    # --- the bakery: warm windows from five in the morning
    P = facade((39.4, NZ1), (47, NZ1), y - 0.6, y + 5.3, [("shop", 2.0, y + 0.75), ("hole", 4.7, y - 0.6, dict(w=1.1, h=2.85)), ("win", 6.6, y + 1.0), ("win", 1.4, y + up + 0.75), ("win", 3.9, y + up + 0.75), ("win", 6.4, y + up + 0.75, dict(box=1))], "#edc27a", WHITE_, "plaster", y, "#8c5a34", (WHITE_, 0.65))
    wall((47, NZ1), (47, NZ0), y - 0.6, y + 5.3, tint="#edc27a", foot=y); wall((39.4, NZ0), (39.4, NZ1), y - 0.6, y + 5.3, tint="#edc27a", foot=y); hard_wall((39.4, NZ1), (47, NZ1), y - 1, y + 5.3, [(4.15, 5.25, y - 1, y + 2.25)])
    d.block(39.4, 39.8, y - 1, y + 5.3, NZ0, NZ1); d.block(46.6, 47, y - 1, y + 5.3, NZ0, NZ1); d.block(39.4, 47, y + 2.75, y + 5.3, NZ0, NZ1 - 0.3); d.block(39.4, 47, y - 1, y + 5.3, NZ0, -106.4)
    room(39.75, 46.65, -106.4, NZ1 - 0.34, y + 0.06, 2.7, "#f0e2c4", "flag", "#d8b89c", skip="s"); d.put("counter_24", (42.0, y + 0.06, -104.2), 0.0, tint="#c98a4e"); d.put("till", (42.8, y + 1.11, -104.2), math.pi); d.put("shelf_goods_a", (41.2, y + 0.06, -106.35)); d.put("shelf_goods_c", (42.7, y + 0.06, -106.35)); d.put("stove", (45.6, y + 0.06, -105.9)); d.put("coffee_machine", (41.3, y + 1.11, -104.25))
    for i, x in enumerate((40.6, 41.4, 42.2)):
        d.put("crate_bread", (x, y + 0.77, NZ1 - 0.36), 0.05 * i)
    d.lamp((43.0, y + 2.3, -103.4), power=1.3); d.put("lamp_hang", (43.0, y + 2.76, -103.4), tint="#d9a13b"); d.lamp((41.4, y + 2.2, -102.8), power=0.7)
    gable(39.4, 47, NZ0, NZ1, y + 5.3, 2.25, wall_tint="#edc27a", seed=14); chimney(43.6, -105.8, y + 6.9, y + 8.35, 0.9, 0.62, pots=2); d.put("awning_24_sun", (41.4, y + 2.95, NZ1)); sign("Bageri", (44.7, y + 2.72, NZ1 + 0.03), 1.9, 0.6, board="#6a3f24", tint="#f6e2b3", face="italic"); hanging_sign("Bröd", (46.8, y + 3.9, NZ1), 0.0, board="#6a3f24", tint="#f6e2b3")
    d.put("table_cafe", (45.9, y + 0.06, -101.4), tint="#f2e8d6"); d.put("chair_bistro", (45.3, y + 0.06, -101.5), 1.3, tint="#d9a13b"); d.put("cups", (45.9, y + 0.80, -101.4)); d.put("sacks", (40.2, y + 0.06, -101.5), 0.3); d.put("blackboard", (43.2, y + 0.06, -101.0), 0.2); downpipe(39.7, y + 0.06, y + 5.15, NZ1); d.put("aerial_b", (45.8, y + 7.3, -105.8))

    # --- the arcade: one runs through it. A tomato garden on its roof
    wall((47, NZ1), (57, NZ1), y - 0.6, ROOF, [(0.7, 3.1, y - 0.6, y + 2.7, 1.1), (3.8, 6.2, y - 0.6, y + 2.7, 1.1), (6.9, 9.3, y - 0.6, y + 2.7, 1.1), (1.45, 2.35, y + up + 0.65, y + up + 1.95), (4.55, 5.45, y + up + 0.65, y + up + 1.95), (7.65, 8.55, y + up + 0.65, y + up + 1.95)], tint="#d97f63", foot=y, inside="#f0dcc4", reveal=WHITE_)
    hard_wall((47, NZ1), (57, NZ1), y - 1, ROOF, [(0.7, 3.1, y - 1, y + 2.3), (3.8, 6.2, y - 1, y + 2.3), (6.9, 9.3, y - 1, y + 2.3)])
    for x in (48.9, 52.0, 55.1):
        d.put("window_tall", (x, y + up + 0.65, NZ1)); d.put("shutters_tall_open", (x, y + up + 0.65, NZ1), tint="#f1e7d2"); d.put("lantern_hang", (x, y + 2.75, NZ1 - 1.4)); d.lamp((x, y + 2.3, NZ1 - 1.4), power=0.7)
    d.add(beam((46.95, y + up - 0.06, NZ1 + 0.04), (57.05, y + up - 0.06, NZ1 + 0.04), 0.2, 0.14, colour(WHITE_), ch=0.035), "plaster", small=False); d.block(47, 57, y + up - 0.13, y + up + 0.01, NZ1 - 0.1, NZ1 + 0.14)
    room(47.32, 56.68, -104.9, NZ1 - 0.34, y + 0.05, 2.75, "#f3e3cb", "flag", "#d5b49a", skip="sew"); d.block(47, 57, y + 2.75, ROOF, NZ0, NZ1 - 0.2); d.block(47, 57, y - 1, ROOF, NZ0, -104.9)
    for x, s in ((47.02, 1), (56.98, -1)):   # its ends are arches too
        a, b = ((x, -104.9), (x, NZ1)) if s < 0 else ((x, NZ1), (x, -104.9))
        wall(a, b, y - 0.6, y + 2.8, [], tint="#f0dcc4", foot=y, layer="plaster") if s < 0 else wall(a, b, y - 0.6, y + 2.8, [], tint="#f0dcc4", foot=y, layer="plaster")
        d.block(min(x, x + 0.3 * s), max(x, x + 0.3 * s), y - 1, y + 2.8, -104.9, NZ1)
    for k, x in (("door_panel_flat", 49.0), ("door_double_flat", 52.0), ("window_shop_flat", 55.0)):
        d.put(k, (x, y + (0.05 if "door" in k else 0.75), -104.9), tint="#3f7f86")
    d.put("bench_wood", (50.5, y + 0.05, -104.5), tint="#c9a06a"); d.put("pot_palm", (53.6, y + 0.05, -104.3)); d.put("bicycle_lean", (47.9, y + 0.05, -104.88), tint="#7a9d5a"); letters("ARKADEN", 0.42, (52, y + 3.05, NZ1 + 0.02), tint="#f6eedc", spread=1.3)
    flat_roof(47, 57, -110, NZ1, ROOF, open_="nw", floor_tint="#cfa98f", seed=7, spouts=2)
    for i, (x, z) in enumerate(((50.4, -108.4), (52.6, -108.3), (54.8, -108.4), (50.6, -103.3), (55.6, -103.2))):
        d.put("tomato_bed", (x, ROOF, z), (0.0, 0.05, -0.04, 0.02, 0.0)[i])
    d.put("watering_can", (53.6, ROOF, -106.9), 0.8); d.put("barrel_half", (49.2, ROOF, -107.4)); d.put("chair_wicker", (53.0, ROOF, -103.6), 0.3); d.put("parasol_shut", (52.0, ROOF, -103.0), tint="#e26c50"); d.put("pot_stack", (56.2, ROOF, -107.6)); d.put("basket_fruit", (51.7, ROOF, -106.9))

    # --- white, ochre foot
    house(57.2, 66, y + 5.55, "#f3e6cc", s=[("win", 58.8, 1.0), ("door", 61.6, 0.07, dict(tint="#7c4a2c")), ("win", 64.4, 1.0), ("small", 58.8, up + 1.0), ("win", 61.6, up + 0.85), ("small", 64.4, up + 1.0)], base=("#d99b45", 0.8), shut="#5d7f4e", course=(up,), corners="#d99b45", band="#f7efdd")
    gable(57.2, 66, NZ0, NZ1, y + 5.55, 2.1, wall_tint="#f3e6cc", seed=16, ends_=(True, False)); chimney(62.2, -107.6, y + 6.6, y + 8.4, layer="plaster", tint="#f3e6cc", pots=1); d.put("bench", (59.0, y + 0.06, -101.6), tint="#5d7f4e"); d.put("pot_geranium", (60.6, y + 0.06, -101.5)); d.put("pot_geranium", (62.7, y + 0.06, -101.55), 1.0, 1.1); downpipe(65.7, y + 0.06, y + 5.4, NZ1); bougainvillea([(57.4, y + 0.6, -101.85), (57.5, y + 3.3, -101.85), (58.6, y + 4.6, -101.85), (60.2, y + 5.0, -101.8)], 0.7, 260, seed=5, trunk=(57.4, y, -101.75), col=("#e8834a", "#f0a25a", "#e26c50"))

    # --- faded blue, three storeys, somebody looks at the sea from its roof
    T = y + 8.45
    house(66, 76.6, T, FADED, s=[("shop", 68.1, 0.75), ("double", 71.4, 0.07, dict(tint="#a4452f")), ("shop", 74.6, 0.75), ("win", 68, up + 0.7), ("win", 71.3, up + 0.7), ("win", 74.6, up + 0.7), ("win", 68, 2 * up + 0.55), ("french", 71.3, 2 * up + 0.05, dict(tint=WHITE_)), ("win", 74.6, 2 * up + 0.55)], e=[("win", -104.6, 2 * up + 0.5), ("small", -104.6, up + 1.2)], w=[("small", -103.0, 2 * up + 1.2)], base=("#ffffff", 0.75, "stone_wall"), shut="#a4452f", course=(up, 2 * up), corners=WHITE_)
    flat_roof(66, 76.6, -110, NZ1, T, rail=0.42, open_="e", floor_tint="#d5b79f", seed=8, spouts=2); wall((76.6, NZ0 - 0.4), (66, NZ0 - 0.4), Y3 - 0.1, T, [(2.0, 3.0, Y3, Y3 + 2.15), (6.5, 7.4, Y3 + 0.9, Y3 + 2.2)], tint=FADED, foot=Y3); d.block(66, 76.6, Y3 - 0.5, T, -110, NZ0); d.put("door_plain", (74.1, Y3, -110), math.pi, tint="#a4452f"); d.put("window_tall", (69.65, Y3 + 0.9, -110), math.pi)
    d.put("balcony_iron_26", (71.3, y + 2 * up + 0.05, NZ1)); d.put("telescope_tripod", (69.0, T, -103.3), 0.15); d.put("chair_wicker", (70.6, T, -103.9), 0.1); d.put("deck_chair_sea", (72.6, T, -104.4), -0.2); d.put("table_cafe", (71.6, T, -103.6)); d.put("bottles", (71.6, T + 0.74, -103.6)); d.put("rug", (71.3, T, -104.6), 0.1); d.put("pot_fern", (67.0, T, -103.0)); d.put("roof_hatch", (68.0, T, -107.6)); d.put("dish", (75.4, T, -108.6), 0.4); d.put("parasol_open_sea", (73.7, T, -103.4)); sign("Skeppshandel", (71.3, y + 2.62, NZ1 + 0.05), 4.6, 0.5, board="#27465f", tint="#f2e3bd"); d.put("anchor", (69.9, y + 0.06, NZ1)); d.put("rope_coil", (73.0, y + 0.06, -101.5)); d.put("buoy_can", (66.7, y + 0.06, -101.5), tint="#d3472f"); downpipe(66.3, y + 0.06, T + 0.1, NZ1); d.put("awning_24_sea", (68.1, y + 2.95, NZ1)) ; d.put("awning_24_sea", (74.6, y + 2.95, NZ1))
    for i, x in enumerate((67.4, 68.1, 68.8)):
        d.put(("rope_coil", "paint_tins", "lantern_stand")[i], (x, y + 0.77, NZ1 - 0.38), 0.3 * i, 0.55 if i == 0 else 1.0)

    # --- the corner of the square: three storeys, blue tiles, a look-out on top; the line over the square begins here
    house(79.4, 88, T, "#f8f0e0", s=[("arch", 81.2, 0.9), ("double", 83.7, 0.07, dict(tint=TEAL_)), ("arch", 86.2, 0.9), ("win", 81.2, up + 0.7), ("french", 83.7, up + 0.1, dict(tint=TEAL_)), ("win", 86.2, up + 0.7), ("win", 81.2, 2 * up + 0.55), ("win", 83.7, 2 * up + 0.55), ("win", 86.2, 2 * up + 0.55)], e=[("shop", -104.0, 0.75), ("win", -104.0, up + 0.7), ("french", -106.8, up + 0.1, dict(tint=TEAL_)), ("win", -104.0, 2 * up + 0.55), ("win", -107.0, 2 * up + 0.55)], w=[("small", -104.6, 2 * up + 0.8)], base=("#ffffff", 1.25, "azulejo"), course=(up, 2 * up), corners="#e2d3b4", band="#e2d3b4")
    flat_roof(79.4, 88, -110, NZ1, T, rail=0.42, open_="we", floor_tint="#d9bda3", seed=9, spouts=2); parapet((87.86, NZ1), (87.86, -104.45), T, 0.42, 0.28); parapet((87.86, -106.35), (87.86, -110), T, 0.42, 0.28); wall((88, NZ0 - 0.4), (79.4, NZ0 - 0.4), Y3 - 0.1, T, [(3.8, 4.8, Y3, Y3 + 2.15)], tint="#f8f0e0", foot=Y3); d.block(79.4, 88, Y3 - 0.5, T, -110, NZ0); d.put("door_panel", (83.7, Y3, -110), math.pi, tint=TEAL_)
    d.put("balcony_iron_26", (83.7, y + up + 0.08, NZ1)); d.put("balcony_iron_16", (88, y + up + 0.08, -106.8), math.pi / 2); d.put("lamp_wall", (88, y + 2.7, -102.4), math.pi / 2); d.lamp((88.42, y + 2.6, -102.4)); letters("TORGHUSET", 0.4, (84.4, y + 5.72, NZ1 + 0.02), tint=NAVY, spread=1.3)
    box(80.2, 83.6, T, T + 2.5, -109.6, -106.6, "plaster", "#f8f0e0", 0.03, solid=True); d.put("door_plain_flat", (81.9, T, -106.6), 0.0, tint=TEAL_); hip(80.2, 83.6, -109.6, -106.6, T + 2.5, 0.9, over=0.3, seed=17); d.put("pot_agave", (86.9, T, -108.8)); d.put("bench_wood", (84.7, T, -103.0), tint="#7fae9c"); d.put("pot_herbs", (80.6, T + 0.49, -102.14)); downpipe(79.7, y + 0.06, T + 0.1, NZ1)

    # --- the cafe at the square: a terrace on its roof
    T2 = y + 5.65
    house(116, 128.6, T2, "#a9cdb0", s=[("arch", 117.6, 0.8), ("double", 120.0, 0.07, dict(tint="#c4622f")), ("arch", 122.4, 0.8), ("double", 124.8, 0.07, dict(tint="#c4622f")), ("arch", 127.1, 0.8), ("win", 117.6, up + 0.8), ("win", 120.0, up + 0.8), ("win", 122.4, up + 0.8), ("win", 124.8, up + 0.8), ("win", 127.1, up + 0.8)], w=[("double", -104.6, 0.07, dict(tint="#c4622f")), ("arch", -107.4, 0.8), ("win", -104.6, up + 0.8), ("win", -107.4, up + 0.8)], base=("#efe6d2", 0.7), shut="#c4622f", course=(up,), corners=WHITE_)
    flat_roof(116, 128.6, -110, NZ1, T2, rail=0.42, open_="e", floor_tint="#d5a98c", seed=10, spouts=3); d.put("awning_36_coral", (118.2, y + 3.0, NZ1)); d.put("awning_36_coral", (121.9, y + 3.0, NZ1)); d.put("awning_36_coral", (125.6, y + 3.0, NZ1)); letters("KAFÉ TORGET", 0.5, (122.3, y + 3.05, NZ1 + 0.02), tint="#7a3226", spread=1.1)
    for i, (x, z) in enumerate(((119.2, -104.2), (122.4, -107.4), (125.6, -104.2), (119.4, -108.0))):
        d.put("table_cafe", (x, T2, z)); d.put("chair_bistro", (x - 0.62, T2, z + 0.1), 1.4 + 0.2 * i, tint=("#d9a13b", "#c4622f", "#5d8a5a", "#f2e8d6")[i]); d.put("chair_bistro", (x + 0.6, T2, z - 0.15), -1.5 - 0.2 * i, tint=("#d9a13b", "#c4622f", "#5d8a5a", "#f2e8d6")[i])
        d.put("parasol_open" if i % 2 else "parasol_open_coral", (x, T2, z), 0.3 * i, tint=None if i % 2 == 0 else "#f0d9a0")
    d.put("planter_wood", (127.2, T2, -102.8), tint="#f2e8d6"); d.put("planter_wood", (117.2, T2, -102.8), tint="#f2e8d6"); bulbs((116.3, T2 + 2.9, -109.2), (128.3, T2 + 2.9, -102.4), 0.5, lamps=2, power=0.8); bulbs((116.3, T2 + 2.9, -102.4), (128.3, T2 + 2.9, -109.2), 0.5)
    for x, z in ((116.25, -109.3), (128.35, -102.3), (116.25, -102.3), (128.35, -109.3)):
        d.add(pole((x, T2, z), (x, T2 + 3.0, z), 0.04, colour("#e9dfc9"), sides=6), "painted", along=(0, 1, 0), small=False)

    # --- three chimneys
    house(131.4, 139.8, y + 5.7, "#d9925e", s=[("win", 133.0, 1.0), ("door", 135.6, 0.07, dict(tint="#2f4f6b")), ("win", 138.2, 1.0), ("win", 133.0, up + 0.85), ("win", 135.6, up + 0.85, dict(box=1)), ("win", 138.2, up + 0.85)], w=[("small", -104.6, up + 1.0)], base=("#cfc2ae", 0.6), shut="#2f4f6b", cornice=False, corners="#f0e2cb", course=(up,))
    gable(131.4, 139.8, NZ0, NZ1, y + 5.7, 1.95, axis="z", wall_tint="#d9925e", seed=19, ends_=(False, True)); d.put("window_round_flat", (135.6, y + 6.35, NZ1))
    for i, z in enumerate((-108.3, -105.9, -103.6)):
        chimney(135.6, z, y + 7.2, y + 8.5 + 0.25 * (i % 2), 0.72, 0.6, "plaster" if i == 1 else "brick", "#f3e6cf" if i == 1 else "#ffffff", pots=1 + i % 2)
    d.put("bench", (133.0, y + 0.06, -101.6), tint="#2f4f6b"); d.put("pot_fern", (136.7, y + 0.06, -101.4)); d.put("cat_bowl", (136.4, y + 0.06, -101.8)); d.put("bin", (139.4, y + 0.06, -101.5)); downpipe(131.65, y + 0.06, y + 5.5, NZ1)

    # --- pale green, a row of three balconies he can go along, its roof level with the street behind
    house(140, 150, ROOF, "#cfdcb4", s=[("double", 145, 0.07, dict(tint="#5d7f4e")), ("win", 142, 1.0), ("win", 148, 1.0), ("french", 141.8, up + 0.1, dict(tint=WHITE_)), ("french", 145, up + 0.1, dict(tint=WHITE_)), ("french", 148.2, up + 0.1, dict(tint=WHITE_))], base=("#e9dfc8", 0.6), shut="#5d7f4e", corners=WHITE_)
    flat_roof(140, 150, -110, NZ1, ROOF, open_="n", floor_tint="#d6bfa6", seed=11, spouts=2)
    for x in (141.8, 145, 148.2):
        balcony(x, y + up + 0.08, NZ1, 2.2)
    d.put("solar_panel", (141.6, ROOF, -108.0)); d.put("solar_panel", (142.9, ROOF, -108.0)); d.put("water_tank", (148.4, ROOF, -108.6)); d.put("chair_wood", (144.2, ROOF, -103.6), 0.1, tint="#c95b44"); d.put("guitar", (145.0, ROOF, -103.5), 0.2); d.put("planter_wood", (146.4, ROOF, -102.9), tint="#dfe6d2"); d.put("bicycle", (149.0, y + 0.06, -101.4), 1.5, tint="#c95b44"); d.put("pot_lemon", (143.5, y + 0.06, -101.3), 0.0, 0.9); downpipe(140.3, y + 0.06, ROOF + 0.1, NZ1)

    # --- a wooden house as at home, red with white corners and a glazed veranda
    wx0, wx1 = 150.2, 158.0
    house(wx0, wx1, y + 5.6, FALU, s=[("win", 151.5, up + 0.8, dict(shut=None)), ("win", 154.1, up + 0.95, dict(shut=None)), ("win", 156.7, up + 0.8, dict(shut=None)), ("win", 151.4, 1.0, dict(shut=None)), ("win", 156.8, 1.0, dict(shut=None))], e=[("win", -104.6, up + 0.8, dict(shut=None))], layer="painted", base=("#ffffff", 0.45, "stone_wall"), corners=WHITE_, course=())
    gable(wx0, wx1, NZ0, NZ1, y + 5.6, 2.3, layer="tin", tint="#8f9a97", pitch_=0.2, amp=0.018, wall_tint=FALU, wall_layer="painted", seed=21); veranda(154.1, NZ1, y)
    d.put("letter_box_wall", (152.3, y + 1.4, NZ1)); d.put("flag", (157.4, y + 3.4, NZ1)); chimney(152.4, -106.9, y + 6.9, y + 8.7); downpipe(150.5, y + 0.06, y + 5.45, NZ1); d.put("bench_wood", (157.0, y + 0.06, -101.6), tint=WHITE_)

    # --- the boarding house: three storeys of pink that used to be pinker
    T3 = y + 8.6
    house(158.2, 170.6, T3, "#e7a79a", s=[("arch", 160.2, 0.8), ("arch", 162.3, 0.8), ("double", 164.4, 0.07, dict(tint="#7d3f4b")), ("arch", 166.5, 0.8), ("arch", 168.6, 0.8), ("win", 160.2, up + 0.75), ("french", 164.4, up + 0.1, dict(tint=WHITE_)), ("win", 168.6, up + 0.75), ("win", 162.3, up + 0.75), ("win", 166.5, up + 0.75), ("win", 160.2, 2 * up + 0.7), ("win", 162.3, 2 * up + 0.7), ("win", 164.4, 2 * up + 0.7), ("win", 166.5, 2 * up + 0.7), ("win", 168.6, 2 * up + 0.7)], e=[("win", -104.2, up + 0.7), ("win", -107.0, up + 0.7), ("win", -104.2, 2 * up + 0.7), ("win", -107.0, 2 * up + 0.7)], w=[("win", -104.6, 2 * up + 0.7)], base=("#f1e6d3", 0.8), shut="#7d3f4b", course=(up, 2 * up), corners="#f6e8d8", band="#f6e8d8")
    hip(158.2, 170.6, NZ0, NZ1, T3, 2.0, seed=23); d.block(158.2, 170.6, Y3 - 0.5, T3, -110.0, NZ0); wall((170.6, NZ0 - 0.4), (158.2, NZ0 - 0.4), Y3 - 0.1, T3, [(4.0, 5.6, Y3, Y3 + 2.3), (1.2, 2.1, Y3 + 0.9, Y3 + 2.2), (9.0, 9.9, Y3 + 0.9, Y3 + 2.2)], tint="#e7a79a", foot=Y3); d.put("door_double", (165.8, Y3, -110), math.pi, tint="#7d3f4b"); d.put("window_tall", (168.95, Y3 + 0.9, -110), math.pi); d.put("window_tall_dark", (161.15, Y3 + 0.9, -110), math.pi)
    d.put("balcony_iron_26", (164.4, y + up + 0.08, NZ1)); letters("PENSIONAT MÅSEN", 0.55, (164.4, y + 2 * up + 0.12, NZ1 + 0.03), tint="#7d3f4b", spread=1.08); d.put("awning_24", (164.4, y + 2.95, NZ1), tint="#7d3f4b"); d.put("pot_palm", (163.0, y + 0.06, -101.3)); d.put("pot_palm", (165.8, y + 0.06, -101.3), 1.0, 1.05); d.put("bench", (160.6, y + 0.06, -101.6), tint="#7d3f4b"); d.put("chair_wicker", (168.0, y + 0.06, -101.4), -0.2); d.put("table_cafe", (168.9, y + 0.06, -101.3)); downpipe(158.5, y + 0.06, T3 - 0.1, NZ1); downpipe(170.3, y + 0.06, T3 - 0.1, NZ1)

    # --- the last house: low, white, a round look-out on its corner
    house(173.4, 183, y + 3.6, "#f6efdf", s=[("win", 175.0, 1.0), ("half", 177.4, 0.07, dict(tint=TEAL_)), ("win", 179.8, 1.0)], w=[("small", -104.4, 1.5)], base=("#e2b45c", 0.6), shut="#e2b45c")
    flat_roof(173.4, 183, NZ0, NZ1, y + 3.6, floor_tint="#d9c0a5", seed=12, spouts=2); d.put("hammock_posts", (176.4, y + 3.6, -106.0), 0.2); d.put("pot_agave", (181.4, y + 3.6, -103.0)); d.put("planter_stone", (175.0, y + 0.06, -101.4)); d.put("chair_wood", (178.6, y + 0.06, -101.5), -0.3, tint=TEAL_); d.put("net_heap", (181.2, y + 0.06, -101.2), 0.4); d.put("oars", (182.4, y + 0.06, NZ1))
    R = 1.9; cx, cz = 183.2, -104.6; d.add(lathe([(R, -1.0), (R, 8.6), (R + 0.12, 8.62), (R + 0.12, 8.8), (R, 8.82)], 20, colour("#f6efdf")).at(cx, y, cz), "plaster", small=False); drum(cx, cz, R + 0.05, y - 1, y + 6.9, n=12); d.add(lathe([(R + 0.02, 6.86), (0, 6.9)], 20, colour("#d6bda2")).at(cx, y, cz), "flag", small=False)
    for i in range(12):   # the wall round its top
        a, b = i / 12 * TAU, (i + 1) / 12 * TAU; hard_beam((cx + math.sin(a) * R, cz + math.cos(a) * R), (cx + math.sin(b) * R, cz + math.cos(b) * R), y + 6.9, y + 7.55, 0.3)


def veranda(x, z, y, w=2.9, deep=1.7, high=2.75):
    """A glazed porch, white, with small panes and a point on its roof: somebody was homesick."""
    x0, x1, z1 = x - w / 2, x + w / 2, z + deep; box(x0 - 0.1, x1 + 0.1, y - 0.2, y + 0.36, z, z1 + 0.08, "stone_wall", "#ffffff", 0.03, solid=True); t = colour(WHITE_)
    B = lambda a, b, w_=0.08, h_=0.08, small=True: d.add(beam(a, b, w_, h_, H.tone(t, 0.03), ch=0.008), "painted", along=np.subtract(b, a), small=small)
    for px in np.linspace(x0, x1, 5):
        B((px, y + 0.36, z1), (px, y + high, z1))
    for pz in np.linspace(z + 0.05, z1, 4):
        for px in (x0, x1):
            B((px, y + 0.36, pz), (px, y + high, pz))
    for yy in (0.42, 1.15, 1.62, 2.1, high - 0.05):
        B((x0, y + yy, z1), (x1, y + yy, z1), 0.06, 0.07); B((x0, y + yy, z), (x0, y + yy, z1), 0.06, 0.07); B((x1, y + yy, z), (x1, y + yy, z1), 0.06, 0.07)
    for a, b in (((x0, z1), (x1, z1)), ((x1, z1), (x1, z)), ((x0, z), (x0, z1))):
        A, B_, L, u, o = side(a, b); d.add(Geo([(a[0], y + 0.4, a[1]), (b[0], y + 0.4, b[1]), (b[0], y + 1.12, b[1]), (a[0], y + 1.12, a[1])], [(0, 1, 2), (0, 2, 3)], (o[0], 0, o[1]), t), "painted", along=(0, 1, 0)); d.add(Geo([(a[0], y + 1.15, a[1]), (b[0], y + 1.15, b[1]), (b[0], y + high, b[1]), (a[0], y + high, a[1])], [(0, 1, 2), (0, 2, 3)], (o[0], 0, o[1]), colour("#cfe3e2")), "metal", mat="glass", glow=0.35)
    d.block(x0, x1, y, y + high, z, z1, "wood"); hip(x0, x1, z, z1 + 0.02, y + high, 0.75, over=0.22, layer="tin", tint="#8f9a97", pitch_=0.2, amp=0.016, rafters=False, gutter=False, seed=31)
    d.add(lathe([(0.05, 0), (0.09, 0.1), (0.03, 0.2), (0.012, 0.55)], 8, t).at(x, y + high + 0.86, z + deep / 2), "painted", small=True); d.put("doorstep", (x, y + 0.06, z1 + 0.08)); d.lamp((x, y + 2.3, z + deep / 2), power=0.9)
    d.put("pot_geranium", (x0 + 0.4, y + 0.37, z1 - 0.4)); d.put("chair_wood", (x1 - 0.6, y + 0.37, z + 0.8), -0.5, tint=WHITE_)


# ======================================================================
# the square, and the big tree on it
# ======================================================================

def limb(path, r0, r1, seed, sides=9, tint="#a89478"):
    p = np.asarray(path, float); s = np.linspace(0, 1, len(p)); t = np.linspace(0, 1, 9); q = np.stack([np.interp(t, s, p[:, j]) for j in range(3)], 1)
    for _ in range(2):   # rounder than three points are
        q[1:-1] = (q[:-2] + 2 * q[1:-1] + q[2:]) / 4
    q += np.stack([vnoise(np.stack([t * 3 + seed, t * 0 + j, t * 0], 1), seed) for j in (1, 5, 9)], 1) * 0.12 * np.sin(np.pi * t)[:, None]; r = r0 + (r1 - r0) * t ** 0.8
    a = np.arange(sides) / sides * TAU; wob = 1 + 0.12 * np.sin(a * 3 + seed) + 0.06 * np.sin(a * 5 + 2 * seed); prof = np.stack([np.cos(a) * wob, np.sin(a) * wob], 1)
    d.add(sweep(q, (prof, unit(prof)), colour(tint) * 0.95, scale=r, cap=(False, True)), "bark", along=(0, 1, 0), small=False); return q


def big_tree(x, z, y):
    """An almond as old as the town. The children's swing hangs from it, and one can sit in it."""
    root = np.array([x, y - 0.3, z]); fork = [np.array([x + 0.25, y + 3.0, z - 0.1]), np.array([x - 0.35, y + 2.6, z + 0.2])]; limb([root, root + [0.05, 1.6, 0], fork[0]], 0.85, 0.52, 1, 13); limb([root + [-0.3, 0, 0.2], root + [-0.35, 1.5, 0.2], fork[1]], 0.6, 0.42, 2, 11)
    for i in range(7):   # roots that hold the ground
        a = i / 7 * TAU + 0.3; u = np.array([math.sin(a), 0, math.cos(a)]); limb([root + u * 0.35 + [0, 1.0, 0], root + u * 0.85 + [0, 0.5, 0], root + u * 1.7 + [0, 0.22, 0]], 0.3, 0.08, 10 + i, 7)
    drum(x, z, 0.78, y - 0.3, y + 3.2, "wood", 8)
    tips = []
    for i, (f, a, L, h) in enumerate(((0, 0.2, 5.2, 3.6), (0, 1.5, 5.6, 2.9), (0, 2.7, 4.6, 4.3), (1, 3.7, 5.4, 3.0), (1, 4.8, 5.0, 3.8), (0, 5.7, 5.3, 3.3), (1, 3.2, 2.4, 5.6), (0, 0.9, 2.2, 6.2))):
        u = np.array([math.sin(a), 0, math.cos(a)]); s = fork[f]; m = s + u * L * 0.45 + [0, h * 0.62, 0]; e = s + u * L + [0, h, 0]; q = limb([s - [0, 0.3, 0], s + u * 0.4 + [0, 0.5, 0], m, e], 0.36, 0.09, 20 + i, 8); tips.append(e)
        for j, (k, da) in enumerate(((4, 0.7), (5, -0.8), (7, 0.5))):
            b = q[k]; v = np.array([math.sin(a + da), 0, math.cos(a + da)]); c = b + v * L * 0.42 + [0, 1.1 + 0.3 * j, 0]; limb([b, (b + c) / 2 + [0, 0.25, 0], c], 0.13, 0.04, 40 + 3 * i + j, 6); tips.append(c)
        if i < 6:   # the thick ones hold him
            a_, b_ = q[2], q[6]; w = unit(np.cross(b_ - a_, (0, 1, 0))) * 0.2; P = [p + s_ * w + [0, h_, 0] for p in (a_, b_) for s_ in (-1, 1) for h_ in (-0.15, 0.2)]; solid_faces(P, [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (1, 5, 7), (1, 7, 3), (0, 2, 6), (0, 6, 4), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6)], "wood")
    # an almond keeps a few red leaves all year
    green = ("#8fb45a", "#79a24a", "#6b9444", "#a6c46c", "#5f8a3e", "#79a24a", "#8fb45a", "#6b9444", "#c9774a")
    for i, e in enumerate(tips):
        crown(e + [0, 0.35, 0], (1.7, 0.9, 1.7), 11, green, 1.25, seed=300 + i)
    for i, (dx, dy, dz, r) in enumerate(((0, 7.6, 0, 2.6), (2.4, 7.0, 1.8, 2.0), (-2.3, 6.8, 1.6, 2.0), (-1.6, 7.0, -2.2, 2.0), (2.0, 7.2, -2.0, 2.0))):
        crown((x + dx, y + dy, z + dz), (r, 1.0, r), 16, green[:8], 1.35, seed=360 + i, shell=0.3)
    # the ring one sits on, tiles down its side
    R = 2.5; d.add(lathe([(R, -0.3), (R, 0.40)], 26, colour("#ffffff")).at(x, y, z), "azulejo", small=False); d.add(lathe([(R + 0.06, 0.40), (R + 0.06, 0.48), (R + 0.03, 0.5), (R - 0.40, 0.5), (R - 0.43, 0.46), (R - 0.43, 0.2)], 26, colour(STONE)).at(x, y, z), "flag", small=False); e = np.arange(26) / 26 * TAU; P = np.stack([x + np.sin(e) * (R - 0.4), np.full(26, y + 0.36), z + np.cos(e) * (R - 0.4)], 1); d.add(Geo(np.concatenate([P, [(x, y + 0.45, z)]]), [(i, (i + 1) % 26, 26) for i in range(26)], (0, 1, 0), colour("#a08160")), "forest", small=False); drum(x, z, R + 0.05, y - 0.3, y + 0.5, n=16)
    # the swing
    q = np.array([x + 3.3, y + 4.95, z + 2.2])
    for s in (-0.22, 0.22):
        d.add(rope([q + [s, 0.3, 0], q + [s, -4.3, 0]], 0.014, colour("#d8bd8a"), 5), "rope", along=(0, 1, 0), small=True)
    box(q[0] - 0.3, q[0] + 0.3, q[1] - 4.36, q[1] - 4.31, q[2] - 0.12, q[2] + 0.12, "timber", OAK, 0.01); d.put("lantern_hang", (x - 2.2, y + 4.3, z + 2.0)); d.lamp((x - 2.2, y + 3.85, z + 2.0), power=1.0); d.put("lantern_hang", (x + 1.6, y + 4.6, z - 2.6)); d.lamp((x + 1.6, y + 4.15, z - 2.6), power=1.0)


def torget():
    y = Y2; big_tree(93.0, -87.2, y)
    # the pavement's pattern: rings of dark stones round the fountain
    fx, fz = 102.0, -89.4
    for r0, r1, t in ((3.0, 3.5, "#8f8678"), (5.2, 5.5, "#a4998a"), (7.0, 7.2, "#8f8678")):
        k = 48; e = np.linspace(0, TAU, k + 1); P = np.concatenate([np.stack([fx + np.sin(e) * r, np.full(k + 1, y + 0.006), fz + np.cos(e) * r], 1) for r in (r0, r1)]); i = np.arange(k); d.add(Geo(P, np.concatenate([np.stack([i, i + 1, i + k + 2], 1), np.stack([i, i + k + 2, i + k + 1], 1)]), (0, 1, 0), colour(t)), "cobble", small=False)
    d.put("fountain", (fx, y, fz), 0.2); drum(fx, fz, 1.72, y - 0.2, y + 0.5, n=8)
    tables = ((110.6, -98.9), (113.6, -99.4), (111.0, -95.4), (114.2, -95.6), (110.8, -91.8), (114.0, -91.9)); cols = ("#d9a13b", "#2f8a84", "#c4622f", "#5d8a5a", "#7f9fb8", "#f2e8d6")
    for i, (x, z) in enumerate(tables):
        yy = y + (0.06 if z < -100.8 else 0.0); d.put("table_cafe", (x, yy, z), 0.4 * i); n = 2 + i % 3
        for j in range(n):
            a = 0.6 * i + j / n * TAU; d.put("chair_wicker" if i % 3 == 1 else "chair_bistro", (x + math.sin(a) * 0.68, yy, z + math.cos(a) * 0.68), a + math.pi + H.g(0.12), tint=None if i % 3 == 1 else cols[i])
        if i not in (1, 4):
            d.put(("parasol_open_coral", "parasol_open", "parasol_open_sea")[i % 3], (x, yy, z), 0.7 * i, tint="#f0d9a0" if i % 3 == 1 else None)
        if i % 2 == 0:
            d.put("cups" if i % 4 == 0 else "bottles", (x + 0.05, yy + 0.75, z), 0.5 * i)
    for i, (x, z, a, n) in enumerate(((89.6, -81.6, 0.03, "market_stall"), (93.3, -81.9, -0.05, "market_stall_sea"), (110.6, -81.8, 0.04, "market_stall"), (114.3, -81.5, -0.06, "market_stall_sea"))):
        d.put(n, (x, y, z), math.pi + a)
        for j, g in enumerate((("crate_oranges", "crate_lemons", "crate_greens"), ("crate_fish", "crate_fish", "basket"), ("crate_bread", "basket_fruit", "crate_bottles"), ("crate_greens", "pot_herbs", "crate_lemons"))[i]):
            d.put(g, (x - 0.72 + j * 0.72, y + 0.86, z - 0.45), math.pi + H.g(0.1))
        d.put(("crate", "crate_fish", "sack_open", "crate_oranges")[i], (x + 1.55, y, z - 0.3), H.u(0, 3)); d.lamp((x, y + 2.0, z - 0.3), power=0.7, size=0.2)
    d.put("sacks", (91.6, y, -80.9), 0.4); d.put("handcart", (112.4, y, -79.7), 1.35); d.put("barrel", (88.0, y, -80.6)); d.put("basket", (112.3, y, -83.0), 0.5)
    for x, z in ((97.0, -92.9), (107.2, -92.9), (97.0, -82.2), (107.2, -82.2)):
        d.put("lamp_post_double", (x, y, z), 0.0); d.lamp((x - 0.6, y + 3.3, z), power=1.0); d.lamp((x + 0.6, y + 3.3, z), power=1.0)
    for x, z, a in ((98.7, -86.0, 0.8), (105.3, -86.0, -0.8), (98.9, -93.0, 2.3)):
        d.put("bench", (x, y, z), a, tint="#5d8a7a")
    d.put("flag_pole", (108.9, y, -79.6), 0.0); d.put("pot_palm", (96.9, y, -80.0), 0.3); d.put("pot_palm", (107.1, y, -80.0), 1.3); d.put("cat_bowl", (95.9, y, -88.0))
    # strings of lights from the corner houses to the lamp posts, over the tables
    bulbs((88.1, y + 5.6, -102.0), (97.0, y + 4.0, -92.9), 0.7, lamps=1); bulbs((97.0, y + 4.0, -92.9), (107.2, y + 4.0, -92.9), 0.6, lamps=1); bulbs((107.2, y + 4.0, -92.9), (116.0, y + 5.4, -101.8), 0.7, lamps=2); bulbs((107.2, y + 4.0, -92.9), (107.2, y + 4.0, -82.2), 0.6, lamps=1); bulbs((97.0, y + 4.0, -82.2), (107.2, y + 4.0, -82.2), 0.6, lamps=1)
    flags((88.0, y + 8.0, -102.0), (116.0, y + 5.0, -102.0), 1.2)
    # the line over the square: a step up, a gap in the wall, and go. It begins a little out in the air, on an arm, so that his feet are clear of the roof
    T, C = Y2 + 8.45, Y2 + 5.65; a, b = (88.5, T + 0.42 + 2.2, -105.4), (117.6, C + 2.7, -106.2); d.line("zip", a, b); d.add(rope(np.linspace(a, b, 12), 0.016, colour("#55524e"), 6), "metal", small=False)
    box(86.1, 88.06, T, T + 0.42, -106.3, -104.5, "timber", "#c2a074", 0.03, solid=True, along=(0, 0, 1))
    for e in (-0.95, 0.95):
        d.add(pole((87.4, T, a[2] + e), (87.5, a[1] + 0.22, a[2] + e * 0.2), 0.07, colour(OAK), sides=7), "timber", along=(0, 1, 0), small=False); d.add(pole((86.2, T, a[2] + e * 0.9), (87.5, a[1] + 0.1, a[2] + e * 0.2), 0.05, colour(OAK), sides=6), "timber", along=(0, 1, 0), small=False); d.add(pole((117.65, C, b[2] + e * 0.8), (117.65, b[1] + 0.15, b[2] + e * 0.12), 0.07, colour(OAK), sides=7), "timber", along=(0, 1, 0), small=False)
    d.add(beam((87.3, a[1] + 0.16, a[2]), (88.62, a[1] + 0.12, a[2]), 0.12, 0.14, colour(OAK)), "timber", along=(1, 0, 0), small=False); d.add(lathe([(0.07, -0.03), (0.09, 0), (0.07, 0.03)], 9, colour(IRON_)).xf(RX(math.pi / 2), (a[0], a[1] + 0.02, a[2])), "metal", small=True); d.add(rope([(117.65, b[1], b[2]), (119.4, C, b[2])], 0.012, colour("#55524e"), 5), "metal", small=False)


# ======================================================================
# Storgatan, the south side: low houses, and the sea between them
# ======================================================================
SF = -92.4


def south():
    y = Y2
    # --- the net shed by the gate: stone, tin, half sunk in its nets
    x0, x1, z0, z1 = -43, -31, SF, -84.6; top = y + 2.9
    P = facade((x1, z0), (x0, z0), y - 0.6, top, [("plain", 3.0, y + 0.06, dict(tint=TEAL_)), ("small", 6.4, y + 1.2), ("small", 9.4, y + 1.2)], "#ffffff", None, "stone_wall", y, TEAL_)
    wall((x0, z0), (x0, z1), y - 0.6, top, [(3.0, 3.6, y + 1.2, y + 2.1)], "stone_wall", "#ffffff"); d.put("window_small_dark", (x0, y + 1.2, z0 + 3.3), -math.pi / 2); wall((x1, z1), (x1, z0), y - 0.6, top, [], "stone_wall", "#ffffff")
    facade((x0, z1), (x1, z1), y - 0.6, top, [("garage", 3.4, y + 0.06, dict(tint=TEAL_, lamp=True)), ("plain", 8.6, y + 0.06, dict(tint="#d99f36", lamp=False))], "#ffffff", None, "stone_wall", y); d.block(x0, x1, y - 0.8, top, z0, z1, "stone")
    gable(x0, x1, z0, z1, top, 1.55, layer="tin", tint="#b9c4c0", pitch_=0.2, amp=0.018, wall_tint=FALU, wall_layer="painted", seed=41); d.put("net_rack", (-36.0, y, -82.9), 0.1); d.put("net_heap", (-33.0, y, -83.0), 0.8); d.put("crab_pots", (-31.9, y, -83.6), -0.3); d.put("buoy_ball", (-42.2, y, -83.8), tint="#e26c50"); d.put("buoy_spar", (-42.8, y, -83.2)); d.put("fish_boxes", (-40.8, y, -83.2), 1.5); d.put("oars", (-35.3, y, z1), 0.0); d.put("lifebuoy", (-35.8, y + 1.7, z0), math.pi)
    sign("NÄTBODEN", (-37.6, y + 2.42, z0 - 0.02), 3.0, 0.42, math.pi, board="#f1e7d2", tint=NAVY)

    # --- Saluhallen: a roof on eight pillars and the morning's catch under it. One sees the sea straight through
    x0, x1, z0, z1 = -14.5, 1.1, SF + 0.2, -83.6; top = y + 3.3; W = 0.55; floor(x0 - 0.3, x1 + 0.3, z0 - 0.2, z1 + 0.3, y + 0.10, "flag", "#e9ddc6", seed=44, thick=0.3, edge=True)
    n = 4; bay = (x1 - x0) / n
    for a, b in (((x1, z0), (x0, z0)), ((x0, z1), (x1, z1))):
        L = x1 - x0; hs = [(bay * i + W / 2 + (W / 2 if i == 0 else 0), bay * (i + 1) - W / 2 - (W / 2 if i == n - 1 else 0), y, y + 2.85, 1.2) for i in range(n)]; wall(a, b, y - 0.3, top, hs, "plaster", "#f2dcae", W, inside="#f2dcae", foot=y + 0.1, reveal="#f7eeda")
        hard_wall(a, b, y - 0.3, top, [(h[0], h[1], y - 0.3, y + 2.4) for h in hs], W)
    for a, b in (((x1, z1), (x1, z0)), ((x0, z0), (x0, z1))):
        L = z1 - z0; hs = [(W, L / 2 - W / 2, y, y + 2.85, 1.2), (L / 2 + W / 2, L - W, y, y + 2.85, 1.2)]; wall(a, b, y - 0.3, top, hs, "plaster", "#f2dcae", W, inside="#f2dcae", foot=y + 0.1, reveal="#f7eeda"); hard_wall(a, b, y - 0.3, top, [(h[0], h[1], y - 0.3, y + 2.4) for h in hs], W)
    hip(x0, x1, z0, z1, top, 2.0, over=0.6, seed=45); X = np.linspace(x0 + W, x1 - W, 8)
    for x in X:   # its timbers, seen from below
        d.add(beam((x, top - 0.1, z0 + 0.2), (x, top - 0.1, z1 - 0.2), 0.16, 0.2, H.tone(colour(OAK) * 0.9, 0.1)), "timber", along=(0, 0, 1), small=False)
    d.add(beam((x0 + 0.4, top + 0.05, (z0 + z1) / 2), (x1 - 0.4, top + 0.05, (z0 + z1) / 2), 0.2, 0.26, colour(OAK) * 0.85), "timber", along=(1, 0, 0), small=False)
    # its name stands on the edge of the roof: on the wall under it nobody would ever read it
    for tx, w_, hh, z_, yw, bo, ti in (("SALUHALLEN", 5.2, 0.66, z0 - 0.46, math.pi, "#8c3b2c", "#f7eeda"), ("FISK · FRUKT · KAFFE", 5.4, 0.5, z1 + 0.46, 0.0, "#2f6f8a", "#f7eeda")):
        o = 1 if yw == 0.0 else -1; ym = y + 3.13 + hh / 2; m = (x0 + x1) / 2; sign(tx, (m, ym, z_), w_, hh, yw, board=bo, tint=ti, size=hh * 0.66, frame="#f2dcae"); d.block(m - w_ / 2, m + w_ / 2, ym - hh / 2, ym + hh / 2, z_ - 0.03, z_ + 0.05, "wood")
        for e in (-0.42, 0.0, 0.42):
            d.add(rope([(m + w_ * e, ym + hh * 0.2, z_), (m + w_ * e, y + 3.34, z_ - o * 0.62)], 0.018, colour(IRON_), 5), "metal", small=True)
    for i, (x, z, a) in enumerate(((-11.6, -89.6, 0), (-8.8, -89.6, 0), (-3.4, -89.7, 0.0))):   # the stone tables
        box(x - 1.15, x + 1.15, y + 0.1, y + 0.82, z - 0.42, z + 0.42, "azulejo" if i < 2 else "plaster", "#ffffff", 0.02, solid=True); box(x - 1.25, x + 1.25, y + 0.82, y + 0.92, z - 0.52, z + 0.52, "flag", "#e7e2d8", 0.02, solid=True)
        for j in range(3):
            d.put(("crate_fish", "crate_fish", ("crate_oranges", "crate_greens", "basket_fruit")[j])[i], (x - 0.75 + 0.75 * j, y + 0.92, z), H.g(0.12))
    d.put("fish_scales", (-10.2, top - 0.2, -89.6)); d.put("lamp_hang", (-10.2, top - 0.2, -88.0), tint="#2f6f8a"); d.lamp((-10.2, y + 2.2, -88.0), power=1.3); d.put("lamp_hang", (-3.4, top - 0.2, -88.0), tint="#2f6f8a"); d.lamp((-3.4, y + 2.2, -88.0), power=1.3)
    d.put("crate_stack", (-13.4, y + 0.1, -87.0), 0.4); d.put("barrel", (-13.5, y + 0.1, -85.9)); d.put("sack_open", (-1.2, y + 0.1, -90.4)); d.put("sack", (-0.5, y + 0.1, -90.2), 0.7); d.put("table_wood", (-5.6, y + 0.1, -85.4), 0.05); d.put("bench_wood", (-5.6, y + 0.1, -84.7)); d.put("bench_wood", (-5.6, y + 0.1, -86.1)); d.put("cups", (-5.2, y + 0.84, -85.4)); d.put("bucket", (-12.4, y + 0.1, -90.6)); d.put("cat_bowl", (-7.2, y + 0.1, -90.3)); d.put("blackboard", (-7.0, y + 0.06, -93.2), math.pi)

    # --- the shoemaker's: one storey and a half, its gable to the sea
    x0, x1, z0, z1 = 31, 41, SF, -83.4; top = y + 3.3
    facade((x1, z0), (x0, z0), y - 0.6, top, [("shop", 2.4, y + 0.75), ("plain", 4.9, y + 0.06, dict(tint="#8a3f35")), ("win", 7.6, y + 1.0)], "#cfe0d2", WHITE_, foot=y, shut="#8a3f35", base=("#7a9d8a", 0.7)); facade((x0, z1), (x1, z1), y - 0.6, top, [("win", 2.2, y + 1.0), ("half", 5.0, y + 0.06, dict(tint="#8a3f35")), ("win", 7.8, y + 1.0, dict(box=1))], "#cfe0d2", WHITE_, foot=y, shut="#8a3f35", base=("#7a9d8a", 0.7))
    facade((x1, z1), (x1, z0), y - 0.6, top, [("win", 4.4, y + 1.0)], "#cfe0d2", WHITE_, foot=y, shut="#8a3f35", base=("#7a9d8a", 0.7)); facade((x0, z0), (x0, z1), y - 0.6, top, [("small", 5.6, y + 1.2)], "#cfe0d2", WHITE_, foot=y, shut="#8a3f35", base=("#7a9d8a", 0.7)); d.block(x0, x1, y - 0.8, top, z0, z1, "plaster")
    gable(x0, x1, z0, z1, top, 2.7, axis="z", wall_tint="#cfe0d2", seed=47); d.put("window_tall_flat", (36, top + 0.35, z1)); d.put("shutters_tall_open", (36, top + 0.35, z1 + 0.05), tint="#8a3f35"); d.put("window_round_flat", (36, top + 0.6, z0), math.pi); hanging_sign("Skor", (40.6, y + 2.9, z0), math.pi, board="#8a3f35", tint="#f4e2bd"); chimney(33.2, -87.0, top + 0.8, top + 2.9, 0.62, 0.62, pots=1)
    d.put("bench_wood", (33.6, y, -82.9), tint="#8a3f35"); d.put("pot_geranium", (34.9, y, -82.8)); d.put("chair_wood", (38.7, y, -82.7), 0.3, tint="#e9dcc0"); d.put("table_cafe", (39.6, y, -82.6)); d.put("ladder_3", (41.12, y, -86.4), math.pi / 2); d.line("ladder", (41.28, y + 0.1, -86.4), (41.28, y + 3.05, -86.4), yaw=-math.pi / 2); d.put("bin_ash", (30.5, y, -90.8)); d.put("crate_stack", (30.4, y, -88.6), 1.4)

    # --- bicycles: low, a flat roof with a mat in the sun (the long line from the tower goes over it)
    x0, x1, z0, z1 = 56, 65, SF, -84.2; top = y + 3.0
    facade((x1, z0), (x0, z0), y - 0.6, top, [("garage", 2.6, y + 0.06, dict(tint="#3f7f86", lamp=True)), ("win", 5.4, y + 1.0), ("plain", 7.6, y + 0.06, dict(tint="#3f7f86", lamp=False))], "#efc9a0", WHITE_, foot=y, shut="#3f7f86", base=("#3f7f86", 0.6)); facade((x0, z1), (x1, z1), y - 0.6, top, [("win", 1.6, y + 1.0), ("half", 7.7, y + 0.06, dict(tint="#3f7f86"))], "#efc9a0", WHITE_, foot=y, shut="#3f7f86", base=("#3f7f86", 0.6))
    facade((x1, z1), (x1, z0), y - 0.6, top, [("small", 4.0, y + 1.2)], "#efc9a0", WHITE_, foot=y, shut="#3f7f86", base=("#3f7f86", 0.6)); facade((x0, z0), (x0, z1), y - 0.6, top, [], "#efc9a0", WHITE_, foot=y, base=("#3f7f86", 0.6)); d.block(x0, x1, y - 0.8, top, z0, z1, "plaster"); flat_roof(x0, x1, z0, z1, top, rail=0.3, floor_tint="#d3b59c", seed=49, spouts=2)
    sign("CYKEL & MOPED", (60.9, y + 2.66, z0 - 0.02), 3.6, 0.45, math.pi, board="#3f7f86", tint="#f4e2bd"); d.put("bicycle_lean", (x0, y, -88.4), -math.pi / 2, tint="#c4622f"); d.put("moped_flak", (64.2, y + 0.06, -93.6), 1.7, tint="#d9a13b"); [d.put("bicycle", (56.7 + 0.72 * i, y, -82.95 + 0.06 * (i % 2)), 0.16 + 0.05 * i, tint=t) for i, t in enumerate(("#5d8a5a", "#e9b44c", "#4d86ad"))]; d.put("fender_tyre", (65.0, y + 1.7, -90.0), math.pi / 2); d.put("fender_tyre", (62.45, y + 1.95, z1)); d.put("tool_box", (62.2, y, -83.8), 0.2); d.put("stool", (62.9, y, -83.0), 0.5); d.put("rug", (59.2, top, -87.6), 1.2); d.put("deck_chair", (61.4, top, -86.2), 0.2); d.put("water_tank_low", (63.6, top, -91.0)); d.put("crate_big", (55.3, y, -86.6), 0.05)

    # --- a pergola: shade, a chess table, the best nothing in town
    x0, x1, z0, z1 = 67.5, 83.5, -91.4, -84.0
    for x in np.linspace(x0, x1, 5):
        for z in (z0, z1):
            box(x - 0.24, x + 0.24, y - 0.2, y + 0.5, z - 0.24, z + 0.24, "stone_wall", "#ffffff", 0.03); d.add(lathe([(0.17, 0.5), (0.15, 0.6), (0.14, 2.7), (0.2, 2.8), (0.2, 2.9)], 12, colour("#f3ead8")).at(x, y, z), "plaster", small=False); drum(x, z, 0.24, y - 0.2, y + 2.9, n=8)
        d.add(beam((x, y + 3.0, z0 - 0.7), (x, y + 3.0, z1 + 0.7), 0.14, 0.2, H.tone(colour(OAK), 0.08)), "timber", along=(0, 0, 1), small=False); d.block(x - 0.09, x + 0.09, y + 2.9, y + 3.1, z0 - 0.7, z1 + 0.7, "wood")
    for z in np.linspace(z0 - 0.4, z1 + 0.4, 9):
        d.add(beam((x0 - 0.7, y + 3.14, z), (x1 + 0.7, y + 3.14, z), 0.07, 0.09, H.tone(colour(OAK), 0.1), segs=2), "timber", along=(1, 0, 0), small=False)
    for i, (x, z) in enumerate(((68.5, -90.5), (71.0, -88.0), (74.5, -90.0), (77.5, -86.5), (80.5, -89.0), (82.5, -85.5), (69.5, -85.0), (73.8, -85.6), (78.6, -90.6))):
        crown((x, y + 3.3, z), (1.75, 0.32, 1.55), 18, ("#8fb45a", "#79a24a", "#6b9444"), 1.05, seed=700 + i, shell=0.1, flower=("bougain_a",), share=0.45, lie=0.8)
    bougainvillea([(67.5, y + 0.6, -84.0), (67.6, y + 2.6, -84.0), (68.6, y + 3.2, -84.1)], 0.5, 120, seed=9, trunk=(67.45, y, -83.75)); bougainvillea([(83.4, y + 0.8, -91.4), (83.4, y + 2.8, -91.3), (82.0, y + 3.2, -91.0)], 0.5, 120, seed=10, trunk=(83.7, y, -91.6))
    d.put("table_wood", (75.4, y, -88.0), 0.1); d.put("bench_wood", (75.3, y, -87.2), 0.1); d.put("bench_wood", (75.5, y, -88.8), 0.1); d.put("bench", (70.6, y, -84.6), 0.0, tint="#7fae9c"); d.put("bench", (80.4, y, -84.6), 0.0, tint="#d9a13b"); d.put("bottles", (75.8, y + 0.75, -88.0)); d.put("planter_stone", (78.6, y, -91.3), math.pi)

    # --- the harbour office: white and blue, a small tower with a light in it
    x0, x1, z0, z1 = 119, 127.6, SF, -84.0; top = y + 5.5; up = 2.95
    for a, b, L in (((x1, z0), (x0, z0), [("door", 4.3, y + 0.06, dict(tint=NAVY)), ("win", 1.7, y + 1.0), ("win", 6.9, y + 1.0), ("win", 1.7, y + up + 0.8), ("win", 4.3, y + up + 0.8), ("win", 6.9, y + up + 0.8)]), ((x0, z1), (x1, z1), [("double", 4.3, y + 0.06, dict(tint=NAVY)), ("win", 1.6, y + 1.0), ("win", 7.0, y + 1.0), ("win", 1.6, y + up + 0.8), ("french", 4.3, y + up + 0.1, dict(tint=WHITE_)), ("win", 7.0, y + up + 0.8)]), ((x1, z1), (x1, z0), [("win", 2.4, y + 1.0), ("win", 6.0, y + up + 0.8)]), ((x0, z0), (x0, z1), [("win", 6.0, y + 1.0), ("win", 2.4, y + up + 0.8)])):
        facade(a, b, y - 0.6, top, L, "#f7f2e6", WHITE_, foot=y, shut=NAVY, base=(NAVY, 0.6))
    d.block(x0, x1, y - 0.8, top, z0, z1, "plaster"); hip(x0, x1, z0, z1, top, 1.9, seed=51); d.put("balcony_wood_26", (123.3, y + up + 0.08, z1), tint=WHITE_); letters("HAMNKONTORET", 0.4, (123.3, y + up - 0.32, z1 + 0.02), tint=NAVY, spread=1.12); letters("HAMNKONTORET", 0.36, (123.3, y + up - 0.32, z0 - 0.02), math.pi, tint=NAVY, spread=1.12)
    cx, cz, t = 123.3, -88.2, top + 1.2; box(cx - 1.1, cx + 1.1, t, t + 1.9, cz - 1.1, cz + 1.1, "painted", "#f7f2e6", 0.03, solid=True, along=(0, 1, 0)); box(cx - 1.2, cx + 1.2, t + 1.9, t + 2.0, cz - 1.2, cz + 1.2, "painted", NAVY, 0.02)
    for a in range(4):
        M = RY(a * math.pi / 2); d.put("window_small_flat", tuple(np.array([cx, t + 0.75, cz]) + M @ np.array([0, 0, 1.1])), a * math.pi / 2)
    hip(cx - 1.1, cx + 1.1, cz - 1.1, cz + 1.1, t + 2.0, 0.9, over=0.22, layer="tin", tint="#7d8f93", pitch_=0.2, amp=0.014, rafters=False, gutter=False, seed=52); d.lamp((cx, t + 1.2, cz + 1.6), power=0.6); d.add(rope([(cx, t + 2.9, cz), (cx, t + 4.2, cz)], 0.02, colour(IRON_), 5), "metal"); d.add(beam((cx - 0.5, t + 3.9, cz), (cx + 0.6, t + 3.9, cz), 0.03, 0.16, colour("#c9a03c")), "metal", small=False)
    d.put("bollard", (120.2, y, -82.6)); d.put("anchor", (126.4, y, z1), 0.0); d.put("bench", (121.6, y, -83.2), tint=NAVY); d.put("telescope", (127.4, y, -79.4), 0.4)

    # --- the smokehouse and its yard
    x0, x1, z0, z1 = 137, 142.6, SF, -86.4; top = y + 2.7
    for a, b, L in (((x1, z0), (x0, z0), [("plain", 2.8, y + 0.06, dict(tint="#3c3a38")), ("small", 4.6, y + 1.2)]), ((x0, z1), (x1, z1), [("half", 1.6, y + 0.06, dict(tint="#3c3a38"))]), ((x1, z1), (x1, z0), []), ((x0, z0), (x0, z1), [])):
        facade(a, b, y - 0.6, top, L, "#ffffff", None, "stone_wall", y, "#3c3a38")
    d.block(x0, x1, y - 0.8, top, z0, z1, "stone"); gable(x0, x1, z0, z1, top, 1.7, wall_tint="#ffffff", wall_layer="stone_wall", seed=54); chimney(141.4, -89.4, top + 0.9, top + 3.6, 0.8, 0.8, "brick", pots=0); d.put("fish_rack", (135.0, y, -84.6), 0.05); d.put("fish_rack", (138.6, y, -83.6), -0.04); d.put("fish_rack", (142.4, y, -84.2), 0.06); d.put("barrel", (143.2, y, -87.0)); d.put("barrel", (143.4, y, -87.8), 1.0); d.put("fish_boxes", (136.4, y, -90.2), 0.3); hanging_sign("Rökt", (137.4, y + 2.45, z0), math.pi, board="#3c3a38", tint="#efd9a4"); d.put("bench_wood", (140.4, y, -85.9)); d.put("crate_fish", (141.5, y, -85.8), 0.4)

    # --- the net loft: wood on a stone foot, open above
    x0, x1, z0, z1 = 157, 167.4, SF, -84.4; mid = y + 2.75; top = y + 5.4
    for a, b, L in (((x1, z0), (x0, z0), [("garage", 2.6, y + 0.06, dict(tint="#8a5a3c", lamp=True)), ("small", 5.4, y + 1.2), ("plain", 8.0, y + 0.06, dict(tint="#8a5a3c", lamp=False))]), ((x0, z1), (x1, z1), [("small", 2.0, y + 1.2), ("half", 5.2, y + 0.06, dict(tint="#8a5a3c")), ("small", 8.4, y + 1.2)]), ((x1, z1), (x1, z0), []), ((x0, z0), (x0, z1), [])):
        facade(a, b, y - 0.6, mid, L, "#f0e6d4", WHITE_, "plaster_worn", y, "#8a5a3c")
    d.block(x0, x1, y - 0.8, mid, z0, z1, "stone"); box(x0 - 0.7, x1 + 0.7, mid, mid + 0.16, z0 - 0.5, z1 + 1.6, "planks", "#d9bf95", 0.02, solid=True, along=(0, 0, 1))
    for x in np.linspace(x0, x1, 5):
        for z in (z0 + 0.1, z1 - 0.1):
            d.add(beam((x, mid + 0.1, z), (x, top, z), 0.18, 0.18, H.tone(colour(OAK), 0.1)), "timber", along=(0, 1, 0), small=False); d.block(x - 0.09, x + 0.09, mid, top, z - 0.09, z + 0.09, "wood")
        d.add(beam((x, top - 0.1, z0), (x, top - 0.1, z1), 0.14, 0.18, H.tone(colour(OAK), 0.1)), "timber", along=(0, 0, 1), small=False)
        d.add(beam((x, mid + 0.02, z1 + 1.5), (x, mid - 1.1, z1 + 0.05), 0.12, 0.12, colour(OAK) * 0.85), "timber", along=(0, 1, 1), small=False)
    gable(x0, x1, z0, z1, top, 2.0, layer="tin", tint="#b7a99a", pitch_=0.2, amp=0.018, wall_tint="#8a5a3c", wall_layer="painted", seed=56); wood_rail([(x0 - 0.6, mid + 0.16, z1 + 1.5), (163.6, mid + 0.16, z1 + 1.5)], 0.95, "#c9ae85", "timber"); wood_rail([(165.2, mid + 0.16, z1 + 1.5), (x1 + 0.6, mid + 0.16, z1 + 1.5)], 0.95, "#c9ae85", "timber")
    wall((x1, z0 + 0.1), (x0, z0 + 0.1), mid + 0.15, top, [(3.8, 6.2, mid + 0.9, mid + 2.2)], "painted", "#8a5a3c", 0.12, inside="#8a5a3c", damp=0); d.block(x0, x1, mid, top, z0, z0 + 0.2, "wood")
    d.put("net_rack", (159.2, mid + 0.16, -88.4), 0.05); d.put("net_rack", (162.2, mid + 0.16, -89.6), -0.1); d.put("net_heap", (165.4, mid + 0.16, -88.0), 0.6); d.put("rope_coil", (164.0, mid + 0.16, -85.4)); d.put("hammock", (161.2, mid + 1.75, -85.2), 0.0); d.put("lantern_hang", (162.2, top - 0.2, -86.4)); d.lamp((162.2, top - 0.65, -86.4), power=1.1); d.put("crate_long", (157.9, mid + 0.16, -90.8), 1.5); d.put("ladder_3", (164.4, y, z1 + 1.62), 0.0); d.line("ladder", (164.4, y + 0.1, z1 + 1.78), (164.4, mid + 0.2, z1 + 1.78), yaw=math.pi); d.put("crab_pots", (158.4, y, -83.0), 0.2); d.put("dinghy_trolley", (161.0, y, -80.4), 1.45, tint="#cfe0e2"); d.put("boat_row_up", (169.6, y, -84.0), 0.2, tint="#d9a13b"); d.put("buoy_can", (168.4, y, -90.8), tint="#4d86ad"); d.put("crane_hand", (166.4, y, -79.4), 0.0); d.line("bar", (166.4, y + 2.72, -78.9), (166.4, y + 2.72, -77.2))


def details():
    """What stands along Storgatan and on its terrace between the houses."""
    y = Y2
    for i, x in enumerate((-37, -23, -2.5, 28.5, 43.6, 54, 86, 133.8, 147, 152.5, 171)):
        d.put("lamp_post", (x, y + 0.065, -93.7), 0.0); d.lamp((x, y + 3.25, -93.7), power=1.5)
    for i, (x, z, a, c) in enumerate(((-27.5, -84.5, 0.0, "#7fae9c"), (-19.5, -84.5, 0.0, "#c4622f"), (3.8, -84.4, 0.0, "#5d8a7a"), (10.5, -84.4, 0.0, "#d9a13b"), (43.8, -79.4, 0.0, "#7fae9c"), (52.4, -79.4, 0.0, "#c4622f"), (85.0, -79.6, 0.0, "#2f8a84"), (134.6, -79.4, 0.0, "#5d8a7a"), (147.6, -80.0, 0.0, "#d9a13b"), (174.5, -80.2, 0.0, "#7fae9c"))):
        d.put("bench", (x, y, z), a, tint=c)
    for i, (x, z) in enumerate(((-28.8, -90.6), (-17.0, -90.8), (4.6, -90.4), (45.6, -90.6), (52.6, -90.4), (129.0, -89.4), (148.4, -90.6), (154.4, -83.0), (176.0, -88.6), (181.2, -84.0))):
        palm(x, z, y, 6.4 + H.u(0, 2.2), (H.g(0.7), H.u(0.1, 1.0)), seed=20 + i)
    for i, (n, x, z, a) in enumerate((("planter_stone", -23.4, -80.6, 0), ("planter_stone", 9.6, -90.8, 0.0), ("pot_agave", -29.6, -80.9, 0.3), ("pot_lemon", 30.7, -85.8, 0), ("pot_lemon", 43.4, -84.4, 0.6), ("pot_palm", 54.2, -80.9, 0.2), ("planter_wood", 84.8, -91.9, math.pi), ("water_pump", 3.0, -81.6, 0.4), ("bin", 31.0, -92.9, 0), ("bin", 85.6, -92.7, 0), ("bus_stop", -45.4, -94.0, math.pi), ("letter_box", 153.6, -92.8, math.pi), ("kick_scooter", 130.4, -92.9, 2.0), ("bicycle", 85.2, -85.8, 0.3), ("handcart", 146.0, -88.0, 2.2), ("barrel_flowers", 30.0, -83.0, 0), ("barrel_flowers", 66.4, -84.6, 0), ("telescope", 26.8 + 1.6, -78.9, 0.0), ("vending_machine", 129.2, -92.7, math.pi), ("cat_bowl", 42.0, -84.9, 0), ("signpost", 88.4, -92.6, 0.2), ("trail_sign", -44.6, -88.0, math.pi))):
        d.put(n, (x, y + (0.06 if z < -92.2 else 0), z), a)
    # the west gate
    x0, x1 = -47.4, -45.4
    for z in (-97.4, -88.0 - 0.6):
        box(x0, x1, y - 0.6, y + 4.4, z - 0.9, z + 0.9, "stone_wall", "#fffaf0", 0.04, solid=True); box(x0 - 0.08, x1 + 0.08, y + 2.9, y + 3.06, z - 0.98, z + 0.98, "flag", STONE, 0.03, solid=True)
    a, b = -96.5, -89.5; W = b - a
    wall((x1, b), (x1, a), y + 3.0, y + 5.6, [(0, W, y + 3.0, y + 4.9, 1.9)], "plaster", "#f4e9d2", 1.0, foot=y); wall((x0, a), (x0, b), y + 3.0, y + 5.6, [(0, W, y + 3.0, y + 4.9, 1.9)], "plaster", "#f4e9d2", 1.0, foot=y)
    for z0, z1 in ((-98.3, a), (b, -87.7)):
        box(x0, x1, y + 4.4, y + 5.6, z0, z1, "plaster", "#f4e9d2", 0.0)
    d.block(x0, x1, y + 4.3, y + 5.6, -98.3, a, "stone"); d.block(x0, x1, y + 4.3, y + 5.6, b, -87.7, "stone"); d.block(x0, x1, y + 4.95, y + 5.6, a, b, "stone")
    gable(x0, x1, -98.3, -87.7, y + 5.6, 0.75, axis="z", over=0.3, verge=0.2, wall_tint="#f4e9d2", rafters=False, gutter=False, seed=60)
    letters("SALTVIK", 0.62, (x0 - 0.02, y + 5.02, -93.0), -math.pi / 2, tint=NAVY, spread=1.3); letters("HEJ DÅ", 0.5, (x1 + 0.02, y + 5.05, -93.0), math.pi / 2, tint=NAVY, spread=1.3)
    for z in (-96.0, -90.0):
        d.put("lamp_wall", (x1, y + 3.4, z + (-0.55 if z < -93 else 0.55)), math.pi / 2); d.lamp((x1 + 0.42, y + 3.3, z + (-0.55 if z < -93 else 0.55)), power=1.0)
    bougainvillea([(x1 + 0.05, y + 2.2, -88.4), (x1 + 0.05, y + 4.6, -88.3), (x1 + 0.1, y + 5.8, -89.2), (x1 + 0.1, y + 5.9, -91.0)], 0.6, 200, seed=12, trunk=(x1 + 0.1, y, -87.9), col=("#e8834a", "#f0a25a", "#d9663a"), yaw=math.pi / 2)
    # across the street: flags and lights, never two the same
    flags((-26.4, y + 5.2, -102), (-31.0, y + 3.0, -92.4), 0.5); bulbs((-0.4, y + 4.9, -102), (-2.0, y + 3.6, -92.2), 0.5, lamps=1); flags((36.6, y + 5.0, -102.0), (41.2, y + 3.4, -92.4), 0.4, cols=(MUSTARD, WHITE_)); bulbs((57.0, y + 4.6, -102), (56.0, y + 3.2, -92.4), 0.5, lamps=1); washing((78.0 - 1.4, y + 6.8, -102.6), (78 + 1.4, y + 6.8, -102.6), 0.1, seed=41); washing((-21.4, y + 4.2, -103.4), (-18.6, y + 4.3, -103.4), 0.1, seed=42); washing((128.6, y + 4.4, -103.0), (131.4, y + 4.4, -103.0), 0.1, seed=43); flags((150.0, y + 5.3, -102), (157.0, y + 5.0, -92.4), 0.6, cols=("#4d86ad", MUSTARD))
    for x in LANES:   # a light on each stair
        s = 1 if x in (38.0, 130.0) else -1; d.put("lamp_wall", (x + s * 1.4 if x != 130 else x + 1.4, y + 5.4, -105.4), -s * math.pi / 2 if s > 0 else math.pi / 2); d.lamp((x + s * 0.98, y + 5.3, -105.4), power=1.0)
    # iron rails up the open sides


# ======================================================================
# Braedgaarden: the old boat house where one saves up for a board
# ======================================================================
BX0, BX1, BZ0, BZ1 = 14.5, 25.5, -92.3, -78.2         # its walls
BF, BW, BR = Y2 + 0.09, Y2 + 3.29, Y2 + 6.09          # floor, top of the walls, ridge
BOATHOUSE, TRIM, RAFT = "#5fa79e", "#f6f0e0", "#b98f5f"


def plank_wall(a, b, y0, y1, holes, out, inn, thick=0.2, gab=None, battens=0.42):
    """A boarded wall, laths over the joints, painted outside and in. gab: (ridge, k): it goes on up into a gable."""
    # corners of faces only between two laths and clear of the frames: a corner under a lath is dark, and that darkness would run over the boards
    A, B, L, u, o = side(a, b); mid = battens * np.arange(1, int(L / battens) + 1); far = lambda s: all(s < h[0] - 0.2 or s > h[1] + 0.2 for h in holes)
    xs = [s for i, s in enumerate(mid) if i % 2 and far(s)] + [q for h in holes for q in ([max((s for s in mid if s < h[0] - 0.2 and far(s)), default=0.0)], [min((s for s in mid if s > h[1] + 0.2 and far(s)), default=0.0)]) for q in q]; ys = [q for h in holes for q in (h[2] - 0.2, h[3] + 0.26)]
    P = wall(a, b, y0, y1, holes, "painted", out, thick, inside=inn, foot=Y2, damp=0.35, reveal=TRIM, more=(xs, ys)); hard_wall(a, b, y0, y1, holes, thick, "wood")
    top = (lambda s: y1) if gab is None else (lambda s: gab[0] - gab[1] * abs(s - L / 2))
    if gab:
        s = np.array(sorted({0.0, L / 2, L} | {float(q) for q in mid if 0.2 < q < L - 0.2 and abs(q - L / 2) > 0.3})); T = top(s); i = np.arange(len(s) - 1); n_ = len(s)
        for q, n, t in ((0.0, 1, out), (-thick, -1, inn)):
            Q = np.concatenate([np.array([P(v, y1, q) for v in s]), np.array([P(v, max(w, y1 + 0.001), q) for v, w in zip(s, T)])]); d.add(Geo(Q, np.concatenate([np.stack([i, i + 1, i + n_ + 1], 1), np.stack([i, i + n_ + 1, i + n_], 1)]), np.array([o[0], 0, o[1]]) * n, colour(t)), "painted", small=False)
        Q = np.array([P(0, y1, 0), P(L, y1, 0), P(L / 2, gab[0], 0), P(0, y1, -thick), P(L, y1, -thick), P(L / 2, gab[0], -thick)]); solid_faces(Q, [(0, 1, 2), (3, 5, 4), (0, 3, 4), (0, 4, 1), (1, 4, 5), (1, 5, 2), (2, 5, 3), (2, 3, 0)], "wood")
    for s in np.arange(battens / 2, L, battens):
        gaps = sorted((h[2], h[3]) for h in holes if h[0] - 0.05 < s < h[1] + 0.05); y = max(y0, Y2 - 0.05)
        for g0, g1 in gaps + [(top(s) - 0.03, 1e9)]:
            if g0 - y > 0.1:
                d.add(beam(P(s, y, 0.008), P(s, g0, 0.008), 0.05, 0.03, H.tone(colour(out), 0.05), up=(o[0], 0, o[1]), ch=0.006, cap=(False, False)), "painted", along=(0, 1, 0), small=True)
            y = g1
    return P


def frame(P, s0, s1, h0, h1, w=0.14, tint=TRIM, sill=True, proud=0.03):
    """White boards round an opening in a boarded wall."""
    o = np.subtract(P(0, 0, 1), P(0, 0, 0)); t = H.tone(colour(tint), 0.03)
    for p, q in (((s0 - w / 2, h0), (s0 - w / 2, h1 + w)), ((s1 + w / 2, h0), (s1 + w / 2, h1 + w)), ((s0 - w, h1 + w / 2), (s1 + w, h1 + w / 2))) + ((((s0 - w - 0.05, h0 - 0.03), (s1 + w + 0.05, h0 - 0.03)),) if sill else ()):
        d.add(beam(P(*p, proud), P(*q, proud), w if p[1] != h0 - 0.03 else 0.07, 0.05 if p[1] != h0 - 0.03 else 0.16, t, up=o if p[1] != h0 - 0.03 else (0, 1, 0), ch=0.01), "painted", small=True)


def panes(P, s0, s1, h0, h1, nx, ny, depth=-0.08, tint=TRIM, glow=0.3):
    """Glass with bars across it."""
    o = np.subtract(P(0, 0, 1), P(0, 0, 0)); d.add(Geo([P(s0, h0, depth), P(s1, h0, depth), P(s1, h1, depth), P(s0, h1, depth)], [(0, 1, 2), (0, 2, 3)], o, colour("#cfe0dd")), "metal", mat="glass", glow=glow, small=False)
    for i in range(nx + 1):
        s = s0 + (s1 - s0) * i / nx; d.add(beam(P(s, h0, depth), P(s, h1, depth), 0.05, 0.05, colour(tint), up=o, ch=0.008), "painted", small=True)
    for i in range(ny + 1):
        h = h0 + (h1 - h0) * i / ny; d.add(beam(P(s0, h, depth), P(s1, h, depth), 0.05, 0.05, colour(tint), up=o, ch=0.008), "painted", small=True)
    a, b = P(s0, 0, depth), P(s1, 0, depth); hard_beam((a[0], a[2]), (b[0], b[2]), h0, h1, 0.06, "glass")


def shown_board(x, y, z, L, col, stripe, yaw=0.0, lean=0.14, roll=0.0, wide=0.54, seed=0):
    """A surfboard of this town's, on show. Its tail at (x, y, z), its deck looks along yaw."""
    from places import surfboard
    g = surfboard(Hand(8000 + seed), L, wide, 0.07, colour(col), None if stripe is None else colour(stripe), ns=9); g.xf(RX(-math.pi / 2), (0, L / 2, 0)); g.xf(RZ(roll)); g.xf(RX(-lean)); g.xf(RY(yaw), (x, y, z)); d.add(g, "plaster", gloss=0.75, small=False)


def boathouse():
    cx, cz = (BX0 + BX1) / 2, (BZ0 + BZ1) / 2; L, W = BZ1 - BZ0, BX1 - BX0; k = (BR - BW) / (W / 2); inn, dado = "#efe7d6", "#d9b98c"
    box(BX0 - 0.12, BX1 + 0.12, Y2 - 0.8, Y2 + 0.02, BZ0 - 0.1, BZ1 + 0.1, "stone_wall", "#ffffff", 0.03, small=False)
    floor(BX0, BX1, BZ0, BZ1, BF, "floor", "#e8d2ae", cell=1.2, vary=0.14, seed=77, along=(0, 0, 1), thick=0.7)
    # the four walls. South: the boat doors. North: a door and two windows on the street
    sh = [(3.3, 7.7, Y2 - 0.3, BF + 3.0), (0.9, 2.5, BF + 0.95, BF + 2.35), (8.5, 10.1, BF + 0.95, BF + 2.35)]; P = plank_wall((BX0, BZ1), (BX1, BZ1), Y2 - 0.3, BW, sh, BOATHOUSE, inn, gab=(BR, k)); frame(P, 3.3, 7.7, BF, BF + 3.0, 0.2, sill=False)
    for h in sh[1:]:
        frame(P, *h[:4]); panes(P, *h[:4], 3, 2)
    nh = [(4.65, 6.35, Y2 - 0.3, BF + 2.5), (0.9, 3.5, BF + 0.75, BF + 2.45), (7.5, 10.1, BF + 0.75, BF + 2.45)]; N = plank_wall((BX1, BZ0), (BX0, BZ0), Y2 - 0.3, BW, nh, BOATHOUSE, inn, gab=(BR, k)); frame(N, 4.65, 6.35, BF, BF + 2.5, 0.18, sill=False)
    for h in nh[1:]:
        frame(N, *h[:4]); panes(N, *h[:4], 4, 2)
    wh = [(z, z + 1.7, BF + 2.2, BF + 2.95) for z in (1.6, 4.2, 6.8, 9.4)]; Q = plank_wall((BX0, BZ0), (BX0, BZ1), Y2 - 0.3, BW, wh, BOATHOUSE, inn)
    for h in wh:
        frame(Q, *h, 0.1); panes(Q, *h, 4, 1)
    # east: the door to the bay where he shapes them, and the window one watches through
    eh = [(1.2, 2.9, BF + 2.2, BF + 2.95), (3.6, 5.3, BF + 2.2, BF + 2.95), (6.6, 7.6, Y2 - 0.3, BF + 2.15), (8.0, 10.8, BF + 0.85, BF + 2.35)]; E = plank_wall((BX1, BZ1), (BX1, BZ0), Y2 - 0.3, BW, eh, BOATHOUSE, inn)
    for h in eh[:2]:
        frame(E, *h, 0.1); panes(E, *h, 4, 1)
    panes(E, *eh[3], 5, 2, -0.1, glow=0.5)
    I = lambda s, y, q=0.0: tuple(np.array(E(s, y, -0.2 - q)));  frame(I, *eh[3]); frame(I, *eh[2][:2], BF, BF + 2.15, sill=False)
    # corners, eaves
    for x in (BX0, BX1):
        for z in (BZ0, BZ1):
            d.add(beam((x, Y2, z), (x, BW + 0.05, z), 0.26, 0.26, colour(TRIM), ch=0.02, up=(0, 0, 1)), "painted", along=(0, 1, 0), small=False)
    # inside: posts, rails and trusses of the boat house
    for i, z in enumerate(np.linspace(BZ0 + 1.6, BZ1 - 1.6, 5)):
        t = H.tone(colour(RAFT), 0.08); B = lambda a, b, w=0.18, h=0.2: d.add(beam(a, b, w, h, t, ch=0.02), "timber", along=np.subtract(b, a), small=False)
        for s in (-1, 1):
            x = cx + s * (W / 2 - 0.3); B((x, BF, z), (x, BW, z)); B((x, BW - 0.9, z), (x - s * 0.9, BW + 0.12, z), 0.12, 0.14); B((cx + s * (W / 2 - 0.1), BW + 0.06, z), (cx, BR - 0.14, z), 0.16, 0.2); B((cx + s * 0.15, BW + 0.5, z), (cx + s * 2.2, BR - 0.14 - k * 2.2, z), 0.1, 0.14); d.block(x - 0.1, x + 0.1, BF, BW, z - 0.1, z + 0.1, "wood")
        B((BX0 + 0.2, BW + 0.16, z), (BX1 - 0.2, BW + 0.16, z), 0.16, 0.24); B((cx, BW + 0.2, z), (cx, BR - 0.2, z), 0.16, 0.16)
    for s in (-1, 1):
        x = cx + s * (W / 2 - 0.22); d.add(beam((x, BW - 0.02, BZ0 + 0.2), (x, BW - 0.02, BZ1 - 0.2), 0.16, 0.18, colour(RAFT)), "timber", along=(0, 0, 1), small=False)
        for r in (1.5, 3.4):
            d.add(beam((cx + s * r, BR - k * r - 0.12, BZ0 + 0.2), (cx + s * r, BR - k * r - 0.12, BZ1 - 0.2), 0.12, 0.14, colour(RAFT) * 0.95), "timber", along=(0, 0, 1), small=False)
    # a dado of bare boards all round, where shoulders and boards have rubbed
    for a, b, gaps in (((BX0 + 0.205, BZ1 - 0.2), (BX0 + 0.205, BZ0 + 0.2), ()), ((BX1 - 0.205, BZ0 + 0.2), (BX1 - 0.205, BZ1 - 0.2), ((2.9, 6.9),)), ((BX1 - 0.2, BZ1 - 0.205), (BX0 + 0.2, BZ1 - 0.205), ((3.0, 7.8),)), ((BX0 + 0.2, BZ0 + 0.205), (BX1 - 0.2, BZ0 + 0.205), ((4.3, 6.4),))):
        A, B_, Ln, u, o = side(a, b); at = 0.0
        for g0, g1 in list(gaps) + [(Ln, Ln)]:
            if g0 - at > 0.1:
                p, q = A + u * at, A + u * g0; d.add(Geo([(p[0], BF, p[1]), (q[0], BF, q[1]), (q[0], BF + 0.82, q[1]), (p[0], BF + 0.82, p[1])], [(0, 1, 2), (0, 2, 3)], (o[0], 0, o[1]), colour(dado)), "planks", small=False); d.add(beam((p[0] + o[0] * 0.02, BF + 0.84, p[1] + o[1] * 0.02), (q[0] + o[0] * 0.02, BF + 0.84, q[1] + o[1] * 0.02), 0.06, 0.05, colour(TRIM), ch=0.012), "painted", small=True)
            at = g1
    # the roof: old tin, and glass where he needed to see the grain
    at = lambda t, y, r: np.stack(np.broadcast_arrays(cx + np.asarray(r, float), np.asarray(y, float), np.asarray(t, float)), -1); over = 0.45; R = W / 2 + over; z0, z1 = BZ0 - 0.4, BZ1 + 0.7; sky = ((-89.6, -88.0), (-86.0, -84.4), (-82.4, -80.8))
    for s in (-1, 1):
        e = [z0] + [q for p in sky for q in p] + [z1]
        for i, (a, b) in enumerate(zip(e[:-1], e[1:])):
            kw = dict(layer="tin", tint="#cdd3cf", pitch_=0.2, amp=0.018, undertint="#cbb084", seed=80 + i + 9 * s)
            if i % 2 == 0:
                pitch(at, (1, 0, 0), a, b, 0.0, R, BR, k, s, **kw)
            else:
                pitch(at, (1, 0, 0), a, b, 0.0, 1.3, BR, k, s, rows=1, **kw); pitch(at, (1, 0, 0), a, b, 3.1, R, BR, k, s, rows=2, **kw); n = unit(np.array([s * k, 1.0, 0])); Pq = [tuple(np.array(at(t, BR - k * r, s * r)) + n * 0.15) for t, r in ((a, 1.25), (b, 1.25), (b, 3.15), (a, 3.15))]; d.add(Geo(Pq, [(0, 1, 2), (0, 2, 3)], n, colour("#d6e6e2")), "metal", mat="glass", small=False, glow=0.35)
                for t in np.linspace(a, b, 4):
                    p, q = np.array(at(t, BR - k * 1.25, s * 1.25)) + n * 0.14, np.array(at(t, BR - k * 3.15, s * 3.15)) + n * 0.14; d.add(beam(p, q, 0.05, 0.06, colour(TRIM), up=n, ch=0.01), "painted", small=False)
        Pp = np.array([at(t, BR - k * r + h, s * r) for t in (z0, z1) for r in (0.0, R) for h in (0.0, 0.15)]); solid_faces(Pp, [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (1, 5, 7), (1, 7, 3), (0, 2, 6), (0, 6, 4)], "metal")
        y = BR - k * R; g = np.linspace(math.pi, TAU, 6); prof = np.stack([np.cos(g), np.sin(g)], 1) * 0.07; d.add(sweep([(cx + s * (R + 0.05), y + 0.02, z0), (cx + s * (R + 0.05), y + 0.02, z1)], (prof, -unit(prof)), colour("#b9b5aa"), open_=True, cap=(False, False), carry=False), "metal", both=True, small=False)
        d.add(rope([(cx + s * (R + 0.05), y, z0 + 0.5), (cx + s * (R - 0.1), y - 0.3, z0 + 0.5), (cx + s * (W / 2 + 0.09), y - 0.5, z0 + 0.5), (cx + s * (W / 2 + 0.09), Y2 + 0.2, z0 + 0.5), (cx + s * (W / 2 + 0.3), Y2 + 0.08, z0 + 0.5)], 0.045, colour("#b9b5aa"), 7, cap=(False, True)), "metal", small=False)
        n = 14
        for t in np.linspace(BZ0 + 0.3, BZ1 - 0.3, n):
            p, q = at(t, BR - k * (W / 2 - 0.05) - 0.07, s * (W / 2 - 0.05)), at(t, BR - k * (R - 0.04) - 0.07, s * (R - 0.04)); d.add(beam(p, q, 0.07, 0.12, H.tone(colour(RAFT), 0.1)), "timber", along=np.subtract(q, p), small=True)
    ridge_cap((cx, BR + 0.12, z0), (cx, BR + 0.12, z1), "metal", "#c2c4bd", 0.15, 0.9)
    for t in (z0, z1):
        ends(at, t, BR, k, W / 2, over, 0.1, TRIM)
    # the doors, one leaf folded back on each side
    for s in (-1, 1):
        x = cx + s * 2.2; M = RY(-s * 0.16); Z = [beam((s * (0.12 + 0.24 * i), 0.06, 0.03), (s * (0.12 + 0.24 * i), 2.95, 0.03), 0.232, 0.05, H.tone(colour("#dd6a4c"), 0.07), up=(0, 0, 1), ch=0.01) for i in range(9)] + [beam((s * 0.02, yy, 0.075), (s * 2.14, yy, 0.075), 0.16, 0.04, colour(TRIM), up=(0, 0, 1)) for yy in (0.35, 2.6)] + [beam((s * 0.12, 0.42, 0.08), (s * 2.04, 2.52, 0.08), 0.15, 0.035, colour(TRIM), up=(0, 0, 1))]; d.add([g.xf(M, (x + s * 0.24, BF, BZ1 + 0.06)) for g in Z], "painted", along=(0, 1, 0), small=False); a = np.array([x + s * 0.24, BZ1 + 0.09]); b = a + np.array([math.cos(0.16) * 2.14 * s, math.sin(0.16) * 2.14]); hard_beam(a, b, BF, BF + 2.95, 0.1, "wood")
    # its name, to be read from the water, and a board as big as a boat on the ridge
    letters("BRÄDGÅRDEN", 0.98, (cx, BW + 0.42, BZ1 + 0.045), 0.0, TRIM, "serif", 0.06, spread=1.05); letters("BRÄDOR · VAX · RÅD", 0.3, (cx, BF + 3.22, BZ1 + 0.045), 0.0, "#f3d9a0", "serif", 0.03, spread=1.15); letters("BRÄDGÅRDEN", 0.8, (cx, BW + 0.5, BZ0 - 0.045), math.pi, TRIM, "serif", 0.05, spread=1.05)
    shown_board(cx, BR + 0.1, BZ1 + 0.35, 3.7, "#f6ecd6", "#e26c50", 0.0, 0.10, 0.05, 0.98, 1)
    d.add([pole((cx + e, BR - 0.1, BZ1 - 0.1), (cx + e * 0.4, BR + 1.7, BZ1 + 0.16), 0.04, colour(IRON_)) for e in (-0.55, 0.55)], "metal", small=False); d.lamp((cx, BW + 1.4, BZ1 + 1.4), "#ffd29a", 0.2, 1.3); d.put("lamp_wall", (cx - 2.75, BF + 3.0, BZ1 + 0.05)); d.put("lamp_wall", (cx + 2.75, BF + 3.0, BZ1 + 0.05)); d.lamp((cx - 2.75, BF + 2.88, BZ1 + 0.45), power=0.5); d.lamp((cx + 2.75, BF + 2.88, BZ1 + 0.45), power=0.5); d.put("lamp_wall", (cx + 1.3, BF + 2.75, BZ0 - 0.02), math.pi); d.lamp((cx + 1.3, BF + 2.6, BZ0 - 0.45), power=1.0)

    # ---- in the shop
    rail = lambda a, b, r=0.035, t=RAFT: d.add(pole(a, b, r, colour(t), sides=8, segs=1), "timber", along=np.subtract(b, a), small=False)
    stand = []   # (board, x, y, z, yaw)
    for i, name in enumerate(("bordet", "sillen", "potatisen", "lagom")):   # along the west wall
        z = -80.9 - i * 1.55; stand.append((name, BX0 + 0.78, BF + 0.07, z, math.pi / 2))
    for name, x, y in (("tvillingarna", 21.75, 0.07), ("blixten", 22.95, 0.07), ("mormors", 24.35, 0.5)):   # along the end wall
        stand.append((name, x, BF + y, BZ0 + 0.85, 0.0))
    stand.append(("guldfisken", cx, BF + 0.5, -85.2, 0.0))
    box(BX0 + 0.55, BX0 + 1.05, BF, BF + 0.06, -86.4, -80.1, "timber", RAFT, 0.012, along=(0, 0, 1)); rail((BX0 + 0.42, BF + 1.5, -86.5), (BX0 + 0.42, BF + 1.5, -80.0)); box(21.1, 23.6, BF, BF + 0.06, BZ0 + 0.6, BZ0 + 1.1, "timber", RAFT, 0.012, along=(1, 0, 0)); rail((21.0, BF + 1.5, BZ0 + 0.5), (25.0, BF + 1.5, BZ0 + 0.5)); box(23.75, 24.95, BF, BF + 0.49, BZ0 + 0.35, BZ0 + 1.45, "painted", TRIM, 0.03, solid=True, along=(1, 0, 0))
    for j, (name, x, y, z, yaw) in enumerate(stand):
        d.spot(f"bradgarden-{name}", "board", (x, y, z), yaw, name)
        if name != "guldfisken":   # pegs either side, and a card with the price
            u = np.array([math.cos(yaw), 0, -math.sin(yaw)]); f = np.array([math.sin(yaw), 0, math.cos(yaw)]); b = np.array([x, BF + 1.5, z]) - f * (0.36 if yaw else 0.35)
            for e in (-0.34, 0.34):
                d.add(pole(b + u * e, b + u * e + f * 0.3 + [0, 0.05, 0], 0.022, colour("#e26c50"), sides=7, segs=1), "painted", small=True)
            c = np.array([x, BF + 0.62 if name != "mormors" else BF + 0.3, z]) + f * (0.34 if name != "mormors" else 0.62) + u * 0.42; d.add(slab(-0.13, 0.13, -0.09, 0.09, -0.006, 0.006).xf(RY(yaw) @ RX(-0.3), c), "plaster", "#f7f1df", small=True); d.add(rope([c - [0, 0.05, 0], (c[0], BF + 0.02, c[2])], 0.008, colour(IRON_), 4), "metal", small=True)
    # the golden one, under glass, with a lamp of its own
    gx, gz = cx, -85.32; drum(gx, gz, 0.92, BF, BF + 0.42, "wood", 8); d.add(lathe([(0.95, 0), (0.95, 0.06), (0.88, 0.1), (0.88, 0.36), (0.93, 0.42), (0.0, 0.42)], 8, colour("#3b2a20"), a0=0, crease=20).xf(RY(math.pi / 8), (gx, BF, gz)), "floor", gloss=0.5, small=False); g0, g1, w = BF + 0.42, BF + 3.0, 0.56
    for a in range(4):
        M = RY(a * math.pi / 2); q = lambda x_, y_, z_: tuple(np.array([gx, 0, gz]) + M @ np.array([x_, y_, z_])); d.add(Geo([q(-w, g0, w), q(w, g0, w), q(w, g1, w), q(-w, g1, w)], [(0, 1, 2), (0, 2, 3)], M @ np.array([0, 0, 1.0]), colour("#ffffff")), "metal", mat="glass", small=False); d.add(beam(q(w, g0, w), q(w, g1, w), 0.035, 0.035, colour("#c39a45"), ch=0.006, up=(0, 0, 1)), "metal", gloss=0.6, small=True); d.add([beam(q(-w, y_, w), q(w, y_, w), 0.035, 0.045, colour("#c39a45"), ch=0.006) for y_ in (g0 + 0.02, g1)], "metal", gloss=0.6, small=True)
    d.add(lathe([(0.80, 0), (0.80, 0.05), (0.25, 0.32), (0.0, 0.34)], 4, colour("#3b2a20"), crease=20).xf(RY(math.pi / 4), (gx, g1 + 0.02, gz)), "floor", gloss=0.5, small=False); d.block(gx - w, gx + w, g0, g1 + 0.1, gz - w, gz + w, "glass"); d.lamp((gx, g1 - 0.12, gz + 0.35), "#ffd884", 0.2, 1.1); d.add(rope([(gx, g1 + 0.3, gz), (gx, BR - 0.3, gz)], 0.012, colour("#2d2b2a"), 5), "metal", small=False); [letters(t, 0.078, (gx, BF + h, gz + 0.885), 0, "#d9b45a", "serif", 0.008) for t, h in (("NÄSTAN INTE", 0.245), ("TILL SALU", 0.135))]
    # the clothes corner, along the east wall and by the big doors
    X = BX1 - 0.32; rail((X - 0.05, BF + 1.78, -84.0), (X - 0.05, BF + 1.78, -78.7), 0.022, "#c39a45"); wear = ("tshirt", "skjorta", "troja", "vatdrakt", "shorts_korall", "shorts_rand", "linnebyxor", "jeans")
    for i, id in enumerate(wear):
        z = -79.05 - i * 0.62; garment(id, (X - 0.05, BF + 1.72, z), -math.pi / 2); d.spot(f"bradgarden-{id}", "wear", (X - 0.25, BF, z), -math.pi / 2, id)
    box(23.0, 25.1, BF + 0.62, BF + 0.68, -78.86, -78.42, "timber", RAFT, 0.012, along=(1, 0, 0)); box(23.0, 25.1, BF + 0.2, BF + 0.25, -78.86, -78.42, "timber", RAFT, 0.012, along=(1, 0, 0)); d.block(23.0, 25.1, BF, BF + 0.68, -78.86, -78.4, "wood")
    for i, id in enumerate(("halmhatt", "keps", "solhatt")):
        x = 23.4 + 0.68 * i; hat(id, (x, BF + 0.68, -78.64), math.pi); d.spot(f"bradgarden-{id}", "wear", (x, BF, -78.75), math.pi, id)
    tx, tz = 22.35, -81.3; d.put("table_wood", (tx, BF, tz), math.pi / 2)
    for i, id in enumerate(("flipflops", "sneakers")):
        shoes(id, (tx - 0.12, BF + 0.75, tz + 0.42 - 0.84 * i), -math.pi / 2); d.spot(f"bradgarden-{id}", "wear", (tx - 0.4, BF, tz + 0.42 - 0.84 * i), -math.pi / 2, id)
    d.put("mirror", (24.55, BF, -84.35), -2.0)
    # the counter, the till, three pairs of glasses on it; she stands behind
    d.put("counter_24", (16.55, BF, -88.35), 0.0, tint="#5fa79e"); d.put("till", (17.35, BF + 1.05, -88.4), math.pi); d.put("wax_display", (18.35, BF, -88.3), 0.2); d.put("shelf_goods_d", (15.6, BF, BZ0 + 0.25)); d.put("shelf_goods_b", (16.95, BF, BZ0 + 0.25)); d.put("fridge", (18.2, BF, BZ0 + 0.6), 0.0, tint="#e26c50")
    d.spot("bradgarden-kassan", "sell", (17.35, BF, -87.95), 0.0); d.spot("bradgarden-hon", "work", (16.9, BF, -89.35), 0.0, "bradgarden")
    for i, id in enumerate(("solglasogon", "runda", "glasogon_sport")):
        x = 15.55 + 0.55 * i; specs(id, (x, BF + 1.05, -88.2), 0.0); d.spot(f"bradgarden-{id}", "wear", (x, BF, -87.95), 0.0, id)
    # a sofa for those who only came to look, a radio, pictures
    d.put("sofa", (16.4, BF, -78.95), math.pi, tint="#c98a4e"); d.put("rug", (17.6, BF, -82.6), 0.05); d.put("rug_round", (22.9, BF, -88.6)); box(BX0 + 0.25, BX0 + 0.75, BF, BF + 0.75, -79.85, -79.05, "painted", "#d9a13b", 0.02, solid=True, along=(0, 1, 0)); d.put("radio", (BX0 + 0.5, BF + 0.75, -79.45), math.pi / 2); d.spot("bradgarden-radion", "radio", (BX0 + 0.85, BF, -79.45), math.pi / 2)
    d.spot("bradgarden-soffan", "sit", (16.0, BF + 0.42, -79.05), math.pi); d.spot("bradgarden-kund", "stand", (20.9, BF, -88.4), 2.6); d.spot("bradgarden-kund2", "stand", (18.3, BF, -84.0), -1.4)
    for n, x, y, z, a in (("picture_a", 15.6, 1.65, BZ1 - 0.21, math.pi), ("picture_b", 17.0, 1.7, BZ1 - 0.21, math.pi), ("picture_c", 27.7, 1.72, -89.985, 0.0), ("picture_b", BX1 - 0.21, 1.8, -89.9, -math.pi / 2), ("lifebuoy", BX1 - 0.21, 2.0, -91.3, -math.pi / 2)):
        d.put(n, (x, BF + y, z), a)
    for i, (x, z) in enumerate(((17.3, -81.6), (22.7, -81.6), (17.3, -88.6), (22.7, -88.6))):
        d.put("lamp_hang", (x, BW + 0.04, z), 0.0, 1.0, "#e26c50" if i % 2 else "#2f8a84"); d.lamp((x, BW - 0.88, z), power=1.5)
    for i, (z, L, c, s, a) in enumerate(((-90.3, 2.9, "#b9744a", "#f0dcb4", 0.02), (-83.1, 3.1, "#f0e2c4", "#4d86ad", -0.03), (-80.2, 2.5, "#d9a13b", None, 0.05))):   # old boards sleep on the tie beams
        from places import surfboard
        g = surfboard(Hand(8100 + i), L, 0.58, 0.075, colour(c), None if s is None else colour(s), ns=9); g.xf(RY(math.pi / 2 + a), (cx - 2.4 + 2.1 * (i % 2) * 2, BW + 0.36, z)); d.add(g, "plaster", gloss=0.6, small=False)
    d.put("longboard_wheels", (18.6, BF, -79.4), 0.7); d.put("guitar", (18.0, BF, -78.75), math.pi - 0.3); d.put("cool_box", (15.2, BF, -87.35), 1.5, tint="#d9a13b")

    # ---- the bay on its east side: foam, dust, a board that is not one yet
    x0, x1, z0, z1 = BX1, 29.2, -90.2, -83.6; top0, top1 = BF + 3.05, BF + 2.45; floor(x0, x1, z0, z1, BF, "concrete", "#efe9dc", seed=78, thick=0.7, vary=0.1)
    s1 = plank_wall((x0, z1), (x1, z1), Y2 - 0.3, top1, [(1.0, 2.9, BF + 0.9, BF + 2.1)], "#e9dfc8", "#dfe6e2"); panes(s1, 1.0, 2.9, BF + 0.9, BF + 2.1, 3, 2); frame(s1, 1.0, 2.9, BF + 0.9, BF + 2.1)
    e1 = plank_wall((x1, z1), (x1, z0), Y2 - 0.3, top1, [(1.2, 3.0, BF + 1.0, BF + 2.1), (4.2, 5.3, Y2 - 0.3, BF + 2.1)], "#e9dfc8", "#dfe6e2"); panes(e1, 1.2, 3.0, BF + 1.0, BF + 2.1, 3, 2); frame(e1, 1.2, 3.0, BF + 1.0, BF + 2.1); frame(e1, 4.2, 5.3, BF, BF + 2.1, sill=False); plank_wall((x1, z0), (x0, z0), Y2 - 0.3, top1, [], "#e9dfc8", "#dfe6e2")
    for (a, b), n in ((((x0, z1), (x1, z1)), 1), (((x1, z0), (x0, z0)), -1)):   # the wedge under its sloping roof
        xa, za = a; xb, zb = b; ya, yb = (top0, top1) if n > 0 else (top1, top0)
        for q, m in ((0, 1), (-0.2 * n, -1)):
            d.add(Geo([(xa, top1, za + q), (xb, top1, zb + q), (xb, yb + 0.001, zb + q), (xa, ya + 0.001, za + q)], [(0, 1, 2), (0, 2, 3)], (0, 0, n * m), colour("#e9dfc8")), "painted", small=False)
    k2 = (top0 - top1) / (x1 - x0); at2 = lambda t, y, r: np.stack(np.broadcast_arrays(x0 + np.asarray(r, float), np.asarray(y, float), np.asarray(t, float)), -1); pitch(at2, (1, 0, 0), z0 - 0.25, z1 + 0.25, 0.0, x1 - x0 + 0.4, top0 + 0.02, k2, 1, "tin", "#c3cbc8", 0.2, 0.018, undertint="#cbb084", seed=91); Pp = [(x_, y_ + h, z_) for z_ in (z0 - 0.25, z1 + 0.25) for x_, y_ in ((x0, top0), (x1 + 0.4, top1 - k2 * 0.4)) for h in (0.0, 0.16)]; solid_faces(Pp, [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (1, 5, 7), (1, 7, 3), (0, 2, 6), (0, 6, 4)], "metal")
    d.put("shaping_stand", (27.3, BF, -88.3)); d.put("board_blank", (27.3, BF + 0.9, -88.3), 0.02); d.spot("bradgarden-hyvlaren", "work", (28.0, BF, -88.2), -math.pi / 2, "shaping"); d.put("paint_tins", (25.95, BF, -89.7), 0.3); d.put("bucket", (26.6, BF, -89.8), tint="#cfd8d6"); d.put("broom", (28.6, BF, z0 + 0.2), 0.0)
    for i, (z, L) in enumerate(((-84.6, 2.0), (-85.2, 2.2), (-85.8, 1.9))):   # blanks on edge against the wall
        shown_board(28.75, BF, z, L, "#fbfaf4", None, -math.pi / 2, 0.16, 0.0, 0.56, 20 + i)
    for i in range(16):   # shavings
        d.add(ball(H.u(0.05, 0.16), colour("#fdfcf8"), sides=6, rings=3, at=(H.u(26.2, 28.4), BF + 0.005, H.u(-89.6, -87.0)), squash=(1.4, 0.18, 1.0)), "plaster", small=True)
    for z in (-89.0, -87.4):
        d.add(beam((26.2, BF + 2.35, z), (28.5, BF + 2.35, z), 0.1, 0.05, colour("#fdf6e4")), "plaster", glow=1.0, small=False, cast=False); d.lamp((27.3, BF + 2.2, z), "#fff0d8", 0.2, 1.0)

    # ---- outside: the slip where the boats went down, planked over; boards; a crate one can get up by
    zt, zb = TERR - 0.12, -70.3; yb = Y1 + 0.03; n3 = unit(np.array([0, zb - zt, Y2 + 0.04 - yb])); w = 2.45
    nb = 30
    for i in range(nb):   # boards across, some changed
        a, b = i / nb, (i + 1) / nb; z_ = lambda t: zt + (zb - zt) * t; y_ = lambda t: Y2 + 0.04 + (yb - Y2 - 0.04) * t; m = (a + b) / 2; d.add(beam((cx - w - H.u(0, 0.06), y_(m) - 0.03, z_(m)), (cx + w + H.u(0, 0.06), y_(m) - 0.03, z_(m)), (zb - zt) / nb * 1.03 - 0.012, 0.06, H.tone(colour(H.pick(["#dcc39a", "#cbb088", "#e6d2ac", "#b99a72"])), 0.07), up=n3, ch=0.012), "timber", along=(1, 0, 0), small=False)
    for s in (-1, 1):   # the rails the cradle ran on, and a rope
        d.add(beam((cx + s * 1.0, Y2 + 0.10, zt), (cx + s * 1.0, yb + 0.06, zb + 0.4), 0.14, 0.10, colour("#8d7354")), "timber", along=(0, -0.3, 1), small=False); d.add(sheet([[(cx + s * w, Y1 - 0.2, zt), (cx + s * w, Y1 - 0.2, zb)], [(cx + s * w, Y2, zt), (cx + s * w, yb - 0.02, zb)]], colour("#e9dfcd")), "stone_wall", both=True, small=False)
        for i in range(4):
            t = i / 3; p = np.array([cx + s * (w + 0.12), Y2 + (yb - Y2) * t, zt + (zb - zt) * t]); d.add(beam(p - [0, 0.5, 0], p + [0, 0.9, 0], 0.12, 0.12, H.tone(colour(OAK), 0.08)), "timber", along=(0, 1, 0), small=False); d.block(p[0] - 0.06, p[0] + 0.06, p[1] - 0.5, p[1] + 0.9, p[2] - 0.06, p[2] + 0.06, "wood")
            if i < 3:
                q = p + np.array([0, (yb - Y2) / 3, (zb - zt) / 3]); d.add(rope(sag(p + [0, 0.8, 0], q + [0, 0.8, 0], 0.16, 6), 0.022, colour("#d8bd8a"), 6), "rope", along=(0, 0, 1), small=True)
    solid_faces([(cx - w, Y1 - 0.4, zt), (cx + w, Y1 - 0.4, zt), (cx - w, Y1 - 0.4, zb + 0.1), (cx + w, Y1 - 0.4, zb + 0.1), (cx - w, Y2 + 0.04, zt), (cx + w, Y2 + 0.04, zt), (cx - w, yb, zb + 0.1), (cx + w, yb, zb + 0.1)], [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)], "wood")
    d.put("winch", (cx - 3.7, Y2, -77.9), 0.1); d.put("blackboard", (cx + 3.3, Y2, -77.9), 0.3); d.put("bench_wood", (BX0 + 1.4, Y2 + 0.02, BZ1 + 0.45), 0.0, tint="#e26c50")
    for i, (x, z, L, c, s, yaw, r) in enumerate(((23.9, BZ1 + 0.42, 2.3, "#2f8a84", "#f6ecd6", 0.0, 0.03), (24.5, BZ1 + 0.42, 2.05, "#f3e4c5", "#e26c50", 0.0, -0.04), (25.1, BZ1 + 0.40, 2.6, "#e9b44c", "#f6ecd6", 0.0, 0.05), (16.0, BZ0 - 0.42, 2.2, "#f3e4c5", "#4d86ad", math.pi, 0.04), (16.7, BZ0 - 0.42, 2.45, "#e08d6d", None, math.pi, -0.03))):
        shown_board(x, Y2 + 0.02 + (0.06 if z < -92.2 else 0), z, L, c, s, yaw, 0.17, r, 0.54, 40 + i)
    # the way up to its roof
    d.put("crate_big", (13.3, Y2, -86.6), 0.0); d.block(12.8, 13.8, Y2, Y2 + 1.0, -87.1, -86.1, "wood"); d.put("crate_long", (12.0, Y2, -87.3), 0.08); d.block(11.15, 12.85, Y2, Y2 + 0.6, -87.65, -86.95, "wood"); d.put("barrel", (13.6, Y2, -84.9)); d.put("crate_stack", (13.7, Y2, -89.0), 1.5, tint="#d9c9a4")
    # the beam: timber went across the street on it, from the boat house to the warehouse and back
    z0, z1 = -100.6, BZ0 + 0.8; yb = Y2 + 5.70; d.add(beam((cx, yb - 0.17, z0), (cx, yb - 0.17, z1), 0.42, 0.34, colour("#a98559"), ch=0.03, segs=6), "timber", along=(0, 0, 1), small=False); d.block(cx - 0.21, cx + 0.21, yb - 0.34, yb, z0, z1, "wood")
    for s in (-1, 1):
        d.add(rope([(cx + s * 0.16, BR - 0.1, BZ0 - 0.3), (cx + s * 0.18, yb - 0.1, -96.0)], 0.016, colour("#4b4743"), 5), "metal", small=False)
    d.add([lathe([(0.12, -0.05), (0.14, 0), (0.12, 0.05)], 10, colour(IRON_)).xf(RZ(math.pi / 2), (cx, yb - 0.44, -97.6)), rope([(cx, yb - 0.5, -97.6), (cx, yb - 1.7, -97.6)], 0.02, colour(IRON_), 5)], "metal", small=False); flags((cx - 0.3, yb - 0.1, -92.6), (cx - 0.3, yb - 0.1, -100.2), 0.5, cols=("#e26c50", WHITE_, TEAL_, MUSTARD))


# ---- what hangs there. Flat shapes with some body, as cloth has it on a hanger
def cloth_shape(outline, at, yaw, tint, puff=0.035, stripe=None, layer="cloth"):
    from mathutils.geometry import tessellate_polygon
    o = np.asarray(outline, float); n = len(o); c = o.mean(0); inner = c + (o - c) * 0.72; pts = np.concatenate([o, inner, [c]]); T = []
    for i in range(n):
        j = (i + 1) % n; T += [(i, j, n + j), (i, n + j, n + i), (n + i, n + j, 2 * n)]
    z = np.concatenate([np.zeros(n), np.full(n, puff * 0.8), [puff]]); M = RY(yaw); col = np.broadcast_to(colour(tint), (len(pts), 3)).copy()
    if stripe is not None:
        col = np.where((np.floor((pts[:, 1] + 9) / 0.09) % 2 == 0)[:, None], colour(stripe), col)
    for s in (1, -1):
        P = np.concatenate([pts, z[:, None] * s], 1); g = Geo(P, T, np.concatenate([np.concatenate([(o - c), (inner - c) * 0.3, [[0, 0]]]), np.concatenate([np.full(n, 0.35), np.full(n, 1.0), [1.0]])[:, None] * s], 1), col); d.add(g.xf(M, at), layer, small=True)


def hanger(at, yaw):
    M = RY(yaw); q = lambda x, y: tuple(np.asarray(at, float) + M @ np.array([x, y, 0.0])); d.add(rope([q(-0.2, -0.10), q(0, 0.0), q(0.2, -0.10)], 0.009, colour("#c99b5e"), 5, cap=(True, True)), "timber", small=True); d.add(rope([q(0, 0), q(0, 0.045), q(0.02, 0.07), q(0.0, 0.085)], 0.004, colour(IRON_), 4), "metal", small=True)


SHIRT = [(-0.08, 0.0), (-0.2, -0.05), (-0.38, -0.24), (-0.29, -0.33), (-0.22, -0.25), (-0.24, -0.72), (0.24, -0.72), (0.22, -0.25), (0.29, -0.33), (0.38, -0.24), (0.2, -0.05), (0.08, 0.0), (0.0, -0.05)]
LONG = [(-0.08, 0.0), (-0.2, -0.05), (-0.34, -0.62), (-0.26, -0.65), (-0.21, -0.28), (-0.24, -0.74), (0.24, -0.74), (0.21, -0.28), (0.26, -0.65), (0.34, -0.62), (0.2, -0.05), (0.08, 0.0), (0.0, -0.05)]
SHORTS = [(-0.2, 0.0), (0.2, 0.0), (0.27, -0.46), (0.04, -0.48), (0.0, -0.22), (-0.04, -0.48), (-0.27, -0.46)]
TROUSERS = [(-0.2, 0.0), (0.2, 0.0), (0.22, -0.98), (0.05, -0.98), (0.0, -0.28), (-0.05, -0.98), (-0.22, -0.98)]


def garment(id, at, yaw):
    at = np.asarray(at, float); hanger(at, yaw); lo = at - [0, 0.03, 0]
    if id == "vatdrakt":
        d.put("wetsuit", tuple(at + [0, 0.05, 0]), yaw); return
    shape, tint, stripe = {"tshirt": (SHIRT, "#f4efe2", None), "skjorta": (SHIRT, "#6fa8b8", "#f1e6c8"), "troja": (LONG, "#3e5a78", None), "shorts_korall": (SHORTS, "#e26c50", None), "shorts_rand": (SHORTS, "#f1e6cf", "#2f6f8a"), "linnebyxor": (TROUSERS, "#e3d5b8", None), "jeans": (TROUSERS, "#4a6480", None)}[id]; cloth_shape(shape, lo, yaw, tint, 0.04, stripe)
    if id == "skjorta":
        M = RY(yaw)
        for i in range(5):
            d.add(ball(0.009, colour(WHITE_), sides=5, rings=3, at=tuple(lo + M @ np.array([0, -0.12 - 0.12 * i, 0.045]))), "plaster", small=True)


def hat(id, at, yaw):
    x, y, z = at
    if id == "keps":
        d.add(lathe([(0.105, 0.0), (0.105, 0.05), (0.085, 0.10), (0.04, 0.13), (0, 0.135)], 12, colour("#2f6f8a")).at(x, y + 0.1, z), "cloth", small=True); M = RY(yaw); P = np.array([[M @ np.array([math.sin(a) * r, 0.105 - 0.02 * (r - 0.1) * 10, math.cos(a) * r * 1.0]) + [x, y, z] for r in (0.1, 0.2)] for a in np.linspace(-0.9, 0.9, 7)]); d.add(sheet(P, colour("#e9b44c")), "cloth", both=True, small=True)
    else:
        R, H_, c, b = (0.21, 0.13, "#e3c383", "#c4622f") if id == "halmhatt" else (0.27, 0.11, "#f0e2c4", "#2f8a84"); e = [(R, 0.02), (R * 0.75, 0.0), (0.12, 0.012), (0.115, H_ * 0.8), (0.08, H_), (0, H_ * 0.96)] if id == "halmhatt" else [(R, -0.03), (R * 0.8, 0.0), (0.12, 0.012), (0.115, H_ * 0.7), (0.085, H_), (0, H_ * 1.05)]; d.add(lathe(e, 16, colour(c), crease=60).at(x, y + 0.12, z), "rope", both=True, small=True); d.add(lathe([(0.121, 0.018), (0.119, 0.05)], 16, colour(b)).at(x, y + 0.12, z), "cloth", small=True)
    d.add(lathe([(0.07, 0), (0.07, 0.015), (0.02, 0.03), (0.02, 0.13), (0.09, 0.14)], 9, colour(OAK)).at(x, y, z), "timber", small=True)


def shoes(id, at, yaw):
    M = RY(yaw); at = np.asarray(at, float); c = {"flipflops": "#e26c50", "sneakers": "#f3ecdc"}[id]
    for s in (-1, 1):
        o = np.array([(0.045 * math.sin(t) * (1.15 if math.cos(t) > 0 else 0.85), 0.135 * math.cos(t)) for t in np.linspace(0, TAU, 13)[:-1]]) + [s * 0.07, 0]; g = prism(o, 0.0, 0.02 if id == "flipflops" else 0.035, colour(c if id == "flipflops" else "#e9e0cc")); d.add(g.xf(M, at), "cloth", small=True)
        if id == "flipflops":
            for e in (-1, 1):
                d.add(rope([at + M @ np.array([s * 0.07, 0.02, 0.07]), at + M @ np.array([s * 0.07 + e * 0.02, 0.055, 0.02]), at + M @ np.array([s * 0.07 + e * 0.042, 0.02, -0.03])], 0.006, colour("#2f6f8a"), 4), "cloth", small=True)
        else:
            d.add(ball(1.0, colour("#4d86ad" if s else c), sides=10, rings=6).xf(np.diag([0.044, 0.05, 0.125]), (0, 0, 0)).at(s * 0.07, 0.04, 0.0).xf(M, at), "cloth", small=True)


def specs(id, at, yaw):
    x, y, z = at; d.add(lathe([(0.06, 0), (0.06, 0.012), (0.012, 0.02), (0.012, 0.14)], 9, colour(OAK)).at(x, y, z), "timber", small=True); c, r = {"solglasogon": ("#1d1c1b", 0.030), "runda": ("#b98a3a", 0.026), "glasogon_sport": ("#e26c50", 0.030)}[id]
    for s in (-1, 1):
        sq = (1.25, 0.85) if id != "runda" else (1, 1); g = lathe([(0, 0.004), (r, 0.003), (r * 1.15, 0), (r, -0.003)], 12, colour("#20211f" if id != "glasogon_sport" else "#3f7f86")).xf(np.diag([sq[0], 1, sq[1]])).xf(RX(math.pi / 2)).at(s * 0.036, 0.15, 0.05); d.add(g.at(x, y, z), "metal", gloss=0.9, small=True); d.add(rope([(x + s * 0.07, y + 0.155, z + 0.045), (x + s * 0.068, y + 0.155, z - 0.06)], 0.004, colour(c), 4), "metal", small=True)


# ======================================================================
# Kajen: sheds, a kiosk, the dance floor, the bar; the sand in front of it
# ======================================================================

def boat_shed(x, w, dp, tint, roof, rtint, seed, door="door_garage", number="7"):
    """A shed against the terrace's wall, its door to the sea."""
    y = Y1; z0, z1 = TERR + 0.05, TERR + 0.05 + dp; x0, x1 = x - w / 2, x + w / 2; top = y + 2.75; P = facade((x0, z1), (x1, z1), y - 0.3, top, [("garage", w / 2, y + 0.02, dict(tint=WHITE_ if tint != WHITE_ else TEAL_, prop=door, lamp=False))], tint, None, "painted", y); wall((x1, z1), (x1, z0), y - 0.3, top, [], "painted", tint, foot=y); wall((x0, z0), (x0, z1), y - 0.3, top, [], "painted", tint, foot=y); d.block(x0, x1, y - 0.3, top, z0, z1, "wood")
    gable(x0, x1, z0, z1, top, 1.45, axis="z", over=0.35, verge=0.35, layer=roof, tint=rtint, pitch_=0.25 if roof == "rooftile" else 0.2, amp=0.032 if roof == "rooftile" else 0.018, wall_tint=tint, wall_layer="painted", ends_=(False, True), seed=seed)
    if number != "2":   # over that door there is a sign
        d.put("window_round_flat", (x, top + 0.2, z1))
    for e in (x0, x1):
        d.add(beam((e, y - 0.1, z1), (e, top, z1), 0.2, 0.2, colour(WHITE_), ch=0.015, up=(0, 0, 1)), "painted", along=(0, 1, 0), small=False)
    letters(number, 0.34, (x - w / 2 + 0.42, y + 2.36, z1 + 0.02), 0, WHITE_ if tint != WHITE_ else NAVY)


def kiosk():
    """Glass: the ice cream man's window."""
    y = Y1; x0, x1, z0, z1 = 40.6, 45.4, TERR + 0.05, TERR + 3.1; top = y + 2.8; hs = [("hole", 2.4, y + 1.0, dict(w=2.6, h=1.35)), ]
    facade((x0, z1), (x1, z1), y - 0.3, top, hs, "#f4c9c4", WHITE_, "painted", y, inside="#fbf3e2"); wall((x1, z1), (x1, z0), y - 0.3, top, [(0.7, 2.1, y + 1.05, y + 2.1)], "painted", "#f4c9c4", foot=y, inside="#fbf3e2"); wall((x0, z0), (x0, z1), y - 0.3, top, [], "painted", "#f4c9c4", foot=y, inside="#fbf3e2")
    d.block(x0, x1, y - 0.3, y + 1.0, z0, z1, "wood"); d.block(x0, x0 + 1.1, y, top, z0, z1, "wood"); d.block(x1 - 1.1, x1, y, top, z0, z1, "wood"); d.block(x0, x1, y + 2.35, top, z0, z1, "wood"); d.block(x0, x1, y, top, z0, z0 + 1.2, "wood")
    room(x0 + 0.33, x1 - 0.33, z0 + 0.02, z1 - 0.33, y + 0.02, 2.7, "#fbf3e2", "planks", "#e6d3b6", skip="sew"); P = lambda s, h, q: (x0 + s, h, z1 + q)
    box(x0 + 1.0, x1 - 1.0, y + 0.96, y + 1.03, z1 - 0.3, z1 + 0.32, "timber", "#e8cfa0", 0.015, along=(1, 0, 0)); d.block(x0 + 1.0, x1 - 1.0, y + 0.96, y + 1.03, z1 - 0.3, z1 + 0.32, "wood"); awning(x0 + 0.5, x1 - 0.5, z1, y + 2.7, 1.45, 0.5, ("#f2a7a0", WHITE_)); gable(x0, x1, z0, z1, top, 0.9, layer="tin", tint="#a9d0c4", pitch_=0.2, amp=0.018, wall_tint="#f4c9c4", wall_layer="painted", seed=61, over=0.35, gutter=True)
    box(x0 + 0.5, x1 - 0.5, top - 0.02, top + 0.85, z1 + 0.28, z1 + 0.34, "painted", WHITE_, 0.02, along=(1, 0, 0)); letters("Glass", 0.78, ((x0 + x1) / 2 + 0.3, top + 0.2, z1 + 0.34), 0, "#d9486a", "italic", 0.05)
    # a cone as tall as a child, turned on somebody's lathe
    cx, cz = x1 - 0.1, z1 + 0.75; d.add(lathe([(0.02, 0.35), (0.24, 1.15), (0.27, 1.17), (0.27, 1.25)], 14, colour("#d9a860")).at(cx, y, cz), "timber", small=False)
    for r, dy, c, dx in ((0.27, 1.42, "#f7ecd2", 0), (0.23, 1.72, "#e98a9a", 0.03), (0.19, 1.98, "#8fc7a8", -0.02)):
        d.add(ball(r, colour(c), sides=14, rings=8, at=(cx + dx, y + dy, cz), squash=(1, 0.85, 1)), "plaster", gloss=0.5, small=True)
    d.add(lathe([(0.3, 0), (0.3, 0.05), (0.05, 0.08), (0.03, 0.5)], 12, colour(IRON_)).at(cx, y, cz), "metal", small=True); drum(cx, cz, 0.24, y, y + 2.0, "wood", 8)
    d.lamp(((x0 + x1) / 2, y + 2.3, z1 - 0.8), "#ffe0b0", 0.2, 1.2); d.lamp(((x0 + x1) / 2, y + 2.0, z1 + 0.9), power=0.9); d.put("fridge", (x0 + 1.5, y + 0.02, z0 + 0.45), 0, tint="#f4c9c4"); d.put("shelf_goods_c", (x1 - 1.6, y + 0.02, z0 + 0.05)); d.put("blackboard", (x0 + 0.1, y, z1 + 1.2), 0.3); d.put("table_cafe", (38.8, y, -72.0)); d.put("chair_bistro", (38.2, y, -71.9), 1.5, tint="#f2a7a0"); d.put("chair_bistro", (39.3, y, -71.6), -2.4, tint="#8fc7a8"); d.put("bin", (46.4, y, -73.4)); d.spot("glassmannen", "work", ((x0 + x1) / 2, y + 0.02, z1 - 1.0), 0.0, "glass"); d.spot("glasskund", "stand", ((x0 + x1) / 2 - 0.4, y, z1 + 1.1), math.pi); d.spot("glasskund2", "eat", (38.2, y + 0.45, -71.9), 1.5)
    for i, c in enumerate(("#f7ecd2", "#e98a9a", "#8fc7a8", "#c98a5a", "#f0c75a")):
        d.add(lathe([(0.0, 0), (0.085, 0), (0.085, 0.03), (0.07, 0.035), (0, 0.06)], 9, colour(c)).at(x0 + 1.5 + i * 0.42, y + 1.03, z1 - 0.1), "plaster", gloss=0.4, small=True)


def paper_stand():
    """An eight-sided kiosk with yesterday's news."""
    x, y, z, r = 1.5, Y1, -67.0, 1.35; d.add(lathe([(r + 0.12, -0.05), (r + 0.12, 0.14), (r, 0.16), (r, 1.05)], 8, colour("#3f7f86"), crease=20).at(x, y, z), "painted", along=(0, 1, 0), small=False); d.add(lathe([(r + 0.18, 1.05), (r + 0.18, 1.11), (0, 1.11)], 8, colour("#e8cfa0"), crease=20).at(x, y, z), "timber", small=False)
    for i in range(8):
        a = i / 8 * TAU; d.add(beam((x + math.sin(a) * r * 0.97, y + 1.1, z + math.cos(a) * r * 0.97), (x + math.sin(a) * r * 0.97, y + 2.45, z + math.cos(a) * r * 0.97), 0.1, 0.1, colour(WHITE_), ch=0.015), "painted", along=(0, 1, 0), small=False)
    d.add(lathe([(r + 0.02, 1.12), (r + 0.02, 2.4)], 8, colour("#e3cda4"), a0=0.8 * math.pi, a1=1.95 * math.pi, crease=20).at(x, y, z), "planks", both=True, small=False); d.add(lathe([(r + 0.55, 2.42), (r + 0.5, 2.5), (0.45, 3.35), (0.3, 3.55), (0.12, 3.7), (0.05, 4.1), (0, 4.15)], 8, colour("#7fb0a8"), crease=20).at(x, y, z), "tin", small=False); d.add(lathe([(r + 0.55, 2.42), (0.1, 2.5)], 8, colour("#e9dcc0"), crease=20).at(x, y, z), "planks", both=True, small=False)
    drum(x, z, r + 0.12, y, y + 2.5, "wood", 8); drum(x, z, r + 0.5, y + 2.4, y + 2.52, "metal", 8); P = [(x + math.sin(i / 8 * TAU) * q, y + h, z + math.cos(i / 8 * TAU) * q) for q, h in ((r + 0.5, 2.5), (0.45, 3.4)) for i in range(8)]; solid_faces(P, [f for i in range(8) for f in ((i, (i + 1) % 8, 8 + (i + 1) % 8), (i, 8 + (i + 1) % 8, 8 + i))] + [(0, i + 1, i) for i in range(1, 7)] + [(8, 8 + i, 9 + i) for i in range(1, 7)], "metal")
    # its walls inside are nothing but fronts of papers, on three laths each
    ap = (r + 0.02) * math.cos(math.pi / 8)
    for f in (3, 4, 5, 6):
        fi = (f + 0.5) / 8 * TAU; n = np.array([math.sin(fi), 0, math.cos(fi)]); u = np.array([-math.cos(fi), 0, math.sin(fi)]); c = np.array([x, y, z]) + n * (ap - 0.02)
        for row in range(3):
            h = 1.30 + 0.35 * row; d.add(beam(tuple(c - u * 0.47 + [0, h - 0.02, 0] - n * 0.03), tuple(c + u * 0.47 + [0, h - 0.02, 0] - n * 0.03), 0.05, 0.03, colour(WHITE_)), "painted", small=True)
            for m in range(4):
                e = -0.34 + 0.226 * m + H.g(0.008); q = lambda s_, t_, o_: tuple(c + u * (e + s_) + [0, h + t_, 0] - n * (0.012 + 0.03 * (1 - t_ / 0.28) + o_)); col = H.pick(["#f4ecd8", "#d9e6e4", "#e26c50", "#f0c44e", "#2f8a84", "#f3c9b8", "#7fbcd2", "#27465f"]); ink = "#27465f" if col not in ("#27465f", "#2f8a84", "#e26c50") else "#f6efdd"
                for (s0, s1, t0, t1), cc, o_ in (((-0.1, 0.1, 0.0, 0.28), col, 0.0), ((-0.085, 0.085, 0.215, 0.262), ink, 0.004), ((-0.085, 0.085, 0.03, 0.19), H.pick(["#8fb9c9", "#e9b44c", "#c4622f", "#5d8a5a", "#cfd8d6", "#8a3f5a"]), 0.004)):
                    d.add(Geo([q(s0, t0, o_), q(s1, t0, o_), q(s1, t1, o_), q(s0, t1, o_)], [(0, 1, 2), (0, 2, 3)], -n, colour(cc)), "plaster", small=True)
    for i, (e, w_, hh, c_) in enumerate(((-0.5, 0.36, 0.10, "#efe8d8"), (0.0, 0.34, 0.06, "#e6dcc4"), (0.48, 0.36, 0.14, "#f3ede0"))):   # today's, in piles
        d.add(slab(-w_ / 2, w_ / 2, 0, hh, -0.13, 0.13, (1, 1, 1), 0.012).xf(RY(-0.1 + 0.14 * i), (x + e, y + 1.11, z + 0.92 - 0.12 * abs(i - 1))), "plaster", H.tone(colour(c_), 0.03), small=True); d.add(slab(-w_ / 2 + 0.03, w_ / 2 - 0.03, hh, hh + 0.003, -0.10, -0.03).xf(RY(-0.1 + 0.14 * i), (x + e, y + 1.11, z + 0.92 - 0.12 * abs(i - 1))), "plaster", "#3a3a3a", small=True)
    # and what has happened, on the bills outside
    for f, words, col in ((7, ("MORMOR", "BRÖT", "I NATT"), "#f5e27a"), (0, ("KATTEN", "HEMMA", "IGEN"), "#f6f1e4"), (1, ("SOL", "ÄVEN I", "MORGON"), "#f5e27a")):
        fi = (f + 0.5) / 8 * TAU; n = np.array([math.sin(fi), 0, math.cos(fi)]); c = np.array([x, y + 0.62, z]) + n * (r * math.cos(math.pi / 8) + 0.012); d.add(slab(-0.30, 0.30, -0.38, 0.38, 0, 0.012).xf(RY(fi), c), "plaster", col, small=True)
        for m, w_ in enumerate(words):
            letters(w_, 0.155, tuple(c + n * 0.016 + [0, 0.15 - 0.22 * m, 0]), fi, "#26231f", thick=0.0)
    sign("TIDNINGAR", (x, y + 2.88, z + 1.6), 1.9, 0.38, 0, board="#8a3f35", tint="#f6e7c4", frame="#f6e7c4"); d.lamp((x, y + 2.1, z + 0.5), power=0.8); d.spot("tidningar", "work", (x, y + 0.02, z - 0.2), 0.0, "kiosk"); d.spot("tidningskund", "stand", (x + 0.2, y, z + 2.2), math.pi)


def dansbanan():
    """A round stand for a band and a floor to dance on. Where the island is when it is pleased with somebody."""
    y = Y1; x0, x1, z0, z1 = 84.0, 94.4, -70.6, -61.4; fl = y + 0.17; floor(x0, x1, z0, z1, fl, "floor", "#ead2a6", cell=1.2, vary=0.16, seed=101, thick=0.17, along=(1, 0, 0))
    for a, b in (((x0, z0), (x1, z0)), ((x0, z1), (x1, z1)), ((x0, z0), (x0, z1)), ((x1, z0), (x1, z1))):
        d.add(beam((a[0], fl - 0.08, a[1]), (b[0], fl - 0.08, b[1]), 0.14, 0.19, colour(WHITE_), ch=0.03), "painted", along=np.array([b[0] - a[0], 0, b[1] - a[1]]), small=False)
    # a star in the middle of the floor, let in with another wood
    for i in range(8):
        a, w = i / 8 * TAU, 0.34 if i % 2 else 0.5; R = 1.5 if i % 2 else 2.3; c = np.array([(x0 + x1) / 2, fl + 0.004, (z0 + z1) / 2]); u, v = np.array([math.sin(a), 0, math.cos(a)]), np.array([math.cos(a), 0, -math.sin(a)]); d.add(Geo([c, c + u * R * 0.32 + v * w * 0.6, c + u * R, c + u * R * 0.32 - v * w * 0.6], [(0, 1, 2), (0, 2, 3)], (0, 1, 0), colour("#8a5636" if i % 2 else "#c4622f")), "floor", gloss=0.4, small=False)
    P = [(x0 + 0.1, z0 + 0.1), (x1 - 0.1, z0 + 0.1), (x1 - 0.1, z1 - 0.1), (x0 + 0.1, z1 - 0.1)]; T = []
    for x, z in P + [((x0 + x1) / 2, z0 + 0.1), ((x0 + x1) / 2, z1 - 0.1)]:
        d.add(pole((x, y, z), (x, y + 4.1, z), 0.07, colour(WHITE_), sides=8), "painted", along=(0, 1, 0), small=False); d.add(ball(0.12, colour(MUSTARD), sides=9, rings=6, at=(x, y + 4.15, z)), "painted", small=True); d.block(x - 0.06, x + 0.06, y, y + 4.1, z - 0.06, z + 0.06, "wood"); T.append(np.array([x, y + 4.0, z]))
    for i, j in ((0, 2), (1, 3), (4, 5), (0, 1), (1, 2), (2, 3), (3, 0)):
        bulbs(T[i], T[j], 0.75 if i < 4 and j - i == 2 else 0.35, 0.62, lamps=2 if j - i == 2 else 1, power=1.0)
    # the stand
    cx, cz, r = 79.6, -66.0, 3.3; b = y + 0.62; d.add(lathe([(r, -0.05), (r, 0.5), (r + 0.1, 0.52), (r + 0.1, 0.62)], 8, colour("#ffffff"), crease=20).at(cx, y, cz), "azulejo", small=False); d.add(lathe([(r + 0.1, 0.62), (0, 0.62)], 8, colour("#ead2a6"), crease=20).at(cx, y, cz), "floor", small=False); drum(cx, cz, r + 0.1, y, b, "wood", 8); cor = [(cx + math.sin((i + 0.5) / 8 * TAU) * 0 + math.sin(i / 8 * TAU) * (r - 0.12), cz + math.cos(i / 8 * TAU) * (r - 0.12)) for i in range(8)]
    for i, (x, z) in enumerate(cor):
        d.add(lathe([(0.11, 0), (0.11, 0.12), (0.06, 0.18), (0.055, 2.3), (0.09, 2.4), (0.11, 2.62)], 9, colour(TEAL_)).at(x, b, z), "metal", small=False); d.block(x - 0.07, x + 0.07, b, b + 2.62, z - 0.07, z + 0.07, "metal"); q = cor[(i + 1) % 8]
        if i not in (1, 2) and i != 6:
            iron_rail([(x, b, z), (q[0], b, q[1])], 0.85, 0.14, TEAL_, knob=False)
        d.add(beam((x, b + 2.56, z), (q[0], b + 2.56, q[1]), 0.08, 0.22, colour(WHITE_), ch=0.02), "painted", along=np.array([q[0] - x, 0, q[1] - z]), small=False)
        for k in range(7):   # a lace of iron under the eaves
            t = (k + 0.5) / 7; m = np.array([x + (q[0] - x) * t, b + 2.38, z + (q[1] - z) * t]); d.add(ball(0.055, colour(WHITE_), sides=6, rings=4, at=tuple(m)), "metal", small=True)
    d.add(lathe([(r + 0.45, 2.62), (r + 0.4, 2.72), (1.6, 3.55), (0.8, 3.95), (0.5, 4.0), (0.5, 4.35), (0.62, 4.4), (0.12, 4.9), (0.03, 5.5), (0, 5.5)], 8, colour("#7fb0a8"), crease=20).at(cx, b, cz), "tin", small=False); d.add(lathe([(r + 0.45, 2.62), (0.0, 3.3)], 8, colour("#f1e6cf"), crease=20).at(cx, b, cz), "painted", both=True, small=False); e = [i / 8 * TAU for i in range(8)]
    Pp = [(cx + math.sin(a) * q, b + h, cz + math.cos(a) * q) for q, h in ((r + 0.42, 2.6), (r + 0.42, 2.72), (0.8, 3.98)) for a in e]; solid_faces(Pp, [f for k in (0, 8) for i in range(8) for f in ((k + i, k + (i + 1) % 8, k + 8 + (i + 1) % 8), (k + i, k + 8 + (i + 1) % 8, k + 8 + i))] + [(0, i + 1, i) for i in range(1, 7)] + [(16, 16 + i, 17 + i) for i in range(1, 7)], "metal")
    d.lamp((cx, b + 2.3, cz), power=2.2); bulbs((cor[1][0], b + 2.5, cor[1][1]), (cor[5][0], b + 2.5, cor[5][1]), 0.1, 0.5); box(cx + r * 0.72, cx + r * 0.72 + 0.7, y, y + 0.32, cz - 1.3, cz + 1.3, "painted", WHITE_, 0.02, solid=True)
    d.put("record_player", (77.7, b + 0.75, -67.6), 0.9); d.put("desk", (77.6, b, -67.7), 0.9 + math.pi); d.put("guitar", (79.2, b, -64.4), 1.4); d.put("stool", (80.1, b, -64.9), 0.4); d.put("mic_desk", (77.3, b + 0.75, -67.0), 1.2)
    sign("DANSBANAN", (cx + r * 0.93, b + 2.62, cz), 2.3, 0.36, math.pi / 2, board="#8c3b2c", tint="#f6e2b3")


def baren():
    """Sista vaagen, the bar at the end of the quay. Straw on its roof, a radio, stools with a view."""
    y = Y1; x0, x1, z0, z1 = 119.8, 131.4, -74.6, -62.6; dk = y + 0.17; floor(x0, x1, z0, z1, dk, "planks", "#e2cda8", seed=120, vary=0.16, thick=0.17, along=(0, 0, 1))
    for a, b in (((x0, z1), (x1, z1)), ((x0, z0), (x0, z1)), ((x1, z0), (x1, z1)), ((x0, z0), (x1, z0))):
        d.add(beam((a[0], dk - 0.09, a[1]), (b[0], dk - 0.09, b[1]), 0.12, 0.2, colour("#a98559"), ch=0.02), "timber", along=np.array([b[0] - a[0], 0, b[1] - a[1]]), small=False)
    hx0, hx1, hz0, hz1 = 121.4, 129.0, -74.3, -69.6; bar = dk + 1.08
    # a counter on three sides, boards upright, a thick top somebody oiled
    for a, b in (((hx0, hz0), (hx0, hz1)), ((hx0, hz1), (hx1, hz1)), ((hx1, hz1), (hx1, hz0))):
        A, B, L, u, o = side(a, b); wall(a, b, dk - 0.05, bar - 0.05, [], "painted", "#3f8f8a", 0.12, inside="#c9a878", foot=dk, damp=0.6); o3 = np.array([o[0], 0, o[1]]); d.add(beam((a[0] - o[0] * 0.12, bar - 0.03, a[1] - o[1] * 0.12), (b[0] - o[0] * 0.12, bar - 0.03, b[1] - o[1] * 0.12), 0.62, 0.075, H.tone(colour("#a8683a"), 0.05), ch=0.02), "floor", gloss=0.5, along=np.array([u[0], 0, u[1]]), small=False); hard_beam(np.subtract(a, np.asarray(o) * 0.06), np.subtract(b, np.asarray(o) * 0.06), dk, bar, 0.5, "wood"); d.add(rope([(a[0] + o[0] * 0.16, dk + 0.2, a[1] + o[1] * 0.16), (b[0] + o[0] * 0.16, dk + 0.2, b[1] + o[1] * 0.16)], 0.022, colour("#c9a03c"), 7, cap=(True, True)), "metal", gloss=0.4, small=True)
    wall((hx1, hz0), (hx0, hz0), dk - 0.05, dk + 2.7, [], "painted", "#e9dcc0", 0.12, foot=dk); wall((hx0, hz0 + 0.12), (hx1, hz0 + 0.12), dk - 0.05, dk + 2.7, [], "painted", "#c98a4e", foot=dk, damp=0.2); d.block(hx0, hx1, dk, dk + 2.7, hz0 - 0.05, hz0 + 0.15, "wood")
    for x in (hx0, (hx0 + hx1) / 2, hx1):
        for z in (hz0, hz1):
            if x != (hx0 + hx1) / 2 or z == hz1:
                d.add(pole((x, dk - 0.1, z), (x, dk + 2.85, z), 0.085, H.tone(colour("#a08055"), 0.08), wob=0.04, seed=int(x)), "bark", along=(0, 1, 0), small=False); d.block(x - 0.08, x + 0.08, dk, dk + 2.8, z - 0.08, z + 0.08, "wood")
    straw_hip(hx0, hx1, hz0, hz1, dk + 2.75, 2.3, 0.95, 5)
    for i, n in enumerate(("shelf_goods_c", "shelf_goods_c", "shelf_goods_a")):
        d.put(n, (122.9 + 1.35 * i, dk, hz0 + 0.14))
    d.put("fridge", (128.45, dk, hz0 + 0.55), 0, tint="#d9a13b"); d.put("coffee_machine", (128.6, bar, -72.9), math.pi / 2); d.put("radio", (122.0, bar, -69.9), 0.25); d.spot("baren-radion", "radio", (122.0, dk, -69.35), 0.0); d.put("bottles", (124.4, bar, -69.9), 0.3); d.put("fruit_bowl", (126.6, bar, -69.85)); d.put("cups", (121.6, bar, -71.6), 1.5); d.put("till", (125.5, bar, -69.8), math.pi)
    for i, x in enumerate((122.4, 123.6, 124.8, 126.0, 127.2, 128.4)):
        d.put("stool_bar", (x, dk, -68.85 + H.g(0.06)), H.u(0, 3), tint=("#e26c50", "#2f8a84", "#d9a13b")[i % 3])
    for i, z in enumerate((-72.4, -71.2)):
        d.put("stool_bar", (120.75, dk, z), 0.5 * i, tint=("#2f8a84", "#e26c50")[i])
    for i, (x, z, a) in enumerate(((122.2, -65.2, 0.1), (126.2, -64.6, -0.05), (129.6, -66.6, 1.5))):
        d.put("table_wood", (x, dk, z), a); d.put("bench_wood", (x + math.sin(a) * 0.8, dk, z + math.cos(a) * 0.8), a); d.put("bench_wood", (x - math.sin(a) * 0.8, dk, z - math.cos(a) * 0.8), a); d.put(("bottles", "lantern_stand", "cups")[i], (x + 0.2, dk + 0.75, z))
    d.lamp((126.2, dk + 0.95, -64.6), power=0.4, size=0.15); d.put("barrel", (120.3, dk, -69.6)); d.put("barrel", (118.9, y, -73.9)); d.put("crate_bottles", (118.9, y, -73.1), 0.4); d.put("jukebox", (120.4, dk, -74.2), 0.0); d.put("pot_palm", (131.0, dk, -63.2)); d.put("pot_palm", (120.3, dk, -63.2), 1.0); d.lamp((120.4, dk + 1.0, -73.5), "#ff8a5a", 0.3, 0.6)
    for i, x in enumerate((123.2, 125.2, 127.2)):
        d.put("lamp_hang", (x, dk + 2.95, -70.4), 0, 1.0, ("#d9a13b", "#e26c50", "#d9a13b")[i]); d.lamp((x, dk + 2.0, -70.4), power=1.2)
    Q = [np.array(q) for q in ((x0 + 0.1, dk + 3.0, z1 + 0.1), (x1 - 0.1, dk + 3.0, z1 + 0.1), (x1 - 0.1, dk + 3.0, -68.0), (x0 + 0.1, dk + 3.0, -68.0))]
    for q in Q[:2] + Q[2:]:
        d.add(pole((q[0], dk - 0.1, q[2]), tuple(q + [0, 0.05, 0]), 0.055, colour("#a08055"), wob=0.03, seed=int(q[0] + q[2])), "bark", along=(0, 1, 0), small=False); d.block(q[0] - 0.05, q[0] + 0.05, dk, q[1], q[2] - 0.05, q[2] + 0.05, "wood")
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 0), (0, 2), (1, 3)):
        bulbs(Q[a], Q[b], 0.5, 0.65, lamps=2 if b - a == 2 else 1, power=0.9)
    wood_rail([(x1 - 0.06, dk, -67.6), (x1 - 0.06, dk, z1 + 0.06), (126.6, dk, z1 + 0.06)], 0.95, "#c9ae85", "timber"); sign("SISTA VÅGEN", ((hx0 + hx1) / 2, dk + 2.52, hz1 + 0.62), 3.4, 0.52, 0, board="#27465f", tint="#f6e2b3", frame="#c9a03c"); d.add([rope([(x, dk + 3.0, hz1 + 0.64), (x, dk + 2.76, hz1 + 0.64)], 0.012, colour("#d8bd8a"), 4) for x in (123.9, 126.5)], "rope", small=True)
    d.put("lifebuoy_post", (118.7, y, -60.0)); shown_board(119.95, dk, -66.6, 2.7, "#e9b44c", "#f6ecd6", math.pi / 2 - 0.2, 0.10, 0.05, 0.58, 61)


def straw(S, courses=5, tooth=0.17, seed=1, thick=0.14, hang=0.42, body=1.0):
    """Palm straw in courses over a slope S(u, v): v 0 at the eave, 1 at the ridge."""
    from places import STRAW, thatch
    k = 0.62 / float(np.mean(STRAW)); out = thatch(Hand(seed), S, courses, tooth, thick, hang, seed, 0.15)
    for i, g in enumerate(out):
        g.c = np.clip(g.c * k * 1.5, 0, 1); d.add(g, "thatch", along=(0, 1, 0.3), both=i < len(out) - 1, sway=np.clip(g.w[:, 0], 0, 1) * 0.6, small=False, longest=3.0)


def straw_hip(x0, x1, z0, z1, eave, rise, over, courses=5, seed=3):
    """A straw roof with four slopes, thick as a loaf."""
    from places import saddle, STRAW
    W, D = x1 - x0, z1 - z0; cx, cz = (x0 + x1) / 2, (z0 + z1) / 2; half = min(W, D) / 2; k = rise / half; L = max(W, D) / 2 - half; al = W >= D; R = half + over; ye = eave - k * over; ridge = eave + rise; hl = max(W, D) / 2 + over
    M = (lambda a, r: (cx + a, cz + r)) if al else (lambda a, r: (cx + r, cz + a))
    for s in (-1, 1):
        def S(u, v, s=s):   # the long slopes
            u, v = np.asarray(u, float), np.asarray(v, float); h = hl + (L - hl) * v; a = (2 * u - 1) * h * s; r = s * R * (1 - v); x, z = M(a, r); return np.stack([x, ye + (ridge - ye) * v - 0.10 * np.sin(np.pi * np.clip(v, 0, 1)), z], -1)

        def E(u, v, s=s):   # the two ends
            u, v = np.asarray(u, float), np.asarray(v, float); r = (2 * u - 1) * R * (1 - v) * -s; a = s * (hl + (L - hl) * v); x, z = M(a, r); return np.stack([x, ye + (ridge - ye) * v - 0.10 * np.sin(np.pi * np.clip(v, 0, 1)), z], -1)
        straw(S, courses, seed=seed + s); straw(E, courses, seed=seed + 5 + s)
    kk = 0.62 / float(np.mean(STRAW)); P = lambda a, r, y: (*M(a, r)[:1], y, M(a, r)[1]); lines = [(P(-L, 0, ridge), P(L, 0, ridge), (0, -0.8, 1), (0, -0.8, -1))] + [(P(a * hl, b * R, ye), P(a * L, 0, ridge), (0, -0.7, b), (a, -0.7, 0)) for a in (-1, 1) for b in (-1, 1)]
    for i, (a, b, l, r) in enumerate(lines):
        if not al:
            l, r = (l[2], l[1], l[0]), (r[2], r[1], r[0])
        ln = np.linspace(a, b, 5)
        for g in saddle(Hand(seed + 20 + i), ln, np.tile(np.array(l, float), (5, 1)), np.tile(np.array(r, float), (5, 1)), 0.34, 0.2, 0.17, seed):
            g.c = np.clip(g.c * kk * 1.5, 0, 1); d.add(g, "thatch", along=(0, 1, 0.3), both=True, small=False, longest=3.0)
    e = np.array([(-hl, -R), (hl, -R), (hl, R), (-hl, R)]); Q = [P(a, r, ye) for a, r in e] + [P(-L, 0, ridge + 0.12), P(L, 0, ridge + 0.12)]; solid_faces(Q, [(0, 1, 2), (0, 2, 3), (0, 1, 5), (0, 5, 4), (2, 3, 4), (2, 4, 5), (1, 2, 5), (3, 0, 4)], "leaf")


def bathing_huts():
    """Five of them on legs in the sand, each in its owner's colours."""
    cols = (("#e26c50", WHITE_), ("#2f8a84", WHITE_), ("#e9b44c", WHITE_), ("#4d86ad", WHITE_), ("#c9708f", WHITE_)); z = -48.6
    for i, (c, w_) in enumerate(cols):
        x = 29.4 + i * 2.95; g = ground(x, z); fl = 2.12 + 0.05 * ((i * 7) % 3); x0, x1, z0, z1 = x - 0.95, x + 0.95, z - 0.95, z + 0.75; top = fl + 2.05
        for px in (x0 + 0.1, x1 - 0.1):
            for pz in (z0 + 0.1, z1 - 0.1, z1 + 0.8):
                d.add(beam((px, g - 0.7, pz), (px, fl - 0.06, pz), 0.12, 0.12, H.tone(colour("#a98f6c"), 0.08)), "timber", along=(0, 1, 0), small=True)
        box(x0 - 0.05, x1 + 0.05, fl - 0.08, fl, z0 - 0.05, z1 + 0.95, "planks", "#e6d3b6", 0.015, solid=True, along=(0, 0, 1))
        for a, b, opn in (((x0, z1), (x1, z1), 1), ((x1, z1), (x1, z0), 0), ((x1, z0), (x0, z0), 0), ((x0, z0), (x0, z1), 0)):   # upright stripes
            A, B, L, u, o = side(a, b); n = 8
            for j in range(n):
                p, q = A + u * L * j / n, A + u * L * (j + 1) / n; wall(p, q, fl, top, [], "painted", c if j % 2 else w_, 0.05, foot=fl, damp=0.25)
        d.block(x0, x1, fl, top, z0, z1, "wood"); gable(x0, x1, z0, z1, top, 0.62, axis="z", over=0.22, verge=0.25, layer="tin", tint="#dfe3dc", pitch_=0.2, amp=0.014, wall_tint=c, wall_layer="painted", barge=w_, rafters=False, gutter=False, seed=130 + i); d.put("door_plain_flat", (x, fl, z1), 0.0, 0.9, c); letters(str(i + 1), 0.24, (x, top + 0.02, z1 + 0.03), 0, w_)
        flight((x, z1 + 0.95 + 0.62), (x, z1 + 0.95), fl - 0.18 * 3, fl, 0.9, 3, tread="timber", tint="#c9ae85", riser="timber", rtint="#b99a72", foot=g - 0.4)
    d.put("towel", (31.0, ground(31, -44.2) + 0.02, -44.2), 0.3); d.put("deck_chair_sea", (34.2, ground(34.2, -44.6), -44.6), 0.2); d.put("bucket", (36.6, ground(36.6, -45.6), -45.6), tint="#e26c50")


def beach():
    """What people carry down to the water, and what the water carried up."""
    G = lambda x, z: float(ground(float(x), float(z)))
    for i, x in enumerate((-10, 66, 120)):
        z = (-38.4, -40.0, -47.0)[i]; d.put("board_rack_6", (x, G(x, z) - 0.05, z), 0.04 * (i - 1)); d.spot(f"racket-{('vaster', 'mitten', 'oster')[i]}", "rack", (x + (1.2 if i == 0 else -1.2 if i == 1 else 1.0), G(x, z + 1.4), z + 1.4), 0.0, ("Strandtrappan", "Mitten", "Vid baren")[i])
    d.put("volley_net", (-25, G(-25, -42), -42), 0.06); d.put("lifebuoy_post", (13.4, G(13.4, -46), -46)); d.put("lifebuoy_post", (72, G(72, -47), -47), 0.2)
    for i, (n, x, z, a) in enumerate((("deck_chair", 6.2, -45.8, 0.15), ("deck_chair_sun", 7.4, -45.4, -0.1), ("towel_sea", 3.4, -42.6, 0.4), ("towel_sun", 1.8, -43.2, 0.25), ("cool_box", 2.7, -44.6, 0.8), ("towel", 47.8, -42.4, -0.3), ("deck_chair_sea", 49.4, -44.2, 0.1), ("towel_sea", 88.0, -45.2, 0.2), ("deck_chair", 90.4, -46.4, 0.25), ("deck_chair_sun", 91.7, -46.2, -0.05), ("cool_box", 91.0, -45.2, 0.4), ("towel_sun", 101.6, -46.6, -0.2), ("boat_row", -33.0, -41.4, 0.5), ("boat_row_up", -37.4, -44.6, 1.2), ("net_heap", -30.2, -43.6, 0.3), ("buoy_ball", -34.6, -44.6, 0), ("boat_row", 107.4, -45.6, -0.35), ("fish_boxes", 113.4, -48.4, 0.3), ("dinghy_trolley", 100.6, -49.8, 0.2), ("crab_pots", 104.8, -49.4, 0.5))):
        d.put(n, (x, G(x, z) + (0.012 if "towel" in n else -0.02), z), a, tint={"boat_row": "#4d86ad", "boat_row_up": "#e9b44c", "cool_box": "#e26c50"}.get(n))
    for x, z, c in ((2.8, -43.6, None), (48.8, -43.2, "#f0d9a0"), (90.9, -46.9, None)):
        d.put("parasol_open_coral" if c is None else "parasol_open", (x, G(x, z) - 0.15, z), x, tint=c)
    # the lookout's tower: a ladder, a roof, a flag that says what the sea is like
    x, z = 72.6, -43.0; g = G(x, z); fl = g + 2.7
    for sx in (-1, 1):
        for sz in (-1, 1):
            d.add(beam((x + sx * 1.35, g - 0.8, z + sz * 1.35), (x + sx * 0.95, fl + (2.15 if sz < 0 else 2.0), z + sz * 0.95), 0.13, 0.13, H.tone(colour(WHITE_), 0.04)), "painted", along=(0, 1, 0), small=False)
        d.add(beam((x + sx * 1.25, g + 0.3, z - 1.25), (x + sx * 1.05, fl - 0.3, z + 1.05), 0.05, 0.1, colour(WHITE_)), "painted", along=(0, 1, 0), small=False)
    box(x - 1.25, x + 1.25, fl - 0.1, fl, z - 1.2, z + 1.35, "planks", "#e6d3b6", 0.015, solid=True, along=(0, 0, 1)); wood_rail([(x - 1.15, fl, z + 1.25), (x - 1.15, fl, z - 1.1), (x + 1.15, fl, z - 1.1), (x + 1.15, fl, z + 1.25)], 0.9, "#e26c50"); gable(x - 1.2, x + 1.2, z - 1.2, z + 1.2, fl + 2.05, 0.6, over=0.25, verge=0.2, layer="tin", tint="#e26c50", pitch_=0.2, amp=0.014, wall_tint=WHITE_, wall_layer="painted", rafters=False, gutter=False, seed=140, ends_=(True, True)); d.put("ladder_3", (x, fl - 2.95, z + 1.42), 0.0); d.line("ladder", (x, g + 0.05, z + 1.58), (x, fl + 0.05, z + 1.58), yaw=math.pi); d.put("chair_wood", (x - 0.4, fl, z - 0.3), 0.1, tint="#e26c50"); d.spot("badvakten", "sit", (x - 0.4, fl + 0.45, z - 0.3), 0.0, "badvakt"); sign("BADVAKT", (x, fl - 0.42, z + 1.36), 1.6, 0.34, 0, board="#e26c50"); d.put("flag", (x + 1.0, fl + 1.6, z + 1.1), 0.6)


def promenade():
    y = Y1
    boat_shed(-39.6, 4.0, 5.4, FALU, "rooftile", "#e9d2c4", 62, number="1"); boat_shed(-26.6, 4.2, 5.0, "#d99f36", "tin", "#c9d0cc", 63, number="2"); boat_shed(-21.4, 3.9, 5.6, "#3f7f86", "tin", "#b9c4c0", 64, number="3")
    d.put("boat_row", (-36.0, y + 0.08, -73.4), 0.15, tint="#f0e2c4"); d.put("net_rack", (-17.4, y, -73.6), 0.1); d.put("crab_pots", (-18.6, y, -75.6), 0.0); d.put("fish_boxes", (-24.0, y, -70.6), 0.3); d.put("buoy_can", (-41.9, y, -71.0), tint="#d3472f"); d.put("barrel", (-29.2, y, -72.4)); d.put("paint_tins", (-34.8, y, -71.6), 0.4); d.put("oars", (-28.9, y, TERR), 0.0); d.put("rope_coil", (-23.8, y, -71.9)); d.put("dinghy_trolley", (-26.8, y, -68.6), 0.1, tint="#dfe6da")
    kiosk(); paper_stand(); dansbanan(); baren(); bathing_huts(); beach()
    for i, x in enumerate((-45.2, -35, -25, -16.5, -4.5, 4.5, 12.6, 28.4, 37, 45, 53.6, 68.6, 76.0, 97.6, 104.4, 114.4)):
        palm(x, -60.9, y, 6.6 + H.u(0, 2.6), (H.g(0.6), H.u(0.4, 1.7)), seed=60 + i)
    for i, x in enumerate((-40.4, -30.0, -20.6, 0.2, 8.6, 33.0, 41.4, 49.6, 71.8, 100.8, 111.0)):
        d.put("bench", (x, YD, -57.5), 0.0, tint=("#7fae9c", "#c4622f", "#5d8a7a", "#d9a13b", "#4d86ad")[i % 5])
    for i, x in enumerate((-44, -31, -14, 14.4, 25.6, 39, 51, 70, 99.6, 116.6)):
        d.put("lamp_post", (x, y, -58.9)); d.lamp((x, y + 3.2, -58.9), power=1.6)
    for x in (15.4, 24.6):   # rinse off before the shop
        d.put("shower", (x, y, -61.2)); d.spot(f"dusch-{int(x)}", "stand", (x, y + 0.05, -60.5), 0.0, "dusch")
    for n, x, z, a, t in (("bin", 27.0, -59.4, 0, None), ("bin", 96.0, -72.0, 0, None), ("bin", -12.2, -59.2, 0, None), ("bicycle", 30.6, -73.8, 0.6, "#4d86ad"), ("bicycle", 31.5, -73.9, 0.5, "#e26c50"), ("moped", 34.4, -74.2, 0.8, "#d9a13b"), ("board_rack_6", 9.6, -75.9, 0, None), ("planter_stone", 54.6, -75.8, 0, None), ("planter_stone", 66.4, -75.8, 0, None), ("planter_stone", 96.0, -75.9, 0, None), ("pot_lemon", 108.2, -75.6, 0, None), ("pot_agave", 95.8, -73.8, 0.4, None), ("barrel_flowers", 51.2, -75.9, 0, None), ("telescope", 104.0, -54.0, 0.0, None), ("telescope", 32.0, -54.0, 0.2, None), ("vending_machine", 116.5, -75.8, 0.0, "#e26c50"), ("deck_chair", 109.6, -70.2, 0.3, None), ("deck_chair_sea", 111.0, -70.0, 0.05, None), ("deck_chair_sun", 112.4, -70.2, -0.2, None), ("table_wood", 106.0, -68.0, 0.0, None), ("bench_wood", 106.0, -67.2, 0.0, None), ("bench_wood", 106.0, -68.8, 0.0, None), ("longboard_wheels", 48.4, -68.4, 0.9, None), ("guitar", 101.6, -57.9, 0.2, None), ("cat_bowl", -23.9, -76.4, 0, None), ("sacks", -31.4, -75.4, 0.2, None), ("fountain_wall", 90.0, TERR, 0.0, None), ("letter_box_wall", 38.8, TERR, 0.0, None), ("lifebuoy", 56.6, TERR, 0.0, None), ("signpost", 24.4, -63.4, 0.3, None), ("handcart", 53.4, -74.4, 1.2, None)):
        d.put(n, (x, y + (1.35 if n in ("letter_box_wall", "lifebuoy") else YD - y if z > -58.2 else 0.0), z), a, tint=t)
    for x in (102.6, 114.2):
        d.add(pole((x, y, -73.6), (x, y + 3.9, -73.6), 0.06, colour(WHITE_), sides=8), "painted", along=(0, 1, 0), small=False); d.add(pole((x, y, -67.4), (x, y + 3.9, -67.4), 0.06, colour(WHITE_), sides=8), "painted", along=(0, 1, 0), small=False); d.block(x - 0.06, x + 0.06, y, y + 3.9, -73.66, -73.54, "wood"); d.block(x - 0.06, x + 0.06, y, y + 3.9, -67.46, -67.34, "wood")   # the front two stand back from where one runs
    bulbs((102.6, y + 3.8, -73.6), (114.2, y + 3.8, -67.4), 0.7, lamps=2, power=0.9); bulbs((114.2, y + 3.8, -73.6), (102.6, y + 3.8, -67.4), 0.7, lamps=0); bulbs((94.3, y + 4.0, -70.5), (102.6, y + 3.8, -73.6), 0.6, lamps=1); bulbs((94.3, y + 4.0, -61.5), (102.6, y + 3.8, -67.4), 0.6, lamps=1); flags((102.6, y + 3.8, -73.6), (114.2, y + 3.8, -73.6), 0.6)
    # sand for the long line from the tower to land in
    d.add(ball(1.0, colour("#ffffff"), sides=16, rings=6).xf(np.diag([2.1, 0.32, 2.6]), (60, YD - 0.02, -55.8)), "sand", small=False)
    for s in (-1, 1):
        d.add(beam((60 + s * 2.3, YD + 0.12, -58.6), (60 + s * 2.3, YD + 0.12, -52.9), 0.16, 0.24, colour("#a98559")), "timber", along=(0, 0, 1), small=False); d.add(beam((57.6, YD + 0.12, -55.8 + s * 2.85), (62.4, YD + 0.12, -55.8 + s * 2.85), 0.16, 0.24, colour("#a98559")), "timber", along=(1, 0, 0), small=False)
    d.block(57.9, 62.1, YD, YD + 0.16, -58.4, -53.2, "sand")


# ======================================================================
# his home
# ======================================================================

def plank_path(pts, wide=1.15):
    """Boards laid on the sand, following it."""
    p = np.asarray(pts, float); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]); n = int(L[-1] / 0.19)
    for i in range(n):
        t = (i + 0.5) * L[-1] / n; x, z = np.interp(t, L, p[:, 0]), np.interp(t, L, p[:, 1]); k = min(np.searchsorted(L, t, side="right") - 1, len(p) - 2); u = unit(p[k + 1] - p[k]); o = np.array([-u[1], u[0]]) * wide / 2 * H.u(0.9, 1.08); a, b = np.array([x, z]) - o, np.array([x, z]) + o; e = H.g(0.03); ya, yb = ground(*a) + 0.045, ground(*b) + 0.045
        d.add(beam((a[0] + u[0] * e, ya, a[1] + u[1] * e), (b[0] - u[0] * e, yb, b[1] - u[1] * e), 0.155, 0.045, H.tone(colour(H.pick(["#d9c09a", "#c9ae85", "#e6d2ac", "#b39670"])), 0.08), ch=0.01), "timber", along=(b[0] - a[0], 0, b[1] - a[1]), small=False)
    m = max(1, int(L[-1] / 0.8)); at = [np.array([np.interp(t, L, p[:, 0]), np.interp(t, L, p[:, 1])]) for t in np.linspace(0, L[-1], m + 1)]
    for a, b in zip(at[:-1], at[1:]):   # he walks on them, not in them
        g = float(ground(*((a + b) / 2))); hard_beam(a, b, g - 0.2, g + 0.066, wide, "wood")


def home():
    """One room, a porch as big again, a hammock, and more boards than chairs."""
    G = lambda x, z: float(ground(float(x), float(z))); fl = 2.06; x0, x1, z0, z1 = -71.4, -65.4, -48.6, -44.6; dx0, dx1, dz1 = -72.0, -61.6, -40.4; dz0 = -49.0
    # the deck, on posts in the sand
    floor(dx0, dx1, dz0, dz1, fl, "planks", "#e0cba6", cell=1.2, vary=0.18, seed=150, thick=0.12, along=(0, 0, 1))
    for a, b in (((dx0, dz0), (dx1, dz0)), ((dx0, dz1), (dx1, dz1)), ((dx0, dz0), (dx0, dz1)), ((dx1, dz0), (dx1, dz1))):
        d.add(beam((a[0], fl - 0.11, a[1]), (b[0], fl - 0.11, b[1]), 0.1, 0.2, H.tone(colour("#a98559"), 0.06), ch=0.02), "timber", along=np.array([b[0] - a[0], 0, b[1] - a[1]]), small=False)
    for x in np.linspace(dx0 + 0.15, dx1 - 0.15, 5):
        for z in np.linspace(dz0 + 0.2, dz1 - 0.15, 4):
            d.add(pole((x, G(x, z) - 0.7, z), (x, fl - 0.1, z), 0.1, H.tone(colour("#8d7354"), 0.1), seed=int(x * z)), "bark", along=(0, 1, 0), small=False)
    for i in range(16):
        x = H.u(dx0 + 0.2, dx1 - 0.2); a = H.u(dz1 - 3.6, dz1 - 1.6); d.add(beam((x, fl + 0.004, a), (x, fl + 0.006, a + H.u(1.0, 1.6)), 0.16, 0.03, H.tone(colour(H.pick(["#ead2a4", "#b99a72", "#f0dcb4"])), 0.08), ch=0.008), "timber", along=(0, 0, 1), small=True)
    flight((-67.6, dz1 + 1.05), (-67.6, dz1), fl - 0.17 * 4, fl, 2.2, 4, tread="timber", tint="#c9ae85", riser="timber", rtint="#a98f6c", foot=G(-67.6, dz1) - 0.4); flight((dx1 + 0.8, -46.4), (dx1, -46.4), fl - 0.17 * 3, fl, 1.5, 3, tread="timber", tint="#c9ae85", riser="timber", rtint="#a98f6c", foot=G(dx1, -46.4) - 0.4)
    # the room: weathered boards, a front that folds up
    top = fl + 2.5; col, inn = "#9cc4bd", "#f1e8d5"
    F = plank_wall((x0, z1), (x1, z1), fl - 0.05, top, [(0.6, 1.6, fl - 0.05, fl + 2.1), (2.3, 5.4, fl + 0.95, fl + 2.1)], col, inn, 0.12); frame(F, 0.6, 1.6, fl, fl + 2.1, 0.12, sill=False); frame(F, 2.3, 5.4, fl + 0.95, fl + 2.1, 0.12)
    A = plank_wall((x1, z1), (x1, z0), fl - 0.05, top, [(1.3, 2.5, fl + 1.05, fl + 2.0)], col, inn, 0.12); frame(A, 1.3, 2.5, fl + 1.05, fl + 2.0, 0.1); panes(A, 1.3, 2.5, fl + 1.05, fl + 2.0, 2, 2, -0.05); plank_wall((x1, z0), (x0, z0), fl - 0.05, top, [], col, inn, 0.12); B = plank_wall((x0, z0), (x0, z1), fl - 0.05, top, [(1.3, 2.5, fl + 1.05, fl + 2.0)], col, inn, 0.12); frame(B, 1.3, 2.5, fl + 1.05, fl + 2.0, 0.1); panes(B, 1.3, 2.5, fl + 1.05, fl + 2.0, 2, 2, -0.05)
    for x in (x0, x1):
        for z in (z0, z1):
            d.add(beam((x, fl, z), (x, top, z), 0.18, 0.18, colour(TRIM), ch=0.015, up=(0, 0, 1)), "painted", along=(0, 1, 0), small=False)
    # the shutter propped up over the counter, the counter
    b_ = [beam((x0 + 2.3 + 0.31 * i + 0.155, fl + 2.16, z1 + 0.06), (x0 + 2.3 + 0.31 * i + 0.155, fl + 2.42, z1 + 1.15), 0.3, 0.035, H.tone(colour("#dd6a4c"), 0.07), ch=0.008) for i in range(10)]; d.add(b_, "painted", along=(0, 0.25, 1), small=False); d.add([rope([(x0 + 2.45, fl + 1.0, z1 + 0.2), (x0 + 2.45, fl + 2.36, z1 + 1.0)], 0.02, colour(OAK), 6), rope([(x0 + 5.25, fl + 1.0, z1 + 0.2), (x0 + 5.25, fl + 2.36, z1 + 1.0)], 0.02, colour(OAK), 6)], "timber", small=True)
    box(x0 + 2.2, x0 + 5.5, fl + 0.92, fl + 0.98, z1 - 0.3, z1 + 0.42, "timber", "#d9b98c", 0.015, solid=True, along=(1, 0, 0)); d.put("cups", (x0 + 3.0, fl + 0.98, z1 + 0.15)); d.put("fruit_bowl", (x0 + 4.7, fl + 0.98, z1 + 0.05)); d.put("stool_bar", (x0 + 3.1, fl, z1 + 0.85), tint="#d9a13b"); d.put("stool_bar", (x0 + 4.3, fl, z1 + 0.9), 1.0, tint="#e26c50")
    straw_hip(x0, x1, z0, z1, top, 2.0, 0.75, 5, seed=31)
    # what is in it
    d.put("bed", (-70.7, fl, -47.2), 0.0); d.put("rug", (-68.6, fl, -46.6), 1.4); d.put("desk", (-66.0, fl, -47.5), -math.pi / 2); d.put("radio", (-65.9, fl + 0.75, -47.9), -1.3); d.put("books", (-65.95, fl + 0.75, -47.2), 0.3); d.put("chair_wood", (-66.7, fl, -47.4), 1.3, tint="#5fa79e"); d.put("shelf_goods_b", (-68.6, fl, z0 + 0.13)); d.put("picture_c", (-67.3, fl + 1.6, z0 + 0.13)); d.put("lantern_hang", (-68.4, fl + 2.5, -46.4)); d.lamp((-68.4, fl + 2.0, -46.4), power=1.1); d.put("cool_box", (-66.1, fl, -45.3), 0.2, tint="#4d86ad"); d.put("guitar", (-69.4, fl, z1 - 0.45), 2.6)
    d.put("lantern_hang", (-70.3, fl + 2.35, z1 + 0.6)); d.lamp((-70.3, fl + 1.9, z1 + 0.6), power=0.9)
    # the porch: chairs that look at the lagoon, wax, a towel over the rail
    for a in (((dx0 + 0.08, fl, dz0 + 0.3), (dx0 + 0.08, fl, dz1 - 0.06), (-69.0, fl, dz1 - 0.06)), ((-66.2, fl, dz1 - 0.06), (dx1 - 0.08, fl, dz1 - 0.06), (dx1 - 0.08, fl, -45.4))):
        wood_rail(a, 0.9, "#e9dcc0", "painted")
    d.put("deck_chair_sea", (-70.6, fl, -41.8), 0.1); d.put("deck_chair", (-64.6, fl, -41.8), -0.15); d.put("crate", (-69.6, fl, -41.7), 0.2); d.put("bottles", (-69.6, fl + 0.32, -41.7)); d.put("pot_agave", (-62.2, fl, -41.0), 0.5); d.put("pot_geranium", (-71.6, fl, -44.9))
    # his boards
    rx, rz = -63.4, -48.55; d.put("board_rack_6", (rx, fl, rz + 0.02), 0.0)
    # the row grew longer than the porch, so the porch grew after it: two more, on newer boards
    ax0, ax1, az0, az1 = dx1 - 0.02, dx1 + 1.42, dz0, dz0 + 1.62; floor(ax0, ax1, az0, az1, fl, "planks", "#f2e2c2", cell=0.8, vary=0.1, seed=151, thick=0.12, along=(1, 0, 0))
    for a, b in (((ax0, az0), (ax1, az0)), ((ax0, az1), (ax1, az1)), ((ax1, az0), (ax1, az1))):
        d.add(beam((a[0], fl - 0.11, a[1]), (b[0], fl - 0.11, b[1]), 0.1, 0.2, H.tone(colour("#cfae80"), 0.05), ch=0.02), "timber", along=np.array([b[0] - a[0], 0, b[1] - a[1]]), small=False)
    for x, z in ((ax1 - 0.12, az0 + 0.12), (ax1 - 0.12, az1 - 0.12)):
        d.add(pole((x, G(x, z) - 0.7, z), (x, fl - 0.1, z), 0.09, colour("#b39470"), seed=int(x * z)), "bark", along=(0, 1, 0), small=False)
    for x in (ax0 + 0.05, ax1 - 0.08):
        d.add(beam((x, fl, rz - 0.06), (x, fl + 1.2, rz - 0.06), 0.09, 0.09, colour("#cfae80"), ch=0.012, up=(0, 0, 1)), "timber", along=(0, 1, 0), small=False)
    d.add(beam((ax0, fl + 1.12, rz - 0.02), (ax1 - 0.03, fl + 1.12, rz - 0.02), 0.05, 0.12, colour("#cfae80"), ch=0.012), "timber", along=(1, 0, 0), small=False); d.add(beam((ax0 + 0.1, fl + 0.03, rz + 0.5), (ax1 - 0.1, fl + 0.03, rz + 0.5), 0.05, 0.06, colour("#cfae80"), ch=0.012), "timber", along=(1, 0, 0), small=True); d.block(ax0, ax1 - 0.03, fl + 1.06, fl + 1.18, rz - 0.06, rz + 0.02, "wood")
    for i, x in enumerate((-1.5, -0.9, -0.3, 0.3, 0.9, 1.5, 2.1, 2.7)):
        d.spot(f"hemma-{i + 1}", "rack", (rx + x, fl + 0.05, rz + 0.26), 0.0, "hemma")
    # the hammock, the fire, the shower, the box for letters
    hx, hz = -76.0, -42.6; d.put("hammock_posts", (hx, G(hx, hz) - 0.03, hz), 0.25); d.spot("hemma-hangmattan", "hammock", (hx, G(hx, hz), hz + 0.7), 0.25, "hemma"); palm(-78.4, -44.6, None, 7.4, (0.8, 1.2), seed=90, ring=False); palm(-60.4, -51.6, None, 8.2, (-0.6, 1.4), seed=91, ring=False); palm(-73.8, -50.6, None, 6.6, (0.5, -0.4), seed=92, ring=False)
    d.put("crate", (-74.95, G(-74.95, -41.15) - 0.02, -41.15), 0.35, tint="#d8c09a"); d.put("radio", (-74.97, G(-74.95, -41.15) + 0.30, -41.17), -0.75)   # what is heard from the hammock comes out of this
    fx, fz = -66.4, -34.8; d.put("fire_ring", (fx, G(fx, fz) - 0.03, fz)); d.lamp((fx, G(fx, fz) + 0.5, fz), "#ff8a3c", 0.4, 1.3)
    for i, a in enumerate((0.5, 2.1, 3.6, 5.2)):
        x, z = fx + math.sin(a) * 1.75, fz + math.cos(a) * 1.75
        if i % 2:
            d.put("deck_chair_sun" if i == 1 else "stool", (x, G(x, z) - 0.02, z), a + math.pi)
        else:
            t = np.array([math.cos(a), 0, -math.sin(a)]); p = np.array([x, G(x, z) + 0.16, z]); d.add(pole(p - t * 0.95, p + t * 0.95, 0.2, colour("#9a8468"), wob=0.05, seed=i, sides=10, segs=4), "bark", along=t, small=False); hard_beam((p - t * 0.9)[[0, 2]], (p + t * 0.9)[[0, 2]], p[1] - 0.2, p[1] + 0.19, 0.36, "wood")
        d.spot(f"elden-{i + 1}", "sit", (x, G(x, z) + (0.36, 0.3, 0.36, 0.45)[i], z), a + math.pi, "eld")
    d.put("shower", (-60.6, G(-60.6, -43.4) - 0.02, -43.4), 0.5); d.put("letter_box", (-59.6, G(-59.6, -50.0), -50.0), 1.0, tint="#e26c50"); washing((-73.0, G(-73, -50.5) + 2.2, -50.5), (-60.6, G(-61, -51.4) + 2.4, -51.4), 0.25, seed=77); d.put("bicycle_lean", (-63.6, G(-63.6, -49.2), dz0 - 0.02), math.pi, tint="#5fa79e")
    for i, (a, b) in enumerate((((-65.6, fl + 2.6, z1 + 0.5), (-61.7, fl + 3.3, dz1 + 0.05)), ((-71.2, fl + 2.6, z1 + 0.5), (-71.9, fl + 3.3, dz1 + 0.05)), ((-71.9, fl + 3.3, dz1 + 0.05), (-61.7, fl + 3.3, dz1 + 0.05)))):
        bulbs(a, b, 0.35, 0.6, lamps=1, power=0.8)
    for x in (-71.9, -61.7):
        d.add(pole((x, fl - 0.3, dz1 + 0.05), (x, fl + 3.4, dz1 + 0.05), 0.05, colour("#a08055"), seed=int(x)), "bark", along=(0, 1, 0), small=False)
    flags((-61.7, fl + 3.3, dz1 + 0.05), (-58.0, G(-58, -33) + 2.6, -33.0), 0.4); d.add(pole((-58.0, G(-58, -33) - 0.6, -33.0), (-58.0, G(-58, -33) + 2.75, -33.0), 0.05, colour("#a08055"), seed=5), "bark", along=(0, 1, 0), small=False)
    for i, (L, c, s) in enumerate(((2.3, "#f3e4c5", "#2f8a84"), (2.0, "#e26c50", None))):   # two that will never go out again hold up the fence
        shown_board(-73.4 - 0.7 * i, G(-73.6, -47.6) - 0.25, -47.4 + 0.2 * i, L, c, s, 1.2, 0.12, 0.06 - 0.12 * i, 0.55, 70 + i)
    way_to_town(); plank_path([(-67.6, -39.2), (-67.2, -36.9)], 1.4); sign("HEMMA", (x0 + 1.1, fl + 2.32, z1 + 0.07), 1.0, 0.26, 0, board="#e8d6b0", tint="#8a3f35", face="italic")


def way_to_town():
    """The first thing he sees in the morning: boards in the sand, a rope along them, and the whole town at the end of it."""
    G = lambda x, z: float(ground(float(x), float(z))); W = [(-60.7, -46.4), (-57.6, -48.2), (-54.4, -52.6), (-51.2, -57.4), (-48.1, -61.0)]; plank_path(W); h = Hand(7710)
    p = np.array(W); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]); tops = []
    for i, t in enumerate(np.arange(1.9, L[-1] - 0.6, 2.7)):   # posts on the side of the sea, and a rope one can sit on once
        k = min(np.searchsorted(L, t, side="right") - 1, len(p) - 2); u = unit(p[k + 1] - p[k]); q = np.array([np.interp(t, L, p[:, 0]), np.interp(t, L, p[:, 1])]) + np.array([-u[1], u[0]]) * (1.12 + h.g(0.05)); g = G(*q); hh = 0.88 + h.g(0.04)
        d.add(pole((q[0], g - 0.5, q[1]), (q[0] + h.g(0.03), g + hh, q[1] + h.g(0.03)), 0.075, H.tone(colour("#b79e7c"), 0.07), wob=0.05, seed=300 + i, sides=8, segs=2), "bark", along=(0, 1, 0), small=False); d.add(lathe([(0.078, -0.16), (0.082, 0.0), (0.0, 0.03)], 8, colour(WHITE_)).at(q[0], g + hh, q[1]), "painted", small=False); d.block(q[0] - 0.07, q[0] + 0.07, g, g + hh, q[1] - 0.07, q[1] + 0.07, "wood"); tops.append(np.array([q[0], g + hh - 0.17, q[1]]))
        for j in range(3):
            tuft(h.pick(["grass_a", "grass_b", "grass_b", "flowers_a"]), q[0] + h.g(0.24), g - 0.02, q[1] + h.g(0.24), h.u(0, 3), h.u(0.6, 1.05), colour("#e9e2a8"))
    for a, b in zip(tops[:-1], tops[1:]):
        d.add(rope(sag(a, b, 0.2, 7), 0.02, colour("#e6d3a6"), 6), "rope", small=False)
    # three that somebody will fetch before breakfast
    for i, (x, z, l, c, s_, a, r) in enumerate(((-54.9, -45.2, 2.05, "#e26c50", "#f6ecd6", -1.25, 0.05), (-54.1, -44.5, 2.6, "#f0e2c4", "#2f8a84", -1.35, -0.04), (-53.2, -44.7, 1.9, "#4d86ad", None, -1.2, 0.07))):
        g = G(x, z); shown_board(x, g - 0.24, z, l, c, s_, a, 0.05, r, 0.55, 120 + i); d.block(x - 0.24, x + 0.24, g, g + l - 0.35, z - 0.05, z + 0.05, "wood", 0, a)
        tuft("grass_b", x + 0.3, g - 0.02, z + 0.1, h.u(0, 3), 0.5, colour("#e9e2a8"))
    # what the place is called, for him who has only been here all his life
    x, z, a = -57.7, -51.8, -0.80; g = G(x, z); n = np.array([math.sin(a), 0, math.cos(a)]); d.add(beam((x, g - 0.6, z), (x, g + 2.05, z), 0.1, 0.1, colour("#b79e7c"), ch=0.015, up=tuple(n)), "timber", along=(0, 1, 0), small=False); d.block(x - 0.06, x + 0.06, g, g + 2.0, z - 0.06, z + 0.06, "wood")
    sign("SALTVIK", tuple(np.array([x, g + 1.80, z]) + n * 0.055), 1.25, 0.34, a, board="#27465f", tint="#f6efdd", frame="#f6efdd"); sign("40 STEG", tuple(np.array([x, g + 1.42, z]) + n * 0.055), 0.85, 0.24, a, board="#e2b04a", tint="#27465f")
    for i in range(16):   # beach grass, thicker towards the wall
        x, z = h.u(-59.5, -48.6), h.u(-62.5, -51.5)
        if min(np.linalg.norm(p[k] + (p[k + 1] - p[k]) * t - [x, z]) for k in range(len(p) - 1) for t in np.linspace(0, 1, 9)) > 1.0:
            tuft(h.pick(["grass_a", "grass_b", "grass_b"]), x, G(x, z) - 0.02, z, h.u(0, 3), h.u(0.6, 1.1), colour("#e9e2a8"))


# ======================================================================
# things nobody calls a playground, and the cove behind the last quay
# ======================================================================

def play():
    G = lambda x, z: float(ground(float(x), float(z)))
    # bars on the sand: somebody's gymnasium, open day and night
    for x0, x1, z, h in ((2.0, 4.2, -48.2, 2.35), (4.2, 6.6, -48.2, 2.75), (6.6, 8.6, -48.2, 2.1)):
        g = max(G(x0, z), G(x1, z)); d.add(rope([(x0, g + h, z), (x1, g + h, z)], 0.022, colour("#8b9296"), 8, cap=(True, True)), "metal", gloss=0.5, small=False); d.line("bar", (x0, g + h, z), (x1, g + h, z))
    for x, h in ((2.0, 2.6), (4.2, 3.0), (6.6, 3.0), (8.6, 2.35)):
        g = G(x, -48.2); d.add(beam((x, g - 0.8, -48.2), (x, g + h, -48.2), 0.17, 0.17, H.tone(colour("#a98559"), 0.07), ch=0.025, up=(0, 0, 1)), "timber", along=(0, 1, 0), small=False); d.block(x - 0.085, x + 0.085, g - 0.5, g + h, -48.285, -48.115, "wood")
    g = G(5.4, -45.6)
    for x in (4.6, 5.25):   # two to walk along on one's hands
        for z in (-46.6, -44.8):
            d.add(rope([(x, g - 0.4, z), (x, g + 1.12, z)], 0.024, colour("#8b9296"), 7), "metal", small=False)
        d.add(rope([(x, g + 1.12, -47.0), (x, g + 1.12, -44.4)], 0.024, colour("#d9a13b"), 8, cap=(True, True)), "metal", gloss=0.4, small=False); d.block(x - 0.03, x + 0.03, g + 1.06, g + 1.15, -47.0, -44.4, "metal")
    # a mast with a rope and a bell nobody has asked about
    x, z = 10.6, -47.6; g = G(x, z); d.add(pole((x, g - 0.8, z), (x, g + 5.6, z), 0.13, colour("#b9a48a"), wob=0.05, seed=4, segs=4, taper=(1.2, 0.8)), "bark", along=(0, 1, 0), small=False); d.line("pole", (x, g, z), (x, g + 5.4, z)); d.block(x - 0.09, x + 0.09, g, g + 5.5, z - 0.09, z + 0.09, "wood", HOLDS)
    d.add(pole((x - 1.0, g + 5.3, z), (x + 1.0, g + 5.3, z), 0.05, colour("#a98559")), "timber", along=(1, 0, 0), small=False); d.add(rope([(x + 0.8, g + 5.3, z), (x + 0.8, g + 1.0, z)], 0.028, colour("#d8bd8a"), 6, cap=(True, True)), "rope", along=(0, 1, 0), small=False); d.line("swing", (x + 0.8, g + 5.25, z), (x + 0.8, g + 1.0, z)); d.cut("bunting", (x, g + 5.25, z + 0.03), 0.0, pin="top", scale=0.6)
    # a line between two palms, low enough to fall from
    a, b = (97.85, Y1 + 0.62, -60.9), (104.15, Y1 + 0.62, -60.9); d.add(rope(np.linspace(a, b, 6), 0.026, colour("#e26c50"), 5), "cloth", small=False); d.line("rope", a, b)
    for q in (a, b):
        s = -1 if q is a else 1; d.add(lathe([(0.2, -0.09), (0.215, 0), (0.2, 0.09)], 9, colour("#d9c9a4")).at(q[0] + s * 0.24, q[1], q[2]), "cloth", small=True)
    # boule: sand in a frame, the same four men since the frame was new
    x0, x1, z0, z1 = 56.6, 67.4, -75.2, -72.2; floor(x0, x1, z0, z1, Y1 + 0.035, "sand", "#e6d2ae", seed=160, hard=True, vary=0.1, thick=0.2)
    for p, q in (((x0, z0), (x1, z0)), ((x0, z1), (x1, z1)), ((x0, z0), (x0, z1)), ((x1, z0), (x1, z1))):
        d.add(beam((p[0], Y1 + 0.07, p[1]), (q[0], Y1 + 0.07, q[1]), 0.14, 0.2, H.tone(colour("#b99a72"), 0.05), ch=0.02), "timber", along=np.array([q[0] - p[0], 0, q[1] - p[1]]), small=False)
    for i, (x, z, c) in enumerate(((64.2, -73.6, "#8c949a"), (64.6, -73.9, "#8c949a"), (65.1, -73.4, "#b08a4e"), (63.6, -74.3, "#b08a4e"), (64.5, -73.2, "#e2572f"), (58.6, -74.2, "#8c949a"))):
        d.add(ball(0.04 if i != 4 else 0.02, colour(c), sides=8, rings=6, at=(x, Y1 + 0.07 if i != 4 else Y1 + 0.055, z)), "metal", gloss=0.6, small=True)
    d.put("bench", (62.0, Y1, -76.2), 0.0, tint="#5d8a7a")
    # the hoist on the beam over the street: down it, or up
    x, z = 20.0, -100.3; d.add(rope([(x, Y2 + 5.2, z), (x + 0.02, Y2 + 2.4, z), (x, Y2 + 0.75, z)], 0.03, colour("#d8bd8a"), 7, cap=(True, True)), "rope", along=(0, 1, 0), small=False); d.line("pole", (x, Y2 + 0.4, z), (x, Y2 + 5.3, z)); d.add(ball(0.1, colour("#d8bd8a"), sides=8, rings=6, at=(x, Y2 + 0.72, z)), "rope", small=True)
    # the swing in the square's tree
    x, z = 96.3, -85.0; d.line("swing", (x, Y2 + 4.9, z), (x, Y2 + 0.9, z))


def cove():
    """Fiskarviken: a jetty, boats pulled up, nets. The town's back, and its best side."""
    G = lambda x, z: float(ground(float(x), float(z))); x0, x1, z0, z1, y = 157.3, 159.5, -70.2, -51.4, 1.34
    floor(x0, x1, z0, z1, y, "planks", "#d6c4a2", cell=1.1, vary=0.22, seed=170, thick=0.12, along=(1, 0, 0))
    for x in (x0 + 0.12, x1 - 0.12):
        d.add(beam((x, y - 0.14, z0), (x, y - 0.14, z1), 0.12, 0.2, colour("#94795a"), ch=0.02), "timber", along=(0, 0, 1), small=False)
        for i, z in enumerate(np.linspace(z0 + 0.5, z1 - 0.2, 7)):
            top = y + (0.75 if i in (3, 6) else 0.02); d.add(pole((x + (0.1 if x > 158 else -0.1), G(x, z) - 0.8, z), (x + (0.1 if x > 158 else -0.1), top, z), 0.12, H.tone(colour("#7d6549"), 0.1), wob=0.03, seed=int(x + z)), "bark", along=(0, 1, 0), small=False)
            if top > y + 0.1:
                q = x + (0.1 if x > 158 else -0.1); d.block(q - 0.12, q + 0.12, y - 0.2, top, z - 0.12, z + 0.12, "wood"); d.add(lathe([(0.15, 0), (0.15, 0.04), (0, 0.06)], 8, colour(WHITE_)).at(q, top, z), "painted", small=True)
    d.put("ladder_3", (158.4, y - 2.6, z1 + 0.02), 0.0); d.line("ladder", (158.4, -0.9, z1 + 0.18), (158.4, y + 0.1, z1 + 0.18), yaw=math.pi)
    d.put("lamp_post", (157.62, y, -53.0)); d.lamp((157.62, y + 3.2, -53.0), power=1.2); d.put("net_heap", (158.7, y, -61.4), 0.4); d.put("fish_boxes", (159.0, y, -56.6), 0.1); d.put("bucket", (157.9, y, -52.4), tint="#4d86ad"); d.put("lifebuoy_post", (159.2, y, -65.4), -0.3); d.put("rope_coil", (157.8, y, -58.8))
    for i, (n, x, z, a, t) in enumerate((("boat_row", 138.4, -70.6, 0.35, "#e9b44c"), ("boat_row_up", 141.8, -67.6, 0.9, "#4d86ad"), ("boat_row", 145.0, -65.6, 0.2, "#c4622f"), ("boat_row_up", 165.2, -70.8, -0.4, "#f0e2c4"), ("boat_row", 168.4, -68.6, -0.2, "#5d8a7a"), ("dinghy_trolley", 171.8, -71.6, -0.5, "#dfe6da"), ("net_rack", 144.6, -72.6, 0.12, None), ("net_rack", 147.8, -72.0, 0.2, None), ("net_rack", 163.2, -74.2, -0.06, None), ("crab_pots", 155.8, -72.4, 0.4, None), ("crab_pot", 154.8, -71.2, 1.2, None), ("fish_boxes", 149.4, -70.4, 0.5, None), ("buoy_can", 161.2, -72.4, 0, "#d3472f"), ("buoy_ball", 160.6, -71.4, 0, "#e9b44c"), ("buoy_spar", 154.2, -74.4, 0, None), ("table_wood", 149.8, -74.4, 0.05, None), ("bench_wood", 149.8, -73.6, 0.05, None), ("bench_wood", 149.8, -75.2, 0.05, None), ("barrel", 146.4, -75.4, 0, None), ("oars", 142.0, TERR, 0.0, None), ("anchor", 157.0, TERR, 0.0, None), ("net_heap", 140.6, -74.0, 1.0, None), ("crate_stack", 170.4, -75.6, 0.4, None))):
        d.put(n, (x, G(x, z) - (0.04 if "boat" in n else 0.0), z), a, tint=t)
    d.put("cups", (149.9, G(149.8, -74.4) + 0.74, -74.4)); d.put("lantern_stand", (149.4, G(149.8, -74.4) + 0.74, -74.3)); d.lamp((149.4, G(149.8, -74.4) + 1.0, -74.3), power=0.6)
    for i, (x, z, a) in enumerate(((156.4, -50.6, 0.25), (161.0, -51.8, -0.1))):   # two that are afloat
        d.put("boat_row", (x, -0.15, z), a, tint=("#c9d6d2", "#98402f")[i])
    for a, b in (((143.4, 3.6, TERR), (147.8, 2.6, -72.0)),):
        d.add(rope(sag(np.array(a), np.array(b), 0.4, 6), 0.015, colour("#d8bd8a"), 5), "rope", small=True)
    for x in (138.6, 154.8, 169.0):   # rings in the wall, nets over it to climb by
        d.cut("net", (x, Y2 - 0.1, TERR + 0.10), 0.0, pin="top", wide=2.6, high=2.7, bow=0.12, tint=colour("#c9b48c")); d.block(x - 1.2, x + 1.2, 1.3, Y2 - 0.05, TERR, TERR + 0.08, "cloth", HOLDS)


# ======================================================================
# signs, posters and what grows where nobody planted it: all of it out of the cut-out picture
# ======================================================================

def tuft(kind, x, y, z, yaw, scale=1.0, tint=(1, 1, 1), lean=0.0):
    """Something small that grows: two cards across each other."""
    for a in (0.0, 1.45):
        d.cut(kind, (x, y - 0.02, z), yaw + a, scale=scale * H.u(0.9, 1.1), pin="foot", tint=tint, lean=lean if a == 0 else 0, cells=(2, 3), sway=0.35)


def creeper(x, y, z, yaw, w, h, seed=0, tint="#ffffff"):
    """Ivy hangs down a wall from its top edge: at the middle of the edge."""
    hh = Hand(6100 + seed); s = np.array([math.cos(yaw), 0, -math.sin(yaw)]); o = np.array([math.sin(yaw), 0, math.cos(yaw)]); n = max(2, round(w / 0.66)); c = colour(tint)
    for i in range(n):   # long here, short there: a curtain has a straight hem, a plant has none
        q = min(2.5, h * 1.1) * (0.40 + 0.60 * (0.5 + 0.5 * math.sin(i * 1.7 + seed * 2.3))) * hh.u(0.8, 1.2); p = np.array([x, y + hh.u(0.0, 0.10), z]) + s * (((i + 0.5) / n - 0.5) * w + hh.g(0.09)) + o * (0.05 + hh.u(0, 0.07))
        d.cut("creeper", tuple(p), yaw + hh.g(0.14), pin="top", wide=hh.u(0.8, 1.25), high=q, bow=0.12, cells=(3, 4), tint=c * hh.u(0.78, 1.0), sway=0.12)
    for i in range(int(w / 0.5) + 1):   # and it is thickest where it comes over the edge
        p = np.array([x, y + hh.u(-0.16, 0.10), z]) + s * ((i + 0.5) / (int(w / 0.5) + 1) - 0.5) * (w + 0.5) + o * hh.u(0.08, 0.16); d.cut("leaves_a", tuple(p), yaw + hh.g(0.3), scale=hh.u(0.32, 0.52), turn=hh.u(0, TAU), bow=0.12, tint=colour("#739c4c") * c * hh.u(0.8, 1.05), sway=0.15)


def signs():
    y = Y2; f = NZ1 + 0.02
    for x, h in ((-17.85, 2.86), (40.3, 3.29), (87.35, 2.57), (140.86, 2.57), (-32.3, 2.57)):   # where no downpipe, ledge or awning goes across it
        d.cut("street_storgatan", (x, y + h, f), 0.0)
    for x, z, a in ((-18.58, -103.2, -math.pi / 2), (39.38, -103.9, -math.pi / 2), (76.62, -103.2, math.pi / 2), (128.62, -103.2, math.pi / 2), (173.38, -103.0, -math.pi / 2)):   # at the foot of each stair, the name of what is up it
        d.cut("street_trappgrand", (x, y + 2.7, z), a)
    for x in (-33.8, 8.1, 46.0, 74.2, 107.2):
        d.cut("street_kajen", (x, Y1 + 1.62, TERR + 0.02), 0.0, scale=0.9)
    # what is on: pasted over what was on
    for i, (n, x, yy, z, a, t) in enumerate((("poster_mormor", -3.6, 0.93, TERR + 0.015, 0, 0.03), ("poster_dans", -3.0, 0.98, TERR + 0.018, 0, -0.04), ("poster_sill", 9.7, 0.95, TERR + 0.015, 0, 0.02), ("poster_radio", 24.6, 0.94, TERR + 0.015, 0, -0.02), ("poster_mormor", 25.2, 0.9, TERR + 0.018, 0, 0.05), ("poster_dans", 51.2, 0.95, TERR + 0.015, 0, 0.0), ("poster_katt", 66.0, 0.96, TERR + 0.015, 0, -0.03), ("poster_glass", 39.6, 0.96, TERR + 0.015, 0, 0.02), ("poster_dans", 82.4, 0.95, TERR + 0.015, 0, -0.02), ("poster_radio", 83.05, 0.99, TERR + 0.018, 0, 0.04), ("poster_sill", 112.6, 0.94, TERR + 0.015, 0, 0.0))):
        d.cut(n, (x, Y1 + yy, z), a, turn=t)
    for n, x, h_, z, a, t in (("poster_mormor", -45.385, 1.7, -97.6, math.pi / 2, 0.02), ("poster_dans", -45.385, 1.72, -88.8, math.pi / 2, -0.03), ("poster_katt", -33.4, 1.75, f, 0, 0.02), ("poster_katt", 45.9, 1.72, f, 0, -0.03), ("poster_sill", 116.4, 1.65, f, 0, 0.0), ("poster_radio", 139.35, 1.7, f, 0, 0.03), ("poster_sill", 88.02, 1.85, -108.6, math.pi / 2, -0.02), ("poster_glass", 30.98, 1.7, -86.2, -math.pi / 2, 0.02), ("poster_mormor", 55.98, 1.7, -88.4, -math.pi / 2, 0.02), ("poster_dans", 65.02, 1.65, -87.0, math.pi / 2, -0.04), ("poster_mormor", 158.18, 1.7, -103.0, -math.pi / 2, 0.0), ("poster_katt", 127.62, 1.7, -90.6, math.pi / 2, 0.04)):
        d.cut(n, (x, y + h_, z), a, turn=t)
    d.cut("sign_oppet", (18.0, BF + 1.75, BZ1 + 0.06), 0.0, turn=0.03); d.cut("sign_oppet", (47.9, y + 1.8, f - 0.02), 0.0, turn=-0.04); d.cut("sign_stangt", (-6.2, y + 1.65, f), 0.0, turn=0.02); d.cut("sign_hyr", (-26.6, Y1 + 3.12, TERR + 0.05 + 5.0 + 0.03), 0.0, scale=1.2); d.cut("sign_lugn", (129.03 + 0.62, Y1 + 0.17 + 2.5, -72.0), math.pi / 2, scale=0.9)


def green():
    """In the cracks, along the feet of the walls, over the edges."""
    y = Y2; h = Hand(6400)
    for i in range(46):   # along the terrace wall on Kajen
        x = h.u(-46, 117)
        if min(abs(x - q) - w / 2 for q, w in DOWN) < 0.4 or 17 < x < 23 or 39 < x < 47 or -42.5 < x < -19:
            continue
        k = h.pick(["grass_a", "grass_b", "grass_a", "flowers_b", "flowers_a", "fern"]); tuft(k, x, Y1, TERR + 0.08, h.g(0.3), h.u(0.35, 0.65) * (0.8 if k == "fern" else 1))
    for i in range(40):   # and along the backs and sides of the houses on the terrace
        a = h.pick([((-43, -84.5), (-31, -84.5)), ((31, -83.3), (41, -83.3)), ((56, -84.1), (65, -84.1)), ((119, -83.9), (127.6, -83.9)), ((137, -86.3), (142.6, -86.3)), ((157, -84.3), (167.4, -84.3)), ((41.1, -83.6), (41.1, -92)), ((65.1, -84.4), (65.1, -92)), ((55.9, -84.4), (55.9, -92)), ((14.35, -79), (14.35, -92))]); t = h.u(); x, z = a[0][0] + (a[1][0] - a[0][0]) * t, a[0][1] + (a[1][1] - a[0][1]) * t
        k, a, q = h.pick(["grass_a", "grass_b", "grass_b", "flowers_a", "flowers_b"]), h.u(0, 3), h.u(0.35, 0.6)
        if any(abs(x - u) < w and abs(z - v) < 0.3 for u, v, w in ((-39.6, -84.5, 1.6), (-34.4, -84.5, 0.8), (36.0, -83.3, 0.8), (63.7, -84.1, 0.8), (123.3, -83.9, 1.1), (138.6, -86.3, 0.8), (162.2, -84.3, 0.8))):
            H.u(), H.u(); continue      # not in a door that somebody goes through every day
        tuft(k, x, y, z, a, q)
    for i, (x, z, w, hh, a, top, t) in enumerate(((3.8, NZ0 + 0.02, 7.6, 2.6, 0.0, Y3 + 0.02, "#ffffff"), (92.0, -106.88, 6.6, 1.4, 0.0, Y3 - 0.05, "#ffffff"), (112.2, -106.88, 6.6, 1.3, 0.0, Y3 - 0.05, "#e9f0d8"), (-44.6, NZ0 + 0.02, 2.0, 2.4, 0.0, Y3, "#ffffff"), (-46.98, -82.0, 4.2, 1.2, -math.pi / 2, y - 0.02, "#ffffff"), (137.0, -89.2, 3.6, 2.2, -math.pi / 2, y + 2.65, "#dfe8c8"), (185.02, -86.0, 6.0, 1.8, math.pi / 2, y - 0.02, "#ffffff"), (140.0, TERR + 0.02, 5.0, 1.6, 0.0, y - 0.02, "#ffffff"), (163.0, TERR + 0.02, 6.4, 2.0, 0.0, y - 0.02, "#eef4dc"), (177.0, TERR + 0.02, 4.0, 1.7, 0.0, y - 0.02, "#ffffff"), (147.0, TERR + 0.02, 2.6, 1.0, 0.0, y - 0.02, "#ffffff"), (-31.0, -89.0, 3.0, 1.6, math.pi / 2, y + 2.8, "#dfe8c8"))):
        creeper(x, top, z, a, w, hh, i, t)
    # the gardens beside the grand stair: ferns, big leaves, flowers
    for s in (-1, 1):
        x0, x1 = (88.4, 95.0) if s < 0 else (109.0, 115.6)
        for i in range(16):
            x, z = h.u(x0, x1), h.u(-106.5, -104.3); k = ["fern", "big_leaf", "flowers_a", "grass_b", "fern", "flowers_b", "big_leaf", "leaves_a"][i % 8]; tuft(k, x, Y2 + 2.24, z, h.u(0, 3), {"fern": 0.95, "big_leaf": 0.8, "leaves_a": 0.8}.get(k, 1.0) * h.u(0.8, 1.15), colour("#79a052") if k == "leaves_a" else (1, 1, 1))
    for i in range(22):   # round the feet of the palms and in the ring of the big tree
        a = i / 22 * TAU + h.g(0.1); r = h.u(0.7, 1.9); tuft(["fern", "flowers_b", "grass_a", "flowers_a"][i % 4], 93.0 + math.sin(a) * r, y + 0.42, -87.2 + math.cos(a) * r, h.u(0, 3), h.u(0.45, 0.75))


# ======================================================================
# pictures: in the paving of the quay, on the walls, and what is put out to be sat on, stood on and jumped on
# ======================================================================
SLATE, FOAM, DEEP, SEA_, CORAL_, SUNNY = "#4b555b", "#f7f1e2", "#1f5f70", "#5fa3a8", "#dd6a48", "#e3ab48"


def curve(p, each=4, closed=True):
    """A round line through the points."""
    p = np.asarray(p, float); n = len(p); out = []
    for i in range(n if closed else n - 1):
        a, b, c, e = (p[(i + k) % n] if closed else p[min(max(i + k, 0), n - 1)] for k in (-1, 0, 1, 2))
        for t in np.arange(each) / each:
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - e) * t * t + (3 * b - a - 3 * c + e) * t ** 3))
    return np.array(out + ([] if closed else [p[-1]]))


class Picture:
    """
    Flat shapes, each of one colour, one laid over the other: on the ground (x east, y north), or on a wall that looks along yaw
    (x to the right of one who stands before it, y up). Every shape lies a hair higher than the one before.
    """
    def __init__(self, at, yaw=None, scale=1.0, turn=0.0, layer=None, step=0.0022):
        self.at, self.yaw, self.k, self.turn, self.n, self.step = np.asarray(at, float), yaw, scale, turn, 0, step; self.layer = layer or ("cobble" if yaw is None else "plaster")

    def lay(self, p, t, col, layer=None, vary=0.05, **k):
        p = np.asarray(p, float) * self.k; c, s = math.cos(self.turn), math.sin(self.turn); x, y = p[:, 0] * c - p[:, 1] * s, p[:, 0] * s + p[:, 1] * c; self.n += 1; up = np.full(len(p), 0.005 + self.step * self.n)
        if self.yaw is None:
            P, n = self.at + np.stack([x, up, -y], 1), np.array([0, 1.0, 0])
        else:
            M = RY(self.yaw); P, n = self.at + np.stack([x, y, up], 1) @ M.T, M @ np.array([0, 0, 1.0])
        g = Geo(P, t, n, H.tone(colour(col), vary)); g.wind_up(); d.add(g, layer or self.layer, small=False, cast=False, longest=3.0, **k); return self

    def area(self, p, col, **k):
        from mathutils.geometry import tessellate_polygon
        return self.lay(p, np.array(tessellate_polygon([[(q[0], q[1], 0) for q in np.asarray(p, float)]]), int).reshape(-1, 3), col, **k)

    def band(self, p, wide, col, closed=False, **k):
        p = np.asarray(p, float); u = np.roll(p, -1, 0) - np.roll(p, 1, 0) if closed else np.gradient(p, axis=0); u = u / (np.linalg.norm(u, axis=1)[:, None] + 1e-9); o = np.stack([-u[:, 1], u[:, 0]], 1) * (np.broadcast_to(wide, len(p)) / 2)[:, None]; n = len(p); i = np.arange(n if closed else n - 1); j = (i + 1) % n
        return self.lay(np.concatenate([p - o, p + o]), np.concatenate([np.stack([i, j, j + n], 1), np.stack([i, j + n, i + n], 1)]), col, **k)

    def disc(self, c, r, col, n=20, **k):
        a = np.arange(n) / n * TAU; i = np.arange(1, n - 1); return self.lay(np.stack([c[0] + np.cos(a) * r, c[1] + np.sin(a) * r], 1), np.stack([0 * i, i, i + 1], 1), col, **k)

    def ring(self, c, r, wide, col, n=30, **k):
        a = np.arange(n) / n * TAU; return self.band(np.stack([c[0] + np.cos(a) * r, c[1] + np.sin(a) * r], 1), wide, col, closed=True, **k)


def medal(x, z, y, kind, r=2.5, turn=0.0):
    """A round picture in the paving, small stones on edge, as the harbour's masons lay them in winter."""
    P = Picture((x, y, z), None, r, turn); P.disc((0, 0), 1.0, SLATE, 30); P.disc((0, 0), 0.94, FOAM, 30); P.ring((0, 0), 0.86, 0.035, SEA_); pol = lambda a, q: (math.cos(a) * q, math.sin(a) * q)
    if kind == "sol":
        for i in range(16):
            a = i / 16 * TAU; q = 0.80 if i % 2 else 0.68; w = 0.15; P.area([pol(a - w, 0.36), pol(a, q), pol(a + w, 0.36)], CORAL_ if i % 2 else SUNNY)
        P.disc((0, 0), 0.38, SUNNY); P.disc((-0.13, 0.08), 0.045, SLATE, 8); P.disc((0.13, 0.08), 0.045, SLATE, 8); P.band(curve([(-0.17, -0.09), (-0.08, -0.17), (0.08, -0.17), (0.17, -0.09)], 3, False), 0.035, SLATE)
    elif kind == "fiskar":
        for i, c in enumerate((SEA_, CORAL_, DEEP)):
            a = i / 3 * TAU; k = lambda u, v: (math.cos(a + u) * (0.5 + v), math.sin(a + u) * (0.5 + v)); s = np.linspace(-0.62, 0.62, 9); w = 0.20 * np.sqrt(np.clip(1 - (s / 0.64) ** 2, 0, 1)) * (1 - 0.25 * s); P.area([k(u, v) for u, v in zip(s, w)] + [k(u, -v) for u, v in zip(s[::-1], w[::-1])], c); P.area([k(0.50, 0.0), k(0.92, 0.19), k(0.80, 0.0), k(0.92, -0.19)], c); P.disc(k(-0.40, 0.045), 0.032, FOAM, 8); P.band([k(-0.22, 0.13), k(-0.17, 0.0), k(-0.22, -0.13)], 0.025, FOAM)
    elif kind == "ros":
        for i in range(8):
            a = math.pi / 2 + (i % 4) * math.pi / 2 + (math.pi / 4 if i < 4 else 0); q, w = (0.56, 0.15) if i < 4 else (0.82, 0.19); P.area([(0, 0), pol(a, q), pol(a + math.pi / 4, w)], SEA_ if i < 4 else SLATE); P.area([(0, 0), pol(a - math.pi / 4, w), pol(a, q)], FOAM if i < 4 else CORAL_); P.band([pol(a, q), pol(a - math.pi / 4, w)], 0.012, SLATE)
        P.disc((0, 0), 0.07, SUNNY, 10)
    elif kind == "blackfisk":
        for i in range(8):
            s = 1 if i < 4 else -1; b = -math.pi / 2 + s * (0.28 + 0.50 * (i % 4)); t = np.linspace(0, 1, 9); rr = 0.12 + 0.62 * t; aa = b + s * (0.35 * np.sin(t * 5.2) * t) ; P.band(np.stack([np.cos(aa) * rr, np.sin(aa) * rr + 0.04], 1), 0.13 * (1 - t) + 0.025, CORAL_)
        P.area(curve([(-0.17, 0.05), (-0.25, 0.32), (-0.15, 0.56), (0.0, 0.63), (0.15, 0.56), (0.25, 0.32), (0.17, 0.05), (0.0, -0.03)], 3), CORAL_); P.disc((-0.085, 0.22), 0.055, FOAM, 8); P.disc((0.085, 0.22), 0.055, FOAM, 8); P.disc((-0.075, 0.205), 0.026, SLATE, 6); P.disc((0.095, 0.205), 0.026, SLATE, 6)
    elif kind == "snacka":
        t = np.linspace(0, 1, 34); q = 0.035 * np.exp(t * 2.75); a = t * 2.35 * TAU + 0.6
        for i in range(0, 33, 3):
            m = slice(i, min(i + 4, 34)); P.band(np.stack([np.cos(a[m]) * q[m], np.sin(a[m]) * q[m]], 1), q[m] * 0.60, (SLATE, SEA_, CORAL_)[(i // 3) % 3])
    return P


def waves(x0, x1, z, y, length=4.6, high=0.42):
    """Three lines of dark and blue stones that go like the sea does. One walks along them without noticing."""
    n = max(4, round((x1 - x0) / 0.58)); x = np.linspace(x0, x1, n + 1); w = high * np.sin(x / length * TAU)
    for o, wide, c in ((0.62, 0.46, SLATE), (0.0, 0.2, SEA_), (-0.62, 0.46, SLATE)):
        Picture((0, y, z)).band(np.stack([x, w + o], 1), wide, c)


def sail(P4, col, sag=0.35, seed=0, post=True, ground_y=Y1, stripe=None):
    """A cloth between four posts, two corners high and two low. Shade for those under it; for one who comes from above, something else."""
    A, B, C, D = (np.asarray(p, float) for p in P4); n = 6; u, v = np.meshgrid(np.linspace(0, 1, n + 1), np.linspace(0, 1, n + 1), indexing="ij"); pull = lambda a: a + 0.10 * np.sin(math.pi * a) * np.sign(0.5 - a) * 0
    S = (A * ((1 - u) * (1 - v))[..., None] + B * (u * (1 - v))[..., None] + C * (u * v)[..., None] + D * ((1 - u) * v)[..., None]); m = S.mean((0, 1)); inn = 0.13 * (np.sin(math.pi * u) * (np.abs(v - 0.5) > 0.49) + np.sin(math.pi * v) * (np.abs(u - 0.5) > 0.49)); S = S + (m - S) * [1, 0, 1] * inn[..., None]; S[..., 1] -= sag * 16 * (u * (1 - u) * v * (1 - v)) * 0.6
    c = np.broadcast_to(colour(col), S.shape).copy()
    if stripe:
        c[np.arange(n + 1) % 2 == 1] = colour(stripe)
    g = sheet(S, c * (1 + 0.05 * fbm(S.reshape(-1, 3) * 1.4, 2, seed).reshape(S.shape[:2])[..., None])); g.n = np.where((g.n[:, 1] < 0)[:, None], -g.n, g.n); g.wind_up(); d.add(g, "cloth", both=True, small=False, sway=(np.sin(math.pi * u) * np.sin(math.pi * v) * 0.22).ravel())
    q = m - [0, sag * 0.6, 0]; c4 = [p + (m - p) * [0.06, 0, 0.06] for p in (A, B, C, D)]; P = np.array([*c4, q, *(p - [0, 0.07, 0] for p in c4), q - [0, 0.07, 0]]); F = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (6, 5, 9), (7, 6, 9), (8, 7, 9), (5, 8, 9)] + [f for i in range(4) for f in ((i, 5 + i, 5 + (i + 1) % 4), (i, 5 + (i + 1) % 4, (i + 1) % 4))]; F = np.array(F)
    nn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); want = np.where(np.arange(len(F))[:, None] < 4, [[0, 1.0, 0]], np.where(np.arange(len(F))[:, None] < 8, [[0, -1.0, 0]], (P[F].mean(1) - P.mean(0)) * [1, 0, 1])); bad = (nn * want).sum(1) < 0; F[bad] = F[bad][:, ::-1]; h = Geo.__new__(Geo); h.p, h.t = P, F; d.solid(h, "cloth", BOUNCE)
    if post:
        for p in (A, B, C, D):
            o = unit((p - m) * [1, 0, 1]); f = np.array([p[0] + o[0] * 0.15, ground_y, p[2] + o[2] * 0.15]); t = np.array([p[0] + o[0] * 0.30, p[1] + 0.25, p[2] + o[2] * 0.30]); d.add(pole(f, t, 0.055, colour(WHITE_), sides=7), "painted", along=(0, 1, 0), small=False); d.add(rope([p, t - [0, 0.12, 0]], 0.012, colour("#e7dcc2"), 4), "rope", small=True); d.block(f[0] - 0.06, f[0] + 0.06, ground_y, t[1], f[2] - 0.06, f[2] + 0.06, "wood")


def chessman(kind, x, z, y, col, seed=0):
    """Turned out of ship's timber, tall as a child. They stay out all winter."""
    k = {"pawn": ([(0.21, 0), (0.21, 0.07), (0.13, 0.13), (0.075, 0.24), (0.07, 0.44), (0.13, 0.48), (0.05, 0.52), (0.12, 0.60), (0.125, 0.68), (0.07, 0.77), (0, 0.79)], 0.79), "rook": ([(0.24, 0), (0.24, 0.09), (0.16, 0.17), (0.125, 0.62), (0.19, 0.69), (0.205, 0.92), (0.14, 0.92), (0.13, 0.86), (0, 0.86)], 0.92), "bishop": ([(0.23, 0), (0.23, 0.08), (0.14, 0.17), (0.08, 0.66), (0.16, 0.71), (0.07, 0.76), (0.135, 0.89), (0.09, 1.03), (0.03, 1.11), (0.045, 1.15), (0, 1.19)], 1.15), "queen": ([(0.26, 0), (0.26, 0.09), (0.16, 0.2), (0.09, 0.80), (0.18, 0.86), (0.08, 0.92), (0.18, 1.14), (0.10, 1.13), (0.05, 1.20), (0, 1.24)], 1.2), "king": ([(0.26, 0), (0.26, 0.09), (0.16, 0.2), (0.095, 0.86), (0.19, 0.92), (0.085, 0.98), (0.17, 1.18), (0.06, 1.24), (0, 1.25)], 1.25), "knight": ([(0.24, 0), (0.24, 0.09), (0.16, 0.17), (0.15, 0.30), (0, 0.32)], 1.05)}[kind]
    tn = H.tone(colour(col), 0.05); d.add(lathe(k[0], 9, tn).at(x, y, z), "painted", small=False)
    if kind == "king":
        d.add([beam((x, y + 1.22, z), (x, y + 1.46, z), 0.05, 0.05, tn, up=(0, 0, 1)), beam((x - 0.08, y + 1.37, z), (x + 0.08, y + 1.37, z), 0.05, 0.05, tn)], "painted")
    if kind == "knight":   # the horse of this board has never been on land
        o = curve([(-0.10, 0.28), (-0.13, 0.50), (-0.05, 0.68), (-0.10, 0.86), (-0.02, 1.02), (0.10, 1.03), (0.17, 0.93), (0.31, 0.86), (0.30, 0.80), (0.15, 0.80), (0.12, 0.68), (0.17, 0.50), (0.12, 0.28)], 2); g = prism(o, -0.06, 0.06, tn); g.xf(RX(-math.pi / 2)); g.xf(RY(seed * 1.3), (x, y, z)); d.add(g, "painted", small=False)
    d.block(x - 0.15, x + 0.15, y, y + k[1] - 0.02, z - 0.15, z + 0.15, "wood")


def chess(x0, z0, y, c=0.8):
    """The big board on the quay. The game on it is a real one, and black has had to think since Thursday."""
    P = Picture((x0, y, z0), layer="flag", step=0.002); s = 8 * c; P.area([(-0.22, 0.22), (s + 0.22, 0.22), (s + 0.22, -s - 0.22), (-0.22, -s - 0.22)], SLATE, layer="cobble"); P.area([(0, 0), (s, 0), (s, -s), (0, -s)], "#f3ead6")
    for i in range(8):
        for j in range(8):
            if (i + j) % 2:
                Picture((x0, y + 0.004, z0), layer="flag").area([(i * c, -j * c), ((i + 1) * c, -j * c), ((i + 1) * c, -(j + 1) * c), (i * c, -(j + 1) * c)], "#6d8a8c", vary=0.1)
    for q, (k, i, j) in enumerate((("king", 6, 0), ("rook", 5, 0), ("pawn", 5, 1), ("pawn", 6, 1), ("pawn", 7, 2), ("bishop", 4, 2), ("knight", 2, 3), ("queen", 1, 1), ("pawn", 0, 1), ("king", 6, 7), ("rook", 3, 7), ("pawn", 5, 6), ("pawn", 6, 6), ("pawn", 7, 6), ("queen", 3, 4), ("knight", 5, 5), ("pawn", 4, 4), ("bishop", 1, 6))):
        chessman(k, x0 + (i + 0.5) * c + H.g(0.05), z0 + (j + 0.5) * c + H.g(0.05), y, "#f1e8d4" if q < 9 else "#45606a", q)
    for q, (i, k, col) in enumerate(((1, "pawn", "#45606a"), (2.1, "bishop", "#45606a"), (3.0, "pawn", "#45606a"), (4.2, "knight", "#45606a"))):   # what has been taken stands beside, and may be sat on
        chessman(k, x0 + i * c, z0 - 0.72 + H.g(0.06), y, col, q + 3)
    d.spot("schack-vit", "play", (x0 + 3.4 * c, y + 0.02, z0 + s + 0.7), math.pi); d.spot("schack-svart", "stand", (x0 + 5.2 * c, y + 0.02, z0 - 0.9), 0.0); d.spot("schack-rad", "stand", (x0 + s + 0.8, y + 0.02, z0 + 3.0), -math.pi / 2)


def fence_board(x, y, z, yaw, L, wide, col, bandc=None, bitten=0.0, turn=0.0):
    """An old board screwed to a wall: only its shape and its paint, which is all that was left of it."""
    t = np.linspace(-1, 1, 15); w = wide / 2 * np.clip(1 - np.abs(t) ** 2.6, 0, 1) ** 0.75 * (1 - 0.12 * t); y_ = (t + 1) / 2 * L; o = [(a, b) for a, b in zip(w, y_)] + [(-a, b) for a, b in zip(w[::-1][1:-1], y_[::-1][1:-1])]
    if bitten:
        o = [(a, min(b, L * bitten + 0.10 * math.sin(a * 37) + 0.05 * math.sin(a * 91))) for a, b in o if b < L * bitten + 0.4]
    P = Picture((x, y, z), yaw, 1.0, turn, "painted", 0.012); P.area([(a * 1.02, b) for a, b in o], mix(colour(col), colour(SLATE), 0.5)); P.n += 1; P.area(o, col, gloss=0.35)
    if bandc:
        P.band([(0, L * 0.05), (0, L * ((bitten or 1) - 0.06))], 0.05, bandc)
    return P


def mural_wave(at, yaw, s=1.0):
    """The gable everybody tells you to turn left at."""
    P = Picture(at, yaw, s, 0.0, "plaster", 0.003); P.disc((0.95, 1.35), 0.72, SUNNY, 26); P.ring((0.95, 1.35), 0.90, 0.07, SUNNY, 30)
    P.area(curve([(-2.6, 0.0), (-2.3, 0.55), (-1.7, 1.25), (-0.95, 1.85), (-0.1, 2.12), (0.55, 1.98), (0.92, 1.62), (0.98, 1.22), (0.78, 0.98), (0.52, 0.98), (0.45, 1.16), (0.55, 1.30), (0.42, 1.46), (0.10, 1.44), (-0.16, 1.14), (-0.14, 0.72), (0.18, 0.36), (0.8, 0.14), (1.7, 0.10), (2.6, 0.0)], 3), DEEP)
    P.area(curve([(-2.6, 0.0), (-2.1, 0.42), (-1.5, 1.02), (-0.9, 1.52), (-0.38, 1.70), (-0.40, 1.42), (-0.48, 0.95), (-0.30, 0.50), (0.12, 0.17), (0.7, 0.0)], 3), SEA_)
    for k in range(4):
        q = curve([(-2.2 + 0.36 * k, 0.12 + 0.02 * k), (-1.62 + 0.31 * k, 0.62 + 0.03 * k), (-1.10 + 0.22 * k, 1.12 + 0.06 * k), (-0.72 + 0.12 * k, 1.42 + 0.08 * k)], 4, False); P.band(q, 0.055 * np.linspace(0.3, 1, len(q)), FOAM)
    q = curve([(-1.0, 1.93), (-0.1, 2.19), (0.62, 2.03), (0.99, 1.64), (1.05, 1.2), (0.80, 0.92), (0.47, 0.93), (0.38, 1.17), (0.50, 1.31)], 4, False); P.band(q, 0.10 * np.linspace(0.4, 1.1, len(q)), FOAM)
    for x, y, r in ((1.22, 1.02, 0.05), (1.32, 1.34, 0.035), (1.12, 0.82, 0.03), (1.42, 0.92, 0.028), (1.24, 1.62, 0.03)):
        P.disc((x, y), r, FOAM, 8)
    P.area(curve([(-0.02, 0.60), (0.22, 0.50), (0.52, 0.47), (0.80, 0.50), (0.52, 0.55), (0.22, 0.60)], 2), CORAL_); P.area(curve([(0.26, 0.56), (0.28, 0.72), (0.22, 0.88), (0.30, 1.0), (0.38, 0.88), (0.42, 0.74), (0.50, 0.56), (0.42, 0.57), (0.37, 0.68), (0.33, 0.57)], 2), SLATE); P.disc((0.33, 1.05), 0.055, SLATE, 9); P.band([(0.06, 0.93), (0.30, 0.90), (0.56, 0.80)], 0.04, SLATE)   # him, or somebody like him
    P.band([(-2.6, 0.0), (2.6, 0.0)], 0.09, DEEP); return P


def sundial(at, yaw, r=0.85):
    """It is right twice a year and nobody has moved it."""
    P = Picture(at, yaw, r, 0.0, "plaster", 0.004); a = np.linspace(math.pi, TAU, 17); half = [(math.cos(q), math.sin(q)) for q in a]; P.area([(-1.16, 0.18), (1.16, 0.18)] + [(1.16 * math.cos(q), 1.16 * math.sin(q)) for q in a[::-1]], SUNNY); P.area([(-1.05, 0.08), (1.05, 0.08)] + [(1.05 * x, 1.05 * y) for x, y in half[::-1]], FOAM)
    for i in range(1, 12):
        q = math.pi + i * math.pi / 12; P.band([(0.16 * math.cos(q), 0.16 * math.sin(q)), ((0.94 if i % 3 == 0 else 0.84) * math.cos(q), (0.94 if i % 3 == 0 else 0.84) * math.sin(q))], 0.035 if i % 3 == 0 else 0.02, NAVY)
    P.disc((0, 0), 0.10, CORAL_, 10); M = RY(yaw); o = np.asarray(at, float); d.add(rope([o + M @ [0, 0, 0.0], o + M @ [0, -0.42 * r, 0.42 * r]], 0.014, colour(IRON_), 5), "metal", small=True)


def kajliv():
    """The quay as a room to live in: the pictures in its stones, cloths for shade, the big board, chairs that face the right way."""
    y = Y1 + 0.004; z = -64.6
    for x, k, t in ((-38.0, "snacka", 0.4), (-12.0, "blackfisk", 0.0), (20.0, "sol", 0.0), (62.0, "ros", 0.0), (110.4, "fiskar", 0.2)):
        medal(x, z, y, k, 2.4, t)
    for a, b in ((-47.6, -40.55), (-35.45, -14.55), (-9.45, 17.45), (22.55, 45.0), (52.6, 59.45), (64.55, 75.2), (97.2, 107.85), (112.95, 117.7)):
        waves(a, b, z, y)
    chess(45.55, -67.9, Y1 + 0.004)
    # shade, and what it is besides: from the terrace down on to it, and off again
    sail([(-16.4, Y1 + 3.05, -75.6), (-11.9, Y1 + 2.5, -75.6), (-11.9, Y1 + 3.05, -71.2), (-16.4, Y1 + 2.5, -71.2)], CORAL_, seed=1); sail([(-10.6, Y1 + 2.5, -75.3), (-6.0, Y1 + 3.0, -75.3), (-6.0, Y1 + 2.5, -70.9), (-10.6, Y1 + 3.0, -70.9)], FOAM, seed=2); sail([(-4.6, Y1 + 3.05, -75.6), (-0.2, Y1 + 2.5, -75.6), (-0.2, Y1 + 3.0, -71.3), (-4.6, Y1 + 2.5, -71.3)], SEA_, seed=3)
    sail([(27.4, Y1 + 2.5, -75.4), (32.6, Y1 + 3.0, -75.4), (32.6, Y1 + 2.5, -71.0), (27.4, Y1 + 3.0, -71.0)], SUNNY, seed=4)
    d.put("table_wood", (-14.2, Y1, -73.6), 0.05); d.put("bench_wood", (-14.2, Y1, -72.8), 0.05); d.put("bench_wood", (-14.2, Y1, -74.4), 0.05); d.put("bottles", (-14.5, Y1 + 0.75, -73.6)); d.put("cups", (-13.8, Y1 + 0.75, -73.5)); d.put("table_cafe", (-8.4, Y1, -73.0)); d.put("chair_bistro", (-9.2, Y1, -72.9), 1.5, tint="#dd6a48"); d.put("chair_bistro", (-7.6, Y1, -73.1), -1.6, tint="#5fa3a8"); d.put("cups", (-8.4, Y1 + 0.74, -73.0)); d.put("chair_wicker", (-2.9, Y1, -73.4), 0.5); d.put("chair_wicker", (-1.6, Y1, -73.8), -0.2); d.put("crate", (-2.2, Y1, -72.7), 0.2); d.put("fruit_bowl", (-2.2, Y1 + 0.42, -72.7)); d.put("rug", (-2.3, Y1 + 0.006, -73.2), 0.1); d.put("guitar", (-0.9, Y1, -74.6), -0.6)
    for i, (x, zz, a) in enumerate(((-14.6, -72.8, math.pi), (-13.8, -74.4, 0.0), (-9.2, -72.9, 1.5), (-2.9, -73.4, 0.5))):
        d.spot(f"segel-{i}", "eat" if i < 2 else "sit", (x, Y1 + 0.46, zz), a)
    # long chairs on the boards, in twos, with something between them to put a book on
    for i, (x, c, p) in enumerate(((-35.0, "#f3ead8", "parasol_open_sea"), (-25.2, "#e8c9a0", "parasol_open_coral"), (-3.6, "#f3ead8", None), (9.0, "#bcd6d2", "parasol_open_coral"), (36.4, "#f3ead8", "parasol_open_sea"), (66.6, "#e8c9a0", None), (88.2, "#f3ead8", "parasol_open_coral"), (95.0, "#bcd6d2", "parasol_open_sea"))):
        for s in (-1, 1):
            d.put("lounger", (x + s * 0.78, YD, -54.7 + 0.12 * s), 0.04 * s, tint=c)
            if (i + (s > 0)) % 3 != 1:
                d.spot(f"solstol-{i}{'ab'[s > 0]}", "sit", (x + s * 0.78, YD + 0.37, -54.0 + 0.12 * s), 0.0)
        if p:
            d.put(p, (x, YD, -55.3), 0.3 * i)
        else:
            d.put("crate", (x, YD, -54.8), 0.2); d.put("cool_box", (x + 1.6, YD, -54.4), 0.4, tint="#5fa3a8")
        d.put(("towel", "towel_sea", "towel_sun")[i % 3], (x + (1.75 if i % 2 else -1.75), YD + 0.004, -54.3), 0.15)
    # paper lanterns from palm to palm
    for a, b, h in ((-35, -25, 4.2), (-16.5, -4.5, 4.3), (4.5, 12.6, 4.2), (28.4, 37, 4.3), (37, 45, 4.1), (68.6, 76.0, 4.3)):
        w = b - a - 0.4; n = max(2, round(w / 2.9)); hy = lambda t: Y1 + h - 0.7 * 4 * t * (1 - t); d.add(rope([(a + 0.2 + w * t, hy(t), -60.9) for t in np.linspace(0, 1, 2 * n + 1)], 0.012, colour("#5a4a3a"), 4), "rope", small=True)
        for i in range(n):
            t0, t1 = i / n, (i + 1) / n; xm = a + 0.2 + w * (t0 + t1) / 2; d.cut("lanterns", (xm, (hy(t0) + hy(t1)) / 2 + 0.03, -60.9), 0.0, pin="top", wide=w / n, high=0.66, turn=math.atan2(hy(t1) - hy(t0), w / n), glow=1.0, cells=(3, 2), sway=0.25)
            if i % 2 == n % 2:
                d.lamp((xm, Y1 + h - 0.95, -60.9), "#ffb060", 0.3, 0.7)
    # chalk: hopscotch, and a whale that will be gone when it rains
    P = Picture((31.0, y, -62.0), None, 1.0, 0.25, "plaster", 0.001); c = 0.42; ink = "#ffffff"
    for i, (cx, cy) in enumerate(((0, 0), (0, 1), (-0.5, 2), (0.5, 2), (0, 3), (-0.5, 4), (0.5, 4), (0, 5))):
        q = [(cx * c - c / 2, cy * c), (cx * c + c / 2, cy * c), (cx * c + c / 2, cy * c + c), (cx * c - c / 2, cy * c + c)]
        P.band(np.array(q), 0.028, (ink, "#f6c0a8", "#bfe0e4")[i % 3], closed=True)
    P.band(curve([(-1.9, 0.6), (-1.7, 1.05), (-1.2, 1.2), (-0.75, 0.95), (-0.45, 1.05), (-0.3, 1.35), (-0.55, 1.28), (-0.75, 1.4), (-0.62, 1.05), (-1.0, 0.62), (-1.5, 0.45)], 3), 0.03, "#bfe0e4", closed=True); P.disc((-1.6, 0.85), 0.03, ink, 6)


def husvaggar():
    """The walls one walks past: each has something to say, or at least something hanging on it."""
    y = Y2
    # Braedgaarden's long side to the west: boards that will not be mended, and what the sea gave back
    x = BX0 - 0.03; w = -math.pi / 2
    for i, (z, L, wd, c, b, bite, t) in enumerate(((-90.6, 2.35, 0.52, "#e9d9b2", CORAL_, 0, 0.02), (-89.8, 2.05, 0.50, CORAL_, FOAM, 0.62, -0.03), (-89.0, 2.5, 0.55, SEA_, FOAM, 0, 0.0), (-88.2, 1.75, 0.48, SUNNY, None, 0, 0.05), (-87.4, 2.4, 0.54, FOAM, DEEP, 0.78, -0.02), (-86.6, 2.2, 0.52, DEEP, SUNNY, 0, 0.03))):
        fence_board(x, y + 0.22, z, w, L, wd, c, b, bite, t)
    for h in (0.62, 1.5):
        d.add(beam((x - 0.02, y + h, -91.0), (x - 0.02, y + h, -86.2), 0.07, 0.03, colour(TRIM), up=(0, 1, 0)), "painted", small=True)
    d.cut("net", (x - 0.03, y + 1.75, -82.6), w, wide=3.4, high=2.4, bow=0.1); d.put("lifebuoy", (x - 0.03, y + 1.5, -84.6), w); d.put("oars", (x - 0.02, y, -80.6), w); d.put("letter_box_wall", (x, y + 1.3, -79.6), w); d.put("water_pump", (x - 1.1, y, -85.2), w)
    d.put("bench_wood", (x - 0.75, y, -83.4), w, tint="#c9a06a"); d.spot("vaggbank", "sit", (x - 0.8, y + 0.46, -83.4), w)
    # the shoemaker's gable to the street
    mural_wave((33.7, y + 2.72, SF - 0.004), math.pi, 0.64)
    # the harbour office: a dial, and the tides on a board
    sundial((119 - 0.004, y + 3.6, -87.9), -math.pi / 2, 0.8); P = Picture((119 - 0.004, y + 0.95, -89.6 + 0.3), -math.pi / 2, 1.0, 0, "painted", 0.004); P.area([(-0.75, 0), (0.75, 0), (0.75, 1.25), (-0.75, 1.25)], NAVY); P.area([(-0.69, 0.06), (0.69, 0.06), (0.69, 1.19), (-0.69, 1.19)], FOAM); t = np.linspace(-0.6, 0.6, 25); P.band(np.stack([t, 0.42 + 0.2 * np.sin(t * 8.2)], 1), 0.03, SEA_); P.band([(-0.6, 0.42), (0.6, 0.42)], 0.012, SLATE)
    for i in range(7):
        P.band([(-0.6 + 0.2 * i, 0.38), (-0.6 + 0.2 * i, 0.46)], 0.014, SLATE)
    letters("TIDVATTEN", 0.2, (119 - 0.016, y + 0.95 + 0.92, -89.3), -math.pi / 2, NAVY, thick=0.0); d.cut("street_kajen", (119 - 0.01, y + 2.75, -91.6), -math.pi / 2)
    d.put("bench", (118.3, y, -88.0), -math.pi / 2, tint="#2f4f6b"); d.spot("tidbank", "sit", (118.3, y + 0.46, -88.0), -math.pi / 2)
    # and on its side to the kiosks what it was for before the clocks: pilots, customs, tides
    P = Picture((127.6 + 0.005, y + 2.25, -89.1), math.pi / 2, 0.88, 0, "painted", 0.004); P.ring((0, 0), 1.0, 0.07, BLUE_, 34); P.ring((0, 0.52), 0.13, 0.055, BLUE_, 16); P.band([(0, 0.40), (0, -0.66)], 0.09, BLUE_); P.band([(-0.30, 0.24), (0.30, 0.24)], 0.075, BLUE_); P.band(curve([(-0.60, -0.16), (-0.46, -0.48), (0.0, -0.68), (0.46, -0.48), (0.60, -0.16)], 4, False), 0.085, BLUE_)
    for s in (-1, 1):
        P.area([(s * 0.60, -0.02), (s * 0.70, -0.24), (s * 0.47, -0.22)], BLUE_)
    letters("LOTS · TULL", 0.27, (127.6 + 0.012, y + 1.06, -89.1), math.pi / 2, BLUE_, thick=0.0); letters("1911", 0.2, (127.6 + 0.012, y + 0.76, -89.1), math.pi / 2, BLUE_, thick=0.0)
    # the cycle repairer's blank side: a row of wheels
    for i, (z, h, r) in enumerate(((-90.8, 1.9, 0.33), (-90.0, 1.55, 0.27), (-89.2, 1.95, 0.35))):
        P = Picture((56 - 0.004, y + h, z), -math.pi / 2, r, 0, "metal", 0.01); P.ring((0, 0), 1.0, 0.13, SLATE, 18); [P.band([(0.1 * math.cos(a), 0.1 * math.sin(a)), (0.95 * math.cos(a), 0.95 * math.sin(a))], 0.03, "#c9c4b8") for a in np.arange(8) / 8 * TAU]; P.disc((0, 0), 0.12, SLATE, 8)
    # and its side to the sea: one can hire. The gull has never paid
    P = Picture((60.45, y + 1.22, -84.2 + 0.004), 0.0, 0.8, 0, "painted", 0.004); R_, B_, S_, H_, F_ = (-0.95, 0), (-0.2, -0.02), (-0.42, 0.72), (0.55, 0.72), (0.95, 0)
    for c in (R_, F_):
        P.ring(c, 0.60, 0.075, SLATE, 26); P.ring(c, 0.60, 0.022, FOAM, 26); [P.band([c, (c[0] + 0.56 * math.cos(a), c[1] + 0.56 * math.sin(a))], 0.014, SLATE) for a in np.arange(10) / 10 * TAU]
    for a, b in ((R_, B_), (R_, S_), (B_, S_), (B_, H_), (S_, H_), (H_, F_), (S_, (-0.47, 0.90)), (H_, (0.49, 0.95))):
        P.band([a, b], 0.075, CORAL_)
    P.band([(-0.68, 0.93), (-0.30, 0.92)], 0.10, SLATE); P.band(curve([(0.49, 0.95), (0.62, 1.03), (0.80, 0.98)], 4, False), 0.05, SLATE); P.disc(B_, 0.13, SLATE, 14); P.disc(B_, 0.05, FOAM, 8)
    e = np.arange(22) / 22 * TAU; tilt = 0.30; body = np.stack([-0.30 + 0.42 * np.cos(e) * math.cos(tilt) - 0.20 * np.sin(e) * math.sin(tilt), 1.20 + 0.42 * np.cos(e) * math.sin(tilt) + 0.20 * np.sin(e) * math.cos(tilt)], 1)
    for a in (((-0.34, 1.03), (-0.08, 0.52), (-0.26, 0.12)), ((-0.24, 1.03), (0.06, 0.60), (-0.10, -0.16))):
        P.band(a, 0.04, SUNNY); P.band([(a[2][0] - 0.05, a[2][1] - 0.02), (a[2][0] + 0.12, a[2][1] - 0.02)], 0.05, SUNNY)
    P.area(body * 1.0 + np.array([0, 0]), FOAM); P.band(body, 0.022, SLATE, closed=True); P.area([(-0.98, 1.08), (-0.62, 1.20), (-0.58, 1.06)], SLATE); P.area([(-0.76, 1.22), (-0.12, 1.34), (-0.18, 1.14), (-0.44, 1.05)], "#8fa9b5"); P.band([(-0.02, 1.26), (0.09, 1.46)], 0.17, FOAM); P.disc((0.11, 1.52), 0.155, FOAM, 16); P.ring((0.11, 1.52), 0.155, 0.02, SLATE, 16); P.disc((0.06, 1.42), 0.10, FOAM, 10); P.area([(0.25, 1.56), (0.47, 1.47), (0.25, 1.46)], SUNNY); P.disc((0.16, 1.56), 0.026, SLATE, 8); P.area([(-0.045, 1.57), (0.26, 1.61), (0.20, 1.70), (0.05, 1.72), (-0.04, 1.65)], CORAL_); P.band([(0.24, 1.61), (0.38, 1.60)], 0.035, CORAL_)
    letters("CYKLAR ATT HYRA", 0.24, (60.45, y + 0.2, -84.2 + 0.056), 0.0, "#f4e2bd", thick=0.0)
    # the terrace between the market hall and the boat house: a boat on its way back to the water
    d.put("boat_row_up", (8.6, y, -88.2), 0.35, tint="#5fa3a8"); d.put("paint_tins", (6.6, y, -87.0), 0.4); d.put("stool", (7.0, y, -88.0), 0.3); d.put("crate", (10.6, y, -87.0), 0.5); d.spot("batmalare", "work", (7.4, y + 0.02, -87.5), 1.9, "målar en båt"); medal(3.0, -86.6, y + 0.004, "ros", 1.9)
    slutet()


def slutet():
    """Where Storgatan ends: the town's only gun, a palm, a bench, and nothing but sea and grass beyond."""
    y = Y2; x, z, yaw = 182.45, -98.55, 0.92; M = RY(yaw); up = y + 0.16; w = lambda a, b, c: tuple(np.array([x, up, z]) + M @ np.array([a, b, c], float)); iron = colour("#36413e"); red = colour("#9a4030")
    d.add(lathe([(1.86, -0.3), (1.86, 0.11), (1.81, 0.16), (0.0, 0.16)], 26, colour("#ddd2bd"), crease=30).at(x, y, z), "flag", small=False); drum(x, z, 1.84, y - 0.1, up, "stone", 14)
    # the gun: thick where the powder was, worn bright where children ride it
    prof = [(0.0, -0.50), (0.045, -0.49), (0.078, -0.43), (0.045, -0.37), (0.06, -0.33), (0.20, -0.31), (0.222, -0.27), (0.222, -0.21), (0.198, -0.18), (0.186, 0.38), (0.205, 0.40), (0.205, 0.47), (0.176, 0.49), (0.158, 1.12), (0.174, 1.14), (0.174, 1.20), (0.148, 1.22), (0.124, 1.80), (0.150, 1.87), (0.160, 1.93), (0.150, 1.98), (0.082, 1.98), (0.078, 1.62), (0.0, 1.62)]
    g = lathe(prof, 16, iron, crease=28); g.xf(RX(math.pi / 2 - 0.07), (0, 0.74, -0.42)); g.xf(M, (x, up, z)); d.add(g, "metal", gloss=0.55, small=False)
    d.add(pole(w(-0.36, 0.70, 0.14), w(0.36, 0.70, 0.14), 0.062, iron, sides=10, segs=1), "metal", gloss=0.5, small=False)
    for s in (-1, 1):   # the cheeks step down behind, as they always have
        for k, (a, b) in enumerate(((-0.82, 0.62), (-0.52, 0.56), (-0.20, 0.50))):
            d.add(beam(w(s * 0.29, 0.29 + 0.17 * k, a), w(s * 0.29, 0.29 + 0.17 * k, b), 0.11, 0.166, H.tone(red, 0.05), ch=0.014), "painted", along=M @ np.array([0, 0, 1.0]), small=False)
        for c in (-0.60, 0.42):
            t = lathe([(0.0, -0.055), (0.17, -0.055), (0.185, -0.03), (0.185, 0.03), (0.17, 0.055), (0.0, 0.055)], 14, colour("#8d6b48"), crease=30); t.xf(RZ(math.pi / 2), (s * 0.45, 0.185, c)); t.xf(M, (x, up, z)); d.add(t, "timber", small=False)
    for c in (-0.60, 0.42):
        d.add(beam(w(-0.52, 0.185, c), w(0.52, 0.185, c), 0.1, 0.1, colour("#8d6b48"), ch=0.012), "timber", along=M @ np.array([1.0, 0, 0]), small=False)
    d.add(beam(w(-0.23, 0.44, -0.55), w(0.23, 0.44, -0.55), 0.24, 0.12, red, ch=0.012), "painted", small=False)
    hard_beam((w(0, 0, -0.85)[0], w(0, 0, -0.85)[2]), (w(0, 0, 0.62)[0], w(0, 0, 0.62)[2]), up, up + 0.62, 0.72, "wood"); hard_beam((w(0, 0, -0.75)[0], w(0, 0, -0.75)[2]), (w(0, 0, 1.55)[0], w(0, 0, 1.55)[2]), up + 0.55, up + 0.93, 0.34, "metal")
    for p in ((0, 0.105, 0), (0.21, 0.105, 0), (0.105, 0.105, 0.182), (0.105, 0.277, 0.061)):
        d.add(ball(0.105, iron, sides=10, rings=7, at=w(-1.2 + p[0], p[1], 0.35 + p[2])), "metal", gloss=0.45, small=True)
    # what it says about itself, on a stone at its foot
    q = np.array(w(-0.75, 0, -1.05)); n = RY(-1.33); d.add(beam(tuple(q + n @ np.array([-0.36, 0.17, 0])), tuple(q + n @ np.array([0.36, 0.17, 0])), 0.2, 0.36, colour("#ffffff"), ch=0.03, up=(0, 1, 0)), "flag", small=False); letters("1788", 0.17, tuple(q + n @ np.array([0, 0.11, 0.106])), -1.33, "#4c4a45", thick=0.0)
    d.spot("skylt-kanon", "sign", (180.3, y + 0.02, -97.9), 2.25, "Fired once, at a cloud that looked like a ship. Both got away"); d.spot("kanon-grensle", "sit", w(0, 0.92, -0.05), yaw, "kanon"); d.spot("kanon-kula", "stand", (183.9, y + 0.02, -96.0), 0.9)
    palm(182.7, -89.9, y, 7.6, (1.0, 1.3), seed=93); d.put("bench", (183.6, y, -93.0), math.pi / 2 - 0.12, tint="#2f8a84"); d.spot("slutet-bank", "sit", (183.6, y + 0.45, -93.0), math.pi / 2 - 0.12); d.put("pot_agave", (184.05, y + 0.06, -101.4), 0.3); d.put("telescope", (184.0, y, -94.9), 0.75)


# ======================================================================
# indoors, on the roofs and down in the cove: what was still missing there
# ======================================================================

def oven(x0, x1, z0, z1, y, top):
    """A baker's oven: brick, an arched mouth, embers. It has not been cold since the bakery was opened."""
    m = (x0 + x1) / 2; w = x1 - x0; wall((x0, z1), (x1, z1), y, y + 1.5, [(w / 2 - 0.36, w / 2 + 0.36, y + 0.72, y + 1.22, 0.3), (w / 2 - 0.3, w / 2 + 0.3, y + 0.12, y + 0.5, 0.2)], "brick", "#ffffff", 0.62, foot=y - 1, reveal="#8a5a48")
    for a, b in (((x1, z1), (x1, z0)), ((x0, z0), (x0, z1))):
        wall(a, b, y, y + 1.5, (), "brick", "#ffffff", foot=y - 1)
    d.add(quad((m - 0.4, y + 0.1, z1 - 0.6), (m + 0.4, y + 0.1, z1 - 0.6), (m + 0.4, y + 1.3, z1 - 0.6), (m - 0.4, y + 1.3, z1 - 0.6)), "brick", "#3a1c12", glow=0.10, small=False); d.add(quad((m - 0.36, y + 0.73, z1 - 0.05), (m + 0.36, y + 0.73, z1 - 0.05), (m + 0.36, y + 0.73, z1 - 0.6), (m - 0.36, y + 0.73, z1 - 0.6)), "stone_wall", "#5a4a42", small=False)
    for i in range(9):   # embers at the back, two loaves in front of them
        d.add(ball(0.05 + 0.02 * H.u(), colour("#ff7a2a"), sides=6, rings=4, at=(m - 0.28 + 0.07 * i, y + 0.77, z1 - 0.5 + H.g(0.03))), "forest", glow=0.9, small=True)
    for s in (-0.14, 0.14):
        g = ball(1.0, colour("#c98a4a"), sides=9, rings=6); g.xf(np.diag([0.13, 0.075, 0.09]), (m + s, y + 0.79, z1 - 0.22)); d.add(g, "plaster", small=True)
    box(x0 - 0.06, x1 + 0.06, y + 1.5, y + 1.6, z0, z1 + 0.08, "flag", STONE, 0.02); box(m - 0.44, m + 0.44, y + 0.62, y + 0.70, z1 - 0.02, z1 + 0.14, "flag", STONE, 0.015)
    P = [(x0 + 0.1, y + 1.6, z1 - 0.02), (x1 - 0.1, y + 1.6, z1 - 0.02), (m + 0.3, top, z0 + 0.45), (m - 0.3, top, z0 + 0.45), (x0 + 0.1, y + 1.6, z0), (x1 - 0.1, y + 1.6, z0), (m + 0.3, top, z0), (m - 0.3, top, z0)]
    for f in ((0, 1, 2, 3), (1, 5, 6, 2), (4, 0, 3, 7)):
        d.add(quad(*(P[i] for i in f)), "plaster", "#f4ead6", small=False)
    d.block(x0, x1, y, y + 1.6, z0, z1, "stone"); d.lamp((m, y + 1.0, z1 + 0.35), "#ff8a3a", 0.25, 0.8); d.add(beam((x0 + 0.2, y + 0.02, z1 + 0.30), (x0 + 0.12, y + 1.75, z1 + 0.06), 0.035, 0.035, colour(OAK)), "timber", small=True); d.add(slab(-0.14, 0.14, 0, 0.42, -0.01, 0.01, colour(OAK), 0.004).xf(RX(-0.13), (x0 + 0.115, y + 1.7, z1 + 0.07)), "timber", small=True)


def bod(x, z, y, w=4.2, dp=3.2, high=2.45, tint=FALU, seed=77):
    """A fisherman's hut on legs, at the back of the beach where the sea comes twice a winter."""
    x0, x1, z0, z1 = x - w / 2, x + w / 2, z - dp / 2, z + dp / 2; g = lambda a, b: float(ground(float(a), float(b)))
    for a in (x0 + 0.15, x, x1 - 0.15):
        for b in (z0 + 0.15, z1 + 1.35):
            d.add(pole((a, g(a, b) - 0.5, b), (a, y - 0.05, b), 0.11, colour("#8d7354"), seed=int(a * 3 + b)), "bark", along=(0, 1, 0), small=False)
    box(x0 - 0.1, x1 + 0.1, y - 0.16, y, z0 - 0.1, z1 + 1.5, "planks", "#d9bf95", 0.015, solid=True, along=(0, 0, 1)); facade((x0, z1), (x1, z1), y, y + high, [("plain", 1.25, y + 0.02, dict(tint=WHITE_, lamp=True)), ("small", 3.05, y + 0.95)], tint, WHITE_, "painted", y, WHITE_)
    for a, b, L in (((x1, z1), (x1, z0), [("small", 1.6, y + 0.95)]), ((x1, z0), (x0, z0), []), ((x0, z0), (x0, z1), [])):
        facade(a, b, y, y + high, L, tint, WHITE_, "painted", y, WHITE_)
    d.block(x0, x1, y - 0.1, y + high, z0, z1, "wood"); gable(x0, x1, z0, z1, y + high, 1.25, axis="z", over=0.3, verge=0.3, layer="tin", tint="#b9c4c0", pitch_=0.2, amp=0.016, wall_tint=tint, wall_layer="painted", rafters=False, gutter=False, seed=seed)
    flight((x - 0.85, z1 + 1.5 + 0.9), (x - 0.85, z1 + 1.45), y - 3 * 0.18, y, 1.1, 3, tint="#c9ae85", tread="planks", riser="planks", foot=g(x - 0.85, z1 + 2.2) - 0.2)
    return x0, x1, z0, z1


def inne():
    y = Y2
    # --- the bakery
    oven(43.45, 45.05, -106.38, -105.42, y + 0.06, y + 2.76); d.put("table_cafe", (45.8, y + 0.06, -103.3), tint="#f2e8d6"); d.put("chair_bistro", (45.1, y + 0.06, -103.4), 1.4, tint="#8c5a34"); d.put("chair_bistro", (45.9, y + 0.06, -104.1), 0.1, tint="#d9a13b"); d.put("cups", (45.8, y + 0.80, -103.3))
    d.spot("bageri-bord", "eat", (45.1, y + 0.52, -103.4), 1.4); d.cut("poster_glass", (46.62, y + 1.6, -103.0), -math.pi / 2, turn=0.02); d.cut("poster_sill", (46.62, y + 1.62, -103.75), -math.pi / 2, turn=-0.03); d.put("picture_b", (39.8, y + 1.5, -103.5), math.pi / 2); d.put("sacks", (44.9, y + 0.06, -102.75), 0.4); d.put("broom", (46.5, y + 0.06, -105.0), -math.pi / 2)
    for i, z in enumerate((-105.6, -105.0)):
        d.put("crate_bread", (40.15, y + 0.06 + 0.0, z), math.pi / 2 + 0.05 * i); d.put("crate_bread", (40.15, y + 0.30, z), math.pi / 2 - 0.05 * i)
    # --- Braedgaarden: what grows on walls when nobody takes anything down
    f = BF
    for n, x, h, z, a, t in (("poster_sill", 15.6, 1.72, BZ1 - 0.215, math.pi, 0.03), ("poster_dans", 24.7, 1.95, BZ0 + 0.215, 0, -0.03), ("poster_radio", 24.1, 1.9, BZ0 + 0.215, 0, 0.04), ("poster_mormor", 18.0, 2.55, BZ0 + 0.215, 0, 0.02), ("poster_katt", 18.6, 2.5, BZ0 + 0.217, 0, -0.03), ("poster_glass", 25.285, 1.9, -90.4, -math.pi / 2, 0.02), ("poster_dans", 25.285, 1.86, -91.0, -math.pi / 2, -0.02)):
        d.cut(n, (x, f + h, z), a, turn=t)
    for i, z in enumerate((-89.3, -86.5, -83.7, -80.9)):
        d.cut("bunting", (17.3, BW - 0.12 - 0.03 * (i % 2), z), 0.0, pin="top", wide=5.2, high=0.5, sway=0.12); d.cut("bunting", (22.7, BW - 0.14 + 0.03 * (i % 2), z), 0.0, pin="top", wide=5.2, high=0.5, sway=0.12, tint=(1.0, 0.95, 0.86))
    d.put("ceiling_fan", (20.0, BR - 1.25, -82.6)); d.put("armchair", (24.6, f, -84.9), -math.pi / 2, tint="#c9874a"); d.put("shelf_records", (25.05, f, -86.6), -math.pi / 2); d.put("board_blank", (24.95, f + 0.02, -88.4), -math.pi / 2); d.spot("bradgarden-fatolj", "sit", (24.55, f + 0.44, -84.9), -math.pi / 2)
    for i, c in enumerate((CORAL_, SEA_, SUNNY, SLATE, FOAM, CORAL_)):   # leashes on their pegs
        z = -88.6 + 0.26 * i - 0.9; p = np.array([BX0 + 0.23, f + 2.35, z]); d.add(rope([p, p + [0.05, -0.55, -0.05], p + [0.05, -0.95 - 0.04 * i, 0.0], p + [0.05, -0.55, 0.06], p + [0.01, -0.02, 0.02]], 0.011, colour(c), 5), "cloth", small=True)
    P = Picture((BX0 + 0.205, f + 1.62, -91.0), math.pi / 2, 1.0, 0.0, "painted", 0.012)   # fins that were found, never the board
    for i in range(6):
        u, v = -0.55 + 0.38 * (i % 3), -0.05 + 0.45 * (i // 3); P.area([(u, v), (u + 0.20, v), (u + 0.12, v + 0.10), (u + 0.10, v + 0.24), (u + 0.02, v + 0.27), (u + 0.03, v + 0.12)], (CORAL_, SEA_, FOAM, SUNNY, SLATE, DEEP)[i])
    # two that hang from the beams and are too long for anybody
    for x, z, c, b, t in ((17.4, -85.0, FOAM, CORAL_, 0.06), (22.8, -88.0, SUNNY, DEEP, -0.05)):
        from places import surfboard
        g = surfboard(Hand(int(x * 10)), 2.9, 0.56, 0.08, colour(c), colour(b), ns=9); g.xf(RY(math.pi / 2 + t), (x, BW + 0.10, z)); d.add(g, "plaster", gloss=0.7, small=False)
        for s in (-0.9, 0.9):
            d.add(rope([(x + s, BW + 0.05, z), (x + s, BW + 0.75, z)], 0.012, colour("#d8bd8a"), 4), "rope", small=True)
    # --- what lies in the shop windows: each has a board behind its pane, and most of the street had nothing to sell
    wares = lambda x, z, yaw, *what: [d.put(n, tuple(np.array([x, y + 0.77 + h, z]) + RY(yaw) @ np.array([u, 0, v])), yaw + a, k, tint=t) for n, u, h, v, a, k, t in what]
    wares(74.6, NZ1, 0.0, ("buoy_ball", -0.80, 0.0, -0.46, 0.3, 0.75, "#e26c50"), ("lantern_stand", -0.36, 0.0, -0.34, 0.2, 1.1, None), ("rope_coil", 0.12, 0.0, -0.44, 0.5, 0.62, None), ("buoy_can", 0.62, 0.0, -0.46, 0.0, 0.8, "#d9a13b"), ("bottles", 0.95, 0.0, -0.34, 0.4, 1.0, None), ("lifebuoy", 0.12, 0.62, -0.94, 0.0, 0.95, None))
    wares(-15.9, NZ1, 0.0, ("clothes_rack", -0.42, 0.0, -0.62, 0.0, 0.92, None), ("basket", 0.55, 0.0, -0.40, 0.4, 0.95, None), ("basket", 0.95, 0.0, -0.46, -0.3, 0.8, "#cfe0e2"))
    wares(88.0, -104.0, math.pi / 2, ("books", -0.85, 0.0, -0.36, 0.2, 1.2, None), ("books", -0.42, 0.0, -0.42, -0.5, 1.2, "#e8c9a0"), ("picture_a", 0.12, 0.45, -0.93, 0.0, 1.0, None), ("radio", 0.42, 0.0, -0.38, 0.2, 1.1, None), ("books", 0.88, 0.0, -0.40, 0.1, 1.2, "#b9d0c6"))
    wares(38.6, SF, math.pi, ("tool_box", -0.80, 0.0, -0.40, 0.2, 0.9, None), ("basket", -0.20, 0.0, -0.42, 0.6, 0.85, None), ("sack_open", 0.42, 0.0, -0.46, 0.3, 0.6, None), ("bottles", 0.90, 0.0, -0.36, 0.0, 1.0, None))
    # --- the garage
    d.cut("poster_sill", (-43.13, y + 1.7, -104.2), math.pi / 2, turn=0.03); d.put("fender_tyre", (-43.12, y + 1.75, -106.0), math.pi / 2); d.put("bicycle_lean", (-38.32, y + 0.03, -105.9), -math.pi / 2, tint="#5d8a5a"); d.put("paint_tins", (-39.0, y + 0.03, -109.0), 0.3)
    # --- roofs: somebody's evening on each
    d.put("washing_line_b", (146.9, ROOF + 2.0, -103.3), 0.0); d.put("clothes_rack", (149.0, ROOF, -106.4), 1.2); d.put("deck_chair_sea", (142.4, ROOF, -103.6), 0.3); d.put("pot_lemon", (149.3, ROOF, -103.0)); d.put("pot_herbs", (144.0, ROOF, -103.0)); d.put("rug", (147.6, ROOF + 0.005, -109.0), 0.6)
    for x in (144.35, 149.45):
        d.add(beam((x, ROOF, -103.3), (x, ROOF + 2.05, -103.3), 0.07, 0.07, colour(OAK), up=(0, 0, 1)), "timber", along=(0, 1, 0), small=False); d.block(x - 0.04, x + 0.04, ROOF, ROOF + 2.05, -103.34, -103.26, "wood")
    # --- Fiskarviken's other side: two huts on legs, and what belongs to them
    G = lambda a, b: float(ground(float(a), float(b)))
    for x, z, t, sd in ((171.6, -72.9, FALU, 77), (177.6, -72.6, "#d99f36", 78)):
        yy = G(x, z + 1.5) + 0.62; x0, x1, z0, z1 = bod(x, z, yy, tint=t, seed=sd); d.lamp((x - 0.2, yy + 2.0, z1 + 0.45), power=0.9); d.put("bench_wood", (x + 1.2, yy, z1 + 0.35), 0.0, tint="#c9a06a"); d.spot(f"bod-{sd}", "sit", (x + 1.2, yy + 0.46, z1 + 0.4), 0.0); d.put("barrel" if sd == 77 else "crab_pots", (x - 1.75, yy, z1 + 0.6), 0.4); d.cut("net", (x0 - 0.02, yy + 1.35, z), -math.pi / 2, wide=2.6, high=1.9, bow=0.08); d.put("buoy_ball", (x1 + 0.5, G(x1 + 0.5, z1) + 0.02, z1 - 0.2), tint="#e26c50" if sd == 77 else "#4d86ad")
    bulbs((173.9, G(173, -72) + 0.62 + 3.0, -70.9), (175.4, G(177, -72) + 0.62 + 3.0, -70.7), 0.2, lamps=1)
    d.put("boat_row_up", (174.6, G(174.6, -66.4) + 0.02, -66.4), 1.1, tint="#5fa3a8"); d.put("net_heap", (180.6, G(180.6, -68.4) + 0.01, -68.4), 0.4); d.put("deck_chair", (170.2, G(170.2, -66.6), -66.6), 0.3); d.put("crate_stack", (181.0, G(181, -71.6), -71.6), 0.6)


# ======================================================================
# what is under his feet: so that coins, spots and walks lie on it and not in it
# ======================================================================

class Feet:
    """Every solid face one can stand on. stand(x, z, y): how high the highest one is that is no more than a step over y."""
    def __init__(self):
        q = [np.asarray(p)[np.asarray(t)] for p, t, _ in d.hard]; T = np.concatenate(q); n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); L = np.linalg.norm(n, axis=1) + 1e-12; ok = n[:, 1] / L > 0.35; self.T, self.n = T[ok], n[ok] / L[ok][:, None]; self.lo, self.hi = self.T.min(1), self.T.max(1)

    def tops(self, x, z):
        m = np.nonzero((self.lo[:, 0] <= x + 1e-6) & (self.hi[:, 0] >= x - 1e-6) & (self.lo[:, 2] <= z + 1e-6) & (self.hi[:, 2] >= z - 1e-6))[0]; out = [float(ground(float(x), float(z)))]
        for i in m:
            a, b, c = self.T[i]; e = lambda p, q: (q[0] - p[0]) * (z - p[2]) - (q[2] - p[2]) * (x - p[0]); s = [e(a, b), e(b, c), e(c, a)]
            if max(s) <= 1e-6 or min(s) >= -1e-6:
                out.append(float(a[1] - ((x - a[0]) * self.n[i][0] + (z - a[2]) * self.n[i][2]) / self.n[i][1]))
        return sorted(out)

    def __call__(self, x, z, y=99.0, up=0.5):
        t = [v for v in self.tops(x, z) if v <= y + up]; return t[-1] if t else float(ground(float(x), float(z)))


# where the robot's hands came by: made from its own run, so that a coin over a gap hangs where a good jump goes
COINS = {
    "trapporna": [[30.0, 3.75, -68.91], [32.95, 3.75, -68.81], [35.74, 4.27, -68.8], [38.49, 3.93, -68.84], [41.12, 3.73, -69.2], [43.66, 3.75, -70.7], [46.06, 3.93, -72.3], [47.43, 3.75, -74.65], [48.02, 4.09, -77.47], [48.19, 5.44, -80.08], [50.69, 5.67, -80.22], [52.09, 6.2, -78.26], [53.99, 6.24, -77.23], [56.94, 6.25, -77.22], [59.89, 6.25, -77.22], [62.84, 6.25, -77.22], [65.49, 6.12, -77.96], [66.33, 5.65, -80.62], [66.39, 5.65, -83.57], [66.4, 5.66, -86.42], [66.4, 5.65, -89.37], [66.53, 5.66, -92.3], [68.57, 5.7, -94.39], [70.81, 5.65, -96.32], [73.06, 5.65, -98.23], [75.65, 5.65, -99.63], [77.87, 5.78, -101.37], [77.98, 7.38, -103.84], [78.0, 8.45, -106.53], [78.0, 9.99, -109.04], [77.89, 10.67, -111.83], [77.72, 10.65, -114.77], [77.56, 10.65, -117.72], [77.02, 10.65, -120.55], [74.62, 10.65, -122.25], [72.14, 10.65, -123.86], [69.66, 10.65, -125.45], [67.18, 10.65, -127.06], [66.38, 10.65, -129.82], [66.04, 10.65, -132.75], [66.01, 11.81, -135.41], [66.0, 13.26, -137.99], [66.0, 14.69, -140.56], [66.0, 16.13, -143.14], [66.0, 17.45, -145.76]],
    "taken": [[11.2, 5.79, -86.97], [13.29, 5.99, -87.47], [13.7, 6.69, -85.72], [14.5, 9.04, -85.75], [17.13, 10.27, -86.37], [19.35, 11.51, -87.28], [19.87, 11.82, -90.21], [19.99, 11.75, -93.2], [20.0, 11.35, -96.05], [20.0, 11.35, -99.05], [20.0, 12.12, -101.65], [20.15, 13.38, -103.18], [21.54, 13.1, -105.36], [24.52, 13.1, -105.72], [27.49, 13.29, -105.79], [30.49, 13.33, -105.8], [33.49, 13.33, -105.8], [36.49, 13.24, -105.78], [39.27, 14.21, -105.64], [41.93, 13.1, -105.1], [43.78, 14.02, -105.29], [46.21, 12.74, -104.39], [48.97, 11.96, -104.4], [51.37, 10.65, -104.13], [53.8, 11.3, -103.79], [56.51, 11.4, -103.54], [58.76, 12.48, -104.24], [61.35, 13.24, -105.52], [64.34, 13.37, -105.67], [67.08, 14.1, -105.69], [70.08, 14.1, -105.69], [73.08, 14.1, -105.74], [76.08, 14.1, -105.8], [78.72, 15.36, -105.8], [80.83, 16.45, -106.13], [82.4, 14.61, -104.77], [84.81, 14.1, -105.3], [87.71, 14.53, -105.4], [90.42, 14.46, -105.45], [93.41, 14.2, -105.53], [96.4, 13.93, -105.62], [99.38, 13.66, -105.7], [102.37, 13.39, -105.78], [105.36, 13.11, -105.86], [108.34, 12.84, -105.95], [111.33, 12.56, -106.03], [114.32, 12.29, -106.11], [117.29, 11.81, -106.15], [118.65, 12.71, -105.68], [120.4, 13.33, -105.34], [122.64, 11.53, -105.51], [125.51, 11.3, -105.53], [128.49, 11.27, -105.33], [130.98, 12.79, -104.92], [133.72, 12.39, -104.74], [136.49, 13.22, -104.76], [139.2, 11.93, -104.83], [141.74, 10.65, -105.58], [144.45, 10.65, -106.85], [145.93, 10.65, -109.28], [147.31, 10.65, -111.88]],
}


# ======================================================================
# the two routes
# ======================================================================

def course(id, name, about, grade, yaw, line, bell, feet, every=3.2, gate=2.2, free=()):
    """
    A route from the way a robot takes: (x, z, y about, hint, gate?). Heights come from what is there; coins lie along it, over
    a jump in an arc, and a gate stands wherever the last word says so.
    """
    P = []; G = []
    for q in line:
        x, z, y = q[:3]; h = q[3] if len(q) > 3 else None; yy = y if h in ("zip", "hang", "swing", "ladder") else feet(x, z, y, 0.6); P.append((x, yy, z, h))
        if len(q) > 4 and q[4]:
            G.append((x, yy + 1.0, z, gate if q[4] is True else q[4]))
    coins = []; at = every * 0.8
    for (x0, y0, z0, h), (x1, y1, z1, _) in zip(P[:-1], P[1:]):
        a, b = np.array([x0, y0, z0]), np.array([x1, y1, z1]); L = float(np.linalg.norm(b - a))
        if h in ("jump", "far"):
            coins += [tuple(a + (b - a) * t + [0, 1.05 + 1.15 * math.sin(math.pi * t), 0]) for t in (0.25, 0.5, 0.75)]; at = every * 0.9; continue
        if h in ("zip",):
            coins += [tuple(a + (b - a) * t - [0, 1.5 + 0.5 * math.sin(math.pi * t), 0]) for t in np.arange(0.12, 0.92, 4.0 / max(L, 4.1))]; at = every; continue
        while at < L:
            c = a + (b - a) * (at / L)
            if h not in ("climb", "drop"):
                c[1] = feet(c[0], c[2], c[1], 0.7)
            coins.append(tuple(c + [0, 0.95, 0])); at += every
        at -= L
    x, z, y = bell; yb = feet(x, z, y, 0.6); G.append((x, yb + 1.2, z, 1.8)); P.append((x, yb, z))
    coins = [tuple(c) for c in COINS.get(id, coins)]; s = P[0]; d.route(id, name, about, grade, (s[0], s[1], s[2], yaw), G, coins, P)
    print(id, "coins", len(coins), "gates", len(G), "long", round(sum(math.dist(p[:3], q[:3]) for p, q in zip(P[:-1], P[1:])), 1), [tuple(round(v, 2) for v in p[:3]) + tuple(p[3:4]) for p in P])


def routes(feet):
    # 1. a stroll in a hurry: from the slip to Klockgatan
    for i, (x, z, t) in enumerate(((35.0, -68.6, "#4d86ad"), (39.0, -68.9, "#e9b44c"))):   # two boats upside down on the quay: nobody walks round them
        d.put("boat_row_up", (x, Y1, z), math.pi / 2 * 0 + 0.06 * (-1) ** i, tint=t)
    d.put("route_post", (26.6, Y1, -70.4), math.pi / 2); d.put("route_bell", (60, 16.45, -150), math.pi / 2); d.lamp((26.6, Y1 + 2.38, -70.04), power=0.9); d.lamp((60, 16.45 + 2.0, -150), power=1.0)
    course("trapporna", "Trapporna", "From the quay to Klockgatan. The aunts do it in four minutes, with shopping.", 1, math.pi / 2, [
        (27.6, -69.0, Y1), (33.2, -68.8, Y1, "vault"), (36.8, -68.8, Y1, "vault", True), (40.9, -68.9, Y1), (47.6, -73.2, Y1), (48, -76.5, Y1, "run"), (48.2, -81.0, Y2, None, True), (50.8, -80.8, Y2), (51.8, -78.4, Y2, "jump"), (52.4, -77.22, Y2 + 0.6), (60, -77.22, Y2 + 0.6, None, True), (65.6, -77.22, Y2 + 0.6, "drop"), (66.4, -80.6, Y2), (66.4, -92.6, Y2, None, True), (73.5, -98.6, Y2), (78, -100.8, Y2, "run"), (78, -105.5, Y2 + 2.55, None, True), (78, -109.9, Y3), (77.4, -120.5, Y3, None, True), (66.6, -127.4, Y3), (66, -133.0, Y3), (66, -140.6, 13.77, None, True), (66, -147.2, 16.45), (63.5, -149.4, 16.45)], (60, -150, 16.45), feet_up(feet))
    # 2. over the roofs from one end of Storgatan to the other
    r = Y2 + 5.75
    d.put("route_post", (8.6, Y2, -84.6), 2.2); d.put("route_bell", (150, Y3, -118), 0.0); d.lamp((8.81, Y2 + 2.38, -84.31), power=0.9); d.lamp((150, Y3 + 2.0, -118), power=1.0)
    course("taken", "Taken", "Storgatan from above. The pigeons have right of way.", 3, 2.4, [
        (9.4, -85.4, Y2), (11.3, -87.1, Y2, "jump"), (12.1, -87.3, Y2 + 0.6, "jump"), (13.3, -86.7, Y2 + 1.0, "climb", True), (14.6, -86.6, 8.2), (19.7, -86.4, 10.8, None, True), (20, -91.4, 10.7, "drop"), (20, -93.4, 10.35), (20, -99.8, 10.35, None, True), (20, -101.4, 10.35, "climb"), (20, -102.7, 12.1), (20.6, -105.6, 12.1), (25.6, -105.8, 12.1, None, True), (28.4, -105.8, 12.3), (36.3, -105.8, 12.3, "jump"), (40.0, -105.6, 12.3, None, True), (42.6, -104.9, 11.9), (44.6, -104.9, 11.9), (46.7, -105.2, 12.2, "drop"), (48.6, -104.4, Y3), (56.3, -103.5, Y3, "climb", True), (57.8, -103.6, 11.2), (61.4, -105.7, 12.4), (65.6, -105.7, 12.4, "climb"), (67.0, -105.6, 13.1), (75.9, -105.8, 13.1, "far", True), (80.2, -105.8, 13.1), (85.6, -105.5, 13.1), (87.7, -105.4, 13.52, "zip", True), (119.0, -106.0, 10.3), (128.1, -105.4, 10.3, "far", True), (131.7, -104.8, 10.5), (135.6, -104.75, 12.4, None, True), (139.4, -104.8, 10.5, "drop"), (141.4, -105.4, Y3), (145.6, -107.4, Y3, None, True), (146.4, -111.0, Y3), (149.2, -114.0, Y3)], (150, -118, Y3), feet_up(feet))


def feet_up(feet):
    """The upper town's paving is not mine and not here: past the line the word of the one who asks holds."""
    return lambda x, z, y=99.0, up=0.5: y if z < -110.0 else feet(x, z, y, up)


# ======================================================================
# where people are, where they go, what the places are called
# ======================================================================
SEAT = {"sit": 0.45, "eat": 0.45}      # a spot to sit on is given at the height of the seat


def people(feet):
    W, E_, N, S_ = -math.pi / 2, math.pi / 2, math.pi, 0.0
    def at(id, kind, x, z, y, yaw=0.0, note=None, seat=None):
        yy = feet(x, z, y, 0.6) if z > -110.0 else y; d.spot(id, kind, (x, yy + (SEAT.get(kind, 0.0) if seat is None else seat), z), yaw, note)
    # --- Kajen
    for i, x in enumerate((-40.4, -30.0, -20.6, 0.2, 8.6, 33.0, 41.4, 49.6, 71.8, 100.8, 111.0)):
        at(f"kaj-bank-{i}a", "sit", x - 0.4, -57.5, YD, 0.1)
        if i % 2:
            at(f"kaj-bank-{i}b", "sit", x + 0.4, -57.5, YD, -0.1)
    for i, x in enumerate((-34.2, -15.6, 2.4, 27.6, 43.6, 70.4, 86.4, 97.2, 115.2)):   # legs over the edge
        at(f"kaj-kant-{i}", "sit", x, -52.62, YD, 0.12 * (-1) ** i, "kant", 0.02)
    for i, (x, z, a) in enumerate(((86.2, -68.6, 1.2), (87.0, -67.6, -2.2), (89.2, -65.2, 0.6), (90.2, -64.4, -2.5), (91.8, -68.4, 2.8), (92.0, -67.2, -0.3), (88.0, -63.0, 1.9), (89.4, -69.4, 0.2), (92.8, -63.6, -1.2), (85.8, -64.6, 0.9))):
        at(f"dans-{i}", "dance", x, z, Y1 + 0.17, a)
    at("dans-gitarr", "play", 79.6, -64.6, Y1 + 0.62, E_, "gitarr"); at("dans-skivor", "work", 78.0, -67.0, Y1 + 0.62, E_ - 0.5, "skivor"); at("dans-ser-1", "stand", 83.2, -62.4, Y1, 1.2); at("dans-ser-2", "stand", 95.4, -66.0, Y1, W); at("dans-ser-3", "stand", 95.2, -67.0, Y1, W - 0.3); at("dans-ser-4", "lean", 90.8, -72.0, Y1, 0.0); at("dans-kiosk", "sit", 82.6, -66.0, Y1 + 0.3, E_, None, 0.02)
    dk = Y1 + 0.17
    for i, x in enumerate((122.4, 123.6, 126.0, 127.2)):
        at(f"baren-{i}", "sit", x, -68.85, dk, N + 0.15 * (-1) ** i, "baren", 0.75)
    at("baren-v", "sit", 120.75, -71.2, dk, E_, "baren", 0.75); at("baren-man", "work", 125.2, -71.4, dk, 0.0, "baren"); at("baren-ord", "talk", 124.6, -70.45, dk, 0.0, "the bar")
    for i, (x, z, a) in enumerate(((121.8, -64.4, N), (122.7, -66.0, 0.0), (125.8, -63.8, N), (126.6, -65.4, 0.0), (130.4, -66.9, W), (128.8, -66.3, E_))):
        at(f"baren-bord-{i}", "eat", x, z, dk, a, "baren")
    at("baren-dans-1", "dance", 123.8, -66.9, dk, 0.6); at("baren-dans-2", "dance", 124.6, -66.6, dk, -2.4); at("baren-ledstang", "lean", 130.9, -64.2, dk, E_)
    at("kaj-baatmaalare", "work", -36.9, -71.5, Y1, N, "pensel"); at("kaj-naet", "work", -17.4, -72.8, Y1, N, "nät"); at("kaj-bod", "sit", -24.0, -70.0, Y1, 0.0, None, 0.35); at("kaj-moped", "stand", 34.6, -73.0, Y1, N); at("kaj-moped-2", "lean", 33.4, -73.6, Y1, 0.8)
    for i, (x, z) in enumerate(((109.6, -70.2), (111.0, -70.0), (112.4, -70.2))):
        at(f"kaj-stol-{i}", "sit", x, z, Y1, 0.05, "solstol", 0.3)
    at("kaj-schack-1", "sit", 105.6, -67.2, Y1, N, "schack"); at("kaj-schack-2", "sit", 106.2, -68.8, Y1, 0.0, "schack"); at("kaj-kikare", "stand", 104.0, -54.7, YD, 0.0, "kikare"); at("kaj-kikare-2", "photo", 32.0, -54.7, YD, 0.0, "Kajen"); at("kaj-tidning", "lean", 4.2, -66.0, Y1, 0.6, "tidning"); at("kaj-fiske-1", "fish", 128.0, -58.0, Y1, 0.75); at("kaj-fiske-2", "fish", 130.8, -60.9, Y1, 0.85)
    for i, (x, z, a) in enumerate(((58.4, -73.4, 1.5), (59.0, -74.4, 1.5), (66.2, -72.8, -1.6), (66.6, -74.0, -1.5))):
        at(f"boule-{i}", "play" if i < 2 else "stand", x, z, Y1, a, "boule")
    at("boule-baenk", "sit", 61.6, -76.2, Y1, 0.0); at("kaj-lina", "play", 101.0, -60.9, Y1 + 0.62, E_, "lina", 0.0); at("gym-1", "play", 3.1, -48.2, 1.7, 0.0, "räck", 0.0); at("gym-2", "stand", 8.6, -44.6, 1.5, -1.2)
    # --- the cove
    for i, (x, z, y, a, k, n) in enumerate(((158.0, -51.8, 1.34, 0.2, "fish", None), (159.1, -53.4, 1.34, 1.4, "fish", None), (157.6, -60.4, 1.34, -1.5, "sit", "kant"), (149.4, -73.6, 1.3, N, "eat", None), (150.2, -75.2, 1.4, 0.0, "eat", None), (144.6, -71.8, 1.3, N, "work", "nät"), (166.2, -70.0, 0.8, 2.2, "work", "pensel"), (163.4, -73.4, 1.0, N, "work", "nät"), (154.0, -66.0, 0.6, 0.2, "stand", None))):
        at(f"viken-{i}", k, x, z, y, a, n, 0.02 if n == "kant" else None)
    # --- the sand
    for i, (x, z, a) in enumerate(((3.4, -42.6, 0.4), (1.8, -43.2, 0.25), (47.8, -42.4, -0.3), (88.0, -45.2, 0.2), (101.6, -46.6, -0.2), (31.0, -44.2, 0.3))):
        at(f"sand-ligger-{i}", "lie", x, z, 1.0, a, "handduk")
    for i, (x, z, a) in enumerate(((6.2, -45.8, 0.15), (7.4, -45.4, -0.1), (49.4, -44.2, 0.1), (90.4, -46.4, 0.25), (91.7, -46.2, -0.05), (34.2, -44.6, 0.2))):
        at(f"sand-stol-{i}", "sit", x, z, 1.0, a, "solstol", 0.3)
    for i, (x, z, a) in enumerate(((-27.8, -40.4, 1.4), (-28.0, -43.8, 1.6), (-22.0, -40.6, -1.5), (-22.2, -43.6, -1.7))):
        at(f"sand-boll-{i}", "play", x, z, 1.0, a, "volleyboll")
    at("sand-slott-1", "play", 37.0, -44.8, 1.2, 2.2, "sandslott"); at("sand-slott-2", "play", 36.2, -44.4, 1.2, 1.0, "sandslott"); at("sand-hytt-2", "sit", 32.35, -47.2, 2.1, 0.0, None, 0.02); at("sand-hytt-5", "lean", 42.4, -47.0, 1.4, 0.4); at("sand-vatten-1", "stand", 18.0, -31.0, 0.5, 0.0); at("sand-vatten-2", "stand", 84.0, -34.0, 0.4, 0.3); at("sand-vatten-3", "stand", -4.0, -30.0, 0.5, -0.3)
    # --- Storgatan and its terrace
    for i, (x, z) in enumerate(((-27.5, -84.5), (-19.5, -84.5), (3.8, -84.4), (10.5, -84.4), (43.8, -79.4), (52.4, -79.4), (85.0, -79.6), (134.6, -79.4), (147.6, -80.0), (174.5, -80.2))):
        at(f"terrass-bank-{i}", "sit", x + 0.35 * (-1) ** i, z, Y2, 0.08)
    for i, (x, z, a) in enumerate(((-10.7, -101.6, 0.1), (-23.2, -101.6, 0.0), (59.0, -101.6, 0.0), (133.0, -101.6, 0.1), (160.6, -101.6, 0.0), (157.0, -101.6, 0.0), (45.3, -101.5, 1.3), (168.0, -101.4, -0.2), (178.6, -101.5, -0.3), (33.6, -82.9, 0.0), (121.6, -83.2, 0.0), (140.4, -85.9, 0.0))):
        at(f"gata-bank-{i}", "sit", x, z, Y2 + 0.06, a)
    for i, (x, z, a, n) in enumerate(((-41.0, -102.7, 0.0, "verkstad"), (-13.4, -101.2, 0.0, "tvätt"), (43.0, -105.2, 0.0, "bageri"), (-10.2, -90.8, 0.0, "fisk"), (-3.4, -90.9, 0.0, "frukt"), (36.0, -83.0, 0.0, "skor"), (62.4, -93.4, N, "cykel"), (138.6, -82.7, N, "rök"), (162.4, -82.6, 0.2, "nät"), (166.0, -80.6, E_, "kran"), (89.6, -82.5, N, "torgstånd"), (93.3, -82.8, N, "torgstånd"), (110.6, -82.7, N, "torgstånd"), (114.3, -82.4, N, "torgstånd"))):
        at(f"arbete-{n}-{i}", "work", x, z, Y2 + 0.06, a, n)
    for i, (x, z, a) in enumerate(((-11.6, -88.4, N), (-3.0, -88.3, N), (42.2, -103.0, N), (89.4, -80.2, N), (110.9, -80.0, N), (-15.6, -100.9, N), (68.4, -100.9, N), (74.4, -101.0, N), (122.2, -100.6, N + 0.3))):
        at(f"kund-{i}", "stand", x, z, Y2 + 0.06, a)
    for i, (x, z, a) in enumerate(((-5.9, -84.7, N), (-5.2, -86.1, 0.0), (75.0, -87.2, N), (75.8, -88.8, 0.1), (70.4, -84.6, 0.0), (80.7, -84.6, 0.0))):
        at(f"skugga-{i}", "eat" if i < 4 else "sit", x, z, Y2, a, "schack" if i in (2, 3) else None)
    tables = ((110.6, -98.9), (113.6, -99.4), (111.0, -95.4), (114.2, -95.6), (110.8, -91.8), (114.0, -91.9))
    for i, (x, z) in enumerate(tables):
        n = 2 + i % 3
        for j in range(n):
            a = 0.6 * i + j / n * TAU
            if (i + j) % 4 != 3:
                at(f"torget-bord-{i}{j}", "eat", x + math.sin(a) * 0.68, z + math.cos(a) * 0.68, Y2, a + math.pi, "kafé")
    for i, a in enumerate((0.3, 1.5, 2.7, 4.2, 5.4)):   # on the wall round the tree
        at(f"torget-tradet-{i}", "sit", 93.0 + math.sin(a) * 2.32, -87.2 + math.cos(a) * 2.32, Y2 + 0.5, a, None, 0.02)
    at("torget-gungan", "sit", 96.3, -85.0, Y2, 0.0, "gunga", 0.62)
    for i, a in enumerate((0.9, 2.6, 4.9)):
        at(f"torget-fontan-{i}", "sit", 102.0 + math.sin(a) * 1.7, -89.4 + math.cos(a) * 1.7, Y2 + 0.5, a, None, 0.02)
    for i, (x, z, a) in enumerate(((98.7, -86.0, 0.8), (105.3, -86.0, -0.8), (98.9, -93.0, 2.3))):
        at(f"torget-bank-{i}", "sit", x, z, Y2, a)
    at("torget-musik", "play", 104.6, -84.2, Y2, N, "gitarr"); at("torget-kyparen", "work", 116.8, -98.0, Y2, W, "kafé"); at("torget-lek-1", "play", 99.6, -83.6, Y2, 0.7, "boll"); at("torget-lek-2", "play", 101.6, -81.8, Y2, -2.4, "boll")
    for i, (x, y, z) in enumerate(((99.0, Y2 + 0.5, -99.2), (105.2, Y2 + 1.0, -99.8), (98.6, Y2 + 2.9, -104.7), (105.8, Y2 + 2.9, -104.7), (103.6, Y2 + 3.0, -106.2))):
        at(f"trappan-{i}", "sit", x, z, y, 0.1 * (-1) ** i, "trappa", 0.02 if i not in (2, 3) else 0.42)
    # doors one can knock on: somebody is always in, nobody ever opens
    for i, x in enumerate((-30.1, -24.9, -4.6, 12.3, 31.9, 61.6, 71.4, 135.6, 164.4, 177.4)):
        at(f"gata-dorr-{i}", "door", x, -101.4, Y2 + 0.06, N)
    # --- the roofs
    at("tak-tvatt", "work", -13.0, -107.6, Y3, 0.4, "tvätt"); at("tak-stol", "sit", -24.6, -103.4, Y3, 0.2); at("tak-tomater", "work", 52.6, -107.3, Y3, N, "tomater"); at("tak-tomatstol", "sit", 53.0, -103.6, Y3, 0.3); at("tak-duvor", "work", 24.2, -106.2, Y2 + 7.45, 0.6, "duvor"); at("tak-kikare", "stand", 69.0, -104.0, Y2 + 8.45, 0.1, "kikare"); at("tak-solstol", "sit", 72.6, -104.4, Y2 + 8.45, -0.2, "solstol", 0.3); at("tak-gitarr", "play", 144.2, -103.6, Y3, 0.1, "gitarr", 0.45); at("tak-hangmatta", "lie", 176.4, -106.0, Y2 + 3.6, 0.2, "hängmatta", 0.80); at("tak-stolen", "sit", 86.4, -103.2, Y2 + 8.45, 0.2, None, 0.45)
    for i, (x, z, a) in enumerate(((118.6, -104.1, 1.4), (123.0, -107.55, -1.7), (125.0, -104.1, 1.8))):
        at(f"tak-kafe-{i}", "eat", x, z, Y2 + 5.65, a, "kafé")
    # --- views worth a picture
    for i, (x, y, z, a, n) in enumerate(((102.0, Y3, -109.4, 0.0, "Trappan"), (81.9, Y2 + 8.45, -103.2, 0.2, "Hörnet"), (182.6, Y2 + 6.9, -104.0, 0.4, "Sista huset"), (20.0, Y2 + 5.7, -98.0, W, "Bommen"), (-67.0, 2.0, -41.0, 0.1, "Hemma"))):
        at(f"bild-{i}", "photo", x, z, y, a, n)
    at("hemma-morgon", "photo", -58.48, -47.32, 1.75, 2.07, "Till stan")   # where the game sets him down when it begins on land: past the end of his rail, or it stands before the first picture
    # and whom he sees then: one who waxes a board, one with coffee on the corner of the quay, one who fishes, two who have been swimming
    at("morgon-vax", "work", -55.65, -45.7, 1.7, 1.05, "vax"); at("morgon-kaffe", "sit", -46.4, -52.62, YD, 0.1, "kant", 0.02); at("morgon-fiske", "fish", -46.0, -32.6, 0.9, 0.25); at("morgon-bad-1", "stand", -50.6, -39.0, 1.2, 0.9); at("morgon-bad-2", "stand", -49.7, -38.4, 1.2, -2.2); at("morgon-steg", "sit", -41.0, -50.6, 2.2, 0.0, "trappa", 0.02)
    at("anslag", "sign", 27.6, -75.8, Y1, 0.0, "Mormor Open. Saturday, if she comes. Otherwise Sunday"); at("skylt-bro", "sign", -44.6, -87.4, Y2, N, "The road goes all the way round the island. It does that every day"); at("skylt-guld", "sign", 21.15, -84.55, BF, -0.9, "Guldfisken. Everybody looks. Nobody has asked twice what it costs"); at("skylt-barad", "sign", 41.0, -72.6, Y1, 0.4, "Seven flavours. All good. Ask for the eighth")
    # who one can have a word with, by the names they have on the island's feed
    for id, x, z, y, a, n in (("glass", 43.0, -74.6, Y1, 0.0, "Glass-Göran"), ("fisk", -10.2, -89.3, Y2 + 0.1, 0.0, "Fisk-Olle"), ("bageri", 42.4, -104.95, Y2 + 0.06, 0.0, "Bagar-Lena"), ("tvatt", -13.4, -101.5, Y2 + 0.06, 0.0, "Tvätt-Maja"), ("kapten", 123.2, -82.7, Y2, 0.0, "Kapten Blom"), ("gun", -6.6, -39.6, 1.3, 0.3, "Farmor Gun"), ("pelle", 37.0, -44.8, 1.3, 2.2, "Pelle, 9"), ("dennis", 110.3, -68.8, Y1, 0.05, "Dennis (visiting)"), ("tvillingar", 99.6, -85.2, Y2, 0.8, "Siv and Sven"), ("posten", 153.0, -92.4, Y2, 0.0, "Posten"), ("barbro", 16.9, -88.5, BF, 0.0, "Barbro")):
        at(f"prata-{id}", "talk", x, z, y, a, n)
    at("gun-star", "stand", -6.6, -39.6, 1.3, 0.3, "gun"); at("posten-star", "work", 153.0, -92.2, Y2, 0.0, "posten")


def walks(feet):
    """A net: each of them begins and ends in a point of another, and those up to the street above in the points agreed with it."""
    U = lambda *q: [(x, (feet(x, z, y, 0.7) if z > -110.0 else y), z) for x, y, z in q]
    K, B, T, G = Y1, YD, Y2, Y2
    kaj = [(-46, K, -66), (-32, K, -66), (-20, K, -65.4), (-10, K, -65.4), (6, K, -64.6), (20, K, -66), (34, K, -64.6), (41.4, K, -65.2), (43.8, K, -69.9), (48, K, -70.3), (54, K, -69.6), (60, K, -66), (72, K, -66), (74.6, K, -64.4), (77.6, K, -62.6), (83, K, -59.8), (96, K, -61), (102, K, -66), (110, K, -64), (118, K, -61.4)]
    board = [(-46, B, -55.6), (-40, B, -56.4), (-10, B, -56.6), (20, B, -55.4), (50, B, -56.2), (55, B, -57.0), (65, B, -57.0), (72, B, -56.4), (80, B, -56.4), (110, B, -55.4), (117, B, -57), (118, K, -61.4)]
    street = [(-45, G, -94.6), (-32, G, -96), (-26, G, -96.6), (-20, G, -97.2), (-8, G, -97.6), (6, G, -97.2), (20, G, -95.8), (29.5, G, -96.6), (38, G, -97.4), (48, G, -97.6), (60, G, -97.4), (78, G, -97.6), (88, G, -97.0), (102, G, -96.6), (117, G, -97.4), (130, G, -97.6), (143, G, -97.4), (152, G, -97.4), (172, G, -97.6), (182, G, -96)]
    terr = [(-46, T, -82), (-32, T, -82.2), (-25.6, T, -82.0), (-18, T, -81.6), (-6, T, -82.6), (2.4, T, -82.8), (6, T, -82), (12, T, -80.6)]
    east = [(29.4, T, -81.2), (42, T, -81.2), (48, T, -82.4), (60, T, -80.6), (72, T, -82), (86, T, -81.0), (87, T, -84), (97, T, -84.2), (102, T, -82.2), (107.4, T, -84.2), (117.2, T, -84.4), (118, T, -80.8), (130.2, T, -82), (145, T, -81.8), (152, T, -81.4), (157.4, T, -78.5), (165.2, T, -78.3), (172, T, -81.6), (182, T, -81.6)]
    d.walk(U(*kaj)); d.walk(U(*board)); d.walk(U(*street)); d.walk(U(*terr)); d.walk(U(*east)); d.walk(U((-46, K, -66), (-47.2, K, -61.4), (-47.0, B, -57.0), (-46, B, -55.6)))
    for x, kz, tz in ((-32, -66, -82.2), (6, -64.6, -82), (48, -70.3, -82.4), (72, -66, -82)):   # the stairs between them
        d.walk(U((x, K, kz), (x, K, -76.4), (x, T, -80.6), (x, T, tz)))
    d.walk(U((102, K, -66), (102, K, -76.4), (102, T, -80.6), (102, T, -82.2))); d.walk(U((118, K, -61.4), (117.9, K, -73.4), (118.2, K, -75.7), (130.2, K, -75.8), (130.2, K, -76.4), (130.2, T, -80.6), (130.2, T, -82)))
    sand = {-40: -41, -10: -40, 20: -38, 50: -40, 80: -41, 110: -44.2}
    for x, bz in ((-40, -56.4), (-10, -56.6), (20, -55.4), (50, -56.2), (80, -56.4), (110, -55.4)):   # down to the sand, step by step
        n = max(6, math.ceil((YD - float(ground(float(x), SEA + 2.6)) + 0.25) / 0.17)); z1 = SEA + (n - 1) * 0.30 + 0.16; d.walk(U((x, B, bz), (x, B, SEA - 0.1)) + [(float(x), float(ground(float(x), z1)) + 0.02, z1)] + U((x, 1.0, sand[x])))
    d.walk(U((-40, 1, -41), (-33.5, 1, -37.6), (-10, 1, -40), (20, 1, -38), (50, 1, -40), (80, 1, -41), (103.6, 0.8, -42.4), (108.4, 0.6, -42.2), (110, 0.6, -44.2)))
    d.walk(U((20, G, -95.8), (20, G, -93.2), (20, BF, -91.6), (19.3, BF, -88.6), (18.2, BF, -85.4), (18.4, BF, -82.0), (19.8, BF, -79.4), (20, BF, -77.4), (20, K + 0.1, -69.6), (20, K, -66)))   # through the shop: everybody does
    for q in (((-25.6, T, -82.0), (-25.6, T, -92.0), (-26, G, -96.6)), ((-18, T, -81.6), (-20, G, -97.2)), ((6, T, -82), (6, G, -97.2)), ((29.4, T, -81.2), (29.5, T, -92.0), (29.5, G, -96.6)), ((48, T, -82.4), (48, G, -97.6)), ((87, T, -84), (87.7, T, -90.0), (87.6, G, -94.4), (88, G, -97.0)), ((130.2, T, -82), (130.6, T, -92.0), (130, G, -97.6)), ((152, T, -81.4), (152, G, -97.4)), ((172, T, -81.6), (172, G, -97.6))):   # between the houses
        d.walk(U(*q))
    d.walk(U((97, T, -84.2), (97.5, G, -89), (97.6, G, -95.0), (102, G, -96.6))); d.walk(U((107.4, T, -84.2), (107, G, -90.5), (102, G, -96.6))); d.walk(U((102, T, -82.2), (97, T, -84.2))); d.walk(U((102, T, -82.2), (107.4, T, -84.2)))
    for x in LANES:   # up to the street above, with a rest on the landing
        g = next(q for q in street if q[0] in (x, x + 0.0)) if any(q[0] == x for q in street) else (x, G, -97.4); d.walk(U(g, (x, G, -101.0)) + [(x, Y2 + 2.55, -104.97), (x, Y2 + 2.55, -106.0), (x, Y3, -109.95), (x, Y3, -110.0)])
    d.walk(U((102, G, -96.6), (100.4, G, -98.3)) + [(100.4, Y2 + 2.5, -102.62), (100.2, Y2 + 2.5, -105.12), (100.4, Y3, -109.95), (102.0, Y3, -110.0)]); d.walk(U((-46, K, -66), (-49.4, 2.6, -60.6), (-54.4, 2.0, -52.6), (-60.2, 1.7, -46.6)))
    g0 = float(ground(152, TERR + 6.7)); n = math.ceil((Y2 - g0 + 0.1) / 0.172); zf = TERR + n * 0.3; G_ = lambda x, z: (x, float(ground(float(x), float(z))) + 0.02, z)
    d.walk(U((152, T, -81.4)) + [(152.0, Y2, TERR - 0.1), G_(152.0, zf + 0.25), G_(154.6, zf + 0.6), G_(157.9, -71.3), G_(157.9, -70.5), (157.9, 1.34, -70.0), (157.9, 1.34, -53.6)]); d.walk([G_(157.9, -71.3), G_(160.4, -71.0), G_(162.0, -66.6), G_(166.8, -64.4), G_(170.6, -65.6), G_(171.8, -68.2), G_(177.0, -68.1)])


def names():
    d.named("saltvik", "Saltvik", 70, -92, 150, "The town. It has everything, except a hurry."); d.named("bradgarden", "Brädgården", 20, -84, 13, "Boards, wax and advice. Two of the three are free."); d.named("torget", "Torget", 101, -90, 19, "The tree came first. Everybody else sat down in its shade."); d.named("storgatan", "Storgatan", 40, -98, 60, "The big street. Seven metres of it.")
    d.named("kajen", "Kajen", 40, -64, 60, "Where people go who were not going anywhere."); d.named("dansbanan", "Dansbanan", 87, -66, 12, "Open whenever the music is."); d.named("sista-vagen", "Sista vågen", 125, -69, 10, "Closes after the last wave. It has not come yet."); d.named("saluhallen", "Saluhallen", -6.7, -88, 11, "Fish until seven. After that, coffee."); d.named("hemma", "Hemma", -68, -44, 16, "One room, one porch, one ocean.")
    d.named("viken", "Fiskarviken", 158, -66, 22, "The boats are resting. So are the fishermen.")


def everything():
    grounds(); kajen(); grand_stair(); north(); north2(); torget(); south(); details(); boathouse(); promenade(); home(); play(); cove(); signs(); green(); kajliv(); husvaggar(); inne()
    feet = Feet(); routes(feet); feet = Feet(); people(feet); walks(feet); names()


everything()
if "--dry" not in sys.argv:
    d.finish(out_dir())
