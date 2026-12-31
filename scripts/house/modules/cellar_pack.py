"""Packs the light map of the cellar tighter than Blender does.

The cellar is the biggest room of the house, and it comes apart into some twenty
thousand pieces. Blender draws a box around each piece and lines the boxes up in
strips, which leaves most of the map empty. Here a piece keeps its own outline, so
the small ones lie in the hollows and holes of the big ones; and what no camera can
ever see gets no room at all. So everything can be drawn larger: the shadows get
sharper and the file stays the same size.

`repack(objects, res)` takes objects whose "Light" uvs are already cut up and scaled
alike (what the kit does), moves the pieces, and answers how many times larger they
are now. It knows nothing about the cellar, so another room can use it too.
"""

import math

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from PIL import Image, ImageDraw

AIR = 4      # texels between two pieces: two of the half-size maps, so no light leaks across
THIN = 2.0   # nothing is narrower than this: a sliver between two texels is never baked, and stays black
SHORT = 0.6  # and what would have been narrower is cut in length: nobody reads the light on an edge


# ------------------------------------------------------------ cutting out

def _labels(n, a, b):
    """Which of n nodes hang together, when a[i] and b[i] do."""
    lab = np.arange(n)
    while True:
        low = np.minimum(lab[a], lab[b])
        new = lab.copy()
        np.minimum.at(new, a, low)
        np.minimum.at(new, b, low)
        new = new[new]
        if (new == lab).all():
            return lab
        lab = new


def _pieces(objects, res):
    """Every loose piece of the map: its corners in texels, which of them make a face, where they came
    from, and where in the house the piece is."""
    pts, piece, face, home, place, n, faces = [], [], [], [], [], 0, 0
    for o in objects:
        me = o.data
        uv = np.empty(len(me.loops) * 2, np.float32)
        me.uv_layers["Light"].data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2).astype(np.float64)
        vert = np.empty(len(me.loops), np.int64)
        me.loops.foreach_get("vertex_index", vert)
        size = np.empty(len(me.polygons), np.int64)
        me.polygons.foreach_get("loop_total", size)
        of = np.repeat(np.arange(len(size)), size)
        first = np.repeat(np.concatenate([[0], np.cumsum(size)[:-1]]), size)
        grid = np.round(uv * 2 ** 21).astype(np.int64)
        _, node = np.unique(np.stack([vert, grid[:, 0], grid[:, 1]], 1), axis=0, return_inverse=True)
        node = node.ravel()
        lab = _labels(node.max() + 1, node[first], node)[node]
        _, lab = np.unique(lab, return_inverse=True)
        lab = lab.ravel()
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        m, co = np.array(o.matrix_world), co.reshape(-1, 3)
        x, y, z = (co @ m[:3, :3].T + m[:3, 3])[vert].T
        here = np.stack([np.bincount(lab, q) for q in (x, z, -y)], 1) / np.bincount(lab)[:, None]
        pts.append(uv * res); piece.append(lab + n); face.append(of + faces); home.append((o, len(uv)))
        place += [(o.name, tuple(q)) for q in here.tolist()]
        n += len(here)
        faces += len(size)
    return np.concatenate(pts), np.concatenate(piece), np.concatenate(face), home, place


def _straighten(p, piece, n):
    """Turns every piece until its box is smallest, and lies down."""
    order = np.argsort(piece, kind="stable")
    q = p[order]
    start = np.searchsorted(piece[order], np.arange(n))

    def box(angle):
        c, s = np.cos(angle)[piece[order]], np.sin(angle)[piece[order]]
        x, y = q[:, 0] * c - q[:, 1] * s, q[:, 0] * s + q[:, 1] * c
        lo = np.stack([np.minimum.reduceat(x, start), np.minimum.reduceat(y, start)], 1)
        return lo, np.stack([np.maximum.reduceat(x, start), np.maximum.reduceat(y, start)], 1) - lo

    best, turn = np.full(n, np.inf), np.zeros(n)
    for step, reach in ((2.0, 45), (0.25, 8), (0.03, 9), (0.004, 8)):
        mid = turn.copy()
        for k in range(-reach, reach + 1):
            a = mid + np.radians(k * step)
            _, d = box(a)
            cost = d[:, 0] * d[:, 1] + 0.02 * (d[:, 0] + d[:, 1])
            better = cost < best - 1e-9
            best[better], turn[better] = cost[better], a[better]
    _, d = box(turn)
    turn[d[:, 1] > d[:, 0]] += np.pi / 2
    lo, d = box(turn)
    c, s = np.cos(turn)[piece], np.sin(turn)[piece]
    return np.stack([p[:, 0] * c - p[:, 1] * s, p[:, 0] * s + p[:, 1] * c], 1) - lo[piece], d


