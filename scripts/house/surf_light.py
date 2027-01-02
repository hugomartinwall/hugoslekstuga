"""
How the surfing room and the attic are laid out on their light maps.

kit.py leaves that to Blender (smart project), which sorts faces by the
direction they look. A box comes out well. A round leg comes out as six strips
with a seam between every two, a buttoned chair back as shreds, and whatever is
thinner than a texel as an island that no texel hits: it stays black, a line
along every board and a stripe down a leg.

Here a shape is unrolled the way it was made. A tube, a vase, a curtain and a
cushion are nets of quads, and a net is a rectangle. What is flat is laid flat.
What is thinner than a texel rides on the edge of its neighbour. What nobody
can see gets a third of the room, and small things get more than walls do. The
rectangles are packed on whole texels, each with an edging of its own light, so
nothing bleeds into its neighbour, and what is left over is filled too, so that
the small copies of the map that are used far away do not mix black into every
seam.

    better_light(M, finer={"founder_head": 2})      # before M.finish()
    better_light(M, sharp="key")                    # a room where the sun draws the lines

Nothing in here knows about these rooms: any module of the kit can use it.
"""

import ctypes
import math
import time
from collections import deque

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import kit

EDGE = math.cos(math.radians(50))  # at a sharper edge than this the light may jump
EDGING = 0.95  # texels of its own that a rectangle keeps round what lies in it
THIN = 1.1  # texels: narrower than this is an edge, not a side
SIDES = ((0, -1), (1, 0), (0, 1), (-1, 0))  # below, right, above, left

# where visitors stand: all along the open side, from a little under to well above
EYES = [Vector((14 * math.sin(math.radians(a)), y, 14 * math.cos(math.radians(a)))) for a in (-62, -40, -20, 0, 20, 40, 62) for y in (3.5, 6.0, 11.0)]


def better_light(M, finer=None, sharp="lamp"):
    """finer: part -> how many times more texels per metre than the rest.
    sharp: the light that gets the big map. The other three get half of it."""
    M._light_uvs = lambda: _lay_out(M, finer or {})
    M.bake = lambda draft=False, groups=None: _bake(M, draft, groups, sharp)


# ---------------------------------------------------------------- one mesh


