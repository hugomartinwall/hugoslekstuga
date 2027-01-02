"""The name of the house in toy letters: sawn out of thick pine, painted on the
front and on the back, and hung on long cords, like a mobile over a cot. Each
letter is its own part, so each one swings by itself."""
import sys, os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from kit import *
from mathutils.geometry import delaunay_2d_cdt
import plants

M = Module("letters", res=1024)
FONT = os.path.join(os.path.dirname(__file__), "..", "fonts", "GasoekOne-Regular.ttf")
SIZE = 2.0       # of the type
DEEP = 0.46      # how thick the board is
HOOK = 2.6       # from a letter's middle up to the point it swings about
FAT = 0.0136     # the saw went this far outside the line
CORD = "#d6c69c"

# Where each letter hangs, and the tin its paint came out of. The browser
# measures the block they fill, so the places are numbers and not chance:
# letter, left edge of its type, line it stands on, degrees askew, degrees round
HANG = {
    "a0": ("H", -15.2000, 10.3324, -1.536, 1.509, "#ffc53a"),
    "a1": ("u", -13.8762, 10.3118, -0.843, 3.161, "#dd4526"),
    "a2": ("g", -12.7103, 10.3980, -1.681, -0.819, "#2f6cc0"),
    "a3": ("o", -11.5218, 10.3061, 0.887, 1.471, "#f2919f"),
    "a4": ("s", -10.3753, 10.3549, 1.687, 3.193, "#2a9d93"),
    "b0": ("L", -15.2000, 8.0953, 0.838, 0.155, "#6fb7e2"),
    "b1": ("e", -14.0615, 8.0874, 0.502, -3.514, "#ee8429"),
    "b2": ("k", -12.9262, 8.0147, 0.190, -4.730, "#2f6cc0"),
    "b3": ("s", -11.7442, 8.0028, -0.971, -2.408, "#ffc53a"),
    "b4": ("t", -10.6912, 8.0085, 0.707, 4.098, "#dd4526"),
    "b5": ("u", -9.8895, 8.0527, 1.908, -0.662, "#f2919f"),
    "b6": ("g", -8.7236, 8.0183, -2.183, 2.992, "#2a9d93"),
    "b7": ("a", -7.5351, 8.0443, 0.495, 0.056, "#fff1d6"),
}
ROW = {"a": 0.45, "b": -0.12}    # the second row hangs behind the first, so the cords pass clear
PX, PY, PW, PH, PZ = -12.45, 6.95, 5.3, 0.72, -0.5     # the plank under them
GROUND, INK = "#fff3dc", "#1f4f9f"                      # what it says has to be the easiest thing to read in the picture
reach = [1e9, -1e9, 1e9, -1e9]   # the block the words fill, without the cords


# ---------------------------------------------------------------- flat shapes
# The ink of a letter lies to the right of its outline, for the holes as well.

def outlines(string, size, close=0.004, air=1.0):
    """The lines round some type, each a closed list of points."""
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y = string, size, "LEFT", "BOTTOM_BASELINE"
    cu.resolution_u, cu.fill_mode, cu.space_character = 6, "NONE", air
    cu.font = bpy.data.fonts.load(FONT, check_existing=True)
    ob = bpy.data.objects.new("t", cu)
    bpy.context.scene.collection.objects.link(ob)
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    at = [(v.co.x, v.co.y) for v in me.vertices]
    nxt = {}
    for e in me.edges:
        a, b = e.vertices
        nxt.setdefault(a, []).append(b)
        nxt.setdefault(b, []).append(a)
    bpy.data.objects.remove(ob)
    seen, out = set(), []
    for s in range(len(at)):
        if s in seen or s not in nxt:
            continue
        loop = [s]
        seen.add(s)
        while True:
            n = [q for q in nxt[loop[-1]] if q not in seen]
            if not n:
                break
            seen.add(n[0])
            loop.append(n[0])
        out.append(fewer([at[i] for i in loop], close))
    return out