def _unseen(o, eyes):
    """For every face of an object that never moves: whether it is out of sight from all the eyes."""
    me, m = o.data, o.matrix_world
    co = [m @ v.co for v in me.vertices]
    tree = BVHTree.FromPolygons(co, [tuple(p.vertices) for p in me.polygons])
    turn = m.to_3x3().inverted().transposed()
    eyes, last = [Vector((x, -z, y)) for x, y, z in eyes], 0
    out = np.ones(len(me.polygons), bool)
    for p in me.polygons:
        n, q = (turn @ p.normal).normalized(), [co[v] for v in p.vertices]
        c = sum(q, Vector()) / len(q)
        spots, m_ = [c], min(8, int(math.sqrt(p.area) / 0.06))     # a large face is asked in many places
        for a, b in zip(q, q[1:] + q[:1]):
            spots += [c + (a - c) * ((i + 0.4) / m_) + (b - c) * ((j + 0.4) / m_) for i in range(m_) for j in range(m_ - i)]
        for s in spots:
            s = s + n * 0.0015
            for k in [last, *range(len(eyes))]:     # the eye that saw the one before, first
                d = eyes[k] - s
                if d.dot(n) > 1e-4 and tree.ray_cast(s, d.normalized(), d.length)[0] is None:
                    out[p.index], last = False, k
                    break
            if not out[p.index]:
                break
    return out


# ------------------------------------------------------------ laying out
# A row of the map is one long number, a bit for a texel: a whole row is compared at once.

def _smear(r, n):
    """Every set bit and the n - 1 below it."""
    k = 1
    while k < n:
        r |= r >> min(k, n - k)
        k *= 2
    return r


def _runs(r):
    out = []
    while r:
        a = (r & -r).bit_length() - 1
        r >>= a
        n = (~r & (r + 1)).bit_length() - 1
        out.append(((out[-1][0] + out[-1][1] if out else 0) + a, n))
        r >>= n
    return out


def _gap(r, width):
    """The longest free stretch of a row."""
    r = ~r & ((1 << width) - 1)
    if not r:
        return 0
    steps, k = [r], 1
    while True:
        s = steps[-1] & (steps[-1] >> k)
        if not s:
            break
        steps.append(s)
        k *= 2
    r, n = steps.pop(), k
    while steps:
        k //= 2
        s = r & (steps.pop() >> n) if k else 0
        if s:
            r, n = s, n + k
    return n