class Net:
    """A mesh as faces that know their neighbours. A quad that was cut in two
    along its diagonal counts as a quad."""

    def __init__(self, ob, glass, leaf):
        me = ob.data
        self.ob, self.at = ob, ob.location
        n, get = len(me.polygons), me.polygons.foreach_get
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        self.co = co.reshape(-1, 3)
        first, area, smooth, normal = np.empty(n, np.int32), np.empty(n), np.empty(n, bool), np.empty(n * 3)
        get("loop_start", first), get("area", area), get("use_smooth", smooth), get("normal", normal)
        normal = normal.reshape(-1, 3)
        raw = [tuple(p.vertices) for p in me.polygons]
        self.corner = {}  # what the mesh calls the corners of each face
        halves = self._halves(raw, smooth)
        self.faces, parts = [], []
        for f, v in enumerate(raw):
            g = halves.get(f)
            if g is not None and g < f:
                continue
            if g is not None:
                # (a, b, c) and (c, b, d) are one quad: a b d c
                k = next(i for i in range(3) if v[i] not in raw[g])
                v = (v[k], v[(k + 1) % 3], next(q for q in raw[g] if q not in v), v[(k + 2) % 3])
            self.corner[len(self.faces)] = [(first[q] + i, w) for q in ((f,) if g is None else (f, g)) for i, w in enumerate(raw[q])]
            self.faces.append(v)
            parts.append((f, f if g is None else g))
        a, b = np.array(parts, dtype=np.int64).reshape(-1, 2).T
        two = a != b
        self.area, self.round = area[a] + area[b] * two, smooth[a]
        self.clear = [me.materials[me.polygons[int(f)].material_index].name in glass for f in a]
        self.leaf = [leaf[int(f)] for f in a]
        turn = normal[a] * area[a][:, None] + normal[b] * (area[b] * two)[:, None]
        self.normal = turn / np.maximum(np.linalg.norm(turn, axis=1), 1e-12)[:, None]
        self.edge = {}
        for f, v in enumerate(self.faces):
            for a, b in zip(v, (*v[1:], v[0])):
                self.edge[a, b] = f

    def _halves(self, raw, smooth):
        """Which two round triangles are one quad: they were written one after
        the other, a whole row of such pairs, or they share the longest side
        of both."""
        pairs, row = {}, []
        for f in range(len(raw) + 1):
            if f < len(raw) and len(raw[f]) == 3 and smooth[f]:
                row.append(f)
                continue
            two = list(zip(row[::2], row[1::2]))
            if len(row) % 2 == 0 and all(self._quad(raw[a], raw[b]) for a, b in two):
                pairs.update(two)
                pairs.update((b, a) for a, b in two)
            row = []
        edge, longest = {}, {}
        for f, v in enumerate(raw):
            if len(v) != 3 or not smooth[f] or f in pairs:
                continue
            side = sorted(((self.length(v[i], v[(i + 1) % 3]), v[i], v[(i + 1) % 3]) for i in range(3)), reverse=True)
            for _, a, b in side:
                edge[a, b] = f
            if side[0][0] > side[1][0] * 1.004:  # not the slices of a pie
                longest[f] = side[0][1:]
        for f, (a, b) in longest.items():
            g = edge.get((b, a))
            if g is not None and longest.get(g) == (b, a):
                pairs[f] = g
        return pairs

    def _quad(self, v, w):
        """They share a side, and are not two slices of the same pie."""
        both = [k for k in v if k in w]
        if len(both) != 2:
            return False
        side = self.length(*both)
        tips = [next(k for k in t if k not in both) for t in (v, w)]
        return not any(all(abs(self.length(k, tip) - side) < 0.01 * side for tip in tips) for k in both)

    def beside(self, f):
        """(the face on the other side, the edge between them)"""
        v = self.faces[f]
        for a, b in zip(v, (*v[1:], v[0])):
            g = self.edge.get((b, a))
            if g is not None and g != f:
                yield g, a, b

    def length(self, a, b):
        return float(np.linalg.norm(self.co[a] - self.co[b]))

    def width(self, f, a, b):
        """How far a face reaches from one of its edges."""
        return self.area[f] / max(self.length(a, b), 1e-9) * (2 if len(self.faces[f]) == 3 else 1)

    def bends(self, f, g):
        return float(self.normal[f] @ self.normal[g])


class Chart:
    """A piece of surface laid flat, in metres: where each corner goes."""

    def __init__(self, net, faces, loops, xy):
        self.net, self.faces, self.loops = net, faces, np.array(loops, np.int64)
        self.xy = np.array(xy, np.float64)
        self.xy -= self.xy.min(axis=0)
        self.size = self.xy.max(axis=0)
        self.area = float(net.area[faces].sum())


def _flat(net, faces):
    """Seen straight on, turned so that it takes the smallest box."""
    big = max(faces, key=lambda f: net.area[f])
    n = (net.normal[faces] * net.area[faces][:, None]).sum(axis=0)
    if not net.round[big] or np.linalg.norm(n) < 1e-9:
        n = net.normal[big]
    n = n / max(np.linalg.norm(n), 1e-9)
    v = net.faces[big]
    a, b = max(zip(v, (*v[1:], v[0])), key=lambda e: net.length(*e))
    u = net.co[b] - net.co[a]
    u = u - n * (u @ n)
    if np.linalg.norm(u) < 1e-9:
        u = np.cross(n, (1, 0, 0) if abs(n[0]) < 0.9 else (0, 1, 0))
    u = u / np.linalg.norm(u)
    w = np.cross(n, u)
    loops, pos = [], []
    for f in faces:
        for loop, k in net.corner[f]:
            loops.append(loop)
            pos.append(net.co[k])
    p = np.array(pos)
    p = np.stack([p @ u, p @ w], axis=1)
    if len(faces) > 1 or len(v) != 4:
        best = None
        for deg in range(0, 90, 6):
            c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
            q = p @ np.array([[c, -s], [s, c]])
            box = float(np.prod(np.ptp(q, axis=0) + 0.005))
            if best is None or box < best[0] * 0.98:
                best = (box, q)
        p = best[1]
    return Chart(net, faces, loops, p)