def fewer(loop, close):
    """A closed line with the points left out that nobody would miss."""
    P = np.array(loop, float)
    a = int(np.argmin(P.sum(axis=1)))
    b = int(np.argmax(((P - P[a]) ** 2).sum(axis=1)))
    keep = {a, b}

    def split(i, j):
        idx = [(i + k) % len(P) for k in range(1, (j - i) % len(P))]
        if not idx:
            return
        d = P[j] - P[i]
        n = np.array([-d[1], d[0]]) / (np.hypot(*d) or 1)
        off = np.abs((P[idx] - P[i]) @ n)
        k = int(np.argmax(off))
        if off[k] > close:
            keep.add(idx[k])
            split(i, idx[k])
            split(idx[k], j)

    split(a, b)
    split(b, a)
    return [tuple(P[i]) for i in sorted(keep)]


def ends(loops):
    A = np.concatenate([np.array(l, float) for l in loops])
    B = np.concatenate([np.roll(np.array(l, float), -1, axis=0) for l in loops])
    return A, B


def far(loops, P):
    """How far each point is from the nearest line."""
    P = np.asarray(P, float).reshape(-1, 1, 2)
    A, B = ends(loops)
    d = B - A
    t = np.clip(((P - A) * d).sum(axis=2) / np.maximum((d * d).sum(axis=1), 1e-12), 0, 1)
    return np.sqrt((((P - A) - t[..., None] * d) ** 2).sum(axis=2)).min(axis=1)


def inside(loops, P):
    P = np.asarray(P, float).reshape(-1, 1, 2)
    A, B = ends(loops)
    over = (A[:, 1] > P[..., 1]) != (B[:, 1] > P[..., 1])
    rise = np.where(B[:, 1] == A[:, 1], 1e-12, B[:, 1] - A[:, 1])
    x = A[:, 0] + (P[..., 1] - A[:, 1]) / rise * (B[:, 0] - A[:, 0])
    return (over & (P[..., 0] < x)).sum(axis=1) % 2 == 1


def moved(loops, d):
    """The same corners, each d further into the ink (or out of it)."""
    out = []
    for l in loops:
        A = np.array(l, float)
        e = np.roll(A, -1, axis=0) - A
        e /= np.maximum(np.hypot(*e.T), 1e-9)[:, None]
        n = np.stack([e[:, 1], -e[:, 0]], axis=1)
        m = np.roll(n, 1, axis=0)
        out.append([tuple(p) for p in A + (n + m) / np.maximum(1 + (n * m).sum(axis=1), 0.25)[:, None] * d])
    return out


def within(loops, d):
    """A new line everywhere d inside the old ones, where the old corners may
    be too small to follow."""
    out = []
    for l in loops:
        A = np.array(l, float)
        pts = []
        for i in range(len(A)):
            a, b = A[i], A[(i + 1) % len(A)]
            w, before = b - a, a - A[i - 1]
            size = np.hypot(*w)
            n = np.array([w[1], -w[0]]) / size
            bend = math.atan2(before[0] * w[1] - before[1] * w[0], before @ w)
            m = 0 if bend < 0.3 else 1 if bend < 1.9 else 2         # the line opens at this corner: go round it
            for k in range(m):
                q = math.atan2(n[1], n[0]) - bend * (1 - (k + 0.5) / m)
                p = a + d / math.cos(bend / 2 / m) * np.array([math.cos(q), math.sin(q)])
                if far(loops, p)[0] > d - 2e-5:
                    pts.append(p)
            at = lambda t: a + np.outer(np.atleast_1d(t), w) + n * d
            good = lambda t: far(loops, at(t)) > d - 2e-5
            T = np.linspace(0, 1, max(4, int(size / 0.03)))
            ok = good(T)
            k = 0
            while k < len(T):
                if not ok[k]:
                    k += 1
                    continue
                j = k
                while j + 1 < len(T) and ok[j + 1]:
                    j += 1
                for end, other in ((k, k - 1), (j, j + 1)):
                    t = T[end]
                    if 0 <= other < len(T):         # the line is cut somewhere between these two
                        lo, hi = T[end], T[other]
                        for _ in range(12):
                            t = (lo + hi) / 2
                            lo, hi = (t, hi) if good(t)[0] else (lo, t)
                        t = lo
                    q = at(t)[0]
                    if not pts or np.hypot(*(q - pts[-1])) > 2e-3:
                        pts.append(q)
                k = j + 1
        while len(pts) > 2 and np.hypot(*(pts[0] - pts[-1])) < 2e-3:
            pts.pop()
        if len(pts) > 2:
            out.append([tuple(p) for p in pts])
    return out