class _Map:
    def __init__(self, res):
        self.w = res + 2 * AIR - 4      # two texels stay free along the edge
        self.rows = [0] * self.w
        self.even = int("01" * (self.w // 2 + 1), 2)
        self.gap = np.full(self.w, self.w)
        self.low = np.zeros((96, 96), np.int64)     # how far up a box of this size has looked in vain

    def place(self, rows, w):
        """Puts a piece as low as it can lie, and answers where. rows: the piece, bit by bit.
        Only every other texel is a place: so the piece fills whole texels of the half-size maps too."""
        h, solid = len(rows), rows[0] == (1 << w) - 1 and len(set(rows)) == 1
        W, H = w + 2 * AIR, h + 2 * AIR
        if solid:
            need = [((0, W),)] * H
            longest = None
        else:
            fat = [_smear(r << (2 * AIR), 2 * AIR + 1) for r in rows]
            need = []
            for j in range(H):
                r = 0
                for f in fat[max(0, j - 2 * AIR):j + 1]:
                    r |= f
                need.append(tuple(_runs(r)))
            longest = np.array([max((n for _, n in q), default=0) for q in need])
        room = self.w - H + 1
        if room <= 0 or W > self.w:
            return None
        small = solid and W < 96 and H < 96
        y0 = int(self.low[:H + 1, :W + 1].max()) if small else 0
        ok = np.ones(max(0, room - y0), bool)
        for j in {0, H - 1, H // 2, H // 4, 3 * H // 4, H // 8, 7 * H // 8}:
            ok &= self.gap[y0 + j:y0 + j + len(ok)] >= (W if solid else longest[j])
        ok[1 - y0 % 2::2] = False
        fit = ((1 << (self.w - W + 1)) - 1) & self.even
        look = _order(H)
        for y in np.nonzero(ok)[0]:
            y = int(y) + y0
            taken = 0
            if solid:
                for j in look:
                    taken |= self.rows[y + j]
                    if j == look[3] and not ~_smear(taken, W) & fit:
                        break
                taken = _smear(taken, W)
            else:
                for j in look:
                    r = self.rows[y + j]
                    if r:
                        for a, n in need[j]:
                            taken |= _smear(r >> a, n)
                        if not ~taken & fit:
                            break
            free = ~taken & fit
            if free:
                x = (free & -free).bit_length() - 1
                for j, r in enumerate(rows):
                    k = y + AIR + j
                    self.rows[k] |= r << (x + AIR)
                    self.gap[k] = _gap(self.rows[k], self.w)
                if small:
                    self.low[H, W] = y      # so the next one of its size starts looking here
                return x + 2, y + 2     # in the map's own texels: less AIR, plus the edge
        if small:
            self.low[H, W] = room
        return None


_orders = {}


def _order(n):
    """0..n-1 with the far-apart ones first: a row that is full is found sooner."""
    if n not in _orders:
        seen, step = [], 1
        while step < n:
            step *= 2
        while step:
            seen += [j for j in range(0, n, step) if j not in set(seen)]
            step //= 2
        _orders[n] = seen
    return _orders[n]


def _outline(polys, w, h):
    im = Image.new("1", (w, h), 0)
    d = ImageDraw.Draw(im)
    for q in polys:
        d.polygon(q, fill=1)
        d.line(q + q[:2], fill=1)   # a sliver covers no middle of a texel, but it is there
    bits = np.packbits(np.asarray(im, np.uint8), axis=1, bitorder="little")
    return [int.from_bytes(r.tobytes(), "little") for r in bits]


def _try(k, res, size, area, polys, away):
    """All pieces at k times their size: where each of them lies, or None if they do not go in."""
    d = size * k
    d[d[:, 1] < THIN, 0] *= SHORT
    d = np.maximum(d, THIN)
    d[away] = THIN
    whole = np.ceil(d - 1e-6).astype(int)
    m, at = _Map(res), np.zeros((len(size), 2))
    if away.any():      # all in one spot, on top of each other
        at[away] = m.place([3, 3], 2)
    order = np.lexsort((-whole[:, 0], -whole[:, 1] - whole[:, 0]))
    for i in order[~away[order]]:
        w, h = whole[i]
        w, h = int(w), int(h)
        if area[i] > 0.8 * size[i, 0] * size[i, 1] or w * h < 60 or h < 5:
            rows = [(1 << w) - 1] * h
        else:
            f = d[i] / np.maximum(size[i], 1e-9)
            rows = _outline([(q * f - 0.5).ravel().tolist() for q in polys(i)], w, h)
        spot = m.place(rows, w)
        if spot is None:
            return None
        at[i] = spot
    return at, d


def repack(objects, res, still=None, eyes=(), worth=lambda name, at: 1.0, tell=print):
    """still: the one of the objects that never moves. eyes: where a camera can be, in the
    coordinates of the house. What none of them sees of it is left out of the map.
    worth(object, where): how much finer than the rest a piece should be drawn."""
    p, piece, face, home, place = _pieces(objects, res)
    n = len(place)
    p, size = _straighten(p, piece, n)
    more = np.array([worth(*q) for q in place])
    p, size = p * more[piece][:, None], size * more[:, None]
    # the faces of every piece, for its outline and its area
    order = np.lexsort((np.arange(len(p)), face))
    cut = np.nonzero(np.diff(face[order]))[0] + 1
    faces = np.split(p[order], cut)
    owner = piece[order][np.concatenate([[0], cut])]
    x, y = p[order][:, 0], p[order][:, 1]
    begin = np.concatenate([[0], cut])
    end = np.concatenate([cut, [len(x)]])
    nxt = np.arange(1, len(x) + 1)
    nxt[end - 1] = begin
    tri = np.abs(np.add.reduceat(x * y[nxt] - x[nxt] * y, begin)) / 2
    area = np.bincount(owner, tri, n)
    by = np.argsort(owner, kind="stable")
    span = np.searchsorted(owner[by], np.arange(n + 1))
    polys = lambda i: [faces[f] for f in by[span[i]:span[i + 1]]]
    # out of sight: every face of the piece is
    dark = [_unseen(o, eyes) if o is still else np.zeros(len(o.data.polygons), bool) for o in objects]
    away = np.bincount(owner, ~np.concatenate(dark), n) == 0

    good, k, step = None, 1.0, 1.25
    while step > 1.006:
        got = _try(k, res, size, area, polys, away)
        tell(f"  light map at {k:.3f}: {'fits' if got else 'too large'}")
        if got:
            good = (k, *got)
            k *= step
        else:
            step = step ** 0.5
            k = good[0] * step if good else k / step ** 2
    k, at, d = good
    q = (p * (d / np.maximum(size, 1e-9))[piece] + at[piece]) / res
    a = 0
    for o, m in home:
        o.data.uv_layers["Light"].data.foreach_set("uv", q[a:a + m].astype(np.float32).ravel())
        o.data.update()
        a += m
    used = (d.prod(1) * area / np.maximum(size.prod(1), 1e-9))[~away].sum() / res ** 2
    tell(f"  {n} pieces, {away.sum()} out of sight, {used:.0%} of the light map in use, {k:.2f} times the size")
    return k
