import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from kit import *
import mathutils.noise as mnoise
from cellar_pack import repack

# The memory hall: a brick cellar in the earth under the house. Everything
# Hugo made before this house is kept here, five arcade machines and nine
# small tools, and looked after: old brick, dark timber, and the exhibits
# glowing by themselves.

M = Module("cellar", seed=23)
R = M.rng
LOOKING = "--preview" in sys.argv
STILLS = os.environ.get("CELLAR_STILLS") if LOOKING else None  # pictures for the screens, in a preview only
STILLS = json.load(open(STILLS)) if STILLS else {}

X0, X1, ZB, ZF = -4.6, 4.6, -2.6, 2.2
FLOOR, TOP = -3.30, -0.50
WALL = 0.16
BASE = FLOOR - 0.03  # the walls go down behind the flags
SPRING, CROWN = -1.16, -0.66  # where a vault begins, and its top
BEAM_X, BEAM_W, BEAM_H = 1.53, 0.24, 0.26
CHIM = (-1.9, -1.1, -1.75)  # the chimney's foot: x, x, front


# ------------------------------------------------------------ colours

ACCENT = dict(tomato="#ff6e5e", blue="#35e0ff", yellow="#d8ff3d", pink="#ff4fd8", green="#3df08a", purple="#a78bff",
              orange="#ffb13d", teal="#8af0ff")  # lib/colors.ts
INK = "#e8f2e9"
NAVY, NAVY_LIT, NAVY_DARK, DECK = "#323858", "#48507a", "#191c2b", "#3a4169"  # the old machines, a little lifted
CLAY = ["#a9573f", "#8c4231", "#733629", "#b56b4c", "#96503c", "#5f3028", "#9c6a50"]
MORTAR = "#8b8073"
OAK, OAK_DARK = "#a88868", "#755c47"  # over old_timber


def deeper(h, k=1.3):
    """The same hue with more in it: film bleaches whatever shines."""
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    top = max(r, g, b)
    return "#" + "".join(f"{round(255 * max(0.0, top - (top - c) * k)):02x}" for c in (r, g, b))


for n, h in ACCENT.items():
    M.material("glow_" + n, color=h, emit=deeper(h), gain=1.6, wake=True)
    M.material("side_" + n, color=h, emit=deeper(h), gain=0.40, wake=True)
M.material("marquee", color="#ff4fd8", emit="#ff1fc2", gain=0.42, wake=True)
M.material("phosphor", color=INK, emit=INK, gain=2.3, wake=True)
M.material("phosphor_dim", color=INK, emit="#cfe0d2", gain=1.2, wake=True)
M.material("screen", color="#0b0c14", emit="#ffffff", gain=1.0)
M.material("flagstone", c="stone", n="stone", color="#b8b1a7", rough=0.62)
M.material("still", color="#1c2226", rough=0.10)  # water, and glass with nothing behind it
M.material("dome", color="#e6f3f5", kind="glass", rough=0.12)  # thin: it should hardly bend what is behind it
M.material("prints", c="cellar_atlas", n="gloss", color="#ffffff", rough=1.6)


for name in ("glass", "dark"):  # not baked: one looks through the one, and never quite sees the other
    with M.part(name, baked=False):
        pass
with M.part("paint"):   # baked, but apart: it has no thickness, and must not shade what it is painted on
    pass
# Everything else has one light map between it (the last section says how it is
# shared out). So a surface is one connected mesh wherever it can be.


# ------------------------------------------------------------ small tools


def mix(a, b, t):
    return tuple(p + (q - p) * t for p, q in zip(a, b))


def ramp(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def noise(x, y=0.0, z=0.0, f=1.0):
    return mnoise.noise(Vector((x * f + 31.7, y * f + 11.3, z * f + 57.1)))


def shade(tint, vary=0.0):
    k = 1 + R.uniform(-vary, vary)
    return tuple(c * k for c in tint_of(tint))


@contextlib.contextmanager
def aim(p, q, front=None):
    """A frame standing at p, its y axis toward q, its z axis toward `front`
    (up for things that lie, the viewer for things that stand)."""
    p, q = Vector(p), Vector(q)
    y = (q - p).normalized()
    f = Vector(front) if front else Vector((0, 1, 0) if abs(y.y) < 0.9 else (0, 0, 1))
    z = (f - y * f.dot(y)).normalized()
    m = Matrix((y.cross(z), y, z)).transposed().to_4x4()
    m.translation = p
    M.stack.append(M.stack[-1] @ m)
    try:
        yield (q - p).length
    finally:
        M.stack.pop()


# A surface is described flat, (a, b), and a "place" puts it in the room: d is
# the distance off the surface, toward us. a, b and d are always right-handed.


def facing_us(z):
    return lambda a, b, d=0.0: (a, b, z + d)


def facing_right(x):
    return lambda a, b, d=0.0: (x + d, b, -a)


def facing_left(x):
    return lambda a, b, d=0.0: (x - d, b, a)


def block(w, h, d, at, mat, tint=None, rot=(0, 0, 0), b=0.004, vary=0.0, grain="x", sides="brtl"):
    """A brick, a slab, a tile: a bevelled face toward +z, and those of its sides
    (bottom right top left) that can be seen. No back."""
    x, y, i, j = w / 2, h / 2, w / 2 - b, h / 2 - b
    v = [(-i, -j, 0), (i, -j, 0), (i, j, 0), (-i, j, 0)] + [(sx * x, sy * y, z) for z in (-b, -d) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    f = [(0, 1, 2, 3)] + [(4 * r + 4 + k, 4 * r + 4 + (k + 1) % 4, 4 * r + (k + 1) % 4, 4 * r + k) for r in (0, 1) for k in range(4) if r == 0 or "brtl"[k] in sides]
    with M.at(at, rot):
        M.mesh(v, f, mat, tint=shade(tint, vary), grain=grain)


def brick(w, h, d, at, rot=(0, 0, 0), sides=""):
    """Without sides where it stands close before a bed of mortar."""
    block(w, h, d, at, "plaster", R.choice(CLAY), rot, b=0.006, vary=0.12, sides=sides)


def face(poly, P, mat, tint=None):
    """One flat face of any outline: poly (a, b), at P(a, b, 0)."""
    if sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(poly, poly[1:] + poly[:1])) < 0:
        poly = poly[::-1]
    M.mesh([P(*q, 0) for q in poly], [tuple(range(len(poly)))], mat, tint=tint)


def prism(poly, P, thick, mat, tint=None, edge=None, c=0.003, back=False, vary=0.0):
    """A board sawn to an outline: poly (a, b), front at P(a, b, 0), `thick` deep.
    edge: a tint of its own for the sawn edge."""
    if sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(poly, poly[1:] + poly[:1])) < 0:
        poly = poly[::-1]
    n, ins = len(poly), []
    for k in range(n):
        p0, p1, p2 = Vector(poly[k - 1]), Vector(poly[k]), Vector(poly[(k + 1) % n])
        e, g = (p1 - p0).normalized(), (p2 - p1).normalized()
        a, b = Vector((-e.y, e.x)), Vector((-g.y, g.x))
        ins.append(p1 + (a + b) * (c / max(0.3, 1 + a.dot(b))))
    t = shade(tint, vary)
    M.mesh([P(*q, 0) for q in ins], [tuple(range(n))], mat, tint=t)
    rim = [P(*q, 0) for q in ins] + [P(*q, -c) for q in poly] + [P(*q, -thick) for q in poly]
    f = [(n * (r + 1) + k, n * (r + 1) + (k + 1) % n, n * r + (k + 1) % n, n * r + k) for r in (0, 1) for k in range(n)]
    M.mesh(rim, f, mat, tint=t if edge is None else edge)
    if back:
        M.mesh([P(*q, -thick) for q in poly], [tuple(range(n))[::-1]], mat, tint=t)


def notched(w, h, s):
    """The old site's corner: a rectangle with one square step at each."""
    x, y = w / 2, h / 2
    return [(-x + s, -y), (x - s, -y), (x - s, -y + s), (x, -y + s), (x, y - s), (x - s, y - s),
            (x - s, y), (-x + s, y), (-x + s, y - s), (-x, y - s), (-x, -y + s), (-x + s, -y + s)]


def timber(p, q, w, h, tint=OAK, mat="old_timber", n=None, wob=0.004, c=0.014, ends="", front=None):
    """A beam squared with an axe, from p to q: w wide, h high."""
    ring = [(-w / 2 + c, -h / 2), (w / 2 - c, -h / 2), (w / 2, -h / 2 + c), (w / 2, h / 2 - c),
            (w / 2 - c, h / 2), (-w / 2 + c, h / 2), (-w / 2, h / 2 - c), (-w / 2, -h / 2 + c)]
    with aim(p, q, front) as L:
        n = n or max(1, round(L / 0.45))
        v = [(x + R.uniform(-wob, wob), L * i / n, z + R.uniform(-wob, wob)) for i in range(n + 1) for x, z in ring]
        f = [(i * 8 + (j + 1) % 8, i * 8 + j, i * 8 + 8 + j, i * 8 + 8 + (j + 1) % 8) for i in range(n) for j in range(8)]
        if "a" in ends:
            f.append(tuple(range(8)))
        if "b" in ends:
            f.append(tuple(n * 8 + j for j in range(7, -1, -1)))
        M.mesh(v, f, mat, tint=shade(tint, 0.06))


def skin(P, a0, a1, lo, hi, mat="brick", step=0.22, holes=(), tint=None, steps=()):
    """A wall, or a vault rolled out flat, in squares fine enough to be painted
    with age. hi may be a function of a (which jumps at `steps`). holes: (a0, a1,
    b0, top), top likewise."""
    top = hi if callable(hi) else lambda a: hi
    n = max(1, round((a1 - a0) / step))
    cuts = {round(a0 + (a1 - a0) * i / n, 4) for i in range(n + 1)}
    for s in steps:
        cuts = {c for c in cuts if abs(c - s) > 0.05 or c in (a0, a1)} | {round(s, 4)}
    rows = [lo + step * j for j in range(1, 40)]
    for h in holes:
        k = 10 if callable(h[3]) else max(1, round((h[1] - h[0]) / step))
        cuts = {c for c in cuts if not h[0] - 0.03 < c < h[1] + 0.03 or c in (a0, a1)}
        cuts |= {round(h[0] + (h[1] - h[0]) * i / k, 4) for i in range(k + 1)}
    cuts = sorted(c for c in cuts if a0 - 1e-6 <= c <= a1 + 1e-6)
    tile = TILE[M.specs[mat]["c"]]
    verts, tints, faces, uvs, seen = [], [], [], [], {}

    def vid(a, b):
        k = (round(a, 4), round(b, 4))
        if k not in seen:
            seen[k] = len(verts)
            verts.append(P(a, b, 0))
            tints.append(tint(a, b) if tint else (1, 1, 1))
        return seen[k]

    for p, q in zip(cuts, cuts[1:]):
        m = (p + q) / 2
        runs, at = [], (lo, lo)
        for h in sorted((h for h in holes if h[0] < m < h[1]), key=lambda h: h[2]):
            runs.append((at, (h[2], h[2])))
            at = (h[3](p), h[3](q)) if callable(h[3]) else (h[3], h[3])
        runs.append((at, (top(p + 1e-6), top(q - 1e-6))))
        for (l0, l1), (t0, t1) in runs:
            if max(t0 - l0, t1 - l1) < 0.002:
                continue
            mid = [r for r in rows if max(l0, l1) + 0.04 < r < min(t0, t1) - 0.04]
            left, right = [l0, *mid, t0], [l1, *mid, t1]
            for j in range(len(mid) + 1):
                c = [(p, left[j]), (q, right[j]), (q, right[j + 1]), (p, left[j + 1])]
                faces.append([vid(*e) for e in c])
                uvs.append([(a / tile[0], b / tile[1]) for a, b in c])
    M.mesh(verts, faces, mat, uvs=uvs, tint=tints)


def islands(P, a0, a1, b0, b1, inside, cell=0.07, thick=0.012, mat="plaster", tint=None, least=9):
    """What is left of a coat of plaster: wherever inside(a, b) > 0, with a broken
    edge. Crumbs smaller than `least` cells have fallen off."""
    na, nb = max(1, round((a1 - a0) / cell)), max(1, round((b1 - b0) / cell))
    ca, cb = (a1 - a0) / na, (b1 - b0) / nb
    f = [[inside(a0 + i * ca, b0 + j * cb) for i in range(na + 1)] for j in range(nb + 1)]
    seen = set()
    for start in [(j, i) for j in range(nb + 1) for i in range(na + 1) if f[j][i] > 0]:
        if start in seen:
            continue
        seen.add(start)
        piece = [start]
        for j, i in piece:  # it grows while we walk it
            for q in ((j - 1, i), (j + 1, i), (j, i - 1), (j, i + 1)):
                if 0 <= q[0] <= nb and 0 <= q[1] <= na and q not in seen and f[q[0]][q[1]] > 0:
                    seen.add(q)
                    piece.append(q)
        if len(piece) < least:
            for j, i in piece:
                f[j][i] = -0.01
    tile = TILE[M.specs[mat]["c"]]
    V, T, F, W, known = [], [], [], [], {}

    def pt(a, b, d, dark=1.0):
        k = (round(a, 5), round(b, 5), d)
        if k not in known:
            known[k] = len(V)
            V.append(P(a, b, d))
            T.append(tuple(c * dark for c in (tint(a, b) if tint else (1, 1, 1))))
        return known[k]

    def face(ids, ab):
        F.append(ids)
        W.append([(a / tile[0], b / tile[1]) for a, b in ab])

    def edge(e, g):
        face([pt(*e, -0.002, 0.7), pt(*g, -0.002, 0.7), pt(*g, thick), pt(*e, thick)], [e, g, g, e])

    def outmost(e, g):
        return any(abs(e[k] - q) + abs(g[k] - q) < 1e-6 for k, ends in ((0, (a0, a1)), (1, (b0, b1))) for q in ends)

    for j in range(nb):
        for i in range(na):
            v = [f[j][i], f[j][i + 1], f[j + 1][i + 1], f[j + 1][i]]
            if max(v) <= 0:
                continue
            c = [(a0 + i * ca, b0 + j * cb), (a0 + (i + 1) * ca, b0 + j * cb), (a0 + (i + 1) * ca, b0 + (j + 1) * cb), (a0 + i * ca, b0 + (j + 1) * cb)]
            out = []
            for k in range(4):
                p, q = v[k], v[(k + 1) % 4]
                if p > 0:
                    out.append((c[k], False))
                if (p > 0) != (q > 0):
                    t = p / (p - q)
                    out.append((mix(c[k], c[(k + 1) % 4], t), True))
            if len(out) < 3:
                continue
            face([pt(*e, thick) for e, _ in out], [e for e, _ in out])
            for (e, x), (g, y) in zip(out, out[1:] + out[:1]):
                if x and y or outmost(e, g):
                    edge(e, g)
    if F:
        M.mesh(V, F, mat, uvs=W, tint=T)


# ------------------------------------------------------------ pixels

# The old site's own letters, three by five (lib/hugo/parkour/render.ts), a
# digit per row. W is drawn to match, and N has a fourth column: in three it
# reads as an M.
LETTERS = {k: [int(c, 16) for c in v] for k, v in dict(
    A="25755", B="65656", C="34443", D="65556", E="74647", F="74644", G="34553", H="55755", I="72227", K="55655", L="44447",
    M="57755", N="9db99", O="25552", P="65644", R="65655", S="34216", T="72222", U="55553", V="55552", W="55775", X="55255", Y="55222").items()}
LETTERS |= {"2": [7, 1, 7, 4, 7], "0": [7, 5, 5, 5, 7], "6": [7, 4, 7, 5, 7]}  # these for the stencil

# The tools' and games' own marks, twelve by twelve (lib/pixel-icons.ts): three
# hex digits per row, one bit per cell.
ICONS = {k: [[c == "1" for c in f"{int(r, 16):012b}"] for r in v.split()] for k, v in {
    "advice": "060 060 0f0 0f0 3fc fff fff 3fc 0f0 0f0 060 060",
    "focus": "1f8 204 462 861 861 87d 87d 801 801 402 204 1f8",
    "roll": "1f8 3c4 7c2 fc1 fc1 fc1 fc1 fc1 fc1 7c2 3c4 1f8",
    "breathe": "1f8 204 402 8f1 9f9 9f9 9f9 9f9 8f1 402 204 1f8",
    "strip": "1f8 204 40e 81d 839 871 8e1 9c1 b81 702 204 1f8",
    "pixla": "f0f f0f f0f f0f 0f0 0f0 0f0 0f0 f0f f0f f0f f0f",
    "lorem": "fff fff 000 ffc ffc 000 fff fff 000 fe0 fe0 000",
    "sudoku": "198 198 198 fff fff 198 198 fff fff 198 198 198",
    "sjokort": "040 060 070 078 07c 07e 040 fff 7fe 3fc 000 cf3",
    "overrun": "200 3fc 3fe 3fc 3fe 3fc 200 200 200 200 700 f80",
    "adventure": "003 007 00e 01c 038 270 1e0 1c0 340 620 c00 800",
    "greyrot": "0f0 3fc 7fe ef7 ef7 fff fff 0f0 0f0 0f0 1f8 1f8",
    "survival-maxx": "3fc 7fe fff fff cf3 cf3 f9f fff 7fe 36c 36c 000",
    "knuff": "000 000 07e 0ff cb7 0b7 eff 0ff c7e 000 000 000",
}.items()}

# The front page's old wordmark as it stood there, 92 by 9: # bright, o dimmer.
# Only the K is redrawn: it read as an H from across the room.
WORDMARK = """
#...o#.#...oo..ooo#...oo#o...oo#o......#.....##oo#.o#..#...o#oo..ooooo#.##..oo..o##o....oo..
o...#o.#...##.#oo###.o###o#.#o#ooo#....o....oo###o.#o..#..##o###.###o#o.o#..#o.o#####...o#o.
o...##.#...#o.##..##.o#..oo.o#..#o#....o....#o.....o#.#o..#o..oo...o#...o#..oo.oo..##.#o##o#
#...oo.#...#o.o#.....o#..oo.##.........#....oo.....oo##...oo.......##...oo..o#.oo.....o#..o#
ooo#oo.o...##.##.oo#.o#..##..###oo.....o....o#ooo..###....##o###...o#...o#..#o.oo.##o.##..oo
oo..oo.#...oo.#o..##.##..#o.....###....o....o##....ooo#.......o#...#o...##..o#.oo..oo.#oo#o#
#...#o.#...oo.##..oo.o#..#o.#o...#o....#....o#.....oo.#o..o...o#...#o...#o..oo.oo..o#.#####o
#...##.o#o#o#.##oo#o.#oooo#.####oo#....##oo.#oo#o#.#o..#..o##ooo...##...o#o##o.####oo.o#..oo
#...o#..o#o#...oo#o...####...oo##o.....#oo#.#ooo#o.##..o...####....#o....oo##...#o##..oo..#o
""".split()