def _walk(net, seed, todo, thin):
    """Unroll a net of quads from one of them. face -> (column, row) and its
    corners from the lower left. A triangle is a quad with one side of no
    length: that is what the poles of a ball are made of. First as far as it is
    smooth, and then the folds that were left as holes in the middle of it."""
    place = {seed: ((0, 0), net.faces[seed])}
    taken = {(0, 0)}
    line = deque([seed])
    hole = None
    while line or hole is None:
        if not line:
            (c0, r0), (c1, r1) = (tuple(k(q) for q in zip(*taken)) for k in (min, max))
            hole = {(c, r) for c in range(c0, c1 + 1) for r in range(r0, r1 + 1)} - taken
            line.extend(place if hole else ())
            continue
        f = line.popleft()
        (col, row), q = place[f]
        for s, (dc, dr) in enumerate(SIDES):
            a, b = q[s], q[(s + 1) % 4]
            g = net.edge.get((b, a)) if a != b else None
            spot = (col + dc, row + dr)
            if g is None or g in place or g not in todo or spot in taken:
                continue
            if net.bends(f, g) < EDGE and min(net.width(f, a, b), net.width(g, a, b)) > thin and spot not in (hole or ()):
                continue
            v = net.faces[g]
            k = v.index(b)
            c = [0] * 4
            if len(v) == 4:
                for i in range(4):
                    c[(s + 2 + i) % 4] = v[(k + i) % 4]
            elif len(v) == 3:
                tip = next((i for i in range(4) if q[i] == q[(i + 1) % 4] and q[i] in (a, b)), None)
                if tip is None:
                    tip, k = s, (k + 2) % 3
                else:
                    k = v.index(q[tip])
                c[tip] = c[(tip + 1) % 4] = v[k]
                c[(tip + 2) % 4], c[(tip + 3) % 4] = v[(k + 1) % 3], v[(k + 2) % 3]
            else:
                continue
            place[g] = (spot, tuple(c))
            taken.add(spot)
            line.append(g)
    return place


def _biggest(have, w, h):
    """The biggest full rectangle in a net with holes: (c0, c1, r0, r1)."""
    best, at = -1, None
    X, Y = np.concatenate([[0], np.cumsum(w)]), np.concatenate([[0], np.cumsum(h)])
    rows, cols = have.shape
    top = np.zeros(cols, int)
    for r in range(rows):
        top = np.where(have[r], top + 1, 0)
        pile = []
        for c in range(cols + 1):
            t = top[c] if c < cols else 0
            start = c
            while pile and pile[-1][1] >= t:
                start, tall = pile.pop()
                size = (X[c] - X[start]) * (Y[r + 1] - Y[r + 1 - tall])
                if tall and size > best:
                    best, at = size, (start, c, r + 1 - tall, r + 1)
            pile.append((start, t))
    return at


def _rolled(net, place):
    """The unrolled net as one rectangle, or a few if it has the shape of a
    cross: columns as wide and rows as high as they are on average."""
    charts = []
    while place:
        cols, rows = [p[0][0] for p in place.values()], [p[0][1] for p in place.values()]
        c0, r0 = min(cols), min(rows)
        nc, nr = max(cols) - c0 + 1, max(rows) - r0 + 1
        have = np.zeros((nr, nc), bool)
        W, H, G = np.zeros((nr, nc)), np.zeros((nr, nc)), np.zeros((nr, nc))
        for f, ((c, r), q) in place.items():
            i = r - r0, c - c0
            low, right, up, left = (net.length(q[k], q[(k + 1) % 4]) for k in range(4))
            have[i] = True
            W[i] = (low + up) / 2 if low and up else max(low, up)
            H[i] = (left + right) / 2 if left and right else max(left, right)
            G[i] = net.area[f] + 1e-12
        w, h = (W * G).sum(axis=0) / np.maximum(G.sum(axis=0), 1e-12), (H * G).sum(axis=1) / np.maximum(G.sum(axis=1), 1e-12)
        full = float((have * w[None] * h[:, None]).sum()) / max(float(w.sum() * h.sum()), 1e-12)
        keep = place
        if full < 0.72:
            a, b, c, d = _biggest(have, w, h)
            keep = {f: p for f, p in place.items() if a <= p[0][0] - c0 < b and c <= p[0][1] - r0 < d}
        X, Y = np.concatenate([[0], np.cumsum(w)]), np.concatenate([[0], np.cumsum(h)])
        loops, xy = [], []
        for f, ((c, r), q) in keep.items():
            box = [(X[c - c0 + dx], Y[r - r0 + dy]) for dx, dy in ((0, 0), (1, 0), (1, 1), (0, 1))]
            for loop, k in net.corner[f]:
                at = [box[j] for j in range(4) if q[j] == k]
                loops.append(loop)
                xy.append((sum(p[0] for p in at) / len(at), sum(p[1] for p in at) / len(at)))
        charts.append(Chart(net, sorted(keep), loops, xy))
        place = {f: p for f, p in place.items() if f not in keep}
    return charts