# ------------------------------------------------------------- wood and paint

def up(line, d):
    """Read a profile [(how far in, height), ...] at d."""
    return np.interp(d, [p[0] for p in line], [p[1] for p in line])


SAWN = [(0.0, -0.034), (0.010, -0.010), (0.018, -0.0045), (0.034, 0.0), (9, 0.0)]       # the edge, eased with sandpaper
COAT = [(0.010, -0.010), (0.016, 0.004), (0.028, 0.0145), (0.046, 0.0175), (0.088, 0.0095), (0.112, 0.0095), (9, 0.0095)]   # a fat coat: it gathers along the edge
THIN = [(0.010, -0.010), (0.016, 0.004), (0.030, 0.0095), (9, 0.0095)]


def chip(g, at, r, along=(1, 0)):
    """A flake of paint that came off: a ragged little shape."""
    n, a0 = g.randint(7, 9), g.random() * 6.28
    dx, dy = along
    out = []
    for i in range(n):
        a = a0 + 2 * math.pi * i / n
        k = r * g.uniform(0.62, 1.12)
        u, v = math.cos(a) * k * 1.35, math.sin(a) * k * 0.8
        out.append((at[0] + u * dx - v * dy, at[1] + u * dy + v * dx))
    return out


def worn(g, loops, sizes):
    """Where a letter has met the floor: most often on a corner, never down in
    a notch."""
    corners, sides = [], []
    for l in loops:
        A = np.array(l, float)
        for i in range(len(A)):
            a, b = A[i] - A[i - 1], A[(i + 1) % len(A)] - A[i]
            la, lb = np.hypot(*a), np.hypot(*b)
            if (a[0] * b[1] - a[1] * b[0]) / (la * lb or 1) < -0.6 and min(la, lb) > 0.12:
                corners.append((A[i], b / lb))
            if lb > 0.05:
                sides.append((A[i], b, lb))
    out = []
    for r in sizes:
        for _ in range(30):
            if corners and g.random() < 0.55:
                p, d = corners.pop(g.randrange(len(corners)))
            else:
                p, d, lb = g.choices(sides, [s[2] for s in sides])[0]
                p, d = p + d * g.uniform(0.15, 0.85), d / lb
            out_there = p + 0.2 * np.array([-d[1], d[0]])
            if far(loops, out_there)[0] > 0.17 and not inside(loops, out_there)[0] and all(np.hypot(*(np.mean(q, axis=0) - p)) > r + 0.14 for q in out):
                out.append(chip(g, p, r, d))
                break
    return out


def lighter(c, k):
    return tuple(a + (1 - a) * k for a in c)