def cubes(spots, s, depth, mat, z=0.0, gap=0.06):
    """Square blocks standing out of a face, all in one mesh. spots: their centres.
    Two that touch have no sides between them."""
    h, v, f = s * (1 - gap) / 2, [], []
    taken = {(round(x / s * 2), round(y / s * 2)) for x, y in spots}
    for x, y in spots:
        k, c, r = len(v), round(x / s * 2), round(y / s * 2)
        v += [(x + sx * h, y + sy * h, z + d) for d in (0, depth) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        f += [(k + 4, k + 5, k + 6, k + 7)] + [(k + i, k + (i + 1) % 4, k + 4 + (i + 1) % 4, k + 4 + i) for i, (dc, dr) in enumerate(((0, -2), (2, 0), (0, 2), (-2, 0))) if (c + dc, r + dr) not in taken]
    if v:
        M.mesh(v, f, mat)


def wide(ch):
    return max(3, *(b.bit_length() for b in LETTERS[ch]))


def spell(text, s):
    """Centres of the lit cells of a line of LETTERS, centred on (0, 0)."""
    out, x = [], -(sum(wide(ch) + 1 for ch in text) - 2) / 2
    for ch in text:
        n = wide(ch)
        out += [((x + c) * s, (2 - r) * s) for r, bits in enumerate(LETTERS[ch]) for c in range(n) if bits >> (n - 1 - c) & 1]
        x += n + 1
    return out


def paint(rows, s, P, tint, lift=0.0015, worn=0.0, mat="white_gloss"):
    """Pixels painted flat on a surface. rows: lists of bools (or tints)."""
    if M._part.name == "static":
        with M.part("paint"):
            return paint(rows, s, P, tint, lift, worn, mat)
    h, w = len(rows), len(rows[0])
    v, f, tints = {}, [], []
    for r, row in enumerate(rows):
        for c, on in enumerate(row):
            if on and R.random() >= worn:
                f.append([v.setdefault(q, len(v)) for q in ((r + 1, c), (r + 1, c + 1), (r, c + 1), (r, c))])
                tints.append([shade(tint if on is True else on, 0.08)] * 4)
    if f:
        M.mesh([P((c - w / 2) * s, (h / 2 - r) * s, lift) for r, c in v], f, mat)
        M._part.tints[-len(f):] = tints


# ------------------------------------------------------------ the vaults


class Arch:
    """One bay's vault, in section: a shallow arc between two springings."""

    def __init__(self, a, b):
        h, rise = (b - a) / 2, CROWN - SPRING
        self.a, self.b, self.x = a, b, (a + b) / 2
        self.r = (h * h + rise * rise) / (2 * rise)
        self.y = CROWN - self.r
        self.half = math.asin(h / self.r)
        self.len = 2 * self.half * self.r

    def at(self, s, d=0.0):
        """The point s metres along the curve from the left, d under it."""
        t = s / self.r - self.half
        return self.x + math.sin(t) * (self.r - d), self.y + math.cos(t) * (self.r - d)

    def under(self, x, d=0.0):
        return self.y + math.sqrt(max(0.0, (self.r - d) ** 2 - (x - self.x) ** 2))

    def place(self, a, s, d=0.0):
        return (*self.at(s, d), -a)


g = BEAM_W / 2
ARCHES = [Arch(X0, -BEAM_X - g), Arch(-BEAM_X + g, BEAM_X - g), Arch(BEAM_X + g, X1)]


def ceiling(x, d=0.0):
    for A in ARCHES:
        if A.a <= x <= A.b:
            return A.under(x, d)
    return SPRING


HATCH = (-3.28, -2.16, -1.80)  # the stair's way out: x, x, front edge


def aged(a, b, seed, wet=0.0, soot=0.0):
    """How old brick looks: never one colour twice, wet and green at the foot."""
    k = 0.74 + 0.24 * noise(a, b, seed, 0.8) + 0.16 * noise(a, b, seed + 9, 2.6)
    c = mix((1.0, 0.90, 0.82), (0.86, 0.88, 0.86), ramp(-0.3, 0.5, noise(a, b, seed + 4, 1.4)))
    c = mix(c, (0.34, 0.40, 0.33), wet)
    return tuple(max(0.05, q * k * (1 - soot)) for q in c)


LEAK = (0.62, 1.76)  # x, z: where the water comes through


def vault_tint(A, seed):
    def t(a, s):
        x, _ = A.at(s)
        z = -a
        stain = ramp(0.75, 0.0, math.hypot((x - LEAK[0]) * 1.1, (z - LEAK[1]) * 0.7) + 0.25 * noise(x, z, 3, 2.2))
        roots = ramp(1.0, 0.2, math.hypot(x - 3.75, z - 0.9)) + ramp(1.1, 0.2, math.hypot(x + 4.33, z - 1.28))
        return aged(z, x, seed, wet=min(0.9, 0.8 * stain + 0.55 * min(1, roots)))
    return t


EDGE = 0.020 - ZF  # they end just behind the bricks of the cut edge
for i, A in enumerate(ARCHES):  # laid flat: a is -z, b runs along the curve
    s0, s1 = [min(range(400), key=lambda k: abs(A.at(A.len * k / 399)[0] - x)) * A.len / 399 for x in HATCH[:2]]
    skin(A.place, EDGE, -ZB, 0, A.len, holes=[(-HATCH[2], -ZB, s0, s1)] if i == 0 else (), tint=vault_tint(A, i))

# the cut edge: a ring of bricks on end over each bay, courses between them
v, f = [], []
xs = sorted({round(A.a + (A.b - A.a) * k / 20, 4) for A in ARCHES for k in range(21)} | {X0 - WALL, X1 + WALL})
for x in xs:
    v += [(x, (ceiling(x) if X0 <= x <= X1 else SPRING) - 0.003, ZF - 0.016), (x, TOP, ZF - 0.016)]
f = [(2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 1) for k in range(len(xs) - 1)]
M.mesh(v, f, "plaster", tint=MORTAR)
for sx in (-1, 1):  # they stand on the beams in a bed of mortar
    zb = CHIM[2] if sx < 0 else ZB
    M.box((BEAM_W, 0.03, ZF - 0.0165 - zb), (sx * BEAM_X, SPRING - 0.012, (ZF - 0.0165 + zb) / 2), "plaster", tint=MORTAR, bevel=0, skip="b")
RING = 0.112
for A in ARCHES:
    n = round(A.len / 0.077)
    for k in range(n):
        s = A.len * (k + 0.5) / n
        x, y = A.at(s, 0.005 - RING / 2)
        brick(A.len / n - 0.009, RING - 0.006, 0.03, (x, y, ZF - R.uniform(0, 0.006)), (0, 0, -math.degrees(s / A.r - A.half) + R.uniform(-1, 1)), "b")


def outside_ring(y):
    """The stretches of the cut edge at height y that are not vault."""
    out, at = [], X0 - WALL
    for A in ARCHES:
        k = (A.r + RING + 0.006) ** 2 - (y - A.y) ** 2
        if k <= 0:
            continue
        w = math.sqrt(k)
        out.append((at, A.x - w))
        at = A.x + w
    out.append((at, X1 + WALL))
    return [(a, b) for a, b in out if b - a > 0.03]


y = -1.12
while y < TOP - 0.02:
    h = min(0.08, TOP - y)
    for a, b in outside_ring(y + h / 2):
        x = a - (0.12 if round(y / 0.08) % 2 else 0)
        while x < b:
            l, r = max(a, x), min(b, x + 0.24)
            if r - l > 0.03:
                brick(r - l - 0.009, h - 0.010, 0.05, ((l + r) / 2, y + h / 2, ZF - R.uniform(0, 0.005)), (0, 0, R.uniform(-0.5, 0.5)))
            x += 0.24
    y += 0.08


# ------------------------------------------------------------ the walls

NICHES = [(2.62, "advice"), (3.60, "strip")]  # in the back wall
NW, NH, NSILL, NDEEP = 0.46, 0.38, -1.66, 0.40  # half-round on top


def arched(x, w, spring):
    return lambda a: spring + math.sqrt(max(0.0, (w / 2) ** 2 - (a - x) ** 2))


def back_tint(a, b):
    wet = ramp(-2.7, -3.25, b + 0.35 * noise(a, 0, 1, 1.5)) * 0.8
    return aged(a, b, 11, wet=wet, soot=0.2 * ramp(-1.3, -0.7, b))


def side_tint(seed):
    def t(a, b):
        wet = ramp(-2.5, -3.25, b + 0.4 * noise(a, 0, seed, 1.3)) * 0.85
        return aged(a, b, seed, wet=wet, soot=0.15 * ramp(-1.3, -0.7, b))
    return t


holes = [(x - NW / 2, x + NW / 2, NSILL, arched(x, NW, NSILL + NH)) for x, _ in NICHES]
skin(facing_us(ZB), X0, CHIM[0], BASE, lambda a: TOP if HATCH[0] < a < HATCH[1] else ceiling(a), steps=HATCH[:2], tint=back_tint)
skin(facing_us(ZB), CHIM[1], X1, BASE, ceiling, holes=holes, steps=(-BEAM_X + g, BEAM_X - g, BEAM_X + g), tint=back_tint)
skin(facing_right(X0), -ZF, -ZB, BASE, SPRING, tint=side_tint(21))
skin(facing_left(X1), ZB, ZF, BASE, SPRING, tint=side_tint(22))


def niche(P, x, w, sill, h, deep):
    """A whitewashed hole in a wall, a brick arch around it, a stone sill."""
    k, n = 10, 13
    arc = [(x - w / 2 * math.cos(math.pi * i / k), sill + h + w / 2 * math.sin(math.pi * i / k)) for i in range(k + 1)]
    rim = [(x - w / 2, sill)] + arc + [(x + w / 2, sill)]
    wash = lambda c: tuple(q * (0.86 + 0.22 * noise(c[0], c[1], x, 5)) for q in (0.40, 0.33, 0.27))
    M.mesh([P(a, b, -deep) for a, b in rim], [tuple(range(len(rim)))[::-1]], "plaster", tint=[wash(c) for c in rim])
    M.mesh([P(a, b, d) for a, b in rim for d in (0.0, -deep)], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(rim) - 1)], "plaster",
           tint=[wash(c) for c in rim for _ in (0, 1)])
    for i in range(n):
        t = math.pi * (i + 0.5) / n
        a, b = x - math.cos(t) * (w / 2 + 0.050), sill + h + math.sin(t) * (w / 2 + 0.050)
        brick(math.pi * (w / 2 + 0.03) / n - 0.006, 0.11, 0.022, P(a, b, 0.012 + R.uniform(0, 0.006)), (0, 0, 90 - math.degrees(t)), "brtl")
    for sx in (-1, 1):
        for j in range(round(h / 0.08)):
            wb = 0.11 if j % 2 else 0.075
            brick(wb, 0.071, 0.022, P(x + sx * (w / 2 + wb / 2 - 0.003), sill + 0.04 + j * 0.08, 0.010 + R.uniform(0, 0.005)), sides="brtl")
    M.box((w + 0.20, 0.05, deep + 0.06), P(x, sill - 0.025, -deep / 2 + 0.03), "stone", tint="#a59d92", bevel=0.008)


for x, _ in NICHES:
    niche(facing_us(ZB), x, NW, NSILL, NH, NDEEP)

# the chimney's foot, wide and warm, with a niche of its own
CN = (-1.44, 0.44, -2.26, 0.40, 0.42)  # x, w, sill, height, depth
MOUSE_X = -1.46  # and the mouse's front door
soot = lambda s: (lambda a, b: aged(a, b, s, wet=0.7 * ramp(-2.9, -3.3, b), soot=0.15 + 0.3 * ramp(-1.9, -1.0, b)))
skin(facing_us(CHIM[2]), CHIM[0], CHIM[1], BASE, ceiling, tint=soot(31),
     holes=[(MOUSE_X - 0.055, MOUSE_X + 0.055, FLOOR, FLOOR + 0.14), (CN[0] - CN[1] / 2, CN[0] + CN[1] / 2, CN[2], arched(CN[0], CN[1], CN[2] + CN[3]))])
skin(facing_right(CHIM[1]), -CHIM[2], -ZB, BASE, ceiling(CHIM[1]), tint=soot(32))
skin(facing_left(CHIM[0]), ZB, CHIM[2], BASE, ceiling(CHIM[0]), tint=soot(33))
niche(facing_us(CHIM[2]), *CN)

# the walls' own thickness, at the cut
for sx in (-1, 1):
    y, j = FLOOR - 0.15, 0
    M.box((WALL, SPRING - FLOOR + 0.15, 0.03), (sx * (X1 + WALL / 2), (SPRING + FLOOR - 0.15) / 2, ZF - 0.031), "plaster", tint=MORTAR, bevel=0, skip="r" if sx < 0 else "l")
    while y < SPRING + 0.03:
        cuts = [0, 0.16] if j % 2 else [0, 0.045 if sx > 0 else 0.115, 0.16]
        for a, b in zip(cuts, cuts[1:]):
            brick(b - a - 0.008, 0.071, 0.05, (sx * X1 + (a + b) / 2 - (WALL if sx < 0 else 0), y + 0.04, ZF - R.uniform(0, 0.005)), (0, 0, R.uniform(-0.6, 0.6)))
        y, j = y + 0.08, j + 1


# ------------------------------------------------------------ the floor

with M.part("dark"):  # what one sees between the flags
    M.mesh([(X0, FLOOR - 0.022, ZF - 0.01), (X1, FLOOR - 0.022, ZF - 0.01), (X1, FLOOR - 0.022, ZB), (X0, FLOOR - 0.022, ZB)], [(0, 1, 2, 3)], "earth", tint=0.12)
z = ZF
while z > ZB:
    d = min(R.uniform(0.34, 0.56), z - ZB)
    if z - d - ZB < 0.2:
        d = z - ZB
    x = X0
    while x < X1:
        w = min(R.uniform(0.36, 0.86), X1 - x)
        if X1 - x - w < 0.2:
            w = X1 - x
        cx, cz = x + w / 2, z - d / 2
        wet = ramp(0.75, 0.15, math.hypot(cx - LEAK[0], cz - LEAK[1]))
        t = mix((0.70, 0.66, 0.60), (0.50, 0.50, 0.50), R.random())
        t = mix(t, (0.20, 0.22, 0.24), wet * 0.8)
        t = mix(t, (0.34, 0.37, 0.31), 0.6 * ramp(0.7, 0.1, min(cx - X0, X1 - cx, cz - ZB)))
        block(w - 0.011, d - 0.011, 0.06, (cx, FLOOR + R.uniform(-0.003, 0.002), cz), "flagstone", t, (-90 + R.uniform(-0.25, 0.25), R.uniform(-0.25, 0.25), 0), b=0.007, vary=0.12, sides="b" if z == ZF else "")
        x += w
    z -= d
# its cut edge: the flags lie on a course of brick
M.box((X1 - X0, 0.10, 0.02), (0, FLOOR - 0.10, ZF - 0.03), "plaster", tint=MORTAR, bevel=0)
x = X0
while x < X1 - 0.02:
    w = min(R.choice((0.24, 0.24, 0.115)), X1 - x)
    brick(w - 0.009, 0.078, 0.05, (x + w / 2, FLOOR - 0.108, ZF - R.uniform(0, 0.006)), (0, 0, R.uniform(-0.6, 0.6)))
    x += w


# ------------------------------------------------------------ the timber

for sx in (-1, 1):
    x, y = sx * BEAM_X, SPRING - BEAM_H / 2
    timber((x, y, CHIM[2] if sx < 0 else ZB), (x, y, ZF - 0.002), BEAM_W, BEAM_H, OAK, wob=0.006, c=0.02, ends="b")
    POST_Z = 0.28
    timber((x, FLOOR + 0.16, POST_Z), (x, SPRING - BEAM_H, POST_Z), 0.19, 0.19, OAK, c=0.022, wob=0.005)
    M.box((0.30, 0.17, 0.30), (x, FLOOR + 0.08, POST_Z), "stone", tint="#8f8a83", bevel=0.02, seg=2)
    for sz in (-1, 1):
        timber((x, SPRING - BEAM_H - 0.52, POST_Z + sz * 0.07), (x, SPRING - BEAM_H + 0.04, POST_Z + sz * 0.58), 0.10, 0.11, OAK_DARK, c=0.012)


# ------------------------------------------------------------ prints and labels

PRINTS = dict(  # where each picture lies in cellar_atlas: x, y, w, h of 1024
    front_page=(0, 0, 512, 320), poster=(0, 324, 300, 424), mended=(304, 324, 170, 120), scores=(304, 448, 120, 170), book=(478, 330, 300, 200),
    grain=(782, 330, 170, 170), new=(304, 622, 104, 50), paper=(478, 534, 200, 150), plan=(682, 504, 190, 236), hall=(0, 752, 420, 104),
    jar=(424, 752, 150, 84), coin=(578, 752, 170, 60), way_up=(752, 744, 120, 110), lost=(876, 504, 144, 92), press=(876, 600, 144, 60),
    dot=(0, 862, 160, 160), disk0=(166, 862, 92, 52), disk1=(262, 862, 92, 52), disk2=(358, 862, 92, 52), dot_plate=(166, 922, 250, 62),
    open=(456, 862, 220, 90), tag=(682, 862, 170, 80), photo=(856, 862, 164, 120))
for i, k in enumerate("advice breathe focus lorem pixla roll sjokort strip sudoku".split()):
    PRINTS[k] = (516 + i % 2 * 254, i // 2 * 65, 250, 62)


def card(name, w, at, rot=(0, 0, 0), tint=None, bow=0.0):
    """A paper, a plate, a painting: w wide, facing +z. bow: how far its foot curls up."""
    x, y, pw, ph = PRINTS[name]
    u0, u1, v0, v1 = (x + 0.6) / 1024, (x + pw - 0.6) / 1024, 1 - (y + ph - 0.6) / 1024, 1 - (y + 0.6) / 1024
    h, n = w * ph / pw, 4 if bow else 1
    v = [((sx - 0.5) * w, (i / n - 0.5) * h, bow * (1 - i / n) ** 2.5) for i in range(n + 1) for sx in (0, 1)]
    a = [v0 + (v1 - v0) * i / n for i in range(n + 1)]
    with M.at(at, rot):
        M.mesh(v, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)], "prints",
               uvs=[((u0, a[i]), (u1, a[i]), (u1, a[i + 1]), (u0, a[i + 1])) for i in range(n)], tint=tint)
    return h


def framed(name, w, at, rot=(0, 0, 0), mat="walnut", b=0.035, tint=None):
    with M.at(at, rot):
        h = card(name, w, (0, 0, 0.008))
        for s in (-1, 1):
            M.box((w + 2 * b, b, 0.03), (0, s * (h + b) / 2, 0.012), mat, tint=tint, grain="x", skip="k", bevel=0.006)
            M.box((b, h, 0.03), (s * (w + b) / 2, 0, 0.012), mat, tint=tint, skip="ktb", bevel=0.006)


def plate(name, at, rot=(0, 0, 0), w=0.16):
    """A small brass label."""
    with M.at(at, rot):
        block(w + 0.006, w * 0.248 + 0.006, 0.006, (0, 0, 0.004), "brass", b=0.0015)
        card(name, w, (0, 0, 0.0046))


def tape(at, rot=(0, 0, 0), w=0.05, tint="#cdbb86"):
    M.quad((w, 0.018), at, "plaster", rot=rot, tint=tint)


# ------------------------------------------------------------ the machines

U = 0.044  # one step of the machines' outline
# The side, seen from its left: depth and height in steps, front to the right.
PROFILE = [(0, 0), (13, 0), (13, 2), (14, 2), (14, 17), (15, 17), (15, 18), (16, 18), (16, 19), (17, 19), (17, 22), (15, 22), (15, 23),
           (13, 23), (13, 24), (11, 24), (11, 25), (10, 25), (10, 28), (9, 28), (9, 31), (8, 31), (8, 34), (9, 34), (9, 35), (11, 35), (11, 39),
           (10, 39), (10, 40), (2, 40), (2, 39), (1, 39), (1, 37), (0, 37)]
WING = [(2, 17), (12.5, 17), (12.5, 1), (13, 1)] + PROFILE[2:29]  # as much of a side's inside as shows
CW, SIDE = 0.74, 0.032  # a machine's width, and its sides' thickness
IN = CW - 2 * SIDE
SW, SH = 0.612, 0.3264  # its glass, 30 by 16
zu = lambda k: (k - 8.5) * U
FRONT = zu(14) - 0.012  # the lower panel
flat = lambda a, b, d=0.0: (a, b, d)
lying = lambda a, b, d=0.0: (a, d, -b)