def _charts(net, thin):
    """Every face of a mesh, in pieces that can be laid flat."""
    charts = []
    todo = {f for f, leaf in enumerate(net.leaf) if not leaf}  # a leaf is lit in the browser

    def spread(seed, ok):
        got, line = {seed}, deque([seed])
        while line:
            f = line.popleft()
            for g, a, b in net.beside(f):
                if g in todo and g not in got and ok(f, g, a, b):
                    got.add(g)
                    line.append(g)
        return got

    def smooth(f, g, a, b):
        return net.round[g] and (net.bends(f, g) > EDGE or min(net.width(f, a, b), net.width(g, a, b)) < thin)

    def lay_flat(some):
        """Around the biggest face first, as far as things look its way."""
        for seed in sorted(some, key=lambda f: -net.area[f]):
            if seed not in todo:
                continue
            got = spread(seed, lambda f, g, a, b: g in some and (net.bends(seed, g) > EDGE or (net.bends(seed, g) > -0.2 and net.width(g, a, b) < thin)))
            todo.difference_update(got)
            charts.append(_flat(net, sorted(got)))

    for seed in np.argsort(-net.area, kind="stable"):
        seed = int(seed)
        if seed not in todo or not net.round[seed]:
            continue
        some = spread(seed, smooth)
        faces = sorted(some)
        face_on = np.linalg.norm((net.normal[faces] * net.area[faces][:, None]).sum(axis=0)) / max(net.area[faces].sum(), 1e-12)
        if face_on > 0.93:
            todo.difference_update(some)
            charts.append(_flat(net, faces))
            continue
        for start in sorted((f for f in some if len(net.faces[f]) == 4), key=lambda f: -net.area[f]):
            if start not in todo:
                continue
            rolls = _rolled(net, _walk(net, start, some & todo, thin))
            if rolls[0].area < 0.2 * net.area[faces].sum():
                break  # no net after all: a stone, or what is left of one
            for c in rolls:
                todo.difference_update(c.faces)
            charts += rolls
        lay_flat(some & todo)
    lay_flat(set(todo))
    return charts


# ---------------------------------------------------------------- all of them


def _seen(charts):
    """Can a visitor see it? Spots all over each piece look for a way out."""
    verts, faces = [], []
    for net in {id(c.net): c.net for c in charts}.values():
        base = len(verts)
        verts += [Vector(v) + net.at for v in net.co]
        faces += [[base + k for k in f] for f, clear in zip(net.faces, net.clear) if not clear]
    tree = BVHTree.FromPolygons(verts, faces)
    eyes = [kit.to_blender(e) for e in EYES]

    dice = np.random.default_rng(3)

    def out(net, f):
        n, v = Vector(net.normal[f]), net.co[list(net.faces[f])]
        p = Vector(dice.dirichlet(np.ones(len(v))) @ v) + net.at + n * 0.003
        return any((e - p).dot(n) > 0 and tree.ray_cast(p, (e - p).normalized())[0] is None for e in eyes)

    for c in charts:
        share = c.net.area[c.faces] + 1e-12
        c.seen = any(out(c.net, f) for f in dice.choice(c.faces, 10 + min(90, int(c.area / 0.01)), p=share / share.sum()))


def _pack(sizes, res):
    """Tallest first, each as low as it will go. Works in pairs of texels, so
    that the maps of half the size have whole ones too. None if it is full."""
    n = res // 2
    top = np.zeros(n, np.int64)
    at = np.empty((len(sizes), 2), np.int64)
    order = sorted(range(len(sizes)), key=lambda i: (-sizes[i][1], -sizes[i][0]))
    for i in order:
        w, h = sizes[i]
        if w > n:
            return None
        most, span = top, 1
        while span < w:
            k = min(span, w - span)
            most = np.maximum(most[: len(most) - k], most[k:])
            span += k
        x = int(np.argmin(most))
        y = int(most[x])
        if y + h > n:
            return None
        at[i] = x, y
        top[x : x + w] = y + h
    return at * 2


