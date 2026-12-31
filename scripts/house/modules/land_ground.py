"""
What a landscape needs on top of the kit's bench (used by land.py):

* noise that takes whole arrays, and a mesher that puts triangles where the
  detail is: fine under a footprint, coarse in the far meadow
* light-map room dealt out by hand. The snow and the cut earth are two sheets
  of hundreds of square metres and get a zone each; everything else, some
  twenty thousand small faces, shares the third. Blender's own packer leaves
  that zone nearly empty (its margin is a share of the map, and there are
  thousands of pieces), so here tubes and turned things are slit open and laid
  flat, and everything is packed on a grid of whole texels.
* a cleaner for the baked maps that knows where one thing ends and the next
  begins, so that a white trunk is not smeared with the black beside it.
* scales: every closed shape is weighed as it comes in, and turned if its
  volume is negative. A preview shows both sides of a face, but the bake and the
  browser know only the front (and the kit winds its tubes inward). Sheets
  weigh nothing; for those, --fronts paints every back magenta.
* stand-ins: a plain house and trees that shade the snow while it is baked,
  and are thrown away before the export.
"""

import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
from mathutils.kdtree import KDTree

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import kit  # noqa: E402
from kit import Module, srgb, to_blender  # noqa: E402

# ---------------------------------------------------------------- numbers

_P = np.random.default_rng(3).permutation(256)
_P = np.concatenate([_P, _P])


def noise(x, y=0.0, seed=0):
    """Gradient noise, about -1..1, one feature per unit. Takes arrays."""
    x = np.asarray(x, float) + seed * 17.317
    y = np.asarray(y, float) + seed * 9.771
    xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
    xf, yf = x - xi, y - yi
    u = xf * xf * xf * (xf * (xf * 6 - 15) + 10)
    v = yf * yf * yf * (yf * (yf * 6 - 15) + 10)

    def g(ix, iy, dx, dy):
        a = _P[_P[ix & 255] + (iy & 255)] * (2 * np.pi / 256)
        return np.cos(a) * dx + np.sin(a) * dy

    a = g(xi, yi, xf, yf) * (1 - u) + g(xi + 1, yi, xf - 1, yf) * u
    b = g(xi, yi + 1, xf, yf - 1) * (1 - u) + g(xi + 1, yi + 1, xf - 1, yf - 1) * u
    return (a * (1 - v) + b * v) * 1.5


def fbm(x, y=0.0, seed=0, octaves=3):
    out, amp = 0.0, 1.0
    for o in range(octaves):
        out = out + amp * noise(np.asarray(x) * 2**o, np.asarray(y) * 2**o, seed + o * 5)
        amp *= 0.5
    return out / 1.6


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def curve(pts, step=0.15):
    """Catmull-Rom through 2D points, resampled every `step` metres."""
    P = np.asarray(pts, float)
    P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for t in np.linspace(0, 1, 40, endpoint=False):
            out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t**2 + (3 * p1 - p0 - 3 * p2 + p3) * t**3))
    out = np.array(out + [P[-2]])
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(out, axis=0).T))])
    q = np.linspace(0, s[-1], max(2, round(s[-1] / step) + 1))
    return np.stack([np.interp(q, s, out[:, 0]), np.interp(q, s, out[:, 1])], 1)