def face(loops, z, side, coat, paint, chips=()):
    """One painted side of a board: the coat with its thick edge, and the bare
    wood where a flake is missing. side: +1 looks at us, -1 away."""
    at = [d for d, _ in coat[:-1]]
    lines = [within(loops, d) if i else moved(loops, d) for i, d in enumerate(at)]
    lip = 0.024
    rims = []
    for c in chips:
        m = np.mean(c, axis=0)
        r = np.hypot(*(np.array(c) - m).T).mean()
        rims.append([tuple(m + (np.array(p) - m) * (1 + lip / r)) for p in c])
    pts, edges = [], []
    for l in [q for w in lines for q in w] + list(chips) + rims:
        n = len(pts)
        pts += [Vector(p) for p in l]
        edges += [(n + i, n + (i + 1) % len(l)) for i in range(len(l))]
    P, _, F = delaunay_2d_cdt(pts, edges, [], 0, 1e-5)[:3]
    P = np.array([tuple(p) for p in P])
    mid = np.array([P[list(f)].mean(axis=0) for f in F])
    ink = inside(lines[0], mid)
    bare = np.zeros(len(F), bool)
    k = np.ones(len(P))                             # how much of the coat is left: none at a flake, all of it a little way off
    for c, r in zip(chips, rims):
        bare |= inside([c], mid)
        d = np.where(inside([c], P), 0, far([c], P))
        k = np.where(inside([r], P) & (far([r], P) > 1e-4), np.minimum(k, np.clip(d / lip, 0, 1)), k)
    d = far(loops, P)
    low, high = up(SAWN, d), up(coat, d)
    k = k * k * (3 - 2 * k)
    top = low + (high - low) * k
    base = tint_of(paint)
    edge = np.clip(1 - (d - at[0]) / 0.03, 0, 1)
    rub = np.array([noise(p * 5.3) for p in P])
    coated = [lighter(base, min(0.5, 0.16 * e * (0.4 + 1.3 * r) + 0.34 * (1 - q))) for e, r, q in zip(edge, rub, k)]
    for mat, which, h, tint in (("white_gloss", ink & ~bare, top, coated), ("pine", ink & bare, low, [tint_of("#f7dcae")] * len(P))):
        some = [f for f, w in zip(F, which) if w]
        if not some:
            continue
        used = sorted({i for f in some for i in f})
        new = {i: j for j, i in enumerate(used)}
        vs = [(P[i][0], P[i][1], side * (z + h[i])) for i in used]
        fs = []
        for f in some:
            a, b, c = (P[i] for i in f[:3])
            ccw = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) > 0
            f = [new[i] for i in f]
            fs.append(f if ccw == (side > 0) else f[::-1])
        M.mesh(vs, fs, mat, tint=[tint[i] for i in used], smooth=True, grain="y")


def noise(p):
    """Slow, soft chance, 0..1."""
    return 0.5 + 0.25 * (math.sin(p[0] * 2.1 + 1.3 * math.sin(p[1] * 1.7)) + math.sin(p[1] * 2.9 + 1.1 * math.sin(p[0] * 2.3 + 2)))


def sides(loops, deep, tint):
    """The sawn edge of a board, its grain running along it."""
    tu, tv = TILE["wood"]
    rings = [(SAWN[1][0], -deep / 2 - SAWN[1][1]), (0.0, -deep / 2 - SAWN[0][1]), (0.0, deep / 2 + SAWN[0][1]), (SAWN[1][0], deep / 2 + SAWN[1][1])]
    for l in loops:
        rows = [moved([l], d)[0] for d, _ in rings]
        n = len(l)
        run = [0.0]
        for i in range(n):
            run.append(run[-1] + math.dist(l[i], l[(i + 1) % n]))
        o, u0 = M.rng.random(), M.rng.random()
        vs = [(p[0], p[1], z) for row, (_, z) in zip(rows, rings) for p in row]
        fs, uv = [], []
        for j in range(len(rings) - 1):
            za, zb = rings[j][1] / tu + u0, rings[j + 1][1] / tu + u0
            for i in range(n):
                k = (i + 1) % n
                fs.append((j * n + k, j * n + i, (j + 1) * n + i, (j + 1) * n + k))
                uv.append([(za, run[i + 1] / tv + o), (za, run[i] / tv + o), (zb, run[i] / tv + o), (zb, run[i + 1] / tv + o)])
        M.mesh(vs, fs, "pine", uvs=uv, tint=tint, smooth=True, jitter=False)


# ---------------------------------------------------------------------- cords

def ring(at, r, thick, mat, seg=9, across=4, tint=None, plane="xy"):
    pts = []
    for i in range(seg + 1):
        a = 2 * math.pi * i / seg
        u, v = math.sin(a) * r, -math.cos(a) * r
        pts.append((at[0] + u, at[1] + v, at[2]) if plane == "xy" else (at[0], at[1] + v, at[2] + u))
    M.tube(pts, thick, mat, seg=across, tint=tint, caps=False)