def _texels(charts, s):
    """Whole pairs of texels for each, standing up: (sizes in pairs, turned)."""
    sizes, turned = [], []
    for c in charts:
        w, h = (max(2, round(k * s * c.finer / 2 + EDGING)) for k in c.size)
        turned.append(w > h)
        sizes.append((min(w, h), max(w, h)))
    return sizes, turned


def _lay_out(M, finer):
    obs = [o for o in M.objects if o["baked"]]
    if not obs:
        return False
    nets = [Net(o, {n for n, spec in M.specs.items() if spec.get("kind")}, M._thin(o)) for o in obs]
    s = 100.0
    for _ in range(2):
        charts = []
        for net in nets:
            k = finer.get(net.ob.name, 1.0)
            for c in _charts(net, THIN / (s * k)):
                small = min(c.size)
                c.finer = k * (1.5 if small < 0.05 else 1.25 if small < 0.15 else 1.0 if small < 0.7 else 0.85)
                charts.append(c)
        _seen(charts)
        for c in charts:
            c.finer *= 1 if c.seen else 0.35
        low, high = 20.0, 400.0
        while high / low > 1.01:
            mid = math.sqrt(low * high)
            low, high = (low, mid) if _pack(_texels(charts, mid)[0], M.res) is None else (mid, high)
        close, s = abs(low / s - 1) < 0.1, low
        if close:
            break
    sizes, turned = _texels(charts, s)
    at = _pack(sizes, M.res)
    M.light_charts = charts
    M.light_owner = np.full((M.res, M.res), -1, np.int32)
    for i, ((w, h), (x, y)) in enumerate(zip(sizes, at)):
        M.light_owner[y : y + h * 2, x : x + w * 2] = i
    layers = {id(n): np.zeros((len(n.ob.data.loops), 2), np.float32) for n in nets}
    for c, (w, h), t, p in zip(charts, sizes, turned, at):
        q = c.xy / np.maximum(c.size, 1e-9)
        q = q[:, ::-1] if t else q
        box = np.array([w, h]) * 2 - 2 * EDGING
        layers[id(c.net)][c.loops] = (p + EDGING + q * box) / M.res
    for net in nets:
        lm = net.ob.data.uv_layers.new(name="Light")
        lm.data.foreach_set("uv", layers[id(net)].ravel())
        net.ob.data.uv_layers.active = lm
    wall = sum(float(np.prod(np.array(z) * 2)) for z in sizes) / M.res**2
    print(f"[{M.name}] light map: {len(charts)} pieces, {sum(c.seen for c in charts)} of them in sight, {s:.0f} texels per metre, {wall:.0%} full")
    return True


# ---------------------------------------------------------------- the map


def _bake(M, draft, groups, sharp):
    """M.bake with two differences: the light named in `sharp` gets the large
    map, and the noise is taken out piece by piece, not across from one to the
    next. (It does not know of a lamp's `spares`.)"""
    t = time.time()
    if not M._light_uvs():
        return
    print(f"[{M.name}] light uvs in {time.time() - t:.0f}s")
    have = {L["group"] for L in M.lights} | {"sky", "key"}
    M.maps = {}
    for group, spp in (("lamp", 40), ("aux", 48), ("sky", 48), ("key", 32)):
        if group not in have or (groups and group not in groups):
            continue
        res = M.res if group == sharp else M.res // 2
        if draft:
            res, spp = res // 2, max(8, spp // 4)
        t = time.time()
        rgb, hit = _shoot(M, group, res, spp)
        M._save_map(group, _clean(M, rgb, hit))
        print(f"[{M.name}] {group} {res} @{spp} in {time.time() - t:.0f}s, peak {M.maps[group]:.2f}")


