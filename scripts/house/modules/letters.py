"""The name of the house, sawn out of thick board, painted, and hung up in the
evening sky on long cords, like a mobile over a cot. Each letter is its own
part, so each one swings by itself."""
import sys, os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from kit import *
from mathutils.bvhtree import BVHTree

M = Module("letters", res=1024)
FONT = os.path.join(os.path.dirname(__file__), "..", "fonts", "GasoekOne-Regular.ttf")
CREAM = "#fff3da"
SIDES = ["#c8361f", "#e8a72e", "#1f8f86", "#e9684a", "#2f6f4e", "#2b5fa3"]
DEEP = 0.46      # how thick the board is
HOOK = 2.6       # from a letter's middle up to the point it swings about
reach = [1e9, -1e9, 1e9, -1e9]   # the block the words fill, without the cords


def outline(string, size, depth=DEEP, bevel=0.034):
    """A letter as a mesh around its own middle: vertices, faces."""
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.size, cu.extrude, cu.align_x, cu.align_y = string, size, depth / 2 - bevel, "LEFT", "BOTTOM_BASELINE"
    cu.bevel_depth, cu.bevel_resolution, cu.resolution_u = bevel, 1, 6
    cu.offset = -bevel * 0.6
    cu.font = bpy.data.fonts.load(FONT, check_existing=True)
    ob = bpy.data.objects.new("t", cu)
    bpy.context.scene.collection.objects.link(ob)
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    vs = [v.co.copy() for v in me.vertices]
    fs = [list(p.vertices) for p in me.polygons]
    bpy.data.objects.remove(ob)
    return vs, fs


def span(string, size):
    vs, _ = outline(string, size)
    return min(v.x for v in vs), max(v.x for v in vs)


def letter(name, ch, x, base, size, side, tilt, twist, z):
    vs, fs = outline(ch, size)
    x0, x1 = min(v.x for v in vs), max(v.x for v in vs)
    y0, y1 = min(v.y for v in vs), max(v.y for v in vs)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    vs = [Vector((v.x - cx, v.y - cy, v.z)) for v in vs]
    face, edge = [], []
    for f in fs:
        a, b, c = vs[f[0]], vs[f[1]], vs[f[2]]
        n = (b - a).cross(c - a)
        (face if n.length and abs(n.z) / n.length > 0.8 else edge).append(f)
    at = (x + cx, base + cy, z)
    top = BVHTree.FromPolygons(vs, fs)
    reach[0], reach[1] = min(reach[0], x + x0), max(reach[1], x + x1)
    reach[2], reach[3] = min(reach[2], base + y0), max(reach[3], base + y1)

    def height(u, w=0.0):
        hit = top.ray_cast(Vector((u, 9, w)), Vector((0, -1, 0)))
        return hit[0].y if hit[0] else None

    with M.part(name, origin=(at[0], at[1] + HOOK, z)):
        with M.at(at, (0, twist, tilt)):
            M.mesh(vs, face, "white_gloss", tint=CREAM, smooth=False)
            M.mesh(vs, edge, "white_gloss", tint=side, smooth=True)
            # two brass eyes and the cords
            w = (x1 - x0) / 2
            for s in (-0.52, 0.52):
                u = s * w
                y = height(u)
                if y is None:
                    continue
                M.cyl(0.016, 0.06, (u, y + 0.02, 0), "brass", seg=8)
                M.cyl(0.011, 9.0, (u, y + 4.52, 0), "cloth", seg=5, tint="#cdbb98", caps=False)
            snow(height, x0 - cx, x1 - cx)