def machine(slug, x, z, yaw, lines, trim, glow, art, band, quirks, stick=(0, 0)):
    """The old site's arcade cabinet (lib/hugo/sprite.ts), as a real machine.
    band: what is printed across its front; quirks: what has happened to it since."""
    half, w = CW / 2, IN
    paintwork = lambda size, at, tint, **k: M.box(size, at, "white_gloss", tint=tint, **k)
    with M.at((x, FLOOR, z), (0, yaw, 0)):
        M.anchor(f"exhibit:{slug}", (0, 0.88, 0), size=[0.80, 1.78, 0.80])
        # two sides sawn in steps, with a painted edge and the game's mark
        poly = [(zu(a), b * U) for a, b in PROFILE]
        prism(poly, facing_left(-half), SIDE, "white_gloss", NAVY, trim, c=0.004)
        prism([(-a, b) for a, b in poly], facing_right(half), SIDE, "white_gloss", NAVY, trim, c=0.004)
        face([(-zu(a), b * U) for a, b in WING], facing_right(-w / 2), "white_gloss", NAVY)
        face([(zu(a), b * U) for a, b in WING], facing_left(w / 2), "white_gloss", NAVY)
        for P in (lambda a, b, d: (-half - d, b + 0.42, a - 0.06), lambda a, b, d: (half + d, b + 0.42, -a - 0.06)):
            paint(ICONS[slug], 0.034, P, art, worn=0.05)
        # the body between them
        M.quad((w, 15 * U), (0, 9.5 * U, FRONT), "white_gloss", tint="#3a4167")
        paintwork((w, 2 * U, 0.02), (0, U, zu(13) - 0.05), "#0c0d14", bevel=0, skip="kbtlr")
        with M.part("dark"):  # what one sees through its joints
            M.quad((w, 25.6 * U), (0, 26.8 * U, zu(2)), "earth", tint=0.05)
        lip = [(-w / 2, 17 * U, FRONT), (w / 2, 17 * U, FRONT), (w / 2, 19 * U, zu(17) - 0.012), (-w / 2, 19 * U, zu(17) - 0.012)]
        M.mesh(lip, [(0, 1, 2, 3)], "white_gloss", tint=NAVY_DARK)
        block(w, 2 * U, 0.02, (0, 20 * U, zu(17) - 0.008), "white_gloss", DECK, b=0.004)
        paintwork((w + 0.006, 0.03, 8.6 * U), (0, 40 * U - 0.022, zu(5.6)), NAVY, bevel=0.003, skip="blr")
        paintwork((w + 0.006, U * 0.9, 0.02), (0, 39.4 * U, zu(10.4) - 0.02), NAVY_LIT, bevel=0.003, skip="k")
        block(w - 0.01, 0.075, 0.004, (0, 3.1 * U, FRONT + 0.004), "iron", (0.8, 0.8, 0.88), b=0.0015)  # kicked for years
        for sx in (-1, 1):
            for sy in (-1, 1):
                M.ball(0.005, (sx * (w / 2 - 0.02), 3.1 * U + sy * 0.026, FRONT + 0.004), "iron", seg=6, rings=4)
        g = [[None] * 32 for _ in range(6)]
        band(lambda x, y, w, h, c: [g[j].__setitem__(i, c) for j in range(y, y + h) for i in range(x, x + w)])
        paint(g, 0.0205, lambda a, b, d: (a, b + 14.5 * U, FRONT + d), None, worn=0.06)
        # coin door
        with M.at((0, 8.1 * U, FRONT + 0.002)):
            prism(notched(0.25, 0.27, 0.016), flat, 0.012, "iron", (0.62, 0.62, 0.72), c=0.003)
            prism(notched(0.205, 0.225, 0.013), lambda a, b, d=0: (a, b, d + 0.007), 0.008, "white_gloss", "#1b1f30", c=0.002)
            for sx in (-1, 1):
                block(0.034, 0.058, 0.006, (sx * 0.045, 0.055, 0.013), "iron", (0.8, 0.8, 0.9), b=0.002)
                M.quad((0.010, 0.036), (sx * 0.045, 0.055, 0.0136), "glow_yellow")
            block(0.075, 0.055, 0.008, (0, -0.055, 0.014), "iron", (0.75, 0.75, 0.85), b=0.003)
            M.quad((0.058, 0.036), (0, -0.057, 0.0146), "white_gloss", tint="#05060a")
            M.cyl(0.008, 0.012, (0.078, 0.0, 0.012), "brass", rot=(90, 0, 0), seg=10)
        # the glass, leaning back in its bezel
        with M.at((0, 29 * U, zu(8.5) + 0.004), (-10.6, 0, 0)):
            my, mx = (0.426 - SH) / 2, (w - SW) / 2
            for sy in (-1, 1):
                paintwork((w + 0.008, my, 0.022), (0, sy * (SH / 2 + my / 2), 0), "#141724", bevel=0.004, skip="klr")
            for sx in (-1, 1):
                paintwork((mx, SH, 0.022), (sx * (SW / 2 + mx / 2), 0, 0), "#141724", bevel=0.004, skip="ktb")
                for sy in (-1, 1):
                    c = SW / 30
                    block(c, c, 0.02, (sx * (SW / 2 - c / 2), sy * (SH / 2 - c / 2), 0.004), "white_gloss", "#141724", b=0.002)
            for k in range(-8, 9):  # the loudspeaker
                M.quad((0.010, 0.022), (k * 0.019, SH / 2 + my * 0.52, 0.0116), "white_gloss", tint="#020308")
            card("coin", 0.095, (-0.255, -SH / 2 - my * 0.5, 0.0118))
            with M.part("screen:" + slug):
                M.quad((SW, SH), (0, 0, -0.006), "screen")
            for r, row in enumerate(STILLS.get(slug, [])):
                for c, hexa in enumerate(row):
                    hexa = hexa or "#07080f"
                    if hexa not in M.specs:
                        M.material(hexa, color=hexa, emit=hexa, gain=1.7)
                    s = SW / 30
                    M.quad((s, s), ((c - 14.5) * s, (7.5 - r) * s, -0.004), hexa)
            M.light("lamp", (0, 0, 0.03), watts=9, color=glow, kind="AREA", size=(SW, SH), look=(0, -0.05, 1))
        # the marquee, a lit box with the title standing out of it
        roof = [(-w / 2, 34.2 * U, zu(8.3)), (w / 2, 34.2 * U, zu(8.3)), (w / 2, 35 * U, zu(11) - 0.01), (-w / 2, 35 * U, zu(11) - 0.01)]
        M.mesh(roof, [(0, 1, 2, 3)], "white_gloss", tint="#10121c")
        with M.at((0, 37 * U, zu(11) - 0.012)):
            H = 4 * U - 0.012
            M.quad((w, H), (0, 0, 0), "marquee")
            for sy, m in ((1, "glow_pink"), (-1, "side_pink")):
                M.quad((w, 0.012), (0, sy * (H / 2 - 0.006), 0.001), m)
            for sy in (-1, 1):
                paintwork((w + 0.004, 0.010, 0.014), (0, sy * (H / 2 + 0.003), 0.003), NAVY_LIT, bevel=0.002, skip="klr")
            s = min(0.0215, (w - 0.07) / max(sum(wide(ch) + 1 for ch in t) - 1 for t in lines), (H - 0.045) / (len(lines) * 6 - 1))
            for i, line in enumerate(lines):
                with M.at((0, ((len(lines) - 1) / 2 - i) * 6 * s, 0)):
                    cubes(spell(line, s), s, 0.010, "phosphor")
            M.light("lamp", (0, -0.01, 0.04), watts=8, color="#ff4fd8", kind="AREA", size=(w, H), look=(0, -0.4, 1))
        # the deck: a stick with a coral ball, two buttons
        with M.at((0, 22.5 * U, zu(13.5)), (23.2, 0, 0)):
            paintwork((w + 0.006, 0.014, 0.325), (0, -0.007, 0), DECK, bevel=0.003, skip="blr")
            with M.at((-0.17, 0, 0.01)):
                prism(notched(0.125, 0.125, 0.02), lambda a, b, d=0: lying(a, b, d + 0.006), 0.006, "white_gloss", NAVY_DARK, c=0.002)
                M.lathe([(0.026, 0.006), (0.020, 0.014), (0.010, 0.020)], (0, 0, 0), "white_gloss", seg=14, tint="#0a0b10")
                with M.part("stick:" + slug, origin=(0, 0.006, 0)):
                    with M.at((0, 0.006, 0), (stick[0], 0, stick[1])):
                        M.cyl(0.0075, 0.075, (0, 0.040, 0), "white_gloss", seg=10, tint=INK)
                        M.ball(0.029, (0, 0.095, 0), "white_gloss", seg=18, rings=12, tint="#ff6e5e")
            for bx, m in ((0.07, "glow_pink"), (0.185, "glow_blue")):
                with M.at((bx, 0, 0)):
                    prism(notched(0.074, 0.054, 0.010), lambda a, b, d=0: lying(a, b, d + 0.005), 0.005, "white_gloss", NAVY_DARK, c=0.002)
                    prism(notched(0.056, 0.036, 0.008), lambda a, b, d=0: lying(a, b, d + 0.016), 0.014, m, c=0.003)
        # paint knocked off its corners down to the wood
        for _ in range(16):
            r, sx = R.uniform(0.004, 0.011), R.choice((-1, 1))
            a, b = [(sx * R.uniform(0.05, half - 0.05), 21.93 * U), (sx * (half - 0.012), R.uniform(19.2, 21.8) * U)][R.random() < 0.3]
            pts = [(a + math.cos(t) * r * R.uniform(0.6, 1.6), b + min(0.0, math.sin(t)) * r * R.uniform(0.5, 1.1)) for t in [math.tau * i / 7 for i in range(7)]]
            M.mesh([(p, q, zu(17) - 0.0065 + (0.0075 if abs(p) > w / 2 else 0)) for p, q in pts], [tuple(range(7))], "pine", tint=0.62)
        quirks()


CYAN, CORAL, MINT, LILAC, AMBER, PINK, ACID, ASH = "#2b8ea6", "#b1503f", "#2f9a62", "#6f5cb0", "#b57a28", "#a8358c", "#8fa82a", "#5b6577"  # printed, faded