def knot(at, r=0.027, turns=2.6, high=0.062, tail=0.17, way=1):
    """The cord wound about itself and pulled tight, its end left hanging."""
    x, y, z = at
    n = round(turns * 7)
    pts = [(x + math.cos(6.283 * turns * i / n) * r, y + high * (i / n - 0.5), z + math.sin(6.283 * turns * i / n) * r) for i in range(n + 1)]
    a = 6.283 * turns
    end = [(x + way * (r + 0.03), y + high * 0.2, z + 0.02), (x + way * (r + 0.052), y - tail * 0.45, z + 0.03), (x + way * (r + 0.040), y - tail, z + 0.022)]
    M.tube(pts, 0.0155, "cloth", seg=4, tint=CORD, caps=False)
    M.tube([(x + math.cos(a) * r, y + high * 0.5, z + math.sin(a) * r)] + end, [0.013, 0.013, 0.012, 0.015], "cloth", seg=4, tint=CORD)


def tied(u, y, tail, way):
    """A screw eye in the top of a letter, and the cord it hangs by."""
    M.cyl(0.026, 0.014, (u, y + 0.004, 0), "brass", seg=9)
    M.cyl(0.010, 0.03, (u, y + 0.020, 0), "brass", seg=6, caps=False)
    ring((u, y + 0.064, 0), 0.032, 0.0095, "brass")
    k = y + 0.215
    for s in (-1, 1):
        M.tube([(u, k, 0), (u, y + 0.125, s * 0.020), (u, y + 0.050, s * 0.012), (u, y + 0.040, 0)], 0.0115, "cloth", seg=4, tint=CORD, caps=False)
    knot((u, k, 0), tail=tail, way=way)
    M.cyl(0.0125, 9.0, (u, k + 4.5, 0), "cloth", seg=5, tint=CORD, caps=False)


# ------------------------------------------------------------------ a letter