def along(line, x, y):
    """For points x, y: the distance to a polyline, signed (left +), and how
    far along it the nearest point is."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    a, b = line[:-1], line[1:]
    seg = b - a
    ln = np.hypot(seg[:, 0], seg[:, 1])
    acc = np.concatenate([[0], np.cumsum(ln)])[:-1]
    px, py = x.ravel()[:, None] - a[:, 0], y.ravel()[:, None] - a[:, 1]
    t = np.clip((px * seg[:, 0] + py * seg[:, 1]) / ln**2, 0, 1)
    ex, ey = px - t * seg[:, 0], py - t * seg[:, 1]
    d = np.hypot(ex, ey)
    k = d.argmin(1)
    i = np.arange(len(k))
    side = np.sign(seg[k, 0] * py[i, k] - seg[k, 1] * px[i, k])
    return (d[i, k] * side).reshape(x.shape), (acc[k] + t[i, k] * ln[k]).reshape(x.shape)


def offset(line, d):
    """A polyline moved sideways by d (left +)."""
    t = np.gradient(line, axis=0)
    t /= np.hypot(t[:, 0], t[:, 1])[:, None]
    return line + np.stack([-t[:, 1], t[:, 0]], 1) * np.asarray(d).reshape(-1, 1)


# ---------------------------------------------------------------- the mesher


class Mesher:
    """Collects points and crisp lines in the plane, fills the rest with a
    jittered lattice of the wanted spacing, and triangulates the lot."""

    def __init__(self, box, spacing, seed=5):
        self.box, self.spacing = box, spacing
        self.rng = np.random.default_rng(seed)
        self.pts, self.edges, self.gaps = [], [], []

    def add(self, pts, line=False, closed=False, keep=None):
        """Points that must be there. line: keep the edges between them."""
        n = len(self.pts)
        pts = np.asarray(pts, float).reshape(-1, 2)
        ok = np.ones(len(pts), bool) if keep is None else np.asarray(keep, bool)
        idx = np.cumsum(ok) - 1 + n
        self.pts.extend(map(tuple, pts[ok]))
        if line:
            for i in range(len(pts) - (0 if closed else 1)):
                j = (i + 1) % len(pts)
                if ok[i] and ok[j]:
                    self.edges.append((int(idx[i]), int(idx[j])))

    def rings(self, at, yaw, half, rings, seg):
        """Concentric ellipses round a point: a footprint, a hollow."""
        c, s = math.cos(yaw), math.sin(yaw)
        for k, q in enumerate(rings):
            if q == 0:
                self.add([at])
                continue
            a = np.arange(seg) / seg * 2 * np.pi + k * np.pi / seg
            u, v = np.cos(a) * half[0] * q, np.sin(a) * half[1] * q
            self.add(np.stack([at[0] + u * c - v * s, at[1] + u * s + v * c], 1))

    def build(self, inside, fill=0.62):
        x0, x1, y0, y1 = self.box
        levels, bg = {}, []
        # every level of the lattice keeps only the points that want its pitch
        h0, step = 0.02, 1.32
        lo = int(np.floor(np.log(self.spacing_min() / h0) / np.log(step))) - 1
        for lv in range(max(lo, 0), 18):
            h = h0 * step**lv
            nx, ny = int((x1 - x0) / h) + 2, int((y1 - y0) / (h * 0.866)) + 2
            if nx * ny > 900000:
                continue
            i, j = np.meshgrid(np.arange(nx), np.arange(ny))
            x = x0 + (i + (j % 2) * 0.5) * h + self.rng.uniform(-0.22, 0.22, i.shape) * h
            y = y0 + j * h * 0.866 + self.rng.uniform(-0.22, 0.22, i.shape) * h
            x, y = x.ravel(), y.ravel()
            want = np.round(np.log(np.maximum(self.spacing(x, y), h0) / h0) / np.log(step))
            m = want == lv
            if m.any():
                bg.append(np.stack([x[m], y[m], np.full(m.sum(), h)], 1))
        bg = np.concatenate(bg)
        if self.pts:
            kd = KDTree(len(self.pts))
            for i, p in enumerate(self.pts):
                kd.insert((p[0], p[1], 0), i)
            kd.balance()
            near = np.array([kd.find((p[0], p[1], 0))[2] for p in bg])
            bg = bg[near > bg[:, 2] * fill]
        allp = self.pts + [(p[0], p[1]) for p in bg]
        r = delaunay_2d_cdt([Vector(p) for p in allp], self.edges, [], 0, 1e-5, False)
        v = np.array([(q[0], q[1]) for q in r[0]])
        f = np.array([t for t in r[2] if len(t) == 3], int)
        a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
        area = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
        f[area < 0] = f[area < 0][:, ::-1]
        mid = (a + b + c) / 3
        f = f[inside(mid[:, 0], mid[:, 1]) & (np.abs(area) > 1e-7)]
        return v, f

    def spacing_min(self):
        x0, x1, y0, y1 = self.box
        gx, gy = np.meshgrid(np.linspace(x0, x1, 200), np.linspace(y0, y1, 120))
        lo = float(self.spacing(gx.ravel(), gy.ravel()).min())
        return min(lo, 0.03)


def in_poly(poly, x, y):
    x, y = np.asarray(x), np.asarray(y)
    res = np.zeros(x.shape, bool)
    n = len(poly)
    for i in range(n):
        (ax, ay), (bx, by) = poly[i], poly[(i + 1) % n]
        c = ((ay > y) != (by > y)) & (x < (bx - ax) * (y - ay) / ((by - ay) or 1e-12) + ax)
        res ^= c
    return res


def compact(v, f):
    """Only the vertices these faces use, renumbered."""
    used = np.unique(f)
    new = np.full(len(v), -1)
    new[used] = np.arange(len(used))
    return used, new[f]


# ---------------------------------------------------------------- laying light flat


def _slit(p, r):
    """A tube, a turned thing or a ribbon cut open along its length: its size
    in metres, (face, corners 0..1) for its sides, and its lids if they show."""
    cols, closed = r["grid"]
    V = np.array([tuple(v) for v in p.verts[r["va"] : r["vb"]]])
    rows = len(V) // cols
    Q = V[: rows * cols].reshape(rows, cols, 3)
    round_ = np.linalg.norm((np.roll(Q, -1, 1) - Q) if closed else np.diff(Q, axis=1), axis=2).sum(1)
    step = np.linalg.norm(np.diff(Q, axis=0), axis=2).mean(1)
    if len(V) > rows * cols:
        step = np.append(step, np.linalg.norm(V[rows * cols] - Q[-1].mean(0)))
    s = np.concatenate([[0], np.cumsum(step)])
    long = max(s[-1], 1e-6)
    sides, lids = [], []
    for f in range(r["a"], r["b"]):
        i = [k - r["va"] for k in p.faces[f]]
        row = [k // cols for k in i]
        if len(i) == cols > 3 and min(row) == max(row) < rows and round_[row[0]] > 0.11:  # a lid as wide as a thumb
            a = [2 * math.pi * (k % cols) / cols for k in i]
            lids.append((f, [(0.5 + 0.5 * math.cos(q), 0.5 + 0.5 * math.sin(q)) for q in a], round_[row[0]] / math.pi))
            continue
        c = [k % cols if k < rows * cols else None for k in i]
        known = [q for q in c if q is not None]
        if closed and max(known) - min(known) > cols / 2:
            c = [None if q is None else q + cols if q < cols / 2 else q for q in c]
            known = [q for q in c if q is not None]
        mid = sum(known) / len(known)
        n = cols if closed else cols - 1
        sides.append((f, [((mid if q is None else q) / n, s[min(w, len(s) - 1)] / long) for q, w in zip(c, row)]))
    return (max(round_.max(), 1e-4), long), sides, lids


def _normal(v):
    return sum(((v[i] - v[0]).cross(v[i + 1] - v[0]) for i in range(1, len(v) - 1)), Vector())


def _weight(verts, faces, ring):
    """The volume of a closed shape (or of a tube with open ends, or a dome) in
    proportion to its skin: below nought it is inside out. A sheet weighs nothing."""
    v = [Vector(p) for p in verts]
    if not ring:
        spot = [(round(p.x, 5), round(p.y, 5), round(p.z, 5)) for p in v]  # seams count as shut
        edges = {}
        for f in faces:
            for a, b in zip(f, (*f[1:], f[0])):
                if spot[a] != spot[b]:
                    e = (spot[a], spot[b]) if spot[a] < spot[b] else (spot[b], spot[a])
                    edges[e] = edges.get(e, 0) + 1
        if len(faces) < 4 or any(n % 2 for n in edges.values()):
            return 0.0
    mid = sum(v, Vector()) / len(v)
    skin = sum(_normal([v[i] for i in f]).length for f in faces) / 2
    return sum((v[f[0]] - mid).dot((v[f[i]] - mid).cross(v[f[i + 1]] - mid)) for f in faces for i in range(1, len(f) - 1)) / 6 / max(skin, 1e-9) ** 1.5


def _islands(me, L):
    """The pieces Blender's unfolding fell into: size in metres, corners, where
    each lies on the piece (0..1), and one of its faces."""
    first, count = L["first"], L["count"]
    faces = np.nonzero(L["plain"])[0]
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers["Light"].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2).astype(float)
    vert = np.empty(len(me.loops), int)
    me.loops.foreach_get("vertex_index", vert)
    area = np.empty(len(me.polygons))
    me.polygons.foreach_get("area", area)
    up = list(range(len(me.polygons)))

    def root(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i

    seen, key = {}, np.round(uv * 2**21).astype(int)
    for f in faces.tolist():
        for c in range(first[f], first[f] + count[f]):
            k = (int(vert[c]), int(key[c, 0]), int(key[c, 1]))
            o = seen.setdefault(k, f)
            if o != f:
                up[root(f)] = root(o)
    group = {}
    for f in faces.tolist():
        group.setdefault(root(f), []).append(f)
    for fs in group.values():
        corners = np.concatenate([np.arange(first[f], first[f] + count[f]) for f in fs])
        q = uv[corners]
        flat = 0.0
        for f in fs:
            c = uv[first[f] : first[f] + count[f]]
            d = np.roll(c, -1, 0)
            flat += abs((c[:, 0] * d[:, 1] - d[:, 0] * c[:, 1]).sum()) / 2
        lo, hi = q.min(0), q.max(0)
        k = math.sqrt(area[fs].sum() / flat) if flat > 1e-14 else 0.0
        yield (hi - lo) * k, corners, (q - lo) / np.maximum(hi - lo, 1e-9), fs[0]


def _pack(size, order, wide):
    """Each piece in turn goes where the pile is lowest. Neighbours in the
    order stay neighbours in the map. Returns the places and the height."""
    pile = np.zeros(wide, int)
    spot = np.zeros((len(size), 2), int)
    for i in order:
        w, h = size[i]
        top = np.lib.stride_tricks.sliding_window_view(pile, w).max(1) if w > 1 else pile
        x = int(top.argmin())
        spot[i] = x, top[x]
        pile[x : x + w] = top[x] + h
    return spot, int(pile.max())


def _calm(a, lab, ok, rounds):
    """A small blur that stays within one piece and fills what it can reach."""
    w = ok.astype(np.float32)
    v = a.astype(np.float32) * w[..., None]

    def gather(own):
        sw, sv = w * own, v * own
        for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            k = 2.0 if 0 in (dy, dx) else 1.0
            here = (slice(max(-dy, 0), lab.shape[0] - max(dy, 0)), slice(max(-dx, 0), lab.shape[1] - max(dx, 0)))
            there = (slice(max(dy, 0), lab.shape[0] - max(-dy, 0)), slice(max(dx, 0), lab.shape[1] - max(-dx, 0)))
            m = k * ((lab[here] == lab[there]) & (lab[here] > 0)) * w[there]
            sw[here] += m
            sv[here] += v[there] * (m > 0)[..., None] * k
        return sw, sv / np.maximum(sw, 1e-9)[..., None]

    # one ray in a thousand finds the lamp, and leaves a spark: not a second time
    sw, round_it = gather(0)
    spark = (sw > 3) & (v.max(2) > 2.5 * round_it.max(2) + 0.02)
    v = np.where(spark[..., None], round_it, v)
    for _ in range(rounds):
        sw, v = gather(4)
        w = (sw > 0).astype(np.float32)
    return v, w > 0


def plug(a, ok):
    """Holes take the colour of what lies round them, so that nothing beside a
    hole is ever darkened by it, not even far away where the map is blurred."""
    if ok.all() or min(ok.shape) < 2:
        return a
    h, w = ok.shape
    m = ok.astype(np.float32)
    s = m.reshape(h // 2, 2, w // 2, 2).sum((1, 3))
    c = (a * m[..., None]).reshape(h // 2, 2, w // 2, 2, 3).sum((1, 3)) / np.maximum(s, 1e-9)[..., None]
    return np.where(ok[..., None], a, plug(c, s > 0).repeat(2, 0).repeat(2, 1))


# ---------------------------------------------------------------- the bench


CELLS = 512  # the atlas is dealt out in cells: 4 texels wide, 1 on a phone's smallest map


class Land(Module):
    # name -> the zone's rectangle in the atlas, in cells (from the bottom left)
    ZONES = {"snow": (0, 336, 512, 176), "cut": (0, 212, 512, 124), "small": (0, 0, 512, 212)}

    def __init__(self, name, **k):
        self.zone, self.maker, self.fine = "small", "", {}  # fine: maker -> how much sharper than the rest its light is
        self.made, self.softs, self.extras, self.turned, self._grid, self._tube, self.group = {}, {}, [], {}, None, False, ""
        self.looking = "--preview" in sys.argv
        super().__init__(name, **k)

    def mesh(self, verts, faces, mat, uvs=None, luv=None, soft=False, grid=None, look=None, **k):
        """As the kit's, but every piece remembers how its light is laid out.
        luv: one (u, v) per vertex, 0..1 within the zone, for the two sheets.
        grid: (columns, closed): the vertices are rows round a tube, or along a
        ribbon; one more at the end is its tip.
        soft: no crease anywhere, however steep (snow, earth, dough).
        look: which way a sheet faces, in the house: it is turned if it does not."""
        p = self._part
        n, v = len(p.faces), len(p.verts)
        tube, self._tube = self._tube, False
        grid, self._grid = grid or self._grid, None
        if luv is None and _weight(verts, faces, grid is not None and grid[1]) < (0 if tube else -0.004):
            faces, uvs = [f[::-1] for f in faces], uvs and [q[::-1] for q in uvs]
            if not tube:
                self.turned[self.maker] = self.turned.get(self.maker, 0) + 1
        super().mesh(verts, faces, mat, uvs=uvs, **k)
        if look is not None:
            to = Vector(look)
            if sum(_normal([p.verts[i] for i in f]).dot(to) for f in p.faces[n:]) < 0:
                for q in (p.faces, p.uvs, p.tints):
                    q[n:] = [e[::-1] for e in q[n:]]
        self.made.setdefault(p.name, []).append(dict(a=n, b=len(p.faces), va=v, vb=len(p.verts), zone=self.zone, who=self.maker, grid=grid, luv=luv))
        if soft:
            self.softs.setdefault(p.name, []).append((n, len(p.faces)))

    def tube(self, pts, r, mat, seg=8, **k):
        self._grid, self._tube = (seg, True), True
        super().tube(pts, r, mat, seg=seg, **k)

    def lathe(self, profile, at, mat, seg=28, arc=360, **k):
        self._grid = (seg, True) if arc >= 360 else (seg + 1, False)
        if arc >= 360 and tuple(k.get("rot", (0, 0, 0))) == (0, 0, 0):
            k["rot"] = (0, 180, 0)  # the kit's seam is in front; ours is round the back
        super().lathe(profile, at, mat, seg=seg, arc=arc, **k)

    def build(self):
        super().build()
        for o in self.objects:
            me = o.data
            if o.name not in self.softs or "sharp_edge" not in me.attributes:
                continue
            first, count = np.empty(len(me.polygons), int), np.empty(len(me.polygons), int)
            me.polygons.foreach_get("loop_start", first)
            me.polygons.foreach_get("loop_total", count)
            edge = np.empty(len(me.loops), int)
            me.loops.foreach_get("edge_index", edge)
            sharp = np.empty(len(me.edges), bool)
            me.attributes["sharp_edge"].data.foreach_get("value", sharp)
            for a, b in self.softs[o.name]:
                sharp[edge[first[a] : first[b - 1] + count[b - 1]]] = False
            me.attributes["sharp_edge"].data.foreach_set("value", sharp)
            me.update()

    def _material(self, name):
        """Ice and glass. The kit makes both clear, so their light maps would
        be black; ice is baked as a pale solid. While looking, both get enough
        body to be judged."""
        m = super()._material(name)
        kind = self.specs[name].get("kind")
        if self.specs[name].get("lit"):  # glows a little, but takes light like anything else
            nt = m.node_tree
            out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
            dif = next(n for n in nt.nodes if n.type == "BSDF_DIFFUSE")
            last = dif
            if self.looking:
                last = nt.nodes.new("ShaderNodeAddShader")
                nt.links.new(dif.outputs[0], last.inputs[0])
                nt.links.new(next(n for n in nt.nodes if n.type == "EMISSION").outputs[0], last.inputs[1])
            nt.links.new(last.outputs[0], out.inputs[0])
        if kind == "ice" or (kind == "glass" and self.looking):
            nt = m.node_tree
            out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
            dif, trl, mix = (nt.nodes.new(t) for t in ("ShaderNodeBsdfDiffuse", "ShaderNodeBsdfTranslucent", "ShaderNodeMixShader"))
            c = (*srgb(self.specs[name].get("color", "#cfeaf5")), 1)
            dif.inputs[0].default_value = trl.inputs[0].default_value = c
            mix.inputs[0].default_value = 0.35 if self.looking else 0.0
            nt.links.new(dif.outputs[0], mix.inputs[1])
            nt.links.new(trl.outputs[0], mix.inputs[2])
            last = mix
            if kind == "glass":
                last = nt.nodes.new("ShaderNodeMixShader")
                last.inputs[0].default_value = 0.22
                tr = next(n for n in nt.nodes if n.type == "BSDF_TRANSPARENT")
                nt.links.new(tr.outputs[0], last.inputs[1])
                nt.links.new(mix.outputs[0], last.inputs[2])
            nt.links.new(last.outputs[0], out.inputs[0])
        if "--fronts" in sys.argv:
            nt = m.node_tree
            out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
            was = out.inputs[0].links[0].from_socket
            geo, eye, both, mix, glow = (nt.nodes.new(t) for t in ("ShaderNodeNewGeometry", "ShaderNodeLightPath", "ShaderNodeMath", "ShaderNodeMixShader", "ShaderNodeEmission"))
            glow.inputs[0].default_value, glow.inputs[1].default_value, both.operation = (1, 0, 1, 1), 3, "MULTIPLY"
            nt.links.new(geo.outputs["Backfacing"], both.inputs[0])
            nt.links.new(eye.outputs["Is Camera Ray"], both.inputs[1])
            nt.links.new(both.outputs[0], mix.inputs[0])
            nt.links.new(was, mix.inputs[1])
            nt.links.new(glow.outputs[0], mix.inputs[2])
            nt.links.new(mix.outputs[0], out.inputs[0])
        return m

    # ------------------------------------------------ light-map layout

    def _light_uvs(self):
        obs = [o for o in self.objects if o["baked"]]
        lay = {}  # object -> per corner: its piece, and where on it (0..1)
        pieces, who = [], []  # per piece: metres wide and high; closed round?; maker
        for o in obs:
            me = o.data
            lm = me.uv_layers.new(name="Light")
            me.uv_layers.active = lm
            me.uv_layers.active_index = [u.name for u in me.uv_layers].index("Light")
            first, count = np.empty(len(me.polygons), int), np.empty(len(me.polygons), int)
            me.polygons.foreach_get("loop_start", first)
            me.polygons.foreach_get("loop_total", count)
            assert self.made[o.name][-1]["b"] == len(me.polygons), f"{o.name}: faces were dropped"
            lay[o.name] = dict(first=first, count=count, piece=np.full(len(me.loops), -1), at=np.zeros((len(me.loops), 2)), plain=np.zeros(len(me.polygons), bool))
        # tubes, turned things and ribbons are slit open and laid flat
        for o in obs:
            L, p = lay[o.name], self.parts[o.name]
            for r in self.made[o.name]:
                if r["luv"] is not None:
                    continue
                if r["grid"] is None:
                    L["plain"][r["a"] : r["b"]] = True
                    continue
                size, rows, lids = _slit(p, r)
                for f, uv in rows:
                    L["piece"][L["first"][f] : L["first"][f] + len(uv)] = len(pieces)
                    L["at"][L["first"][f] : L["first"][f] + len(uv)] = uv
                pieces.append((*size, r["grid"][1]))
                who.append(r["who"])
                for f, uv, d in lids:
                    L["piece"][L["first"][f] : L["first"][f] + len(uv)] = len(pieces)
                    L["at"][L["first"][f] : L["first"][f] + len(uv)] = uv
                    pieces.append((d, d, False))
                    who.append(r["who"])
        # all else is unfolded by Blender, and then taken out of its hands
        todo = [o for o in obs if lay[o.name]["plain"].any()]
        bpy.context.tool_settings.mesh_select_mode = (False, False, True)
        bpy.ops.object.select_all(action="DESELECT")
        for o in todo:
            me = o.data
            me.vertices.foreach_set("select", [False] * len(me.vertices))
            me.edges.foreach_set("select", [False] * len(me.edges))
            me.polygons.foreach_set("select", lay[o.name]["plain"].tolist())
            o.select_set(True)
        if todo:
            bpy.context.view_layer.objects.active = todo[0]
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0, area_weight=0.6, correct_aspect=False, scale_to_bounds=False)
            bpy.ops.object.mode_set(mode="OBJECT")
        for o in todo:
            L = lay[o.name]
            maker = np.empty(len(o.data.polygons), object)
            for r in self.made[o.name]:
                maker[r["a"] : r["b"]] = r["who"]
            for size, corners, at, f in _islands(o.data, L):
                L["piece"][corners], L["at"][corners] = len(pieces), at
                pieces.append((*size, False))
                who.append(maker[f])
        # pack: as sharp as the room allows
        x0, y0, W, H = self.ZONES["small"]
        P = np.array([p[:2] for p in pieces]) * np.array([self.fine.get(w, 1.0) for w in who])[:, None]
        ring = np.array([p[2] for p in pieces])
        turn = P[:, 0] > P[:, 1]  # all stand on end
        P[turn] = P[turn][:, ::-1]
        order = {w: i for i, w in enumerate(dict.fromkeys(who))}
        place = np.array([order[w] for w in who])

        def deal(d):
            s = np.maximum(np.round(P * d), 1).astype(int)
            thick = ring & (P[:, 0] > 0.05)
            s[thick & ~turn, 0] = np.maximum(s[thick & ~turn, 0], 2)
            s = np.minimum(s, (W // 2, H))
            return s, *_pack(s, np.lexsort((-s[:, 0], -s[:, 1], place, s[:, 1] < 34)), W)  # the trunks first, then thing by thing

        lo, hi = 2.0, 90.0
        for _ in range(9):
            d = math.sqrt(lo * hi)
            lo, hi = (d, hi) if deal(d)[2] <= H else (lo, d)
        size, spot, tall = deal(lo)
        assert tall <= H, "the small things do not fit"
        self.rects = np.concatenate([spot + (x0, y0), size], 1)
        self.open_air = np.array([w in self.outdoors for w in who])
        self.in_caves = np.array([w in self.indoors for w in who])
        self.rounds = [(i, bool(turn[i])) for i in np.nonzero(ring)[0]]
        print(f"  light: {len(pieces)} pieces, {lo * self.res / CELLS:.0f} texels a metre, {size.prod(1).sum() / (W * H) * 100:.0f}% of the room used")
        # write it down; a piece keeps a quarter of a cell from its neighbours
        self.corners = []
        edge = 0.19
        for o in obs:
            me, L = o.data, lay[o.name]
            uv = np.zeros((len(me.loops), 2))
            m = L["piece"] >= 0
            q = L["piece"][m]
            t = np.where(turn[q][:, None], L["at"][m][:, ::-1], L["at"][m])
            uv[m] = (self.rects[q, :2] + edge + t * (self.rects[q, 2:] - 2 * edge)) / CELLS
            for r in self.made[o.name]:
                if r["luv"] is None:
                    continue
                zx, zy, zw, zh = self.ZONES[r["zone"]]
                q = np.array([r["luv"][i - r["va"]] for f in self.parts[o.name].faces[r["a"] : r["b"]] for i in f])
                n = L["first"][r["a"]]
                uv[n : n + len(q)] = (q * (zw - 1, zh - 1) + (zx + 0.5, zy + 0.5)) / CELLS
            me.uv_layers["Light"].data.foreach_set("uv", uv.astype(np.float32).ravel())
            self.corners.append((L["first"], L["count"], uv))
        self._texels = {}
        return True

    # ------------------------------------------------ cleaning the maps

    outdoors = ()  # makers whose things stand under the open sky
    indoors = ()  # and those who live in a hole with a lamp

    def bake(self, *a, **k):
        self._oidn, kit.denoise = kit.denoise, self.settle
        try:
            super().bake(*a, **k)
        finally:
            kit.denoise = self._oidn

    def _show(self, groups):
        super()._show(groups)
        self.group = groups[0] if len(groups) == 1 else ""

    def texels(self, n):
        """For a map n texels wide, top row first: whose each one is (0: the
        sheets' or nobody's), and whether anything is drawn on it."""
        if n not in self._texels:
            from PIL import Image, ImageDraw

            k = n / CELLS
            lab = np.zeros((n, n), np.int32)
            for i, (x, y, w, h) in enumerate(self.rects):
                lab[int(y * k) : int((y + h) * k), int(x * k) : int((x + w) * k)] = i + 1
            im = Image.new("L", (n, n))
            d = ImageDraw.Draw(im)
            for first, count, uv in self.corners:
                q = uv * n - 0.5
                for a, c in zip(first.tolist(), count.tolist()):
                    d.polygon([tuple(p) for p in q[a : a + c].tolist()], fill=255)
            self._texels[n] = lab[::-1], np.asarray(im)[::-1] > 0
        return self._texels[n]

    def join(self, a):
        """What was slit open to lie flat meets itself again at the slit: its
        two edges are brought to the same light, or one sees the cut."""
        n = a.shape[0]
        k = n / CELLS
        for i, turned in self.rounds:
            x, y, w, h = self.rects[i]
            b = a[n - int((y + h) * k) : n - int(y * k), int(x * k) : int((x + w) * k)]
            b = b if turned else b.transpose(1, 0, 2)  # round it first, along it second
            d = b.shape[0] // 5
            if d:
                f = (0.5 * (1 - np.arange(d) / d))[:, None, None]
                one, other = b[:d].copy(), b[::-1][:d].copy()
                b[:d] = one * (1 - f) + other * f
                b[::-1][:d] = other * (1 - f) + one * f

    def settle(self, a):
        """In place of the kit's denoiser. The two sheets go through it as
        ever, but with their holes filled first. The small things are averaged
        with their own neighbours only, never with the next thing's."""
        n = a.shape[0]
        lab, ok = self.texels(n)
        ok = ok.copy()
        black = a.max(2) < 1e-5
        if self.group in ("sky", "key"):  # a black spot under the open sky is a spot that is buried
            ok &= ~(np.concatenate([[False], self.open_air])[lab] & black)
        if self.group == "lamp":  # and so it is in a room with a lamp on, unless the whole thing is dark
            ok &= ~(np.concatenate([[False], self.in_caves])[lab] & black)
            some = np.zeros(len(self.rects) + 1, bool)
            some[np.unique(lab[ok])] = True
            ok |= (lab > 0) & ~some[lab]
        r = n - math.ceil((self.ZONES["small"][1] + self.ZONES["small"][3]) * n / CELLS)
        big = np.concatenate([[False], self.rects[:, 2:].min(1) >= 6])[lab[r:]]
        soft, ok1 = _calm(a[r:], lab[r:], ok[r:], 2 if n >= 1024 else 1)
        more, _ = _calm(soft, lab[r:], ok1, 4 if n >= 1024 else 1)
        soft = np.where(big[..., None], more, soft)
        whole = np.concatenate([a[:r], soft])
        self.join(whole)
        whole = plug(whole, np.concatenate([ok[:r], ok1]))
        if self.group == "lamp":  # right beside a flame it is white in any case: keep the scale for the dusk
            m = whole.max(2, keepdims=True)
            whole = whole * np.where(m > 1.6, (1.6 + 1.6 * (1 - np.exp((1.6 - m) / 1.6))) / np.maximum(m, 1e-6), 1)
        out = self._oidn(whole.astype(np.float32))
        out[r:] = np.where((lab[r:] > 0)[..., None], whole[r:], out[r:])
        # the cut is ledge upon ledge, some no higher than a texel: a row that
        # happens to run along under one comes out as a long black smear
        _, zy, _, zh = self.ZONES["cut"]
        c = out[n - (zy + zh) * n // CELLS : n - zy * n // CELLS]
        c[1:-1] = (c[:-2] + 2 * c[1:-1] + c[2:]) / 4
        return out

    # ------------------------------------------------ stand-ins

    def standin(self, verts, faces, color=(0.5, 0.5, 0.5), name="standin", at=(0, 0, 0), turn=0.0, scale=1.0, share=None):
        """Something that only casts shade and bounces light. Never exported.
        share: a name for a shape that is put up many times."""
        key = f"standin{tuple(round(c, 3) for c in color)}"
        m = bpy.data.materials.get(key)
        if not m:
            m = bpy.data.materials.new(key)
            m.use_nodes = True
            nt = m.node_tree
            nt.nodes.clear()
            out, bsdf = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeBsdfDiffuse")
            bsdf.inputs[0].default_value = (*color, 1)
            nt.links.new(bsdf.outputs[0], out.inputs[0])
        me = bpy.data.meshes.get(share) if share else None
        if not me:
            me = bpy.data.meshes.new(share or name)
            me.from_pydata([to_blender(v) for v in verts], [], [list(f) for f in faces])
            me.materials.append(m)
        ob = bpy.data.objects.new(name, me)
        ob.location, ob.rotation_euler, ob.scale = to_blender(at), (0, 0, math.radians(turn)), (scale,) * 3
        bpy.context.scene.collection.objects.link(ob)
        self.extras.append(ob)
        return ob

    def drop_standins(self):
        for o in self.extras:
            bpy.data.objects.remove(o, do_unlink=True)
        self.extras = []


def tally(m, what, box={"n": 0}):
    """Prints how many triangles were spent since the last call."""
    n = sum(len(f) - 2 for p in m.parts.values() for f in p.faces)
    print(f"  {what}: {n - box['n']}")
    box["n"] = n


def block(x0, x1, y0, y1, z0, z1, skip=""):
    """Verts and faces of a plain box; skip as in Module.box."""
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = {"k": (0, 3, 2, 1), "f": (4, 5, 6, 7), "b": (0, 1, 5, 4), "t": (3, 7, 6, 2), "l": (0, 4, 7, 3), "r": (1, 2, 6, 5)}
    return v, [q for k, q in f.items() if k not in skip]