def snow(height, a, b, deep=DEEP):
    """What has settled on the upper edges: soft loaves, thinner at the ends."""
    n = 46
    xs = [a + (b - a) * (i + 0.5) / n for i in range(n)]
    ys = [height(x) for x in xs]
    runs, run = [], []
    for i in range(n):
        ok = ys[i] is not None and (not run or abs(ys[i] - ys[run[-1]]) < 0.045)
        if ok:
            run.append(i)
        else:
            if len(run) > 4:
                runs.append(run)
            run = [i] if ys[i] is not None else []
    if len(run) > 4:
        runs.append(run)
    for r in runs:
        m, k = len(r), 9
        thick = 0.075 + 0.05 * M.rng.random()
        vs, fs = [], []
        ph, slow = M.rng.random() * 9, 0.10 + 0.08 * M.rng.random()
        for j, i in enumerate(r):
            t = j / (m - 1)
            end = min(1.0, math.sin(math.pi * min(max(t, 0.0), 1.0)) * 2.2) ** 0.5
            h = thick * end * (0.85 + 0.25 * math.sin(i * slow + ph) + 0.10 * math.sin(i * slow * 2.7 + ph * 2))
            for q in range(k):
                s = q / (k - 1) * 2 - 1
                arch = (1 - abs(s) ** 3.0)
                vs.append(Vector((xs[i], ys[i] - 0.012 + h * arch, s * (deep / 2 + 0.006))))
        for j in range(m - 1):
            for q in range(k - 1):
                p = j * k + q
                fs.append([p, p + 1, p + k + 1, p + k])
        M.mesh(vs, fs, "snow", smooth=True)


def word(prefix, string, x, base, size, z):
    pad = span("H", size)
    for i, ch in enumerate(string):
        dx = 0.0
        if i:
            before = span(string[:i] + "H", size)
            dx = before[1] - pad[1]
        dx += i * size * 0.035                      # a little air: these are things, not type
        letter(f"{prefix}{i}", ch, x + dx, base + M.rng.uniform(-0.05, 0.05), size,
               SIDES[(i * 5 + (0 if prefix == "a" else 2)) % len(SIDES)], M.rng.uniform(-2.2, 2.2), M.rng.uniform(-5, 5), z)


SIZE = 2.0
# each row hangs behind the one above it, so the cords pass clear
word("a", "Hugos", -15.2, 10.35, SIZE, 0.45)
word("b", "Lekstuga", -15.2, 8.05, SIZE, -0.12)

# the line under it, painted on a plank that hangs from the word above
PW, PH, PX, PY = 5.3, 0.72, -12.45, 6.95
with M.part("plank", origin=(PX, PY + HOOK, -0.5)):
    with M.at((PX, PY, -0.5), (0, 0, -1.1)):
        M.box((PW, PH, 0.11), (0, 0, 0), "white_wood", bevel=0.02, tint="#d8482c", grain="x")
        M.text("potentially fun", 0.60, (0, 0.015, 0.062), "white_gloss", depth=0.03, font=FONT, bevel=0.004, tint=CREAM)
        for s in (-1, 1):
            M.cyl(0.03, 0.02, (s * (PW / 2 - 0.18), PH / 2 - 0.13, 0.06), "brass", rot=(90, 0, 0), seg=12)
            M.cyl(0.010, 9.0, (s * (PW / 2 - 0.18), PH / 2 + 4.4, 0.0), "cloth", seg=5, tint="#cdbb98", caps=False)
        snow(lambda u, w=0.0: PH / 2, -PW / 2 + 0.03, PW / 2 - 0.03, deep=0.11)

# the house is a lamp too: warm from the right, a breath of it from below
M.light("lamp", (1.5, 6.6, 8.5), watts=3600, color="#ffbf82", radius=1.3)
M.light("lamp", (-3.4, 7.6, 1.6), watts=260, color="#ff9d4f", radius=0.6)
reach[2] = min(reach[2], PY - PH / 2)
M.anchor("block", ((reach[0] + reach[1]) / 2, (reach[2] + reach[3]) / 2, 0), size=[round(reach[1] - reach[0], 3), round(reach[3] - reach[2], 3), 1])
M.finish()