def _shoot(M, group, res, spp):
    """One map as it comes, noise and all, and which of its texels were hit."""
    M._cycles(spp)
    M._show((group,))
    img = bpy.data.images.new("bake_" + group, res, res, alpha=True, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    nodes = []
    for m in M.mat_objs.values():
        n = m.node_tree.nodes.new("ShaderNodeTexImage")
        n.image = img
        m.node_tree.nodes.active = n
        nodes.append((m, n))
    b = bpy.context.scene.render.bake
    b.use_pass_direct = b.use_pass_indirect = True
    b.use_pass_color = False
    b.margin = 0

    def light_on(some, away):
        """All of them as one, as the kit does it: for every piece that is baked
        the whole scene is set up again, with the garden round the house."""
        one = kit.as_one(some)
        for o in (*some, *away):
            o.hide_render = True
        bpy.ops.object.select_all(action="DESELECT")
        one.select_set(True)
        bpy.context.view_layer.objects.active = one
        bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, uv_layer="Light")
        got = np.empty(res * res * 4, np.float32)
        img.pixels.foreach_get(got)
        bpy.data.meshes.remove(one.data)
        for o in (*some, *away):
            o.hide_render = False
        return got.reshape(res, res, 4)[::-1]

    obs = [o for o in M.objects if o["baked"]]
    goes = [o for o in obs if o.get("moves")]
    px = np.zeros((res, res, 4), np.float32)
    # as in the kit: what stays is lit as if what `moves` were not there
    for some, away in (([o for o in obs if o not in goes], goes), (goes, [])):
        if some:
            got = light_on(some, away)
            px = np.where(got[..., 3:] > 0.5, got, px)
    for m, n in nodes:
        m.node_tree.nodes.remove(n)
    bpy.data.images.remove(img)
    return np.nan_to_num(np.clip(px[..., :3], 0, 1e3)), px[..., 3] > 0.5


def _clean(M, rgb, hit):
    """Take the noise out of a map. The denoiser would draw the light of one
    piece into the next, so it is told that each is painted its own colour."""
    k = M.res // rgb.shape[0]
    owner = M.light_owner[::k, ::k][::-1]
    paint = np.random.default_rng(5).uniform(0.35, 1.0, (len(M.light_charts) + 1, 3)).astype(np.float32)[owner]
    return _fill(_denoise(_fill(rgb, hit) * paint, paint) / paint, hit)


def _denoise(rgb, paint):
    """The same denoiser as kit.denoise, with an eye for the paint."""
    kit.denoise(np.zeros((16, 16, 3), np.float32))  # this one knows where the library is
    o = kit._oidn
    if o is None:
        return rgb
    P, N = ctypes.c_void_p, ctypes.c_size_t
    h, w, _ = rgb.shape
    pictures = {b"color": np.ascontiguousarray(rgb, np.float32), b"albedo": np.ascontiguousarray(paint, np.float32), b"output": np.zeros((h, w, 3), np.float32)}
    device = P(o.oidnNewDevice(1))
    o.oidnCommitDevice(device)
    f = P(o.oidnNewFilter(device, b"RT"))
    for name, a in pictures.items():
        o.oidnSetSharedFilterImage(f, name, a.ctypes.data_as(P), 3, N(w), N(h), N(0), N(0), N(0))
    o.oidnSetFilterBool(f, b"hdr", True)
    o.oidnCommitFilter(f)
    o.oidnExecuteFilter(f)
    said = ctypes.c_char_p()
    wrong = o.oidnGetDeviceError(device, ctypes.byref(said))
    o.oidnReleaseFilter(f)
    o.oidnReleaseDevice(device)
    if wrong:
        print("denoise:", said.value)
        return rgb
    return np.clip(pictures[b"output"], 0, None)


def _fill(rgb, own):
    """Give a texel that nobody owns the colour of its neighbours."""
    levels = []
    c, w = np.where(own[..., None], rgb, 0).astype(np.float32), own.astype(np.float32)
    while c.shape[0] > 1:
        levels.append((c, w))
        n = c.shape[0] // 2
        total = w.reshape(n, 2, n, 2).sum(axis=(1, 3))
        c = (c * w[..., None]).reshape(n, 2, n, 2, 3).sum(axis=(1, 3)) / np.maximum(total, 1e-9)[..., None]
        w = (total > 0).astype(np.float32)
    for fine, w in reversed(levels):
        c = np.where(w[..., None] > 0, fine, c.repeat(2, axis=0).repeat(2, axis=1))
    return c