def band_overrun(put):
    for r in (0, 4):
        for i in range(3):
            put(1 + i * 5 + r // 2, r, 3, 2, CYAN)
            put(28 - i * 5 - r // 2, r, 3, 2, CORAL)


def band_adventure(put):
    put(0, 5, 32, 1, MINT)
    for i in range(3):
        put(1 + i * 3, 0, 2, 2, CORAL)
    put(14, 2, 3, 3, CORAL), put(17, 3, 3, 1, "#c9d2ca"), put(23, 2, 4, 3, LILAC), put(29, 4, 1, 1, MINT)


def band_greyrot(put):
    for i, c in enumerate(("#343a4a", ASH, AMBER, MINT, PINK, CYAN, ASH, "#343a4a")):
        put(i * 4, 1, 3, 3, c)


def band_survival(put):
    for x, y in ((1, 3), (4, 0), (7, 4), (10, 1), (21, 0), (24, 4), (27, 2), (30, 0)):
        put(x, y, 1 + x % 2, 1 + x % 2, PINK)
    put(15, 2, 2, 2, MINT), put(13, 1, 1, 1, ACID), put(18, 4, 1, 1, ACID)


def band_knuff(put):
    for i in range(4):
        put(2 + i * 2, 2, 1, 1, "#c9d2ca")
    put(11, 0, 5, 1, "#c9d2ca"), put(11, 4, 5, 1, "#c9d2ca"), put(11, 1, 1, 3, "#c9d2ca"), put(15, 1, 1, 3, "#c9d2ca"), put(12, 1, 3, 3, CORAL)
    for i in range(3):
        put(20 + i * 4, 2, 2, 2, ASH)


def pennies(n, x, z):
    """Coins on the deck's edge: I play next."""
    for i in range(n):
        M.cyl(0.011, 0.003, (x + i * 0.027, 22.02 * U + 0.002, z + R.uniform(-0.004, 0.004)), "brass", seg=12)


def quirks_overrun():
    pennies(3, 0.05, zu(17) - 0.030)
    M.lathe([(0.030, 0), (0.034, 0.006), (0.033, 0.085), (0.035, 0.09), (0.030, 0.088), (0.030, 0.07), (0, 0.068)], (-0.24, 40 * U - 0.007, zu(7)), "white_gloss", seg=18, tint="#cfd6c8")  # a mug, left on top


def quirks_adventure():
    card("scores", 0.105, (0.235, 9.4 * U, FRONT + 0.004), (0, 0, -3), bow=0.012)
    tape((0.235, 11.1 * U, FRONT + 0.006), (0, 0, 4))


def quirks_greyrot():
    # the game has got into the wood: a grey bloom at its foot, and caps growing there
    for sx, P in ((-1, lambda a, b, d=0.0: (a, b, FRONT + 0.001 + d)), (1, lambda a, b, d=0.0: (-CW / 2 - d, b, a))):
        islands(P, -IN / 2 if sx < 0 else zu(0), IN / 2 if sx < 0 else zu(14), 0.09, 0.62,
                lambda a, b: 0.30 + 0.75 * noise(a, b, 5, 7) + 0.4 * noise(a, b, 6, 19) - 1.6 * (b - 0.08) - (1.5 * (a + 0.33) if sx < 0 else 0.9 * (zu(14) - a)),
                cell=0.022, thick=0.0025, tint=lambda a, b: tuple(c * (0.75 + 0.3 * noise(a, b, 2, 30)) for c in (0.40, 0.43, 0.44)))
    for i in range(9):
        x, z, h = -0.37 + 0.045 * i * R.uniform(0.7, 1.3) - (0.05 if i > 5 else 0), FRONT + R.uniform(0.015, 0.09), R.uniform(0.03, 0.085)
        if i > 5:
            x, z = -CW / 2 - R.uniform(0.02, 0.07), FRONT - R.uniform(0.02, 0.3)
        with M.at((x, 0, z), (R.uniform(-14, 14), 0, R.uniform(-14, 14)), h / 0.07):
            M.lathe([(0.008, 0), (0.0055, 0.03), (0.006, 0.05)], (0, 0, 0), "plaster", seg=8, tint="#cfc8ba")
            M.lathe([(0.006, 0.047), (0.026, 0.044), (0.028, 0.050), (0.021, 0.063), (0.010, 0.071), (0, 0.073)], (0, 0, 0), "white_gloss", seg=12, tint="#8d95a0")


def quirks_survival():
    card("mended", 0.225, (-0.13, 13.6 * U, FRONT + 0.006), (0, 0, 3.5), bow=0.02)
    for sx in (-1, 1):
        tape((-0.13 + sx * 0.095, 15.35 * U + sx * 0.006, FRONT + 0.008), (0, 0, 40 * -sx), 0.045)
    # and the thing it was mended with
    with M.at((0.285, 22.1 * U + 0.012, zu(15.6)), (0, 62, 90)):
        M.cyl(0.013, 0.09, (0, 0, 0), "red_gloss", seg=10, bevel=0.003)
        M.cyl(0.0035, 0.10, (0, 0.095, 0), "tin", seg=6)


def quirks_knuff():
    # NEW, it says. It was
    with M.at((0.27, 34.1 * U, zu(11) + 0.004), (0, 0, -7)):
        M.tube([(0, 0.055, -0.012), (0.004, 0.03, 0.004), (0, 0.012, 0.002)], 0.0012, "cloth", seg=4, tint="#b9ad92")
        card("new", 0.105, (0, -0.012, 0.002))
    pennies(2, -0.03, zu(17) - 0.028)


machine("overrun", -0.50, -1.50, 11, ["OVERRUN"], "#2b8296", ACCENT["blue"], "#2b8ea6", band_overrun, quirks_overrun, (4, -14))
machine("adventure", 0.88, -1.56, -3, ["ADVENTURE"], "#2f8f5c", ACCENT["green"], "#2f9a62", band_adventure, quirks_adventure, (0, 6))
machine("greyrot", 2.17, -1.50, 5, ["GREYROT"], "#737c8a", "#ffc06a", "#7d8696", band_greyrot, quirks_greyrot)
machine("survival-maxx", 3.10, -1.62, -7, ["SURVIVAL", "MAXX"], "#8fa02c", ACCENT["pink"], "#a8358c", band_survival, quirks_survival, (-9, 9))
machine("knuff", 4.02, -1.42, -17, ["KNUFF"], "#b8574a", "#ffa48c", "#b1503f", band_knuff, quirks_knuff, (13, 0))


# ------------------------------------------------------------ the relics

RELIC = dict(advice="yellow", focus="green", roll="orange", breathe="blue", strip="tomato", pixla="tomato", lorem="yellow", sudoku="purple", sjokort="teal")


def thickness(slug, c, r):
    """How many cells deep the sculpture is here: what makes a mark a thing."""
    k, q = math.hypot(c - 5.5, r - 5.5), max(abs(c - 5.5), abs(r - 5.5))
    return {
        "advice": 2 if q > 3 else 4 if q > 1 else 6,
        "breathe": 2 if k > 4 else 4 if k > 1.6 else 6,
        "focus": 4 if k > 4.4 else 2,
        "pixla": 4,
        "strip": 2 if k > 4.6 else 4,
        "sjokort": 2 if r < 7 else (6 if r == 7 else 4) if r < 10 else 6,
        "sudoku": 4 if r in (3, 4, 7, 8) else 2,
    }.get(slug, 2)


def sculpture(slug, size):
    """The mark in cubes. Its two faces glow; the sides are the same colour, deeper."""
    s, rows = size / 12, ICONS[slug]
    deep = {(c, r): thickness(slug, c, r) / 2 for r in range(12) for c in range(12) if rows[r][c]}  # cells, to each side
    g = s * 0.045
    lit, side = ([], []), ([], [])

    def quad(to, pts):
        i = len(to[0])
        to[0].extend(pts)
        to[1].append((i, i + 1, i + 2, i + 3))

    for (c, r), d in deep.items():
        x0, x1, y0, y1, z = (c - 6) * s + g, (c - 5) * s - g, (5 - r) * s + g, (6 - r) * s - g, d * s - g
        quad(lit, [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)])
        quad(lit, [(x1, y0, -z), (x0, y0, -z), (x0, y1, -z), (x1, y1, -z)])
        for dc, dr, (ax, ay), (bx, by) in ((-1, 0, (x0, y1), (x0, y0)), (1, 0, (x1, y0), (x1, y1)), (0, 1, (x0, y0), (x1, y0)), (0, -1, (x1, y1), (x0, y1))):
            e = deep.get((c + dc, r + dr), 0) * s
            if e >= d * s:
                continue
            for lo, hi in ((e, z), (-z, -e)) if e else ((-z, z),):
                quad(side, [(ax, ay, hi), (ax, ay, lo), (bx, by, lo), (bx, by, hi)])
    M.mesh(*lit, "glow_" + RELIC[slug])
    M.mesh(*side, "side_" + RELIC[slug])


def relic(slug, x, y, z, yaw=0, size=0.30, watts=5, wood="walnut", tint=None):
    """One of the old tools under its glass, on a turned foot standing at (x, y, z)."""
    r, k = size * 0.62, size / 0.30
    with M.at((x, y, z), (0, yaw, 0)):
        M.lathe([(0, 0), (r * 1.08, 0), (r * 1.12, 0.010), (r * 1.07, 0.020), (r * 1.05, 0.032), (r * 1.10, 0.042), (r * 1.06, 0.052), (r * 1.02, 0.054)],
                (0, 0, 0), wood, seg=24, tint=tint)
        M.lathe([(r * 1.04, 0.052), (r * 1.05, 0.060), (r * 1.0, 0.063), (r * 0.955, 0.053)], (0, 0, 0), "brass", seg=24)
        M.lathe([(r * 0.97, 0.056), (0, 0.060)], (0, 0, 0), "cloth", seg=12, tint="#1c2029")
        c = 0.060 + 0.026 + size / 2
        M.cyl(0.004, 0.05, (0, 0.075, 0), "brass", seg=8)
        with M.part("relic:" + slug, origin=(0, c, 0)):
            with M.at((0, c, 0)):
                sculpture(slug, size)
        M.light("lamp", (0, c, 0), watts=watts, color=ACCENT[RELIC[slug]], radius=size * 0.3)
        # tall enough for the thing to turn, and to rise a little when it is looked at
        hs, cap = c + size / 2 + 0.012, 0.105 * k
        dome = [(r * 0.985, 0.058), (r, 0.075), (r, hs)] + [(r * math.cos(a), hs + cap * math.sin(a)) for a in [math.pi / 2 * i / 7 for i in range(1, 7)]] + [(0, hs + cap)]
        with M.part("glass"):
            M.lathe(dome, (0, 0, 0), "dome", seg=24)
            M.ball(0.014 * k, (0, hs + cap + 0.010 * k, 0), "dome", seg=10, rings=6)
        M.anchor("exhibit:" + slug, (0, c, 0), size=[round(r * 2.3, 3), round(hs + cap + 0.03, 3), round(r * 2.3, 3)])
    return hs + cap


# ------------------------------------------------------------ what they stand on


def barrel(x, z, h=0.70, r=0.27):
    """Oak staves and iron hoops."""
    n, k = 18, 6
    with M.at((x, FLOOR, z), (0, 11, 0)):
        bulge = lambda t: r * (0.80 + 0.20 * math.sin(math.pi * t))
        for i in range(n):
            a0, a1 = math.tau * (i + 0.04) / n, math.tau * (i + 0.96) / n
            v = [(math.sin(a) * bulge(j / k), h * j / k, math.cos(a) * bulge(j / k)) for j in range(k + 1) for a in (a0, a1)]
            M.mesh(v, [(2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2) for j in range(k)], "old_timber", tint=shade("#96714e", 0.22))
        M.lathe([(bulge(j / k) - 0.004, h * j / k) for j in range(k + 1)], (0, 0, 0), "old_timber", seg=n, tint="#1c1611")  # the dark between the staves
        M.lathe([(r * 0.80, h), (r * 0.74, h), (r * 0.74, h - 0.02), (0, h - 0.02)], (0, 0, 0), "old_timber", seg=n, tint="#7d5d40")
        for t in (0.05, 0.24, 0.76, 0.95):
            e = 0.028 / h
            M.lathe([(bulge(t - e) + 0.001, h * (t - e)), (bulge(t - e) + 0.006, h * (t - e)), (bulge(t + e) + 0.006, h * (t + e)), (bulge(t + e) + 0.001, h * (t + e))],
                    (0, 0, 0), "iron", seg=n, tint=(1.0, 0.86, 0.74))


def column(x, z, h=0.96):
    """A piece of a much grander building."""
    stone = lambda k=1.0: tuple(c * k for c in (0.66, 0.64, 0.60))
    with M.at((x, FLOOR, z), (0, -9, 0)):
        M.box((0.46, 0.07, 0.46), (0, 0.035, 0), "plaster", tint=stone(0.9), bevel=0.008)
        M.lathe([(0.21, 0.07), (0.225, 0.085), (0.225, 0.105), (0.21, 0.12), (0.185, 0.125), (0.18, 0.14), (0.195, 0.155), (0.195, 0.165), (0.17, 0.175)], (0, 0, 0), "plaster", seg=32, tint=stone())
        n, y0, y1 = 64, 0.172, h - 0.13
        rim = lambda r, y: [(math.sin(math.tau * i / n) * r * (1, 0.955, 0.93, 0.955)[i % 4], y, math.cos(math.tau * i / n) * r * (1, 0.955, 0.93, 0.955)[i % 4]) for i in range(n)]
        M.mesh(rim(0.165, y0) + rim(0.148, y1), [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], "plaster", tint=stone())
        M.lathe([(0.150, y1), (0.165, y1 + 0.012), (0.155, y1 + 0.025), (0.165, y1 + 0.03), (0.205, y1 + 0.065), (0.205, y1 + 0.075)], (0, 0, 0), "plaster", seg=32, tint=stone())
        M.box((0.45, 0.055, 0.45), (0, h - 0.0275, 0), "plaster", tint=stone(0.95), bevel=0.008)
        for a, s in ((0.7, 0.03), (2.9, 0.022)):  # chipped in the move
            M.rock(s, (math.sin(a) * 0.33, 0.012, math.cos(a) * 0.33), "plaster", tint=stone(0.8), div=0, squash=0.6)


def big_blocks(x, z, sizes=((0.40, 0.34, "#3d4468", 6), (0.37, 0.30, "#8f4338", -9), (0.42, 0.28, "#3a6e62", 3))):
    """The biggest pixels there are: three painted blocks from a nursery."""
    y = FLOOR
    for w, h, tint, yaw in sizes:
        with M.at((x, y, z), (0, yaw, 0)):
            M.box((w, h, w), (0, h / 2, 0), "white_gloss", tint=tint, bevel=0.014, seg=2, skip="b")
            g = [[tuple(c * R.choice((0.55, 0.75, 1.35, 1.6)) for c in tint_of(tint)) if R.random() < 0.55 else None for _ in range(6)] for _ in range(4)]
            paint(g, 0.052, lambda a, b, d: (a, b + h / 2, w / 2 + d), None, worn=0.05)
        y += h
    return y


def vitrine(x, z, slugs, w=0.70, deep=0.44, gap=0.52):
    """An old glazed cupboard, its door left ajar. z is its back."""
    y0, top = 0.25, 0.25 + gap * len(slugs)
    wood = lambda size, at, **k: M.box(size, at, "walnut", **{"bevel": 0.005, "tint": 1.0, **k})
    with M.at((x, FLOOR, z)):
        for sx in (-1, 1):
            wood((0.026, top - 0.05, deep), (sx * (w / 2 - 0.013), (top + 0.05) / 2, deep / 2))
            for dz in (0.05, deep - 0.05):
                M.lathe([(0.018, 0), (0.030, 0.012), (0.034, 0.028), (0.026, 0.045), (0.030, 0.055)], (sx * (w / 2 - 0.05), 0, dz), "walnut", seg=14)
        M.boards("xy", -w / 2 + 0.026, w / 2 - 0.026, y0, top, 0.02, "white_wood", width=0.108, tint="#5d6a5c", vary=0.12)
        wood((w + 0.03, 0.035, deep + 0.02), (0, 0.07, deep / 2))
        wood((w - 0.05, 0.13, 0.02), (0, 0.155, deep - 0.03))
        for i in range(len(slugs) + 1):
            wood((w - 0.052, 0.022, deep - 0.05), (0, y0 + i * gap - 0.011, deep / 2 - 0.02), bevel=0.003)
        for dw, dh, y in ((0.03, 0.03, 0.0), (0.075, 0.026, 0.028), (0.11, 0.020, 0.051)):
            wood((w + dw, dh, deep + dw / 2), (0, top + 0.015 + y, deep / 2 + dw / 4))
        # the drawer, not quite shut: three disks
        with M.at((0.015, 0.155, deep + 0.055), (0, -3, 0)):
            wood((w - 0.12, 0.105, 0.022), (0, 0, 0), bevel=0.007)
            for sx in (-1, 1):
                wood((0.012, 0.075, 0.10), (sx * (w / 2 - 0.075), -0.01, -0.055), bevel=0)
                M.lathe([(0.006, 0), (0.007, 0.012), (0.016, 0.020), (0.014, 0.030), (0, 0.033)], (sx * 0.16, 0, 0.011), "brass", seg=12, rot=(90, 0, 0))
            for i in range(3):
                with M.at((-0.10 + i * 0.10, 0.035, -0.035 - 0.008 * i), (-16 - 5 * i, 8 * i - 6, 4 - 5 * i)):
                    M.box((0.095, 0.098, 0.004), (0, 0, 0), "white_gloss", tint=("#20242e", "#7a2a3a", "#2a4a66")[i], bevel=0.0015)
                    card(f"disk{i}", 0.075, (0, 0.018, 0.0026))
        # its door
        with M.at((-w / 2, 0, deep), (0, -24, 0)):
            h, m = top - y0 + 0.02, (top + y0) / 2
            for px in (0.024, w - 0.024):
                wood((0.048, h, 0.026), (px, m, 0.0))
            for sy in (-1, 1):
                wood((w - 0.096, 0.05, 0.026), (w / 2, m + sy * (h / 2 - 0.025), 0.0))
            for i in range(1, len(slugs)):
                wood((w - 0.096, 0.016, 0.018), (w / 2, y0 + i * gap - 0.01, 0.0), bevel=0.003)
            with M.part("glass"):
                M.quad((w - 0.09, h - 0.09), (w / 2, m, 0.0), "glass")
            M.cyl(0.006, 0.03, (w - 0.024, m, 0.02), "brass", seg=8, rot=(90, 0, 0))
            M.ball(0.011, (w - 0.024, m, 0.038), "brass", seg=10, rings=6)
            for sy in (-1, 1):
                M.cyl(0.006, 0.06, (0.0, m + sy * h * 0.36, 0.010), "brass", seg=8)
        for i, (slug, yaw) in enumerate(slugs):
            y = y0 + (len(slugs) - 1 - i) * gap
            relic(slug, 0, y, 0.20, yaw, 0.26, 1.6)
            plate(slug, (0.03 * (i - 1), y + 0.022, deep - 0.055), (-28, 4 * i - 3, 0), 0.15)
        # an evening programme, very low
        with M.at((0.10, top + 0.076, 0.20), (0, 9, 0)):
            wood((0.34, 0.20, 0.15), (0, 0.10, 0), bevel=0.022, seg=2, tint=1.25)
            M.quad((0.18, 0.13), (-0.055, 0.105, 0.0755), "cloth", tint="#a08a5e")
            M.quad((0.085, 0.030), (0.095, 0.145, 0.0755), "glow_orange")
            for ky in (0.105, 0.062):
                M.cyl(0.014, 0.014, (0.095, ky, 0.08), "white_gloss", seg=14, rot=(90, 0, 0), tint="#d9ccb0", bevel=0.003)


barrel(-3.15, -1.42)
relic("sjokort", -3.15, FLOOR + 0.70, -1.42, -14)
plate("sjokort", (-3.12, FLOOR + 0.36, -1.142), (0, 3, 0))
column(-2.50, -0.62)
relic("breathe", -2.50, FLOOR + 0.96, -0.62, 8, wood="black_gloss")
plate("breathe", (-2.462, FLOOR + 0.9325, -0.388), (0, -9, 0), 0.17)
y = big_blocks(0.19, -1.72)
relic("pixla", 0.19, y, -1.72, 12)
plate("pixla", (0.20, y - 0.05, -1.506), (0, 3, 0), 0.17)
relic("roll", CN[0], CN[2], CHIM[2] - 0.20, 6, watts=2)
plate("roll", (CN[0] + 0.02, CN[2] - 0.025, CHIM[2] + 0.062), w=0.18)
for (x, slug), yaw in zip(NICHES, (-9, 7)):
    relic(slug, x, NSILL, ZB - 0.19, yaw, watts=2)
    plate(slug, (x + 0.01, NSILL - 0.025, ZB + 0.062), w=0.18)
vitrine(-2.35, ZB + 0.03, (("lorem", 7), ("focus", -6), ("sudoku", 10)))


# ------------------------------------------------------------ the old sign


def link(at, turned, s=0.030, r=0.0036):
    """One link of a chain, hanging."""
    n, k = 8, 4
    with M.at(at, (0, 90 if turned else 0, 0)):
        path = [Vector((math.cos(t) * s * 0.36, math.sin(t) * s * 0.36 + (s * 0.30 if math.sin(t) > 0 else -s * 0.30), 0)) for t in [math.tau * (i + 0.5) / n for i in range(n)]]
        v, f = [], []
        for i, p in enumerate(path):
            d = (path[(i + 1) % n] - path[i - 1]).normalized()
            out = Vector((d.y, -d.x, 0))
            v += [p + (out * math.cos(a) + Vector((0, 0, 1)) * math.sin(a)) * r for a in [math.tau * j / k for j in range(k)]]
            f += [(i * k + j, i * k + (j + 1) % k, (i + 1) % n * k + (j + 1) % k, (i + 1) % n * k + j)[::-1] for j in range(k)]
        M.mesh(v, f, "iron", smooth=True)


def chain(p, q, s=0.030):
    p, q = Vector(p), Vector(q)
    n = max(1, round((q - p).length / (s * 1.06)))
    for i in range(n):
        link(p + (q - p) * ((i + 0.5) / n), i % 2)


SIGN = Vector((0.0, -1.262, -1.50))  # its middle
HOOK_X, HOOK_Y = 0.78, ceiling(0.78) + 0.004


def sign():
    """The old front page's name, a slab of its darkness on two chains. The last letter gave up."""
    s, tilt = 0.0275, -1.5
    at = lambda c, r: ((c - 45.5) * s, (4 - r) * s)
    with M.part("sign", origin=(SIGN.x, HOOK_Y, SIGN.z)):
        with M.at(SIGN, (0, 0, tilt)):
            w, h = 92 * s + 0.085, 9 * s + 0.085
            prism(notched(w, h, s * 1.4), lambda a, b, d=0: (a, b, d - 0.012), 0.045, "white_gloss", "#12141f", NAVY_LIT, c=0.003, back=True)
            prism(notched(w - 0.030, h - 0.030, s * 1.4), lambda a, b, d=0: (a, b, d - 0.008), 0.004, "white_gloss", "#0b0c14", "#090a10", c=0.001)
            for m, ch in (("phosphor", "#"), ("phosphor_dim", "o")):
                cubes([at(c, r) for r, row in enumerate(WORDMARK) for c in range(85) if row[c] == ch], s, 0.022, m, z=-0.006)
            for sx in (-1, 1):
                for sy in (-1, 1):
                    M.ball(0.007, (sx * (w / 2 - 0.05), sy * (h / 2 - 0.013), -0.012), "tin", seg=8, rings=5)
            for sx in (-1, 1):
                M.box((0.05, 0.030, 0.012), (sx * HOOK_X, h / 2 + 0.005, -0.03), "iron", bevel=0.002)
            M.box((0.12, 0.075, 0.04), (1.02, 0.03, -0.075), "iron", bevel=0.006)
            # the letter that let go of three of its four screws
            with M.at((*at(91.4, -0.4), 0.006), (0, 0, 15)):
                M.ball(0.007, (-0.006, -0.006, 0.026), "tin", seg=8, rings=5)
                for tint, ch in (("#a3b0a6", "#"), ("#87938a", "o")):
                    spots = [((c - 91.4) * s, (-0.4 - r) * s) for r, row in enumerate(WORDMARK) for c in range(86, 92) if row[c] == ch]
                    hh, v, f = s * 0.47, [], []
                    for x, y in spots:
                        k = len(v)
                        v += [(x + a * hh, y + b * hh, d) for d in (0, 0.022) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                        f += [(k + 4, k + 5, k + 6, k + 7)] + [(k + i, k + (i + 1) % 4, k + 4 + (i + 1) % 4, k + 4 + i) for i in range(4)]
                    M.mesh(v, f, "white_gloss", tint=tint)
        t = math.radians(tilt)
        for sx in (-1, 1):
            x0, y0 = sx * HOOK_X, (9 * s + 0.085) / 2 + 0.022
            foot = SIGN + Vector((x0 * math.cos(t) - y0 * math.sin(t), x0 * math.sin(t) + y0 * math.cos(t), -0.03))
            chain((sx * HOOK_X, HOOK_Y - 0.02, SIGN.z), foot)
        M.tube([SIGN + Vector((1.02, 0.03, -0.09)), SIGN + Vector((1.06, 0.13, -0.11)), SIGN + Vector((0.95, 0.20, -0.06)), (HOOK_X + 0.03, HOOK_Y - 0.10, SIGN.z - 0.02), (HOOK_X + 0.02, HOOK_Y, SIGN.z - 0.02)],
               0.006, "black_gloss", seg=6, smooth_path=5)
    for sx in (-1, 1):
        M.lathe([(0.022, 0.004), (0.020, -0.006), (0.008, -0.012), (0.006, -0.026)], (sx * HOOK_X, HOOK_Y, SIGN.z), "iron", seg=10)
    for x in (-0.72, 0.0, 0.72):
        M.light("lamp", (x, SIGN.y + 0.01, SIGN.z + 0.11), watts=4, color="#dff2e2", radius=0.09)
        M.light("lamp", (x * 1.1, SIGN.y + 0.03, SIGN.z - 0.28), watts=6, color="#dff2e2", radius=0.12)  # and on the wall behind, or the sign hangs in a hole
    M.anchor("sign", SIGN, size=[2.65, 0.34, 0.08])


sign()


# ------------------------------------------------------------ the stair

SX0, SX1 = -4.53, -3.74  # its lower flight, side to side
LAND, SZ = -2.04, -0.68  # the landing's height; the first step's nose
UP, GO, UP2, GO2 = 0.21, 0.22, 0.22, 0.19
STEP = "#a8835f"


def step(w, deep, at, turn=0, t=0.042):
    """A plank worn hollow where everybody puts their feet."""
    prof = [(-deep, 0), (-0.008, 0), (0, -0.008), (0, -t + 0.006), (-0.006, -t), (-deep, -t)]
    n, v, f, c = 8, [], [], []
    for i in range(n + 1):
        u = i / n * 2 - 1
        dip = 0.011 * (1 - u * u) ** 1.5
        for j, (z, y) in enumerate(prof):
            v.append((u * w / 2, y - (dip if j < 3 else 0), z))
            c.append(tuple(q * (0.62 + 0.75 * (1 - u * u) ** 2 * (j in (1, 2))) for q in tint_of(STEP)))
    m = len(prof)
    f = [(i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j) for i in range(n) for j in range(m)]
    f += [tuple(range(m - 1, -1, -1)), tuple(n * m + j for j in range(m))]
    with M.at(at, (0, turn, 0)):
        M.mesh(v, f, "old_timber", tint=c, grain="x")


def stair():
    mid, w = (SX0 + SX1) / 2, SX1 - SX0
    for i in range(5):
        step(w - 0.05, GO + 0.045, (mid, FLOOR + UP * (i + 1), SZ - i * GO))
    top = lambda z: FLOOR + UP + 0.05 + (SZ - z) * UP / GO
    z1 = SZ - 5 * GO
    side = [(SZ + 0.03, FLOOR), (SZ + 0.03, top(SZ + 0.03)), (z1, top(z1)), (z1, top(z1) - 0.34), (SZ - 0.09, FLOOR)]
    for x in (SX1, SX0 + 0.05):
        prism([(-a, b) for a, b in side], facing_right(x), 0.045, "old_timber", OAK, c=0.006)
    # boarded in underneath, for the brooms
    zb = SZ - 0.13
    while zb > z1 + 0.02:
        h = top(zb) - 0.33 - FLOOR
        M.box((0.018, h, 0.105), (SX1 - 0.03, FLOOR + h / 2 + 0.005, zb - 0.055), "old_timber", tint=shade(OAK_DARK, 0.15), bevel=0.003, skip="l")
        zb -= 0.111
    # the landing, and the second flight along the back wall
    M.boards("xz", SX0 - 0.05, SX1, ZB, z1, LAND, "old_timber", width=0.13, thick=0.04, run="u", tint="#90705a", vary=0.14)
    M.box((w + 0.03, 0.15, 0.045), (mid, LAND - 0.115, z1 - 0.022), "old_timber", tint=OAK_DARK)
    M.box((0.045, 0.15, z1 - ZB), (SX1 - 0.022, LAND - 0.115, (z1 + ZB) / 2), "old_timber", tint=OAK_DARK)
    zs = (ZB, z1 - 0.06)
    for i in range(6):
        step(zs[1] - zs[0] - 0.03, GO2 + 0.045, (SX1 + i * GO2, LAND + UP2 * (i + 1), (zs[0] + zs[1]) / 2), -90)
    rise = lambda x: LAND + UP2 + 0.05 + (x - SX1) * UP2 / GO2
    x1 = SX1 + 6 * GO2 + 0.10
    prism([(SX1 - 0.03, rise(SX1 - 0.03)), (SX1 - 0.03, LAND - 0.12), (SX1 + 0.02, LAND - 0.12), (x1, rise(x1) - 0.34), (x1, min(TOP, rise(x1)))], facing_us(zs[1]), 0.045, "old_timber", OAK, c=0.006)
    # posts and a rail polished by hands
    px, pz = SX1 - 0.03, SZ + 0.10
    timber((px, FLOOR, pz), (px, FLOOR + 1.0, pz), 0.085, 0.085, OAK, c=0.012, wob=0.001, ends="b")
    M.lathe([(0.030, 0), (0.036, 0.012), (0.022, 0.024), (0.042, 0.055), (0.050, 0.080), (0.040, 0.110), (0.018, 0.126), (0, 0.130)], (px, FLOOR + 0.99, pz), "walnut", seg=20)
    lx, lz = SX1 - 0.03, z1 + 0.035
    timber((lx, FLOOR, lz), (lx, LAND + 0.90, lz), 0.085, 0.085, OAK, c=0.012, wob=0.001, ends="b")
    M.lathe([(0.030, 0), (0.036, 0.012), (0.022, 0.024), (0.042, 0.055), (0.050, 0.080), (0.040, 0.110), (0.018, 0.126), (0, 0.130)], (lx, LAND + 0.89, lz), "walnut", seg=20)
    M.tube([(px, FLOOR + 0.90, pz), (lx, LAND + 0.78, lz)], 0.026, "walnut", seg=10, tint=1.3)
    for i in (1, 3):
        z = SZ - i * GO - 0.08
        M.tube([(px, FLOOR + UP * (i + 1), z), (px, FLOOR + 0.90 + (pz - z) * (LAND + 0.78 - FLOOR - 0.90) / (pz - lz), z)], 0.014, "walnut", seg=6)
    xe = SX1 + 3.0 * GO2
    M.tube([(lx, LAND + 0.80, lz - 0.02), (xe, rise(xe) + 0.62, zs[1] - 0.02)], 0.026, "walnut", seg=10, tint=1.3)
    for i in (1, 2):
        x = SX1 + i * GO2 + 0.09
        M.tube([(x, LAND + UP2 * (i + 1), zs[1] - 0.05), (x, rise(x) + 0.63, zs[1] - 0.03)], 0.014, "walnut", seg=6)
    # the hatch: shut, but somebody is still up
    hx0, hx1, hz = HATCH
    M.boards("xz", hx0, hx1, ZB, hz, TOP - 0.03, "old_timber", width=0.13, thick=0.03, gap=0.008, run="u", tint="#6e5745", face=-1)
    M.mesh([(hx0, TOP - 0.01, ZB), (hx1, TOP - 0.01, ZB), (hx1, TOP - 0.01, hz), (hx0, TOP - 0.01, hz)], [(0, 1, 2, 3)], "bulb")
    skin(facing_right(hx0), -hz, -ZB, ceiling(hx0) - 0.01, TOP, tint=soot(5))
    skin(facing_left(hx1), ZB, hz, ceiling(hx1) - 0.01, TOP, tint=soot(6))
    M.light("aux", (hx0 + 0.45, TOP - 0.10, (ZB + hz) / 2 + 0.1), watts=42, radius=0.12)


stair()


# ------------------------------------------------------------ the carpet


def carpet(x0=-3.55, x1=3.55, z0=0.60, z1=1.42, w=0.025):
    """A long rag runner: every weft is a strip torn from somebody's old dress."""
    bands = {0: "#c9b48a", 1: "#c9b48a", 3: "#1f1c1d", 6: "#4b6686", 7: "#4b6686", 8: "#4b6686", 11: "#1f1c1d", 13: "#c9b48a", 14: "#c9b48a", 30: "#1f1c1d", 31: "#b9812f", 32: "#1f1c1d"}
    n, ts = round((x1 - x0) / w), (0, 0, 0.18, 0.36, 0.52, 0.68, 0.84, 1, 1)
    ruck = lambda x, t: 0.052 * math.exp(-(((x - 1.72 - 0.16 * (t - 0.4)) / 0.055) ** 2)) * (0.25 + 0.75 * t) + 0.02 * math.exp(-(((x - 1.90 - 0.10 * t) / 0.05) ** 2)) * t
    m, skirt = len(ts), lambda j: j in (0, len(ts) - 1)
    V, F, T = [], [], []
    for i in range(n + 1):
        x = x0 + i * w
        V += [(x, FLOOR + (0.0 if skirt(j) else 0.009 + ruck(x, t) + 0.003 * abs(noise(x, t, 7, 2))), z0 + (z1 - z0) * t + 0.008 * noise(x, 3, 0, 0.9)) for j, t in enumerate(ts)]
    trodden = [0.6 if skirt(j) else 1 + 0.35 * math.exp(-(((t - 0.5) / 0.22) ** 2)) for j, t in enumerate(ts)]
    for i in range(n):
        c = shade(bands.get(i % 41) or R.choice(("#7a1f22", "#6b1a20", "#8a2a28", "#5e171d", "#7f2420", "#742026")), 0.12)
        for j in range(m - 1):
            F.append((i * m + j, i * m + j + 1, i * m + m + j + 1, i * m + m + j))
            T.append([tuple(q * trodden[k] for q in c) for k in (j, j + 1, j + 1, j)])
    M.mesh(V, F, "cloth", grain="x")
    M._part.tints[-len(F):] = T
    for x, s in ((x0, -1), (x1, 1)):  # the warp, knotted
        M.mesh([(x, FLOOR, z0), (x, FLOOR, z1), (x, FLOOR + 0.009, z1), (x, FLOOR + 0.009, z0)][::-s], [(0, 1, 2, 3)], "cloth", tint="#5e171d")
        for i in range(21):
            z, a, L = z0 + (z1 - z0) * (i + 0.5) / 21, R.uniform(-0.5, 0.5), R.uniform(0.06, 0.09)
            M.tube([(x - s * 0.004, FLOOR + 0.007, z), (x + s * L * 0.35, FLOOR + 0.007, z + a * 0.02), (x + s * L, FLOOR + 0.003, z + a * 0.05)], [0.0035, 0.0065, 0.003], "cloth", seg=5, tint=shade("#b7a47e", 0.15))


carpet()


# ------------------------------------------------------------ the guard

NAVY_CLOTH = "#34487a"


def chair(tint="#a87545"):
    """A Swedish stick-back chair, much sat on."""
    bar = lambda pts, r, **k: M.tube(pts, r, "pine", tint=shade(tint, 0.08), **{"seg": 8, **k})
    M.box((0.43, 0.034, 0.40), (0, 0.433, 0.0), "pine", tint=tint, bevel=0.012, seg=2, grain="z")
    feet = {(sx, sz): ((sx * 0.145, 0.42, sz * 0.135), (sx * 0.205, 0.0, sz * 0.195)) for sx in (-1, 1) for sz in (-1, 1)}
    for a, b in feet.values():
        bar([a, mix(a, b, 0.4), mix(a, b, 0.75), b], [0.012, 0.020, 0.015, 0.011])
    half = lambda sx, sz, t: mix(*feet[sx, sz], t)
    for sx in (-1, 1):
        bar([half(sx, -1, 0.55), half(sx, 1, 0.55)], 0.009)
    bar([mix(half(-1, -1, 0.55), half(-1, 1, 0.55), 0.5), mix(half(1, -1, 0.55), half(1, 1, 0.55), 0.5)], 0.009)
    bow = [(-0.175, 0.44, -0.165), (-0.195, 0.64, -0.205), (-0.170, 0.83, -0.240), (-0.09, 0.935, -0.262), (0, 0.960, -0.268)]
    bow = bow + [(-x, y, z) for x, y, z in bow[-2::-1]]
    bar(bow, 0.0135, smooth_path=4)
    for x, y in ((-0.125, 0.895), (-0.076, 0.942), (-0.026, 0.955), (0.026, 0.955), (0.076, 0.942), (0.125, 0.895)):
        bar([(x * 0.86, 0.445, -0.165), (x, y, -0.158 - 0.115 * (y - 0.445) / 0.5)], 0.0065, seg=6)


def face_disc(d, r, mat, tint, rim=None, up=0.0015):
    """A small round thing painted on a wooden head of radius HEAD, in direction d."""
    d = Vector(d).normalized()
    with aim(d * HEAD, d * (HEAD + 1), (0, 1, 0.01)):
        sag = r * r / (2 * HEAD)
        M.lathe([(r, up * 0.2 - sag), (r * 0.55, up - sag * 0.3), (0, up)], (0, 0, 0), mat, seg=14, tint=[tint_of(rim or tint), tint_of(tint), tint_of(tint)])


HEAD = 0.118
MOUSE = Vector((-1.365, FLOOR + 0.03, -0.10))


def guard():
    """The night watch. He was awake, he says."""
    gx, gz = -1.00, -0.56
    skin_c, hair = "#fff3e8", "#d8d0be"
    with M.at((gx, FLOOR, gz), (0, -13, 0)):
        M.anchor("guard", (0, 0.72, 0.05), size=[0.62, 1.2, 0.72])
        chair()
        # one turned body: trousers, belt, jacket, collar
        prof = [(0.0, 0.452), (0.120, 0.452), (0.142, 0.475), (0.140, 0.540), (0.143, 0.541), (0.146, 0.572), (0.144, 0.573), (0.152, 0.640), (0.143, 0.735), (0.110, 0.800), (0.062, 0.826),
                (0.066, 0.827), (0.062, 0.850), (0.046, 0.853)]
        dark, belt, coat, linen = "#333c55", "#121216", NAVY_CLOTH, "#e9e4d6"
        M.lathe(prof, (0, 0, 0), "white_gloss", seg=36, tint=[dark] * 4 + [belt] * 2 + [coat] * 5 + [linen] * 3)
        M.box((0.034, 0.026, 0.006), (0, 0.556, 0.147), "brass", bevel=0.003)
        for y, r in ((0.615, 0.151), (0.665, 0.150), (0.715, 0.145), (0.760, 0.129)):
            M.ball(0.0085, (0.018, y, r - 0.001), "brass", seg=10, rings=6, squash=0.8)
        # legs that do not reach the floor
        for sx in (-1, 1):
            knee, foot = (sx * 0.085, 0.462, 0.265), (sx * 0.075 + (0.02 if sx < 0 else 0), 0.205, 0.285 + 0.025 * sx)
            M.tube([(sx * 0.065, 0.485, 0.05), mix((sx * 0.065, 0.485, 0.05), knee, 0.9), knee, mix(knee, foot, 0.12), foot], [0.050, 0.046, 0.044, 0.042, 0.032], "white_gloss", seg=14, tint=dark, smooth_path=2)
            with M.at((foot[0], foot[1] - 0.02, foot[2] + 0.03), (10, sx * 9, 0)):
                M.cushion((0.072, 0.058, 0.135), (0, 0, 0), "black_gloss", puff=0.75, div=8)
        # one hand keeps the torch, the other let go of the coffee
        arms = (((-0.128, 0.770, 0.01), (-0.212, 0.632, 0.045), (-0.112, 0.560, 0.165)), ((0.128, 0.770, 0.0), (0.212, 0.600, -0.005), (0.232, 0.420, 0.045)))
        for a, b, c in arms:
            M.tube([a, b, mix(b, c, 0.80)], [0.040, 0.034, 0.029], "white_gloss", seg=12, tint=coat, smooth_path=4)
            with aim(mix(b, c, 0.72), c):
                M.cyl(0.0325, 0.012, (0, 0, 0), "brass", seg=14)
            M.ball(0.033, c, "white_gloss", seg=16, rings=10, tint="#edc090")  # gloss: the grain is too coarse for a hand
            M.ball(0.043, a, "white_gloss", seg=14, rings=8, tint=coat)
        # his torch, still on
        t0, t1 = Vector((-0.088, 0.578, 0.120)), Vector((-0.142, 0.475, 0.212))
        with aim(t0, t1):
            M.lathe([(0, -0.02), (0.015, -0.02), (0.017, -0.012), (0.017, 0.10), (0.018, 0.105), (0.028, 0.135), (0.028, 0.160), (0.025, 0.160), (0.024, 0.150)], (0, 0, 0), "tin", seg=18)
            M.cyl(0.024, 0.002, (0, 0.151, 0), "bulb", seg=16)
            M.box((0.010, 0.022, 0.006), (0, 0.06, 0.019), "red_gloss", bevel=0.002)
            lens = M._m() @ Vector((0, 0.175, 0))
        # the coffee
        with M.at((0.30, 0, 0.13)):
            blot("#1c110b", 0.105, 3)
            mug((0.05, 0.036, -0.03), (90, 0, 62), "#d9d3c2")
        # his head hangs in the browser; here it is upright
        with M.part("guard_head", origin=(0, 0.842, 0.0)):
            with M.at((0, 0.842, 0), (9, 0, 0) if LOOKING else (0, 0, 0)), M.at((0, 0.112, 0.006), (0, 0, 6)):
                M.cyl(0.040, 0.05, (0, -0.110, -0.004), "skin", seg=16, tint=skin_c, caps=False)
                M.ball(HEAD, (0, 0, 0), "skin", seg=34, rings=22, tint=skin_c)
                for sx in (-1, 1):
                    M.ball(0.021, (sx * 0.117, -0.004, -0.008), "skin", seg=10, rings=7, tint=skin_c)
                    face_disc((sx * 0.50, -0.20, 0.84), 0.027, "white_gloss", "#e58a66", "#eab37e")
                    on = lambda x, y, k=1.008: Vector((x, y, math.sqrt(max(0, HEAD ** 2 - x * x - y * y)))) * k
                    M.tube([on(sx * 0.045 + (i - 2) * 0.0085, 0.018 - 0.006 * (1 - ((i - 2) / 2) ** 2)) for i in range(5)], 0.0032, "black_gloss", seg=5)  # shut
                    M.tube([on(sx * 0.045 + (i - 1.5) * 0.013 * sx, 0.049 - 0.004 * i) for i in range(4)], [0.004, 0.006, 0.006, 0.003], "white_gloss", seg=6, tint=hair)
                    M.tube([on(sx * 0.004, -0.032, 1.03), on(sx * 0.020, -0.036, 1.07), on(sx * 0.040, -0.043, 1.08), on(sx * 0.060, -0.040, 1.06), on(sx * 0.071, -0.027, 1.05)],
                           [0.010, 0.0155, 0.0145, 0.008, 0.002], "white_gloss", seg=9, tint=hair, smooth_path=3)
                M.ball(0.018, on(0, -0.012, 1.05), "white_gloss", seg=14, rings=9, tint="#e58a66")
                # the cap, sliding forward
                with M.at((0, 0.062, -0.002), (3, 0, -4)):
                    M.lathe([(0.100, 0.0), (0.106, 0.002), (0.106, 0.034), (0.108, 0.036), (0.134, 0.058), (0.138, 0.066), (0.130, 0.075), (0, 0.082)], (0, 0, 0), "white_gloss", seg=30,
                            tint=["#1a1d2c"] * 3 + [NAVY_CLOTH] * 5)
                    M.lathe([(0.1072, 0.004), (0.1085, 0.007), (0.1072, 0.010)], (0, 0, 0), "brass", seg=30)
                    M.sheet(lambda s, t: ((0.106 + 0.050 * t * math.sin(math.pi * s) ** 0.6) * math.sin((s - 0.5) * 2.1), 0.005 - 0.014 * t * math.sin(math.pi * s) ** 0.6, (0.104 + 0.050 * t * math.sin(math.pi * s) ** 0.6) * math.cos((s - 0.5) * 2.1)),
                            12, 3, "black_gloss", two_sided=True, thick=0.004)
                    with M.at((0, 0.022, 0.1065)):
                        cubes([(0, 0), (-0.008, 0.008), (0.008, 0.008), (0, 0.008), (0, -0.008)], 0.008, 0.004, "brass")


    M.light("aux", lens, watts=26, radius=0.012, kind="SPOT", look=MOUSE, angle=40)  # caught, but by nobody


def mug(at, rot=(0, 0, 0), tint="#d9d3c2", band=None, full=None):
    with M.at(at, rot):
        t = [tint] * 3 + [band or tint] * 2 + [tint] * 5
        M.lathe([(0, 0), (0.030, 0), (0.0355, 0.006), (0.036, 0.028), (0.036, 0.055), (0.0355, 0.056), (0.037, 0.090), (0.033, 0.089), (0.031, 0.012), (0, 0.010)], (0, 0, 0), "white_gloss", seg=20, tint=t)
        M.tube([(0.034, 0.072, 0), (0.054, 0.070, 0), (0.059, 0.046, 0), (0.050, 0.024, 0), (0.034, 0.020, 0)], 0.0052, "white_gloss", seg=7, tint=tint, smooth_path=3)
        if full:
            M.cyl(0.032, 0.001, (0, 0.072, 0), "white_gloss", seg=18, tint=full)


def blot(tint, r, seed, mat="still", y=0.0025):
    """Something spilt: a flat, uneven pool on the floor."""
    n = 26
    rim = [(math.cos(a) * r * k, y, math.sin(a) * r * k) for a in [math.tau * i / n for i in range(n)] for k in [1 + 0.55 * noise(math.cos(a), math.sin(a), seed, 1.6)]]
    M.mesh([(0, y + 0.001, 0)] + rim, [(0, 1 + (i + 1) % n, 1 + i) for i in range(n)], mat, tint=tint, smooth=True)


guard()
with M.at((-1.02, FLOOR + 0.004, 0.16), (0, 21, 0)):  # the evening paper, finished with
    card("paper", 0.27, (0, 0.004, 0), (-90, 0, 0), bow=0.03)
    M.box((0.272, 0.006, 0.204), (0.006, -0.001, -0.004), "plaster", tint="#b8b1a0", bevel=0.001, rot=(0, 3, 0))


# ------------------------------------------------------------ the mouse


def mouse():
    """Who takes the pixels home."""
    x, z, yaw = MOUSE.x, MOUSE.z, -122
    with M.part("mouse", origin=(x, FLOOR, z)), M.at((x, FLOOR, z), (0, yaw, 0)):
        body = "#8b8178"
        with M.at((0, 0.036, 0), (90, 0, 0)):
            M.lathe([(0, -0.062), (0.020, -0.058), (0.034, -0.040), (0.037, -0.014), (0.032, 0.016), (0.022, 0.044), (0.010, 0.064), (0, 0.068)], (0, 0, 0), "white_gloss", seg=20, tint=body)
        M.ball(0.0065, (0, 0.036, 0.069), "white_gloss", seg=10, rings=6, tint="#d98a80")
        for sx in (-1, 1):
            with M.at((sx * 0.021, 0.071, 0.014), (-18, sx * 24, sx * -14)):
                M.lathe([(0, -0.003), (0.019, -0.003), (0.020, 0.0), (0.017, 0.003), (0, 0.001)], (0, 0, 0), "white_gloss", seg=14, rot=(90, 0, 0), tint=[body, body, body, "#d9a096", "#d9a096"])
            M.ball(0.0048, (sx * 0.0165, 0.050, 0.040), "black_gloss", seg=8, rings=6)
            for sz in (-0.028, 0.028):
                M.ball(0.010, (sx * 0.018, 0.007, sz), "white_gloss", seg=8, rings=5, squash=0.7, tint=body)
        M.tube([(0, 0.030, -0.060), (0.012, 0.014, -0.085), (0.040, 0.006, -0.100), (0.060, 0.006, -0.080), (0.078, 0.010, -0.090)], [0.0042, 0.0036, 0.003, 0.0024, 0.0012], "white_gloss", seg=6, tint="#c98f84", smooth_path=4)
        # on a string: one pixel
        M.tube([(0, 0.052, -0.020), (-0.030, 0.050, -0.070), (-0.052, 0.022, -0.128)], 0.0013, "cloth", seg=4, tint="#cbbd98", smooth_path=3)
        with M.at((-0.055, 0.021, -0.150), (0, 17, 0)):
            M.box((0.042, 0.042, 0.042), (0, 0, 0), "glow_pink", bevel=0.003)
    c = Vector((x, FLOOR, z)) + Euler((0, math.radians(yaw), 0)).to_matrix() @ Vector((-0.055, 0.05, -0.150))
    M.light("lamp", c, watts=1.1, color=ACCENT["pink"], radius=0.03)


def mouse_door():
    """A front door, on the chimney's warm side of life."""
    with M.at((MOUSE_X, FLOOR, CHIM[2])):
        M.anchor("mouse_door", (0, 0.06, 0.02))
        d, w, h = 0.15, 0.15, 0.17
        walls = [(-w / 2, 0), (w / 2, 0), (w / 2, h), (-w / 2, h)]
        for (a, b), (p, q), t in zip(walls, walls[1:] + walls[:1], ("#6b4a33", "#a8763e", "#7d5a35", "#a8763e")):
            M.mesh([(a, b + 0.002, 0), (p, q + 0.002, 0), (p, q + 0.002, -d), (a, b + 0.002, -d)], [(0, 1, 2, 3)], "white_gloss", tint=t)
        M.quad((w, h), (0, h / 2, -d), "side_orange")
        for i in range(5):  # striped wallpaper
            M.quad((0.010, h), (-0.06 + i * 0.03, h / 2, -d + 0.001), "white_gloss", tint="#a8542e")
        # it has a machine of its own
        with M.at((0.022, 0, -0.085), (0, -14, 0)):
            M.box((0.040, 0.085, 0.034), (0, 0.0425, 0), "white_gloss", tint=NAVY, bevel=0.003)
            M.quad((0.034, 0.013), (0, 0.074, 0.0176), "glow_pink")
            M.quad((0.030, 0.020), (0, 0.052, 0.0176), "glow_blue")
        M.light("aux", (-0.015, 0.11, -0.06), watts=0.7, radius=0.02)
        plank = lambda size, at, tint="#4f6b52", **k: M.box(size, at, "white_wood", tint=tint, bevel=0.002, **k)
        for sx in (-1, 1):
            plank((0.020, 0.150, 0.022), (sx * 0.064, 0.075, 0.008), "#c9bfa6", rot=(0, 0, sx * 1.2))
        plank((0.168, 0.022, 0.026), (0, 0.158, 0.010), "#c9bfa6", rot=(0, 0, -1.5))
        with M.at((-0.055, 0.004, 0.018), (0, -112, 0)):
            for i in range(3):
                plank((0.033, 0.138, 0.008), (0.018 + i * 0.035, 0.070, 0))
            for y in (0.03, 0.11):
                plank((0.10, 0.013, 0.006), (0.053, y, -0.006))
            M.ball(0.006, (0.094, 0.066, 0.009), "brass", seg=8, rings=6)
        M.ball(0.008, (0.0, 0.180, 0.030), "bulb", seg=10, rings=7)
        M.tube([(0, 0.172, 0.0), (0, 0.194, 0.016), (0, 0.189, 0.030)], 0.0022, "brass", seg=6)
        M.box((0.105, 0.005, 0.060), (0.006, 0.004, 0.060), "cloth", tint="#8a5a35", rot=(0, 4, 0), bevel=0.001)
        M.light("aux", (0, 0.172, 0.050), watts=0.5, radius=0.01)


mouse()
mouse_door()


# ------------------------------------------------------------ on the left


def lectern(x, z, yaw):
    """The guest book."""
    with M.at((x, FLOOR, z), (0, yaw, 0)):
        for a in (0, 120, 240):
            with M.at((0, 0, 0), (0, a + 180, 0)):
                M.tube([(0, 0.14, 0.02), (0, 0.085, 0.11), (0, 0.030, 0.19), (0, 0.022, 0.235)], [0.024, 0.026, 0.019, 0.024], "walnut", seg=8, smooth_path=3)
        M.lathe([(0.045, 0.09), (0.050, 0.12), (0.038, 0.17), (0.026, 0.19), (0.030, 0.22), (0.046, 0.30), (0.043, 0.40), (0.026, 0.52), (0.022, 0.70), (0.026, 0.80), (0.036, 0.815), (0.026, 0.83), (0.030, 0.90), (0.060, 0.94)],
                (0, 0, 0), "walnut", seg=22, tint=1.15)
        with M.at((0, 0.985, 0.01), (25, 0, 0)):
            M.box((0.50, 0.024, 0.36), (0, 0, 0), "walnut", bevel=0.006, grain="x", tint=1.1)
            M.box((0.50, 0.034, 0.018), (0, 0.020, 0.172), "walnut", bevel=0.005, tint=1.1)
            # the book lies open, its pages rising from the back
            with M.at((0.0, 0.013, 0.005), (0, -2, 0)):
                M.box((0.43, 0.007, 0.292), (0, 0.0035, 0), "red_gloss", tint=0.55, bevel=0.002)
                rise = lambda s: 0.010 + 0.024 * (abs(2 * s - 1) ** 0.5) * (1.15 - 0.62 * abs(2 * s - 1))
                u = lambda name, s, t: ((PRINTS[name][0] + s * PRINTS[name][2]) / 1024, 1 - (PRINTS[name][1] + (1 - t) * PRINTS[name][3]) / 1024)
                M.sheet(lambda s, t: ((s - 0.5) * 0.412, rise(s), (0.5 - t) * 0.274), 20, 1, "prints", uv=lambda s, t: u("book", s, t))
                for t in (0, 1):
                    M.mesh([(p, y, (0.5 - t) * 0.274) for i in range(21) for p in [(i / 20 - 0.5) * 0.412] for y in (0.007, rise(i / 20))],
                           [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1)[:: 1 if t == 0 else -1] for i in range(20)], "plaster", tint="#c9bd9e")
                M.tube([(0.004, 0.013, -0.13), (0.004, 0.012, 0.0), (0.006, 0.013, 0.14), (0.012, -0.022, 0.166), (0.013, -0.048, 0.170)], 0.0028, "cloth", seg=5, tint="#8a1f24", smooth_path=3)
            M.tube([(0.10, 0.044, 0.05), (0.185, 0.046, -0.02)], [0.0025, 0.0045], "blue_gloss", seg=8)  # the pen, on its cord
            M.tube([(0.185, 0.046, -0.02), (0.225, 0.03, -0.03), (0.262, -0.05, -0.02), (0.250, -0.13, 0.02), (0.215, -0.015, 0.10)], 0.0014, "cloth", seg=4, tint="#cbbd98", smooth_path=4)
            # a small brass lamp bends over it
            M.tube([(-0.20, 0.01, -0.165), (-0.20, 0.15, -0.20), (-0.15, 0.235, -0.15), (-0.09, 0.235, -0.075)], 0.0052, "brass", seg=8, smooth_path=4)
            with M.at((-0.082, 0.232, -0.066), (38, 0, 32)):
                M.lathe([(0.052, -0.040), (0.050, -0.030), (0.030, 0.004), (0.012, 0.016), (0, 0.018)], (0, 0, 0), "brass", seg=20)
                M.lathe([(0, 0.0), (0.028, 0.0), (0.049, -0.039)], (0, 0, 0), "bulb", seg=20)
                M.light("aux", (0, -0.05, 0), watts=8, radius=0.03, kind="SPOT", look=(0, -1, 0), angle=140)
        with M.at((0.0, 0.80, 0.062), (-6, 0, 2)):
            card("open", 0.27, (0, 0, 0.004))
            M.box((0.276, 0.116, 0.006), (0, 0, 0), "walnut", bevel=0.002)


lectern(-3.36, -0.10, 14)


def monitor(w, h, d, at, yaw, tint, roll=0.0, live=None):
    """A heavy old screen. live(w, h): what still glows on it."""
    k = shade(tint, 0.05)
    case = lambda size, p, **o: M.box(size, p, "white_gloss", tint=k, **{"bevel": 0.007, **o})
    with M.at(at, (0, yaw, roll)):
        b, lip = 0.045, 0.065
        case((w, b, 0.05), (0, h - b / 2, 0)), case((w, lip, 0.05), (0, lip / 2, 0))
        for sx in (-1, 1):
            case((b, h - b - lip + 0.01, 0.05), (sx * (w - b) / 2, (h - b + lip) / 2, 0), skip="tb")
        f = [(-w / 2 + 0.01, 0.01, -0.02), (w / 2 - 0.01, 0.01, -0.02), (w / 2 - 0.01, h - 0.01, -0.02), (-w / 2 + 0.01, h - 0.01, -0.02)]
        m = [(x * 0.94, (y - h / 2) * 0.94 + h / 2 - 0.004, -d * 0.42) for x, y, _ in f]
        e = [(x * 0.62, (y - h / 2) * 0.62 + h * 0.42, -d) for x, y, _ in f]
        q = [(i + 4 * r, i + 4 * r + 4, (i + 1) % 4 + 4 * r + 4, (i + 1) % 4 + 4 * r) for r in (0, 1) for i in range(4)] + [(11, 10, 9, 8)]
        M.mesh(f + m + e, q, "white_gloss", tint=tuple(c * 0.8 for c in k))
        for i in range(7):  # it had to breathe
            M.box((w * 0.62, 0.003, 0.010), (0, h * 0.92 - 0.0009 * i, -d * (0.10 + 0.045 * i)), "white_gloss", tint="#14110e", bevel=0)
        gw, gh = w - 2 * b, h - b - lip
        with M.at((0, lip + gh / 2, 0.004)):
            M.sheet(lambda s, t: ((s - 0.5) * gw, (t - 0.5) * gh, 0.013 * (1 - (2 * s - 1) ** 2) * (1 - (2 * t - 1) ** 2)), 6, 5, "still")
            if live:
                live(gw, gh)
        for i in range(3):
            M.cyl(0.006, 0.010, (w / 2 - 0.05 - i * 0.022, lip * 0.45, 0.027), "white_gloss", seg=10, rot=(90, 0, 0), tint=tuple(c * 0.55 for c in k))
        M.quad((0.006, 0.006), (-w / 2 + 0.05, lip * 0.45, 0.0256), "glow_green" if live else "white_gloss", tint=None if live else "#0c1410")


# The old front page's round one, asleep (lib/hugo/sprite.ts, its lids down).
DOT = ["......bbbb......", "....bhhbbbbb....", "...bhbbbbbbbb...", "..bhbbbbbbbbbb..", ".bbbbbbbbbbbbbb.", ".bbbbssbbssbbss.", ".bbbbbbbbbbbbss.", ".bbbbbbssbbbbss.",
       ".bbbbbbbbbbbsss.", "..bbbbbbbbbbss..", "..sbbbbbbbbbbs..", "...ssssssssss..."]


def dot_asleep(w, h):
    s = h / 19
    with M.part("dot", origin=(0, 0, 0.02)):
        for ch, m in (("b", "glow_tomato"), ("s", "side_tomato"), ("h", "phosphor_dim")):
            cubes([((c - 7.5) * s - s, (4.5 - r) * s) for r, row in enumerate(DOT) for c in range(16) if row[c] == ch], s, 0.003, m, z=0.012, gap=0.03)
    with M.part("dot_z", origin=(6 * s, 5 * s, 0.02)):
        for x, y, k in ((6.4, 5.0, 0.62), (8.6, 7.6, 0.85)):  # z, z
            cubes([((x + c * k) * s, (y - r * k) * s) for r, row in enumerate(("####", "..#.", ".#..", "####")) for c in range(4) if row[c] == "#"], s * k, 0.003, "phosphor_dim", z=0.012, gap=0.03)
    M.light("lamp", (0, 0, 0.05), watts=4, color=ACCENT["tomato"], kind="AREA", size=(w * 0.8, h * 0.8), look=(0, 0, 1))


def crate(w, h, d, at, yaw, mark=None, tint="#a07b52", lid=True, s=0.022):
    """Rough boards, a stencil, a rope or two."""
    with M.at(at, (0, yaw, 0)):
        n = max(2, round(h / 0.125))
        bh = h / n
        plank = lambda size, p, **k: M.box(size, p, "raw_timber", tint=shade(tint, 0.14), bevel=0.003, **k)
        for i in range(n):
            y = bh * (i + 0.5)
            for sz in (-1, 1):
                plank((w, bh - 0.008, 0.014), (R.uniform(-0.002, 0.002), y, sz * (d / 2 - 0.007)), rot=(0, 0, R.uniform(-0.4, 0.4)))
            for sx in (-1, 1):
                plank((0.014, bh - 0.008, d - 0.03), (sx * (w / 2 - 0.007), y, 0))
        for sx in (-1, 1):
            for sz in (-1, 1):
                plank((0.045, h, 0.012), (sx * (w / 2 - 0.022), h / 2, sz * (d / 2 + 0.006)))
                for i in range(n):
                    M.ball(0.0035, (sx * (w / 2 - 0.022), bh * (i + 0.5) + 0.02 * (i % 2 - 0.5), sz * (d / 2 + 0.012)), "iron", seg=6, rings=4)
        if lid:
            M.boards("xz", -w / 2 - 0.008, w / 2 + 0.008, -d / 2 - 0.012, d / 2 + 0.012, h + 0.015, "raw_timber", width=0.12, thick=0.015, gap=0.006, run="u", tint=tint, vary=0.14)
        if mark:
            for i, ch in enumerate(mark):
                rows = [[bool(b >> (2 - c) & 1) for c in range(3)] for b in LETTERS[ch]]
                paint(rows, s, lambda a, b, e, i=i: (a + (i - (len(mark) - 1) / 2) * 4 * s, b + h - bh * 0.5, d / 2 + e), "#1a1512", worn=0.0)


def straw(n, w, d, at):
    inside = lambda c, room: min(max(c, -room), room)
    for _ in range(n):
        p = Vector((R.uniform(-w, w) / 2, 0, R.uniform(-d, d) / 2))
        a, L = R.uniform(0, math.tau), R.uniform(0.05, 0.12)
        q = p + Vector((math.cos(a) * L, R.uniform(0.01, 0.05), math.sin(a) * L))
        q.x, q.z = inside(q.x, w / 2 + 0.01), inside(q.z, d / 2 + 0.01)  # not through the planks
        M.tube([Vector(at) + p, Vector(at) + (p + q) / 2 + Vector((0, 0.018, 0)), Vector(at) + q], 0.0022, "raw_timber", seg=3, caps=False, tint=shade("#d9b661", 0.2))


# old screens, in the corner by the stair's foot
monitor(0.52, 0.44, 0.44, (-4.20, FLOOR, 0.78), 34, "#a79b86")
monitor(0.46, 0.39, 0.40, (-4.22, FLOOR + 0.442, 0.80), 22, "#8d897f", roll=0.6)
monitor(0.42, 0.37, 0.36, (-4.19, FLOOR + 0.834, 0.79), 41, "#b3a68c", roll=-0.8, live=dot_asleep)
M.tube([(-4.40, FLOOR + 0.95, 0.60), (-4.50, FLOOR + 0.70, 0.66), (-4.47, FLOOR + 0.25, 0.72), (-4.36, FLOOR + 0.008, 1.02), (-4.02, FLOOR + 0.008, 1.16), (-3.86, FLOOR + 0.008, 1.02)], 0.0055, "black_gloss", seg=6, smooth_path=6)
with M.at((-3.86, FLOOR + 0.012, 1.02), (0, 30, 0)):  # and its plug, not in anything
    M.box((0.036, 0.022, 0.030), (0, 0, 0), "black_gloss", bevel=0.005)
    for sx in (-1, 1):
        M.cyl(0.0025, 0.02, (sx * 0.009, 0, -0.025), "tin", seg=6, rot=(90, 0, 0))

# what is packed, and what is not yet
crate(0.60, 0.40, 0.42, (-4.22, FLOOR, 1.80), 8, "2026")
crate(0.44, 0.26, 0.32, (-4.25, FLOOR + 0.417, 1.79), -9, "2026", tint="#8d6a45", lid=False, s=0.018)
straw(60, 0.38, 0.26, (-4.25, FLOOR + 0.635, 1.79))
for i, (c, a) in enumerate((("#b1503f", -12), ("#2b8ea6", 6), ("#8fa82a", 17))):  # game cartridges
    with M.at((-4.36 + i * 0.075, FLOOR + 0.655, 1.80 - i * 0.03), (a, 24 - 9 * i, 7 * i - 6)):
        M.box((0.105, 0.115, 0.020), (0, 0.03, 0), "white_gloss", tint="#2a2c33", bevel=0.004)
        M.quad((0.080, 0.060), (0, 0.045, 0.0106), "white_gloss", tint=c)
        M.quad((0.060, 0.010), (0, 0.058, 0.0110), "white_gloss", tint="#e8e2cf")


def lost_and_found(x, z, yaw):
    crate(0.50, 0.23, 0.32, (x, FLOOR, z), yaw, tint="#7c6a52", lid=False)
    with M.at((x, FLOOR, z), (0, yaw, 0)):
        card("lost", 0.20, (0.0, 0.125, 0.176), (0, 0, -1.5))
        M.box((0.46, 0.01, 0.28), (0, 0.10, 0), "cloth", tint="#3b3430", bevel=0)
        # a wooden sword, from a very small knight
        with M.at((-0.13, 0.12, 0.0), (-12, 24, 27)):
            M.box((0.040, 0.36, 0.012), (0, 0.23, 0), "raw_timber", bevel=0.004, tint="#d8b684")
            M.mesh([(-0.02, 0.41, 0.006), (0.02, 0.41, 0.006), (0, 0.455, 0), (-0.02, 0.41, -0.006), (0.02, 0.41, -0.006)], [(0, 1, 2), (4, 3, 2), (3, 0, 2), (1, 4, 2)], "raw_timber", tint="#d8b684")
            M.box((0.13, 0.024, 0.022), (0, 0.045, 0), "walnut", bevel=0.005)
            M.cyl(0.011, 0.09, (0, -0.005, 0), "cloth", seg=10, tint="#7a1f22")
        # one sandal, one ball, one umbrella
        with M.at((0.060, 0.185, 0.092), (62, -24, 12)):
            n, sole = 18, []
            for i in range(n):
                t = math.tau * i / n
                z = 0.088 * math.cos(t)
                sole.append(((0.029 + 0.0075 * math.cos(t) - 0.0065 * math.cos(2 * t)) * math.sin(t), z))
            for y, d, c, k in ((0.0, 0.010, "#7a4a2c", 1.0), (0.010, 0.006, "#d8b27a", 0.95)):
                V = [(x * k, y + e, z * k) for e in (0, d) for x, z in sole]
                M.mesh(V, [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)][::-1], "white_gloss", tint=c)
            for z, lift, half in ((0.040, 0.034, 0.033), (-0.034, 0.040, 0.027)):      # two straps, and a buckle on the one behind
                strap = lambda s, t, z=z, lift=lift, half=half: (math.cos(math.pi * s) * half, 0.014 + math.sin(math.pi * s) * lift, z + (t - 0.5) * 0.020)
                M.sheet(strap, 9, 1, "white_gloss", tint="#3f86b0", two_sided=True, thick=0.003)
            M.box((0.014, 0.012, 0.003), (-0.026, 0.040, -0.034), "brass", rot=(0, 90, 34), bevel=0.001)
        M.ball(0.062, (0.165, 0.175, -0.05), "white_gloss", seg=22, rings=14, tint="#3a7f94", rot=(20, 0, 40))
        M.tube([(0.02, 0.10, -0.09), (-0.03, 0.42, -0.13)], [0.006, 0.022], "cloth", seg=9, tint="#27424a")
        M.tube([(-0.03, 0.42, -0.13), (-0.036, 0.47, -0.136), (-0.045, 0.51, -0.137), (-0.066, 0.525, -0.134), (-0.082, 0.507, -0.131), (-0.080, 0.485, -0.130)], 0.0085, "walnut", seg=8, smooth_path=3, tint=1.4)


