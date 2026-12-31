"""
Which way do things face?

A tube wound the wrong way round looks right in a Cycles preview, which lights
both sides of everything. The bake does not: it stands on the outside of each
face, so a thing that is inside out has its light measured in the dark inside
it and comes out black, and the engine draws its far wall instead of its near
one. Nobody has to remember the winding of every shape: before anything is
baked, `face_out` turns what is inside out.

Only what has an inside can be inside out. A closed thing has one, and so has a
tube without lids; its volume comes out negative. A sheet has none, and a room
is seen from within: those are left as they are.
"""

import numpy as np

LID = 0.1  # more open than this, as a share of its skin, is a sheet
ROOM = 2.4  # wider than this in two directions is a building, not a thing


def _groups(pairs):
    """Union-find over anything hashable: what hangs together with what."""
    par = {}

    def find(a):
        while par.setdefault(a, a) != a:
            par[a] = par[par[a]]
            a = par[a]
        return a

    for a, b in pairs:
        a, b = find(a), find(b)
        if a != b:
            par[b] = a
    return find


def face_out(parts, name="", log=False):
    """Turn every inside-out piece of these parts the right way. Returns how
    many pieces were turned."""
    turned = tris = 0
    for p in parts:
        if not p.faces:
            continue
        pos = np.array([tuple(v) for v in p.verts], dtype=np.float64)
        _, weld = np.unique(np.round(pos * 2e5).astype(np.int64), axis=0, return_inverse=True)
        weld = weld.ravel().tolist()
        find = _groups((weld[f[0]], weld[i]) for f in p.faces for i in f[1:])
        pieces = {}
        for fi, f in enumerate(p.faces):
            pieces.setdefault(find(weld[f[0]]), []).append(fi)
        for fs in pieces.values():
            idx = sorted({i for fi in fs for i in p.faces[fi]})
            size = np.sort(np.ptp(pos[idx], axis=0))
            if size[1] > ROOM:
                continue
            mid = pos[idx].mean(axis=0)
            edges, vol, area = {}, 0.0, 0.0
            for fi in fs:
                f = p.faces[fi]
                q = pos[list(f)] - mid
                n = np.zeros(3)
                for k in range(1, len(f) - 1):
                    n += np.cross(q[k] - q[0], q[k + 1] - q[0])
                    vol += float(q[0] @ np.cross(q[k], q[k + 1])) / 6
                area += float(np.linalg.norm(n)) / 2
                for k, i in enumerate(f):
                    a, b = weld[i], weld[f[(k + 1) % len(f)]]
                    if a != b:
                        e = edges.setdefault((min(a, b), max(a, b)), [0, i, f[(k + 1) % len(f)]])
                        e[0] += 1
            # put a lid on every hole
            rim = [(e[1], e[2]) for e in edges.values() if e[0] == 1]
            lid = 0.0
            if rim:
                loop = _groups((weld[a], weld[b]) for a, b in rim)
                holes = {}
                for a, b in rim:
                    holes.setdefault(loop(weld[a]), []).append((a, b))
                for h in holes.values():
                    c = pos[[a for a, _ in h]].mean(axis=0) - mid
                    n = np.zeros(3)
                    for a, b in h:
                        u, v = pos[b] - mid, pos[a] - mid
                        vol += float(c @ np.cross(u, v)) / 6
                        n += np.cross(u - c, v - c)
                    lid += float(np.linalg.norm(n)) / 2
            if area <= 0 or lid > LID * area or vol > -1e-12:
                continue
            for fi in fs:
                p.faces[fi] = p.faces[fi][::-1]
                p.uvs[fi] = p.uvs[fi][::-1]
                p.tints[fi] = p.tints[fi][::-1]
            turned += 1
            n = sum(len(p.faces[fi]) - 2 for fi in fs)
            tris += n
            if log:
                at = mid + np.array(tuple(p.origin))
                print(f"   turned {p.name} {p.mats[fs[0]]}: {n} triangles at {at.round(2).tolist()}, size {size.round(3).tolist()}, lids {lid / area:.2f}")
    if turned:
        print(f"[{name}] turned {turned} pieces that were inside out ({tris} triangles)")
    return turned