def letter(name):
    ch, x, base, tilt, round_, paint = HANG[name]
    g = random.Random(name)
    z = ROW[name[0]]
    ink = outlines(ch, SIZE)
    saw = [fewer(l[::-1], 0.002) for l in within([l[::-1] for l in ink], FAT)]
    A = np.array([p for l in saw for p in l])
    (x0, y0), (x1, y1) = A.min(axis=0), A.max(axis=0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    saw = [[(a - cx, b - cy) for a, b in l] for l in saw]
    reach[0], reach[1] = min(reach[0], x + x0), max(reach[1], x + x1)
    reach[2], reach[3] = min(reach[2], base + y0), max(reach[3], base + y1)

    def high(u):
        """The top edge at u."""
        best = None
        for l in saw:
            for a, b in zip(l, l[1:] + l[:1]):
                if (a[0] - u) * (b[0] - u) <= 0 and a[0] != b[0]:
                    y = a[1] + (u - a[0]) / (b[0] - a[0]) * (b[1] - a[1])
                    best = y if best is None else max(best, y)
        return best

    at = (x + cx, base + cy, z)
    with M.part(name, origin=(at[0], at[1] + HOOK, z)):
        with M.at(at, (0, round_, tilt)):
            sides(saw, DEEP, tint=g.choice(("#ffffff", "#fbeed6", "#f6e3c2", "#fff6e4")))
            marks = worn(g, saw, [g.uniform(0.075, 0.105)] + [g.uniform(0.028, 0.060) for _ in range(g.randint(3, 5))])
            face(saw, DEEP / 2, 1, COAT, paint, marks)
            face(saw, DEEP / 2, -1, THIN, paint)
            w = (x1 - x0) / 2
            for s in (-0.52, 0.52):
                y = high(s * w)
                tied(s * w, y, g.uniform(0.12, 0.20), g.choice((-1, 1)))
            if name == "a4":
                daisy(0.52 * w, high(0.52 * w))


def daisy(u, y):
    """Somebody came by with a daisy and had nowhere to put it."""
    g = random.Random(5)
    flower = plants.Plant()
    R = 0.185
    for row, n in ((0, 19), (1, 17)):
        for i in range(n):
            p = plants.petal(R * g.uniform(0.90, 1.06) * (1 - 0.10 * row), 0.046, 0.10, 0.02 - 0.30 * row + g.uniform(-0.10, 0.10), "#f3f2e2", "#fffdf6", seg=4, tip=0.24, notch=0.02)
            p.tints = [tuple(np.array(t) * (np.array((1.0, 0.86, 0.90)) if math.hypot(q[0], q[2]) > R * 0.86 else 1)) for t, q in zip(p.tints, p.verts)]
            c = plants.turn("y", 2 * math.pi * (i + 0.5 * row + g.uniform(-0.2, 0.2)) / n)
            flower.put(p, c @ np.array([R * 0.22, 0.006 * row, 0]), c)
    flower.put(plants.dome(R * 0.34, R * 0.22, "#ffcf2e", "#e9a013", 4, 12, 0.06, g), (0, 0.008, 0))
    flower.put(plants.dome(R * 0.34, R * 0.26, "#466f2a", "#5f8a3a", 3, 9, mat="leaf"), (0, -0.01, 0), plants.turn("x", math.pi))
    # the stalk leans on the knot from behind, the head hangs out in front
    way = [(u - 0.33, y + 0.035, -0.075), (u - 0.12, y + 0.10, -0.055), (u + 0.05, y + 0.20, -0.032), (u + 0.20, y + 0.33, 0.045), (u + 0.245, y + 0.375, 0.10)]
    stalk = plants.Plant()
    stalk.put(plants.tube(way, [0.012, 0.0125, 0.0125, 0.012, 0.013], 5, "#6d8f3c", "#8aa850"))
    stalk.put(flower, way[-1], plants.toward((0.34, 0.42, 0.84)))
    M.grow(stalk)


for name in HANG:
    letter(name)


# ------------------------------------------------------ the line under the name

with M.part("plank", origin=(PX, PY + HOOK, PZ)):
    with M.at((PX, PY, PZ), (0, 0, -1.1)):
        g = random.Random("plank")
        a, b, k = PW / 2, PH / 2, 0.03
        board = [[(-a + k, b), (a - k, b), (a, b - k), (a, -b + k), (a - k, -b), (-a + k, -b), (-a, -b + k), (-a, b - k)]]
        sides(board, 0.13, "#fbeed6")
        face(board, 0.065, 1, COAT, GROUND, worn(g, board, [0.085, 0.05, 0.04, 0.05, 0.035]))
        face(board, 0.065, -1, THIN, GROUND)
        word = outlines("potentially fun", 0.64, close=0.002, air=1.06)
        W = np.array([p for l in word for p in l])
        mx, my = (W.min(axis=0) + W.max(axis=0)) / 2
        word = [[(p[0] - mx, p[1] - my) for p in l] for l in word]
        pts, edges = [], []
        for l in word:
            n = len(pts)
            pts += [Vector(p) for p in l]
            edges += [(n + i, n + (i + 1) % len(l)) for i in range(len(l))]
        P, _, F = delaunay_2d_cdt(pts, edges, [], 0, 1e-6)[:3]
        mid = [np.mean([tuple(P[i]) for i in f], axis=0) for f in F]
        ok = inside(word, mid)
        M.mesh([(p[0], p[1], 0.0775) for p in P], [f for f, w in zip(F, ok) if w], "white_gloss", tint=INK)
        for s in (-1, 1):
            u, v = s * (PW / 2 - 0.16), PH / 2 - 0.14
            M.cyl(0.0125, 9.0, (u, v + 4.5, -0.08), "cloth", seg=5, tint=CORD, caps=False)
            knot((u, v, 0.105), tail=0.16, way=s)

# the house is a lamp too: warm from the right, a breath of it from below
M.light("lamp", (1.5, 6.6, 8.5), watts=3600, color="#ffbf82", radius=1.3)
M.light("lamp", (-3.4, 7.6, 1.6), watts=260, color="#ff9d4f", radius=0.6)
reach[2] = min(reach[2], PY - PH / 2)
M.anchor("block", ((reach[0] + reach[1]) / 2, (reach[2] + reach[3]) / 2, 0), size=[round(reach[1] - reach[0], 3), round(reach[3] - reach[2], 3), 1])
M.finish()