lost_and_found(-2.62, 1.78, -14)

# the broom, off duty
with aim((-4.36, FLOOR + 0.02, 1.33), (-4.565, FLOOR + 1.42, 1.22), (1, 0, 0.3)) as L:
    M.cyl(0.0125, L - 0.18, (0, 0.18 + (L - 0.18) / 2, 0), "pine", seg=10, tint="#b98a58")
    M.box((0.26, 0.045, 0.055), (0, 0.175, 0), "pine", tint="#8a5a35", bevel=0.008)
    for i in range(46):
        x, z = R.uniform(-0.12, 0.12), R.uniform(-0.018, 0.018)
        M.tube([(x, 0.16, z), (x * 1.12 + R.uniform(-0.008, 0.008), 0.07, z * 1.4), (x * 1.28 + 0.03 + R.uniform(-0.01, 0.01), R.uniform(-0.01, 0.012), z * 1.8)], [0.0035, 0.004, 0.003], "raw_timber", seg=4, caps=False, tint=shade("#c69c4e", 0.25))



def lantern(x, y, z):
    """A stable lantern on a hook, for when the current goes."""
    M.tube([(X0 + 0.004, y + 0.36, z), (x - 0.03, y + 0.375, z), (x, y + 0.36, z), (x + 0.012, y + 0.335, z), (x, y + 0.318, z)], 0.0055, "iron", seg=6, smooth_path=3)
    with M.at((x, y, z), (0, 30, 0)):
        M.lathe([(0, 0), (0.066, 0), (0.070, 0.006), (0.070, 0.040), (0.058, 0.050), (0.034, 0.056), (0.034, 0.070), (0.046, 0.074), (0.046, 0.080), (0, 0.082)], (0, 0, 0), "iron", seg=20, tint=(0.9, 0.42, 0.32))
        with M.part("glass"):
            M.lathe([(0.040, 0.080), (0.050, 0.105), (0.050, 0.135), (0.036, 0.172), (0.034, 0.180)], (0, 0, 0), "glass", seg=16)
        M.lathe([(0.044, 0.178), (0.046, 0.186), (0.030, 0.206), (0.030, 0.222), (0.040, 0.226), (0.036, 0.238), (0, 0.244)], (0, 0, 0), "iron", seg=18, tint=(0.9, 0.42, 0.32))
        M.lathe([(0, 0.086), (0.008, 0.096), (0.011, 0.110), (0.006, 0.130), (0, 0.150)], (0, 0, 0), "bulb", seg=10)
        for sx in (-1, 1):
            M.tube([(sx * 0.062, 0.045, 0), (sx * 0.066, 0.12, 0), (sx * 0.058, 0.20, 0), (sx * 0.036, 0.226, 0)], 0.0042, "iron", seg=6, smooth_path=2)
            M.tube([(sx * 0.052, 0.085, -0.02 * sx), (0, 0.128, 0.053 * sx), (-sx * 0.052, 0.165, -0.02 * sx)], 0.0018, "iron", seg=4, smooth_path=4)
        M.tube([(-0.060, 0.19, 0), (-0.045, 0.27, 0), (0, 0.312, 0), (0.045, 0.27, 0), (0.060, 0.19, 0)], 0.0028, "iron", seg=5, smooth_path=4)
        M.light("aux", (0, 0.118, 0), watts=34, radius=0.025)


lantern(X0 + 0.15, -2.03, 1.62)

# the founder's portrait
framed("dot", 0.27, (X0 + 0.012, -1.98, 0.02), (0, 90, 1.2), "brass", b=0.030)
plate("dot_plate", (X0 + 0.004, -2.205, 0.02), (0, 90, 0), 0.17)


# ------------------------------------------------------------ on the right


def drape(X, Z, h, size, turn, cx, cz, n=40, seed=1):
    """A square of old linen thrown askew over a table, X by Z (half sizes) and h
    high: it lies on the top, falls in folds, and its corners hang down."""
    ca, sa = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    B = 0.04  # how round it goes over the edge
    over = []

    def f(i, j):
        u, v = (i / n - 0.5) * size, (j / n - 0.5) * size
        p, q = cx + u * ca - v * sa, cz + u * sa + v * ca
        tx, tz = min(X - B, max(B - X, p)), min(Z - B, max(B - Z, q))
        ex, ez = p - tx, q - tz
        d = math.hypot(ex, ez)
        over.append(d)
        top = h + 0.004 + 0.012 * abs(noise(p, q, seed, 5)) + 0.010 * abs(noise(u, 0, seed + 2, 13))
        top += 0.013 * ramp(0.12, 0.0, min(X - B - abs(p), Z - B - abs(q)))  # it is too stiff for the edge
        if d < 1e-6:
            return Vector((p, top, q))
        a = math.atan2(ez, ex)
        run = tx - tz + a * 0.30
        fold = 0.5 + 0.5 * math.sin(run * 25 + 5.0 * noise(run, 0, seed, 2.2))
        t = min(d / B, math.pi / 2)
        fall = max(0.0, d - B * math.pi / 2)
        out = (0.014 * ramp(0, 1, t) + B * math.sin(t)) / max(abs(math.cos(a)), abs(math.sin(a))) + fall * 0.05 + 0.080 * fold * ramp(0.0, 0.30, fall) * (0.5 + 0.8 * fall) + max(0.0, fall - h) * 0.7
        y = max(0.005 + 0.03 * fold * (fall > h), top - B * (1 - math.cos(t)) - fall * (0.985 - 0.05 * fold))
        return Vector((tx + math.cos(a) * out, y, tz + math.sin(a) * out))

    g = [[f(i, j) for i in range(n + 1)] for j in range(n + 1)]
    under = [[g[j][i] - ((g[min(j + 1, n)][i] - g[max(j - 1, 0)][i]).cross(g[j][min(i + 1, n)] - g[j][max(i - 1, 0)])).normalized() * 0.004 for i in range(n + 1)] for j in range(n + 1)]
    faces = [(j * (n + 1) + i, (j + 1) * (n + 1) + i, (j + 1) * (n + 1) + i + 1, j * (n + 1) + i + 1) for j in range(n) for i in range(n)]
    uvs = [[(i % (n + 1) / n * size / 0.35, i // (n + 1) / n * size / 0.35) for i in q] for q in faces]
    linen, red = tint_of("#a39a85"), tint_of("#8f2a26")
    # a woven border: whole threads, so whole faces
    tints = [red if i in (1, 2, n - 3, n - 2) or j in (1, 2, n - 3, n - 2) else linen for j in range(n) for i in range(n)]
    # its underside, where it hangs, folded along the same diagonals; then the hem
    N, at = (n + 1) ** 2, lambda j, i: j * (n + 1) + i
    for q, w, t in [e for e in zip(faces, uvs, tints) if max(over[i] for i in e[0]) > B]:
        faces.append((q[2] + N, q[1] + N, q[0] + N, q[3] + N))
        uvs.append((w[2], w[1], w[0], w[3]))
        tints.append(t)
    for p, q in [e for i in range(n) for e in ((at(0, i), at(0, i + 1)), (at(n, i + 1), at(n, i)), (at(i + 1, 0), at(i, 0)), (at(i, n), at(i + 1, n)))]:
        faces.append((p, q, q + N, p + N))
        uvs.append(((0, 0), (0.1, 0), (0.1, 0.02), (0, 0.02)))
        tints.append(linen)
    M.mesh([q for grid in (g, under) for row in grid for q in row], faces, "cloth", uvs=uvs, smooth=True)
    M._part.tints[-len(faces):] = [[t] * 4 for t in tints]


def cocktail(x, z, yaw):
    """The machine you sat at, two at a time. It was not fun enough."""
    X, Z, H = 0.43, 0.29, 0.70
    with M.at((x, FLOOR, z), (0, yaw, 0)):
        for sx in (-1, 1):
            for sz in (-1, 1):
                M.box((0.05, 0.42, 0.05), (sx * (X - 0.05), 0.21, sz * (Z - 0.05)), "white_gloss", tint=NAVY_DARK, bevel=0.004)
        M.box((2 * X - 0.06, 0.26, 2 * Z - 0.06), (0, 0.54, 0), "white_gloss", tint=NAVY, bevel=0.005)
        M.box((2 * X, 0.03, 2 * Z), (0, H - 0.015, 0), "walnut", bevel=0.008, seg=2, tint=1.2)
        M.box((2 * X - 0.10, 0.004, 2 * Z - 0.10), (0, H + 0.001, 0), "still", bevel=0.001)
        # still going, under there: two worms that nobody plays
        with M.at((-0.17, H + 0.004, 0), (-90, 0, 0)):
            s = 0.013
            for m, cells in (("side_green", ((0, 0), (1, 0), (2, 0), (3, 0), (3, 1), (3, 2), (4, 2), (5, 2))), ("side_orange", ((-7, -5), (-6, -5), (-5, -5), (-5, -6), (-5, -7))), ("side_pink", ((-5, 5), (6, -6), (-1, 6)))):
                cubes([(c * s, r * s) for c, r in cells], s, 0.001, m)
        # one player's end: a stick and a button
        with M.at((-X + 0.012, 0.56, 0), (0, -90, 0)):
            M.box((0.26, 0.10, 0.06), (0, 0, 0.02), "white_gloss", tint=DECK, bevel=0.005)
            M.cyl(0.006, 0.05, (-0.05, 0.07, 0.025), "white_gloss", seg=8, tint=INK)
            M.ball(0.021, (-0.05, 0.105, 0.025), "white_gloss", seg=14, rings=9, tint="#ff6e5e")
            M.box((0.035, 0.014, 0.03), (0.06, 0.055, 0.025), "glow_blue", bevel=0.003)
        with M.at((0, 0.545, Z - 0.0285)):
            cubes(spell("NOODLE", 0.016), 0.016, 0.006, "side_yellow")
        drape(X, Z, H, 1.06, 38, 0.46, 0.05)
        with M.at((-X + 0.10, H - 0.055, Z + 0.004), (0, 0, -9)):
            card("tag", 0.125, (0.045, -0.055, 0.004))
            M.tube([(0.0, 0.05, 0), (-0.006, 0.0, 0.006), (-0.012, -0.046, 0.006)], 0.0014, "cloth", seg=4, tint="#cbbd98")


cocktail(3.93, 1.28, -24)


def jar(x, z, r, h, colour, count, cap="tin"):
    """Pixels, put up in September."""
    y = 0.0
    with M.at((x, -2.02, z), (0, R.uniform(-30, 30), 0)):
        with M.part("glass"):
            M.lathe([(0, 0.002), (r * 0.94, 0.0), (r, 0.008), (r, h * 0.80), (r * 0.80, h * 0.92), (r * 0.78, h)], (0, 0, 0), "glass", seg=18)
        M.lathe([(r * 0.84, h - 0.004), (r * 0.86, h + 0.016), (r * 0.80, h + 0.022), (0, h + 0.022)], (0, 0, 0), cap, seg=18)
        s, V, F = 0.021, [], []
        for i in range(count):
            a, q = R.uniform(0, math.tau), math.sqrt(R.random()) * (r - s * 0.75)
            c = Vector((math.cos(a) * q, 0.012 + s / 2 + (i / count) * h * 0.62, math.sin(a) * q))
            m = Euler([R.uniform(0, 1.5) for _ in range(3)]).to_matrix()
            k = len(V)
            V += [c + m @ (Vector((sx, sy, sz)) * s / 2) for sz in (-1, 1) for sy in (-1, 1) for sx in (-1, 1)]
            F += [tuple(k + j for j in f) for f in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5))]
        M.mesh(V, F, "glow_" + colour)


# the shelf where the loose pixels are kept
SHELF_Z = (-0.42, 0.98)
M.box((0.17, 0.026, SHELF_Z[1] - SHELF_Z[0]), (X1 - 0.085, -2.034, sum(SHELF_Z) / 2), "old_timber", tint=OAK, bevel=0.004)
for z in (SHELF_Z[0] + 0.14, SHELF_Z[1] - 0.16):
    M.box((0.016, 0.20, 0.035), (X1 - 0.010, -2.146, z), "iron", bevel=0.003)
    M.tube([(X1 - 0.014, -2.225, z), (X1 - 0.075, -2.13, z), (X1 - 0.150, -2.050, z)], 0.0075, "iron", seg=6)
z = SHELF_Z[0] + 0.10
for i, (c, r, h, k) in enumerate((("pink", 0.052, 0.155, 20), ("blue", 0.046, 0.120, 13), ("yellow", 0.055, 0.170, 24), ("green", 0.042, 0.105, 9), ("tomato", 0.052, 0.150, 19), ("purple", 0.048, 0.135, 7), ("orange", 0.055, 0.165, 22), ("teal", 0.044, 0.115, 11))):
    jar(X1 - 0.088 + R.uniform(-0.012, 0.012), z, r, h, c, k, ("tin", "brass", "tin", "red_gloss")[i % 4])
    if c in ("blue", "yellow", "green", "purple", "teal"):  # the red ones have the brick already
        M.light("lamp", (X1 - 0.17, -2.02 + h * 0.5, z + 0.05), watts=2.4, color=ACCENT[c], radius=0.05)
    z += 0.165
card("jar", 0.17, (X1 - 0.172, -2.040, 0.28), (0, -90, 2.5))

# on the wall by the opening
card("poster", 0.44, (X1 - 0.006, -2.02, 1.55), (0, -90, -1.2), bow=0.03)
for dz, dy in ((-0.2, 0.3), (0.2, 0.3), (-0.2, -0.29)):
    M.ball(0.007, (X1 - 0.010, -2.02 + dy, 1.55 + dz), "brass", seg=8, rings=5)
card("plan", 0.215, (X1 - 0.006, -2.42, 0.60), (0, -90, 3), bow=0.018)
card("photo", 0.135, (X1 - 0.006, -2.40, 0.33), (0, -90, -5), bow=0.01)
tape((X1 - 0.008, -2.285, 0.60), (0, -90, 6))
tape((X1 - 0.008, -2.345, 0.33), (0, -90, -8), 0.04)



def somebody_was_here(x, z, yaw):
    """The best seat in the hall: a cushion, a game in the hand, and a bun."""
    with M.at((x, FLOOR, z), (0, yaw, 0)):
        M.cushion((0.48, 0.13, 0.42), (0, 0.066, 0), "cloth", puff=0.55, tint="#3f6f86", div=7)
        M.cushion((0.36, 0.10, 0.30), (0.02, 0.150, -0.03), "cloth", rot=(-7, 24, 3), puff=0.6, tint="#b98a34", div=6)
        with M.at((0.03, 0.205, 0.035), (24, -16, 4)):
            M.box((0.165, 0.022, 0.088), (0, 0, 0), "white_gloss", tint="#c9c2ae", bevel=0.007, seg=2)
            M.box((0.080, 0.003, 0.062), (0, 0.0115, 0), "white_gloss", tint="#15171f", bevel=0.001)
            with M.at((0, 0.0135, 0), (-90, 0, 0)):
                M.quad((0.068, 0.050), (0, 0, 0), "side_green")
                s = 0.0042
                cubes([(c * s, r * s) for c, r in ((-6, -4), (-5, -4), (-4, -4), (-3, -4), (-2, -4), (0, -4), (1, -4), (2, -4), (4, -4), (5, -4), (6, -4), (-3, -3), (-3, -2), (3, 0), (4, 0), (0, 2), (-5, 3))], s, 0.0008, "glow_green")
            M.box((0.024, 0.006, 0.008), (-0.061, 0.013, 0.004), "black_gloss", bevel=0.001)
            M.box((0.008, 0.006, 0.024), (-0.061, 0.013, 0.004), "black_gloss", bevel=0.001)
            for dx, dz, m in ((0.055, 0.012, "side_pink"), (0.068, -0.004, "side_blue")):
                M.cyl(0.0058, 0.006, (dx, 0.013, dz), m, seg=10)
            M.light("lamp", (0, 0.07, 0), watts=0.9, color=ACCENT["green"], radius=0.03)
    # fika
    with M.at((x + 0.36, FLOOR, z + 0.13)):
        M.lathe([(0, 0.004), (0.050, 0.004), (0.054, 0.0), (0.060, 0.005), (0.085, 0.013), (0.087, 0.016), (0.058, 0.010), (0, 0.009)], (0, 0, 0), "white_gloss", seg=28, tint=["#e8e2d2"] * 5 + ["#5f7ea8", "#e8e2d2", "#e8e2d2"])
        with M.at((0.004, 0.026, 0.0)):  # a cinnamon bun, one bite gone
            turns = [(math.cos(t) * r, 0.004 + 0.010 * (1 - r / 0.045), math.sin(t) * r) for i in range(30) for t, r in [(i / 29 * math.tau * 2.35, 0.006 + 0.036 * i / 29)]]
            M.tube(turns, [0.010] + [0.0145] * 28 + [0.008], "plaster", seg=7, tint="#b9722f")
            for _ in range(16):
                a, r = R.uniform(0, math.tau), R.uniform(0.0, 0.045)
                M.box((0.004, 0.004, 0.004), (math.cos(a) * r, 0.020 + 0.006 * (1 - r / 0.045), math.sin(a) * r), "white_gloss", rot=(R.uniform(0, 80), R.uniform(0, 80), 0), bevel=0)
        M.lathe([(0.026, 0.004), (0.031, 0.072), (0, 0.072)], (0.115, 0, -0.045), "white_gloss", seg=18, tint="#a3212c")
        with M.part("glass"):
            M.lathe([(0, 0.0), (0.028, 0.0), (0.0345, 0.105)], (0.115, 0, -0.045), "glass", seg=18)
    with M.at((x - 0.34, FLOOR + 0.004, z + 0.10), (0, -34, 0)):  # a comic, face down
        for sx in (-1, 1):
            with M.at((0, 0.040, 0), (0, 0, -19 * sx)):
                M.box((0.115, 0.004, 0.165), (sx * 0.0575, 0, 0), "white_gloss", tint=("#a8358c", "#2b8ea6")[sx > 0], bevel=0.001)
                M.box((0.111, 0.004, 0.160), (sx * 0.0565, -0.004, 0), "plaster", tint="#cfc6b0", bevel=0.001)
                M.quad((0.070, 0.040), (sx * 0.058, 0.0026, -0.03), "white_gloss", rot=(-90, 0, 0), tint="#e3b23a")


somebody_was_here(2.42, 1.66, -18)

# upside down, of course
crate(0.40, 0.34, 0.34, (4.34, FLOOR, 0.36), -22, tint="#94703f")
with M.at((4.34, FLOOR, 0.36), (0, -22, 0)):
    card("way_up", 0.21, (0.0, 0.17, 0.1775), (0, 0, 180))
    # a keyboard and a lamp nobody has a socket for
    with M.at((0.0, 0.358, 0.02), (0, 38, 0)):
        M.box((0.36, 0.022, 0.13), (0, 0.011, 0), "white_gloss", tint="#a79b86", bevel=0.005)
        for r in range(4):
            for c in range(13):
                if (r, c) != (1, 7):
                    M.box((0.021, 0.010, 0.021), (-0.156 + c * 0.0258 + r * 0.004, 0.026, -0.042 + r * 0.027), "white_gloss", tint=shade("#cfc5ad", 0.08), bevel=0.003, skip="b")


# ------------------------------------------------------------ on the posts and beams

for sx in (-1, 1):  # the beams' sawn ends, rings and all
    card("grain", 0.226, (sx * BEAM_X, SPRING - BEAM_H / 2, ZF - 0.001), (0, 0, 90 * sx), tint=(0.80, 0.70, 0.60))

# the one key the old front page told you not to press
with M.at((-BEAM_X, -2.02, POST_Z + 0.096), (0, 0, 1.5)):
    prism(notched(0.112, 0.112, 0.012), lambda a, b, d=0: (a, b, d + 0.014), 0.016, "white_gloss", NAVY_DARK, NAVY_LIT, c=0.002)
    with M.part("button", origin=(0, 0, 0.014)):
        prism(notched(0.078, 0.078, 0.010), lambda a, b, d=0: (a, b, d + 0.038), 0.025, "side_tomato", c=0.004)
        paint([[c == "#" for c in r] for r in ("#..#..#", ".#.#.#.", "..###..", "#######", "..###..", ".#.#.#.", "#..#..#")], 0.0072, lambda a, b, d: (a, b, 0.038 + d), "#1b0f12")
    card("press", 0.115, (0, -0.092, 0.004))


def switch_box():
    """Where the sign gets its current."""
    with M.at((BEAM_X, -1.98, POST_Z + 0.096), (0, 0, -1)):
        M.box((0.125, 0.185, 0.06), (0, 0, 0.03), "iron", bevel=0.008, tint=(1.5, 1.5, 1.6))
        M.box((0.085, 0.10, 0.006), (0, -0.015, 0.062), "white_gloss", tint="#1a1c24", bevel=0.002)
        M.ball(0.008, (0.035, 0.066, 0.061), "glow_green", seg=10, rings=6)
        with M.part("switch", origin=(0, -0.02, 0.066)):
            with M.at((0, -0.02, 0.066), (-38, 0, 0)):
                M.cyl(0.0055, 0.06, (0, 0.030, 0), "tin", seg=8)
                M.ball(0.013, (0, 0.064, 0), "red_gloss", seg=12, rings=8)
        M.cyl(0.008, 0.05, (-0.035, 0.115, 0.03), "black_gloss", seg=8)
    x, y = BEAM_X - BEAM_W / 2 - 0.008, SPRING - 0.05
    M.tube([(HOOK_X + 0.02, HOOK_Y, SIGN.z - 0.02), (HOOK_X + 0.25, ceiling(HOOK_X + 0.25) - 0.006, SIGN.z + 0.03), (x - 0.02, y + 0.05, SIGN.z + 0.10), (x, y - 0.03, SIGN.z + 0.35), (x, y - 0.06, -0.55), (x, y - 0.045, 0.10),
            (BEAM_X - 0.102, SPRING - BEAM_H - 0.10, POST_Z + 0.03), (BEAM_X - 0.070, SPRING - BEAM_H - 0.28, POST_Z + 0.104), (BEAM_X - 0.037, -1.80, POST_Z + 0.115), (BEAM_X - 0.035, -1.862, POST_Z + 0.126)],
           0.006, "black_gloss", seg=6, smooth_path=6)


switch_box()


def spotlight(at, look, watts, angle=40):
    """A small brass gallery lamp, clamped to a beam. In the lamp group: the
    machines are blue, and should stay so."""
    at, look = Vector(at), Vector(look)
    M.tube([at + Vector((0, 0.075, 0)), at + Vector((0, 0.03, 0))], 0.006, "brass", seg=7)
    with aim(at, look):
        M.lathe([(0, -0.055), (0.020, -0.052), (0.029, -0.036), (0.030, 0.045), (0.033, 0.047), (0.033, 0.062), (0.029, 0.062), (0.026, 0.040)], (0, 0, 0), "brass", seg=20)
        M.cyl(0.026, 0.002, (0, 0.040, 0), "bulb", seg=16)
        M.light("lamp", (0, 0.075, 0), watts=watts, color="#ffe0bd", radius=0.02, kind="SPOT", look=(0, 1, 0), angle=angle)


yb = SPRING - BEAM_H - 0.07
spotlight((-BEAM_X + 0.05, yb, 0.98), (-0.50, -2.55, -1.2), 85, 36)
spotlight((-BEAM_X + 0.05, yb, 1.34), (-0.98, -2.42, -0.42), 62, 30)
spotlight((BEAM_X - 0.05, yb, 0.92), (0.90, -2.55, -1.2), 85, 36)
spotlight((BEAM_X + 0.05, yb, 1.04), (2.45, -2.55, -1.2), 100)
spotlight((BEAM_X + 0.04, yb, 1.42), (3.85, -2.50, -1.2), 130, 34)
spotlight((BEAM_X + 0.05, yb, 1.86), (3.80, -2.75, 1.55), 70, 34)  # the table under its sheet
spotlight((-BEAM_X - 0.05, yb, 1.62), (-3.05, -3.10, 1.50), 45, 46)  # what is packed, and what is lost
for sx in (-1, 1):  # what they spill runs down the posts, and shows the axe's marks
    M.light("lamp", (sx * BEAM_X, yb - 0.10, POST_Z + 0.80), watts=20, color="#ffd2a0", radius=0.03, kind="SPOT", look=(sx * BEAM_X, -2.65, POST_Z + 0.09), angle=52)


def picture_lamp(P, a, b, watts=10, reach=0.17, w=0.20, drop=0.7):
    """The classic: a brass arm and a half-round shade, over something worth it.
    drop: how far under the lamp its light should land."""
    at = lambda *q: Vector(P(*q))
    with aim(at(a, b, 0), at(a, b, 1)):
        M.lathe([(0.026, 0), (0.026, 0.006), (0.012, 0.012), (0, 0.013)], (0, 0, 0), "brass", seg=16)
    M.tube([at(a, b, 0.008), at(a, b + 0.05, 0.04 + reach * 0.25), at(a, b + 0.045, reach * 0.75), at(a, b + 0.022, reach)], 0.0050, "brass", seg=7, smooth_path=4)
    with aim(at(a - w / 2, b, reach), at(a + w / 2, b, reach)) as L:
        M.lathe([(0.0, 0), (0.024, 0), (0.024, L), (0, L)], (0, 0, 0), "brass", seg=14, rot=(0, -105, 0), arc=210)
        M.cyl(0.008, L * 0.8, (0, L / 2, -0.002), "bulb", seg=8)
    M.light("aux", at(a, b - 0.02, reach), watts=watts, radius=0.03, kind="SPOT", look=at(a, b - drop, 0), angle=125)


for x, _ in NICHES:
    picture_lamp(facing_us(ZB), x, -0.885, 17)
picture_lamp(facing_us(CHIM[2]), CN[0], -1.47, 15)
picture_lamp(facing_us(ZB), -2.35, -1.02, 24, reach=0.50, w=0.26, drop=1.4)
picture_lamp(facing_left(X1), 1.55, -1.66, 52, reach=0.20, w=0.30, drop=0.40)  # and enough for the wall, which the jars turn red


def cage_lamp(P, a, b, watts=24):
    """The bulb over the stair, in its cage."""
    at = lambda *q: Vector(P(*q))
    with aim(at(a, b, 0), at(a, b, 1)):
        M.lathe([(0.055, 0), (0.055, 0.012), (0.042, 0.020), (0.034, 0.045), (0.030, 0.05)], (0, 0, 0), "iron", seg=18, tint=1.6)
        M.lathe([(0.020, 0.045), (0.030, 0.075), (0.032, 0.100), (0.022, 0.125), (0, 0.133)], (0, 0, 0), "bulb", seg=16)
        for i in range(6):
            t = math.tau * i / 6
            s, c = math.sin(t), math.cos(t)
            M.tube([(0.036 * s, 0.045, 0.036 * c), (0.047 * s, 0.085, 0.047 * c), (0.040 * s, 0.130, 0.040 * c), (0, 0.152, 0)], 0.0022, "iron", seg=5, smooth_path=2)
        for y, r in ((0.070, 0.044), (0.110, 0.0455)):
            M.lathe([(r - 0.002, y), (r, y - 0.002), (r + 0.002, y), (r, y + 0.002), (r - 0.002, y)], (0, 0, 0), "iron", seg=18)
        M.light("aux", (0, 0.17, 0), watts=watts, radius=0.04)
    M.tube([at(a, b + 0.05, 0.010), at(a + 0.02, b + 0.22, 0.010)], 0.0055, "black_gloss", seg=6)


cage_lamp(facing_right(X0), 1.10, -1.50, 62)

# the hall's own name, over the way in
with M.at((-4.13, -1.28, -0.34), (0, 6, -0.8)):
    h = card("hall", 0.74, (0, 0, 0.010))
    M.box((0.75, h + 0.01, 0.018), (0, 0, 0), "walnut", bevel=0.004)
    for sx in (-1, 1):
        chain((sx * 0.31, h / 2 + 0.002, 0), (sx * 0.31, ceiling(-4.13 + sx * 0.31) + 1.28, 0), 0.026)
    picture_lamp(lambda a, b, d=0.0: (a, b, 0.009 + d), 0, h / 2 - 0.004, 15, reach=0.20, w=0.34, drop=0.10)

# how it all looked, the last evening: the old front page, framed
framed("front_page", 0.50, (0.185, -1.625, ZB), (0, 0, -0.8), "walnut", b=0.026)
M.light("aux", (0.185, -1.52, ZB + 0.42), watts=6, radius=0.05, kind="SPOT", look=(0.185, -1.66, ZB), angle=80)  # from the sign's own glow


# ------------------------------------------------------------ current, and somewhere to sit


def stool(x, z, yaw=0):
    with M.at((x, FLOOR, z), (0, yaw, 0)):
        for a in (45, 135, 225, 315):
            s, c = math.sin(math.radians(a)), math.cos(math.radians(a))
            M.tube([(0.085 * s, 0.535, 0.085 * c), (0.135 * s, 0.26, 0.135 * c), (0.180 * s, 0.0, 0.180 * c)], [0.015, 0.018, 0.013], "pine", seg=8, tint=shade("#7d5636", 0.1))
        ring = [(0.143 * math.sin(math.tau * i / 20), 0.20, 0.143 * math.cos(math.tau * i / 20)) for i in range(21)]
        M.tube(ring, 0.008, "pine", seg=6, tint="#7d5636", caps=False)
        M.cyl(0.150, 0.022, (0, 0.545, 0), "pine", seg=30, tint="#7d5636", bevel=0.005)
        M.lathe([(0.150, 0.556), (0.166, 0.572), (0.166, 0.592), (0.140, 0.612), (0.06, 0.614), (0, 0.609)], (0, 0, 0), "red_gloss", seg=32, tint=0.8)
        M.lathe([(0.1655, 0.570), (0.169, 0.576), (0.1655, 0.582)], (0, 0, 0), "brass", seg=32)
        M.quad((0.055, 0.014), (0.06, 0.6135, 0.04), "plaster", rot=(-90, 0, 24), tint="#8f8b80")  # tape over a tear


stool(1.12, -0.70, 12)


def cable(pts, r=0.0062):
    M.tube([(x, FLOOR + (y or r), z) for x, y, z in pts], r, "black_gloss", seg=6, smooth_path=6)


with M.at((BEAM_X + 0.02, FLOOR, -0.07), (0, -8, 0)):  # a power strip, full
    M.box((0.34, 0.034, 0.055), (0, 0.017, 0), "white_gloss", tint="#cbc3ad", bevel=0.006)
    M.quad((0.012, 0.018), (-0.15, 0.0345, 0), "glow_tomato", rot=(-90, 0, 0))
    for i in range(4):
        M.box((0.036, 0.030, 0.034), (-0.09 + i * 0.062, 0.049, 0), "black_gloss", bevel=0.006, rot=(R.uniform(-5, 5), R.uniform(-14, 14), 0))
cable([(-0.08, 0.05, -1.86), (-0.03, 0, -1.40), (0.10, 0, -1.15), (0.42, 0, -1.03), (0.95, 0, -1.06), (1.30, 0, -0.72), (1.40, 0.02, -0.20), (1.46, 0.06, -0.09)])
cable([(1.30, 0.05, -1.90), (1.36, 0, -1.45), (1.60, 0, -0.95), (1.47, 0, -0.50), (1.60, 0.03, -0.18), (1.52, 0.06, -0.08)])
cable([(2.63, 0.05, -1.92), (2.64, 0, -1.35), (2.58, 0, -1.04), (2.20, 0, -0.93), (1.98, 0, -0.62), (1.78, 0.02, -0.20), (1.585, 0.06, -0.07)])
cable([(3.56, 0.05, -1.95), (3.57, 0, -1.30), (3.40, 0, -1.02), (3.02, 0, -1.00), (2.72, 0, -0.66), (2.30, 0, -0.52), (2.16, 0, -0.30), (2.34, 0, -0.16), (2.02, 0, -0.06), (1.74, 0.03, -0.10), (1.645, 0.06, -0.06)])


# ------------------------------------------------------------ what comes in from above


def leak():
    x, z = LEAK
    top = ceiling(x)
    M.lathe([(0, -0.085), (0.004, -0.080), (0.009, -0.045), (0.018, -0.015), (0.040, 0.004)], (x, top, z), "plaster", seg=12, tint=(0.62, 0.66, 0.60))
    for dx, dz, k in ((0.05, -0.04, 0.5), (-0.045, 0.02, 0.35)):
        M.lathe([(0, -0.085 * k), (0.008 * k, -0.045 * k), (0.030 * k, 0.004)], (x + dx, ceiling(x + dx), z + dz), "plaster", seg=8, tint=(0.60, 0.64, 0.58))
    M.anchor("drip", (x, top - 0.088, z), water=round(FLOOR + 0.205, 3))
    with M.at((x, FLOOR, z)):
        blot("#ffffff", 0.29, 1, y=0.0045)
        for dx, dz, r in ((0.40, -0.12, 0.05), (-0.36, 0.10, 0.035), (0.33, 0.16, 0.03)):
            with M.at((dx, 0, dz)):
                blot("#ffffff", r, 4 + r, y=0.004)
        with M.at((0, 0, 0), (0, 25, 0)):
            zinc = "#7f8a8e"  # painted grey: bare metal only mirrors the dark in here
            M.lathe([(0, 0.012), (0.096, 0.012), (0.100, 0.0), (0.104, 0.002), (0.118, 0.10), (0.1205, 0.103), (0.1205, 0.109), (0.119, 0.112), (0.137, 0.235), (0.1395, 0.238), (0.1395, 0.244), (0.138, 0.247), (0.146, 0.300),
                     (0.150, 0.302), (0.150, 0.308), (0.145, 0.309), (0.142, 0.300), (0.128, 0.205)], (0, 0, 0), "white_gloss", seg=32, tint=[shade(zinc, 0.10) for _ in range(20)])
            M.cyl(0.129, 0.001, (0, 0.205, 0), "still", seg=28)
            for sx in (-1, 1):
                M.box((0.022, 0.040, 0.006), (sx * 0.146, 0.275, 0), "white_gloss", rot=(0, 90, 0), bevel=0.002, tint=zinc)
            M.tube([(-0.152, 0.285, 0), (-0.150, 0.26, 0.06), (-0.10, 0.235, 0.135), (0, 0.225, 0.165), (0.10, 0.235, 0.135), (0.150, 0.26, 0.06), (0.152, 0.285, 0)], 0.0035, "iron", seg=6, smooth_path=4)


leak()
# somebody small has been drinking from it, and gone home over the carpet
path = [Vector((LEAK[0] - 0.42, 0, LEAK[1] + 0.02)), Vector((0.02, 0, 1.70)), Vector((-0.42, 0, 1.55)), Vector((-0.75, 0, 1.20)), Vector((-0.98, 0, 0.66)), Vector((-1.12, 0, 0.36))]
for p, q in zip(path, path[1:]):
    n = round((q - p).length / 0.062)
    for i in range(n):
        c, d = p + (q - p) * (i / n), (q - p).normalized()
        c += Vector((-d.z, 0, d.x)) * (0.016 if i % 2 else -0.016)
        if not 0.58 < c.z < 1.44:
            with M.at((c.x, FLOOR, c.z)):
                M.lathe([(0.0085, 0.0032), (0, 0.0036)], (0, 0, 0), "still", seg=6)


def root(p, d, L, r, n=7, deep=0):
    p, d = Vector(p), Vector(d).normalized()
    pts = [p.copy()]
    for _ in range(n):
        d = (d + Vector((R.uniform(-0.45, 0.45), R.uniform(-0.45, 0.10), R.uniform(-0.45, 0.45)))).normalized()
        p = p + d * (L / n)
        p.x = max(X0 + 0.02, min(X1 - 0.02, p.x))
        pts.append(p.copy())
    M.tube(pts, [r * (1 - i / (n + 0.6)) + 0.0012 for i in range(n + 1)], "old_timber", seg=6 if r > 0.010 else 4 if r > 0.006 else 3, tint=shade("#8a7156", 0.18), smooth_path=2 if r > 0.006 else 0)
    if deep < 2:
        for _ in range(R.randint(1, 3)):
            i = R.randint(1, n - 2)
            root(pts[i], (R.uniform(-1, 1), -0.5, R.uniform(-1, 1)), L * R.uniform(0.35, 0.6), r * 0.45, 5, deep + 1)


def roots(x, z, count, r=0.24):
    """A hole in the vault, the earth showing, and what grew through."""
    A = next(A for A in ARCHES if A.a <= x <= A.b)
    s0 = min(range(400), key=lambda k: abs(A.at(A.len * k / 399)[0] - x)) * A.len / 399
    rim = []
    for i in range(22):
        t = math.tau * i / 22
        k = r * (1 + 0.6 * noise(math.cos(t), math.sin(t), x, 1.5))
        rim.append(A.place(-z + math.cos(t) * k * 0.9, s0 + math.sin(t) * k, 0.004))
    M.mesh([A.place(-z, s0, 0.004)] + rim, [(0, 1 + i, 1 + (i + 1) % 22) for i in range(22)], "earth", tint=(0.42, 0.36, 0.32))
    for i in range(count):
        a, b = -z + R.uniform(-0.6, 0.6) * r, s0 + R.uniform(-0.6, 0.6) * r
        root(A.place(a, b, -0.02), (R.uniform(-0.5, 0.5), -1, R.uniform(-0.5, 0.5)), R.uniform(0.35, 0.85), R.uniform(0.009, 0.020))
    for _ in range(7):  # and what fell
        M.rock(R.uniform(0.010, 0.032), (x + R.uniform(-0.3, 0.3), FLOOR + 0.008, z + R.uniform(-0.3, 0.3)), "plaster", tint=shade(R.choice(CLAY), 0.2), div=0)


roots(3.72, 1.02, 7)
roots(-4.33, 1.28, 5, 0.17)


def web(at, u, v, size, rays=6, rings=7):
    """A cobweb in the corner at `at`, between directions u and v."""
    at, u, v = Vector(at), Vector(u).normalized(), Vector(v).normalized()
    end = [(u * math.cos(t) + v * math.sin(t)) * size * R.uniform(0.75, 1.05) for t in [math.pi / 2 * i / (rays - 1) for i in range(rays)]]

    def line(p, q, r):  # one flat face, turned to us; two, where it runs straight at us
        w = Vector((0, 0, 1)).cross(q - p)
        ours = w.length > 0.2 * (q - p).length
        w = (w.normalized() if ours else Vector((0, 1, 0))) * r
        M.mesh([p - w, q - w, q + w, p + w], [(0, 1, 2, 3)] if ours else [(0, 1, 2, 3), (3, 2, 1, 0)], "white_gloss", tint=(0.42, 0.44, 0.48))

    for e in end:
        line(at, at + e, 0.0013)
    for k in range(1, rings + 1):
        t = (k / (rings + 0.4)) ** 0.85
        for a, b in zip(end, end[1:]):
            if R.random() < 0.9:
                m = (a + b) * 0.5 * t * 0.93
                line(at + a * t, at + m, 0.0010), line(at + m, at + b * t, 0.0010)


web((X1 - 0.004, SPRING, 1.94), (0, -1, 0), (-0.62, 0.78, 0), 0.42)
web((-BEAM_X + BEAM_W / 2, SPRING + 0.01, 1.70), (0, -1, 0.1), (0.72, 0.70, 0), 0.30)
web((BEAM_X, SPRING - BEAM_H, POST_Z + 0.095), (0, -1, 0), (0, 0, 1), 0.34)
web((-4.44, FLOOR + 1.02, 0.60), (-0.5, -1, 0), (-0.4, 0.8, 0.1), 0.24, 5, 5)


# ------------------------------------------------------------ what is left of the plaster


def left_of_it(P, a0, a1, b0, b1, seed, much, keep=None, low=None, cell=0.068):
    """Limewash that has not fallen off yet. much: how much of it; keep(a, b) < 0
    where there must be none; low: below this height the damp has had it."""
    def f(a, b):
        v = 0.62 * noise(a, b, seed, 1.15) + 0.34 * noise(a, b, seed + 3, 3.9) + 0.20 * noise(a, b, seed + 6, 11) + much
        v -= 1.5 * ramp(low + 0.7, low, b) if low is not None else 0
        return min(v, keep(a, b)) if keep else v

    def t(a, b):
        k = 0.80 + 0.32 * noise(a, b, seed, 1.9) + 0.18 * noise(a, b, seed + 1, 8)
        c = mix((0.30, 0.27, 0.21), (0.60, 0.51, 0.40), ramp(0.0, 0.22, f(a, b)))
        return tuple(max(0.04, q * k) for q in c)

    islands(P, a0, a1, b0, b1, f, cell=cell, tint=t)


def clear_of(x, y, r):
    """Nothing within r of a niche standing at (x, y)."""
    return lambda a, b: 6 * (math.hypot(a - x, max(0.0, b - y)) - r if b > y - 0.52 else 1)


under = lambda a, b: 8 * (ceiling(a) - 0.02 - b)
left_of_it(facing_right(X0), -ZF + 0.10, -ZB, FLOOR, SPRING, 41, -0.10, low=-2.5)
left_of_it(facing_left(X1), ZB, ZF - 0.10, FLOOR, SPRING, 47, -0.13, low=-2.6)
left_of_it(facing_us(ZB), X0, HATCH[0], -2.3, -0.9, 52, -0.12, under, low=-2.2)
left_of_it(facing_us(ZB), CHIM[1], X1, -1.95, -0.66, 58, -0.06, lambda a, b: min(under(a, b), 6 * max(abs(a - 0.185) - 0.30, abs(b + 1.625) - 0.21), *(clear_of(x, NSILL + NH, 0.36)(a, b) for x, _ in NICHES)))
left_of_it(facing_us(CHIM[2]), CHIM[0], CHIM[1], -3.1, -0.8, 65, -0.08, lambda a, b: min(under(a, b), clear_of(CN[0], CN[2] + CN[3], 0.35)(a, b)), low=-2.9)
for i, A in enumerate(ARCHES):
    x, z, r = ((-4.33, 1.28, 0.28), (*LEAK, 0.15), (3.72, 1.02, 0.36))[i]
    off = lambda a, b: min(6 * (math.hypot(A.at(b)[0] - x, -a - z) - r), 1 if i or not (HATCH[0] - 0.05 < A.at(b)[0] < HATCH[1] + 0.05 and -a < HATCH[2] + 0.05) else -1)
    left_of_it(A.place, -ZF + 0.10, -ZB, 0.0, A.len, 71 + 5 * i, (-0.10, -0.14, -0.12)[i], off, cell=0.085)


M.anchor("focus", (0, -1.95, 0))
M.anchor("lamp", (0.3, -1.0, -0.4))


# ------------------------------------------------------------ light from our side
# In the browser nothing but a little blue sky falls in through the cut, and all
# that faces us would be black. So the room has a wide, soft light where the
# audience sits, and a little more of it on what stands at the front. In the aux
# group: the light switch takes it away, and then the exhibits light the hall.

M.light("aux", (0, -1.75, 6.5), watts=34, kind="AREA", size=(9, 1.6), look=(0, -1.9, 0))
for x, watts in ((-3.1, 60), (0.1, 30), (3.3, 42)):
    M.light("aux", (x, -1.0, 3.9), watts=watts, radius=0.30, kind="SPOT", look=(x, -2.97, 1.35), angle=46)
for lamp in M.lights:   # aux is kept as grey, and warmed in the browser: a white lamp loses nothing on the way
    if lamp["group"] == "aux":
        lamp["color"] = (1, 1, 1)


# ------------------------------------------------------------ the light map
# One picture holds the light of the whole hall, and what lies in it gets the more
# of it the closer one looks. What no camera can see gets nothing.

def eyes():
    """Where a camera can be: outside, turning the house; in the hall; up at an exhibit."""
    out = []
    for at, far, turn, step in (((0.6, 3.6, 0), 33, 62, 31), ((0, -1.95, 0.4), 13, 36, 12), ((-3, -1.9, -0.4), 6, 28, 28), ((0, -1.9, -0.4), 6, 28, 28), ((3, -1.9, -0.4), 6, 28, 28)):
        for az in range(-turn, turn + 1, step):
            for el in (-5, 3, 13):
                a, e = math.radians(az), math.radians(el)
                out.append((at[0] + far * math.sin(a) * math.cos(e), at[1] + far * math.sin(e), at[2] + far * math.cos(a) * math.cos(e)))
    for name, a in M.anchors.items():
        if name.startswith("exhibit:"):
            x, y, z = a["at"]
            out += [(x + dx, y + 0.12, z + dz) for dx, dz in ((0, 0.7), (-0.5, 1.9), (0.5, 1.9))]
    return out


def worth(name, at):
    """How much finer than a wall this is drawn: he who sits there, and they who live there."""
    if name == "mouse" or math.dist(at, M.anchors["mouse_door"]["at"]) < 0.16:
        return 2.6
    g = M.anchors["guard"]
    sits = all(abs(p - q) < s / 2 for p, q, s in zip(at, g["at"], g["size"]))
    return 1.8 if sits or name == "guard_head" else 1.0


def packed(light_uvs):
    def made():
        light_uvs()
        obs = {o.name: o for o in M.objects if o["baked"]}
        obs["paint"].visible_shadow = obs["paint"].visible_diffuse = False
        repack(list(obs.values()), M.res, still=obs["static"], eyes=eyes(), worth=worth)
        return True
    return made


M._light_uvs = packed(M._light_uvs)
M.finish()
